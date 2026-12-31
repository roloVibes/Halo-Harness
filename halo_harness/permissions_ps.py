r"""halo_harness.permissions_ps -- Read / Edit path rules gate the PowerShell tool's readers and writers (Halo 3.3.14.0
R2, REVIEW #13 PERMS-7; the Bash half is permissions.py `_bash_read_deny_hit` / `_bash_write_deny_hit`).

    read_hit(engine, command, action="deny") -> Rule | None    a reader (Get-Content / cat / gc / type, Select-String,
        Import-Csv, Copy-Item's source, Move-Item's source, [IO.File]::Read* / Open* / Copy) on a path a Read rule of
        `action` names; a recursive Copy-Item walks its folder (bounded)
    write_hit(engine, command) -> Rule | None   a writer (Set-Content, Add-Content, Out-File, Clear-Content, New-Item,
        Remove-Item, Copy-Item / Move-Item, `>` / `>>` redirections, [IO.File]::Write* / Append* / Delete / Move / ...) on
        a path an Edit / Write deny rule names

Each segment (`;`, `|`, `&&`, script blocks, `powershell -Command` / `cmd /c` payloads) is read with the cwd in effect
at its point (`cd` / `Set-Location` / `sl` / `pushd` move it; after an unresolvable one a relative word meets the first
rule, as for Bash; 3.6.0.48). `~`, `$HOME`, `$env:USERPROFILE`, `$PWD` expand; a word with any other `$` is taken to hit
the first rule (it cannot be checked), a reader's and (3.6.0.48) a writer's. A wildcard word is read as PowerShell reads
it (`_ps_glob`); a folder a remove / move / rename takes away is held with every file in it (3.6.0.48). `\\?\` and
`\\host\C$\` spellings are normalised by the engine's path matcher. Nothing runs when no Read / Edit path rule exists.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

from halo_harness import perm_ps as _pa

READERS = {"get-content", "select-string", "import-csv", "copy-item", "move-item",
           "format-hex", "fhx", "import-clixml", "import-powershelldatafile", "rename-item", "ren", "rni"}  # 3.4.1.2
WRITERS = {"set-content", "add-content", "out-file", "clear-content", "new-item", "remove-item", "copy-item",
           "move-item", "tee-object", "tee", "rename-item", "ren", "rni", "export-clixml", "export-csv"}  # 3.4.1.2
#: 3.4.1.2 (ENGINE-4): `Get-Item .env | Get-Content` -- an item cmdlet's path read by the reader it is piped into
_ITEM = {"get-item", "gi", "get-childitem", "resolve-path", "rvpa", "get-itemproperty"}
_PIPED_READER = re.compile(r"\|\s*(?:get-content|gc|cat|type|format-hex|fhx|select-string|sls|import-csv|ipcsv|"
                           r"import-clixml)\b", re.IGNORECASE)
_DRIVE_VAR = re.compile(r"\$\{([A-Za-z]:[^}]*)\}")  # `${C:\path}` reads (or, assigned, writes) the file
_NEWIO = re.compile(r"""(?:\[(?:System\.)?IO\.(\w+)\]::new|New-Object\s+(?:-TypeName\s+)?(?:System\.)?IO\.(\w+)"""
                    r"""(?:\s+-ArgumentList)?)\s*\(?\s*("[^"]*"|'[^']*')""", re.IGNORECASE)
_IO_READ = {"streamreader", "filestream", "binaryreader", "fileinfo"}
_IO_WRITE = {"streamwriter", "filestream", "binarywriter"}
_CD = {"set-location", "push-location", "pushd"}
_NOT_PATHS = {"-value", "-encoding", "-pattern", "-totalcount", "-tail", "-head", "-first", "-delimiter", "-filter",
              "-include", "-exclude", "-stream", "-inputobject", "-itemtype", "-type", "-readcount", "-width",
              "-variable", "-count", "-offset", "-depth"}
_SWITCHES = {"-raw", "-force", "-recurse", "-wait", "-nonewline", "-append", "-noclobber", "-passthru", "-asbytestream",
             "-whatif", "-confirm", "-simplematch", "-casesensitive", "-quiet", "-list", "-notmatch", "-allmatches",
             "-container"}
_REDIRECT = re.compile(r"""(?:^|[\s;|])[1-6*]?>>?\s*("[^"]*"|'[^']*'|[^\s;|&>]+)""")
_IOFILE = re.compile(r"""\[(?:System\.)?IO\.(File|Directory)\]::(\w+)\(([^)]*)\)""", re.IGNORECASE)
_STR = re.compile(r""""([^"]*)"|'([^']*)'""")
_LONG = re.compile(r"^[\\/]{2}[?.][\\/](UNC[\\/])?", re.IGNORECASE)  # 3.6.0.48: `\\?\` / `\\.\` (and `UNC\`)
_SHARE = re.compile(r"^[\\/]{2}(?:\?[\\/]UNC[\\/])?[^\\/]+[\\/][A-Za-z]\$(?=[\\/]|$)", re.IGNORECASE)


def _head(tokens: list) -> str:
    from halo_harness.permissions import canonicalize_powershell
    # round two: an empty first word (`'' ''`, `“” “”`) is no command name, not an IndexError
    return (canonicalize_powershell(_pa._unquote(tokens[0])).split() or [""])[0].lower() if tokens else ""


def _split(tok: str) -> list:
    """A word's comma-separated parts, unquoted. 3.6.0.48 (second fixer): a group or a splat (`(Join-Path $d .env)`,
    `@p`) names a path Halo cannot place: one word with a `$`, which `_targets` reads as opaque."""
    if tok.startswith(("(", "@")) and not tok.startswith(("@'", '@"')):
        return ["$" + tok]
    return [w for w in _pa._unquote(tok).split(",") if w.strip()]


def _args(tokens: list) -> "tuple[list, list, bool]":
    """(the words that may name a path, the -Destination words, -Recurse given)."""
    out, dest, recurse, take = [], [], False, None
    for tok in tokens:
        words = _split(tok)
        if take is not None:
            (dest if take == "-destination" else out).extend(words if take not in _NOT_PATHS else [])
            take = None
            continue
        low = tok.lower()
        if low.startswith("-") and len(low) > 1 and not low[1].isdigit():
            name, colon, glued = low.partition(":")
            recurse = recurse or name == "-recurse"
            # review (powershell#2): a switch's value (`-Confirm:$false`, `-Verbose:$true`) names no path
            if colon and name not in _NOT_PATHS and name not in _SWITCHES and glued not in ("$true", "$false"):
                (dest if name == "-destination" else out).append(tok.split(":", 1)[1])
            elif not colon and name not in _SWITCHES:
                take = name  # the next word is its value: checked unless the parameter takes no path
            continue
        out += words
    return out, dest, recurse


#: 3.6.0.48: writers whose second positional word is no path (Set-Content / Add-Content's -Value, Out-File's -Encoding,
#: Export-Csv's -Delimiter): a `$var` there is no write target Halo cannot place
_VALUE_AT_1 = {"set-content", "add-content", "out-file", "export-csv"}
_PATH_PARAMS = ("-path", "-literalpath", "-filepath", "-pspath")


def _values(tokens: list) -> list:
    """3.6.0.48: the positional words of a `_VALUE_AT_1` writer that PowerShell binds to its value, not its path (all
    of them when the path is given by name, else all but the first)."""
    pos, named, take, path = [], [], None, False
    for tok in tokens:
        if take is not None:
            (named if take else []).append(tok)
            take = None
            continue
        low = tok.lower()
        if low.startswith("-") and len(low) > 1 and not low[1].isdigit():
            name, colon, glued = low.partition(":")
            is_path = name == "-lp" or any(len(name) > 2 and p.startswith(name) for p in _PATH_PARAMS)
            if is_path and colon:
                named.append(tok.split(":", 1)[1])
            path = path or is_path
            take = is_path if not colon and name not in _SWITCHES else None
            continue
        pos.append(tok)
    split = lambda ts: [w for t in ts for w in _split(t)]  # noqa: E731
    named_path = split(named) if path else split(pos[:1])
    return [w for w in split(pos if path else pos[1:]) if w not in named_path]  # a word that is also the path: a path


def _expand(word: str, cwd) -> str:
    w = word.strip().strip("'\"")
    home = os.path.expanduser("~")
    for pre in ("${env:USERPROFILE}", "$env:USERPROFILE", "${env:HOME}", "$env:HOME", "${HOME}", "$HOME", "~"):
        if w == pre or w.lower().startswith(pre.lower() + "/") or w.lower().startswith(pre.lower() + "\\"):
            return home + w[len(pre):]
    for pre in ("${PWD}", "$PWD", "$pwd"):
        if cwd is not None and (w == pre or w.startswith((pre + "/", pre + "\\"))):
            return str(cwd) + w[len(pre):]
    return w


class _Folder(str):
    """3.6.0.48: the literal folder of a wildcard word whose files Halo cannot all list (more than 200, or none)."""


def _ps_glob(pattern: str) -> tuple:
    """3.6.0.48: (up to 200 files and folders a PowerShell wildcard word names, read as PowerShell reads it: `*` and
    `?` also start a dot name, `[ ]` is a set or a range with no negation, a backtick escapes, case is ignored; the
    word itself when it names nothing here or more than 200 (or the walk passes 20000 names), else None)."""
    parts = pattern.replace("\\", "/").split("/")
    wild = lambda p: any(c in p for c in "*?[")  # noqa: E731
    i = next((k for k, p in enumerate(parts) if wild(p)), len(parts))
    root = "/".join(parts[:i]) or "/"
    found, seen = [root + "/" if root.endswith(":") else root], 0
    for part in parts[i:]:
        if not part:
            continue
        if not wild(part):
            found = [os.path.join(f, part) for f in found if os.path.exists(os.path.join(f, part))]
            continue
        try:
            rx, nxt = re.compile(_ps_wild_rx(part), re.IGNORECASE | re.DOTALL), []
        except re.error:  # second fixer: a set Halo's regex refuses (`[z-a]`): the word itself, held by its folder
            return [], pattern
        for f in found:
            try:
                names = os.listdir(f)
            except OSError:
                continue
            seen += len(names)
            if seen > 20000:
                return [], pattern
            nxt += [os.path.join(f, n) for n in sorted(names) if rx.fullmatch(n)]
        found = nxt
    if not found or len(found) > 200:
        return found[:200], pattern
    return found, None


def _ps_wild_rx(part: str) -> str:
    out, k = [], 0
    while k < len(part):
        c = part[k]
        if c == "`" and k + 1 < len(part):
            out.append(re.escape(part[k + 1]))
            k += 2
            continue
        if c == "[":
            end = part.find("]", k + 2)
            if end > k:
                body = part[k + 1:end].replace("\\", "\\\\").replace("^", "\\^").replace("[", "\\[")
                out.append("[" + body + "]")
                k = end + 1
                continue
        if c != "*" or not out or out[-1] is not None:  # review (powershell#0): a star is a None mark, runs as one
            out.append(None if c == "*" else "." if c == "?" else re.escape(c))
        k += 1
    # as fnmatch.translate: the text after each star up to the next one is found atomically (a lookahead and a
    # backreference), so a word with many stars against a long name stays linear instead of backtracking for minutes
    res, k, g = [], 0, 0
    while k < len(out) and out[k] is not None:
        res.append(out[k])
        k += 1
    while k < len(out):
        k += 1
        chunk = []
        while k < len(out) and out[k] is not None:
            chunk.append(out[k])
            k += 1
        if k < len(out):
            g += 1
            res.append(f"(?=(?P<s{g}>.*?{''.join(chunk)}))(?P=s{g})")
        else:
            res.append(".*" + "".join(chunk))
    return "".join(res)


def _for_rules(pattern: str) -> str:
    """A PowerShell wildcard word as the folder-rule check reads it (fnmatch's `[!x]` / `[^x]` negate; PowerShell's
    `[!x]` and `[^x]` are sets): the `!` or `^` moved to the end of its set."""
    return re.sub(r"\[([!^])([^\]]+)\]", r"[\2\1]", pattern)


def _targets(word: str, cwd) -> "Optional[list]":
    """The paths a word names ([] when it names nothing, None when it is opaque: `$var`, or relative after a folder
    change Halo cannot follow; a `_Folder` beside the files a wildcard word names when they cannot all be listed)."""
    w = _expand(word, cwd)
    if not w or w in ("-", "&1", "&2", "$null"):
        return []
    if any(ch in _SHARE.sub("", w) for ch in "$`"):  # an admin share's `C$` is a name, not a variable
        return None
    if os.name != "nt":
        w = w.replace("\\", "/")
    rooted = Path(w).is_absolute() or w.startswith(("/", "\\"))
    if not rooted and cwd is None:
        return None  # 3.6.0.48: after a folder change Halo cannot follow (`Set-Location $d`), as for Bash
    full = w if rooted else str(Path(cwd) / w)
    lead = _LONG.match(full)  # `\\?\C:\x`: its `?` is no wildcard (the engine's matcher reads the spelling)
    if any(ch in full[lead.end() if lead else 0:] for ch in "*?["):
        found, unsure = _ps_glob(full if not lead else ("//" if lead.group(1) else "") + full[lead.end():])
        return found + ([_Folder(_for_rules(unsure))] if unsure is not None else [])
    return [full]


def _units(command: str, cwd, depth: int = 0, whole: bool = True) -> list:
    from halo_harness.permissions import split_powershell_segments
    from halo_harness import perm_ps_allow as _psa
    out, seen = [], set()

    def walk(segs: list, cwd):
        for seg in segs:
            seg = _pa.const_head(_pa.unescape_head(seg))  # 3.6.0.46 (perms:P6): `G`et-Content` is Get-Content;
            # 3.6.0.48: `& ("Get" + "-Content") x` is Get-Content
            tokens = _pa._tokens(_pa.clean_head(seg))
            if _head(tokens) in _CD:
                words = _args(tokens[1:])[0]
                got = [g for g in (_targets(words[0], cwd) or []) if not isinstance(g, _Folder)] if words else []
                # second fixer: with no word the location comes in through the pipeline (`'x' | Set-Location`), or
                # is the home (PowerShell 7's `cd`): a folder change Halo cannot follow, as a group's (`(Join-Path`)
                cwd = Path(got[0]) if got else None
                continue
            if (seg, cwd) in seen:
                continue
            seen.add((seg, cwd))
            out.append((seg, cwd))
            if depth < 3:
                for payload in _pa.payloads(seg) + _pa.start_process_targets(seg):
                    out.extend(_units(payload, cwd, depth + 1))
        return cwd

    start, cwd = cwd, walk(split_powershell_segments(command), cwd)
    # round five (PS-rest): again over each command PowerShell runs as a statement of the line (after a keyword's
    # block, a lone CR, `--%`), each folder change in its own order; for the whole line, each payload, and the bodies
    # of a line the reader cannot place (a placed line's reading already holds every body's commands)
    texts, placed = _psa.statements(command) if whole else ([], True)
    walk([x for t in texts for x in split_powershell_segments(t)], start)
    if depth < 3:
        found = _pa.bodies(command)  # 3.6.0.46 round two (M7): also each `$( )` inside a double-quoted string
        for body in found + [b for b in _pa.string_bodies(command) if b not in found]:
            out += _units(body, cwd, depth + 1, not placed)
    alt = _pa.as_read(command)  # round two (M7): curly quotes read as quotes, comments as comments; never fewer
    if alt != command:
        out += _units(alt, cwd, depth, False)
    return out


def _words(seg: str, cwd, read: bool, command: str = "") -> "tuple[list, bool, list, list]":
    """(words naming a path this segment reads (`read`) or writes, whether a folder operand is walked, the written
    words a remove / move / rename takes away whole, the written words that may be a value, not a path)."""
    tokens = _pa._tokens(_pa.clean_head(seg))
    head, words, walk, gone, values = _head(tokens), [], False, [], []
    if head in (READERS if read else WRITERS):
        args, dest, recurse = _args(tokens[1:])
        if head in ("copy-item", "move-item"):
            if not dest and len(args) > 1:
                args, dest = args[:-1], args[-1:]
            # a copy reads its sources and writes its destination; a move also takes its sources away
            into = []
            if not read:  # 3.6.0.48 (L1081b): into a folder, each source lands below it by its own name
                into = [str(Path(_pa._unquote(d)) / Path(_pa._unquote(a)).name) for d in dest if any(
                    os.path.isdir(t) for t in (_targets(d, cwd) or [])) for a in args]
                gone = args if head == "move-item" else []
            args = args if read else dest + (args if head == "move-item" else []) + into
        words, walk = args, read and head == "copy-item" and recurse
        if not read and head == "remove-item":
            gone = args
        values = _values(tokens[1:]) if not read and head in _VALUE_AT_1 else []
        if head in ("rename-item", "ren", "rni"):  # second fixer: `-NewName b2 -Path build` names the item by name
            args = _rename_args(tokens[1:]) or args
        if head in ("rename-item", "ren", "rni") and len(args) > 1:  # the new name sits beside the item
            words = args[:1] if read else args[:1] + [str(Path(_pa._unquote(args[0])).parent / _pa._unquote(args[1]))]
        if not read and head in ("rename-item", "ren", "rni"):
            gone = args[:1]
    elif read and head in _ITEM and _PIPED_READER.search(command or ""):
        words = _args(tokens[1:])[0]
    if not read:
        # 3.6.0.48: a `>` inside a quoted string (`Write-Output "a > $b"`) redirects nothing: its `$` word is no
        # target Halo cannot place (a literal word there is held as before). Review (powershell#3): dropped by its
        # place in the line, not by its text, so a real `$f` target of the same text is still held
        quoted = _quoted_spans(seg)
        words += [m.group(1) for m in _REDIRECT.finditer(seg) if "$" not in m.group(1)
                  or not any(a <= m.start(1) - 1 < b for a, b in quoted)]
    words += _DRIVE_VAR.findall(seg) if (read or re.search(r"\$\{[A-Za-z]:[^}]*\}\s*=(?!=)", seg)) else []
    for kind_a, kind_b, name in _NEWIO.findall(seg):
        if (kind_a or kind_b).lower() in (_IO_READ if read else _IO_WRITE):
            words.append(name)
    for kind, method, inner in _IOFILE.findall(seg):
        m, folder = method.lower(), kind.lower() == "directory"  # 3.6.0.48: [IO.Directory]::Delete / Move / Create*
        names = [a or b for a, b in _STR.findall(inner)]
        if read and not folder and (m.startswith(("read", "open")) or m == "copy"):
            words += names[:1]
        if not read and not m.startswith(("read", "exists", "get", "enumerate")) and m != "setcurrentdirectory":
            words += names if m in ("move", "replace") else names[-1:] if m == "copy" else names[:1]
            gone += names[:1] if folder and m in ("delete", "move") else []
    return words, walk, gone, values


def _rename_args(tokens: list) -> list:
    """Second fixer: Rename-Item's [item, new name] as PowerShell binds them (`-Path` / `-LiteralPath` / `-PSPath` /
    `-LP` and `-NewName` by name or by a prefix of them, the rest by position: the item first); [] when it names
    neither by name."""
    item, new, pos, take = [], [], [], None
    for tok in tokens:
        if take is not None:
            take.extend(_split(tok))
            take = None
            continue
        low = tok.lower()
        if low.startswith("-") and len(low) > 1 and not low[1].isdigit():
            name, colon, _ = low.partition(":")
            to = new if len(name) > 1 and "-newname".startswith(name) else item if name == "-lp" or any(
                len(name) > 2 and p.startswith(name) for p in _PATH_PARAMS) else None
            if to is not None and colon:
                to.extend(_split(tok.split(":", 1)[1]))
            elif to is not None:
                take = to
            elif not colon and name not in _SWITCHES:
                take = []  # another parameter's value
            continue
        pos.extend(_split(tok))
    if not item and not new:
        return []
    item = item or pos[:1]
    new = new or [w for w in pos if w not in item][:1]
    return item[:1] + new[:1]


def _quoted_spans(seg: str) -> list:
    """3.6.0.48: the (start, end) spans of a segment's quoted strings, as PowerShell closes them (`''` inside single
    quotes, a backtick escapes inside double ones)."""
    spans, k, n = [], 0, len(seg)
    while k < n:
        q = seg[k]
        if q == "`":  # second fixer: an escaped quote outside a string (`` `"x > $f ``) opens no string
            k += 2
            continue
        if q not in "'\"":
            k += 1
            continue
        j = k + 1
        while j < n:
            if q == '"' and seg[j] == "`":
                j += 2
                continue
            if seg[j] == q:
                if j + 1 < n and seg[j + 1] == q:
                    j += 2
                    continue
                break
            j += 1
        spans.append((k, j + 1))
        k = j + 1
    return spans


def _hit(engine, command: str, rules: list, tool: str, action: str, read: bool):
    from halo_harness.perm_ps_allow import CAPPED
    for seg, cwd in dict.fromkeys(_units(command, engine.cwd)):  # round five: each once (the first hit is the same)
        if seg == CAPPED:  # 3.6.0.48 (L1124b): a text past the coarse reading's caps meets the first rule
            hit = rules[0] if read else next((r for r in rules if not r.negated), None)
            if hit is not None:
                return hit
            continue
        words, walk, gone, values = _words(seg, cwd, read, command)
        for word in words:
            paths = _targets(word, cwd)
            if paths is None:  # `$var`: a path that cannot be checked counts as a hit (as for Bash; a writer's: 3.6.0.48)
                hit = rules[0] if read else None if word in values else next((r for r in rules if not r.negated), None)
                if hit is not None:
                    return hit
                continue
            for p in paths:
                if isinstance(p, _Folder):  # 3.6.0.48: files Python cannot list all of: the rules the word may reach
                    hit = engine._folder_rule_hit(rules, str(p), action, walks=walk or word in gone, tool=tool)
                else:
                    hit = engine._path_rule_hit(rules, tool, {"file_path": p}, None, action=action)
                if hit is None and walk and not isinstance(p, _Folder):
                    hit = engine._dir_rule_hit(rules, Path(p), action)
                if hit is None and word in gone and not isinstance(p, _Folder):
                    hit = _gone_hit(engine, rules, p, tool, action)
                if hit is not None:
                    return hit
    return None


def _gone_hit(engine, rules: list, folder: str, tool: str, action: str):
    """3.6.0.48 (L1081b): a folder a remove / move / rename takes away: the first rule naming a file or folder in it
    (a bounded walk); past 20000 names, the first rule that may name anything below it."""
    from halo_harness import permissions as P
    if not os.path.isdir(folder):
        return None
    # review (powershell#1): the engine's full check resolves each name and each rule's base (seconds for a
    # node_modules); here each rule is compiled once and each folder resolved once. A plain name below a resolved
    # folder resolves to that folder + its name; a link, a reparse point or a name Windows reads otherwise
    # (`x.`, `x::$DATA`) still goes through the full check. Same walk order and answers as os.walk + the full check.
    tools = P._applicable_path_rule_source_tools(tool, action)
    any_depth = action in ("deny", "ask")
    compiled = [(r, P.path_rule_regex(r.value, r.base_dir or engine.cwd, any_depth=any_depth)[0])
                for r in rules if r.kind == "path" and r.tool in tools]
    if not compiled:
        return None

    def cheap(posix: str):
        forms = [posix]
        if any_depth and P._IS_WINDOWS and P._win_normalize_posix(posix) != posix:
            forms.append(P._win_normalize_posix(posix))
        hits = lambda rx: any(rx.match(f) for f in forms)  # noqa: E731
        hit = next((r for r, rx in compiled if not r.negated and hits(rx)), None)
        return None if hit is None or any(r.negated and hits(rx) for r, rx in compiled) else hit

    seen, stack = 0, [folder]
    while stack:
        root = stack.pop()
        try:
            with os.scandir(root) as it:
                entries = list(it)
            base = P._abs_posix(root).rstrip("/")
        except (OSError, ValueError, RuntimeError):
            continue
        dirs, files = [], []
        for e in entries:
            try:
                (dirs if e.is_dir() else files).append(e)
            except OSError:
                files.append(e)
        for e in dirs + files:
            seen += 1
            if seen > 20000:
                return engine._folder_rule_hit(rules, folder.rstrip("/\\") + "/", action, walks=True, tool=tool)
            try:
                odd = e.is_symlink() or bool(getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400)
            except OSError:
                odd = True
            if odd or ":" in e.name or e.name != e.name.rstrip(". "):
                hit = engine._path_rule_hit(rules, tool, {"file_path": os.path.join(root, e.name)}, None,
                                            action=action)
            else:
                hit = cheap(base + "/" + e.name)
            if hit is not None:
                return hit
        stack += [os.path.join(root, e.name) for e in reversed(dirs) if not e.is_symlink()]
    return None


def read_hit(engine, command: str, action: str = "deny"):
    rules = [r for r in (engine.deny_rules if action == "deny" else engine.ask_rules) if r.kind == "path"
             and r.tool == "Read"]
    return _hit(engine, command, rules, "Read", action, True) if rules else None


def write_hit(engine, command: str, action: str = "deny"):
    rules = [r for r in (engine.deny_rules if action == "deny" else engine.ask_rules) if r.kind == "path"
             and r.tool in ("Edit", "Write")]
    return _hit(engine, command, rules, "Edit", action, False) if rules else None
