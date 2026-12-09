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


def _edit(store, path: Path, new: str, *, label: str, turn=None, ts=None):
    """One Write/Edit step in the order a session makes it: the loop reads the file's bytes BEFORE the call
    (`read_before`), the tool writes the real disk, the recorder records the AFTER content with that before."""
    from halo_harness.shadow import read_before
    before = read_before(path)
    path.write_text(new, encoding="utf-8")
    return store.record_step({str(path): new}, label=label, turn=turn, before={str(path): before}, ts=ts)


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


def _hand_edit_scenario(prefix: str, *, legacy: bool = False):
    """The judge's F-1 order: Halo edits a.txt in turn 1, the person edits a.txt by hand, turn 2 edits b.txt.
    `legacy`: the steps are recorded as 3.6.0.36 recorded them (no before). The steps carry their own times (one
    second either side of turn 2's prompt), so no clock step of the machine can reorder them."""
    import time
    t2 = time.time()
    tmp = Path(tempfile.mkdtemp(prefix=prefix))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "a0")
    b = _work(tmp, "b.txt", "b0")
    if legacy:
        a.write_text("a1", encoding="utf-8")
        store.record_step({str(a): "a1"}, label="Edit(a) t1", turn=1, ts=t2 - 1)
    else:
        _edit(store, a, "a1", label="Edit(a) t1", turn=1, ts=t2 - 1)
    a.write_text("a-by-hand", encoding="utf-8")
    if legacy:
        b.write_text("b1", encoding="utf-8")
        store.record_step({str(b): "b1"}, label="Edit(b) t2", turn=2, ts=t2 + 1)
    else:
        _edit(store, b, "b1", label="Edit(b) t2", turn=2, ts=t2 + 1)
    return tmp, store, a, b, t2


def _text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


@test
def test_a_rewind_writes_only_the_paths_of_the_steps_it_undoes(ctx: Ctx):
    """3.6.0.37 (judge F-1): a rewind to a turn's start, to a prompt's time, to a step, and an undo write ONLY the
    paths of the steps they undo; a file no undone step touched keeps the person's own edit, even when the shadow
    holds an older copy of it. The preview lists exactly those paths."""
    _tmp, store, a, b, t2 = _hand_edit_scenario("tc-only-turn-")
    pv = store.preview("turn-2-start")
    res = store.rewind_to_turn_start(2)
    ctx.check(f"turn start: b.txt back, a.txt keeps the hand edit, got {_text(a)!r} {_text(b)!r}",
              (_text(a), _text(b)) == ("a-by-hand", "b0"))
    ctx.check(f"turn start: wrote b.txt only, as previewed, got {res['files']} / {pv}",
              res["files"] == [str(b)] and pv["files"] == [str(b)] and res["deleted"] == [] == pv["created"])
    _tmp, store, a, b, t2 = _hand_edit_scenario("tc-only-since-")
    pv = store.since(t2)
    res = store.rewind_since(t2)
    ctx.check(f"since a prompt: b.txt only, as previewed, got {_text(a)!r} {res['files']} / {pv['files']}",
              _text(a) == "a-by-hand" and res["files"] == [str(b)] == pv["files"])
    _tmp, store, a, b, t2 = _hand_edit_scenario("tc-only-step-")
    first = store.steps[0]["id"]
    pv = store.preview(first)
    res = store.rewind_to(first)
    ctx.check(f"to a step: b.txt only, as previewed, got {_text(a)!r} {_text(b)!r} {res['files']} / {pv['files']}",
              (_text(a), _text(b)) == ("a-by-hand", "b0") and res["files"] == [str(b)] == pv["files"])
    _tmp, store, a, b, t2 = _hand_edit_scenario("tc-only-undo-")
    store.undo()
    ctx.check(f"undo: b.txt only, got {_text(a)!r} {_text(b)!r}", (_text(a), _text(b)) == ("a-by-hand", "b0"))
    b.write_text("b-by-hand", encoding="utf-8")
    pv = store.preview("session-start")
    store.undo()
    ctx.check(f"the second undo puts a.txt back and leaves b.txt (an undo it did not make), got {_text(a)!r} "
              f"{_text(b)!r} / {pv['files']}", (_text(a), _text(b)) == ("a0", "b-by-hand") and pv["files"] == [str(a)])
    a.write_text("a-by-hand-again", encoding="utf-8")
    store.redo()
    ctx.check(f"redo writes only the step it re-applies, got {_text(a)!r} {_text(b)!r}",
              (_text(a), _text(b)) == ("a1", "b-by-hand"))
    store.redo()
    ctx.check(f"and the next redo only b.txt, got {_text(a)!r} {_text(b)!r}", (_text(a), _text(b)) == ("a1", "b1"))
    _tmp, store, a, b, t2 = _hand_edit_scenario("tc-only-legacy-", legacy=True)
    res = store.rewind_to_turn_start(2)
    ctx.check(f"steps of 3.6.0.36 (no before): a.txt is never touched, b.txt as today (not kept: left), got "
              f"{_text(a)!r} {_text(b)!r} {res['files']}", (_text(a), _text(b)) == ("a-by-hand", "b1")
              and res["files"] == [])


@test
def test_the_terminals_rewind_turn_and_its_card_name_only_what_it_writes(ctx: Ctx):
    """3.6.0.37 (judge F-1) through the terminal's `/rewind turn N` (Controller.rewind_turn_preview, then
    rewind_turn), for a turn of this run and one from before a resume, and the card of a step rewind / an undo."""
    from types import SimpleNamespace
    from halo_harness.controller import Controller
    from halo_harness.tui.slash import _with_not_kept
    for in_table in (True, False):
        tmp, _store_, a, b, t2 = _hand_edit_scenario(f"tc-only-ctl{int(in_table)}-")
        c = object.__new__(Controller)
        c.shadow_dir = tmp / "shadow"
        c.session = SimpleNamespace(log=SimpleNamespace(append_rewind=lambda **kw: None),
                                    _rewind_turns={2: {"cut": 9, "prompt": 10, "ts": t2, "line": "second"}}
                                    if in_table else {})
        step = c.rewind_turn_preview(2)
        c.rewind_turn(2)
        ctx.check(f"/rewind turn 2 ({'this run' if in_table else 'before a resume'}): its card lists b.txt only and "
                  f"a.txt keeps the hand edit, got {step and step['files']} {_text(a)!r} {_text(b)!r}",
                  step is not None and step["files"] == [str(b)] and (_text(a), _text(b)) == ("a-by-hand", "b0"))
    tmp, _store_, a, b, t2 = _hand_edit_scenario("tc-only-card-")
    c = object.__new__(Controller)
    c.shadow_dir = tmp / "shadow"
    c.session = SimpleNamespace(log=SimpleNamespace(append_rewind=lambda **kw: None), _rewind_turns={})
    app = SimpleNamespace(controller=c)
    undo_card = _with_not_kept(app, c.rewind_preview_undo())
    ctx.check(f"the /undo card lists the file the undo writes (b.txt), got {undo_card.get('files')}",
              undo_card.get("files") == [str(b)])
    first = c.shadow_steps()[0]
    step_card = _with_not_kept(app, first)
    ctx.check(f"the card of a step rewind lists b.txt only, got {step_card.get('files')}",
              step_card.get("files") == [str(b)])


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
def test_a_helpers_kept_events_hold_no_file_content(ctx: Ctx):
    """3.6.0.37 (judge F-4): a helper's events are kept in a list until it ends; an Edit's event carried the file's
    content from before it (up to 10 MB) in `shadow`, so every copy stayed alive that long, also in a session with no
    recorder (print mode). The list now keeps each event without it; the event forwarded live (to the recorder)
    still carries it."""
    from types import SimpleNamespace
    from halo_harness import events as ev, roles_fit
    from halo_harness.agent.subagent import _run_child_to_completion
    old = b"the content before the edit " * 1000

    def turn(_prompt):
        for i in range(3):
            yield ev.Event("tool_result", {"id": f"e{i}", "ok": True}, turn=1, shadow={"before": {f"/w/f{i}": old}})
        yield ev.Event("message_end", {}, turn=1)
    child = SimpleNamespace(turn=turn)
    live: list = []
    real = roles_fit.first_events
    roles_fit.first_events = lambda _child: None
    try:
        kept = _run_child_to_completion(child, "go", agent_id="helper01", parent_tool_use_id="t1", on_event=live.append)
    finally:
        roles_fit.first_events = real
    ctx.check(f"the kept events hold no file content, got {[getattr(e, 'shadow', None) is None for e in kept]}",
              len(kept) == 4 and all(getattr(e, "shadow", None) is None for e in kept))
    ctx.check("the events forwarded live still carry it, for the recorder",
              [((e.shadow or {}).get("before") or {}).get(f"/w/f{i}") for i, e in enumerate(live[:3])] == [old] * 3)
    ctx.check("the kept events are the same events otherwise",
              [(e.kind, e.data.get("id"), e.agent_id) for e in kept] == [(e.kind, e.data.get("id"), e.agent_id)
                                                                         for e in live])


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


def _todos(word):
    return [{"content": f"{word} task", "status": "pending", "activeForm": f"doing the {word} task"}]


def _conv_scenario(handler, body):
    """The stand-in model of P12a's tests: each PROMPT-<word> gets one TodoWrite of its own list, then a line."""
    from tests.helpers.mock_openai import _finish
    msgs = (body or {}).get("messages") or []
    asked = [i for i, m in enumerate(msgs) if m.get("role") == "user" and "PROMPT-" in json.dumps(m)]
    last = asked[-1] if asked else 0
    word = "second" if "PROMPT-second" in json.dumps(msgs[last]) else "first"
    start = [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]}]
    if any(m.get("role") == "tool" for m in msgs[last:]):
        _finish(handler, start + [{"choices": [{"index": 0, "delta": {"content": f"{word} done"}}]},
                                  {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}])
        return
    call = {"index": 0, "id": f"call_todo_{word}", "type": "function",
            "function": {"name": "TodoWrite", "arguments": json.dumps({"todos": _todos(word)})}}
    _finish(handler, start + [{"choices": [{"index": 0, "delta": {"tool_calls": [call]}}]},
                              {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}])


def _conv_session(mock, work: Path):
    """A real Session against the mock upstream (BRIDGE_TEST_HOME and BRIDGE_OPENROUTER_BASE_URL set by the caller)."""
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from tests.helpers.mock_openai import SCENARIOS
    SCENARIOS["tc-p12a-conv"] = _conv_scenario
    model = "or:mock/tc-p12a-conv"
    return Session(
        cwd=work, model_ref=parse_model_ref(model), model_profile=ModelProfile(),
        creds=ProviderCreds(base_url=mock.base_url, api_key="k"),
        state_dir=Path(tempfile.mkdtemp(prefix="tc-conv-state-")), model_label=model,
        session_context=SessionContext(cwd=work, model_label=model, bare=True),
        openrouter_base_url=mock.base_url, max_turns=6,
        permission_engine=PermissionEngine(mode="bypassPermissions", cwd=work), agents={}, routes={},
    )


@test
def test_a_conversation_rewind_sends_the_request_sent_before_that_prompt(ctx: Ctx):
    """3.6.0.37 P12a: a real Session takes two turns, each writing its own todo list; `/rewind turn 2`'s worker step
    is refused while a turn runs and while a background helper runs (nothing written), then takes the conversation
    back: the todo list in memory is turn 1's, turn 2 and later are out of the table, the log ends with its
    `rewind` node, and the same prompt typed again sends, byte for byte, the request turn 2 sent first."""
    import os
    from halo_harness.agent import conversation_rewind as cr
    from tests.helpers.fake_home import build_fake_home
    from tests.helpers.mock_openai import MockUpstream

    work = Path(tempfile.mkdtemp(prefix="tc-conv-"))
    fh = build_fake_home()
    mock = MockUpstream().start()
    outs: list = []
    done: list = []
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        session = _conv_session(mock, work)
        list(session.turn("PROMPT-first"))
        list(session.turn("PROMPT-second\nmore words"))
        ctx.check(f"turn 2 wrote its own list, got {session._bash_state.get('todos')}",
                  session._bash_state.get("todos") == _todos("second"))
        ent = cr.entry(session, 2)
        ctx.check(f"turn 2 is in the table with its prompt's first line, got {ent}",
                  ent is not None and ent["line"] == "PROMPT-second")
        n = len(session.log.nodes())
        data = {"turn": 2, "files": None, "on_done": lambda e, f: done.append((e, f))}
        session._busy.set()
        cr.pump(session, data, outs.append)
        session._busy.clear()
        session.agent_runtime.live_children["helper-1"] = object()
        cr.pump(session, data, outs.append)
        session.agent_runtime.live_children.pop("helper-1", None)
        lines = [o.data.get("text") for o in outs if o.kind == "system_note"]
        ctx.check(f"refused while a turn runs, then while a helper runs, got {lines}",
                  lines == [cr.LINE_TURN, cr.LINE_HELPER])
        ctx.check("a refusal writes nothing", len(session.log.nodes()) == n and not done)
        cr.pump(session, data, outs.append)
        ctx.check(f"the todo list is turn 1's again, got {session._bash_state.get('todos')}",
                  session._bash_state.get("todos") == _todos("first"))
        ctx.check("turn 2 is out of the table, turn 1 stays",
                  cr.entry(session, 2) is None and cr.entry(session, 1) is not None)
        last = session.log.nodes()[-1]
        ctx.check(f"the log ends with the rewind node, got {last}",
                  last["type"] == "rewind" and last["step_id"] == "turn-2-start")
        ctx.check("the controller's callback ran once", len(done) == 1)
        list(session.turn("PROMPT-second\nmore words"))
        reqs = [r["body"] for r in mock.requests if r.get("body")]
    finally:
        mock.stop()
        os.environ.pop("BRIDGE_OPENROUTER_BASE_URL", None)
        os.environ.pop("BRIDGE_TEST_HOME", None)
    ctx.check(f"six requests, got {len(reqs)}", len(reqs) == 6)
    if len(reqs) == 6:
        ctx.check("the first request after the rewind is, byte for byte, the one turn 2 sent first",
                  json.dumps(reqs[4], sort_keys=True) == json.dumps(reqs[2], sort_keys=True))


@test
def test_the_session_worker_takes_the_conversation_back_between_turns(ctx: Ctx):
    """3.6.0.37 P12a end to end through a real Controller and its worker thread (what the terminal drives):
    "Files and conversation" on turn 2 is queued, runs between turns, redraws (a switched replay ending with turn
    1) and says the line; the log ends with the rewind node; a third turn then runs on the kept conversation."""
    import os
    import queue
    from halo_harness.agent.conversation_rewind import done_line
    from halo_harness.controller import Controller
    from tests.helpers.fake_home import build_fake_home
    from tests.helpers.mock_openai import MockUpstream

    def wait_for(controller, pred, budget=60.0):
        seen = []
        import time
        end = time.monotonic() + budget
        while time.monotonic() < end:
            try:
                ev = controller.events.get(timeout=0.5)
            except queue.Empty:
                continue
            if ev is None:
                break
            seen.append(ev)
            if pred(ev):
                break
        return seen

    def main_done(ev):
        return ev.kind == "turn_done" and not ev.agent_id

    work = Path(tempfile.mkdtemp(prefix="tc-conv-ctl-"))
    fh = build_fake_home()
    mock = MockUpstream().start()
    controller = None
    try:
        os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
        os.environ["BRIDGE_OPENROUTER_BASE_URL"] = mock.base_url
        controller = Controller(session=_conv_session(mock, work), cwd=work).start()
        controller.submit("PROMPT-first")
        wait_for(controller, main_done)
        controller.submit("PROMPT-second")
        wait_for(controller, main_done)
        ctx.check("queued", controller.rewind_conversation(2, files=True) == "")
        seen = wait_for(controller, lambda ev: ev.kind == "system_note")
        replays = [ev for ev in seen if ev.kind == "replay"]
        notes = [ev.data.get("text") for ev in seen if ev.kind == "system_note"]
        ctx.check(f"one switched replay ending with turn 1's reply, got {[r.data for r in replays][:1]}",
                  len(replays) == 1 and replays[0].data.get("switched") is True
                  and replays[0].data["messages"][-1]["text"] == "first done")
        ctx.check(f"the line, got {notes}",
                  notes == [done_line(2, "PROMPT-second", {"files": [], "deleted": []})])
        ctx.check("the log ends with the rewind node", controller.session.log.nodes()[-1]["type"] == "rewind")
        controller.submit("PROMPT-second")
        wait_for(controller, main_done)
        reqs = [r["body"] for r in mock.requests if r.get("body")]
        ctx.check(f"the third turn ran, got {len(reqs)} requests", len(reqs) == 6)
    finally:
        if controller is not None:
            controller.quit()
        mock.stop()
        os.environ.pop("BRIDGE_OPENROUTER_BASE_URL", None)
        os.environ.pop("BRIDGE_TEST_HOME", None)


@test
def test_the_controller_refuses_or_queues_a_conversation_rewind(ctx: Ctx):
    """3.6.0.37 P12a (Q9): `Controller.rewind_conversation` answers one line naming what to stop or wait for while
    a turn, a queued steer, a held Studio turn or a background helper is live, and queues nothing; otherwise it
    queues one `run_rewind` for the session's worker (files half only for "Files and conversation")."""
    import queue
    import threading
    from types import SimpleNamespace
    from halo_harness.agent import conversation_rewind as cr
    from halo_harness.controller import Controller
    c = object.__new__(Controller)
    sess = SimpleNamespace(busy=True, _steer_lock=threading.Lock(), _steer_queue=[],
                           agent_runtime=SimpleNamespace(live_children={}),
                           _rewind_turns={2: {"cut": 5, "prompt": 6, "ts": 0.0, "line": "second"}})
    c.session, c.commands, c.events = sess, queue.Queue(), queue.Queue()
    got = [c.rewind_conversation(2, files=True)]
    sess.busy = False
    sess._steer_queue.append("x")
    got.append(c.rewind_conversation(2, files=True))
    sess._steer_queue.clear()
    c.prompt_queue = SimpleNamespace(held={"text": "x"})
    got.append(c.rewind_conversation(2, files=True))
    c.prompt_queue.held = None
    sess.agent_runtime.live_children["h"] = object()
    got.append(c.rewind_conversation(2, files=True))
    sess.agent_runtime.live_children.clear()
    got.append(c.rewind_conversation(9, files=True))
    ctx.check(f"one line each, got {got}",
              got == [cr.LINE_TURN, cr.LINE_STEER, cr.LINE_HELD, cr.LINE_HELPER, cr.LINE_GONE.format(turn=9)])
    ctx.check("nothing queued", c.commands.empty())
    ctx.check("both: queued", c.rewind_conversation(2, files=True) == "")
    ctx.check("conversation only: queued", c.rewind_conversation(2, files=False) == "")
    cmds = [c.commands.get_nowait(), c.commands.get_nowait()]
    ctx.check(f"two run_rewind commands, got {[x.kind for x in cmds]}",
              [x.kind for x in cmds] == ["run_rewind", "run_rewind"])
    ctx.check("the files half rides only with both", callable(cmds[0].data["files"]) and cmds[1].data["files"] is None)


@test
def test_rewind_turn_goes_back_to_before_the_prompt_and_logs_its_node(ctx: Ctx):
    """3.6.0.37 P12a: for a turn of this run the files half undoes every step recorded at or after its prompt (by
    time, never by the shadow's turn number, which repeats after a resume), and F7: `/rewind turn N` writes its
    `rewind` node. A turn not in this run's table keeps today's card, files only, with one line about Studio."""
    import time
    from types import SimpleNamespace
    from halo_harness.controller import Controller
    from halo_harness.tui.widgets.cards import REWIND_CONVERSATION_FROM_STUDIO, RewindCard
    tmp = Path(tempfile.mkdtemp(prefix="tc-ctl-"))
    store = _store(tmp)
    a = _work(tmp, "a.txt", "a0")
    b = _work(tmp, "b.txt", "b0")
    _edit(store, b, "b-old-run", label="Edit(b) an older run's turn 2", turn=2)
    _edit(store, a, "a1", label="Edit(a) t1", turn=1)
    time.sleep(0.05)
    t2 = time.time()
    time.sleep(0.05)
    _edit(store, a, "a2", label="Edit(a) t2", turn=2)
    nodes: list = []
    c = object.__new__(Controller)
    c.shadow_dir = tmp / "shadow"
    c.session = SimpleNamespace(log=SimpleNamespace(append_rewind=lambda **kw: nodes.append(kw)),
                                _rewind_turns={2: {"cut": 9, "prompt": 10, "ts": t2, "line": "second"}})
    step = c.rewind_turn_preview(2)
    ctx.check(f"the card names this run's turn 2 only, got {step}",
              step is not None and step.get("conversation") is True and step["files"] == [str(a)]
              and '"second"' in step["label"])
    result = c.rewind_turn(2)
    ctx.check(f"a.txt is back to its content before the prompt, got {a.read_text(encoding='utf-8')!r}",
              a.read_text(encoding="utf-8") == "a1")
    ctx.check(f"b.txt (the older run's turn 2) is untouched, got {b.read_text(encoding='utf-8')!r}",
              b.read_text(encoding="utf-8") == "b-old-run")
    ctx.check(f"F7: a rewind node, got {nodes}", result is not None and len(nodes) == 1
              and nodes[0]["step_id"] == "turn-2-start" and str(a) in nodes[0]["files"])
    c.session._rewind_turns = {}
    old = c.rewind_turn_preview(2)
    ctx.check(f"not in the table: today's card, files only, got {old}",
              old is not None and old.get("conversation") is False)
    text = RewindCard(step=old, verb="rewind", on_decide=lambda _c: None)._text() if old else ""
    ctx.check("the card says the conversation can be taken back from Studio's row",
              REWIND_CONVERSATION_FROM_STUDIO in text and "[1] Restore   [2] Cancel" in text)


@test
def test_a_prompt_from_before_a_resume_is_cut_with_its_hook_context(ctx: Ctx):
    """3.6.0.37 P12b: Studio names a turn by its prompt's log seq. A prompt of this run is its table row (with its
    turn); one from before a resume is cut at the prompt, taking back what a UserPromptSubmit hook added just before
    it, as the table's cut does; a steer, a notice and a node that is no prompt are not prompts."""
    from types import SimpleNamespace
    from halo_harness.agent import conversation_rewind as cr
    nodes = [{"seq": 0, "type": "system"}, {"seq": 1, "type": "user", "content": [{"type": "text", "text": "one"}], "ts": 5},
             {"seq": 2, "type": "assistant", "content": []},
             {"seq": 3, "type": "snapshot", "kind": "hook_context", "content": []},
             {"seq": 4, "type": "user", "content": [{"type": "text", "text": "\n two\nmore"}], "ts": 9},
             {"seq": 5, "type": "user", "kind": "steer", "content": [{"type": "text", "text": "steer"}]}]
    session = SimpleNamespace(log=SimpleNamespace(nodes=lambda: list(nodes)), _rewind_turns={})
    ctx.check("the hook's context goes back with its prompt",
              cr.entry_for_prompt(session, 4) == {"cut": 3, "prompt": 4, "ts": 9, "line": "two", "turn": None})
    ctx.check("a prompt with nothing before it is cut at itself", cr.entry_for_prompt(session, 1)["cut"] == 1)
    ctx.check("a steer, an assistant node, an unknown seq and junk are no prompt",
              [cr.entry_for_prompt(session, s) for s in (5, 2, 99, "x", None)] == [None] * 5)
    session._rewind_turns[7] = {"cut": 3, "prompt": 4, "ts": 9, "line": "two"}
    ctx.check("a prompt of this run is its table row, with its turn",
              cr.entry_for_prompt(session, 4) == {"cut": 3, "prompt": 4, "ts": 9, "line": "two", "turn": 7})


@test
def test_a_prompt_after_a_line_that_could_not_be_read_is_cut_at_its_place(ctx: Ctx):
    """3.6.0.37 (judge F-5): a resumed log skips a line it could not parse (a line cut by a hard kill), so every later
    node's `seq` is its place in the log plus one. The prompt is found by its seq value and cut at its PLACE in the
    log: the prompt taken back is not in the next request (the cut used to land one node late, keeping it)."""
    from types import SimpleNamespace
    from halo_harness.agent import conversation_rewind as cr
    from halo_harness.agent.derive import derive_request
    text = lambda t: [{"type": "text", "text": t}]  # noqa: E731
    nodes = [{"seq": 0, "type": "system", "content": "sys"},
             {"seq": 1, "type": "user", "content": text("one"), "ts": 5},
             {"seq": 2, "type": "assistant", "content": text("answer one")},
             # seq 3: the line that could not be parsed, skipped on the resume
             {"seq": 4, "type": "user", "content": text("PROMPT-two"), "ts": 9},
             {"seq": 5, "type": "assistant", "content": text("answer two")}]

    class _Log:
        def nodes(self, upto=None):
            return list(nodes) if upto is None else list(nodes[:upto])
    session = SimpleNamespace(log=_Log(), _rewind_turns={})
    ent = cr.entry_for_prompt(session, 4)
    ctx.check(f"found by its seq, cut at its place in the log (3), got {ent}", ent is not None and ent["cut"] == 3
              and ent["prompt"] == 4 and ent["line"] == "PROMPT-two")
    _system, messages, _tools = derive_request(session.log, upto=(ent or {}).get("cut"))
    ctx.check(f"the next request holds no word of the prompt taken back, got {messages}",
              "PROMPT-two" not in json.dumps(messages) and "answer one" in json.dumps(messages))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
