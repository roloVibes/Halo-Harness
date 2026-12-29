"""halo_harness.tui.app -- `BridgeApp`, the full-screen Textual UI (D-TUI
scope B). Composition: `Transcript` fills, `CompletionPopup` overlays, a
prompt row (glyph + `PromptInput`) and `StatusBar` dock the bottom. A 30 Hz
`_drain` timer pulls events from `controller.events` (a real `Controller`'s
queue, filled by its worker thread) AND `self._local_events` (fed
synchronously by `submit()` for a scripted `FakeController`, which returns
its events directly rather than through a queue) with an 8 ms budget,
coalesces them (`tui/events.py::drain_queue`), and applies each one
(`tui/dispatch.py::apply_event`) -- the ONLY code path that ever touches a
widget, so nothing here is ever called from another thread.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import functools
import inspect
import logging
import os
import queue
import re
from halo_harness import subprocess_safe as subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Static

from halo_harness import events as ev
from halo_harness.tui import keys as tui_keys
from halo_harness.tui import theme as tui_theme
from halo_harness.tui.dispatch import apply_event
from halo_harness.tui.draft_copy import COPY_DRAFT_KEYS, ShiftDragHint
from halo_harness.tui.events import drain_queue
from halo_harness.tui.keys import DOUBLE_CTRL_C_WINDOW_S, DRAIN_HZ, next_mode
from halo_harness.tui.widgets.input import CompletionPopup, PromptInput
from halo_harness.tui.widgets.pending_dock import PendingDock
from halo_harness.tui.widgets.statusbar import StatusBar
from halo_harness.tui.widgets.transcript import IntroLine, Transcript
from halo_harness.tui.widgets.whichkey import WhichKeyOverlay

# U5 scope A: chord actions that are really just "run this slash command"
# (session titles/fork/export/stats, git-shadow rewind) reuse the EXACT
# same handler `tui/slash.py` runs for a typed `/name` -- one implementation,
# two triggers. `_METHOD_ACTIONS` covers everything else a chord/remap can
# reach: an actual BridgeApp method, sync or async.
_SLASH_CHORD_ACTIONS = {
    "session:export": "export", "session:rename": "rename", "session:fork": "fork",
    "session:resume": "resume", "session:stats": "stats",
    "rewind:undo": "undo", "rewind:redo": "redo",
}
_METHOD_ACTIONS = {
    "app:commandPalette": "action_command_palette",
    "app:help": "action_show_help",
    "app:toggleVerbose": "action_toggle_verbose",
    "chat:externalEditor": "action_open_editor",
    "chat:clearScreen": "action_clear_view",
    "history:search": "action_history_search",
    "session:nextChild": "action_next_subagent",
    "session:prevChild": "action_prev_subagent",
}

_PASTE_PLACEHOLDER_RE = re.compile(r"\[Pasted text #(\d+) \+\d+ lines\]")

#: 3.6.0.18 L: Ctrl+Q's backstop: the whole budget its path had in 3.6.0.17 (the browsers' end 3 s, stop_for_quit
#: 1 s, controller.quit's join 2 s, then its own 2.5 s timer). Past it, with the way out not begun (a wedged loop),
#: the backstop ends halo through closing.hard_exit.
CTRL_Q_BACKSTOP_S = 8.5


class _RunsNothing(concurrent.futures.ThreadPoolExecutor):
    """3.6.0.18 L: the loop's default executor once the way out began (`BridgeApp._bound_the_way_out`). `submit` hands
    back an already cancelled Future, so a thread worker started late (a call posted while Unmount ran) never runs:
    Textual takes the CancelledError as CANCELLED (no exit code), a Windows timer's sleep ends at once. `shutdown`
    returns at once: asyncio's join at the end of `app.run()` waits on nothing. Never a thread of its own."""

    def submit(self, fn, /, *args, **kwargs):
        future: concurrent.futures.Future = concurrent.futures.Future()
        future.cancel()
        return future

    def shutdown(self, wait=True, *, cancel_futures=False):
        return None

# Halo 2.0.1 W2b (liveness-tips-brief Part B2): "every 15s while the input
# is empty and no turn is running" -- a module-level seam (same convention
# as HANG_HEARTBEAT_THRESHOLD_S just below) a test shrinks before
# constructing/mounting the app, so "idle rotation" doesn't need a real
# 15s wait.
TIP_ROTATE_INTERVAL_S = 15.0

# H15 Part B: hang diagnostics. `_tick_spinner` (set_interval(1.0, ...), see
# on_mount) bumps the heartbeat every second; a SEPARATE OS thread (never
# the asyncio loop itself -- the whole point is to keep working when THAT
# is the thing that's stuck) polls it independently and dumps diagnostics
# once it goes stale past this threshold, at most once a minute while it
# persists (so a long-wedged session doesn't fill the disk with repeats).
HANG_HEARTBEAT_THRESHOLD_S = 15.0
HANG_DUMP_MIN_INTERVAL_S = 60.0
# 1.0.1 part 2 fixpass finding 14: at most this many hang dumps per process
# (a long-lived session that keeps tripping the watchdog must not fill the
# disk), and at most this many hang-*.log files kept on disk across every
# past process's runs (pruned once, at startup).
MAX_HANG_DUMPS_PER_PROCESS = 5
MAX_HANG_DUMP_FILES_KEPT = 10
# fx jb12: the threads of the app loop's default pool (asyncio's own default is cpus + 4: 8 on a four-core machine).
# On Windows every Textual timer sleeps on a thread of that pool and cancelling one needs a free thread of it too
# (textual/_win_sleep.py): with every thread asleep, thread workers and the shutdown's timer cancels waited for a
# timer to wake (8.4 s from the quit to the end of app.run on a four-core runner). Threads start only when needed.
APP_POOL_THREADS = 128
_DEBUG_LOG = logging.getLogger("halo_harness.tui")

# 1.0.1 part 2 fixpass finding 17: `--debug`'s own per-keystroke trace
# (`_on_key` below) must never be able to reconstruct a typed secret from
# bridge.log -- a bare printable character (a letter/digit/punctuation key,
# whatever a live terminal happens to name it) logs as this fixed
# placeholder; a named control/navigation key (Enter, Tab, arrows, a
# ctrl+/alt+/shift+ chord, a function key, ...) logs verbatim, exactly as
# before, since none of those can themselves spell out a password/token.
_DEBUG_KEY_PLACEHOLDER = "<char>"
_DEBUG_SAFE_KEY_NAMES = frozenset({
    "enter", "tab", "escape", "backspace", "delete", "insert", "space",
    "up", "down", "left", "right", "home", "end", "pageup", "pagedown",
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
})
_DEBUG_SAFE_KEY_PREFIXES = ("ctrl+", "alt+", "shift+")


def _debug_key_repr(key: str) -> str:
    """See `_DEBUG_KEY_PLACEHOLDER`'s own module-level comment."""
    if key in _DEBUG_SAFE_KEY_NAMES or key.startswith(_DEBUG_SAFE_KEY_PREFIXES):
        return key
    return _DEBUG_KEY_PLACEHOLDER


def _ask_key(card) -> str:
    """3.6.0.2 P5/P73: which ask a card answers -- its request id, a plan card's too (never the bare key "plan")."""
    return str(getattr(card, "request_id", "") or "")


def _expand_pasted(text: str, pasted: Optional[dict]) -> str:
    """review finding 4: `PromptInput` shows/logs `[Pasted text #n +N
    lines]` but the MODEL must see the real content -- expand every
    placeholder back to `pasted[n]` (the full text `_on_paste` stashed),
    leaving anything unmatched (a stale/unknown index) untouched rather
    than raising."""
    if not pasted or "[Pasted text #" not in text:
        return text

    def _sub(m: "re.Match") -> str:
        try:
            n = int(m.group(1))
        except ValueError:
            return m.group(0)
        return pasted.get(n, m.group(0))

    return _PASTE_PLACEHOLDER_RE.sub(_sub, text)


def _recalled_pastes(raw) -> dict:
    """A history entry's `pastedContents` as `{int n: text}` -- this
    harness stores the text directly, Claude Code's own file stores
    `{"id", "type", "content"}` objects; JSON keys are strings."""
    out: dict = {}
    if not isinstance(raw, dict):
        return out
    for key, value in raw.items():
        try:
            n = int(key)
        except (TypeError, ValueError):
            continue
        text = value.get("content") if isinstance(value, dict) else value
        if isinstance(text, str):
            out[n] = text
    return out


if sys.platform == "win32":
    # 3.0.2.0: Textual's Windows input loop drops the ESC of every mouse
    # report while NumLock/CapsLock is on, and the rest of the report
    # ("[<35;72;18M") lands in the prompt as text. tui/win32_input.py.
    from halo_harness.tui.win32_input import install as _install_win32_input
    _install_win32_input()


class BridgeApp(App):
    CSS_PATH = "styles.tcss"
    ENABLE_COMMAND_PALETTE = False
    TITLE = "halo"

    # `priority=True` on shift+tab/ctrl+d: both would otherwise be caught
    # first by a closer, non-priority binding from the DOM ancestor chain
    # before ever reaching the App -- `Screen` itself binds bare
    # `shift+tab` to `app.focus_previous` (Textual's default focus-cycle
    # key), and the focused `PromptInput` (a `TextArea`) inherits
    # `ctrl+d -> delete_right`. `action_quit_on_empty` restores the normal
    # forward-delete when the prompt isn't empty, so Ctrl+D only steals the
    # keypress when there's genuinely nothing to delete.
    BINDINGS = [
        Binding("ctrl+c", "interrupt_or_quit", "Quit", priority=True, show=False),
        Binding("ctrl+d", "quit_on_empty", "Quit", priority=True, show=False),
        Binding("escape", "escape_pressed", "Interrupt", show=False),
        Binding("shift+tab", "cycle_mode", "Mode", priority=True, show=False),
        Binding("ctrl+l", "clear_view", "Clear", show=False),
        Binding("ctrl+o", "toggle_verbose", "Verbose", show=False),
        Binding("ctrl+r", "history_search", "History", show=False),
        # Halo 2.0.2 round 3 (brief C item 1): the tasks panel -- a plain
        # (non-priority) binding, same as ctrl+r just above; TasksPanel's
        # OWN "ctrl+t" binding (tui/dialogs/tasks.py) closes it again once
        # that screen is focused, giving the toggle its "again closes it"
        # behaviour without this action needing to inspect `self.screen`.
        Binding("ctrl+t", "toggle_tasks", "Tasks", show=False),
        Binding("f1", "show_help", "Help", show=False),
        Binding("ctrl+space,ctrl+@", "voice_ptt", "Talk", priority=True, show=False),  # 3.3.9.0 R2: push-to-talk
        # U5 scope A: brand-new keys, no existing single-key binding to
        # conflict with -- ctrl+p (palette) and ctrl+e (external editor)
        # are ordinary bindings; ctrl+x is a CHORD PREFIX and needs
        # `priority=True` (like ctrl+c/ctrl+d/shift+tab above) so it's
        # caught before PromptInput/Screen ever see it, regardless of
        # focus -- see `_on_key`'s own docstring for how the SECOND
        # keystroke of the chord is then captured.
        Binding("ctrl+p", "command_palette", "Palette", show=False),
        # Round B fix pass (macOS/VS Code terminal item): Textual's own
        # Input/TextArea bind `ctrl+e` (alongside bare `end`) to "cursor
        # to end of line" -- with the chat prompt (a TextArea) focused,
        # the overwhelmingly common case, that widget-level binding used
        # to win outright and `open_editor` never fired. `priority=True`
        # (the same rung ctrl+c/ctrl+d/ctrl+x/ctrl+end above already use)
        # makes this the app's own first refusal, checked before any
        # focused widget's own bindings.
        Binding("ctrl+e", "open_editor", "Editor", show=False, priority=True),
        Binding("ctrl+x", "chord_prefix", "Chord", priority=True, show=False),
        # 1.0.1 hotfix 16: re-anchor the transcript to follow new output.
        # `ctrl+end` is `priority=True` since nothing else binds it (always
        # reliable, whatever has focus); plain `end` is deliberately NOT
        # priority -- the focused PromptInput (a TextArea) already binds
        # bare `end` to cursor-to-end-of-line, which must keep winning
        # while the prompt has focus (the overwhelmingly common case) --
        # this one only ever fires when something else (a card) is
        # focused instead and doesn't claim the key itself.
        Binding("ctrl+end", "scroll_transcript_end", "Follow output", priority=True, show=False),
        Binding("end", "scroll_transcript_end", "Follow output", show=False),
        # 1.0.1 hotfix 15.6: a hard exit that can't get stuck, unlike
        # double-Ctrl+C's own quit path (see action_force_quit's docstring).
        Binding("ctrl+q", "force_quit", "Force quit", priority=True, show=False),
        # W4c item 2: "Y for the whole transcript of the current turn" --
        # deliberately NOT priority=True (unlike the chord-prefix/quit keys
        # above, which all need to win over a TextArea's own key handling):
        # a bare capital "Y" must still just TYPE while the prompt input has
        # focus (someone writing "Yes"/"Yesterday"/...). Non-priority
        # bindings resolve from the focused widget up to the App, so
        # PromptInput's own printable-character handling already wins
        # whenever it has focus; `check_action` below additionally vetoes
        # this ONE action in that case, as a second, explicit guard (belt-
        # and-suspenders, same philosophy as the clipboard fallback).
        Binding("Y", "copy_turn", "Copy turn", show=False),
        # 3.1.6.0 R5: Ctrl+Shift+C copies the whole chat-box draft (every
        # spelling Textual reports for it, see draft_copy.COPY_DRAFT_KEYS);
        # `/copy draft` is the same copy for terminals that keep the key.
        Binding(COPY_DRAFT_KEYS, "copy_draft", "Copy draft", priority=True, show=False),
    ]

    def __init__(self, controller, *, registry=None, facade=None, tool_registry=None,
                 cwd: Optional[Path] = None, theme_name: Optional[str] = None,
                 tui_setting: Optional[str] = None, initial_prompt: Optional[str] = None,
                 initial_resume_filter: Optional[str] = None, no_inline_images: bool = False,
                 show_intro: bool = False) -> None:
        # `App.__init__` itself calls `get_css_variables()` (to build its
        # initial stylesheet) before returning -- `theme_name` must exist
        # on `self` BEFORE `super().__init__()` runs, not after.
        self.theme_name = theme_name or tui_theme.DEFAULT_THEME
        super().__init__()  # driver: get_driver_class below (R12: quiet on Apple Terminal)
        # 2.0.0 Launch intro: defaults OFF (never auto-detected here) so
        # every existing/future test that constructs a BridgeApp directly
        # without passing this is completely unaffected -- `tui/launch.py`'s
        # `run_tui` is the only real caller that computes the actual
        # tty/--no-intro/config-gated value and passes it explicitly; a
        # pilot that wants to exercise the intro passes `show_intro=True`
        # itself. `self.intro_line` is the currently-typing widget (or None
        # once finished/never shown) -- `_on_key`/`_submit_prompt` skip it.
        self.show_intro = show_intro
        self.intro_line: Optional[IntroLine] = None
        self.controller = controller
        self.registry = registry
        self.facade = facade
        self.tool_registry = tool_registry or getattr(facade, "tool_registry", None)
        self.cwd = Path(cwd) if cwd else Path.cwd()
        self.tui_setting = tui_setting
        self._initial_prompt = initial_prompt
        # H13 Part C: an ambiguous (or no-match) `--resume <text>` at launch
        # -- opened, pre-filtered, from `on_mount` below instead of silently
        # starting a plain new session with no feedback at all.
        self._initial_resume_filter = initial_resume_filter
        # H13 Part B ("inline images in the terminal"): resolved ONCE at
        # startup, never per-image -- `images_render_mode` folds the config
        # ("~/.halo/config.json"'s "images" key) and `--no-inline-
        # images` together into "inline"|"caption"; `image_protocol` is the
        # one live detection pass (env + tmux passthrough + a real DA1
        # terminal query, all best-effort/never-raising) a real interactive
        # run needs -- `sys.stdout.isatty()` is naturally False under
        # `app.run_test()`'s headless pilot driver and in any piped/
        # captured context, so this is "none" (never touches a real
        # terminal) throughout the whole test suite with zero special-
        # casing needed there.
        from halo_harness.theme import get_config_value
        from halo_harness.tui.images import detect_image_protocol, effective_render_mode
        self.images_render_mode = effective_render_mode(
            get_config_value("images", None), no_inline_flag=no_inline_images)
        self.image_protocol = (
            detect_image_protocol(dict(os.environ), isatty=sys.stdout.isatty())
            if self.images_render_mode == "inline" else "none")

        # Halo 2.0.1 W2b (liveness-tips-brief Part B): the rotating-tip
        # placeholder -- `None` (the off switch, `tips: false`/`HALO_
        # TIPS=0`, OR simply no applicable tip exists at all) means the
        # STATIC placeholder is shown instead, computed fresh every time
        # from `_current_placeholder_text` rather than stored once. B2:
        # "never change while the input has text or while a turn runs" --
        # `_turn_running` is the one flag `_submit_prompt`/`on_turn_done`
        # both maintain for exactly that gate (see `_maybe_rotate_tip`).
        from halo_harness.tui import tips as tips_mod
        self._tip_rotator: "Optional[tips_mod.TipRotator]" = None
        if tips_mod.tips_enabled():
            pool = tips_mod.all_applicable_tips(self.registry, facade=self.facade)
            if pool:
                self._tip_rotator = tips_mod.TipRotator(pool)
        self._turn_running = False

        self._local_events: "queue.Queue" = queue.Queue()
        # 3.3.5.0 status-leak fix: one drain pass at a time (see `_drain`).
        self._drain_lock = asyncio.Lock()
        self.verbose = False
        self.pending_card = None
        # Halo 2.0.1 W3a (finding 16 / PendingDock): a FIFO of cards
        # waiting BEHIND whatever `self.pending_card` currently is -- a
        # second concurrent ask (another sub-agent, or a rare second
        # top-level one) no longer overwrites it; it waits its turn,
        # activated in `clear_pending_card` once the current one resolves.
        # `_pending_markers` is the matching `id(card) -> SystemNote`
        # transcript marker each queued/active card gets the MOMENT it
        # arrives (see `enqueue_pending_card`) -- popped and rewritten to
        # the card's own `decision_line` once it's actually answered.
        self._pending_queue: "list" = []
        self._pending_lock = asyncio.Lock()  # finding 71: serializes dock hand-offs
        self._pending_markers: "dict" = {}
        self._lost_markers: "dict" = {}  # 3.6.0.2 P73: a card whose answer lost the claim -> its marker
        self._kept_text = None  # 3.6.0.2 P4 gate: words a closed card left in the box; Enter sends them nowhere until changed
        self._borrowing_card = None
        self._set_aside = None  # 3.6.0.2 P5 batch 5 (K9): his draft while a card borrows the box (tui/box_aside.py)
        self._answering_borrow = False  # True inside a borrow's Enter/Esc: the draft comes back as its LAST step
        self._held_card = None  # 3.6.0.2 P5 batch 4: the shown card that waits (tui/card_focus.py)
        self._ctrl_c_deadline: Optional[float] = None
        # 3.1.6.0 R5: the one-per-session "hold Shift to select" hint.
        self._shift_drag_hint = ShiftDragHint()
        # 2.0.7 round 7c: set by `tui/launch.py` on Windows consoles (a
        # `console_mode.Guard`); None everywhere else, including tests.
        self.console_guard = None
        self._quitting = False
        # 1.0.1 fixpass finding 5: Ctrl+Q's OWN flag, never shared with
        # `_quitting` -- see action_force_quit's own docstring.
        self._force_quitting = False
        # 1.0.1 fixpass finding 15: whether the transcript was following
        # (anchored to the bottom) right before the CURRENTLY pending card
        # took focus -- see set_pending_card/clear_pending_card.
        self._card_interrupted_following = False
        self._history_cache: "list[tuple]" = []  # (display, {n: pasted text})
        self._history_index = 0
        self._history_draft = ""
        self._history_draft_pasted: dict = {}
        self._completion_kind = ""
        self._completion_items: "list[str]" = []
        # 2.0.2 review finding 24: `_complete_role_command_arg`'s model-
        # ref candidates (`controller.list_models()` -- models.json + the
        # dbx catalog + the model table) used to be rebuilt on EVERY
        # keystroke while that argument's popup stayed open. A short TTL
        # (not tied to popup open/close, which fires from several call
        # sites) is enough to collapse a typing burst into one real call.
        self._role_model_cache: "Optional[list]" = None
        self._role_model_cache_at: float = 0.0
        # U5 scope A: the merged {context: {chord: action}} keymap (our
        # defaults + ~/.claude/keybindings.json), loaded once here (a
        # user editing that file mid-session picks it up on the next
        # launch, matching how Claude Code's own keybindings.json is
        # documented to be read at load time) -- `chord_prefix`/`_on_key`
        # below are the only readers.
        self._keymap = tui_keys.load_keymap()
        self._pending_chord: Optional[str] = None
        self._chord_timer = None
        # U5 scope C: kicks off the after-first-turn auto-title exactly
        # once, the first time `turn_done` fires (see `on_turn_done`).
        self._turn_done_count = 0
        # H15 Part B: hang watchdog -- see on_mount/_watchdog_loop.
        self._last_heartbeat_monotonic = time.monotonic()
        self._watchdog_last_dump_at = 0.0
        # 2.0.6 round 1 (liveness): set by `_watchdog_loop` the moment the
        # heartbeat age crosses the threshold, cleared on recovery -- read
        # by `_tick_background_activity` to render `⏠ hang-watch Ns` on
        # the status bar. Maintained by the watchdog THREAD (which runs
        # even when this pump does not), rendered by the pump when it can.
        self._watchdog_stall_since: "float | None" = None
        self._watchdog_thread: Optional[threading.Thread] = None
        # 1.0.1 part 2 fixpass finding 14: paused around a KNOWN, genuinely
        # blocking main-thread call (`self.suspend()`, Ctrl+E/`/improve`'s
        # own edit action) -- see `_enter_suspend_for_editor`. Capped so a
        # long-lived session that keeps tripping the watchdog never fills
        # the disk with dumps.
        self._watchdog_paused = False
        self._watchdog_dump_count = 0

    # ---- Halo 2.0.1 W2b: rotating tip placeholder (liveness-tips-brief
    # Part B2) ------------------------------------------------------------

    def _current_placeholder_text(self) -> str:
        from halo_harness.remote.prompt_queue import hint_for  # 3.3.11.0 R1: "1 queued from Studio"
        from halo_harness.tui import tips as tips_mod
        from halo_harness.tui import card_focus
        card_text = card_focus.placeholder(self)  # 3.6.0.2 P5 (K20): a shown card's placeholder; no tip paints over it
        if card_text:
            return card_text
        if hint_for(getattr(self, "controller", None)):
            return hint_for(self.controller)
        if self._tip_rotator is None or self._tip_rotator.current is None:
            return tips_mod.STATIC_PLACEHOLDER
        prompt_input = getattr(self, "prompt_input", None)
        width = prompt_input.size.width if prompt_input is not None else 0
        return tips_mod.format_tip_placeholder(self._tip_rotator.current.text, width or 80)

    def _refresh_tip_placeholder(self) -> None:
        prompt_input = getattr(self, "prompt_input", None)
        if prompt_input is not None:
            prompt_input.placeholder = self._current_placeholder_text()

    def _maybe_rotate_tip(self) -> None:
        """B2: the 15s idle-rotation timer AND `on_turn_done`'s own
        after-turn rotation both call this -- "never change while the
        input has text or while a turn runs" is enforced HERE, once, for
        both triggers, rather than duplicated at each call site."""
        if self._tip_rotator is None:
            return
        prompt_input = getattr(self, "prompt_input", None)
        if self._turn_running or (prompt_input is not None and prompt_input.text):
            return
        self._tip_rotator.advance()
        self._refresh_tip_placeholder()

    # ---- what this terminal takes (3.6.0.0 R12: no beep on Apple Terminal) ----

    def get_driver_class(self):
        """Textual's driver for this platform, minus the DECRQM query a terminal that does not take one would
        mishandle (term_profile.quiet_driver)."""
        from halo_harness import term_profile
        return term_profile.quiet_driver(super().get_driver_class())

    def _set_pointer_shape(self, shape: str) -> None:
        """Textual's OSC 22 pointer shape ends in a BEL; Apple Terminal has no OSC 22 and rang the bell at start."""
        from halo_harness import term_profile
        if term_profile.takes_pointer_shape():
            super()._set_pointer_shape(shape)

    # ---- composition -------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Transcript()
        yield CompletionPopup()
        yield WhichKeyOverlay()
        # Halo 2.0.1 W3a: PendingDock -- "nothing that waits for the user
        # may be off-screen". A NORMAL (non-docked) flow child, placed
        # right here between Transcript (height: 1fr, grows to fill
        # whatever's left) and `bottom-dock` below (dock: bottom, out of
        # normal flow entirely) -- this always ends up sitting directly
        # above the prompt row, hidden (zero height) until a card actually
        # needs it. See `enqueue_pending_card`/`clear_pending_card` below.
        yield PendingDock(id="pending-dock")
        # One bottom-docked container holds the prompt row ABOVE the status
        # bar. Docking both widgets to the bottom edge separately made
        # Textual overlap them: the status bar (composed last, height 1)
        # painted over the prompt row's input line, so the TUI showed a
        # separator and a status bar and nothing to type into (found live
        # on a Kali box; the pilots never checked geometry).
        with Vertical(id="bottom-dock"):
            # 3.6.0.2 P5 batch 4 (K5, J1 M4): the line of a card that waits, directly above the box (hidden otherwise).
            from halo_harness.tui.widgets.cards import CardWaitLine
            yield CardWaitLine()
            with Horizontal(id="prompt-row"):
                yield Static("❯", id="prompt-glyph")
                yield PromptInput(placeholder=self._current_placeholder_text())
            yield StatusBar(cwd=str(self.cwd))

    def get_css_variables(self) -> dict:
        variables = dict(super().get_css_variables())
        variables.update(tui_theme.variables_for(self.theme_name))
        return variables

    def check_action(self, action: str, parameters: "tuple") -> "bool | None":
        """W4c item 2: the explicit guard `Y`'s own BINDINGS comment above
        promises -- `copy_turn` is disabled (never even attempted) while
        the prompt input has focus, so Textual's own non-priority binding
        resolution falls through to PromptInput's ordinary printable-
        character handling instead (a capital "Y" is typed, not copied).
        Every other action is unaffected (the default `True` every widget
        already gets from `DOMNode.check_action`)."""
        if action == "copy_turn" and self.screen.focused is self.prompt_input:
            return False
        return True

    def on_resize(self, event) -> None:
        """3.6.0.2 P8 batch 3: a waiting card's dock is fitted again to the terminal's new height (PendingDock.fit)."""
        dock = getattr(self, "pending_dock", None)
        if dock is not None:
            dock.fit(event.size.height, resized=True)

    async def on_mount(self) -> None:
        # 2.0.1 launch-hang investigation: scheduled FIRST (before any of
        # this method's own work below), so it fires right after the
        # NEXT real screen refresh -- the closest this app can get to a
        # true "first paint" timestamp without framework surgery. A no-op
        # unless `--debug` was passed (debug_timeline.mark's own contract).
        from halo_harness import debug_timeline
        self.call_after_refresh(lambda: debug_timeline.mark("first paint"))
        _startup_notice = getattr(self, "startup_notice", None)
        if _startup_notice:
            self.call_after_refresh(lambda: self.notify(_startup_notice, timeout=6))
        self.transcript = self.query_one(Transcript)
        self.completion_popup = self.query_one(CompletionPopup)
        self.which_key = self.query_one(WhichKeyOverlay)
        self.pending_dock = self.query_one(PendingDock)
        self.prompt_input = self.query_one(PromptInput)
        self.status_bar = self.query_one(StatusBar)
        from halo_harness.tui.widgets.cards import CardWaitLine
        self.card_wait_line = self.query_one(CardWaitLine)
        # Halo 2.0.3 round 5e: the "offline" chip's own initial reading --
        # `--offline`/a persisted `network.offline` -- pushed once here,
        # the same "direct push, no event round-trip" pattern `/offline`
        # itself uses for a live toggle mid-session (tui/slash.py's own
        # `_handle_offline`).
        from halo_harness.providers.http import offline_mode_enabled
        self.status_bar.set_offline(offline_mode_enabled())
        # Halo 2.0.2 W7 round 1 (brief F): `TITLE`/`self.title` above is
        # only ever this app's OWN in-app Header widget text -- Textual
        # never touches the REAL terminal/console title on its own (see
        # halo_harness.termtitle's own docstring). Asserted once here, at
        # TUI start, so a `claude` child that ran and left ITS OWN title
        # behind BEFORE this app even launched (e.g. a `claude auth
        # status` probe from a previous `halo doctor` run in the same
        # window) is corrected immediately rather than only after the
        # first child this session itself spawns exits.
        from halo_harness.termtitle import activate_tui_mode, set_terminal_title, set_tui_driver
        # 2.0.2 review finding 31: `set_tui_driver` BEFORE the first title
        # write below -- Textual 8 writes every frame from its own
        # `textual-output` WriterThread, never the UI thread, so a raw
        # direct write to `sys.__stdout__` (the old unconditional path)
        # could land in the middle of a frame's own escape sequence.
        # While this is set, `emit_osc2`'s default-stream path queues the
        # OSC sequence through `self._driver.write(...)` instead, so it's
        # ordered with frames the same way Textual's own OSC 52 write is
        # (`copy_to_clipboard` above).
        set_tui_driver(self._driver)
        set_terminal_title("halo")
        # From here on, spawn-site hooks on worker threads only record a
        # claude child's exit; `_drain` re-asserts the title on this (UI)
        # thread, the one that also owns Textual's terminal writes.
        activate_tui_mode()
        # B2: the compose()-time placeholder was fitted against a guessed
        # width (prompt_input.size isn't real until after the first layout
        # pass) -- recompute now that it is, and start the 15s idle-
        # rotation timer (a no-op call every tick when tips are off/empty,
        # same "cheap to call unconditionally" convention as the drain
        # timer's own liveness ticks).
        self._refresh_tip_placeholder()
        self.set_interval(TIP_ROTATE_INTERVAL_S, self._maybe_rotate_tip)
        # 2.0.0 Launch intro: mounted FIRST, before anything else below --
        # including `--continue`/`--resume`'s own replayed transcript,
        # which only ever starts arriving once `starter()`/the initial-
        # prompt/resume-filter branches further down actually run -- so
        # this is always the dim first entry of the session, never racing
        # real content for that spot.
        if self.show_intro:
            from halo_harness import __version__ as _halo_version
            from halo_harness.tui.intro_lines import banner_row_styles, intro_text, is_banner_intro
            # 2.0.3: a random pick from the pool in tui/intro_lines.py,
            # not the same line every launch (rolo, 2026-10-05). 2.0.11
            # round A2: the art entry reveals row by row in colour.
            text = intro_text(_halo_version)
            styles = banner_row_styles(self.get_css_variables()) if is_banner_intro(text) else None
            self.intro_line = IntroLine(text, row_styles=styles)
            await self.transcript._mount_tracked(self.intro_line)
        try:  # fix pass 2: a first run with no provider learns it here, not from its first prompt's error
            from halo_harness.controller import setup_hint_line
            hint = setup_hint_line(getattr(self.controller, "session", None))
            if hint:
                await self.transcript.add_note(hint, kind="note")
        except Exception:
            pass
        # U5/review "must-do": git ran INLINE here even though the 5s
        # periodic refresh below was already threaded -- this first call
        # is now the same worker path, so startup never blocks on a
        # slow/hung `git` either.
        self._refresh_cwd_branch()
        # Primes `mcp.claude_auth.cached_claude_auth_status()` off the UI
        # thread, once, at startup -- the claude.ai connectors bridge only
        # ever READS that cache, never spawns `claude auth status` itself.
        self.run_worker(self._prime_auth_status_worker, thread=True, name="auth-status-startup",
                         group="auth-status-startup")
        # H15 part 2 addendum 3.2a: the SAME staleness-gated, every-
        # enabled-provider catalog refresh `/model` triggers on open also
        # runs once at launch -- a provider set up with just a key/token
        # (no `halo init` ever run) still gets a real catalog before
        # the FIRST time `/model` is opened, not only after.
        self.run_worker(self._catalog_startup_refresh_worker, thread=True, name="catalog-startup-refresh",
                         group="catalog-startup-refresh")
        # Halo 2.0.2 round 6: a one-line transcript note, at most once a
        # day, when the CACHED update check already knows one is
        # available -- see tui/slash.py::update_check_startup_worker.
        self.run_worker(self._update_check_startup_worker, thread=True, name="update-check-startup",
                         group="update-check-startup")
        # H15 part 2 addendum 4: the OpenRouter balance status-bar segment --
        # one fetch now (force=True, the launch case), then again every
        # BALANCE_REFRESH_INTERVAL_S (5 minutes) for as long as the app runs;
        # a no-op when OpenRouter isn't enabled/configured.
        self.run_worker(self._or_balance_startup_refresh_worker, thread=True, name="or-balance-startup",
                         group="or-balance-startup")
        from halo_harness.providers.openrouter_account import BALANCE_REFRESH_INTERVAL_S
        self.set_interval(BALANCE_REFRESH_INTERVAL_S, self._or_balance_refresh)
        # Halo 2.0.4 round 3 (deliverable 2): the Experiential Labs twin --
        # same launch-then-every-interval shape, its own worker/interval so
        # a slow/unreachable gateway on ONE of the two can never delay or
        # skip the other's.
        self.run_worker(self._xp_balance_refresh_worker, thread=True, name="xp-balance-startup",
                         group="xp-balance-startup")
        self.set_interval(BALANCE_REFRESH_INTERVAL_S, self._xp_balance_refresh)
        from halo_harness.tui import slash_capture  # 3.6.0.2 P8: a socket slash runs THIS terminal's table
        self.controller.slash_hook = lambda name, args: slash_capture.run(self, name, args)
        starter = getattr(self.controller, "start", None)
        if callable(starter):
            starter()
            # Halo 2.0.9 round 2 / 3.0.5.0: the session's control socket opens
            # unless `control.enabled` is false or it is private (closed again by
            # Controller.quit()); a `shutdown` from Studio ends the app here.
            try:
                from halo_harness.remote.runtime import last_error, start_for_controller
                self.controller.on_control_shutdown = lambda _text: self.call_from_thread(self._begin_quit)
                if start_for_controller(self.controller) is None and last_error():
                    # R12: a socket that cannot open is one plain line in the transcript, never silent
                    from halo_harness.events import Event
                    self.controller.events.put(Event("system_note", {
                        "text": f"Studio cannot reach this session: {last_error()}"}))
            except Exception:
                pass
        else:
            self.status_bar.apply_status({
                "model": getattr(self.controller, "model", None),
                "permission_mode": getattr(self.controller, "permission_mode", None),
            })
        self.set_focus(self.prompt_input)
        from halo_harness.tui import card_focus  # 3.6.0.2 P5 batch 4: K5/F-C, the base screen's focus watch
        self.watch(self.screen_stack[0], "focused", lambda _old, new: card_focus.on_base_focus(self, new), init=False)
        self.set_interval(1 / DRAIN_HZ, self._drain)
        # H15 Part B: a lambda, not the bound method itself -- `set_interval`
        # stores whatever callable it's given and keeps calling THAT object
        # forever, so passing the bound method directly would freeze in the
        # method that existed at mount time; a test that monkeypatches the
        # INSTANCE attribute `_tick_spinner` (to simulate a stalled heartbeat
        # without a real 15s+ block) needs this timer to keep re-reading
        # `self._tick_spinner` on every tick instead.
        self.set_interval(1.0, lambda: self._tick_spinner())
        self.set_interval(5.0, self._refresh_cwd_branch)
        # Halo 2.0.9 round 4 (3.3.13.0 R3: the transports' chip): with no phone attached,
        # the remote chip names the transport that listens or its stopped
        # service (tui/slash_remote.py).
        from halo_harness.tui.slash_remote import start_notice_poll
        start_notice_poll(self)
        # 3.3.4.0 R4: the Ollama steward's notes (this state dir's job, or the hub's on a member)
        from halo_harness.tui.steward_notice import start_steward_poll
        start_steward_poll(self)
        if self.console_guard is not None and getattr(self.console_guard, "active", False):
            # Something sharing the console may switch ENABLE_PROCESSED_INPUT
            # back on mid-session; two cheap kernel32 calls put it right.
            self.set_interval(0.5, self.console_guard.reassert)
        self._start_watchdog()
        # 2.0.6 round 10: MCP connects OFF the startup path. build_session
        # built the manager deferred (catalogs seeded from cache, zero
        # connections) so this app could paint immediately; THIS worker
        # completes the connects behind the paint -- never the UI thread
        # (a hung server must never freeze the app), best-effort, with
        # one transcript line when anything actually connected.
        self._mcp_deferred_start_worker()
        statusline_cfg = self._statusline_config()
        if statusline_cfg is not None:
            self._refresh_statusline()
            self.set_interval(5.0, self._refresh_statusline)
        if self._initial_prompt:
            await self._submit_prompt(self._initial_prompt, {})
        elif self._initial_resume_filter is not None:
            # H13 Part C: reuses the exact same off-UI-thread listing +
            # picker-opening path `/resume` itself uses (tui/slash.py) --
            # just pre-filtered by the text that made the startup
            # `--resume <text>` ambiguous (or match nothing) in the first place.
            from halo_harness.tui.slash import _resume_list_worker
            self.run_worker(lambda: _resume_list_worker(self, self._initial_resume_filter),
                             thread=True, name="list-sessions-startup")

    def on_unmount(self) -> None:
        # Leaving the TUI: spawn-site hooks go back to re-asserting the
        # title synchronously (print mode and one-shot probes have no
        # drain tick to do it for them).
        from halo_harness.termtitle import deactivate_tui_mode, set_tui_driver
        try:
            deactivate_tui_mode()
            set_tui_driver(None)
        finally:
            self._bound_the_way_out()  # 3.6.0.17 Z4 (S2): the way out starts whatever the title steps do

    def _bound_the_way_out(self) -> None:
        """3.6.0.17 Z2-1, Z3-1: the start of the terminal app's way out. Every way out passes here: Textual's run
        ends in `_shutdown` (its `finally`), which unmounts the app after an `exit()` (the confirmed quit, /quit,
        /update's restart exit, Ctrl+Q) and after an exception that ends the app (that one never calls `exit()`).
        From here `closing.leaving()` is true (a wait that is no part of the way out, the update check's git, ends
        now); `closing.stop_asked()` stays false until the quit itself. In a real halo the loop's default pool is
        handed a fresh one, so asyncio's join at the end of `app.run()` waits on nothing the app started (a thread
        worker still in a network read: the catalog refresh, a balance, the update check). The bound itself
        (`closing.hard_exit`) is NOT armed here: it comes last, where the way out is done (tui/launch.py
        `bound_the_end`, for /update's restart exit in cli.py after the hand-off to the updater), so nothing a quit
        still has to do (`controller.quit`, its last lines, the hand-off) is ever inside its grace.
        3.6.0.17 Z4-1: the pool taken from the loop is kept (`_pool_at_unmount`): run_tui joins it FIRST, within one
        bound (tui/launch.py `join_the_pool`), so a worker only in flight ends with its child before the way out runs.
        3.6.0.18 L: the loop is handed an executor that RUNS NOTHING (`_RunsNothing`): a thread worker a call posted
        while Unmount ran starts after this is cancelled (Textual marks it CANCELLED, the quit's code is unchanged), so
        asyncio's join at the end of `app.run()` has nothing to wait on. And the way out has begun (Ctrl+Q's backstop
        then leaves the end to `bound_the_end`)."""
        self._way_out_begun = True
        from halo_harness import closing
        closing.arm_close_deadline()
        if not closing._STATE.get("installed"):
            return
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._pool_at_unmount = getattr(loop, "_default_executor", None)  # None: no thread worker ever ran
        loop.set_default_executor(_RunsNothing())

    def _git_branch(self) -> str:
        from halo_harness.closing import own_check
        from halo_harness import git_own  # 3.6.0.46: Halo's own git, unasked, in the project folder
        try:
            argv, env = git_own.command(self.cwd, "rev-parse", "--abbrev-ref", "HEAD")
            with own_check():  # 3.6.0.18 L: Halo's own check: a close ends it without naming it
                result = subprocess.run(argv, cwd=str(self.cwd),
                                        capture_output=True, text=True, timeout=2, env=env)
            if result.returncode == 0:
                return result.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            # review finding 5: a hung/slow `git` (a huge repo, a network
            # filesystem, ...) raised `TimeoutExpired` straight through --
            # NOT an `OSError` subclass, so it used to kill the app.
            pass
        return ""

    def _refresh_cwd_branch(self) -> None:
        # review finding 5/"UX" must-do: `git` runs on a worker thread --
        # this used to block the UI thread (every 5s, plus once at
        # startup) for however long the subprocess took.
        # 1.0.1 hotfix 15.4: `group=` -- without it, `exclusive=True`'s
        # default group is "default", the SAME group EVERY OTHER worker in
        # this app (models-refresh, dbx-auto-refresh, list-sessions,
        # improve-draft, autoname-title, ...) also lands in with no group=
        # of their own -- Textual's WorkerManager cancels every other
        # worker in an exclusive worker's group each time it (re)starts, so
        # this 5s-interval timer was silently killing unrelated in-flight
        # work network-wide, every 5 seconds, for the whole app's life.
        # Confirmed against the installed Textual (8.2.8): `exclusive`
        # scopes to `group`, and cancellation runs on every NEW start of an
        # exclusive worker, not just the first.
        self.run_worker(self._git_branch_worker, thread=True, exclusive=True, name="git-branch", group="git-branch")

    def _git_branch_worker(self) -> None:
        branch = self._git_branch()
        self.call_from_thread(self.status_bar.set_cwd_branch, str(self.cwd), branch)

    def _prime_auth_status_worker(self) -> None:
        """The ONE launch-time place the TUI spawns `claude auth status`
        (for the claude.ai connectors bridge) -- everything else only reads
        the cache this populates. Best-effort: a failure leaves the cache
        empty. `refresh_cached_claude_auth_status()` skips the spawn
        entirely when `claude` is gateway-driven.

        2.0.1 part 11 (live on the Linux VM): `tui/bootstrap.py`'s own
        background-discovery kick runs BEFORE this refresh, when the cache
        is still empty, so `discovery_eligible()` refuses it and a
        cold-cache TUI would never learn its claude.ai connectors. Once the
        cache says claude.ai login, this re-kicks the SAME once-per-process
        discovery -- still off the UI thread -- with the `on_done` bootstrap
        parked on the controller (adds the tools to the live catalog and
        posts the one note)."""
        try:
            from halo_harness.mcp.claude_auth import SUBSCRIPTION_AUTH_METHODS, refresh_cached_claude_auth_status
            status = refresh_cached_claude_auth_status()
        except Exception:
            return
        if not (status and status.logged_in and status.auth_method in SUBSCRIPTION_AUTH_METHODS):
            return
        try:
            from halo_harness.mcp import connectors_bridge
            on_done = getattr(self.controller, "connectors_discovery_on_done", None)
            connectors_bridge.ensure_discovered_in_background(on_done=on_done)
        except Exception:
            pass

    def _catalog_startup_refresh_worker(self) -> None:
        """H15 part 2 addendum 3.2a: launch-time catalog refresh -- see
        `tui/slash.py::catalog_auto_refresh_worker`'s own docstring (the
        SAME function `/model` triggers on open); best-effort, a failure
        here just leaves whatever was already cached (or nothing) in place."""
        try:
            from halo_harness.tui.slash import catalog_auto_refresh_worker
            catalog_auto_refresh_worker(self)
        except Exception:
            pass

    def _update_check_startup_worker(self) -> None:
        """Halo 2.0.2 round 6: see `tui/slash.py::update_check_startup_
        worker`'s own docstring -- best-effort, same "a failure here just
        leaves things as they were" contract as the catalog refresh just
        above."""
        try:
            from halo_harness.tui.slash import update_check_startup_worker
            update_check_startup_worker(self)
        except Exception:
            pass

    def _or_balance_refresh(self) -> None:
        """H15 part 2 addendum 4: spawns the OpenRouter balance worker on
        its own thread -- same "thin method, real work on a worker"
        convention `_refresh_cwd_branch` already uses, so this is safe to
        call directly from `set_interval`."""
        self.run_worker(self._or_balance_startup_refresh_worker, thread=True, exclusive=True,
                         name="or-balance-refresh", group="or-balance-refresh")

    def _or_balance_startup_refresh_worker(self) -> None:
        try:
            from halo_harness.tui.slash import or_balance_refresh_worker
            or_balance_refresh_worker(self, force=True)
        except Exception:
            pass

    def _or_balance_turn_refresh_worker(self) -> None:
        try:
            from halo_harness.tui.slash import or_balance_refresh_worker
            or_balance_refresh_worker(self, force=False)
        except Exception:
            pass

    def _xp_balance_refresh(self) -> None:
        """Halo 2.0.4 round 3 (deliverable 2): the Experiential Labs twin
        of `_or_balance_refresh` -- see that method's own docstring."""
        self.run_worker(self._xp_balance_refresh_worker, thread=True, exclusive=True,
                         name="xp-balance-refresh", group="xp-balance-refresh")

    def _xp_balance_refresh_worker(self) -> None:
        try:
            from halo_harness.tui.slash import experiential_balance_refresh_worker
            experiential_balance_refresh_worker(self)
        except Exception:
            pass

    def _tick_spinner(self) -> None:
        # H15 Part B: the heartbeat the watchdog thread polls -- this timer
        # only fires at all while the asyncio event loop is itself still
        # alive and responsive, so its own staleness IS the hang signal.
        self._last_heartbeat_monotonic = time.monotonic()
        self.status_bar.tick_spinner()
        self._tick_background_activity()

    def _tick_background_activity(self) -> None:
        """Halo 2.0.2 round C (the owner's own background-streaming
        report): "the status bar keeps a live signal while the main turn
        is idle (agents N, bg jobs N, the oldest one's elapsed time)" --
        riding the SAME once-a-second heartbeat tick as the spinner
        above, since that is the one timer guaranteed to keep firing
        whether or not a turn is running. `agents_running` itself is
        already event-driven (tui/dispatch.py's subagent_start/_end) and
        untouched here; this only adds the background-Bash-job count
        (polled from `job_registry.list_jobs()` -- a job has no live
        start/end event of its own, see agent/jobs.py) and the oldest
        elapsed time across BOTH (sub-agent start times tracked in
        `_agents_started_at` by tui/dispatch.py, job start times read
        straight off each JobRecord)."""
        starts = list(getattr(self, "_agents_started_at", {}).values())
        bg_jobs = 0
        kinds: "dict[str, int]" = {}
        job_registry = getattr(getattr(self.controller, "session", None), "job_registry", None)
        if job_registry is not None:
            try:
                for job in job_registry.list_jobs():
                    if job.get("status") == "running":
                        bg_jobs += 1
                        # 2.0.6 round 1: one word per running job, from its
                        # own description (first word, lowercased) -- the
                        # command's own argv[0] when no description was
                        # given. "bg jobs 3 (suites 2, build 1)" reads
                        # without /tasks.
                        label = str(job.get("description") or "").strip()
                        if not label:
                            label = str(job.get("command") or "").strip()
                        word = (label.split()[0].lower() if label else "job")
                        # a script path reads better without its extension
                        for ext in (".ps1", ".py", ".sh", ".exe", ".cmd", ".bat"):
                            if word.endswith(ext):
                                word = word[: -len(ext)]
                                break
                        kinds[word] = kinds.get(word, 0) + 1
                        started = job.get("started_at")
                        if isinstance(started, (int, float)):
                            starts.append(started)
            except Exception:
                pass
        oldest_elapsed = (time.time() - min(starts)) if starts else None
        kinds_str = ", ".join(f"{w} {n}" for w, n in sorted(kinds.items())) if bg_jobs else ""
        # 2.0.6 round 1: the hang watchdog's stall clock made visible --
        # `_watchdog_loop` (the daemon thread) maintains
        # `_watchdog_stall_since` independently of this pump-driven tick;
        # a slow-but-alive pump can still render it, a fully dead one
        # cannot (the dump log remains the record for that case).
        stall_since = getattr(self, "_watchdog_stall_since", None)
        hang_watch = (time.monotonic() - stall_since) if stall_since is not None else None
        self.status_bar.set_background_activity(bg_jobs=bg_jobs, oldest_elapsed_s=oldest_elapsed,
                                                bg_kinds=kinds_str, hang_watch_s=hang_watch)

    # ---- H15 Part B: hang watchdog -----------------------------------

    def _mcp_deferred_start_worker(self) -> None:
        """2.0.6 round 10: complete the deferred MCP connects on a worker
        thread (see on_mount's own comment). The manager was built with
        start=False (catalogs cache-seeded, nothing connected); this
        connects pending + cached-eager servers behind the paint and
        pushes one transcript line when anything landed. No-op (and no
        worker at all) when the manager never deferred."""
        manager = None
        try:
            manager = getattr(getattr(self.controller, "session", None), "mcp_manager", None)
        except Exception:
            return
        if manager is None or not getattr(manager, "deferred_start", False):
            return

        def _work() -> None:
            def _note(line: str) -> None:
                try:
                    self.controller.events.put(__import__("halo_harness.events", fromlist=["Event"]).Event(
                        "system_note", {"text": line}))
                except Exception:
                    pass
            try:
                out = manager.complete_deferred_start(note_fn=_note)
                # 3.6.0.15 F2: what connected after the first catalog enters it
                self.controller.take_connected_servers(out.get("connected") or [])
            except Exception:
                pass
        self.run_worker(_work, thread=True, name="mcp-deferred-start",
                        group="mcp-deferred-start")

    def _start_watchdog(self) -> None:
        """A daemon thread, started once from `on_mount`, completely
        independent of the asyncio event loop/Textual message pump -- the
        whole point is that it keeps polling even when THOSE are what's
        stuck. SIGUSR1 (POSIX only) dumps the same diagnostics on demand,
        best-effort (never raises -- some environments refuse a non-main-
        thread signal registration, or don't have SIGUSR1 at all)."""
        if self._watchdog_thread is not None:
            return
        self._prune_old_hang_dumps()
        self._watchdog_stop = threading.Event()
        self._watchdog_thread = threading.Thread(target=self._watchdog_loop, daemon=True, name="rolo-watchdog")
        self._watchdog_thread.start()
        try:
            import signal
            if hasattr(signal, "SIGUSR1"):
                signal.signal(signal.SIGUSR1, self._on_sigusr1)
        except (ValueError, OSError, AttributeError):
            pass  # not the main thread, not POSIX, or a platform that refuses it -- the timer-based watchdog still runs

    def _on_sigusr1(self, signum, frame) -> None:
        # 2.0.1 finding 25: once MAX_HANG_DUMPS_PER_PROCESS is reached,
        # `_dump_hang_diagnostics` below silently no-ops -- fine for the
        # heartbeat path (nobody is watching for it in real time), but a
        # user who deliberately sends SIGUSR1 (expecting an on-demand dump)
        # deserves to know why nothing happened, rather than wondering if
        # the signal was even delivered. One line per signal received while
        # capped (never the dump itself, which stays capped).
        if self._watchdog_dump_count >= MAX_HANG_DUMPS_PER_PROCESS:
            logging.getLogger("bridge").warning(
                "SIGUSR1 received but the per-process hang-dump cap (%d) was already reached -- "
                "no new dump written", MAX_HANG_DUMPS_PER_PROCESS)
            return
        self._dump_hang_diagnostics(time.monotonic() - self._last_heartbeat_monotonic, reason="SIGUSR1")

    def _prune_old_hang_dumps(self) -> None:
        """1.0.1 part 2 fixpass finding 14: keeps at most `MAX_HANG_DUMP_
        FILES_KEPT` `hang-*.log` files on disk, pruned once at startup --
        filenames are `hang-<UTC %Y%m%dT%H%M%SZ>.log`, so lexical sort order
        IS chronological order; best-effort, never raises."""
        try:
            from halo_harness.config.paths import bridge_home
            state_dir = bridge_home()
            dumps = sorted(state_dir.glob("hang-*.log"))
            for p in dumps[:-MAX_HANG_DUMP_FILES_KEPT] if len(dumps) > MAX_HANG_DUMP_FILES_KEPT else []:
                try:
                    p.unlink()
                except OSError:
                    pass
        except Exception:
            pass

    def _enter_suspend_for_editor(self) -> None:
        """1.0.1 part 2 fixpass finding 14: pauses the hang watchdog around
        a KNOWN, genuinely blocking main-thread call -- `self.suspend()`
        (Ctrl+E here, `/improve`'s own edit action in tui/slash.py) stops
        the whole asyncio loop (and therefore `_tick_spinner`'s own
        heartbeat) for as long as the external $VISUAL/$EDITOR runs, which
        is expected, not a hang. Call `_exit_suspend_for_editor` in a
        `finally` right after -- both are safe to call unconditionally
        around any future blocking-editor-style call."""
        self._watchdog_paused = True

    def _exit_suspend_for_editor(self) -> None:
        self._watchdog_paused = False
        self._last_heartbeat_monotonic = time.monotonic()

    def _watchdog_loop(self) -> None:
        # A short poll interval (well under the 15s threshold) so a hang
        # that starts and ends quickly (a brief GC pause, a slow-but-
        # finite MCP call) is never mistaken for a real stall; checked
        # against wall-clock monotonic time, never counted in "ticks",
        # so this is correct regardless of how long each poll itself takes.
        # `_watchdog_stop.wait(2.0)` (never a bare `time.sleep`) so a
        # deliberate stop (app shutdown) is noticed within this same poll,
        # not up to 2s late.
        while not self._watchdog_stop.wait(2.0):
            if self._quitting or self._force_quitting or not self.is_running:
                return  # shutting down (on purpose, or already gone) -- not a hang, stop watching
            if self._watchdog_paused:
                continue  # finding 14: a KNOWN blocking call is in progress -- not a hang either
            age = time.monotonic() - self._last_heartbeat_monotonic
            if age < HANG_HEARTBEAT_THRESHOLD_S:
                if self._watchdog_stall_since is not None:
                    self._watchdog_stall_since = None  # 2.0.6 round 1: recovered
                continue
            if self._watchdog_stall_since is None:
                # 2.0.6 round 1: first poll past the threshold -- the
                # status bar chip's clock starts HERE (age, not now, so
                # the chip agrees with the dump's own numbers).
                self._watchdog_stall_since = time.monotonic() - age
            now = time.monotonic()
            if now - self._watchdog_last_dump_at < HANG_DUMP_MIN_INTERVAL_S:
                continue  # already dumped recently -- at most once a minute while it persists
            self._watchdog_last_dump_at = now
            self._dump_hang_diagnostics(age, reason="heartbeat stalled")

    def _named_worker_summary(self) -> "list[str]":
        try:
            return [f"{w.name or '?'} (group={w.group}, state={w.state.name})" for w in self.workers]
        except Exception as e:
            return [f"<could not list workers: {type(e).__name__}: {e}>"]

    def _active_screen_name(self) -> str:
        try:
            return type(self.screen).__name__
        except Exception:
            return "?"

    def _dump_hang_diagnostics(self, heartbeat_age: float, *, reason: str) -> None:
        """Writes every thread's stack (`sys._current_frames()`) plus the
        named-worker list and the active screen name to `~/.halo/
        hang-<UTC>.log`, and one line to bridge.log naming that path --
        called from the watchdog thread OR a SIGUSR1 handler on the main
        thread, never from the asyncio loop itself. Best-effort throughout
        (a hang dump that itself raises must never take the process down
        with it, nor ever block long enough to matter).

        1.0.1 part 2 fixpass finding 14: capped at `MAX_HANG_DUMPS_PER_
        PROCESS` -- a long-wedged session that keeps re-triggering this
        (SIGUSR1 has no built-in rate limit of its own, unlike the
        heartbeat path's `HANG_DUMP_MIN_INTERVAL_S`) must not fill the disk
        with an unbounded number of these over a long process lifetime."""
        if self._watchdog_dump_count >= MAX_HANG_DUMPS_PER_PROCESS:
            return
        self._watchdog_dump_count += 1
        import traceback as tb_mod
        from datetime import datetime, timezone
        try:
            from halo_harness.config.paths import bridge_home
            lines = [
                f"halo hang diagnostics -- {reason} "
                f"(heartbeat stalled {heartbeat_age:.1f}s, threshold {HANG_HEARTBEAT_THRESHOLD_S:.0f}s)",
                f"active screen: {self._active_screen_name()}",
                "named workers:",
            ]
            worker_lines = self._named_worker_summary()
            if worker_lines:
                lines.extend(f"  {w}" for w in worker_lines)
            else:
                lines.append("  (none)")
            lines.append("")
            thread_names = {t.ident: t.name for t in threading.enumerate()}
            for ident, frame in sys._current_frames().items():
                lines.append(f"--- thread {thread_names.get(ident, '?')} (ident={ident}) ---")
                lines.extend(line.rstrip("\n") for line in tb_mod.format_stack(frame))
                lines.append("")
            text = "\n".join(lines)
            state_dir = bridge_home()
            state_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            hang_path = state_dir / f"hang-{ts}.log"
            hang_path.write_text(text, encoding="utf-8")
        except Exception as e:
            logging.getLogger("bridge").warning("hang diagnostics: could not write the dump (%s: %s)",
                                                  type(e).__name__, e)
            return
        logging.getLogger("bridge").warning(
            "hang detected (%s): heartbeat stalled %.1fs -- dumped to %s", reason, heartbeat_age, hang_path)

    def _debug_trace(self, msg: str, *args) -> None:
        """H15 Part B: `--debug` tracing -- a no-op cost-wise when the
        `halo_harness.tui` logger isn't at DEBUG level (stdlib logging's own
        lazy %-formatting, same convention `clamp_effort`'s own `log.debug`
        already uses), real lines in bridge.log once `--debug` turns it on."""
        _DEBUG_LOG.debug(msg, *args)

    async def run_async(self, *args, **kwargs):
        """fx jb12: the loop's default thread pool is APP_POOL_THREADS before anything runs on it (see there)."""
        from concurrent.futures import ThreadPoolExecutor
        try:
            asyncio.get_running_loop().set_default_executor(
                ThreadPoolExecutor(max_workers=APP_POOL_THREADS, thread_name_prefix="asyncio"))
        except Exception:
            pass
        return await super().run_async(*args, **kwargs)

    # ---- H15 Part B: Textual's own worker/focus lifecycle events, traced
    # under --debug only (see _debug_trace) ------------------------------

    def run_worker(self, work, name="", group="default", description="", exit_on_error=None,
                   start=True, exclusive=False, thread=False):
        """Review 3 item 73: a thread worker that does not choose for itself
        reports an exception as a notification and leaves the app running
        (Textual's default exits it). Every `app.run_worker(..., thread=True)`
        in tui/ goes through here."""
        if exit_on_error is None:
            exit_on_error = not thread
            if thread:
                from halo_harness.tui.worker_guard import guard
                work = guard(self, work, name or group)
        worker = super().run_worker(work, name=name, group=group, description=description,
                                    exit_on_error=exit_on_error, start=start, exclusive=exclusive, thread=thread)
        from halo_harness.tui import slash_capture
        slash_capture.record_worker(self, worker)  # 3.6.0.2 P9: a socket slash line's capture follows its workers
        return worker

    # ---- 3.6.0.2 P9-P11: a slash line sent over the control socket (tui/slash_capture.py) ----------------------
    def notify(self, message, *, title="", severity="information", timeout=None, markup=True):
        from halo_harness.tui import slash_capture
        slash_capture.note(self, message)  # P9: the line's own toast is in its answer
        return super().notify(message, title=title, severity=severity, timeout=timeout, markup=markup)

    def call_from_thread(self, callback, *args, **kwargs):
        from halo_harness.tui import slash_capture
        return slash_capture.call_from_thread(self, super().call_from_thread, callback, *args, **kwargs)

    def push_screen(self, screen, callback=None, wait_for_dismiss=False, *, mode=None):
        from halo_harness.tui import slash_capture
        if slash_capture.screen_blocked(self):  # P11: a socket line opens no screen in the terminal
            return slash_capture.done_future()
        return super().push_screen(screen, callback, wait_for_dismiss, mode=mode)

    def on_worker_state_changed(self, event) -> None:
        from textual.worker import WorkerState
        worker = event.worker
        if event.state == WorkerState.RUNNING:
            self._debug_trace("worker start: %s (group=%s)", worker.name, worker.group)
        elif event.state == WorkerState.CANCELLED:
            self._debug_trace("worker cancel: %s (group=%s)", worker.name, worker.group)
        elif event.state in (WorkerState.SUCCESS, WorkerState.ERROR):
            self._debug_trace("worker finish: %s (group=%s, state=%s)", worker.name, worker.group, event.state.name)

    def on_app_blur(self, event) -> None:
        self._debug_trace("AppBlur (screen=%s)", self._active_screen_name())

    def on_app_focus(self, event) -> None:
        self._debug_trace("AppFocus (screen=%s)", self._active_screen_name())

    # ---- the drain loop (D-TUI: "30 Hz ... 8ms budget") -------------------

    async def _drain(self) -> None:
        """H15 Part B.3 audit (no behaviour change -- nothing unbounded was
        found): `source.get_nowait()` never blocks; `drain_queue`/
        `apply_event` do no I/O of their own; every `await
        self.transcript.mount_widget(...)` this method's own `apply_event`
        calls reach (permission/plan/question cards, tool-call diff
        previews) mounts onto the TRANSCRIPT on the BASE screen -- never a
        NEW screen pushed here -- so it never contends with an already-
        active MODAL screen's own event loop turn; Textual's `Widget.mount`
        is itself a bounded layout operation, not a wait on anything
        external. Every `call_from_thread` call site in this module (26 at
        last count) hands back a plain attribute write/`Static.update`/
        `push_screen` -- none of them call `Worker.wait()`, acquire a lock
        shared with the session's own worker thread, or run a subprocess
        with no timeout (the two `subprocess.run` calls in this file,
        `_git_branch`/`_notify_send_worker`, both pass `timeout=` and both
        run on their OWN `thread=True` worker, never here). The watchdog
        above (`_start_watchdog`) is the backstop for whatever this audit
        missed.

        3.3.5.0 status-leak fix: drain passes never overlap. A pass awaits
        inside `apply_event` (a note or card mount); a second caller that
        started meanwhile (the interval timer next to a test's own
        `app._drain()`, or any future caller) used to pull and apply the
        LATER events first -- on GitHub's slow Windows runner the parent's
        final call and its turn_done applied while an older pass sat in a
        child's `subagent_end` note, and that pass then applied the
        parent's `waiting_for_model` after turn_done: the bar stayed on
        "waiting". The lock keeps arrival order across passes."""
        async with self._drain_lock:
            await self._drain_pass()

    async def _drain_pass(self) -> None:
        """One pass of `_drain` (always called under `_drain_lock`)."""
        start = time.monotonic()
        collected: list = []
        for source in (getattr(self.controller, "events", None), self._local_events):
            if source is None:
                continue
            while (time.monotonic() - start) < 0.008:
                try:
                    collected.append(source.get_nowait())
                except queue.Empty:
                    break
        real_events = [e for e in collected if e is not None]
        for item in drain_queue(real_events):
            await apply_event(self, item)
        if real_events:
            self.transcript.mark_seen()
            self.status_bar.set_new_count(self.transcript.new_since_scroll)
        # Halo 2.0.1 W2b (liveness-tips-brief Part A1/A4/A5): "something
        # visible changes every second while a turn runs" -- the elapsed/
        # no-data text on every live phase line, running tool card and
        # sub-agent card is recomputed EVERY drain tick, unconditionally,
        # never only in reaction to a new event (`real_events` above can
        # be empty while the model is silently thinking -- that's exactly
        # the case this is for). Each is a no-op render-wise unless the
        # computed text actually changed (its own `_last_rendered` cache),
        # so this costs nothing extra on an idle session (no live widgets
        # at all -- every dict this walks is simply empty).
        self.transcript.tick_phase_lines()
        self.transcript.tick_tool_cards()
        self.transcript.tick_subagent_cards()
        # Halo 2.0.2 W7 round 1 (brief F): re-assert `halo` on the drain
        # tick that FOLLOWS a `claude` child's exit -- the child itself
        # (mcp/claude_process.py, mcp/claude_auth.py, mcp/connectors.py)
        # already re-asserts synchronously the moment it observes the
        # exit; this is additional insurance for a title write that lands
        # on the real console slightly after that point (observed on a
        # slow legacy conhost). `consume_claude_child_exit()` is cheap
        # (two int compares) and returns True at most once per exit, so
        # this costs nothing extra on an idle drain tick.
        from halo_harness.termtitle import consume_claude_child_exit, set_terminal_title
        if consume_claude_child_exit():
            set_terminal_title("halo")

    def on_turn_done(self, reason: str) -> None:
        if reason == "interrupted":
            self.notify("Interrupted.", timeout=2)
        # B2: "the next tip ... at every turn_done" -- `_maybe_rotate_tip`
        # itself still gates on the input being empty (a steer draft the
        # user typed mid-turn and hasn't submitted yet).
        self._turn_running = False
        self._maybe_rotate_tip()
        # U5 scope C: "session titles via the small model after the first
        # turn" -- kicked off exactly once, off the UI thread (a small-
        # model call is network I/O); `Controller.maybe_autoname_title`
        # itself is a no-op once a title already exists, so a resumed
        # session (already titled) never overwrites it.
        self._turn_done_count += 1
        if self._turn_done_count == 1 and callable(getattr(self.controller, "maybe_autoname_title", None)):
            self.run_worker(self._autoname_worker, thread=True, name="autoname-title")
        # H15 part 2 addendum 4: a post-turn OpenRouter balance refresh --
        # the worker itself is a no-op unless OpenRouter is actually enabled
        # AND configured, and self-debounces to at most once every
        # BALANCE_POST_TURN_DEBOUNCE_S regardless of how many turns fire
        # this in between, so firing it after every turn unconditionally
        # (rather than threading "did THIS turn use or:" through the whole
        # event pipeline) costs nothing extra on a non-OpenRouter session.
        self.run_worker(self._or_balance_turn_refresh_worker, thread=True, name="or-balance-turn-refresh",
                         group="or-balance-turn-refresh")

    def _autoname_worker(self) -> None:
        try:
            title = self.controller.maybe_autoname_title()
        except Exception:
            title = None
        if title:
            self.call_from_thread(self.notify, f"Session titled: {title}", timeout=3, title="Session")

    # ---- statusLine command (U5 scope D) -------------------------------

    def _statusline_config(self) -> Optional[dict]:
        settings = getattr(self.facade, "settings", None) if self.facade is not None else None
        cfg = getattr(settings, "statusline", None) if settings is not None else None
        return cfg if isinstance(cfg, dict) and cfg.get("command") else None

    def _refresh_statusline(self) -> None:
        cfg = self._statusline_config()
        if cfg is None:
            return
        # 1.0.1 hotfix 15.4: own group= -- see _refresh_cwd_branch's own
        # comment just above for why (the identical bug, the same 5s timer
        # shape, sharing the default group with it too before this fix).
        self.run_worker(lambda: self._statusline_worker(cfg), thread=True, exclusive=True, name="statusline",
                         group="statusline")

    def _statusline_worker(self, cfg: dict) -> None:
        from halo_harness import __version__
        from halo_harness.statusline import build_payload, run_statusline_command

        session = getattr(self.controller, "session", None)
        cost_usd = None
        if session is not None:
            try:
                cost_usd = session.cost_meter.total_usd
            except Exception:
                cost_usd = None
        payload = build_payload(
            session_id=getattr(getattr(session, "log", None), "session_id", "") if session else "",
            cwd=str(self.cwd), model_id=self.status_bar.model, version=__version__, cost_usd=cost_usd,
        )
        text = run_statusline_command(cfg.get("command", ""), payload, cwd=self.cwd)
        self.call_from_thread(self.status_bar.set_statusline_text, text)

    # ---- submit / slash dispatch ------------------------------------------

    def on_text_area_changed(self, event) -> None:
        """3.6.0.2 P4 gate: any change to the box (typing, a paste, a cut, a history recall) makes its text his again."""
        if self._kept_text is not None and getattr(event, "text_area", None) is self.prompt_input \
                and self.prompt_input.text != self._kept_text:
            self._kept_text = None
            line = getattr(self, "card_wait_line", None)
            if line is not None:
                line.clear_kept()  # 3.6.0.2 P5 batch 5: edited, the text is his again
        if self.pending_card is not None and getattr(event, "text_area", None) is self.prompt_input:
            from halo_harness.tui import card_focus
            card_focus.refresh(self)  # J1 M7: an answered card's line says `closes when you send` or `Enter closes it`

    async def on_prompt_input_submitted(self, event: PromptInput.Submitted) -> None:
        text = event.text
        card = self.pending_card
        if card is not None and self._borrowing_card is None and getattr(card, "answered_line", None):
            # 3.6.0.2 P5 batch 4 (K16): a card that waits and was answered elsewhere closes on his Enter and gets
            # nothing; the text then goes as it would with no card.
            from halo_harness.tui.dispatch import _answered_elsewhere
            _answered_elsewhere(self, card)
        if self._kept_text is not None:
            if text == self._kept_text:
                # 3.6.0.2 P4 gate: the words a closed card left in the box (the Enter he meant for it) go
                # nowhere -- not to the card behind it, not as a prompt; once he changes them, Enter is his again.
                self.bell()
                from halo_harness.tui import box_aside
                box_aside.say_kept(self)  # 3.6.0.2 P5 batch 5 (K11): and the kept line says why
                return
            self._kept_text = None
        stripped = text.strip()
        # 1.0.1 fixpass finding 14: a `/`-prefixed submission is ALWAYS an
        # attempted slash command, whatever card/borrow state is active --
        # typing "/permissions" (or Tab-completing a `/` command then Enter,
        # which re-enters here the identical way, see _accept_completion)
        # while a PermissionCard was still pending used to DENY the tool
        # with "The user said: /permissions" instead of ever running the
        # command. Checked BEFORE either branch below -- the card/borrow
        # itself is left completely untouched (neither answered nor
        # cancelled) so the user can still answer it afterward; only PLAIN
        # text (no leading "/") ever answers a card.
        is_slash_command = stripped.startswith("/") and "\n" not in stripped
        # Review 3 item 145: a `!cmd` line keeps the pending image chips too.
        keeps_images = is_slash_command or (stripped.startswith("!") and "\n" not in stripped)
        if stripped and not is_slash_command:
            # 3.1.6.0 R5: sent, so no longer a draft for `/copy draft`.
            self.prompt_input.draft_keeper.sent()

        if self._borrowing_card is not None:
            if is_slash_command:
                self.prompt_input.clear_submitted(keep_images=True)  # finding 68
                # W2c item 1: this slash command used to bypass history
                # entirely (only the DEFAULT path at the bottom of this
                # method, via `_submit_prompt`, ever appended) -- Up now
                # recalls a command typed while a card was borrowing input
                # the same as any other submission.
                self._record_submitted_history(text, event.pasted)
                from halo_harness.tui.slash import handle_slash
                name, _, args = self._without_chip_labels(stripped)[1:].partition(" ")
                await handle_slash(self, name, args)
                return
            card = self._borrowing_card
            self._borrowing_card = None
            self.prompt_input.placeholder = self._current_placeholder_text()
            from halo_harness.tui import box_aside
            self._answering_borrow = True
            try:
                # finding 14: expanded, never the raw "[Pasted text #n ...]"
                # placeholder -- same reasoning as review finding 4's own fix
                # for the ordinary prompt path just below.
                card.resolve_with_message(_expand_pasted(text, event.pasted))
                # 3.6.0.2 P73: an answer that lost its claim (the ask was answered
                # elsewhere first) closed the card and sent nothing: what he typed
                # stays in the box, unsent; otherwise the box empties as before.
                lost = getattr(card, "claim_lost", False)
                if not lost:
                    self.prompt_input.clear_submitted()
            finally:
                self._answering_borrow = False
            # 3.6.0.2 P5 batch 5 (K9, K10, J2 M3): the set-aside draft comes back as the LAST step, after the clear;
            # after a lost claim the box is the draft, a new line, then his words, and the kept guard holds all of it.
            box_aside.card_closed_after_borrow(self, card)
            if lost and self.prompt_input.text.strip():  # K10: the whole box (draft and/or words), not his words alone
                self._kept_text = self.prompt_input.text
                box_aside.say_kept(self)
            return
        if not text.strip():
            return
        # Halo 2.0.3.1: captured BEFORE clear_submitted() wipes the pending
        # chip list just below -- only the ordinary fresh-turn path at the
        # bottom of this method actually attaches them (`_submit_prompt`);
        # every card/borrow/steer branch above and below this point still
        # clears the chips (same as a plain text paste's own placeholder)
        # but never turns them into image blocks -- answering a card is
        # not starting a new turn.
        pending_images = list(self.prompt_input.images)
        # finding 68: a typed slash command (any branch below) keeps the
        # pending image chips for the next real prompt, and `/images` can
        # still list them.
        self.prompt_input.clear_submitted(keep_images=keeps_images)
        self.completion_popup.hide()
        # 3.6.0.2 P5 batch 4 (F-C, K6): text and Enter in the box never answer a card -- a card answers only while
        # it has the focus (or through a borrow he started on it, above). With a card shown, the text goes as it
        # would with no card: a slash command, a steer while a turn runs, a prompt otherwise. The card stays.
        # 1.0.1 hotfix 16: a fresh prompt always re-anchors the transcript
        # to follow the coming reply, even if the user had scrolled up to
        # re-read something earlier -- scroll_end() moving scroll_y back to
        # the true bottom is exactly what Textual's own anchor-reacquire
        # watcher treats as "the user returned to the bottom" (the same
        # mechanism a manual scroll-back-down already triggers), so this
        # needs no anchor-specific API at all. The counter reset is
        # UNCONDITIONAL (see action_scroll_transcript_end's own docstring
        # for why `mark_seen()`'s is_at_bottom()-gated version isn't used
        # here either).
        self.transcript.scroll_end(animate=False)
        self.transcript.new_since_scroll = 0
        self.status_bar.set_new_count(0)
        await self._submit_prompt(text, event.pasted, pending_images)

    def _without_chip_labels(self, command: str) -> str:
        """A `/name` or `!cmd` line minus the pending image chip labels the
        box carried: the chips stay for the next prompt, they are not
        arguments (review 3 item 145)."""
        for label in self.prompt_input._chip_labels():
            command = command.replace(label, "")
        return command.strip()

    def _record_submitted_history(self, text: str, pasted: "dict | None") -> None:
        """W2c item 1: append to `~/.halo/history.jsonl` and invalidate the
        Up-arrow cache -- called from EVERY place text the user typed
        leaves the prompt box as a real submission (a fresh prompt via
        `_submit_prompt` below, a slash command typed while a card is
        borrowing/pending, or a steer on the turn running underneath a
        non-answerable card), not only the default path, so Up always
        recalls the exact thing just typed regardless of which of those
        paths it went through. The raw (unexpanded) `text` is stored --
        same convention `_submit_prompt` always used: a paste placeholder
        stays a placeholder in history/the transcript, only the MODEL ever
        sees the expanded form."""
        from halo_harness import history as history_mod

        try:
            history_mod.append_history_entry(text, str(self.cwd), pasted_contents=pasted or None)
        except OSError:
            pass
        self._history_cache = []  # re-read next Up-arrow, this entry is now in it

    def _build_image_blocks(self, pending_images: list) -> list:
        """Halo 2.0.3.1: `PromptInput.images`' own chip records (`{"path",
        "width", "height", "media_type"}`) -> real Anthropic-shaped wire
        blocks, read fresh from disk right here at submit time (never
        cached earlier -- the chip itself only ever tracked the path/
        metadata). A file that vanished between the paste and the submit
        (deleted, a drive unmounted) is reported once and simply left out
        of this turn's `images` rather than failing the whole submit."""
        from halo_harness.agent.image_attach import image_block_from_path
        blocks = []
        for img in pending_images:
            try:
                blocks.append(image_block_from_path(img["path"]))
            except OSError as e:
                self.notify(f"Could not attach {img['path']}: {e}", severity="error")
        return blocks

    async def _submit_prompt(self, text: str, pasted: dict, pending_images: "list | None" = None) -> None:
        # 2.0.0 Launch intro: "a submitted prompt finishes the line
        # instantly" -- covers the one case a keypress alone wouldn't (the
        # `--cwd`/positional PROMPT auto-submitted at startup via
        # `_initial_prompt`, with no user keystroke at all); harmless no-op
        # once already done/never shown.
        if self.intro_line is not None and not self.intro_line.done:
            self.intro_line.skip()
        self._record_submitted_history(text, pasted)
        stripped = text.strip()
        # U5 scope A: `!cmd` runs a shell command inline, through the Bash
        # tool + permissions, OUTSIDE the model loop entirely -- checked
        # BEFORE the "/" branch (a bare "!" line is never a slash command).
        if stripped.startswith("!") and "\n" not in stripped:
            await self._handle_bang_command(self._without_chip_labels(stripped)[1:].strip())
            return
        if stripped.startswith("/") and "\n" not in stripped:
            from halo_harness.tui.slash import handle_slash

            name, _, args = self._without_chip_labels(stripped)[1:].partition(" ")
            await self.transcript.add_user(stripped)  # 3.6.0.2 P12: the row `❯ /<line>`, before its output
            await handle_slash(self, name, args)
            return
        # review finding 4: the MODEL gets the full pasted text, never the
        # literal "[Pasted text #n +N lines]" placeholder -- ONLY the
        # transcript/history `display` keeps the placeholder form (a 5k-
        # character paste doesn't need to render inline every time).
        expanded = _expand_pasted(text, pasted)
        # U5 scope A: `@file#L10-20` mentions -- read via the Read tool's
        # own path resolution and appended as log SNAPSHOTS (never inlined
        # into the submitted text, same convention as commands/registry.py's
        # `@path` for custom commands). Best-effort; a FakeController (no
        # `.ingest_at_mentions`) just skips this.
        ingest = getattr(self.controller, "ingest_at_mentions", None)
        if callable(ingest):
            try:
                ingest(expanded)
            except Exception:
                pass
        # B2: "never change [the tip] while ... a turn runs" -- set ONLY
        # here (a real model turn), never for the "!"/"/" branches above
        # (which return early and may never fire a matching `turn_done` at
        # all -- this flag would otherwise freeze tip rotation forever).
        self._turn_running = True
        image_blocks = self._build_image_blocks(pending_images) if pending_images else None
        result = self.controller.submit(expanded, images=image_blocks, pasted=pasted or None)
        if result is not None:  # FakeController: a synchronous scripted turn
            for e in result:
                self._local_events.put(e)

    # ---- `!cmd` inline shell (U5 scope A) ------------------------------

    async def _handle_bang_command(self, command: str) -> None:
        """3.6.0.12 BS: the terminal's Enter on a `!` line goes through `Controller.run_bang`, the ONE code path a
        `!` line from Studio takes too: the deny line, the Bash card and the ask's card all come back as the
        Controller's events (`tui/dispatch.py`), so the terminal and Studio show them once each. `own=True`: this
        Enter is his own act, so the ask's card takes the focus (3.6.0.2 P5 batch 4, K3)."""
        if not command:
            return
        run_bang = getattr(self.controller, "run_bang", None)
        if not callable(run_bang):
            await self.transcript.add_note("! inline shell needs a real session (not available here).",
                                            kind="error")
            return
        run_bang(command, own=True)

    # ---- Ctrl+P command palette (U5 scope A) --------------------------

    def action_command_palette(self) -> None:
        # U5 must-do: `list_sessions()` is file I/O -- built off the UI
        # thread, same fix as `_git_branch`/`/resume` below.
        self.run_worker(self._palette_worker, thread=True, name="palette-build")

    def _palette_worker(self) -> None:
        from halo_harness.tui.dialogs.palette import CommandPalette

        items = self._build_palette_items()
        self.call_from_thread(self.push_screen, CommandPalette(items), self._on_palette_pick)

    def _build_palette_items(self) -> "list[dict]":
        items: "list[dict]" = []
        if self.registry is not None:
            for cmd in self.registry.all():
                kind = "skill" if cmd.source == "skill" else "command"
                items.append({"kind": kind, "label": f"/{cmd.name}", "detail": cmd.description, "value": cmd.name})
        try:
            from halo_harness.tui.completion import complete_at_path
            for p in complete_at_path("", str(self.cwd))[:30]:
                items.append({"kind": "file", "label": p, "detail": "", "value": p})
        except OSError:
            pass
        list_sessions = getattr(self.controller, "list_sessions", None)
        if callable(list_sessions):
            try:
                for s in (list_sessions() or [])[:20]:
                    label = s.get("title") or s.get("summary") or s.get("id", "")
                    items.append({"kind": "session", "label": label, "detail": s.get("id", ""),
                                  "value": s.get("id", "")})
            except Exception:
                pass
        return items

    def _on_palette_pick(self, item: Optional[dict]) -> None:
        if not item:
            return
        kind = item.get("kind")
        if kind in ("command", "skill"):
            self.call_next(self._run_palette_command, item["value"])
        elif kind == "file":
            self.prompt_input.text = f"{self.prompt_input.text}@{item['value']} "
            self.prompt_input.move_cursor(self.prompt_input.document.end)
        elif kind == "session":
            if callable(getattr(self.controller, "resume", None)):
                from halo_harness.tui.slash import resume_from_ui
                resume_from_ui(self, item["value"])

    async def _run_palette_command(self, name: str) -> None:
        from halo_harness.tui.slash import handle_slash
        await handle_slash(self, name, "")

    # ---- Ctrl+E: edit the prompt draft in $VISUAL/$EDITOR (U5 scope A) --

    def action_open_editor(self) -> None:
        import os
        from halo_harness import subprocess_safe as sp
        import tempfile

        editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
        if not editor:
            self.notify("No $VISUAL/$EDITOR set.", severity="warning", title="Ctrl+E")
            return
        fd, tmp_path_str = tempfile.mkstemp(suffix=".md", prefix="halo-")
        tmp_path = Path(tmp_path_str)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(self.prompt_input.text)
            # 1.0.1 part 2 fixpass finding 14: pause the hang watchdog for
            # as long as the external editor blocks the main thread --
            # otherwise editing for more than HANG_HEARTBEAT_THRESHOLD_S
            # (15s) writes a hang dump + WARNING every minute it stays open.
            self._enter_suspend_for_editor()
            try:
                with self.suspend():
                    from halo_harness.closing import scrubbed_env, start_persons  # the person's editor: never Halo's
                    start_persons(sp.run, f'{editor} "{tmp_path}"', shell=True, env=scrubbed_env())
            finally:
                self._exit_suspend_for_editor()
            new_text = tmp_path.read_text(encoding="utf-8", errors="replace").rstrip("\n")
            if new_text != self.prompt_input.text:
                self.prompt_input.text = new_text
                self.prompt_input.move_cursor(self.prompt_input.document.end)
        except Exception as e:
            self.notify(f"$EDITOR failed: {type(e).__name__}: {e}", severity="error", title="Ctrl+E")
        finally:
            try:
                tmp_path.unlink()
            except OSError:
                pass

    # ---- chord prefixes + which-key overlay (U5 scope A) ---------------

    def action_chord_prefix(self) -> None:
        # W2c item 2: bare Ctrl+X is normally the chord PREFIX (session
        # export/rename/fork/... -- DEFAULT_KEYBINDINGS), caught here before
        # PromptInput ever sees it (priority=True on the App's own
        # Binding) -- exactly why plain Ctrl+X never cut a selection in the
        # chat box. A selection there means the user wants to CUT it
        # instead (same priority Ctrl+C's own fix above gives copying over
        # the ordinary interrupt/quit path); `TextArea.action_cut` already
        # deletes the selection and copies it via `self.app.copy_to_
        # clipboard` -- overridden above (W4c item 3) with the OSC-52-trust
        # gate and the external-tool fallback, so nothing further is needed
        # here beyond the friendly notice.
        if self.screen.focused is self.prompt_input and self.prompt_input.selected_text:
            selected = self.prompt_input.selected_text
            self.prompt_input.action_cut()
            self.notify(f"Cut {len(selected)} characters", timeout=2)
            return
        self._begin_chord("ctrl+x")

    def action_voice_ptt(self) -> None:  # 3.3.9.0 R2: press to talk, press again to send (tui/slash_voice.py)
        from halo_harness.tui.slash_voice import press
        press(self)

    def action_next_subagent(self) -> None:
        self.transcript.scroll_to_next_subagent(1)

    def action_prev_subagent(self) -> None:
        self.transcript.scroll_to_next_subagent(-1)

    def _begin_chord(self, prefix: str) -> None:
        continuations = tui_keys.chord_continuations(self._keymap.get("Global", {}), prefix)
        if not continuations:
            return
        self._pending_chord = prefix
        self.which_key.show_for(prefix, continuations)
        if self._chord_timer is not None:
            self._chord_timer.stop()
        self._chord_timer = self.set_timer(tui_keys.CHORD_TIMEOUT_S, self._chord_timeout)

    def _chord_timeout(self) -> None:
        self._pending_chord = None
        self.which_key.hide()

    def _clear_pending_chord(self) -> None:
        if self._chord_timer is not None:
            self._chord_timer.stop()
            self._chord_timer = None
        self._pending_chord = None
        self.which_key.hide()

    async def _on_key(self, event) -> None:
        """Overridden ONLY to capture the SECOND keystroke of a chord.
        CRITICAL (same gotcha `PromptInput._on_paste`'s own docstring
        documents): Textual's message pump calls `_on_<event>` at EVERY
        class in the MRO INDEPENDENTLY (`_get_dispatch_methods` walks
        `self.__class__.__mro__`), NOT via normal `super()` chaining -- it
        already calls the base `App._on_key` (priority/non-priority
        binding resolution) automatically, separately, right alongside
        this one. This method must therefore NEVER call `super()._on_key
        (...)` itself (verified: doing so made EVERY key fire its bound
        action TWICE -- Esc interrupted twice, Ctrl+O toggled verbose
        twice/back-to-off, Tab advanced the question strip twice, ...). It
        only ever CONSUMES a key here (the live continuation of a pending
        chord) -- everything else is left for that automatic base
        dispatch to handle on its own, completely untouched.

        1.0.1 hotfix 15.3: self-heal -- run BEFORE the chord check, on
        EVERY key, never stopping/consuming the event itself: if the
        active screen has somehow ended up with no focused widget at all
        (this hotfix's own item 16/17 fixes address the known causes --
        the auto-scroll bug leaving a card's own focus in a bad state, a
        pending permission card getting lost -- but this is a net for
        whatever's not yet found), refocus before letting the key proceed,
        so a key never silently goes nowhere."""
        # Halo 2.0.2 round C (macOS/VS Code terminal brief): `/keys`'s own
        # KeysTesterDialog, when it's the active screen, is handed every
        # raw key THROUGH this one always-runs-first observation point --
        # duck-typed (`halo_keys_tester_receive`, no import coupling
        # either way) rather than giving that dialog its own `on_key`/
        # `_on_key` override, so it needs no opinion of its own on the
        # chord-prefix/self-heal logic below. A key bound to a `priority=
        # True` app-level action (Ctrl+E, Ctrl+X, Ctrl+End) still reaches
        # this dialog too -- this method runs regardless of what, if
        # anything, the SEPARATE binding-resolution pass this docstring's
        # own first paragraph describes does with the same key.
        receiver = getattr(self.screen, "halo_keys_tester_receive", None)
        if receiver is not None:
            receiver(event.key)
        # 2.0.0 Launch intro: "any keypress ... completes it instantly" --
        # a side effect only, never `event.stop()`/`prevent_default()`, so
        # the SAME keystroke that skips the intro still reaches whatever
        # has focus afterward (the prompt input, from the first frame) the
        # same as it would have otherwise; `IntroLine.skip()` is a no-op
        # once already done, so this costs nothing on every ordinary key.
        if self.intro_line is not None and not self.intro_line.done:
            self.intro_line.skip()
        # 1.0.1 fixpass finding 3: healing to the pending card must be
        # scoped to the BASE screen (`self.screen is self.screen_stack[0]`)
        # -- a modal with nothing focusable of its own (PagerScreen, opened
        # with `o` from a ToolCard or from the pending ImproveCard) used to
        # get healed to the CARD instead, which lives on the screen
        # UNDERNEATH it: the binding chain for the next key then built from
        # that hidden card, not the modal actually on top, so the pager's
        # own `q`/`o` bindings vanished and the hidden card's keys fired
        # instead (`q` ended `/improve`, `a` applied a candidate unseen,
        # `1`/`y` approved a permission unseen). A modal screen now always
        # goes through `focus_next()` instead -- a no-op when it has
        # nothing focusable (exactly PagerScreen's case), the correct
        # first-focusable pick when it does (an ordinary picker dialog).
        #
        # H15 Part B: --debug tracing -- every Key event, with the
        # currently-focused widget and the active screen, BEFORE the
        # self-heal/chord logic below touches either (so a trace always
        # shows the REAL pre-handling state a hang investigation needs).
        focused = self.screen.focused
        # 1.0.1 part 2 fixpass finding 17: `_debug_key_repr` -- a printable
        # character logs as a fixed placeholder, never the real key, so a
        # password/token typed while --debug is on can't be reconstructed
        # from bridge.log one keystroke at a time.
        self._debug_trace("key: %s focused=%s screen=%s", _debug_key_repr(event.key),
                           type(focused).__name__ if focused is not None else None,
                           self._active_screen_name())
        if self.screen.focused is None:
            if self.screen is self.screen_stack[0]:
                # 3.6.0.2 P5 batch 4 (K13): the heal now runs where the key arrives (card_focus.before_key); here
                # only as a net, with the same choice (a card that waits never gets the focus back this way).
                from halo_harness.tui import card_focus
                card_focus.heal(self)
            else:
                self.screen.focus_next()
        if self._pending_chord is not None:
            prefix = self._pending_chord
            full = f"{prefix} {tui_keys.normalize_keystroke(event.key)}"
            self._clear_pending_chord()
            action = self._keymap.get("Global", {}).get(full)
            if action:
                event.stop()
                event.prevent_default()
                await self._run_keymap_action(action)

    async def _run_keymap_action(self, name: str) -> None:
        slash_name = _SLASH_CHORD_ACTIONS.get(name)
        if slash_name is not None:
            from halo_harness.tui.slash import handle_slash
            await handle_slash(self, slash_name, "")
            return
        handler_name = _METHOD_ACTIONS.get(name)
        if handler_name is None:
            return
        method = getattr(self, handler_name, None)
        if method is None:
            return
        result = method()
        if inspect.isawaitable(result):
            await result

    # ---- / and @ completion ------------------------------------------

    async def on_prompt_input_completion_query(self, event: PromptInput.CompletionQuery) -> None:
        from halo_harness.tui.completion import complete_at_path, complete_slash

        if event.kind in ("accept", "accept_submit"):
            await self._accept_completion(submit=(event.kind == "accept_submit"))
            return
        self._completion_kind = event.kind
        if event.kind == "slash":
            self._completion_items = [inv for inv, _desc in complete_slash(event.token, self.registry)]
        elif event.kind == "arg":
            self._completion_items = self._complete_role_command_arg(event.token)
        elif event.kind == "themearg":
            self._completion_items = self._complete_theme_command_arg(event.token)
        else:
            self._completion_items = complete_at_path(event.token, str(self.cwd))
        self.completion_popup.show(self._completion_items)
        # 1.0.1 hotfix 1: keeps PromptInput's own `_completion_open` flag in
        # sync with the popup's real (post-`show()`) display state -- `show`
        # itself sets `display = bool(items)`, so an empty result (nothing
        # matches the filter) correctly falls back to ordinary Up/Down.
        self.prompt_input.set_completion_open(bool(self._completion_items))

    def _complete_role_command_arg(self, token: str) -> "list":
        """Halo 2.0.2 brief A.4: ranks candidates for `/role <name>
        <model> [effort]` / `/roles set <name> <model> [effort]`'s
        CURRENT argument -- role names first, then model refs (the same
        enumerated catalog `/model`'s own picker uses, via `controller.
        list_models()`), then the effort levels valid for whichever
        model was typed into the PREVIOUS argument. Which argument this
        even is comes from the live prompt's own full first line +
        cursor column (`current_token`'s own parameters) -- read directly
        off the widget here rather than widening `CompletionQuery` (kept
        a plain 2-field message, unchanged for "slash"/"at")."""
        from halo_harness.tui.completion import filter_items, role_command_arg_index, role_command_args

        row, col = self.prompt_input.cursor_location
        line = self.prompt_input.document.get_line(row)
        arg_index = role_command_arg_index(line, col)
        if arg_index is None:
            return []
        if arg_index == 0:
            from halo_harness.roles import known_role_names
            runtime = getattr(getattr(self.controller, "session", None), "agent_runtime", None)
            candidates = list(known_role_names(getattr(runtime, "role_table", None),
                                                getattr(runtime, "cli_role_overrides", None)))
            return filter_items(candidates, token)
        if arg_index == 1:
            # finding 24: cheap time-based cache -- collapses a typing
            # burst (one keystroke = one completion query) into one real
            # `list_models()` call instead of rebuilding the whole
            # models.json + dbx catalog + model table candidate list on
            # every keystroke while this argument's popup stays open.
            now = time.monotonic()
            if self._role_model_cache is None or (now - self._role_model_cache_at) > 2.0:
                try:
                    rows = self.controller.list_models()
                except Exception:
                    rows = []
                # Real `Controller.list_models()` rows are dicts with a
                # "ref" key; `testing.fake_controller.FakeController`'s
                # own (a TUI-pilot-test stand-in, never the real thing)
                # are bare strings -- both accepted so this never crashes
                # under either.
                candidates = [r.get("ref") for r in rows if isinstance(r, dict) and r.get("ref")]
                candidates += [r for r in rows if isinstance(r, str) and r]
                self._role_model_cache = candidates
                self._role_model_cache_at = now
            return filter_items(self._role_model_cache, token)
        # finding 24: `pieces[1]` of the FULL line used to be read as "the
        # model just typed" -- that's the role name for `/role ... <effort>`
        # and the literal word "set" for `/roles set ... <effort>`. The
        # model is always argument 1 (0 = role name) once the command's
        # own `/role`/`/roles set` prefix is stripped off -- which is
        # exactly what `role_command_args` (shared with `role_command_arg_
        # index` above) does.
        pieces = role_command_args(line) or []
        model_text = pieces[1] if len(pieces) > 1 else ""
        return filter_items(self._effort_levels_for(model_text), token)

    def _complete_theme_command_arg(self, token: str) -> "list":
        """Halo 2.0.8: theme names for `/theme <name>` (`halo_harness.theme.
        VALID_THEMES`, sorted)."""
        from halo_harness.theme import THEME_VALUES  # 3.3.15.0 R4: + auto (follow the system)
        from halo_harness.tui.completion import filter_items
        names = sorted(THEME_VALUES)
        if token in names:
            return []
        return filter_items(names, token)

    def _effort_levels_for(self, model_text: str) -> "list":
        """The effort words a just-typed (possibly partial/invalid) model
        ref's own route accepts -- every harness-wide level when
        `model_text` is empty/unresolvable, never raises."""
        from halo_harness.providers.profiles import EFFORT_LEVELS
        if not model_text:
            return list(EFFORT_LEVELS)
        try:
            from halo_harness.model import parse_model_ref
            from halo_harness.providers.effort import effort_set
            from halo_harness.providers.routing import Route
            ref = parse_model_ref(model_text, getattr(self.controller, "routes", None))
            route = Route(provider=ref.provider, upstream_model=ref.model, dialect=ref.dialect)
            allowed = effort_set(route, state_dir=getattr(self.controller, "state_dir", None)).allowed
            return list(allowed) if allowed else list(EFFORT_LEVELS)
        except Exception:
            return list(EFFORT_LEVELS)

    def on_prompt_input_completion_dismissed(self, _event: PromptInput.CompletionDismissed) -> None:
        self.completion_popup.hide()
        self._completion_items = []
        self.prompt_input.set_completion_open(False)

    def on_prompt_input_completion_nav(self, event: PromptInput.CompletionNav) -> None:
        """1.0.1 hotfix 1: Up/Down while the popup is open move its
        highlighted entry (wrapping around both ends) instead of moving the
        prompt cursor or walking history."""
        if not self.completion_popup.display or not self._completion_items:
            return
        count = len(self._completion_items)
        current = self.completion_popup.highlighted or 0
        self.completion_popup.highlighted = (current + event.direction) % count

    async def _accept_completion(self, submit: bool = False) -> None:
        """Insert the highlighted completion. `submit=True` (Enter, not
        Tab) additionally runs a `/` command right away -- Claude Code
        parity, see PromptInput._on_key -- through the ordinary submit path
        so pending cards, history and the input reset all behave exactly as
        for a typed-out command. `@` path completions are never submitted."""
        if not self.completion_popup.display or not self._completion_items:
            if not submit:
                # 3.6.0.2 P5 batch 4 (K7): Tab in the box with a card shown turns to the card (not during a borrow).
                from halo_harness.tui import card_focus
                card_focus.tab_from_box(self)
            return
        idx = self.completion_popup.highlighted or 0
        chosen = self._completion_items[idx % len(self._completion_items)]
        kind = self._completion_kind
        text = (chosen[1:] if kind == "slash" else chosen).rstrip("/")
        self.prompt_input.replace_current_token(kind, text + " ")
        self.completion_popup.hide()
        self._completion_items = []
        self.prompt_input.set_completion_open(False)
        if submit and kind == "slash":
            await self.on_prompt_input_submitted(
                PromptInput.Submitted(self.prompt_input.text, self.prompt_input.pasted))

    # ---- history Up/Down (D-TUI: "history Up/Down with prefix filter") ---

    def on_prompt_input_history_nav(self, event: PromptInput.HistoryNav) -> None:
        from halo_harness import history as history_mod

        if not self._history_cache:
            try:
                entries = history_mod.load_merged_history(str(self.cwd))
            except OSError:
                entries = []
            all_displays = [(e.get("display", ""), _recalled_pastes(e.get("pastedContents")))
                            for e in entries if e.get("display")]
            self._history_draft = self.prompt_input.text
            self._history_draft_pasted = dict(self.prompt_input.pasted)
            # W2c item 1: "with text typed on the first line, Up walks only
            # entries that start with that text" (Claude Code's own prefix-
            # filtered recall); "Up on an EMPTY first line recalls the
            # newest entry" -- no filter at all. The prefix is captured
            # ONCE, right here at the START of this navigation run (the
            # same moment `_history_draft` above is captured) -- walking
            # further with Up/Down never re-derives it from whatever
            # recalled text is currently showing.
            prefix = self.prompt_input.document.get_line(0)
            self._history_cache = ([d for d in all_displays if d[0].startswith(prefix)] if prefix
                                    else all_displays)
            self._history_index = len(self._history_cache)
        if event.direction < 0 and self._history_index > 0:
            self._history_index -= 1
            self._show_recalled(*self._history_cache[self._history_index])
        elif event.direction > 0 and self._history_index < len(self._history_cache):
            self._history_index += 1
            if self._history_index == len(self._history_cache):
                self._show_recalled(self._history_draft, self._history_draft_pasted)
            else:
                self._show_recalled(*self._history_cache[self._history_index])
        else:
            return  # 3.6.0.11: nothing to recall (no older entry, none that starts so): the cursor stays where it is
        self.prompt_input.move_cursor(self.prompt_input.document.end)

    def history_walking(self) -> bool:
        """Does the prompt show an entry Up/Down recalled, untouched, the cursor where the recall left it (the end)?
        Then Up and Down keep walking history; otherwise they move in the prompt first (3.6.0.11, PromptInput)."""
        cache, at = self._history_cache, self._history_index
        if not cache or not 0 <= at < len(cache):
            return False
        box = self.prompt_input
        return box.text == cache[at][0] and box.cursor_location == box.document.end

    def _show_recalled(self, display: str, pasted: dict) -> None:
        """Put a recalled entry in the box WITH its paste contents (finding
        72): a `[Pasted text #n ...]` placeholder is only expanded at submit
        time from `prompt_input.pasted`, so recalling the text alone sent
        the placeholder to the model literally."""
        self.prompt_input.text = display
        self.prompt_input.pasted = dict(pasted)
        self.prompt_input._paste_counter = max(pasted, default=0)

    # ---- inline cards (D-TUI scope D) -------------------------------------

    def set_pending_card(self, card, *, own_act: bool = False) -> None:
        # review finding 7 / scope 0(c): the prompt stays ENABLED while a
        # card is pending (it always did for an ordinary running turn;
        # a card is not different) -- steering must still work ("steer
        # during a pending card does not answer the card").
        # 3.6.0.2 P5 batch 4 (K1-K3, K19): the card does NOT take the focus here. Whether it takes it or waits is
        # decided once, after the keys already queued (tui/card_focus.py); `own_act` marks a card his own command
        # shows (`!cmd`, /effort, /rewind, /undo, /redo): the key that ran the command never makes it wait. A card
        # shown while another one waits sends that one back to the front of the queue (J2 M5).
        from halo_harness.tui import card_focus
        card_focus.on_shown(self, card, own_act=own_act)
        self.pending_card = card
        # 1.0.1 fixpass finding 15: recorded BEFORE set_focus -- a card too
        # tall to already be fully visible makes Textual's own
        # Screen.set_focus(scroll_visible=True) scroll it into view (a
        # plain `not self.can_view_entire(widget)` check upstream, so a
        # card that DOES already fit never triggers this at all, unchanged
        # from Textual's own default), which releases the transcript's
        # bottom anchor same as any ordinary scroll -- clear_pending_card
        # below uses this to re-anchor, but only when it's actually needed.
        self._card_interrupted_following = self.transcript.is_following()
        self.call_later(card_focus.decide, self, card)
        self.bell()
        self._maybe_notify_input_needed()
        # 1.0.1 hotfix 17.3: a PermissionCard specifically (not the plan/
        # question cards, nor the /effort selector) gets its own status bar
        # tag and prompt placeholder the MOMENT it mounts, not only once the
        # user presses "4" and borrows the input for deny feedback -- a
        # pending permission ask must be impossible to miss even if the
        # auto-scroll fix (item 16) still somehow leaves it out of view.
        from halo_harness.tui.widgets.cards import PermissionCard, permission_placeholder
        if isinstance(card, PermissionCard):
            self.prompt_input.placeholder = permission_placeholder(card)
            self.status_bar.set_pending_permission(True, five=bool(card.suggested_rule))
        self._refresh_needs_you_tag()

    def _refresh_needs_you_tag(self) -> None:
        """Halo 2.0.1 W3a: `needs you · N` -- N is the active card (if any)
        plus everything still queued behind it; the tag disappears only
        once N reaches 0 (finding 16: "the status tag stays up while any
        entry remains")."""
        count = (1 if self.pending_card is not None else 0) + len(self._pending_queue)
        self.status_bar.set_needs_you(count)

    async def enqueue_pending_card(self, card, *, marker_text: str, own_act: bool = False) -> None:
        """Halo 2.0.1 W3a (finding 16 / PendingDock): the ONE entry point
        `tui/dispatch.py`'s permission/question/plan handlers and `_handle_
        bang_command`'s inline-shell ask all go through now, replacing the
        old `await app.transcript.mount_widget(card); app.set_pending_card
        (card)` pair -- a queue keyed by each card's own `request_id`
        (carried on the card object itself) means a second concurrent ask
        no longer silently overwrites the first.

        The transcript ALWAYS gets a one-line marker right where the ask
        happened -- its natural position in the conversation -- whether
        this card becomes active immediately or has to wait; `clear_
        pending_card` rewrites it to the card's own `decision_line` once
        it's actually answered. The card itself only ever gets MOUNTED
        (into `self.pending_dock`) once it's actually active -- a queued
        card is tracked here but not yet a live widget anywhere."""
        marker = await self.transcript.add_note(marker_text, kind="pending-marker")
        self._pending_markers[id(card)] = marker
        # 3.6.0.2 P73: a new ask under the same request id means the old one stopped waiting; a marker its
        # lost key left for a winner's event that never came must not take this ask's answer.
        self._lost_markers.pop(_ask_key(card), None)
        # 3.6.0.2 P5 batch 4: his own act counts only for the showing that act causes (a card that queues behind
        # another and comes forward later is decided like any other).
        card._own_act_first = bool(own_act and self.pending_card is None and not self._pending_queue)
        # Finding 71: every card goes through the queue and ONE serialized
        # activation, so a card arriving while the previous one is being
        # handed over can never be shown over (and orphaned by) the other.
        self._pending_queue.append(card)
        self._refresh_needs_you_tag()
        await self._activate_next_pending_card()

    async def _activate_next_pending_card(self) -> None:
        """Show the queue's front card in the dock when no card is active.
        Serialized by a lock and re-checked inside it: a second caller (the
        hand-off scheduled by `clear_pending_card`, or a new ask) finds the
        slot taken or the queue empty and does nothing."""
        async with self._pending_lock:
            if self.pending_card is not None or not self._pending_queue:
                return
            nxt = self._pending_queue.pop(0)
            if nxt.is_mounted:
                # J2 M5: a card his own command set aside comes forward again where it was drawn.
                if self.pending_dock.card is nxt:
                    self.pending_dock.display = True
            else:
                await self.pending_dock.show_card(nxt)
            own_act = getattr(nxt, "_own_act_first", False)
            nxt._own_act_first = False
            self.set_pending_card(nxt, own_act=own_act)

    async def _clear_dock_if_idle(self) -> None:
        """Hide the dock only when no card is active or queued -- a card
        that arrived after the clear was scheduled must stay visible."""
        async with self._pending_lock:
            if self.pending_card is None and not self._pending_queue:
                await self.pending_dock.clear()

    def _maybe_notify_input_needed(self) -> None:
        """U5 scope D: "terminal bell + notify-send/toast when input is
        needed and `inputNeededNotifEnabled`" -- the bell above always
        fires; this ADDS a desktop `notify-send` (Linux), gated on that
        setting (default off -- see `Settings.input_needed_notif_enabled`).
        Best-effort: no `notify-send` on PATH (not Linux, minimal
        container, ...) is silently skipped, never an error."""
        settings = getattr(self.facade, "settings", None) if self.facade is not None else None
        if settings is None or not getattr(settings, "input_needed_notif_enabled", False):
            return
        import shutil
        if not shutil.which("notify-send"):
            return
        self.run_worker(self._notify_send_worker, thread=True, name="notify-send")

    def _notify_send_worker(self) -> None:
        try:
            subprocess.run(["notify-send", "halo", "Input needed"], timeout=3,
                            capture_output=True)
        except (OSError, subprocess.SubprocessError):
            pass

    def clear_pending_card(self) -> None:
        # Halo 2.0.1 W3a (finding 16 / PendingDock): rewrite this card's own
        # transcript marker (if it went through `enqueue_pending_card`, i.e.
        # it's a permission/question/plan card -- an EffortCard/RewindCard/
        # ImproveCard, which never gets a marker, is a harmless no-op pop
        # here) to its decision line BEFORE anything else -- same
        # "⏸ ... see below" widget, now showing what was actually decided.
        finished = self.pending_card
        marker = self._pending_markers.pop(id(finished), None) if finished is not None else None
        if marker is not None and getattr(finished, "answered_line", None):
            # 3.6.0.2 P5: answered elsewhere before his act closed it -- the marker keeps the winner's words.
            marker.set_text(finished.answered_line)
        elif marker is not None and getattr(finished, "claim_lost", False):
            # 3.6.0.2 P73: this card's answer lost its claim -- it never writes
            # its own decision; the winner's `ask_answered` names it here.
            self._lost_markers[_ask_key(finished)] = marker
        elif marker is not None:
            # W4c item 1: `set_text` (not a bare `.update()`) keeps the
            # marker's own `copy_text()` -- what a transcript copy actually
            # reads -- in sync with what's now on screen, so a selection
            # that includes this marker after the ask is answered copies
            # the DECISION line, never the stale "... needed, see below".
            marker.set_text(getattr(finished, "decision_line", None) or "(resolved)")
        self.pending_card = None
        self._held_card = None
        self.prompt_input.placeholder = self._current_placeholder_text()
        self.status_bar.set_pending_permission(False)
        self._focus_on_base(self.prompt_input)
        from halo_harness.tui import box_aside, card_focus
        if not self._answering_borrow and self._borrowing_card is None:
            box_aside.bring_back(self)  # 3.6.0.2 P5 batch 5 (K9): the card closed; before the next card's decision
        card_focus.refresh(self)
        # 1.0.1 fixpass finding 15: re-anchor if the transcript was
        # following right before this card interrupted it -- scroll_end()
        # is exactly what Textual's own anchor-reacquire watcher treats as
        # "back at the bottom" (the same mechanism on_prompt_input_
        # submitted/action_scroll_transcript_end already use), so output
        # after this point (e.g. right after "approve plan") follows again
        # instead of staying wherever a tall card's own scroll-to-center
        # left it. Conditional, never unconditional -- a user who had
        # scrolled UP to re-read something before the card ever appeared
        # must not be yanked back down just for answering it.
        if self._card_interrupted_following:
            self.transcript.scroll_end(animate=False)
        self._card_interrupted_following = False
        # Finding 16: activate whatever's next in the queue (if anything) --
        # scheduled via call_later (Textual's own async-aware callback
        # scheduling) rather than awaited here, since this method is called
        # from many SYNC contexts (a card's own on_decide/on_answer/on_reply
        # closure, itself invoked from a Textual key-binding action).
        if self._pending_queue:
            self.call_later(self._activate_next_pending_card)
        else:
            if marker is not None:
                # `finished` went through `enqueue_pending_card` (it's the
                # dock's own card) and nothing else is queued behind it --
                # hide the dock. An EffortCard/RewindCard/ImproveCard etc.
                # (no marker at all -- never routed through the dock) skips
                # this entirely, same as before this brief.
                self.call_later(self._clear_dock_if_idle)
            self._refresh_needs_you_tag()

    def mark_answered_elsewhere(self, request_id: str, line: str) -> None:
        """3.6.0.2 P5 (P4 is OUT, the coordinator's gate): an ask answered over
        the control socket (Studio, the phone) closes NO card, brings no card
        forward and moves no focus -- a card that took the focus while he typed
        sent his keys or words to the wrong ask. Only text changes: the card's
        marker reads the ONE muted line (`Answered in Studio: <label>`) and the
        card remembers it (`answered_line`); his own next act on it (a key, or
        Enter in the box it borrows) closes it, sends nothing (dispatch's
        `_answered_elsewhere`) and leaves his words in the box. A card whose
        own key already lost the claim gets the line on its marker. Matched by
        request id, a plan's too (never by the bare key "plan")."""
        if not request_id:
            return
        marker = self._lost_markers.pop(request_id, None)
        if marker is not None:
            marker.set_text(line)
            return
        cards = ([self.pending_card] if self.pending_card is not None else []) + list(self._pending_queue)
        for card in cards:
            if _ask_key(card) == request_id:
                card.answered_line = line
                waiting = self._pending_markers.get(id(card))
                if waiting is not None:
                    waiting.set_text(line)
                from halo_harness.tui import card_focus
                card_focus.refresh(self)  # K16: a waiting card's line now says how it was answered
                return

    def borrow_input(self, card, *, placeholder: str) -> None:
        """A card needs one line of free text (deny feedback, "Other...",
        plan feedback) -- give it back to PromptInput temporarily; the next
        `Submitted`/Esc routes to `card.resolve_with_message` instead of a
        new turn (see `on_prompt_input_submitted`/`action_escape_pressed`)."""
        self._borrowing_card = card
        self.prompt_input.disabled = False
        self.prompt_input.placeholder = placeholder
        # 3.6.0.2 P5 batch 5 (K9): whatever the card, his draft (text, pastes, chips) is set aside, not emptied.
        from halo_harness.tui import box_aside
        box_aside.set_aside(self)
        self._focus_on_base(self.prompt_input)

    def _focus_on_base(self, widget) -> None:
        """Focus a widget that lives on the base screen without stealing
        focus from a dialog on top (review 3 item 11). `App.set_focus` acts
        on the ACTIVE screen and Textual does not check membership, so a
        card arriving under a picker became the picker's focused widget and
        the digits typed into its search box answered the hidden card. With
        a dialog open the base screen's own focus is set instead; the card
        takes the keys once the dialog closes."""
        base = self.screen_stack[0] if self.screen_stack else None
        if base is None or self.screen is base:
            self.set_focus(widget)
        else:
            base.set_focus(widget)

    def resolve_permission_decision(self, request_id: str, decision: dict, *, suggested_rule):
        from halo_harness.permissions import SettingsWriteRefused

        scope = decision.get("scope")
        # review finding 3: a comma-joined multi-segment suggestion (e.g. a
        # `make build && npm test` card) names MORE than one rule --
        # learn/write every one of them, not just the first (`suggested_
        # rule` is now populated for every interactive ask, not just
        # print-mode, so this path is finally reachable at all).
        rules = ([r.strip() for r in suggested_rule.split(", ") if r.strip()]
                 if (scope in ("session", "always") and suggested_rule) else [])
        reply = {"action": decision["action"], "reason": "", "rule": rules[0] if rules else None,
                 "message": decision.get("message", "")}
        ok = self.controller.answer_permission(request_id, reply)
        if ok is False:  # 3.6.0.2 P7/P73: no longer waiting -- the card closes and nothing else happens (no toast)
            return False
        for extra_rule in rules[1:]:
            self.controller.add_permission_rule(extra_rule, "session")
        if scope == "always" and rules:
            written: list = []
            for rule_text in rules:
                try:
                    self.controller.add_permission_rule(rule_text, "local")
                    written.append(rule_text)
                except SettingsWriteRefused as e:
                    self.notify(str(e), severity="error", title="Could not save rule", timeout=8)
            if written:
                dest = str(self.cwd / ".claude" / "settings.local.json")
                self.notify(f"Rule(s) added to {dest}: {', '.join(written)}", title="Permission")
        if scope == "ask" and suggested_rule:
            self._save_ask_rules([r.strip() for r in suggested_rule.split(", ") if r.strip()])
        return ok

    def _save_ask_rules(self, rules: list) -> None:
        """3.6.0.37 P14: the card's "Yes, but always ask" -- this call was allowed once (the reply carried no rule);
        each rule of the suggestion is learned by the running session as an ask rule and written to
        `permissions.ask` of the file "Yes, always" writes."""
        from halo_harness.permissions import SettingsWriteRefused
        written: list = []
        for rule_text in rules:
            try:
                self.controller.add_ask_rule(rule_text)
                written.append(rule_text)
            except SettingsWriteRefused as e:
                self.notify(str(e), severity="error", title="Could not save rule", timeout=8)
        if written:
            dest = str(self.cwd / ".claude" / "settings.local.json")
            self.notify(f"Ask rule added to {dest}: {', '.join(written)}. Halo asks for this every time, also in "
                        "auto and acceptEdits; bypassPermissions skips it, and a run with no one to ask (-p, a "
                        "workflow) is refused it.", title="Permission", timeout=12)

    # ---- keys ---------------------------------------------------------

    def action_cycle_mode(self) -> None:
        new_mode = next_mode(self.status_bar.mode)
        self.controller.set_permission_mode(new_mode)
        self.status_bar.set_mode(new_mode)
        self._reevaluate_pending_permission_for_mode(new_mode)
        # 2.0.1 W3a: a plain one-line toast naming what the new mode does --
        # describes behaviour only (tui/keys.py::MODE_DESCRIPTIONS), never
        # gates it.
        from halo_harness.tui.keys import MODE_DESCRIPTIONS
        self.notify(f"{new_mode}: {MODE_DESCRIPTIONS.get(new_mode, '')}", title="Mode", timeout=3)

    def _reevaluate_pending_permission_for_mode(self, mode: str) -> None:
        """1.0.1 hotfix 17.2: switching mode (Shift+Tab here, `/permissions`
        in slash.py) WHILE a permission card is still pending must resolve
        THAT card under the new mode right away -- `Controller.
        set_permission_mode` only changes `permission_engine.mode` for
        FUTURE asks (a plain, thread-safe attribute write); an ask already
        blocked in `Session._await_permission_decision` is untouched by it,
        so without this it sits there forever even once `auto`/
        `bypassPermissions` would have allowed it. Root-cause match for
        the owner's report: he pressed Shift+Tab to `auto`, the status bar
        updated, but the turn never continued -- the pending ask underneath
        was never re-decided.

        1.0.1 fixpass finding 4: the old unconditional `action_choose_once()`
        blindly ALLOWED regardless of an explicit `ask:` rule (which still
        asks in every mode but `bypassPermissions` -- `auto` does not skip
        it); `Controller.reevaluate_pending_permission` re-runs the real
        `permission_engine.decide()` for the parked request instead, and
        only resolves on an actual "allow"/"deny" verdict -- a card still
        "ask" under the new mode is left alone, exactly like any other
        unresolved ask. A card the user is already answering (pressed "4",
        typing why not) is skipped entirely -- a mode change must never
        turn that in-progress rejection into "allow once" out from under
        them (the old bug: `_borrowing_card` was then left pointing at the
        now-finished card, so the NEXT Enter answered nothing and cleared
        whatever card was ACTUALLY pending by then instead)."""
        from halo_harness import events as _events
        from halo_harness.tui.widgets.cards import PermissionCard
        sink = getattr(getattr(self.controller, "events", None), "put", None)
        card = self.pending_card
        if isinstance(card, PermissionCard) and not card.done and not card.awaiting_feedback:
            action = self.controller.reevaluate_pending_permission(card.request_id)
            if action in ("allow", "deny"):  # else still "ask" under the new mode -- leave it up
                _events.answered(sink, card.request_id, "permission", {"action": action}, "terminal")  # 3.6.0.2 P6
                card.resolve_externally(action)
                if self._borrowing_card is card:
                    self._borrowing_card = None
                self.clear_pending_card()
        # review finding 21: the ACTIVE card is handled above; anything still
        # parked in `_pending_queue` (Halo 2.0.1 W3a's PendingDock FIFO -- a
        # second, third, ... ask that arrived while an earlier one was still
        # up) used to keep asking under the new mode no matter how many of
        # them auto/bypassPermissions now decides outright -- each had to be
        # answered by hand regardless of the mode switch that just resolved
        # the one on top. Re-evaluate every queued card the same way,
        # dropping (and resolving) the ones the new mode actually decides; a
        # card still "ask" is left exactly where it was, in the same order.
        if not self._pending_queue:
            return
        still_queued = []
        dropped_any = False
        for queued in self._pending_queue:
            if not isinstance(queued, PermissionCard) or queued.done or queued.awaiting_feedback:
                still_queued.append(queued)
                continue
            action = self.controller.reevaluate_pending_permission(queued.request_id)
            if action not in ("allow", "deny"):
                still_queued.append(queued)
                continue
            _events.answered(sink, queued.request_id, "permission", {"action": action}, "terminal")  # 3.6.0.2 P6
            queued.resolve_externally(action)
            marker = self._pending_markers.pop(id(queued), None)
            if marker is not None:
                marker.set_text(getattr(queued, "decision_line", None) or "(resolved)")
            dropped_any = True
        if dropped_any:
            self._pending_queue = still_queued
            self._refresh_needs_you_tag()

    def action_scroll_transcript_end(self) -> None:
        """1.0.1 hotfix 16: End/Ctrl+End (bound above) and a click on the
        status bar's own "N new" indicator (StatusBar.on_click) all land
        here -- jump to the bottom and re-anchor (scroll_end() moving
        scroll_y to the true max is exactly what Textual's own anchor-
        reacquire watcher treats as "back at the bottom", so nothing
        anchor-specific needs calling here beyond the plain scroll).

        The counter reset is UNCONDITIONAL (never `mark_seen()`'s own
        `is_at_bottom()`-gated version) -- `scroll_y` from a just-issued
        `scroll_end()` is not guaranteed to have already propagated through
        Textual's reactive watcher by the time this next line runs, so
        gating on it here read stale state and left "N new" showing a
        nonzero count right after the very key that's supposed to clear it."""
        self.transcript.scroll_end(animate=False)
        self.transcript.new_since_scroll = 0
        self.status_bar.set_new_count(0)

    async def action_clear_view(self) -> None:
        # review finding 7: `clear_view` used to remove a pending card
        # right along with everything else WITHOUT clearing `pending_
        # card`, leaving the app in a state where the prompt stayed
        # disabled and nothing (not even double Ctrl+C's own separate
        # path) but quit could recover -- re-mount the SAME card instance
        # (its own answer state lives on the Python object, not the DOM).
        card = self.pending_card
        await self.transcript.clear_view()
        if card is not None:
            # Halo 2.0.1 W3a: a permission/question/plan card now lives in
            # `self.pending_dock` (finding 16's queue), a SIBLING of the
            # transcript -- `/clear` only wipes the transcript, so that
            # card was never removed at all and must not be re-mounted a
            # second time (Textual raises on mounting an already-mounted
            # widget). An EffortCard/RewindCard/ImproveCard etc. still
            # mounts directly into the transcript (unchanged), so it DOES
            # need re-mounting here, same as before this brief.
            # 3.6.0.2 P5 batch 4 (K13): a card that waits stays waiting; the box keeps the keys.
            from halo_harness.tui import card_focus
            target = self.prompt_input if card_focus.waits(self, card) else card
            if getattr(card, "parent", None) is self.pending_dock:
                self.set_focus(target)
            else:
                await self.transcript.mount_widget(card)
                self.set_focus(target)

    def action_focus_next(self) -> None:
        """3.6.0.2 P5 batch 4 (K8): Tab on the shown card goes back to the box, answers nothing, and the card waits
        from then on. Everywhere else (a dialog, the transcript) Textual's own Tab."""
        from halo_harness.tui import card_focus
        if not card_focus.tab_from_card(self):
            super().action_focus_next()

    def action_toggle_verbose(self) -> None:
        self.verbose = not self.verbose
        for card in self.transcript.tool_cards.values():
            card.set_verbose(self.verbose)
        for block in self.transcript._blocks.values():
            if hasattr(block, "set_expanded"):
                block.set_expanded(self.verbose)

    def action_escape_pressed(self) -> None:
        # U5: Esc is a PRIORITY binding (caught in `on_event` before the
        # key ever reaches `_on_key`), so it's the one escape hatch a
        # pending chord's own timeout-based clearing can't otherwise see --
        # clear it here too, so Esc always cancels a stray "ctrl+x ..."
        # immediately rather than leaving the which-key overlay stale for
        # up to CHORD_TIMEOUT_S.
        if self._pending_chord is not None:
            self._clear_pending_chord()
        # 1.0.1 hotfix 1: Esc closes an open `/`/`@` completion popup first
        # (never also interrupts a running turn in the same keypress) --
        # checked before the borrowing-card/pending-card/interrupt branches
        # below, which is what Esc did unconditionally before this fix.
        if self.completion_popup.display:
            self.completion_popup.hide()
            self._completion_items = []
            self.prompt_input.set_completion_open(False)
            return
        if self._borrowing_card is not None:
            card = self._borrowing_card
            self._borrowing_card = None
            self._answering_borrow = True
            try:
                self.prompt_input.clear_submitted()
                self.prompt_input.placeholder = self._current_placeholder_text()
                card.resolve_with_message("")
            finally:
                self._answering_borrow = False
            from halo_harness.tui import box_aside
            box_aside.card_closed_after_borrow(self, card)  # 3.6.0.2 P5 batch 5 (K9, J2 M3): the LAST step
            return
        if self.pending_card is not None:
            return  # the focused card's own Esc binding handles it
        if not self._turn_running and self.prompt_input.text:
            # 3.0.2.0: nothing to interrupt -- Esc clears what was typed
            # (the owner had to hold Delete after a stray paste).
            self.prompt_input.clear_submitted()
            self.prompt_input.placeholder = self._current_placeholder_text()
            return
        self.controller.interrupt()

    def copy_to_clipboard(self, text: str, *, confirm: bool = True) -> None:
        """W4c item 3: OSC 52 is only EMITTED when this terminal is known to
        relay it (`clipboard.osc52_trusted()` -- Windows Terminal yes, a
        plain `conhost` console host no). Overridden at the APP level
        (rather than gating each of our own call sites individually) so
        Textual's OWN internal callers go through the exact same check --
        `TextArea`/`Input`'s native cut/copy key bindings and `Screen.
        action_copy_text` all call `self.app.copy_to_clipboard(...)`
        directly, same as our own code below and in `tui/widgets/cards.py`.
        The external-tool fallback (`clip.exe` on win32, xclip/wl-copy/xsel
        on Linux, pbcopy on macOS) always ALSO runs, belt-and-suspenders,
        regardless of whether OSC 52 itself was trusted -- see tui/
        clipboard.py's own module docstring for why two mechanisms exist.

        2.0.7 copy-out fix (rolo: "silence is indistinguishable from
        failure"): `confirm=True` (the explicit copy actions) asks the
        fallback worker to report WHICH mechanism actually landed -- the
        confirmation line names it, and a total failure (no OSC 52 trust +
        no tool) becomes a visible warning naming the install hint.

        3.1.6.0 R5 (the owner on Kali: copying did nothing, silently):
        `confirm` now defaults to True, so Textual's own copy paths report
        too, and the line says exactly what landed -- "copied N characters
        via xclip", or (no tool landed) why, with the text saved to
        `<state>/clipboard.txt` -- see tui/copy_outcome.py."""
        from halo_harness.tui.clipboard import osc52_trusted
        osc52_sent = self._driver is not None and osc52_trusted()
        if osc52_sent:
            super().copy_to_clipboard(text)
        else:
            self._clipboard = text
        self.run_worker(lambda: self._clipboard_fallback_worker(text, confirm=confirm, osc52_sent=osc52_sent),
                        thread=True, name="clipboard-fallback")

    def _clipboard_fallback_worker(self, text: str, *, confirm: bool = True, osc52_sent: bool = True) -> None:
        from halo_harness.tui.copy_outcome import run_copy_fallback, timeout_for
        message, severity = run_copy_fallback(text, osc52_sent=osc52_sent)
        if confirm:
            self.call_from_thread(self.notify, message, severity=severity, timeout=timeout_for(severity))

    def perform_copy(self, text: "Optional[str]", *, label: str) -> bool:
        """W4c item 2: the ONE place every EXPLICIT copy action (`/copy`,
        `/copy code [N]`, `/copy tool`, `y`, `Y`) sends its already-cleaned
        text to the clipboard and tells the user what happened -- `copy_to_
        clipboard` above handles OSC 52 + the external-tool fallback; this
        adds the "nothing to copy yet" / "Copied <label> (N characters)"
        half of the contract (CRLF conversion, `clipboard.crlf`, is applied
        here too -- the very last step, so the reported character count
        matches what actually lands on the clipboard). Returns whether
        anything was actually copied, so a caller with its own more
        specific "nothing yet" wording (e.g. `/copy code`'s "no code
        blocks") can show that instead of a generic one.

        2.0.7 copy-out fix: the copy rides with confirm=True -- the worker
        above adds the mechanism-verified line (or the failure warning)
        on top of this one."""
        if not text:
            return False
        from halo_harness.tui.clipboard import apply_crlf_if_configured
        final_text = apply_crlf_if_configured(text)
        self.copy_to_clipboard(final_text, confirm=True)
        self.notify(f"Copied {label} ({len(final_text)} characters)", timeout=2)
        return True

    def _copy_text_for_widgets(self, widgets) -> "Optional[str]":
        """W4c item 1: every widget's own `copy_text()` (its stored
        source -- see each widget class for what that means to it), cleaned
        (`clean_copy_text`) and concatenated in the given order
        (`join_copied_texts`): `Y`'s whole current turn. A widget with no
        `copy_text` contributes nothing here; a mouse selection is read by
        `_selected_transcript_text` instead."""
        from halo_harness.tui.clipboard import clean_copy_text, join_copied_texts
        parts = []
        for widget in widgets:
            get_text = getattr(widget, "copy_text", None)
            if callable(get_text):
                parts.append(clean_copy_text(get_text()))
        return join_copied_texts(parts) or None

    def _selected_transcript_text(self) -> "Optional[str]":
        """3.6.0.6 C: the words a drag selected (`screen.selections`, Textual's
        own map of the LEAF widgets the drag touched): a whole widget copies its
        source, any partial range (rows AND columns) Textual's drawn text for it,
        in screen order -- see tui/copy_selection.py."""
        from halo_harness.tui.copy_selection import selected_text
        return selected_text(self.screen.selections, self.transcript.widgets_in_order())

    def on_text_selected(self, _event) -> None:
        """3.6.0.6 C (T2): letting go of a drag over the transcript copies the
        dragged words at once (tui/copy_selection.py)."""
        from halo_harness.tui.copy_selection import copy_on_release
        copy_on_release(self)

    def _current_turn_text(self) -> "Optional[str]":
        """W4c item 2 (`Y`): every transcript widget from the LAST
        UserMessage onward (that prompt plus everything produced for it so
        far -- the "current turn" even while still running), same
        extraction pipeline as a multi-widget selection. No UserMessage at
        all yet (a brand-new session) falls back to the whole transcript
        so far rather than copying nothing."""
        from halo_harness.tui.widgets.transcript import UserMessage
        order = self.transcript.widgets_in_order()
        start = 0
        for i in range(len(order) - 1, -1, -1):
            if isinstance(order[i], UserMessage):
                start = i
                break
        return self._copy_text_for_widgets(order[start:])

    def action_copy_turn(self) -> None:
        if not self.perform_copy(self._current_turn_text(), label="this turn"):
            self.notify("Nothing to copy yet.", severity="warning", title="Y")

    def action_copy_draft(self) -> None:
        """3.1.6.0 R5: Ctrl+Shift+C -- the whole chat-box draft (tui/draft_copy.py)."""
        from halo_harness.tui.draft_copy import copy_draft
        copy_draft(self, source="key")

    async def on_event(self, event) -> None:
        """3.1.6.0 R5: every mouse event passes the one-time Shift-drag hint
        (tui/draft_copy.py) on its way to Textual's own handling."""
        hint = getattr(self, "_shift_drag_hint", None)
        if hint is not None and not hint.shown:
            hint.observe(self, event)
        from halo_harness.tui import copy_selection
        copy_selection.observe(self, event)  # 3.6.0.6 C: a move away from the press is a drag, copied on release
        from textual import events
        if isinstance(event, (events.Key, events.Paste)) and not event.is_forwarded:
            # 3.6.0.2 P5 batch 4 (K13, K17, K19, J1 M1/M2): which widget this key reaches, decided where it arrives.
            from halo_harness.tui import card_focus
            if card_focus.before_key(self, event):
                return
        await super().on_event(event)
        if isinstance(event, events.MouseDown):
            from halo_harness.tui import box_click
            box_click.after_press(self, event)  # 3.6.0.36 point 5: the line above the box and its sign give it the keys
        if isinstance(event, (events.MouseDown, events.MouseMove, events.MouseUp)):
            from halo_harness.tui import path_click
            path_click.after_event(self, event)  # 3.6.0.36 point 4: a plain click on a full path shows its folder

    def action_interrupt_or_quit(self) -> None:
        """2.0.7 round 7c (rolo: "I need Ctrl+C for copying"). The FIRST
        Ctrl+C copies -- a selection (the chat box, any focused Input or
        TextArea, or the transcript's own drag range) if one exists, else
        the last assistant reply -- and never interrupts a running turn
        (Esc keeps that job). A SECOND press within `DOUBLE_CTRL_C_WINDOW_S`
        opens the "Quit Halo?" card; only Enter on that card quits. With
        `quit_on_double_ctrl_c: false` every press just copies. A copy of
        an explicit SELECTION never arms the window (copying the same
        selection twice is not a request to quit)."""
        from halo_harness import closing
        from halo_harness.tui.dialogs.quit_confirm import QuitConfirmScreen
        closing.trace(f"Ctrl+C key (screen {type(self.screen).__name__}, turn running: {self._turn_running})",
                      stacks=True)  # fx jb12: HALO_CLOSE_TRACE (nothing when unset)
        if isinstance(self.screen, QuitConfirmScreen):
            return  # the card owns Enter/Esc; a further Ctrl+C changes nothing
        focused = self.screen.focused
        picked = getattr(focused, "selected_text", None) if focused is not None else None
        if picked and isinstance(picked, str):
            from halo_harness.tui.copy_selection import SELECTION_LABEL
            self.copy_to_clipboard(picked, confirm=True)
            self.notify(f"Copied {SELECTION_LABEL} ({len(picked)} characters)", timeout=2)
            return
        from halo_harness.tui.copy_selection import SELECTION_LABEL
        if self.perform_copy(self._selected_transcript_text(), label=SELECTION_LABEL):
            return
        from halo_harness.theme import get_config_value
        quit_on_double = bool(get_config_value("quit_on_double_ctrl_c", True))
        now = time.monotonic()
        if quit_on_double and self._ctrl_c_deadline is not None and now < self._ctrl_c_deadline:
            self._ctrl_c_deadline = None
            self.push_screen(QuitConfirmScreen(), self._after_quit_card)
            closing.trace("quit card opened")
            return
        self._ctrl_c_deadline = now + DOUBLE_CTRL_C_WINDOW_S if quit_on_double else None
        self._copy_last_reply_for_ctrl_c()

    def _after_quit_card(self, answer: "Optional[bool]") -> None:
        from halo_harness import closing
        closing.trace(f"quit card answered: {answer}")
        self._ctrl_c_deadline = None
        if answer:
            self._begin_quit()

    def _copy_last_reply_for_ctrl_c(self) -> None:
        from halo_harness.tui.clipboard import apply_crlf_if_configured, clean_copy_text
        from halo_harness.tui.slash import _last_widget_of_type
        from halo_harness.tui.widgets.transcript import AssistantText
        widget = _last_widget_of_type(self, AssistantText)
        text = clean_copy_text(widget.copy_text()) if widget is not None else ""
        running = " (Esc interrupts the running turn)" if self._turn_running else ""
        if not text:
            self.notify("Nothing to copy" + running, severity="warning", timeout=2)
            return
        final_text = apply_crlf_if_configured(text)
        self.copy_to_clipboard(final_text, confirm=True)
        from halo_harness.tui.copy_selection import COPIED_LAST_REPLY
        self.notify(COPIED_LAST_REPLY.format(n=len(final_text)) + running, timeout=2)

    # ---- Ctrl+V: a real system-clipboard paste (W2c item 3) --------------
    #
    # Bracketed paste (the terminal's own native paste -- Ctrl+Shift+V on
    # most Linux terminals, right-click/Ctrl+V on Windows Terminal, Shift+
    # middle-click anywhere) already reaches `PromptInput._on_paste`
    # directly and is completely unchanged by this. Plain Ctrl+V itself is
    # a DIFFERENT story: `PromptInput.action_paste` posts `PasteRequested`
    # (never pastes Textual's own in-process `app.clipboard` register,
    # which nothing here ever populates from the real OS clipboard) and
    # this handler reads the REAL system clipboard off the UI thread
    # (`tui/clipboard.py`'s read-direction helper -- a subprocess call can
    # take real time) before handing the text back to the SAME widget
    # method a terminal-driven paste's own placeholder rule uses.
    def on_prompt_input_paste_requested(self, _event: PromptInput.PasteRequested) -> None:
        self.run_worker(self._paste_from_clipboard_worker, thread=True, name="clipboard-paste")

    def _paste_from_clipboard_worker(self) -> None:
        from halo_harness.tui.clipboard import read_via_external_tool
        # 2026-10-08 (rolo's live report): a multi-KB clipboard read can
        # exceed the old 3s default (cold PowerShell + a big payload),
        # which surfaced as a false "no text on the clipboard" right when
        # the user needed it most. 10s for the interactive path too.
        text = read_via_external_tool(timeout_s=10.0)
        if text:
            self.call_from_thread(self.prompt_input.paste_text, text)
            return
        # Halo 2.0.3.1: a paste that carries no TEXT at all -- try a real
        # clipboard IMAGE next, before falling back to the plain notice
        # this already showed. Over SSH (no remote clipboard reaches here
        # at all) every reader below returns nothing, same as a genuinely
        # empty clipboard -- the final notice names the two ways around
        # that (`/paste <path>`, dragging a file in).
        from halo_harness.agent.image_attach import attachments_dir_for_session
        from halo_harness.tui.clipboard_image import ImageTooLarge, read_clipboard_image
        session = getattr(self.controller, "session", None)
        dest_dir = attachments_dir_for_session(session) if session is not None else None
        try:
            image = read_clipboard_image(dest_dir=dest_dir)
        except ImageTooLarge as e:
            self.call_from_thread(self.notify, str(e), severity="error", timeout=4)
            return
        except Exception:
            image = None
        if image is not None:
            self.call_from_thread(self.prompt_input.add_image_chip, path=image.path, width=image.width,
                                   height=image.height, media_type=image.media_type)
            return
        # Both halves of the advice: text pastes are the terminal's own job
        # (the pre-2.0.3.1 notice), images come in through /paste or a drag.
        self.call_from_thread(
            self.notify,
            "No text or image on this machine's clipboard. Paste text with your terminal's shortcut "
            "(Ctrl+Shift+V) or Shift+middle-click; attach an image with /paste <path> or drag a file.",
            timeout=5,
        )

    def action_quit_on_empty(self) -> None:
        # 2.0.2 review finding 38 (discovered while fixing it): this is an
        # APP-level `priority=True` binding (see its own BINDINGS comment
        # above), which Textual checks BEFORE any screen's own priority
        # bindings -- with a MODAL dialog open (the roles editor,
        # the MCP entry form, ...), this used to fire FIRST regardless,
        # either quitting the whole app (chat prompt empty) or editing
        # the chat prompt's OWN text (deleting a character there) while
        # the user was focused on a completely different widget in the
        # dialog -- either way, the dialog's own ctrl+d binding (e.g.
        # a form's own "delete row") never ran at all. `SkipAction`
        # tells Textual "this binding declines the key," which lets the
        # SAME key fall through to the next namespace in the chain (the
        # modal screen itself) instead of being swallowed here.
        from textual.actions import SkipAction
        from textual.screen import ModalScreen
        if isinstance(self.screen, ModalScreen):
            raise SkipAction()
        if self.prompt_input.text.strip():
            self.prompt_input.action_delete_right()  # restore TextArea's own Ctrl+D (forward-delete)
        else:
            self._begin_quit()

    async def action_quit_now(self) -> None:
        self._begin_quit()

    def _begin_quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        from halo_harness import closing
        closing.trace("quit asked", stacks=True)
        self.workers.cancel_group(self, "default")  # what the old exclusive worker did
        # fx jb12: a thread of its own, never a thread worker: on Windows every Textual timer sleeps on a thread of
        # asyncio's default executor (textual/_win_sleep.py), the pool thread workers share (cpus + 4 threads: 8 on a
        # four-core CI runner). With that many timers asleep the quit waited in the pool's queue (8 s, CI: 5-30 s)
        # while Halo, a background job's bash and its sleep all ran.
        threading.Thread(target=self._quit_thread, name="halo-quit", daemon=True).start()

    def _quit_thread(self) -> None:
        try:
            self._quit_worker()
        except Exception:  # a raise while quitting still ends the app (the old worker's exit_on_error)
            logging.getLogger("bridge").exception("the quit raised")
            try:
                self.call_from_thread(self.exit, return_code=1)
            except Exception:
                pass

    def _quit_worker(self) -> None:
        quit_fn = getattr(self.controller, "quit", None)
        code = quit_fn() if callable(quit_fn) else 0
        message = self._exit_message()
        from halo_harness import closing
        closing.trace(f"app exit asked (code {code})", stacks=True)  # fx jb14: the quit's end cancelled its dump
        self.call_from_thread(self.exit, return_code=code, message=message)

    def _exit_message(self) -> Optional[str]:
        """The scrollback replay (when not fullscreen) and, last, the one
        line naming what the quit stopped (3.2.2.0 R3: "stopped: Studio
        (pid 4242), 2 background runs"), or nothing when nothing ran."""
        message = self._build_scrollback_message()
        line = getattr(self.controller, "stopped_line", "") or ""
        if line:
            try:
                self.controller.stopped_line_shown = True
            except Exception:
                pass
            message = f"{message}\n\n{line}" if message else line
        return message

    def action_force_quit(self) -> None:
        """1.0.1 hotfix 15.6: Ctrl+Q exits even when the session/transcript
        is wedged (a hang neither Ctrl+C nor a card can recover from) --
        `_quit_worker` above calls `controller.quit()` and waits on it with
        NO bound, so a genuinely hung controller (a stuck permission wait, a
        subprocess that won't die) means even double-Ctrl+C's own quit path
        never actually exits. This gives `controller.quit()` a 2s head
        start on its own daemon thread, then calls `self.exit()` regardless
        of whether it finished.

        1.0.1 fixpass finding 5: gated on its OWN `_force_quitting` flag,
        never `_quitting` -- the exact case this exists for is double-
        Ctrl+C/`/quit` having ALREADY set `_quitting` and started the
        unbounded `_quit_worker` (now hung); the old shared flag made THIS
        action a no-op in exactly that moment, the one time it's needed."""
        if self._force_quitting:
            return
        self._force_quitting = True
        # fx jb12: its own thread, never the executor Textual's Windows timers can fill (see _begin_quit)
        threading.Thread(target=self._force_quit_worker, name="halo-force-quit", daemon=True).start()

    def _force_quit_worker(self) -> None:
        import threading
        from halo_harness import closing
        from halo_harness.controller import _end_browsers
        # 3.6.0.18 L: ONE rule for the end. At the press the way out's deadline is armed, and the backstop BEFORE
        # anything here that can block: past CTRL_Q_BACKSTOP_S, if the way out has not begun (a wedged loop never
        # unmounts), it ends halo through closing.hard_exit (close(), silent there, and the exit hooks; the terminal
        # is still the app's), never a raw os._exit. Once unmount ran AND `app.run()` gave the launcher its
        # turn, tui/launch.py `bound_the_end` is the only end and the backstop does nothing. A real session still
        # inside `app.run()` then (`_held_in_run`: Textual's own ending after Unmount hangs) is ended here, as
        # 3.6.0.17's timer did.
        closing.arm_close_deadline()
        result = {"code": 0, "returned": False}

        def _backstop() -> None:
            if not closing._STATE.get("installed"):  # a real halo only, never a test's app (as `bound_the_end`)
                return
            if getattr(self, "_way_out_begun", False) and not getattr(self, "_held_in_run", False):
                return
            closing.hard_exit(result["code"] if result["returned"] else 1)
        timer = threading.Timer(CTRL_Q_BACKSTOP_S, _backstop)
        timer.daemon = True
        timer.start()
        _end_browsers()  # 3.6.0.6 W: the browser ends the orderly way (3 s at most) before any other stop
        # 1.0.1 part 2 (reviewer minor): killed HERE, unconditionally,
        # before the quit sequence below even starts -- `Controller.quit()`
        # already does this too, but only after its own worker-join
        # (up to QUIT_DEADLINE_S), which is exactly the path Ctrl+Q exists
        # to route around when it's wedged. A background Bash job (or one
        # a timed-out foreground command was moved to) must never outlive
        # the process just because the ORDINARY quit path never got there.
        try:
            self.controller.session.job_registry.kill_all()
        except Exception:
            pass
        # 3.2.2.0 R3: the registered children too (Studio, background runs,
        # schedule fires), with a short wait -- the ordinary quit may be wedged.
        try:
            from halo_harness.children_stop import stop_for_quit
            line = stop_for_quit(getattr(self.controller, "state_dir", None), timeout=1.0)
            if line:
                self.controller.stopped_line = line
        except Exception:
            pass

        def _run_quit() -> None:
            quit_fn = getattr(self.controller, "quit", None)
            try:
                result["code"] = quit_fn() if callable(quit_fn) else 0
                result["returned"] = True
            except Exception:
                import logging
                logging.getLogger("bridge").exception("controller.quit() raised during force-quit")

        t = threading.Thread(target=_run_quit, daemon=True)
        t.start()
        t.join(timeout=2.0)  # deliberately never longer -- see action_force_quit's docstring
        message = self._exit_message()
        # 3.6.0.18 L: posted, never waited for (a wedged loop never runs it; the backstop above is the end then)
        self._post_exit(return_code=result["code"], message=message)

    def _post_exit(self, **kw) -> None:
        """3.6.0.18 L: `self.exit(**kw)` posted to the app's loop from any thread WITHOUT waiting for the loop to run
        it (`call_from_thread` blocks until it has). Nothing when the loop is gone or closed: the way out is done or
        under way."""
        loop = getattr(self, "_loop", None)
        if loop is None:
            return
        try:
            loop.call_soon_threadsafe(functools.partial(self.exit, **kw))
        except RuntimeError:
            pass

    def _build_scrollback_message(self) -> Optional[str]:
        if self.tui_setting is not None and self.tui_setting != "fullscreen":
            from halo_harness.tui.widgets.input_sanitize import display_safe
            # Printed straight to the terminal after exit: tool output and
            # model text never get to drive it (review 3 item 12).
            text = "\n\n".join(display_safe(e) for e in self.transcript.plain_log)
            return text or None
        return None

    def action_show_help(self) -> None:
        from halo_harness.tui.dialogs.help import HelpDialog

        self.push_screen(HelpDialog(self.registry))

    def action_history_search(self) -> None:
        from halo_harness import history as history_mod
        from halo_harness.tui.dialogs.history_search import HistorySearchDialog

        try:
            entries = history_mod.load_merged_history(str(self.cwd))
        except OSError:
            entries = []
        display = [e.get("display", "") for e in reversed(entries) if e.get("display")]

        def _on_pick(text) -> None:
            if text:
                self.prompt_input.text = text
                self.prompt_input.move_cursor(self.prompt_input.document.end)

        self.push_screen(HistorySearchDialog(display), _on_pick)

    def action_toggle_tasks(self) -> None:
        """Halo 2.0.2 round 3 (brief C item 1): `/tasks`/Ctrl+T -- pushes
        the panel; TasksPanel's own `ctrl+t`/`escape` bindings close it
        again once it's the focused screen (see this action's own
        BINDINGS comment above), so this method only ever needs to handle
        "open a new one". `read_task_board` is an optional Controller
        method (a bare/legacy stand-in may not have it)."""
        from halo_harness.tui.dialogs.tasks import TasksPanel
        list_tasks = getattr(self.controller, "list_agent_tasks", None) or (lambda: [])
        read_board = getattr(self.controller, "read_task_board", None)
        self.push_screen(TasksPanel(list_agent_tasks=list_tasks, read_task_board=read_board))

    def apply_theme(self, name: str) -> None:
        self.theme_name = name
        self.refresh_css(animate=False)
