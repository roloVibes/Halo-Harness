"""tests.helpers.studio_short_paths -- Halo 3.6.0.39 (the owner: "I want to click on files in the chat of halo
harness and then it open a browser to where that file is. So tired of copying locations"), the browser half: run
after 3.6.0.36's scene by tests/helpers/studio_session_paths.py `paths` (python -m tests.helpers.studio_session_live
paths), with halo_harness.reveal.reveal and reveal.target_in as stand-ins (nothing opens; `based` records each
reveal with its `base`, `looks` each look the page asked for).

* Feed: a text row with `out/report.md` (there), `gone.md` (not), `e.g.` and a version is drawn and grows over 50 stream
  frames with the pointer away: no look, no reveal, no control. A rest on `out/report.md` asks once (with the session's
  registry folder) and makes it a control; a rest on `gone.md` asks and leaves it plain. A click reveals it with the
  folder as `base`; a double click reveals once; a drag nothing; the row's text is what was said.
* Feed: a reply's fenced block carries its paths.
* Prompt panel: a reply's full path (a click once, a double click once, a drag nothing), its short name on a rest, and a
  `!echo out/report.md`'s output and its tool row.
"""
from __future__ import annotations

import time

FEED_ROWS = "[...document.querySelectorAll('[data-testid=\"session-live-line\"]')]"
PROMPT_ROWS = "[...document.querySelectorAll('[data-testid=\"prompt-line\"]')]"
SLASH_LINES = "[...document.querySelectorAll('[data-testid=\"prompt-slash-lines\"]')]"
PATHS = "[data-testid=\"session-live-path\"]"
NAME = "out/report.md"


def _plain(scope: str, text: str) -> str:
    """The plain span of a short name not found yet (no class, no role, no tab stop)."""
    return (f"[...({scope}).querySelectorAll('span')].find((e) => !e.className && !e.getAttribute('role') && "
            f"!e.hasAttribute('tabindex') && !e.children.length && e.textContent === {text!r})")


def _ctl(scope: str, text: str) -> str:
    return f"[...({scope}).querySelectorAll('{PATHS}')].find((e) => e.textContent === {text!r})"


def _park(c) -> None:
    c.mouse("mouseMoved", 2, 2)
    time.sleep(0.3)


def _rest(c, expr: str) -> bool:
    from tests.helpers.studio_session_paths import _line
    r = _line(c, expr)
    c.mouse("mouseMoved", (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    time.sleep(0.8)
    return bool(r[4])


def _dbl(c, expr: str) -> None:
    from tests.helpers.studio_session_paths import _line
    r = _line(c, expr)
    x, y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    c.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y, button="none", buttons=0)
    for n in (1, 2):
        c.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1, clickCount=n)
        c.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", buttons=0, clickCount=n)


def _drag(c, expr: str) -> str:
    from tests.helpers.studio_session_paths import _line
    r = _line(c, expr)
    mid = (r[1] + r[3]) / 2
    c.drag(r[0] + 3, mid, r[2] - 2, mid)
    sel = c.js("String(window.getSelection())")
    c.js("window.getSelection().removeAllRanges(), 1")
    return sel


def _wait(c, expr: str, timeout: float = 5.0) -> bool:
    try:
        return bool(c.wait(f"!!({expr}) && 1", timeout))
    except TimeoutError:
        return False


def _since(rec: list, n: int, settle: float = 1.0) -> list:
    time.sleep(settle)
    return [list(x) for x in rec[n:]]


def short_scene(c, rig, lv, based: list, looks: list) -> dict:
    from halo_harness.remote import registry
    from tests.helpers.studio_session_paths import _press
    out: dict = {}
    row_of_registry = registry.row(lv.sid) or {}
    cwd = row_of_registry.get("cwd")
    out["cwd"] = cwd
    out["proj"] = str(rig.proj)
    report = rig.proj / "out" / "report.md"

    # Feed: drawn and streamed with the pointer away: nothing asked
    _park(c)
    n_l, n_b = len(looks), len(based)
    said = f"SHORT-ROW see {NAME} and gone.md, e.g. v9.9.9.38 then"
    lv.say("tester", said)
    row = f"{FEED_ROWS}.filter((l) => l.dataset.kind === 'text' && l.textContent.includes('SHORT-ROW')).pop()"
    body = f"({row}).querySelector('[data-testid=\"session-live-text\"]')"
    _wait(c, row, 15)
    for i in range(50):
        piece = f" more{i} {NAME}"
        lv.say("tester", piece)
        said += piece
        time.sleep(0.02)
    out["streamed_whole"] = _wait(c, f"{body}.textContent === {said!r}", 15)
    out["said"] = said
    out["drawn"] = {"looks": _since(looks, n_l), "reveals": _since(based, n_b, 0),
                    "controls": c.js(f"({row}).querySelectorAll('{PATHS}').length")}
    out["text_before"] = c.js(f"{body}.textContent")
    out["plain_html"] = c.js(f"({_plain(row, 'gone.md')})?.outerHTML || ''")

    # a rest on a file that is there: one look with the session's folder, then a control
    n_l = len(looks)
    out["rest_reached"] = _rest(c, _plain(row, NAME))
    out["rest_control"] = _wait(c, _ctl(row, NAME), 5)
    out["rest_looks"] = _since(looks, n_l)
    # a rest on a name that is not there: a look, and it stays plain
    n_l = len(looks)
    _rest(c, _plain(row, "gone.md"))
    out["gone_looks"] = _since(looks, n_l)
    out["gone_plain"] = [c.js(f"!!({_plain(row, 'gone.md')})"), c.js(f"!!({_ctl(row, 'gone.md')})")]
    # a click reveals it from the session's folder; a double click once; a drag nothing
    n_b = len(based)
    out["click_reached"] = _press(c, _ctl(row, NAME))
    out["click"] = _since(based, n_b)
    out["row_chosen"] = c.js(f"({row}).dataset.target || ''")
    n_b = len(based)
    _dbl(c, _ctl(row, NAME))
    out["double"] = _since(based, n_b)
    n_b = len(based)
    out["drag_selected"] = _drag(c, _ctl(row, NAME))
    out["drag"] = _since(based, n_b)
    out["text_after"] = c.js(f"{body}.textContent")

    # Feed: a reply's fenced block carries its paths (the name is known by now: a control at once)
    _park(c)
    fence = f"FENCE-ROW the file:\n```\n{report}\n{NAME}\n```\ndone"
    lv.say("docs", fence)
    frow = f"{FEED_ROWS}.filter((l) => l.dataset.kind === 'text' && l.textContent.includes('FENCE-ROW')).pop()"
    _wait(c, f"({frow}) && ({frow}).querySelectorAll('.reply-code-body {PATHS}').length >= 2", 15)
    out["fence"] = c.js(f"[...({frow}).querySelectorAll('.reply-code-body {PATHS}')].map((e) => e.textContent)")
    out["fence_code"] = c.js(f"({frow}).querySelector('.reply-code-body')?.textContent || ''")
    n_b = len(based)
    _press(c, _ctl(f"({frow}).querySelector('.reply-code-body')", str(report)))
    out["fence_click"] = _since(based, n_b)

    try:  # its own key: the Feed's results stand whatever the Prompt panel does
        out["prompt"] = _prompt(c, rig, lv, based, looks, report)
    except Exception as e:  # noqa: BLE001
        prow = f"{PROMPT_ROWS}.filter((l) => l.textContent.includes('PROMPT-ROW')).pop()"
        frow = f"{FEED_ROWS}.filter((l) => l.textContent.includes('PROMPT-ROW')).pop()"
        out["prompt"] = {"error": f"{type(e).__name__}: {e}"[:400],
                         "row_html": c.js(f"(({prow})?.outerHTML || '').slice(0, 1500)"),
                         "feed_paths": c.js(f"[...(({frow})?.querySelectorAll('{PATHS}') || [])]"
                                            ".map((e) => e.textContent)")}
    return out


def _prompt(c, rig, lv, based: list, looks: list, report) -> dict:
    """The Prompt panel of the rig's session (a fresh page: nothing found yet)."""
    from tests.helpers.studio_prompt import enter, typed
    from tests.helpers.studio_session_paths import _press
    out: dict = {}
    # a tall window: in the full layout the panel's newest row sat under its composer (a press reached the box)
    c.call("Emulation.setDeviceMetricsOverride", width=1500, height=1500, deviceScaleFactor=1, mobile=False)
    c.go(rig.url("session", f"&session={lv.sid}&prompt=1"))
    c.wait("!!document.querySelector('[data-testid=\"prompt-detail\"]') && 1", 40)
    time.sleep(0.8)
    _park(c)
    n_l, n_b = len(looks), len(based)
    lv.say("main", f"PROMPT-ROW the report: {report} and {NAME} here")
    prow = f"{PROMPT_ROWS}.filter((l) => l.textContent.includes('PROMPT-ROW')).pop()"
    out["drawn"] = _wait(c, _ctl(prow, str(report)), 15)
    box = ("(e) => { if (!e) return null; const r = e.getBoundingClientRect();"
           " return [r.left, r.top, r.right, r.bottom].map(Math.round); }")
    q = "document.querySelector"
    out["geometry"] = c.js(f"(() => {{ const b = {box}; return {{feed: b({q}('[data-testid=\"prompt-feed\"]')),"
                           f" row: b({prow}), input: b({q}('[data-testid=\"prompt-input\"]')),"
                           " view: [innerWidth, innerHeight]}; })()")
    out["drawn_asked"] = [_since(looks, n_l), _since(based, n_b, 0)]
    out["short_plain"] = [c.js(f"!!({_plain(prow, NAME)})"), c.js(f"!!({_ctl(prow, NAME)})")]
    text0 = c.js(f"({prow}).textContent")
    # the full path: one click, one double click, one drag
    n_b = len(based)
    out["full_reached"] = _press(c, _ctl(prow, str(report)))
    out["full_click"] = _since(based, n_b)
    out["full_why"] = c.js(f"({_ctl(prow, str(report))})?.dataset.why || ''")
    n_b = len(based)
    _dbl(c, _ctl(prow, str(report)))
    out["full_double"] = _since(based, n_b)
    n_b = len(based)
    out["full_drag_selected"] = _drag(c, _ctl(prow, str(report)))
    out["full_drag"] = _since(based, n_b)
    # the short name: a rest finds it, a click shows it from the session's folder
    n_l = len(looks)
    out["view_only"] = c.js("!!document.querySelector('[data-testid=\"owner-tab-row\"]')")
    out["rest_reached"] = _rest(c, _plain(prow, NAME))
    out["rest_control"] = _wait(c, _ctl(prow, NAME), 5)
    out["rest_looks"] = _since(looks, n_l)
    n_b = len(based)
    if out["rest_control"]:
        _press(c, _ctl(prow, NAME))
    out["short_click"] = _since(based, n_b)
    out["text_same"] = c.js(f"({prow}).textContent") == text0
    # a `!echo` line: its output and its tool row's target carry the name (found already: controls at once)
    from halo_harness.permissions import Decision
    eng = rig.session.permission_engine
    had = eng.__dict__.get("decide")
    eng.decide = lambda name, inp, tool=None: Decision(
        "allow" if str((inp or {}).get("command", "")).startswith("echo") else "deny", "the test")
    try:
        typed(c, f"!echo {NAME}")
        enter(c)
        lines = f"{SLASH_LINES}.filter((x) => x.textContent.includes({NAME!r})).pop()"
        tools = f"{PROMPT_ROWS}.filter((l) => l.dataset.kind === 'tool')"
        tool = f"{tools}.filter((l) => l.textContent.includes({NAME!r})).pop()"
        out["slash_control"] = _wait(c, _ctl(lines, NAME), 15)
        out["tool_control"] = _wait(c, _ctl(tool, NAME), 10)
        out["tool_text"] = c.js(f"({tool})?.textContent || ''")
        out["tools_seen"] = c.js(f"{tools}.map((l) => l.textContent.slice(0, 120))")
        out["slash_seen"] = c.js(f"{SLASH_LINES}.map((x) => x.textContent.slice(0, 120))")
        out["box_after"] = c.js("document.querySelector('[data-testid=\"prompt-input\"]')?.value ?? null")
        n_b = len(based)
        if out["slash_control"]:
            _press(c, _ctl(lines, NAME))
        out["slash_click"] = _since(based, n_b)
        n_b = len(based)
        if out["tool_control"]:
            _press(c, _ctl(tool, NAME))
        out["tool_click"] = _since(based, n_b)
    finally:
        if had is None:
            eng.__dict__.pop("decide", None)
        else:
            eng.decide = had
    return out
