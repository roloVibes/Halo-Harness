"""tests.test_run_consent_modes -- Halo 3.6.0.32 R (the repair after the coordinator's own real run): per-run command
consent in a session whose OWN mode asks before commands (`default`, `acceptEdits`: a home with no permission setting
is `default`, so this is the first run of everyone who has not chosen a mode).

The owner approved consent as the person's own answer, given before the run, to the ask a command of the named agents
raises in that run. So in such a session a consented agent's command RUNS (crew/run_consent.lift: a live grant for this
agent, a command tool, an ask made by a permission mode, no rule matched), and everything else stays exactly as it is,
each case below in `default` AND in `acceptEdits`: without consent the command is refused; an explicit ask rule still
refuses it; a deny rule still denies; `--restricted` still refuses; plan mode still does not run it; an edit by an agent
that asks before changes is still refused; another agent of the same run gets nothing; a helper of a consented agent
gets nothing; a second run without the option is refused again. The child's permission mode is never widened (the mode
the child reports is asserted). Every command a test lets an agent run is `echo ... > <file>` in the rig's scratch
project.
Run: python -m tests.test_run_consent_modes
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.test_crew_flow_run import PLAN_X, TWO, _said, _turns, put, run_cli  # noqa: E402

test, TESTS = new_registry()
MODES = ("default", "acceptEdits")
LINE = "Consent for this run: coder may run commands without asking."


def mode_home(rig, mode: str, **extra) -> None:
    cfg = json.loads((rig.state / "config.json").read_text(encoding="utf-8"))
    cfg.update(permission_mode=mode, **extra)
    (rig.state / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def rules(rig, **perms) -> None:
    (rig.proj / ".claude").mkdir(exist_ok=True)
    (rig.proj / ".claude" / "settings.json").write_text(json.dumps({"permissions": perms}), encoding="utf-8")


class Spy:
    """Wraps crew/run_consent.lift (agent/loop.py imports it at the call): (agent, the mode the child reports, tool, the
    engine's decision, what consent made of it) for every call of a child that holds a grant."""

    def __enter__(self):
        from halo_harness.crew import run_consent
        self.mod, self.real, self.calls = run_consent, run_consent.lift, []

        def spy(session, name, tool_input, tool, decision):
            got = self.real(session, name, tool_input, tool, decision)
            grant = getattr(session, "_run_consent", None)
            self.calls.append((grant.agent if grant else None, getattr(session.permission_engine, "mode", None), name,
                               decision.action, got.action))
            return got
        run_consent.lift = spy
        return self

    def __exit__(self, *exc):
        self.mod.lift = self.real


def refusals(seen) -> list:
    return [s[3][:200] for s in seen if s[2] == "tool" and ("interactive" in s[3] or "denied" in s[3].lower())]


@test
def test_in_a_session_that_asks_consent_lets_the_named_agent_run_its_command(ctx: Ctx):
    """The coordinator's real run: a session at `default` (and at `acceptEdits`), `--allow-commands coder`: the line said
    the coder may run commands without asking, and every command was refused ("nobody could be asked"). After: the
    coder's command runs and is counted under consent; the tester of the same run gets nothing (refused, blocking);
    the line is true (in `default` the coder's CHANGES are still refused: "(before changes)"); the coder's child reports
    the session's mode, never a wider one. Wrong builds caught: consent deciding again at the session's mode (red on
    c2c24a75), a wider mode given to the child, consent for every agent of the run."""
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        with CrewRig() as rig, Spy() as spy:
            mode_home(rig, mode)
            rc, out, err, seen = run_cli(rig, TWO, "--allow-commands", "coder")
            first = out.splitlines()[0] if out else ""
            want = LINE + (" Asks of coder (before changes) and tester will be refused: nobody can answer them during a run."
                           if mode == "default" else " Asks of tester will be refused: nobody can answer them during a run.")
            ctx.check(f"{mode}: the line before step 1, got {first!r}", first == want)
            ctx.check(f"{mode}: the coder's command ran, the tester's did not: {[p.name for p in rig.proj.iterdir()]} {refusals(seen)}",
                      (rig.proj / "coder.txt").is_file() and not (rig.proj / "tester.txt").exists())
            ctx.check(f"{mode}: exit 3, step 1 counts 1 under consent, step 2 blocking; got {rc}\n{out[:1400]}\n{err[-300:]}",
                      rc == 3 and "step 1 Build: ran to its end · coder · task: no check · commands that ran: 1 (1 under consent) ·" in out
                      and "  refused (blocking): round 1, tester, Bash: nobody could be asked" in out)
            ctx.check(f"{mode}: only the coder's child held a grant, at the session's own mode, and its Bash was lifted: {spy.calls}",
                      spy.calls and all(c[0] == "coder" and c[1] == mode for c in spy.calls)
                      and any(c[2] == "Bash" and c[4] == "allow" for c in spy.calls))
            told = refusals(seen)
            ctx.check(f"{mode}: the tester's child reports the session's mode in its refusal, never a wider one: {told}",
                      told and all(f"mode {mode!r}" in t or "interactive" in t for t in told))


@test
def test_without_consent_and_under_a_rule_the_command_is_still_refused(ctx: Ctx):
    """In `default` and in `acceptEdits`: no option -> both commands refused (off by default); with `--allow-commands
    coder`, an explicit ask rule of the person's for that command still refuses it (an ask rule is not a mode's ask);
    a deny rule still denies it. Nothing is made in any of these. Wrong builds caught: consent on by default, consent
    lifting any ask (a rule's), consent over a deny."""
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        for name, argv, perms in (("no consent", (), None),
                                  ("an explicit ask rule", ("--allow-commands", "coder"), {"ask": ["Bash(echo:*)"]}),
                                  ("a deny rule", ("--allow-commands", "coder"), {"deny": ["Bash(echo:*)"]})):
            with CrewRig() as rig:
                mode_home(rig, mode)
                if perms:
                    rules(rig, **perms)
                rc, out, err, seen = run_cli(rig, PLAN_X, *argv)
                ctx.check(f"{mode}, {name}: the coder's command refused, nothing made, blocking, exit 3; got {rc} "
                          f"{[p.name for p in rig.proj.iterdir()]}\n{out[:900]}\n{err[-300:]}",
                          rc == 3 and not (rig.proj / "coder.txt").exists()
                          and "refused: 1 (1 blocking, 0 recovered)" in out and "(1 under consent)" not in out)


@test
def test_allow_commands_with_no_names_is_an_error_before_anything_runs(ctx: Ctx):
    """R-N1: `--allow-commands ""` and `--allow-commands " , "` were taken as no consent and the run went on (requests
    sent, "Consent for this run: none."). Now each is one plain line and exit 1 before any request, as an unknown name
    is. Wrong build caught: an empty option silently read as none."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        for given in ("", " , "):
            rc, out, err, seen = run_cli(rig, TWO, "--allow-commands", given)
            ctx.check(f"{given!r}: exit 1, one line, no request; got {rc} {err[-300:]!r} {out[:200]!r} {len(seen)} request(s)",
                      rc == 1 and err.strip() == "halo workflows run: --allow-commands: it names no agent (name them, "
                                                  "comma-separated: --allow-commands coder,tester)" and seen == [] and not out)


def _maker_turns(seen: list):
    """maker (careful: ask-changes) calls Write for maker-edit.txt, then Bash for maker-cmd.txt, then replies."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step, tool_step

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        tools = [m for m in msgs if m.get("role") == "tool"]
        seen.append(("", users[-1] if users else "", msgs[-1].get("role") if msgs else "", _said(msgs[-1]) if msgs else ""))
        plan = [("Write", {"file_path": "maker-edit.txt", "content": "x"}),
                ("Bash", {"command": "echo made > maker-cmd.txt", "description": "make"})]
        if len(tools) < len(plan):
            n, a = plan[len(tools)]
            _finish(h, tool_step((n, a, f"call_m{len(seen)}")))
        else:
            _finish(h, text_step("done: I made the change.\nHanded on: what it changed."))
    return respond


@test
def test_an_agent_that_asks_before_changes_still_has_its_edit_refused(ctx: Ctx):
    """In `default` and in `acceptEdits`: a `maker` (careful: ask-changes, uses read, edit, bash) with consent: its
    command runs, its Write is still refused (consent is for commands only); the line names it "(before changes)".
    Wrong build caught: consent lifting every mode ask (a change too)."""
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    maker = {"format": "agent/1", "name": "maker", "does": "Makes things.", "model": "auto", "uses": ["read", "edit", "bash"],
             "careful": "ask-changes"}
    wf = {"format": "workflow/1", "name": "make-one", "for": "Make it.",
          "steps": [{"name": "Make", "agents": ["maker"], "gets": "the task", "hands": "what it changed"}]}
    for mode in MODES:
        with CrewRig() as rig:
            mode_home(rig, mode)
            put(rig, "agent", maker)
            put(rig, "workflow", wf)
            seen: list = []
            SCENARIOS["crew-try"] = _maker_turns(seen)
            rc, out, err = _cli(cmd_workflows, ["run", "make-one", "Make it.", "--allow-commands", "maker"], rig.proj)
            ctx.check(f"{mode}: the line names maker's changes as refused, got {out.splitlines()[:1]}",
                      out.startswith("Consent for this run: maker may run commands without asking. Asks of maker (before changes) "
                                     "will be refused: nobody can answer them during a run.\n"))
            ctx.check(f"{mode}: its command ran, its edit did not; got {rc} {[p.name for p in rig.proj.iterdir()]}\n{out[:900]}\n{err[-300:]}",
                      (rig.proj / "maker-cmd.txt").is_file() and not (rig.proj / "maker-edit.txt").exists()
                      and "commands that ran: 1 (1 under consent)" in out and "maker, Write: nobody could be asked" in out)


def _session_run(rig, mode: str, flags: dict, runs):
    """Run `runs` ([(consent names or None, tool id)]) one after another in ONE session built at `mode`."""
    from halo_harness import headless
    from halo_harness.crew import store
    from halo_harness.crew.run_consent import Consent
    from halo_harness.crew.runner_session import run_workflow
    wf = store.clean(store.load("workflow", "plan-x", cwd=rig.proj))
    old = Path.cwd()
    os.chdir(rig.proj)
    session = headless.build_session(cwd=rig.proj, print_mode=True, cli_flags=flags).session
    out = []
    try:
        for names, tid, kw in runs:
            consent = Consent(names) if names else None
            res, _text = run_workflow(session.agent_runtime, wf, "Build the plan.", cwd=rig.proj, tool_id=tid, consent=consent, **kw)
            out.append((res, consent, (rig.proj / "coder.txt").is_file()))
            (rig.proj / "coder.txt").unlink(missing_ok=True)
    finally:
        session.close_runtimes()
        os.chdir(old)
    return out


@test
def test_a_helper_and_a_later_run_get_nothing_in_a_session_that_asks(ctx: Ctx):
    """In ONE session at `default` (and at `acceptEdits`): run 1 with consent for the coder: its command runs, a helper
    session built from the consented child holds no grant, the consent ends with the run; run 2 without the option:
    the coder's command is refused again. Wrong builds caught: consent kept on the session, a helper inheriting it."""
    from halo_harness.agent import subagent
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    for mode in MODES:
        with CrewRig() as rig:
            mode_home(rig, mode, agents={"max_depth": 2})
            put(rig, "workflow", PLAN_X)
            seen: list = []
            SCENARIOS["crew-try"] = _turns(seen)
            helpers: list = []

            def spawn(**kw):
                inner = kw.pop("on_child", None)

                def on_child(child):
                    if inner is not None:
                        inner(child)
                    rt = child.agent_runtime
                    g = subagent._build_child_session(runtime=rt, spec=rt.agents["general-purpose"], agent_id="helper-probe",
                                                      model_override=None, parent_tool_use_id="probe")[0]
                    helpers.append((getattr(child, "_run_consent", None) is not None, getattr(g, "_run_consent", None)))
                    g.close_runtimes()
                return subagent.run_agent_call(on_child=on_child, **kw)
            (r1, c1, made1), (r2, _c2, made2) = _session_run(rig, mode, {}, [(["coder"], "t1", {"spawn": spawn}), (None, "t2", {})])
            ctx.check(f"{mode}: run 1 ran the coder's command under consent: {made1} {r1.steps[0].get('consented')}",
                      made1 and r1.steps[0].get("consented") == 1 and r1.consent == ["coder"])
            ctx.check(f"{mode}: a helper built from the consented child holds no grant: {helpers}",
                      helpers and all(h == (True, None) for h in helpers))
            ctx.check(f"{mode}: the consent ended with run 1; run 2 is refused again: {c1.live()} {made2} {r2.refused}",
                      not c1.live() and not made2 and r2.consent == []
                      and [(d["agent"], d["tool"], d["kind"]) for d in r2.refused][:1] == [("coder", "Bash", "blocking")])


@test
def test_restricted_and_plan_mode_still_refuse_a_consented_command(ctx: Ctx):
    """`--restricted` (in `default` and in `acceptEdits`) leaves the coder no command tool: nothing runs, nothing is
    allowed. Plan mode: what it decides for a command that writes is a DENY of the mode's plan ban (`permissions.py`
    `_decide_bash`, source mode, not a mode's ask), so consent does not change it -- shown at the decision, then on a
    session at plan: nothing is made, nothing counted under consent. Wrong builds caught: consent adding a tool back,
    consent lifting a plan-mode deny."""
    from types import SimpleNamespace
    from halo_harness.crew.run_consent import Consent, lift
    from halo_harness.permissions import PermissionEngine
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    for mode in MODES:
        with CrewRig() as rig:
            mode_home(rig, mode)
            put(rig, "workflow", PLAN_X)
            seen: list = []
            SCENARIOS["crew-try"] = _turns(seen)
            [(res, _c, made)] = _session_run(rig, mode, {"restricted": True}, [(["coder"], "r1", {})])
            back = [s[3][:160] for s in seen if s[2] == "tool"]
            ctx.check(f"{mode}, --restricted: nothing ran, none allowed: {made} {res.steps[0].get('consented')} {back}",
                      not made and res.steps[0].get("consented") == 0 and back and "Bash" in back[0])
    parent = PermissionEngine(deny_rules=[], ask_rules=[], allow_rules=[], mode="plan", cwd=Path.cwd(), print_mode=True)
    child = PermissionEngine(deny_rules=[], ask_rules=[], allow_rules=[], mode="plan", cwd=Path.cwd(), print_mode=True,
                             parent=parent)
    d = child.decide("Bash", {"command": "echo made > coder.txt"})
    got = lift(SimpleNamespace(_run_consent=Consent(["coder"]).grant("coder"), permission_engine=child), "Bash",
               {"command": "echo made > coder.txt"}, None, d)
    ctx.check(f"plan mode decides a deny of its own (not a mode's ask), and consent keeps it: {d.action} {d.mode_ask} "
              f"{d.reason[:80]!r} -> {got.action}", d.action == "deny" and not d.mode_ask and got is d)
    with CrewRig() as rig:
        mode_home(rig, "plan")
        put(rig, "workflow", PLAN_X)
        seen = []
        SCENARIOS["crew-try"] = _turns(seen)
        [(res, _c, made)] = _session_run(rig, "plan", {}, [(["coder"], "p1", {})])
        back = [s[3][:200] for s in seen if s[2] == "tool"]
        ctx.check(f"a session at plan: nothing made, none under consent, its refusal says plan mode: {made} "
                  f"{res.steps[0].get('consented')} {back}",
                  not made and res.steps[0].get("consented") == 0 and back and "plan mode" in back[0])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
