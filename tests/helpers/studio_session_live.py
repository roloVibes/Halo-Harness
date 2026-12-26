"""tests.helpers.studio_session_live -- Session's Live column (Halo 3.1.5.0
R3) through real clicks, keys and the pointer in headless Chrome on the
driver base (tests/helpers/chrome_driver.Driver), over
tests/helpers/studio_session_rig.py with three extra agents and scripted feed
frames (tests/helpers/studio_live_rig.py). tests/test_studio_session_live.py
runs it as a subprocess with a scrubbed environment:

    python -m tests.helpers.studio_session_live live   the default arrangement, two agents' lines interleaved in
                                                       arrival order with their tags, a tool row's clock and its
                                                       result, Follow paused by a scroll up and the pill, a tag
                                                       pinning and Esc unpinning, a hovered line lighting its
                                                       node, an ask landing as a card, a spawn and a hand-back,
                                                       1000 lines and the DOM cap; 3.1.7.0 R1: Fleet's time and
                                                       KIND columns, the narrow layout, a tool row's whole result
                                                       (tests/helpers/studio_session_insight.py)
    python -m tests.helpers.studio_session_live runmark
                                                       3.6.0.40: a workflow run's node ends once per way a run
                                                       ends (ran to its end without a success, stopped, a success,
                                                       failed): its lane's last line, its tag's state, glyph and
                                                       glyph colour, its STATE line's state
    python -m tests.helpers.studio_session_live runaway
                                                       3.6.0.44: a run's helpers start and the run ends while
                                                       another section shows; back on Session, the Feed's rows

The last stdout line is a JSON object of what it saw (exit 2: no Chrome).
No model is called."""
from __future__ import annotations

import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tests.helpers.chrome_driver import Driver  # noqa: E402

COL = "document.querySelector('[data-testid=\"session-live-detail\"]')"
LINES = "[...document.querySelectorAll('[data-testid=\"session-live-line\"]')]"
SCROLL = "document.querySelector('[data-testid=\"session-live-scroll\"]')"
# 3.6.0.2 R15: the session's drawing holds its boxes and the rows in them (the page has read GET live)
DRAWN = ("document.querySelectorAll('[data-testid=\"session-map\"] :is([data-testid=\"session-lit-box\"], "
         "[data-testid=\"session-map-row\"])').length >= 3")
# 3.6.0.40: a workflow run's node as crew/runner_session.py leaves it at its end, one per way a run ends: the row's
# state is "done" only for a success and "failed" for every other end; how the run ended is in `square` (the end words,
# the life, the success). name: (life, success, the end words)
RUN_ENDS = {"run-ended": ("done", False, "ran to its end · task: not met · verified: self-reported · not a success"),
            "run-stopped": ("stopped", False, "stopped by you · task: not known · verified: none · not a success"),
            "run-done": ("done", True, "ran to its end · task: met · verified: self-reported · a success"),
            "run-failed": ("failed", False, "failed · task: not known · verified: none · not a success")}
PROBE = """(root, v) => { const s = document.createElement('span'); s.style.color = `var(${v})`; root.appendChild(s);
  const c = getComputedStyle(s).color; s.remove(); return c; }"""
# an agent's lane in the Feed: [its last line's tag state, the tag's glyph, the glyph's colour, the state of its newest
# STATE line]; null before the lane has a line
MARK = f"""(key) => {{ const ls = [...({COL}?.querySelectorAll('[data-testid="session-live-line"]') || [])]
    .filter((l) => l.dataset.key === key);
  const t = ls[ls.length - 1]?.querySelector('[data-testid="session-live-tag"]'), g = t?.querySelector('.slv-glyph');
  const s = ls.map((l) => l.querySelector('.slv-state')).filter(Boolean).pop();
  return t ? [t.dataset.state || '', g?.textContent || '', g ? getComputedStyle(g).color : '', s?.dataset.state || '']
    : null; }}"""


def lines(c) -> list:
    return c.js(f"{LINES}.map((l) => [l.dataset.key, l.dataset.kind, l.querySelector('.slv-name').textContent, "
                "(l.querySelector('.slv-text, .slv-tool, .slv-ask, .slv-out') || l).textContent])") or []


def arrangement(c) -> dict:
    """3.6.0.0 R0a, the stage (`?open=all`, the drivers' door): each panel's place -- `main`, `left` / `right` (the
    drawer it is stacked in), or `closed` (a button in the view bar) -- and its width."""
    js = ("(() => { const v = document.querySelector('.section-view[data-section=\"session\"]'), out = {};"
          " for (const b of v.querySelectorAll('[data-testid=viewbar-btn]')) out[b.dataset.panel] = ['closed', 0];"
          " for (const c of v.querySelectorAll('.stage-main > .ws-cell, .stage-drawer > .ws-cell')) {"
          "  if (c.dataset.bar) continue;"  # a closed panel's title line in the full arrangement
          "  const d = c.closest('.stage-drawer'); out[c.dataset.panel] = [d ? d.dataset.side : 'main', Math.round(c.getBoundingClientRect().width)]; }"
          " return out; })()")
    return c.js(js) or {}


def live(c, rig) -> dict:
    from tests.helpers.studio_live_rig import Live
    lv = Live(rig)
    out: dict = {}
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && {DRAWN}", 40)  # 3.6.0.2 R15: boxes and the rows in them
    time.sleep(0.8)
    out["arrangement"] = arrangement(c)
    out["titles"] = c.js("Object.fromEntries(['session-map', 'session-live'].map((p) => [p, (document.querySelector("
                         "`[data-testid=\"${p}\"] [data-testid=\"panel-title\"]`)?.textContent || '').trim()]))")  # 3.6.0.2 R35
    out["follow_default"] = c.js(f"{COL}.dataset.follow === 'true'")
    from tests.helpers.studio_session_plan import first, plan_view  # 3.6.0.23 PV: the objective's row and the plan
    out.update(first(c))
    impl, res = lv.key("implementer"), lv.key("researcher")
    out["res_key"] = res
    lv.say("implementer", "ALPHA reads basket.py first. ")
    c.wait(f"{LINES}.some((l) => l.textContent.includes('ALPHA'))", 10)
    lv.say("researcher", "BRAVO checks the pricing notes. ")
    c.wait(f"{LINES}.some((l) => l.textContent.includes('BRAVO'))", 10)
    lv.tool("implementer", "Bash", "live-t1", "git status --short")
    c.wait(f"{LINES}.some((l) => l.dataset.kind === 'tool' && l.dataset.key === '{impl}')", 10)
    lv.say("researcher", " CHARLIE: the notes agree.")
    c.wait(f"{LINES}.some((l) => l.textContent.includes('CHARLIE'))", 10)
    got = [x for x in lines(c) if any(w in x[3] for w in ("ALPHA", "BRAVO", "git status --short"))]
    out["order"] = [[k == impl and "impl" or k == res and "res" or k, kind, name] for k, kind, name, _ in got]
    out["joined"] = any("BRAVO" in t and "CHARLIE" in t for *_, t in got)
    tool = f"{LINES}.find((l) => l.dataset.kind === 'tool' && l.textContent.includes('git status --short'))"
    out["tool_target"] = c.js(f"{tool}.querySelector('.slv-target')?.textContent || ''")
    e0 = c.js(f"{tool}.querySelector('[data-testid=\"session-live-elapsed\"]').textContent")
    time.sleep(2.3)
    e1 = c.js(f"{tool}.querySelector('[data-testid=\"session-live-elapsed\"]').textContent")
    out["elapsed"] = [e0, e1]
    lv.result("implementer", "live-t1", "M basket.py\n?? notes.md")
    out["result"] = c.wait(f"{tool}.querySelector('[data-testid=\"session-live-result\"]')?.textContent", 10)
    from tests.helpers.studio_session_insight import columns  # 3.1.7.0 R1: Fleet's columns, the narrow layout, the whole result
    out.update(columns(c, lv, tool))
    out.update(follow(c, lv))
    out.update(pin_and_hover(c, lv, res))
    lv.ask("reviewer", "permission_request")
    out["ask"] = c.wait(f"{LINES}.filter((l) => l.dataset.kind === 'ask').map((l) => [l.querySelector('.slv-name').textContent, "
                        f"l.querySelectorAll('[data-testid=\"session-live-key\"]').length, l.querySelector('.slv-ask-what').textContent])[0]", 10)
    lv.spawn("s9a1w2n3", "linter", "linter", "or:mock/qwen3-coder", "Lint: the basket module")
    out["spawn_line"] = c.wait(f"{LINES}.filter((l) => l.dataset.kind === 'spawn' && l.querySelector('.slv-name').textContent === 'linter')"
                               ".map((l) => [l.querySelector('.slv-name').textContent, l.textContent]).pop()", 10)
    lv.state("docs", state="done", last_text="CHANGES.md: the discount applies before tax")
    out["output_line"] = c.wait(f"{LINES}.filter((l) => l.dataset.kind === 'output' && l.querySelector('.slv-name').textContent === 'docs').map((l) => [l.querySelector('.slv-name').textContent, "
                                "l.querySelector('.slv-out-text').textContent]).pop()", 10)
    from tests.helpers.studio_session_insight import bang_stop  # 3.6.0.17 N2: a running `!` row's own Stop
    out.update(bang_stop(c, lv))
    out.update(flood(c, lv))
    out.update(plan_view(c, rig, lv))
    return out


def follow(c, lv) -> dict:
    """Enough lines to scroll; a scroll up pauses Follow, new lines show on the pill, the pill resumes."""
    out: dict = {}
    for i in range(40):
        lv.tool(("tester", "docs")[i % 2], "Read", f"fill-{i}")
    c.wait(f"{LINES}.filter((l) => l.dataset.kind === 'tool').length >= 41", 15)
    time.sleep(0.4)
    out["at_bottom"] = c.js(f"{SCROLL}.scrollHeight - {SCROLL}.scrollTop - {SCROLL}.clientHeight < 30")
    c.js(f"{SCROLL}.scrollTop = 0; 1")
    out["paused"] = c.wait(f"!{COL}.dataset.follow && 'paused'", 5) or False
    for i in range(3):
        lv.say("docs" if i % 2 else "tester", f"while you read {i}")
        lv.tool("tester", "Grep", f"new-{i}")
    out["pill"] = c.wait("document.querySelector('[data-testid=\"live-follow\"]')?.textContent", 10)
    out["stayed_up"] = c.js(f"{SCROLL}.scrollTop < 40")
    c.click_on("document.querySelector('[data-testid=\"live-follow\"]')")
    resumed = f"{COL}.dataset.follow === 'true' && !document.querySelector('[data-testid=\"live-follow\"]') && 'resumed'"
    try:
        out["resumed"] = c.wait(resumed, 5) or False
    except TimeoutError:
        # the Linux runner lost the pill click once (0e6e290): scrolling to the bottom is the other way Follow
        # comes back (onScroll: at the bottom -> follow), so take it and say so
        c.js(f"{SCROLL}.scrollTop = {SCROLL}.scrollHeight; 1")
        out["resumed"] = c.wait(resumed, 15) or False
        out["resumed_by"] = "scroll"
    time.sleep(0.3)
    out["back_bottom"] = c.js(f"{SCROLL}.scrollHeight - {SCROLL}.scrollTop - {SCROLL}.clientHeight < 30")
    return out


def pin_and_hover(c, lv, res: str) -> dict:
    out: dict = {}
    tag = f"{LINES}.filter((l) => l.dataset.key === '{res}').pop().querySelector('[data-testid=\"session-live-tag\"]')"
    c.js(f"{tag}.scrollIntoView({{block: 'center'}}); 1")
    c.click_on(tag)
    out["pinned"] = c.wait(f"{COL}.dataset.pinned", 5)
    out["pinned_only"] = c.js(f"{LINES}.length > 0 && {LINES}.every((l) => l.dataset.key === '{res}')")
    out["pinned_steer"] = c.js(f"!!{COL}.querySelector('[data-testid=\"fleet-steer\"]')")  # 3.6.0.11: a pin opens no Steer box
    c.key("Escape")
    out["unpinned"] = c.wait(f"!{COL}.dataset.pinned && 'everyone'", 5) or False
    out["everyone_back"] = c.js(f"new Set({LINES}.map((l) => l.dataset.key)).size")
    # 3.6.0.0 R5: a line's hover lit the old tree's node; the session's lit map has no hover link to the feed
    return out


def flood(c, lv) -> dict:
    """1000 more lines from six agents: the DOM keeps the newest 500, the rest are named in one line."""
    who = ("implementer", "researcher", "tester", "docs", "reviewer", "main")
    count = "+(document.querySelector('[data-testid=\"session-live-counts\"]').textContent.match(/([0-9]+) line/) || [0, 0])[1]"
    before = c.js(count) or 0
    t0 = time.time()
    for i in range(1000):
        lv.tool(who[i % len(who)], "Read", f"flood-{i}")
        if i % 200 == 199:
            c.wait(f"{count} >= {before + i + 1}", 20)
    c.wait(f"{count} >= {before + 1000}", 30)
    return {"flood_s": round(time.time() - t0, 1), "dom_lines": c.js(f"{LINES}.length"), "total_lines": c.js(count),
            "older": c.js("document.querySelector('[data-testid=\"session-live-older\"]')?.textContent || ''")}


def runmark(c, rig) -> dict:
    """3.6.0.40: a workflow run's node ends while Session's Feed is open, once per way a run ends (RUN_ENDS). `marks`:
    each run's lane as MARK reads it once its tag no longer says running and its STATE line is drawn; `probe`: the
    colours of --faint, --ok and --bad. 3.6.0.39 marked a run that ran to its end without a success, and a stopped
    run, the way it marks a failed one (✕ in --bad, a `failed` STATE line) beside its end words."""
    from tests.helpers.studio_live_rig import Live
    lv = Live(rig)
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && {DRAWN}", 40)
    time.sleep(0.8)
    for i, name in enumerate(RUN_ENDS):  # each starts running: the Feed has seen it before it ends
        lv.spawn(f"sq{i}m4rk0", name, name, "", f"square {name}")
        c.wait(f"{LINES}.some((l) => l.dataset.key === {json.dumps(lv.key(name))} && l.dataset.kind === 'spawn')", 15)
    for name, (life, ok, end) in RUN_ENDS.items():
        lv.state(name, state="done" if ok else "failed", kind="square", current="", last_text=end,
                 square={"name": name, "engine": "steps", "end": end, "life": life, "success": ok})
    marks: dict = {}
    for name in RUN_ENDS:
        mark = f"({MARK})({json.dumps(lv.key(name))})"
        ended = f"(() => {{ const m = {mark}; return !!m && !!m[0] && m[0] !== 'running' && !!m[3] && m; }})()"
        try:
            marks[name] = c.wait(ended, 15)
        except TimeoutError:
            marks[name] = c.js(mark)  # the reading says what it showed
    probe = c.js(f"Object.fromEntries(['--faint', '--ok', '--bad'].map((v) => [v, ({PROBE})({COL}, v)]))")
    return {"marks": marks, "probe": probe}


AWAY_END = "ran to its end · task: met · verified: self-reported · not a success"
AWAY_SAID = ("the agents of this run ran on 2 models: each check's answer is an assessment by the agent that gave it "
             "(step 1: coder on model-a; step 2: tester on model-b)")
AWAY_HELPERS = ("away-coder", "away-reviewer", "away-tester")
AWAY_SEEN, AWAY_SEEN_SAID = "seen-planner", "the plan is written."
# the Feed's rows, in the order drawn: [key, kind, the time column's words, the row's own words] (Session's Live
# column alone: the page draws the same lines in a second place too)
FEED_ROWS = (f"[...({COL}?.querySelectorAll('[data-testid=\"session-live-line\"]') || [])].map((l) => [l.dataset.key, l.dataset.kind, "
             "l.querySelector('[data-testid=\"session-live-time\"]')?.textContent || '', "
             "(l.querySelector('.slv-state, .slv-note, .slv-text') || l).textContent || ''])")


def _section(c, name: str) -> None:
    c.click_on(f"document.querySelector('[data-testid=\"section-tab\"][data-tab-id=\"{name}\"]')")
    c.wait(f"document.querySelector('.section-view:not([hidden])')?.dataset.section === '{name}'", 20)


def runaway(c, rig) -> dict:
    """3.6.0.44: a workflow run's helpers start, and the run ends, while ANOTHER section shows; back on Session the
    Feed is read. `rows`: its last rows in the order drawn ([key, kind, time, words]); `keys`: the run's and each
    helper's key; `starts`, `ended`, `back`: each helper's own start, the run's own end and the moment Session was
    shown again (unix seconds). On 3.6.0.43 each helper landed as a SPAWN row
    stamped with that moment, after the run's end line: a real run's Feed ended with eleven spawn rows and its end
    words were out of view. The run's node carries the receipt's assessment line too (`square.assessment`).
    Two lines of ONE time, as a clock that ticks coarsely gives them (Windows' under Python 3.12: on such a machine
    the first form of this test failed, each SPAWN row under its helper's first line): the first helper's first line
    carries that helper's own start time, and AWAY_SEEN, a helper that started while Session showed, ends away at
    the run's own end time."""
    from tests.helpers.studio_live_rig import Live
    lv = Live(rig)
    c.go(rig.url("session"))
    c.wait(f"!!{COL} && {DRAWN}", 40)
    time.sleep(0.8)
    lv.spawn("sqaw4y0", "run-away", "run-away", "", "square run-away")
    run = lv.key("run-away")
    c.wait(f"{LINES}.some((l) => l.dataset.key === {json.dumps(run)} && l.dataset.kind === 'spawn')", 15)
    lv.spawn("hlpsaw4y", AWAY_SEEN, "planner", "model-a", "step 0", parent="run-away")  # seen running before Session is left
    seen = lv.key(AWAY_SEEN)
    c.wait(f"{LINES}.some((l) => l.dataset.key === {json.dumps(seen)} && l.dataset.kind === 'spawn')", 15)
    _section(c, "agents")
    starts: dict = {}
    for i, name in enumerate(AWAY_HELPERS):  # each starts and says a line, a second apart: three times to tell apart
        time.sleep(1.1)
        lv.spawn(f"hlp{i}aw4y", name, name.split("-")[1], "model-a", f"step {i + 1}", parent="run-away")
        starts[name] = lv.rows[f"hlp{i}aw4y"]["since"]
        # the first helper's line at its own start time, to the last digit (one tick of a coarse clock)
        lv.frame(name, "text_chunk", {"text": f"{name} works on step {i + 1}."}, ts=starts[name] if i == 0 else None)
    time.sleep(1.1)
    for name in AWAY_HELPERS:
        lv.state(name, state="done", current="", last_text="done", ended=time.time())
    ended = time.time()
    lv.state(AWAY_SEEN, state="done", current="", last_text=AWAY_SEEN_SAID, ended=ended)  # at the run's own end time
    lv.state("run-away", state="failed", kind="square", current="", last_text=AWAY_END, ended=ended,
             square={"name": "run-away", "engine": "steps", "end": AWAY_END, "life": "done", "success": False,
                     "assessment": AWAY_SAID})
    time.sleep(2.2)  # the moment Session shows again is a different second from every start and from the end
    back = time.time()
    _section(c, "session")
    try:
        c.wait(f"{LINES}.some((l) => l.dataset.key === {json.dumps(run)} && l.dataset.kind === 'state')", 15)
    except TimeoutError:
        pass  # the reading says what it showed
    time.sleep(0.6)
    rows = c.js(FEED_ROWS) or []
    return {"rows": rows[-30:], "keys": {"run": run, AWAY_SEEN: seen, **{n: lv.key(n) for n in AWAY_HELPERS}},
            "starts": starts, "ended": ended, "back": back, "end": AWAY_END, "assessment": AWAY_SAID,
            "seen": AWAY_SEEN, "seen_said": AWAY_SEEN_SAID}


class LiveDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}

    @contextmanager
    def session(self, c):
        from tests.helpers.studio_session_rig import StudioSessionRig
        with StudioSessionRig() as rig:
            if self.argv[:1] in (["head"], ["timeline"], ["full"]):  # 3.6.0.36 (tests/helpers/studio_session_head.py)
                from tests.helpers import studio_session_head as h
                yield ((getattr(h, self.argv[0]), (c, rig)),)
                return
            if self.argv[:1] == ["paths"]:  # 3.6.0.36 point 4 (tests/helpers/studio_session_paths.py)
                from tests.helpers.studio_session_paths import paths
                yield ((paths, (c, rig)),)
                return
            if self.argv[:1] == ["runmark"]:  # 3.6.0.40: a run's node marked by how its run ended
                yield ((runmark, (c, rig)),)
                return
            if self.argv[:1] == ["runaway"]:  # 3.6.0.44: a run that ended while another section showed
                yield ((runaway, (c, rig)),)
                return
            yield ((live, (c, rig)),)


if __name__ == "__main__":
    sys.exit(LiveDriver(sys.argv[1:]).main())
