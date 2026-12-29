"""halo_harness.perm_scan -- quote-aware Bash text scanners for the DENY/ASK
side of the permission engine (3.0.2.0 review fix pass, round A).

Leaf module (no import of permissions.py). Everything here only finds the
text a shell would really run or read: heredoc openers and bodies, the
inner text of `$( )` / backtick / `( )` / `{ ...; }` / `<( )` spans that are
NOT inside a quoted string or a `#` comment (word-level helpers live in
perm_words.py). Nothing here judges a command.
"""
from __future__ import annotations

_COMMENT_AFTER = " \t\n;&|()"


# ---- heredocs --------------------------------------------------------------

def heredoc_opener(command: str, start: int):
    """`command[start:]` begins with `<<[-]DELIM` (DELIM optionally quoted):
    return (index just past the delimiter word, DELIM, strip_tabs), or None
    when this is not a heredoc opener (a `<<<` here-string, no delimiter)."""
    n = len(command)
    if command[start:start + 3] == "<<<":
        return None
    j = start + 2
    strip_tabs = j < n and command[j] == "-"
    if strip_tabs:
        j += 1
    while j < n and command[j] in " \t":
        j += 1
    if j >= n:
        return None
    if command[j] in ("'", '"'):
        quote = command[j]
        end_quote = command.find(quote, j + 1)
        if end_quote == -1:
            return None
        delim = command[j + 1:end_quote]
        j = end_quote + 1
    else:
        k = j
        while j < n and not command[j].isspace() and command[j] not in "&|;":
            j += 1
        delim = command[k:j].lstrip("\\")
    if not delim:
        return None
    return j, delim, strip_tabs


def heredoc_body_end(command: str, body_start: int, delim: str, strip_tabs: bool) -> int:
    """Index just past the body's closing delimiter LINE (EOF when the
    heredoc is never closed)."""
    n = len(command)
    k = body_start
    while k <= n:
        line_end = command.find("\n", k)
        line = command[k:line_end if line_end != -1 else n]
        probe = line.lstrip("\t") if strip_tabs else line
        if probe == delim:
            return (line_end + 1) if line_end != -1 else n
        if line_end == -1:
            return n
        k = line_end + 1
    return n


# ---- quote- and comment-aware span bodies ----------------------------------

def _comment_starts(cmd: str, i: int) -> bool:
    return cmd[i] == "#" and (i == 0 or cmd[i - 1] in _COMMENT_AFTER)


_MAX_NEST = 48  # 3.6.0.46 perms:P1: quoting contexts nested deeper than this read as never closed


def backtick_end(cmd: str, i: int) -> int:
    """3.6.0.46 (perms:P1): the index after the backtick that closes the one at `cmd[i]` -- bash ends it at the
    first UNESCAPED backtick (a backslash escapes the next character); -1 when it never closes."""
    j, n = i + 1, len(cmd)
    while j < n:
        if cmd[j] == "\\":
            j += 2
            continue
        if cmd[j] == "`":
            return j + 1
        j += 1
    return -1


def _skip_backtick(cmd: str, i: int) -> int:
    k = backtick_end(cmd, i)
    return k if k != -1 else len(cmd)


def dquote_end(cmd: str, i: int, _d: int = 0) -> int:
    """3.6.0.46 (perms:P1): the index after the `"` that closes the one at `cmd[i]`, read as bash reads it: a
    backslash escapes the next character, and `$(..)`, `${..}` and a backtick inside open a quoting context of
    their own (`"${x:-'"'}"` and `"$(echo '"')"` are ONE double-quoted word each); -1 when it never closes."""
    j, n = i + 1, len(cmd)
    while j < n:
        c = cmd[j]
        if c == "\\":
            j += 2
            continue
        if c == '"':
            return j + 1
        if c == "`" or cmd.startswith("${", j) or cmd.startswith("$(", j):
            j = expansion_end(cmd, j, _d + 1)
            if j == -1:
                return -1
            continue
        j += 1
    return -1


def expansion_end(cmd: str, i: int, _d: int = 0) -> int:
    """3.6.0.46 (perms:P1): the index after a backtick span, `$(..)` or `${..}` that starts at `cmd[i]`; -1 when it
    never closes. Inside `${..}` (bash's parse_matched_pair) quotes of every kind, `$(..)`, `${..}` and backticks
    nest, a backslash escapes, and a bare `{` counts toward its `}`. Past _MAX_NEST levels: -1 (fail closed)."""
    n = len(cmd)
    if _d > _MAX_NEST:
        return -1
    if cmd[i] == "`":
        return backtick_end(cmd, i)
    if cmd.startswith("$(", i):
        k = close_paren(cmd, i + 2, _d + 1)
        return k + 1 if k < n else -1
    depth, j = 1, i + 2
    while j < n:
        c = cmd[j]
        if c == "\\":
            j += 2
            continue
        if c == "'":
            k = _ansi_end(cmd, j)
            if k == -1:
                k = cmd.find("'", j + 1)
                k = -1 if k == -1 else k + 1
            if k == -1:
                return -1
            j = k
            continue
        if c == '"':
            j = dquote_end(cmd, j, _d + 1)
        elif c == "`" or cmd.startswith("${", j) or cmd.startswith("$(", j):
            j = expansion_end(cmd, j, _d + 1)
        else:
            depth += c == "{"
            depth -= c == "}"
            if depth == 0:
                return j + 1
            j += 1
            continue
        if j == -1:
            return -1
    return -1


def _ansi_end(cmd: str, i: int) -> int:
    """3.6.0.46 (perms:P1): when the `'` at `cmd[i]` opens bash's `$'..'`
    quote (an odd run of unescaped `$` before it; `$$` is the shell's pid),
    the index after its closing `'` -- a backslash escapes the next
    character, `\\'` too. -1 when it is a plain `'`."""
    k = i
    while k > 0 and cmd[k - 1] == "$":
        k -= 1
    if (i - k - (1 if k > 0 and cmd[k - 1] == "\\" else 0)) % 2 == 0:
        return -1
    j, n = i + 1, len(cmd)
    while j < n and cmd[j] != "'":
        j += 2 if cmd[j] == "\\" else 1
    return min(j + 1, n)


def close_paren(cmd: str, j: int, _d: int = 0) -> int:
    """Index of the `)` closing a `(`/`$(` whose body starts at `j` (a fresh
    quoting context), or len(cmd) when it is never closed (or nested past _MAX_NEST levels)."""
    depth, i, n = 1, j, len(cmd)
    in_s = False
    if _d > _MAX_NEST:
        return n
    while i < n:
        c = cmd[i]
        if in_s:
            in_s = c != "'"
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if c == '"' or cmd.startswith("${", i):  # 3.6.0.46 perms:P1: a quoting context of its own
            k = dquote_end(cmd, i, _d + 1) if c == '"' else expansion_end(cmd, i, _d + 1)
            i = n if k == -1 else k
            continue
        if c == "'" and _ansi_end(cmd, i) != -1:
            i = _ansi_end(cmd, i)
            continue
        if c == "'":
            in_s = True
        elif c == "`":
            i = _skip_backtick(cmd, i)
            continue
        elif _comment_starts(cmd, i):
            nl = cmd.find("\n", i)
            i = nl if nl != -1 else n
            continue
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _close_brace(cmd: str, j: int) -> int:
    """Index of the `}` closing a `{ ` group whose body starts at `j`, or -1."""
    depth, i, n = 1, j, len(cmd)
    in_s = False
    while i < n:
        c = cmd[i]
        if in_s:
            in_s = c != "'"
        elif c == "\\":
            i += 2
            continue
        elif c == '"' or cmd.startswith("${", i):  # 3.6.0.46 perms:P1: a quoting context of its own
            k = dquote_end(cmd, i) if c == '"' else expansion_end(cmd, i)
            if k == -1:
                return -1
            i = k
            continue
        elif c == "'" and _ansi_end(cmd, i) != -1:
            i = _ansi_end(cmd, i)
            continue
        elif c == "'":
            in_s = True
        elif c == "(" or cmd.startswith("$(", i):
            i = close_paren(cmd, i + (2 if c == "$" else 1)) + 1
            continue
        elif c == "`":
            i = _skip_backtick(cmd, i)
            continue
        elif _comment_starts(cmd, i):
            nl = cmd.find("\n", i)
            i = nl if nl != -1 else n
            continue
        elif c == "{" and cmd[i + 1:i + 2] in (" ", "\t", "\n", ";"):
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def span_bodies(command: str, _depth: int = 0, *, nested: bool = True) -> "tuple[list, list]":
    """(substitution bodies, group bodies) of `command`, nested ones
    included unless `nested=False`: `$( )` and backtick spans (also inside
    double quotes), and `( )`, `<( )`, `>( )`, `{ ...; }` groups (never
    inside quotes). Single-quoted text and `#` comments contribute nothing."""
    subs: list = []
    groups: list = []
    i, n = 0, len(command)
    in_s = in_d = False

    def _take(body: str, into: list) -> None:
        into.append(body)
        if nested and _depth < 6:
            inner_subs, inner_groups = span_bodies(body, _depth + 1)
            subs.extend(inner_subs)
            groups.extend(inner_groups)

    while i < n:
        c = command[i]
        if in_s:
            in_s = c != "'"
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if command.startswith("$(", i):
            end = close_paren(command, i + 2)
            _take(command[i + 2:end], subs)
            i = end + 1
            continue
        if c == "`":
            k = backtick_end(command, i)  # 3.6.0.46 perms:P1: the first UNESCAPED backtick closes it
            if k == -1:
                break
            _take(command[i + 1:k - 1], subs)
            i = k
            continue
        if in_d and command.startswith("${", i):
            # 3.6.0.46 perms:P1: `${..}` inside double quotes is a quoting context of its own (its quotes pair
            # up, so a `"` in them closes nothing), and its single quotes are plain text when it expands: the
            # `$(..)` in `"${x:-'$(rm x)'}"` runs -- read its substitutions with the quotes as text
            k = expansion_end(command, i)
            inner = command[i + 2:(k - 1 if k != -1 else n)]
            if _depth < 6:
                for text in (inner, inner.replace("'", " ")) if "'" in inner else (inner,):
                    subs.extend(b for b in span_bodies(text, _depth + 1, nested=nested)[0] if b not in subs)
            if k == -1:
                break
            i = k
            continue
        if in_d:
            in_d = c != '"'
            i += 1
            continue
        if c == "'" and _ansi_end(command, i) != -1:
            i = _ansi_end(command, i)
            continue
        if c == "'":
            in_s = True
        elif c == '"':
            in_d = True
        elif _comment_starts(command, i):
            nl = command.find("\n", i)
            i = nl if nl != -1 else n
            continue
        elif c == "(" or (c in "<>" and command[i + 1:i + 2] == "("):
            start = i + (1 if c == "(" else 2)
            end = close_paren(command, start)
            _take(command[start:end], groups)
            i = end + 1
            continue
        elif c == "{" and command[i + 1:i + 2] in (" ", "\t", "\n", ";"):
            end = _close_brace(command, i + 1)
            if end != -1:
                _take(command[i + 1:end], groups)
                i = end + 1
                continue
        i += 1
    return [b for b in subs if b.strip()], [b for b in groups if b.strip()]
