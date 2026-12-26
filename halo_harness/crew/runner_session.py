"""halo_harness.crew.runner_session -- the step runner inside a session (Halo 3.6.0.0 R2; crew/runner.py).

    SessionBackend(runtime, tool_id, workflow, does)   what crew/runner.py calls for each agent turn

Each agent is spawned as a child through `agent/subagent.py run_agent_call` (the Agent tool's own path), with the spec
crew/spec.py builds from its file: the child shares the session's permission engine and rules and is never more
permissive than the session (subagent.py clamps it). So Live draws it as it draws every sub-agent (spawn, its turns,
done), each child row tagged as the workflow's (`square: {name, engine: "steps"}`), and the hand-off into the workflow
and what it handed back are talk between the caller and the workflow's node (live/talk.py), the frames Live already
draws. A watcher stops a child (its `abort`) when its cost passes what is left under the caps.

    run_workflow(runtime, name, request, *, cwd, tool_id, files) -> (Result, receipt text)   the Workflow tool's door
"""

from __future__ import annotations

import copy
import re
import threading
import time
from typing import Optional

from halo_harness.crew.runner import Call

WATCH_S = 0.5


class SessionBackend:
    def __init__(self, runtime, tool_id: str, workflow: str, does: str = "", spawn=None, node: str = "", crew=None,
                 consent=None, ask=None, steps=()) -> None:
        self.runtime, self.tool_id, self.workflow, self.does = runtime, tool_id or "crew", workflow, does
        self.consent = consent  # R: this run's command consent (crew/run_consent.py), None for every other door
        # P11 (crew/runner_hold.py): how a hold is asked -- runner_hold.ROW (Studio's Run it: the run's own row), a
        # callable (i, step) -> go | stop (`halo workflows run` on a terminal), None: no one to ask (every other door)
        self.ask = ask
        self.parent = getattr(runtime, "parent", None)
        self.node = node
        self.crew = crew  # (the map control, the caller's box) on a map: each step's child is tagged (R13); None: no map
        self.steps = [str(x or "") for x in steps]  # 3.6.0.40: each step's name by its number, from 1
        self._spawn = spawn
        self._n = 0
        self._lock = threading.Lock()
        self._specs: dict = {}
        self._capped = False  # R-M1: this backend's own watcher cut a call (the cap), never a person's stop

    def session_left(self) -> "Optional[float]":
        try:
            from halo_harness.tools.workflow import session_remaining
            return session_remaining(self.runtime)
        except Exception:
            return None

    def consent_names(self) -> list:
        return list(self.consent.names) if self.consent is not None else []

    def can_ask(self) -> bool:
        return self.ask is not None

    def hold(self, i: int, step: dict) -> str:
        """P11: go | stop | nobody, asked before step i runs."""
        from halo_harness.crew import runner_hold as H
        if self.ask is None:
            return "nobody"
        if self.ask == H.ROW:
            return H.on_row(self.parent, self.node, H.words(H.WAITING, i, step))
        return self.ask(i, step)

    def stopped(self) -> bool:
        """A person's stop: the session's `abort` is set. 3.6.0.33 R-M1: not when THIS backend's cap watcher set it (it
        cuts the call through the same `abort`, which every foreground child shares): the run then ends by the cap's
        own path. A stop already set when the watcher looked is a person's stop (the watcher leaves it alone).
        3.6.0.40: or a stop on the run's own row: Studio's Stop for the run ("at its next step": agents/<id>/command
        stop writes it on the row), or Studio closing. The runner read only the session's stop, so the run went on to
        its end while main's lane said it was stopped. The calls running then end as they would (the row's stop never
        cuts them); the runner reads it between its calls, as it reads the session's."""
        ab = getattr(self.parent, "abort", None)
        if bool(ab is not None and getattr(ab, "is_set", lambda: False)()) and not self._capped:
            return True
        return self._stopped_on_row()

    def _stopped_on_row(self) -> bool:
        if not self.node:
            return False  # a door with no row of its own (the Workflow tool's, a try): the session's stop only
        try:
            from halo_harness.agent.agent_registry import tree_for
            return tree_for(self.parent).controls.stop_record(self.node) is not None
        except Exception:
            return False

    def _runtime_for(self, raw: dict):
        """The session's runtime with this agent's crew spec under its name (the workflow's agent, as its file says)."""
        from halo_harness.crew.spec import agent_spec
        name = str(raw.get("name"))
        with self._lock:
            self._specs[name] = agent_spec({k: v for k, v in raw.items() if not str(k).startswith("_")}, source="crew:workflow")
            rt = copy.copy(self.runtime)
            rt.agents = {**(getattr(self.runtime, "agents", None) or {}), **self._specs}
            rt.named_agent = name  # R ruling 1: the agent the workflow names, never routed by the request's words
            self._n += 1
            n = self._n
        return rt, n

    def agent(self, raw: dict, prompt: str, *, step: int, limit_usd: "Optional[float]" = None) -> Call:
        spawn = self._spawn
        if spawn is None:
            from halo_harness.agent.subagent import run_agent_call as spawn
        from halo_harness.agent.agent_registry import tree_for
        rt, n = self._runtime_for(raw)
        name = str(raw.get("name"))
        box: dict = {}
        done, stop = threading.Event(), {}
        grant = self.consent.grant(name) if self.consent is not None else None

        def _child(child) -> None:
            box["child"] = child
            if grant is not None:  # R: on THIS child only; a helper it starts is a new session and holds none
                child._run_consent = grant
            aid = getattr(child, "agent_id", "")
            box["row"] = (lambda: (tree_for(self.parent).row(aid) or {})) if aid and self.parent is not None else (lambda: {})
            from halo_harness.workflows.receipts import mark_child
            mark_child(self.parent, child, self.workflow, "steps", does=self.does)
            if self.crew is not None:  # R13: the workflow's step under its caller's box, a saved agent
                from halo_harness.crew.map_events import tag
                named = self.steps[step - 1] if 0 < step <= len(self.steps) else ""
                tag(self.runtime, child, self.crew[0], self.crew[1], agent=name, saved=True, workflow=self.workflow,
                    step=step, step_name=named)

        watch = threading.Thread(target=_watch, args=(box, done, limit_usd, stop), daemon=True, name="crew-watch")
        watch.start()
        t0 = time.time()
        tool_input = {"description": f"{self.workflow} step {step}: {name}"[:60], "prompt": prompt, "subagent_type": name}
        try:
            _events, result = spawn(runtime=rt, tool_id=f"{self.tool_id}-s{step}-{n}", tool_input=tool_input,
                                    tool_name="Agent", on_child=_child)
        finally:
            done.set()
            watch.join(max(1.0, WATCH_S * 4))  # R-M1: a cut it made is known before the runner asks stopped()
        if stop.get("cut"):
            self._capped = True
        row = (box.get("row") or (lambda: {}))() or {}
        text = unwrap(str(getattr(result, "content", "") or ""))
        err = bool(getattr(result, "is_error", False))
        why = stop.get("why", "")
        return Call(text=text, cost_usd=float(row.get("cost_usd") or 0.0), ok=not err and not why,
                    error=why or (text[:300] if err else ""), seconds=round(time.time() - t0, 1),
                    facts=child_facts(box.get("child")), consented=grant.used if grant is not None else 0,
                    model=str(row.get("model") or ""))


def child_facts(child) -> list:
    """R: what the child's calls did, from its own record -- its session log; its `permission_denials` when the log
    cannot be read (crew/run_truth.py). Never from its words."""
    from halo_harness.crew import run_truth
    if child is None:
        return []
    got = run_truth.facts_from_log(getattr(getattr(child, "log", None), "path", None))
    return got if got is not None else run_truth.facts_from_denials(getattr(child, "permission_denials", None))


_WRAP = re.compile(r"^\s*<task_result[^>]*>\s*(.*?)\s*</task_result>\s*$", re.S)


def unwrap(text: str) -> str:
    """The child's reply without the Agent tool's `<task_result>` wrapper (the next step reads the words) and without
    Halo's record line (3.6.0.37 P5: a step's check never reads Halo's words)."""
    from halo_harness.outcomes.handback_line import strip
    text = strip(text or "")
    m = _WRAP.match(text)
    return m.group(1).strip() if m else (text or "").strip()


def _watch(box: dict, done: threading.Event, limit: "Optional[float]", stop: dict) -> None:
    if limit is None:
        return
    while not done.wait(WATCH_S):
        r = (box.get("row") or (lambda: {}))() or {}
        if float(r.get("cost_usd") or 0.0) > max(0.0, limit) and box.get("child") is not None:
            abort = getattr(box["child"], "abort")
            if abort.is_set():  # R-M1: a stop came first (a person's, or another watcher's cut): not this cap's cut
                return
            stop["why"] = f"stopped at the cap: its cost passed the ${max(0.0, limit):.4f} left"
            stop["cut"] = True
            abort.set()
            return


def _talk(session, node: str, ref: str, text: str, back: bool = False, re: Optional[str] = None) -> Optional[str]:
    try:
        from halo_harness.agent.agent_registry import agent_key, tree_for
        from halo_harness.live.talk import on_square
        d = on_square(tree_for(session), agent_key(session), node, ref, text, back=back, re=re)
        return d.get("id") if d else None
    except Exception:
        return None


def run_workflow(runtime, wf: dict, request: str, *, cwd, tool_id: str = "", files=(), spawn=None, emit=None, crew=None,
                 consent=None, first=None, hold: int = 0, ask=None):
    """Run a crew workflow in this session: the workflow's node under the caller, the hand-off and the result as talk,
    each agent a child. (Result, the receipt's text). `emit` hears the runner's events (R4: a map box's `map_step`);
    `crew` = (map control, the caller's box) tags each step's child (3.6.0.2 R13), None on no map. 3.6.0.32 R:
    `consent` (crew/run_consent.Consent, from `halo workflows run --allow-commands` or Studio's Run it only) ends with
    this call; `first(line)` hears the one line of who has consent and whose asks will be refused, before step 1
    (3.6.0.41: and crew/run_catalog.py's one line when a stale OpenRouter list could not be refreshed in time).
    P11: `hold` the step a person is asked about first (0: none), `ask` how (SessionBackend's `ask`)."""
    from halo_harness.crew import run_truth, runner, store
    from halo_harness.workflows import receipts
    session = getattr(runtime, "parent", None)
    name = str(wf.get("name"))
    does = str(wf.get("for") or "")
    key = receipts.node(session, name, "steps", state="running", does=does)
    said = _talk(session, key, name, request)
    backend = SessionBackend(runtime, tool_id, name, does, spawn=spawn, node=key, crew=crew, consent=consent, ask=ask,
                             steps=[s.get("name") for s in wf.get("steps") or [] if isinstance(s, dict)])

    def resolve(agent: str):
        return store.load("agent", agent, cwd=cwd)

    try:
        said_first = consent_line(runtime, wf, resolve, consent)
        if said_first and first is not None:
            first(said_first)
        # 3.6.0.41 (crew/run_catalog.py): before the run's auto picks, a stale OpenRouter list is fetched again and the
        # index the picks read rebuilt from it (a bounded wait; when it cannot be done in time, one line says so)
        from halo_harness.crew.run_catalog import before_picks
        before_picks(session, wf, resolve, first)
        res = runner.run(wf, request, resolve=resolve, backend=backend, files=files, emit=emit, hold=hold)
    finally:
        if consent is not None:
            consent.end()  # R ruling 8: the consent ends with the run, however it ends
    _talk(session, key, name, res.text or res.line, back=True, re=said)
    # R: Live's row is green ("done") only for a success. O2: the row's state draws it; its WORDS are the run's end words
    # (the node's `square.end`, also its last text), so the Feed, Live's row and the Map's box never say "failed" for a
    # run that ran to its end. 3.6.0.40: its MARK is not the row state either: Studio marks the node by square.life and
    # square.success (nowWords.ts markState)
    said_end = run_truth.words(res)
    # 3.6.0.44: the receipt's line that names a check's answer an assessment (run_truth.models_line) also rides the
    # node (`square.assessment`: the Feed draws it under the run's end line, the box's drawer under its head) and the
    # record. A run from Studio's Run it showed and kept the receipt's first line only: that line was nowhere.
    assessed = run_truth.models_line(res)
    receipts.node(session, name, "steps", state="done" if res.success else "failed", cost_usd=res.cost_usd, key=key,
                  does=does, end={"end": said_end, "life": res.state, "success": res.success,
                                  **({"assessment": assessed} if assessed else {})})
    head = run_truth.head(name, res)
    below = [run_truth.facts_line(res), *([assessed] if assessed else []), *runner.receipt(res)]
    body = "\n".join(below)
    _log_receipt(session, name, res, head, assessed, [head, *below])
    return res, head + ("\n" + body if body else "") + "\n\n" + (res.text or "(the workflow handed back nothing)")


def consent_line(runtime, wf: dict, resolve, consent) -> str:
    """R ruling 9: who has consent for this run and whose asks will be refused (crew/run_consent.py line)."""
    from halo_harness.crew import run_consent
    try:
        mode = getattr(getattr(getattr(runtime, "parent", None), "permission_engine", None), "mode", "default")
        from halo_harness.crew.formats import agents_of
        names = agents_of(wf)  # P8: the agent a check is asked of too
        agents = {n: (resolve(n) or {}) for n in dict.fromkeys(names)}
        given = list(consent.names) if consent is not None else []
        return run_consent.line(given, run_consent.asking(wf, agents, mode, given), str(mode or ""))
    except Exception:
        return ""


def _log_receipt(session, name: str, res, head: str, assessed: str = "", lines=()) -> None:
    log = getattr(session, "log", None)
    if log is None or not hasattr(log, "_append"):
        return
    try:
        from halo_harness.crew import run_truth
        log._append({"type": "receipt", "kind": "workflow", "square": name, "engine": "steps", "status": res.state,
                     "cost_usd": res.cost_usd, "why": res.line, "line": head,
                     # 3.6.0.44: the line that names a check's answer an assessment ('' when none is due) and the
                     # receipt's own lines, whole, as the terminal prints them (the record kept the first line only)
                     "assessment": str(assessed or ""), "receipt": [str(x) for x in lines],
                     # R: the lifecycle (status), the task's outcome, how it is known, success, and the facts
                     "outcome": res.outcome, "verification": res.verification, "success": res.success,
                     "commands": res.commands, "refused": res.refused, "consent": res.consent,
                     # O2 the end's words; O4 the models its agents ran on, per step who answered the check on which
                     "words": run_truth.words(res), "models": list(res.models),
                     "steps": [{k: s.get(k) for k in ("n", "name", "state", "rounds", "stop", "cost_usd", "outcome",
                                                      "verification", "commands", "consented", "refused", "checked_by",
                                                      "unchecked")} for s in res.steps]})
    except Exception:
        pass
