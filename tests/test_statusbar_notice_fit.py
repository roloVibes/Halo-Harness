"""tests.test_statusbar_notice_fit -- 3.6.0.39: a click's own line in the terminal's status bar can be read.

The bar is one row. A notice is its last part, and the fit that drops the parts a narrow terminal has no room for does
not count it: in a row that was already full a notice began at the terminal's edge and none of it could be read (seen
in a real session on Linux, 230 columns wide: the reason of a click ended after "... Halo runs on").

A click's line (`set_notice(..., first=True)`: the hint `Click: show <name> in the file manager`, the reason a path
cannot be shown) answers what the person just did, so the row makes room for it while it shows:

  * the parts that may go give way one at a time until the line fits: throughput, MCP, the balance, the folder, then the
    effort, the cost and the context meter; then the model's label is shortened, never below 4 characters;
  * what a person acts on or watches is never given up: the mode, a permission that waits, "needs you", the live clock;
  * the row keeps its order, the line stays its last part, and what the row still cannot hold of it ends in "…" at the
    row's last cell, never past the edge;
  * the row is counted as it is drawn: the context meter's bar too, and a character two cells wide as two;
  * a `statusLine` script's text, the row's very last part, stays only when the row holds the line AND it, whole; else
    it waits until the line is gone (drawn after a cut line it made the row wider than the terminal);
  * a line of which fewer than 16 cells could show is not drawn, and then nothing gives way for it;
  * the line gone, the row is as it was.

Every OTHER notice ("loading <model>" for two minutes, a finished background job, voice) takes no room from anything:
the row is the one drawn without it, the notice after it, as in every release before.
"""
from __future__ import annotations

TIER = "full"  # a TUI pilot (Textual run_test): the full tier

import asyncio
import sys
from pathlib import Path

from rich.cells import cell_len

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.test_tui_copy_selection import _Env  # noqa: E402

test, TESTS = new_registry()

HINT = "Click: show report.md in the file manager"
MODEL = "made-up/a-long-model-name-for-the-fit"
FOLDER = "last-folder"
REASON = ("Cannot show that path in the file manager: no window can open on the machine Halo runs on "
          "(this is an SSH session); select the path to copy it")
LOADING = "loading a-made-up-model:30b on gpu-box (18.6 GB)"
DONE = "background work finished: the run of the tests ended, no message needed"
KEYS = "permission needed: 1 yes · 2 session · 3 always · 4 no"
LONG_HINT = "Click: show a-very-long-deliverable-name-for-the-quarterly-report-final-v2.md in the file manager"
SCRIPT = "git:main +2"  # what a `statusLine` script of the person might print


def _app():
    from halo_harness.testing.fake_controller import FakeController
    from halo_harness.tui.app import BridgeApp
    return BridgeApp(FakeController(), cwd="~/project")


def _drawn(bar) -> str:
    """The row as the terminal gets it: the cells of the bar's one line, the padding at its end off."""
    return bar.render_line(0).text.rstrip()


def _built(bar) -> str:
    """The row as the bar built it, before the terminal's edge."""
    return str(bar.render())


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


def _busy(bar) -> None:
    """A session at work, as a person has it: a model with a window (the meter draws its bar), a cost, a folder on a
    branch, two MCP servers, the mode that lets everything through, and the live clock of a wait."""
    bar.model = "ol:a-made-up-model:30b-gpu"
    bar.context_tokens, bar.context_limit, bar.context_pct = 8_000, 49_152, 16.0
    bar.mode = "bypassPermissions"
    bar.cwd, bar.branch = "~/work/halo-harness", "main"
    bar.mcp_connected = bar.mcp_total = 2
    bar.set_notice(None)
    bar.start_phase_clock("waiting")


@test
def test_a_clicks_line_is_drawn_whole_in_a_row_that_was_full(ctx: Ctx):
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
                bar.set_notice(HINT, 30, first=True)
                await pilot.pause(0.05)
                with_notice = _drawn(bar)
                ctx.check(f"the line is drawn whole, inside the row: {with_notice!r}",
                          HINT in with_notice and len(with_notice) <= width)
                ctx.check(f"the model's label is whole beside it: {with_notice!r}", MODEL in with_notice)
                ctx.check(f"the folder gave way (its last name at most): {with_notice!r}", folder not in with_notice)
                ctx.check(f"the row's other parts stand before the line, in their order: {with_notice!r}",
                          with_notice.endswith(HINT) and with_notice.index("default") < with_notice.index(HINT))
                bar.set_notice(None)
                await pilot.pause(0.05)
                after = _drawn(bar)
                ctx.check(f"the line gone, the row is as it was: {after!r}", after == before)
    asyncio.run(body())


@test
def test_the_meter_and_the_cost_make_room_and_the_mode_and_the_clock_stay(ctx: Ctx):
    """An ordinary terminal, a session at work: the hint does not fit behind the row's parts. The parts that only tell
    (the folder, MCP, the cost, the meter) go; the mode and the live clock stay where they are; the hint is whole."""
    async def body():
        for width in (100, 120, 140):
            with _Env():
                app = _app()
                async with app.run_test(size=(width, 30)) as pilot:
                    await pilot.pause(0.1)
                    bar = app.status_bar
                    _busy(bar)
                    await pilot.pause(0.05)
                    before = _drawn(bar)
                    ctx.check(f"{width}: the row at work shows the meter and the mode: {before!r}",
                              "ctx 8k" in before and "⚠ bypass" in before)
                    bar.set_notice(HINT, 5, first=True)
                    await pilot.pause(0.05)
                    got = _drawn(bar)
                    ctx.check(f"{width}: the hint is whole, the row's last part, inside the row: {got!r}",
                              got.endswith(HINT) and len(got) <= width)
                    ctx.check(f"{width}: the mode and the live clock are still in the row, before the hint: {got!r}",
                              "⚠ bypass" in got and "waiting" in got
                              and got.index("⚠ bypass") < got.index("waiting") < got.index(HINT))
                    bar.set_notice(None)
                    await pilot.pause(0.05)
                    after = _drawn(bar)
                    ctx.check(f"{width}: the hint gone, the row is as it was, up to the clock's own count: {after!r}",
                              "ctx 8k" in after and after.split("waiting")[0][:-2] == before.split("waiting")[0][:-2])
    asyncio.run(body())


@test
def test_the_models_label_gives_way_only_as_far_as_the_line_needs(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 180  # the mode, the reason and its separators take 157 cells: the label gets what is left
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                _fill(bar, width)
                bar.set_notice(REASON, 30, first=True)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the reason is whole, the row's last part, and inside the row: {got!r}",
                          got.endswith(REASON) and len(got) <= width)
                label = got.split("│")[0].strip()
                rest = got.split("│", 1)[1]  # everything after the label's own separator
                # what the row's other parts leave the label (its two spaces, one to spare)
                left = width - len(rest) - 3
                ctx.check(f"the reason leaves the label {left} cells, fewer than it has ({len(MODEL)})",
                          4 < left < len(MODEL))
                ctx.check(f"the label kept what was left, its END (the part that tells models apart): {label!r}",
                          label.startswith("…") and MODEL.endswith(label[1:]) and left - 1 <= len(label) <= left)
                ctx.check(f"the mode stayed: {got!r}", "default" in got)
    asyncio.run(body())


@test
def test_a_permission_that_waits_is_never_pushed_out_by_a_clicks_line(ctx: Ctx):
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
                ctx.check(f"the keys of the permission are in the row: {before!r}", KEYS in before)
                for notice in (HINT, REASON):
                    bar.set_notice(notice, 30, first=True)
                    await pilot.pause(0.05)
                    got = _drawn(bar)
                    ctx.check(f"the keys stay whole, and so do 'needs you' and the mode: {got!r}",
                              KEYS in got and "needs you · 3" in got and "default" in got and len(got) <= width)
                    shown = got.split("needs you · 3", 1)[1].lstrip(" │")
                    ctx.check(f"the line comes after them, as much of it as the row holds: {shown!r}",
                              len(shown) > 20 and (shown == notice or (shown.endswith("…")
                                                                      and notice.startswith(shown[:-1]))))
                bar.set_notice(None)
                await pilot.pause(0.05)
                ctx.check(f"the line gone, the row is as it was: {_drawn(bar)!r}", _drawn(bar) == before)
    asyncio.run(body())


@test
def test_a_line_longer_than_the_row_ends_in_an_ellipsis_at_the_last_cell(ctx: Ctx):
    async def body():
        with _Env():
            app = _app()
            width = 100
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                _fill(bar, width)
                bar.set_notice(REASON, 30, first=True)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"the row is full to its last cell and ends in an ellipsis: {got!r}",
                          got.endswith("…") and len(got) == width)
                label, shown = got.split("│")[0].strip(), got.rsplit("│", 1)[1].strip()
                ctx.check(f"the label is down to 4 characters, never less: {label!r}",
                          len(label) == 4 and label.startswith("…"))
                ctx.check(f"what is shown is the reason's beginning, most of the row: {shown!r}",
                          len(shown) > 70 and REASON.startswith(shown[:-1]))
                ctx.check(f"the mode stayed: {got!r}", "default" in got)
                ctx.check(f"the whole notice is still what the bar holds: {bar.notice_shown()!r}",
                          bar.notice_shown() == REASON)
    asyncio.run(body())


@test
def test_a_row_wide_enough_never_cuts_a_clicks_line(ctx: Ctx):
    """Seen in a real session (230 columns, a person over ssh): the model had a context window, so the meter drew its
    bar of 13 cells before "ctx ...". The fit did not count the bar: it took the row for one that holds the reason at
    its end, and the reason lost its last 9 characters ("... select the path t…"). Here the label grows one character
    at a time, so the row passes every width between "all fits" and "every part that may go is gone"; at none of them
    may the reason be cut, with the bar drawn, with new messages below, with a folder whose name is two cells a
    character."""
    async def body():
        with _Env():
            app = _app()
            width = 230
            async with app.run_test(size=(width, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                bar.context_tokens, bar.context_limit, bar.context_pct = 10_000, 1_000_000, 1.0
                bar.set_new_count(3)
                bar.set_notice(REASON, 30, first=True)
                cut, widest, meter_seen, built = [], 0, False, ""
                for folder in ("~/project/" + FOLDER, "~/作業/資料フォルダ"):
                    bar.cwd = folder
                    for n in range(4, 64):
                        bar.model = "m" * n
                        bar._refresh_display()
                        built = _built(bar).rstrip()
                        meter_seen = meter_seen or "[----------] ctx" in built
                        widest = max(widest, cell_len(built))
                        if not built.endswith(REASON) or "default" not in built or "↓ 3 new" not in built:
                            cut.append((folder, n, built[-70:]))
                ctx.check("the meter's bar is in the rows that have room for it", meter_seen)
                ctx.check(f"the reason is whole, with the mode and the new-messages part, at every label length from 4 "
                          f"to 63, for both folders: {cut[:3]!r}", not cut)
                ctx.check(f"no row is wider than the terminal (the widest: {widest} cells)", widest <= width)
                await pilot.pause(0.05)
                got = _drawn(bar)
                ctx.check(f"and the terminal gets the row that was built, the reason whole in it: {got!r}",
                          REASON in got and "".join(got.split()) == "".join(built.split()))
    asyncio.run(body())


@test
def test_a_notice_that_is_no_clicks_line_takes_no_room_from_anything(ctx: Ctx):
    """"loading <model>" shows for two minutes, and so does a finished background job. Such a notice never hides the
    mode, the meter, the cost or the live clock: the row is the one drawn without it, the notice after it."""
    async def body():
        for width in (100, 120, 140, 160, 200):
            with _Env():
                app = _app()
                async with app.run_test(size=(width, 30)) as pilot:
                    await pilot.pause(0.1)
                    bar = app.status_bar
                    _busy(bar)
                    bar.go_idle()  # no clock: the two builds below are the same row to the character
                    without = _built(bar)
                    for notice in (LOADING, DONE):
                        bar.set_notice(notice, 120)
                        ctx.check(f"{width}: the row is built as without the notice, the notice after it",
                                  _built(bar) == f"{without}│ {notice} ")
                    bar.set_notice(None)
                    bar.start_phase_clock("waiting")
                    await pilot.pause(0.05)
                    before = _drawn(bar)
                    bar.set_notice(LOADING, 120)
                    await pilot.pause(0.05)
                    got = _drawn(bar)
                    ctx.check(f"{width}: while a model loads, the mode, the meter and the live clock are in the row "
                              f"wherever they were without the notice: {got!r}",
                              all((part in got) == (part in before) for part in ("⚠ bypass", "ctx 8k", "waiting"))
                              and "⚠ bypass" in got and len(got) <= width)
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
                for first in (True, False):
                    bar.set_notice(HINT, 30, first=first)
                    await pilot.pause(0.05)
                    got = _drawn(bar)
                    ctx.check(f"every part as before, then the notice (a click's line: {first}): {got!r}",
                              got == f"{before} │ {HINT}")
    asyncio.run(body())


@test
def test_a_statusline_scripts_text_waits_while_a_cut_clicks_line_shows(ctx: Ctx):
    """A reader's finding on the first form of this build: the cut was fitted as if the line were the row's last part,
    then the `statusLine` script's text was drawn after the "…". The row as built was wider than the terminal, the
    terminal wrapped it by words, and the cut word left the one visible row: "... │ Click: show", no name, no "…"."""
    async def body():
        with _Env():
            for width in (100, 120):
                app = _app()
                async with app.run_test(size=(width, 30)) as pilot:
                    await pilot.pause(0.1)
                    bar = app.status_bar
                    bar.model = "ol:a-made-up-model:30b-gpu"
                    bar.cwd = "~/project/" + FOLDER
                    bar.permission_pending = True
                    bar.set_statusline_text(SCRIPT)
                    bar.set_notice(None)
                    await pilot.pause(0.05)
                    before = _built(bar)
                    ctx.check(f"{width}: with no notice the script's text ends the row: {before!r}",
                              before.endswith(f"│ {SCRIPT} "))
                    for notice in (LONG_HINT, REASON):
                        bar.set_notice(notice, 30, first=True)
                        await pilot.pause(0.05)
                        built, got = _built(bar), _drawn(bar)
                        ctx.check(f"{width}: the row as built is no wider than the terminal: {cell_len(built)}",
                                  cell_len(built) <= width)
                        shown = got.rsplit("│", 1)[1].strip()
                        ctx.check(f"{width}: the line is cut at the row's last cell, ending in an ellipsis: {got!r}",
                                  got.endswith("…") and cell_len(got) == width and len(shown) > 16
                                  and notice.startswith(shown[:-1]))
                        ctx.check(f"{width}: the script's text waits: {got!r}", SCRIPT not in built)
                        ctx.check(f"{width}: the keys of the permission stay: {got!r}", KEYS in got)
                    bar.set_notice(None)
                    await pilot.pause(0.05)
                    ctx.check(f"{width}: the line gone, the row is as it was: {_built(bar)!r}", _built(bar) == before)
            app = _app()
            async with app.run_test(size=(230, 30)) as pilot:
                await pilot.pause(0.1)
                bar = app.status_bar
                bar.model = MODEL
                bar.cwd = "~/project/" + FOLDER
                bar.set_statusline_text(SCRIPT)
                bar.set_notice(None)
                await pilot.pause(0.05)
                before = _built(bar)
                bar.set_notice(HINT, 30, first=True)
                await pilot.pause(0.05)
                built = _built(bar)
                head = before[:-len(f"│ {SCRIPT} ")]
                ctx.check(f"a row with room for both: every part as before, the line, then the script's text: {built!r}",
                          built == f"{head}│ {HINT} │ {SCRIPT} " and cell_len(built) <= 230)
                # a script's text too long to stand beside the line: it waits although the line is whole
                bar.set_statusline_text("branch " + "x" * 150)
                await pilot.pause(0.05)
                built = _built(bar)
                ctx.check(f"a script's text the row cannot hold beside the line waits: {built!r}",
                          built.endswith(f"│ {HINT} ") and "branch x" not in built and cell_len(built) <= 230)
    asyncio.run(body())


@test
def test_nothing_gives_way_for_a_line_that_could_not_be_read(ctx: Ctx):
    """A reader's point: in a row that the parts never given up already fill (a permission that waits, "needs you",
    the live clock), the first form still gave up the meter, the cost and the folder and cut the label to 4, then drew
    no line or a stub of three letters. Now the row is either the row with a readable line, or the row as it was."""
    async def body():
        with _Env():
            kinds = set()
            for width in range(60, 201, 10):
                app = _app()
                async with app.run_test(size=(width, 30)) as pilot:
                    await pilot.pause(0.1)
                    bar = app.status_bar
                    _busy(bar)
                    bar.permission_pending = True
                    bar.needs_you_count = 3
                    bar._refresh_display()
                    await pilot.pause(0.05)
                    before = _built(bar)
                    for notice in (HINT, REASON):
                        bar.set_notice(notice, 30, first=True)
                        await pilot.pause(0.05)
                        built = _built(bar)
                        tail = built.rsplit("│", 1)[1].strip()
                        whole = built.endswith(f"│ {notice} ")
                        cut = tail.endswith("…") and notice.startswith(tail[:-1]) and cell_len(tail) >= 16
                        if whole or cut:
                            kinds.add("line")
                            ctx.check(f"{width}: a line that shows stays inside the row: {cell_len(built)}",
                                      cell_len(built) <= width)
                            ctx.check(f"{width}: the keys, 'needs you' and the mode stay: {built!r}",
                                      KEYS in built and "needs you · 3" in built and "bypass" in built)
                        else:
                            kinds.add("none")
                            ctx.check(f"{width}: no readable line: the row is as it was, nothing given up: {built!r}",
                                      _same_but_the_clock(built, before))
                        bar.set_notice(None)
                        await pilot.pause(0.05)
            ctx.check(f"both kinds of row were met between 60 and 200 columns: {sorted(kinds)}",
                      kinds == {"line", "none"})
    asyncio.run(body())


def _same_but_the_clock(a: str, b: str) -> bool:
    """Two rows that differ at most in the live clock's own cells (its frame and its seconds move while a test runs)."""
    import re
    clock = re.compile(r"\S waiting [0-9]+ s")  # its frame, the word, its seconds: "⠋ waiting 0 s"
    return "waiting" in a and clock.sub("<clock>", a) == clock.sub("<clock>", b)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
