"""tests.test_no_local_reads -- Halo 3.3.5.0 R3: the test rigs never read this machine's Ollama. A listener on
127.0.0.1:0 poses as the default host (`OLLAMA_HOST` = it, `ollama.hosts` empty: the host Halo makes up); under
BRIDGE_TEST_NO_BACKGROUND_NET=1 the server path of the two Roles Chrome tests (`GET models`, the Roles model list),
Setup's state read (`GET setup/state`), `halo local`'s view and the catalog refresh (`build_local_view`, refresh too),
Local's Hosts, Models, Library and (3.3.6.0 R3) Logs pages (3.3.6.0 R2: the search and Download and verify too), every control route (3.3.6.0 R1: the probe too) and (3.3.5.0 R5) Local -> Hugging Face's routes must send
it nothing (a download under the flag reads no hub); without the flag the same
model list does read it (so the listener is reachable and the pin means something). The rigs' environment pins
`OLLAMA_HOST` to a refused port when it is unset or names a real address (tests/helpers/chrome_driver.driver_env,
tests/run_all.py).
Run: python -m tests.test_no_local_reads
"""
from __future__ import annotations

import json
import os
import socket
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_VARS = ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR", "OLLAMA_HOST", "OLLAMA_API_KEY", "BRIDGE_TEST_NO_BACKGROUND_NET",
         "HF_LOCAL_PROBE_PORTS", "HF_ENDPOINT")


class Listener:
    """Accepts every connection, records the first line, answers an empty /api/tags."""

    def __init__(self):
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        self.seen: list = []
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _a = self.sock.accept()
            except OSError:
                return
            try:
                conn.settimeout(2)
                self.seen.append(conn.recv(4096).split(b"\r\n", 1)[0].decode("latin-1"))
                body = b'{"models": []}'
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n"
                             b"Connection: close\r\n\r\n%s" % (len(body), body))
            except OSError:
                pass
            finally:
                conn.close()

    def close(self):
        self.sock.close()


class Home:
    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in _VARS}
        self.root = Path(tempfile.mkdtemp(prefix="l3_noreads-")).resolve()
        self.state = self.root / ".halo"
        self.state.mkdir(parents=True)
        (self.state / "config.json").write_text(json.dumps({"model": "ol:qwen3:30b"}), encoding="utf-8")
        self.listener = Listener()
        os.environ.pop("BRIDGE_STATE_DIR", None)
        os.environ.pop("HF_ENDPOINT", None)
        os.environ.update(BRIDGE_TEST_HOME=str(self.root), OLLAMA_HOST=f"http://127.0.0.1:{self.listener.port}",
                          BRIDGE_TEST_NO_BACKGROUND_NET="1", HF_LOCAL_PROBE_PORTS="9")
        from halo_harness.providers.ollama import reset_catalog_cache
        from halo_harness.studio import local_catalog, ollama_hosts_view
        reset_catalog_cache()
        local_catalog.reset()
        ollama_hosts_view.reset_cache()
        return self

    def api(self, method: str, path: str, body=None, query=None):
        from halo_harness.studio.api import Request, dispatch
        return dispatch(Request(method=method, path=path, query=query or {}, body=body or {}, cwd=self.root,
                                state_dir=self.state, server=None))

    def __exit__(self, *exc):
        self.listener.close()
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_the_roles_model_list_and_setup_never_read_the_default_host(ctx: Ctx):
    with Home() as h:
        from halo_harness.providers.ollama import resolve_ollama_host
        ctx.check("the default host is the made-up one on the listener",
                  resolve_ollama_host(None).synthesized and str(h.listener.port) in resolve_ollama_host(None).url)
        status, _rows = h.api("GET", "models")
        ctx.check(f"GET models (the Roles model list) answered, got {status}", status == 200)
        status, _s = h.api("GET", "setup/state")
        ctx.check(f"GET setup/state answered, got {status}", status == 200)
        ctx.check(f"the listener received nothing, got {h.listener.seen}", h.listener.seen == [])


@test
def test_the_local_view_the_refresh_and_the_local_pages_never_read_it(ctx: Ctx):
    with Home() as h:
        from halo_harness.providers.local_models import build_local_view
        from halo_harness.providers.model_enumeration import _local_probe
        build_local_view(state_dir=h.state)
        build_local_view(refresh=True, state_dir=h.state)
        _local_probe(h.state, dict(os.environ))  # the catalog refresh's local job (/model's refresh)
        for path in ("local/hosts", "local/models", "local/pulls", "local/host/default/loaded", "local/probes",
                     "local/profiles"):  # 3.3.6.0 R1: the battery's reads
            h.api("GET", path)
        h.api("GET", "local/library", query={"q": "qwen3", "source": "ollama"})
        # 3.3.6.0 R2: the search, its presets and crashes, Download and verify under the flag
        h.api("GET", "local/library", query={"q": "qwen3", "source": "ollama", "preset": "coder", "exclude_crashed": "1"})
        for path in ("local/library/presets", "local/library/verifies", "local/crashes",
                     "local/host/default/log", "local/host/default/log/status", "local/host/default/log/models",
                     "local/logs/servers"):  # 3.3.8.0 R2: the local servers beside the hosts
            h.api("GET", path)  # 3.3.6.0 R3: Local -> Logs reads the log file, never the server
        h.api("POST", "local/library/verify", {"host": "default", "name": "qwen3:30b", "role": "verify"})
        h.api("GET", "local/host/default/show", query={"model": "qwen3:30b"})
        for act, body in (("load", {"model": "qwen3:30b"}), ("unload", {"model": "qwen3:30b"}), ("pull", {"name": "qwen3:30b"}), ("delete", {"name": "qwen3:30b", "force": True}),
                          ("copy", {"src": "a", "dst": "b"}), ("twin", {"name": "qwen3:30b", "window": 8192}),
                          ("probe", {"model": "qwen3:30b"})):  # 3.3.6.0 R1: the battery under the flag sends nothing
            h.api("POST", f"local/host/default/{act}", body)
        # 3.3.5.0 R5: Local -> Hugging Face's routes (the hub is HF_ENDPOINT or huggingface.co: blocked under the flag)
        for path in ("local/hf/dirs", "local/downloads", "local/servers", "local/server/llama-1/status"):
            h.api("GET", path)
        h.api("GET", "local/hf/uses", query={"path": str(h.root / "x.gguf")})
        models = h.root / "models"
        models.mkdir()
        h.api("POST", "local/hf/dirs", {"path": str(models)})
        code, dl = h.api("POST", "local/hf/download", {"repo": "example-org/Tiny-1B-GGUF", "accept": True})
        ctx.check(f"a download under the flag reads no hub, got {code} {dl.get('error')}", code == 502 and "test flag" in dl["error"])
        for path, body in (("local/hf/serve", {"path": str(models / "x.gguf")}), ("local/hf/delete", {"path": str(models / "x.gguf")}),
                           ("local/server/llama-1/stop", {})):
            h.api("POST", path, body)
        import time
        time.sleep(0.3)  # a pull job's thread, had it started one
        ctx.check(f"the listener received nothing, got {h.listener.seen}", h.listener.seen == [])


@test
def test_without_the_flag_the_same_list_reads_it(ctx: Ctx):
    with Home() as h:
        os.environ.pop("BRIDGE_TEST_NO_BACKGROUND_NET")
        from halo_harness.providers.local_models import build_local_view
        build_local_view(state_dir=h.state)
        ctx.check(f"the listener is reachable: /api/tags read without the flag, got {h.listener.seen}",
                  any("/api/tags" in s for s in h.listener.seen))


@test
def test_the_rigs_pin_ollama_host_to_a_refused_port(ctx: Ctx):
    from tests.helpers.chrome_driver import driver_env, pinned_ollama_host
    saved = os.environ.get("OLLAMA_HOST")
    try:
        for value, want in ((None, "http://127.0.0.1:9"), ("0.0.0.0:11434", "http://127.0.0.1:9"),
                            ("http://127.0.0.1:11434", "http://127.0.0.1:9"), ("http://192.0.2.10:11434", "http://127.0.0.1:9"),
                            ("http://127.0.0.1:9", "http://127.0.0.1:9"), ("http://127.0.0.1:45123", "http://127.0.0.1:45123")):
            ctx.check(f"{value!r} -> {want}, got {pinned_ollama_host(value)}", pinned_ollama_host(value) == want)
        os.environ.pop("OLLAMA_HOST", None)
        ctx.check("driver_env pins it", driver_env()["OLLAMA_HOST"] == "http://127.0.0.1:9")
        src = (Path(__file__).resolve().parent / "run_all.py").read_text(encoding="utf-8")
        ctx.check("run_all pins it for the whole run", "pinned_ollama_host" in src)
    finally:
        if saved is None:
            os.environ.pop("OLLAMA_HOST", None)
        else:
            os.environ["OLLAMA_HOST"] = saved


class NoChoice(Home):
    """3.6.0.36 point 3: the test flag OFF, `OLLAMA_HOST` and `HF_LOCAL_PROBE_PORTS` unset (the runner pins the
    first: popped here, put back on exit). The made-up default host and the local server ports point at the listener
    by the code's own seams (`DEFAULT_OLLAMA_URL`, `DEFAULT_LOCAL_PORTS`), never a real 11434; the discovery of this
    machine's doors is a counting stand-in (it would also try the LAN address and the container doors)."""

    def __init__(self, hosts=None):
        self.hosts = hosts

    def __enter__(self):
        super().__enter__()
        for k in ("OLLAMA_HOST", "HF_LOCAL_PROBE_PORTS", "BRIDGE_TEST_NO_BACKGROUND_NET"):
            os.environ.pop(k, None)
        if self.hosts is not None:
            url = f"http://127.0.0.1:{self.listener.port}"
            (self.state / "config.json").write_text(json.dumps({"model": "ol:qwen3:30b", "ollama": {"hosts": [
                {"name": "box", "url": url}] if self.hosts else []}}), encoding="utf-8")
        from halo_harness.providers import huggingface_local_probe as P, ollama as O, ollama_discover_hosts as D
        from halo_harness.providers import local_view_cache, ollama_discover
        from halo_harness.studio import setup_providers_state
        self._patched = [(O, "DEFAULT_OLLAMA_URL", O.DEFAULT_OLLAMA_URL), (P, "DEFAULT_LOCAL_PORTS", P.DEFAULT_LOCAL_PORTS),
                         (D, "discover_local_cached", D.discover_local_cached)]
        O.DEFAULT_OLLAMA_URL = f"http://127.0.0.1:{self.listener.port}"
        P.DEFAULT_LOCAL_PORTS = (self.listener.port,)
        self.discovered: list = []
        D.discover_local_cached = lambda **kw: self.discovered.append(kw) or []
        P.reset_auto_detect_cache()
        ollama_discover.reset_discover_cache()
        local_view_cache.forget()
        setup_providers_state.forget_detection()
        return self

    def __exit__(self, *exc):
        for mod, name, value in self._patched:
            setattr(mod, name, value)
        from halo_harness.providers.huggingface_local_probe import reset_auto_detect_cache
        reset_auto_detect_cache()
        super().__exit__(*exc)

    def out(self, fn, argv) -> str:
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            fn(argv)
        return buf.getvalue()


def _detection_lines() -> list:
    from halo_harness.studio import setup_providers_state as S
    return S.detection(wait=30.0)


@test
def test_local_servers_are_chosen_only_by_what_the_person_set_up(ctx: Ctx):
    with NoChoice() as h:
        from halo_harness.providers.ollama_guard import local_opted_in
        ctx.check("nothing set up: not chosen", local_opted_in() is False)
        ctx.check("OLLAMA_HOST in the environment: chosen", local_opted_in({"OLLAMA_HOST": "http://gpu-box:11434"}))
        ctx.check("HF_LOCAL_PROBE_PORTS: chosen", local_opted_in({"HF_LOCAL_PROBE_PORTS": "8080"}))
        for cfg in ({"ollama": {"hosts": [{"name": "box", "url": "http://gpu-box:11434"}]}},
                    {"huggingface": {"local_servers": [{"name": "llama-1", "url": "http://127.0.0.1:8081/v1"}]}},
                    {"huggingface": {"local_probe_ports": [8080]}}):
            (h.state / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
            ctx.check(f"{json.dumps(cfg)[:40]} with one entry: chosen", local_opted_in({}))
        (h.state / "config.json").write_text(json.dumps({"ollama": {"hosts": []}, "huggingface": {
            "local_servers": [], "local_probe_ports": []}}), encoding="utf-8")
        ctx.check("empty lists: not chosen", local_opted_in({}) is False)


@test
def test_nothing_chosen_the_model_lists_contact_no_local_server(ctx: Ctx):
    with NoChoice() as h:
        from halo_harness.providers.local_models import build_local_view
        build_local_view(state_dir=h.state)
        build_local_view(refresh=True, state_dir=h.state)
        status, _rows = h.api("GET", "models")
        ctx.check(f"GET models answered, got {status}", status == 200)
        for path in ("local/hosts", "local/models"):  # the Local tab's reads
            h.api("GET", path)
        import time
        time.sleep(0.5)  # a shared view's build thread, had it started one
        ctx.check(f"no local server was contacted, got {h.listener.seen}", h.listener.seen == [])


@test
def test_nothing_chosen_setup_doctor_and_the_refresh_contact_nothing(ctx: Ctx):
    with NoChoice() as h:
        status, _s = h.api("GET", "setup/state")
        lines = _detection_lines()
        want = ("Local model servers are not set up, so Halo does not look for them. Add one under Providers, "
                "or press Find there.")
        ctx.check(f"Setup's detection says so, got {lines}", lines[:1] == [want])
        from halo_harness.doctor import _check_ollama_hosts
        rows = _check_ollama_hosts()
        ctx.check(f"doctor's Ollama row, not a warning, got {rows}", rows == [("ollama_hosts", "[OK] Ollama: not set up. "
                  "Halo looks for local model servers only after you add one (halo init, or Setup in Studio).")])
        from halo_harness.studio.models_refresh import jobs_for
        jobs = jobs_for(h.state, dict(os.environ))
        ctx.check(f"the refresh asks no Ollama host, got {[j[0] for j in jobs]}", not [j for j in jobs if j[1] == "ollama"])
        ctx.check(f"no local server was contacted, got {h.listener.seen}", h.listener.seen == [])
        ctx.check(f"no door of this machine was looked at, got {h.discovered}", h.discovered == [])


@test
def test_nothing_chosen_halo_ollama_and_halo_local_say_so_and_look_nowhere(ctx: Ctx):
    with NoChoice() as h:
        from halo_harness.local_cli import cmd_local
        from halo_harness.ollama_cli import cmd_ollama
        said = h.out(cmd_ollama, [])
        ctx.check(f"halo ollama: one line, got {said!r}", said.strip() == (
            "No Ollama host is set up, so Halo did not look for one: `halo ollama discover` looks for one on "
            "this machine."))
        from halo_harness.commands.builtins import _cmd_ollama
        from halo_harness.ollama_cli import cmd_ollama_doctor
        from halo_harness.tui.slash import _ollama_analyses
        said = h.out(cmd_ollama_doctor, [])
        ctx.check(f"halo ollama doctor: the same line, got {said!r}", said.strip().startswith("No Ollama host is set up"))
        said = _cmd_ollama("hosts", None)
        ctx.check(f"/ollama hosts: the same line, got {said!r}", said.startswith("No Ollama host is set up"))
        ctx.check("the terminal's /ollama hosts dialog gets no host", _ollama_analyses("") == [])
        said = h.out(cmd_local, ["--terminal"])
        ctx.check(f"halo local --terminal says so, got {said!r}", said.strip().endswith(
            "No local model server is set up, so Halo did not look for one: `halo ollama discover` looks for one "
            "on this machine.") and "detected" not in said)
        ctx.check(f"no local server was contacted, got {h.listener.seen}", h.listener.seen == [])
        ctx.check(f"no door of this machine was looked at, got {h.discovered}", h.discovered == [])


@test
def test_a_home_with_an_ollama_host_reads_it_as_before(ctx: Ctx):
    with NoChoice(hosts=True) as h:
        from halo_harness.providers.local_models import build_local_view
        build_local_view(state_dir=h.state)
        ctx.check(f"the model list reads the host, got {h.listener.seen}", any("/api/tags" in s for s in h.listener.seen))
        from halo_harness.doctor import _check_ollama_hosts
        rows = _check_ollama_hosts()
        ctx.check(f"doctor checks the host, got {rows}", any("Ollama (box): reachable" in r[1] for r in rows))
        from halo_harness.studio.models_refresh import jobs_for
        ctx.check("the refresh asks it", [j[0] for j in jobs_for(h.state, dict(os.environ)) if j[1] == "ollama"]
                  == ["Ollama (box)"])
        lines = _detection_lines()
        ctx.check(f"Setup's detection reads it, got {lines}", any("Ollama is reachable at" in x for x in lines))
        from halo_harness.ollama_cli import cmd_ollama
        said = h.out(cmd_ollama, [])
        ctx.check(f"halo ollama analyses it, got {said[:200]!r}", "box" in said and "not set up" not in said)
        ctx.check(f"the not-added lines still look at this machine's doors, got {len(h.discovered)}",
                  len(h.discovered) >= 2)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
