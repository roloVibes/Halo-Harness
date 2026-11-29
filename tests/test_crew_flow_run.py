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


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
