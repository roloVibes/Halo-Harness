"""halo_harness.perm_ps -- PowerShell candidate expansion for deny/ask rules
(2.0.10 review, finding 12: "PowerShell's equivalents").

A PowerShell deny or ask rule (`PowerShell(Remove-Item:*)`) must hold when
the same cmdlet is reached through a script block (`if ($x) { rm y }`,
`ls | % { rm $_ }`), the call operator (`& rm x`, `& 'Remove-Item' x`), or
a nested interpreter (`powershell -Command "rm x"`, `cmd /c "del x"`).
Leaf module: only adds candidate strings, no allow-side effect, no
judgement about which commands are dangerous.
"""
from __future__ import annotations

import re

_TOKEN_RE = re.compile(r'"[^"]*"|\'[^\']*\'|\S+')
_NESTED = {"powershell", "powershell.exe", "pwsh", "pwsh.exe"}
_CMD = {"cmd", "cmd.exe"}
_OPAQUE_HEADS = {"invoke-expression", "iex"}
_OPAQUE_FLAGS = {"-encodedcommand", "-enc", "-ec", "-e", "-file", "-f"}
_COMMAND_FLAGS = {"-command", "-c", "-cmd"}


def _tokens(segment: str) -> list:
    return _TOKEN_RE.findall(segment.strip())


def _unquote(tok: str) -> str:
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "'\"":
        return tok[1:-1]
    return tok


def bodies(command: str) -> list:
    """Inner text of every `{ ... }` script block, `( ... )` group and
    `$( ... )` subexpression, outermost first, nested ones included."""
    out: list = []
    pairs = {"{": "}", "(": ")"}
    stack: list = []
    in_single = in_double = False
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if in_single:
            in_single = c != "'"
        elif in_double:
            if c == "`":
                i += 1
            elif c == '"':
                in_double = False
        elif herestring_end(command, i) is not None:
            i = herestring_end(command, i)
            continue
        elif c == "'":
            in_single = True
        elif c == '"':
            in_double = True
        elif c == "`":
            i += 1
        elif c in pairs:
            stack.append((pairs[c], i + 1))
        elif stack and c == stack[-1][0]:
            _close, start = stack.pop()
            out.append(command[start:i])
        i += 1
    while stack:  # unterminated group: its tail is still a candidate
        _close, start = stack.pop()
        out.append(command[start:])
    return [b for b in out if b.strip()]


def clean_head(segment: str) -> str:
    """Drop leading call operators / block openers and trailing closers,
    and unquote a quoted command name: `& 'Remove-Item' x }` -> `Remove-Item x`."""
    seg = segment.strip().lstrip("&.{(").strip().rstrip("})").strip()
    m = re.match(r'^("[^"]*"|\'[^\']*\')(.*)$', seg, re.DOTALL)
    if m:
        seg = _unquote(m.group(1)) + m.group(2)
    return seg


_PS_ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


def unescape_head(segment: str) -> str:
    """3.6.0.46 (perms:P6): the segment with its command word read as PowerShell reads it, where a backtick escapes
    the next character outside single quotes (`R`emove-Item` and `& "R`emove-Item"` are Remove-Item; `` `t `` is a
    tab). The segment unchanged when that word holds no backtick. Only ever adds a candidate."""
    seg = segment.strip()
    n = len(seg)
    i = n - len(seg.lstrip("&.{( \t"))
    start, quote, out = i, None, []
    if i < n and seg[i] in "'\"":
        quote, i = seg[i], i + 1
    if quote is None:  # round two (item 6): `N"ew"-Item` and `N'ew'-Item` are New-Item
        joined = _join_quoted_word(seg, start)
        if joined is not None:
            return seg[:start] + joined[0] + seg[joined[1]:]
    if quote == "'" or "`" not in seg[start:]:
        return segment
    while i < n:
        c = seg[i]
        if c == "`" and i + 1 < n:
            out.append(_PS_ESCAPES.get(seg[i + 1], seg[i + 1]))
            i += 2
            continue
        if (quote and c == quote) or (not quote and c.isspace()):
            i += 1 if quote else 0
            break
        out.append(c)
        i += 1
    word = seg[start:i]
    return segment if "`" not in word else seg[:start] + "".join(out) + seg[i:]


def _join_quoted_word(seg: str, i: int):
    """3.6.0.46 round two (item 6): a bare command word holding quoted parts, joined as PowerShell joins it
    (`N"ew"-Item`, `New-It''em` -> New-Item; `''` inside '...' and `""` inside "..." are one quote; a backtick escapes
    outside single quotes), with the index just past the word. None when the word holds no quote, or holds outside
    its quotes a character that is not part of a command's name or path (`[IO.File]::ReadAllText('x')` is an
    expression, not a command word)."""
    n, out, quoted = len(seg), [], False
    while i < n and not seg[i].isspace():
        c = seg[i]
        if c == "`" and i + 1 < n:
            out.append(_PS_ESCAPES.get(seg[i + 1], seg[i + 1]))
            i += 2
        elif c in "'\"":
            quoted, i = True, i + 1
            while i < n:
                if seg[i] == c and seg[i + 1:i + 2] == c:
                    out.append(c)
                    i += 2
                elif seg[i] == c:
                    i += 1
                    break
                elif c == '"' and seg[i] == "`" and i + 1 < n:
                    out.append(_PS_ESCAPES.get(seg[i + 1], seg[i + 1]))
                    i += 2
                else:
                    out.append(seg[i])
                    i += 1
        elif c.isalnum() or c in "-_.:\\/~*?":
            out.append(c)
            i += 1
        else:
            return None
    return ("".join(out), i) if quoted else None


_CURLY = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'",
                        "“": '"', "”": '"', "„": '"'})


def as_read(command: str) -> str:
    """3.6.0.46 round two (M7): the command as PowerShell's reader sees it, for one more set of deny / ask
    candidates: a curly quote is a quote (`“ ” „` are `"`, `‘ ’ ‚ ‛` are `'`, and either kind closes a string the
    other opened), and a `<# ... #>` comment or a `#` comment (at the start of a word, to the end of its line) is
    blanked so a quote inside it does not hide the next statement. The command unchanged when it holds neither."""
    s = command.translate(_CURLY)
    if "#" not in s:
        return s
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        here = herestring_end(s, i)
        if here is not None:
            out.append(s[i:here])
            i = here
        elif c == "`":
            out.append(s[i:i + 2])
            i += 2
        elif c == "'":
            j = _single_end(s, i + 1)
            out.append(s[i:j])
            i = j
        elif c == '"':
            j = _double_end(s, i + 1, None)
            out.append(s[i:j])
            i = j
        elif s.startswith("<#", i):
            j = s.find("#>", i + 2)
            j = n if j < 0 else j + 2
            out.append(" " * (j - i))
            i = j
        elif c == "#" and (not out or out[-1][-1:].isspace() or out[-1][-1:] in ";|&(){}"):
            j = s.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _single_end(s: str, i: int) -> int:
    """Index just past the `'` that closes a single-quoted string whose text starts at i (`''` is one quote)."""
    n = len(s)
    while i < n:
        if s[i] == "'":
            if s[i + 1:i + 2] != "'":
                return i + 1
            i += 1
        i += 1
    return n


def _double_end(s: str, i: int, found, here: bool = False) -> int:
    """Index just past the `"` that closes a double-quoted string whose text starts at i (`""` is one quote, a
    backtick escapes); with `here`, the text of a double-quoted here-string, which no `"` closes. The inner text of
    every `$( ... )` in it is added to `found` (a list) when one is given."""
    n = len(s)
    while i < n:
        c = s[i]
        if c == "`":
            i += 2
        elif c == "$" and s[i + 1:i + 2] == "(":
            j = _code_end(s, i + 2)
            if found is not None:
                found.append(s[i + 2:j])
            i = j + 1
        elif c == '"' and not here:
            if s[i + 1:i + 2] != '"':
                return i + 1
            i += 2
        else:
            i += 1
    return n


def _code_end(s: str, i: int) -> int:
    """Index of the `)` that closes a group whose code starts at i (strings and nested groups skipped)."""
    n, depth = len(s), 0
    while i < n:
        c = s[i]
        here = herestring_end(s, i)
        if here is not None:
            i = here
            continue
        if c == "`":
            i += 1
        elif c == "'":
            i = _single_end(s, i + 1) - 1
        elif c == '"':
            i = _double_end(s, i + 1, None) - 1
        elif c in "({":
            depth += 1
        elif c in ")}":
            if depth == 0 and c == ")":
                return i
            depth = max(0, depth - 1)
        i += 1
    return n


def string_bodies(command: str) -> list:
    """3.6.0.46 round two (M7): the inner text of every `$( ... )` inside a double-quoted string or a double-quoted
    here-string of the command (PowerShell runs them; `bodies` skips strings). Not a `$(` behind a backtick, not one
    in single quotes. Nested ones are found when a body is read in its turn."""
    found: list = []
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        here = herestring_end(command, i)
        if here is not None:
            if command[i + 1] == '"':
                _double_end(command[:here], i + 3, found, here=True)
            i = here
        elif c == "`":
            i += 2
        elif c == "'":
            i = _single_end(command, i + 1)
        elif c == '"':
            i = _double_end(command, i + 1, found)
        else:
            i += 1
    return [b for b in found if b.strip()]


def payloads(segment: str) -> list:
    """Command text a nested interpreter receives as a string."""
    toks = _tokens(clean_head(segment))
    if not toks:
        return []
    head = _unquote(toks[0]).replace("\\", "/").rsplit("/", 1)[-1].lower()
    out: list = []
    if head in _NESTED:
        for i, t in enumerate(toks[1:], start=1):
            if t.lower() in _COMMAND_FLAGS:
                out.append(_unquote(" ".join(toks[i + 1:])))
                break
    elif head in _CMD:
        for i, t in enumerate(toks[1:], start=1):
            if t.lower() in ("/c", "/k", "/r"):
                body = _unquote(" ".join(toks[i + 1:]))
                out.append(body)
                pieces = cmd_split(body)
                if len(pieces) > 1:
                    out.extend(pieces)
                break
    return out


def cmd_split(payload: str) -> list:
    """cmd.exe's own command separators in a `cmd /c` payload: unquoted
    `&`, `&&`, `||`, `|` (`^` escapes the next character)."""
    parts, buf = [], []
    in_q = False
    i, n = 0, len(payload)
    while i < n:
        c = payload[i]
        if c == '"':
            in_q = not in_q
        elif not in_q and c == "^" and i + 1 < n:
            buf.append(payload[i:i + 2])
            i += 2
            continue
        elif not in_q and c in "&|":
            parts.append("".join(buf))
            buf = []
            i += 2 if payload[i + 1:i + 2] == c else 1
            continue
        buf.append(c)
        i += 1
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


_HERESTRING_CLOSE = {'"': re.compile(r'\n[ \t]*"@'), "'": re.compile(r"\n[ \t]*'@")}


def herestring_end(command: str, i: int):
    """When `command[i:]` opens a here-string (`@"` or `@'` then a line
    break), the index just past its closing `"@`/`'@` (end of text when it
    is never closed); otherwise None."""
    if command[i:i + 1] != "@" or command[i + 1:i + 2] not in ('"', "'"):
        return None
    if command[i + 2:i + 3] not in ("\n", "\r"):
        return None
    m = _HERESTRING_CLOSE[command[i + 1]].search(command, i + 2)
    return m.end() if m else len(command)


_START_HEADS = {"start-process", "saps", "start"}
_START_SWITCHES = {"-nonewwindow", "-wait", "-passthru", "-usenewenvironment", "-loaduserprofile"}


def start_process_targets(segment: str) -> list:
    """`Start-Process rm -ArgumentList x` (also `saps`/`start`, `-FilePath`)
    -> [`rm x`]: the command Start-Process launches, with its arguments."""
    toks = _tokens(clean_head(segment))
    if not toks or _unquote(toks[0]).lower() not in _START_HEADS:
        return []
    cmd, args = None, []
    i = 1
    while i < len(toks):
        low = toks[i].lower()
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if low in ("-filepath", "-path", "-pspath") and nxt is not None:
            cmd, i = _unquote(nxt), i + 2
        elif low in ("-argumentlist", "-args") and nxt is not None:
            args += [_unquote(a.strip()) for a in nxt.split(",") if a.strip()]
            i += 2
        elif low in _START_SWITCHES:
            i += 1
        elif low.startswith("-"):
            i += 2
        elif cmd is None:
            cmd, i = _unquote(toks[i]), i + 1
        else:
            args += [_unquote(a.strip()) for a in toks[i].split(",") if a.strip()]
            i += 1
    return [" ".join([cmd] + args)] if cmd else []


def is_opaque(segment: str) -> bool:
    """`iex`/`Invoke-Expression`, `powershell -EncodedCommand ...`: the
    payload is a string (or base64) the matcher cannot scan."""
    toks = _tokens(clean_head(segment))
    if not toks:
        return False
    head = _unquote(toks[0]).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if head in _OPAQUE_HEADS:
        return True
    if head in _NESTED:
        return any(t.lower() in _OPAQUE_FLAGS for t in toks[1:])
    return False
