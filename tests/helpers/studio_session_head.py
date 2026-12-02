"""tests.helpers.studio_session_head -- Halo 3.6.0.36: the Session Feed's head and what the owner asked of it, through
real clicks in headless Chrome over tests/helpers/studio_session_rig.py (no model is called). Run by
tests/test_studio_session_live.py through tests/helpers/studio_session_live.py:

    python -m tests.helpers.studio_session_live head   point 10: the head is one row (the counts, the mode word, the
                                                       session in words, Follow, Screenshot, Export), no Steer,
                                                       Thinking, agent or kind pick, Change session or LIVE word; the
                                                       buttons hold still while lines arrive and a pin's chip comes;
                                                       a row's "steer ▸" opens the Steer box with Pause and Stop;
                                                       Follow is on at load, a scroll up pauses it and a scroll back
                                                       to the newest row takes it again

The last stdout line is a JSON object of what it saw."""
from __future__ import annotations

import time

COL = "document.querySelector('[data-testid=\"session-live-detail\"]')"
HEAD = f"{COL}.querySelector('.slv-head')"
LINES = "[...document.querySelectorAll('[data-testid=\"session-live-line\"]')]"
SCROLL = "document.querySelector('[data-testid=\"session-live-scroll\"]')"
BOX = f"{COL}.querySelector('[data-testid=\"session-live-steer\"]')"
ENDS = ("session-live-follow", "session-live-screenshot", "trace-export")


def _ends(c) -> dict:
    """Where the head's buttons stand: each one's left and right edge, by its testid."""
    return c.js(f"Object.fromEntries([...{HEAD}.querySelectorAll('button')].filter((b) => {list(ENDS)!r}.includes(b.dataset.testid))"
                ".map((b) => { const r = b.getBoundingClientRect(); return [b.dataset.testid, [Math.round(r.left), Math.round(r.right)]]; }))") or {}


def _row(c) -> dict:
    """The head's height and the tops and bottoms of the things drawn in it (the plan's list, open on a click, aside)."""
    return c.js(f"""(() => {{ const h = {HEAD}, hr = h.getBoundingClientRect();
      const kids = [...h.children].filter((e) => !e.classList.contains('slv-plan') && e.getBoundingClientRect().width > 0);
      return {{ height: Math.round(hr.height), tops: kids.map((e) => Math.round(e.getBoundingClientRect().top - hr.top)),
               bottoms: kids.map((e) => Math.round(hr.bottom - e.getBoundingClientRect().bottom)) }}; }})()""") or {}


def head(c, rig) -> dict:
    from tests.helpers.studio_live_rig import Live
    from tests.helpers.studio_session_steer import hover
    lv = Live(rig)
    out: dict = {}
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && !!{HEAD}", 40)
    time.sleep(0.8)
    out["follow_at_load"] = c.js(f"[{COL}.dataset.follow || '', {HEAD}.querySelector('[data-testid=\"session-live-follow\"]')?.getAttribute('aria-pressed')]")
    out["controls"] = c.js(f"[...{HEAD}.querySelectorAll('button, select')].filter((b) => b.getBoundingClientRect().width > 0)"
                           ".map((b) => b.dataset.testid || b.tagName.toLowerCase())")
    out["kicker"] = c.js(f"[...{HEAD}.querySelectorAll('.glance-kicker')].map((e) => e.textContent)")
    out["ends_first"] = _ends(c)
    lv.say("main", "MAIN reads the basket first. ")
    for i in range(40):
        lv.tool(("tester", "docs")[i % 2], "Read", f"head-{i}")
    c.wait(f"{LINES}.filter((l) => l.dataset.kind === 'tool').length >= 40 && {LINES}.some((l) => l.textContent.includes('MAIN reads'))", 20)
    time.sleep(0.4)
    out["row"] = _row(c)
    w = f"{HEAD}.querySelector('[data-testid=\"session-feed-words\"]')"
    out["words"] = c.js(f"(() => {{ const e = {w}; if (!e) return null; const s = getComputedStyle(e); return {{ text: e.textContent, title: e.title, "
                        "nowrap: s.whiteSpace === 'nowrap', ellipsis: s.textOverflow === 'ellipsis' }}; })()")
    out["others"] = c.js(f"!!{HEAD}.querySelector('[data-testid=\"session-feed-others\"]')")
    # a pin's chip comes: the buttons at the row's end do not move
    tag = f"{LINES}.filter((l) => l.dataset.key === '{lv.key('tester')}').pop().querySelector('[data-testid=\"session-live-tag\"]')"
    c.js(f"{tag}.scrollIntoView({{block: 'center'}}); 1")
    c.click_on(tag)
    c.wait(f"!!{HEAD}.querySelector('[data-testid=\"session-live-pinned\"]') && 1", 5)
    out["ends_pinned"] = _ends(c)
    out["row_pinned"] = _row(c)
    c.click_on(f"{HEAD}.querySelector('[data-testid=\"session-live-pinned\"]')")
    c.wait(f"!{COL}.dataset.pinned && 1", 5)
    # steering opens from a row: main's row's "steer ▸"
    main = f"{LINES}.filter((l) => l.dataset.key === '{lv.key('main')}').pop()"
    btn = f"{main}.querySelector('[data-testid=\"session-live-steer-tag\"]')"
    hover(c, f"{main}.querySelector('[data-testid=\"session-live-tag\"]')", btn)
    c.click_on(btn)
    try:
        c.wait(f"!!{BOX} && 1", 10)
    except TimeoutError:
        pass
    out["row_steer"] = c.js(f"(() => {{ const b = {BOX}; if (!b) return null; const t = (id) => b.querySelector(`[data-testid=\"${{id}}\"]`)?.textContent.trim() || ''; "
                            "return { key: b.dataset.key, pause: t('session-live-pause'), stop: t('session-live-stop') }; })()")
    out["main_key"] = lv.key("main")
    c.key("Escape")
    chip = f"{HEAD}.querySelector('[data-testid=\"session-live-pinned\"]')"
    if c.js(f"!!{chip}"):  # the row's steer pinned main: every agent again
        c.click_on(chip)
        c.wait(f"!{COL}.dataset.pinned && 1", 5)
    time.sleep(0.3)
    # Follow: a scroll up pauses it; a scroll back to the newest row takes it again (no pill click)
    c.js(f"{SCROLL}.scrollTop = 0; 1")
    out["paused"] = c.wait(f"!{COL}.dataset.follow && 'paused'", 5) or False
    c.js(f"{SCROLL}.scrollTop = {SCROLL}.scrollHeight; 1")
    try:
        out["back"] = c.wait(f"{COL}.dataset.follow === 'true' && 'following'", 5)
    except TimeoutError:
        out["back"] = False
    return out


STRIP = f"{COL}.querySelector('.slv-strip')"
TL_KEY = "halo.studio.session-timeline"


def _strip(c) -> dict:
    btn = f"{HEAD}.querySelector('[data-testid=\"session-live-timeline-toggle\"]')"
    return c.js(f"({{ strip: !!{STRIP}, lanes: !!{COL}.querySelector('[data-testid=\"session-live-timeline\"]'), "
                f"pressed: {btn}?.getAttribute('aria-pressed') ?? null, title: {btn}?.title ?? null, label: {btn}?.textContent.trim() ?? null, "
                f"kept: localStorage.getItem('{TL_KEY}') }})") or {}


def timeline(c, rig) -> dict:
    """Point 8 (the owner: "the timeline in studio session, cool but little usefulness, have that as a button if a user
    wants to see that but default off"): no strip at load; the head's Timeline draws it and this browser keeps the
    choice (a reload draws it again); a second click hides it."""
    out: dict = {}
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && !!{HEAD}", 40)
    time.sleep(1.0)
    out["at_load"] = _strip(c)
    btn = f"{HEAD}.querySelector('[data-testid=\"session-live-timeline-toggle\"]')"
    if c.js(f"!!{btn}"):
        c.click_on(btn)
        try:
            c.wait(f"!!{STRIP} && 1", 10)
        except TimeoutError:
            pass
    out["on"] = _strip(c)
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && !!{HEAD}", 40)
    time.sleep(1.0)
    out["reloaded"] = _strip(c)
    if c.js(f"!!{btn}"):
        c.click_on(btn)
        try:
            c.wait(f"!{STRIP} && 1", 10)
        except TimeoutError:
            pass
    out["off"] = _strip(c)
    return out
