"""tests.test_security_round8r_local -- 3.6.0.48 review fixes (fixer "local"): local model servers and Reveal.

studio-local#0: `halo local use` (providers.local_runtime.start_managed_server) gives a llama-server its key with
--api-key-file; a build that does not know that flag exits at once. The start is now made once more with --api-key
(the fallback local_server.start and the pool already had); the registry row's command line hides the key and keeps
the key file for Halo's own clients. One test uses a stand-in Popen; one starts tests/helpers/fake_llama_server.py on
loopback (FAKE_LLAMA_NO_KEY_FILE=1, its lines sent to stderr where llama-server writes its argument errors).

studio-local#1: a configured huggingface.local_servers entry whose url is a loopback llama-server Halo started was
resolved with no key (the entry's own api_key, None), so every call through it got 401. The manual branch now falls
back to the server's own key (key_for_url), which is None for any server Halo did not start.

studio-local#3: reveal's walk through links and mapped drives (_leads_away, _link_text, _remote_drive) is pinned:
a link whose stored text is a network path (`\\\\?\\UNC\\...`, `\\??\\UNC\\...`, `\\\\host\\share`, `//host/share`,
the automounter's `/net`), a chain of links, a loop, a volume name, a drive mapped to a share. The links are a
stand-in `os` that answers lstat/readlink for the paths named (no link is made on the disk, nothing reaches a
network); every other path is the real disk of a scratch folder.
"""
from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import threading
import types
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_VARS = ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR", "BRIDGE_TEST_NO_BACKGROUND_NET", "FAKE_LLAMA_NO_KEY_FILE",
         "FAKE_LLAMA_LOAD_S", "R8RL_KEY", "HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy", "NO_PROXY",
         "no_proxy")
_HELPERS = Path(__file__).resolve().parent / "helpers"


class _Home:
    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in _VARS}
        for k in _VARS:
            os.environ.pop(k, None)
        self.root = Path(tempfile.mkdtemp(prefix="sec8rl-")).resolve()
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


class _patched:
    def __init__(self, obj, name, value):
        self.obj, self.name, self.value = obj, name, value

    def __enter__(self):
        self.old = getattr(self.obj, self.name)
        setattr(self.obj, self.name, self.value)
        return self.value

    def __exit__(self, *exc):
        setattr(self.obj, self.name, self.old)


# ---------------------------------------------------------------------------------------------------------------
# studio-local#0


class _Proc:
    n = 0

    def __init__(self, argv, exit_with=None):
        _Proc.n += 1
        self.pid = 4_100_000 + _Proc.n
        self.argv = list(argv)
        self.returncode = exit_with

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode


class _Popen:
    """Records each llama-server start; the first writes `first_says` to its stderr file and has exited."""

    def __init__(self, first_says: str = ""):
        self.calls: list = []
        self.first_says = first_says

    def __call__(self, argv, **kw):
        if not argv or argv[0] != "llama-server":
            return _Proc(argv)
        self.calls.append(list(argv))
        if self.first_says and len(self.calls) == 1:
            err = kw.get("stderr")
            if hasattr(err, "write"):
                err.write(self.first_says.encode("utf-8"))
                err.flush()
            return _Proc(argv, exit_with=1)
        return _Proc(argv)


def _start_stand_in(h, pop, ready_after_first: bool = True):
    from halo_harness import subprocess_safe as subprocess
    from halo_harness.providers import local_runtime as R
    seen = {"n": 0}

    def wait_ready(base_url, *, timeout, proc):
        seen["n"] += 1
        return (False, True) if proc.poll() is not None else (True, False)

    with _patched(subprocess, "Popen", pop), _patched(R, "_wait_ready", wait_ready), \
            _patched(R, "_register_popen", lambda p: None), _patched(R, "_forget_popen", lambda p: None), \
            _patched(R, "_terminate_pid", lambda pid: None):
        return R.start_managed_server(model="Tiny-1B-Q4_K_M", runtime="llama-server", binary_argv=["llama-server"],
                                      model_path=h.gguf, state_dir=h.state, startup_timeout=5)


@test
def test_managed_start_of_a_build_without_api_key_file_is_made_once_more_with_the_key(ctx: Ctx):
    from halo_harness.providers.local_runtime import load_registry
    with _Home() as h:
        pop = _Popen(first_says="error: invalid argument: --api-key-file\n")
        entry, why = _start_stand_in(h, pop)
        ctx.check(f"started, got {entry} {why!r}", entry is not None and why is None)
        ctx.check(f"two starts, got {len(pop.calls)}", len(pop.calls) == 2)
        first = pop.calls[0] if pop.calls else []
        second = pop.calls[1] if len(pop.calls) == 2 else []
        ctx.check(f"the first carried --api-key-file, got {first}", "--api-key-file" in first)
        row = next((e for e in load_registry(h.state) if e.get("model") == "Tiny-1B-Q4_K_M"), {})
        kf = Path(row.get("key_file") or "")
        key = kf.read_text(encoding="utf-8").strip() if row.get("key_file") and kf.is_file() else ""
        ctx.check(f"the second gives the key with --api-key, got {second}",
                  "--api-key-file" not in second and "--api-key" in second and bool(key)
                  and second[second.index("--api-key") + 1] == key)
        ctx.check(f"the row's command line hides it, got {row.get('cmdline')}",
                  bool(key) and key not in json.dumps(row) and "***" in (row.get("cmdline") or []))
        ctx.check(f"one row, ready, with the key file, got {load_registry(h.state)}",
                  len(load_registry(h.state)) == 1 and row.get("ready") is True)


@test
def test_managed_start_is_made_once_only_and_other_exits_are_said_as_before(ctx: Ctx):
    with _Home() as h:
        pop = _Popen(first_says="error: failed to load model\n")
        entry, why = _start_stand_in(h, pop)
        ctx.check(f"one start, got {len(pop.calls)}", len(pop.calls) == 1)
        ctx.check(f"the same answer as before, got {why!r}",
                  entry is None and why.startswith("llama-server exited before answering http://127.0.0.1:")
                  and "failed to load model" in why)
        pop2 = _Popen()
        entry2, why2 = _start_stand_in(h, pop2)
        ctx.check(f"a build that knows the flag: one start with --api-key-file, got {pop2.calls}",
                  entry2 is not None and len(pop2.calls) == 1 and "--api-key-file" in pop2.calls[0]
                  and "--api-key" not in pop2.calls[0])


_WRAP = """import os, runpy, sys
sys.stdout = sys.stderr  # llama-server writes its argument errors to stderr
sys.path.insert(0, {helpers!r})
fake = os.path.join({helpers!r}, "fake_llama_server.py")
sys.argv = [fake] + sys.argv[1:]
runpy.run_path(fake, run_name="__main__")
"""


@test
def test_managed_start_with_the_fake_server_that_refuses_the_flag_answers_with_its_key(ctx: Ctx):
    from halo_harness.providers import local_runtime as R
    from halo_harness.providers.local_server_cmd import key_for_url
    with _Home() as h:
        wrap = h.root / "fx48r_fake_llama_wrap.py"
        wrap.write_text(_WRAP.format(helpers=str(_HELPERS)), encoding="utf-8")
        os.environ.update(FAKE_LLAMA_NO_KEY_FILE="1", FAKE_LLAMA_LOAD_S="0.1")
        entry, why = R.start_managed_server(model="Tiny-1B-Q4_K_M", runtime="llama-server",
                                            binary_argv=[sys.executable, str(wrap)], model_path=h.gguf,
                                            state_dir=h.state, startup_timeout=60)
        try:
            ctx.check(f"started, got {entry} {why!r}", entry is not None)
            if entry is None:
                return
            key = key_for_url(entry.base_url, state_dir=h.state)
            ctx.check("Halo's client finds its key", bool(key))
            body = json.dumps({"model": "Tiny-1B-Q4_K_M", "messages": [{"role": "user", "content": "hi"}],
                               "max_tokens": 8}).encode("utf-8")
            req = urllib.request.Request(f"{entry.base_url}/chat/completions", data=body, method="POST",
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {key}"})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(req, timeout=30) as r:
                code = r.status
            ctx.check(f"a chat with the key gets 200, got {code}", code == 200)
            ctx.check(f"the key is not in the recorded command line, got {entry.cmdline}",
                      bool(key) and key not in json.dumps(entry.cmdline) and "***" in entry.cmdline)
        finally:
            R.stop_managed_server("Tiny-1B-Q4_K_M", state_dir=h.state)


# ---------------------------------------------------------------------------------------------------------------
# studio-local#1


class _KeyedServer:
    """llama-server with a key, in-process on loopback: /v1/models open, chat 401 without the key."""

    def __init__(self, key: str, model: str):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def _send(self, code, obj):
                b = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):  # noqa: N802
                if self.path.rstrip("/") in ("/models", "/v1/models"):
                    return self._send(200, {"object": "list", "data": [{"id": model, "object": "model"}]})
                return self._send(404, {})

            def do_POST(self):  # noqa: N802
                n = int(self.headers.get("Content-Length") or 0)
                self.rfile.read(n)
                if (self.headers.get("Authorization") or "") != f"Bearer {key}":
                    return self._send(401, {"error": {"code": 401, "message": "Invalid API Key"}})
                return self._send(200, {"choices": [{"message": {"role": "assistant", "content": "ok"}}]})

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def _chat(base_url: str, api_key) -> int:
    import urllib.error
    req = urllib.request.Request(f"{base_url}/chat/completions", data=b'{"messages": []}', method="POST",
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {api_key}"} if api_key else {})})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _halo_row(h, port: int, key: str):
    from halo_harness.providers.local_runtime import save_registry
    kf = h.state / "local" / "servers" / f"llama-{port}.key"
    kf.parent.mkdir(parents=True, exist_ok=True)
    kf.write_text(key + "\n", encoding="utf-8")
    save_registry(h.state, [{"id": f"llama-{port}", "kind": "llama-server", "runtime": "llama-server",
                             "model": "Tiny-1B-Q4_K_M", "pid": os.getpid(), "port": port, "halo": True,
                             "base_url": f"http://127.0.0.1:{port}/v1", "ready": True, "key_file": str(kf)}])


@test
def test_a_configured_entry_for_a_server_halo_started_gets_its_key(ctx: Ctx):
    from halo_harness.providers import huggingface_local_resolve as RS
    with _Home() as h:
        key = "k" + "q" * 30
        srv = _KeyedServer(key, "Tiny-1B-Q4_K_M")
        try:
            h.config(huggingface={"local_servers": [{"name": "mine", "url": f"http://127.0.0.1:{srv.port}/v1",
                                                     "default": True}]})
            _halo_row(h, srv.port, key)
            RS.reset_local_probe_cache()
            bare = RS.resolve_local_server(None, model="m", state_dir=h.state)
            named = RS.resolve_local_server("mine", state_dir=h.state)
            ctx.check(f"a bare ref through the default entry gets the key, got {bare and bare.api_key}",
                      bare is not None and bare.name == "mine" and bare.api_key == key)
            ctx.check(f"the named entry gets the key, got {named and named.api_key}",
                      named is not None and named.api_key == key)
            code = _chat(named.base_url, named.api_key) if named else 0
            ctx.check(f"a chat with the resolved creds gets 200, got {code}", code == 200)
        finally:
            srv.close()


@test
def test_a_configured_entry_keeps_its_own_key_and_others_get_none(ctx: Ctx):
    from halo_harness.providers import huggingface_local_resolve as RS
    with _Home() as h:
        key = "k" + "w" * 30
        srv, theirs = _KeyedServer(key, "Tiny-1B-Q4_K_M"), _KeyedServer(key, "Theirs")
        try:
            os.environ["R8RL_KEY"] = "own" + "z" * 20
            h.config(huggingface={"local_servers": [
                {"name": "own", "url": f"http://127.0.0.1:{srv.port}/v1", "api_key_env": "R8RL_KEY"},
                {"name": "theirs", "url": f"http://127.0.0.1:{theirs.port}/v1"},
                {"name": "far", "url": "http://gpu-box.example.com:8080/v1"}]})
            _halo_row(h, srv.port, key)
            RS.reset_local_probe_cache()
            own = RS.resolve_local_server("own", state_dir=h.state)
            other = RS.resolve_local_server("theirs", state_dir=h.state)
            far = RS.resolve_local_server("far", state_dir=h.state)
            ctx.check(f"an entry's own key wins, got {own and own.api_key}",
                      own is not None and own.api_key == "own" + "z" * 20)
            ctx.check(f"a loopback server Halo did not start is sent no key, got {other and other.api_key}",
                      other is not None and other.api_key is None)
            ctx.check(f"a server on another machine is sent no key, got {far and far.api_key}",
                      far is not None and far.api_key is None)
        finally:
            srv.close()
            theirs.close()


# ---------------------------------------------------------------------------------------------------------------
# studio-local#3


class _LinkOs:
    """`os` with lstat/readlink answered for the paths in `links` (path -> the link's stored text); the rest real."""

    def __init__(self, links: dict):
        self.links = {str(Path(k)): v for k, v in links.items()}
        self.path = os.path

    def lstat(self, p):
        if str(p) in self.links:
            return types.SimpleNamespace(st_mode=stat.S_IFLNK | 0o777, st_reparse_tag=0)
        return os.lstat(p)

    def readlink(self, p):
        if str(p) in self.links:
            return self.links[str(p)]
        return os.readlink(p)

    def __getattr__(self, name):
        return getattr(os, name)


def _walk(links: dict):
    from halo_harness import reveal as RV
    return _patched(RV, "os", _LinkOs(links))


@test
def test_link_text_reads_network_volume_and_drive_forms(ctx: Ctx):
    from halo_harness.reveal import _link_text
    cases = [("\\\\?\\UNC\\gpu-box\\share", ("net", "")), ("\\??\\UNC\\gpu-box\\share\\x", ("net", "")),
             ("//?/UNC/gpu-box/share", ("net", "")), ("\\\\gpu-box\\share", ("net", "")),
             ("//gpu-box/share", ("net", "")), ("/\\gpu-box\\share", ("net", "")),
             ("\\\\?\\GLOBALROOT\\Device\\Mup\\gpu-box", ("net", "")),
             ("\\\\?\\C:\\Users\\x", ("path", "C:\\Users\\x")), ("\\??\\D:\\data", ("path", "D:\\data")),
             ("\\\\?\\Volume{0a1b2c3d-0000-1111-2222-333344445555}\\", ("volume", "")),
             ("../b", ("path", "../b")), ("C:\\Users\\x", ("path", "C:\\Users\\x"))]
    for text, want in cases:
        ctx.check(f"{text!r} -> {want}, got {_link_text(text)}", _link_text(text) == want)


@test
def test_a_link_whose_text_is_a_network_path_leads_away_and_is_not_revealed(ctx: Ctx):
    from halo_harness import reveal as RV
    root = Path(tempfile.mkdtemp(prefix="sec8rl-rv-")).resolve()
    (root / "a").mkdir()
    (root / "a" / "f.txt").write_text("x", encoding="utf-8")
    link = root / "a" / "lnk"
    for text in ("\\\\?\\UNC\\gpu-box\\share", "\\??\\UNC\\gpu-box\\share", "\\\\gpu-box\\share",
                 "//gpu-box/share"):
        with _walk({link: text}):
            ctx.check(f"a link to {text!r} leads away", RV._leads_away(str(link / "f.txt")) is True)
            ctx.check(f"target() refuses a path through it ({text!r})", RV.target(str(link / "f.txt")) is None)
            ctx.check(f"target_in() refuses a short name through it ({text!r})",
                      RV.target_in("lnk/f.txt", str(root / "a")) is None)
    with _walk({link: "/net/gpu-box/share"}), _patched(RV, "_windows", lambda: False):
        ctx.check("a link to the automounter's /net leads away (off Windows)",
                  RV._leads_away(str(link / "f.txt")) is True)


@test
def test_a_chain_of_links_is_followed_and_a_loop_is_refused(ctx: Ctx):
    from halo_harness import reveal as RV
    root = Path(tempfile.mkdtemp(prefix="sec8rl-rv-")).resolve()
    for d in ("a", "b", "c"):
        (root / d).mkdir()
    (root / "c" / "f.txt").write_text("x", encoding="utf-8")
    one, two = root / "a" / "one", root / "b" / "two"
    with _walk({one: str(root / "b"), root / "b" / "hop": "//gpu-box/share"}):
        ctx.check("the second link of a chain is read too", RV._leads_away(str(one / "hop" / "f.txt")) is True)
    with _walk({one: os.path.join("..", "b"), two: str(root / "c")}):
        ctx.check("a relative chain to a local folder does not lead away",
                  RV._leads_away(str(one / "two" / "f.txt")) is False)
    with _walk({one: str(one)}):
        ctx.check(f"a link to itself stops past MAX_HOPS ({RV.MAX_HOPS}) and is refused",
                  RV._leads_away(str(one / "f.txt")) is True)
    with _walk({one: "\\\\?\\Volume{0a1b2c3d-0000-1111-2222-333344445555}\\"}):
        ctx.check("a local volume's name ends the walk as local", RV._leads_away(str(one / "f.txt")) is False)
    ctx.check("a plain path with no link does not lead away", RV._leads_away(str(root / "c" / "f.txt")) is False)
    ctx.check("a plain existing path is revealed as before", RV.target(str(root / "c" / "f.txt")) == root / "c" / "f.txt")
    ctx.check("a short name in the folder is found as before", RV.target_in("f.txt", str(root / "c")) == root / "c" / "f.txt")


@test
def test_a_drive_mapped_to_a_share_leads_away(ctx: Ctx):
    from halo_harness import reveal as RV
    asked: list = []

    def drive_type(r):
        asked.append(r)
        return 4 if r == "Z:\\" else 3

    with _patched(RV, "_windows", lambda: True), _patched(RV, "_drive_type", drive_type):
        ctx.check("a mapped drive is remote", RV._remote_drive("Z:\\share\\f.txt") is True)
        ctx.check("a lower-case letter too", RV._remote_drive("z:\\share") is True)
        ctx.check("a fixed drive is not", RV._remote_drive("C:\\Users\\f.txt") is False)
        ctx.check("a path with no drive letter is not", RV._remote_drive("share\\f.txt") is False)
        ctx.check("a path on the mapped drive leads away", RV._leads_away("Z:\\share\\f.txt") is True)
        ctx.check(f"the drive table was read for the root only, got {asked}", "Z:\\" in asked)
    with _patched(RV, "_windows", lambda: False):
        ctx.check("off Windows no drive is remote", RV._remote_drive("Z:\\share") is False)
    if os.name == "nt":
        root = Path(tempfile.mkdtemp(prefix="sec8rl-rv-")).resolve()
        link = root / "lnk"
        with _walk({link: "Z:\\share"}), _patched(RV, "_drive_type", drive_type):
            ctx.check("a link to a mapped drive leads away", RV._leads_away(str(link / "f.txt")) is True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="security round 8 review local tests"))
