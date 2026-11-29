"""tests.test_builder_workflows -- Halo 3.6.0.0 R2: the builder on the Workflows tab, through Studio's own routes with the
scripted fake model (tests/helpers/crew_rig.py `scripted`):

1. "make a review workflow: my-reviewer, then tester, repeat until the tests pass, at most 3 times" -> ONE preview: a
   create line for the workflow, a line per step, and (my-reviewer is not an agent of theirs) the proposal: my-reviewer's
   own create line (it carries the body the card's "make it" fills the form with) and its widening line (Run commands)
   UNTICKED; no workflow line widens; one Apply writes both files, one Undo puts both back byte for byte;
2. no path pre-ticks a widening line: not the agent a step adds, not the model's own `ticked` words, not Apply of every
   id that came ticked;
3. the step tools on a saved workflow: add, change, move, take out; a starter is copied first; a workflow on a map is
   not deleted (the reply says which map);
4. Write it for me on an unsaved workflow: a create with the drafted steps; on a saved one: step lines;
5. try_workflow starts the same throwaway run the page's button does and writes nothing; the builder's cap counts
   only its own calls and covers these tools too (429 past it).
Run: python -m tests.test_builder_workflows
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.crew_rig import CALL_USD, CrewRig  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
ASK = "make a review workflow: my-reviewer, then tester, repeat until the tests pass, at most 3 times"


def _ask(rig, text: str, cid: str, selection=None):
    return rig.api("POST", "builder/ask", {"tab": "workflows", "text": text, "conversation_id": cid, "selection": selection or {}})


def _files(rig) -> dict:
    crew = rig.state / "crew"
    return {str(p.relative_to(crew)): p.read_bytes() for p in crew.rglob("*.yaml")} if crew.is_dir() else {}


def _save(rig, kind: str, raw: dict) -> None:
    from halo_harness.crew import store
    store.write_text(store.path_for(kind, raw["name"], state_dir=rig.state), store.dump(raw))


@test
def test_one_preview_across_agents_and_workflows(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        before = _files(rig)
        st, r = _ask(rig, ASK, "w1")
        rows = r.get("changes") or []
        kinds = [(c["kind"], c["target"], c["widen"], c["ticked"]) for c in rows]
        ctx.check(f"200, a create line for the workflow first and a line per step, got {st} {kinds}",
                  st == 200 and kinds[0][:2] == ("create", "workflow:review-loop") and
                  [k[1] for k in kinds[1:3]] == ["workflow:review-loop"] * 2 and "step 2: Test (tester)" in rows[2]["summary"])
        ctx.check("the step line says the repeat", "repeat until the tests pass, at most 3 times" in rows[2]["summary"])
        agent = [c for c in rows if c["target"] == "agent:my-reviewer"]
        ctx.check(f"the agent it does not have is proposed: its create line carries the body for make it, got {[c['summary'] for c in agent]}",
                  agent and agent[0]["kind"] == "create" and agent[0].get("body", {}).get("name") == "my-reviewer")
        widen = [c for c in rows if c["widen"]]
        ctx.check(f"what lets it do more (Run commands, changes files on its own) is unticked, got {[(c['summary'], c['ticked']) for c in widen]}",
                  len(widen) == 2 and all(not c["ticked"] and c["target"] == "agent:my-reviewer" for c in widen))
        ctx.check("no workflow line widens", not any(c["widen"] for c in rows if c["target"].startswith("workflow:")))
        ghosts = [c.get("ghost") for c in rows if c.get("ghost")]
        ctx.check(f"each step line carries its ghost step for the form, got {[g['op'] for g in ghosts]}",
                  [g["op"] for g in ghosts] == ["step_add", "step_add"] and ghosts[1]["step"]["agents"] == ["tester"])
        st, got = rig.api("POST", "builder/apply", {"conversation_id": "w1", "change_ids": [c["id"] for c in rows if c["ticked"]]})
        from halo_harness.crew import store
        wf = store.read(store.path_for("workflow", "review-loop", state_dir=rig.state)) or {}
        ag = store.read(store.path_for("agent", "my-reviewer", state_dir=rig.state)) or {}
        ctx.check(f"one Apply wrote the workflow (2 steps) and the agent (reads, asks before changes), got {st} {got.get('wrote')}",
                  st == 200 and len(got["wrote"]) == 2 and [s["name"] for s in wf.get("steps") or []] == ["Review", "Test"]
                  and wf["steps"][1]["repeat"] == {"until": "the tests pass", "max": 3} and ag.get("uses") == ["read"]
                  and ag.get("careful") == "ask-changes")
        st, u = rig.api("POST", "builder/undo", {"undo_id": got["undo_id"]})
        ctx.check(f"one Undo: both files as before (gone), got {st} {u}", st == 200 and _files(rig) == before)


@test
def test_no_path_pre_ticks_a_widening_line(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        _st, r = _ask(rig, ASK, "w2")
        rows = r["changes"]
        ctx.check("every widening line comes unticked from the server", all(not c["ticked"] for c in rows if c["widen"]))
        from halo_harness.crew import builder
        held = builder.pending(rig.state, "w2")
        ctx.check("and is held unticked server side", all(not c["ticked"] for c in held if c["widen"]))
        ok = [c["id"] for c in rows if not c["widen"]]
        _st, got = rig.api("POST", "builder/apply", {"conversation_id": "w2", "change_ids": ok})
        from halo_harness.crew import store
        ag = store.read(store.path_for("agent", "my-reviewer", state_dir=rig.state)) or {}
        ctx.check(f"Apply of everything not widening writes no command access, got {ag.get('uses')} {ag.get('careful')}",
                  ag.get("uses") == ["read"] and ag.get("careful") == "ask-changes")


@test
def test_the_step_tools_and_the_rules(ctx: Ctx):
    from halo_harness.crew import tools
    with CrewRig() as rig:
        _save(rig, "agent", {"format": "agent/1", "name": "my-reviewer", "does": "Reviews.", "model": "auto", "uses": ["read"], "careful": "ask-changes"})
        _save(rig, "workflow", {"format": "workflow/1", "name": "loop", "for": "Review then test.", "steps": [
            {"name": "Review", "agents": ["my-reviewer"]}, {"name": "Test", "agents": ["tester"]}]})
        c = {"cwd": rig.proj, "state_dir": rig.state}
        add = tools.run("step_add", {"workflow": "loop", "step": {"name": "Ship", "agents": ["ops"], "when": {"says": ["ship"]}}, "index": 2}, c)
        mv = tools.run("step_move", {"workflow": "loop", "index": 1, "to": 2}, c)
        ch = tools.run("step_change", {"workflow": "loop", "index": 2, "fields": {"repeat": {"until": "clean", "max": 2}}}, c)
        rm = tools.run("step_remove", {"workflow": "loop", "index": 2}, c)
        ctx.check(f"each answers one line, none widens, got {[x['rows'][0]['summary'] for x in (add, mv, ch, rm)]}",
                  all(len(x["rows"]) == 1 and not x["rows"][0]["widen"] for x in (add, mv, ch, rm)))
        from halo_harness.crew.changes import apply
        got = apply(add["rows"], [add["rows"][0]["id"]], state_dir=rig.state)
        from halo_harness.crew import store
        wf = store.read(store.path_for("workflow", "loop", state_dir=rig.state))
        ctx.check(f"step_add as step 2, got {got['ok']} {[s['name'] for s in wf['steps']]}", [s["name"] for s in wf["steps"]] == ["Review", "Ship", "Test"])
        bad = tools.run("step_change", {"workflow": "loop", "index": 1, "fields": {"repeat": {"until": "x", "max": 40}}}, c)
        ctx.check(f"a repeat past 10 is refused in the reply, got {bad['text']!r}", not bad["rows"] and "max: 1-10" in bad["text"])
        st = tools.run("step_add", {"workflow": "review", "step": {"name": "x", "agents": ["tester"]}}, c)
        ctx.check(f"a starter is copied first, got {st['text']!r}", not st["rows"] and "ships with Halo: workflow_copy it first" in st["text"])
        _save(rig, "map", {"format": "map/1", "name": "everyday", "boxes": [{"id": "l", "workflow": "loop"}], "lines": [{"from": "main", "to": "l", "when": "always"}]})
        rm = tools.run("workflow_remove", {"name": "loop"}, c)
        ctx.check(f"a workflow on a map is not deleted, the reply says which, got {rm['text']!r}", not rm["rows"] and "everyday" in rm["text"])
        cp = tools.run("workflow_copy", {"name": "review", "new_name": "my-review"}, c)
        ctx.check(f"a copy of a starter: one create line, got {cp['rows'][0]['summary']!r}", cp["rows"][0]["kind"] == "create")


@test
def test_write_it_for_me_on_the_workflows_tab(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        sel = {"workflow": "new-flow", "unsaved": {"name": "new-flow", "for": "Review then test", "steps": []}}
        _st, r = _ask(rig, "Draft the steps from what it is for", "w3", sel)
        ctx.check(f"an unsaved workflow: a create line and its steps, got {[c['summary'][:40] for c in r['changes']]}",
                  r["changes"] and r["changes"][0]["kind"] == "create" and r["changes"][0]["target"] == "workflow:new-flow")
        _save(rig, "workflow", {"format": "workflow/1", "name": "saved-flow", "for": "Review.", "steps": [{"name": "Review", "agents": ["reviewer"]}]})
        _st, r = _ask(rig, "Draft the steps from what it is for", "w4", {"workflow": "saved-flow"})
        ctx.check(f"a saved one: step lines, got {[c['summary'] for c in r['changes']]}",
                  [c["target"] for c in r["changes"]] == ["workflow:saved-flow"] and r["changes"][0]["ghost"]["op"] == "step_add")


@test
def test_try_workflow_writes_nothing_and_the_cap(ctx: Ctx):
    from halo_harness.crew import builder_cap
    with CrewRig() as rig:
        rig.studio()
        _save(rig, "workflow", {"format": "workflow/1", "name": "review-loop", "for": "Review.", "steps": [{"name": "Review", "agents": ["reviewer"]}]})
        before = _files(rig)
        spent = builder_cap.spent(rig.state)
        st, r = _ask(rig, "try the loop", "w5")
        ctx.check(f"a run started, no line to tick, got {st} {r.get('changes')} {[t.get('id') for t in r.get('tries') or []]}",
                  st == 200 and r["changes"] == [] and len(r.get("tries") or []) == 1 and r["tries"][0]["kind"] == "workflow")
        ctx.check("nothing written", _files(rig) == before)
        ctx.check(f"the builder's spend is its own two calls, got {builder_cap.spent(rig.state) - spent}",
                  abs(builder_cap.spent(rig.state) - spent - 2 * CALL_USD) < 1e-9)
        import json
        (rig.state / "config.json").write_text(json.dumps({"model": "or:mock/crew-try", "remote": {"enabled": False},
                                                          "studio": {"builder": {"cap_usd": 0.01}}}), encoding="utf-8")
        st, r = _ask(rig, ASK, "w6")
        ctx.check(f"past the cap: 429 and the one line, got {st} {r.get('error', '')[:60]!r}", st == 429 and "cap" in r.get("error", ""))


# ---- 3.6.0.29 P2: a finished plan becomes a workflow through the builder's own preview (crew/plan_setup.py) ---------

TASKS = [{"title": "Read the price feed", "files": ["shop/feed.py"], "check": "python -m pytest tests/test_feed.py"},
         {"title": "Show the list", "files": ["shop/list.py"], "check": ""}]


def _plan(rig, name="shop-price-list", goal="a price list for the shop", tasks=TASKS, done=True, trusted=True):
    """A plan's record as the interview leaves it (a start, then its last write) in this project."""
    from halo_harness.crew import plan_store
    from tests.helpers.trust_dir import trust
    if trusted:
        trust(rig.proj)
    w = plan_store.where(rig.proj, rig.state)
    path = plan_store.journal(w, name)
    plan_store.append(path, {"e": "start", "v": 1, "name": name, "goal": goal, "depth": "quick", "rounds_max": 1,
                             "model": "or:mock/crew-try", "at": 1.0})
    if done:
        plan_store.append(path, {"e": "final", "patch": {"tasks": tasks}, "line": "The plan is finished.", "at": 2.0})
    return w


def _setup(rig, name="shop-price-list", cid="workflows-plan1"):
    return rig.api("POST", f"planner/plan/{name}/setup", {"conversation_id": cid})


def _wanted(w, name: str, wf: str, goal: str) -> dict:
    """The workflow workflow_make + a step_add per step write for the fixture plan: the shape, pinned."""
    from halo_harness.crew import plan_setup
    md = plan_setup.plan_md(w, name)
    steps = [{"name": "t1 Read the price feed", "agents": ["coder"],
              "gets": "the task t1: Read the price feed; its files: shop/feed.py; its check: python -m pytest tests/test_feed.py",
              "hands": "the diff and the result of the check",
              "repeat": {"until": "python -m pytest tests/test_feed.py", "max": 3}},
             {"name": "t2 Show the list", "agents": ["coder"],
              "gets": "the task t2: Show the list; its files: shop/list.py; its check: none named",
              "hands": "the diff and the result of the check"},
             {"name": "Review", "agents": ["reviewer"], "gets": "the diff", "hands": "the problems"},
             {"name": "Test", "agents": ["tester"], "gets": "the diff", "hands": "the failures", "when": "always",
              "repeat": {"until": 'every line under "Done when" in the plan holds, and the tests pass', "max": 1}}]  # package T
    return {"format": "workflow/1", "name": wf, "for": f"Build the plan {name}: {goal}. Read the plan first: {md}",
            "steps": steps, "max_usd": 2.0}


@test
def test_a_finished_plan_becomes_one_workflow_through_the_builders_preview_apply_and_undo(ctx: Ctx):
    from halo_harness.crew import builder, store
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        w = _plan(rig)
        st, v = rig.api("GET", "planner/plan/shop-price-list")
        ctx.check(f"the view says where it stands: {v.get('setup')}", st == 200 and v.get("setup") == {"workflow": "plan-shop-price-list", "made": False, "note": "", "why": ""})
        before = _files(rig)
        st, r = _setup(rig)
        rows = r.get("changes") or []
        kinds = [(c["kind"], c["target"], c["widen"], c["ticked"]) for c in rows]
        ctx.check(f"200: one create, a step per task in order, then review and test, every line ticked, none widens: {st} {kinds}",
                  st == 200 and r.get("workflow") == "plan-shop-price-list" and kinds[0][:2] == ("create", "workflow:plan-shop-price-list")
                  and len(rows) == 5 and all(k[1] == "workflow:plan-shop-price-list" and not k[2] and k[3] for k in kinds)
                  and [c["ghost"]["step"]["agents"] for c in rows[1:]] == [["coder"], ["coder"], ["reviewer"], ["tester"]])
        ctx.check(f"a task with no check repeats nothing and its line says so: {rows[2]['summary'] if len(rows) > 2 else rows}",
                  len(rows) > 2 and rows[2]["summary"].endswith(W.SETUP_ONCE) and "repeat" not in rows[2]["ghost"]["step"]
                  and "repeat until python -m pytest tests/test_feed.py, at most 3 times" in rows[1]["summary"])
        ctx.check(f"package T: the test step's row shows its check like any other: {rows[4]['summary'] if len(rows) > 4 else rows}",
                  len(rows) > 4 and f"repeat until {W.SETUP_TEST_UNTIL}, at most 1 times" in rows[4]["summary"]
                  and rows[4]["ghost"]["step"].get("repeat") == {"until": W.SETUP_TEST_UNTIL, "max": 1})
        ctx.check(f"the preview's line: {r.get('line')!r}", r.get("line") == W.SETUP_LINE.format(
            workflow="plan-shop-price-list", n=2, usd=2.0) and "$2.00" in r["line"] and "own_copy" not in r["line"])
        ctx.check("nothing written, nothing called: the rows are held for that builder conversation",
                  _files(rig) == before and [x["id"] for x in builder.pending(rig.state, "workflows-plan1")] == [c["id"] for c in rows])
        st, got = rig.api("POST", "builder/apply", {"conversation_id": "workflows-plan1", "change_ids": [c["id"] for c in rows]})
        path = store.path_for("workflow", "plan-shop-price-list", state_dir=rig.state)
        want = store.dump(_wanted(w, "shop-price-list", "plan-shop-price-list", "a price list for the shop")).encode("utf-8")
        ctx.check(f"Apply through builder/apply writes the bytes workflow_make + step_add would: {st} {got.get('wrote')}",
                  st == 200 and path.read_bytes() == want)
        st, v = rig.api("GET", "planner/plan/shop-price-list")
        st2, listed = rig.api("GET", "crew/workflows")
        ctx.check(f"made: the view says so, and it is in his workflows: {v.get('setup')}",
                  v.get("setup") == {"workflow": "plan-shop-price-list", "made": True, "note": "", "why": ""}
                  and "plan-shop-price-list" in [x.get("name") for x in listed.get("workflows") or []])
        st, r2 = _setup(rig)
        ctx.check(f"a second setup of a made plan is refused with its line: {st} {r2}",
                  st == 409 and r2.get("error") == W.SETUP_MADE.format(workflow="plan-shop-price-list"))
        st, u = rig.api("POST", "builder/undo", {"undo_id": got.get("undo_id")})
        st3, v = rig.api("GET", "planner/plan/shop-price-list")
        ctx.check(f"Undo removes the file; the plan can make it again: {st} {v.get('setup')}",
                  st == 200 and not path.exists() and v.get("setup", {}).get("made") is False)


@test
def test_a_setup_whose_shipped_review_cannot_be_read_says_its_review_and_test_steps_are_missing(ctx: Ctx):
    """3.6.0.32 W ruling 6: crew/plan_setup.py reads the shipped `review` by name at each setup; when it cannot be read
    (renamed, gone from the install) the setup no longer makes a workflow without its review and test steps in
    silence: the preview's line says so in one line, and the rows are the task steps alone."""
    from halo_harness.crew import store
    from halo_harness.crew import planner_words as W
    real = store.load

    def load(kind, name, **kw):
        if (kind, name, kw.get("scope")) == ("workflow", "review", "starter"):
            return None  # as a release without review.yaml (or with it renamed) reads it
        return real(kind, name, **kw)
    with CrewRig() as rig:
        rig.studio()
        _plan(rig)
        store.load = load
        try:
            vst, v = rig.api("GET", "planner/plan/shop-price-list")
            st, r = _setup(rig)
        finally:
            store.load = real
        # W-C5: the panel's own row beside the button follows the view, so it never says "then review and test" then
        ctx.check(f"the view says the shipped review is not read: {v.get('setup')}", vst == 200 and (v.get("setup") or {}).get("review") is False)
        rows = r.get("changes") or []
        ctx.check(f"200, a step per task and nothing after them: {st} {[c['ghost']['step']['agents'] for c in rows[1:]]}",
                  st == 200 and [c["ghost"]["step"]["agents"] for c in rows[1:]] == [["coder"], ["coder"]])
        ctx.check(f"its line says the review and test steps are missing: {r.get('line')!r}",
                  r.get("line") == W.SETUP_NO_REVIEW.format(workflow="plan-shop-price-list", n=2, usd=2.0)
                  and "review and test steps are missing" in r["line"] and "then review and test" not in r["line"])
        st, r = _setup(rig, cid="workflows-plan2")
        ctx.check(f"with review read again, the line is the one it always was: {r.get('line')!r}",
                  st == 200 and r.get("line") == W.SETUP_LINE.format(workflow="plan-shop-price-list", n=2, usd=2.0))


@test
def test_the_plan_rows_line_beside_the_button_says_when_review_is_missing(ctx: Ctx):
    """W-C5: PlanSetup's row beside the button follows the view's setup.review (false only when the shipped review cannot
    be read), so it never says "then review and test" beside a preview whose line says those steps are missing."""
    import json
    from tests.helpers import node_ts
    plan_ui = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src" / "routes" / "crew" / "plan"
    src = (plan_ui / "PlanSetup.tsx").read_text(encoding="utf-8")
    ctx.check("PlanSetup draws the line the view chose", "T.setupLine(v.setup.review !== false)" in src and "{T.SETUP_LINE}" not in src)
    got = node_ts.run(f"const M = await import({json.dumps((plan_ui / 'plannerWords.ts').resolve().as_uri())});\n"
                      "console.log(JSON.stringify({yes: M.setupLine(true), no: M.setupLine(false)}));")
    ctx.check(f"the row's line: the normal one with review, the missing one without: {got}",
              got.get("yes") == "It makes one workflow of yours: a step per task of the plan, then review and test. You see it "
              "here first as a preview to tick; this costs nothing and writes nothing until Apply."
              and got.get("no") == "It makes one workflow of yours: a step per task of the plan, and its review and test steps "
              "are missing: the review workflow that ships with Halo could not be read. You see it here first as a preview "
              "to tick; this costs nothing and writes nothing until Apply.")


@test
def test_a_plan_that_cannot_become_a_workflow_says_why_and_its_line_is_never_over_600(ctx: Ctx):
    """The review (R2, R3). A finished plan with no task, or kept in Halo's home, says why in its view (the page draws
    that line where the button would be: before, the page drew nothing and the docs promised a line). The workflow's own
    line is at most 600 characters whatever the plan's path: the path is never cut (the plan's workflow is known by it),
    the goal and then the plan's name give way, and a path that cannot fit is refused with its line, before Apply."""
    from halo_harness.crew import plan_setup
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        _plan(rig, name="no-tasks", tasks=[])
        _plan(rig, name="open-plan", done=False)
        v = rig.api("GET", "planner/plan/no-tasks")[1]
        ctx.check(f"finished with no task: the view says why: {v.get('setup')}", (v.get("setup") or {}).get("why") == W.SETUP_NO_TASK)
        v = rig.api("GET", "planner/plan/open-plan")[1]
        ctx.check(f"not finished: no line (the page offers nothing yet): {v.get('setup')}", (v.get("setup") or {}).get("why") == "")
    with CrewRig() as rig:
        rig.studio()
        _plan(rig, trusted=False)
        v = rig.api("GET", "planner/plan/shop-price-list")[1]
        ctx.check(f"kept in Halo's home (the folder is not trusted): the view says why: {v.get('setup')}",
                  (v.get("setup") or {}).get("why") == W.SETUP_HOME)
    goal = "a price list " * 80
    for extra, want in ((0, "whole"), (520, "path alone"), (640, "refused")):
        w = {"plans": Path("/srv") / ("p" * extra) / ".halo" / "plans"}
        text = plan_setup.for_text(w, "shop-price-list", goal)
        mark = W.SETUP_READ.format(path=plan_setup.plan_md(w, "shop-price-list")).strip()
        if want == "refused":
            ctx.check(f"a path that cannot fit: no line at all (the setup is refused): {len(text)}", text == "")
        else:
            ctx.check(f"{want}: at most 600 with the path whole: {len(text)}", 0 < len(text) <= 600 and text.endswith(mark)
                      and (text.startswith("Build the plan shop-price-list: a price list") if want == "whole" else text == mark))
    ctx.check(f"a cut never runs over its room: {[len(plan_setup._cut('abcdefgh', n)) for n in range(6)]}",
              [len(plan_setup._cut("abcdefgh", n)) for n in range(6)] == [0, 1, 2, 3, 4, 5])


@test
def test_a_made_workflow_says_when_the_plan_moved_on(ctx: Ctx):
    """The one review of 3.6.0.30 (S1): a workflow made from a plan keeps its steps when an accepted objection changes
    the plan afterwards; `made` stays true and making it again is refused. The plan's view says that the workflow's
    steps are no longer the plan's tasks, and how to make it again."""
    from halo_harness.crew import plan_store
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        w = _plan(rig)
        st, r = _setup(rig)
        rig.api("POST", "builder/apply", {"conversation_id": "workflows-plan1", "change_ids": [c["id"] for c in r.get("changes") or []]})
        v = rig.api("GET", "planner/plan/shop-price-list")[1]
        ctx.check(f"made, and its steps are the plan's tasks: no note: {v.get('setup')}",
                  v.get("setup") == {"workflow": "plan-shop-price-list", "made": True, "note": "", "why": ""})
        path = plan_store.journal(w, "shop-price-list")
        plan_store.append(path, {"e": "review", "n": 1, "line": "back", "at": 3.0, "objections": [
            {"id": "o1", "by": "critic", "about": "t2", "problem": "No check.", "say": "Give it one.",
             "change": {"tasks": [{"title": "Show the list", "check": "python -m pytest tests/test_list.py"}]}}]})
        plan_store.append(path, {"e": "ruling", "id": "o1", "accept": True, "at": 4.0})
        v = rig.api("GET", "planner/plan/shop-price-list")[1]
        ctx.check(f"an accepted objection changed a task: the made workflow's note says so: {v.get('setup')}",
                  (v.get("setup") or {}).get("made") is True
                  and (v.get("setup") or {}).get("note") == W.SETUP_STALE.format(workflow="plan-shop-price-list"))


@test
def test_the_setup_names_a_valid_workflow_and_never_takes_one_of_his(ctx: Ctx):
    from halo_harness.crew.formats import name_problem
    with CrewRig() as rig:
        rig.studio()
        long = "a" + "-long-plan-name" * 3 + "-x"  # 48 characters
        for name in ("3d-shop", long):
            _plan(rig, name=name)
        st, r = _setup(rig, "3d-shop")
        ctx.check(f"a plan that starts with a digit: plan-3d-shop, {st} {r.get('workflow')}", st == 200 and r.get("workflow") == "plan-3d-shop")
        st, r = _setup(rig, long)
        wf = r.get("workflow") or ""
        ctx.check(f"a long plan name is cut to a valid workflow name: {st} {wf!r} ({len(wf)})",
                  st == 200 and len(long) == 48 and wf.startswith("plan-a-long") and len(wf) <= 48 and not name_problem(wf))
        _save(rig, "workflow", {"format": "workflow/1", "name": "plan-3d-shop", "for": "His own.", "steps": [{"name": "A", "agents": ["coder"]}]})
        _save(rig, "workflow", {"format": "workflow/1", "name": wf, "for": "His own.", "steps": [{"name": "A", "agents": ["coder"]}]})
        st, r = _setup(rig, "3d-shop")
        st2, r2 = _setup(rig, long)
        ctx.check(f"a name of his that is taken gets -2: {r.get('workflow')} {r2.get('workflow')}",
                  st == st2 == 200 and r.get("workflow") == "plan-3d-shop-2" and r2.get("workflow", "").endswith("-2")
                  and len(r2["workflow"]) <= 48 and not name_problem(r2["workflow"]))
        st, v = rig.api("GET", "planner/plan/3d-shop")
        ctx.check(f"his own workflow of that name is not the plan's: {v.get('setup')}", v.get("setup") == {"workflow": "plan-3d-shop-2", "made": False, "note": "", "why": ""})


@test
def test_a_made_workflow_stays_made_when_a_name_before_it_is_freed(ctx: Ctx):
    """The check (K4): the plan's workflow made as -2 (his own held the first name) is still the plan's once he deletes his
    own: the view says made, a second setup is refused, so it is never made twice."""
    from halo_harness.crew import planner_words as W
    from halo_harness.crew import store
    with CrewRig() as rig:
        rig.studio()
        _plan(rig, name="x")
        _save(rig, "workflow", {"format": "workflow/1", "name": "plan-x", "for": "His own.", "steps": [{"name": "A", "agents": ["coder"]}]})
        st, r = _setup(rig, "x")
        rig.api("POST", "builder/apply", {"conversation_id": "workflows-plan1", "change_ids": [c["id"] for c in r.get("changes") or []]})
        store.path_for("workflow", "plan-x", state_dir=rig.state).unlink()
        st, v = rig.api("GET", "planner/plan/x")
        st2, r2 = _setup(rig, "x")
        ctx.check(f"made as plan-x-2; his plan-x deleted: still made, a second setup refused: {r.get('workflow')} {v.get('setup')} {st2} {r2}",
                  r.get("workflow") == "plan-x-2" and v.get("setup") == {"workflow": "plan-x-2", "made": True, "note": "", "why": ""}
                  and (st2, r2.get("error")) == (409, W.SETUP_MADE.format(workflow="plan-x-2")))


@test
def test_the_preview_says_whose_agents_do_its_steps(ctx: Ctx):
    """The check (K5): a run resolves each step's agent by its name, his before the one that ships with Halo
    (runner_session.resolve -> store.load), so the preview's line and the docs say so."""
    from halo_harness.crew import store
    with CrewRig() as rig:
        rig.studio()
        _plan(rig)
        _save(rig, "agent", {"format": "agent/1", "name": "coder", "does": "His own coder.", "model": "auto"})
        st, r = _setup(rig)
        line = r.get("line") or ""
        got = store.find("agent", "coder", cwd=rig.proj, state_dir=rig.state)
        doc = (Path(__file__).resolve().parent.parent / "docs" / "PLANNER.md").read_text(encoding="utf-8")
        ctx.check(f"his coder is the one a run takes, and the line says so: {got and got[1]} {line!r}",
                  st == 200 and got and got[1] == "yours" and "this project's or yours when there is one of that name" in line
                  and "by the coder, reviewer and tester that ship with Halo" not in line
                  and "the coder that ships\n  with Halo does it" not in doc and "the steps use the agents that ship with Halo" not in doc)


@test
def test_the_setup_is_refused_with_one_line_and_holds_nothing(ctx: Ctx):
    from halo_harness.crew import builder
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        _plan(rig, name="half-done", done=False)
        _plan(rig, name="no-task", tasks=[])
        got = {n: _setup(rig, n, cid=f"workflows-{n}") for n in ("half-done", "no-task")}
        ctx.check(f"an unfinished plan and a plan with no task: 409 with the line: {got}",
                  got["half-done"] == (409, {"error": W.SETUP_NOT_DONE.format(state="stopped")})
                  and got["no-task"] == (409, {"error": W.SETUP_NO_TASK}))
        st, r = rig.api("POST", "planner/plan/no-task/setup", {"conversation_id": "a b"})
        st2, r2 = rig.api("POST", "planner/plan/nothing-here/setup", {"conversation_id": "workflows-x"})
        ctx.check(f"no conversation id: 400; no such plan: 404: {st} {r} {st2} {r2}",
                  (st, r.get("error")) == (400, W.E_CID) and (st2, r2.get("error")) == (404, W.E_NO_PLAN))
        ctx.check("nothing held for any of them", not any(builder.pending(rig.state, f"workflows-{n}") for n in ("half-done", "no-task")))
    with CrewRig() as rig:  # not trusted: the plan is kept in Halo's home
        rig.studio()
        _plan(rig, trusted=False)
        st, r = _setup(rig)
        ctx.check(f"a plan under Halo's home: 409 with the line: {st} {r}", (st, r.get("error")) == (409, W.SETUP_HOME)
                  and not builder.pending(rig.state, "workflows-plan1"))


@test
def test_the_made_workflows_first_request_holds_the_plan_and_another_is_unchanged(ctx: Ctx):
    from halo_harness.crew import runner, store
    from tests.test_step_runner import Fake
    with CrewRig() as rig:
        rig.studio()
        w = _plan(rig)
        st, r = _setup(rig)
        rig.api("POST", "builder/apply", {"conversation_id": "workflows-plan1", "change_ids": [c["id"] for c in r["changes"]]})
        wf = store.load("workflow", "plan-shop-price-list", state_dir=rig.state)
        resolve = lambda n: store.load("agent", n, cwd=rig.proj, state_dir=rig.state)  # noqa: E731
        fake = Fake()
        res = runner.run(wf, "Build the plan shop-price-list: a price list for the shop.", resolve=resolve, backend=fake)
        first = fake.calls[0][1] if fake.calls else ""
        md = __import__("halo_harness.crew.plan_setup", fromlist=["x"]).plan_md(w, "shop-price-list")
        ctx.check(f"the run's first request names the plan and says read it first: {first[:300]!r}",
                  fake.calls[0][0] == "coder" and f"Read the plan first: {md}" in first and "step 1 \"t1 Read the price feed\"" in first)
        ctx.check(f"every step ran, the reviewer and the tester last, then the tester's check (package T): {res.state} "
                  f"{[n for n, _p in fake.calls][-3:]}", [n for n, _p in fake.calls][-3:] == ["reviewer", "tester", "tester"]
                  and fake.calls[-1][1].startswith("A check after the step \"Test\""))
        code = store.load("workflow", "code", state_dir=rig.state, scope="starter")
        fake = Fake()
        runner.run(code, "fix the discount", resolve=resolve, backend=fake)
        ctx.check(f"another workflow's first request is unchanged byte for byte: {fake.calls[0][1]!r}", fake.calls[0][1] == (
            "You are coder, working on step 1 \"Make the change\" of the workflow code (Make a change, test it,"  # 3.6.0.32 W ruling 5
            " hand back the report.).\n\nThe request:\nfix the discount\n\nYou get: the task (from the request above).\n\n"
            "Hand on the diff and the test result: end your reply with it, plainly."))


REVIEW_AS_SHIPPED = ("# Ships with Halo (3.6.0.0): read-only; Copy makes yours.\nformat: workflow/1\nname: review\n"
                     "for: 'Review a change: one line per problem.'\nsteps:\n- name: Review\n  agents:\n  - reviewer\n"
                     "  gets: the diff\n  hands: the problems\n- name: Test\n  agents:\n  - tester\n  gets: the diff\n"
                     "  hands: the failures\n  when: always\nown_copy: false\n")


TEST_UNTIL = 'every line under "Done when" in the plan holds, and the tests pass'  # planner_words.SETUP_TEST_UNTIL


@test
def test_a_made_plan_workflow_ends_with_the_testers_check_and_its_answer_counts(ctx: Ctx):
    """Package T ruling 2: the made workflow's copy of the shipped review's Test step asks the tester once whether the
    plan's own acceptance holds (W.SETUP_TEST_UNTIL); through `halo workflows run`: the coder says yes and the tester
    no -> not met, not a success, exit 2; the tester yes -> a success, exit 0. The shipped `review` file is byte for
    byte what it was, and a made workflow already applied (his file, in the old shape) is never rewritten."""
    from halo_harness.crew import store
    from halo_harness.crew import planner_words as W
    from halo_harness.workflows_cli import cmd_workflows
    from tests.helpers.mock_openai import SCENARIOS
    from tests.test_crew_flow_run import _asked, _responder
    from tests.test_crew_own_copy import _cli
    shipped = store.SHIPPED / "workflows" / "review.yaml"
    ctx.check("the shipped review is byte for byte what it was", shipped.read_bytes() == REVIEW_AS_SHIPPED.encode("utf-8"))
    for tester, rc_want, words in (("no: a line of Done when does not hold", 2, "task: not met · verified: self-reported · not a success"),
                                   ("yes: every line holds, 12 passed", 0, "task: met · verified: self-reported · a success")):
        with CrewRig() as rig:
            rig.studio()
            _plan(rig)
            st, r = _setup(rig)
            rig.api("POST", "builder/apply", {"conversation_id": "workflows-plan1", "change_ids": [c["id"] for c in r["changes"]]})
            wf = store.load("workflow", "plan-shop-price-list", state_dir=rig.state) or {}
            last = (wf.get("steps") or [{}])[-1]
            seen: list = []
            SCENARIOS["crew-try"] = _responder(seen, 1, tester)
            rc, out, _err = _cli(cmd_workflows, ["run", "plan-shop-price-list", "Build the plan shop-price-list."], rig.proj)
            got = _asked(seen)
            said = "said no" if rc_want else "said yes"
            ctx.check(f"the coder yes, the tester {tester.split(':')[0]}: exit {rc_want}, {words!r}; got {rc} {got}\n{out[:1400]}",
                      rc == rc_want and words in out and got[-2:] == [("tester", 'step 4 "Test"'), ("tester", "check")]
                      and f'step 4 Test: ran to its end · tester · 1 round(s), tester {said} to the check ("{TEST_UNTIL}")' in out)
            ctx.check(f"the made workflow's last step is the tester's, with the check asked once: {last}",
                      last.get("agents") == ["tester"] and last.get("when") == "always"
                      and last.get("repeat") == {"until": TEST_UNTIL, "max": 1})
    ctx.check(f"the words say the plan's own acceptance in one line: {getattr(W, 'SETUP_TEST_UNTIL', None)!r}",
              getattr(W, "SETUP_TEST_UNTIL", None) == TEST_UNTIL)
    with CrewRig() as rig:
        rig.studio()
        w = _plan(rig)
        old = _wanted(w, "shop-price-list", "plan-shop-price-list", "a price list for the shop")
        old["steps"][-1].pop("repeat")
        _save(rig, "workflow", old)
        path = store.path_for("workflow", "plan-shop-price-list", state_dir=rig.state)
        before = path.read_bytes()
        st, v = rig.api("GET", "planner/plan/shop-price-list")
        st2, r2 = _setup(rig)
        ctx.check(f"his made workflow stays his: made, a setup refused, the file untouched: {v.get('setup')} {st2}",
                  (v.get("setup") or {}).get("made") is True and st2 == 409 and path.read_bytes() == before)


# 3.6.0.32 W-C1 (ruling 7: no request grows): the Builder box's context in a fresh home is the base's (561da9bc), byte
# for byte, but for code's shorter `for` (ruling 5). The three workflows of 3.6.0.32 are not in it.
BASE_CONTEXT = {"len": 3049, "sha256_16": "8eb6dceb65f832ed"}


@test
def test_the_builder_box_context_in_a_fresh_home_is_the_bases_byte_for_byte(ctx: Ctx):
    import hashlib
    with CrewRig() as rig:
        from halo_harness.crew import builder
        text = builder.context(rig.proj, None, {}, "", [])
    named = [n for n in ("test-first", "bug-fix", "idea-check") if n in text]
    ctx.check(f"none of the three new workflows is in the Builder box's context, got {named}", named == [])
    base = text.replace("for: Make a change, test it, hand back the report.",
                        "for: Make a change in its own copy, test it, hand back the report.").encode("utf-8")
    got = {"len": len(base), "sha256_16": hashlib.sha256(base).hexdigest()[:16]}
    ctx.check(f"with code's old `for`, the context is the base's byte for byte: {got} vs {BASE_CONTEXT}", got == BASE_CONTEXT)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
