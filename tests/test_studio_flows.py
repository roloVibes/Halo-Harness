"""tests.test_studio_flows -- Halo 3.6.0.0 R2: Agents -> 2 · Workflows and its builder in headless Chrome, as a first-time
user (driver tests/helpers/studio_flows.py over tests/helpers/crew_rig.py; skipped without Chrome). The room rules over
this tab at 1280 / 1500 / 1920 are tests/test_studio_room.py's (the `flows` view).

1. the 2 key opens 2 · Workflows: the switch reads 1 · Agents | 2 · Workflows | 3 · Map (3.6.0.0 R5), the list open, the
   five starters, no conversation, no dialog; the empty form says how to start;
2. a starter copied: its steps in the form and drawn; a repeat drawn as a loop mark; a step moved up and back; Save: in
   the list tagged `not on the map`, with the one line that nothing is on a map yet; the file holds the repeat; the
   cost band says what Auto leaves unknown;
3. the steps drawn (R8): fit in their box when the list drawer closes; a zoom by hand survives a drawer; Fit again;
4. the builder: one preview -- the workflow and its steps ticked, the proposed agent's widening lines unticked, the
   card, ghost steps in the form and in the drawing, a ghost row; "make it" fills the agent form, Save comes back with
   its lines out of the preview; Apply writes the workflow; Undo removes it;
5. Write it for me on a saved workflow: the box filled and focused; its step line a ghost step; Discard drops it;
6. Try it: the band first; each step's state and the agents that ran; three checks, the receipt's why; the total;
   marked seen;
7. Delete asks on the page; Keep it; the switch is the four tabs (3.6.0.2 R52), and W (the old board's key) lands on 2 · Workflows;
8. 3.6.0.2 R47: the head line says what a workflow is and where maps are (its Map opens 3 · Map); a workflow main just
   built opens in the form on the next visit (a mounted tab, a fresh page), never over an unsaved edit;
9. 3.6.0.9 V: the workflow open in the form follows its file (a plain write, a Builder card, its own Save, an unsaved
   edit, the file removed), and the list's "on the map" tag follows the maps.
10. 3.6.0.29 P2: a finished plan's "Make a workflow from this plan": the builder's preview in the planner's column (not
   in the dock), Apply, the workflow in the list, the receipt's Undo there, Run it with the task filled; nothing moved.
Run: python -m tests.test_studio_flows
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.driver_got import got as driver_got  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_RUN: dict = {}


def _got(ctx: Ctx) -> dict:
    slow = {"HALO_STUDIO_SLOW_MS": os.environ["HALO_STUDIO_SLOW_MS"]} if os.environ.get("HALO_STUDIO_SLOW_MS") else None
    return driver_got(ctx, "tests.helpers.studio_flows", why="the Workflows tab is driven in headless Chrome", cache=_RUN, timeout=600,
                      env=slow)  # driver_env drops every HALO_ variable: the latency flag is passed on by name


@test
def test_the_2_key_opens_the_workflows_tab(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"2 lands on 2 · Workflows, got {got.get('view')!r}", got.get("view") == "workflows")
    f = got.get("first") or {}
    ctx.check(f"the switch's names, got {f.get('switch')}", f.get("switch") == ["1 · Agents", "2 · Workflows", "3 · Map", "4 · Live"])  # 3.6.0.2 R52: four tabs
    ctx.check(f"the list open, no conversation, no dialog, got {f}", f.get("list") is True and f.get("conversation") is False and f.get("dialogs") == 0)
    ctx.check(f"the eight that ship with Halo (3.6.0.32: bug-fix, idea-check, test-first too), got {f.get('starters')}",
              f.get("starters") == ["bug-fix", "code", "idea-check", "media", "plan", "research", "review", "test-first"])
    ctx.check(f"the empty form says how to start, got {f.get('empty')!r}", f.get("empty") == "Make your first workflow")


@test
def test_copy_steps_repeat_and_save(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"a starter's copy with its steps, got {got.get('copied')}",
              got.get("copied") == [["Review", "Test"], "A copy of review, not saved yet: it is yours to change, then Save."])
    ctx.check(f"a repeat is drawn as a loop mark, got {got.get('loop')!r}", got.get("loop") == "↺ until the tests pass, ≤3×")
    ctx.check(f"a step moved up, got {got.get('moved')}", got.get("moved") == ["Test", "Review"])
    ctx.check(f"saved: tagged not on the map, the one line, got {got.get('row')}", got.get("row") == ["not on the map", True])
    ctx.check(f"checked by: reviewer picked, the drawn step says it, got {got.get('by')}", got.get("by") == ["reviewer", ", checked by reviewer"])
    ctx.check(f"checked by: the step's last agent picked again, the drawn line goes, got {got.get('by_off')!r}", got.get("by_off") == "gone")
    ctx.check(f"the file holds the steps and the repeat, no `by` once the last agent is picked, got {got.get('file')}",
              got.get("file") == ["Review", "Test", {"until": "the tests pass", "max": 3}])
    ctx.check(f"P8, a pick saves itself: checked by reviewer, then Save: the file holds by: reviewer, got {got.get('file_by')!r}",
              got.get("file_by") == "reviewer")
    ctx.check(f"the band: Auto leaves it unknown until the first run, got {got.get('cost')!r}",
              got.get("cost") == "unknown until the first run: Auto picks the model (reviewer, tester)")


@test
def test_the_steps_drawn_fit_their_box(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"drawn whole in their box, then whole after the drawer closed, got {got.get('before')} {got.get('closed')}",
              (got.get("before") or [0, False])[1] is True and (got.get("closed") or [0, False])[1] is True)
    hand = got.get("hand") or ["", ""]
    ctx.check(f"a zoom by hand survives the drawer opening, got {hand}", hand[0] and hand[0] == hand[1] and hand[0] != (got.get("closed") or [""])[0])
    ctx.check(f"Fit: automatic again, whole, got {got.get('fit')}", (got.get("fit") or [0, False])[1] is True and (got.get("fit") or [""])[0] != hand[0])


@test
def test_the_builder_one_preview_make_it_apply_undo(ctx: Ctx):
    got = _got(ctx)
    ticks = got.get("ticks") or []
    ctx.check(f"the workflow and its steps ticked, the agent's create ticked, its two widening lines unticked, got {ticks}",
              ticks == [["workflow:review-loop", "0", True]] * 3 + [["agent:my-reviewer", "0", True], ["agent:my-reviewer", "1", False], ["agent:my-reviewer", "1", False]])
    ctx.check(f"the proposal card, got {got.get('card')!r}", got.get("card") == "my-reviewer")
    ctx.check(f"a ghost row and two ghost boxes drawn, got {got.get('ghosts')}", got.get("ghosts") == [["review-loop"], 2])
    ctx.check(f"make it: the agent form filled in, nothing beyond reading switched on, got {got.get('made')}",
              (got.get("made") or [""])[0].startswith("Made for the workflow review-loop, not saved yet") and (got.get("made") or ["", ""])[1] == "false")
    ctx.check(f"Save there: back, the agent's lines out of the preview, got {got.get('unticked')}", got.get("unticked") == [False, False, False])
    ctx.check(f"Apply: the workflow, its agents all there, got {got.get('applied')}", got.get("applied") == [["Review", "Test"], [], ["read"]])
    ctx.check(f"Undo: the workflow is gone, got {got.get('undone')}", got.get("undone") == 404)


@test
def test_write_it_for_me_gives_a_ghost_step(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"the box filled and focused, got {got.get('prefill')!r}", got.get("prefill") == "Draft the steps from what it is for")
    ctx.check(f"its step line a ghost step in the form and the drawing, got {got.get('ghost')!r}", got.get("ghost") == "Test")
    ctx.check("Discard: the ghost goes", got.get("gone") is True)


@test
def test_try_it_step_by_step(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"the band said first, got {got.get('estimate')!r}", "It costs one run: unknown until the first run" in (got.get("estimate") or ""))
    ctx.check(f"each step ran to its end, with its agent, got {got.get('steps')} {got.get('step_words')}",
              got.get("steps") == [["1", "done", ["reviewer"]], ["2", "done", ["tester"]]]
              and got.get("step_words") == ["ran to its end", "ran to its end"])
    # 3.6.0.32: the stand-in answers every turn, the check too, with TRY_REPLY, which is neither a yes nor a no: the task
    # is NOT KNOWN (read as a no, "not met", before the answer's reader was fixed), and the line shows the answer
    from tests.helpers.crew_rig import TRY_REPLY
    ctx.check(f"package R: its check never said yes, so it ran to its end and is NOT drawn as a success: {got.get('state')} "
              f"{got.get('head')!r} {got.get('truth')} {got.get('error')!r}",
              # 3.6.0.33 O2 (rewritten to the truth): the head and the record's line are the receipt's own end words
              got.get("state") == "failed" and got.get("head") == "ran to its end · task: not known · verified: none · not a success"
              and got.get("truth") == ["task: no check · commands that ran: 0", "task: not known · commands that ran: 0"]
              and got.get("error") == "ran to its end · task: not known · verified: none · not a success")
    ctx.check(f"three checks, and why it stopped, got {got.get('checks')} {got.get('why')!r}",
              got.get("checks") == 3 and got.get("why") == '3 rounds: at most 3 times: tester gave the check an answer that is '
              f'not a yes or a no ("{TRY_REPLY}")')
    ctx.check(f"the total and where it ran, got {got.get('total')!r}", "$0.0000" in (got.get("total") or "") and "throwaway copy of shop" in (got.get("total") or ""))
    ctx.check(f"drawn in view: seen, got {got.get('seen')}", got.get("seen") == [True])


@test
def test_delete_asks_and_the_four_tabs(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"the question, got {got.get('ask')!r}", got.get("ask") == "Delete my-review? Its file goes; nothing else changes.")
    ctx.check(f"Keep it: still there, got {got.get('kept')}", got.get("kept") == [True, 200])
    ctx.check(f"four tabs, and W lands on 2 · Workflows, got {got.get('tabs')!r} {got.get('back')!r}",
              got.get("tabs") == ["1 · Agents", "2 · Workflows", "3 · Map", "4 · Live"] and got.get("back") == "my-review")


HEAD = "Workflows are fixed lists of steps. A session runs a map, and a box on a map can run a workflow: see Map."


@test
def test_workflows_head_says_where_maps_are(ctx: Ctx):
    """3.6.0.2 R47: the head line over the main panel, with no workflow open and with one open; its Map opens 3 · Map."""
    got = _got(ctx)
    ctx.check(f"no workflow open: the head line, got {got.get('head_empty')!r}", got.get("head_empty") == HEAD)
    ctx.check(f"a workflow open: the same line, got {got.get('head_open')!r}", got.get("head_open") == HEAD)
    ctx.check(f"its Map lands on 3 · Map, got {got.get('head_map')!r}", got.get("head_map") == "map")


@test
def test_built_workflow_opens_next_visit(ctx: Ctx):
    """3.6.0.2 R47: a workflow main just built (a builder_done frame) is open in the form on the next Workflows visit."""
    got = _got(ctx)
    ctx.check(f"the page heard the frame, got {got.get('heard')!r}", got.get("heard") == "my-review")
    ctx.check(f"a mounted tab, left and come back to: the built one open, got {got.get('mounted')!r}", got.get("mounted") == "my-review")
    ctx.check(f"P4 batch 12: a NEW one built while away, back before the list was read (the read held): not listed yet "
              f"{got.get('new_listed_before')!r}, open after the read, got {got.get('new_after_read')!r}",
              got.get("new_heard") == "brand-new" and got.get("read_asked") is True and got.get("new_listed_before") is False and got.get("new_after_read") == "brand-new")
    ctx.check(f"an unsaved edit: the form keeps it, the list marks the built one, got {got.get('dirty')}",
              got.get("dirty") == ["other", "edited here", "1"])
    ctx.check(f"P8: that was read after his return was handled (the remembered name taken: the event), got {got.get('dirty_read')!r}",
              got.get("dirty_read") is True)
    ctx.check(f"a fresh page on Session heard it and stayed there, got {got.get('fresh_heard')!r} {got.get('fresh_section')!r}",
              got.get("fresh_heard") == "other" and "Session" in (got.get("fresh_section") or ""))
    ctx.check(f"Workflows never opened in that page: it opens on the built one, got {got.get('fresh')!r}",
              got.get("fresh") == "other" and got.get("fresh_part") is True)


@test
def test_the_open_workflow_follows_its_file(ctx: Ctx):
    """3.6.0.9 V (the owner's point 34): the workflow open in the form is the one on disk, whoever wrote it."""
    f = _got(ctx).get("follows") or {}
    ctx.check(f"(1) a plain write: the form shows the file's steps and words, got {f.get('plain')}", f.get("plain") == [["a", "b", "c"], "followed"])
    ctx.check(f"(2) a Builder card's write of the open one, left and come back: the file's, got {f.get('built')}",
              f.get("built") == [["a", "b", "c", "d"], "built"])
    ctx.check(f"(e) its own Save, come back from the watcher ({f.get('own_frame')}): no read, no line, got {f.get('own_save')}",
              f.get("own_frame") is True and f.get("own_save") == {"reads": 0, "line": False, "for": "saved here"})
    ctx.check(f"(3) an unsaved edit: kept, the steps kept, the line and its button, got {f.get('dirty')}",
              f.get("dirty") == {"line": "my-review changed on disk while you had edits here. Save writes yours over it.",
                                 "for": "typed by hand", "kept": True, "button": "Reload it (your edits go)"})
    ctx.check(f"(3) Reload reads the file's version, got {f.get('reloaded')}", f.get("reloaded") == [["a", "b", "c", "d", "e"], "on disk", False])
    r = f.get("removed") or {}
    ctx.check(f"(d) removed: the form stays with the line, no Reload, got {r}",
              r.get("line") == "my-review was removed on disk. Save writes it again." and r.get("form") == "my-review"
              and r.get("steps") == ["a", "b", "c", "d", "e"] and r.get("reload") is False)
    ctx.check(f"(d) Save writes it again, the line goes, got {f.get('written_again')}", f.get("written_again") == [True, False])
    ctx.check(f"(f) a map file putting it on a box: the list's tag follows, got {f.get('tag_before')!r} -> {f.get('tag_after')!r}",
              f.get("tag_before") == "unused" and f.get("tag_after") == "on")
    ctx.check(f"(f) by the map alone: every earlier workflow write had been heard before it, and the marker left "
              f"again, got {f.get('settled')!r} {f.get('settled_left')!r}",
              f.get("settled") is True and f.get("settled_left") is False)


_PACK: dict = {}
PACK_LINE = "From the pack doc-review: read-only here. Copy makes it yours."


def _pack(ctx: Ctx) -> dict:
    return driver_got(ctx, "tests.helpers.studio_flows_pack", why="a pack's items are driven in headless Chrome", cache=_PACK, timeout=400)


@test
def test_a_packs_workflow_is_the_packs_and_read_only(ctx: Ctx):
    """3.6.0.6 P: with doc-review enabled, its workflow sits under "From packs" (after Yours, before the ones that ship
    with Halo), tagged "pack doc-review"; its form says it is read-only, Save off, no Delete; Copy makes his own."""
    got = _pack(ctx)
    ctx.check(f"the groups in order, got {got.get('groups')}", got.get("groups") == ["Yours", "From packs", "Ships with Halo · Copy makes it yours"])
    ctx.check(f"the pack's row under From packs, tagged, got {got.get('group')!r} {got.get('tag')!r} {got.get('scope')!r}",
              got.get("group") == "From packs" and got.get("tag") == "pack doc-review" and got.get("scope") == "pack")
    f = got.get("form") or {}
    ctx.check(f"its form: the line, Save off, no Delete, Copy, got {f}", f.get("line") == PACK_LINE and f.get("save") is True
              and f.get("delete") is False and f.get("copy") is True)
    pf = got.get("pack_follows") or []
    ctx.check(f"3.6.0.9 V (4): the pack's workflow changed, its read-only form shows the new steps, got {pf}",
              len(pf) == 3 and pf[0] is True and (pf[1] or [""])[-1] == "pack-new-step" and pf[2] is True)
    cp = got.get("copy") or {}
    ctx.check(f"Copy: his own my-review-docs, open to edit, got {cp}", cp.get("name") == "my-review-docs" and cp.get("save") is False
              and cp.get("line") is False)
    ctx.check(f"Save wrote his copy and nothing under the pack's name, got {got.get('copy_file')} {got.get('pack_file')}",
              got.get("copy_file") is True and got.get("pack_file") is False)


@test
def test_a_packs_agent_and_the_maps_list_say_the_pack(ctx: Ctx):
    got = _pack(ctx)
    ctx.check(f"the Agents list tags the pack's agent, got {got.get('agent_tag')!r}", got.get("agent_tag") == "pack doc-review")
    a = got.get("agent_form") or {}
    # 3.6.0.15 O2-6: the server's `writable` false takes Save (and Discard, Delete) away from a pack's form
    ctx.check(f"its form: the line, no Save, no Delete, got {a}", a.get("line") == PACK_LINE and a.get("save") is False and a.get("delete") is False)
    tags = got.get("map_tags") or []
    ctx.check(f"the Map's add list tags the pack's workflow and agents, got {tags}",
              len(tags) >= 3 and all(tag == "pack doc-review" for _ref, tag in tags))
    ctx.check(f"no page error, the driver ran to the end, got {got.get('page_errors')} {got.get('failed')}",
              got.get("page_errors") == [] and "failed" not in got)


# ---- 3.6.0.28 P1: Plan a project (routes/crew/plan/), driven by tests/helpers/studio_planner.py --------------------
_PLAN: dict = {}


def _plan(ctx: Ctx) -> dict:
    return driver_got(ctx, "tests.helpers.studio_planner", why="Plan a project is driven in headless Chrome", cache=_PLAN, timeout=600)


@test
def test_plan_a_project_one_door_and_the_head_before_the_first_question(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    got = _plan(ctx)
    d = got.get("door") or {}
    ctx.check(f"the door is the list's top line, a button and one sentence; the planner is not open on load, got {d}",
              d.get("first") == "plan-door" and d.get("open") is False and (d.get("line") or "").startswith("Plan a project\n")
              and "/plan" in d.get("line", "") and "Session's plan chip" in d.get("line", ""))
    o = got.get("opened") or {}
    ctx.check(f"the door opens it in the main place, Back gives the place to the form again, got {o} {got.get('back')!r}",
              o.get("planner") is True and o.get("form") is False and got.get("back") == "form")
    none = got.get("none") or {}
    keys = [k for k, _ in none.get("lines") or []]
    ctx.check(f"no model picked: the head says pick one, Start is not pressable with a goal typed, got {none}",
              keys == ["model", "where", "git", "talk", "read"] and (none.get("lines") or [["", ""]])[0][1] == W.MODEL_NONE
              and none.get("start") is True)
    p = got.get("picked") or {}
    keys = [k for k, _ in p.get("lines") or []]
    ctx.check(f"a model picked: the facts before any call, in order, nothing called and no round yet, got {p} {got.get('calls_before')}",
              keys == ["model", "spent", "next", "cap", "depth", "where", "git", "talk", "read"] and p.get("start") is False
              and p.get("round") is False and got.get("calls_before") == 0)
    texts = dict(p.get("lines") or [])
    ctx.check(f"the head's words are the engine's, got {texts}",
              texts.get("talk") == W.TALK and texts.get("read") == W.NOT_READ and texts.get("cap") == W.CAP.format(cap=1.0)
              and texts.get("spent") == W.SPENT.format(spent=W.NOTHING_YET) and texts.get("next", "").startswith("Next round: "))


@test
def test_plan_a_project_a_round_by_clicks_then_by_keys(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    got = _plan(ctx)
    r1 = got.get("round1") or {}
    qs = r1.get("qs") or []
    ctx.check(f"round 1: its head, three questions, each three options with the first recommended, why, you decide, own words; "
              f"Send waits, the head still on the page, got {r1}",
              r1.get("head", "").startswith("Round 1 of 5: ") and len(qs) == 3
              and all(q["opts"] == 3 and q["rec"] == "0" and q["why"] and q["decide"] == W.DECIDE_LABEL and q["words"] for q in qs)
              and r1.get("send") is True and r1.get("headShown") is True)
    f = got.get("fold") or {}
    ctx.check(f"an open plan: its head is one line (model, spent, next), no picker, and the first question is on the page "
              f"without a scroll; a click shows every fact, got {f}",
              (f.get("brief") or "").startswith("Model: or:mock/crew-try · Spent on this plan: ") and "Next round: " in f.get("brief", "")
              and f.get("open") is False and f.get("picker") is False and 0 < f.get("q_bottom", 0) <= f.get("room", 0)
              and f.get("open_lines", 0) >= 9)
    p = got.get("plan1") or {}
    ctx.check(f"the plan beside it: you decide is an assumption, the counts, a task as a mark and a word, a placeholder named, "
              f"the files, the plan in the list, got {p}",
              p.get("assumptions") == 1 and "1 assumed" in p.get("counts", "") and p.get("tasks") == ["! no check"]
              and any("no check" in x for x in p.get("problems") or []) and len(p.get("files") or []) == 2
              and all(f.startswith(".halo/plans/") for f in p.get("files") or []) and got.get("name") in (p.get("rows") or []))
    ctx.check(f"a task: hover = summary, click = detail, got {got.get('task_hover')!r} {got.get('task_detail')!r}",
              "files: shop/feed.py" in (got.get("task_hover") or "") and "shop/feed.py" in (got.get("task_detail") or ""))
    ctx.check(f"by keys: 1 picks and moves on, O goes to the words box, got {got.get('focus_after_1')!r} {got.get('in_words')!r}",
              got.get("focus_after_1") == "1" and got.get("in_words") == "TEXTAREA:2")
    ctx.check(f"by keys: Ctrl+Enter sent pick, decide and his words for round 2, and no Agents tab key fired, got "
              f"{got.get('given2')} {got.get('view_after_keys')!r}",
              got.get("given2") == [2, [{"pick": 0}, {"decide": True}, {"words": "only the staff"}]] and got.get("view_after_keys") == "workflows")


@test
def test_plan_a_project_nothing_moves_while_data_lands_and_a_restart_keeps_the_question(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    got = _plan(ctx)
    s = got.get("still") or {}
    ctx.check(f"a held call read again, then the next round landed: Back, New plan, Stop, the head's one line and the top line "
              f"held still, got {s}", s.get("moved") == [] and {"plan-back", "plan-stop", "plan-head-brief"} <= set(s.get("measured") or []))
    ctx.check(f"Studio started again: the page opens on the form, nothing opens by itself, got {got.get('after_restart_open')}",
              got.get("after_restart_open") is False)
    k = got.get("kept") or {}
    ctx.check(f"the plan from the list: the same round, the answers sent, the one line, Ask again, got {k}",
              k.get("n") == "3" and k.get("line") in (W.CLOSED, W.INTERRUPTED) and k.get("again") is True
              and k.get("checked") == ["plan-opt:2", "plan-opt:0", "plan-decide:"])
    ctx.check(f"Ask again brings round 4, got {got.get('again')!r}", got.get("again") == "4")
    d = got.get("done") or {}
    ctx.check(f"Enough finishes it: the one line, no round, every task with its files and a check, got {d}",
              (d.get("line") or "").startswith("The plan is finished: ") and d.get("round") is False
              and d.get("tasks") and all(x == "○ to do" for x in d.get("tasks")))
    ctx.check(f"plan.yaml, plan.md and .gitignore in the project, no .tmp, got {got.get('files')}", got.get("files") == [True, True, True, []])


@test
def test_plan_a_project_a_finished_plan_becomes_a_workflow_in_the_planners_column(ctx: Ctx):
    from halo_harness.crew import planner_words as W
    got = _plan(ctx)
    name = got.get("name") or ""
    o = got.get("offered") or {}
    ctx.check(f"a finished plan offers one button and its sentence, not made yet, got {o}",
              o.get("btn") == "Make a workflow from this plan" and "costs nothing and writes nothing until Apply" in (o.get("line") or "")
              and o.get("made") == "0" and o.get("wf") == f"plan-{name}")
    p = got.get("preview") or {}
    ctx.check(f"the press: the builder's own preview in the planner's column and not in the dock, every line ticked, its "
              f"line the server's, no model called, got {p} {got.get('calls')}",
              p.get("here") is True and p.get("dock") is False and p.get("dock_open") is True and p.get("lines") == 3 + len((got.get("done") or {}).get("tasks") or []) and p.get("ticked") is True
              and (p.get("offer") or "").startswith(W.SETUP_LINE.split("{", 1)[0]) and got.get("calls") == 0)
    a = got.get("applied") or {}
    ctx.check(f"Apply: the file written, the workflow in the list, made, the receipt's Undo here and not in the dock, got {a}",
              a.get("file") is True and a.get("made") == "1" and a.get("undo_here") is True and a.get("dock_receipt") is False)
    r = got.get("run") or {}
    ctx.check(f"Run it opens the form with the task filled and nothing runs until Run, got {r} {got.get('calls_after')}",
              r.get("name") == f"plan-{name}" and (r.get("task") or "").startswith(f"Build the plan {name}: ")
              and (r.get("line") or "").startswith("Starts a new session in ") and got.get("calls_after") == 0)
    ctx.check(f"Undo: the file gone, the button back, got {got.get('undone')}", got.get("undone") == {"file": False, "button": True})
    o2 = got.get("other") or {}
    ctx.check(f"another plan opened while this one's preview is held: none of it there, its own button pressable, got {o2}",
              o2.get("preview") is False and o2.get("receipt") is False and o2.get("off") is False and o2.get("wf") == "plan-second-plan"
              and got.get("setup_back") is True)
    ctx.check(f"the preview gone on the server: Apply's line in the plan's row, the preview kept to Discard, got {got.get('gone')!r}",
              (got.get("gone") or "").startswith("nothing to apply") and got.get("gone_preview") is True)
    s = got.get("setup_still") or {}
    ctx.check(f"the row's first button held still while the preview and the made plan landed, got {s}", s.get("moved") == [] and s.get("measured", {}).get("first"))


@test
def test_plan_a_project_review_before_ready_by_clicks_and_keys(ctx: Ctx):
    """3.6.0.30 P3 ruling 7, driven by tests/helpers/studio_planner_review.py."""
    from halo_harness.crew import planner_words as W
    from tests.helpers.planner_fake import ARCHITECT_SAYS, CRITIC_SAYS, SHARED
    r = (_plan(ctx).get("review") or {})
    row = r.get("row") or {}
    ctx.check(f"the row before the press: its button, its sentence with the two calls' cost, no list, above the workflow's row; "
              f"nothing called, got {row} {r.get('cost')!r} {r.get('calls_before_press')}",
              row.get("btn") == "Review this plan" and row.get("off") is False and f"two calls; cost: {r.get('cost')}." in (row.get("line") or "")
              and r.get("cost") and "$0.0000" not in r["cost"] and row.get("list") is False and row.get("above") is True
              and r.get("calls_before_press") == 0)
    a = r.get("asking") or {}
    ctx.check(f"while it runs: the turn line and Stop, no round drawn, the button off, got {a}",
              a.get("line") == W.REVIEWING.format(n=1) and a.get("stop") is True and a.get("round") is False and a.get("off") is True)
    cards = r.get("cards") or []
    ctx.check(f"two calls, ONE list of three: a mark and a word for who raised it, what about, the problem, Proposed, "
              f"Accept and Reject, got {r.get('calls')} {cards}",
              r.get("calls") == 2 and [(x["id"], x["by"], x["about"]) for x in cards] == [
                  ("o1", "◇ architect", "t1"), ("o2", "◇△ architect and critic", "t2"), ("o3", "△ critic", "risks")]
              and cards[1]["problem"] == SHARED and cards[0]["say"] == "Proposed: " + ARCHITECT_SAYS[0]["say"]
              and cards[2]["say"] == "Proposed: " + CRITIC_SAYS[1]["say"] and all(x["acts"] for x in cards))
    ctx.check(f"the line over the list counts them, got {r.get('head')!r}", r.get("head") == "3 objections: 3 to rule · 0 accepted · 0 rejected")
    ctx.check(f"accept by a click: the plan beside it gains the task, got {r.get('plan_after_accept')!r}",
              "Write down the feed's format" in (r.get("plan_after_accept") or ""))
    ctx.check(f"reject by R with the focus in the list: the focus moved to the next one, no Agents tab key fired, got "
              f"{r.get('focus_after_r')!r} {r.get('view_after_keys')!r}", r.get("focus_after_r") == "o3" and r.get("view_after_keys") == "workflows")
    d = r.get("ready") or {}
    ctx.check(f"every one ruled (A for the last): ready; each says how it was ruled; Review again (2 of 3); the workflow's row "
              f"still there, got {d}",
              d.get("head") == "3 objections: 0 to rule · 2 accepted · 1 rejected · ready" and d.get("btn") == "Review again (2 of 3)"
              and [x.split(":")[0] for x in d.get("ruled") or []] == ["✓ accepted", "✕ rejected", "✓ accepted"] and d.get("setup") is True)
    s = r.get("review_still") or {}
    ctx.check(f"the review row, Back and the head's line held still while the call was held, the list landed and it was "
              f"ruled, got {s}", s.get("moved") == [] and {"plan-review-btn", "plan-review-row", "plan-back"} <= set(s.get("measured") or []))
    o = r.get("other") or {}
    ctx.check(f"another plan opened while this one's second review runs: its own review, none of this one's, got {o}",
              o.get("plan") == "second-plan" and o.get("n") == "0" and o.get("cards") == 0 and o.get("head") is False
              and o.get("btn") == "Review this plan")
    b = r.get("back") or {}
    ctx.check(f"back on the plan: its second review came back with nothing new to object, still ready, got {b}",
              (b.get("head") or "").endswith("· ready") and b.get("cards") == 3 and b.get("btn") == "Review again (3 of 3)")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
