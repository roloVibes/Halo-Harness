"""tests.test_security_round8r_git -- 3.6.0.48, the review's git items (fixer `git`).

  own-git#0  a Git LFS extension the folder's own config names (`lfs.extension.<n>.clean` / `.smudge`) runs in no git
             Halo starts in an untrusted folder (git_own empties `filter.lfs` for that call), and makes `git status`
             not read-only for the engine (perm_gitconfig counts it as a program)
  own-git#1  `git cat-file --filters` runs the user's git-lfs smudge, which may download through the folder's
             `core.sshCommand` / credential helper / custom transfer agent: those keys count for it, as for a remote
  own-git#2  a split index (`git update-index --split-index`): the shared index is read too, so an ordinary `git
             status` there is read-only again, and a gitlink held only in the shared index still counts
  own-git#3  `gh ... --web` / `-w` starts the user's browser: not a form that only reads

Real git (and git-lfs) where a test needs it, skipped when absent; planted programs append to a marker file.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402

os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r8rgit-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_PLAIN = ("[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n"
          "[remote \"origin\"]\n\turl = https://example.com/r.git\n")
_NOT_RO = {"plan": "deny", "default": "ask", "acceptEdits": "ask", "dontAsk": "deny"}
_RO = {"plan": "allow", "default": "allow", "acceptEdits": "allow", "dontAsk": "allow"}


def _fake_repo(config: str = "") -> Path:
    root = Path(tempfile.mkdtemp(prefix="r8rgit-fake-"))
    git = root / ".git"
    for d in ("objects", "refs/heads", "hooks"):
        (git / d).mkdir(parents=True, exist_ok=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "config").write_text(_PLAIN + config, encoding="utf-8")
    return root


def _decide(mode: str, cwd: Path, cmd: str) -> str:
    from halo_harness import permissions as P
    return P.PermissionEngine(mode=mode, cwd=cwd).decide("Bash", {"command": cmd}).action


def _check(ctx: Ctx, label: str, cwd: Path, cmds, want: dict) -> None:
    for cmd in cmds:
        for mode, w in want.items():
            got = _decide(mode, cwd, cmd)
            ctx.check(f"{label}, {mode}: {cmd!r} -> {w}, got {got}", got == w)


def _need_git():
    if not shutil.which("git"):
        raise SkipTest("git is not installed")


def _need_lfs():
    _need_git()
    try:
        r = subprocess.run(["git", "lfs", "version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise SkipTest("git-lfs is not installed")
    if r.returncode != 0:
        raise SkipTest("git-lfs is not installed")


class _Lfs:
    """A committed repo whose `*.txt` the user's own (global) git-lfs filter takes, in a scratch global config."""

    def __init__(self):
        self.base = Path(tempfile.mkdtemp(prefix="halo-r8rgit-lfs-"))
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.marker = self.base / "marker"
        # git-lfs starts an extension by cutting its line at every space and running the pieces as they are: no
        # shell, no quotes (a line with a quoted part runs on Windows only, where sh reads its command line again).
        # So an extension here is `sh <a script>`, and the script's path may hold no space.
        if " " in self.base.as_posix():
            raise SkipTest("the temp folder's path holds a space, and git-lfs cuts an extension's line at spaces")
        glob = self.base / "global-config"
        glob.write_text("[filter \"lfs\"]\n\tclean = git-lfs clean -- %f\n\tsmudge = git-lfs smudge -- %f\n"
                        "\tprocess = git-lfs filter-process\n\trequired = true\n"
                        "[user]\n\tname = t\n\temail = t@example.com\n[commit]\n\tgpgsign = false\n"
                        "[core]\n\tautocrlf = false\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "HALO_GIT"))}
        self.env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(glob)})
        self.git("init", "-q")
        (self.repo / ".gitattributes").write_text("*.txt filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")
        (self.repo / "a.txt").write_text("hello\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "init")

    def prog(self, tag: str, passthrough: bool = False) -> str:
        """The line of an extension that appends `tag` to the marker (and hands its input on): `sh <script>`."""
        script = self.base / f"{tag}.sh"
        script.write_bytes((f"echo {tag} >> '{self.marker.as_posix()}'\n"
                            + ("cat\n" if passthrough else "true\n")).encode("utf-8"))
        return f"sh {script.as_posix()}"

    def plant_extension(self):
        self.git("config", "lfs.extension.foo.clean", self.prog("lfs-ext-clean", True))
        self.git("config", "lfs.extension.foo.smudge", self.prog("lfs-ext-smudge", True))
        self.git("config", "lfs.extension.foo.priority", "0")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo), check=True, capture_output=True, text=True,
                              env=self.env, timeout=120)

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got


# ---- own-git#0: a Git LFS extension the folder names ------------------------------------------------------------


@test
def test_lfs_extension_of_the_folder_empties_the_lfs_filter_for_halos_own_git(ctx: Ctx):
    """What git_own reads (the keys): no git-lfs run needed."""
    _need_git()
    from halo_harness import git_own
    base = Path(tempfile.mkdtemp(prefix="halo-r8rgit-keys-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(base / "no-global")})
    repo = base / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=str(repo), env=env, check=True, timeout=60)
    ctx.check("no extension: no folder filter", git_own.folder(repo, env).filters == [])
    for key in ("clean", "smudge"):
        subprocess.run(["git", "config", f"lfs.extension.Foo.{key}", "prog %f"], cwd=str(repo), env=env, check=True,
                       timeout=60)
        got = git_own.folder(repo, env)
        ctx.check(f"lfs.extension.Foo.{key}: `lfs` is a folder filter, got {got.filters}", got.filters == ["lfs"])
        subprocess.run(["git", "config", "--unset", f"lfs.extension.Foo.{key}"], cwd=str(repo), env=env, check=True,
                       timeout=60)
    subprocess.run(["git", "config", "lfs.extension.foo.priority", "0"], cwd=str(repo), env=env, check=True,
                   timeout=60)
    ctx.check("only a priority: no program, no folder filter", git_own.folder(repo, env).filters == [])
    subprocess.run(["git", "config", "lfs.extension.foo.clean", "prog %f"], cwd=str(repo), env=env, check=True,
                   timeout=60)
    _argv, child = git_own.command(repo, "status", "--porcelain", env=env, filters=True)
    pairs = {child.get(f"GIT_CONFIG_KEY_{i}"): child.get(f"GIT_CONFIG_VALUE_{i}")
             for i in range(int(child.get("GIT_CONFIG_COUNT") or 0))}
    ctx.check(f"filter.lfs.clean / smudge / process emptied, required false, got {pairs}",
              pairs.get("filter.lfs.clean") == "" and pairs.get("filter.lfs.smudge") == ""
              and pairs.get("filter.lfs.process") == "" and pairs.get("filter.lfs.required") == "false")
    from tests.helpers.trust_dir import trust, untrust
    trust(repo)
    try:
        ctx.check("a trusted folder keeps its extension", git_own.folder(repo, env) is git_own.TRUSTED)
    finally:
        untrust(repo)
    # the user's own (global) extension is the user's: kept
    glob = base / "global-with-ext"
    glob.write_text("[lfs \"extension.mine\"]\n\tclean = prog %f\n", encoding="utf-8")
    subprocess.run(["git", "config", "--unset", "lfs.extension.foo.clean"], cwd=str(repo), env=env, check=True,
                   timeout=60)
    ctx.check("the user's global extension: no folder filter",
              git_own.folder(repo, {**env, "GIT_CONFIG_GLOBAL": str(glob)}).filters == [])


@test
def test_lfs_extension_runs_in_no_git_halo_starts_in_an_untrusted_folder(ctx: Ctx):
    _need_lfs()
    from halo_harness import git_own
    f = _Lfs()
    f.plant_extension()
    probe = f.repo / "a.txt"
    probe.write_text("hellx\n", encoding="utf-8")  # the same size, a new mtime: status runs the clean filter
    f.git("status", "--porcelain")
    lfs_runs = f.ran()
    if "lfs-ext-clean" not in lfs_runs:
        raise SkipTest(f"this git-lfs ran no extension for a plain `git status` (got {lfs_runs})")
    probe.write_text("helly\n", encoding="utf-8")
    argv, env = git_own.command(f.repo, "status", "--porcelain", env=f.env, filters=True)
    r = subprocess.run(argv, cwd=str(f.repo), env=env, capture_output=True, text=True, timeout=120)
    ran = f.ran()
    ctx.check(f"Halo's own git status: it runs, got rc {r.returncode}", r.returncode == 0)
    ctx.check(f"Halo's own git status: no extension ran, got {ran}", ran == [])
    argv, env = git_own.command(f.repo, "diff", env=f.env, filters=True)
    subprocess.run(argv, cwd=str(f.repo), env=env, capture_output=True, text=True, timeout=120)
    ctx.check(f"Halo's own git diff: no extension ran, got {f.ran()}", f.ran() == [])


@test
def test_orchestra_runs_no_lfs_extension_of_an_untrusted_folder(ctx: Ctx):
    _need_lfs()
    from halo_harness.orchestra import gitops
    f = _Lfs()
    f.plant_extension()
    saved = {k: os.environ.get(k) for k in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")}
    os.environ.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": f.env["GIT_CONFIG_GLOBAL"]})
    try:
        wt = f.base / "wt" / "lane1"
        gitops.worktree_add(f.repo, wt, "orchestra/r1-worker-1", "HEAD")
        ran = f.ran()
        ctx.check(f"worktree add: no extension ran, got {ran}", ran == [])
        (wt / "a.txt").write_text("lane work\n", encoding="utf-8")
        sha = gitops.commit_all(wt, "lane 1")
        ran = f.ran()
        ctx.check(f"commit_all: a commit, got {sha!r}", bool(sha))
        ctx.check(f"commit_all: no extension ran, got {ran}", ran == [])
        gitops.worktree_remove(f.repo, wt)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_lfs_extension_in_the_repo_config_makes_git_status_not_read_only(ctx: Ctx):
    for spelling in ("[lfs \"extension.foo\"]\n\tclean = prog %f\n", "[lfs \"extension.Foo\"]\n\tsmudge = prog %f\n",
                     "[lfs.extension.foo]\n\tclean = prog %f\n"):
        repo = _fake_repo(spelling)
        _check(ctx, f"lfs extension {spelling!r}", repo, ["git status", "git diff", "gh pr status"], _NOT_RO)
    for harmless in ("[lfs \"extension.foo\"]\n\tpriority = 0\n", "[lfs \"extension.foo\"]\n\tclean =\n",
                     "[lfs]\n\turl = https://example.com/x.git/info/lfs\n"):
        repo = _fake_repo(harmless)
        _check(ctx, f"no program {harmless!r}", repo, ["git status", "git diff"], _RO)


# ---- own-git#1: cat-file --filters may download through git-lfs ----------------------------------------------------


@test
def test_cat_file_filters_counts_the_remote_only_keys(ctx: Ctx):
    for cfg in ("[core]\n\tsshCommand = prog\n", "[core]\n\taskPass = prog\n",
                "[credential]\n\thelper = prog\n",
                "[lfs \"customtransfer.x\"]\n\tpath = prog\n[lfs]\n\tstandalonetransferagent = x\n"):
        repo = _fake_repo(cfg)
        _check(ctx, f"{cfg!r}", repo, ["git cat-file --filters HEAD:a.bin",
                                       "git cat-file --batch --filters"], _NOT_RO)
        # the pre-release reading: git takes the option cut short (git 2.45.1 answered `cat-file --filt` with
        # "<rev> required with '--filters'"), and 3.6.0.48's first fix looked for the whole word only
        _check(ctx, f"{cfg!r}, cut short", repo, ["git cat-file --filt HEAD:a.bin", "git cat-file --filter HEAD:a.bin",
                                                  "git cat-file --fi HEAD:a.bin"], _NOT_RO)
        _check(ctx, f"{cfg!r}, no --filters", repo, ["git cat-file -p HEAD:a.bin", "git status", "git log"], _RO)
    repo = _fake_repo()
    _check(ctx, "a clean config", repo, ["git cat-file --filters HEAD:a.bin", "git cat-file -p HEAD:a.bin",
                                         "git cat-file --filt HEAD:a.bin"], _RO)


# ---- own-git#2: a split index ----------------------------------------------------------------------------------------


def _split_repo():
    _need_git()
    base = Path(tempfile.mkdtemp(prefix="halo-r8rgit-split-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(base / "no-global")})
    repo = base / "repo"
    repo.mkdir()

    def git(*args, cwd=repo):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c",
                               "commit.gpgsign=false", *args], cwd=str(cwd), env=env, capture_output=True, text=True,
                              timeout=120, check=True)
    git("init", "-q")
    git("config", "splitIndex.maxPercentChange", "100")
    for name in ("a.txt", "b.txt", "c.txt"):
        (repo / name).write_text(name + "\n", encoding="utf-8")
    return repo, git


@test
def test_a_split_index_with_no_program_is_read_only(ctx: Ctx):
    repo, git = _split_repo()
    git("add", ".")
    git("commit", "-qm", "x")
    git("update-index", "--split-index")
    shared = list((repo / ".git").glob("sharedindex.*"))
    ctx.check(f"a shared index is there, got {shared}", len(shared) == 1)
    _check(ctx, "split index, no program", repo, ["git status", "git diff", "gh pr status"], _RO)
    (repo / "d.txt").write_text("d\n", encoding="utf-8")
    git("add", "d.txt")  # a new entry in the split index
    git("rm", "-q", "--cached", "b.txt")  # one deleted from the shared index
    _check(ctx, "split index with new and deleted entries", repo, ["git status"], _RO)


@test
def test_a_gitlink_in_a_split_index_still_counts(ctx: Ctx):
    repo, git = _split_repo()
    nested = repo / "nested"
    nested.mkdir()
    git("init", "-q", cwd=nested)
    (nested / "n.txt").write_text("n\n", encoding="utf-8")
    git("add", ".", cwd=nested)
    git("commit", "-qm", "n", cwd=nested)
    git("add", ".")  # nested goes in as a gitlink (no .gitmodules)
    git("commit", "-qm", "x")
    git("update-index", "--split-index")
    with open(nested / ".git" / "config", "a", encoding="utf-8") as fh:
        fh.write("[core]\n\tfsmonitor = \"prog\"\n")
    _check(ctx, "the gitlink only the shared index holds", repo, ["git status"], {"default": "ask", "plan": "deny"})
    (nested / "n.txt").write_text("n2\n", encoding="utf-8")
    git("-c", "core.fsmonitor=false", "commit", "-qam", "n2", cwd=nested)
    git("-c", "core.fsmonitor=false", "add", "nested")  # the gitlink's entry is replaced in the split index
    from halo_harness import perm_gitconfig as G
    links = G._gitlinks(repo / ".git" / "index", 20)
    ctx.check(f"the replaced gitlink keeps its path, got {links}", links == ["nested"])
    _check(ctx, "the replaced gitlink", repo, ["git status"], {"default": "ask", "plan": "deny"})
    git("-c", "core.fsmonitor=false", "rm", "-qf", "--cached", "nested")  # deleted from the index
    ctx.check(f"a deleted gitlink is gone, got {G._gitlinks(repo / '.git' / 'index', 20)}",
              G._gitlinks(repo / ".git" / "index", 20) == [])
    (repo / ".git" / "index").unlink()
    ctx.check("no index: none", G._gitlinks(repo / ".git" / "index", 20) == [])


@test
def test_a_split_index_whose_shared_index_is_missing_is_doubted(ctx: Ctx):
    repo, git = _split_repo()
    git("add", ".")
    git("update-index", "--split-index")
    for shared in (repo / ".git").glob("sharedindex.*"):
        shared.unlink()
    _check(ctx, "the shared index is missing", repo, ["git status"], {"default": "ask", "plan": "deny"})


# ---- own-git#3: gh --web -----------------------------------------------------------------------------------------


@test
def test_gh_web_is_not_a_form_that_only_reads(ctx: Ctx):
    repo = _fake_repo()
    _check(ctx, "gh --web", repo, ["gh pr view --web", "gh pr view 12 -w", "gh pr list --web", "gh issue view 3 -w",
                                   "gh issue list -w", "gh repo view --web", "gh release view v1 -w",
                                   "gh workflow view ci.yml --web", "gh run view 5 -w", "gh pr checks 1 --web",
                                   "gh label list -w", "gh pr view -cw", "gh run list --web", "gh pr view --web=true"],
           _NOT_RO)
    _check(ctx, "gh, no --web", repo, ["gh pr view", "gh pr view 12 --json title", "gh pr list -R o/r",
                                       "gh run list -w ci.yml", "gh run list --workflow ci.yml",
                                       "gh pr view -c", "gh pr list -Rowner/www", "gh issue list -L 5",
                                       "gh pr view 12 -q .title"], _RO)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
