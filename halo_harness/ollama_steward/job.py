"""halo_harness.ollama_steward.job -- Halo 3.3.4.0 R4: the steward runs on
its own, one job per state dir.

`StewardJob(state_dir, host=None)` owns the server-log tail (3.3.6.0 R3: and
every `ssh:` host's, log_tail.tail_remote_hosts; 3.3.8.0 R2: every local server's) and the
`/api/ps` poll (`server_log.watch`, on its own daemon thread, for the host
this machine serves) and a timer: every `ollama.steward.every_s` (300 s)
while calls flow (a ledger line in the last FLOW_S) or at once when an event
with `notify` fires, `run_once` = the rules (`rules.gather` + `run_rules`)
-> `steward.run` (the mode's changes) -> the agent's note (agent.py) when a
model is configured and something is new. Each `say` is a `note` line in
`<state>/ollama/steward.jsonl` (notes.py) and, through `publish` (Studio's
`bridge_for(server).publish_local`), a frame:

    {session_id: "ollama:steward", event: "steward", ts,
     data: {stage: "finding" | "change" | "note" | "idle", say, data}}

`current(state_dir)` is the job's view for a page that opens later (the
frames so far). One instance per state dir: an OS lock on
`<state>/ollama/steward-job.lock`, held while the job runs; a second job
does not start and names the holder (job_state.py: where, pid, since). It starts
with Studio (studio/server.py), the fleet hub (fleet/hub.py) and `halo host` (host/service.py, 3.3.7.0 R1:
`where="host"` runs the watch and the rules in "off" mode -- findings only, no change, no model) unless
`ollama.steward.job` is false; `halo ollama steward --watch` runs it in the
foreground; `halo ollama steward status` reads job_state.py. 3.3.5.0 R1: while it runs it
holds the resources sampler on (resources.want("job")): the fit planner sees the
newest sample, and the Local tab's live strip has one the moment it opens.

3.6.0.0 R13 (the owner's laptop sat near one full CPU core on these threads): `ollama.steward.job` is OFF unless a
person turns it on -- a fresh install, and a config that never set the key, both mean off; only `true` turns it on.
Off, nothing of it starts: no watch, no timer, no sampler. `sync(...)` applies the switch at once (Studio calls it
when Settings or `halo config set` changes the key), and `stop()` waits for its threads to end.

3.6.0.38 (P4): the same switch (`enabled()`) also gives a finished hand-out of the MCP server one Steward line
(ollama_steward/hand_out_note.py, called by guest/hand_out.Job): the rules on that job's calls alone and, under its
own gate, the model; no StewardJob starts for it and nothing of it is written to steward.jsonl.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

from halo_harness.ollama_steward import job_state

EVERY_S = 300.0
FLOW_S = 900.0
TICK_S = 5.0
FRAMES = 50
HOST_NO_MODEL = "halo host runs no model: the findings wait for a harness's steward"
_JOBS: dict = {}  # str(state_dir) -> the running StewardJob of this process


def every_s() -> float:
    from halo_harness.ollama_steward.agent import _cfg
    v = _cfg("ollama.steward.every_s", EVERY_S)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else EVERY_S


OFF_LINE = ("the steward is off (ollama.steward.job is false): nothing of it runs; turn it on in Settings -> Ollama "
            "or with `halo config set ollama.steward.job true`")
STOP_WAIT_S = 3.0


def _job_key(state_dir):
    """`ollama.steward.job` as `<state_dir>/config.json` holds it (None when the key was never set)."""
    import json
    from pathlib import Path
    try:
        data = json.loads((Path(state_dir) / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if "ollama.steward.job" in data:
        return data["ollama.steward.job"]
    ollama = data.get("ollama")
    steward = ollama.get("steward") if isinstance(ollama, dict) else None
    return steward.get("job") if isinstance(steward, dict) else None


def enabled(state_dir=None) -> bool:
    """3.6.0.0 R13: on only when a person set `ollama.steward.job` to true (this process's config, or the given state
    dir's own config.json)."""
    if state_dir is not None:
        return _job_key(state_dir) is True
    from halo_harness.ollama_steward.agent import _cfg
    return _cfg("ollama.steward.job", False) is True


OFF_NOTICE = ("the steward's background job is now off by default; turn it on in Settings > Ollama "
              "(or `halo config set ollama.steward.job true`)")
_NOTICE_MARK = "steward-off-noticed"


def off_notice(state_dir) -> Optional[str]:
    """3.6.0.0 R13 (judge): a home whose job ran before 3.6.0.0 (on by default then) and that never set the key
    hears ONCE that it is off now; None every other time."""
    from pathlib import Path
    if state_dir is None or _job_key(state_dir) is not None:
        return None
    d = Path(state_dir) / "ollama"
    mark = d / _NOTICE_MARK
    if mark.exists() or not any((d / n).exists() for n in (job_state.STATE_FILE, "steward.jsonl")):
        return None
    try:
        mark.write_text("noticed\n", encoding="utf-8")
    except OSError:
        return None
    return OFF_NOTICE


class StewardJob:
    def __init__(self, state_dir, host=None, *, where: str = "watch", publish: Optional[Callable] = None,
                 say: Optional[Callable] = None, clock: Callable = time.time, caller: Optional[Callable] = None,
                 readers: Optional[dict] = None, watch: Optional[Callable] = None, model=None) -> None:
        self.state_dir, self.host, self.where = state_dir, host, where
        self.publish, self.say_out, self.clock = publish, say, clock
        self.caller, self.readers, self.watch_fn, self._model = caller, readers, watch, model
        self.stop_event, self.wake = threading.Event(), threading.Event()
        self.frames: list = []
        self.notify = 0
        self.last_run: Optional[float] = None
        self.idle = False
        self.lock = None
        self.threads: list = []

    # ---- the frames -----------------------------------------------------------------------
    def emit(self, stage: str, say: str, data: Optional[dict] = None, *, note: bool = True, **kw) -> Optional[dict]:
        from halo_harness.ollama_steward import notes
        row = notes.append(self.state_dir, stage, say, data=data, where=self.where, now=self.clock(), **kw) \
            if note else None
        frame = {"session_id": "ollama:steward", "event": "steward", "ts": self.clock(),
                 "data": {"stage": stage, "say": say, "data": data or {}}}
        self.frames = (self.frames + [frame])[-FRAMES:]
        if self.say_out is not None:
            self.say_out(say)
        if self.publish is not None:
            try:
                self.publish(frame)
            except Exception:
                pass
        return row

    # ---- when it runs ---------------------------------------------------------------------
    def on_event(self, ev: dict) -> None:
        if ev.get("notify") and ev.get("severity") in ("warn", "error"):
            self.notify += 1
            self.wake.set()

    def due(self, now: float) -> "tuple[bool, str]":
        if self.notify:
            return True, f"{self.notify} server events"
        if self.last_run is not None and now - self.last_run < every_s():
            return False, "not yet"
        last = job_state.last_call_at(self.state_dir)
        if last is None or now - last > FLOW_S:
            return False, "no calls in the last 15 minutes"
        return True, "calls flow"

    def tick(self, now: Optional[float] = None) -> Optional[dict]:
        now = self.clock() if now is None else now
        stopping = self.stop_event.is_set  # 3.6.0.0 R13: a stop is seen between the steps of a pass
        try:  # 3.3.6.0 R1: a new or changed model is probed while the card is idle (probe_new.py)
            from halo_harness.ollama_steward.probe_new import maybe
            maybe(self, now) if job_state.watching(self.where) else None  # 3.4.0.1: no load unless watching
        except Exception:
            pass
        try:  # 3.3.6.0 R3: every ssh: host's log every 30 s; 3.3.8.0 R2: every local server's (server_log_hf.py)
            from halo_harness.ollama_steward.log_tail import tail_remote_hosts
            from halo_harness.ollama_steward.server_log_hf import tail_servers
            live = self.watch_fn is not False
            for row in (tail_remote_hosts(self.state_dir, now) + tail_servers(self.state_dir, now)) if live else []:
                self.on_event(row)
        except Exception:
            pass
        if stopping():
            return None
        try:  # 3.3.7.0 R2: calls pushed to their halo host, its verdicts on this steward's changes (host_fold.py)
            from halo_harness.ollama_steward.host_fold import tick as host_tick
            for r in host_tick(self.state_dir)["verdicts"]:
                self.emit("change", r["say"], {"change": r["id"], "key": r["key"], "kind": "host-verdict"}, attention=True)
        except Exception:
            pass
        if stopping():
            return None
        ok, why = self.due(now)
        if ok:
            return self.run_once(now)
        if why.startswith("no calls") and not self.idle:
            self.idle = True
            self.emit("idle", f"steward idle: {why}")
            job_state.update(self.state_dir, idle=why)
        return None

    # ---- one pass -------------------------------------------------------------------------
    def model(self) -> "tuple[Optional[str], str]":
        if self._model is not None:
            return self._model if isinstance(self._model, tuple) else (self._model, "given")
        if self.where == "host":  # 3.3.7.0 R1: halo host runs no model (H9); a harness's steward writes the note
            return None, HOST_NO_MODEL
        from halo_harness.ollama_steward.agent import choose_model
        return choose_model(state_dir=self.state_dir)

    def run_once(self, now: Optional[float] = None) -> dict:
        from halo_harness.ollama_steward import agent, steward
        from halo_harness.ollama_steward.rules import format_finding, gather, run_rules
        now = self.clock() if now is None else now
        notify, self.notify, self.last_run, self.idle = self.notify, 0, now, False
        ctx = gather(self.state_dir, **(self.readers if self.readers is not None else job_state.readers()))
        found = run_rules(ctx)
        if self.where != "host":  # 3.3.7.0 R2: a paired host's own findings (host_fold.fold), its id kept
            from halo_harness.ollama_steward.host_fold import fold
            found = fold(self.state_dir, found)
        said: list = []
        done = steward.run(self.state_dir, found=found, say=said.append, now=now,
                           mode_name="off" if self.where == "host" else None)  # 3.3.7.0 R1: the host only reports
        named = job_state.noted_findings(self.state_dir, now)
        for f in found:
            if f["id"] not in named:
                self.emit("finding", format_finding(f)[0], {"finding": f["id"], "severity": f["severity"],
                                                             "key": f["key"]}, attention=f["severity"] == "error")
        for r in done["rolled_back"] + done["applied"]:
            self.emit("change", r["say"], {"change": r["id"], "key": r["key"], "kind": r["kind"]}, attention=True)
        for r in done["proposed"]:
            self.emit("change", f"steward proposes: {r['field']} {r.get('from')} -> {r['to']} for {r['key']} "
                                f"({r['why']}); halo ollama steward apply {r['id']}",
                      {"change": r["id"], "key": r["key"], "kind": "proposal"})
        model, model_why = self.model()
        note = None
        if model and job_state.watching(self.where):  # 3.4.0.1 (defect 13): opening Studio calls no model
            go, why = agent.due(self.state_dir, done, notify=notify, now=now, ctx=ctx)  # 3.3.13.1: quiet if same
            if go:
                extra: list = []
                note, _outcomes = agent.write_note(self.state_dir, ctx, done, model=model, caller=self.caller,
                                                   say=extra.append, where=self.where, now=now)
                for line in extra:
                    stage = "change" if line.startswith(("steward:", "steward proposes")) else "finding"
                    self.emit(stage, line, {"from": "model"}, attention=line.startswith("steward:"))
                if note is not None:
                    self.emit("note", note["say"], {"note": note["id"], "lines": note["lines"], "cost": note["cost"],
                                                    "attention": note["attention"]}, note=False)
        counts = {k: len(done[k]) for k in ("findings", "applied", "proposed", "rolled_back")}
        job_state.update(self.state_dir, last_run={"at": now, "mode": done["mode"], **counts}, model=model,
                         model_why=model_why, idle=None, **({"last_note": {"at": now, "line": note["say"]}}
                                                            if note else {}))
        return {**done, "note": note, "model": model}

    # ---- the threads ----------------------------------------------------------------------
    def start(self) -> "tuple[bool, str]":
        held, why = job_state.acquire(self.state_dir, where=self.where)
        if not held:
            return False, why
        self.lock = held
        _JOBS[str(self.state_dir)] = self
        model, model_why = self.model()
        job_state.update(self.state_dir, model=model, model_why=model_why)
        host = self.host if self.host is not None else job_state.served_host()
        if host is not None and self.watch_fn is not False:
            fn = self.watch_fn or job_state.default_watch
            t = threading.Thread(target=lambda: fn(self.state_dir, host, self.stop_event, on_event=self.on_event),
                                 name="halo-steward-watch", daemon=True)
            self.threads.append(t)
            t.start()
        t = threading.Thread(target=self._loop, name="halo-steward-timer", daemon=True)
        self.threads.append(t)
        t.start()
        from halo_harness.config.paths import background_net_disabled
        from halo_harness.ollama_steward import resources  # 3.3.5.0 R1: the live samples while the job runs
        resources.want(self.state_dir, "job", True, publish=self.publish, lease=None,
                       start=self.watch_fn is not False and not background_net_disabled())
        return True, f"steward job running ({self.where}); model: {model or model_why}"

    def _loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.tick()
            except Exception as e:  # the job outlives one bad pass
                job_state.update(self.state_dir, error=f"{type(e).__name__}: {e}"[:300])
            self.wake.wait(TICK_S)
            self.wake.clear()

    def stop(self) -> "list[str]":
        """3.6.0.0 R13: sets the one stop Event every thread of the job waits on (the watch, the timer, and the
        sampler when nothing else holds it), JOINS each within STOP_WAIT_S, and returns one line per thread still
        alive after that bound ([] = every thread is gone) -- never "done" while one still runs."""
        self.stop_event.set()
        self.wake.set()
        from halo_harness.ollama_steward import resources
        sampler = resources._SAMPLER.get("one")
        resources.want(self.state_dir, "job", False)
        threads = list(self.threads)
        if sampler is not None and sampler.stop_event.is_set() and sampler.thread is not None:
            threads.append(sampler.thread)  # stopped because the job held it: it goes with the job
        deadline = time.monotonic() + STOP_WAIT_S
        for t in threads:
            if t is not threading.current_thread() and t.is_alive():
                t.join(max(0.0, deadline - time.monotonic()))
        alive = [t.name for t in threads if t is not threading.current_thread() and t.is_alive()]
        lines = [f"the steward's thread {', '.join(alive)} did not stop within {STOP_WAIT_S:.0f} s (a read still "
                 f"running); it ends when that read returns"] if alive else []
        try:
            job_state.update(self.state_dir, stop_problem=lines[0] if lines else None)
        except Exception:
            pass
        if _JOBS.get(str(self.state_dir)) is self:
            _JOBS.pop(str(self.state_dir), None)
        if self.lock is not None:
            job_state.release(self.state_dir, self.lock)
            self.lock = None
        return lines


def current(state_dir) -> Optional[dict]:
    """The running job of this process for `state_dir`: {where, frames} (a page's catch-up), or None."""
    job = _JOBS.get(str(state_dir))
    return {"where": job.where, "frames": list(job.frames)} if job is not None else None


_SYNC_LOCK = threading.Lock()


def sync(job: Optional[StewardJob], state_dir, *, where: str, publish: Optional[Callable] = None
         ) -> "tuple[Optional[StewardJob], list]":
    """3.6.0.0 R13: the switch, applied at once -- (the running job, []) when it should run (started when it was
    not); (None, lines) when it should not: stopped, its threads joined, `lines` naming any thread still alive after
    the bound ([] when all are gone)."""
    with _SYNC_LOCK:  # judge: two reactions to one config write never orphan a job; the registry is the truth
        running = _JOBS.get(str(state_dir)) or job
        if enabled():
            return (running if running is not None else start_for(state_dir, where=where, publish=publish)), []
        if running is not None:
            return None, running.stop()
        return None, []


def start_for(state_dir, *, where: str, publish: Optional[Callable] = None) -> Optional[StewardJob]:
    """Studio's and the hub's start: None when the job is off, background reads are off, or another holds it."""
    from halo_harness.config.paths import background_net_disabled
    if not enabled() or background_net_disabled() or str(state_dir) in _JOBS:
        return None
    job = StewardJob(state_dir, where=where, publish=publish)
    try:
        ok, _why = job.start()
    except Exception:
        return None
    return job if ok else None
