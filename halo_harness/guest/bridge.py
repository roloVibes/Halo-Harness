"""halo_harness.guest.bridge -- the Claude Code session watch: `halo guest serve`, the plugin's stdio MCP server, a
CHILD of Claude Code (never of Halo: Halo's own plugin reader skips this plugin, config/plugins.py).

CLAUDE-SPECIFIC (3.6.0.34 C). The server itself is guest/server.py, the one `halo mcp serve` starts too: the same
tools, jobs, worker and closing. This module adds what only the plugin gives, on top of the server's door:

* the row is Claude Code's (`parent: claude-code:<pid>`, title "Claude Code"), and the server's files are named by
  Claude Code's pid (note.claude_pid), so the plugin's hook finds them;
* it writes an empty spool (0600) and then `<guest dir>/<claude pid>.on` beside it; the plugin's hook appends to the
  spool only while the `.on` is there; every SPOOL_POLL_S it reads the new lines into its agent tree (feed.py) and
  rotates the spool past ROTATE_AT.

It ends when its input closes (Claude Code ends it at the session's end); its row, its `.on` and its spool go with
it. A bridge ended hard leaves files of a dead pid: the hook writes nothing to them (its `.on` names a bridge that is
not alive, note.bridge_alive), and they are swept (guest.sweep_dead, server.sweep) by `halo update` after its stops,
`halo guest status` and `uninstall`, `halo doctor`'s row, a Studio start and the next server's start; the row of a
dead pid leaves the registry by itself (remote/registry.py). Nothing is kept after it.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Optional

from halo_harness.guest import TITLE
from halo_harness.guest import note
from halo_harness.guest.server import Door, _private_file, _unlink

SPOOL_POLL_S = 0.25
ROTATE_AT = 1024 * 1024
READ_CHUNK = 1024 * 1024


class GuestBridge(Door):
    """The server's door, as the plugin opens it for a Claude Code process: its row, its spool and its feed."""

    def __init__(self, claude_pid: int, project, *, directory: Optional[Path] = None) -> None:
        super().__init__(claude_pid, project, directory=directory, client=TITLE, parent=f"claude-code:{int(claude_pid)}")
        self.claude_pid = self.pid
        self.on, self.spool = (Path(p) for p in note.paths(self.dir, self.claude_pid))
        self.old: Optional[Path] = None  # the rotated spool, read to its end at the next poll, then removed
        self.old_offset = self.offset = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    # ---- start / end: the server's door (server.Door.start, .close), with the watch's spool --------------------------
    def _with_row(self) -> None:
        from halo_harness.agent.agent_registry import tree_for
        from halo_harness.guest.feed import GuestFeed
        self.handle.feed = GuestFeed(tree_for(self.handle.session), self.handle.hub, self.handle.session, self.project)

    def mark_fields(self) -> dict:
        return {"claude_pid": self.claude_pid}

    def _before_mark(self) -> None:
        _private_file(self.spool, b"")  # the spool, then the `.on` (a hook writes only once the row is there)

    def _after_mark(self) -> None:
        self._thread = threading.Thread(target=self._loop, daemon=True, name="halo-guest-spool")
        self._thread.start()

    def _closing(self) -> None:
        self._stop.set()

    def _unmarked(self) -> None:
        """After the `.on` (no hook writes after it): the spool (the session's words go first: Windows may end this
        process a moment after its input closes), then the server closes the row."""
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(2.0)
        for p in (self.spool, self.old):
            _unlink(p)

    # ---- the spool -------------------------------------------------------------------------------------------------
    def _loop(self) -> None:
        while not self._stop.wait(SPOOL_POLL_S):
            try:
                self.poll()
            except Exception:
                pass

    def poll(self) -> int:
        """Read the new lines into the tree (the rotated spool's rest first); rotate past ROTATE_AT. Lines read."""
        with self._lock:
            lines = []
            if self.old is not None:
                lines += _read_lines(self.old, self.old_offset)[0]
                _unlink(self.old)
                self.old = None
            got, self.offset = _read_lines(self.spool, self.offset)
            lines += got
            if self.offset >= ROTATE_AT:
                self._rotate()
        if lines and self.handle is not None and self.handle.feed is not None:
            self.handle.feed.take(lines)
        return len(lines)

    def _rotate(self) -> None:
        """The read spool moves aside (a hook holding it still lands its line there: read at the next poll) and an
        empty one takes its place. A rename the system refuses now is tried again at the next poll."""
        aside = self.spool.with_name(f"{self.claude_pid}.{time.time_ns()}.jsonl")
        try:
            os.replace(self.spool, aside)
        except OSError:
            return
        self.old, self.old_offset, self.offset = aside, self.offset, 0
        _private_file(self.spool, b"")


def _read_lines(path: Path, offset: int) -> "tuple[list, int]":
    """The whole lines of `path` after `offset` (a line still being written waits), and the new offset."""
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            raw = f.read(READ_CHUNK)
    except OSError:
        return [], offset
    end = raw.rfind(b"\n")
    if end < 0:
        return [], offset
    out = []
    for ln in raw[:end].split(b"\n"):
        try:
            out.append(json.loads(ln.decode("utf-8", "replace")))
        except ValueError:
            continue
    return out, offset + end + 1


def serve(argv: Optional[list] = None) -> int:
    """`halo guest serve [--project <dir>]`: Claude Code's MCP child -- the one server (guest/server.serve) with this
    session watch, its files named by Claude Code's pid. Prints only MCP on its output."""
    from halo_harness.guest.server import serve as serve_any
    return serve_any(argv, watch=lambda pid, project: GuestBridge(pid, project).start(), pid=note.claude_pid())
