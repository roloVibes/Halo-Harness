"""tests.test_security_round8d_break -- 3.6.0.48, the breaker of tree D: where the fixes of batches D1 and D2 do not
hold. Each test here failed on the tree's code when it was written (fx48-d at 0ed77777).

1. D1 (L882 / STUDIO-1), Windows: the proof that studio.json still names the Studio is its pid plus `pstart`
   (children.same_process). A start time that cannot be read counts as a match, and on Windows a process of
   another account or a service (svchost, WmiPrvSE, ... about half of what runs on a desktop) has a start time
   this account cannot read. A stale studio.json whose pid the system has given to such a process is taken as the
   Studio: `halo studio` gets the URL with the old token, and `--stop` posts the token and the owner proof to
   whatever answers on the port.
2. D2 (O616): a marked keyed host's connection must land on a loopback, private or link-local address
   (providers/http._peer_is_local). A Teredo address (2001:0::/32) is counted as private by Python's ipaddress,
   but it is a tunnel to a public IPv4 machine: a name that rebinds to one passes the check.
No browser, no network beyond loopback, no real model server.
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

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec8dbrk-home-"))


class _Listener:
    """A plain loopback program on a port: it accepts and records what it is sent."""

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


def _unreadable_pid() -> "int | None":
    """A running process of another account or a service: its start time cannot be read from here."""
    from halo_harness.children import pid_running, start_time
    try:
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    import csv
    import io
    for row in csv.reader(io.StringIO(out)):
        try:
            pid = int(row[1])
        except (IndexError, ValueError):
            continue
        if pid > 4 and pid != os.getpid() and pid_running(pid) and start_time(pid) is None:
            return pid
    return None


@test
def test_windows_a_stale_studio_json_whose_pid_is_now_a_service_is_not_the_studio(ctx: Ctx):
    if sys.platform != "win32":
        raise SkipTest("a start time this account cannot read is a Windows case (Linux /proc and macOS ps read every one)")
    from halo_harness.studio import launch
    from halo_harness.studio.server import studio_info_path
    pid = _unreadable_pid()
    if pid is None:
        raise SkipTest("no running process with an unreadable start time was found")
    lis = _Listener()
    state = Path(tempfile.mkdtemp(prefix="halo-sec8dbrk-"))
    rec = {"pid": pid, "pstart": "1000000000.0", "port": lis.port, "token": "TOKEN-OLD", "owner_salt": "SALT-OLD"}
    try:
        studio_info_path(state).write_text(json.dumps(rec), encoding="utf-8")
        url = launch.existing_url(state, "agents")
        ctx.check(f"no URL with the old token for the program on the old port, got {url!r}", "TOKEN-OLD" not in url)
        studio_info_path(state).write_text(json.dumps(rec), encoding="utf-8")
        launch.stop(state)
        sent = [g for g in lis.got if b"TOKEN-OLD" in g]
        ctx.check(f"stop sends the old token to nobody, got {sent[:1]!r}", sent == [])
    finally:
        lis.close()


class _Sock:
    def __init__(self, peer: str):
        self.peer = peer

    def getpeername(self):
        return (self.peer, 11434)


@test
def test_a_teredo_peer_is_not_a_local_landing(ctx: Ctx):
    from halo_harness.providers import http as P
    teredo = "2001:0:4136:e378:8000:63bf:3fff:fdd2"  # Teredo: a tunnel to a public IPv4 address
    ctx.check("a Teredo address is not loopback, private or link-local for a marked keyed host",
              P._peer_is_local(_Sock(teredo)) is False)
    ctx.check("the control: a loopback peer is local", P._peer_is_local(_Sock("127.0.0.1")) is True)


@test
def test_a_teredo_name_does_not_resolve_local(ctx: Ctx):
    """The same address when the host's name is checked before the connection (model.resolves_local)."""
    from halo_harness import model as M
    ctx.check("a Teredo literal is not a local address for a marked keyed host",
              M.resolves_local("2001:0:4136:e378:8000:63bf:3fff:fdd2") is False)
    ctx.check("the control: a loopback literal is local", M.resolves_local("127.0.0.1") is True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="security round 8 d break tests"))
