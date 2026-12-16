"""halo_harness.tui.path_click -- a click on a file in the transcript shows it in the file manager (3.6.0.36 point 4,
the terminal half; short names, the rest hint and the links of a reply 3.6.0.39).

The owner: "I want to click on files in the chat of halo harness and then it open a browser to where that file is. So
tired of copying locations. It should work for Linux Kali, macOS, and windows".

ONE way for every widget of the transcript (a reply's text, inline code, a code block, a tool card, a note, his own
prompt row): the TEXT Textual draws where the click landed. `get_widget_and_offset_at` names the widget and the
character of its text under the pointer (the same map a drag-copy uses); the widget's text line holds that character,
so a path wrapped over rows is one line here. Two shapes of a file are offered:
  * a FULL path: a drive path with either slash, a POSIX path from "/" with two names or more, "~/..." (3.6.0.36);
  * a SHORT name: a path from the session's folder (`src/app.py`, `./run`, on Windows also `docs\\x.md`) or a file
    name (`README.md`, `.env`), looked for ONLY in the folder the session started in (`app.cwd`).
Either may carry a line tail (`app.py:12`, `src/app.py:12:3`): drawn with the file, never looked up or sent. The
grammar is pinned by `tests/fixtures/path_candidates.json`, the same table Studio's `lib/fullPaths.ts` runs.

Nothing here touches the disk on Textual's loop: the loop reads the drawn line and decides by its SHAPE only
(`offered`); every look ("is it there?") and the file manager's start run in a thread worker, which hands any words
back through `app.call_from_thread`. A plain click only (press and release on the same cell with the left button, no
move between): a drag stays a copy. A second click on the same text within DOUBLE_S is dropped (a double click opens
one window). The focus is not moved, no card is answered or hidden, nothing is copied. A full path that cannot be
shown (not there, no display, an SSH session) gets one quiet line in the status bar; a short name that is no file, and
a click on other text, do nothing.

Resting the pointer REST_S on a file that is there says so in the status bar (`Click: show <name> in the file
manager`), only when no other notice shows; ONE one-shot timer, restarted by each move, never runs while nothing moves.

A link of a reply (`[words](address)`): Halo decides, never Textual's opener (`link_clicked`). An `http(s)://` or
`mailto:` address goes to the person's browser through Halo's own door (`closing.open_url`); ANY other address is read
as a path and shown in the file manager exactly as a clicked file name (never opened, never run).
"""

from __future__ import annotations

import functools
import re
import sys
import time
import urllib.parse
from typing import Callable, Optional

NOTICE_S = 10.0
HINT_S = 5.0
REST_S = 0.25
DOUBLE_S = 1.0
MAX_SHORT = 400
# Where a full path may start: a drive ("C:\" or "C:/"), "~/", or "/" before a name -- never inside a word, a URL
# ("https://..."), "and/or", or after another slash.
_START = re.compile(r"(?<![\w.~/\\:-])(?:[A-Za-z]:[\\/]|~/|/(?=[^\s/]))")
_POSIX_TWO_NAMES = re.compile(r"/[^\s/]+/[^\s/]")  # "/help" is a word; "/srv/data" is a path
_TRAILING = ".,;:!?)]}>'\"`"
_MAX_PIECES = 8  # a path with spaces: at most this many space-separated pieces are tried
_DRIVE = re.compile(r"[A-Za-z]:")
_TAIL_AT = re.compile(r":\d")  # where a full path's line tail begins
_TAIL = re.compile(r":\d{1,7}(?::\d{1,7})?")
_TAIL_TWO = re.compile(r":\d{1,7}:\d{1,7}")
_TAIL_ONE = re.compile(r":\d{1,7}")
# A short name: where it may start (after), what may follow it, its characters, the ending its last name needs.
_SHORT_BEFORE = "([{<=,*\"'`"
_SHORT_AFTER = ".,;:!?)]}>*\"'`#"
_NAME_CH = re.compile(r"[\w.+-]")
_ENDING = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}\Z")


def _win(windows) -> bool:
    return sys.platform.startswith("win") if windows is None else bool(windows)


# ---- the grammar: pure, no disk -----------------------------------------------------------------------------------


def _starts(line: str) -> list:
    out = []
    for m in _START.finditer(line):
        s = m.start()
        if line[s] == "/" and not _POSIX_TWO_NAMES.match(line, s):
            continue
        out.append(s)
    return out


def _ends(line: str, start: int) -> list:
    """Where a candidate from `start` may end: the end of each space-separated piece, nearest first."""
    out = []
    for m in re.finditer(r"\S+", line[start:]):
        out.append(start + m.end())
        if len(out) >= _MAX_PIECES:
            break
    return out


def _cut(line: str, start: int, end: int) -> "Optional[tuple[int, int]]":
    """A full path's line tail inside line[start:end]: the first ":" after the drive with a digit after it ends the
    path. (where the path ends, where its drawn tail ends), or None."""
    skip = start + 2 if _DRIVE.match(line, start) else start
    m = _TAIL_AT.search(line, skip, end)
    if m is None:
        return None
    t = _TAIL.match(line, m.start())
    return m.start(), t.end()


def _fulls(line: str, start: int) -> list:
    """The full-path candidates from `start`, one group per space-separated piece, nearest first; a group holds
    (sent text, where its drawing ends) in the order they are tried, the first one there wins its group."""
    out = []
    for end in _ends(line, start):
        c = _cut(line, start, end)
        if c is not None:
            out.append([(line[start:c[0]], c[1])])
            break  # every longer piece ends at the same tail
        raw = line[start:end]
        # the punctuation off first: Windows answers "exists" for "file.txt." too (a trailing dot is dropped)
        out.append([(cand, start + len(cand)) for cand in (raw.rstrip(_TRAILING), raw) if cand])
    return out


def _follows(line: str, i: int) -> bool:
    return i >= len(line) or line[i].isspace() or line[i] in _SHORT_AFTER


def _short_at(line: str, i: int, j: int, win: bool) -> "Optional[tuple[int, int, int, str]]":
    """The run line[i:j] of name characters and separators as a short name: (start, end of the name, end of its
    drawing, "R" or "B"), or None (and then no shorter one is tried)."""
    run = line[i:j]
    body = run.rstrip(".")  # trailing dots off the last name ("e.g." -> "e.g")
    seps = "/\\" if win else "/"
    if not body or body[-1] in seps or len(body) > MAX_SHORT:
        return None
    end = i + len(body)
    drawn = end
    if end == j:  # nothing taken off: a line tail may follow
        for tail in (_TAIL_TWO, _TAIL_ONE):
            m = tail.match(line, end)
            if m and _follows(line, m.end()):
                drawn = m.end()
                break
    if not _follows(line, drawn):
        return None
    dotted = body.startswith("./") or (win and body.startswith(".\\"))
    rest = body[2:] if dotted else body
    names = re.split(r"[\\/]", rest) if win else rest.split("/")
    if not rest or any(n in ("", "..") for n in names):
        return None
    if not dotted and not _ENDING.search(names[-1]):
        return None
    return i, end, drawn, ("R" if dotted or len(names) > 1 else "B")


def _shorts(line: str, win: bool) -> list:
    """Every short-name candidate of `line`, in order."""
    seps = "/\\" if win else "/"
    out = []
    i, n = 0, len(line)
    while i < n:
        before = line[i - 1] if i else " "
        if (before.isspace() or before in _SHORT_BEFORE) and _NAME_CH.match(line[i]):
            j = i
            while j < n and (_NAME_CH.match(line[j]) or line[j] in seps):
                j += 1
            got = _short_at(line, i, j, win)
            if got is not None:
                out.append(got)
            i = j
            continue
        i += 1
    return out


def _offer(line: str, col: int, win: bool) -> Optional[tuple]:
    """Which candidate covers `col`, by shape only (no disk): ("F", start) or ("S", start), else None."""
    for start in _starts(line):
        if start > col:
            break
        if any(start <= col < drawn for group in _fulls(line, start) for _cand, drawn in group):
            return ("F", start)
    for s, _end, drawn, _kind in _shorts(line, win):
        if s <= col < drawn:
            return ("S", s)
    return None


def offered(line: str, col: int, *, windows: Optional[bool] = None) -> bool:
    """A candidate (a full path or a short name) covers character `col` of `line`: by its shape, no disk."""
    return _offer(line, col, _win(windows)) is not None


_EATEN = set("!\"#$%&'()*+,-./:;<=>?@[]^_`{|}~")  # the characters a Markdown backslash escapes
_LOOKS = 60  # at most this many "is it there?" questions to put the eaten backslashes back, for one click


def _backslashes_back(cand: str, target: Callable, looks: list) -> Optional[str]:
    """A Windows path in a reply's plain text is DRAWN without the backslash before a name that begins with
    punctuation: Markdown reads `\\_`, `\\.`, `\\-` as an escaped character, so `D:\\work\\.config\\x` shows as
    `D:\\work.config\\x`. The path as it is on disk: a backslash put back before such a character wherever the
    folder up to it exists. None when the drive is not there, when nothing was eaten, or when no such path exists.
    `looks` counts the questions (one list for the whole click)."""
    if not re.match(r"[A-Za-z]:\\.", cand):
        return None

    def there(text: str) -> bool:
        looks.append(text)
        return len(looks) <= _LOOKS and target(text) is not None

    def walk(prefix: str, rest: str, changed: bool) -> Optional[str]:
        cut = rest.find("\\")
        name, tail = (rest, None) if cut < 0 else (rest[:cut], rest[cut + 1:])
        if name and there(prefix + name):  # as it is drawn
            if tail is None or tail == "":
                if changed:
                    return prefix + rest
            else:
                got = walk(prefix + name + "\\", tail, changed)
                if got is not None:
                    return got
        for i in range(1, len(name)):  # a backslash was eaten before this character
            if name[i] in _EATEN and there(prefix + name[:i]):
                got = walk(prefix + name[:i] + "\\", rest[i:], True)
                if got is not None:
                    return got
        return None
    if not there(cand[:3]):  # the drive itself: a drive that is not there is asked about once, never searched
        return None
    return walk(cand[:3], cand[3:], False)


def path_at(line: str, col: int, *, target: Optional[Callable] = None,
            windows: Optional[bool] = None) -> "tuple[Optional[str], bool]":
    """The file in `line` that covers character `col`: `(text, True)` for the longest full-path candidate `target`
    answers a path for (a Windows path whose backslashes a reply's Markdown ate is answered as it is on disk), else
    for the short name there when `target` answers one; `(text, False)` when the text there is a full path by its look
    only; `(None, False)` for other text and for a short name `target` does not answer. A line tail is never part of
    the text. `target` is asked in a worker thread, never on Textual's loop."""
    if target is None:
        from halo_harness.reveal import target
    win = _win(windows)
    best: Optional[str] = None
    best_len = 0
    looks: Optional[str] = None
    asked: list = []
    for start in _starts(line):
        if start > col:
            break
        fulls = _fulls(line, start)
        for group in fulls:
            for cand, drawn in group:
                if not start <= col < drawn:
                    continue
                found = cand if target(cand) is not None else _backslashes_back(cand, target, asked)
                if found is not None:
                    if len(cand) > best_len:
                        best, best_len = found, len(cand)
                    break
        if fulls and fulls[0] and start <= col < fulls[0][0][1]:
            looks = fulls[0][0][0]
    if best is not None:
        return best, True
    for s, end, drawn, _kind in _shorts(line, win):
        if s <= col < drawn:
            sent = line[s:end]
            return (sent, True) if target(sent) is not None else (None, False)
    return looks, False


def _last_name(text: str) -> str:
    return re.split(r"[\\/]", text.rstrip("\\/"))[-1] or text


# ---- the links of a reply ----------------------------------------------------------------------------------------


_WEB = re.compile(r"(?:https?://|mailto:)", re.IGNORECASE)


_WEB_KEEPS = "%/:=&?~#+!$,;@()*[]-._"  # what a web address holds as it is; every other character is percent-encoded


def link_kind(href: str) -> "tuple[str, str]":
    """What a link's address is: ("web", address) for an `http://`, `https://` or `mailto:` address; ("path", text)
    for any other address (the part before `#`, percent-decoded, its line tail off); ("none", "") when that is
    empty. Nothing else is a web address: not `file:`, not `javascript:`, not a bare `www.example.com`.

    A web address is answered as ONE word: a space, a quote, a control character or a letter outside ASCII in it is
    percent-encoded. Textual hands a link's address over decoded once (`%20` arrives as a space), and where the
    person's BROWSER is a command line, a space or a quote in the address would reach their browser as an argument of
    its own, written by a model."""
    href = str(href or "")
    if _WEB.match(href) and not any(ch in href for ch in "\x00\r\n"):
        return "web", urllib.parse.quote(href, safe=_WEB_KEEPS)
    text = urllib.parse.unquote(href.split("#", 1)[0])
    m = re.search(r":\d{1,7}(?::\d{1,7})?\Z", text)
    if m and m.start() > 0:
        text = text[:m.start()]
    return ("path", text) if text.strip() else ("none", "")


# ---- the terminal: the loop part (no disk), then a thread worker ---------------------------------------------------


def _in_transcript(widget, transcript) -> bool:
    node = widget
    while node is not None:
        if node is transcript:
            return True
        node = node.parent
    return False


def _spot(app, x: int, y: int) -> Optional[tuple]:
    """On the loop, no disk: (widget, row of its text, the line, the column) drawn at screen cell (x, y) in the
    transcript, or None. A cell that runs an action (a reply's link, a review card's location) is its own: None."""
    from textual.selection import SELECT_ALL
    transcript = getattr(app, "transcript", None)
    screen = app.screen
    if transcript is None or screen is not getattr(transcript, "screen", None):
        return None
    try:
        widget, offset = screen.get_widget_and_offset_at(x, y)
    except Exception:
        return None
    if widget is None or offset is None or not _in_transcript(widget, transcript):
        return None
    if not widget.content_region.contains(x, y):
        return None  # padding or a border: no character was clicked
    try:
        if "@click" in (screen.get_style_at(x, y).meta or {}):
            return None  # a link's address decides (link_clicked), never its words; other actions are their own
        drawn = widget.get_selection(SELECT_ALL)
    except Exception:
        return None
    lines = drawn[0].split("\n") if drawn else []
    if offset.y >= len(lines):
        return None
    return widget, offset.y, lines[offset.y], offset.x


def _say(app, text: Optional[str], seconds: float = NOTICE_S) -> None:
    """From a worker: one line in the status bar, on the loop. It answers a click: the row makes room for it."""
    try:
        app.call_from_thread(functools.partial(app.status_bar.set_notice, text, seconds, first=True))
    except Exception:  # the app is closing
        pass


def _once(app, key) -> bool:
    """False for the same click again within DOUBLE_S (a double click opens one window)."""
    now = time.monotonic()
    last = getattr(app, "_path_last_click", None)
    if last is not None and last[0] == key and now - last[1] < DOUBLE_S:
        return False
    app._path_last_click = (key, now)
    return True


def _click_work(app, line: str, col: int, base, win: bool) -> None:
    from halo_harness import reveal
    text, _found = path_at(line, col, target=lambda t: reveal.target_in(t, base), windows=win)
    if text is None:
        return
    why = reveal.reveal(text, base=base)
    if why:
        _say(app, f"Cannot show that path in the file manager: {why}")


def clicked(app, x: int, y: int) -> None:
    """A plain click at screen cell (x, y): show the file drawn there, if it is one. The loop decides by shape; the
    look and the start run in a thread worker."""
    spot = _spot(app, x, y)
    if spot is None:
        return
    widget, row, line, col = spot
    win = _win(None)
    which = _offer(line, col, win)
    if which is None or not _once(app, ("text", id(widget), row, line, which)):
        return
    _hint_off(app)
    app.run_worker(functools.partial(_click_work, app, line, col, getattr(app, "cwd", None), win), thread=True,
                   group="path-click", exit_on_error=False)


def _link_work(app, kind: str, value: str, base) -> None:
    if kind == "web":
        from halo_harness import closing
        if not closing.open_url(value):
            from halo_harness.studio import setup_door
            why = setup_door.no_browser_reason()
            if why:
                _say(app, f"Cannot open that link: no window can open on the machine Halo runs on ({why}); "
                          "select it to copy it")
        return
    from halo_harness import reveal
    why = reveal.reveal(value, base=base)
    if why:
        _say(app, f"Cannot show that path in the file manager: {why}")


def link_clicked(app, href: str) -> None:
    """A click on a link of a reply (Textual's own opener never runs: transcript.AssistantText). A web address goes to
    the browser through Halo's door; any other address is a path, shown in the file manager or said why not."""
    kind, value = link_kind(href)
    if kind == "none" or not _once(app, ("link", str(href))):
        return
    app.run_worker(functools.partial(_link_work, app, kind, value, getattr(app, "cwd", None)), thread=True,
                   group="path-click", exit_on_error=False)


# ---- resting on a file: the status-bar hint -----------------------------------------------------------------------


def _hint_off(app) -> None:
    """Take the hint away, only while it is still the line shown."""
    mine = getattr(app, "_path_hint", None)
    bar = getattr(app, "status_bar", None)
    if mine and bar is not None and bar.notice_shown() == mine:
        bar.set_notice(None)
    app._path_hint = None


def _hint_on(app, at, name: Optional[str]) -> None:
    """On the loop, from the rest worker: the hint for `name` when the pointer is still where it rested, nothing was
    pressed since, and no other notice shows; no file there: the hint off."""
    if getattr(app, "_path_rest_at", None) != at or getattr(app, "_path_press", None) is not None:
        return  # the pointer moved on: the next rest decides
    if name is None:
        _hint_off(app)
        return
    bar = app.status_bar
    shown, mine = bar.notice_shown(), getattr(app, "_path_hint", None)
    if shown is not None and shown != mine:
        return  # another notice is up: never replaced
    bar.set_notice(f"Click: show {name} in the file manager", HINT_S, first=True)
    app._path_hint = bar.notice_shown()


def _rest_work(app, at, line: str, col: int, base, win: bool) -> None:
    from textual.worker import get_current_worker
    from halo_harness import reveal
    text, found = path_at(line, col, target=lambda t: reveal.target_in(t, base), windows=win)
    try:
        if get_current_worker().is_cancelled:
            return
    except Exception:
        pass
    try:
        app.call_from_thread(_hint_on, app, at, _last_name(text) if found and text else None)
    except Exception:  # the app is closing
        pass


def _rested(app) -> None:
    """The pointer rested REST_S: on the loop, by shape only; the look in a thread worker."""
    app._path_rest_timer = None
    at = getattr(app, "_path_rest_at", None)
    if at is None or getattr(app, "_path_press", None) is not None:
        return
    spot = _spot(app, *at)
    win = _win(None)
    if spot is None or _offer(spot[2], spot[3], win) is None:
        _hint_off(app)
        return
    from halo_harness.studio import setup_door
    if setup_door.no_browser_reason():
        return  # no window can open here: a click says why; a rest says nothing
    app.run_worker(functools.partial(_rest_work, app, at, spot[2], spot[3], getattr(app, "cwd", None), win),
                   thread=True, group="path-hover", exclusive=True, exit_on_error=False)


def _moved(app, at) -> None:
    """A move with no button: ONE one-shot timer, restarted by each move (nothing runs while nothing moves)."""
    app._path_rest_at = at
    timer = getattr(app, "_path_rest_timer", None)
    if timer is not None:
        timer.reset()
        return
    try:
        app._path_rest_timer = app.set_timer(REST_S, functools.partial(_rested, app))
    except Exception:
        app._path_rest_timer = None


def _rest_stop(app) -> None:
    timer = getattr(app, "_path_rest_timer", None)
    app._path_rest_timer = None
    if timer is not None:
        try:
            timer.stop()
        except Exception:
            pass


def after_event(app, event) -> None:
    """Every mouse event, after Textual handled it: a press, no move to another cell, the release where the press
    was, with the left button, is a plain click; a move with no button pressed is the start of a rest."""
    from textual import events
    if isinstance(event, events.MouseDown):
        app._path_press, app._path_moved = (event.screen_offset, event.button), False
        _rest_stop(app)
        _hint_off(app)
    elif isinstance(event, events.MouseMove):
        press = getattr(app, "_path_press", None)
        if press is not None:
            if event.screen_offset != press[0]:
                app._path_moved = True
        elif not event.button:
            _moved(app, event.screen_offset)
    elif isinstance(event, events.MouseUp):
        press, app._path_press = getattr(app, "_path_press", None), None
        if press is None or getattr(app, "_path_moved", False) or press != (event.screen_offset, 1):
            return
        clicked(app, *event.screen_offset)
