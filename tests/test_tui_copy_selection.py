"""tests.test_tui_copy_selection -- Halo 3.6.0.6 package C (the owner, 2026-11-20: "Copying from the session barely
works!"). A real mouse drag through Textual's pilot (press, move, release) over the transcript, then what reached the
clipboard function. The older copy tests set a selection on a SystemNote by hand and never dragged inside a reply,
which is why they passed while every drag over an answer copied the LAST answer.

The contract:
  * the words dragged over are the words copied: inside a reply (its Markdown blocks have no `copy_text`, so
    Textual's own text for the dragged range is used), from a paragraph into a code block (indentation and line
    breaks kept), one word of a one-line row (judged by rows AND columns); a drag over a whole widget copies its
    SOURCE; Ctrl+C with nothing selected copies the last reply and says so;
  * a drag copies at once when the mouse is let go ("Copied the selection (N characters)"), once per selection; a
    plain click copies nothing; Ctrl+C copies the same selection again and never arms the quit window;
  * a click on a transcript card leaves the keyboard in the chat box; Tab and the card's own keys still work;
  * 3.6.0.36 point 4: a plain click on a full path anywhere in the transcript asks the file manager to show it (a
    stand-in: never a real file manager), a path that cannot be shown gets one quiet status line, a drag over a path
    stays a copy.
"""
from __future__ import annotations

TIER = "full"  # a TUI pilot (Textual run_test): the full tier

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent

test, TESTS = new_registry()

REPLY_ONE = ("First answer ALPHA-ONE with some words.\n\n"
             "```python\ndef hello():\n    # KEEP-INDENT\n    return 1\n```")
REPLY_TWO = "SECOND-REPLY only, the last one."


class _Env:
    """A scoped state dir and a clipboard sink in place of the system's clipboard program."""

    def __init__(self, lands: bool = True):
        self._saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")}
        self.dir = tempfile.mkdtemp(prefix="copysel-")
        os.environ["BRIDGE_TEST_HOME"] = self.dir
        os.environ["BRIDGE_STATE_DIR"] = self.dir
        import halo_harness.tui.clipboard as clipboard_mod
        self.sink: list = []
        self._clip = clipboard_mod
        self._real = clipboard_mod.copy_via_external_tool
        self._real_trusted = clipboard_mod.osc52_trusted
        clipboard_mod.copy_via_external_tool = lambda text, **kw: (self.sink.append(text) or lands)
        clipboard_mod.osc52_trusted = lambda *a, **kw: False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._clip.copy_via_external_tool = self._real
        self._clip.osc52_trusted = self._real_trusted
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


def _run(coro):
    return asyncio.run(coro)


def _app():
    from halo_harness.testing.fake_controller import FakeController
    from halo_harness.tui.app import BridgeApp
    fake = FakeController()
    return fake, BridgeApp(fake, cwd=str(REPO_DIR))


def _capture(app) -> list:
    notices: list = []
    app.notify = lambda msg, **kw: notices.append(msg)
    return notices


def _full_text(widget) -> str:
    from textual.selection import SELECT_ALL
    got = widget.get_selection(SELECT_ALL)
    return got[0] if got else ""


def _leaf_with(root, word: str):
    """The innermost widget under `root` (or `root` itself) whose drawn text holds `word`."""
    found = None
    for w in [root, *root.walk_children()]:
        if w.region.height and word in _full_text(w):
            found = w
    return found


def _cell(widget, word: str, *, end: bool = False) -> "tuple[int, int]":
    """The screen cell of the first (or, with end=True, the last) character of `word` in `widget`'s drawn text."""
    text = _full_text(widget)
    at = text.index(word) + (len(word) - 1 if end else 0)
    line = text.count("\n", 0, at)
    col = at - (text.rfind("\n", 0, at) + 1)
    region = widget.content_region
    return region.x + col, region.y + line


async def _drag(pilot, start, end) -> None:
    await pilot.mouse_down(offset=start)
    await pilot.hover(offset=((start[0] + end[0]) // 2, start[1]))
    await pilot.hover(offset=end)
    await pilot.mouse_up(offset=end)
    await pilot.pause(0.1)


async def _two_replies(app, pilot):
    """Ask, answer, ask, answer -- the second answer is the LAST one. Returns the two AssistantText widgets."""
    from halo_harness.tui.widgets.transcript import AssistantText
    await pilot.pause(0.2)
    await app.transcript.add_user("ASK-ONE please")
    await app.transcript.append_text(1, 0, REPLY_ONE)
    await app.transcript.add_user("ASK-TWO")
    await app.transcript.append_text(2, 0, REPLY_TWO)
    replies = []
    for _ in range(60):
        await pilot.pause(0.05)
        replies = [w for w in app.transcript.widgets_in_order() if isinstance(w, AssistantText)]
        if len(replies) == 2 and _leaf_with(replies[0], "KEEP-INDENT") and _leaf_with(replies[1], "SECOND-REPLY"):
            break
    return replies


# ---- entry 1: the dragged words are the copied words ------------------------------------------------------------


@test
def test_a_drag_over_words_of_an_earlier_reply_copies_those_words(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                await _drag(pilot, _cell(para, "ALPHA-ONE"), _cell(para, "with some", end=True))
                env.sink.clear()
                notices = _capture(app)
                await pilot.press("ctrl+c")
                await app.workers.wait_for_complete()
                ctx.check(f"Ctrl+C copied the dragged words, got {env.sink}", env.sink == ["ALPHA-ONE with some"])
                ctx.check(f"not the last reply, got {env.sink}", not any("SECOND-REPLY" in s for s in env.sink))
                ctx.check(f"the toast names the selection, got {notices}",
                          "Copied the selection (19 characters)" in notices)
                ctx.check("a selection copy does not arm the quit window", app._ctrl_c_deadline is None)
    _run(body())


@test
def test_a_drag_from_a_paragraph_into_the_code_keeps_indentation(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                code = _leaf_with(first, "KEEP-INDENT")
                # Across widgets Textual's end cell is exclusive (its highlight shows the same range): let go one
                # cell past the word, as a person does.
                end_x, end_y = _cell(code, "KEEP-INDENT", end=True)
                await _drag(pilot, _cell(para, "ALPHA-ONE"), (end_x + 1, end_y))
                got = app._selected_transcript_text() or ""
                ctx.check(f"starts at the dragged word, got {got!r}", got.startswith("ALPHA-ONE with some words."))
                ctx.check(f"the code keeps its line break and indentation, got {got!r}",
                          "def hello():\n    # KEEP-INDENT" in got)
                ctx.check(f"nothing past the drag, got {got!r}", "return 1" not in got and "SECOND" not in got)
    _run(body())


@test
def test_a_drag_over_one_word_of_a_one_line_row_copies_that_word(ctx: Ctx):
    async def body():
        with _Env():
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                await _two_replies(app, pilot)
                from halo_harness.tui.widgets.transcript import UserMessage
                row = [w for w in app.transcript.widgets_in_order() if isinstance(w, UserMessage)][0]
                await _drag(pilot, _cell(row, "please"), _cell(row, "please", end=True))
                got = app._selected_transcript_text()
                ctx.check(f"just the word, got {got!r}", got == "please")
    _run(body())


@test
def test_a_drag_over_a_whole_reply_copies_its_source(ctx: Ctx):
    from textual.selection import SELECT_ALL

    async def body():
        with _Env():
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                code = _leaf_with(first, "KEEP-INDENT")
                start = _cell(para, "First")
                last_line = _full_text(code).splitlines()[-1]
                end = _cell(code, last_line, end=True)
                await _drag(pilot, start, (end[0] + 3, end[1]))
                got = app._selected_transcript_text()
                ctx.check(f"the reply's markdown source, got {got!r}", got == REPLY_ONE)
                # A whole one-line row: its source, without the drawn prompt arrow.
                from halo_harness.tui.widgets.transcript import UserMessage
                row = [w for w in app.transcript.widgets_in_order() if isinstance(w, UserMessage)][1]
                app.screen.selections = {row: SELECT_ALL}
                ctx.check(f"a whole row is its source, got {app._selected_transcript_text()!r}",
                          app._selected_transcript_text() == "ASK-TWO")
    _run(body())


@test
def test_ctrl_c_with_nothing_selected_says_it_copied_the_last_reply(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                await _two_replies(app, pilot)
                notices = _capture(app)
                await pilot.press("ctrl+c")
                await app.workers.wait_for_complete()
                ctx.check(f"the last reply, got {env.sink}", env.sink == [REPLY_TWO])
                ctx.check(f"the toast says so, got {notices}",
                          f"Copied the last reply ({len(REPLY_TWO)} characters)" in notices)
                ctx.check("this press arms the quit window", app._ctrl_c_deadline is not None)
    _run(body())


# ---- entry 2: a drag copies when the mouse is let go -------------------------------------------------------------


@test
def test_letting_go_of_a_drag_copies_the_words_at_once(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                notices = _capture(app)
                await _drag(pilot, _cell(para, "ALPHA-ONE"), _cell(para, "with some", end=True))
                await app.workers.wait_for_complete()
                ctx.check(f"no key pressed, the words reached the clipboard, got {env.sink}",
                          env.sink == ["ALPHA-ONE with some"])
                ctx.check(f"the toast says so, got {notices}", "Copied the selection (19 characters)" in notices)
                ctx.check("the selection stays drawn", bool(app.screen.selections))
                # The same selection reported again (a second mouse-up that changed nothing) is not copied again.
                from textual import events
                app.screen.post_message(events.TextSelected())
                await pilot.pause(0.1)
                await app.workers.wait_for_complete()
                ctx.check(f"copied once, got {env.sink}", env.sink == ["ALPHA-ONE with some"])
                # Ctrl+C copies the same words again and never arms the quit window.
                await pilot.press("ctrl+c")
                await app.workers.wait_for_complete()
                ctx.check(f"Ctrl+C copies it again, got {env.sink}",
                          env.sink == ["ALPHA-ONE with some", "ALPHA-ONE with some"])
                ctx.check("no quit window", app._ctrl_c_deadline is None)
                # A new drag over the very same words copies again (the clipboard may hold something else by now:
                # seen in a real qterminal, where the second drag left the old clipboard).
                await _drag(pilot, _cell(para, "ALPHA-ONE"), _cell(para, "with some", end=True))
                await app.workers.wait_for_complete()
                ctx.check(f"the same drag again copies again, got {env.sink}", env.sink == ["ALPHA-ONE with some"] * 3)
    _run(body())


@test
def test_a_plain_click_copies_nothing_and_says_nothing(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                notices = _capture(app)
                at = _cell(para, "ALPHA-ONE")
                await pilot.mouse_down(offset=at)
                await pilot.mouse_up(offset=at)
                await pilot.pause(0.1)
                await app.workers.wait_for_complete()
                ctx.check(f"nothing copied, got {env.sink}", env.sink == [])
                ctx.check(f"nothing said about a copy, got {notices}", not any("opied" in m for m in notices))
    _run(body())


@test
def test_a_drag_with_no_clipboard_program_says_the_fix_once(ctx: Ctx):
    async def body():
        with _Env(lands=False) as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                notices: list = []
                app.notify = lambda msg, **kw: notices.append((msg, kw.get("severity")))
                await _drag(pilot, _cell(para, "ALPHA-ONE"), _cell(para, "with some", end=True))
                await app.workers.wait_for_complete()
                from textual import events
                app.screen.post_message(events.TextSelected())
                await pilot.pause(0.1)
                await app.workers.wait_for_complete()
                failures = [m for m, s in notices if s == "error" and "Copy FAILED" in m]
                ctx.check(f"one failure line naming the fix, got {notices}", len(failures) == 1)
                saved = Path(env.dir) / "clipboard.txt"
                ctx.check(f"the text was saved to {saved}",
                          saved.is_file() and saved.read_text(encoding="utf-8") == "ALPHA-ONE with some")
    _run(body())


# ---- entry 3: a click on a card leaves the keyboard in the chat box ----------------------------------------------


@test
def test_a_click_on_a_tool_card_leaves_the_keys_in_the_chat_box(ctx: Ctx):
    async def body():
        with _Env() as env:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                await _two_replies(app, pilot)
                from halo_harness.tui.widgets.cards import PagerScreen, ToolCard
                card = ToolCard(tool_use_id="t-1", header="⏺ Read(notes.txt)")
                await app.transcript.mount_tool_card(card)
                card.set_result(ok=True, summary="1 line", content="NOTE-LINE-1 plain")
                await pilot.pause(0.2)
                await pilot.click(card)
                await pilot.pause(0.1)
                for key in ("slash", "c", "o", "p", "y"):
                    await pilot.press(key)
                await pilot.pause(0.1)
                ctx.check(f"the chat box holds /copy, got {app.prompt_input.text!r}", app.prompt_input.text == "/copy")
                ctx.check(f"no pager was opened, got {type(app.screen).__name__}",
                          not isinstance(app.screen, PagerScreen))
                # The keyboard path is unchanged: a card that has the focus still takes its own keys.
                env.sink.clear()
                card.focus()
                await pilot.pause(0.05)
                await pilot.press("y")
                await app.workers.wait_for_complete()
                ctx.check(f"y on a card reached by the keyboard copies it, got {env.sink}",
                          len(env.sink) == 1 and "NOTE-LINE-1" in env.sink[0])
    _run(body())


@test
def test_no_transcript_card_takes_the_focus_on_a_click(ctx: Ctx):
    from halo_harness.tui.widgets import cards, eyes_card, lane_offer, preflight_card, review_cards
    classes = [cards.ToolCard, cards.PermissionCard, cards.QuestionCard, cards.PlanCard, cards.ApprovalCard,
               cards.EffortCard, cards.RewindCard, eyes_card.EyesCard, preflight_card.PreflightCard,
               lane_offer.LaneOfferCard, review_cards.ReviewCard]
    for cls in classes:
        ctx.check(f"{cls.__name__} can still take the focus from the keyboard", cls.can_focus is True)
        ctx.check(f"{cls.__name__} does not take it on a click", cls.FOCUS_ON_CLICK is False)


# ---- 3.6.0.36 point 5: a click gives the typing cursor back -----------------------------------------------------


@test
def test_a_click_on_the_transcript_leaves_the_keys_in_the_chat_box(ctx: Ctx):
    from halo_harness.tui.widgets.pending_dock import PendingDock
    from halo_harness.tui.widgets.transcript import Transcript
    for cls in (Transcript, PendingDock):
        ctx.check(f"{cls.__name__} can still take the focus from the keyboard", cls.can_focus is True)
        ctx.check(f"{cls.__name__} does not take it on a click", cls.FOCUS_ON_CLICK is False)

    async def body():
        with _Env():
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                para = _leaf_with(first, "ALPHA-ONE")
                app.prompt_input.focus()
                await pilot.pause(0.05)
                await pilot.click(offset=_cell(para, "ALPHA-ONE"))
                await pilot.pause(0.1)
                ctx.check(f"the chat box keeps the keys, got {app.focused!r}", app.focused is app.prompt_input)
                for key in ("slash", "c", "o", "p", "y"):
                    await pilot.press(key)
                await pilot.pause(0.1)
                ctx.check(f"the chat box holds /copy, got {app.prompt_input.text!r}", app.prompt_input.text == "/copy")
    _run(body())


@test
def test_a_click_anywhere_on_the_typing_box_gives_it_the_keys(ctx: Ctx):
    """Every place of the box (the line above it, the prompt sign, every row far left, middle, far right), the box 1
    and 3 rows tall, the terminal 80 and 200 wide, each after the transcript took the keys: the box has them again;
    a click that was not on the text puts the cursor at the end of the text."""
    async def body():
        with _Env():
            for size in ((80, 24), (200, 40)):
                for draft in ("", "hello", "a\nb\nc"):
                    _fake, app = _app()
                    async with app.run_test(size=size) as pilot:
                        await pilot.pause(0.2)
                        box = app.prompt_input
                        box.text = draft
                        await pilot.pause(0.1)
                        row = app.query_one("#prompt-row").region
                        glyph = app.query_one("#prompt-glyph").region
                        area = box.content_region
                        places = {"the line above": (row.x + size[0] // 2, row.y),
                                  "the line above, far right": (row.right - 1, row.y),
                                  "the prompt sign": (glyph.x, area.y),
                                  "far left of the first row": (area.x, area.y),
                                  "the middle of the first row": (area.x + area.width // 2, area.y),
                                  "far right of the first row": (area.right - 1, area.y),
                                  "the middle of the last row": (area.x + area.width // 2, area.bottom - 1),
                                  "far right of the last row": (area.right - 1, area.bottom - 1)}
                        for name, at in places.items():
                            app.transcript.focus()
                            await pilot.pause(0.05)
                            await pilot.click(offset=at)
                            await pilot.pause(0.05)
                            where = f"{size[0]}x{size[1]}, draft {draft!r}, {name} {at}"
                            ctx.check(f"{where}: the box has the keys, got {app.focused!r}", app.focused is box)
                            ctx.check(f"{where}: the cursor shows again (no selection left open)", not box._selecting)
                            if not (draft and name == "far left of the first row"):
                                ctx.check(f"{where}: the cursor is at the end of the text, got {box.cursor_location}",
                                          box.cursor_location == box.document.end)
                        await pilot.press("z")
                        await pilot.pause(0.05)
                        ctx.check(f"{size}, draft {draft!r}: a key types into the box, got {box.text!r}",
                                  box.text.endswith("z"))
    _run(body())


# ---- 3.6.0.36 point 4: a click on a full path shows its folder in the file manager --------------------------------
# The owner: "when halo gives a full path of a deliverable or file, can it launch the file explorer when clicked and go
# to the folder that hosts that file?" The file manager is never started here: `reveal.reveal` is a stand-in.


class _Reveal:
    """`halo_harness.reveal.reveal` replaced: records each path asked for and answers `answer` (None: the real
    answer, with the program's start replaced, so nothing is ever started)."""

    def __init__(self, answer: "str | None" = ""):
        import halo_harness.reveal as reveal_mod
        self.mod, self.real, self.answer = reveal_mod, reveal_mod.reveal, answer
        self.asked: list = []
        self.started: list = []

    def __enter__(self):
        def stand_in(path, **kw):
            self.asked.append(str(path))
            if self.answer is not None:
                return self.answer
            return self.real(path, start=lambda argv, **k: self.started.append(argv))
        self.mod.reveal = stand_in
        return self

    def __exit__(self, *exc):
        self.mod.reveal = self.real
        return False


def _cell_at_text(app, widget, col: int, line: int = 0) -> "tuple[int, int]":
    """The screen cell where Textual draws character `col` of line `line` of `widget`'s text (wrapping included)."""
    from textual.geometry import Offset
    area = widget.content_region
    for y in range(area.y, area.bottom):
        for x in range(area.x, area.right):
            w, off = app.screen.get_widget_and_offset_at(x, y)
            if w is widget and off == Offset(col, line):
                return x, y
    raise AssertionError(f"character {col} of line {line} is not drawn in {widget!r}")


def _long_file() -> str:
    """A file whose full path is longer than a 100-column terminal is wide (its reply wraps it over rows)."""
    base = Path(tempfile.mkdtemp(prefix="reveal-"))
    deep = base / ("folder-with-a-rather-long-name-" + "one" * 8) / ("folder-with-a-rather-long-name-" + "two" * 8)
    deep.mkdir(parents=True)
    (deep / "deliverable-report-final.md").write_text("x", encoding="utf-8")
    return str(deep / "deliverable-report-final.md")


@test
def test_a_click_on_a_full_path_anywhere_in_the_transcript_shows_it_in_the_file_manager(ctx: Ctx):
    """A reply's text, inline code, a code block, a path wrapped over rows, a tool card's head and body, a note: a
    plain click on the path asks the file manager to show exactly that path; the keys stay in the chat box, nothing
    is copied, nothing is said."""
    path = str(REPO_DIR / "halo_harness" / "reveal.py")
    long_path = _long_file()
    async def body():
        with _Env() as env, _Reveal() as rv:
            _fake, app = _app()
            async with app.run_test(size=(100, 60)) as pilot:
                await pilot.pause(0.2)
                await app.transcript.add_user("ASK")
                await app.transcript.append_text(1, 0, f"Wrote PLAIN-AT {path}.\n\nINLINE-AT `{path}` here.\n\n"
                                                       f"```\n{path}\n```\n\nWRAPPED-AT {long_path} end")
                from halo_harness.tui.widgets.cards import ToolCard
                card = ToolCard(tool_use_id="t-1", header=f"⏺ Write({path})")
                await app.transcript.mount_tool_card(card)
                card.set_result(ok=True, summary="1 line", content=f"BODY-AT {path}")
                note = await app.transcript.add_note(f"NOTE-AT {path}")
                await pilot.pause(0.3)
                reply = [w for w in app.transcript.widgets_in_order() if type(w).__name__ == "AssistantText"][0]
                code = [w for w in [reply, *reply.walk_children()]
                        if w.region.height and _full_text(w).strip() == path][-1]
                wrapped = _leaf_with(reply, "WRAPPED-AT")
                head = f"⏺ Write({path})"
                places = {"a reply's text": (_leaf_with(reply, "PLAIN-AT"), len("Wrote PLAIN-AT ") + 3, 0, path),
                          "inline code": (_leaf_with(reply, "INLINE-AT"), len("INLINE-AT ") + len(path) - 2, 0, path),
                          "a code block": (code, len(path) // 2, 0, path),
                          "a path wrapped over rows": (wrapped, len("WRAPPED-AT ") + len(long_path) - 3, 0, long_path),
                          "a tool card's head": (card, head.index(path) + 2, 0, path),
                          "a tool card's body": (card, len("  BODY-AT ") + 4, 2, path),
                          "a note": (note, len("NOTE-AT ") + len(path) - 1, 0, path)}
                cells = {name: _cell_at_text(app, w, col, line) for name, (w, col, line, _p) in places.items()}
                if wrapped is not None:
                    first = _cell_at_text(app, wrapped, len("WRAPPED-AT "))
                    ctx.check(f"the long path is drawn over two rows ({first} .. {cells['a path wrapped over rows']})",
                              cells["a path wrapped over rows"][1] > first[1])
                notices = _capture(app)
                # 3.6.0.39: a file name in a reply is no web link any more ("report.md" was "http://report.md"), and
                # no click reaches a web page or Textual's opener: every door is recorded here.
                import webbrowser
                from halo_harness import closing
                opened: list = []
                app.open_url = lambda url, **kw: opened.append(("app.open_url", url))
                saved_doors = (webbrowser.open, closing.open_url)
                webbrowser.open = lambda url, *a, **kw: opened.append(("webbrowser.open", url))
                closing.open_url = lambda url: opened.append(("closing.open_url", url)) or True
                try:
                    for name, (_w, _col, _line, want) in places.items():
                        rv.asked.clear()
                        await pilot.click(offset=cells[name])
                        await pilot.pause(0.05)
                        await app.workers.wait_for_complete()
                        ctx.check(f"{name}: the file manager was asked for {want!r}, got {rv.asked}",
                                  rv.asked == [want])
                        ctx.check(f"{name}: the keys stay in the chat box, got {app.focused!r}",
                                  app.focused is app.prompt_input)
                finally:
                    webbrowser.open, closing.open_url = saved_doors
                await app.workers.wait_for_complete()
                ctx.check(f"no web page was opened for a path, got {opened}", opened == [])
                ctx.check(f"nothing was copied, got {env.sink}", env.sink == [])
                ctx.check(f"nothing was said, got {notices} / {app.status_bar.notice_shown()!r}",
                          not notices and not app.status_bar.notice_shown())
                ctx.check(f"no other screen was opened, got {type(app.screen).__name__}", app.screen is app.screen_stack[0])
    _run(body())


@test
def test_a_click_on_a_path_that_cannot_be_shown_says_why_in_one_quiet_line(ctx: Ctx):
    """A path by its look that is not on this machine: the file manager is not started, the status bar says why.
    The same when the file manager cannot open here (no display, an SSH session): the reason is the line."""
    missing = str(Path(tempfile.mkdtemp(prefix="reveal-")) / "no-such-folder" / "gone-report.md")
    path = str(REPO_DIR / "halo_harness" / "reveal.py")
    async def body():
        with _Env():
            import halo_harness.reveal as reveal_mod
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                await pilot.pause(0.2)
                note = await app.transcript.add_note(f"GONE-AT {missing}")
                here = await app.transcript.add_note(f"HERE-AT {path}")
                await pilot.pause(0.2)
                notices = _capture(app)
                with _Reveal(None) as rv:
                    await pilot.click(offset=_cell_at_text(app, note, len("GONE-AT ") + 4))
                    await pilot.pause(0.05)
                    await app.workers.wait_for_complete()
                    shown = app.status_bar.notice_shown() or ""
                    ctx.check(f"the reveal was asked for the path as written, got {rv.asked}", rv.asked == [missing])
                    ctx.check(f"nothing was started, got {rv.started}", rv.started == [])
                    ctx.check(f"one line names the reason, got {shown!r}", reveal_mod.NOT_HERE in shown)
                with _Reveal("no window can open here (an SSH session)") as rv:
                    await pilot.click(offset=_cell_at_text(app, here, len("HERE-AT ") + 4))
                    await pilot.pause(0.05)
                    await app.workers.wait_for_complete()
                    shown = app.status_bar.notice_shown() or ""
                    ctx.check(f"the SSH reason is the line, got {shown!r}", "an SSH session" in shown)
                ctx.check(f"never a dialog, got {type(app.screen).__name__}", app.screen is app.screen_stack[0])
                ctx.check(f"never a toast, got {notices}", notices == [])
    _run(body())


@test
def test_a_click_on_ordinary_text_or_a_drag_over_a_path_shows_nothing(ctx: Ctx):
    """A click on words that are no path: nothing asked, nothing said. A drag over a path stays a copy."""
    path = str(REPO_DIR / "halo_harness" / "reveal.py")
    async def body():
        with _Env() as env, _Reveal() as rv:
            _fake, app = _app()
            async with app.run_test(size=(100, 50)) as pilot:
                first, _last = await _two_replies(app, pilot)
                note = await app.transcript.add_note(f"DRAG-AT {path} tail")
                await pilot.pause(0.2)
                notices = _capture(app)
                await pilot.click(offset=_cell(_leaf_with(first, "ALPHA-ONE"), "ALPHA-ONE"))
                await pilot.pause(0.05)
                await app.workers.wait_for_complete()
                ctx.check(f"a click on words asks nothing, got {rv.asked}", rv.asked == [])
                ctx.check(f"and says nothing, got {notices} / {app.status_bar.notice_shown()!r}",
                          not notices and not app.status_bar.notice_shown())
                start = len("DRAG-AT ")
                await _drag(pilot, _cell_at_text(app, note, start), _cell_at_text(app, note, start + len(path) - 1))
                from textual import events
                app.screen.post_message(events.TextSelected())
                await pilot.pause(0.1)
                await app.workers.wait_for_complete()
                ctx.check(f"a drag over a path asks the file manager nothing, got {rv.asked}", rv.asked == [])
                ctx.check(f"a drag over a path copies it, got {env.sink}", env.sink and path in env.sink[-1])
    _run(body())


@test
def test_which_path_a_clicked_line_holds_at_the_clicked_character(ctx: Ctx):
    """The pattern (a drive path with either slash, a POSIX path from "/", "~/..."), the candidate that covers the
    clicked character, the longest that names something that exists (a path with spaces), trailing punctuation off."""
    from halo_harness.tui.path_click import path_at
    there = {"C:\\w\\out.txt", "C:/w/out.txt", "/srv/data/x.md", "~/notes/a.md", "C:\\Program Files\\App\\a.txt",
             "C:\\w", "C:\\w\\out.txt."}  # Windows answers "exists" with a trailing dot too
    target = (lambda text: Path(text) if text in there else None)
    cases = [("Wrote C:\\w\\out.txt.", "out", ("C:\\w\\out.txt", True)),
             ("⏺ Write(C:/w/out.txt)", "out", ("C:/w/out.txt", True)),
             ("see /srv/data/x.md, then", "data", ("/srv/data/x.md", True)),
             ("open ~/notes/a.md now", "notes", ("~/notes/a.md", True)),
             ("in C:\\Program Files\\App\\a.txt here", "App", ("C:\\Program Files\\App\\a.txt", True)),
             ("Wrote C:\\w\\gone.txt", "gone", ("C:\\w\\gone.txt", False)),
             ("plain words here", "words", (None, False)),
             ("go to https://example.com/a/b now", "example", (None, False)),
             ("this and/or that", "/or", (None, False)),
             ("type /help to see", "help", (None, False)),
             ("C:\\w\\out.txt done", "done", (None, False))]
    for line, word, want in cases:
        got = path_at(line, line.index(word) + 1, target=target)
        ctx.check(f"{line!r} clicked in {word!r}: want {want}, got {got}", got == want)
    # A reply's Markdown eats the backslash before a name that begins with punctuation ("\_temp", "\.config", "\-old"
    # read as an escaped character): the path is DRAWN without it. The click finds the path that is on disk (seen on
    # the Windows CI runner, whose temp folder is D:\a\_temp).
    disk = {"D:\\", "D:\\a", "D:\\a\\_temp", "D:\\a\\_temp\\.cfg", "D:\\a\\_temp\\.cfg\\my-report.md", "D:\\a\\_temp\\x-y",
            "D:\\a\\_temp\\x-y\\out.md"}
    asked: list = []

    def on_disk(text):
        asked.append(text)
        return Path(text) if text in disk else None
    for line, word, want in (("Wrote D:\\a_temp.cfg\\my-report.md.", "report", ("D:\\a\\_temp\\.cfg\\my-report.md", True)),
                             ("see D:\\a_temp\\x-y\\out.md now", "out", ("D:\\a\\_temp\\x-y\\out.md", True)),
                             ("Wrote D:\\a_temp.cfg\\gone.md", "gone", ("D:\\a_temp.cfg\\gone.md", False)),
                             ("Wrote Q:\\a_temp.cfg\\my-report.md", "report", ("Q:\\a_temp.cfg\\my-report.md", False))):
        asked.clear()
        got = path_at(line, line.index(word) + 1, target=on_disk)
        ctx.check(f"{line!r} clicked in {word!r}: want {want}, got {got} after {len(asked)} looks", got == want and len(asked) < 80)
    ctx.check(f"a drive that is not there is asked about, never searched, got {asked}", len(asked) <= 6)
    for line, word, want in (("see /srv_data/x.md, then", "x.md", ("/srv_data/x.md", False)),):
        got = path_at(line, line.index(word) + 1, target=target)
        ctx.check(f"a POSIX path is never changed (no backslash was there to eat): {line!r}, got {got}", got == want)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
