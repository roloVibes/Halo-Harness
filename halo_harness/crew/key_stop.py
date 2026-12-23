"""halo_harness.crew.key_stop -- a stop from the keyboard while `halo workflows run` runs (3.6.0.33 P1, F7).

    with Guard() as g:          # from the start of the run's command
        g.aim(session.abort)    # once the session exists: what the first stop sets
        ...                     # a second stop raises SecondStop here (Linux, macOS, a signal raised in the process)

The first Ctrl+C (Ctrl+Break too on Windows; SIGINT on Linux and macOS) sets the session's own `abort`, the one every
step's child shares (agent/subagent.py): the model call in flight is cut (providers/stream.py) and the step runner ends
the run as `stopped` by its own path (crew/runner.py: "stopped by you during step N"), so the receipt is written and
printed with the words of every other end and the command exits 1 (crew/run_truth.py EXIT_MEANINGS). No traceback.

A second one while the run is ending ends it at once: SECOND is said, exit 1, and closing.hard_exit bounds the way out
(the closing procedure runs as at every exit; nothing Halo started is left). On Windows the console's own handler takes
the key: it runs on a thread of its own, so a main thread held in a model call's socket read (where Windows hands
Python a Ctrl+C only between bytecodes) does not hold the stop up; it answers the key as handled, so no KeyboardInterrupt
is raised behind it. The Python handlers serve Linux and macOS, and a signal raised inside the process (the tests).

When the block ends, the real process (closing.py installed) keeps the handlers to its last instant: a stop pressed
while it exits ends it with 1 within the bound, never a traceback out of the exit's own closing. Past that instant the
interpreter takes every handler off and only then takes its modules apart, and a SIGINT there ended the process by the
signal itself (its caller read -2, a shell 130). So the block also asks closing.py's last exit hook, which runs after
the closing procedure, to ignore SIGINT from then on (3.6.0.40, Linux and macOS; the interpreter leaves an ignored
signal ignored): a stop pressed then leaves the exit code as it was. Anywhere else (a test calling the command in its
own process) everything is put back as it was.
"""

from __future__ import annotations

import os
import signal
import sys
import threading

SECOND = "halo workflows run: ended at once by a second stop; its receipt may not have been written"
_KEEP: list = []  # a console handler stays referenced after it is taken off (a press may still be inside it)


class SecondStop(BaseException):
    """A second stop: unwinds the run at once. Not an Exception, so no `except Exception` on the way swallows it."""


class Guard:
    def __init__(self) -> None:
        self.presses = 0
        self._abort = None
        self._lock = threading.Lock()
        self._saved: dict = {}
        self._console = None
        self._inside = False

    def aim(self, abort) -> None:
        """What the first stop sets; a stop that came before there was one sets it now."""
        with self._lock:
            self._abort, pressed = abort, self.presses
        if pressed and abort is not None:
            abort.set()

    def _press(self) -> int:
        with self._lock:
            self.presses += 1
            n, abort = self.presses, self._abort
        if n == 1 and abort is not None:
            abort.set()
        if n >= 2:
            from halo_harness import closing
            if closing._STATE.get("installed"):  # the real process: gone within the bound, however the unwinding goes
                closing.hard_exit(1, grace_s=0.5)
        return n

    def _on_signal(self, signum, frame) -> None:
        if self._press() >= 2 and self._inside:
            raise SecondStop()  # said by the command that catches it (never printed inside a signal handler)

    def _on_console(self, event: int) -> bool:
        if event not in (0, 1):  # CTRL_C_EVENT, CTRL_BREAK_EVENT; a closed window or a logoff goes on to closing.py's
            return False
        if self._press() >= 2:
            try:
                print(SECOND, file=sys.stderr, flush=True)
            except Exception:
                pass
        return True

    def __enter__(self) -> "Guard":
        for name in ("SIGINT", "SIGBREAK"):
            sig = getattr(signal, name, None)
            if sig is None:
                continue
            try:
                self._saved[sig] = signal.signal(sig, self._on_signal)
            except (ValueError, OSError):  # not the main thread: nothing to take over
                pass
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes
                handler = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)(lambda e: bool(self._on_console(int(e))))
                if ctypes.WinDLL("kernel32").SetConsoleCtrlHandler(handler, True):
                    self._console = handler
                    _KEEP.append(handler)
            except Exception:
                self._console = None
        self._inside = True
        return self

    def __exit__(self, *exc) -> bool:
        self._inside = False
        from halo_harness import closing
        if closing._STATE.get("installed"):  # the real process: kept to its last instant (see the docstring)
            closing._STATE["keys_kept"] = True  # 3.6.0.40: and past it SIGINT is ignored (closing._keys_at_the_end)
            return False
        if self._console is not None:
            try:
                import ctypes
                ctypes.WinDLL("kernel32").SetConsoleCtrlHandler(self._console, False)
            except Exception:
                pass
            self._console = None
        for sig, old in self._saved.items():
            try:
                signal.signal(sig, old)
            except (ValueError, OSError, TypeError):
                pass
        self._saved = {}
        return False
