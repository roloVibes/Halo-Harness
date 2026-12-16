"""tests.test_statusbar_notice_fit -- 3.6.0.39: a notice in the terminal's status bar is drawn where it can be read.

The bar is one row. A notice (the click hint `Click: show <name> in the file manager`, the reason a path cannot be
shown, "loading <model>") is its last segment, and the fit that drops the segments a narrow terminal has no room for
did not count it: in a row that was already full the notice began at the terminal's edge and none of it could be read
(seen in a real session on Linux, 230 columns wide: the reason of a click ended after "... Halo runs on").

  * in a full row the segments that may go (throughput, MCP, the balance, the folder) give way to a notice for as long
    as it shows, and come back when it is gone;
  * a notice the row still cannot hold at its end is drawn right after the model's label, whole when the row is wide
    enough for the two; what follows it is cut at the edge with "…";
  * the two parts a person must act on (a permission that waits, "needs you") are never pushed out by a notice: they
    stand before it;
  * the model's label gives way only as far as these need, never below 4 characters;
  * a notice longer than the row ends in "…" at the row's last cell, never past the edge;
  * a row with room for everything is drawn as before, the notice after it.
"""
from __future__ import annotations

TIER = "full"  # a TUI pilot (Textual run_test): the full tier

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.test_tui_copy_selection import _Env  # noqa: E402

test, TESTS = new_registry()

HINT = "Click: show report.md in the file manager"
MODEL = "made-up/a-long-model-name-for-the-fit"
FOLDER = "last-folder"
REASON = ("Cannot show that path in the file manager: no window can open on the machine Halo runs on "
          "(this is an SSH session); select the path to copy it")


def _app():
    from halo_harness.testing.fake_controller import FakeController
    from halo_harness.tui.app import BridgeApp
    return BridgeApp(FakeController(), cwd="~/project")


def _drawn(bar) -> str:
    """The row as the terminal gets it: the cells of the bar's one line, the padding at its end off."""
    return bar.render_line(0).text.rstrip()


def _fill(bar, width: int) -> str:
    """Make the row as full as the fit lets it be with no notice shown: the longest folder path it still draws whole.
    The path."""
    bar.model = MODEL
    bar.set_notice(None)
    best = ""
    for n in range(1, 400):
        bar.cwd = "~/" + "d" * n + "/" + FOLDER
        bar._refresh_display()
        if bar.cwd not in str(bar.render()):
            break
        best = bar.cwd
    if not best:
        raise AssertionError(f"no folder path is drawn whole at {width} columns: {str(bar.render())!r}")
    bar.cwd = best
    bar._refresh_display()
    return best


@test
def test_a_notice_is_drawn_whole_in_a_row_that_was_full(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 150
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                folder = _fill(bar, width)
                await pilot.pause(0.05)
                before = _drawn(bar)
                ctx.check(f"the full row shows the folder and the model: {before!r}",
                          folder in before and MODEL in before and len(before) <= width)
                bar.set_notice(HINT, 30)
                await pilot.pause(0.05)
                with_notice = _drawn(bar)
                ctx.check(f"the notice is drawn whole, inside the row: {with_notice!r}",
                          HINT in with_notice and len(with_notice) <= width)
                ctx.check(f"the model's label is whole beside it: {with_notice!r}", MODEL in with_notice)
                ctx.check(f"the folder gave way (its last name at most): {with_notice!r}", folder not in with_notice)
                ctx.check(f"the row's other parts stand before the notice: {with_notice!r}",
                          with_notice.endswith(HINT) and with_notice.index("default") < with_notice.index(HINT))
                bar.set_notice(None)
                await pilot.pause(0.05)
                after = _drawn(bar)
                ctx.check(f"the notice gone, the row is as it was: {after!r}", after == before)
    asyncio.run(body())


@test
def test_a_notice_the_row_cannot_hold_at_its_end_is_drawn_after_the_models_label(ctx: Ctx):
    """An ordinary terminal (100 columns here): the hint does not fit behind the row's parts, so it comes first."""
    async def body():
        with _Env():
            app = _app()
            width = 100
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                bar.model = MODEL
                bar.cwd = "~/project/" + FOLDER
                bar.set_notice(None)
                bar._refresh_display()
                await pilot.pause(0.05)
                before = _drawn(bar)
                ctx.check(f"no room for the hint behind the row's parts: {before!r}",
                          len(before.replace("~/project/" + FOLDER, "").replace(FOLDER, "")) + len(HINT) > width)
                bar.set_notice(HINT, 30)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the hint is whole and inside the row: {got!r}", HINT in got and len(got) <= width)
                ctx.check(f"the model's label is whole, the hint right after it: {got!r}",
                          got.startswith(f" {MODEL} │ {HINT}"))
                ctx.check(f"what follows the hint is cut at the edge, and seen to be: {got!r}",
                          got.endswith("…") and len(got) == width)
                bar.set_notice(None)
                await pilot.pause(0.05)
                ctx.check(f"the notice gone, the row is as it was: {_drawn(bar)!r}", _drawn(bar) == before)
    asyncio.run(body())


@test
def test_the_models_label_gives_way_only_as_far_as_the_notice_needs(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 160
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                _fill(bar, width)
                bar.set_notice(REASON, 30)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the reason is whole and inside the row: {got!r}", REASON in got and len(got) <= width)
                label = got.split("│")[0].strip()
                left = width - (len(REASON) + 3) - 3  # the row less the notice and its separator, less the label's own
                ctx.check(f"the reason leaves the label {left} cells, fewer than it has ({len(MODEL)})",
                          4 < left < len(MODEL))
                ctx.check(f"the label kept what the reason left it, its END (the part that tells models apart): "
                          f"{label!r}", label.startswith("…") and MODEL.endswith(label[1:]) and len(label) == left)
    asyncio.run(body())


@test
def test_a_permission_that_waits_is_never_pushed_out_by_a_notice(ctx: Ctx):
    """120 columns, a permission waiting (its keys are the row's longest part), then a click's reason and the hint."""
    async def body():
        with _Env():
            app = _app()
            width = 120
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                bar.model = MODEL
                bar.cwd = "~/project/" + FOLDER
                bar.permission_pending = True
                bar.needs_you_count = 3
                bar.set_notice(None)
                bar._refresh_display()
                await pilot.pause(0.05)
                before = _drawn(bar)
                keys = "permission needed: 1 yes · 2 session · 3 always · 4 no"
                ctx.check(f"the keys of the permission are in the row: {before!r}", keys in before)
                for notice in (HINT, REASON):
                    bar.set_notice(notice, 30)
                    await pilot.pause(0.05)
                    got = _drawn(bar)
                    ctx.check(f"the keys stay whole, and so does 'needs you': {got!r}",
                              keys in got and "needs you · 3" in got and len(got) <= width)
                    shown = got.split("needs you · 3", 1)[1].lstrip(" │")
                    ctx.check(f"the notice comes right after them, as much of it as the row holds: {shown!r}",
                              len(shown) > 20 and (shown.startswith(notice) or notice.startswith(shown.rstrip("…"))))
                bar.set_notice(None)
                await pilot.pause(0.05)
                ctx.check(f"the notice gone, the row is as it was: {_drawn(bar)!r}", _drawn(bar) == before)
    asyncio.run(body())


@test
def test_a_notice_longer_than_the_row_ends_in_an_ellipsis_at_the_last_cell(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 100
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                _fill(bar, width)
                bar.set_notice(REASON, 30)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the row is full to its last cell and ends in an ellipsis: {got!r}",
                          got.endswith("…") and len(got) == width)
                label, shown = got.split("│")[0].strip(), got.split("│", 1)[1].strip()
                ctx.check(f"the label is down to 4 characters, never less: {label!r}",
                          len(label) == 4 and label.startswith("…"))
                ctx.check(f"what is shown is the reason's beginning: {shown!r}",
                          len(shown) > 80 and REASON.startswith(shown[:-1]))
                ctx.check(f"the whole notice is still what the bar holds: {bar.notice_shown()!r}",
                          bar.notice_shown() == REASON)
    asyncio.run(body())


@test
def test_a_row_with_room_is_drawn_as_before_with_the_notice_after_it(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            async with app.run_test(size=(220, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                bar.model = MODEL
                bar.cwd = "~/project/" + FOLDER
                bar.set_notice(None)
                bar._refresh_display()
                await pilot.pause(0.05)
                before = _drawn(bar)
                ctx.check(f"room for everything: {before!r}", len(before) + len(HINT) + 4 < 220)
                bar.set_notice(HINT, 30)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"every segment as before, then the notice: {got!r}", got == f"{before} │ {HINT}")
    asyncio.run(body())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
