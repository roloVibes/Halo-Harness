"""halo_harness.agent.helper_retry -- the failure rule of a helper (Halo 3.6.0.37 P6).

ONE place every way a helper is started runs it through (agent/subagent.py: foreground, background, a resume, each
child of a fan-out), inside the spawn path's `try/finally` and the session's concurrency gate:

* the helper's time limit (agent/helper_clock.py) is set for each run;
* a run that CRASHED (an exception out of it, or an error ending whose cause is one of the provider's passing
  failures, PASSING) or whose time limit ran out is retried ONCE: the same helper resumed with RETRY_PROMPT as its
  new turn and a fresh limit;
* never retried: the turn limit, a block, Esc, a stop from Studio, TaskStop, and a helper whose calls were refused;
* a helper whose calls were refused gets the refusal line for main and one marker line for the person
  (`↳ helper <name>: N calls refused; Halo did not retry it`); main's turn is not ended by Halo;
* one retry in all: the acceptance retry of a card (`second_look`) runs only when Halo's retry did not, and a run
  that the acceptance retry started is never retried again (a refused call does not hold the acceptance retry back:
  that path is as before);
* a run that still crashed ends like any other: a tagged `error` and `turn_done` "error" are added to its events, so
  the spawn path writes its record, its outcomes row, its end event and its meta as for any ending.

Halo's lines for main (`HelperEnd.lines`) go first inside `<task_result>`, before Halo's record line (C6-6); each at
most LINE_CAP characters. Nothing here is stored.

3.6.0.37 P7: a call's contract (agent/helper_contract.py) is applied here too: its lines after the prompt, its turn
limit, its minutes as the time limit of each run, and after the last run (inside the gate, before the helper's tools
close) its command and its own answers (`HelperEnd.contract`, for the helper's evidence.json); the line of the fields
Halo left out goes first. A helper that was stopped (its abort set: Esc, the session's abort, TaskStop, the watcher; or
a stop from Studio): its command is neither decided nor started.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from halo_harness import events
from halo_harness.agent import helper_clock

log = logging.getLogger("bridge")

LINE_CAP = 600
DETAIL_CAP = 200
REFUSED_SHOWN = 3
REFUSED_ARG_CAP = 60
RETRY_PROMPT = "Halo: your run ended ({why}). Continue the task and hand back your result."
REFUSED_TAIL = "Halo did not retry it. Ask the person what to do before you try this again."
# The provider's passing failures (providers/errors.py); a model that does not exist (HTTP 404) is not one.
PASSING = frozenset({"RATE_LIMIT", "STREAM_CLOSED", "EMPTY_RESPONSE", "MALFORMED_RESPONSE", "PROVIDER_FAILURE"})


@dataclass
class HelperEnd:
    events: list
    lines: list = field(default_factory=list)
    ran_out: bool = False
    retried: bool = False
    acceptance_retried: bool = False
    contract: dict = field(default_factory=dict)  # P7: {test_run, own_answers} for the helper's evidence.json


def _cut(text: str, cap: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= cap else text[:cap - 3] + "..."


def _capped(line: str) -> str:
    return line if len(line) <= LINE_CAP else line[:LINE_CAP - 4] + "...]"


def _last(evs: list, kind: str) -> Optional[dict]:
    for ev in reversed(evs):
        if getattr(ev, "kind", None) == kind and isinstance(ev.data, dict):
            return ev.data
    return None


def _ending(child, evs: list, crashed: Optional[str]) -> "Optional[tuple]":
    """`("crash", detail)` / `("time", None)` for a run Halo retries, else None."""
    if crashed:
        return "crash", crashed
    if getattr(child, "_helper_ran_out", False):
        return "time", None
    done = _last(evs, "turn_done") or {}
    if done.get("reason") != "error":
        return None
    err = _last(evs, "error") or {}
    msg = str(err.get("message") or "")
    if err.get("category") in PASSING and not msg.startswith("HTTP 404"):
        return "crash", _cut(msg, DETAIL_CAP)
    return None


def _why(ending: tuple, minutes: int) -> str:
    kind, detail = ending
    return f"it crashed: {detail}" if kind == "crash" else \
        f"its time limit of {helper_clock.minutes_words(minutes)} ran out"


def retried_line(first: tuple, last: "Optional[tuple]", minutes: int) -> str:
    """The line of a helper Halo retried: how its first run ended, or how the retry ended too."""
    if last is not None:
        return _capped("[Halo retried this helper once; the retry also ended: "
                       + (f"it crashed ({last[1]})" if last[0] == "crash" else _why(last, minutes)) + "]")
    if first[0] == "crash":
        return _capped(f"[Halo retried this helper once: its first run crashed ({first[1]})]")
    return _capped(f"[Halo retried this helper once: its first run's time limit of "
                   f"{helper_clock.minutes_words(minutes)} ran out]")


def _what(denial: dict) -> str:
    inp = denial.get("tool_input") if isinstance(denial.get("tool_input"), dict) else {}
    for key in ("command", "file_path", "path", "url", "pattern", "notebook_path"):
        if isinstance(inp.get(key), str) and inp[key].strip():
            return f" ({_cut(inp[key], REFUSED_ARG_CAP)})"
    first = next((v for v in inp.values() if isinstance(v, str) and v.strip()), "")
    return f" ({_cut(first, REFUSED_ARG_CAP)})" if first else ""


def refused_line(denials: list) -> str:
    n = len(denials)
    shown = ", ".join(f"{d.get('tool_name') or '?'}{_what(d)}" for d in denials[:REFUSED_SHOWN])
    more = f" and {n - REFUSED_SHOWN} more" if n > REFUSED_SHOWN else ""
    head = "1 call of this helper was refused" if n == 1 else f"{n} calls of this helper were refused"
    return _capped(f"[{head}: {shown}{more}. {REFUSED_TAIL}]")


def refused_marker(name: str, n: int) -> str:
    return f"↳ helper {name}: {n} call{'' if n == 1 else 's'} refused; Halo did not retry it"


def run(child, prompt: str, *, runner: Callable, agent_id: str, parent_tool_use_id: str, on_event=None,
        name: str = "", own_abort: bool = False, second_look: "Optional[Callable]" = None,
        marker_sink: "Optional[Callable]" = None, contract=None) -> HelperEnd:
    """Runs `child` on `prompt` through `runner` (subagent._run_child_to_completion) under the rule above."""
    from halo_harness.agent.agent_inbox import was_stopped
    from halo_harness.agent.subagent import _tag

    denied_before = len(getattr(child, "permission_denials", None) or [])
    watcher = helper_clock.Watcher(child) if own_abort else None
    minutes = None
    if contract is not None and (contract.given or contract.left_out):  # P7
        prompt = contract.prompt(prompt)
        contract.apply(child)
        minutes = contract.max_minutes

    def _once(text: str) -> "tuple[list, Optional[str]]":
        helper_clock.start(child, minutes)
        try:
            return runner(child, text, agent_id=agent_id, parent_tool_use_id=parent_tool_use_id,
                          on_event=on_event), None
        except Exception as e:
            log.exception("helper %s crashed", agent_id)
            return [], _cut(f"{type(e).__name__}: {e}", DETAIL_CAP)

    def _refused() -> list:
        return list((getattr(child, "permission_denials", None) or [])[denied_before:])

    def _held_back() -> bool:  # what is never retried: a refusal, Esc, TaskStop, a stop from Studio
        if _refused() or was_stopped(child):
            return True
        return child.abort.is_set() and not getattr(child, "_helper_watch_fired", False)

    try:
        evs, crashed = _once(prompt)
        out = HelperEnd(events=list(evs))
        first = _ending(child, evs, crashed)
        if first is not None and not _held_back():
            minutes = getattr(child, "_helper_limit_min", 0)
            if getattr(child, "_helper_watch_fired", False):
                child.abort.clear()
            more, crashed = _once(RETRY_PROMPT.format(why=_why(first, minutes)))
            out.events.extend(more)
            out.retried = True
            last = _ending(child, more, crashed)
            out.lines.append(retried_line(first, last, child._helper_limit_min))
        elif first is None and second_look is not None:
            critique = second_look(out.events)
            if critique:
                more, crashed = _once(critique)
                out.events.extend(more)
                out.acceptance_retried = True
        if crashed:  # still crashed: an ending like any other, so the spawn path records it
            for ev in (events.error(f"the helper crashed: {crashed}", err_type="crash"),
                       events.turn_done(reason="error")):
                out.events.append(_tag(ev, agent_id=agent_id, parent_tool_use_id=parent_tool_use_id))
        out.ran_out = bool(getattr(child, "_helper_ran_out", False))
        if contract is not None and contract.given:  # P7: after the last run, before the helper's tools close
            abort = getattr(child, "abort", None)
            stopped = was_stopped(child) or bool(abort is not None and abort.is_set())  # its test is not started
            try:
                out.contract = contract.after(child, agent_id, stopped=stopped)
            except Exception:
                log.debug("the helper's contract could not be read back", exc_info=True)
        refused = _refused()
        if refused:
            out.lines.append(refused_line(refused))
            if marker_sink is not None:
                try:
                    marker_sink(events.turn_marker("helper", refused_marker(name, len(refused))))
                except Exception:
                    log.debug("the refusal marker could not be sent", exc_info=True)
        if contract is not None:
            out.lines[:0] = contract.lines()
        return out
    finally:
        if watcher is not None:
            watcher.stop()
