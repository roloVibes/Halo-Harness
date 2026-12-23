"""tests.test_key_stop_exit -- 3.6.0.40: a stop pressed in the last instant of `halo workflows run` keeps its code.

docs/COMMANDS-workflows.md: "a second stop while it ends ends it at once, still with 1". The run's keyboard guard
(crew/key_stop.py) keeps its handlers to the process's last instant, but after the exit hooks have run the interpreter
takes every signal handler off (the default action is back) and only then takes its modules apart. A SIGINT in that
stretch, some tens of ms, ended the process by the signal itself: its caller read -2, a shell 130. The hosted Linux and
macOS runners showed it now and then as -2 in tests/test_closing_real_halo.py's test of two presses in a row. Since
3.6.0.40 the guard asks closing.py's last exit hook, which runs after the closing procedure, to ignore SIGINT from then
on: the interpreter leaves an ignored signal ignored.

A child Python (the tree on its path, a scratch home) installs the closing procedure, enters and leaves the guard, and
exits with 1. An object it keeps at module level is destroyed while the modules are taken apart, after the handlers
are off, and sends its own process a SIGINT then, as a late key press would. Its exit code must be 1 (-2 on 3.6.0.39),
and nothing it started may be left. The same child without the guard still ends by the signal: the late press really
lands in that stretch (not a vacuous check), and a process that ran no workflow keeps the interpreter's own way.
Linux and macOS only: on Windows the console's own handler takes the key.
Run: python -m tests.test_key_stop_exit
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402
from tests.test_closing import _env  # noqa: E402  (the scratch home and the tree on the path, as its owners get)

test, TESTS = new_registry()

CHILD = r'''
import os, signal, sys, time
signal.signal(signal.SIGINT, signal.default_int_handler)  # as Python sets it at its start, whatever was inherited
from halo_harness import closing
from halo_harness.crew import key_stop
closing.install(sweep_at_start=False)
SENT = sys.argv[1]
if sys.argv[2] == "guard":
    with key_stop.Guard():
        pass  # the run's command (workflows_cli.py): the block ends, then the process exits with the run's code


class Late:
    """Destroyed while the interpreter takes its modules apart: after it took every signal handler off."""

    def __del__(self):
        fd = os.open(SENT, os.O_WRONLY | os.O_CREAT, 0o600)
        os.write(fd, b"sent")
        os.close(fd)
        os.kill(os.getpid(), signal.SIGINT)  # a key pressed at that moment
        time.sleep(0.2)  # the process is still being taken apart: a signal that ends it ends it here


keep = Late()
print(os.environ.get(closing.MARKER, ""), flush=True)
sys.exit(1)
'''


def _child(tmp: Path, case: str) -> dict:
    """One child run: its exit code, its marker, whether its late SIGINT was sent, what it said, what it left."""
    from halo_harness.closing import marker_pids
    sent = tmp / f"sent-{case.replace(' ', '-')}"
    home = tmp / "home"
    (home / ".halo").mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, "-c", CHILD, str(sent), case], env=_env(home), cwd=str(tmp),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60)
    marker = (p.stdout or "").strip().splitlines()[-1:] or [""]
    return {"code": p.returncode, "marker": marker[0], "sent": sent.exists(), "err": (p.stderr or "")[-600:],
            "left": sorted(marker_pids(marker[0])) if marker[0] else None}


@test
def test_a_stop_in_the_last_instant_of_a_workflow_run_leaves_its_exit_code(ctx: Ctx):
    if os.name == "nt":
        raise SkipTest("Linux and macOS only: on Windows the console's own handler takes the key (crew/key_stop.py)")
    tmp = Path(tempfile.mkdtemp(prefix="halo-keystop-exit-"))
    try:
        got = _child(tmp, "guard")
        ctx.check(f"the late SIGINT was sent, after the closing procedure was installed (not vacuous), got {got}",
                  got["sent"] and got["marker"])
        ctx.check(f"the guard's process ends with its own code 1, never by the signal (-2 on 3.6.0.39), got {got}",
                  got["code"] == 1)
        ctx.check(f"nothing it started is left (no process carries its marker), got {got['left']}", got["left"] == [])
        plain = _child(tmp, "no guard")
        ctx.check(f"without the guard the same late SIGINT ends the process by the signal: it lands after the handlers "
                  f"are off, and a process that ran no workflow is as before, got {plain}",
                  plain["sent"] and plain["code"] == -signal.SIGINT)
        ctx.check(f"and nothing of it is left, got {plain['left']}", plain["left"] == [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
