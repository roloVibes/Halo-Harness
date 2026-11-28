"""scripts/realcheck/steps_plan.py -- the step `plan` (3.6.0.28 P1, Plan a project; ruling 12). No browser: a real
`halo studio` in a scratch home, the planner's model picked with `halo config set`, the stand-in provider answering
the planner's calls (fakes.py RC-PLAN, tests/helpers/planner_fake.reply), Studio called over HTTP the way its page
calls it (studio/launch.api_call: the token and the owner proof of the private studio.json).

  (1) a start: the first round is on the page (3 questions), plan.yaml, plan.md and .halo/plans/.gitignore are in the
      trusted project, the talk is not
  (2) an answer whose call the provider holds (RC-PLANHOLD), and Studio killed hard in that call: nothing it started
      is left running 5 s later
  (3) Studio started again: the same plan at the same question (round 1, his answers kept, the line INTERRUPTED),
      the plan's files there, no `.tmp` under the plans or the talk, the killed call counted once (no charge left
      pending), and Ask again brings round 2
Everything it starts ends in its own finally, by pid.
"""
from __future__ import annotations

import json
import time

from realcheck import screen
from realcheck.core import Fail, excerpt, wait_address, wait_until
from realcheck.steps_a import _no_leftovers

MODEL = "or:realcheck/plan"
GOAL = "RC-PLAN a price list for a small shop"


def _api(h, method: str, path: str, body=None):
    from halo_harness.studio.launch import api_call
    got = api_call(h.state, method, path, body, timeout=15.0)
    return got if got is not None else (0, {})


def _trust(h) -> None:
    from halo_harness.config.paths import normalize_cwd
    path = h.state / "trust.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({normalize_cwd(h.proj): True, normalize_cwd(h.proj.resolve()): True}), encoding="utf-8")


def _studio(ctx, h):
    t = ctx.terminal(h, "studio")
    url, at, meanwhile = wait_address(ctx, h, t, 60)
    if not url:
        screen.quit_with_ctrl_c(t)
        t.cleanup()
        raise Fail(f"`halo studio` printed no address in {at:.0f} s: " + excerpt(t.plain(), 200), {"while_waiting": meanwhile})
    return t


def _settled(h, name: str, seconds: float = 60.0) -> dict:
    got = wait_until(lambda: (lambda r: r[1] if r[0] == 200 and r[1].get("state") != "asking" else None)(
        _api(h, "GET", f"planner/plan/{name}")), seconds, 0.2)
    return got or {}


def _tmps(h) -> list:
    roots = [h.proj / ".halo" / "plans", h.state / "crew" / ".planner"]
    return [str(p.name) for r in roots if r.exists() for p in r.rglob("*.tmp")]


def plan(ctx):
    h = ctx.home("plan")
    _trust(h)
    ran = ctx.run(h, "config", "set", "studio.planner.model", MODEL, timeout=60)
    if ran.code != 0:
        raise Fail("`halo config set studio.planner.model` failed: " + excerpt(ran.out + ran.err, 200))
    ev: dict = {}
    bad: list = []
    t = t2 = None
    provider = ctx.provider
    try:
        t = _studio(ctx, h)
        status, v = _api(h, "POST", "planner/start", {"goal": GOAL, "depth": "standard"})
        if status != 200:
            raise Fail(f"(1) POST planner/start answered {status}: {str(v)[:200]}", ev)
        name = v["name"]
        v = _settled(h, name)
        qs = (v.get("round") or {}).get("questions") or []
        folder = h.proj / ".halo" / "plans"
        ev.update(name=name, first_state=v.get("state"), questions=len(qs))
        if v.get("state") != "answering" or len(qs) != 3:
            bad.append(f"(1) the first round is not on the page: {v.get('state')} {v.get('line')!r}, {len(qs)} questions")
        if not ((folder / name / "plan.yaml").is_file() and (folder / name / "plan.md").is_file()
                and (folder / ".gitignore").is_file()):
            bad.append("(1) plan.yaml, plan.md or .halo/plans/.gitignore is missing in the project")
        if list(h.proj.rglob("*.jsonl")):
            bad.append("(1) the talk's record is in the project")
        answers = [{"id": qs[0]["id"], "words": "RC-PLANHOLD only the staff"}] + [{"id": q["id"], "pick": 0} for q in qs[1:]]
        provider.rearm()
        status, _v = _api(h, "POST", f"planner/plan/{name}/answer", {"round": 1, "answers": answers})
        held = wait_until(lambda: "RC-PLANHOLD" in provider.hung, 30, 0.1)
        ev["held"] = bool(held)
        if status != 200 or not held:
            raise Fail(f"(2) the answer's call did not reach the provider ({status})", ev)
        t.hard_kill()
        left = ctx.left_after(h, 5.0)
        if left:
            bad.append("(2) Studio killed in a call left running: " + "; ".join(p.short(90) for p in left[:3]))
            ctx.end_leftovers(h)
        t.cleanup()
        t = None
        provider.release()
        t2 = _studio(ctx, h)
        status, v = _api(h, "GET", f"planner/plan/{name}")
        rnd = v.get("round") or {}
        ev.update(after_state=v.get("state"), after_line=v.get("line"), after_round=rnd.get("n"))
        from halo_harness.crew import planner_words as W
        if status != 200 or v.get("state") != "stopped" or v.get("line") != W.INTERRUPTED or rnd.get("n") != 1 \
                or (rnd.get("given") or {}).get(qs[0]["id"]) != {"words": "RC-PLANHOLD only the staff"}:
            bad.append(f"(3) started again, not the same question: {status} {v.get('state')} {v.get('line')!r} "
                       f"round {rnd.get('n')} given {rnd.get('given')}")
        if not (folder / name / "plan.yaml").is_file():
            bad.append("(3) plan.yaml is gone after the kill")
        if _tmps(h):
            bad.append(f"(3) a .tmp is left: {_tmps(h)}")
        spend = json.loads((h.state / "crew" / ".planner").glob(f"*/{name}.spend.json").__next__().read_text(encoding="utf-8"))
        ev["spend"] = spend
        if spend.get("pending") or spend.get("calls") != 2:
            bad.append(f"(3) the killed call is not counted once: {spend}")
        status, _v = _api(h, "POST", f"planner/plan/{name}/again", {})
        v = _settled(h, name)
        ev["again"] = (v.get("state"), v.get("round_n"))
        if v.get("state") != "answering" or v.get("round_n") != 2:
            bad.append(f"(3) Ask again did not bring round 2: {v.get('state')} {v.get('line')!r}")
    finally:
        provider.release()
        for term in (t, t2):
            if term is not None:
                screen.quit_with_ctrl_c(term)
                term.cleanup()
        try:
            _no_leftovers(ctx, h, "Studio")
        except Fail as e:
            bad.append("left running: " + e.detail)
        ctx.end_leftovers(h)
    if bad:
        raise Fail("; ".join(bad[:6]), ev)
    return (f"a start and one round, Studio killed in the call, started again at the same question; the files there, "
            f"the call counted once, nothing left, no .tmp; Ask again brought round 2"), ev
