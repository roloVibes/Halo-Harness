"""tests.test_security_round7_owngit -- 3.6.0.46 round two, area B (Halo's OWN git calls in the project folder).

Try it (an agent's or a workflow's: Studio's button, the builder's Try it tools, `halo agents try`) copies the project
with `git worktree add --detach` (halo_harness/crew/trial_run.py `throwaway`) and removes the copy afterwards
(`drop`). In a folder the user has NOT trusted those calls go through halo_harness/git_own.py with `filters=True`,
exactly as halo_harness/worktree.py's do: the folder's `core.fsmonitor`, its filters and its `post-checkout` hook do
not run. In a trusted folder the command line is the one the joined code built (plain git; its hooks and filters run).

Real git (skipped when git is absent); the planted programs append to a marker file.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

# A scoped home: whether a folder is trusted is read from it.
os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r7b-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)

test, TESTS = new_registry()


class _Armed:
    """A committed repo whose own config names marker-writing programs for fsmonitor and a smudge/clean filter, and
    whose `.git/hooks` holds a `post-checkout` hook (the shape the docs writer ran on the joined code)."""

    def __init__(self):
        if not shutil.which("git"):
            raise SkipTest("git is not installed")
        self.base = Path(tempfile.mkdtemp(prefix="halo-r7b-"))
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
        hook = self.repo / ".git" / "hooks" / "post-checkout"
        hook.write_text(f"#!/bin/sh\n{self.prog('post-checkout')}\n", encoding="utf-8")
        os.chmod(hook, 0o755)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=str(self.repo), check=True, capture_output=True, text=True)

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got

    def worktrees(self) -> str:
        return self.git("worktree", "list", "--porcelain").stdout


class _Recorder:
    """Stands in for trial_run's `subprocess` module: records each run's argv and env, then runs it for real."""

    def __init__(self, real):
        self._real = real
        self.calls: "list[tuple[list, dict | None]]" = []

    def __getattr__(self, name):
        return getattr(self._real, name)

    def run(self, argv, *a, **kw):
        self.calls.append((list(argv), kw.get("env")))
        return self._real.run(argv, *a, **kw)


def _recorded(fn):
    from halo_harness.crew import trial_run
    rec = _Recorder(trial_run.subprocess)
    old = trial_run.subprocess
    trial_run.subprocess = rec
    try:
        out = fn()
    finally:
        trial_run.subprocess = old
    return out, rec.calls


@test
def test_try_it_copy_runs_no_program_of_an_untrusted_folder(ctx: Ctx):
    """The docs writer's run on the joined code: `throwaway` in an untrusted armed folder started the fsmonitor, the
    smudge filter and the post-checkout hook. Now none runs, the copy is still a worktree of HEAD, and `drop` removes
    it and its record."""
    from halo_harness.crew import trial_run
    f = _Armed()
    # the fixture is armed: a plain `git worktree add` runs the hook and the smudge filter
    probe = f.base / "probe"
    subprocess.run(["git", "worktree", "add", "--detach", str(probe), "HEAD"], cwd=str(f.repo), capture_output=True)
    armed = f.ran()
    subprocess.run(["git", "worktree", "remove", "--force", str(probe)], cwd=str(f.repo), capture_output=True)
    f.ran()
    ctx.check(f"a plain worktree add DOES run the planted programs (armed), got {armed}",
              "post-checkout" in armed and "smudge" in armed)
    copy, words, repo = trial_run.throwaway(f.repo)
    ran = f.ran()
    try:
        ctx.check(f"no planted program ran during the copy, got {ran}", ran == [])
        ctx.check(f"the copy is still a worktree of HEAD, got {words!r}",
                  repo is not None and "a throwaway copy of" in words and (copy / "a.txt").is_file())
        ctx.check("the copy holds the committed bytes (no smudge)",
                  (copy / "a.txt").read_bytes().replace(b"\r\n", b"\n") == b"hello\n")
    finally:
        trial_run.drop(copy, repo)
    ran = f.ran()
    ctx.check(f"no planted program ran during the removal, got {ran}", ran == [])
    ctx.check("the copy is gone", not copy.exists())
    ctx.check(f"the worktree record is gone, got {f.worktrees()!r}", str(copy.name) not in f.worktrees()
              and f.worktrees().count("worktree ") == 1)


@test
def test_try_it_command_line_carries_worktree_py_switches_in_an_untrusted_folder(ctx: Ctx):
    """Every git call of Try it's add, remove and prune is `git_own.command(repo, ..., filters=True)`'s argv and env,
    the same builder halo_harness/worktree.py's own calls use."""
    from halo_harness import git_own
    from halo_harness.crew import trial_run
    f = _Armed()
    (copy, words, repo), calls = _recorded(lambda: trial_run.throwaway(f.repo))
    (_, drops) = _recorded(lambda: trial_run.drop(copy, repo))
    f.ran()
    calls += drops
    gits = [(a, e) for a, e in calls if a[:1] == ["git"]]
    ctx.check(f"three git calls (add, remove, prune), got {[a[-4:] for a, _ in gits]}", len(gits) == 3)
    for argv, env in gits:
        sub = argv[argv.index("worktree"):]
        want, want_env = git_own.command(f.repo, *sub, filters=True)
        ctx.check(f"{sub[:2]}: the argv is git_own's, got {argv}", argv == want)
        ctx.check(f"{sub[:2]}: the hooks dir points nowhere", f"core.hooksPath={git_own.NO_HOOKS}" in argv)
        ctx.check(f"{sub[:2]}: the folder's filter is emptied in the env",
                  env is not None and any(env.get(f"GIT_CONFIG_KEY_{i}") == "filter.evil.smudge"
                                          and env.get(f"GIT_CONFIG_VALUE_{i}") == ""
                                          for i in range(int(env.get("GIT_CONFIG_COUNT") or 0))))
        ctx.check(f"{sub[:2]}: the env is git_own's", env is not None and all(
            env.get(k) == v for k, v in want_env.items() if k.startswith("GIT_")))


@test
def test_try_it_in_a_trusted_folder_is_as_before(ctx: Ctx):
    """A folder the user trusts: the command line is the joined code's plain `git worktree ...`, and the folder's own
    post-checkout hook and filter run, as before."""
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness.crew import trial_run
    f = _Armed()
    trust(f.repo)
    try:
        (copy, words, repo), calls = _recorded(lambda: trial_run.throwaway(f.repo))
        ran = f.ran()
        (_, drops) = _recorded(lambda: trial_run.drop(copy, repo))
    finally:
        untrust(f.repo)
    calls += drops
    gits = [a for a, _ in calls if a[:1] == ["git"]]
    ctx.check(f"trusted: the hook and the filter ran, as before, got {ran}",
              "post-checkout" in ran and "smudge" in ran)
    ctx.check(f"trusted: the argv is the joined code's, got {gits}",
              gits == [["git", "worktree", "add", "--detach", str(copy), "HEAD"],
                       ["git", "worktree", "remove", "--force", str(copy)],
                       ["git", "worktree", "prune"]])
    ctx.check("trusted: the copy is gone", not copy.exists())


def _record_module(mod, fn):
    rec = _Recorder(mod.subprocess)
    old = mod.subprocess
    mod.subprocess = rec
    try:
        out = fn()
    finally:
        mod.subprocess = old
    return out, rec.calls


@test
def test_terminal_status_bar_branch_is_halos_own_git(ctx: Ctx):
    """The terminal's status bar reads the branch every few seconds, unasked: `git rev-parse --abbrev-ref HEAD` goes
    through git_own (fsmonitor off, no transport, no optional locks); the answer is the branch, as before."""
    from types import SimpleNamespace
    from halo_harness import git_own
    from halo_harness.tui import app as tui_app
    f = _Armed()
    branch, calls = _record_module(tui_app, lambda: tui_app.BridgeApp._git_branch(SimpleNamespace(cwd=f.repo)))
    ran = f.ran()
    gits = [a for a, _ in calls if a[:1] == ["git"]]
    want, _ = git_own.command(f.repo, "rev-parse", "--abbrev-ref", "HEAD")
    ctx.check(f"one git call, git_own's argv, got {gits}", gits == [want])
    ctx.check(f"the branch is read, got {branch!r}", branch == f.git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "")
    ctx.check(f"no planted program ran, got {ran}", ran == [])


@test
def test_sub_agent_worktree_branch_is_halos_own_git(ctx: Ctx):
    """A sub-agent with `isolation: worktree` reads its worktree's branch when it starts, unasked: that
    `git rev-parse --abbrev-ref HEAD` goes through git_own too; the branch is still captured."""
    from halo_harness import git_own
    from halo_harness.agent import subagent
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.config.agents_md import AgentSpec
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    f = _Armed()
    model = "or:mock/r7b-parent"
    parent = Session(
        cwd=f.repo, model_ref=parse_model_ref(model), model_profile=ModelProfile(),
        creds=ProviderCreds(base_url="http://127.0.0.1:9", api_key="k"),
        state_dir=Path(tempfile.mkdtemp(prefix="halo-r7b-state-")), model_label=model,
        session_context=SessionContext(cwd=f.repo, model_label=model, bare=True),
        openrouter_base_url="http://127.0.0.1:9", max_turns=2,
        permission_engine=PermissionEngine(mode="auto", cwd=f.repo), agents={}, routes={})
    spec = AgentSpec(name="wt-agent", description="d", isolation="worktree")
    runtime = subagent.AgentRuntime(parent=parent, agents={"wt-agent": spec}, routes={})
    (child, _meta), calls = _record_module(subagent, lambda: subagent._build_child_session(
        runtime=runtime, spec=spec, agent_id="r7bagent", model_override=None, parent_tool_use_id="toolu_1",
        background=False, role_override=None))
    try:
        revs = [a for a, _ in calls if a[:1] == ["git"] and "rev-parse" in a]
        want, _ = git_own.command(child.cwd, "rev-parse", "--abbrev-ref", "HEAD")
        ctx.check(f"the worktree's branch read is git_own's argv, got {revs}", revs == [want])
        ctx.check(f"the branch is captured, got {child._isolation_worktree_branch!r}",
                  bool(child._isolation_worktree_branch))
    finally:
        subagent._finalize_child_isolation_worktree(child)
    f.ran()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
