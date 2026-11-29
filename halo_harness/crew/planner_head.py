"""halo_harness.crew.planner_head -- the facts said before any call of the planner (Halo 3.6.0.28 P1).

    head(w, cwd, state_dir, depth=, st=None) -> HEAD (docs: briefs' contract, section 3)

The model (picked; none: one line and nothing else of money), what this plan has cost, the next call's rough cost
("free (local)", "about $X", "unknown": never $0), the plan's cap, the depth and its rounds, where the files go (and
why nothing is written into the home folder or an untrusted one), that the talk stays in Halo's home, that the
planner has not read the project; for a local model what its server has loaded now (crew/planner_window) and how
many rounds its window holds.
"""

from __future__ import annotations

from halo_harness.crew import planner, planner_cap, planner_window
from halo_harness.crew import planner_words as W
from halo_harness.crew.plan_store import gitignore_due, shown_path

TYPICAL_GOAL = 400  # the characters a new plan's goal is reckoned at, for the first call's estimate


def _first_record(goal: str, depth: str, rounds_max: int) -> str:
    st = planner.replay([{"e": "start", "name": "plan", "goal": goal, "depth": depth, "rounds_max": rounds_max}])
    return planner.SYSTEM + planner.record(st)


def _where_lines(w: dict, name: str) -> list:
    folder = shown_path(w, name or "<name>")
    if w["why"] == "project":  # the git line says what is true: the .gitignore is there, or this start writes it
        kept = (w["plans"] / ".gitignore").exists() or gitignore_due(w)
        return [{"key": "where", "text": W.WHERE_PROJECT.format(dir=folder)},
                {"key": "git", "text": W.GIT.format(gitignore=".halo/plans/.gitignore") if kept else W.GIT_SEEN}]
    text = W.WHERE_HOME if w["why"] == "home" else W.WHERE_UNTRUSTED
    return [{"key": "where", "text": text.format(dir=folder.rstrip("/"))}]


def head(w: dict, cwd, state_dir, *, depth: str = "standard", st=None) -> dict:
    name = (st or {}).get("name") or ""
    model = (st or {}).get("model") or planner_cap.model()
    depth = (st or {}).get("depth") or depth
    full = planner.rounds_of(depth)
    rounds_max = int((st or {}).get("rounds_max") or full)
    where = {"in_project": w["in_project"], "why": w["why"], "plan_dir": shown_path(w, name or "<name>")}
    tail = [{"key": "talk", "text": W.TALK}, {"key": "read", "text": W.NOT_READ}]
    out = {"model": model, "picked": bool(model), "local": False, "spent_usd": 0.0, "spent_words": W.NOTHING_YET,
           "next_words": "", "cap_usd": planner_cap.cap_usd(), "at_cap": False, "depth": depth,
           "rounds_max": rounds_max, "where": where, "window": None, "lines": []}
    if not model:
        out["lines"] = [{"key": "model", "text": W.MODEL_NONE}] + _where_lines(w, name) + tail
        return out
    local = planner_cap.is_local(model)
    text = planner.SYSTEM + planner.record(st) if st else _first_record("x" * TYPICAL_GOAL, depth, rounds_max)
    spend = planner_cap.path_of(w, name) if name else None
    if spend is not None:
        out["spent_usd"] = planner_cap.spent(spend)
        out["spent_words"] = planner_cap.spent_words(spend, local)
    elif local:
        out["spent_words"] = W.FREE
    est = planner_cap.estimate(model, planner_window.tokens(text))
    finishing = ((st or {}).get("turn") or {}).get("kind") == "finish" or bool(  # the depth's last round waits: Send and
        st and st.get("state") == "answering" and st["rounds"] and st["rounds"][-1]["n"] >= rounds_max)  # Enough write it
    # a finished plan (done, or a review of it: 3.6.0.30 P3, whose row says its own cost): no next call is named here
    over = (st or {}).get("state") == "done" or ((st or {}).get("plan") or {}).get("state") == "finished"
    out.update(local=local, next_words="" if over else est["words"], at_cap=out["spent_usd"] >= out["cap_usd"] > 0)
    lines = [{"key": "model", "text": (W.MODEL_LOCAL if local else W.MODEL).format(model=model)},
             {"key": "spent", "text": W.SPENT.format(spent=out["spent_words"])},
             *([] if over else [{"key": "next", "text": (W.NEXT_FINISH if finishing else W.NEXT_ROUND).format(cost=est["words"])}]),
             {"key": "cap", "text": W.CAP.format(cap=out["cap_usd"])},
             {"key": "depth", "text": W.DEPTH.format(words=W.DEPTH_WORDS[depth].split(": ", 1)[0], n=rounds_max,
                                                     **W.plural(rounds_max))}]
    lines += _where_lines(w, name) + tail
    f = planner_window.facts(model, state_dir, cwd, system=planner.SYSTEM, user=text[len(planner.SYSTEM):],
                             max_tokens=planner.MAX_TOKENS)
    if f is not None:
        fit = planner_window.rounds_fit(f, _first_record("x" * TYPICAL_GOAL, depth, full) if not st else
                                        _first_record(st["goal"], depth, full))
        out["window"] = {"host": f.get("host"), "loaded": f.get("loaded"), "window": f.get("window"),
                         "rounds_fit": fit, "cold_s": f.get("cold_s")}
        lines.append({"key": "window", "text": planner_window.line(f, model)})
        if f.get("window") and fit < 1:
            lines.append({"key": "fit", "text": W.FITS_NONE.format(window=f["window"])})
        elif f.get("window") and fit < full:
            lines.append({"key": "fit", "text": W.FITS_FEWER.format(window=f["window"], n=fit, **W.plural(fit))})
    out["lines"] = lines
    return out
