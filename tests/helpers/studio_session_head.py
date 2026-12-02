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
      return {{ height: Math.round(hr.height), width: Math.round(hr.width), widths: kids.map((e) => Math.round(e.getBoundingClientRect().width)),
               tops: kids.map((e) => Math.round(e.getBoundingClientRect().top - hr.top)),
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
                        "nowrap: s.whiteSpace === 'nowrap', ellipsis: s.textOverflow === 'ellipsis' }; })()")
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
    close = f"{BOX}?.querySelector('[data-testid=\"session-live-steer-close\"]')"
    if c.js(f"!!{close}"):  # the box closed and the keyboard out of its field (typing a steer holds the view by design)
        c.click_on(close)
    c.js("document.activeElement?.blur(); 1")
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


FULL_BTN = f"{HEAD}.querySelector('[data-testid=\"session-live-full-output\"]')"
TRANSCRIPT = "the session's transcript has"


def _of(kind: str, word: str) -> str:
    return f"{LINES}.filter((l) => l.dataset.kind === '{kind}' && l.textContent.includes('{word}')).pop()"


def _clamp(c, row: str, testid: str) -> dict:
    t = f"{row}.querySelector('[data-testid=\"{testid}\"]')"
    return c.js(f"(() => {{ const e = {t}; if (!e) return null; return {{ cut: e.scrollHeight > e.clientHeight + 4, "
                f"lines: Math.round(e.clientHeight / parseFloat(getComputedStyle(e).lineHeight)), "
                f"more: {row}.querySelector('[data-testid=\"live-show-all\"]')?.textContent || '' }}; }})()") or {}


def full(c, rig) -> dict:
    """Point 7 (the owner: "i want a few more lines before being cut off ... add a button to show the full output so i
    can follow the full output"): a thought and a talk show eight lines before "show all"; a hand-back shows about
    twice what it did and says "show all" where it is cut; texts and results are kept to 20000 characters and a cut
    says where the whole is; Full output makes every row whole, the later ones too, and Follow keeps working; then 300
    rows of 4000 characters with Full output on (the page's rows and characters are counted, and it still answers)."""
    from tests.helpers.studio_live_rig import Live
    lv = Live(rig)
    out: dict = {}
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && !!{HEAD}", 40)
    time.sleep(0.8)
    out["button"] = c.js(f"[{FULL_BTN}?.textContent.trim() ?? null, {FULL_BTN}?.getAttribute('aria-pressed') ?? null, {FULL_BTN}?.title ?? null, "
                         "localStorage.getItem('halo.studio.session-full-output')]")
    lv.think("implementer", "fA", "".join(f"Line {i}: the rounding goes before the tax.\n" for i in range(14)), end=True, ms=900)
    lv.talk("main", "implementer", "".join(f"Task line {i}: fix the discount order.\n" for i in range(14)))
    lv.state("docs", state="done", last_text="".join(f"hand-back {i:04d} " for i in range(200)))  # 3000 characters
    lv.say("researcher", "TEXT5K " + "x" * 4987 + " END5K")  # found by its end (a cut start would lose TEXT5K)
    lv.tool("tester", "Bash", "full-t1", "cat big.txt")
    lv.result("tester", "full-t1", "\n".join(f"R6K line {i:04d} " + "y" * 40 for i in range(120)))  # 6000 characters
    lv.tool("tester", "Bash", "full-t2", "cat huge.txt")
    lv.result("tester", "full-t2", "\n".join(f"R25K line {i:04d} " + "z" * 40 for i in range(500)))  # 25500 characters
    lv.say("reviewer", "TEXT25K " + "w" * 24985 + " END25K")  # its start is cut: found by its end
    c.wait(f"!!{_of('thinking', 'Line 13')} && !!{_of('talk', 'Task line 13')} && !!{_of('output', 'hand-back 0000')} && "
           f"!!{_of('text', 'END25K')} && !!{_of('tool', 'huge.txt')}?.querySelector('[data-testid=\"session-live-result\"]')", 20)
    time.sleep(0.5)
    out["think8"] = _clamp(c, _of("thinking", "Line 13"), "live-think-text")
    out["talk8"] = _clamp(c, _of("talk", "Task line 13"), "live-talk-text")
    o = _of("output", "hand-back 0000")
    out["out_cut"] = c.js(f"[{o}.querySelector('.slv-out-text').textContent.length, {o}.querySelector('[data-testid=\"live-show-all\"]')?.textContent || '']")
    if (out.get("out_cut") or [0, ""])[1]:
        c.click_on(f"{o}.querySelector('[data-testid=\"live-show-all\"]')")
    time.sleep(0.3)
    out["out_all"] = c.js(f"[{o}.querySelector('.slv-out-text').textContent.length, {o}.querySelector('[data-testid=\"live-show-all\"]')?.textContent || '']")
    out["text5k"] = c.js(f"{_of('text', 'END5K')}.querySelector('[data-testid=\"session-live-text\"]').textContent.length")
    t25 = c.js(f"{_of('text', 'END25K')}.querySelector('[data-testid=\"session-live-text\"]').textContent")
    out["text25k"] = [len(t25 or ""), (t25 or "")[:160]]
    # the clicks above may have scrolled the column (a scroll up pauses Follow): back to the newest row, following
    c.js(f"{SCROLL}.scrollTop = {SCROLL}.scrollHeight; 1")
    try:
        c.wait(f"{COL}.dataset.follow === 'true' && 1", 5)
    except TimeoutError:
        pass
    out["follow_before"] = c.js(f"{COL}.dataset.follow || ''")
    # Full output on: every row whole; a row that comes after it too; Follow holds the newest row
    c.click_on(FULL_BTN)
    c.wait(f"{FULL_BTN}.getAttribute('aria-pressed') === 'true' && 1", 5)
    lv.think("implementer", "fB", "".join(f"Later {i}: the thought after the button.\n" for i in range(14)), end=True, ms=500)
    c.wait(f"!!{_of('thinking', 'Later 13')}", 10)
    time.sleep(0.5)
    whole = lambda row, tid: c.js(f"(() => {{ const e = {row}.querySelector('[data-testid=\"{tid}\"]'); return !!e && e.scrollHeight <= e.clientHeight + 1 "  # noqa: E731
                                  f"&& !{row}.querySelector('[data-testid=\"live-show-all\"]'); }})()")
    tool6 = f"{_of('tool', 'big.txt')}.querySelector('[data-testid=\"session-live-full\"]')"
    out["full_on"] = {"kept": c.js("localStorage.getItem('halo.studio.session-full-output')"),
                      "think": whole(_of("thinking", "Line 13"), "live-think-text"), "talk": whole(_of("talk", "Task line 13"), "live-talk-text"),
                      "later": whole(_of("thinking", "Later 13"), "live-think-text"),
                      "out": c.js(f"{o}.querySelector('.slv-out-text').textContent.length"),
                      "tool_open": c.js(f"!!{tool6} && {tool6}.textContent.length"), "tool_box": c.js(f"getComputedStyle({tool6}).maxHeight"),
                      "follow": c.js(f"{COL}.dataset.follow || ''"),
                      "at_bottom": c.js(f"{SCROLL}.scrollHeight - {SCROLL}.scrollTop - {SCROLL}.clientHeight < 30")}
    # 7c, read from the open results (Full output opens every tool row; the click-to-open row has its own test)
    r6, r25 = (c.js(f"{_of('tool', w)}.querySelector('[data-testid=\"session-live-full\"]')?.textContent || ''") or "" for w in ("big.txt", "huge.txt"))
    out["r6k"], out["r25k"] = len(r6), [len(r25), r25[-220:]]
    out.update(flood_full(c, lv))
    c.click_on(FULL_BTN)
    c.wait(f"{FULL_BTN}.getAttribute('aria-pressed') === 'false' && 1", 30)
    time.sleep(0.5)
    out["full_off"] = {"kept": c.js("localStorage.getItem('halo.studio.session-full-output')"),
                       "think": _clamp(c, _of("thinking", "Line 13"), "live-think-text")}
    return out


def flood_full(c, lv) -> dict:
    """7d: 300 tool rows with a 4000-character result each, Full output on: the rows and characters the page holds, and
    that it still answers (the newest row in view, a click on Full output taken)."""
    has = lambda i: (f"{LINES}.some((l) => l.querySelector('.slv-target')?.textContent.trim() === 'flood-{i}' "  # noqa: E731
                     "&& l.querySelector('[data-testid=\"session-live-full\"]'))")
    for i in range(300):
        lv.tool(("tester", "docs")[i % 2], "Bash", f"fl-{i}", f"flood-{i}")
        lv.result(("tester", "docs")[i % 2], f"fl-{i}", "\n".join(f"flood {i} line {j:03d} " + "q" * 60 for j in range(50)))
        if i % 25 == 24:  # paced as the live scene's flood is: the page takes each batch before the next
            c.wait(has(i), 60)
    c.wait(has(299), 60)
    time.sleep(1.0)
    return {"flood": c.js(f"""(() => {{ const s = {SCROLL};
      return {{ rows: {LINES}.length, open: s.querySelectorAll('[data-testid=\"session-live-full\"]').length, chars: s.textContent.length,
               follow: {COL}.dataset.follow || '', at_bottom: s.scrollHeight - s.scrollTop - s.clientHeight < 30, height: s.scrollHeight }}; }})()""")}
