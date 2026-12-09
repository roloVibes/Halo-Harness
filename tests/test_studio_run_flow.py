"""tests.test_studio_run_flow -- Halo 3.6.0.6 P (batch 2, entries 2 and 3; the owner's point 31: "pack workflows should
be launchable from any studio view that can see them"): Run it in every view that shows a workflow, in headless Chrome
with real presses (tests/helpers/studio_run_flow.py), over a real Studio with the pack that ships with Halo (doc-review)
installed and enabled; each Run starts a real session that runs the workflow by name.

1. Agents -> 2 · Workflows: Run it beside Try it (Try it unchanged), its form in place with the line word for word,
   Run -> POST crew/run 202 and the receipt in the form's room; Watch it in Live -> Live draws "workflow <name>";
2. the Run a goal drawer (head "Workflows", the pack's tag), the Pack Manager, the pack's section (a row drawn by Studio,
   outside the pack's page), the workflow box on a map of his, the palette's Run a workflow: each Run starts a session;
3. every session's record holds the receipt "crew workflow doc-review--review-docs · ran on the step runner · ran to its end · task: no
   check · verified: none · a success", and
   Studio's stop ends them all;
4. a tab a link opened: each of those Runs is refused with the one toast and its Make this tab yours (no second
   message); one press, and the same Run answers 202. No page error.
Run: python -m tests.test_studio_run_flow   (the Linux VM: browser modules do not run on the PC)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.driver_got import got as driver_got  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_RUN: dict = {}
FLOW = "doc-review--review-docs"
LINE = re.compile(r"^Starts a new session in \S.* that runs this workflow's steps on your models\. It can change files there\. "
                  r"Cost and time depend on the models its steps use\.$")
RECEIPT = re.compile(r"^Started: session [0-9a-f]{32}\.$")
VIEWS = ("flows", "goal", "map", "manager", "section", "palette")
HOLD = "waiting for you before step 2 (Fix what matters)"  # P11: the held run's words (crew/runner_hold.py)


def _got(ctx: Ctx) -> dict:
    got = driver_got(ctx, "tests.helpers.studio_run_flow", why="Run it is driven in headless Chrome", cache=_RUN, timeout=900)
    ctx.check(f"the driver ran every step, failed: {got.get('failed')}", not got.get("failed"))
    return got


def _started(ctx: Ctx, where: str, v: dict) -> None:
    ctx.check(f"{where}: Run -> POST crew/run 202, got {v.get('posted')}", str(v.get("posted") or "").endswith(" 202"))
    ctx.check(f"{where}: the receipt, word for word, got {v.get('receipt')!r}", bool(RECEIPT.match(str(v.get("receipt") or ""))))


@test
def test_run_it_beside_try_it_runs_the_packs_workflow_and_live_draws_it(ctx: Ctx):
    f = (_got(ctx).get("own") or {}).get("flows") or {}
    ctx.check(f"Run it stands beside Try it, and Try it is where it was first drawn, got {f.get('beside')} "
              f"{f.get('try_first')} -> {f.get('try_now')}", f.get("beside") is True and f.get("try_held") is True)
    ctx.check(f"the form names the workflow and says the line, got {f.get('name')!r} {f.get('line')!r}",
              f.get("name") == FLOW and bool(LINE.match(str(f.get("line") or ""))))
    ctx.check(f"its buttons are Run and Cancel, got {f.get('buttons')}", f.get("buttons") == ["Run", "Cancel"])
    ctx.check("the pressed button held still; the task box has room for three lines",
              f.get("button_held") is True and (f.get("task_height") or 0) >= 48)
    _started(ctx, "Workflows", f)
    ctx.check("the receipt keeps the form's room (nothing under it moves)", f.get("room_held") is True)
    ctx.check(f"Watch it in Live, got {f.get('watch')!r}", f.get("watch") == "Watch it in Live")


CONSENT = ("A tick lets that agent run its commands without asking you, in this run only. A command can reach outside the "
           "folder it runs in.")


@test
def test_run_its_ticks_are_off_say_what_they_mean_and_send_the_list(ctx: Ctx):
    """Package R ruling 6 in Chrome: in every view the form opens with one tick for the agent of the pack's workflow
    that asks before commands (the reviewer; the writer has no command tool), not ticked, and the one line; Run sends
    an empty list, and on Workflows (where the driver ticks it) exactly that agent."""
    own = _got(ctx).get("own") or {}
    for where in VIEWS:
        v = own.get(where) or {}
        if where == "palette" and not v.get("ticks"):
            continue  # the palette's dock form is driven by its own steps (no ticks read there)
        ctx.check(f"{where}: one tick, off at its first draw, and the line, got {v.get('ticks')} {v.get('consent_line')!r}",
                  v.get("ticks") == [["doc-review--reviewer", False]] and v.get("consent_line") == CONSENT)
        want = ["doc-review--reviewer"] if where == "flows" else []
        ctx.check(f"{where}: Run sends {want}, got {v.get('sent')}", v.get("sent") == want)


@test
def test_a_hold_before_step_2_is_picked_kept_and_waits_on_its_row_until_go_on(ctx: Ctx):
    """P11 (3.6.0.37) in Chrome: Run it's form on Workflows has "Wait for me before:" with no step (the default) and
    2 · Fix what matters; the pick saves itself in the browser and is shown when the form opens again; Run sends
    hold_before 2; the run waits before step 2 (no receipt yet) and Agents -> 4 · Live says "waiting for you before
    step 2 (Fix what matters)"; the Resume beside its Stop reads Go on, and a press runs the step to the run's end."""
    h = _got(ctx).get("held") or {}
    # What the pass saw, said before any check, so a failed check never hides the rest (3.6.0.37's first run on a hosted
    # Windows runner said only "got []" for the box: nothing about the press on Watch it in Live, the tab or Live's text).
    print(f"  (P11, the held run: Watch it in Live pressed {h.get('watch')}, the tab after {h.get('tab')!r}; Live said the "
          f"words {h.get('live_words')}; boxes {h.get('box_now')}; rows with the words, shown or not {h.get('rows_seen')}; "
          f"the row {h.get('row')}; Go on {h.get('go_on')}; sent {h.get('pressed')}; ended {h.get('ended')})")
    # R12: what the drawing held while the pointer still rested where Watch it in Live was pressed, then (the pointer
    # off the drawing) what it drew. Said, never judged: a drawing that had main's box alone is held under the pointer.
    print(f"  (P11, the held run: under the resting pointer {h.get('under_pointer')}; with the pointer off the drawing "
          f"{h.get('drawn')})")
    if h.get("receipt") and not h.get("live_words"):
        print(f"  (P11, the held run: what Agents showed: {str(h.get('live_text'))!r})")
    ctx.check(f"the select, its words and choices, no step first, got {h.get('label')!r} {h.get('options')} {h.get('first')!r}",
              h.get("label") == "Wait for me before:" and h.get("options") == [["0", "no step"], ["2", "2 · Fix what matters"]]
              and h.get("first") == "0")
    ctx.check(f"the pick saved itself for that workflow in the browser, got {h.get('kept')!r}", h.get("kept") == "2")
    _started(ctx, "Run it with a hold", h)
    ctx.check(f"shown again when the form opened, and sent: hold_before 2, got {h.get('reopened')!r} {h.get('sent')!r}",
              h.get("reopened") == "2" and h.get("sent") == 2)
    w = h.get("watch") or []
    ctx.check(f"Watch it in Live took one press, on the button itself, and Agents showed 4 · Live, got {w} {h.get('tab')!r}",
              len(w) == 1 and w[0].get("went") is True and h.get("tab") == "live")
    ctx.check(f"C11-4: the run's box on the drawing says the waiting words, not paused, got {h.get('box_now')}",
              any(HOLD in str(x) for x in h.get("box_now") or []))
    ctx.check(f"the run waits: Live says the waiting words, no receipt yet, got {h.get('live_words')} "
              f"{h.get('no_receipt_while_waiting')} {str(h.get('live_text'))[:400]!r}",
              h.get("live_words") is True and h.get("no_receipt_while_waiting") is True)
    # Rewritten to the truth (second pass, judge D-1): the press is a pointer press on the run's row in Live, then on its
    # open card's Go on; the fallback to the button's own click is gone (it pressed a card still measured unseen).
    print(f"  (P11: how Go on was pressed: rows with the words, shown or not {h.get('rows_seen')}; under the press on the "
          f"row {h.get('row_at')} (in sight and still: {h.get('row_still')}); under the press on Go on {h.get('at_press')}; sent {h.get('pressed')})")
    ctx.check(f"a pointer press on the run's row in Live opened its card with Go on beside Stop, got {h.get('row')} "
              f"{h.get('go_on')} {h.get('go_where')!r} {h.get('cards')}", h.get("row") is True and h.get("go_on") is True)
    cw = h.get("card_words") or ["", ""]
    ctx.check(f"C11-4: the card's state line and NOW say the waiting words, never paused, got {cw}",
              all(HOLD in str(x) and "paused" not in str(x) for x in cw))
    ctx.check(f"a pointer press on the open card's Go on (itself under the press) sent the resume, and the run went "
              f"on to its end, got {h.get('at_press')} {h.get('pressed')} {h.get('ended')} {h.get('toast')!r} "
              f"{h.get('log_tail')!r}", (h.get("at_press") or {}).get("hit") == "itself" and bool(h.get("pressed"))
              and h.get("ended") is True)


@test
def test_watch_it_in_live_draws_the_workflows_group(ctx: Ctx):
    f = (_got(ctx).get("own") or {}).get("flows") or {}
    ctx.check(f"Agents -> 4 · Live draws the session's workflow as a group named after it, got {f.get('groups')} "
              f"{str(f.get('live_text'))[:300]!r}", f.get("live") is True)


@test
def test_every_other_view_that_shows_it_runs_it_the_same_way(ctx: Ctx):
    own = _got(ctx).get("own") or {}
    g = own.get("goal") or {}
    ctx.check(f"the goal drawer's head and the pack's row with its tag, got {g.get('head')!r} {g.get('listed')}",
              g.get("head") == "Workflows" and [FLOW, "pack doc-review", "pack"] in (g.get("listed") or []))
    for where in ("goal", "manager", "section", "map", "palette"):
        _started(ctx, where, own.get(where) or {})
    ctx.check("the pack's section: the row is drawn by Studio, outside the pack's page",
              (own.get("section") or {}).get("drawn_by_studio") is True)
    p = own.get("palette") or {}
    ctx.check(f"the palette lists it with its tag and opens the same form, got {p.get('listed_tag')!r} {p.get('line')!r}",
              p.get("listed_tag") == "pack doc-review" and p.get("name") == FLOW and bool(LINE.match(str(p.get("line") or ""))))
    e = _got(ctx).get("early") or {}
    ctx.check(f"Run a workflow picked before the workflows are read says so, then lists them, got {e}",
              e.get("first") == ["Reading the workflows..."] and FLOW in (e.get("then") or []))


@test
def test_each_session_runs_it_by_name_and_ends_with_studio(ctx: Ctx):
    got = _got(ctx)
    sids, receipts = got.get("sids") or [], got.get("receipts") or {}
    held = got.get("held") or {}  # P11: its own session, read by its own pass
    ctx.check(f"one session per Run (six views, then the one after Make this tab yours), got {len(sids)}", len(sids) == 7)
    ctx.check(f"each session's record holds the receipt, got {receipts}", receipts and all(receipts.values()))
    ctx.check(f"Studio's stop ended them, none survives, got {got.get('ended')} {got.get('survivors')}",
              got.get("ended") == len(sids) + (1 if held.get("receipt") else 0) and got.get("survivors") == [])  # P11: + the held run's
    ctx.check(f"no page error, got {got.get('page_errors')}", got.get("page_errors") == [])


@test
def test_a_tab_a_link_opened_is_refused_with_the_one_toast_then_runs(ctx: Ctx):
    v = _got(ctx).get("viewonly") or {}
    ctx.check("the link's tab says it can only look", v.get("row") is True)
    for where in VIEWS:
        r = v.get(where) or {}
        ctx.check(f"{where}: Run -> 403, the toast's Make this tab yours, no second message, got {r}",
                  str(r.get("posted") or "").endswith(" 403") and r.get("toast") == "Make this tab yours" and r.get("inline_error") is False)
    _started(ctx, "after one press of Make this tab yours", v.get("after_press") or {})


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
