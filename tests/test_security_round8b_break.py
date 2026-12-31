"""tests.test_security_round8b_break -- 3.6.0.48, the breaker of tree B: ways past the fixes of batches B1-B3.

Each test is one way through, red on the tree's code when it was written.

  gh, quoted    L947: `gh pr status` counts the repo's own config since B1, but a spelling the shell reads as `gh`
                (`g''h`, `'g'h`, `g\\h`) skips the check: `_git_runs_repo_program` returns early on the substring
                "gh" before it reads any word (the same early return lets `g''it status` through; that one predates
                this round)
  Orchestra     L997a: Orchestra's git in a folder the user has not trusted goes through git_own (B1), whose rule is
                that Halo's own git starts no program the folder names; a commit there still runs the folder's
                `gpg.program` (with its `commit.gpgSign`), and a merge still runs the folder's merge driver
                (`merge.<name>.driver`, chosen by its `.gitattributes`)

Real git where a test needs it (skipped when git is absent); planted programs append to a marker file.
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

os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r8bk-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_PLAIN = ("[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n"
          "[remote \"origin\"]\n\turl = https://example.com/r.git\n")
_RUNS = "[core]\n\tfsmonitor = \"touch marker\"\n"


def _fake_repo(root: Path, config: str = "") -> Path:
    git = root / ".git"
    for d in ("objects", "refs/heads", "hooks"):
        (git / d).mkdir(parents=True, exist_ok=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "config").write_text(_PLAIN + config, encoding="utf-8")
    return root


def _decide(mode: str, cwd: Path, cmd: str) -> str:
    from halo_harness import permissions as P
    return P.PermissionEngine(mode=mode, cwd=cwd).decide("Bash", {"command": cmd}).action


# ---- L947: gh spelled with quotes the shell removes ------------------------------------------------------------------


@test
def test_gh_spelled_with_quotes_the_shell_removes_still_counts_the_repo_config(ctx: Ctx):
    """`g''h pr status` is `gh pr status` to the shell, and Halo reads it as gh's read-only `pr status`; in a repo
    whose own config names a program it must be decided as `gh pr status` is there (asked in default, refused in
    plan and dontAsk). A plain repo keeps the tag's answer (allowed)."""
    runs = _fake_repo(Path(tempfile.mkdtemp(prefix="r8bk-gh-")) / "runs", _RUNS)
    plain = _fake_repo(Path(tempfile.mkdtemp(prefix="r8bk-gh-")) / "plain")
    want = {"default": "ask", "acceptEdits": "ask", "plan": "deny", "dontAsk": "deny"}
    for mode, w in want.items():
        ctx.check(f"the plain spelling, {mode}: 'gh pr status' -> {w}", _decide(mode, runs, "gh pr status") == w)
    for cmd in ("g''h pr status", "'g'h pr status", 'g""h pr view 1', "g\\h pr status"):
        for mode, w in want.items():
            got = _decide(mode, runs, cmd)
            ctx.check(f"repo config names a program, {mode}: {cmd!r} -> {w} (as 'gh pr status'), got {got}", got == w)
        got = _decide("plan", plain, cmd)
        ctx.check(f"plain repo, plan: {cmd!r} allowed as on the tag, got {got}", got == "allow")


# ---- L997a: Orchestra in a folder the user has not trusted -----------------------------------------------------------


class _Repo:
    """A committed repo (not trusted) whose `.gitattributes` gives `*.md` the merge driver `evil`; the planted
    programs append their tag to a marker file."""

    def __init__(self):
        if not shutil.which("git"):
            raise SkipTest("git is not installed")
        self.base = Path(tempfile.mkdtemp(prefix="halo-r8bk-orch-"))
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.marker = self.base / "marker"
        touch = self.base / "touch.py"
        touch.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\n", encoding="utf-8")
        py = sys.executable.replace("\\", "/")
        self.prog = lambda tag: f'"{py}" "{touch.as_posix()}" "{self.marker.as_posix()}" {tag}'
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")
        (self.repo / "a.md").write_text("one\ntwo\nthree\n", encoding="utf-8")
        (self.repo / ".gitattributes").write_text("*.md merge=evil\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "init")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo), check=True, capture_output=True, text=True)

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got


@test
def test_orchestra_commit_runs_no_signing_program_of_an_untrusted_folder(ctx: Ctx):
    """The folder's own config turns on commit signing and names `gpg.program`: Orchestra's commit_all in a
    worktree of that untrusted folder must start no program the folder names (on the tree the planted gpg runs, and
    the commit then fails)."""
    from halo_harness.orchestra import gitops
    f = _Repo()
    fake = f.base / "fakegpg"
    fake.write_text(f"#!/bin/sh\n{f.prog('gpg')}\nexit 1\n", encoding="utf-8", newline="\n")
    os.chmod(fake, 0o755)
    f.git("config", "gpg.program", fake.as_posix())
    f.git("config", "commit.gpgsign", "true")
    wt = f.base / "wt" / "lane1"
    gitops.worktree_add(f.repo, wt, "orchestra/r1-worker-1", "HEAD")
    f.ran()
    (wt / "a.md").write_text("one\nlane\nthree\n", encoding="utf-8")
    try:
        sha = gitops.commit_all(wt, "lane 1")
    except gitops.GitError as e:
        sha = f"GitError: {e}"
    ran = f.ran()
    ctx.check(f"commit_all: the folder's gpg.program did not run, got {ran}", "gpg" not in ran)
    ctx.check(f"commit_all: a commit was made, got {sha!r}", bool(sha) and not str(sha).startswith("GitError"))


@test
def test_orchestra_merge_runs_no_merge_driver_of_an_untrusted_folder(ctx: Ctx):
    """Two lanes change the same `.md` file; the folder's `.gitattributes` gives it the merge driver its own config
    names. Orchestra's merge_no_ff in a worktree of that untrusted folder must start no program the folder names."""
    from halo_harness.orchestra import gitops
    f = _Repo()
    f.git("config", "merge.evil.driver", f.prog("merge-driver") + " %O %A %B")
    wt1, wt2 = f.base / "wt" / "lane1", f.base / "wt" / "lane2"
    gitops.worktree_add(f.repo, wt1, "orchestra/r1-worker-1", "HEAD")
    gitops.worktree_add(f.repo, wt2, "orchestra/r1-worker-2", "HEAD")
    (wt1 / "a.md").write_text("one\nTWO\nthree\n", encoding="utf-8")
    ctx.check("lane 1 commits", bool(gitops.commit_all(wt1, "lane 1")))
    (wt2 / "a.md").write_text("one\ntwo\nTHREE\n", encoding="utf-8")
    ctx.check("lane 2 commits", bool(gitops.commit_all(wt2, "lane 2")))
    f.ran()
    r = gitops.merge_no_ff(wt2, "orchestra/r1-worker-1", "merge lane 1")
    ran = f.ran()
    ctx.check(f"merge_no_ff: the folder's merge driver did not run, got {ran} (rc {r.returncode})",
              "merge-driver" not in ran)


@test
def test_orchestra_diff_runs_no_external_diff_program_of_an_untrusted_folder(ctx: Ctx):
    """A patch-making `git diff` runs the folder's `diff.external`, and for a path whose `.gitattributes` names a
    diff driver that driver's `diff.<name>.command`. Halo's own diff in a folder the user has not trusted (the one
    Orchestra's compare makes, and any other through git_own) must start neither; the diff's text still comes."""
    from halo_harness import git_own
    from halo_harness.orchestra import gitops
    for key, attr in (("diff.external", "*.md merge=evil\n"), ("diff.evil.command", "*.md merge=evil diff=evil\n")):
        f = _Repo()
        (f.repo / ".gitattributes").write_text(attr, encoding="utf-8")
        (f.repo / "a.md").write_text("one\nTWO\nthree\n", encoding="utf-8")
        f.git("add", ".")
        f.git("commit", "-qm", "second")
        f.git("config", key, f.prog("ext-diff"))
        f.ran()
        plain = subprocess.run(["git", "diff", "HEAD~1..HEAD"], cwd=str(f.repo), capture_output=True, text=True)
        ctx.check(f"the control, {key}: a plain git diff there runs the program (rc {plain.returncode})",
                  "ext-diff" in f.ran())
        r = gitops.git(["diff", "HEAD~1..HEAD"], f.repo)
        ran = f.ran()
        ctx.check(f"{key}: Orchestra's diff started no program the folder names, got {ran}", "ext-diff" not in ran)
        ctx.check(f"{key}: the diff's text still comes (rc {r.returncode})", "+TWO" in (r.stdout or ""))
        argv, env = git_own.command(f.repo, "diff", "--cached", "--quiet", filters=True)
        ctx.check(f"{key}: every own diff there is told to use no external program, got {argv[-4:]}",
                  "--no-ext-diff" in argv)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
