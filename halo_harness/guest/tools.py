"""halo_harness.guest.tools -- the server's tools (Halo 3.6.0.26 H; 3.6.0.32 C: the one server, guest/server.py).
CLIENT-INDEPENDENT: nothing of the Claude Code plugin, its hooks or its session watch is imported here.

Six tools (as Claude Code's plugin shows them: `mcp__plugin_halo-guest_halo-guest__<name>`; another client names them
by the key it gave the server), each description at most 600 characters: halo_capabilities always (guest/
capabilities.py); the five hand-out tools when `guest.hand_out local`, else they are not listed and a call of
one answers hand_out.OFF_LINE. The
server's `instructions` (three lines, hand-outs on): INSTRUCTIONS for the plugin, INSTRUCTIONS_ANY for `halo mcp
serve`. The loop keeps reading while a job runs (a ping, a `notifications/cancelled`, other calls): each `tools/call`
answers from its own thread, every write goes through one lock. `halo_hand_out` with `wait` answers when the job ends,
sending `notifications/progress` at most once a second while it runs, only when the request carried a progress token;
a cancel of that request stops its job.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Optional

from halo_harness.guest import hand_out as H

INSTRUCTIONS = ("Halo shows this Claude Code session in Studio; the person turned hand-outs on.\n"
                "halo_hand_out gives one bounded task to an agent on one of his own local models; halo_models lists them "
                "and what is loaded now (a hand-out does not start on a model that is not loaded while another model is "
                "loaded there, unless load is true or that list cannot be read).\n"
                "A hand-out agent reads at most: it never edits, runs no command and never uses a paid or cloud model.")
# 3.6.0.32 C: `halo mcp serve`'s, for any client: no Claude Code session is watched there (lines 2 and 3 as above)
INSTRUCTIONS_ANY = "\n".join(["Halo shows this session's hand-outs in Studio; the person turned hand-outs on.",
                              *INSTRUCTIONS.splitlines()[1:]])
WORDS = {
    "halo_capabilities": (
        "Describes this installation of Halo now, as one short JSON answer a program reads: its contract (halo-mcp/1 "
        "and Halo's version), the execution policies and whether each is on (hand-outs off: how the person turns them "
        "on), the hand-out modes and what a worker may do in each, the restrictions and the limits the code enforces, "
        "each capability with whether it is available now and how far it is proven (tested on stand-ins, or "
        "validated by a recorded real run), which of his model hosts answer, and what Studio shows of this client. "
        "It starts nothing."),
    "halo_models": (
        "Lists the local models this person's Halo may hand a task to: the models on his own Ollama hosts (his machine "
        "or his network; a host with a key only when he marked it), and each host left out with why. Each row says "
        "only what Halo knows: the trained and verified "
        "window, the measured speed and cold load, whether it calls tools, loaded_now (the window the server has it "
        "loaded at now; false: not loaded) and the tuner's guide line marked as the tuner's; each host block names "
        "what is loaded there. steward: true marks his Steward's model and its host. What is not known says so. "
        "It starts nothing."),
    "halo_hand_out": (
        "Hands one bounded task to an agent on the person's local model (his own machine or an Ollama host on his "
        "network; never paid or cloud). mode none: no tools, answers from what you send. mode read_only: reads "
        "and searches this project's files, edits nothing, runs no command. Uses a model's loaded window when the "
        "task fits, else loads it (again) at his sessions' window. Another model loaded there and this one not: "
        "nothing starts (loading may unload it or wait); load true starts it. Loads count in the minutes. "
        "wait false: a job_id now. Caps: 12 turns (to 40), 10 min (to 60), 2 jobs, 1 per host."),
    "halo_job": (
        "The state of one hand-out job: running, done, failed or stopped; its model, the step it is on, its turns, "
        "tokens and minutes. It changes nothing."),
    "halo_job_result": (
        "The result of one hand-out job: the agent's answer text (in parts of 20,000 characters: part 2, 3 and on "
        "read the rest), its answer to each acceptance check (or not answered), what it was denied, turns, tokens, "
        "cost, and server: the window its calls carried and whether the model was loaded before. With the Steward's "
        "job on and a cut prompt, a reply that hit its budget or a CPU spill in its calls, server.steward_note: one "
        "line of Halo's rules on those calls, and what the Steward's model said when it was asked (a later read has a "
        "line that came late). It changes nothing."),
    "halo_job_stop": (
        "Stops one hand-out job: Halo asks the agent to end at its next step, then ends its process. The answer says "
        "whether the stop was asked or the job has already ended."),
}
_JOB = {"type": "object", "properties": {"job_id": {"type": "string", "description": "the job_id halo_hand_out gave"}},
        "required": ["job_id"], "additionalProperties": False}
SCHEMAS = {
    "halo_capabilities": {"type": "object", "properties": {}, "additionalProperties": False},
    "halo_models": {"type": "object", "properties": {}, "additionalProperties": False},
    "halo_hand_out": {"type": "object", "properties": {
        "goal": {"type": "string", "maxLength": H.GOAL_CHARS, "description": "the task, in plain words"},
        "acceptance": {"type": "array", "maxItems": H.CHECKS, "items": {"type": "string", "maxLength": H.CHECK_CHARS},
                       "description": "checks the answer must meet; the agent answers each yes or no"},
        "files": {"type": "array", "maxItems": H.FILES, "items": {"type": "string", "maxLength": H.FILE_CHARS},
                  "description": "paths in the project folder the task is about (read_only: the agent reads them)"},
        "model": {"type": "string", "description": "a ref from halo_models; left out: Halo's default model when it is local"},
        "mode": {"type": "string", "enum": ["none", "read_only"]},
        "max_turns": {"type": "integer", "minimum": 1, "maximum": H.TURNS_CAP},
        "max_minutes": {"type": "integer", "minimum": 1, "maximum": H.MINUTES_CAP},
        "wait": {"type": "boolean"},
        "load": {"type": "boolean", "description": "true: start even when another model is loaded on that host"},
        "execution_policy": {"type": "string", "description": "an enabled policy from halo_capabilities; left out: local"}},
        "required": ["goal", "mode"], "additionalProperties": False},
    "halo_job": _JOB,
    "halo_job_result": {"type": "object", "properties": {**_JOB["properties"], "part": {"type": "integer", "minimum": 1}},
                        "required": ["job_id"], "additionalProperties": False},
    "halo_job_stop": _JOB,
}
_READ_ONLY = {"halo_capabilities", "halo_models", "halo_job", "halo_job_result"}


def tool_list(on: bool = True) -> list:
    """The listed tools: the six with hand-outs on; with them off halo_capabilities alone (after the check, C1-6: a
    session of a person who left them off carries one schema; a call of the other five still answers OFF_LINE)."""
    return [{"name": n, "description": WORDS[n], "inputSchema": SCHEMAS[n],
             "annotations": {"readOnlyHint": n in _READ_ONLY, "openWorldHint": False}}
            for n in WORDS if on or n == "halo_capabilities"]


def _text(obj, error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": obj if isinstance(obj, str) else json.dumps(obj, indent=1)}],
            "isError": error}


class Tools:
    """The tools of one server. `door` (guest/server.Door, or the plugin's watch): its row in Studio (None: sessions
    open no socket here, so no Studio rows). `on`: the setting is local (else no job exists: the five tools answer
    OFF_LINE). `watch`: the Claude Code plugin's session watch started this server."""

    def __init__(self, door, project, *, claude_pid: int, directory, sid: str = "", state_dir=None, on: bool = True,
                 watch: bool = False) -> None:
        from halo_harness.guest import TITLE
        from halo_harness.guest.server import CLIENT
        self.door, self.project, self.watch = door, Path(project), watch
        self.client = TITLE if watch else CLIENT  # `halo mcp serve`: the name the client gives itself (initialize)
        handle = door.handle if door is not None else None
        tree = None
        if handle is not None:
            from halo_harness.agent.agent_registry import tree_for
            tree = tree_for(handle.session)
            sid = handle.session_id
        if state_dir is None:
            from halo_harness.providers.config import default_state_dir
            state_dir = default_state_dir()
        self.state_dir = Path(state_dir)
        self.jobs = None
        if on:
            self.jobs = H.HandOuts(project, sid=sid or f"guest-{claude_pid}", directory=directory,
                                   claude_pid=claude_pid, tree=tree, state_dir=state_dir, notify=self._progress)
            self.jobs.client = self.client  # a worker is told who handed it the task (hand_out.handed_by)
            if handle is not None:
                handle.hand_outs = self.jobs
                if handle.feed is not None:  # the plugin's watch pairs a worker's row with the hook line of its call
                    handle.feed.on_hand_out = self.jobs.saw_call
                    self.jobs.cut = handle.feed.cut_call
        self._wlock = threading.Lock()
        self._wf = None
        self._waiting: dict = {}  # job id -> {"rid", "token", "sent": monotonic}
        self._by_request: dict = {}  # request id (json) -> job id
        self._cancelled: set = set()  # request ids (json) cancelled: no answer is sent for them
        self._calls: set = set()  # request ids (json) of tools/call still running (a cancel may come before the job)
        self._clock = threading.Lock()  # the three above

    # ---- the loop ----------------------------------------------------------------------------------------------------
    def write(self, obj: dict) -> None:
        with self._wlock:
            try:
                self._wf.write((json.dumps(obj) + "\n").encode("utf-8"))
                self._wf.flush()
            except (OSError, ValueError):
                pass

    def loop(self, rf, wf) -> None:
        """Answer until the input closes; a call runs on its own thread."""
        from halo_harness.guest.server import answer
        self._wf = wf
        for raw in iter(rf.readline, b""):
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            method = msg.get("method")
            if method == "notifications/cancelled":
                self.cancelled((msg.get("params") or {}).get("requestId"))
                continue
            if method == "tools/call" and "id" in msg:
                with self._clock:
                    self._calls.add(json.dumps(msg["id"]))
                if self.jobs is None:  # hand-outs off: every call answers at once (no host is read, nothing waits)
                    self._call(msg)
                else:
                    threading.Thread(target=self._call, args=(msg,), daemon=True, name="halo-guest-call").start()
                continue
            if method == "initialize" and not self.watch:  # Studio names the client as it names itself
                from halo_harness.guest.server import client_of
                params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
                self.client = client_of(params.get("clientInfo"))
                if self.jobs is not None:
                    self.jobs.client = self.client
                if self.door is not None:
                    self.door.name_client(params.get("clientInfo"))
            reply = answer(msg, hand_outs=self.jobs is not None, watch=self.watch)
            if reply is not None:
                self.write(reply)

    def _call(self, msg: dict) -> None:
        rid = msg["id"]
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        try:
            result = self.call(str(params.get("name") or ""), params.get("arguments") or {}, rid,
                               ((params.get("_meta") or {}) if isinstance(params.get("_meta"), dict) else {}).get("progressToken"))
        except Exception as e:
            result = _text(f"the call failed in Halo: {type(e).__name__}: {e}", True)
        key = json.dumps(rid)
        with self._clock:
            self._calls.discard(key)
            if key in self._cancelled:
                self._cancelled.discard(key)
                return
        self.write({"jsonrpc": "2.0", "id": rid, "result": result})

    # ---- the calls ---------------------------------------------------------------------------------------------------
    def call(self, name: str, args, rid=None, token=None) -> dict:
        args = args if isinstance(args, dict) else {}
        if name == "halo_capabilities":
            return _text(self.capabilities())
        if name in WORDS and self.jobs is None:
            return _text(H.OFF_LINE, True)
        if name == "halo_models":
            return _text(H.models(self.jobs.state_dir, H.env_of(self.jobs.project)))
        if name == "halo_hand_out":
            return self.hand_out(args, rid, token)
        if name in ("halo_job", "halo_job_result", "halo_job_stop"):
            job = self.jobs.get(args.get("job_id"))
            if job is None:
                return _text(f"no hand-out job {str(args.get('job_id') or '')[:64]!r} in this session", True)
            if name == "halo_job":
                return _text(job.brief())
            if name == "halo_job_stop":
                return _text({"job_id": job.id, "said": job.stop("asked (halo_job_stop)"), "state": job.state})
            part = args.get("part")
            return _text(job.packet(part if isinstance(part, int) and not isinstance(part, bool) else 1))
        return _text(f"no tool {name[:64]!r}: the tools are {', '.join(WORDS)}", True)

    def capabilities(self) -> dict:
        from halo_harness.guest import capabilities
        on, door = self.jobs is not None, self.door
        return capabilities.answer(on=on, state_dir=self.state_dir, env=H.env_of(self.project) if on else None,
                                   client=self.client, watch=self.watch, row=door is not None and door.handle is not None)

    def hand_out(self, args: dict, rid, token) -> dict:
        job, why = self.jobs.start(args)
        if job is None:
            return _text(why, True)
        key = json.dumps(rid)
        with self._clock:  # a cancel that came while the job was being checked and started: it stops it now
            self._by_request[key] = job.id
            cancelled = key in self._cancelled
        if cancelled:
            job.stop("the call was cancelled")
        if not job.task["wait"] or cancelled:
            with self._clock:
                self._by_request.pop(key, None)
            return _text({"job_id": job.id, "state": job.state, "model": job.model})
        self._waiting[job.id] = {"rid": rid, "token": token, "sent": 0.0}
        try:
            job.done.wait()
        finally:
            self._waiting.pop(job.id, None)
            with self._clock:
                self._by_request.pop(key, None)
        return _text(job.packet(1))

    def _progress(self, job) -> None:
        w = self._waiting.get(job.id)
        if not w or w.get("token") is None or time.monotonic() - w["sent"] < H.POLL_S:
            return
        w["sent"] = time.monotonic()
        b = job.brief()
        self.write({"jsonrpc": "2.0", "method": "notifications/progress",
                    "params": {"progressToken": w["token"], "progress": job.step,
                               "message": f"{job.model}: {b['step'] or 'thinking'} (turn {b['turns']}, {b['minutes']} min)"}})

    def cancelled(self, rid) -> None:
        """A `notifications/cancelled` for a waiting hand-out stops its job (its call then answers nothing more); one
        for a call whose job is still being checked and started is kept, and stops that job once it exists."""
        key = json.dumps(rid)
        with self._clock:
            job = self.jobs.get(self._by_request.get(key))
            if job is None and key not in self._calls:
                return  # not a call of this bridge's that still runs
            self._cancelled.add(key)
        if job is not None:
            job.stop("the call was cancelled")

    def close(self) -> None:
        if self.jobs is not None:
            self.jobs.close()


def status_of(jobs: Optional["H.HandOuts"]) -> dict:
    """The bridge's `status`: the setting this bridge read and the jobs that run."""
    if jobs is None:
        return {"hand_out": "off", "jobs": []}
    return {"hand_out": "local", "jobs": [j.brief() for j in jobs.running()]}
