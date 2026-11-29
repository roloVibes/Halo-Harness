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

SHAPES = {"test-first": 8, "bug-fix": 8, "idea-check": 2}  # the most steps and checks of each (agent calls, counted below)


def _said(msg) -> str:
    c = (msg or {}).get("content")
    if isinstance(c, list):
        return "\n".join(str(p.get("text") or "") for p in c if isinstance(p, dict))
    return str(c or "")


def _responder(seen: list, yes_at: int):
    """Every request recorded as (system text, its last user text, model); a check says yes from check `yes_at` on (0: never)."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step
    n = [0]

    def respond(h, body):
        msgs = (body or {}).get("messages") or []
        system = "\n".join(_said(m) for m in msgs if m.get("role") == "system")
        users = [_said(m) for m in msgs if m.get("role") == "user"]
        ask = users[-1] if users else ""
        seen.append((system, ask, (body or {}).get("model")))
        if 'A check after the step "' in ask:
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


def _shape_run(rig, name: str, yes_at: int) -> "tuple[int, str, list]":
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_own_copy import _cli
    seen: list = []
    SCENARIOS["crew-try"] = _responder(seen, yes_at)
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
def test_test_first_and_bug_fix_run_in_order_their_check_answered_by_the_coder(ctx: Ctx):
    """Test first and Bug fix (ruling 2): the steps in order, each agent asked what its step says; the check, asked of the
    coder, says no then yes: the loop ends at that round and the receipt names the coder; a check that never says yes
    stops after 3 rounds with its plain line, and the tester's step (when: always) still runs; the worst case counted."""
    from tests.helpers.crew_rig import CrewRig
    for name, (one, two, three) in (("test-first", ("coder", "coder", "tester")), ("bug-fix", ("tester", "coder", "tester"))):
        steps = _steps_of(name)
        s = [f'step {i} "{st["name"]}"' for i, st in enumerate(steps, 1)]
        with CrewRig() as rig:
            rc, out, seen = _shape_run(rig, name, yes_at=2)
            got = _asked(seen)
            want = [(one, s[0]), (two, s[1]), (two, "check"), (two, s[1]), (two, "check"), (three, s[2])]
            ctx.check(f"{name}: the steps in order, the check asked of {two} (no, then yes), got {got}\n{out[-800:]}", got == want)
            for (_sys, ask, _m), (_who_, what) in zip(seen, got):
                if what.startswith("step "):
                    st = steps[int(what.split()[1]) - 1]
                    ctx.check(f"{name}: {what} is asked what it says (gets, hands), got {ask[:400]!r}",
                              f"Hand on {st['hands']}: end your reply with it, plainly." in ask and (st["gets"] in ask))
            ctx.check(f"{name}: round 2 is told the check said no, got {seen[3][1][:500] if len(seen) > 3 else seen!r}",
                      len(seen) > 3 and f'Round 2: after the last round the check "{steps[1]["repeat"]["until"]}" said no.' in seen[3][1])
            ctx.check(f"{name}: a success (exit 0), the loop ended at round 2 and the receipt names who answered, got {rc} {out[:900]!r}",
                      rc == 0 and f"2 round(s), {two} said yes to the check after round 2" in out
                      and f"step 3 {steps[2]['name']}: ran to its end · {three}" in out)
        with CrewRig() as rig:
            rc, out, seen = _shape_run(rig, name, yes_at=0)
            got = _asked(seen)
            ctx.check(f"{name}: a check that never says yes stops after 3 rounds with its line, the tester after it; "
                      f"the run ran to its end, its task not met: exit 2 (package R), got {rc} {got}\n{out[:900]}",
                      rc == 2 and [w for _a, w in got].count("check") == 3 and got[-1] == (three, s[2])
                      and f'3 round(s), at most 3 times: {two} never said yes to the check ("{steps[1]["repeat"]["until"]}")' in out
                      and f"step 3 {steps[2]['name']}: ran to its end · {three}" in out
                      and "ran to its end · task: not met · verified: self-reported · not a success" in out)
            ctx.check(f"{name}: its worst case is {SHAPES[name]} agent calls, counted from the run: {len(seen)}", len(seen) == SHAPES[name])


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
                  and got.source == "consent" and used == 1 and mode == "acceptEdits")
        d, got, _m, _u = case("acceptEdits", "auto", "Bash", echo, print_mode=False)
        ctx.check(f"lifted in a session that would show the ask (not print mode) too, got {d.action} -> {got.action}",
                  d.action == "ask" and got.action == "allow")
        d, got, mode, used = case("default", "default", "Bash", echo)
        ctx.check(f"lifted in a session whose own mode asks (default; the repair after the coordinator's run), got "
                  f"{d.action}/{d.mode_ask} -> {got.action}; the child's mode stays {mode}",
                  d.mode_ask and got.action == "allow" and used == 1 and mode == "default")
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

if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
