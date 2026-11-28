"""halo_harness.providers.ollama_measure_guard -- Halo 3.6.0.0 R8 fix pass S5: a measurement (the ladder of loads
that finds the largest window wholly on a server's card) is one at a time per server, across every Halo process on
this machine, and it leaves the server as it found it.

    with measuring(host, model, state_dir) as g:
        if not g.ok:
            return g.say          # another measurement holds that server: one plain line, nothing was loaded
        ... the ladder of loads (providers/ollama_calibrate_steps.run_calibration) ...
    g.left                        # what it did afterwards and what it left, in one line

The lock is `<state>/ollama-measure/<server>.lock` (an advisory OS lock, held by the measuring process or thread and
let go when it ends or dies), with `<server>.json` beside it naming the model and the time for the line the next one
sees. Before the ladder, one `/api/ps` read records what was loaded and at which window; afterwards the measured
model is loaded back at the window it had (the ladder's last step left it at another window with every layer
forced onto the card) or unloaded when it was not loaded, and every other model the ladder moved off the card is
loaded back at its window. When the first read was not Ollama's answer nothing is restored, and the line says so;
when the read after the ladder is not, only the measured model is put back and the line says the others were not
checked.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Optional


def lock_path(state_dir, host) -> Path:
    key = hashlib.sha1(str(getattr(host, "url", "")).rstrip("/").encode("utf-8")).hexdigest()[:16]
    return Path(state_dir) / "ollama-measure" / f"{key}.lock"


def _resident(host) -> "Optional[dict]":
    """{model: window} from one `/api/ps` read, or None when the answer was not Ollama's (unknown)."""
    from halo_harness.providers.ollama import request_json
    from halo_harness.providers.ollama_hw import ps_rows
    rows = ps_rows(request_json(host, "/api/ps", timeout=10.0).body)
    if rows is None:
        return None
    return {str(r.get("model") or r.get("name")): r.get("context_length") for r in rows if r.get("model") or r.get("name")}


KEEP_S = 600  # the loads name no keep_alive (the server's own default; Ollama's is 5 minutes) or it cannot be read
FOREVER_S = 24 * 3600  # loads that keep a model "forever" (-1): told for a day ("until it is unloaded"), then removed
_UNIT = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
_OWN = object()  # measuring's default keep_alive: the host entry's own (what a calibration's loads carry)
_now = time.time  # the record's clock (a test steps it)
_HELD: dict = {}  # server url -> the measuring this process holds on it (loading() touches its record)


def keep_s(keep_alive) -> Optional[int]:
    """3.6.0.27 W after the check (C3): how long the server keeps the measured model after the measurement's LAST
    load, in seconds: the keep_alive the measurement's own loads carry (the sweep's "10m", providers/local_bench.KEEP;
    a calibration's, the host entry's own: "30m", "2h", "90s", seconds), None for a negative one (forever), KEEP_S
    when they carry none or it cannot be read."""
    raw = str(keep_alive if keep_alive is not None else "").strip().lower()
    part = r"\d+(?:\.\d+)?(?:ms|s|m|h)"
    try:  # (after the review, R3: Ollama's durations may have several parts, "1h30m"; never raises, never a non-number)
        if re.fullmatch(r"-?\d+(?:\.\d+)?", raw):
            own = float(raw)  # seconds
        elif re.fullmatch(f"-(?:{part})+", raw):
            own = -1.0  # a negative duration: forever
        elif re.fullmatch(f"(?:{part})+", raw):
            own = sum(float(n) * _UNIT[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h)", raw))
        else:
            return KEEP_S
        if own != own or own in (float("inf"), float("-inf")):
            return KEEP_S
        return None if own < 0 else int(own)
    except Exception:  # noqa: BLE001 -- a keep-alive that cannot be read is counted as the default
        return KEEP_S


def loading(host) -> None:
    """3.6.0.27 W after the check (C2): a load of the measurement this process holds on `host` is sent or has answered
    (the sweep's calls, a calibration's steps): its record's `last` is now, so a measurement cut off counts the
    keep-alive from its LAST load. Nothing held on that server: nothing done. Never raises."""
    g = _HELD.get(str(getattr(host, "url", "")).rstrip("/"))
    if g is not None:
        g._write(last=_now())


def _pid_dead(pid) -> bool:
    """True only when the pid surely runs no more (Windows: its exit code, no process started; POSIX: signal 0)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0 or pid == os.getpid():
        return False
    if os.name == "nt":
        from halo_harness.process_alive import win_alive
        return win_alive(pid) is False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return False


def _lock_free(path: Path) -> bool:
    """The lock beside a record is held by no process (taken and let go at once); no file is a free lock."""
    from halo_harness.filelock import _try_lock, _unlock
    if not path.exists():
        return True
    try:
        fh = open(path, "a+b")
    except OSError:
        return False
    try:
        got = _try_lock(fh)
        if got:
            _unlock(fh)
        return got is not False
    finally:
        fh.close()


def cut_off(state_dir, url: Optional[str] = None, now: Optional[float] = None) -> "list[str]":
    """3.6.0.27 W: a measurement that was cut off (Halo killed in the middle: `measuring.__exit__` never ran) left its
    record (`<state>/ollama-measure/<server>.json`: the model, the host, its start, its last load, its pid, what was
    loaded before). Its pid dead and its lock free: one line per record while its last load is younger than the
    keep-alive its loads carried (the model may stay loaded with every layer on the card; the models it moved off the
    card load again on their next use), and the record is removed silently once older (the server has let the model
    go by itself; no lock probe then). A live measurement (its pid alive or its lock held) is never named. `url`: that
    server's record only. Nothing is loaded or unloaded here; no thread and no process is started. Never raises."""
    out = []
    now = _now() if now is None else now
    try:
        records = sorted((Path(state_dir) / "ollama-measure").glob("*.json"))
    except OSError:
        return out
    for info in records:
        try:
            rec = json.loads(info.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict) or (url and str(rec.get("url") or "").rstrip("/") != str(url).rstrip("/")):
            continue
        if not _pid_dead(rec.get("pid")):
            continue
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
        at = rec["at"] if num(rec.get("at")) else 0.0
        last = max(at, rec["last"]) if num(rec.get("last")) else at
        forever = rec.get("forever") is True
        keep = FOREVER_S if forever else rec["keep_s"] if isinstance(rec.get("keep_s"), int) else KEEP_S
        if now >= last + keep:
            try:  # (after the review, R6) only the record that was read: a measurement begun meanwhile keeps its own
                again = json.loads(info.read_text(encoding="utf-8"))
                if isinstance(again, dict) and (again.get("pid"), again.get("at")) == (rec.get("pid"), rec.get("at")):
                    info.unlink()
            except (OSError, ValueError):
                pass
            continue
        if not _lock_free(info.with_suffix(".lock")):
            continue
        out.append(_said(rec, at, None if forever else last + keep, now))
    return out


def _said(rec: dict, at: float, until: Optional[float], now: float) -> str:
    model, host = str(rec.get("model") or "a model"), str(rec.get("host") or "its server")

    def clock(t) -> str:  # the date too when it is not today's
        same = time.localtime(t)[:3] == time.localtime(now)[:3]
        return time.strftime("%H:%M" if same else "%Y-%m-%d %H:%M", time.localtime(t))
    stays = "until it is unloaded" if until is None else f"until about {clock(until)}"
    # (after the review, R4) "every layer on the card" only for a measurement whose loads asked for it (the sweep's)
    how = "with every layer on the card " if rec.get("every_layer") is True else ""
    line = (f"a measurement of {model} on {host} was cut off (it started at {clock(at)}): {model} may stay loaded "
            f"there {how}{stays} (`halo local unload {model} --host {host}` takes it off now)")
    before = rec.get("before")
    if not isinstance(before, dict):
        return line + "; what was loaded before it is not known"
    others = [m for m in before if _find({model: 0}, m) is None]
    if not others:
        return line
    were, load = ("was", "loads") if len(others) == 1 else ("were", "load")
    return (line + f"; {', '.join(others)} {were} loaded before it and {load} again on next use (`halo local warm "
                   f"<model> --host {host}` loads one now)")


def _find(models: dict, model: str) -> Optional[str]:
    from halo_harness.providers.ollama import ollama_names_match
    return next((m for m in models if ollama_names_match(m, model)), None)


class measuring:  # noqa: N801 -- used as `with measuring(...) as g`
    def __init__(self, host, model: str, state_dir, keep_alive=_OWN, every_layer: bool = False):
        """`keep_alive`: what the measurement's own loads carry (default: the host entry's, a calibration's).
        `every_layer`: its loads ask for every layer on the card (the sweep's do; a calibration's only when asked)."""
        self.host, self.model, self.state_dir, self.every_layer = host, model, state_dir, bool(every_layer)
        self.keep_alive = getattr(host, "keep_alive", None) if keep_alive is _OWN else keep_alive
        self.ok, self.say, self.left, self.before = False, "", "", None
        self._fh, self._rec = None, None

    def _write(self, **more) -> None:
        if self._rec is None:
            return
        self._rec.update(more)
        try:
            lock_path(self.state_dir, self.host).with_suffix(".json").write_text(json.dumps(self._rec), encoding="utf-8")
        except OSError:
            pass

    def __enter__(self) -> "measuring":
        from halo_harness.filelock import _try_lock
        path = lock_path(self.state_dir, self.host)
        info = path.with_suffix(".json")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = open(path, "a+b")
        except OSError as e:
            self.say = f"the measurement of {self.model} on {self.host.name} did not start: {e}"
            return self
        if not _try_lock(self._fh):
            self._fh.close()
            self._fh = None
            try:
                held = json.loads(info.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                held = {}
            since = time.strftime("%H:%M", time.localtime(held["at"])) if isinstance(held.get("at"), (int, float)) else "?"
            self.say = (f"a measurement on {self.host.name} is running already ({held.get('model') or 'a model'}, since "
                        f"{since}): {self.model} was not measured and nothing was loaded; measure it when that one ends")
            return self
        try:
            info.write_text(json.dumps({"model": self.model, "at": time.time(), "pid": os.getpid()}), encoding="utf-8")
        except OSError:
            pass
        self.ok = True
        self.before = _resident(self.host)
        # 3.6.0.27 W: what a cut-off measurement leaves is told by the next Halo (cut_off); `last` moves at each load
        keep, start = keep_s(self.keep_alive), _now()
        self._rec = {"model": self.model, "at": start, "last": start, "pid": os.getpid(), "host": self.host.name,
                     "url": self.host.url, "before": self.before, "keep_s": FOREVER_S if keep is None else keep,
                     "forever": keep is None, "every_layer": self.every_layer}
        self._write()
        _HELD[str(self.host.url).rstrip("/")] = self
        return self

    def __exit__(self, *exc) -> None:
        if not self.ok:
            return
        try:
            self.left = self._restore()
        except Exception as e:  # noqa: BLE001 -- the line says what broke
            self.left = f"{self.host.name} was not put back as it was: {type(e).__name__}: {e}"
        finally:
            from halo_harness.filelock import _unlock
            _HELD.pop(str(self.host.url).rstrip("/"), None)
            self._rec = None
            try:
                lock_path(self.state_dir, self.host).with_suffix(".json").unlink()
            except OSError:
                pass
            _unlock(self._fh)
            self._fh.close()
            self._fh = None

    def _restore(self) -> str:
        from halo_harness.providers.ollama_load import load, unload
        host, model, before = self.host, self.model, self.before
        if before is None:
            return (f"left {host.name} with {model} as the last step loaded it (what was loaded before the measurement "
                    "could not be read, so nothing was put back)")
        after = _resident(host)  # fix pass F3: unreadable is unknown, never "nothing is loaded"
        done, oks = [], []
        mine = _find(before, model)
        if mine is not None and isinstance(before[mine], int):
            got = load(host, model, num_ctx=before[mine], window_from="the window it had")
            done.append(f"{model} back at {before[mine]:,}, as it was" if got["ok"] else got["say"])
            oks.append(got["ok"])
        elif mine is not None:
            got = load(host, model)
            done.append(f"{model} loaded again, as it was" if got["ok"] else got["say"])
            oks.append(got["ok"])
        else:
            got = unload(host, model)
            done.append(f"{model} unloaded (it was not loaded before)" if got["ok"] else got["say"])
            oks.append(got["ok"])
        others = [m for m in before if m != mine]
        if after is None and others:
            oks.append(False)
            done.append(f"the other models ({', '.join(others)}) were not checked: {host.name} did not give a readable "
                        "/api/ps after the measurement")
            others = []
        for other in others:
            window = before[other]
            if _find(after, other) is not None and after.get(_find(after, other)) == window:
                continue
            got = load(host, other, num_ctx=window if isinstance(window, int) else None,
                       window_from="the window it had")
            done.append(f"{other} loaded back at {window:,} (the measurement had moved it off the card)"
                        if got["ok"] and isinstance(window, int) else got["say"])
            oks.append(got["ok"])
        head = f"left {host.name} as it found it" if all(oks) else f"tried to leave {host.name} as it found it"
        return f"{head}: " + "; ".join(done)
