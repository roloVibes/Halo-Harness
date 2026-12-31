"""halo_harness.perm_gitconfig -- Halo 3.6.0.46 (perms:P5): does a repository's OWN config make git run a program?

A folder unpacked from an archive can carry `.git/config` with `core.fsmonitor`, `diff.external`, a `textconv`, a
`filter.*` driver or the like, and then a "read-only" `git status`, `git diff` or `git log` runs that program. The
permission engine asks this module before it counts a git command as read-only.

    repo_config_runs_program(cwd, remote=True) -> bool
        True when the repository git would find from `cwd` (walking up, as git does, past a `.git` folder that is
        no git folder) has, in its own config files (`config`, `config.worktree`, the common dir's `config` for a
        worktree, and its submodules' configs), a key that names a program, or a `post-index-change` hook in the
        folder git takes its hooks from; True as well when one of those files cannot be read or a `gitdir:` file
        cannot be followed (the engine cannot tell). False when there is no repository, or none of its files has
        such a key, or its `gitdir:` names no folder (a stale worktree: git refuses it and reads none of its config).
        `remote=False`: the command contacts no remote, so the keys only a remote contact uses count only in a
        partial clone (3.6.0.46 r2).

Only the files are read (no git process, no network); the user's own global and system configs are not read: they
are the user's. Leaf module: nothing of Halo is imported.
"""

from __future__ import annotations

import os
import re
import struct
from pathlib import Path

_NOT_MODULES = frozenset({"objects", "refs", "logs", "hooks", "info", "lfs", "worktrees"})
_MAX_FILES = 64
# the hook a read-only command runs (status and diff write a refreshed index); git for Windows also finds `.exe`
_INDEX_HOOKS = ("post-index-change", "post-index-change.exe")


class _Doubt(Exception):
    """A file that exists but cannot be read, or a repository that cannot be followed."""


class _Refused(Exception):
    """A `.git` file whose `gitdir:` is no folder (a stale worktree): git refuses the folder and reads no config of
    it (3.6.0.46, the breaker's round)."""


_GIT_INT_RE = re.compile(r"[ \t\n\v\f\r]*([+-]?)(0[xX][0-9a-fA-F]+|0[0-7]*|[1-9][0-9]*)([kKmMgG]?)")
_UNIT = {"": 1, "k": 1 << 10, "m": 1 << 20, "g": 1 << 30}


def _git_bool(value):
    """git_parse_maybe_bool (parse.c): True/False, or None where git reads the value as a string (3.6.0.46 r2, M3:
    an integer such as `2`, `0x10` or `1k` is a boolean to git; `" true"` with its space is not)."""
    if value is None:
        return True
    low = value.lower()
    if low in ("", "false", "no", "off"):
        return False
    if low in ("true", "yes", "on"):
        return True
    m = _GIT_INT_RE.fullmatch(value)
    if not m:
        return None
    digits = m.group(2)
    n = int(digits, 16) if digits[:2] in ("0x", "0X") else int(digits, 8) if digits.startswith("0") else int(digits)
    if n * _UNIT[m.group(3).lower()] > 2 ** 31 - 1:
        return None  # out of an int's range: git refuses it as a number
    return n != 0


def _runs(section: str, sub, key: str, value: str, remote: bool = True) -> bool:
    """`remote` (3.6.0.46 r2, R1/R2): the command may contact a remote; the keys only such a contact uses
    (core.sshCommand, core.gitProxy, core.askPass, credential.*.helper, remote.<r>.uploadpack|receivepack,
    protocol.allow) count only then."""
    v = value.strip().strip('"').strip().lower()
    if section in ("include", "includeif"):
        return key == "path"  # another file this one does not see
    if section == "core":
        if key == "fsmonitor":
            return _git_bool(value) is None  # a boolean is git's own daemon or off; a path is a hook it runs
        if key in ("sshcommand", "gitproxy", "askpass"):
            return remote and v != ""
        return key in ("pager", "alternaterefscommand") and v != ""
    if section == "diff":
        return (key == "external" and sub is None or sub is not None and key in ("textconv", "command")) and v != ""
    if section == "filter":
        return sub is not None and key in ("clean", "smudge", "process") and v != ""
    if section == "pager":
        return _git_bool(value) is None
    if section == "gpg":
        return key == "program" and v != ""
    if section == "credential":
        return remote and key == "helper" and v != ""
    if section == "remote":
        return remote and sub is not None and key in ("uploadpack", "receivepack") and v != ""
    if section == "protocol":
        return remote and key == "allow" and v in ("always", "user")
    if section == "lfs" and sub is not None:  # review own-git#0/#1: what the user's git-lfs starts from this config
        low = sub.lower()  # a Git LFS extension (clean, status, add); a custom transfer agent (a download, an upload)
        return v != "" and (low.startswith("extension.") and key in ("clean", "smudge")
                            or remote and low.startswith("customtransfer.") and key == "path")
    if section == "hook":
        return v != ""  # a hook a config names (`hook.<name>.command`, a newer git): Halo does not read which event
    return False


def _partial(section: str, sub, key: str, value) -> bool:
    """3.6.0.46 r2 (R1/R2): the config marks a partial clone; there any command can fetch a missing object through
    the remote, so the remote's keys count for every command."""
    if section == "extensions" and key == "partialclone":
        return bool(value)
    if section == "remote" and sub is not None:
        return key == "promisor" and _git_bool(value) is not False or key == "partialclonefilter" and bool(value)
    return False


_GIT_SPACE = " \t\r\n"  # git's own isspace(): no \v, \f, \x1c-\x1f or \x85
_GIT_ESCAPES = {"t": "\t", "b": "\b", "n": "\n", "\\": "\\", '"': '"'}


def _is_key_char(c: str) -> bool:
    return c.isascii() and (c.isalnum() or c == "-")


def _entries(text: str):
    """(section, subsection, key, value) of a config file's text, read as git's config.c reads it (the breaker's
    round): a UTF-8 BOM at the start is skipped, lines end only at \\n (\\r\\n is one), white space is git's
    (space, tab, CR), a value goes on after a trailing backslash, a `#`/`;` outside quotes starts a comment.
    _Doubt where git itself refuses the file (a bad line): the engine cannot tell what git does then."""
    text = text.replace("\r\n", "\n")
    if text.startswith("﻿"):
        text = text[1:]
    i, n = 0, len(text)
    section, sub = "", None
    while i < n:
        c = text[i]
        if c in _GIT_SPACE:
            i += 1
        elif c in "#;":
            k = text.find("\n", i)
            i = n if k == -1 else k + 1
        elif c == "[":
            j, name = i + 1, []
            while j < n and text[j] != "]" and text[j] not in _GIT_SPACE:
                if not (_is_key_char(text[j]) or text[j] == "."):
                    raise _Doubt("a bad section header")
                name.append(text[j].lower())
                j += 1
            if j >= n:
                raise _Doubt("a section header that never closes")
            full, sub = "".join(name), None
            if text[j] in _GIT_SPACE:  # `[section "sub"]`
                while j < n and text[j] in _GIT_SPACE:
                    j += 1
                if j >= n or text[j] != '"':
                    raise _Doubt("a bad subsection")
                j, chars = j + 1, []
                while j < n and text[j] != '"':
                    if text[j] == "\n":
                        raise _Doubt("a subsection that never closes")
                    if text[j] == "\\":
                        j += 1
                        if j >= n or text[j] == "\n":
                            raise _Doubt("a subsection that never closes")
                    chars.append(text[j])
                    j += 1
                if j + 1 >= n or text[j + 1] != "]":
                    raise _Doubt("a subsection that never closes")
                sub, j = "".join(chars), j + 1
            section = full.split(".", 1)[0]
            if sub is None and "." in full:  # the old `[section.sub]` spelling
                sub = full.split(".", 1)[1]
            i = j + 1
        elif c.isascii() and c.isalpha():
            j = i
            while j < n and _is_key_char(text[j]):
                j += 1
            key = text[i:j].lower()
            while j < n and text[j] in " \t":
                j += 1
            if j >= n or text[j] == "\n":
                yield section, sub, key, None
                i = j + 1
                continue
            if text[j] != "=":
                raise _Doubt("a bad key line")
            j, value, quote, comment, space = j + 1, [], False, False, 0
            while True:
                if j >= n or text[j] == "\n":
                    if quote:
                        raise _Doubt("a quote that never closes")
                    break
                ch = text[j]
                j += 1
                if comment:
                    continue
                if ch in _GIT_SPACE and not quote:
                    space += 1 if value else 0
                    continue
                if not quote and ch in "#;":
                    comment = True
                    continue
                value.append(" " * space)
                space = 0
                if ch == "\\":
                    nxt = text[j] if j < n else "\n"
                    j += 1
                    if nxt == "\n":
                        continue  # the value goes on on the next line
                    if nxt not in _GIT_ESCAPES:
                        raise _Doubt("a bad escape")
                    value.append(_GIT_ESCAPES[nxt])
                elif ch == '"':
                    quote = not quote
                else:
                    value.append(ch)
            yield section, sub, key, "".join(value)
            i = j + 1
        else:
            raise _Doubt("a bad config line")


def _file_entries(path: Path) -> list:
    try:
        text = path.read_bytes().decode("utf-8", errors="replace")  # a lone CR ends no line for git
    except FileNotFoundError:
        return []
    except OSError as e:
        raise _Doubt(str(e)) from e
    return list(_entries(text))


def _is_git_directory(d: Path) -> bool:
    """git's is_git_directory (setup.c, 3.6.0.46 r2 item 1): HEAD names a ref (`ref: refs/...`, a link to `refs/...`)
    or an object id, and the common dir has `objects` and `refs` (git's access(X_OK): a folder, or on Windows any
    entry). A folder git skips here is not the repository; git's search goes on upward."""
    head = d / "HEAD"
    try:
        if head.is_symlink():
            if not os.readlink(head).replace("\\", "/").startswith("refs/"):
                return False
        elif not head.is_file():
            return False
        else:
            data = head.read_bytes()[:255]
            if not (data.startswith(b"ref:") and data[4:].lstrip(b" \t\n\r").startswith(b"refs/")
                    or re.match(rb"[0-9a-fA-F]{40}", data)):
                return False
        common = d
        if os.path.lexists(d / "commondir"):
            rel = (d / "commondir").read_text(encoding="utf-8", errors="replace").rstrip("\r\n")
            common = Path(rel) if Path(rel).is_absolute() else d / rel
    except OSError as e:
        raise _Doubt(str(e)) from e
    return os.access(common / "objects", os.X_OK) and os.access(common / "refs", os.X_OK)


def _hook_runs(entries: list, gitdir: Path, bases: list) -> bool:
    """3.6.0.46 r2 (item 3): the folder git takes its hooks from holds `post-index-change`: the git dir's `hooks`,
    or what a `core.hooksPath` of the repository's own config names (a relative value from the top of the working
    tree, `bases`; one that cannot be turned into one folder counts)."""
    if any(os.path.lexists(gitdir / "hooks" / h) for h in _INDEX_HOOKS):
        return True
    bases = bases + [gitdir / v for s, sub, k, v in entries if (s, sub, k) == ("core", None, "worktree") and v]
    for s, sub, k, v in entries:
        if (s, sub, k) == ("core", None, "hookspath"):
            if not v or v.startswith(("~", "%(")):
                return True
            folders = [b / v for b in bases] or ([Path(v)] if Path(v).is_absolute() else [])
            if not folders or any(os.path.lexists(f / h) for f in folders for h in _INDEX_HOOKS):
                return True
    return False


def _git_dir_of(top: Path):
    """The git dir for a worktree top `top` (its `.git` folder when git takes it as one, or where a `.git` file
    points), else None."""
    dotgit = top / ".git"
    if dotgit.is_dir():
        return dotgit if _is_git_directory(dotgit) else None
    if dotgit.is_file():
        try:
            first = dotgit.read_text(encoding="utf-8", errors="replace").strip().splitlines()[0]
        except (OSError, IndexError) as e:
            raise _Doubt(str(e)) from e
        if not first.lower().startswith("gitdir:"):
            raise _Doubt("a .git file without gitdir:")
        target = Path(first[len("gitdir:"):].strip())
        target = target if target.is_absolute() else top / target
        if not target.is_dir():
            raise _Refused("a gitdir: that is no folder")
        return target
    return None


_GITLINKS: dict = {}  # (index path, mtime_ns, size) -> its gitlink paths


def _ewah_bits(data: bytes, pos: int, limit: int) -> "tuple[set, int]":
    """review own-git#2: the set bits of one EWAH bitmap (git's ewah_io.c: bit count, word count, the 64-bit words,
    the last run-length word's place), and where the data after it starts. ValueError for a bit at `limit` or past
    it (git refuses such a split index: no entry there)."""
    nwords = struct.unpack_from(">I", data, pos + 4)[0]
    words = struct.unpack_from(f">{nwords}Q", data, pos + 8)
    bits, at, i = set(), 0, 0
    while i < nwords:
        rlw = words[i]
        run, literals = (rlw >> 1) & 0xFFFFFFFF, rlw >> 33
        if rlw & 1 and run:
            if at + run * 64 > limit:
                raise ValueError("a bit past the shared index")
            bits.update(range(at, at + run * 64))
        at += run * 64
        for w in words[i + 1:i + 1 + literals]:
            if w and at + w.bit_length() > limit:
                raise ValueError("a bit past the shared index")
            bits.update(at + b for b in range(64) if w >> b & 1)
            at += 64
        i += 1 + literals
    return bits, pos + 8 + 8 * nwords + 4


def _index_file(index: Path, hash_size: int) -> "tuple[list, bytes]":
    """The entries `[(mode, path)]` of an index file, as git's read-cache.c lays it out (versions 2 to 4, v4's
    prefix-compressed paths), and its `link` extension's data (b"": no split index)."""
    try:
        data = index.read_bytes()
    except OSError as e:
        raise _Doubt(str(e)) from e
    if len(data) < 12 or data[:4] != b"DIRC":
        raise _Doubt("an index Halo cannot read")
    version, count = struct.unpack_from(">II", data, 4)
    if version not in (2, 3, 4):
        raise _Doubt("an index version Halo cannot read")
    pos, prev, out = 12, b"", []
    try:
        for _ in range(count):
            mode = struct.unpack_from(">I", data, pos + 24)[0]
            flags = struct.unpack_from(">H", data, pos + 40 + hash_size)[0]
            name_at = pos + 40 + hash_size + 2 + (2 if version >= 3 and flags & 0x4000 else 0)
            if version == 4:  # the path: a varint of how many bytes of the previous path to drop, then the rest
                c, j = data[name_at], name_at + 1
                strip = c & 127
                while c & 128:
                    c, j = data[j], j + 1
                    strip = ((strip + 1) << 7) + (c & 127)
                end = data.index(b"\0", j)
                if strip > len(prev):
                    raise _Doubt("a bad index entry")
                name = prev[:len(prev) - strip] + data[j:end]
                pos = end + 1
            else:  # the entry is padded with 1 to 8 NULs to a multiple of 8
                end = data.index(b"\0", name_at)
                name = data[name_at:end]
                pos += (name_at - pos + len(name) + 8) & ~7
            prev = name
            out.append((mode, name))
    except (struct.error, ValueError, IndexError) as e:
        raise _Doubt("a bad index entry") from e
    link = b""
    while pos + 8 <= len(data) - hash_size:  # the extensions
        sig, size = data[pos:pos + 4], struct.unpack_from(">I", data, pos + 4)[0]
        if sig == b"link":  # a split index: the shared index holds its other entries
            link = data[pos + 8:pos + 8 + size]
            if len(link) < hash_size:
                raise _Doubt("a bad split index")
        pos += 8 + size
    return out, link


def _gitlinks(index: Path, hash_size: int) -> "list[str]":
    """3.6.0.48 B1: the paths of the index's gitlinks (mode 160000): `git status` goes into each, with or without a
    `.gitmodules` entry. No index: none. A split index (review own-git#2): the shared index it names
    (`sharedindex.<hash>` beside it) with the split index's deletions and replacements applied, as git's
    split-index.c merges them, plus its new entries. _Doubt for an index Halo cannot read (its shared part too)."""
    try:
        st = index.stat()
    except FileNotFoundError:
        return []
    except OSError as e:
        raise _Doubt(str(e)) from e
    key = (str(index), st.st_mtime_ns, st.st_size, hash_size)
    if key in _GITLINKS:
        return _GITLINKS[key]
    entries, link = _index_file(index, hash_size)
    base = link[:hash_size]
    if link and base.strip(b"\0"):  # an all-zero hash: no shared index
        shared, again = _index_file(index.parent / f"sharedindex.{base.hex()}", hash_size)
        if again:
            raise _Doubt("a shared index that is split itself")
        try:
            deleted, at = _ewah_bits(link, hash_size, len(shared))
            replaced, _at = _ewah_bits(link, at, len(shared))
        except (struct.error, ValueError, IndexError) as e:
            raise _Doubt("a bad split index") from e
        merged = list(shared)
        for k, i in enumerate(sorted(replaced)):  # the split index's first entries, nameless, in the bitmap's order
            if i >= len(merged) or k >= len(entries) or entries[k][1]:
                raise _Doubt("a bad split index")
            merged[i] = (entries[k][0], merged[i][1])
        entries = [e for i, e in enumerate(merged) if i not in deleted] + entries[len(replaced):]
    out = [name.decode("utf-8", errors="replace") for mode, name in entries if mode >> 12 == 0o16]  # 0o160000
    if len(_GITLINKS) > 256:
        _GITLINKS.clear()
    _GITLINKS[key] = out
    return out


def _gitdir_runs(gitdir: Path, top, budget: list, remote: bool = True) -> bool:
    files = [gitdir / "config", gitdir / "config.worktree"]
    own_dir = gitdir  # a worktree's index is in its own git dir, not the common one
    common = gitdir / "commondir"
    if common.is_file():
        try:
            rel = common.read_text(encoding="utf-8", errors="replace").strip()
        except OSError as e:
            raise _Doubt(str(e)) from e
        cdir = Path(rel) if Path(rel).is_absolute() else gitdir / rel
        files.append(cdir / "config")
        gitdir = cdir
    # (entries, git dir, folders a relative core.hooksPath is taken from): the repository's own files, then each
    # absorbed submodule's config (its top only through core.worktree)
    groups = [([e for f in files for e in _file_entries(f)], gitdir, [top if top is not None else gitdir])]
    modules = gitdir / "modules"
    if modules.is_dir():  # absorbed submodules (and theirs): `git status` runs git in each
        for root, dirs, names in os.walk(modules):
            dirs[:] = [d for d in dirs if d not in _NOT_MODULES]
            if "config" in names:
                files.append(Path(root) / "config")
                if len(files) > _MAX_FILES:
                    raise _Doubt("too many submodules")
                groups.append((_file_entries(Path(root) / "config"), Path(root), []))
    remote = remote or any(_partial(s, sub, k, v) for entries, _g, _b in groups for s, sub, k, v in entries)
    for entries, gdir, bases in groups:
        if any(_runs(s, sub, k, v or "", remote) for s, sub, k, v in entries) or _hook_runs(entries, gdir, bases):
            return True
    if top is not None:  # submodules with a .git of their own: the index's gitlinks and what .gitmodules lists
        rels: "list[str]" = []
        if (top / ".gitmodules").is_file():
            try:
                text = (top / ".gitmodules").read_bytes().decode("utf-8", errors="replace")
            except OSError as e:
                raise _Doubt(str(e)) from e
            rels = [v for sec, _sub, key, v in _entries(text) if sec == "submodule" and key == "path" and v]
        sha256 = any((s, k) == ("extensions", "objectformat") and (v or "").lower() == "sha256"
                     for s, _sub, k, v in groups[0][0])
        listed = len(rels)
        rels += [r for r in _gitlinks(own_dir / "index", 32 if sha256 else 20) if r not in rels]
        for i, rel in enumerate(rels):
            if i < listed:
                budget[0] -= 1
                if budget[0] < 0:
                    raise _Doubt("too many submodules")
            sub_top = top / rel
            try:
                sub_dir = _git_dir_of(sub_top) if sub_top.is_dir() else None
            except _Refused:
                sub_dir = None
            if i >= listed and sub_dir is not None:  # a gitlink only the index names counts when git goes into it
                budget[0] -= 1
                if budget[0] < 0:
                    raise _Doubt("too many submodules")
            if sub_dir is not None and _gitdir_runs(sub_dir, sub_top, budget, remote):
                return True
    return False


def repo_config_runs_program(cwd, remote: bool = True) -> bool:
    try:
        start = Path(cwd).resolve()
        for d in (start, *start.parents):
            gitdir = _git_dir_of(d)
            if gitdir is not None:
                return _gitdir_runs(gitdir, d, [_MAX_FILES], remote)
            if _is_git_directory(d):  # a bare repository
                return _gitdir_runs(d, None, [_MAX_FILES], remote)
        return False
    except _Refused:
        return False
    except (_Doubt, OSError, ValueError, RecursionError):
        return True
