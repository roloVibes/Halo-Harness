"""tests.test_security_round8d2 -- 3.6.0.48 (batch D2): model servers Halo starts for this machine; a keyed host
marked for hand-outs.

L902 / LF-2: a llama-server Halo starts on loopback (`halo local serve` and the Local tab's start) and FreeToken
without --lan had no key, so another account on the machine, or a browser page that reaches loopback, could use
them. Now each gets a fresh key in a private file (llama-server: --api-key-file; FreeToken: its key variable), the
registry row says where the file is, and Halo's own clients (the resolver, the /v1/models and /props probes, the
status read of /slots) send it. A server Halo did not start is sent nothing. No model server and no engine process
runs here: Popen is a stand-in that records the command line and the environment; the "server" the clients reach
is an in-process loopback listener that answers the way llama-server does with a key (only /health and /v1/models
open).

O616: a host with a key he marked for hand-outs is local by a lookup when the job starts; the connection looked the
name up again. Now, inside a hand-out worker, the connection to such a host must land on a loopback, private or
link-local address, checked on the socket before a byte is sent (each reconnect too), and it goes direct, never
through a proxy. A stand-in resolver says 127.0.0.1 for the check and a stand-in socket reports a public peer.
"""
from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_VARS = ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR", "BRIDGE_TEST_NO_BACKGROUND_NET", "HALO_HAND_OUT_WORKER",
         "D2_DOOR_WORD", "HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "NO_PROXY", "no_proxy",
         "HALO_SECRET_FREETOKEN_API_KEY", "HALO_ENV_FILE")


class _Home:
    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in _VARS}
        for k in _VARS:
            os.environ.pop(k, None)
        self.root = Path(tempfile.mkdtemp(prefix="sec8d2-")).resolve()
        os.environ.update(BRIDGE_TEST_HOME=str(self.root), BRIDGE_TEST_NO_BACKGROUND_NET="1")
        self.state = self.root / ".halo"
        self.state.mkdir()
        self.gguf = self.root / "models" / "Tiny-1B-Q4_K_M.gguf"
        self.gguf.parent.mkdir()
        self.gguf.write_bytes(b"GGUF" + b"\0" * 64)
        return self

    def config(self, **cfg):
        (self.state / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class _Proc:
    """A stand-in child: it records nothing itself; `exit_with` makes it have exited with that code."""
    n = 0

    def __init__(self, argv, exit_with=None):
        _Proc.n += 1
        self.pid = 4_000_000 + _Proc.n
        self.argv = list(argv)
        self.returncode = exit_with

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode


class _Popen:
    """Records each call's argv and env; `first_says` is written to the child's stdout file and the first child has
    exited (a build that refuses an argument). Only the server's starts are kept (argv[0] is the test's program
    word); another child Halo starts beside it (the home watch) gets a stand-in too and is not recorded."""

    SERVERS = ("llama-server", "ft")

    def __init__(self, first_says: str = ""):
        self.calls: list = []
        self.first_says = first_says

    def __call__(self, argv, **kw):
        if not argv or argv[0] not in self.SERVERS:
            return _Proc(argv)
        self.calls.append({"argv": list(argv), "env": dict(kw.get("env") or {})})
        if self.first_says and len(self.calls) == 1:
            out = kw.get("stdout")
            if hasattr(out, "write"):
                out.write(self.first_says.encode("utf-8"))
                out.flush()
            return _Proc(argv, exit_with=1)
        return _Proc(argv)


class _patched:
    def __init__(self, obj, name, value):
        self.obj, self.name, self.value = obj, name, value

    def __enter__(self):
        self.old = getattr(self.obj, self.name)
        setattr(self.obj, self.name, self.value)
        return self.value

    def __exit__(self, *exc):
        setattr(self.obj, self.name, self.old)


def _no_registry_noise():
    """Popen's stand-in has no real pid: the registry's helpers that read a process are made harmless."""
    from halo_harness.providers import local_runtime as R
    return [_patched(R, "_register_popen", lambda p: None), _patched(R, "_forget_popen", lambda p: None)]


# ---------------------------------------------------------------------------------------------------------------
# L902 / LF-2


@test
def test_a_llama_server_halo_starts_on_loopback_reads_a_key_from_a_private_file(ctx: Ctx):
    from halo_harness import subprocess_safe
    from halo_harness.providers import local_server as S
    from halo_harness.providers.local_runtime import load_registry
    with _Home() as h:
        h.config(huggingface={"model_dirs": [str(h.gguf.parent)]})
        pop = _Popen()
        a, b = _no_registry_noise()
        with _patched(subprocess_safe, "Popen", pop), a, b:
            info = S.start(h.gguf, runtime="llama-server", window=4096, ngl=99, state_dir=h.state, wait_s=0,
                           prefix=["llama-server"])
        argv = pop.calls[0]["argv"] if pop.calls else []
        ctx.check(f"started, got {info.ok} {info.say!r}", info.ok and pop.calls)
        ctx.check(f"--api-key-file on the command line, got {argv}", "--api-key-file" in argv)
        kf = Path(argv[argv.index("--api-key-file") + 1]) if "--api-key-file" in argv else None
        key = kf.read_text(encoding="utf-8").strip() if kf and kf.is_file() else ""
        ctx.check(f"the key file holds one key, got {kf}", len(key) >= 24 and "\n" not in key)
        if os.name == "posix" and kf:
            ctx.check(f"the key file is 0600, got {oct(kf.stat().st_mode & 0o777)}", kf.stat().st_mode & 0o777 == 0o600)
        row = next((e for e in load_registry(h.state) if e.get("id") == info.id), {})
        ctx.check(f"the registry row says where the key is, got {row.get('key_file')}", row.get("key_file") == str(kf))
        said = json.dumps([row, info.argv, (Path(info.log).read_text(encoding="utf-8") if info.log else "")])
        ctx.check("the key itself is in no command line, row or log", bool(key) and key not in said)
        ctx.check("still bound to 127.0.0.1", argv[argv.index("--host") + 1] == "127.0.0.1" if "--host" in argv else False)


@test
def test_a_build_without_api_key_file_is_started_once_more_with_the_key(ctx: Ctx):
    from halo_harness import subprocess_safe
    from halo_harness.providers import local_server as S
    from halo_harness.providers.local_runtime import load_registry
    with _Home() as h:
        h.config(huggingface={"model_dirs": [str(h.gguf.parent)]})
        pop = _Popen(first_says="error: invalid argument: --api-key-file\n")
        a, b = _no_registry_noise()
        with _patched(subprocess_safe, "Popen", pop), a, b:
            info = S.start(h.gguf, runtime="llama-server", window=4096, ngl=99, state_dir=h.state, wait_s=0,
                           prefix=["llama-server"])
        ctx.check(f"two starts, got {len(pop.calls)}", len(pop.calls) == 2)
        second = pop.calls[1]["argv"] if len(pop.calls) == 2 else []
        row = next((e for e in load_registry(h.state) if e.get("id") == info.id), {})
        kf = Path(row.get("key_file") or "")
        key = kf.read_text(encoding="utf-8").strip() if row.get("key_file") and kf.is_file() else ""
        ctx.check(f"the second gives the key with --api-key, got {second}",
                  "--api-key" in second and key and second[second.index("--api-key") + 1] == key)
        ctx.check(f"the row's command line hides it, got {row.get('cmdline')}",
                  bool(key) and key not in json.dumps(row) and "***" in (row.get("cmdline") or []))
        ctx.check(f"the row keeps the key file for Halo's own clients, got {row.get('key_file')}", bool(key))
        ctx.check(f"the answer says the key is on the command line, got {info.say!r}", "--api-key" in info.say)


@test
def test_halo_local_serve_gives_its_llama_server_a_key_file_and_records_it(ctx: Ctx):
    from halo_harness import subprocess_safe
    from halo_harness.providers import local_runtime as R
    with _Home() as h:
        pop = _Popen()
        a, b = _no_registry_noise()
        with _patched(subprocess_safe, "Popen", pop), a, b, _patched(R, "_wait_ready", lambda *x, **k: (True, False)):
            entry, why = R.start_managed_server(model="Tiny-1B-Q4_K_M", runtime="llama-server",
                                                binary_argv=["llama-server"], model_path=h.gguf, state_dir=h.state)
        argv = pop.calls[0]["argv"] if pop.calls else []
        ctx.check(f"started, got {entry} {why}", entry is not None)
        ctx.check(f"--api-key-file on the command line, got {argv}", "--api-key-file" in argv)
        row = next((e for e in R.load_registry(h.state) if e.get("model") == "Tiny-1B-Q4_K_M"), {})
        kf = row.get("key_file")
        ctx.check(f"the registry row says where the key is, got {kf}",
                  bool(kf) and "--api-key-file" in argv and argv[argv.index("--api-key-file") + 1] == kf
                  and Path(kf).is_file() and len(Path(kf).read_text(encoding="utf-8").strip()) >= 24)
        if os.name == "posix" and kf:
            ctx.check("the key file is 0600", Path(kf).stat().st_mode & 0o777 == 0o600)


@test
def test_mlx_is_started_as_before(ctx: Ctx):
    """mlx_lm.server has no key option: it is left as it is (the limits page says so)."""
    from halo_harness.providers.local_runtime import mlx_lm_server_argv
    from halo_harness.providers.local_server_cmd import mlx_argv
    ctx.check("halo's mlx command lines are unchanged",
              mlx_argv(["mlx"], path="/m", port=1) == ["mlx", "--model", "/m", "--port", "1"]
              and mlx_lm_server_argv(["mlx"], model_path="/m", port=1) == ["mlx", "--model", "/m", "--port", "1"])


class _KeyedServer:
    """llama-server with a key, in-process on loopback: /health and /v1/models open, the rest 401 without it."""

    def __init__(self, key: str, model: str):
        self.seen: list = []
        seen = self.seen

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def _send(self, code, obj):
                body = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):  # noqa: N802
                auth = self.headers.get("Authorization") or ""
                seen.append((self.path, auth))
                if self.path in ("/health", "/v1/health"):
                    return self._send(200, {"status": "ok"})
                if self.path.rstrip("/") in ("/models", "/v1/models"):
                    return self._send(200, {"object": "list", "data": [{"id": model, "object": "model"}]})
                if auth != f"Bearer {key}":
                    return self._send(401, {"error": {"code": 401, "message": "Invalid API Key"}})
                if self.path == "/props":
                    return self._send(200, {"default_generation_settings": {"n_ctx": 8192}})
                if self.path == "/slots":
                    return self._send(200, [{"id": 0, "n_ctx": 8192}])
                return self._send(404, {})

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@test
def test_halos_own_clients_send_the_key_and_nothing_goes_to_a_server_halo_did_not_start(ctx: Ctx):
    from halo_harness.providers import huggingface_local_resolve as RS
    from halo_harness.providers.huggingface_local_probe import probe_llama_server_props
    from halo_harness.providers.local_runtime import save_registry
    from halo_harness.providers.local_server import status
    with _Home() as h:
        h.config()
        key = "k" + "e" * 30
        srv, other = _KeyedServer(key, "Tiny-1B-Q4_K_M"), _KeyedServer(key, "Theirs")
        try:
            kf = h.state / "local" / "servers" / f"llama-{srv.port}.key"
            kf.parent.mkdir(parents=True)
            kf.write_text(key + "\n", encoding="utf-8")
            save_registry(h.state, [{"id": f"llama-{srv.port}", "kind": "llama-server", "runtime": "llama-server",
                                     "model": "Tiny-1B-Q4_K_M", "pid": os.getpid(), "port": srv.port, "halo": True,
                                     "base_url": f"http://127.0.0.1:{srv.port}/v1", "ready": True, "key_file": str(kf)}])
            RS.reset_local_probe_cache()
            got = RS.resolve_local_server(None, model="Tiny-1B-Q4_K_M", state_dir=h.state)
            ctx.check(f"the resolver hands Halo's client the key, got {got and got.base_url}",
                      got is not None and got.api_key == key)
            n_ctx = probe_llama_server_props(f"http://127.0.0.1:{srv.port}/v1")
            ctx.check(f"the /props probe sends it, got {n_ctx} {srv.seen}", n_ctx == 8192)
            st = status(f"llama-{srv.port}", state_dir=h.state)
            ctx.check(f"halo local status reads /slots with it, got {st}", st.get("ready") and st.get("slots"))
            n_other = probe_llama_server_props(f"http://127.0.0.1:{other.port}/v1")
            ctx.check(f"a server Halo did not start is sent no key, got {n_other} {other.seen}",
                      n_other is None and all(a == "" for _p, a in other.seen))
        finally:
            srv.close()
            other.close()


@test
def test_freetoken_on_loopback_gets_its_key_too(ctx: Ctx):
    from halo_harness import subprocess_safe
    from halo_harness.engines import adapter as A
    from halo_harness.engines import launch as L
    from halo_harness.engines.descriptors import get
    with _Home() as h:
        h.config()
        os.environ["HALO_ENV_FILE"] = str(h.root / "env")
        d = get("freetoken")
        fields = {"name": "M", "model": "M", "path": str(h.root), "host": "127.0.0.1", "access": "local", "port": 1,
                  "window": 4096, "key_env": A.key_env("freetoken"), "parallel": None}
        pop = _Popen()
        a, b = _no_registry_noise()
        with _patched(subprocess_safe, "Popen", pop), a, b:
            L._start(d, ["ft"], "test", "1", fields, keep=False, lan=False, state_dir=h.state, wait_s=0)
        env = pop.calls[0]["env"] if pop.calls else {}
        made = A.key("freetoken")
        ctx.check(f"FREETOKEN_API_KEY is in the child's environment without --lan, got {sorted(env)[:0]}",
                  bool(made) and env.get("FREETOKEN_API_KEY") == made)
        ctx.check("the key is not on the command line", bool(made) and made not in json.dumps(pop.calls[0]["argv"]))


# ---------------------------------------------------------------------------------------------------------------
# O616


class _Sock:
    """A stand-in socket: its peer is what the test says; it records every byte it is sent."""

    def __init__(self, peer: str):
        self.peer, self.sent, self.closed = peer, b"", False

    def getpeername(self):
        return (self.peer, 11434)

    def setsockopt(self, *a):
        pass

    def settimeout(self, *a):
        pass

    def sendall(self, data):
        self.sent += bytes(data)

    def close(self):
        self.closed = True


def _rebinding(peers: list, dialled: list):
    def create_connection(address, *a, **k):
        dialled.append(address)
        s = _Sock(peers[0])
        peers.append(s)
        return s
    return create_connection


def _marked_host(h):
    envf = h.root / ".config" / "halo" / "env"
    envf.parent.mkdir(parents=True, exist_ok=True)
    envf.write_text("D2_DOOR_WORD=" + "d" * 24 + "\n", encoding="utf-8")
    h.config(ollama={"hosts": [{"name": "box", "url": "http://rebind.example:11434", "api_key_env": "D2_DOOR_WORD",
                                "hand_out": True}]})


def _answers_local(real):
    def getaddrinfo(host, *a, **k):
        if str(host).lower() == "rebind.example":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]
        return real(host, *a, **k)
    return getaddrinfo


@test
def test_a_marked_keyed_hosts_connection_must_land_on_a_local_address(ctx: Ctx):
    from halo_harness.model import hand_out_why, parse_model_ref
    from halo_harness.providers import http as P
    with _Home() as h:
        _marked_host(h)
        os.environ["HALO_HAND_OUT_WORKER"] = "1"
        getattr(P, "_LOCAL_PINNED", set()).clear()
        dialled: list = []
        peers: list = ["93.184.216.34"]
        with _patched(socket, "getaddrinfo", _answers_local(socket.getaddrinfo)):
            why = hand_out_why(parse_model_ref("ol:qwen3:30b@box", {}))
            ctx.check(f"the check at the job's start finds it local, got {why!r}", why == "")
            with _patched(socket, "create_connection", _rebinding(peers, dialled)):
                err = ""
                try:
                    conn = P.open_upstream("rebind.example", 11434, False, connect_timeout=5)
                    conn.request("POST", "/api/chat", body=b'{"prompt": "secret plan"}',
                                 headers={"Authorization": "Bearer " + "d" * 24})
                except (P.UpstreamConnectError, OSError) as e:
                    err = str(e)
        socks = [s for s in peers if isinstance(s, _Sock)]
        ctx.check(f"the connection that reached a public address is refused, got {err!r}", "not local" in err)
        ctx.check("nothing was sent to it, and it was closed",
                  bool(socks) and all(s.sent == b"" for s in socks) and all(s.closed for s in socks))
        ctx.check("the refusal names no address", "93.184.216.34" not in err and "127.0.0.1" not in err)


@test
def test_a_reconnect_is_checked_too_and_a_local_landing_goes_on(ctx: Ctx):
    from halo_harness.model import hand_out_why, parse_model_ref
    from halo_harness.providers import http as P
    with _Home() as h:
        _marked_host(h)
        os.environ["HALO_HAND_OUT_WORKER"] = "1"
        getattr(P, "_LOCAL_PINNED", set()).clear()
        dialled: list = []
        peers: list = ["127.0.0.2"]
        with _patched(socket, "getaddrinfo", _answers_local(socket.getaddrinfo)):
            ctx.check("local at the start", hand_out_why(parse_model_ref("ol:qwen3:30b@box", {})) == "")
            with _patched(socket, "create_connection", _rebinding(peers, dialled)):
                conn = P.open_upstream("rebind.example", 11434, False, connect_timeout=5)
                first = conn.sock
                ctx.check("a local landing connects", isinstance(first, _Sock) and not first.closed)
                conn.close()
                peers[0] = "93.184.216.34"
                err = ""
                try:
                    conn.request("GET", "/api/tags")
                except OSError as e:
                    err = str(e)
        last = [s for s in peers if isinstance(s, _Sock)][-1]
        ctx.check(f"the automatic reconnect that lands public is refused before a byte, got {err!r}",
                  "not local" in err and last.peer == "93.184.216.34" and last.sent == b"")


@test
def test_a_marked_host_goes_direct_and_other_connections_are_as_before(ctx: Ctx):
    from halo_harness.model import hand_out_why, parse_model_ref
    from halo_harness.providers import http as P
    with _Home() as h:
        _marked_host(h)
        os.environ["HALO_HAND_OUT_WORKER"] = "1"
        os.environ["HTTP_PROXY"] = "http://proxy.example:3128"
        getattr(P, "_LOCAL_PINNED", set()).clear()
        dialled: list = []
        peers: list = ["127.0.0.1"]
        with _patched(socket, "getaddrinfo", _answers_local(socket.getaddrinfo)):
            ctx.check("local at the start", hand_out_why(parse_model_ref("ol:qwen3:30b@box", {})) == "")
            with _patched(socket, "create_connection", _rebinding(peers, dialled)):
                P.open_upstream("rebind.example", 11434, False, connect_timeout=5).close()
                ctx.check(f"the marked host is dialled itself, never the proxy, got {dialled}",
                          dialled and dialled[-1][0] == "rebind.example")
                os.environ.pop("HTTP_PROXY", None)
                peers[0] = "93.184.216.35"
                conn = P.open_upstream("api.example.com", 80, False, connect_timeout=5)
                ctx.check("another host with a public peer connects as before", isinstance(conn.sock, _Sock))
                conn.close()
        os.environ.pop("HALO_HAND_OUT_WORKER", None)
        getattr(P, "_LOCAL_PINNED", set()).clear()
        with _patched(socket, "getaddrinfo", _answers_local(socket.getaddrinfo)):
            ctx.check("outside a worker", hand_out_why(parse_model_ref("ol:qwen3:30b@box", {})) == "")
            with _patched(socket, "create_connection", _rebinding(peers, dialled)):
                conn = P.open_upstream("rebind.example", 11434, False, connect_timeout=5)
                ctx.check("outside a hand-out worker the host's connections are as before",
                          isinstance(conn.sock, _Sock) and not conn.sock.closed)
                conn.close()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="security round 8 d2 tests"))
