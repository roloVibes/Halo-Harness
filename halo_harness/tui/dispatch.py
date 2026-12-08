"""halo_harness.tui.dispatch -- translates one `halo_harness.events.Event`
into transcript/status-bar/card mutations on a `BridgeApp`. Split out of
`app.py` to keep the App class itself focused on composition/keys/the drain
loop; every function here takes `app` explicitly rather than being a method,
so it stays easy to unit-test by constructing a tiny fake `app` stand-in if
ever needed.
"""

from __future__ import annotations

import logging
from pathlib import Path

from halo_harness.tui.widgets.cards import ApprovalCard, PermissionCard, PlanCard, QuestionCard, _summarize_call
from halo_harness.tui.widgets.diffview import DiffView

log = logging.getLogger("bridge")
_SEVERITY = {"error": "error", "warning": "warning"}
# U5 scope B / W4a: git-shadow snapshots are recorded directly (a single
# `{path: content}` read, no diffing needed) for these tools -- NotebookEdit
# added in W4a (same single-known-path shape as Write/Edit, just a
# different input field name, see `_SHADOW_PATH_FIELD`). Bash is handled
# separately (`_maybe_record_bash_shadow_step`) via a git-status diff,
# since a shell command's own target file(s) are not knowable up front.
_SHADOW_TOOLS = frozenset({"Write", "Edit", "NotebookEdit"})
_SHADOW_PATH_FIELD = {"Write": "file_path", "Edit": "file_path", "NotebookEdit": "notebook_path"}
# 3.6.0.5 C15: the first words of the lines crew/ready_now.py writes at the end of the Builder's result on Auto (what is
# ready in this session now, what waits); the Builder's card shows them under its header, so they show while folded
READY_FIRST_WORDS = ("Ready in this session now:", "Saved for your next session:", "Not run under its name:")


def _phase_word_for(state: "str | None", kind: "str | None") -> "str | None":
    """Halo 2.0.1 W2b (liveness-tips-brief Part A3/A5): a `phase` event's
    (state, kind) -> the short display word the main status bar AND a
    sub-agent's own `SubAgentCard` both show -- ONE mapping, read by both,
    so a main-session call and a sub-agent's own call are always described
    the same way. None for a `phase` state that never changes the word on
    its own (`headers` alone stays "thinking" -- the richer "no tokens
    yet"/token-count text is the transcript's own phase line's job, not
    this compact word)."""
    if state == "request_sent" and kind == "loading":  # 3.6.0.0 R8: the call loads a local model first
        return "loading the model"
    if state in ("request_sent", "headers"):
        return "thinking"
    if state == "first_token":
        if kind == "reasoning":
            return "thinking"
        if kind == "tool":
            return "tool"
        return "writing"
    if state == "waiting_for_model":
        return "waiting"
    return None


def _tool_header(app, name: str, input_data: dict) -> str:
    tool = app.tool_registry.get(name) if app.tool_registry is not None else None
    body = tool.summary(input_data) if tool is not None else _summarize_call(name, input_data)
    return f"⏺ {body}"


async def _mount_tool_card(app, data: dict) -> None:
    from halo_harness.tui.widgets.cards import ToolCard

    tool_id = data.get("id")
    name = data.get("name") or "?"
    input_data = data.get("input") or {}
    card = ToolCard(tool_use_id=tool_id, header=_tool_header(app, name, input_data))
    card.tool_name = name  # 3.6.0.5 C15 (never `card.name`: Textual's Widget owns it)
    card.set_verbose(app.verbose)
    await app.transcript.mount_tool_card(card)
    # U5 scope B: stashed so the eventual `tool_result` (this event only
    # carries {id, ok, summary, content} -- never the tool name/input) can
    # decide whether/what to shadow-snapshot; see `_maybe_record_shadow_step`.
    if not hasattr(app, "_pending_tool_inputs"):
        app._pending_tool_inputs = {}
    # W4a ("steps record files CREATED so undo deletes them"): pre-existence
    # is only knowable NOW, before the call actually runs -- by the time
    # `_maybe_record_shadow_step` sees the `tool_result`, Write/NotebookEdit
    # have already (possibly) created the file.
    pre_exists = None
    field = _SHADOW_PATH_FIELD.get(name)
    if field and isinstance(input_data, dict):
        path_val = input_data.get(field)
        if isinstance(path_val, str) and path_val:
            try:
                pre_exists = Path(path_val).is_file()
            except OSError:
                pre_exists = None
    app._pending_tool_inputs[tool_id] = (name, input_data, pre_exists)
    # review finding 5: repair can hand a REJECTED tool_use through to
    # `tool_use_ready` with its raw, un-coerced input (e.g. `old_string:
    # null`) -- DiffView's `.splitlines()` on a non-str kills the whole
    # app. `_as_text` never raises for anything JSON-shaped.
    if name == "Edit" and isinstance(input_data, dict):
        diff = DiffView(_as_text(input_data.get("old_string", "")), _as_text(input_data.get("new_string", "")),
                         path=_as_text(input_data.get("file_path", "")))
        await app.transcript.mount_widget(diff)
    elif name == "Write" and isinstance(input_data, dict):
        diff = DiffView("", _as_text(input_data.get("content", "")), path=_as_text(input_data.get("file_path", "")))
        await app.transcript.mount_widget(diff)


def _as_text(value) -> str:
    """review finding 5: coerce any tool_use input value to a safe str --
    a model/repair-rejected call can hand this ANY JSON-shaped value
    (None, a number, a list, ...), never just the string a card/DiffView
    assumes."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return str(value)


def _read_for_shadow(path: "Path"):
    """finding 8 (W6a): a binary file (an image, an archive, build output)
    a Bash command created or modified must round-trip byte-exact through
    `/rewind`/`/undo`/`/redo` -- reading it as text with `errors="replace"`
    (the old, unconditional behavior) mangled it the moment it was first
    captured, before `ShadowStore` even got a chance to store it right.
    Read as text only when the raw bytes actually ARE valid UTF-8 with no
    NUL byte; otherwise the raw `bytes` are kept, for `ShadowStore.
    record_step`/`_restore_commit` to write back with `write_bytes`. `None`
    (skip this file) only when it can't be read as a file at all."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" not in raw:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            pass
    return raw


def _maybe_record_shadow_step(app, tool_id, ok: bool, bash_shadow_before=None, turn=None) -> None:
    """U5 scope B / W4a: every successful Write/Edit/NotebookEdit records a
    git-shadow snapshot of the file's RESULTING (post-edit) content, keyed
    to this step, so `/rewind`/`/undo`/`/redo` has something to restore to
    -- `created=[path]` when `_mount_tool_card` saw it did NOT exist before
    this call (so undo past this step deletes it, W4a). Bash is handled
    separately by `_maybe_record_bash_shadow_step`, from `bash_shadow_
    before` (finding 9 (W6a): the session worker's own SYNCHRONOUS
    pre-dispatch snapshot, carried here through the `tool_result` event --
    see `agent/loop.py`'s matching comment -- never a separate Textual
    worker racing the real command). Best-effort throughout: no real
    session attached (FakeController), an unreadable file, ... all silently
    skip -- a shadow snapshot is a convenience, never part of the
    conversation itself, so it must never turn into an error note."""
    pending = getattr(app, "_pending_tool_inputs", None)
    info = pending.pop(tool_id, None) if pending else None
    if info is None:
        return
    name, input_data, pre_exists = info
    if name == "Bash":
        _maybe_record_bash_shadow_step(app, name, input_data, ok, bash_shadow_before, turn)
        return
    if not ok:
        return
    if name not in _SHADOW_TOOLS or not isinstance(input_data, dict):
        return
    field = _SHADOW_PATH_FIELD.get(name, "file_path")
    file_path = input_data.get(field)
    if not isinstance(file_path, str) or not file_path:
        return
    try:
        from halo_harness.shadow import enqueue_job, store_dir_for_controller, store_for_controller

        if store_dir_for_controller(app.controller) is None:
            return
        # The file is read NOW (its content right after this edit); the git
        # work runs on the shared shadow worker (finding 69), never here.
        content = _read_for_shadow(Path(file_path))
        if content is None:
            return
        created = [file_path] if pre_exists is False else []
        controller = app.controller

        def _record() -> None:
            store = store_for_controller(controller)
            if store is not None:
                store.record_step({file_path: content}, label=f"{name}({Path(file_path).name})",
                                   trigger="tool", created=created, turn=turn)

        enqueue_job(_record)
    except Exception:
        pass


def _maybe_record_bash_shadow_step(app, name, input_data, ok: bool, before, turn=None) -> None:
    if not ok or before is None:
        return
    from halo_harness.shadow import enqueue_job
    enqueue_job(lambda: _bash_shadow_after_worker(app, before, turn))  # finding 69: the shared FIFO worker


def _bash_shadow_after_worker(app, before: dict, turn=None) -> None:
    """W5 (carried from W4a): `before`/`after` are now `git_status_
    dirty_paths`'s own `{path: status_code}` dicts (untracked AND
    tracked-modified), not just the old untracked-only set -- a path
    present in `after` but not `before` is something THIS command made
    dirty, whichever kind. `created` (W4a: "steps record files CREATED so
    undo deletes them") stays scoped to the `??` subset -- a tracked file
    that went from clean to modified pre-existed, so undo past this step
    must restore its PRIOR content, never delete it."""
    from halo_harness.shadow import git_status_dirty_paths, store_for_controller
    after = git_status_dirty_paths(app.cwd)
    if after is None:
        return
    new_paths = sorted(p for p in after if p not in before)
    if not new_paths:
        return
    try:
        store = store_for_controller(app.controller)
        if store is None:
            return
        files = {}
        created = []
        for p in new_paths:
            content = _read_for_shadow(Path(p))
            if content is None:
                continue
            files[p] = content
            if after.get(p) == "??":
                created.append(p)
        if files:
            label = "Bash(new file(s))" if len(created) == len(files) else "Bash(file changes)"
            store.record_step(files, label=label, trigger="tool", created=created, turn=turn)
    except Exception:
        pass


def _to_latest(app) -> None:
    """3.6.0.2 P2: the transcript to its bottom and following, exactly as the terminal's own Enter does."""
    to_end = getattr(app, "action_scroll_transcript_end", None)
    if callable(to_end):
        to_end()


def _counts_as_box_key(app) -> None:
    from halo_harness.tui import card_focus
    card_focus.stamp_box_key(app)


def _answered_elsewhere(app, card) -> bool:
    """3.6.0.2 P5/P7: his act on a card whose ask was already answered over the socket (`answered_line`, set by
    `app.mark_answered_elsewhere`) closes it and sends NOTHING -- not even to the controller, whose plan answer
    would land on whatever plan waits now. The caller returns at once when this is True."""
    if not getattr(card, "answered_line", None):
        return False
    card.claim_lost = True
    _counts_as_box_key(app)  # 3.6.0.2 P5 batch 4 (K3, J1 M2): the next card waits
    app.clear_pending_card()
    return True


def _card_answered(app, card, ok, kind: str, fields: dict) -> None:
    """3.6.0.2 P6/P73: a card's own key answered. When the claim won, the ONE `ask_answered` event (where
    "terminal") goes out through the session's event sink (Studio's feed sees it); when it lost (the ask was
    answered elsewhere first, or no longer waits) the card closes and does nothing else: no toast, no decision of
    its own in the marker (the winner's event names it). A controller that reports nothing (None) counts as won."""
    if ok is False:
        card.claim_lost = True
        _counts_as_box_key(app)  # 3.6.0.2 P5 batch 4 (J2 M2): a key that lost the claim counts like one into the box
    else:
        from halo_harness import events as _events
        sink = getattr(getattr(app.controller, "events", None), "put", None)
        _events.answered(sink, getattr(card, "request_id", ""), kind, fields, "terminal")
    app.clear_pending_card()


async def _show_permission_card(app, data: dict, *, agent_id: "str | None" = None) -> None:
    """H5c finding 8: `agent_id`, when given, means this ask came from a
    sub-agent, not the main session -- the SAME live, answerable card
    (never an informational note), just tagged so the user knows which
    sub-agent is asking. `app.resolve_permission_decision` -> `Controller.
    answer_permission` -> `Session.resolve_permission` on the TOP-level
    session works unchanged for a sub-agent's own ask: the child's waiter
    is parked in the SAME `_permission_waiters` dict (see `agent/
    subagent.py`'s `_build_child_session`)."""
    request_id = data.get("id")
    name = data.get("name") or "?"
    input_data = data.get("input") or {}
    suggested = data.get("suggested_rule")
    summary = _tool_header(app, name, input_data)[2:]
    if agent_id:
        summary = f"[sub-agent {agent_id}] {summary}"

    def on_decide(decision: dict) -> None:
        if _answered_elsewhere(app, card):
            return
        ok = app.resolve_permission_decision(request_id, decision, suggested_rule=suggested)
        _card_answered(app, card, ok, "permission", decision)

    card = PermissionCard(request_id=request_id, summary=summary, input_data=input_data,
                           reason=data.get("reason", ""), suggested_rule=suggested, on_decide=on_decide)
    # Halo 2.0.1 W3a (finding 16 / PendingDock): queued, never mounted
    # straight into the transcript any more -- a second concurrent ask no
    # longer silently overwrites this one. The transcript keeps a one-line
    # marker at this exact point in the conversation either way.
    # 3.6.0.12 BS: `own` -- a `!` line this terminal's own Enter sent (`Controller.run_bang(own=True)`): his act,
    # so its card takes the focus as the terminal's own card did (3.6.0.2 P5 batch 4, K3).
    await app.enqueue_pending_card(card, marker_text=f"⏸ permission needed for {summary}, see below",
                                   own_act=bool(data.get("own")) and not agent_id)


def _tag_question_input(input_data: dict, agent_id: "str | None") -> dict:
    """W4a: a sub-agent's own AskUserQuestion, tagged with its agent name --
    same spirit as `_show_permission_card`'s own `[sub-agent {id}] {summary}`
    prefix, applied to EACH question's own text (single- or multi-question
    shape alike, see tools/ask_user_question.py's own `_questions_from`)."""
    if not agent_id or not isinstance(input_data, dict):
        return input_data
    tagged = dict(input_data)
    prefix = f"[sub-agent {agent_id}] "
    if isinstance(tagged.get("questions"), list):
        tagged["questions"] = [
            {**q, "question": prefix + q.get("question", "")} if isinstance(q, dict) else q
            for q in tagged["questions"]
        ]
    elif tagged.get("question"):
        tagged["question"] = prefix + tagged["question"]
    return tagged


async def _show_question_card(app, data: dict, *, agent_id: "str | None" = None) -> None:
    request_id = data.get("id")
    input_data = _tag_question_input(data.get("input") or {}, agent_id)

    def on_answer(answer) -> None:
        if _answered_elsewhere(app, card):
            return
        ok = app.controller.answer_question(request_id, answer)
        _card_answered(app, card, ok, "question", {"answer": answer})

    card = QuestionCard(request_id=request_id, input_data=input_data, on_answer=on_answer)
    await app.enqueue_pending_card(card, marker_text="⏸ question asked, see below")


async def _show_plan_card(app, data: dict, *, agent_id: "str | None" = None) -> None:
    request_id = data.get("id", "")
    card_data = data
    if agent_id:
        # W4a: same tagging spirit as the question card above -- a plan
        # REVIEW only ever comes from ExitPlanMode, one per child at a time
        # (mirrors the main session's own one-at-a-time plan-mode rule).
        card_data = {**data, "plan": f"[sub-agent {agent_id}]\n{data.get('plan', '')}"}

    def on_reply(decision: dict) -> None:
        if _answered_elsewhere(app, card):
            return
        ok = app.controller.answer_plan(decision["approved"], feedback=decision.get("feedback", ""),
                                         mode_after=decision.get("mode_after"))
        _card_answered(app, card, ok, "plan", decision)

    card = PlanCard(request_id=request_id, input_data=card_data, on_reply=on_reply)
    await app.enqueue_pending_card(card, marker_text="⏸ plan ready for review, see below")


async def _show_approval_card(app, data: dict, *, agent_id: "str | None" = None) -> None:
    """Halo 2.0.2 round D (brief item 2): `approval_request` -> a live
    `ApprovalCard`, queued through the SAME PendingDock every other
    pending card already uses -- `app.controller.answer_approval` ->
    `Session.resolve_approval` unblocks whichever waiter is actually
    parked for `request_id` (the top session's own, or a deeply-nested
    org position's, both share the SAME dict -- see `agent/subagent.py`'s
    `_build_child_session`)."""
    request_id = data.get("id", "")
    position = data.get("position") or "?"

    def on_decide(decision: dict) -> None:
        if _answered_elsewhere(app, card):
            return
        ok = app.controller.answer_approval(request_id, decision)
        _card_answered(app, card, ok, "approval", decision)

    if position == "preflight":  # Halo 3.3.5.0 R4: compact (Enter) / a bigger-window model / send anyway
        from halo_harness.tui.widgets.preflight_card import PreflightCard
        card = PreflightCard(request_id=request_id, text=data.get("text", ""), switch_to=data.get("switch_to"),
                             on_decide=on_decide)
        await app.enqueue_pending_card(card, marker_text="⏸ the prompt is larger than the window, see below")
        return
    if position == "eyes":  # Halo 3.3.6.0 R6: the visual lane (Enter) / a description / the text without it
        from halo_harness.tui.widgets.eyes_card import EyesCard
        card = EyesCard(request_id=request_id, text=data.get("text", ""), choices=data.get("choices") or [],
                        on_decide=on_decide)
        await app.enqueue_pending_card(card, marker_text="⏸ the model cannot see the image, see below")
        return
    card = ApprovalCard(request_id=request_id, position=position, text=data.get("text", ""),
                         is_error=bool(data.get("is_error")), on_decide=on_decide)
    await app.enqueue_pending_card(card, marker_text=f"⏸ approval needed for {position}, see below")


def _format_todos(data: dict) -> str:
    todos = data.get("todos") if isinstance(data.get("todos"), list) else []
    glyphs = {"completed": "✓", "in_progress": "◐", "pending": "○"}
    lines = ["Todos:"]
    for t in todos:
        status = t.get("status", "pending") if isinstance(t, dict) else "pending"
        text = t.get("content", str(t)) if isinstance(t, dict) else str(t)
        lines.append(f"  {glyphs.get(status, '?')} {text}")
    return "\n".join(lines)


async def _apply_replay(app, messages: list) -> None:
    for m in messages:
        role, text = m.get("role"), m.get("text", "")
        if not text:
            continue
        if role == "user":
            await app.transcript.add_user(text)
        else:
            await app.transcript.add_note(text, kind="replay")


async def apply_event(app, event) -> None:
    """review finding 5: NOTHING isolated exceptions here although a
    handler can raise on perfectly reachable input (a repair-rejected
    tool_use's raw None/int/list args reaching DiffView, a Claude-Code-
    shaped question, ...) -- one bad event used to kill the whole TUI,
    typically leaving a running Bash child orphaned. A failure here
    becomes an error note + a notify, never a crash."""
    try:
        await _apply_event_inner(app, event)
    except Exception as e:
        log.exception("apply_event failed for kind=%r", getattr(event, "kind", None))
        try:
            await app.transcript.add_note(f"✗ UI error handling {event.kind!r}: {type(e).__name__}: {e}", kind="error")
        except Exception:
            pass
        try:
            app.notify(f"UI error: {type(e).__name__}: {e}", severity="error", title="Internal error")
        except Exception:
            pass


async def _apply_event_inner(app, event) -> None:
    kind, data, turn = event.kind, event.data, event.turn
    agent_id = event.agent_id
    if kind == "user_message":
        text = data.get("text", "")
        # 2.0.7 round 0 (rolo's live report, 2026-10-07 night): a steer's
        # apply-time `user_message` is the SECOND rendering of text the
        # user already saw at SUBMIT time -- steer_queued below renders
        # the real bubble the instant Enter is hit, because "moments
        # later" (the old U5 assumption) is broken by minute-long tool
        # calls (a sub-agent or a long Bash parks the turn between safe
        # points, and the user stares at their own typed words being
        # nowhere in the transcript). Suppress the duplicate here and
        # take the text out of the pending list; a genuinely identical
        # LATER message (typed after this one applied) renders normally.
        pending = getattr(app, "_pending_steer_note_texts", None)
        if pending and text in pending:
            pending.remove(text)
            return
        await app.transcript.add_user(text)
        if agent_id is None:  # 3.6.0.2 P2: a turn from Studio brings the transcript down to its row, as Enter does
            _to_latest(app)
    elif kind == "message_start":
        app.transcript.begin_message(turn, agent_id=agent_id)
        # H9 whole-tree review finding 11: a child's own `message_start`
        # must never touch the MAIN status bar (verified: a child's status
        # set it to the child's model/cost, and to idle while the parent
        # was still running) -- only the main session's own events
        # (agent_id is None) ever do.
        if agent_id is None:
            app.status_bar.apply_status({"phase": "thinking"})
            # A turn the remote bridge (or a card) started never went
            # through `_submit_prompt`: Esc must still interrupt it
            # (review 3 item 144); `on_turn_done` clears this.
            app._turn_running = True
    elif kind == "text_delta":
        text = data.get("text", "")
        await app.transcript.append_text(turn, data.get("index", 0), text, agent_id=agent_id)
        # A3: the status bar's own received-token counter -- never for a
        # child's delta (finding 11's own "never touch the MAIN status bar"
        # rule, unchanged by this brief).
        #
        # W2c (live-capture polish): `set_phase_word` BEFORE `add_received_
        # chars`, never after -- a word CHANGE resets the char counter, so
        # reversing this order would add this delta's own chars and then
        # immediately zero them back out. This mirrors `append_text` just
        # above's own direct `enter_writing()` call on the transcript's
        # phase line, for the SAME reason: `agent/loop.py`'s own
        # `chunk_started` latch fires the "phase"/first_token event ONCE
        # per call, for whichever kind (reasoning/tool/text) streams first
        # -- a model that reasons before writing never gets a SECOND phase
        # event for the reasoning -> text transition, so the cluster used to
        # stay stuck on "thinking" while the phase line (driven straight off
        # content arrival, not off that one-shot event) had already moved on
        # to "Writing". Reacting to the SAME delta here closes that gap:
        # same event, same drain tick, one source for both widgets' words.
        if agent_id is None:
            app.status_bar.set_phase_word("writing")
            app.status_bar.add_received_chars(len(text))
        else:
            # W3b (item 10): the SAME one-shot chunk_started latch gap
            # this file's own W2c comment above describes for the main
            # status bar applies identically to a child's own SubAgentCard
            # -- its phase word used to be driven ONLY by the `phase`/
            # first_token event (below), so a child that reasons then
            # writes within one call never got a second phase event for
            # the transition and stayed stuck on "thinking" while its card
            # kept streaming real text. Reacting to the same text_delta
            # here closes that gap for children exactly as it already does
            # for the main session.
            card = app.transcript.subagent_cards.get(agent_id)
            if card is not None:
                card.set_phase_word("writing")
    elif kind == "thinking_delta":
        text = data.get("text", "")
        await app.transcript.append_thinking(turn, data.get("index", 0), text, agent_id=agent_id)
        if agent_id is None:
            app.status_bar.set_phase_word("thinking")
            app.status_bar.add_received_chars(len(text))
        else:
            card = app.transcript.subagent_cards.get(agent_id)
            if card is not None:
                card.set_phase_word("thinking")
    elif kind == "tool_use_ready":
        await _mount_tool_card(app, data)
        # A3/A5: "tool <Name> <Ns>" on the main status bar, or the running
        # count on the sub-agent's own card -- never both for one event.
        if agent_id is None:
            app.status_bar.set_phase_word("tool")
            app.status_bar.set_tool_name(data.get("name"))
            # 2.0.6 round 1 (liveness): the live phase line names what the
            # turn is now waiting on -- this tool, not the model stream.
            app.transcript.phase_wait_target(turn, f"tool: {data.get('name', '?')}")
        else:
            card = app.transcript.subagent_cards.get(agent_id)
            if card is not None:
                card.note_tool_call()
    elif kind == "tool_progress":
        card = app.transcript.tool_cards.get(data.get("id"))
        if card is not None:
            card.append_progress(data.get("text", ""))
    elif kind == "tool_result":
        card = app.transcript.tool_cards.get(data.get("id"))
        if card is not None:
            # H13 Part B: `images` (present only for a real image tool
            # result -- Read of an image, a Playwright/Chrome screenshot,
            # an MCP image block) lets the card attempt an inline render
            # instead of just the plain caption text; a card that never
            # gets this kwarg (every non-image result) behaves exactly as
            # before.
            if (data.get("policy") or {}).get("line"):  # 3.3.10.0 R2: `policy: deny -- fence: outside the project`
                card.header = f"{card.header}  {data['policy']['line']}"
            if agent_id is None and getattr(card, "tool_name", "") == "Builder":  # 3.6.0.5 C15: ready now / waits
                ready = [ln.strip() for ln in str(data.get("content") or data.get("summary") or "").split("\n")
                         if ln.lstrip().startswith(READY_FIRST_WORDS)]
                card.header = card.header + "".join("\n  " + ln for ln in ready)
            card.set_result(ok=bool(data.get("ok")), summary=data.get("summary", ""), content=data.get("content"),
                             images=data.get("images"))
        if agent_id is None:
            # 2.0.6 round 1: the tool round is over -- back to waiting on
            # the model stream's own labels.
            app.transcript.phase_wait_target(turn, None)
        _maybe_record_shadow_step(app, data.get("id"), bool(data.get("ok")), data.get("bash_shadow_before"), turn=turn)
    elif kind == "permission_request":
        # H5c finding 8: a FOREGROUND sub-agent's own "ask" (when its
        # parent session is interactive) is now a LIVE, answerable card
        # too, agent-tagged -- never an informational "already denied"
        # note. A BACKGROUND sub-agent's ask (or any ask in print mode)
        # never reaches here at all: `agent/loop.py`'s own
        # `_subagent_live_asks` gate resolves those immediately instead
        # of ever yielding this event.
        await _show_permission_card(app, data, agent_id=event.agent_id)
    elif kind == "question":
        # W4a: a sub-agent's own AskUserQuestion is now live/answerable too
        # (see agent/loop.py's own widened gate) -- tagged with its agent
        # name exactly like a sub-agent's permission card already is.
        await _show_question_card(app, data, agent_id=agent_id)
    elif kind == "plan_review":
        # ExitPlanMode is NOT widened the same way (W4a scope note): `Session.
        # resolve_plan`/`_pending_plan_id` are single-slot by design (one
        # plan review at a time, no request_id) -- safely routing a CHILD's
        # own review through it needs a bigger change than this round's
        # "wire the existing queue" scope; `agent_id` is always None here
        # today (a child never reaches this event while non-interactive).
        await _show_plan_card(app, data, agent_id=agent_id)
    elif kind == "approval_request":
        # Halo 2.0.2 round D (brief item 2): unlike plan_review, this one
        # IS widened to any depth already (`_approval_waiters` is shared
        # the same way `_permission_waiters`/`_question_waiters` are) --
        # `agent_id` here is whichever position's own result is pending,
        # same tagging every other child event already carries.
        await _show_approval_card(app, data, agent_id=agent_id)
    elif kind == "todos":
        await app.transcript.add_note(_format_todos(data), kind="todos")
    elif kind == "status":
        # H9 whole-tree review finding 11: a sub-agent Session's OWN
        # `turn()` yields the exact same "status" events the main session
        # does (same `events.status(...)` call sites in agent/loop.py) --
        # tagged with its `agent_id` like every other child event, but
        # never meant for the MAIN status bar (verified: a child's status
        # briefly showed the child's own model and a cost that dropped
        # from the parent's real running total).
        if agent_id is None:
            status_data = data
            # Halo 2.0.1 W2b (liveness-tips-brief Part C): "the status-bar
            # effort chip shows the SENT value" for EVERY status event, not
            # only the ones `/effort` itself pushes -- re-derives the same
            # "requested (sent as X on this route)" text `tui/slash.py`'s
            # own `_effort_status_text` already computes for `/effort`'s
            # card/confirmation, from the live session, so a route
            # configured via `--effort medium` at launch (never touching
            # `/effort` interactively at all) shows the clamp too.
            if data.get("effort") is not None:
                from halo_harness.tui.slash import _effort_status_text
                enriched = _effort_status_text(getattr(app.controller, "session", None))
                if enriched is not None:
                    status_data = {**data, "effort": enriched}
            app.status_bar.apply_status(status_data)
    elif kind == "remote_attached":
        # Halo 2.0.9 round 4: the Signal bridge attached / detached a phone
        # (control-socket `note`); the status bar's `remote` chip follows.
        if agent_id is None:
            app.status_bar.set_remote_attached(data.get("count") or 0)
    elif kind == "governor":
        # Halo 2.0.5 round 4: the Governor's telemetry (throttle/recover/
        # waiting) forwarded from providers/http.py's choke point through
        # the session's event sink -- drives the status bar's
        # "gov 4.0 rps / cooldown 12 s" segment. A recovered/healthy
        # bucket (rate back at ceiling) clears the segment.
        if agent_id is None:
            rate = data.get("rate")
            ceiling = data.get("rate_ceiling")
            cooldown = data.get("cooldown_remaining") or 0.0
            if rate is not None and ceiling is not None and rate < ceiling:
                app.status_bar.set_gov_state((rate, ceiling, cooldown))
            elif data.get("event") != "waiting":
                # a `waiting` event (queue position / live cooldown while
                # parked in acquire) only ever updates the segment; it is
                # never the "bucket healthy again" signal that clears it.
                app.status_bar.set_gov_state(None)
    elif kind == "governor_state_unpersisted":
        # 2.0.5 round 4: the Governor's shared state stopped persisting --
        # rate limiting fell back to per-process, which is not shared
        # across sessions. A transcript line (not a toast): the condition
        # persists, a toast would not.
        if agent_id is None:
            await app.transcript.add_note(
                f"Governor: state not persisting ({data.get('reason')}) -- "
                "rate limiting is per-process only, not shared across sessions.",
                kind="error")
    elif kind == "message_end":
        if agent_id is None:
            # 1.0.1 hotfix 14: pass the raw context_tokens/context_limit and
            # token totals straight through (message_end already carries
            # them -- see events.message_end) instead of only cost_usd plus
            # the derived context_pct -- apply_status needs the raw numbers
            # itself now, to show "ctx 12k/1M 1%" or fall back to "in 12k
            # out 3k" when cost_usd is None.
            #
            # Halo 2.0.1 W2b: no "phase": "idle" here any more -- a message_
            # end mid-turn (a tool-calling step, stop_reason="tool_use") is
            # NOT the turn ending, and the old unconditional idle flash was
            # exactly the kind of misleading non-liveness signal A1/A3 are
            # about (the status bar briefly going blank while the turn was
            # still very much running, between steps). `phase(state=
            # "waiting_for_model")` (below) now fills that gap with a real
            # "waiting" word instead; `turn_done`'s own `go_idle()` is the
            # ONLY place idle is ever set from here on.
            app.status_bar.apply_status({
                "cost_usd": data.get("cost_usd"), "cost_complete": data.get("cost_complete"),
                "context_tokens": data.get("context_tokens"), "context_limit": data.get("context_limit"),
                "total_input_tokens": data.get("total_input_tokens"),
                "total_output_tokens": data.get("total_output_tokens"),
                # C-2 finding 9: message_end has carried saved_usd since
                # round 5e (events.message_end's own docstring), but
                # nothing here ever forwarded it -- the chip's own setter
                # (`StatusBar.set_saved_usd`) had no caller at all, so
                # "saved $x" could never appear from a real turn, only
                # from a test calling `apply_status` directly.
                "saved_usd": data.get("saved_usd"),
            })
        # A1: "collapses to a Thought-for summary ... or is removed when
        # there was none" -- resolved BEFORE finish_open_streams below
        # (which only pops bookkeeping/harvests plain-text, never touches
        # the DOM) so the two never race over the same widget.
        await app.transcript.finish_phase_line(turn, agent_id=agent_id)
        await app.transcript.finish_open_streams(agent_id=agent_id)
    elif kind == "error" and data.get("err_type") == "inline_shell_denied":
        # 3.6.0.12 BS: a denied `!` line (`Controller.run_bang`): today's one error note, word for word, no toast
        await app.transcript.add_note(data.get("message", ""), kind="error")
    elif kind == "error":
        message = data.get("message", "")
        if not agent_id and data.get("err_type") == "not_configured":  # no default model: say so, not "OpenRouter"
            from halo_harness.controller import no_default_model_hint
            message = no_default_model_hint(getattr(app.controller, "session", None)) or message
        prefix = f"[sub-agent {agent_id}] " if agent_id else ""
        await app.transcript.add_note(f"✗ Error: {prefix}{message}", kind="error")
        app.notify(f"{prefix}{message}", severity="error", title="Error")
    elif kind == "turn_done":
        # finding 11: a child's own turn_done must never drive the MAIN
        # session's own idle/auto-title bookkeeping (verified: a child's
        # turn_done called app.on_turn_done, which showed "Interrupted."
        # and fired the auto-title logic even while the parent's own turn
        # was still running) -- its OWN open streams still get closed
        # either way, via the agent_id-scoped finish_open_streams below.
        if agent_id is None:
            # A3: "After turn_done the cluster returns to idle" -- also
            # resets the received-token counter/running tool name, so
            # neither can ever carry a stale reading into the next turn.
            app.status_bar.go_idle()
        # finding 7 (W6a): a call that ends in an error or an Esc yields
        # `turn_done` with no `message_end` first (the ONLY other place
        # that used to finalize a phase line), so its line stayed live and
        # kept ticking after the turn had already ended.
        await app.transcript.finish_all_phase_lines(agent_id=agent_id)
        await app.transcript.finish_open_streams(agent_id=agent_id)
        if agent_id is None:
            app.on_turn_done(data.get("reason", "end_turn"))
    elif kind == "phase":
        # Halo 2.0.1 W2b (liveness-tips-brief Part A1/A3/A5): drives the
        # transcript's own live phase line (every state, main session or a
        # sub-agent's own call alike -- `agent_id` threaded straight
        # through) and, separately, whichever COMPACT live summary this
        # call belongs to -- the main status bar for `agent_id is None`,
        # that sub-agent's own `SubAgentCard` otherwise. See `_phase_word_
        # for`'s own docstring for the one (state, kind) -> word mapping
        # both summaries share.
        state = data.get("state")
        word = _phase_word_for(state, data.get("kind"))
        card = None if agent_id is None else app.transcript.subagent_cards.get(agent_id)
        if state == "request_sent":
            if agent_id is None:
                app.status_bar.start_phase_clock(word or "thinking")
            elif card is not None and word:
                card.set_phase_word(word)
            await app.transcript.begin_phase_line(turn, agent_id=agent_id, model_label=data.get("model"))
        elif state == "headers":
            app.transcript.phase_headers(turn, agent_id=agent_id, ttfb_ms=data.get("ttfb_ms"))
        elif state == "first_token":
            if word:
                if agent_id is None:
                    app.status_bar.set_phase_word(word)
                elif card is not None:
                    card.set_phase_word(word)
            app.transcript.phase_first_token(turn, agent_id=agent_id, kind=data.get("kind"))
        elif state == "waiting_for_model":
            if agent_id is None:
                app.status_bar.start_phase_clock("waiting")
            elif card is not None:
                card.set_phase_word("waiting")
            await app.transcript.begin_waiting_line(turn, agent_id=agent_id)
    elif kind == "turn_marker":
        # Halo 3.2.2.0 R4: the line a turn ends with (`◼ done · 42 s · 3 tools`, `◼ waiting on you: ...`, `◼ stopped`)
        # and the loop's `↳` notes. One muted line, main session only; a card's own mid-turn "waiting" marker is
        # skipped (its `⏸ ..., see below` line already sits there). 3.4.1.3: `background` (agent/bg_pickup.py), work
        # that finished while idle, is on the status bar too.
        if agent_id is None and data.get("state") == "model-check":  # 3.3.5.0 R0b (d): the line and the offer
            from halo_harness.tui.lane_offer_flow import show as show_lane_offer
            await show_lane_offer(app, data)
        elif agent_id is None and not data.get("mid_turn"):
            await app.transcript.add_note(data.get("text", ""), kind="marker")
            if data.get("state") == "background" and not data.get("started"):
                app.status_bar.set_notice(data.get("text", ""), 120.0)
            elif data.get("state") in ("loading", "loaded"):  # 3.6.0.0 R8: a local model loading, then how long
                app.status_bar.set_notice(str(data.get("text", "")).lstrip("↳ "), 120.0 if data["state"] == "loading"
                                          else 15.0)
    elif kind == "steer_restart":
        # GLM-brief.md item 3 / W2-plan item 2: the in-flight call was
        # silently aborted (no chunk had arrived yet) and is being resent
        # with the steer appended -- nothing was lost. Mirrors print mode's
        # own `--verbose` one-liner (output.py); shown unconditionally here
        # (never gated on verbose) since the TUI already shows every other
        # steer as a transcript note (steer_queued's own "↳ steering…").
        await app.transcript.add_note("↳ steering (restarting the model call)", kind="steer")
    elif kind == "subagent_start":
        # U5 scope C / H6: `agent/subagent.py` tags THIS event's own
        # top-level `agent_id` with the CHILD's id (`start_ev.agent_id =
        # agent_id`, the same field every other event of that child's own
        # run carries) -- `agent_id` (extracted at the top of this
        # function) is therefore already the right routing key; `data`'s
        # OWN "agent_id" is read only as a defensive fallback (an older/
        # incomplete event shape that set the data field but not the
        # top-level one). Tracked in `subagent_marks` for child-session
        # navigation either way.
        #
        # Halo 2.0.1 W2b (Part A5): a LIVE `SubAgentCard` in place of the
        # old plain note when a child id IS known -- "agent <name> ·
        # <phase> <Ns> · <N> tools", updated from that child's own `phase`/
        # `tool_use_ready` events (the `elif kind == "phase"`/`tool_use_
        # ready` branches above, matched by this SAME agent_id) and frozen
        # on `subagent_end` below.
        name = data.get("name", "?")
        # Finding 6: `data["agent_id"]` is set ONCE, directly, by whoever
        # built this exact subagent_start event -- never mutated again,
        # unlike the top-level `agent_id` field, which (pre-fix) a
        # deeper-nested ancestor's own `_tag()` could overwrite as the
        # event bubbled up through more than one hop (a VP's own start_ev,
        # tagged with the VP's real id, got re-tagged with the CEO's id
        # one level up). Preferred first now, with the top-level field
        # only as a defensive fallback for an older/incomplete event shape.
        child_agent_id = data.get("agent_id") or agent_id
        # Halo 2.0.2 round 3 (brief C): "the status bar shows `agents N`
        # (running count) when N > 0" -- incremented on every genuine
        # start (a QUEUED fan-out job, below, is deliberately NOT a
        # "running" agent yet, so it never touches this counter).
        app._agents_running_count = getattr(app, "_agents_running_count", 0) + 1
        app.status_bar.set_agents_running(app._agents_running_count)
        # 2.0.6 round 1 (liveness): the MAIN phase line names the
        # sub-agent round while it runs. A DIRECT child's start event is
        # built in the main loop, so its `turn` is the main line's key;
        # a NESTED child's start carries that child's own turn, the
        # (None, turn) lookup misses, and the direct child's name stays
        # -- exactly the right display for free. (A child's own tool
        # rounds are that child's card's business, never this line's.)
        app.transcript.phase_wait_target(turn, f"agent: {name}")
        if child_agent_id:
            # Halo 2.0.2 round C: "the status bar keeps a live signal ...
            # the oldest one's elapsed time" -- `BridgeApp._tick_
            # background_activity` (the once-a-second heartbeat tick, the
            # only thing guaranteed to keep running while the main turn
            # is idle) reads this dict's own values; popped on
            # subagent_end below.
            if not hasattr(app, "_agents_started_at"):
                app._agents_started_at = {}
            app._agents_started_at[child_agent_id] = event.ts
            from halo_harness.tui.widgets.cards import SubAgentCard
            card = SubAgentCard(agent_id=child_agent_id, name=name)
            await app.transcript.mount_subagent_card(card)
        else:
            widget = await app.transcript.add_note(f"→ sub-agent: {name}", kind="subagent")
            app.transcript.subagent_marks.append(widget)
    elif kind == "subagent_end":
        app._agents_running_count = max(0, getattr(app, "_agents_running_count", 0) - 1)
        app.status_bar.set_agents_running(app._agents_running_count)
        if app._agents_running_count == 0:
            # 2.0.6 round 1: the last sub-agent round handed back -- the
            # main phase line returns to the model-stream labels (the
            # same turn-keying as subagent_start above: a nested child's
            # own-turn lookup misses this line and is a no-op).
            app.transcript.phase_wait_target(turn, None)
        child_agent_id = data.get("agent_id") or agent_id  # finding 6, see subagent_start's own comment above
        if child_agent_id:
            getattr(app, "_agents_started_at", {}).pop(child_agent_id, None)
        card = app.transcript.subagent_cards.pop(child_agent_id, None) if child_agent_id else None
        if card is not None:
            card.finish()
        # Halo 2.0.2 round C: "its completion as a system note with a
        # one-line result summary and a pointer to /tasks" -- `result_
        # preview` (agent/subagent.py's `_bg_run`, set just before this
        # event fires) is only ever present for a BACKGROUND child; a
        # foreground one's result is already visible inline (its own
        # text/thinking blocks, rendered live right above this note), so
        # this stays the plain "finished: NAME" note for that case.
        preview = data.get("result_preview")
        suffix = f" -- {preview} (see /tasks)" if preview else ""
        record = data.get("record")  # 3.6.0.37 P5: Halo's record of the helper, the note's second line
        suffix += f"\n  {record}" if isinstance(record, str) and record else ""
        widget = await app.transcript.add_note(f"← sub-agent finished: {data.get('name', '?')}{suffix}",
                                                 kind="subagent")
        app.transcript.subagent_marks.append(widget)
    elif kind == "subagent_progress":
        # Halo 2.0.2 round C: a BACKGROUND child's own phase/tool-call
        # signal (agent/subagent.py's `_bg_run`) -- narrower than the
        # `phase`/`tool_use_ready` handlers above on purpose, see events.
        # subagent_progress's own docstring; touches only this one card.
        child_agent_id = data.get("agent_id") or agent_id
        card = app.transcript.subagent_cards.get(child_agent_id) if child_agent_id else None
        if card is not None:
            word = data.get("phase_word")
            if word:
                card.set_phase_word(word)
            if data.get("tool_call"):
                card.note_tool_call()
    elif kind == "subagent_queued":
        # Halo 2.0.2 round 3 (brief C): a `count`/`batch` fan-out job
        # waiting for a concurrency-pool slot -- `/tasks` (tui/dialogs/
        # tasks.py) is the real place to see these; this note is just a
        # breadcrumb in the main transcript so "why hasn't my 5th agent
        # started yet" has an answer without opening the panel.
        widget = await app.transcript.add_note(f"… sub-agent queued: {data.get('name', '?')}", kind="subagent")
        app.transcript.subagent_marks.append(widget)
    elif kind == "replay":
        if data.get("switched"):  # a live /resume or Ctrl+P switch: show only the resumed session
            await app.transcript.clear_view()
        await _apply_replay(app, data.get("messages") or [])
    elif kind == "notification":
        app.notify(data.get("text", ""), severity=_SEVERITY.get(data.get("level"), "information"))
    elif kind == "voice":  # 3.3.9.0 R2: the voice loop's mic chip, partial transcript, prompt echo, latency line
        from halo_harness.tui.voice_view import apply as _voice
        await _voice(app, data)
    elif kind == "ask_answered":
        # 3.6.0.2 P5 (P4 is out): answered over the control socket -- the card's marker reads the one muted line;
        # no card closes, none comes forward, the focus stays (his own next act closes it)
        if data.get("where") in ("studio", "remote"):
            from halo_harness import events as _events
            app.mark_answered_elsewhere(data.get("request_id", ""),
                                        _events.answered_line(data["where"], data.get("label", "")))
    elif kind == "system_note":
        # W5b: an async, out-of-band transcript line (background connector
        # discovery finishing is the first user) -- a real transcript note,
        # never a toast, and never logged/sent to the model.
        await app.transcript.add_note(data.get("text", ""), kind="note")
        if callable(getattr(app, "_refresh_tip_placeholder", None)):  # 3.3.11.0 R1: a Studio turn queued or started
            app._refresh_tip_placeholder()
    elif kind == "status_notice":
        # 2.0.7 round 0b (rolo: notices must stop impersonating the user):
        # a pending background job / sub-agent completion, delivered at the
        # start of this turn. Renders as a STATUS note -- never a user
        # bubble (`add_user`), which is exactly what the old user_message
        # delivery did and why the transcript looked like the owner typed
        # the status blob. The model-facing framed copy rides in the log's
        # `status_notice` snapshot, not through this event.
        await app.transcript.add_note(data.get("text", ""), kind="status")
    elif kind == "steer_queued":
        # 2.0.7 round 0 (rolo's live report, 2026-10-07 night): the steer's
        # TEXT now renders IMMEDIATELY, as a real user bubble, right here
        # at submit time -- the old "↳ steering…" with no text assumed the
        # apply-time `user_message` bubble would follow "moments later",
        # but a turn parked inside a minute-long tool call (a sub-agent
        # over OpenRouter, a long Bash) leaves the user staring at a
        # transcript that swallowed their words. The apply-time bubble is
        # suppressed in the `user_message` branch above (deduped by text
        # against this same pending list); the note below keeps the
        # "this is steering the running turn, not a new one" affordance.
        #
        # H5c finding 19: this event genuinely fires TWICE for one logical
        # steer -- once immediately at submit time (`Controller.submit`,
        # for instant feedback the moment the turn reaches a safe point
        # to actually apply it -- which can be much later) and once again
        # from the session's OWN turn-event stream when it actually
        # applies (kept there too: a bare `Session`/print-mode caller with
        # no Controller at all has no OTHER path to ever see this event,
        # and print mode's own documented contract promises it). Rather
        # than dropping the event at its source (breaking that other
        # path), the note is deduplicated HERE, by text, against a steer
        # still awaiting its matching `steer_applied` -- a SECOND, GENUINELY
        # DIFFERENT steer queued before the first applies still gets its
        # own note.
        pending = app._pending_steer_note_texts if hasattr(app, "_pending_steer_note_texts") else None
        if pending is None:
            pending = app._pending_steer_note_texts = []
        text = data.get("text")
        if text in pending:
            pass  # the same steer's own second (apply-time) emission
        else:
            pending.append(text)
            await app.transcript.add_user(text)
            await app.transcript.add_note("↳ steering the running turn…", kind="steer")
            _to_latest(app)  # 3.6.0.2 P2: a steer from Studio comes down to its row, as Enter does
    elif kind == "steer_applied":
        pending = getattr(app, "_pending_steer_note_texts", None)
        text = data.get("text")
        if pending and text in pending:
            pending.remove(text)
        if agent_id is None:  # 3.3.5.0: a steer forwarded into a child moves that child's lane, never the main bar
            app.status_bar.apply_status({"phase": "thinking"})
    elif kind == "compaction":
        # U5 must-do: no handler existed at all before -- a "Compacting…"
        # indicator never appeared and a failure was invisible.
        # 3.3.5.0 status-leak fix: a child's own compaction (tagged with its
        # agent_id) keeps its note but never sets the MAIN bar's phase --
        # finding 11's rule, which this kind had missed.
        phase = data.get("phase")
        main = agent_id is None
        if phase == "start":
            if main:
                app.status_bar.apply_status({"phase": "compacting"})
            await app.transcript.add_note("⧗ Compacting the conversation…", kind="compaction")
        elif phase == "retry":
            missing = ", ".join(data.get("headings_missing") or [])
            await app.transcript.add_note(f"⧗ Compaction retrying (incomplete: {missing})", kind="compaction")
        elif phase == "done":
            before, after = data.get("tokens_before"), data.get("tokens_after")
            saved = f", freed ~{before - after} tokens" if isinstance(before, int) and isinstance(after, int) else ""
            await app.transcript.add_note(f"✓ Compacted the conversation (~{before} -> ~{after} tokens{saved})",
                                           kind="compaction")
            if main:
                app.status_bar.apply_status({"phase": "idle"})
        elif phase == "failed":
            reason = data.get("reason") or "see logs"
            await app.transcript.add_note(f"✗ Compaction failed: {reason} (the conversation is unchanged)",
                                           kind="error")
            if main:
                app.status_bar.apply_status({"phase": "idle"})
        elif phase == "skipped":
            # H5b finding 3: an auto-compaction the loop deliberately chose
            # NOT to attempt (still over the trigger right after the
            # previous one already ran) is not a failure -- nothing was
            # tried and nothing went wrong; a plain note, not the error
            # styling "failed" gets.
            reason = data.get("reason") or "not enough new room since the last compaction"
            await app.transcript.add_note(f"⧗ Compaction skipped: {reason}", kind="compaction")
            if main:
                app.status_bar.apply_status({"phase": "idle"})
