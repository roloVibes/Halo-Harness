"""tests.test_crew_flow_run -- Halo 3.6.0.6 P (batch 2, entry 1): Studio RUNS a crew workflow for real, by name.

`POST crew/run {name, task}` (studio/crew_flow_api.py `post_run`) is owner-only; it starts a session the way POST
sessions/new does (studio/sessions_new_api.py `start`: Studio's child, it ends with Studio) with `--run-workflow <name>
--workflow-task <task>`, and that session runs the workflow on its own command pump (`run_workflow`, crew/flow_run.py)
through the Workflow tool's code (crew/flow_door.run): no model is asked to call a tool, main gets no turn. Over a
real Studio and a real headless child on the fake upstream (tests/helpers/headless_rig.py), with the pack that ships
with Halo (doc-review) installed and enabled in the scratch home:

1. without the proof: 403 NEEDS_OWNER; an unknown name and an empty task: a plain refusal, and no session starts;
2. the pack's workflow: 202 naming the session, the workflow and the folder; the session's record holds the receipt
   "crew workflow doc-review--review-docs · ran on the step runner · ran to its end · task: no check · verified:
   none · a success", each step ran as a child, main had no turn;
3. Studio ending ends that session (end_started), nothing survives.
Run: python -m tests.test_crew_flow_run
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
FLOW = "doc-review--review-docs"
RECEIPT = f"crew workflow {FLOW} · ran on the step runner · ran to its end · task: no check · verified: none · a success"


def with_pack(rig, name: str = "doc-review") -> None:
    from halo_harness.packs import registry
    from halo_harness.packs.discover import find
    from halo_harness.packs.grants import enable
    from halo_harness.packs.install import install
    from tests.helpers.packs_home import fixture
    src = rig.home / "sources" / name
    shutil.copytree(fixture(name), src, ignore=shutil.ignore_patterns("__pycache__"))
    ok, lines = install(str(src), project=False, cwd=rig.proj)
    assert ok, lines
    ok, lines = enable(find(name, cwd=rig.proj), grant=["bash"])
    assert ok, lines
    registry.invalidate()


def call(server, path: str, body, owner: bool):
    from halo_harness.studio.owner_proof import HEADER, header_for
    from tests.helpers.kept_http import request
    heads = {"Authorization": "Bearer " + server.token, "Content-Type": "application/json"}
    if owner:
        heads[HEADER] = header_for(server)
    status, data, _h = request(server.server_address[1], "POST", "/api/" + path, json.dumps(body).encode("utf-8"),
                               heads, timeout=30, who=server.token)
    return status, json.loads(data.decode("utf-8") or "{}")


def _rows(rig) -> list:
    try:
        return json.loads((rig.state / "studio-sessions.json").read_text("utf-8")).get("sessions") or []
    except (OSError, ValueError):
        return []


@test
def test_studio_runs_a_packs_workflow_by_name_in_a_session_that_ends_with_studio(ctx: Ctx):
    from halo_harness.bg_run import pid_alive
    from halo_harness.studio import sessions_new_api as N
    from halo_harness.studio.owner_proof import NEEDS_OWNER
    from tests.helpers.headless_rig import MODEL, HeadlessRig
    from tests.helpers.session_rig import wait_for
    with HeadlessRig() as rig:
        with_pack(rig)
        rig.spawn_env()
        server = rig.studio()
        status, got = call(server, "crew/run", {"name": FLOW, "task": "Review README.md"}, owner=False)
        ctx.check(f"without the proof: 403 NEEDS_OWNER, got {status} {got}", status == 403 and got.get("error") == NEEDS_OWNER)
        status, got = call(server, "crew/run", {"name": "no-such-flow", "task": "Review README.md"}, owner=True)
        ctx.check(f"an unknown name: a plain refusal, got {status} {got}", status == 404 and "no-such-flow" in str(got.get("error")))
        status, got = call(server, "crew/run", {"name": FLOW, "task": "  "}, owner=True)
        ctx.check(f"an empty task: a plain refusal, got {status} {got}", status == 422 and got.get("error"))
        ctx.check(f"no session started for a refusal, got {_rows(rig)}", _rows(rig) == [])
        status, got = call(server, "crew/run", {"name": FLOW, "task": "Review README.md", "model": MODEL}, owner=True)
        sid, pid = str(got.get("session_id") or ""), got.get("pid")
        if pid:
            rig.pids.append(pid)
        ctx.check(f"202 naming the session, the workflow and the folder, got {status} {got}",
                  status == 202 and len(sid) == 32 and got.get("workflow") == FLOW
                  and Path(str(got.get("cwd"))).resolve() == rig.proj.resolve())
        if status != 202:
            return
        entry = rig.entry(sid, 90)
        ctx.check("the session registered", entry is not None)
        text = wait_for(lambda: (lambda t: t if RECEIPT in t else None)(rig.log_text(sid)), 120, 0.3) or rig.log_text(sid)
        log = Path(str(got.get("log") or "")).read_text("utf-8", "replace")[-1500:] if got.get("log") else ""
        ctx.check(f"the session's record holds the receipt {RECEIPT!r}\n{text[-1500:]}\n{log}", RECEIPT in text)
        rows = [json.loads(line) for line in text.splitlines() if line.strip().startswith("{")]
        ctx.check("main had no turn: no prompt was sent to a model to ask it to run the workflow",
                  not any(r.get("type") in ("user", "user_message") for r in rows))
        ctx.check("each step ran as a child, by its agent's name",
                  "doc-review--reviewer" in text and "doc-review--writer" in text)
        code, tree = rig.api(server, "GET", f"sessions/{sid}/agents")
        keys = [str(((r.get("spawn") or {}).get("group") or {}).get("key") or "") for r in (tree.get("agents") or [])]
        ctx.check(f"each step's helper is in the run's group, as the Workflow tool's (Live draws it), got {code} {keys}",
                  code == 200 and sum(k.startswith(f"workflow:{FLOW}#") for k in keys) >= 2)
        ended = N.end_started(wait_s=30.0)
        ctx.check(f"Studio ending ends the session it started, got {[r.get('session_id') for r in ended]}",
                  any(r.get("session_id") == sid for r in ended))
        ctx.check("the child ended", wait_for(lambda: not pid_alive(pid) and "ended", 30) == "ended")
    ctx.check(f"no child survives, got {rig.survivors()}", rig.survivors() == [])


@test
def test_a_task_that_starts_with_a_dash_reaches_the_session_whole(ctx: Ctx):
    """Batch 2 repair (the checker's third finding): the task rode as its own argv item after --workflow-task, so a task
    such as "-v" was read as an option and the child exited with an argparse error after Studio said "Started". The argv
    Studio gives the session (crew_flow_api.run_argv) parses back to the very name and task, whatever the task starts with."""
    from halo_harness import cli
    from halo_harness.studio.crew_flow_api import run_argv
    parser = cli._build_parser()  # noqa: SLF001
    for task in ("-v", "--fix the docs", "- bullet list", "-1", "Review docs/a.md"):
        try:
            ns, _rest = parser.parse_known_args(["--headless", *run_argv(FLOW, task)])
            got = (ns.run_workflow, ns.workflow_task)
        except SystemExit as e:
            got = ("exit", e.code)
        ctx.check(f"{task!r} reaches the session whole, got {got}", got == (FLOW, task))


# --- 3.6.0.32 W ruling 2: the three workflows that ship with Halo since 3.6.0.32, each run through `halo workflows run`
# (workflows_cli._run_here: a session on the fake provider, crew/runner_session.run_workflow, crew/runner.run, each agent
# a child through agent/subagent.py) -- the path a person's run takes; the Workflows tab's Run it reaches the same
# run_workflow. The stand-in answers every model request: a check (crew/runner_text.check_prompt) "no" until the round
# the case says, every step its first line back. The worst case in agent calls (a step's or a check's whole turn: on the
# stand-in, which answers at once with no tool call, one request each) is COUNTED from the never-yes run.

SHAPES = {"test-first": 9, "bug-fix": 9, "idea-check": 2}  # the most steps and checks of each (agent calls, counted below)


def _said(msg) -> str:
    c = (msg or {}).get("content")
    if isinstance(c, list):
        return "\n".join(str(p.get("text") or "") for p in c if isinstance(p, dict))
    return str(c or "")


def _responder(seen: list, yes_at: int, tester: str = ""):
    """Every request recorded as (system text, its last user text, model); a check says yes from check `yes_at` on (0: never);
    `tester` (package T): the tester's own check answers that instead."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step
    n = [0]

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        system = "\n".join(_said(m) for m in msgs if m.get("role") == "system")
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        ask = users[-1] if users else ""
        seen.append((system, ask, (body or {}).get("model")))
        if 'A check after the step "' in ask and tester and _who(system) == "tester":
            reply = tester
        elif 'A check after the step "' in ask:
            n[0] += 1
            reply = "yes: it holds now" if yes_at and n[0] >= yes_at else "no: not yet"
        else:
            head = next((ln for ln in ask.splitlines() if ln.startswith("You are ")), "a step")
            reply = f"done: {head[:80]}\nHanded on: what this step was asked for."
        _finish(h, text_step(reply))
    return respond


def _who(system: str) -> str:
    """Which shipped agent a request is for: its own instructions are its system text."""
    from halo_harness.crew import store
    for n in ("coder", "tester", "researcher", "reviewer"):
        if str(store.load("agent", n, scope="starter")["instructions"])[:60] in system:
            return n
    return "?"


def _shape_run(rig, name: str, yes_at: int, tester: str = "") -> "tuple[int, str, list]":
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    seen: list = []
    SCENARIOS["crew-try"] = _responder(seen, yes_at, tester)
    rc, out, _err = _cli(cmd_workflows, ["run", name, "Make the basket total apply the discount before tax."], rig.proj)
    return rc, out, seen


def _asked(seen: list) -> list:
    """(agent, what it was asked: 'step <i> "<name>"' or 'check'), one per model request, in order."""
    import re
    out = []
    for system, ask, _model in seen:
        m = re.search(r'working on step (\d+) "([^"]+)"', ask)
        out.append((_who(system), "check" if 'A check after the step "' in ask else (f'step {m.group(1)} "{m.group(2)}"' if m else "?")))
    return out


def _steps_of(name: str) -> list:
    from halo_harness.crew import store
    return store.load("workflow", name, scope="starter")["steps"]


@test
def test_test_first_and_bug_fix_run_in_order_their_check_answered_by_the_tester(ctx: Ctx):
    """Test first and Bug fix (ruling 2): the steps in order, each agent asked what its step says. P8 (3.6.0.37): the
    coder's step repeats with its check asked of the tester (`repeat.by: tester`), who says no then yes: the coder's
    round 2 holds the tester's words, the loop ends at that round and the receipt names the tester; a check that never
    says yes stops after 3 rounds with its plain line, and the tester's step (when: always) still runs (C8-2: it stays);
    the worst case counted. Package T: the tester's last step has its own check, asked once of the tester."""
    from tests.helpers.crew_rig import CrewRig
    for name, (one, two, three) in (("test-first", ("coder", "coder", "tester")), ("bug-fix", ("tester", "coder", "tester"))):
        steps = _steps_of(name)
        s = [f'step {i} "{st["name"]}"' for i, st in enumerate(steps, 1)]
        ctx.check(f"{name}: the coder's step is checked by the tester, at most 3 times, got {steps[1].get('repeat')}",
                  (steps[1].get("repeat") or {}).get("by") == "tester" and steps[1]["repeat"]["max"] == 3)
        with CrewRig() as rig:
            rc, out, seen = _shape_run(rig, name, yes_at=2)
            got = _asked(seen)
            want = [(one, s[0]), (two, s[1]), (three, "check"), (two, s[1]), (three, "check"), (three, s[2]), (three, "check")]
            ctx.check(f"{name}: the steps in order, the check asked of the tester (no, then yes), got {got}\n{out[-800:]}", got == want)
            for (_sys, ask, _m), (_who_, what) in zip(seen, got):
                if what.startswith("step "):
                    st = steps[int(what.split()[1]) - 1]
                    ctx.check(f"{name}: {what} is asked what it says (gets, hands), got {ask[:400]!r}",
                              f"Hand on {st['hands']}: end your reply with it, plainly." in ask and (st["gets"] in ask))
            ctx.check(f"{name}: round 2 is told the check said no, and what the tester said, got {seen[3][1][-700:] if len(seen) > 3 else seen!r}",
                      len(seen) > 3 and f'Round 2: after the last round the check "{steps[1]["repeat"]["until"]}" said no.' in seen[3][1]
                      and "What tester said when it answered the check:\nno: not yet" in seen[3][1])
            ctx.check(f"{name}: a success (exit 0), the loop ended at round 2 and the receipt names who answered, got {rc} {out[:900]!r}",
                      rc == 0 and f"2 round(s), {three} said yes to the check after round 2" in out
                      and f"step 3 {steps[2]['name']}: ran to its end · {three}" in out)
        with CrewRig() as rig:
            rc, out, seen = _shape_run(rig, name, yes_at=0)
            got = _asked(seen)
            ctx.check(f"{name}: a check that never says yes stops after 3 rounds with its line, the tester after it; "
                      f"the run ran to its end, its task not met: exit 2 (package R), got {rc} {got}\n{out[:900]}",
                      rc == 2 and [w for _a, w in got].count("check") == 4 and got[-2:] == [(three, s[2]), (three, "check")]
                      and f'3 round(s), at most 3 times: {three} never said yes to the check ("{steps[1]["repeat"]["until"]}")' in out
                      and f"step 3 {steps[2]['name']}: ran to its end · {three}" in out
                      and "ran to its end · task: not met · verified: self-reported · not a success" in out)
            ctx.check(f"{name}: its worst case is {SHAPES[name]} agent calls, counted from the run: {len(seen)}", len(seen) == SHAPES[name])


@test
def test_the_testers_answer_decides_the_run_and_its_no_goes_back_to_the_coder(ctx: Ctx):
    """Package T (a real run of bug-fix ended "a success" with no file changed: the coder said yes to its own check, the
    tester ran the reproduction, saw it fail, and the run ignored it). In test-first and bug-fix the tester's last step
    has a check asked once, of the tester. P8 (3.6.0.37): the coder's step is checked by the tester too, and its no goes
    back to the coder with its words, at most 3 times. The tester says no every time -> the coder goes 3 rounds, each
    after the first told what the tester said, the task is not met, not a success, `halo workflows run` exits 2; the
    tester says yes -> the coder's step ends at round 1 and the run is a success, exit 0."""
    from tests.helpers.crew_rig import CrewRig
    for name in ("bug-fix", "test-first"):
        steps = _steps_of(name)
        last, until = steps[2], (steps[2].get("repeat") or {}).get("until")
        for tester, rc_want, words, calls in (("no: the reproduction still fails", 2, "task: not met · verified: self-reported · not a success", 9),
                                              ("yes: it passes now", 0, "task: met · verified: self-reported · a success", 5)):
            with CrewRig() as rig:
                rc, out, seen = _shape_run(rig, name, yes_at=1, tester=tester)
                got = _asked(seen)
                said = "said no" if rc_want else "said yes"
                coder = [ask for (_s, ask, _m), (who, what) in zip(seen, got) if who == "coder" and what.startswith("step 2 ")]
                back = [f"What tester said when it answered the check:\n{tester}" in ask for ask in coder]
                ctx.check(f"{name}, the tester {tester.split(':')[0]}: exit {rc_want}, {words!r}; every check asked of the tester; "
                          f"the coder told the tester's words from round 2 on ({back}); got {rc} {got}\n{out[:1400]}",
                          rc == rc_want and words in out and len(seen) == calls and got[-2:] == [("tester", f'step 3 "{last["name"]}"'), ("tester", "check")]
                          and all(who == "tester" for who, what in got if what == "check")
                          and back == ([False, True, True] if rc_want else [False])
                          and f'step 3 {last["name"]}: ran to its end · tester · 1 round(s), tester {said} to the check ("{until}")' in out
                          and "at most 1 times" not in out)
        ctx.check(f"{name}: the tester's last step has a check asked once, when: always stays, got {last}",
                  last.get("agents") == ["tester"] and last.get("when") == "always" and (last.get("repeat") or {}).get("max") == 1
                  and bool(until))


@test
def test_idea_check_looks_then_gives_a_verdict_in_two_calls(ctx: Ctx):
    """Idea check (ruling 2): the researcher looks (the repo, then the web, with sources), the reviewer gets what it
    found and is asked for a verdict that starts with go, needs clarification or stop; no check, so 2 calls at most."""
    from tests.helpers.crew_rig import CrewRig
    steps = _steps_of("idea-check")
    with CrewRig() as rig:
        rc, out, seen = _shape_run(rig, "idea-check", yes_at=0)
        got = _asked(seen)
        ctx.check(f"researcher, then reviewer, got {got}\n{out[-600:]}",
                  got == [("researcher", f'step 1 "{steps[0]["name"]}"'), ("reviewer", f'step 2 "{steps[1]["name"]}"')])
        ctx.check(f"the reviewer gets what the researcher handed on, got {seen[-1][1][:600] if seen else seen!r}",
                  len(seen) == 2 and "What the step before handed on:\ndone: You are researcher" in seen[1][1]
                  and "starts with go, needs clarification or stop" in seen[1][1])
        ctx.check(f"done, its worst case is {SHAPES['idea-check']} agent calls, counted: {len(seen)}",
                  rc == 0 and len(seen) == SHAPES["idea-check"])


@test
def test_the_docs_table_counts_steps_and_checks_not_model_calls(ctx: Ctx):
    """W-C2: docs/STUDIO-workflows.md's table of what ships with Halo gives SHAPES as the most steps and checks (agent
    calls), never as model calls: a step's tool rounds, or a second ask after an empty reply, are more requests."""
    page = (Path(__file__).resolve().parent.parent / "docs" / "STUDIO-workflows.md").read_text(encoding="utf-8")
    sec = page.split("## What ships with Halo", 1)[-1].split("\n## ", 1)[0]
    ctx.check(f"the section claims no number of model calls: {sec[:400]!r}", "most model calls" not in sec.lower()
              and "| Workflow | Its steps | Most steps and checks |" in sec)
    rows = {ln.split("|")[1].strip().split()[0].strip("`"): ln.split("|")[3].strip() for ln in sec.splitlines()
            if ln.startswith("| `")}
    ctx.check(f"each new row's number is the counted one: {rows}", all(rows.get(n) == str(v) for n, v in SHAPES.items()))


# --- package R ruling 1: the agent the workflow names. A session's lineup (every session has one: the plain lineup of
# templates/crew/plain/session.yaml routes the word "plan" to its planner card) never routes a call the step runner
# makes for a saved agent, whatever the words of its request: demonstration 3's `plan-<name>` workflow ran its coder as
# the planner ("my role here is planner") in 17 of 19 rounds.

PLAN_X = {"format": "workflow/1", "name": "plan-x", "for": "Build the plan.",
          "steps": [{"name": "Build", "agents": ["coder"], "gets": "the task", "hands": "what it changed"}]}
PLANNER_CARD = "You are the planner of Halo's auto lineup"


def put(rig, kind: str, body: dict) -> Path:
    """One file of yours in the rig's home (~/.halo/crew/<kind>s/<name>.yaml)."""
    import yaml
    folder = rig.state / "crew" / f"{kind}s"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{body['name']}.yaml"
    path.write_text(yaml.safe_dump(body, sort_keys=False), encoding="utf-8")
    return path


@test
def test_a_steps_coder_runs_as_the_coder_whatever_the_words_of_its_request(ctx: Ctx):
    """Ruling 1: `plan-x` (a coder step, its request "Build the plan. Read the plan first.") run with `halo workflows
    run`: the coder is SENT the coder's own instructions and never the planner card's text or the lineup's role; the
    lineup routed nothing (its mark is never set). A wrong build that turns it green: none that still routes by words."""
    from halo_harness.agent import subagent
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    routed: list = []
    real = subagent._agent_tree.mark_routed
    subagent._agent_tree.mark_routed = lambda parent, aid, word, card: routed.append((word, card))
    try:
        with CrewRig() as rig:
            put(rig, "workflow", PLAN_X)
            seen: list = []
            SCENARIOS["crew-try"] = _responder(seen, 0)
            rc, out, err = _cli(cmd_workflows, ["run", "plan-x", "Build the plan. Read the plan first."], rig.proj)
            step = [s for s in seen if 'working on step 1 "Build"' in s[1]]
            system = step[0][0] if step else ""
            ctx.check(f"the step's coder was asked, got {len(step)} request(s), rc {rc}\n{out[-600:]}\n{err[-400:]}", len(step) == 1)
            ctx.check(f"it is sent the coder's instructions, not the planner card's: {system[-700:]!r}",
                      _who(system) == "coder" and PLANNER_CARD not in system and "## How this team works" not in system)
            ctx.check(f"the lineup routed nothing: {routed}", routed == [])
    finally:
        subagent._agent_tree.mark_routed = real


def _commander(seen: list, command: str, yes: bool = True):
    """Every step's agent first calls Bash with `command`, then (its result back) says it made the change -- never a
    word of a refusal; a check says yes (or no). Each request recorded as (system, last user text, last role)."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step, tool_step

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        ask = users[-1] if users else ""
        last = msgs[-1].get("role") if msgs else ""
        seen.append(("\n".join(_said(m) for m in msgs if m.get("role") == "system"), ask, last, _said(msgs[-1]) if msgs else ""))
        if last == "tool":
            _finish(h, text_step("done: I made the change.\nHanded on: what it changed."))
        elif 'A check after the step "' in ask:
            _finish(h, text_step("yes: it holds" if yes else "no: not yet"))
        else:
            _finish(h, tool_step(("Bash", {"command": command, "description": "make a file"}, f"call_c{len(seen)}")))
    return respond


def run_plan_x(rig, argv_extra=(), command: str = "echo made > made.txt", yes: bool = True, wf: "dict | None" = None):
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    put(rig, "workflow", wf or PLAN_X)
    seen: list = []
    SCENARIOS["crew-try"] = _commander(seen, command, yes=yes)
    rc, out, err = _cli(cmd_workflows, ["run", (wf or PLAN_X)["name"], "Build the plan.", *argv_extra], rig.proj)
    return rc, out, err, seen


@test
def test_a_refused_command_the_agent_never_mentions_is_counted_from_its_record_and_blocks(ctx: Ctx):
    """Ruling 3 + 4 on a real run: the coder (careful: ask-commands) calls Bash; nobody can be asked during a run, so
    it is refused; its reply says only "I made the change". The receipt counts it from the child's own record as
    blocking, the file was never made, and `halo workflows run` exits 3 (no check, but a blocking refusal). Wrong
    builds caught: a count taken from the agent's words (it never says), exit 0 because the run ran to its end."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        rc, out, err, seen = run_plan_x(rig)
        ctx.check(f"the coder's command came back refused, got {[s[3][:120] for s in seen if s[2] == 'tool']}",
                  any(s[2] == "tool" and "interactive" in s[3] for s in seen))
        ctx.check(f"exit 3, the receipt says it ran to its end, no check, not a success, and counts it blocking; got {rc}\n{out[:900]}\n{err[-300:]}",
                  rc == 3 and "ran to its end · task: no check · verified: none · not a success" in out
                  and "commands that ran: 0 · refused: 1 (1 blocking, 0 recovered)" in out
                  and "  refused (blocking): round 1, coder, Bash: nobody could be asked" in out)
        ctx.check("the command never ran", not (rig.proj / "made.txt").exists())


@test
def test_mains_own_agent_call_is_still_routed_by_its_words(ctx: Ctx):
    """MUST NOT CHANGE: main's own Agent call naming coder with "plan" in its words is routed as today (the planner
    card), and a step runner's runtime copy names its agent only on that copy (the session's runtime names none)."""
    import copy
    from halo_harness.agent.subagent import AgentRuntime
    from halo_harness.crew.plain import load
    plain = load()
    ctx.check("the plain lineup routes 'plan' to planner (the words main's call is routed by)",
              plain.route_call({"prompt": "Build the plan."}, "plan-x step 1: coder") == ("plan", "planner"))
    rt = AgentRuntime(parent=None)
    named = copy.copy(rt)
    named.named_agent = "coder"
    ctx.check(f"the session's runtime names no agent, its copy does: {rt.named_agent!r} {named.named_agent!r}",
              rt.named_agent is None and named.named_agent == "coder")



# --- package R rulings 6 to 9: command consent for one run, off by default. The session's own mode is auto (the
# owner's boxes run auto), so an ask comes only from the agent's careful mode (ask-commands) -- what consent lifts.
# Every command a test lets an agent run is `echo ... > <file>` inside the rig's scratch project.

TWO = {"format": "workflow/1", "name": "plan-two", "for": "Build, then test.", "steps": [
    {"name": "Build", "agents": ["coder"], "gets": "the task", "hands": "what it changed"},
    {"name": "Test", "agents": ["tester"], "gets": "what it changed", "hands": "failures"}]}


def auto_home(rig, **extra) -> None:
    import json as _json
    cfg = _json.loads((rig.state / "config.json").read_text(encoding="utf-8"))
    cfg.update(permission_mode="auto", **extra)
    (rig.state / "config.json").write_text(_json.dumps(cfg), encoding="utf-8")


def _turns(seen: list, helper: bool = False):
    """coder: (with `helper`: an Agent call to a general-purpose helper first, which calls Bash for helper.txt) Bash for
    coder.txt, then its reply; tester: Bash for tester.txt, then its reply; a check: yes. Recorded as in _commander."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step, tool_step

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        ask = users[-1] if users else ""
        tools = [m for m in msgs if m.get("role") == "tool"]
        seen.append(("\n".join(_said(m) for m in msgs if m.get("role") == "system"), ask, msgs[-1].get("role") if msgs else "",
                     _said(msgs[-1]) if msgs else ""))
        cid = f"call_k{len(seen)}"
        if "HELPER:" in ask:
            _finish(h, text_step("helper done") if tools else tool_step(("Bash", {"command": "echo h > helper.txt", "description": "h"}, cid)))
        elif 'A check after the step "' in ask:
            _finish(h, text_step("yes: it holds"))
        else:
            who = "tester" if "You are tester" in ask else "coder"
            plan = ([("Agent", {"subagent_type": "general-purpose", "description": "a helper", "prompt": "HELPER: make helper.txt"})]
                    if helper and who == "coder" else []) + [("Bash", {"command": f"echo made > {who}.txt", "description": "make"})]
            if len(tools) < len(plan):
                n, a = plan[len(tools)]
                _finish(h, tool_step((n, a, cid)))
            else:
                _finish(h, text_step("done: I made the change.\nHanded on: what it changed."))
    return respond


def run_cli(rig, wf: dict, *argv, helper: bool = False):
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    put(rig, "workflow", wf)
    seen: list = []
    SCENARIOS["crew-try"] = _turns(seen, helper=helper)
    rc, out, err = _cli(cmd_workflows, ["run", wf["name"], "Build the plan.", *argv], rig.proj)
    return rc, out, err, seen


@test
def test_consent_lets_the_named_agent_run_its_commands_and_no_other(ctx: Ctx):
    """Rulings 6, 7, 9 through `halo workflows run plan-two ... --allow-commands coder`: before the first step one line
    says who has consent and whose asks will be refused; the coder's command really runs (its file is made) and its
    step line counts it under consent; the tester's command in the SAME run is refused and blocking (exit 3). Wrong
    builds caught: consent for every agent of the run, a wider mode given to the run, no line before step 1."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        auto_home(rig)
        rc, out, err, seen = run_cli(rig, TWO, "--allow-commands", "coder")
        first = out.splitlines()[0] if out else ""
        ctx.check(f"the one line before step 1, got {first!r}",
                  first == "Consent for this run: coder may run commands without asking. Asks of tester will be refused: "
                           "nobody can answer them during a run.")
        ctx.check(f"the coder's command ran, the tester's did not: {[p.name for p in rig.proj.iterdir()]}",
                  (rig.proj / "coder.txt").is_file() and not (rig.proj / "tester.txt").exists())
        ctx.check(f"exit 3: step 1 counts 1 under consent, step 2 a blocking refusal; got {rc}\n{out[:1400]}\n{err[-300:]}",
                  rc == 3 and "step 1 Build: ran to its end · coder · task: no check · commands that ran: 1 (1 under consent) ·" in out
                  and "step 2 Test: ran to its end · tester · task: no check · commands that ran: 0 · refused: 1 (1 blocking, 0 recovered) ·" in out
                  and "  refused (blocking): round 1, tester, Bash: nobody could be asked" in out)


def _result_rows(rig) -> list:
    """Every tool result line of every session log the run left (the run's own and each agent's)."""
    from halo_harness.agent.sessions import sessions_dir
    out = []
    for p in sessions_dir(rig.proj).rglob("*.jsonl"):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("type") == "tool_result" and row.get("tool"):
                out.append(row)
    return out


@test
def test_each_command_that_ran_under_consent_is_marked_on_its_own_result_line(ctx: Ctx):
    """3.6.0.45: a step line counts the commands that ran under the run's consent, and the record marks each of them:
    the result line of such a command in its agent's session log carries `allowed_by: consent`. With `--allow-commands
    coder` the coder's one command is counted and marked, and the tester's refused command carries no mark; in the
    same run with no consent nothing is counted and nothing is marked. Wrong builds caught: a count with no mark on any
    line, a mark on a refused call, a mark without consent, more marked lines than the step lines count."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        auto_home(rig)
        rc, out, err, seen = run_cli(rig, TWO, "--allow-commands", "coder")
        rows = [r for r in _result_rows(rig) if r.get("tool") == "Bash"]
        marked = [r for r in rows if r.get("allowed_by")]
        refused = [r for r in rows if r.get("error_class") == "denied_by_rule"]
        ctx.check(f"the run counts 1 under consent; got {rc}\n{out[:900]}\n{err[-300:]}",
                  rc == 3 and "commands that ran: 1 (1 under consent)" in out and out.count("under consent)") == 1)
        ctx.check(f"one Bash result line is marked, with `allowed_by: consent`, and it ran: {marked}",
                  len(marked) == 1 and marked[0].get("allowed_by") == "consent" and marked[0].get("ok") is True
                  and marked[0].get("ms") is not None)
        ctx.check(f"the tester's refused command carries no mark: {refused}",
                  len(refused) == 1 and "allowed_by" not in refused[0])
    with CrewRig() as rig:
        auto_home(rig)
        rc, out, err, seen = run_cli(rig, TWO)
        rows = [r for r in _result_rows(rig) if r.get("tool") == "Bash"]
        ctx.check(f"no consent: nothing counted under consent, no line marked; got {rc} {rows}\n{out[:600]}",
                  "under consent)" not in out and len(rows) == 2 and not [r for r in rows if "allowed_by" in r])


@test
def test_without_consent_both_are_refused_and_consent_names_only_this_workflows_agents(ctx: Ctx):
    """Off by default (ruling 6): the same run with no option refuses both commands and says so before step 1; a name
    that is not an agent of the workflow, or an agent with no command tool, is an error BEFORE anything runs (no model
    request at all). Wrong builds caught: consent on by default, a bad name silently ignored."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        auto_home(rig)
        rc, out, err, seen = run_cli(rig, TWO)
        ctx.check(f"the line says none and whose asks are refused, got {out.splitlines()[:1]}",
                  out.startswith("Consent for this run: none. Asks of coder and tester will be refused: nobody can answer them during a run.\n"))
        ctx.check(f"both refused, exit 3, nothing made; got {rc} {[p.name for p in rig.proj.iterdir()]}",
                  rc == 3 and not (rig.proj / "coder.txt").exists() and not (rig.proj / "tester.txt").exists()
                  and "commands that ran: 0 · refused: 2 (2 blocking, 0 recovered)" in out)
        reader = {"format": "agent/1", "name": "reader", "does": "Reads.", "model": "auto", "uses": ["read"], "careful": "ask-commands"}
        put(rig, "agent", reader)
        wf = {**TWO, "name": "plan-three", "steps": TWO["steps"] + [{"name": "Read", "agents": ["reader"], "gets": "x", "hands": "y"}]}
        for names, want in (("coder,nobody", "halo workflows run: --allow-commands: nobody is not an agent of the workflow plan-three"),
                            ("reader", "halo workflows run: --allow-commands: reader has no command tool")):
            rc, out, err, seen = run_cli(rig, wf, "--allow-commands", names)
            ctx.check(f"{names}: exit 1 before anything runs, got {rc} {err[-300:]!r} {len(seen)} request(s)",
                      rc == 1 and err.startswith(want) and seen == [] and not out)


@test
def test_consent_ends_with_the_run_and_never_reaches_a_helper_or_disk(ctx: Ctx):
    """Ruling 8: in ONE session, a run with consent for the coder, then a run without: the second's command is refused
    again. A helper: a step's agent has no Agent tool (crew/spec.py: `uses` never gives one), so its Agent call is
    refused as a tool it lacks; and a helper session built from the consented child itself (the sub-agent builder, as
    any later door would) holds no grant. After the run nothing in the state folder or the project holds the consent as
    a setting (only the receipt's record of the names). Wrong builds caught: consent kept on the session, a child's
    helper inheriting it, an option written to disk."""
    from halo_harness import headless
    from halo_harness.crew.run_consent import Consent
    from halo_harness.crew.runner_session import run_workflow
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    with CrewRig() as rig:
        auto_home(rig, agents={"max_depth": 2})
        put(rig, "workflow", PLAN_X)
        seen: list = []
        SCENARIOS["crew-try"] = _turns(seen, helper=True)
        from halo_harness.agent import subagent
        helpers: list = []

        def spawn(**kw):
            inner = kw.pop("on_child", None)

            def on_child(child):
                if inner is not None:
                    inner(child)
                try:
                    rt = child.agent_runtime
                    g = subagent._build_child_session(runtime=rt, spec=rt.agents["general-purpose"], agent_id="helper-probe",
                                                      model_override=None, parent_tool_use_id="probe")[0]
                    helpers.append((getattr(child, "_run_consent", None) is not None, getattr(g, "_run_consent", None)))
                    g.close_runtimes()
                except Exception as e:  # the probe must not end the run: say it
                    helpers.append(("probe failed", f"{type(e).__name__}: {e}"))
            return subagent.run_agent_call(on_child=on_child, **kw)
        from halo_harness.crew import store
        wf = store.clean(store.load("workflow", "plan-x", cwd=rig.proj))
        old = Path.cwd()
        os.chdir(rig.proj)
        session = headless.build_session(cwd=rig.proj, print_mode=True, cli_flags={}).session
        try:
            consent = Consent(["coder"])
            res1, text1 = run_workflow(session.agent_runtime, wf, "Build the plan.", cwd=rig.proj, tool_id="t1", consent=consent,
                                       spawn=spawn)
            made1, helper1 = (rig.proj / "coder.txt").is_file(), (rig.proj / "helper.txt").exists()
            (rig.proj / "coder.txt").unlink(missing_ok=True)
            res2, text2 = run_workflow(session.agent_runtime, wf, "Build the plan.", cwd=rig.proj, tool_id="t2")
        finally:
            session.close_runtimes()
            os.chdir(old)
        agent_back = [s[3][:160] for s in seen if s[2] == "tool" and "HELPER:" not in s[1]][:1]
        ctx.check(f"run 1: the coder's command ran; its Agent call was refused (no such tool), no helper ran: {made1} {helper1} {agent_back}",
                  made1 and not helper1 and not any("HELPER:" in s[1] for s in seen) and agent_back and "Agent" in agent_back[0])
        ctx.check(f"a helper session built from the consented child holds no grant: {helpers}",
                  helpers and all(h == (True, None) for h in helpers))
        ctx.check(f"the consent ended with run 1: {consent.live()}; run 1 records the names {res1.consent}", not consent.live() and res1.consent == ["coder"])
        ctx.check(f"run 2 in the same session, no option: refused again, nothing made: {res2.refused} {(rig.proj / 'coder.txt').exists()}",
                  not (rig.proj / "coder.txt").exists() and res2.consent == []
                  and [(d["agent"], d["tool"], d["kind"]) for d in res2.refused if d["tool"] == "Bash"][:1] == [("coder", "Bash", "blocking")])
        held = []
        for root in (rig.state, rig.proj):
            for p in root.rglob("*"):
                if p.is_file():
                    t = p.read_text(encoding="utf-8", errors="replace")
                    if any(k in t for k in ("allow-commands", "allow_commands", "_run_consent", "workflow-allow")):
                        held.append(str(p.relative_to(rig.root)))
        ctx.check(f"nothing on disk holds the consent: {held}", held == [])


@test
def test_a_models_workflow_call_cannot_grant_consent(ctx: Ctx):
    """Ruling 6: the Workflow tool a model calls never carries consent -- an `allow_commands` field in its input is
    ignored: no child of the run holds a grant, and the receipt records no consent."""
    from types import SimpleNamespace
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.workflow_fakes import FakeRuntime, child_row, run_tool
    from tests.test_crew_flow_api import _agent, _save, _wf
    with CrewRig() as rig:
        _save(rig, "agent", {**_agent("maker", "auto"), "uses": ["read", "bash"]})
        _save(rig, "agent", {**_agent("checker", "auto"), "uses": ["read", "bash"]})
        _save(rig, "workflow", _wf())
        rt = FakeRuntime(rig.proj)
        kids: list = []

        def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None):
            child = child_row(rt, f"a{len(kids) + 1}", cost_usd=0.001)
            kids.append(child)
            if on_child:
                on_child(child)
            return [], SimpleNamespace(content="yes, it holds" if tool_input["prompt"].startswith("A check") else "done", is_error=False)
        res = run_tool(rt, {"task": "fix the basket", "name": "ship", "allow_commands": ["maker", "checker"],
                            "allow-commands": "maker"}, spawn=spawn)
        ctx.check(f"no child holds a grant, got {[getattr(k, '_run_consent', None) for k in kids]}",
                  kids and all(getattr(k, "_run_consent", None) is None for k in kids))
        rec = rt.parent.log.receipts()[-1]
        ctx.check(f"the record names no consent, got {rec.get('consent')} {str(res.content)[:200]!r}", rec.get("consent") == [])


@test
def test_consent_changes_only_an_ask_of_the_agents_own_careful_mode(ctx: Ctx):
    """Ruling 7, at the ask point (crew/run_consent.lift) with the real permission engine: a child at acceptEdits (the
    agent's ask-commands) under a session at auto. Lifted: a plain command call asked about by a mode (the agent's, or
    the session's own: a child at default under a session at default). Unchanged (each is a restriction in notes-R.md's
    table): a deny rule, an explicit ask rule, a Read-denied path a command reaches, an Edit-denied path a redirect
    writes, plan mode, a change of an
    agent that asks before changes, WebFetch (the network: not a command), a call with no grant or after the run, and
    the engine's mode is never widened. Wrong builds caught: lifting by mode alone (bypassPermissions/auto for the
    child), lifting any ask, lifting a rule's ask."""
    import tempfile
    from types import SimpleNamespace
    from halo_harness.crew.run_consent import Consent, lift
    from halo_harness.permissions import PermissionEngine, parse_rule
    tmp = Path(tempfile.mkdtemp(prefix="consent-"))
    try:
        def eng(mode, parent=None, deny=(), ask=(), print_mode=True):
            rule = lambda raw, act: parse_rule(raw, source="userSettings", base_dir=tmp, action=act)  # noqa: E731
            return PermissionEngine(deny_rules=[rule(r, "deny") for r in deny], ask_rules=[rule(r, "ask") for r in ask],
                                    allow_rules=[], mode=mode, cwd=tmp, print_mode=print_mode, parent=parent)

        def case(child_mode, parent_mode, tool, ti, deny=(), ask=(), grant=True, ended=False, print_mode=True):
            parent = eng(parent_mode, deny=deny, ask=ask, print_mode=print_mode)
            child = eng(child_mode, parent=parent, deny=deny, ask=ask, print_mode=print_mode)
            c = Consent(["coder"])
            g = c.grant("coder") if grant else None
            if ended:
                c.end()
            d = child.decide(tool, dict(ti))
            env, rules = dict(os.environ), [len(x) for x in (child.deny_rules, child.ask_rules, child.allow_rules)]
            got = lift(SimpleNamespace(_run_consent=g, permission_engine=child), tool, ti, None, d)
            # credentials and the environment, and the person's rules: untouched by consent, whatever it answered
            assert dict(os.environ) == env and rules == [len(x) for x in (child.deny_rules, child.ask_rules, child.allow_rules)]
            return d, got, child.mode, (g.used if g else 0)

        echo = {"command": "echo hi > out.txt"}
        d, got, mode, used = case("acceptEdits", "auto", "Bash", echo)
        ctx.check(f"lifted: a plain command, asked only because of the agent's mode, got {d.action}/{d.mode_ask} -> {got.action} "
                  f"{got.reason!r}; the child's mode stays {mode}", d.action == "deny" and d.mode_ask and got.action == "allow"
                  and got.source == "consent" and used == 0 and mode == "acceptEdits")  # counted by agent/loop.py, not here
        d, got, _m, _u = case("acceptEdits", "auto", "Bash", echo, print_mode=False)
        ctx.check(f"lifted in a session that would show the ask (not print mode) too, got {d.action} -> {got.action}",
                  d.action == "ask" and got.action == "allow")
        d, got, mode, used = case("default", "default", "Bash", echo)
        ctx.check(f"lifted in a session whose own mode asks (default; the repair after the coordinator's run), got "
                  f"{d.action}/{d.mode_ask} -> {got.action}; the child's mode stays {mode}",
                  d.mode_ask and got.action == "allow" and used == 0 and mode == "default")
        (tmp / "secret.txt").write_text("s", encoding="utf-8")
        for name, args, kw in (
                ("a deny rule", ("acceptEdits", "auto", "Bash", {"command": "echo hi"}), {"deny": ["Bash(echo:*)"]}),
                ("an explicit ask rule of the person's", ("acceptEdits", "auto", "Bash", {"command": "echo hi"}), {"ask": ["Bash(echo:*)"]}),
                ("a Read-denied path a command reaches", ("acceptEdits", "auto", "Bash", {"command": "cat secret.txt"}), {"deny": ["Read(secret.txt)"]}),
                ("an Edit-denied path a redirect writes", ("acceptEdits", "auto", "Bash", {"command": "echo x > locked.txt"}), {"deny": ["Edit(locked.txt)"]}),
                ("plan mode", ("acceptEdits", "plan", "Bash", echo), {}),
                ("a change of an agent that asks before changes", ("default", "auto", "Write", {"file_path": str(tmp / "a.txt"), "content": "x"}), {}),
                ("the network (WebFetch is not a command)", ("acceptEdits", "auto", "WebFetch", {"url": "https://example.com", "prompt": "x"}), {}),
                ("no grant (another agent of the run, a helper, main)", ("acceptEdits", "auto", "Bash", echo), {"grant": False}),
                ("after the run ended", ("acceptEdits", "auto", "Bash", echo), {"ended": True})):
            d, got, mode, used = case(*args, **kw)
            ctx.check(f"unchanged under consent: {name}: {d.action} ({d.reason[:90]}) -> {got.action}, used {used}",
                      got is d and got.action != "allow" and used == 0)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


@test
def test_a_restricted_session_gives_a_consented_agent_no_command_tool(ctx: Ctx):
    """Ruling 7: `--restricted` removes the command tools from the session, so a consented coder's Bash call is a tool it
    does not have: nothing runs and nothing is allowed. Wrong build caught: consent adding a tool back."""
    from halo_harness import headless
    from halo_harness.crew import store
    from halo_harness.crew.run_consent import Consent
    from halo_harness.crew.runner_session import run_workflow
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    with CrewRig() as rig:
        auto_home(rig)
        put(rig, "workflow", PLAN_X)
        seen: list = []
        SCENARIOS["crew-try"] = _turns(seen)
        wf = store.clean(store.load("workflow", "plan-x", cwd=rig.proj))
        old = Path.cwd()
        os.chdir(rig.proj)
        session = headless.build_session(cwd=rig.proj, print_mode=True, cli_flags={"restricted": True}).session
        try:
            res, text = run_workflow(session.agent_runtime, wf, "Build the plan.", cwd=rig.proj, tool_id="r1", consent=Consent(["coder"]))
        finally:
            session.close_runtimes()
            os.chdir(old)
        back = [s[3][:160] for s in seen if s[2] == "tool"]
        ctx.check(f"the command never ran and none was allowed: {back} {res.steps[0].get('consented')}",
                  not (rig.proj / "coder.txt").exists() and res.steps[0].get("consented") == 0 and back and "Bash" in back[0])

# -- consent in a session whose OWN mode asks before commands (`default`, `acceptEdits`: a home with no permission
# setting is `default`, the first run of everyone who has not chosen a mode). Package R's repair; moved here from
# its own module after the second check (R2-S4: a new module moves every later module to another CI shard).
# Every command a test lets an agent run is `echo ... > <file>` in the rig's scratch project.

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


# -- after the second check of package R: consent never passes a layer on top of the engine, a read-only command
# recovers nothing, a session whose mode never asks about a command says consent takes no effect, a background command
# is not lifted

HOOK = """import json, sys
from pathlib import Path
sys.stdin.read()
with open(Path(__file__).with_name("hook-fired.txt"), "a", encoding="utf-8") as f:
    f.write("fired ")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                         "permissionDecisionReason": "the person's hook refuses every command"}}))
"""


def _plans(seen: list, plans: dict, check_reply: str = "yes: it holds"):
    """{agent: [(tool, input), ...]}: each agent's calls in order, then its reply; a check: `check_reply`."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step, tool_step

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        ask = users[-1] if users else ""
        tools = [m for m in msgs if m.get("role") == "tool"]
        seen.append(("", ask, msgs[-1].get("role") if msgs else "", _said(msgs[-1]) if msgs else ""))
        if 'A check after the step "' in ask:
            _finish(h, text_step(check_reply))
            return
        who = next((n for n in plans if f"You are {n}" in ask), "coder")
        plan = plans.get(who) or []
        if len(tools) < len(plan):
            n, a = plan[len(tools)]
            _finish(h, tool_step((n, a, f"call_q{len(seen)}")))
        else:
            _finish(h, text_step("done: I made the change.\nHanded on: what it changed."))
    return respond


def run_plans(rig, wf: dict, plans: dict, *argv):
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    put(rig, "workflow", wf)
    seen: list = []
    SCENARIOS["crew-try"] = _plans(seen, plans)
    rc, out, err = _cli(cmd_workflows, ["run", wf["name"], "Build the plan.", *argv], rig.proj)
    return rc, out, err, seen


MAKE = ("Bash", {"command": "echo made > coder.txt", "description": "make"})


@test
def test_consent_never_passes_the_persons_hook(ctx: Ctx):
    """R2-M1: in `default` and in `acceptEdits`, with `--allow-commands coder`, the person's own PreToolUse hook
    that DENIES every command still refuses the coder's command (the hook fired; the refusal says a hook refused it).
    Red on 011a2f82: coder.txt made, exit 0 -- the lift came after the hook had spoken: the hook's deny was dropped on
    the engine's print-mode deny, which the lift then turned into an allow. Consent is the answer to the ENGINE's mode
    ask only (agent/policy_gate.py `_engine`); every layer on top acts on that answer. Wrong build caught: a lift after
    the hook."""
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        with CrewRig() as rig:
            mode_home(rig, mode)
            hook = rig.root / "deny_hook.py"
            hook.write_text(HOOK, encoding="utf-8")
            layer = rig.root / "user-layer"
            layer.mkdir()
            (layer / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": f'"{sys.executable}" "{hook}"'}]}]}}), encoding="utf-8")
            old = os.environ.get("CLAUDE_CONFIG_DIR")
            os.environ["CLAUDE_CONFIG_DIR"] = str(layer)  # the hook in a user layer inside the rig (project hooks need trust)
            try:
                rc, out, err, seen = run_plans(rig, PLAN_X, {"coder": [MAKE]}, "--allow-commands", "coder")
            finally:
                if old is None:
                    os.environ.pop("CLAUDE_CONFIG_DIR", None)
                else:
                    os.environ["CLAUDE_CONFIG_DIR"] = old
            ctx.check(f"{mode}, the person's hook denies: it fired, the command did not run, blocking, exit 3; got {rc} "
                      f"{sorted(p.name for p in rig.root.iterdir())} {sorted(p.name for p in rig.proj.iterdir())}\n{out[:900]}\n{err[-300:]}",
                      (rig.root / "hook-fired.txt").is_file() and not (rig.proj / "coder.txt").exists() and rc == 3
                      and "(1 under consent)" not in out
                      and "  refused (blocking): round 1, coder, Bash: a hook refuses it" in out)


@test
def test_consent_never_passes_a_packs_ask(ctx: Ctx):
    """R2-M2: an armed pack's policy that ASKS for every command (its verdict stood in at agent/policy_gate.py's seams,
    `_armed` / `_asked` / `_record` / `_keep`), `--allow-commands coder`, in `default` and in `acceptEdits`: the command
    is refused (nobody can answer an ask in a run), blocking, exit 3. Red on 011a2f82: the engine's print-mode deny came
    back unchanged under the pack's ask (still marked a mode's ask) and the lift allowed it."""
    from types import SimpleNamespace
    from halo_harness.agent import policy_gate as P
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        pol = SimpleNamespace(pack="fence-pack", id="fence", after=False)
        v = SimpleNamespace(action="ask", policy="fence", reason="every command asks", pack="fence-pack", rule="r",
                            source="pack:fence-pack", error=None, asked=True)
        saved = (P._armed, P._asked, P._record, P._keep, P.warm)
        P.warm = lambda cwd=None: 0
        P._armed = lambda cwd: [pol]
        P._asked = lambda pols, name, ti, **kw: [(pol, {}, v)] if name == "Bash" else []
        P._record = lambda asked, at, **kw: (v, [])
        P._keep = lambda item, at, rows: None
        try:
            with CrewRig() as rig:
                mode_home(rig, mode)
                rc, out, err, seen = run_plans(rig, PLAN_X, {"coder": [MAKE]}, "--allow-commands", "coder")
        finally:
            P._armed, P._asked, P._record, P._keep, P.warm = saved
        ctx.check(f"{mode}, a pack's policy asks: the command did not run, blocking, exit 3; got {rc}\n{out[:900]}\n{err[-300:]}",
                  not (rig.proj / "coder.txt").exists() and rc == 3 and "(1 under consent)" not in out
                  and "  refused (blocking): round 1, coder, Bash: nobody could be asked" in out)


@test
def test_consent_never_passes_a_packs_refusal(ctx: Ctx):
    """3.6.0.41 (gate line M1 on v3.6.0.40, Part D's R4): the pages say consent never lifts "an enabled pack's policy
    [that] refuses or asks about" a command, tested on stand-ins, and the test above holds only the ask. Here an armed
    pack's policy REFUSES every command (its verdict stood in at the same seams), `--allow-commands coder`, in
    `default` and in `acceptEdits`: the command does not run, the refusal is blocking, exit 3, and nothing ran under
    consent. The pack's deny is returned before the engine's decision that consent answers (agent/policy_gate.py
    `_decide`). A test for words the docs already said; not shown red on a wrong build."""
    from types import SimpleNamespace
    from halo_harness.agent import policy_gate as P
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        pol = SimpleNamespace(pack="fence-pack", id="fence", after=False)
        v = SimpleNamespace(action="deny", policy="fence", reason="every command is refused", pack="fence-pack",
                            rule="r", source="pack:fence-pack", error=None, asked=True)
        saved = (P._armed, P._asked, P._record, P._keep, P.warm)
        P.warm = lambda cwd=None: 0
        P._armed = lambda cwd: [pol]
        P._asked = lambda pols, name, ti, **kw: [(pol, {}, v)] if name == "Bash" else []
        P._record = lambda asked, at, **kw: (v, [])
        P._keep = lambda item, at, rows: None
        try:
            with CrewRig() as rig:
                mode_home(rig, mode)
                rc, out, err, seen = run_plans(rig, PLAN_X, {"coder": [MAKE]}, "--allow-commands", "coder")
        finally:
            P._armed, P._asked, P._record, P._keep, P.warm = saved
        ctx.check(f"{mode}, a pack's policy refuses: the command did not run, blocking, exit 3; got {rc}\n{out[:900]}\n"
                  f"{err[-300:]}",
                  not (rig.proj / "coder.txt").exists() and rc == 3 and "(1 under consent)" not in out
                  and "  refused (blocking): round 1, coder, Bash: a rule refuses it" in out)


@test
def test_a_read_only_command_after_a_refused_one_recovers_nothing(ctx: Ctx):
    """R2-M3: a default home, no consent, a coder step with a check: its test command is refused (the mode asks, nobody
    can answer), then `git status` runs (read-only: it runs in every mode), then its check says yes. The refused thing
    (the tests) never happened, so the refusal is blocking and the run is not a success, exit 3. Red on 011a2f82:
    "refused (recovered)", "a success", exit 0. Wrong build caught: any command of the kind recovering a refused one,
    a read-only one included."""
    from tests.helpers.crew_rig import CrewRig
    wf = {"format": "workflow/1", "name": "plan-c", "for": "Build the plan.", "steps": [
        {"name": "Build", "agents": ["coder"], "gets": "the task", "hands": "what it changed",
         "repeat": {"until": "the tests pass", "max": 1}}]}
    with CrewRig() as rig:
        mode_home(rig, "default")
        rc, out, err, seen = run_plans(rig, wf, {"coder": [("Bash", {"command": "python -m pytest -q", "description": "tests"}),
                                                           ("Bash", {"command": "git status", "description": "look"})]})
        # 3.6.0.33 O1 (rewritten to the truth: it read "task: met", exit 3): the coder answered its own check with its
        # tests refused, so its check could not run: not known, exit 2; the refusal stays blocking
        ctx.check(f"the refused tests stay blocking, git status ran, not known, exit 2; got {rc}\n{out[:1200]}\n{err[-300:]}",
                  rc == 2 and "task: not known · verified: none (a check could not run) · not a success" in out
                  and "task: not known, none (its check could not run: 1 command refused)" in out
                  and "commands that ran: 1 · refused: 1 (1 blocking, 0 recovered)" in out
                  and "  refused (blocking): round 1, coder, Bash: nobody could be asked" in out
                  and out.rstrip().splitlines()[-1] == "ran to its end · task: not known · verified: none (a check could "
                                                       "not run) · not a success · exit 2")


@test
def test_a_testers_answer_with_its_tests_refused_leaves_the_task_not_known(ctx: Ctx):
    """3.6.0.33 O1, the review's run on the real permission engine: a default home, no consent, a coder step then a
    tester step with a check; the tester asks for `python -m unittest` four times, every call refused (nobody could be
    asked), and answers its check -- "No -- the code appears to meet the requirements, but the tests could not run", or
    a yes. Either way its check could not run: the step's task is not known, verified none, the run exits 2, and the
    last line says so; the answer is still shown as given. Red on 8c03a0f3: "task: not met · verified: self-reported"
    for the no, "task: met" and exit 3 for the yes."""
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    wf = {"format": "workflow/1", "name": "plan-t", "for": "Build the plan, then test it.", "steps": [
        {"name": "Build", "agents": ["coder"], "gets": "the task", "hands": "what it changed"},
        {"name": "Test", "agents": ["tester"], "gets": "what it changed", "hands": "the result",
         "repeat": {"until": "the tests pass", "max": 1}}]}
    tests4 = [("Bash", {"command": "python -m unittest", "description": "tests"})] * 4
    for reply, said in (("No -- the code appears to meet the requirements, but the tests could not run", "said no"),
                        ("Yes: the code meets the requirements", "said yes")):
        with CrewRig() as rig:
            mode_home(rig, "default")
            from halo_harness.workflows_cli import cmd_workflows
            from tests.test_crew_own_copy import _cli
            put(rig, "workflow", wf)
            seen: list = []
            SCENARIOS["crew-try"] = _plans(seen, {"tester": tests4}, check_reply=reply)
            rc, out, err = _cli(cmd_workflows, ["run", wf["name"], "Build the plan."], rig.proj)
            last = out.rstrip().splitlines()[-1] if out.strip() else ""
            ctx.check(f"{said}: not known, its check could not run (4 commands), exit 2; got {rc} {last!r}\n{out[:1500]}\n{err[-300:]}",
                      rc == 2 and last == "ran to its end · task: not known · verified: none (a check could not run) · "
                                         "not a success · exit 2"
                      and f"tester {said} to the check" in out
                      and "task: not known, none (its check could not run: 4 commands refused)" in out
                      and "refused: 4 (4 blocking, 0 recovered)" in out)


@test
def test_a_session_whose_mode_refuses_commands_says_consent_takes_no_effect(ctx: Ctx):
    """R2-M4, R2-S3: a session at `plan` or at `dontAsk`, `--allow-commands coder`: consent lifts nothing there (plan
    mode's ban and dontAsk's deny are no asks), so the line before step 1 says so instead of "coder may run commands
    without asking"; each refused command says the session's mode refused it, not "a rule refuses it" (no rule of the
    person's matched). Red on 011a2f82: "Consent for this run: coder may run commands without asking." and "a rule
    refuses it". Wrong build caught: a line that states consent as if it took effect. 3.6.0.48: plan asks about one
    kind of command since this version (a Bash command that only reads outside the working folders) and consent
    answers that ask, so at plan the line says that and no longer "none takes effect" (the test below)."""
    from tests.helpers.crew_rig import CrewRig
    for mode in ("plan", "dontAsk"):
        with CrewRig() as rig:
            mode_home(rig, mode)
            rc, out, err, seen = run_plans(rig, TWO, {"coder": [MAKE], "tester": [("Bash", {"command": "echo made > tester.txt",
                                                                                            "description": "make"})]},
                                           "--allow-commands", "coder")
            first = out.splitlines()[0] if out else ""
            ctx.check(f"{mode}: the line, got {first!r}",
                      first == (PLAN_CONSENT_LINE if mode == "plan" else
                                "Consent for this run: none takes effect: your session's mode (dontAsk) never asks "
                                "about a command that consent could answer, and consent answers only a mode's ask (a "
                                "Bash command that only reads, in the working folders, needs no consent in any mode)."))
            ctx.check(f"{mode}: nothing made, both refused by the mode, exit 3; got {rc} {sorted(p.name for p in rig.proj.iterdir())}\n{out[:1200]}",
                      rc == 3 and not (rig.proj / "coder.txt").exists() and not (rig.proj / "tester.txt").exists()
                      and "  refused (blocking): round 1, coder, Bash: your session's mode refuses it" in out
                      and "  refused (blocking): round 1, tester, Bash: your session's mode refuses it" in out
                      and "a rule refuses it" not in out)


PLAN_CONSENT_LINE = (
    "Consent for this run: in your session's mode (plan) coder may run one kind of command without "
    "asking, a Bash command that only reads outside the working folders: plan never asks about another "
    "command that consent could answer, and consent answers only a mode's ask (a Bash command that only "
    "reads, in the working folders, needs no consent in any mode).")
LOOK_OUT = ("Bash", {"command": "ls ..", "description": "look outside"})


@test
def test_in_a_plan_session_the_line_says_the_one_ask_consent_answers_there(ctx: Ctx):
    """3.6.0.48: since this version plan asks about a Bash command that only reads outside the working folders, and a
    run's command consent answers that ask as it answers every ask a mode makes for a command. In a session at
    `plan`, `--allow-commands coder`: the coder's `ls ..` runs and is counted under consent, the tester's (no
    consent) is refused because nobody could be asked, and the line before step 1 says what consent answers there.
    At `dontAsk` nothing changed: the mode refuses both and the line says that none takes effect. Without consent a
    run at `plan` prints no line about consent, and each such read is refused because nobody could be asked. Red
    before the fix: at plan the line said "none takes effect" above a step that counted a command under consent."""
    from tests.helpers.crew_rig import CrewRig
    with CrewRig() as rig:
        mode_home(rig, "plan")
        rc, out, err, seen = run_plans(rig, TWO, {"coder": [LOOK_OUT], "tester": [LOOK_OUT]}, "--allow-commands", "coder")
        first = out.splitlines()[0] if out else ""
        ctx.check(f"plan: the line, got {first!r}", first == PLAN_CONSENT_LINE)
        ctx.check(f"plan: the coder's read ran under consent, the tester's was refused unasked, exit 3; got {rc}\n{out[:1200]}",
                  rc == 3 and "step 1 Build: ran to its end · coder · task: no check · commands that ran: 1 (1 under consent)" in out
                  and "  refused (blocking): round 1, tester, Bash: nobody could be asked" in out
                  and "none takes effect" not in out)
    with CrewRig() as rig:
        mode_home(rig, "plan")
        rc, out, err, seen = run_plans(rig, TWO, {"coder": [LOOK_OUT], "tester": [LOOK_OUT]})
        ctx.check(f"plan, no consent: no line about consent, both reads refused unasked, exit 3; got {rc}\n{out[:1200]}",
                  rc == 3 and "Consent for this run" not in out and "under consent" not in out
                  and "  refused (blocking): round 1, coder, Bash: nobody could be asked" in out
                  and "  refused (blocking): round 1, tester, Bash: nobody could be asked" in out)
    with CrewRig() as rig:
        mode_home(rig, "dontAsk")
        rc, out, err, seen = run_plans(rig, TWO, {"coder": [LOOK_OUT], "tester": [LOOK_OUT]}, "--allow-commands", "coder")
        first = out.splitlines()[0] if out else ""
        ctx.check(f"dontAsk: the line still says none takes effect, got {first!r}",
                  first.startswith("Consent for this run: none takes effect: your session's mode (dontAsk) never asks"))
        ctx.check(f"dontAsk: the mode refuses both reads, nothing under consent, exit 3; got {rc}\n{out[:1200]}",
                  rc == 3 and "under consent" not in out
                  and "  refused (blocking): round 1, coder, Bash: your session's mode refuses it" in out
                  and "  refused (blocking): round 1, tester, Bash: your session's mode refuses it" in out)


@test
def test_consent_does_not_lift_a_command_sent_to_the_background(ctx: Ctx):
    """R2-S1: consent ends with the run, so it never starts what would outlive it. In `default` and in `acceptEdits`, a
    consented coder's Bash call with `run_in_background: true` is NOT lifted (refused as without consent: nobody could be
    asked), and nothing counts under consent. Red on 011a2f82: "1 (1 under consent)", exit 0, the shell started. Wrong
    build caught: consent lifting a call whose shell outlives the call."""
    from types import SimpleNamespace
    from halo_harness.crew.run_consent import Consent, lift
    from halo_harness.permissions import Decision
    from tests.helpers.crew_rig import CrewRig
    for mode in MODES:
        with CrewRig() as rig:
            mode_home(rig, mode)
            rc, out, err, seen = run_plans(rig, PLAN_X, {"coder": [("Bash", {"command": "echo late > late.txt", "description": "bg",
                                                                              "run_in_background": True})]},
                                           "--allow-commands", "coder")
            ctx.check(f"{mode}: the background call refused, none under consent, exit 3; got {rc}\n{out[:900]}\n{err[-300:]}",
                      rc == 3 and "(1 under consent)" not in out
                      and "  refused (blocking): round 1, coder, Bash: nobody could be asked" in out)
    asked = Decision("deny", "mode 'default' would ask -- no interactive prompt in print mode", source="mode", mode_ask=True)
    from halo_harness.permissions import PermissionEngine  # a real session always holds its engine (lift asks it)
    s = SimpleNamespace(_run_consent=Consent(["coder"]).grant("coder"),
                        permission_engine=PermissionEngine(mode="default", cwd=Path.cwd(), print_mode=True))
    ctx.check("lift: a foreground command is lifted, a background one comes back unchanged",
              lift(s, "Bash", {"command": "echo x"}, None, asked).action == "allow"
              and lift(s, "Bash", {"command": "echo x", "run_in_background": True}, None, asked) is asked)


@test
def test_consent_never_lifts_a_command_that_writes_where_your_own_ask_rule_for_changes_points(ctx: Ctx):
    """Found by the reviewer of 3.6.0.32, at the ask point with the real engine: with your own rule `ask Edit(secret/**)`
    a consented agent's `echo x > secret/k` was allowed: the engine checked a command's write targets against DENY rules
    only, so no rule had matched and consent answered the mode's ask. Consent lifts nothing for a command whose write
    target (a redirect, cp, mv, tee ...; PowerShell's writers too) one of your ask rules for Edit names; a command that
    writes elsewhere is still lifted; a deny rule denies as before. Wrong builds caught: consent over an ask rule's
    path; every command refused once an ask rule exists."""
    import tempfile
    from types import SimpleNamespace
    from halo_harness.crew.run_consent import Consent, lift
    from halo_harness.permissions import PermissionEngine, parse_rule
    cwd = Path(tempfile.mkdtemp(prefix="halo-consent-ask-"))
    try:
        for kind in ("ask", "deny"):
            rule = [parse_rule("Edit(secret/**)", source="user", base_dir=cwd)]
            engine = PermissionEngine(mode="default", cwd=cwd, print_mode=True,
                                      **{"ask_rules" if kind == "ask" else "deny_rules": rule})
            session = SimpleNamespace(_run_consent=Consent(["coder"]).grant("coder"), permission_engine=engine)
            for tool, command, lifted in (("Bash", "echo x > secret/k", False), ("Bash", "cp a.txt secret/k", False),
                                          ("Bash", "echo x | tee secret/k", False), ("Bash", "echo x > open.txt", True),
                                          ("Bash", "pytest -q", True),
                                          ("PowerShell", "Set-Content -Path secret/k -Value x", False),
                                          ("PowerShell", "Set-Content -Path open.txt -Value x", True)):
                d = engine.decide(tool, {"command": command})
                got = lift(session, tool, {"command": command}, None, d)
                ctx.check(f"{kind} Edit(secret/**), {tool} {command!r}: {'lifted' if lifted else 'not lifted'}, got "
                          f"{d.action} -> {got.action}/{got.source}",
                          (got.action == "allow" and got.source == "consent") if lifted else got.action != "allow")
    finally:
        shutil.rmtree(cwd, ignore_errors=True)


@test
def test_a_taskstop_that_names_nothing_running_is_not_refused_in_a_run(ctx: Ctx):
    """3.6.0.43 (the gate on 3.6.0.42: the receipts of its 21 real runs list 53 refused TaskStop calls, each the mode's
    ask refused because nobody could be asked, each whose input the records keep naming nothing -- no id, "done",
    "None", "1"; four runs whose task was met read "not a success" for that alone). In `default` and in `acceptEdits`, with and without `--allow-commands coder`, the
    coder calls TaskStop {"task_id": "done"}, then TaskStop {}: nothing of that name runs in the session, so each runs
    and gets the tool's own error (it stops nothing), no refusal is listed, and the run is a success, exit 0. Red on
    9e494e48: exit 3, "refused (blocking): round 1, coder, TaskStop: nobody could be asked"."""
    from tests.helpers.crew_rig import CrewRig
    stops = [("TaskStop", {"task_id": "done"}), ("TaskStop", {})]
    for mode in MODES:
        for argv in ((), ("--allow-commands", "coder")):
            with CrewRig() as rig:
                mode_home(rig, mode)
                rc, out, err, seen = run_plans(rig, PLAN_X, {"coder": stops}, *argv)
            back = [s[3][:200] for s in seen if s[2] == "tool"]
            label = f"{mode}, {' '.join(argv) or 'no consent'}"
            ctx.check(f"{label}: each TaskStop ran and got the tool's own error: {back}",
                      len(back) == 2 and "Unknown shell_id/task_id 'done'" in back[0]
                      and "Either task_id or shell_id is required" in back[1] and not any("Permission" in b for b in back))
            ctx.check(f"{label}: no refused call, a success, exit 0; got {rc}\n{out[:1200]}\n{err[-300:]}",
                      rc == 0 and "ran to its end · task: no check · verified: none · a success" in out
                      and "  refused (" not in out and " · refused: " not in out
                      and out.rstrip().splitlines()[-1] == "ran to its end · task: no check · verified: none · a success · exit 0")


BEATS = "while true; do echo x >> beat.txt; sleep 0.2; done"


def _stopper(seen: list, sizes: list, beat: Path):
    """The coder's calls: Bash `BEATS` with a 2 s time limit (it never ends: at the limit Halo moves it to the
    background, and its result names the shell), then TaskStop with the id that result names, then its reply. When the
    TaskStop's result arrives, `beat`'s size is read twice, a second apart, into `sizes`."""
    import re
    import time
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step, tool_step

    def size() -> int:
        return beat.stat().st_size if beat.is_file() else -1

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        tools = [_said(m) for m in msgs if m.get("role") == "tool"]
        seen.append(("", "", msgs[-1].get("role") if msgs else "", _said(msgs[-1]) if msgs else ""))
        if not tools:
            _finish(h, tool_step(("Bash", {"command": BEATS, "description": "beats", "timeout": 2000}, f"call_q{len(seen)}")))
        elif len(tools) == 1:
            named = re.search(r"shell_id (bash_[0-9a-f]+)", tools[0])
            _finish(h, tool_step(("TaskStop", {"task_id": named.group(1) if named else "no shell named"}, f"call_q{len(seen)}")))
        else:
            if not sizes:
                first = size()
                time.sleep(1.0)
                sizes.append((first, size()))
            _finish(h, text_step("done: I made the change.\nHanded on: what it changed."))
    return respond


@test
def test_a_taskstop_of_a_shell_of_the_run_is_not_refused_and_stops_it(ctx: Ctx):
    """3.6.0.44 (two real runs: on 3.6.0.43's tag a coder's two TaskStop calls, and before 3.6.0.44's tag one more,
    each naming a background shell Halo had moved a command of that coder to at its time limit with the words
    "TaskStop to stop it", each refused because nobody could be asked; the run of 3.6.0.43's tag listed them as
    blocking). In `default` and in `acceptEdits`, with `--allow-commands coder` and, without consent, under your own
    allow rule `Bash` (in your own settings: an allow rule of a folder that is not trusted is dropped): the coder's
    command never ends, hits its 2 s limit and is moved to the background; its TaskStop
    with the shell's id runs, the tool stops the shell (the file the command adds to has stopped growing a second
    later, while the run still runs), no refusal is listed, and the run is a success, exit 0. Red on 7f5ec81e: exit 3,
    "refused (blocking): round 1, coder, TaskStop: nobody could be asked", the file still growing."""
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.crew_rig import CrewRig
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    for mode in MODES:
        for label, argv, allow in ((f"{mode}, --allow-commands coder", ("--allow-commands", "coder"), None),
                                   (f"{mode}, no consent, your allow rule Bash", (), ["Bash"])):
            with CrewRig() as rig:
                mode_home(rig, mode)
                if allow:
                    (rig.root / ".claude").mkdir(exist_ok=True)
                    (rig.root / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": allow}}),
                                                                        encoding="utf-8")
                put(rig, "workflow", PLAN_X)
                seen, sizes = [], []
                SCENARIOS["crew-try"] = _stopper(seen, sizes, rig.proj / "beat.txt")
                rc, out, err = _cli(cmd_workflows, ["run", PLAN_X["name"], "Build the plan.", *argv], rig.proj)
            back = [s[3][:400] for s in seen if s[2] == "tool"]
            ctx.check(f"{label}: the command was moved to the background at its limit, and the TaskStop stopped that "
                      f"shell: {back}",
                      len(back) == 2 and "was moved to the background as shell_id bash_" in back[0]
                      and "TaskStop to stop it" in back[0] and back[1].startswith("Stopped background job bash_")
                      and not any("Permission" in b for b in back))
            ctx.check(f"{label}: the file the command adds to stopped growing with the stop, while the run still ran; "
                      f"its size then and a second later: {sizes}", len(sizes) == 1 and sizes[0][0] == sizes[0][1])
            ctx.check(f"{label}: no refused call, a success, exit 0; got {rc}\n{out[:1200]}\n{err[-300:]}",
                      rc == 0 and "ran to its end · task: no check · verified: none · a success" in out
                      and "  refused (" not in out and " · refused: " not in out
                      and out.rstrip().splitlines()[-1] == "ran to its end · task: no check · verified: none · a success · exit 0")


# --- 3.6.0.33 P1 (F7): a stop from the keyboard while `halo workflows run` / `try` runs. The person's Ctrl+C is raised
# inside the run's own call path: the stand-in provider raises SIGINT in this process while it answers a step's model
# call (signal.raise_signal: what the terminal's key does to the process, Windows and POSIX alike). On 3.6.0.32 it came
# out of the command as a KeyboardInterrupt (a traceback) with no receipt and no exit code of the command's own.

def _stop_responder(seen: list, at: int = 1, hold=None):
    """Each request recorded; the `at`-th one raises SIGINT in this process (the key typed while that call runs) and,
    with `hold` (an Event), keeps that call open until it is set (at most 30 s); every request is answered as
    _responder answers it (a check says no)."""
    import signal
    inner = _responder(seen, yes_at=0)

    def respond(h, body):
        if len(seen) + 1 == at:
            signal.raise_signal(signal.SIGINT)
            if hold is not None:
                hold.wait(30)
        inner(h, body)
    return respond


def _keyed_run(rig, argv: list, seen: list, at: int = 1, hold=None) -> dict:
    """`halo workflows <argv>` in this process with the stop at request `at`: what it returned and printed, or what
    escaped it; SIGINT's handler as it was before and after."""
    import signal
    import traceback
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    SCENARIOS["crew-try"] = _stop_responder(seen, at, hold)
    before = signal.getsignal(signal.SIGINT)
    got: dict = {"rc": None, "out": "", "err": "", "escaped": ""}
    try:
        got["rc"], got["out"], got["err"] = _cli(cmd_workflows, argv, rig.proj)
    except BaseException as e:  # noqa: BLE001  the base: the Ctrl+C came out of the command
        got["escaped"] = f"{type(e).__name__}: {''.join(traceback.format_exception(e))[-600:]}"
    finally:
        got["handler_after"] = signal.getsignal(signal.SIGINT) is before
        signal.signal(signal.SIGINT, before)
    return got


def _receipts(rig) -> list:
    from halo_harness.agent.sessions import sessions_dir
    out = []
    for p in sessions_dir(rig.proj).rglob("*.jsonl"):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if '"receipt"' in line:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") == "receipt" and row.get("kind") == "workflow":  # a map's own receipts are not the run's
                    out.append(row)
    return out


STOPPED_LAST = "stopped by you · task: not known · verified: none · not a success · exit 1"


@test
def test_a_stop_from_the_keyboard_ends_the_run_as_stopped_with_its_receipt_and_exit_1(ctx: Ctx):
    """Bug fix, the key typed while step 1's call runs, and again (a second run) while step 2's check call runs: the
    run ends as stopped by the runner's own path ("stopped by you during step N"; a cut check call is never read as
    its answer), no later step or check is asked, the receipt is in the session's record (status stopped, the
    end words) and printed, the last line is the end words with exit 1, the command returns 1, nothing escapes it, and
    SIGINT's handler is put back. Wrong builds caught: a KeyboardInterrupt out of the command (3.6.0.32), the run read
    as ran to its end or failed, the stop seen only at the next step (a later call asked), the handler left changed."""
    from tests.helpers.crew_rig import CrewRig
    # at request 1: step 1's call; at request 3: step 2's check call (bug-fix: tester's step 1, coder's step 2, its check)
    for at, step in ((1, 1), (3, 2)):
        with CrewRig() as rig:
            seen: list = []
            got = _keyed_run(rig, ["run", "bug-fix", "Make the basket total apply the discount before tax."], seen, at)
            out = got["out"]
            ctx.check(f"request {at}: nothing escapes the command (no traceback), got {got['escaped'][-600:]!r}",
                      not got["escaped"])
            ctx.check(f"request {at}: exit 1, the last line {STOPPED_LAST!r}, got {got['rc']} {out[-400:]!r}",
                      got["rc"] == 1 and out.rstrip().splitlines()[-1:] == [STOPPED_LAST])
            ctx.check(f"request {at}: the receipt printed says how it ended: stopped by you during step {step}, got "
                      f"{out[:400]!r}", "crew workflow bug-fix · ran on the step runner · stopped by you · task: not known"
                      in out and f"-- stopped by you during step {step}" in out)
            ctx.check(f"request {at}: nothing asked after the stop: {at} model request(s), got {len(seen)}", len(seen) == at)
            rows = _receipts(rig)
            ctx.check(f"request {at}: the session's record holds the receipt: status stopped, the end words, got "
                      f"{rows[-1:]}", len(rows) == 1 and rows[0].get("status") == "stopped"
                      and rows[0].get("words") == "stopped by you · task: not known · verified: none · not a success")
            ctx.check(f"request {at}: SIGINT's handler is put back as it was", got["handler_after"])


@test
def test_a_second_stop_while_it_ends_ends_it_at_once_with_exit_1_and_no_traceback(ctx: Ctx):
    """The key typed again while the stopped run is ending (here: as its receipt is about to be written): the command
    ends at once with exit 1, says in one line that its receipt may not have been written (crew/key_stop.SECOND), prints
    no last line, and nothing escapes it. And the guard alone: the first stop sets the abort it aims at (also when it came
    before there was one), the second raises SecondStop, and the handlers are put back."""
    import signal
    import threading
    from halo_harness.crew import key_stop, runner_session
    from tests.helpers.crew_rig import CrewRig
    real = runner_session._log_receipt

    def pressed_again(*a, **kw):
        signal.raise_signal(signal.SIGINT)
        return real(*a, **kw)
    with CrewRig() as rig:
        seen: list = []
        runner_session._log_receipt = pressed_again
        try:
            got = _keyed_run(rig, ["run", "bug-fix", "Make the basket total apply the discount before tax."], seen)
        finally:
            runner_session._log_receipt = real
        ctx.check(f"nothing escapes the command, got {got['escaped'][-600:]!r}", not got["escaped"])
        ctx.check(f"exit 1, one line naming the second stop, no last line, got {got['rc']} {got['err'][-300:]!r} "
                  f"{got['out'][-300:]!r}", got["rc"] == 1 and key_stop.SECOND in got["err"]
                  and "· exit " not in got["out"])
        ctx.check(f"the receipt was not written (the line says it may not have been), got {_receipts(rig)}",
                  _receipts(rig) == [])
        ctx.check("SIGINT's handler is put back as it was", got["handler_after"])
    before = signal.getsignal(signal.SIGINT)
    ab, later = threading.Event(), threading.Event()
    raised = ""
    try:
        with key_stop.Guard() as g:
            signal.raise_signal(signal.SIGINT)
            g.aim(ab)
            try:
                signal.raise_signal(signal.SIGINT)
            except key_stop.SecondStop:
                raised = "SecondStop"
        with key_stop.Guard() as g:
            g.aim(later)
            signal.raise_signal(signal.SIGINT)
    except BaseException as e:  # noqa: BLE001
        raised = f"escaped: {type(e).__name__}"
    finally:
        after = signal.getsignal(signal.SIGINT)
        signal.signal(signal.SIGINT, before)
    ctx.check(f"a stop before there was an abort sets it when it is aimed; the second raises SecondStop, got {ab.is_set()} "
              f"{raised!r}", ab.is_set() and raised == "SecondStop")
    ctx.check("a first stop sets the abort it aims at", later.is_set())
    ctx.check("the handlers are put back", after is before)


@test
def test_a_stop_from_the_keyboard_stops_a_try_it_run_by_its_own_stop(ctx: Ctx):
    """`halo workflows try`: the key typed while its throwaway run's first call runs stops the run the way Studio's Stop
    does (crew/trial.py stop): its process ended, its throwaway copy dropped, its record stopped; the command prints
    "Try it stopped" and the end words (stopped by you · task: not known · ... · not a success) and returns 1. On
    3.6.0.32 it said "cut short" and left the run going."""
    import threading
    from halo_harness.crew import trial
    from tests.helpers.crew_rig import CrewRig
    real_stop, stopped = trial.stop, threading.Event()

    def stop(*a, **kw):  # the run's first call is held open until the key's Stop came (on Linux a signal raised on
        stopped.set()    # another thread reaches the main thread only after its sleep: the run must not end first)
        return real_stop(*a, **kw)
    with CrewRig() as rig:
        seen: list = []
        trial.stop = stop
        try:
            got = _keyed_run(rig, ["try", "bug-fix", "Make the basket total apply the discount before tax."], seen,
                             hold=stopped)
        finally:
            trial.stop = real_stop
            stopped.set()
            with trial._LOCK:
                left = list(trial.RUNNING.values())
            for proc, _rec in left:  # the base left it going: ended here by its handle
                trial.stop(str(_rec.get("id")), None)
                proc.wait(30)
        out = got["out"]
        ctx.check(f"nothing escapes the command, got {got['escaped'][-600:]!r}", not got["escaped"])
        ctx.check(f"exit 1, 'Try it stopped' and the end words, got {got['rc']} {out[-500:]!r}",
                  got["rc"] == 1 and out.startswith("Trying bug-fix") and "\nTry it stopped: bug-fix" in out
                  and "stopped by you · task: not known · verified: none · not a success" in out)
        recs = [json.loads(p.read_text(encoding="utf-8")) for p in (rig.state / "crew" / ".try").glob("*.json")]
        ctx.check(f"its record is stopped, its copy gone, nothing of it running, got {[(r.get('state'), r.get('where')) for r in recs]} {left}",
                  len(recs) == 1 and recs[0].get("state") == "stopped" and recs[0].get("where")
                  and not Path(recs[0]["where"]).exists() and not left)
        ctx.check("SIGINT's handler is put back as it was", got["handler_after"])


@test
def test_hold_before_on_the_command_line_asks_on_a_terminal_and_without_one_does_not_start(ctx: Ctx):
    """P11 (3.6.0.37): `halo workflows run <name> "<task>" --hold-before N`. With no terminal (stdin or stdout not a
    terminal) the run does not start: its line, exit 1, no model request. On a terminal the question is asked before
    step N: n stops the run (exit 1, step N never asked), y goes on. A step 1 or a step that is not there is an error
    before anything runs. Red on v3.6.0.36: --hold-before is an unknown option."""
    import io
    from halo_harness import workflows_cli
    from tests.helpers.crew_rig import CrewRig
    steps = _steps_of("test-first")
    two = steps[1]["name"]
    task = "Make the basket total apply the discount before tax."
    saved = (workflows_cli._terminal, sys.stdin)  # noqa: SLF001

    def run(rig, argv, typed=None, yes_at=1):
        from tests.helpers.mock_openai import SCENARIOS
        from tests.test_crew_own_copy import _cli
        seen: list = []
        SCENARIOS["crew-try"] = _responder(seen, yes_at)
        workflows_cli._terminal = (lambda: typed is not None)  # noqa: SLF001
        sys.stdin = io.StringIO(typed or "")
        try:
            rc, out, err = _cli(workflows_cli.cmd_workflows, ["run", "test-first", task, *argv], rig.proj)
        finally:
            workflows_cli._terminal, sys.stdin = saved  # noqa: SLF001
        return rc, out, err, seen

    with CrewRig() as rig:
        rc, out, err, seen = run(rig, ["--hold-before", "2"])
        line = f"test-first did not start: step 2 ({two}) waits for you, and this run has no one to ask (no terminal)"
        ctx.check(f"no terminal: did not start, exit 1, no model request, got {rc} {len(seen)}\n{out[-600:]}\n{err[-300:]}",
                  rc == 1 and seen == [] and line in out)
        for bad, why in (("1", "step 1 cannot hold"), ("4", "there is no step 4")):
            rc, out, err, seen = run(rig, ["--hold-before", bad], typed="y\n")
            ctx.check(f"--hold-before {bad}: an error before anything runs, got {rc} {err.strip()[-200:]!r}",
                      rc == 1 and seen == [] and f"halo workflows run: --hold-before: {why}: a hold is before one of steps "
                      f"2 to {len(steps)}" in err)
        rc, out, err, seen = run(rig, ["--hold-before", "2"], typed="n\n")
        ctx.check(f"a terminal, n: the question, then stopped before step 2 (one request: step 1), exit 1, got {rc} "
                  f"{_asked(seen)}\n{out[-700:]}",
                  rc == 1 and len(seen) == 1 and f"Step 2 ({two}) waits for you. Go on? [y/N] " in out
                  and f"stopped while waiting before step 2 ({two})" in out)
        rc, out, err, seen = run(rig, ["--hold-before", "2"], typed="y\n")
        ctx.check(f"a terminal, y: it goes on and runs to its end, got {rc} {_asked(seen)}\n{out[-500:]}",
                  rc == 0 and f"Step 2 ({two}) waits for you. Go on? [y/N] " in out and len(_asked(seen)) == 5)


@test
def test_studios_hold_rides_the_sessions_argv_to_the_run(ctx: Ctx):
    """P11: Studio's Run it gives the hold on the session's command line (`--workflow-hold-before=N`, crew_flow_api
    run_argv); the session's pump hands it to the run with Studio's way of asking (the run's own row). A bad step is
    refused before a session starts (crew_flow_api.hold_of). With no hold the argv is as before."""
    from types import SimpleNamespace
    from halo_harness import cli
    from halo_harness.crew import flow_door, flow_run, runner_hold as H
    from halo_harness.studio.crew_flow_api import hold_of, run_argv
    from halo_harness.tools import workflow as W
    ctx.check("no hold: the argv of 3.6.0.36", run_argv(FLOW, "t") == ("--run-workflow", FLOW, "--workflow-task=t"))
    ns, _rest = cli._build_parser().parse_known_args(["--headless", *run_argv(FLOW, "t", (), 2)])  # noqa: SLF001
    ctx.check(f"a hold rides the argv, got {ns.workflow_hold_before!r}", ns.workflow_hold_before == 2)
    wf = {"steps": [{"name": "a"}, {"name": "b"}, {"name": "c"}]}
    for given, want in ((None, (0, "")), (0, (0, "")), (2, (2, "")), (3, (3, "")),
                        (1, (0, "step 1 cannot hold: a hold is before one of steps 2 to 3")),
                        (4, (0, "there is no step 4: a hold is before one of steps 2 to 3")),
                        ("2", (0, "the step to wait before is a number")), (True, (0, "the step to wait before is a number"))):
        ctx.check(f"hold_of({given!r}) -> {want}, got {hold_of(given, wf)}", hold_of(given, wf) == want)
    got: dict = {}
    saved = (flow_door.run, W._for_run)  # noqa: SLF001
    flow_door.run = lambda *a, **k: (got.update(k), ("done", False))[1]
    W._for_run = lambda *a, **k: None  # noqa: SLF001
    try:
        busy = SimpleNamespace(set=lambda: None)
        session = SimpleNamespace(agent_runtime=object(), abort=SimpleNamespace(clear=lambda: None), _busy=busy, cwd=None,
                                  status_event=lambda: None, _end_busy_period=lambda: None)
        flow_run.pump(session, {"name": FLOW, "task": "t", "hold": 2}, lambda e: None)
        ctx.check(f"the pump hands the hold to the run, asked on the run's row, got {got}",
                  got.get("hold") == 2 and got.get("ask") == H.ROW)
        got.clear()
        flow_run.pump(session, {"name": FLOW, "task": "t"}, lambda e: None)
        ctx.check(f"no hold: none, no way to ask, got {got}", not got.get("hold") and got.get("ask") is None)
    finally:
        flow_door.run, W._for_run = saved  # noqa: SLF001


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
