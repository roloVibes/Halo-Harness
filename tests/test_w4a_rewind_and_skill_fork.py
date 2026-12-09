"""tests.test_w4a_rewind_and_skill_fork -- W4a items 3 and 5:
- `ShadowStore.record_step(..., created=[...])`/`rewind_to` actually
  DELETES a file created by a step once the cursor moves back past it
  (pure, no Session needed -- halo_harness.shadow's own API).
- `git_status_untracked_paths` (the Bash shadow-copy half) on a real git
  repo.
- `tools.skill.SkillTool` with `context: fork`/`agent` runs through the
  existing sub-agent machinery instead of the old "not implemented" error.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()


@test
def test_rewind_deletes_a_file_created_by_a_step_once_undone_past(ctx: Ctx):
    from halo_harness.shadow import ShadowStore

    session_dir = Path(tempfile.mkdtemp(prefix="w4a-shadow-"))
    store = ShadowStore(session_dir)
    real_dir = Path(tempfile.mkdtemp(prefix="w4a-shadow-real-"))
    existing = real_dir / "existing.txt"
    existing.write_text("v1", encoding="utf-8")
    new_file = real_dir / "brand_new.txt"

    # 3.6.0.37 P1, rewritten to the truth: each step changes the real disk first (the old version recorded "v1"
    # over a disk that already held "v1", so "untouched" below could not fail)
    existing.write_text("v2", encoding="utf-8")
    step1 = store.record_step({str(existing): "v2"}, label="Edit(existing)", trigger="tool", created=[],
                              before={str(existing): b"v1"})
    ctx.check("step1 recorded", bool(step1))
    new_file.write_text("created by write", encoding="utf-8")
    step2 = store.record_step({str(new_file): "created by write"}, label="Write(new)", trigger="tool",
                               created=[str(new_file)])
    ctx.check(f"step2 marks brand_new.txt as created, got {step2.get('created')}",
              step2.get("created") == [str(new_file)])

    ctx.check("brand_new.txt exists on disk before undo", new_file.is_file())
    existing.write_text("changed after step 2", encoding="utf-8")
    result = store.undo()
    ctx.check("undo returned a result", result is not None)
    ctx.check(f"brand_new.txt was deleted by undo, got deleted={result.get('deleted')}",
              str(new_file) in (result.get("deleted") or []) and not new_file.exists())
    # 3.6.0.37 (judge F-1), rewritten to the truth: the undo undoes step 2 only, which never touched existing.txt
    ctx.check(f"existing.txt keeps the change made after step 2 (no undone step touched it), got "
              f"{existing.read_text()!r}", existing.is_file() and existing.read_text() == "changed after step 2")

    redo_result = store.redo()
    ctx.check(f"redo recreates brand_new.txt (back to step2's own tree), got exists={new_file.exists()}",
              redo_result is not None and new_file.is_file() and new_file.read_text(encoding="utf-8") == "created by write")


@test
def test_git_status_untracked_paths_finds_a_new_file_in_a_real_repo(ctx: Ctx):
    from halo_harness.shadow import git_status_untracked_paths

    repo = Path(tempfile.mkdtemp(prefix="w4a-gitstatus-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    before = git_status_untracked_paths(repo)
    ctx.check(f"empty repo has no untracked paths, got {before}", before == set())

    new_file = repo / "new_from_bash.txt"
    new_file.write_text("hi", encoding="utf-8")
    after = git_status_untracked_paths(repo)
    ctx.check(f"the new file is reported untracked, got {after}", str(new_file.resolve()) in (after or set()))


@test
def test_git_status_untracked_paths_none_outside_a_repo(ctx: Ctx):
    from halo_harness.shadow import git_status_untracked_paths
    not_a_repo = Path(tempfile.mkdtemp(prefix="w4a-notrepo-"))
    ctx.check("None (the documented limit) for a non-git directory", git_status_untracked_paths(not_a_repo) is None)


# ---- W5 (carried from W4a): tracked files a command modified -------------

@test
def test_git_status_dirty_paths_reports_untracked_and_modified_tracked(ctx: Ctx):
    from halo_harness.shadow import git_status_dirty_paths

    repo = Path(tempfile.mkdtemp(prefix="w5-gitdirty-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    tracked = repo / "tracked.txt"
    tracked.write_text("v1", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)

    clean = git_status_dirty_paths(repo)
    ctx.check(f"freshly committed repo has nothing dirty, got {clean}", clean == {})

    tracked.write_text("v2", encoding="utf-8")
    (repo / "untracked.txt").write_text("new", encoding="utf-8")
    dirty = git_status_dirty_paths(repo)
    ctx.check(f"the modified TRACKED file is reported, got {dirty}",
              dirty.get(str(tracked.resolve())) in ("M ", " M", "MM"))
    ctx.check(f"the untracked file is ALSO reported, got {dirty}",
              dirty.get(str((repo / "untracked.txt").resolve())) == "??")


@test
def test_bash_shadow_captures_both_a_new_file_and_a_modified_tracked_file(ctx: Ctx):
    """The actual W5 fix, end to end through tui/dispatch.py's own Bash
    shadow-copy pair: a command that both creates a file AND modifies an
    already-tracked one gets BOTH captured into the same shadow step, but
    only the brand-new one is marked `created` (so a later undo restores
    the tracked file's PRIOR content instead of deleting it)."""
    from halo_harness.shadow import ShadowStore, git_status_dirty_paths
    from halo_harness.tui.dispatch import _maybe_record_bash_shadow_step

    class _FakeController:
        pass

    class _FakeApp:
        def __init__(self, cwd, shadow_dir):
            self.cwd = cwd
            self.controller = _FakeController()
            self.controller.shadow_dir = shadow_dir

        def run_worker(self, fn, thread=False, name=None):
            fn()  # synchronous in this test -- no real Textual event loop

    repo = Path(tempfile.mkdtemp(prefix="w5-bashshadow-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    tracked = repo / "tracked.txt"
    tracked.write_text("v1", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)

    shadow_dir = Path(tempfile.mkdtemp(prefix="w5-bashshadow-store-"))
    app = _FakeApp(repo, shadow_dir)

    # finding 9 (W6a): `before` is now taken synchronously by the CALLER
    # (agent/loop.py, on the session worker, right before the real command
    # runs) and handed to `_maybe_record_bash_shadow_step` directly --
    # simulated here with a plain direct call, no separate worker/race.
    before = git_status_dirty_paths(repo)
    # The "Bash command" this step represents: modifies the tracked file
    # AND creates a new one, exactly the combination v1 (untracked-only)
    # could never fully capture.
    tracked.write_text("v2", encoding="utf-8")
    new_file = repo / "brand_new.txt"
    new_file.write_text("hi", encoding="utf-8")
    _maybe_record_bash_shadow_step(app, "Bash", {"command": "echo"}, True, before)
    from halo_harness.shadow import drain_jobs
    drain_jobs()  # review finding 69: snapshots run on the shared shadow worker

    store = ShadowStore(shadow_dir)
    ctx.check(f"exactly one shadow step was recorded, got {store.steps}", len(store.steps) == 1)
    step = store.steps[0]
    ctx.check(f"the MODIFIED tracked file is captured, got {step['files']}",
              str(tracked.resolve()) in step["files"])
    ctx.check(f"the brand-new file is ALSO captured, got {step['files']}",
              str(new_file.resolve()) in step["files"])
    ctx.check(f"only the brand-new file is marked created, got {step['created']}",
              step["created"] == [str(new_file.resolve())])

    # /rewind actually restores the tracked file's PRIOR content (v2, this
    # step's own snapshot), not just deletes it -- the whole point of
    # capturing it at all. `rewind_to` (not `undo`, which needs a step
    # BEFORE the cursor and there's only this one) re-applies this exact
    # step's tree directly.
    tracked.write_text("v3 (further edited after the shadow step)", encoding="utf-8")
    # 3.6.0.37 (judge F-1), rewritten to the truth: a rewind to the step the store is at undoes no step and
    # writes nothing; going back to it from before it (undo, then this rewind: a redo) writes its files again
    store.undo()
    result = store.rewind_to(step["id"])
    ctx.check(f"rewind restored tracked.txt's own v2 content, got {tracked.read_text(encoding='utf-8')!r}",
              result is not None and tracked.read_text(encoding="utf-8") == "v2")


@test
def test_bash_shadow_puts_back_a_tracked_clean_file_from_git(ctx: Ctx):
    """3.6.0.37 P1 (Q4): a tracked file that was clean before a Bash command gets its "before" from git's own
    objects, so undoing the command's step puts its committed content back and deletes the new file."""
    from halo_harness.shadow import ShadowStore, drain_jobs, git_status_dirty_paths
    from halo_harness.tui.dispatch import _maybe_record_bash_shadow_step
    from types import SimpleNamespace

    repo = Path(tempfile.mkdtemp(prefix="p1-bashgit-"))
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"],
                 ["config", "core.autocrlf", "false"]):
        subprocess.run(["git", *args], cwd=str(repo), check=True)
    tracked = repo / "tracked.txt"
    tracked.write_bytes(b"committed\r\nline two\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)
    shadow_dir = Path(tempfile.mkdtemp(prefix="p1-bashgit-store-"))
    app = SimpleNamespace(cwd=repo, controller=SimpleNamespace(shadow_dir=shadow_dir))
    before = git_status_dirty_paths(repo)
    tracked.write_bytes(b"changed by the command\n")
    new_file = repo / "made.txt"
    new_file.write_text("new", encoding="utf-8")
    _maybe_record_bash_shadow_step(app, "Bash", {"command": "echo"}, True, before)
    drain_jobs()
    store = ShadowStore(shadow_dir)
    ctx.check(f"one step, got {len(store.steps)}", len(store.steps) == 1)
    result = store.undo()
    ctx.check("undo of the command's step does something", result is not None)
    ctx.check(f"the tracked file holds its committed bytes again, got {tracked.read_bytes()!r}",
              tracked.read_bytes() == b"committed\r\nline two\n")
    ctx.check("the file the command made is deleted", not new_file.exists())


@test
def test_bash_shadow_keeps_no_before_on_a_git_error_or_timeout_and_still_records(ctx: Ctx):
    """3.6.0.37 P1 (Q4): git's answer for a clean tracked file's "before" failing (an error, or past its time limit)
    keeps no before: the Bash step is still recorded, nothing raises. Rewritten to the truth in the second pass (judge
    F-2/F-3): the read is one git process, stopped at the time limit and ended (a stand-in process; the budget made
    short for the test)."""
    import threading
    import time
    from types import SimpleNamespace
    from halo_harness import shadow
    from halo_harness.tui.dispatch import _maybe_record_bash_shadow_step

    class _Hung(_StandInGit):
        def __init__(self):
            super().__init__(b"", rc=0)
            self.ended = threading.Event()

        def restart(self):
            self.killed = False
            self.ended.clear()

        def read(self, n=-1):
            self.reads.append(n)
            self.ended.wait(30)
            return b""

        def poll(self):
            return 0 if self.killed else None

        def kill(self):
            self.killed = True
            self.ended.set()
    real_popen, real_budget = shadow.subprocess.Popen, shadow.BASH_BEFORE_BUDGET_S
    for how in ("error", "timeout"):
        git = _StandInGit(b"", rc=128) if how == "error" else _Hung()
        repo = _git_repo_with_one_commit(f"p1-bashgit-{how}-")
        app = SimpleNamespace(cwd=repo, controller=SimpleNamespace(shadow_dir=Path(tempfile.mkdtemp(prefix="p1-st-"))))
        before = shadow.git_status_dirty_paths(repo)
        (repo / "tracked.txt").write_bytes(b"changed by the command\n")
        shadow.subprocess.Popen, shadow.BASH_BEFORE_BUDGET_S = git.popen(real_popen), 0.5
        try:
            started = time.monotonic()
            got = shadow.git_head_before(repo / "tracked.txt", timeout=0.5)
            took = time.monotonic() - started
            _maybe_record_bash_shadow_step(app, "Bash", {"command": "echo"}, True, before)
            shadow.drain_jobs()
        finally:
            shadow.subprocess.Popen, shadow.BASH_BEFORE_BUDGET_S = real_popen, real_budget
        steps = shadow.ShadowStore(app.controller.shadow_dir).steps
        ctx.check(f"{how}: no before from git, got {got!r}", got is None)
        ctx.check(f"{how}: the step is recorded with no before, got {steps}",
                  len(steps) == 1 and "before" not in steps[0]
                  and str((repo / "tracked.txt").resolve()) in steps[0]["files"])  # resolved: macOS's /var is a link
        if how == "timeout":
            ctx.check(f"timeout: stopped at its limit and the process ended, took {took:.1f} s, killed={git.killed}",
                      took < 20 and git.killed)


@test
def test_a_bash_commands_before_reads_share_one_time_budget(ctx: Ctx):
    """3.6.0.37 (judge F-2): all of one Bash command's before-reads from git share ONE budget, the named constant
    `BASH_BEFORE_BUDGET_S` (5 s in total). 200 changed tracked files read slowly (a stand-in reader on a stand-in
    clock, 0.125 s each): the reads end within the budget, each read is given only what is left of it, the step is
    recorded with every file, and the files past the budget have no before (an undo leaves them as they are)."""
    from types import SimpleNamespace
    from halo_harness import shadow, shadow_record
    ctx.check(f"the budget is a named constant of 5 s, got {getattr(shadow, 'BASH_BEFORE_BUDGET_S', None)}",
              getattr(shadow, "BASH_BEFORE_BUDGET_S", None) == 5.0)
    repo = _git_repo_with_one_commit("p1-budget-")
    names = [f"f{i:03d}.txt" for i in range(200)]
    for n in names:
        (repo / n).write_bytes(b"committed\n")
    subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "many"], cwd=str(repo), check=True)
    before = shadow.git_status_dirty_paths(repo)
    for n in names:
        (repo / n).write_bytes(b"changed by the command\n")
    clock, given = [100.0], []

    def slow_read(path, timeout=None):
        given.append((clock[0], timeout))
        clock[0] += 0.125
        return b"committed\n"
    controller = SimpleNamespace(shadow_dir=Path(tempfile.mkdtemp(prefix="p1-budget-st-")))
    real_read, real_clock = shadow.git_head_before, getattr(shadow_record, "_clock", None)
    shadow.git_head_before, shadow_record._clock = slow_read, lambda: clock[0]
    try:
        shadow_record.record_bash_step(controller, repo, before, turn=1)
    finally:
        shadow.git_head_before = real_read
        if real_clock is None:
            del shadow_record._clock
        else:
            shadow_record._clock = real_clock
    ctx.check(f"the reads end within the budget: 40 of 0.125 s, got {len(given)}, ended at {clock[0] - 100.0:.3f} s",
              len(given) == 40 and clock[0] - 100.0 <= 5.0 + 1e-6)
    ctx.check("each read is given only what is left of the budget",
              all(t is not None and 0 < t <= 5.0 - (at - 100.0) + 1e-6 for at, t in given))
    store = shadow.ShadowStore(controller.shadow_dir)
    ctx.check(f"the step is recorded with every file, got {len(store.steps)} step(s)",
              len(store.steps) == 1 and len(store.steps[0]["files"]) == 200)
    store.undo()
    back = [n for n in names if (repo / n).read_bytes() == b"committed\n"]
    ctx.check(f"only the files read within the budget have a before, got {len(back)} put back", len(back) == 40)


class _StandInGit:
    """A stand-in for one `git cat-file` process: what it was started with, what was read from it, whether it was
    ended. `out` is its stdout's bytes, or None for an endless stream."""

    def __init__(self, out, rc: int = 0):
        self.out, self.rc, self.calls, self.reads, self.killed = out, rc, [], [], False

    def popen(self, real):
        def start(args, *a, **kw):
            if "cat-file" not in args:
                return real(args, *a, **kw)
            self.calls.append((list(args), kw))
            self.restart()
            return self
        return start

    @property
    def stdout(self):
        return self

    def read(self, n=-1):
        self.reads.append(n)
        if self.out is None:
            return b"x" * (n if n and n > 0 else 1 << 20)
        data, self.out = (self.out, b"") if n is None or n < 0 else (self.out[:n], self.out[n:])
        return data

    def restart(self):
        pass

    def close(self):
        pass

    def poll(self):
        return None if self.out is None and not self.killed else self.rc

    def wait(self, timeout=None):
        return self.rc

    def kill(self):
        self.killed = True


@test
def test_the_before_read_from_git_never_downloads_and_reads_a_bounded_output(ctx: Ctx):
    """3.6.0.37 (judge F-3): the before-read runs ONE git process per file with `GIT_LFS_SKIP_SMUDGE=1` and
    `GIT_TERMINAL_PROMPT=0` in its environment; it reads at most the 10 MB cap plus one byte (over it: not kept, the
    process ended); a Git LFS pointer is no before (its text is never written over a real file by a rewind)."""
    from halo_harness import shadow
    repo = _git_repo_with_one_commit("p1-lfs-")
    real = shadow.subprocess.Popen

    def run(git):
        shadow.subprocess.Popen = git.popen(real)
        try:
            return shadow.git_head_before(repo / "tracked.txt")
        finally:
            shadow.subprocess.Popen = real
    git = _StandInGit(b"committed\n")
    got = run(git)
    env = (git.calls[0][1].get("env") or {}) if git.calls else {}
    ctx.check(f"one git process, its bytes, got {len(git.calls)} {got!r}", len(git.calls) == 1 and got == b"committed\n")
    ctx.check(f"git is told never to download (LFS) nor to ask, got {env.get('GIT_LFS_SKIP_SMUDGE')!r} "
              f"{env.get('GIT_TERMINAL_PROMPT')!r}", env.get("GIT_LFS_SKIP_SMUDGE") == "1"
              and env.get("GIT_TERMINAL_PROMPT") == "0" and env.get("PATH") == os.environ.get("PATH"))
    git = _StandInGit(None)
    got = run(git)
    ctx.check(f"an endless output: not kept, at most the cap plus one byte read, the process ended, got {got!r} "
              f"{git.reads[:3]} killed={git.killed}", got is shadow.NOT_KEPT and git.killed
              and sum(git.reads) <= shadow.SHADOW_BEFORE_MAX_BYTES + 1 and all(r > 0 for r in git.reads))
    pointer = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"0" * 64 + b"\nsize 123456789\n"
    got = run(_StandInGit(pointer))
    ctx.check(f"a Git LFS pointer is no before, got {got!r}", got is None)
    big = repo / "tracked.txt"
    before = shadow.git_status_dirty_paths(repo)
    big.write_bytes(b"the real large file\n")
    from types import SimpleNamespace
    from halo_harness import shadow_record
    controller = SimpleNamespace(shadow_dir=Path(tempfile.mkdtemp(prefix="p1-lfs-st-")))
    shadow.subprocess.Popen = _StandInGit(pointer).popen(real)
    try:
        shadow_record.record_bash_step(controller, repo, before, turn=1)
    finally:
        shadow.subprocess.Popen = real
    store = shadow.ShadowStore(controller.shadow_dir)
    store.rewind_to("session-start")
    ctx.check(f"a rewind never writes a pointer's text over the real file, got {big.read_bytes()[:30]!r}",
              len(store.steps) == 1 and big.read_bytes() == b"the real large file\n")


def _git_repo_with_one_commit(prefix: str) -> Path:
    repo = Path(tempfile.mkdtemp(prefix=prefix))
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"],
                 ["config", "core.autocrlf", "false"]):
        subprocess.run(["git", *args], cwd=str(repo), check=True)
    (repo / "tracked.txt").write_bytes(b"committed\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)
    return repo


@test
def test_a_helpers_bash_in_its_worktree_never_lets_a_rewind_delete_mains_untracked_file(ctx: Ctx):
    """3.6.0.37 (F3, data loss): a helper with its own worktree runs a Bash command. Its "before" was taken in the
    worktree and its "after" in main's folder, so every untracked file of main's folder looked made by the command
    and a later rewind deleted it. Driven through a real Session (the stand-in helper, its cwd the worktree) and
    the terminal's own recorder (main's cwd)."""
    from types import SimpleNamespace
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from halo_harness.shadow import ShadowStore, drain_jobs
    from halo_harness.tui.dispatch import _maybe_record_shadow_step
    from tests.helpers.fake_home import build_fake_home
    from tests.helpers.mock_openai import MockUpstream, SCENARIOS, ScriptedTurns

    main = Path(tempfile.mkdtemp(prefix="f3-main-"))
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=str(main), check=True)
    (main / "README.md").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(main), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(main), check=True)
    worktree = Path(tempfile.mkdtemp(prefix="f3-wt-")) / "wt"
    subprocess.run(["git", "worktree", "add", "-q", str(worktree)], cwd=str(main), check=True,
                   capture_output=True)
    mine = main / "my-notes.txt"
    mine.write_text("the person's own untracked file", encoding="utf-8")

    SCENARIOS["f3-wt-bash"] = ScriptedTurns([
        [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
         {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "call_1", "type": "function",
          "function": {"name": "Bash", "arguments": json.dumps({"command": "echo hi > made.txt"})}}]}}]},
         {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}],
        [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
         {"choices": [{"index": 0, "delta": {"content": "done"}}]},
         {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]])
    fh = build_fake_home()
    mock = MockUpstream().start()
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        model = "or:mock/f3-wt-bash"
        helper = Session(
            cwd=worktree, model_ref=parse_model_ref(model), model_profile=ModelProfile(),
            creds=ProviderCreds(base_url=mock.base_url, api_key="k"),
            state_dir=Path(tempfile.mkdtemp(prefix="f3-state-")), model_label=model,
            session_context=SessionContext(cwd=worktree, model_label=model, bare=True),
            openrouter_base_url=mock.base_url, max_turns=4,
            permission_engine=PermissionEngine(mode="bypassPermissions", cwd=worktree), agents={}, routes={},
        )
        evs = list(helper.turn("make a file"))
    finally:
        mock.stop()
        os.environ.pop("BRIDGE_OPENROUTER_BASE_URL", None)
        os.environ.pop("BRIDGE_TEST_HOME", None)
    ready = next((e for e in evs if e.kind == "tool_use_ready" and e.data.get("id") == "call_1"), None)
    result = next((e for e in evs if e.kind == "tool_result" and e.data.get("id") == "call_1"), None)
    ctx.check("the helper's command ran in its worktree", (worktree / "made.txt").is_file() and result is not None)
    if result is None or ready is None:
        return
    store_dir = Path(tempfile.mkdtemp(prefix="f3-shadow-"))
    app = SimpleNamespace(controller=SimpleNamespace(shadow_dir=store_dir), cwd=main,
                          _pending_tool_inputs={"call_1": ("Bash", ready.data["input"], None)})
    _maybe_record_shadow_step(app, "call_1", bool(result.data.get("ok")), result.data.get("bash_shadow_before"),
                              turn=result.turn, shadow=result.shadow)
    drain_jobs(10.0)
    store = ShadowStore(store_dir)
    recorded = [p for s in store.steps for p in s.get("files") or []]
    ctx.check(f"main's untracked file is not in the helper's step, got {recorded}",
              not any(Path(p).name == "my-notes.txt" for p in recorded))
    while store.undo() is not None:
        pass
    ctx.check("after undoing every step, main's untracked file is still there", mine.is_file())
    ctx.check("and the file the helper's command made is deleted", not (worktree / "made.txt").exists())


@test
def test_f9_w6a_git_status_dirty_paths_from_a_subdirectory_resolves_correctly(ctx: Ctx):
    """finding 9 (W6a): `git status --porcelain` paths are relative to the
    REPO ROOT, never to `cwd` -- joining straight to `cwd` (the old code)
    doubled the leading segment for any subdirectory cwd (`sub/new.txt`
    under `cwd=<repo>/sub` became `<repo>/sub/sub/new.txt`), so nothing a
    command created from a subdirectory was ever actually found."""
    from halo_harness.shadow import git_status_dirty_paths

    repo = Path(tempfile.mkdtemp(prefix="w6a-f9-repo-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)
    sub = repo / "sub"
    sub.mkdir()
    (sub / "new.txt").write_text("hi", encoding="utf-8")

    dirty = git_status_dirty_paths(sub)
    expected = str((sub / "new.txt").resolve())
    ctx.check(f"the real path is reported (not doubled), got {dirty}", dirty.get(expected) == "??")
    ctx.check(f"no doubled sub{os.sep}sub segment leaked into any reported path, got {dirty}",
              not any((f"sub{os.sep}sub") in p for p in dirty))


@test
def test_f8_w6a_bash_shadow_round_trips_a_binary_file_byte_exact(ctx: Ctx):
    """finding 8 (W6a): a Bash command that writes a BINARY file (a PNG
    here) must round-trip byte-exact through the shadow store -- reading
    it as text with `errors="replace"` (the old, unconditional behavior)
    mangled it before `record_step` ever got a chance to store it right,
    and `rewind_to` used to re-mangle it a second time on the way back out
    even if the first mangling were somehow fixed."""
    from halo_harness.shadow import ShadowStore, git_status_dirty_paths
    from halo_harness.tui.dispatch import _maybe_record_bash_shadow_step

    class _FakeController:
        pass

    class _FakeApp:
        def __init__(self, cwd, shadow_dir):
            self.cwd = cwd
            self.controller = _FakeController()
            self.controller.shadow_dir = shadow_dir

        def run_worker(self, fn, thread=False, name=None):
            fn()

    repo = Path(tempfile.mkdtemp(prefix="w6a-f8-repo-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)

    shadow_dir = Path(tempfile.mkdtemp(prefix="w6a-f8-store-"))
    app = _FakeApp(repo, shadow_dir)

    before = git_status_dirty_paths(repo)
    png = repo / "image.png"
    # A tiny but genuinely binary payload: a PNG signature plus NUL and
    # high bytes that are NOT valid UTF-8 on their own.
    original_bytes = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) + b"\x00\xff\xfe\x00more binary data"
    png.write_bytes(original_bytes)
    _maybe_record_bash_shadow_step(app, "Bash", {"command": "echo"}, True, before)
    from halo_harness.shadow import drain_jobs
    drain_jobs()  # review finding 69: snapshots run on the shared shadow worker

    store = ShadowStore(shadow_dir)
    ctx.check(f"exactly one shadow step was recorded, got {store.steps}", len(store.steps) == 1)
    step = store.steps[0]
    ctx.check(f"the binary file is captured, got {step['files']}", str(png.resolve()) in step["files"])

    png.write_bytes(b"corrupted after the shadow step")
    # 3.6.0.37 (judge F-1), rewritten to the truth: a rewind to the step the store is at undoes no step and
    # writes nothing; going back to it from before it (undo, then this rewind: a redo) writes its files again
    store.undo()
    result = store.rewind_to(step["id"])
    ctx.check(f"rewind restored the ORIGINAL bytes exactly, got {len(png.read_bytes())} bytes "
              f"(wanted {len(original_bytes)})", result is not None and png.read_bytes() == original_bytes)


@test
def test_f8_w6a_bash_shadow_round_trips_crlf_text_without_doubling_it(ctx: Ctx):
    """Regression pin for a real bug this round's own first attempt at
    finding 8 introduced: a text file with NATIVE CRLF line endings (an
    ordinary file on Windows, or any file that just happens to use them)
    read via `read_bytes()` (never `read_text()`, so a BINARY file round-
    trips byte-exact too) carries a literal "\\r\\n" in the resulting
    string -- writing that back out through `write_text` (which itself
    translates every bare "\\n" to "\\r\\n" on Windows) doubled the "\\r"
    ("\\r\\n" -> "\\r\\r\\n"). The whole pipeline must stay byte-exact
    with NO text-mode translation anywhere in it."""
    from halo_harness.shadow import ShadowStore, git_status_dirty_paths
    from halo_harness.tui.dispatch import _maybe_record_bash_shadow_step

    class _FakeController:
        pass

    class _FakeApp:
        def __init__(self, cwd, shadow_dir):
            self.cwd = cwd
            self.controller = _FakeController()
            self.controller.shadow_dir = shadow_dir

        def run_worker(self, fn, thread=False, name=None):
            fn()

    repo = Path(tempfile.mkdtemp(prefix="w6a-f8-crlf-repo-"))
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True)

    shadow_dir = Path(tempfile.mkdtemp(prefix="w6a-f8-crlf-store-"))
    app = _FakeApp(repo, shadow_dir)

    before = git_status_dirty_paths(repo)
    doc = repo / "doc.txt"
    original_bytes = b"line one\r\nline two\r\n"  # NATIVE CRLF, written raw (never via write_text)
    doc.write_bytes(original_bytes)
    _maybe_record_bash_shadow_step(app, "Bash", {"command": "echo"}, True, before)
    from halo_harness.shadow import drain_jobs
    drain_jobs()  # review finding 69: snapshots run on the shared shadow worker

    store = ShadowStore(shadow_dir)
    ctx.check(f"exactly one shadow step was recorded, got {store.steps}", len(store.steps) == 1)
    step = store.steps[0]

    doc.write_bytes(b"corrupted after the shadow step")
    # 3.6.0.37 (judge F-1), rewritten to the truth: a rewind to the step the store is at undoes no step and
    # writes nothing; going back to it from before it (undo, then this rewind: a redo) writes its files again
    store.undo()
    result = store.rewind_to(step["id"])
    ctx.check(f"rewind restored the ORIGINAL CRLF bytes exactly (never doubled), got {doc.read_bytes()!r} "
              f"(wanted {original_bytes!r})", result is not None and doc.read_bytes() == original_bytes)


@test
def test_skill_tool_context_fork_runs_through_a_subagent(ctx: Ctx):
    from halo_harness.agent.subagent import AgentRuntime
    from halo_harness.config.agents_md import AgentSpec
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.skill import SkillTool

    cwd = Path(tempfile.mkdtemp(prefix="w4a-skillfork-"))
    skills_dir = cwd / ".claude" / "skills" / "my-skill"
    skills_dir.mkdir(parents=True)
    (skills_dir / "SKILL.md").write_text(
        "---\nname: my-skill\ndescription: a test skill\ncontext: fork\n---\nDo the thing: $ARGUMENTS\n",
        encoding="utf-8",
    )

    captured = {}

    def _fake_run_agent_call(*, runtime, tool_id, tool_input, tool_name, on_event=None):
        captured["tool_input"] = tool_input
        from halo_harness.tools.base import ToolResult
        return [], ToolResult("fork ran with: " + tool_input["prompt"])

    import halo_harness.agent.subagent as subagent_mod
    original = subagent_mod.run_agent_call
    subagent_mod.run_agent_call = _fake_run_agent_call
    try:
        runtime = AgentRuntime(parent=None, agents={"general-purpose": AgentSpec(name="general-purpose", description="gp")})
        ctx_obj = ToolContext(cwd=cwd, agent_runtime=runtime, tool_use_id="toolu_1")
        result = SkillTool().run({"skill": "my-skill", "args": "hello"}, ctx_obj)
        ctx.check(f"result not an error, got {result.content!r}", not result.is_error)
        ctx.check(f"dispatched through run_agent_call with the expanded body, got {captured.get('tool_input')}",
                  captured.get("tool_input", {}).get("subagent_type") == "general-purpose"
                  and "hello" in captured.get("tool_input", {}).get("prompt", ""))
        ctx.check(f"tool result is the sub-agent's own result, got {result.content!r}",
                  result.content == "fork ran with: Do the thing: hello")
    finally:
        subagent_mod.run_agent_call = original


@test
def test_skill_tool_context_fork_without_agent_runtime_is_a_clean_error(ctx: Ctx):
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.skill import SkillTool

    cwd = Path(tempfile.mkdtemp(prefix="w4a-skillfork2-"))
    skills_dir = cwd / ".claude" / "skills" / "my-skill2"
    skills_dir.mkdir(parents=True)
    (skills_dir / "SKILL.md").write_text(
        "---\nname: my-skill2\ndescription: a test skill\ncontext: agent\n---\nBody text\n", encoding="utf-8")
    ctx_obj = ToolContext(cwd=cwd, agent_runtime=None)
    result = SkillTool().run({"skill": "my-skill2"}, ctx_obj)
    ctx.check(f"honest error naming the real constraint, got {result.content!r}",
              result.is_error and "sub-agents are not available" in result.content.lower())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
