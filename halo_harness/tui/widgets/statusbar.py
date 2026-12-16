"""halo_harness.tui.widgets.statusbar -- the docked-bottom `StatusBar`:
model, context bar (% + warn/error colours), cost, mode glyph, cwd+branch,
"MCP n/m", spinner+elapsed, "↓ N new". Built with `rich.Text` (never
Rich markup strings) so a model name or cwd containing a literal `[` can
never be misread as a markup tag.
"""

from __future__ import annotations

import time

from rich.cells import cell_len
from rich.text import Text
from textual.widgets import Static

from halo_harness.model_display import (
    format_elapsed_seconds, format_live_token_count, format_ollama_throughput, format_status_context,
    format_status_cost, truncate_label_left,
)
from halo_harness.tui.theme import mode_glyph
from halo_harness.tui.widgets.inplace import update_in_place

# Halo 2.0.1 W2b (liveness-tips-brief Part A3): phase words that get the
# rich "word elapsed · tokens"/"word elapsed" treatment -- distinct from
# the older "running"/"compacting" words, which keep their pre-2.0.1 bare
# "glyph elapsed" rendering (out of this brief's scope; left unchanged).
_LIVE_PHASE_WORDS = frozenset({"thinking", "writing", "tool", "waiting"})

SPINNER_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
# 3.6.0.2 P5 batch 4 (J1 M5): the permission tag while the card waits (its keys go into the box).
PERMISSION_WAITING_TAG = "permission needed · Tab goes to it"
_CTX_BAR = "[{bar}] "  # the context meter's own bar, drawn before "ctx ..." when the model's window is known
_CTX_BAR_COLS = len(_CTX_BAR.format(bar="-" * 10))
_CLICK_LINE_MIN = 16  # a click's line of which fewer cells could show is not drawn, and nothing gives way for it


def remote_chip(count: int, ascii_mode: bool = False) -> str:
    """The Signal-remote chip: `⇄ remote 1` (ASCII `<> remote 1`)."""
    return f"{'<>' if ascii_mode else chr(0x21C4)} remote {int(count)}"


def _cwd_last_component(cwd: str) -> str:
    """point 4 (Halo 2.0.1 W2c live-capture polish): the final path
    component of `cwd` (e.g. "/home/you/project" -> "project") -- used
    only once the FULL cwd no longer fits, so a narrow terminal still shows
    a real (if short) path segment instead of `_refresh_display`'s old
    character-level slice, which cut "/home/kali" down to "/home/kal" then
    "/home/k" at 140 columns -- neither of which is an actual path. Handles
    either separator form (never host-os-dependent, same "detected by
    pattern" spirit as `config.paths.normalize_cwd`) so a Windows-shaped
    path shortens correctly even read on Linux and vice versa. A path with
    no separator at all -- already one bare component, or a root -- is
    returned unchanged."""
    normalized = cwd.replace("\\", "/").rstrip("/")
    if "/" not in normalized:
        return cwd
    return normalized.rsplit("/", 1)[-1] or cwd


class StatusBar(Static):
    def __init__(self, *, cwd: str = "", branch: str = "") -> None:
        super().__init__(classes="status-bar")
        self.model = "-"
        # 1.0.1 hotfix 14: the RAW numbers, not just a derived percentage --
        # `context_pct` is still kept (recomputed by `apply_status` below),
        # used only for the bar-fill/colour threshold, since the "ctx
        # 12k/1M 1%" TEXT itself is built straight from these two by
        # `model_display.format_status_context`.
        self.context_tokens: "int | float" = 0
        self.context_limit: "int | float | None" = None
        self.context_pct: "float | None" = None
        self.cost_usd: "float | None" = None
        # 3.3.3.1: False when some model answered with no price ("$x+").
        self.cost_complete: "bool | None" = None
        self.total_input_tokens: "int | float" = 0
        self.total_output_tokens: "int | float" = 0
        # H15 part 2 addendum 4: the OpenRouter account-balance segment,
        # right after cost -- the ALREADY-FORMATTED text (e.g. "OR $12.40
        # left"/"OR $3.21 used" -- providers/openrouter_account.py's own
        # `format_status_bar_segment` decides the figure AND the verb, this
        # widget just displays it), None (segment omitted entirely) until
        # the first successful background fetch ever lands; a LATER failed
        # fetch never clears a good reading, it just keeps aging (see
        # `_refresh_display`'s own 10-minute dim threshold).
        self.or_balance_text: "str | None" = None
        self.or_balance_fetched_at: "float | None" = None
        # Halo 2.0.4 round 3 (deliverable 2): the GENERIC form of the
        # same idea, keyed by `enablement.canonical()` provider name --
        # "a cached background refresh feeding a status-bar chip for the
        # ACTIVE provider" (OpenRouter, Experiential, ...). `set_or_
        # balance` (above, unchanged) now ALSO writes into
        # `balance_segments["openrouter"]`, so the two never disagree;
        # `_refresh_display` prefers whichever provider the CURRENT
        # model's prefix names, falling back to OpenRouter's own segment
        # when the active provider has no reading of its own yet -- the
        # exact pre-round-3 behaviour (OpenRouter's chip shown regardless
        # of the active model) when nothing else has ever populated this
        # dict, so every existing test stays byte-for-byte unaffected.
        self.balance_segments: dict = {}
        self.balance_fetched_ats: dict = {}
        # 1.0.1 hotfix 20.3: the session's current reasoning-effort level,
        # already clamped to this model's own accepted set -- None for a
        # model with no adjustable effort at all (renders no tag).
        self.effort: "str | None" = None
        # 1.0.1 hotfix 17.3: True for as long as a PermissionCard is
        # mounted and unanswered -- the bar shows "permission needed: ..."
        # in the warning colour so a pending ask is impossible to miss.
        self.permission_pending: bool = False
        self.permission_waiting: bool = False  # 3.6.0.2 P5 batch 4: the card waits (PERMISSION_WAITING_TAG)
        self.permission_five: bool = False  # 3.6.0.37 P14: the card draws `[5]` (a suggested rule): "· 5 ask"
        # Halo 2.0.1 W3a (finding 16 / PendingDock): the total count of
        # permission/question/plan cards currently active-or-queued
        # (BridgeApp._refresh_needs_you_tag) -- 0 means the segment is
        # omitted entirely, same "blank, not a placeholder" convention as
        # effort_str/or_balance_str below. ADDITIVE to permission_pending
        # above (never replaces it) -- that one keeps its own richer
        # PermissionCard-specific "1 yes · 2 session · ..." text unchanged.
        self.needs_you_count: int = 0
        # Halo 2.0.2 round 3 (brief C): the count of sub-agents currently
        # RUNNING (subagent_start seen, no matching subagent_end yet) --
        # 0 omits the segment entirely, same "blank, not a placeholder"
        # convention as every other optional one here. A QUEUED job (a
        # `count`/`batch` fan-out job still waiting for a pool slot) is
        # deliberately NOT counted -- the brief calls this "agents N
        # (running count)"; `/tasks` is where a queued job is visible.
        self.agents_running: int = 0
        # Halo 2.0.2 round C (the owner's own background-streaming
        # report): "the status bar keeps a live signal while the main
        # turn is idle (agents N, bg jobs N, the oldest one's elapsed
        # time)" -- `bg_jobs_running` mirrors `agents_running`'s own
        # "0 omits the segment" convention; `oldest_bg_elapsed_s` is the
        # elapsed time (seconds) of whichever currently-running agent OR
        # job started longest ago, None when nothing is running at all.
        # Both are POLLED, not event-driven (`tui/app.py`'s
        # `_tick_background_activity`, the once-a-second heartbeat tick
        # that keeps firing whether or not a turn is running) -- a
        # background Bash job has no live start/end event of its own to
        # react to (agent/jobs.py).
        self.bg_jobs_running: int = 0
        self.oldest_bg_elapsed_s: "float | None" = None
        # 2.0.6 round 1 (liveness): one word per RUNNING background job,
        # from its own label (`suites 2, build 1`) -- so "bg jobs 3" can
        # be told apart without /tasks; and the hang-watchdog's own
        # stall clock made visible (`⏠ hang-watch Ns`) whenever the
        # watchdog thread is counting a stalled heartbeat -- display
        # only, the dump log stays the authoritative record.
        self.bg_kinds: str = ""
        self.hang_watch_s: "float | None" = None
        # Halo 2.0.3 round 5e: `network.offline` -- set once at session
        # build time (`providers.http.offline_mode_enabled()`) and pushed
        # live by `/offline on|off` (tui/slash.py's own `_handle_offline`,
        # the same "mutates live state, push the chip immediately" pattern
        # `/effort` already uses). Rendered as its own short segment,
        # never dropped by the width-shrink cascade below -- an active
        # network policy should never be the first thing a narrow terminal
        # hides.
        self.offline: bool = False
        # Round 5e: cumulative "what the same ol:/hf:local/hf:mlx tokens
        # would have cost on the escalation target (or the catalog
        # median)" -- None/0 omits the " · saved $x" suffix entirely, same
        # "blank, not a placeholder" convention as every other optional
        # segment here. Pushed from `message_end` (`CostMeter.saved_usd`).
        self.saved_usd: "float | None" = None
        # Halo 2.0.5 round 4: the Governor segment -- (rate, ceiling,
        # cooldown_remaining) for THIS session's model host bucket, or
        # None (no segment; a healthy gateway at its ceiling shows
        # nothing). Pushed from the governor's on_event telemetry.
        self.gov_state: "tuple | None" = None
        # Halo 2.0.9 round 4: how many phones the Signal bridge attached to
        # THIS session (the `remote_attached` event, from a control-socket
        # `note`); 0 omits the `remote` chip.
        self.remote_attached: int = 0
        self.mode = "default"
        self.cwd = cwd
        self.branch = branch
        self.mcp_connected = 0
        self.mcp_total = 0
        self.phase = "idle"
        self._phase_started_at = time.monotonic()
        self.spinner_index = 0
        # Halo 2.0.1 W2b (liveness-tips-brief Part A3): the received-token
        # counter ("↓412"/"↓1.2k") -- RAW character count, same convention
        # as ThinkingBlock's own `written_chars` (tokens computed as
        # chars//4 at render time so incremental small deltas never
        # under-count via repeated integer-division truncation). Reset
        # whenever the phase WORD changes (a fresh sub-phase's own count,
        # e.g. reasoning tokens while "thinking" vs. text tokens while
        # "writing" -- never a running total across both) and at
        # `start_phase_clock`/`go_idle`.
        self.received_chars = 0
        # The currently-running tool's own name ("Bash" in "tool Bash
        # 4 s") -- set by `set_tool_name`, cleared whenever the phase word
        # changes away from "tool".
        self.running_tool_name: "str | None" = None
        self.new_count = 0
        # U5 scope D: the `statusLine` command's own last output (None
        # until the first successful run, or if none is configured).
        self.statusline_text: "str | None" = None
        # 3.3.4.0 R4: a one-line notice shown for a while (`set_notice`: the
        # Ollama steward's note), then gone; None when there is none.
        self.notice_text: "str | None" = None
        self.notice_until: float = 0.0
        self.notice_first = False  # 3.6.0.39: the notice answers a click (set_notice(first=True)): the row makes room
        # Halo 2.0.3 round 5b (brief item 7): `ol:`-only throughput, right
        # next to the model chip -- None/None/None (segment omitted
        # entirely) until the first `ol:` reply of the session, or after a
        # switch away from `ollama` (`apply_status` always overwrites
        # these three together, never partially, so a stale reading from
        # a previous model can never survive a model switch).
        self.ollama_tokens_per_second: "float | None" = None
        self.ollama_warming = False  # Halo 3.3.5.0 R4: the last call loaded the model first
        self.ollama_prefill_seconds: "float | None" = None
        self.ollama_offloaded: "bool | None" = None
        # An explicit ASCII-glyph override for the remote chip (None =
        # decide from terminal truecolor support).
        self.hud_ascii: "bool | None" = None
        self._refresh_display()

    def set_statusline_text(self, text: "str | None") -> None:
        self.statusline_text = text
        self._refresh_display()

    def set_notice(self, text: "str | None", seconds: float = 30.0, *, first: bool = False) -> None:
        """3.3.4.0 R4: show `text` (one line) in the bar for `seconds`, then drop it. 3.6.0.39, `first`: the line
        answers what the person just did with the pointer (a click's reason, the hint of a rest), so it must be
        readable NOW: while it shows, the row's other parts make room for it (`_refresh_display`). Every other notice
        is drawn as before: after everything else, as far as the row goes."""
        self.notice_text = (str(text).splitlines() or [""])[0][:160] if text else None
        self.notice_first = bool(first and self.notice_text)
        self.notice_until = time.monotonic() + max(0.0, float(seconds))
        self._refresh_display()
        if self.notice_text:
            try:
                self.set_timer(max(0.1, float(seconds)), self._expire_notice)
            except Exception:  # not mounted: the next refresh past `notice_until` drops it
                pass

    def _expire_notice(self) -> None:
        if self.notice_text and time.monotonic() >= self.notice_until - 0.05:
            self.notice_text = None
            self._refresh_display()

    def notice_shown(self) -> "str | None":
        return self.notice_text if self.notice_text and time.monotonic() < self.notice_until else None

    def on_click(self, event) -> None:
        # 1.0.1 hotfix 16: "a click on the 'N new' indicator" re-anchors
        # the transcript -- the whole bar is the click target (it renders
        # as one `rich.Text` line with no addressable sub-regions) rather
        # than only the exact glyph, which is a no-op in practice since
        # this only ever does anything while `new_count` is nonzero.
        if self.new_count and hasattr(self.app, "action_scroll_transcript_end"):
            self.app.action_scroll_transcript_end()

    def apply_status(self, data: dict) -> None:
        if data.get("model"):
            self.model = data["model"]
        if data.get("permission_mode"):
            self.mode = data["permission_mode"]
        if data.get("effort") is not None:
            self.effort = data["effort"]
        if data.get("cost_usd") is not None:
            self.cost_usd = data["cost_usd"]
        if isinstance(data.get("cost_complete"), bool):
            self.cost_complete = data["cost_complete"]
        # Round 5e: "saved $x" -- only ever carried by a message_end whose
        # turn actually was ol:/hf:local/hf:mlx; absent (not merely falsy)
        # on every other turn, so a later cloud-model turn in the SAME
        # session never blanks out an earlier real reading.
        if data.get("saved_usd") is not None:
            self.saved_usd = data["saved_usd"]
        # 1.0.1 hotfix 14: keep the raw tokens/limit (not just the derived
        # percentage) so `_refresh_display` can render "ctx 12k/1M 1%" --
        # each only overwrites its own attribute when THIS event actually
        # carries a real number, same "absent means unchanged" rule every
        # other field here already follows (an idle-phase status fired with
        # no context data must never blank out the last real reading).
        tokens = data.get("context_tokens")
        if isinstance(tokens, (int, float)) and not isinstance(tokens, bool):
            self.context_tokens = tokens
        limit = data.get("context_limit")
        if isinstance(limit, (int, float)) and not isinstance(limit, bool):
            self.context_limit = limit
        self.context_pct = round(100.0 * self.context_tokens / self.context_limit, 1) if self.context_limit else None
        total_in = data.get("total_input_tokens")
        if isinstance(total_in, (int, float)) and not isinstance(total_in, bool):
            self.total_input_tokens = total_in
        total_out = data.get("total_output_tokens")
        if isinstance(total_out, (int, float)) and not isinstance(total_out, bool):
            self.total_output_tokens = total_out
        mcp = data.get("mcp") or {}
        if isinstance(mcp, dict):
            self.mcp_connected = mcp.get("connected", self.mcp_connected)
            self.mcp_total = mcp.get("total", self.mcp_total)
        # Halo 2.0.3 round 5b: the three `ollama_*` fields are only ever
        # sent TOGETHER, by `Session.status_event` -- a partial status dict
        # from elsewhere in dispatch.py (e.g. a bare `{"phase": ...}`) never
        # carries this key at all, so checking for its PRESENCE (not just
        # "not None") is what lets a genuine `None` (the route switched
        # away from `ollama`) actually CLEAR a stale reading instead of a
        # bare `.get(...) is not None` guard leaving it stuck forever.
        if "ollama_tokens_per_second" in data:
            self.ollama_tokens_per_second = data["ollama_tokens_per_second"]
            self.ollama_prefill_seconds = data.get("ollama_prefill_seconds")
            self.ollama_offloaded = data.get("ollama_offloaded")
            self.ollama_warming = bool(data.get("ollama_warming"))
        phase = data.get("phase")
        if phase and phase != self.phase:
            self.phase = phase
            self._phase_started_at = time.monotonic()
        self._refresh_display()

    # ---- Halo 2.0.1 W2b: the liveness cluster (liveness-tips-brief Part A3)
    # -- `tui/dispatch.py`'s own `phase`/`tool_use_ready`/`thinking_delta`/
    # `text_delta`/`turn_done` handlers are the only callers. Kept SEPARATE
    # from `apply_status`'s own generic phase diffing above (still used
    # as-is for "compacting"/"idle" from a plain `status` event) because
    # the elapsed CLOCK and the phase WORD reset independently here: the
    # clock only resets at a NEW model call (`phase(request_sent)`) or a
    # fresh wait (`phase(waiting_for_model)`), never at an internal word
    # change like thinking -> writing within the SAME call (A3's own
    # "⠋ thinking 18 s"/"⠙ writing 23 s" -- 5 more seconds, not reset to
    # zero), while the received-token counter resets at EVERY word change
    # (a fresh sub-phase's own count, not a running total across both). ---

    def start_phase_clock(self, word: str) -> None:
        """A NEW model call is starting (`phase(state="request_sent")`) or
        a fresh wait begins (`phase(state="waiting_for_model")`): resets
        the elapsed clock AND the received-token counter to zero."""
        self.phase = word
        self._phase_started_at = time.monotonic()
        self.received_chars = 0
        self.running_tool_name = None
        self._refresh_display()

    def set_phase_word(self, word: str) -> None:
        """An internal transition WITHIN the current call (thinking ->
        writing -> tool, or back) -- the elapsed clock keeps running;
        only a CHANGED word resets the received-token counter (and clears
        the running tool's name once the word moves away from "tool")."""
        if word != self.phase:
            self.phase = word
            self.received_chars = 0
            if word != "tool":
                self.running_tool_name = None
        self._refresh_display()

    def set_tool_name(self, name: "str | None") -> None:
        self.running_tool_name = name
        self._refresh_display()

    def add_received_chars(self, n: int) -> None:
        self.received_chars += max(0, n)
        self._refresh_display()

    def go_idle(self) -> None:
        """`turn_done`: "the cluster returns to idle" -- also where the
        received-token counter/running tool name get their own reset, so
        neither can ever carry a stale reading into the NEXT turn (the
        "stuck-glyph defect" this brief's A3 calls out by name)."""
        self.phase = "idle"
        self.received_chars = 0
        self.running_tool_name = None
        self._refresh_display()

    def apply_context_pct(self, pct) -> None:
        if pct is not None:
            self.context_pct = pct
            self._refresh_display()

    def apply_cost(self, cost_usd) -> None:
        if cost_usd is not None:
            self.cost_usd = cost_usd
            self._refresh_display()

    def set_or_balance(self, segment_text: "str | None", *, fetched_at: "float | None" = None) -> None:
        """H15 part 2 addendum 4: called only on a SUCCESSFUL background
        fetch (`tui/slash.py`'s own OpenRouter balance worker) -- a failed
        fetch never calls this at all, so a good reading just ages (and
        eventually dims) rather than disappearing. `segment_text` is
        ALREADY formatted (`providers/openrouter_account.py::format_status_
        bar_segment` -- "OR $12.40 left"/"OR $3.21 used", this widget never
        decides the figure or the verb itself). `fetched_at` defaults to now
        (`time.monotonic()`); a test passes an explicit backdated value to
        simulate staleness without a real 10-minute wait."""
        self.or_balance_text = segment_text
        self.or_balance_fetched_at = time.monotonic() if fetched_at is None else fetched_at
        self.set_provider_balance("openrouter", segment_text, fetched_at=self.or_balance_fetched_at)

    def set_provider_balance(self, provider: str, segment_text: "str | None", *,
                              fetched_at: "float | None" = None) -> None:
        """Halo 2.0.4 round 3 (deliverable 2): the generic form of
        `set_or_balance` -- any provider's own background balance worker
        (see `tui/slash.py`) calls this with its own canonical provider
        name (`enablement.canonical()`'s own spelling, e.g.
        "experiential") instead of a dedicated method per provider.
        `set_or_balance` itself now forwards here for "openrouter" so the
        two can never disagree."""
        self.balance_segments[provider] = segment_text
        self.balance_fetched_ats[provider] = time.monotonic() if fetched_at is None else fetched_at
        self._refresh_display()

    def _active_balance(self) -> "tuple[str | None, float | None]":
        """`(segment_text, fetched_at)` for the chip -- the model
        currently shown (`self.model`'s own `<prefix>:...` form, mapped
        through `enablement.canonical()`) when IT has a reading of its
        own, else OpenRouter's (the pre-round-3 behaviour, unconditional,
        kept as the fallback so a box that only ever populated the
        OpenRouter segment -- every existing test -- renders exactly as
        it always did)."""
        provider = None
        if self.model and ":" in self.model:
            try:
                from halo_harness.providers.enablement import canonical
                provider = canonical(self.model.split(":", 1)[0])
            except Exception:
                provider = None
        if provider and provider in self.balance_segments:
            return self.balance_segments.get(provider), self.balance_fetched_ats.get(provider)
        return self.balance_segments.get("openrouter"), self.balance_fetched_ats.get("openrouter")

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self._refresh_display()

    def set_pending_permission(self, pending: bool, *, waiting: bool = False, five: bool = False) -> None:
        """3.6.0.2 P5 batch 4 (J1 M5): `waiting` -- the permission card waits (its keys now type into the box), so
        the tag says how to reach it instead of listing keys. 3.6.0.37 P14: `five` -- the card draws its fifth answer
        (a suggested rule), so the key list ends "· 5 ask"."""
        waiting = bool(waiting) and bool(pending)
        five = bool(five) and bool(pending)
        if pending == self.permission_pending and waiting == self.permission_waiting and five == self.permission_five:
            return
        self.permission_pending = pending
        self.permission_waiting = waiting
        self.permission_five = five
        self._refresh_display()

    def set_needs_you(self, count: int) -> None:
        if count != self.needs_you_count:
            self.needs_you_count = count
            self._refresh_display()

    def set_agents_running(self, count: int) -> None:
        count = max(0, count)
        if count != self.agents_running:
            self.agents_running = count
            self._refresh_display()

    def set_background_activity(self, *, bg_jobs: int, oldest_elapsed_s: "float | None",
                                bg_kinds: str = "", hang_watch_s: "float | None" = None) -> None:
        """Round C: called every second (`BridgeApp._tick_background_
        activity`), whether or not a turn is running -- unlike every
        other setter here, this one ALWAYS redraws (never gated on "did
        anything change") so the elapsed-seconds text visibly keeps
        ticking up on its own, the same liveness convention `tick_
        spinner`'s own live phase segment already follows.

        2.0.6 round 1: `bg_kinds` (one word per running job, counted)
        and `hang_watch_s` (the watchdog's stall clock, None when the
        heartbeat is healthy) ride the same call."""
        self.bg_jobs_running = max(0, bg_jobs)
        self.oldest_bg_elapsed_s = oldest_elapsed_s
        self.bg_kinds = bg_kinds or ""
        self.hang_watch_s = hang_watch_s
        self._refresh_display()

    def set_offline(self, value: bool) -> None:
        """Round 5e: direct, immediate push -- same reasoning as
        `set_effort` (offline mode is a plain attribute change the user
        just made, never something worth waiting for the next `status`
        event to happen to carry)."""
        value = bool(value)
        if value != self.offline:
            self.offline = value
            self._refresh_display()

    def set_saved_usd(self, saved_usd: "float | None") -> None:
        if saved_usd is not None:
            self.saved_usd = saved_usd
            self._refresh_display()

    def set_remote_attached(self, count: int) -> None:
        """2.0.9 round 4: the attached-phone count behind the `remote` chip."""
        count = max(0, int(count or 0))
        if count != self.remote_attached:
            self.remote_attached = count
            self._refresh_display()

    def set_transport(self, text: "str | None") -> None:
        """3.3.13.0 R3: with no phone attached, the chip names the transport that listens (or its stopped service)."""
        text = (text or "").strip() or None
        if text != getattr(self, "transport_chip", None):
            self.transport_chip = text
            self._refresh_display()

    def set_voice(self, chip: "str | None") -> None:
        """3.3.9.0 R2: the mic chip beside the remote one (tui/voice_view.py); None: voice is off."""
        self.voice_chip = chip or None
        self._refresh_display()

    def _remote_str(self) -> str:
        try:  # 3.0.5.0: a private session (--private, /private on) shows a `private` chip here
            from halo_harness.remote.runtime import private_chip as _private
            if _private():
                return "private"
        except Exception:
            pass
        from halo_harness.theme import supports_truecolor
        ascii_mode = self.hud_ascii if self.hud_ascii is not None else not supports_truecolor()
        if not self.remote_attached:
            transport = getattr(self, "transport_chip", None)
            return f"{'<>' if ascii_mode else chr(0x21C4)} {transport}" if transport else ""
        return remote_chip(self.remote_attached, ascii_mode)

    def set_gov_state(self, state: "tuple | None") -> None:
        """2.0.5 round 4: `(rate, ceiling, cooldown_remaining)` for this
        session's model host bucket, or None to clear the segment. The
        segment itself only renders while rate < ceiling (see
        _refresh_display)."""
        self.gov_state = state
        self._refresh_display()

    def set_effort(self, effort: "str | None") -> None:
        # 1.0.1 hotfix 20.3: `/effort`'s own immediate UI update -- unlike
        # apply_status's fields, this DOES accept None (a switch to a model
        # with no adjustable effort at all clears the tag), since it's
        # always called deliberately with the session's freshly-read value,
        # never from a status event that might just be "not touched".
        self.effort = effort
        self._refresh_display()

    def set_new_count(self, n: int) -> None:
        if n != self.new_count:
            self.new_count = n
            self._refresh_display()

    def set_cwd_branch(self, cwd: str, branch: str) -> None:
        self.cwd, self.branch = cwd, branch
        self._refresh_display()

    def tick_spinner(self) -> None:
        if self.phase in _LIVE_PHASE_WORDS or self.phase in ("running", "compacting"):
            self.spinner_index = (self.spinner_index + 1) % len(SPINNER_FRAMES)
        self._refresh_display()

    def _context_style(self) -> str:
        if self.context_pct is None:
            return "dim"
        if self.context_pct >= 90:
            return "bold red"
        if self.context_pct >= 70:
            return "yellow"
        return "green"

    def _refresh_display(self) -> None:
        # Named to avoid shadowing `Widget._render()` (a REAL Textual
        # internal called during layout to get this widget's Visual --
        # overriding it broke `get_content_height` outright).
        #
        # 1.0.1 hotfix 14: `ctx_str`/`cost_str` can NEVER be the literal
        # "ctx ?"/"$?" any more -- `format_status_context`/`format_status_
        # cost` (model_display.py, shared with the model-listing row
        # format from hotfix 12) always produce a real string, falling back
        # to used-tokens-alone or raw token totals when a limit/price
        # genuinely isn't known.
        ctx_str = format_status_context(self.context_tokens, self.context_limit)
        cost_str = format_status_cost(self.cost_usd, self.total_input_tokens, self.total_output_tokens,
                                      complete=self.cost_complete)
        # Round 5e: " · saved $x" appended to the SAME chip, never a
        # separate segment -- `format_status_cost` itself stays untouched
        # (shared with the model-listing row format, per its own docstring;
        # changing its signature would ripple into that unrelated caller).
        if self.saved_usd:
            cost_str = f"{cost_str} · saved ${self.saved_usd:.4f}"
        # Round 5e: a short, never-dropped "offline" tag, same segment
        # style as effort_str below -- blank (no segment) when offline mode
        # is off, the ordinary case.
        offline_str = "offline" if self.offline else ""
        remote_str = " · ".join(x for x in (getattr(self, "voice_chip", None), self._remote_str()) if x)  # 3.3.9.0 R2: mic
        # Halo 2.0.3 round 5b (brief item 7): "41 tok/s · prefill 1.2 s"
        # (plus "· offloaded"), right next to the model chip -- "" (no
        # segment) before the first `ol:` reply of the session, or on any
        # other route.
        throughput_str = format_ollama_throughput(self.ollama_tokens_per_second, self.ollama_prefill_seconds,
                                                    self.ollama_offloaded, warming=self.ollama_warming)
        # H15 part 2 addendum 4: "OR $12.40 left"/"OR $3.21 used" --
        # omitted entirely (blank, no segment at all, same convention as
        # effort_str/permission_str below) until a fetch has ever
        # succeeded; dimmed (never hidden) once the reading is more than
        # 10 minutes old.
        # Halo 2.0.4 round 3 (deliverable 2): the ACTIVE provider's own
        # balance segment when it has one, else OpenRouter's -- see
        # `_active_balance`'s own docstring for why that fallback keeps
        # every pre-round-3 reading (OpenRouter-only) rendering exactly
        # as before.
        _active_text, _active_fetched_at = self._active_balance()
        or_balance_str = _active_text or ""
        or_balance_stale = (_active_fetched_at is not None
                             and (time.monotonic() - _active_fetched_at) > 600)
        # Halo 2.0.5 round 4: "gov 4.0 rps / cooldown 12 s" -- ONLY while a
        # governed bucket of this session's model host is below its
        # ceiling (a paced or cooling gateway); a healthy gateway shows
        # nothing, same convention as every other optional segment.
        # `gov_state` (set_gov_state) is (rate, ceiling,
        # cooldown_remaining) or None.
        gov_str = ""
        if self.gov_state is not None:
            _gr, _gc, _gcd = self.gov_state
            if _gc and _gr < _gc:
                _cd = f" / cooldown {_gcd:.0f} s" if _gcd and _gcd > 0 else ""
                gov_str = f"gov {_gr:.1f} rps{_cd}"
        mode_str = mode_glyph(self.mode)
        mcp_style = "green" if (self.mcp_total and self.mcp_connected == self.mcp_total) else "yellow"
        mcp_str = f"MCP {self.mcp_connected}/{self.mcp_total}"
        # Halo 2.0.1 W2b (liveness-tips-brief Part A3): "⠋ thinking 18 s ·
        # ↓412", "⠙ writing 23 s · ↓1.2k", "⠹ tool Bash 4 s", "⠸ waiting
        # 3 s" -- the phase WORD plus elapsed (and, for thinking/writing, a
        # received-token counter) so a frozen UI is distinguishable from a
        # silent model purely by whether this segment is still changing.
        # "running"/"compacting" keep their pre-2.0.1 bare "glyph elapsed"
        # form -- outside this brief's scope.
        spinner_str = ""
        elapsed_str = ""
        glyph = SPINNER_FRAMES[self.spinner_index]
        if self.phase in _LIVE_PHASE_WORDS:
            elapsed_str = format_elapsed_seconds(time.monotonic() - self._phase_started_at)
            if self.phase == "tool":
                word = f"tool {self.running_tool_name}" if self.running_tool_name else "tool"
                spinner_str = f"{glyph} {word} {elapsed_str}"
            elif self.phase == "waiting":
                spinner_str = f"{glyph} waiting {elapsed_str}"
            else:  # "thinking" | "writing"
                tok_str = format_live_token_count(self.received_chars // 4)
                spinner_str = f"{glyph} {self.phase} {elapsed_str} · ↓{tok_str}"
        elif self.phase in ("running", "compacting"):
            elapsed = time.monotonic() - self._phase_started_at
            spinner_str = f"{glyph} {elapsed:.0f}s"
        new_str = f"↓ {self.new_count} new" if self.new_count else ""
        # 1.0.1 hotfix 20.3: a short effort tag next to the mode glyph --
        # blank (no segment at all) for a model with no adjustable effort,
        # never a placeholder like "ctx ?"/"$?" would have been.
        effort_str = self.effort or ""
        # 1.0.1 hotfix 17.3: impossible to miss -- rendered in the warning
        # style, same widths math as every other segment below.
        permission_str = (PERMISSION_WAITING_TAG if self.permission_waiting
                          else "permission needed: 1 yes · 2 session · 3 always · 4 no"
                          + (" · 5 ask" if self.permission_five else "")) \
            if self.permission_pending else ""
        # Halo 2.0.1 W3a (finding 16 / PendingDock): "needs you · N" -- 0
        # omits the segment entirely, same convention as every other
        # optional one here. Suppressed specifically when it would be
        # REDUNDANT with permission_str (a single PermissionCard pending,
        # N==1 -- permission_str already says a request needs an answer,
        # in more detail) -- still shown whenever N>1 (a real queue behind
        # it, which permission_str alone never conveys) or for a lone
        # question/plan card (permission_pending is False there, so there
        # is nothing else saying so at all).
        needs_you_str = (f"needs you · {self.needs_you_count}"
                          if self.needs_you_count and not (self.permission_pending and self.needs_you_count == 1)
                          else "")
        # Halo 2.0.2 round 3 (brief C): "agents N" (running count), 0 omits
        # it entirely -- same convention as needs_you_str just above.
        agents_str = f"agents {self.agents_running}" if self.agents_running else ""
        # Halo 2.0.2 round C: "bg jobs N" (background Bash jobs, separate
        # from sub-agents) plus, when anything at all is running, the
        # OLDEST one's own elapsed time -- so a quiet screen with real
        # work still running elsewhere never reads as just "idle".
        bg_jobs_str = f"bg jobs {self.bg_jobs_running}" if self.bg_jobs_running else ""
        if bg_jobs_str and self.bg_kinds:
            bg_jobs_str = f"{bg_jobs_str} ({self.bg_kinds})"
        hang_str = f"⏠ hang-watch {format_elapsed_seconds(self.hang_watch_s)}" if self.hang_watch_s else ""
        oldest_str = (f"oldest {format_elapsed_seconds(self.oldest_bg_elapsed_s)}"
                      if self.oldest_bg_elapsed_s is not None and (self.agents_running or self.bg_jobs_running)
                      else "")
        loc_str = self.cwd if not self.branch else f"{self.cwd} ({self.branch})"
        model_label = self.model
        model_style = "bold"

        # point 4: order is model, ctx, cost, mode, THEN cwd/branch and MCP
        # -- on a narrow terminal the cwd/branch is what shrinks first
        # (down to nothing), and only once THAT alone can't make it fit
        # does the model label itself get left-truncated (with a leading
        # "…" -- `truncate_label_left` -- so the end of a long ref, the
        # part that actually distinguishes it from a sibling model, stays
        # visible). `self.size.width` is 0 before this widget's first
        # layout pass (e.g. a bare unit test that never mounted it) --
        # skip shrinking entirely then, same as an unbounded-width terminal.
        width = self.size.width
        mcp_shown = True
        or_balance_shown = bool(or_balance_str)
        throughput_shown = bool(throughput_str)
        if width and self.cwd:
            def _overflow(loc: str, mcp_on: bool, bal_on: bool, tp_on: bool) -> int:
                bits = [b for b in (ctx_str, cost_str, bal_on and or_balance_str, mode_str, effort_str,
                                     offline_str, remote_str, permission_str, needs_you_str, agents_str, bg_jobs_str,
                                     oldest_str, hang_str, mcp_on and mcp_str, tp_on and throughput_str,
                                     gov_str, spinner_str, new_str) if b]
                # Each segment below is rendered as "<text> " with a "│ "
                # separator before it -- 3 extra columns per segment is
                # that separator plus its own trailing space, a close-
                # enough approximation of the real layout to decide when to
                # shrink (not a character-exact fit -- Rich wraps a genuine
                # overflow instead of clipping, so erring a little wide
                # costs nothing).
                fixed_width = sum(len(b) + 3 for b in bits) + len(model_label) + 3
                return fixed_width + len(loc) + 3 - width

            over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            # W2c (live-capture polish): a 140-column terminal used to
            # character-slice the cwd ("/home/kali" -> "/home/kal" -> "/
            # home/k") while the MCP/balance segments stayed fixed-width,
            # untouchable -- unreadable, and not even a real path any more.
            # Low-priority segments now drop WHOLESALE instead, in this
            # order: the round-5b throughput segment (newest, least
            # critical), then MCP, then the OR balance; only once all
            # three are already gone does the cwd itself give way,
            # shortened to just its last path component (never a character
            # slice). The cwd disappears entirely, and the model label
            # starts shrinking, only as the final resort -- unchanged from
            # before this brief.
            if over > 0 and throughput_shown:
                throughput_shown = False
                over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            if over > 0 and mcp_shown:
                mcp_shown = False
                over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            if over > 0 and or_balance_shown:
                or_balance_shown = False
                over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            if over > 0 and loc_str:
                shortened = _cwd_last_component(self.cwd)
                loc_str = f"{shortened} ({self.branch})" if self.branch else shortened
                over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            if over > 0 and loc_str:
                loc_str = ""
                over = _overflow(loc_str, mcp_shown, or_balance_shown, throughput_shown)
            if over > 0:
                model_label = truncate_label_left(model_label, max(4, len(model_label) - over))
        if not mcp_shown:
            mcp_str = ""
        if not or_balance_shown:
            or_balance_str = ""
        if not throughput_shown:
            throughput_str = ""

        # 3.6.0.39: a click's own line (`set_notice(..., first=True)`: the hint of a rest, the reason a path cannot be
        # shown). A notice is the row's last part and the fit above does not count it: in a row already full it began
        # at the terminal's edge and could not be read. While such a line shows, the row makes room for it, one part
        # at a time until it fits: throughput, MCP, the balance, the folder (its last name, then none), the effort,
        # the cost, the context meter; then the model's label is shortened. What a person acts on or watches is never
        # given up for it: the mode, a permission that waits, "needs you", agents, background jobs, the live clock.
        # The row is counted in cells exactly as it is drawn below (the meter's own bar too, which the fit above
        # leaves out). Every other notice ("loading <model>" for two minutes, a finished background job, voice) takes
        # no room from anything: the row is the released one, the notice after it.
        # A `statusLine` script's text is the row's very last part, after a notice, and no fit counts it. While a
        # click's line shows it stays only when the row holds the line AND it, whole, with nothing given up; else it
        # waits until the line is gone (drawn after a cut line it made the row wider than the terminal, and the cut
        # word left the row). And when the parts that are never given up leave the line fewer than _CLICK_LINE_MIN
        # cells whatever else goes, nothing goes: the row stays as it was and the line is not drawn.
        notice_now = self.notice_shown()
        claim = notice_now if (notice_now and self.notice_first and width) else None
        ctx_shown = cost_shown = True
        claim_drawn = bool(claim)
        statusline_shown = True
        if claim:
            def _cells() -> int:
                n = cell_len(model_label) + 2
                if throughput_str:
                    n += cell_len(throughput_str) + 1
                if ctx_shown:
                    n += cell_len(ctx_str) + 3 + (_CTX_BAR_COLS if self.context_limit else 0)
                if cost_shown:
                    n += cell_len(cost_str) + 3
                n += cell_len(mode_str) + 3
                for part in (or_balance_str, effort_str, offline_str, remote_str, permission_str, needs_you_str,
                             agents_str, bg_jobs_str, oldest_str, hang_str, loc_str, mcp_str, gov_str, spinner_str,
                             new_str):
                    if part:
                        n += cell_len(part) + 3
                return n

            def _short() -> int:  # how many cells the row is short of holding the click's line whole at its end
                return _cells() + cell_len(claim) + 3 - width

            if self.statusline_text:
                try:
                    statusline_cells = Text.from_ansi(self.statusline_text).cell_len + 3
                except Exception:
                    statusline_cells = cell_len(self.statusline_text) + 3
                statusline_shown = _short() + statusline_cells <= 0
            kept = (throughput_str, mcp_str, or_balance_str, loc_str, effort_str, cost_shown, ctx_shown, model_label)
            if _short() > 0:
                throughput_str = ""
            if _short() > 0:
                mcp_str = ""
            if _short() > 0:
                or_balance_str = ""
            if _short() > 0 and loc_str:
                last = _cwd_last_component(self.cwd)
                loc_str = f"{last} ({self.branch})" if self.branch else last
            if _short() > 0:
                loc_str = ""
            if _short() > 0:
                effort_str = ""
            if _short() > 0:
                cost_shown = False
            if _short() > 0:
                ctx_shown = False
            if _short() > 0:
                model_label = truncate_label_left(model_label, max(4, len(model_label) - _short()))
            if width - _cells() - 2 < min(_CLICK_LINE_MIN, cell_len(claim) + 1):
                (throughput_str, mcp_str, or_balance_str, loc_str, effort_str, cost_shown, ctx_shown,
                 model_label) = kept
                claim_drawn = False
                statusline_shown = True

        text = Text()
        text.append(f" {model_label} ", style=model_style)
        if throughput_str:
            text.append(f"{throughput_str} ", style="dim")
        if ctx_shown:
            text.append("│ ", style="dim")
            if self.context_limit:
                filled = max(0, min(10, round((self.context_pct or 0) / 10)))
                bar = "#" * filled + "-" * (10 - filled)
                text.append(f"{_CTX_BAR.format(bar=bar)}{ctx_str} ", style=self._context_style())
            else:
                text.append(f"{ctx_str} ", style="dim")
        if cost_shown:
            text.append("│ ", style="dim")
            text.append(f"{cost_str} ", style="dim")
        if or_balance_str:
            text.append("│ ", style="dim")
            text.append(f"{or_balance_str} ", style="dim" if or_balance_stale else "")
        text.append("│ ", style="dim")
        text.append(f"{mode_str} ", style="bold cyan")
        if effort_str:
            text.append("│ ", style="dim")
            # Halo 3.3.5.0 R0 (e): "effort n/a" (a model whose effort does nothing) is muted
            text.append(f"{effort_str} ", style="dim" if effort_str == "effort n/a" else "magenta")
        if offline_str:
            text.append("│ ", style="dim")
            text.append(f"{offline_str} ", style="bold yellow")
        if remote_str:
            text.append("│ ", style="dim")
            text.append(f"{remote_str} ", style="bold green")
        if permission_str:
            text.append("│ ", style="dim")
            text.append(f"{permission_str} ", style="bold yellow")
        if needs_you_str:
            text.append("│ ", style="dim")
            text.append(f"{needs_you_str} ", style="bold yellow")
        if agents_str:
            text.append("│ ", style="dim")
            text.append(f"{agents_str} ", style="cyan")
        if bg_jobs_str:
            text.append("│ ", style="dim")
            text.append(f"{bg_jobs_str} ", style="cyan")
        if oldest_str:
            text.append("│ ", style="dim")
            text.append(f"{oldest_str} ", style="dim")
        if hang_str:
            # 2.0.6 round 1: the watchdog's stall clock, bold so it is
            # the first thing read -- it means the UI pump itself is
            # struggling, and that is exactly when the owner wonders
            # whether anything is alive.
            text.append("│ ", style="dim")
            text.append(f"{hang_str} ", style="bold yellow")
        if loc_str:
            text.append("│ ", style="dim")
            text.append(f"{loc_str} ", style="dim")
        if mcp_str:
            # W2c: MCP is now a droppable low-priority segment (see the
            # shrink cascade above) -- guarded the same way or_balance_str/
            # spinner_str/new_str already were, so dropping it removes the
            # WHOLE "│ MCP n/m " chunk instead of leaving a bare separator.
            text.append("│ ", style="dim")
            text.append(f"{mcp_str} ", style=mcp_style)
        if gov_str:
            # 2.0.5 round 4: the Governor segment -- same guarded-chunk
            # convention; only ever present while a bucket is paced below
            # its ceiling.
            text.append("│ ", style="dim")
            text.append(f"{gov_str} ", style="yellow")
        if spinner_str:
            # U5 must-do: "compacting" (Session._run_compaction's own
            # "Compacting..." indicator, via the new `compaction` event
            # handler in tui/dispatch.py) gets the SAME live spinner a
            # running turn already does.
            text.append("│ ", style="dim")
            text.append(f"{spinner_str} ", style="bold yellow")
        if new_str:
            text.append("│ ", style="dim")
            text.append(f"{new_str} ", style="bold magenta")
        if claim:
            # the click's line: whole when the row holds it; else as much as the row holds, ending in "…" at the
            # terminal's last cell (never past the edge, where it could not be seen to be cut); not at all when
            # fewer than _CLICK_LINE_MIN cells of it could show (the row then gave nothing up, above)
            line = Text(claim, style="bold cyan")
            room = width - text.cell_len - 2
            if not claim_drawn:
                pass
            elif room >= line.cell_len + 1:
                text.append("│ ", style="dim")
                text.append_text(line)
                text.append(" ")
            elif room >= _CLICK_LINE_MIN:
                line.truncate(room, overflow="ellipsis")
                text.append("│ ", style="dim")
                text.append_text(line)
        elif notice_now:
            text.append("│ ", style="dim")
            text.append(f"{notice_now} ", style="bold cyan")
        if self.statusline_text and statusline_shown:
            text.append("│ ", style="dim")
            # U5 scope D: a `statusLine` script's own ANSI colour codes
            # (a common thing for these scripts to emit) are preserved,
            # not stripped -- `Text.from_ansi` is Rich's own parser for
            # exactly this, so a red/green segment in the script's output
            # renders as red/green here too, not literal escape bytes.
            try:
                text.append_text(Text.from_ansi(self.statusline_text))
            except Exception:
                text.append(self.statusline_text)
            text.append(" ")
        update_in_place(self, text)
