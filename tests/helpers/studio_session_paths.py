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
    # Each line box cut to what can be SEEN of it: a tool row's target is cut with "..." and the path's own box goes on
    # past the cut, under what lies beside the row (a long temp folder, as macOS has: the press landed on another panel)
    return c.js(f"(() => {{ const el = ({expr}); let rs = [...el.getClientRects()].map((q) => [q.left, q.top, q.right, q.bottom]);"
                " for (let a = el.parentElement; a; a = a.parentElement) { const s = getComputedStyle(a); if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;"
                "   const b = a.getBoundingClientRect(); rs = rs.map(([l, t, r, u]) => [Math.max(l, b.left), Math.max(t, b.top), Math.min(r, b.right), Math.min(u, b.bottom)]); }"
                " rs = rs.filter(([l, t, r, u]) => r - l > 4 && u - t > 4).sort((x, y) => (y[2] - y[0]) - (x[2] - x[0]));"
                " const r = rs[0]; if (!r) return [0, 0, 0, 0, false];"
                " const at = document.elementFromPoint((r[0] + r[2]) / 2, (r[1] + r[3]) / 2); return [r[0], r[1], r[2], r[3], at === el || el.contains(at)]; })()") or [0, 0, 0, 0, False]


def _press(c, expr: str) -> bool:
    r = _line(c, expr)
    c.click((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    return bool(r[4])


def paths(c, rig) -> dict:
    """3.6.0.36's scene, then 3.6.0.39's (tests/helpers/studio_short_paths.py) on the same page: reveal.reveal and
    reveal.target_in are stand-ins (nothing opens); `based` records each reveal with its `base`, `looks` each look."""
    from halo_harness import reveal
    from halo_harness.studio import files_api
    from tests.helpers.studio_live_rig import Live
    from tests.helpers.studio_short_paths import short_scene
    from tests.helpers.studio_space_paths import space_scene
    asked: list = []
    based: list = []
    looks: list = []
    longs: list = []  # each reveal.longest the route made (the real one answers)
    bodies: list = []  # each body that reached the route past its guards (a 422 one too)
    real_longest, real_problems = reveal.longest, files_api._problems

    def longest(path, more):
        longs.append((path, more))
        return real_longest(path, more)

    def problems(body):
        bodies.append(body)
        return real_problems(body)

    def target_in(text, base):
        looks.append((text, base))
        t = os.path.expanduser(text)
        p = Path(t) if os.path.isabs(t) else (Path(base) / text if base else None)
        return p if p is not None and p.exists() else None

    def stand_in(path, **kw):
        asked.append(path)
        based.append((path, kw.get("base")))
        p = Path(os.path.expanduser(path))
        p = p if p.is_absolute() else (Path(kw["base"]) / path if kw.get("base") else None)
        return "" if p is not None and p.exists() else reveal.NOT_HERE
    saved, saved_in = reveal.reveal, getattr(reveal, "target_in", None)
    reveal.reveal, reveal.target_in = stand_in, target_in
    reveal.longest, files_api._problems = longest, problems
    try:
        lv = Live(rig)
        out = {**_scene(c, rig, lv, asked), "not_here": reveal.NOT_HERE}
        try:  # its own key: a fault here never hides what 3.6.0.36's checks saw
            out["short"] = short_scene(c, rig, lv, based, looks)
        except Exception as e:  # noqa: BLE001
            out["short"] = {"error": f"{type(e).__name__}: {e}"[:600]}
        try:  # its own key too (X8: a full path with a space)
            out["space"] = space_scene(c, rig, lv, based, longs, bodies)
        except Exception as e:  # noqa: BLE001
            out["space"] = {"error": f"{type(e).__name__}: {e}"[:600]}
        return out
    finally:
        reveal.longest, files_api._problems = real_longest, real_problems
        reveal.reveal = saved
        if saved_in is None:
            del reveal.target_in
        else:
            reveal.target_in = saved_in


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
    mid = (r[1] + r[3]) / 2
    # The selecting drag begins 12 px inside the path: a press 2 px inside the first character at the left edge of a
    # wrapped line starts no selection in Chrome (measured 2026-12-02 with a temp folder as long as macOS's: every
    # other start selected). That drag is the second one here: nothing selected, and still no click.
    c.drag(r[0] + 12, mid, r[2] - 2, mid)
    out["drag_selected"] = c.js("String(window.getSelection())")
    out["drag_asked"] = _asked(asked, 1, 2.0)
    c.js("window.getSelection().removeAllRanges(), 1")
    c.js(f"({first}).style.userSelect = 'none', 1")  # a drag the browser selects nothing for, made so for this one drag
    c.drag(r[0] + 12, mid, r[2] - 2, mid)
    out["bare_drag"] = [c.js("String(window.getSelection())"), _asked(asked, 1, 2.0)]
    c.js(f"({first}).style.userSelect = '', window.getSelection().removeAllRanges(), 1")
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
    out["tool_reached"] = _press(c, f"{TOOL_ROW}.querySelector('.slv-target {PATHS}')")
    out["tool_asked"] = _asked(asked, 3)
    out["tool_opened"] = c.js(f"{TOOL_ROW}.querySelector('.slv-tool').dataset.open || ''")
    return out
