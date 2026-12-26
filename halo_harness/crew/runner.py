"""halo_harness.crew.runner -- the step runner: a workflow/1 file run step by step (Halo 3.6.0.0 R2; docs/STUDIO-workflows.md).

    run(wf, request, *, resolve, backend, files=(), emit=None) -> Result

A workflow is steps in order. Each step's agents run at the same time; what each hands back, under its name, is the
step's hand-on text, and the next step gets it together with its own "Gets" words. A step's "When it runs" decides
whether it runs at all (crew/runner_when.py: always / only when the task needs X / only when the task says X / only
when I ask). "Repeat until": after the step, ONE yes/no call against the until text by the agent its `by` names, else by
the step's last agent (P8, 3.6.0.37); no runs the step again with what it handed on and what that agent said, at most
`max` times (default 3, never more than CEILING). Nothing loops past
that: a check that never says yes ends the step at `max` rounds and the receipt says so.

Every model call goes through `backend` (crew/runner_session.py spawns each agent as a child through agent/subagent.py
with the spec crew/spec.py builds; tests pass a fake). Before every call the run checks the money: the workflow's own
`max_usd` (when set) and the session's cap (`backend.session_left()`, None when it has none); either reached stops the
run with one plain line and what was done so far. A step naming an agent that does not exist, or one whose file has a
problem, stops the run BEFORE any model call with the problem line.

`emit(kind, data)` hears the run as it goes: start, step, agent, check, end (the Try it record and Studio's `crew`
frames are made from these).
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable, Optional

from halo_harness.crew import run_truth as truth
from halo_harness.crew import runner_hold as H
from halo_harness.crew import runner_text as T
from halo_harness.crew.formats import agent_problems, checker_of, step_agents, workflow_problems
from halo_harness.crew.runner_when import decide

CEILING = 10
DEFAULT_MAX = 3


@dataclass
class Call:
    """One agent's turn as the backend reports it."""
    text: str = ""
    cost_usd: float = 0.0
    ok: bool = True
    error: str = ""
    seconds: float = 0.0
    used: dict = field(default_factory=dict)
    facts: list = field(default_factory=list)   # R: [{kind, tool, ran, why}] read from the child's own record (run_truth)
    consented: int = 0                          # R: its command calls allowed by this run's consent
    model: str = ""                             # O4: the model the agent ran on (its child's row), "" when not known


@dataclass
class Result:
    state: str = "done"              # done | failed | capped | stopped
    line: str = ""                   # the one plain line on how it ended
    text: str = ""                   # the last step's hand-on text
    cost_usd: float = 0.0
    steps: list = field(default_factory=list)   # [{n, name, state, why, rounds, stop, agents: [...], cost_usd, + R's}]
    # 3.6.0.32 R (crew/run_truth.py): the task's outcome and how it is known, apart from `state` (the lifecycle)
    outcome: str = "no check"                   # met | not met | not known | no check
    verification: str = "none"                  # self-reported | ... | none
    success: bool = False
    refused: list = field(default_factory=list)  # [{n, round, agent, tool, why, kind: recovered | blocking}]
    commands: int = 0                           # commands that ran to their end in each step's deciding round
    consent: list = field(default_factory=list)  # the agents this run's command consent names
    models: list = field(default_factory=list)   # O4: every model its agents ran on (sorted; "" left out)


def preflight(wf: dict, resolve: Callable) -> "tuple[list, dict]":
    """(problem lines, {agent name: its file}) -- every agent of every step found and well formed, else the lines."""
    bad = [f"the workflow: {p}" for p in workflow_problems(wf)]
    agents: dict = {}
    for i, s in enumerate(wf.get("steps") or [], 1):
        for name in step_agents(s):  # P8: the agent a check is asked of (`repeat.by`) too
            if name in agents:
                continue
            raw = resolve(name)
            if raw is None:
                bad.append(f"step {i} ({s.get('name')}): no agent named {name} (make it, or take it out of the step)")
                continue
            probs = agent_problems({k: v for k, v in raw.items() if not str(k).startswith("_")}, name=name)
            if probs:
                bad.append(f"step {i} ({s.get('name')}): the agent {name} has a problem: {probs[0]}")
            agents[name] = raw
    return bad, agents


def rounds_of(step: dict) -> int:
    rep = step.get("repeat")
    if not isinstance(rep, dict):
        return 1
    m = rep.get("max")
    m = m if isinstance(m, int) and not isinstance(m, bool) else DEFAULT_MAX
    return max(1, min(CEILING, m))


class _Money:
    def __init__(self, wf: dict, backend) -> None:
        cap = wf.get("max_usd")
        self.cap = float(cap) if isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0 else None
        self.backend, self.spent = backend, 0.0

    def left(self) -> "Optional[float]":
        """Dollars the next call may spend (None: no cap at all)."""
        caps = []
        if self.cap is not None:
            caps.append(self.cap - self.spent)
        s = self.backend.session_left()
        if s is not None:
            caps.append(float(s))
        return min(caps) if caps else None

    def out(self) -> str:
        """'' while there is money; else the plain line naming which cap was reached."""
        if self.cap is not None and self.spent >= self.cap - 1e-9:
            return f"the workflow's cap (${self.cap:.2f} a run) is reached: ${self.spent:.4f} spent"
        s = self.backend.session_left()
        if s is not None and s <= 0:
            return "the session's cap is reached"
        return ""


def run(wf: dict, request: str, *, resolve: Callable, backend, files=(), emit: Optional[Callable] = None,
        hold: int = 0) -> Result:
    """`hold` (P11, 3.6.0.37; crew/runner_hold.py): the step a person is asked about before it runs, 0 for none."""
    say = emit or (lambda kind, data: None)
    name = str(wf.get("name") or "workflow")
    steps = [s for s in wf.get("steps") or [] if isinstance(s, dict)]
    res = Result()
    bad, agents = preflight(wf, resolve)
    if hold and not bad:  # P11: a hold with no one to ask never passes silently: the run does not start
        why = H.problem(steps, hold)
        bad = [why] if why else ([] if getattr(backend, "can_ask", lambda: False)() else
                                 [H.words(H.NOBODY, hold, steps[hold - 1])])
    if bad:
        res.state, res.line = "failed", f"{name} did not start: " + "; ".join(bad[:3])
        truth.finish(res, steps)
        say("end", {"state": res.state, "line": res.line, "cost_usd": 0.0, "problems": bad, **_truth(res)})
        return res
    res.consent = list(getattr(backend, "consent_names", lambda: [])() or [])
    live: dict = {}  # the step under way: R settles it (its outcome, facts, refused calls) however the run ends

    def _end(state: str, line: str, started: float, say, text: str) -> Result:
        if live.get("rec") is not None and "outcome" not in live["rec"]:
            truth.settle(live["rec"], live["rounds"], live.get("verdict"), live["check"])
        return _close(res, state, line, started, say, text, steps)
    money = _Money(wf, backend)
    say("start", {"workflow": name, "steps": [s.get("name") for s in steps], "max_usd": money.cap})
    carry, started = "", time.time()
    for i, step in enumerate(steps, 1):
        rec = {"n": i, "name": step.get("name"), "state": "running", "why": "", "rounds": 0, "stop": "",
               "agents": [], "cost_usd": 0.0}
        res.steps.append(rec)
        go, why = decide(step.get("when"), request, files, step)
        rec["why"] = why
        if not go:
            rec["state"] = "skipped"
            say("step", dict(rec))
            continue
        live.update(rec=rec, rounds={}, verdict=None, check=isinstance(step.get("repeat"), dict))
        if i == hold:  # P11: asked before it runs; no model is called while it waits
            rec["state"] = "waiting"
            say("step", {**rec, "line": H.words(H.WAITING, i, step)})
            try:
                ans = backend.hold(i, step)
            except Exception:  # a backend fault never passes the hold
                ans = "nobody"
            rec["state"] = "running"
            if ans == "stop":
                return _end("stopped", H.words(H.STOPPED, i, step), started, say, carry)
            if ans != "go":  # Studio's row not found or a fault: no one to ask here, never "no terminal"
                return _end("failed", H.words(H.NO_ONE, i, step), started, say, carry)
        say("step", dict(rec))
        hand, prev, told, most = "", "", "", rounds_of(step)
        for rnd in range(1, most + 1):
            if backend.stopped():
                return _end("stopped", f"stopped by you during step {i}", started, say, carry)
            why_out = money.out()
            if why_out:
                rec["state"] = "capped"
                return _end("capped", f"{why_out}; stopped before step {i}" + (f", round {rnd}" if rnd > 1 else ""), started, say, carry)
            rec["rounds"] = rnd
            calls = _step_calls(wf, step, i, request, carry, prev, rnd, agents, backend, money, rec, say, told)
            live["rounds"][rnd] = list(calls)
            _ran_on(res, [c for _n, c in calls])
            hand = T.hand_on(calls)
            if backend.stopped():  # P1 (F7): a stop while its calls ran (they were cut short) ends the run as stopped
                return _end("stopped", f"stopped by you during step {i}", started, say, hand or carry)
            failed = [(n, c) for n, c in calls if not c.ok]
            if failed:
                rec["state"] = "failed"
                n, c = failed[0]
                if getattr(backend, "_capped", False):  # R2-S7: its watcher cut the calls: the line says the cap's call
                    n, c = next(((n2, c2) for n2, c2 in failed if (c2.error or "").startswith("stopped at the cap")), (n, c))
                return _end("failed", f"step {i} ({step.get('name')}): {n} failed: {c.error or 'no reply'}", started, say, hand or carry)
            if most == 1 and not isinstance(step.get("repeat"), dict):
                break
            why_out = money.out()
            if why_out:
                rec["state"] = "capped"
                return _end("capped", f"{why_out}; stopped before step {i}'s check", started, say, hand)
            until = str(step["repeat"].get("until") or "")
            asked = checker_of(step)  # P8: `repeat.by`, else the step's last agent; the line names who was asked
            got = backend.agent(agents[asked], T.check_prompt(until, hand, step, by=asked), step=i, limit_usd=money.left())
            live["rounds"][rnd].append((asked, got))
            _ran_on(res, [got])
            money.spent += float(got.cost_usd or 0.0)
            rec["cost_usd"] = round(rec["cost_usd"] + float(got.cost_usd or 0.0), 6)
            if backend.stopped():  # P1 (F7): the check call was cut short by a stop: never read as its answer
                return _end("stopped", f"stopped by you during step {i}", started, say, hand)
            ans = T.answer(got.text) if got.ok else ""  # "" = neither a yes nor a no: never a quiet no
            yes = ans == "yes"
            say("check", {"n": i, "round": rnd, "yes": yes, "line": T.first_line(got.text) or got.error, "cost_usd": got.cost_usd})
            # package T: a check asked once (max 1) says yes or no in one plain line, never "at most 1 times"
            if yes:
                rec["stop"] = (f'{asked} said yes to the check ("{until}")' if most == 1
                               else f'{asked} said yes to the check after round {rnd} ("{until}")')
                live["verdict"] = "met"
                break
            if rnd == most:  # W-C3: a check call that failed was never answered: say so, and why
                live["verdict"] = "not met" if (got.ok and ans == "no") else "not known"
                if not got.ok:
                    said = f"{asked} did not answer the check ({got.error or 'no reply'})"
                elif ans != "no":
                    said = (f'{asked} gave the check an answer that is not a yes or a no '
                            f'("{T.short(T.first_line(got.text), 80)}")')
                elif most == 1:
                    said = f'{asked} said no to the check ("{until}")'
                else:
                    said = f'{asked} never said yes to the check ("{until}")'
                rec["stop"] = said if most == 1 else f"at most {most} times: {said}"
            prev, told = hand, (str(got.text or "").strip() if got.ok else "")  # P8 C8-1: its words go back
        rec["state"] = "done"
        truth.settle(rec, live["rounds"], live["verdict"], live["check"])
        say("step", dict(rec))
        carry = hand
    return _end("done", f"{name}: {len(steps)} step(s) ran to their end", started, say, carry)


def _step_calls(wf, step, i, request, carry, prev, rnd, agents, backend, money, rec, say, said="") -> list:
    names = list(step.get("agents") or [])
    prompt = {n: T.step_prompt(wf, step, i, request, carry, prev, rnd, n, said) for n in names}
    for n in names:
        say("agent", {"n": i, "round": rnd, "name": n, "state": "working"})
    left = money.left()
    share = None if left is None else max(0.0, left) / max(1, len(names))

    def one(n):
        t0 = time.time()
        try:
            c = backend.agent(agents[n], prompt[n], step=i, limit_usd=share)
        except Exception as e:  # a backend fault is the step's failure line, never a dead run
            c = Call(ok=False, error=f"{type(e).__name__}: {str(e)[:200]}")
        c.seconds = c.seconds or round(time.time() - t0, 1)
        return n, c

    if len(names) == 1:
        calls = [one(names[0])]
    else:
        with ThreadPoolExecutor(max_workers=len(names), thread_name_prefix="crew-step") as pool:
            calls = list(pool.map(one, names))
    for n, c in calls:
        money.spent += float(c.cost_usd or 0.0)
        rec["cost_usd"] = round(rec["cost_usd"] + float(c.cost_usd or 0.0), 6)
        row = {"n": i, "round": rnd, "name": n, "state": "done" if c.ok else "failed", "cost_usd": c.cost_usd,
               "seconds": c.seconds, "used": c.used, "text": T.short(c.text, 600), "error": c.error}
        rec["agents"] = [a for a in rec["agents"] if a["name"] != n] + [row]
        say("agent", row)
    return calls


def _ran_on(res: Result, calls: list) -> None:
    """O4: the models the run's agents ran on, as each call's backend reported it."""
    res.models = sorted({*res.models, *(str(getattr(c, "model", "") or "") for c in calls)} - {""})


def _truth(res: Result) -> dict:
    """R: what the `end` frame says beside the lifecycle (the Try it record and Studio read it); O2: `words`, the
    run's end in the words every surface shows (crew/run_truth.py end_words)."""
    return {"outcome": res.outcome, "verification": res.verification, "success": res.success, "refused": res.refused,
            "commands": res.commands, "consent": res.consent, "words": truth.words(res), "models": list(res.models)}


def _close(res: Result, state: str, line: str, started: float, say, text: str, steps: list) -> Result:
    res.state, res.line, res.text = state, line, text
    res.cost_usd = round(sum(float(s.get("cost_usd") or 0.0) for s in res.steps), 6)
    for s in res.steps:
        if s["state"] == "running":
            s["state"] = "stopped" if state != "done" else "done"
    for s in truth.finish(res, steps):  # 3.6.0.44: a step whose refused calls the run's end lists blocking says so
        say("step", dict(s))            # again, before the end frame (the Try it record and the Map take it by its n)
    say("end", {"state": state, "line": line, "cost_usd": res.cost_usd, "seconds": round(time.time() - started, 1),
                "text": T.short(text, 2000), **_truth(res)})
    return res


def receipt(res: Result) -> "list[str]":
    """One line per step for the receipt: what ran, how many rounds and why it stopped, the cost."""
    out = []
    for s in res.steps:
        who = " + ".join(a["name"] for a in s.get("agents") or []) or "-"
        bits = [f"step {s['n']} {s['name']}: {truth.LIFE.get(s['state'], s['state'])}"]  # R: never the bare "done"
        if s["state"] == "skipped":
            bits.append(s.get("why") or "")
        else:
            bits.append(who)
            if s.get("rounds", 0) > 1 or s.get("stop"):
                bits.append(f"{s['rounds']} round(s), {s.get('stop') or 'stopped'}")
            by = s.get("checked_by") or {}
            if by.get("model"):  # O4: who answered the check, on which model (an assessment, never more)
                bits.append(f"its check answered by {by.get('agent')} on {by['model']}")
                bits.append(truth.checked_work(s))  # 3.6.0.43: its own work, or work made on its model ('' neither)
            bits.extend(truth.step_bits(s))
            bits.append(f"${float(s.get('cost_usd') or 0):.4f}")
        out.append(" · ".join(b for b in bits if b))
        out.extend(truth.refused_lines(s))
    return out
