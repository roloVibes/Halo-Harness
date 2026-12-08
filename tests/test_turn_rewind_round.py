"""tests.test_turn_rewind_round -- Halo 2.0.6 round 6: turn checkpoints,
the file-state `/rewind turn <N>`.

The v2.0.4 model review's item 5: "snapshot the changed files at each
turn boundary (stash-style or a file history) so one key rolls back a
turn's edits after a bad agent run." The git-shadow store already
snapshots per STEP; this round groups those steps by the TURN their
tool_result event carried, so `/rewind turn <N>` restores the tree to
the START of that turn -- the last step of the previous turn, or the
session's own start (every created file deleted, nothing restored)
when there is no previous one.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()


def _store(tmp: Path):
    from halo_harness.shadow import ShadowStore
    return ShadowStore(tmp / "shadow")


def _work(tmp: Path, name: str, content: str) -> Path:
    p = tmp / name
    p.write_text(content, encoding="utf-8")
    return p


@test
def test_checkpoints_group_steps_by_turn(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp(prefix="tc-group-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "v1")
    b = _work(tmp, "b.txt", "v1")
    c = _work(tmp, "c.txt", "v1")
    # turn 1: two steps; turn 2: one step; then an untagged (old-log) step
    store.record_step({str(a): "v2"}, label="Edit(a)", turn=1)
    store.record_step({str(b): "v2"}, label="Write(b)", turn=1, created=[str(b)])
    store.record_step({str(c): "v2"}, label="Edit(c)", turn=2, created=[str(c)])
    store.record_step({str(a): "v3"}, label="Edit(a-legacy)")
    cps = store.turn_checkpoints()
    ctx.check(f"two turn checkpoints (the legacy step never groups), got {[c['turn'] for c in cps]}",
              [c["turn"] for c in cps] == [1, 2])
    cp1, cp2 = cps
    ctx.check(f"turn 1 has no rewind_to (session start), got {cp1['rewind_to']!r}",
              cp1["rewind_to"] is None)
    ctx.check(f"turn 1 counts its steps/files, got {cp1['steps']}/{len(cp1['files'])}",
              (cp1["steps"], len(cp1["files"])) == (2, 2))
    ctx.check(f"turn 2 rewinds to turn 1's LAST step, got {cp2['rewind_to']!r}",
              cp2["rewind_to"] is not None)
    if cp2["rewind_to"]:
        last_t1 = next(s for s in store.steps if s.get("turn") == 1 and s["label"] == "Write(b)")
        ctx.check("and that step id is the real one", cp2["rewind_to"] == last_t1["id"])


@test
def test_rewind_to_turn_start_restores_previous_state(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp(prefix="tc-restore-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "v1")
    new_file = tmp / "made-in-t2.txt"
    # turn 1 edits a.txt to v2 (recorded); turn 2 edits it to v3 AND creates a file
    store.record_step({str(a): "v2"}, label="Edit(a) t1", turn=1)
    store.record_step({str(a): "v3"}, label="Edit(a) t2", turn=2)
    new_file.write_text("born in turn 2", encoding="utf-8")
    store.record_step({str(new_file): "born in turn 2"}, label="Write(new) t2", turn=2,
                       created=[str(new_file)])
    result = store.rewind_to_turn_start(2)
    ctx.check("the rewind produced a result", result is not None)
    ctx.check(f"a.txt is back to END-of-turn-1 content (v2), got {a.read_text(encoding='utf-8')!r}",
              a.read_text(encoding="utf-8") == "v2")
    ctx.check(f"the file CREATED in turn 2 is deleted, exists={new_file.exists()}",
              not new_file.exists())
    ctx.check(f"the result names the deleted file, got {result.get('deleted')}",
              str(new_file) in (result.get("deleted") or []))


def _edit(store, path: Path, new: str, *, label: str, turn=None):
    """One Write/Edit step in the order a session makes it: the loop reads the file's bytes BEFORE the call
    (`read_before`), the tool writes the real disk, the recorder records the AFTER content with that before."""
    from halo_harness.shadow import read_before
    before = read_before(path)
    path.write_text(new, encoding="utf-8")
    return store.record_step({str(path): new}, label=label, turn=turn, before={str(path): before})


@test
def test_rewind_first_turn_is_the_session_start(ctx: Ctx):
    """3.6.0.37 P1, rewritten to the truth: the disk really changes (it never did here before, so the check passed
    while nothing was restored). Rewinding the first turn puts back what a.txt held before its first edit."""
    tmp = Path(tempfile.mkdtemp(prefix="tc-start-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "v1")           # pre-session content v1
    born = tmp / "born.txt"
    # turn 1 is the FIRST with steps: rewinding it = the session's start
    _edit(store, a, "v2", label="Edit(a) t1", turn=1)
    ctx.check("the edit really changed the disk", a.read_text(encoding="utf-8") == "v2")
    _edit(store, born, "born in turn 1", label="Write(born) t1", turn=1)
    result = store.rewind_to_turn_start(1)
    ctx.check("the session-start rewind produced a result", result is not None)
    ctx.check(f"a.txt is back to its PRE-SESSION content v1, got {a.read_text(encoding='utf-8')!r}",
              a.read_text(encoding="utf-8") == "v1")
    ctx.check(f"the turn-1 created file is deleted, exists={born.exists()}", not born.exists())
    ctx.check(f"the pseudo-step is named for the turn, got {(result or {}).get('step', {}).get('label')!r}",
              (result or {}).get("step", {}).get("label") == "start of turn 1")


@test
def test_undo_of_the_only_step_puts_back_the_content_before_it(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp(prefix="tc-undo1-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "v1")
    _edit(store, a, "v2", label="Edit(a)", turn=1)
    result = store.undo()
    ctx.check("undo of the first step does something", result is not None)
    ctx.check(f"a.txt is v1 again, got {a.read_text(encoding='utf-8')!r}", a.read_text(encoding="utf-8") == "v1")
    ctx.check("nothing more to undo", store.undo() is None)
    redone = store.redo()
    ctx.check(f"redo puts the edit back, got {a.read_text(encoding='utf-8')!r}",
              redone is not None and a.read_text(encoding="utf-8") == "v2")


@test
def test_a_file_first_edited_in_a_later_turn_goes_back_to_its_content_before(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp(prefix="tc-later-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "a1")
    b = _work(tmp, "b.txt", "b1")
    _edit(store, a, "a2", label="Edit(a) t1", turn=1)
    _edit(store, b, "b2", label="Edit(b) t2", turn=2)
    store.rewind_to_turn_start(2)
    ctx.check(f"b.txt (first edited in turn 2) is back to b1, got {b.read_text(encoding='utf-8')!r}",
              b.read_text(encoding="utf-8") == "b1")
    ctx.check(f"a.txt keeps turn 1's edit, got {a.read_text(encoding='utf-8')!r}",
              a.read_text(encoding="utf-8") == "a2")
    store.redo()
    ctx.check("redo puts turn 2's edit back", b.read_text(encoding="utf-8") == "b2")
    # rewind to a STEP: the tree after step 1, and a file first touched later back to its content before
    store.rewind_to(store.steps[0]["id"])
    ctx.check(f"rewind to step 1 puts b.txt back to b1, got {b.read_text(encoding='utf-8')!r}",
              b.read_text(encoding="utf-8") == "b1")


@test
def test_a_change_made_outside_halo_between_edits_is_the_before(ctx: Ctx):
    """The before differs from what the shadow holds (the person edited the file between two of Halo's edits):
    undoing Halo's second edit puts back the person's text, not Halo's first."""
    tmp = Path(tempfile.mkdtemp(prefix="tc-outside-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "v1")
    _edit(store, a, "v2", label="Edit(a) 1", turn=1)
    a.write_text("his own edit", encoding="utf-8")
    step = _edit(store, a, "v3", label="Edit(a) 2", turn=2)
    ctx.check(f"the step names its before commit, got keys {sorted(step)}", bool(step.get("before")))
    store.rewind_to_turn_start(2)
    ctx.check(f"a.txt is his own edit again, got {a.read_text(encoding='utf-8')!r}",
              a.read_text(encoding="utf-8") == "his own edit")


@test
def test_a_file_over_the_cap_has_no_before_and_the_card_says_so(ctx: Ctx):
    import halo_harness.shadow as shadow
    tmp = Path(tempfile.mkdtemp(prefix="tc-cap-"))
    store = _store(tmp)
    big = _work(tmp, "big.bin", "0123456789")
    small = _work(tmp, "small.txt", "s1")
    ctx.check(f"the cap is a named constant of 10 MB, got {shadow.SHADOW_BEFORE_MAX_BYTES}",
              shadow.SHADOW_BEFORE_MAX_BYTES == 10 * 1024 * 1024)
    old = shadow.SHADOW_BEFORE_MAX_BYTES
    shadow.SHADOW_BEFORE_MAX_BYTES = 5
    try:
        ctx.check("a file over the cap reads as not kept", shadow.read_before(big) is shadow.NOT_KEPT)
        _edit(store, big, "changed!!!", label="Edit(big)", turn=1)
    finally:
        shadow.SHADOW_BEFORE_MAX_BYTES = old
    _edit(store, small, "s2", label="Edit(small)", turn=2)
    ctx.check(f"a rewind to turn 1's start names the file not kept, got {store.not_kept_for('turn-1-start')}",
              store.not_kept_for("turn-1-start") == [str(big)])
    ctx.check("a rewind that does not need it names nothing", store.not_kept_for("turn-2-start") == [])
    store.rewind_to_turn_start(1)
    ctx.check("the file over the cap is left as it is", big.read_text(encoding="utf-8") == "changed!!!")
    ctx.check("the small file is put back", small.read_text(encoding="utf-8") == "s1")
    from halo_harness.tui.widgets.cards import RewindCard
    card = RewindCard(step={"id": "turn-1-start", "label": "start of turn 1", "files": [str(big)],
                            "not_kept": [str(big)]}, verb="rewind", on_decide=lambda _c: None)
    text = card._text()
    ctx.check(f"the card says it in one line, got {text!r}", f"  not kept (over 10 MB): {big}" in text)


@test
def test_an_index_written_now_loads_and_restores_in_the_tag_v3_6_0_36(ctx: Ctx):
    """The rollback rule: the tag's own `ShadowStore` (its file, kept beside this test as a copy when the tree has
    the tag; skipped otherwise) loads an index with the new `before` key and every step still restores there."""
    import subprocess
    root = Path(__file__).resolve().parent.parent
    old = subprocess.run(["git", "-C", str(root), "show", "v3.6.0.36:halo_harness/shadow.py"],
                         capture_output=True, text=True, encoding="utf-8")
    if old.returncode != 0:
        ctx.check("the tag is not in this checkout: not checked", True)
        return
    import importlib.util
    mod_dir = Path(tempfile.mkdtemp(prefix="tc-tag-"))
    (mod_dir / "shadow_tag.py").write_text(old.stdout, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("shadow_tag_v36", mod_dir / "shadow_tag.py")
    tag = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tag)
    tmp = Path(tempfile.mkdtemp(prefix="tc-roll-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "a1")
    s1 = _edit(store, a, "a2", label="Edit(a) 1", turn=1)
    s2 = _edit(store, a, "a3", label="Edit(a) 2", turn=2)
    ctx.check("the new key is on the line", "before" in s1)
    old_store = tag.ShadowStore(tmp / "shadow")
    ctx.check(f"the tag loads both steps, got {len(old_store.steps)}", len(old_store.steps) == 2)
    old_store.rewind_to(s1["id"])
    ctx.check("the tag restores step 1", a.read_text(encoding="utf-8") == "a2")
    old_store.rewind_to(s2["id"])
    ctx.check("the tag restores step 2", a.read_text(encoding="utf-8") == "a3")
    ctx.check(f"the tag's turn checkpoints still group, got {[c['turn'] for c in old_store.turn_checkpoints()]}",
              [c["turn"] for c in old_store.turn_checkpoints()] == [1, 2])


@test
def test_unknown_turn_and_empty_store(ctx: Ctx):
    tmp = Path(tempfile.mkdtemp(prefix="tc-none-"))
    store = _store(tmp)
    ctx.check("an empty store has no checkpoints", store.turn_checkpoints() == [])
    ctx.check("rewinding any turn on an empty store is None", store.rewind_to_turn_start(1) is None)
    a = _work(tmp, "a.txt", "v1")
    store.record_step({str(a): "v2"}, label="Edit", turn=3)
    ctx.check(f"only turn 3 exists, got {[c['turn'] for c in store.turn_checkpoints()]}",
              [c["turn"] for c in store.turn_checkpoints()] == [3])
    ctx.check("rewinding a turn with no steps is None", store.rewind_to_turn_start(2) is None)


@test
def test_steps_carry_the_turn_for_the_dispatch_path(ctx: Ctx):
    """Structural pin: the dispatch threads the event's own turn into
    both shadow record paths (Write/Edit directly, Bash through its
    worker), so real sessions group into checkpoints. 3.6.0.37 P1: the
    record calls live in `halo_harness/shadow_record.py` (the recorder,
    callable without the terminal's widgets); the dispatch calls it."""
    root = Path(__file__).resolve().parent.parent / "halo_harness"
    src = (root / "tui" / "dispatch.py").read_text(encoding="utf-8")
    rec = (root / "shadow_record.py").read_text(encoding="utf-8")
    ctx.check("the Write/Edit record passes turn and the before",
              "turn=turn, before=" in rec)
    ctx.check("the Bash worker record passes turn",
              rec.count("turn=turn") >= 2)
    ctx.check("the tool_result call site passes the event's turn",
              "data.get(\"bash_shadow_before\"), turn=turn" in src)


@test
def test_a_helpers_step_carries_mains_turn(ctx: Ctx):
    """3.6.0.37 (F4): a helper's events carry the helper's own turn count (1, 2, ... inside main's turn 3), so its
    steps were grouped as turn 1 and `/rewind turn 1` mixed them with main's first turn. The terminal's dispatch
    records a helper's step under the turn main is in."""
    import asyncio
    from types import SimpleNamespace
    from halo_harness import events as ev
    from halo_harness.shadow import ShadowStore, drain_jobs
    from halo_harness.tui.dispatch import _apply_event_inner

    tmp = Path(tempfile.mkdtemp(prefix="tc-helper-turn-"))
    target = _work(tmp, "h.txt", "h1")
    store_dir = tmp / "store"
    noop = (lambda *a, **k: None)
    app = SimpleNamespace(
        transcript=SimpleNamespace(begin_message=noop, tool_cards={}, phase_wait_target=noop),
        status_bar=SimpleNamespace(apply_status=noop), controller=SimpleNamespace(shadow_dir=store_dir), cwd=tmp,
        _pending_tool_inputs={"h-1": ("Write", {"file_path": str(target), "content": "h2"}, None)})

    async def body():
        await _apply_event_inner(app, ev.Event("message_start", {}, turn=3))
        target.write_text("h2", encoding="utf-8")
        await _apply_event_inner(app, ev.Event("tool_result", {"id": "h-1", "ok": True, "summary": "wrote"},
                                               turn=1, agent_id="helper01",
                                               shadow={"before": {str(target): b"h1"}}))
    asyncio.run(body())
    drain_jobs(10.0)
    steps = ShadowStore(store_dir).steps
    ctx.check(f"the helper's step is recorded under main's turn 3, got {[s.get('turn') for s in steps]}",
              [s.get("turn") for s in steps] == [3])


@test
def test_a_session_edit_carries_its_before_off_the_wire_and_rewinds(ctx: Ctx):
    """The whole path a terminal session takes: a real Session runs Edit on an existing file; the content from
    before the call travels on the tool_result event (never in its data, so never in a frame the control socket
    sends); the dispatch's recorder records it; rewinding the turn puts the first content back on disk."""
    import os
    from types import SimpleNamespace
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from halo_harness.remote.feed import event_frame
    from halo_harness.shadow import ShadowStore, drain_jobs
    from halo_harness.tui.dispatch import _maybe_record_shadow_step
    from tests.helpers.fake_home import build_fake_home
    from tests.helpers.mock_openai import MockUpstream, SCENARIOS, ScriptedTurns

    def _call(name, arguments):
        return [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"tool_calls": [{
                    "index": 0, "id": f"call_{name}", "type": "function",
                    "function": {"name": name, "arguments": json.dumps(arguments)}}]}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]

    def _text(text):
        return [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"content": text}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]

    work = Path(tempfile.mkdtemp(prefix="tc-sess-"))
    target = work / "doc.txt"
    target.write_bytes(b"keep\nBEFORE-ONLY-LINE\n")
    SCENARIOS["tc-p1-edit"] = ScriptedTurns([
        _call("Read", {"file_path": str(target)}),
        _call("Edit", {"file_path": str(target), "old_string": "BEFORE-ONLY", "new_string": "after"}),
        _text("done")])
    fh = build_fake_home()
    mock = MockUpstream().start()
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        model = "or:mock/tc-p1-edit"
        session = Session(
            cwd=work, model_ref=parse_model_ref(model), model_profile=ModelProfile(),
            creds=ProviderCreds(base_url=mock.base_url, api_key="k"),
            state_dir=Path(tempfile.mkdtemp(prefix="tc-sess-state-")), model_label=model,
            session_context=SessionContext(cwd=work, model_label=model, bare=True),
            openrouter_base_url=mock.base_url, max_turns=6,
            permission_engine=PermissionEngine(mode="bypassPermissions", cwd=work), agents={}, routes={},
        )
        evs = list(session.turn("edit the file"))
    finally:
        mock.stop()
        os.environ.pop("BRIDGE_OPENROUTER_BASE_URL", None)
        os.environ.pop("BRIDGE_TEST_HOME", None)
    ready = [e for e in evs if e.kind == "tool_use_ready" and (e.data.get("input") or {}).get("old_string")]
    results = [e for e in evs if e.kind == "tool_result" and ready and e.data.get("id") == ready[0].data.get("id")]
    ctx.check(f"the Edit ran and changed the disk, got {target.read_bytes()!r} ({len(ready)}/{len(results)})",
              len(results) == 1 and target.read_bytes() == b"keep\nafter-LINE\n")
    if not results:
        return
    result = results[0]
    frame = json.dumps(event_frame(result), default=str)
    ctx.check("the frame the control socket sends carries no content from before the edit",
              "BEFORE-ONLY" not in frame)
    ctx.check("nor does the event's data", "BEFORE-ONLY" not in json.dumps(result.data, default=str))
    store_dir = Path(tempfile.mkdtemp(prefix="tc-sess-shadow-"))
    app = SimpleNamespace(controller=SimpleNamespace(shadow_dir=store_dir), cwd=work, _pending_tool_inputs={})
    app._pending_tool_inputs[result.data["id"]] = ("Edit", ready[0].data["input"], None)
    _maybe_record_shadow_step(app, result.data["id"], bool(result.data.get("ok")),
                              result.data.get("bash_shadow_before"), turn=result.turn, shadow=result.shadow)
    drain_jobs(10.0)
    store = ShadowStore(store_dir)
    ctx.check(f"one step recorded, got {len(store.steps)}", len(store.steps) == 1)
    store.rewind_to_turn_start(result.turn)
    ctx.check(f"the turn's rewind puts the first content back, got {target.read_bytes()!r}",
              target.read_bytes() == b"keep\nBEFORE-ONLY-LINE\n")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
