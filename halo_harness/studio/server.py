"""halo_harness.studio.server -- `halo studio`: a loopback-only HTTP server
that serves the Studio page and its JSON API (Halo 2.1.0 round B3).

Security model: binds 127.0.0.1 on a random port (or --port); a per-launch
token goes into the URL fragment the browser opens with and must come back
as `Authorization: Bearer` on every /api call; a request from a non-loopback
peer, or one carrying an Origin that is not this server's own, is refused
before any handler runs, and so is one whose Host header is not this
server's own loopback address and port (a DNS-rebinding page). Nothing is
written outside ~/.halo (and a project's .halo/ when the page chooses project
scope). Stdlib only, like bridge.py.
"""

from __future__ import annotations

import argparse
import hmac
import http.server
import json
import mimetypes
import os
import secrets
import signal
import socket
import sys
import threading
import time
import webbrowser
from typing import Optional
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

STATIC = Path(__file__).resolve().parent / "static"
DIST = STATIC / "dist"      # 3.0.3.0: the React shell's committed build (halo_harness/studio/ui); 3.0.7.0 R2: the only page
SHELL_CSP = ("default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self'; "
             "frame-src 'self' http://127.0.0.1:* http://localhost:*; media-src 'self' blob:; "  # 3.3.9.0 R3: Talk's reply
             "frame-ancestors 'self'")  # 3.3.14.0 R1 (#32): no other page frames the shell (X-Frame-Options too)
# 3.0.7.0 R2: the classic page (static/legacy) is gone; a checkout without a build gets this one line at `/`
NO_BUILD = (b"<!doctype html><meta charset=\"utf-8\"><title>Halo Studio</title>"
            b"<p>Build the Studio UI first: <code>cd halo_harness/studio/ui &amp;&amp; npm ci &amp;&amp; npm run build</code> "
            b"(docs/DEVELOPMENT.md).</p>")
LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")
SLOW_ENV = "HALO_STUDIO_SLOW_MS"  # 3.3.0.0 R7: a test's slow box (docs/DEVELOPMENT.md "A slow box"); never set outside tests


def slow_ms_from_env() -> int:
    """`HALO_STUDIO_SLOW_MS` as whole ms (0 when unset or not a number): every API answer and every live-feed frame
    waits that long before it is written, so a test sees the order of events a loaded CI runner shows."""
    try:
        return max(0, min(10_000, int(os.environ.get(SLOW_ENV) or 0)))
    except ValueError:
        return 0


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    # 3.4.1.0 R6: on POSIX, SO_REUSEADDR lets Studio serve again on its port right after it stopped (a connection it
    # closed sits in TIME_WAIT there for a minute) and never lets two listeners share one; on Windows it would, so
    # there server_bind sets SO_EXCLUSIVEADDRUSE instead (tests/test_studio_rebind.py).
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, addr, handler, *, token: str, cwd: Path, state_dir: Path, slow_ms: int = 0):
        self.token, self.cwd, self.state_dir = token, cwd, state_dir
        self.slow_ms = max(0, int(slow_ms or 0))  # 3.3.0.0 R7: the latency flag (slow_ms_from_env)
        self.owner_salt = secrets.token_urlsafe(18)  # 3.3.14.0 R1 (#4): the owner proof's salt (studio/owner_proof.py)
        self.events = None  # studio.events.EventBridge, made by the first /api/events
        self.events_lock = threading.Lock()
        self.files_watch = None  # 3.2.2.0 R6: studio/files_live.py Watcher, started by start_server
        self.steward_job = None  # 3.3.4.0 R4: ollama_steward/job.py StewardJob, started by start_server
        self.steward_synced = threading.Event()  # 3.6.0.0 R13: set each time the steward's switch was applied
        self.steward_lines: list = []  # ... and what it said (a thread still alive after the bound)
        self.timings = None  # 3.6.0.0 R14: studio/timings.py Timings (phases, first requests, CPU), set by start_server
        super().__init__(addr, handler)

    def server_close(self):
        if getattr(self, "live_watch", None) is not None:  # 3.0.5.0 R4: studio/live_watch.py
            self.live_watch.stop()
        if getattr(self, "files_watch", None) is not None:  # 3.2.2.0 R6: studio/files_live.py
            self.files_watch.stop()
        if getattr(self, "steward_job", None) is not None:  # 3.3.4.0 R4: the Ollama steward's job
            self.steward_job.stop()
        if getattr(self, "local_tap_stop", None) is not None:  # 3.3.5.0 R1: the Local tab's traffic and sampler
            self.local_tap_stop()
            from halo_harness.ollama_steward.resources import want
            want(self.state_dir, "tab", False)
        try:  # 3.6.0.28 P1: a planner turn's wait ends with Studio and says so (crew/planner_job.py)
            from halo_harness.crew.planner_job import stop_all as _plans_stop
            _plans_stop()
        except Exception:
            pass
        try:  # 3.3.5.0 R5: the local servers this Studio started stop with it unless kept (providers/local_server.py)
            from halo_harness.providers.local_runtime import stop_all_managed_servers_except_kept
            stop_all_managed_servers_except_kept(self.state_dir)
        except Exception:
            pass
        if self.events is not None:
            self.events.close()
        super().server_close()

    def handle_error(self, request, client_address):
        """A browser that went away mid-answer (the tab closed, Chrome quit) is not an error worth a traceback:
        the write raised ConnectionAbortedError or ConnectionResetError (Windows), BrokenPipeError (Linux). Printed
        from a daemon handler thread at interpreter exit, that traceback crashed a Chrome test driver (bd9b607's
        tag run). Every other error prints as before."""
        if isinstance(sys.exc_info()[1], (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        from halo_harness.http_bind import bind_no_lookup  # 3.6.0.0: no reverse name lookup before listen()
        bind_no_lookup(self)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, fmt, *args):  # quiet unless HALO_STUDIO_LOG is set; 3.3.14.0 R1 (#33): `t=...`, `k=...`
        if os.environ.get("HALO_STUDIO_LOG"):
            from halo_harness.studio.owner_proof import redact
            sys.stderr.write("%s - %s\n" % (self.address_string(), redact(fmt % args)))

    # -- plumbing ---------------------------------------------------------------
    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        if any("\r" in str(x) or "\n" in str(x) for kv in [("", ctype), *(extra or {}).items()] for x in kv):
            # 3.6.0.48 (code scanning alerts 23, 24): a header name or value that holds CR or LF (a granted pack's own
            # content type or header) never reaches the wire: the answer is a 500 with none of those headers
            status, ctype, extra = 500, "application/json; charset=utf-8", None
            body = json.dumps({"error": "a header of this answer holds a line break"}).encode("utf-8")
        self._last_status = status  # 3.6.0.0 R14: the timings line's status
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if status >= 400:  # a refused request may leave its body unread: do not parse it as the next request line
            self.close_connection = True
            self.send_header("Connection", "close")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, obj) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

    def _own_origin(self) -> set:
        port = self.server.server_address[1]
        return {f"http://127.0.0.1:{port}", f"http://localhost:{port}", f"http://[::1]:{port}"}

    def _local_only(self) -> bool:
        """Loopback peer and a Host header that names this server (127.0.0.1, localhost or [::1] on its own port)."""
        if self.client_address[0] not in LOOPBACK:
            self._json(403, {"error": "studio only answers the local machine"})
            return False
        host = (self.headers.get("Host") or "").strip().lower()
        name, _, port = host.rpartition(":") if not host.endswith("]") else (host, "", "")
        if name not in ("127.0.0.1", "localhost", "[::1]") or port != str(self.server.server_address[1]):
            self._json(403, {"error": "studio only answers its own address: open the URL `halo studio` printed"})
            return False
        return True

    def _drain(self) -> None:
        """Read the request's body before a refusal is sent: a 401 / 403 sent with the body unread aborts the client's
        connection on Windows (it sees a reset, not the answer), and a kept connection reads the body as its next request."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            n = 0
        try:  # a length that is no length (negative) reads nothing: read(-1) would wait for the connection's end
            self.rfile.read(max(0, min(n, 4_000_000)))
        except Exception:
            pass

    def _guard(self, query_token: bool = False) -> bool:
        """Loopback peer and Host, own Origin (when one is sent), the launch token. `query_token` (3.3.13.0 R2, a
        GET of a pack's routes: an iframe or an image sends no header) takes that pack's key from `?k=` instead
        (3.3.14.0 R1, #5: never the launch token in a URL; studio/owner_proof.py)."""
        if not self._local_only():
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in self._own_origin():
            self._drain()
            self._json(403, {"error": "foreign origin"})
            return False
        auth = self.headers.get("Authorization", "")
        presented = auth[7:] if auth.startswith("Bearer ") else ""
        if not presented and query_token:
            from halo_harness.studio.owner_proof import raw_key_ok
            if raw_key_ok(self.path, self.server.token, self.command):
                return True
        if not presented or not hmac.compare_digest(presented, self.server.token):
            self._drain()
            self._json(401, {"error": "missing or wrong studio token: open the URL `halo studio` printed"})
            return False
        return True

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        path = urlsplit(self.path).path
        limit = 22_000_000 if path.endswith("/command") else 4_000_000  # 3.3.6.0 R6: a steer's image (session_eyes_api)
        if path.startswith("/api/packs/"):  # 3.3.13.0 R2: a pack's routes module may raise it for its prefix (MAX_BODY)
            from halo_harness.studio.packs_routes import max_body
            limit = max_body(path, self.server)
        if n > limit:
            raise ValueError("body too large")
        data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        return data if isinstance(data, dict) else {"value": data}

    # -- routing ----------------------------------------------------------------
    def _api(self, method: str) -> None:
        from halo_harness.studio.api import Request, dispatch
        if not self._guard(query_token=method == "GET" and self.path.startswith("/api/packs/")):
            return
        parts = urlsplit(self.path)
        path = unquote(parts.path)[len("/api/"):]
        from halo_harness.studio.owner_proof import NEEDS_OWNER, owner_ok, refused  # 3.3.14.0 R1 (#4); 3.4.1.2: every write
        if refused(self, method, path):  # but a running pack's own routes (studio/owner_proof.py PACK_PAGE)
            self._drain()
            return self._json(403, {"error": NEEDS_OWNER})
        if method == "POST" and path == "shutdown" and owner_ok(self):  # `halo studio --stop` (launch.cli_headers)
            self._json(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
        try:
            body = self._body() if method in ("POST", "PUT", "PATCH") else {}
        except ValueError as e:
            self._json(400, {"error": f"bad JSON body: {e}"})
            return
        req = Request(method=method, path=path, query=query, body=body, cwd=self.server.cwd, state_dir=self.server.state_dir,
                      server=self.server, owner=owner_ok(self))  # 3.4.1.2: the handlers' own check (owner_proof.owner_only)
        try:
            status, obj = dispatch(req)
        except Exception as e:  # a handler bug must never take the server down
            status, obj = 500, {"error": f"{type(e).__name__}: {e}"}
        if getattr(self.server, "slow_ms", 0):  # 3.3.0.0 R7: the answer is ready (any write done), the page sees it late
            time.sleep(self.server.slow_ms / 1000)
        from halo_harness.studio.raw_body import RawBody  # 3.0.5.0 R4: a recording's HTML, not JSON
        if isinstance(obj, RawBody):
            return self._send(status, obj.body, obj.ctype, obj.headers)
        self._json(status, obj)

    def _static(self) -> None:
        """Everything from static/dist (the shell). 3.0.7.0 R2: there is no
        classic page any more; a checkout without a build answers `/` with
        one line saying how to build the UI."""
        if not self._local_only():
            return
        if "o" in parse_qs(urlsplit(self.path).query):  # fx studio batch 2: a browser's one-time link (open_link.py)
            from halo_harness.studio.open_link import answer
            return answer(self)
        rel = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        frame = {"X-Frame-Options": "SAMEORIGIN", "Cross-Origin-Opener-Policy": "noopener-allow-popups"}  # #32; 3.4.1.2
        if not (DIST / "index.html").is_file():
            if rel == "index.html":
                self._send(200, NO_BUILD, "text/html; charset=utf-8", {"Content-Security-Policy": SHELL_CSP, **frame})
            else:
                self._json(404, {"error": "not found: the Studio UI is not built (docs/DEVELOPMENT.md)"})
            return
        if any(c in rel for c in "\\:\x00"):  # 3.6.0.46: a share or drive name is refused before resolve() (UNC)
            self._json(404, {"error": "not found"})
            return
        cand = (DIST / rel).resolve()
        if DIST.resolve() not in cand.parents or not cand.is_file():
            self._json(404, {"error": "not found"})
            return
        ctype = mimetypes.guess_type(str(cand))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        body, csp = cand.read_bytes(), SHELL_CSP
        if cand.name == "index.html":  # 3.1.4.0 R2: the page learns this harness's newest live session first
            from halo_harness.studio.session_open import boot_html
            body = boot_html(body, cwd=self.server.cwd, state_dir=self.server.state_dir)  # 3.2.1.0 R1: + the pack sections
            from halo_harness.studio.setup_check_state import boot_attrs
            body = boot_attrs(body, self.server.state_dir)  # 3.3.0.0 R3: no provider set up yet: the page opens on Setup
            # (3.3.3.0 R1: until Setup's Done was pressed)
            from halo_harness.studio.theme_boot import theme_attr, theme_csp
            body = theme_attr(body)  # 3.3.12.0 R1: the first paint in the saved palette (`theme`), else "auto"
            csp = theme_csp(SHELL_CSP, body)  # 3.3.12.0 R2: a pack palette's first-paint rule, allowed by its hash
            from halo_harness.studio.shell_assets import shell_page  # 3.6.0.0 R0a: + its own studio.js load (the boot hop)
            body = shell_page(body, self)  # 3.3.14.0 R1 (#4): the owner proof's salt, read once by lib/owner.ts
        self._send(200, body, ctype, {"Content-Security-Policy": csp, **frame})

    def do_GET(self):
        if urlsplit(self.path).path == "/api/events":  # streams: before the JSON dispatch
            from halo_harness.studio.events import serve_sse
            serve_sse(self)
        elif self.path.startswith("/api/pack/") and "k" in parse_qs(urlsplit(self.path).query) and not self.headers.get("Authorization"):
            # 3.2.0.0 R3: a pack's bundle module -- an import() sends no header; 3.3.14.0 R1 (#5): its pack's key in ?k=
            from halo_harness.studio.packs_studio_api import serve_module
            serve_module(self)
        else:
            from halo_harness.studio.timings import timed  # 3.6.0.0 R14: wall + CPU of the first requests
            timed(self, self.command, lambda: self._api("GET") if self.path.startswith("/api/") else self._static())

    def do_HEAD(self):
        self.do_GET()

    def _timed_api(self, method: str) -> None:
        from halo_harness.studio.timings import timed
        timed(self, method, lambda: self._api(method))

    def do_POST(self):
        self._timed_api("POST")

    def do_PUT(self):
        self._timed_api("PUT")

    def do_PATCH(self):
        self._timed_api("PATCH")

    def do_DELETE(self):
        self._timed_api("DELETE")


# -- the command ------------------------------------------------------------------

def studio_info_path(state_dir: Path) -> Path:
    return Path(state_dir) / "studio.json"


def start_server(*, port: int = 0, cwd: Path, state_dir: Path, token: str | None = None, slow_ms: Optional[int] = None,
                 timings=None) -> _Server:
    """`slow_ms` (3.3.0.0 R7): the latency flag; None reads `HALO_STUDIO_SLOW_MS`. `timings` (3.6.0.0 R14): the
    command's studio/timings.py Timings (`--timings`), else a quiet one (GET studio/timings still answers)."""
    token = token or secrets.token_urlsafe(24)
    server = _Server(("127.0.0.1", port), Handler, token=token, cwd=cwd, state_dir=state_dir,
                     slow_ms=slow_ms_from_env() if slow_ms is None else slow_ms)
    from halo_harness.studio.timings import Timings
    server.timings = timings if timings is not None else Timings(False)
    from halo_harness.studio.files_live import watch  # 3.2.2.0 R6: `files_changed` when a lineup, bio, config or layout moves
    watch(server)
    start_steward(server)
    start_local_tap(server)
    from halo_harness.studio.catalog_env import refresh_in_background  # 3.6.0.41: stale catalogs, as the TUI's launch
    server.catalog_refresh = refresh_in_background(state_dir, cwd)
    from halo_harness.guest import sweep_dead
    sweep_dead()  # 3.6.0.25 G: what a Claude Code bridge ended hard left
    return server


def start_local_tap(server: _Server) -> None:
    """3.3.5.0 R1: every ledger line and server event written for this home is a `traffic` frame on the live feed
    (ollama_steward/ledger_tap.py; studio/local_traffic.py), a member's resources samples a `resources` frame."""
    try:
        from halo_harness.ollama_steward import ledger_tap
        from halo_harness.studio.events import bridge_for
        from halo_harness.studio.local_traffic import tap
        server.local_tap_stop = ledger_tap.listen(server.state_dir, tap(lambda f: bridge_for(server).publish_local(f)))
    except Exception:
        server.local_tap_stop = None


_STEWARD_SYNC = threading.Lock()


def sync_steward(server) -> list:
    """3.6.0.0 R13: `ollama.steward.job` applied at once -- Settings' switch and `halo config set` (seen by the
    files watcher) start the job or stop it, its threads with it, without a restart."""
    lines: list = []
    with _STEWARD_SYNC:  # the Settings request and the files watcher both react to one write: one at a time
        try:
            from halo_harness.ollama_steward.job import sync
            from halo_harness.studio.events import bridge_for
            server.steward_job, lines = sync(getattr(server, "steward_job", None), server.state_dir, where="studio",
                                             publish=lambda frame: bridge_for(server).publish_local(frame))
        except Exception as e:
            lines = [f"the steward's switch did not apply: {type(e).__name__}: {e}"]
    for line in lines:  # said, never swallowed: a thread still alive after the bound
        import logging
        logging.getLogger("bridge").warning("studio: %s", line)
    server.steward_lines = lines
    synced = getattr(server, "steward_synced", None)
    if synced is not None:
        synced.set()  # the switch's result is ready (tests and callers wait on this, not on the clock)
    return lines


def start_steward(server: _Server) -> None:
    """3.3.4.0 R4: the Ollama steward's job for this state dir (none when `ollama.steward.job` is false, background
    reads are off, or another process runs it); its `steward` frames reach the live feed."""
    try:
        from halo_harness.ollama_steward.job import start_for
        from halo_harness.studio.events import bridge_for
        server.steward_job = start_for(server.state_dir, where="studio",
                                       publish=lambda frame: bridge_for(server).publish_local(frame))
    except Exception:
        server.steward_job = None


STUDIO_SECTIONS = ("session", "agents", "local", "packs", "setup", "settings")  # 3.0.4.0 .. 3.3.5.0 R1; 3.3.13.0 R2: design is the design pack's (studio/modes.py); 3.3.16.0 R1: Agents took in Team, Roles and Orchestra; R2: and Fleet (six core sections)
STUDIO_MODES = STUDIO_SECTIONS + ("roles", "orchestra", "team")  # 3.3.16.0 R1/R2: the old words stay doors to Agents' views (studio/agents_door.py)


def url_for(server: _Server, mode: Optional[str] = None, edit: Optional[str] = None) -> str:
    """The page URL with the per-launch token. `mode` (a section, or an old word Agents took in) lands in the query so
    the page opens straight into it, ahead of the saved mode; the token stays in the fragment. `edit` (3.1.1.0 R3,
    studio/edit_target.py: bio:<name>, lineup:<name>, team) adds `&edit=` and picks the mode."""
    from halo_harness.studio.launch import _query
    query = _query(mode, edit)
    return f"http://127.0.0.1:{server.server_address[1]}/{query}#t={server.token}"


_BACKGROUND: dict = {}


def ensure_background(*, cwd: Path, state_dir: Path, open_browser: bool = True, mode: Optional[str] = None) -> str:
    """`/studio` from a live session: start the server in a daemon thread of
    THIS process once (a second call reuses it) and return the URL. The
    server dies with the session; nothing is left behind."""
    srv = _BACKGROUND.get("server")
    if srv is None:
        srv = start_server(port=0, cwd=cwd, state_dir=state_dir)
        threading.Thread(target=srv.serve_forever, name="halo-studio", daemon=True).start()
        _BACKGROUND["server"] = srv
        from halo_harness.closing import on_close  # 3.6.0.0 R10: the session's Studio says goodbye as it closes
        on_close(lambda: (say_goodbye(srv), end_sessions_here()))
    url = url_for(srv, mode)
    if open_browser:
        from halo_harness.studio.launch import _open  # 3.6.0.0 R10: the browser carries no Halo marker
        _open(url)
    return url


def cmd_studio(argv: list) -> int:
    parser = argparse.ArgumentParser(prog="halo studio", description="Open Halo Studio, the browser GUI: this session live, your agents, workflows and maps, every harness, the local models, packs, Setup and Settings.")
    parser.add_argument("--mode", default=None, metavar="SECTION", help="open straight into session, agents, local, packs, setup, settings, or a pack's section <pack id>--<section>; glance: the phone-width page (default: the mode you used last; the old words roles, orchestra and team open Agents on its Map)")
    parser.add_argument("--port", type=int, default=0, help="port to listen on (default: a free one)")
    parser.add_argument("--no-open", action="store_true", help="print the URL, do not open a browser")
    parser.add_argument("--cwd", default=None, help="the project directory for project-scope files (default: the current directory)")
    parser.add_argument("--stop", action="store_true", help="stop the Studio running for this home, whichever launch started it (a Studio closes with its launch: docs/PROCESSES.md)")
    parser.add_argument("--edit", default=None, metavar="TARGET", help="open Studio on agent:<name> (Agents -> 1 · Agents, its form), workflow:<name> (2 · Workflows), map:<name> (3 · Map), setup[:<block>], settings[:<group>] or local[:<page>]; the old bio:, lineup: and team open the tab that replaced them; a Studio already running for this home opens it in its open page")
    parser.add_argument("--session", nargs="?", const="", default=None, metavar="ID", help="open the Session dashboard on this harness's session ID (a prefix will do; omitted: the newest live one): its map, activity, attention, agent and cost")
    parser.add_argument("--prompt", action="store_true", help="with --session (or alone: the newest live session): open its Prompt panel with the keyboard in the box, to type into the session as in the terminal")
    parser.add_argument("--timings", action="store_true", help="print, as they happen, the wall and CPU time of each start phase, of the first 40 requests and of the process at 5, 10, 30 and 60 s (`timings:` lines; HALO_STUDIO_TIMINGS=<file> writes them to a file)")
    args = parser.parse_args(argv)
    from halo_harness.studio.timings import Timings  # 3.6.0.0 R14
    timings = Timings(args.timings)
    timings.phase("command started")
    if args.prompt and args.session is None:  # 3.3.11.0 R1: --prompt alone is --session --prompt
        args.session = ""
    edit = None
    if args.edit and args.session is not None:
        print("halo studio: --edit and --session each open one thing: pick one", file=sys.stderr)
        return 2
    if args.edit:  # 3.1.1.0 R3: Studio is the editor of bios and lineups
        from halo_harness.studio.edit_target import parse
        edit, why = parse(args.edit)
        if edit is None:
            print(f"halo studio: --edit: {why}", file=sys.stderr)
            return 2
        args.mode = edit.mode
    if args.session is not None:  # 3.1.4.0 R2: the Session dashboard, on the session asked for or the newest live one
        from halo_harness.studio.session_open import cli_target
        edit, note = cli_target(args.session, prompt=args.prompt)
        args.mode = "session"
        if note:
            print(f"halo studio: {note}")
    from halo_harness.providers.config import default_state_dir
    state_dir = Path(default_state_dir())
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    if args.mode and not args.edit and args.session is None:  # 3.3.13.0 R2: a core section or a running pack's own
        from halo_harness.studio.modes import check, door_line
        args.mode, why = check(args.mode, cwd=cwd, state_dir=state_dir)
        if args.mode is None:
            print(f"halo studio: --mode: {why}", file=sys.stderr)
            return 2
        for line in filter(None, [door_line(args.mode)]): print(f"halo studio: {line}")  # noqa: E701  3.3.16.0 R1: an old word's new door
    from halo_harness.studio.launch import existing_url, stop
    if args.stop:
        ok, note = stop(state_dir)
        print(f"halo studio: {note}")
        return 0 if ok else 1
    from halo_harness.closing import owner
    started_for = owner()[0]  # 3.6.0.0 R10: a Studio a launch started serves that launch, never another's Studio
    if edit is not None and not args.port and not started_for and existing_url(state_dir, args.mode):
        from halo_harness.studio.edit_open import describe, open_edit
        print(describe(open_edit(edit, cwd=cwd, state_dir=state_dir, open_browser=not args.no_open)))
        return 0
    running = "" if started_for else existing_url(state_dir, args.mode)
    if running and not args.port:  # 3.0.2.0: one Studio per machine -- reuse it
        from halo_harness.studio.glance_door import note  # 3.4.1.0 R4: `--mode glance` says how a phone reaches it
        print(f"Halo Studio is already running at {running}\nhalo studio --stop stops it.{note(running, args.mode)}")
        if not args.no_open:
            from halo_harness.studio.launch import _open  # 3.6.0.0 R10: the browser carries no Halo marker
            _open(running)
        return 0
    try:
        server = start_server(port=args.port, cwd=cwd, state_dir=state_dir, timings=timings)
        timings.phase("server bound")
    except OSError as e:
        print(f"halo studio: cannot bind 127.0.0.1:{args.port or 'auto'}: {e}", file=sys.stderr)
        return 1
    url = url_for(server, args.mode, edit.text if edit is not None else None)
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        from halo_harness.privateio import write_private_atomic
        from halo_harness.children import start_time
        # 3.2.2.0 R3: `pstart` lets a stop (a quit, `halo update`, `--stop`) prove this pid is still this Studio.
        write_private_atomic(studio_info_path(state_dir),
                             json.dumps({"pid": os.getpid(), "port": server.server_address[1], "token": server.token,  # 3.4.1.2:
                                         "pstart": start_time(os.getpid()), "owner_salt": server.owner_salt,  # + the salt
                                         **_owner_record()}))  # 3.6.0.0 R10: the launch it belongs to (closing.py)
    except OSError:
        pass
    from halo_harness.studio.glance_door import over_ssh  # 3.4.1.0 R4: + the glance's phone line (studio/glance_door.py)
    print(f"Halo Studio is at {url}\n{over_ssh(server.server_address[1], args.mode)}", flush=True)  # 3.4.0.1 (1): at once
    print("Ctrl+C stops it (from another shell: halo studio --stop).", flush=True)
    timings.phase("address printed")
    timings.watch(lambda: server.socket.fileno() != -1)
    opener = None
    if not args.no_open:
        try:
            from halo_harness.studio.launch import _open  # 3.6.0.0 R10: the browser carries no Halo marker
            opener = threading.Timer(0.3, lambda: _open(url))
            opener.daemon = True  # fx studio: a browser still starting never holds Ctrl+C's exit up
            opener.start()
        except Exception:
            pass
    def _on_term(*_a):
        raise KeyboardInterrupt
    try:
        signal.signal(signal.SIGTERM, _on_term)  # a plain `kill` also reaches the finally below
    except (ValueError, OSError):
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstudio stopped")
    finally:
        if opener is not None:  # fx jb3: a Ctrl+C before the browser opened: it never opens
            opener.cancel()
        say_goodbye(server)
        end_sessions_here()
        server.server_close()
        _clear_own_info(state_dir)
    return 0


def say_goodbye(server) -> None:
    """3.6.0.0 R10: Studio is closing for good: every open page hears it on the live feed (`studio_stopped`), says
    "Studio has stopped" and stops asking (ui/src/lib/api.ts). A silence without it is a blip the page rides out."""
    try:
        import time as _t
        from halo_harness.studio.events import bridge_for
        bridge_for(server).publish_local({"session_id": "studio", "event": "studio_stopped", "ts": _t.time(), "data": {}})
        _t.sleep(0.3)  # the frame reaches the open streams before the sockets close
    except Exception:
        pass


def end_sessions_here() -> None:
    """fx studio: the sessions this Studio's New session started close with it: their own shutdown first, one line."""
    try:
        from halo_harness.studio.sessions_new_api import end_started, ended_line
        line = ended_line(end_started())
        if line:
            print(line, file=sys.stderr, flush=True)
    except Exception:
        pass


def _owner_record() -> dict:
    """3.6.0.0 R10: the Halo that started this Studio (`HALO_OWNER_WATCH`); one a person started on its own (`halo
    studio` in a terminal) is its own owner, so it is never taken for an orphan while it runs (judge item 2)."""
    from halo_harness.closing import me, owner
    pid, start = owner()
    if not pid:
        pid, start = me()
    return {"owner_pid": pid, "owner_start": start}


def _clear_own_info(state_dir: Path) -> None:
    """studio.json goes only when it is still this Studio's (another Studio of the home may have written its own)."""
    path = studio_info_path(state_dir)
    try:
        if json.loads(path.read_text(encoding="utf-8")).get("pid") != os.getpid():
            return
    except (OSError, ValueError, AttributeError):
        pass
    try:
        path.unlink()
    except OSError:
        pass
