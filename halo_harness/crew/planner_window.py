"""halo_harness.crew.planner_window -- a local planner model is asked as his own session asks it (Halo 3.6.0.28 P1).

    facts(model, state_dir, cwd) -> None (not a local Ollama model) | {host, loaded, window, room, cold_s, others,
                                    line, error}
    tokens(text)                    rounds_fit(facts, base_text) -> n        fits(facts, text) -> bool

THE RULE IS THE SESSION'S, NOT A COPY OF ITS NUMBERS: every planner call is a main call of a session of more turns
(crew/builder._call `as_session`: `session.many_turns`, agent/loop.call_small_model `main`), the rule 3.6.0.27 gave a
hand-out's worker (headless.run_print_mode, guest/hand_out.py): the model loaded at a window that holds the call, that
window; not loaded, the window a Halo session asks first (one load serves both). The window `facts` names is the one
that rule gives the first call: the body of that call is BUILT (the same bare session, the same request, nothing
sent) and its `num_ctx` read. What the head says of the server comes from ONE read of its loaded list
(guest/hand_out.loaded_on). The plan's record is kept inside that window: `rounds_fit` says before the first call how
many rounds it holds, and a record that no longer fits is never sent (crew/planner_job.py).
"""

from __future__ import annotations

import math
import time

from halo_harness.crew import planner_words as W

PER_ROUND_CHARS = 5000  # what one round adds to the record: its questions and options, the answers, the plan's change
MARGIN = 1.15  # the estimate's margin (the window rule's own RATIO_DEADBAND)
KEEP_S = 15.0  # the head's facts are read again after this long (the page reads the head often)
_SEEN: dict = {}


def tokens(text: str) -> int:
    return int(math.ceil(len(str(text or "")) / 3.5))  # Halo's raw estimate (agent/ollama_window_truth: chars / 3.5)


def _built_window(model: str, state_dir, system: str, user: str, max_tokens: int, cwd=None):
    """(num_ctx, num_predict) of the planner's first call as builder._call would send it (its session built in
    Studio's folder, as planner_job builds it); nothing is sent."""
    from pathlib import Path
    from halo_harness import headless
    from halo_harness.crew import store
    build = headless.build_session(cwd=Path(cwd or store.state_dir_of(state_dir)), model_ref_raw=model, bare=True,
                                   print_mode=True, max_turns=1)
    s = build.session
    s.many_turns = True
    ref = build.model_ref
    body = s._build_ollama_body_for_ref(  # noqa: SLF001 -- call_small_model's own body, for its main ref
        ref=ref, route=s.route, profile=s.provider_profile, system_text=system,
        messages=[{"role": "user", "content": [{"type": "text", "text": user}]}], tools=[], tool_choice=None,
        effort=s.effort, requested_max_tokens=max_tokens, auto_calibrate=False,
        effort_explicit=s.effort_source in ("flag", "session"))
    opts = body.get("options") or {}
    return opts.get("num_ctx"), opts.get("num_predict")


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None


def facts(model: str, state_dir, cwd, *, system: str = "", user: str = "", max_tokens: int = 3000,
          fresh: bool = False):
    from halo_harness.crew.planner_cap import is_local
    if not model or not is_local(model) or not model.startswith(("ol:", "ollama:")):
        return None
    key = (model, str(state_dir), str(cwd))
    got = _SEEN.get(key)
    if got and not fresh and time.monotonic() - got[0] < KEEP_S:
        return got[1]
    from halo_harness.guest.hand_out import _host, _routes, env_of, loaded_on
    from halo_harness.model import parse_model_ref
    from halo_harness.providers.ollama import ollama_names_match
    out = {"host": "", "loaded": "not known", "window": None, "room": None, "cold_s": None, "others": [], "error": ""}
    try:
        ref = parse_model_ref(model, _routes(state_dir))
        host = _host(ref, env_of(cwd))
        out["host"] = getattr(host, "name", "") or ""
        listed = loaded_on(host)  # ONE read of the server's loaded list
        if listed is not None:
            this = next((e for e in listed if ollama_names_match(e["model"], ref.model)), None)
            out["others"] = [e for e in listed if e is not this]
            out["loaded"] = "this" if this else ("other" if listed else "none")
            out["loaded_window"] = _int((this or {}).get("window"))
        from halo_harness.providers.measured import measured_for
        cold = ((measured_for(host, ref.model, state_dir=state_dir) or {}).get("load_s") or {}).get("value")
        out["cold_s"] = float(cold) if isinstance(cold, (int, float)) and not isinstance(cold, bool) else None
        out["window"], out["room"] = (_int(v) for v in _built_window(model, state_dir, system, user, max_tokens, cwd))
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:120]}"
    _SEEN[key] = (time.monotonic(), out)
    return out


def line(f: dict, model: str) -> str:
    name = model.split(":", 1)[1].rsplit("@", 1)[0] if ":" in model else model
    host, window = f.get("host") or "its host", f.get("window")
    if not window:
        return W.NO_WINDOW.format(model=name, host=host)
    if f["loaded"] == "this":
        return W.LOADED_THIS.format(model=name, host=host, loaded=f.get("loaded_window") or window, window=window)
    if f["loaded"] == "not known":
        return W.PS_UNKNOWN.format(model=name, host=host, window=window)
    cold = W.COLD.format(s=f["cold_s"]) if f.get("cold_s") else ""
    text = W.NOT_LOADED.format(model=name, host=host, window=window, cold=cold)
    others = f.get("others") or []
    if others:
        names = [e["model"] + (f" (at {e['window']:,})" if isinstance(e.get("window"), int) else "") for e in others]
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        p = W.plural(len(names))
        text += " " + W.OTHER_LOADED.format(others=joined, are=p["are"], host=host, model=name,
                                            them="it" if len(names) == 1 else "them",
                                            one="it" if len(names) == 1 else "one of them")
    return text


def rounds_fit(f: dict, base_text: str) -> int:
    """How many rounds of this plan the window holds: its first record (`base_text`: the system text and the first
    round's record) and each round's answers on top, up to the plan's last write, the reply's room kept, the
    estimate's margin on top. 0: not even the first round."""
    window, room = f.get("window"), f.get("room") or 0
    if not window:
        return 0
    free = window - room - int(math.ceil(tokens(base_text) * MARGIN))
    return max(1, free // int(math.ceil(tokens("x" * PER_ROUND_CHARS) * MARGIN))) if free >= 0 else 0


def fits(f: dict, text: str) -> bool:
    window, room = f.get("window"), f.get("room") or 0
    return bool(window) and int(math.ceil(tokens(text) * MARGIN)) + room <= window
