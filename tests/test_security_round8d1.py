"""tests.test_security_round8d1 -- 3.6.0.48 (batch D1): a stale ~/.halo/studio.json.

A Studio that ended without closing leaves studio.json. Something else may answer on its port later. `halo studio`
(existing_url), the launches (own_url), `halo studio --stop` (stop) and every API call (api_call) must not open the
browser there with the old token, nor send it the token and the owner proof: the process studio.json names (`pid`
and `pstart`) has to be the one still running. A plain loopback socket stands for the other program; it records any
bytes it is sent. No browser, no network beyond loopback.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8d1-home-"))


class _Listener:
    """A plain loopback program on a port: it accepts and records what it is sent (port_answers sends nothing)."""

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.got: list = []
        self._stop = False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        while not self._stop:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                continue
            try:
                conn.settimeout(1.0)
                data = conn.recv(65536)
                if data:
                    self.got.append(data)
            except OSError:
                pass
            finally:
                conn.close()

    def close(self) -> None:
        self._stop = True
        self.thread.join(timeout=3)
        self.sock.close()


def _dead_pid() -> int:
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def _state() -> Path:
    return Path(tempfile.mkdtemp(prefix="halo-sec8d1-"))


def _write(state: Path, rec: dict) -> Path:
    from halo_harness.studio.server import studio_info_path
    path = studio_info_path(state)
    path.write_text(json.dumps(rec), encoding="utf-8")
    return path


@test
def test_existing_url_refuses_a_port_whose_recorded_process_is_gone(ctx: Ctx):
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    try:
        path = _write(state, {"pid": _dead_pid(), "pstart": "elsewhen", "port": lis.port, "token": "TOKEN-OLD",
                              "owner_salt": "SALT-OLD"})
        url = launch.existing_url(state, "agents")
        ctx.check(f"no URL for another program on the old port, got {url!r}", url == "")
        ctx.check("the stale studio.json is cleared", not path.exists())
    finally:
        lis.close()


@test
def test_existing_url_refuses_a_live_pid_that_is_another_process(ctx: Ctx):
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        _write(state, {"pid": other.pid, "pstart": "a-start-time-that-is-not-its-own", "port": lis.port,
                       "token": "TOKEN-OLD"})
        url = launch.existing_url(state, None)
        ctx.check(f"a reused pid is not the Studio, got {url!r}", url == "")
        ctx.check("the other process is untouched", other.poll() is None)
    finally:
        other.kill()
        other.wait()
        lis.close()


@test
def test_stop_sends_nothing_to_a_port_whose_recorded_process_is_gone(ctx: Ctx):
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    try:
        path = _write(state, {"pid": _dead_pid(), "pstart": "elsewhen", "port": lis.port, "token": "TOKEN-OLD",
                              "owner_salt": "SALT-OLD"})
        ok, note = launch.stop(state)
        ctx.check(f"stop reports no Studio, got {ok} {note!r}", ok is False and "not running" in note)
        ctx.check(f"nothing was sent to the program on the port, got {lis.got!r}", lis.got == [])
        ctx.check("studio.json is cleared", not path.exists())
    finally:
        lis.close()


@test
def test_stop_sends_nothing_when_the_recorded_pid_is_not_a_studio(ctx: Ctx):
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        _write(state, {"pid": other.pid, "pstart": "a-start-time-that-is-not-its-own", "port": lis.port,
                       "token": "TOKEN-OLD", "owner_salt": "SALT-OLD"})
        ok, note = launch.stop(state)
        ctx.check(f"a stale file is reported, got {ok} {note!r}", ok is False and "stale" in note)
        ctx.check(f"nothing was sent, got {lis.got!r}", lis.got == [])
        ctx.check("the other process is untouched", other.poll() is None)
    finally:
        other.kill()
        other.wait()
        lis.close()


@test
def test_api_call_sends_nothing_to_an_unproven_port(ctx: Ctx):
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    try:
        _write(state, {"pid": _dead_pid(), "pstart": "elsewhen", "port": lis.port, "token": "TOKEN-OLD",
                       "owner_salt": "SALT-OLD"})
        got = launch.api_call(state, "GET", "live", timeout=2.0)
        ctx.check(f"no answer, got {got!r}", got is None)
        ctx.check(f"no token was sent, got {lis.got!r}", lis.got == [])
    finally:
        lis.close()


@test
def test_own_url_refuses_an_owned_record_whose_studio_is_gone(ctx: Ctx):
    from halo_harness import closing
    from halo_harness.studio import launch
    lis, state = _Listener(), _state()
    me, me_start = closing.me()
    try:
        _write(state, {"pid": _dead_pid(), "pstart": "elsewhen", "port": lis.port, "token": "TOKEN-OLD",
                       "owner_pid": me, "owner_start": me_start})
        url = launch.own_url(state, None)
        ctx.check(f"no URL, got {url!r}", url == "")
    finally:
        lis.close()


@test
def test_the_recorded_studio_itself_is_still_reused_and_stopped(ctx: Ctx):
    """The ordinary case does not change: studio.json names the process that serves (here this one)."""
    from halo_harness.children import start_time
    from halo_harness.studio import launch
    from halo_harness.studio.server import start_server
    state = _state()
    srv = start_server(port=0, cwd=state.parent / "proj-8d1", state_dir=state)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        _write(state, {"pid": os.getpid(), "pstart": start_time(os.getpid()), "port": srv.server_address[1],
                       "token": srv.token, "owner_salt": srv.owner_salt})
        url = launch.existing_url(state, "agents")
        ctx.check(f"the URL with the token, got {url!r}", url.endswith(f"#t={srv.token}") and "?mode=agents" in url)
        got = launch.api_call(state, "GET", "live", timeout=5.0)
        ctx.check(f"an API call reaches it, got {got!r}", got is not None and got[0] == 200)
        ok, note = launch.stop(state)
        thread.join(timeout=10)
        ctx.check(f"stop asks it to shut down, got {ok} {note!r}", ok is True and note.startswith("stopped Studio"))
        ctx.check("its loop ended", not thread.is_alive())
    finally:
        srv.server_close()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="security round 8 d1 tests"))
