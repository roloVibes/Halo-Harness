"""tests.test_security_round7_submodules -- 3.6.0.46 round two, area B2: Halo's own git and a folder's SUBMODULES.

`git status` (and `diff`) in a repo goes into every populated submodule (a gitlink in the index whose folder holds a
`.git`) and runs git there, with THAT repo's config: its filters and its diff converters. In a folder the user has
not trusted, Halo empties the filters every such config defines; so it must find every submodule (the index's
gitlinks, not only `.gitmodules`), and when it cannot be sure it read them all (the bound, a failing or slow scan) the
call goes into no submodule at all. A failing scan of the folder's own config runs no git with its filters on.

Real git (skipped when git is absent); the planted programs append to a marker file.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

# A scoped home: whether a folder is trusted is read from it.
os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r7s-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)

test, TESTS = new_registry()


class _Box:
    """A scratch folder with a marker-writing program (it passes its stdin through, as a filter must)."""

    def __init__(self):
        if not shutil.which("git"):
            raise SkipTest("git is not installed")
        self.base = Path(tempfile.mkdtemp(prefix="halo-r7s-"))
        self.marker = self.base / "marker"
        touch = self.base / "touch.py"
        touch.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\n"
                         "if sys.argv[2] != 'textconv':\n    sys.stdout.write(sys.stdin.read())\n", encoding="utf-8")
        py = sys.executable.replace("\\", "/")
        self.prog = lambda tag: f'"{py}" "{touch.as_posix()}" "{self.marker.as_posix()}" {tag}'

    @staticmethod
    def g(cwd, *args) -> str:
        return subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True).stdout

    def repo(self, path: Path, attrs: str = "") -> Path:
        path.mkdir(parents=True, exist_ok=True)
        self.g(path, "init", "-q")
        self.g(path, "config", "user.email", "t@example.com")
        self.g(path, "config", "user.name", "t")
        self.g(path, "config", "commit.gpgsign", "false")
        (path / "s.txt").write_text("s\n", encoding="utf-8")
        if attrs:
            (path / ".gitattributes").write_text(attrs, encoding="utf-8")
        self.g(path, "add", ".")
        self.g(path, "commit", "-qm", "init")
        return path

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got


def _dirty(path: Path, text: "str | None" = "t\n") -> None:
    """An edit of the same size (or, with None, only a newer stat, as after an unzip): git must read the file through
    its filter to tell."""
    if text is not None:
        path.write_text(text, encoding="utf-8")
    later = time.time() + 5
    os.utime(path, (later, later))


def _gitlink_only(b: _Box, tag: str = "clean-s") -> "tuple[Path, Path]":
    """Item 1's shape: `inner/` is its own repo with `filter.s.clean` in its own config, added to `sup` as a gitlink
    (`git add inner`), with NO `.gitmodules` entry; a file of it is edited."""
    sup = b.repo(b.base / "sup")
    inner = b.repo(sup / "inner", "*.txt filter=s\n")
    b.g(inner, "config", "filter.s.clean", b.prog(tag))
    b.g(sup, "add", "inner")
    b.g(sup, "commit", "-qm", "gitlink")
    ctx_ok = not (sup / ".gitmodules").exists()
    assert ctx_ok, "the fixture has no .gitmodules"
    _dirty(inner / "s.txt")
    return sup, inner


def _armed(b: _Box, repo: Path, *args: str) -> "list[str]":
    """What a plain `git <args>` in `repo` runs of the planted programs (proof that the fixture is armed)."""
    subprocess.run(["git", "--no-optional-locks", *args], cwd=str(repo), capture_output=True)
    return b.ran()


def _readers(repo: Path) -> dict:
    """Every Halo reader of its own `git status` in the project folder, with what it answered."""
    from halo_harness.agent.prompt import collect_git_info
    from halo_harness.remote import session_identity
    from halo_harness.shadow import git_status_dirty_paths
    from halo_harness.workflows import square_run
    return {"collect_git_info": collect_git_info(repo), "git_status_dirty_paths": git_status_dirty_paths(repo),
            "_repo_changed": square_run._repo_changed(repo), "_git_project": session_identity._git_project(str(repo))}


def _run(argv, cwd, env) -> str:
    return subprocess.run(argv, cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


@test
def test_a_gitlink_without_a_gitmodules_entry_runs_no_filter_of_its_config(ctx: Ctx):
    """Item 1 (B-1): the submodule folders come from the index's gitlinks. The submodule's own filter is emptied, and
    (as on the tag) the edited submodule is still listed in the session's status lines."""
    from halo_harness import git_own
    b = _Box()
    sup, _inner = _gitlink_only(b)
    armed = _armed(b, sup, "status", "--porcelain")
    ctx.check(f"a plain git status DOES run the submodule's filter (armed), got {armed}", "clean-s" in armed)
    _dirty(sup / "inner" / "s.txt", None)
    got = git_own.folder(sup)
    ctx.check(f"folder() names the submodule's filter, got {got}", "s" in got.filters)
    seen = _readers(sup)
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    status = (seen["collect_git_info"]["git_status"] or "").splitlines()
    ctx.check(f"the session block still lists the edited submodule, got {status}", " m inner" in status)
    ctx.check(f"a workflow still sees a change, got {seen['_repo_changed']}", seen["_repo_changed"] is True)


def _many(b: _Box, n: int = 65) -> Path:
    """Item 2 (B-2): `big` with n populated submodules m00..; only the LAST (past the bound of 64) has a planted
    filter in its own config and an edited file."""
    big = b.repo(b.base / "big")
    tmpl = b.repo(b.base / "tmpl", "*.txt filter=last\n")
    sha = b.g(tmpl, "rev-parse", "HEAD").strip()
    lines = []
    for i in range(n):
        name = f"m{i:02d}"
        shutil.copytree(tmpl, big / name)
        lines.append(f"160000 {sha}\t{name}\n")
        b.g(big, "config", "-f", ".gitmodules", f"submodule.{name}.path", name)
    subprocess.run(["git", "update-index", "--index-info"], cwd=str(big), input="".join(lines).encode(),
                   check=True, capture_output=True)  # bytes: a text pipe on Windows would end each path in CR
    b.g(big, "add", ".gitmodules")
    b.g(big, "commit", "-qm", "subs")
    last = big / f"m{n - 1:02d}"
    b.g(last, "config", "filter.last.clean", b.prog("clean-last"))
    _dirty(last / "s.txt")
    return big


@test
def test_past_the_bound_no_call_goes_into_a_submodule(ctx: Ctx):
    """Item 2 (B-2): with 65 submodules the 65th is not scanned, so the call does not go into submodules at all
    (`--ignore-submodules=dirty` on status and diff, no recursion on a checkout): nothing of the 65th runs."""
    from halo_harness import git_own
    b = _Box()
    big = _many(b)
    armed = _armed(b, big, "status", "--porcelain")
    ctx.check(f"a plain git status DOES run the 65th submodule's filter (armed), got {armed}", "clean-last" in armed)
    _dirty(big / "m64" / "s.txt", None)
    got = git_own.folder(big)
    argv, _env = git_own.command(big, "status", "--porcelain", filters=True)
    ctx.check(f"the 65th's filter is named, or the status goes into no submodule, got {got} {argv}",
              "last" in got.filters or "--ignore-submodules=dirty" in argv)
    if "last" not in got.filters:
        dargv, _e = git_own.command(big, "diff", "--numstat", filters=True)
        ctx.check(f"a diff goes into no submodule either, got {dargv}", "--ignore-submodules=dirty" in dargv)
        wargv, _e = git_own.command(big, "worktree", "add", "x", filters=True)
        ctx.check(f"a checkout does not recurse, got {wargv}", "submodule.recurse=false" in wargv)
    _readers(big)
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])


def _with_gitmodules(b: _Box) -> "tuple[Path, Path]":
    """Item 1's shape, but listed in `.gitmodules` too (the joined code finds it there)."""
    sup, inner = _gitlink_only(b)
    b.g(sup, "config", "-f", ".gitmodules", "submodule.inner.path", "inner")
    b.g(sup, "add", ".gitmodules")
    b.g(sup, "commit", "-qm", "gitmodules")
    _dirty(inner / "s.txt")
    return sup, inner


class _ConfigTimesOut:
    """Within: Halo's own `git config` read (and, `what="ls-files"`, its read of the gitlinks) times out, in the
    folder named `where` (any folder: None), as a slow disk or a huge include file would make it."""

    def __init__(self, where: "str | None" = None, what: str = "config"):
        from halo_harness import git_own
        self.mod, self.where, self.what = git_own.subprocess, where, what

    def __enter__(self):
        self.real = self.mod.run

        def run(argv, *a, **k):
            here = Path(str(k.get("cwd") or ".")).name
            if self.what in argv and (self.where is None or here == self.where):
                raise subprocess.TimeoutExpired(argv, k.get("timeout") or 0)
            return self.real(argv, *a, **k)

        self.mod.run = run
        return self

    def __exit__(self, *exc):
        self.mod.run = self.real
        return False


@test
def test_a_failing_scan_of_a_submodule_keeps_the_call_out_of_submodules(ctx: Ctx):
    """M1 for a submodule: its config read times out. The call then goes into no submodule (fail closed)."""
    from halo_harness import git_own
    b = _Box()
    sup, inner = _with_gitmodules(b)
    armed = _armed(b, sup, "status", "--porcelain")
    ctx.check(f"a plain git status DOES run the submodule's filter (armed), got {armed}", "clean-s" in armed)
    _dirty(inner / "s.txt", None)
    with _ConfigTimesOut("inner"):
        argv, env = git_own.command(sup, "status", "--porcelain", filters=True)
    _run(argv, sup, env)
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran} for {argv}", ran == [])
    ctx.check(f"the status goes into no submodule, got {argv}", "--ignore-submodules=dirty" in argv)


@test
def test_a_failing_read_of_the_gitlinks_keeps_the_call_out_of_submodules(ctx: Ctx):
    """(b): the read of the index's gitlinks fails (here: it times out). The call then goes into no submodule."""
    from halo_harness import git_own
    b = _Box()
    sup, inner = _gitlink_only(b)
    with _ConfigTimesOut(what="ls-files"):
        argv, env = git_own.command(sup, "status", "--porcelain", filters=True)
    _run(argv, sup, env)
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran} for {argv}", ran == [])
    ctx.check(f"the status goes into no submodule, got {argv}", "--ignore-submodules=dirty" in argv)


@test
def test_a_failing_scan_of_the_folder_runs_no_git_with_its_filters_on(ctx: Ctx):
    """M1 for the folder itself: its config read times out, so Halo does not know the names to empty. The call is
    not made (the caller gets a git error, as for any failing git), and the shadow's list of names says so too."""
    from halo_harness import git_own
    b = _Box()
    r = b.repo(b.base / "r", "*.txt filter=evil\n")
    b.g(r, "config", "filter.evil.clean", b.prog("clean-evil"))
    _dirty(r / "s.txt")
    armed = _armed(b, r, "status", "--porcelain")
    ctx.check(f"a plain git status DOES run the folder's filter (armed), got {armed}", "clean-evil" in armed)
    _dirty(r / "s.txt", None)
    try:
        with _ConfigTimesOut("r"):
            argv, env = git_own.command(r, "status", "--porcelain", filters=True)
        _run(argv, r, env)
        made = argv
    except subprocess.SubprocessError:
        made = None
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran} (call made: {made})", ran == [])
    try:
        with _ConfigTimesOut("r"):
            names = git_own.folder_filters(r)
    except subprocess.SubprocessError:
        names = None
    ctx.check(f"the shadow's names do not say 'none' after a failed scan, got {names}", names != [])
    from halo_harness.shadow import git_status_dirty_paths
    with _ConfigTimesOut("r"):
        dirty = git_status_dirty_paths(r)
    ran = b.ran()
    ctx.check(f"the Bash shadow's status after a failed scan ran nothing, got {ran} {dirty}", ran == [])


@test
def test_a_submodule_diff_runs_no_diff_converter_of_the_submodule(ctx: Ctx):
    """Sibling of item 1: the folder's own `diff.submodule=diff` makes `git diff` show a submodule's changes with the
    SUBMODULE's own textconv, which `--no-textconv` does not reach. Halo's own diff runs no such converter."""
    from halo_harness import git_own
    b = _Box()
    sup = b.repo(b.base / "sup")
    inner = b.repo(sup / "inner", "*.txt diff=tc\n")
    b.g(inner, "config", "diff.tc.textconv", b.prog("textconv"))
    b.g(sup, "add", "inner")
    b.g(sup, "commit", "-qm", "gitlink")
    b.g(sup, "config", "diff.submodule", "diff")
    _dirty(inner / "s.txt")
    armed = _armed(b, sup, "diff", "--no-textconv")
    ctx.check(f"a plain git diff --no-textconv DOES run the submodule's textconv (armed), got {armed}",
              "textconv" in armed)
    argv, env = git_own.command(sup, "diff", filters=True)
    out = _run(argv, sup, env)
    ran = b.ran()
    ctx.check(f"no planted program ran, got {ran} for {argv}", ran == [])
    ctx.check(f"the diff still shows the submodule moved or changed, got {out!r}", "inner" in out)


@test
def test_a_trusted_folder_with_submodules_is_as_before(ctx: Ctx):
    """A trusted folder behaves exactly as on the joined code: no scan, its own filters and its submodules' run, the
    argv is Halo's base and the caller's arguments, nothing else."""
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness import git_own
    b = _Box()
    sup, inner = _gitlink_only(b)
    big = _many(b)
    b.ran()
    for repo in (sup, big):
        trust(repo)
    time.sleep(3.5)  # project_gate keeps an answer only once trust.json has settled
    try:
        for repo in (sup, big):
            got = git_own.folder(repo)
            ctx.check(f"{repo.name}: trusted folder() is empty, got {got}", tuple(got)[:3] == ([], [], False)
                      and got == git_own.Folder([], [], False))
            for args in (("status", "--porcelain"), ("diff", "--numstat"), ("worktree", "add", "x")):
                argv, env = git_own.command(repo, *args, filters=True)
                ctx.check(f"{repo.name} {args[0]}: argv is the base and the arguments, got {argv}",
                          argv == ["git", *git_own.BASE, *args])
                ctx.check(f"{repo.name} {args[0]}: no filter emptied, got {env.get('GIT_CONFIG_COUNT')}",
                          env.get("GIT_CONFIG_COUNT") == os.environ.get("GIT_CONFIG_COUNT"))
        _dirty(inner / "s.txt", None)
        from halo_harness.agent.prompt import collect_git_info
        status = (collect_git_info(sup)["git_status"] or "").splitlines()
        ran = b.ran()
        ctx.check(f"trusted: the submodule's own filter ran, as on the joined code, got {ran}", "clean-s" in ran)
        ctx.check(f"trusted: the session block lists the submodule, got {status}", " m inner" in status)
    finally:
        for repo in (sup, big):
            untrust(repo)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
