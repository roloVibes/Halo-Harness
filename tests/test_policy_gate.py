"""tests.test_policy_gate -- a pack's verdict decides a tool call (Halo 3.3.10.0 R2; agent/policy_gate.py, the seams
in agent/loop.py `_resolve_tool_call`; docs/EXTENSION_API.md "Policy hooks"). A real Session on the mock upstream
with the `policy-fence` fixture pack armed (its `run` is a real process speaking the protocol):

1. a Write outside the project is refused with the pack's own line in the model's tool result, the tool event,
   the transcript row and the permission denial (pack, policy, rule named); no "Permission denied" wording;
2. a Write inside proceeds, its allow verdict on the row;
3. a PreToolUse hook that rewrites the path to outside is asked again and refused;
4. ask reaches the approval card with the pack's line, and a permission mode cycle leaves it parked;
5. a sub-agent's Write outside is refused too, its agent id on the events log row;
6. with no pack armed the loop makes exactly the calls it made before (decide's call count, the events, no
   process, no row);
7. the process starts at session start: the first verdict's time is under a tenth of the budget;
8. (3.3.10.0 R3) the pack catalog unreadable: the last list `armed()` read answers, so the fence still denies, the
   failure said once per call; with nothing ever armed in the process the loop makes the calls it made before.
Run: python -m tests.test_policy_gate
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.policy_session import Upstream, fenced_home, outside, policy_rows, rewrite_hook, session_in  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.turn_session import ThreadedTurn, request_text, text_step, tool_step  # noqa: E402

test, TESTS = new_registry()
LINE = "policy: deny -- fence: outside the project (pack policy-fence, rule outside-project)"


def _results(evs) -> list:
    return [e for e in evs if e.kind == "tool_result"]


def _tool_rows(s) -> list:
    return [n for n in s.log.nodes() if n.get("type") == "tool_result"]


@test
def test_a_write_outside_is_refused_with_the_packs_line(ctx: Ctx):
    with fenced_home() as h:
        target = outside(h)
        with Upstream("pg-deny", [tool_step("Write", {"file_path": str(target), "content": "x"}), text_step("ok")]) as up:
            s = session_in(h, up)
            evs = list(s.turn("write the file"))
            reqs = up.requests
        res = _results(evs)
        ctx.check(f"one refused result with the pack's line, got {[r.data for r in res]}", len(res) == 1
                  and res[0].data["ok"] is False and res[0].data["summary"] == LINE)
        ctx.check("the file was not written", not target.exists())
        ctx.check("the model's tool result is the pack's line", len(reqs) == 2 and LINE in request_text(reqs[1]))
        ctx.check("no Halo wording of its own", "Permission denied" not in request_text(reqs[1]))
        pol = res[0].data.get("policy") or {}
        ctx.check(f"the event carries the verdict, got {pol}", pol.get("line") == "policy: deny -- fence: outside the project"
                  and pol["verdicts"][0]["winner"] is True and pol["verdicts"][0]["rule"] == "outside-project")
        ready = [e for e in evs if e.kind == "tool_use_ready"]
        ctx.check("tool_use_ready carries it too", ready and (ready[0].data.get("policy") or {}).get("line") == pol.get("line"))
        row = _tool_rows(s)[0]
        ctx.check(f"the transcript row carries it, got {row.get('policy')}", (row.get("policy") or {}).get("line") == pol.get("line")
                  and row.get("error_class") == "denied_by_rule")
        d = s.permission_denials[-1] if s.permission_denials else {}
        ctx.check(f"the denial names the pack, policy and rule, got {d}", d.get("pack") == "policy-fence"
                  and d.get("policy") == "fence" and d.get("rule") == "outside-project" and d.get("reason") == LINE)
        rows = policy_rows("before")
        ctx.check(f"the events log row: deny, the winner, this session, got {rows}", rows and rows[-1]["verdict"] == "deny"
                  and rows[-1]["winner"] is True and rows[-1]["session"] == s.log.session_id and rows[-1]["agent"] == "")


@test
def test_a_write_inside_proceeds(ctx: Ctx):
    with fenced_home() as h:
        target = h.repo / "notes.txt"
        with Upstream("pg-inside", [tool_step("Write", {"file_path": str(target), "content": "hi"}), text_step("ok")]) as up:
            s = session_in(h, up, mode="acceptEdits")
            evs = list(s.turn("write the notes"))
        res = _results(evs)
        ctx.check(f"the Write ran, got {[r.data.get('summary') for r in res]}", len(res) == 1 and res[0].data["ok"] is True
                  and target.read_text(encoding="utf-8") == "hi")
        ctx.check("its allow verdict on the row", (res[0].data.get("policy") or {}).get("line")
                  == "policy: allow -- fence: inside the project")


@test
def test_a_hook_rewrite_to_outside_is_asked_again(ctx: Ctx):
    with fenced_home() as h:
        target = outside(h)
        inside = h.repo / "fine.txt"
        with Upstream("pg-rewrite", [tool_step("Write", {"file_path": str(inside), "content": "x"}), text_step("ok")]) as up:
            s = session_in(h, up, mode="acceptEdits", hook_runner=rewrite_hook(h, target))
            evs = list(s.turn("write the file"))
        res = _results(evs)
        ctx.check(f"refused after the rewrite, got {[r.data.get('summary') for r in res]}", len(res) == 1
                  and res[0].data["summary"] == LINE)
        ctx.check("neither file was written", not target.exists() and not inside.exists())
        rows = policy_rows("before")
        ctx.check(f"asked twice: allow on the input, deny on the rewrite, got {[r['verdict'] for r in rows]}",
                  [r["verdict"] for r in rows][-2:] == ["allow", "deny"])


@test
def test_ask_reaches_the_card_and_a_mode_cycle_keeps_it(ctx: Ctx):
    from halo_harness.permissions import Decision
    with fenced_home(HALO_POLICY_TEST_ASK=1) as h:
        target = outside(h)
        with Upstream("pg-ask", [tool_step("Write", {"file_path": str(target), "content": "x"}), text_step("ok")]) as up:
            s = session_in(h, up, interactive=True)
            t = ThreadedTurn(s, "write the file")
            ev = t.wait_for("permission_request")
            want = "policy: ask -- fence: outside the project (pack policy-fence, rule outside-project)"
            ctx.check(f"the card's line names the pack and why, got {ev.data.get('reason')!r}", ev.data.get("reason") == want)
            s.permission_engine.mode = "bypassPermissions"
            ctx.check("a mode cycle never answers a pack's ask", s.reevaluate_pending_permission(ev.data["id"]) is None)
            s.resolve_permission(ev.data["id"], Decision("deny", "not there"))
            t.join()
        ctx.check("answered no: the file was not written", not target.exists())


@test
def test_a_sub_agents_write_outside_is_refused(ctx: Ctx):
    with fenced_home() as h:
        target = outside(h)
        steps = [tool_step("Agent", {"description": "write", "prompt": "write the file", "subagent_type": "general-purpose"}),
                 tool_step("Write", {"file_path": str(target), "content": "x"}, call_id="call_c"),
                 text_step("the child is done"), text_step("done")]
        with Upstream("pg-child", steps) as up:
            s = session_in(h, up, agents=True)
            list(s.turn("delegate the write"))
        ctx.check("the file was not written", not target.exists())
        rows = [r for r in policy_rows("before") if r["verdict"] == "deny"]
        ctx.check(f"the child's call was asked, its agent id on the row, got {rows}", rows and rows[-1]["agent"] != ""
                  and rows[-1]["tool"] == "Write")


def _counted_turn(h, scenario: str, *, gate: bool) -> "tuple[int, list, list]":
    from halo_harness.agent import policy_gate as G
    saved = (G.decide, G.after)
    if not gate:  # the loop as it was before R2: the engine alone, no post-call step
        G.decide = lambda s, item, name, ti, tool: s.permission_engine.decide(name, ti, tool=tool)
        G.after = lambda s, item, tr: tr
    try:
        steps = [tool_step("Write", {"file_path": str(h.repo / f"{scenario}.txt"), "content": "x"}),
                 tool_step("Read", {"file_path": str(h.repo / f"{scenario}.txt")}, call_id="call_r"), text_step("ok")]
        with Upstream(scenario, steps) as up:
            s = session_in(h, up, mode="acceptEdits")
            calls = []
            real = s.permission_engine.decide
            s.permission_engine.decide = lambda *a, **k: (calls.append(a[0]), real(*a, **k))[1]
            evs = list(s.turn("write then read"))
        shape = [(e.kind, sorted((e.data or {}).keys())) for e in evs if e.kind in ("tool_use_ready", "tool_result")]
        return len(calls), shape, _tool_rows(s)
    finally:
        G.decide, G.after = saved


@test
def test_no_pack_armed_is_the_loop_as_before(ctx: Ctx):
    from halo_harness.packs import policy as P
    for label, kw in (("no pack", {"install": False}), ("the pack installed, not armed", {"armed": False})):
        with fenced_home(**kw) as h:
            base_n, base_shape, _ = _counted_turn(h, "pg-base-" + label.split()[0], gate=False)
            n, shape, rows = _counted_turn(h, "pg-gate-" + label.split()[0], gate=True)
            ctx.check(f"{label}: decide called as often as before ({base_n}), got {n}", n == base_n == 2)
            ctx.check(f"{label}: the same events, no policy field", shape == base_shape
                      and all("policy" not in keys for _, keys in shape))
            ctx.check(f"{label}: no policy on a transcript row", all("policy" not in r for r in rows))
            ctx.check(f"{label}: no process, no row", P._procs == {} and policy_rows() == [])


@test
def test_the_process_starts_with_the_session(ctx: Ctx):
    from halo_harness.agent import policy_gate as G
    from halo_harness.packs import policy as P
    with fenced_home() as h:
        G.warm(h.repo)  # what headless.build_session does as a session starts
        procs = list(P._procs.values())
        ctx.check(f"running before the first tool call, got {procs}", len(procs) == 1 and procs[0].alive)
        target = outside(h)
        with Upstream("pg-warm", [tool_step("Write", {"file_path": str(target), "content": "x"}), text_step("ok")]) as up:
            s = session_in(h, up)
            list(s.turn("write"))
        row = policy_rows("before")[-1]
        budget = P.default_budget_ms()
        ctx.check(f"the first verdict under a tenth of the budget ({budget} ms), got {row['ms']} ms",
                  row["ms"] < budget / 10 and procs[0].started == 1)


class _Unreadable:
    """3.3.10.0 R3: the pack catalog's read raises (packs.registry.snapshot, the read `policy.armed` makes); the
    gate's warnings are counted."""

    def __enter__(self):
        import logging
        from halo_harness.agent import policy_gate as G
        from halo_harness.packs import registry
        self.saved, self.warned = registry.snapshot, []
        registry.snapshot = lambda *a, **k: (_ for _ in ()).throw(OSError("the packs folder cannot be read"))
        self.handler = logging.Handler()
        self.handler.emit = lambda r: self.warned.append(r.getMessage())
        G.log.addHandler(self.handler)
        return self

    def __exit__(self, *exc):
        from halo_harness.agent import policy_gate as G
        from halo_harness.packs import registry
        registry.snapshot = self.saved
        G.log.removeHandler(self.handler)


@test
def test_an_unreadable_catalog_keeps_the_last_armed_list(ctx: Ctx):
    from halo_harness.packs import policy as P
    with fenced_home() as h:
        target = outside(h)
        got = P.armed(cwd=h.repo)
        ctx.check(f"armed() keeps the list it read, got {P._last}", [p.id for p in got] == ["fence"] and P._last == got)
        with Upstream("pg-unreadable", [tool_step("Write", {"file_path": str(target), "content": "x"}), text_step("ok")]) as up:
            s = session_in(h, up)
            with _Unreadable() as u:
                evs = list(s.turn("write the file"))
        res = _results(evs)
        ctx.check(f"still refused with the pack's line, got {[r.data.get('summary') for r in res]}", len(res) == 1
                  and res[0].data["summary"] == LINE and not target.exists())
        said = [w for w in u.warned if "could not be read" in w]
        ctx.check(f"the failure said once per call, naming what answers, got {said}", len(said) == 1
                  and "the packs folder cannot be read; the last ones read here answer: policy-fence/fence" in said[0])


@test
def test_nothing_ever_armed_and_an_unreadable_catalog_changes_nothing(ctx: Ctx):
    from halo_harness.packs import policy as P
    with fenced_home(install=False) as h:
        P._last[:] = []  # a fresh process: nothing was ever armed in it
        base_n, base_shape, _ = _counted_turn(h, "pg-fresh-base", gate=False)
        with _Unreadable() as u:
            n, shape, rows = _counted_turn(h, "pg-fresh-gate", gate=True)
        ctx.check(f"decide called as often as before ({base_n}), got {n}", n == base_n == 2)
        ctx.check("the same events, no policy field, no policy row", shape == base_shape
                  and all("policy" not in keys for _, keys in shape) and all("policy" not in r for r in rows))
        ctx.check(f"the failure is said, and nothing answers, got {u.warned}", u.warned
                  and all(w.endswith("cannot be read") for w in u.warned if "could not be read" in w) and P._procs == {})


# -- 3.6.0.43: a TaskStop that names nothing running is not refused where nobody could answer its mode's ask (the
# gate on 3.6.0.42: its 21 real runs list 53 refused TaskStop calls, each whose input the records keep naming nothing;
# four met runs "not a success" for that alone)

STOPS_NOTHING = "this TaskStop names nothing running, and nobody could be asked: the tool answers it with its own error"
STOPS_A_SHELL = ("this TaskStop names a background shell of this session, and nobody could be asked: it ends what a "
                 "command the session was let run started")
JOB, ENDED, HELPER, FOREGROUND = "bash_0123456789", "bash_fedcba9876", "0123456789ab", "ba9876543210"


def _no_one_to_ask(**kw):
    """A session as policy_gate `_engine` reads it: no card, no live asks, no hooks, no prompt tool, an empty job
    registry and task map (a workflow step's agent in a run); `kw` sets any of these."""
    from types import SimpleNamespace
    from halo_harness.agent.jobs import JobRegistry
    from halo_harness.agent.subagent import AgentRuntime
    s = SimpleNamespace(interactive=False, _subagent_live_asks=False, hook_runner=None, permission_prompt_tool=None,
                        permission_prompts=None, job_registry=JobRegistry(parent=None), agent_runtime=AgentRuntime(parent=None))
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def _with_work(tmp: Path, **kw):
    """`_no_one_to_ask` whose registry holds a running shell (JOB) and one that has ended (ENDED), and whose task map
    holds a background helper (HELPER) and a foreground one (FOREGROUND)."""
    import threading
    import time
    from halo_harness.agent.jobs import JobRecord
    s = _no_one_to_ask(**kw)
    s.job_registry.jobs[JOB] = JobRecord(job_id=JOB, command="sleep 30", description="a shell", cwd=str(tmp),
                                         started_at=time.time())
    s.job_registry.jobs[ENDED] = JobRecord(job_id=ENDED, command="echo over", description="an ended shell", cwd=str(tmp),
                                           started_at=time.time(), status="completed", exit_code=0)
    s.agent_runtime.tasks[HELPER] = {"child_session_id": "c1", "spec_name": "general-purpose", "cwd": str(tmp),
                                     "abort_event": threading.Event(), "running_in_process": True}
    s.agent_runtime.tasks[FOREGROUND] = {"child_session_id": "c2", "spec_name": "general-purpose", "cwd": str(tmp),
                                         "abort_event": None, "running_in_process": True}
    return s


def _asks_hook(tmp: Path, fired: "Path | None" = None):
    """A HookRunner with one PermissionRequest command hook on TaskStop: it answers no (and marks `fired`)."""
    import os as _os
    from halo_harness.hooks import HookDef, HookRunner
    script = tmp / "pr_hook.py"
    script.write_text("import json, sys\nfrom pathlib import Path\nsys.stdin.read()\n"
                      + (f"Path({str(fired)!r}).write_text('asked', encoding='utf-8')\n" if fired else "")
                      + "print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PermissionRequest', 'decision': "
                        "{'behavior': 'deny', 'message': 'the person hook answers no'}}}))\n", encoding="utf-8")
    env = {k: v for k, v in _os.environ.items() if not k.startswith("HALO_") and k != "BRIDGE_STATE_DIR"}
    hooks = {"PermissionRequest": [HookDef(type="command", matcher="TaskStop", args=[sys.executable, str(script)])]}
    return HookRunner(hooks, cwd=tmp, session_id="taskstop-gate-test", transcript_path=str(tmp / "t.jsonl"),
                      effective_env=env)


@test
def test_a_taskstop_that_names_nothing_running_is_allowed_where_nobody_could_answer(ctx: Ctx):
    """`_engine` with a real PermissionEngine in `default` and `acceptEdits`, in print mode (the engine refuses its
    mode's ask: the loop then asks nobody, not a PermissionRequest hook and not a prompt tool) and in a session that is
    not print mode with no card, no live asks, no PermissionRequest hook and no prompt tool (a prompt tool set to
    `none` asks nobody): TaskStop {}, {"task_id": "done"}, {"shell_id": ""} and {"task_id": 7} name nothing running,
    so each is allowed, plainly, as any allowed call (the tool answers each with its own error, tools/task_stop.py).
    Red on 9e494e48: print mode's refusal, and elsewhere the mode's ask (refused: nobody could be asked)."""
    import tempfile
    from halo_harness.agent import policy_gate as G
    from halo_harness.permissions import PermissionEngine
    from halo_harness.tools.task_stop import TaskStopTool
    tmp = Path(tempfile.mkdtemp(prefix="halo-taskstop-gate-"))
    hook = _asks_hook(tmp)
    places = (("print mode", True, {}),
              ("print mode, with a PermissionRequest hook and a prompt tool (neither asked of a print-mode refusal)",
               True, {"hook_runner": hook, "permission_prompt_tool": "mcp__x__ask", "permission_prompts": "host"}),
              ("no one to ask", False, {}),
              ("no one to ask, the prompt tool set to none", False,
               {"permission_prompt_tool": "mcp__x__ask", "permission_prompts": "none"}))
    for mode in ("default", "acceptEdits"):
        for where, pm, kw in places:
            engine = PermissionEngine(mode=mode, cwd=tmp, print_mode=pm)
            for ti in ({}, {"task_id": "done"}, {"shell_id": ""}, {"task_id": 7}):
                before = engine.decide("TaskStop", dict(ti), tool=TaskStopTool())
                d = G._engine(_no_one_to_ask(**kw), engine, "TaskStop", dict(ti), TaskStopTool())
                ctx.check(f"{mode}, {where}, TaskStop {ti}: the mode's ask ({before.action}) -> allowed with the plain "
                          f"reason, got {d.action} {d.reason!r}",
                          before.mode_ask and d.action == "allow" and d.reason == STOPS_NOTHING and d.source == "mode"
                          and not d.mode_ask and d.matched_rule is None and d.permission_denial is None)


@test
def test_a_taskstop_that_names_a_shell_of_the_session_is_allowed_where_nobody_could_answer(ctx: Ctx):
    """3.6.0.44 (two real runs: on 3.6.0.43's tag a coder's two TaskStop calls, and before 3.6.0.44's tag one more,
    each naming a background shell Halo had moved a command of that coder to at its time limit, each refused because
    nobody could be asked). `_engine` with a real PermissionEngine in `default` and `acceptEdits`, in print mode and
    in a session that is not print mode with nobody to ask (the places of the test above): a TaskStop naming a job of
    the session's registry -- by task_id, by shell_id, as the tool reads it (an empty task_id, then the shell_id), and
    one that has ended -- is allowed, plainly, as any allowed call (the tool stops the shell, or answers that it
    already ended, agent/jobs.py `kill`). Red on 7f5ec81e: print mode's refusal, and elsewhere the mode's ask."""
    import tempfile
    from halo_harness.agent import policy_gate as G
    from halo_harness.permissions import PermissionEngine
    from halo_harness.tools.task_stop import TaskStopTool
    tmp = Path(tempfile.mkdtemp(prefix="halo-taskstop-shell-"))
    hook = _asks_hook(tmp)
    places = (("print mode", True, {}),
              ("print mode, with a PermissionRequest hook and a prompt tool (neither asked of a print-mode refusal)",
               True, {"hook_runner": hook, "permission_prompt_tool": "mcp__x__ask", "permission_prompts": "host"}),
              ("no one to ask", False, {}),
              ("no one to ask, the prompt tool set to none", False,
               {"permission_prompt_tool": "mcp__x__ask", "permission_prompts": "none"}))
    names = (("a running shell by task_id", {"task_id": JOB}), ("a running shell by shell_id", {"shell_id": JOB}),
             ("an empty task_id, then the shell's shell_id", {"task_id": "", "shell_id": JOB}),
             ("a shell that has ended", {"task_id": ENDED}))
    ctx.check("the gate's own words for it", G.STOPS_A_SHELL == STOPS_A_SHELL and G.STOPS_NOTHING == STOPS_NOTHING)
    for mode in ("default", "acceptEdits"):
        for where, pm, kw in places:
            engine = PermissionEngine(mode=mode, cwd=tmp, print_mode=pm)
            for what, ti in names:
                before = engine.decide("TaskStop", dict(ti), tool=TaskStopTool())
                d = G._engine(_with_work(tmp, **kw), engine, "TaskStop", dict(ti), TaskStopTool())
                ctx.check(f"{mode}, {where}, {what}: the mode's ask ({before.action}) -> allowed with the plain reason, "
                          f"got {d.action} {d.reason!r}",
                          before.mode_ask and before.action != "allow" and d.action == "allow"
                          and d.reason == STOPS_A_SHELL and d.source == "mode" and not d.mode_ask
                          and d.matched_rule is None and d.permission_denial is None)


@test
def test_a_taskstop_that_names_a_helper_or_can_be_answered_is_decided_as_before(ctx: Ctx):
    """Guards (each passes on 9e494e48 and on 7f5ec81e too): in `default` and `acceptEdits`, in print mode and not,
    `_engine` gives the engine's own decision, unchanged, for a TaskStop naming a background helper's task id or a
    foreground helper's task id; and, not in print mode, for one that names nothing and for one that names a shell
    of the session, in an interactive session (the card), a sub-agent with live asks, a session with a
    PermissionRequest hook (the hook is still asked), a session with a prompt tool. A deny rule TaskStop, an ask rule
    TaskStop, plan mode and dontAsk decide it as before, whatever it names."""
    import tempfile
    from halo_harness.agent import policy_gate as G
    from halo_harness.permissions import PermissionEngine, parse_rule
    from halo_harness.tools.task_stop import TaskStopTool
    tmp = Path(tempfile.mkdtemp(prefix="halo-taskstop-guard-"))

    def same(a, b) -> bool:
        return (a.action, a.reason, a.source, a.mode_ask, getattr(a.matched_rule, "raw", None)) == \
               (b.action, b.reason, b.source, b.mode_ask, getattr(b.matched_rule, "raw", None))

    helpers = (("a background helper's task id", {"task_id": HELPER}), ("a foreground helper's task id", {"task_id": FOREGROUND}))
    anything = ({}, {"task_id": "done"}, {"task_id": JOB}, {"shell_id": JOB}, {"task_id": ENDED})
    answerable = (("an interactive session (its card)", {"interactive": True}),
                  ("a sub-agent with live asks", {"_subagent_live_asks": True}),
                  ("a PermissionRequest hook (it is still asked)", {"hook_runner": _asks_hook(tmp)}),
                  ("a prompt tool", {"permission_prompt_tool": "mcp__x__ask", "permission_prompts": "host"}),
                  ("a prompt tool, prompts not set", {"permission_prompt_tool": "mcp__x__ask"}))
    for mode in ("default", "acceptEdits"):
        for pm in (True, False):
            engine = PermissionEngine(mode=mode, cwd=tmp, print_mode=pm)
            where = f"{mode}, {'print mode' if pm else 'not print mode'}"
            for what, ti in helpers:
                want = engine.decide("TaskStop", dict(ti), tool=TaskStopTool())
                got = G._engine(_with_work(tmp), engine, "TaskStop", dict(ti), TaskStopTool())
                ctx.check(f"{where}, {what}: decided as before ({want.action}), got {got.action} {got.reason!r}",
                          same(got, want) and got.action != "allow")
            if not pm:
                for what, kw in answerable:
                    for ti in anything:
                        want = engine.decide("TaskStop", dict(ti), tool=TaskStopTool())
                        got = G._engine(_with_work(tmp, **kw), engine, "TaskStop", dict(ti), TaskStopTool())
                        ctx.check(f"{where}, {what}, TaskStop {ti}: the mode's ask stands, got {got.action} {got.reason!r}",
                                  same(got, want) and got.action == "ask" and got.mode_ask)
            for what, kind in (("a deny rule TaskStop", "deny_rules"), ("an ask rule TaskStop", "ask_rules")):
                ruled = PermissionEngine(mode=mode, cwd=tmp, print_mode=pm,
                                         **{kind: [parse_rule("TaskStop", source="userSettings", base_dir=tmp)]})
                for ti in anything:
                    want = ruled.decide("TaskStop", dict(ti), tool=TaskStopTool())
                    got = G._engine(_with_work(tmp), ruled, "TaskStop", dict(ti), TaskStopTool())
                    ctx.check(f"{where}, {what}, TaskStop {ti}: decided as before ({want.action}), got {got.action}",
                              same(got, want) and got.matched_rule is not None and got.action != "allow")
    for mode in ("plan", "dontAsk"):
        for pm in (True, False):
            engine = PermissionEngine(mode=mode, cwd=tmp, print_mode=pm)
            for ti in anything:
                want = engine.decide("TaskStop", dict(ti), tool=TaskStopTool())
                got = G._engine(_with_work(tmp), engine, "TaskStop", dict(ti), TaskStopTool())
                ctx.check(f"{mode}, {'print mode' if pm else 'not print mode'}, TaskStop {ti}: its own deny stands, got "
                          f"{got.action} {got.reason[:60]!r}", same(got, want) and got.action == "deny" and not got.mode_ask)


@test
def test_in_a_session_with_no_one_to_ask_the_taskstop_gets_the_tools_error_and_a_hook_is_still_asked(ctx: Ctx):
    """The loop on the mock upstream: a session that is not print mode and not interactive (as a step agent in Studio),
    at `default`, the model calls TaskStop {}: (a) no hook -- it runs and the model gets the tool's own error, no
    denial is recorded (red on 9e494e48: "Permission requires interactive approval, unavailable in this session");
    (b) with the person's PermissionRequest hook on TaskStop that answers no -- the hook is asked (it fired) and its
    no refuses the call, as before (a guard)."""
    with fenced_home(install=False) as h:
        for label, hooked in (("no hook", False), ("a PermissionRequest hook", True)):
            fired = h.home / f"pr-hook-fired-{int(hooked)}.txt"
            runner = _asks_hook(h.home, fired) if hooked else None
            with Upstream(f"pg-taskstop-{int(hooked)}", [tool_step("TaskStop", {}), text_step("ok")]) as up:
                s = session_in(h, up, hook_runner=runner)
                list(s.turn("stop it"))
                reqs = up.requests
            back = request_text(reqs[1]) if len(reqs) > 1 else ""
            if hooked:
                ctx.check(f"{label}: the hook was asked and its no refused the call, got {back[-300:]!r}",
                          fired.is_file() and "Permission denied: the person hook answers no" in back
                          and "Either task_id or shell_id is required" not in back)
            else:
                ctx.check(f"{label}: the TaskStop ran and the model got the tool's own error, no denial; got "
                          f"{back[-300:]!r} {s.permission_denials}",
                          "Either task_id or shell_id is required" in back and "interactive approval" not in back
                          and not s.permission_denials)


@test
def test_in_a_session_with_no_one_to_ask_a_taskstop_stops_a_shell_of_the_session_and_a_hook_is_still_asked(ctx: Ctx):
    """3.6.0.44, the loop on the mock upstream: a session that is not print mode and not interactive (as a step agent
    in Studio), at `default`, whose registry holds a real background shell (`sleep 30`); the model calls TaskStop with
    that shell's id: (a) no hook -- it runs, the tool answers "Stopped background job ...", the shell's record reads
    killed, its process ends and no denial is recorded (red on 7f5ec81e: "Permission requires interactive approval,
    unavailable in this session", the shell still running); (b) with the person's PermissionRequest hook on TaskStop
    that answers no -- the hook is asked (it fired) and its no refuses the call, the shell still running (a guard)."""
    import os as _os
    import time
    from halo_harness.config.paths import git_bash
    from tests.helpers.mock_openai import SCENARIOS
    from tests.helpers.turn_session import Calls

    def ended(proc, within: float = 20.0) -> bool:
        deadline = time.monotonic() + within
        while proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        return proc.poll() is not None

    with fenced_home(install=False) as h:
        for label, hooked in (("no hook", False), ("a PermissionRequest hook", True)):
            fired = h.home / f"pr-shell-hook-fired-{int(hooked)}.txt"
            runner = _asks_hook(h.home, fired) if hooked else None
            with Upstream(f"pg-taskstop-shell-{int(hooked)}", [text_step("ok")]) as up:
                s = session_in(h, up, hook_runner=runner)
                record, err = s.job_registry.start_background("sleep 30", description="a shell of the session", cwd=h.repo,
                                                              env=dict(_os.environ), shell_path=str(git_bash()))
                ctx.check(f"{label}: the shell started ({err})", record is not None and record.status == "running")
                if record is None:
                    continue
                try:
                    SCENARIOS[up.scenario] = Calls([tool_step("TaskStop", {"task_id": record.job_id}), text_step("ok")])
                    list(s.turn("stop it"))
                    reqs = up.requests
                    back = request_text(reqs[1]) if len(reqs) > 1 else ""
                    if hooked:
                        ctx.check(f"{label}: the hook was asked and its no refused the call, the shell still running; got "
                                  f"{back[-300:]!r} {record.status}",
                                  fired.is_file() and "Permission denied: the person hook answers no" in back
                                  and "Stopped background job" not in back and record.status == "running"
                                  and record.proc.poll() is None)
                    else:
                        ctx.check(f"{label}: the TaskStop ran and the tool stopped the shell, no denial; got "
                                  f"{back[-300:]!r} {record.status} {s.permission_denials}",
                                  f"Stopped background job {record.job_id}." in back and "interactive approval" not in back
                                  and record.status == "killed" and not s.permission_denials)
                        ctx.check(f"{label}: the shell's process ended", ended(record.proc))
                finally:
                    s.job_registry.kill_all()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
