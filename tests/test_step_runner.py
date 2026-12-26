"""tests.test_step_runner -- Halo 3.6.0.0 R2: the step runner (halo_harness/crew/runner.py) with a fake backend:

1. side by side: a step's agents run at the same time; each one's reply under its name is the next step's input;
2. "When it runs": always, only when the task says a word, only when it needs a PDF, only when I ask;
3. repeat until: one yes/no check by the step's last agent (or its `repeat.by`) after each round; yes stops it, the receipt says how many
   rounds and why; a check that NEVER says yes ends at `max` (and `max` above 10 is held at 10): no unbounded loop;
4. the caps: the workflow's own max_usd and the session's cap stop the run with one plain line and what was done;
5. a step naming an agent that does not exist, or one whose file has a problem, stops it before any model call.
Run: python -m tests.test_step_runner
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _agent(name: str, model: str = "or:x/y") -> dict:
    return {"format": "agent/1", "name": name, "does": f"{name} does its part.", "model": model, "uses": ["read"], "careful": "ask-changes"}


AGENTS = {n: _agent(n) for n in ("implementer", "tester", "my-reviewer", "reader")}


class Fake:
    """Each call: (agent name, prompt); the reply from `answer(name, prompt)`; each call costs `usd`."""

    def __init__(self, answer=None, usd: float = 0.01, left=None, hold: float = 0.0):
        self.calls: list = []
        self.answer = answer or (lambda name, prompt: f"{name} did it")
        self.usd, self._left, self.sleep_s = usd, left, hold  # (P11: `hold` is the backend's method)
        self.live = 0
        self.most = 0
        self.lock = threading.Lock()

    def agent(self, raw, prompt, *, step, limit_usd=None):
        from halo_harness.crew.runner import Call
        with self.lock:
            self.live += 1
            self.most = max(self.most, self.live)
            self.calls.append((raw["name"], prompt))
        time.sleep(self.sleep_s)
        with self.lock:
            self.live -= 1
        return Call(text=self.answer(raw["name"], prompt), cost_usd=self.usd)

    def session_left(self):
        return None if self._left is None else self._left(self)

    def stopped(self):
        return False


def _wf(steps: list, **kw) -> dict:
    return {"format": "workflow/1", "name": "ship-a-fix", "for": "Make the change, then check it.", "steps": steps, **kw}


def _run(wf, fake, request="fix the discount", files=()):
    from halo_harness.crew import runner
    seen: list = []
    res = runner.run(wf, request, resolve=AGENTS.get, backend=fake, files=files, emit=lambda k, d: seen.append((k, d)))
    return res, seen


@test
def test_side_by_side_and_the_hand_on(ctx: Ctx):
    wf = _wf([{"name": "Make the change", "agents": ["implementer"], "gets": "the task", "hands": "the diff"},
              {"name": "Check it", "agents": ["tester", "my-reviewer"], "gets": "the diff", "hands": "problems"}])
    fake = Fake(hold=0.3)
    res, seen = _run(wf, fake)
    ctx.check(f"done, got {res.state} {res.line}", res.state == "done")
    ctx.check(f"step 2's two agents ran at the same time, got {fake.most} at once", fake.most == 2)
    second = [p for n, p in fake.calls if n == "tester"][0]
    ctx.check("step 2 gets what step 1 handed on, and its Gets words", "implementer did it" in second and "You get the diff" in second)
    ctx.check(f"the hand-on text is each agent's reply under its name, got {res.text!r}", res.text == "tester:\ntester did it\n\nmy-reviewer:\nmy-reviewer did it")
    ctx.check(f"cost added up, got {res.cost_usd}", abs(res.cost_usd - 0.03) < 1e-9)
    kinds = [k for k, _d in seen]
    ctx.check(f"the run is heard as it goes, got {kinds}", kinds[0] == "start" and kinds[-1] == "end" and kinds.count("agent") == 6)


@test
def test_when_it_runs(ctx: Ctx):
    wf = _wf([{"name": "Make", "agents": ["implementer"]},
              {"name": "Fix it", "agents": ["tester"], "when": {"says": ["fix"]}},
              {"name": "Read the PDF", "agents": ["reader"], "when": {"needs": ["pdf"]}},
              {"name": "Review", "agents": ["my-reviewer"], "when": "ask"}])
    res, _ = _run(wf, Fake(), request="fix the totals")
    states = [(s["name"], s["state"]) for s in res.steps]
    ctx.check(f"says fix: runs; needs a PDF, none: skipped; only when I ask: skipped, got {states}",
              states == [("Make", "done"), ("Fix it", "done"), ("Read the PDF", "skipped"), ("Review", "skipped")])
    res, _ = _run(wf, Fake(), request="read receipt.pdf and have my-reviewer look", files=["receipt.pdf"])
    states = [(s["name"], s["state"]) for s in res.steps]
    ctx.check(f"a PDF named: it runs; the request names my-reviewer: it runs; no fix: skipped, got {states}",
              states == [("Make", "done"), ("Fix it", "skipped"), ("Read the PDF", "done"), ("Review", "done")])
    ctx.check(f"why it was skipped is said, got {res.steps[1]['why']!r}", res.steps[1]["why"].startswith("skipped: the request says none of fix"))


@test
def test_repeat_until_yes_and_never(ctx: Ctx):
    rounds = {"n": 0}

    def answer(name, prompt):
        if prompt.startswith("A check after the step"):
            rounds["n"] += 1
            return "yes, 41 passed" if rounds["n"] >= 2 else "no: 1 test failed"
        return f"{name} ran"
    wf = _wf([{"name": "Check it", "agents": ["implementer", "tester"], "repeat": {"until": "the tests pass", "max": 3}}])
    fake = Fake(answer)
    res, _ = _run(wf, fake)
    s = res.steps[0]
    # 3.6.0.32 W ruling 4: the line names the agent the check was asked of -- the step's LAST agent (tester), never implementer
    ctx.check(f"two rounds, stopped on yes, the line names who answered, got {s['rounds']} {s['stop']!r}",
              s["rounds"] == 2 and s["stop"] == 'tester said yes to the check after round 2 ("the tests pass")')
    checks = [n for n, p in fake.calls if p.startswith("A check")]
    ctx.check(f"the check is the step's last agent, once a round, got {checks}", checks == ["tester", "tester"])
    again = [p for n, p in fake.calls if n == "implementer"][1]
    ctx.check("round 2 is told the check said no, with what it handed on", "Round 2" in again and "said no" in again)
    from halo_harness.crew import runner
    ctx.check(f"the receipt says the rounds, why and who answered, got {runner.receipt(res)[0]!r}",
              "2 round(s), tester said yes to the check after round 2" in runner.receipt(res)[0])
    never = Fake(lambda name, prompt: "no, not yet" if prompt.startswith("A check") else "tried")
    res, _ = _run(_wf([{"name": "Loop", "agents": ["tester"], "repeat": {"until": "it is perfect", "max": 3}}]), never)
    ctx.check(f"a check that never says yes: exactly 3 rounds, then it stops, its line names who was asked, got {res.steps[0]}",
              res.steps[0]["rounds"] == 3 and len(never.calls) == 6
              and res.steps[0]["stop"] == 'at most 3 times: tester never said yes to the check ("it is perfect")')
    wild = Fake(lambda name, prompt: "no" if prompt.startswith("A check") else "tried")
    res, _ = _run(_wf([{"name": "Loop", "agents": ["tester"], "repeat": {"until": "never", "max": 50}}]), wild)
    ctx.check(f"max 50 is a problem line before any call, got {res.line!r}", res.state == "failed" and not wild.calls)
    from halo_harness.crew.runner import CEILING, rounds_of
    ctx.check(f"the ceiling holds whatever the file says, got {rounds_of({'repeat': {'until': 'x', 'max': 99}})}",
              rounds_of({"repeat": {"until": "x", "max": 99}}) == CEILING == 10)


@test
def test_a_check_by_another_agent_is_asked_of_it_and_its_no_goes_back(ctx: Ctx):
    """P8 (3.6.0.37): `repeat.by` names the agent the check is asked of (default: the step's last agent). Its no, with
    what it said, goes back to the step's agents in the next round (C8-1: in every repeat, a self-check's words too, cut
    at CHECK_SAID_MAX); the line and the receipt name the agent that answered. The check prompt asks another agent for
    what is wrong and where; a self-check's prompt stays as it was. A name that is no agent is a problem line before any
    call; a bad name is the validator's line."""
    from halo_harness.crew import formats, runner
    from halo_harness.crew import runner_text as T
    said = "no: test_total fails, basket.py:12 returns None"
    n = {"checks": 0}

    def answer(name, prompt):
        if prompt.startswith("A check after the step"):
            n["checks"] += 1
            return "yes, 41 passed" if n["checks"] >= 2 else said
        return f"{name} ran"
    step = {"name": "Make it pass", "agents": ["implementer"], "repeat": {"until": "the tests pass", "max": 3, "by": "tester"}}
    fake = Fake(answer)
    res, seen = _run(_wf([step]), fake)
    s = res.steps[0]
    order = [(nm, "check" if p.startswith("A check") else "step") for nm, p in fake.calls]
    ctx.check(f"implementer, tester's check, implementer, tester's check, got {order}",
              order == [("implementer", "step"), ("tester", "check"), ("implementer", "step"), ("tester", "check")])
    again = [p for nm, p in fake.calls if nm == "implementer"][1]
    want = ('Round 2: after the last round the check "the tests pass" said no. What this step handed on then:\nimplementer ran\n'
            "Do the step again and fix what kept the check from saying yes.\n\n"
            f"What tester said when it answered the check:\n{said}")
    ctx.check(f"round 2's prompt holds tester's words after the round line, got {again!r}", want in again)
    ctx.check(f"the line names tester, got {s['stop']!r}", s["stop"] == 'tester said yes to the check after round 2 ("the tests pass")'
              and res.state == "done" and res.outcome == "met" and res.verification == "self-reported")
    ctx.check(f"the record names tester, got {s.get('checked_by')}", (s.get("checked_by") or {}).get("agent") == "tester")
    ctx.check(f"the receipt names tester, got {runner.receipt(res)}",
              "· implementer · 2 round(s), tester said yes to the check after round 2" in runner.receipt(res)[0])
    ask = [p for nm, p in fake.calls if nm == "tester"][0]
    ctx.check(f"the check prompt asks another agent what is wrong and where, got {ask!r}",
              ask == ('A check after the step "Make it pass". Change nothing. Is this true now: "the tests pass"?\n'
                      "Look if you need to, then answer with one word first -- yes or no -- and one line why.\n"
                      "If it is no, then say what is wrong and where, in at most ten lines: the step is done again and "
                      "its agents are sent these words.\n\nWhat the step handed on:\nimplementer ran"))
    self_ask = T.check_prompt("the tests pass", "x", {"name": "S", "agents": ["a"]})
    ctx.check(f"a self-check's prompt stays byte for byte, got {self_ask!r}",
              self_ask == T.check_prompt("the tests pass", "x", {"name": "S", "agents": ["a"]}, by="a")
              == ('A check after the step "S". Change nothing. Is this true now: "the tests pass"?\n'
                  "Look if you need to, then answer with one word first -- yes or no -- and one line why.\n\n"
                  "What the step handed on:\nx"))
    # C8-1: a self-check's words go back too, cut at CHECK_SAID_MAX
    long = "no: " + "x" * 3000
    selfie = Fake(lambda name, prompt: long if prompt.startswith("A check") else "tried")
    _run(_wf([{"name": "Loop", "agents": ["tester"], "repeat": {"until": "it holds", "max": 2}}]), selfie)
    second = [p for nm, p in selfie.calls if not p.startswith("A check")][1]
    ctx.check(f"a self-check's no goes back too, cut at {T.CHECK_SAID_MAX}, got {second[-200:]!r}",
              T.CHECK_SAID_MAX == 1200 and second.endswith("What tester said when it answered the check:\n" + T.short(long, 1200)
                                                             + "\n\nHand on your result: end your reply with it, plainly.")
              and len(T.short(long, 1200)) == 1200)
    # the validator and preflight
    bad = formats.workflow_problems(_wf([{**step, "repeat": {**step["repeat"], "by": "Not A Name"}}]))
    ctx.check(f"a bad name in by is a problem line, got {bad}",
              bad == ["step 1 repeat by 'Not A Name': lowercase letters, digits and dashes, starting with a letter, at most 48"])
    ctx.check("by is optional and a good name is no problem", formats.workflow_problems(_wf([step])) == []
              and formats.workflow_problems(_wf([{**step, "repeat": {"until": "x", "max": 2}}])) == [])
    nobody = Fake()
    res, _ = _run(_wf([{**step, "repeat": {**step["repeat"], "by": "ghost"}}]), nobody)
    ctx.check(f"an agent in by that does not exist: the run does not start, its line, got {res.line!r}",
              res.state == "failed" and not nobody.calls
              and "step 1 (Make it pass): no agent named ghost (make it, or take it out of the step)" in res.line)
    ctx.check("the workflow's agents include the one that answers a check, in step order, once each",
              formats.agents_of(_wf([step, {"name": "T", "agents": ["tester", "reader"]}])) == ["implementer", "tester", "reader"])


@test
def test_p5_p8_the_checkers_words_sent_back_hold_none_of_halos_lines(ctx: Ctx):
    """3.6.0.37 join of P5/P6 and P8: each hand-back a workflow step's agent gives starts with Halo's own lines inside
    `<task_result>` (a retry line, then the record line); P8 sends the checker's answer back to the step in the next
    round. Through the session backend (its unwrap) with a stand-in spawn: the check is read as tester's yes or no,
    and the words sent back ("What tester said when it answered the check:") and the step's hand-on hold none of
    Halo's lines."""
    from types import SimpleNamespace
    from halo_harness.agent.subagent import _wrap_task_result
    from halo_harness.crew import runner, runner_session
    retry = "[Halo retried this helper once: its first run crashed (RuntimeError: x)]"
    rec = "[Halo's record: tests: `python -m pytest -q` exit 1, 1 failed · written: basket.py (+2 -1)]"
    said = "no: test_total fails, basket.py:12 returns None"
    prompts: list = []

    def spawn(runtime, tool_id, tool_input, tool_name, on_child):
        name, prompt = tool_input["subagent_type"], tool_input["prompt"]
        prompts.append((name, prompt))
        checks = sum(1 for nm, _p in prompts if nm == "tester")
        body = (("yes, 41 passed" if checks >= 2 else said) if name == "tester" else f"{name} changed basket.py")
        return [], SimpleNamespace(content=_wrap_task_result(body, f"t{len(prompts)}", record=f"{retry}\n{rec}"),
                                   is_error=False)

    saved = runner_session.WATCH_S
    try:
        runner_session.WATCH_S = 0.05
        backend = runner_session.SessionBackend(SimpleNamespace(parent=None, agents={}), "t", "ship-a-fix", spawn=spawn)
        backend.session_left = lambda: None
        step = {"name": "Make it pass", "agents": ["implementer"],
                "repeat": {"until": "the tests pass", "max": 3, "by": "tester"}}
        res = runner.run(_wf([step]), "fix the discount", resolve=AGENTS.get, backend=backend)
    finally:
        runner_session.WATCH_S = saved
    ctx.check(f"implementer, tester's check, implementer, tester's check, got {[n for n, _p in prompts]}",
              [n for n, _p in prompts] == ["implementer", "tester", "implementer", "tester"])
    ctx.check(f"tester's no then yes were read as such: met, got {res.state} {res.outcome}",
              res.state == "done" and res.outcome == "met")
    again = prompts[2][1] if len(prompts) > 2 else ""
    ctx.check(f"round 2 sends back tester's own words, got {again!r}",
              f"What tester said when it answered the check:\n{said}" in again)
    leaked = [(n, p) for n, p in prompts if "[Halo" in p]
    ctx.check(f"no prompt of the run holds Halo's lines, got {leaked!r}", not leaked)


@test
def test_a_check_that_was_never_answered_says_so_and_names_the_error(ctx: Ctx):
    """W-C3: when the check call itself fails (an HTTP error, an empty reply twice), the line does not say the agent
    never said yes (it never answered): it says the agent did not answer the check, and why. Rounds and caps as before."""
    from halo_harness.crew.runner import Call

    class CheckFails(Fake):
        def agent(self, raw, prompt, *, step, limit_usd=None):
            if prompt.startswith("A check"):
                self.calls.append((raw["name"], prompt))
                return Call(ok=False, error="upstream returned HTTP 400")
            return super().agent(raw, prompt, step=step, limit_usd=limit_usd)
    fails = CheckFails()
    res, _ = _run(_wf([{"name": "Loop", "agents": ["implementer"], "repeat": {"until": "the tests pass", "max": 3}}]), fails)
    s = res.steps[0]
    ctx.check(f"3 rounds as before, then the line says the check was not answered and why, got {s['rounds']} {s.get('stop')!r}",
              res.state == "done" and s["rounds"] == 3 and len(fails.calls) == 6
              and s["stop"] == "at most 3 times: implementer did not answer the check (upstream returned HTTP 400)")


@test
def test_a_check_asked_once_says_yes_or_no_in_one_plain_line(ctx: Ctx):
    """Package T ruling 3: `max: 1` is valid and means the step runs once, then its check is asked once, of the step's
    last agent; its line never reads "at most 1 times": the agent said yes, or said no, to the check (or did not answer
    it). The task follows the answer (met / not met / not known), as for any check."""
    from halo_harness.crew import formats
    from halo_harness.crew.runner import Call, receipt
    wf = _wf([{"name": "Run the tests", "agents": ["tester"], "gets": "the diff", "hands": "the failures",
               "when": "always", "repeat": {"until": "the tests pass", "max": 1}}])
    ctx.check(f"max 1 is valid in the format, got {formats.workflow_problems(wf)}", formats.workflow_problems(wf) == [])
    for reply, stop, outcome in (("yes, 41 passed", 'tester said yes to the check ("the tests pass")', "met"),
                                 ("no: 1 test failed", 'tester said no to the check ("the tests pass")', "not met")):
        fake = Fake(lambda name, prompt, reply=reply: reply if prompt.startswith("A check") else "ran them")
        res, _ = _run(wf, fake)
        s = res.steps[0]
        ctx.check(f"{outcome}: the step once, its check once, of the tester; its plain line, got {[n for n, _p in fake.calls]} "
                  f"{s['rounds']} {s.get('stop')!r} {s.get('outcome')}",
                  [n for n, _p in fake.calls] == ["tester", "tester"] and fake.calls[1][1].startswith("A check")
                  and s["rounds"] == 1 and s["stop"] == stop and s["outcome"] == outcome and "at most" not in receipt(res)[0])
    class CheckFails(Fake):
        def agent(self, raw, prompt, *, step, limit_usd=None):
            if prompt.startswith("A check"):
                self.calls.append((raw["name"], prompt))
                return Call(ok=False, error="upstream returned HTTP 400")
            return super().agent(raw, prompt, step=step, limit_usd=limit_usd)
    res, _ = _run(wf, CheckFails())
    ctx.check(f"not answered: its plain line and why, got {res.steps[0].get('stop')!r} {res.steps[0].get('outcome')}",
              res.steps[0]["stop"] == "tester did not answer the check (upstream returned HTTP 400)"
              and res.steps[0]["outcome"] == "not known")


@test
def test_when_always_is_what_no_when_is(ctx: Ctx):
    """3.6.0.32 W ruling 2: what `when: always` does TODAY, as the shipped review, test-first and bug-fix use it (and no
    `for:` line may claim more): the step runs after the step before it ended, a capped loop too, exactly as a step with
    no `when`; it does not run after a step that failed, nor past a cap -- the run has ended there."""
    from halo_harness.crew.runner import Call
    from halo_harness.crew.runner_when import decide
    ctx.check(f"always decides as no when does, got {decide('always', 'x')} {decide(None, 'x')}",
              decide("always", "x") == decide(None, "x") == (True, "always"))
    loop = {"name": "Make it pass", "agents": ["implementer"], "repeat": {"until": "the tests pass", "max": 3}}
    for when in ("always", None):
        last = {"name": "Run the tests", "agents": ["tester"], **({"when": when} if when else {})}
        never = Fake(lambda name, prompt: "no" if prompt.startswith("A check") else "tried")
        res, _ = _run(_wf([loop, last]), never)
        ctx.check(f"when {when}: after a loop that never said yes the step runs, got {[(s['name'], s['state'], s['why']) for s in res.steps]}",
                  res.state == "done" and [(s["name"], s["state"], s["why"]) for s in res.steps][-1] == ("Run the tests", "done", "always")
                  and [n for n, _p in never.calls].count("tester") == 1)

    class Breaks(Fake):
        def agent(self, raw, prompt, *, step, limit_usd=None):
            self.calls.append((raw["name"], prompt))
            return Call(ok=False, error="the model did not answer") if raw["name"] == "implementer" else Call(text="ran")
    broke = Breaks()
    res, _ = _run(_wf([loop, {"name": "Run the tests", "agents": ["tester"], "when": "always"}]), broke)
    ctx.check(f"after a step that failed, the always step does not run: the run ended, got {res.state} {[s['name'] for s in res.steps]}",
              res.state == "failed" and [s["name"] for s in res.steps] == ["Make it pass"] and "tester" not in [n for n, _p in broke.calls])
    capped = Fake(lambda name, prompt: "no" if prompt.startswith("A check") else "tried", usd=0.05)
    res, _ = _run(_wf([loop, {"name": "Run the tests", "agents": ["tester"], "when": "always"}], max_usd=0.12), capped)
    ctx.check(f"past the workflow's cap the always step does not run either, got {res.state} {[n for n, _p in capped.calls]}",
              res.state == "capped" and "tester" not in [n for n, _p in capped.calls])


@test
def test_the_caps(ctx: Ctx):
    never = Fake(lambda name, prompt: "no" if prompt.startswith("A check") else "tried", usd=0.05)
    wf = _wf([{"name": "Loop", "agents": ["tester"], "repeat": {"until": "never", "max": 10}}], max_usd=0.12)
    res, _ = _run(wf, never)
    ctx.check(f"the workflow's max_usd stops it with one line, got {res.state} {res.line!r}",
              res.state == "capped" and res.line.startswith("the workflow's cap ($0.12 a run) is reached"))
    ctx.check(f"what was done so far is kept, got {len(never.calls)} calls ${res.cost_usd}", len(never.calls) == 3 and res.cost_usd >= 0.12)
    sess = Fake(usd=0.05, left=lambda f: 0.08 - 0.05 * len(f.calls))
    wf2 = _wf([{"name": "A", "agents": ["implementer"]}, {"name": "B", "agents": ["tester"]}, {"name": "C", "agents": ["reader"]}])
    res, _ = _run(wf2, sess)
    ctx.check(f"the session's cap stops it, got {res.state} {res.line!r} after {len(sess.calls)} calls",
              res.state == "capped" and res.line.startswith("the session's cap is reached; stopped before step 3") and len(sess.calls) == 2)


@test
def test_a_bad_step_stops_before_any_call(ctx: Ctx):
    fake = Fake()
    res, seen = _run(_wf([{"name": "A", "agents": ["implementer"]}, {"name": "B", "agents": ["nobody-here"]}]), fake)
    ctx.check(f"an agent that does not exist: no call, the problem line, got {res.line!r}",
              res.state == "failed" and not fake.calls and "no agent named nobody-here" in res.line)
    ctx.check("the end says the problems", seen[-1][0] == "end" and seen[-1][1]["problems"])
    AGENTS["broken"] = {**_agent("broken"), "careful": "reckless"}
    try:
        res, _ = _run(_wf([{"name": "A", "agents": ["broken"]}]), fake)
    finally:
        AGENTS.pop("broken")
    ctx.check(f"an agent file with a problem: no call, its line, got {res.line!r}",
              res.state == "failed" and not fake.calls and "the agent broken has a problem: careful" in res.line)


@test
def test_a_run_keeps_its_steps_and_the_next_run_takes_the_change(ctx: Ctx):
    """3.6.0.9 V batch 2: the two facts Session's line states ("A run already going keeps its steps; the next run takes the
    change."): the Workflow tool reads the file at each call (crew/flow_door.py `named`), a run reads its steps once at
    its start (crew/runner.py `run`). The file is rewritten with a third step while the first step runs."""
    import shutil
    import tempfile
    from halo_harness.crew import flow_door, store
    tmp = Path(tempfile.mkdtemp(prefix="flow-change-"))
    try:
        state, proj = tmp / "state", tmp / "proj"
        proj.mkdir()
        p = store.path_for("workflow", "ship-a-fix", state_dir=state)
        p.parent.mkdir(parents=True, exist_ok=True)
        two = _wf([{"name": "Make", "agents": ["implementer"]}, {"name": "Check", "agents": ["tester"]}])
        three = _wf([*two["steps"], {"name": "Read", "agents": ["reader"]}])
        store.write_text(p, store.dump(two))

        def answer(name, prompt):
            if name == "implementer":
                store.write_text(p, store.dump(three))  # the plain write lands while the run is going
            return f"{name} did it"
        res, _ = _run(flow_door.named("ship-a-fix", cwd=proj, state_dir=state), Fake(answer))
        on_disk = [s["name"] for s in (store.read(p) or {}).get("steps") or []]
        ctx.check(f"the run that was going kept its two steps while the file got three, got {[s['name'] for s in res.steps]} "
                  f"(file: {on_disk})", [s["name"] for s in res.steps] == ["Make", "Check"] and on_disk == ["Make", "Check", "Read"])
        res, _ = _run(flow_door.named("ship-a-fix", cwd=proj, state_dir=state), Fake())
        ctx.check(f"the next run takes the change, got {[(s['name'], s['state']) for s in res.steps]}",
                  [(s["name"], s["state"]) for s in res.steps] == [("Make", "done"), ("Check", "done"), ("Read", "done")])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- package R rulings 2 to 4: lifecycle, outcome and verification apart; refused calls recovered or blocking; success
# and the exit codes. The facts ride on each Call as the session backend reads them from the child's own record.

def ran(tool: str, ro: bool = False) -> dict:
    from halo_harness.crew.run_truth import kind_of
    return {"kind": kind_of(tool), "tool": tool, "ran": True, "why": "", **({"ro": True} if ro else {})}


def no(tool: str, why: str = "nobody could be asked") -> dict:
    from halo_harness.crew.run_truth import kind_of
    return {"kind": kind_of(tool), "tool": tool, "ran": False, "why": why}


class Scripted(Fake):
    """`script(name, prompt, n)` -> Call (n: this agent's call number, from 1); `stop_at`: stopped() after that many calls."""

    def __init__(self, script, stop_at: int = 0, **kw):
        super().__init__(**kw)
        self.script, self.stop_at, self.n = script, stop_at, {}

    def agent(self, raw, prompt, *, step, limit_usd=None):
        with self.lock:
            self.calls.append((raw["name"], prompt))
            self.n[raw["name"]] = self.n.get(raw["name"], 0) + 1
            k = self.n[raw["name"]]
        c = self.script(raw["name"], prompt, k)
        c.cost_usd = self.usd
        return c

    def stopped(self):
        return bool(self.stop_at) and len(self.calls) >= self.stop_at


def _check_wf(most: int = 3, extra: "list | None" = None, **kw) -> dict:
    return _wf([{"name": "Make it", "agents": ["implementer"], "gets": "the task", "hands": "the diff",
                 "repeat": {"until": "the tests pass", "max": most}}] + (extra or []), **kw)


def _answers(yes_at: int = 0, check_ok: bool = True, step_ok: bool = True, facts=None):
    """The implementer's step replies 'did it'; its check says yes from check `yes_at` (0: never); `facts(n, is_check)`."""
    from halo_harness.crew.runner import Call
    seen = {"checks": 0}

    def script(name, prompt, n):
        check = 'A check after the step "' in prompt
        f = list((facts or (lambda n, c: []))(n, check))
        if check:
            seen["checks"] += 1
            if not check_ok:
                return Call(ok=False, error="the model did not answer", facts=f)
            return Call(text="yes: holds" if yes_at and seen["checks"] >= yes_at else "no: not yet", facts=f)
        if not step_ok:
            return Call(ok=False, error="the upstream refused", facts=f)
        return Call(text=f"{name} did it", facts=f)
    return script


@test
def test_every_outcome_of_the_closed_list_on_a_real_run(ctx: Ctx):
    """Ruling 2 + 4: each shape run on the fake backend: its lifecycle (state, shown as words), each step's outcome
    and verification, the run's, success and the exit code. Wrong builds caught: "done" read as success, a never-yes
    check read as met, an unanswered check read as not met, a stopped or capped step read as met."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import receipt
    cases = [  # (name, workflow, backend, state, step outcomes, run outcome, verification, success, exit code)
        ("yes at round 1", _check_wf(), Scripted(_answers(yes_at=1)), "done", ["met"], "met", "self-reported", True, 0),
        ("yes at round 2", _check_wf(), Scripted(_answers(yes_at=2)), "done", ["met"], "met", "self-reported", True, 0),
        ("never yes", _check_wf(), Scripted(_answers()), "done", ["not met"], "not met", "self-reported", False, 2),
        ("a check never answered", _check_wf(), Scripted(_answers(check_ok=False)), "done", ["not known"], "not known",
         "none", False, 2),
        ("no check", _wf([{"name": "Do it", "agents": ["implementer"], "gets": "the task", "hands": "the diff"}]),
         Scripted(_answers()), "done", ["no check"], "no check", "none", True, 0),
        ("stopped in a step", _check_wf(), Scripted(_answers(), stop_at=1), "stopped", ["not known"], "not known", "none", False, 1),
        # 3.6.0.33 R-S2 (rewritten to the truth: it read "self-reported"): a run whose outcome is not known is known by none
        ("capped", _check_wf(extra=[{"name": "Then", "agents": ["tester"], "gets": "the diff", "hands": "x",
                                     "repeat": {"until": "it holds", "max": 3}}], max_usd=0.015),
         Scripted(_answers(yes_at=1)), "capped", ["met", "not known"], "not known", "none", False, 1),
        ("a failed first step", _check_wf(), Scripted(_answers(step_ok=False)), "failed", ["not known"], "not known", "none", False, 1),
    ]
    for name, wf, fake, state, steps, out, ver, ok, code in cases:
        res, seen = _run(wf, fake)
        got = (res.state, [s["outcome"] for s in res.steps], res.outcome, res.verification, res.success, T.exit_code(res))
        ctx.check(f"{name}: want {(state, steps, out, ver, ok, code)}, got {got} ({res.line})", got == (state, steps, out, ver, ok, code))
        end = [d for k, d in seen if k == "end"][-1]
        ctx.check(f"{name}: the end frame says the three things apart, got {end}",
                  end["state"] == state and end["outcome"] == out and end["verification"] == ver and end["success"] is ok)
        head = T.head("ship-a-fix", res)
        ctx.check(f"{name}: the receipt never shows the bare word done, got {head!r} {receipt(res)}",
                  " · done" not in head and not any(": done" in ln for ln in receipt(res))
                  and (" · a success · " in head) == ok and f"task: {out} · verified: {ver}" in head)
    ctx.check("a run with a check step it never reached is not known (its lifecycle says it stopped)",
              T.run_outcome(["met", "not known"]) == "not known")


@test
def test_the_runs_outcome_rule(ctx: Ctx):
    """Ruling 2: not met when any step is; else not known when any step is; else met when one step had a check; else no check."""
    from halo_harness.crew.run_truth import run_outcome
    for outs, want in ((["met", "not met", "not known"], "not met"), (["met", "not known", "no check"], "not known"),
                       (["met", "no check"], "met"), (["no check", "no check"], "no check"), ([], "no check")):
        ctx.check(f"{outs} -> {want}, got {run_outcome(outs)}", run_outcome(outs) == want)


@test
def test_refused_calls_are_recovered_or_blocking_in_each_shape(ctx: Ctx):
    """Ruling 3: every refused call is recorded (step, round, agent, tool, why) from the facts, whatever the agent
    said (the fake's replies never mention one); recovered ONLY when, later in the same step (the same round after it,
    or a later round, its check included), a call of the same kind ran to its end; else blocking -- a later round that
    ran nothing of that kind does not recover it (the coordinator's ruling after the check: "recovered means the
    refused thing later HAPPENED"). Wrong builds caught: any refusal made fatal, a refusal recovered by a call of
    another kind, recovered because a later round merely ran, a later round's command not counted, a refusal the agent
    never named not counted."""
    from halo_harness.crew import run_truth as T
    shapes = [  # (name, yes_at, facts(n, is_check), want [(round, tool, kind)], success, exit)
        ("a later round of the step ran", 2, lambda n, c: [no("Bash")] if n == 1 else [ran("Bash")] if not c else [],
         [(1, "Bash", "recovered")], True, 0),
        ("the same kind ran after it in the deciding round", 1, lambda n, c: [no("Bash"), ran("Bash")] if not c else [],
         [(1, "Bash", "recovered")], True, 0),
        ("it ran in the check after the step's refusal", 1, lambda n, c: [ran("Bash")] if c else [no("Bash")],
         [(1, "Bash", "recovered")], True, 0),
        # 3.6.0.33 O1: a blocking refused command of the agent that answered the check, in the deciding round, leaves the
        # task not known (rewritten from exit 3: its yes is not met), so these three exit 2
        ("only a change ran after a refused command", 1, lambda n, c: [no("Bash"), ran("Edit")] if not c else [],
         [(1, "Bash", "blocking")], False, 2),
        # 3.6.0.33 R-M2 (rewritten to the truth: it gave 2): a command of the answering agent ran to its end in the deciding
        # round, so its check ran; the answer stands (met) and the refusal stays blocking: exit 3
        ("nothing ran after it", 1, lambda n, c: [ran("Bash"), no("Bash", "a rule refuses it")] if not c else [],
         [(1, "Bash", "blocking")], False, 3),
        ("a refused change, a change after it", 1, lambda n, c: [no("Write"), ran("Edit")] if not c else [],
         [(1, "Write", "recovered")], True, 0),
        # the repair after the check (R-N2): a later round that ran nothing of the kind does not recover it.
        # 3.6.0.33 R-S1 (rewritten to the truth: these gave 3): the answering agent's command refused in round 1 stays
        # blocking and no command of it ran in the deciding round, so its check could not run: not known, exit 2
        ("a later round ran nothing, its check said yes", 2, lambda n, c: [no("Bash")] if n == 1 and not c else [],
         [(1, "Bash", "blocking")], False, 2),
        ("a later round ran only a change", 2, lambda n, c: [no("Bash")] if n == 1 and not c else [ran("Edit")] if not c else [],
         [(1, "Bash", "blocking")], False, 2),
        ("a command ran in a later round's check", 2, lambda n, c: [no("Bash")] if n == 1 and not c else [ran("Bash")] if c and n == 4 else [],
         [(1, "Bash", "recovered")], True, 0),
        # the second check (R2-M3): a command that runs in every mode (read-only) is not the refused thing happening
        ("only a read-only command ran after it", 1, lambda n, c: [no("Bash"), ran("Bash", ro=True)] if not c else [],
         [(1, "Bash", "blocking")], False, 2),
        ("only a read-only command ran in a later round", 2,
         lambda n, c: [no("Bash")] if n == 1 and not c else [ran("Bash", ro=True)] if not c else [],
         [(1, "Bash", "blocking")], False, 2),  # 3.6.0.33 R-S1 (rewritten to the truth: it gave 3)
        # a command after a refused CHANGE recovers nothing: Halo cannot know the command made that change. (For one
        # commit it did count; a real run then said "a success" with three edits refused, one command run, the check
        # answered yes and no file changed, while the tester's own run of the reproduction still failed.)
        ("a refused change, a command that is not read-only ran after it", 1,
         lambda n, c: [no("Edit"), ran("Bash")] if not c else [], [(1, "Edit", "blocking")], False, 3),
        ("a refused change, a command ran in a later round", 2,
         lambda n, c: [no("Write")] if n == 1 and not c else [ran("PowerShell")] if not c else [],
         [(1, "Write", "blocking")], False, 3),
        ("a refused change, only a read-only command after it", 1,
         lambda n, c: [no("Edit"), ran("Bash", ro=True)] if not c else [], [(1, "Edit", "blocking")], False, 3),
        ("a refused change, nothing after it", 1, lambda n, c: [no("Edit")] if not c else [],
         [(1, "Edit", "blocking")], False, 3),
    ]
    for name, yes_at, facts, want, ok, code in shapes:
        res, _seen = _run(_check_wf(), Scripted(_answers(yes_at=yes_at, facts=facts)))
        got = [(d["round"], d["tool"], d["kind"]) for d in res.refused]
        ctx.check(f"{name}: want {want}, got {got} (outcome {res.outcome})", got == want)
        ctx.check(f"{name}: each names its step, agent and why, got {res.refused}",
                  all(d["n"] == 1 and d["agent"] == "implementer" and d["why"] in (T.ASKED_NOBODY, T.BY_A_RULE) for d in res.refused))
        ctx.check(f"{name}: success {ok}, exit {code}; got {res.success} {T.exit_code(res)}", res.success is ok and T.exit_code(res) == code)
    res, _seen = _run(_check_wf(), Scripted(_answers(yes_at=1, facts=lambda n, c: [ran("Bash"), ran("Bash"), no("Bash")] if not c else [ran("Bash")])))
    ctx.check(f"commands that ran are counted in the deciding round (step and check), got {res.commands} {res.steps[0]['commands']}",
              res.commands == 3 and res.steps[0]["commands"] == 3)


@test
def test_a_childs_record_marks_read_only_and_background_commands(ctx: Ctx):
    """R2-M3, R2-S1: the facts read from a child's session log join each result to its call's input: a Bash command the
    engine runs in every mode (`git status`) ran but is marked read-only (it recovers no refused command); a Bash call
    sent to the background only STARTED a shell, so it is not a command that ran to its end; a refusal says why from
    the decision's source (a mode, a hook, a rule). Red on 011a2f82: no `ro`, the background start read as ran, every
    refusal not asked of anybody "a rule refuses it"."""
    import json
    import tempfile
    from pathlib import Path
    from halo_harness.crew import run_truth as T
    calls = [("c1", "Bash", {"command": "git status"}), ("c2", "Bash", {"command": "echo x > a.txt"}),
             ("c3", "Bash", {"command": "sleep 20", "run_in_background": True}), ("c4", "Bash", {"command": "rm a.txt"}),
             ("c5", "Bash", {"command": "rm b.txt"}), ("c6", "Bash", {"command": "rm c.txt"})]
    rows = [{"type": "assistant", "content": [{"type": "tool_use", "id": i, "name": n, "input": a} for i, n, a in calls]},
            {"type": "tool_result", "tool_use_id": "c1", "tool": "Bash", "content": "clean", "ms": 3},
            {"type": "tool_result", "tool_use_id": "c2", "tool": "Bash", "content": "", "ms": 3},
            {"type": "tool_result", "tool_use_id": "c3", "tool": "Bash", "content": "started b1", "ms": 1},
            {"type": "tool_result", "tool_use_id": "c4", "tool": "Bash", "error_class": "denied_by_rule", "denied_by": "mode",
             "content": "Permission denied: plan mode: this Bash command writes"},
            {"type": "tool_result", "tool_use_id": "c5", "tool": "Bash", "error_class": "denied_by_rule", "denied_by": "hook",
             "content": "Permission denied: the person's hook refuses every command"},
            {"type": "tool_result", "tool_use_id": "c6", "tool": "Bash", "error_class": "denied_by_rule",
             "denied_by": "userSettings", "content": "Permission denied: matched deny rule 'Bash(rm:*)'"}]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "child.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        got = T.facts_from_log(p)
    want = [{"kind": "command", "tool": "Bash", "ran": True, "why": "", "ro": True},
            {"kind": "command", "tool": "Bash", "ran": True, "why": ""},
            {"kind": "command", "tool": "Bash", "ran": False, "why": T.BY_THE_MODE},
            {"kind": "command", "tool": "Bash", "ran": False, "why": T.BY_A_HOOK},
            {"kind": "command", "tool": "Bash", "ran": False, "why": T.BY_A_RULE}]
    ctx.check(f"read-only marked, the background start left out, each refusal's why; got {got}", got == want)


@test
def test_a_taskstop_the_tool_answered_with_its_own_error_recovers_no_refused_stop(ctx: Ctx):
    """3.6.0.43: a TaskStop that names nothing running runs in a run (agent/policy_gate.py) and gets the tool's own
    error. It stopped nothing, so it never counts as a refused TaskStop happening: a refused stop of a real shell
    stays blocking after it; a TaskStop the tool carried out still recovers one. Red before the mark: the error read
    as a TaskStop that ran, and the refused stop read recovered."""
    import json
    import tempfile
    from pathlib import Path
    from halo_harness.crew import run_truth as T
    calls = [("t1", "TaskStop", {"task_id": "b1"}), ("t2", "TaskStop", {}), ("t3", "TaskStop", {"task_id": "b2"})]
    rows = [{"type": "assistant", "content": [{"type": "tool_use", "id": i, "name": n, "input": a} for i, n, a in calls]},
            {"type": "tool_result", "tool_use_id": "t1", "tool": "TaskStop", "error_class": "denied_by_rule",
             "denied_by": "mode", "content": "Permission requires interactive approval, unavailable in this session",
             "is_error": True},
            {"type": "tool_result", "tool_use_id": "t2", "tool": "TaskStop", "content": "Either task_id or shell_id is required",
             "is_error": True, "ms": 1},
            {"type": "tool_result", "tool_use_id": "t3", "tool": "TaskStop", "content": "Background shell b2 killed.",
             "is_error": False, "ms": 1}]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "child.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        got = T.facts_from_log(p)
    want = [{"kind": "TaskStop", "tool": "TaskStop", "ran": False, "why": T.ASKED_NOBODY},
            {"kind": "TaskStop", "tool": "TaskStop", "ran": True, "why": "", "ro": True},
            {"kind": "TaskStop", "tool": "TaskStop", "ran": True, "why": ""}]
    ctx.check(f"the tool's own error is marked, a stop it carried out is not; got {got}", got == want)
    for name, facts, want_kind in (
            ("a TaskStop answered with the tool's error after a refused one", [no("TaskStop"), ran("TaskStop", ro=True)],
             "blocking"),
            ("a TaskStop the tool carried out after a refused one", [no("TaskStop"), ran("TaskStop")], "recovered")):
        res, _seen = _run(_check_wf(), Scripted(_answers(yes_at=1, facts=lambda n, c, f=facts: list(f) if not c else [])))
        kinds = [(d["tool"], d["kind"]) for d in res.refused]
        ctx.check(f"{name}: want [('TaskStop', {want_kind!r})], got {kinds} ({res.line})", kinds == [("TaskStop", want_kind)])


@test
def test_the_receipts_words_for_each_case(ctx: Ctx):
    """Ruling 4: the whole receipt (head, facts line, step lines) word for word for a success, a not met run with a
    recovered refusal and a blocking one (notes-R.md quotes these)."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import receipt
    res, _seen = _run(_check_wf(), Scripted(_answers(yes_at=2, facts=lambda n, c: [no("Bash")] if n == 1 else [ran("Bash")] if not c else []), usd=0.01))
    got = [T.head("ship-a-fix", res), T.facts_line(res), *receipt(res)]
    want = ["crew workflow ship-a-fix · ran on the step runner · ran to its end · task: met · verified: self-reported · "
            "a success · $0.0400 -- ship-a-fix: 1 step(s) ran to their end",
            "commands that ran: 1 · refused: 1 (0 blocking, 1 recovered)",
            'step 1 Make it: ran to its end · implementer · 2 round(s), implementer said yes to the check after round 2 '
            '("the tests pass") · task: met, self-reported · commands that ran: 1 · refused: 1 (0 blocking, 1 recovered) · $0.0400',
            "  refused (recovered): round 1, implementer, Bash: nobody could be asked"]
    ctx.check(f"a success with a recovered refusal, got {got}", got == want)
    # 3.6.0.33 O1 (rewritten to the truth: it read "task: not met, self-reported"): the agent that said no had its
    # command refused in that round, so its check could not run; the no is still shown as it was given
    res, _seen = _run(_check_wf(most=1), Scripted(_answers(facts=lambda n, c: [no("Bash", "a rule refuses it")] if not c else [])))
    got = [T.head("ship-a-fix", res), T.facts_line(res), *receipt(res)]
    want = ["crew workflow ship-a-fix · ran on the step runner · ran to its end · task: not known · verified: none (a "
            "check could not run) · not a success · $0.0200 -- ship-a-fix: 1 step(s) ran to their end",
            "commands that ran: 0 · refused: 1 (1 blocking, 0 recovered)",
            'step 1 Make it: ran to its end · implementer · 1 round(s), implementer said no to the check ("the tests '
            'pass") · task: not known, none (its check could not run: 1 command refused) · commands that ran: 0 · '
            'refused: 1 (1 blocking, 0 recovered) · $0.0200',
            "  refused (blocking): round 1, implementer, Bash: a rule refuses it"]
    ctx.check(f"a no given with its command refused: not known, its check could not run, got {got}", got == want)
    ctx.check(f"the exit code is 2, got {T.exit_code(res)}", T.exit_code(res) == 2)


def _two(most: int = 1) -> dict:
    """A step of two side by side (implementer, then tester: the check is asked of the tester, the last)."""
    return _wf([{"name": "Make it", "agents": ["implementer", "tester"], "gets": "the task", "hands": "the diff",
                 "repeat": {"until": "the tests pass", "max": most}}])


def _by(facts: dict, yes: bool = True, models: "dict | None" = None):
    """`facts[(agent, round, is_check)]` -> the facts of that call; the check answers yes or no; `models[agent]`."""
    from halo_harness.crew.runner import Call
    rounds: dict = {}

    def script(name, prompt, n):
        check = prompt.startswith("A check after")
        if not check:
            rounds[name] = rounds.get(name, 0) + 1
        f = list(facts.get((name, rounds.get(name, 1), check)) or [])
        return Call(text=("yes: holds" if yes else "No, the tests could not run") if check else f"{name} did it",
                    facts=f, model=(models or {}).get(name, ""))
    return script


@test
def test_a_check_whose_commands_were_refused_leaves_the_task_not_known(ctx: Ctx):
    """3.6.0.33 O1, the owner: "When required verification cannot run, the task outcome is unknown unless other
    sufficient evidence establishes it. A permission denial alone does not prove the implementation failed." The agent
    that answered a step's check (yes OR no) had a refused command in the round that decided the step, and it stayed
    blocking: the task is `not known`, verified `none`, the record says why (`unchecked`: the agent, its answer, how
    many commands), the answer still shown as given; the run exits 2 (a yes used to give 3, a no read `not met`).
    Wrong builds caught: only a no turned not known; a refused CHANGE turning it (a change is not a check); a refusal
    of ANOTHER agent of the step turning it; a refusal in an earlier round turning it; a recovered refusal turning it;
    a refusal counted in the check call itself missed.
    3.6.0.33 R-M2 with R-S1 (the review's cases A and B, its probe p2), the rule as it now is: not known when BOTH hold:
    (a) the answering agent has a blocking refused command anywhere in the step (any round), and (b) no command of that
    agent that is not read-only ran to its end in the deciding round. Tests that ran, then one refused command: the
    answer stands (met or not met) and the refusal stays blocking (exit 3 for a met). Refused in round 1 and blocking, a
    yes in round 2 with no command run: not known. The count is that agent's blocking refused commands in the step.
    Red on 9c42af84: A read "not known" (exit 2), B read "met" (exit 3)."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import Call, Result
    cases = [  # (name, workflow, facts, yes, outcome, verification, unchecked, exit)
        ("the tester said no, its unittest refused four times", _two(),
         {("tester", 1, False): [no("Bash")] * 4}, False, "not known", "none",
         {"agent": "tester", "answer": "no", "refused": 4}, 2),
        ("the tester said yes, its command refused", _two(), {("tester", 1, False): [no("Bash")]}, True, "not known",
         "none", {"agent": "tester", "answer": "yes", "refused": 1}, 2),
        ("refused in the check call itself", _two(), {("tester", 1, True): [no("PowerShell")]}, True, "not known",
         "none", {"agent": "tester", "answer": "yes", "refused": 1}, 2),
        ("only the OTHER agent's command was refused", _two(), {("implementer", 1, False): [no("Bash")]}, True, "met",
         "self-reported", None, 3),
        ("only a change of the tester was refused", _two(), {("tester", 1, False): [no("Edit")]}, True, "met",
         "self-reported", None, 3),
        ("the refused command recovered by its own later command", _two(),
         {("tester", 1, False): [no("Bash"), ran("Bash")]}, True, "met", "self-reported", None, 0),
        # R-S1 (rewritten to the truth: it read met, exit 3): its round-1 refusal stays blocking, round 2 ran no command
        ("refused in round 1, the deciding round 2 clean", _two(most=2), {("tester", 1, False): [no("Bash")]}, None,
         "not known", "none", {"agent": "tester", "answer": "yes", "refused": 1}, 2),
        ("refused in round 1, the deciding round 2 ran its tests", _two(most=2),
         {("tester", 1, False): [no("Bash")], ("tester", 2, False): [ran("Bash")]}, None, "met", "self-reported", None, 0),
        ("refused twice in round 1 and once in round 2, its yes after round 2", _two(most=2),
         {("tester", 1, False): [no("Bash"), no("Bash")], ("tester", 2, False): [no("Bash")]}, None, "not known", "none",
         {"agent": "tester", "answer": "yes", "refused": 3}, 2),
        # R-M2 (case A): its tests ran to their end in the deciding round, then one command was refused
        ("the tester's tests ran, then one command refused, yes", _two(),
         {("tester", 1, False): [ran("Bash"), no("Bash")]}, True, "met", "self-reported", None, 3),
        ("the tester's tests ran, then one command refused, no", _two(),
         {("tester", 1, False): [ran("Bash"), no("Bash")]}, False, "not met", "self-reported", None, 2),
        ("the tester's tests ran in its check call, a command refused before", _two(),
         {("tester", 1, False): [no("Bash")], ("tester", 1, True): [ran("Bash")]}, True, "met", "self-reported", None, 0),
        ("only a read-only command of the tester ran, then one refused", _two(),
         {("tester", 1, False): [ran("Bash", ro=True), no("Bash")]}, True, "not known", "none",
         {"agent": "tester", "answer": "yes", "refused": 1}, 2),
    ]
    for name, wf, facts, yes, out, ver, why, code in cases:
        if yes is None:  # round 1's check says no, round 2's yes
            seen = {"checks": 0}
            base = _by(facts, True)

            def script(n_, p_, k_, base=base, seen=seen, facts=facts):
                c = base(n_, p_, k_)
                if p_.startswith("A check after"):
                    seen["checks"] += 1
                    c.text = "no: not yet" if seen["checks"] == 1 else "yes: holds"
                return c
        else:
            script = _by(facts, yes)
        res, _seen = _run(wf, Scripted(script))
        s = res.steps[0]
        got = (s["outcome"], s["verification"], s.get("unchecked"), T.exit_code(res))
        ctx.check(f"{name}: want {(out, ver, why, code)}, got {got} ({s.get('stop')})", got == (out, ver, why, code))
        ctx.check(f"{name}: the answer is still shown as it was given, got {s.get('stop')!r}",
                  ("said yes" in s["stop"]) if yes is not False else ("said no" in s["stop"]))
        if why:
            ctx.check(f"{name}: the run's words say its check could not run, never as if checked: {T.words(res)!r}",
                      T.words(res) == "ran to its end · task: not known · verified: none (a check could not run) · "
                                      "not a success"
                      and f"task: not known, none (its check could not run: {why['refused']} "
                          f"command{'s' if why['refused'] != 1 else ''} refused)" in " · ".join(T.step_bits(s)))
    # the review's probe p2, cases A and B, on hand-made facts (the shapes child_facts returns), word for word
    RAN, REF = ran("Bash"), no("Bash")
    for label, rounds, want in (
            ("A tests ran, then one command refused, yes", {1: [("tester", Call(ok=True, facts=[RAN, REF])),
                                                                ("tester", Call(ok=True, text="Yes"))]},
             ("ran to its end · task: met · verified: self-reported · not a success", 3)),
            ("B refused in round 1 (blocking), round 2 yes with no command",
             {1: [("tester", Call(ok=True, facts=[REF])), ("tester", Call(ok=True, text="No"))],
              2: [("tester", Call(ok=True, facts=[])), ("tester", Call(ok=True, text="Yes"))]},
             ("ran to its end · task: not known · verified: none (a check could not run) · not a success", 2))):
        rec = {"n": 1, "name": "s1", "state": "done"}
        T.settle(rec, rounds, "met", True)
        r = Result(state="done")
        r.steps = [rec]
        T.finish(r, [])
        ctx.check(f"{label}: want {want}, got {(T.words(r), T.exit_code(r))}; refused {r.refused}",
                  (T.words(r), T.exit_code(r)) == want and [d["kind"] for d in r.refused] == ["blocking"])
    # R2-S8: case A is a limit a person meets (any command of the answering agent counts, not the check's own): written
    page = " ".join((Path(__file__).resolve().parent.parent / "docs" / "KNOWN-LIMITS.md").read_text(encoding="utf-8").split())
    work = page[page.find("## Workflows and their runs"):page.find("## Studio")]
    ctx.check("the limits page says, under the workflows' limits, that a yes reads met when any command of the answering "
              "agent ran in the deciding round though its test command was refused, listed as blocking, exit 3",
              "**A yes can read `met` when the check's own test command was refused.**" in work
              and "The refusal is listed as blocking, and the run exits 3." in work)
    # 3.6.0.44: the run's how-it-is-known part is a class with no count in it (two real runs of one scenario on
    # 3.6.0.43's tag differed only in "30 commands refused" against "19"); a step's own line keeps its count
    ctx.check(f"the run's words are a class: one check or two, 1 command or 30, the same words; got "
              f"{T.known_words('none', [{'refused': 1}])!r} {T.known_words('none', [{'refused': 3}, {'refused': 27}])!r}",
              T.known_words("none", [{"refused": 1}]) == "none (a check could not run)"
              and T.known_words("none", [{"refused": 3}, {"refused": 27}]) == "none (a check could not run)"
              and T.known_words("none", []) == "none" and T.known_words("self-reported", []) == "self-reported")
    ctx.check(f"a step's own words keep how many commands of its answering agent were refused, got "
              f"{T.step_known('none', {'refused': 1})!r} {T.step_known('none', {'refused': 27})!r}",
              T.step_known("none", {"refused": 1}) == "none (its check could not run: 1 command refused)"
              and T.step_known("none", {"refused": 27}) == "none (its check could not run: 27 commands refused)")


@test
def test_nothing_is_called_recovered_in_a_run_that_did_not_do_its_task(ctx: Ctx):
    """3.6.0.44 (crew/run_truth.py finish, _none_recovered): in a run whose task is not met or not known every refused
    call is listed blocking; "recovered" is said only in a run whose task is met or that has no check. Each step's
    outcome is decided first, by the rule by kind; the listing changes no outcome, no success and no exit code. A real
    run on 3.6.0.43's tag whose two checks could not run listed 45 refused commands blocking and two refused Globs of
    its tester "recovered", because another Glob ran later in the step. Red on that tag: case (a) read
    "refused: 3 (1 blocking, 2 recovered)"."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import Call, Result, receipt
    RAN, REF, GLOB_NO, GLOB_RAN = ran("Bash"), no("Bash"), no("Glob"), ran("Glob")

    def made(steps: list) -> "tuple":
        """Each step = (rounds, verdict): settled by itself, then the run finished; (the run, what finish returned)."""
        r = Result(state="done", line="w: ran")
        for n, (rounds, verdict) in enumerate(steps, 1):
            rec = {"n": n, "name": f"s{n}", "state": "done", "rounds": len(rounds), "cost_usd": 0.0, "agents": [{"name": "tester"}]}
            T.settle(rec, rounds, verdict, True)
            r.steps.append(rec)
        return r, T.finish(r, [])

    # (a) the run's own shape: the tester's command refused (its check could not run), two of its Globs refused and
    # a later Glob of it ran in the step (by kind: recovered)
    a_rounds = {1: [("tester", Call(ok=True, facts=[REF, GLOB_NO, GLOB_NO, GLOB_RAN])), ("tester", Call(ok=True, text="No"))]}
    r, changed = made([(a_rounds, "not met")])
    ctx.check(f"(a) not known, exit 2, every refusal listed blocking, got {T.words(r)!r} {T.exit_code(r)} {T.facts_line(r)!r}",
              T.words(r) == "ran to its end · task: not known · verified: none (a check could not run) · not a success"
              and T.exit_code(r) == 2 and T.facts_line(r) == "commands that ran: 0 · refused: 3 (3 blocking, 0 recovered)"
              and [d["kind"] for d in r.refused] == ["blocking"] * 3)
    ctx.check(f"(a) the step's own line says the same list, and counts the refused commands of the agent that answered "
              f"(1: a Glob is not a command), got {receipt(r)}",
              any("its check could not run: 1 command refused" in ln and "refused: 3 (3 blocking, 0 recovered)" in ln for ln in receipt(r))
              and not any("recovered)" in ln and "0 recovered)" not in ln for ln in receipt(r))
              and not any(ln.startswith("  refused (recovered)") for ln in receipt(r)))
    ctx.check(f"(a) finish hands back the step it changed, for its frame to be sent again, got {[s.get('n') for s in changed]}",
              [s.get("n") for s in changed] == [1])

    # (b) a run whose task is met keeps the rule by kind: a refused Glob after which a Glob ran is recovered, a success
    b_rounds = {1: [("tester", Call(ok=True, facts=[GLOB_NO, GLOB_RAN, RAN])), ("tester", Call(ok=True, text="Yes"))]}
    r, changed = made([(b_rounds, "met")])
    ctx.check(f"(b) met and a success, the refusal still recovered, nothing changed at the end, got {T.words(r)!r} "
              f"{T.facts_line(r)!r} {changed}",
              T.words(r) == "ran to its end · task: met · verified: self-reported · a success" and T.exit_code(r) == 0
              and T.facts_line(r) == "commands that ran: 1 · refused: 1 (0 blocking, 1 recovered)" and changed == [])

    # (c) a run that is not met because of ANOTHER step: the first step stays met, its recovered Glob is listed blocking
    c2 = {1: [("tester", Call(ok=True, facts=[RAN])), ("tester", Call(ok=True, text="No"))]}
    r, changed = made([(b_rounds, "met"), (c2, "not met")])
    ctx.check(f"(c) not met, exit 2; step 1 still met; its refusal listed blocking; got {T.words(r)!r} {T.exit_code(r)} "
              f"{[s['outcome'] for s in r.steps]} {r.refused}",
              T.words(r) == "ran to its end · task: not met · verified: self-reported · not a success" and T.exit_code(r) == 2
              and [s["outcome"] for s in r.steps] == ["met", "not met"] and [d["kind"] for d in r.refused] == ["blocking"]
              and [s.get("n") for s in changed] == [1])

    # (d) the count beside a check that could not run follows the list: round 1 a command refused, then one ran (by
    # kind: recovered); round 2 a command refused and nothing ran, the answer a no
    d_rounds = {1: [("tester", Call(ok=True, facts=[REF, RAN])), ("tester", Call(ok=True, text="No"))],
                2: [("tester", Call(ok=True, facts=[REF])), ("tester", Call(ok=True, text="No"))]}
    rec = {"n": 1, "name": "s1", "state": "done"}
    T.settle(rec, d_rounds, "not met", True)
    before = (dict(rec.get("unchecked") or {}), [d["kind"] for d in rec["refused"]])
    r = Result(state="done")
    r.steps = [rec]
    T.finish(r, [])
    ctx.check(f"(d) decided by kind first (1 blocking of 2, its check could not run), then listed: 2 blocking and the "
              f"step's count 2; got before {before}, after {rec.get('unchecked')} {[d['kind'] for d in rec['refused']]}",
              before == ({"agent": "tester", "answer": "no", "refused": 1}, ["recovered", "blocking"])
              and rec["unchecked"] == {"agent": "tester", "answer": "no", "refused": 2}
              and [d["kind"] for d in rec["refused"]] == ["blocking", "blocking"]
              and "its check could not run: 2 commands refused" in " · ".join(T.step_bits(rec)))

    # (e) the runner sends the changed step's frame again before the end frame (the Try it record takes it by its n)
    def facts(n, check):
        return [] if check else [GLOB_NO, GLOB_RAN, REF]
    res, seen = _run(_check_wf(most=1), Scripted(_answers(facts=facts)))
    steps1 = [d for k, d in seen if k == "step" and d.get("n") == 1 and d.get("refused")]
    kinds = [[x["kind"] for x in d["refused"]] for d in steps1]
    ctx.check(f"(e) a real run of the runner: the step's frame said recovered when it ended, and says blocking again "
              f"before the end frame, got {kinds} then {[k for k, _d in seen][-2:]}; the run's own list {res.refused}",
              len(kinds) == 2 and kinds[0] == ["recovered", "blocking"] and kinds[1] == ["blocking", "blocking"]
              and [k for k, _d in seen][-2:] == ["step", "end"] and all(d["kind"] == "blocking" for d in res.refused))


@test
def test_the_three_parts_in_one_set_of_words_and_the_exit_codes_written_once(ctx: Ctx):
    """3.6.0.33 O2 + O3, the owner: "The feed, receipt, CLI output and exit-code documentation must communicate
    consistent meanings." The receipt's head, the last line `halo workflows run` prints and the end frame (which
    Studio's Feed, Live's row, the Map's box and the Try it record read) carry ONE function's words for (a) a success,
    (b) a run that ran to its end with its check unable to run, (c) a run that failed; none says "failed" for a run
    that ran to its end. The exit codes' meanings are written once (run_truth.EXIT_MEANINGS): workflows_cli.EXIT_CODES
    is made from them and docs/COMMANDS-workflows.md and docs/STUDIO-workflows.md carry each sentence word for word,
    the one for 2 naming a check that could not run."""
    from halo_harness.crew import run_truth as T
    from halo_harness import workflows_cli
    want = {"a": ("ran to its end · task: met · verified: self-reported · a success", 0),
            "b": ("ran to its end · task: not known · verified: none (a check could not run) · not a success", 2),
            "c": ("failed · task: not known · verified: none · not a success", 1)}
    runs = {"a": Scripted(_answers(yes_at=1)),
            "b": Scripted(_answers(yes_at=1, facts=lambda n, c: [no("Bash")] * 4 if not c else [])),
            "c": Scripted(_answers(step_ok=False))}
    for k, fake in runs.items():
        res, seen = _run(_check_wf(most=1), fake)
        end = [d for kind, d in seen if kind == "end"][-1]
        words, code = want[k]
        shown = {"receipt head": T.head("ship-a-fix", res), "last line": T.last_line(res), "end frame": end.get("words")}
        ctx.check(f"({k}) every surface says {words!r}: {shown}",
                  all(words in v for v in shown.values()) and T.last_line(res) == f"{words} · exit {code}"
                  and T.exit_code(res) == code)
        ctx.check(f"({k}) no word 'failed' for a run that ran to its end: {shown}",
                  res.state != "done" or not any("failed" in v for v in shown.values()))
    ctx.check("workflows_cli.EXIT_CODES is run_truth's", workflows_cli.EXIT_CODES == T.EXIT_CODES)
    ctx.check("the meaning of 2 names a check that could not run", "check that could not run" in dict(T.EXIT_MEANINGS)[2])
    root = Path(__file__).resolve().parent.parent
    for page in ("docs/COMMANDS-workflows.md", "docs/STUDIO-workflows.md"):
        text = " ".join((root / page).read_text(encoding="utf-8").split())
        miss = [c for c, m in T.EXIT_MEANINGS if f"**{c}** {m}" not in text]
        ctx.check(f"{page} carries each exit code's sentence word for word, missing {miss}", not miss)


@test
def test_the_record_names_who_answered_each_check_and_on_which_model(ctx: Ctx):
    """3.6.0.33 O4, the owner: "Keep same-model agent review distinct from independent mechanical verification. A
    second agent using the same model is a separate assessment, not necessarily independent evidence." Each step's
    record holds the agent that answered its check and the model it ran on, the run the set of its agents' models; the
    receipt says in one plain line when they all ran on one model; the answer's word stays `self-reported`; nothing
    calls it independent, verified by another, or mechanical. Wrong builds caught: the model left out; the line on a
    run of two models; a new kind of verification made."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import receipt
    one = {"implementer": "or:x/one", "tester": "or:x/one"}
    res, seen = _run(_two(), Scripted(_by({}, True, one)))
    s = res.steps[0]
    ctx.check(f"the step names the tester on its model, the run its one model: {s.get('checked_by')} {res.models}",
              s.get("checked_by") == {"agent": "tester", "model": "or:x/one"} and res.models == ["or:x/one"]
              and [d for k, d in seen if k == "end"][-1].get("models") == ["or:x/one"])
    line = T.models_line(res)
    ctx.check(f"one plain line: every agent ran on one model, each check an assessment, not independent evidence: {line!r}",
              line == "every agent of this run ran on or:x/one: each check's answer is an assessment by an agent on "
                      "that model, not independent evidence")
    ctx.check(f"the step line names who answered and on which model: {receipt(res)}",
              "its check answered by tester on or:x/one" in receipt(res)[0] and "task: met, self-reported" in receipt(res)[0])
    ctx.check("the answer's word stays self-reported; no new kind", s["verification"] == "self-reported"
              and T.VERIFICATIONS == ("self-reported", "separate execution", "cross-model", "mechanical", "human", "none"))
    res, _seen = _run(_two(), Scripted(_by({}, True, {"implementer": "or:x/one", "tester": "or:x/two"})))
    ctx.check(f"two models, a check answered: one plain line names its answer an assessment by the agent that gave it, "
              f"on its model; both kept: {res.models} {T.models_line(res)!r}",
              res.models == ["or:x/one", "or:x/two"] and T.models_line(res) == TWO_MODELS + "(step 1: tester on or:x/two)")
    said = " ".join([T.head("w", res), T.facts_line(res), *receipt(res), T.models_line(res)]).lower()
    ctx.check(f"nothing printed calls the answer independent, verified by another or mechanical: {said[:300]}",
              not any(w in said for w in ("independent", "verified by", "mechanical")))


TWO_MODELS = "the agents of this run ran on 2 models: each check's answer is an assessment by the agent that gave it "
ONE_MODEL = ("every agent of this run ran on or:x/one: each check's answer is an assessment by an agent on that model, "
             "not independent evidence")


@test
def test_each_answered_check_is_named_an_assessment_and_a_checker_of_its_own_or_its_models_work_is_said(ctx: Ctx):
    """3.6.0.43 (the gate on 3.6.0.42: a receipt named a check's answer an assessment only when one model ran the
    whole run): on more than one model, a check answered yes or no (also one whose check could not run: the answer was
    given) is named in one plain line, an assessment by the agent that gave it on the model its step line names, each
    such step in it (red on 9e494e48: no line); no check answered, no line (a guard). A step's line says, after who
    answered its check on which model, that the agent checked its own work when it did the step's work itself, and that
    it ran on the same model as the step's agents whose work it checked (red on 9e494e48: neither said); a checker on
    another model and not of the step: neither (a guard); a check not answered yes or no (its call failed, or its reply
    was neither): neither (a guard: there is no answer to say it of). The one-model line stays word for word (a guard).
    Nothing printed calls an answer independent, verified by another or mechanical."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import Call, receipt
    said: list = []

    def run(wf, script):
        res, _seen = _run(wf, Scripted(script))
        said.extend([*receipt(res), T.models_line(res)])
        return res, receipt(res)[0]
    two = {"implementer": "or:x/one", "tester": "or:x/two"}
    by_tester = _wf([{"name": "Make it", "agents": ["implementer"], "gets": "the task", "hands": "the diff",
                      "repeat": {"until": "the tests pass", "max": 1, "by": "tester"}}])
    three = _wf([{"name": "Make it", "agents": ["implementer", "my-reviewer", "tester"], "gets": "the task",
                  "hands": "the diff", "repeat": {"until": "the tests pass", "max": 1}}])
    # the step lines
    for label, wf, models, words in (
            ("a checker that is the builder", _check_wf(most=1), {"implementer": "or:x/one"},
             " · its check answered by implementer on or:x/one · implementer checked its own work · task: met"),
            ("a checker on the builder's model", by_tester, {"implementer": "or:x/one", "tester": "or:x/one"},
             " · its check answered by tester on or:x/one · tester ran on the same model as implementer, whose work it "
             "checked · task: met"),
            ("a checker that did its part, on the model of the two others", three,
             {"implementer": "or:x/one", "my-reviewer": "or:x/one", "tester": "or:x/one"},
             " · its check answered by tester on or:x/one · tester checked its own work and ran on the same model as "
             "implementer and my-reviewer, whose work it checked · task: met"),
            ("a checker that did its part, the other on another model", _two(), two,
             " · its check answered by tester on or:x/two · tester checked its own work · task: met")):
        res, line = run(wf, _by({}, True, models))
        ctx.check(f"{label}: its step line says so, got {line!r}", words in line)
    res, line = run(by_tester, _by({}, True, two))
    ctx.check(f"a checker on another model, not of the step: neither said (a guard), got {line!r}",
              " · its check answered by tester on or:x/two · task: met" in line)
    res, _line = run(by_tester, _by({}, True, {"implementer": "or:x/one", "tester": "or:x/one"}))
    ctx.check(f"one model: its line word for word (a guard): {T.models_line(res)!r}", T.models_line(res) == ONE_MODEL)
    # the run's line on two models
    res, _line = run(_two(), _by({}, False, two))
    ctx.check(f"a no is named too: {T.models_line(res)!r}", res.steps[0]["outcome"] == "not met"
              and T.models_line(res) == TWO_MODELS + "(step 1: tester on or:x/two)")
    res, line = run(_two(), _by({("tester", 1, True): [no("Bash")]}, True, two))
    ctx.check(f"a yes whose check could not run is named (the answer was given), its step line too: "
              f"{res.steps[0].get('unchecked')} {T.models_line(res)!r} {line!r}",
              res.steps[0]["outcome"] == "not known" and res.steps[0].get("unchecked")
              and T.models_line(res) == TWO_MODELS + "(step 1: tester on or:x/two)"
              and " · its check answered by tester on or:x/two · tester checked its own work · task: not known" in line)
    both = _wf([{"name": "Make it", "agents": ["implementer", "tester"], "gets": "the task", "hands": "the diff",
                 "repeat": {"until": "the tests pass", "max": 1}},
                {"name": "Read it", "agents": ["reader"], "gets": "the diff", "repeat": {"until": "it reads well", "max": 1}}])
    res, _line = run(both, _by({}, True, {**two, "reader": "or:x/one"}))
    ctx.check(f"each answered check named, in step order: {T.models_line(res)!r}",
              T.models_line(res) == TWO_MODELS + "(step 1: tester on or:x/two; step 2: reader on or:x/one)")

    def unanswered(reply):
        def script(name, prompt, n):
            if prompt.startswith("A check after"):
                return (Call(ok=False, error="the model did not answer", model=two[name]) if reply is None
                        else Call(text=reply, model=two[name]))
            return Call(text=f"{name} did it", model=two[name])
        return script
    for label, wf, script in (("its check call failed", _two(), unanswered(None)),
                              ("its answer is not a yes or a no", _two(), unanswered("maybe, it depends")),
                              ("no check", _wf([{"name": "Make it", "agents": ["implementer", "tester"]}]), _by({}, True, two))):
        res, line = run(wf, script)
        ctx.check(f"two models, {label}: no check answered, no line, and its step line says nothing of whose work it "
                  f"checked (a guard): {res.steps[0]['outcome']} {res.models} {T.models_line(res)!r} {line!r}",
                  res.steps[0]["outcome"] in ("not known", "no check") and res.models == ["or:x/one", "or:x/two"]
                  and T.models_line(res) == "" and "its own work" not in line and "same model" not in line)
    text = " ".join(said).lower()
    ctx.check(f"nothing printed calls an answer independent, verified by another or mechanical: {text[:300]}",
              not any(w in text.replace(ONE_MODEL.lower(), "") for w in ("independent", "verified by", "mechanical")))


@test
def test_a_checks_answer_is_a_no_only_when_it_says_no(ctx: Ctx):
    """Found by a real run: a tester answered its check with words like "No failures. All 3 tests passed." and the
    run said "tester said no to the check": the reader took the first word. A first word "no" counts only when it
    stands alone (the end, or punctuation after it); "yes" as the first word is a yes; anything else is neither, the
    step's task is NOT KNOWN (never a quiet no), and the line shows the answer's first words. Wrong builds caught:
    the first word alone decides; an unreadable answer counted as no, or as yes."""
    from halo_harness.crew import runner_text as RT
    from halo_harness.crew.runner import Call
    for text, want in (("Yes. The tests pass.", "yes"), ("yes: holds", "yes"), ("Yes - all 3 tests passed", "yes"),
                       ("Yes the reproduction passes", "yes"), ("**Yes**, by running it", "yes"),
                       ("No. The second test fails.", "no"), ("no: not yet", "no"), ("No, test_report fails", "no"),
                       ("No", "no"), ("No\nbecause the file is missing", "no"), ("**No.** It still raises", "no"),
                       ("No failures. All 3 tests passed.", ""), ("No problems found.", ""), ("No issues: 3 tests ran", ""),
                       ("All 3 tests passed.", ""), ("", ""), ("Maybe", "")):
        ctx.check(f"{text!r} is read as {want or 'neither'}, got {RT.answer(text)!r}", RT.answer(text) == want)
    ctx.check("said_yes agrees with answer", RT.said_yes("Yes.") and not RT.said_yes("No failures.") and not RT.said_yes("No."))

    def script(reply):
        return lambda name, prompt, n: Call(text=reply if prompt.startswith("A check after") else f"{name} did it")
    res, _seen = _run(_check_wf(most=1), Scripted(script("No failures. All 3 tests passed.")))
    stop = res.steps[0]["stop"]
    ctx.check(f"an answer that is neither: the task is not known, not a quiet no, got {res.outcome} / {stop!r}",
              res.outcome == "not known" and "is not a yes or a no" in stop and "No failures" in stop
              and "said no" not in stop and not res.success)
    res, _seen = _run(_check_wf(most=1), Scripted(script("No. The second test fails.")))
    ctx.check(f"a plain no: not met, got {res.outcome} / {res.steps[0]['stop']!r}",
              res.outcome == "not met" and "said no to the check" in res.steps[0]["stop"])
    res, _seen = _run(_check_wf(most=1), Scripted(script("Yes - all 3 tests passed")))
    ctx.check(f"a yes: met, got {res.outcome}", res.outcome == "met" and res.success)
    res, _seen = _run(_check_wf(most=3), Scripted(script("No failures. All 3 tests passed.")))
    ctx.check(f"neither, three rounds: asked three times, then not known, got {res.steps[0]['rounds']} {res.outcome} "
              f"{res.steps[0]['stop']!r}", res.steps[0]["rounds"] == 3 and res.outcome == "not known"
              and "at most 3 times" in res.steps[0]["stop"] and "is not a yes or a no" in res.steps[0]["stop"])


@test
def test_the_runs_how_it_is_known_follows_its_outcome(ctx: Ctx):
    """3.6.0.33 R-S2 (the review's case C, its probe p2): the run's "how that is known" follows the run's outcome: `none`
    when it is not known or has no check, `self-reported` only when it is met or not met; "(a check could not run)"
    (3.6.0.44: no count; before, "its check could not run: N commands refused") stays beside `none` when that is why.
    The receipt's head and the last line say it. Red on 9c42af84: case C read "verified: self-reported (its check
    could not run: 1 command refused)"."""
    from halo_harness.crew import run_truth as T
    from halo_harness.crew.runner import Call, Result
    RAN, REF = ran("Bash"), no("Bash")
    recs = []
    for n, facts in ((1, [REF]), (2, [RAN])):  # step 1: its check could not run; step 2: met by its tester's own word
        rec = {"n": n, "name": f"s{n}", "state": "done"}
        T.settle(rec, {1: [("tester", Call(ok=True, facts=facts)), ("tester", Call(ok=True, text="Yes"))]}, "met", True)
        recs.append(rec)
    r = Result(state="done", line="w: 2 step(s) ran to their end")
    r.steps = recs
    T.finish(r, [])
    want = "ran to its end · task: not known · verified: none (a check could not run) · not a success"
    shown = {"words": T.words(r), "head": T.head("w", r), "last line": T.last_line(r)}
    ctx.check(f"C step 1 unchecked + step 2 met: verification none, got {r.verification!r}; {shown}",
              r.outcome == "not known" and r.verification == "none" and T.last_line(r) == f"{want} · exit 2"
              and f" · {want} · " in T.head("w", r) and "self-reported" not in T.head("w", r))
    for name, steps, out, ver in (("met", ["met"], "met", "self-reported"), ("not met", ["met", "not met"], "not met", "self-reported"),
                                  ("not known", ["met", "not known"], "not known", "none"),
                                  ("no check", ["no check"], "no check", "none")):
        r = Result(state="done")
        r.steps = [{"n": i, "outcome": o, "verification": "self-reported" if o in ("met", "not met") else "none",
                    "commands": 0, "consented": 0, "refused": []} for i, o in enumerate(steps, 1)]
        T.finish(r, [])
        ctx.check(f"{name}: verified {ver}, got {(r.outcome, r.verification)}", (r.outcome, r.verification) == (out, ver))


@test
def test_a_usage_error_of_run_or_try_exits_1(ctx: Ctx):
    """3.6.0.33 R-S4 (the review's probe p5): a usage error of `halo workflows run` or `try` (no request) could not
    start, so it exits 1 (the written meaning of 1), never 2; `--help` still exits 0. Halo's own start-up exits 2 before
    the command is reached: that one sentence is under the four meanings in EXIT_CODES (`--help`'s epilog) and on both
    docs pages. Red on 9c42af84: exit 2."""
    import contextlib
    import io
    from halo_harness import workflows_cli
    from halo_harness.crew import run_truth as T
    for argv, want in ((["run", "some-workflow"], 1), (["try", "some-workflow"], 1), (["run"], 1),
                       (["run", "--help"], 0), (["try", "--help"], 0)):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = workflows_cli.cmd_workflows(argv)
        ctx.check(f"halo workflows {' '.join(argv)}: exit {want}, got {rc} ({err.getvalue().strip()[-120:]!r})", rc == want)
    ctx.check("--help's epilog carries the sentence on Halo's own start-up", T.EXIT_BEFORE in workflows_cli.EXIT_CODES
              and "2" in T.EXIT_BEFORE and "no run" in T.EXIT_BEFORE)
    root = Path(__file__).resolve().parent.parent
    for page in ("docs/COMMANDS-workflows.md", "docs/STUDIO-workflows.md"):
        text = " ".join((root / page).read_text(encoding="utf-8").split())
        ctx.check(f"{page} carries it word for word", T.EXIT_BEFORE in text)


@test
def test_a_cost_cap_is_not_a_persons_stop(ctx: Ctx):
    """3.6.0.33 R-M1 (the review's probe p1): the cap's watcher (crew/runner_session.py `_watch`) cuts a call through the
    shared `abort` (every foreground child shares its parent's); the backend remembers that ITS watcher cut it, so
    `stopped()` is false for that cut and the run ends by the path it took on 3.6.0.32 ("... failed: stopped at the cap:
    its cost passed the $... left"). A person's stop that arrives while the cap also trips is a stop. The watcher itself
    runs here, with a shared Event and a cost over the share. Red on 9c42af84: "stopped by you during step 1"."""
    from types import SimpleNamespace
    from halo_harness.agent import agent_registry
    from halo_harness.crew import run_truth as T, runner, runner_session
    saved = (runner_session.WATCH_S, agent_registry.tree_for)
    costs = {"implementer": 5.0, "tester": 0.0}  # the implementer's cost passed what is left; the tester's did not

    class Rows:
        def row(self, aid):
            return {"cost_usd": costs.get(aid, 0.0), "model": "stand-in"}

    def spawn_for(parent, person_stops: bool):
        def spawn(runtime, tool_id, tool_input, tool_name, on_child):
            child = SimpleNamespace(agent_id=tool_input["subagent_type"], abort=parent.abort, log=None, permission_denials=[])
            on_child(child)
            if person_stops:  # the person's Stop, as the cost passes the cap: the watcher wakes to both
                parent.abort.set()
                time.sleep(runner_session.WATCH_S * 6)
            t0 = time.time()
            while not child.abort.is_set() and time.time() - t0 < 60:  # the model call is cut by the abort
                time.sleep(0.01)
            return [], SimpleNamespace(content="interrupted", is_error=True)
        return spawn

    try:
        runner_session.WATCH_S = 0.05
        agent_registry.tree_for = lambda session: Rows()
        for name, agents, person, state, said in (
                ("the cap alone", ["implementer"], False, "failed",
                 "step 1 (Do it): implementer failed: stopped at the cap: its cost passed the $1.0000 left"),
                ("the cap of one of two side by side (both share the abort)", ["implementer", "tester"], False, "failed",
                 "stopped at the cap: its cost passed the $0.5000 left"),
                ("the same with the capped agent listed second (R2-S7)", ["tester", "implementer"], False, "failed",
                 "step 1 (Do it): implementer failed: stopped at the cap: its cost passed the $0.5000 left"),
                ("a person's stop while the cap also trips", ["implementer"], True, "stopped", "stopped by you during step 1")):
            parent = SimpleNamespace(abort=threading.Event())
            backend = runner_session.SessionBackend(SimpleNamespace(parent=parent, agents={}), "t", "capwf",
                                                    spawn=spawn_for(parent, person))
            backend.session_left = lambda: None
            wf = _wf([{"name": "Do it", "agents": agents, "gets": "the task", "hands": "what it did"}], max_usd=1.0)
            res = runner.run(wf, "x", resolve=AGENTS.get, backend=backend)
            ctx.check(f"{name}: {state}, {said!r}; got {res.state} {res.line!r} ({T.words(res)})",
                      res.state == state and said in res.line and (state == "stopped") == ("stopped by you" in T.words(res))
                      and T.exit_code(res) == 1)
    finally:
        runner_session.WATCH_S, agent_registry.tree_for = saved


class HoldFake(Fake):
    """P11: a backend that can be asked at a hold (`ask`), and answers `said` there; `held` = (step, name, calls so far)."""

    def __init__(self, said: str = "go", ask: bool = True, **kw):
        super().__init__(**kw)
        self.said, self.ask, self.held = said, ask, []

    def can_ask(self):
        return self.ask

    def hold(self, i, step):
        self.held.append((i, step.get("name"), len(self.calls)))
        return self.said


def _two_steps(when=None) -> dict:
    second = {"name": "Check it", "agents": ["tester"], "gets": "the diff", "hands": "problems", **({"when": when} if when else {})}
    return _wf([{"name": "Make the change", "agents": ["implementer"], "gets": "the task", "hands": "the diff"}, second])


def _held_run(fake, hold: int = 2, wf=None):
    from halo_harness.crew import runner
    seen: list = []
    res = runner.run(wf or _two_steps(), "fix the discount", resolve=AGENTS.get, backend=fake, hold=hold,
                     emit=lambda k, d: seen.append((k, d)))
    return res, seen


@test
def test_a_hold_before_step_2_waits_and_go_stop_or_nobody_decides(ctx: Ctx):
    """P11 (3.6.0.37): a hold is given when a run starts (never stored in the file). Before the held step runs the runner
    asks `backend.hold(i, step)`: "go" runs it after the answer (a `step` frame with state `waiting` and the waiting words
    comes first); "stop" ends the run as stopped, the step never run; a run given a hold with no one to ask does not
    start (failed, exit 1, no call); a step its "When it runs" skips holds nothing; step 1 cannot hold. Red on
    v3.6.0.36: run() takes no hold."""
    from halo_harness.crew import run_truth as T, runner_hold as H
    ctx.check("the words, pinned", (H.WAITING, H.QUESTION, H.STOPPED, H.NOBODY, H.NO_ONE) == (
        "waiting for you before step {i} ({name})", "Step {i} ({name}) waits for you. Go on? [y/N] ",
        "stopped while waiting before step {i} ({name})",
        "step {i} ({name}) waits for you, and this run has no one to ask (no terminal)",
        "step {i} ({name}) waits for you, and this run has no one to ask"))
    f = HoldFake("go")
    res, seen = _held_run(f)
    ctx.check(f"go: asked once before step 2, after step 1's one call; both steps ran; a success, got {f.held} "
              f"{[n for n, _p in f.calls]} {res.state} {res.line!r}",
              f.held == [(2, "Check it", 1)] and [n for n, _p in f.calls] == ["implementer", "tester"]
              and res.state == "done" and T.exit_code(res) == 0)
    frames = [(k, d.get("n"), d.get("state"), d.get("line")) for k, d in seen if k == "step"]
    wait = ("step", 2, "waiting", "waiting for you before step 2 (Check it)")
    ctx.check(f"go: the frames hold the waiting row, after step 1 ended and before step 2 runs, got {frames}",
              wait in frames and frames.index(wait) == frames.index(("step", 1, "done", None)) + 1
              and frames[frames.index(wait) + 1][:3] == ("step", 2, "running"))
    f = HoldFake("stop")
    res, _seen = _held_run(f)
    ctx.check(f"stop: stopped, the step never ran, nothing spent on it, exit 1, got {res.state} {res.line!r} "
              f"{[n for n, _p in f.calls]} {res.steps[-1]}",
              res.state == "stopped" and res.line == "stopped while waiting before step 2 (Check it)"
              and [n for n, _p in f.calls] == ["implementer"] and res.steps[1]["state"] == "stopped"
              and res.steps[1]["cost_usd"] == 0 and T.exit_code(res) == 1)
    did_not = "ship-a-fix did not start: step 2 (Check it) waits for you, and this run has no one to ask (no terminal)"
    for name, fake in (("no one to ask", HoldFake("go", ask=False)), ("a backend that cannot hold (another door's)", Fake())):
        res, seen = _held_run(fake)
        ctx.check(f"{name}: the run did not start, failed, exit 1, no call, nothing spent, got {res.state} {res.line!r} "
                  f"{fake.calls}", res.state == "failed" and res.line == did_not and fake.calls == []
                  and res.cost_usd == 0 and T.exit_code(res) == 1 and getattr(fake, "held", []) == []
                  and [k for k, _d in seen] == ["end"])
    f = HoldFake("nobody")
    res, _seen = _held_run(f)
    # Rewritten to the truth (second pass, judge D-4a): "nobody" at the step itself comes from Studio's row (on_row finds
    # no row) or a backend fault, never from a missing terminal (that run does not start, above): no "(no terminal)".
    ctx.check(f"nobody at the step itself: the hold is never passed; failed, and no '(no terminal)', got {res.state} {res.line!r}",
              res.state == "failed" and res.line == "step 2 (Check it) waits for you, and this run has no one to ask"
              and [n for n, _p in f.calls] == ["implementer"] and T.exit_code(res) == 1)
    for n, why in ((1, "step 1 cannot hold: a hold is before one of steps 2 to 2"),
                   (3, "there is no step 3: a hold is before one of steps 2 to 2")):
        f = HoldFake("go")
        res, _seen = _held_run(f, hold=n)
        ctx.check(f"a hold before step {n}: did not start, got {res.state} {res.line!r}",
                  res.state == "failed" and res.line == f"ship-a-fix did not start: {why}" and f.calls == [] and f.held == [])
    f = HoldFake("stop")
    res, _seen = _held_run(f, wf=_two_steps(when={"says": ["deploy"]}))
    ctx.check(f"a step its When skips holds nothing, got {f.held} {res.state}", f.held == [] and res.state == "done")
    f = HoldFake("stop")
    res, _seen = _held_run(f, hold=0)
    ctx.check(f"no hold given: nothing is asked, got {f.held} {res.state}", f.held == [] and res.state == "done")


@test
def test_studios_hold_is_the_runs_row_waiting_for_resume_or_a_stop(ctx: Ctx):
    """P11 C11-4/C11-6: in Studio's Run it the backend holds on the run's own row in the agent tree: a pause on that row's
    key (so the Resume beside Stop is the control that goes on), the row paused with the waiting words in its `square`.
    Resume goes on; a Stop on the row, the session's stop, or Studio closing (the session's shutdown) stop it. Then the
    row is as before (no pause left on it). A backend with no way to ask answers nobody."""
    from types import SimpleNamespace
    from halo_harness.agent.agent_registry import tree_for
    from halo_harness.crew import runner_hold as H, runner_session
    from halo_harness.workflows import receipts
    words = "waiting for you before step 2 (Check it)"
    for how, want in (("resume", "go"), ("a stop on the row", "stop"), ("the session's stop", "stop"),
                      ("Studio closing", "stop")):
        session = SimpleNamespace(abort=threading.Event(), session_id="s-hold")
        key = receipts.node(session, "ship-a-fix", "steps", state="running", does="x")
        tree = tree_for(session)
        backend = runner_session.SessionBackend(SimpleNamespace(parent=session, agents={}), "t", "ship-a-fix", node=key,
                                                ask=H.ROW)
        got: dict = {}
        t = threading.Thread(target=lambda: got.setdefault("a", backend.hold(2, {"name": "Check it"})), daemon=True)
        t.start()
        t0 = time.time()
        while (tree.row(key) or {}).get("state") != "paused" and time.time() - t0 < 20:
            time.sleep(0.02)
        row = dict(tree.row(key) or {})
        ctx.check(f"{how}: the row waits, paused, its words in square.hold, a pause set on it, got {row}",
                  row.get("state") == "paused" and (row.get("square") or {}).get("hold") == words and row.get("pause_set") is True
                  and backend.can_ask())
        if how == "resume":
            tree.controls.resume(key)
        elif how == "a stop on the row":
            tree.controls.stop(key, "stopped from Studio", "Studio")
        elif how == "the session's stop":
            session.abort.set()
        else:
            tree.controls.begin_shutdown("Studio is stopping", "Studio")
        t.join(20)
        row = dict(tree.row(key) or {})
        ctx.check(f"{how}: {want}, the row as before, got {got} {row}", got.get("a") == want and row.get("state") == "running"
                  and "hold" not in (row.get("square") or {}) and not row.get("pause_set") and not t.is_alive())
    plain = runner_session.SessionBackend(SimpleNamespace(parent=SimpleNamespace(abort=threading.Event()), agents={}), "t", "x")
    ctx.check("a backend given no way to ask: can_ask false, hold answers nobody",
              plain.can_ask() is False and plain.hold(2, {"name": "Check it"}) == "nobody")
    lost = SimpleNamespace(abort=threading.Event(), session_id="s-hold-lost")
    gone = runner_session.SessionBackend(SimpleNamespace(parent=lost, agents={}), "t", "ship-a-fix", node="no-such-row", ask=H.ROW)
    ctx.check("Studio's run whose row is not found: it can ask, the hold answers nobody (the runner's line has no '(no "
              "terminal)', above)", gone.can_ask() is True and gone.hold(2, {"name": "Check it"}) == "nobody")


@test
def test_a_stop_on_a_running_runs_row_stops_it_at_its_next_step(ctx: Ctx):
    """3.6.0.40: Studio's Stop for a running workflow run ("Stop bug-fix at its next step?", in the Feed, Live and the
    Map's drawer) sends the run's own row a stop (agents/<id>/command stop -> the tree's controls.stop). The stop was
    written on the row, and main's lane said the run was stopped, but the step runner read only the session's stop:
    the run went on to its end. The runner now reads the row's stop (and Studio closing) between its calls as it reads
    the session's: the run ends as stopped by you, with no further step. The calls then running end as they would (the
    row's stop never cuts them). Red on 3.6.0.39: backend.stopped() stayed false and step 2 ran."""
    from types import SimpleNamespace
    from halo_harness.agent.agent_registry import tree_for
    from halo_harness.crew import runner_hold as H, runner_session
    from halo_harness.workflows import receipts
    for how in ("a stop on the run's row", "Studio closing"):
        session = SimpleNamespace(abort=threading.Event(), session_id=f"s-row-stop-{how[:6]}")
        key = receipts.node(session, "ship-a-fix", "steps", state="running", does="x")
        tree = tree_for(session)
        backend = runner_session.SessionBackend(SimpleNamespace(parent=session, agents={}), "t", "ship-a-fix", node=key,
                                                ask=H.ROW)
        ctx.check(f"{how}: a run under way is not stopped, got {backend.stopped()}", backend.stopped() is False)
        if how == "Studio closing":
            tree.controls.begin_shutdown("Studio is stopping", "Studio")
        else:
            tree.controls.stop(key, "stopped from Studio", "Studio")
        ctx.check(f"{how}: the runner reads it as a stop, got {backend.stopped()}", backend.stopped() is True)
        ctx.check(f"{how}: the session's own stop is not set by it (the calls running are not cut), got "
                  f"{session.abort.is_set()}", session.abort.is_set() is False)
    other = SimpleNamespace(abort=threading.Event(), session_id="s-row-stop-other")
    mine = receipts.node(other, "ship-a-fix", "steps", state="running", does="x")
    theirs = receipts.node(other, "idea-check", "steps", state="running", does="y")
    tree_for(other).controls.stop(theirs, "stopped from Studio", "Studio")
    b2 = runner_session.SessionBackend(SimpleNamespace(parent=other, agents={}), "t", "ship-a-fix", node=mine)
    ctx.check(f"a stop on another run's row leaves this run going, got {b2.stopped()}", b2.stopped() is False)
    bare = runner_session.SessionBackend(SimpleNamespace(parent=SimpleNamespace(abort=threading.Event()), agents={}), "t", "x")
    ctx.check(f"a run with no row of its own (another door): only the session's stop, got {bare.stopped()}",
              bare.stopped() is False)
    # the runner itself: a row stop pressed while step 1's call runs ends the run there, as stopped by you
    from halo_harness.crew import runner
    session = SimpleNamespace(abort=threading.Event(), session_id="s-row-stop-run")
    key = receipts.node(session, "ship-a-fix", "steps", state="running", does="x")
    tree = tree_for(session)
    backend = runner_session.SessionBackend(SimpleNamespace(parent=session, agents={}), "t", "ship-a-fix", node=key)
    backend.session_left = lambda: None
    calls: list = []

    def agent(raw, prompt, *, step, limit_usd=None):
        calls.append((str(raw.get("name")), step))
        if step == 1:
            tree.controls.stop(key, "stopped from Studio", "Studio")  # pressed while step 1's call runs
        return runner.Call(text="implementer changed basket.py", cost_usd=0.0)

    backend.agent = agent
    res = runner.run(_two_steps(), "fix the discount", resolve=AGENTS.get, backend=backend)
    ctx.check(f"the run ends after step 1, stopped by you, step 2 never asked, got {res.state} {res.line!r} {calls}",
              res.state == "stopped" and res.line == "stopped by you during step 1" and [s for _n, s in calls] == [1])


@test
def test_a_runs_node_keeps_its_end_time(ctx: Ctx):
    """3.6.0.40: a workflow run's own node (the row Live and Agents draw for the run) keeps the time it ended (`ended`),
    as a helper's row does, so a page that did not see the run end still knows how long it ran. Red on 3.6.0.39: the
    node's end never set it, so on a page opened after the run (Agents -> 4 · Live) the run's group read "0 s" while
    Session's drawer, which had seen the end, read the run's real time."""
    from types import SimpleNamespace
    from halo_harness.agent.agent_registry import tree_for
    from halo_harness.workflows import receipts
    session = SimpleNamespace(abort=threading.Event(), session_id="s-ended")
    key = receipts.node(session, "ship-a-fix", "steps", state="running", does="x")
    tree = tree_for(session)
    ctx.check(f"a run under way has no end time yet, got {(tree.row(key) or {}).get('ended')!r}",
              (tree.row(key) or {}).get("ended") is None)
    t0 = time.time()
    receipts.node(session, "ship-a-fix", "steps", state="failed", key=key, does="x",
                  end={"end": "ran to its end · task: not met · verified: self-reported · not a success",
                       "life": "done", "success": False})
    ended = (tree.row(key) or {}).get("ended")
    ctx.check(f"its end keeps the time it ended, got {ended!r} (the end came after {t0})",
              isinstance(ended, float) and t0 <= ended <= time.time())


@test
def test_the_terminals_question_only_y_goes_on(ctx: Ctx):
    """P11: `halo workflows run --hold-before N` on a terminal asks the question; only y goes on; anything else, an end
    of input, or a stop pressed while it waits (the session's abort) is a stop."""
    from halo_harness.crew import runner_hold as H
    for typed, want in (("y", "go"), ("Y", "go"), (" y ", "go"), ("", "stop"), ("n", "stop"), ("yes", "stop")):
        asked: list = []
        got = H.on_terminal(2, {"name": "Check it"}, threading.Event(), read=lambda q, t=typed: (asked.append(q), t)[1])
        ctx.check(f"{typed!r}: {want}, asked the question, got {got} {asked}",
                  got == want and asked == ["Step 2 (Check it) waits for you. Go on? [y/N] "])

    def eof(q):
        raise EOFError

    ctx.check("an end of input: stop", H.on_terminal(2, {"name": "Check it"}, threading.Event(), read=eof) == "stop")
    abort, held = threading.Event(), threading.Event()
    threading.Timer(0.2, abort.set).start()
    t0 = time.time()
    got = H.on_terminal(2, {"name": "Check it"}, abort, read=lambda q: (held.wait(30), "y")[1])
    held.set()
    ctx.check(f"a stop while it waits: stop at once, never the late y, got {got} in {time.time() - t0:.1f} s",
              got == "stop" and time.time() - t0 < 20)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
