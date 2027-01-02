"""halo_harness.providers.local_server -- Halo 3.3.5.0 R5: a local server Halo starts for a model file on disk, its
health, its log, and stopping it (the command line is providers/local_server_cmd.py).

    start(model_path, *, runtime, port=0, window, ngl, parallel, kv_type, flash_attn, log_dir, ...) -> ServerInfo
    stop(id_or_port, *, state_dir)    terminate, then kill after STOP_GRACE_S
    tail(id, n, *, state_dir)         the last lines of <state>/local/servers/<id>.log
    status(id, *, state_dir)          /health (and /slots when llama-server answers it)
    servers(state_dir)                every server in the registry, each with whether its process lives
    exit_sweep(state_dir)             at a Halo process's exit: its own servers, and those whose starter is gone
                                      while no other Halo process runs on this home -- unless `keep`

The server's stdout and stderr go to its log; `/health` is polled until it answers ok, up to `wait_s` (the default
scales with the file's size, providers/local_runtime._startup_timeout_for_size), past which the answer says "still
loading" and the server keeps going. Each server is a row of the managed-servers registry the probe already reads
(<state>/run/local-servers.json, providers/local_runtime.py), so the catalog lists it as `hf:local/<model>` and
Local -> Hosts shows it: {id, kind, model, model_path, runtime, pid, port, base_url, flags, sources, log, keep, ready,
started, halo: true, owner_pid, ...}. A server Halo did not start has no row: it is listed from the probe and is
stopped where it was started.
"""

from __future__ import annotations

import os
from halo_harness import subprocess_safe as subprocess
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

POLL_S = 0.25
FMT = {"llama-server": "llama-server", "mlx": "mlx_lm"}


@dataclass
class ServerInfo:
    id: str
    model: str
    kind: str
    port: int
    url: str
    pid: Optional[int] = None
    ready: bool = False
    ok: bool = True
    say: str = ""
    flags: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    argv: list = field(default_factory=list)
    log: str = ""
    keep: bool = False
    model_path: str = ""


def servers_dir(state_dir) -> Path:
    return Path(state_dir) / "local" / "servers"


def _entry(state_dir, key) -> Optional[dict]:
    from halo_harness.providers.local_runtime import load_registry
    k = str(key).strip()
    rows = load_registry(state_dir)
    return next((e for e in rows if e.get("id") == k), None) or next(
        (e for e in rows if k.isascii() and k.isdigit() and int(k) == e.get("port")), None) or next((e for e in rows if e.get("model") == k), None)


def start(model_path, *, runtime: str, port: int = 0, window: int, ngl: int, parallel: int = 1, kv_type=None,
          flash_attn: bool = False, log_dir=None, num_predict=None, model: str = "", keep: bool = False, state_dir=None,
          wait_s: Optional[float] = None, sources: Optional[dict] = None, prefix: Optional[list] = None) -> ServerInfo:
    from halo_harness.children import read_start  # 3.6.0.1: read again while unreadable
    from halo_harness.providers import local_runtime as R
    from halo_harness.providers import local_server_cmd as C
    from halo_harness.local_pool.launch import _no_key_file  # 3.6.0.48 D2: the pool's reading of a refused flag
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    path = Path(model_path)
    model = model or (path.stem if path.suffix.lower() == ".gguf" else path.name)
    port = int(port) if port else R.find_free_port()
    sid = f"{'mlx' if runtime == 'mlx' else 'llama'}-{port}"
    info = ServerInfo(id=sid, model=model, kind=runtime, port=port, url=f"http://127.0.0.1:{port}", keep=bool(keep),
                      model_path=str(path), sources=dict(sources or {}))
    if prefix is None:
        prefix, why = C.binary(runtime, state_dir=state_dir)
        info.sources["binary"] = why
        if prefix is None:
            info.ok, info.say = False, why
            return info
    flags = {"window": int(window), "ngl": int(ngl), "parallel": int(parallel or 1), "kv_type": kv_type,
             "flash_attn": bool(flash_attn), "num_predict": num_predict}
    info.flags = flags
    # 3.6.0.48 D2 (L902): a llama-server on loopback gets a fresh key in a private file (mlx_lm.server has no key option)
    key_file, key = C.loopback_key(state_dir, sid) if runtime != "mlx" else (None, None)
    info.argv = (C.mlx_argv(prefix, path=path, port=port) if runtime == "mlx"
                 else C.llama_argv(prefix, path=path, model=model, port=port, flags=flags, key_file=key_file))
    log = Path(log_dir or servers_dir(state_dir)) / f"{sid}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    info.log = str(log)
    proc = _spawn(info.argv, info, log, keep, runtime)
    if proc is None:
        return info

    def enter(proc):
        R._register_popen(proc)
        info.pid = proc.pid
        from halo_harness.closing import server_owner  # 3.6.0.0 R10: a home-tied server's owner is its home watch
        owner_pid, owner_start = server_owner(proc, bool(keep), state_dir)
        entry = {"model": model, "runtime": FMT.get(runtime, runtime), "pid": proc.pid, "port": port,
                 "base_url": f"{info.url}/v1", "started": datetime.now(timezone.utc).isoformat(), "keep": bool(keep),
                 "owner_pid": owner_pid, "owner_start": owner_start, "proc_start": read_start(proc.pid),
                 "cmdline": list(info.argv), "ready": False, "id": sid, "kind": runtime, "model_path": str(path),
                 "flags": flags, "sources": info.sources, "log": str(log), "halo": True,
                 "launcher_pid": os.getpid(), "home_tied": owner_pid != os.getpid()}  # 3.6.0.0 R10: its home watch owns it
        if key_file is not None:
            entry["key_file"] = str(key_file)  # 3.6.0.48 D2 (L902): where Halo's own clients read it (key_for_url)
        with R._registry_lock(state_dir):  # keyed by id: two servers of one model are two rows
            old = R.load_registry(state_dir)
            rows = [e for e in old if e.get("id") != sid and e.get("port") != port] + [entry]
            R.save_registry(state_dir, rows)
        R.release_left(old, rows)  # 3.6.0.51: an engine row this replaced takes its cache folder with it

    enter(proc)
    size = path.stat().st_size if path.is_file() else None
    cap = wait_s if wait_s is not None else R._startup_timeout_for_size(size)
    end = time.monotonic() + cap
    while True:
        code, _body = C.get(f"{info.url}/health", timeout=1.0)
        if code == 200:
            info.ready = True
            break
        if proc.poll() is not None:
            R.drop_registry_entries(state_dir, [(model, proc.pid)])
            R._forget_popen(proc.pid)
            if key_file is not None and "key" not in info.sources and _no_key_file(log):
                # 3.6.0.48 D2: a build without --api-key-file: once more with --api-key, said (the pool's way)
                real = C.llama_argv(prefix, path=path, model=model, port=port, flags=flags, key=key)
                info.argv, info.sources["key"] = _redact(real), KEY_ARGV
                proc = _spawn(real, info, log, keep, runtime)
                if proc is None:
                    return info
                enter(proc)
                continue
            info.ok = False
            info.say = f"{runtime} exited ({proc.returncode}) before it answered /health: " + " | ".join(C.tail_lines(log, 6))
            return info
        if time.monotonic() >= end:
            break
        time.sleep(POLL_S)
    _mark(state_dir, sid, ready=info.ready)
    info.say = (f"serving {model} on {info.url} -- use it as hf:local/{model}" if info.ready else
                f"still loading after {cap:.0f} s: it goes on in the background (halo local log {sid} shows its progress)")
    if info.sources.get("key") == KEY_ARGV:
        info.say += f" ({KEY_ARGV})"
    return info


KEY_ARGV = ("this llama-server does not know --api-key-file: started again with --api-key, so its key is on its command "
            "line (the process list shows it to local users); a newer build reads the file")


def _redact(argv: list) -> list:
    return [("***" if i and argv[i - 1] == "--api-key" else x) for i, x in enumerate(argv)]


def _spawn(argv: list, info: ServerInfo, log: Path, keep: bool, runtime: str):
    """The server's process for `argv`, its output to `log` (a key on the command line written as ***); None, said in
    `info`, when it did not start."""
    with open(log, "ab") as out:
        out.write(f"--- halo starts: {' '.join(_redact(argv))}\n".encode("utf-8"))
        out.flush()
        try:  # 3.3.14.0 R2 (REVIEW #22): a tool child's environment, Halo's provider keys left out
            from halo_harness.engines.launch_env import child_env
            from halo_harness.closing import server_kw  # 3.6.0.0 R10: --keep, home-tied, or this halo's own child
            return subprocess.Popen(argv, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    **server_kw(bool(keep), child_env()))
        except OSError as e:
            info.ok, info.say = False, f"{runtime} did not start: {e}"
            return None


def _mark(state_dir, sid: str, **fields) -> None:
    from halo_harness.providers import local_runtime as R
    with R._registry_lock(state_dir):
        rows = R.load_registry(state_dir)
        for e in rows:
            if e.get("id") == sid:
                e.update(fields)
        R.save_registry(state_dir, rows)


def stop(key, *, state_dir) -> dict:
    from halo_harness.providers import local_runtime as R
    from halo_harness.providers import local_server_cmd as C
    e = _entry(state_dir, key)
    if e is None or not e.get("halo"):
        return {"ok": False, "ours": e is not None, "say": f"no server Halo started is {key!r}: a server Halo did not "
                "start is stopped where it was started (halo local servers lists Halo's)"}
    from halo_harness.engines.descriptors import is_engine
    if is_engine(e.get("kind")):  # 3.3.13.0 R1: the descriptor's stop, the entry and its key file (engines/adapter.py)
        from halo_harness.engines.adapter import stop_row
        return stop_row(e, state_dir=state_dir)
    who = R.entry_identity(e)
    if who == "unproven":  # fx jb10 repair: neither signalled nor forgotten
        return {"ok": False, "id": e["id"], "say": f"did not stop {e['kind']} {e['id']} ({e['model']}): {R.unproven_line(e)}"}
    how = C.halt(e["pid"], start=e.get("proc_start")) if who == "proven" else "its pid has ended or belongs to another process now: nothing signalled"
    R.drop_registry_entries(state_dir, [(e.get("model"), e.get("pid"))])
    from halo_harness.voice import is_voice_runtime
    if is_voice_runtime(e.get("kind")):  # 3.3.9.0 R1: a speech server's `stt` / `tts` entry goes with it
        from halo_harness.voice.launch import forget
        forget(str(e["id"]))
    return {"ok": True, "id": e["id"], "say": f"stopped {e['kind']} {e['id']} ({e['model']} on port {e['port']}): {how}"}


def tail(key, n: int = 40, *, state_dir) -> dict:
    from halo_harness.providers import local_server_cmd as C
    e = _entry(state_dir, key)
    if e is None:  # 3.3.14.0 R2 (REVIEW #39): only a registry row's log, never a path built from the id
        return {"ok": False, "path": "", "lines": [], "say": f"no server Halo started is {key!r} (halo local servers)"}
    path = Path(e["log"]) if e.get("log") else servers_dir(state_dir) / f"{e.get('id') or key}.log"
    lines = C.tail_lines(path, n)
    return {"ok": bool(lines) or path.is_file(), "path": str(path), "lines": lines,
            "say": "" if path.is_file() else f"no log for {key!r} under {servers_dir(state_dir)}"}


def status(key, *, state_dir) -> dict:
    e = _entry(state_dir, key)
    if e is None:
        return {"ok": False, "say": f"no server Halo started is {key!r}"}
    from halo_harness.providers.local_server_cmd import get
    url = f"http://127.0.0.1:{e['port']}"
    code, health = get(f"{url}/health")
    loading = isinstance(health, dict) and health.get("status") == "loading"  # an engine's /health is 200 while it loads
    out = {"ok": True, "id": e.get("id"), "health": health if code else None, "status": code, "ready": code == 200 and not loading,
           "say": "ready" if code == 200 and not loading else "still loading" if loading else ("still loading" if code == 503 else f"not answering ({health})")}
    if code == 200 and e.get("kind") == "llama-server":
        scode, slots = get(f"{url}/slots")
        out["slots"] = slots if scode == 200 else None
        if not e.get("ready"):
            _mark(state_dir, e["id"], ready=True)
    return out


def servers(state_dir) -> list:
    from halo_harness.bg_run import pid_alive
    from halo_harness.providers.local_runtime import load_registry
    from halo_harness.engines.adapter import alive  # 3.3.13.0 R1: a supervised engine's supervisor runs it, not Halo
    from halo_harness.engines.launch import settle
    rows = load_registry(state_dir)
    settle(state_dir, rows)
    return [{**e, "alive": alive(e) if e.get("settled") else pid_alive(e.get("pid"))} for e in rows if e.get("halo")]


def view(info: ServerInfo) -> dict:
    return asdict(info)


def _others_alive(state_dir) -> bool:
    from halo_harness.bg_run import pid_alive
    try:
        from halo_harness.remote.registry import list_live
        # 3.6.0.25 G: a `guest` row is Claude Code's bridge, not a Halo: it keeps no model server running
        if any(r.get("pid") not in (None, os.getpid()) and r.get("kind") != "guest" for r in list_live()):
            return True
        from halo_harness.studio.launch import read_info
        info = read_info(Path(state_dir)) or {}
        return info.get("pid") not in (None, os.getpid()) and pid_alive(info.get("pid"))
    except Exception:
        return False


def exit_sweep(state_dir=None) -> list:
    """Stop this process's servers, and the ones whose starter has exited when no other Halo runs here (not `keep`)."""
    from halo_harness.bg_run import pid_alive
    from halo_harness.providers.local_runtime import _entry_owned_by_this_process
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    try:
        rows = [e for e in servers(state_dir) if not e.get("keep")]
        others = None
        out = []
        for e in rows:
            mine = _entry_owned_by_this_process(e) or e.get("launcher_pid") == os.getpid()
            if not mine:
                others = _others_alive(state_dir) if others is None else others
                if others or (not e.get("home_tied") and pid_alive(e.get("owner_pid"))):
                    continue
            out.append(stop(e["id"], state_dir=state_dir))
        return out
    except Exception:
        return []
