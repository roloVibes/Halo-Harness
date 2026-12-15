"""halo_harness.guest.server -- Halo's ONE MCP server for another harness (3.6.0.32 C, HH-MCP release 1; docs/GUEST.md).

Two entries start this same server: `halo mcp serve` (any MCP client: `serve()` as it is) and the Claude Code
plugin's `python -m halo_harness.guest serve` (guest/bridge.py's `serve`, which hands in the Claude Code session
watch). The same tools, the same jobs, the same sealed worker, the same closing.

CLIENT-INDEPENDENT. This module, guest/tools.py, guest/hand_out.py and guest/capabilities.py import nothing of the
Claude-specific side: the session watch (guest/bridge.py, guest/feed.py), the hook (guest/note.py) and the plugin
install (guest/install.py); tests/test_mcp_serve.py reads their imports. The Claude side builds on this one.

While it runs:
* the Door (for `halo mcp serve` only while hand-outs are on: his decision 4, no socket it does not need; the
  plugin's watch opens its own either way): a registry row and the loopback control socket every Halo session opens
  (`remote/runtime._open`, kind `guest`), so Studio lists the session, named by its client (`client_of`: what the client says in `initialize`),
  and draws each hand-out as a row of it whose Stop works (`GuestHandle.serve_own`); every other command answers
  "watch only". Beside the job files, the mark `<pid>.on` (its pid and start), so a sweep keeps what a live server
  holds and removes what a dead one left (`sweep`);
* six tools (guest/tools.py): halo_capabilities always; the five hand-out tools when `guest.hand_out local` (read
  once, at the start), else they are not listed and each of them answers one plain line (hand_out.OFF_LINE);
* it ends when its input closes; with hand-outs on it ran closing.install() FIRST, so every worker ends with it.
It starts no lasting process but a hand-out's worker, opens no other listening socket and keeps nothing after it.
3.6.0.38 (P4): with `ollama.steward.job` on, a hand-out whose own turn calls carry a cut prompt, a reply that hit its
budget or a CPU spill ends with one Steward line (hand_out.Job.steward_note): Halo's rules in line, and at most one
outgoing call to the Steward's model at a time, on a daemon thread that ends with this process, its session built
with no pack policy warmed. That call's session build runs the short reads every session build runs: `git` in the
Halo home and the card of the Steward's host (`nvidia-smi` at most once a minute; over `ssh` for a host entry with
`ssh`), each with its own limit of seconds, and the OS version from Python's platform module (on Windows that can be
one `ver` command per process, with no limit of Halo's). It writes the traffic record a Steward call always writes
and the host's governor state; the transcript of its bare session is removed when the call ends
(ollama_steward/agent._drop_transcript).
"""

from __future__ import annotations

import json
import os
import signal
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Optional

from halo_harness.guest import DESCRIPTION, HAND_OUT_DESCRIPTION, KIND, PLUGIN, TITLE, guest_dir, watch_only_line
from halo_harness.remote.base import HandleError, _BaseHandle

SPOOL_YOUNG_S = 30.0  # a spool with no `.on` this young may be a starting bridge's (its `.on` comes next)
PROTOCOL = "2025-06-18"
REVISIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")  # the MCP revisions this server implements
CLIENT = "MCP client"  # the name of a client that names itself nothing in `initialize`
CLIENT_MAX = 40  # characters of a client's own name
# 3.6.0.32 C: `halo mcp serve`'s words for itself (the plugin's are DESCRIPTION / HAND_OUT_DESCRIPTION, unchanged)
ANY_TITLE_ON, ANY_TITLE_OFF = "Halo (local hand-outs)", "Halo (hand-outs off)"
ANY_DESCRIPTION = ("Halo: hands bounded tasks to the person's own local models once he turns hand-outs on; Studio "
                   "shows each one")


def client_of(info) -> str:
    """The name a client gives itself in `initialize` (its `title`, else its `name`), one short line of printable
    characters; "Claude Code" only for the name Claude Code sends; CLIENT when it names itself nothing."""
    if not isinstance(info, dict):
        return CLIENT
    raw = info.get("title") or info.get("name")
    words = "".join(c for c in " ".join(str(raw or "").split()) if c.isprintable())[:CLIENT_MAX].strip()
    if words.lower() in ("claude-code", "claude code"):
        return TITLE
    return words or CLIENT


class _NoLog:
    """A guest keeps no session log (its client keeps its own): nothing is read from or written to one."""
    path = None

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id

    def nodes(self) -> list:
        return []

    def append_meta(self, **_kw) -> None:
        return None


class GuestSession:
    """What the registry, the agent tree and the socket read of a session; nothing runs in it."""
    agent_id = None
    model_ref = None
    busy = False
    opt_ins = None
    team_control = None
    job_registry = None

    def __init__(self, session_id: str, client: str = TITLE) -> None:
        self.log = _NoLog(session_id)
        self.permission_engine = SimpleNamespace(mode="")
        self.role_name = client  # main's role: the client


class GuestHandle(_BaseHandle):
    """The socket's handle of a guest: reads only. Every way into a session raises WATCH_ONLY_LINE."""
    kind = KIND
    watch_only = True

    def __init__(self, session: GuestSession, project, claude_pid: int) -> None:
        super().__init__(session, project)
        self.claude_pid = claude_pid  # the pid that names this server's files (Claude Code's, for the plugin)
        self.feed = None  # the Claude Code session watch's feed (guest/feed.GuestFeed), when the plugin started it
        self.hand_outs = None  # hand_out.HandOuts, when hand-outs are on

    def title(self) -> str:
        return self.session.role_name

    def status(self) -> dict:
        feed = self.feed
        busy = bool(feed and feed.busy())
        from halo_harness.agent.agent_registry import tree_for
        who = ({"claude_pid": self.claude_pid, "claude_session_id": feed.sid} if feed is not None
               else {"client": self.title()})
        return {"session_id": self.session_id, "cwd": str(self.cwd), "title": self.title(), "busy": busy,
                "phase": "running" if busy else "idle", "model": feed.model if feed else None,
                "cost_usd": None, "total_input_tokens": None, "total_output_tokens": None, "permission_mode": "",
                "pending": {}, "remote_attached": 0, "agents": tree_for(self.session).live_count(),
                "accepts_turns": False, "watch_only": True,
                "guest": {**who, "dropped": feed.dropped if feed else 0, **_hand_out_status(self.hand_outs)}}

    def serve_own(self, cmd: str, req: dict):
        """3.6.0.26 H: the one command a guest serves past watch only: `agent_stop` on a hand-out worker's row (Halo's
        own: it stops that job). None for every other command and row (remote/protocol.py answers watch only)."""
        job = self.hand_outs.by_row(str(req.get("agent_id") or "")) if self.hand_outs is not None else None
        if cmd != "agent_stop" or job is None:
            return None
        via = " ".join(str(req.get("via") or "Studio").split())[:32] or "Studio"
        return {"agent_id": job.aid, "stopping": [job.aid], "said": job.stop(f"{via} (its Stop)")}

    def kept_entries(self, aid: str) -> list:
        """agent_tail's entries: the lines the session watch read (none without it), never a transcript file."""
        return self.feed.entries(aid) if self.feed else []

    def watch_only_line(self) -> str:
        """WATCH_ONLY_LINE for its client (the plugin's: Claude Code's, word for word); remote/protocol.py answers it."""
        return watch_only_line(self.title())

    def tail(self, n: int = 20) -> str:
        raise HandleError(self.watch_only_line())

    def _refuse(self, *_a, **_kw):
        raise HandleError(self.watch_only_line())

    submit = interrupt = set_mode = set_model = set_effort = run_slash = run_bang = _refuse
    answer_permission = answer_question = answer_plan = answer_approval = control_shutdown = _refuse

    def set_remote_peer(self, peer: str, attached: bool) -> int:
        return 0


class Door:
    """What Studio reads of this server: its registry row and loopback control socket, and the mark `<pid>.on` (`pid`
    names this server's files: its own pid for `halo mcp serve`; the plugin's watch names them by Claude Code's).
    `start` answers None when sessions open no socket here (`control.enabled` false): nothing is shown then."""

    def __init__(self, pid: int, project, *, directory: Optional[Path] = None, client: str = CLIENT,
                 parent: Optional[str] = None) -> None:
        self.pid = int(pid)
        self.project = Path(project)
        self.dir = Path(directory) if directory is not None else guest_dir()
        self.on = self.dir / f"{self.pid}.on"
        self.client = client
        self.parent = parent or f"mcp-client:{os.getppid()}"
        self.act = None
        self.handle: Optional[GuestHandle] = None

    # what the plugin's session watch adds (guest/bridge.GuestBridge); nothing here
    def _with_row(self) -> None:
        return None

    def _before_mark(self) -> None:
        return None

    def _after_mark(self) -> None:
        return None

    def _closing(self) -> None:
        return None

    def _unmarked(self) -> None:
        return None

    def mark_fields(self) -> dict:
        return {"client_pid": os.getppid()}

    def start(self) -> Optional["Door"]:
        """Sweep, open the row, then the mark. None when sessions open no socket here."""
        from halo_harness.remote import runtime
        sweep(self.dir, also=self.pid)
        if not runtime.enabled():
            return None
        self.handle = GuestHandle(GuestSession(f"guest-{self.pid}-{os.getpid()}", self.client), self.project, self.pid)
        self._with_row()
        from halo_harness.remote import session_identity as FI
        saved = os.environ.get(FI.PARENT_ENV)
        os.environ[FI.PARENT_ENV] = self.parent
        try:
            self.act = runtime._open(self.handle, kind=KIND)  # noqa: SLF001  (the one way a session opens its door)
        finally:
            if saved is None:
                os.environ.pop(FI.PARENT_ENV, None)
            else:
                os.environ[FI.PARENT_ENV] = saved
        if self.act is None:
            return None
        self._before_mark()
        _private_file(self.on, json.dumps({**self.mark_fields(), "bridge_pid": os.getpid(),
                                           "bridge_start": _start_mark(os.getpid()), "cwd": str(self.project),
                                           "session_id": self.act.session_id}).encode())
        self._after_mark()
        return self

    def name_client(self, info) -> str:
        """`halo mcp serve`: the client named itself in `initialize`: the row, its title and main's role say that name
        (never "Claude Code" for a client that did not say so)."""
        name = client_of(info)
        self.client = name
        if self.handle is None:
            return name
        self.handle.session.role_name = name
        try:
            from halo_harness.agent.agent_registry import MAIN, tree_for
            tree_for(self.handle.session).update(MAIN, role=name)
        except Exception:
            pass
        if self.act is not None:
            try:
                from halo_harness.remote import registry
                self.act.entry["title"] = name
                registry.update(self.act.session_id, title=name)
            except Exception:
                pass
        return name

    def close(self) -> None:
        """The mark first, then what the watch holds, then the row. Idempotent."""
        self._closing()
        _unlink(self.on)
        self._unmarked()
        if self.act is not None:
            from halo_harness.remote import runtime
            runtime.stop_one(self.act)
            self.act = None


def _private_file(path: Path, data: bytes) -> None:
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
    try:
        if data:
            os.write(fd, data)
    finally:
        os.close(fd)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _unlink(path: Optional[Path]) -> None:
    if path is None:
        return
    try:
        os.unlink(path)
    except OSError:
        pass


def _start_mark(pid: int) -> Optional[str]:
    """The pid's start time where it is read with no process started (Windows, /proc), else None (macOS: `ps`)."""
    from halo_harness.bg_run import no_proc, process_start_time
    return None if no_proc() else process_start_time(pid)


def _bridge_runs(on: Path, claude: int) -> bool:
    """The server that wrote this `.on` still runs: its pid lives and began when the mark says (a pid the system gave
    to another program since is not it). A mark of an older build, with no server pid: its Claude Code's pid lives."""
    from halo_harness.remote.registry import pid_alive
    try:
        mark = json.loads(on.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        mark = None
    bridge = mark.get("bridge_pid") if isinstance(mark, dict) else None
    if not isinstance(bridge, int) or isinstance(bridge, bool):
        return pid_alive(claude)
    if not pid_alive(bridge):
        return False
    began, now = mark.get("bridge_start"), _start_mark(bridge)
    if not began or not now:
        return True
    from halo_harness.bg_run import start_matches
    return start_matches(bridge, began, now)


def _forget_worker(job_file: Path) -> None:
    """A dead server's hand-out job file names its worker's session: its transcript and history entry go too."""
    try:
        session = (json.loads(job_file.read_text(encoding="utf-8")) or {}).get("session") or {}
        from halo_harness.guest.hand_out import forget_session
        if session.get("id") and session.get("project"):
            forget_session(session["project"], str(session["id"]))
    except (OSError, ValueError, AttributeError):
        pass


def sweep(directory: Path, also: Optional[int] = None) -> int:
    """Remove what a server that ended hard left: a `.on` whose SERVER is gone takes its spools and job files with it,
    whatever the pid in its name names now (Windows gives a pid to the next program at once); a spool with no `.on`
    stays only while it is a moment old (the plugin's watch writes its spool, then its `.on`); and everything of `also`
    (this server's own pid: an earlier server of it ended hard). How many were removed."""
    removed = 0
    try:
        names = os.listdir(directory)
    except OSError:
        return 0
    live = set()
    for name in names:
        head = name.split(".", 1)[0]
        if name.endswith(".on") and head.isdigit() and int(head) != also:
            if _bridge_runs(Path(directory) / name, int(head)):
                live.add(int(head))
    for name in names:
        head = name.split(".", 1)[0]
        if not head.isdigit() or not name.endswith((".on", ".jsonl", ".json", ".plans")) or int(head) in live:
            continue
        path = Path(directory) / name
        if int(head) != also and name.endswith(".jsonl") and f"{head}.on" not in names and _young(path):
            continue
        if name.endswith(".plans"):  # a hand-out's own folder (guest/hand_out.HandOuts.plans)
            import shutil
            shutil.rmtree(path, ignore_errors=True)
        else:
            if ".job." in name and name.endswith(".json"):  # 3.6.0.26 H: and what its worker's hard end left
                _forget_worker(path)
            _unlink(path)
        removed += 1
    return removed


def _young(path: Path) -> bool:
    try:
        return time.time() - os.stat(path).st_mtime < SPOOL_YOUNG_S
    except OSError:
        return False


# ---- the MCP side: stdio, newline-delimited JSON-RPC ----------------------------------------------------------------
def _hand_out_status(jobs) -> dict:
    if jobs is None:
        return {}
    from halo_harness.guest.tools import status_of
    return status_of(jobs)


def revision(asked) -> str:
    """The client's revision when this server implements it; else the newest it implements (never an echo of one it
    does not know)."""
    return asked if asked in REVISIONS else REVISIONS[-1]


def answer(msg, hand_outs: bool = False, watch: bool = True) -> Optional[dict]:
    """The reply to one MCP message (None for a notification); a `tools/call` is the loop's (guest/tools.Tools).
    `hand_outs`: the setting is local; `watch`: the Claude Code plugin started this server (its own words, as
    before), else `halo mcp serve`'s for any client."""
    if not isinstance(msg, dict) or "id" not in msg or not isinstance(msg.get("method"), str):
        return None
    method, rid = msg["method"], msg["id"]
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if method == "initialize":
        from halo_harness import __version__
        asked = params.get("protocolVersion")
        # never an echo of a revision this server does not implement, hand-outs on or off (the coordinator's ruling
        # after the check: a revision it implements is answered as release 1 answered it)
        version = revision(asked) if isinstance(asked, str) else PROTOCOL
        result = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": PLUGIN, "title": "Halo (watch only)", "version": __version__,
                                 "description": DESCRIPTION}}
        if not watch:
            result["serverInfo"].update(title=ANY_TITLE_ON if hand_outs else ANY_TITLE_OFF, description=ANY_DESCRIPTION)
        if hand_outs:
            from halo_harness.guest.tools import INSTRUCTIONS, INSTRUCTIONS_ANY
            if watch:
                result["serverInfo"].update(title="Halo (watch, local hand-outs)", description=HAND_OUT_DESCRIPTION)
            result["instructions"] = INSTRUCTIONS if watch else INSTRUCTIONS_ANY
    elif method == "tools/list":
        from halo_harness.guest.tools import tool_list
        result = {"tools": tool_list(on=hand_outs)}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _project(argv: list) -> Path:
    """`--project <dir>` (the plugin passes Claude Code's project folder, `halo mcp serve` its `--cwd`); else this
    process's folder."""
    if "--project" in argv:
        i = argv.index("--project")
        given = argv[i + 1] if i + 1 < len(argv) else ""
        if given and "${" not in given and os.path.isdir(given):
            return Path(given).resolve()
    return Path.cwd().resolve()


def serve(argv: Optional[list] = None, *, watch: Optional[Callable] = None, pid: Optional[int] = None) -> int:
    """`halo mcp serve` (`watch` None: any MCP client; this server's files named by its own pid) and the plugin's
    `halo guest serve` (`watch(pid, project)`: the Claude Code session watch's door, started, or None; `pid`: Claude
    Code's). Prints only MCP on its output; ends when its input closes."""
    argv = list(sys.argv[1:] if argv is None else argv)
    out = sys.stdout.buffer
    sys.stdout = sys.stderr  # nothing but the protocol on the output
    from halo_harness.guest.hand_out import setting
    on = setting()[0] == "local"  # read once: a change takes a new session (or a reconnect of this server)
    if on:  # FIRST, before any thread that could start a process: the Job (Windows), the owner watch, the ledger owner
        from halo_harness import closing
        closing.install()
    pid = os.getpid() if pid is None else int(pid)
    project = _project(argv)
    door = tools = None
    try:
        door = watch(pid, project) if watch is not None else (Door(pid, project).start() if on else None)
    except Exception as e:
        who = "halo guest: the bridge" if watch is not None else "halo mcp serve: the server's row"
        print(f"{who} did not open ({type(e).__name__}: {e}); Studio will not show this session", file=sys.stderr)
    from halo_harness.guest.tools import Tools
    tools = Tools(door, project, claude_pid=pid, directory=guest_dir(), on=on, watch=watch is not None)
    for sig in (getattr(signal, "SIGTERM", None), getattr(signal, "SIGHUP", None)):
        if sig is not None:
            try:
                signal.signal(sig, lambda *_a: sys.exit(0))
            except (ValueError, OSError):
                pass
    try:
        tools.loop(sys.stdin.buffer, out)
    except (KeyboardInterrupt, SystemExit, OSError):
        pass
    finally:
        tools.close()  # every job stopped (politely, then by closing's stop) and its file removed
        if door is not None:
            door.close()
    return 0
