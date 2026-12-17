"""tests.test_tui_path_click -- 3.6.0.39, the terminal half of "click a file in the chat" (Textual's Pilot).

The owner: "I want to click on files in the chat of halo harness and then it open a browser to where that file is. So
tired of copying locations. It should work for Linux Kali, macOS, and windows".

  * a click on a short name (a path from the session's folder, a file name, with or without `:12`) in a reply's text,
    inline code, a code block, a Grep row and a note shows it from the session's folder; a word that is no file asks
    nothing and says nothing; a file name in a reply is no web link;
  * a link of a reply never reaches an opener: a web address goes through Halo's door, any other address is a path
    (X1, security);
  * resting the pointer on a file says it can be clicked, in the status bar, never over another notice, never while
    the pointer moves; a slow file manager never holds the keys; a double click opens one window; a drag still copies.
The file manager is never started here: `reveal.reveal` is a stand-in (or the real one with every start replaced).
"""
from __future__ import annotations

TIER = "full"  # a TUI pilot (Textual run_test): the full tier

import asyncio
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from halo_harness.tui import path_click  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.test_tui_copy_selection import _cell_at_text, _drag, _Env, _full_text, _leaf_with  # noqa: E402

test, TESTS = new_registry()


def _project() -> Path:
    base = Path(tempfile.mkdtemp(prefix="click-proj-"))
    (base / "src").mkdir()
    (base / "src" / "app.py").write_text("x", encoding="utf-8")
    (base / "report.md").write_text("x", encoding="utf-8")
    (base / "README.md").write_text("x", encoding="utf-8")
    (base / "app.py").write_text("x", encoding="utf-8")
    (base / "tool.bat").write_text("x", encoding="utf-8")
    return base


def _app(cwd: Path):
    from halo_harness.testing.fake_controller import FakeController
    from halo_harness.tui.app import BridgeApp
    return BridgeApp(FakeController(), cwd=str(cwd))


class _Desktop:
    """Surroundings in which a window may open, whatever the suite itself runs in (an SSH session, a runner with no
    display, HALO_NO_BROWSER set): the three marks Halo reads are taken away and, on Linux with no display named, a
    made-up Wayland display is named. Nothing opens: the doors are stand-ins. Everything is put back at the end."""
    MARKS = ("HALO_NO_BROWSER", "SSH_CONNECTION", "SSH_TTY", "DISPLAY", "WAYLAND_DISPLAY")

    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in self.MARKS}
        for k in self.MARKS[:3]:
            os.environ.pop(k, None)
        if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            os.environ["WAYLAND_DISPLAY"] = "test-desktop"
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


class _Doors:
    """Every way a click could reach a program, recorded: reveal.reveal (a stand-in answering `answer`, or `call`),
    reveal.target_in (counted, then the real one), closing.open_url, webbrowser.open, os.startfile, App.open_url."""

    def __init__(self, app, answer: str = "", call=None, wait_s: float = 0.0):
        import webbrowser
        from halo_harness import closing, reveal
        self.app, self.answer, self.call, self.wait_s = app, answer, call, wait_s
        self.mods = (reveal, closing, webbrowser)
        self.asked: list = []
        self.looks: list = []
        self.opened: list = []
        self.lock = threading.Lock()

    def __enter__(self):
        reveal, closing, webbrowser = self.mods
        self.saved = (reveal.reveal, reveal.target_in, closing.open_url, webbrowser.open,
                      getattr(os, "startfile", None), self.app.open_url)
        real_target_in = self.saved[1]

        def stand_in(path, **kw):
            with self.lock:
                self.asked.append((str(path), kw.get("base")))
            if self.wait_s:
                time.sleep(self.wait_s)
            return self.call(path, **kw) if self.call is not None else self.answer

        def counted(text, base):
            with self.lock:
                self.looks.append(str(text))
            return real_target_in(text, base)
        reveal.reveal, reveal.target_in = stand_in, counted
        closing.open_url = lambda url: self.opened.append(("closing.open_url", url)) or True
        webbrowser.open = lambda url, *a, **k: self.opened.append(("webbrowser.open", url)) or True
        if self.saved[4] is not None:
            os.startfile = lambda *a, **k: self.opened.append(("os.startfile", a))
        self.app.open_url = lambda url, **k: self.opened.append(("app.open_url", url))
        return self

    def __exit__(self, *exc):
        reveal, closing, webbrowser = self.mods
        reveal.reveal, reveal.target_in, closing.open_url, webbrowser.open = self.saved[:4]
        if self.saved[4] is not None:
            os.startfile = self.saved[4]
        return False

    def programs(self) -> list:
        return [o for o in self.opened if o[0] != "closing.open_url"]


def _word_cell(app, widget, word: str, k: int = 1) -> "tuple[int, int]":
    """The screen cell of character `k` of `word` in `widget`'s drawn text."""
    lines = _full_text(widget).split("\n")
    for i, line in enumerate(lines):
        if word in line:
            return _cell_at_text(app, widget, line.index(word) + k, i)
    raise AssertionError(f"{word!r} is not drawn in {widget!r}: {lines}")


async def _reply(app, pilot, text: str):
    from halo_harness.tui.widgets.transcript import AssistantText
    await app.transcript.add_user("ASK")
    await app.transcript.append_text(1, 0, text)
    for _ in range(60):
        await pilot.pause(0.05)
        got = [w for w in app.transcript.widgets_in_order() if isinstance(w, AssistantText)]
        if got and _leaf_with(got[-1], text.split()[0]):
            return got[-1]
    raise AssertionError("the reply was not drawn")


async def _click(app, pilot, cell, times: int = 1):
    await pilot.click(offset=cell, times=times)
    await pilot.pause(0.05)
    await app.workers.wait_for_complete()


@test
def test_a_click_on_a_short_name_shows_it_from_the_sessions_folder(ctx: Ctx):
    proj = _project()

    async def body():
        with _Env() as env:
            app = _app(proj)
            async with app.run_test(size=(110, 60)) as pilot:
                await pilot.pause(0.2)
                reply = await _reply(app, pilot, "PLAIN-AT Wrote report.md and see src/app.py:12 here.\n\n"
                                                 "INLINE-AT `src/app.py` code.\n\n```\nFENCE-AT src/app.py:3\n```")
                from halo_harness.tui.widgets.cards import ToolCard
                card = ToolCard(tool_use_id="t-1", header="⏺ Grep(import)")
                await app.transcript.mount_tool_card(card)
                card.set_result(ok=True, summary="1 match", content="src/app.py:12:import os")
                note = await app.transcript.add_note("NOTE-AT README.md is there")
                await pilot.pause(0.3)
                code = [w for w in [reply, *reply.walk_children()]
                        if w.region.height and _full_text(w).strip().startswith("FENCE-AT")][-1]
                plain = _leaf_with(reply, "PLAIN-AT")
                places = {"a file name in a reply": (plain, "report.md", 3, "report.md"),
                          "a path with its line, clicked on the line": (plain, "src/app.py:12", 11, "src/app.py"),
                          "inline code": (_leaf_with(reply, "INLINE-AT"), "src/app.py", 2, "src/app.py"),
                          "a code block": (code, "src/app.py:3", 4, "src/app.py"),
                          "a Grep row": (card, "src/app.py:12:import", 5, "src/app.py"),
                          "a note": (note, "README.md", 2, "README.md")}
                with _Doors(app) as doors:
                    for name, (w, word, k, want) in places.items():
                        doors.asked.clear()
                        await _click(app, pilot, _word_cell(app, w, word, k))
                        ctx.check(f"{name}: the file manager asked for {want!r} from the session's folder, got "
                                  f"{doors.asked}", doors.asked == [(want, app.cwd)])
                        ctx.check(f"{name}: the keys stay in the chat box", app.focused is app.prompt_input)
                    ctx.check(f"no web page and no program, got {doors.opened}", doors.opened == [])
                ctx.check(f"nothing copied, got {env.sink}", env.sink == [])
                ctx.check(f"nothing said, got {app.status_bar.notice_shown()!r}", not app.status_bar.notice_shown())
    asyncio.run(body())


@test
def test_a_word_that_is_no_file_asks_nothing_and_says_nothing(ctx: Ctx):
    proj = _project()
    words = ["e.g.", "i.e.", "node.js", "www.example.com", "React.memo", "v9.9.9", "1.5x", "and/or", "TCP/IP", "10:30",
             "https://example.com/a/b.py", "a@example.com", "foo.bar()", "/help", "Makefile", "gone.md", "../x/y.md"]

    async def body():
        with _Env():
            app = _app(proj)
            async with app.run_test(size=(160, 40)) as pilot:
                await pilot.pause(0.2)
                note = await app.transcript.add_note("WORDS " + " ".join(words))
                await pilot.pause(0.2)
                with _Doors(app) as doors:
                    for word in words:
                        await _click(app, pilot, _word_cell(app, note, word, min(2, len(word) - 1)))
                    ctx.check(f"nothing asked of the file manager, got {doors.asked}", doors.asked == [])
                    ctx.check(f"no web page, got {doors.opened}", doors.opened == [])
                ctx.check(f"nothing said, got {app.status_bar.notice_shown()!r}", not app.status_bar.notice_shown())
    asyncio.run(body())


@test
def test_a_file_name_in_a_reply_is_no_web_link(ctx: Ctx):
    proj = _project()

    async def body():
        with _Env():
            app = _app(proj)
            async with app.run_test(size=(140, 40)) as pilot:
                await pilot.pause(0.2)
                reply = await _reply(app, pilot, "LINKS app.py README.md www.example.com example.com a@example.com "
                                                 "https://example.com/x end")
                para = _leaf_with(reply, "LINKS")

                def action(word):
                    return (app.screen.get_style_at(*_word_cell(app, para, word, 2)).meta or {}).get("@click")
                for word in ("app.py", "README.md", "www.example.com", " example.com"):
                    ctx.check(f"{word.strip()!r} is text, no link, got {action(word)!r}", action(word) is None)
                ctx.check(f"https://example.com/x stays a link, got {action('https://')!r}",
                          "https://example.com/x" in str(action("https://")))
                ctx.check(f"a mail address stays a mail link, got {action('a@example')!r}",
                          "mailto:a@example.com" in str(action("a@example")))
                with _Doors(app) as doors:
                    await _click(app, pilot, _word_cell(app, para, "app.py", 1))
                    ctx.check(f"a click on app.py shows the file, no web page, got {doors.asked} {doors.opened}",
                              doors.asked == [("app.py", app.cwd)] and doors.opened == [])
    asyncio.run(body())


@test
def test_a_click_on_a_link_never_reaches_an_opener(ctx: Ctx):
    """X1: `[the tool](tool.bat)` (there), `[far](//host/share/x.bat)`, `[site](https://example.com/a)`,
    `[gone](nope.md)`: Halo decides; webbrowser.open and os.startfile are never called."""
    proj = _project()

    async def body():
        from halo_harness import reveal
        real_reveal, real_target_in = reveal.reveal, reveal.target_in
        disk: list = []
        started: list = []

        def through(path, **kw):
            """The real reveal, with the disk looks recorded and every start replaced."""
            saved = Path.exists
            Path.exists = lambda self, *a, **k: disk.append(str(self)) or saved(self, *a, **k)
            saved_t = reveal.target_in
            reveal.target_in = real_target_in
            try:
                return real_reveal(path, base=kw.get("base"), env={"DISPLAY": ":0"}, platform="win32",
                                   start=lambda argv, **k: started.append(argv), run=lambda *a, **k: None)
            finally:
                Path.exists = saved
                reveal.target_in = saved_t
        with _Env():
            app = _app(proj)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.pause(0.2)
                reply = await _reply(app, pilot, "LINKS [the tool](tool.bat) [far](//host/share/x.bat) "
                                                 "[site](https://example.com/a) [gone](nope.md) end")
                para = _leaf_with(reply, "LINKS")
                with _Doors(app, call=through) as doors:
                    await _click(app, pilot, _word_cell(app, para, "the tool", 2))
                    ctx.check(f"the tool: reveal asked once with tool.bat from the session's folder, got {doors.asked}",
                              doors.asked == [("tool.bat", app.cwd)])
                    ctx.check(f"the tool: shown (selected in its folder), never run, got {started}",
                              len(started) == 1 and isinstance(started[0], str) and " /select, " in started[0]
                              and started[0].endswith('tool.bat"'))
                    doors.asked.clear()
                    disk.clear()
                    await _click(app, pilot, _word_cell(app, para, "far", 1))
                    shown = app.status_bar.notice_shown() or ""
                    ctx.check(f"far: reveal asked, refused before any look, got {doors.asked} {disk} {shown!r}",
                              doors.asked == [("//host/share/x.bat", app.cwd)] and disk == []
                              and shown == f"Cannot show that path in the file manager: {reveal.NOT_HERE}")
                    doors.asked.clear()
                    await _click(app, pilot, _word_cell(app, para, "site", 1))
                    ctx.check(f"site: through Halo's door once, got {doors.opened}",
                              doors.opened == [("closing.open_url", "https://example.com/a")] and doors.asked == [])
                    await _click(app, pilot, _word_cell(app, para, "gone", 1))
                    shown = app.status_bar.notice_shown() or ""
                    ctx.check(f"gone: the line says it is not in the session's folder, got {shown!r}",
                              shown == f"Cannot show that path in the file manager: {reveal.NOT_IN_FOLDER}")
                    ctx.check(f"webbrowser.open, os.startfile, App.open_url: never, got {doors.programs()}",
                              doors.programs() == [])
                    ctx.check(f"one start in all (the tool, shown), got {started}", len(started) == 1)
    asyncio.run(body())


@test
def test_resting_on_a_file_says_it_can_be_clicked(ctx: Ctx):
    proj = _project()
    hint = "Click: show report.md in the file manager"

    async def rest(app, pilot, cell):
        await pilot.hover(offset=cell)
        await pilot.pause(0.7)
        # a slow machine fires the rest timer late: wait until it has fired, or the next step meets it (on the hosted
        # Windows runner the timer of the rest over SSH fired at the first of the 20 moves and looked)
        end = time.monotonic() + 10
        while getattr(app, "_path_rest_timer", None) is not None and time.monotonic() < end:
            await pilot.pause(0.05)
        await app.workers.wait_for_complete()
        await pilot.pause(0.05)

    async def body():
        with _Desktop(), _Env():
            app = _app(proj)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.pause(0.2)
                note = await app.transcript.add_note("REST-AT report.md and e.g. here MOVE src/app.py end")
                await pilot.pause(0.2)
                bar = app.status_bar
                with _Doors(app) as doors:
                    await rest(app, pilot, _word_cell(app, note, "report.md", 3))
                    ctx.check(f"a rest on a file: the hint, got {bar.notice_shown()!r}", bar.notice_shown() == hint)
                    await rest(app, pilot, _word_cell(app, note, "here", 1))
                    ctx.check(f"a rest off it: the hint is gone, got {bar.notice_shown()!r}",
                              bar.notice_shown() is None)
                    await rest(app, pilot, _word_cell(app, note, "e.g.", 1))
                    ctx.check(f"a rest on e.g.: no hint, got {bar.notice_shown()!r}", bar.notice_shown() is None)
                    await rest(app, pilot, _word_cell(app, note, "report.md", 3))
                    await _click(app, pilot, _word_cell(app, note, "here", 1))
                    ctx.check(f"a press takes the hint away, got {bar.notice_shown()!r}", bar.notice_shown() is None)
                    bar.set_notice("ANOTHER NOTICE", 30)
                    await rest(app, pilot, _word_cell(app, note, "report.md", 2))
                    ctx.check(f"a notice shown first is never replaced, got {bar.notice_shown()!r}",
                              bar.notice_shown() == "ANOTHER NOTICE")
                    bar.set_notice(None)
                    os.environ["SSH_CONNECTION"] = "203.0.113.9 1 203.0.113.10 22"
                    try:
                        doors.looks.clear()
                        await rest(app, pilot, _word_cell(app, note, "report.md", 4))
                        ctx.check(f"over SSH: no hint and no look, got {bar.notice_shown()!r} {doors.looks}",
                                  bar.notice_shown() is None and doors.looks == [])
                    finally:
                        os.environ.pop("SSH_CONNECTION", None)
                    # 20 moves inside src/app.py: a move itself never looks, and the 20 share ONE timer. The rest
                    # time is held long while the pointer moves: on a slow machine two moves lie further apart than
                    # the real rest time, and a look between them would be right.
                    doors.looks.clear()
                    cells = [_word_cell(app, note, "src/app.py", k) for k in range(10)]
                    timers = []
                    held, path_click.REST_S = path_click.REST_S, 600.0
                    try:
                        for i in range(20):
                            await pilot.hover(offset=cells[i % 10])
                            timers.append(getattr(app, "_path_rest_timer", None))
                    finally:
                        path_click.REST_S = held
                    moving = len(doors.looks)
                    one = timers[0] is not None and all(t is timers[0] for t in timers)
                    ctx.check(f"20 moves: no look while moving and one timer for all of them, got {moving} looks, "
                              f"one timer {one}", moving == 0 and one)
                    path_click._rest_stop(app)  # the long timer of the moves
                    await rest(app, pilot, cells[3])
                    ctx.check(f"then a rest: a look, at most 16, got {len(doors.looks)}",
                              1 <= len(doors.looks) <= 16)
                    ctx.check(f"and the hint names the file, got {bar.notice_shown()!r}",
                              bar.notice_shown() == "Click: show app.py in the file manager")
                    ctx.check(f"a rest never asks the file manager, got {doors.asked}", doors.asked == [])
                    # 200 names streamed while the pointer rests on the transcript: not one look
                    doors.looks.clear()
                    await app.transcript.add_user("ASK")
                    for i in range(0, 200, 20):
                        await app.transcript.append_text(1, 0, " ".join(f"f{j:03d}.md" for j in range(i, i + 20)) + " ")
                        await pilot.pause(0.02)
                    await pilot.pause(0.4)
                    await app.workers.wait_for_complete()
                    ctx.check(f"a reply with 200 names streamed: no look, got {len(doors.looks)}", doors.looks == [])
    asyncio.run(body())


@test
def test_a_slow_file_manager_never_holds_the_keys(ctx: Ctx):
    proj = _project()

    async def body():
        with _Env():
            app = _app(proj)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.pause(0.2)
                note = await app.transcript.add_note("SLOW-AT report.md here")
                await pilot.pause(0.2)
                go_on, answered = threading.Event(), threading.Event()

                def slow(path, **kw):  # a file manager that answers only after the keys were seen (or 30 s)
                    go_on.wait(30)
                    answered.set()
                    return ""

                with _Doors(app, call=slow) as doors:
                    try:
                        await pilot.click(offset=_word_cell(app, note, "report.md", 2))
                        for _ in range(200):
                            if doors.asked:
                                break
                            await pilot.pause(0.05)
                        for key in ("a", "b"):
                            await pilot.press(key)
                        await pilot.pause(0.1)
                        ctx.check(f"the keys reached the chat box while the file manager had not answered, got "
                                  f"{app.prompt_input.text!r}, asked {len(doors.asked)}, answered "
                                  f"{answered.is_set()}", app.prompt_input.text == "ab" and len(doors.asked) == 1
                                  and not answered.is_set())
                    finally:
                        go_on.set()
                    await app.workers.wait_for_complete()
                    ctx.check(f"and the file manager was asked once, got {doors.asked}",
                              doors.asked == [("report.md", app.cwd)])
    asyncio.run(body())


@test
def test_a_double_click_on_a_path_opens_one_window(ctx: Ctx):
    proj = _project()

    async def body():
        with _Env():
            app = _app(proj)
            async with app.run_test(size=(140, 40)) as pilot:
                await pilot.pause(0.2)
                full = str(proj / "report.md")
                note = await app.transcript.add_note(f"TWICE-AT src/app.py and {full} end")
                reply = await _reply(app, pilot, "LINK-AT [the app](src/app.py) end")
                await pilot.pause(0.2)
                para = _leaf_with(reply, "LINK-AT")
                with _Doors(app) as doors:
                    # The window of a double click is held long for the pilot's two clicks: on a slow machine they
                    # lie further apart than a person's. The real window is back for the click a second later.
                    held, path_click.DOUBLE_S = path_click.DOUBLE_S, 600.0
                    try:
                        await _click(app, pilot, _word_cell(app, note, "src/app.py", 3), times=2)
                        ctx.check(f"a short name: one window, got {doors.asked}",
                                  doors.asked == [("src/app.py", app.cwd)])
                        doors.asked.clear()
                        await _click(app, pilot, _word_cell(app, note, full, 4), times=2)
                        ctx.check(f"a full path: one window, got {doors.asked}",
                                  [a for a, _b in doors.asked] == [full])
                        doors.asked.clear()
                        await _click(app, pilot, _word_cell(app, para, "the app", 2), times=2)
                        ctx.check(f"a link: one window, got {doors.asked}", doors.asked == [("src/app.py", app.cwd)])
                    finally:
                        path_click.DOUBLE_S = held
                    ctx.check(f"the real window of a double click is a second at most, got {path_click.DOUBLE_S}",
                              0 < path_click.DOUBLE_S <= 1.0)
                    await pilot.pause(1.1)
                    doors.asked.clear()
                    await _click(app, pilot, _word_cell(app, note, "src/app.py", 3))
                    ctx.check(f"a click a second later shows it again, got {doors.asked}",
                              doors.asked == [("src/app.py", app.cwd)])
    asyncio.run(body())


@test
def test_a_drag_over_a_short_name_copies_and_opens_nothing(ctx: Ctx):
    proj = _project()

    async def body():
        with _Env() as env:
            app = _app(proj)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.pause(0.2)
                note = await app.transcript.add_note("DRAG-AT src/app.py tail")
                await pilot.pause(0.2)
                with _Doors(app) as doors:
                    await _drag(pilot, _word_cell(app, note, "src/app.py", 0), _word_cell(app, note, "src/app.py", 9))
                    from textual import events
                    app.screen.post_message(events.TextSelected())
                    await pilot.pause(0.1)
                    await app.workers.wait_for_complete()
                    ctx.check(f"a drag asks the file manager nothing, got {doors.asked}", doors.asked == [])
                    ctx.check(f"and opens nothing, got {doors.opened}", doors.opened == [])
                ctx.check(f"a drag copies the name, got {env.sink}", env.sink and "src/app.py" in env.sink[-1])
    asyncio.run(body())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
