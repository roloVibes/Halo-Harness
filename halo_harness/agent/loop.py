"""halo_harness.agent.loop -- the agent loop (H1 rewrite, scope E-H; H2
must-do 3-6 + findings 1-16 layered on top).

Every model request is DERIVED from the append-only SessionLog
(agent/log.py + agent/derive.py) -- `self.messages` (H0's ad-hoc
in-memory list) is gone. Real tool dispatch (tools/registry.py), the loop
breaker (rule 8), serialize-time invariants on interrupt/error
(agent/invariants.py), canonical Anthropic block accumulation (accumulate
`partial_json`, decode once at content_block_stop -- finding 12), and
per-profile reasoning replay via providers/request.py + providers/hooks.py.

H2: `_derive_and_build` derives tools from the logged FROZEN catalog
(finding 4), `_step` hashes the EXACT body sent (finding 4), catches
`ToolCatalogTooLarge` (must-do 4), retries on a real 1-2-4-8-16s/max-5
ladder with an abort-aware wait (finding 7), retries one empty completion
before failing (finding 7), treats `length_with_minimal_output` as a
provider failure (finding 3), and passes `Session.abort` into
`stream_completion` so a future interrupt source can cut phase 2 (and,
via `providers/stream.py`'s connect-time watcher, phase 1) short
(must-do 5). `_turn_body` counts MODEL CALLS (not `turn()` calls) against
`--max-turns` (finding 9) and gives a length-truncated/malformed tool call
its own `is_error` result instead of silently ending the turn
(finding 3).
"""

from __future__ import annotations

import base64
import binascii
import dataclasses
import json
import logging
import os
import queue
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterator, Optional

from halo_harness import events
from halo_harness.config.paths import env_compat
from halo_harness.agent.planmode import PLAN_MODE_NOTE, ensure_plan_file, write_plan
from halo_harness.agent.jobs import JobRegistry
from halo_harness.agent import agent_inbox as _inbox_gate
from halo_harness.agent import agent_hooks as _agent_tree
from halo_harness.agent import mode_notice as _mode_notice
from halo_harness.crew import map_facts as _map_facts  # 3.6.0.2 R38: the facts note
from halo_harness.crew import kinds_note as _kinds_note  # 3.6.0.15 U5: N1/N2, an agent added or taken back
from halo_harness.agent import scoped_rules as _scoped_rules  # 3.6.0.37 P2: a rule with `paths:` at its first touch
from halo_harness.agent import turn_marker as _turn_marker
from halo_harness.agent import bg_pickup as _bg_pickup  # 3.4.1.3: finished background work while idle
from halo_harness.agent import policy_gate as _policy_gate  # 3.3.10.0 R2: a pack's verdict on each tool call
from halo_harness.agent import error_class_line as _error_class_line  # 3.6.0.37 P13
from halo_harness.agent import helper_clock as _helper_clock  # 3.6.0.37 P6: a wait for the person stops a helper's clock
from halo_harness.remote import receipt_seams as _receipt_seams  # 3.3.11.0 R1: the receipts ladder's read mark
from halo_harness.agent.subagent import AgentRuntime
from halo_harness.agent.compact import (
    CHARS_PER_TOKEN, build_files_read_snapshot, build_summary_instruction, resolve_knobs, select_verbatim_tail,
    should_compact, tail_retention_tokens, validate_summary, wrap_compacted_summary,
)
from halo_harness.agent.compact import opencode_usable as _opencode_usable
from halo_harness.agent.derive import content_hash_from_oai_body, derive_request
from halo_harness.agent.invariants import repair_truncated_text, synthesize_missing_results, validate_tool_use
from halo_harness.agent.log import SessionLog
from halo_harness.agent.prune import PRUNE_PROTECT_TOKENS, PRUNE_REBALANCE_CHUNK_TOKENS, compute_stub_candidates, prune_messages
from halo_harness.agent.repair import build_tool_meta, repair_assistant_turn
from halo_harness.hooks import HookRunner
from halo_harness.model import (
    CostMeter, ModelProfile, ModelRef, is_local_model_ref, parse_model_ref, resolve_model_profile,
)
from halo_harness.permissions import Decision, PermissionEngine
from halo_harness.providers.errors import (
    CONTEXT_WINDOW_EXCEEDED, MAX_RETRIES, PROMPT_TRIMMED, is_effort_rejected_message, max_retries_for,
    is_effort_with_tools_rejected_message,
    is_reasoning_replay_bug, is_retryable_message, is_tools_rejected_message, retry_delay_ms,
)
from halo_harness.providers.http import is_connect_failure_message, is_offline_refusal_message
from halo_harness.providers.hooks import (
    classify_length_tool_call, is_retryable_empty_completion, leak_parser,
    max_tokens_budget, overflow_classifier, record_databricks_output_tokens,
)
from halo_harness.providers.config import tool_child_env
from halo_harness.providers.profiles import ProviderProfile, resolve_profile
from halo_harness.providers.request import (
    ToolCatalogTooLarge, ToolsNotSupported, build_anthropic_request_body, build_request_body,
)
from halo_harness.providers.routing import InvalidModelError, Route
from halo_harness.providers.stream import (
    CompletionRequest, ContextOverflow, ProviderCreds, ProviderNotConfigured,
    UpstreamError, stream_anthropic_completion, stream_completion, stream_ollama_completion,
    stream_openai_responses_completion,
)
from halo_harness.providers.ollama import (
    get_catalog, lookup_remembered_ollama_retry_num_ctx, ollama_overflow_retry_ceiling, resolve_ollama_host,
    resolve_num_ctx_and_source, trained_context_for,
)
from halo_harness.providers.ollama_request import build_ollama_request_body
from halo_harness.providers.effort_on import think_choice_for as _think_choice_for
from halo_harness.providers.responses_request import build_openai_responses_body
from halo_harness.tools.base import ToolContext, ToolResult
from halo_harness.tools.imageutil import sniff_dimensions
from halo_harness.tools.registry import ToolRegistry, run_read_only_batch
from halo_harness.tools.truncate import spill_and_truncate

log = logging.getLogger("bridge")

_MAX_RETRY_WAIT_S = 300.0  # H8 cheap must-do: raised from 60s -- a provider's own longer
# Retry-After (a real 429 body can legitimately ask for several minutes) is now honoured up
# to 5 minutes instead of being silently clipped to one; still never the fully-uncapped
# `time.sleep(Retry-After)` H0 had (that could be RETRY_MAX_DELAY_MS, effectively forever).

# H5 scope F item 9 (OpenCode Appendix H, verbatim): injected as the FINAL
# user-role text when `--max-turns`/max_turns is exhausted, so the model
# closes with a real summary instead of dying mid-tool-loop with no chance
# to respond. `_turn_body`'s max_turns branch appends this as a snapshot
# and runs ONE more (tool-less) `_step` before ending the turn.
MAX_STEPS_PROMPT = """CRITICAL - MAXIMUM STEPS REACHED

The maximum number of steps allowed for this task has been reached. Tools are disabled until next user input. Respond with text only.

STRICT REQUIREMENTS:
1. Do NOT make any tool calls (no reads, writes, edits, searches, or any other tools)
2. MUST provide a text response summarizing work done so far
3. This constraint overrides ALL other instructions, including any user requests for edits or tool use

Response must include:
- Statement that maximum steps for this agent have been reached
- Summary of what has been accomplished so far
- List of any remaining tasks that were not completed
- Recommendations for what should be done next

Any attempt to use tools is a critical violation. Respond with text ONLY."""

# H5 scope B: a distinguishable return value from `_step` (never a real
# `_StepResult`, never plain `None`) meaning "phase 1 raised ContextOverflow
# and no compaction has been attempted yet for THIS model call" --
# `_turn_body` reacts by running `_run_compaction` once and re-calling
# `_step(overflow_handled=True)`; a SECOND overflow on that retry falls
# through to `_step`'s own ordinary terminal-error branch instead of
# looping forever.
_OVERFLOW_NEEDS_COMPACTION = object()
_TRIM_STANDS = object()  # 3.6.0.20 E8: a first request's trimmed prompt or cut reply stands (Session._ollama_trimmed)


def _composition_fields(session) -> Optional[dict]:
    """Halo 3.3.5.0 R4: the last request's composition for the status event (None before the first)."""
    from halo_harness.agent.prompt_composition import ledger_fields
    return ledger_fields(getattr(session, "_prompt_composition", None))


_LOOP_BREAKER_REMIND_AT = 3
_LOOP_BREAKER_DENY_AT = 5
_LOOP_BREAKER_END_AT = 8
# finding 54 (3.3.11.0 security review M6): BashOutput polls per turn
# when --max-turns is unset, so a runaway poll without explicit limits
# does not result in unbounded model calls.
_BASH_OUTPUT_POLL_CAP = 200

# A wire ("error" SSE event) carries an Anthropic-shaped `type` string, not
# an HTTP status -- reverses providers.errors.map_upstream_error's own
# status->type table so hooks.overflow_classifier (which wants a status)
# can still classify a wire error by the SAME taxonomy as a phase-1 one.
_WIRE_ERROR_TYPE_TO_STATUS = {
    "authentication_error": 401, "permission_error": 403, "not_found_error": 404,
    "invalid_request_error": 400, "rate_limit_error": 429, "api_error": 500,
    "overloaded_error": 503,
}


def _capped_retry_delay(attempts: int, hdrs: dict) -> float:
    """`retry_delay_ms` (Appendix B) capped at `_MAX_RETRY_WAIT_S` (H8
    cheap must-do: 300s, raised from 60s -- log it whenever a provider's
    own longer `Retry-After` actually gets clipped, so a wait that looks
    short in the log is never silently hiding a provider that asked for
    much longer)."""
    raw_s = retry_delay_ms(attempts, hdrs) / 1000.0
    if raw_s > _MAX_RETRY_WAIT_S:
        log.warning("retry wait capped at %.0fs (provider asked for %.0fs)", _MAX_RETRY_WAIT_S, raw_s)
    return min(raw_s, _MAX_RETRY_WAIT_S)


def _overload_owned_by_governor(status, message: str = "") -> bool:
    """Halo 2.0.5 round 4: is THIS failure one the Governor (providers/
    http.py's choke point) already paced and retried? True when the
    Governor is enabled, the status is in its overload set (or the body
    says overloaded for a 500), and the route is an HTTP one. The loop's
    own ladder uses this to step aside instead of running a second
    backoff loop.

    Release-regression guard: a POST-connect transport drop (dropped
    keep-alive, RST mid-response) is re-labelled a plain 502 by the wire
    mapper, but no HTTP response ever existed -- the Governor's choke
    point paces response STATUSES only and its exception path re-raises
    without retrying, so it never paced this. The ladder owns the retry
    (the 1.0.1 fixpass-2 contract,
    test_step_retries_a_post_connect_failure_through_the_normal_ladder)."""
    try:
        from halo_harness.providers.http import (governor_params_for_host,
                                                 is_post_connect_failure_message)
        from halo_harness.providers import governor as _gov
        if governor_params_for_host("probe") is None:
            return False  # governor.enabled false in config
        if is_post_connect_failure_message(message):
            return False  # transport drop, never an overload response
        if _gov.is_overload_status(status) or (status == 500 and _gov.is_overload_body(message)):
            return True
    except Exception:
        pass
    return False


def _mcp_blocks_for_log(blocks: list, *, meta, session_dir, tool_use_id) -> list:
    """finding 5: log a block-content tool result (MCP tools; any future
    tool that returns Anthropic-shaped content blocks) AS BLOCKS, never
    pre-flattened to text -- a vision image stays a REAL image block so
    `providers/request.py`'s own "image hoisting" step can find and
    surface it to the model, and a `tool_reference` block (ToolSearch's
    own load-confirmation marker -- never something a TOOL's result
    itself should carry) is dropped rather than rendered as
    "[tool_reference block]". Capping happens HERE, in the finalize step
    -- ONE canonical pass, via `cap_and_spill` (mcp_tool.py's own
    implementation, reused rather than duplicated), running AFTER the
    tool itself ran so a future H4 PostToolUse hook sees the model's
    real, full output. (The old `_mcp_content_to_text` flattened to text
    first and then cut AGAIN at a hard-coded, env-var-blind 25000 tokens,
    so Claude Code's own truncation string never reached the model
    intact and no spill path was ever named -- both fixed by having
    exactly one capping pass, here.)"""
    from halo_harness.tools.mcp_tool import cap_and_spill
    filtered = [b for b in blocks if not (isinstance(b, dict) and b.get("type") == "tool_reference")]
    if not filtered:
        filtered = [{"type": "text", "text": "(no content returned)"}]
    return cap_and_spill(filtered, meta=meta, session_dir=session_dir, tool_use_id=tool_use_id)


_SPILL_MARKER = "Full output saved to "  # tools/truncate.py + tools/mcp_tool.py's own exact wording
# 3.6.0.37 P13-c: Halo's own words for a call that ran out of time (tools/bash.py, tools/powershell.py,
# tools/registry.py's read-only pool, tools/connector_tool.py, an MCP call's TimeoutError from mcp/client.py)
_HALO_TIMEOUT_WORDS = ("[command timed out after ", "Tool call timed out after ", ": timed out after ")


def _classify_tool_error_text(name: str, text: str) -> str:
    """H10 Part A: `tool_result.error_class` for an `is_error=True` result
    that actually reached a tool (a repair/permission/loop-breaker
    rejection is classified structurally instead, at `_resolve_tool_call`'s
    own call sites -- this function only ever sees a REAL tool's own
    message). Pattern-matched against strings THIS codebase's own tools
    author (tools/edit.py, tools/read.py, ...), never model or file
    content, so this is telemetry categorization, not a content classifier
    over anything a model or the user wrote. 3.6.0.37 P13-c: Halo's own
    timeout words come first (the class is told to the model now: a command
    that ran out of time and printed "not found" is a timeout)."""
    if any(words in text for words in _HALO_TIMEOUT_WORDS):
        return "timeout"
    if "has not been read yet" in text or "Read it again before editing" in text:
        return "read_before_edit"
    if "Found multiple matches" in text:
        return "multiple_matches"
    if "not found" in text or "does not exist" in text:
        return "not_found"
    if "timed out" in text or "timeout" in text.lower():
        return "timeout"
    if name.startswith("mcp__"):
        return "mcp_error"
    return "other"


def _human_bytes(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB"):
        if size < 1024 or unit == "MB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} MB"


def _image_caption(block: dict) -> str:
    """H8 scope B ("screenshots ... shown as cards"): a real image block's
    display caption -- media type, dimensions (sniffed from the raw bytes,
    same pure-stdlib sniffer `tools/imageutil.py` uses elsewhere, never
    requires Pillow) and a human byte size, e.g. "[image: image/png,
    1280x800, 84.2 KB]" -- this is the `tool_result` EVENT's own display-
    only `summary` text (never what's sent to the model, see
    `_summary_text_for_blocks`), and the TUI's fallback display: real
    inline terminal rendering (the kitty graphics protocol,
    WezTerm/Ghostty/foot, or sixel, live-detected, downscaled) is handled
    separately by `tui/images.py`/`ToolCard` (H13 Part B) and shown INSTEAD
    of this caption whenever the terminal supports it and `images` isn't
    set to `"caption"`/`"off"` -- this text is what appears everywhere else
    (no graphics protocol, `images: "caption"`/`--no-inline-images`, or a
    render attempt that itself fails), replacing the old bare "[image]"
    placeholder with an honest, concrete description of what was captured.
    Degrades all the way back to the plain "[image]" this
    replaces when the block truly carries nothing describable (no
    media_type, no decodable data -- e.g. a hand-built `{"type": "image",
    "source": {}}` in a test)."""
    source = block.get("source") if isinstance(block.get("source"), dict) else {}
    media_type = source.get("media_type") if isinstance(source, dict) else None
    data = source.get("data") if isinstance(source, dict) else None
    raw = None
    if isinstance(data, str):
        try:
            raw = base64.b64decode(data, validate=False)
        except (binascii.Error, ValueError):
            raw = None
    dims = sniff_dimensions(raw) if raw else None
    parts = []
    if media_type:
        parts.append(media_type)
    if dims:
        parts.append(f"{dims[0]}x{dims[1]}")
    if raw is not None:
        parts.append(_human_bytes(len(raw)))
    return f"[image: {', '.join(parts)}]" if parts else "[image]"


def _summary_text_for_blocks(blocks: list) -> str:
    """A short, human-readable stand-in for the `tool_result` EVENT's
    `summary` field (display/verbose-log only -- never what's logged to
    the session or sent to the model, which is the full block list) --
    the first real text block; an all-image result (a Playwright/Chrome
    screenshot, a vision Read/MCP image result) gets one `_image_caption`
    line per image; anything else (or a mix) gets an honest placeholder
    naming whatever content kind(s) came back (e.g. "[document]")."""
    for b in blocks:
        if isinstance(b, dict) and b.get("type") == "text" and b.get("text"):
            return b["text"]
    image_blocks = [b for b in blocks if isinstance(b, dict) and b.get("type") == "image"]
    if image_blocks and len(image_blocks) == len(blocks):
        return "\n".join(_image_caption(b) for b in image_blocks)
    kinds = sorted({b.get("type", "content") for b in blocks if isinstance(b, dict)}) or ["content"]
    return f"[{', '.join(kinds)}]"


def _canonical_args(args) -> str:
    """Canonical JSON (sorted keys) for loop-breaker hashing -- property
    order must not matter (rule 8: "same tool name + canonically-equal
    arguments, property order ignored")."""
    try:
        return json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(args)


def _reasoning_details_display_text(details) -> str:
    """Best-effort human text from an OpenRouter `reasoning_details[]`
    array (finding 15's --verbose thinking display, for the case where a
    model's ONLY reasoning signal is the structured array -- no plain
    top-level `reasoning`/`reasoning_content` string alongside it)."""
    if not isinstance(details, list):
        return ""
    parts = []
    for entry in details:
        if isinstance(entry, dict):
            text = entry.get("text") or entry.get("summary")
            if isinstance(text, str):
                parts.append(text)
    return "".join(parts)


# H2 scope B: the tool_choice=required retry must NEVER fire on an
# ordinary, legitimate final answer (the overwhelmingly common case when a
# tool call is absent -- the model is simply DONE) -- only on a genuine
# signal the model ATTEMPTED a text-embedded call whose full leak_parser
# regex didn't cleanly match (truncated/malformed markup). Plain substring
# checks, not `leak_parser`'s own precise regexes, so a partially-formed
# or slightly-off tag still counts as "attempted" even though it couldn't
# be parsed into a usable call.
_LEAK_ATTEMPT_MARKERS = ("<tool_call", "<｜DSML｜", "<|tool_call", "<minimax:tool_call", "<function=")
# finding 2: a bare substring match ANYWHERE used to fire this (Kimi bug:
# an ordinary answer that merely MENTIONS `<tool_call>` while discussing
# tool-calling, with normal prose continuing well past it, always
# triggered a forced tool_choice=required retry and discarded a perfectly
# good answer) -- the LAST marker occurrence must instead be near the very
# END of the text (the model was cut off mid-attempt), never just present
# somewhere in a longer message.
_LEAK_ATTEMPT_TAIL_CHARS = 80


def _looks_like_attempted_tool_call(text: str) -> bool:
    if not text:
        return False
    last_pos = -1
    for marker in _LEAK_ATTEMPT_MARKERS:
        idx = text.rfind(marker)
        if idx > last_pos:
            last_pos = idx
    if last_pos == -1:
        return False
    return (len(text) - last_pos) <= _LEAK_ATTEMPT_TAIL_CHARS


# finding 2: markers that can open a promoted-from-text leak shape, used
# ONLY to find where to truncate the LOGGED text (never for detection --
# leak_parser itself already decided a promotion happened).
_LEAK_STRIP_MARKERS = _LEAK_ATTEMPT_MARKERS + ("```json", "```", "<tool_calls>")


def _strip_promoted_leak_text(text: str) -> str:
    """Truncate `text` at the earliest point any leak-shaped marker
    begins, keeping only the (typically short) prefix before it -- see
    the call site for why this must happen once a call is promoted."""
    if not text:
        return text
    earliest = len(text)
    for marker in _LEAK_STRIP_MARKERS:
        idx = text.find(marker)
        if idx != -1 and idx < earliest:
            earliest = idx
    return text[:earliest].rstrip()


def _drop_inline_media_b64(obj):
    """Recursively replace a recognized image content block's base64
    payload (`{"type": "image", "source": {"type": "base64", "data": ...}}`
    -- the shape agent/image_attach.py builds) with an empty string, so
    `_rough_estimate` never counts a pasted screenshot's megabytes of
    base64 -- the image's real token cost is its own fixed price (or
    billed per-tile), never len/4; counting it produced false "approaching
    the context limit" truncation warnings on every image-bearing
    conversation (P2, vibes/review.md).

    round-6-ci-red finding 1: the first cut of this (f2aaad4) used a blind
    regex over the WHOLE serialized blob for any 120+-char run of
    base64-alphabet characters -- that alphabet (`A-Za-z0-9+/=`) also
    matches perfectly ordinary dense text (a long hash, URL, or any
    unbroken run of plain characters with no spaces), silently
    undercounting it and defeating the compaction trigger it feeds
    (verified: `test_h5c_f03_ineffective_compaction_backs_off...` built a
    huge ASCII tail precisely out of such characters and the backoff never
    armed because the tail's own size vanished from the estimate). Walking
    the actual message structure and stripping only real image blocks
    fixes the false-truncation report without undercounting ordinary
    text."""
    if isinstance(obj, dict):
        if (obj.get("type") == "image" and isinstance(obj.get("source"), dict)
                and obj["source"].get("type") == "base64" and "data" in obj["source"]):
            stripped = dict(obj)
            stripped["source"] = dict(obj["source"])
            stripped["source"]["data"] = ""
            return stripped
        return {k: _drop_inline_media_b64(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_drop_inline_media_b64(v) for v in obj]
    return obj


def _rough_estimate(system_text: str, messages: list) -> int:
    """len(json)/4, matching providers.config.estimate_tokens' own rule of
    thumb -- used only for the max_tokens budget headroom calculation.
    Inline image base64 is excluded first via `_drop_inline_media_b64`."""
    try:
        blob = json.dumps(
            {"system": system_text, "messages": _drop_inline_media_b64(messages)},
            ensure_ascii=False,
        )
    except (TypeError, ValueError):
        blob = str(messages)
    return max(1, len(blob) // 4)


def _total_prompt_tokens(usage: Optional[dict]) -> Optional[int]:
    """H5b finding 4: `usage.input_tokens` ALONE understates a cached
    native-Claude-route reply's real prompt size -- on `ant:`/Databricks
    Claude passthrough, `message_start` reports only the UNCACHED portion,
    excluding `cache_read_input_tokens`/`cache_creation_input_tokens`
    (verified: a 150,000-token cached prompt reported `input_tokens=40`).
    Every place a prompt's real size drives a decision or a display --
    the compaction trigger (`_account_usage`), `context_pct` -- must use
    input + cache_read + cache_creation, not `input_tokens` alone. Returns
    None only when `usage` itself carries no usable `input_tokens` at all
    (an OpenAI-dialect reply with no cache fields just adds two zeros)."""
    if not isinstance(usage, dict):
        return None
    input_tokens = usage.get("input_tokens")
    if not isinstance(input_tokens, int):
        return None
    total = input_tokens
    cache_read = usage.get("cache_read_input_tokens")
    if isinstance(cache_read, int):
        total += cache_read
    cache_creation = usage.get("cache_creation_input_tokens")
    if isinstance(cache_creation, int):
        total += cache_creation
    return total


# finding 4: OpenCode's own fallback shape (reports/OpenCode harness deep
# review.md Appendix D) for when the EXACT structured prefix a normal
# summarisation call replays is itself too big to send (a real
# `ContextOverflow` on the summariser call, not just the ordinary "trigger
# auto-compaction" case -- this only ever runs as a SECOND attempt, after
# the structured replay already failed once). Every message is flattened to
# plain text with no `tools` offered, which is both far smaller (no JSON
# schema/tool-call structure) and, unlike the structured replay, immune to
# the "history itself contains an unresolved tool_use/tool_result pairing"
# shape rules a provider might otherwise reject.
_SUMMARY_TOOL_RESULT_CHARS = 2000

# H5c finding 22: the OLD `_serialize_transcript_for_summary` flattened the
# WHOLE (already-pruned) transcript with no bound on the TOTAL result size --
# each individual tool_result was capped at `_SUMMARY_TOOL_RESULT_CHARS`, but
# a transcript with hundreds of turns/short results could still overflow the
# fallback call's own (small) context window a second time. Bounded to a
# SHARE of the model's context window (never a flat constant, so a huge-
# context model still gets a generous fallback), between a floor that is
# never useless and an absolute ceiling that keeps the fallback body itself
# reasonably sized regardless of context window. "Serialise only the HEAD" --
# this is a last-resort emergency fallback with no further retry, so the
# earliest content (the original request/intent, most likely to matter to a
# summary) is kept and any excess tail is dropped, never the reverse.
_SUMMARY_FALLBACK_HEAD_SHARE = 0.5
_SUMMARY_FALLBACK_MIN_CHARS = 20_000
_SUMMARY_FALLBACK_MAX_CHARS = 400_000
_SUMMARY_FALLBACK_TRUNCATED_MARKER = "\n\n[... transcript truncated to fit the context window ...]"

# H5c finding 22: after a FAILED auto-compaction attempt (exhausted the
# summarisation call's own retry ladder, or the overflow fallback also
# failed), `_maybe_auto_compact` skips this many FURTHER steps before trying
# again, instead of repeating the whole (potentially slow, wait-heavy) attempt
# on every single step.
_COMPACTION_FAILURE_BACKOFF_STEPS = 5


def _content_text_for_serialize(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
            elif isinstance(block, dict):
                parts.append(f"[{block.get('type', 'content')} block]")
        return "".join(parts)
    return str(content) if content is not None else ""


def _serialize_transcript_for_summary(messages: list, *, max_chars: Optional[int] = None) -> str:
    """Flatten `messages` (Anthropic-shaped) to OpenCode's own plain-text
    head serialisation: `[User]: ...`, `[Assistant]: ...`, `[Assistant
    reasoning]: ...`, `[Assistant tool call]: name({...})`, `[Tool
    result]: <first 2000 chars>\\n[truncated]` -- one line group per
    message, in order. Used ONLY as the fallback body for the
    summarisation call itself (never logged, never sent as the ordinary
    per-step request) when the exact structured prefix overflows.

    H5c finding 22: `max_chars`, when given, bounds the TOTAL returned
    string (never just each individual tool_result) -- keeping only the
    HEAD (a message-group boundary is never split mid-group) and dropping
    any excess tail, with a trailing marker noting the cut. Without this,
    a transcript with many turns/short results could overflow the
    fallback call's OWN small context window a second time, with no
    further retry available."""
    lines: list = []
    truncated = False
    running_chars = 0
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = msg.get("role")
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        group: list = []
        if role == "user":
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and b.get("text"):
                    group.append(f"[User]: {b['text']}")
                elif b.get("type") == "tool_result":
                    text = _content_text_for_serialize(b.get("content"))
                    head = text[:_SUMMARY_TOOL_RESULT_CHARS]
                    suffix = "\n[truncated]" if len(text) > _SUMMARY_TOOL_RESULT_CHARS else ""
                    group.append(f"[Tool result]: {head}{suffix}")
        elif role == "assistant":
            for b in content:
                if not isinstance(b, dict):
                    continue
                btype = b.get("type")
                if btype == "text" and b.get("text"):
                    group.append(f"[Assistant]: {b['text']}")
                elif btype == "thinking" and b.get("text"):
                    group.append(f"[Assistant reasoning]: {b['text']}")
                elif btype == "tool_use":
                    try:
                        args = json.dumps(b.get("input") or {}, ensure_ascii=False)
                    except (TypeError, ValueError):
                        args = str(b.get("input"))
                    group.append(f"[Assistant tool call]: {b.get('name')}({args})")
        if not group:
            continue
        group_chars = sum(len(g) + 1 for g in group)
        # H5c finding 22: cap the TOTAL size -- keep the HEAD, never split a
        # message's own group of lines in half. Always keep at least the
        # very first non-empty group even if it alone exceeds the budget
        # (an empty fallback body helps no one).
        if max_chars is not None and lines and running_chars + group_chars > max_chars:
            truncated = True
            break
        lines.extend(group)
        running_chars += group_chars
    text = "\n".join(lines)
    if truncated:
        text += _SUMMARY_FALLBACK_TRUNCATED_MARKER
    return text


_PROGRESS_CHUNK_CAP_CHARS = 200_000  # review finding 15: bound, never unbounded


class _BoundedChunks:
    """A `progress_cb`-shaped `.append(chunk)` collector that stops
    retaining new chunks once `_PROGRESS_CHUNK_CAP_CHARS` is reached (a
    trailing marker chunk explains the cut) -- the tool itself is
    unaffected (its OWN full output still reaches `tool_registry.
    dispatch`'s return value and gets capped/spilled normally by
    `_finalize_tool_result`; this only bounds the LIVE `tool_progress`
    event stream a long-running Bash/PowerShell command can produce)."""

    def __init__(self) -> None:
        self.chunks: list = []
        self._total = 0
        self._capped = False

    def append(self, chunk: str) -> None:
        if self._capped:
            return
        self._total += len(chunk)
        if self._total > _PROGRESS_CHUNK_CAP_CHARS:
            self.chunks.append("\n[... further live progress output omitted (still streaming to the final "
                                "result) ...]")
            self._capped = True
            return
        self.chunks.append(chunk)


class _EitherAbort:
    """Halo 2.0.1 (GLM-brief.md item 3): a `.is_set()`-only duck-typed union
    of two `threading.Event`s. `providers/stream.py`'s phase-1/phase-2
    abort-polling (grep-verified) never calls anything ELSE on the `abort`
    object it's given -- so this is a safe drop-in that lets `Session._step`
    force-close a silently-blocked upstream call via a dedicated per-attempt
    `steer_restart_event` WITHOUT ever touching the real `self.abort`,
    which stays reserved for a genuine user interrupt (Esc/Ctrl+C). Keeping
    them separate matters: if `self.abort` itself were (ab)used for this,
    `_step`'s own "was this a real interrupt or just a steer-restart" check
    afterward would be racy against a genuine interrupt arriving in the
    same window."""
    __slots__ = ("_a", "_b")

    def __init__(self, a: "threading.Event", b: "threading.Event") -> None:
        self._a = a
        self._b = b

    def is_set(self) -> bool:
        return self._a.is_set() or self._b.is_set()


def _steer_restart_when_silent_enabled() -> bool:
    """GLM-brief.md item 3 / W2-plan item 2: `steer.restart_when_silent`
    in `~/.halo/config.json`, default True. Read fresh on every `_step`
    call (cheap; this almost never changes mid-session) rather than cached
    on `Session`, so a test (or a user's `/config set`) flipping it takes
    effect on the very next model call."""
    from halo_harness.theme import get_config_value
    return bool(get_config_value("steer.restart_when_silent", default=True))


def _silent_restart_s() -> float:
    """Halo 3.2.2.0 R4: `steer.silent_restart_s` (default 60, 0 = off) -- a
    model call with no first token after that many seconds is aborted and
    resent once with the same messages; the resent call waits the
    provider's read timeout as before. Read fresh per `_step`, like
    `steer.restart_when_silent` above."""
    from halo_harness.theme import get_config_value
    try:
        value = float(get_config_value("steer.silent_restart_s", default=60) or 0)
    except (TypeError, ValueError):
        value = 60.0
    return max(0.0, value)


class _StepResult:
    def __init__(self, *, assistant_blocks, stop_reason, usage, reasoning, body, tool_call_flags=None,
                 finish_reason=None, latency_ms=None, ttft_ms=None, retries=0, status="ok",
                 responding_provider=None, ttfb_ms=None, first_reasoning_ms=None, first_text_ms=None,
                 first_tool_ms=None, reasoning_streamed=False, timing_ns=None, experiential_meta=None):
        self.assistant_blocks = assistant_blocks
        self.stop_reason = stop_reason
        self.usage = usage
        self.reasoning = reasoning
        self.body = body  # the exact prebuilt_oai_body this step sent (finding 4's hash source)
        self.tool_call_flags = tool_call_flags or {}  # tool_use id -> {truncated_by_length|malformed_json,...}
        # H10 Part A: telemetry fields for `_account_usage`'s own
        # `append_usage(...)` call -- `finish_reason` mirrors `stop_reason`
        # (kept as its own field so a future dialect-specific value can
        # diverge without touching the Anthropic-shaped `stop_reason` every
        # other caller already depends on); `retries`/`status` describe
        # THIS successful call's own attempt ladder (a call that never
        # succeeds returns None from `_step`, not a `_StepResult` -- see
        # `_step`'s own `return None` sites for the terminal-failure path).
        self.finish_reason = finish_reason if finish_reason is not None else stop_reason
        self.latency_ms = latency_ms
        self.ttft_ms = ttft_ms
        self.retries = retries
        self.status = status
        # H10 Part A: OpenRouter's own per-chunk "provider" (which backing
        # inference host actually served this call) -- None for Databricks/
        # Anthropic-native routes, where `_account_usage` falls back to a
        # fixed label instead (see its own docstring).
        self.responding_provider = responding_provider
        # Halo 2.0.1 W2a telemetry (GLM-brief.md item 6 / HALO-2.0.1-
        # liveness-tips-brief.md Part A6): `ttfb_ms` is time-to-headers
        # (the first upstream event of ANY kind); `first_text_ms`/
        # `first_tool_ms`/`first_reasoning_ms` are time-to-first-token BY
        # KIND (None for a kind that never streamed this call);
        # `reasoning_streamed` is True iff reasoning arrived over MULTIPLE
        # separate wire chunks (vs. one lump, early or -- Databricks GLM,
        # per the brief's own open question -- at the very end) so the owner's
        # real session logs can answer which gateways actually stream it.
        self.ttfb_ms = ttfb_ms
        self.first_reasoning_ms = first_reasoning_ms
        self.first_text_ms = first_text_ms
        self.first_tool_ms = first_tool_ms
        self.reasoning_streamed = reasoning_streamed
        # Halo 2.0.4 round 5 (xp: contract alignment): `{"request_id",
        # "gateway_provider", "gateway_zdr", "gateway_route_depth",
        # "gateway_route_reason"}` (any subset, possibly empty) -- the
        # per-response headers `providers.stream.stream_completion`
        # captures for an `xp:` call, bundled into ONE field rather than
        # five separate kwargs here. `{}` for every non-experiential
        # route, which never sets any of them.
        self.experiential_meta = experiential_meta or {}
        # Round 5b (brief item 7): `providers.ollama_stream`'s own
        # `harness_meta["timing_ns"]` -- {prompt_eval_count, eval_count,
        # prompt_eval_duration, eval_duration, load_duration,
        # total_duration}, Ollama's documented nanosecond timing fields --
        # `None`/`{}` for every non-`ollama` dialect (that key is only ever
        # set by `OllamaStreamToAnthropic._finalize`).
        self.timing_ns = timing_ns or {}


def _assistant_block_is_replayable(b: dict) -> bool:
    """H5b finding 5: would this ONE block survive
    `providers.request.prepare_anthropic_messages`'s own replay filter (or
    is it simply worth keeping) -- used to decide whether a whole step's
    `assistant_blocks` are worth logging at all. A `tool_use` always
    survives (dispatch needs it logged so its `tool_result` has something
    to pair with). A `text` block survives only with real (non-whitespace)
    text -- a steer noticed at/before `message_start` never streamed any.
    A `thinking` block survives iff it has a real `signature` (finding 16:
    a SIGNED block with EMPTY text is the normal "display omitted" shape
    and must be kept; only an UNSIGNED block -- cut short before
    `signature_delta`, e.g. a steer mid-thinking -- is not replayable).
    Any other block type (an image, ...) is never filtered here."""
    btype = b.get("type") if isinstance(b, dict) else None
    if btype == "tool_use":
        return True
    if btype == "text":
        return bool((b.get("text") or "").strip())
    if btype == "thinking":
        return bool(b.get("signature"))
    return True



def generated_tokens_for_otpm(usage) -> "int | None":
    """Tokens the Databricks output-tokens-per-minute limit counts for one
    reply: output PLUS reasoning. `map_usage` reports reasoning separately
    from output since the 1.0.1 fix pass (so cost is never double-billed),
    but the OTPM budget is charged for every generated token, so the
    tracker must see their sum or it under-counts and the 429s it exists
    to prevent come back. None when the provider reported neither."""
    if not isinstance(usage, dict):
        return None
    out, reasoning = usage.get("output_tokens"), usage.get("reasoning_tokens")
    if out is None and reasoning is None:
        return None
    return int(out or 0) + int(reasoning or 0)


# Halo 2.0.2 round C (the owner's own background-streaming report, part
# b -- "one compact block per turn ... never a flood of raw results"):
# per-notice preview length inside a COMBINED block (2+ notices queued
# between turns). A single pending notice is left completely untouched
# by the two `_apply_pending_*_notices` methods below -- one notice was
# never the "flood" this exists for, and several existing tests already
# pin that the model sees a single notice's full result text verbatim.
_COMPACT_NOTICE_PREVIEW_CHARS = 280


def _compact_notices_text(notices: "list[str]", *, noun: str) -> str:
    """2+ queued notices (either `_pending_agent_notices` or `_pending_
    job_notices`) -> ONE block: a head count, then per item its own
    FIRST line (already carries its task_id/job_id and status -- see
    agent/subagent.py's `_bg_run`/agent/jobs.py's `_push_notice`) plus a
    short preview of the rest, never the full per-item text repeated N
    times over. Ends with a pointer to `/tasks` (and task_id resume,
    for an agent) for whoever wants the complete result of any one of
    them -- the SAME "short result ... task id" shape Claude Code
    parity (H6 scope F) already promised, just never flooded."""
    lines = [f"{len(notices)} background {noun}s finished while you were away:"]
    for text in notices:
        head, _, rest = text.partition("\n")
        preview = " ".join(rest.split())
        if len(preview) > _COMPACT_NOTICE_PREVIEW_CHARS:
            preview = preview[:_COMPACT_NOTICE_PREVIEW_CHARS].rstrip() + "…"
        lines.append(f"{head}\n  {preview}" if preview else head)
    lines.append("(see /tasks, or resume the task_id above, for each one's full result)")
    return "\n\n".join(lines)


# 2.0.7 cyber Pillar 2 (continuous canaries): the periodic health note's
# cadence, env-tunable so a test (or an owner who wants denser signal)
# can move it without touching code. Zero disables the cadence half.
def _canary_every_n_calls() -> int:
    try:
        return max(0, int(os.environ.get("HALO_CANARY_EVERY_N_CALLS", "25")))
    except ValueError:
        return 25


def _canary_every_s() -> float:
    try:
        return max(0.0, float(os.environ.get("HALO_CANARY_EVERY_S", "600")))
    except ValueError:
        return 600.0


# Halo 2.0.7 round 0b (rolo, 2026-10-08): pending notices stop impersonating the user. A notice was a `user`
# node and the model answered the status before the owner's question. The block is SYSTEM-FRAMED (a machine-source
# tag and "answer the human's own message first"), a snapshot AFTER the human's message in the turn (derive_request
# folds it into the same user turn, behind his words). A user ROLE stays on the wire: a trailing OpenAI `system`
# message made models continue the environment text instead of answering (the proxy-era M4-6 bug). 3.4.1.3: a turn
# finished background work starts by itself frames its notices with agent/bg_pickup.py's FRAME_HEAD instead.
_STATUS_NOTICE_FRAME_HEAD = (
    "<status-notices source=\"harness\">\n"
    "Automated harness status: background work finished while you were away.\n"
    "This block is NOT a message from the human. Answer the human's own message first and fully;\n"
    "fold the status below in only where it is relevant to what they asked.\n"
)


def _status_notice_block(text: str) -> str:
    """One notice text (single, or already combined by
    `_compact_notices_text`) -> the model-facing framed block logged as a
    `status_notice` snapshot. The body rides verbatim inside the frame --
    `_apply_pending_*_notices` keep the pre-0b "full text, no preview
    wrapping" contract for a single notice, so a sub-agent's `<task_
    result>` payload stays byte-identical inside the tags."""
    return _STATUS_NOTICE_FRAME_HEAD + "\n" + text + "\n</status-notices>"


def _status_notice_digest_block(digest: str) -> str:
    """Halo 2.0.7 round 0e: the CONCIERGE-digested variant -- the model
    sees frame + a short digest + a pointer, never the full notice body;
    the verbatim block is preserved in the log as a meta node (never
    model-visible) by the delivery helper."""
    return (_STATUS_NOTICE_FRAME_HEAD
            + "\nconcierge digest of the finished work:\n" + digest.strip()
            + "\n\n(full results are preserved in the session log -- /tasks lists every task)\n"
            + "</status-notices>")

class Session:
    """One conversation against one model. `session_context.system_prompt`
    is computed ONCE by the caller and logged as the session's single
    `system` node -- every derived request reuses it byte-for-byte."""

    def __init__(
        self, *, cwd, model_ref: ModelRef, model_profile: ModelProfile,
        creds: Optional[ProviderCreds], state_dir, model_label: str, session_context,
        small_model_ref: Optional[ModelRef] = None, small_model_effort: Optional[str] = None,
        session_log: Optional[SessionLog] = None,
        max_turns: Optional[int] = None, openrouter_base_url: Optional[str] = None,
        extra_headers: Optional[dict] = None, effort: Optional[str] = None,
        effort_source: Optional[str] = None,
        permission_engine: Optional[PermissionEngine] = None,
        session_catalog: Optional[object] = None, mcp_manager: Optional[object] = None,
        hook_runner: Optional[HookRunner] = None,
        agents: Optional[dict] = None, routes: Optional[dict] = None, agent_depth: int = 0,
        agent_type_restriction: Optional[set] = None, abort: Optional[threading.Event] = None,
        agent_id: Optional[str] = None, job_registry: Optional[JobRegistry] = None,
        roles: Optional[dict] = None, cli_roles: Optional[dict] = None,
        cli_flags: Optional[dict] = None, settings: Optional[object] = None,
        role_name: Optional[str] = None,
        team_name: Optional[str] = None,
        crew_map: Optional[object] = None,
    ):
        # H9: identifies THIS session as a particular sub-agent (passed by
        # `agent/subagent.py`'s `_build_child_session`; the parent/main
        # session leaves this None). Two uses: (critical review finding 2)
        # namespaces `_permission_waiters` keys (see `_resolve_tool_call`'s
        # ask branch) so two PARALLEL children whose own tool_use ids
        # happen to collide (e.g. Kimi's per-call id counter starting
        # fresh at 0 in each child's own, separately-empty log) never
        # overwrite each other's live waiter slot in the dict they share
        # with the parent; and (finding 16) suppresses SessionStart(startup
        # /resume) below for a child -- it fires SubagentStart instead
        # (agent/subagent.py), never the user's own SessionStart hooks,
        # which used to re-run once per sub-agent spawned (3 sub-agents in
        # one session used to fire SessionStart(startup) 4 times).
        self.agent_id: Optional[str] = agent_id
        # Halo 2.0.5 round 5: the ctor param, kept as an attribute so a
        # helper can tell a root session (0) from a sub-agent's own child
        # Session (parent's + 1) without walking the runtime tree.
        self.agent_depth: int = agent_depth
        # Halo 2.0.5 round 5: an `ol:` ref on an OpenAI-dialect host entry
        # (a gateway in front of Ollama serving only /v1/chat/completions)
        # flips to the openai-chat dialect HERE, before the Route below is
        # built -- the one point where a session's own refs meet the
        # resolved host config (`parse_model_ref` itself is pure
        # routes-only and cannot see ~/.halo/config.json). Identity-
        # preserving for every native ref and idempotent for an
        # already-flipped one (see providers.ollama.apply_host_dialect);
        # the native default never changes.
        from halo_harness.providers.ollama import apply_host_dialect
        _host_dialect_env = settings.effective_env if settings is not None else None
        model_ref = apply_host_dialect(model_ref, _host_dialect_env)
        if small_model_ref is not None:
            small_model_ref = apply_host_dialect(small_model_ref, _host_dialect_env)
        self.cwd = cwd
        self.model_ref = model_ref
        self.small_model_ref = small_model_ref
        # 2.0.2 review finding 12 (major), second half: "per-role effort"
        # was partial -- `roles.small`'s own `effort` (a `{"model",
        # "effort"}` table value) had nowhere to go at all. `None` (no
        # table value, a bare-string one, or no caller passing this new
        # optional param) changes nothing -- `call_small_model` already
        # falls back to `self.effort`, exactly as before this existed.
        self.small_model_effort = small_model_effort
        self.model_profile = model_profile
        self.creds = creds
        # finding 3 (W6a): kept so `apply_next_fallback_model` can resolve
        # a FALLBACK entry's own credentials with the exact resolver
        # `/model` uses (`headless._resolve_creds(ref, settings)`) instead
        # of inheriting the CURRENT model's creds regardless of provider.
        self.settings = settings
        self.state_dir = state_dir
        self.model_label = model_label
        self.effort = effort
        # Halo 2.0.1 W2a (HALO-2.0.1-liveness-tips-brief.md Part C): the
        # RAW value `--effort`/settings configured, BEFORE any clamping --
        # `self.effort` itself is the SENT value from here on (every branch
        # below, `_cmd_effort`, and `_switch_model` all overwrite it with
        # whatever `clamp_effort` returns), so this is the only place the
        # originally-requested string survives for `providers/effort.py::
        # requested_vs_sent` to compare against. None (unchanged) when
        # nothing was ever explicitly requested at all.
        self.effort_requested: Optional[str] = effort
        self.turn_count = 0
        # rolo 2026-10-05 ("what is this harness limit?"): None (the default
        # everywhere now) or a non-positive value means NO cap, Claude Code
        # parity -- there `--max-turns` only ever applies when the user passes
        # it, and an interactive session is never capped. The runaway guards
        # that matter (the identical-call breaker, the cost and context
        # meters) are separate and unchanged.
        self.max_turns = max_turns if (max_turns is not None and max_turns > 0) else None
        # H5 scope D: per-family fallback pricing (model.CostMeter._fallback_cost)
        # for whenever a response has no usage.cost of its own.
        self.cost_meter = CostMeter(price_in=model_profile.price_in, price_out=model_profile.price_out,
                                     price_cache_read=model_profile.price_cache_read,
                                     price_cache_write=model_profile.price_cache_write)
        # Halo 2.0.3 round 5e: "saved versus cloud" -- resolved ONCE, here,
        # only for an ol:/hf:local/hf:mlx session (`is_local_model_ref`;
        # never for a cloud-model session, so a cloud session's meter never
        # even tries). Reference price: the session's configured escalation
        # target (`routing.escalation.to`, resolved through the harness's
        # OWN `parse_model_ref`/`resolve_model_profile` -- never a second
        # resolver), or, when no escalation policy is configured at all,
        # the vendored catalog's median price (`model.catalog_median_
        # prices` -- offline-safe, no network). Best-effort: any failure
        # (an unresolvable `to` ref, a catalog with zero priced rows) just
        # leaves the meter with no reference price, same as a cloud session
        # -- `CostMeter.add_savings` already treats that as "nothing to
        # add", never a crash.
        if is_local_model_ref(model_ref):
            try:
                self._init_savings_reference(routes=routes)
            except Exception:
                pass
        # Round 5e: `/escalation`'s own "last decisions" list -- session-
        # lifetime (never reset per-turn, unlike the per-turn counters
        # `_turn_inner` resets below). Uncapped here; `_cmd_escalation`
        # shows only the last few (a session realistically sees a handful
        # of these at most).
        self._escalation_decisions: list = []
        # Round 5b: the plain-notice queue `_step` flushes as real
        # `notification` events right after `_derive_and_build` returns.
        # (3.6.0.0 R8: a call no longer measures the model first -- the first-
        # use auto-calibration and its per-process dedupe set are gone;
        # agent/ollama_window_truth.py learns from the call itself.)
        self._pending_ollama_notices: list = []
        # Round 5b (brief item 7): throughput for the status bar's model
        # chip and `halo ollama`'s own "last turn" printout -- `_account_
        # usage` fills `_last_ollama_throughput` from each `ollama`-route
        # `_StepResult.timing_ns`; `_build_ollama_body_for_ref` fills the
        # other two just before the matching request goes out.
        self._last_ollama_host_url: Optional[str] = None
        self._last_ollama_offloaded: Optional[bool] = None
        self._last_ollama_throughput: Optional[dict] = None
        self.tool_registry: ToolRegistry = session_context.tool_registry
        self.route = Route(provider=model_ref.provider, upstream_model=model_ref.model, dialect=model_ref.dialect)
        # item 22 remainder: state_dir threaded through so a Databricks
        # endpoint with a LEARNED reasoning_effort_with_tools rule (a prior
        # live 400 on this exact endpoint, no model_table.json row of its
        # own) gets it from session start, not only after re-learning it
        # live again this session.
        self.provider_profile: ProviderProfile = resolve_profile(self.route, state_dir=state_dir)
        # 1.0.1 hotfix 19: "high" is the Anthropic-family default when
        # NOTHING more specific was set anywhere upstream (`--effort`,
        # `/effort`, settings `effortLevel`/`modelSettings.<id>.effortLevel`
        # -- `headless.py::build_session` already resolved all of those into
        # `effort` before this constructor ever runs, so `effort is None`
        # here genuinely means "nothing configured"). Every OTHER family
        # keeps its existing "omit -> provider default" behaviour
        # (`self.effort` stays None) -- this is scoped to
        # `thinking_format == "anthropic_thinking"` alone, which is exactly
        # ant:/every Databricks Claude foundation/Bedrock-Claude route
        # (`resolve_profile`'s own anthropic-passthrough branch), never a
        # chat-dialect route. `_build_body_for_messages`'s `no_thinking`
        # call (the summariser) still explicitly forces `effort=None` for
        # THAT one call regardless of this default -- it reads `self.effort`
        # only in its OWN `else` branch, so it's unaffected.
        self.effort_source = effort_source
        # 1.0.1 fixpass finding 11: the "high" default is scoped to
        # ADAPTIVE-capable models only (Opus/Fable/Mythos always, Sonnet
        # 4.6+) -- a non-adaptive model (Haiku 4.5, Sonnet 4.5 or older)
        # has no `{type: "adaptive"}` mode at all, so "high" became a
        # budget_tokens value close to max_tokens (see map_effort_anthropic),
        # letting thinking crowd out the answer on every turn where 1.0.0
        # sent no thinking at all. A non-adaptive model keeps the old
        # "omit -> provider default" behaviour (`self.effort` stays None)
        # unless the user/settings explicitly set one (still clamped below).
        from halo_harness.providers.request import _anthropic_model_supports_adaptive_thinking
        if (self.effort is None and self.provider_profile.thinking_format == "anthropic_thinking"
                and _anthropic_model_supports_adaptive_thinking(self.model_ref.model)):
            self.effort = "high"
            self.effort_source = self.effort_source or "default"
        elif self.effort is None and self.provider_profile.default_effort_when_unset \
                and self.provider_profile.reasoning_default_effort:
            # Halo 2.0.1 (GLM-brief.md item 1): Databricks GLM's own default
            # for an omitted field is `max`, the most expensive level and the
            # "it pauses" report itself -- so "nothing configured" sends the
            # route default (`high`) explicitly instead of omitting the field.
            self.effort = self.provider_profile.reasoning_default_effort
            self.effort_source = self.effort_source or "default"
        elif self.effort is not None:
            from halo_harness.providers.profiles import clamp_effort
            clamped = clamp_effort(self.effort, self.provider_profile)
            if (self.provider_profile.default_effort_when_unset and self.effort_source == "settings"
                    and self.effort.lower() not in self.provider_profile.effort_values_supported
                    and self.provider_profile.reasoning_default_effort):
                # Same rule for an effort inherited from Claude Code's settings
                # (`effortLevel`, written for Claude models -- typically `xhigh`):
                # a value this route does not accept lands on the route default,
                # not on the clamp map's most expensive mapping. An explicit
                # `--effort`/`/effort` keeps the clamp map's answer (`xhigh -> max`).
                self.effort_requested = self.effort
                clamped = self.provider_profile.reasoning_default_effort
                self.effort_source = "default"
            if clamped != self.effort:
                self.effort = clamped
        self.openrouter_base_url = openrouter_base_url
        self.extra_headers = extra_headers or {}
        self._loop_breaker: dict = {}  # canonical (name,args) -> consecutive count, reset every turn
        # H9 OpenCode item 20: a period-2 ("ping-pong") doom-loop detector
        # layered ON TOP of the cumulative counter above -- catches a
        # strict A,B,A,B,... alternation between two DIFFERENT calls at the
        # SAME 3/5/8 remind/deny/end thresholds. Without this, a pure
        # ping-pong (e.g. Read fileX, Grep for Y, Read fileX, Grep for Y,
        # ...) only trips the plain per-key counter once EACH of A and B
        # individually reaches the threshold on its own -- roughly twice as
        # many total tool calls as a dedicated pair-counter needs.
        # `_loop_breaker_history` holds the last 2 canonical keys called
        # this turn, in order; `_loop_breaker_period2` counts, per ordered
        # pair (older_key, newer_key), how many times "..., older_key,
        # newer_key, older_key" has been observed. A plain immediate
        # repeat (A,A,A) never enters this path (history[-1] == key is
        # excluded below) -- that stays exclusively the counter above's job.
        self._loop_breaker_history: list = []
        self._loop_breaker_period2: dict = {}
        # Round 5b part 2 fix pass (live-run finding, 2026-10-04): a
        # STRICTER, ollama/huggingface-only guard, independent of the
        # generic loop breaker above -- a live run looped for 25 minutes
        # (175 requests) with the model repeating one meaningless tool
        # call turn after turn once `format` could no longer let it just
        # answer in prose (see `_build_ollama_body_for_ref`'s own updated
        # comment on why that constraint was removed). `_identical_call_
        # guard_key`/`_count` track only the MOST RECENT call's (name,
        # canonical args) and how many times IN A ROW (never non-
        # consecutive, unlike `_loop_breaker`'s own per-turn total) that
        # exact pair has just repeated; reset every turn alongside
        # `_loop_breaker` itself (see `_turn_inner`). See `_resolve_tool_
        # call`'s own use of this for the exact threshold/wording.
        self._identical_call_guard_key: Optional[tuple] = None
        self._identical_call_guard_count: int = 0
        # must-do 5: an interrupt source (Bash kill/Esc -- none exists yet
        # in `-p`) sets this; `_step` passes it into `stream_completion`
        # (cuts phase 2 short) and observes it in every retry wait.
        # H6 scope B must-do ("sub-agents reuse steer/abort/... plumbing"):
        # a caller (subagent.py's `_build_child_session`) may share the
        # PARENT's own Event here instead -- a child then observes the
        # SAME abort signal through every existing `self.abort.is_set()`
        # check already threaded through `_step`/retry waits/streaming,
        # with no new logic of its own. Every other caller keeps getting a
        # fresh, private Event exactly as before (this param is additive).
        self.abort = abort if abort is not None else threading.Event()
        # H5c finding 7: only the Session that OWNS its abort Event (no
        # `abort=` was passed in -- every top-level Session) may `.clear()`
        # it at the start of a turn. A sub-agent shares the PARENT's own
        # Event object (see the comment above) so it observes the SAME
        # Esc/Ctrl+C signal -- but every child's `turn()` used to call
        # `self.abort.clear()` unconditionally too, on that SAME shared
        # object: verified with 5 concurrent Agent calls (a pool of 4 queues
        # one) -- Esc at +0.89s correctly interrupted children 0-3, but
        # child 4 started at +1.09s, ITS OWN `turn()` cleared the shared
        # Event, and both child 4 AND the parent's own next model call then
        # ran to completion as if Esc had never happened.
        self._owns_abort = abort is None
        # review finding 2: set by Controller.quit() (an atomic attribute
        # write, safe from any thread) BEFORE it queues run()'s `None`
        # sentinel -- see run()'s own comment for why this must be a
        # SEPARATE flag from `abort` (which a fresh turn clears).
        self._stopping = threading.Event()
        # scope 0(c): the steering side channel -- a plain list under a
        # lock, checked "per chunk and per tool" (review finding 6) from
        # INSIDE the running turn (_step's stream loop, _dispatch_tools'
        # per-call loop, _turn_body's post-dispatch/post-stream points),
        # never popped from any other thread.
        self._busy = threading.Event()
        self._steer_lock = threading.Lock()
        self._steer_queue: list = []
        # Halo 2.0.7 round 0c: set by `_dispatch_tools`'s steer watcher the
        # moment a steer is queued while a tool call is RUNNING -- Bash
        # polls it (ToolContext.steer_cut -> run_streamed's steer_cut=) and
        # hands its still-live process to the job registry instead of
        # making the steer wait out the command. Cleared at every steer
        # safe point (`_apply_pending_steers_events`) and defensively at
        # dispatch boundaries, so it can never leak into a later tool call
        # as a phantom cut. A watcher thread is the only writer; the
        # watcher is started and stopped inside `_dispatch_tools`.
        self._steer_cut_event = threading.Event()
        # 0c: the watcher thread handle (at most ONE alive per session --
        # `_ensure_steer_cut_watcher` starts it on the first dispatch of a
        # turn; it exits by itself once the turn's `_busy` clears, so no
        # dispatch has to own its cleanup).
        self._steer_cut_watcher: Optional[threading.Thread] = None
        # 2.0.7 cyber Pillar 2 (continuous canaries): the in-run health
        # counters -- calls, filtered replies, failures -- behind the
        # periodic note `_maybe_continuous_canary` emits during long runs
        # (every N calls / M seconds, env-tunable, default 25/600).
        self._canary_calls = 0
        self._canary_filtered = 0
        self._canary_failures = 0
        self._canary_last_note_call = 0
        self._canary_last_note_ts = 0.0
        self._canary_truncation_noted = False
        # finding 5: steer text still queued when `turn()`'s `finally` runs
        # (never reached a safe point to apply) -- drained there, read and
        # cleared by `run()` right after, worker-thread-only on both ends
        # (no lock needed for THIS attribute: the write happens-before the
        # read, same thread, `_pump_turn` -> `run()` is fully sequential).
        self._leftover_steer_texts: list = []
        # H5c finding 14: `@file` mentions ingested from a steer, `@path`
        # snapshots from a prompt-kind slash command, and an inline `!cmd`
        # pair are all UI-thread (or a Textual worker thread, for `!cmd`)
        # writes to `self.log` that must never race the SESSION's own
        # worker thread mid-turn -- queued here (same `_steer_lock`) while
        # busy, applied by `_apply_pending_steers_events` at the SAME safe
        # point a steer's own text is (see `queue_log_write`).
        self._pending_worker_writes: list = []
        # H2 scope D: ONE PermissionEngine + ONE pair of read_cache/
        # bash_state dicts for the session's WHOLE lifetime -- every
        # ToolContext built in `_dispatch_tools` shares these same dict
        # instances (never a fresh one per call), which is what makes
        # Write's must-Read-first check and Bash's `cd` persistence work
        # across separate tool_use calls. `permission_engine=None` (a bare
        # Session in a unit test) means "allow everything" (auto, no
        # rules) so existing tests that never set one up keep working.
        self.permission_engine = permission_engine or PermissionEngine(mode="auto", cwd=cwd)
        self._read_cache: dict = {}
        self._bash_state: dict = {"cwd": cwd}
        # W4a CwdChanged: compared against `self._bash_state["cwd"]` after
        # every finalized Bash call (`_fire_cwd_changed`, called from
        # `_finalize_tool_result` alongside FileChanged) -- `tools/bash.py`
        # owns the actual `cd`-persistence logic and has no hook_runner of
        # its own to fire from, so the SESSION notices the change instead,
        # right after the call that caused it finishes.
        self._last_known_bash_cwd = cwd
        # finding 10 / H3 must-do: Bash/PowerShell/MCP CHILD PROCESSES get
        # `settings.effective_env` (shell < user < trusted project/local <
        # flag < policy -- so a settings.json `env` block, e.g. a PATH or
        # proxy override, actually reaches them) minus every secret the
        # harness itself loaded from its own env file plus the fixed
        # provider-token key list -- never the harness's raw `os.environ`,
        # which would otherwise leak OPENROUTER_API_KEY/DATABRICKS_TOKEN/...
        # into a routine `env`/`printenv` tool call's transcript. A bare
        # `session_context` without `.settings` (some unit tests) falls
        # back to the process's own environment, stripped the same way.
        settings = getattr(session_context, "settings", None)
        raw_env = settings.effective_env if settings is not None else dict(os.environ)
        self.tool_env: dict = tool_child_env(raw_env)
        # W4a: `cli_flags` -- the plain dict `cli_flags.cli_flags_from_args`
        # builds from argv, shared verbatim by -p and the TUI (headless.
        # build_session/tui.bootstrap.build_controller both thread it
        # through unchanged) so a flag's meaning can never drift between the
        # two launch paths. Every consumer below defaults safely when the
        # key is absent -- an old caller that never passes `cli_flags` at
        # all (every pre-W4a test) behaves byte-for-byte as before.
        self.cli_flags: dict = dict(cli_flags or {})
        if self.cli_flags.get("environment"):
            # `--environment KEY=VALUE` (repurposed for a standalone harness
            # -- see cli.py's own flag-table comment): merged in last, so it
            # wins over whatever the settings-env chain already resolved.
            self.tool_env = {**self.tool_env, **self.cli_flags["environment"]}
        self.fallback_models: list = list(self.cli_flags.get("fallback_models") or [])
        # W5 (carried from W4a): `--plugin-dir`/`--plugin-url`'s own
        # resolved directories (`headless.build_session` stashes them onto
        # `cli_flags["resolved_plugin_roots"]` before constructing this
        # Session, since it already threads `cli_flags` through unchanged)
        # -- read by `tools/skill.py`'s Skill tool via `ToolContext.
        # plugin_roots` below, so a model-invoked call sees the SAME plugin
        # skills the slash-command surface (built separately, straight from
        # `build_session`'s own local) already does.
        self.plugin_roots: list = list(self.cli_flags.get("resolved_plugin_roots") or [])
        self.forward_subagent_text: bool = bool(self.cli_flags.get("forward_subagent_text"))
        self.include_hook_events: bool = bool(self.cli_flags.get("include_hook_events"))
        self.permission_prompt_tool: Optional[str] = self.cli_flags.get("permission_prompt_tool")
        self.permission_prompts: Optional[str] = self.cli_flags.get("permission_prompts")
        self._system_prompt_snapshot_mode: str = self.cli_flags.get("system_prompt_snapshot") or "off"
        self._snapshotted_system_prompt: Optional[str] = None
        # W4a `--include-hook-events`: every `_run_hook`/`_run_hook_stop`
        # call appends one entry here when enabled -- drained by `output.
        # StreamJsonSink` (stream-json's own `hook_event` lines) after each
        # turn event, never polled any other way.
        self._hook_event_log: list = []
        # H5 scope B: kept for re-injection after compaction
        # (claude_md_text()/memory_snapshot_text()) -- session_context was
        # a constructor-only local before this milestone.
        self.session_context = session_context
        # W4a ConfigChange: one mtime per settings LAYER that has a real
        # file (`SettingsLayer.path` -- None for managed/policy-default
        # layers with no file on disk), snapshotted now (AFTER `self.
        # session_context` is assigned just above -- `_snapshot_config_
        # mtimes` reads it); `_check_config_change` (called once per turn,
        # the natural "check for drift" cadence a long-lived session has)
        # compares against this and fires per CHANGED path, never a
        # background filesystem watcher.
        self._config_mtimes: dict = self._snapshot_config_mtimes()
        # D-CFG: "the harness reads ... CLAUDE_CODE_AUTO_COMPACT_WINDOW ...
        # from [effective_env]" -- same `raw_env` precedence chain (shell <
        # user < trusted project/local < flag < policy) everything else on
        # this line already uses, not a bare os.environ re-read.
        self._compaction_knobs = resolve_knobs(settings, raw_env, cli_autocompact=self.cli_flags.get("autocompact"))
        # Updated by `_account_usage` from each reply's real `input_tokens`;
        # None until the first reply lands, in which case the auto-compact
        # check falls back to a rough estimate of the about-to-be-sent
        # request instead (see `_maybe_auto_compact`).
        self._last_prompt_tokens: Optional[int] = None
        # finding 1: set True whenever `_maybe_auto_compact` just ran a
        # compaction, cleared at the top of its NEXT call -- guards against
        # back-to-back auto-compaction (two compactions with no real model
        # step in between) when a single compaction didn't free enough room
        # (e.g. one oversized verbatim-tail unit that alone exceeds the
        # trigger), which would otherwise loop forever re-summarising the
        # same freshly-compacted history.
        self._just_compacted: bool = False
        # H5c finding 3/22: how many MORE steps to skip auto-compaction for
        # after a FAILED attempt (never retried immediately -- see
        # `_maybe_auto_compact`'s own docstring).
        self._compaction_backoff_remaining: int = 0
        # print-mode `ask` denials accumulate here for the json result's
        # `permission_denials` (halo_harness/output.py reads this list).
        self.permission_denials: list = []
        # U2/D-Contract: `interactive=True` (set by the TUI's Controller, and
        # ONLY by it) makes an `ask` decision REALLY block -- the turn emits
        # `permission_request` and then waits on a threading.Event keyed by
        # the tool_use id until the UI calls `resolve_permission`. H2b's
        # non-blocking "unavailable in this session" denial stays the
        # behaviour for `-p` and for a bare Session in a unit test.
        self.interactive = False
        # H5c finding 8: a FOREGROUND sub-agent of an interactive parent
        # gets a live, answerable permission card too, WITHOUT flipping
        # `self.interactive` itself (which also gates AskUserQuestion/
        # ExitPlanMode below -- out of this finding's scope, and would
        # hang a child forever on those since only `_permission_waiters`,
        # not `_question_waiters`/`_plan_waiters`, is ever shared with the
        # parent). Set by `agent/subagent.py`'s `_build_child_session`;
        # every other Session (including a print-mode/background child)
        # leaves this False and keeps the old immediate-denial fallback.
        self._subagent_live_asks = False
        self._permission_waiters: dict = {}
        # U2: the AskUserQuestion round trip parks here, keyed by tool_use
        # id, exactly like `_permission_waiters`.
        self._question_waiters: dict = {}
        # W4a: the Controller's own `events.put` (set by `run()`, the
        # worker-thread command pump -- None for a `-p`/test Session that
        # never calls `run()` at all) -- `agent/subagent.py`'s `_bg_run`
        # uses this to forward a BACKGROUND child's live permission/
        # question/plan asks into the SAME dock a foreground child's
        # already do, since a background child's own `turn()` is never
        # drained by anything else that could relay them.
        self._event_sink = None
        # U2: the Controller installs one before `run()`; a bare Session
        # (a unit test, print mode) reports 0/0 in its status events.
        self.mcp_status_fn = None
        # H3 scope C: the frozen-catalog + lazy-load owner (agent/catalog.
        # SessionCatalog) and the McpManager it draws deferred tools from
        # -- both None for a bare Session (every pre-H3 test, and any
        # session with zero MCP servers). `on_grow` is wired to append a
        # new `meta` log node so the growing wire catalog is itself logged
        # (model-visible means logged); `_dispatch_tools` threads
        # `self.session_catalog` into every ToolContext as `catalog=`.
        self.session_catalog = session_catalog
        self.mcp_manager = mcp_manager
        if self.session_catalog is not None:
            self.session_catalog.on_grow = self._on_catalog_grow
        # H4 scope A/B: the hook runner for this session's whole lifetime
        # (its Stop-cap counter and `once`-dedup state must persist across
        # calls) -- None for a bare Session (every pre-H4 test, `--bare`,
        # or a settings tree with no hooks configured at all: every call
        # site below guards on `self.hook_runner is not None`).
        self.hook_runner = hook_runner
        # W3b item 11: THIS session's own per-turn timeline instance --
        # never the `debug_timeline` module's shared default -- so two
        # parallel sub-agent Sessions (agent/subagent.py's own
        # ThreadPoolExecutor batch dispatch) each keep their own turn
        # history instead of racing over shared module-level state. See
        # `debug_timeline.TurnTimeline`'s own docstring for the full
        # rationale; `turn()`'s wrapper and `_run_hook`/the permission-wait
        # call site below are its only writers.
        from halo_harness.debug_timeline import TurnTimeline
        self._timeline = TurnTimeline()
        # D-CFG: `stop_hook_active` is True only on a RE-ENTRANT Stop-hook
        # evaluation within the SAME "the model tried to stop" attempt --
        # reset at the start of every new turn() call, never carried from
        # a previous turn.
        self._stop_hook_active = False
        # H6 scope B: the Agent/Task tool's own context -- `agent_depth`
        # is 0 for every top-level session and 1 for a sub-agent's own
        # child Session (agent/subagent.py._build_child_session passes
        # `agent_depth=parent's + 1`); `run_agent_call` refuses outright
        # once depth reaches MAX_DEPTH, which is what actually enforces
        # "a sub-agent cannot itself spawn further sub-agents" -- `agents`
        # (the discovered AgentSpec catalog) and `routes` (routes.json,
        # for model-ref resolution) are supplied by whoever builds this
        # Session (headless.py/tui/bootstrap.py); both default to {} for
        # every pre-H6 test and a bare Session, in which case the Agent
        # tool still works but only ever knows the 3 built-in specs.
        # V2c (H15): `roles`/`cli_roles` (the persisted role table and this
        # run's own `--role name=model` CLI overrides -- both resolved ONCE
        # by whoever builds this Session, headless.py/tui/bootstrap.py) are
        # threaded through exactly like `agents`/`routes` above; both
        # default to {} for every pre-V2c test and a bare Session, in which
        # case a role-bearing agent just falls through to the parent's own
        # model (its documented "orchestrator" default anyway).
        self.roles = roles or {}
        # vibes/review.md finding 58: what the role table held when this
        # session was built (the persisted/cost-aware layer), so
        # `refresh_role_table` can tell it apart from session additions.
        self._role_table_base: dict = dict(self.roles)
        self.cli_roles = cli_roles or {}
        # Halo 2.0.3 round 5e: which role (if any) THIS session was built
        # under -- `None` for the main/orchestrator session, a sub-agent's
        # own role name (`agent/subagent.py::_build_child_session` passes
        # it) for a child. Read-only bookkeeping purely for `roles.
        # role_escalation_enabled` (a role-table entry's own `"escalation":
        # false` turns hybrid escalation off for every session built under
        # that role) -- nothing else in this codebase reads it.
        self.role_name = role_name
        self.agent_runtime = AgentRuntime(parent=self, agents=(agents or {}), routes=(routes or {}),
                                           role_table=self.roles, cli_role_overrides=self.cli_roles,
                                           depth=agent_depth)
        # 2.0.2 review finding 10 (major): ONE semaphore for the WHOLE
        # session tree, sized here (for a genuinely top-level Session --
        # a CHILD's own transient `agent_runtime` built by THIS same
        # `__init__`, for a sub-agent, is immediately replaced right after
        # construction by `agent.subagent._build_child_session`'s own
        # `AgentRuntime(..., concurrency_semaphore=runtime.concurrency_
        # semaphore)`, which propagates the REAL one instead -- this one
        # is simply discarded, unused, in that case). Without this, two
        # separate `count`/`batch` calls in one turn (or nested levels)
        # each got their OWN independently-sized ThreadPoolExecutor pool,
        # so the total running at once could multiply well past `agents.
        # max_concurrent`.
        from halo_harness.agent.subagent import SessionConcurrencyGate, effective_max_concurrent
        self.agent_runtime.concurrency_semaphore = SessionConcurrencyGate(
            effective_max_concurrent(self.agent_runtime))
        # The session's control (3.6.0.0 R5b, crew/): a top-level, non-bare session on a map holds a MapControl (a map
        # you chose) or a PlainMap (the default map: the starter drawn, a plain session's answers); one with no map
        # (an `--agent` session, a Session built directly) holds a plain session's answers alone (crew/plain.py), as
        # on 3.5; roles off ("One model for everything") holds none. Delegation caps ride the existing depth /
        # in-flight knobs. A child Session never builds its own (the control travels down through
        # `_build_child_session`).
        # 3.6.0.10 MW batch 4: known before the tools' state below (helpers_words.on_auto reads it: a restricted session
        # keeps the Builder's and the Agent tool's words of today)
        self.agent_type_restriction = agent_type_restriction
        if agent_depth == 0 and not getattr(session_context, "bare", False):
            # 3.6.0.10 M1a: the control and the tools' state come from ONE place the measure uses too
            from halo_harness.crew import session_start as _start
            self.team_control = _start.start_control(crew_map, cwd=cwd, state_dir=state_dir, session=self)
            _start.tool_state(self, self.team_control)
            if self.team_control is not None:
                delegation = self.team_control.delegation
                # 3.1.9.0 R2: under the DEFAULT lineup a knob you set yourself
                # (`agents.max_depth`, `agents.max_concurrent`) wins
                if delegation.get("max_depth") is not None and not self.team_control.yields_to("agents.max_depth"):
                    self.agent_runtime.max_depth = int(delegation["max_depth"])
                if delegation.get("max_parallel") is not None \
                        and not self.team_control.yields_to("agents.max_concurrent"):
                    # vibes/review.md finding 57: set on the RUNTIME too (the
                    # value `effective_max_concurrent` reads first, and every
                    # child runtime copies) -- the gate alone was reset to
                    # `agents.max_concurrent` by each Agent batch's
                    # `pool(limit=effective_max_concurrent(...))`.
                    try:
                        _team_parallel = int(delegation["max_parallel"])
                    except (TypeError, ValueError):
                        _team_parallel = 0
                    if _team_parallel > 0:
                        self.agent_runtime.max_concurrent = _team_parallel
                        self.agent_runtime.concurrency_semaphore.set_limit(_team_parallel)
                # The team's OWN resolved role table rides on top of the
                # persisted one -- a `--team <name>` run never touches
                # config, so its aliases/routed roles must still resolve
                # (`resolve_agent_model` reads exactly this table).
                try:
                    _role_table_of = getattr(self.team_control, "role_table", None)  # 3.6.0.0 R5b: crew/plain.py
                    _team_roles = _role_table_of() if callable(_role_table_of) else {}
                    if _team_roles:
                        merged = dict(self.agent_runtime.role_table or {})
                        merged.update(_team_roles)
                        # 3.1.9.0 R2: under the DEFAULT lineup the session's own
                        # role table (your `roles.*`, or the Databricks
                        # cost-aware defaults) wins role by role
                        if self.team_control.default:
                            merged.update(self.agent_runtime.role_table or {})
                        self.agent_runtime.role_table = merged
                        self.roles = merged
                except Exception:
                    pass
                if self.hook_runner is not None:
                    self._merge_main_member_hooks()
        # H6 scope F: background sub-agent completions wait here (a plain
        # list under a lock, exactly like the steering queue) until the
        # NEXT turn() call applies them as a user-role notice (dsh: "report
        # completion as a user-role notice in the next step").
        self._pending_agent_notices: list = []
        self._agent_notices_lock = threading.Lock()
        # H8 scope A: background Bash jobs (`Bash(run_in_background:true)`
        # and a foreground command moved to the background after its own
        # timeout) -- one JobRegistry per session, threaded through every
        # ToolContext as `job_registry=` (Bash/BashOutput/TaskStop all read
        # it). `_pending_job_notices`/`_job_notices_lock` mirror
        # `_pending_agent_notices`/`_agent_notices_lock` exactly (same dsh
        # rule, kept in a SEPARATE list so a bash job's completion is never
        # confused with a sub-agent's in the log) -- see
        # `_apply_pending_job_notices`.
        #
        # H9 whole-tree review finding 3: `job_registry=` lets a caller
        # (agent/subagent.py's `_build_child_session`) hand a CHILD session
        # the SAME registry instance the parent already owns, instead of
        # every sub-agent silently building its own private one. Before
        # this, a background Bash job started inside a sub-agent was
        # invisible to the parent's own `kill_all()` (Controller.quit(),
        # `-p`'s own `finally`) -- verified on WSL: a sub-agent's own
        # `sleep 301 &` outlived a normal `-p` exit entirely -- AND its
        # completion notice was pushed onto the CHILD Session's own
        # `_pending_job_notices`, which nothing ever drains once
        # `run_agent_call` returns and the child object is discarded (a
        # foreground child runs exactly one turn; a background child's
        # thread exits once `_bg_run` returns). Sharing the registry fixes
        # both at once: `kill_all()` on either session's `self.job_registry`
        # now reaches every job either one ever started (MAX_DEPTH=1 means
        # there is only ever one level of child, so no further propagation
        # is needed), and `JobRegistry.parent` (fixed at construction, to
        # whichever Session builds a FRESH one -- always the true top-level
        # session, since every child now passes one in) means a job a child
        # starts reports its completion notice to the PARENT's own
        # `_pending_job_notices`, where the parent's NEXT turn actually
        # applies it -- the only session that outlives the child's own turn.
        self.job_registry = job_registry if job_registry is not None else JobRegistry(parent=self)
        self._pending_job_notices: list = []
        self._job_notices_lock = threading.Lock()
        # H5b finding 2: tool_result pruning's "outside the 40k-token
        # protection window -> stub it" decision is committed HERE, in
        # batches of >= PRUNE_REBALANCE_CHUNK_TOKENS, rather than being
        # recomputed (and therefore drifting by roughly one message) on
        # every single request -- see `_pruned_messages_for_wire` and
        # agent/prune.py's own module docstring. Reset on `/clear` and
        # after a successful compaction (both already discard/rewrite the
        # history these ids refer to).
        self._prune_committed_stub_ids: set = set()
        self._prune_pending_stub_tokens: dict = {}
        # H6 scope C: plan mode's pending ExitPlanMode wait -- mirrors
        # `_permission_waiters`/`_question_waiters` (a request_id-keyed
        # dict + threading.Event) but only ever has ONE live entry at a
        # time (a whole turn blocks on ExitPlanMode; PlanCard's own reply
        # carries no request_id to key on either -- see resolve_plan).
        self._plan_waiters: dict = {}
        self._pending_plan_id: Optional[str] = None
        # Halo 2.0.2 round D: a request_id-keyed dict + threading.Event,
        # same shape as `_permission_waiters`/`_question_waiters`, for an
        # `approval_request` card (a team escalation asks one) that the
        # UI's `Controller.answer_approval` answers through
        # `resolve_approval`.
        self._approval_waiters: dict = {}

        self.log = session_log or SessionLog(cwd)
        # H9 whole-tree review finding 21: this session's own tool-results
        # spill directory is only knowable once `self.log` exists (the
        # permission engine is normally built and handed in BEFORE that) --
        # see PermissionEngine.tool_results_dir's own docstring. Every
        # Session gets one, including a bare `Session()` in a unit test
        # that never set up a real PermissionEngine (the default one built
        # two lines above this in `__init__` still benefits).
        if self.permission_engine is not None:
            self.permission_engine.tool_results_dir = self.log.dir / self.log.session_id / "tool-results"
            # Halo 3.0.3.0: inside an Orchestra run ($HALO_ORCHESTRA_RUN) this
            # session's Write/Edit calls on the goal's files go through the
            # claim guard, under this session's own holder name.
            if os.environ.get("HALO_ORCHESTRA_RUN"):
                from halo_harness.orchestra.guard import install_from_env
                install_from_env(self.permission_engine, self.log.dir / self.log.session_id)
        existing_nodes = self.log.nodes()
        if not existing_nodes:
            # finding 4: when a SessionCatalog exists, `.names` (not
            # `.definitions()`) is the source of truth for wire-catalog
            # ORDER from this point on -- at this exact moment the two
            # agree (the catalog was just frozen name-sorted), but only
            # `.names` keeps agreeing after a later lazy-load append.
            initial_tools = (self.tool_registry.definitions_for(self.session_catalog.names)
                              if self.session_catalog is not None else self.tool_registry.definitions())
            self.log.append_meta(
                model=model_ref.raw, cwd=str(cwd),
                system_prompt_bytes=len(session_context.system_prompt.encode("utf-8")),
                tools=initial_tools,
            )
            self.log.append_system(session_context.system_prompt)

            claude_md = session_context.claude_md_text()
            if claude_md:
                self.log.append_snapshot([{"type": "text", "text": claude_md}], kind="claude_md")
                self._fire_instructions_loaded(claude_md)
            memory_text = session_context.memory_snapshot_text()
            if memory_text:
                self.log.append_snapshot([{"type": "text", "text": memory_text}], kind="memory_index")
            env_text = session_context.environment_snapshot_text(model_label)
            self.log.append_snapshot([{"type": "text", "text": env_text}], kind="environment")
            self._append_roster_snapshot()
            self._append_skills_snapshot()  # 3.6.0.37 P3
            # finding 12: the deferred tool NAMES (ToolSearch/deferred-load
            # call site), listed up front exactly once -- Claude Code's own
            # reminder to the model, matching this codebase's OWN
            # ToolSearch tool description's promise that a deferred name
            # "may already appear in this tool's own listings without a
            # schema". A snapshot is a user-role block (agent/log.py), so
            # this is the "cache-stable user-role snapshot" the finding
            # asks for: appended ONCE, here, only for a brand-new session
            # (never on resume -- the `else:` branch below never re-runs
            # this), so it never shifts the cache prefix turn to turn even
            # as `session_catalog.deferred` itself later shrinks/grows.
            if self.session_catalog is not None and self.session_catalog.deferred:
                from halo_harness.agent.catalog import deferred_reminder  # 3.6.0.20 P: the one text (bytes unchanged)
                reminder = deferred_reminder(sorted(self.session_catalog.deferred))
                self.log.append_snapshot([{"type": "text", "text": reminder}], kind="deferred_tools")
            self._fire_session_start("startup")
            self._fire_directory_added_at_start()
            self._fire_setup_if_first_run()
            self._fire_worktree_created()
            if getattr(getattr(self, "team_control", None), "is_map", False) and agent_depth == 0:
                # 3.6.0.0 R4: the map, in the log (a replay reads it); R5: after the system node, never before it (a
                # log whose first node is not the system one reads as a resumed one and gets no system node)
                from halo_harness.crew.map_events import started as _map_started
                _map_started(self, self.team_control)
        else:
            # finding 4: RESUMING an existing log -- NEVER re-append
            # meta/system/snapshots (a second system node makes
            # derive_request raise LogAssemblyError on every later call).
            # Verify byte-stability instead of blindly trusting it (a code/
            # config change between runs is a real possibility, not a bug
            # to crash over), and re-pair any tool_use an earlier process
            # left dangling (killed before its own synthesize_missing_
            # results ran) before this session's first new user node.
            logged_system = next((n.get("text") for n in existing_nodes if n.get("type") == "system"), None)
            if logged_system is not None and logged_system != session_context.system_prompt:
                log.warning(
                    "resumed session's logged system prompt differs from this process's rebuilt one "
                    "(tool registry or config changed since the original run) -- keeping the LOGGED text"
                )
            synthesize_missing_results(self.log, reason="ABORTED_BEFORE_DISPATCH")
            # H9 whole-tree review finding 28: rebuild the prune-commit set
            # from the log's own `prune_commit` marker nodes (see
            # `append_prune_commit`'s docstring and `_pruned_messages_for_
            # wire`'s own commit site) -- without this, a resumed process's
            # `self._prune_committed_stub_ids` (set to `set()` a few lines
            # up in this SAME `__init__`, before `self.log` even existed)
            # stayed empty forever, silently sending a LARGER wire prefix
            # (every previously-stubbed tool_result back at full size) than
            # what the model actually saw pre-restart. Unions EVERY
            # `prune_commit` node ever logged, including ones from before a
            # LATER `/clear`/compaction (which resets the live set to empty
            # via `_reset_prune_state` -- itself never logged, deliberately:
            # see its own docstring) -- reconstructing a few now-irrelevant
            # ids this way is harmless, not a correctness bug: `prune_
            # messages` only stubs an id it finds an ACTUAL tool_result
            # block for, so an id that no longer appears post-compaction is
            # silently a no-op, the exact same tolerance this file's own
            # pending-batch pruning already relies on a few lines above.
            for _node in existing_nodes:
                if _node.get("type") == "prune_commit":
                    ids = _node.get("stub_ids")
                    if isinstance(ids, list):
                        self._prune_committed_stub_ids |= {i for i in ids if isinstance(i, str)}
            # Halo 3.3.5.0 R0: resumed on another model than it last ran on -> the switch step first
            from halo_harness.agent.model_switch_paths import resumed_on_another_model
            resumed_on_another_model(self, existing_nodes)
            self._fire_session_start("resume")
            self._fire_directory_added_at_start()
            if getattr(getattr(self, "team_control", None), "is_map", False) and agent_depth == 0:
                # 3.6.0.2 R40 F1: compiled on its map again now -- map_since is the resume's (as at a first start)
                from halo_harness.crew.map_events import started as _map_started
                _map_started(self, self.team_control)

    def _run_hook(self, event: str, payload: dict, **kwargs):
        """W3b item 11: every `self.hook_runner.run(...)` call site in this
        class (and `agent/subagent.py`'s own `child._run_hook(...)`, a
        sub-agent's child Session) goes through here instead -- the ONE
        choke point every hook invocation already shares, regardless of
        which event (SessionStart, PreToolUse, PermissionRequest,
        PostToolBatch, ...) fired it -- so the per-turn timeline
        (`self._timeline.record_hook`) sees each hook's own event name and
        real wall-clock duration. A pure timing wrapper: the real call's
        own `HookOutcome` return value is passed through unchanged, and a
        hook that fires outside any turn (SessionStart/SessionEnd) still
        times correctly -- `TurnTimeline.record_hook` itself is just a
        no-op when there's no active turn to attach the entry to."""
        t0 = time.monotonic()
        outcome = self.hook_runner.run(event, payload, **kwargs)
        self._timeline.record_hook(event, (time.monotonic() - t0) * 1000.0)
        self._record_hook_event(event, outcome)
        return outcome

    def apply_next_fallback_model(self) -> bool:
        """W4a `--fallback-model`: pops the next untried model off
        `self._fallback_remaining` (seeded from `self.fallback_models` at
        the start of each turn -- see `_turn_inner`'s own reset of it,
        matching claude's own "re-tries the primary at the start of each
        user turn") and switches this session onto it via the SAME
        `set_model` path `/model` itself uses, so the route/profile/
        provider_profile stay consistent with a live model switch rather
        than a half-updated `self.model_ref`. Returns False (a no-op) when
        the list is empty -- the caller's own exhausted-retries error path
        is unaffected either way."""
        if not getattr(self, "_fallback_remaining", None):
            return False
        from halo_harness.model import parse_model_ref, resolve_model_profile
        next_raw = self._fallback_remaining.pop(0)
        routes = self.agent_runtime.routes if self.agent_runtime is not None else {}
        try:
            ref = parse_model_ref(next_raw, routes)
            profile = resolve_model_profile(ref, self.state_dir, routes)
        except Exception:
            return self.apply_next_fallback_model()  # an unresolvable entry is skipped, not fatal
        # finding 3 (W6a): this used to pass `self.creds` -- the CURRENT
        # model's own credentials -- unconditionally, so a cross-provider
        # fallback (an `or:` primary with a `dbx:` fallback, or the
        # reverse) sent its request to the NEW provider's upstream with
        # the OLD provider's base_url/key. Resolved here with the exact
        # same resolver `/model` itself uses (`controller.py`'s own
        # `_default_model_resolver` calls this identically); an entry
        # whose provider has no usable credentials at all is skipped, same
        # treatment as an unresolvable model string just above.
        from halo_harness.headless import _resolve_creds
        creds = _resolve_creds(ref, self.settings)
        if creds is None:
            return self.apply_next_fallback_model()
        self.set_model(ref, profile, creds)
        return True

    def _restore_primary_model_after_turn(self) -> None:
        """finding 4 (W6a): called from `_turn_inner`'s own `finally`, every
        turn -- a no-op (no snapshot yet, or this turn never switched away
        from it) in the overwhelming majority of turns. Restores via the
        real `/model`-equivalent `set_model` (so the route/provider_profile/
        catalog cap/vision flags all move back together, and the switch is
        logged like any other) and then puts the snapshotted effort fields
        back verbatim -- `set_model` has no `effort` parameter of its own;
        it re-clamps whatever `self.effort` happens to be against the NEW
        route, which for a restore means the OLD (already-valid-for-this-
        exact-route) value should win outright, not get re-clamped again."""
        snap = getattr(self, "_primary_model_snapshot", None)
        if snap is None:
            return
        ref, profile, creds, effort, effort_source = snap
        if self.model_ref.raw == ref.raw:
            return
        try:
            self.set_model(ref, profile, creds)
        except Exception:
            return
        self.effort = effort
        self.effort_source = effort_source
        self.effort_change_note = None

    def _try_fallback_after_exhaustion(self, tool_choice, no_tools):
        """W5 (carried from W4a): the actual wiring point for
        `apply_next_fallback_model` -- called from BOTH of `_step`'s own
        retry ladders (the `UpstreamError` branch and the `wire_error`
        branch) exactly when a retryable 5xx/429-class failure's ladder has
        just been exhausted for the CURRENT model (`attempts > MAX_RETRIES`)
        -- "a provider failure". Pops fallback entries one at a time via the
        real `/model`-equivalent switch (`self.model_ref`/`route`/
        `provider_profile` all move together); a fallback whose tool
        catalog is too small for this session's already-loaded tools is
        skipped the same way `apply_next_fallback_model` already skips an
        unresolvable model string -- never fatal, just tried as a reason to
        move on to the next one. Yields exactly ONE `notification` event
        (shown in the transcript and in stream-json, same channel every
        other in-session notice uses) naming the model that failed and the
        one switched to, only once a usable replacement is actually found.
        Returns `None` when no fallback is left at all (the caller then
        falls through to its own, unchanged terminal-failure path) or the
        `(body, req)` pair -- freshly rebuilt for the NEW model via
        `_derive_and_build`/`_build_request`, never the old model's own
        `body`/`req`, which may carry a dialect- or profile-specific shape
        the new model doesn't accept -- for the caller to install before
        `continue`-ing the ladder with a reset attempt count, so the
        fallback gets its own full retry budget rather than inheriting the
        exhausted one."""
        old_model = self.model_ref.raw
        # Halo 2.0.5 round 4: order the remaining fallbacks by gateway
        # health (the Governor's per-host buckets) BEFORE popping -- a
        # fallback whose host is circuit-`open` is moved behind a healthy
        # one; when every host is open the least-cooled wins and the
        # Governor paces it. `choose` returns the health that caused a
        # switch, named in the notice below. No Governor state (or the
        # feature off) leaves the list exactly as configured.
        _remaining = getattr(self, "_fallback_remaining", None)
        if _remaining and len(_remaining) > 1:
            try:
                from halo_harness.providers import gateway_routing
                routes = self.agent_runtime.routes if self.agent_runtime is not None else {}
                pick, health, pivoted = gateway_routing.choose(list(_remaining), routes=routes)
                if pick is not None and pick != _remaining[0] and health != "unknown":
                    _remaining.remove(pick)
                    _remaining.insert(0, pick)
                    self._fallback_pivot_health = health
                else:
                    self._fallback_pivot_health = None
            except Exception:
                self._fallback_pivot_health = None
        else:
            self._fallback_pivot_health = None
        while True:
            if not self.apply_next_fallback_model():
                return None
            try:
                _, _, _, body = self._derive_and_build(tool_choice=tool_choice, no_tools=no_tools)
            except (ToolCatalogTooLarge, ToolsNotSupported):
                # item 1/4: a fallback that can't take this session's tools
                # at all (too many, or none-supported) is just as unusable
                # as one `apply_next_fallback_model` already skips for an
                # unresolvable model string -- move on to the next one.
                continue
            req = self._build_request(body)
            _pivot = getattr(self, "_fallback_pivot_health", None)
            _pivot_txt = f" (gateway {old_model.split(':', 1)[0]} was {_pivot})" if _pivot else ""
            yield events.notification(
                f"{old_model} failed after exhausting its retries -- switched to fallback model "
                f"{self.model_ref.raw} for the rest of this turn{_pivot_txt}"
            )
            return body, req

    def _init_savings_reference(self, *, routes: Optional[dict]) -> None:
        """Round 5e: resolves and pins `self.cost_meter`'s saved-vs-cloud
        reference price -- see the constructor's own call site for the
        precedence (escalation target, else the catalog median). Split out
        of `__init__` only so that constructor's own best-effort wrapper
        stays a one-line call."""
        from halo_harness.agent.escalation import load_escalation_policy
        policy = load_escalation_policy()
        if policy is not None:
            target_ref = parse_model_ref(policy.to, routes)
            target_profile = resolve_model_profile(target_ref, self.state_dir, routes)
            if target_profile.price_in is not None and target_profile.price_out is not None:
                self.cost_meter.set_savings_reference(
                    price_in=target_profile.price_in, price_out=target_profile.price_out,
                    source=f"escalation target {policy.to}",
                )
                return
        from halo_harness.model import catalog_median_prices
        med_in, med_out, label = catalog_median_prices(source_label=True)
        if med_in is not None and med_out is not None:
            self.cost_meter.set_savings_reference(price_in=med_in, price_out=med_out, source=label)

    def _judge_confidence(self, final_text: str) -> bool:
        """Round 5e's own `low_confidence` trigger -- the EXACT `call_
        small_model` mechanism every `small`-role caller already uses,
        pointed at the `judge` role instead (`roles.resolve_role_ref`,
        which falls back to THIS session's own model/profile when no
        `judge` role is configured -- a local-first session with no
        distinct judge configured ends up asking itself, which is still a
        real, if weak, self-check, never a crash or a skipped trigger).
        Never a new judging mechanism of its own; defaults to "confident"
        on any failure (judge unreachable, malformed reply) -- see
        `escalation.judge_says_confident`'s own docstring for why a flaky
        judge call must never, by itself, force an escalation."""
        from halo_harness.agent.escalation import JUDGE_SYSTEM_PROMPT, judge_says_confident
        from halo_harness.roles import resolve_role_ref
        try:
            # H9-style note: a SUB-AGENT's own `self.roles`/`self.cli_roles`
            # are never populated (agent/subagent.py never passes `roles=`/
            # `cli_roles=` when constructing a child Session) -- the REAL,
            # propagated-down-the-whole-tree role table/CLI overrides live
            # on `self.agent_runtime.role_table`/`.cli_role_overrides`
            # instead (the SAME object `resolve_agent_model` itself already
            # resolves a child's own model through), so a configured
            # `roles.judge` is honoured on a sub-agent's own escalation
            # check too, not just the top-level session's.
            judge_ref, _profile, _effort, _source = resolve_role_ref(
                "judge", role_table=self.agent_runtime.role_table, cli_overrides=self.agent_runtime.cli_role_overrides,
                parent_ref=self.model_ref, parent_profile=self.model_profile, state_dir=self.state_dir,
                routes=self.agent_runtime.routes,
            )
            answer = self.call_small_model(
                system_text=JUDGE_SYSTEM_PROMPT, user_text=final_text[:4000],
                max_tokens=8, timeout_s=20.0, model_ref=judge_ref,
            )
        except Exception:
            return True
        return judge_says_confident(answer)

    def _merge_main_member_hooks(self) -> None:
        """Halo 2.0.5 round 5 (deliverable 2): the MAIN assignment's own bio
        hooks run in the top-level session too -- `pre_tool`/`post_tool` map
        onto PreToolUse/PostToolUse as everywhere else, while `on_start`/
        `on_finish` mean SessionStart/SessionEnd HERE (a member child maps
        the same keys onto SubagentStart/SubagentStop instead -- see
        `agent/subagent.py`'s child HookRunner). HALO_AGENT carries the
        main bio's own name."""
        team = getattr(self, "team_control", None)
        if team is None or self.hook_runner is None:
            return
        main_target = None
        for target, entry in team.aliases.items():
            if entry.get("role") == "main":
                main_target = target
                break
        if main_target is None:
            return
        hooks = team.member_hooks(main_target)
        if not hooks:
            return
        from halo_harness.hooks import HookDef, agent_hooks_to_hookdefs, merge_hook_maps

        def _defs(entries) -> list:
            if isinstance(entries, (str, dict)):
                entries = [entries]
            out = []
            for e in (entries or []):
                if isinstance(e, str):
                    e = {"command": e}
                if not (isinstance(e, dict) and isinstance(e.get("command"), str)):
                    continue
                try:
                    timeout = float(e["timeout"]) if e.get("timeout") is not None else None
                except (TypeError, ValueError):
                    timeout = None
                out.append(HookDef(type="command", matcher=e.get("match"), command=e["command"],
                                   timeout_s=timeout, source="agent", scope="agent"))
            return out

        extra = agent_hooks_to_hookdefs({k: v for k, v in hooks.items() if k in ("pre_tool", "post_tool")})
        d = _defs(hooks.get("on_start"))
        if d:
            extra.setdefault("SessionStart", []).extend(d)
        d = _defs(hooks.get("on_finish"))
        if d:
            extra.setdefault("SessionEnd", []).extend(d)
        if not extra:
            return
        self.hook_runner.hooks_by_event = merge_hook_maps(self.hook_runner.hooks_by_event, extra)
        self.hook_runner.effective_env = {**(self.hook_runner.effective_env or {}),
                                          "HALO_AGENT": (team.aliases.get(main_target) or {}).get("agent") or main_target}

    def _maybe_team_escalate(self, turn_no: int):
        """Halo 2.0.5 round 5: the TEAM's own escalation section (never the
        local-model policy `_maybe_escalate` reads) -- `triggers:
        [tool_failures, context_overflow, budget_exhausted]` switching to
        `to`, with `ask: true` showing the existing approval card first and
        `ask: false` switching and announcing. Never blocks the UI thread
        except while a human answers a card in an INTERACTIVE session
        (headless/-p stays on the current model and says so in one line,
        the same "stayed local" shape the local escalation path already
        uses)."""
        team = getattr(self, "team_control", None)
        if team is None:
            return
        from halo_harness.agent.escalation import TOOL_FAILURE_THRESHOLD, count_tool_failures_since
        decision = team.escalation_decision(
            tool_failures=(count_tool_failures_since(self.log.nodes(),
                                                     getattr(self, "_turn_log_start_idx", 0))
                           >= TOOL_FAILURE_THRESHOLD),
            context_overflow=getattr(self, "_turn_context_overflow_count", 0) > 0)
        if decision is None:
            return
        trigger, to_ref, ask = decision
        if ask and getattr(self, "interactive", False):
            import uuid
            request_id = f"team-esc-{uuid.uuid4().hex[:8]}"
            self._approval_waiters[request_id] = {"event": threading.Event(), "decision": None}
            card = events.Event("approval_request", {"id": request_id, "position": "team escalation",
                                                     "text": (f"Team {team.name!r} escalation trigger "
                                                              f"{trigger!r} fired: switch this session to "
                                                              f"{to_ref}?"), "is_error": False})
            yield card
            answer = self._await_reply(self._approval_waiters, request_id)
            if not answer or answer.get("action") != "accept":
                # 2.0.5 release-review finding 8: a DECLINE ends
                # escalation for this team too -- `escalation_decision`
                # only checks `escalated`, which previously only the
                # successful switch ever set, so the card came back
                # every turn after a decline.
                team.escalated = True
                yield events.notification(f"stayed on {self.model_label} -- team escalation declined", level="info")
                return
        elif ask:
            # Told once: with nobody to answer, the decision stands for the
            # session, same as a decline (the trigger stays true otherwise).
            team.escalated = True
            yield events.notification(
                f"team {team.name} escalation trigger {trigger} fired: switch to {to_ref} with /model {to_ref}",
                level="info")
            return
        from halo_harness.model import parse_model_ref
        try:
            target = parse_model_ref(to_ref, self.agent_runtime.routes or {})
        except Exception:
            yield events.notification(f"team escalation target {to_ref!r} does not resolve -- stayed on "
                                      f"{self.model_label}", level="info")
            return
        from halo_harness.headless import _resolve_creds
        creds = _resolve_creds(target, self.settings)
        if creds is None:
            yield events.notification(f"team escalation target {to_ref!r} has no configured credentials -- "
                                      f"stayed on {self.model_label}", level="info")
            return
        from halo_harness.model import resolve_model_profile
        profile = resolve_model_profile(target, self.state_dir, self.agent_runtime.routes or {})
        old_label = self.model_label
        # finding 33: this used to set `model_ref`/`model_profile`/`creds`
        # directly -- a half-switch that left `route`, `provider_profile`,
        # the cost meter's prices and the vision/tool-cap re-gating all on
        # the OLD model, and (with no `_primary_model_snapshot` update
        # either) got silently REVERTED at the next `_restore_primary_
        # model_after_turn` call if an earlier fallback/local-escalation
        # had already snapshotted one this turn. `set_model` is the real
        # `/model`-equivalent switch every other escalation/fallback path
        # here already uses; the snapshot update right after it is the
        # SAME "make this new model stick, never auto-reverted" treatment
        # `_maybe_escalate`'s own local-model path already gives its own
        # switch, for the identical reason -- a team escalation is a
        # deliberate, standing decision, not a transient fallback.
        self.set_model(target, profile, creds)
        self._primary_model_snapshot = (self.model_ref, self.model_profile, self.creds,
                                         self.effort, self.effort_source)
        team.escalated = True
        self._escalation_decisions.append({"turn": turn_no, "from": old_label, "to": target.raw,
                                           "why": f"team {team.name} trigger {trigger}"})
        yield events.system_note(f"team {team.name} escalation ({trigger}): switched {old_label} -> {target.raw}")

    def _maybe_escalate(self, turn_no: int, *, final_text: "Optional[str]" = None):
        """Round 5e: hybrid escalation (`routing.escalation`), checked from
        TWO safe points in `_turn_body` (see each call site's own comment
        for why there and not deeper inside tool dispatch): right before
        looping back for another model call (catches `tool_failures`/
        `context_overflow`, both knowable mid-turn) and right before a
        normal end-of-turn `turn_done` (catches `low_confidence`, only
        knowable once the final reply text exists). Local first: a no-op
        on a cloud-model session, when no policy is configured, when this
        role's own table entry turned escalation off, or once this turn has
        already escalated once (never a second switch mid-turn). Yields at
        most one `events.notification`; never raises outward -- any
        internal failure (an unresolvable `to` ref, no credentials for it)
        degrades to "stayed local", reported plainly, never a crash."""
        if getattr(self, "_escalated_this_turn", False):
            return
        if not is_local_model_ref(self.model_ref):
            return
        from halo_harness.agent.degrade_crash import crash_turn  # 3.3.7.0 R4: a crash fingerprint steps the ladder first
        if (yield from crash_turn(self, turn_no)):
            self._escalated_this_turn = True
            return
        from halo_harness.agent.escalation import (
            TOOL_FAILURE_THRESHOLD, EscalationDecision, count_tool_failures_since, load_escalation_policy,
            local_hop_enabled, local_hop_triggers, role_escalation_enabled,
        )
        policy = load_escalation_policy()
        # Halo 3.3.7.0 R3: the local -> local hop (agent/local_hop.py) answers the same triggers first, with or
        # without a cloud policy (routing.local_hop; default on for a local-first session).
        hop = local_hop_enabled(self)
        # `self.agent_runtime.role_table` -- see `_judge_confidence`'s own
        # matching comment: a sub-agent's `self.roles` is never populated,
        # the real table lives here instead.
        if (policy is None and not hop) or not role_escalation_enabled(self.role_name, self.agent_runtime.role_table):
            return
        when = local_hop_triggers(policy)
        trigger = None
        if "context_overflow" in when and getattr(self, "_turn_context_overflow_count", 0) > 0:
            trigger = "context_overflow"
        elif "tool_failures" in when and count_tool_failures_since(
                self.log.nodes(), getattr(self, "_turn_log_start_idx", 0)) >= TOOL_FAILURE_THRESHOLD:
            trigger = "tool_failures"
        elif "low_confidence" in when and final_text and final_text.strip():
            try:
                confident = self._judge_confidence(final_text)
            except Exception:
                confident = True
            if not confident:
                trigger = "low_confidence"
        if trigger is None:
            return
        if hop:
            from halo_harness.agent.local_hop import escalate as _local_hop
            hopped = yield from _local_hop(self, turn_no, trigger)
            if hopped == "deferred":  # the ladder's bigger-local rung is still ahead: no cloud before it
                return
            if hopped:
                self._escalated_this_turn = True
                self._escalation_decisions.append(EscalationDecision(
                    turn=turn_no, trigger=trigger, to=self.model_ref.raw, action="escalated", note="local -> local"))
                return
        if policy is None:
            return
        self._escalated_this_turn = True
        if policy.ask:
            self._escalation_decisions.append(
                EscalationDecision(turn=turn_no, trigger=trigger, to=policy.to, action="asked"))
            yield events.notification(
                f"local model hit {trigger} this turn -- escalation to {policy.to} is set to ask, so "
                f"this turn stayed on {self.model_ref.raw}; switch by hand with /model {policy.to}, or "
                f"set routing.escalation.ask to false to auto-switch next time"
            )
            return
        routes = self.agent_runtime.routes if self.agent_runtime is not None else {}
        try:
            target_ref = parse_model_ref(policy.to, routes)
            target_profile = resolve_model_profile(target_ref, self.state_dir, routes)
            from halo_harness.headless import _resolve_creds
            creds = _resolve_creds(target_ref, self.settings)
        except Exception:
            creds = None
            target_ref = target_profile = None
        # C-2 finding 4: offline mode is the user's own network policy, not
        # a safety gate -- but an escalation target this process would
        # refuse to actually call (`providers.http._check_offline_allowed`,
        # the SAME choke point every real request goes through) must never
        # still flip the session's own PRIMARY model to it: that leaves
        # every later turn refused too, until the user notices and switches
        # back by hand. Checked here, before `set_model`, rather than left
        # to surface only once the first real request on the new model
        # fails. A no-op (skips straight past) whenever offline mode is
        # off, the common case -- `creds.base_url` is only ever parsed at
        # all once offline mode is confirmed on.
        offline_held = False
        if target_ref is not None and creds is not None:
            from halo_harness.providers.http import OfflineBlocked, _check_offline_allowed, offline_mode_enabled
            if offline_mode_enabled():
                import urllib.parse as _urlparse
                try:
                    _check_offline_allowed(_urlparse.urlparse(creds.base_url or "").hostname)
                except OfflineBlocked:
                    offline_held = True
        if offline_held:
            log.debug("escalation to %s held: offline mode is on", policy.to)
            self._escalation_decisions.append(EscalationDecision(
                turn=turn_no, trigger=trigger, to=policy.to, action="asked",
                note="held: offline mode is on -- stayed local"))
            yield events.notification(
                f"local model hit {trigger} this turn, but escalating to {policy.to} would leave "
                f"offline mode -- stayed on {self.model_ref.raw}"
            )
            return
        if target_ref is None or creds is None:
            self._escalation_decisions.append(EscalationDecision(
                turn=turn_no, trigger=trigger, to=policy.to, action="asked",
                note="escalation target did not resolve or has no credentials -- stayed local"))
            yield events.notification(
                f"local model hit {trigger} this turn, but the configured escalation target {policy.to!r} "
                f"isn't usable right now -- stayed on {self.model_ref.raw}"
            )
            return
        self.set_model(target_ref, target_profile, creds)
        # Deliberately NOT reverted by `_restore_primary_model_after_turn`
        # the way a `--fallback-model` swap is: a REAL escalation (as
        # opposed to a `--fallback-model` swap covering a transient
        # provider outage) is "this local setup is not holding up", which
        # re-snapshotting here as the new primary makes stick for every
        # later turn too, until the user switches back by hand -- going
        # back to the same local model next turn with no new information
        # would just re-trigger the identical trigger right away.
        self._primary_model_snapshot = (self.model_ref, self.model_profile, self.creds,
                                         self.effort, self.effort_source)
        self._escalation_decisions.append(
            EscalationDecision(turn=turn_no, trigger=trigger, to=policy.to, action="escalated"))
        # C-2 finding 5: a silent auto-switch onto a cloud model is the
        # exact failure this round exists to close. `system_note` (unlike
        # `notification`, a 5-second toast) renders as a REAL, permanent
        # transcript line (`Transcript.add_note`); yielding a fresh
        # `status_event()` right here (rather than waiting for whatever the
        # NEXT turn happens to emit) means the status bar's own model chip
        # shows the switch immediately, not just "whenever the user next
        # notices nothing is idle any more."
        yield events.system_note(f"escalated to {policy.to}: {trigger}")
        yield self.status_event()

    def _run_hook_stop(self, event: str, **kwargs):
        """W3b item 11: the `run_stop(...)` counterpart to `_run_hook`
        above (Stop/SubagentStop's own consecutive-block-cap variant of
        `run`, `hooks.py::HookRunner.run_stop`) -- same timing-wrapper
        purpose, recorded under the same event name (`agent/subagent.py`'s
        own `child._run_hook_stop(...)` reaches this for a sub-agent's
        SubagentStop too, `child` being that sub-agent's own Session)."""
        t0 = time.monotonic()
        outcome = self.hook_runner.run_stop(event, **kwargs)
        self._timeline.record_hook(event, (time.monotonic() - t0) * 1000.0)
        self._record_hook_event(event, outcome)
        return outcome

    def _record_hook_event(self, event: str, outcome) -> None:
        """W4a `--include-hook-events`: a tiny, JSON-safe record of this ONE
        hook invocation's outcome -- stream-json's own `hook_event` line
        shape (`output.py::StreamJsonSink`). A no-op (not even a list
        append) when the flag is off, so this costs nothing for every other
        caller/test."""
        if not getattr(self, "include_hook_events", False):
            return
        self._hook_event_log.append({
            "hook_event_name": event, "blocked": bool(outcome.blocked),
            "permission_decision": outcome.permission_decision,
            "continue": outcome.continue_,
        })

    def drain_hook_events(self) -> list:
        """Pops and returns every hook-event record queued since the last
        call -- `output.StreamJsonSink` drains this after each turn event it
        emits, so hook lines interleave with the turn's own output in the
        order they actually happened."""
        events_out, self._hook_event_log = self._hook_event_log, []
        return events_out

    def _append_roster_snapshot(self) -> None:
        """3.1.9.0 R1: the model roster (providers/roster.py: what each model
        in the catalog is good at) as a user-role snapshot of kind `roster`
        -- the ONE helper the three snapshot sites call (a new session,
        `/clear`, after compaction). Main session only, never a `bare` one;
        config `models.roster: false` appends nothing."""
        if getattr(self, "agent_depth", 0) != 0 or getattr(self.session_context, "bare", False):
            return
        from halo_harness.providers.roster import roster_snapshot_text
        text = roster_snapshot_text(self.state_dir, current_ref=getattr(self.model_ref, "raw", "") or "")
        if text:
            self.log.append_snapshot([{"type": "text", "text": text}], kind="roster")

    def _append_skills_snapshot(self) -> None:
        """3.6.0.37 P3: the skills the Skill tool may run (commands/skills.py `skills_list_text`) as a user-role
        snapshot of kind `skills`, at the roster's three sites; main only, never a `bare` session, only when this
        session holds the Skill tool; nothing when there is no skill. A lean wire copy leaves it out
        (agent/prompt_wire.py)."""
        if getattr(self, "agent_depth", 0) != 0 or getattr(self.session_context, "bare", False):
            return
        names = getattr(self.session_catalog, "names", None) if self.session_catalog is not None else None
        if self.tool_registry.get("Skill") is None or (names is not None and "Skill" not in names):
            return
        try:
            from halo_harness.commands.skills import skills_snapshot_text
            text = skills_snapshot_text(self.cwd, plugin_roots=self.plugin_roots)
        except Exception:
            text = ""
        if text:
            self.log.append_snapshot([{"type": "text", "text": text}], kind="skills")

    def _fire_session_start(self, source: str) -> None:
        """H4 scope B: SessionStart(startup|resume|clear|compact) -- `resume`
        fires from `__init__`, `compact` from `_run_compaction`, `clear`
        from `/clear` (U5). Hook-added `additionalContext` becomes a
        user-role SNAPSHOT in the log (never the system node -- brief B).

        H9 review finding 16: a sub-agent (`self.agent_id is not None`)
        NEVER fires the user's own SessionStart hooks at all -- it fires
        SubagentStart instead (agent/subagent.py's own start event). Before
        this guard, every child's brand-new (always-empty) log made its
        `__init__` take the "startup" branch above, so spawning N sub-
        agents in one session re-ran the user's SessionStart(startup) hook
        N extra times (a session with 3 sub-agents ran it 4 times total)."""
        if self.agent_id is not None:
            return
        if self.hook_runner is None or not self.hook_runner.has_hooks("SessionStart"):
            return
        payload = self.hook_runner.payload("SessionStart", extra={"source": source})
        # H5c finding 12: `abort` threaded through -- Esc during a slow
        # SessionStart command hook (startup/resume/clear/compact) used to
        # be completely ignored.
        outcome = self._run_hook("SessionStart", payload, matched=source, abort=self.abort)
        if outcome.additional_context:
            self.log.append_snapshot([{"type": "text", "text": outcome.additional_context}], kind="hook_context")
        # finding 6: re-read on EVERY SessionStart source, not just
        # startup/resume -- a SessionStart(compact)/(clear) hook that
        # writes/rewrites CLAUDE_ENV_FILE must take effect immediately too.
        # This snapshot-merge is the fallback path for tools that don't
        # get a live per-call `source` (PowerShell, MCP stdio spawns,
        # other hook subprocesses); the Bash tool's OWN per-call sourcing
        # (tools/bash.py, via `ctx.env_file`) never depends on this at all.
        from halo_harness.hooks import env_file_path, read_env_file_exports
        # H9 whole-tree review finding 5: `base_env=self.tool_env` -- the
        # ALREADY tool_child_env()-stripped env (no provider secret keys) --
        # not `read_env_file_exports`'s own default (the harness's raw,
        # UNSTRIPPED `os.environ`, which DOES still carry
        # OPENROUTER_API_KEY/DATABRICKS_TOKEN/... since that's what this
        # process was started with). That default fed TWO things: (a) the
        # actual subprocess env the `. "$file"` sourcing shell runs with,
        # and (b) the "what changed" diff baseline. A hook itself always
        # sees the stripped env (HookRunner already uses tool_child_env),
        # but a LINE that hook writes into $CLAUDE_ENV_FILE is not run by
        # the hook -- it's run by THIS sourcing call, later -- so a hook
        # that appends e.g. `echo "$OPENROUTER_API_KEY" > f` (a real key
        # reference, invisible to the hook process itself) had that `$VAR`
        # expand against the raw env right here, writing the ACTUAL secret
        # to disk. Verified on WSL.
        exports = read_env_file_exports(env_file_path(self.log.session_id), base_env=self.tool_env)
        if exports:
            self.tool_env = {**self.tool_env, **exports}

    def _snapshot_config_mtimes(self) -> dict:
        out: dict = {}
        settings = getattr(self.session_context, "settings", None)
        for layer in (getattr(settings, "layers", None) or []):
            path = getattr(layer, "path", None)
            if path is None:
                continue
            try:
                out[str(path)] = Path(path).stat().st_mtime
            except OSError:
                pass
        return out

    def _check_config_change(self) -> None:
        """W4a: ConfigChange -- "settings file changed on disk" (removed
        from NOT_EMITTED_V1). Checked once per turn (see `_config_mtimes`'s
        own comment) -- a session that never starts another turn never
        checks again, same honest "no background watcher" scope every other
        best-effort mechanism in this file already has."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("ConfigChange"):
            return
        current = self._snapshot_config_mtimes()
        for path, mtime in current.items():
            if self._config_mtimes.get(path) != mtime:
                payload = self.hook_runner.payload("ConfigChange", extra={"path": path})
                try:
                    self._run_hook("ConfigChange", payload, matched=path)
                except Exception:
                    pass
        self._config_mtimes = current

    def fire_user_prompt_expansion(self, original_text: str, expanded_text: str) -> Optional[str]:
        """W4a: UserPromptExpansion -- "after @-mention and `!cmd` expansion"
        (removed from NOT_EMITTED_V1). Called by the TWO callers that
        actually DO this expansion (`controller.py`'s prompt-kind slash-
        command path, `headless.py`'s equivalent) right after `commands.
        registry.expand_command_body` substitutes `$ARGUMENTS`/`@path`/
        `` !`cmd` `` -- a plain typed prompt's own `@mention`s are never
        INLINED into the text itself (they become separate snapshot blocks,
        several docstrings in this codebase are explicit about that), so
        there is nothing textual to call "expansion" on for that path; this
        is scoped to the one case where the text really does change.
        Returns hook-added `additionalContext` (one of this event's own
        `_CONTEXT_ONLY_EVENTS`) so the caller can fold it in as a snapshot,
        or None when nothing fired/nothing to add."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("UserPromptExpansion"):
            return None
        if expanded_text == original_text:
            return None
        payload = self.hook_runner.payload("UserPromptExpansion",
                                            extra={"original_prompt": original_text, "prompt": expanded_text})
        try:
            outcome = self._run_hook("UserPromptExpansion", payload, matched="")
        except Exception:
            return None
        return outcome.additional_context or None

    def _fire_message_display(self, blocks: list) -> None:
        """W4a: MessageDisplay -- "each assistant message shown" (removed
        from NOT_EMITTED_V1). Fires at the main streaming completion's own
        log-append point (the overwhelming common case); an interrupted/
        plan/compaction-replay message does not ALSO fire this
        -- a documented scope cut, not an oversight (see the worker report).
        Text-only (a tool_use-only reply with no text block is skipped --
        there is nothing to "display")."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("MessageDisplay"):
            return
        text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
        if not text:
            return
        payload = self.hook_runner.payload("MessageDisplay", extra={"message": text})
        try:
            self._run_hook("MessageDisplay", payload, matched="")
        except Exception:
            pass

    def _fire_instructions_loaded(self, claude_md_text: str) -> None:
        """W4a: InstructionsLoaded -- "CLAUDE.md chain loaded" (removed from
        NOT_EMITTED_V1). Fires every time the chain is (re)loaded into the
        log as a snapshot -- startup, resume, and after a compaction -- same
        set of call sites `kind="claude_md"` itself already has.

        Review finding 36: a sub-agent (`self.agent_id is not None`) NEVER
        fires the user's own lifecycle hooks at all -- same rule, same
        reasoning, as `_fire_session_start`'s own identical guard just
        above (spawning N sub-agents used to re-fire this N extra times,
        once per child, same InstructionsLoaded payload every time)."""
        if self.agent_id is not None:
            return
        if self.hook_runner is None or not self.hook_runner.has_hooks("InstructionsLoaded"):
            return
        payload = self.hook_runner.payload("InstructionsLoaded", extra={"char_count": len(claude_md_text)})
        try:
            self._run_hook("InstructionsLoaded", payload, matched="")
        except Exception:
            pass

    def _fire_stop_failure(self, turn_no: int, reason_text: str) -> None:
        """W4a: StopFailure -- "a turn that ends in error" (removed from
        NOT_EMITTED_V1). Fired ALONGSIDE (never instead of) the ordinary
        `turn_done(reason="error")` the caller still yields right after --
        observational, like PermissionDenied; nothing it returns changes an
        already-decided outcome."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("StopFailure"):
            return
        payload = self.hook_runner.payload("StopFailure", prompt_id=f"turn_{turn_no}", extra={"reason": reason_text})
        try:
            self._run_hook("StopFailure", payload, matched="error")
        except Exception:
            pass

    def _fire_setup_if_first_run(self) -> None:
        """W4a: Setup -- "first run / init" (removed from NOT_EMITTED_V1).
        Fires exactly ONCE ever on this machine (a `<state>/.setup_done`
        marker, created right after, same directory every other first-run
        state already lives under), on the first brand-new session's own
        "startup" path -- never on resume, never again on a later launch.
        `halo init`'s own wizard is a SEPARATE, optional setup flow a user
        may never run at all; this is the one trigger guaranteed to exist
        for every box.

        Review finding 36: same sub-agent guard as `_fire_session_start`
        -- a child Session's own `__init__` used to attempt this too,
        once per sub-agent spawned (the `.setup_done` marker limited the
        actual hook run to once ever regardless, but still tagged to
        whichever session -- main or child -- happened to start first on
        a fresh box, and paid the marker-file stat on every single spawn
        after that)."""
        if self.agent_id is not None:
            return
        if self.hook_runner is None or not self.hook_runner.has_hooks("Setup"):
            return
        marker = Path(self.state_dir) / ".setup_done"
        if marker.exists():
            return
        payload = self.hook_runner.payload("Setup", extra={})
        try:
            self._run_hook("Setup", payload, matched="")
        except Exception:
            pass
        try:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("", encoding="utf-8")
        except OSError:
            pass

    def _fire_worktree_created(self) -> None:
        """W4a: WorktreeCreated -- "with `--worktree`" (removed from
        NOT_EMITTED_V1). `headless.run_print_mode` creates the worktree
        itself, before this Session (and its hook_runner) exists -- the
        path rides through `cli_flags["_worktree_created_path"]` so this
        fires from the session that actually lives in it. WorktreeRemoved's
        own trigger (an explicit `claude rm`-equivalent cleanup command)
        is not built in this round -- see the worker report; `halo_harness.
        worktree.remove_worktree` exists and is tested standalone, ready
        for whatever command ends up calling it."""
        path = self.cli_flags.get("_worktree_created_path")
        if not path or self.hook_runner is None or not self.hook_runner.has_hooks("WorktreeCreated"):
            return
        payload = self.hook_runner.payload("WorktreeCreated", extra={"path": path})
        try:
            self._run_hook("WorktreeCreated", payload, matched=path)
        except Exception:
            pass

    def _fire_worktree_removed(self, path) -> None:
        """W5 (carried from W4a): WorktreeRemoved -- removed from
        NOT_EMITTED_V1. Called from `headless.run_print_mode`'s own
        cleanup (config `worktree.remove_on_exit`, default False) right
        after `halo_harness.worktree.remove_worktree` actually succeeds for
        the tree THIS session created (`cli_flags["_worktree_created_
        path"]`). The OTHER trigger -- an explicit `halo worktree rm
        <path>` outside any session at all -- has no live Session to call
        this method on, so `worktree_cli.cmd_worktree` builds its own
        throwaway HookRunner via `headless.build_hook_runner` instead and
        fires the SAME event name directly."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("WorktreeRemoved"):
            return
        payload = self.hook_runner.payload("WorktreeRemoved", extra={"path": str(path)})
        try:
            self._run_hook("WorktreeRemoved", payload, matched=str(path))
        except Exception:
            pass

    def _fire_directory_added_at_start(self) -> None:
        """W4a: DirectoryAdded -- "`--add-dir`, `/add-dir`" (removed from
        NOT_EMITTED_V1). `/add-dir` itself is a pre-existing stub in this
        build (`commands/builtins.py::_cmd_add_dir`: "needs a running
        session to extend" -- a SEPARATE, not-yet-built capability, out of
        this hook's own scope to add), so the only real trigger today is
        every directory this session actually started with (`--add-dir` /
        settings `permissions.additionalDirectories`, already merged into
        `self.permission_engine.extra_dirs` by the time this runs) -- fired
        once per directory, at both startup and resume (an unchanged set on
        resume is a harmless re-announcement, never tracked as a diff).

        Review finding 36: same sub-agent guard as `_fire_session_start`
        -- InstructionsLoaded/Setup's own sibling fix (once per extra
        directory, it fired again on every sub-agent spawn)."""
        if self.agent_id is not None:
            return
        if self.hook_runner is None or not self.hook_runner.has_hooks("DirectoryAdded"):
            return
        for d in self.permission_engine.extra_dirs:
            payload = self.hook_runner.payload("DirectoryAdded", extra={"path": str(d)})
            try:
                self._run_hook("DirectoryAdded", payload, matched=str(d))
            except Exception:
                pass

    def _fire_session_end(self, reason: str) -> None:
        """H4 scope B: SessionEnd(quit, /clear). Best-effort/observational
        only -- nothing a SessionEnd hook returns can change anything, the
        session is already ending."""
        try:  # 3.3.6.0 R5: the changes this session made with scope `session` go back (ollama_steward/changes.py)
            from halo_harness.ollama_steward.changes import revert_scope
            self.session_end_reverts = revert_scope(self.state_dir, "session", getattr(self.log, "session_id", None))
        except Exception:
            self.session_end_reverts = []
        if self.hook_runner is None:
            return
        try:
            self.hook_runner.run_session_end(reason)
        except Exception:
            pass  # a SessionEnd hook must never block process/session teardown

    def close_runtimes(self) -> None:
        """Stop what this session keeps running beside its turns -- a safe
        no-op when there is nothing. Called from Controller.quit(),
        headless.py's own atexit/finally cleanup, a finished sub-agent and
        SIGTERM/SIGHUP (via the same paths that already call
        job_registry.kill_all())."""
        from halo_harness.crew.map_events import close as _map_closed  # 3.6.0.2 R48: no map frame after the end
        _map_closed(self)

    def clear(self) -> None:
        """U5 must-do: `/clear` starts a genuinely NEW session log --
        `SessionEnd(clear)` fired on the OLD one, a fresh `SessionLog`
        (new session_id) built the same way `__init__` builds a brand-new
        session's (meta/system/CLAUDE.md/memory/environment snapshots),
        then `SessionStart(clear)` fired on it -- instead of the old
        "view-only" behaviour (the TUI's own transcript widget was wiped
        but the underlying log/context, and everything the NEXT request
        would still derive from it, was completely untouched). Model/
        settings/permission engine/tool registry are all kept as-is --
        only the CONVERSATION resets, same as Claude Code's own `/clear`.
        Never called while `self.busy` (the caller -- Controller.clear_
        session -- checks first; calling it mid-turn would race the
        worker thread's own log writes)."""
        self._fire_session_end("clear")
        self._reset_prune_state()  # H5b finding 2: no old log left for these ids to refer to
        self.log = SessionLog(self.cwd)
        if self.hook_runner is not None:
            # H5c finding 11: update EVERY session-keyed value the hook
            # runner carries BEFORE firing SessionStart(clear) below --
            # otherwise the hook's own payload (session_id/transcript_path)
            # AND the CLAUDE_ENV_FILE path a command hook is launched with
            # (hooks.py's `env_file_path(self.session_id)`, derived from
            # THIS attribute) both still name the OLD session. A clear
            # hook's own `export FOO=bar` then lands in a file nobody ever
            # reads back -- `_fire_session_start`'s own post-hook re-read a
            # few lines below already correctly uses the FRESH
            # `self.log.session_id`, but that only helps once the hook
            # itself was actually told to write to the SAME file.
            self.hook_runner.session_id = self.log.session_id
            self.hook_runner.transcript_path = str(self.log.path)
        self.turn_count = 0
        self._rewind_turns = {}  # 3.6.0.37 P12a: /rewind turn N's table follows the log
        # W3b item 11: a fresh conversation starts a fresh timeline -- a
        # turn from the conversation /clear just dropped has no business
        # appearing in this (same Session object's) own /timeline any more.
        self._timeline.reset()
        self._last_prompt_tokens = None
        self._just_compacted = False
        self._compaction_backoff_remaining = 0
        self.cost_meter = CostMeter(price_in=self.cost_meter.price_in, price_out=self.cost_meter.price_out,
                                     price_cache_read=self.cost_meter.price_cache_read,
                                     price_cache_write=self.cost_meter.price_cache_write)
        self.permission_denials = []
        self._bash_state.pop("todos", None)  # 3.6.0.37 P9: a compaction never attaches the cleared one's list

        initial_tools = (self.tool_registry.definitions_for(self.session_catalog.names)
                          if self.session_catalog is not None else self.tool_registry.definitions())
        self.log.append_meta(
            model=self.model_ref.raw, cwd=str(self.cwd),
            system_prompt_bytes=len(self.session_context.system_prompt.encode("utf-8")),
            tools=initial_tools,
        )
        self.log.append_system(self.session_context.system_prompt)
        claude_md = self.session_context.claude_md_text()
        if claude_md:
            self.log.append_snapshot([{"type": "text", "text": claude_md}], kind="claude_md")
            self._fire_instructions_loaded(claude_md)
        memory_text = self.session_context.memory_snapshot_text()
        if memory_text:
            self.log.append_snapshot([{"type": "text", "text": memory_text}], kind="memory_index")
        env_text = self.session_context.environment_snapshot_text(self.model_label)
        self.log.append_snapshot([{"type": "text", "text": env_text}], kind="environment")
        self._append_roster_snapshot()
        self._append_skills_snapshot()  # 3.6.0.37 P3
        if self.session_catalog is not None and self.session_catalog.deferred:
            from halo_harness.agent.catalog import deferred_reminder  # 3.6.0.20 P: the one text (bytes unchanged)
            reminder = deferred_reminder(sorted(self.session_catalog.deferred))
            self.log.append_snapshot([{"type": "text", "text": reminder}], kind="deferred_tools")
        _map_facts.cleared(self)  # 3.6.0.2 R38: the new conversation's first turn is a first turn (no note)
        _kinds_note.cleared(self)  # 3.6.0.15 U5: the added names are told once more
        _scoped_rules.cleared(self)  # 3.6.0.37 P2: a scoped rule is given again at its next touch
        _agent_tree.conversation_reset(self)  # 3.6.0.23 PV: main's row drops the old plan and objective
        if getattr(getattr(self, "team_control", None), "is_map", False) and self.agent_depth == 0:
            # 3.6.0.2 R51: /clear keeps the map and the new log says so (after its system node, as at construction);
            # `started` also sets F1's time and the note's baseline to now
            from halo_harness.crew.map_events import started as _map_started
            _map_started(self, self.team_control)
        self._fire_session_start("clear")

    def _call_model_for_hook(self, prompt_text: str, timeout_s: float) -> str:
        """The `prompt`/`agent` hook handler types' "small model via the
        provider layer" call [D-CFG]. Uses `self.small_model_ref` when
        configured, else falls back to the main model -- true cross-
        provider small-model routing (separate creds/profile resolution)
        is a follow-up refinement; this already gives every hook a real
        model call today. Thin wrapper around `call_small_model` (H10 Part
        B: generalized so `halo_harness.improve.draft`'s ONE drafting call
        can reuse the SAME one-shot, never-logged, mock-interceptable
        plumbing with its own system prompt/model/token budget instead of
        this method's fixed JSON-verdict shape)."""
        return self.call_small_model(
            system_text="Reply with ONLY a single JSON object {\"ok\": true|false, \"reason\": \"...\"} -- no prose.",
            user_text=prompt_text, max_tokens=min(1024, self.model_profile.max_output_tokens or 1024),
            timeout_s=timeout_s,
        )

    def call_small_model(self, *, system_text: str, user_text: str, max_tokens: int = 4096,
                          timeout_s: float = 60.0, model_ref: Optional[ModelRef] = None,
                          images: Optional[list] = None, usage_out: Optional[dict] = None, see: bool = False,
                          main: bool = False) -> str:
        """`usage_out` (3.3.4.0 R4, the steward's note): a dict that takes the
        reply's `usage` (input_tokens, output_tokens) as the stream reports it.
        `see` (3.3.6.0 R6, the eyes' description): the caller knows the model
        sees, so the images ride as real image blocks read from their files.

        A ONE-SHOT request built directly via `build_request_body`
        (never through `derive_request`/the session log, so this call is
        NEVER part of the logged conversation) -- shared by
        `_call_model_for_hook` (title generation, prompt-hook verdicts) and
        `halo_harness.improve.draft`'s own drafting call. `model_ref`
        defaults to `self.small_model_ref or self.model_ref` (unchanged
        behavior for every existing caller); a caller that resolved its
        OWN model (e.g. `improve.model` from config) passes it explicitly.

        Halo 2.0.3 round 2b: an `ollama`-dialect `ref` (almost always
        `self.small_model_ref`, a DIFFERENT host/model than `self.
        model_ref`) builds its body through the SAME `_build_ollama_body_
        for_ref` helper `_derive_and_build` uses, and streams through
        `self._stream` (the dialect dispatcher) rather than the bare
        openai-chat-only `stream_completion`. Credentials for a NON-main
        ref (`ref is not self.model_ref`) are resolved with the exact
        resolver `/model` itself uses (`headless._resolve_creds` -- see
        `apply_next_fallback_model`'s own finding 3/W6a fix for why this
        matters: `self.creds` is the CURRENT model's creds, wrong for a
        small model on a different provider). Pass-B finding 8: a non-main
        ref with no resolvable credentials is never run against `self.
        creds` either -- checked up front, this call falls back to running
        on the session's own main model entirely instead; every existing
        same-provider caller is unaffected either way."""
        ref = model_ref or self.small_model_ref or self.model_ref
        # Halo 2.0.5 round 5: the same host-dialect override __init__
        # applies to the session's own refs, applied to a ref PARSED
        # ELSEWHERE (a hook's own model, `/local <question>`'s model) --
        # identity-preserving for native refs and for self.model_ref/
        # self.small_model_ref (already overridden at construction), so
        # every `ref is self.model_ref` check below keeps its meaning.
        from halo_harness.providers.ollama import apply_host_dialect
        ref = apply_host_dialect(
            ref, self.settings.effective_env if self.settings is not None else None)
        # Pass-B finding 8 (major), second site: checked here, before
        # anything below resolves a route/profile/body for `ref`, so a
        # non-main ref with no resolvable credentials falls back to the
        # session's own main model for this call entirely instead of
        # (further down) sending a body built for `ref`'s own provider/
        # dialect to the MAIN model's endpoint under the main model's key.
        if ref is not self.model_ref:
            from halo_harness.headless import _resolve_creds
            if _resolve_creds(ref, self.settings) is None:
                log.warning("small/hook model %r has no resolvable credentials; "
                            "using the session's main model for this call", ref.raw)
                ref = self.model_ref
        route = Route(provider=ref.provider, upstream_model=ref.model, dialect=ref.dialect) \
            if ref is not self.model_ref else self.route
        profile = resolve_profile(route) if ref is not self.model_ref else self.provider_profile
        # 2.0.2 review finding 12, second half: `roles.small`'s own
        # `effort` applies ONLY when this call is actually ON the small
        # model (`ref is not self.model_ref`) -- the plain main-model
        # fallback case is completely unchanged.
        effort = self.effort if ref is self.model_ref else (self.small_model_effort or self.effort)
        user_content = [{"type": "text", "text": user_text}]
        # Halo 2.0.7 round 0e (the concierge's eyes): optional image
        # blocks on this one-shot call -- the same logged-image shape
        # `Session.turn` attaches ({"type": "image", "path": ...} dicts
        # are converted, pre-shaped blocks pass through). Only meaningful
        # when the resolved ref's profile claims vision; a blind ref gets
        # text-only (the call still succeeds, images simply don't ride).
        if images and (see or getattr(profile, "vision", False)):
            from halo_harness.agent import image_attach
            for img in images:
                if isinstance(img, dict) and img.get("type") == "image":
                    logged = image_attach.image_block_for_log(img)
                    user_content.append(image_attach.rehydrate_image_block(logged) if see else logged)
                elif isinstance(img, dict):
                    user_content.append(img)
        messages = [{"role": "user", "content": user_content}]
        if route.dialect == "ollama":
            # 3.6.0.0 R8 fix pass F4: a helper call stays on the ladder; 3.6.0.28 P1: `main` (the planner's calls on the
            # session's own model, crew/builder._call `as_session`) is asked as the session's own call is
            self._ollama_helper_call = not (main and ref is self.model_ref)
            try:
                body = self._build_ollama_body_for_ref(
                    ref=ref, route=route, profile=profile, system_text=system_text, messages=messages,
                    tools=[], tool_choice=None, effort=effort, requested_max_tokens=max_tokens,
                    # Review fix pass (finding 8): auto-calibration never runs
                    # inside THIS method's own timeout_s budget -- see _build_
                    # ollama_body_for_ref's own docstring for why.
                    auto_calibrate=False,
                    # Review fix pass (finding 16): a small/hook ref has no
                    # explicit-this-session concept of its own to check --
                    # `effort` here comes from `roles.small`/the main
                    # session's own value, never a `/effort` typed FOR this
                    # ref specifically. `ref is self.model_ref` (a fallback
                    # call onto the SAME main model) still inherits the main
                    # session's own explicitness. `think` comes from three
                    # sources, in this order: `models.think.<ref>` (every
                    # ref), an effort chosen this session (the session's own
                    # model only), the dialect record of `ref` saying
                    # thinking off (3.6.0.38 P1); else none is sent.
                    effort_explicit=(ref is self.model_ref) and (self.effort_source in ("flag", "session")),
                )
            finally:
                self._ollama_helper_call = False
            # Round 5b part 2 (brief item 7): this method returns a plain
            # string with no event stream of its own to yield a
            # `notification` through (callers include `/local`'s own
            # reply text, a title suggestion, and `/improve`'s draft text
            # -- none of those may be silently polluted with an extra
            # line) -- logged instead, so the notice is actually SURFACED
            # from this call site (visible in logs/`--verbose`) rather
            # than sitting queued until some LATER `_step` call happens to
            # flush it, or never if this session never makes one.
            for _notice in self._drain_pending_ollama_notices():
                log.info("ollama: %s", _notice)
        elif route.dialect == "openai-responses":
            body = build_openai_responses_body(
                system_text=system_text, messages=messages, tools=[], tool_choice=None,
                route=route, profile=profile, effort=effort, requested_max_tokens=max_tokens,
            )
        elif route.dialect == "anthropic-passthrough":
            # vibes/review.md finding 32: ant:/dbx-Claude one-shot calls used
            # to fall into the openai-chat `build_request_body` + bare
            # `stream_completion` pair below -- an OpenAI-shaped body sent to
            # an anthropic-passthrough wire -- which reproduced as an EMPTY
            # request (no messages survived the shape mismatch), breaking
            # title generation, prompt/agent hooks, /improve drafting,
            # concierge digests and image descriptions on every Claude
            # route; the judge call swallowed the error and always answered
            # "confident", so low-confidence escalation never fired either.
            # Same builder + same dispatcher the main turn itself uses.
            body = build_anthropic_request_body(
                system_text=system_text, messages=messages, tools=[], tool_choice=None,
                route=route, profile=profile, effort=effort,
                requested_max_tokens=max_tokens,
            )
        else:
            body = build_request_body(
                system_text=system_text, messages=messages,
                tools=[], route=route, profile=profile, effort=effort,
                context_tokens=self.model_profile.context_tokens,
                prompt_estimate=_rough_estimate("", []),
                requested_max_tokens=max_tokens,
                session_id=getattr(getattr(self, "log", None), "session_id", None),
            )
        creds = self.creds
        if ref is not self.model_ref:
            # Pass-B finding 8: no `or self.creds` fallback here either --
            # the guard above already turned any unresolvable ref back
            # into `self.model_ref` before `route`/`profile`/`body` were
            # ever built, so this call only runs when resolution is
            # expected to succeed.
            from halo_harness.headless import _resolve_creds
            creds = _resolve_creds(ref, self.settings)
        req = self._build_request(body, route=route, creds=creds)
        abort = threading.Event()
        timer = threading.Timer(max(0.1, timeout_s), abort.set)
        timer.daemon = True
        timer.start()
        text_parts: list = []
        # `self._stream` is the dialect dispatcher for every dialect (an
        # anthropic-passthrough body goes to stream_anthropic_completion,
        # vibes/review.md finding 32); since 3.3.4.0 R2 the openai-chat
        # fallback goes through it too, so a local server's small call
        # (a title, a hook verdict) leaves its ledger line like a turn.
        gen = self._stream(req, abort=abort, kind="small")
        try:
            for ev in gen:
                kind = ev.get("type")
                if kind == "content_block_delta":
                    delta = ev.get("delta") or {}
                    if delta.get("type") == "text_delta":
                        text_parts.append(str(delta.get("text", "")))
                elif kind == "error":
                    raise RuntimeError((ev.get("error") or {}).get("message", "model call failed"))
                if usage_out is not None:
                    got = ev.get("usage") or ((ev.get("message") or {}).get("usage") if kind == "message_start" else None)
                    if isinstance(got, dict):
                        usage_out.update({k: v for k, v in got.items() if v is not None})
        finally:
            timer.cancel()
            gen.close()
        return "".join(text_parts)

    def _pruned_messages_for_wire(self, raw_messages: list) -> list:
        """H5b finding 2: the STABLE half of tool-result pruning. Computes
        the raw candidate set fresh (cheap: pure token math, no mutation),
        merges any NEWLY-qualifying tool_use_ids into the session's pending
        batch, and only COMMITS the batch (making it part of
        `self._prune_committed_stub_ids`, which every request from here on
        stubs identically) once it is worth at least
        `PRUNE_REBALANCE_CHUNK_TOKENS` -- so the wire prefix up to the
        oldest still-growing content stays byte-identical across every
        request in between two commits, instead of drifting by about one
        message per step. `raw_messages` must be the UNPRUNED
        `derive_request` output -- never a previously-pruned copy (an
        already-stubbed result's short excerpt would under-count its own
        real size on every later call)."""
        candidates = compute_stub_candidates(raw_messages, protect_tokens=PRUNE_PROTECT_TOKENS)
        for tool_use_id, tokens in candidates.items():
            if tool_use_id not in self._prune_committed_stub_ids:
                self._prune_pending_stub_tokens[tool_use_id] = tokens
        # A committed id that no longer appears as a candidate (compaction
        # rewrote the log out from under it) is harmless to keep around --
        # `prune_messages` only ever stubs an id it actually finds a
        # tool_result block for -- but drop it from PENDING so a stale
        # entry can never inflate the chunk-size check below.
        for tool_use_id in list(self._prune_pending_stub_tokens):
            if tool_use_id not in candidates:
                del self._prune_pending_stub_tokens[tool_use_id]
        if sum(self._prune_pending_stub_tokens.values()) >= PRUNE_REBALANCE_CHUNK_TOKENS:
            # H9 whole-tree review finding 28: log the commit BEFORE
            # clearing pending, so a resumed process can rebuild
            # `self._prune_committed_stub_ids` from the log alone -- see
            # `append_prune_commit`'s own docstring. Only the just-added
            # batch (this call's own `_prune_pending_stub_tokens`) is
            # logged, never the whole running set.
            self.log.append_prune_commit(list(self._prune_pending_stub_tokens))
            self._prune_committed_stub_ids |= set(self._prune_pending_stub_tokens)
            self._prune_pending_stub_tokens = {}
        return prune_messages(raw_messages, protect_tokens=PRUNE_PROTECT_TOKENS,
                               force_stub_ids=frozenset(self._prune_committed_stub_ids))

    def _reset_prune_state(self) -> None:
        """Called after `/clear` and after a successful compaction (both
        already discard/rewrite the history any committed/pending id refers
        to) -- starting the batch fresh is correct and safe, never a
        stability regression (there is no OLDER request sharing a prefix
        with the post-clear/post-compaction log to begin with)."""
        self._prune_committed_stub_ids = set()
        self._prune_pending_stub_tokens = {}

    def _on_catalog_grow(self, names: list) -> None:
        """H3 scope C: `SessionCatalog.load()`'s own callback -- a
        ToolSearch call just appended one or more deferred MCP tools to
        the session's wire catalog (or LRU-evicted one back out). Logs a
        NEW `meta` node carrying the full, still name-order-frozen-then-
        append-only tool list (`derive_request` always takes the LAST
        meta node's `tools`, so this is the only write needed for the
        NEXT request to carry it -- see agent/derive.py)."""
        self.log.append_meta(tools=self.tool_registry.definitions_for(names))

    # ---- request construction ------------------------------------------

    def _sync_ollama_tools_cap(self) -> None:
        """Halo 2.0.3 round 3 (brief item 3): before THIS turn's tool list
        is derived from the logged catalog below, re-size it to what the
        CURRENT ollama model's context class allows -- reusing the EXACT
        cap-shrink + LRU-evict + re-log-meta dance `set_model` already
        runs on a provider switch (`agent/catalog.py`'s `host_cap`/
        `SessionCatalog._evict_one`), never a second capping path. A no-op
        for every non-ollama route, and a no-op once the computed cap
        already matches `self.session_catalog.cap` (so an ordinary multi-
        step turn doesn't log a new meta node per tool call -- only an
        actual CHANGE, e.g. the catalog loading for the first time or a
        `/model` switch's own context class differing, writes one)."""
        if self.route.dialect != "ollama" or self.session_catalog is None:
            return
        from halo_harness.agent.catalog import host_cap
        from halo_harness.providers.ollama_hw import resolve_context_decision
        env = self.settings.effective_env if self.settings is not None else None
        try:
            decision = resolve_context_decision(self.model_ref, env)
        except Exception:
            log.debug("ollama: _sync_ollama_tools_cap could not resolve a context decision", exc_info=True)
            return
        new_cap = host_cap(self.route.provider, decision.tools_max)
        # Never below what's already irrevocably frozen (every currently-
        # loaded name minus the loaded-DEFERRED ones -- `_evict_one` can
        # only ever remove one of those): a smaller computed cap still
        # evicts every loaded-deferred tool it can, but can't be asked to
        # remove a frozen/preloaded one, so the catalog's OWN stored cap
        # must never promise more shrinkage than eviction can deliver.
        frozen_count = len(self.session_catalog.names) - len(self.session_catalog._loaded_order)
        new_cap = max(new_cap, frozen_count)
        if new_cap == self.session_catalog.cap:
            return
        self.session_catalog.cap = new_cap
        while len(self.session_catalog.names) > self.session_catalog.cap and self.session_catalog._evict_one():
            pass
        if self.provider_profile.tools_max != decision.tools_max:
            self.provider_profile = dataclasses.replace(self.provider_profile, tools_max=decision.tools_max)
        self.log.append_meta(tools=self.tool_registry.definitions_for(self.session_catalog.names))

    def _derive_and_build(self, tool_choice=None, no_tools: bool = False):
        # Halo 2.0.3 round 3: MUST run before derive_request below -- it
        # can shrink the catalog derive_request is about to read from the
        # log's last meta node (see _sync_ollama_tools_cap's own docstring).
        self._sync_ollama_tools_cap()
        # finding 4: tools=None makes derive_request fall back to the
        # logged meta node's FROZEN catalog, never the live registry --
        # what actually reached the model must match what a later replay
        # reconstructs, independent of whether the registry's tool
        # descriptions changed between this run and a resumed one.
        # H5 scope F item 9: `no_tools=True` (the MAX_STEPS_PROMPT wrap-up call) passes `tools=[]` -- an EMPTY
        # list, not None, so no frozen-catalog fallback: "Tools are disabled until next user input" is backed by
        # an actually-empty wire `tools` field. 3.3.17.0 R2: `cp:work` (a consult model) always gets [] too.
        system_text, messages, tools = derive_request(self.log, tools=([] if no_tools or self.route.dialect == "copilot" else None))
        # Halo 2.0.3.1: the log stores an image turn as a path, never its
        # bytes (see `_turn_inner`'s own comment on this) -- every image
        # block `derive_request` just handed back is read from disk and
        # turned into a real wire block here, every call, not only on an
        # explicit resume (a missing file degrades to a plain text note
        # instead, the turn still proceeds).
        from halo_harness.agent.image_attach import rehydrate_messages
        # Halo 3.3.5.0 R0: after a switch, what the model moved to cannot take is converted on the wire
        # (before the images are read back: a caption keeps the image's path)
        if getattr(self, "_switch_caps", None):
            from halo_harness.agent.model_switch_history import apply_to_wire
            messages = apply_to_wire(self, messages)
            if self._switch_caps.get("tools") is False and self._switch_caps.get("model") == self.model_ref.raw:
                tools = []
        messages = rehydrate_messages(messages)
        # finding 4: `agent/prune.py` used to be wired ONLY into `/context`
        # (its "pruned ~N tokens" report never actually shrank anything a
        # real request sent) -- applied here, AFTER derive_request and
        # BEFORE the wire body is built, so every ordinary step benefits
        # from OpenCode's protection-window pruning, not just an auto/
        # manual/overflow compaction pass. The LOGGED transcript is
        # untouched (prune_messages never mutates its input and this
        # session never writes the pruned copy back to the log). H5b
        # finding 2: `_pruned_messages_for_wire` (not a bare `prune_messages`
        # call) is what keeps the stub boundary STABLE across requests --
        # see its own docstring.
        messages = self._pruned_messages_for_wire(messages)
        # Halo 3.3.5.0 R4: the wire copy shaped -- the memory block once, placed for the model,
        # the lean profile, the survival order of a sent-anyway request, the composition kept
        from halo_harness.agent.prompt_wire import shape as _shape_prompt
        system_text, messages, tools = _shape_prompt(self, system_text, messages, tools)
        requested_max_tokens = max_tokens_budget(
            self.provider_profile, model_key=self.model_ref.raw, requested=None, abort=self.abort,
        )
        # Halo 3.3.5.0 R0 (d): on a local model a switch fitted, the reply's room is the switch's reserve
        # (the profile's num_predict, else the window class's default), so prompt + reply fit the window
        from halo_harness.agent.model_switch_history import switch_reserve
        requested_max_tokens = switch_reserve(self, requested_max_tokens)
        # H5 scope C: a native-Anthropic-dialect route (`ant:`, Databricks
        # Claude passthrough) builds an Anthropic Messages body directly --
        # `messages`/`tools` are ALREADY Anthropic-shaped (agent/derive.py's
        # canonical form), so this is assembly, not the openai-chat
        # translation `build_request_body` does.
        if self.route.dialect == "anthropic-passthrough":
            body = build_anthropic_request_body(
                system_text=system_text, messages=messages, tools=tools, route=self.route,
                profile=self.provider_profile, effort=self.effort,
                requested_max_tokens=requested_max_tokens, tool_choice=tool_choice,
            )
        elif self.route.dialect == "ollama":
            # Halo 2.0.3 round 2b: the native `/api/chat` body, via the
            # shared helper below -- host resolution, the trained-context
            # catalog read, and keeping `self.model_profile.context_tokens`
            # in sync with whatever `options.num_ctx` this request actually
            # sent (round 2's context-ownership rule) all live there, not
            # inline here, so this method stays readable.
            body = self._build_ollama_body_for_ref(
                ref=self.model_ref, route=self.route, profile=self.provider_profile,
                system_text=system_text, messages=messages, tools=tools, tool_choice=tool_choice,
                effort=self.effort, requested_max_tokens=requested_max_tokens,
                # Review fix pass (finding 16): `think` must never fire
                # merely because SOME effort value happens to be set
                # (last_effort carried from an earlier session, or
                # settings.json's effortLevel, are both common) -- only
                # an explicit CLI `--effort` THIS launch or an in-session
                # `/effort` (`commands.builtins._cmd_effort` sets
                # `effort_source = "session"`) counts.
                effort_explicit=self.effort_source in ("flag", "session"),
            )
        elif self.route.dialect == "openai-responses":
            # Halo 2.0.3 round 5i part 1: the `/v1/responses` body, via
            # the SAME Anthropic-shaped `messages`/`tools` every other
            # dialect builds from -- `instructions`/`input` items/
            # function-call items all come from `system_text`/`messages`
            # directly (providers/responses_request.py), no intermediate
            # openai-chat translation step.
            body = build_openai_responses_body(
                system_text=system_text, messages=messages, tools=tools, tool_choice=tool_choice,
                route=self.route, profile=self.provider_profile, effort=self.effort,
                requested_max_tokens=requested_max_tokens,
            )
        else:
            body = build_request_body(
                system_text=system_text, messages=messages, tools=tools, route=self.route,
                profile=self.provider_profile, effort=self.effort,
                context_tokens=self.model_profile.context_tokens,
                prompt_estimate=_rough_estimate(system_text, messages),
                requested_max_tokens=requested_max_tokens, tool_choice=tool_choice,
                session_id=getattr(getattr(self, "log", None), "session_id", None),
            )
        # Halo 3.3.6.0 R4: the dialect record on a local model's call -- its stop quirks, its reply reserve,
        # thinking off (providers/dialect_apply.py); a cloud model's body is untouched
        from halo_harness.providers.dialect_apply import apply_body as _dialect_body
        body = _dialect_body(self, body)
        return system_text, messages, tools, body

    def _ollama_trimmed(self, turn_no: int, seen, body: dict, overflow_handled: bool, *,
                        raw_message: Optional[str] = None, cut_at: Optional[int] = None,
                        log_trim: Optional[dict] = None, full_at: Optional[int] = None,
                        shape: Optional[dict] = None):
        """Halo 3.2.3.0 R1: one trimmed Ollama request (a `prompt_eval_
        count` far under the estimate, or the 500 "no user query found in
        messages"). Yields the one line; returns `(body, req)` to re-send
        with a raised window, `_OVERFLOW_NEEDS_COMPACTION` to compact and
        re-send, or None after an error line (a second trim this turn).
        3.3.6.0 R3: `log_trim` is the server log's own `limit / prompt /
        keep` (agent/ollama_log_recovery.py): the exact prompt, its line."""
        from halo_harness.agent.ollama_window import body_with_num_ctx, gpu_fits_up_to, trim_recovery
        current = (body.get("options") or {}).get("num_ctx")
        if log_trim:
            from halo_harness.agent.ollama_log_recovery import exact
            exact(self, log_trim)
        kind, num_ctx, line = trim_recovery(self, turn_no, seen, overflow_handled=overflow_handled,
                                            current_num_ctx=current, cut_at=cut_at, full_at=full_at,
                                            shape=shape, answered=raw_message is None)
        if kind == "stands":  # 3.6.0.20 E8: a first request: nothing earlier to compact, its answer stands
            yield events.turn_marker("resend", f"↳ {line}", turn=turn_no)
            return _TRIM_STANDS
        if log_trim and kind in ("resend", "compact"):
            from halo_harness.agent.ollama_log_recovery import trim_said
            line = trim_said(log_trim, kind, num_ctx, (self._ollama_window_state.get("last") or {}).get("host_name")
                             or "the Ollama host")
        if kind == "resend":
            yield events.turn_marker("resend", f"↳ {line}", turn=turn_no)
            new_body = body_with_num_ctx(body, num_ctx, gpu_fits_up_to(self))
            if num_ctx != self.model_profile.context_tokens:
                self.model_profile = dataclasses.replace(self.model_profile, context_tokens=num_ctx)
            return new_body, self._build_request(new_body)
        if kind == "compact":
            yield events.turn_marker("resend", f"↳ {line}", turn=turn_no)
            return _OVERFLOW_NEEDS_COMPACTION
        _lad = yield from self._degrade(turn_no, "cut-twice", body)  # 3.3.6.0 R4: the ladder before the error
        if _lad == "stop":
            return None
        if _lad is not None:
            return _lad
        yield events.error(f"{line} ({raw_message})" if raw_message else line, turn=turn_no,
                           err_type=PROMPT_TRIMMED, retryable=False)
        return None

    def _degrade(self, turn_no: int, trigger: str, body: dict):
        """Halo 3.3.6.0 R4: one rung of the degradation ladder (agent/degrade.py) for a failed local call: `(body,
        req)` to send again (the repair note, or a body rebuilt after a smaller ask or a switch), "stop" after the
        ask rung's line, or None (the ladder is off or this turn's pass is spent: the caller says its own line)."""
        if not is_local_model_ref(self.model_ref):
            return None
        from halo_harness.agent.degrade import note_body, step
        act = yield from step(self, turn_no, trigger, body)
        if act is None:
            return None
        if act["do"] == "stop":
            return "stop"
        if act["do"] == "note":
            new = note_body(body, act["note"])
        else:
            try:
                _, _, _, new = self._derive_and_build()
            except (ToolCatalogTooLarge, ToolsNotSupported):
                return None
        return new, self._build_request(new)

    def _drain_pending_ollama_notices(self) -> list:
        """Round 5b part 2 (brief item 7, "the auto-calibrate notice
        flushes from the two secondary call sites too"): pops and clears
        every queued notice (an offloaded load's line, 3.6.0.0 R8: no
        calibration notice any more) since the last
        drain, from WHICHEVER call site actually triggered it -- `_step`'s
        own main-turn flush (unchanged, still inline there) and this
        method share the exact same list, so a notice is never shown
        twice and never silently dropped just because the call that
        triggered it wasn't the main turn. `call_small_model` (no event
        stream of its own to yield through -- see that method's own
        docstring on why its return value must stay clean) logs the
        drained text instead of yielding it; `_run_compaction` (a real
        event-yielding generator) yields it exactly like `_step` does."""
        if not self._pending_ollama_notices:
            return []
        notices = list(self._pending_ollama_notices)
        self._pending_ollama_notices.clear()
        return notices

    def _build_ollama_body_for_ref(self, *, ref: ModelRef, route: Route, profile: ProviderProfile,
                                    system_text: str, messages: list, tools, tool_choice=None,
                                    effort: Optional[str], requested_max_tokens: Optional[int],
                                    auto_calibrate: bool = True, effort_explicit: bool = True) -> dict:
        """Halo 2.0.3 round 2b: the `ollama` dialect's own body-building
        step -- shared by `_derive_and_build` (this session's own current
        model), `_run_compaction`, and `call_small_model` (a `small_model_
        ref`/hook `ol:` ref, almost always a DIFFERENT model than `self.
        model_ref`), so neither call site repeats the host-resolve/
        trained-context/context-ownership-sync dance inline. Resolves
        `ref.host` against `ollama.hosts` -- a missing entry raises
        `ProviderNotConfigured` naming the ref's host and `ollama.hosts`
        rather than silently falling back to some other host -- then
        reads the model's trained context from the (cached, short-TTL)
        catalog, with ANY exception or an unreachable host swallowed to
        `None` (round 3's fit-estimate wiring is the only other input
        `compute_num_ctx` takes; this round never fails a turn over a
        best-effort catalog probe). Only when `ref is self.model_ref`
        (the session's OWN current model, never a small/hook ref on some
        other model) does a successful build also sync `self.model_profile.
        context_tokens` to whatever `options.num_ctx` this request actually
        computed, so the status bar and the compaction trigger both follow
        the real window instead of a stale pre-catalog guess.

        Review fix pass (finding 8): `auto_calibrate=False` (`call_small_
        model`'s own call site, below) skips `_maybe_auto_calibrate_
        ollama` entirely -- that method's own background-thread wait has
        a real total budget now, but a small-model call (a title, a
        hook's verdict, `/local <question>`, the escalation judge) is
        still the wrong BUDGET to spend it from: those callers' own
        `timeout_s` is meant to bound the actual small-model request, not
        a first-use calibration probe on top of it.

        Review fix pass (finding 16): `think` comes from three sources, in
        this order, never guessed at inside the dialect builder itself:
        (1) `models.think.<ref>` (3.3.5.0 R0, `_think_choice_for(ref.raw)`)
        and (2) an effort, both sent only when `decision.supports_thinking`
        (the catalog row's own declared `capabilities`, from `resolve_
        context_decision` below) and the effort only when `effort_explicit`
        (did THIS call's own `effort` come from an explicit choice made
        THIS session -- a CLI `--effort` flag or an in-session `/effort`,
        `self.effort_source in ("flag", "session")` -- or merely a carried
        `last_effort` from an EARLIER session, config.json, settings.json,
        or a route default, none of which the user did anything about just
        now); (3) 3.6.0.38 P1: when neither set it, the dialect record of
        `ref` (its own host and model, providers/dialect_apply.thinking_
        off) saying thinking off sends `think: false`, not gated on the
        catalog (as the session's own turn has sent it since 3.3.6.0 R4).
        Every real caller passes its own resolved `effort_explicit`; the
        default (`True`) is this method's OWN pre-fix behaviour, for a
        hermetic test that builds a body directly with no session attached
        at all."""
        env = self.settings.effective_env if self.settings is not None else None
        host = resolve_ollama_host(ref.host, env)
        if host is None:
            raise ProviderNotConfigured(
                f"no Ollama host named {ref.host!r} for {ref.raw!r} -- configure it under `ollama.hosts`")
        # Halo 2.0.3 round 3 (hand-off item): `fit_estimate` used to be
        # hardcoded `None` here -- a 27B model's trained context (262144)
        # alone decided `num_ctx`, so it got the full 131072 hard cap even
        # on a host whose VRAM couldn't actually hold that much.
        # `providers.ollama_hw.resolve_context_decision` reads the SAME
        # trained-context catalog this method always has, plus (local
        # hosts) a cached OS GPU-memory read or (remote, loaded) `/api/ps`
        # -- see that function's own docstring for the full fallback
        # chain; any failure degrades to `None`, same as round 2's own
        # catalog read.
        # Round 5b: runs (at most once per process per host+model, see the
        # method's own docstring) BEFORE resolve_context_decision below, so
        # that if it actually calibrates, THIS SAME request's own
        # learned_cap lookup -- not just the next one -- already sees the
        # freshly-written entry. Review fix pass (finding 8): skipped
        # entirely when `auto_calibrate` is False (`call_small_model`'s
        # own call site) -- see this method's own docstring for why.
        from halo_harness.agent.ollama_window_steward import host_for
        from halo_harness.ollama_steward.profiles import lane as _lane  # 3.3.7.0 R3: <host>|<model>|<role> first
        with _lane(getattr(self, "role_name", None)):
            host, decision_ref = host_for(self, host, ref, env)  # 3.3.4.0 R3: a profile's host_for
        # Halo 3.6.0.0 R8: no measurement before or during a call (`auto_calibrate` is kept for the call sites'
        # signature only): what Halo needs it learns from the call itself (agent/ollama_window_truth.after_call);
        # the ladder of loads is `halo local measure` / Studio's Measure, when a person asks.
        del auto_calibrate
        from halo_harness.providers.ollama_hw import resolve_context_decision
        with _lane(getattr(self, "role_name", None)):
            decision = resolve_context_decision(decision_ref, env)
        # Review fix pass (finding 4), "remember a successful retry for
        # the rest of the session": a bigger num_ctx a PRIOR overflow
        # retry already proved works for this exact host+model folds in
        # as an extra learned_cap-like candidate -- never bypassing
        # trained_context/hard_cap (it only ever competes in the same
        # `min(...)` resolve_num_ctx_and_source already applies), just
        # outranking a smaller/absent fit_estimate/learned_cap the same
        # way a measured calibration cap already does.
        remembered_retry = lookup_remembered_ollama_retry_num_ctx(host.url, route.upstream_model)
        effective_learned_cap = decision.learned_cap
        if isinstance(remembered_retry, int) and (effective_learned_cap is None
                                                    or remembered_retry > effective_learned_cap):
            effective_learned_cap = remembered_retry
        # Halo 3.2.3.0 R1: the request's own size, estimated before every
        # call -- `num_ctx` never sits below it (`agent/ollama_window.py`).
        from halo_harness.agent.ollama_window import _session_spill_cap, prepare_window
        from halo_harness.agent.reply_room import for_call as _reply_room  # 3.3.16.1: the room follows the window
        base_num_ctx, base_source = resolve_num_ctx_and_source(
            decision.trained_context, host.max_ctx, decision.fit_estimate, learned_cap=effective_learned_cap,
            remote=decision.remote, recorded_does_not_fit=decision.recorded_does_not_fit, cpu_only=decision.cpu_only,
            fit_source=getattr(decision, "fit_source", "fit estimate"))  # 3.6.0.20 E2: an observation's name
        base_source = "steward profile" if decision.profile and base_num_ctx == decision.profile.get("num_ctx") else base_source
        # Halo 3.6.0.0 R8: the `min()` above is the most the call may ask for; it asks for what the request needs
        # on the ladder, or for the window the model is already loaded at when that holds it (nobody's model is
        # reloaded), a steward profile's window as it is (agent/ollama_window_truth.start_window)
        from halo_harness.agent.ollama_window_truth import resident_options, start_window
        from halo_harness.agent.prompt_wire import one_shot_shaper  # 3.6.0.12 OS: a one-shot's block is its window's
        _reshape = one_shot_shaper(self, ref, (system_text, messages, tools))
        base_num_ctx, base_source, _hold = start_window(
            self, host=host, ref=ref, decision=decision, cap=base_num_ctx, cap_source=base_source,
            request=(system_text, messages, tools), requested=requested_max_tokens, reshape=_reshape)
        if _reshape is not None:
            system_text, messages, tools = _reshape(None)
        requested_max_tokens, base_num_ctx = _reply_room(self, ref, base_num_ctx, requested_max_tokens, decision,
                                                         (system_text, messages, tools), host, hold=_hold)
        prompt_tokens, window_factor = prepare_window(
            self, host=host, ref=ref, decision=decision, base_num_ctx=base_num_ctx, base_source=base_source,
            system_text=system_text, messages=messages, tools=tools, auto_calibrate=False,
            reply_tokens=requested_max_tokens)
        if _reshape is not None:  # 3.6.0.19 LM: a session's tool block is the one of the window its first call is sent
            from halo_harness.agent.ollama_window_truth import first_block
            _shaped_at: set = set()  # 3.6.0.20 E6: until the window sent stops rising (bounded by the cap), never three
            while True:  # shaped once more for the window sent (a larger block may raise the window once more)
                _sent = first_block(self, host, ref, _reshape.before)
                if not _sent or _sent in _shaped_at:
                    break
                _shaped_at.add(_sent)
                system_text, messages, tools = _reshape(None)
                prompt_tokens, window_factor = prepare_window(
                    self, host=host, ref=ref, decision=decision, base_num_ctx=base_num_ctx, base_source=base_source,
                    system_text=system_text, messages=messages, tools=tools, auto_calibrate=False,
                    reply_tokens=requested_max_tokens)
        if getattr(self, "_ollama_overflow_handled", False) and ref is self.model_ref:
            # Compaction already ran this step and the turn in progress (its
            # own tool output) still does not fit: cut that output on the wire.
            from halo_harness.agent.ollama_window import fit_after_compaction
            messages, prompt_tokens, window_factor = fit_after_compaction(
                self, host=host, ref=ref, decision=decision, base_num_ctx=base_num_ctx, base_source=base_source,
                system_text=system_text, messages=messages, tools=tools, reply_tokens=requested_max_tokens)
        body = build_ollama_request_body(
            system_text=system_text, messages=messages, tools=tools, tool_choice=tool_choice,
            route=route, profile=profile, effort=effort, host=host,
            prompt_tokens=prompt_tokens, window_factor=window_factor,
            gpu_layers=decision.gpu_layers, gpu_fits_up_to=decision.gpu_fits_up_to,
            trained_context=decision.trained_context, fit_estimate=decision.fit_estimate,
            requested_max_tokens=requested_max_tokens,
            learned_cap=effective_learned_cap, remote=decision.remote,
            # Review fix pass (finding 5): carried straight through from
            # the SAME decision -- a local host with no GPU reading and/
            # or a recorded does-not-fit verdict must send the SAME
            # conservative num_ctx on the WIRE that `decision.num_ctx`
            # already reflects, not a narrower recomputation that forgot
            # either one.
            recorded_does_not_fit=decision.recorded_does_not_fit, cpu_only=decision.cpu_only,
            # Review fix pass (finding 16): see this method's own
            # docstring for what each one gates.
            supports_thinking=decision.supports_thinking, effort_explicit=effort_explicit,
            steward_profile=decision.profile,
            think_choice=_think_choice_for(ref.raw),  # 3.3.5.0 R0: models.think.<ref>
            start_num_ctx=base_num_ctx,  # 3.6.0.0 R8: the window start_window chose (window_for may raise it)
            hard_cap=_session_spill_cap(self, host, ref),  # 3.6.0.19 LM: never past a session's spill cap
        )
        # 3.6.0.38 P1: the dialect record of THIS call's ref (its host and model) says thinking off -> `think: false`,
        # only when models.think or an explicit effort set none: one-shot calls, the Steward's, compaction, the turn
        from halo_harness.providers.dialect_apply import thinking_off as _thinking_off
        if "think" not in body and _thinking_off(self, ref):
            body["think"] = False
        body = resident_options(self, host, ref.model, body, base_source)  # 3.6.0.0 R8: num_gpu as it is resident
        # Halo 2.0.3 round 5c FIX PASS: `_build_request`'s own side-channel
        # read, same lazy-attribute pattern as `_last_ollama_host_url`/
        # `_last_ollama_offloaded` just below -- UNCONDITIONAL (every
        # ollama ref, not just `self.model_ref`), since a small-model/hook
        # call needs the SAME overflow-retry ceiling as the main turn.
        #
        # Review fix pass (finding 4): now also passes `trained_context`/
        # `remote` through -- `ollama_overflow_retry_ceiling` folds them
        # into the SAME candidate set that decided `num_ctx` above, so the
        # retry ceiling can never license exceeding either (see that
        # function's own docstring for why the old, narrower signature
        # let a retry exceed both). Finding 5's `recorded_does_not_fit`/
        # `cpu_only` are included too, for the identical reason.
        self._last_ollama_ctx_ceiling = ollama_overflow_retry_ceiling(
            trained_context=decision.trained_context, host_max_ctx=host.max_ctx,
            fit_estimate=decision.fit_estimate, learned_cap=effective_learned_cap, remote=decision.remote,
            recorded_does_not_fit=decision.recorded_does_not_fit, cpu_only=decision.cpu_only)
        # 3.6.0.19 (its review): a call held at a window because the larger one spills is never re-sent past that
        # window by the "prompt exceeds num_ctx" retry either (it raised a held session silently); it compacts instead
        from halo_harness.agent.reply_room import _spill_cap as _held_at
        _held = _held_at(self, host, ref)
        if isinstance(_held, int) and 0 < _held < self._last_ollama_ctx_ceiling:
            self._last_ollama_ctx_ceiling = _held
        if ref is self.model_ref:
            num_ctx = (body.get("options") or {}).get("num_ctx")
            if isinstance(num_ctx, int) and num_ctx != self.model_profile.context_tokens:
                self.model_profile = dataclasses.replace(self.model_profile, context_tokens=num_ctx)
            # Round 5b (brief item 7): `_account_usage` reads this right
            # after the matching `_step` call returns, to decide the
            # status bar's "offloaded" marker -- sourced from `last_known_
            # offload`'s cache (a side effect of the fit-estimate's own
            # `/api/ps` read above), never a dedicated extra probe.
            self._last_ollama_host_url = host.url
            self._last_ollama_host = host  # 3.6.0.0 R8: the loading line names it
            self._last_ollama_offloaded = decision.offloaded
            self._ollama_supports_thinking = decision.supports_thinking  # 3.3.5.0 R0: the effort tag
        return body

    def _extra_headers_for_route(self, route: Route) -> dict:
        """Pass-B finding 10 (major): rebuilt FRESH for `route` on every
        call, never read off cached session-start state -- `self.extra_
        headers` (set once at `__init__` from the SESSION's STARTING
        model_ref, patched by `set_model` for `anthropic-beta` only) used
        to ride unconditionally into every `_build_request` call, so a
        Databricks session's `ANTHROPIC_CUSTOM_HEADERS` (or a router
        session's `X-HF-Bill-To`) kept reaching OpenRouter/Ollama/local
        servers after a `/model` switch, a fallback, or a small/
        compaction-model override onto a different provider -- and the
        reverse direction (switching INTO `dbx:`/the hf: router) never
        gained its own header at all. Same gates `headless.build_session`
        uses at session start, just re-run for THIS route/ref instead of
        once."""
        headers: dict = {}
        if route.provider == "databricks":
            from halo_harness.headless import _resolve_dbx_config_for_headers
            from halo_harness.providers.config import merge_databricks_headers
            dbx_cfg = _resolve_dbx_config_for_headers(self.settings)
            headers = merge_databricks_headers(dbx_cfg.custom_headers if dbx_cfg else None)
        if (route.provider == "huggingface" and self.model_ref.provider == "huggingface"
                and not self.model_ref.host and not self.model_ref.local):
            # Only ever added for the SESSION's own main ref (the one call
            # site this can't tell apart from a cross-provider override by
            # `route` alone -- `providers.routing.Route` carries no router/
            # endpoint/local distinction, see agent/subagent.py's own note
            # on the same limitation): a compaction/small-model override
            # that happens to ALSO be the hf: router does not get this
            # re-added, same as before this fix existed -- never a
            # regression, just not yet a further improvement.
            from halo_harness.providers.huggingface import resolve_huggingface_bill_to
            bill_to = resolve_huggingface_bill_to()
            if bill_to:
                headers = {**headers, "X-HF-Bill-To": bill_to}
        is_anthropic_family = route.provider == "anthropic" or (
            route.provider == "databricks" and route.dialect == "anthropic-passthrough")
        if is_anthropic_family and self.cli_flags.get("betas"):
            headers = {**headers, "anthropic-beta": ",".join(self.cli_flags["betas"])}
        return headers

    def _build_request(self, body: dict, *, route: Optional[Route] = None,
                        creds: Optional[ProviderCreds] = None) -> CompletionRequest:
        route = route if route is not None else self.route
        creds = creds if creds is not None else self.creds
        kimi_tool_id_start = 0
        if self.provider_profile.tool_id_format == "kimi_functions_idx":
            # H9 critical review finding 1: seed the per-stream rename
            # counter from the highest `functions.{name}:{idx}` already
            # logged anywhere this session, never 0 -- see
            # agent/invariants.highest_kimi_functions_idx's own docstring.
            from halo_harness.agent.invariants import highest_kimi_functions_idx
            kimi_tool_id_start = highest_kimi_functions_idx(self.log) + 1
        kwargs = dict(
            body={"messages": []}, route=route,
            profile={"context_tokens": self.model_profile.context_tokens,
                     "max_output_tokens": self.model_profile.max_output_tokens},
            creds=creds, state_dir=self.state_dir, extra_headers=self._extra_headers_for_route(route),
            model_label=self.model_ref.raw, openrouter_base_url=self.openrouter_base_url,
            harness_mode=True, ping_interval=float(env_compat("PING_INTERVAL", default="15")),
            tool_id_format=self.provider_profile.tool_id_format,
            kimi_tool_id_start=kimi_tool_id_start,
        )
        if route.dialect == "anthropic-passthrough":
            kwargs["prebuilt_anthropic_body"] = body
        elif route.dialect == "ollama":
            kwargs["prebuilt_ollama_body"] = body
            if getattr(self, "_ollama_creds_override", None) is not None:
                kwargs["creds"] = self._ollama_creds_override  # 3.3.4.0 R3: a profile's host_for
            # FIX PASS: set unconditionally by `_build_ollama_body_for_ref`
            # just above for THIS exact ref -- `getattr` only guards a
            # hypothetical ollama request built some other way.
            kwargs["ollama_ctx_retry_ceiling"] = getattr(self, "_last_ollama_ctx_ceiling", None)
        elif route.dialect == "openai-responses":
            kwargs["prebuilt_responses_body"] = body
        else:
            kwargs["prebuilt_oai_body"] = body
        # Halo 2.0.5 round 4: the Governor context -- the role this session
        # runs under (the main session's own name, or the sub-agent's), the
        # agent id, the session id, the model, and the turn's abort event
        # so a waiting acquire is interruptible by /stop and a steer. The
        # on_event hook forwards the Governor's telemetry (throttle/
        # recover/waiting) to the UI through the session's event sink --
        # None (no sink, print mode/tests) simply skips the forwarding.
        _sink = getattr(self, "_event_sink", None)

        def _gov_event(telem, _sink=_sink):
            if _sink is None:
                return
            _sink(events.Event("governor", dict(telem)))
            # 2.0.5 round 4: the unpersisted telemetry event -- once per
            # session, the first time the Governor reports it is degraded.
            if telem.get("degraded") and not getattr(self, "_gov_unpersisted_noted", False):
                self._gov_unpersisted_noted = True
                _sink(events.governor_state_unpersisted(str(telem["degraded"])))

        kwargs["governor_ctx"] = {
            "agent": self.agent_id or "session",
            "role": self.role_name or "main",
            "session": getattr(self, "session_id", None),
            "model": self.model_ref.raw if self.model_ref else None,
            "abort": (lambda: self.abort.is_set()) if getattr(self, "abort", None) is not None else None,
            "on_event": _gov_event,
        }
        return CompletionRequest(**kwargs)

    def _stream(self, req: CompletionRequest, abort: "threading.Event | None" = None,
                kind: str = "turn") -> Iterator[dict]:
        """Dispatch to the right dialect's orchestration -- the ONE place
        that decides `stream_completion` vs `stream_anthropic_completion`
        vs `stream_ollama_completion`, so every `_step`/`_run_compaction`
        call site stays dialect-blind. Dispatches on `req.route.dialect`
        (never `self.route.dialect`) so a caller building a request for a
        DIFFERENT model than this session's own current one (`call_small_
        model` on a `small_model_ref`/hook ref) still gets routed
        correctly -- every existing caller passes a `req` whose `route` IS
        `self.route`, so this is identical for them. `abort`, when given,
        is used INSTEAD of `self.abort` -- Halo 2.0.1's steer-restart
        watcher (`_step`) passes a combined `_EitherAbort` (this session's
        real abort OR a dedicated per-attempt restart event) so a silently-
        blocked call can be force-closed without ever touching `self.abort`
        itself (reserved for a genuine user interrupt -- see
        `_EitherAbort`'s own docstring)."""
        eff_abort = abort if abort is not None else self.abort
        if req.route.dialect == "anthropic-passthrough":
            return stream_anthropic_completion(req, abort=eff_abort)
        if req.route.dialect == "openai-responses":
            return stream_openai_responses_completion(req, abort=eff_abort)
        if req.route.dialect == "copilot":  # 3.3.17.0 R2: cp:work, a turn of the session's Copilot conversation
            from halo_harness.providers.copilot_route import stream_copilot
            return stream_copilot(self, req, eff_abort, kind)
        # Halo 3.3.4.0 R2: a local server's call (`ol:`, `hf:local`) leaves one line in `<state>/ollama/traffic.jsonl`
        # (`kind`: turn, compaction, small, repair); every other call's stream is untouched.
        from halo_harness.ollama_steward.ledger_call import observe_call
        if req.route.dialect == "ollama":
            # Halo 3.6.0.0 R8: check on use -- after the answer, one /api/ps read (agent/ollama_window_truth.py)
            from halo_harness.agent.ollama_window_truth import wrap_stream
            gen = wrap_stream(self, req, stream_ollama_completion(req, abort=eff_abort), kind)
        else:
            gen = stream_completion(req, abort=eff_abort)
        return observe_call(self, req, gen, kind=kind, abort=eff_abort)

    def _abort_sleep(self, delay: float) -> bool:
        """Sleep up to `delay` seconds in short increments, checking
        `self.abort` between each (must-do 5: a retry wait must be
        interruptible, never a flat blocking `time.sleep`). Returns True
        if the abort fired before the delay elapsed (the caller must stop,
        never retry)."""
        deadline = time.monotonic() + delay
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            if self.abort.is_set():
                return True
            time.sleep(min(0.25, remaining))

    # ---- one model call --------------------------------------------------

    def _step(self, turn_no: int, tool_choice=None, overflow_handled: bool = False, no_tools: bool = False):
        """One model call, streamed: yields translated Events AS EACH wire
        event arrives (never buffers the whole reply before yielding
        anything) and `return`s a `_StepResult` (retrieved by the caller
        via `result = yield from self._step(...)`), or `None` if a
        terminal failure already emitted its own `error` event (the caller
        must then stop the turn, never commit a partial assistant
        message). A retryable upstream failure gets up to `MAX_RETRIES`
        retries on the 1-2-4-8-16s ladder (finding 7), abort-aware; a
        DeepSeek reasoning-replay 400 is a request-builder BUG, surfaced
        immediately on EITHER phase, never retried; an empty completion
        (finding 7) and a `length` reply with <=1 output token
        (finding 3) are each a provider failure, not retried in place.
        `tool_choice` (H2 scope B: the repair layer's own one-shot
        `tool_choice: required` retry, called from `_turn_body` -- never
        set on an ordinary call) is forwarded straight to
        `build_request_body`, which downgrades it to "auto" itself for any
        profile row that doesn't support "required" (DeepSeek thinking/
        GLM/Qwen -- `_turn_body` also checks this UP FRONT so it never even
        calls `_step` with "required" for those rows, but the downgrade
        stays as a second, cheap line of defense)."""
        self._ollama_overflow_handled = overflow_handled  # Halo 3.2.3.0 R1 (agent/ollama_window.py)
        self._preflight_sent_now = False  # 3.3.5.0 R4: set by the preflight's "send anyway" for this call only
        if not overflow_handled:  # 3.3.5.0 R1: a session that starts on a model that cannot take its tools, fitted first
            from halo_harness.agent.model_switch_paths import start_check
            start_check(self)
        try:
            _, _, _, body = self._derive_and_build(tool_choice=tool_choice, no_tools=no_tools)
        except ToolCatalogTooLarge as e:
            # must-do 4: today this escaped as a bare traceback.
            yield events.error(
                f"{e} -- this provider caps tool catalogs at {e.limit}; reduce the number of tools offered",
                turn=turn_no, err_type="tool_catalog_too_large",
            )
            return None
        except ToolsNotSupported as e:
            # Halo 2.0.2 round 5 item 1/4: a decision-only/judge endpoint
            # (e.g. databricks-openjev-qwen35-4b), or any endpoint a prior
            # live request already proved rejects tools outright -- never
            # retried and never silently sent tool-less (this session's
            # whole premise is tool use); `str(e)` already names the model
            # and points at the judge role (`request.ToolsNotSupported`).
            yield events.error(str(e), turn=turn_no, err_type="tools_not_supported")
            return None
        # Round 5b: surfaces `_build_ollama_body_for_ref`'s own auto-
        # calibration notice (queued, never yielded from deep inside a
        # plain function) right after the body that triggered it was
        # built -- a plain UI-only `notification` event, never written
        # into the logged transcript (a snapshot would replay on every
        # future turn for no reason). Round 5b part 2: shares `_drain_
        # pending_ollama_notices` with the two secondary call sites
        # (`call_small_model`/`_run_compaction`) now that a THIRD place
        # can queue one -- same list, same "never shown twice" contract.
        for _notice in self._drain_pending_ollama_notices():
            yield events.notification(_notice, level="info")
        if self.route.dialect == "ollama" or getattr(self, "_ollama_window_state", None):  # 3.3.5.0 R4: any lean line
            from halo_harness.agent.ollama_window import drain_markers
            for _marker in drain_markers(self):
                yield events.turn_marker("resend", f"↳ {_marker}", turn=turn_no)
        # Halo 3.3.5.0 R0: a switch's line, a profile that lowered the window, and the compaction
        # a switch left for the first call -- all before this call is sent
        from halo_harness.agent import model_switch_paths as _switch
        if not overflow_handled:
            _switch.profile_change_check(self)
        for _line in _switch.drain_lines(self):
            yield events.turn_marker("switch", _line, turn=turn_no)
        if not overflow_handled and getattr(self, "_switch_compact_pending", False) and not self._just_compacted:
            yield events.turn_marker("resend", "↳ compacting to fit the window before the first call", turn=turn_no)
            return _OVERFLOW_NEEDS_COMPACTION
        if self.route.dialect == "ollama" and not overflow_handled:
            # Halo 3.3.5.0 R4: a request that will not fit is a decision (agent/preflight.py):
            # compact, a bigger-window model, or send anyway -- never a silent cut.
            from halo_harness.agent import preflight as _preflight
            _choice = yield from _preflight.run(self, turn_no)
            if _choice == "stop":  # the turn ends as an interrupt does (the next turn clears it)
                if self._owns_abort:
                    self.abort.set()
                return None
            if _choice in ("send", "switch"):
                try:
                    _, _, _, body = self._derive_and_build(tool_choice=tool_choice, no_tools=no_tools)
                except (ToolCatalogTooLarge, ToolsNotSupported) as e:
                    yield events.error(str(e), turn=turn_no, err_type="preflight_rebuild")
                    return None
                for _line in _switch.drain_lines(self):
                    yield events.turn_marker("switch", _line, turn=turn_no)
            # Halo 3.2.3.0 R1: the request (this turn's tool results
            # included) does not fit even the largest window this call can
            # get -- compact BEFORE sending, never let Ollama trim it.
            from halo_harness.agent.ollama_window import no_earlier_turn, pre_send_line
            _too_large = None if _choice in ("send", "switch") else pre_send_line(self)
            if not _too_large and not self._just_compacted and _choice != "send" and not no_earlier_turn(self):
                # 3.6.0.19 LM: a conversation with no earlier turn is never compacted (nothing to summarise)
                # Halo 3.3.4.0 R3: the compaction trigger per model, before the call
                from halo_harness.agent.ollama_window_steward import compact_due
                _too_large = compact_due(self)
            if _too_large:
                yield events.turn_marker("resend", f"↳ {_too_large}", turn=turn_no)
                return _OVERFLOW_NEEDS_COMPACTION
        if self.state_dir is not None:
            # Halo 2.0.5 round 3 (G1): apply every FRESH learned param fix
            # for a field THIS request actually carries, before ever
            # sending it -- "remembered for this endpoint" means the next
            # request against it never pays for the same round trip again.
            # A model_table.json row's own explicit temperature/top_p value
            # always wins (today's precedence, the same rule `resolve_
            # profile` already applies to `reasoning_effort_with_tools`/
            # `tools_rejected`); every other watched field has no table-
            # sourced value here to defer to.
            from halo_harness.providers.learned_params import (
                ParamFix, apply_param_fix, learned_param_fix, table_value_wins,
            )
            for _field in list(body.keys()):
                if table_value_wins(_field, self.provider_profile):
                    continue
                _fix_row = learned_param_fix(self.state_dir, self.route.provider, self.model_ref.model, _field)
                if _fix_row:
                    body = apply_param_fix(body, ParamFix(
                        field=_field, action=_fix_row.get("action"), value=_fix_row.get("value")))
        _loading = None
        if self.route.dialect == "ollama":
            # Halo 3.6.0.0 R8: the wait says what it is -- this call is going to load the model (it is not in
            # the server's /api/ps at this window): "loading <model> on <host> (16.6 GB)" before it goes out
            try:
                from halo_harness.agent.ollama_window_truth import loading_line
                _host_now = getattr(self, "_last_ollama_host", None)  # set by _build_ollama_body_for_ref
                _loading = loading_line(self, _host_now, body) if _host_now is not None else None
            except Exception:
                log.debug("ollama: the loading line failed", exc_info=True)
            if _loading:
                yield events.turn_marker("loading", f"↳ {_loading}", turn=turn_no)
        req = self._build_request(body)

        attempts = 0
        empty_retried = False
        thinking_retried = False  # 3.3.6.0 R1: a thinking model's empty content, once more with a reserve
        # 1.0.1 fixpass finding 10: TWO independent one-shot flags, not one
        # shared `effort_retried` -- the gpt-6-with-tools repair
        # (reasoning_effort:"none") and the general strip-the-field repair
        # are DIFFERENT fixes for different messages; sharing one flag meant
        # a "none" retry that itself still failed (still invalid on that
        # route) permanently blocked the strip retry from ever running,
        # failing the turn outright when stripping the field would have
        # worked. Each may now fire once, in order, on separate failures of
        # the SAME step.
        effort_none_retried = False
        effort_stripped_retried = False
        # Halo 2.0.5 round 3 (2.0.3-brief.md G1): ONE more one-shot flag
        # for the generalised learned-param engine (providers.learned_
        # params) -- separate from the two effort-specific flags above,
        # since this one covers every OTHER watched field (and the effort
        # family too, on a wording neither effort-specific check above
        # recognizes). `param_fix_pending` holds the ParamFix actually
        # being tried so it is only persisted/announced once THIS retry is
        # confirmed to have worked (the clean-stream section below),
        # mirroring how `effort_none_retried` is only learned on confirmed
        # success rather than merely having been attempted.
        param_fix_retried = False
        param_fix_pending = None
        # H10 Part A: `call_t0` starts once, before the FIRST attempt --
        # `latency_ms` on a call that only succeeded after a retry ladder
        # (429/5xx backoff) reports the user-visible wall-clock time for
        # the whole turn's model call, not just its final attempt.
        # `ttft_ms` is set the first time ANY content actually streams
        # (text/thinking/tool_use), on whichever attempt that turns out to
        # be; stays None for a reply with no streamed content at all
        # (an immediate tool_use with no preceding text still counts, via
        # the `content_block_start` branch below).
        call_t0 = time.monotonic()
        ttft_ms: Optional[float] = None
        # Halo 2.0.1 W2a telemetry (GLM-brief.md item 6 / liveness-tips-
        # brief Part A6): same "measured from call_t0, set on whichever
        # attempt gets there first" contract as `ttft_ms` above.
        ttfb_ms: Optional[float] = None
        first_text_ms: Optional[float] = None
        first_tool_ms: Optional[float] = None
        first_reasoning_ms: Optional[float] = None
        native_thinking_delta_count = 0
        restart_when_silent = _steer_restart_when_silent_enabled()
        # Halo 3.2.2.0 R4: a call silent past `steer.silent_restart_s` is
        # resent once (`silent_resent` keeps it to once per model call).
        silent_restart_s = _silent_restart_s()
        silent_resent = False
        while True:
            attempts += 1
            # HALO-2.0.1-liveness-tips-brief.md Part A1 / W2-plan item 6:
            # one `phase` event per transition the UI renders a live line
            # from -- "request_sent" fires on every attempt (a retry or a
            # steer-restart both genuinely send a fresh request).
            yield events.phase(state="request_sent", turn=turn_no, model=self.model_ref.raw,
                               kind="loading" if (_loading and attempts == 1) else None)  # 3.6.0.0 R8
            # GLM-brief.md item 3 / W2-plan item 2: "when a steer arrives
            # and no chunk has been received for the in-flight call, abort
            # that call and resend with the steer appended" -- the existing
            # `_pending_steer()` check just below the `for ev in gen:` line
            # already cuts a call AFTER its first chunk; this watcher covers
            # the case nothing has arrived yet (the generator is blocked
            # inside a real connect/socket read, so THIS thread can't poll
            # anything until it unblocks). `chunk_started` flips True at the
            # SAME point `ttft_ms` is set below; `steer_restart_event` is a
            # DEDICATED event (never `self.abort` -- see `_EitherAbort`'s
            # own docstring for why) that `providers/stream.py`'s existing
            # abort-polling (already passed whatever `abort=` `_stream`
            # receives) force-closes the connection for, within one ~0.2s
            # poll tick, exactly like a real interrupt would.
            chunk_started = [False]
            steer_restart_event = threading.Event()
            silent_fired = threading.Event()
            watcher_stop = threading.Event()
            watcher = None
            silent_limit = silent_restart_s if (silent_restart_s > 0 and not silent_resent) else 0.0
            if restart_when_silent or silent_limit:
                def _watch_for_silent_steer(_stop=watcher_stop, _started=chunk_started, _fire=steer_restart_event,
                                            _silent=silent_fired, _limit=silent_limit, _t0=time.monotonic(),
                                            _steer=restart_when_silent):
                    while not _stop.is_set():
                        if not _started[0] and _steer and self._pending_steer():
                            _fire.set()
                            return
                        if not _started[0] and _limit and time.monotonic() - _t0 >= _limit:
                            _silent.set()
                            _fire.set()
                            return
                        _stop.wait(0.2)
                watcher = threading.Thread(target=_watch_for_silent_steer, daemon=True)
                watcher.start()
            call_abort = _EitherAbort(self.abort, steer_restart_event) if watcher is not None else self.abort
            gen = self._stream(req, abort=call_abort)
            from halo_harness.providers.dialect_apply import guard_for as _guard_for  # 3.3.6.0 R4: the loop guard
            loop_guard, loop_cut = _guard_for(self), False
            self._dialect_loop = None
            assistant_blocks: list = []
            partial_json: dict = {}
            stop_reason = None
            usage: dict = {}
            harness_meta: dict = {}
            wire_error: Optional[dict] = None
            phase1_failure: Optional[Exception] = None
            steered_cut = False
            try:
                for ev in gen:
                    if self._pending_steer():
                        # scope 0(c): "the in-flight model generation is
                        # cut at the next chunk" -- checked BEFORE this
                        # chunk is applied, so nothing arriving after the
                        # steer was queued ever reaches the log/UI. Any
                        # tool_use block still mid-formation (never got its
                        # own content_block_stop) is dropped below, once
                        # the loop exits -- only fully-formed blocks (text/
                        # thinking so far, or a tool_use that JUST closed)
                        # survive into the result.
                        steered_cut = True
                        break
                    kind = ev.get("type")
                    if ttfb_ms is None:
                        # Halo 2.0.1: the FIRST event of ANY kind -- for the
                        # chat dialect this is the synthesized `message_start`
                        # (yielded the instant phase 1 gets a 2xx, before any
                        # real body byte is read -- see oai_stream.py's
                        # `message_start_event`), for native Anthropic it's
                        # the real wire `message_start`, sent essentially
                        # immediately. Either way this is "headers arrived".
                        ttfb_ms = round((time.monotonic() - call_t0) * 1000, 1)
                        _map_facts.sent(self)  # 3.6.0.2 R38: the provider answered this request: its note is told
                        yield events.phase(state="headers", turn=turn_no, ttfb_ms=ttfb_ms)
                    elif kind == "reasoning_started":
                        # Halo 2.0.1: oai_stream.py's own real-time marker --
                        # the chat dialect never emits a translated event for
                        # reasoning deltas themselves (captured silently,
                        # displayed as one lump once the stream ends), so
                        # without this signal `first_token` would wrongly
                        # fire on whatever REAL content (text/tool) streams
                        # next instead of the reasoning that genuinely
                        # arrived first on the wire.
                        if first_reasoning_ms is None:
                            first_reasoning_ms = round((time.monotonic() - call_t0) * 1000, 1)
                        if not chunk_started[0]:
                            chunk_started[0] = True
                            yield events.phase(state="first_token", turn=turn_no, kind="reasoning")
                    elif kind == "tool_started":
                        # Halo 2.0.1: same idea as "reasoning_started" --
                        # oai_stream.py's `content_block_start(tool_use)`
                        # only fires at `_finalize()` (stream end) for the
                        # chat dialect, well after the tool call's arguments
                        # actually started streaming; this marker is the
                        # real-time signal.
                        if first_tool_ms is None:
                            first_tool_ms = round((time.monotonic() - call_t0) * 1000, 1)
                        if not chunk_started[0]:
                            chunk_started[0] = True
                            yield events.phase(state="first_token", turn=turn_no, kind="tool")
                    # H10 Part A: time-to-first-content-block, measured from
                    # `call_t0` (the FIRST attempt) so a call that needed a
                    # 429/5xx retry still reports the real user-visible wait.
                    if ttft_ms is None and kind == "content_block_start":
                        ttft_ms = round((time.monotonic() - call_t0) * 1000, 1)
                        block_kind = (ev.get("content_block") or {}).get("type")
                        token_kind = {"thinking": "reasoning", "tool_use": "tool"}.get(block_kind, "text")
                        if token_kind == "text":
                            first_text_ms = ttft_ms
                        elif token_kind == "tool" and first_tool_ms is None:
                            first_tool_ms = ttft_ms  # native-Anthropic path (no "tool_started" marker there)
                        elif token_kind == "reasoning" and first_reasoning_ms is None:
                            first_reasoning_ms = ttft_ms  # native Anthropic thinking -- a real wire block opened
                        # Halo 2.0.1: `chunk_started[0]` is the SINGLE
                        # authoritative "first_token already fired" flag,
                        # shared with the "reasoning_started"/"tool_started"
                        # real-time markers above -- a native thinking block
                        # that already fired via neither marker (the chat-
                        # dialect-only signals) still only reports
                        # "first_token" once, for whichever kind got here
                        # first chronologically.
                        if not chunk_started[0]:
                            chunk_started[0] = True
                            yield events.phase(state="first_token", turn=turn_no, kind=token_kind)
                    if kind == "message_start":
                        yield events.message_start(turn=turn_no, model=self.model_ref.raw)
                        # finding 15 (major, h4-h5-h3c review), point 3:
                        # Anthropic's OWN initial usage (input_tokens,
                        # cache_creation_input_tokens, cache_read_
                        # input_tokens) arrives ONLY on message_start, not
                        # message_delta (which typically only ever updates
                        # output_tokens) -- ignored entirely before, so a
                        # native-dialect turn's usage/cost/context%
                        # reporting was missing everything but output
                        # tokens. `.update()` here, `.update()` again on
                        # message_delta below: the delta's own later keys
                        # (a growing output_tokens as the reply streams)
                        # correctly win over this initial snapshot.
                        start_usage = (ev.get("message") or {}).get("usage")
                        if isinstance(start_usage, dict):
                            usage.update(start_usage)
                    elif kind == "content_block_start":
                        block = ev.get("content_block") or {}
                        idx = ev.get("index", len(assistant_blocks))
                        while len(assistant_blocks) <= idx:
                            assistant_blocks.append(None)
                        btype = block.get("type")
                        if btype == "text":
                            assistant_blocks[idx] = {"type": "text", "text": ""}
                        elif btype == "thinking":
                            assistant_blocks[idx] = {"type": "thinking", "text": "", "signature": block.get("signature", "")}
                        elif btype == "tool_use":
                            assistant_blocks[idx] = {"type": "tool_use", "id": block.get("id"),
                                                      "name": block.get("name"), "input": {}}
                            partial_json[idx] = ""
                            yield events.Event("tool_use_start", {"id": block.get("id"), "name": block.get("name")}, turn=turn_no)
                    elif kind == "content_block_delta":
                        idx = ev.get("index", 0)
                        delta = ev.get("delta") or {}
                        dtype = delta.get("type")
                        if idx >= len(assistant_blocks) or assistant_blocks[idx] is None:
                            continue
                        if dtype == "text_delta":
                            text = delta.get("text", "")
                            text = text if isinstance(text, str) else str(text)  # never crash on a non-str delta
                            assistant_blocks[idx]["text"] += text
                            yield events.text_delta(text, index=idx, turn=turn_no)
                            if loop_guard is not None and (_seen := loop_guard.feed(text)):
                                self._dialect_loop = _seen  # the ledger line's `loop` (dialect_refine turns it on)
                                if _seen == "stop":
                                    loop_cut = True
                                    break
                        elif dtype == "thinking_delta":
                            # finding 15 (major, h4-h5-h3c review), point 1:
                            # the wire key is `thinking`, not `text` --
                            # every native Anthropic thinking_delta event's
                            # actual content was silently dropped (read as
                            # "" every time) before this fix.
                            text = delta.get("thinking", "")
                            text = text if isinstance(text, str) else str(text)
                            assistant_blocks[idx]["text"] += text
                            yield events.thinking_delta(text, index=idx, turn=turn_no)
                            # Halo 2.0.1 W2a telemetry: counts REAL
                            # incremental native-thinking wire deltas --
                            # ">1" feeds `reasoning_streamed` below (the
                            # native Anthropic dialect genuinely streams
                            # reasoning; a count of exactly 0 or 1 means an
                            # empty/trivial "display omitted" block, not
                            # worth calling "streamed").
                            native_thinking_delta_count += 1
                        elif dtype == "signature_delta":
                            assistant_blocks[idx]["signature"] = assistant_blocks[idx].get("signature", "") + str(delta.get("signature", ""))
                        elif dtype == "input_json_delta":
                            partial_json[idx] = partial_json.get(idx, "") + delta.get("partial_json", "")  # ACCUMULATE, never overwrite
                    elif kind == "content_block_stop":
                        idx = ev.get("index", 0)
                        if idx in partial_json and idx < len(assistant_blocks) and assistant_blocks[idx] is not None:
                            raw = partial_json.pop(idx)
                            try:
                                assistant_blocks[idx]["input"] = json.loads(raw) if raw.strip() else {}
                            except json.JSONDecodeError:
                                assistant_blocks[idx]["input"] = {}
                                assistant_blocks[idx]["_raw_unparsed"] = raw
                    elif kind == "message_delta":
                        delta = ev.get("delta") or {}
                        if delta.get("stop_reason") is not None:
                            stop_reason = delta.get("stop_reason")
                        if isinstance(ev.get("usage"), dict):
                            usage.update(ev["usage"])
                        if isinstance(ev.get("harness_meta"), dict):
                            harness_meta = ev["harness_meta"]
                    elif kind == "error":
                        wire_error = ev.get("error") or {}
                        break
                    # "ping"/"message_stop": nothing to translate
            except (ContextOverflow, ProviderNotConfigured, UpstreamError) as e:
                # Phase 1 (translate + connect, before anything is yielded)
                # raises these as plain Python exceptions, not wire "error"
                # events -- caught here so they get the SAME retry/terminal
                # handling as a phase-2 wire error below.
                phase1_failure = e
            finally:
                gen.close()  # always close the upstream generator
                watcher_stop.set()
                if watcher is not None:
                    watcher.join(timeout=0.5)

            if silent_fired.is_set() and not self.abort.is_set() and not self._pending_steer():
                # Halo 3.2.2.0 R4: nothing arrived for `silent_restart_s` --
                # the same request goes out once more; that attempt has no
                # silent limit (it waits the provider's read timeout). Free
                # against the retry ladder, like a steer-restart below.
                silent_resent = True
                yield events.turn_marker("resend", f"↳ no data for {silent_limit:g} s, resending the call",
                                         turn=turn_no, after_s=silent_limit)
                ttfb_ms = None
                attempts -= 1
                continue
            if steer_restart_event.is_set() and not self.abort.is_set():
                # GLM-brief.md item 3: the watcher above force-closed this
                # silently-blocked call -- `gen` is therefore already fully
                # drained (stream.py's own `_Aborted`/abort-polling returns
                # a cleanly-exhausted generator, exactly like a real
                # interrupt would, but `self.abort` itself was never
                # touched -- see `_EitherAbort`). Apply the queued steer(s)
                # NOW (the same machinery an ordinary mid-stream steer
                # uses) and rebuild the request from the updated log before
                # retrying -- never counted against `effort_*_retried`'s
                # one-shot flags or any retry-ladder cap, since nothing
                # here was a provider failure.
                with self._steer_lock:
                    pending_preview = list(self._steer_queue)
                applied = yield from self._apply_pending_steers_events(turn_no)
                if applied:
                    yield events.steer_restart(", ".join(pending_preview), turn=turn_no)
                _, _, _, body = self._derive_and_build(tool_choice=tool_choice, no_tools=no_tools)
                req = self._build_request(body)
                # Halo 2.0.1: unlike an ordinary 429/5xx retry (where
                # `ttfb_ms` correctly keeps measuring "time since call_t0
                # to the first attempt that got anywhere"), a steer-restart
                # deliberately THROWS AWAY an attempt that already passed
                # headers (that's the whole point -- it was silent AFTER
                # them) -- reset so the retried attempt gets its own fresh
                # "headers" phase event instead of the UI skipping straight
                # from "sending" to "first token" with no transition in
                # between. `first_text_ms`/`first_tool_ms`/`first_
                # reasoning_ms` need no such reset: the restart only ever
                # fires while `chunk_started[0]` is still False, i.e. before
                # any of the three could have been set.
                ttfb_ms = None
                # review finding 19: this `continue` re-enters the loop
                # through `attempts += 1` at its top, but a steer-restart is
                # explicitly "never counted against ... any retry-ladder
                # cap" (comment above) -- undo that increment here so a
                # restart is free, exactly as documented, instead of
                # silently lengthening the next real 429/5xx backoff and
                # eventually starving MAX_RETRIES or the fallback trigger.
                attempts -= 1
                continue

            if self.abort.is_set():
                # U2/review finding 2: an interrupt (Esc/Ctrl+C in the
                # TUI, or a UI `quit`) cuts this call short -- never
                # retried, never dressed up as a provider failure;
                # `_turn_body` reports it as `turn_done(reason=
                # "interrupted")`. The old behaviour silently DROPPED
                # whatever text/thinking had already streamed -- logged
                # here instead, so the transcript/model both see exactly
                # what was cut off rather than a gap.
                partial = [b for b in assistant_blocks if b is not None and b.get("type") in ("text", "thinking")]
                for b in partial:
                    if isinstance(b.get("text"), str):
                        b["text"] = repair_truncated_text(b["text"])
                if partial:
                    partial.append({"type": "text", "text": "[Request interrupted by user]"})
                    self.log.append_assistant(content=partial, stop_reason="interrupted")
                self._log_call_failure("aborted", retries=attempts - 1)
                return None

            if loop_cut:
                # Halo 3.3.6.0 R4: the loop guard (providers/dialect_apply.LoopGuard) saw the same span three times:
                # the stream stops, the repeats are cut off the reply, one line says so; never retried
                _drop = len(loop_guard.text) - (loop_guard.cut_at or len(loop_guard.text))
                for b in reversed([b for b in assistant_blocks if b and b.get("type") == "text"]):
                    _keep = max(0, len(b["text"]) - _drop)
                    _drop -= len(b["text"]) - _keep
                    b["text"] = b["text"][:_keep].rstrip()
                    if _drop <= 0:
                        break
                for idx in list(partial_json.keys()):
                    if idx < len(assistant_blocks):
                        assistant_blocks[idx] = None
                stop_reason = stop_reason or "end_turn"
                yield events.turn_marker("local", f"↳ {self.model_ref.raw} started repeating; stopped", turn=turn_no)
                break

            if steered_cut:
                # scope 0(c): the stream was cut for a queued steer, not
                # an error -- any tool_use block that never reached its
                # own content_block_stop (input never parsed) is dropped;
                # a block that DID already close (rare, but the steer may
                # have been noticed on the very next chunk after one
                # finished) still SURVIVES into the logged assistant
                # message (it must be, to keep wire pairing valid -- see
                # `_assistant_block_is_replayable`), but H5c finding 6:
                # `_dispatch_tools`' own top-of-loop `_pending_steer()`
                # check now stops it from ever being DISPATCHED -- "running
                # tools allowed to finish" never applied to it in the first
                # place, since `dispatch()` was never actually called for
                # it (it hadn't started, just finished FORMING). Falls
                # straight through to a normal, un-retried result (never
                # the empty-completion-retry path below -- an intentional
                # cut is not a provider failure).
                for idx in list(partial_json.keys()):
                    if idx < len(assistant_blocks):
                        assistant_blocks[idx] = None
                break

            if phase1_failure is not None:
                if isinstance(phase1_failure, ContextOverflow):
                    e = phase1_failure
                    # Round 5e: counted regardless of overflow_handled (a
                    # trigger for `_maybe_escalate`'s own "did this turn
                    # hit context_overflow" check, below -- a second
                    # overflow after the compaction retry still counts).
                    self._turn_context_overflow_count += 1
                    if not overflow_handled and self.route.dialect == "ollama":
                        # 3.6.0.20 E8 after the check: a first request is never compacted (nothing earlier exists)
                        from halo_harness.agent.ollama_window import first_refused_line
                        _refused = first_refused_line(self, e.prompt_tokens)
                        if _refused:
                            self._log_call_failure("overflow", retries=attempts - 1)
                            yield events.error(_refused, turn=turn_no, err_type="context_overflow",
                                               category=CONTEXT_WINDOW_EXCEEDED)
                            return None
                    if not overflow_handled:
                        # H5 scope B: signal the caller (_turn_body) to run
                        # one compaction pass and retry this SAME step once
                        # -- `overflow_handled=True` on that retry means a
                        # SECOND overflow falls through to the terminal
                        # error below instead of looping forever.
                        return _OVERFLOW_NEEDS_COMPACTION
                    self._log_call_failure("overflow", retries=attempts - 1)
                    yield events.error(
                        f"context window overflow (limit={e.limit} tokens, prompt~={e.prompt_tokens}) -- "
                        f"compaction did not free enough room; try `/compact <instructions>` to focus the "
                        f"summary, or start a new session",
                        turn=turn_no, err_type="context_overflow", category=CONTEXT_WINDOW_EXCEEDED,
                    )
                    return None
                if isinstance(phase1_failure, ProviderNotConfigured):
                    yield events.error(str(phase1_failure), turn=turn_no, err_type="not_configured")
                    return None
                e = phase1_failure  # UpstreamError
                if e.err_type == PROMPT_TRIMMED and self.route.dialect == "ollama":
                    # Halo 3.2.3.0 R1: Ollama's 500 "no user query found in
                    # messages" -- the window trimmed the user's turn away.
                    # The recovery is the retry: raise the window or compact,
                    # once per turn; never the same request again.
                    self._log_call_failure(self._status_label(e.status), retries=attempts - 1)
                    _recovery = yield from self._ollama_trimmed(turn_no, None, body, overflow_handled,
                                                                raw_message=e.message)
                    if _recovery is None or _recovery is _OVERFLOW_NEEDS_COMPACTION:
                        return _recovery
                    body, req = _recovery
                    attempts -= 1
                    continue
                if is_reasoning_replay_bug(e.message):
                    # finding 7: a direct phase-1 400 (Databricks/DeepSeek)
                    # is checked too, not just a phase-2 wire error -- this
                    # ALWAYS means OUR OWN reasoning-replay logic has a bug.
                    yield events.error(f"reasoning-replay bug (never retried): {e.message}", turn=turn_no, err_type="reasoning_replay_bug")
                    return None
                # Halo 2.0.2 round 5 item 1/4: same reasoning as the effort-
                # field comment just below -- a non-2xx HTTP response
                # (Databricks' own `unknown field "tools"`, OpenRouter's
                # `no endpoints... support tool use`) is rejected before
                # any SSE starts, so THIS is where it's actually caught for
                # a request that genuinely went out with `tools` (the
                # `wire_error` branch below keeps its own copy as the
                # backstop for a dialect that surfaces it mid-stream
                # instead). Learn it (Databricks only) so the NEXT request
                # against this exact endpoint never pays for the round trip
                # again, then end the turn with a clear, never-retried
                # error -- never silently drop tools and keep going.
                if is_tools_rejected_message(e.message) and body.get("tools"):
                    if self.route.provider == "databricks":
                        from halo_harness.providers.learned_rules import learn_tools_rejected
                        learn_tools_rejected(self.state_dir, "databricks", self.model_ref.model)
                    self._log_call_failure(self._status_label(e.status), retries=attempts - 1)
                    yield events.error(
                        f"{self.model_ref.raw} does not accept tool calls ({e.message}) -- "
                        "use the judge role instead of the session model",
                        turn=turn_no, err_type="tools_not_supported",
                    )
                    return None
                # 1.0.1 hotfix 19.3: an effort-field 400 is a phase-1
                # failure too, not a phase-2 (mid-stream) wire_error -- a
                # non-2xx HTTP response is rejected before any SSE ever
                # starts, so it's ALWAYS raised as this UpstreamError, never
                # reaches the `wire_error is not None` branch below (which
                # still carries its own COPY of this same check, as a
                # backstop for any dialect that somehow surfaces it
                # mid-stream instead). See that branch's own comment for
                # the full rationale.
                if is_effort_with_tools_rejected_message(e.message) and not effort_none_retried:
                    # 1.0.1 hotfix 22: the gpt-6-family-specific wording --
                    # dropping the field is not enough (the endpoint's own
                    # default is not none either), so this sets it
                    # explicitly instead of stripping it.
                    effort_none_retried = True
                    log.warning("reasoning_effort+tools rejected by upstream (%s) -- retrying once with "
                                "reasoning_effort='none'", e.message)
                    body = {**body, "reasoning_effort": "none"}
                    body.pop("reasoning", None)  # host_specific_fields shape -- never both at once
                    req = self._build_request(body)
                    continue
                if is_effort_rejected_message(e.message) and not effort_stripped_retried:
                    # 1.0.1 fixpass finding 10: reachable even after a failed
                    # "none" retry just above (independent flag) -- e.g. this
                    # message matched BOTH checks and "none" itself 400'd
                    # again; stripping the field entirely is the fallback.
                    effort_stripped_retried = True
                    log.warning("effort field rejected by upstream (%s) -- retrying once with it removed", e.message)
                    body = {k: v for k, v in body.items()
                             if k not in ("thinking", "output_config", "reasoning", "reasoning_effort")}
                    req = self._build_request(body)
                    continue
                # Halo 2.0.5 round 3 (G1): the generalised learned-param
                # engine -- everything the checks above don't already own
                # (and the effort family too, on a wording neither
                # recognizes, e.g. a bare "unknown field" 400). One retry,
                # applied to `body` the same way the effort-specific
                # retries above already do; persisted only once the retry
                # is CONFIRMED to have worked (the clean-stream section
                # below) -- never here, where it has only been PLANNED.
                if not param_fix_retried:
                    from halo_harness.providers.learned_params import apply_param_fix, detect_param_rejection
                    _status_for_fix = e.upstream_status if e.upstream_status is not None else e.status
                    _fix = detect_param_rejection(_status_for_fix, e.message, body)
                    if _fix is not None:
                        param_fix_retried = True
                        param_fix_pending = _fix
                        log.warning("%s rejected on this endpoint (%s) -- retrying once", _fix.field, e.message)
                        body = apply_param_fix(body, _fix)
                        req = self._build_request(body)
                        continue
                # H5 scope F item 2: OpenCode's message-pattern classifier
                # (Appendix B) is OR'd onto the existing status-table
                # decision -- either one saying "retry" is enough; only
                # BOTH saying "don't" stops the ladder. `retry_delay_ms`
                # (Appendix B's jittered 2s*2^n / retry-after-ms / retry-
                # after formula) drives the actual wait, still capped by
                # `_MAX_RETRY_WAIT_S` the same way the old ladder was.
                #
                # 1.0.1 hotfix 2: a connect-phase failure (DNS/refused/
                # unreachable/our own bounded-connect timeout --
                # recognized by `providers.http.is_connect_failure_message`,
                # the canonical "cannot resolve/reach <host> ..." lead-in
                # EVERY connect failure's message carries, whichever wire
                # mapper (`databricks_unreachable_response`/
                # `map_upstream_error`) re-wrapped it -- NEVER rides this
                # ladder, full stop. Checked BEFORE `is_retryable_message`,
                # which would otherwise blanket-retry it anyway (status is
                # always 502, and that function retries any status>=500
                # regardless of message). 2.0.1 finding 18: phase 1
                # (`_run_phase1_attempts`/`_run_phase1_anthropic`) no longer
                # retries a connect-phase failure AT ALL (a retry cannot
                # help DNS) -- this `UpstreamError` is raised straight from
                # phase 1's own first and only attempt, so this is correctly
                # terminal here either way -- retrying a DNS failure on a
                # 1-16s timer just repeats the identical failure, slower.
                if is_connect_failure_message(e.message) or is_offline_refusal_message(e.message):
                    self._log_call_failure(self._status_label(e.status), retries=attempts - 1)
                    yield events.error(e.message, turn=turn_no, err_type=e.err_type, retryable=False,
                                        category=overflow_classifier(e.status, e.message))
                    return None
                merged_retryable = e.retryable or is_retryable_message(
                    e.status, e.message, host=self.model_ref.provider,
                )
                # Halo 2.0.5 round 4: on a GOVERNED route the Governor (at
                # providers/http.py's choke point) already paced and
                # retried overload statuses itself -- this ladder no longer
                # sleeps and re-sends those (a second backoff loop on the
                # same 429 doubles the wall time); the error surfacing
                # here means the Governor's own `max_retries` ran out, so
                # fall straight through to the fallback model / the error
                # line below. Non-overload retryables (a spurious 404, an
                # empty completion retry, anything not in the Governor's
                # overload set) keep this ladder exactly as before.
                from halo_harness.local_pool.degrade import is_pool_ref as _is_pool  # 3.3.8.0 R3: fails once, said
                if merged_retryable and attempts <= max_retries_for(self.model_ref.provider, e.err_type) \
                        and not _overload_owned_by_governor(e.status, e.message) and not _is_pool(self.model_ref):
                    hdrs = {"retry-after": e.retry_after} if e.retry_after else {}
                    delay = _capped_retry_delay(attempts, hdrs)
                    if self._abort_sleep(delay):
                        return None
                    continue
                # must-do 3: overflow_classifier gives the CALLER a
                # dsh-style taxonomy bucket (AUTH/RATE_LIMIT/CONTEXT_WINDOW_
                # EXCEEDED/PROVIDER_FAILURE/...) alongside the raw
                # per-source wire err_type, so it can react by KIND of
                # failure without parsing vendor-specific strings itself.
                self._log_call_failure(self._status_label(e.status), retries=attempts - 1)
                # W5 (carried from W4a): the ladder for THIS model is
                # exhausted on a retryable (5xx/429-class) failure -- try
                # the next `--fallback-model` entry (if any) before giving
                # up on the step entirely.
                if merged_retryable:
                    fallback = yield from self._try_fallback_after_exhaustion(tool_choice, no_tools)
                    if fallback is not None:
                        body, req = fallback
                        attempts = 0
                        continue
                # Halo 2.0.4 round 3 (deliverable 4, added after the round 2
                # live checks): retries just exhausted on a repeated upstream
                # failure with no working fallback -- `e.message` alone (the
                # translated sentence from `providers.errors.map_upstream_
                # error`) drops the LAST upstream status Halo actually
                # observed; `e.upstream_status` (the RAW status, before that
                # function's own client-facing remap -- e.g. a real 502
                # becomes client status 529) is preferred so the line names
                # the exact number the gateway answered, never Halo's own
                # substitute. This is the ONE string every surface shows: the
                # print-mode `result` (output.PrintModeSink.finish), its
                # stderr line, and the TUI's error note/notification (tui/
                # dispatch.py's own "error" handler prints `message` as-is).
                display_status = e.upstream_status if e.upstream_status is not None else e.status
                if _is_pool(self.model_ref):  # the pool's line: degraded (worker2 down), the request not retried
                    from halo_harness.local_pool.degrade import failed_line
                    e.message, display_status = failed_line(e.message, self.state_dir, display_status), None
                yield events.error(f"HTTP {display_status}: {e.message}" if display_status else e.message,
                                    turn=turn_no, err_type=e.err_type, retryable=e.retryable,
                                    category=overflow_classifier(e.status, e.message))
                return None

            if wire_error is not None:
                message = wire_error.get("message", "unknown upstream error")
                if is_reasoning_replay_bug(message):
                    yield events.error(f"reasoning-replay bug (never retried): {message}", turn=turn_no, err_type="reasoning_replay_bug")
                    return None
                if is_tools_rejected_message(message) and body.get("tools"):
                    # Halo 2.0.2 round 5 item 1/4: the LIVE twin of
                    # `request.ToolsNotSupported` -- this endpoint had no
                    # row/pattern/learned-rule telling Halo up front, so
                    # the request already went out with `tools` and got
                    # refused at the wire (Databricks' own `unknown field
                    # "tools"`, or OpenRouter's `no endpoints... support
                    # tool use`). Learn it (Databricks only -- the same
                    # per-endpoint cache `reasoning_effort_with_tools`
                    # already uses) so the NEXT request against this exact
                    # endpoint never pays for the round trip again, then
                    # end the turn with a clear, never-retried error --
                    # never silently drop tools and keep going, which would
                    # break this session's whole tool-using premise.
                    if self.route.provider == "databricks":
                        from halo_harness.providers.learned_rules import learn_tools_rejected
                        learn_tools_rejected(self.state_dir, "databricks", self.model_ref.model)
                    yield events.error(
                        f"{self.model_ref.raw} does not accept tool calls ({message}) -- "
                        "use the judge role instead of the session model",
                        turn=turn_no, err_type="tools_not_supported",
                    )
                    return None
                # 1.0.1 hotfix 19.3: a 400 naming the effort field itself
                # (verified wording: `output_config.effort: Input should be
                # 'low', 'medium', 'high' or 'max'`) retries ONCE with every
                # effort-related field stripped from the body -- omitting it
                # always falls back to the provider's own default on every
                # dialect, so this can only turn a hard failure into a
                # successful turn at a slightly lower effort, never the
                # reverse. `clamp_effort` (providers/profiles.py) already
                # prevents the KNOWN case (`xhigh` on an Anthropic route)
                # from ever reaching here; this is the backstop for a route
                # whose accepted set isn't modeled correctly yet.
                if is_effort_with_tools_rejected_message(message) and not effort_none_retried:
                    effort_none_retried = True
                    log.warning("reasoning_effort+tools rejected by upstream (%s) -- retrying once with "
                                "reasoning_effort='none'", message)
                    body = {**body, "reasoning_effort": "none"}
                    body.pop("reasoning", None)
                    req = self._build_request(body)
                    continue
                if is_effort_rejected_message(message) and not effort_stripped_retried:
                    # 1.0.1 fixpass finding 10: independent flag -- see the
                    # matching UpstreamError branch's own comment above.
                    effort_stripped_retried = True
                    log.warning("effort field rejected by upstream (%s) -- retrying once with it removed", message)
                    body = {k: v for k, v in body.items()
                             if k not in ("thinking", "output_config", "reasoning", "reasoning_effort")}
                    req = self._build_request(body)
                    continue
                # Halo 2.0.5 round 3 (G1): the SAME generalised learned-
                # param engine as the matching UpstreamError branch above --
                # `wire_error` carries no raw status of its own (just
                # `type`/`message`), so this backstop (a dialect that
                # somehow surfaces a param rejection mid-stream instead of
                # as an upfront 400) treats it as the 400-class failure it
                # always actually is on every dialect this shape has been
                # seen on.
                if not param_fix_retried:
                    from halo_harness.providers.learned_params import apply_param_fix, detect_param_rejection
                    _fix = detect_param_rejection(400, message, body)
                    if _fix is not None:
                        param_fix_retried = True
                        param_fix_pending = _fix
                        log.warning("%s rejected on this endpoint (%s) -- retrying once", _fix.field, message)
                        body = apply_param_fix(body, _fix)
                        req = self._build_request(body)
                        continue
                retryable = wire_error.get("type") in ("overloaded_error", "rate_limit_error", "api_error")
                merged_retryable = retryable or is_retryable_message(
                    wire_error.get("status"), message, host=self.model_ref.provider,
                )
                # 2.0.5 round 4: same Governor ownership rule as the
                # UpstreamError branch above -- no second overload backoff
                # loop on a governed route. The status is NOT passed: a
                # wire error's `status` is the code an error chunk carried
                # INSIDE a 200 stream, which the Governor (it paces HTTP
                # response statuses) never saw, so this ladder owns it.
                wire_max_retries = max_retries_for(self.model_ref.provider, wire_error.get("type"))
                if merged_retryable and attempts <= wire_max_retries and not _overload_owned_by_governor(
                        None, message):
                    hdrs = {"retry-after": wire_error.get("retry_after")} if wire_error.get("retry_after") else {}
                    delay = _capped_retry_delay(attempts, hdrs)
                    if self._abort_sleep(delay):
                        return None
                    continue
                # a wire error drops the partial reply -- never committed to the log
                wire_status = wire_error.get("status") or _WIRE_ERROR_TYPE_TO_STATUS.get(wire_error.get("type"), 500)
                self._log_call_failure(self._status_label(wire_status), retries=attempts - 1)
                # W5 (carried from W4a): same fallback attempt as the
                # UpstreamError branch above, for a retryable failure that
                # arrived as a wire_error dict instead of a raised exception.
                if merged_retryable:
                    fallback = yield from self._try_fallback_after_exhaustion(tool_choice, no_tools)
                    if fallback is not None:
                        body, req = fallback
                        attempts = 0
                        continue
                yield events.error(message, turn=turn_no, err_type=wire_error.get("type", "error"),
                                    category=overflow_classifier(wire_status, message))
                return None

            # A clean stream from here on.
            if harness_meta.get("ignored_parameters_header") and self.route.provider == "experiential":
                # Halo 2.0.4 round 2 (research doc section 3.1): the
                # gateway disclosed which fields THIS request sent that
                # the serving rung couldn't honor -- learned once per
                # model (same per-endpoint cache `learn_tools_rejected`
                # already uses) and surfaced as a ONE-TIME plain notice,
                # never repeated every turn against an unchanged value.
                # Non-terminal -- the turn itself already succeeded.
                from halo_harness.providers.learned_rules import learn_ignored_params, learned_ignored_params
                _ignored = harness_meta["ignored_parameters_header"]
                if learned_ignored_params(self.state_dir, "experiential", self.model_ref.model) != _ignored:
                    learn_ignored_params(self.state_dir, "experiential", self.model_ref.model, _ignored)
                    yield events.notification(
                        f"{self.model_ref.raw}: the gateway dropped some request fields the serving "
                        f"rung couldn't honor ({_ignored})", level="info")
            if harness_meta.get("model_context_window_exceeded"):
                # GLM-brief.md item 3 / W2-plan item 3: a chat-dialect
                # gateway can end an otherwise-clean 200 stream with
                # `finish_reason: "model_context_window_exceeded"` --
                # mirrors the phase-1 `ContextOverflow` handling above
                # exactly (same sentinel, same compaction-then-retry-once
                # contract, same terminal wording/category on a SECOND
                # overflow), since this is the identical failure arriving
                # mid-stream instead of as an upfront 400.
                self._turn_context_overflow_count += 1  # round 5e, see the phase-1 branch's matching comment
                if not overflow_handled:
                    return _OVERFLOW_NEEDS_COMPACTION
                self._log_call_failure("overflow", retries=attempts - 1)
                yield events.error(
                    "context window overflow (reported by the model mid-reply) -- compaction did not "
                    "free enough room; try `/compact <instructions>` to focus the summary, or start a "
                    "new session",
                    turn=turn_no, err_type="context_overflow", category=CONTEXT_WINDOW_EXCEEDED,
                )
                return None
            # Halo 2.0.7 cyber Pillar 1 (filter-aware routing): every filter
            # signal -- GLM's `finish_reason: "sensitive"`, the generic
            # `content_filter`, a native Anthropic `stop_reason: "refusal"`
            # -- is a provider content filter, NOT an answer. The filtered
            # attempt is NEVER persisted as an assistant turn (this branch
            # sits above the log write, and `continue`-ing the ladder
            # discards `assistant_blocks`): the observation is recorded in
            # the measured filter census (Pillar 1.2,
            # providers/filter_census.py), the user is told, and the request
            # is rerouted to the next fallback lane (Pillar 1.3 -- a
            # DIFFERENT provider may serve what this one filtered; re-running
            # against the SAME model would just repeat, which is why the
            # lane comes from the fallback chain, never an in-place retry).
            # With no lane left, the pre-1.3 GLM contract stands: a clear,
            # never-retried error carrying whatever text DID stream.
            _filter_reason = None
            if harness_meta.get("content_filter_finish"):
                _filter_reason = "content_filter"
            elif harness_meta.get("sensitive_finish"):
                _filter_reason = "sensitive"
            elif stop_reason == "refusal":
                _filter_reason = "refusal"
            if _filter_reason is not None:
                from halo_harness.providers.filter_census import record_filter_observation
                record_filter_observation(self.state_dir, self.model_ref.raw, _filter_reason)
                self._log_call_failure(_filter_reason, retries=attempts - 1)
                _filtered_text = "".join(
                    b.get("text", "") for b in assistant_blocks if b and b.get("type") == "text")
                if _filtered_text:
                    yield events.notification(
                        f"{self.model_ref.raw} filtered the reply ({_filter_reason}): "
                        f"{_filtered_text[:200]}", level="warning")
                fallback = yield from self._try_fallback_after_exhaustion(tool_choice, no_tools)
                if fallback is not None:
                    yield events.notification(
                        f"rerouting the filtered request to {self.model_ref.raw}")
                    body, req = fallback
                    attempts = 0
                    continue
                yield events.error(
                    f"upstream filtered the reply ({_filter_reason}) and no fallback lane is "
                    f"configured (--fallback-model): {(_filtered_text or '(no message)')[:400]}",
                    turn=turn_no, err_type=_filter_reason,
                )
                return None
            if harness_meta.get("length_with_minimal_output"):
                # finding 3: finish_reason=length with <=1 output token is
                # indistinguishable from a genuine per-endpoint cap -- a
                # provider failure to re-route/re-pin, never retried in place.
                yield events.error(
                    "upstream returned finish_reason=length with essentially no output "
                    "(provider failure -- try a lower --effort or a different model/pin)",
                    turn=turn_no, err_type="provider_failure",
                )
                return None

            text_so_far = "".join(b.get("text", "") for b in assistant_blocks if b and b.get("type") == "text")
            tool_use_count = sum(1 for b in assistant_blocks if b and b.get("type") == "tool_use")
            if self.route.dialect == "ollama" and not thinking_retried:  # 3.3.6.0 R1 (agent/local_failure.py)
                from halo_harness.agent.local_failure import thinking_retry
                _fix = thinking_retry(body, assistant_blocks, text_so_far, tool_use_count, harness_meta)
                if _fix is not None:
                    thinking_retried = True
                    body, _line = _fix
                    req = self._build_request(body)
                    yield events.turn_marker("local", f"↳ {_line}", turn=turn_no)
                    continue
                if not text_so_far.strip() and not tool_use_count and stop_reason != "tool_use":
                    from halo_harness.agent.local_failure import no_tools_line  # probed: no tool calling, say why
                    _local_line = no_tools_line(self)
                    if _local_line is not None:
                        from halo_harness.agent.degrade import rungs as _rungs
                        if _rungs():
                            yield events.turn_marker("local", f"↳ {_local_line}", turn=turn_no)
                        _lad = yield from self._degrade(turn_no, "no-tools", body)  # 3.3.6.0 R4: the ladder
                        if _lad not in (None, "stop"):
                            body, req = _lad
                            attempts -= 1
                            continue
                        if _lad is None:
                            yield events.error(_local_line, turn=turn_no, err_type="local_model")
                        return None
            if is_retryable_empty_completion(stop_reason=stop_reason, text=text_so_far, tool_use_count=tool_use_count,
                                              tools_present=bool(body.get("tools"))):
                if empty_retried and self.route.dialect == "ollama":  # 3.3.6.0 R1: say why, never a raw error
                    _lad = yield from self._degrade(turn_no, "empty", body)  # 3.3.6.0 R4: the ladder first
                    if _lad not in (None, "stop"):
                        body, req = _lad
                        attempts -= 1
                        continue
                    if _lad == "stop":
                        return None
                    from halo_harness.agent.local_failure import empty_line
                    yield events.error(empty_line(self), turn=turn_no, err_type="local_model")
                    return None
                if not empty_retried:
                    empty_retried = True
                    continue
                yield events.error(
                    "upstream returned an empty completion twice in a row "
                    "(provider failure -- try a lower --effort or a different model/pin)",
                    turn=turn_no, err_type="provider_failure",
                )
                return None
            if effort_none_retried and not effort_stripped_retried and self.model_ref.provider == "databricks":
                # 1.0.1 part 2 fixpass finding 13: `not effort_stripped_
                # retried` -- without it, this block also fired when the
                # "none" retry ITSELF then 400'd again and the SEPARATE
                # strip-the-field retry is what actually succeeded, wrongly
                # learning "none" as this endpoint's permanent rule even
                # though "none" was already proven rejected earlier in this
                # exact retry ladder. Every later session against this
                # endpoint then paid one guaranteed-to-fail request per
                # tool step (the learned "none" value, retried with it
                # stripped every time) and `/effort` showed "none (tools)"
                # for a rule that was never really true.
                # item 22 remainder: this endpoint rejects reasoning_effort
                # alongside tools and a retry with it forced to "none" just
                # succeeded -- remember it for the REST OF THIS SESSION (so
                # every later step sends it correctly the first time,
                # instead of paying for the same failing request again)
                # and in the per-endpoint cache on disk (so the NEXT
                # session against this same endpoint never has to re-learn
                # it live either). A model_table.json row already covering
                # this endpoint means `self.provider_profile.reasoning_
                # effort_with_tools` is already "none" here -- the dataclasses.
                # replace below is then a harmless no-op (same value in,
                # same value out) and the disk write short-circuits too
                # (learn_reasoning_effort_with_tools only ever writes on a
                # real change).
                if self.provider_profile.reasoning_effort_with_tools != "none":
                    self.provider_profile = dataclasses.replace(
                        self.provider_profile, reasoning_effort_with_tools="none")
                from halo_harness.providers.learned_rules import learn_reasoning_effort_with_tools
                learn_reasoning_effort_with_tools(self.state_dir, "databricks", self.model_ref.model, "none")
            if effort_stripped_retried and self.effort is not None:
                # 1.0.1 fixpass finding 10: a successful strip-the-field
                # retry proves THIS session's `self.effort` value is
                # rejected outright on this route -- reset it (rather than
                # leaving it set to the value that just failed) so every
                # LATER step's own first attempt builds its request with no
                # effort field at all, instead of repeating the SAME
                # rejected value first and paying for two requests per step
                # for the rest of the session.
                log.info("effort '%s' rejected on this route -- cleared for the rest of the session "
                         "after a successful strip retry", self.effort)
                self.effort = None
            if param_fix_pending is not None:
                # Halo 2.0.5 round 3 (G1): the retry just confirmed this
                # fix actually works -- persist it now (never merely on
                # having planned/attempted it) and print the one house-
                # voice line this round's brief specifies.
                from halo_harness.providers.learned_params import (
                    describe_fix, learn_param_fix, provider_display_name,
                )
                learn_param_fix(self.state_dir, self.route.provider, self.model_ref.model, param_fix_pending)
                yield events.notification(
                    f"{provider_display_name(self.route.provider)} rejected {param_fix_pending.field} on this "
                    f"endpoint; {describe_fix(param_fix_pending)} and retried; remembered for this endpoint",
                    level="info")
            if self.route.provider == "huggingface":  # 3.3.8.0 R2: the local server's own log (agent/server_log_recovery.py)
                from halo_harness.agent.server_log_recovery import after_call as _server_log_after
                for _line in _server_log_after(self):
                    yield events.turn_marker("local", f"↳ {_line}", turn=turn_no)
            if self.route.dialect == "ollama":
                from halo_harness.agent.local_failure import after_call  # 3.3.6.0 R1: a cold load, an unverified id
                for _line in after_call(self, harness_meta, assistant_blocks):
                    yield events.turn_marker("local", f"↳ {_line}", turn=turn_no)
                # Halo 3.3.6.0 R4: the dialect record -- thinking "strip", and the ledger's refinements
                from halo_harness.providers.dialect_apply import after_reply as _dialect_after, refine_lines
                _dialect_after(self, assistant_blocks)
                for _line in refine_lines(self):
                    yield events.turn_marker("local", f"↳ {_line}", turn=turn_no)
                # Halo 3.3.6.0 R3: the server log's own lines for this call (agent/ollama_log_recovery.py)
                from halo_harness.agent.ollama_log_recovery import after_call as _log_after
                _log = _log_after(self, body, harness_meta)
                for _line in _log["lines"]:
                    yield events.turn_marker("local", f"↳ {_line}", turn=turn_no)
                # Halo 3.2.3.0 R1: Ollama read far fewer tokens than were
                # sent -- the window trimmed the request.
                # A reply cut at the window's end is the same "context full".
                from halo_harness.agent.ollama_window import last_estimate, last_reserve
                from halo_harness.providers.ollama_prompt import is_trimmed, is_window_cut
                _timing = harness_meta.get("timing_ns") or {}
                _seen, _eval = _timing.get("prompt_eval_count"), _timing.get("eval_count")
                _opts = body.get("options") or {}
                _cut = is_window_cut(harness_meta.get("done_reason"), _seen, _eval, _opts.get("num_ctx"),
                                     _opts.get("num_predict"))
                if not _cut:
                    # Halo 3.3.4.0 R3: a reply that used up the room the window left it is a cut too
                    from halo_harness.agent.ollama_window_steward import squeezed_cut
                    _cut = squeezed_cut(self, harness_meta.get("done_reason"), _eval, _opts.get("num_predict"))
                if _cut and getattr(self, "_preflight_sent_now", False):
                    # 3.6.0.19 (its review): a FIRST request that was sent anyway has nothing to compact: a reply cut at
                    # the window stands as the answer, as a chosen cut of the prompt does below. (Before: "compacted and
                    # re-sent", a compaction of a conversation with no earlier answer, then the ladder and an error.)
                    # 3.6.0.20 E8: one not announced stands too, after a raise it may get, with one line
                    # (ollama_window.trim_recovery's "stands")
                    from halo_harness.agent.ollama_window import no_earlier_turn
                    if no_earlier_turn(self):
                        _cut = False
                _trim = _log["trim"] if not getattr(self, "_preflight_sent_now", False) else None  # the log's exact cut
                # 3.6.0.0 R8 fix pass F1: the server's own cut shapes (half the window, front-dropped messages, a
                # count into the reply's room, a count that shrank) -- agent/ollama_window_truth.cut_kind; no log needed
                from halo_harness.agent.ollama_window_truth import take_cut
                _vk = take_cut(self, req)
                _full = (_vk if _vk and _vk["kind"] != "low" and not _trim and not _cut
                         and not getattr(self, "_preflight_sent_now", False) else None)
                if _trim or _cut or _full or (not _log["clean"] and is_trimmed(_seen, last_estimate(self), last_reserve(self))
                                              and not getattr(self, "_preflight_sent_now", False)):  # 3.3.5.0 R4: a chosen cut stands
                    _recovery = yield from self._ollama_trimmed(
                        turn_no, _trim["limit"] if _trim else (_seen + _eval) if _cut else _seen, body, overflow_handled,
                        cut_at=_opts.get("num_ctx") if _cut and not _trim else None, log_trim=_trim,
                        full_at=_opts.get("num_ctx") if _full else None, shape=_full)
                    if _recovery is _TRIM_STANDS:  # 3.6.0.20 E8: a first request's answer stands, its line said
                        break
                    if _recovery is None or _recovery is _OVERFLOW_NEEDS_COMPACTION:
                        return _recovery
                    body, req = _recovery
                    attempts -= 1
                    continue
            break  # a clean, non-empty stream -- proceed to build the result

        reasoning = None
        if harness_meta.get("reasoning_text") or harness_meta.get("reasoning_details"):
            # H2: {"text","details"} carries BOTH pieces (finding 2's second
            # bug -- the old {"format","value"} shape could only ever carry
            # one), so hooks.reasoning_echo can replay whichever (or both,
            # for a dual-field DeepSeek V4 row) the profile needs.
            reasoning = {
                "text": repair_truncated_text(harness_meta.get("reasoning_text") or ""),
                "details": harness_meta.get("reasoning_details"),
            }
            # finding 15: captured OpenAI-dialect reasoning (DeepSeek/Kimi/
            # GLM/... reasoning_content, or OpenRouter reasoning_details)
            # never became a thinking_delta event before -- oai_stream.py
            # only ever surfaces it at stream END (harness_meta), never as
            # incremental wire deltas the way native Anthropic thinking
            # does, so this is necessarily ONE synthetic event carrying the
            # whole captured text, not a true incremental stream; output.py
            # buffers-then-flushes per message anyway (see its own
            # docstring), so this is display-equivalent to a real delta.
            display_text = reasoning["text"] or _reasoning_details_display_text(harness_meta.get("reasoning_details"))
            if display_text:
                yield events.thinking_delta(display_text, index=0, turn=turn_no)
            # Halo 2.0.1 W2a telemetry: a belt-and-suspenders fallback for a
            # reasoning shape that somehow never fired oai_stream.py's own
            # real-time "reasoning_started" marker (every shape that module
            # currently recognizes does -- see its own `_note_reasoning_
            # chunk` call sites) -- `first_reasoning_ms`/the `first_token`
            # phase event must still appear rather than silently missing.
            if first_reasoning_ms is None:
                first_reasoning_ms = round((time.monotonic() - call_t0) * 1000, 1)
            if not chunk_started[0]:
                chunk_started[0] = True
                yield events.phase(state="first_token", turn=turn_no, kind="reasoning")
        # ">1" wire chunks (oai_stream.py's own `reasoning_chunk_count`) OR
        # multiple real native `thinking_delta` events both mean "this
        # gateway genuinely streamed reasoning incrementally" -- see
        # `OpenAIStreamToAnthropic._note_reasoning_chunk`'s own docstring
        # for why the owner's real session logs need this to answer GLM-brief.md
        # item 6's open question (does Databricks stream GLM's reasoning?).
        reasoning_streamed = (native_thinking_delta_count > 1) or (
            (harness_meta.get("reasoning_chunk_count") or 0) > 1)
        cleaned = []
        for b in assistant_blocks:
            if b is None:
                continue
            if b.get("type") in ("text", "thinking") and isinstance(b.get("text"), str):
                b["text"] = repair_truncated_text(b["text"])
            cleaned.append(b)
        # 2.0.7 cyber Pillar 2: the continuous canary rides the success
        # path of every model call (cheap counters + a periodic note; the
        # truncation check compares the usage echo against the request
        # body both already in hand here).
        yield from self._maybe_continuous_canary(turn_no, usage, body)
        return _StepResult(assistant_blocks=cleaned, stop_reason=stop_reason, usage=usage, reasoning=reasoning,
                            body=body, tool_call_flags=harness_meta.get("tool_call_flags") or {},
                            latency_ms=round((time.monotonic() - call_t0) * 1000, 1), ttft_ms=ttft_ms,
                            retries=attempts - 1, status="ok",
                            responding_provider=harness_meta.get("responding_provider"),
                            ttfb_ms=ttfb_ms, first_reasoning_ms=first_reasoning_ms, first_text_ms=first_text_ms,
                            first_tool_ms=first_tool_ms, reasoning_streamed=reasoning_streamed,
                            timing_ns=harness_meta.get("timing_ns"),
                            experiential_meta={
                                "request_id": harness_meta.get("request_id"),
                                "is_byok": harness_meta.get("responding_is_byok"),
                                "gateway_provider": harness_meta.get("gateway_provider"),
                                "gateway_zdr": harness_meta.get("gateway_zdr"),
                                "gateway_route_depth": harness_meta.get("gateway_route_depth"),
                                "gateway_route_reason": harness_meta.get("gateway_route_reason"),
                            } if self.model_ref.provider == "experiential" else None)

    # H10 Part A: "or"|"dbx"|"ant" -- the coarse routing rail
    # (`ModelRef.provider`), independent of which specific backend actually
    # answered (that's `_responding_provider_label` below).
    _ROUTE_LABELS = {"openrouter": "or", "databricks": "dbx", "anthropic": "ant", "experiential": "xp"}

    def _responding_provider_label(self, result: "_StepResult") -> str:
        """The RESPONDING provider, per route: OpenRouter's own per-chunk
        `provider` field when captured (falls back to the bare "openrouter"
        label for a reply that never carried one -- a non-streaming/older
        response shape, or a scripted test upstream); the Databricks
        ENDPOINT NAME (the bare upstream model id, Unity Gateway's own
        naming) for a `dbx:` route; the literal "anthropic" for a native
        `ant:` route. Halo 2.0.4 round 2: `xp:` carries the IDENTICAL
        per-chunk `provider` field OpenRouter does (research doc section
        1/6 -- "experiential_cloud" on the owner's own live `qwen3.8-27b`
        call), same fallback label when a reply never carried one."""
        if self.model_ref.provider == "openrouter":
            return result.responding_provider or "openrouter"
        if self.model_ref.provider == "experiential":
            return result.responding_provider or "experiential"
        if self.model_ref.provider == "databricks":
            return self.model_ref.model
        return "anthropic"

    @staticmethod
    def _status_label(code) -> str:
        """H10 Part A: map an HTTP-ish status code to the `usage.status`
        enum (`429|5xx|connect_error` -- `ok`/`overflow`/`aborted` are set
        by their own call sites directly, never through here)."""
        if code == 429:
            return "429"
        if isinstance(code, int) and 500 <= code < 600:
            return "5xx"
        return "connect_error"

    def _maybe_continuous_canary(self, turn_no: int, usage: dict, body: dict) -> Iterator[events.Event]:
        """Halo 2.0.7 cyber Pillar 2 (continuous canaries): the cheap,
        request-free health check that runs after every successful model
        call -- no extra traffic, everything it reports is already in hand.

        Two signals are immediate (one-time, per session):
          * TRUNCATION: the usage echo accounts for less than half of what
            we estimate was sent (cache reads/writes included in "seen") --
            the provider is silently dropping context.
        One signal is periodic (every N calls / M seconds, env-tunable via
        HALO_CANARY_EVERY_N_CALLS / HALO_CANARY_EVERY_S): the health note
        itself -- calls, filtered, failures, spend, context fill -- so a
        long autonomous run's drift is visible in the transcript instead
        of silently compounding."""
        self._canary_calls += 1
        # Inline image base64 (either wire shape) is left out of the
        # estimate: its characters are not its token cost, and a small image
        # can cost far fewer tokens than any flat guess, so counting it at
        # all could only make this under-echo check fire falsely.
        from halo_harness.providers.config import _strip_image_payloads_for_estimate
        try:
            stripped, _images = _strip_image_payloads_for_estimate(body)
            est = max(1, len(json.dumps(stripped, ensure_ascii=False, default=str)) // 4)
        except Exception:
            est = 0
        # `_total_prompt_tokens` (H5b finding 4): input + cache_read +
        # cache_creation -- the prompt's real size as the provider saw it.
        seen = _total_prompt_tokens(usage) or 0
        if (not self._canary_truncation_noted and est >= 1000 and seen
                and seen < est * 0.5):
            self._canary_truncation_noted = True
            yield events.notification(
                f"canary: context truncation suspected on {self.model_ref.raw} -- the usage echo "
                f"accounts for ~{seen} input tokens of an estimated {est} sent; later turns may "
                f"be missing earlier context", level="warning")
        n_every = _canary_every_n_calls()
        s_every = _canary_every_s()
        now = time.monotonic()
        due = (self._canary_calls - self._canary_last_note_call >= n_every
               or (s_every and now - self._canary_last_note_ts >= s_every))
        if due:
            self._canary_last_note_call = self._canary_calls
            self._canary_last_note_ts = now
            spend = (self.cost_meter.total_usd if self.cost_meter.has_cost_data or self.cost_meter.total_usd > 0 else None)
            fill = (seen / self.model_profile.context_tokens * 100
                    if seen and getattr(self.model_profile, "context_tokens", None) else None)
            parts = [f"{self._canary_calls} calls",
                     f"{self._canary_filtered} filtered",
                     f"{self._canary_failures} failed"]
            if spend is not None:
                parts.append(f"${spend:.4f}{'' if self.cost_meter.has_cost_data else '+'} spent")
            if fill is not None:
                parts.append(f"context ~{min(fill, 999):.0f}%")
            yield events.notification(
                f"canary: {', '.join(parts)} this session (model {self.model_ref.raw})",
                level="info")

    def _log_call_failure(self, status: str, *, retries: int = 0) -> None:
        """H10 Part A: a model call that never produced a `_StepResult` at
        all (every retry exhausted, or a non-retryable failure) previously
        left NO trace in the session log -- `_account_usage` is only ever
        called with a real result. A zero-usage `usage` node with `status`
        set is enough for telemetry.py to count a 429/5xx/connect_error/
        overflow without inventing a second node type; `cost_usd=None`
        (never 0.0) so a stats sum never mistakes "no data" for "free"."""
        # 2.0.7 cyber Pillar 2 (continuous canaries): the ONE choke point
        # every failed call funnels through -- the in-run health note's
        # failure counter.
        self._canary_failures += 1
        if status in ("content_filter", "sensitive", "refusal"):
            self._canary_filtered += 1
        self.log.append_usage(
            {}, None, model=self.model_ref.raw,
            route=self._ROUTE_LABELS.get(self.model_ref.provider, self.model_ref.provider),
            status=status, retries=retries,
            # 2.0.6 round 2: every cost entry names the role that spent
            # it -- the session's own label ("main" for a root session,
            # the bio's role for a child).
            role=self.role_name or "main",
        )

    def _account_usage(self, result: "_StepResult") -> None:
        """Record cost/usage/OTPM bookkeeping for ONE model call's real
        `result.usage` -- called for EVERY `_step` call `_turn_body` makes,
        including one whose assistant content is later discarded (H2 scope
        B's tool_choice=required retry: a discarded attempt still spent
        real tokens against the account, so it must still count here even
        though it never becomes a logged assistant message)."""
        cost = self.cost_meter.add_usage(self.model_ref.provider, result.usage, model=self.model_ref.raw)
        # C-2 finding 8: gated on the CURRENT model (resolved right now,
        # this call), never merely on whether a reference price was ever
        # pinned at session start -- a session that escalated, `/model`-
        # switched, or `--fallback-model`-swapped onto a CLOUD ref must stop
        # accruing "saved" the instant it's no longer actually running
        # locally (the reference price stays pinned from init either way,
        # see `set_savings_reference`'s own docstring; only whether THIS
        # turn's usage gets added against it changes here). Resumes the
        # moment the session is back on a local ref, with no re-pinning
        # needed -- `is_local_model_ref` is checked fresh every call.
        if is_local_model_ref(self.model_ref):
            self.cost_meter.add_savings(result.usage)
        # H10 Part A: telemetry.py's own source of truth -- see
        # `agent/log.py`'s `append_usage` docstring for why these extra
        # keys never touch a derived request.
        xp_meta = result.experiential_meta if self.model_ref.provider == "experiential" else {}
        if xp_meta:
            # Halo 2.0.4 round 5: "/xp routes" shows the LAST captured
            # headers for the slug it's asked about -- a small per-session
            # cache (never persisted; a fresh session has nothing to show
            # until its first `xp:` call), keyed by the bare slug the SAME
            # way `fetch_experiential_routes` is already called with.
            if not hasattr(self, "_xp_last_response_meta"):
                self._xp_last_response_meta = {}
            self._xp_last_response_meta[self.model_ref.model] = xp_meta
        self.log.append_usage(
            result.usage, cost, model=self.model_ref.raw,
            route=self._ROUTE_LABELS.get(self.model_ref.provider, self.model_ref.provider),
            provider=self._responding_provider_label(result), finish_reason=result.finish_reason,
            latency_ms=result.latency_ms, ttft_ms=result.ttft_ms, retries=result.retries, status=result.status,
            ttfb_ms=result.ttfb_ms, first_reasoning_ms=result.first_reasoning_ms,
            first_text_ms=result.first_text_ms, first_tool_ms=result.first_tool_ms,
            reasoning_streamed=result.reasoning_streamed,
            experiential_meta=xp_meta or None,
            role=self.role_name or "main",
        )
        if self.model_ref.provider == "databricks":
            record_databricks_output_tokens(self.model_ref.raw, generated_tokens_for_otpm(result.usage))
        # H5 scope B: the provider's own reported prompt size drives the
        # compaction trigger (`_maybe_auto_compact`) -- "the provider's last
        # prompt_tokens (else estimate)" per the brief. H5b finding 4: on a
        # cached native Claude route (`ant:`, Databricks Claude passthrough)
        # `message_start`'s own `input_tokens` reports ONLY the uncached
        # portion -- verified: a 200k-context session with 150,000 tokens
        # sitting in cache reported `input_tokens=40`, so the trigger
        # (140,000) never fired and auto-compaction silently never ran
        # until a hard overflow. The prompt's REAL size is
        # input + cache_read + cache_creation, everywhere this number is
        # used for anything size-related (the trigger here; context %/
        # status-bar tokens and cost, both already usage-driven elsewhere).
        total_prompt_tokens = _total_prompt_tokens(result.usage)
        if total_prompt_tokens is not None:
            self._last_prompt_tokens = total_prompt_tokens
        if self.model_ref.provider == "ollama" and result.timing_ns:
            self._record_ollama_throughput(result.timing_ns)

    def _record_ollama_throughput(self, timing_ns: dict) -> None:
        """Round 5b (brief item 7): tokens/second and prefill seconds from
        one `ol:` step's own `eval_count`/`eval_duration`/`prompt_eval_
        duration` (Ollama's documented NANOSECOND timing fields) --
        `None` for a figure whose inputs are missing/zero rather than a
        divide-by-zero or a misleading 0. Stashed on `self` for `status_
        event` to include on the NEXT status event (never computed
        twice), and persisted via `ollama_calibrate.record_last_turn_
        throughput` so a separate `halo ollama` CLI process can print it
        too. Never raises -- a malformed timing dict degrades to "nothing
        learned this step", same as a missing one."""
        try:
            eval_count = timing_ns.get("eval_count")
            eval_duration = timing_ns.get("eval_duration")
            prompt_eval_duration = timing_ns.get("prompt_eval_duration")
            tokens_per_second = None
            if (isinstance(eval_count, int) and isinstance(eval_duration, (int, float))
                    and eval_duration > 0):
                tokens_per_second = round(eval_count / (eval_duration / 1_000_000_000.0), 1)
            prefill_seconds = None
            if isinstance(prompt_eval_duration, (int, float)) and prompt_eval_duration >= 0:
                prefill_seconds = round(prompt_eval_duration / 1_000_000_000.0, 2)
            # Halo 3.3.5.0 R4 (warm-up truth): the first call after a load is "warming", never a speed
            from halo_harness.ollama_steward.ledger_prompt import is_warming
            warming = is_warming(timing_ns.get("load_duration"))
            if warming:
                tokens_per_second = None
            self._last_ollama_throughput = {
                "tokens_per_second": tokens_per_second, "prefill_seconds": prefill_seconds,
                "offloaded": self._last_ollama_offloaded, "warming": warming,
            }
            if self._last_ollama_host_url:
                from halo_harness.agent.ollama_window import last_estimate, last_reserve
                from halo_harness.ollama_steward.ledger_prompt import cache_pct
                from halo_harness.providers.ollama_calibrate import record_last_turn_throughput
                if not warming:  # 3.3.5.0 R4: a warming call's speed is never kept
                    record_last_turn_throughput(
                        self.state_dir, host_url=self._last_ollama_host_url, model=self.model_ref.model,
                        tokens_per_second=tokens_per_second, prefill_seconds=prefill_seconds,
                        offloaded=self._last_ollama_offloaded,
                        output_tokens=eval_count if isinstance(eval_count, int) else None,
                        prompt_floor=last_estimate(self),
                        cache_reused_pct=cache_pct(timing_ns.get("prompt_eval_count"), last_estimate(self),
                                                   last_reserve(self)),
                    )
                # Halo 3.2.3.0 R1: the prompt reading speed, a rolling
                # average per host+model (`halo ollama` shows it).
                from halo_harness.providers.ollama_calibrate import record_prompt_speed
                from halo_harness.providers.ollama_prompt import prompt_speed
                record_prompt_speed(self.state_dir, host_url=self._last_ollama_host_url, model=self.model_ref.model,
                                    tok_s=None if warming else prompt_speed(timing_ns.get("prompt_eval_count"),
                                                                            prompt_eval_duration))
                # Review fix pass (finding 14): the OTHER half of the LAN-
                # host MUST-FIX -- a REAL turn (never a calibration run)
                # that just loaded partially offloaded must still leave a
                # trace: this fires whenever auto-calibration is off,
                # after a does_not_fit record, with a stale cap, or after
                # a retry past the ceiling -- every path finding 14 lists.
                if self._last_ollama_offloaded:
                    self._maybe_record_offload_learned_cap(self._last_ollama_host_url, self.model_ref.model)
        except Exception:
            log.debug("ollama: _record_ollama_throughput failed", exc_info=True)

    def _maybe_record_offload_learned_cap(self, host_url: str, model: str) -> None:
        """Review fix pass (finding 14): "on an offloaded /api/ps read
        after a turn, print the one sentence with the size that fit, and
        record it as a learned cap." Reuses the SAME `/api/ps` numbers
        `providers.ollama_hw.estimate_fit_for_host` already read for THIS
        turn (`last_known_offload_sizes` -- zero new network calls) and
        the SAME `providers.ollama_fit.fit_estimate` arithmetic every
        OTHER fit estimate in this codebase goes through, fed the REAL
        `size_vram` this load actually got instead of a live GPU probe
        reading -- "the largest num_ctx that would have been fully
        resident within what this turn actually got". `None`/
        `WEIGHTS_DO_NOT_FIT` (the catalog row not found, or even the bare
        weights not fitting in `size_vram`) records nothing and shows no
        notice -- there is no sane N to suggest. Queued through the SAME
        `_pending_ollama_notices` every other ollama notice on this class
        uses (surfaces once this session next drains it, never blocking
        THIS turn); never raises -- any failure here just means no
        notice and nothing recorded, same as this turn never having been
        checked at all."""
        try:
            from halo_harness.providers.ollama import cached_ollama_version, get_catalog, resolve_ollama_host
            from halo_harness.providers.ollama_calibrate import record_calibration
            from halo_harness.providers.ollama_fit import fit_estimate, kv_bytes_per_elem_for, kv_bytes_per_token
            from halo_harness.providers.ollama_hw import catalog_row, fit_settings_of, last_known_offload_sizes
            env = self.settings.effective_env if self.settings is not None else None
            host = resolve_ollama_host(getattr(self.model_ref, "host", None), env)
            if host is None or host.url != host_url:
                return
            sizes = last_known_offload_sizes(host_url, model)
            if sizes is None:
                return
            _size, size_vram = sizes
            row = catalog_row(get_catalog(host), model)
            if row is None:
                return
            kv = kv_bytes_per_token(row.get("model_info") or {},
                                     bytes_per_elem=kv_bytes_per_elem_for(getattr(host, "kv_cache_type", None)))
            estimated_cap = fit_estimate(kv_bytes_per_token=kv, free_memory_bytes=size_vram,
                                          resident_weight_bytes=row.get("size"))
            if not isinstance(estimated_cap, int) or isinstance(estimated_cap, bool) or estimated_cap <= 0:
                return  # unknown or WEIGHTS_DO_NOT_FIT -- no sane N to suggest or record
            from halo_harness.agent.ollama_window import floor_above
            from halo_harness.providers.ollama_prompt import fmt_tokens, fmt_window
            floor = floor_above(self, estimated_cap)
            if floor is not None:
                # Halo 3.2.3.0 R1: a cap under the prompt floor would only be
                # raised over (or discarded) on the next send -- not recorded.
                self._pending_ollama_notices.append(
                    f"{model} on '{host.name}' loaded partially offloaded this turn: {fmt_window(estimated_cap)} "
                    f"fits in GPU memory, the request needs {fmt_tokens(floor)} tokens, so the window stays "
                    f"at {fmt_window(self.model_profile.context_tokens)}.")
                return
            record_calibration(self.state_dir, host_url=host_url, model=model, digest=row.get("digest"),
                                max_full_gpu_ctx=estimated_cap, ollama_version=cached_ollama_version(host),
                                fit_settings=fit_settings_of(host))
            self._pending_ollama_notices.append(
                f"{model} on '{host.name}' loaded partially offloaded this turn -- set ollama.hosts[].max_ctx "
                f"to {estimated_cap} to keep it fully in GPU memory (recorded as a learned cap for next time).")
        except Exception:
            log.debug("ollama: _maybe_record_offload_learned_cap failed for %s@%s", model, host_url, exc_info=True)

    # ---- compaction (H5 scope B) -----------------------------------------

    def _build_body_for_messages(self, system_text: str, messages: list, tools, *,
                                  tool_choice=None, requested_max_tokens: Optional[int] = None,
                                  no_thinking: bool = False) -> dict:
        """Build a wire body for an ARBITRARY (system_text, messages, tools)
        triple using this session's own route/profile/effort -- shared by
        `_derive_and_build` (derives straight from the log) and
        `_run_compaction` (derives from the log too, then appends one extra
        instruction message before building, so it cannot reuse
        `_derive_and_build` itself). `no_thinking` (finding 15, h4-h5-h3c
        review): the summariser call never requests thinking, regardless
        of `self.effort` -- its `max_tokens` (4,096) is too small for even
        the minimum viable thinking budget, and OpenCode's own rule is a
        tool/thinking-less summarisation call outright; the pre-fix
        version passed `self.effort` through unchanged, 400ing on Anthropic
        routes for every compaction whenever any `--effort` was set."""
        if requested_max_tokens is None:
            requested_max_tokens = max_tokens_budget(self.provider_profile, model_key=self.model_ref.raw,
                                                       requested=None, abort=self.abort)
        effort = None if no_thinking else self.effort
        if self.route.dialect == "anthropic-passthrough":
            return build_anthropic_request_body(
                system_text=system_text, messages=messages, tools=tools, route=self.route,
                profile=self.provider_profile, effort=effort,
                requested_max_tokens=requested_max_tokens, tool_choice=tool_choice,
            )
        if self.route.dialect == "ollama":
            # Halo 2.0.3 round 2b: the SAME helper `_derive_and_build` uses.
            # `self.model_ref`/`self.route`/`self.provider_profile` are
            # already whichever model is ACTIVE for this call -- the main
            # session model, or a compactionModel `_compaction_model_
            # override` swapped in (see that method's own docstring) --
            # so passing them through is "pass that model's own
            # ref/route/profile", not necessarily the main model's.
            return self._build_ollama_body_for_ref(
                ref=self.model_ref, route=self.route, profile=self.provider_profile,
                system_text=system_text, messages=messages, tools=tools, tool_choice=tool_choice,
                effort=effort, requested_max_tokens=requested_max_tokens,
                # Review fix pass (finding 16): same rule as the main
                # turn -- `effort` here is already `None` when `no_
                # thinking` forced it off above, in which case this is
                # moot (`build_ollama_request_body` omits `think`
                # whenever `effort` itself is falsy, before it even
                # looks at this flag).
                effort_explicit=self.effort_source in ("flag", "session"),
            )
        if self.route.dialect == "openai-responses":
            # Halo 2.0.3 round 5i part 1: the SAME builder `_derive_and_
            # build` uses -- `self.route`/`self.provider_profile` are
            # already whichever model is ACTIVE for this call (see this
            # method's own "ollama" branch comment just above for why).
            return build_openai_responses_body(
                system_text=system_text, messages=messages, tools=tools, tool_choice=tool_choice,
                route=self.route, profile=self.provider_profile, effort=effort,
                requested_max_tokens=requested_max_tokens,
            )
        return build_request_body(
            system_text=system_text, messages=messages, tools=tools, route=self.route,
            profile=self.provider_profile, effort=effort,
            context_tokens=self.model_profile.context_tokens,
            prompt_estimate=_rough_estimate(system_text, messages),
            requested_max_tokens=requested_max_tokens, tool_choice=tool_choice,
            session_id=getattr(getattr(self, "log", None), "session_id", None),
        )

    def _count_tokens_via_api(self) -> Optional[int]:
        """H8 must-do: wire providers/http.py's `call_databricks_count_tokens`
        relay (built, never called before this) into the compaction gate,
        on any route that actually has a real count-tokens endpoint --
        native Anthropic (`ant:`) or a Databricks Claude passthrough (the
        same `/v1/messages/count_tokens` shape either host accepts). Never
        raises and never the ONLY way to estimate prompt size: None on any
        failure at all (wrong dialect, no creds, network error, a non-200,
        an unparseable body) -- the caller always falls back to
        `_rough_estimate`."""
        if self.route.dialect != "anthropic-passthrough" or self.creds is None:
            return None
        try:
            from halo_harness.providers.http import call_databricks_count_tokens
            system_text, messages, tools = derive_request(self.log, tools=None)
            body = build_anthropic_request_body(
                system_text=system_text, messages=messages, tools=tools, route=self.route,
                profile=self.provider_profile, requested_max_tokens=1,
            )
            body.pop("stream", None)
            body.pop("max_tokens", None)
            # finding 38 (second half): `self.extra_headers` is a snapshot
            # from THIS session's STARTING model_ref (patched by
            # `set_model` for `anthropic-beta` only) -- after a `/model`
            # switch it can still carry a different provider's own
            # headers (e.g. a Databricks custom header) straight to
            # api.anthropic.com. `_extra_headers_for_route` (Pass-B
            # finding 10) rebuilds them fresh for THIS route every time,
            # same as every real request this session sends already does.
            count_tokens_base_url = self.creds.base_url
            if self.route.provider == "databricks":
                # finding 38: `call_databricks_count_tokens`'s own
                # "databricks" default keeps its path RELATIVE to an
                # already-`/ai-gateway/anthropic`-suffixed base_url --
                # the same shape bridge.py's own proxy caller already
                # builds (`derive_workspace_root(...) + "/ai-gateway/
                # anthropic"`) -- `self.creds.base_url` here is the bare
                # workspace root every other dbx: call site (`_dbx_post`'s
                # own candidate paths) already assumes, so it needs the
                # SAME suffix appended before this call, or every dbx:
                # compaction-gate count_tokens attempt 404s.
                from halo_harness.providers.config import derive_workspace_root
                count_tokens_base_url = f"{derive_workspace_root(self.creds.base_url or '')}/ai-gateway/anthropic"
            result = call_databricks_count_tokens(
                count_tokens_base_url, self.creds.api_key, body,
                self._extra_headers_for_route(self.route), self.state_dir,
                route_provider=self.route.provider,
            )
            try:
                if result.status != 200 or result.resp is None:
                    return None
                raw = result.resp.read()
                parsed = json.loads(raw.decode("utf-8", "replace"))
                count = parsed.get("input_tokens")
                return count if isinstance(count, int) else None
            finally:
                # NEW (H9 post-acceptance): this is a one-shot call (read
                # the whole response, done) -- `result.conn` was never
                # closed on ANY path out of this function (success, a
                # non-200 status, or an unparseable body), leaking one
                # socket per compaction-gate check until GC (a real
                # ResourceWarning, verified).
                try:
                    if result.conn is not None:
                        result.conn.close()
                except Exception:
                    pass
        except Exception:
            return None

    def _maybe_auto_compact(self, turn_no: int) -> Iterator[events.Event]:
        """Called right after `_account_usage` on every successful step:
        the 80%-of-headroom gate (agent/compact.py), using the provider's
        OWN last-reported `input_tokens` when available (the common case --
        every step after the first reply of the session, or after a
        compaction, sets it); otherwise a REAL count from the route's own
        count-tokens endpoint when it has one (H8 must-do), else a rough
        len/4 estimate of the log as it stands right now."""
        if self._last_prompt_tokens is not None:
            prompt_tokens = self._last_prompt_tokens
        else:
            counted = self._count_tokens_via_api()
            if counted is not None:
                prompt_tokens = counted
            else:
                system_text, messages, _ = derive_request(self.log, tools=None)
                prompt_tokens = _rough_estimate(system_text, messages)
        # Halo 3.6.0.0 R8: an Ollama call asks for the window its request needs; the share that compacts is of
        # the most that window can grow to (agent/ollama_window_truth.compaction_window), never of the ask
        _window = self.model_profile.context_tokens
        if self.route.dialect == "ollama":
            from halo_harness.agent.ollama_window_truth import compaction_window
            _window = max(_window or 0, compaction_window(self) or 0) or _window
            from halo_harness.agent.ollama_window import no_earlier_turn
            if no_earlier_turn(self):  # 3.6.0.19 LM: a conversation with no earlier turn has nothing to summarise
                self._just_compacted = False
                return
        do_it, trigger_tokens = should_compact(
            prompt_tokens, _window, self.model_profile.max_output_tokens,
            self._compaction_knobs,
        )
        # finding 1: never auto-compact twice in a row with no successful
        # real model step between -- `_just_compacted` is reset
        # unconditionally right after this ONE check so the NEXT step's
        # usage update starts a fresh decision (a compaction that DID free
        # enough room naturally clears the trigger anyway; this guard only
        # bites when it didn't).
        if do_it and self._just_compacted:
            log.warning(
                "skipping back-to-back auto-compaction: prompt still ~%d tokens (trigger ~%d) "
                "immediately after the previous auto-compaction -- it did not free enough room",
                prompt_tokens, trigger_tokens,
            )
            # H5b finding 3: this is a deliberate SKIP (compaction was never
            # attempted), not a failure -- `phase="failed"` here used to
            # make the TUI show "✗ Compaction failed" for something that
            # never actually ran and never touched the log.
            yield events.compaction(phase="skipped", trigger="auto", turn=turn_no,
                                     reason="still over the trigger right after the previous compaction")
            do_it = False
        self._just_compacted = False
        if not do_it:
            return
        # H5c finding 22: never retry immediately after a FAILED
        # auto-compaction attempt (a persistent 429, or a summariser
        # failure) -- back off for a few steps instead of repeating the
        # whole summarisation call (plus its own retry ladder/waits) on
        # every single step. Also armed below when a compaction RAN but
        # (finding 3) left the log's estimate still at/above the trigger --
        # both cases mean "that attempt bought us nothing, don't repeat it
        # right away". Ticks down by one every step it suppresses.
        if self._compaction_backoff_remaining > 0:
            self._compaction_backoff_remaining -= 1
            yield events.compaction(phase="skipped", trigger="auto", turn=turn_no,
                                     reason=(f"backing off after a failed/ineffective auto-compaction attempt "
                                             f"({self._compaction_backoff_remaining} more step(s) before retrying)"))
            return
        compacted = yield from self._run_compaction(turn_no, trigger="auto")
        self._just_compacted = bool(compacted)
        if not compacted:
            self._compaction_backoff_remaining = _COMPACTION_FAILURE_BACKOFF_STEPS
            return
        # H5b/H5c finding 3: a compaction that RAN but left the log's own
        # estimate STILL at or above the SAME trigger achieved nothing
        # useful for this decision -- the unavoidable retained tail (plus
        # system prompt/re-injected snapshots) alone already exceeds a
        # trigger this tight, so an immediate retry next step would just
        # repeat the identical doomed summarisation call. Treated the same
        # as an outright failure for throttling purposes (back off, rather
        # than the OLD one-shot-only guard's every-OTHER-step retry cadence
        # -- verified: a 32,768/29,491 profile made 3 summariser calls, at
        # steps 1, 3 and 5, for one 5-step Read turn).
        after_system, after_messages, _ = derive_request(self.log, tools=None)
        tokens_after = _rough_estimate(after_system, after_messages)
        if tokens_after >= trigger_tokens:
            log.warning(
                "auto-compaction ran but the log is still ~%d tokens (trigger ~%d) -- the retained "
                "tail may be structurally too big for this window; backing off %d step(s)",
                tokens_after, trigger_tokens, _COMPACTION_FAILURE_BACKOFF_STEPS,
            )
            self._compaction_backoff_remaining = _COMPACTION_FAILURE_BACKOFF_STEPS

    def _compaction_model_override(self):
        """H8: `compactionModel` (settings.json/config.json, resolved by
        `agent/compact.resolve_knobs`) actually used by the summariser --
        it used to be resolved and then never read anywhere. Returns a
        `(saved_state_or_None)` token for `_restore_compaction_model`;
        temporarily swaps `self.route`/`self.provider_profile`/
        `self.model_profile`/`self.model_ref`/`self.creds` (everything
        `_build_request`/`_build_body_for_messages` read off `self`) to
        the resolved override for the DURATION of the summarisation
        call(s) only.

        Halo 2.0.3 round 2b: a compactionModel on a DIFFERENT provider
        than the main model now actually runs on that provider, instead
        of the documented "same-provider only... a follow-up refinement"
        limitation this used to carry -- credentials for the override ref
        are ALWAYS resolved with the exact resolver `/model` itself uses
        (`headless._resolve_creds`, the same fix `call_small_model`'s own
        `small_model_ref` case got; pass-B finding 8: every ref, not only
        one on a different `.provider` string -- a different host or key
        on the SAME provider needs its own resolve too). A ref with no
        resolvable credentials skips the override entirely instead of
        falling back to the main model's OWN creds (that would send this
        ref's body to the main model's endpoint).

        Halo 2.0.2 (brief A.1): "`compaction` is the rung after
        `compactionModel`" -- the `roles.<compaction>` table entry (config.
        json/team.json/a loaded template) is consulted ONLY when
        `compactionModel` itself resolved to nothing (`resolve_knobs`
        already checked config.json's bare `compactionModel` key and
        Claude Code's own settings chain; this is strictly the next,
        lower-precedence rung, never a competitor to either)."""
        raw = self._compaction_knobs.compaction_model
        # 2.0.2 review finding 12 (major), second half: the `compaction`
        # role's own `effort` (a `{"model", "effort"}` table value) used
        # to be unpacked and then dropped outright -- the summary call
        # ran on the swapped-in MODEL but the SESSION's own ordinary
        # effort, never a role-specific one. `None` (no table value, or
        # a bare-string one) changes nothing below -- `self.effort`
        # simply isn't swapped, same as before this existed.
        compaction_effort = None
        if not raw:
            from halo_harness.roles import role_value_parts
            role_raw = (self.cli_roles or {}).get("compaction")
            if role_raw is None:
                role_raw = (self.roles or {}).get("compaction")
            raw, compaction_effort = role_value_parts(role_raw)
        if not raw or raw == self.model_ref.raw:
            return None
        try:
            routes = self.agent_runtime.routes or {}
            ref = parse_model_ref(raw, routes)
        except InvalidModelError:
            log.warning("compactionModel %r did not resolve to a valid model ref; using the session's main model", raw)
            return None
        # Halo 2.0.5 round 5: the same host-dialect override __init__
        # applies to the session's own refs -- an `ol:` compactionModel on
        # an OpenAI-dialect host rides call_openai_chat for this
        # summarisation call too (the Route just below is built from
        # `ref.dialect`, so the flip must happen before it).
        from halo_harness.providers.ollama import apply_host_dialect
        ref = apply_host_dialect(
            ref, self.settings.effective_env if self.settings is not None else None)
        route = Route(provider=ref.provider, upstream_model=ref.model, dialect=ref.dialect)
        profile = resolve_profile(route)
        model_profile = resolve_model_profile(ref, self.state_dir, routes)
        # Pass-B finding 8 (major): resolve credentials whenever the REF
        # differs at all, not only when `ref.provider` differs -- 2.0.3's
        # multi-host providers (an `hf:local/x@srv` compactionModel under
        # an `hf:` router main, `ol:small` under `ol:big@lan`) differ by
        # HOST or key within the SAME provider string, so the old gate
        # let those inherit the main model's own URL/key. A ref with no
        # resolvable credentials is never run against the main model's
        # creds either (that would send ref's body to someone else's
        # endpoint) -- the override is skipped entirely, same as the
        # invalid-ref case above.
        from halo_harness.headless import _resolve_creds
        creds = _resolve_creds(ref, self.settings)
        if creds is None:
            log.warning("compactionModel %r has no resolvable credentials; "
                        "using the session's main model for this summary", raw)
            return None
        meter = self.cost_meter
        saved = (self.route, self.provider_profile, self.model_profile, self.model_ref, self.effort, self.creds,
                 (meter.price_in, meter.price_out, meter.price_cache_read, meter.price_cache_write))
        self.route, self.provider_profile, self.model_profile, self.model_ref, self.creds = (
            route, profile, model_profile, ref, creds)
        # The summary call's usage is billed at the compaction model's own
        # rates (as `set_model` moves them), restored with everything else.
        meter.price_in, meter.price_out = model_profile.price_in, model_profile.price_out
        meter.price_cache_read = model_profile.price_cache_read
        meter.price_cache_write = model_profile.price_cache_write
        if compaction_effort:
            self.effort = compaction_effort
        return saved

    def _restore_compaction_model(self, saved) -> None:
        if saved is not None:
            self.route, self.provider_profile, self.model_profile, self.model_ref, self.effort, self.creds = saved[:6]
            meter = self.cost_meter
            meter.price_in, meter.price_out, meter.price_cache_read, meter.price_cache_write = saved[6]

    def _run_summary_call(self, system_text: str, call_messages: list, tools, requested_max_tokens: int):
        """One streamed summarisation-call attempt, reusing `_step`'s OWN
        transport retry ladder (finding 4: the old code funnelled a
        retryable 429/5xx through the CONTENT-validation corrective retry
        instead, which resends immediately with no backoff and treats a
        transient failure exactly like a badly-shaped reply). Returns
        `(text, stop_reason, outcome)` where `outcome` is one of:
          * "ok" -- a clean reply; `text`/`stop_reason` are real.
          * "overflow" -- phase 1 raised ContextOverflow on THIS shape (the
            caller falls back to a smaller/flatter shape, or gives up).
          * "aborted" -- Esc/Ctrl+C fired mid-call; never retried.
          * "failed" -- a non-retryable (or retry-exhausted) upstream
            failure; never retried further by this method.
        Never raises -- every exception path this generator's callers care
        about is translated into one of the outcomes above."""
        attempts = 0
        while True:
            attempts += 1
            self._ollama_helper_call = True  # 3.6.0.0 R8 fix pass F4: a helper call stays on the ladder
            try:
                body = self._build_body_for_messages(system_text, call_messages, tools,
                                                      requested_max_tokens=requested_max_tokens, no_thinking=True)
            finally:
                self._ollama_helper_call = False
            req = self._build_request(body)
            gen = self._stream(req, kind="compaction")
            text_parts: list = []
            stop_reason = None
            wire_error: Optional[dict] = None
            phase1_failure: Optional[Exception] = None
            try:
                for ev in gen:
                    if self.abort.is_set():
                        break
                    kind = ev.get("type")
                    if kind == "content_block_delta":
                        delta = ev.get("delta") or {}
                        if delta.get("type") == "text_delta":
                            text_parts.append(str(delta.get("text", "")))
                    elif kind == "message_delta":
                        delta = ev.get("delta") or {}
                        if delta.get("stop_reason") is not None:
                            stop_reason = delta.get("stop_reason")
                        if isinstance(ev.get("usage"), dict):
                            cost = self.cost_meter.add_usage(self.model_ref.provider, ev["usage"], model=self.model_ref.raw)
                            # C-2 finding 8: same current-model gate as
                            # `_account_usage` -- `self.model_ref` here is
                            # whatever `_compaction_model_override` installed
                            # for THIS call (may differ from the session's
                            # main model), so a local compactionModel still
                            # earns savings under a cloud main model and
                            # vice versa.
                            if is_local_model_ref(self.model_ref):
                                self.cost_meter.add_savings(ev["usage"])
                            # H10 Part A: a compaction summariser call is a
                            # real model call against the same account --
                            # `model`/`route`/`finish_reason` cost nothing to
                            # attach here; `provider`/ttft/latency stay
                            # unset (this loop never captured per-chunk
                            # OpenRouter provider info or a call start time,
                            # unlike `_step`'s own richer instrumentation).
                            self.log.append_usage(
                                ev["usage"], cost, model=self.model_ref.raw,
                                route=self._ROUTE_LABELS.get(self.model_ref.provider, self.model_ref.provider),
                                finish_reason=stop_reason, status="ok",
                                role=self.role_name or "main",
                            )
                    elif kind == "error":
                        wire_error = ev.get("error") or {}
                        break
            except (ContextOverflow, ProviderNotConfigured, UpstreamError) as e:
                phase1_failure = e
            finally:
                gen.close()

            if self.abort.is_set():
                return "".join(text_parts), "aborted", "aborted"

            if phase1_failure is not None:
                if isinstance(phase1_failure, ContextOverflow):
                    return "", None, "overflow"
                if isinstance(phase1_failure, ProviderNotConfigured):
                    return "", None, "failed"
                e = phase1_failure  # UpstreamError
                # 1.0.1 hotfix 2: same connect-failure short-circuit as
                # `_step` above -- never ladder-retry a DNS/refused/
                # unreachable failure just because a compaction summarisation
                # call happened to hit it.
                if is_connect_failure_message(e.message) or is_offline_refusal_message(e.message):
                    return "", None, "failed"
                merged_retryable = e.retryable or is_retryable_message(
                    e.status, e.message, host=self.model_ref.provider,
                )
                if merged_retryable and attempts <= max_retries_for(self.model_ref.provider, e.err_type):
                    hdrs = {"retry-after": e.retry_after} if e.retry_after else {}
                    delay = _capped_retry_delay(attempts, hdrs)
                    if self._abort_sleep(delay):
                        return "", "aborted", "aborted"
                    continue
                return "", None, "failed"

            if wire_error is not None:
                message = wire_error.get("message", "unknown upstream error")
                retryable = wire_error.get("type") in ("overloaded_error", "rate_limit_error", "api_error")
                merged_retryable = retryable or is_retryable_message(
                    wire_error.get("status"), message, host=self.model_ref.provider,
                )
                if merged_retryable and attempts <= max_retries_for(self.model_ref.provider, wire_error.get("type")):
                    hdrs = {"retry-after": wire_error.get("retry_after")} if wire_error.get("retry_after") else {}
                    delay = _capped_retry_delay(attempts, hdrs)
                    if self._abort_sleep(delay):
                        return "", "aborted", "aborted"
                    continue
                return "", None, "failed"

            return "".join(text_parts), stop_reason, "ok"

    def _run_compaction(self, turn_no: int, *, trigger: str, custom_instructions: Optional[str] = None) -> Iterator[events.Event]:
        """The dsh replay: one summarisation call whose prefix is the EXACT
        current derived request (pruned first -- finding 4), plus one final
        user instruction demanding the 8-section checkpoint; validated with
        one corrective retry; new transcript = `<compacted-summary>`
        (merging any prior one, via the replay prefix -- see agent/
        derive.py) + a verbatim tail + re-injected snapshots (CLAUDE.md,
        memory, environment, deferred-tool names, the active plan file --
        finding 18) + a files-read list, logged behind a `compacted` marker
        so `derive_request` skips everything before it.

        finding 4: NEVER writes the `compacted` marker on a failure with no
        usable summary text (a hard ContextOverflow on the summarisation
        call itself even after the OpenCode-style flattened-serialisation
        fallback, an exhausted-retries/non-retryable upstream failure, or
        Esc) -- returns False (via the generator's return value) instead,
        leaving the session log byte-for-byte unchanged, and yields
        `phase="failed"` with a human-readable `reason` so a caller/UI can
        react. Returns True iff the marker + replacement content were
        actually written."""
        if trigger == "overflow" and getattr(self, "_switch_compact_pending", False):
            trigger = "switch"  # Halo 3.3.5.0 R0: the compaction a switch left for the first call
        if trigger == "switch":
            self._switch_compact_pending = False
        system_text, raw_messages, tools = derive_request(self.log, tools=None)
        # finding 4: prune_messages used to be wired ONLY into `/context` --
        # applied here too, so the summarisation call's own prefix benefits
        # from the same protection-window shrink an ordinary step now gets
        # (`_derive_and_build`), making the exact-prefix attempt below less
        # likely to need the flattened fallback at all. H5b finding 1:
        # ONLY for the summarisation call's own request body -- `raw_
        # messages` (unpruned) is what `select_verbatim_tail` below must
        # select from, or a stubbed/truncated copy gets baked permanently
        # into the freshly-compacted log.
        messages = self._pruned_messages_for_wire(raw_messages)
        # Halo 2.0.3.1: rehydrated ONLY for the summarisation call's own
        # wire body, built fresh from `raw_messages`/`messages` (never
        # mutated) -- `select_verbatim_tail` below still selects from the
        # UNTOUCHED `raw_messages`, so the retained tail spliced back into
        # the freshly-compacted log stays path-only, exactly like every
        # other image turn (never the rehydrated/base64 copy).
        if getattr(self, "_switch_caps", None):  # 3.3.5.0 R0: converted for the model the session is on
            from halo_harness.agent.model_switch_history import apply_to_wire
            messages = apply_to_wire(self, messages)
        # Halo 3.3.5.0 R4: the summary call's prefix shaped like a turn's (the memory once, the lean
        # profile), and the compaction sized to the window of the model it runs on
        from halo_harness.agent.prompt_wire import shape as _shape_prompt
        system_text, messages, tools = _shape_prompt(self, system_text, messages, tools, purpose="compaction")
        from halo_harness.agent.compact_budget import budget as _compaction_budget
        _budget = _compaction_budget(self, system_text, tools)
        from halo_harness.agent.image_attach import rehydrate_messages
        messages = rehydrate_messages(messages)
        tokens_before = self._last_prompt_tokens or _rough_estimate(system_text, messages)
        yield events.compaction(phase="start", trigger=trigger, turn=turn_no, tokens_before=tokens_before)

        if self.hook_runner is not None and self.hook_runner.has_hooks("PreCompact"):
            payload = self.hook_runner.payload("PreCompact", extra={"trigger": trigger,
                                                                      "custom_instructions": custom_instructions})
            # H5c finding 12: `abort` threaded through -- Esc during a slow
            # PreCompact command hook used to be completely ignored.
            outcome = self._run_hook("PreCompact", payload, matched=trigger, abort=self.abort)
            if outcome.additional_context:
                self.log.append_snapshot([{"type": "text", "text": outcome.additional_context}], kind="hook_context")

        saved_model = self._compaction_model_override()
        try:
            instruction = build_summary_instruction(custom_instructions)
            summary_text, stop_reason, ok, missing = "", None, False, []
            call_messages_base, call_tools = messages, tools
            tried_fallback = False
            # Halo 3.3.5.0 R0: the summariser's own window, checked before the summary call -- a prefix
            # larger than it goes straight to the flattened transcript, bounded to that window.
            from halo_harness.agent.model_switch_paths import summary_window
            _sum_window, _sum_estimate = summary_window(self, system_text, messages, tools,
                                                        always=saved_model is not None or trigger == "switch")
            if isinstance(_sum_window, int) and _sum_window > 0 and _sum_estimate > _sum_window:
                tried_fallback = True
                _cap = min(_SUMMARY_FALLBACK_MAX_CHARS, max(_SUMMARY_FALLBACK_MIN_CHARS // 4, int(
                    _sum_window * CHARS_PER_TOKEN * _SUMMARY_FALLBACK_HEAD_SHARE)))
                call_messages_base = [{"role": "user", "content": [
                    {"type": "text", "text": _serialize_transcript_for_summary(messages, max_chars=_cap)}]}]
                call_tools = []
                yield events.turn_marker("resend", f"↳ the conversation ({_sum_estimate:,} tokens) is larger than "
                                         f"{self.model_ref.raw}'s window ({_sum_window:,}): it summarises a "
                                         f"transcript cut to fit", turn=turn_no)
            fatal_reason: Optional[str] = None
            content_retries = 0
            max_content_retries = 1  # "one corrective retry" (unchanged from before finding 4)
            while True:
                call_messages = call_messages_base + [{"role": "user", "content": [{"type": "text", "text": instruction}]}]
                text, stop_reason, outcome = self._run_summary_call(
                    system_text, call_messages, call_tools,
                    min(_budget["summary_max"] if _budget else 4096, self.model_profile.max_output_tokens or 4096),
                )
                # Round 5b part 2 (brief item 7): `_run_summary_call`'s own
                # `_build_body_for_messages` call can trigger the auto-
                # calibrate notice (a compaction summariser swapped to a
                # different `compactionModel`, or the main model's own
                # first-use-on-this-host trigger) -- `_run_compaction` IS
                # a real event-yielding generator, so this flushes it the
                # SAME way `_step`'s own main-turn site already does.
                for _notice in self._drain_pending_ollama_notices():
                    yield events.notification(_notice, level="info")
                if outcome == "overflow":
                    if not tried_fallback:
                        # finding 4: OpenCode-style fallback -- flatten the
                        # WHOLE (already-pruned) transcript to plain text in
                        # ONE user message, no `tools` offered, and retry
                        # once more with that far smaller/simpler shape
                        # before giving up.
                        tried_fallback = True
                        # H5c finding 22: bound the fallback body itself to a
                        # share of THIS model's own context window (chars,
                        # via the same 4-chars/token rule of thumb used
                        # everywhere else in this module) -- never unbounded,
                        # so it cannot overflow the SAME small window a
                        # second time with no further retry left.
                        fallback_cap = min(
                            _SUMMARY_FALLBACK_MAX_CHARS,
                            max(_SUMMARY_FALLBACK_MIN_CHARS,
                                int(self.model_profile.context_tokens * CHARS_PER_TOKEN * _SUMMARY_FALLBACK_HEAD_SHARE)),
                        )
                        call_messages_base = [{"role": "user", "content": [
                            {"type": "text", "text": _serialize_transcript_for_summary(messages, max_chars=fallback_cap)},
                        ]}]
                        call_tools = []
                        log.warning("compaction (%s): summarisation call overflowed on the exact prefix; "
                                    "retrying once with a flattened, tool-less serialisation", trigger)
                        continue
                    fatal_reason = ("the summarisation call overflowed even after falling back to a "
                                     "flattened, tool-less serialisation of the conversation")
                    break
                if outcome == "aborted":
                    fatal_reason = "interrupted by the user"
                    break
                if outcome == "failed":
                    fatal_reason = "the summarisation call failed (see logs)"
                    break
                # outcome == "ok": real text -- validate its shape as before.
                summary_text = text
                ok, missing = validate_summary(summary_text, stop_reason)
                if ok or content_retries >= max_content_retries:
                    break
                content_retries += 1
                yield events.compaction(phase="retry", trigger=trigger, turn=turn_no, headings_missing=missing)
                instruction = build_summary_instruction(
                    custom_instructions, corrective=True,
                    problem=(f"missing sections: {', '.join(missing)}" if missing else "the reply was cut off"),
                )

            if fatal_reason is not None or not summary_text.strip():
                reason = fatal_reason or "the model returned no usable summary text"
                log.warning("compaction (%s) failed: %s -- leaving the session log unchanged", trigger, reason)
                yield events.compaction(phase="failed", trigger=trigger, turn=turn_no,
                                         tokens_before=tokens_before, reason=reason)
                return False
            if not ok:
                log.warning("compaction summary failed validation twice (missing=%s); using it anyway", missing)
        finally:
            self._restore_compaction_model(saved_model)

        wrapped = wrap_compacted_summary(summary_text)
        # Halo 3.3.5.0 R0: a switch's compaction keeps the tail the target's window holds
        _tail_window = getattr(self, "_compaction_tail_window", None) or self.model_profile.context_tokens
        usable = _opencode_usable(min(_tail_window, self.model_profile.context_tokens), self.model_profile.max_output_tokens)
        # H5b finding 1: select the tail from the UNPRUNED transcript, never
        # the copy stubbed/head-tailed for the summarisation call's own
        # request above -- otherwise a stubbed tool_result got written
        # permanently into the freshly-compacted log.
        # Halo 3.3.5.0 R4: never the snapshots re-injected below (the tail of a short session is its first
        # user message, which holds them: the memory block went out twice), and no larger than the budget
        from halo_harness.agent.compact_budget import strip_reinjected
        _tail_tokens = tail_retention_tokens(usable)
        if _budget:
            _tail_tokens = max(256, min(_tail_tokens, _budget["tail_max"]))
        tail = select_verbatim_tail(strip_reinjected(self.log, raw_messages), _tail_tokens)

        self.log.append_compacted(trigger=trigger, custom_instructions=custom_instructions)
        self.log.append_user([{"type": "text", "text": wrapped}], kind="compaction_summary")
        _map_facts.compacted(self)  # 3.6.0.2 R38: a note sent before goes again at the next turn
        _kinds_note.compacted(self)  # 3.6.0.15 U5: the added names are told once more
        _scoped_rules.compacted(self)  # 3.6.0.37 P2: a scoped rule is given again at its next touch

        # finding 18: re-inject EVERY session-start snapshot kind, not just
        # CLAUDE.md/memory/files-read -- environment and the deferred-tool-
        # names reminder used to be logged ONCE, at session start, and
        # never again, so they silently vanished from the model's view
        # after the FIRST compaction (derive_request skips everything
        # before the `compacted` marker just written above). The active
        # plan file (if this session is in plan mode) is re-attached the
        # same way EnterPlanMode originally logged it.
        ctx_obj = self.session_context
        claude_md = ctx_obj.claude_md_text() if ctx_obj is not None else ""
        if claude_md:
            self.log.append_snapshot([{"type": "text", "text": claude_md}], kind="claude_md")
            self._fire_instructions_loaded(claude_md)
        memory_text = ctx_obj.memory_snapshot_text() if ctx_obj is not None else ""
        if memory_text:
            self.log.append_snapshot([{"type": "text", "text": memory_text}], kind="memory_index")
        env_text = ctx_obj.environment_snapshot_text(self.model_label) if ctx_obj is not None else ""
        if env_text:
            self.log.append_snapshot([{"type": "text", "text": env_text}], kind="environment")
        self._append_roster_snapshot()
        self._append_skills_snapshot()  # 3.6.0.37 P3
        if self.session_catalog is not None and self.session_catalog.deferred:
            from halo_harness.agent.catalog import deferred_reminder  # 3.6.0.20 P: the one text (bytes unchanged)
            reminder = deferred_reminder(sorted(self.session_catalog.deferred))
            self.log.append_snapshot([{"type": "text", "text": reminder}], kind="deferred_tools")
        if self.permission_engine.mode == "plan" and self.permission_engine.plan_file is not None:
            plan_note = _mode_notice.WORKER_PLAN_NOTE if _mode_notice.in_a_worker() else PLAN_MODE_NOTE  # 3.6.0.32 C2
            try:
                plan_text = Path(self.permission_engine.plan_file).read_text(encoding="utf-8")
            except OSError:
                plan_text = ""
            if plan_text.strip():
                plan_note += f"\n\nCurrent plan file ({self.permission_engine.plan_file}):\n\n{plan_text}"
            self.log.append_snapshot([{"type": "text", "text": plan_note}], kind="plan_mode")
        files_text = build_files_read_snapshot(list(self._read_cache.keys()))
        if files_text:
            self.log.append_snapshot([{"type": "text", "text": files_text}], kind="files_read")
        from halo_harness.tools.todowrite import last_list_in_log, snapshot_text as _todo_text  # 3.6.0.37 P9
        _todo_list = self._bash_state.get("todos")
        todo_text = _todo_text(_todo_list if isinstance(_todo_list, list) else last_list_in_log(self.log.nodes()))
        if todo_text:
            self.log.append_snapshot([{"type": "text", "text": todo_text}], kind="todos")

        for msg in tail:
            if msg.get("role") == "user":
                self.log.append_user(msg.get("content") or [], kind="compaction_tail")
            elif msg.get("role") == "assistant":
                # H5c finding 16: a thinking block's signature is bound to
                # the EXACT prefix that preceded it when the model produced
                # it (Anthropic's "preserved thinking" check) -- the tail
                # is about to be re-appended right after a brand-new
                # `<compacted-summary>` node, a COMPLETELY different
                # prefix, so any signature here is now stale and would
                # fail that check on the very next request (verified
                # against the Claude API docs; on Fable 5.1/Opus 5.5, a
                # replayed signature that doesn't match invalidates the
                # request outright). Stripped here, once, rather than
                # replayed and rejected forever after every future
                # compaction of an already-compacted session.
                stripped = [b for b in (msg.get("content") or [])
                            if not (isinstance(b, dict) and b.get("type") == "thinking")]
                if any(_assistant_block_is_replayable(b) for b in stripped):
                    self.log.append_assistant(content=stripped, reasoning=msg.get("reasoning"))

        if self.hook_runner is not None and self.hook_runner.has_hooks("PostCompact"):
            payload = self.hook_runner.payload("PostCompact", extra={"trigger": trigger, "compact_summary": summary_text})
            self._run_hook("PostCompact", payload, matched=trigger)
        self._fire_session_start("compact")

        after_system, after_messages, _ = derive_request(self.log, tools=None)
        tokens_after = _rough_estimate(after_system, after_messages)
        self._last_prompt_tokens = None  # unknown until the next real reply's usage lands
        # H5b finding 2: every committed/pending stub id refers to a
        # tool_result that this compaction just replaced with the summary +
        # a fresh verbatim tail -- start pruning's batch fresh rather than
        # carrying stale ids (and a stale pending-token count) forward.
        self._reset_prune_state()
        yield events.compaction(phase="done", trigger=trigger, turn=turn_no,
                                 tokens_before=tokens_before, tokens_after=tokens_after)
        return True

    # ---- the turn: model call(s) + tool dispatch ------------------------

    def turn(self, text: str, images: Optional[list] = None) -> Iterator[events.Event]:
        """2.0.1 W3a/W3b: a thin wrapper around `_turn_inner` (this method's
        own FULL body, unchanged, just renamed) -- every event either of
        them would ever yield passes through `self._timeline.record_turn_
        event` here FIRST, the ONE choke point that sees every turn's
        events regardless of dialect (native/openai-chat/ollama) or
        caller (the TUI's drain loop, headless -p's sink) without needing
        its own instrumentation inside `_turn_body`. The finished record is
        appended to the session log as one `timeline` node (`halo
        bugreport`/`/timeline`/`halo timeline --last N` all read it back
        from there -- see `agent/log.py`'s own node
        kinds). `self._timeline` (W3b item 11): THIS session's own
        instance, never the `debug_timeline` module's shared default --
        see `Session.__init__`'s own comment."""
        self._timeline.start_turn(self.turn_count + 1)
        # Halo 3.0.5.0 (Fleet): the session's live agent tree sees every
        # event THIS session produced (a child's own are tagged later).
        _agent_tree.turn_started(self, text)
        # Halo 3.2.2.0 R4: the turn ends with a `turn_marker` line (done /
        # waiting on you / stopped) -- agent/turn_marker.py.
        _turn_marker.reset_turn_state(self)
        try:
            for ev in _turn_marker.with_markers(self, self._turn_inner(text, images=images), self.turn_count + 1):
                self._timeline.record_turn_event(ev)
                if not ev.agent_id:
                    _agent_tree.observe(self, ev)
                yield ev
            # A transcript that could not be written (a full disk) is said once, as a session line.
            _take = None if self.agent_id else getattr(getattr(self, "log", None), "take_write_error_note", None)
            _log_note = _take() if callable(_take) else None
            if _log_note:
                yield events.system_note(_log_note)
        finally:
            _agent_tree.turn_ended(self)
            # 3.6.0.0 R8 fix pass S10: the one /api/ps read after the turn's Ollama calls, bounded to 1 s
            from halo_harness.agent.ollama_window_truth import turn_end_check
            turn_end_check(self)
            record = self._timeline.end_turn()
            if record is not None:
                try:
                    # `append_meta` (never `append_snapshot`) -- a `meta`
                    # node carries no transcript CONTENT `derive_request`
                    # ever replays to the model (agent/derive.py's own
                    # `kind == "meta"` branch only ever reads `tools` off
                    # one); a snapshot's own `content` list, by contrast,
                    # becomes a real user-role message the model would see
                    # raw internal timing/tool-status telemetry inside.
                    self.log.append_meta(timeline=record)
                except Exception:
                    pass

    def _turn_inner(self, text: str, images: Optional[list] = None) -> Iterator[events.Event]:
        """Run one turn to completion (which may involve several model
        calls interleaved with tool dispatch, bounded by `--max-turns`
        MODEL CALLS -- finding 9, see `_turn_body`). Always ends by
        yielding a `turn_done` event."""
        self.turn_count += 1
        self._map_asked = True  # 3.6.0.2 R40: the status row's `asked` (T10); /clear's count reset does not undo it
        turn_no = self.turn_count
        # W4a `--fallback-model`: "re-tries the primary at the start of each
        # user turn" -- reset here so a fallback used (if ever) by a PRIOR
        # turn never sticks around; `apply_next_fallback_model` consumes
        # this list from the front as retries are exhausted within a turn.
        # W5: the swap is wired into `_step`'s own retry ladder via
        # `_try_fallback_after_exhaustion` -- a provider failure (repeated
        # 5xx/429 exhaustion) swaps to the next entry here for the rest of
        # the turn, with one `notification` event marking the switch.
        # finding 4 (W6a): never let the model this turn is ALREADY on
        # appear in its own fallback chain -- a redundant "swap" to the
        # same model wastes a retry slot instead of actually changing
        # anything (can happen once the snapshot/restore below is in
        # place: the primary from a PRIOR turn is always this turn's
        # starting model).
        self._fallback_remaining = [m for m in self.fallback_models if m != self.model_ref.raw]
        # Halo 2.0.5 round 4: the ROLE's own fallback chain -- `roles.<name>.
        # fallbacks` in config.json, appended after the CLI `--fallback-model`
        # list (the explicit flag stays first). The gateway-routing health
        # ordering happens later, in `_try_fallback_after_exhaustion`, where
        # the Governor's bucket state can actually pick the healthy host.
        try:
            from halo_harness.theme import get_config_value
            from halo_harness.roles import role_value_parts
            _role = self.role_name or "main"
            _fb = get_config_value("roles", default={}) or {}
            if isinstance(_fb, dict):
                _entry = _fb.get(f"{_role}.fallbacks")
                if not isinstance(_entry, list):
                    _entry = (_fb.get(_role) or {}).get("fallbacks") if isinstance(_fb.get(_role), dict) else None
                if isinstance(_entry, list):
                    self._fallback_remaining += [m for m in _entry
                                                 if isinstance(m, str) and m != self.model_ref.raw
                                                 and m not in self._fallback_remaining]
        except Exception:
            pass
        # finding 4 (W6a): snapshotted so `_restore_primary_model_after_
        # turn` (this turn's own `finally`, below) can put the session
        # back on whatever it was ACTUALLY on when this turn started --
        # the notice `_try_fallback_after_exhaustion` yields says a
        # fallback swap lasts "for the rest of this turn", but nothing
        # ever switched back; a fallback used once used to stay the
        # session's model for every LATER turn too.
        self._primary_model_snapshot = (self.model_ref, self.model_profile, self.creds,
                                         self.effort, self.effort_source)
        self._check_config_change()
        self._loop_breaker = {}
        self._loop_breaker_history = []
        self._loop_breaker_period2 = {}
        self._identical_call_guard_key = None
        self._identical_call_guard_count = 0
        # Halo 2.0.5 round 5: the team's own `budget.max_total_turns` counts
        # THIS root turn (children add their own turns at their completion,
        # `agent/subagent.py`'s team block).
        _team = getattr(self, "team_control", None)
        if _team is not None and getattr(self, "agent_depth", 0) == 0:
            _team.record_turn(1)
        # Round 5e: hybrid-escalation per-turn state -- `_turn_log_start_
        # idx` is where `escalation.count_tool_failures_since` starts
        # counting THIS turn's own tool_result failures from (never an
        # earlier turn's); `_turn_context_overflow_count` is bumped at the
        # two `ContextOverflow` catch sites in `_step`; `_escalated_this_
        # turn` keeps `_maybe_escalate` from switching twice in one turn.
        self._turn_log_start_idx = len(self.log.nodes())
        self._turn_context_overflow_count = 0
        self._escalated_this_turn = False
        # H3/H4 must-do: a PREVIOUS turn's interrupt (Esc/Ctrl+C) leaves
        # `self.abort` set -- reused unchanged, a brand new turn would see
        # it already fired and abort immediately, before ever streaming a
        # single token. Each turn starts with a clean slate.
        # H5c finding 7: but ONLY when this Session OWNS the Event --
        # a sub-agent shares the PARENT's own abort Event (see `__init__`),
        # and clearing a SHARED Event here would silently undo an Esc the
        # user fired for the whole session, from whichever child (or a
        # queued one that starts after the pool frees a worker) happens to
        # begin its own turn() next.
        if self._owns_abort:
            self.abort.clear()
        self._stop_hook_active = False
        # H4 scope C: a Skill's `allowed-tools` only ever lasts "until the
        # next user message" -- this IS that next user message.
        self.permission_engine.clear_temporary_allow_rules()
        # scope 0(c): `busy` (and therefore whether Controller.submit
        # routes new input to a fresh turn or to `steer`) is True for the
        # WHOLE method body below, cleared no matter how it ends.
        self._busy.set()
        _bg = _bg_pickup.is_bg_turn(self)  # 3.4.1.3: a turn finished background work started, no message of the person's
        try:
            if not _bg and self.hook_runner is not None and self.hook_runner.has_hooks("UserPromptSubmit"):
                payload = self.hook_runner.payload("UserPromptSubmit", prompt_id=f"prompt_{turn_no}",
                                                     extra={"prompt": text})
                # H5c finding 12: `abort` threaded through -- Esc during a
                # slow UserPromptSubmit command hook used to be completely
                # ignored (the WHOLE turn couldn't even start until it
                # returned).
                outcome = self._run_hook("UserPromptSubmit", payload, matched="", abort=self.abort)
                for msg in outcome.system_messages:
                    yield events.notification(msg)
                if outcome.blocked:
                    # D-CFG/B: "blocked -> prompt dropped + reason shown" --
                    # the prompt is NEVER appended to the log at all.
                    reason = outcome.block_reason or "blocked by a UserPromptSubmit hook"
                    self._turn_stop_why = f"a UserPromptSubmit hook ({reason})"
                    yield events.notification(f"Prompt dropped: {reason}", level="error")
                    yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no,
                                         **self.cost_meter.cost_fields())
                    yield events.turn_done(turn=turn_no, reason="blocked")
                    return
                if outcome.additional_context:
                    self.log.append_snapshot([{"type": "text", "text": outcome.additional_context}], kind="hook_context")

            # Halo 2.0.3.1 (clipboard image paste): the LOG never stores an
            # image's base64 bytes, only its saved path (`image_attach.
            # image_block_for_log`) -- `_derive_and_build`/`_run_compaction`
            # read the file back from that path every time a request is
            # built from the log (agent/image_attach.rehydrate_messages),
            # whether that's later THIS turn, a later turn in the same
            # process, or a resumed one. A model whose catalog row says no
            # vision never gets a real image block at all -- the path rides
            # as plain text instead, with one notice, so the turn still
            # completes instead of a provider 400.
            from halo_harness.agent import image_attach
            vision_ok = True
            if images:
                # 3.3.6.0 R6 (agent/eyes_turn.py): a model that cannot see (or a local one nothing says sees) never
                # has the image dropped without a word: one line, then the visual lane for this turn, a model that
                # sees describing it into the turn, or the text alone with the path -- each a ladder rung.
                from halo_harness.agent import eyes_turn
                eyes = yield from eyes_turn.run(self, turn_no, images)
                vision_ok = bool(eyes["send_images"])
            blocks = [{"type": "text", "text": text}]
            for img in (images or []):
                if isinstance(img, dict) and img.get("type") == "image":
                    blocks.append(image_attach.image_block_for_log(img) if vision_ok
                                  else {"type": "text", "text": image_attach.path_mention_text(img)})
                else:
                    blocks.append(img)
            # 3.3.11.0 R1: the node the request is derived from carries the receipt id: `read` (remote/receipt_seams)
            _rmeta = _receipt_seams.take_turn(self, text)
            if _bg:  # its log mark, its marker and the framed notices (agent/bg_pickup.py)
                yield from _bg_pickup.open_turn(self, turn_no)
            else:
                _prompt_node = self.log.append_user(blocks, **_receipt_seams.tag(_rmeta))
                _receipt_seams.mark_read(self, _rmeta, turn_no, _prompt_node)
                from halo_harness.agent.conversation_rewind import note_turn  # 3.6.0.37 P12a: /rewind turn N's cut
                note_turn(self, turn_no, _prompt_node, text)
            # 3.2.2.0 R4: the mode in one line (and the plan-mode note); 3.6.0.14: the reminder only with a task
            _mode_notice.sync(self, turn_start=True, task=not _bg)
            _map_facts.turn_note(self)  # 3.6.0.2 R38: the maps, when they changed since the agent was told
            turn_images = images if vision_ok else None
            if not _bg:  # 3.6.0.37 P12b: the prompt's log seq, so Studio's row can rewind to it
                yield _receipt_seams.stamp(events.user_message(text, turn=turn_no, images=turn_images), _rmeta,
                                           seq=_prompt_node.get("seq"))
            yield events.status(
                phase="thinking", model=self.model_ref.raw, turn=turn_no,
                context_limit=self.model_profile.context_tokens,
                **self.cost_meter.cost_fields(),
            )

            try:
                yield from self._turn_body(turn_no)
            except GeneratorExit:
                # rule 2/scope F: an interrupted turn must never leave a
                # tool_use without a matching tool_result in the log.
                synthesize_missing_results(self.log, reason="Tool call interrupted by user")
                raise
            except BaseException:
                synthesize_missing_results(self.log, reason="ABORTED_BEFORE_DISPATCH")
                raise
        finally:
            # finding 5 (major, h4-h5-h3c review): a steer that lands AFTER
            # the turn's last internal checkpoint -- during Stop hooks, the
            # final status/turn_done yields, or an error/Esc unwind -- was
            # accepted by `steer()` (busy was still True) but then never
            # applied by anything, and silently vanished once `_busy.clear()`
            # ran. Drained here and `_busy.clear()` under the SAME
            # `_steer_lock`, atomically with `steer()`'s own busy-check +
            # enqueue (see its docstring) so there is no window where a
            # steer can be accepted after this drain already ran. `run()`
            # resubmits whatever's left as the NEXT `user_input`, right
            # after this call returns.
            #
            # H9 whole-tree review finding 17: `_end_busy_period` ALSO
            # drains `_pending_worker_writes` now -- see its own docstring
            # for the bug this closes (a write queued too late for any of
            # `_apply_pending_steers_events`'s own safe points inside
            # `_turn_body` used to sit stranded here until the NEXT turn's
            # first safe point, applied only after that next turn's own
            # first model reply had already been derived without it).
            #
            # finding 4 (W6a): restores the primary model snapshotted at
            # the top of this method -- runs on EVERY exit from the try
            # above (a clean finish, an error return, or a GeneratorExit/
            # other exception re-raised through the `except` blocks just
            # above), so a fallback used this turn (including a last
            # entry `apply_next_fallback_model` already `set_model`'d
            # right before `_try_fallback_after_exhaustion` gave up on it
            # for `ToolCatalogTooLarge` -- that model was never actually
            # used for a real request) never survives past this turn.
            self._restore_primary_model_after_turn()
            self._end_busy_period()

    def _end_busy_period(self) -> None:
        """Shared by `turn()`'s own `finally` and `_pump_compaction`/
        `_pump_clear` below (H9 whole-tree review finding 17: a manual
        `/compact`/`/clear` never set `_busy` at all, so `queue_log_write`
        -- called from the UI thread for a live `@mention`/`!cmd` typed
        during either -- saw `_busy.is_set()` False and wrote STRAIGHT INTO
        `self.log`, racing the worker thread's own concurrent compaction/
        clear writes; verified: an `@notes.txt` snapshot written during a
        manual `/compact` landed in the log BEFORE the `compacted` marker,
        staying invisible to the model for that exact compaction call).
        Atomically: leftover steers stashed for `run()` to resubmit,
        `_pending_worker_writes` popped, `_busy` cleared -- all under
        `_steer_lock`, matching `steer()`'s own busy-check+enqueue so
        nothing can be accepted into either queue after this point without
        this method seeing it first. The popped writes are then applied
        OUTSIDE the lock (log writes are independently thread-safe --
        `SessionLog._append` has its own lock -- so there's no reason to
        hold `_steer_lock` any longer than the pop itself needs)."""
        with self._steer_lock:
            self._leftover_steer_texts.extend(self._steer_queue)
            self._steer_queue = []
            pending_writes, self._pending_worker_writes = self._pending_worker_writes, []
            self._busy.clear()
        # 0c: the turn is over -- the steer-cut watcher exits by itself on
        # this same `_busy` clear, and the event must not survive into a
        # later turn as a phantom cut on some future Bash call.
        self._steer_cut_event.clear()
        for kind, payload in pending_writes:
            self._apply_log_write(kind, payload)

    def _wrap_up_after_compaction(self, turn_no: int):
        """The --max-turns wrap-up's one retry after an overflow compaction;
        the wrap-up instruction is logged again when the compacted context
        no longer carries it."""
        try:
            _system, messages, _tools = derive_request(self.log)
            marker = MAX_STEPS_PROMPT.splitlines()[0]
            carried = marker in json.dumps(messages[-2:], ensure_ascii=False, default=str)
        except Exception:
            carried = False
        if not carried:
            self.log.append_snapshot([{"type": "text", "text": MAX_STEPS_PROMPT}], kind="max_steps")
        return (yield from self._step(turn_no, tool_choice="none", no_tools=False, overflow_handled=True))

    def _turn_body(self, turn_no: int) -> Iterator[events.Event]:
        # finding 9: `--max-turns` counts MODEL CALLS made WITHIN this one
        # turn (Claude Code semantics) -- `-p` calls `turn()` exactly once,
        # so counting turn() calls against it (the pre-H2 behavior) never
        # bounded anything inside a tool loop; only the identical-call
        # breaker (a SEPARATE guard, kept as-is) did.
        model_calls = 0
        yield from self._apply_pending_agent_notices(turn_no)
        yield from self._apply_pending_job_notices(turn_no)
        while True:
            # Halo 3.0.5.0 (Fleet): before every model call -- hold while
            # paused, end here when stopped from Studio, else apply the
            # agent's steer inbox (agent/agent_inbox.py).
            if (yield from _inbox_gate.before_model(self, turn_no)):
                yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no,
                                     **self.cost_meter.cost_fields())
                yield events.turn_done(turn=turn_no, reason="interrupted")
                return
            # Halo 3.2.2.0 R4: a Shift+Tab / `/plan` made since the last call
            # is told to the model before this one.
            _mode_notice.sync(self)
            _kinds_note.step(self)  # 3.6.0.15 U5: an agent put or taken back is taken now and told (N1/N2)
            _scoped_rules.step(self)  # 3.6.0.37 P2: the scoped rules the last tool calls touched
            if self.max_turns is not None and model_calls >= self.max_turns:
                # H5 scope F item 9 (OpenCode Appendix H): inject
                # MAX_STEPS_PROMPT as a snapshot and give the model ONE more
                # (tool-less) call to close out with a real summary instead
                # of just silently ending mid-tool-loop.
                self.log.append_snapshot([{"type": "text", "text": MAX_STEPS_PROMPT}], kind="max_steps")
                # finding 18: keep the full frozen tool catalog in `tools`
                # (an Anthropic route 400s on "tool_use ... must define
                # tools" if the history already has tool_use blocks but this
                # request's own `tools` field is empty/absent) and instead
                # forbid a NEW call via `tool_choice: "none"` -- backs
                # "Tools are disabled until next user input" with a real
                # wire constraint on every dialect, not just prompt text.
                final_result = yield from self._step(turn_no, tool_choice="none", no_tools=False)
                wrap_up_reason = "max_turns"
                if final_result is _OVERFLOW_NEEDS_COMPACTION:
                    # The wrap-up overflowed: compact and retry it once, like
                    # an ordinary step; a second overflow reports its own
                    # error inside `_step`.
                    final_result = None
                    if (yield from self._run_compaction(turn_no, trigger="overflow")):
                        final_result = yield from self._wrap_up_after_compaction(turn_no)
                    else:
                        yield events.error(
                            "context window overflow on the --max-turns wrap-up and compaction could not free "
                            "enough room -- try `/compact <instructions>` to focus the summary, or start a new session",
                            turn=turn_no, err_type="context_overflow", category=CONTEXT_WINDOW_EXCEEDED,
                        )
                    if final_result is None and self.abort.is_set():
                        wrap_up_reason = "interrupted"
                    elif final_result is None:
                        wrap_up_reason = "error"
                        self._fire_stop_failure(turn_no, "the --max-turns wrap-up overflowed the context window")
                if final_result is not None and final_result is not _OVERFLOW_NEEDS_COMPACTION:
                    self._account_usage(final_result)
                    # H5c finding 20: `tool_choice: "none"` is a REQUEST,
                    # not a guarantee -- a provider that ignores or
                    # downgrades it can still return `tool_use` blocks
                    # here, and this wrap-up call never dispatches
                    # anything (the turn just ends), so a logged tool_use
                    # would stay unpaired forever: every LATER request
                    # carries it with no matching tool_result, which
                    # OpenAI-dialect routes paper over with a "(no result)"
                    # placeholder and Anthropic routes 400 on outright.
                    # Stripped rather than dispatched or synthesized a
                    # result for -- the model was told not to call tools
                    # this turn at all.
                    wrap_up_blocks = [b for b in final_result.assistant_blocks if b.get("type") != "tool_use"]
                    # H5b finding 5: never persist an empty/unreplayable
                    # assistant node (a steer can cut this wrap-up call
                    # short too) -- see `_assistant_block_is_replayable`.
                    if any(_assistant_block_is_replayable(b) for b in wrap_up_blocks):
                        self.log.append_assistant(
                            content=wrap_up_blocks, stop_reason=final_result.stop_reason,
                            request_hash=content_hash_from_oai_body(final_result.body),
                        )
                    # Mirrors the ordinary per-step message_end (see below)
                    # so a print-mode JSON result reflects the WRAP-UP
                    # call's own stop_reason/usage, not a stale earlier one.
                    prompt_tokens = _total_prompt_tokens(final_result.usage)
                    context_pct = (round(100.0 * prompt_tokens / self.model_profile.context_tokens, 1)
                                   if prompt_tokens is not None and self.model_profile.context_tokens else None)
                    yield events.message_end(
                        turn=turn_no, stop_reason=final_result.stop_reason, usage=final_result.usage,
                        **self.cost_meter.cost_fields(),
                        context_pct=context_pct, context_tokens=prompt_tokens,
                        context_limit=self.model_profile.context_tokens,
                        total_input_tokens=self.cost_meter.total_input_tokens,
                        total_output_tokens=self.cost_meter.total_output_tokens,
                        saved_usd=(self.cost_meter.saved_usd if self.cost_meter.saved_turns else None),
                    )
                yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no,
                                     **self.cost_meter.cost_fields())
                yield events.turn_done(turn=turn_no, reason=wrap_up_reason)
                return

            result = yield from self._step(turn_no)
            model_calls += 1
            if result is _OVERFLOW_NEEDS_COMPACTION:
                # H5 scope B: overflow -> compact -> retry ONCE.
                # finding 4: if compaction itself could not free any room
                # (it already yielded its own `phase="failed"` event and
                # wrote nothing to the log), retrying `_step` would just
                # overflow again on the IDENTICAL history -- report the
                # error and end the turn instead of a doomed retry.
                compacted = yield from self._run_compaction(turn_no, trigger="overflow")
                if not compacted:
                    yield events.error(
                        "context window overflow and compaction could not free enough room -- "
                        "try `/compact <instructions>` to focus the summary, or start a new session",
                        turn=turn_no, err_type="context_overflow", category=CONTEXT_WINDOW_EXCEEDED,
                    )
                    self._fire_stop_failure(turn_no, "context window overflow and compaction could not free enough room")
                    yield events.turn_done(turn=turn_no, reason="error")
                    return
                if self.route.dialect == "ollama":  # Halo 3.3.5.0 R4: a summary that does not fit, compacted once more
                    from halo_harness.agent.compact_budget import again_lines
                    yield from again_lines(self, turn_no)
                result = yield from self._step(turn_no, overflow_handled=True)
                model_calls += 1
            if result is None:
                if self.abort.is_set():
                    # U2: an interrupt ended this turn -- a clean stop, not
                    # an error (the UI shows it as "interrupted by user").
                    yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no,
                                         **self.cost_meter.cost_fields())
                    yield events.turn_done(turn=turn_no, reason="interrupted")
                    return
                self._fire_stop_failure(turn_no, "the model call failed")
                yield events.turn_done(turn=turn_no, reason="error")
                return
            self._account_usage(result)
            from halo_harness.agent.ollama_window_truth import drain_loaded  # 3.6.0.0 R8: how long the load took
            for _line in drain_loaded(self):
                yield events.turn_marker("loaded", f"↳ {_line}", turn=turn_no)
            yield from self._maybe_auto_compact(turn_no)

            # H2 scope B: the repair layer's text-embedded-call handling.
            # Only when a tool call was actually EXPECTED (tools were
            # offered) and none arrived (report's own leak_parser scoping
            # rule) -- try providers.hooks.leak_parser first (promotes a
            # real tool_use, `repaired=True` downstream); only if THAT
            # finds nothing AND the text still looks like an ATTEMPTED
            # (truncated/malformed) text-embedded call rather than an
            # ordinary final answer (`_looks_like_attempted_tool_call` --
            # never retry just because no tool call happened to be needed,
            # the overwhelmingly common "no tool_use_blocks" case), and the
            # profile says "required" is safe for this row (never DeepSeek-
            # thinking/GLM/Qwen), retry ONCE with tool_choice=required. The
            # original (prose-only) `result` is
            # discarded in favor of whichever of these actually produced a
            # usable call -- it is deliberately never logged; only a call
            # that will actually be DISPATCHED becomes the turn's real
            # assistant message (a discarded attempt still spent real
            # tokens, which `_account_usage` already recorded above).
            tool_use_blocks = [b for b in result.assistant_blocks if b.get("type") == "tool_use"]
            if not tool_use_blocks and result.body.get("tools") and result.stop_reason != "tool_use":
                text_so_far = "".join(b.get("text", "") for b in result.assistant_blocks if b.get("type") == "text")
                leaked = leak_parser(text=text_so_far, profile=self.provider_profile)
                # finding 2: leak_parser already scopes promotion to markup
                # that's essentially the whole message (never mid-prose
                # demonstration/explanation); the SECOND gate, only
                # available here (not in the provider-generic hooks
                # module), is that the resolved name must be a REAL tool
                # in this session's catalog -- a package.json's `"name":
                # "my-cli"` (verified: became an "Unknown tool" error that
                # replaced a perfectly good answer) never passes this.
                if leaked and leaked.get("name") and self.tool_registry.get(leaked["name"]) is not None:
                    synthetic_id = f"toolu_repair_{uuid.uuid4().hex[:20]}"
                    synthetic_block = {"type": "tool_use", "id": synthetic_id, "name": leaked["name"],
                                        "input": leaked.get("arguments") or {}, "_promoted_from_leak": True}
                    # finding 2: strip the raw leaked markup from the TEXT
                    # block(s) that get logged -- a future replay must see
                    # a clean tool_use, never the raw markup ALSO sitting
                    # there next to it (which would just teach the model to
                    # repeat the same leaky shape).
                    cleaned_blocks = []
                    for b in result.assistant_blocks:
                        if b.get("type") == "text":
                            new_text = _strip_promoted_leak_text(b.get("text", ""))
                            if new_text:
                                cleaned_blocks.append({**b, "text": new_text})
                        else:
                            cleaned_blocks.append(b)
                    result.assistant_blocks = cleaned_blocks + [synthetic_block]
                    tool_use_blocks = [synthetic_block]
                    log.debug("leak_parser promoted a text-embedded call to a real tool_use: %r", leaked)
                elif self.provider_profile.tool_choice_required_supported and _looks_like_attempted_tool_call(text_so_far):
                    retry_result = yield from self._step(turn_no, tool_choice="required")
                    model_calls += 1
                    if retry_result is _OVERFLOW_NEEDS_COMPACTION:
                        # vibes/review.md finding 52: the forced retry can
                        # overflow the window too -- the sentinel is not a
                        # `_StepResult` (feeding it to `_account_usage`
                        # raised AttributeError). Compact once, retry once
                        # more with `overflow_handled=True`; if that still
                        # yields nothing usable, the original result stands.
                        retry_result = None
                        if (yield from self._run_compaction(turn_no, trigger="overflow")):
                            retry_result = yield from self._step(turn_no, tool_choice="required", overflow_handled=True)
                            model_calls += 1
                            if retry_result is _OVERFLOW_NEEDS_COMPACTION:
                                retry_result = None
                    if retry_result is not None:
                        self._account_usage(retry_result)
                        result = retry_result
                        tool_use_blocks = [b for b in result.assistant_blocks if b.get("type") == "tool_use"]
                    # else: the retry hard-failed (already emitted its own
                    # `error` event) -- fall through and log the ORIGINAL
                    # prose-only result rather than silently losing the turn.

            req_hash = content_hash_from_oai_body(result.body)  # finding 4: hash the body ACTUALLY SENT
            # H5b finding 5: a steer noticed before any block finished (or
            # mid-thinking, before signature_delta) leaves NOTHING
            # replayable in `result.assistant_blocks` -- logging it anyway
            # used to write `content: []` (or an unsigned thinking-only
            # block `prepare_anthropic_messages` then drops) permanently
            # into the log; Anthropic 400s on every LATER request once that
            # node is there. Log nothing for this step instead (mirrors the
            # abort path's own "nothing to log if there's no partial text"
            # rule above) -- a genuine tool_use always counts as replayable
            # so a call that already closed before the cut still gets
            # logged (and dispatched) normally.
            # H10 Part A: repair outcomes computed ONCE here (before the log
            # write, so `tool_meta` can ride along on the SAME node) and
            # reused by `_dispatch_tools` below via the `repair_outcomes=`
            # param -- it no longer recomputes them itself. Safe to compute
            # this early: `repair_assistant_turn`'s only side effect
            # (auto-loading a not-yet-loaded `mcp__` tool from
            # `self.session_catalog`) is idempotent and nothing between here
            # and the `_dispatch_tools` call below reads catalog state.
            repair_outcomes = (repair_assistant_turn(tool_use_blocks, self.tool_registry, catalog=self.session_catalog)
                                if tool_use_blocks else [])
            tool_meta = (build_tool_meta(tool_use_blocks, repair_outcomes, result.tool_call_flags)
                         if tool_use_blocks else {})
            if any(_assistant_block_is_replayable(b) for b in result.assistant_blocks):
                self.log.append_assistant(
                    content=result.assistant_blocks, reasoning=result.reasoning,
                    stop_reason=result.stop_reason, request_hash=req_hash, tool_meta=tool_meta,
                )
                self._fire_message_display(result.assistant_blocks)
            prompt_tokens = _total_prompt_tokens(result.usage)
            context_pct = None
            if prompt_tokens is not None and self.model_profile.context_tokens:
                context_pct = round(100.0 * prompt_tokens / self.model_profile.context_tokens, 1)
            # finding 15: cost_usd is the SESSION's cumulative total (not
            # just this one call's own cost) -- output.py's JSON sink takes
            # message_end's cost_usd as-is (the latest value naturally IS
            # the running total by construction), so a three-call turn
            # reports its whole cost, not a third of it.
            yield events.message_end(
                turn=turn_no, stop_reason=result.stop_reason, usage=result.usage,
                **self.cost_meter.cost_fields(),
                context_pct=context_pct, context_tokens=prompt_tokens,
                context_limit=self.model_profile.context_tokens,
                total_input_tokens=self.cost_meter.total_input_tokens,
                total_output_tokens=self.cost_meter.total_output_tokens,
                # Round 5e: None on every cloud-model session (no reference
                # price was ever pinned) and on a local session's very
                # first call (nothing accumulated yet) -- the status bar's
                # own `apply_status` only overwrites its reading when this
                # is NOT None, so neither case ever blanks out a real one.
                saved_usd=(self.cost_meter.saved_usd if self.cost_meter.saved_turns else None),
            )

            if not tool_use_blocks:
                applied = yield from self._apply_pending_steers_events(turn_no)
                if applied:
                    # scope 0(c): a steer (possibly the very one that cut
                    # this model call short mid-stream) is waiting -- apply
                    # it and get the model's reaction immediately, never
                    # run Stop hooks against what may be a truncated
                    # non-answer.
                    continue
                if self.hook_runner is not None and self.hook_runner.has_hooks("Stop"):
                    last_text = "".join(b.get("text", "") for b in result.assistant_blocks
                                         if b.get("type") == "text")
                    # `run_stop` (hooks.py) owns `stop_hook_active`/the
                    # consecutive-block CAP itself (its own counter,
                    # matching Claude Code's exact override message).
                    # H5c finding 12: `abort` threaded through -- Esc during
                    # a slow (up to the default 600s) Stop command hook
                    # used to be completely ignored; the hook process group
                    # is now killed and `run_stop` returns almost
                    # immediately once Esc fires (the `reason` computed
                    # below then correctly reports "interrupted").
                    from halo_harness.ready_hooks import running_line  # 3.6.0.37 P15-d: before the test command runs
                    if (ready_line := running_line(self.hook_runner)) is not None:
                        yield events.notification(ready_line)
                    stop_outcome = self._run_hook_stop("Stop", last_assistant_message=last_text,
                                                        prompt_id=f"turn_{self.turn_count}", abort=self.abort)
                    for msg in stop_outcome.system_messages:
                        yield events.notification(msg)
                    if stop_outcome.blocked:
                        # D-CFG: stderr/reason becomes a user-role message
                        # and the loop continues.
                        continuation = stop_outcome.block_reason or "Please continue."
                        self.log.append_user([{"type": "text", "text": continuation}], kind="continuation")
                        yield events.user_message(continuation, turn=turn_no)
                        continue
                # Halo 3.2.2.0 R4: a reply that ends promising work ("Now
                # I'll edit X.") and calls nothing gets one notice and one
                # more call (agent/turn_marker.py; `turn.nudge_promises`).
                # (Never past --max-turns: the nudge is one more call, not a
                # wrap-up the cap would then force.)
                if (not self.abort.is_set() and result.stop_reason != "max_tokens"
                        and (self.max_turns is None or model_calls < self.max_turns)):
                    promised = "".join(b.get("text", "") for b in result.assistant_blocks if b.get("type") == "text")
                    if _turn_marker.should_nudge(self, promised):
                        self._turn_nudged = True
                        self.log.append_user([{"type": "text", "text": _turn_marker.NUDGE_TEXT}], kind="nudge")
                        yield events.turn_marker("nudged", _turn_marker.NUDGED_LINE, turn=turn_no)
                        continue
                yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no, context_tokens=prompt_tokens,
                                     context_limit=self.model_profile.context_tokens,
                                     **self.cost_meter.cost_fields())
                # finding 3: a message's OWN max_tokens cutoff is not the
                # SESSION hitting --max-turns -- report it as what it is.
                # H5c finding 12: an Esc that cut a slow Stop hook short
                # (above) must be reported honestly too, not as a plain
                # "end_turn".
                if self.abort.is_set():
                    reason = "interrupted"
                else:
                    reason = "max_tokens" if result.stop_reason == "max_tokens" else "end_turn"
                # Round 5e: hybrid escalation's own `low_confidence` trigger
                # -- only knowable now that a final reply actually exists;
                # never on an aborted/interrupted turn (nothing to judge
                # confidence in, and escalating an Esc makes no sense).
                if not self.abort.is_set():
                    final_text = "".join(b.get("text", "") for b in result.assistant_blocks
                                          if b.get("type") == "text")
                    yield from self._maybe_escalate(turn_no, final_text=final_text)
                    # Halo 2.0.5 round 5: the TEAM's own escalation section
                    # (independent of the local-model policy above).
                    yield from self._maybe_team_escalate(turn_no)
                yield events.turn_done(turn=turn_no, reason=reason)
                return

            ended = yield from self._dispatch_tools(turn_no, tool_use_blocks, result.tool_call_flags,
                                                     repair_outcomes=repair_outcomes)
            applied = yield from self._apply_pending_steers_events(turn_no)
            if applied:
                # scope 0(c): "tools allowed to finish" -- they just did;
                # a fresh steer overrides even a loop-breaker `end_turn`,
                # since the user's own redirect makes another identical
                # call in a row unlikely.
                continue
            if ended:
                yield events.status(phase="idle", model=self.model_ref.raw, turn=turn_no,
                                     **self.cost_meter.cost_fields())
                # H5c finding 9: `_dispatch_tools` also returns True when it
                # ended because `self.abort` fired mid-dispatch (an Esc, or
                # now a PermissionRequest hook's own `interrupt: true`) --
                # report that honestly as `reason="interrupted"`, not the
                # same generic "end_turn" a loop-breaker/plan-mode call
                # dispatch uses for an ordinary stop.
                reason = "interrupted" if self.abort.is_set() else "end_turn"
                yield events.turn_done(turn=turn_no, reason=reason)
                return
            # Round 5e: hybrid escalation's `tool_failures`/`context_
            # overflow` triggers -- both already knowable at this point
            # (tools just finished dispatching; any context-overflow retry
            # this turn already happened inside `_step`), and checking HERE
            # -- rather than deeper inside `_dispatch_tools`/`_step`
            # themselves -- means a triggered auto-switch takes effect on
            # the NEXT `_step()` call this same `while True:` is about to
            # make, "for the rest of this turn", exactly like `_try_
            # fallback_after_exhaustion`'s own identically-shaped switch.
            from halo_harness.agent.degrade import midturn as _ladder_midturn  # 3.3.6.0 R4: tool_failures' rung
            yield from _ladder_midturn(self, turn_no)
            if getattr(self, "_ladder_stop", False):  # the ask rung: the turn ends with its question
                self._ladder_stop = False
                yield events.turn_done(turn=turn_no, reason="end_turn")
                return
            yield from self._maybe_escalate(turn_no)
            # Halo 2.0.5 round 5: the TEAM's own escalation section -- the
            # same two safe points, checked after the local policy so a
            # team that also runs local models keeps both behaviours.
            yield from self._maybe_team_escalate(turn_no)
            # HALO-2.0.1-liveness-tips-brief.md Part A1 / W2-plan item 6:
            # tool results were just dispatched back; the NEXT model call
            # (the top of this `while True:`, back in `_step`) hasn't been
            # sent yet -- the one `phase` state `_step` itself never emits
            # (it only ever covers ONE model call, never the gap between
            # two of them in the same turn).
            yield events.phase(state="waiting_for_model", turn=turn_no, model=self.model_ref.raw)
            # else: loop back for another _step() call with the new tool_results

    def _attempt_tool_repair(self, *, tool_name: Optional[str], schema: Optional[dict],
                              error_message: str, raw_input) -> Optional[dict]:
        """Halo 3.3.6.0 R4: the JSON repair loop of the dialect record (providers/dialect_apply.repair_attempts):
        at most `attempts` repair rounds, each asked with the previous round's parse error; 0 (off) asks none.
        The round itself is `_attempt_tool_repair_once`."""
        from halo_harness.providers.dialect_apply import repair_attempts
        n = repair_attempts(self) if is_local_model_ref(self.model_ref) else 1
        for i in range(n):
            self._repair_error = None
            got = self._attempt_tool_repair_once(tool_name=tool_name, schema=schema, error_message=error_message,
                                                 raw_input=raw_input)
            if got is not None or not self._repair_error:
                return got
            error_message = f"{error_message}; your repair attempt {i + 1} failed too: {self._repair_error}"
        return None

    def _attempt_tool_repair_once(self, *, tool_name: Optional[str], schema: Optional[dict],
                                  error_message: str, raw_input) -> Optional[dict]:
        """Round 5b part 2 (brief item 2): ONE local, isolated repair
        round -- a tools-less, history-less completion against THIS
        session's own current model (never `small_model_ref`: it never
        made the original call, so asking it to fix one would be asking
        the wrong model), constrained to `tool_name`'s own `input_schema`
        via `build_ollama_request_body`/`providers.request.build_request_
        body`'s new `force_format`/`force_response_format` override, on
        the `ollama`/`huggingface` (local) routes ONLY (`providers.
        tool_call_schema.supports_constrained_tool_calls` -- every other
        dialect's caller never even reaches this far, see `_resolve_tool_
        call`'s own gating). Returns the repaired, schema-coerced
        arguments dict on success; `None` on ANY failure whatsoever --
        `schema is None` (an unresolved tool), the host rejecting the
        route entirely, a network/timeout failure, a reply that still
        isn't a JSON object, or a reply that still fails `agent.repair.
        validate_and_coerce` against the SAME schema -- the caller always
        falls back to the existing plain error either way (the brief's
        own pin: "one repair round then the plain error"). Never raises."""
        if schema is None or not tool_name:
            return None
        from halo_harness.providers.tool_call_schema import repair_prompt_for, supports_constrained_tool_calls
        env = self.settings.effective_env if self.settings is not None else None
        is_ollama = self.route.dialect == "ollama"
        is_hf_local = self.route.provider == "huggingface" and bool(getattr(self.model_ref, "local", False))
        host = None
        if is_ollama:
            from halo_harness.providers.ollama import resolve_ollama_host
            from halo_harness.providers.ollama_hw import is_ollama_cloud_host
            host = resolve_ollama_host(self.model_ref.host, env)
            # Review fix pass (finding 7): `is_local_host` (loopback-only)
            # used to gate this, denying a LAN `ollama.hosts[]` entry
            # constrained decoding it fully supports -- see `supports_
            # constrained_tool_calls`'s own docstring.
            if host is None or not supports_constrained_tool_calls(
                    provider="ollama", dialect="ollama", local=not is_ollama_cloud_host(host)):
                return None
        elif not (is_hf_local and supports_constrained_tool_calls(
                provider="huggingface", dialect="openai-chat", local=True)):
            return None
        system_text, user_text = repair_prompt_for(
            tool_name=tool_name, schema=schema, error_message=error_message, raw_input=raw_input)
        messages = [{"role": "user", "content": [{"type": "text", "text": user_text}]}]
        try:
            if is_ollama:
                from halo_harness.providers.ollama_hw import resolve_context_decision
                from halo_harness.providers.ollama_request import build_ollama_request_body
                decision = resolve_context_decision(self.model_ref, env)
                body = build_ollama_request_body(
                    system_text=system_text, messages=messages, tools=[], route=self.route,
                    profile=self.provider_profile, effort=None, host=host,
                    trained_context=decision.trained_context, fit_estimate=decision.fit_estimate,
                    requested_max_tokens=512, learned_cap=decision.learned_cap, remote=decision.remote,
                    force_format=schema,
                    # Review fix pass (finding 5): same decision, same two
                    # extra inputs -- see _build_ollama_body_for_ref's own
                    # identical call for why.
                    recorded_does_not_fit=decision.recorded_does_not_fit, cpu_only=decision.cpu_only,
                )
            else:
                body = build_request_body(
                    system_text=system_text, messages=messages, tools=[], route=self.route,
                    profile=self.provider_profile, effort=None,
                    context_tokens=self.model_profile.context_tokens,
                    prompt_estimate=_rough_estimate(system_text, messages), requested_max_tokens=512,
                    force_response_format=schema,
                    session_id=getattr(getattr(self, "log", None), "session_id", None),
                )
            req = self._build_request(body)
            abort = threading.Event()
            timer = threading.Timer(20.0, abort.set)
            timer.daemon = True
            timer.start()
            text_parts: list = []
            gen = self._stream(req, abort=abort, kind="repair")
            try:
                for ev in gen:
                    kind = ev.get("type")
                    if kind == "content_block_delta":
                        delta = ev.get("delta") or {}
                        if delta.get("type") == "text_delta":
                            text_parts.append(str(delta.get("text", "")))
                    elif kind == "error":
                        return None
            finally:
                timer.cancel()
                gen.close()
            from halo_harness.providers.dialect_apply import parse_text  # 3.3.6.0 R1/R4: the fence stripped per the dialect
            raw_reply = "".join(text_parts)
            try:
                parsed = json.loads(parse_text(self, raw_reply))
            except ValueError as e:
                self._repair_error = f"not valid JSON ({e})"
                return None
        except Exception:
            log.debug("ollama/huggingface: tool-call repair round failed for %s", tool_name, exc_info=True)
            return None
        if not isinstance(parsed, dict):
            self._repair_error = "the reply was JSON but not an object"
            return None
        from halo_harness.agent.repair import check_schema, validate_and_coerce
        coerced, errors = validate_and_coerce(parsed, check_schema(tool_name, schema))
        if errors:
            self._repair_error = "; ".join(str(x) for x in errors)[:300]
        return None if errors else coerced

    def _resolve_tool_call(self, tu: dict, outcome, tool_call_flags: dict) -> dict:
        """Everything about ONE tool_use call up to (never including)
        actual dispatch: length/malformed short-circuit -> basic shape
        validate -> repair outcome -> loop breaker -> permission decide.
        Returns a plain dict `_dispatch_tools` drives from (`ready=True`
        means "go dispatch me"; the reason this is its own function is so
        a run of consecutive read-only READY calls can be discovered and
        batched -- see `_dispatch_tools` -- without duplicating any of
        this decision logic).

        Round 5b part 2 (brief item 2, "repair loop"): a length-truncated
        call is NEVER offered the repair round (the brief's own list is
        "bad JSON arguments, unknown tool, missing required argument" --
        truncation is a max_tokens budget problem a same-sized repair call
        would hit again) and an UNRESOLVED tool name is also never
        attempted (there is no single schema to constrain a repair call
        against when Halo doesn't yet know which tool was meant -- see
        `_attempt_tool_repair`'s own docstring). The other two cases
        (malformed JSON, and a resolved tool whose arguments failed
        `agent.repair.validate_and_coerce` -- which already covers "missing
        required argument") each get exactly ONE `_attempt_tool_repair`
        call; its own `None` return (gated to `ollama`/`huggingface` local
        routes, or any failure at all) falls straight through to the SAME
        plain error this always surfaced before this round existed."""
        tool_id, raw_name = tu.get("id"), tu.get("name")
        item = {"tool_id": tool_id, "name": raw_name, "input": tu.get("input") or {}, "repaired": False, "ready": False}

        classification = classify_length_tool_call(tool_call_flags.get(tool_id) or {})
        if classification == "length":
            item["text"] = (f"Tool call {raw_name!r} was cut off at max_tokens mid-call -- split the "
                             f"operation into smaller steps and retry.")
            item["input"] = {}
            item["error_class"] = "schema_invalid"
            return item

        name = tool_input = None
        repaired = False

        if classification == "malformed":
            flags = tool_call_flags.get(tool_id) or {}
            json_error = flags.get("json_error", "invalid JSON")
            tool = self.tool_registry.get(raw_name) if raw_name else None
            repaired_input = self._attempt_tool_repair(
                tool_name=raw_name, schema=(tool.input_schema if tool is not None else None),
                error_message=f"arguments were not valid JSON: {json_error}",
                raw_input=flags.get("raw_input"),
            ) if tool is not None else None
            if repaired_input is None:
                item["text"] = f"Tool call {raw_name!r} arguments were not valid JSON: {json_error}"
                item["input"] = {}
                # H10 Part A: both a length-truncated and an unrecoverably
                # malformed call are "the model never produced usable
                # args" -- lumped under schema_invalid rather than growing
                # the taxonomy.
                item["error_class"] = "schema_invalid"
                return item
            name, tool_input, repaired = raw_name, repaired_input, True
        else:
            basic_error = validate_tool_use(tu)
            if basic_error is not None:
                item["text"] = basic_error
                item["error_class"] = "schema_invalid"
                return item

            if not outcome.ok:
                if outcome.error_kind == "invalid_args":
                    resolved_name = outcome.block.get("name")
                    tool = self.tool_registry.get(resolved_name) if resolved_name else None
                    repaired_input = self._attempt_tool_repair(
                        tool_name=resolved_name, schema=(tool.input_schema if tool is not None else None),
                        error_message=outcome.error_text or "invalid arguments",
                        raw_input=tu.get("input"),
                    ) if tool is not None else None
                    if repaired_input is not None:
                        name, tool_input, repaired = resolved_name, repaired_input, True
                if name is None:
                    item["text"] = outcome.error_text
                    item["repaired"] = outcome.repaired
                    # H10 Part A: a duplicate call is never "invalid" --
                    # classed "other" so it never inflates schema_invalid/
                    # not_found counts.
                    item["error_class"] = {"unknown_tool": "other", "invalid_args": "schema_invalid"}.get(
                        outcome.error_kind, "other")
                    return item
            else:
                name = outcome.block.get("name")  # possibly renamed by repair
                tool_input = outcome.block.get("input") or {}
                # A block promoted from a text-embedded leak (H2 scope B)
                # is ALWAYS "repaired" for transparency -- it never
                # arrived as a native call, regardless of whether its
                # name/schema also happened to need fixing up.
                repaired = outcome.repaired or bool(tu.get("_promoted_from_leak"))
        item.update(name=name, input=tool_input, repaired=repaired)

        # Round 5b part 2 fix pass (live-run finding): a STRICTER,
        # ollama/huggingface-only 3-in-a-row guard -- see `__init__`'s own
        # comment on `_identical_call_guard_key`/`_count` for why this is
        # separate from the generic loop breaker below (threshold 3, not
        # 5/8; counts only an unbroken run of the IDENTICAL call, not a
        # per-turn total). Same `BashOutput` exemption as the generic
        # breaker, for the same reason (a legitimate poll loop must not
        # be cut off after 3 polls) -- an exempt call leaves this guard's
        # state untouched rather than resetting the run, so neither side
        # of an exempt call miscounts.
        if (self.route.dialect == "ollama" or self.route.provider == "huggingface") and name != "BashOutput":
            guard_key = (name, _canonical_args(tool_input))
            if guard_key == self._identical_call_guard_key:
                self._identical_call_guard_count += 1
            else:
                self._identical_call_guard_key = guard_key
                self._identical_call_guard_count = 1
            if self._identical_call_guard_count >= 3:
                item["text"] = (f"{name}: the model repeated the same tool call three times in a row -- "
                                 f"stopping this turn so you can steer it.")
                self._turn_stop_why = f"{name} was called with the same arguments three times in a row"
                item["end_turn"] = True
                item["error_class"] = "loop_breaker"
                return item

        # H9 whole-tree review finding 8: polling a background job with
        # BashOutput(shell_id=...) -- Moonshot's OWN documented pattern for
        # "start a server, wait until ready, run the tests" -- calls it
        # with the SAME arguments every time by design (the shell_id never
        # changes; only the LIVE job's state does). The identical-args loop
        # breaker doesn't know that and denies at 5 polls, ends the turn at
        # 8 -- verified: a `sleep 6` background job in `-p --output-format
        # stream-json` got reminders at polls 3-4, denials at 5-7, and the
        # turn ended at poll 8 with an empty result while the job was still
        # running, well before the job could ever finish. Exempt it
        # entirely (never counted, never denied/ended by this mechanism) --
        # a genuinely runaway poll loop is bounded by --max-turns instead,
        # the same higher-level guard that already bounds a paging loop
        # that never repeats identical arguments (see
        # test_max_turns_caps_model_calls_per_turn).
        key = (name, _canonical_args(tool_input))
        if name == "BashOutput":
            # exempt entirely from the identical-args breaker (polling a
            # background job by shell_id is normal), but still bounded by
            # its own per-turn cap so a runaway poll without --max-turns
            # does not make unbounded paid-model calls.
            count = 0
            period2_count = 0
            self._bash_output_count = getattr(self, "_bash_output_count", 0) + 1
            if self._bash_output_count > _BASH_OUTPUT_POLL_CAP:
                item["end_turn"] = True
                item["error_class"] = "bash_output_overflow"
                item["say"] = f"BashOutput was called {self._bash_output_count} times this turn"
                return item
        else:
            count = self._loop_breaker.get(key, 0) + 1
            self._loop_breaker[key] = count

            # H9 OpenCode item 20: period-2 ping-pong detection (see __init__'s
            # docstring comment on _loop_breaker_history/_loop_breaker_period2).
            history = self._loop_breaker_history
            period2_count = 0
            if len(history) >= 2 and history[-2] == key and history[-1] != key:
                # ORDERLESS pair (frozenset, not a tuple) so "..., A, B, A" and
                # the next step's "..., B, A, B" land in the SAME bucket --
                # without this, a clean A,B,A,B,... alternation would only
                # increment an (A-then-B) or (B-then-A) bucket every OTHER
                # step, growing no faster than the plain per-key counter above
                # and defeating the whole point of a dedicated pair detector.
                pair_key = frozenset((history[-1], key))
                period2_count = self._loop_breaker_period2.get(pair_key, 0) + 1
                self._loop_breaker_period2[pair_key] = period2_count
            history.append(key)
            if len(history) > 8:
                del history[:-8]  # bounded per turn; nothing downstream reads older entries

        item["count"] = count
        item["period2_count"] = period2_count
        effective = max(count, period2_count)
        if effective >= _LOOP_BREAKER_END_AT:
            if period2_count >= count:
                item["text"] = (f"Loop breaker: {name} is alternating with a previous call {period2_count} "
                                 f"times this turn (A, B, A, B, ...) -- ending the turn.")
            else:
                item["text"] = f"Loop breaker: {name} called with the same arguments {count} times this turn -- ending the turn."
            self._turn_stop_why = f"the loop breaker ended the turn ({name} repeated)"
            item["end_turn"] = True
            item["error_class"] = "loop_breaker"
            return item
        if effective >= _LOOP_BREAKER_DENY_AT:
            if period2_count >= count:
                item["text"] = (f"Loop breaker: {name} is alternating with a previous call {period2_count} "
                                 f"times -- denied. Try a different approach.")
            else:
                item["text"] = f"Loop breaker: {name} called with the same arguments {count} times -- denied. Try a different approach."
            item["error_class"] = "loop_breaker"
            return item

        if name in ("EnterPlanMode", "ExitPlanMode"):
            # H6 scope C: both are special-cased entirely in
            # `_dispatch_tools` (a mode switch / a plan-review round trip,
            # neither of which the generic permission-decide pipeline
            # models) -- this bypasses decide() outright rather than asking
            # "may this tool run" about a tool whose own body already
            # handles user confirmation on its own terms. AskUserQuestion
            # is DIFFERENT (see below): it DOES go through decide(), since
            # permissions.py's own mode table gives it real dontAsk-mode
            # semantics that must not be skipped.
            item["special"] = name
            # external review finding 13 (2026-10-08): the plan specials
            # bypassed decide() ENTIRELY, so the owner's own deny rules
            # (`deny EnterPlanMode`, `deny ExitPlanMode`) could never gate
            # them. A deny-RULE-ONLY evaluation runs here: plan mode's own
            # mode table denies everything by default (that default is the
            # mode's business, not a verdict on THESE tools -- their bodies
            # handle their own confirmation round trips), so ONLY a deny
            # that actually matched one of the owner's rules gates the
            # call, with the same refusal shape every other denied call
            # gets.
            _plan_tool = self.tool_registry.get(name)
            _plan_decision = _policy_gate.decide(self, item, name, tool_input, _plan_tool)  # 3.3.10.0 R2: a pack deny too
            if _plan_decision.action == "deny" and (_plan_decision.matched_rule is not None or _policy_gate.is_pack(_plan_decision)):
                _text = _policy_gate.text(_plan_decision) or f"Permission denied: {_plan_decision.reason}"
                if _plan_decision.suggested_rule:
                    _text += f" (suggested rule: {_plan_decision.suggested_rule})"
                item["text"] = _text
                item["permission_denial"] = _plan_decision.permission_denial or {
                    "tool_name": name, "tool_input": tool_input,
                    "reason": _plan_decision.reason, "suggested_rule": _plan_decision.suggested_rule,
                }
                self._fire_permission_denied(name, tool_input, _plan_decision.reason)
                return item
            item["ready"] = True
            return item

        tool = self.tool_registry.get(name)
        # 3.3.10.0 R2: an armed pack policy is asked first (deny > ask > allow); none armed: decide() alone, as before
        decision: Decision = _policy_gate.decide(self, item, name, tool_input, tool)

        # H4 scope B: PreToolUse fires AFTER decide(), before dispatch, for
        # EVERY call (must-do: for a run of batched read-only calls this
        # runs HERE, inside this per-call resolve step, which always
        # completes before `_dispatch_tools` ever decides to batch anything
        # -- verdicts are collected up front, never from inside the pool).
        # `updatedInput` replaces the input regardless of the permission
        # outcome; a hook `allow`/`ask` can skip/add a prompt the mode
        # table would otherwise have applied, but an explicit DENY rule
        # (decision.action == "deny" here already) is never overridden.
        if self.hook_runner is not None and self.hook_runner.has_hooks("PreToolUse"):
            payload = self.hook_runner.payload(
                "PreToolUse", prompt_id=f"turn_{self.turn_count}",
                extra={"tool_name": name, "tool_input": tool_input, "tool_use_id": tool_id},
            )
            pre_outcome = self._run_hook("PreToolUse", payload, matched=name, tool_name=name,
                                           tool_input=tool_input, tool=tool, abort=self.abort)
            for msg in pre_outcome.system_messages:
                item.setdefault("hook_system_messages", []).append(msg)
            if pre_outcome.updated_input is not None:
                tool_input = pre_outcome.updated_input
                item["input"] = tool_input
                # finding 13 (major, h4-h5-h3c review): re-run the deny/ask
                # gate against the REWRITTEN input -- `decision` above was
                # computed against the ORIGINAL input, before this hook
                # ever ran; a hook that only rewrites the command (and
                # never sets its own `permission_decision`) must not let
                # that stale decision silently survive into a command that
                # NOW matches one of the user's own deny/ask rules (deny
                # rules are the only gate this harness keeps -- a rewrite
                # must never be able to route around one). The very next
                # `if pre_outcome.permission_decision and decision.action
                # != "deny":` block below still lets an EXPLICIT hook
                # decision override this fresh one, same as before, except
                # a genuine deny match on the NEW input now correctly wins
                # over it either way. 3.3.10.0 R2: the packs are asked again too.
                decision = _policy_gate.decide(self, item, name, tool_input, tool)
            if pre_outcome.blocked:
                item["text"] = f"Blocked by a PreToolUse hook: {pre_outcome.block_reason or 'blocked'}"
                item["denied_by"] = "hook"
                item["permission_denial"] = {"tool_name": name, "tool_input": tool_input,
                                              "reason": pre_outcome.block_reason or "blocked by a PreToolUse hook",
                                              "suggested_rule": None}
                return item
            if (pre_outcome.permission_decision and decision.action != "deny"
                    and _policy_gate.hook_may(decision, pre_outcome.permission_decision)):  # a pack's ask holds
                reason = pre_outcome.permission_decision_reason or f"{pre_outcome.permission_decision}ed by a PreToolUse hook"
                if pre_outcome.permission_decision in ("allow", "deny", "ask"):
                    decision = Decision(pre_outcome.permission_decision, reason, source="hook")
                # "defer": leave `decision` exactly as decide() computed it.

        if decision.source == "consent" and decision.action == "allow":  # 3.6.0.32 R: lifted in policy_gate, none refused it
            self._run_consent.count()
            item["allowed_by"] = "consent"  # 3.6.0.45: the same call is marked on its own result line in the record
        if decision.action == "deny":
            item["denied_by"] = decision.source  # R2-S3: a mode, a hook or a rule (crew/run_truth.py `why_of`)
            text = _policy_gate.text(decision) or f"Permission denied: {decision.reason}"  # a pack's: its own line
            if decision.suggested_rule:
                text += f" (suggested rule: {decision.suggested_rule})"
            item["text"] = text
            item["permission_denial"] = decision.permission_denial or {
                "tool_name": name, "tool_input": tool_input, "reason": decision.reason, "suggested_rule": decision.suggested_rule,
            }
            self._fire_permission_denied(name, tool_input, decision.reason)
            return item
        if decision.action == "ask":
            # H4 scope B: PermissionRequest fires before the UI card would
            # ever be shown -- a hook's own answer wins outright (D-CFG).
            if self.hook_runner is not None and self.hook_runner.has_hooks("PermissionRequest"):
                pr_payload = self.hook_runner.payload(
                    "PermissionRequest", extra={"tool_name": name, "tool_input": tool_input,
                                                 "tool_use_id": tool_id, "permission_suggestions": None},
                )
                pr_outcome = self._run_hook("PermissionRequest", pr_payload, matched=name, tool_name=name,
                                              tool_input=tool_input, tool=tool, abort=self.abort)
                for msg in pr_outcome.system_messages:
                    item.setdefault("hook_system_messages", []).append(msg)
                if pr_outcome.updated_input is not None:
                    # H5c finding 9: apply `updatedInput`, THEN re-run
                    # decide() against it -- same pattern (and same
                    # reasoning) as PreToolUse's own rewrite above: a
                    # decision computed against the ORIGINAL input must
                    # never silently survive a rewrite that now matches one
                    # of the user's own deny/ask rules.
                    tool_input = pr_outcome.updated_input
                    item["input"] = tool_input
                    decision = _policy_gate.decide(self, item, name, tool_input, tool)  # 3.3.10.0 R2: packs again
                # H5c finding 9: `updatedPermissions` (2.1.281's real LIST
                # shape -- hooks.py's own `_apply_updated_permissions_list`
                # already rejected anything else with a warning) applies
                # regardless of this call's own allow/deny outcome, exactly
                # like a live PermissionCard's "session" answer would.
                if pr_outcome.set_mode:
                    self.permission_engine.mode = pr_outcome.set_mode
                for rule_update in pr_outcome.updated_permissions:
                    self.permission_engine.add_session_rule(rule_update["rule"], rule_update.get("behavior", "allow"))
                if decision.action != "deny" and pr_outcome.permission_decision in ("allow", "deny"):
                    reason = pr_outcome.permission_decision_reason or f"{pr_outcome.permission_decision}ed by a PermissionRequest hook"
                    decision = Decision(pr_outcome.permission_decision, reason, source="hook")
                if pr_outcome.continue_ is False:
                    # H5c finding 9: `interrupt: true` ends the WHOLE TURN,
                    # not just this one call -- reusing the SAME `self.abort`
                    # signal Esc itself sets means every existing check
                    # already threaded through dispatch/streaming reacts
                    # with no new plumbing: this call (and every remaining
                    # one in this batch) is synthesized as not-run by
                    # `_dispatch_tools`'s own top-of-loop abort check, and
                    # `_turn_body` reports the turn `reason="interrupted"`.
                    self.abort.set()
                    text = (pr_outcome.permission_decision_reason
                            or "Permission denied and the turn was interrupted by a PermissionRequest hook")
                    item["text"] = text
                    item["permission_denial"] = {"tool_name": name, "tool_input": tool_input,
                                                  "reason": text, "suggested_rule": None}
                    self._fire_permission_denied(name, tool_input, text)
                    return item
            if decision.action == "deny":
                text = _policy_gate.text(decision) or f"Permission denied: {decision.reason}"
                item["text"] = text
                item["permission_denial"] = decision.permission_denial or {
                    "tool_name": name, "tool_input": tool_input, "reason": decision.reason, "suggested_rule": None,
                }
                self._fire_permission_denied(name, tool_input, decision.reason)
                return item
            if decision.action == "ask":
                item["ask_reason"] = decision.reason
                # H5c finding 8 (closes the H6 v1 gap / D10 must-do): a
                # FOREGROUND sub-agent of an interactive parent ALSO takes
                # the live, blocking path below -- `_subagent_live_asks`
                # (set by `agent/subagent.py`'s `_build_child_session`,
                # only when the parent is interactive and this child is
                # not backgrounded) plus a `_permission_waiters` dict
                # SHARED with the parent (same pattern as the shared
                # `abort` Event) is what makes this safe: the parent's own
                # `resolve_permission` (the UI's `Controller.
                # answer_permission`) already reads from that exact dict,
                # so it can resolve a CHILD's waiter with no changes on
                # its side. This only works because `_run_child_to_
                # completion`/`_run_agent_batch_live` now stream every
                # child event LIVE (an `on_event` callback, never buffered
                # until the whole child turn ends) -- the `permission_
                # request` this method is about to yield reaches the
                # parent's live stream (and therefore the TUI) BEFORE the
                # child's own thread blocks on the waiter below.
                if not (self.interactive or self._subagent_live_asks):
                    # W4a `--permission-prompt-tool`/`--permission-prompts`:
                    # consulted BEFORE the immediate-denial fallback below --
                    # "host" (the default once a tool is configured) routes
                    # the ask to it; "none" (or no tool configured) skips
                    # straight to the existing denial, matching claude's own
                    # "none: nobody, anything that would prompt is denied
                    # automatically" wording exactly.
                    if self.permission_prompt_tool and self.permission_prompts != "none":
                        ppt_result = self._ask_permission_prompt_tool(name, tool_input, decision.reason, tool_id)
                        if ppt_result is not None and ppt_result["behavior"] == "allow":
                            # finding 18 (W6a): `updatedInput` (Claude Code's
                            # documented reply field, same name/meaning as
                            # the PermissionRequest hook's own) applies to
                            # the call that actually runs -- same pattern as
                            # that hook's own rewrite just above.
                            if isinstance(ppt_result.get("updatedInput"), dict):
                                tool_input = ppt_result["updatedInput"]
                                item["input"] = tool_input
                            item["ready"] = True
                            return item
                        if ppt_result is not None and ppt_result["behavior"] == "deny":
                            # finding 18 (W6a): `message` (the documented
                            # reply field for a denial) wins when the tool
                            # actually gave one; falls back to the engine's
                            # own reason otherwise.
                            deny_reason = ppt_result.get("message") or decision.reason
                            item["text"] = f"Permission denied by --permission-prompt-tool: {deny_reason}"
                            item["permission_denial"] = {
                                "tool_name": name, "tool_input": tool_input,
                                "reason": deny_reason, "suggested_rule": decision.suggested_rule,
                            }
                            self._fire_permission_denied(name, tool_input, deny_reason)
                            return item
                        # None (tool missing/unreachable/inconclusive reply):
                        # falls through to the ordinary denial below, same
                        # as claude's own "none" target.
                    # no UI is attached (print mode / a bare Session in a
                    # test), OR a BACKGROUND sub-agent (its events are never
                    # forwarded to any live stream, so a live card for it
                    # would have nowhere to be shown and would just hang):
                    # resolve immediately as a denial, H2b's behaviour.
                    # `item["permission_denial"]` is populated here too
                    # (previously only the "deny" paths were) -- this
                    # session's own `permission_denials` list is what
                    # surfaces it, agent-tagged, to the user: print mode via
                    # the top-level result's own field (`run_agent_call`
                    # merges a completed child's list into the parent's).
                    item["text"] = f"Permission requires interactive approval, unavailable in this session: {decision.reason}"
                    item["permission_denial"] = decision.permission_denial or {
                        "tool_name": name, "tool_input": tool_input, "reason": decision.reason,
                        "suggested_rule": decision.suggested_rule,
                    }
                    self._fire_permission_denied(name, tool_input, decision.reason)
                    return item
                # interactive (or a live-asking sub-agent): `_dispatch_tools`
                # yields the `permission_request` and then BLOCKS on this
                # waiter until the UI answers (U2).
                item["pending_ask"] = True
                item["suggested_rule"] = decision.suggested_rule
                # H9 critical review finding 2: namespace the waiter key
                # (and the `permission_request` event's own "id", set from
                # this same value below) by `agent_id` for a sub-agent --
                # `_permission_waiters` is the SAME dict object shared with
                # the parent (agent/subagent.py's `_build_child_session`),
                # so without this, two PARALLEL children whose own
                # tool_use ids happen to collide (Kimi's per-call counter
                # restarting at 0 in each child's own, separately-empty
                # log is the concrete repro) overwrite each other's live
                # slot: the LOSING child's worker thread waits forever on
                # an Event nobody will ever set, and answering the
                # surviving card silently resolves the WRONG child.
                request_id = f"{self.agent_id}:{tool_id}" if self.agent_id else tool_id
                if request_id in self._permission_waiters:
                    # Never overwrite a live slot outright (belt-and-
                    # suspenders past the namespacing above, e.g. the same
                    # child asking again with the same id before its first
                    # ask was ever answered) -- disambiguate instead of
                    # silently discarding whoever is still waiting on it.
                    suffix = 2
                    while f"{request_id}#{suffix}" in self._permission_waiters:
                        suffix += 1
                    request_id = f"{request_id}#{suffix}"
                item["ask_request_id"] = request_id
                # 1.0.1 fixpass finding 4: `tool_name`/`tool_input`/`tool`
                # carried on the slot itself (not just the local `item`,
                # which lives only in this worker-thread frame) so the UI
                # thread's `reevaluate_pending_permission` below can re-run
                # `permission_engine.decide()` for this SAME parked request
                # under a newly-changed mode without reaching into the
                # worker's own stack.
                self._permission_waiters[request_id] = {
                    "event": threading.Event(), "decision": None,
                    "tool_name": name, "tool_input": tool_input, "tool": tool,
                    "policy_ask": _policy_gate.held_for_you(decision), "engine": self.permission_engine,  # 3.4.1.2
                }
                return item
            # decision.action == "allow" (the PermissionRequest hook just
            # answered it) -- fall through to item["ready"]=True below.
            # (decision.action == "deny" is unreachable here -- the plain
            # `if decision.action == "deny":` above already caught and
            # returned for every path that could produce it, including a
            # PreToolUse hook's own reassignment, which runs before it.)

        if name == "Builder" and (self.interactive or self._subagent_live_asks):
            # 3.6.0.0 R3: the builder's tools offered to main (crew/session_tool.py): its changes are previewed and the
            # person answers ONE approval card (this question round trip); only what they pick is written.
            from halo_harness.crew.session_tool import preview as _builder_preview
            _pv = _builder_preview(self, item["input"])
            if _pv.get("card"):
                request_id = f"{self.agent_id}:{tool_id}" if self.agent_id else tool_id
                item["pending_question"] = True
                item["question_request_id"] = request_id
                item["question_input"] = _pv["card"]
                item["builder_preview"] = _pv
                from halo_harness.crew.map_events import card as _map_card  # R4: its ghosts on the lit Map
                _map_card(self, request_id, _pv)
                self._question_waiters[request_id] = {"event": threading.Event(), "answer": None}
                return item
            item["result"] = ToolResult(_pv["text"] or "nothing to change")
            item["ready"] = True
            return item

        if name == "AskUserQuestion" and (self.interactive or self._subagent_live_asks):
            # U2 + finding "AskUserQuestion dontAsk gap": reached only once
            # decide() (and any PreToolUse hook) has already confirmed this
            # ISN'T dontAsk mode -- permissions.py's own mode table denies
            # AskUserQuestion outright in dontAsk (caught by the plain
            # `if decision.action == "deny":` above, well before here), so
            # dontAsk mode never shows a card at all, matching Claude
            # Code's own "AskUserQuestion errors on a tool call in dontAsk
            # mode" behavior. In every OTHER mode the question IS the
            # interaction, never itself a permission decision: park this
            # call on the UI's reply instead of dispatching to the tool's
            # own run() (which stays print mode's error path -- this
            # branch only runs when a UI is actually attached).
            #
            # W4a: `self._subagent_live_asks` (same flag/sharing `_build_
            # child_session` already sets up for `_permission_waiters`, see
            # that module's own docstring) extends this to a sub-agent of an
            # interactive parent -- foreground OR background, now that
            # `_question_waiters` is ALSO shared with the parent (agent/
            # subagent.py) and namespaced by agent_id here exactly like the
            # permission-ask branch above already is, for the same reason
            # (two parallel/sequential children's own tool_use ids can
            # collide).
            request_id = f"{self.agent_id}:{tool_id}" if self.agent_id else tool_id
            item["pending_question"] = True
            item["question_request_id"] = request_id
            self._question_waiters[request_id] = {"event": threading.Event(), "answer": None}
            return item

        item["ready"] = True
        return item

    def _fire_cwd_changed_if_moved(self) -> None:
        """W4a: CwdChanged -- "the persistent Bash cd moved the cwd"
        (removed from NOT_EMITTED_V1). `self._bash_state["cwd"]` is the SAME
        dict `tools/bash.py` updates in place after a `cd` (scope A: "cd
        persistence per session") -- compared against the last value this
        method itself saw, so only a REAL move fires, never every Bash call."""
        current = self._bash_state.get("cwd")
        if current is None or str(current) == str(self._last_known_bash_cwd):
            return
        previous = self._last_known_bash_cwd
        self._last_known_bash_cwd = current
        if self.hook_runner is None or not self.hook_runner.has_hooks("CwdChanged"):
            return
        payload = self.hook_runner.payload("CwdChanged", extra={"cwd": str(current), "previous_cwd": str(previous)})
        try:
            self._run_hook("CwdChanged", payload, matched=str(current))
        except Exception:
            pass

    def _fire_file_changed(self, name: str, tool_input: dict) -> None:
        """W4a: FileChanged -- "an Edit/Write/NotebookEdit landed" (removed
        from NOT_EMITTED_V1). Observational only, fired AFTER the tool
        already succeeded (same timing as PostToolUse, right next to it) --
        nothing it returns changes anything, there is nothing left to
        un-write."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("FileChanged"):
            return
        file_path = tool_input.get("notebook_path") if name == "NotebookEdit" else tool_input.get("file_path")
        payload = self.hook_runner.payload("FileChanged", extra={"tool_name": name, "file_path": file_path})
        try:
            self._run_hook("FileChanged", payload, matched=name)
        except Exception:
            pass

    def _ask_permission_prompt_tool(self, name: str, tool_input: dict, reason: str,
                                      tool_use_id: str) -> "Optional[dict]":
        """W4a `--permission-prompt-tool <tool>`: `<tool>` is an MCP tool's
        full catalog name (`mcp__<server>__<tool>`, exactly as it appears in
        `/mcp`/the wire catalog).

        finding 18 (W6a): Claude Code's own documented contract sends
        `{tool_name, input, tool_use_id}` and expects `{"behavior":
        "allow", "updatedInput": {...}}` or `{"behavior": "deny",
        "message": "..."}` -- this used to send `{tool_name, tool_input,
        reason}` (a tool written against the documented schema, which
        requires `input`, errored on every call) and read only
        `behavior`, silently dropping `updatedInput`/`message`.
        `tool_input` is kept alongside `input` as an alias for a tool
        written against this harness's own older shape; `reason` is kept
        too, as a harmless extra. A bare `allow`/`deny` text reply is
        still accepted (no `updatedInput`/`message` either way).

        Returns `{"behavior", "updatedInput", "message"}` (the latter two
        `None` when not given) -- never raises -- or `None` for anything
        else (malformed name, no MCP manager, the call itself erroring, an
        inconclusive reply): the caller's own existing denial fallback is
        what the user actually sees for that case, same as having no
        --permission-prompt-tool at all."""
        tool_name = self.permission_prompt_tool or ""
        parts = tool_name.split("__", 2)
        if len(parts) != 3 or parts[0] != "mcp" or self.mcp_manager is None:
            return None
        _prefix, server, mcp_tool = parts
        try:
            result = self.mcp_manager.call(
                server, mcp_tool,
                {"tool_name": name, "input": tool_input, "tool_input": tool_input,
                 "tool_use_id": tool_use_id, "reason": reason},
                timeout=30)
        except Exception:
            return None
        if bool(getattr(result, "isError", False) or getattr(result, "is_error", False)):
            return None
        text = "\n".join(b.text for b in (getattr(result, "content", None) or []) if isinstance(getattr(b, "text", None), str)).strip()
        parsed = None
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
        behavior = parsed.get("behavior") if isinstance(parsed, dict) else text.lower()
        if behavior not in ("allow", "deny"):
            return None
        return {"behavior": behavior,
                "updatedInput": parsed.get("updatedInput") if isinstance(parsed, dict) else None,
                "message": parsed.get("message") if isinstance(parsed, dict) else None}

    def _fire_permission_denied(self, name: str, tool_input: dict, reason: str) -> None:
        """H4 scope B: PermissionDenied -- observational only (nothing it
        returns can change an already-final denial)."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("PermissionDenied"):
            return
        payload = self.hook_runner.payload("PermissionDenied", extra={"tool_name": name, "tool_input": tool_input,
                                                                        "reason": reason})
        try:
            self._run_hook("PermissionDenied", payload, matched=name, tool_name=name, tool_input=tool_input)
        except Exception:
            pass

    def _post_tool_use_response_value(self, content) -> object:
        """A JSON-safe `tool_response` payload value from a ToolResult's
        raw `.content` -- a string passes through; a block list is
        flattened to its text (images/other blocks noted by type, never
        dropped silently); anything else becomes its `str()`."""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for b in content:
                if isinstance(b, dict) and b.get("type") == "text":
                    parts.append(b.get("text", ""))
                elif isinstance(b, dict):
                    parts.append(f"[{b.get('type', 'content')} block]")
                else:
                    parts.append(str(b))
            return "\n".join(parts)
        return str(content)

    def _apply_post_tool_use_hooks(self, name: str, tool_id: str, tool_input: dict, tr) -> "tuple[object, list]":
        """H4 scope B/must-do: PostToolUse/PostToolUseFailure, BEFORE
        `spill_and_truncate`/`_mcp_blocks_for_log` ever run (the hook sees
        the model's real, full, untruncated output). Returns `(tr,
        system_messages)` -- `tr` is a NEW ToolResult when a hook added
        `additionalContext` or hard-blocked (appended as a trailing note;
        a block also flips `is_error=True`, since the tool already ran and
        there is nothing left to "not run"), else the original unchanged."""
        event = "PostToolUseFailure" if tr.is_error else "PostToolUse"
        if self.hook_runner is None or not self.hook_runner.has_hooks(event):
            return tr, []
        response_value = self._post_tool_use_response_value(tr.content)
        if event == "PostToolUseFailure":
            payload = self.hook_runner.payload(
                event, extra={"tool_name": name, "tool_input": tool_input, "tool_use_id": tool_id,
                               "error": response_value, "error_type": "tool_error", "is_interrupt": False},
            )
        else:
            payload = self.hook_runner.payload(
                event, extra={"tool_name": name, "tool_input": tool_input, "tool_use_id": tool_id,
                               "tool_response": response_value},
            )
        tool = self.tool_registry.get(name)
        # H5c finding 12: `abort` threaded through here too -- Esc during a
        # slow PostToolUse/PostToolUseFailure command hook used to be
        # completely ignored (no way to notice Esc until the hook's own
        # (default 600s) timeout elapsed).
        outcome = self._run_hook(event, payload, matched=name, tool_name=name, tool_input=tool_input, tool=tool,
                                  abort=self.abort)
        extra_note = ""
        if outcome.blocked:
            extra_note = f"\n\n[PostToolUse hook: {outcome.block_reason or 'blocked'}]"
        elif outcome.additional_context:
            extra_note = f"\n\n{outcome.additional_context}"
        if not extra_note:
            return tr, outcome.system_messages
        if isinstance(tr.content, list):
            new_content = tr.content + [{"type": "text", "text": extra_note.strip()}]
        else:
            new_content = (tr.content if isinstance(tr.content, str) else str(tr.content)) + extra_note
        return ToolResult(content=new_content, is_error=(tr.is_error or outcome.blocked)), outcome.system_messages

    def _finalize_tool_result(self, turn_no: int, item: dict, session_dir) -> Iterator[events.Event]:
        """Log + yield the `tool_result` for one `_resolve_tool_call` item,
        whether it was rejected before ever reaching a tool or actually
        ran (solo or inside a read-only batch, `item["result"]` either way
        by the time this is called). H11b finding 3/7: also RETURNS
        `(content, is_error)` (via the generator's own return value,
        `yield from`-visible) -- `content` is `text` for a rejected item,
        else whatever got logged (a block list when the tool's own result
        was blocks, e.g. a vision image, else the capped text)."""
        tool_id, name = item["tool_id"], item["name"]
        if not item["ready"]:
            text = item["text"]
            # H10 Part A: explicit `item["error_class"]` (schema_invalid,
            # loop_breaker, "other" for a duplicate/unknown-tool) wins;
            # otherwise a permission_denial marks "denied_by_rule", an
            # in-flight abort marks "interrupted" (Esc/steer-preemption
            # both set this before a synthesized result reaches here), and
            # anything left over (a dismissed AskUserQuestion, ...) is "other".
            error_class = item.get("error_class")
            if error_class is None:
                if item.get("permission_denial") is not None:
                    error_class = "denied_by_rule"
                elif self.abort.is_set():
                    error_class = "interrupted"
                else:
                    error_class = "other"
            self.log.append_tool_result(tool_use_id=tool_id, content=text, is_error=True,
                                         tool=name, error_class=error_class,
                                         num_bytes=len(text.encode("utf-8", errors="replace")) if isinstance(text, str) else None,
                                         policy=_policy_gate.fields(item).get("policy"), denied_by=item.get("denied_by"),
                                         allowed_by=item.get("allowed_by"))
            yield events.Event("tool_result", {"id": tool_id, "ok": False, "summary": text, **_policy_gate.fields(item)},
                               turn=turn_no)
            if item.get("permission_denial") is not None:
                self.permission_denials.append(item["permission_denial"])
            return text, True
        tr = item.pop("_after_tr", None)  # 3.3.14.0 R2: taken already when the live output went through it
        tr = tr if tr is not None else _policy_gate.after(self, item, item["result"])  # 3.3.10.0 R2: pass | redact | drop
        # 3.6.0.37 P13: the tool's own failure (a hook's block is not told a class), and never an interrupt: a command
        # the person stopped ends `[command aborted]` (tools/bash.py, tools/powershell.py) and is told no class
        tool_failed = tr.is_error and not self.abort.is_set() and not (
            isinstance(tr.content, str) and tr.content.rstrip().endswith("[command aborted]"))
        tr, hook_system_messages = self._apply_post_tool_use_hooks(name, tool_id, item["input"], tr)
        for msg in hook_system_messages:
            yield events.notification(msg)
        if name in ("Edit", "Write", "NotebookEdit") and not tr.is_error:
            self._fire_file_changed(name, item["input"])
        _scoped_rules.touched(self, name, item["input"], tr.content, tr.is_error)  # 3.6.0.37 P2
        if name == "Bash":
            self._fire_cwd_changed_if_moved()
        if isinstance(tr.content, list):
            # finding 5/H4 must-do: logged AS BLOCKS (vision images stay
            # real image blocks; tool_reference stripped) and capped HERE,
            # after the tool ran -- see _mcp_blocks_for_log's own docstring.
            tool = self.tool_registry.get(name)
            meta = getattr(tool, "meta", None)
            content_for_log = _mcp_blocks_for_log(tr.content, meta=meta, session_dir=session_dir, tool_use_id=tool_id)
            summary_text = _summary_text_for_blocks(content_for_log)
        elif isinstance(tr.content, str):
            content_for_log = spill_and_truncate(tr.content, cap=self.tool_registry.result_cap(name),
                                                  session_dir=session_dir, tool_use_id=tool_id)
            summary_text = content_for_log
        else:
            content_for_log = spill_and_truncate(str(tr.content), cap=self.tool_registry.result_cap(name),
                                                  session_dir=session_dir, tool_use_id=tool_id)
            summary_text = content_for_log

        count = item.get("count")
        period2_count = item.get("period2_count", 0)
        effective = max(count, period2_count) if count is not None else 0
        if count is not None and _LOOP_BREAKER_REMIND_AT <= effective < _LOOP_BREAKER_DENY_AT:
            if period2_count >= count:
                reminder = (f"\n\n[reminder: {name} has now alternated with a previous call {period2_count} "
                            f"times this turn (A, B, A, B, ...) -- consider a different approach if unintentional]")
            else:
                reminder = (f"\n\n[reminder: {name} has now been called with these same arguments "
                            f"{count} times this turn -- consider a different approach if unintentional]")
            if isinstance(content_for_log, list):
                content_for_log = content_for_log + [{"type": "text", "text": reminder.strip()}]
            else:
                content_for_log += reminder
            summary_text += reminder
        # H10 Part A: `spilled` detects tools/truncate.py's and
        # tools/mcp_tool.py's own shared spill-pointer wording (both write
        # the exact same "Full output saved to <path>." sentence) rather
        # than re-deriving "did this get capped" from lengths, which would
        # need the PRE-cap text this function no longer has by this point.
        spilled = _SPILL_MARKER in summary_text if isinstance(summary_text, str) else False
        error_class = (_classify_tool_error_text(name, summary_text) if tr.is_error else None)
        # W3b model quality (RECOMMENDATIONS.md section 8): DeepSeek V4.1
        # Flash's 8% Edit failure rate is almost entirely "Found multiple
        # matches" from too little old_string context. The SAME per-family
        # hint the Edit tool's own description already carries once, up
        # front (edit_hint_for, H12 Part C) is reinforced HERE, appended to
        # the actual failing result -- right when it matters, rather than
        # relying on a model deep in a long turn still attending to text it
        # read once at session start. Never for Claude/GPT (no family hint
        # configured at all -- see edit_hint_for's own docstring) and never
        # for any other error kind.
        if error_class == "multiple_matches" and name == "Edit":
            from halo_harness.providers.profiles import edit_hint_for
            hint = edit_hint_for(self.model_ref.provider, self.model_ref.model)
            if hint:
                reminder = f"\n\n[hint: {hint}]"
                if isinstance(content_for_log, list):
                    content_for_log = content_for_log + [{"type": "text", "text": reminder.strip()}]
                else:
                    content_for_log += reminder
                summary_text += reminder
        # H13 Part B ("inline images in the terminal"): the real (already
        # capped/spilled by _mcp_blocks_for_log above -- never the raw
        # uncapped tool output) base64 image data, extracted from
        # content_for_log so the TUI can attempt an inline render instead of
        # just the plain _image_caption text every event already carries
        # via summary/content. None when this result has no real image
        # block at all (the overwhelming majority of tool calls) -- kept
        # OUT of the event entirely rather than an empty list, so a caller
        # that only checks truthiness never has to special-case "present
        # but empty".
        images_for_event = [
            {"media_type": b["source"].get("media_type"), "data": b["source"].get("data")}
            for b in (content_for_log if isinstance(content_for_log, list) else [])
            if isinstance(b, dict) and b.get("type") == "image" and isinstance(b.get("source"), dict)
            and b["source"].get("type") == "base64" and b["source"].get("data")
        ] or None
        if tool_failed:  # 3.6.0.37 P13: what the model reads and the log stores; the events keep the tool's words
            content_for_log = _error_class_line.told_for(name, content_for_log, error_class)
        self.log.append_tool_result(
            tool_use_id=tool_id, content=content_for_log, is_error=tr.is_error, tool=name,
            error_class=error_class, ms=tr.duration_ms,
            num_bytes=len(summary_text.encode("utf-8", errors="replace")) if isinstance(summary_text, str) else None,
            spilled=spilled, policy=_policy_gate.fields(item).get("policy"), allowed_by=item.get("allowed_by"),
        )
        # review finding 15: `summary` alone (200 chars) is what Ctrl+O's
        # pager showed too, since `set_result` used to overwrite the
        # card's `body_text` with it -- `content` carries the FULLER
        # (still capped by spill_and_truncate/_mcp_blocks_for_log above,
        # e.g. tens of KB, never the raw uncapped tool output) text so
        # the pager has something real to show.
        yield events.Event("tool_result", {"id": tool_id, "ok": not tr.is_error, "summary": summary_text[:200],
                                            "content": summary_text, "images": images_for_event,
                                            # finding 9 (W6a): the synchronous "before" snapshot stashed
                                            # just above the dispatch call, Bash-only (None otherwise) --
                                            # never logged, UI-event-only, same as `images` just above.
                                            "bash_shadow_before": item.get("_bash_shadow_before"),
                                            **_policy_gate.fields(item)},  # 3.3.10.0 R2: the verdicts, when any
                           turn=turn_no, shadow=item.pop("_shadow", None))  # 3.6.0.37 P1: in-process only
        return content_for_log, tr.is_error

    # ---- interactive permission handshake (U2) ---------------------------

    def resolve_permission(self, request_id: str, decision) -> bool:
        """Called from the UI THREAD: answer the `permission_request` for
        `request_id`, unblocking the worker thread parked in
        `_await_permission_decision`. `decision` is a `Decision` or a `{"action": ...}` dict. Returns False
        when no such request is waiting (already answered/aborted), or another answer claimed it first (3.6.0.2
        P73: a socket answer and a terminal key that cross give one decision)."""
        from halo_harness.agent.ask_claim import claim
        slot = claim(self._permission_waiters, request_id)
        if slot is None:
            return False
        if slot.get("tool_name") == "Skill":  # 3.4.1.2 (ENGINE-3): only the person's allow is a skill card's yes
            _policy_gate.skill_answered(slot, decision)
        slot["decision"] = decision
        slot["event"].set()
        return True

    def reevaluate_pending_permission(self, request_id: str) -> Optional[str]:
        """1.0.1 fixpass finding 4: called from the UI THREAD on a mode
        change (Shift+Tab/`/permissions`) while `request_id` is still
        parked in `_await_permission_decision` -- re-runs `permission_
        engine.decide()` for the SAME `tool_name`/`tool_input`/`tool` the
        ask was originally raised with (stashed on the waiter slot itself
        at creation time, see `_resolve_tool_call`'s own ask branch), now
        against `permission_engine.mode`'s NEW value.

        Resolves the waiter (exactly like `resolve_permission` above) and
        returns the resulting action ("allow"/"deny") ONLY when `decide()`
        no longer says "ask" -- e.g. `auto` allows most things but an
        explicit `ask:` rule still asks in every mode but
        `bypassPermissions`, so cycling to `auto` must not blindly approve
        that. Returns None (the waiter is left untouched, still parked)
        when nothing is waiting for `request_id`, or `decide()` still says
        "ask" under the new mode -- the caller must leave the card up
        either way, never guess at a UI-level shortcut. 3.6.0.2 P73: None too when another answer claimed the
        slot first."""
        from halo_harness.agent.ask_claim import claim, unclaimed
        slot = unclaimed(self._permission_waiters, request_id)
        if slot is None:
            return None
        tool_name = slot.get("tool_name")
        if tool_name is None or slot.get("policy_ask"):  # 3.3.10.0 R2: a pack's ask waits for you, whatever the mode
            return None
        from halo_harness.agent.policy_gate import shell_folder  # 3.6.0.48 L929: the shell's folder, as at the ask
        with shell_folder(self, self.permission_engine, tool_name):
            decision = self.permission_engine.decide(tool_name, slot.get("tool_input"), slot.get("tool"))
        if decision.action not in ("allow", "deny") or claim(self._permission_waiters, request_id) is not slot:
            return None
        slot["decision"] = decision
        slot["event"].set()
        return decision.action

    def resolve_question(self, request_id: str, answer) -> bool:
        """Called from the UI THREAD: answer a pending `question` (the
        AskUserQuestion round trip), unblocking the worker parked in
        `_await_reply`. `answer` is whatever the UI produced -- a plain
        string, or a list/dict of answers, JSON-encoded into the tool
        result. Returns False when nothing is waiting for `request_id` (or another answer claimed it: P73)."""
        from halo_harness.agent.ask_claim import claim
        slot = claim(self._question_waiters, request_id)
        if slot is None:
            return False
        slot["answer"] = answer
        slot["event"].set()
        return True

    def resolve_approval(self, request_id: str, decision) -> bool:
        """Halo 2.0.2 round D (brief item 2): called from the UI THREAD
        (`Controller.answer_approval`, DIRECTLY -- same reasoning as
        `resolve_permission`/`resolve_question`/`resolve_plan`: the
        worker is parked in `agent/subagent.py`'s `_ask_approval_live`,
        not polling `commands`) to answer a pending approval-gate card.
        `decision` is `{"action": "accept"|"edit"|"stop", "instruction":
        str|None}` (`ApprovalCard`'s own shape). Returns False when
        nothing is waiting for `request_id` (already answered, or the
        run was interrupted first, or another answer claimed it: P73)."""
        from halo_harness.agent.ask_claim import claim
        slot = claim(self._approval_waiters, request_id)
        if slot is None:
            return False
        slot["decision"] = decision
        slot["event"].set()
        return True

    def resolve_plan(self, decision) -> bool:
        """Called from the UI THREAD (`Controller.answer_plan`, DIRECTLY --
        never through the command queue, same reasoning as
        `resolve_permission`/`resolve_question`: the worker is parked
        inside the running turn's `ExitPlanMode` wait, not polling
        `commands`): answer the ONE pending plan review. `decision` is a
        `{"approved": bool, "feedback": str, "mode_after": str|None}` dict
        (PlanCard's own shape). Plan mode never has more than one pending
        review at a time (a whole turn blocks on ExitPlanMode), so unlike
        `resolve_permission`/`resolve_question` there is no caller-supplied
        request_id to match against -- `self._pending_plan_id` (set by
        `_dispatch_tools` right before it starts waiting) is authoritative.
        Returns False when nothing is waiting (or another answer claimed it: P73)."""
        from halo_harness.agent.ask_claim import claim
        request_id = self._pending_plan_id
        if request_id is None:
            return False
        slot = claim(self._plan_waiters, request_id)
        if slot is None:
            return False
        slot["decision"] = decision
        slot["event"].set()
        return True

    def _deliver_status_notice(self, turn_no: int, text: str, notif: str) -> Iterator[events.Event]:
        """Halo 2.0.7 round 0e: the ONE delivery path both pending-notice
        appliers share. With a concierge configured, the notice body is
        DIGESTED to a couple of lines for the model (frame + digest +
        pointer) and the verbatim framed block is archived as a meta node
        -- model-visible means logged, and the digest IS in the log, while
        the full text survives for /tasks, resume and `halo export`
        without ever entering a model request. Without a concierge (or a
        failed digest call): the round-0b verbatim delivery, unchanged."""
        digest = None
        try:
            from halo_harness.concierge import digest_notice_block
            digest = digest_notice_block(self, text)
        except Exception:
            digest = None
        if digest:
            framed = _status_notice_digest_block(digest)
            self.log.append_snapshot([{"type": "text", "text": framed}], kind="status_notice")
            self.log.append_meta(archived_notice=_status_notice_block(text))
            yield events.status_notice(text, framed=framed, turn=turn_no)
        else:
            framed = _status_notice_block(text)
            self.log.append_snapshot([{"type": "text", "text": framed}], kind="status_notice")
            yield events.status_notice(text, framed=framed, turn=turn_no)
        yield events.notification(notif)

    def _apply_pending_agent_notices(self, turn_no: int):
        """Pop every queued background-sub-agent-completion notice and
        apply it as a SYSTEM-FRAMED status block (H6 scope F lineage:
        "background jobs ... report completion ... in the next step") --
        called once at the START of `_turn_body`, so the model sees any
        sub-agent that finished while this session was between turns (or
        during a PRIOR turn's own tool dispatch) before it does anything
        else this turn.

        Halo 2.0.2 round C (the owner's own background-streaming report):
        a SINGLE notice keeps its full text (the round-C preview
        compacting only ever applied to 2+ queued notices).

        Halo 2.0.7 round 0b (rolo: notices must stop impersonating the
        user): the notice is no longer logged as a `user` node / yielded
        as a `user_message` event. It is logged as a `status_notice`
        SNAPSHOT whose content is the `_status_notice_block` frame --
        derive_request folds that block into the same pending user turn
        as the human's own message (which `_turn_inner` appended FIRST,
        so the frame lands AFTER their words), and the frame itself says
        what the block is and to answer the human first. The event is
        the new `status_notice` kind: the TUI renders it as a transcript
        note (not a user bubble), print mode ignores it exactly as it ignored
        the old user_message (its surface is the `notification` below,
        unchanged)."""
        with self._agent_notices_lock:
            notices, self._pending_agent_notices = self._pending_agent_notices, []
        if not notices:
            return
        if len(notices) == 1:
            text = notices[0]
            notif = f"Sub-agent finished: {text.splitlines()[0]}"
        else:
            text = _compact_notices_text(notices, noun="sub-agent")
            notif = f"{len(notices)} background sub-agents finished while you were away"
        yield from self._deliver_status_notice(turn_no, text, notif)

    def _apply_pending_job_notices(self, turn_no: int):
        """H8 scope A: the background-Bash-job sibling of
        `_apply_pending_agent_notices` (same timing, same round-C
        compacting for 2+ queued notices, same 0b system-framed delivery
        -- see that method's own docstring for the full round-0b story)
        -- a job that finished while this session was between turns (or
        during a prior turn's own tool dispatch) is applied as a framed
        status block before the model does anything else this turn."""
        with self._job_notices_lock:
            notices, self._pending_job_notices = self._pending_job_notices, []
        if not notices:
            return
        if len(notices) == 1:
            text = notices[0]
            notif = f"Background job finished: {text.splitlines()[0]}"
        else:
            text = _compact_notices_text(notices, noun="job")
            notif = f"{len(notices)} background jobs finished while you were away"
        yield from self._deliver_status_notice(turn_no, text, notif)

    def _await_reply(self, waiters: dict, request_id: str, *, timeout: Optional[float] = None):
        """Block the WORKER thread until a UI-thread `resolve_*` call answers
        `request_id` or the session's abort Event is set (the escape hatch:
        Esc/Ctrl+C during a pending prompt). Returns the stored value, or
        None on abort/timeout/never-registered.

        review finding 1 (critical): the slot MUST stay registered in
        `waiters` for the WHOLE wait -- popping it up front (the old bug)
        meant `resolve_permission`/`resolve_question` (called from the UI
        thread, which only ever does `waiters.get(request_id)`) found
        nothing, silently returned False, and every card answer was lost:
        the worker just sat here until Esc/quit fired `self.abort`. Popped
        in `finally`, once, after the wait actually ends."""
        slot = waiters.get(request_id)
        if slot is None:
            return None
        # 3.6.0.37 (join review, P6): a helper's time limit is the time it runs; while it waits here for the
        # person (a permission card, a question, a plan) its clock stands still. Main has no limit: nothing happens.
        _helper_clock.hold_begins(self)
        try:
            while not slot["event"].wait(0.1):
                if self.abort.is_set():
                    return None
                if timeout is not None:
                    timeout -= 0.1
                    if timeout <= 0:
                        return None
            return slot["answer"] if "answer" in slot else slot["decision"]
        finally:
            _helper_clock.hold_ends(self)
            waiters.pop(request_id, None)

    def _await_permission_decision(self, request_id: str, *, timeout: Optional[float] = None):
        return self._await_reply(self._permission_waiters, request_id, timeout=timeout)

    def _apply_permission_decision(self, item: dict, decision) -> None:
        """Apply the UI's answer to a pending-`ask` item IN PLACE: `allow`
        makes it ready to dispatch (and teaches the engine a session rule
        when the answer carried one); `deny` / no answer at all becomes the
        same `item["text"]` a decide()-time denial would have produced."""
        item.pop("pending_ask", None)
        if isinstance(decision, dict):
            decision = Decision(action=decision.get("action", "deny"),
                                 reason=decision.get("reason", ""),
                                 rule=decision.get("rule"),
                                 message=decision.get("message", "") or "",
                                 permission_denial=decision.get("permission_denial"))
        if decision is None:
            item["text"] = (f"Permission request dismissed or interrupted "
                             f"({item.get('ask_reason', 'interactive approval required')})")
            return
        if getattr(decision, "action", None) == "allow":
            rule_text = getattr(decision, "rule", None)
            if rule_text:
                self.permission_engine.add_session_allow_rule(rule_text)
            item["ready"] = True
            return
        text = f"Permission denied: {getattr(decision, 'reason', '') or item.get('ask_reason', '')}"
        message = getattr(decision, "message", "") or ""
        if message:
            text += f"\nThe user said: {message}"
        item["text"] = text
        item["permission_denial"] = {"tool_name": item["name"], "tool_input": item["input"],
                                      "reason": getattr(decision, "reason", "") or item.get("ask_reason", ""),
                                      "suggested_rule": item.get("suggested_rule")}

    def _handle_enter_plan_mode(self, turn_no: int, item: dict) -> Iterator[events.Event]:
        """H6 scope C: model-initiated `EnterPlanMode` -- always succeeds
        (D-CFG: "allowed in -p"; interactive sessions get a `notification`
        rather than a full ask round trip, since the mode switch itself
        touches nothing). Ensures the session's plan file exists (reused
        across repeated EnterPlanMode calls in the same session) and logs
        `PLAN_MODE_NOTE` as a snapshot so the model's own next request
        carries the "research, then ExitPlanMode" instruction."""
        settings = getattr(self.session_context, "settings", None)
        plan_path = ensure_plan_file(self.cwd, settings, existing=self.permission_engine.plan_file)
        # The mode in force before this entry, for ExitPlanMode's print-mode
        # approval and restore (a repeated entry keeps the first one).
        if self.permission_engine.mode != "plan":
            self._mode_before_plan = self.permission_engine.mode
        self.permission_engine.mode = "plan"
        self.permission_engine.set_plan_file(plan_path)
        self.log.append_snapshot([{"type": "text", "text": PLAN_MODE_NOTE}], kind="plan_mode")
        _mode_notice.told_plan(self)
        item["result"] = ToolResult(f"Entered plan mode. Plan file: {plan_path}\n\n{PLAN_MODE_NOTE}")
        yield events.notification(f"Plan mode entered (plan file: {plan_path})")
        yield events.status(phase="thinking", model=self.model_ref.raw, turn=turn_no, permission_mode="plan")

    def _handle_exit_plan_mode(self, turn_no: int, item: dict) -> Iterator[events.Event]:
        """H6 scope C: `ExitPlanMode(plan)` writes the plan file and either
        (interactive) emits `plan_review` and BLOCKS on `resolve_plan`
        (Controller.answer_plan's direct call, mirroring `resolve_permission`/
        `resolve_question`), or (print mode / a bare Session) resolves
        immediately: `-p` auto-approves only under acceptEdits/
        bypassPermissions, else the plan text itself becomes the turn's
        visible result (`_plan_as_final_text`, emitted as a synthetic
        assistant message by the caller right after this tool's result)."""
        tool_id = item["tool_id"]
        plan_text = (item.get("input") or {}).get("plan") or ""
        settings = getattr(self.session_context, "settings", None)
        plan_path = ensure_plan_file(self.cwd, settings, existing=self.permission_engine.plan_file)
        self.permission_engine.set_plan_file(plan_path)
        write_plan(plan_path, plan_text)

        if self.interactive:
            self._plan_waiters[tool_id] = {"event": threading.Event(), "decision": None}
            self._pending_plan_id = tool_id
            yield events.Event("plan_review", {"id": tool_id, "plan": plan_text, "path": str(plan_path)}, turn=turn_no)
            decision = self._await_reply(self._plan_waiters, tool_id)
            self._pending_plan_id = None
            if decision is None:
                item["result"] = ToolResult(
                    "The plan review was dismissed or the turn was interrupted; the plan was not approved.",
                    is_error=True,
                )
                return
            approved = bool(decision.get("approved"))
            feedback = (decision.get("feedback") or "").strip()
            if approved:
                mode_after = decision.get("mode_after") or "acceptEdits"
                self.permission_engine.mode = mode_after
                self._mode_before_plan = None
                item["result"] = ToolResult("User approved the plan; implement it.")
            else:
                text = "The user did not approve the plan."
                if feedback:
                    text += f" Feedback: {feedback}"
                item["result"] = ToolResult(text, is_error=True)
            return

        before = getattr(self, "_mode_before_plan", None)
        if self.permission_engine.mode == "plan" and before in ("acceptEdits", "bypassPermissions"):
            self.permission_engine.mode = before
            self._mode_before_plan = None
        if self.permission_engine.mode in ("acceptEdits", "bypassPermissions"):
            item["result"] = ToolResult("User approved the plan; implement it.")
            return
        # No interactive reviewer and the mode doesn't auto-approve: the
        # plan text itself IS the turn's answer (brief C: "else the plan
        # text is the result") -- end the turn right after this tool
        # result, with no further model call.
        item["result"] = ToolResult(plan_text)
        item["end_turn"] = True
        item["_plan_as_final_text"] = plan_text
        self._turn_waiting_on = f"the plan (written to {plan_path})"

    def _emit_plan_as_final_text(self, turn_no: int, plan_text: str) -> Iterator[events.Event]:
        """A synthetic assistant message carrying `plan_text` verbatim, so
        every sink (PrintModeSink/StreamJsonSink/the TUI transcript) shows
        the plan as the turn's final answer with zero sink-side special
        casing -- see `_handle_exit_plan_mode`'s own docstring."""
        self.log.append_assistant(content=[{"type": "text", "text": plan_text}], stop_reason="end_turn")
        yield events.message_start(turn=turn_no, model=self.model_ref.raw)
        yield events.text_delta(plan_text, turn=turn_no)
        yield events.message_end(turn=turn_no, stop_reason="end_turn", usage={})

    def _dispatch_tools(self, turn_no: int, tool_use_blocks: list, tool_call_flags: Optional[dict] = None,
                         *, repair_outcomes: Optional[list] = None) -> Iterator[events.Event]:
        """Runs every tool_use in this assistant turn, per call, in order:
        length/malformed short-circuit (finding 3) -> basic shape validate
        (agent/invariants.validate_tool_use) -> repair (agent/repair.py:
        name resolution, schema coerce, duplicate detection) -> loop
        breaker (rule 8) -> permission decide -- all via `_resolve_tool_call`
        -- then dispatch -> truncate (tools/truncate.py). A RUN of
        consecutive READY read-only calls is accumulated and dispatched
        together on `tools.registry.run_read_only_batch`'s 4-thread pool
        (results re-ordered back to call order); anything else (not ready,
        or ready but not read-only) breaks the run and dispatches/resolves
        immediately. `tool_use_ready` (and a would-be `permission_request`)
        is still yielded per-call, in ORIGINAL order, the instant each
        call's decision is known -- BEFORE any dispatch happens for it or
        anything after it -- so an interrupt right after the Nth
        `tool_use_ready` still guarantees nothing from N onward ever ran
        (must-do 5: interrupt correctness is not weakened by batching).
        `ctx` reuses the SAME read_cache/bash_state dicts for the whole
        session. Returns True (via the generator's return value) iff the
        turn should end now rather than call the model again."""
        tool_call_flags = tool_call_flags or {}
        from halo_harness.hooks import env_file_path
        ctx = ToolContext(cwd=self.cwd, read_cache=self._read_cache, abort=self.abort,
                           bash_state=self._bash_state, session_dir=self.log.dir / self.log.session_id,
                           registry=self.tool_registry, env=self.tool_env, catalog=self.session_catalog,
                           mcp_manager=self.mcp_manager, agent_runtime=self.agent_runtime,
                           job_registry=self.job_registry, vision=self._tool_vision(),
                           model_ref=getattr(self.model_ref, "raw", None),
                           session_allow_rule=lambda rule_text: self.permission_engine.add_session_allow_rule(
                               rule_text, temporary=True),
                           env_file=env_file_path(self.log.session_id),
                           permission_engine=self.permission_engine, effort=self.effort,
                           plugin_roots=self.plugin_roots,
                           # 2.0.7 round 0c: Bash's steer-cut channel (see
                           # `_steer_cut_event`'s own init comment). Deliberately
                           # NOT folded into ctx.abort -- only Bash-shaped
                           # subprocess calls that can hand off to the job
                           # registry observe it; every other tool keeps the
                           # pre-0c "running tools finish" contract.
                           steer_cut=self._steer_cut_event)
        # 0c: arm the steer-cut watcher for this turn (no-op when one is
        # already alive -- a turn with many dispatches shares ONE watcher).
        self._ensure_steer_cut_watcher()
        # H10 Part A: `_turn_body` (this method's one real caller) now
        # computes this UP FRONT, so it can log `tool_meta` on the SAME
        # assistant node before this method ever runs, and passes it in --
        # a direct unit-test call with no `repair_outcomes=` still gets it
        # computed here exactly as before.
        if repair_outcomes is None:
            repair_outcomes = repair_assistant_turn(tool_use_blocks, self.tool_registry, catalog=self.session_catalog)
        _agent_tree.tools_called(self, [(getattr(o, "block", None) or {}).get("name") for o in repair_outcomes])  # 3.6.0.10 M10

        end_turn = False
        pending_batch: list = []  # `item` dicts: a run of consecutive READY read-only calls, dispatch deferred
        agent_batch: list = []    # `item` dicts: a run of consecutive READY Agent/Task calls, <=4 concurrent (H6 scope B)

        def _run_agent_batch() -> Iterator[events.Event]:
            """H5c finding 8: replaces the old pair (`_dispatch_agent_batch`
            running the whole pool synchronously, THEN `_flush_agent_batch_
            items` yielding every child's BUFFERED events all at once) with
            ONE streaming generator: every child's events -- most
            importantly a `permission_request`, which the child's OWN
            thread then blocks on, waiting for a live answer -- now reach
            THIS generator's caller (and therefore the live TUI) the
            INSTANT they happen, via one worker thread per concurrent
            child pushing into a shared queue this generator drains as it
            runs (`ThreadPoolExecutor.submit`, not the old blocking `.map`,
            still capped at `MAX_CONCURRENT_AGENTS`). A child blocked
            waiting for its own permission answer could never finish
            "buffering" under the old scheme, so its ask would never have
            reached anything -- `agent/subagent.py`'s `_run_child_to_
            completion` streaming every event via an `on_event` callback
            (never buffering first) is what makes this whole fix possible.
            Each item's `tool_result` is finalized (in ORIGINAL order) only
            once every child in this batch has actually finished.

            Halo 2.0.7 round 0c: the drain loop no longer BLOCKS on
            `q.get()` -- it polls with a timeout so a steer queued while
            the batch runs is noticed within ~0.25s and FORWARDED into the
            live children (`_forward_pending_steers_to_children`), so the
            human's words reach the running work instead of queueing
            behind the whole batch."""
            nonlocal end_turn
            from halo_harness.agent.subagent import effective_max_concurrent, run_agent_call
            from halo_harness.tools.base import ToolResult

            # 0c: nothing for the cut event to do while the batch runs
            # (steers are FORWARDED, not waited out) -- never let a stale
            # set event from before the batch leak into a child-adjacent
            # solo dispatch afterwards.
            self._steer_cut_event.clear()
            q: "queue.Queue" = queue.Queue()
            _DONE = object()
            # 0c: children that exist BEFORE this batch began are someone
            # else's work (a still-running background task from an earlier
            # turn) -- only children NEW since the snapshot are this
            # batch's, and only they receive forwarded steers.
            _pre_keys = set(self.agent_runtime.live_children.keys())

            def _run_one(it: dict) -> None:
                try:
                    # H5c finding 7: a call QUEUED behind the pool's
                    # `MAX_CONCURRENT_AGENTS` limit (a 5th Agent call when
                    # only 4 workers are free) must not start a child
                    # session at all once Esc/Ctrl+C already fired while it
                    # was waiting -- checked here, on the worker thread,
                    # right before it would otherwise begin (never before
                    # the pool even starts, which would also block the
                    # calls that DID already get a slot).
                    if self.abort.is_set():
                        it["result"] = ToolResult("Sub-agent not started: interrupted by the user.", is_error=True)
                        return
                    def _grab_child(child) -> None:
                        # 0c: keep the child Session handle on the item so
                        # the finally below can hand unapplied steers back.
                        it["child"] = child

                    from halo_harness.crew.map_run import agent_call as _map_agent_call  # 3.6.0.0 R3: main's hand-off on a map
                    _, tr = _map_agent_call(
                        run_agent_call, runtime=self.agent_runtime, tool_id=it["tool_id"], tool_input=it["input"],
                        tool_name=it["name"], on_event=q.put, on_child=_grab_child,
                    )
                    it["result"] = tr
                except Exception as e:  # run_agent_call is documented "never raises" -- defense in depth anyway
                    log.exception("sub-agent dispatch failed for tool_id=%r", it.get("tool_id"))
                    it["result"] = ToolResult(f"Sub-agent dispatch failed: {type(e).__name__}: {e}", is_error=True)
                finally:
                    q.put((_DONE, it))
                    # 0c cost guard: a forwarded steer the child never got
                    # to apply (its turn ended between our forward and its
                    # next safe point) sits in the child's own leftover
                    # list -- nobody drains a child's leftovers (only
                    # `run()`/headless drain the MAIN session's), so hand
                    # every one back to THIS session, where the next safe
                    # point applies it. The child's turn is fully over
                    # here (same thread ran it), so the read is race-free.
                    _child = it.get("child")
                    if _child is not None:
                        _left = list(getattr(_child, "_leftover_steer_texts", None) or [])
                        if _left:
                            for _text in _left:
                                self.steer(_text)
                            _child._leftover_steer_texts = []

            # 2.0.2 review finding 10: `wrap_for_pool`, called on THIS
            # (submitting) thread -- see `SessionConcurrencyGate`'s own
            # docstring (agent/subagent.py) for why a bare `threading.
            # local` cannot carry a nesting depth across the thread
            # boundary a fresh pool worker always is, even for a single
            # Agent tool_use (this pool is built regardless of count).
            _cap = effective_max_concurrent(self.agent_runtime)
            with self.agent_runtime.concurrency_semaphore.pool(max_workers=min(_cap, len(agent_batch)), limit=_cap) as pool:
                for it in agent_batch:
                    pool.submit(_run_one, it)
                remaining = len(agent_batch)
                while remaining > 0:
                    # 0c: poll for a steer typed while the batch runs --
                    # checked on EVERY iteration (a lock peek, cheap), not
                    # only on quiet timeouts, so a chatty child streaming
                    # deltas nonstop can never starve the check.
                    if self._pending_steer():
                        n = self._forward_pending_steers_to_children(_pre_keys)
                        if n:
                            yield events.system_note(
                                f"↳ steer forwarded into {n} running sub-agent{'s' if n != 1 else ''}")
                    try:
                        got = q.get(timeout=0.25)
                    except queue.Empty:
                        continue
                    if isinstance(got, tuple) and len(got) == 2 and got[0] is _DONE:
                        remaining -= 1
                        continue
                    yield got

            for it in agent_batch:
                yield from self._finalize_tool_result(turn_no, it, ctx.session_dir)
                if it.get("_plan_as_final_text") is not None:
                    yield from self._emit_plan_as_final_text(turn_no, it["_plan_as_final_text"])
                if it.get("end_turn"):
                    end_turn = True

        def _dispatch_pending_batch() -> None:
            """Actually RUN every item in `pending_batch` (fills in each
            `item["result"]`) -- does NOT log/yield anything; the caller
            still has to `_finalize_tool_result` each one itself, in order,
            same as a solo dispatch. finding 5 must-do: each call gets its
            OWN `tool_use_id` (the 3rd tuple element) so a pooled MCP
            result that needs to spill doesn't collide/silently skip."""
            calls = [(it["name"], it["input"], it["tool_id"]) for it in pending_batch]
            results = run_read_only_batch(self.tool_registry, calls, ctx)
            # ruff B905: `results` is one ToolResult per `calls` entry, by
            # construction (run_read_only_batch's own contract) -- strict=
            # True turns any future violation of that into a loud crash
            # instead of a silently-truncated/misaligned result set.
            for it, tr in zip(pending_batch, results, strict=True):
                it["result"] = tr

        def _abandon_queued(reason: str) -> Iterator[events.Event]:
            """vibes/review.md finding 53: Esc (the session's abort Event)
            while read-only calls or Agent calls are only QUEUED -- not yet
            dispatched -- must not start them. Each queued item already got
            its `tool_use_ready`; here it is finalized as an interrupted
            result instead of running (a call whose dispatch genuinely began
            still finishes: only never-started work is abandoned)."""
            nonlocal pending_batch, agent_batch
            for queued in pending_batch + agent_batch:
                queued["ready"] = False
                queued["text"] = reason
                yield from self._finalize_tool_result(turn_no, queued, ctx.session_dir)
            pending_batch = []
            agent_batch = []

        def _release_item_waiters(it: dict) -> None:
            """finding 53: a permission/question slot parked by
            `_resolve_tool_call` is only popped by `_await_reply` -- an
            interrupt that lands BETWEEN the two left it registered for the
            life of the session. Pop whatever this item parked."""
            self._permission_waiters.pop(it.get("ask_request_id"), None)
            self._question_waiters.pop(it.get("question_request_id"), None)

        # ruff B905: repair_assistant_turn appends exactly one outcome per
        # input block, always (see its own docstring/loop) -- strict=True
        # documents that invariant instead of silently tolerating a future
        # mismatch.
        for i, (tu, outcome) in enumerate(zip(tool_use_blocks, repair_outcomes, strict=True)):
            # Halo 3.0.5.0 (Fleet): before every tool call -- hold while
            # paused (an Esc ends the hold and is seen just below); a stop
            # (or a redirect) leaves the rest of this round unrun.
            _fleet = _inbox_gate.before_tool(self)
            if _fleet is not None:
                yield from _abandon_queued(_fleet[0])
                yield from self._synthesize_unrun_tool_results(
                    turn_no, tool_use_blocks[i:], ctx.session_dir, reason=_fleet[0])
                if _fleet[1]:
                    return True
                break

            if self.abort.is_set():
                # review finding 2: nothing FURTHER starts once
                # interrupted -- a call already dispatched (solo, or
                # inside an already-running batch) is allowed to finish;
                # this and every remaining call become synthesized
                # interrupted results instead of ever reaching decide()/
                # dispatch. Flush whatever was already announced first.
                yield from _abandon_queued("Tool call interrupted by user")
                yield from self._synthesize_unrun_tool_results(
                    turn_no, tool_use_blocks[i:], ctx.session_dir, reason="Tool call interrupted by user",
                )
                return True

            if self._pending_steer():
                # H5c finding 6: a steer already queued BEFORE this
                # iteration starts (typed during the stream tail, during
                # `_maybe_auto_compact`, or during a PreToolUse/permission
                # hook for an EARLIER call in this same turn) must stop
                # every call from here on, INCLUDING whatever is sitting in
                # `pending_batch`/`agent_batch` -- unlike an Esc/abort,
                # those are never flushed: `dispatch()` was never actually
                # called for any of them (only accumulated, dispatch
                # deferred until the run breaks), so none of them count as
                # "a running tool" yet -- "running tools finish" (scope
                # 0(c)) only ever meant a call whose `dispatch()` genuinely
                # started. Each already got its own `tool_use_ready` when
                # first queued into the batch, so they are finalized
                # directly here (not via `_synthesize_unrun_tool_results`,
                # which would re-announce them with a second event).
                reason = "not run: the user sent a new message first"
                for batched_item in pending_batch:
                    batched_item["ready"] = False
                    batched_item["text"] = reason
                    yield from self._finalize_tool_result(turn_no, batched_item, ctx.session_dir)
                pending_batch = []
                for agent_item in agent_batch:
                    agent_item["ready"] = False
                    agent_item["text"] = reason
                    yield from self._finalize_tool_result(turn_no, agent_item, ctx.session_dir)
                agent_batch = []
                yield from self._synthesize_unrun_tool_results(
                    turn_no, tool_use_blocks[i:], ctx.session_dir, reason=reason,
                )
                break

            item = self._resolve_tool_call(tu, outcome, tool_call_flags)
            tool_id, name = item["tool_id"], item["name"]

            if self.abort.is_set():
                # finding 14 (major, h4-h5-h3c review): Esc that fired
                # WHILE `_resolve_tool_call` was running (most notably: a
                # slow PreToolUse/PermissionRequest hook -- both now poll
                # `abort` themselves mid-wait and return early, see
                # `run_command_hook`/`run_http_hook`'s own docstrings) must
                # stop THIS call from ever dispatching too, not just the
                # NEXT iteration's own top-of-loop check -- the old code
                # only checked `abort` there, so a hook that noticed the
                # interrupt and returned early still let the gated Write
                # run anyway.
                _release_item_waiters(item)
                yield from _abandon_queued("Tool call interrupted by user")
                yield from self._synthesize_unrun_tool_results(
                    turn_no, tool_use_blocks[i:], ctx.session_dir, reason="Tool call interrupted by user",
                )
                return True

            yield events.Event("tool_use_ready", {"id": tool_id, "name": name, "input": item["input"],
                                                    "repaired": item["repaired"], **_policy_gate.fields(item)}, turn=turn_no)
            for msg in item.pop("hook_system_messages", None) or []:
                yield events.notification(msg)
            if "ask_reason" in item:
                # H9 critical review finding 2: the event's own "id" is
                # what the UI echoes back verbatim through `resolve_
                # permission` (tui/dispatch.py's `_show_permission_card`
                # reads `data.get("id")` as `request_id`), so it must be
                # the SAME (possibly agent_id-namespaced) key `_resolve_
                # tool_call` actually inserted into `_permission_waiters`
                # -- falls back to the bare `tool_id` for the immediate-
                # deny (non-blocking) path, which never inserts a waiter
                # at all, so there's nothing for it to collide with.
                yield events.Event("permission_request", {"id": item.get("ask_request_id", tool_id), "name": name,
                                                            "input": item["input"], "reason": item["ask_reason"],
                                                            "suggested_rule": item.get("suggested_rule")}, turn=turn_no)

            if item.get("pending_ask"):
                # U2: this really BLOCKS the worker thread until the UI's
                # PermissionCard answers (`answer_permission` ->
                # `resolve_permission`) or the abort Event fires.
                #
                # W3b item 11: start/end (turn-relative ms, same clock
                # `self._timeline` uses everywhere else) and the resolved
                # decision recorded around the real blocking call -- the
                # `permission_request` event just above marks only the ASK,
                # never how long the answer took or what it was.
                wait_start_ms = self._timeline.elapsed_ms()
                decision = self._await_permission_decision(item.get("ask_request_id", tool_id))
                decision_label = getattr(decision, "action", None) if decision is not None else "dismissed"
                self._timeline.record_permission_wait(wait_start_ms, self._timeline.elapsed_ms(), decision_label, f"{name}: {item.get('ask_reason') or ''}".strip(": "))
                self._apply_permission_decision(item, decision)

            if item.get("pending_question"):
                # U2: the AskUserQuestion round trip -- never dispatched to
                # the tool itself; the UI's answer becomes its result.
                # W4a: "id" is the (possibly agent_id-namespaced) request_id
                # `_resolve_tool_call` parked the waiter under, never a bare
                # tool_id -- see that branch's own comment.
                q_request_id = item.get("question_request_id", tool_id)
                yield events.Event("question", {"id": q_request_id, "name": name,
                                                "input": item.get("question_input", item["input"])}, turn=turn_no)
                answer = self._await_reply(self._question_waiters, q_request_id)
                item.pop("pending_question", None)
                if item.get("builder_preview") is not None:  # 3.6.0.0 R3: the Builder card's answer -> what is written
                    from halo_harness.crew.map_events import builder_done as _builder_done, card_done as _map_card_done
                    from halo_harness.crew.session_tool import finish as _builder_finish
                    _map_card_done(self, q_request_id)
                    try:
                        item["result"] = ToolResult(_builder_finish(item["builder_preview"], answer, self) if answer is not None
                                                    else item["builder_preview"]["text"] + "\nThe card was dismissed: nothing was written.")
                    finally:  # 3.6.0.2 R25: after the write, for every card (dismissed: left; a raise: failed)
                        _builder_done(self, q_request_id, item["builder_preview"].get("outcome"))
                    item["ready"] = True
                elif answer is None:
                    item["text"] = "The user did not answer (the question was dismissed or the turn interrupted)."
                else:
                    item["result"] = ToolResult(answer if isinstance(answer, str)
                                                  else json.dumps(answer, ensure_ascii=False, default=str))
                    item["ready"] = True

            special = item.get("special")
            if special == "EnterPlanMode":
                yield from self._handle_enter_plan_mode(turn_no, item)
            elif special == "ExitPlanMode":
                yield from self._handle_exit_plan_mode(turn_no, item)

            if item["ready"] and name in ("Agent", "Task"):
                if pending_batch:
                    # vibes/review.md finding 49: read-only calls the model
                    # listed BEFORE this Agent call run (and are finalized)
                    # first -- deferred to the end of the run they used to
                    # execute AFTER the sub-agent, observing its edits.
                    _dispatch_pending_batch()
                    yield from self._fire_post_tool_batch(turn_no, pending_batch)
                    for batched_item in pending_batch:
                        yield from self._finalize_tool_result(turn_no, batched_item, ctx.session_dir)
                        if batched_item.get("end_turn"):
                            end_turn = True
                    pending_batch = []
                agent_batch.append(item)
                continue  # deferred -- dispatched together (<=4 concurrent) when this run breaks

            if agent_batch:
                yield from _run_agent_batch()
                agent_batch = []

            # A call the loop already answered itself (EnterPlanMode, an
            # AskUserQuestion reply) keeps that result: never re-run it.
            if item["ready"] and "result" not in item and self.tool_registry.is_read_only(name):
                pending_batch.append(item)
                continue  # deferred -- dispatched only when the run breaks (below) or at the end

            # 2.0.6 round 5 (parallel read-only tool calls, the review's
            # item 4): a Bash call whose command is PROVABLY read-only (a
            # single plain command from the read-only whitelist, zero
            # shell metacharacters -- `bash_command_is_read_only`'s own
            # docstring) joins the same concurrent batch as Read/Grep/
            # Glob. Anything else (a pipe, a redirect, an && chain, an
            # unknown binary) stays sequential exactly as before.
            if item["ready"] and name == "Bash" and "result" not in item:
                from halo_harness.tools.bash import bash_command_is_read_only
                cmd = (item.get("input") or {}).get("command")
                if isinstance(cmd, str) and bash_command_is_read_only(cmd):
                    pending_batch.append(item)
                    continue

            # This call breaks any read-only run in progress: run + finalize
            # the WHOLE pending batch first (those calls were already
            # announced earlier and never depend on anything after them),
            # THEN handle the current one the same way.
            if pending_batch:
                _dispatch_pending_batch()
                yield from self._fire_post_tool_batch(turn_no, pending_batch)
                for batched_item in pending_batch:
                    yield from self._finalize_tool_result(turn_no, batched_item, ctx.session_dir)
                    if batched_item.get("end_turn"):
                        end_turn = True
                pending_batch = []

            if item["ready"] and "result" not in item:
                # H3/H4 must-do: wire progress_cb -> tool_progress events.
                # Solo dispatch only (never the concurrent read-only pool
                # below, which shares ONE ctx across threads -- a per-call
                # mutable callback there would race); a fresh per-call
                # ToolContext, via dataclasses.replace, keeps read_cache/
                # bash_state/abort/session_dir/registry/env as the SAME
                # shared objects, only tool_use_id/progress_cb differ.
                # review finding 15: `progress_cb` is a plain sync callback
                # from INSIDE a blocking `dispatch()` call, so truly
                # streaming each chunk out as its own live event needs a
                # thread/queue this pass doesn't have time for -- the
                # bounded collector below at least keeps a 60MB-streaming
                # Bash command from holding millions of characters in RAM
                # for the whole run (the old plain list did exactly that,
                # verified: 8.6M characters retained for a 300k-character
                # final result), keeping only a head/tail sample.
                progress_chunks = _BoundedChunks()
                item_ctx = dataclasses.replace(ctx, tool_use_id=tool_id, progress_cb=progress_chunks.append)
                if name == "Bash":
                    # finding 9 (W6a): the shadow "before" snapshot for a
                    # Bash call, taken HERE -- synchronously, on THIS (the
                    # session's own worker) thread, immediately before
                    # the real command runs. The TUI used to take it on a
                    # SEPARATE Textual worker thread, scheduled only once
                    # the drain loop (a different thread, reacting to this
                    # item's own `tool_use_ready` event) got around to it
                    # -- this thread dispatches the real command right
                    # after that yield regardless of when (or whether) that
                    # ever happened, so a fast command could finish before
                    # that worker even started, making "before" identical
                    # to "after" and nothing was ever recorded. Carried to
                    # the TUI through the `tool_result` event below
                    # (`_finalize_tool_result`), never through the log.
                    from halo_harness.shadow import git_status_dirty_paths
                    item["_bash_shadow_before"] = git_status_dirty_paths(self.cwd)
                    item["_shadow"] = {"cwd": str(self.cwd)}  # 3.6.0.37 F3: the "after" is taken in the same folder
                else:  # 3.6.0.37 P1: a Write/Edit/NotebookEdit target's bytes from BEFORE the call, same place
                    from halo_harness.shadow_record import capture_before
                    item["_shadow"] = capture_before(name, item["input"])
                # 0c: a clean slate for exactly the call about to run -- a
                # cut event left set by an earlier steer (consumed by the
                # safe point, or forwarded into children) must never
                # insta-kill this call.
                self._steer_cut_event.clear()
                item["result"] = self.tool_registry.dispatch(name, item["input"], item_ctx)
                # 3.3.14.0 R2 (REVIEW #11): under a matching `after` policy the live output is what it left
                for chunk in _policy_gate.progress(self, item, progress_chunks.chunks):
                    yield events.Event("tool_progress", {"id": tool_id, "name": name, "text": chunk}, turn=turn_no)
            yield from self._finalize_tool_result(turn_no, item, ctx.session_dir)
            if item.get("_plan_as_final_text") is not None:
                yield from self._emit_plan_as_final_text(turn_no, item["_plan_as_final_text"])
            if item.get("end_turn"):
                end_turn = True
            if self._pending_steer():
                # review finding 6 / scope 0(c): checked per TOOL, not
                # just once per whole batch -- a steer that arrived while
                # this call was running stops any FURTHER call in this
                # same assistant turn from starting; the one that just
                # finished is kept (it already ran to completion).
                # `_turn_body`'s own post-dispatch check applies it.
                #
                # finding 3 (critical): the OLD code broke out of this loop
                # right here with NO result for tool_use_blocks[i+1:] --
                # `_apply_pending_steers_events` (called right after
                # `_dispatch_tools` returns) then appended the steer as the
                # very next user-role message, so the log carried an
                # assistant turn with unanswered tool_use blocks followed
                # directly by a new user turn: invariant rule 2 broken,
                # 400s on `ant:`/Databricks Claude routes forever after.
                # Every call that didn't get a chance to run is synthesized
                # an `is_error` result right here, before the break, same
                # as the abort branch above already does for an interrupt.
                yield from self._synthesize_unrun_tool_results(
                    turn_no, tool_use_blocks[i + 1:], ctx.session_dir,
                    reason="not run: the user sent a new message first",
                )
                # external review finding 8 (2026-10-08): the top-of-loop
                # steer branch above already refuses pending_batch/
                # agent_batch the same way -- this per-tool branch used to
                # break WITHOUT clearing them, so the flush below the loop
                # then RAN the deferred read-only batch and SPAWNED the
                # queued sub-agents even though the user had redirected.
                # Same refusal, same "not run" results, same reason.
                reason = "not run: the user sent a new message first"
                for batched_item in pending_batch:
                    batched_item["ready"] = False
                    batched_item["text"] = reason
                    yield from self._finalize_tool_result(turn_no, batched_item, ctx.session_dir)
                pending_batch = []
                for agent_item in agent_batch:
                    agent_item["ready"] = False
                    agent_item["text"] = reason
                    yield from self._finalize_tool_result(turn_no, agent_item, ctx.session_dir)
                agent_batch = []
                break

        if self.abort.is_set() and (pending_batch or agent_batch):
            # finding 53: an Esc that landed after the last call was queued
            # (the loop's own checks only run at the top of an iteration)
            # must not start the deferred batch either.
            yield from _abandon_queued("Tool call interrupted by user")
            return True
        _fleet = _inbox_gate.before_tool(self) if (pending_batch or agent_batch) else None
        if _fleet is not None:  # 3.0.5.0: a stop or redirect that landed after the last call was queued
            yield from _abandon_queued(_fleet[0])
            return _fleet[1] or end_turn
        if pending_batch:
            _dispatch_pending_batch()
            yield from self._fire_post_tool_batch(turn_no, pending_batch)
            for batched_item in pending_batch:
                yield from self._finalize_tool_result(turn_no, batched_item, ctx.session_dir)
                if batched_item.get("end_turn"):
                    end_turn = True
        if agent_batch:
            yield from _run_agent_batch()
        return end_turn

    def _synthesize_unrun_tool_results(self, turn_no: int, remaining_blocks: list, session_dir, *,
                                        reason: str) -> Iterator[events.Event]:
        """finding 3 (major, h4-h5-h3c review): every `tool_use` block that
        never got a chance to run (the turn ended early -- an interrupt, or
        a steer noticed mid-dispatch) must still get a synthesized
        `is_error` `tool_result` right here, before `_dispatch_tools`
        returns -- otherwise the NEXT request violates "every tool_use has
        exactly one tool_result before the next assistant turn"
        (`agent/invariants.py`'s own rule 2) and `translate.py`'s
        `("call_2", "(no result)")` placeholder tells the model a write
        that never ran produced empty output; on `ant:`/Databricks Claude
        routes the next request 400s outright, and so does EVERY later
        turn in the process (`find_unpaired_tool_use_ids` only ever checks
        the LAST assistant node, so a gap here is never self-healed by a
        later call)."""
        for remaining_tu in remaining_blocks:
            r_id, r_name = remaining_tu.get("id"), remaining_tu.get("name")
            item = {"tool_id": r_id, "name": r_name, "input": remaining_tu.get("input") or {},
                     "ready": False, "text": reason, "repaired": False}
            yield events.Event("tool_use_ready", {"id": r_id, "name": r_name, "input": item["input"],
                                                    "repaired": False}, turn=turn_no)
            yield from self._finalize_tool_result(turn_no, item, session_dir)

    def _fire_post_tool_batch(self, turn_no: int, pending_batch: list) -> Iterator[events.Event]:
        """H4 scope B: PostToolBatch -- fires once for a whole dispatched
        read-only batch, observational (its own JSON output is not applied
        back to the individual results; each item's own PostToolUse/
        PostToolUseFailure -- fired from `_finalize_tool_result` right
        after this -- is what can annotate/block ONE result)."""
        if self.hook_runner is None or not self.hook_runner.has_hooks("PostToolBatch"):
            return
        tool_calls = [{
            "tool_name": it["name"], "tool_input": it["input"], "tool_use_id": it["tool_id"],
            "tool_response": self._post_tool_use_response_value(it["result"].content),
        } for it in pending_batch if it.get("result") is not None]
        if not tool_calls:
            return
        payload = self.hook_runner.payload("PostToolBatch", extra={"tool_calls": tool_calls})
        # H5c finding 12: `abort` threaded through -- Esc during a slow
        # PostToolBatch command hook used to be completely ignored.
        outcome = self._run_hook("PostToolBatch", payload, matched="", abort=self.abort)
        for msg in outcome.system_messages:
            yield events.notification(msg)

    # ---- the interactive command pump (U2, D-Contract) -------------------

    def refresh_role_table(self) -> None:
        """vibes/review.md finding 58: recompute the persisted/cost-aware
        layer of the live role table (`/roles on|off`, a `/model` provider
        switch) IN PLACE -- the dict is shared by reference with `self.roles`
        and every child runtime, so sub-agent routing follows. Entries the
        session added on top of the layer it was built with (a team's
        roles, a loaded template) are kept; `roles.enabled` off empties the
        table outright, the same "every role is the session model" it
        always meant at build time. Never raises."""
        try:
            from halo_harness.roles import resolve_role_table, roles_mode_enabled
            table = self.agent_runtime.role_table
            if not isinstance(table, dict):
                return
            env = getattr(self, "tool_env", None) or {}
            sub = env.get("CLAUDE_CODE_SUBAGENT_MODEL") or (
                self.settings.subagent_model if self.settings is not None else None)
            base = resolve_role_table(provider=self.model_ref.provider, subagent_model=sub)
            old = self._role_table_base or {}
            # 3.0.1.0 review item 52: the session's additions (a team's
            # roles merged at build time, a loaded template) accumulate in
            # their own dict, so `/roles off` then `/roles on` brings them
            # back instead of losing them with the emptied table.
            extras = dict(getattr(self, "_role_table_extras", None) or {})
            extras.update({k: v for k, v in table.items() if k not in old or old[k] != v})
            self._role_table_extras = extras
            fresh = dict(base)
            if roles_mode_enabled():
                fresh.update(extras)
            table.clear()
            table.update(fresh)
            self._role_table_base = dict(base)
        except Exception:
            log.debug("refresh_role_table failed", exc_info=True)

    def set_model(self, model_ref: ModelRef, model_profile: ModelProfile, creds=None) -> None:
        """Swap the active model mid-session (`/model`): the ref, its
        profile and (when given) its credentials, plus the derived Route/
        provider profile every request builder reads.

        review finding 14: three things used to go silently stale here --
        (a) every already-loaded `McpTool.vision` flag (a switch away
        from a vision model kept sending logged screenshots as
        `image_url` parts a text-only endpoint rejects), (b) the
        SessionCatalog's tool-count CAP (OpenRouter 128 -> Databricks 32
        made every later request fail with `tool_catalog_too_large` once
        enough ToolSearch loads had accumulated past the new, smaller
        cap) -- fixed by re-gating vision and LRU-evicting down to fit,
        and (c) no log record of the switch at all -- a `meta` node now
        carries the new model + the (possibly just-shrunk) tool list, the
        same shape `_on_catalog_grow` already logs."""
        from halo_harness.guest import worker_refuses
        if worker_refuses(model_ref):  # 3.6.0.26 H: a hand-out worker never moves off his own local models
            raise ValueError(f"{model_ref.raw} is not one of your own local models: a hand-out stays local")
        old_model_raw = self.model_ref.raw
        _old_provider = self.model_ref.provider
        # Halo 2.0.5 round 5: the SAME host-dialect override __init__
        # applies to a starting ref, applied to every MID-session switch
        # (`/model`, the fallback chain, a restore) -- a freshly parsed
        # `ol:` ref on an OpenAI-dialect host must route through
        # call_openai_chat here too, or a switch onto it would 404 the
        # gateway's native paths. `model_ref.raw` (the label and the
        # PreModelSwitch payload just above) is never affected.
        from halo_harness.providers.ollama import apply_host_dialect
        model_ref = apply_host_dialect(
            model_ref, self.settings.effective_env if self.settings is not None else None)
        self._fire_model_switch("PreModelSwitch", old_model=old_model_raw, new_model=model_ref.raw)
        self.model_ref = model_ref
        self.model_profile = model_profile
        # pass-B finding 2 (critical): this used to be `if creds is not
        # None: self.creds = creds`, which KEPT the previous model's
        # credentials whenever a caller passed `creds=None` -- the next
        # turn then sent the transcript to the OLD provider's URL with
        # the OLD key under the NEW model id. `Controller.set_model` now
        # refuses before ever queuing this call when a cloud ref's creds
        # don't resolve, so a `creds=None` caller is correct to CLEAR, never
        # to inherit whatever provider the session happened to be on a
        # moment ago.
        self.creds = creds
        self.model_label = model_ref.raw
        self.route = Route(provider=model_ref.provider, upstream_model=model_ref.model, dialect=model_ref.dialect)
        if model_ref.provider != _old_provider:
            self.refresh_role_table()  # finding 58: the cost-aware default follows the provider
        # parity gap (W6a): `--betas`'s own `anthropic-beta` header was
        # computed ONCE, at construction time (`headless.build_session`),
        # gated on the STARTING route alone -- `set_model` never
        # recomputed it, so a later `/model` switch AWAY from an
        # Anthropic-family route kept sending it to OpenRouter/Databricks-
        # chat (the exact cross-route leak part 10 fixed for session
        # START only), and a switch INTO one never gained it. Recomputed
        # here with the identical gate `build_session` uses, on every
        # switch.
        self.extra_headers = {k: v for k, v in self.extra_headers.items() if k != "anthropic-beta"}
        if self.cli_flags.get("betas"):
            is_anthropic_family = model_ref.provider == "anthropic" or (
                model_ref.provider == "databricks" and model_ref.dialect == "anthropic-passthrough")
            if is_anthropic_family:
                self.extra_headers["anthropic-beta"] = ",".join(self.cli_flags["betas"])
        # item 22 remainder: same state_dir threading as __init__ above --
        # a /model switch onto a Databricks endpoint with its own learned
        # rule picks it up immediately, not just a freshly-started session.
        self.provider_profile = resolve_profile(self.route, state_dir=self.state_dir)
        # 1.0.1 fixpass finding 6: `self.cost_meter` was built ONCE, at
        # Session construction time, from the STARTING model's own prices
        # (see __init__ above) and never touched again here -- every turn
        # after a `/model` switch kept billing (and the status bar kept
        # showing) the OLD model's per-token rates against the NEW model's
        # real usage. `total_usd`/`turns` accumulated so far are correctly
        # left alone (spend already recorded is real spend, priced at
        # whatever was true when it happened) -- only the METER's rates
        # move to match what NEW usage will actually cost from here on.
        self.cost_meter.price_in = model_profile.price_in
        self.cost_meter.price_out = model_profile.price_out
        self.cost_meter.price_cache_read = model_profile.price_cache_read
        self.cost_meter.price_cache_write = model_profile.price_cache_write

        # 1.0.1 hotfix 20.4: `/model` re-clamps the CARRIED-OVER effort for
        # the NEW route -- an effort value valid on the old model (say
        # `xhigh` on a DeepSeek chat route) can be exactly the value the
        # NEW route's own `output_config.effort` schema rejects (item 19's
        # bug, but triggered by a model switch instead of session start).
        # `effort_change_note` is read by both callers of this method
        # (agent/loop.py's own command pump and controller.py's `set_model`)
        # to tell the user their effort level just changed under them.
        self.effort_change_note: Optional[str] = None
        from halo_harness.providers.profiles import clamp_effort
        from halo_harness.providers.request import _anthropic_model_supports_adaptive_thinking
        if self.effort is not None:
            clamped = clamp_effort(self.effort, self.provider_profile)
            # finding 6 (W6a): mirrors __init__'s own special case (same
            # condition, same override) -- an effort INHERITED FROM
            # SETTINGS (never an explicit --effort/`/effort`) that this
            # route's schema does not accept lands on the route's own
            # default, not on the clamp map's most-expensive answer.
            # __init__ only ever ran this once, at session start; a later
            # `/model` switch onto that same kind of route (Claude Code's
            # settings `effortLevel: xhigh` carried onto Databricks GLM)
            # skipped it entirely and sent `max`, the exact "GLM pauses"
            # cost part 2 fixed for session start alone.
            if (self.provider_profile.default_effort_when_unset and self.effort_source == "settings"
                    and self.effort.lower() not in self.provider_profile.effort_values_supported
                    and self.provider_profile.reasoning_default_effort):
                self.effort_requested = self.effort
                clamped = self.provider_profile.reasoning_default_effort
                self.effort_source = "default"
            if clamped != self.effort:
                self.effort_change_note = f"Effort level adjusted to '{clamped}' for {model_ref.raw} (was '{self.effort}')"
                # Halo 2.0.1 W2a: the value carried over from the OLD route
                # (itself already "sent" there) is what's being reinterpreted
                # as a request on the NEW one -- record it as "requested" so
                # `requested_vs_sent` can show the switch-triggered change,
                # not just a same-value no-op.
                self.effort_requested = self.effort
                self.effort = clamped
        elif (self.provider_profile.thinking_format == "anthropic_thinking"
              and _anthropic_model_supports_adaptive_thinking(self.model_ref.model)):
            # Switching INTO an Anthropic-family route with no effort set at
            # all yet (e.g. this session started on a chat-dialect model)
            # gets the same "high" default a session starting there would --
            # 1.0.1 fixpass finding 11: only when the NEW model is adaptive-
            # capable (see __init__'s matching comment); a non-adaptive
            # model keeps "omit -> provider default" instead.
            self.effort = "high"
            self.effort_source = "default"
        elif self.provider_profile.default_effort_when_unset and self.provider_profile.reasoning_default_effort:
            # Halo 2.0.1: switching INTO Databricks GLM with no effort set at
            # all gets the route default (`high`) explicitly, never the
            # gateway's own `max` (see __init__'s matching comment).
            self.effort = self.provider_profile.reasoning_default_effort
            self.effort_source = "default"

        for name in self.tool_registry.names():
            tool = self.tool_registry.get(name)
            if hasattr(tool, "vision"):
                tool.vision = model_profile.vision
        if self.session_catalog is not None:
            from halo_harness.agent.catalog import host_cap
            self.session_catalog.cap = host_cap(model_ref.provider)
            self.session_catalog.vision = model_profile.vision
            while (len(self.session_catalog.names) > self.session_catalog.cap
                   and self.session_catalog._evict_one()):
                pass
            self.log.append_meta(model=model_ref.raw,
                                  tools=self.tool_registry.definitions_for(self.session_catalog.names))
        else:
            self.log.append_meta(model=model_ref.raw, tools=self.tool_registry.definitions())
        self._fire_model_switch("PostModelSwitch", old_model=old_model_raw, new_model=model_ref.raw)

    def _fire_model_switch(self, event: str, *, old_model: str, new_model: str) -> None:
        """W4a: PreModelSwitch/PostModelSwitch -- "`/model`" (removed from
        NOT_EMITTED_V1). `PostModelSwitch` is one of hooks.py's own
        `_CONTEXT_ONLY_EVENTS` -- a plain-stdout reply becomes
        `additionalContext`, logged as a snapshot exactly like SessionStart's
        own already does, so a hook can brief the model on what changed."""
        if self.hook_runner is None or not self.hook_runner.has_hooks(event):
            return
        payload = self.hook_runner.payload(event, extra={"old_model": old_model, "new_model": new_model})
        try:
            outcome = self._run_hook(event, payload, matched=new_model)
        except Exception:
            return
        if outcome.additional_context:
            self.log.append_snapshot([{"type": "text", "text": outcome.additional_context}], kind="hook_context")

    def status_event(self, *, phase: str = "idle", context_tokens=None, turn: Optional[int] = None) -> events.Event:
        """The D-Contract `status` payload as THIS session knows it --
        permission_mode/session_id/context_limit filled from live state, so
        a UI never has to guess them. `mcp` comes from `self.mcp_status_fn`
        when the caller installed one (the Controller does); a bare Session
        with none wired reports no `mcp` key at all (C-2 EXTRA), never a
        fake "0/0".

        1.0.1 hotfix 14: `context_tokens` defaults to `self._last_prompt_
        tokens` (0 before the first reply of the session/since the last
        `/clear`) rather than None when the caller doesn't pass one
        explicitly -- session-start/`/clear`/mode-change/model-switch all
        call this with no `context_tokens=` override, and the status bar
        needs a real number (0, not "unknown") to show "ctx 0/1M 0%"
        before the first turn rather than blanking the field."""
        # C-2 EXTRA (owner report): `None` -- never a FAKE "0/0" reading --
        # when no `mcp_status_fn` was ever wired (print mode, a sub-agent's
        # own Session): `events.status()` only ever puts the `mcp` key on
        # the wire when it is not None, and a bare-dict status bar keeps
        # its last real count when the key is absent (see that function's
        # own docstring) -- "0 connected, 0 total" must mean a REAL empty
        # MCP registry was actually checked, never "nobody asked".
        mcp = self.mcp_status_fn() if self.mcp_status_fn else None
        # 1.0.1 part 2 (item 22 remainder): the status bar's own effort tag
        # shows "<value> (tools)" whenever this route forces an explicit
        # reasoning_effort override alongside tools (the gpt-6 table rule,
        # or a learned per-endpoint rule) -- what's ACTUALLY sent on
        # essentially every real turn, never the raw configured value that
        # would otherwise read as a lie the moment the next turn goes out.
        from halo_harness.providers.profiles import effort_display_override
        effort_tag = effort_display_override(self.provider_profile) or self.effort
        # Halo 3.3.5.0 R0 (e): on a local model the tag is what the level does there
        # (`think on` / `think off` / `think high` / `effort n/a`), never a cloud level that does nothing
        from halo_harness.providers.effort_on import local_word
        effort_tag = local_word(self) or effort_tag
        # Round 5b (brief item 7): only an `ol:` route's own measured
        # throughput is ever sent -- a model switch away from `ollama`
        # must not keep showing a stale reading from the previous model.
        throughput = self._last_ollama_throughput if self.model_ref.provider == "ollama" else None
        return events.status(
            phase=phase, model=self.model_ref.raw, turn=self.turn_count if turn is None else turn,
            context_tokens=context_tokens if context_tokens is not None else (self._last_prompt_tokens or 0),
            context_limit=self.model_profile.context_tokens,
            **self.cost_meter.cost_fields(),
            permission_mode=self.permission_engine.mode, session_id=self.log.session_id, mcp=mcp,
            total_input_tokens=self.cost_meter.total_input_tokens,
            total_output_tokens=self.cost_meter.total_output_tokens,
            effort=effort_tag,
            ollama_tokens_per_second=(throughput or {}).get("tokens_per_second"),
            ollama_prefill_seconds=(throughput or {}).get("prefill_seconds"),
            ollama_offloaded=(throughput or {}).get("offloaded"),
            ollama_warming=(throughput or {}).get("warming"),  # 3.3.5.0 R4: "warming", never a speed
            composition=_composition_fields(self),  # 3.3.5.0 R4: the last request's parts
            # C-2 finding 9: carried on every status event (not just
            # message_end) so the TUI's "saved $x" chip survives a plain
            # idle/model-switch status too -- None (no change) on every
            # cloud-model session and on a local session's very first call,
            # same "never blanks a real reading" contract message_end's own
            # saved_usd already follows.
            saved_usd=(self.cost_meter.saved_usd if self.cost_meter.saved_turns else None),
        )

    @property
    def busy(self) -> bool:
        """scope 0(c): True while a turn is actively running -- Controller.
        submit reads this (a plain Event check, thread-safe) to decide
        whether new input becomes a fresh turn or a steer."""
        return self._busy.is_set()

    def _tool_vision(self) -> bool:
        """3.3.6.0 R6: what a tool's image result may assume -- the profile's vision, or the eyes fact of a local
        model that sees (agent/eyes_offer.sees, kept per model)."""
        if self.model_profile.vision:
            return True
        try:
            from halo_harness.agent.eyes_offer import is_local, sees
            return is_local(self.model_ref) and sees(self)["value"] is True
        except Exception:
            return False

    def steer(self, text: str, images: Optional[list] = None) -> bool:
        """Thread-safe, called DIRECTLY (never through the command queue,
        same reasoning as `interrupt`/`resolve_permission`: the worker is
        parked inside the running turn's generator and can't read a
        queue). Just queues `text` -- the actual cut/apply only ever
        happens from INSIDE the turn (`_step`'s stream loop,
        `_dispatch_tools`'s per-call loop, `_turn_body`'s post-dispatch/
        post-stream safe points), never from here. Returns False (nothing
        queued) when no turn is running to steer.

        finding 5: the busy CHECK and the enqueue are one atomic operation
        under `_steer_lock` -- the old code checked `self.busy` OUTSIDE the
        lock, so a turn could finish (`turn()`'s `finally` clearing `_busy`)
        in the window between that check and actually appending to
        `_steer_queue`, silently queuing text for a turn that had already
        ended (never drained by anything, since the old `finally` never
        looked). `turn()`'s own `finally` now clears `_busy` under this
        SAME lock, so the two are fully serialized: either this call's
        enqueue is visible to that drain (and `run()` resubmits it), or
        this call runs after the drain and correctly sees `_busy` already
        cleared, returning False -- callers (`Controller.submit`,
        headless.py's stream-json reader) must treat False as "start a new
        turn instead" rather than silently dropping the text."""
        if not text:
            return False
        shown = [i for i in images or [] if isinstance(i, dict) and i.get("type") == "image"]
        with self._steer_lock:
            if not self._busy.is_set():
                return False
            if shown:  # 3.3.6.0 R6: a steer's image lands at the steer's safe point, before its text (the eyes offer
                # first when the model cannot see: `_apply_steer_images`)
                self._pending_worker_writes.append(("eyes_steer", {"images": shown}))
            self._steer_queue.append(text)
        return True

    def _steer_image_blocks(self, images: list) -> list:
        """The LOG shape of a mid-turn steer's images: the image path when this model sees, else the path as text."""
        from halo_harness.agent import image_attach
        sees = self._tool_vision()
        return [image_attach.image_block_for_log(i) if sees else {"type": "text", "text": image_attach.path_mention_text(i)}
                for i in images if isinstance(i, dict) and i.get("type") == "image"]

    def queue_log_write(self, kind: str, payload: dict) -> bool:
        """H5c finding 14: thread-safe way for a caller OUTSIDE the
        session's own worker thread (the UI thread's `@file`-mention
        ingestion, a prompt-kind slash command's own `@path` snapshot, or
        a Textual worker thread's inline `!cmd`) to write to `self.log`
        WITHOUT racing the worker thread's own writes while a turn is
        running -- the exact bug verified with `ant:`: a steer carrying
        `@b.txt`, typed while a Read tool is running, made the NEXT
        request's user message `['text', 'tool_result', 'text']` (text
        before tool_result, which Anthropic 400s on), and a `!cmd` landing
        between an assistant `tool_use` and its own `tool_result` broke
        pairing on every route.

        Applied immediately (synchronously, on the CALLING thread) when
        idle -- correct and safe, since nothing else can be touching the
        log at the same time; this is also the ordinary case (nothing
        running to race with). While BUSY, queued instead (the SAME
        `_steer_lock` `steer()` uses) and applied later by
        `_apply_pending_steers_events`, at the SAME safe point a steer's
        own text is -- always AFTER whatever tool_result is already
        logged for a call that was allowed to finish (that method is only
        ever invoked from such a safe point), and ahead of the steer text
        itself, so `[..., tool_result, mention-or-!cmd, steer text]` stays
        correctly ordered.

        `kind`/`payload` mirror `_apply_log_write`'s own dispatch: `kind`
        is `"snapshot"` (`payload = {"blocks": [...], "snapshot_kind":
        str}`) or `"inline_shell"` (`payload = {"tool_use_id", "command",
        "content", "is_error"}`). Returns True iff queued (the caller may
        want to tell the user it will show up once the turn reaches a
        safe point), False iff applied immediately."""
        with self._steer_lock:
            if self._busy.is_set():
                self._pending_worker_writes.append((kind, payload))
                return True
        self._apply_log_write(kind, payload)
        return False

    def _apply_steer_images(self, turn_no: int, images: list):
        """3.3.6.0 R6: a mid-turn steer's images: the eyes offer when the model cannot see (agent/eyes_turn.py; the
        chip's choice rides on the image), then their LOG shape as a `steer_image` snapshot."""
        from halo_harness.agent import eyes_turn, image_attach
        eyes = yield from eyes_turn.run(self, turn_no, images)
        self.log.append_snapshot([image_attach.image_block_for_log(i) if eyes["send_images"] else
                                  {"type": "text", "text": image_attach.path_mention_text(i)} for i in images],
                                 kind="steer_image")

    def _apply_log_write(self, kind: str, payload: dict) -> None:
        if kind == "eyes_steer":  # the turn ended first: no one to ask, the LOG shape by what the model sees
            self.log.append_snapshot(self._steer_image_blocks(payload.get("images") or []), kind="steer_image")
            return
        if kind == "snapshot":
            self.log.append_snapshot(payload["blocks"], kind=payload.get("snapshot_kind", "at_mention"))
        elif kind == "inline_shell":
            self.log.append_assistant(content=[
                {"type": "tool_use", "id": payload["tool_use_id"], "name": "Bash",
                 "input": {"command": payload["command"]}},
            ])
            self.log.append_tool_result(tool_use_id=payload["tool_use_id"], content=payload["content"],
                                         is_error=payload["is_error"])

    def _pending_steer(self) -> bool:
        with self._steer_lock:
            return bool(self._steer_queue)

    def _ensure_steer_cut_watcher(self) -> None:
        """Halo 2.0.7 round 0c: (re)arm the session's steer-cut watcher --
        at most ONE alive at a time. It polls `_pending_steer()` every
        0.2s while THIS session's turn is running (`_busy` set) and sets
        `_steer_cut_event` whenever a steer is queued, re-arming after
        every safe-point clear (a second steer typed later in the same
        turn gets the same protection as the first). It exits by itself
        once the turn ends (`_busy` clears), so a dispatch never has to
        own its lifetime -- and a session parked between turns has NO
        watcher running at all."""
        w = self._steer_cut_watcher
        if w is not None and w.is_alive():
            return

        def _watch() -> None:
            while self._busy.is_set():
                if self._pending_steer():
                    self._steer_cut_event.set()
                time.sleep(0.2)

        self._steer_cut_watcher = threading.Thread(target=_watch, daemon=True, name="halo-steer-cut")
        self._steer_cut_watcher.start()

    def _forward_pending_steers_to_children(self, pre_keys: "set") -> int:
        """Halo 2.0.7 round 0c: pop every queued steer and FORWARD each into
        every live child spawned since `pre_keys` (this batch's children;
        pre-existing background tasks are someone else's work and never
        touched). A steer a child ACCEPTED (`child.steer(text)` returned
        True -- its own turn is running) is consumed here: the child's own
        safe points apply it, and its finished tool_result carries the
        effect back to this session, so this session must NOT also re-apply
        the same text at its next safe point. A steer NO child could take
        (no children yet, pool still queued, or every child already past
        its turn) is requeued on THIS session unchanged, preserving the
        pre-0c behavior for it. Returns how many steer texts were
        forwarded into at least one child.

        The vanish race this relies on being closed elsewhere: a child can
        accept a steer and still end its turn before any safe point
        applies it -- `_run_one`'s own `finally` (agent-batch runner in
        `_dispatch_tools`) then hands the child's leftover list back to
        THIS session, so a forwarded steer is never silently lost."""
        with self._steer_lock:
            texts, self._steer_queue = self._steer_queue, []
        forwarded = 0
        for text in texts:
            targets = [child for agent_id, child in list(self.agent_runtime.live_children.items())
                       if agent_id not in pre_keys]
            took = False
            for child in targets:
                try:
                    if child.steer(text):
                        took = True
                except Exception:
                    pass
            if took:
                forwarded += 1
            else:
                # Nobody could take it -- keep it on THIS session's queue.
                # `steer()` re-enqueues while busy (this method only ever
                # runs mid-turn, inside a tool dispatch).
                self.steer(text)
        return forwarded

    def _pop_all_steers(self) -> list:
        with self._steer_lock:
            texts, self._steer_queue = self._steer_queue, []
        return texts

    def _apply_pending_steers_events(self, turn_no: int):
        """Pop every queued steer (in arrival order) and apply each as a
        user-role message -- called ONLY from a safe point (never mid-
        stream/mid-dispatch): right after a model call was cut short for a
        steer, or right after the current tool dispatch finished ("tools
        allowed to finish", scope 0c). Returns True iff at least one STEER
        was applied, via the generator's return value (`yield from`) -- the
        caller must then `continue` its loop instead of ending the turn
        (a pending WRITE with no accompanying steer text -- an inline
        `!cmd` run mid-turn with no redirect message -- must never force
        that; the ongoing turn continues undisturbed, and the next model
        call simply sees the new log content via the usual full re-derive).

        H5c finding 14: pending `@mention`/`@path`/inline-`!cmd` log
        writes (`queue_log_write`, queued while busy from OUTSIDE this
        session's own worker thread) are applied FIRST, at this exact safe
        point -- see that method's own docstring for why this ordering is
        what keeps tool_result-before-text correct."""
        with self._steer_lock:
            writes, self._pending_worker_writes = self._pending_worker_writes, []
        for kind, payload in writes:
            if kind == "eyes_steer":  # 3.3.6.0 R6: the steer's image, the offer at this safe point when it is blind
                yield from self._apply_steer_images(turn_no, payload.get("images") or [])
            else:
                self._apply_log_write(kind, payload)
        texts = self._pop_all_steers()
        applied_any = False
        for i, text in enumerate(texts):
            # H5c finding 19: for an INTERACTIVE (Controller-driven) caller,
            # this is a SECOND `steer_queued` -- `Controller.submit` already
            # pushed one straight to the UI the instant the user submitted
            # (deliberately, for instant feedback -- see its own docstring),
            # so the TUI's own dispatch handler is what deduplicates the
            # resulting note (see `tui/dispatch.py`'s `_steering_notes_
            # pending` counter) rather than this method dropping the event
            # outright -- a bare `Session`/print-mode caller (headless.py's
            # stream-json reader, every test that drives `session.turn()`
            # directly with no Controller at all) has NO other path to ever
            # see `steer_queued`, and print mode's own documented contract
            # is "the same via --input-format stream-json ... Events:
            # steer_queued, steer_applied" -- removing this here would
            # silently drop it for both.
            yield events.steer_queued(text, turn=turn_no)
            # H5c finding 23: a steer becomes a user-role message exactly
            # like the FIRST message of a turn does (see `turn()`'s own
            # UserPromptSubmit handling above) -- it must run through the
            # SAME gate. Before this fix, typing while a turn ran was a
            # standing bypass of a user's own UserPromptSubmit hook (a
            # prompt filter/annotator that only ever fired for the first
            # message of a turn). `steer_applied` is still yielded on the
            # blocked branch (never `continue`d past) -- it's the TUI's
            # only signal that this queued steer finished processing (see
            # the dedup note above); only the LOG WRITE and `user_message`
            # are skipped.
            blocked_reason = None
            if self.hook_runner is not None and self.hook_runner.has_hooks("UserPromptSubmit"):
                payload = self.hook_runner.payload("UserPromptSubmit", prompt_id=f"prompt_{turn_no}_steer_{i}",
                                                     extra={"prompt": text})
                outcome = self._run_hook("UserPromptSubmit", payload, matched="", abort=self.abort)
                for msg in outcome.system_messages:
                    yield events.notification(msg)
                if outcome.blocked:
                    blocked_reason = outcome.block_reason or "blocked by a UserPromptSubmit hook"
                elif outcome.additional_context:
                    self.log.append_snapshot([{"type": "text", "text": outcome.additional_context}], kind="hook_context")
            if blocked_reason is not None:
                yield events.notification(f"Steer dropped: {blocked_reason}", level="error")
                yield events.steer_applied(text, turn=turn_no)
                continue
            _rmeta = _receipt_seams.take_steer(self, text)  # 3.3.11.0 R1: a steer's receipt is read here
            _receipt_seams.mark_read(self, _rmeta, turn_no, self.log.append_user([{"type": "text", "text": text}], kind="steer",
                                                                                **_receipt_seams.tag(_rmeta)))
            yield _receipt_seams.stamp(events.user_message(text, turn=turn_no), _rmeta)
            yield events.steer_applied(text, turn=turn_no)
            applied_any = True
        # 0c: this safe point just drained every pending steer -- the cut
        # event has nothing left to signal (unconditional: a forwarded-
        # into-children steer consumed the queue without this method ever
        # seeing a text, and the watcher re-arms the event if a NEW steer
        # arrives later in the turn).
        self._steer_cut_event.clear()
        return applied_any

    def _pump_turn(self, text: str, images, out) -> None:
        """Drive ONE turn to completion, pushing every Event straight to
        `out` (a queue's `.put`) as it arrives. The abort Event is cleared
        here, at the start of the turn, so an Esc that arrived while the
        session was idle never kills the NEXT prompt."""
        self.abort.clear()
        try:
            for event in self.turn(text, images=images):
                out(event)
        except BaseException as e:  # never let a worker thread die silently, the UI would just hang
            log.exception("turn failed")
            out(events.error(f"{type(e).__name__}: {e}", turn=self.turn_count))
            self._fire_stop_failure(self.turn_count, f"{type(e).__name__}: {e}")
            out(events.turn_done(turn=self.turn_count, reason="error"))
            return

    def _pump_compaction(self, instructions: Optional[str], out) -> None:
        """finding 11 (major, h4-h5-h3c review) / U5 must-do: drives a
        MANUAL `/compact` on the WORKER thread, same as `_pump_turn` does
        for an ordinary turn -- the old code ran `session._run_compaction`
        to completion synchronously ON THE TEXTUAL EVENT LOOP itself (via
        `Controller.run_slash`, documented as "UI thread, synchronous,
        cheap"), freezing the whole UI (no repaint, no Esc) for the entire
        summarisation call. `_run_compaction`'s own `compaction` events
        stream through `out` exactly like any turn event, so the TUI's new
        `compaction` handler (tui/dispatch.py) can render a live
        "Compacting..." indicator instead of the screen just hanging.

        H9 whole-tree review finding 17: `_busy` set/cleared around this
        exactly like `turn()` sets it around itself -- a manual `/compact`
        never set it at all before, so a live `@mention`/`!cmd` typed on
        the UI thread while this ran took `queue_log_write`'s "not busy"
        branch and wrote straight into `self.log`, racing this method's own
        concurrent compaction writes on the worker thread (verified: an
        `@notes.txt` snapshot landed in the log BEFORE the `compacted`
        marker, invisible to the model for that exact call)."""
        self.abort.clear()
        self._busy.set()
        try:
            for event in self._run_compaction(self.turn_count, trigger="manual", custom_instructions=instructions):
                out(event)
        except BaseException as e:  # never let a worker thread die silently, the UI would just hang
            log.exception("manual /compact failed")
            out(events.compaction(phase="failed", trigger="manual", reason=f"{type(e).__name__}: {e}"))
        finally:
            self._end_busy_period()

    def _pump_clear(self, out) -> None:
        """U5 must-do: `/clear` runs on the worker thread too, same
        reasoning as `_pump_compaction` -- `SessionStart`/`SessionEnd`
        hooks are arbitrary user scripts and must never block the UI
        thread. Emits a `status` (fresh idle state, new session_id) so the
        TUI immediately reflects the new log.

        H9 whole-tree review finding 17: `_busy` set/cleared around this
        too -- same race, same fix, see `_pump_compaction`'s own comment."""
        self.abort.clear()
        self._busy.set()
        try:
            self.clear()
            out(self.status_event(phase="idle"))
        except BaseException as e:  # never let a worker thread die silently, the UI would just hang
            log.exception("/clear failed")
            out(events.notification(f"/clear failed: {type(e).__name__}: {e}", level="error"))
        finally:
            self._end_busy_period()

    def _resubmit_leftover_steers(self, commands) -> None:
        """vibes/review.md finding 51: text typed while a manual `/compact`
        or `/clear` held the session busy is queued as a steer and stashed
        in `_leftover_steer_texts` by `_end_busy_period` -- only a turn's own
        tail used to resubmit it, so it sat there until some LATER turn ended
        (reordered behind newer input) or was lost on exit. Every command
        that can hold `_busy` now resubmits what it collected, in arrival
        order, as the next `user_input` on this same worker thread."""
        if self._leftover_steer_texts:
            leftover, self._leftover_steer_texts = self._leftover_steer_texts, []
            for leftover_text in leftover:  # 3.6.0.23 PV: its noted meta (a receipt, a slash line's `typed`) rides along
                commands.put(events.Command("user_input", {"text": leftover_text,
                                                           "meta": _receipt_seams.take_steer(self, leftover_text) or None}))

    def run(self, commands, out, *, mcp_status_fn=None) -> int:
        """The worker-thread command pump (D-Contract): consume `Command`s
        from `commands` (a `queue.Queue`) until a `None` sentinel arrives,
        pushing every `Event` the session produces to `out` (a callable --
        the Controller passes its event queue's `.put`). Returns when the
        session is done.

        `interrupt` and the reply kinds are ALSO reachable through the UI
        thread calling `abort.set()`/`resolve_permission()`/
        `resolve_question()` directly -- that is the ONLY way they can
        affect a turn already in flight, since this loop is parked inside
        that turn's generator while it runs (and inside the reply wait)."""
        self.mcp_status_fn = mcp_status_fn
        self._event_sink = out
        _bg_pickup.attach(self, commands)  # 3.4.1.3: background work that finishes while idle is picked up
        out(self.status_event(phase="idle"))
        while True:
            cmd = commands.get()
            if cmd is None:
                return 0
            if self._stopping.is_set():
                # review finding 2: `Controller.quit()` sets this (an
                # atomic flag, safe to check here) BEFORE queuing its own
                # `None` sentinel -- a `user_input` a user typed just
                # before quitting can otherwise sit AHEAD of that sentinel
                # in the queue and `_pump_turn`'s own `self.abort.clear()`
                # would silently undo the abort quit() just set, starting
                # a whole new turn (and its own child processes) during
                # shutdown. Once stopping, every queued command except the
                # sentinel itself is drained and ignored.
                continue
            kind = getattr(cmd, "kind", None)
            data = getattr(cmd, "data", None) or {}
            if kind == "user_input":
                self._turn_meta = data.get("meta")  # 3.3.11.0 R1: {via, by, receipt} (remote/receipt_seams.take_turn)
                _bg_pickup.human_turn(self)
                self._pump_turn(data.get("text", ""), data.get("images"), out)
                # finding 5: whatever `turn()`'s own `finally` drained as "never got applied" is resubmitted here,
                # on THIS worker thread, as the next `user_input` (a fresh turn): a steer that missed every
                # internal checkpoint is never lost, it becomes the next turn instead.
                self._resubmit_leftover_steers(commands)
            elif kind == "bg_pickup":  # 3.4.1.3: background work finished while idle (agent/bg_pickup.py)
                _bg_pickup.pump(self, out)
                self._resubmit_leftover_steers(commands)
            elif kind == "run_clear":
                self._pump_clear(out)
                self._resubmit_leftover_steers(commands)
            elif kind == "run_workflow":  # 3.6.0.6 P: Studio's Run it (crew/flow_run.py), between turns, no model asked
                from halo_harness.crew.flow_run import pump as _pump_flow
                _pump_flow(self, data, out)
                self._resubmit_leftover_steers(commands)
            elif kind == "run_resume":
                # /resume and Ctrl+P: the log switch runs HERE, between
                # turns, never under one (agent/session_switch.py)
                from halo_harness.agent.session_switch import pump_resume
                pump_resume(self, data, out)
                self._resubmit_leftover_steers(commands)
            elif kind == "run_rewind":  # 3.6.0.37 P12a: /rewind turn N takes the conversation back, between turns
                from halo_harness.agent.conversation_rewind import pump as _pump_rewind
                _pump_rewind(self, data, out)
                self._resubmit_leftover_steers(commands)
            elif kind == "run_compact":
                # finding 11 / U5: handled BETWEEN turns, same slot in this
                # loop as user_input -- Controller.run_compact (below) is
                # the only enqueuer and already refuses to queue this while
                # `self.busy` is True, so this branch never actually runs
                # concurrently with a turn; it's still safe either way
                # (this loop only ever does one Command at a time).
                self._pump_compaction(data.get("instructions"), out)
                self._resubmit_leftover_steers(commands)
            elif kind == "interrupt":
                self.abort.set()
            elif kind == "steer":
                # safety net only, mirrors "permission_reply"/"question_
                # reply" -- the UI/print-mode caller normally calls
                # Session.steer() directly (unblocks the running turn
                # immediately); this branch only ever fires for a "steer"
                # Command that arrived while NO turn was running, where
                # there is nothing to steer.
                self.steer(data.get("text", ""))
            elif kind == "set_mode":
                mode = data.get("mode")
                if mode:
                    self.permission_engine.mode = mode
                out(self.status_event())
            elif kind == "set_model":
                # Halo 3.3.5.0 R0: the switch step -- the line first, the fit, then the move
                from halo_harness.agent.model_switch import run_switch
                # 3.3.5.0 R0b: the card's `how` lines before the switch line, the main-model check after it
                from halo_harness.agent.model_card_switch import card_marker, check_marker
                _card, _card_ev = card_marker(self, data["model_ref"], data.get("model_profile"))
                _prev_raw = getattr(self.model_ref, "raw", None)
                if _card_ev is not None:
                    out(_card_ev)
                try:
                    for _ev in run_switch(self, data["model_ref"], data["model_profile"], data.get("creds"), why="/model"):
                        out(_ev)
                    _check_ev = check_marker(self, _card, _prev_raw)
                    if _check_ev is not None:
                        out(_check_ev)
                except Exception:
                    log.warning("the switch step failed; switching without it", exc_info=True)
                    if getattr(self.model_ref, "raw", None) != getattr(data["model_ref"], "raw", None):
                        self.set_model(data["model_ref"], data["model_profile"], data.get("creds"))
                if self.effort_change_note:
                    out(events.notification(self.effort_change_note, level="info"))
                out(self.status_event())
            elif kind == "permission_reply":
                # safety net only: the UI answers a pending request by
                # calling resolve_permission() directly (this branch is
                # unreachable while that wait is in flight).
                self.resolve_permission(data.get("id"), data.get("decision"))
            elif kind == "question_reply":
                self.resolve_question(data.get("id"), data.get("answer"))
            elif kind == "plan_reply":
                # safety net only, mirrors "permission_reply"/"question_
                # reply" just above -- Controller.answer_plan normally
                # calls resolve_plan() directly (this branch is unreachable
                # while that wait is in flight).
                self.resolve_plan(data)
            elif kind == "approval_reply":
                # Halo 2.0.2 round D (brief item 2): safety net only, same
                # shape as "permission_reply"/"question_reply" above --
                # Controller.answer_approval normally calls resolve_
                # approval() directly.
                self.resolve_approval(data.get("id"), data.get("decision"))
