"""halo_harness.git_own -- the git calls Halo makes BY ITSELF inside a project folder (3.6.0.46 B, perms:P5).

git obeys the config of the repository it runs in, and that config travels with the folder (a zip, a copied folder,
a share): `core.fsmonitor` names a program `git status` runs, a `filter.<name>.clean` / `.smudge` / `.process` names
one that `status`, `diff` and `cat-file --filters` run for every path `.gitattributes` gives that filter, a
`diff.<name>.textconv` one that `diff` runs, `log.showSignature` hands a signed commit to `gpg.program`, the hooks dir
(`.git/hooks` or `core.hooksPath`) holds what an index write, a checkout or a ref update runs, and in a partial clone
(`extensions.partialClone`) a missing blob is fetched from the remote the folder names, through its `core.sshCommand`,
its `ext::` transport or its `uploadpack`. Halo runs git at a session's start, around every Bash command and for a
worktree, without anyone asking for it, so none of those may start a program the folder names.

`command(cwd, *args)` gives the argv and environment for such a call. Always: `core.fsmonitor` and `log.showSignature`
off, no optional locks (nothing writes the index), and no transport at all (`protocol.*.allow=never`, which a folder's
own `protocol.<name>.allow` cannot widen, and `GIT_NO_LAZY_FETCH`): Halo's own git never fetches. With `filters=True`,
in a folder the user has NOT trusted: every filter driver the folder's own config defines (local and worktree scope,
includes followed, its submodules' configs too) emptied and made not required, in the child's environment
(`GIT_CONFIG_COUNT` / `GIT_CONFIG_KEY_n` / `GIT_CONFIG_VALUE_n`: a driver's name may hold an `=`, which `-c` cannot
carry); a `diff` gets `--no-textconv` when the folder defines a textconv driver; and the hooks dir points at a folder
that cannot exist unless the user's own global config chose it. The submodules are the index's gitlinks (what
`status` goes into), not only those `.gitmodules` lists; when Halo could not read every submodule's config (more than
`_MAX_SUBMODULES`, a failing or slow read) that call goes into no submodule (`--ignore-submodules=dirty`,
`--submodule=short`, `submodule.recurse=false`), and when it could not read the folder's own config it makes no such
call at all (`Unread`, a `TimeoutExpired`, which every caller already reads as a failed git). A trusted folder keeps
its own filters and hooks (its hooks in `.halo/` run there too), as before 3.6.0.46. The user's own system and global config stay in force (Git LFS
keeps its filter). Reading the config (`git config --get-regexp`) starts no program.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple, Optional

from halo_harness import subprocess_safe as subprocess

_PROTOCOLS = ("file", "git", "ssh", "http", "https", "ext", "fd")
BASE = ("--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "log.showSignature=false",
        "-c", "protocol.allow=never", *(x for p in _PROTOCOLS for x in ("-c", f"protocol.{p}.allow=never")))
_KEYS = r"^(filter\..+\.(clean|smudge|process)|diff\..+\.textconv|core\.hookspath)$"
_FOLDER_SCOPES = ("local", "worktree")
_MAX_SUBMODULES = 64
#: a path beneath a regular file can never be a folder: no hook is found there
NO_HOOKS = os.path.join(os.path.abspath(__file__), "halo-no-hooks")


class Folder(NamedTuple):
    filters: "list[str]"   # filter drivers the folder defines
    textconv: "list[str]"  # diff drivers with a textconv the folder defines
    hooks: bool            # the hooks dir is the folder's own (not one the user's global config chose)
    submodules: bool = True  # every submodule's config was read (False: Halo's own git goes into none of them)


class Unread(subprocess.TimeoutExpired):
    """The folder's own config could not be read (an error, the time): the filter names to empty are unknown, so
    Halo's own git that would run them is not started."""

    def __str__(self) -> str:
        return "the folder's git config could not be read in time"


def _scan(where, env, timeout) -> "Optional[list[tuple[str, str]]]":
    """`[(scope, key)]` of the program-naming keys git reads in `where`; None when git could not read them."""
    for scope in (("--show-scope",), ("--local",)):  # --show-scope is git 2.26+; older git reads .git/config only
        try:
            r = subprocess.run(["git", "config", "--includes", *scope, "--name-only", "--get-regexp", _KEYS],
                               cwd=str(where), capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=timeout, env=env)
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        if r.returncode == 1:  # no such key
            return []
        if r.returncode != 0:
            continue
        out = []
        for line in (r.stdout or "").splitlines():
            where_, _, key = line.partition("\t") if scope[0] == "--show-scope" else ("local", "", line)
            out.append((where_, key))
        return out
    return None


def _submodule_dirs(top: Path, env, timeout, seen: "list[Path]") -> bool:
    """The work trees of the submodules below `top` (the index's gitlinks, mode 160000, whose folder holds a `.git`:
    what `status` goes into, with or without a `.gitmodules` entry), nested ones too (bounded). False when not all of
    them are in `seen` (the bound, an error, the time). `ls-files --stage` reads the index only."""
    try:
        r = subprocess.run(["git", *BASE, "ls-files", "--stage", "-z"], cwd=str(top), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    if r.returncode != 0:
        return False
    for item in r.stdout.split(b"\0"):
        if not item.startswith(b"160000 "):
            continue
        try:
            rel = item.partition(b"\t")[2].decode("utf-8")
        except UnicodeDecodeError:
            return False
        sub = top / rel
        if not rel or sub in seen or not (sub / ".git").exists():
            continue
        if len(seen) >= _MAX_SUBMODULES:
            return False
        seen.append(sub)
        if not _submodule_dirs(sub, env, timeout, seen):
            return False
    return True


def _git_top(here: Path) -> Optional[Path]:
    cur = here.absolute()
    while True:
        if (cur / ".git").exists():
            return cur
        if cur.parent == cur:
            return None
        cur = cur.parent


def folder(cwd, env: Optional[dict] = None, timeout: float = 5) -> Folder:
    """What the folder's own config names that Halo's own git would run (nothing in a trusted folder)."""
    from halo_harness import project_gate
    from halo_harness.config.claude_json import linked_worktree_main  # a real worktree of a trusted repo is trusted
    if project_gate.trusted(cwd) or ((main := linked_worktree_main(cwd)) is not None and project_gate.trusted(main)):
        return Folder([], [], False)
    found = _scan(cwd, env, timeout)
    top = _git_top(Path(cwd))
    if found is None:
        if top is not None:  # the names to empty are unknown: no git with the folder's filters on (fail closed)
            raise Unread(["git", "config"], timeout)
        found = []
    subs: "list[Path]" = []
    every = top is None or _submodule_dirs(top, env, timeout, subs)
    for sub in subs:  # a submodule's own config: `git status` recurses into it
        got = _scan(sub, env, timeout)
        every = every and got is not None
        found += [(s, k) for s, k in got or () if not k.lower().startswith("core.")]
    filters: "list[str]" = []
    textconv: "list[str]" = []
    hooks_mine = False
    for where, key in found:
        low = key.lower()
        if where not in _FOLDER_SCOPES:
            hooks_mine = hooks_mine or low == "core.hookspath"
            continue
        if low == "core.hookspath":
            continue
        group = filters if low.startswith("filter.") else textconv
        name = key[key.index(".") + 1:key.rindex(".")]
        if name and name not in group:
            group.append(name)
    folder_hooks = any(w in _FOLDER_SCOPES and k.lower() == "core.hookspath" for w, k in found) or not hooks_mine
    return Folder(filters, textconv, folder_hooks, every)


def folder_filters(cwd, env: Optional[dict] = None, timeout: float = 5) -> "list[str]":
    """The names of the filter drivers the folder's own config defines (`[]`: none, no repo / no git, or trusted);
    `Unread` when the config of a repo could not be read."""
    return folder(cwd, env, timeout).filters


def command(cwd, *args: str, env: Optional[dict] = None, filters=False, timeout: float = 5) -> "tuple[list, dict]":
    """(argv, env) for Halo's own `git <args>` in `cwd`; `filters=True` for a call that reads file contents, writes
    the work tree or a ref (or the list of filter names `folder_filters` already gave)."""
    child = dict(os.environ if env is None else env)
    child["GIT_NO_LAZY_FETCH"] = "1"  # git 2.44+; protocol.*.allow=never in BASE covers older git
    pre: "list[str]" = []
    if filters:
        got = Folder(filters, [], False) if isinstance(filters, list) else folder(cwd, child, timeout)
        try:
            n = max(0, int(child.get("GIT_CONFIG_COUNT") or 0))
        except ValueError:
            n = 0
        for name in got.filters:
            for key, value in (("clean", ""), ("smudge", ""), ("process", ""), ("required", "false")):
                child[f"GIT_CONFIG_KEY_{n}"], child[f"GIT_CONFIG_VALUE_{n}"] = f"filter.{name}.{key}", value
                n += 1
        if got.filters:
            child["GIT_CONFIG_COUNT"] = str(n)
        if got.hooks:
            pre = ["-c", f"core.hooksPath={NO_HOOKS}"]
        if got.textconv and args[:1] == ("diff",):
            args = ("diff", "--no-textconv", *args[1:])
        if (got.textconv or not got.submodules) and args[:1] == ("diff",):  # the folder's diff.submodule=diff runs a
            args = ("diff", "--submodule=short", *args[1:])  # submodule's own textconv, past --no-textconv
        if not got.submodules:  # not every submodule's config was read: this call goes into none of them
            pre = [*pre, "-c", "submodule.recurse=false"]
            if args[:1] in (("status",), ("diff",)):
                args = (args[0], "--ignore-submodules=dirty", *args[1:])
    return ["git", *BASE, *pre, *args], child


def folder_filter_of(path, names: "list[str]", env: Optional[dict] = None, timeout: float = 5) -> Optional[str]:
    """The folder's own filter driver `.gitattributes` gives `path` (one of `names`), else None. `check-attr` reads
    the attribute files only; on any error the answer is the first name (unknown counts as filtered)."""
    if not names:
        return None
    p = Path(path)
    try:
        r = subprocess.run(["git", *BASE, "check-attr", "-z", "filter", "--", p.name], cwd=str(p.parent),
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    except (OSError, ValueError, subprocess.SubprocessError):
        return names[0]
    if r.returncode != 0:
        return names[0]
    parts = r.stdout.decode("utf-8", "replace").split("\0")
    value = parts[2] if len(parts) > 2 else ""
    return value if value in names else None
