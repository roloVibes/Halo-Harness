"""tests.test_builder_flows -- Halo 3.6.0.0 R1: the builder's preview / apply / undo and its cap, through Studio's own
routes (studio/builder_api.py) with a scripted fake model (tests/helpers/crew_rig.py `scripted`), and one turn through
the repo's fake provider (the mock upstream) to show the real call path.

1. "make a security gate": the preview's lines -- the agent itself ticked, every line that lets it do more (a connected
   tool, run commands, change files, works on its own) unticked; Apply with what came ticked writes an agent that only
   reads and asks before changes; no route, no reply pre-ticks a widening line;
2. ticking one widening line writes that one; Undo puts every touched file back byte for byte (a made file goes);
3. a change, a copy, a delete (not while a workflow names the agent: the reply says which), a choice question;
4. Write it for me: an unsaved agent's draft comes back as a `fill` line (nothing written), a saved one's as a change;
5. the cap: a turn stops at it, the next request answers 429 with the one line, the meta says so; apply knows only its
   preview's ids and needs the owner's proof;
6. one turn through the mock upstream (no CALLER): its reply, its cost added to the day.
7. 3.6.0.28 P1, Plan a project (crew/planner*.py, studio/planner_api.py) on the same call path with the planner's
   stand-in (tests/helpers/planner_fake.py): replies read and mended, rounds, you decide, never twice, the cap, a
   call killed in flight, the record cut at any byte, where it writes, .tmp, same bytes, no model, the routes.
Run: python -m tests.test_builder_flows
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.crew_rig import DRAFT, CrewRig  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _ask(rig, text: str, cid: str, selection=None):
    return rig.api("POST", "builder/ask", {"tab": "agents", "text": text, "conversation_id": cid, "selection": selection or {}})


def _agent(rig, name: str) -> dict:
    from halo_harness.crew import store
    return store.read(store.path_for("agent", name, state_dir=rig.state)) or {}


@test
def test_make_an_agent_preview_apply(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        st, r = _ask(rig, "make a security gate", "c1")
        ctx.check(f"200 and a reply, got {st} {r.get('reply')!r}", st == 200 and "security-gate" in r.get("reply", ""))
        rows = r.get("changes") or []
        widen = [c for c in rows if c["widen"]]
        ctx.check(f"one create line, ticked; four widening lines, got {[(c['kind'], c['widen'], c['ticked']) for c in rows]}",
                  [c["kind"] for c in rows][0] == "create" and rows[0]["ticked"] and len(widen) == 4)
        ctx.check("no widening line comes ticked", all(not c["ticked"] for c in widen))
        ctx.check("each says what it lets the agent do", sorted(c["summary"].split(": ", 1)[1] for c in widen) ==
                  ["Change files", "Connected tool: github", "Run commands", "works on its own (your deny rules still hold)"])
        st, got = rig.api("POST", "builder/apply", {"conversation_id": "c1", "change_ids": [c["id"] for c in rows if c["ticked"]]})
        a = _agent(rig, "security-gate")
        ctx.check(f"applied: the agent reads and asks before changes, got {st} {a}", st == 200 and a.get("uses") == ["read"]
                  and a.get("careful") == "ask-changes" and got.get("undo_id"))
        ctx.check("the preview is gone after Apply", rig.api("POST", "builder/apply", {"conversation_id": "c1", "change_ids": []})[0] == 409)


@test
def test_a_ticked_widening_line_and_undo(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        _st, r = _ask(rig, "make a security gate", "c2")
        rows = r["changes"]
        bash = next(c for c in rows if c["summary"].endswith("Run commands"))
        ids = [c["id"] for c in rows if c["ticked"]] + [bash["id"]]
        _st, got = rig.api("POST", "builder/apply", {"conversation_id": "c2", "change_ids": ids})
        ctx.check(f"the ticked one is written, the others not, got {_agent(rig, 'security-gate').get('uses')}",
                  _agent(rig, "security-gate").get("uses") == ["read", "bash"])
        from halo_harness.crew import store
        path = store.path_for("agent", "security-gate", state_dir=rig.state)
        before = path.read_bytes()
        _st, r = _ask(rig, "give yourself more", "c3")
        ctx.check("a change to another agent first needs it", r["changes"] == [])
        st, u = rig.api("POST", "builder/undo", {"undo_id": got["undo_id"]})
        ctx.check(f"Undo of a create: the file is gone, got {st} {u}", st == 200 and not path.exists())
        store.write_text(path, before.decode("utf-8"))
        _st, r = rig.api("POST", "builder/ask", {"tab": "agents", "text": "write the instructions for security-gate", "conversation_id": "c4"})
        _st, got = rig.api("POST", "builder/apply", {"conversation_id": "c4", "change_ids": [c["id"] for c in r["changes"]]})
        ctx.check("a saved agent's draft is written", _agent(rig, "security-gate").get("instructions") == DRAFT)
        rig.api("POST", "builder/undo", {"undo_id": got["undo_id"]})
        ctx.check("Undo puts the file back byte for byte", path.read_bytes() == before)
        ctx.check("an undo id once only", rig.api("POST", "builder/undo", {"undo_id": got["undo_id"]})[0] == 404)


@test
def test_change_copy_remove_and_a_question(ctx: Ctx):
    from halo_harness.crew import store
    from halo_harness.crew import tools
    with CrewRig() as rig:
        rig.studio()
        ctxd = {"cwd": rig.proj, "state_dir": rig.state, "selection": {}, "draft": lambda n, d: ("x", 0.0)}
        copy = tools.run("agent_copy", {"name": "reviewer", "new_name": "my-reviewer"}, ctxd)
        ctx.check(f"a copy of a starter: one create line (it only reads), got {[c['summary'] for c in copy['rows']]}",
                  len(copy["rows"]) == 1 and copy["rows"][0]["op"]["op"] == "copy")
        from halo_harness.crew import changes
        changes.apply(copy["rows"], [copy["rows"][0]["id"]], cwd=rig.proj, state_dir=rig.state)
        # 3.6.0.0 R5 fix: the starter reviewer says its needs (reasoning); a fixed model goes with none
        ch = tools.run("agent_change", {"name": "my-reviewer", "fields": {"model": "or:mock/x", "needs": [], "uses": ["edit"]}}, ctxd)
        kinds = sorted((c["summary"], c["widen"]) for c in ch["rows"])
        ctx.check(f"model and needs (not widening), edit added (widening), read dropped (not), got {kinds}",
                  [w for _s, w in kinds].count(True) == 1 and len(kinds) == 4)
        wf = {"format": "workflow/1", "name": "ship", "for": "x", "steps": [{"name": "a", "agents": ["my-reviewer"]}]}
        store.write_text(store.path_for("workflow", "ship", state_dir=rig.state), store.dump(wf))
        rm = tools.run("agent_remove", {"name": "my-reviewer"}, ctxd)
        ctx.check(f"not while a workflow names it, and the reply says which, got {rm['text']!r}", rm["rows"] == [] and "workflow ship" in rm["text"])
        st, r = rig.api("DELETE", "crew/agent/my-reviewer")
        ctx.check(f"the page's Delete says the same, got {st} {r}", st == 409 and "workflow ship" in r.get("error", ""))
        _st, q = _ask(rig, "which reviewer should check the build", "c5")
        ctx.check(f"a choice question, its recommendation first, got {q.get('question')}",
                  (q.get("question") or {}).get("choices", [""])[0].startswith("my-reviewer (recommended"))


@test
def test_write_it_for_me_on_an_unsaved_agent_fills_the_form(ctx: Ctx):
    with CrewRig() as rig:
        rig.studio()
        sel = {"agent": "fresh-one", "unsaved": {"name": "fresh-one", "does": "Checks the totals of receipts."}}
        _st, r = _ask(rig, "write the instructions for fresh-one from what it does", "c6", sel)
        rows = r["changes"]
        ctx.check(f"one fill line with the draft, got {rows}", len(rows) == 1 and rows[0]["kind"] == "fill" and rows[0]["fill"]["value"] == DRAFT)
        st, got = rig.api("POST", "builder/apply", {"conversation_id": "c6", "change_ids": [rows[0]["id"]]})
        ctx.check(f"nothing written, the text handed to the form, got {got}", st == 200 and got["wrote"] == [] and got["filled"][0]["value"] == DRAFT)


@test
def test_the_cap_and_the_owner(ctx: Ctx):
    from halo_harness.crew import builder_cap
    from halo_harness.theme import set_config_value
    with CrewRig() as rig:
        rig.studio()
        set_config_value(builder_cap.CAP_KEY, 0.01)
        st, r = _ask(rig, "make a security gate", "c7")
        ctx.check(f"the turn stops at the cap after one call, got {st} {r.get('reply')!r}", st == 200 and r.get("capped") and r["reply"].startswith("Today's builder cap ($0.01) is reached"))
        st, r = _ask(rig, "make a security gate", "c8")
        ctx.check(f"the next request: 429 and the line, no model call, got {st}", st == 429 and "Settings -> Studio -> Builder" in r.get("error", ""))
        ctx.check("the meta says so", rig.api("GET", "builder")[1].get("reached") is True)
        set_config_value(builder_cap.CAP_KEY, 1.0)
        _st, r = _ask(rig, "make a security gate", "c9")
        st, bad = rig.api("POST", "builder/apply", {"conversation_id": "c9", "change_ids": ["cdeadbeef"]})
        ctx.check(f"an id not in the preview: 422, got {st}", st == 422)
        st, _x = rig.api("POST", "builder/apply", {"conversation_id": "c9", "change_ids": [r["changes"][0]["id"]]}, owner=False)
        ctx.check(f"without the owner's proof: 403, got {st}", st == 403)
        ctx.check("the text of a request cannot raise the cap: no tool for it", not any("cap" in n for n in __import__("halo_harness.crew.tools", fromlist=["TOOLS"]).TOOLS))


@test
def test_one_turn_through_the_mock_upstream(ctx: Ctx):
    from halo_harness.crew import builder
    from halo_harness.theme import set_config_value
    from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
    from tests.helpers.session_rig import text_step
    with CrewRig() as rig:
        builder.CALLER = None
        SCENARIOS["crew-builder"] = ScriptedTurns([text_step(json.dumps({"reply": "Hello from the mock."}))])
        try:
            set_config_value("studio.builder.model", "or:mock/crew-builder")
            out = builder.turn(rig.state, rig.proj, "agents", {}, "hello", "c10", [])
            ctx.check(f"the reply came through the provider, got {out.get('reply')!r}", out.get("reply") == "Hello from the mock.")
            ctx.check(f"its cost is on the day's spend, got {out['meta']}", out["meta"]["spent_usd"] > 0 and out["meta"]["model"] == "or:mock/crew-builder")
        finally:
            SCENARIOS.pop("crew-builder", None)


# ---- 3.6.0.28 P1: Plan a project (crew/planner*.py, studio/planner_api.py), on the builder's call path -------------

def _plan_rig(rig, fake=None, model="or:mock/crew-try"):
    """The rig's builder CALLER becomes the planner's stand-in (tests/helpers/planner_fake.py) and the planner's model
    is picked; the stand-in is returned (its `calls`)."""
    from halo_harness.crew import builder
    from halo_harness.theme import set_config_value
    from tests.helpers.planner_fake import Fake
    fake = fake or Fake()
    builder.CALLER = fake
    if model:
        set_config_value("studio.planner.model", model)
    return fake


def _settled(rig, name: str, seconds: float = 60.0) -> dict:
    """The plan's view once no call runs for it (a budget for the slow Windows runner; it ends at once when done)."""
    import time
    end = time.monotonic() + seconds
    while True:
        st, v = rig.api("GET", f"planner/plan/{name}")
        if st != 200 or v.get("state") != "asking" or time.monotonic() > end:
            return v
        time.sleep(0.05)


def _start(rig, goal="a price list for the shop", depth="standard"):
    st, v = rig.api("POST", "planner/start", {"goal": goal, "depth": depth})
    return st, (_settled(rig, v["name"]) if st == 200 else v)


def _answers(view, *kinds) -> list:
    out = []
    for q, k in zip(view["round"]["questions"], kinds):
        out.append({"id": q["id"], **({"pick": 0} if k == "pick" else {"decide": True} if k == "decide" else {"words": k})})
    return out


@test
def test_planner_reads_a_cut_fenced_wrapped_or_repeated_reply_and_refuses_junk_whole(ctx: Ctx):
    from halo_harness.crew import planner, planner_words as W
    from tests.helpers.planner_fake import reply, shaped
    st = planner.replay([{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5}])
    whole = reply(planner.record(st))
    for shape, note in (("fenced", W.NOTE_FENCED), ("wrapped", W.NOTE_WRAPPED), ("repeated", W.NOTE_REPEATED)):
        got = planner.take(st, shaped(whole, shape))
        ctx.check(f"{shape}: one round of three questions, the note said: {got.get('notes')}",
                  got["e"] == "round" and len(got["questions"]) == 3 and note in got["notes"])
    got = planner.take(st, shaped(whole, "cut"))
    ctx.check(f"cut in its second question: the first, whole, and nothing half taken: {got.get('questions')}",
              got["e"] == "round" and [q["text"] for q in got["questions"]] == [whole["questions"][0]["q"]]
              and got["questions"][0]["options"] == whole["questions"][0]["options"] and W.NOTE_CUT in got["notes"])
    got = planner.take(st, shaped(whole, "junk"))
    ctx.check(f"no JSON: refused whole with one line: {got}", got["e"] == "stopped"
              and got["line"] == W.REFUSED.format(why=W.WHY_NO_JSON))


@test
def test_planner_a_quick_plan_is_one_round_and_you_decide_is_an_assumption(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        fake = _plan_rig(rig)
        st, v = _start(rig, depth="quick")
        ctx.check(f"started, one round on the page: {st} {v.get('state')} {v.get('rounds_max')}",
                  st == 200 and v["state"] == "answering" and v["rounds_max"] == 1 and len(v["round"]["questions"]) == 3)
        q = v["round"]["questions"][2]
        st, v = rig.api("POST", f"planner/plan/{v['name']}/answer",
                        {"round": 1, "answers": _answers(v, "pick", "only the staff", "decide")})
        v = _settled(rig, v["name"])
        plan = v["plan"]
        ctx.check(f"quick: after one round the plan's last write, then done: {v['state']} {v['line']!r}",
                  v["state"] == "done" and v["line"].startswith("The plan is finished: 2 known, 0 open, 1 assumed")
                  and [c[1].split("NOW: ", 1)[1][:6] for c in fake.calls] == ["round ", "finish"])
        ctx.check(f"you decide: an assumption with the recommended option: {plan['assumptions']}",
                  plan["assumptions"] == [{"question": q["text"], "took": q["options"][0], "why": q["why"]}])
        ctx.check(f"his own words are a decision: {plan['decisions'][1]}", plan["decisions"][1]["chosen"] == "only the staff")
        ctx.check("the line names nothing that is not a word of the engine", v["line"] == W.DONE.format(known=2, open=0, assumed=1))
        how = dict(fake.calls[0][2])  # after the check (C6): the session is built in Studio's folder, as his is
        ctx.check(f"each call on the builder's one path, asked as a session, in Studio's folder: {how}",
                  {k: x for k, x in how.items() if k != "cwd"} == {"max_tokens": 3000, "as_session": True}
                  and Path(how.get("cwd") or "").resolve() == rig.proj.resolve())


@test
def test_planner_never_asks_the_same_question_twice_when_the_model_repeats_itself(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    from tests.helpers.planner_fake import Fake
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig, Fake(shape="same"))
        st, v = _start(rig)
        texts = [q["text"] for q in v["round"]["questions"]]
        rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "pick", "pick")})
        v = _settled(rig, v["name"])
        ctx.check(f"round 2 was the same three again: refused, the plan as it was: {v['state']} {v['line']!r}",
                  v["state"] == "stopped" and v["line"] == W.REFUSED.format(why=W.WHY_ALL_ASKED) and v["round_n"] == 1)
        ctx.check("the questions on the page are round 1's, once each", [q["text"] for q in v["round"]["questions"]] == texts)


@test
def test_planner_the_cap_stops_with_one_line_and_nothing_is_called(ctx: Ctx):
    from halo_harness.crew import planner_cap, planner_words as W
    from halo_harness.theme import set_config_value
    with CrewRig() as rig:
        rig.studio()
        fake = _plan_rig(rig)
        set_config_value(planner_cap.CAP_KEY, 0.0)
        st, r = rig.api("POST", "planner/start", {"goal": "a price list", "depth": "standard"})
        ctx.check(f"a cap of 0: 429, the line, no plan, no call: {st} {r.get('error')!r}",
                  st == 429 and r["error"].startswith("The next call (about $") and not fake.calls)
        set_config_value(planner_cap.CAP_KEY, 1.0)
        st, v = _start(rig)
        set_config_value(planner_cap.CAP_KEY, 0.02)  # what the first call cost: the cap is reached
        rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "pick", "pick")})
        v = _settled(rig, v["name"])
        ctx.check(f"the cap: one line, one call only: {v['line']!r} calls {len(fake.calls)}",
                  v["state"] == "stopped" and v["line"] == W.CAP_REACHED.format(cap=0.02, spent=0.02) and len(fake.calls) == 1)
        ctx.check(f"the head says the spend and the cap: {v['head']['spent_words']} {v['head']['at_cap']}",
                  v["head"]["spent_words"] == "$0.0200" and v["head"]["at_cap"] is True)


@test
def test_planner_a_call_killed_in_flight_is_counted_once_and_stop_drops_the_reply(ctx: Ctx):
    import subprocess
    import threading
    from halo_harness.crew import plan_store, planner_cap, planner_words as W
    from tests.helpers.planner_fake import CALL_USD, Fake
    with CrewRig() as rig:
        w = plan_store.where(rig.proj, rig.state)
        path = planner_cap.path_of(w, "killed")
        dead = subprocess.Popen(["git", "--version"], stdout=subprocess.DEVNULL)
        dead.wait(30)
        planner_cap.charge(path, 0.25)
        rec = __import__("json").loads(path.read_text(encoding="utf-8"))
        for p in rec["pending"].values():  # as another Studio left it: its process is gone
            p.update(pid=dead.pid, boot="another-studio")
        path.write_text(__import__("json").dumps(rec), encoding="utf-8")
        seen = [planner_cap.spent(path) for _ in range(3)]
        rec = __import__("json").loads(path.read_text(encoding="utf-8"))
        ctx.check(f"the killed call counts its charge once, read three times: {seen} {rec}",
                  seen == [0.25, 0.25, 0.25] and rec["settled"] == 0.25 and not rec["pending"])
        rig.studio()
        gate = threading.Event()
        fake = _plan_rig(rig, Fake(hold=gate))
        st, v = rig.api("POST", "planner/start", {"goal": "a price list", "depth": "standard"})
        fake.entered.wait(30)
        st, v = rig.api("POST", f"planner/plan/{v['name']}/stop", {})
        ctx.check(f"Stop: the wait ends at once, one line: {st} {v.get('state')} {v.get('line')!r}",
                  st == 200 and v["state"] == "stopped" and v["line"] == W.STOPPED)
        spend = planner_cap.path_of(plan_store.where(rig.proj, rig.state), v["name"])
        gate.set()
        import time
        end = time.monotonic() + 30
        while planner_cap._read(spend)["pending"] and time.monotonic() < end:  # noqa: SLF001
            time.sleep(0.05)
        v2 = rig.api("GET", f"planner/plan/{v['name']}")[1]
        ctx.check(f"the reply that came after Stop was dropped, the billed call counted once: {v2['head']['spent_usd']}",
                  v2["state"] == "stopped" and v2["round"] is None and v2["head"]["spent_usd"] == CALL_USD)


@test
def test_planner_the_record_cut_at_any_byte_reads_back_to_the_last_whole_answer(ctx: Ctx):
    from halo_harness.crew import plan_store, planner
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        st, v = _start(rig)
        rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "decide", "x y")})
        v = _settled(rig, v["name"])
        path = plan_store.journal(plan_store.where(rig.proj, rig.state), v["name"])
        data = path.read_bytes()
        whole = plan_store.read(path)
        bad = []
        cut = path.with_name("cut.jsonl")
        for k in range(len(data) + 1):
            cut.write_bytes(data[:k])
            got = plan_store.read(cut)
            want = whole[:data[:k].count(b"\n")]
            if got != want or planner.replay(got)["state"] != planner.replay(want)["state"]:
                bad.append(k)
        ctx.check(f"{len(data) + 1} cuts, each reads back to its last whole line: bad at {bad[:5]}",
                  not bad and len(whole) == 4)
        cut.write_bytes(data[:len(data) - 7])
        plan_store.append(cut, {"e": "again"})
        ctx.check("a line added after a cut never joins the broken one",
                  [e["e"] for e in plan_store.read(cut)] == [e["e"] for e in whole[:-1]] + ["again"])


@test
def test_planner_writes_nothing_into_the_home_folder_or_an_untrusted_one(ctx: Ctx):
    from halo_harness.crew import plan_store
    from halo_harness.crew import planner_words as W
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        st, v = _start(rig)
        where = next(x["text"] for x in v["head"]["lines"] if x["key"] == "where")
        ctx.check(f"untrusted: nothing in the folder, the head says where: {where!r}",
                  not (rig.proj / ".halo").exists() and where.startswith("Files: ~/.halo/plans/")
                  and where.endswith(W.WHERE_UNTRUSTED.split("}", 1)[1])
                  and (rig.state / "plans").is_dir() and v["files"]["in_project"] is False)
        trust(rig.proj)
        st, v = _start(rig, goal="a stock count")
        w = plan_store.where(rig.proj, rig.state)
        ctx.check(f"trusted: plan.yaml and plan.md in the project, .gitignore `*`, the talk in Halo's home only: {v['files']}",
                  (rig.proj / ".halo/plans/a-stock-count/plan.yaml").is_file() and (rig.proj / ".halo/plans/a-stock-count/plan.md").is_file()
                  and (rig.proj / ".halo/plans/.gitignore").read_text() == "*\n" and not list(rig.proj.rglob("*.jsonl"))
                  and plan_store.journal(w, "a-stock-count").is_file() and v["files"]["plan_yaml"] == ".halo/plans/a-stock-count/plan.yaml")
    with CrewRig() as rig:
        rig.proj = rig.root  # Studio in the home folder
        rig.studio()
        _plan_rig(rig)
        trust(rig.root)
        before = sorted(p.name for p in rig.root.iterdir())
        st, v = _start(rig)
        where = next(x["text"] for x in v["head"]["lines"] if x["key"] == "where")
        ctx.check(f"the home folder: nothing written into it but Halo's own home, the head says so: {where!r}",
                  sorted(p.name for p in rig.root.iterdir()) == before and "this is your home folder" in where
                  and not (rig.state / "plans" / ".gitignore").exists() and v["files"]["plan_yaml"].startswith("~/.halo/plans/"))


@test
def test_planner_a_tmp_a_kill_left_is_swept_and_never_read_as_a_plan(ctx: Ctx):
    from halo_harness.crew import plan_store
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        trust(rig.proj)
        st, v = _start(rig)
        w = plan_store.where(rig.proj, rig.state)
        folder = w["plans"] / v["name"]
        left = [folder / ".plan.yaml.123.tmp", w["talk"] / f".{v['name']}.spend.json.9.tmp", w["talk"] / ".ghost.jsonl.5.tmp"]
        for p in left:
            p.write_text("{half", encoding="utf-8")
        st, idx = rig.api("GET", "planner")
        rig.api("GET", f"planner/plan/{v['name']}")
        ctx.check(f"listed and opened: every .tmp gone, no plan made of one: {[r['name'] for r in idx['plans']]}",
                  not any(p.exists() for p in left) and [r["name"] for r in idx["plans"]] == [v["name"]])


@test
def test_planner_the_same_answers_give_the_same_bytes(ctx: Ctx):
    from tests.helpers.trust_dir import trust
    got = []
    for _i in range(2):
        with CrewRig() as rig:
            rig.studio()
            _plan_rig(rig)
            trust(rig.proj)
            st, v = _start(rig)
            rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "decide", "no")})
            v = _settled(rig, v["name"])
            rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 2, "answers": _answers(v, "pick"), "enough": True})
            v = _settled(rig, v["name"])
            d = rig.proj / ".halo" / "plans" / v["name"]
            got.append(((d / "plan.yaml").read_bytes(), (d / "plan.md").read_bytes(), v["state"]))
    ctx.check(f"two homes, the same answers: plan.yaml and plan.md byte for byte ({len(got[0][0])} and {len(got[0][1])} bytes)",
              got[0] == got[1] and got[0][2] == "done" and b"\r\n" not in got[0][0])
    ctx.check("Enough with two questions left: both are open", got[0][0].count(b"\n- ") >= 2 and b"open:\n- " in got[0][0])


@test
def test_planner_with_no_model_picked_nothing_is_called(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    with CrewRig() as rig:
        rig.studio()
        fake = _plan_rig(rig, model="")
        st, idx = rig.api("GET", "planner")
        keys = [x["key"] for x in idx["head"]["lines"]]
        ctx.check(f"the head: pick a model, and no money line: {keys}",
                  idx["head"]["lines"][0]["text"] == W.MODEL_NONE and keys == ["model", "where", "talk", "read"])
        st, r = rig.api("POST", "planner/start", {"goal": "a price list", "depth": "quick"})
        ctx.check(f"start: 409 and the line, no plan, no call: {st} {r.get('error')!r}",
                  st == 409 and r["error"] == W.MODEL_NONE and not fake.calls and not rig.api("GET", "planner")[1]["plans"])


@test
def test_planner_a_placeholder_never_passes_as_content(ctx: Ctx):
    from halo_harness.crew import plan_doc
    plan = plan_doc.apply(plan_doc.empty("p", "a price list"), {
        "principles": ["TBD", "Prices are read, never typed"], "risks": ["to be decided"],
        "tasks": [{"title": "Read the feed", "files": ["shop/feed.py", "/etc/passwd", "../x.py", "C:\\x\\y.py"], "check": "TBD"},
                  {"title": "TODO", "files": ["a.py"], "check": "x"}]})
    ctx.check(f"TBD and 'to be decided' are not content: {plan['principles']} {plan['risks']}",
              plan["principles"] == ["Prices are read, never typed"] and plan["risks"] == [])
    ctx.check(f"a task's TBD check is empty and named; a file outside the project left out: {plan['tasks']}",
              plan["tasks"] == [{"id": "t1", "title": "Read the feed", "files": ["shop/feed.py"], "check": "", "needs": []}]
              and "Task t1 (Read the feed): no check." in plan["problems"])


@test
def test_planner_routes_refuse_a_missing_or_wrong_token_another_origin_and_no_owner(ctx: Ctx):
    from halo_harness.studio.owner_proof import HEADER, NEEDS_OWNER, header_for
    from tests.helpers.kept_http import request
    with CrewRig() as rig:
        rig.studio()
        port, good = rig.server.server_address[1], rig.server.token
        bad = []
        for path in ("planner/start", "planner/plan/a-plan/answer", "planner/plan/a-plan/again", "planner/plan/a-plan/stop",
                     "planner/plan/a-plan/setup",  # 3.6.0.29 P2: the setup is a write of its own
                     "planner/plan/a-plan/review", "planner/plan/a-plan/rule"):  # 3.6.0.30 P3: the review and a ruling
            body = b"{}"
            base = {"Content-Type": "application/json", HEADER: header_for(rig.server)}
            for why, heads, want in (("no token", base, 401), ("wrong token", {**base, "Authorization": "Bearer nope"}, 401),
                                     ("another origin", {**base, "Authorization": "Bearer " + good, "Origin": "http://evil.example"}, 403),
                                     ("no owner proof", {"Content-Type": "application/json", "Authorization": "Bearer " + good}, 403)):
                st, data, _h = request(port, "POST", "/api/" + path, body, heads, timeout=30, who=good)
                err = __import__("json").loads(data.decode("utf-8") or "{}").get("error", "")
                ok = st == want and (why != "another origin" or err == "foreign origin") and (why != "no owner proof" or err == NEEDS_OWNER)
                if not ok:
                    bad.append(f"{path} {why}: {st} {err[:40]}")
        ctx.check(f"every planner write refused four ways: {bad}", not bad)
    from halo_harness.studio import planner_api
    from halo_harness.studio.api import Request
    posts = [(p, fn) for m, p, fn in planner_api.ROUTES if m == "POST"]
    got = [fn(Request("POST", p, {}, {"goal": "x"}, Path("."), Path("."), params={"name": "a-plan"}))[0] for p, fn in posts]
    ctx.check(f"each write handler refuses a request without the owner's proof itself: {got}", len(posts) == 7 and got == [403] * 7)


@test
def test_studio_reads_a_refused_posts_body_before_it_answers(ctx: Ctx):
    """A POST refused for its token or its origin was answered, and the connection closed, with its body unread. On
    Windows a close with unread bytes aborts the client's connection: now and then it reads a reset where the 401
    should be (the routes test above met it). The body is read first, as the owner-proof refusal always did: while a
    part of the body is still to come the server does not answer; once it came, the refusal arrives whole."""
    import socket
    from halo_harness.studio.owner_proof import HEADER, header_for
    nl = "\r\n"
    with CrewRig() as rig:
        rig.studio()
        port, good = rig.server.server_address[1], rig.server.token
        got = []
        for why, heads, want in (("wrong token", ["Authorization: Bearer nope"], b"HTTP/1.1 401"),
                                 ("another origin", ["Authorization: Bearer " + good, "Origin: http://evil.example"], b"HTTP/1.1 403")):
            lines = ["POST /api/planner/start HTTP/1.1", f"Host: 127.0.0.1:{port}", *heads, f"{HEADER}: {header_for(rig.server)}",
                     "Content-Type: application/json", "Content-Length: 12", "", ""]
            s = socket.create_connection(("127.0.0.1", port), timeout=20)
            try:
                s.sendall(nl.join(lines).encode("ascii") + b'{"goal"')  # 7 of the 12 bytes of the body
                s.settimeout(0.7)
                try:
                    early = s.recv(4096)  # the old server answered here, the rest of the body never read
                except socket.timeout:
                    early = b""
                s.settimeout(20)
                s.sendall(b": 1} ")  # the other 5
                late = b""
                while True:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    late += chunk
                got.append((why, early[:12], (early + late)[:12] == want))
            except OSError as e:
                got.append((why, type(e).__name__, False))
            finally:
                s.close()
        ctx.check(f"no answer while the body is still to come; then the refusal, whole: {got}",
                  got == [("wrong token", b"", True), ("another origin", b"", True)])


@test
def test_planner_studio_ended_in_a_call_gives_the_same_question_again(ctx: Ctx):
    import threading
    from halo_harness.crew import planner_job, planner_words as W
    from tests.helpers.planner_fake import Fake
    with CrewRig() as rig:
        rig.studio()
        gate = threading.Event()
        fake = _plan_rig(rig, Fake())
        st, v = _start(rig)
        asked = v["round"]["questions"]
        fake.hold, fake.entered = gate, threading.Event()
        rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "decide", "staff")})
        fake.entered.wait(30)
        planner_job.RUNNING.clear()  # as after a hard kill: the record is all that is left
        v = rig.api("GET", f"planner/plan/{v['name']}")[1]
        ctx.check(f"read back: the same round, his answers kept, one line: {v['state']} {v['line']!r}",
                  v["state"] == "stopped" and v["line"] == W.INTERRUPTED and v["round"]["questions"] == [{**q} for q in asked]
                  and v["round"]["given"] == {asked[0]["id"]: {"pick": 0}, asked[1]["id"]: {"decide": True},
                                              asked[2]["id"]: {"words": "staff"}})
        gate.set()
        fake.hold = None
        st, v = rig.api("POST", f"planner/plan/{v['name']}/again", {})
        v = _settled(rig, v["name"])
        ctx.check(f"Ask again sends the same answers: round 2 on the page: {v['state']} {v['round_n']}",
                  st == 200 and v["state"] == "answering" and v["round_n"] == 2)


@test
def test_planner_system_text_is_halos_own_and_in_budget(ctx: Ctx):
    from halo_harness.crew import planner
    size = len(planner.SYSTEM.encode("utf-8"))
    ctx.check(f"the planner's system text is {size:,} bytes (budget 2,300)", 0 < size <= 2300)
    ctx.check("it says it has not read the project", "You have NOT read their project" in planner.SYSTEM)
    # The words themselves are pinned (the check C11): a change of SYSTEM changes this hash, and then the notes'
    # verbatim copy of the text (briefs' notes.md, "The planner's system text") is updated with it.
    import hashlib
    sha = hashlib.sha256(planner.SYSTEM.encode("utf-8")).hexdigest()
    ctx.check(f"the text is the one the notes give word for word: sha256 {sha}",
              sha == "382ad8e83dbd64a0b10d106f8f5ada884c0c5c781dd44ed75e7ef0aa267d05a6" and size == 1951)


# ---- 3.6.0.28 P1 after the independent check (briefs' check-findings.json C1 to C16) ----------------------------------

def _round_one_record(questions=None, patch=None) -> list:
    """A standard plan's record up to its round 1 (its questions q1..q3; `patch` that round's change of the plan)."""
    qs = questions or [{"id": f"q{i}", "text": t, "why": "w", "options": ["a", "b"]}
                       for i, t in enumerate(("Who uses it?", "When is it done?", "Where does it run?"), 1)]
    return [{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5},
            {"e": "round", "n": 1, "topic": "goal", "questions": qs, "patch": patch or {}}]


def _round_one(questions=None) -> dict:
    """A standard plan answering round 1 (its questions q1..q3), from its record alone."""
    from halo_harness.crew import planner
    return planner.replay(_round_one_record(questions))


@test
def test_planner_tells_questions_and_plan_lines_apart_in_any_script(ctx: Ctx):
    """C1: questions, list items and tasks written in a script that is not Latin are kept apart (a key of '' never
    matches); a repeat is still a repeat."""
    from halo_harness.crew import plan_doc, planner
    st = planner.replay([{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5}])
    ja = {"questions": [{"q": "誰が使いますか？", "why": "a", "options": ["店員", "客"]},
                        {"q": "いつ完成しますか？", "why": "b", "options": ["一週間", "一か月"]},
                        {"q": "どこで動きますか？", "why": "c", "options": ["クラウド", "社内"]}],
          "plan": {"principles": ["価格は一度だけ入力する", "検索は速い"], "tasks": [
              {"title": "価格を読む", "files": ["shop/feed.py"], "check": "pytest"},
              {"title": "一覧を表示する", "files": ["shop/list.py"], "check": "pytest"}]}}
    got = planner.take(st, json.dumps(ja, ensure_ascii=False))
    ctx.check(f"three Japanese questions: three kept, no 'asked again': {len(got.get('questions') or [])} {got.get('notes')}",
              got["e"] == "round" and len(got["questions"]) == 3 and got["notes"] == [])
    q = [{"id": f"q{i}", "text": x["text"], "why": x["why"], "options": x["options"]} for i, x in enumerate(got["questions"], 1)]
    st2 = planner.replay([{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5},
                          {"e": "round", "n": 1, "topic": "goal", "questions": q, "patch": {}},
                          {"e": "answer", "n": 1, "answers": [{"id": x["id"], "pick": 0} for x in q], "enough": False}])
    two = {"questions": [{"q": "誰が使いますか？", "options": ["店員", "客"]}, {"q": "予算はいくらですか？", "options": ["無料", "有料"]},
                         {"q": "データはどこにありますか？", "options": ["CSV", "DB"]}]}
    got = planner.take(st2, json.dumps(two, ensure_ascii=False))
    ctx.check(f"round 2: the repeat left out, the two new kept: {[x['text'] for x in got.get('questions') or []]} {got.get('line')}",
              got["e"] == "round" and [x["text"] for x in got["questions"]] == ["予算はいくらですか？", "データはどこにありますか？"])
    p = plan_doc.apply(st["plan"], ja["plan"])
    ctx.check(f"two principles and two tasks, each with its own files: {p['principles']} {[(t['title'], t['files']) for t in p['tasks']]}",
              p["principles"] == ja["plan"]["principles"]
              and [(t["title"], t["files"]) for t in p["tasks"]] == [("価格を読む", ["shop/feed.py"]), ("一覧を表示する", ["shop/list.py"])])
    p = plan_doc.apply(plan_doc.empty("p", "x"), {"risks": ["???", "!!!"], "principles": ["Café prices", "CAFÉ PRICES"]})
    ctx.check(f"a line with no letters is no key; a case change is the same line: {p['risks']} {p['principles']}",
              p["principles"] == ["Café prices"])


@test
def test_planner_a_word_like_todo_in_real_content_is_kept(ctx: Ctx):
    """C2: a placeholder is the WHOLE field ('TODO', 'TBD', 'to be decided'), or a marker after a label
    ('Database: TBD'); a todo app's own words are content."""
    from halo_harness.crew import plan_doc
    p = plan_doc.apply(plan_doc.empty("p", "x"), {
        "goal": "A todo list app for my team", "in_scope": ["Todo items with due dates"],
        "tasks": [{"title": "Model the todo item", "files": ["app/todo.py"], "check": "pytest tests/test_todo.py"},
                  {"title": "Show the list", "files": ["app/list.py"], "check": "the list shows each todo"}]})
    ctx.check(f"the todo app's goal, scope, tasks and checks are kept: {p['goal']!r} {p['spec']['in_scope']} "
              f"{[(t['title'], t['check']) for t in p['tasks']]}",
              p["goal"] == "A todo list app for my team" and p["spec"]["in_scope"] == ["Todo items with due dates"]
              and [(t["title"], t["check"]) for t in p["tasks"]] == [("Model the todo item", "pytest tests/test_todo.py"),
                                                                      ("Show the list", "the list shows each todo")])
    p = plan_doc.apply(plan_doc.empty("p", "x"), {
        "principles": ["Database: TBD", "Hosting: to be decided", "todo.", "TBD", "FIXME", "Prices are read"],
        "tasks": [{"title": "Read the feed", "files": ["a.py"], "check": "To be determined"}]})
    ctx.check(f"still placeholders: a whole marker, a marker after a label: {p['principles']} {p['tasks'][0]['check']!r}",
              p["principles"] == ["Prices are read"] and p["tasks"][0]["check"] == "")


@test
def test_planner_the_system_texts_own_template_echoed_back_is_not_content(ctx: Ctx):
    """C8: a weak model echoes SYSTEM's template: '<path in the project>', '<a command, or what a person sees>',
    '<one question>' with options '<the one you recommend>' / '<another>' are not content; 'None' as an option is."""
    from halo_harness.crew import plan_doc, planner, planner_words as W
    p = plan_doc.apply(plan_doc.empty("p", "x"), {
        "goal": "...", "principles": ["..."], "done_when": ["..."],
        "tasks": [{"title": "Read the feed", "files": ["<path in the project>", "a/<b>.py"],
                   "check": "<a command, or what a person sees>"}]})
    ctx.check(f"the echoed task has no files and no check, and the plan says so: {p['tasks']} {p['problems']}",
              p["tasks"][0]["files"] == [] and p["tasks"][0]["check"] == "" and p["goal"] == "x"
              and "Task t1 (Read the feed): no files." in p["problems"] and "Task t1 (Read the feed): no check." in p["problems"])
    st = planner.replay([{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5}])
    got = planner.take(st, json.dumps({"questions": [{"q": "<one question>", "why": "<one line: what the answer changes>",
                                                      "options": ["<the one you recommend>", "<another>"]}], "plan": {}}))
    ctx.check(f"an echoed question is no round: {got}", got["e"] == "stopped" and got["line"] == W.REFUSED.format(why=W.WHY_NO_QUESTION))
    got = planner.take(st, json.dumps({"questions": [{"q": "How do people sign in?", "options": ["Password", "None"]},
                                                     {"q": "Who pays?", "options": ["n/a", "The shop"]}]}))
    ctx.check(f"'None' and 'n/a' are options a person may pick: {got.get('questions')}",
              got["e"] == "round" and [x["options"] for x in got["questions"]] == [["Password", "None"], ["n/a", "The shop"]])


@test
def test_planner_an_answer_of_a_wrong_shape_is_refused_with_its_line(ctx: Ctx):
    """C12: an id that is a list or a dict is a 422 line, never a crash; 'enough' is only true; 'round' only a number."""
    from halo_harness.crew import planner, planner_words as W
    st = _round_one()
    bad = []
    for body, want in (({"round": 1, "answers": [{"id": ["q1"], "pick": 0}]}, W.E_ANSWER.format(id=["q1"])),
                       ({"round": 1, "answers": [{"id": {"a": 1}, "pick": 0}]}, W.E_ANSWER.format(id={"a": 1})),
                       ({"round": 1, "answers": [], "enough": "false"}, W.E_MISSING.format(ids="q1, q2, q3")),
                       ({"round": "1", "answers": []}, W.E_ROUND.format(n='"1"', m=1)),
                       ({"round": True, "answers": []}, W.E_ROUND.format(n="true", m=1))):
        try:
            entry, error = planner.answer(st, body)
        except Exception as e:  # noqa: BLE001 -- the red case
            entry, error = None, f"RAISED {type(e).__name__}: {e}"
        if entry is not None or error != want:
            bad.append((body, entry, error))
    ctx.check(f"each wrong shape: no answer line, its own error: {bad}", not bad)
    entry, error = planner.answer(st, {"round": 1, "answers": [], "enough": True})
    ctx.check(f"enough: true still finishes: {entry} {error!r}", entry is not None and entry["enough"] is True)


def _git_line(v) -> str:
    return next((x["text"] for x in v["head"]["lines"] if x["key"] == "git"), "")


@test
def test_planner_the_gitignore_and_the_heads_git_line_say_what_is_true(ctx: Ctx):
    """C3, C4, C9: a plans folder that was already there still gets its .gitignore with the first plan; once he
    deleted it, it is not written again and the head says git sees the plans; opening a plan never rewrites a file he
    changed by hand."""
    from halo_harness.crew import planner_words as W
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        trust(rig.proj)
        (rig.proj / ".halo" / "plans").mkdir(parents=True)
        gi = rig.proj / ".halo" / "plans" / ".gitignore"
        st, idx = rig.api("GET", "planner")
        ctx.check(f"before the first plan, the head says the .gitignore it will write: {_git_line(idx)!r}",
                  _git_line(idx) == W.GIT.format(gitignore=".halo/plans/.gitignore"))
        st, v = _start(rig)
        ctx.check(f"the folder was there: the first plan still writes .gitignore `*`: {gi.exists()} {_git_line(v)!r}",
                  gi.exists() and gi.read_text() == "*\n" and _git_line(v) == W.GIT.format(gitignore=".halo/plans/.gitignore"))
        gi.unlink()
        md = rig.proj / ".halo" / "plans" / v["name"] / "plan.md"
        md.write_text(md.read_text(encoding="utf-8") + "\nMY OWN NOTE\n", encoding="utf-8")
        v = rig.api("GET", f"planner/plan/{v['name']}")[1]
        st2, v2 = _start(rig, goal="a second plan")
        idx = rig.api("GET", "planner")[1]
        ctx.check(f"deleted: not written again (open, a second plan), and the head says git sees them: {_git_line(v)!r} "
                  f"{_git_line(idx)!r}", not gi.exists() and _git_line(v) == W.GIT_SEEN and _git_line(v2) == W.GIT_SEEN
                  and _git_line(idx) == W.GIT_SEEN)
        ctx.check("opening the plan left his line in plan.md", "MY OWN NOTE" in md.read_text(encoding="utf-8"))
        (rig.proj / ".halo" / "plans" / v["name"] / "plan.yaml").unlink()
        rig.api("GET", f"planner/plan/{v['name']}")
        ctx.check("a plan file that is gone is written again when the plan is opened",
                  (rig.proj / ".halo" / "plans" / v["name"] / "plan.yaml").exists())


@test
def test_planner_a_paid_call_with_no_price_and_no_usage_counts_its_estimate(ctx: Ctx):
    """C5: a model Halo has no price for, whose reply says no tokens: the call counts what it was charged before it
    ran, so the plan's cap binds and the head never says $0 for real calls."""
    from halo_harness.crew import planner_cap, planner_words as W
    from halo_harness.theme import set_config_value
    from tests.helpers.planner_fake import reply
    calls = []

    def no_usage(model, system, user, *, state_dir=None, **how):
        calls.append(user)
        return {"text": json.dumps(reply(user)), "cost_usd": None, "local": False}
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig, no_usage)
        set_config_value(planner_cap.CAP_KEY, 0.05)
        st, v = _start(rig, depth="deep")
        for _ in range(7):
            if v.get("state") != "answering":
                break
            rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": v["round"]["n"], "answers": _answers(v, "pick", "pick", "pick")})
            v = _settled(rig, v["name"])
        spent = v["head"]["spent_usd"]
        ctx.check(f"the cap binds: {len(calls)} calls, {spent} spent, {v['state']} {v['line'][:60]!r}",
                  len(calls) < 6 and 0 < spent <= 0.05 and v["state"] == "stopped" and v["line"].startswith("The next call (about $"))
        ctx.check(f"the head names the counted spend: {v['head']['spent_words']!r}",
                  v["head"]["spent_words"] == W.SPENT_UNKNOWN.format(usd=spent) and spent > 0)


@test
def test_planner_the_head_names_the_last_write_and_two_starts_make_two_plans(ctx: Ctx):
    """C10: an answering round that is the depth's last says the next call is the plan's last write; Enough's title
    says a call writes it, at its cost. C13: two Starts of one goal at once make two plans, each with one start line.
    C15: a decision-only model is refused at the start with one line."""
    import threading
    from halo_harness.crew import plan_store, planner_words as W
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        st, v = _start(rig, depth="quick")
        nxt = next((x["text"] for x in v["head"]["lines"] if x["key"] == "next"), "")
        ctx.check(f"quick, round 1 waiting: the next call is the last write: {nxt!r}",
                  v["state"] == "answering" and nxt.startswith("Next: the plan's last write, "))
        st, v = _start(rig, goal="a standard plan")
        nxt = next((x["text"] for x in v["head"]["lines"] if x["key"] == "next"), "")
        ctx.check(f"standard, round 1 of 5: the next round: {nxt!r}", nxt.startswith("Next round: "))
        res = []
        ts = [threading.Thread(target=lambda: res.append(rig.api("POST", "planner/start", {"goal": "twin goal", "depth": "quick"})))
              for _ in range(2)]
        [t.start() for t in ts]
        [t.join(60) for t in ts]
        names = sorted(r.get("name") or "" for _s, r in res)
        w = plan_store.where(rig.proj, rig.state)
        for n in names:
            _settled(rig, n)
        starts = [[e["e"] for e in plan_store.read(plan_store.journal(w, n))].count("start") for n in names if n]
        ctx.check(f"two Starts at once: two plans, one start line each: {[(s, r.get('name'), r.get('error')) for s, r in res]} {starts}",
                  sorted(s for s, _r in res) == [200, 200] and names == ["twin-goal", "twin-goal-2"] and starts == [1, 1])
    from halo_harness.providers.profiles import decision_only_notice
    from halo_harness.studio import planner_api
    from halo_harness.studio.api import Request
    from halo_harness.theme import set_config_value
    judge = "databricks-openjev-qwen35-4b"
    if not decision_only_notice(judge):
        ctx.check("a decision-only endpoint name is known to Halo", False)
        return
    with CrewRig() as rig:
        fake = _plan_rig(rig, model=f"dbx:{judge}")
        set_config_value("studio.planner.model", f"dbx:{judge}")
        st, r = planner_api.post_start(Request("POST", "planner/start", {}, {"goal": "x", "depth": "quick"}, rig.proj, rig.state,
                                               owner=True))
        ctx.check(f"a decision-only model: refused with one line, nothing called: {st} {r.get('error')!r}",
                  st == 409 and r.get("error") == W.DECISION_ONLY.format(model=f"dbx:{judge}") and not fake.calls)
    got = _plan_node("out.t = M.enoughTitle('about $0.0300');", "plannerWords.ts")
    src = (PLAN_UI / "PlanRound.tsx").read_text(encoding="utf-8")
    ctx.check(f"Enough's title says one last call writes the plan, at its cost: {got.get('t')!r}",
              got.get("t") == "Finish the plan: one last call writes it from what is known (about $0.0300); questions with no "
              "answer go to its open list" and "enoughTitle(v.head.next_words)" in src)


# ---- 3.6.0.28 P1 after one interview on a real model: lists that only grew, and a line of the head that was untrue ----

def _asked(first: int, *texts) -> list:
    return [{"id": f"q{first + i}", "text": t, "why": "w", "options": ["a", "b"]} for i, t in enumerate(texts)]


@test
def test_planner_a_reply_takes_out_what_an_answer_settled_and_never_an_unanswered_question(ctx: Ctx):
    """A real model listed in "open" the very things it was asking; the answers settled them and they stayed, beside
    near copies in "done when" and "risks": the lists only grew. A reply's "drop" takes a line of any list, or a
    task, out by its words; a question he left unanswered stays open whatever a reply drops."""
    from halo_harness.crew import plan_doc, planner
    q1 = _asked(1, "Who uses it?", "When is it done?", "Where does it run?")
    q2 = _asked(4, "Is there a search?", "Who signs in?", "What is left out?")
    first = {"open": ["Who the tool is for.", "Where it runs."], "risks": ["A late feed."], "in_scope": ["A search"],
             "done_when": ["The list loads."], "principles": ["Prices are typed once"],
             "tasks": [{"title": "Read the feed", "files": ["shop/feed.py"], "check": "pytest"},
                       {"title": "Show the list", "files": ["shop/list.py"], "check": "pytest"}]}
    second = {"drop": ["who the tool is for", "Where it runs.", "A late feed", "The list loads.", "a search", "Read the feed",
                       "Who uses it?"], "done_when": ["The list loads in under a second."]}
    rec = [{"e": "start", "name": "p", "goal": "a price list", "depth": "standard", "rounds_max": 5},
           {"e": "round", "n": 1, "topic": "goal", "questions": q1, "patch": first},
           {"e": "answer", "n": 1, "answers": [{"id": q["id"], "pick": 0} for q in q1], "enough": False}]
    got = planner.take(planner.replay(rec), json.dumps(
        {"questions": [{"q": q["text"], "why": "w", "options": ["a", "b"]} for q in q2], "plan": second}))
    plan = planner.replay(rec + [got])["plan"]
    ctx.check(f"what the answers settled is out of open: {plan['open']}", got["e"] == "round" and plan["open"] == [])
    ctx.check(f"a line said better takes the older one's place: {plan['done_when']} {plan['risks']} {plan['spec']['in_scope']}",
              plan["done_when"] == ["The list loads in under a second."] and plan["risks"] == []
              and plan["spec"]["in_scope"] == [])
    ctx.check(f"a task goes by its title, the rest stays: {[t['title'] for t in plan['tasks']]} {plan['principles']}",
              [t["title"] for t in plan["tasks"]] == ["Show the list"] and plan["principles"] == ["Prices are typed once"])
    ctx.check(f"what he decided is no line a reply takes out: {len(plan['decisions'])}", len(plan["decisions"]) == 3)
    old = plan_doc.apply(plan, {"drop_tasks": ["Show the list"]})
    ctx.check(f"the field's older name is still read: {old['tasks']}", old["tasks"] == [])
    # Enough with two questions unanswered: Halo lists them as open, and the last reply cannot take them out.
    rec2 = rec + [got, {"e": "answer", "n": 2, "answers": [{"id": "q4", "pick": 0}], "enough": True}]
    st2 = planner.replay(rec2)
    ctx.check(f"left unanswered: Halo lists them as open: {st2['plan']['open']}",
              st2["plan"]["open"] == [q2[1]["text"], q2[2]["text"]])
    last = planner.take(st2, json.dumps({"questions": [], "plan": {"drop": [q2[1]["text"], "what is left out"],
                                                                    "open": ["Which stack?"]}}))
    done = planner.replay(rec2 + [last])["plan"]
    ctx.check(f"an unanswered question stays open whatever the reply drops: {done['open']}",
              done["open"] == [q2[1]["text"], q2[2]["text"], "Which stack?"])
    ctx.check(f"the last line counts the plan as it is written: {last['line']!r}",
              last["line"].startswith("The plan is finished: 4 known, 3 open, 0 assumed"))
    ctx.check("the system text names drop, when to use it, and what never goes into open",
              '"drop"' in planner.SYSTEM and "drop_tasks" not in planner.SYSTEM
              and "exactly as PLAN SO FAR has it" in planner.SYSTEM and '"not answered"' in planner.SYSTEM)


@test
def test_planner_the_head_says_truly_where_his_words_are_kept(ctx: Ctx):
    """The head said "What you type is kept in Halo's home only, never in the project" while his goal and every
    answer he typed are in the project's plan.yaml and plan.md. The line says what is true: the talk is in Halo's
    home, the plan's files hold his goal and what he chose or typed."""
    from halo_harness.crew import plan_store, planner_words as W
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        trust(rig.proj)
        st, v = _start(rig, goal="a price list only the night shift reads", depth="quick")
        talk = next((x["text"] for x in v["head"]["lines"] if x["key"] == "talk"), "")
        st, v = rig.api("POST", f"planner/plan/{v['name']}/answer",
                        {"round": 1, "answers": _answers(v, "pick", "typed by him: the night shift", "decide")})
        v = _settled(rig, v["name"])
        d = rig.proj / ".halo" / "plans" / v["name"]
        both = [(d / f).read_text(encoding="utf-8") if (d / f).is_file() else "" for f in ("plan.yaml", "plan.md")]
        ctx.check(f"his goal and the answer he typed are in the project's plan files: {v['state']}", v["state"] == "done"
                  and all("only the night shift reads" in t and "typed by him: the night shift" in t for t in both))
        ctx.check(f"so the head does not say his words never reach the project: {talk!r}",
                  talk == W.TALK and "never in the project" not in talk and "the plan's files hold your goal" in talk)
        rounds = Path(plan_store.journal(plan_store.where(rig.proj, rig.state), v["name"]))
        ctx.check(f"the talk (the rounds as asked and answered) is under Halo's home, and no record of it in the project: "
                  f"{rounds.name}", rounds.is_file() and Path(rig.state).resolve() in rounds.resolve().parents
                  and not [p.name for p in (rig.proj / ".halo").rglob("*.jsonl")])


# ---- 3.6.0.28 P1 after the one review (its findings R1 to R9) ------------------------------------------------------

@test
def test_planner_a_finished_plan_names_no_next_call_and_a_drop_takes_one_line(ctx: Ctx):
    """R1: a finished plan's head named the cost of a next call that never comes. R4: a question left unanswered whose
    words hold "TBD" was lost from the open list (it is Halo's own line, not a model's placeholder). R5: one "drop" line
    took the same words out of every list and the tasks at once. R6: a task's file as a URL or with a variable of the
    machine is no path of the project."""
    from halo_harness.crew import plan_doc
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig)
        st, v = _start(rig, depth="quick")
        waiting = [x["key"] for x in v["head"]["lines"]]
        st, v = rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "pick", "pick")})
        v = _settled(rig, v["name"])
        keys = [x["key"] for x in v["head"]["lines"]]
        ctx.check(f"done: the head has no line of a next call (it had one while a round waited): {keys} {v['head']['next_words']!r}",
                  v["state"] == "done" and "next" in waiting and "next" not in keys and v["head"]["next_words"] == ""
                  and keys[:2] == ["model", "spent"])
    p = plan_doc.leave_open(plan_doc.empty("p", "x"), "Is the launch date TBD or fixed?")
    p = plan_doc.leave_open(plan_doc.leave_open(p, "Should the FIXME notes be kept?"), "is the launch date tbd, or fixed")
    ctx.check(f"an unanswered question is listed as open whatever its words, once: {p['open']}",
              p["open"] == ["Is the launch date TBD or fixed?", "Should the FIXME notes be kept?"])
    base = plan_doc.apply(plan_doc.empty("p", "x"), {
        "in_scope": ["CSV export"], "open": ["CSV export?"], "risks": ["CSV export"],
        "tasks": [{"title": "CSV export", "files": ["a.py"], "check": "pytest"}]})
    one = plan_doc.apply(base, {"drop": ["csv export"]})
    ctx.check(f"one drop line takes ONE line out, the open one first: {one['open']} {one['risks']} {one['spec']['in_scope']} "
              f"{len(one['tasks'])}", one["open"] == [] and one["risks"] == ["CSV export"]
              and one["spec"]["in_scope"] == ["CSV export"] and len(one["tasks"]) == 1)
    two = one
    for _ in range(3):
        two = plan_doc.apply(two, {"drop": ["CSV export"]})
    ctx.check(f"said again it takes the next: a risk, what is in scope, a task last: {two['risks']} "
              f"{two['spec']['in_scope']} {len(two['tasks'])}",
              two["risks"] == [] and two["spec"]["in_scope"] == [] and two["tasks"] == [])
    kept = plan_doc.apply(base, {"drop": ["CSV export?"]}, keep=["CSV export?"])
    ctx.check(f"a question he left unanswered is not the line a drop takes: the next list's is: {kept['open']} {kept['risks']}",
              kept["open"] == ["CSV export?"] and kept["risks"] == [])
    win = "C:" + chr(92) + "a" + chr(92) + "b.py"
    paths = [plan_doc.rel_path(x) for x in ("file:///etc/passwd", "%USERPROFILE%/notes.txt", "$HOME/x.py", win,
                                            "http://example.org/a.py", "src/app.py", "./docs/a b.md")]
    ctx.check(f"a URL, a drive or a variable of the machine is no path of the project: {paths}",
              paths == ["", "", "", "", "", "src/app.py", "docs/a b.md"])


@test
def test_planner_a_stop_before_the_call_is_sent_sends_nothing(ctx: Ctx):
    """R2: Stop, or Studio's end, while a turn still reads the server (a local model's loaded list can take seconds)
    used to send the call all the same, charged. Nothing is sent, nothing is charged, and the plan says it stopped."""
    import threading
    from halo_harness.crew import plan_store, planner_job, planner_window, planner_words as W
    with CrewRig() as rig:
        rig.studio()
        fake = _plan_rig(rig)
        entered, gate, real = threading.Event(), threading.Event(), planner_window.facts

        def slow(*a, **k):  # only the turn's own thread waits: the routes' reads of the head go on
            if threading.current_thread().name.startswith("crew-plan-"):
                entered.set()
                gate.wait(30)
            return None
        planner_window.facts = slow
        name = ""
        try:
            st, v = rig.api("POST", "planner/start", {"goal": "a price list for the shop", "depth": "quick"})
            name = v.get("name") or ""
            in_facts = entered.wait(20)
            stopped = planner_job.stop(plan_store.where(rig.proj, rig.state), name, wait_s=0.05)
        finally:
            gate.set()
            planner_window.facts = real
        v = _settled(rig, name)
        ctx.check(f"stopped while the turn read the server: no call was sent: {st} {in_facts} {stopped} {len(fake.calls)}",
                  st == 200 and in_facts and stopped and fake.calls == [])
        ctx.check(f"nothing charged, and the plan says it was stopped: {v['head']['spent_usd']} {v['state']} {v['line']!r}",
                  v["head"]["spent_usd"] == 0 and v["state"] == "stopped" and v["line"] == W.STOPPED)


@test
def test_planner_an_ollama_host_with_a_key_is_no_local_model(ctx: Ctx):
    """R9: an `ol:` model on a host entry that carries a key is an account somewhere (Ollama Cloud), not his machine:
    the head does not say "(local)" or "free (local)" for it, and its calls count toward the plan's cap."""
    from halo_harness.crew import planner_cap, planner_words as W
    from halo_harness.theme import set_config_value
    from tests.helpers.planner_fake import Fake
    with CrewRig() as rig:
        rig.studio()
        set_config_value("ollama.hosts", [{"name": "account", "url": "http://127.0.0.1:9", "api_key": "k"},
                                          {"name": "mine", "url": "http://127.0.0.1:9"}])
        ctx.check("a host with a key is no local model; a keyless host on this machine is",
                  not planner_cap.is_local("ol:big@account") and planner_cap.is_local("ol:big@mine")
                  and not planner_cap.is_local("or:mock/crew-try"))
        _plan_rig(rig, fake=Fake(local=True), model="ol:big@account")
        idx = rig.api("GET", "planner")[1]
        lines = {x["key"]: x["text"] for x in idx["head"]["lines"]}
        ctx.check(f"the head: no '(local)', a price Halo does not know: {lines.get('model')!r} {lines.get('next')!r}",
                  idx["head"]["local"] is False and lines.get("model") == W.MODEL.format(model="ol:big@account")
                  and lines.get("next") == W.NEXT_ROUND.format(cost=W.UNKNOWN))
        st, v = _start(rig, depth="quick")
        ctx.check(f"its call counts toward the cap: {v.get('state')} {v['head']['spent_usd']}",
                  v.get("state") == "answering" and v["head"]["spent_usd"] > 0)


@test
def test_planner_a_plan_read_while_its_turn_writes_never_fails(ctx: Ctx):
    """Windows CI showed it: the page reads a plan (which may write its files again) at the moment its turn writes them.
    The plan's two files had a lock each, the note of what Halo wrote last (and .gitignore) had none: two writers of
    one file at once is "Permission denied" or "file not found" on Windows, a failed request for him. Many threads
    writing one plan's files at once: no error, and the files are one of the plans written, whole."""
    import threading
    from halo_harness.crew import plan_doc, plan_store
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        trust(rig.proj)
        w = plan_store.where(rig.proj, rig.state)
        plans = [plan_doc.apply(plan_doc.empty("p", "a price list"), {"principles": [f"principle {i}"], "for_whom": "staff"})
                 for i in range(4)]
        errors: list = []
        go = threading.Event()

        def writer(k: int) -> None:
            go.wait(10)
            for i in range(60):
                try:
                    plan_store.write_files(w, plans[(k + i) % 4], mend=bool((k + i) % 2))
                except Exception as e:
                    errors.append(f"{type(e).__name__}: {str(e)[:60]}")
        ts = [threading.Thread(target=writer, args=(k,)) for k in range(8)]
        [t.start() for t in ts]
        go.set()
        [t.join(120) for t in ts]
        ctx.check(f"eight threads wrote one plan's files 480 times: no error: {sorted(set(errors))[:3]} ({len(errors)})",
                  not errors and not any(t.is_alive() for t in ts))
        text = (rig.proj / ".halo" / "plans" / "p" / "plan.yaml").read_text(encoding="utf-8")
        left = [x.name for x in (rig.proj / ".halo" / "plans" / "p").glob(".*.tmp")]
        ctx.check(f"the file is one of the plans written, whole, and no half-written file is left: {left}",
                  text in [plan_doc.to_yaml(x) for x in plans] and not left)


# ---- 3.6.0.28 P1, builder S: the screen (routes/crew/plan/), pure parts in node, the rest as source facts -----------

UI_SRC = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src"
PLAN_UI = UI_SRC / "routes" / "crew" / "plan"


def _plan_node(body: str, module: str = "planAnswers.ts"):
    from tests.helpers import node_ts
    js = (f"const M = await import({json.dumps((PLAN_UI / module).resolve().as_uri())});\nconst out = {{}};\n{body}\n"
          "console.log(JSON.stringify(out));")
    return node_ts.run(js)


@test
def test_planner_page_a_round_by_its_answers_and_its_keys(ctx: Ctx):
    """A round's body is the contract's {round, answers, enough}; one answer a question (a pick, words, you decide);
    Send waits for each, Enough sends what there is; the keys: 1-4 pick, D decide, O words, Up / Down, Ctrl+Enter."""
    got = _plan_node("""
const r = {n: 2, topic: 'scope', topic_words: 'Scope', given: {}, questions: [
  {id: 'q4', text: 'a?', why: 'w', options: ['A', 'B', 'C'], recommended: 0},
  {id: 'q5', text: 'b?', why: 'w', options: ['A', 'B'], recommended: 0},
  {id: 'q6', text: 'c?', why: 'w', options: ['A', 'B'], recommended: 0}]};
let d = M.withAnswer({}, 'q4', {pick: 1});
d = M.withAnswer(d, 'q6', {words: '  the staff  '});
out.missing = M.missing(r, d);
out.enough = M.bodyOf(r, d, true);
d = M.withAnswer(d, 'q5', {decide: true});
out.send = M.bodyOf(r, d, false);
out.missingAfter = M.missing(r, d);
out.cleared = M.withAnswer(d, 'q6', {words: ''});
out.bad = [M.cleanGiven(r.questions[1], {pick: 2}), M.cleanGiven(r.questions[1], {words: ' '}), M.cleanGiven(r.questions[1], {words: 'x'.repeat(1001)})];
out.next = [M.nextOf(r, {q4: {pick: 0}}, 0), M.nextOf(r, {q5: {pick: 0}}, 2), M.nextOf(r, {q4: {pick: 0}, q5: {pick: 0}, q6: {pick: 0}}, 2)];
out.drafts = M.draftsOf({...r, given: {q4: {pick: 0}, q5: {decide: true}}});
const k = (key, mods = {}, n = 3, typing = false) => M.keyAction(key, mods, n, typing);
out.can = [M.canEnough({state: 'stopped', round: null}), M.canEnough({state: 'stopped', round: r}),
  M.canEnough({state: 'answering', round: r}), M.canEnough({state: 'done', round: r}), M.canEnough({state: 'asking', round: r})];
out.keys = [k('1'), k('3'), k('4'), k('d'), k('D'), k('o'), k('ArrowDown'), k('ArrowUp'), k('Enter', {ctrl: true}),
  k('Enter', {meta: true}), k('Enter'), k('1', {ctrl: true}), k('2', {}, 3, true), k('Escape', {}, 3, true),
  k('Enter', {ctrl: true}, 3, true), k('w'), k('c')];
""")
    ctx.check(f"q5 has no answer yet: {got.get('missing')}", got.get("missing") == ["q5"])
    ctx.check(f"Enough sends what there is, words trimmed: {got.get('enough')}",
              got.get("enough") == {"round": 2, "answers": [{"id": "q4", "pick": 1}, {"id": "q6", "words": "the staff"}], "enough": True})
    ctx.check(f"Send: every question in the round's order: {got.get('send')}",
              got.get("send") == {"round": 2, "answers": [{"id": "q4", "pick": 1}, {"id": "q5", "decide": True},
                                                          {"id": "q6", "words": "the staff"}], "enough": False}
              and got.get("missingAfter") == [])
    ctx.check(f"emptied words take the answer back: {got.get('cleared')}", "q6" not in (got.get("cleared") or {"q6": 1}))
    ctx.check(f"a pick out of range, blank words, words over 1,000: none is an answer: {got.get('bad')}", got.get("bad") == [None, None, None])
    ctx.check(f"the focus goes to the next question with no answer, else Send (-1): {got.get('next')}", got.get("next") == [1, 0, -1])
    ctx.check(f"a stopped round's given fills the answers: {got.get('drafts')}", got.get("drafts") == {"q4": {"pick": 0}, "q5": {"decide": True}})
    # The review (R3): a plan stopped before any round came (a first reply refused, failed or stopped) has nothing to
    # finish from: Enough is not offered there (it did nothing); Ask again is the way on.
    ctx.check(f"Enough is offered once a round has been asked, while it waits or stopped: {got.get('can')}",
              got.get("can") == [False, True, True, False, False]
              and 'v.state === "stopped" && canEnough(v) &&' in (PLAN_UI / "PlanRound.tsx").read_text(encoding="utf-8"))
    keys = got.get("keys") or []
    want = [{"kind": "pick", "i": 0}, {"kind": "pick", "i": 2}, None, {"kind": "decide"}, {"kind": "decide"}, {"kind": "words"},
            {"kind": "next"}, {"kind": "prev"}, {"kind": "send"}, {"kind": "send"}, None, None, None, {"kind": "leave"},
            {"kind": "send"}, None, None]
    ctx.check(f"the keys: 1-3 of three options, D, O, Up / Down, Ctrl/Cmd+Enter; none taken in the words box but Escape and "
              f"Ctrl+Enter; W and C stay Agents' own: {keys}", keys == want)


@test
def test_planner_page_draws_the_engines_words_and_says_what_it_is(ctx: Ctx):
    """The page copies one engine line (you decide), equal to crew/planner_words.py's; no other line the engine says is
    written in the page's source (they come from the server); the door's sentence tells it from plan mode (/plan), the
    Map and Session's plan chip; the hover and the task's mark AND word (PlanList's rule)."""
    from halo_harness.crew import planner_words as W
    got = _plan_node("""
out.decide = M.DECIDE_LABEL; out.door = M.DOOR; out.line = M.DOOR_LINE;
out.counts = M.countsLine({known: 3, open: 1, assumed: 2, tasks: 1, problems: 0});
out.states = [M.taskState({files: ['a.py'], check: 'pytest'}), M.taskState({files: [], check: 'x'}), M.taskState({files: ['a'], check: ''}),
  M.taskState({files: [], check: ''})];
out.hover = M.taskHover({id: 't1', title: 'Read the feed', files: ['shop/feed.py'], check: 'pytest', needs: ['t0']});
out.round = M.roundHead(2, 5, 'Scope, and what is out');
out.row = M.rowHover({goal: 'a price list', state: 'stopped', round_n: 0, rounds_max: 5, depth: 'standard', updated: 86400});
out.brief = M.headBrief([{key: 'model', text: 'Model: or:a/b'}, {key: 'spent', text: 'Spent on this plan: $0.0200'},
  {key: 'next', text: 'Next round: about $0.0100'}, {key: 'cap', text: 'Cap: $1.00 a plan'}, {key: 'read', text: 'not read'}]);
""", "plannerWords.ts")
    ctx.check(f"you decide is the engine's DECIDE_LABEL word for word: {got.get('decide')!r}", got.get("decide") == W.DECIDE_LABEL)
    line = got.get("line") or ""
    ctx.check(f"the door: Plan a project, and its sentence names /plan, the Map and Session's plan chip: {line!r}",
              got.get("door") == "Plan a project" and all(w in line for w in ("/plan", "the Map", "Session's plan chip")))
    ctx.check(f"known / open / assumed over the plan: {got.get('counts')!r}", got.get("counts") == "3 known · 1 open · 2 assumed · 1 task · 0 problems")
    ctx.check(f"a task's state is a mark AND a word: {got.get('states')}", [(s["mark"], s["word"], s["whole"]) for s in got.get("states") or []] == [
        ("○", "to do", True), ("!", "no files", False), ("!", "no check", False), ("!", "no files, no check", False)])
    ctx.check(f"a task's hover: id, title, files, check, order: {got.get('hover')!r}",
              got.get("hover") == "t1: Read the feed\nfiles: shop/feed.py\ncheck: pytest\nafter: t0")
    ctx.check(f"the round's head: {got.get('round')!r}", got.get("round") == "Round 2 of 5: Scope, and what is out")
    # An open plan's head is ONE line (its questions are what the page shows); every fact unfolds under it on a click.
    # Its model is the one it was started with, so the picker is a new plan's alone.
    ctx.check(f"an open plan's head in one line: the model, what it spent, the next call: {got.get('brief')!r}",
              got.get("brief") == "Model: or:a/b · Spent on this plan: $0.0200 · Next round: about $0.0100")
    # The review (R8): the time in a plan's hover is the plan's last change of any kind, and says so.
    ctx.check(f"a plan's hover names its last change, not an answer it may never have had: {got.get('row')!r}",
              "\nlast change " in (got.get("row") or "") and "last answer" not in (got.get("row") or ""))
    talk = (PLAN_UI / "Planner.tsx").read_text(encoding="utf-8")
    ctx.check("an open plan draws the folded head, a new plan every line and the model's picker",
              "view ? <HeadFold head={head} /> : <><HeadLines head={head} /><ModelRow head={head} /></>" in talk)
    src = "\n".join(p.read_text(encoding="utf-8") for p in sorted(PLAN_UI.glob("*.ts*")))
    lines = [v for k, v in vars(W).items() if k.isupper() and isinstance(v, str) and k != "DECIDE_LABEL" and len(v) > 24]
    copied = [v for v in lines if v.split("{")[0] in src and len(v.split("{")[0]) > 24]
    ctx.check(f"no other engine line is written in the page's source (the server sends them): {copied}", not copied)


@test
def test_planner_page_one_door_no_tab_no_key_and_it_holds_still(ctx: Ctx):
    """Ruling 1 and 10 as source facts: the door is the top line of 2 · Workflows' list (FlowList.tsx) and nowhere else;
    the planner takes the Workflows stage's main place (Flows.tsx), so Agents keeps its four tabs and their keys; no
    slash command; every UI file of it under 250 lines; every colour of its CSS a theme token; the hold-still sweep
    measures it (tests/helpers/studio_hold_still.py VIEWS)."""
    import re
    flows = UI_SRC / "routes" / "crew" / "flows"
    doors = [p.relative_to(UI_SRC).as_posix() for p in UI_SRC.rglob("*.tsx") if "openPlanner" in p.read_text(encoding="utf-8")
             and "import" in p.read_text(encoding="utf-8") and p.parent != PLAN_UI]
    ctx.check(f"the one door is in FlowList.tsx: {doors}", doors == ["routes/crew/flows/FlowList.tsx"])
    fl = (flows / "FlowList.tsx").read_text(encoding="utf-8")
    ctx.check("the door is the list's top line, before + New workflow",
              0 < fl.find('data-testid="plan-door"') < fl.find('data-testid="flow-new"'))
    ctx.check("the planner takes the main place of 2 · Workflows", "planning ? <Planner />" in (flows / "Flows.tsx").read_text(encoding="utf-8"))
    keys = (UI_SRC / "routes" / "agents" / "keys.ts").read_text(encoding="utf-8")
    door = (UI_SRC / "lib" / "agentsDoor.ts").read_text(encoding="utf-8")
    ctx.check("Agents' four tabs and their keys are as they were", 'const KEYS: Record<string, AgentsView> = { "1": "crew", "2": "workflows", "3": "map", "4": "live", c: "map", l: "live", w: "workflows" };' in keys
              and 'AgentsView = "crew" | "workflows" | "map" | "live"' in door)
    builtins = UI_SRC.parents[2] / "commands" / "builtins.py"
    ctx.check("no slash command names the planner", "plan project" not in builtins.read_text(encoding="utf-8").lower())
    big = {p.name: n for p in PLAN_UI.glob("*.ts*") if (n := len(p.read_text(encoding="utf-8").splitlines())) > 250}
    ctx.check(f"each file of the screen is at most 250 lines: {big}", not big and len(list(PLAN_UI.glob("*.ts*"))) >= 6)
    css = (UI_SRC / "styles" / "planner.css").read_text(encoding="utf-8")
    raw = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css)
    ctx.check(f"every colour of planner.css is a theme token: {raw}", not raw and "var(--accent)" in css)
    from tests.helpers.studio_hold_still import VIEWS
    ctx.check("the hold-still sweep measures the planner as it opens", "planner" in VIEWS and VIEWS["planner"][3] is not None)


# ---- 3.6.0.29 P2 after the check: the plan's offered preview, run in node over the real builderStore / planStore /
# setupStore with their neighbours stood in for (the API answers what the server answered in the checker's probes)
_OFFER_STUB = ("export function createStore(s) { return { get: () => s, set: (n) => { s = n; }, update: (f) => { s = { ...s, ...f(s) }; } }; }\n"
               "export const useStore = () => undefined, toast = () => {}, afterApply = async () => {}, dirty = () => false,"
               " setForm = () => {}, crew = { get: () => ({ form: null }) };")
_OFFER_API = ("export class ApiError extends Error { constructor(m, s, d) { super(m); this.status = s; this.data = d; } }\n"
              "export const api = { get: async () => ({}), post: (u, b) => globalThis.__post(u, b) };")
_OFFER_NOOP = ("export const showTry = async () => {}, onEvent = () => () => {}, openFlow = async () => {}, openRun = async () => {},"
               " setRunText = () => {}, useRunForm = () => false, keyOf = (a, b) => a + ':' + b;")
_OFFER_HOOK = r"""const S = %s, A = %s, N = %s;
export async function resolve(spec, ctx, next) {
  const r = await next(spec, ctx);
  if (/[\/-]store\.(ts|mjs)$/.test(r.url)) return { url: S, shortCircuit: true };
  if (/[\/-]api\.(ts|mjs)$/.test(r.url)) return { url: A, shortCircuit: true };
  if (/[\/-](tryStore|events|flowStore|runFlowStore)\.(ts|mjs)$/.test(r.url)) return { url: N, shortCircuit: true };
  return r; }"""


@test
def test_planner_page_an_offered_preview_says_applys_words_in_its_plans_row_and_takes_nothing_of_the_dock(ctx: Ctx):
    """The check (K1, K2, K6, K7, K8): what Apply answers to the plan's preview (the preview gone, every line skipped, a
    422) is said in THAT plan's row, not only in the dock's closed conversation; the preview and its receipt belong to
    the plan they came from (`plan:<name>`); the press neither drops a preview the dock holds (it says why, once) nor the
    dock's receipt with its Undo; leaving the planner discards an offered preview drawn nowhere else; the button is
    drawn only on a plan of a trusted project with a task."""
    import urllib.parse
    from tests.helpers import node_ts
    url = lambda src: json.dumps("data:text/javascript," + urllib.parse.quote(src))  # noqa: E731
    u = lambda p: json.dumps(p.resolve().as_uri())  # noqa: E731
    crew_ui = UI_SRC / "routes" / "crew"
    hook = _OFFER_HOOK % (url(_OFFER_STUB), url(_OFFER_API), url(_OFFER_NOOP))
    js = f"""import {{ register }} from 'node:module';
register('data:text/javascript,' + encodeURIComponent({json.dumps(hook)}));
const B = await import({u(crew_ui / "builderStore.ts")});
const P = await import({u(PLAN_UI / "planStore.ts")});
const S = await import({u(PLAN_UI / "setupStore.ts")});
const T = await import({u(PLAN_UI / "plannerWords.ts")});
const A = await import({u(UI_SRC / "lib" / "api.ts")});
const w = B.builders.workflows, out = {{}}, posts = [];
let answer = null;
globalThis.__post = async (path, body) => {{ posts.push(path); if (answer instanceof Error) throw answer; return answer; }};
const row = (id) => ({{ id, kind: 'create', target: 'workflow:plan-a', summary: id, widen: false, ticked: true }});
const pick = (s) => ({{ said: s.said ?? null, at: s.at, pending: s.pending.length, receipt: s.receipt }});
const place = (S.placeOf || P.placeOf || (() => 'plan'))('a');
out.place = place;
B.offer('workflows', [row('c1')], 'the line', place);
answer = new A.ApiError('nothing to apply: the preview is gone (ask again)', 409, {{}});
await B.apply('workflows'); out.gone = pick(w.get());
B.offer('workflows', [row('c2')], 'the line', place);
answer = {{ undo_id: 'u0', wrote: [], removed: [], skipped: ['skipped: plan-untick is not one of your workflows; tick the line that makes it'], filled: [] }};
await B.apply('workflows'); out.skipped = pick(w.get());
B.offer('workflows', [row('c3')], 'the line', place);
answer = {{ undo_id: 'u1', wrote: ['x.yaml'], removed: [], skipped: ['s1'], filled: [] }};
await B.apply('workflows'); out.wrote = pick(w.get());
w.update(() => ({{ pending: [row('d1')], at: '' }}));  // the dock's own preview, applied in the dock
answer = {{ undo_id: 'u2', wrote: ['mine.yaml'], removed: [], skipped: [], filled: [] }};
await B.apply('workflows');
B.offer('workflows', [row('c4')], 'the line', (S.placeOf || P.placeOf || (() => 'plan'))('b'));
out.kept = pick(w.get());
w.update(() => ({{ pending: [row('d2')], at: '' }}));  // a preview the dock holds (a paid reply)
posts.length = 0;
await S.makeSetup('a');
out.held = {{ posts: [...posts], error: P.planner.get().error, pending: w.get().pending.map((c) => c.id), helped: T.SETUP_HELD || null }};
w.update(() => ({{ pending: [] }}));
answer = {{ changes: [row('c5')], line: 'the line', workflow: 'plan-a' }};
P.planner.update(() => ({{ error: '' }}));
await S.makeSetup('a'); out.made = pick(w.get());
P.closePlanner(); out.closed = pick(w.get());
w.update(() => ({{ pending: [row('d3')], at: '' }}));
P.closePlanner(); out.dockKept = pick(w.get());
// the review (R1): the box is sending: the press asks nothing and says so; a reply that lands is the box's own preview
w.update(() => ({{ pending: [], at: '', line: '', sending: true }}));
posts.length = 0; P.planner.update(() => ({{ error: '' }}));
await S.makeSetup('a');
out.busy = {{ posts: [...posts], error: P.planner.get().error, words: T.SETUP_BUSY || null, at: w.get().at }};
w.update(() => ({{ sending: false, pending: [row('c6')], at: 'plan:a', line: 'the line' }}));  // an offer that slipped in before
answer = {{ reply: 'ok', changes: [row('d9')], cost_usd: 0, meta: null }};
await B.send('make me a workflow', 'workflows');
out.sent = {{ at: w.get().at, line: w.get().line, pending: w.get().pending.map((c) => c.id) }};
console.log(JSON.stringify(out));"""
    got = node_ts.run(js)
    ctx.check(f"the plan's place names the plan: {got.get('place')!r}", got.get("place") == "plan:a")
    gone = got.get("gone") or {}
    ctx.check(f"the preview gone (409): its line is said in the plan's row, the preview stays: {gone}",
              gone.get("said") == {"at": "plan:a", "text": "nothing to apply: the preview is gone (ask again)"} and gone.get("pending") == 1)
    sk = got.get("skipped") or {}
    ctx.check(f"every line skipped: the skipped words are said in the plan's row as the preview goes: {sk}",
              sk.get("said") == {"at": "plan:a", "text": "Nothing to write. skipped: plan-untick is not one of your workflows; tick the line that makes it"}
              and sk.get("pending") == 0)
    wr = got.get("wrote") or {}
    ctx.check(f"written with a line skipped: the receipt in the plan's row says both: {wr}",
              (wr.get("receipt") or {}).get("line") == "The builder wrote 1 file. s1" and (wr.get("receipt") or {}).get("at") == "plan:a"
              and not wr.get("said"))
    kept = got.get("kept") or {}
    ctx.check(f"another plan's press keeps the dock's receipt and its Undo: {kept}",
              (kept.get("receipt") or {}).get("undo") == "u2" and (kept.get("receipt") or {}).get("at") == "" and kept.get("at") == "plan:b")
    held = got.get("held") or {}
    ctx.check(f"a preview the dock holds: the press asks nothing, says why, the dock's preview stays: {held}",
              held.get("posts") == [] and held.get("helped") and held.get("error") == held.get("helped") and held.get("pending") == ["d2"])
    ctx.check(f"pressed again with the dock empty: offered at plan:a: {got.get('made')}", (got.get("made") or {}).get("at") == "plan:a")
    ctx.check(f"leaving the planner discards the offered preview; a dock preview stays: {got.get('closed')} {got.get('dockKept')}",
              (got.get("closed") or {}).get("pending") == 0 and (got.get("closed") or {}).get("at") == ""
              and (got.get("dockKept") or {}).get("pending") == 1)
    busy = got.get("busy") or {}
    ctx.check(f"the box is sending: the press asks nothing and says so: {busy}",
              busy.get("posts") == [] and busy.get("words") and busy.get("error") == busy.get("words") and busy.get("at") == "")
    ctx.check(f"a reply of the box is drawn in the box, never at a plan's row: {got.get('sent')}",
              got.get("sent") == {"at": "", "line": "", "pending": ["d9"]})
    setup = (PLAN_UI / "PlanSetup.tsx").read_text(encoding="utf-8")
    bld = (crew_ui / "Builder.tsx").read_text(encoding="utf-8")
    ctx.check("PlanSetup draws the preview, the receipt and Run it at the plan's own place, and the button only on a plan of"
              " a trusted project with a task; Receipt draws the receipt by its own place and the said line",
              "const here = placeOf(v.name);" in setup and '<Preview tab="workflows" at={here} />' in setup
              and '<Receipt tab="workflows" at={here} />' in setup and 'if (v.setup.why) return <div className="cw-line pl-setup-why"' in setup
              and "s.receipt?.at === at" in bld and 'data-testid="builder-said"' in bld)


# ---- 3.6.0.30 P3: two readers review a finished plan (crew/plan_review.py, POST .../review and .../rule) ---------------

def _finished(rig, fake=None):
    """A quick plan, answered and finished (two calls of the interview): its view, the stand-in."""
    fake = _plan_rig(rig, fake)
    st, v = _start(rig, depth="quick")
    rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": _answers(v, "pick", "pick", "pick")})
    return _settled(rig, v["name"]), fake


def _reviewed(rig, name: str):
    st, v = rig.api("POST", f"planner/plan/{name}/review", {})
    return st, (_settled(rig, name) if st == 200 else v)


def _done_record(rig, name: str, tasks: list) -> None:
    """A finished plan written as the interview leaves one (its start, then its last write)."""
    from halo_harness.crew import plan_store
    path = plan_store.journal(plan_store.where(rig.proj, rig.state), name)
    plan_store.append(path, {"e": "start", "v": 1, "name": name, "goal": "a second plan", "depth": "quick", "rounds_max": 1,
                             "model": "or:mock/crew-try", "at": 1.0})
    plan_store.append(path, {"e": "final", "patch": {"tasks": tasks, "for_whom": "the staff", "done_when": ["it shows"]},
                             "line": "The plan is finished.", "at": 2.0})


@test
def test_a_press_right_after_a_calls_last_line_is_taken(ctx: Ctx):
    """3.6.0.33: a planner call writes its last line (the view shows it) and gives the plan's one turn back a moment
    later (planner_job._turn: say, then release). A press that arrived in between (an answer right after the questions
    showed, Review right after the plan finished) was refused 409 though no call was running any more: seen once on
    Linux CI as this module's "both junk" review test failing with "None None". The route now waits for the turn to
    come back (planner_job.claim_soon, at most a second) when the record no longer says a call is running. Here that
    moment is made 0.3 s wide. A press while a call really runs is refused at once, as before."""
    import time
    from halo_harness.crew import planner_job, planner_words as W
    real = planner_job.release

    def late(turn):
        time.sleep(0.3)  # the call's thread, held here after its last line was written and shown
        real(turn)
    planner_job.release = late
    try:
        with CrewRig() as rig:
            rig.studio()
            _plan_rig(rig)
            _st, v = _start(rig, depth="quick")
            name = v["name"]
            st1, v1 = rig.api("POST", f"planner/plan/{name}/answer", {"round": 1, "answers": _answers(v, "pick", "pick", "pick")})
            ctx.check(f"the answer sent right after the questions showed is taken, got {v.get('state')} {st1} {v1.get('error')!r}",
                      v.get("state") == "answering" and st1 == 200)
            done = _settled(rig, name)
            st3, v3 = rig.api("POST", f"planner/plan/{name}/review", {})
            ctx.check(f"Review sent right after the plan finished is taken, got {done.get('state')} {st3} {v3.get('error')!r}",
                      done.get("state") == "done" and st3 == 200)
            after = _settled(rig, name)
            ctx.check(f"and its review ran to its end, got {after.get('state')} {(after.get('review') or {}).get('n')}",
                      after.get("state") == "done" and (after.get("review") or {}).get("n") == 1)
            time.sleep(0.5)  # the last held release ends before the rig goes
    finally:
        planner_job.release = real
    import threading
    from tests.helpers.planner_fake import Fake
    gate = threading.Event()
    with CrewRig() as rig:  # a call that REALLY runs (the stand-in holds it open): the press is refused, and at once
        rig.studio()
        fake = _plan_rig(rig, Fake(hold=gate))
        try:
            st, v = rig.api("POST", "planner/start", {"goal": "a price list for the shop", "depth": "quick"})
            fake.entered.wait(20)
            t0 = time.monotonic()
            st2, v2 = rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": []})
            took = time.monotonic() - t0
            ctx.check(f"a press while a call really runs is refused at once, got {st} {st2} {v2.get('error')!r} in {took:.2f} s",
                      st == 200 and st2 == 409 and v2.get("error") == W.E_NOT_ANSWERING.format(state="asking") and took < 0.5)
        finally:
            gate.set()
        _settled(rig, v["name"])
    # R2-S1, R2-S3: the moment between a press's own claim and its line is not the hand-back moment. A second press
    # then is refused at once and never waits: a double press of Again starts one call (A), and a press while the
    # first press's call really runs waits for nothing (B). The first press is held in that moment until the second
    # press was answered or began to wait for the turn: no clock decides it.
    from halo_harness.crew import plan_store

    def two_presses(rig, path, body, kind):
        real_say = planner_job.say
        in_say, either, go, waited = (threading.Event() for _ in range(4))
        got: dict = {}

        class Seen(threading.Event):
            def wait(self, timeout=None):
                waited.set()
                either.set()
                return super().wait(timeout)

        def say(w, n, entry, publish=None):
            if entry.get("e") == kind and not in_say.is_set():
                for t in list(planner_job.RUNNING.values()):
                    t.done = Seen()  # a press that waits for this turn to come back is seen waiting
                in_say.set()
                go.wait(30)
            return real_say(w, n, entry, publish)

        def press(k):
            got[k] = rig.api("POST", path, body)
            if k == "second":
                either.set()
        planner_job.say = say
        try:
            first = threading.Thread(target=press, args=("first",))
            first.start()
            in_say.wait(30)
            second = threading.Thread(target=press, args=("second",))
            second.start()
            either.wait(30)
            go.set()
            first.join(30)
            second.join(30)
        finally:
            planner_job.say = real_say
            go.set()
        return got.get("first") or (None, {}), got.get("second") or (None, {}), waited.is_set()

    def ended(rig, name):
        w = plan_store.where(rig.proj, rig.state)
        _settled(rig, name)
        end = time.monotonic() + 30
        while planner_job.running(w, name) and time.monotonic() < end:
            time.sleep(0.02)
        return [e.get("e") for e in plan_store.read(plan_store.journal(w, name))]
    refused = W.E_NOT_ANSWERING.format(state="asking")
    with CrewRig() as rig:  # A: two Again presses on a stopped plan; the first call ends fast (junk -> stopped)
        rig.studio()
        fake = _plan_rig(rig, Fake(shape="junk"))
        _st, v = _start(rig, depth="quick")
        name = v["name"]
        ended(rig, name)
        n0 = len(fake.calls)
        (s1, b1), (s2, b2), waited = two_presses(rig, f"planner/plan/{name}/again", {}, "again")
        lines = ended(rig, name)
        ctx.check(f"A: a second Again in the first press's own moment is refused at once and starts no call, got "
                  f"{s1} {s2} {b2.get('error')!r} waited={waited} calls={len(fake.calls) - n0} {lines}",
                  s1 == 200 and s2 == 409 and b2.get("error") == refused and not waited
                  and len(fake.calls) - n0 == 1 and lines == ["start", "stopped", "again", "stopped"])
    gate = threading.Event()
    with CrewRig() as rig:  # B: two answer presses; the first press's call really runs (the stand-in holds it open)
        rig.studio()
        _plan_rig(rig)
        _st, v = _start(rig, depth="quick")
        name = v["name"]
        ended(rig, name)
        fake = _plan_rig(rig, Fake(hold=gate))
        try:
            (s1, b1), (s2, b2), waited = two_presses(rig, f"planner/plan/{name}/answer",
                                                     {"round": 1, "answers": _answers(v, "pick", "pick", "pick")}, "answer")
        finally:
            gate.set()
        lines = ended(rig, name)
        ctx.check(f"B: a press while the first press's call runs is refused and waits for nothing, got {s1} {s2} "
                  f"{b2.get('error')!r} waited={waited} calls={len(fake.calls)} {lines}",
                  s1 == 200 and s2 == 409 and b2.get("error") == refused and not waited
                  and len(fake.calls) == 1 and lines == ["start", "round", "answer", "final"])


@test
def test_a_press_waiting_for_the_turn_when_studio_ends_starts_nothing(ctx: Ctx):
    """3.6.0.33 R2-S2: a press that waits for a turn that wrote its last line (planner_job.claim_soon) while Studio
    ends (server_close -> planner_job.stop_all: the turn's `why` is `closed`) is refused: it claims no fresh turn,
    writes no line and sends no call after Studio's end. The turn gives itself back only once Studio's end stopped
    it, and Studio is closed only once the press waits: no clock decides it."""
    import threading
    import time
    from halo_harness.crew import plan_store, planner_job, planner_words as W
    from tests.helpers.planner_fake import Fake
    real = planner_job.release
    waiting = threading.Event()

    class Seen(threading.Event):
        def wait(self, timeout=None):
            waiting.set()
            return super().wait(timeout)

    def late(turn):  # its last line is written and shown; the turn comes back when Studio's end stops it
        turn.stop.wait(30)
        real(turn)
    rig = CrewRig().__enter__()
    try:
        rig.studio()
        fake = _plan_rig(rig, Fake(shape="junk"))
        _st, v = _start(rig, depth="quick")
        name = v["name"]
        w = plan_store.where(rig.proj, rig.state)
        end = time.monotonic() + 30
        while planner_job.running(w, name) and time.monotonic() < end:
            time.sleep(0.02)
        planner_job.release = late
        st1, _v1 = rig.api("POST", f"planner/plan/{name}/again", {})
        v2 = _settled(rig, name)
        for t in list(planner_job.RUNNING.values()):
            t.done = Seen()
        n = len(fake.calls)
        out: dict = {}

        def press():
            out["second"] = rig.api("POST", f"planner/plan/{name}/again", {})
        p = threading.Thread(target=press)
        p.start()
        ctx.check(f"the second press waits for the turn that said its last line, got {st1} {v2.get('state')}",
                  waiting.wait(30) and st1 == 200 and v2.get("state") == "stopped")
        planner_job.release = real
        rig.server.shutdown()
        rig.server.server_close()  # Studio's end: planner_job.stop_all
        rig.server = None
        p.join(30)
        end = time.monotonic() + 30
        while planner_job.running(w, name) and time.monotonic() < end:
            time.sleep(0.02)
        s2, b2 = out.get("second") or (None, {})
        lines = [e.get("e") for e in plan_store.read(plan_store.journal(w, name))]
        ctx.check(f"after Studio's end the waiting press is refused, sends no call and writes no line, got {s2} "
                  f"{b2.get('error')!r} calls after the end {len(fake.calls) - n} {lines}",
                  s2 == 409 and b2.get("error") == W.E_NOT_ANSWERING.format(state="asking")
                  and len(fake.calls) == n and lines == ["start", "stopped", "again", "stopped"])
    finally:
        planner_job.release = real
        rig.__exit__(None, None, None)


@test
def test_planner_review_is_two_calls_with_two_texts_and_one_record_neither_holding_the_others_reply(ctx: Ctx):
    from halo_harness.crew import plan_review, planner_words as W
    from tests.helpers.planner_fake import ARCHITECT_SAYS, CRITIC_SAYS, SHARED
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name, base = v["name"], len(fake.calls)
        r = v.get("review") or {}
        ctx.check(f"a finished plan: no review yet, one can start, its cost said for two calls, never $0: {r}",
                  r.get("n") == 0 and r.get("max") == 3 and r.get("can") is True and r.get("objections") == []
                  and r.get("cost_words") and "$0.0000" not in r["cost_words"] and r.get("line") == W.NOT_READY.format(what=W.OPEN_NO_REVIEW))
        st, v = rig.api("POST", f"planner/plan/{name}/review", {})
        ctx.check(f"the press: a turn of kind review, asking, its line: {st} {v.get('state')} {v.get('turn')} {v.get('line')!r}",
                  st == 200 and v["state"] == "asking" and (v.get("turn") or {}).get("kind") == "review" and v["line"] == W.REVIEWING.format(n=1))
        v = _settled(rig, name)
        calls = fake.calls[base:]
        ctx.check(f"two calls, the architect's text then the critic's: {[c[0][:22] for c in calls]}",
                  [c[0] for c in calls] == [plan_review.ARCHITECT, plan_review.CRITIC])
        ctx.check("both are sent the same record", len(calls) == 2 and calls[0][1] == calls[1][1])
        # one review on a real model: every task carried `"needs": []` (no turn of the interview sets it) and the architect
        # spent an objection on "all tasks can run in parallel". The record says the order and sends no empty `needs`.
        rec = calls[0][1] if calls else ""
        ctx.check(f"the record says the tasks are done in the order listed, and no empty needs: {rec[:60]!r}",
                  "The tasks are done one after the other, in the order listed." in rec and '"needs": []' not in rec
                  and '"tasks": [' in rec)
        said = [o[k] for o in ARCHITECT_SAYS for k in ("problem", "say")] + [CRITIC_SAYS[1]["problem"]]
        ctx.check("neither request holds a reply of a reader (the critic's holds nothing of the architect's)",
                  not any(x in c[1] for x in said for c in calls))
        how = dict(calls[1][2]) if len(calls) > 1 else {}
        ctx.check(f"each on the planner's call path, as a session, in Studio's folder: {how}",
                  {k: x for k, x in how.items() if k != "cwd"} == {"max_tokens": 3000, "as_session": True}
                  and Path(how.get("cwd") or "").resolve() == rig.proj.resolve())
        r = v.get("review") or {}
        got = [(o["id"], o["by"], o["about"], o["ruled"]) for o in r.get("objections") or []]
        ctx.check(f"ONE list: the shared point once, as both's, ids o1..: {got}",
                  got == [("o1", "architect", "t1", ""), ("o2", "both", "t2", ""), ("o3", "critic", "risks", "")]
                  and r["objections"][1]["problem"] == SHARED and v["state"] == "done")
        ctx.check(f"the line and the review's own line: {v['line']!r} {r.get('line')!r} {v['notes']}",
                  v["line"] == W.REVIEW_BACK.format(n=1, k=3, s="s") and r["line"] == W.NOT_READY.format(what="3 objections to rule")
                  and r["waiting"] == 3 and r["ready"] is False and r["can"] is False
                  and W.NOTE_OBJ_SAME.format(n=1, s="", are="is") in v["notes"])
        ctx.check(f"a finished plan's head still names no next call: {v['head']['next_words']!r}",
                  v["head"]["next_words"] == "" and not any(x["key"] == "next" for x in v["head"]["lines"]))


@test
def test_planner_review_merges_one_short_list(ctx: Ctx):
    from halo_harness.crew import plan_review, planner, planner_words as W
    from tests.helpers.planner_fake import ARCHITECT_SAYS, shaped
    st = planner.replay([{"e": "start", "name": "p", "goal": "a price list", "depth": "quick", "rounds_max": 1},
                         {"e": "final", "patch": {"tasks": [{"title": "Read the feed", "files": ["a.py"], "check": "pytest"}],
                                                  "risks": ["The feed is late."]}, "line": "x"}])

    def o(i, by="architect", change=None, problem=None):
        return {"by": by, "about": f"t{i}", "problem": problem or f"Problem number {i} is real.", "say": f"Fix number {i}.",
                "change": change if change is not None else {"risks": [f"Risk number {i}."]}}
    a = [o(1), o(2, change={"tasks": [{"title": "TBD"}]}), o(3, change={"risks": ["..."]}),
         o(4, change={"risks": ["The feed is late."]}), o(5)]
    c = [o(i, by="critic") for i in range(5, 12)]
    got, notes = plan_review.merge(st, [a, c])
    ctx.check(f"a placeholder, the template echoed and what is there already left out; the shared point once as both's; "
              f"at most eight, ids o1..o8: {[(x['id'], x['by'], x['about']) for x in got]} {notes}",
              [x["about"] for x in got] == ["t1", "t5", "t6", "t7", "t8", "t9", "t10", "t11"] and got[1]["by"] == "both"
              and [x["id"] for x in got] == [f"o{i}" for i in range(1, 9)]
              and notes == [W.NOTE_OBJ_EMPTY.format(n=3, s="s", were="were"), W.NOTE_OBJ_SAME.format(n=1, s="", are="is")])
    st["reviews"] = [{"n": 1, "objections": [{**got[0], "ruled": "rejected"}, {**got[1], "ruled": "accepted"}]}]
    again, notes = plan_review.merge(st, [[o(1, problem="PROBLEM number 1 is real!")], [o(12, by="critic")]])
    ctx.check(f"one he rejected before (the same words, any case) never again; the ids go on: {again} {notes}",
              [(x["id"], x["about"]) for x in again] == [("o3", "t12")] and notes == [W.NOTE_OBJ_REJECTED.format(n=1, s="", were="was")])
    rec = plan_review.record(st)
    ctx.check("the next record lists the rejected one, never the accepted one, and says review 2",
              "REJECTED BEFORE" in rec and "Problem number 1 is real." in rec and "Problem number 5" not in rec
              and "NOW: review 2 of at most 3." in rec and rec.index("--------------------") < rec.index("THE PERSON'S GOAL"))
    six = {"objections": [{"about": "x", "problem": f"P {i}.", "say": f"S {i}.", "change": {"risks": [f"R {i}."]}} for i in range(6)]
           + [{"about": "x", "problem": "", "say": "s", "change": {"risks": ["r"]}}, {"about": "x", "problem": "p", "say": "s"},
              {"about": "<a task's id or a part of the plan>", "problem": "<what is wrong, in a sentence or two>",
               "say": "<the change you propose, in plain words>", "change": {"risks": ["..."]}}]}
    obs, notes, why, left = plan_review.read(json.dumps(six), "critic")
    ctx.check(f"a reader: at most five; no problem, no change, the template echoed: left out and counted: {len(obs)} {notes} {left}",
              len(obs) == 5 and notes == [W.NOTE_READER_MORE.format(by="critic")] and left == 3 and why == "")
    whole = {"objections": ARCHITECT_SAYS}
    for shape, note, n in (("cut", W.NOTE_CUT, 1), ("fenced", W.NOTE_FENCED, 2), ("wrapped", W.NOTE_WRAPPED, 2)):
        obs, notes, why, _l = plan_review.read(shaped(whole, shape), "architect")
        ctx.check(f"{shape}: read and mended as a round's reply: {len(obs or [])} {notes}", len(obs or []) == n and note in notes)
    obs, notes, why, _l = plan_review.read(shaped(whole, "junk"), "architect")
    ctx.check(f"junk: unreadable, with why: {obs} {why!r}", obs is None and why == W.WHY_NO_JSON)
    obs, notes, why, _l = plan_review.read('{"questions": []}', "architect")
    ctx.check(f"no list of objections: unreadable: {why!r}", obs is None and why == W.WHY_NO_OBJECTIONS)


@test
def test_planner_review_one_reader_junk_keeps_the_others_both_junk_stop_with_the_plan_as_it_was(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    from tests.helpers.planner_fake import Fake
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig, Fake(shapes={"critic": "junk"}))
        st, v = _reviewed(rig, v["name"])
        got = [(o["id"], o["by"]) for o in (v.get("review") or {}).get("objections") or []]
        ctx.check(f"the critic's reply junk: the architect's objections and a note: {got} {v.get('notes')}",
                  got == [("o1", "architect"), ("o2", "architect")] and v["state"] == "done"
                  and W.NOTE_READER_LEFT.format(by="critic", why=W.WHY_NO_JSON) in v["notes"])
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig, Fake(shapes={"critic": "junk", "architect": "junk"}))
        before = v["plan"]
        st, v = _reviewed(rig, v["name"])
        ctx.check(f"both junk: stopped with one line, the plan as it was, no review counted: {v.get('state')} {v.get('line')!r}",
                  v.get("state") == "stopped" and v["line"] == W.REVIEW_REFUSED.format(why=W.WHY_NO_JSON) and v["plan"] == before
                  and v["review"]["n"] == 0 and (v.get("turn") or {}).get("kind") == "review")
        st, v = rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": [], "enough": True})
        ctx.check(f"Enough keeps the plan as it is, finished, with no call: {st} {v.get('state')} {v.get('line')!r}",
                  st == 200 and v["state"] == "done" and v["plan"] == before and v["review"]["can"] is True
                  and v["line"] == W.DONE_NO_CALL.format(why=W.WHY_STOPPED) and len(fake.calls) == 4)


@test
def test_planner_review_accept_changes_the_plan_and_its_files_reject_nothing_ready_and_three_at_most(ctx: Ctx):
    from halo_harness.crew import plan_store, planner_words as W
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name = v["name"]
        st, r = rig.api("POST", f"planner/plan/{name}/rule", {"id": "o1", "accept": True})
        ctx.check(f"before any review nothing waits: 409 with its line: {st} {r}", st == 409 and r.get("error") == W.E_NOT_WAITING.format(id="o1"))
        st, v = _reviewed(rig, name)
        yaml = plan_store.where(rig.proj, rig.state)["plans"] / name / "plan.yaml"
        st, v = rig.api("POST", f"planner/plan/{name}/rule", {"id": "o1", "accept": True})
        titles = [t["title"] for t in v["plan"]["tasks"]]
        ctx.check(f"accept: its change in the plan and in plan.yaml: {st} {titles}",
                  st == 200 and "Write down the feed's format" in titles and b"Write down the feed's format" in yaml.read_bytes()
                  and v["review"]["objections"][0]["ruled"] == "accepted")
        before, data = v["plan"], yaml.read_bytes()
        st, v = rig.api("POST", f"planner/plan/{name}/rule", {"id": "o2", "accept": False})
        ctx.check(f"reject: nothing changes: {st} {v['review']['objections'][1]['ruled']}",
                  st == 200 and v["plan"] == before and yaml.read_bytes() == data and v["review"]["objections"][1]["ruled"] == "rejected")
        bad = [rig.api("POST", f"planner/plan/{name}/rule", b) for b in ({"id": "o2", "accept": True}, {"id": "o9", "accept": True},
                                                                          {"id": "o3", "accept": "yes"}, {"id": 3, "accept": True})]
        ctx.check(f"a ruled one, an unknown id: 409 with its line; a wrong shape: 422: {bad}",
                  [x[0] for x in bad] == [409, 409, 422, 422] and bad[0][1]["error"] == W.E_NOT_WAITING.format(id="o2")
                  and bad[2][1]["error"] == W.E_RULE)
        st, r = rig.api("POST", f"planner/plan/{name}/review", {})
        v = rig.api("GET", f"planner/plan/{name}")[1]
        ctx.check(f"one waiting: no review, not ready, the line counts it: {st} {r} {v['review']['line']!r}",
                  st == 409 and r["error"] == W.REVIEW_WAITING.format(n=1, s="", are="is") and v["review"]["ready"] is False
                  and v["review"]["line"] == W.NOT_READY.format(what="1 objection to rule"))
        st, v = rig.api("POST", f"planner/plan/{name}/rule", {"id": "o3", "accept": True})
        ctx.check(f"every one ruled and nothing lacking: ready: {v['review']['ready']} {v['review']['line']!r}",
                  v["review"]["ready"] is True and v["review"]["line"] == W.READY and v["review"]["can"] is True
                  and "A price of zero reaches the shop's page." in v["plan"]["risks"])
        lines = []
        for _k in (2, 3):
            st, v = _reviewed(rig, name)
            lines.append((st, v["line"], len(v["review"]["objections"])))
        ctx.check(f"reviews 2 and 3: what was ruled is never raised again: {lines}",
                  lines == [(200, W.REVIEW_EMPTY.format(n=2), 3), (200, W.REVIEW_EMPTY.format(n=3), 3)] and v["review"]["ready"] is True)
        calls = len(fake.calls)
        st, r = rig.api("POST", f"planner/plan/{name}/review", {})
        ctx.check(f"a fourth: 409 with its line, nothing called: {st} {r} {calls}", st == 409 and r["error"] == W.REVIEW_MAX
                  and len(fake.calls) == calls == 8 and v["review"]["can"] is False)
        _done_record(rig, "no-task", [])
        _done_record(rig, "lacks", [{"title": "Write the page", "files": ["shop/page.py"], "check": ""}])
        st, r = rig.api("POST", "planner/plan/no-task/review", {})
        ctx.check(f"no task: 409 with its line: {st} {r}", st == 409 and r["error"] == W.REVIEW_NO_TASK)
        st, v = _reviewed(rig, "lacks")
        for o in v["review"]["objections"]:
            st, v = rig.api("POST", "planner/plan/lacks/rule", {"id": o["id"], "accept": False})
        ctx.check(f"every one ruled but the plan lacks a check: not ready, the line says what: {v['review']['line']!r}",
                  v["review"]["ready"] is False and v["review"]["line"] == W.NOT_READY.format(
                      what=W.OPEN_LACKS.format(n=1, s="", first=W.PROBLEM_CHECK.format(id="t1", title="Write the page"))))
        st, v = _start(rig)
        st, r = rig.api("POST", f"planner/plan/{v['name']}/review", {})
        ctx.check(f"a plan in its interview: 409 with its line: {st} {r}", st == 409 and r["error"] == W.REVIEW_NOT_DONE.format(state="answering"))


@test
def test_planner_review_the_cap_stops_it_with_one_line_and_nothing_called(ctx: Ctx):
    from halo_harness.crew import plan_store, planner_cap
    from halo_harness.theme import set_config_value
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        path = plan_store.journal(plan_store.where(rig.proj, rig.state), v["name"])
        data, calls = path.read_bytes(), len(fake.calls)
        set_config_value(planner_cap.CAP_KEY, 0.04)  # what the interview's two calls cost: the cap is reached
        st, r = rig.api("POST", f"planner/plan/{v['name']}/review", {})
        ctx.check(f"at the cap: 429, one line, nothing called, nothing written: {st} {r.get('error')!r}",
                  st == 429 and r["error"].startswith("This review's two calls (about $") and r["error"].endswith(
                      "nothing was called. Raise the planner's cap in Settings -> Studio -> Planner.")
                  and len(fake.calls) == calls and path.read_bytes() == data)
        set_config_value(planner_cap.CAP_KEY, 1.0)
        st, v = _reviewed(rig, v["name"])
        ctx.check(f"the cap raised: the review runs, each call charged and settled: {st} {v['head']['spent_usd']}",
                  st == 200 and v["state"] == "done" and abs(v["head"]["spent_usd"] - 0.08) < 1e-9)


@test
def test_planner_review_a_stop_between_its_calls_sends_no_second_and_a_kill_counts_once(ctx: Ctx):
    import threading
    import time
    from halo_harness.crew import plan_store, planner_cap, planner_job, planner_words as W
    from tests.helpers.planner_fake import CALL_USD

    def quiet(spend) -> dict:
        end = time.monotonic() + 30
        while planner_cap._read(spend)["pending"] and time.monotonic() < end:  # noqa: SLF001
            time.sleep(0.05)
        time.sleep(0.5)  # the turn's thread has ended: it would have sent the second call by now
        return planner_cap._read(spend)  # noqa: SLF001
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name, base = v["name"], len(fake.calls)
        spend = planner_cap.path_of(plan_store.where(rig.proj, rig.state), name)
        gate = threading.Event()
        fake.hold, fake.entered = gate, threading.Event()
        rig.api("POST", f"planner/plan/{name}/review", {})
        fake.entered.wait(30)
        st, v = rig.api("POST", f"planner/plan/{name}/stop", {})
        ctx.check(f"Stop in the architect's call: stopped, one line: {st} {v.get('state')} {v.get('line')!r}",
                  st == 200 and v["state"] == "stopped" and v["line"] == W.STOPPED and (v.get("turn") or {}).get("kind") == "review")
        gate.set()
        rec = quiet(spend)
        ctx.check(f"the critic's call was never sent; the billed one counted once: {len(fake.calls) - base} {rec}",
                  len(fake.calls) - base == 1 and rec["calls"] == 3 and abs(rec["settled"] - 3 * CALL_USD) < 1e-9)
        st, v = rig.api("POST", f"planner/plan/{name}/again", {})
        v = _settled(rig, name)
        ctx.check(f"Ask again: the review once more, two calls: {st} {v['state']} {len(fake.calls) - base}",
                  st == 200 and v["state"] == "done" and len(v["review"]["objections"]) == 3 and len(fake.calls) - base == 3)
        for o in v["review"]["objections"]:
            rig.api("POST", f"planner/plan/{name}/rule", {"id": o["id"], "accept": o["id"] != "o2"})
        gate.clear()
        fake.entered = threading.Event()
        rig.api("POST", f"planner/plan/{name}/review", {})
        fake.entered.wait(30)
        planner_job.RUNNING.clear()  # as after a hard kill: the record is all that is left
        v = rig.api("GET", f"planner/plan/{name}")[1]
        ctx.check(f"Studio ended in a review's call: stopped, Ask again, the review its turn: {v['state']} {v['line']!r}",
                  v["state"] == "stopped" and v["line"] == W.REVIEW_INTERRUPTED and (v.get("turn") or {}).get("kind") == "review"
                  and v["review"]["n"] == 1 and v["review"]["ready"] is False)
        gate.set()
        rec = quiet(spend)
        ctx.check(f"the killed call counted once, its turn wrote nothing and sent no second call: {rec} {len(fake.calls) - base}",
                  rec["calls"] == 6 and not rec["pending"] and len(fake.calls) - base == 4
                  and rig.api("GET", f"planner/plan/{name}")[1]["state"] == "stopped")


def _quiet(spend) -> dict:
    """The plan's money once no charge is pending (a held call settled), and its turn's thread had time to end."""
    import time
    from halo_harness.crew import planner_cap
    end = time.monotonic() + 30
    while planner_cap._read(spend)["pending"] and time.monotonic() < end:  # noqa: SLF001
        time.sleep(0.05)
    time.sleep(0.5)
    return planner_cap._read(spend)  # noqa: SLF001


@test
def test_planner_review_a_stop_after_the_architects_reply_and_studios_end_say_a_reviews_own_way_on(ctx: Ctx):
    """Checker M1 / S6 (3.6.0.30 P3): a Stop that lands after the architect's reply and before the critic's call sends
    nothing more; a review that Studio's end stopped says a review's own way on (two calls, not "the same answers"),
    and Ask again's hover says so on the page."""
    import threading
    from halo_harness.crew import plan_review, plan_store, planner_cap, planner_job, planner_words as W
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name, base = v["name"], len(fake.calls)
        spend = planner_cap.path_of(plan_store.where(rig.proj, rig.state), name)
        real = planner_job._call  # noqa: SLF001

        def call(job, model, user, spend_, est, state_dir, cwd=None, system=None):
            got = real(job, model, user, spend_, est, state_dir, cwd, system=system)
            if system == plan_review.ARCHITECT:  # the architect's reply is in: Stop before the critic's call is looked at
                job.why = "stop"
                job.stop.set()
            return got
        planner_job._call = call  # noqa: SLF001
        try:
            st, v = _reviewed(rig, name)
        finally:
            planner_job._call = real  # noqa: SLF001
        rec = _quiet(spend)
        ctx.check(f"a Stop between the calls: stopped, one line, the critic never called, one charge: {st} {v.get('state')} "
                  f"{v.get('line')!r} {len(fake.calls) - base} {rec}",
                  st == 200 and v["state"] == "stopped" and v["line"] == W.STOPPED and len(fake.calls) - base == 1
                  and rec["calls"] == 3 and not rec["pending"] and v["review"]["n"] == 0)
        gate = threading.Event()
        fake.hold, fake.entered = gate, threading.Event()
        rig.api("POST", f"planner/plan/{name}/again", {})
        fake.entered.wait(30)
        planner_job.stop_all("closed", 5.0)
        v = rig.api("GET", f"planner/plan/{name}")[1]
        ctx.check(f"Studio closed in a review's call: a review's own words, never 'the same answers': {v['line']!r}",
                  v["state"] == "stopped" and v["line"] == W.REVIEW_CLOSED and "same answers" not in v["line"]
                  and "Ask again to run the review once more" in v["line"] and v["review"]["ready"] is False)
        gate.set()
        _quiet(spend)
    ctx.check("the review's stopped words: none says 'the same answers', both name its two calls and the review row",
              all("same answers" not in x and "two calls" in x and "review row" in x for x in (W.REVIEW_CLOSED, W.REVIEW_INTERRUPTED)))


@test
def test_planner_review_a_reader_that_fails_the_cap_or_the_window_at_the_critics_call_keeps_what_was_paid(ctx: Ctx):
    """Checker S2 / S6 (3.6.0.30 P3): the architect's reply, paid for, is kept when the critic's call cannot be made
    (the cap reached by the architect's call, the record no longer fitting) or fails; the window refusal before the
    press (422) and at the turn's first call (stopped, nothing sent)."""
    import threading
    from halo_harness.crew import plan_review, plan_store, planner, planner_cap, planner_window, planner_words as W
    from halo_harness.theme import set_config_value
    from tests.helpers.planner_fake import Fake

    class Dear(Fake):  # the architect's call costs $0.50: it takes the plan to its cap
        def __call__(self, model, system, user, **how):
            got = super().__call__(model, system, user, **how)
            return {**got, "cost_usd": 0.5} if system == plan_review.ARCHITECT else got

    class Failing(Fake):  # the critic's call raises
        def __call__(self, model, system, user, **how):
            got = super().__call__(model, system, user, **how)
            if system == plan_review.CRITIC:
                raise RuntimeError("the critic's host is down")
            return got

    def arch_only(v):
        return [(o["id"], o["by"]) for o in (v.get("review") or {}).get("objections") or []] == [("o1", "architect"), ("o2", "architect")]
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig, Dear())
        name, base = v["name"], len(fake.calls)
        spend = planner_cap.path_of(plan_store.where(rig.proj, rig.state), name)
        st = planner.replay(plan_store.read(plan_store.journal(plan_store.where(rig.proj, rig.state), name)))
        set_config_value(planner_cap.CAP_KEY, round(planner_cap.spent(spend) + plan_review.estimate(st, st["model"])["usd"] + 0.01, 4))
        st, v = _reviewed(rig, name)
        ctx.check(f"the cap reached by the architect's call: its objections kept, the critic's part a note, no second call: "
                  f"{st} {v.get('state')} {v.get('line')!r} {v.get('notes')} {len(fake.calls) - base}",
                  st == 200 and v["state"] == "done" and arch_only(v) and v["review"]["n"] == 1 and len(fake.calls) - base == 1
                  and W.NOTE_READER_FAILED.format(by="critic", error=W.WHY_CAP) in v["notes"])
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig, Failing())
        st, v = _reviewed(rig, v["name"])
        ctx.check(f"the critic's call failed: the architect's objections and a note: {v.get('state')} {v.get('notes')}",
                  v["state"] == "done" and arch_only(v)
                  and W.NOTE_READER_FAILED.format(by="critic", error="RuntimeError: the critic's host is down") in v["notes"])
    real = planner_window.facts
    small = {"window": 512, "room": 0}

    def in_turn(only=None):
        def facts(model, state_dir, cwd, **k):
            if threading.current_thread().name.startswith("crew-plan-") and (only is None or k.get("system") == only):
                return small
            return real(model, state_dir, cwd, **k)
        return facts
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name, base = v["name"], len(fake.calls)
        path = plan_store.journal(plan_store.where(rig.proj, rig.state), name)
        data = path.read_bytes()
        try:
            planner_window.facts = lambda *a, **k: small
            st, r = rig.api("POST", f"planner/plan/{name}/review", {})
            ctx.check(f"the record does not fit the window: 422, one line, nothing written or called: {st} {r}",
                      st == 422 and r.get("error") == W.REVIEW_TOO_BIG.format(window=512) and path.read_bytes() == data
                      and len(fake.calls) == base)
            planner_window.facts = in_turn()
            st, v = _reviewed(rig, name)
            ctx.check(f"no longer fitting at the turn's first call: stopped with that line, nothing sent: {v.get('state')} "
                      f"{v.get('line')!r}", st == 200 and v["state"] == "stopped" and v["line"] == W.REVIEW_TOO_BIG.format(window=512)
                      and len(fake.calls) == base)
            planner_window.facts = in_turn(only=plan_review.CRITIC)
            st, v = rig.api("POST", f"planner/plan/{name}/again", {})
            v = _settled(rig, name)
            ctx.check(f"no longer fitting at the critic's call: the architect's objections kept, a note: {v.get('state')} "
                      f"{v.get('notes')}", v["state"] == "done" and arch_only(v) and len(fake.calls) - base == 1
                      and W.NOTE_READER_FAILED.format(by="critic", error=W.WHY_WINDOW) in v["notes"])
        finally:
            planner_window.facts = real


@test
def test_planner_review_is_not_ready_while_a_review_runs_or_stopped_and_a_change_never_rewrites_his_goal(ctx: Ctx):
    """Checker S3 / S4 (3.6.0.30 P3): ready needs no review turn (running or stopped); a reader's change may not carry
    his goal or for whom (his words stand; a reader doubts them through open or risks)."""
    import json as _json
    import threading
    from halo_harness.crew import plan_review, plan_store, planner_cap, planner_words as W
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name = v["name"]
        v = _reviewed(rig, name)[1]
        for o in v["review"]["objections"]:
            v = rig.api("POST", f"planner/plan/{name}/rule", {"id": o["id"], "accept": True})[1]
        ctx.check(f"every objection ruled: ready: {v['review']['line']!r}", v["review"]["ready"] is True)
        gate = threading.Event()
        fake.hold, fake.entered = gate, threading.Event()
        rig.api("POST", f"planner/plan/{name}/review", {})
        fake.entered.wait(30)
        v = rig.api("GET", f"planner/plan/{name}")[1]
        want = W.NOT_READY.format(what=W.OPEN_REVIEW_TURN.format(n=2))
        ctx.check(f"while review 2 runs: not ready, the line says it is not back: {v['state']} {v['review']['ready']} "
                  f"{v['review']['line']!r}", v["state"] == "asking" and v["review"]["ready"] is False and v["review"]["line"] == want)
        st, v = rig.api("POST", f"planner/plan/{name}/stop", {})
        ctx.check(f"review 2 stopped: still not ready: {v['state']} {v['review']['ready']} {v['review']['line']!r}",
                  v["state"] == "stopped" and v["review"]["ready"] is False and v["review"]["line"] == want)
        gate.set()
        _quiet(planner_cap.path_of(plan_store.where(rig.proj, rig.state), name))
    reply = {"objections": [{"about": "the goal", "problem": "The goal is too small.", "say": "Make it a shoe shop.",
                             "change": {"goal": "Something else entirely: a shop for shoes", "for_whom": "nobody"}},
                            {"about": "t1", "problem": "The feed may be late.", "say": "Name the risk.",
                             "change": {"goal": "Something else entirely: a shop for shoes", "risks": ["The feed is late."]}}]}
    obs, notes, why, left = plan_review.read(_json.dumps(reply), "critic")
    ctx.check(f"a change of his goal or for whom is never taken: {[o['change'] for o in obs or []]} {left}",
              [o["change"] for o in obs or []] == [{"risks": ["The feed is late."]}] and left == 1
              and not {"goal", "for_whom"} & set(plan_review.CHANGE_KEYS))


@test
def test_planner_review_two_rulings_or_two_presses_at_once_decide_on_what_the_last_writer_wrote(ctx: Ctx):
    """Checker S1 (3.6.0.30 P3): both requests read the record before either claims the plan's turn (made to happen on
    purpose); the second decides on the record as the first left it: one ruling line, one review."""
    import threading
    import time
    from halo_harness.crew import plan_store, planner_job, planner_words as W

    def stale_claim(rig, name):
        """Both callers past their first read before either claims; the second claims once the first's turn is over."""
        real, bar, order, lock = planner_job.claim, threading.Barrier(2), {"k": 0}, threading.Lock()
        path = plan_store.journal(plan_store.where(rig.proj, rig.state), name)
        size = len(path.read_bytes())

        def claim(w, n):
            bar.wait(30)
            with lock:
                k, order["k"] = order["k"], order["k"] + 1
            end = time.monotonic() + 60
            while k and (len(path.read_bytes()) == size or planner_job.running(w, n)) and time.monotonic() < end:
                time.sleep(0.05)
            return real(w, n)
        return real, claim

    def both(rig, route, bodies):
        out = [None] * len(bodies)

        def go(i):
            out[i] = rig.api("POST", route, bodies[i])
        ts = [threading.Thread(target=go, args=(i,), daemon=True) for i in range(len(bodies))]
        for t in ts:
            t.start()
        for t in ts:
            t.join(90)
        return out
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name = v["name"]
        _reviewed(rig, name)
        real, planner_job.claim = stale_claim(rig, name)
        try:
            got = both(rig, f"planner/plan/{name}/rule", [{"id": "o1", "accept": True}, {"id": "o1", "accept": False}])
        finally:
            planner_job.claim = real
        rec = plan_store.read(plan_store.journal(plan_store.where(rig.proj, rig.state), name))
        lines = [e for e in rec if e["e"] == "ruling"]
        ok = [g for g in got if g and g[0] == 200]
        ctx.check(f"two rulings of o1 at once: one 200, one 409 with its line, one ruling line: {[g and g[0] for g in got]} {lines}",
                  sorted(g[0] for g in got if g) == [200, 409] and len(lines) == 1
                  and any(g[1].get("error") == W.E_NOT_WAITING.format(id="o1") for g in got if g and g[0] == 409)
                  and ok and ok[0][1]["review"]["objections"][0]["ruled"] == ("accepted" if lines[0]["accept"] else "rejected"))
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name, base = v["name"], len(fake.calls)
        real, planner_job.claim = stale_claim(rig, name)
        try:
            got = both(rig, f"planner/plan/{name}/review", [{}, {}])
        finally:
            planner_job.claim = real
        v = _settled(rig, name)
        rec = plan_store.read(plan_store.journal(plan_store.where(rig.proj, rig.state), name))
        kinds = [(e["e"], e.get("n")) for e in rec if e["e"] in ("reviewing", "review")]
        ctx.check(f"two presses at once: one review of two calls, the second refused: {[g and g[0] for g in got]} {kinds} "
                  f"{len(fake.calls) - base}", sorted(g[0] for g in got if g) == [200, 409] and kinds == [("reviewing", 1), ("review", 1)]
                  and len(fake.calls) - base == 2 and v["review"]["n"] == 1 and v["review"]["waiting"] == 3)


@test
def test_planner_review_the_record_cut_at_any_byte_reads_back_the_same_plan_and_list(ctx: Ctx):
    from halo_harness.crew import plan_store, planner
    with CrewRig() as rig:
        rig.studio()
        v, fake = _finished(rig)
        name = v["name"]
        _reviewed(rig, name)
        rig.api("POST", f"planner/plan/{name}/rule", {"id": "o1", "accept": True})
        rig.api("POST", f"planner/plan/{name}/rule", {"id": "o2", "accept": False})
        path = plan_store.journal(plan_store.where(rig.proj, rig.state), name)
        data, whole = path.read_bytes(), plan_store.read(path)
        cut, bad, memo = path.with_name("cut.jsonl"), [], {}
        for k in range(len(data) + 1):
            cut.write_bytes(data[:k])
            got, n = plan_store.read(cut), data[:k].count(b"\n")
            if n not in memo:
                memo[n] = planner.replay(whole[:n])
            st = planner.replay(got) if got == whole[:n] else None
            if st is None or (st["plan"], st["reviews"], st["state"]) != (memo[n]["plan"], memo[n]["reviews"], memo[n]["state"]):
                bad.append(k)
        last = memo.get(len(whole)) or {"reviews": []}
        ctx.check(f"{len(data) + 1} cuts, each reads back to its last whole line, the same plan and list: bad at {bad[:5]}",
                  not bad and [e["e"] for e in whole][-4:] == ["reviewing", "review", "ruling", "ruling"]
                  and [o["ruled"] for r in last["reviews"] for o in r["objections"]] == ["accepted", "rejected", ""])


@test
def test_the_ready_line_names_the_questions_still_open(ctx: Ctx):
    """3.6.0.33 O5: the ready line said "the plan lacks nothing" with two questions still open (the outside review's
    run). With no question open it stays as it was; with N open it names them: reviewed, every objection ruled, no
    section missing, and N question(s) still open; it never says the plan lacks nothing while one is. Still ready:
    making a workflow from it stays allowed. Red on 8c03a0f3: W.READY with two open."""
    from halo_harness.crew import plan_review
    from halo_harness.crew import planner_words as W

    def st(open_: list) -> dict:
        return {"state": "done", "plan": {"tasks": [{"id": "t1", "title": "Make it"}], "problems": [], "open": open_},
                "reviews": [{"objections": []}], "turn": {}, "talk": [], "model": ""}
    none, two, one = (plan_review.part(st(x)) for x in ([], ["Which feed format?", "Who signs it off?"], ["Which port?"]))
    ctx.check(f"none open: the line as it was: {none['line']!r}", none["ready"] is True and none["line"] == W.READY)
    ctx.check(f"two open: named, never 'lacks nothing': {two['line']!r}",
              two["ready"] is True and two["line"] == "Ready: reviewed, every objection ruled, no section missing, and 2 "
                                                     "questions are still open (Which feed format?; Who signs it off?)."
              and "lacks nothing" not in two["line"])
    ctx.check(f"one open: {one['line']!r}", one["line"].endswith("and 1 question is still open (Which port?)."))


@test
def test_planner_page_a_review_row_its_list_by_clicks_and_keys_and_its_words(ctx: Ctx):
    """3.6.0.30 P3 ruling 7: the review row (its word, its sentence with the cost), the one list's head (to rule,
    accepted, rejected, ready), the keys in the list (A, R, Up / Down; other letters swallowed), the focus after a
    ruling; in the talk the row sits above the workflow's row, and no round is drawn while a review is the turn."""
    got = _plan_node("""
const W = await import(%s);
out.key = ['a', 'R', 'ArrowDown', 'ArrowUp', '1', 'g', 'Enter'].map((k) => (M.reviewKey(k, {ctrl: false, meta: false, alt: false}) || {kind: null}).kind);
out.ctrl = M.reviewKey('a', {ctrl: true, meta: false, alt: false});
const obs = [{id: 'o1', ruled: 'accepted'}, {id: 'o2', ruled: ''}, {id: 'o3', ruled: 'rejected'}, {id: 'o4', ruled: ''}];
out.next = [M.nextWaiting(obs, 1), M.nextWaiting(obs, 3), M.nextWaiting([{id: 'o1', ruled: 'accepted'}], 0)];
out.word = [M.reviewWord({n: 0, max: 3}, W.REVIEW, W.reviewAgain), M.reviewWord({n: 1, max: 3}, W.REVIEW, W.reviewAgain)];
out.line = W.reviewLine('about $0.0123');
out.head = [W.listHead({objections: obs, waiting: 2, ready: false, line: 'Not ready: 2 objections to rule.'}),
            W.listHead({objections: obs.slice(0, 1), waiting: 0, ready: true, line: 'Ready'}),
            W.listHead({objections: obs.slice(0, 1), waiting: 0, ready: false, line: 'Not ready: the plan still lacks 1 thing (x).'})];
out.by = Object.keys(W.BY).map((k) => W.BY[k].mark && W.BY[k].word ? k : '');
out.again = typeof W.againTitle === 'function' ? [W.againTitle('review'), W.againTitle('ask'), W.againTitle(undefined)] : null;
""" % json.dumps((PLAN_UI / "plannerWords.ts").resolve().as_uri()), module="reviewList.ts")
    again = got.get("again") or ["", "", ""]
    ctx.check(f"Ask again's hover: a review's says its two calls and the review row; a round's the same answers: {again}",
              again[0] == "The review once more: two calls, their cost said in the review row" and again[0] != again[1]
              and again[1] == again[2] == "The same answers once more: a new call, its cost said above"
              and "title={T.againTitle(v.turn?.kind)}" in (PLAN_UI / "PlanRound.tsx").read_text(encoding="utf-8"))
    ctx.check(f"keys: A accepts, R rejects, Up / Down move, other letters and digits swallowed, Enter and Ctrl left: {got}",
              got.get("key") == ["accept", "reject", "next", "prev", "swallow", "swallow", None] and got.get("ctrl") is None)
    ctx.check(f"after a ruling the focus goes to the next waiting one: {got.get('next')}", got.get("next") == [3, 1, 0])
    ctx.check(f"the button: the first review, then Review again (2 of 3): {got.get('word')}",
              got.get("word") == ["Review this plan", "Review again (2 of 3)"])
    ctx.check(f"the row's sentence says what runs and its cost: {got.get('line')!r}",
              "two calls; cost: about $0.0123." in got.get("line", "") and "an architect and a critic" in got.get("line", ""))
    ctx.check(f"3.6.0.33 O6: the readers are two calls on the plan's own model, each without the other's answer, never "
              f"independent: {got.get('line')!r}",
              "on this plan's own model, each without the other's answer" in got.get("line", "")
              and "independent" not in got.get("line", "").lower())
    ctx.check(f"the list's head counts them and says ready, or what is open: {got.get('head')}",
              got.get("head") == ["4 objections: 2 to rule · 1 accepted · 1 rejected", "1 objection: 0 to rule · 1 accepted · 0 rejected · ready",
                                  "1 objection: 0 to rule · 1 accepted · 0 rejected · Not ready: the plan still lacks 1 thing (x)."]
              and got.get("by") == ["architect", "critic", "both"])
    talk = (PLAN_UI / "Planner.tsx").read_text(encoding="utf-8")
    rev = (PLAN_UI / "PlanReview.tsx").read_text(encoding="utf-8")
    ctx.check("in the talk: the review row above the workflow's row; no round while a review is the turn; the list stops "
              "the keys it handles and every card has a mark and a word",
              talk.index("<PlanReview v={view} />") < talk.index("<PlanSetup v={view} />")
              and 'view.turn?.kind !== "review" && <PlanRound' in talk and "e.stopPropagation();" in rev
              and "{by.mark}</span> {by.word}" in rev and "{ruled.mark}</span> {ruled.word}" in rev)


@test
def test_planner_review_a_card_says_what_accepting_changes_whatever_the_readers_words_say(ctx: Ctx):
    """The one review (M1, M3, S5). A card showed the reader's words only, and Accept applied the change behind them:
    words about a risk could take out every task. Halo says what the change does, from the change itself; a ruling
    says what it did; a review of his that stopped is no unfinished plan."""
    from halo_harness.crew import plan_review, planner, planner_words as W
    rec = [{"e": "start", "name": "p", "goal": "a price list", "depth": "quick", "rounds_max": 1, "model": "or:mock/crew-try"},
           {"e": "final", "line": "x", "patch": {
               "for_whom": "staff", "done_when": ["It loads."], "risks": ["A late feed."],
               "tasks": [{"title": "Read the feed", "files": ["shop/feed.py"], "check": "pytest"},
                         {"title": "Show the list", "files": ["shop/list.py"], "check": "pytest"}]}},
           {"e": "review", "n": 1, "line": "back", "objections": [
               {"id": "o1", "by": "critic", "about": "risks", "problem": "p1", "say": "Add a risk line about a broken feed.",
                "change": {"risks": ["A broken feed."], "drop": ["Read the feed", "Show the list"]}},
               {"id": "o2", "by": "architect", "about": "t2", "problem": "p2", "say": "Give it a real check.",
                "change": {"tasks": [{"title": "Show the list", "check": "python -m pytest tests/test_list.py"}],
                           "drop": ["A late feed."], "done_when": ["The tests pass."]}}]}]
    does = {o["id"]: o["does"] for o in plan_review.part(planner.replay(rec))["objections"]}
    ctx.check(f"words about a risk, a change that takes out both tasks: the card says so: {does.get('o1')}",
              does.get("o1") == ['takes out the task t1 "Read the feed"', 'takes out the task t2 "Show the list"',
                                 'adds to the risks: "A broken feed."'])
    ctx.check(f"a task changed, a line out, a line in: {does.get('o2')}",
              does.get("o2") == ['changes t2 "Show the list": its check', 'takes out of the risks: "A late feed."',
                                 'adds to what done means: "The tests pass."'])
    st = planner.replay(rec + [{"e": "ruling", "id": "o2", "accept": True}])
    part = plan_review.part(st)
    ctx.check(f"accepted: the line says what the ruling did, and a ruled card lists nothing more: {st['line']!r}",
              st["line"] == W.RULED_ACCEPTED.format(id="o2") and part["objections"][1]["does"] == []
              and "Review 1 is back" not in st["line"])
    st = planner.replay(rec + [{"e": "ruling", "id": "o2", "accept": True}, {"e": "ruling", "id": "o2", "accept": True},
                               {"e": "ruling", "id": "o1", "accept": False}])
    ctx.check(f"rejected: its own line, both tasks still there, ready: {st['line']!r} {len(st['plan']['tasks'])}",
              st["line"] == W.RULED_REJECTED.format(id="o1") and len(st["plan"]["tasks"]) == 2
              and plan_review.part(st)["ready"] is True)
    again = {"id": "o3", "by": "critic", "about": "t2", "problem": "p3", "say": "The same check once more.",
             "change": {"tasks": [{"title": "Show the list", "check": "python -m pytest tests/test_list.py"}]}}
    st = planner.replay(rec + [{"e": "ruling", "id": "o2", "accept": True}, {"e": "ruling", "id": "o1", "accept": False},
                               {"e": "review", "n": 2, "line": "back", "objections": [again]}])
    ctx.check(f"a change the plan already has says so: {plan_review.part(st)['objections'][2]['does']}",
              plan_review.part(st)["objections"][2]["does"] == [W.DOES_NOTHING])
    st = planner.replay(rec + [{"e": "ruling", "id": "o2", "accept": True}, {"e": "ruling", "id": "o1", "accept": False},
                               {"e": "reviewing", "n": 2}, {"e": "stopped", "why": "stop", "line": "Stopped."}])
    ctx.check(f"a review that stopped: another review says its own way on, not 'not finished': {plan_review.refusal(st)!r}",
              plan_review.refusal(st) == W.REVIEW_HELD and "not finished" not in plan_review.refusal(st))
    ctx.check("a reader's change has one way to take something out", "drop_tasks" not in plan_review.CHANGE_KEYS)
    card = (PLAN_UI / "PlanReview.tsx").read_text(encoding="utf-8")
    ctx.check("the card draws the engine's list under the reader's proposal, for an objection not yet ruled",
              'data-testid="plan-objection-does"' in card and "o.does.map(" in card and "{T.IF_ACCEPTED}" in card)


@test
def test_planner_review_a_press_and_a_reject_leave_a_plan_file_he_changed(ctx: Ctx):
    """The one review (M2). A review's press, its coming back and a Reject wrote plan.md again from the data: an edit of
    his in a finished plan was lost while the row said "Nothing in the plan changes until you accept an objection".
    A line that leaves the plan as it was writes no file he changed; an accepted objection changes the plan and writes
    both. And plan.md no longer tells him to edit plan.yaml, which Halo never read back."""
    from halo_harness.crew import planner_words as W
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        trust(rig.proj)
        v, fake = _finished(rig)
        name = v["name"]
        md = rig.proj / ".halo" / "plans" / name / "plan.md"
        head = md.read_text(encoding="utf-8").splitlines()[2] if md.is_file() else ""
        ctx.check(f"plan.md says what is true of a hand edit, and not to edit plan.yaml: {head[:80]!r}",
                  "change that file" not in head and "stays until the plan next changes" in head)
        md.write_text(md.read_text(encoding="utf-8") + "\nMY OWN NOTE\n", encoding="utf-8")
        st, v = _reviewed(rig, name)
        obs = (v.get("review") or {}).get("objections") or []
        kept = ["MY OWN NOTE" in md.read_text(encoding="utf-8")]
        v = rig.api("POST", f"planner/plan/{name}/rule", {"id": obs[0]["id"], "accept": False})[1]
        kept.append("MY OWN NOTE" in md.read_text(encoding="utf-8"))
        ctx.check(f"the press, the review coming back and a Reject left his line in plan.md: {st} {len(obs)} {kept}",
                  st == 200 and len(obs) >= 2 and kept == [True, True] and v["line"] == W.RULED_REJECTED.format(id=obs[0]["id"]))
        v = rig.api("POST", f"planner/plan/{name}/rule", {"id": obs[1]["id"], "accept": True})[1]
        ctx.check(f"Accept changes the plan: both files are written from it: {v['line']!r}",
                  "MY OWN NOTE" not in md.read_text(encoding="utf-8") and v["line"] == W.RULED_ACCEPTED.format(id=obs[1]["id"]))


@test
def test_planner_review_system_texts_are_halos_own_pinned_and_in_budget(ctx: Ctx):
    import hashlib
    from halo_harness.crew import plan_review
    # The words are pinned: a change of either text changes its hash, and the notes' verbatim copy (the briefs' planner3
    # notes.md, "The two system texts") is updated with it.
    for name, sha, size in (("ARCHITECT", "d0b72ffa273dc21f7b92bd6206550477f8923dda4974179b2195890c2e1a9cc1", 1390),
                            ("CRITIC", "29277b0e0f6daa48cd6292f77d26c2fc707d4604bf6a7d0a03ccfcfdc5c97d8c", 1428)):
        text = getattr(plan_review, name, "")
        got = hashlib.sha256(text.encode("utf-8")).hexdigest()
        n = len(text.encode("utf-8"))
        ctx.check(f"{name}: {n:,} bytes (at most 1,500), sha256 {got}", 0 < n <= 1500 and got == sha and n == size)
        ctx.check(f"{name} says it has not read the project and never sees the other's answer",
                  "You have NOT read the project" in text and "neither of you sees the other's answer" in text)


# ---- 3.6.0.43 H4: his answer to round 1's who-question fills "Who it is for" (crew/planner.py _who_words) ------------
# The owner's sitting on 3.6.0.42: the planner model wrote no for_whom in any of its six replies, though round 1 asked
# who the tool is for and he answered; nothing carried his answer there and no ruling may (plan_review.CHANGE_KEYS), so
# the plan could never read ready.

def _who(entry) -> object:
    return (entry or {}).get("for_whom")


@test
def test_planner_his_answer_to_round_ones_who_question_fills_who_it_is_for(ctx: Ctx):
    """T1: his pick, his own words, or You decide (its recommended option) for round 1's who-question is copied onto
    the answer's own line, the line otherwise as before; the replayed plan holds those words and lacks no "Who it is
    for". A later reply may still reword it. Red on 9e494e48: no line carried it."""
    from halo_harness.crew import planner, planner_words as W
    rest = [{"id": "q2", "pick": 0}, {"id": "q3", "pick": 1}]
    got = []
    for how, want in (({"pick": 0}, "a"), ({"pick": 1}, "b"), ({"words": "  Only the   night shift "}, "Only the night shift"),
                      ({"decide": True}, "a")):
        entry, error = planner.answer(_round_one(), {"round": 1, "answers": [{"id": "q1", **how}] + rest})
        plan = planner.replay(_round_one_record() + [entry])["plan"] if entry else {}
        line = {"e": "answer", "n": 1, "answers": [{"id": "q1", **({"words": want} if "words" in how else how)}] + rest,
                "enough": False}
        got.append((how, _who(entry), plan.get("for_whom"), error == "" and _who(entry) == want
                    and plan.get("for_whom") == want and W.PROBLEM_FOR not in plan.get("problems", [W.PROBLEM_FOR])
                    and {k: v for k, v in (entry or {}).items() if k != "for_whom"} == line))
    ctx.check(f"each answer to 'Who uses it?' is on its own line and in the plan, which lacks no Who it is for: {got}",
              all(x[-1] for x in got))
    entry = planner.answer(_round_one(), {"round": 1, "answers": [{"id": "q1", "decide": True}] + rest})[0]
    st = planner.replay(_round_one_record() + [entry])
    ctx.check(f"You decide: the recommended option fills it and is still kept as an assumption: {st['plan']['assumptions']}",
              st["plan"]["for_whom"] == "a" and st["plan"]["assumptions"] == [{"question": "Who uses it?", "took": "a", "why": "w"}])
    nxt = {"e": "round", "n": 2, "topic": "scope", "questions": _asked(4, "Is there a search?", "What is left out?"),
           "patch": {"for_whom": "The shop's staff, the day and the night shift"}}
    st = planner.replay(_round_one_record() + [entry, nxt])
    ctx.check(f"the next call is sent it, and a later reply may reword it: {st['plan']['for_whom']!r}",
              '"for_whom": "a"' in planner.record(planner.replay(_round_one_record() + [entry]))
              and st["plan"]["for_whom"] == "The shop's staff, the day and the night shift")


@test
def test_planner_no_answer_is_copied_into_who_it_is_for_in_any_other_case(ctx: Ctx):
    """T2 (guards): nothing is copied when round 1's reply already wrote for_whom (the model's words stay), when he left
    the who-question unanswered (Enough: it stays open and the plan lacks it), when round 1 asks no who-question, when
    the who-question is round 2's, or when his answer is a placeholder ('None' picked, 'n/a' or 'TBD' typed)."""
    from halo_harness.crew import planner, planner_words as W

    def run(rec, body):
        entry, _error = planner.answer(planner.replay(rec), body)
        return entry, (planner.replay(rec + [entry])["plan"] if entry else {})
    picks = [{"id": f"q{i}", "pick": 0} for i in (1, 2, 3)]
    entry, plan = run(_round_one_record(patch={"for_whom": "The shop's staff"}), {"round": 1, "answers": picks})
    ctx.check(f"round 1's reply wrote it: no copy, the model's words stay: {entry} {plan.get('for_whom')!r}",
              entry is not None and "for_whom" not in entry and plan["for_whom"] == "The shop's staff")
    entry, plan = run(_round_one_record(), {"round": 1, "answers": picks[1:], "enough": True})
    ctx.check(f"Enough with the who-question unanswered: no copy, it stays open, the plan lacks it: {entry} {plan.get('open')}",
              entry is not None and "for_whom" not in entry and plan["for_whom"] == "" and plan["open"] == ["Who uses it?"]
              and W.PROBLEM_FOR in plan["problems"])
    first = _asked(1, "When is it done?", "Where does it run?", "How many items does it hold?")
    entry, plan = run(_round_one_record(first), {"round": 1, "answers": picks})
    ctx.check(f"round 1 asks no who-question: no copy: {entry}",
              entry is not None and "for_whom" not in entry and plan["for_whom"] == "" and W.PROBLEM_FOR in plan["problems"])
    rec = _round_one_record(first) + [entry, {"e": "round", "n": 2, "topic": "scope", "patch": {},
                                              "questions": _asked(4, "Who uses it?", "Is there a search?", "What is left out?")}]
    entry, plan = run(rec, {"round": 2, "answers": [{"id": f"q{i}", "pick": 0} for i in (4, 5, 6)]})
    ctx.check(f"the who-question asked in round 2: no copy: {entry}",
              entry is not None and "for_whom" not in entry and plan["for_whom"] == "" and W.PROBLEM_FOR in plan["problems"])
    held = [{"id": "q1", "text": "Who uses it?", "why": "w", "options": ["None", "The shop's staff"]}] + \
        _round_one_record()[1]["questions"][1:]
    got = []
    for how in ({"pick": 0}, {"words": "n/a"}, {"words": "TBD"}):
        entry, plan = run(_round_one_record(held), {"round": 1, "answers": [{"id": "q1", **how}] + picks[1:]})
        got.append((how, entry is not None and "for_whom" not in entry and plan["for_whom"] == ""
                    and W.PROBLEM_FOR in plan["problems"]))
    ctx.check(f"a placeholder answer ('None' picked, 'n/a' or 'TBD' typed): no copy: {got}", all(ok for _h, ok in got))


@test
def test_planner_an_answer_line_written_by_3_6_0_42_replays_as_before(ctx: Ctx):
    """T3 (a guard): an answer line without for_whom (every line 3.6.0.42 wrote) replays exactly as it did: round 1's
    who-question answered, the plan has no Who it is for and says so, so a plan kept from before never changes."""
    from halo_harness.crew import planner, planner_words as W
    line = {"e": "answer", "n": 1, "answers": [{"id": f"q{i}", "pick": 0} for i in (1, 2, 3)], "enough": False, "at": 3.0}
    st = planner.replay(_round_one_record() + [line])
    ctx.check(f"the old line: no Who it is for, the line that says so, his pick a decision only: {st['plan']['for_whom']!r} "
              f"{st['plan']['problems']}", st["plan"]["for_whom"] == "" and W.PROBLEM_FOR in st["plan"]["problems"]
              and [d["chosen"] for d in st["plan"]["decisions"]] == ["a", "a", "a"])


@test
def test_planner_a_model_that_never_writes_who_it_is_for_gives_a_plan_that_can_read_ready(ctx: Ctx):
    """T4, the owner's sitting through Studio's routes: a stand-in that leaves for_whom out of every reply (planner_fake
    "no-for-whom"). Start, every round answered, the plan's last write, Review, every objection accepted: "Who it is for"
    holds his pick (the page's For:, plan.yaml, plan.md) and the review reads ready. Red on 9e494e48: "Not ready: the
    plan still lacks 1 thing (Who it is for is missing.)."."""
    import yaml
    from halo_harness.crew import plan_store, planner_words as W
    from tests.helpers.planner_fake import Fake
    from tests.helpers.trust_dir import trust
    with CrewRig() as rig:
        rig.studio()
        trust(rig.proj)
        _plan_rig(rig, Fake(shape="no-for-whom"))
        st, v = _start(rig)
        name, who = v["name"], v["round"]["questions"][0]
        for _ in range(6):
            if v.get("state") != "answering":
                break
            rig.api("POST", f"planner/plan/{name}/answer", {"round": v["round"]["n"], "answers": _answers(v, "pick", "pick", "pick")})
            v = _settled(rig, name)
        rec = plan_store.read(plan_store.journal(plan_store.where(rig.proj, rig.state), name))
        wrote = [e["e"] for e in rec if "for_whom" in (e.get("patch") or {})]
        ctx.check(f"five rounds answered and the plan's last write; no reply wrote for_whom: {v['state']} {v['round_n']} {wrote}",
                  st == 200 and v["state"] == "done" and v["round_n"] == 5 and wrote == []
                  and who["text"] == "Who uses the price list first?" and who["options"][0] == "Who A (recommended)")
        v = _reviewed(rig, name)[1]
        for o in v["review"]["objections"]:
            v = rig.api("POST", f"planner/plan/{name}/rule", {"id": o["id"], "accept": True})[1]
        d = rig.proj / ".halo" / "plans" / name
        md, yml = ((d / f).read_text(encoding="utf-8") if (d / f).is_file() else "" for f in ("plan.md", "plan.yaml"))
        ctx.check(f"every objection accepted: Who it is for holds his pick, in the plan and its files, and it reads ready: "
                  f"{v['plan']['for_whom']!r} {v['review']['line']!r}",
                  v["plan"]["for_whom"] == "Who A (recommended)" and v["review"]["ready"] is True
                  and v["review"]["line"] == W.READY and len(v["review"]["objections"]) == 3
                  and "## Who it is for\n\nWho A (recommended)\n" in md and (yaml.safe_load(yml) or {}).get("for_whom") == "Who A (recommended)")
        rec = plan_store.read(plan_store.journal(plan_store.where(rig.proj, rig.state), name))
        lines = [(e["n"], e.get("for_whom")) for e in rec if e["e"] == "answer"]
        ctx.check(f"round 1's answer line carries his pick, the others nothing: {lines}",
                  lines == [(1, "Who A (recommended)"), (2, None), (3, None), (4, None), (5, None)])


@test
def test_planner_the_who_question_through_studio_quick_you_decide_left_open_and_another_who(ctx: Ctx):
    """T4 (a)-(d), through Studio's routes, no reply writing for_whom: (b) Quick, its one round asking "Who uses the
    price list first?": his pick fills it; (c) You decide: its recommended option fills it and is still kept as an
    assumption; (a) round 1's first who-question left unanswered (Enough) and a second answered: nothing is copied and
    the first stays open; (d) a first question "Who will maintain it after launch?" is not who it is for: not copied
    (a "Who is it for?" after it is)."""
    from halo_harness.crew import planner_words as W
    from tests.helpers.planner_fake import Fake

    class Asks(Fake):  # round 1 asks these questions (each with two options, the first recommended)
        def __init__(self, first):
            super().__init__(shape="no-for-whom")
            self.first = first

        def __call__(self, model, system, user, **how):
            got = super().__call__(model, system, user, **how)
            if "NOW: round 1 of " not in user:
                return got
            obj = json.loads(got["text"])
            obj["questions"] = [{"q": q, "why": "w", "options": list(opts)} for q, opts in self.first]
            return {**got, "text": json.dumps(obj)}

    def plan(rig, goal, pick):
        st, v = _start(rig, goal=goal, depth="quick")
        qs = v["round"]["questions"]
        answers = [{"id": q["id"], **k} for q, k in zip(qs, pick) if k is not None]
        rig.api("POST", f"planner/plan/{v['name']}/answer", {"round": 1, "answers": answers, "enough": len(answers) < len(qs)})
        return qs, _settled(rig, v["name"])
    p0 = {"pick": 0}
    when = ("When is it done?", ("In a week (recommended)", "In a month"))
    where = ("Where does it run?", ("On my laptop (recommended)", "On a server"))
    maintain = ("Who will maintain it after launch?", ("My colleague (recommended)", "Nobody"))
    for_who = ("Who is it for?", ("My team (recommended)", "Just me"))
    with CrewRig() as rig:
        rig.studio()
        _plan_rig(rig, Fake(shape="no-for-whom"))
        qs, v = plan(rig, "a quick price list", [p0, p0, p0])
        ctx.check(f"(b) Quick: his pick for its who-question fills it, nothing lacking: {qs[0]['text']!r} "
                  f"{v['plan']['for_whom']!r} {v['plan']['problems']}",
                  v["state"] == "done" and v["rounds_max"] == 1 and qs[0]["text"] == "Who uses the price list first?"
                  and v["plan"]["for_whom"] == qs[0]["options"][0] and v["plan"]["problems"] == [])
        qs, v = plan(rig, "a decided price list", [{"decide": True}, p0, p0])
        ctx.check(f"(c) You decide: the recommended option fills it and is still an assumption: {v['plan']['for_whom']!r} "
                  f"{v['plan']['assumptions']}", v["plan"]["for_whom"] == qs[0]["options"][0] == "Who A (recommended)"
                  and v["plan"]["assumptions"] == [{"question": qs[0]["text"], "took": qs[0]["options"][0], "why": qs[0]["why"]}])
        _plan_rig(rig, Asks([for_who, ("Who will use it day to day?", ("The night shift (recommended)", "Everyone")), when]))
        qs, v = plan(rig, "a price list left open", [None, p0, p0])
        ctx.check(f"(a) the first who-question left open, a second answered: nothing copied, the first stays open: "
                  f"{v['plan']['for_whom']!r} {v['plan']['open']} {[x['chosen'] for x in v['plan']['decisions']]}",
                  v["state"] == "done" and v["plan"]["for_whom"] == "" and v["plan"]["open"] == ["Who is it for?"]
                  and W.PROBLEM_FOR in v["plan"]["problems"]
                  and [x["chosen"] for x in v["plan"]["decisions"]] == ["The night shift (recommended)", "In a week (recommended)"])
        _plan_rig(rig, Asks([maintain, when, where]))
        qs, v = plan(rig, "a maintained price list", [p0, p0, p0])
        ctx.check(f"(d) a first question 'Who will maintain it after launch?': not copied, a decision only: "
                  f"{v['plan']['for_whom']!r} {v['plan']['decisions'][:1]}",
                  v["state"] == "done" and v["plan"]["for_whom"] == "" and W.PROBLEM_FOR in v["plan"]["problems"]
                  and v["plan"]["decisions"][0]["chosen"] == "My colleague (recommended)")
        _plan_rig(rig, Asks([maintain, for_who, when]))
        qs, v = plan(rig, "a maintained price list for a team", [p0, {"pick": 1}, p0])
        ctx.check(f"(d) a 'Who is it for?' after it is the who-question: {v['plan']['for_whom']!r}",
                  v["state"] == "done" and v["plan"]["for_whom"] == "Just me")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
