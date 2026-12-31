"""tests.test_security_round8b4 -- 3.6.0.48, the second fixer of tree B (FIX2-B): what closing the breaker's three
ways through must keep, and the neighbours of the same causes.

  gh / git      every spelling the shell reads as `gh` or `git` (quotes it removes, a backslash, a line joined by a
                backslash) is checked against the repo's own config, as the plain spelling is; a line with no git or gh
                in it is decided as before
  signing       every signing program a folder's own config can name (gpg.program, gpg.openpgp.program,
                gpg.x509.program, gpg.ssh.program, gpg.ssh.defaultKeyCommand) starts nothing in Halo's own git in a
                folder the user has not trusted; the commit is made, unsigned
  merge driver  in such a folder the folder's merge driver is replaced by git's own text merge: a real conflict still
                leaves the diff3 markers Orchestra's judge reads, a clean merge still merges; a trusted folder keeps
                its driver; on git before 2.31 the same keys go on the command line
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

os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r8b4-home-")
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


@test
def test_every_shell_spelling_of_gh_and_git_counts_the_repo_config(ctx: Ctx):
    runs = _fake_repo(Path(tempfile.mkdtemp(prefix="r8b4-gh-")) / "runs", _RUNS)
    plain = _fake_repo(Path(tempfile.mkdtemp(prefix="r8b4-gh-")) / "plain")
    # (`g\<newline>h` is not here: Halo does not read it as a command that only reads, asked on the tag already)
    cmds = ("g''h pr status", "\\gh pr status", "gh''.exe pr status", "g''it status",
            "'git' log", "g\"\"it diff", "echo x && g''it status")
    for cmd in cmds:
        for mode, w in (("default", "ask"), ("plan", "deny"), ("dontAsk", "deny")):
            plain_cmd = "gh pr status" if "h pr" in cmd and "it" not in cmd else None
            got = _decide(mode, runs, cmd)
            ctx.check(f"config names a program, {mode}: {cmd!r} -> {w}, got {got}", got == w)
            if plain_cmd:
                ctx.check(f"  as {plain_cmd!r} is", _decide(mode, runs, plain_cmd) == w)
        if ".exe" in cmd and os.name != "nt":  # `gh.exe` is read as gh's read-only `pr status` on Windows only
            continue
        got = _decide("plan", plain, cmd)
        ctx.check(f"plain repo, plan: {cmd!r} allowed as on the tag, got {got}", got == "allow")
    for cmd in ("ls", "cat x", "echo ${HOME}", "awk '{print $1}' f", "grep -r 'g''h' .", "find . -name \"*.py\""):
        for mode in ("default", "plan", "dontAsk"):
            got, base = _decide(mode, runs, cmd), _decide(mode, plain, cmd)
            ctx.check(f"no git or gh in it, {mode}: {cmd!r} decided as in a plain repo ({base}), got {got}",
                      got == base)


# ---- Orchestra: signing programs and merge drivers ----------------------------------------------------------------


class _Repo:
    def __init__(self, attrs: str = "*.md merge=evil\n"):
        if not shutil.which("git"):
            raise SkipTest("git is not installed")
        self.base = Path(tempfile.mkdtemp(prefix="halo-r8b4-orch-"))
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
        (self.repo / "a.md").write_text("one\ntwo\nthree\nfour\nfive\nsix\nseven\n", encoding="utf-8")
        (self.repo / ".gitattributes").write_text(attrs, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "init")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo), check=True, capture_output=True, text=True)

    def script(self, name: str, tag: str, code: int = 1) -> str:
        p = self.base / name
        p.write_text(f"#!/bin/sh\n{self.prog(tag)}\nexit {code}\n", encoding="utf-8", newline="\n")
        os.chmod(p, 0o755)
        return p.as_posix()

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got


@test
def test_no_signing_program_the_folder_names_runs_for_an_orchestra_commit(ctx: Ctx):
    from halo_harness.orchestra import gitops
    cases = (("gpg.program", None), ("gpg.openpgp.program", None), ("gpg.x509.program", "x509"),
             ("gpg.ssh.program", "ssh"), ("gpg.ssh.defaultKeyCommand", "ssh"))
    for key, fmt in cases:
        f = _Repo()
        f.git("config", key, f.script("prog", key))
        if fmt:
            f.git("config", "gpg.format", fmt)
        f.git("config", "commit.gpgsign", "true")
        wt = f.base / "wt" / "lane1"
        gitops.worktree_add(f.repo, wt, "orchestra/r1-worker-1", "HEAD")
        f.ran()
        (wt / "a.md").write_text("changed\n", encoding="utf-8")
        try:
            sha = gitops.commit_all(wt, "lane 1")
        except gitops.GitError as e:
            sha = f"GitError: {e}"
        ran = f.ran()
        ctx.check(f"{key}: did not run, got {ran}", key not in ran)
        ctx.check(f"{key}: the commit was made, got {sha!r}", bool(sha) and not str(sha).startswith("GitError"))


def _two_lanes(f: "_Repo", one: str, two: str):
    from halo_harness.orchestra import gitops
    wt1, wt2 = f.base / "wt" / "lane1", f.base / "wt" / "lane2"
    gitops.worktree_add(f.repo, wt1, "orchestra/r1-worker-1", "HEAD")
    gitops.worktree_add(f.repo, wt2, "orchestra/r1-worker-2", "HEAD")
    (wt1 / "a.md").write_text(one, encoding="utf-8")
    gitops.commit_all(wt1, "lane 1")
    (wt2 / "a.md").write_text(two, encoding="utf-8")
    gitops.commit_all(wt2, "lane 2")
    f.ran()
    return wt2


@test
def test_a_replaced_merge_driver_still_merges_and_still_marks_a_conflict(ctx: Ctx):
    from halo_harness.orchestra import gitops, hunks
    f = _Repo()
    f.git("config", "merge.evil.driver", f.prog("merge-driver") + " %O %A %B")
    wt = _two_lanes(f, "one\nTWO\nthree\nfour\nfive\nsix\nseven\n", "one\ntwo\nthree\nfour\nfive\nsix\nSEVEN\n")
    r = gitops.merge_no_ff(wt, "orchestra/r1-worker-1", "merge lane 1")
    ran = f.ran()
    text = (wt / "a.md").read_text(encoding="utf-8")
    ctx.check(f"clean merge: rc 0, got {r.returncode} {r.stderr[-200:]!r}", r.returncode == 0)
    ctx.check(f"clean merge: both changes, got {text!r}", "TWO" in text and "SEVEN" in text)
    ctx.check(f"clean merge: the driver did not run, got {ran}", "merge-driver" not in ran)

    g = _Repo()
    g.git("config", "merge.evil.driver", g.prog("merge-driver") + " %O %A %B")
    wt = _two_lanes(g, "one\nLANE ONE\nthree\nfour\nfive\nsix\nseven\n", "one\nLANE TWO\nthree\nfour\nfive\nsix\nseven\n")
    r = gitops.merge_no_ff(wt, "orchestra/r1-worker-1", "merge lane 1")
    ran = g.ran()
    text = (wt / "a.md").read_text(encoding="utf-8")
    got = hunks.extract_hunks(text)
    ctx.check(f"conflict: the driver did not run, got {ran}", "merge-driver" not in ran)
    ctx.check(f"conflict: rc != 0, got {r.returncode}", r.returncode != 0)
    ctx.check(f"conflict: in progress, files {gitops.conflicted_files(wt)}", gitops.merge_in_progress(wt)
              and gitops.conflicted_files(wt) == ["a.md"])
    ctx.check(f"conflict: one diff3 hunk with ours, base, theirs, got {got!r}",
              len(got) == 1 and "LANE TWO" in got[0]["ours"] and got[0]["base"].strip() == "two"
              and "LANE ONE" in got[0]["theirs"])
    gitops.merge_abort(wt)


@test
def test_a_trusted_folder_keeps_its_merge_driver_and_its_signing(ctx: Ctx):
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness import git_own
    from halo_harness.orchestra import gitops
    f = _Repo()
    f.git("config", "merge.evil.driver", f.prog("merge-driver") + " %O %A %B")
    trust(f.repo)
    try:
        ctx.check("trusted: git_own.folder is TRUSTED", git_own.folder(f.repo) is git_own.TRUSTED)
        wt = _two_lanes(f, "one\nTWO\nthree\nfour\nfive\nsix\nseven\n", "one\ntwo\nthree\nfour\nfive\nsix\nSEVEN\n")
        gitops.merge_no_ff(wt, "orchestra/r1-worker-1", "merge lane 1")
        ran = f.ran()
    finally:
        untrust(f.repo)
    ctx.check(f"trusted: the folder's merge driver ran, as before, got {ran}", "merge-driver" in ran)


@test
def test_signing_and_merge_driver_keys_reach_old_git_too(ctx: Ctx):
    from halo_harness import git_own
    f = _Repo()
    f.git("config", "merge.evil.driver", "x %A")
    f.git("config", "gpg.program", "x")
    got = git_own.folder(f.repo)
    ctx.check(f"folder: signing and the driver, got {got}", got.signing and got.merge_drivers == ("evil",))
    ctx.check("folder: no filter or textconv from those keys", got.filters == [] and got.textconv == [])
    want = ["commit.gpgSign=false", "tag.gpgSign=false", "merge.verifySignatures=false",
            f"merge.evil.driver={git_own._TEXT_MERGE}"]
    old = git_own._git_version
    try:
        for v, on_line in (((2, 30, 0), True), ((2, 45, 0), False)):
            git_own._git_version = lambda *a, _v=v, **k: _v
            argv, env = git_own.command(f.repo, "commit", "-q", "-m", "x", filters=True)
            pairs = [f"{env.get(f'GIT_CONFIG_KEY_{i}')}={env.get(f'GIT_CONFIG_VALUE_{i}')}"
                     for i in range(int(env.get("GIT_CONFIG_COUNT") or 0))]
            line = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "-c"]
            ctx.check(f"git {v}: in the environment, got {pairs}", all(w in pairs for w in want))
            ctx.check(f"git {v}: on the command line {on_line}", all(w in line for w in want) == on_line)
    finally:
        git_own._git_version = old
    plain = _Repo()
    got = git_own.folder(plain.repo)
    ctx.check(f"a folder naming neither: nothing added, got {got}", not got.signing and got.merge_drivers == ())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
