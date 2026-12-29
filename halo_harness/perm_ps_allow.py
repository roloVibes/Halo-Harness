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
string or a group. Curly quotes are read as quotes; the texts returned are the line's own. Leaf: reads text only.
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
             "function", "filter", "trap", "data", "class", "enum"}
_GOES_ON = re.compile(r"(?:else|elseif|catch|finally|while|until)(?![\w-])", re.I)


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


def nameable(word: str) -> bool:
    """A command word a `PowerShell(<word>:*)` rule can name: a cmdlet, a program, a path."""
    return bool(re.fullmatch(r"[\w.\\/:~+-]+", word)) and not word.startswith("-")


def _parse(s: str, i: int, closer, depth: int):
    if depth > DEPTH:
        raise _Unplaced
    pieces, cur, n, after = [], _Piece(i), len(s), False

    def cut(at: int, nxt: int) -> _Piece:
        cur.end = at
        pieces.append(cur)
        return _Piece(nxt)

    while i < n:
        c = s[i]
        if after and not c.isspace() and c != "#" and not s.startswith("<#", i):  # `if ($x) { 'a' } Remove-Item y`:
            after = False  # PowerShell runs a statement after a keyword's block or condition with no separator
            if c not in "{;|&\r\n" and c != closer and not _GOES_ON.match(s, i):
                cur = cut(i, i)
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
                _double(s, i + 3, cur, depth, m.start())
            cur.res.append(_S)
            i = m.end()
        elif c == "'":
            i = _single(s, i + 1)
            cur.res.append(_S)
        elif c == '"':
            i = _double(s, i + 1, cur, depth)
            cur.res.append(_S)
        elif c == "`":
            cur.res.append(" " if s[i + 1:i + 2] in ("\n", "\r") else _X)  # a line continues; an escaped character
            i += 2
        elif s.startswith("<#", i):
            j = s.find("#>", i + 2)
            if j < 0:
                raise _Unplaced
            cur.res.append(" ")
            i = j + 2
        elif c == "#" and (i == 0 or s[i - 1].isspace() or s[i - 1] in ";|&({"):
            m = _EOL.search(s, i)
            cur.res.append(" ")
            i = m.start() if m else n
        elif c == "#" and s[i - 1] in "'\")}],<>":
            m = _EOL.search(s, i)  # a comment or not: when reading it as code could hide a command, it is not placed
            if _HIDES.search(s, i + 1, m.start() if m else n):
                raise _Unplaced
            cur.res.append(c)
            i += 1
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
            sub, j = _parse(s, i + 2, s[i + 1] == "(" and ")" or "}", depth + 1)
            cur.subs.append((kind, sub))
            cur.res.append(_H if kind == "hash" else _G)
            i = j + 1
        elif c in "({":
            sub, j = _parse(s, i + 1, ")" if c == "(" else "}", depth + 1)
            cur.subs.append(("code", sub))
            call = c == "(" and re.search(r"\.(?:\w+|[\x01\x06]|\$\w+)$", "".join(cur.res[-64:]))
            cur.res.append(_B if c == "{" else (_M if call else _G))
            i = j + 1
            word = re.match(r"\s*([A-Za-z]+)", "".join(cur.res))
            after = bool(word) and word.group(1).lower() in _KEYWORDS
        elif c in ";\n\r" or s.startswith(("&&", "||"), i) or c == "|" or \
                (c == "&" and s[i - 1:i] != ">" and "".join(cur.res).strip()):  # a background `&` ends a statement
            step = 2 if s.startswith(("&&", "||"), i) else 1
            cur = cut(i, i + step)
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


def _double(s: str, i: int, cur: _Piece, depth: int, end=None) -> int:
    """Past the `"` that closes a double-quoted string; each `$( )` in it is a sub. With `end`: the text s[i:end] of
    an expanding here-string, which no quote closes."""
    stop = len(s) if end is None else end
    while i < stop:
        c = s[i]
        if c == "`":
            i += 2
        elif c == "$" and s[i + 1:i + 2] == "(":
            sub, j = _parse(s, i + 2, ")", depth + 1)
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
