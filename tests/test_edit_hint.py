"""tests.test_edit_hint -- H12 brief Part C: model_table.json's optional
per-model/per-family `edit_hint` string, and the Edit tool description it's
appended to for a session whose model family has one. Unit-level (a
synthetic model_table, never the real file, so this suite never depends on
which rows happen to be in it) plus one integration check through the real
`headless.build_session` (the one shared builder both `-p` and the TUI use)
proving the wire tool catalog is otherwise byte-identical.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once

ensure_scoped_state_dir_once()
ensure_default_provider_credentials()

REPO_DIR = Path(__file__).resolve().parent.parent
test, TESTS = new_registry()

_FAMILY_HINT = "Include at least three lines of surrounding context in old_string so the match is unique."


def _table() -> dict:
    return {
        "edit_hints": {"deepseek": _FAMILY_HINT, "kimi": _FAMILY_HINT, "glm": _FAMILY_HINT,
                       "qwen": _FAMILY_HINT, "minimax": _FAMILY_HINT},
        "openrouter": {
            "deepseek/special-row": {"edit_hint": "a per-model override"},
            "deepseek/silenced-row": {"edit_hint": ""},
        },
    }


@test
def test_family_default_applies_to_the_five_named_families(ctx: Ctx):
    from halo_harness.providers.profiles import edit_hint_for
    table = _table()
    for model_id in ("deepseek/deepseek-v4.1-flash", "moonshotai/kimi-k3", "z-ai/glm-5.3",
                      "qwen/qwen3-coder", "minimax/minimax-m2"):
        hint = edit_hint_for("openrouter", model_id, table)
        ctx.check(f"{model_id!r} gets the family hint, got {hint!r}", hint == _FAMILY_HINT)


@test
def test_claude_and_gpt_and_generic_get_no_hint(ctx: Ctx):
    from halo_harness.providers.profiles import edit_hint_for
    table = _table()
    for provider, model_id in (("anthropic", "claude-sonnet-5-5"), ("openrouter", "openai/gpt-5"),
                                ("openrouter", "some-vendor/some-model")):
        hint = edit_hint_for(provider, model_id, table)
        ctx.check(f"{model_id!r} gets no hint, got {hint!r}", hint is None)


@test
def test_per_model_row_override_wins_over_the_family_default(ctx: Ctx):
    from halo_harness.providers.profiles import edit_hint_for
    table = _table()
    hint = edit_hint_for("openrouter", "deepseek/special-row", table)
    ctx.check(f"the row's own edit_hint wins, got {hint!r}", hint == "a per-model override")


@test
def test_explicit_empty_row_override_silences_the_family_default(ctx: Ctx):
    from halo_harness.providers.profiles import edit_hint_for
    table = _table()
    hint = edit_hint_for("openrouter", "deepseek/silenced-row", table)
    ctx.check(f"an explicit '' row override silences the family default, got {hint!r}", hint is None)


@test
def test_no_model_table_at_all_degrades_to_no_hint(ctx: Ctx):
    from halo_harness.providers.profiles import edit_hint_for
    ctx.check("an empty table -> no hint, never a crash", edit_hint_for("openrouter", "deepseek/x", {}) is None)


@test
def test_headless_build_session_deepseek_edit_carries_the_line(ctx: Ctx):
    from halo_harness import headless
    home = Path(tempfile.mkdtemp(prefix="edit-hint-home-"))
    old_home = os.environ.get("BRIDGE_TEST_HOME")
    os.environ["BRIDGE_TEST_HOME"] = str(home)
    try:
        build = headless.build_session(cwd=REPO_DIR, model_ref_raw="or:deepseek/deepseek-v4.1-flash",
                                        bare=True, print_mode=True)
        edit_def = next(t for t in build.tool_registry.definitions() if t["name"] == "Edit")
        # "rather than guessing" is unique to the appended hint text -- the
        # BASE Edit description already contains the phrase "surrounding
        # context" on its own (its own "provide more context" bullet), so
        # that alone can't distinguish "hinted" from "not hinted".
        ctx.check(f"the real DeepSeek row's hint is present, got tail={edit_def['description'][-200:]!r}",
                  "rather than guessing" in edit_def["description"].lower())
    finally:
        if old_home is not None:
            os.environ["BRIDGE_TEST_HOME"] = old_home
        else:
            os.environ.pop("BRIDGE_TEST_HOME", None)


@test
def test_headless_build_session_ant_edit_has_no_line_and_wire_is_otherwise_identical(ctx: Ctx):
    """An `ant:` session's Edit description carries no hint, and every
    OTHER tool definition on the wire (name-sorted, exactly what a real
    request would send) is byte-identical to a DeepSeek session's -- this
    feature touches ONLY the Edit tool's own description string."""
    from halo_harness import headless
    home = Path(tempfile.mkdtemp(prefix="edit-hint-home-"))
    old_home = os.environ.get("BRIDGE_TEST_HOME")
    old_auth = os.environ.get("BRIDGE_TEST_CC_AUTH_STATUS")
    os.environ["BRIDGE_TEST_HOME"] = str(home)
    os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = json.dumps({"loggedIn": False})
    try:
        ds = headless.build_session(cwd=REPO_DIR, model_ref_raw="or:deepseek/deepseek-v4.1-flash",
                                     bare=True, print_mode=True)
        ant = headless.build_session(cwd=REPO_DIR, model_ref_raw="ant:sonnet", bare=True, print_mode=True)

        for label, build in (("ant:sonnet", ant),):
            edit_def = next(t for t in build.tool_registry.definitions() if t["name"] == "Edit")
            ctx.check(f"{label}'s Edit carries no per-family hint, got tail={edit_def['description'][-120:]!r}",
                      "rather than guessing" not in edit_def["description"].lower())

        ds_defs = {t["name"]: t for t in ds.tool_registry.definitions()}
        for label, build in (("ant:sonnet", ant),):
            other_defs = {t["name"]: t for t in build.tool_registry.definitions()}
            diffs = [name for name in ds_defs if name != "Edit"
                     and json.dumps(ds_defs[name], sort_keys=True) != json.dumps(other_defs.get(name), sort_keys=True)]
            ctx.check(f"every non-Edit tool definition matches {label} byte-for-byte, diffs={diffs}", not diffs)
    finally:
        if old_home is not None:
            os.environ["BRIDGE_TEST_HOME"] = old_home
        else:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        if old_auth is not None:
            os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = old_auth
        else:
            os.environ.pop("BRIDGE_TEST_CC_AUTH_STATUS", None)


@test
def test_real_multiple_matches_error_is_reinforced_with_the_family_hint(ctx: Ctx):
    """W3b model quality: the SAME per-family hint the Edit tool description
    already carries once, up front, is ALSO appended to the actual failing
    "Found multiple matches" result -- reinforced right when it matters,
    not just read once at session start. Driven as a real in-process
    Session._dispatch_tools call (no upstream needed) against a REAL file
    on disk so Edit's own ambiguous-match logic genuinely fires, exactly
    like test_loop_tools.py's own loop-breaker unit test does for its
    reminder text."""
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.providers.stream import ProviderCreds

    fh = Path(tempfile.mkdtemp(prefix="edit-hint-repair-"))
    (fh / ".claude").mkdir(parents=True, exist_ok=True)
    old_home = os.environ.get("BRIDGE_TEST_HOME")
    os.environ["BRIDGE_TEST_HOME"] = str(fh)
    try:
        target = fh / "ambiguous.txt"
        target.write_text("line one\nmarker\nline two\nmarker\nline three\n", encoding="utf-8")
        session_ctx = SessionContext(cwd=fh, model_label="deepseek/deepseek-v4.1-flash")
        model_ref = parse_model_ref("or:deepseek/deepseek-v4.1-flash")
        session = Session(
            cwd=fh, model_ref=model_ref, model_profile=ModelProfile(),
            creds=ProviderCreds(base_url="http://x", api_key="k"),
            state_dir=Path(tempfile.mkdtemp(prefix="edit-hint-repair-state-")),
            model_label="deepseek/deepseek-v4.1-flash", session_context=session_ctx,
        )
        read_use = {"type": "tool_use", "id": "call_read", "name": "Read", "input": {"file_path": str(target)}}
        list(session._dispatch_tools(1, [read_use]))  # Edit refuses an unread file -- read it for real first
        tool_use = {"type": "tool_use", "id": "call_ambiguous", "name": "Edit",
                    "input": {"file_path": str(target), "old_string": "marker", "new_string": "changed"}}
        events_seen = list(session._dispatch_tools(1, [tool_use]))
        result_events = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("exactly one tool_result", len(result_events) == 1)
        # `summary` is capped at 200 chars for the pager/card header (see
        # agent/loop.py's own "review finding 15" comment) -- a long
        # Windows temp path can already eat most of that budget before the
        # appended hint, so this checks `content` (the fuller text) instead.
        content = result_events[0].data.get("content") or ""
        ctx.check(f"the real ambiguous-match error fired, got {content!r}", "Found multiple matches" in content)
        ctx.check(f"the family hint is reinforced in the SAME result, got {content!r}",
                  "rather than guessing" in content.lower())
    finally:
        if old_home is not None:
            os.environ["BRIDGE_TEST_HOME"] = old_home
        else:
            os.environ.pop("BRIDGE_TEST_HOME", None)


@test
def test_real_multiple_matches_error_not_reinforced_for_claude(ctx: Ctx):
    """Claude/GPT have no family hint configured at all -- the SAME
    ambiguous-match error must come back UNCHANGED (no "[hint: ...]"
    appended) for them."""
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.providers.stream import ProviderCreds

    fh = Path(tempfile.mkdtemp(prefix="edit-hint-repair-claude-"))
    old_home = os.environ.get("BRIDGE_TEST_HOME")
    old_auth = os.environ.get("BRIDGE_TEST_CC_AUTH_STATUS")
    os.environ["BRIDGE_TEST_HOME"] = str(fh)
    os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = json.dumps({"loggedIn": False})
    try:
        target = fh / "ambiguous.txt"
        target.write_text("line one\nmarker\nline two\nmarker\nline three\n", encoding="utf-8")
        session_ctx = SessionContext(cwd=fh, model_label="sonnet")
        model_ref = parse_model_ref("ant:sonnet")
        session = Session(
            cwd=fh, model_ref=model_ref, model_profile=ModelProfile(),
            creds=ProviderCreds(base_url="http://x", api_key="k"),
            state_dir=Path(tempfile.mkdtemp(prefix="edit-hint-repair-claude-state-")),
            model_label="sonnet", session_context=session_ctx,
        )
        read_use = {"type": "tool_use", "id": "call_read", "name": "Read", "input": {"file_path": str(target)}}
        list(session._dispatch_tools(1, [read_use]))  # Edit refuses an unread file -- read it for real first
        tool_use = {"type": "tool_use", "id": "call_ambiguous", "name": "Edit",
                    "input": {"file_path": str(target), "old_string": "marker", "new_string": "changed"}}
        events_seen = list(session._dispatch_tools(1, [tool_use]))
        result_events = [e for e in events_seen if e.kind == "tool_result"]
        content = result_events[0].data.get("content") or ""
        ctx.check(f"the real ambiguous-match error fired, got {content!r}", "Found multiple matches" in content)
        ctx.check(f"no family hint reinforcement for ant:sonnet, got {content!r}", "[hint:" not in content)
    finally:
        if old_home is not None:
            os.environ["BRIDGE_TEST_HOME"] = old_home
        else:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        if old_auth is not None:
            os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = old_auth
        else:
            os.environ.pop("BRIDGE_TEST_CC_AUTH_STATUS", None)


class _HookRecorder:
    """Records each hook payload; blocks a PostToolUse of a Read of `block_name` (a hook that turns a success into
    an error, with a reason that holds "not found")."""

    def __init__(self, block_name: str):
        self.calls: list = []
        self.block_name = block_name

    def has_hooks(self, event: str) -> bool:
        return event in ("PostToolUse", "PostToolUseFailure")

    def payload(self, event: str, *, extra=None, **kw):
        return {"hook_event_name": event, **kw, **(extra or {})}

    def run(self, event: str, payload, matched: str = "", **kw):
        from halo_harness.hooks import HookOutcome
        self.calls.append({"event": event, "payload": payload})
        out = HookOutcome()
        if event == "PostToolUse" and str((payload.get("tool_input") or {}).get("file_path", "")).endswith(self.block_name):
            out.blocked, out.block_reason = True, "that file is not found in the allowlist"
        return out

    def run_session_end(self, reason: str) -> None:
        pass


@test
def test_p13_the_model_is_told_a_failed_calls_class(ctx: Ctx):
    """3.6.0.37 P13: Halo classed a tool's failure (multiple matches, not found, ...) but wrote the class only to the
    log. Now the result the model reads and the log stores starts with `[error class: <class>]`, for the five classes
    a tool's own text yields; the terminal's card and the Feed (the event, and the Feed's backlog read from the log),
    stream-json and a PostToolUseFailure hook get the tool's words unchanged. Never on a success, never on a call Halo
    rejected (a bad shape), never on a result a hook turned into an error."""
    import io
    from halo_harness import events as ev
    from halo_harness.agent.agent_transcript import entries_from_nodes, entry_from_event
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.derive import derive_request
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.output import StreamJsonSink
    from halo_harness.providers.stream import ProviderCreds

    fh = Path(tempfile.mkdtemp(prefix="error-class-told-"))
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_TEST_CC_AUTH_STATUS")}
    os.environ["BRIDGE_TEST_HOME"] = str(fh)
    os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = json.dumps({"loggedIn": False})
    try:
        target, blocked = fh / "ambiguous.txt", fh / "blocked.txt"
        target.write_text("line one\nmarker\nline two\nmarker\nline three\n", encoding="utf-8")
        blocked.write_text("x\n", encoding="utf-8")
        hooks = _HookRecorder("blocked.txt")
        session = Session(cwd=fh, model_ref=parse_model_ref("ant:sonnet"), model_profile=ModelProfile(),
                          creds=ProviderCreds(base_url="http://x", api_key="k"),
                          state_dir=Path(tempfile.mkdtemp(prefix="error-class-told-state-")), model_label="sonnet",
                          session_context=SessionContext(cwd=fh, model_label="sonnet"), hook_runner=hooks)
        calls = [("call_read", "Read", {"file_path": str(target)}),
                 ("call_edit", "Edit", {"file_path": str(target), "old_string": "marker", "new_string": "changed"}),
                 ("call_missing", "Read", {"file_path": str(fh / "missing.txt")}),
                 ("call_shape", "Edit", {"file_path": str(target)}),
                 ("call_hooked", "Read", {"file_path": str(blocked)})]
        seen = []
        for cid, name, inp in calls:
            seen += list(session._dispatch_tools(1, [{"type": "tool_use", "id": cid, "name": name, "input": inp}]))
        logged = {n["tool_use_id"]: n for n in session.log.nodes() if n.get("type") == "tool_result"}
        evs = {e.data.get("id"): e for e in seen if e.kind == "tool_result"}
        edit_log, edit_ev = logged["call_edit"], evs["call_edit"]
        line = "[error class: multiple_matches]\n"
        ctx.check(f"the logged failed Edit starts with the line, got {str(edit_log['content'])[:80]!r}",
                  isinstance(edit_log["content"], str) and edit_log["content"].startswith(line)
                  and "Found multiple matches" in edit_log["content"] and edit_log.get("error_class") == "multiple_matches")
        ev_content = edit_ev.data.get("content") or ""
        ctx.check(f"the event (the terminal's card, the Feed) carries the tool's words unchanged, got {ev_content[:80]!r}",
                  edit_log["content"] == line + ev_content and edit_ev.data.get("summary") == ev_content[:200])
        _s, messages, _t = derive_request(session.log, tools=None)
        sent = [b for m in messages for b in (m.get("content") or [])
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") == "call_edit"]
        ctx.check("what the model reads starts with the line", bool(sent) and str(sent[0].get("content")).startswith(line))
        missing = logged["call_missing"]
        ctx.check(f"a Read of a missing file: not_found, got {str(missing['content'])[:60]!r}",
                  str(missing["content"]).startswith("[error class: not_found]\n"))
        ctx.check("a success has no line", not str(logged["call_read"]["content"]).startswith("[error class"))
        shape_node = logged["call_shape"]
        ctx.check(f"a call Halo rejected (a bad shape) keeps its words, got {str(shape_node['content'])[:60]!r}",
                  shape_node.get("is_error") and not str(shape_node["content"]).startswith("[error class"))
        hooked = logged["call_hooked"]
        ctx.check(f"a result a hook turned into an error is not told a class, got {str(hooked['content'])[:60]!r}",
                  hooked.get("is_error") and "[PostToolUse hook:" in str(hooked["content"])
                  and not str(hooked["content"]).startswith("[error class"))
        failure = [c["payload"] for c in hooks.calls if c["event"] == "PostToolUseFailure"
                   and c["payload"].get("tool_use_id") == "call_edit"]
        ctx.check("the PostToolUseFailure hook is given the tool's words without the line",
                  bool(failure) and "Found multiple matches" in json.dumps(failure[0])
                  and "error class" not in json.dumps(failure[0]))
        backlog = [e for e in entries_from_nodes(session.log.nodes()) if e.get("id") == "call_edit"]
        live = entry_from_event(edit_ev)
        ctx.check(f"the Feed's backlog (read from the log) is the live entry's text, got {backlog and backlog[0]['text'][:60]!r}",
                  bool(backlog) and backlog[0]["text"] == live["text"] and not live["text"].startswith("[error class"))
        out = io.StringIO()
        sink = StreamJsonSink(session_id="s", cwd=str(fh), model="m", permission_mode="auto", stream=out)
        sink.consume(iter([ev.message_start(turn=1), edit_ev, ev.turn_done(turn=1, reason="end_turn")]), finish=False)
        ctx.check("stream-json carries the tool's words without the line",
                  "Found multiple matches" in out.getvalue() and "error class" not in out.getvalue())
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_p13_a_failed_hand_back_is_told_no_class(ctx: Ctx):
    """3.6.0.37 join review (P13 x P5): a helper that ended in error hands back its own words and Halo's record line
    (the files it wrote, the commands it ran). The class was read from that whole text, so a file named timeout.py
    made the first line main reads `[error class: timeout]`. A hand-back (Agent, Task) is told no class: how the
    helper ended is said by its own lines. Every other tool is told as before; the class on the log node stays."""
    from halo_harness.agent.error_class_line import told, told_for
    from halo_harness.agent.loop import _classify_tool_error_text
    from halo_harness.agent.subagent import _wrap_task_result
    from halo_harness.outcomes import handback_line
    record = handback_line.line({"transcript": "x.jsonl", "written": ["src/net/timeout.py"], "diff": {"added": 12, "removed": 3},
                                 "tests": [{"command": "python -m pytest -q tests/test_timeout.py", "exit": 1}]})
    back = _wrap_task_result("I stopped at the turn limit before finishing.", "abc123", record=record)
    cls = _classify_tool_error_text("Agent", back)
    ctx.check(f"the text of this hand-back is classed timeout from a file's name (the stored class, as before), got {cls!r}",
              cls == "timeout")
    for tool in ("Agent", "Task"):
        ctx.check(f"a failed {tool} result is told no class", told_for(tool, back, cls) == back)
    ctx.check("a failed Bash result is told its class as before", told_for("Bash", "x timed out", "timeout") == told("x timed out", "timeout")
              and told_for("Bash", "x timed out", "timeout").startswith("[error class: timeout]\n"))
    blocks = [{"type": "text", "text": "Found multiple matches"}]
    ctx.check("and so is a result made of blocks", told_for("Edit", blocks, "multiple_matches") == told(blocks, "multiple_matches"))
    src = (Path(__file__).resolve().parent.parent / "halo_harness" / "agent" / "loop.py").read_text(encoding="utf-8")
    ctx.check("the loop tells the class through told_for, with the tool's name",
              "_error_class_line.told_for(name, content_for_log, error_class)" in src
              and "_error_class_line.told(" not in src)


@test
def test_p13_the_tasks_viewer_and_the_evidence_tail_show_the_tools_words(ctx: Ctx):
    """3.6.0.37 P13-a (review F3): only the model and the log get the class line. The `/tasks` transcript viewer (one
    row a result: its first line) and the evidence's text of a call (a command's tail) read the stored node: they show
    the tool's own words, as the Feed's backlog does."""
    from halo_harness.agent.error_class_line import told
    from halo_harness.outcomes.evidence import tail_of
    from halo_harness.outcomes.transcript import calls
    from halo_harness.tui.dialogs.tasks import render_log_lines
    words = "Found multiple matches of old_string (2); add context or set replace_all."
    node = {"type": "tool_result", "tool": "Edit", "tool_use_id": "c1", "is_error": True,
            "error_class": "multiple_matches", "content": told(words, "multiple_matches")}
    ctx.check(f"the viewer's row shows the tool's first line, got {render_log_lines(node)!r}",
              render_log_lines(node) == [f"  <- Edit [error] {words}"])
    blocks = dict(node, content=told([{"type": "text", "text": words}], "multiple_matches"))
    ctx.check(f"the same for a result made of blocks, got {render_log_lines(blocks)!r}",
              render_log_lines(blocks) == [f"  <- Edit [error] {words}"])
    ok = {"type": "tool_result", "tool": "Read", "is_error": False, "content": "[error class: timeout]\nx"}
    ctx.check("a success's text is shown as stored", render_log_lines(ok) == ["  <- Read [ok] [error class: timeout]"])
    out = "collected 3 items\nnot found: fixture db\n[command timed out after 120s]"
    nodes = [{"type": "assistant", "content": [{"type": "tool_use", "id": "b1", "name": "Bash",
                                                "input": {"command": "pytest -q"}}]},
             {"type": "tool_result", "tool": "Bash", "tool_use_id": "b1", "is_error": True, "error_class": "timeout",
              "content": told(out, "timeout")}]
    got = calls(nodes)
    text = got[0][0]["text"] if got and got[0] else None
    ctx.check(f"the evidence's text of the call is the tool's words, got {text!r}", text == out)
    ctx.check("the tail shows no class line", "error class" not in tail_of(text))


@test
def test_p13_halos_own_timeout_words_are_classed_before_not_found(ctx: Ctx):
    """3.6.0.37 P13-c: a command that ran out of time and whose output holds "not found" was classed not_found (the
    class is now told to the model); Halo's own timeout words are tested first. The told classes and the line are
    the ruled ones."""
    from halo_harness.agent import error_class_line as ecl
    from halo_harness.agent.loop import _classify_tool_error_text as classify
    ctx.check("a timed-out command whose output says 'not found' is a timeout",
              classify("Bash", "bash: foo: command not found\n[command timed out after 1000ms and was killed]") == "timeout")
    ctx.check("the read-only pool's timeout", classify("Grep", "Tool call timed out after 60s waiting in the "
                                                       "read-only pool.") == "timeout")
    ctx.check("an MCP call that timed out", classify("mcp__s__t", "MCP tool 'mcp__s__t' call failed: TimeoutError: "
                                                     "timed out after 30.0s") == "timeout")
    ctx.check("a plain not-found stays not_found", classify("Read", "File not found: x") == "not_found")
    ctx.check("the five told classes", ecl.TOLD_ERROR_CLASSES == ("read_before_edit", "multiple_matches", "not_found",
                                                                    "timeout", "mcp_error"))
    ctx.check("the line", ecl.told("boom", "timeout") == "[error class: timeout]\nboom")
    ctx.check("blocks: a text block first", ecl.told([{"type": "image"}], "mcp_error")
              == [{"type": "text", "text": "[error class: mcp_error]"}, {"type": "image"}])
    ctx.check("other and the rejected classes are not told",
              all(ecl.told("boom", c) == "boom" for c in ("other", "schema_invalid", "loop_breaker", "denied_by_rule",
                                                          "interrupted", None)))
    ctx.check("untold takes back exactly the line", ecl.untold("[error class: timeout]\nboom", "timeout") == "boom"
              and ecl.untold("[error class: timeout]\nboom", "not_found") == "[error class: timeout]\nboom")


def _bash_result(command: str, *, esc_on: str = "") -> dict:
    """The logged tool_result of a real Bash run through the real dispatch (a scratch home, no prompt). With `esc_on`,
    the person presses Esc (the session's abort) the moment the command has printed that text."""
    import dataclasses
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    fh = Path(os.path.realpath(tempfile.mkdtemp(prefix="error-class-bash-")))
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_TEST_CC_AUTH_STATUS")}
    os.environ["BRIDGE_TEST_HOME"], os.environ["BRIDGE_TEST_CC_AUTH_STATUS"] = str(fh), json.dumps({"loggedIn": False})
    try:
        s = Session(cwd=fh, model_ref=parse_model_ref("ant:sonnet"), model_profile=ModelProfile(),
                    creds=ProviderCreds(base_url="http://x", api_key="k"), state_dir=fh / "state", model_label="sonnet",
                    session_context=SessionContext(cwd=fh, model_label="sonnet"),
                    permission_engine=PermissionEngine(mode="bypassPermissions", cwd=fh))
        bash = s.tool_registry.get("Bash")
        real = bash.run

        def _run(inp, c):
            def _seen(chunk, _cb=c.progress_cb):
                if _cb is not None:
                    _cb(chunk)
                if esc_on and esc_on in chunk:
                    s.abort.set()
            return real(inp, dataclasses.replace(c, progress_cb=_seen))
        bash.run = _run
        try:
            list(s._dispatch_tools(1, [{"type": "tool_use", "id": "call_bash", "name": "Bash",
                                        "input": {"command": command, "timeout": 120000}}]))
        finally:
            bash.__dict__.pop("run", None)
        return [n for n in s.log.nodes() if n.get("type") == "tool_result"][-1]
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@test
def test_p13_a_command_the_person_stopped_is_not_told_a_class(ctx: Ctx):
    """3.6.0.37 P13-b (the review's F1): Esc during a Bash whose output says "timeout" ended as `<output>\\n[command
    aborted]`, an error, and the model was told `[error class: timeout]` for a command the person stopped. An
    interrupt is never told a class; the stored error_class (telemetry) is as before."""
    node = _bash_result("echo 'curl: (28) Connection timeout'; sleep 30", esc_on="Connection timeout")
    content = str(node.get("content"))
    ctx.check(f"the command was stopped by the abort, got {content[-60:]!r}",
              node.get("is_error") and content.rstrip().endswith("[command aborted]"))
    ctx.check(f"no class is told on an interrupt, got {content[:60]!r}", not content.startswith("[error class"))


@test
def test_p13_a_command_that_says_not_found_is_told_no_class(ctx: Ctx):
    """3.6.0.37 P13: the class comes from the tool's text, and "not found" anywhere in it reads not_found. A Bash
    command's own output is never told that: a non-zero exit is not an error result (`[exit code N]`, no class), a
    command that ran out of time is a timeout (P13-c), one the person stopped is told nothing (above). Pinned so the
    choice is not an accident."""
    node = _bash_result("echo 'frobnicate: command not found'; exit 127")
    content = str(node.get("content"))
    ctx.check(f"a non-zero exit is not an error and is told no class, got {content[:80]!r}",
              not node.get("is_error") and node.get("error_class") is None and not content.startswith("[error class")
              and content.startswith("frobnicate: command not found") and content.rstrip().endswith("[exit code 127]"))
    node = _bash_result("echo 'frobnicate: command not found'; sleep 30", esc_on="not found")
    content = str(node.get("content"))
    ctx.check(f"stopped by the person: no class, got {content[:80]!r}",
              node.get("is_error") and not content.startswith("[error class"))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
