"""halo_harness.studio.planner_api -- the planner's routes: Plan a project, in Agents -> 2 · Workflows (Halo 3.6.0.28 P1).

    GET  planner[?depth=]                    {head, depths, plans}
    GET  planner/plan/<name>                 VIEW
    POST planner/start {goal, depth}         VIEW (the first round's call started)
    POST planner/plan/<name>/answer {round, answers, enough}     VIEW (the next round's call, or the plan's last write)
    POST planner/plan/<name>/again           VIEW (the stopped turn once more)
    POST planner/plan/<name>/stop            VIEW (the wait ended; the reply is dropped when it comes)
    POST planner/plan/<name>/setup {conversation_id}   {changes, line, workflow} (3.6.0.29 P2: the builder's preview
                                             of a finished plan's workflow, held for that builder conversation)
    POST planner/plan/<name>/review          VIEW (3.6.0.30 P3: two readers review the finished plan, one call each)
    POST planner/plan/<name>/rule {id, accept}   VIEW (an objection accepted: its change in the plan; or rejected)

The exact JSON, every state and every line: the contract builder S draws from (crew/planner_words.py is its words).
Every POST is owner-only. The plans are this project's (Studio's folder): crew/plan_store.where.
"""

from __future__ import annotations

import threading

from halo_harness.crew import plan_store, planner, planner_cap, planner_job, planner_window
from halo_harness.crew import planner_words as W
from halo_harness.studio.crew_api import dispatch_table
from halo_harness.studio.owner_proof import owner_only

_START = threading.Lock()  # a plan's name is chosen and its start line written under it


def _w(req) -> dict:
    return plan_store.where(req.cwd, req.state_dir)


def _publish(req):
    from halo_harness.studio.crew_api import _publisher
    return _publisher(req)


def get_index(req):
    from halo_harness.crew.planner_head import head
    w = _w(req)
    depth = str((req.query or {}).get("depth") or "standard")
    depth = depth if depth in planner.DEPTHS else "standard"
    rows = [r for r in (planner_job.row(w, n) for n in plan_store.names(w)) if r]
    rows.sort(key=lambda r: (-r["updated"], r["name"]))
    return 200, {"head": head(w, req.cwd, req.state_dir, depth=depth), "plans": rows,
                 "depths": [{"id": d, "words": W.DEPTH_WORDS[d]} for d in planner.DEPTHS]}


def get_plan(req):
    got = planner_job.view(_w(req), req.params["name"], req.cwd, req.state_dir)
    return (200, got) if got else (404, {"error": W.E_NO_PLAN})


def post_start(req):
    from halo_harness.crew.planner_head import head
    b = req.body or {}
    goal = " ".join(str(b.get("goal") or "").split())
    depth = str(b.get("depth") or "standard")
    if not goal or len(goal) > 2000:
        return 400, {"error": W.E_GOAL}
    if depth not in planner.DEPTHS:
        return 422, {"error": W.E_DEPTH}
    w = _w(req)
    h = head(w, req.cwd, req.state_dir, depth=depth)
    model = planner_cap.model()
    if not model:
        return 409, {"error": W.MODEL_NONE, "head": h}
    rounds_max = planner.rounds_of(depth)
    if h.get("window") is not None:
        fit = h["window"]["rounds_fit"]
        if not h["window"].get("window") or fit < 1:
            words = next((x["text"] for x in h["lines"] if x["key"] in ("fit", "window")), W.NO_WINDOW)
            return 422, {"error": words, "head": h}
        rounds_max = min(rounds_max, fit)
    text = planner.SYSTEM + planner.record(planner.replay([{"e": "start", "name": "x", "goal": goal, "depth": depth,
                                                            "rounds_max": rounds_max}]))
    capped = planner_cap.cap_line(w["talk"] / ".new.spend.json", planner_cap.estimate(model, planner_window.tokens(text))["usd"])
    if capped:
        return 429, {"error": capped, "head": h}
    if _decision_only(model, req.state_dir):  # a session would swap it for another model: the planner never does
        return 409, {"error": W.DECISION_ONLY.format(model=model), "head": h}
    with _START:  # the name and its start line together: two Starts of one goal make two plans
        name = plan_store.new_name(goal, plan_store.names(w) + _folders(w))
        turn = planner_job.claim(w, name)
        if turn is None:
            return 409, {"error": W.E_NOT_ANSWERING.format(state="asking")}
        try:
            planner_job.say(w, name, {"e": "start", "v": 1, "name": name, "goal": goal, "depth": depth,
                                      "rounds_max": rounds_max, "model": model}, _publish(req))
        except Exception:
            planner_job.release(turn)
            raise
    planner_job.run(turn, w, name, req.cwd, req.state_dir, _publish(req))
    return 200, planner_job.view(w, name, req.cwd, req.state_dir)


def _decision_only(model: str, state_dir) -> bool:
    """A decision-only (judge) endpoint: headless.build_session would call the default model in its place."""
    try:
        from halo_harness.guest.hand_out import _routes
        from halo_harness.model import parse_model_ref
        from halo_harness.providers.profiles import decision_only_notice
        ref = parse_model_ref(model, _routes(state_dir))
        return ref.provider == "databricks" and bool(decision_only_notice(ref.model))
    except Exception:
        return False


def _folders(w: dict) -> list:
    try:
        return [p.name for p in w["plans"].iterdir() if p.is_dir()]
    except OSError:
        return []


def _with_turn(req, entry_of):
    """Claim the plan's one turn, write `entry_of(state)`'s line, start the call when the line asks for one."""
    w, name = _w(req), req.params["name"]
    if planner.replay(plan_store.read(plan_store.journal(w, name)))["plan"] is None:
        return 404, {"error": W.E_NO_PLAN}
    turn = planner_job.claim_soon(w, name)  # 3.6.0.33: a call that wrote its last line gives the turn back a moment later
    if turn is None:
        return 409, {"error": W.E_NOT_ANSWERING.format(state="asking")}
    try:
        st = planner.replay(plan_store.read(plan_store.journal(w, name)))  # under the claim: what the last writer wrote
        if st["state"] == "asking":  # a call that was running when Studio ended: no turn is running now
            st.update(state="stopped")
        entry, error = entry_of(st)
        if entry is None:
            planner_job.release(turn)
            return 409 if error.startswith(("this plan", "these answers", "nothing")) else 422, {"error": error}
        st = planner_job.say(w, name, entry, _publish(req))
    except Exception:
        planner_job.release(turn)
        raise
    if st["state"] == "asking":
        planner_job.run(turn, w, name, req.cwd, req.state_dir, _publish(req))
    else:
        planner_job.release(turn)
    return 200, planner_job.view(w, name, req.cwd, req.state_dir)


def post_answer(req):
    return _with_turn(req, lambda st: planner.answer(st, req.body or {}))


def post_again(req):
    def again(st):
        if st["state"] != "stopped":
            return None, W.E_NOT_STOPPED.format(state=st["state"])
        return {"e": "again"}, ""
    return _with_turn(req, again)


def post_stop(req):
    w, name = _w(req), req.params["name"]
    if planner_job.view(w, name, req.cwd, req.state_dir) is None:
        return 404, {"error": W.E_NO_PLAN}
    if not planner_job.stop(w, name):
        return 409, {"error": W.E_NOT_RUNNING}
    return 200, planner_job.view(w, name, req.cwd, req.state_dir)


def post_setup(req):
    """3.6.0.29 P2: the builder's rows for this finished plan's workflow, held for the Workflows tab's builder
    conversation the page names: `builder/apply` writes them, `builder/undo` takes them back. Nothing is called."""
    from halo_harness.crew import builder, plan_setup
    from halo_harness.studio.builder_api import _CID
    cid = str((req.body or {}).get("conversation_id") or "")
    if not _CID.match(cid):
        return 400, {"error": W.E_CID}
    w, name = _w(req), req.params["name"]
    st = planner.replay(plan_store.read(plan_store.journal(w, name)))
    if st["plan"] is None:
        return 404, {"error": W.E_NO_PLAN}
    if st["state"] == "asking" and not planner_job.running(w, name):  # as its view says it: a call Studio's end cut
        st["state"] = "stopped"
    got = plan_setup.offer(w, name, st, req.cwd, req.state_dir)
    if "error" in got:
        return 409, {"error": got["error"]}
    builder.hold(req.state_dir, cid, got.pop("rows"))
    return 200, got


def post_review(req):
    """3.6.0.30 P3: two readers review this finished plan (crew/plan_review.py): his press is the yes. Each refusal is
    one line, and nothing is written or called for it."""
    from halo_harness.crew import plan_review
    w, name = _w(req), req.params["name"]
    st = planner.replay(plan_store.read(plan_store.journal(w, name)))
    if st["plan"] is None:
        return 404, {"error": W.E_NO_PLAN}
    if st["state"] == "asking" and not planner_job.running(w, name):  # as its view says it: a call Studio's end cut
        st["state"] = "stopped"
    why = plan_review.refusal(st)
    if why:
        return 409, {"error": why}
    model = st["model"] or planner_cap.model()
    if not model:
        return 409, {"error": W.MODEL_NONE}
    status, line = plan_review.costs(st, model, planner_cap.path_of(w, name), req.state_dir, req.cwd)
    if status:
        return status, {"error": line}
    return _with_turn(req, lambda now: ({"e": "reviewing", "n": len(now["reviews"]) + 1}, "") if not
                      plan_review.refusal(now) else (None, "nothing to review: " + plan_review.refusal(now)))


def post_rule(req):
    """3.6.0.30 P3: {id, accept}: accept applies that objection's change to the plan (plan_doc.apply) and writes its
    files; reject changes nothing. An id that is not waiting: 409 with its line."""
    from halo_harness.crew import plan_review
    return _with_turn(req, lambda st: plan_review.rule(st, req.body or {}))


_N = r"(?P<name>[a-z0-9][a-z0-9-]{0,47})"
ROUTES: list = [
    ("GET", r"^planner$", get_index),
    ("GET", rf"^planner/plan/{_N}$", get_plan),
    ("POST", r"^planner/start$", owner_only(post_start)),
    ("POST", rf"^planner/plan/{_N}/answer$", owner_only(post_answer)),
    ("POST", rf"^planner/plan/{_N}/again$", owner_only(post_again)),
    ("POST", rf"^planner/plan/{_N}/stop$", owner_only(post_stop)),
    ("POST", rf"^planner/plan/{_N}/setup$", owner_only(post_setup)),
    ("POST", rf"^planner/plan/{_N}/review$", owner_only(post_review)),
    ("POST", rf"^planner/plan/{_N}/rule$", owner_only(post_rule)),
]


def dispatch_planner(req):
    return dispatch_table(req, ROUTES)
