"""tests.test_statusbar_notice_fit -- 3.6.0.39: a notice in the terminal's status bar is drawn where it can be read.

The bar is one row. A notice (the click hint `Click: show <name> in the file manager`, the reason a path cannot be
shown, "loading <model>") is its last segment, and the fit that drops the segments a narrow terminal has no room for
did not count it: in a row that was already full the notice began at the terminal's edge and none of it could be read
(seen in a real session on the Linux VM, 230 columns wide: the reason of a click ended after "... Halo runs on").

  * in a full row the segments that may go (throughput, MCP, the balance, the folder) give way to a notice for as long
    as it shows, and come back when it is gone;
  * the model's label is never shortened for a notice;
  * a notice longer than what is left ends in "…" at the row's last cell, never past the edge;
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
                bar.set_notice(None)
                await pilot.pause(0.05)
                after = _drawn(bar)
                ctx.check(f"the notice gone, the row is as it was: {after!r}", after == before)
    asyncio.run(body())


@test
def test_a_notice_too_long_for_the_row_ends_in_an_ellipsis_and_the_model_stays_whole(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 150
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                _fill(bar, width)
                long_notice = "Cannot show that path in the file manager: " + "a reason of many words " * 5
                long_notice = long_notice.strip()
                ctx.check(f"the notice is longer than the row has room for ({len(long_notice)})",
                          120 < len(long_notice) <= 160)
                bar.set_notice(long_notice, 30)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the model's label is not shortened for a notice: {got!r}", MODEL in got)
                ctx.check(f"the row ends in an ellipsis at its last cell, nothing past the edge: {got!r}",
                          got.endswith("…") and len(got) == width)
                shown = got.split("│")[-1].strip()
                ctx.check(f"what is shown is the notice's beginning: {shown!r}",
                          len(shown) > 20 and long_notice.startswith(shown[:-1]))
                ctx.check(f"the whole notice is still what the bar holds: {bar.notice_shown()!r}",
                          bar.notice_shown() == long_notice)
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
