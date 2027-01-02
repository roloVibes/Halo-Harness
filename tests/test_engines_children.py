"""tests.test_engines_children -- what a managed server's child is given and how Halo knows it (Halo 3.3.14.0 R2;
engines/launch_env.py, engines/launch.py, engines/adapter.py, voice/launch.py, providers/local_server.py,
providers/local_runtime.py):

1. REVIEW #22 (LOCAL-2): every launcher (an engine, a speech server, llama-server through `halo local serve`, the
   session's managed server) starts its child with no ANTHROPIC_API_KEY / OPENROUTER_API_KEY / DATABRICKS_TOKEN /
   HF_TOKEN when the parent holds fake values; an engine's own key is still there;
2. REVIEW #21 (LOCAL-1): an engine row records `proc_start`; a row whose live pid has another start time is gone to
   `alive`, and the exit sweep signals nothing;
3. REVIEW #24 (LOCAL-4): `--lan` says "behind Halo's key" only when the engine refuses a request without it; an engine
   answering 200 unkeyed serves on 127.0.0.1 only and the row says why;
4. REVIEW #45 (LOCAL-11): `widen` gives the long wait to the first connection only;
5. REVIEW #43 (LOCAL-9): a program only the current folder holds is not run (the line says so);
6. 3.6.0.51: `hkv serve` runs its server as a child and forwards no signal (the stand-in's child outlives a kill of the
   parent alone): `halo local stop`, the home watch's end and the closing path's stop each end the child too within
   five seconds, and the server's cache folder goes once the processes have ended; the removal never follows a link;
7. 3.6.0.51: every registry write that takes an engine row out takes its cache folder too (never one whose process
   runs), and a stop its process outlives keeps the row and the folder.
Run: python -m tests.test_engines_children"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.engine_home import EngineHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
KEYS = ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "DATABRICKS_TOKEN", "HF_TOKEN")
REPO = "TensorFold/Qwen3.8-27B-MLX-4bit"


def _local(*argv) -> "tuple[int, str]":
    from halo_harness.local_cli import cmd_local
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = cmd_local(list(argv))
    return code, out.getvalue()


def _row(h, rid: str) -> dict:
    rows = json.loads((h.state / "run" / "local-servers.json").read_text(encoding="utf-8"))
    return next((r for r in rows if r.get("id") == rid), {})


@contextlib.contextmanager
def _captured():
    """Every Popen records its argv and env and fails to start: the env a launcher hands its child, nothing run."""
    got, real = [], subprocess.Popen

    def fake(argv, *a, **kw):
        got.append((list(argv), kw.get("env")))
        raise OSError("captured by the test")
    saved = {k: os.environ.get(k) for k in KEYS}
    os.environ.update({k: f"fake-{k.lower()}" for k in KEYS})
    subprocess.Popen = fake
    try:
        yield got
    finally:
        subprocess.Popen = real
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


@test
def test_every_launcher_hands_its_child_no_provider_key(ctx: Ctx):
    with EngineHome() as h:
        h.cached(REPO)
        model = h.root / "m.gguf"
        model.write_bytes(b"GGUF")
        from halo_harness.engines.launch import serve
        from halo_harness.providers.local_runtime import start_managed_server
        from halo_harness.providers.local_server import start
        from halo_harness.voice.launch import _start as voice_start
        with _captured() as got:
            serve("tensorfold", REPO, state_dir=h.state, wait_s=0)
            engine = got[-1]
            voice_start("stt", SimpleNamespace(name="m"), h.root, {"device": "cpu", "line": "cpu"}, ["prog"], port=0,
                        keep=False, state_dir=h.state, wait_s=0)
            voice = got[-1]
            start(model, runtime="llama-server", window=4096, ngl=0, prefix=["prog"], state_dir=h.state)
            llama = got[-1]
            start_managed_server(model="m", runtime="llama-server", binary_argv=["prog"], model_path=model,
                                 state_dir=h.state, startup_timeout=1)
            managed = got[-1]
        for name, (argv, env) in (("engine", engine), ("speech server", voice), ("llama-server", llama),
                                  ("managed server", managed)):
            ctx.check(f"the {name} child gets its own env, got {argv[:3]}", isinstance(env, dict) and "PATH" in
                      {k.upper() for k in env})
            ctx.check(f"the {name} child holds no provider key", isinstance(env, dict) and not set(KEYS) & set(env))
        ctx.check("the engine is the tensorfold serve", "serve" in engine[0])


@test
def test_a_reused_pid_is_not_the_engine(ctx: Ctx):
    from halo_harness.bg_run import pid_alive, process_start_time
    from halo_harness.engines.adapter import alive
    from halo_harness.providers import local_runtime as R
    from halo_harness.providers.local_server import exit_sweep
    with EngineHome() as h:
        h.cached(REPO)
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO)
        row = _row(h, "tensorfold")
        ctx.check(f"served, got {code} {out!r}", code == 0)
        ctx.check(f"the row records proc_start, got {row.get('proc_start')}", row.get("proc_start")
                  and row["proc_start"] == process_start_time(row["pid"]))
        ctx.check("the live row is alive", alive(row))
        _local("stop", "tensorfold")
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            ctx.check("this platform reads a start time", process_start_time(other.pid) is not None)
            stale = {**row, "pid": other.pid, "proc_start": "1", "owner_pid": 2 ** 22 + 7, "owner_start": "1",
                     "port": R.find_free_port(), "keep": False, "halo": True}
            R.save_registry(h.state, [stale])
            ctx.check("a live pid with another start time is gone to alive()", alive(stale) is False)
            swept = exit_sweep(h.state)
            ctx.check(f"the exit sweep signals nothing, got {swept}", any("nothing signalled" in str(s.get("say"))
                                                                         for s in swept) and other.poll() is None)
            ctx.check("the unrelated process still runs", pid_alive(other.pid))
        finally:
            other.kill()
            other.wait(10)


@test
def test_lan_is_announced_only_when_the_key_is_refused(ctx: Ctx):
    with EngineHome() as h:
        h.cached(REPO)
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--lan")
        ctx.check(f"a 401 unkeyed: announced, got {out!r}", code == 0 and "every address, behind Halo's key" in out
                  and "refused a request without the key (401)" in out)
        _local("stop", "tensorfold")
        os.environ["FAKE_ENGINE_NO_KEY"] = "1"
        code, out = _local("serve", "--runtime", "tensorfold", "--model", REPO, "--lan")
        ctx.check(f"a 200 unkeyed: not announced, got {code} {out!r}", code == 0 and "behind Halo's key" not in out
                  and "does not check Halo's key: it answered a request without Halo's key (200)" in out
                  and "127.0.0.1 only" in out)
        starts = [a for a in h.argv() if a[1:2] == ["serve"]]
        ctx.check("it was started again on loopback", starts and starts[-1][starts[-1].index("--host") + 1] == "127.0.0.1")
        row = _row(h, "tensorfold")
        ctx.check(f"the row says why, got {row.get('lan_off')}", "answered a request without Halo's key" in
                  str(row.get("lan_off")) and not (row.get("flags") or {}).get("lan"))
        entry = next((e for e in h.config()["huggingface"].get("local_servers") or [] if e.get("name") == "tensorfold"), {})
        ctx.check(f"the entry is not offered on the LAN, got {entry}", entry and entry.get("lan") is False)
        _local("stop", "tensorfold")


class _Sock:
    def __init__(self) -> None:
        self.waits = []

    def settimeout(self, t) -> None:
        self.waits.append(t)


@test
def test_widen_gives_the_first_connection_only_the_long_wait(ctx: Ctx):
    from halo_harness.engines import adapter as A
    from halo_harness.ollama_steward import servers_hf
    from halo_harness.ollama_steward.servers_hf import Server
    url, real = "http://127.0.0.1:1919/v1", servers_hf.for_url
    servers_hf.for_url = lambda u, state_dir=None: Server(name="freetoken", url=url, runtime="freetoken", pid=4242)
    A._WIDENED.clear()
    try:
        first, second = SimpleNamespace(sock=_Sock()), SimpleNamespace(sock=_Sock())
        A.widen(first, url)
        A.widen(second, url)
        ctx.check(f"the first connection waits the descriptor's time, got {first.sock.waits}",
                  len(first.sock.waits) == 1 and first.sock.waits[0] >= 600)
        ctx.check(f"the next keeps the normal budget, got {second.sock.waits}", second.sock.waits == [])
    finally:
        servers_hf.for_url = real
        A._WIDENED.clear()


@test
def test_a_program_in_the_current_folder_is_not_run(ctx: Ctx):
    from halo_harness.engines import adapter as A
    from halo_harness.engines.launch_env import on_path, vet
    with EngineHome() as h:
        h.set_hf(engine_bins={})
        A.SEAMS.pop("which", None)
        here, empty = Path(tempfile.mkdtemp(dir=h.root)), Path(tempfile.mkdtemp(dir=h.root))
        for name in ("strata.cmd", "llama-server.exe") if os.name == "nt" else ("strata", "llama-server"):
            (here / name).write_text("echo planted\n", encoding="utf-8")
            os.chmod(here / name, 0o755)
        old_cwd, old_path = os.getcwd(), os.environ.get("PATH", "")
        os.chdir(here)
        os.environ["PATH"] = str(empty)
        try:
            prefix, line = A.binary("strata")
            ctx.check(f"binary('strata') runs nothing, got {prefix} {line!r}", prefix is None
                      and "in the current folder is not run" in line)
            ctx.check("on_path finds nothing", on_path("llama-server")[0] is None)
            ctx.check("a which hit in the current folder is refused",
                      vet(str(here / ("llama-server.exe" if os.name == "nt" else "llama-server")), "llama-server")[0] is None)
            os.environ["PATH"] = str(here)
            ctx.check("the same folder named on PATH is a PATH folder", A.binary("strata")[0] is not None)
        finally:
            os.chdir(old_cwd)
            os.environ["PATH"] = old_path


def _gone_within(pid: int, seconds: float = 5.0) -> bool:
    import time
    from halo_harness.bg_run import pid_alive
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return not pid_alive(pid)


def _wait_file(path: Path, seconds: float = 10.0) -> bool:
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end and not path.is_file():
        time.sleep(0.1)
    return path.is_file()


@test
def test_the_stand_in_hkv_child_outlives_its_parent_alone(ctx: Ctx):
    from halo_harness.bg_run import pid_alive
    from halo_harness.closing import _signal_tree
    from halo_harness.providers.local_runtime import find_free_port
    from tests.helpers.engine_home import FAKE
    with EngineHome() as h:
        h.fake_state.mkdir(parents=True, exist_ok=True)
        parent = subprocess.Popen([sys.executable, str(FAKE), "horizonkv", "serve", str(h.checkpoint("m")), "--port",
                                   str(find_free_port())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        child = None
        try:
            ctx.check("the child wrote its pid", _wait_file(h.fake_state / "hkv-child.pid"))
            child = h.hkv_child()
            parent.kill()
            parent.wait(10)
            ctx.check("a kill of the parent alone leaves the child serving", child and not _gone_within(child, 1.0))
        finally:
            if child and pid_alive(child):
                _signal_tree(child, hard=True)
            if parent.poll() is None:
                parent.kill()
        ctx.check("the test ended it", child is None or _gone_within(child))


@test
def test_every_stop_ends_hkvs_child_and_its_folder(ctx: Ctx):
    from halo_harness.closing_home_watch import _end_server, _release
    from halo_harness.providers.local_runtime import stop_managed_server
    with EngineHome() as h:
        ck = h.checkpoint("Qwen3-8B-4bit")
        # the last leg: a child that takes a second to go once it is asked, as a real server that frees a large model
        # does (POSIX: the watch's release waits for it; on Windows the tree is ended outright and nothing lingers)
        for how in ("halo local stop", "the home watch", "the closing path", "the home watch, a child slow to go"):
            os.environ.pop("FAKE_ENGINE_HKV_LINGER_S", None)
            if how.endswith("slow to go"):
                os.environ["FAKE_ENGINE_HKV_LINGER_S"] = "1"
            (h.fake_state / "hkv-child.pid").unlink(missing_ok=True)
            code, out = _local("serve", "--runtime", "horizonkv", "--model", str(ck))
            row, child = _row(h, "horizonkv"), h.hkv_child()
            kvd = Path(row["flags"]["kv_dir"])
            ctx.check(f"{how}: served through a child, got {code} {out!r}", code == 0 and child and child != row["pid"]
                      and kvd.is_dir())
            if how == "halo local stop":
                _local("stop", "horizonkv")
            elif how.startswith("the home watch"):
                _end_server(row["pid"], row["proc_start"])
                _release(str(h.state), row["pid"])
            else:
                ok, _line = stop_managed_server(row["model"], state_dir=h.state)
                ctx.check(f"{how}: stopped, got {_line!r}", ok)
            ctx.check(f"{how}: the parent and its child gone within five seconds", _gone_within(row["pid"])
                      and _gone_within(child))
            ctx.check(f"{how}: its cache folder went with them", not kvd.exists())
            if how.startswith("the home watch"):  # the watch ends the server; the row goes at the next stop or sweep
                _local("stop", "horizonkv")
        os.environ.pop("FAKE_ENGINE_HKV_LINGER_S", None)


@test
def test_the_cache_folder_removal_never_follows_a_link(ctx: Ctx):
    from halo_harness.engines.kv import release
    with EngineHome() as h:
        outside = h.root / "outside"
        outside.mkdir()
        (outside / "theirs.txt").write_text("not Halo's", encoding="utf-8")
        mine = h.root / "halo-kv-horizonkv-abc123"
        mine.mkdir()
        (mine / "hkv_1").mkdir()
        (mine / "hkv_1" / "l4.blk").write_bytes(b"x" * 16)
        linked = _link(mine / "a-link", outside)
        ctx.check("removed, a link inside it removed as a link", release({"flags": {"kv_dir": str(mine)}}) == ""
                  and not mine.exists())
        ctx.check(f"what the link pointed at is untouched (a link made: {linked})", (outside / "theirs.txt").is_file())
        as_link = h.root / "halo-kv-horizonkv-def456"
        if _link(as_link, outside):
            said = release({"flags": {"kv_dir": str(as_link)}})
            ctx.check(f"a link in the folder's place is left as it is, got {said!r}", "is a link now" in said
                      and (outside / "theirs.txt").is_file())
        other = h.root / "not-halos"
        other.mkdir()
        said = release({"flags": {"kv_dir": str(other)}})
        ctx.check(f"a folder Halo did not make is left, got {said!r}", other.is_dir() and "not a folder Halo made" in said)
        alive = h.root / "halo-kv-horizonkv-live"
        alive.mkdir()
        from halo_harness.bg_run import process_start_time
        said = release({"pid": os.getpid(), "proc_start": process_start_time(os.getpid()), "flags": {"kv_dir": str(alive)}})
        ctx.check(f"a folder whose process still runs stays, got {said!r}", alive.is_dir() and "stays" in said)


def _kv_row(h, name: str, port: int, **row) -> dict:
    """A horizonkv row a crash left (its pid gone) and the cache folder it names."""
    p = h.root / f"halo-kv-horizonkv-{name}"
    (p / "hkv_1").mkdir(parents=True)
    (p / "hkv_1" / "l4.blk").write_bytes(b"x" * 16)
    return {"id": "horizonkv", "kind": "horizonkv", "model": f"m-{name}", "pid": 2 ** 22 + 7, "proc_start": "1",
            "port": port, "base_url": f"http://127.0.0.1:{port}/v1", "flags": {"kv_dir": str(p)}, **row}


@test
def test_every_registry_write_that_takes_a_row_out_takes_its_folder(ctx: Ctx):
    from halo_harness.providers import local_runtime as R
    with EngineHome() as h:
        writes = {"the same model started again": lambda r: R._upsert_registry_entry(h.state, {"model": r["model"]}),
                  "a liveness probe found it dead": lambda r: R.drop_stale_registry_entry(h.state, r["model"],
                                                                                          r["base_url"]),
                  "its row dropped": lambda r: R.drop_registry_entries(h.state, [(r["model"], r["pid"])])}
        for i, (how, write) in enumerate(writes.items()):
            row, other = _kv_row(h, f"a{i}", 9), _kv_row(h, f"b{i}", 10, id="other", model=f"keep{i}")
            R.save_registry(h.state, [row, other])
            write(row)
            ctx.check(f"{how}: the row's folder went, the other row's stays", not Path(row["flags"]["kv_dir"]).exists()
                      and Path(other["flags"]["kv_dir"]).is_dir())
        from halo_harness.bg_run import process_start_time
        live = _kv_row(h, "live", 11, pid=os.getpid(), proc_start=process_start_time(os.getpid()))
        R.release_left([live], [])
        ctx.check("a row whose process still runs keeps its folder", Path(live["flags"]["kv_dir"]).is_dir())


@test
def test_a_stop_the_process_outlives_keeps_the_row_and_its_folder(ctx: Ctx):
    from halo_harness.children import read_start
    from halo_harness.engines import adapter
    from halo_harness.providers import local_runtime as R
    with EngineHome() as h:
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL)
        try:
            row = _kv_row(h, "held", 12, pid=sleeper.pid, proc_start=read_start(sleeper.pid))
            R.save_registry(h.state, [row])
            saved, adapter.end_tree = adapter.end_tree, lambda pid, start=None: "asked to end"  # it does not end
            try:
                got = adapter.stop_row(row, state_dir=h.state)
                ok, line = R.stop_managed_server(row["model"], state_dir=h.state)
            finally:
                adapter.end_tree = saved
            kvd = Path(row["flags"]["kv_dir"])
            ctx.check(f"not stopped: the row and the folder stay, got {got} {line!r}", not got["ok"] and "still runs"
                      in got["say"] and not ok and "still runs" in line and _row(h, "horizonkv") and kvd.is_dir())
            sleeper.kill()
            sleeper.wait(10)
            got = adapter.stop_row(row, state_dir=h.state)
            ctx.check(f"once it has ended: stopped, row and folder gone, got {got}", got["ok"] and not kvd.exists()
                      and not _row(h, "horizonkv"))
        finally:
            if sleeper.poll() is None:
                sleeper.kill()
                sleeper.wait(10)


def _link(at: Path, to: Path) -> bool:
    """A symbolic link, or on Windows where that needs a privilege a junction (mklink /J); False when neither."""
    try:
        os.symlink(str(to), str(at), target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(to)], capture_output=True, timeout=20)
        return r.returncode == 0 and at.exists()
    return False


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
