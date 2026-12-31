"""tests.test_security_round8b1 -- 3.6.0.48, batch B1: git, what Halo decides about it and the git Halo runs itself.

  L947 / M4   `gh pr status` / `gh pr view` start git in the repository: a repo whose own config names a program (or
              whose hooks folder holds post-index-change) makes them not read-only, as it does `git status`
  gitlink     a nested repo the index holds as a gitlink with no `.gitmodules` entry: `git status` goes into it, so
              its config counts for the permission side too (perm_gitconfig reads the index's gitlinks)
  M2 (LFS)    Halo's own git in an untrusted folder: git-lfs downloads nothing (GIT_LFS_SKIP_SMUDGE)
  L988a       git older than 2.31 reads no GIT_CONFIG_COUNT: the emptied filters go on the command line (`-c`)
  L988c       a transport a config allows by name (`protocol.<name>.allow`) is denied by name (git < 2.44 reads no
              GIT_NO_LAZY_FETCH)
  L997a / O2  Orchestra's git in an untrusted folder runs none of the folder's filters, hooks or fsmonitor
  L997b / O3  `halo audit`'s git (privacy_scan, privacy_commits) is git_own's: fsmonitor and showSignature off, no
              transport, no lazy fetch

Real git where a test needs it (skipped when git is absent); planted programs append to a marker file. The versions of
git these tests feed the argument builder are injected (2.30.0, 2.43.0, 2.45.0); the git really run is the one on PATH.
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

os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r8b1-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_PLAIN = ("[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n"
          "[remote \"origin\"]\n\turl = https://example.com/r.git\n")
_RUNS = "[core]\n\tfsmonitor = \"touch marker\"\n"
_NOT_RO = {"plan": "deny", "default": "ask", "acceptEdits": "ask", "dontAsk": "deny"}
_RO = {"plan": "allow", "default": "allow", "acceptEdits": "allow", "dontAsk": "allow"}


def _root(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=f"r8b1-{prefix}-"))


def _fake_repo(root: Path, config: str = "") -> Path:
    git = root / ".git"
    for d in ("objects", "refs/heads", "hooks"):
        (git / d).mkdir(parents=True, exist_ok=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "config").write_text(_PLAIN + config, encoding="utf-8")
    (root / "sub").mkdir(exist_ok=True)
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


def _git_env(root: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(root / "no-global")})
    return env


def _run(cwd, *args, env=None):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false",
                           "-c", "commit.gpgsign=false", *args], cwd=str(cwd), env=env, capture_output=True,
                          text=True, timeout=60)


def _real_repo(root: Path, env: dict, *init_args) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    _run(root, "init", "-q", *init_args, env=env)
    (root / "f.txt").write_text("a\n", encoding="utf-8")
    _run(root, "add", "f.txt", env=env)
    _run(root, "commit", "-qm", "x", env=env)
    return root


class _Armed:
    """A committed repo whose own config names marker-writing programs for fsmonitor and a smudge/clean filter, and
    whose `.git/hooks` holds a `post-checkout` hook (tests.test_security_round7_owngit's shape)."""

    def __init__(self):
        _need_git()
        self.base = Path(tempfile.mkdtemp(prefix="halo-r8b1-armed-"))
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.marker = self.base / "marker"
        touch = self.base / "touch.py"
        touch.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\n"
                         "if sys.argv[3:4] == ['pass']:\n    sys.stdout.write(sys.stdin.read())\n", encoding="utf-8")
        py = sys.executable.replace("\\", "/")
        self.prog = lambda tag, passthrough=False: (f'"{py}" "{touch.as_posix()}" "{self.marker.as_posix()}" {tag}'
                                                    + (" pass" if passthrough else ""))
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")
        (self.repo / "a.txt").write_text("hello\n", encoding="utf-8")
        (self.repo / ".gitattributes").write_text("*.txt filter=evil\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "init")
        self.git("config", "filter.evil.clean", self.prog("clean", True))
        self.git("config", "filter.evil.smudge", self.prog("smudge", True))
        self.git("config", "core.fsmonitor", self.prog("fsmonitor"))
        for name in ("post-checkout", "post-commit"):
            hook = self.repo / ".git" / "hooks" / name
            hook.write_text(f"#!/bin/sh\n{self.prog(name)}\n", encoding="utf-8", newline="\n")
            os.chmod(hook, 0o755)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=str(self.repo), check=True, capture_output=True, text=True)

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got


class _Recorder:
    def __init__(self, real):
        self._real = real
        self.calls: "list[tuple[list, dict | None]]" = []

    def __getattr__(self, name):
        return getattr(self._real, name)

    def run(self, argv, *a, **kw):
        self.calls.append((list(argv), kw.get("env")))
        return self._real.run(argv, *a, **kw)


def _recorded(mod, fn):
    rec = _Recorder(mod.subprocess)
    old = mod.subprocess
    mod.subprocess = rec
    try:
        out = fn()
    finally:
        mod.subprocess = old
    return out, rec.calls


class _Version:
    """git_own._git_version answers `v` while the block runs."""

    def __init__(self, v):
        self.v = v

    def __enter__(self):
        from halo_harness import git_own
        self.old = git_own._git_version
        git_own._git_version = lambda *a, **k: self.v
        return self

    def __exit__(self, *exc):
        from halo_harness import git_own
        git_own._git_version = self.old


def _env_pairs(env: dict) -> "list[tuple[str, str]]":
    n = int(env.get("GIT_CONFIG_COUNT") or 0)
    return [(env.get(f"GIT_CONFIG_KEY_{i}"), env.get(f"GIT_CONFIG_VALUE_{i}")) for i in range(n)]


def _c_pairs(argv: list) -> "list[str]":
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "-c"]


# ---- L947 / A-git M4: gh ------------------------------------------------------------------------------------------


@test
def test_gh_read_only_subcommands_count_the_repo_config(ctx: Ctx):
    """`gh pr status` / `gh pr view` run git in the repo (its branch, its remotes). A repo whose own config names a
    program, or whose hooks folder holds post-index-change, makes them not read-only, as it makes `git status`; in a
    plain repo, and where the config holds only keys a remote contact uses, they are read-only as before."""
    root = _root("gh")
    runs = _fake_repo(root / "runs", _RUNS)
    _check(ctx, "fsmonitor", runs, ("gh pr status", "gh pr view 12", "cd sub && gh pr status",
                                    "gh pr list && git log -1", "gh.exe pr status"), _NOT_RO)
    hook = _fake_repo(root / "hook")
    (hook / ".git" / "hooks" / "post-index-change").write_text("#!/bin/sh\n", encoding="utf-8")
    _check(ctx, "post-index-change", hook, ("gh pr status",), _NOT_RO)
    plain = _fake_repo(root / "plain")
    _check(ctx, "plain repo", plain, ("gh pr status", "gh pr view 12", "gh issue list", "git status"), _RO)
    ssh = _fake_repo(root / "ssh", "[core]\n\tsshCommand = ssh -i k\n")
    _check(ctx, "a key only a remote contact uses", ssh, ("gh pr status", "gh run list"), _RO)
    out = root / "nogit"
    out.mkdir()
    _check(ctx, "no repository", out, ("gh pr status",), _RO)
    _check(ctx, "not read-only stays so", plain, ("gh pr merge 1",), {"plan": "deny", "default": "ask"})


@test
def test_gh_allow_rule_does_not_lift_plan_mode_in_a_repo_whose_config_runs(ctx: Ctx):
    """With an allow rule, plan mode still refuses a gh line that would run the repo's program (as it does git)."""
    from halo_harness import permissions as P
    runs = _fake_repo(_root("ghrule") / "runs", _RUNS)
    rules = [P.parse_rule("Bash(npm test:*)", source="user", base_dir=runs)]
    got = P.PermissionEngine(mode="plan", cwd=runs, allow_rules=rules).decide(
        "Bash", {"command": "gh pr status"}).action
    ctx.check(f"plan + an unrelated allow rule: gh pr status refused, got {got}", got == "deny")
    got = P.PermissionEngine(mode="default", cwd=runs, allow_rules=rules).decide(
        "Bash", {"command": "gh pr status"}).action
    ctx.check(f"default + an unrelated allow rule: gh pr status asked, got {got}", got == "ask")
    plain = _fake_repo(_root("ghrule") / "plain")
    got = P.PermissionEngine(mode="plan", cwd=plain, allow_rules=[P.parse_rule(
        "Bash(npm test:*)", source="user", base_dir=plain)]).decide("Bash", {"command": "gh pr status"}).action
    ctx.check(f"plain repo, plan + the rule: allowed as before, got {got}", got == "allow")


# ---- gitlink without .gitmodules ----------------------------------------------------------------------------------


def _nested(root: Path, env: dict, index_version=None, *init_args) -> "tuple[Path, Path]":
    outer = _real_repo(root / "outer", env, *init_args)
    inner = _real_repo(outer / "inner", env, *init_args)
    _run(outer, "add", "inner", env=env)  # an embedded repo: a gitlink, no .gitmodules
    _run(outer, "commit", "-qm", "gitlink", env=env)
    if index_version:
        _run(outer, "update-index", "--index-version", str(index_version), env=env)
    return outer, inner


@test
def test_a_gitlink_only_the_index_names_has_its_config_read(ctx: Ctx):
    """B-1's shape on the permission side: `git status` in `outer` goes into `inner` (a gitlink in the index, no
    `.gitmodules`), so inner's own fsmonitor runs. repo_config_runs_program(outer) reads it now, for index versions
    2, 3 and 4 (v4's prefix-compressed paths) and a sha256 repo; a clean inner changes nothing."""
    _need_git()
    from halo_harness.perm_gitconfig import repo_config_runs_program
    root = _root("gitlink")
    env = _git_env(root)
    for label, ver, init in (("v2", 2, ()), ("v3", 3, ()), ("v4", 4, ()), ("default", None, ()),
                             ("sha256", None, ("--object-format=sha256",))):
        outer, inner = _nested(root / label, env, ver, *init)
        ls = _run(outer, "ls-files", "--stage", "inner", env=env).stdout
        if not ls.startswith("160000"):
            if label == "sha256":
                ctx.check("sha256 repos: git here cannot make them (skipped)", True)
                continue
            raise SkipTest(f"git did not record a gitlink: {ls!r}")
        if ver == 3:  # an intent-to-add entry carries the extended flags (what makes git write v3)
            (outer / "n.txt").write_text("n\n", encoding="utf-8")
            _run(outer, "add", "-N", "n.txt", env=env)
            _run(outer, "update-index", "--index-version", "3", env=env)
        ctx.check(f"{label}: a clean inner: the outer runs nothing", repo_config_runs_program(outer, False) is False)
        with open(inner / ".git" / "config", "a", encoding="utf-8") as fh:
            fh.write(_RUNS)
        ctx.check(f"{label}: inner's own fsmonitor counts for outer",
                  repo_config_runs_program(outer, False) is True)
        if label == "default":
            _check(ctx, "gitlink", outer, ("git status", "git diff"), _NOT_RO)


@test
def test_a_bad_index_is_doubt(ctx: Ctx):
    """An index Halo cannot read counts as doubt (the engine cannot tell where `git status` goes)."""
    from halo_harness.perm_gitconfig import repo_config_runs_program
    r = _fake_repo(_root("badindex") / "r")
    ctx.check("no index: nothing", repo_config_runs_program(r, False) is False)
    (r / ".git" / "index").write_bytes(b"DIRC\x00\x00\x00\x09\x00\x00\x00\x00")
    ctx.check("an unknown index version: doubt", repo_config_runs_program(r, False) is True)
    (r / ".git" / "index").write_bytes(b"DIRC\x00\x00\x00\x02\x00\x00\x00\x05" + b"\x00" * 30)
    ctx.check("a cut index: doubt", repo_config_runs_program(r, False) is True)


# ---- M2: git-lfs ----------------------------------------------------------------------------------------------------


@test
def test_lfs_downloads_nothing_for_halos_own_git_in_an_untrusted_folder(ctx: Ctx):
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness import git_own
    f = _Armed()
    _argv, env = git_own.command(f.repo, "worktree", "add", "--detach", str(f.base / "w"), "HEAD", filters=True)
    ctx.check(f"untrusted, filters: GIT_LFS_SKIP_SMUDGE=1, got {env.get('GIT_LFS_SKIP_SMUDGE')!r}",
              env.get("GIT_LFS_SKIP_SMUDGE") == "1")
    _argv, env = git_own.command(f.repo, "rev-parse", "HEAD", env={k: v for k, v in os.environ.items()
                                                                  if k != "GIT_LFS_SKIP_SMUDGE"})
    ctx.check("no filters call: unset as before", "GIT_LFS_SKIP_SMUDGE" not in env)
    trust(f.repo)
    try:
        _argv, env = git_own.command(f.repo, "worktree", "add", "x", filters=True,
                                     env={k: v for k, v in os.environ.items() if k != "GIT_LFS_SKIP_SMUDGE"})
    finally:
        untrust(f.repo)
    ctx.check("trusted: unset as before", "GIT_LFS_SKIP_SMUDGE" not in env)


# ---- L988a: git < 2.31 ----------------------------------------------------------------------------------------------


@test
def test_git_version_is_read_from_git_version_output(ctx: Ctx):
    from halo_harness import git_own

    class _Fake:
        def __init__(self, out, code=0):
            self.out, self.code = out, code

        def __getattr__(self, name):
            return getattr(subprocess, name)

        def run(self, *a, **k):
            return subprocess.CompletedProcess(a[0], self.code, self.out, "")

    old_sub, old_cache = git_own.subprocess, list(git_own._VERSION)
    try:
        for out, code, want in (("git version 2.30.1.windows.1\n", 0, (2, 30, 1)), ("git version 2.45.1\n", 0, (2, 45, 1)),
                                ("git version 2.31\n", 0, (2, 31, 0)), ("no git here\n", 0, (0, 0, 0)),
                                ("git version 2.45.1\n", 1, (0, 0, 0))):
            git_own._VERSION.clear()
            git_own.subprocess = _Fake(out, code)
            got = git_own._git_version()
            ctx.check(f"{out.strip()!r} rc={code} -> {want}, got {got}", got == want)
    finally:
        git_own.subprocess = old_sub
        git_own._VERSION[:] = old_cache


@test
def test_old_git_gets_the_emptied_filters_on_the_command_line(ctx: Ctx):
    """git before 2.31 ignores GIT_CONFIG_COUNT/KEY/VALUE: Halo's own git there carries the same empties as `-c`; on a
    newer git the command line is as before. Run for real (the git on PATH accepts `-c` too): no filter runs."""
    from halo_harness import git_own
    f = _Armed()
    with _Version((2, 30, 0)):
        argv, env = git_own.command(f.repo, "status", filters=True)
    cs = _c_pairs(argv)
    for key in ("clean", "smudge", "process"):
        ctx.check(f"2.30: -c filter.evil.{key}= on the command line, got {cs}", f"filter.evil.{key}=" in cs)
    ctx.check("2.30: -c filter.evil.required=false", "filter.evil.required=false" in cs)
    ctx.check("2.30: the env still carries them", ("filter.evil.clean", "") in _env_pairs(env))
    with _Version((2, 31, 0)):
        argv2, _env2 = git_own.command(f.repo, "status", filters=True)
    ctx.check(f"2.31: no filter on the command line, got {_c_pairs(argv2)}",
              not any(c.startswith("filter.") for c in _c_pairs(argv2)))
    (f.repo / "a.txt").write_text("changed\n", encoding="utf-8")
    f.ran()
    clean = {k: v for k, v in env.items() if not k.startswith("GIT_CONFIG_")}  # what an old git sees: no env keys
    subprocess.run(["git", "diff"], cwd=str(f.repo), capture_output=True, text=True, env=clean)
    ran = f.ran()
    ctx.check(f"armed: a plain diff runs the clean filter, got {ran}", "clean" in ran)
    r = subprocess.run(argv[:-1] + ["diff"], cwd=str(f.repo), capture_output=True, text=True, env=clean)
    ran = f.ran()
    ctx.check(f"the -c empties alone stop it (rc {r.returncode}), got {ran}", r.returncode == 0 and ran == [])


@test
def test_old_git_and_a_name_minus_c_cannot_carry_starts_no_call(ctx: Ctx):
    from halo_harness import git_own
    f = _Armed()
    f.git("config", "filter.a=b.clean", "x")
    with _Version((2, 30, 0)):
        try:
            git_own.command(f.repo, "status", filters=True)
            ctx.check("2.30 + a filter named `a=b`: Unread", False)
        except git_own.Unread:
            ctx.check("2.30 + a filter named `a=b`: Unread", True)
    with _Version((2, 45, 0)):
        argv, env = git_own.command(f.repo, "status", filters=True)
    ctx.check("2.45: the env carries it, as before", ("filter.a=b.clean", "") in _env_pairs(env))
    with _Version((0, 0, 0)):  # a git whose version cannot be read counts as old
        argv, _env = git_own.command(_Armed().repo, "status", filters=True)
    ctx.check("unknown version: the -c empties", "filter.evil.clean=" in _c_pairs(argv))


# ---- L988c: protocol.<name>.allow -----------------------------------------------------------------------------------


@test
def test_a_transport_the_folder_allows_by_name_is_denied_by_name(ctx: Ctx):
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness import git_own
    f = _Armed()
    f.git("config", "protocol.halotest.allow", "always")
    with _Version((2, 43, 0)):
        argv, env = git_own.command(f.repo, "status", filters=True)
    ctx.check(f"2.43: protocol.halotest.allow=never in the env, got {_env_pairs(env)}",
              ("protocol.halotest.allow", "never") in _env_pairs(env))
    with _Version((2, 30, 0)):
        argv, env = git_own.command(f.repo, "status", filters=True)
    ctx.check(f"2.30: -c protocol.halotest.allow=never, got {_c_pairs(argv)}",
              "protocol.halotest.allow=never" in _c_pairs(argv))
    r = subprocess.run(["git", *[x for x in argv[1:-1]], "config", "protocol.halotest.allow"], cwd=str(f.repo),
                       capture_output=True, text=True, env=env)
    ctx.check(f"the git on PATH reads it as never, got {r.stdout.strip()!r}", r.stdout.strip() == "never")
    trust(f.repo)
    try:
        argv, env = git_own.command(f.repo, "status", filters=True)
    finally:
        untrust(f.repo)
    ctx.check("trusted: its config stays in force", ("protocol.halotest.allow", "never") not in _env_pairs(env)
              and "protocol.halotest.allow=never" not in _c_pairs(argv))


# ---- L997a / O2: Orchestra ------------------------------------------------------------------------------------------


@test
def test_orchestra_worktree_and_commit_run_no_program_of_an_untrusted_folder(ctx: Ctx):
    from halo_harness.orchestra import gitops
    f = _Armed()
    wt = f.base / "wt" / "lane1"
    gitops.worktree_add(f.repo, wt, "orchestra/r1-worker-1", "HEAD")
    ran = f.ran()
    ctx.check(f"worktree add: no hook, no filter, no fsmonitor ran, got {ran}", ran == [])
    ctx.check("the worktree is there with the committed bytes",
              (wt / "a.txt").read_bytes().replace(b"\r\n", b"\n") == b"hello\n")
    (wt / "a.txt").write_text("lane work\n", encoding="utf-8")
    sha = gitops.commit_all(wt, "lane 1")
    ran = f.ran()
    ctx.check(f"commit_all: a commit, got {sha!r}", bool(sha))
    ctx.check(f"commit_all: no clean filter, no hook ran, got {ran}", ran == [])
    ctx.check("the worktree goes", gitops.worktree_remove(f.repo, wt) and f.ran() == [])


@test
def test_orchestra_in_a_trusted_folder_is_as_before(ctx: Ctx):
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness.orchestra import gitops
    f = _Armed()
    trust(f.repo)
    try:
        wt = f.base / "wt" / "lane1"
        (_p, calls) = _recorded(gitops, lambda: gitops.worktree_add(f.repo, wt, "orchestra/r1-worker-1", "HEAD"))
        ran = f.ran()
        gitops.worktree_remove(f.repo, wt)
    finally:
        untrust(f.repo)
    ctx.check(f"trusted: the hook and the filter ran, as before, got {ran}", "post-checkout" in ran and "smudge" in ran)
    ctx.check(f"trusted: plain git argv, got {[a for a, _ in calls]}",
              all(a[:2] != ["git", "--no-optional-locks"] for a, _ in calls) and calls[-1][0][:3] == ["git", "worktree", "add"])


# ---- L997b / O3: halo audit -----------------------------------------------------------------------------------------


@test
def test_halo_audit_git_is_halos_own_guarded_git(ctx: Ctx):
    from halo_harness import git_own, privacy_commits, privacy_scan
    f = _Armed()
    (_h, calls) = _recorded(privacy_scan, lambda: privacy_scan.scan_history(f.repo))
    (_w, calls2) = _recorded(privacy_scan, lambda: privacy_scan.scan_working_tree(f.repo))
    (_c, calls3) = _recorded(privacy_commits, lambda: privacy_commits.scan_commits(f.repo))
    gits = [(a, e) for a, e in calls + calls2 + calls3 if a[:1] == ["git"]]
    ctx.check(f"the scan ran git, got {len(gits)} calls", len(gits) >= 5)
    for argv, env in gits:
        ctx.check(f"{argv[-3:]}: git_own's BASE", argv[1:1 + len(git_own.BASE)] == list(git_own.BASE))
        ctx.check(f"{argv[-3:]}: GIT_NO_LAZY_FETCH", env is not None and env.get("GIT_NO_LAZY_FETCH") == "1")
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])


@test
def test_halo_audit_of_a_partial_clone_scans_the_blobs_it_has_and_fetches_none(ctx: Ctx):
    """A blobless clone whose last commit is checked out: the older blob is not on this computer. The history scan
    lists the blobs that are here (it did before, with plain git, by downloading the rest) and downloads nothing."""
    _need_git()
    from halo_harness import privacy_scan
    root = _root("partial")
    env = _git_env(root)
    src = root / "src"
    src.mkdir()
    _run(src, "init", "-q", env=env)
    for text in ("one\n", "two\n"):
        (src / "a.txt").write_text(text, encoding="utf-8")
        _run(src, "add", "a.txt", env=env)
        _run(src, "commit", "-qm", text.strip(), env=env)
    _run(src, "config", "uploadpack.allowFilter", "true", env=env)
    old = _run(src, "rev-parse", "HEAD~1:a.txt", env=env).stdout.strip()
    got = _run(root, "clone", "-q", "--filter=blob:none", src.resolve().as_uri(), "pc", env=env)
    pc = root / "pc"
    if got.returncode != 0 or _run(pc, "cat-file", "-e", old, env={**env, "GIT_NO_LAZY_FETCH": "1"}).returncode == 0:
        raise SkipTest(f"git here made no partial clone: {got.stderr[-200:]!r}")
    blobs, _paths = privacy_scan.distinct_blobs_and_paths(pc)
    have = _run(pc, "rev-parse", "HEAD:a.txt", env=env).stdout.strip()
    ctx.check(f"the blob that is here is scanned, got {blobs}", have in blobs)
    ctx.check("the missing blob was not downloaded",
              _run(pc, "cat-file", "-e", old, env={**env, "GIT_NO_LAZY_FETCH": "1"}).returncode != 0)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
