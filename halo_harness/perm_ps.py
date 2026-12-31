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

from halo_harness import perm_words as _wd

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
        elif quoted and c in "(){},;|&":  # 3.6.0.48: PowerShell ends the word there (`N"ew"-Item(x)` is New-Item)
            break
        else:
            return None
    return ("".join(out), i) if quoted else None


_SPACED_RE = re.compile(r"(\s*(?:&\s*|\.\s+)?[A-Za-z_][\w.\\/:~-]*)([({].*)", re.DOTALL)
#: second fixer: a call on a quoted name a bracket follows (`& 'New-Item'(x)`, `&"New-Item"{x}`)
_SPACED_Q = re.compile(r"(\s*[&.]\s*)('(?:[^']|'')*'|\"[^\"`$]*\")([({].*)", re.DOTALL)


def spaced_head(segment: str) -> str:
    """3.6.0.48: a bare command word with a `(` or `{` right after it, given a space there: PowerShell ends the word at
    the bracket and runs the command with the group as its argument (`New-Item(x)` is `New-Item (x)`; also after a
    call operator with no space, `&New-Item(x)`, and on a quoted name, `& 'New-Item'(x)`: second fixer). The segment
    unchanged otherwise. Only ever adds a candidate."""
    q = _SPACED_Q.fullmatch(segment)
    if q:
        return "& " + _lit_value(q.group(2)) + " " + q.group(3)
    m = _SPACED_RE.fullmatch(segment)
    return segment if not m else re.sub(r"^(\s*&)(?=\S)", r"\1 ", m.group(1)) + " " + m.group(2)


_ASSIGNS = re.compile(r"\s*(?:(?:\[[^\]]*\]\s*)*(?:\$\{[^}]*\}|\$[\w:?]+|\x06)(?:\.\w+|\[[^\]]*\])*\s*[-+*/%]?=(?!=)\s*)*")


def expression_mode(statement: str) -> bool:
    """Review (powershell#5): whether PowerShell reads the statement so far as an expression, where a `#` right
    after a value starts a comment (`$b#'`, `$a=1#'`, `[int]$x#'`): after its assignments it starts with a value (a
    variable, a number, a type, a string, a group, a unary operator), not a command word (`$a = Get-X x#'`, whose
    `#` is text)."""
    rest = statement[_ASSIGNS.match(statement).end():]
    return rest[:1] in tuple("$[-!'\"(@\x01\x02\x04\x06") or rest[:1].isdigit()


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
    out, i, n, stmt = [], 0, len(s), 0  # stmt: where the statement starts (review, powershell#5)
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
        elif c == "#" and (not out or out[-1][-1:].isspace() or out[-1][-1:] in ";|&(){}=+-*/%,"  # `$a=#'`: 3.6.0.48;
                           or expression_mode(s[stmt:i])):  # `$a=1+#'`: second fixer; `$a=$b#'`: review
            j = s.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            stmt = i + 1 if c in ";|&{(\r\n" else stmt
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
            if _CMD_RUN.fullmatch(t):  # review (bash-rules#7): also glued to other switches, `/q/c`, `/s/c`
                body = _unquote(" ".join(toks[i + 1:]))
                out.append(body)
                pieces = cmd_split(body)
                if len(pieces) > 1:
                    out.extend(pieces)
                out.extend(x for x in dict.fromkeys(y for p in pieces for y in cmd_statement_tails(p)) if x not in out)
                break
    return out


_CMD_RUN = re.compile(r"(?:/[a-z](?::\w*)?)*/[ckr]", re.I)
_CMD_COMPARE = {"equ", "neq", "lss", "leq", "gtr", "geq"}


def cmd_statement_tails(piece: str) -> list:
    """Review (bash-rules#7): the command cmd runs behind its own `if` and `for ... do` in a piece of a `cmd /c`
    text: `if [/i] [not] exist x.py python x.py`, `if 1==1 python x.py`, `if a equ b ...`, `if errorlevel 1 ...`,
    `if (...) (a) else python x.py`, `for %i in (1 2) do python x.py`, nested ones too. Where the `if` condition is
    not one cmd's grammar names, the text from each of its next 8 words on. Deny and ask candidates only."""
    out, todo = [], [piece]
    while todo and len(out) < 64:
        toks = _tokens(todo.pop().strip().lstrip("@"))
        word = toks[0].lower() if toks else ""
        tails = []
        if word == "for":
            depth = 0
            for k, t in enumerate(toks[1:], start=1):
                if t[:1] not in "'\"":
                    depth = max(0, depth + t.count("(") - t.count(")"))
                if depth == 0 and t.lower() == "do":
                    tails.append(toks[k + 1:])
                    break
        elif word == "if":
            k = 1
            while k < len(toks) and toks[k].lower() in ("/i", "not"):
                k += 1
            t0, t1 = (toks[k:k + 2] + ["", ""])[:2]
            if t0.lower() in ("exist", "defined", "errorlevel", "cmdextversion"):
                tails.append(toks[k + 2:])
            elif "==" in t0 and t0[:1] not in "'\"" and not t0.endswith("=="):
                tails.append(toks[k + 1:])
            elif t0.endswith("==") or t1.startswith("==") and t1 != "==":
                tails.append(toks[k + 2:])
            elif t1 == "==" or t1.lower() in _CMD_COMPARE:
                tails.append(toks[k + 3:])
            else:
                tails += [toks[j:] for j in range(k, min(len(toks), k + 8))]
            if tails and len(tails) == 1 and tails[0][:1] and tails[0][0].startswith("("):  # `if c (a) else b`
                depth = 0
                for j, t in enumerate(tails[0]):
                    depth += t.count("(") - t.count(")") if t[:1] not in "'\"" else 0
                    if depth <= 0:
                        if tails[0][j + 1:j + 2] and tails[0][j + 1].lower() == "else":
                            tails.append(tails[0][j + 2:])
                        break
        for tail in (" ".join(t) for t in tails if t):
            out.append(tail)
            todo.append(tail)
    return out


_WSL_VALUE = {"-d", "--distribution", "-u", "--user", "--cd", "--shell-type", "--distribution-id"}
_WSL_RUN = {"-e", "--exec", "--"}


def shell_payloads(segment: str) -> list:
    """3.6.0.48 (O244): the command text another shell runs when PowerShell starts it: the `-c` string of
    `sh|bash|zsh|dash|ksh [-opts] -c '...'` (also `.exe`, or named by its path), and the Linux command line of
    `wsl [-d x] [-u x] [--cd x] [-e|--exec|--] ...`. Text as written: a variable in it is not followed. [] for
    `wsl --list` and wsl's other own options, which run no command line."""
    toks = _tokens(segment.strip().lstrip("&.{(").strip().rstrip("})").strip())
    if not toks:
        return []
    head = _unquote(toks[0]).replace("\\", "/").rsplit("/", 1)[-1].lower()
    head = head[:-4] if head.endswith(".exe") else head
    if head in _wd._SHELLS:
        return [_unquote(body) for body in _wd.shell_c_payloads([head] + toks[1:])]  # also behind `-eo pipefail`
    if head != "wsl":
        return []
    i = 2 if toks[1:2] == ["~"] else 1  # second fixer: `wsl ~ python x` runs python in the Linux home
    while i < len(toks):
        low = toks[i].lower()
        if low in _WSL_RUN:
            i += 1
            break
        if low in _WSL_VALUE:
            i += 2
        elif low == "--system":
            i += 1
        elif low.startswith("-"):
            return []
        else:
            break
    return [" ".join(toks[i:])] if toks[i:] else []


_LIT = r"'(?:[^']|'')*'|\"(?:[^\"`$]|\"\"|`[^\r\n])*\""  # second fixer: "Ne`w" is the constant `New`
_LIT_RE = re.compile(_LIT)
_CONCAT_RE = re.compile(r"\s*(?:%s)(?:\s*\+\s*(?:%s))*\s*" % (_LIT, _LIT))
_FORMAT_RE = re.compile(r"\s*(%s)\s*-f\s*((?:%s)(?:\s*,\s*(?:%s))*)\s*" % (_LIT, _LIT, _LIT), re.I)
_CALL_GROUP = re.compile(r"[&.]\s*\$?\(")


def _lit_value(tok: str) -> str:
    q = tok[0]
    if q == '"':  # a backtick escapes (`` `w `` is `w`, `` `t `` a tab), `""` is one quote
        return re.sub(r'`(.)|""', lambda m: _PS_ESCAPES.get(m.group(1), m.group(1)) if m.group(1) else '"', tok[1:-1])
    return tok[1:-1].replace(q + q, q)


def _const_value(expr: str):
    """The text of a constant string expression: literals joined by `+`, or a format string `-f` literals
    (`"New" + "-Item"`, `'{0}-{1}' -f 'New','Item'`); None for any other expression."""
    while expr.strip().startswith("(") and _code_end(expr.strip(), 1) == len(expr.strip()) - 1:
        expr = expr.strip()[1:-1]
    if _CONCAT_RE.fullmatch(expr):
        return "".join(_lit_value(t) for t in _LIT_RE.findall(expr))
    m = _FORMAT_RE.fullmatch(expr)
    if not m:
        return None
    args = [_lit_value(t) for t in _LIT_RE.findall(m.group(2))]
    fmt = _lit_value(m.group(1))
    if any(int(k) >= len(args) for k in re.findall(r"\{(\d+)\}", fmt)):
        return None
    return re.sub(r"\{\{|\}\}|\{(\d+)\}", lambda x: args[int(x.group(1))] if x.group(1) else x.group(0)[0], fmt)


def _call_group(segment: str):
    """(the expression a call `& ( ... )` / `. $( ... )` names its command by, the text after the group), or None."""
    seg = segment.strip()
    seg = seg[_ASSIGNS.match(seg).end():]  # review (powershell#4): `$r = & ("New" + "-Item") x` calls it too
    m = _CALL_GROUP.match(seg)
    if not m:
        return None
    j = _code_end(seg, m.end())
    # review (powershell#4): a group its segment does not close (a line break cut it) is read as far as it goes
    return (seg[m.end():j], seg[j + 1:]) if j < len(seg) else (seg[m.end():], "")


def const_head(segment: str) -> str:
    """3.6.0.48 (a name built from constants): `& ("New" + "-Item") x` -> `New-Item x`, as PowerShell runs it. The
    segment unchanged when its call is not on such an expression (`& $name`, `& (Get-Command New-I*)`). Review
    (powershell#4): the name ends at the group, so a group or a variable right after it is an argument
    (`& ("New" + "-Item")(x)` -> `New-Item (x)`)."""
    got = _call_group(segment)
    name = _const_value(got[0]) if got else None
    return segment if not name else name + (" " if got[1][:1].strip() else "") + got[1]


def _constant_call(segment: str) -> bool:
    """A call on a group that runs no command and reads no variable, but that const_head cannot work out
    (`& ("New","Item" -join "-")`, `& ([char]78 + "ew-Item")`): its name is a constant Halo does not compute."""
    got = _call_group(segment)
    if not got or not got[0].strip() or _const_value(got[0]):
        return False
    # second fixer: a method or property on a literal or a type (`"New_Item".Replace("_","-")`, `[string]::Concat`)
    rest = re.sub(r"\[[\w.]+\]|-[A-Za-z]+|(?:\.|::)\w+", " ", _LIT_RE.sub(" ", got[0]))
    return not re.search(r"[A-Za-z_$@{`'\"]", rest)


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
    payload is a string (or base64) the matcher cannot scan. 3.6.0.48: also a call on a constant expression
    const_head cannot work out."""
    if _constant_call(segment):
        return True
    toks = _tokens(clean_head(segment))
    if not toks:
        return False
    head = _unquote(toks[0]).replace("\\", "/").rsplit("/", 1)[-1].lower()
    if head in _OPAQUE_HEADS:
        return True
    if head in _NESTED:
        return any(t.lower() in _OPAQUE_FLAGS for t in toks[1:])
    return False
