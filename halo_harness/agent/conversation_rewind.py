"""halo_harness.agent.conversation_rewind -- `/rewind turn N` takes the conversation back too (3.6.0.37 P12a).

THE SHAPE (the rollback rule: v3.6.0.36 must read what this writes). No new node type and no new key: a rewind to
the start of a turn appends a `compacted` marker with trigger "rewind" (a new value of an existing field), then the
messages the model was sent just before that turn, `derive_request(log, upto=cut)`, again -- user content as kind
`compaction_tail`, assistant nodes as they were (thinking and its signature included), no `usage` node -- and the
caller appends the `rewind` node. `derive_request` is not changed (the tag's gives the same): after the rewind it
derives exactly what it derived up to the cut, and every cost is counted once.

THE CUT is the first node of the chosen turn (`Session._turn_log_start_idx` when its prompt was logged): what a
UserPromptSubmit hook added before the prompt goes back with it, so the next request is the one sent then.

THE TABLE of this run's turns (turn number -> the cut, the prompt's seq, its time and first line) is kept in memory
only: filled when a turn's prompt is logged (`note_turn`, agent/loop.py), emptied with the log (`/clear`, a resume),
and the turns from the chosen one on are dropped by the rewind itself. A turn not in it (from before a resume) is
rewound files only.

IT RUNS on the session's worker between turns (`pump`, the `run_rewind` command), the way a resume does, and is
refused while anything is live (`live_refusal`): a turn, a queued steer, a held Studio turn, a background helper.
"""

from __future__ import annotations

import logging
from typing import Optional

from halo_harness import events

log = logging.getLogger(__name__)

# One line each, naming what to stop or wait for (nothing is dropped without a word).
LINE_TURN = "A turn is running: wait for it or press Esc, then /rewind."
LINE_STEER = "A steer is waiting to be sent: wait for it to run, then /rewind."
LINE_HELD = "A turn from Studio is queued: wait for it to run, then /rewind."
LINE_HELPER = "A background helper is still running: wait for it or stop it, then /rewind."
LINE_GONE = "Turn {turn} is not in this conversation any more: nothing was taken back."
# 3.6.0.37 P12b: Studio's door (agent/rewind_door.py) names a prompt by its log seq, and says the same refusals in
# Studio's words (no Esc, no /rewind there).
LINE_NO_PROMPT = "That prompt is not in this session's log: nothing was taken back."
IN_STUDIO = {LINE_TURN: "A turn is running: wait for it or Stop it, then rewind.",
             LINE_STEER: "A steer is waiting to be sent: wait for it to run, then rewind.",
             LINE_HELD: "A turn from Studio is queued: wait for it to run, then rewind.",
             LINE_HELPER: "A background helper is still running: wait for it or stop it, then rewind."}


def first_line(text) -> str:
    for line in str(text or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def note_turn(session, turn: int, prompt_node: dict, text) -> None:
    """A turn's prompt was logged: keep where the turn starts in the log (in memory only)."""
    table = session.__dict__.setdefault("_rewind_turns", {})
    seq = prompt_node.get("seq", 0)
    start = getattr(session, "_turn_log_start_idx", None)
    table[int(turn)] = {"cut": int(start) if isinstance(start, int) and start <= seq else int(seq),
                        "prompt": seq, "ts": prompt_node.get("ts"), "line": first_line(text)}


def entry(session, turn) -> Optional[dict]:
    try:
        return (getattr(session, "_rewind_turns", None) or {}).get(int(turn))
    except (TypeError, ValueError):
        return None


def entry_for_prompt(session, seq) -> Optional[dict]:
    """3.6.0.37 P12b: the turn whose prompt is the log node `seq` -- this run's table row (with its `turn`), else that
    prompt node itself (a turn from before a resume: the cut is the prompt, `turn` None). None when `seq` is no
    prompt of the log (a steer, a notice and a compaction's copy carry a `kind`)."""
    try:
        seq = int(seq)
    except (TypeError, ValueError):
        return None
    for turn, row in (getattr(session, "_rewind_turns", None) or {}).items():
        if row.get("prompt") == seq:
            return {**row, "turn": turn}
    nodes = session.log.nodes()
    at = next((i for i, n in enumerate(nodes) if n.get("seq") == seq), None)
    node = nodes[at] if at is not None else None
    if not isinstance(node, dict) or node.get("type") != "user" or node.get("kind"):
        return None
    # what a UserPromptSubmit hook added just before the prompt goes back with it (as `note_turn`'s cut)
    while at > 0 and nodes[at - 1].get("type") == "snapshot" and nodes[at - 1].get("kind") == "hook_context":
        at -= 1
    text = "\n".join(b.get("text", "") for b in node.get("content") or []
                     if isinstance(b, dict) and b.get("type") == "text")
    # judge F-5: the cut is the node's PLACE in the log (`derive_request`'s `upto`), never its seq: a resume skips a
    # line it cannot parse, so a later node's seq is its place plus one
    return {"cut": at, "prompt": seq, "ts": node.get("ts"), "line": first_line(text), "turn": None}


def live_refusal(session, *, held: bool = False) -> str:
    """The one line saying why the conversation cannot be taken back now, or ""."""
    if getattr(session, "busy", False):
        return LINE_TURN
    lock = getattr(session, "_steer_lock", None)
    if lock is not None:
        with lock:
            if getattr(session, "_steer_queue", None):
                return LINE_STEER
    if held:
        return LINE_HELD
    runtime = getattr(session, "agent_runtime", None)
    if runtime is not None and getattr(runtime, "live_children", None):
        return LINE_HELPER
    return ""


def take_back(session_log, cut: int) -> list:
    """Append the marker and the copies of what was sent before node `cut`; returns those messages."""
    from halo_harness.agent.derive import derive_request
    _system, messages, _tools = derive_request(session_log, upto=cut)
    session_log.append_compacted(trigger="rewind")
    for msg in messages:
        if msg.get("role") == "assistant":
            session_log.append_assistant(content=msg.get("content") or [], reasoning=msg.get("reasoning"))
        else:
            session_log.append_user(msg.get("content") or [], kind="compaction_tail")
    return messages


def last_todos(messages: list) -> Optional[list]:
    """The todo list of the last TodoWrite in `messages` that did not fail; None when there is none."""
    failed = {b.get("tool_use_id") for m in messages if m.get("role") == "user"
              for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "tool_result"
              and b.get("is_error")}
    todos = None
    for m in messages:
        if m.get("role") != "assistant":
            continue
        for b in m.get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "TodoWrite" \
                    and b.get("id") not in failed and isinstance((b.get("input") or {}).get("todos"), list):
                todos = b["input"]["todos"]
    return todos


def _after(session, cut: int, messages: list) -> None:
    """What the session holds in memory follows the kept conversation: the todo list, the prune state (as it was at
    the cut, so the next request is the one sent then), the prompt-size estimate. The plan file and the files-read
    list are left alone."""
    session._reset_prune_state()
    for node in session.log.nodes(upto=cut):
        if node.get("type") == "prune_commit" and isinstance(node.get("stub_ids"), list):
            session._prune_committed_stub_ids |= {i for i in node["stub_ids"] if isinstance(i, str)}
    session._last_prompt_tokens = None
    # 3.6.0.37 join (P2): the take-back sits behind a `compacted` marker, so the scoped rules already given are
    # forgotten as a compaction forgets them: a rule whose snapshot was taken back comes again at its next touch.
    from halo_harness.agent import scoped_rules as _scoped_rules
    _scoped_rules.compacted(session)
    state = getattr(session, "_bash_state", None)
    if isinstance(state, dict):
        todos = last_todos(messages)
        if todos is None:
            # join review (P9 x P12a): a list whose call an earlier compaction summarized stands in the kept part
            # only as that compaction's `todos` snapshot; the log says which list stood then (the rule a resumed
            # session reads by, tools/todowrite.last_list_in_log), so memory and a resume agree
            from halo_harness.tools.todowrite import last_list_in_log
            todos = last_list_in_log(session.log.nodes())
        if todos is None:
            state.pop("todos", None)
        else:
            state["todos"] = todos


def done_line(turn, prompt_line: str, files: Optional[dict] = None, conversation: bool = True) -> str:
    """The line after a `/rewind turn N`: files only says nothing of the conversation, and the other way round. A turn
    from before a resume (Studio's row, `turn` None) is "an earlier turn"."""
    parts = []
    if files is not None:
        parts.append(f"restored {len(files.get('files') or [])} file(s), deleted {len(files.get('deleted') or [])}")
    if conversation:
        parts.append(f'conversation now ends before "{prompt_line}"')
    where = f"turn {turn}" if turn else "an earlier turn"
    return f"↩ Back to the start of {where} -- " + ", ".join(parts) + "."


def pump(session, data: dict, out) -> None:
    """The worker-thread side of `run_rewind` (Controller.rewind_conversation): between turns, never under one.
    `data`: turn, files (a callable doing the files half for the entry, or None), held (a callable: a Studio turn
    is held), on_done(entry, files_result) (the controller's replay and line). 3.6.0.37 P12b (Studio's door):
    `prompt_seq` names the turn by its prompt instead, `conversation: False` is files only (the rewind node, no
    take-back), `on_refused(line)` hears a refusal."""
    seq = data.get("prompt_seq")
    held = data.get("held")
    line = live_refusal(session, held=bool(held()) if callable(held) else False)
    ent = entry_for_prompt(session, seq) if seq is not None else entry(session, int(data.get("turn") or 0))
    turn = ent.get("turn") if seq is not None and ent is not None else int(data.get("turn") or 0)
    if not line and ent is None:
        line = LINE_NO_PROMPT if seq is not None else LINE_GONE.format(turn=turn)
    if line:
        out(events.system_note(line))
        if callable(data.get("on_refused")):
            data["on_refused"](line)
        return
    conversation = data.get("conversation", True) is not False
    session.abort.clear()
    session._busy.set()
    try:
        files = data["files"](ent) if callable(data.get("files")) else None
        if conversation:
            messages = take_back(session.log, ent["cut"])
            _after(session, ent["cut"], messages)
        try:
            step_id = f"turn-{turn}-start" if turn else f"prompt-{ent['prompt']}-start"
            session.log.append_rewind(verb="rewind", step_id=step_id, files=(files or {}).get("files") or [])
        except Exception:
            pass
        table = getattr(session, "_rewind_turns", None) or {}
        for t in [t for t in table if conversation and table[t].get("prompt", -1) >= ent["prompt"]]:
            del table[t]
        on_done = data.get("on_done")
        if callable(on_done):
            on_done(ent, files)
        out(session.status_event(phase="idle"))
    except BaseException as e:  # never let the worker thread die silently
        log.exception("/rewind failed")
        out(events.notification(f"/rewind failed: {type(e).__name__}: {e}", level="error"))
    finally:
        session._end_busy_period()
