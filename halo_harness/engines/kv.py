"""halo_harness.engines.kv -- the folder an engine keeps its on-disk attention cache in (Halo 3.6.0.51: an entry's
`start.kv` group, `halo local serve --runtime <id> --kv-dir DIR`). Halo never hands an engine a folder it shares with
anything else: inside the folder the owner names -- or, for an entry whose `kv` is `always` and no folder was named,
inside Halo's own `<state>/local/servers/kv/` beside the server's log -- it makes ONE sub-folder of its own for this
server (`halo-kv-<id>-<random>`, owner-only: 0700 on POSIX), records it in the registry row's flags and removes it once
the server's process has ended. What such a cache holds can be turned back into conversation text.

    check(d, kv_dir, parallel) -> (code, line)   0 and "" when the start may go on; 2 and one sentence when not
    make(d, kv_dir, state_dir) -> (path | None, line)   the sub-folder this start hands the engine (None: no kv group)
    release(row) -> ""  or the line   the row's sub-folder removed once its process has ended; never a link followed,
        never anything but a `halo-kv-` folder Halo made; a failure says where the files are
    release_rows(rows) / release_for(state_dir, pid, wait_s)   the same for dropped registry rows, and for the home
        watch (which waits up to wait_s for the processes it has just ended)
    release_left(before, after)   the folder of every row a registry write took out (each writer calls it)
    ended(row)   its process has ended (on POSIX, for an entry with `start.children`, its whole process group)
    sweep(state_dir)   Halo's own kv folder: a sub-folder no living server's row names (a crash, a hard kill) goes
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Optional

PREFIX = "halo-kv-"
SWEEP_AGE_S = 120.0  # a sub-folder younger than this may belong to a start whose row is not written yet


def _home(state_dir) -> Path:
    from halo_harness.providers.local_server import servers_dir
    return servers_dir(state_dir) / "kv"


def check(d: dict, kv_dir, parallel) -> "tuple[int, str]":
    kv = (d.get("start") or {}).get("kv")
    if kv_dir and not kv:
        from halo_harness.engines.descriptors import TABLE
        takes = [e["label"] for e in TABLE.values() if (e.get("start") or {}).get("kv")]
        return 2, f"{d['label']} takes no folder for an attention cache: --kv-dir is for {' and '.join(takes)} only"
    if not kv or not (kv_dir or kv.get("always")):
        return 0, ""
    least = kv.get("parallel_min")
    if least and (parallel is None or int(parallel) < int(least)):
        return 2, (f"{d['label']} keeps its attention cache on disk only with --parallel {least} or more: add "
                   f"--parallel {least} (its default, auto, is refused)")
    if kv_dir and not Path(str(kv_dir)).expanduser().is_dir():
        return 2, f"no folder at {kv_dir}: --kv-dir names a folder that exists (Halo makes its own folder inside it)"
    return 0, ""


def make(d: dict, kv_dir, state_dir) -> "tuple[Optional[str], str]":
    kv = (d.get("start") or {}).get("kv")
    if not kv or not (kv_dir or kv.get("always")):
        return None, ""
    if kv_dir:
        parent = Path(str(kv_dir)).expanduser().resolve()  # the row keeps a whole path: any later stop finds it
    else:
        parent = _home(state_dir)
        parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(parent, 0o700)
        sweep(state_dir)
    try:
        return tempfile.mkdtemp(prefix=f"{PREFIX}{d['id']}-", dir=str(parent)), ""  # 0700, a name of its own
    except OSError as e:
        return None, f"Halo could not make its folder for {d['label']}'s cache in {parent}: {e}"


def ended(row: dict) -> bool:
    """Its process has ended -- and on POSIX, for an entry that serves through a child (`start.children`: launch starts
    it leading a process group of its own), every process of that group too."""
    from halo_harness.children import same_process
    pid = row.get("pid")
    if isinstance(pid, int) and pid > 0 and same_process(pid, row.get("proc_start")):
        return False
    from halo_harness.engines.descriptors import get
    group = ((get(row.get("kind")) or {}).get("start") or {}).get("children")
    if os.name == "nt" or not group or not isinstance(pid, int) or pid <= 0:
        return True
    from halo_harness.providers.local_runtime import _collect_popen
    _collect_popen(pid)  # one this process started and nobody collected yet would count in its group for good
    try:
        os.killpg(pid, 0)  # a process of its group still runs (its child): not ended
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return False


def _is_link(p: Path) -> bool:
    """A symbolic link, or on Windows a junction (shutil.rmtree's own test)."""
    import stat
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400
                                            and getattr(st, "st_reparse_tag", 0) == 0xA0000003)


def release(row: dict) -> str:
    raw = ((row or {}).get("flags") or {}).get("kv_dir")
    if not raw:
        return ""
    p = Path(str(raw))
    if not ended(row):
        return f"its cache folder stays while its process runs: {p}"
    if not p.name.startswith(PREFIX):
        return f"{p} is not a folder Halo made for a cache: left as it is"
    try:
        if _is_link(p):
            return f"{p} is a link now, not the folder Halo made: left as it is"
        if not p.exists():
            return ""
        shutil.rmtree(p)  # removes a link inside, never what it points at
    except OSError as e:
        return f"could not remove its cache folder ({e}): the files are in {p}"
    return ""


def release_rows(rows) -> None:
    for r in rows or ():
        if isinstance(r, dict) and (r.get("flags") or {}).get("kv_dir"):
            release(r)


def _named(rows) -> set:
    return {os.path.normcase(str(r["flags"]["kv_dir"])) for r in rows or () if isinstance(r, dict)
            and isinstance(r.get("flags"), dict) and r["flags"].get("kv_dir")}


def release_left(before, after) -> None:
    """Every registry write that takes rows out calls this with the rows before and after it: the folder of each row
    that left (no row of `after` names it) goes, by release's own rules (once its process has ended, never a link)."""
    kept = _named(after)
    release_rows([r for r in before or () if _named([r]) and not _named([r]) <= kept])


def release_for(state_dir, pid, *, wait_s: float = 0.0) -> None:
    """The home watch's: the folder of the server it has just ended. That server's processes can take a moment longer
    to go than the program the watch proved gone (on POSIX the group it led: a child that frees a large model first,
    and the moment until each is collected), so this waits up to `wait_s` for them. A folder still in use then stays."""
    from halo_harness.providers.local_runtime import load_registry
    rows = [r for r in load_registry(state_dir) if r.get("pid") == pid and (r.get("flags") or {}).get("kv_dir")]
    end = time.monotonic() + max(0.0, float(wait_s))
    while rows and time.monotonic() < end and not all(ended(r) for r in rows):
        time.sleep(0.1)
    release_rows(rows)


def sweep(state_dir) -> None:
    from halo_harness.providers.local_runtime import load_registry
    home = _home(state_dir)
    try:
        kids = [p for p in home.iterdir() if p.name.startswith(PREFIX)]
    except OSError:
        return
    named = {os.path.normcase(str((r.get("flags") or {}).get("kv_dir"))) for r in load_registry(state_dir)
             if (r.get("flags") or {}).get("kv_dir") and not ended(r)}
    for p in kids:
        try:
            young = time.time() - p.lstat().st_mtime < SWEEP_AGE_S
        except OSError:
            continue
        if young or os.path.normcase(str(p)) in named:
            continue
        release({"flags": {"kv_dir": str(p)}})
