"""halo_harness.crew.planner_job -- one planner turn is one job with a Stop (Halo 3.6.0.28 P1).

    claim(w, name) -> Turn | None       run(turn, w, name, cwd, state_dir, publish)
    stop(w, name) -> bool               stop_all(why="closed")       running(w, name)
    view(w, name, cwd, state_dir) -> VIEW | None        say(w, name, entry, publish)

A turn (an answer, a start, Ask again) starts ONE thread (crew/trial.py's pattern); its model call runs in a thread of
its own, so Stop ends the WAIT at once: the line says the reply is dropped, and when the call comes back its cost is
settled all the same (a billed call is counted, crew/planner_cap.py); a Stop that comes before the call was sent (the
turn still read what the server has loaded) sends and charges nothing. Studio's end (studio/server.py server_close)
stops every turn the same way ("Studio was closed during the call"); nothing of a turn outlives Studio's process (its
threads are daemons). The record is written one whole line at a time (crew/plan_store.append) and the plan's files
after it, so Studio killed at any moment reads back to the last whole answer; a call that was running then reads as
stopped (INTERRUPTED) and Ask again sends the same answers.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from halo_harness.crew import builder, builder_cap, plan_doc, plan_store, planner, planner_cap, planner_window
from halo_harness.crew import planner_words as W

RUNNING: dict = {}  # str(record path) -> Turn
_LOCK = threading.Lock()
WAIT_S = 0.2


class Turn:
    def __init__(self, path) -> None:
        self.path = path
        self.stop = threading.Event()
        self.done = threading.Event()
        self.ended = threading.Event()  # 3.6.0.33: set just before the turn's last line (`_last`); claim_soon reads it
        self.why = "stop"


def running(w: dict, name: str) -> bool:
    with _LOCK:
        return str(plan_store.journal(w, name)) in RUNNING


def claim(w: dict, name: str) -> Optional[Turn]:
    path = plan_store.journal(w, name)
    with _LOCK:
        if str(path) in RUNNING:
            return None
        turn = RUNNING[str(path)] = Turn(path)
        return turn


SOON_S = 1.0


def claim_soon(w: dict, name: str, wait_s: float = SOON_S) -> Optional[Turn]:
    """3.6.0.33: claim(), for a press. A call writes its last line (the view shows it) and gives the turn back a moment
    later (`_turn`: say, then release): a press that arrives in between found the turn held and was refused, though no
    call was running any more. When the held turn has said, or is saying, its last line (`ended`), wait for it to
    come back (at most `wait_s`), then claim. Any other held turn (a call that really runs, or another press between
    its own claim and its line) is refused at once: None, and nothing waits. A turn Studio's end stopped (`why`
    closed) is never followed by a fresh one: None."""
    turn = claim(w, name)
    if turn is not None:
        return turn
    with _LOCK:
        held = RUNNING.get(str(plan_store.journal(w, name)))
    if held is None:
        return claim(w, name)
    if not held.ended.is_set() or held.why == "closed":
        return None
    held.done.wait(wait_s)
    if held.why == "closed":
        return None
    return claim(w, name)


def _owns(turn: Turn) -> bool:
    with _LOCK:
        return RUNNING.get(str(turn.path)) is turn


def release(turn: Turn) -> None:
    with _LOCK:
        if RUNNING.get(str(turn.path)) is turn:
            RUNNING.pop(str(turn.path), None)
    turn.done.set()


def say(w: dict, name: str, entry: dict, publish: Optional[Callable] = None) -> dict:
    """One whole line onto the record, the plan's files after it, the feed told; the state after it."""
    was = planner.replay(plan_store.read(plan_store.journal(w, name)))["plan"]
    plan_store.append(plan_store.journal(w, name), {**entry, "at": round(time.time(), 3)})
    st = planner.replay(plan_store.read(plan_store.journal(w, name)))
    if st["plan"] is not None:  # a line that leaves the plan as it was (a stop, a review's press, a Reject) mends only:
        plan_store.write_files(w, st["plan"], mend=st["plan"] == was)  # a file he changed by hand stays as he left it
    if publish is not None:
        try:
            publish({"session_id": "studio", "event": "crew", "data": {"plan": {
                "name": name, "state": st["state"], "round_n": len(st["rounds"]), "line": st["line"]}}})
        except Exception:
            pass
    return st


def run(turn: Turn, w: dict, name: str, cwd, state_dir, publish=None) -> None:
    threading.Thread(target=_turn, args=(turn, w, name, cwd, state_dir, publish), name=f"crew-plan-{name}",
                     daemon=True).start()


def _last(turn: Turn, w, name, entry: dict, publish) -> dict:
    """The turn's last line: `ended` is set just before it is said, so a press from then on waits for the hand-back."""
    turn.ended.set()
    return say(w, name, entry, publish)


def _turn(turn: Turn, w, name, cwd, state_dir, publish) -> None:
    try:
        st = planner.replay(plan_store.read(turn.path))
        if (st.get("turn") or {}).get("kind") == "review":  # 3.6.0.30 P3: the two readers' calls (crew/plan_review.py)
            from halo_harness.crew import plan_review
            entry = plan_review.turn(turn, st, w, name, cwd, state_dir, keep=planner._unanswered(st))  # noqa: SLF001
            if entry is not None and _owns(turn):
                _last(turn, w, name, entry, publish)
            return
        finish = (st.get("turn") or {}).get("kind") == "finish"
        model, user = st["model"], planner.record(st)
        text = planner.SYSTEM + user
        f = planner_window.facts(model, state_dir, cwd, system=planner.SYSTEM, user=user, max_tokens=planner.MAX_TOKENS)
        if f is not None and not planner_window.fits(f, text):  # never a cut record: nothing is sent
            _last(turn, w, name, planner.final_without_call(st, W.WHY_WINDOW) if finish else
                  {"e": "stopped", "why": "window", "line": W.RECORD_TOO_BIG.format(window=f.get("window") or 0)}, publish)
            return
        spend = planner_cap.path_of(w, name)
        est = planner_cap.estimate(model, planner_window.tokens(text))
        capped = planner_cap.cap_line(spend, est["usd"])
        if capped:
            _last(turn, w, name, planner.final_without_call(st, W.WHY_CAP) if finish else
                  {"e": "stopped", "why": "cap", "line": capped}, publish)
            return
        got = _call(turn, model, user, spend, est["usd"], state_dir, cwd)
        if not _owns(turn):  # the plan's turn is no longer this one (its Studio's record of it is gone): write nothing
            return
        if turn.stop.is_set():
            _last(turn, w, name, {"e": "stopped", "why": turn.why, "line": W.CLOSED if turn.why == "closed" else W.STOPPED},
                  publish)
        elif "error" in got:
            _last(turn, w, name, {"e": "stopped", "why": "failed", "line": W.FAILED.format(error=got["error"])}, publish)
        else:
            _last(turn, w, name, planner.take(st, got.get("text")), publish)
    except Exception as e:  # the record stays whole: the turn says it ended, Ask again is the way on
        try:
            _last(turn, w, name, {"e": "stopped", "why": "failed",
                                  "line": W.FAILED.format(error=f"{type(e).__name__}: {e}"[:200])}, publish)
        except Exception:
            pass
    finally:
        release(turn)


def _call(turn: Turn, model: str, user: str, spend, est_usd: float, state_dir, cwd=None, system=None) -> dict:
    """The model call in a thread of its own: charged before, settled after (also when the turn was stopped and the
    reply is dropped); returns its reply, {"error"}, or {} when the wait was stopped. Its session is built in Studio's
    folder (`cwd`), so it reaches the server his session there reaches, the one the head read (planner_window).
    `system`: a reader's own text for a review's call (crew/plan_review_text.py); else the interview's SYSTEM."""
    if turn.stop.is_set():  # Stop, or Studio's end, while the turn still read the server: nothing is sent or charged
        return {}
    cid = planner_cap.charge(spend, est_usd)
    box: dict = {}
    came = threading.Event()

    def call() -> None:
        try:
            got = builder._call(model, system or planner.SYSTEM, user, state_dir=state_dir, max_tokens=planner.MAX_TOKENS,
                                as_session=True, cwd=cwd)
            box["got"] = got
            # an `ol:` model on a host with a key is an account somewhere, not his machine: its call is not free
            free = bool(got.get("local")) and (not model.startswith("ol:") or planner_cap.is_local(model))
            unknown = not isinstance(got.get("cost_usd"), (int, float)) and not free
            cost = builder_cap.cost_of({**got, "local": free})
            if unknown and not (got.get("input_tokens") or got.get("output_tokens")):
                cost = est_usd  # no price and no usage said: the call counts what it was charged, never $0
            planner_cap.settle(spend, cid, cost, unknown)
        except Exception as e:
            box["error"] = f"{type(e).__name__}: {str(e)[:160]}"
            planner_cap.settle(spend, cid, 0.0)
        finally:
            came.set()
    threading.Thread(target=call, name="crew-plan-call", daemon=True).start()
    while not came.wait(WAIT_S):
        if turn.stop.is_set():
            return {}
    if turn.stop.is_set():
        return {}
    return {"error": box["error"]} if "error" in box else (box.get("got") or {})


def stop(w: dict, name: str, why: str = "stop", wait_s: float = 5.0) -> bool:
    with _LOCK:
        turn = RUNNING.get(str(plan_store.journal(w, name)))
    if turn is None:
        return False
    turn.why = why
    turn.stop.set()
    turn.done.wait(wait_s)
    return True


def stop_all(why: str = "closed", wait_s: float = 3.0) -> None:
    """Studio's end: every running turn ends its wait and says so (its call's cost is still settled)."""
    with _LOCK:
        turns = list(RUNNING.values())
    for t in turns:
        t.why = why
        t.stop.set()
    end = time.monotonic() + wait_s
    for t in turns:
        t.done.wait(max(0.0, end - time.monotonic()))


def view(w: dict, name: str, cwd, state_dir) -> Optional[dict]:
    from halo_harness.crew import plan_review
    from halo_harness.crew.planner_head import head
    if not plan_store.name_ok(name):
        return None
    entries = plan_store.read(plan_store.journal(w, name))
    st = planner.replay(entries)
    if st["plan"] is None:
        return None
    if st["state"] == "asking" and not running(w, name):  # a call that was running when Studio ended
        review = (st["turn"] or {}).get("kind") == "review"  # 3.6.0.30 P3: a review's own way on (two calls)
        st.update(state="stopped", line=W.REVIEW_INTERRUPTED if review else W.INTERRUPTED)
    files = plan_store.write_files(w, st["plan"], mend=True)  # a read: a file he changed by hand is left as it is
    rnd = st["rounds"][-1] if st["rounds"] else None
    topic_words = planner.topic(st["depth"], rnd["n"])[1] if rnd else ""
    turn = dict(st["turn"], since=st["updated"]) if st["turn"] and st["state"] in ("asking", "stopped") else None
    return {"name": name, "goal": st["goal"], "depth": st["depth"], "rounds_max": st["rounds_max"],
            "round_n": len(st["rounds"]), "state": st["state"], "line": st["line"], "notes": st["notes"],
            "turn": turn, "plan": st["plan"], "counts": plan_doc.counts(st["plan"]), "files": files,
            "round": None if rnd is None else {**rnd, "topic_words": topic_words,
                                               "questions": [{**q, "recommended": 0} for q in rnd["questions"]],
                                               "given": st["given"] if st["state"] != "answering" else {}},
            "head": head(w, cwd, state_dir, st=st), "setup": _setup(w, name, cwd, state_dir, st),
            "review": plan_review.part(st)}


def _setup(w: dict, name: str, cwd, state_dir, st: dict) -> dict:
    """3.6.0.29 P2: the workflow this plan makes, made or not, and for a finished plan that cannot become one (no task;
    kept in Halo's home) the one line why, which the page draws where the button would be."""
    from halo_harness.crew import plan_setup
    got = plan_setup.status(w, name, cwd, state_dir, plan=st.get("plan"))
    why = plan_setup.refusal(w, st, got) if st.get("state") == "done" and not got["made"] else ""
    # W-C5: a setup now would get no review and test steps (the shipped review not read): the row beside the button says so
    return {**got, "why": why, **({} if plan_setup._review(cwd, state_dir) else {"review": False})}


def row(w: dict, name: str) -> Optional[dict]:
    st = planner.replay(plan_store.read(plan_store.journal(w, name)))
    if st["plan"] is None:
        return None
    state = "stopped" if st["state"] == "asking" and not running(w, name) else st["state"]
    return {"name": name, "goal": st["goal"], "state": state, "round_n": len(st["rounds"]),
            "rounds_max": st["rounds_max"], "depth": st["depth"], "updated": st["updated"]}
