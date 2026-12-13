"""halo_harness.guest -- a Claude Code session shown in Studio, WATCH ONLY (Halo 3.6.0.25, package G).

How it fits together (docs/GUEST.md is the page for people). 3.6.0.32 C: ONE server, client-independent
(server.py, tools.py, hand_out.py, capabilities.py: they import nothing of the Claude-specific side), started by
`halo mcp serve` for any MCP client and by the Claude Code plugin; the Claude-specific side is the plugin install
(install.py), its hook (note.py) and the Claude Code session watch (bridge.py, feed.py), which builds on the server.

* `halo guest install` writes a local Claude Code plugin folder under Halo's own folder (install.py); Halo runs no
  command of Claude Code's: it prints the ones that add and turn on the plugin.
* Claude Code starts the plugin's hooks: each is `note.py` (stdlib only), which appends one line, cut to size, to
  the spool of the bridge of ITS Claude Code process, and exits 0 printing nothing (no bridge up: it writes nothing).
* Claude Code starts the plugin's MCP server as its own child: the bridge (bridge.py, `halo guest serve`). It offers
  the model halo_capabilities alone while hand-outs are off (3.6.0.32 C), opens a control socket and a registry row (`kind: guest`) exactly as every Halo session does,
  turns the spool's lines into rows of an agent tree and frames of its feed (feed.py), and ends when its input closes.

The rules, in the code's own words (they bind every file of this package; tests/test_guest.py reads them):

* Halo reads, stores, forwards and uses NOTHING of the Claude login: no credential file, no login variable, no
  base address pointed at Halo. The hook keeps only the documented fields it names, cut to size.
* Halo starts nothing of Claude's: no Claude Code process, no turn, no prompt typed into it.
* Watch only changes nothing in his session: a hook returns no context, no decision, never stops Claude Code and
  never exits with a blocking code; the bridge answers every command that would send into a session "watch only".
* No new listening port beyond the loopback control socket every session opens, nothing off this machine, nothing
  kept after the session: the spool and the registry row live under Halo's run folder while the session lives.
"""

from __future__ import annotations

KIND = "guest"  # the registry row's `kind` (Studio draws it as a session, watch only)
TITLE = "Claude Code"  # the row's title, and main's role
PLUGIN = "halo-guest"  # the Claude Code plugin's name (no "claude" in it: Claude Code's rule for plugin names)
MARKETPLACE = "halo-local"  # the local marketplace the plugin folder is
WATCH_ONLY = "watch only"
def watch_only_line(client: str = TITLE) -> str:
    """The line every command that would send into a guest session answers, naming its client (3.6.0.32 C, after the
    check: never "Claude Code" for another client)."""
    return f"watch only: Halo shows this {client or TITLE} session and sends nothing into it"


WATCH_ONLY_LINE = watch_only_line(TITLE)  # the plugin's, word for word as before
GOAL_NOT_KNOWN = "goal not known"
DESCRIPTION = "Halo: shows this session in Studio (watch only)"
HAND_OUT_DESCRIPTION = "Halo: shows this session in Studio and hands bounded tasks to the person's own local models"
WORKER_KIND = "halo-worker"  # 3.6.0.26 H: a hand-out worker's row in the guest's tree (Halo's own: its Stop works)
# the commands the bridge serves; every other one answers WATCH_ONLY_LINE (remote/protocol.py)
WATCH_CMDS = ("ping", "status", "subscribe", "unsubscribe", "agents", "agent_tail", "agent_follow")


def sweep_dead() -> int:
    """Remove the `.on`, spools and job files of servers that ended hard (server.sweep): one listdir of `<run>/guest`,
    nothing made when it is not there; never raises. Run by `halo update` right after its stops, `halo guest status`
    and `uninstall`, `halo doctor`'s row, a Studio start and a server's own start. How many files were removed."""
    try:
        from halo_harness.remote.control_socket import run_dir
        d = run_dir() / "guest"
        if not d.is_dir():
            return 0
        from halo_harness.guest.server import sweep
        return sweep(d)
    except Exception:
        return 0


WORKER_MARK = "HALO_HAND_OUT_WORKER"  # "1" in a hand-out worker's environment, set by its bridge (hand_out.worker_env)
# 3.6.0.27 W (after the review, R2): "1" beside WORKER_MARK when the bridge started the worker with `load: true` while
# another model was loaded on that host: the two share the card, so a spill seen there is not kept (shares_the_card)
BESIDE_MARK = "HALO_HAND_OUT_BESIDE"


def shares_the_card() -> bool:
    """A hand-out worker whose model was loaded beside another one, on its bridge's word (both marks): what the server
    reports for that load is no measure of the model alone. Outside such a worker: False, nothing changes."""
    import os
    return os.environ.get(WORKER_MARK) == "1" and os.environ.get(BESIDE_MARK) == "1"


def worker_refuses(ref) -> bool:
    """3.6.0.26 H (after the review): inside a hand-out worker every model it would call -- its small model, a title,
    an escalation, the ladder, a fallback, a sub-agent's, an image lane -- must be his own local one
    (model.is_own_local_ref); anything else is refused where its provider is resolved (headless._resolve_creds,
    and Session.set_model for a switch), before a request is built. Outside a worker: False, nothing changes.
    3.6.0.38 C2 (P3): the hand-out test (model.hand_out_why), so a host whose entry says hand_out: false is refused too."""
    import os
    if os.environ.get(WORKER_MARK) != "1":
        return False
    try:
        from halo_harness.model import hand_out_why
        return hand_out_why(ref) != ""
    except Exception:
        return True


def worker_of_a_guest(row) -> bool:
    """3.6.0.26 H: a registry row of a hand-out worker (`parent` guest:<bridge session>): Studio draws it as a row of
    the guest's own tree, never as another session (`halo ps` still names it)."""
    return isinstance(row, dict) and str(row.get("parent") or "").startswith("guest:")


def of_a_guest(row) -> bool:
    """A guest row, or a hand-out worker's row (it carries the goal Claude Code sent): never offered to a transport
    nor to the LAN voice door (ext/remote._offered, voice/turn)."""
    return isinstance(row, dict) and (row.get("kind") == KIND or worker_of_a_guest(row))


def drawn_in_its_guest(row, rows) -> bool:
    """A worker's row is drawn in its guest's tree, not as a session of its own, only WHILE that guest's row lives in
    `rows` (the registry's live rows); a worker whose bridge is gone shows as a session, so it can be stopped."""
    if not worker_of_a_guest(row):
        return False
    sid = str(row.get("parent") or "")[len("guest:"):]
    return any(isinstance(r, dict) and r.get("kind") == KIND and r.get("session_id") == sid for r in rows or ())


def guest_dir():
    """`<run>/guest`: the bridges' `.on` marks and spools (0700 on POSIX, under the owner's run folder)."""
    import os
    from halo_harness.remote.control_socket import run_dir
    d = run_dir() / "guest"
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d
