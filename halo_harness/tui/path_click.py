"""halo_harness.tui.path_click -- a click on a full path in the transcript shows it in the file manager (3.6.0.36
point 4, the terminal half).

The owner: "when halo gives a full path of a deliverable or file, can it launch the file explorer when clicked and go
to the folder that hosts that file?"

ONE way for every widget of the transcript (a reply's text, inline code, a code block, a tool card, a note): the
TEXT Textual draws where the click landed. `get_widget_and_offset_at` names the widget and the character of its text
under the pointer (the same map a drag-copy uses); the widget's text line holds that character, so a path wrapped
over rows is one line here. Candidates come from a pattern (a drive path with either slash, a POSIX path from "/",
"~/..."); the one that covers the clicked character and that `reveal.target` answers a path for is shown with
`halo_harness.reveal.reveal`. Nothing is restyled: copying, the pictures and the snapshots stay as they were.

A plain click only (press and release on the same cell with the left button, no move between): a drag stays a copy.
The focus is not moved, no card is answered or hidden, nothing is copied. A path by its look that cannot be shown
(not there, no display, an SSH session) gets one quiet line in the status bar; a click on other text does nothing.
"""

from __future__ import annotations

import re
from typing import Callable, Optional

NOTICE_S = 10.0
# Where a path may start: a drive ("C:\" or "C:/"), "~/", or "/" before a name -- never inside a word, a URL
# ("https://..."), "and/or", or after another slash.
_START = re.compile(r"(?<![\w.~/\\:-])(?:[A-Za-z]:[\\/]|~/|/(?=[^\s/]))")
_POSIX_TWO_NAMES = re.compile(r"/[^\s/]+/[^\s/]")  # "/help" is a word; "/srv/data" is a path
_TRAILING = ".,;:!?)]}>'\"`"
_MAX_PIECES = 8  # a path with spaces: at most this many space-separated pieces are tried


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


def path_at(line: str, col: int, *, target: Optional[Callable] = None) -> "tuple[Optional[str], bool]":
    """The path in `line` that covers character `col`: `(text, True)` for the longest candidate `target` answers a
    path for (a Windows path whose backslashes a reply's Markdown ate is answered as it is on disk); `(text, False)`
    when the text there is a path by its look only; `(None, False)` for other text."""
    if target is None:
        from halo_harness.reveal import target
    best: Optional[str] = None
    best_len = 0
    looks: Optional[str] = None
    asked: list = []
    for start in _starts(line):
        if start > col:
            break
        ends = _ends(line, start)
        for end in ends:
            raw = line[start:end]
            # the punctuation off first: Windows answers "exists" for "file.txt." too (a trailing dot is dropped)
            for cand in (raw.rstrip(_TRAILING), raw):
                if not cand or not start <= col < start + len(cand):
                    continue
                found = cand if target(cand) is not None else _backslashes_back(cand, target, asked)
                if found is not None:
                    if len(cand) > best_len:
                        best, best_len = found, len(cand)
                    break
        if ends:
            first = line[start:ends[0]].rstrip(_TRAILING)
            if start <= col < start + len(first):
                looks = first
    if best is not None:
        return best, True
    return looks, False


def _in_transcript(widget, transcript) -> bool:
    node = widget
    while node is not None:
        if node is transcript:
            return True
        node = node.parent
    return False


def clicked(app, x: int, y: int) -> None:
    """A plain click at screen cell (x, y): show the path drawn there, if it is one."""
    from textual.selection import SELECT_ALL
    transcript = getattr(app, "transcript", None)
    screen = app.screen
    if transcript is None or screen is not getattr(transcript, "screen", None):
        return
    try:
        widget, offset = screen.get_widget_and_offset_at(x, y)
    except Exception:
        return
    if widget is None or offset is None or not _in_transcript(widget, transcript):
        return
    if not widget.content_region.contains(x, y):
        return  # padding or a border: no character was clicked
    try:
        action = str((screen.get_style_at(x, y).meta or {}).get("@click", "link("))
        if not action.startswith("link("):
            return  # that text runs its own action (a review card's location); a reply's link is looked at below
        drawn = widget.get_selection(SELECT_ALL)
    except Exception:
        return
    lines = drawn[0].split("\n") if drawn else []
    if offset.y >= len(lines):
        return
    text, _found = path_at(lines[offset.y], offset.x)
    if text is None:
        return
    app._path_click_shown = True  # the reply's Markdown made "report.md" a web link: this click opens no page
    from halo_harness import reveal
    why = reveal.reveal(text)
    if why:
        app.status_bar.set_notice(f"Cannot show that path in the file manager: {why}", NOTICE_S)


def after_event(app, event) -> None:
    """Every mouse event, after Textual handled it: a press, no move to another cell, the release where the press
    was, with the left button, is a plain click."""
    from textual import events
    if isinstance(event, events.MouseDown):
        app._path_press, app._path_moved, app._path_click_shown = (event.screen_offset, event.button), False, False
    elif isinstance(event, events.MouseMove):
        press = getattr(app, "_path_press", None)
        if press is not None and event.screen_offset != press[0]:
            app._path_moved = True
    elif isinstance(event, events.MouseUp):
        press, app._path_press = getattr(app, "_path_press", None), None
        if press is None or getattr(app, "_path_moved", False) or press != (event.screen_offset, 1):
            return
        clicked(app, *event.screen_offset)
