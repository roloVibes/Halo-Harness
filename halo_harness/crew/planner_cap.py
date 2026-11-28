"""halo_harness.crew.planner_cap -- the planner's model and what ONE plan may spend (Halo 3.6.0.28 P1).

    studio.planner.model    the planner's model, picked in Studio (the shared picker); NO default: unset, nothing is called
    studio.planner.cap_usd  what one plan may spend, in dollars (default 1.00)

Each plan has its own record, <talk folder>/<name>.spend.json -- {settled, pending: {call: {usd, pid, boot}}, unknown,
calls} -- changed only under a file lock (filelock.file_lock: two Studios on one home lose no charge). A call is
CHARGED its estimate before it is sent (pending: it counts against the cap at once) and SETTLED after with what it cost
(crew/builder_cap.cost_of: the catalog price, 0 for a local model, else $3 / $15 per million tokens). A call whose
Studio was killed in flight stays pending; the next read by another Studio, once that Studio's process is gone,
settles it at its estimate: counted once. The builder's day cap (crew/builder_cap.py) is a different record and is
not touched.
"""

from __future__ import annotations

import json
import os
import secrets

from halo_harness.crew import planner_words as W

MODEL_KEY, CAP_KEY = "studio.planner.model", "studio.planner.cap_usd"
DEFAULT_CAP = 1.0
OUT_EST = 1500  # the tokens a round's reply is estimated at (3 to 5 questions with options, and a plan change)
BOOT = secrets.token_hex(8)  # this process: a pending charge of another one whose process is gone is settled once


def _get(key: str, default=None):
    try:
        from halo_harness.theme import get_config_value
        return get_config_value(key, default)
    except Exception:
        return default


def model() -> str:
    got = _get(MODEL_KEY, "")
    return got.strip() if isinstance(got, str) else ""


def cap_usd() -> float:
    v = _get(CAP_KEY, DEFAULT_CAP)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else DEFAULT_CAP


def is_local(ref: str) -> bool:
    """A model on his own machine: free, and no cap stops it. An `ol:` ref on a host entry that carries a key is an
    account somewhere (Ollama Cloud), not his machine (model.is_own_local_ref): it is priced as a model Halo knows no
    price for, and its calls count."""
    try:
        from halo_harness.checks.run import is_local as local
        if not local(ref):
            return False
        if str(ref).startswith("ol:"):
            from halo_harness.model import is_own_local_ref, parse_model_ref
            return bool(is_own_local_ref(parse_model_ref(ref, {})))
        return True
    except Exception:
        return False


def prices(ref: str):
    """($ per million in, out) from the catalog, or None when it has no price."""
    try:
        from halo_harness.providers.model_enumeration import price_of, rows_by_ref
        row = rows_by_ref().get(ref)
        pin, pout = price_of(row, "price_in_per_m"), price_of(row, "price_out_per_m")
    except Exception:
        return None
    return None if pin is None or pout is None else (float(pin), float(pout))


def estimate(ref: str, tokens_in: int, tokens_out: int = OUT_EST) -> dict:
    """{usd: what the call is charged before it runs, words, known}: a local model is free; no catalog price is
    "unknown" (never $0) and is charged at the builder's $3 / $15 per million so the cap still holds."""
    if is_local(ref):
        return {"usd": 0.0, "words": W.FREE, "known": True}
    got = prices(ref)
    if got is None:
        from halo_harness.crew.builder_cap import PRICE_IN, PRICE_OUT
        return {"usd": (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1e6, "words": W.UNKNOWN, "known": False}
    usd = (tokens_in * got[0] + tokens_out * got[1]) / 1e6
    return {"usd": usd, "words": W.ABOUT.format(usd=usd), "known": True}


def path_of(w: dict, name: str):
    return w["talk"] / f"{name}.spend.json"


def _read(path) -> dict:
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rec = {}
    rec = rec if isinstance(rec, dict) else {}
    pend = rec.get("pending") if isinstance(rec.get("pending"), dict) else {}
    return {"settled": float(rec.get("settled") or 0.0), "pending": pend, "unknown": bool(rec.get("unknown")),
            "calls": int(rec.get("calls") or 0)}


def _gone(p: dict) -> bool:
    if p.get("boot") == BOOT:
        return False
    try:
        from halo_harness.bg_run import pid_alive
        return not pid_alive(int(p.get("pid") or 0))
    except Exception:
        return False


def _change(path, fn) -> dict:
    from halo_harness.crew import store
    from halo_harness.crew.plan_store import lock_of
    from halo_harness.filelock import file_lock
    with lock_of(path), file_lock(path):
        rec = _read(path)
        for cid in [c for c, p in rec["pending"].items() if isinstance(p, dict) and _gone(p)]:
            rec["settled"] += float(rec["pending"].pop(cid).get("usd") or 0.0)  # killed in flight: its estimate, once
        fn(rec)
        rec["settled"] = round(rec["settled"], 6)
        store.write_text(path, json.dumps(rec, sort_keys=True))
    return rec


def spent(path) -> float:
    rec = _change(path, lambda r: None) if path.exists() else _read(path)
    return round(rec["settled"] + sum(float(p.get("usd") or 0.0) for p in rec["pending"].values() if isinstance(p, dict)), 6)


def unknown(path) -> bool:
    return _read(path)["unknown"]


def charge(path, usd: float) -> str:
    cid = "c" + secrets.token_hex(6)

    def add(rec):
        rec["pending"][cid] = {"usd": round(max(0.0, float(usd or 0.0)), 6), "pid": os.getpid(), "boot": BOOT}
        rec["calls"] += 1
    _change(path, add)
    return cid


def settle(path, cid: str, usd: float, price_unknown: bool = False) -> None:
    """The call's real cost replaces its charge (a call that never answered: pass 0)."""
    def done(rec):
        rec["pending"].pop(cid, None)
        rec["settled"] += max(0.0, float(usd or 0.0))
        rec["unknown"] = rec["unknown"] or bool(price_unknown)
    _change(path, done)


def spent_words(path, local: bool) -> str:
    usd = spent(path)
    if local and usd == 0:
        return W.FREE
    if not usd and not _read(path)["calls"]:
        return W.NOTHING_YET
    return (W.SPENT_UNKNOWN if unknown(path) else W.SPENT_USD).format(usd=usd)


def cap_line(path, est: float) -> str:
    """'' when the next call (charged `est`) fits the plan's cap; else the one line, and nothing is called."""
    cap, now = cap_usd(), spent(path)
    if now >= cap and now > 0:
        return W.CAP_REACHED.format(cap=cap, spent=now)
    if now + est > cap + 1e-9:
        return W.CAP_NEXT.format(est=est, cap=cap, spent=now)
    return ""
