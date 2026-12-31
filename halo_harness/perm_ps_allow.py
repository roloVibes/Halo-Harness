"""halo_harness.perm_ps_allow -- the commands of a PowerShell line an allow rule must cover (3.6.0.46 round four).

Allow rules were matched against the whole line, so `PowerShell(Get-ChildItem:*)` allowed
`Get-ChildItem | Remove-Item -Recurse` (deny and ask rules read every command: perm_ps). `read(line)` reads the line
as PowerShell reads it and returns every command an allow rule must name: each statement and pipeline element (the
pieces between `;`, `|`, `&&`, `||`, a background `&` and a line break, outside quotes, groups and blocks) and each
command inside `( )`, `$( )`, `@( )` and a script block `{ }`, also a `$( )` in a double-quoted string or an
expanding here-string, to any depth. A piece that is an expression running no command (variables and property reads
on them, numbers, strings, `$true`, operators written `-word`, `! + - * / % , ..`, an index) needs no rule; a
hashtable `@{ k = v }` in an argument passes when each value is such an expression, a string or a script block. None
when the reader cannot place the line: an unclosed quote, comment, group or block, nesting deeper than 16, or (in a
line of more than one command) a backtick or a quote in a command word, a call through `&` or `.` on a variable, a
string or a group; also (round five) a command whose arguments hold a method call (`Write-Output $x.Delete()`).
Curly quotes are read as quotes; the texts returned are the line's own. Leaf: reads text only.
`statements(line)` (round five) serves the deny side: the text of every command PowerShell runs in the line.
"""
from __future__ import annotations

import re
from typing import Optional

from halo_harness import perm_ps as _pa

DEPTH = 16
_S, _G, _B, _H, _M, _V, _X = "\x01", "\x02", "\x03", "\x04", "\x05", "\x06", "\x7f"  # a string, a group, ...
_EOL = re.compile(r"[\r\n]")  # PowerShell's line breaks
_STOP = re.compile(r"[-–—―]{2}%(?=\s|$)")  # the stop-parsing token
_HIDES = re.compile(r"['\"`@(){}<#]")
_CLOSE = {q: re.compile(r"[\r\n][ \t]*" + q + "@") for q in "\"'"}  # a lone CR ends a line too
_KEYWORDS = {"if", "elseif", "else", "foreach", "for", "while", "do", "until", "switch", "try", "catch", "finally",
             "function", "filter", "trap", "data", "class", "enum", "workflow", "configuration", "parallel", "sequence"}
_GOES_ON = re.compile(r"(?:else|elseif|catch|finally|while|until)(?![\w-])", re.I)
_WIDE_KEYWORDS = _KEYWORDS | {"param", "node"}  # `Node n { }` is a keyword inside a `configuration`
_LEAD = re.compile(r"\s*(?:\[[^\]]*\]\s*|:\w+\s+|(?:\$[\w:?]+|\x06)(?:\.\w+|\[[^\]]*\])*\s*[-+*/%]?=\s*)*"
                   r"([A-Za-z]+)(?=[\s\x02\x03\x05]|$)")  # `[int]$x = if (`, `:outer foreach (`, `[A()]param(`
_ASSIGN_END = re.compile(r"\s*(?:\[[^\]]*\]\s*)*(?:\$[\w:?]+|\x06)(?:\.\w+|\[[^\]]*\])*\s*[-+*/%]?=")  # `$a +=`
_DYN = re.compile(r"\s*[A-Za-z][\w-]*(?:\s+[^\s=;|&]+)?\s*")  # 3.6.0.48: `File f `, `Node $n ` in a configuration
_TAILS, _TAIL = 256, 1024  # the coarse reading: at most this many texts after a closer, each this long at most
_ASSIGNED = re.compile(r"(?:(?:\[[^\]]*\]\s*)*(?:\$\{[^}]*\}|\$[\w:?]+)(?:\.\w+|\[[^\]]*\])*\s*[-+*/%]?=(?!=)\s*)+"
                       r"(?=[A-Za-z_&.\\/])")  # an assignment whose value starts with a command word
_ENTRY = re.compile(r"(?:[\w-]+|'[^']*'|\"[^\"]*\")\s*=(?!=)\s*(?=[A-Za-z_&.\\/])")  # a hashtable entry, likewise
_IN = re.compile(r"(?:\$\{[^}]*\}|\$[\w:?]+)\s+in\s+(?=[A-Za-z_&.\\/])", re.I)  # `foreach ($l in Get-Content x)`
_RUNS = re.compile(r"(?:return|throw|exit)\s+(?=[A-Za-z_&.\\/])", re.I)  # `return Get-Content x` runs it too
_MEMBER_END = re.compile(r"\S(?:\.|::)$")  # a member's name is due
_FILLER = re.compile(r"(?:`(?:\r\n|[\r\n])|<#.*?#>|[ \t])+", re.S)  # what PowerShell reads past to find it


class _Unplaced(Exception):
    pass


class _Piece:
    __slots__ = ("start", "end", "res", "subs")

    def __init__(self, start: int) -> None:
        self.start, self.end, self.res, self.subs = start, start, [], []


def read(command: str) -> "Optional[tuple]":
    """(the texts of the commands that need an allow rule, whether the line is one command with nothing inside it:
    then the text is the whole line), or None when the reader cannot place the line."""
    s = command.translate(_pa._CURLY)  # one character for one: the indexes stay the line's own
    try:
        pieces = [p for p in _parse(s, 0, None, 0)[0] if "".join(p.res).strip()]
        if len(pieces) == 1 and not pieces[0].subs:
            return [command], True  # decided as on 3.6.0.45: the whole line
        out: list = []
        _walk(command, s, pieces, out)
        return out, False
    except _Unplaced:
        return None


def statements(command: str) -> tuple:
    """Round five (PS-rest), for deny and ask rules and the Read and Edit path rules: (the text of every statement
    and pipeline element PowerShell runs in the line, at any depth, as `read` cuts them, and also one that follows a
    keyword's block or condition after an assignment (`$x = if ($y) { 1 } Remove-Item z`), a loop label or
    `param( )`, the line after one that holds `--%`, and the command an assignment or a hashtable entry runs
    (`$c = Get-Content .env`, `@{ n = Remove-Item x }`), a `foreach` reads from (`foreach ($l in Get-Content x)`) and
    `return`, `throw` and `exit` are given; whether the line was placed). When the reader cannot place
    the line: coarser texts, the text after each `)` and `}` that closes at the top level (to its line's end, at most
    _TAILS of them, each cut at _TAIL characters) and each line of it (cut at CR and LF). Only ever added as
    candidates: a text too many refuses or asks, it never allows."""
    s = command.translate(_pa._CURLY)
    try:
        pieces = _parse(s, 0, None, 0, True)[0]
    except _Unplaced:
        return _coarse(command, s), False
    out: list = []
    _texts(command, pieces, out)
    return out, True


def _texts(raw: str, pieces: list, out: list, hash: bool = False) -> None:
    for p in pieces:
        text = raw[p.start:p.end].strip()
        if text:
            out.append(text)
            # what is assigned runs (`$x = Remove-Item y`, `@{n=...}`), and so does what a `foreach` reads from and
            # what `return`, `throw` and `exit` are given (`foreach ($l in Get-Content x)`, `return Get-Content x`)
            m = _ENTRY.match(text) if hash else (_ASSIGNED.match(text) or _IN.match(text) or _RUNS.match(text))
            if m:
                out.append(text[m.end():])
            for t in out[-2 if m else -1:]:  # review (powershell#4): a call on a constant name whose group holds a
                if _EOL.search(t) and _pa.const_head(t) != t:  # line break (`& ('New'+<LF>'-Item') x`), whole: the
                    out.append(_pa.const_head(t))  # caller cuts each text at its line breaks
        for kind, sub in p.subs:
            _texts(raw, sub, out, kind == "hash")


CAPPED = "\x00<past the coarse reading's caps>"  # 3.6.0.48: a text the reading did not take; the rules fail closed


def _coarse(raw: str, s: str) -> list:
    out, depth, i, n, capped = [], 0, 0, len(s), False
    while i < n:
        c, here = s[i], _pa.herestring_end(s, i)
        if here is not None:
            i = here
            continue
        if c in "'\"":
            j = i + 1
            while j < n and s[j] != c:
                j += 2 if c == '"' and s[j] == "`" else 1
            i = j + 1
            continue
        if c in "({":
            depth += 1
        elif c in ")}" and depth:
            depth -= 1
            if not depth:
                if len(out) >= _TAILS:
                    capped = True
                    break
                m = _EOL.search(s, i)
                end = m.start() if m else n
                capped = capped or end > i + 1 + _TAIL
                out.append(raw[i + 1:min(end, i + 1 + _TAIL)])
        i += 2 if c == "`" else 1
    return [t for t in (x.strip() for x in out + _EOL.split(raw)) if t] + ([CAPPED] if capped else [])


def nameable(word: str) -> bool:
    """A command word a `PowerShell(<word>:*)` rule can name: a cmdlet, a program, a path."""
    return bool(re.fullmatch(r"[\w.\\/:~+-]+", word)) and not word.startswith("-")


def _parse(s: str, i: int, closer, depth: int, wide: bool = False, conf: bool = False):
    """`wide` (round five, the deny side's reading): a keyword's statement may also follow an assignment, a loop label
    or an attribute, `param( )` is one too, and `--%` makes the rest text as PowerShell does; never in a pipe.
    `conf` (3.6.0.48, wide only): inside a `configuration` block, where a module's resource keyword
    (`File f { }`) is a keyword too: any `<word> [<name>] { }` there ends its statement."""
    if depth > DEPTH:
        raise _Unplaced
    pieces, cur, n, after, piped = [], _Piece(i), len(s), False, False

    def cut(at: int, nxt: int) -> _Piece:
        cur.end = at
        pieces.append(cur)
        return _Piece(nxt)

    while i < n:
        c = s[i]
        if after and not c.isspace() and c != "#" and not s.startswith("<#", i):  # `if ($x) { 'a' } Remove-Item y`:
            after = False  # PowerShell runs a statement after a keyword's block or condition with no separator
            if c not in "{;|&\r\n" and c != closer and not _GOES_ON.match(s, i):
                cur, piped = cut(i, i), False
        if c == closer:
            break
        if c in ")}":
            raise _Unplaced  # it closes nothing
        here = _pa.herestring_end(s, i)
        if here is not None:
            m = _CLOSE[s[i + 1]].search(s, i + 2)
            if m is None:
                raise _Unplaced
            if s[i + 1] == '"':
                _double(s, i + 3, cur, depth, m.start(), wide)
            cur.res.append(_S)
            i = m.end()
        elif c == "'":
            i = _single(s, i + 1)
            cur.res.append(_S)
        elif c == '"':
            i = _double(s, i + 1, cur, depth, None, wide)
            cur.res.append(_S)
        elif c == "`" and s[i + 1:i + 2] not in ("\n", "\r"):
            cur.res.append(_X)  # an escaped character
            i += 2
        elif c == "`" or s.startswith("<#", i):  # a line continues; a comment
            j = i + 2 if c == "`" else s.find("#>", i + 2) + 2
            if j < 2:
                raise _Unplaced
            if _MEMBER_END.search("".join(cur.res[-3:])):  # `$x.`<LF>Delete()`, `$x.<#c#>Delete()`: PowerShell
                j = _FILLER.match(s, i).end()  # reads the member's name across it, so no gap is put there
            else:
                cur.res.append(" ")
            i = j
        elif c == "#" and (i == 0 or s[i - 1].isspace() or s[i - 1] in ";|&({"):
            m = _EOL.search(s, i)
            cur.res.append(" ")
            i = m.start() if m else n
        elif c == "#" and (s[i - 1] in "'\")}],<>" or s[i - 1] == "=" and _ASSIGN_END.fullmatch("".join(cur.res))
                           or s[i - 1] in "+-*/%," and _ASSIGN_END.match("".join(cur.res))  # `$a=1+#'`: fixer 2
                           or _pa.expression_mode("".join(cur.res))):  # `$a=$b#'`, `$b#'`: review (powershell#5)
            # 3.6.0.48: after an assignment's `=` (`$a=#'`) PowerShell reads a comment; in an argument (`?a=#b`) not
            m = _EOL.search(s, i)  # a comment or not: when reading it as code could hide a command, it is not placed
            if _HIDES.search(s, i + 1, m.start() if m else n):
                raise _Unplaced
            cur.res.append(c)
            i += 1
        elif _STOP.match(s, i) and (i == 0 or s[i - 1].isspace()) and wide:
            j, quoted = i + 3, False  # text to a line break, or to a `|` outside a `"` section (PowerShell's parser)
            while j < n and s[j] not in "\r\n" and (quoted or s[j] != "|"):
                quoted ^= s[j] == '"'
                j += 1
            cur.res.append(_S)
            i = j
        elif _STOP.match(s, i) and (i == 0 or s[i - 1].isspace()):
            m = re.compile(r"[\r\n|]").search(s, i)  # `--%`: PowerShell reads the rest, to a line break or `|`, as
            rest = s[i + 3:m.start() if m else n]  # text; it is placed only when read as code it is one piece too
            if rest.rstrip().endswith("`") or len(_parse(rest, 0, None, depth)[0]) > 1:
                raise _Unplaced
            cur.res.append(c)
            i += 1
        elif c == "$" and s[i + 1:i + 2] == "{":
            j = i + 2
            while j < n and s[j] != "}":
                j += 2 if s[j] == "`" else 1
            if j >= n:
                raise _Unplaced
            cur.res.append(_V)
            i = j + 1
        elif c in "$@" and s[i + 1:i + 2] in ("(", "{") and \
                (c == "$" or not (s[i - 1:i].isalnum() or s[i - 1:i] in tuple("_.:/\\~@"))):  # `stash@{0}`: a word
            kind = "hash" if s[i:i + 2] == "@{" else "code"
            sub, j = _parse(s, i + 2, s[i + 1] == "(" and ")" or "}", depth + 1, wide)
            cur.subs.append((kind, sub))
            cur.res.append(_H if kind == "hash" else _G)
            i = j + 1
        elif c in "({":
            lead = "".join(cur.res)
            dyn = wide and c == "{" and bool(re.match(r"\s*(?:\[[^\]]*\]\s*)*configuration\s", lead, re.I) or conf and _DYN.fullmatch(lead))
            sub, j = _parse(s, i + 1, ")" if c == "(" else "}", depth + 1, wide, dyn)
            cur.subs.append(("code", sub))
            call = c == "(" and re.search(r"(?:\.|::)(?:\w+|[\x01\x02\x06]|\$\w+)$", "".join(cur.res[-64:]))
            cur.res.append(_B if c == "{" else (_M if call else _G))
            i = j + 1
            word = re.match(_LEAD if wide else r"\s*([A-Za-z]+)", "".join(cur.res))
            after = (bool(word) and word.group(1).lower() in (_WIDE_KEYWORDS if wide else _KEYWORDS) or dyn) and \
                not (wide and piped)  # after `|`, `foreach` and `if` are commands (ForEach-Object's alias, ...)
        elif c in ";\n\r" or s.startswith(("&&", "||"), i) or c == "|" or \
                (c == "&" and s[i - 1:i] != ">" and "".join(cur.res).strip()  # a background `&` ends a statement;
                 and not (wide and _ASSIGN_END.fullmatch("".join(cur.res).rstrip()))):  # `$r = & x`: a call (review)
            step = 2 if s.startswith(("&&", "||"), i) else 1
            cur, piped = cut(i, i + step), c == "|" and step == 1
            i += step
        else:
            cur.res.append(" " if c.isspace() else (c if c >= " " else _X))
            i += 1
    if closer is not None and i >= n:
        raise _Unplaced  # never closed
    cut(i, i)
    return pieces, i


def _single(s: str, i: int) -> int:
    while i < len(s):
        if s[i] == "'":
            if s[i + 1:i + 2] != "'":
                return i + 1
            i += 1
        i += 1
    raise _Unplaced


def _double(s: str, i: int, cur: _Piece, depth: int, end=None, wide: bool = False) -> int:
    """Past the `"` that closes a double-quoted string; each `$( )` in it is a sub. With `end`: the text s[i:end] of
    an expanding here-string, which no quote closes."""
    stop = len(s) if end is None else end
    while i < stop:
        c = s[i]
        if c == "`":
            i += 2
        elif c == "$" and s[i + 1:i + 2] == "(":
            sub, j = _parse(s, i + 2, ")", depth + 1, wide)
            if j >= stop:
                raise _Unplaced
            cur.subs.append(("code", sub))
            i = j + 1
        elif c == '"' and end is None:
            if s[i + 1:i + 2] != '"':
                return i + 1
            i += 2
        else:
            i += 1
    if end is None:
        raise _Unplaced
    return end


def _walk(raw: str, s: str, pieces: list, out: list) -> None:
    for p in pieces:
        res = "".join(p.res).strip()
        if res and not _is_expr(res):
            _check_head(s[p.start:p.end].strip())
            if _arg_call(res):
                raise _Unplaced  # round five: PowerShell evaluates a method call in a command's arguments
            out.append(raw[p.start:p.end].strip())
        _walk_subs(raw, s, p, out)


def _walk_subs(raw: str, s: str, p: _Piece, out: list) -> None:
    for kind, sub in p.subs:
        if kind != "hash":
            _walk(raw, s, [q for q in sub if "".join(q.res).strip()], out)
            continue
        for entry in sub:  # `@{ name = value; ... }`: each value an expression, a string or a script block
            res = "".join(entry.res).strip()
            if not res:
                continue
            m = re.match(r"(?:[A-Za-z_][\w-]*|\x01|\d+)\s*=(?!=)\s*", res)
            if not m or not (res[m.end():] == _B or _is_expr(res[m.end():])):
                raise _Unplaced
            _walk_subs(raw, s, entry, out)


def _check_head(text: str) -> None:
    m = re.match(r"(?:&|\.(?=[\s$'\"(@{]))\s*", text)  # a call operator, a dot-source
    rest = text[m.end():] if m else text
    if m and (not rest or rest[0] in "$'\"(@"):
        raise _Unplaced  # a call on a variable, a string or a group: which command runs is not in the text
    word = re.match(r"[^\s(){};|]*", rest).group(0)
    if any(ch in word for ch in "`'\""):
        raise _Unplaced


_VALUE = re.compile(r"\$(?:[A-Za-z_]\w*(?::\w+)?|\d+|[?^$_])|[\x01\x02\x06]|"
                    r"(?:0x[0-9a-f]+|\d+(?:\.\d+)?(?:e[+-]?\d+)?)[ld]?(?:kb|mb|gb|tb|pb)?(?!\w)", re.I)
_OP = re.compile(r"\.\.|-[A-Za-z]+(?![\w-])|[!+\-*/%,]")
_MEMBER = re.compile(r"\.(?:\w+|\x01|\$\w+)")
_ROOT = re.compile(r"\$(?:[A-Za-z_]\w*(?::\w+)?|\d+|[$^?])\??|[\x01-\x06]")  # a variable, a string, a group, ...
_LINK = re.compile(r"\??(?:\.|::)(?:\w+|[\x01\x02\x06]|\$\w+)")  # `.Name`, `::Name`, `.'Name'`, `.$name`, `.(expr)`
_CALL = re.compile(r"(?:\.|::)(?:\w+|[\x01\x02\x06]|\$\w+)[\x03\x05]")


def _arg_call(res: str) -> bool:
    """Round five (PS-rest): whether a command's arguments hold a method call as PowerShell reads one there (its
    parser gives an InvokeMemberExpressionAst): a variable, a string, a group, a hashtable or a block, then members
    and indexes, then `(` or `{` right after a member name (`$x.Delete()`, `$t::Delete('x')`,
    `(Get-Date).AddDays(1)`, `$a[$x.M()]`). A bare word that only looks like one is text there
    (`[IO.File]::Delete('x')`, `a.b(1)`, `$HOME\\a.ps1(1)`), and so is what follows `--%`. The value is looked for
    wherever it stands, also in the middle of a word (`--opt=$x.M(1)`), where PowerShell reads text: that asks about
    a line more, never about one fewer."""
    if _VALUE.match(res) or res[:1] in "\x03\x04\x05-![+,":
        return False  # an expression, not a command
    args, done = re.split(r"(?<!\S)[-–—―]{2}%(?!\S)", res, maxsplit=1)[0], 0
    # wherever a value starts, not only after a space or a comma: PowerShell starts a new argument right after a
    # redirection operator, a closing bracket or a closing quote too (`>$x.M()`, `(1)$x.M()`, `"a"$x.M()`)
    for start in re.finditer(r"[$\x01-\x06]", args):
        if start.start() < done:
            continue  # inside an index that was searched whole
        m = _ROOT.match(args, start.start())
        i = m.end() if m else len(args)
        while i < len(args):
            link = _LINK.match(args, i)
            if link:
                if args[link.end():link.end() + 1] in ("\x03", "\x05"):
                    return True
                i = link.end()
            elif args[i] == "[":
                depth, j = 0, i
                while j < len(args):
                    depth += {"[": 1, "]": -1}.get(args[j], 0)
                    if depth == 0:
                        break
                    j += 1
                if _CALL.search(args, i, j):
                    return True
                i, done = j + 1, max(done, j)
            else:
                break
    return False


def _is_expr(r: str) -> bool:
    """An expression that runs no command (strings, groups and blocks already taken out of r)."""
    if not r.strip() or "++" in r or "--" in r:
        return False
    i, n, after_value = 0, len(r), False
    while i < n:
        if r[i].isspace():
            i, after_value = i + 1, False
            continue
        if after_value and r[i] == "." and not r.startswith("..", i):
            m = _MEMBER.match(r, i)
        elif after_value and r[i] == "[":
            depth, j = 0, i
            while j < n:
                depth += {"[": 1, "]": -1}.get(r[j], 0)
                if depth == 0:
                    break
                j += 1
            if j >= n or not _is_expr(r[i + 1:j]):
                return False
            i = j + 1
            continue
        else:
            m = _VALUE.match(r, i)
            if m is None:
                m = _OP.match(r, i)
                if m is None:
                    return False
                i, after_value = m.end(), False
                continue
        if m is None:
            return False
        i, after_value = m.end(), True
    return True
