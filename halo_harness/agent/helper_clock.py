"""halo_harness.agent.helper_clock -- a helper's time limit (Halo 3.6.0.37 P6).

`agents.max_minutes` (config, default 60, 0 = no limit) is the wall-clock time one helper (a sub-agent of the Agent
tool) may run. It is soft: checked at the two places a helper already stops for Studio (agent/agent_inbox.py, before
each model call and before each tool call). A helper past its limit runs no further call -- the rest of its tool
round reads `not run: the helper's time limit (N minutes) ran out` -- and its turn ends "interrupted". A call already
running (a shell command, a model's answer streaming in) is not cut by the check.

A background helper has its own abort (TaskStop's), so it also gets a watcher: WATCH_GRACE_S after its limit the
watcher sets that abort, which cuts a running call. A foreground helper shares main's abort (Esc): it is never set
here. Everything is memory on the helper's Session; nothing is stored.

The limit is the time a helper RUNS (join review, P6 x Studio's Pause and the cards): while it is held from Studio
(agent/agent_inbox.py `_hold`) or waits for the person's reply (agent/loop.py `_await_reply`: a permission card, a
question, a plan), `hold_begins` / `hold_ends` stop its clock and add the waited time to its limit, and the watcher
does not cut it. Not covered: a helper whose own helper waits (its Agent call is a call already running).
"""

from __future__ import annotations

import threading
import time
from typing import Optional

DEFAULT_MINUTES = 60
WATCH_GRACE_S = 60.0
WATCH_POLL_S = 1.0

now = time.monotonic  # the clock; a test puts its own here
_HOLD = threading.Lock()  # a wait's begin and end against the watcher's read of the deadline


def limit_minutes() -> int:
    """`agents.max_minutes` from config: a whole number of minutes, 0 = no limit; a value that is not one: 60."""
    from halo_harness.theme import get_config_value
    raw = get_config_value("agents.max_minutes", default=DEFAULT_MINUTES)
    if isinstance(raw, bool):
        return DEFAULT_MINUTES
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_MINUTES
    return value if value >= 0 else DEFAULT_MINUTES


def minutes_words(n: int) -> str:
    return f"{n} minute" if n == 1 else f"{n} minutes"


def start(child, minutes: Optional[int] = None) -> int:
    """Gives `child` a fresh limit from now (each run and its retry get their own); returns the minutes."""
    minutes = limit_minutes() if minutes is None else minutes
    child._helper_limit_min = minutes
    child._helper_deadline = (now() + minutes * 60.0) if minutes > 0 else None
    child._helper_ran_out = False
    child._helper_watch_fired = False
    child._helper_hold_depth = 0
    child._helper_hold_from = None
    return minutes


def hold_begins(session) -> None:
    """`session` starts to wait for the person (held from Studio; a permission card, a question or a plan open): its
    clock stands still until `hold_ends`. A session with no limit (main; `agents.max_minutes` 0) keeps none."""
    with _HOLD:
        if getattr(session, "_helper_deadline", None) is None:
            return
        depth = max(getattr(session, "_helper_hold_depth", 0), 0)
        if depth == 0:
            session._helper_hold_from = now()
        session._helper_hold_depth = depth + 1


def hold_ends(session) -> None:
    """The wait is over: the time it took is added to the limit."""
    with _HOLD:
        depth = getattr(session, "_helper_hold_depth", 0)
        if depth <= 0:
            return
        session._helper_hold_depth = depth - 1
        if depth == 1:
            since, deadline = getattr(session, "_helper_hold_from", None), getattr(session, "_helper_deadline", None)
            if since is not None and deadline is not None:
                session._helper_deadline = deadline + max(0.0, now() - since)
            session._helper_hold_from = None


def ran_out(session) -> Optional[str]:
    """At a checkpoint: the line the unrun calls read once `session`'s limit has run out, else None (main and a
    helper with no limit have no deadline)."""
    deadline = getattr(session, "_helper_deadline", None)
    if deadline is None:
        return None
    if not getattr(session, "_helper_ran_out", False) and now() < deadline:
        return None
    session._helper_ran_out = True
    return f"not run: the helper's time limit ({minutes_words(session._helper_limit_min)}) ran out"


class Watcher:
    """A background helper's watcher: sets its own abort WATCH_GRACE_S past its deadline. `stop()` ends the thread
    and joins it (called in the spawn path's `finally`)."""

    def __init__(self, child) -> None:
        self.child = child
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="helper-clock")
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(WATCH_POLL_S):
            with _HOLD:
                deadline = getattr(self.child, "_helper_deadline", None)
                waits = getattr(self.child, "_helper_hold_depth", 0) > 0  # for the person: its clock stands still
            if deadline is not None and not waits and now() >= deadline + WATCH_GRACE_S \
                    and not self.child._helper_watch_fired:
                self.child._helper_watch_fired = True
                self.child._helper_ran_out = True
                self.child.abort.set()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=10.0)
