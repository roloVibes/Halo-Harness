"""halo_harness.perm_gitconfig -- Halo 3.6.0.46 (perms:P5): does a repository's OWN config make git run a program?

A folder unpacked from an archive can carry `.git/config` with `core.fsmonitor`, `diff.external`, a `textconv`, a
`filter.*` driver or the like, and then a "read-only" `git status`, `git diff` or `git log` runs that program. The
permission engine asks this module before it counts a git command as read-only.

    repo_config_runs_program(cwd) -> bool
        True when the repository git would find from `cwd` (walking up, as git does) has, in its own config files
        (`config`, `config.worktree`, the common dir's `config` for a worktree, and its submodules' configs), a key
        that names a program; True as well when one of those files cannot be read or a `gitdir:` file cannot be
        followed (the engine cannot tell). False when there is no repository, or none of its files has such a key,
        or its `gitdir:` names no folder (a stale worktree: git refuses it and reads none of its config).

Only the files are read (no git process, no network); the user's own global and system configs are not read: they
are the user's. Leaf module: nothing of Halo is imported.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_NOT_MODULES = frozenset({"objects", "refs", "logs", "hooks", "info", "lfs", "worktrees"})
_BOOLS = frozenset({"", "true", "false", "yes", "no", "on", "off", "1", "0"})
_MAX_FILES = 64


class _Doubt(Exception):
    """A file that exists but cannot be read, or a repository that cannot be followed."""


class _Refused(Exception):
    """A `.git` file whose `gitdir:` is no folder (a stale worktree): git refuses the folder and reads no config of
    it (3.6.0.46, the breaker's round)."""


def _runs(section: str, sub, key: str, value: str) -> bool:
    v = value.strip().strip('"').strip().lower()
    if section in ("include", "includeif"):
        return key == "path"  # another file this one does not see
    if section == "core":
        if key == "fsmonitor":
            return v not in _BOOLS  # true is git's own daemon; a path is a hook it runs
        return key in ("pager", "sshcommand", "gitproxy", "askpass") and v != ""
    if section == "diff":
        return (key == "external" and sub is None or sub is not None and key in ("textconv", "command")) and v != ""
    if section == "filter":
        return sub is not None and key in ("clean", "smudge", "process") and v != ""
    if section == "pager":
        return v not in _BOOLS
    if section == "gpg":
        return key == "program" and v != ""
    if section == "credential":
        return key == "helper" and v != ""
    if section == "remote":
        return sub is not None and key in ("uploadpack", "receivepack") and v != ""
    if section == "protocol":
        return key == "allow" and v in ("always", "user")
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


def _file_runs(path: Path) -> bool:
    try:
        text = path.read_bytes().decode("utf-8", errors="replace")  # a lone CR ends no line for git
    except FileNotFoundError:
        return False
    except OSError as e:
        raise _Doubt(str(e)) from e
    return any(_runs(section, sub, key, value or "") for section, sub, key, value in _entries(text))


def _git_dir_of(top: Path):
    """The git dir for a worktree top `top` (its `.git` folder, or where a `.git` file points), else None."""
    dotgit = top / ".git"
    if dotgit.is_dir():
        return dotgit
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


def _gitdir_runs(gitdir: Path, top, budget: list) -> bool:
    files = [gitdir / "config", gitdir / "config.worktree"]
    common = gitdir / "commondir"
    if common.is_file():
        try:
            rel = common.read_text(encoding="utf-8", errors="replace").strip()
        except OSError as e:
            raise _Doubt(str(e)) from e
        cdir = Path(rel) if Path(rel).is_absolute() else gitdir / rel
        files.append(cdir / "config")
        gitdir = cdir
    modules = gitdir / "modules"
    if modules.is_dir():  # absorbed submodules (and theirs): `git status` runs git in each
        for root, dirs, names in os.walk(modules):
            dirs[:] = [d for d in dirs if d not in _NOT_MODULES]
            if "config" in names:
                files.append(Path(root) / "config")
                if len(files) > _MAX_FILES:
                    raise _Doubt("too many submodules")
    for f in files:
        if _file_runs(f):
            return True
    if top is not None and (top / ".gitmodules").is_file():  # submodules with a .git of their own
        try:
            text = (top / ".gitmodules").read_bytes().decode("utf-8", errors="replace")
        except OSError as e:
            raise _Doubt(str(e)) from e
        for rel in [v for sec, _sub, key, v in _entries(text) if sec == "submodule" and key == "path" and v]:
            budget[0] -= 1
            if budget[0] < 0:
                raise _Doubt("too many submodules")
            sub_top = top / rel
            try:
                sub_dir = _git_dir_of(sub_top) if sub_top.is_dir() else None
            except _Refused:
                sub_dir = None
            if sub_dir is not None and _gitdir_runs(sub_dir, sub_top, budget):
                return True
    return False


def repo_config_runs_program(cwd) -> bool:
    try:
        start = Path(cwd).resolve()
        for d in (start, *start.parents):
            gitdir = _git_dir_of(d)
            if gitdir is not None:
                return _gitdir_runs(gitdir, d, [_MAX_FILES])
            if (d / "HEAD").is_file() and (d / "objects").is_dir() and (d / "refs").is_dir():  # a bare repository
                return _gitdir_runs(d, None, [_MAX_FILES])
        return False
    except _Refused:
        return False
    except (_Doubt, OSError, ValueError, RecursionError):
        return True
