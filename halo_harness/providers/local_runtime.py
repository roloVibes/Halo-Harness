"""halo_harness.providers.local_runtime -- Halo 2.0.3 round 5c (brief item
3, "use it, option A"): starts/stops a managed `llama-server`/`mlx_lm`
child process serving one file-backed model on a free loopback port, and
the on-disk registry (`~/.halo/run/local-servers.json`) that survives
across `halo` invocations so `halo local stop <model>` (a FRESH process)
can still find and kill it by pid.

Never put on PATH, never bound beyond `127.0.0.1` (every other local
server/probe in this codebase is loopback-first; the managed runtime
follows the same default). `headless.py`/`controller.py` call
`stop_all_managed_servers_except_kept` from the same `finally:`/`atexit`
spots that already stop background Bash jobs, so a
served model never outlives the `halo` process that started it unless
`keep: true` was set.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import logging
import os
import socket
from halo_harness import subprocess_safe as subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

log = logging.getLogger("bridge")

_READY_POLL_INTERVAL_S = 0.2
# Review fix pass (finding 15): the fixed 10 s wait killed a managed
# `mlx_lm.server` on its very first use every single time -- `mlx_lm.
# server --model <repo>` downloads (and loads) the whole Hub repo BEFORE
# it ever binds its port, which a multi-GB repo on an ordinary connection
# cannot do in 10 s. `_startup_timeout_for_size` scales the budget by the
# model's own byte size when it's known (always, for a llama-server file
# already sitting on local disk -- `start_managed_server` reads `Path.
# stat()` itself); `_DEFAULT_STARTUP_TIMEOUT_S` is the floor every
# timeout still respects (process-spawn overhead alone, on a model that's
# tiny or whose size genuinely can't be read).
_DEFAULT_STARTUP_TIMEOUT_S = 10.0
# A conservative "this will finish well inside the budget on anything
# but a genuinely broken box" assumed sustained throughput for a first-
# time download-then-load -- a slow home connection/disk FLOOR, never a
# target; a faster link/box simply finishes with time to spare.
_STARTUP_BYTES_PER_SECOND_FLOOR = 20 * 1024 * 1024
# `mlx_lm`'s own Hub repo size is usually NOT knowable ahead of the first
# download (`huggingface_mlx.ensure_mlx_server` passes it through when the
# repo is already -- even partially -- in the Hub cache; unknown
# otherwise) -- this floor stands in for "large enough that 10s was
# always hopeless" rather than silently falling back to that same 10s.
_MLX_UNKNOWN_SIZE_MINIMUM_S = 600.0
_STDERR_TAIL_BYTES = 4000


@dataclass(frozen=True)
class ManagedServer:
    model: str
    runtime: str  # "llama-server" | "mlx_lm"
    pid: int
    port: int
    base_url: str
    started: str
    keep: bool
    # Review fix pass (finding 2): who started it and what it actually is,
    # recorded so a LATER stop -- this process at exit, or a fresh `halo
    # local stop`/`halo` invocation reading the registry file cold -- can
    # tell "mine", "another session's", and "stale, pid now reused by
    # something unrelated" apart before signalling anything.
    owner_pid: int = -1
    owner_start: "Optional[str]" = None  # bg_run.process_start_time(owner_pid) at creation
    proc_start: "Optional[str]" = None  # bg_run.process_start_time(pid) at creation
    cmdline: list = field(default_factory=list)
    key_file: "Optional[str]" = None  # 3.6.0.48 D2 (L902): a llama-server's key file (local_server_cmd.key_for_url)
    # Written `False` right after the child spawns (so a halo that dies
    # mid-load still leaves a record the next stop / exit sweep can act on)
    # and flipped to `True` once `/v1/models` answers.
    ready: bool = True


def runtimes_dir(state_dir) -> Path:
    return Path(state_dir) / "runtimes"


def registry_path(state_dir) -> Path:
    return Path(state_dir) / "run" / "local-servers.json"


def load_registry(state_dir) -> "list[dict]":
    try:
        data = json.loads(registry_path(state_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save_registry(state_dir, entries: "list[dict]") -> None:
    path = registry_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def _registry_lock(state_dir, *, timeout: float = 5.0):
    """Review fix pass (finding 2), last bullet: "serialize registry
    writes with a lock file" -- a plain create-exclusive lock FILE beside
    the registry (this project has no existing cross-platform flock/
    msvcrt helper and declines the psutil dependency the review's own fix
    text offers as an alternative), so two `halo` processes racing a
    start/stop never do load-modify-save over each other and silently
    drop one of their entries. `O_CREAT|O_EXCL` is atomic on every OS this
    project supports. A lock file older than `timeout` is assumed
    abandoned by a process that crashed between creating and removing it,
    and is stolen rather than waited on forever; giving up at the
    deadline and proceeding WITHOUT the lock (never raising, never
    hanging) is the same degrade-rather-than-block posture every other
    best-effort registry helper in this module already has."""
    path = registry_path(state_dir).with_name(registry_path(state_dir).name + ".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    held = False
    token = f"{os.getpid()}:{time.monotonic_ns()}"
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, token.encode("ascii"))
            finally:
                os.close(fd)
            held = True
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > timeout:
                    path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= deadline:
                break
            time.sleep(0.05)
        except OSError:
            break
    try:
        yield
    finally:
        if held:
            # Only a lock this call created: a holder that overran the stale
            # threshold may have had its file stolen and re-created by another
            # process, and that newer lock is not ours to remove.
            try:
                if path.read_text(encoding="ascii", errors="replace") == token:
                    path.unlink(missing_ok=True)
            except OSError:
                pass


def _upsert_registry_entry(state_dir, entry: dict) -> None:
    """Replace any entry for the same model with `entry`, under the lock."""
    with _registry_lock(state_dir):
        old = load_registry(state_dir)
        entries = [e for e in old if e.get("model") != entry.get("model")]
        entries.append(entry)
        save_registry(state_dir, entries)
    release_left(old, entries)


def drop_stale_registry_entry(state_dir, model: str, base_url: str) -> None:
    """Remove the row for `model` at `base_url` that a liveness probe just
    found dead (left by a reboot or crash). A row marked `ready: false`
    whose process still exists is another session mid-load, not stale, and
    stays."""
    from halo_harness.bg_run import pid_alive
    with _registry_lock(state_dir):
        entries = load_registry(state_dir)
        kept = [e for e in entries if not (
            e.get("model") == model and e.get("base_url") == base_url
            and not (e.get("ready") is False and pid_alive(e.get("pid"))))]
        if len(kept) != len(entries):
            save_registry(state_dir, kept)
    release_left(entries, kept)


def drop_registry_entries(state_dir, victims: "list[tuple]") -> None:
    """Remove the entries matching any `(model, pid)` in `victims`, judged on
    the file's CURRENT contents (never a stale snapshot), under the lock."""
    if not victims:
        return
    gone = {(m, p) for m, p in victims}
    with _registry_lock(state_dir):
        entries = load_registry(state_dir)
        kept = [e for e in entries if (e.get("model"), e.get("pid")) not in gone]
        if len(kept) != len(entries):
            save_registry(state_dir, kept)
    release_left(entries, kept)


def release_left(before: list, after: list) -> None:
    """3.6.0.51: every write here that takes rows out of the registry: an engine's cache folder goes with its row, once
    its process has ended (engines/kv.release_left)."""
    from halo_harness.engines.kv import release_left as release
    release(before, after)


def _end_entry(e: dict) -> None:
    """3.6.0.51: an engine whose program serves through a child of its own ends as a group or tree (adapter.end_tree);
    every other server as before."""
    from halo_harness.engines.descriptors import get
    if ((get(e.get("kind")) or {}).get("start") or {}).get("children") and isinstance(e.get("pid"), int):
        from halo_harness.engines.adapter import end_tree
        end_tree(e["pid"], start=e.get("proc_start"))
    else:
        _terminate_pid(e.get("pid"))


def _keep_kw(keep, env: dict) -> dict:
    """3.6.0.0 R10 (closing.py): a server marked keep leaves this halo's Job object and carries a kept marker."""
    from halo_harness.closing import keep_kw
    return keep_kw(bool(keep), env)


def _owner_fingerprint() -> "tuple[int, Optional[str]]":
    """This process's own `(pid, start_time)` -- recorded on every entry
    it creates (see `ManagedServer.owner_pid`/`owner_start`'s own
    docstring)."""
    from halo_harness.bg_run import process_start_time
    pid = os.getpid()
    return pid, process_start_time(pid)


def _entry_owned_by_this_process(entry: dict) -> bool:
    """True only for an entry recorded by the SAME running process asking
    the question -- review fix pass finding 2: `stop_all_managed_servers_
    except_kept` must stop only servers THIS process started, never a
    second session's managed server or a stale entry a crashed/closed one
    left behind. `halo local stop <model>` stays the explicit, user-
    directed way to stop any other entry by name. A bare pid match is not
    enough (the OS reuses pids across separate processes), so a recorded
    `owner_start` must also agree with this process's own start time right
    now -- `None` on either side (a pre-upgrade entry with no owner
    fields, or a platform `bg_run.process_start_time` can't read) can't
    disprove a match, so it is NOT treated as a refusal, the same
    tolerant default `bg_run.is_our_process` already uses for the
    identical pid-reuse problem."""
    if entry.get("owner_pid") != os.getpid():
        return False
    recorded = entry.get("owner_start")
    if not recorded:
        return True
    from halo_harness.bg_run import process_start_time
    mine = process_start_time(os.getpid())
    return mine is None or mine == recorded


def _entry_process_matches(entry: dict) -> bool:
    """"Is `entry['pid']` still the SAME OS process that was recorded", run
    right before signalling it. 3.6.0.0 fx (jb10): only a proof counts --
    this process holds the server's Popen handle, or the start time recorded
    is read again now and equals it (children.provably_same). An unknown
    start time on either side is NOT a match: Halo never signals on a pid
    alone (a pid number is reused after a reboot or a long day)."""
    pid = entry.get("pid")
    recorded = entry.get("proc_start")
    from halo_harness.children import provably_same
    if provably_same(pid, recorded):
        return True
    with _POPEN_LOCK:
        held = pid in _POPEN_HANDLES
    if not held:
        return False
    # a server this process started and still holds: its handle is the proof, unless a start time read now
    # contradicts the one recorded
    from halo_harness.bg_run import process_start_time, start_matches
    current = process_start_time(pid) if recorded else None
    return current is None or start_matches(pid, recorded, current)


def entry_identity(entry: dict) -> str:
    """'proven' (signal it), 'unproven' (the pid runs and nothing read contradicts the record, but its identity cannot
    be proven: signal nothing and KEEP its row, or Halo forgets a process that may be its own), or 'other' (the pid is
    gone or its start time contradicts the record: the row is stale)."""
    if _entry_process_matches(entry):
        return "proven"
    from halo_harness.children import same_process
    return "unproven" if same_process(entry.get("pid"), entry.get("proc_start")) else "other"


def unproven_line(entry: dict) -> str:
    return (f"pid {entry.get('pid')} on port {entry.get('port')} still runs but cannot be proven to be that server "
            f"(its start time is unknown): nothing was signalled and its record is kept; `halo ps` lists it")


def find_free_port() -> int:
    """Bind to port 0 for an OS-assigned free port, then release it -- the
    same small-TOCTOU-race-accepted pattern `tests/helpers/mock_openai.
    free_port` already uses for test servers."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def llama_server_argv(binary_argv: list, *, model_path, port: int, context_length: Optional[int] = None,
                       model: Optional[str] = None, key_file=None, key: Optional[str] = None) -> list:
    """Brief item 3's own exact flags: `-m <file> -c <fit> -ngl 99 -fa on
    --port <p> --host 127.0.0.1`. `-c` is omitted (llama-server's own
    documented default, "0, meaning load from the model" -- LOCAL-MODELS-
    RESEARCH.md section 8) only when `context_length` isn't known.

    Review fix pass (finding 12): `--alias <model>`, right after `-m`,
    when `model` is given (every real caller always has one -- the
    registry/Halo-side id `start_managed_server` records this server
    under) -- without it, llama-server's own `/v1/models` reports the
    `-m` PATH as its `id` (the llama.cpp server README's own example),
    never the bare file stem/registry key Halo looks context back up by,
    so that lookup always missed. `--alias` makes the served id equal
    the Halo-side name, so the probe/resolver (`huggingface_local_probe.
    probe_models_endpoint`, `huggingface_local_resolve.resolve_managed_
    server_by_model`) can compare against it directly."""
    argv = list(binary_argv) + ["-m", str(model_path)]
    if model:
        argv += ["--alias", str(model)]
    if context_length:
        argv += ["-c", str(context_length)]
    argv += ["-ngl", "99", "-fa", "on", "--port", str(port), "--host", "127.0.0.1"]
    if key_file is not None:  # 3.6.0.48 D2 (L902): the key in a private file (local_server_cmd.loopback_key)
        argv += ["--api-key-file", str(key_file)]
    elif key:  # 3.6.0.48 review: a build that does not know --api-key-file (start_managed_server's second start)
        argv += ["--api-key", str(key)]
    return argv


def mlx_lm_server_argv(binary_argv: list, *, model_path, port: int) -> list:
    """Brief item 3's own exact flags: `--model <dir> --port <p>` -- no
    `--host` (GPU-RESEARCH.md section 7: mlx_lm.server's own flags are
    UNCONFIRMED at the exact-name level this round; adding an unconfirmed
    flag risks the whole spawn failing outright, so this follows the
    brief's literal example rather than guessing one)."""
    return list(binary_argv) + ["--model", str(model_path), "--port", str(port)]


def find_runtime_binary(runtime: str, *, state_dir=None) -> "Optional[list]":
    """The argv PREFIX to invoke `runtime` ("llama-server" | "mlx_lm"), or
    `None` when not found. `mlx_lm` installs as a Python package (`pip
    install mlx-lm`, GPU-RESEARCH.md section 7), never a standalone PATH
    binary -- "found" means `import mlx_lm` would succeed, invoked as
    `python -m mlx_lm.server`. `llama-server` is checked on PATH first,
    then under `~/.halo/runtimes/<version>/` (newest version first, by
    name -- the directory name IS the release tag this round's fetcher
    names it after) for a file literally named `llama-server`(`.exe`) --
    a recursive search rather than one hard-coded internal path, since the
    official release archive's own internal layout per OS was not
    independently confirmed this round."""
    if runtime == "mlx_lm":
        import importlib.util
        from halo_harness.selfexec import python_argv  # never the project folder's own mlx_lm (it runs there)
        return python_argv("mlx_lm.server") if importlib.util.find_spec("mlx_lm") is not None else None
    if runtime != "llama-server":
        return None
    import shutil
    from halo_harness.engines.launch_env import vet  # 3.3.14.0 R2 (REVIEW #43): a PATH folder, never the cwd
    on_path, _why = vet(shutil.which("llama-server"), "llama-server")
    if on_path:
        return [on_path]
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    root = runtimes_dir(state_dir)
    if not root.is_dir():
        return None
    exe_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    for version_dir in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True):
        for candidate in sorted(version_dir.rglob(exe_name)):
            if candidate.is_file():
                return [str(candidate)]
    return None


def runtime_for_format(fmt: str) -> Optional[str]:
    """Which managed runtime serves a `providers.local_model_dirs.
    LocalModelFile.format` -- `"gguf"` -> `llama-server` everywhere;
    `"safetensors"`/`"mlx"` -> `mlx_lm`, Apple Silicon only (brief:
    llama-server serves GGUF, mlx_lm serves safetensors-shaped folders);
    `None` when nothing in this codebase manages a safetensors folder on
    this platform (option B -- `halo local import` -- may still apply)."""
    if fmt == "gguf":
        return "llama-server"
    if fmt in ("safetensors", "mlx") and sys.platform == "darwin":
        return "mlx_lm"
    return None


def _startup_timeout_for_size(size_bytes: Optional[int], *, minimum: float = _DEFAULT_STARTUP_TIMEOUT_S) -> float:
    """Review fix pass (finding 15): `minimum` (process-spawn overhead,
    never less) when `size_bytes` is unknown/non-positive; otherwise the
    bigger of `minimum` and "how long this many bytes takes at the
    conservative floor"."""
    if not isinstance(size_bytes, int) or isinstance(size_bytes, bool) or size_bytes <= 0:
        return minimum
    return max(minimum, size_bytes / _STARTUP_BYTES_PER_SECOND_FLOOR)


def _read_stderr_tail(path: Path, *, limit: int = _STDERR_TAIL_BYTES) -> str:
    """Best-effort last `limit` bytes of a managed child's own stderr
    file -- `""` on any failure (missing file, permission, a genuinely
    empty one), never raises; `start_managed_server`'s own failure
    message degrades to its plain sentence with nothing appended."""
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    return data[-limit:].decode("utf-8", "replace").strip()


def _wait_ready(base_url: str, *, timeout: float, proc: "subprocess.Popen") -> "tuple[bool, bool]":
    """Polls `/v1/models` up to `timeout`; returns `(ready, exited_early)`.

    Review fix pass (finding 15): `proc.poll()` is checked every poll --
    a child that has already QUIT (crashed, refused the args, whatever)
    is never confused with one that is simply still loading/downloading
    within its own budget; `exited_early=True` the moment the process is
    gone before `/v1/models` ever answered, so the caller can show the
    child's own stderr instead of a generic "did not answer in time"
    sentence that would be actively misleading for a process that is not
    even running any more. A child still alive at the deadline is NOT
    killed from in here -- `start_managed_server` decides that (and does
    the one `_terminate_pid` call) once this returns `(False, False)`."""
    from halo_harness.providers.huggingface_local_probe import probe_models_endpoint
    deadline = time.monotonic() + timeout
    while True:
        if probe_models_endpoint(base_url, timeout=min(2.0, timeout)) is not None:
            return True, False
        if proc.poll() is not None:
            return False, True
        if time.monotonic() >= deadline:
            return False, False
        time.sleep(_READY_POLL_INTERVAL_S)


def start_managed_server(*, model: str, runtime: str, binary_argv: list, model_path, context_length=None,
                          port: Optional[int] = None, keep: bool = False, state_dir=None,
                          startup_timeout: Optional[float] = None,
                          model_size_bytes: Optional[int] = None,
                          _key_on_argv: bool = False) -> "tuple[Optional[ManagedServer], Optional[str]]":
    """Spawns the child process, waits for `/v1/models` to answer, records
    it in the registry, and registers it in-process as `hf:local/<model>`
    for THIS session (`providers.huggingface_local_resolve.
    register_managed_server`). `(None, reason)` on any failure (unknown
    runtime, the binary itself failed to spawn, or it never answered
    within the startup budget -- the half-started process is terminated
    before returning).

    Review fix pass (finding 15): `startup_timeout`, when a caller gives
    one explicitly (every existing test that pins an exact deadline),
    is used AS-IS, unchanged from before this fix. `None` (every REAL
    caller -- `providers.local_use.serve_local_model`, `providers.
    huggingface_mlx.ensure_mlx_server` -- neither ever set it) now scales
    the budget by `model_size_bytes` (for `llama-server`, read straight
    off the LOCAL file when the caller didn't already know it -- always
    possible, the file is already fully on disk; `mlx_lm` downloads a
    Hub repo that may not be cached yet at all, so an unknown size there
    gets a much bigger flat floor instead of silently reusing the old,
    always-too-short 10s) rather than the fixed 10s that killed a
    `mlx_lm.server` downloading its first model on EVERY attempt."""
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    port = port if port is not None else find_free_port()
    key_file = None
    if runtime == "llama-server":
        from halo_harness.providers.local_server_cmd import loopback_key
        key_file, _key = loopback_key(state_dir, f"llama-{port}")  # 3.6.0.48 D2 (L902): a key for this machine's server
        argv = llama_server_argv(binary_argv, model_path=model_path, port=port, context_length=context_length,
                                  model=model, key_file=None if _key_on_argv else key_file,
                                  key=_key if _key_on_argv else None)
        if model_size_bytes is None:
            try:
                model_size_bytes = Path(model_path).stat().st_size
            except OSError:
                model_size_bytes = None
        default_minimum = _DEFAULT_STARTUP_TIMEOUT_S
    elif runtime == "mlx_lm":
        argv = mlx_lm_server_argv(binary_argv, model_path=model_path, port=port)
        default_minimum = _MLX_UNKNOWN_SIZE_MINIMUM_S if model_size_bytes is None else _DEFAULT_STARTUP_TIMEOUT_S
    else:
        return None, f"unknown runtime {runtime!r}"
    effective_timeout = (startup_timeout if startup_timeout is not None
                          else _startup_timeout_for_size(model_size_bytes, minimum=default_minimum))
    stderr_path = Path(tempfile.gettempdir()) / f"halo-local-runtime-{os.getpid()}-{time.monotonic_ns()}.stderr"
    try:
        stderr_file = open(stderr_path, "wb")
    except OSError:
        stderr_file = None
    from halo_harness.engines.launch_env import child_env  # 3.3.14.0 R2 (REVIEW #22): Halo's provider keys left out
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL,
                                 stderr=(stderr_file if stderr_file is not None else subprocess.DEVNULL),
                                 stdin=subprocess.DEVNULL, **_keep_kw(keep, child_env()))
    except OSError as e:
        if stderr_file is not None:
            stderr_file.close()
            stderr_path.unlink(missing_ok=True)
        return None, f"failed to start {runtime}: {e}"
    # FIX PASS (Kali/WSL live run): registered BEFORE `_wait_ready` so even
    # the "never answered in time" cleanup path below reaps it properly
    # (see `_terminate_pid`'s own docstring) instead of leaving a zombie.
    _register_popen(proc)
    base_url = f"http://127.0.0.1:{port}/v1"
    from halo_harness.children import read_start  # 3.6.0.1: read again while unreadable
    owner_pid, owner_start = _owner_fingerprint()
    entry = ManagedServer(model=model, runtime=runtime, pid=proc.pid, port=port, base_url=base_url,
                           started=datetime.now(timezone.utc).isoformat(), keep=bool(keep),
                           owner_pid=owner_pid, owner_start=owner_start,
                           proc_start=read_start(proc.pid), cmdline=_hide_key(argv), ready=False,
                           key_file=str(key_file) if key_file is not None else None)
    # Recorded before the (possibly multi-minute) readiness wait: a halo that
    # dies while the model loads still leaves a row `halo local stop` and the
    # next sweep can act on, instead of an invisible orphan on a loopback port.
    _upsert_registry_entry(state_dir, dict(entry.__dict__))
    try:
        ready, exited_early = _wait_ready(base_url, timeout=effective_timeout, proc=proc)
    except BaseException:
        _terminate_pid(proc.pid)
        drop_registry_entries(state_dir, [(model, proc.pid)])
        if stderr_file is not None:
            stderr_file.close()
        stderr_path.unlink(missing_ok=True)
        raise
    if not ready:
        drop_registry_entries(state_dir, [(model, proc.pid)])
        if stderr_file is not None:
            stderr_file.close()
        tail = _read_stderr_tail(stderr_path) if stderr_file is not None else ""
        # Review fix pass (finding 15): a child that already exited on
        # its own is never also sent a signal (`_terminate_pid` on an
        # already-dead pid is harmless either way -- it only reaps,
        # never raises -- but the message must say what actually
        # happened: it quit, nobody killed it for taking too long).
        _terminate_pid(proc.pid)
        try:
            stderr_path.unlink(missing_ok=True)
        except OSError:
            pass  # a lingering temp file is harmless -- never worth failing this call over
        suffix = f" -- stderr: {tail}" if tail else ""
        if exited_early and key_file is not None and not _key_on_argv and _refused_key_file(tail):
            # 3.6.0.48 review: a build without --api-key-file: once more with --api-key (local_server.start's way)
            return start_managed_server(model=model, runtime=runtime, binary_argv=binary_argv, model_path=model_path,
                                        context_length=context_length, port=port, keep=keep, state_dir=state_dir,
                                        startup_timeout=startup_timeout, model_size_bytes=model_size_bytes,
                                        _key_on_argv=True)
        if exited_early:
            return None, f"{runtime} exited before answering {base_url}/models{suffix}"
        return None, f"{runtime} did not answer {base_url}/models within {effective_timeout:.0f}s{suffix}"
    if stderr_file is not None:
        # Left in place (never unlinked) while the server itself keeps
        # running -- this process's OWN write handle is closed (the
        # child keeps its own inherited copy regardless), and on Windows
        # a file the child still has open cannot be unlinked out from
        # under it anyway. A long-lived kept server's small stderr log
        # in the OS temp dir is a reasonable trade for "can actually
        # show you why it died" -- the SAME trade finding 19 (temp
        # download dirs) already accepts elsewhere in this module.
        stderr_file.close()
    entry = dataclasses.replace(entry, ready=True)
    # The registry FILE is the one source of truth for "which hf:local/*
    # entry is this, for this session" -- `providers.huggingface_local_
    # resolve.resolve_local_server` reads it directly (its own fallback
    # after a configured manual entry and a live auto-detect probe), so
    # no separate in-memory registration step is needed here, and a
    # SEPARATE `halo` process started after this one can resolve it too.
    # Review fix pass (finding 2): the whole load-filter-append-save
    # sequence is now one locked transaction so a concurrent writer never
    # loses this entry (or has this entry lose one of its own).
    _upsert_registry_entry(state_dir, dict(entry.__dict__))
    return entry, None


def _refused_key_file(tail: str) -> bool:
    """The child's stderr says it does not know --api-key-file (the pool's reading: local_pool.launch._no_key_file)."""
    text = (tail or "").lower()
    return "--api-key-file" in text and any(w in text for w in ("invalid argument", "unknown argument", "unrecognized"))


def _hide_key(argv: list) -> list:
    return [("***" if i and argv[i - 1] == "--api-key" else x) for i, x in enumerate(argv)]


_POPEN_LOCK = threading.Lock()
_POPEN_HANDLES: dict = {}  # pid -> subprocess.Popen, for a server THIS process started


def _register_popen(proc) -> None:
    with _POPEN_LOCK:
        _POPEN_HANDLES[proc.pid] = proc


def _forget_popen(pid):
    with _POPEN_LOCK:
        return _POPEN_HANDLES.pop(pid, None)


def _collect_popen(pid) -> None:
    """3.6.0.51: a server THIS process started, once it has exited, is collected (its handle asked, and kept). On POSIX
    an exited program nobody has collected still counts as a process of its group (engines/kv.ended)."""
    with _POPEN_LOCK:
        proc = _POPEN_HANDLES.get(pid)
    if proc is not None:
        try:
            proc.poll()
        except Exception:
            pass


def _posix_proc_state(pid) -> Optional[str]:
    """The single-character STATE field from `/proc/<pid>/stat` (Linux/
    WSL; `None` when the file doesn't exist at all -- macOS, or the
    process is already fully gone). `"Z"` means zombie: already dead in
    every way that matters except its parent hasn't `wait()`-ed on it
    yet, so sending it ANOTHER signal (SIGKILL included) accomplishes
    nothing -- only a `wait()`/`waitpid()` by the parent clears it."""
    try:
        with open(f"/proc/{pid}/stat", "r") as f:
            content = f.read()
    except OSError:
        return None
    idx = content.rfind(")")  # `comm` (2nd field) may itself contain "( )"
    if idx == -1:
        return None
    fields = content[idx + 1:].split()
    return fields[0] if fields else None


def _pid_exists(pid) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True  # exists but e.g. permission denied to signal it


def _terminate_pid(pid) -> None:
    """FIX PASS (live run on Kali/WSL): the stub/real runtime process is
    a CHILD of whichever process called `start_managed_server` -- on
    POSIX, a bare `SIGTERM` with no `wait()` leaves a ZOMBIE (gone in
    every practical sense, but `os.kill(pid, 0)` still reports it as
    "alive" until its parent reaps it), which made `halo local stop`
    look like it had failed. Two paths:

    - SAME process that started it (`_POPEN_HANDLES` has the real
      `Popen` handle): `terminate()` then `wait(timeout=5)` -- this
      REAPS it, no zombie possible; `kill()` + a second `wait()` if it
      ignored SIGTERM.
    - NO handle (a fresh `halo local stop` process reading the registry
      file; also Windows, which has no `waitpid`-for-an-arbitrary-pid
      concept at all): send SIGTERM, then poll `os.waitpid(pid,
      os.WNOHANG)` for ~5s (guarded for `ChildProcessError` -- this pid
      is not our child, the common case for a fresh process), and only
      escalate to SIGKILL once the grace period elapses AND the process
      is still genuinely alive (never SIGKILL a zombie -- it cannot do
      anything with another signal)."""
    import signal
    proc = _forget_popen(pid)
    if proc is not None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
            return
        except Exception:
            log.debug("local_runtime: terminate() didn't reap pid %s within 5s, escalating to kill()", pid)
        try:
            proc.kill()
            proc.wait(timeout=5)
        except Exception:
            log.debug("local_runtime: kill() still didn't reap pid %s", pid, exc_info=True)
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError, TypeError):
        return
    if sys.platform == "win32":
        return  # SIGTERM on Windows already calls TerminateProcess -- no reaping concept applies
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        try:
            reaped_pid, _status = os.waitpid(pid, os.WNOHANG)
            if reaped_pid == pid:
                return
        except ChildProcessError:
            pass  # not our child -- nothing THIS process can reap; keep polling liveness below
        except OSError:
            return
        if not _pid_exists(pid):
            return
        time.sleep(0.2)
    if _pid_exists(pid) and _posix_proc_state(pid) != "Z":
        try:
            os.kill(pid, signal.SIGKILL)
        except (OSError, ProcessLookupError):
            pass


def stop_managed_server(model: str, *, state_dir=None) -> "tuple[bool, str]":
    """`halo local stop <model>` -- works from a FRESH process (reads the
    registry file, kills by recorded pid; there is no live `Popen` handle
    to rely on across invocations). This is the EXPLICIT, user-directed
    path (brief item 3, round 2 fix pass finding 2): it may stop an entry
    regardless of which process started it -- but, same as the at-exit
    sweep, it still refuses to SIGNAL a pid whose recorded start time no
    longer matches (a stale entry the OS has since reused for something
    unrelated); the stale record is still removed, just never signalled. A pid
    that still runs but cannot be proven (its start time unknown) is neither
    signalled nor forgotten: its record stays (fx jb10 repair)."""
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    with _registry_lock(state_dir):
        entries = load_registry(state_dir)
        match = next((e for e in entries if e.get("model") == model), None)
        if match is None:
            return False, f"no managed server recorded for {model!r}"
    who = entry_identity(match)
    if who == "unproven":  # fx jb10 repair: a live server Halo cannot prove keeps its record (never forgotten)
        return False, f"did not stop {model!r}: {unproven_line(match)}"
    from halo_harness.engines.kv import ended, release
    first = who == "proven" and bool((match.get("flags") or {}).get("kv_dir"))
    if first:  # 3.6.0.51: an engine with a cache folder ends before its row goes; a row in use stays
        _end_entry(match)
        if not ended(match):
            return False, (f"did not stop {model!r}: its process (pid {match.get('pid')}) still runs after the stop; "
                           "its record and its cache folder stay")
    drop_registry_entries(state_dir, [(model, match.get("pid"))])
    if who != "proven":
        return True, (f"removed a stale record for {model!r} (pid {match.get('pid')} on port "
                       f"{match.get('port')} is gone or is another process now; nothing was signalled)")
    if not first:
        _end_entry(match)
    left = release(match)  # 3.6.0.51: already gone with the row above, unless its removal failed
    return True, f"stopped {match.get('runtime')} on port {match.get('port')}" + (f"; {left}" if left else "")


def stop_all_managed_servers_except_kept(state_dir=None) -> None:
    """Stopped when Halo exits unless `keep: true` (brief item 3) --
    called from `headless.py`'s print-mode `finally:`+`atexit` and
    `controller.Controller.quit()`, the same two spots that already stop
    background Bash jobs. Idempotent and never
    raises -- safe to call more than once on the same exit.

    Review fix pass (finding 2): this used to stop EVERY non-kept entry,
    pid and all, with no check that the exiting process is the one that
    started it. That killed a second session's managed server out from
    under it, and killed whatever process a stale pid had been reused
    for. Now: an entry this process didn't start (`_entry_owned_by_this_
    process`) is left in the registry untouched -- only `halo local stop
    <model>` may stop those. An entry this process DID start but whose
    pid no longer matches the process recorded at creation
    (`_entry_process_matches`) is dropped from the registry WITHOUT being
    signalled. The registry lock is held only to read the candidates and
    to drop their rows -- never while signalling -- so a concurrent
    writer's entry is never lost."""
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    if not registry_path(state_dir).is_file():
        return  # nothing was ever registered here: no lock, and no `run/` created on the way out
    try:
        # Phase 1 (locked, short): pick this process's own non-kept entries.
        # Phase 2 (no lock held): signal them -- a slow shutdown must never
        # outlast the lock's stale threshold and let another session's write
        # be overwritten. Phase 3 (locked): drop just those rows from the
        # file as it is NOW, so entries written meanwhile survive.
        with _registry_lock(state_dir):
            mine = [e for e in load_registry(state_dir)
                    if not e.get("keep") and _entry_owned_by_this_process(e)]
        from halo_harness.engines.kv import ended
        done = []
        for e in mine:
            who = entry_identity(e)
            if who == "proven":
                _end_entry(e)
                if (e.get("flags") or {}).get("kv_dir") and not ended(e):  # 3.6.0.51: a folder in use keeps its row
                    continue
            if who != "unproven":  # fx jb10 repair: an unproven live server keeps its row (halo ps still lists it)
                done.append(e)
            # 'other': pid gone or reused by an unrelated process -- the stale entry is dropped without a signal.
        drop_registry_entries(state_dir, [(e.get("model"), e.get("pid")) for e in done])
    except Exception:
        pass
    # 3.3.5.0 R5: the servers Local -> Hugging Face starts (providers/local_server.py, rows with `halo: true`) stop
    # with this process, and the ones whose starter has exited stop when no other Halo runs on this home.
    from halo_harness.providers.local_server import exit_sweep
    exit_sweep(state_dir)
