"""tests.test_crew_flow_api -- Halo 3.6.0.0 R2: the Workflows tab's routes (studio/crew_flow_api.py), Try it for a
workflow (crew/trial_flow.py, crew/try_flow.py) on the repo's fake provider, and a session's Workflow tool running a
crew workflow by name (crew/flow_door.py):

1. GET crew/workflows (yours tagged with the maps they are on, the starters); POST / PUT / GET / DELETE a workflow;
   a starter is copied, never saved over; a workflow on a map is not deleted (409 names the map); 422 with the lines;
2. the cost band before a run (POST crew/workflow-cost, the form as it stands): low / high from the catalog prices, the
   repeat counted, an Auto agent "unknown until the first run", the agents a step names that do not exist, what it writes;
3. Try it: the band in the record first; a real run in a throwaway worktree, each step's result, the agents that ran,
   the check's rounds (yes on round 2), the copy gone after; an unseen end is an Attention row opening the Workflows tab;
   Stop ends a run whose agent waits on its model (the running step stopped, the next not run);
4. a step naming an agent that does not exist: 422 before any run;
5. the Workflow tool: a crew workflow's name runs on the step runner (each agent spawned as a child by its name), the
   receipt line says so; a square's name still goes to the squares.
Run: python -m tests.test_crew_flow_api
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.crew_rig import CrewRig  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _agent(name: str, model: str) -> dict:
    return {"format": "agent/1", "name": name, "does": f"{name} does its part.", "model": model, "uses": ["read"], "careful": "ask-changes"}


def _wf(name="ship", maker="maker", checker="checker") -> dict:
    return {"format": "workflow/1", "name": name, "for": "Make the change, then check it.", "steps": [
        {"name": "Make", "agents": [maker], "gets": "the task", "hands": "the diff"},
        {"name": "Check", "agents": [checker], "gets": "the diff", "hands": "failures", "repeat": {"until": "the tests pass", "max": 3}}]}


def _save(rig, kind, raw):
    from halo_harness.crew import store
    store.write_text(store.path_for(kind, raw["name"], state_dir=rig.state), store.dump(raw))


def _wait(rig, tid: str, timeout: float = 120) -> dict:
    end, rec = time.time() + timeout, {}
    while time.time() < end:
        rec = rig.api("GET", f"crew/try/{tid}")[1].get("try") or {}
        if rec.get("state") not in ("running", "stopping"):
            return rec
        time.sleep(0.3)
    return rec


@test
def test_the_routes(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        st, r = rig.api("POST", "crew/workflow/ship", {"workflow": _wf()})
        ctx.check(f"a new workflow, got {st} {r.get('error')}", st == 200 and r["path"].endswith("ship.yaml"))
        ctx.check("the same name again: 409", rig.api("POST", "crew/workflow/ship", {"workflow": _wf()})[0] == 409)
        bad = {**_wf(), "steps": [{"name": "x", "agents": ["maker"], "repeat": {"until": "y", "max": 20}}]}
        st, r = rig.api("PUT", "crew/workflow/ship", {"workflow": bad})
        ctx.check(f"422 with the problem line, got {st} {r.get('error')!r}", st == 422 and "repeat" in r["error"])
        ctx.check("a starter is not saved over: 409", rig.api("PUT", "crew/workflow/review", {"workflow": {**_wf(), "name": "review"}})[0] == 409)
        st, r = rig.api("GET", "crew/workflows")
        ctx.check(f"yours, then the eight that ship with Halo (3.6.0.32: test-first, bug-fix, idea-check too), got "
                  f"{[w['name'] for w in r['workflows']]} {sorted(w['name'] for w in r['starters'])}",
                  [w["name"] for w in r["workflows"]] == ["ship"] and sorted(w["name"] for w in r["starters"]) ==
                  ["bug-fix", "code", "idea-check", "media", "plan", "research", "review", "test-first"])
        rows = {w["name"]: w for w in r["starters"]}
        ctx.check(f"each new one's row: its two sentences whole, its steps, no problem, got {[(n, rows.get(n)) for n in ('test-first', 'bug-fix', 'idea-check')]}",
                  all(rows.get(n, {}).get("for", "").count(". ") == 1 and rows[n]["for"].endswith(".") and not rows[n]["problems"]
                      and len(rows[n]["steps"]) == k for n, k in (("test-first", 3), ("bug-fix", 3), ("idea-check", 2))))
        ctx.check(f"3.6.0.32 W ruling 5: code no longer says its own copy, got {rows.get('code')}",
                  "own copy" not in rows.get("code", {}).get("for", "x own copy") and "own_copy" not in rows.get("code", {}))
        ctx.check("not on a map yet", r["workflows"][0]["maps"] == [])
        _save(rig, "map", {"format": "map/1", "name": "everyday", "boxes": [{"id": "s", "workflow": "ship"}], "lines": [{"from": "main", "to": "s", "when": "always"}]})
        st, r = rig.api("GET", "crew/workflow/ship")
        ctx.check(f"its record: the map it is on, the agents it names that do not exist, got {st} {r.get('maps')} {r.get('missing')}",
                  st == 200 and r["maps"] == ["everyday"] and r["missing"] == ["maker", "checker"] and r["writable"])
        st, r = rig.api("DELETE", "crew/workflow/ship")
        ctx.check(f"on a map: not deleted, the map named, got {st} {r.get('error')!r}", st == 409 and "everyday" in r["error"])
        (rig.state / "crew" / "maps" / "everyday.yaml").unlink()
        ctx.check("off the map: deleted", rig.api("DELETE", "crew/workflow/ship")[0] == 200 and rig.api("GET", "crew/workflow/ship")[0] == 404)
        ctx.check("without the owner's proof: 403", rig.api("POST", "crew/workflow/x", {"workflow": _wf("x")}, owner=False)[0] == 403)


PACK_SAYS = "From the pack doc-review: read-only here. Copy makes it yours."


@test
def test_a_packs_workflow_and_agent_are_read_only(ctx: Ctx):
    """3.6.0.6 P: a pack's item is the pack's (scope `pack`, not writable); a write or a delete of its name is refused
    with the one sentence and writes nothing -- never a file of his under the pack's name; Copy (`store.own_copy`)
    still makes it his."""
    with CrewRig() as rig:
        rig.with_pack().studio()
        wf, ag = "doc-review--review-docs", "doc-review--reviewer"
        st, r = rig.api("GET", f"crew/workflow/{wf}")
        ctx.check(f"the pack's workflow reads as the pack's, not writable, got {st} {r.get('scope')} {r.get('writable')}",
                  st == 200 and r.get("scope") == "pack" and r.get("writable") is False)
        st, r = rig.api("GET", f"crew/agent/{ag}")
        ctx.check(f"the pack's agent reads as the pack's, not writable, got {st} {r.get('scope')} {r.get('writable')}",
                  st == 200 and r.get("scope") == "pack" and r.get("writable") is False)
        body = rig.api("GET", f"crew/workflow/{wf}")[1].get("workflow") or {}
        abody = rig.api("GET", f"crew/agent/{ag}")[1].get("agent") or {}
        for method, path, payload in (("PUT", f"crew/workflow/{wf}", {"workflow": body}), ("POST", f"crew/workflow/{wf}", {"workflow": body}),
                                      ("DELETE", f"crew/workflow/{wf}", None), ("PUT", f"crew/agent/{ag}", {"agent": abody}),
                                      ("POST", f"crew/agent/{ag}", {"agent": abody}), ("DELETE", f"crew/agent/{ag}", None)):
            st, r = rig.api(method, path, payload)
            ctx.check(f"{method} {path}: refused with the sentence, got {st} {r.get('error')!r}", st == 409 and r.get("error") == PACK_SAYS)
        mine = [p.name for d in ("workflows", "agents") for p in (rig.state / "crew" / d).glob("*.yaml")] if (rig.state / "crew").exists() else []
        ctx.check(f"no file of his under the pack's name, got {mine}", not any("--" in n for n in mine))
        from halo_harness.crew import store
        path, new = store.own_copy("workflow", wf, state_dir=rig.state, cwd=rig.proj)
        ctx.check(f"Copy makes it his (my-review-docs), got {new}", new == "my-review-docs" and path.exists())


@test
def test_the_cost_band(ctx: Ctx):
    from halo_harness.crew import flow_cost
    priced = {"maker": {"model": "m1"}, "checker": {"model": "m2"}, "auto-one": {"model": "auto"}}
    import halo_harness.crew.trial as T
    saved = T.estimate
    T.estimate = lambda raw, state_dir=None: {"usd": {"m1": 0.02, "m2": 0.01}.get(raw.get("model")), "line": ""}
    try:
        got = flow_cost.band(_wf(), priced.get)
        ctx.check(f"low: each always step once at half a task; high: each round + its check, got {got}",
                  got["low"] == 0.015 and got["high"] == round(0.02 + 0.01 * 3 + 0.01 * 3, 4) and got["line"] == "about $0.01 to $0.08 a run")
        got = flow_cost.band(_wf(checker="auto-one"), priced.get)
        ctx.check(f"an Auto agent: unknown until the first run, got {got['line']!r}",
                  got["unknown"] == ["auto-one"] and "unknown until the first run: Auto picks the model (auto-one)" in got["line"])
        got = flow_cost.band({**_wf(), "max_usd": 0.05}, priced.get)
        ctx.check(f"a workflow's own cap holds the high end and is said, got {got['line']!r}", got["high"] == 0.05 and got["line"].endswith("it stops at $0.05 a run"))
    finally:
        T.estimate = saved
    # P8: a check asked of another agent (`repeat.by`) is priced as that agent's call, and that agent is in the list of
    # what the workflow writes and of the agents a run's consent and its ticks cover
    from halo_harness.crew import run_consent
    from halo_harness.studio.crew_flow_api import asks_of
    by = {**_wf(), "steps": [{**_wf()["steps"][0], "repeat": {"until": "it holds", "max": 2, "by": "checker"}}]}
    T.estimate = lambda raw, state_dir=None: {"usd": {"m1": 0.02, "m2": 0.01}.get(raw.get("model")), "line": ""}
    try:
        got = flow_cost.band(by, priced.get)
        ctx.check(f"high: each round of the maker + each check by the checker, got {got}", got["high"] == round(0.02 * 2 + 0.01 * 2, 4))
        got = flow_cost.band({**by, "steps": [{**by["steps"][0], "repeat": {**by["steps"][0]["repeat"], "by": "auto-one"}}]}, priced.get)
        ctx.check(f"a checker on Auto: unknown, named, got {got['line']!r}", got["unknown"] == ["auto-one"])
    finally:
        T.estimate = saved
    files = {"maker": {**_agent("maker", "auto"), "uses": ["read"]},
             "checker": {**_agent("checker", "auto"), "uses": ["read", "bash"], "careful": "ask-commands"}}
    ctx.check(f"Run it's tick names the checker, got {asks_of(by, files.get)}", asks_of(by, files.get) == ["checker"])
    ctx.check(f"consent may name the checker, got {run_consent.problems(['checker'], by, files)}",
              run_consent.problems(["checker"], by, files) == [])
    ctx.check(f"the line before the run names the checker's asks, got {run_consent.asking(by, files, 'default', [])}",
              run_consent.asking(by, files, "default", []) == ["maker", "checker"])
    ctx.check(f"what it writes names the checker, got {flow_cost.writes(by, files.get)}",
              "checker (" in " ".join(flow_cost.writes(by, files.get)))
    with CrewRig() as rig:
        rig.studio()
        _save(rig, "agent", {**_agent("maker", "auto"), "uses": ["read", "edit"]})
        st, r = rig.api("POST", "crew/workflow-cost", {"workflow": by})
        ctx.check(f"a checker that is no agent yet is missing, got {st} {r.get('missing')}", st == 200 and r["missing"] == ["checker"])
        st, r = rig.api("POST", "crew/workflow-cost", {"workflow": _wf()})
        ctx.check(f"the form's band, the missing agent, what it writes, got {st} {r}", st == 200 and r["missing"] == ["checker"]
                  and r["writes"][0] == "Save writes ~/.halo/crew/workflows/ship.yaml (nothing else)."
                  and "maker (Change files)" in r["writes"][1] and "checker (not an agent yet)" in r["writes"][1])


def _checker(state: dict):
    """The checker's model: a step's turn says what failed; the check says no once, then yes."""
    from tests.helpers.mock_openai import _finish
    from tests.helpers.session_rig import text_step

    def scn(handler, body):
        last = str(((body or {}).get("messages") or [{}])[-1].get("content") or "")
        if "A check after the step" in last:
            state["checks"] += 1
            return _finish(handler, text_step("yes: all 4 pass" if state["checks"] >= 2 else "no: 1 test fails"))
        _finish(handler, text_step("ran the tests: see above"))
    return scn


@test
def test_try_it_on_a_workflow(ctx: Ctx):
    from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
    from tests.helpers.session_rig import text_step
    state = {"checks": 0}
    SCENARIOS["flow-make"] = ScriptedTurns([text_step("the diff: basket.py +2 -1")])
    SCENARIOS["flow-check"] = _checker(state)
    try:
        with CrewRig() as rig:
            rig.studio()
            _save(rig, "agent", _agent("maker", "or:mock/flow-make"))
            _save(rig, "agent", _agent("checker", "or:mock/flow-check"))
            st, r = rig.api("POST", "crew/try", {"kind": "workflow", "body": _wf(), "request": "fix the basket"})
            ctx.check(f"it starts with the band said first, got {st} {r.get('try', {}).get('estimate')}",
                      st == 200 and r["try"]["kind"] == "workflow" and r["try"]["estimate"]["line"].startswith("unknown until the first run"))
            rec = _wait(rig, r["try"]["id"])
            steps = rec.get("steps") or []
            ctx.check(f"done, got {rec.get('state')} {rec.get('line')!r} {rec.get('error')!r}", rec.get("state") == "done")
            ctx.check(f"each step's result and the agent that ran, got {[(s['name'], s['state'], [a['name'] for a in s['agents']]) for s in steps]}",
                      [(s["name"], s["state"]) for s in steps] == [("Make", "done"), ("Check", "done")]
                      and steps[0]["agents"][0]["text"] == "the diff: basket.py +2 -1")
            ctx.check(f"the check said no, then yes: two rounds, got {steps[1].get('rounds')} {steps[1].get('stop')!r} {rec.get('checks')}",
                      steps[1]["rounds"] == 2 and steps[1]["stop"] == 'checker said yes to the check after round 2 ("the tests pass")' and len(rec["checks"]) == 2)
            ctx.check(f"where it ran, got {rec.get('where')!r}", rec.get("where", "").startswith("a throwaway copy of shop"))
            ctx.check(f"package R: the record says the three things apart, got {[rec.get(k) for k in ('flow_state', 'outcome', 'verification', 'success')]} "
                      f"{[(s.get('outcome'), s.get('verification'), s.get('commands')) for s in steps]}",
                      (rec.get("flow_state"), rec.get("outcome"), rec.get("verification"), rec.get("success")) == ("done", "met", "self-reported", True)
                      and [(s.get("outcome"), s.get("verification")) for s in steps] == [("no check", "none"), ("met", "self-reported")])
            trees = subprocess.run(["git", "worktree", "list"], cwd=str(rig.proj), capture_output=True, text=True).stdout.strip().splitlines()
            ctx.check(f"the copy is gone, got {trees}", len(trees) == 1)
            time.sleep(1.2)
            rows = [x for x in rig.api("GET", "live/attention")[1]["rows"] if x["kind"] == "crew_try"]
            ctx.check(f"unseen: an Attention row naming the workflow, got {[x['what'] for x in rows]}",
                      len(rows) == 1 and rows[0]["what"].startswith("Try it finished: workflow ship"))
            _st, got = rig.api("POST", "live/attention/answer", {"id": rows[0]["id"], "key": "o"})
            ctx.check(f"open lands on the Workflows tab, got {got.get('open')}",
                      got.get("open") == {"section": "agents", "view": "workflows", "agent": "ship", "try": rec["id"]})
            bad = _wf(checker="nobody-here")
            st, r = rig.api("POST", "crew/try", {"kind": "workflow", "body": bad, "request": "x"})
            ctx.check(f"an agent that does not exist: 422 before any run, got {st} {r.get('error')!r}", st == 422 and "nobody-here" in r["error"])
    finally:
        SCENARIOS.pop("flow-make", None)
        SCENARIOS.pop("flow-check", None)


@test
def test_the_workflow_tool_runs_a_crew_workflow(ctx: Ctx):
    from tests.helpers.workflow_fakes import FakeRuntime, child_row, run_tool
    from types import SimpleNamespace
    with CrewRig() as rig:
        _save(rig, "agent", _agent("maker", "auto"))
        _save(rig, "agent", _agent("checker", "auto"))
        _save(rig, "workflow", _wf())
        rt = FakeRuntime(rig.proj)
        spawned: list = []

        def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None):
            spawned.append((tool_input["subagent_type"], sorted(getattr(runtime, "agents", {}) or {})))
            child = child_row(rt, f"a{len(spawned)}", cost_usd=0.002)
            if on_child:
                on_child(child)
            yes = tool_input["prompt"].startswith("A check")
            return [], SimpleNamespace(content="<task_result task_id=\"x\">\nyes, they pass\n</task_result>" if yes else "done it", is_error=False)
        res = run_tool(rt, {"task": "fix the basket", "name": "ship"}, spawn=spawn)
        ctx.check(f"each agent spawned as a child by its name, with its crew spec, got {spawned}",
                  [s[0] for s in spawned] == ["maker", "checker", "checker"] and "maker" in spawned[0][1] and "checker" in spawned[1][1])
        ctx.check(f"the receipt line says the step runner ran it, got {res.content.splitlines()[0]!r}",
                  res.content.startswith("crew workflow ship · ran on the step runner · ran to its end · task: met · verified: self-reported · a success") and not res.is_error)
        ctx.check("the receipt has a line per step", "step 2 Check: ran to its end · checker · 1 round(s), checker said yes to the check after round 1" in res.content)
        rec = rt.parent.log.receipts()
        ctx.check(f"a receipt node in the log (engine steps), got {[(r.get('square'), r.get('engine')) for r in rec]}",
                  [(r.get("square"), r.get("engine")) for r in rec] == [("ship", "steps")])
        rows = {aid: row for _k, aid, row in rt.frames}
        ctx.check("each child is drawn as the workflow's on Live", rows.get("a1", {}).get("square", {}).get("name") == "ship")
        from halo_harness.crew.flow_door import named
        ctx.check("a starter's name is not a crew workflow here (the squares keep it)", named("review", rig.proj) is None)


@test
def test_run_its_consent_fields_and_the_routes_list(ctx: Ctx):
    """Package R ruling 6, Studio's door: GET crew/run-asks/<name> names the workflow's agents that ask before commands
    (the form's ticks, all off); POST crew/run takes `allow_commands` and passes exactly that list to the session it
    starts (its argv), nothing when none is ticked; a name not of the workflow, or one with no command tool, is a 422
    before any session starts; the session's pump hands the list to the run as its consent (crew/flow_run.pump).
    Wrong builds caught: a tick for an agent that does not ask, consent sent when nothing was ticked, a bad name run."""
    from types import SimpleNamespace
    from halo_harness.crew import flow_run
    from halo_harness.studio import sessions_new_api as N
    from halo_harness.tools import workflow as W
    from tests.helpers.workflow_fakes import FakeRuntime, child_row
    with CrewRig() as rig:
        rig.studio()
        _save(rig, "agent", {**_agent("maker", "auto"), "uses": ["read", "bash"], "careful": "ask-commands"})
        _save(rig, "agent", {**_agent("checker", "auto"), "uses": ["read", "bash"], "careful": "own"})
        _save(rig, "agent", {**_agent("looker", "auto"), "uses": ["read"]})
        _save(rig, "workflow", {**_wf(), "steps": _wf()["steps"] + [{"name": "Look", "agents": ["looker"], "gets": "x", "hands": "y"}]})
        st, r = rig.api("GET", "crew/run-asks/ship")
        ctx.check(f"a home at default: maker asks before commands, and so does checker (careful own, but an agent never "
                  f"runs in a wider mode than its session: the line before the run says its asks are refused); looker "
                  f"has no command tool: {st} {r}", st == 200 and r.get("asks") == ["maker", "checker"])
        import json as _json
        cfg_file = rig.state / "config.json"
        before = cfg_file.read_text(encoding="utf-8")
        for mode, want in (("auto", ["maker"]), ("acceptEdits", ["maker", "checker"]), ("plan", [])):
            cfg_file.write_text(_json.dumps({**_json.loads(before), "permission_mode": mode}), encoding="utf-8")
            st, r = rig.api("GET", "crew/run-asks/ship")
            ctx.check(f"a home at {mode}: the ticks are {want} (who the run itself says asks there), got {st} {r}",
                      st == 200 and r.get("asks") == want)
        cfg_file.write_text(before, encoding="utf-8")
        started: list = []
        real = N.start
        N.start = lambda req, cwd, model, extra=(): (started.append(tuple(extra)), (202, {"session_id": "s" * 32, "cwd": str(cwd)}))[1]
        try:
            for allow, code in ((["maker"], 202), ([], 202), (["nobody"], 422), (["looker"], 422)):
                st, r = rig.api("POST", "crew/run", {"name": "ship", "task": "fix it", "allow_commands": allow})
                ctx.check(f"allow {allow}: {code}, got {st} {r.get('error')!r}", st == code)
        finally:
            N.start = real
        ctx.check(f"the session's argv carries exactly the ticked list, got {started}",
                  started == [("--run-workflow", "ship", "--workflow-task=fix it", "--workflow-allow-commands=maker"),
                              ("--run-workflow", "ship", "--workflow-task=fix it")])
        rt = FakeRuntime(rig.proj)
        held: list = []

        def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None):
            child = child_row(rt, f"a{len(held) + 1}", cost_usd=0.001)
            if on_child:
                on_child(child)
            held.append((tool_input["subagent_type"], getattr(getattr(child, "_run_consent", None), "agent", None)))
            return [], SimpleNamespace(content="yes" if tool_input["prompt"].startswith("A check") else "done", is_error=False)
        rt.parent.abort = SimpleNamespace(clear=lambda: None, is_set=lambda: False)
        sess = SimpleNamespace(agent_runtime=rt, abort=rt.parent.abort, cwd=rig.proj, _busy=SimpleNamespace(set=lambda: None),
                               status_event=lambda: {"type": "status"}, _end_busy_period=lambda: None)
        said: list = []
        old, W.SPAWN = W.SPAWN, spawn
        try:
            flow_run.pump(sess, {"name": "ship", "task": "fix it", "allow": ["maker"]}, said.append)
        finally:
            W.SPAWN = old
        ctx.check(f"the pump's run: maker's child holds the grant, no other: {held}",
                  ("maker", "maker") in held and all(g is None for n, g in held if n != "maker"))
        lines = [str((getattr(e, "data", None) or {}).get("text")) for e in said if getattr(e, "kind", "") == "notification"]
        ctx.check(f"the line before step 1 is a notification first, got {lines[:1]}",
                  lines and lines[0].startswith("Consent for this run: maker may run commands without asking."))
        # R-N3: the session's own --workflow-allow-commands checks the names as `halo workflows run` does: a name not of
        # the workflow, or one with no command tool -- the run does not start, one plain line (red on c2c24a75: it ran)
        for allow, want in ((["nobody"], "workflow ship did not run: --workflow-allow-commands: nobody is not an agent of the workflow ship"),
                            (["looker"], "workflow ship did not run: --workflow-allow-commands: looker has no command tool"),
                            # R2-S2: the option given with no name (the session's argv `--workflow-allow-commands=` or
                            # " , ": run_consent.given -> []) is an error too; red on 011a2f82: it ran with no consent
                            ([], "workflow ship did not run: --workflow-allow-commands: it names no agent (name them, "
                                 "comma-separated: --workflow-allow-commands coder,tester)")):
            held.clear()
            said = []
            old, W.SPAWN = W.SPAWN, spawn
            try:
                flow_run.pump(sess, {"name": "ship", "task": "fix it", "allow": allow}, said.append)
            finally:
                W.SPAWN = old
            lines = [(str((getattr(e, "data", None) or {}).get("text")), (getattr(e, "data", None) or {}).get("level"))
                     for e in said if getattr(e, "kind", "") == "notification"]
            ctx.check(f"the session's {allow}: one error line, nothing ran; got {lines} {held}",
                      held == [] and len(lines) == 1 and lines[0][0].startswith(want) and lines[0][1] == "error")
        from halo_harness.crew.run_consent import given
        ctx.check("the session's option as given: absent None, empty or only separators [], names kept",
                  given(None) is None and given("") == [] and given(" , ") == [] and given("maker, b") == ["maker", "b"])


@test
def test_the_try_it_record_of_a_run_that_is_not_a_success(ctx: Ctx):
    """Package R ruling 4: the Try it record folds the end frame's three things and is done (drawn green) only for a
    success; a run that ran to its end with its task not met, or with a blocking refusal, is failed and says why in the
    receipt's words. Wrong builds caught: the record done because the process exited 0 or the run ran to its end."""
    import json
    from halo_harness.crew import trial_flow
    end = {"crew": "end", "state": "done", "line": "ship: 2 step(s) ran to their end", "cost_usd": 0.01, "text": "x",
           "outcome": "not met", "verification": "self-reported", "success": False, "refused": [], "commands": 0, "consent": []}
    # 3.6.0.33 O2 (rewritten to the truth: the record's words are now the receipt's own, crew/run_truth.py end_words)
    for frame, code, want in ((end, 1, ("failed", "ran to its end · task: not met · verified: self-reported · not a success")),
                              ({**end, "outcome": "no check", "verification": "none", "refused": [
                                  {"n": 1, "round": 1, "agent": "maker", "tool": "Bash", "why": "nobody could be asked", "kind": "blocking"}]},
                               1, ("failed", "ran to its end · task: no check · verified: none · not a success; 1 refused "
                                             "call(s) blocked a step")),
                              ({**end, "outcome": "met", "success": True}, 0, ("done", ""))):
        rec = {"steps": [], "checks": [], "used": {}, "state": "running", "error": ""}
        trial_flow.fold(json.dumps({"crew": "step", "n": 1, "name": "Make", "state": "done", "outcome": frame["outcome"],
                                    "verification": frame["verification"], "commands": 0, "refused": frame["refused"]}), rec)
        trial_flow.fold(json.dumps(frame), rec)
        trial_flow.end_state(rec, code, False)
        ctx.check(f"{frame['outcome']} {frame['success']}: want {want}, got {(rec['state'], rec['error'])}; steps {rec['steps']}",
                  (rec["state"], rec["error"]) == want and rec["success"] is frame["success"] and rec["outcome"] == frame["outcome"]
                  and rec["steps"][0]["outcome"] == frame["outcome"])
        # 3.6.0.33 S: the Attention row of that record (live/crew_attention.py) says how it ended, never "failed" for a
        # Try it that ran to its end; its detail is the record's own line. The real rows, from the real records.
        from halo_harness.crew import trial
        from halo_harness.live import crew_attention
        full = {**rec, "id": "t1", "kind": "workflow", "agent": "ship", "cost_usd": 0.01, "seen": False}
        was = trial.recent
        trial.recent = lambda home=None: [full]
        try:
            rows = [r for r in crew_attention._rows(None, {"id": "h", "local": True}, {}, 0.0) if r["kind"] == "crew_try"]
        finally:
            trial.recent = was
        head = rows[0]["what"] if rows else ""
        say = "Try it finished: workflow ship · $0.0100" if frame["success"] else "Try it ran to its end, not a success: workflow ship · $0.0100"
        ctx.check(f"the Attention row of {frame['outcome']} {frame['success']}: want {say!r}, got {head!r}",
                  head == say and "failed" not in head)
    for state, flow, say in (("failed", "failed", "Try it failed: workflow ship"), ("stopped", None, "Try it stopped: workflow ship"),
                             ("failed", None, "Try it failed: workflow ship")):
        from halo_harness.crew import trial
        from halo_harness.live import crew_attention
        was = trial.recent
        trial.recent = lambda home=None, s=state, f=flow: [{"id": "t2", "kind": "workflow", "agent": "ship", "state": s, "flow_state": f}]
        try:
            rows = [r for r in crew_attention._rows(None, {"id": "h", "local": True}, {}, 0.0) if r["kind"] == "crew_try"]
        finally:
            trial.recent = was
        ctx.check(f"a Try it that {state} (its run's end: {flow}) keeps its word, got {[r['what'] for r in rows]}",
                  [r["what"] for r in rows] == [say])
    # 3.6.0.33 R2-S6: a record with end words says how the run ended by their first part, for every ending (a capped
    # run's record is `failed` with flow_state `capped`); `, not a success` only after "ran to its end"; done: finished
    tail = " · task: no check · verified: none · not a success"
    for state, flow, ok, words, say in (
            ("failed", "capped", False, "stopped at a cap" + tail, "Try it stopped at a cap: workflow ship · $0.0100"),
            ("stopped", "stopped", False, "stopped by you" + tail, "Try it stopped by you: workflow ship · $0.0100"),
            ("failed", "failed", False, "failed" + tail, "Try it failed: workflow ship · $0.0100"),
            ("failed", "done", False, "ran to its end" + tail, "Try it ran to its end, not a success: workflow ship · $0.0100"),
            ("done", "done", True, "ran to its end · task: met · verified: self-reported · a success",
             "Try it finished: workflow ship · $0.0100")):
        from halo_harness.crew import trial
        from halo_harness.live import crew_attention
        was = trial.recent
        trial.recent = lambda home=None, s=state, f=flow, o=ok, wd=words: [
            {"id": "t3", "kind": "workflow", "agent": "ship", "state": s, "flow_state": f, "success": o, "words": wd,
             "cost_usd": 0.01, "line": "why"}]
        try:
            rows = [r for r in crew_attention._rows(None, {"id": "h", "local": True}, {}, 0.0) if r["kind"] == "crew_try"]
        finally:
            trial.recent = was
        ctx.check(f"a Try it whose run {flow} says {say!r}, got {[r['what'] for r in rows]}", [r["what"] for r in rows] == [say])


@test
def test_a_stopped_try_it_says_the_words_of_a_stopped_run(ctx: Ctx):
    """3.6.0.33 R-S3 (the review's probe p4): one function gives the end words of a run stopped before its end, from
    the facts the runner uses (a step not reached counts `not known` only when it has a check; a workflow with no check
    anywhere reads `no check`); `halo workflows try` and the Try it record that Studio's Try it head reads (its `words`)
    say what the runner and the receipt say for the same stop. Red on 9c42af84: [no check anywhere] `halo workflows try`
    said "task: not known" where the runner said "task: no check", and the record had no words (the head said only
    "stopped by you")."""
    import contextlib
    import io
    import json
    from halo_harness import crew_cli_parts as P
    from halo_harness.crew import run_truth, runner, trial_flow
    from halo_harness.crew.runner import Call

    class StopInStep1:
        """Step 1's call is cut by a stop (the abort set while it ran)."""
        def __init__(self):
            self.stop = False

        def stopped(self):
            return self.stop

        def session_left(self):
            return None

        def consent_names(self):
            return []

        def agent(self, raw, prompt, *, step, limit_usd=None):
            self.stop = True
            return Call(ok=False, error="interrupted")

    agents = {"coder": _agent("coder", "or:x/y")}
    one = {"agents": ["coder"], "gets": "the task", "hands": "what it did"}
    for label, steps, task in (("no check anywhere", [{"name": "Do it", **one}, {"name": "Tidy", **one}], "no check"),
                               ("a check in step 2 only", [{"name": "Do it", **one}, {"name": "Test", **one, "repeat": {
                                   "until": "tests pass", "max": 2}}], "not known")):
        wf = {"format": "workflow/1", "name": "w", "for": "a probe", "steps": steps}
        frames: list = []
        res = runner.run(wf, "x", resolve=agents.get, backend=StopInStep1(), emit=lambda k, d: frames.append((k, d)))
        rec = {"kind": "workflow", "agent": "w", "steps": [], "checks": [], "used": {}, "state": "stopping", "error": ""}
        for k, d in frames:
            if k != "end":  # a Try it stopped by Try it's own Stop is killed: no end frame reaches its record
                trial_flow.fold(json.dumps({"crew": k, **d}), rec)
        trial_flow.end_state(rec, 1, True, "", steps)
        want = f"stopped by you · task: {task} · verified: none · not a success"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            P.say_try(rec, wf)
        shown = {"runner/receipt": run_truth.words(res), "halo workflows try": P.stopped_words(rec, wf),
                 "the record's words (Studio's head)": rec.get("words")}
        ctx.check(f"[{label}] every one says {want!r}: {shown}", all(v == want for v in shown.values()))
        ctx.check(f"[{label}] `halo workflows try` prints them: {out.getvalue()!r}", want in out.getvalue())
        bare = {**rec, "steps": []}  # a second stop ended the wait at once: the record's steps never came
        ctx.check(f"[{label}] with no step recorded, the workflow's own steps say it: {P.stopped_words(bare, wf)!r}",
                  P.stopped_words(bare, wf) == want)


@test
def test_the_workflow_tools_result_and_the_notification_say_when_a_run_is_not_a_success(ctx: Ctx):
    """Package R ruling 4: a run whose check never says yes ran to its end and is not a success: the Workflow tool's
    result main reads is an error and its first line says the three things apart; the session's record holds them;
    Studio's Run it notification (crew/flow_run.pump) is at level error. Wrong build caught: is_error read off the
    lifecycle alone (it ran to its end), or a notification at info for it."""
    from types import SimpleNamespace
    from halo_harness.crew import flow_run
    from halo_harness.tools import workflow as W
    from tests.helpers.workflow_fakes import FakeRuntime, child_row, run_tool
    with CrewRig() as rig:
        _save(rig, "agent", _agent("maker", "auto"))
        _save(rig, "agent", _agent("checker", "auto"))
        _save(rig, "workflow", _wf())
        rt = FakeRuntime(rig.proj)
        n = [0]

        def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None):
            n[0] += 1
            child = child_row(rt, f"a{n[0]}", cost_usd=0.002)
            if on_child:
                on_child(child)
            no = tool_input["prompt"].startswith("A check")
            return [], SimpleNamespace(content="no, one still fails" if no else "done it", is_error=False)
        res = run_tool(rt, {"task": "fix the basket", "name": "ship"}, spawn=spawn)
        head = str(res.content).splitlines()[0]
        ctx.check(f"an error result whose first line says it ran to its end, the task not met, not a success: {head!r}",
                  res.is_error and head.startswith("crew workflow ship · ran on the step runner · ran to its end · task: not met · "
                                                   "verified: self-reported · not a success"))
        squares = [row for _k, _aid, row in rt.frames if row.get("kind") == "square"]
        ctx.check(f"Live's row for the run is not drawn done (green): {[(r.get('kind'), r.get('state')) for r in squares][-3:]}",
                  squares and squares[-1].get("state") == "failed")
        rec = rt.parent.log.receipts()[-1]
        ctx.check(f"the session's record keeps the lifecycle and says the rest apart: {rec}",
                  rec.get("status") == "done" and rec.get("outcome") == "not met" and rec.get("verification") == "self-reported"
                  and rec.get("success") is False)
        said: list = []
        rt.parent.abort = SimpleNamespace(clear=lambda: None, is_set=lambda: False)
        sess = SimpleNamespace(agent_runtime=rt, abort=rt.parent.abort, cwd=rig.proj, _busy=SimpleNamespace(set=lambda: None),
                               status_event=lambda: {"type": "status"}, _end_busy_period=lambda: None)
        old = W.SPAWN
        W.SPAWN = spawn
        try:
            flow_run.pump(sess, {"name": "ship", "task": "fix the basket"}, said.append)
        finally:
            W.SPAWN = old
        notes = [e for e in said if getattr(e, "kind", None) == "notification" or (isinstance(e, dict) and e.get("type") == "notification")]
        got = [(getattr(e, "data", e) or {}) for e in notes]
        ctx.check(f"Run it's end notification is at level error and says not a success (after the one line before step 1), got {got}",
                  len(got) == 2 and got[0].get("level") == "info" and got[0].get("text", "").startswith("Consent for this run: none.")
                  and got[-1].get("level") == "error" and "not a success" in str(got[-1].get("text")))


@test
def test_every_surface_of_a_runs_end_says_the_same_words(ctx: Ctx):
    """3.6.0.33 O2, the owner: "The feed, receipt, CLI output and exit-code documentation must communicate consistent
    meanings." For (a) a success, (b) a run that ran to its end whose check could not run (the checker's command refused,
    O1) and (c) a run that failed, the Workflow tool's result, the session's receipt record, Run it's notification, Live's
    row (the run's node in the agent tree: what the Feed's last line, Live's row and the Map's box read) and the Try it
    record built from the end frame all say crew/run_truth.py's words; none says "failed" for a run that ran to its end;
    only a success is drawn done. O4: the record holds the model each agent ran on and the receipt's one-model line.
    Red on 8c03a0f3: the node's words were "" (Live read "failed: ..."), the record had no words, (b) read "task: met"."""
    import json
    from types import SimpleNamespace
    from halo_harness.crew import flow_run, run_truth, trial_flow
    from halo_harness.tools import workflow as W
    from tests.helpers.workflow_fakes import FakeRuntime, child_row, run_tool
    want = {"a": "ran to its end · task: met · verified: self-reported · a success",
            # the checker's step call and its check call each had one command refused: two, both in the deciding round
            "b": "ran to its end · task: not known · verified: none (its check could not run: 2 commands refused) · not a success",
            "c": "failed · task: not known · verified: none · not a success"}
    for case, words in want.items():
        with CrewRig() as rig:
            _save(rig, "agent", _agent("maker", "auto"))
            _save(rig, "agent", _agent("checker", "auto"))
            _save(rig, "workflow", _wf())
            rt = FakeRuntime(rig.proj)
            n = [0]
            ends: list = []

            def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None, case=case, n=n):
                n[0] += 1
                child = child_row(rt, f"a{n[0]}", cost_usd=0.002, model="or:x/one")
                if case == "b" and tool_input.get("subagent_type") == "checker":
                    child.permission_denials = [{"tool_name": "Bash", "reason": "mode 'default' would ask for this Bash "
                                                                                "call -- no interactive prompt in print mode"}]
                if on_child:
                    on_child(child)
                if case == "c":
                    return [], SimpleNamespace(content="the upstream refused", is_error=True)
                return [], SimpleNamespace(content="yes: it holds" if tool_input["prompt"].startswith("A check") else "done it",
                                           is_error=False)
            res = run_tool(rt, {"task": "fix the basket", "name": "ship"}, spawn=spawn)
            head = str(res.content).splitlines()[0]
            rec = rt.parent.log.receipts()[-1]
            node = [row for _k, _aid, row in rt.frames if row.get("kind") == "square"][-1]
            sq = node.get("square") or {}
            rt.parent.abort = SimpleNamespace(clear=lambda: None, is_set=lambda: False)
            sess = SimpleNamespace(agent_runtime=rt, abort=rt.parent.abort, cwd=rig.proj, _busy=SimpleNamespace(set=lambda: None),
                                   status_event=lambda: {"type": "status"}, _end_busy_period=lambda: None)
            said: list = []
            old = W.SPAWN
            W.SPAWN = spawn
            try:
                flow_run.pump(sess, {"name": "ship", "task": "fix the basket"}, said.append)
            finally:
                W.SPAWN = old
            note = [(getattr(e, "data", e) or {}) for e in said if getattr(e, "kind", None) == "notification"
                    or (isinstance(e, dict) and e.get("type") == "notification")][-1]
            trial = {"steps": [], "checks": [], "used": {}, "state": "running", "error": ""}
            trial_flow.fold(json.dumps({"crew": "end", "state": rec.get("status"), "line": rec.get("why"), "cost_usd": 0.0,
                                        "text": "", **{k: rec.get(k) for k in ("outcome", "verification", "success",
                                                                               "refused", "commands", "words")}}), trial)
            trial_flow.end_state(trial, 0 if rec.get("success") else 1, False)
            shown = {"tool result": head, "receipt record": str(rec.get("words")), "notification": str(note.get("text")),
                     "Live's row (the node's end words)": str(sq.get("end")), "the node's last text": str(node.get("last_text")),
                     "Try it record": trial["error"] if case != "a" else words}
            ctx.check(f"({case}) every surface says {words!r}: {shown}", all(words in v for v in shown.values()))
            ctx.check(f"({case}) drawn done only for a success: node {node.get('state')} {sq.get('success')} {trial['state']}",
                      (node.get("state") == "done") is (case == "a") and sq.get("success") is (case == "a")
                      and (trial["state"] == "done") is (case == "a"))
            ctx.check(f"({case}) no 'failed' for a run that ran to its end: {shown}",
                      case == "c" or not any("failed" in v for v in shown.values()))
            if case != "c":
                ctx.check(f"({case}) the record holds the model each check's agent ran on, the run's models, and the "
                          f"receipt's one-model line: {rec.get('models')} {[s.get('checked_by') for s in rec.get('steps') or []]}",
                          rec.get("models") == ["or:x/one"]
                          and (rec.get("steps") or [{}, {}])[1].get("checked_by") == {"agent": "checker", "model": "or:x/one"}
                          and run_truth.models_line(SimpleNamespace(models=rec.get("models"))) in str(res.content))


@test
def test_a_run_from_run_it_says_and_keeps_the_receipts_assessment_line(ctx: Ctx):
    """3.6.0.44: the receipt's line that names a check's answer an assessment (crew/run_truth.py models_line) reaches
    every place a run from Studio's Run it leaves its receipt: the session's receipt record (`assessment`, and the
    receipt's own lines whole in `receipt`), the run's node (`square.assessment`: the Feed draws it under the run's
    end line, the box's drawer under its head) and Run it's notification (the whole receipt). (a) one model: the
    one-model line; (b) two models, the check answered: the line that names the step's answer, its agent and its
    model; (c) no model known: no line anywhere, and no empty one on the node. Red on 3.6.0.43's tag: the record kept
    the first line only and had no `assessment`, the node had none, the notification was the first line; a real run
    of two models from Run it named no answer an assessment anywhere."""
    from types import SimpleNamespace
    from halo_harness.crew import flow_run
    from halo_harness.tools import workflow as W
    from tests.helpers.workflow_fakes import FakeRuntime, child_row
    one = ("every agent of this run ran on or:x/one: each check's answer is an assessment by an agent on that model, "
           "not independent evidence")
    two = ("the agents of this run ran on 2 models: each check's answer is an assessment by the agent that gave it "
           "(step 2: checker on or:x/two)")
    for case, models, want in (("a", {"maker": "or:x/one", "checker": "or:x/one"}, one),
                               ("b", {"maker": "or:x/one", "checker": "or:x/two"}, two),
                               ("c", {"maker": "", "checker": ""}, "")):
        with CrewRig() as rig:
            _save(rig, "agent", _agent("maker", "auto"))
            _save(rig, "agent", _agent("checker", "auto"))
            _save(rig, "workflow", _wf())
            rt = FakeRuntime(rig.proj)
            n = [0]

            def spawn(*, runtime, tool_id, tool_input, tool_name, on_child=None, models=models, n=n, rt=rt):
                n[0] += 1
                child = child_row(rt, f"a{n[0]}", cost_usd=0.002, model=models.get(str(tool_input.get("subagent_type")), ""))
                if on_child:
                    on_child(child)
                return [], SimpleNamespace(content="yes: it holds" if tool_input["prompt"].startswith("A check") else "done it",
                                           is_error=False)
            rt.parent.abort = SimpleNamespace(clear=lambda: None, is_set=lambda: False)
            sess = SimpleNamespace(agent_runtime=rt, abort=rt.parent.abort, cwd=rig.proj, _busy=SimpleNamespace(set=lambda: None),
                                   status_event=lambda: {"type": "status"}, _end_busy_period=lambda: None)
            said: list = []
            old = W.SPAWN
            W.SPAWN = spawn
            try:
                flow_run.pump(sess, {"name": "ship", "task": "fix the basket"}, said.append)
            finally:
                W.SPAWN = old
            note = str([(getattr(e, "data", e) or {}) for e in said if getattr(e, "kind", None) == "notification"
                        or (isinstance(e, dict) and e.get("type") == "notification")][-1].get("text"))
            rec = rt.parent.log.receipts()[-1]
            sq = [row for _k, _aid, row in rt.frames if row.get("kind") == "square"][-1].get("square") or {}
            lines = rec.get("receipt")
            ctx.check(f"({case}) the record's assessment line is {want!r}, got {rec.get('assessment')!r} "
                      f"(models {rec.get('models')})", rec.get("assessment") == want)
            ctx.check(f"({case}) the record keeps the receipt's own lines whole: the first line first, the facts line, "
                      f"the assessment line when one is due, a line per step, got {lines}",
                      isinstance(lines, list) and len(lines) >= 4 and lines[0] == rec.get("line")
                      and lines[1].startswith("commands that ran: ") and (want in lines) is bool(want)
                      and sum(1 for ln in lines if ln.startswith("step ")) == 2)
            ctx.check(f"({case}) the run's node carries the line for the Feed and the box's drawer, and no empty one, "
                      f"got {sq}", (sq.get("assessment") == want) if want else ("assessment" not in sq))
            ctx.check(f"({case}) Run it's notification is the receipt, every line of it, got {note!r}",
                      isinstance(lines, list) and note == "\n".join(lines))
            ctx.check(f"({case}) the words every surface of the run's end shows are the node's still, got {sq.get('end')!r}",
                      sq.get("end") == rec.get("words") and str(rec.get("words")) in lines[0])
    ctx.check("receipt_of: the receipt's lines of a run's text, never the handed-back text; one line stays one line",
              flow_run.receipt_of("head · x\nfacts\nstep 1\n\nthe hand-back\n\nits second paragraph") == "head · x\nfacts\nstep 1"
              and flow_run.receipt_of("why it did not run") == "why it did not run" and flow_run.receipt_of("") == "")


@test
def test_stop_ends_a_workflow_run(ctx: Ctx):
    import threading
    from tests.helpers.mock_openai import SCENARIOS, _finish
    from tests.helpers.session_rig import text_step
    gate = threading.Event()

    def held(handler, body):
        gate.wait(60)
        _finish(handler, text_step("late"))
    SCENARIOS["flow-hold"] = held
    try:
        with CrewRig() as rig:
            rig.studio()
            _save(rig, "agent", _agent("maker", "or:mock/flow-hold"))
            _save(rig, "agent", _agent("checker", "or:mock/flow-hold"))
            _st, r = rig.api("POST", "crew/try", {"kind": "workflow", "body": _wf(), "request": "wait"})
            tid = r["try"]["id"]
            end = time.time() + 60
            while time.time() < end and not any(s.get("state") == "running" for s in rig.api("GET", f"crew/try/{tid}")[1]["try"].get("steps") or []):
                time.sleep(0.2)
            st, _got = rig.api("POST", f"crew/try/{tid}/stop")
            rec = _wait(rig, tid, 60)
            ctx.check(f"Stop: stopped by you, the running step marked stopped, got {st} {rec.get('state')} {[s['state'] for s in rec.get('steps') or []]}",
                      st == 200 and rec.get("state") == "stopped" and [s["state"] for s in rec["steps"]] == ["stopped", "not run"])
            trees = subprocess.run(["git", "worktree", "list"], cwd=str(rig.proj), capture_output=True, text=True).stdout.strip().splitlines()
            ctx.check(f"the copy is gone, got {trees}", len(trees) == 1)
    finally:
        gate.set()
        SCENARIOS.pop("flow-hold", None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
