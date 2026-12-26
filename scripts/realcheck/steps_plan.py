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
  (4) 3.6.0.29 P2: Enough finishes the plan; its setup (POST planner/plan/<name>/setup) calls no model
  (5) Apply through builder/apply writes the workflow; `halo workflows list` names it
  (6) a run of it (POST crew/run, Studio's child session, the fake provider) whose first request names the plan's
      plan.md ("Read the plan first: <its absolute path>"); 3.6.0.32 R: its steps' coder is sent the coder's own
      instructions (never the lineup's planner card), each step's Bash call (fakes.py SETUP_CMD) is refused, and the
      session's record says it ran to its end, its task met (self-reported), NOT a success (the refusals block); a
      second run with every asking agent ticked (POST crew/run allow_commands, the home's own mode) runs the command
      (its file is made) and is a success
  (7) Undo through builder/undo: the workflow's file is gone; nothing is left running once Studio ends
  (8) 3.6.0.30 P3: Review this plan (POST planner/plan/<name>/review): the stand-in sees two requests (the architect's
      and the critic's system text), neither holding the other's reply; one list of three
  (9) accept one, reject one (POST .../rule), the third accepted: the accepted change is in the plan and its plan.yaml,
      the rejected one changes nothing, the plan reads ready
  (10) a second review's call held, Studio killed hard in it: nothing left running; started again, the plan is
      stopped with Ask again (REVIEW_INTERRUPTED), the killed call counted once; Ask again ends the review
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
    t = t2 = t3 = None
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
        else:
            _setup_run(ctx, h, name, ev, bad)
            t2, t3 = None, _review_run(ctx, h, name, ev, bad, t2)
    finally:
        provider.release()
        for term in (t, t2, t3):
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
            f"the call counted once, nothing left, no .tmp; Ask again brought round 2; Enough finished it; its workflow "
            f"set up, applied, listed, run (its first request names plan.md), undone; reviewed by two readers (two "
            f"requests, neither holding the other's reply), one accepted, one rejected, ready; Studio killed in a review's "
            f"call came back stopped with Ask again, the call counted once"), ev


def _review_run(ctx, h, name: str, ev: dict, bad: list, term):
    """(8)-(10) 3.6.0.30 P3: a review (the stand-in sees two requests, neither holding the other's reply), accept one,
    reject one, the rest ruled, the plan reads ready; a second review's call held and Studio killed in it: started
    again, the plan is stopped with Ask again, the call counted once, nothing left running; Ask again ends it. Returns
    the Studio that runs at the end (the caller's finally ends it)."""
    from realcheck.fakes import _text
    from tests.helpers.planner_fake import ARCHITECT_SAYS
    provider = ctx.provider
    seen = len(provider.mock.requests)
    status, v = _api(h, "POST", f"planner/plan/{name}/review", {})
    v = _settled(h, name) if status == 200 else v
    said = [o[k] for o in ARCHITECT_SAYS for k in ("problem", "say")]
    users = [" ".join(_text(m.get("content")) for m in (r.get("body") or {}).get("messages") or [] if isinstance(m, dict))
             for r in provider.mock.requests[seen:] if r.get("method") == "POST"]
    # the readers' calls, by their system text (the workflow run of (6) may still be talking to the stand-in)
    reqs = users = [u for u in users if "You are the architect" in u or "You are the critic" in u]
    obs = (v.get("review") or {}).get("objections") or []
    ev["review"] = [status, v.get("state"), len(reqs), [(o.get("id"), o.get("by")) for o in obs]]
    if status != 200 or len(reqs) != 2 or any(x in u for x in said for u in users) or len(obs) != 3:
        bad.append(f"(8) the review is not two requests apart, or no list of three: {ev['review']}")
        return term
    yaml, after = h.proj / ".halo" / "plans" / name / "plan.yaml", []
    for o, accept in zip(obs, (True, False, True)):
        status, v = _api(h, "POST", f"planner/plan/{name}/rule", {"id": o["id"], "accept": accept})
        after.append((_api(h, "GET", f"planner/plan/{name}")[1].get("plan"), yaml.read_bytes() if yaml.is_file() else b""))
    titles = [t.get("title") for t in (after[0][0] or {}).get("tasks") or []]
    ev["accepted"] = titles
    if "Write down the feed's format" not in titles or b"Write down the feed's format" not in after[0][1] or after[1] != after[0]:
        bad.append(f"(9) Accept did not put its task in the plan and plan.yaml, or Reject changed the plan: {titles}")
        return term
    r = v.get("review") or {}
    ev["ruled"] = [o.get("ruled") for o in r.get("objections") or []] + [r.get("ready"), r.get("line")]
    if status != 200 or not r.get("ready") or [o.get("ruled") for o in r["objections"]] != ["accepted", "rejected", "accepted"]:
        bad.append(f"(9) accept one, reject one: the plan does not read ready: {ev['ruled']}")
        return term
    spend = next((h.state / "crew" / ".planner").glob(f"*/{name}.spend.json"))
    calls = json.loads(spend.read_text(encoding="utf-8")).get("calls")
    provider.rearm()
    status, _v = _api(h, "POST", f"planner/plan/{name}/review", {})
    held = wait_until(lambda: "RC-PLANHOLD" in provider.hung, 30, 0.1)
    if status != 200 or not held:
        bad.append(f"(10) the second review's call did not reach the provider ({status})")
        return term
    term.hard_kill()
    left = ctx.left_after(h, 5.0)
    if left:
        bad.append("(10) Studio killed in a review's call left running: " + "; ".join(p.short(90) for p in left[:3]))
        ctx.end_leftovers(h)
    term.cleanup()
    provider.release()
    t3 = _studio(ctx, h)
    status, v = _api(h, "GET", f"planner/plan/{name}")
    rec = json.loads(spend.read_text(encoding="utf-8"))
    from halo_harness.crew import planner_words as W
    ev["after_review_kill"] = [v.get("state"), v.get("line"), (v.get("turn") or {}).get("kind"), rec.get("calls"), rec.get("pending")]
    if v.get("state") != "stopped" or v.get("line") != W.REVIEW_INTERRUPTED or (v.get("turn") or {}).get("kind") != "review":
        bad.append(f"(10) started again, the review is not stopped with Ask again: {ev['after_review_kill']}")
    if rec.get("pending") or rec.get("calls") != calls + 1:
        bad.append(f"(10) the killed review call is not counted once: {calls} before, {rec}")
    status, _v = _api(h, "POST", f"planner/plan/{name}/again", {})
    v = _settled(h, name)
    ev["review_again"] = [status, v.get("state"), (v.get("review") or {}).get("n"), (v.get("review") or {}).get("ready")]
    if status != 200 or v.get("state") != "done" or (v.get("review") or {}).get("n") != 2:
        bad.append(f"(10) Ask again did not end the review: {ev['review_again']}")
    return t3


PLANNER_CARD = "You are the planner of Halo's auto lineup"  # the plain lineup's planner card (templates/crew/plain)


def _receipt(h, sid: str, seconds: float = 150.0) -> dict:
    """The workflow receipt row in session `sid`'s own record, once its run ended ({} when none came)."""
    def one():
        for p in (h.state / "sessions").rglob(f"{sid}.jsonl"):
            for ln in p.read_text("utf-8", "replace").splitlines():
                try:
                    row = json.loads(ln)
                except ValueError:
                    continue
                if row.get("type") == "receipt" and row.get("kind") == "workflow" and row.get("engine") == "steps":
                    return row
        return None
    return wait_until(one, seconds, 0.3) or {}


def _truth_runs(ctx, h, wf: str, name: str, first, sid: str, ev: dict, bad: list) -> None:
    """(6) 3.6.0.32 R rulings 1 to 4 and 6 to 9 on the fake: the agent the workflow names, the three things apart, the
    refused calls; then consent for every asking agent of the workflow, for one run."""
    from realcheck.fakes import _text
    system = " ".join(_text(m.get("content")) for m in (first.get("body") or {}).get("messages") or []
                      if isinstance(m, dict) and m.get("role") == "system") if first else ""
    from halo_harness.crew import store
    coder = str((store.load("agent", "coder", scope="starter") or {}).get("instructions") or "")[:60]
    ev["named"] = [PLANNER_CARD in system, bool(coder) and coder in system]
    if PLANNER_CARD in system or not coder or coder not in system:
        bad.append(f"(6) the step's coder was not sent as the coder (planner card {PLANNER_CARD in system}): {system[-200:]!r}")
    row = _receipt(h, sid)
    refused = row.get("refused") or []
    words = str(row.get("words") or "")
    # 3.6.0.44: the count of refused commands is on the STEP's own line of the receipt (the record keeps the receipt's
    # lines whole: `receipt`), no longer in the run's end words
    step_lines = [str(x) for x in row.get("receipt") or [] if "its check could not run" in str(x)]
    ev["truth"] = [row.get(k) for k in ("status", "outcome", "verification", "success", "consent")] + [
        len(refused), words, [x[-90:] for x in step_lines]]
    # 3.6.0.33: the fake coder says yes to its check with its only command refused and none run: its check could not
    # run, so the task is NOT KNOWN (before: `met, self-reported`), and the words say why. 3.6.0.44: the run's end
    # words are classes and carry no count (`verified: none (a check could not run)`: two runs that ended the same way
    # read the same); the step's own line still says how many commands were refused (`its check could not run: N
    # command(s) refused`)
    if (row.get("status"), row.get("outcome"), row.get("verification"), row.get("success"), row.get("consent")) != (
            "done", "not known", "none", False, []) or not refused or any(d.get("kind") != "blocking" for d in refused
                                                                         if d.get("tool") == "Bash") \
            or "(a check could not run)" not in words or "refused" in words or "failed" in words \
            or not any("refused" in x for x in step_lines):
        bad.append(f"(6) the run without consent is not recorded as ran to its end, task not known (a check could not "
                   f"run, no count in the run's words; the count on its step's line), not a success, with its Bash "
                   f"refusals blocking: {ev['truth']} {str(row.get('line'))[:200]!r}")
    made = h.proj / "rc-setuprun.txt"
    if made.exists():
        bad.append("(6) a refused command ran: rc-setuprun.txt was made")
    # the repair after the coordinator's run: at the home's own mode (no permission setting: `default`, where the
    # session itself asks before commands), never a wider one written for the test
    asks = (_api(h, "GET", f"crew/run-asks/{wf}")[1] or {}).get("asks") or []
    status, run = _api(h, "POST", "crew/run", {"name": wf, "task": f"{RUN_MARK} build the plan {name} again",
                                               "allow_commands": asks})
    row = _receipt(h, str(run.get("session_id") or "")) if status == 202 else {}
    steps = row.get("steps") or []
    ev["consent"] = [status, asks, row.get("success"), row.get("consent"), row.get("commands"),
                     sum(int(s.get("consented") or 0) for s in steps), made.exists()]
    if (status != 202 or not asks or row.get("success") is not True or row.get("consent") != asks
            or not row.get("commands") or not sum(int(s.get("consented") or 0) for s in steps) or not made.exists()):
        bad.append(f"(6) the run with consent for {asks} did not run its commands as a success: {ev['consent']} "
                   f"{str(row.get('line'))[:200]!r}")


SETUP_CID = "workflows-realcheck"
RUN_MARK = "RC-SETUPRUN"  # not "RC-PLAN...": the fake answers those as the planner


def _setup_run(ctx, h, name: str, ev: dict, bad: list) -> None:
    """(4)-(7) 3.6.0.29 P2: Enough finishes the plan; its setup (no call), Apply through builder/apply, `halo workflows
    list` names it, a run of it on the fake provider whose first request names the plan's plan.md, Undo: the file gone."""
    import re
    from pathlib import Path
    from realcheck.fakes import _text
    rnd = (_api(h, "GET", f"planner/plan/{name}")[1].get("round") or {}).get("n") or 2
    _api(h, "POST", f"planner/plan/{name}/answer", {"round": rnd, "answers": [], "enough": True})
    v = _settled(h, name)
    ev["finished"] = [v.get("state"), len((v.get("plan") or {}).get("tasks") or []), v.get("setup")]
    if v.get("state") != "done" or not (v.get("setup") or {}).get("workflow"):
        bad.append(f"(4) Enough did not finish the plan: {v.get('state')} {v.get('line')!r} {v.get('setup')}")
        return
    calls = len(ctx.provider.mock.requests)
    status, got = _api(h, "POST", f"planner/plan/{name}/setup", {"conversation_id": SETUP_CID})
    wf = got.get("workflow") or ""
    ev["setup"] = [status, wf, len(got.get("changes") or []), len(ctx.provider.mock.requests) - calls]
    if status != 200 or len(ctx.provider.mock.requests) != calls:
        bad.append(f"(4) the setup answered {status} ({str(got)[:160]}) or called a model")
        return
    status, ap = _api(h, "POST", "builder/apply", {"conversation_id": SETUP_CID,
                                                   "change_ids": [c["id"] for c in got["changes"] if c.get("ticked")]})
    path = h.state / "crew" / "workflows" / f"{wf}.yaml"
    if status != 200 or not path.is_file():
        bad.append(f"(5) builder/apply answered {status} ({str(ap)[:160]}); {path.name} there: {path.is_file()}")
        return
    # package T: the made workflow ends with the tester's check, asked once (the fake's tester says yes to it)
    from halo_harness.crew import planner_words, store
    last = ((store.read(path) or {}).get("steps") or [{}])[-1]
    ev["last_check"] = [last.get("agents"), last.get("repeat")]
    if last.get("agents") != ["tester"] or last.get("repeat") != {"until": planner_words.SETUP_TEST_UNTIL, "max": 1}:
        bad.append(f"(5) the made workflow's last step does not carry the tester's check asked once: {ev['last_check']}")
    listed = ctx.run(h, "workflows", "list", timeout=60)
    ev["listed"] = wf in listed.out
    if not ev["listed"]:
        bad.append("(5) `halo workflows list` does not name the workflow: " + excerpt(listed.out + listed.err, 200))
    status, run = _api(h, "POST", "crew/run", {"name": wf, "task": f"{RUN_MARK} build the plan {name}"})
    first = wait_until(lambda: (ctx.provider.requests_with(RUN_MARK) or [None])[0], 120, 0.2) if status == 202 else None
    user = "" if not first else next((_text(m.get("content")) for m in (first.get("body") or {}).get("messages") or []
                                      if isinstance(m, dict) and m.get("role") == "user" and RUN_MARK in _text(m.get("content"))), "")
    m = re.search(r"Read the plan first: (.+?plan\.md)", user)
    want = (h.proj / ".halo" / "plans" / name / "plan.md").resolve()
    ev["run"] = [status, str(run)[:120], bool(first), m.group(1)[-60:] if m else user[:200]]
    if status != 202 or not m or Path(m.group(1)).resolve() != want:
        bad.append(f"(6) the run's first request does not name the plan's plan.md: {status} {ev['run']}")
    if status == 202:
        _truth_runs(ctx, h, wf, name, first, str(run.get("session_id") or ""), ev, bad)
    status, _u = _api(h, "POST", "builder/undo", {"undo_id": ap.get("undo_id")})
    ev["undone"] = [status, path.is_file()]
    if status != 200 or path.is_file():
        bad.append(f"(7) Undo answered {status}; the workflow's file is still there: {path.is_file()}")
