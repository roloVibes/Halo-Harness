"""tests.test_security_round8c3 -- 3.6.0.48, batch C3: small hardenings the code scanners' alerts name, and two
docstrings about the session control token made true.

  * alert 31   `halo export -o FILE` writes its copy of a private session log 0600 (POSIX), through privateio
  * alerts 23, 24  Studio's `_send`: a header name or value that holds CR or LF never reaches the wire (a 500)
  * alert 28   the opt-in close trace names a refused program, never its arguments
  * docstrings remote/control_socket.py and remote/registry.py say where the control token is kept

(Alert 48, an Ollama host entry with no name shown by its masked url, is in tests/test_ollama_key_migrate.py; the
secret files of Halo's own, L1136b/c/d, in tests/test_tools_halo_secrets.py.)

Run: python -m tests.test_security_round8c3
"""
from __future__ import annotations

import io
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.config_seed import ConfigHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
SECRET = "pw-" + "k" * 14


@test
def test_export_writes_its_copy_private(ctx: Ctx):
    """`halo export -o FILE` copied a 0600 session log into a file made with the process's default rights (0644 under
    the usual umask); the copy is made 0600 now, through privateio.private_write_text, on every system (no mode bits
    exist on Windows, so the rights are checked on Linux and macOS only)."""
    import contextlib
    from halo_harness import privateio
    from halo_harness.agent.log import SessionLog
    from halo_harness.export_cli import cmd_export
    with ConfigHome() as h:
        h.repo.mkdir(parents=True, exist_ok=True)
        log = SessionLog(h.repo)
        log.append_user([{"type": "text", "text": f"the password is {SECRET}"}])
        out = h.home / "copy.jsonl"
        seen, real = [], privateio.private_write_text
        privateio.private_write_text = lambda p, t: (seen.append(Path(p)), real(p, t))[1]
        old = os.umask(0o022) if os.name != "nt" else None
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = cmd_export(["--cwd", str(h.repo), "-o", str(out)])
        finally:
            privateio.private_write_text = real
            if old is not None:
                os.umask(old)
        ctx.check(f"the export ends 0 and writes the log as JSON lines, got {rc}", rc == 0 and out.is_file()
                  and SECRET in out.read_text(encoding="utf-8"))
        ctx.check(f"the copy is written through privateio.private_write_text, got {seen}", seen == [out])
        if os.name != "nt":
            mode = stat.S_IMODE(out.stat().st_mode)
            ctx.check(f"the copy is 0600, got {oct(mode)}", mode == 0o600)


class _Wire(io.BytesIO):
    pass


def _handler():
    from halo_harness.studio.server import Handler
    h = Handler.__new__(Handler)
    h.wfile, h.request_version, h.command, h.requestline, h.close_connection = _Wire(), "HTTP/1.1", "GET", "GET / HTTP/1.1", False
    h.client_address = ("127.0.0.1", 1)
    return h


@test
def test_send_never_puts_a_line_break_in_a_header(ctx: Ctx):
    """Studio's `_send` put a content type and extra headers on the wire as given; core routes give fixed values, a
    granted pack's route gives its own. A name or value holding CR or LF is answered with a 500 now, none of the given
    headers on the wire; an ordinary answer is sent exactly as before."""
    cases = (("a content type", "text/plain\r\nSet-Cookie: x=1", None),
             ("a header value", "text/plain", {"Content-Disposition": "inline\nSet-Cookie: x=1"}),
             ("a header name", "text/plain", {"X-A\r\nSet-Cookie": "x=1"}))
    for what, ctype, extra in cases:
        h = _handler()
        h._send(200, b"hello", ctype, extra)
        wire = h.wfile.getvalue()
        head = wire.split(b"\r\n\r\n", 1)[0]
        ctx.check(f"{what} with a line break: a 500, no injected header, got {wire[:200]!r}",
                  head.startswith(b"HTTP/1.1 500") and b"Set-Cookie" not in wire and b"hello" not in wire
                  and h._last_status == 500)
    h = _handler()
    h._send(200, b"hello", "text/plain; charset=utf-8", {"Content-Security-Policy": "default-src 'none'"})
    wire = h.wfile.getvalue()
    ctx.check(f"an ordinary answer is sent as given, got {wire[:300]!r}", wire.startswith(b"HTTP/1.1 200")
              and b"Content-Type: text/plain; charset=utf-8\r\n" in wire
              and b"Content-Security-Policy: default-src 'none'\r\n" in wire and wire.endswith(b"\r\n\r\nhello"))


@test
def test_the_close_trace_names_a_refused_program_only(ctx: Ctx):
    """With HALO_CLOSE_TRACE on, a start refused after close() wrote the first two items of its argv (a program
    that takes a secret as its first argument put it in the file); it writes the program only now."""
    from halo_harness import closing
    path = Path(tempfile.mkdtemp(prefix="r8c3-")) / "trace.txt"
    saved, saved_env = closing._STATE["closed"], os.environ.get(closing.TRACE)
    # in a whole run an earlier module's close() leaves this thread marked as the way out, which is never refused
    saved_way = getattr(closing._WAY_OUT, "mine", False)
    os.environ[closing.TRACE] = str(path)
    closing._STATE["closed"] = True
    closing._WAY_OUT.mine = False
    try:
        try:
            closing.before_spawn({"env": None}, ["some-tool", SECRET, "--more"])
            refused = False
        except closing.ClosingRefused:
            refused = True
    finally:
        closing._STATE["closed"] = saved
        closing._WAY_OUT.mine = saved_way
        if saved_env is None:
            os.environ.pop(closing.TRACE, None)
        else:
            os.environ[closing.TRACE] = saved_env
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    ctx.check(f"the start is refused and the trace names the program, not its argument, got {text!r}",
              refused and "refused after close: some-tool" in text and SECRET not in text)


@test
def test_the_control_token_docstrings_say_where_it_is_kept(ctx: Ctx):
    """remote/control_socket.py said the token "is never logged" and remote/registry.py that the file holding it "is
    0600 ... exactly as private as the home directory"; on Windows, the one system where the token is written, the
    file has no mode bits and every program of the user (the session's own agent tools too) can read it."""
    from halo_harness.remote import control_socket, registry
    cs, rg = " ".join(control_socket.__doc__.split()), " ".join(registry.__doc__.split())
    ctx.check(f"control_socket names the live-session list as where the token is kept, got {cs[:900]!r}",
              "never logged" not in cs and "run/sessions.json" in cs and "not isolation" in cs)
    ctx.check(f"registry says Windows has no mode bits for it and who can read it, got {rg[:900]!r}",
              "exactly as private as the home directory" not in rg and "no mode bits" in rg
              and "agent tools" in rg and "not isolation" in rg)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
