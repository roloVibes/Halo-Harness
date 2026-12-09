"""halo_harness.events -- the authoritative event/command contract between the
agent loop (halo_harness.agent.loop.Session) and any UI. Print mode (H0) reads
these directly; the Textual TUI (U2+) will too. This module is pure data --
zero dependencies on the rest of the package -- so every layer can import it
without risking a cycle.

See the plan's D3 ("Message + event model") and D-Contract ("core <-> UI
reconciliation", which is authoritative where it adds to D3 -- the `status`
shape, `replay`, `notification`, and `parent_tool_use_id` on subagent events
all come from there). H0's own loop (no tools yet) only ever emits a subset
of these kinds (user_message, message_start, text_delta, thinking_delta,
message_end, status, error, turn_done) -- the rest of the vocabulary exists
now so H1+ milestones can start emitting them without changing this module's
contract shape.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field
from typing import Optional

# ---- kind vocabularies -----------------------------------------------------

EVENT_KINDS = frozenset({
    "user_message", "message_start", "text_delta", "thinking_delta",
    "tool_use_start", "tool_use_ready", "tool_progress", "tool_result",
    "permission_request", "question", "plan_review", "todos", "status",
    "message_end", "error", "turn_done", "subagent_start", "subagent_end",
    # Halo 2.0.2 round 3 (brief C): a `count`/`batch` Agent-tool fan-out
    # job minted its agent_id/task_id and is waiting for a concurrency-pool
    # slot to free -- fired once per job, in spawn order, BEFORE any of
    # them actually starts (so the tasks panel can list every one
    # immediately instead of only learning about a job once a worker
    # finally picks it up); the job's own ordinary `subagent_start` follows
    # later, once it actually begins.
    "subagent_queued",
    # Halo 2.0.2 round C (the owner's own background-streaming report):
    # a BACKGROUND sub-agent's own phase/tool-call signal, forwarded live
    # by agent/subagent.py's `_bg_run` so its `SubAgentCard` keeps ticking
    # with a real phase word instead of sitting on "thinking" (the
    # constructor default) until `subagent_end`. Deliberately its OWN
    # narrow kind rather than re-forwarding the raw `phase`/`tool_use_
    # ready` events a FOREGROUND child's events already are (H5c finding
    # 8) -- those also drive the full transcript phase-line/tool-card
    # widgets (tui/dispatch.py), which need a matching `message_end`/
    # `turn_done` to ever close; a background run deliberately never
    # forwards ITS internal step boundaries live (see _bg_run's own
    # docstring: "not making a background task's whole output stream
    # suddenly live"), so those widgets would dangle, half-finished,
    # forever. This kind only ever touches that one child's own card.
    "subagent_progress",
    "replay", "notification", "steer_queued", "steer_applied",
    "compaction",  # H5 scope B
    "phase", "steer_restart",  # Halo 2.0.1 W2a (liveness-tips-brief Part A6/GLM-brief item 3)
    # Halo 2.0.5 round 4: the Governor's throttle/recover/waiting telemetry,
    # forwarded from providers/http.py's choke point through the session's
    # event sink (tui/dispatch.py renders the status bar's gov segment from
    # it). Found by the 2.0.6 soak: the kind was emitted and dispatched but
    # never added HERE, so the FIRST real TUI run where the Governor paced a
    # 429 crashed the turn with "unknown event kind: 'governor'" -- every
    # earlier test drove the Governor headless (no sink: the forwarding is
    # skipped) or with the governor off, so the TUI+sink path never fired.
    "governor",
    # 2.0.5 round 4's OTHER governor telemetry kind, missed by the same
    # registry the first one was (external review finding 1, 2026-10-08:
    # emitted and dispatched but never registered, so the first real TUI
    # run where the Governor cannot persist shared state dies with
    # "unknown event kind" -- every health test drives it with no sink,
    # which skips the validation entirely).
    "governor_state_unpersisted",
    "system_note",  # Halo 2.0.1 W5b: an async, out-of-band transcript line (e.g.
                     # background connector discovery finishing) -- pushed straight
                     # onto Controller.events from whatever thread noticed, never
                     # tied to an active turn's own generator.
    # Halo 2.0.7 round 0b: a pending background job / sub-agent completion
    # notice, delivered at the START of the next turn as a system-framed
    # status block (see `status_notice` below) -- replacing the old
    # user_message delivery that impersonated the user. The TUI renders it
    # as a transcript note; print mode ignores it (the companion
    # `notification` toast was always its own print surface).
    "status_notice",
    # Halo 2.0.2 round D: a card held for a human decision (accept / edit
    # / stop) -- a team escalation asks one (agent/loop.py), rendered by
    # the TUI's own `ApprovalCard` (tui/widgets/cards.py) through the SAME
    # PendingDock queue a `permission_request`/`question`/`plan_review`
    # card already uses. data: {id, position, text, is_error}.
    "approval_request",
    # Halo 2.0.9 round 4: the Signal bridge attached to / detached from THIS
    # session (a `note` on the control socket). data: {count, peers, peer,
    # attached}; the status bar's `remote` chip follows `count`.
    "remote_attached",
    # Halo 3.0.3.0 (the Orchestra): a run's state changes, claims, merges,
    # gate verdicts and report, published by orchestra/events.py's `emit`
    # with the run log's own entry as data: {ts, elapsed_s, lane, kind,
    # text, data, run}. A UI with no handler for them simply ignores them.
    "orchestra_state", "orchestra_claim", "orchestra_merge", "orchestra_gate", "orchestra_report",
    # (Halo 3.0.4.0 R5's `media_render`, a ComfyUI render into a design
    # project, is the design pack's `pack_live` frame of kind `render` since
    # 3.3.13.0 R2.)
    # Halo 3.2.2.0 R4: the line a finished turn ends with (`◼ done · 42 s ·
    # 3 tools · $0.012`, `◼ waiting on you: <what>`, `◼ stopped: <why>`)
    # and the loop's own `↳` notes (a nudge, a silent call resent). data:
    # {state: done|waiting|stopped|nudged|resend, text, reason, ...}
    # (agent/turn_marker.py builds them; the TUI and Studio's Session feed
    # show `text`).
    "turn_marker",
    # Halo 3.3.9.0 R2: the voice loop's state (voice/loop.py): {state: on|off|listening|partial|heard|interrupted|
    # speaking|idle|card|note, text?, mode?, steer?, row?}; the TUI draws it (tui/voice_view.py), others ignore it.
    "voice",
    # 3.6.0.2 P6: an ask answered, from either side -- data: {request_id, kind, label, where: terminal|studio|remote}
    # (`answered` below); the terminal closes its card for an answer that did not come from it.
    "ask_answered",
})
# Halo 3.3.10.0 R2: no new kind -- a `tool_use_ready` / `tool_result` a pack's policy answered carries this field,
# {"line": "policy: deny -- fence: outside the project", "verdicts": [{at, pack, policy, verdict, reason, rule, ms,
# winner, error?, sha256?}]} (agent/policy_gate.py); a call no policy was asked about carries none.
TOOL_POLICY_FIELD = "policy"

COMMAND_KINDS = frozenset({
    "user_input", "interrupt", "set_mode", "set_model", "slash", "permission_reply",
    "question_reply", "plan_reply", "steer", "run_compact", "run_clear",
    # 3.0.2.0: /resume and Ctrl+P switch the session log on the worker
    # thread, between turns (agent/session_switch.py).
    "run_resume",
    "run_rewind",  # 3.6.0.37 P12a: /rewind turn N takes the conversation back, between turns
    # Halo 2.0.2 round D: safety-net counterpart to "approval_request", mirroring "permission_reply" (agent/loop.py's
    # `approval_reply` branch). 3.4.1.3 `bg_pickup`: background work finished while idle (agent/bg_pickup.py).
    "approval_reply", "bg_pickup",
    # 3.6.0.6 P: a crew workflow run by name between turns, no model asked (crew/flow_run.py; Studio's Run it).
    "run_workflow",
})

_ids = itertools.count(1)


def next_id(prefix: str) -> str:
    """A small monotonic id generator for request_id-shaped fields
    (permission_request, question, ...) -- not cryptographic, just unique
    within one process."""
    return f"{prefix}_{next(_ids)}"


@dataclass
class Event:
    """One item in the agent loop's outbound event stream. `data` holds the
    kind-specific payload as a plain dict (documented per-kind below); `turn`
    is the 1-based turn counter within the session, `agent_id` is None for
    the main session and a sub-agent's id when this event was produced by a
    (future) sub-agent run, and `ts` is a `time.time()` timestamp set at
    construction unless the caller supplies one (useful for replay/tests)."""
    kind: str
    data: dict = field(default_factory=dict)
    turn: int = 0
    agent_id: Optional[str] = None
    ts: float = field(default_factory=time.time)
    # 3.6.0.37 P1: in-process only, for `/rewind`'s recorder (`halo_harness/shadow_record.py`): on a Write/Edit/
    # NotebookEdit `tool_result`, `{"before": {path: bytes | None | shadow.NOT_KEPT}}` read just before the call.
    # Never in `data`, so no frame, log line or stream-json output carries a file's content from before an edit.
    shadow: Optional[dict] = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.kind not in EVENT_KINDS:
            raise ValueError(f"unknown event kind: {self.kind!r} (expected one of {sorted(EVENT_KINDS)})")


@dataclass
class Command:
    """One item in the UI-to-loop command stream (Session.commands queue).
    `data` holds the kind-specific payload, documented per-kind below."""
    kind: str
    data: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in COMMAND_KINDS:
            raise ValueError(f"unknown command kind: {self.kind!r} (expected one of {sorted(COMMAND_KINDS)})")


# ---- Event factory helpers --------------------------------------------------
# Thin constructors so agent/loop.py (and tests) don't hand-build `data`
# dicts inline everywhere; each documents its own payload shape. Kinds H1+
# will need (tool_use_start, permission_request, plan_review, ...) are left
# for the milestone that actually emits them to add alongside its own code,
# rather than guessing their exact payload shape here ahead of the tools
# that produce it.

def user_message(text: str, *, turn: int = 0, images: Optional[list] = None) -> Event:
    """data: {text, images}"""
    return Event("user_message", {"text": text, "images": images or []}, turn=turn)


def message_start(*, turn: int = 0, model: Optional[str] = None) -> Event:
    """data: {model}"""
    return Event("message_start", {"model": model}, turn=turn)


def text_delta(text: str, *, index: int = 0, turn: int = 0) -> Event:
    """data: {index, text}"""
    return Event("text_delta", {"index": index, "text": text}, turn=turn)


def thinking_delta(text: str, *, index: int = 0, turn: int = 0) -> Event:
    """data: {index, text}"""
    return Event("thinking_delta", {"index": index, "text": text}, turn=turn)


def message_end(*, turn: int = 0, stop_reason: Optional[str] = None, usage: Optional[dict] = None,
                 cost_usd: Optional[float] = None, context_pct: Optional[float] = None,
                 context_tokens: Optional[int] = None, context_limit: Optional[int] = None,
                 total_input_tokens: Optional[int] = None, total_output_tokens: Optional[int] = None,
                 saved_usd: Optional[float] = None, cost_complete: Optional[bool] = None,
                 cost_unknown: Optional[list] = None) -> Event:
    """data: {stop_reason, usage, cost_usd, context_pct, context_tokens,
    context_limit, total_input_tokens, total_output_tokens, saved_usd}. The
    four token/context fields (1.0.1 hotfix 14) are the RAW numbers
    `context_pct` was already derived from, plus the session's running
    token totals -- added so a consumer (the TUI status bar) can render
    `"ctx 12k/1M 1%"`/`"in 12k out 3k"` without re-deriving anything itself;
    `context_pct` is kept for any existing consumer that only ever wanted
    the percentage. `saved_usd` (Halo 2.0.3 round 5e) is `CostMeter.
    saved_usd`'s running total -- None on every turn that isn't ol:/
    hf:local/hf:mlx (the status bar's own `apply_status` only overwrites
    its reading when this is NOT None, so a later cloud-model turn in the
    same session never blanks out an earlier real saved-$ figure).
    `cost_complete` / `cost_unknown` (3.3.3.1, `CostMeter.cost_fields()`):
    whether every part of `cost_usd` was priced, and the model refs that
    answered with no price; the keys ride along only when the producer
    passes them."""
    payload = {
        "stop_reason": stop_reason, "usage": usage or {}, "cost_usd": cost_usd, "context_pct": context_pct,
        "context_tokens": context_tokens, "context_limit": context_limit,
        "total_input_tokens": total_input_tokens, "total_output_tokens": total_output_tokens,
        "saved_usd": saved_usd,
    }
    _put_cost_parts(payload, cost_complete, cost_unknown)
    return Event("message_end", payload, turn=turn)


def _put_cost_parts(payload: dict, cost_complete, cost_unknown) -> None:
    if cost_complete is not None:
        payload["cost_complete"] = bool(cost_complete)
    if cost_unknown is not None:
        payload["cost_unknown"] = [str(m) for m in cost_unknown]


# C-2 finding 10: a private sentinel (never `None`) so `status()` below can
# tell "the caller never mentioned ollama_tokens_per_second at all" apart
# from "the caller explicitly passed None" -- the first means "leave the
# key out entirely" (every plain `events.status(phase=..., model=...)` call
# elsewhere in agent/loop.py, none of which know or care about throughput),
# the second means "clear whatever reading was there" (`Session.status_
# event`'s own deliberate "switched away from ollama" case). `None` itself
# stays the ordinary, unremarkable default for every OTHER parameter here.
_OLLAMA_THROUGHPUT_UNSET = object()


def status(*, phase: str, model: Optional[str] = None, context_tokens: Optional[int] = None,
            context_limit: Optional[int] = None, cost_usd: Optional[float] = None, turn: int = 0,
            permission_mode: Optional[str] = None, mcp: Optional[dict] = None,
            session_id: Optional[str] = None, total_input_tokens: Optional[int] = None,
            total_output_tokens: Optional[int] = None, effort: Optional[str] = None,
            ollama_tokens_per_second: object = _OLLAMA_THROUGHPUT_UNSET,
            ollama_prefill_seconds: Optional[float] = None,
            ollama_offloaded: Optional[bool] = None, saved_usd: Optional[float] = None,
            cost_complete: Optional[bool] = None, cost_unknown: Optional[list] = None,
            ollama_warming: Optional[bool] = None, composition: Optional[dict] = None) -> Event:
    """data: {phase, model, context_tokens, context_limit, cost_usd, turn,
    permission_mode, mcp: {connected, total}, session_id, total_input_tokens,
    total_output_tokens, effort, saved_usd[, ollama_tokens_per_second,
    ollama_prefill_seconds, ollama_offloaded]}. Emitted at session start,
    after every message_end, and on a mode/model change (D-Contract). The
    two token-total fields (1.0.1 hotfix 14) are the session's running
    input/output token counts, for a consumer (the status bar) to show
    `"in 12k out 3k"` when `cost_usd` is None (no price known for this
    model). `effort` (1.0.1 hotfix 20.3) is the session's current
    reasoning-effort level (`Session.effort`, already clamped to this
    route's own accepted set -- see providers/profiles.py's `clamp_effort`),
    for the status bar's own short tag next to the mode glyph; None for a
    model with no adjustable effort at all. `saved_usd` (round 5e, C-2
    finding 9) is `CostMeter.saved_usd`'s running total, same "None means
    nothing to show yet, never overwrites a real reading" contract
    `message_end`'s own `saved_usd` already follows.

    C-2 finding 10: the three `ollama_*` keys ride along ONLY when the
    PRODUCER actually passes `ollama_tokens_per_second` (the same
    "presence means a reading" rule the `mcp` key below already follows,
    commit ec9a282) -- `Session.status_event` is the only caller that ever
    does, from `Session._last_ollama_throughput`/`_last_ollama_offloaded`,
    always explicitly (a real reading, or an explicit `None` the moment
    the route switches away from `ollama`, deliberately CLEARING a stale
    one). Every OTHER `events.status(...)` call site in this codebase never
    mentions them at all, so the key is simply absent -- before this fix
    the three were always defaulted to None and included unconditionally,
    so every one of THOSE plain calls (every ordinary turn-start/turn-end
    status) wiped the status bar's throughput segment back to blank."""
    payload = {
        "phase": phase, "model": model, "context_tokens": context_tokens, "context_limit": context_limit,
        "cost_usd": cost_usd, "turn": turn, "permission_mode": permission_mode, "session_id": session_id,
        "total_input_tokens": total_input_tokens, "total_output_tokens": total_output_tokens, "effort": effort,
        "saved_usd": saved_usd,
    }
    # The MCP count rides along ONLY when the producer knows it. The old
    # default of {"connected": 0, "total": 0} meant every idle status event
    # emitted without a count (several per turn) reset the status bar to
    # "MCP 0/0" mid-session; a status bar keeps its last known count when
    # the key is absent.
    if mcp is not None:
        payload["mcp"] = mcp
    if ollama_tokens_per_second is not _OLLAMA_THROUGHPUT_UNSET:
        payload["ollama_tokens_per_second"] = ollama_tokens_per_second
        payload["ollama_prefill_seconds"] = ollama_prefill_seconds
        payload["ollama_offloaded"] = ollama_offloaded
        payload["ollama_warming"] = bool(ollama_warming)  # 3.3.5.0 R4: the first call after a load
    if composition is not None:  # 3.3.5.0 R4: the last request's parts (agent/prompt_composition.ledger_fields)
        payload["composition"] = composition
    _put_cost_parts(payload, cost_complete, cost_unknown)
    return Event("status", payload, turn=turn)


def error(message: str, *, turn: int = 0, err_type: str = "error", retryable: bool = False,
          category: Optional[str] = None) -> Event:
    """data: {message, err_type, retryable, category}. `category` (H2 must-do
    3: providers.hooks.overflow_classifier) is the dsh-style taxonomy
    bucket (AUTH/RATE_LIMIT/CONTEXT_WINDOW_EXCEEDED/PROVIDER_FAILURE/
    MALFORMED_RESPONSE/EMPTY_RESPONSE) for a caller that wants to react by
    KIND of failure rather than parsing `err_type`'s per-source wire
    string; None when the caller didn't classify (e.g. a harness-internal
    error like tool_catalog_too_large that was never a wire error)."""
    return Event("error", {"message": message, "err_type": err_type, "retryable": retryable,
                            "category": category}, turn=turn)


def turn_done(*, turn: int = 0, reason: str = "end_turn") -> Event:
    """data: {reason} -- reason is one of "end_turn"|"max_turns"|"interrupted"|"error"."""
    return Event("turn_done", {"reason": reason}, turn=turn)


def turn_marker(state: str, text: str, *, turn: int = 0, **extra) -> Event:
    """data: {state, text, **extra}. Halo 3.2.2.0 R4: `state` is "done",
    "waiting" or "stopped" for the line a turn ends with (or, "waiting", a
    card the turn now waits on), "nudged"/"resend" for the loop's `↳` notes,
    "background" (3.4.1.3, agent/bg_pickup.py) for background work that finished while idle. `text`: the line."""
    return Event("turn_marker", {"state": state, "text": text, **extra}, turn=turn)


def governor_state_unpersisted(reason: str) -> Event:
    """data: {reason}. Halo 2.0.5 round 4: the Governor cannot persist its
    shared state (disk unwritable / lock contended past its timeout) --
    rate limiting falls back to IN-PROCESS only, which is not shared
    across sessions. Emitted once per session when it first happens, so
    the transcript says why limits suddenly look generous."""
    return Event("governor_state_unpersisted", {"reason": reason})


def notification(text: str, *, level: str = "info") -> Event:
    """data: {level, text}"""
    return Event("notification", {"level": level, "text": text})


def remote_attached(count: int, peers: "list | None" = None, *, peer: str = "", attached: bool = True) -> Event:
    """data: {count, peers, peer, attached} -- how many phones are attached
    to this session now (Halo 2.0.9 round 4), and which one just changed."""
    return Event("remote_attached", {"count": int(count), "peers": list(peers or []), "peer": peer,
                                     "attached": bool(attached)})


def system_note(text: str) -> Event:
    """data: {text}. A plain transcript line with no turn/model context --
    unlike `notification` (a toast, `app.notify`), this renders as a real
    line in the scrolling transcript (`Transcript.add_note`), and unlike
    `user_message` it is never logged/sent to the model: purely informing
    whoever is watching the TUI that something happened in the background
    (Halo 2.0.1 W5b: "N claude.ai connectors available" once discovery
    finishes). Safe to push from ANY thread via `Controller.events.put(...)`
    at any time, including while no turn is active -- the 30 Hz drain loop
    (`tui/app.py::_drain`) is unconditional."""
    return Event("system_note", {"text": text})


def status_notice(text: str, *, framed: Optional[str] = None, turn: int = 0) -> Event:
    """data: {text, framed}. Halo 2.0.7 round 0b: a background job /
    sub-agent completion notice delivered at the START of the next turn --
    `text` is the notice's own plain text (unchanged from the pre-0b
    contract: full output, no preview wrapping), `framed` the same text
    wrapped in the model-facing `<status-notices>` block that says these
    are automated status lines, NOT words from the human ("answer the
    human first, fold these in only where relevant"). Replaces the old
    `user_message` delivery, which impersonated the user: the model read a
    status blob interleaved with the owner's actual question and answered
    the status first. The TUI renders this as a transcript note (never a
    user bubble); print mode ignores the event exactly
    as it ignored the old one (the companion `notification` toast is the
    print-mode surface, unchanged)."""
    return Event("status_notice", {"text": text, "framed": framed if framed is not None else text}, turn=turn)


def compaction(*, phase: str, trigger: str = "auto", turn: int = 0, tokens_before: Optional[int] = None,
               tokens_after: Optional[int] = None, headings_missing: Optional[list] = None,
               reason: Optional[str] = None, summary: Optional[str] = None) -> Event:
    """data: {phase, trigger, tokens_before, tokens_after, headings_missing,
    reason, summary} (H5 scope B) -- `phase` is "start"|"retry"|"done"|
    "failed"|"skipped"; `trigger` is "manual"|"auto"|"overflow" (mirrors
    the `compacted` log node's own field and the PreCompact hook's
    `trigger`). Emitted by `Session._run_compaction` so a UI can show a
    "Compacting..." indicator and, on "done", how much room was freed.
    finding 4: `phase="failed"` (with a human-readable `reason`) means
    compaction was ATTEMPTED and gave up WITHOUT writing a `compacted`
    log node -- the history is unchanged. H5b finding 3: `phase="skipped"`
    (also a human-readable `reason`, also no log node written) means
    compaction was deliberately NOT attempted at all (the back-to-back
    auto-compaction guard) -- distinct from "failed" so a UI never
    renders a deliberate skip as an error. `summary`: an optional short
    summary text for a `phase="done"` compaction -- None (never shown)
    when the producer has none."""
    return Event("compaction", {
        "phase": phase, "trigger": trigger, "tokens_before": tokens_before,
        "tokens_after": tokens_after, "headings_missing": headings_missing or [], "reason": reason,
        "summary": summary,
    }, turn=turn)


def replay(messages: list, *, switched: bool = False) -> Event:
    """data: {messages} -- used by --resume to hand a UI the prior transcript.
    `switched` (data key, only when True): a LIVE /resume or Ctrl+P switch,
    so the UI replaces the transcript it shows instead of appending to it."""
    return Event("replay", {"messages": messages, **({"switched": True} if switched else {})})


def steer_queued(text: str, *, turn: int = 0) -> Event:
    """data: {text} -- scope 0(c): a steer was accepted (Controller.submit
    routed it to Session.steer because the session was busy) and is
    waiting for the next safe point (a chunk boundary mid-stream, or
    right after the current tool dispatch finishes) to actually apply."""
    return Event("steer_queued", {"text": text}, turn=turn)


def steer_applied(text: str, *, turn: int = 0) -> Event:
    """data: {text} -- the queued steer text was just appended as a
    user-role message and the loop is continuing with it."""
    return Event("steer_applied", {"text": text}, turn=turn)


# ---- 3.6.0.2 P5/P6 ("one prompt"): an ask answered, from either side -----------
# `ask_label` is the ONE table of the words an answer is named by (Studio's promptWords.ts copies it word for
# word); `answered` is the one function both sides call once their claim on the waiting slot won (P73): the
# terminal's card path with where "terminal", the control socket's answer with where from the request's via.
ANSWERED_WORDS = {"studio": "Answered in Studio: ", "remote": "Answered remotely: "}
_PERMISSION_LABELS = {"once": "Allow", "session": "Allow for this session", "always": "Allow always",
                      "ask": "Allow once, always ask"}


def ask_label(kind: str, fields: dict) -> str:
    """How an answer reads: permission `Allow` / `Allow for this session` / `Allow always` / `Allow once, always ask`
    (3.6.0.37 P14, the terminal card's `5`) / `Deny` / `Deny: <words>`;
    question the chosen option or typed answer (several joined by `; `); plan `Approve the plan` / `Keep planning`
    / `Keep planning: <words>`; approval `Accept` / `Edit, re-run` / `Edit, re-run: <words>` / `Stop`. Typed words
    are kept whole."""
    f = fields if isinstance(fields, dict) else {}

    def _with(base: str, words) -> str:
        words = str(words or "").strip()
        return f"{base}: {words}" if words else base
    if kind == "permission":
        if f.get("action") == "allow":
            return _PERMISSION_LABELS.get(f.get("scope") or "once", "Allow")
        return _with("Deny", f.get("message"))
    if kind == "question":
        answer = f.get("answer")
        if isinstance(answer, dict):
            answer = list(answer.values())
        if isinstance(answer, (list, tuple)):
            return "; ".join(str(a) for a in answer)
        return "" if answer is None else str(answer)
    if kind == "plan":
        return "Approve the plan" if f.get("approved") else _with("Keep planning", f.get("feedback"))
    action = str(f.get("action") or "")
    if action == "edit":
        return _with("Edit, re-run", f.get("instruction"))
    return {"accept": "Accept", "stop": "Stop"}.get(action, action[:1].upper() + action[1:])


def where_of(via) -> str:
    """An answer's `where`: `studio` when the request's via is Studio (any case), else `remote`."""
    return "studio" if str(via or "").strip().lower() == "studio" else "remote"


def answered_line(where: str, label: str) -> str:
    """The terminal's one muted line for an ask answered over the socket (its card's marker, rewritten)."""
    return ANSWERED_WORDS.get(where, ANSWERED_WORDS["remote"]) + label


def ask_answered(request_id: str, kind: str, label: str, where: str) -> Event:
    """data: {request_id, kind, label, where: terminal|studio|remote} -- one per answered ask (P6)."""
    return Event("ask_answered", {"request_id": str(request_id or ""), "kind": kind, "label": label, "where": where})


def answered(put, request_id, kind: str, fields: dict, where: str) -> Event:
    """P6: build the one `ask_answered` event and hand it to `put` (the session's event sink); only ever called
    after the claim on the slot returned True."""
    ev = ask_answered(request_id, kind, ask_label(kind, fields), where)
    if callable(put):
        try:
            put(ev)
        except Exception:
            pass
    return ev


# ---- Halo 2.0.1 W2a: phase events + steer_restart ---------------------
# HALO-2.0.1-liveness-tips-brief.md Part A1 names the live transcript line
# W2b renders from these; this module only defines the CONTRACT (when each
# fires, what it carries) -- agent/loop.py emits them, the UI (W2b) is the
# only thing that renders them. "Stall notices are computed in the UI from
# timestamps; no loop timer needed" (W2-plan item 6) -- this module and
# agent/loop.py never run a timer of their own for this.

PHASE_STATES = frozenset({"request_sent", "headers", "first_token", "waiting_for_model"})
PHASE_TOKEN_KINDS = frozenset({"reasoning", "text", "tool"})


def phase(*, state: str, turn: int = 0, model: Optional[str] = None, ttfb_ms: Optional[float] = None,
          kind: Optional[str] = None) -> Event:
    """data: {state, model, ttfb_ms, kind}. One per model-call transition,
    emitted by `agent/loop.py::Session._step` (and `_turn_body` for the
    last one), in this order per call:

      * `state="request_sent"` -- the request is about to go out; `model`
        is the model label the UI shows ("sending request to <model>...").
      * `state="headers"` -- the FIRST event of ANY kind arrived from the
        upstream generator (`message_start`, for both dialects -- see
        `_step`'s own comment on why that's effectively "response headers
        arrived" for the chat-dialect synthesized `message_start` too);
        `ttfb_ms` is the elapsed time since the request was sent.
      * `state="first_token", kind=...` -- the FIRST streamed content of
        ANY kind arrived: "reasoning" (a native `thinking` block opened, or
        -- for a chat-dialect route that never streams reasoning
        incrementally, e.g. Databricks GLM -- reasoning was found only once
        the stream finished), "text", or "tool". Fires exactly once per
        call, naming whichever kind got there first.
      * `state="waiting_for_model"` -- tool results were just dispatched
        back and the NEXT model call hasn't been sent yet (emitted by
        `_turn_body`, between steps of a multi-step tool-calling turn).

    A call with no streamed content at all (an immediate empty/error reply)
    may emit `request_sent`/`headers` with no `first_token` -- a UI must not
    assume all four always appear for every call."""
    return Event("phase", {"state": state, "model": model, "ttfb_ms": ttfb_ms, "kind": kind}, turn=turn)


def subagent_progress(*, phase_word: Optional[str] = None, tool_call: bool = False, turn: int = 0) -> Event:
    """data: {phase_word, tool_call} -- the caller (agent/subagent.py's
    `_bg_run`) sets `.agent_id` afterward, same convention as subagent_
    start/subagent_end. `phase_word` is one of the words `tui/dispatch.
    py`'s own `_phase_word_for` already produces for the main status bar
    (thinking/writing/tool/waiting) -- None means "no word change, this
    is just a tool-call tick" (see `tool_call`). See EVENT_KINDS' own
    comment on `subagent_progress` for why this is a separate, narrower
    kind rather than the raw `phase`/`tool_use_ready` events."""
    return Event("subagent_progress", {"phase_word": phase_word, "tool_call": tool_call}, turn=turn)


def steer_restart(text: str, *, turn: int = 0) -> Event:
    """data: {text} -- GLM-brief.md item 3 / W2-plan item 2: a steer
    arrived while the in-flight model call had not produced any content
    yet (no chunk since the request was sent, config `steer.
    restart_when_silent`, default True) -- the call was aborted and is
    being resent with `text` appended, so no content is lost. W2b renders
    `↳ steering (restarting the model call)`; headless `--verbose` prints
    one line. Emitted once per restarted call, after the queued steer(s)
    were applied as a user-role message (the standard `steer_queued`/
    `steer_applied` pair fires too, exactly as an ordinary mid-stream
    steer's does) and before the retried request is built."""
    return Event("steer_restart", {"text": text}, turn=turn)
