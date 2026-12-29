"""halo_harness.perm_scan -- quote-aware Bash text scanners for the DENY/ASK
side of the permission engine (3.0.2.0 review fix pass, round A).

Leaf module (no import of permissions.py). Everything here only finds the
text a shell would really run or read: heredoc openers and bodies, the
inner text of `$( )` / backtick / `( )` / `{ ...; }` / `<( )` spans that are
NOT inside a quoted string or a `#` comment (word-level helpers live in
perm_words.py). Nothing here judges a command.
"""
from __future__ import annotations

import re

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
    parts = []  # round two (M4): the end word is the WHOLE word after quote removal -- 'E'OF, E"OF" and E\OF are EOF
    while j < n and not command[j].isspace() and command[j] not in "&|;<>()":
        c = command[j]
        if c in ("'", '"'):
            end_quote = command.find(c, j + 1)
            if end_quote == -1:
                return None
            parts.append(command[j + 1:end_quote])
            j = end_quote + 1
        elif c == "\\":
            parts.append(command[j + 1:j + 2])
            j += 2
        else:
            parts.append(c)
            j += 1
    delim = "".join(parts)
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


def dquote_end(cmd: str, i: int, _d: int = 0, *, heredocs: bool = False) -> int:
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
        if cmd.startswith("$$", j):  # round two: the pid -- a `{` or `(` after it is text
            j += 2
            continue
        if c == "`" or cmd.startswith("${", j) or cmd.startswith("$(", j):
            j = expansion_end(cmd, j, _d + 1, heredocs=heredocs)
            if j == -1:
                return -1
            continue
        j += 1
    return -1


def expansion_end(cmd: str, i: int, _d: int = 0, *, heredocs: bool = False) -> int:
    """3.6.0.46 (perms:P1): the index after a backtick span, `$(..)` or `${..}` that starts at `cmd[i]`; -1 when it
    never closes. Inside `${..}` (bash's parse_matched_pair) quotes of every kind, `$'..'`, `$(..)`, `${..}` and
    backticks nest, a backslash escapes, `$$` is the pid, and the first other `}` ends it (round two: bash opens
    `${` with P_FIRSTCLOSE, so a bare `{` counts for nothing). Past _MAX_NEST levels: -1 (fail closed)."""
    n = len(cmd)
    if _d > _MAX_NEST:
        return -1
    if cmd[i] == "`":
        return backtick_end(cmd, i)
    if cmd.startswith("$(", i):
        k = close_paren(cmd, i + 2, _d + 1, heredocs=heredocs)
        return k + 1 if k < n else -1
    j = i + 2
    while j < n:
        c = cmd[j]
        if c == "\\":
            j += 2
            continue
        if c == "}":
            return j + 1
        if cmd.startswith("$$", j):
            j += 2
            continue
        if cmd.startswith("$'", j):
            k = _ansi_close(cmd, j + 2)
        elif c == "'":
            k = cmd.find("'", j + 1)
            k = -1 if k == -1 else k + 1
        elif c == '"':
            k = dquote_end(cmd, j, _d + 1, heredocs=heredocs)
        elif c == "`" or cmd.startswith("${", j) or cmd.startswith("$(", j):
            k = expansion_end(cmd, j, _d + 1, heredocs=heredocs)
        else:
            j += 1
            continue
        if k == -1:
            return -1
        j = k
    return -1


def _ansi_close(cmd: str, j: int) -> int:
    """3.6.0.46 (perms:P1, round two): the index after the `'` that closes bash's `$'..'` quote whose text starts
    at `cmd[j]` (just past the `$'`) -- a backslash escapes the next character, `\\'` too; -1 when it never closes.
    Every caller decides `$'` at the `$` while it scans (a `$$` before it is the pid, a backslash before it was
    stepped over with the character it escapes), never by looking back."""
    n = len(cmd)
    while j < n and cmd[j] != "'":
        j += 2 if cmd[j] == "\\" else 1
    return j + 1 if j < n else -1


def close_paren(cmd: str, j: int, _d: int = 0, *, heredocs: bool = False) -> int:
    """Index of the `)` closing a `(`/`$(` whose body starts at `j` (a fresh
    quoting context), or len(cmd) when it is never closed (or nested past _MAX_NEST levels).
    `heredocs=True` (3.6.0.46 round three, the allow side only): a here-document's body, from the line after its
    opener to its end word's line, is text, as bash reads it inside `$( )`. Bash 5.2 also ends such a body at a line
    that starts with its end word and has a `)` after it (`EOF)`, `EOF )`, `EOFx)`) and reads on there: a body with
    such a line makes the span read as never closed."""
    depth, i, n = 1, j, len(cmd)
    in_s = False
    hd_line, hd_end = -2, 0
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
        if cmd.startswith("$$", i):  # round two: the pid -- never `${`, `$(` or `$'`
            i += 2
            continue
        if cmd.startswith("$'", i):  # round two: bash's `$'..'`, decided at the `$`
            k = _ansi_close(cmd, i + 2)
            i = n if k == -1 else k
            continue
        if c == '"' or cmd.startswith("${", i):  # 3.6.0.46 perms:P1: a quoting context of its own
            k = (dquote_end(cmd, i, _d + 1, heredocs=heredocs) if c == '"'
                 else expansion_end(cmd, i, _d + 1, heredocs=heredocs))
            i = n if k == -1 else k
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
        elif heredocs and cmd.startswith("<<<", i):
            i += 3
            continue
        elif heredocs and cmd.startswith("<<", i) and heredoc_opener(cmd, i) is not None:
            end_word, delim, strip_tabs = heredoc_opener(cmd, i)
            nl = cmd.find("\n", end_word)
            start = hd_end if nl == hd_line else (nl + 1 if nl != -1 else n)
            hd_line, hd_end = nl, heredoc_body_end(cmd, start, delim, strip_tabs)
            lines = [ln.lstrip("\t") if strip_tabs else ln for ln in cmd[start:hd_end].split("\n")]
            if any(ln.startswith(delim) and ")" in ln[len(delim):] for ln in lines):
                return n  # bash 5.2 also ends the body there (`EOF)`, `EOFx)`) and reads on: never closed, for us
            i = end_word
            continue
        elif heredocs and c == "\n" and i == hd_line:  # the body: text up to its end word's line (or the end)
            i = hd_end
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
        elif cmd.startswith("$$", i):  # round two: the pid -- never `${`, `$(` or `$'`
            i += 2
            continue
        elif cmd.startswith("$'", i):  # round two: bash's `$'..'`, decided at the `$`
            k = _ansi_close(cmd, i + 2)
            if k == -1:
                return -1
            i = k
            continue
        elif c == '"' or cmd.startswith("${", i):  # 3.6.0.46 perms:P1: a quoting context of its own
            k = dquote_end(cmd, i) if c == '"' else expansion_end(cmd, i)
            if k == -1:
                return -1
            i = k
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


_CASE_WORD_RE = re.compile(r"(?<![\w$-])case(?![\w-])")


def span_bodies(command: str, _depth: int = 0, *, nested: bool = True,
                commands_only: bool = False, case_rests: bool = False) -> "tuple[list, list]":
    """(substitution bodies, group bodies) of `command`, nested ones
    included unless `nested=False`: `$( )` and backtick spans (also inside
    double quotes), and `( )`, `<( )`, `>( )`, `{ ...; }` groups (never
    inside quotes). Single-quoted text and `#` comments contribute nothing.
    `commands_only=True` (3.6.0.46 round three, the allow side only): a here-document's body is not read as shell
    text (an unquoted one's substitutions still are), and `$(( ))` is arithmetic, where only its substitutions run.
    `case_rests=True` (round three, M3; deny and ask candidates only): a `( )`/`$( )` whose body holds the word `case`
    may have been ended by a case pattern's `)` -- the text after it is a body too (only adds)."""
    subs: list = []
    groups: list = []
    i, n = 0, len(command)
    in_s = in_d = False
    hd_line, hd_next = -2, 0  # the line of the last here-document opener, and where the next body on it starts
    # round two: bash keeps a `#` in the word right after a `)` that ends a word part (`$( )`, `a=( )`) and inside a
    # `${..}`; the first such `#` is read both ways -- as the comment it was read as, and on as bash reads it
    glued, quiet_to, alt, alt_quiet = -1, -1, -1, -1

    def _take(body: str, into: list) -> None:
        into.append(body)
        if nested and _depth < 6:
            inner_subs, inner_groups = span_bodies(body, _depth + 1, commands_only=commands_only, case_rests=case_rests)
            subs.extend(inner_subs)
            groups.extend(inner_groups)

    def _case_rest(body: str, end: int) -> None:  # round three (M3): bash goes on in the case arm after the `)`
        if case_rests and end < n and _CASE_WORD_RE.search(body):
            _take(command[end + 1:], subs)

    def _inner(inner: str) -> None:  # the inside of a `${..}`: with its single quotes as quotes, and as plain text
        if _depth < 6:
            for text in (inner, inner.replace("'", " ")) if "'" in inner else (inner,):
                inner_subs, inner_groups = span_bodies(text, _depth + 1, nested=nested, commands_only=commands_only,
                                                       case_rests=case_rests)
                subs.extend(b for b in inner_subs if b not in subs)
                groups.extend(b for b in inner_groups if b not in groups)  # round two: `{ rm x; }` in a backquote

    while i < n:
        c = command[i]
        if in_s:
            in_s = c != "'"
            i += 1
            continue
        if c == "\\":
            i += 2
            continue
        if command.startswith("$$", i):  # round two: the pid -- never `${`, `$(` or `$'`, inside quotes too
            i += 2
            continue
        if command.startswith("$(", i):
            end = close_paren(command, i + 2, heredocs=commands_only)
            if commands_only and command.startswith("((", i + 1) and end < n and \
                    close_paren(command, i + 3, heredocs=True) == end - 1:
                # round three: `$((..))` with its two `)` together is arithmetic -- the `$( )` in it run, nothing else
                subs.extend(span_bodies(command[i + 3:end - 1], _depth + 1, nested=nested, commands_only=True)[0])
            else:
                _take(command[i + 2:end], subs)
                _case_rest(command[i + 2:end], end)
            i = glued = end + 1  # round two: a `#` right after its `)` is in the same word, never a comment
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
            k = expansion_end(command, i, heredocs=commands_only)
            _inner(command[i + 2:(k - 1 if k != -1 else n)])
            # round two: a `${` that never closes ends nothing -- read on as double-quoted text (a `$( )` there runs)
            i = i + 2 if k == -1 else k
            continue
        if in_d:
            in_d = c != '"'
            i += 1
            continue
        if command.startswith("$'", i):  # round two: bash's `$'..'`, decided at the `$`
            k = _ansi_close(command, i + 2)
            i = n if k == -1 else k
            continue
        if command.startswith("${", i):  # round two: no `#` inside a `${..}` starts a comment (`${x# #}$(rm x)`)
            quiet_to = max(quiet_to, expansion_end(command, i))
        if c == "'":
            in_s = True
        elif c == '"':
            in_d = True
        elif _comment_starts(command, i):
            if alt == -1 and (i == glued or i < quiet_to):
                alt, alt_quiet = i, quiet_to
            nl = command.find("\n", i)
            i = nl if nl != -1 else n
            continue
        elif c == "(" or (c in "<>" and command[i + 1:i + 2] == "("):
            start = i + (1 if c == "(" else 2)
            end = close_paren(command, start, heredocs=commands_only)
            _take(command[start:end], groups)
            _case_rest(command[start:end], end)
            word_part = c in "<>" or command[i - 1:i] in ("=", "@", "!", "?", "*", "+") and i > 0
            i = end + 1
            glued = i if word_part else glued  # round two: `a=(1)#..`, `@(x)#..`, `<(x)#..` go on in the same word
            continue
        elif c == "{" and command[i + 1:i + 2] in (" ", "\t", "\n", ";"):
            end = _close_brace(command, i + 1)
            if end != -1:
                _take(command[i + 1:end], groups)
                i = end + 1
                continue
        elif command.startswith("<<<", i):
            i += 3
            continue
        elif command.startswith("<<", i):
            opener = heredoc_opener(command, i)
            if opener is not None:  # round two (M5): an UNQUOTED body's substitutions run, its quotes and `#` are text
                nl = command.find("\n", opener[0])
                start = hd_next if nl == hd_line else (nl + 1 if nl != -1 else n)
                hd_line, hd_next = nl, heredoc_body_end(command, start, opener[1], opener[2])
                if not any(q in command[i + 2:opener[0]] for q in "'\"\\"):
                    for body in _heredoc_substitutions(command[start:hd_next]):
                        _take(body, subs)
            i += 2  # the body is still read as shell text too (only adds)
            continue
        elif commands_only and c == "\n" and i == hd_line:  # round three: the body is no shell text on the allow side
            i = hd_next
            continue
        i += 1
    if alt != -1 and _depth < 6:
        rest = "x" + command[alt:max(alt, alt_quiet)].replace("#", " ") + command[max(alt, alt_quiet):]
        more_subs, more_groups = span_bodies(rest, _depth + 1, nested=nested, commands_only=commands_only,
                                             case_rests=case_rests)
        subs.extend(b for b in more_subs if b not in subs)
        groups.extend(b for b in more_groups if b not in groups)
    return [b for b in subs if b.strip()], [b for b in groups if b.strip()]


def _heredoc_substitutions(body: str) -> list:
    """3.6.0.46 round two (M5): the `$( )`, backtick and `${..}`-held substitutions bash runs in an unquoted
    here-document body, where quotes and `#` are plain text (a backslash still escapes `$`, a backtick, itself)."""
    out, i, n = [], 0, len(body)
    while i < n:
        if body[i] == "\\" or body.startswith("$$", i):
            i += 2
        elif body.startswith("$(", i):
            end = close_paren(body, i + 2)
            out.append(body[i + 2:end])
            i = end + 1
        elif body[i] == "`":
            k = backtick_end(body, i)
            if k == -1:
                break
            out.append(body[i + 1:k - 1])
            i = k
        elif body.startswith("${", i):
            k = expansion_end(body, i)
            out.extend(span_bodies('"' + body[i:k if k != -1 else n] + '"', 5, nested=False)[0])  # as in "${..}"
            i = i + 2 if k == -1 else k
        else:
            i += 1
    return out
