"""halo_harness.permissions_bash_io -- the files a Bash file command writes or takes away (Halo 3.4.1.2, ENGINE-4).

`permissions.py` gated redirect targets (`> .env`) by Edit deny rules and the readers' operands (`cat .env`) by Read
deny rules; `tee .env`, `cp x .env`, `mv x .env`, `rm .env`, `truncate -s0 .env`, `ln .env y`, `mv .env y` and
`dd if=.env` went through. These two lists close that set:

    write_targets(tokens) -> [word]   what cp / mv / install / ln / tee / rm / unlink / shred / truncate / dd, and
                                      curl -o / wget -O / rsync's local destination write or remove (a destination
                                      folder also names `<folder>/<source name>`)
    read_sources(tokens)  -> [word]   what mv / ln / dd take or expose (mv's and ln's sources, dd's `if=`); since
                                      3.6.0.48 what source / . run and what scp / rsync / zip / curl / wget send
                                      (`-d @F`, `-F x=@F`, `-T F`, `--post-file=F` ...)
`tokens` is one command's words with wrappers already stripped (permissions._deny_tokens). Interpreters stay out of
scope, as before (python -c, perl -e: the engine does not read code).
"""

from __future__ import annotations

import os
import re

_COPIERS = {"cp", "mv", "install", "ln"}
_REMOVERS = {"rm", "unlink", "shred", "tee", "truncate"}
#: short options that take the next word as their value (so it is not an operand)
_VALUE_OPTS = {"cp": {"-t", "-S"}, "mv": {"-t", "-S"}, "install": {"-t", "-S", "-m", "-o", "-g"}, "ln": {"-t", "-S"},
               "truncate": {"-s", "-r", "-o"}, "shred": {"-n", "-s"}}


def _head(tokens: list) -> str:
    head = tokens[0].replace("\\", "/").rsplit("/", 1)[-1] if tokens else ""
    # 3.6.0.48 (FIX2-A): on Windows Git Bash runs `curl.exe`, `rm.exe` ... as curl, rm
    return re.sub(r"(?i)\.exe$", "", head) if os.name == "nt" else head


def _long(tok: str, option: str, shortest: int) -> bool:
    """3.6.0.48 review (bash-rules#3): `tok`'s name (before `=`) is the long `option` or a prefix of it at least
    `shortest` long, as GNU getopt_long takes a unique abbreviation (`rm --recu`, `sed --in`, `mv --targ=d`)."""
    name = tok.partition("=")[0]
    return len(name) >= shortest and option.startswith(name)


def _split(head: str, args: list) -> "tuple[list, str, list]":
    """(positional operands, the -t / --target-directory folder or '', the values of value options)."""
    pos, target, values, take = [], "", [], None
    for tok in args:
        if take is not None:
            target = tok if take in ("-t", "--target-directory") else target
            values.append(tok)
            take = None
            continue
        if tok == "--":
            continue
        if tok.startswith("--"):
            name, eq, value = tok.partition("=")
            if _long(name, "--target-directory", 3):
                target, take = (value, None) if eq else ("", "--target-directory")
            elif name in ("--reference", "--suffix", "--size", "--mode", "--owner", "--group") and not eq:
                take = name
            continue
        if tok.startswith("-") and tok != "-":
            if tok[:2] in _VALUE_OPTS.get(head, set()):
                if len(tok) == 2:
                    take = tok[:2]
                elif tok[:2] == "-t":
                    target = tok[2:]
            continue
        pos.append(tok)
    return pos, target, values


def _base(word: str) -> str:
    return word.rstrip("/\\").replace("\\", "/").rsplit("/", 1)[-1]


def _download_targets(head: str, args: list) -> list:
    """`curl -o FILE` / `--output FILE`, `wget -O FILE` / `--output-document=FILE` (glued forms too)."""
    short, long = ("-o", "--output") if head == "curl" else ("-O", "--output-document")
    out = [args[i + 1] for i, a in enumerate(args[:-1]) if a in (short, long)]
    out += [a.split("=", 1)[1] for a in args if a.startswith(long + "=")]
    return out + [a[2:] for a in args if a.startswith(short) and len(a) > 2 and not a.startswith("--")]


def write_targets(tokens: list) -> list:
    head, args = _head(tokens), tokens[1:]
    if head == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if head in ("curl", "wget"):
        return _download_targets(head, args)
    if head == "rsync":  # its last operand, when it is a local path
        pos = [a for a in args if not a.startswith("-")]
        out = [pos[-1]] if len(pos) > 1 and ":" not in pos[-1] else []
        if "--remove-source-files" in args:  # 3.6.0.48 (FIX2-A): it removes what it sent
            out += _copier_sources(head, args)
        return out
    if head == "sed":  # 3.6.0.48 (FIX2-A, L1086): `sed -i` rewrites its files in place
        return _sed_in_place_files(args)
    if head not in _COPIERS | _REMOVERS:
        return []
    pos, target, _values = _split(head, args)
    if head in _REMOVERS:
        return pos
    gone = lambda sources: list(sources) if head == "mv" else []  # noqa: E731 -- a move takes its sources away too
    if target:
        return [target] + [f"{target.rstrip('/')}/{_base(s)}" for s in pos] + gone(pos)
    if head == "ln" and len(pos) == 1:
        return [_base(pos[0])]  # `ln x` links ./x
    if len(pos) < 2:
        return []
    dest, sources = pos[-1], pos[:-1]
    return [dest] + [f"{dest.rstrip('/')}/{_base(s)}" for s in sources] + gone(sources)


def _sed_in_place_files(args: list) -> list:
    """The files `sed -i` / `--in-place` rewrites: its operands after the script (none when -e/-f gave it); [] for a
    sed that writes no file."""
    in_place, given, pos, take = False, False, [], False
    for tok in args:
        if take:
            take = False
            continue
        if tok == "--":
            continue
        if tok.startswith("--"):
            name = tok.partition("=")[0]
            in_place = in_place or _long(name, "--in-place", 3)
            if _long(name, "--expression", 3) or _long(name, "--file", 4):
                given, take = True, "=" not in tok
            continue
        if tok.startswith("-") and tok != "-":
            for k, ch in enumerate(tok[1:], start=1):
                if ch == "i":  # its suffix, if any, is the rest of the word
                    in_place = True
                    break
                if ch in "ef":
                    given, take = True, not tok[k + 1:]
                    break
                if ch == "l":
                    take = not tok[k + 1:]
                    break
            continue
        pos.append(tok)
    if not in_place:
        return []
    return pos if given else pos[1:]


def removed_trees(tokens: list) -> list:
    """3.6.0.48 (A3, L1081): the words of `write_targets` whose whole folder goes away with them: the operands of a
    recursive `rm` (`-r`, `-R`, `--recursive`) and the sources of `mv`. Each one's files below are written too."""
    head, args = _head(tokens), tokens[1:]
    if head == "rm":
        short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
        if "r" in short or "R" in short or any(_long(a, "--recursive", 3) for a in args):
            return _split(head, args)[0]
        return []
    if head == "mv":
        pos, target, _values = _split(head, args)
        return list(pos) if target else list(pos[:-1])
    if head == "rsync":  # 3.6.0.48 (FIX2-A, L1081): `--delete*` removes what the destination has that the source lacks
        out = write_targets(tokens)[:1] if any(a.startswith("--del") for a in args) else []
        return out + (_copier_sources(head, args) if "--remove-source-files" in args else [])
    return []


#: 3.6.0.48 (A2, L951): options of scp / rsync / zip whose next word is a value, not a file they send
_SCP_VALUE = {"-c", "-D", "-J", "-l", "-o", "-P", "-S", "-X"}
_SCP_FILE = {"-F", "-i"}  # a config / an identity file: read
_RSYNC_VALUE = {"-e", "--rsh", "-f", "--filter", "--exclude", "--include", "--rsync-path", "-T", "--temp-dir",
                "--chmod", "--chown", "-B", "--block-size", "--port", "--log-file", "--partial-dir", "--compare-dest",
                "--copy-dest", "--link-dest", "--backup-dir", "--suffix", "--timeout", "--contimeout", "--bwlimit",
                "--max-size", "--min-size", "--usermap", "--groupmap", "--out-format", "-M", "--remote-option",
                "--info", "--debug", "--iconv", "--skip-compress", "--max-delete", "--modify-window"}
_RSYNC_FILE = {"--exclude-from", "--include-from", "--files-from", "--password-file"}
_ZIP_VALUE = {"-b", "-n", "-t", "-tt", "-P", "-O", "-Z", "-s", "-ds", "-sp"}


def _remote(word: str) -> bool:
    """`host:path`, `user@host:path`, `host::module`, `rsync://...`: not a local file (a drive `C:/x` is local)."""
    if len(word) > 2 and word[0].isalpha() and word[1] == ":" and word[2] in "/\\":
        return False
    head = word.split("/", 1)[0].split("\\", 1)[0]
    return ":" in head


def _copier_sources(head: str, args: list) -> list:
    """scp / rsync: every local operand but the last (the destination), and the files their options read."""
    value_opts, file_opts = (_SCP_VALUE, _SCP_FILE) if head == "scp" else (_RSYNC_VALUE, _RSYNC_FILE)
    pos, files, take = [], [], None
    for tok in args:
        if take is not None:
            if take in file_opts:
                files.append(tok)
            take = None
            continue
        if tok == "--":
            continue
        if tok.startswith("--"):
            name, eq, value = tok.partition("=")
            if name in file_opts and eq:
                files.append(value)
            elif (name in value_opts or name in file_opts) and not eq:
                take = name
            continue
        if tok.startswith("-") and tok != "-":
            if tok[:2] in value_opts or tok[:2] in file_opts:
                if len(tok) == 2:
                    take = tok
                elif tok[:2] in file_opts:
                    files.append(tok[2:])
            continue
        pos.append(tok)
    sources = pos[:-1] if len(pos) > 1 else pos
    return files + [w for w in sources if not _remote(w)]


def _zip_sources(args: list) -> list:
    """zip: the words after the archive's name."""
    pos, take = [], False
    for tok in args:
        if take:
            take = False
            continue
        if tok.startswith("-") and tok != "-":
            take = tok in _ZIP_VALUE
            continue
        pos.append(tok)
    return pos[1:]


def _at_file(value: str, named: bool = False) -> "str | None":
    """curl's `@FILE` (`name@FILE` too when `named`, as --data-urlencode reads it); None for `@-` and for data."""
    if named and "@" in value:
        name, _at, f = value.partition("@")
        return f if "=" not in name and f not in ("", "-") else None
    return value[1:] if value.startswith("@") and value[1:] not in ("", "-") else None


#: 3.6.0.48 (FIX2-A, L951): curl's short options that take a value (the rest of a cluster, or the next word)
_CURL_SHORT_VALUE = set("AbcCdDeEFHKmoPQrtTuUwxXyYz")


def _curl_short(tok: str) -> "tuple[str, str]":
    """A cluster of curl's short options (`-sd@F`, `-sT F`): (the option that takes a value, its glued value);
    ("", "") when none of its letters takes one."""
    for k, ch in enumerate(tok[1:], start=1):
        if ch in _CURL_SHORT_VALUE:
            return "-" + ch, tok[k + 1:]
    return "", ""


def _curl_sources(args: list) -> list:
    out = []
    for i, tok in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else None
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 2:
            name, glued = _curl_short(tok)
            eq = ""
        else:
            name, eq, glued = tok.partition("=") if tok.startswith("--") else (tok[:2], "", tok[2:])
        value = glued if (eq or (glued and not tok.startswith("--"))) else nxt
        if value is None:
            continue
        if name in ("-d", "--data", "--data-ascii", "--data-binary", "--json", "-H", "--header"):
            f = _at_file(value)
        elif name in ("-w", "--write-out", "--proxy-header"):  # 3.6.0.48 review (bash-rules#8)
            f = _at_file(value)
        elif name in ("--data-urlencode", "--variable", "--url-query"):
            f = _at_file(value, named=True)
        elif name in ("-F", "--form"):
            v = value.partition("=")[2]
            f = v[1:].split(";", 1)[0].strip("'\"") if v[:1] in ("@", "<") and v[1:2] not in ("", "-") else None
        elif name in ("-T", "--upload-file", "-K", "--config"):
            f = value if value not in ("-", ".") else None
        else:
            continue
        if f:
            out.append(f)
    return out


def _wget_sources(args: list) -> list:
    out = []
    for i, tok in enumerate(args):
        nxt = args[i + 1] if i + 1 < len(args) else None
        if tok.startswith("--"):
            name, eq, value = tok.partition("=")
            if any(_long(name, o, k) for o, k in (("--post-file", 8), ("--body-file", 8), ("--input-file", 5),
                                                  ("--config", 6))):  # 3.6.0.48 review (bash-rules#3)
                out.append(value if eq else nxt)
        elif tok == "-i":
            out.append(nxt)
        elif tok.startswith("-i") and len(tok) > 2:
            out.append(tok[2:])
    return [f for f in out if f and f != "-"]


def source_walks(tokens: list) -> bool:
    """3.6.0.48 (A2): True when scp / rsync / zip sends every file below a folder operand (`-r`, rsync's `-a`)."""
    head, args = _head(tokens), tokens[1:]
    if head == "mv":  # 3.6.0.48 (A3, L1081): a moved folder takes (exposes) every file below it
        return True
    if head not in ("scp", "rsync", "zip"):
        return False
    short = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    letters = {"scp": "r", "rsync": "ra", "zip": "rR"}[head]
    return any(c in short for c in letters) or any(
        a in ("--recursive", "--archive", "--recurse-paths") for a in args) or (head == "zip" and any(
            _long(a, "--recurse-paths", 5) or _long(a, "--recurse-patterns", 5) for a in args))


def read_sources(tokens: list) -> list:
    head, args = _head(tokens), tokens[1:]
    if head in ("source", "."):  # 3.6.0.48 (A2, L951): the file it runs; the words after it are its arguments
        args = args[1:] if args[:1] == ["--"] else args
        return args[:1]
    if head in ("scp", "rsync"):
        return _copier_sources(head, args)
    if head == "zip":
        return _zip_sources(args)
    if head == "curl":
        return _curl_sources(args)
    if head == "wget":
        return _wget_sources(args)
    if head == "dd":
        return [a[3:] for a in args if a.startswith("if=")]
    if head == "truncate":  # `-r FILE` / `--reference=FILE` reads FILE's size
        return [args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-r", "--reference")] + \
            [a.split("=", 1)[1] for a in args if a.startswith("--reference=")]
    if head not in ("mv", "ln"):
        return []
    pos, target, _values = _split(head, args)
    return pos if (target or len(pos) == 1) else pos[:-1]
