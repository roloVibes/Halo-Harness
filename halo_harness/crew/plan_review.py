"""halo_harness.crew.plan_review -- two readers review a finished plan before it reads "ready" (Halo 3.6.0.30 P3).

    ARCHITECT, CRITIC, record(st)   what the readers are sent (crew/plan_review_text.py)
    read(text, by)                  one reader's reply, read and mended as a round's is (crew/planner_reply.read)
    merge(st, parts)                the two replies as ONE short list: at most eight, a point both raised once, ids o<n>
    turn(job, st, w, name, ...)     the review's two calls, one after the other, on the plan's own model: the record's
                                    next line (`review` or `stopped`), or None when the plan's turn is no longer this one
    step(st, e, keep)               crew/planner.replay's reading of the lines `reviewing`, `review` and `ruling`
    refusal(st) / costs(...)        why a review cannot start now (one line each)    part(st) -> VIEW's `review`

A review is a turn of the plan's engine (crew/planner_job.py): the press writes `reviewing` (state `asking`, Stop, Ask
again after a stop), and the line `review` makes the plan `done` again. Each reader is ONE call through the planner's
call path, charged before and settled after against the plan's own cap, its record never sent cut; neither reader's
request holds the other's reply. A ruling (accept: the objection's change through plan_doc.apply; reject: nothing) is a
line `ruling`. Ready = at least one review, no objection waiting, and no section missing; its line says "the plan lacks
nothing" only while no question is open, else it names the open questions (3.6.0.33 O5).
"""

from __future__ import annotations

from typing import Optional

from halo_harness.crew import plan_doc, planner, planner_cap, planner_reply, planner_window
from halo_harness.crew import planner_words as W
from halo_harness.crew.plan_review_text import (ARCHITECT, CRITIC, MAX_EACH, MAX_REVIEWS, READERS, _all, _n,  # noqa: F401
                                                record, waiting)

MAX_LIST = 8
# never his goal or for whom: his words stand (a reader doubts them through "open" or "risks", as its system text says)
CHANGE_KEYS = ("principles", "in_scope", "out_of_scope", "tasks", "risks", "open", "done_when", "drop")

def _words(v, most: int) -> str:
    s = " ".join(str(v).split())[:most] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
    return "" if plan_doc.is_template(s) else s  # the system text's own template echoed back is no content


def read(text, by: str) -> "tuple[object, list, str, int]":
    """(objections | None, notes, why, left out): each {by, about, problem, say, change}; one with no problem, no
    words for its change or no change is left out (and counted); at most five."""
    obj, notes, why = planner_reply.read(text)
    if obj is None:
        return None, notes, why, 0
    raw = obj.get("objections")
    if not isinstance(raw, list):
        return None, notes, W.WHY_NO_OBJECTIONS, 0
    out, empty = [], 0
    for o in raw:
        o = o if isinstance(o, dict) else {}
        change = o.get("change") if isinstance(o.get("change"), dict) else None
        got = {"by": by, "about": _words(o.get("about"), 160), "problem": _words(o.get("problem"), 500),
               "say": _words(o.get("say"), 400), "change": {k: change[k] for k in CHANGE_KEYS if k in (change or {})}}
        if not got["problem"] or not got["say"] or not got["change"]:
            empty += 1
            continue
        out.append(got)
    if len(out) > MAX_EACH:
        notes = notes + [W.NOTE_READER_MORE.format(by=by)]
    return out[:MAX_EACH], notes, "", empty


def _keys(o: dict) -> set:
    return {planner_reply.key(o["problem"]), planner_reply.key(o["say"])} - {""}


def merge(st: dict, parts: list, keep=(), empty: int = 0) -> "tuple[list, list]":
    """ONE list from the readers' parts (the architect's first): a change that changes nothing in the plan (a
    placeholder, the template echoed, what is there already) and one he rejected before are left out; a point both
    raised is listed once, as both's; at most eight; ids go on from the plan's last (never reused). `empty`: those
    the readers' replies held with no problem or no change (crew/plan_review.read), counted in the same note."""
    plan, old = st["plan"], _all(st)
    gone = set().union(*[_keys(o) for o in old if o["ruled"] == "rejected"]) if old else set()
    out, again, same = [], 0, 0
    for o in [x for part in parts for x in part]:
        ks = _keys(o)
        if plan_doc.apply(plan, o["change"], keep=keep) == plan:
            empty += 1
        elif ks & gone:
            again += 1
        else:
            hit = next((x for x in out if _keys(x) & ks), None)
            if hit is None:
                out.append(dict(o))
            elif hit["by"] != o["by"] and hit["by"] != "both":
                hit["by"], same = "both", same + 1
    notes = [line.format(n=k, **W.plural(k)) for line, k in ((W.NOTE_OBJ_EMPTY, empty), (W.NOTE_OBJ_REJECTED, again),
                                                              (W.NOTE_OBJ_SAME, same)) if k]
    if len(out) > MAX_LIST:
        notes.append(W.NOTE_OBJ_MORE)
    first = 1 + len(old)
    return [{"id": f"o{first + i}", **o} for i, o in enumerate(out[:MAX_LIST])], notes


def entry(st: dict, got: dict, keep=()) -> dict:
    """The record's next line from the readers' answers ({by: reply | {"error"}}): `review`, or `stopped` when neither
    could be read (the plan as it was)."""
    parts, notes, whys, empty = [], [], [], 0
    for by, _system in READERS:
        r = got.get(by) or {"error": "no call"}
        obs, more, why, left = (None, [], r["error"], 0) if "error" in r else read(r.get("text"), by)
        if obs is None:
            notes.append((W.NOTE_READER_FAILED.format(by=by, error=why) if "error" in r else
                          W.NOTE_READER_LEFT.format(by=by, why=why)))
            whys.append(why)
        parts.append(obs or [])
        notes, empty = notes + more, empty + left
    if len(whys) == len(READERS):
        return {"e": "stopped", "why": "refused", "line": W.REVIEW_REFUSED.format(why=whys[0])}
    objections, merged = merge(st, parts, keep, empty)
    k, n = len(objections), _n(st)
    notes = list(dict.fromkeys(notes)) + merged
    line = W.REVIEW_BACK.format(n=n, k=k, **W.plural(k)) if k else W.REVIEW_EMPTY.format(n=n)
    return {"e": "review", "n": n, "objections": objections, "notes": notes, "line": line}


def estimate(st: dict, model: str) -> dict:
    """The review's two calls, by the head's own estimate: {usd, words, each: [usd, usd]}."""
    user, ests = record(st), []
    for _by, system in READERS:
        ests.append(planner_cap.estimate(model, planner_window.tokens(system + user)))
    usd = sum(e["usd"] for e in ests)
    words = W.FREE if planner_cap.is_local(model) else W.UNKNOWN if not all(e["known"] for e in ests) else \
        W.ABOUT.format(usd=usd)
    return {"usd": usd, "words": words, "each": [e["usd"] for e in ests]}


def refusal(st: dict) -> str:
    if st["state"] != "done":  # a review of his that stopped is no unfinished plan: it says its own way on
        held = st["state"] == "stopped" and (st.get("turn") or {}).get("kind") == "review"
        return W.REVIEW_HELD if held else W.REVIEW_NOT_DONE.format(state=st["state"])
    k = waiting(st)
    if k:
        return W.REVIEW_WAITING.format(n=k, **W.plural(k))
    if len(st.get("reviews") or []) >= MAX_REVIEWS:
        return W.REVIEW_MAX
    if not (st["plan"] or {}).get("tasks"):
        return W.REVIEW_NO_TASK
    return ""


def _window_line(model: str, system: str, user: str, state_dir, cwd) -> str:
    f = planner_window.facts(model, state_dir, cwd, system=system, user=user, max_tokens=planner.MAX_TOKENS)
    if f is not None and not planner_window.fits(f, system + user):  # never a cut record: nothing is sent
        return W.REVIEW_TOO_BIG.format(window=f.get("window") or 0)
    return ""


def costs(st: dict, model: str, spend, state_dir, cwd) -> "tuple[int, str]":
    """Before the press is written: (429, the cap's line) when the two calls would pass the plan's cap, (422, the
    window's line) when the record does not fit a local model's window; else (0, '')."""
    est = estimate(st, model)
    now, cap = planner_cap.spent(spend), planner_cap.cap_usd()
    if est["usd"] > 0 and now + est["usd"] > cap + 1e-9:
        return 429, W.REVIEW_CAP.format(est=est["usd"], cap=cap, spent=now)
    user = record(st)
    for _by, system in READERS:
        line = _window_line(model, system, user, state_dir, cwd)
        if line:
            return 422, line
    return 0, ""


def turn(job, st: dict, w: dict, name: str, cwd, state_dir, keep=()) -> Optional[dict]:
    """The two calls, one after the other; a Stop or Studio's end between them sends nothing more; the cap or the
    window at the second call keeps the first reader's part (it was paid for) and notes the second's."""
    from halo_harness.crew import planner_job
    model, user, spend, got = st["model"], record(st), planner_cap.path_of(w, name), {}
    for by, system in READERS:
        if job.stop.is_set():
            break
        line = _window_line(model, system, user, state_dir, cwd)
        est = planner_cap.estimate(model, planner_window.tokens(system + user))["usd"]
        why, line = ("window", line) if line else ("cap", planner_cap.cap_line(spend, est))
        if line and not got:  # nothing paid for yet: the turn stops with that one line
            return {"e": "stopped", "why": why, "line": line}
        if line:  # a reader answered, paid for: its part is kept, this one's is a note (crew/plan_review.entry)
            got[by] = {"error": W.WHY_WINDOW if why == "window" else W.WHY_CAP}
            continue
        got[by] =planner_job._call(job, model, user, spend, est, state_dir, cwd, system=system)  # noqa: SLF001
        if not planner_job._owns(job):  # noqa: SLF001
            return None
    if job.stop.is_set():
        return {"e": "stopped", "why": job.why, "line": W.REVIEW_CLOSED if job.why == "closed" else W.STOPPED}
    return entry(st, got, keep)


def step(st: dict, e: dict, keep=()) -> None:
    kind = e.get("e")
    if kind == "reviewing":
        n = int(e.get("n") or 1)
        st.update(state="asking", turn={"kind": "review", "n": n}, line=W.REVIEWING.format(n=n), notes=[])
    elif kind == "review":
        obs = [{**o, "ruled": ""} for o in e.get("objections") or [] if isinstance(o, dict) and o.get("id")]
        st["reviews"].append({"n": e.get("n"), "objections": obs})
        st.update(state="done", turn=None, line=e.get("line") or "", notes=list(e.get("notes") or []))
    elif kind == "ruling":
        o = next((x for x in _all(st) if x["id"] == e.get("id") and not x["ruled"]), None)
        if o is not None:
            o["ruled"] = "accepted" if e.get("accept") is True else "rejected"
            st["line"] = (W.RULED_ACCEPTED if o["ruled"] == "accepted" else W.RULED_REJECTED).format(id=o["id"])
            if o["ruled"] == "accepted":
                st["plan"] = plan_doc.apply(st["plan"], o.get("change"), keep=keep)


def rule(st: dict, body: dict) -> "tuple[object, str]":
    oid, accept = body.get("id"), body.get("accept")
    if not isinstance(oid, str) or not isinstance(accept, bool):
        return None, W.E_RULE
    if st["state"] != "done" or not any(o["id"] == oid and not o["ruled"] for o in _all(st)):
        return None, W.E_NOT_WAITING.format(id=oid)
    return {"e": "ruling", "id": oid, "accept": accept}, ""


def part(st: dict) -> dict:
    obs, lacks, n = _all(st), (st["plan"] or {}).get("problems") or [], len(st.get("reviews") or [])
    k, t = waiting(st), st.get("turn") or {}
    running = st["state"] != "done" and t.get("kind") == "review"  # a review he pressed, running or stopped: not back
    ready = n >= 1 and not k and not lacks and not running
    what = ([W.OPEN_REVIEW_TURN.format(n=t.get("n") or n + 1)] if running else [W.OPEN_NO_REVIEW] if not n else []) + (
        [W.OPEN_TO_RULE.format(n=k, **W.plural(k))] if k else []) + (
        [W.OPEN_LACKS.format(n=len(lacks), first=lacks[0], **W.plural(len(lacks)))] if lacks else [])
    model = st.get("model") or ""
    asks = [str(q) for q in (st["plan"] or {}).get("open") or []]  # O5: the questions still open, named on the ready line
    ok = W.READY_OPEN.format(n=len(asks), qs="; ".join(asks), **W.plural(len(asks))) if asks else W.READY
    from halo_harness.crew import plan_effects
    keep = planner._unanswered(st)  # noqa: SLF001
    return {"n": n, "max": MAX_REVIEWS, "objections": [
        # `does`: what Accept would change NOW, in Halo's words from the change itself (the card's other words are the reader's)
        {**{x: o[x] for x in ("id", "by", "about", "problem", "say", "ruled")},
         "does": [] if o["ruled"] else plan_effects.effects(st["plan"], o.get("change"), keep)} for o in obs],
            "waiting": k, "ready": ready, "line": ok if ready else W.NOT_READY.format(what="; ".join(what)),
            "cost_words": estimate(st, model)["words"] if model else "", "can": not refusal(st) and bool(model)}
