"""tests.helpers.studio_space_paths -- Halo 3.6.0.39, X8 (the owner: "I want to click on files in the chat of halo
harness and then it open a browser to where that file is. So tired of copying locations"; "the folder that holds it
should open up and the file should be highlighted"), the browser half: run last in the `paths` run
(tests/helpers/studio_session_paths.py), with reveal.reveal a stand-in (nothing opens; `based` records each reveal),
reveal.longest the REAL one with a recorder (`longs`), and every body that reached the route recorded (`bodies`).

A Feed row holds `<proj>/a folder/note one.txt` unquoted. Drawn and streamed with the pointer away: no request, the
control is `<proj>/a`. A rest on it: ONE look, and the control grows over the whole path; a second rest asks nothing.
A click shows the whole path; a double click once; a drag nothing. The row's text is the same before and after. A
second row clicked at once (no rest first): the click shows the whole path and the control grows.
"""
from __future__ import annotations

import time

from tests.helpers.studio_short_paths import FEED_ROWS, PATHS, _ctl, _dbl, _drag, _park, _rest, _since, _wait


def _bodies(rec: list, n: int, settle: float = 1.0) -> list:
    """The route's bodies since `n`, as they came (dicts: `_since` would make each a list of its keys)."""
    time.sleep(settle)
    return [dict(b) if isinstance(b, dict) else b for b in rec[n:]]


def space_scene(c, rig, lv, based: list, longs: list, bodies: list) -> dict:
    from tests.helpers.studio_session_paths import COL, _press
    out: dict = {}
    note = rig.proj / "a folder" / "note one.txt"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("1\n", encoding="utf-8")
    head = str(rig.proj / "a")
    out["note"], out["head"] = str(note), head
    c.go(rig.url("session"))
    c.wait(f"!!{COL}", 40)
    time.sleep(0.8)
    _park(c)
    n_l, n_b, n_q = len(longs), len(based), len(bodies)
    said = f"SPACE-ROW see {note}. then"
    lv.say("tester", said)
    row = f"{FEED_ROWS}.filter((l) => l.dataset.kind === 'text' && l.textContent.includes('SPACE-ROW')).pop()"
    body = f"({row}).querySelector('[data-testid=\"session-live-text\"]')"
    _wait(c, row, 15)
    for i in range(20):
        piece = f" more{i}"
        lv.say("tester", piece)
        said += piece
        time.sleep(0.02)
    out["said"] = said
    out["streamed_whole"] = _wait(c, f"{body}.textContent === {said!r}", 15)
    out["drawn"] = {"looks": _since(longs, n_l), "reveals": _since(based, n_b, 0), "bodies": _bodies(bodies, n_q, 0),
                    "controls": c.js(f"[...({row}).querySelectorAll('{PATHS}')].map((e) => e.textContent)")}
    out["text_before"] = c.js(f"{body}.textContent")

    # a rest on the control: one look, then it grows over the whole path
    n_l, n_b = len(longs), len(based)
    out["rest_reached"] = _rest(c, _ctl(row, head))
    out["grown"] = _wait(c, _ctl(row, str(note)), 5)
    out["rest_looks"] = _since(longs, n_l)
    out["rest_reveals"] = _since(based, n_b, 0)
    out["text_grown"] = c.js(f"{body}.textContent")
    out["controls_grown"] = c.js(f"[...({row}).querySelectorAll('{PATHS}')].map((e) => e.textContent)")
    # a second rest: nothing more is asked (one look per path and rest of line, for the page's life)
    _park(c)
    n_q = len(bodies)
    _rest(c, _ctl(row, str(note)))
    out["again_bodies"] = _bodies(bodies, n_q)
    # a click shows the whole path; a double click once; a drag nothing
    n_b, n_q = len(based), len(bodies)
    out["click_reached"] = _press(c, _ctl(row, str(note)))
    out["click"] = _since(based, n_b)
    out["click_bodies"] = _bodies(bodies, n_q, 0)
    out["row_chosen"] = c.js(f"({row}).dataset.target || ''")
    n_b = len(based)
    _dbl(c, _ctl(row, str(note)))
    out["double"] = _since(based, n_b)
    n_b = len(based)
    out["drag_selected"] = _drag(c, _ctl(row, str(note)))
    out["drag"] = _since(based, n_b)
    out["text_after"] = c.js(f"{body}.textContent")

    # a second row, clicked at once: the server shows the whole path, and the control grows
    _park(c)
    said2 = f"SPACE2-ROW at {note} now"
    lv.say("tester", said2)
    row2 = f"{FEED_ROWS}.filter((l) => l.dataset.kind === 'text' && l.textContent.includes('SPACE2-ROW')).pop()"
    _wait(c, _ctl(row2, head), 15)
    n_b, n_l = len(based), len(longs)
    out["first_reached"] = _press(c, _ctl(row2, head))
    out["first_click"] = _since(based, n_b)
    out["first_looks"] = _since(longs, n_l, 0)
    out["first_grown"] = _wait(c, _ctl(row2, str(note)), 5)
    out["said2"] = said2
    out["text2"] = c.js(f"({row2}).querySelector('[data-testid=\"session-live-text\"]').textContent")
    return out
