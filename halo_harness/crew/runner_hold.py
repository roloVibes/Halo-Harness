"""halo_harness.crew.runner_hold -- a hold before one workflow step (Halo 3.6.0.37 P11; docs/STUDIO-workflows.md "A hold
before one step").

A hold is given when a run is started, never stored in a workflow file (a step's `hold` stays refused by the validator,
as v3.6.0.36 refuses it): Studio's Run it ("Wait for me before:") and `halo workflows run --hold-before N`. One step a
run; step 1 cannot hold. Before the held step runs (a step its "When it runs" skips holds nothing) the step runner
(crew/runner.py) asks `backend.hold(i, step)`: "go" runs it, "stop" ends the run as stopped, "nobody" fails it. A run
given a hold whose backend cannot ask (`can_ask()` false: no terminal; main's Workflow tool, a map's box, Try it) does
not start. While it waits no model is called and nothing is spent; there is no time limit (docs/KNOWN-LIMITS.md). It
is not a permission ask: it answers no tool call and touches no permission rule.

    problem(steps, n) -> str                     "" when a run may hold before step n of `steps`, else why not
    on_row(session, key, words) -> go | stop     Studio's Run it: the run's own row (its `key` in the session's agent
                                                 tree) says the words and holds on a pause of its own until Resume
                                                 (go), a Stop on it, the session's stop or its shutdown (stop)
    on_terminal(i, step, abort, read) -> go | stop   `halo workflows run` on a terminal: only y goes on
"""

from __future__ import annotations

import threading

WAITING = "waiting for you before step {i} ({name})"
QUESTION = "Step {i} ({name}) waits for you. Go on? [y/N] "
STOPPED = "stopped while waiting before step {i} ({name})"
NO_ONE = "step {i} ({name}) waits for you, and this run has no one to ask"  # at the step: Studio's row not found, a fault
NOBODY = NO_ONE + " (no terminal)"  # before the run: `halo workflows run` with no terminal (it does not start)
ROW = "row"  # SessionBackend's `ask` for Studio's Run it: hold on the run's own row (on_row)
POLL_S = 0.25


def words(text: str, i: int, step: dict) -> str:
    return text.format(i=i, name=str((step or {}).get("name") or f"step {i}"))


def problem(steps: list, n: int) -> str:
    """'' when a run may hold before step n (2 to the number of steps), else the line why not."""
    last = len(steps or [])
    if 2 <= n <= last:
        return ""
    if last < 2:
        return "this workflow has one step, and step 1 cannot hold"
    head = "step 1 cannot hold" if n == 1 else f"there is no step {n}"
    return f"{head}: a hold is before one of steps 2 to {last}"


def on_row(session, key: str, said: str) -> str:
    """Hold on the run's own row: a pause of its own key (the row's `pause_set`, so the Resume beside Stop is what goes
    on), the row `paused` with the words in its `square.hold`; back as it was however the wait ends."""
    from halo_harness.agent.agent_registry import tree_for
    try:
        tree = tree_for(session)
    except Exception:
        return "nobody"
    row = tree.row(key) if key else None
    if row is None:
        return "nobody"
    c, abort = tree.controls, getattr(session, "abort", None)
    square = dict(row.get("square") or {})
    c.pause(key, via=said)
    tree.update(key, state="paused", square={**square, "hold": said})
    try:
        with tree.cv:
            while key in c.pauses and c.stop_record(key) is None and not (abort is not None and abort.is_set()):
                tree.cv.wait(POLL_S)
            went = key not in c.pauses and c.stop_record(key) is None and not (abort is not None and abort.is_set())
    finally:
        if key in c.pauses:
            c.resume(key)
        tree.update(key, state="running", square=square)
    return "go" if went else "stop"


def on_terminal(i: int, step: dict, abort, read=input) -> str:
    """The question on the terminal; only y goes on. An end of input, or a stop pressed while it waits (the session's
    `abort`, crew/key_stop.py), is a stop at once (the read is left to the process's end)."""
    box: dict = {}
    done = threading.Event()

    def ask() -> None:
        try:
            box["a"] = read(words(QUESTION, i, step))
        except BaseException:
            box["a"] = None
        done.set()

    threading.Thread(target=ask, daemon=True, name="halo-workflow-hold").start()
    while not done.wait(0.1):
        if abort is not None and abort.is_set():
            return "stop"
    if abort is not None and abort.is_set():
        return "stop"
    return "go" if str(box.get("a") or "").strip().lower() == "y" else "stop"
