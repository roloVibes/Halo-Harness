"""tests.helpers.studio_session_paths -- Halo 3.6.0.36, point 4 (the owner: "when halo gives a full path of a deliverable
or file, can it launch the file explorer when clicked and go to the folder that hosts that file?"), through real clicks
in headless Chrome over tests/helpers/studio_session_rig.py (no model is called). Run by
tests/test_studio_session_live.py through tests/helpers/studio_session_live.py:

    python -m tests.helpers.studio_session_live paths   a full path in a text row (plain and in inline code) and in a
                                                        tool row's target and result is a control; a click posts it to
                                                        POST files/reveal (halo_harness.reveal.reveal is a stand-in in
                                                        this process: nothing opens); a path Studio could not show says
                                                        why under it; a drag over a path selects it and asks nothing;
                                                        the row's text is what it was

The last stdout line is a JSON object of what it saw."""
from __future__ import annotations

import os
import time
from pathlib import Path

COL = "document.querySelector('[data-testid=\"session-live-detail\"]')"
LINES = "[...document.querySelectorAll('[data-testid=\"session-live-line\"]')]"
TEXT_ROW = f"{LINES}.filter((l) => l.dataset.kind === 'text' && l.textContent.includes('PATHS-ROW')).pop()"
TOOL_ROW = f"{LINES}.filter((l) => l.dataset.kind === 'tool' && l.textContent.includes('report.md')).pop()"
PATHS = "[data-testid=\"session-live-path\"]"


def _asked(asked: list, n: int, wait: float = 10.0) -> list:
    end = time.time() + wait
    while len(asked) < n and time.time() < end:
        time.sleep(0.1)
    time.sleep(0.3)  # nothing more arrives after it
    return list(asked)


def _line(c, expr: str) -> list:
    """The widest drawn line of the inline element `expr` (a long path wraps: its bounding box's middle can be another
    word of the row, and its first fragment can be an empty one at the end of the line before), scrolled into view:
    [left, top, right, bottom] and whether a press at its middle reaches it."""
    c.js(f"({expr}).scrollIntoView({{block: 'center'}}), 1")
    time.sleep(0.2)
    return c.js(f"(() => {{ const r = [...({expr}).getClientRects()].sort((x, y) => y.width - x.width)[0]; const at = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);"
                f" return [r.left, r.top, r.right, r.bottom, at === ({expr}) || ({expr}).contains(at)]; }})()") or [0, 0, 0, 0, False]


def _press(c, expr: str) -> bool:
    r = _line(c, expr)
    c.click((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    return bool(r[4])


def paths(c, rig) -> dict:
    from halo_harness import reveal
    from tests.helpers.studio_live_rig import Live
    asked: list = []
    saved = reveal.reveal
    reveal.reveal = lambda path, **kw: asked.append(path) or ("" if Path(os.path.expanduser(path)).exists() else reveal.NOT_HERE)
    try:
        return {**_scene(c, rig, Live(rig), asked), "not_here": reveal.NOT_HERE}
    finally:
        reveal.reveal = saved


def _scene(c, rig, lv, asked: list) -> dict:
    out: dict = {}
    report = rig.proj / "out" / "report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("# report\n", encoding="utf-8")
    gone = rig.proj / "out" / "gone.md"
    said = f"PATHS-ROW the report is at {report}. The code: `{rig.proj / 'basket.py'}`; and {gone} is not there."
    c.go(rig.url("session"))
    c.wait(f"!!{COL}", 40)
    time.sleep(0.8)
    lv.say("implementer", said)
    lv.tool("implementer", "Read", "paths-1", current=str(report))
    lv.result("implementer", "paths-1", f"read {report}\n1 line", tool="Read")
    c.wait(f"!!{TEXT_ROW} && {TEXT_ROW}.querySelectorAll('{PATHS}').length >= 3 && !!{TOOL_ROW}?.querySelector('.slv-target {PATHS}')", 20)
    body = f"{TEXT_ROW}.querySelector('[data-testid=\"session-live-text\"]')"
    out["said"] = said
    out["text_before"] = c.js(f"{body}.textContent")
    out["text_paths"] = c.js(f"[...{TEXT_ROW}.querySelectorAll('{PATHS}')].map((e) => e.textContent)")
    out["want_paths"] = [str(report), str(rig.proj / "basket.py"), str(gone)]
    out["tool_paths"] = c.js(f"[...{TOOL_ROW}.querySelectorAll('{PATHS}')].map((e) => [e.closest('.slv-target, .slv-result') ? e.closest('.slv-target, .slv-result').className : '', e.textContent])")
    first = f"{TEXT_ROW}.querySelectorAll('{PATHS}')[0]"
    r = _line(c, first)
    c.drag(r[0] + 2, (r[1] + r[3]) / 2, r[2] - 2, (r[1] + r[3]) / 2)
    out["drag_selected"] = c.js("String(window.getSelection())")
    out["drag_asked"] = _asked(asked, 1, 2.0)
    c.js("window.getSelection().removeAllRanges(), 1")
    out["click_on_path"] = _press(c, first)
    out["click_asked"] = _asked(asked, 1)
    out["row_chosen"] = c.js(f"{TEXT_ROW}.dataset.target || ''")
    _press(c, f"{TEXT_ROW}.querySelectorAll('{PATHS}')[2]")
    _asked(asked, 2)
    try:
        c.wait(f"!!{TEXT_ROW}.querySelector('{PATHS}[data-why]')", 10)
    except TimeoutError:
        pass
    out["why"] = c.js(f"{TEXT_ROW}.querySelector('{PATHS}[data-why]')?.dataset.why || ''")
    out["why_shown"] = c.js(f"(() => {{ const e = {TEXT_ROW}.querySelector('{PATHS}[data-why]'); return e ? getComputedStyle(e, '::after').content : ''; }})()")
    out["text_after"] = c.js(f"{body}.textContent")
    _press(c, f"{TOOL_ROW}.querySelector('.slv-target {PATHS}')")
    out["tool_asked"] = _asked(asked, 3)
    out["tool_opened"] = c.js(f"{TOOL_ROW}.querySelector('.slv-tool').dataset.open || ''")
    return out
