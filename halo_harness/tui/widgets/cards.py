"""halo_harness.tui.widgets.cards -- inline prompt cards (D-TUI scope D):
`ToolCard`, `PermissionCard`, `QuestionCard`, `PlanCard`, plus the small
`PagerScreen` modal `o` opens from a focused `ToolCard`. Every card is
`can_focus=True` and owns its own `BINDINGS` -- `app.py` gives it focus when
he is not typing (3.6.0.2 P5: tui/card_focus.py), which makes its number-key/letter shortcuts
win over PromptInput (a focused `TextArea` would otherwise swallow every
printable key itself). A card that needs free-text follow-up ("tell Claude
what to do differently", "Other...", plan feedback) never grows its own
text widget -- it asks the App to temporarily re-focus PromptInput and
deliver the next Enter-submit back to it (`app.borrow_input(card)`).
"""

from __future__ import annotations

import json
import time
from typing import Callable, Optional

from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import OptionList

from halo_harness.tui.widgets.inplace import update_in_place
from halo_harness.tui.widgets.input_sanitize import SafeStatic, display_safe

STATUS_GLYPHS = {"running": "●", "ok": "✓", "error": "✗", "skipped": "⊘"}


class PagerScreen(ModalScreen):
    """A full-screen scrollable view of one tool call's complete,
    untruncated output (`o` on a focused ToolCard). W4c item 2: `y` copies
    that same full content without closing the pager, so it can still be
    checked against the clipboard afterward."""

    BINDINGS = [
        Binding("escape,q,o", "dismiss_pager", "Close", show=False),
        Binding("y", "copy_pager", "Copy", show=False),
    ]
    DEFAULT_CSS = """
    PagerScreen { align: center middle; }
    PagerScreen > Static { width: 90%; height: 90%; border: round $primary; padding: 1 2;
        background: $surface; overflow-y: auto; }
    """

    def __init__(self, title: str, body: str) -> None:
        super().__init__()
        self._title = title
        self._body = body

    def compose(self):
        yield SafeStatic(f"{self._title}\n\n{self._body}", markup=False)

    def action_dismiss_pager(self) -> None:
        self.dismiss()

    def copy_text(self) -> str:
        return f"{self._title}\n\n{self._body}"

    def action_copy_pager(self) -> None:
        from halo_harness.tui.clipboard import clean_copy_text
        self.app.perform_copy(clean_copy_text(self.copy_text()), label="tool output")


def _truncate_lines(text: str, n: int) -> "tuple[str, int]":
    lines = text.splitlines() or [""]
    if len(lines) <= n:
        return text, 0
    return "\n".join(lines[:n]), len(lines) - n


class ToolCard(SafeStatic, can_focus=True):
    """Keyed by `tool_use_id`. `header` is already the fully-formed one-line
    summary (`"⏺ Bash(git status -sb)"` -- app.py builds it via the
    tool registry's own `summary()`/`permission_content()` so this widget
    never needs a registry reference itself).

    Halo 2.0.1 W2b (liveness-tips-brief Part A4): a RUNNING card's header
    also carries its own elapsed seconds (`⏺ Bash(pytest -q) · 12 s`),
    ticking every drain tick (`tick()`, called from `Transcript.
    tick_tool_cards`/`BridgeApp._drain` for every still-running card) the
    same way the transcript's own phase line does -- Grep/Glob/WebFetch/
    MCP/Agent calls get at least this counter even though only Bash
    streams `tool_progress` lines of its own."""

    FOCUS_ON_CLICK = False  # 3.6.0.6 C: a click or drag leaves the keys in the chat box; Tab still reaches it
    BINDINGS = [
        Binding("o", "open_pager", "Pager", show=False),
        Binding("y", "copy_card", "Copy", show=False),
    ]

    def __init__(self, *, tool_use_id: str, header: str) -> None:
        super().__init__("", markup=False, classes="tool-card tool-running")
        self.tool_use_id = tool_use_id
        self.header = header
        self.body_text = ""
        self.status = "running"
        self.expanded = False
        self.started_at = time.monotonic()
        self._last_rendered: Optional[str] = None
        self._refresh()

    def tick(self) -> None:
        """A no-op render-wise unless the displayed elapsed seconds
        actually changed (`_refresh`'s own `_last_rendered` cache) --
        cheap to call unconditionally every drain tick."""
        if self.status == "running":
            self._refresh()

    def append_progress(self, chunk: str) -> None:
        self.body_text += chunk
        self._refresh()

    def set_result(self, *, ok: bool, summary: str, content: Optional[str] = None,
                    images: Optional[list] = None, render_mode: Optional[str] = None,
                    protocol: Optional[str] = None, write_fn: Optional[Callable] = None) -> None:
        # review finding 15: prefer the fuller `content` (still capped
        # upstream, never the raw uncapped tool output) over the 200-char
        # `summary` for the card's OWN body/pager text -- the old
        # unconditional `self.body_text = summary` is what made Ctrl+O
        # ("complete, untruncated output") never show more than 200 chars.
        self.status = "ok" if ok else "error"
        self.body_text = content if content is not None else summary
        self.remove_class("tool-running")
        self.add_class("tool-ok" if ok else "tool-error")
        self._refresh()
        # H13 Part B ("inline images in the terminal"): the caption text
        # above is ALWAYS set first and is never replaced by this -- an
        # inline render is a best-effort ADDITION on top of it (kitty/sixel
        # draw into the terminal's own graphics layer; the text cells this
        # widget owns are untouched), so a detection miss, an unsupported
        # terminal, or any failure here still leaves the exact same caption
        # a caller that never passes `images` at all would see.
        if images and render_mode is None:
            render_mode = getattr(getattr(self, "app", None), "images_render_mode", "caption")
        if images and protocol is None:
            protocol = getattr(getattr(self, "app", None), "image_protocol", "none")
        if images and render_mode == "inline" and protocol in ("kitty", "sixel"):
            self._try_render_inline(images[0], protocol, write_fn=write_fn)

    def _try_render_inline(self, image: dict, protocol: str, *, write_fn: Optional[Callable] = None) -> None:
        import base64
        from halo_harness.tui import images as image_mod

        data_b64, media_type = image.get("data"), image.get("media_type") or "image/png"
        if not data_b64:
            return
        try:
            raw = base64.b64decode(data_b64, validate=False)
        except Exception:
            return
        raw = image_mod.downscale_for_terminal(raw, media_type)
        seq = image_mod.encode_kitty_apc(raw, cell_cols=48) if protocol == "kitty" else image_mod.encode_sixel(raw)
        if not seq:
            return
        # test hook: a pilot asserts on this without needing a real
        # terminal or a stable Rich/Textual internal write API.
        self._last_inline_sequence = seq
        (write_fn or self._default_inline_writer)(seq)

    def _default_inline_writer(self, seq: str) -> None:
        app = getattr(self, "app", None)
        console = getattr(app, "console", None)
        if console is None or not getattr(console, "is_terminal", False):
            return  # a pilot/print-mode-adjacent run, or output piped -- never write raw escapes there
        self.call_after_refresh(lambda: self._write_positioned(seq))

    def _write_positioned(self, seq: str) -> None:
        # Written to the SAME underlying stream Textual's own driver
        # ultimately writes to (`Console.file`, a stable public Rich API),
        # bracketed in cursor save/move/restore so it lands at this card's
        # own on-screen region without disturbing wherever Textual's next
        # redraw expects the cursor to be. The image lives in the
        # terminal's own graphics layer from here on -- a later scroll/
        # resize can visually strand it (kitty/sixel have no "reflow"
        # concept), an accepted limitation the brief's own caption fallback
        # covers for every terminal that can't do this at all.
        try:
            region = self.region
            out = f"\x1b[s\x1b[{region.y + 1};{region.x + 1}H{seq}\x1b[u"
            self.app.console.file.write(out)
            self.app.console.file.flush()
        except Exception:
            pass

    def set_skipped(self, reason: str) -> None:
        self.status = "skipped"
        self.body_text = reason
        self.remove_class("tool-running")
        self._refresh()

    def set_verbose(self, expanded: bool) -> None:
        self.expanded = expanded
        self._refresh()

    def action_open_pager(self) -> None:
        self.app.push_screen(PagerScreen(self.header, self.body_text or "(no output yet)"))

    def copy_text(self) -> str:
        """W4c item 1/2: the SAME full, untruncated content the `o` pager
        shows (header + complete body, never the 3-line collapsed/expanded
        render `_refresh` builds for the on-screen card) -- what a
        transcript selection touching this card copies, and what `y`
        copies directly without opening the pager at all."""
        return f"{self.header}\n\n{self.body_text or '(no output yet)'}"

    def action_copy_card(self) -> None:
        from halo_harness.tui.clipboard import clean_copy_text
        self.app.perform_copy(clean_copy_text(self.copy_text()), label="tool output")

    def _refresh(self) -> None:
        from halo_harness.model_display import format_elapsed_seconds

        glyph = STATUS_GLYPHS[self.status]
        # A4: a running card's own elapsed seconds, right in the header --
        # replaces the old bare "⋯" spinner (the counter itself is now the
        # liveness signal); a resolved card (ok/error/skipped) shows no
        # elapsed suffix at all, same as before this brief.
        header = (f"{self.header} · {format_elapsed_seconds(time.monotonic() - self.started_at)}"
                  if self.status == "running" else self.header)
        if self.expanded:
            body, extra = self.body_text, 0
        else:
            body, extra = _truncate_lines(self.body_text, 3)
        hint = f"\n  … +{extra} lines (ctrl+o, or o for a pager)" if extra else ""
        indented = "\n".join(f"  {line}" for line in body.splitlines())
        text = f"{header}\n  {glyph}\n{indented}{hint}"
        if text == self._last_rendered:
            return
        self._last_rendered = text
        update_in_place(self, text)


def _summarize_call(name: str, input_data: dict) -> str:
    try:
        body = json.dumps(input_data, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        body = str(input_data)
    return f"{name}({body[:80]})" if len(body) <= 80 else f"{name}({body[:80]}...)"


class SubAgentCard(SafeStatic):
    """Halo 2.0.1 W2b (liveness-tips-brief Part A5): the parent's own live
    summary of ONE running sub-agent -- `"agent reviewer · thinking 9 s ·
    3 tools"` -- mounted (by `tui/dispatch.py`) on `subagent_start` in
    place of the old plain "-> sub-agent: X" note, updated from the
    CHILD's own `phase`/`tool_use_ready` events (every one of them already
    tagged with this card's own `agent_id`, the same tagging every other
    child event carries -- see `Transcript`'s own class docstring),
    finalized (frozen, stops ticking) on `subagent_end`.

    Never focusable -- purely informational, like a SystemNote, never
    stealing focus the way an answerable card correctly does. This is
    IN ADDITION TO the child's own inline text/thinking blocks (which
    already render directly in the transcript, CSS-tagged `*-child`) --
    this card is the at-a-glance summary a reader can check without
    reading the child's full streamed output. `started_at` is set ONCE,
    at construction, and never reset -- "9 s" is how long the WHOLE
    sub-agent invocation has been running, not any one internal call's
    own elapsed (unlike the main session's own per-call phase line)."""

    def __init__(self, *, agent_id: str, name: str) -> None:
        super().__init__("", markup=False, classes="system-note system-note-subagent")
        self.agent_id = agent_id
        # NEVER `self.name` -- Textual's own `Widget.name` is a read-only
        # property (the widget's DOM name), and assigning to it raises
        # "property 'name' ... has no setter" (caught and swallowed by
        # dispatch.py's own apply_event try/except, which is what let this
        # slip through as a silent per-event error note instead of a loud
        # crash the first time around).
        self.agent_name = name
        self.phase_word = "thinking"
        self.tool_count = 0
        self.done = False
        self.started_at = time.monotonic()
        self._last_rendered: Optional[str] = None
        self._refresh()

    def set_phase_word(self, word: str) -> None:
        if not self.done and word != self.phase_word:
            self.phase_word = word
            self._refresh()

    def note_tool_call(self) -> None:
        if not self.done:
            self.tool_count += 1
            self._refresh()

    def finish(self) -> None:
        self.done = True
        self._refresh()

    def tick(self) -> None:
        if not self.done:
            self._refresh()

    def _refresh(self) -> None:
        from halo_harness.model_display import format_elapsed_seconds

        elapsed = format_elapsed_seconds(time.monotonic() - self.started_at)
        word = "done" if self.done else self.phase_word
        text = f"agent {self.agent_name} · {word} {elapsed} · {self.tool_count} tools"
        if text == self._last_rendered:
            return
        self._last_rendered = text
        update_in_place(self, text)


class _AnswerCard(SafeStatic):
    """A card whose keys answer something (allow, approve, accept). Its
    bindings only run while its own screen is the one on top: a dialog
    opened over the base screen keeps every key it is typed (review 3
    item 11; the App also keeps focus off a hidden card)."""

    FOCUS_ON_CLICK = False  # 3.6.0.6 C: a click or drag leaves the keys in the chat box; Tab still reaches it

    def check_action(self, action: str, parameters: tuple) -> "bool | None":
        try:
            if self.screen is not self.app.screen:
                return False
        except Exception:  # not mounted on any screen
            return False
        return super().check_action(action, parameters)


class PermissionCard(_AnswerCard, can_focus=True):
    """`on_decide(decision: dict)` fires exactly once with
    `{"action": "allow"|"deny", "scope": "once"|"session"|"always"|"ask"|None,
    "rule": str|None, "message": str}`. 3.6.0.37 P14: `5` ("Yes, but always
    ask", drawn only with a suggested rule) allows this call once and has
    the App save the rule as an ask rule. `4`/`n`/`escape` doesn't resolve
    immediately -- it asks the App to borrow PromptInput for one line of
    optional feedback first (`resolve_deny_with_message`)."""

    BINDINGS = [
        Binding("1,y", "choose_once", "Yes", show=False),
        Binding("2,a", "choose_session", "Yes, session", show=False),
        Binding("3", "choose_always", "Yes, always", show=False),
        Binding("4,n,escape", "choose_deny", "No", show=False),
        Binding("5", "choose_ask", "Yes, but always ask", show=False),
    ]

    def __init__(self, *, request_id: str, summary: str, reason: str,
                 suggested_rule: Optional[str], on_decide: Callable,
                 on_resolved_externally: Optional[Callable] = None,
                 input_data: Optional[dict] = None) -> None:
        super().__init__("", markup=False, classes="permission-card")
        self.request_id = request_id
        self.summary = summary
        self.reason = reason
        self.suggested_rule = suggested_rule
        # parity gap: PendingDock's own `o` pager used to show only
        # `reason` (a short, one-line rationale), never the full tool
        # call it's actually asking about -- kept here so the pager can
        # render it in full (`input_data=None`, the default, for any
        # caller that predates this -- `_refresh` below never needed it).
        self.input_data = input_data
        self._on_decide = on_decide
        # H15 Part D2.3: for a card resolved OUTSIDE the model loop (the
        # `!cmd` inline-shell ask has no worker thread of its own to wake
        # up when `reevaluate_pending_permission` resolves its slot) --
        # None (every live tool-call card, unchanged) means `resolve_
        # externally` below stays exactly as finding 4 left it: display-
        # only, never re-firing anything.
        self._on_resolved_externally = on_resolved_externally
        self.awaiting_feedback = False
        self.done = False
        # 2.0.1 W3a (PendingDock): the transcript marker's eventual decision
        # line -- None until _finish/resolve_externally sets it.
        self.decision_line: "Optional[str]" = None
        self._refresh()

    def _refresh(self) -> None:
        lines = [f"⚠ Permission needed: {self.summary}"]
        if self.reason:
            lines.append(f"  {self.reason}")
        if self.suggested_rule:
            lines.append(f"  suggested rule: {self.suggested_rule}")
        if self.done:
            pass
        elif self.awaiting_feedback:
            lines.append("  Tell Claude what to do differently, or press Enter to skip.")
        else:
            lines.append("  [1] Yes   [2] Yes, session   [3] Yes, always   [4] No")
            if self.suggested_rule:  # 3.6.0.37 P14: its own line, the five do not fit 80 columns as one
                lines.append("  [5] Yes, but always ask")
        self.update("\n".join(lines))

    def _finish(self, decision: dict) -> None:
        self.done = True
        self.awaiting_feedback = False
        outcome = {"allow": "allowed", "deny": "denied"}.get(decision["action"], decision["action"])
        # 2.0.1 W3a (PendingDock): the one-line form of this resolution --
        # `app.clear_pending_card()` writes this over the transcript's own
        # "⏸ permission needed ..., see below" marker (BridgeApp.
        # enqueue_pending_card), so the "see below" marker IS the decision
        # once this fires -- computed from the ORIGINAL summary, before
        # the line below overwrites it with the same text for the card's
        # own (still-visible-briefly) in-dock rendering.
        glyph = "✓" if decision["action"] == "allow" else "✗"
        scope_bit = f" ({decision.get('scope')})" if decision.get("scope") not in (None, "once") else ""
        if decision.get("scope") == "ask":
            outcome, scope_bit = "allowed once, always ask", ""
        self.decision_line = f"{glyph} {outcome}{scope_bit} {self.summary}"
        self.summary = f"{self.summary} -- {outcome}"
        self._refresh()
        self._on_decide(decision)

    def action_choose_once(self) -> None:
        if not self.done:
            self._finish({"action": "allow", "scope": "once", "rule": None, "message": ""})

    def action_choose_session(self) -> None:
        if not self.done:
            self._finish({"action": "allow", "scope": "session", "rule": self.suggested_rule, "message": ""})

    def action_choose_always(self) -> None:
        if not self.done:
            self._finish({"action": "allow", "scope": "always", "rule": self.suggested_rule, "message": ""})

    def action_choose_ask(self) -> None:
        if not self.done and self.suggested_rule:
            self._finish({"action": "allow", "scope": "ask", "rule": self.suggested_rule, "message": ""})

    def action_choose_deny(self) -> None:
        if self.done:
            return
        self.awaiting_feedback = True
        self._refresh()
        self.app.borrow_input(self, placeholder="Tell Claude what to do differently (Enter to skip)")

    def resolve_with_message(self, message: str) -> None:
        # 1.0.1 fixpass finding 4: a `done` guard -- without it, a STALE
        # `_borrowing_card` pointing at an already-finished card (the old
        # mode-switch-while-awaiting-feedback bug; see app.py's own
        # `_reevaluate_pending_permission_for_mode`) made the user's NEXT
        # Enter re-finish it, firing `on_decide` a second time (a "no
        # longer waiting" toast) and calling `clear_pending_card()` again
        # -- clearing whatever DIFFERENT card was actually pending by then.
        if self.done:
            return
        self._finish({"action": "deny", "scope": None, "rule": None, "message": message})

    def resolve_externally(self, action: str) -> None:
        """1.0.1 fixpass finding 4: the request has ALREADY been resolved
        directly against the permission engine (`Controller.
        reevaluate_pending_permission`, a mode change re-deciding a parked
        ask) -- this only updates the card's own display to match, WITHOUT
        calling `on_decide` again (that would re-resolve the SAME waiter a
        second time; see `Session.reevaluate_pending_permission`'s own
        docstring for why that's unsafe). `action` is "allow" or "deny"."""
        if self.done:
            return
        self.done = True
        self.awaiting_feedback = False
        outcome = "allowed" if action == "allow" else "denied"
        glyph = "✓" if action == "allow" else "✗"
        self.decision_line = f"{glyph} {outcome} (mode changed) {self.summary}"
        self.summary = f"{self.summary} -- {outcome} (mode changed)"
        self._refresh()
        # H15 Part D2.3: for an inline-shell card specifically (the ONLY
        # caller that ever passes this), the engine call above resolved
        # its slot but nothing else is listening for that -- `on_decide`'s
        # OWN closure (reused verbatim as `on_resolved_externally`) is
        # what actually starts the command on allow / does nothing on
        # deny, same as a normal digit-press would.
        if self._on_resolved_externally is not None:
            self._on_resolved_externally({"action": action, "scope": None, "rule": None, "message": ""})


def _option_texts(options) -> list:
    """review finding 5: `options` may be Claude Code's OWN richer shape
    (`[{"label":.., "description":..}, ...]`, the schema a Claude-trained
    model reaches for on its own even though this build's tool schema
    still advertises `options: [str]` -- full adoption is H6 scope) --
    coercing to plain strings here, once, means `OptionList(*opts)`
    downstream never receives a raw dict (which Textual can't render and
    raises `VisualError` for, killing the whole app)."""
    out: list = []
    for opt in (options or []):
        if isinstance(opt, dict):
            label = opt.get("label") or opt.get("value") or opt.get("name") or ""
            desc = opt.get("description")
            out.append(f"{label} -- {desc}" if (label and desc) else (str(label) or str(opt)))
        else:
            out.append(str(opt))
    return out


class QuestionCard(_AnswerCard, can_focus=True):
    """`AskUserQuestion`'s actual schema today is one question + a flat
    list of string options (`halo_harness/tools/ask_user_question.py`) --
    rendered as one `OptionList` plus an "Other..." entry. A forward-
    compatible `input["questions"]` (a list of `{question, options}`) is
    also accepted, one OptionList per question, `tab` moving between them;
    the final answer is a single string for the simple shape, or a
    `{question: answer}` dict (JSON-encoded by the loop) for the multi
    shape."""

    BINDINGS = [
        Binding("tab", "next_question", "Next question", show=False),
        Binding("escape", "dismiss", "Dismiss", show=False),
    ]
    OTHER = "… Other (type your own answer)"

    def __init__(self, *, request_id: str, input_data: dict, on_answer: Callable) -> None:
        super().__init__(classes="question-card")
        self.request_id = request_id
        self._on_answer = on_answer
        # parity gap: PendingDock's own `o` pager showed "(no further
        # detail)" for a question card -- the raw input (every question
        # and its options) is kept so the pager can render it in full.
        self.input_data = input_data
        questions = input_data.get("questions") if isinstance(input_data.get("questions"), list) else None
        if questions:
            self.questions = [(q.get("question", "?"), _option_texts(q.get("options"))) for q in questions
                               if isinstance(q, dict)] or [("?", [])]
        else:
            self.questions = [(input_data.get("question", "?"), _option_texts(input_data.get("options")))]
        self.answers: dict = {}
        self.active_index = 0
        self.done = False
        self._lists: list = []
        # 2.0.1 W3a (PendingDock): see PermissionCard's own matching attribute.
        self.decision_line: "Optional[str]" = None

    def compose(self):
        for i, (question, options) in enumerate(self.questions):
            yield SafeStatic(f"? {question}", markup=False, classes="question-heading")
            # vibes/review.md finding 28: option labels are parsed as
            # markup, so an AskUserQuestion option containing `[/...]`
            # (a path in brackets, "[/etc/hosts]") raised MarkupError and
            # crashed the dialog. rich Text renders the label literally.
            from rich.text import Text
            opts = [Text(display_safe(str(o))) for o in (*options, self.OTHER)]
            ol = OptionList(*opts, id=f"q-opt-{i}")
            self._lists.append(ol)
            yield ol

    def first_unanswered_list(self):
        """3.6.0.2 P5 batch 4 (K8): where a turn to this card lands -- its first unanswered question's list."""
        for i, (question, _opts) in enumerate(self.questions):
            if question not in self.answers and i < len(self._lists):
                self.active_index = i
                return self._lists[i]
        return self._lists[self.active_index] if self._lists else None

    def on_focus(self) -> None:
        # 3.6.0.2 P5 batch 4 (K8): mounting focuses nothing (the app decides whether the card takes the focus); a
        # focus on the card itself (a click, the app's decision) goes on to the first unanswered list.
        target = self.first_unanswered_list()
        if target is not None and not self.done:
            self.screen.set_focus(target)

    def action_dismiss(self) -> None:
        if self.done:
            return
        self.done = True
        self.decision_line = "✗ question dismissed"
        for ol in self._lists:
            ol.disabled = True
        self._on_answer(None)

    def action_next_question(self) -> None:
        # 3.6.0.2 P5 batch 4 (K8): Tab goes to the next UNANSWERED question; from the last one (or a one-question
        # or finished card) it is skipped, so the app's Tab takes him back to the box.
        from textual.actions import SkipAction
        if len(self._lists) <= 1 or self.done:
            raise SkipAction()
        focused = self.screen.focused
        current = self._lists.index(focused) if focused in self._lists else self.active_index
        later = [i for i in range(current + 1, len(self.questions)) if self.questions[i][0] not in self.answers]
        if not later:
            raise SkipAction()
        self.active_index = later[0]
        self.screen.set_focus(self._lists[self.active_index])

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if self.done:
            return
        try:
            index = self._lists.index(event.option_list)
        except ValueError:
            return
        question_text, options = self.questions[index]
        chosen = event.option.prompt
        chosen_text = str(chosen)
        if chosen_text == self.OTHER:
            self.active_index = index
            self.app.borrow_input(self, placeholder=f"Your answer to: {question_text}")
            return
        self.answers[question_text] = chosen_text
        self._advance_or_finish(index)

    def resolve_with_message(self, message: str) -> None:
        question_text, _ = self.questions[self.active_index]
        self.answers[question_text] = message
        self._advance_or_finish(self.active_index)

    def _advance_or_finish(self, just_answered_index: int) -> None:
        remaining = [i for i in range(len(self.questions)) if self.questions[i][0] not in self.answers]
        if not remaining:
            self.done = True
            for ol in self._lists:
                ol.disabled = True
            if len(self.questions) == 1:
                answer = next(iter(self.answers.values()))
                self.decision_line = f"✓ answered: {answer}"
                self._on_answer(answer)
            else:
                self.decision_line = "✓ answered: " + "; ".join(f"{q}={a}" for q, a in self.answers.items())
                self._on_answer(self.answers)
            return
        self.active_index = remaining[0]
        self._lists[self.active_index].focus()


class PlanCard(_AnswerCard, can_focus=True):
    """Built against the (not-yet-emitted, H6) `plan_review` event --
    `input_data` is whatever payload it eventually carries; `"plan"` (a
    string) is read defensively so this card degrades gracefully rather
    than crashing if that shape changes before H6 lands."""

    BINDINGS = [
        Binding("1,a", "approve_auto", "Approve, auto-accept edits", show=False),
        Binding("2,m", "approve_manual", "Approve, manual", show=False),
        Binding("3,k,escape", "keep_planning", "Keep planning", show=False),
    ]

    # Halo 3.2.2.0 R4: the keys come FIRST (a long plan used to push them
    # below the 12-line PendingDock), and the plan text is capped to the
    # dock's room: 12 lines less its border, the keys line, the title and
    # the "... more lines" line.
    KEYS_LINE = "[1] Approve, auto-accept edits · [2] Approve, manual · [3]/Esc Keep planning"
    PLAN_MAX_LINES = 8

    def __init__(self, *, request_id: str, input_data: dict, on_reply: Callable) -> None:
        plan_text = input_data.get("plan") if isinstance(input_data, dict) else None
        self.plan_text = plan_text if isinstance(plan_text, str) else str(input_data)
        path = input_data.get("path") if isinstance(input_data, dict) else None
        self.plan_path = path if isinstance(path, str) and path else None
        super().__init__("", markup=False, classes="plan-card")
        self.request_id = request_id
        self._on_reply = on_reply
        self.done = False
        # 2.0.1 W3a (PendingDock): see PermissionCard's own matching attribute.
        self.decision_line: "Optional[str]" = None
        self._refresh()

    def _plan_lines(self) -> list:
        body = self.plan_text.strip().splitlines()
        if len(body) <= self.PLAN_MAX_LINES:
            return body
        more = len(body) - self.PLAN_MAX_LINES
        where = f"; the plan file: {self.plan_path}" if self.plan_path else "; o opens the whole plan"
        return body[: self.PLAN_MAX_LINES] + [f"... ({more} more lines{where})"]

    def _refresh(self) -> None:
        lines = [] if self.done else [self.KEYS_LINE]
        lines.append("\U0001f4cb Plan ready for review:")
        lines.extend(self._plan_lines())
        self.update("\n".join(lines))

    def _finish(self, decision: dict) -> None:
        self.done = True
        if decision["approved"]:
            self.decision_line = f"✓ plan approved ({decision.get('mode_after') or 'default'})"
        else:
            self.decision_line = "↻ plan: keep planning"
        self._refresh()
        self._on_reply(decision)

    def action_approve_auto(self) -> None:
        if not self.done:
            self._finish({"approved": True, "mode_after": "acceptEdits", "feedback": ""})

    def action_approve_manual(self) -> None:
        if not self.done:
            self._finish({"approved": True, "mode_after": "default", "feedback": ""})

    def action_keep_planning(self) -> None:
        if self.done:
            return
        self.app.borrow_input(self, placeholder="What should change about the plan? (Enter to skip)")

    def resolve_with_message(self, message: str) -> None:
        self._finish({"approved": False, "mode_after": None, "feedback": message})


class ApprovalCard(_AnswerCard, can_focus=True):
    """Halo 2.0.2 round D: an `approval_request` card (a team escalation
    asks one), held pending a human decision -- `on_decide({"action": "accept"|"edit"|"stop",
    "instruction": str|None})` fires exactly once. `2`/`e` borrows
    PromptInput for the revision instruction first (mirrors
    `PermissionCard.action_choose_deny`'s own deny-feedback flow)."""

    BINDINGS = [
        Binding("1,a", "choose_accept", "Accept", show=False),
        Binding("2,e", "choose_edit", "Edit, re-run", show=False),
        Binding("3,s,escape", "choose_stop", "Stop", show=False),
    ]

    def __init__(self, *, request_id: str, position: str, text: str, is_error: bool, on_decide: Callable) -> None:
        super().__init__("", markup=False, classes="approval-card")
        self.request_id = request_id
        self.position = position
        self.text = text
        self.is_error = is_error
        # PendingDock's own `o`-pager title fallback reads this (same
        # attribute name PermissionCard/QuestionCard/PlanCard already use).
        self.summary = f"Approval needed: {position}"
        self._on_decide = on_decide
        self.awaiting_instruction = False
        self.done = False
        # 2.0.1 W3a (PendingDock): see PermissionCard's own matching attribute.
        self.decision_line: "Optional[str]" = None
        self._refresh()

    def _refresh(self) -> None:
        lines = [f"⚠ Approval needed: {self.position}'s result" + (" (error)" if self.is_error else "")]
        preview = self.text.strip()
        lines.append(preview[:2000] + ("…" if len(preview) > 2000 else ""))
        if self.done:
            pass
        elif self.awaiting_instruction:
            lines.append("  Tell it what to change, or press Enter for no extra detail.")
        else:
            lines.append("  [1] Accept   [2] Edit, re-run   [3] Stop")
        self.update("\n".join(lines))

    def _finish(self, decision: dict) -> None:
        self.done = True
        self.awaiting_instruction = False
        glyph = {"accept": "✓", "edit": "↻"}.get(decision["action"], "✗")
        label = {"accept": "accepted", "edit": "sent back for edits"}.get(decision["action"], "stopped")
        self.decision_line = f"{glyph} {label}: {self.position}"
        self._refresh()
        self._on_decide(decision)

    def action_choose_accept(self) -> None:
        if not self.done:
            self._finish({"action": "accept", "instruction": None})

    def action_choose_edit(self) -> None:
        if self.done:
            return
        self.awaiting_instruction = True
        self._refresh()
        self.app.borrow_input(self, placeholder="What should change? (Enter for no extra detail)")

    def action_choose_stop(self) -> None:
        if not self.done:
            self._finish({"action": "stop", "instruction": None})

    def resolve_with_message(self, message: str) -> None:
        if self.done:
            return
        self._finish({"action": "edit", "instruction": message})


class EffortCard(SafeStatic, can_focus=True):
    """1.0.1 hotfix 20.2: the inline `/effort` selector, Claude-Code-style
    -- one horizontal row of THIS route's own accepted effort levels
    (`levels`, ordered -- e.g. `["low","medium","high","max"]` for an
    Anthropic route, never the harness-wide vocabulary including `xhigh`
    that route would reject outright per hotfix 19), the cursor bracketed,
    a one-line description underneath. Left/Right/h/l move, Enter applies
    (`on_select(level)`), Esc cancels (`on_select(None)`, the caller keeps
    the old value) -- either way `on_select` fires exactly once. A model
    with no adjustable effort at all (`levels` empty) shows one line saying
    so and closes on any key (`on_select(None)`)."""

    FOCUS_ON_CLICK = False  # 3.6.0.6 C: a click or drag leaves the keys in the chat box; Tab still reaches it
    BINDINGS = [
        Binding("left,h", "move_left", "Previous", show=False),
        Binding("right,l", "move_right", "Next", show=False),
        Binding("enter", "apply", "Apply", show=False),
        Binding("escape", "cancel", "Cancel", show=False),
    ]

    _DESCRIPTIONS = {
        "low": "fastest, least thorough reasoning",
        "medium": "balanced speed and thoroughness",
        "high": "slower, more thorough (recommended for hard problems)",
        "xhigh": "extra thorough, higher latency",
        "max": "maximum reasoning effort this model supports",
    }

    def __init__(self, *, levels: list, current: "str | None", model_id: str, on_select: Callable,
                 descriptions: "Optional[dict]" = None, override_note: "Optional[str]" = None,
                 requested: "Optional[str]" = None) -> None:
        super().__init__("", markup=False, classes="effort-card")
        self.levels = list(levels)
        self.model_id = model_id
        self._descriptions = descriptions or self._DESCRIPTIONS
        self.index = self.levels.index(current) if current in self.levels else 0
        self._on_select = on_select
        self.done = False
        # 1.0.1 part 2 (item 22 remainder): "the selector's description
        # line says why" -- set when this route forces an explicit
        # reasoning_effort override alongside tools (gpt-6's table rule, or
        # a learned per-endpoint rule), so picking a level here still shows
        # the user why their choice won't change what actually goes out on
        # a tool-carrying turn.
        self._override_note = override_note
        # Halo 2.0.1 W2b (liveness-tips-brief Part C): "the /effort card
        # marks a clamped choice inline, e.g. 'medium (sent as high on
        # this route)'" -- `current` is already the SENT value (`Session.
        # effort`); `requested` (`Session.effort_requested`) is the raw
        # value last explicitly asked for, before clamping. Computed ONCE,
        # describing the state the card opened with -- arrowing through
        # the row changes `self.index`, never this note (nothing has been
        # applied yet while the card is still open).
        self._clamp_note = (f"Current: {requested} (sent as {current} on this route)."
                             if requested is not None and current is not None and requested != current
                             else None)
        self._refresh()

    def _refresh(self) -> None:
        if not self.levels:
            self.update(f"Effort level: {self.model_id} has no adjustable effort level. (any key closes)")
            return
        row = "   ".join(f"[{lvl}]" if i == self.index else lvl for i, lvl in enumerate(self.levels))
        desc = self._descriptions.get(self.levels[self.index], "")
        lines = [f"Effort level for {self.model_id}:", f"  {row}"]
        if desc:
            lines.append(f"  {desc}")
        if self._clamp_note:
            lines.append(f"  {self._clamp_note}")
        if self._override_note:
            lines.append(f"  {self._override_note}")
        if not self.done:
            lines.append("  ←/→ (or h/l) move   Enter apply   Esc cancel")
        self.update("\n".join(lines))

    def _finish(self, level) -> None:
        self.done = True
        self._refresh()
        self._on_select(level)

    def action_move_left(self) -> None:
        if not self.done and self.levels:
            self.index = (self.index - 1) % len(self.levels)
            self._refresh()

    def action_move_right(self) -> None:
        if not self.done and self.levels:
            self.index = (self.index + 1) % len(self.levels)
            self._refresh()

    def action_apply(self) -> None:
        if self.done:
            return
        self._finish(self.levels[self.index] if self.levels else None)

    def action_cancel(self) -> None:
        if not self.done:
            self._finish(None)

    def on_key(self, event) -> None:
        # A model with no adjustable effort at all: "closes on any key",
        # not only the two bound keys above.
        if event.key == "tab":
            return  # 3.6.0.2 P5 batch 4 (K8): Tab goes back to the box and answers nothing
        if not self.levels and not self.done:
            self._finish(None)
            event.stop()


class RewindCard(SafeStatic, can_focus=True):
    """Confirmation card for `/rewind`/`/undo`/`/redo` (U5 scope B): shows
    the target shadow-repo step and asks to confirm before touching the
    real working tree. `on_decide(confirmed: bool)` fires exactly once."""

    FOCUS_ON_CLICK = False  # 3.6.0.6 C: a click or drag leaves the keys in the chat box; Tab still reaches it
    BINDINGS = [
        Binding("1,y,enter", "confirm", "Restore", show=False),
        Binding("2,n,escape", "cancel", "Cancel", show=False),
    ]

    def __init__(self, *, step: dict, verb: str = "rewind", on_decide: Callable) -> None:
        super().__init__("", markup=False, classes="rewind-card")
        self.step = step
        self.verb = verb  # "rewind" | "undo" | "redo"
        self._on_decide = on_decide
        self.done = False
        self._refresh()

    def _text(self) -> str:
        from halo_harness.shadow import NOT_KEPT_LINE
        when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.step.get("ts", 0) or 0))
        files = ", ".join(self.step.get("files") or []) or "(no files recorded)"
        lines = [
            f"↩ {self.verb.capitalize()} to step {self.step.get('id', '?')} ({when}):",
            f"  {self.step.get('label', '')}",
            f"  files: {files}",
        ]
        # 3.6.0.37 P1 (Q3): a file this rewind would need to put back to its content from before its first edit,
        # where that content was over the cap
        lines += [NOT_KEPT_LINE.format(path=p) for p in self.step.get("not_kept") or []]
        if self.step.get("conversation") is False:  # 3.6.0.37 P12a: a turn from before this run (a resume)
            lines.append(REWIND_CONVERSATION_FROM_STUDIO)
        if self.done:
            pass
        else:
            lines.append(self.ANSWERS)
        return "\n".join(lines)

    ANSWERS = "  [1] Restore   [2] Cancel"

    def _refresh(self) -> None:
        self.update(self._text())

    def _finish(self, confirmed) -> None:
        self.done = True
        self._refresh()
        self._on_decide(confirmed)

    def action_confirm(self) -> None:
        if not self.done:
            self._finish(True)

    def action_cancel(self) -> None:
        if not self.done:
            self._finish(False)


# 3.6.0.37 P12a: today's `/rewind turn N` card, for a turn not in this run's table, takes back files only
REWIND_CONVERSATION_FROM_STUDIO = "  conversation: not taken back here; Studio can, from that prompt's row."


class TurnRewindCard(RewindCard):
    """3.6.0.37 P12a (Q10): `/rewind turn N` for a turn of this run. The owner's words make "both" the first
    answer; 1, y, Enter and 2, n, Esc keep their places. `on_decide` gets "both", "files", "conversation" or
    False (cancel), exactly once."""

    BINDINGS = [
        Binding("3", "files_only", "Files only", show=False),
        Binding("4", "conversation_only", "Conversation only", show=False),
    ]
    ANSWERS = "  [1] Files and conversation   [2] Cancel   [3] Files only   [4] Conversation only"

    def action_confirm(self) -> None:
        if not self.done:
            self._finish("both")

    def action_files_only(self) -> None:
        if not self.done:
            self._finish("files")

    def action_conversation_only(self) -> None:
        if not self.done:
            self._finish("conversation")



# ---- 3.6.0.2 P5 batch 4: a card that waits (cardkeys-design.md, "Lines a person reads") ---------------------------
# Every line a person reads about a waiting card lives here, once.
_CARD_KIND_WORDS = {
    "PreflightCard": "Size check", "EyesCard": "Image check", "PermissionCard": "Permission",
    "QuestionCard": "Question", "PlanCard": "Plan", "ApprovalCard": "Approval", "LaneOfferCard": "Offer",
    "EffortCard": "Effort", "RewindCard": "Rewind", "TurnRewindCard": "Rewind",
}
WAIT_LINE = "⏸ {kind} waits while you type · Tab goes to it · Enter sends your text"
WAIT_LINE_SHORT = "⏸ {kind} waits · Tab goes to it"
ANSWERED_TAIL_TEXT = " · closes when you send"
ANSWERED_TAIL_EMPTY = " · Enter closes it"
HELD_PLACEHOLDER = "Tab: go to the waiting card · Enter: send a message"
HELD_PLACEHOLDER_SHORT = "Tab: go to the waiting card"
# The box's placeholder while a permission card has the focus: its keys only (F-C: words in the box never answer it).
PERMISSION_PLACEHOLDER = "1-4 answers the request above"
PERMISSION_PLACEHOLDER_FIVE = "1-5 answers the request above"  # 3.6.0.37 P14: the card draws `[5]` (a suggested rule)


def permission_placeholder(card) -> str:
    """The permission card's placeholder: five answers only when it draws the fifth (a suggested rule)."""
    return PERMISSION_PLACEHOLDER_FIVE if getattr(card, "suggested_rule", None) else PERMISSION_PLACEHOLDER
# 3.6.0.2 P5 batch 5 (K9-K11, J1 M6): the lines in the same slot above the box, whole at 80 columns, short under it.
SET_ASIDE_LINE = "Your text is set aside; it comes back after this answer."
SET_ASIDE_LINE_SHORT = "Text set aside until this answer."
KEPT_LINE = "Kept, not sent: that ask was already answered. Edit the text to send it."
KEPT_LINE_SHORT = "Kept, not sent: the ask was answered."
KEPT_LINE_S = 10.0


def card_kind_word(card) -> str:
    for cls in type(card).__mro__:
        word = _CARD_KIND_WORDS.get(cls.__name__)
        if word:
            return word
    return "Card"


def _fit(text: str, width: int) -> bool:
    from rich.cells import cell_len
    return cell_len(text) <= width


def wait_line_text(card, width: int, box_has_text: bool) -> str:
    """The line above the box for a card that waits, picked from the width in cells (K5, K16, J1 M7)."""
    answered = getattr(card, "answered_line", None)
    if answered:
        tail = ANSWERED_TAIL_TEXT if box_has_text else ANSWERED_TAIL_EMPTY
        whole = f"✓ {answered}{tail}"
        if _fit(whole, width):
            return whole
        head, sep, label = answered.partition(": ")
        if not sep:
            head, label = "", answered
        while label:
            label = label[:-1].rstrip()
            cut = f"✓ {head}{sep}{label}…{tail}"
            if _fit(cut, width):
                return cut
        return f"✓ {head}{sep}…{tail}"
    kind = card_kind_word(card)
    whole = WAIT_LINE.format(kind=kind)
    return whole if _fit(whole, width) else WAIT_LINE_SHORT.format(kind=kind)


def held_placeholder(width: int) -> str:
    """K20: the box's placeholder while a card waits."""
    return HELD_PLACEHOLDER if _fit(HELD_PLACEHOLDER, width) else HELD_PLACEHOLDER_SHORT


from textual.widget import Widget  # noqa: E402


class CardWaitLine(Widget):
    """The one line directly above the box while a shown card waits (K5, J1 M4): its form is picked at every
    render from the width it has, so a resize picks again; a click turns to the card (K7)."""

    DEFAULT_CSS = """
    CardWaitLine {
        height: 1;
        width: 100%;
        color: $warning;
        display: none;
    }
    """

    def __init__(self) -> None:
        super().__init__(id="card-wait-line")
        self.card = None
        self.box_has_text = False
        # 3.6.0.2 P5 batch 5: the same slot says his text is set aside for a borrow (K9) and, for KEPT_LINE_S, that
        # the words a lost answer left are kept (K11). P7: the kept line on its own row ABOVE the set-aside line or a
        # waiting card's line (two rows while both are said).
        self.aside = False
        self.kept = False
        self._kept_timer = None

    def _sync(self) -> None:
        rows = int(self.kept) + int(self.aside or self.card is not None)
        self.display = rows > 0
        self.styles.height = max(rows, 1)  # P7: the kept line AND a waiting card's line, two rows (the box stays put)
        self.refresh(layout=True)

    def show_for(self, card, box_has_text: bool) -> None:
        self.card = card
        self.box_has_text = bool(box_has_text)
        self._sync()

    def hide(self) -> None:
        self.card = None
        self._sync()

    def set_aside(self, on: bool) -> None:
        self.aside = bool(on)
        self._sync()

    def show_kept(self, seconds: float = KEPT_LINE_S) -> None:
        if self._kept_timer is not None:
            self._kept_timer.stop()
        self.kept = True
        self._kept_timer = self.set_timer(seconds, self.clear_kept)
        self._sync()

    def clear_kept(self) -> None:
        if self._kept_timer is not None:
            self._kept_timer.stop()
            self._kept_timer = None
        if self.kept:
            self.kept = False
            self._sync()

    def _notice(self, whole: str, short: str, width: int) -> str:
        wide = (self.app.size.width or 80) >= 80 and _fit(whole, width)
        return whole if wide else short

    @property
    def text(self) -> str:
        """The kept line (its 10 s) above the set-aside line or a waiting card's line: a waiting card is never unsaid
        (cardkeys-decisions.md, "After the build"); one line each, picked from the width.
        3.6.0.2 P9 batch 3: both lines take their form from ONE width read once here: the narrower of the terminal's
        and the slot's own (right after a resize the terminal has its new width before the layout gives the slot
        its own), so the two lines never show one short and one long."""
        term = self.app.size.width or 80
        width = min(term, self.size.width or term)
        under = ""
        if self.aside:
            under = self._notice(SET_ASIDE_LINE, SET_ASIDE_LINE_SHORT, width)
        elif self.card is not None:
            under = wait_line_text(self.card, width, self.box_has_text)
        kept = self._notice(KEPT_LINE, KEPT_LINE_SHORT, width) if self.kept else ""
        return "\n".join(x for x in (kept, under) if x)

    def render(self):
        from rich.text import Text
        return Text(self.text, no_wrap=True, overflow="ellipsis")

    def on_click(self) -> None:
        if self.card is not None:
            from halo_harness.tui import card_focus
            card_focus.turn_to_card(self.app)
