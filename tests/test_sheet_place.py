"""tests.test_sheet_place -- Halo 3.6.0.14 OP1 ("the box opens in place"), rules O1-1 and O1-4, run in node through
tests/helpers/node_ts.py (no browser, no model; runs anywhere).

1. Where the sheet goes (routes/crew/map/sheetPlace.ts `agentsPlace`, `drawerPlace`, `anchorSel`): Agents -> Live puts
   it 440 wide at its box's top-left (top-right near the view's right), at most the view less 16 tall, lifted till its
   bottom is 8 inside; Session's drawer puts it the drawer less 16 wide at left 8, 6 px under its box when 240 fit below,
   else 6 px over it, else today's place; with no anchor, the view's top-right (Agents) or today's place (drawer); an
   anchor partly out of view is clamped 8 inside.
2. The head holds still (`sheetHead`): the state line holds the rows of its longest state and NOW two rows (the held
   form), over a tool change and an ask.
3. (O1-2) What folds the sheet (`sheetClose`) and where its unfold starts (`fromInset`, `insetOf`).
4. (O1-6) Last said: the sheet opens at the GET's answer or at 1 s (`saidOpen`); its words (truthBits.ts `saidLines`,
   `saidParts`, `secsClock`); the one request ends with the sheet (a source check of StepInSaid.tsx).
5. (3.6.0.15 O2-5, O2-8) The MODEL block (modelBlock.ts `toggleParts`, `blockParts`, `modelAid`, `refusedLine`): closed
   until asked for (one row, "MODEL" and "Change"; its read sent from the open); the sheet waits for Last said alone;
   each kind's controls and words; its requests end with the sheet (a source check of StepInModel.tsx). O2-9: on a
   group's card it is the CHOSEN row's ("MODEL of {name}", `modelFor`, `headingOf`), kept per helper; a workflow
   block's card and a line label's have none.
Every frame here is invented. Run: python -m tests.test_sheet_place
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
SRC = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src"
MODS = {"sp": "routes/crew/map/sheetPlace.ts", "room": "routes/crew/map/nowRoom.ts", "tb": "routes/crew/map/truthBits.ts",
        "mb": "routes/crew/map/modelBlock.ts"}


def _run(mods: list, body: str, data) -> dict:
    """`body` runs with M.<name> = the imported modules and D = `data`; it prints one JSON line."""
    from tests.helpers import node_ts
    head = "".join(f"M.{m} = await import({json.dumps((SRC / MODS[m]).resolve().as_uri())});\n" for m in mods)
    return node_ts.run(f"const M = {{}};\n{head}const D = {json.dumps(data)};\n{body}")


def R(left: float, top: float, right: float, bottom: float) -> dict:
    return {"left": left, "top": top, "right": right, "bottom": bottom}


def P(left: float, top: float, width: float, height: float, side: str) -> dict:
    return {"left": left, "top": top, "width": width, "height": height, "side": side}


def _places(fn: str, cases: dict) -> dict:
    js = f"const out = {{}};\nfor (const [k, a] of Object.entries(D)) out[k] = M.sp.{fn}(...a);\nconsole.log(JSON.stringify(out));"
    return _run(["sp"], js, cases)


VIEW = R(0, 0, 1356, 600)  # Agents' scroll box, in the px of its frame


@test
def test_agents_sheet_opens_at_its_boxs_top_left(ctx: Ctx):
    got = _places("agentsPlace", {"s4": [R(496, 77, 720, 160), VIEW, 430]})
    ctx.check(f"S4: top-left (496, 77), 440 wide, 430 tall, no lift, got {got.get('s4')}",
              got.get("s4") == P(496, 77, 440, 430, "corner"))


@test
def test_agents_sheet_turns_to_top_right_near_the_views_right(ctx: Ctx):
    got = _places("agentsPlace", {"near": [R(1000, 50, 1300, 150), VIEW, 300],
                                  "edge": [R(908, 50, 1100, 150), VIEW, 300]})
    ctx.check(f"440 would pass the view's right less 8: its right at the box's right, got {got.get('near')}",
              got.get("near") == P(860, 50, 440, 300, "right"))
    ctx.check(f"exactly to the view's right less 8: still the corner, got {got.get('edge')}",
              got.get("edge") == P(908, 50, 440, 300, "corner"))


@test
def test_agents_sheet_is_lifted_till_its_bottom_is_8_inside(ctx: Ctx):
    got = _places("agentsPlace", {"low": [R(100, 400, 300, 480), VIEW, 430]})
    p = got.get("low") or {}
    ctx.check(f"lifted: its bottom 8 inside the view (592), got {p}", p == P(100, 162, 440, 430, "corner"))


@test
def test_agents_sheet_is_at_most_the_view_less_16(ctx: Ctx):
    got = _places("agentsPlace", {"tall": [R(100, 77, 300, 160), VIEW, 2000]})
    ctx.check(f"h 2000 in a 600 tall view: 584 tall at top 8, got {got.get('tall')}",
              got.get("tall") == P(100, 8, 440, 584, "corner"))


DRAWER_VIEW = R(0, 0, 334, 690)
FRAME = {"width": 334, "height": 690}


@test
def test_drawer_sheet_6_under_its_box_when_240_fit_below(ctx: Ctx):
    s5 = R(24, 259, 200, 359)
    got = _places("drawerPlace", {"s5": [s5, DRAWER_VIEW, FRAME, 430], "short": [s5, DRAWER_VIEW, FRAME, 200]})
    ctx.check(f"S5: 318 wide at x 8, 6 under (y 365), 317 tall (690 - 8 - 365), got {got.get('s5')}",
              got.get("s5") == P(8, 365, 318, 317, "below"))
    ctx.check(f"words shorter than the room: as tall as its words, got {got.get('short')}",
              got.get("short") == P(8, 365, 318, 200, "below"))


@test
def test_drawer_sheet_6_over_its_box_when_only_above_fits(ctx: Ctx):
    a = R(24, 500, 200, 600)
    got = _places("drawerPlace", {"over": [a, DRAWER_VIEW, FRAME, 300], "big": [a, DRAWER_VIEW, FRAME, 900]})
    p = got.get("over") or {}
    ctx.check(f"76 below, 486 above: over it, its bottom 6 over the box (494), got {p}", p == P(8, 194, 318, 300, "above"))
    ctx.check(f"taller words: its top kept 8 inside the view, got {got.get('big')}", got.get("big") == P(8, 8, 318, 486, "above"))


@test
def test_drawer_sheet_takes_todays_place_when_neither_fits(ctx: Ctx):
    view, frame, a = R(0, 0, 334, 400), {"width": 334, "height": 400}, R(24, 150, 200, 250)
    got = _places("drawerPlace", {"tall": [a, view, frame, 430], "short": [a, view, frame, 100]})
    ctx.check(f"neither 240 below (136) nor above (136): today's place, at most the drawer less 56, 40 from the foot, "
              f"got {got.get('tall')}", got.get("tall") == P(8, 16, 318, 344, "fixed"))
    ctx.check(f"... as tall as its words when they are shorter, got {got.get('short')}",
              got.get("short") == P(8, 260, 318, 100, "fixed"))
    # batch 2 (seen on the Linux VM at 1280 x 500): the drawing's scroll box is far lower than the drawer (48 of 400 px);
    # today's place is the drawer's (40 from its foot, at most the drawer less 56), never a sheet with no room at all
    low = _places("drawerPlace", {"low": [R(24, 4, 200, 122), R(0, 0, 334, 48), {"width": 334, "height": 400}, 336]})
    ctx.check(f"a 48 px scroll box in a 400 px drawer: today's place, as tall as its words (336), got {low.get('low')}",
              low.get("low") == P(8, 24, 318, 336, "fixed"))


@test
def test_anchor_of_each_target(ctx: Ctx):
    ids = ["member:a7", "box:code", "group:2", "step:review:3", "head:review", "line:main>group:2", "line:code>review",
           "line:main>workflow:ship", "calm", "line:nothing", "step:bare"]
    js = ("const out = {};\nfor (const k of D) out[k] = M.sp.anchorSel(k);\n"
          "out.esc = M.sp.anchorSel('member:a\"b', (s) => s.replace(/\"/g, '\\\\\"'));\nconsole.log(JSON.stringify(out));")
    got = _run(["sp"], js, ids)
    want = {"member:a7": '[data-member="a7"]', "box:code": '[data-box="code"]', "group:2": '[data-box="group:2"]',
            "step:review:3": '[data-box][data-workflow="review"]', "head:review": '[data-box][data-workflow="review"]',
            "line:main>group:2": '[data-box="group:2"]',
            "line:code>review": '.mp-label[data-from="code"][data-to="review"]',
            "line:main>workflow:ship": '.mp-label[data-from="main"][data-to="workflow:ship"]',
            "calm": None, "line:nothing": None, "step:bare": None}
    for k, v in want.items():
        ctx.check(f"{k} -> {v!r}, got {got.get(k)!r}", got.get(k) == v)
    ctx.check(f"each name goes through the escape it is given, got {got.get('esc')!r}", got.get("esc") == '[data-member="a\\"b"]')


@test
def test_no_anchor_and_a_narrow_view(ctx: Ctx):
    narrow = R(0, 0, 400, 600)
    got = _places("agentsPlace", {"none": [None, VIEW, 300], "narrow": [R(100, 50, 300, 150), narrow, 300],
                                  "above": [R(-30, -50, 200, 40), VIEW, 300]})
    ctx.check(f"no anchor in Agents: the view's top-right, 8 inside, got {got.get('none')}",
              got.get("none") == P(908, 8, 440, 300, "fixed"))
    ctx.check(f"a view under 456 px: the view less 16 wide, kept 8 inside, got {got.get('narrow')}",
              got.get("narrow") == P(8, 50, 384, 300, "right"))
    ctx.check(f"an anchor partly out of view: clamped 8 inside, got {got.get('above')}",
              got.get("above") == P(8, 8, 440, 300, "corner"))
    dr = _places("drawerPlace", {"none": [None, DRAWER_VIEW, FRAME, 430]})
    ctx.check(f"no anchor in the drawer: today's place, got {dr.get('none')}", dr.get("none") == P(8, 220, 318, 430, "fixed"))


@test
def test_the_sheets_head_holds_over_three_frames(ctx: Ctx):
    """O1-4: one head over three frames (working with a short tool, working with a tool name too long for two rows, then
    waiting after an ask) at the Agents width (440) and the drawer's (318). The description's length is computed from the
    width so the "working" line fills its rows exactly and "waiting on you" needs one more."""
    js = """const out = {};
for (const W of [440, 318]) {
  const tw = M.sp.textWidth(W), per = M.room.perRow(tw);
  const head = "reviewer: ", tail = " · kimi-k3 · ";
  const desc = "c".repeat(2 * per - (head + tail + "working").length);
  const line = (st) => head + desc + tail + st;
  const tool = "mcp__deck__insert_chart_from_range_x_".repeat(8).slice(0, 2 * per);
  const frames = [[line("working"), {text: "Grep · ", secs: "4 s"}], [line("working"), {text: tool + " · ", secs: "9 s"}],
                  [line("waiting on you"), {text: "waiting for you · ", secs: "2 s"}]];
  out[W] = {heads: frames.map(([t, n]) => M.sp.sheetHead(W, t, n)),
            own: [M.room.rowsOf(line("working"), "", tw), M.room.rowsOf(line("waiting on you"), "", tw)],
            model: M.room.stateRows("kimi-k3", tw)};
}
console.log(JSON.stringify(out));"""
    got = _run(["sp", "room"], js, None)
    for w in ("440", "318"):
        g = got.get(w) or {}
        heads, own = g.get("heads") or [{}] * 3, g.get("own") or [0, 0]
        ctx.check(f"{w}: the working line fills 2 rows, the waiting line needs 3, got {own}", own == [2, 3])
        ctx.check(f"{w}: the state line holds 3 rows in all three frames, got {[h.get('stateRows') for h in heads]}",
                  [h.get("stateRows") for h in heads] == [3, 3, 3])
        ctx.check(f"{w}: NOW holds 2 rows in all three frames, got {[h.get('nowRows') for h in heads]}",
                  [h.get("nowRows") for h in heads] == [2, 2, 2])
        ctx.check(f"{w}: a tool too long for two rows reads the held form 'a tool · ', got {heads[1].get('text')!r}",
                  heads[1].get("text") == "a tool · " and heads[1].get("secs") == "9 s")
        ctx.check(f"{w}: the short words are read as they are, got {heads[0].get('text')!r} {heads[2].get('text')!r}",
                  heads[0].get("text") == "Grep · " and heads[2].get("text") == "waiting for you · ")
        ctx.check(f"{w}: nowRoom's stateRows alone ({g.get('model')}) would hold fewer rows than the ask needs",
                  (g.get("model") or 0) < 3)


# ------------------------------------------------------------------------------- batch 2: O1-2 what folds it, O1-6 Last said

@test
def test_what_folds_the_sheet(ctx: Ctx):
    """O1-2: `sheetClose(e)` over invented events. A pointer-down inside the sheet, on the drawing's slot (its own press
    folds the sheet first, R4) or inside the Stop confirm's scrim folds nothing; on a box or a line of this drawing it is
    the click's pick (that box's sheet opens, or this one closes); anywhere else it folds -- a box outside the drawing (the
    Feed's head) among them. Escape outside a text field folds; a wheel over the drawing folds, over the sheet it scrolls
    the body; a zoom since the open folds."""
    cases = {
        "inside": [{"kind": "pointer", "at": "sheet"}, "none"], "pick": [{"kind": "pointer", "at": "pick"}, "pick"],
        "slot": [{"kind": "pointer", "at": "slot"}, "none"], "scrim": [{"kind": "pointer", "at": "scrim"}, "none"],
        "pan": [{"kind": "pointer", "at": "pan"}, "fold"], "else": [{"kind": "pointer", "at": "else"}, "fold"],
        "esc": [{"kind": "key", "at": "else", "key": "Escape"}, "fold"],
        "escInSheet": [{"kind": "key", "at": "sheet", "key": "Escape"}, "fold"],
        "escField": [{"kind": "key", "at": "sheet", "key": "Escape", "field": True}, "none"],
        "escConfirm": [{"kind": "key", "at": "scrim", "key": "Escape"}, "none"],  # it closes the Stop confirm only
        "otherKey": [{"kind": "key", "at": "else", "key": "a"}, "none"],
        "wheelPan": [{"kind": "wheel", "at": "pan"}, "fold"], "wheelBox": [{"kind": "wheel", "at": "pick"}, "fold"],
        "wheelSheet": [{"kind": "wheel", "at": "sheet"}, "none"], "zoom": [{"kind": "zoom", "at": "else"}, "fold"],
    }
    js = "const out = {};\nfor (const [k, [e]] of Object.entries(D)) out[k] = M.sp.sheetClose(e);\nconsole.log(JSON.stringify(out));"
    got = _run(["sp"], js, cases)
    for k, (e, want) in cases.items():
        ctx.check(f"{k}: {e} -> {want!r}, got {got.get(k)!r}", got.get(k) == want)


@test
def test_the_unfold_starts_at_the_boxs_rectangle(ctx: Ctx):
    """O1-2: `fromInset(sheet, anchor)` -- the four insets (top, right, bottom, left), each clamped to 0..the sheet's size,
    that cut the sheet down to its box's rectangle; `insetOf` writes them as the clip's start."""
    cases = {"s4": [P(496, 77, 440, 430, "corner"), R(496, 77, 720, 160)],
             "lifted": [P(100, 162, 440, 430, "corner"), R(100, 400, 300, 480)],
             "turned": [P(860, 50, 440, 300, "right"), R(1000, 50, 1300, 150)],
             "bigger": [P(100, 100, 440, 300, "corner"), R(0, 0, 2000, 2000)]}
    js = ("const out = {};\nfor (const [k, a] of Object.entries(D)) { const i = M.sp.fromInset(...a); out[k] = [i, M.sp.insetOf(i)]; }\n"
          "console.log(JSON.stringify(out));")
    got = _run(["sp"], js, cases)
    want = {"s4": ({"top": 0, "right": 216, "bottom": 347, "left": 0}, "inset(0px 216px 347px 0px)"),
            "lifted": ({"top": 238, "right": 240, "bottom": 112, "left": 0}, "inset(238px 240px 112px 0px)"),
            "turned": ({"top": 0, "right": 0, "bottom": 200, "left": 140}, "inset(0px 0px 200px 140px)"),
            "bigger": ({"top": 0, "right": 0, "bottom": 0, "left": 0}, "inset(0px 0px 0px 0px)")}
    for k, (ins, css) in want.items():
        g = got.get(k) or [None, None]
        ctx.check(f"{k}: {ins} written {css!r}, got {g}", g[0] == ins and g[1] == css)


@test
def test_the_sheet_opens_at_its_answer_or_at_one_second(ctx: Ctx):
    """O1-6: the sheet opens when the one GET answers or at 1 s, whichever is first (the times are given: no clock)."""
    js = ("console.log(JSON.stringify({wait: M.sp.SAID_WAIT_MS, no: [0, 500, 999, 1000, 4000].map((t) => M.sp.saidOpen(false, t)),"
          " yes: [0, 200].map((t) => M.sp.saidOpen(true, t))}));")
    got = _run(["sp"], js, None)
    ctx.check(f"it waits 1 s at the most, got {got.get('wait')}", got.get("wait") == 1000)
    ctx.check(f"not answered: closed till 1 s, open from 1 s, got {got.get('no')}", got.get("no") == [False, False, False, True, True])
    ctx.check(f"answered: open at once, got {got.get('yes')}", got.get("yes") == [True, True])


REST = "The rest is in the session export: Export on Session's Feed, or halo session export S-1."


@test
def test_last_said_words(ctx: Ctx):
    """O1-6: `saidLines(got, sid)` letter for letter, each `ts` in seconds read with its seconds by the one locale-aware
    formatter (R41; compared with this process's own locale time, never a zone or a locale of this machine: "14:02:11",
    or "2:02:11 PM"); `saidParts` puts a late answer at the body's end with "Reading what it said..." kept where it was."""
    js = r"""const T = 1700000000;
const hms = (t) => new Date(t * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"});
const E = (kind, text, ts) => ts == null ? {kind, text} : {kind, text, ts};
const cut = "a".repeat(2000) + "... (1234 more characters)";
const G = {
  mixed: {events: [E("text", "old words", T), E("thinking", "a later thought", T + 5), E("text", "new words", T + 9), E("thinking", "last thought", T + 12)]},
  handback: {events: [E("thinking", "checking", T), E("handback", "done: 3 files changed", T + 30)]},
  thought: {events: [E("thinking", "which file first", T + 61)]},
  notime: {events: [E("text", "no clock here")]}, notimeThought: {events: [E("thinking", "a bare thought")]},
  none: {events: []}, empty: {}, reading: "reading", error: {error: "no answer"}, cut: {events: [E("text", cut, T)]}};
const out = {lines: {}, want: {mixed: hms(T + 9), handback: hms(T + 30), thought: hms(T + 61), cut: hms(T)}, cut};
for (const [k, g] of Object.entries(G)) out.lines[k] = M.tb.saidLines(g, "S-1");
out.clock = [M.tb.secsClock(T), hms(T), /^\d{1,2}[:.]\d{2}[:.]\d{2}(\s?[AaPp]\.?\s?[Mm]\.?)?$/u.test(M.tb.secsClock(T)), M.tb.secsClock(0)];
out.late = M.tb.saidParts("reading", G.thought, "S-1");
out.atOpen = M.tb.saidParts(G.thought, G.thought, "S-1");
out.still = M.tb.saidParts("reading", "reading", "S-1");
console.log(JSON.stringify(out));"""
    got = _run(["tb"], js, None)
    L, W = got.get("lines") or {}, got.get("want") or {}
    ctx.check(f"secsClock is this locale's time with its seconds (no time gives ''), got {got.get('clock')}",
              bool(got.get("clock")) and got["clock"][0] == got["clock"][1] and got["clock"][2] is True and got["clock"][3] == "")
    ctx.check(f"the newest text, after a later thought, got {L.get('mixed')}", L.get("mixed") == [f"Last said at {W.get('mixed')}: new words"])
    ctx.check(f"a done helper's handback is what it said, got {L.get('handback')}",
              L.get("handback") == [f"Last said at {W.get('handback')}: done: 3 files changed"])
    ctx.check(f"a thought only, got {L.get('thought')}", L.get("thought") == [f"Last thought at {W.get('thought')}: which file first"])
    ctx.check(f"no time: 'Last said:' and 'Last thought:', got {L.get('notime')} {L.get('notimeThought')}",
              L.get("notime") == ["Last said: no clock here"] and L.get("notimeThought") == ["Last thought: a bare thought"])
    ctx.check(f"nothing said, got {L.get('none')} {L.get('empty')}", L.get("none") == ["Nothing said yet."] and L.get("empty") == ["Nothing said yet."])
    ctx.check(f"before the answer, got {L.get('reading')}", L.get("reading") == ["Reading what it said..."])
    ctx.check(f"an error, got {L.get('error')}", L.get("error") == ["Could not read what it said: no answer"])
    ctx.check(f"a cut text, then where the rest is, got {(L.get('cut') or [''])[-1]!r}",
              L.get("cut") == [f"Last said at {W.get('cut')}: {got.get('cut')}", REST])
    th = [f"Last thought at {W.get('thought')}: which file first"]
    ctx.check(f"a late answer: 'Reading...' stays, the answer at the body's end, got {got.get('late')}",
              got.get("late") == {"here": ["Reading what it said..."], "end": th})
    ctx.check(f"answered at open: in its place, got {got.get('atOpen')}", got.get("atOpen") == {"here": th, "end": []})
    ctx.check(f"still reading, got {got.get('still')}", got.get("still") == {"here": ["Reading what it said..."], "end": []})


@test
def test_last_said_names_whose_words(ctx: Ctx):
    """3.6.0.15 F8: the block names whose words it shows, the name read at the click as its row shows it (`who` in the
    answer): "Last said by {name} at {t}: {text}", "Last said by {name}: {text}", "Last thought by {name} at {t}: {text}",
    "Last thought by {name}: {text}"; "Nothing said yet." unchanged; the time from the one formatter; a late answer keeps
    its name at the body's end; `saidWho` (StepInSaid.tsx) takes the name with the aid, the one GET unchanged."""
    js = r"""const T = 1700000000;
const E = (kind, text, ts) => ts == null ? {kind, text} : {kind, text, ts};
const G = {
  text: {who: "reader", events: [E("thinking", "a thought", T), E("text", "new words", T + 9)]},
  handback: {who: "reader", events: [E("handback", "done: 3 files changed", T + 30)]},
  thought: {who: "reader", events: [E("thinking", "which file first", T + 61)]},
  notime: {who: "reader", events: [E("text", "no clock here")]}, notimeThought: {who: "reader", events: [E("thinking", "a bare thought")]},
  none: {who: "reader", events: []}};
const out = {lines: {}, want: {text: M.tb.secsClock(T + 9), handback: M.tb.secsClock(T + 30), thought: M.tb.secsClock(T + 61)}};
for (const [k, g] of Object.entries(G)) out.lines[k] = M.tb.saidLines(g, "S-1");
out.late = M.tb.saidParts("reading", G.thought, "S-1");
console.log(JSON.stringify(out));"""
    got = _run(["tb"], js, None)
    L, W = got.get("lines") or {}, got.get("want") or {}
    ctx.check(f"a text: 'Last said by reader at', got {L.get('text')}", L.get("text") == [f"Last said by reader at {W.get('text')}: new words"])
    ctx.check(f"a handback, got {L.get('handback')}", L.get("handback") == [f"Last said by reader at {W.get('handback')}: done: 3 files changed"])
    ctx.check(f"a thought only, got {L.get('thought')}", L.get("thought") == [f"Last thought by reader at {W.get('thought')}: which file first"])
    ctx.check(f"no time, got {L.get('notime')} {L.get('notimeThought')}",
              L.get("notime") == ["Last said by reader: no clock here"] and L.get("notimeThought") == ["Last thought by reader: a bare thought"])
    ctx.check(f"nothing said: unchanged, got {L.get('none')}", L.get("none") == ["Nothing said yet."])
    ctx.check(f"a late answer keeps its name at the body's end, got {got.get('late')}",
              got.get("late") == {"here": ["Reading what it said..."], "end": [f"Last thought by reader at {W.get('thought')}: which file first"]})
    p = SRC / "routes/crew/map/StepInSaid.tsx"
    src = p.read_text(encoding="utf-8") if p.is_file() else ""
    ctx.check("StepInSaid.tsx: saidWho gives the aid and the name, the answer carries the name read at the click",
              "export function saidWho(" in src and "who: " in src and "saidAid" not in src)
    sheet = (SRC / "routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    ctx.check("StepIn.tsx reads Last said through saidWho", "useSaid(sid, saidWho(t))" in sheet)


@test
def test_the_sheet_draws_halos_record_under_the_helpers_words(ctx: Ctx):
    """3.6.0.37 P5: the tail's `record` (remote/agent_tail.py, a finished helper's) is kept with the answer and drawn under
    Last said, where the answer is drawn (in its place, or at the body's end with a late answer); nothing else."""
    rec = "Halo's record: tests: `pytest -q` exit 0, 3 passed · written: a.py (+4 -0)"
    js = """const out = {};
out.got = M.tb.saidRecord({events: [], who: "w", record: D});
out.none = [M.tb.saidRecord({events: []}), M.tb.saidRecord("reading"), M.tb.saidRecord({error: "x"}), M.tb.saidRecord(null)];
console.log(JSON.stringify(out));"""
    got = _run(["tb"], js, rec)
    ctx.check(f"the record of the answer, got {got.get('got')!r}", got.get("got") == rec)
    ctx.check(f"no record: '', got {got.get('none')}", got.get("none") == ["", "", "", ""])
    said = (SRC / "routes/crew/map/StepInSaid.tsx").read_text(encoding="utf-8")
    sheet = (SRC / "routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    ctx.check("StepInSaid.tsx keeps the tail's record and draws it after the said block",
              "record: r?.record" in said and 'data-testid="map-step-in-record">{record}</p>' in said
              and said.index("map-step-in-record") > said.index("map-step-in-said-rest"))
    ctx.check("StepIn.tsx gives it to the block that draws the answer",
              '<StepInSaid lines={parts.here} record={parts.end.length ? "" : saidRecord(said.got)} />' in sheet
              and "<StepInSaid lines={parts.end} late record={saidRecord(said.got)} />" in sheet)


@test
def test_the_said_request_ends_with_the_sheet(ctx: Ctx):
    """O1-6: ONE GET of the tail at the click, aborted and its answer dropped when the sheet goes; one timer, cleared; no
    interval. The request and its timer live in StepInSaid.tsx only."""
    p = SRC / "routes/crew/map/StepInSaid.tsx"
    src = p.read_text(encoding="utf-8") if p.is_file() else ""
    ctx.check("StepInSaid.tsx exists", bool(src))
    ctx.check("one api.get( of the agent's /tail, n 20, kinds text,thinking,handback",
              len(re.findall(r"\bapi\.get[<(]", src)) == 1 and "/tail" in src and "n: 20" in src and 'kinds: "text,thinking,handback"' in src)
    ctx.check("its cleanup clears the timer, aborts the request and drops the answer",
              "clearTimeout(" in src and ".abort(" in src and "dropped" in src)
    ctx.check("no setInterval(", "setInterval(" not in src)


@test
def test_the_sheet_waits_for_last_said_alone(ctx: Ctx):
    """O2-8 (rewritten from O2-5's "waits for both reads"): the sheet no longer waits for the MODEL read, which is made
    only when he opens the block: it opens when Last said's GET answers or at 1 s, 3.6.0.14's rule (`saidOpen`; the
    times are given: no clock). `sheetReady`, `modelAt`, `early` and the block's late form (`data-late`) are gone."""
    js = ("console.log(JSON.stringify({ready: typeof M.mb.sheetReady, at: [[true, 0], [false, 999], [false, 1000]].map(([a, t]) => M.sp.saidOpen(a, t))}));")
    got = _run(["sp", "mb"], js, None)
    ctx.check(f"modelBlock.ts has no sheetReady, got {got.get('ready')}", got.get("ready") == "undefined")
    ctx.check(f"answered: open at once; not answered: closed till 1 s, then open, got {got.get('at')}", got.get("at") == [True, False, True])
    src = (SRC / "routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    ctx.check("StepIn.tsx: useSheet(where, t, said.ready, close)", "useSheet(where, t, said.ready, close)" in src)
    for gone in ("sheetReady(", "modelAt", "early", "data-late", "late={", "useModel("):
        ctx.check(f"StepIn.tsx has no {gone!r}", gone not in src)


@test
def test_the_model_block_is_closed_until_asked(ctx: Ctx):
    """O2-8 (the owner's rule: a section he uses rarely is closed by default, opened by its button, and has a close
    button): the block's toggle reads "Change" closed and "Close" open (`toggleParts`); until the GET answers the opened
    block is ONE row "Reading this helper's agent..." with no picker and no button; the GET is sent from the open (the
    toggle's handler calls `ask()`), never at the sheet's mount; while closed nothing of the block but its row is drawn;
    the row is the body's first child."""
    js = ("console.log(JSON.stringify({c: M.mb.toggleParts?.(false), o: M.mb.toggleParts?.(true), r: M.mb.blockParts('reading', null)}));")
    got = _run(["mb"], js, None)
    ctx.check(f"closed: Change, aria-expanded false, got {got.get('c')}", got.get("c") == {"word": "Change", "expanded": False})
    ctx.check(f"open: Close, aria-expanded true, got {got.get('o')}", got.get("o") == {"word": "Close", "expanded": True})
    r = got.get("r") or {}
    ctx.check(f"reading: ONE row, no picker, no button, got {r}",
              r.get("rows") == ["Reading this helper's agent..."] and r.get("picker") is False and r.get("btns") is False
              and r.get("undoRoom") is False and r.get("edit") == r.get("make") == r.get("undo") == "" and r.get("first") == "")
    p = SRC / "routes/crew/map/StepInModel.tsx"
    src = p.read_text(encoding="utf-8") if p.is_file() else ""
    ask = re.search(r"const ask = \(\) => \{(.*?)\n  \};", src, re.S)
    ctx.check("the one api.get( is inside `ask`", bool(ask) and "api.get" in ask.group(1) and len(re.findall(r"\bapi\.get[<(]", src)) == 1)
    ctx.check("no effect sends it at mount (no useEffect body holds api.get)",
              not any("api.get" in m for m in re.findall(r"useEffect\(\(\) => \{(.*?)\n  \}", src, re.S)))
    ctx.check("the toggle's handler asks on an open (`if (!open) ask();`)", "if (!open) ask();" in src)
    ctx.check("a second open asks nothing more (`if (live.current) return;` in ask)", bool(ask) and "if (live.current) return;" in ask.group(1))
    ctx.check("closed at first (`useState(false)`), the content drawn only while open (`{open && `)",
              "useState(false)" in src and "{open && " in src)
    ctx.check("the toggle: its test id, aria-expanded, aria-controls the content's id",
              'data-testid="map-step-in-model-toggle"' in src and "aria-expanded={tp.expanded}" in src and "aria-controls={id}" in src)
    st = (SRC / "routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    body = st.split('data-testid="map-step-in-body">', 1)[-1].lstrip()
    ctx.check("StepIn.tsx: the block's row is the body's first child (a member's, main's, a group's chosen row's: O2-9)",
              body.startswith("{met.current.map((x) => <StepInModel ") and "const aid = modelFor(t.id, " in st)


def _kinds() -> dict:
    two = "Picking a model saves ...\nThis helper keeps gpu-box:coder until it ends."
    base = {"name": "coder", "model": "", "first": "", "line": two, "can": True, "now": True}
    return {
        "MAIN": {**base, "kind": "MAIN", "name": "main", "model": "gpu-box:big", "line": "Picking a model runs /model in this session."},
        "MINE": {**base, "kind": "MINE", "model": "gpu-box:coder"},
        "SHIPPED": {**base, "kind": "SHIPPED"},
        "ROUTED": {**base, "kind": "ROUTED", "name": "media-reader", "first": 'A general helper that Auto sent to its media card for the word "transcribe".'},
        "BUILT-IN": {**base, "kind": "BUILT-IN", "name": "judge"},
        "MADE-UP": {**base, "kind": "MADE-UP", "name": "sorter"},
        "PACK": {**base, "kind": "PACK", "name": "kit--scout", "line": "kit--scout comes with the pack kit; Halo does not change it here.", "can": False},
        "CLAUDE": {**base, "kind": "CLAUDE", "name": "tidy", "line": "tidy is a Claude Code agent file; Halo reads it and does not change it.", "can": False},
    }


@test
def test_the_model_block_per_kind(ctx: Ctx):
    """O2-5: `blockParts(got, after)` for each kind's GET answer, letter for letter: "MODEL", "Model", the rows (the line
    cut at its row breaks), the picker only when `can`, "Edit in Agents" only for MINE, "Make it an agent" only for the
    made kinds, "Undo" only after a pick whose answer has an `undo`; a failed GET is its one row; a pick's answer replaces
    the rows and `first` stays; a refusal with no `line` reads "Not saved: {error}."."""
    js = r"""const out = {};
for (const [k, g] of Object.entries(D)) out[k] = M.mb.blockParts(g, null);
out.error = M.mb.blockParts({error: "no answer"}, null);
out.reading = M.mb.blockParts("reading", null);
out.picked = M.mb.blockParts(D.ROUTED, {line: "Made media-reader, an agent of yours on gpu-box:fast: main can start it now, unless it names a model itself.", undo: {name: "media-reader"}});
out.undone = M.mb.blockParts(D.ROUTED, {line: "Taken back: media-reader is gone.", undo: null});
out.made = M.mb.MADE;
out.refused = [M.mb.refusedLine({line: "Not switched: main is in a turn: pick again when it ends."}, "x"), M.mb.refusedLine({}, "the name is taken")];
out.undoRefused = [M.mb.refusedLine({line: "Not undone: media-reader was changed since."}, "x", true), M.mb.refusedLine(undefined, "no answer", true)];
console.log(JSON.stringify(out));"""
    D = _kinds()
    got = _run(["mb"], js, D)
    two = ["Picking a model saves ...", "This helper keeps gpu-box:coder until it ends."]
    made = ["SHIPPED", "ROUTED", "BUILT-IN", "MADE-UP"]
    ctx.check(f"MADE is the four made kinds, got {got.get('made')}", got.get("made") == made)
    for k, g in D.items():
        p = got.get(k) or {}
        rows = g["line"].split("\n")
        ctx.check(f"{k}: heading MODEL, label Model, first, rows, got {p}",
                  p.get("heading") == "MODEL" and p.get("label") == "Model" and p.get("first") == g["first"] and p.get("rows") == rows)
        ctx.check(f"{k}: the picker only when it can, got {p.get('picker')}", p.get("picker") is g["can"])
        ctx.check(f"{k}: Edit in Agents only for MINE, got {p.get('edit')!r}", p.get("edit") == ("Edit in Agents" if k == "MINE" else ""))
        ctx.check(f"{k}: Make it an agent only for the made kinds, got {p.get('make')!r}", p.get("make") == ("Make it an agent" if k in made else ""))
        ctx.check(f"{k}: no Undo before a pick, got {p.get('undo')!r}", p.get("undo") == "")
        # controls hold still (BUILDER-RULES): the button row is drawn from the first draw whenever it will hold a button,
        # and Undo's room is kept there whenever a pick can bring it, so neither Undo nor the row pushes anything later
        # O2-8 (a): a pick for main has no Undo (its answer's undo is null), so MAIN keeps no room for one
        room = bool(g["can"]) and k != "MAIN"
        ctx.check(f"{k}: the button row from the first draw when a button can be in it, got {p.get('btns')!r}",
                  p.get("btns") is (room or k == "MINE" or k in made))
        ctx.check(f"{k}: Undo's room held from the first draw when a pick can bring Undo, got {p.get('undoRoom')!r}", p.get("undoRoom") is room)
    ctx.check(f"MAIN: no hidden Undo and no empty button row, got {got.get('MAIN')}",
              (got.get("MAIN") or {}).get("btns") is False and (got.get("MAIN") or {}).get("undoRoom") is False)
    ctx.check(f"MINE's two rows, got {got.get('MINE', {}).get('rows')}", got.get("MINE", {}).get("rows") == two)
    e = got.get("error") or {}
    ctx.check(f"a failed GET: its one row, no picker, no button, got {e}",
              e.get("rows") == ["Could not read this helper's agent: no answer"] and e.get("picker") is False
              and e.get("edit") == e.get("make") == e.get("undo") == "" and e.get("heading") == "MODEL"
              and e.get("btns") is False and e.get("undoRoom") is False)
    ctx.check(f"still reading: its one row, got {got.get('reading')}",
              (got.get("reading") or {}).get("rows") == ["Reading this helper's agent..."])
    p = got.get("picked") or {}
    ctx.check(f"after a pick: its line replaces the rows, first stays, Undo, got {p}",
              p.get("rows") == ["Made media-reader, an agent of yours on gpu-box:fast: main can start it now, unless it names a model itself."]
              and p.get("first") == D["ROUTED"]["first"] and p.get("undo") == "Undo" and p.get("picker") is True)
    u = got.get("undone") or {}
    ctx.check(f"after Undo: its line, Undo gone, got {u}", u.get("rows") == ["Taken back: media-reader is gone."] and u.get("undo") == "")
    ctx.check(f"a refusal's own line, else 'Not saved: {{error}}.', got {got.get('refused')}",
              got.get("refused") == ["Not switched: main is in a turn: pick again when it ends.", "Not saved: the name is taken."])
    # a failed Undo is not a failed save: the route's own line, else the design's Undo refusal head "Not undone:"
    ctx.check(f"a refused Undo: its own line, else 'Not undone: {{error}}.', got {got.get('undoRefused')}",
              got.get("undoRefused") == ["Not undone: media-reader was changed since.", "Not undone: no answer."])


@test
def test_a_workflow_or_line_card_has_no_model_block(ctx: Ctx):
    """O2-5, rewritten to O2-9 (it was ruling F's "a group's sheet has none"): `modelAid(id)` is still a member's own helper
    and main's "main"; a workflow block's card, a step's, a line label's (main's line into a group included) and a box of a
    drawn map read no agent for it, whatever row is chosen: no block and no request, their wait Last said's."""
    ids = ["member:k1", "box:main", "group:1", "box:coder", "step:w:1", "head:w", "line:main>group:1"]
    js = "console.log(JSON.stringify({own: D.map((i) => M.mb.modelAid(i)), picked: M.mb.modelFor ? D.map((i) => M.mb.modelFor(i, 'k9')) : 'missing'}));"
    got = _run(["mb"], js, ids)
    ctx.check(f"modelAid: member -> its helper, main -> main, every other -> null, got {got.get('own')}",
              got.get("own") == ["k1", "main", None, None, None, None, None])
    ctx.check(f"modelFor with row k9 chosen: only a group's card takes the chosen row, got {got.get('picked')}",
              got.get("picked") == ["k1", "main", "k9", None, None, None, None])


@test
def test_a_groups_card_has_the_chosen_rows_model_block(ctx: Ctx):
    """3.6.0.15 O2-9 (the coordinator's ruling): the MODEL block belongs to the CHOSEN agent of the card, as Pause, Stop
    and the steer box do. `modelFor(id, pickAid)`: a member's card its own helper, main's "main" (the chosen row changes
    neither), a GROUP's card the chosen row's agent, none with no row chosen. `headingOf(id, name)`: "MODEL" on a member's
    and main's card, "MODEL of {name}" on a group's. StepIn.tsx passes the chosen row; a block per helper the card named,
    keyed by its agent id (what it read, a pick's line and Undo's token kept while the card lives), the chosen one shown,
    another row chosen closes it."""
    js = """const f = M.mb.modelFor, h = M.mb.headingOf;
console.log(JSON.stringify(f && h ? {
  member: [f("member:k1", null), f("member:k1", "k2")], main: [f("box:main", null), f("box:main", "k2")],
  group: [f("group:1", "k2"), f("group:1", null), f("group:1", "")],
  heads: [h("member:k1", "sorter"), h("box:main", "main"), h("group:1", "sorter"), h("group:3", "Judge")]} : {}));"""
    got = _run(["mb"], js, None)
    ctx.check(f"a member's card: its own helper, whatever row is chosen, got {got.get('member')}", got.get("member") == ["k1", "k1"])
    ctx.check(f"main's card: main, got {got.get('main')}", got.get("main") == ["main", "main"])
    ctx.check(f"a group's card: the chosen row's agent, none without one, got {got.get('group')}", got.get("group") == ["k2", None, None])
    ctx.check(f"the heading: MODEL, MODEL, 'MODEL of {{name}}' on a group's, got {got.get('heads')}",
              got.get("heads") == ["MODEL", "MODEL", "MODEL of sorter", "MODEL of Judge"])
    st = (SRC / "routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    ctx.check("StepIn.tsx: the block's agent from the card and its CHOSEN row (`modelFor(t.id, chosen?.aid`)",
              "const aid = modelFor(t.id, chosen?.aid" in st and "modelAid(" not in st)
    body = st.split('data-testid="map-step-in-body">', 1)[-1].lstrip()
    ctx.check("StepIn.tsx: a block per helper the card named, keyed by its id, the chosen one shown, its heading headingOf",
              body.startswith("{met.current.map((x) => <StepInModel key={x} sid={sid} aid={x} shown={x === aid}")
              and "heading={headingOf(t.id, chosen?.name" in body)
    src = (SRC / "routes/crew/map/StepInModel.tsx").read_text(encoding="utf-8")
    ctx.check("StepInModel.tsx: another row chosen closes it (`if (!shown && open) setOpen(false)`), nothing drawn while not shown",
              "if (!shown && open) setOpen(false);" in src and "if (!shown) return null;" in src)
    ctx.check("StepInModel.tsx: the row's heading is the one given (`{heading}`)",
              '<b className="mp-step-in-model-head">{heading}</b>' in src)


@test
def test_a_groups_model_row_reserves_its_longest_heading(ctx: Ctx):
    """3.6.0.16 U4 (the coordinator's ruling): on a group's card the MODEL row is as tall, from the first draw, as its
    LONGEST member's heading needs: `headRoom(id, kept, names)` gives the headings of every member the card has named, as
    invisible sizers in the heading's cell (never shrinking: a helper that joins may grow it once); a member's and main's
    card get none, so they are unchanged by a pixel."""
    js = """const r = M.mb.headRoom;
console.log(JSON.stringify(r ? {member: r("member:k1", [], ["sorter"]), main: r("box:main", [], ["main"]),
  group: r("group:1", [], ["sorter", "a-much-longer-helper-name"]), joined: r("group:1", ["MODEL of sorter"], ["sorter", "Judge"]),
  left: r("group:1", ["MODEL of sorter", "MODEL of Judge"], ["sorter"])} : {}));"""
    got = _run(["mb"], js, None)
    ctx.check(f"a member's and main's card: no sizer, got {got.get('member')} {got.get('main')}", got.get("member") == [] and got.get("main") == [])
    ctx.check(f"a group's card: every member's heading, got {got.get('group')}",
              got.get("group") == ["MODEL of sorter", "MODEL of a-much-longer-helper-name"])
    ctx.check(f"a helper joins: its heading added; one leaves: kept (never shrinks), got {got.get('joined')} {got.get('left')}",
              got.get("joined") == ["MODEL of sorter", "MODEL of Judge"] and got.get("left") == ["MODEL of sorter", "MODEL of Judge"])
    src = (SRC / "routes/crew/map/StepInModel.tsx").read_text(encoding="utf-8")
    sizer = [ln for ln in src.splitlines() if "room.map(" in ln]  # 3.6.0.17 N3: on the sizer itself, not anywhere in the file
    ctx.check(f"StepInModel.tsx: the sizers are hidden from the reader (aria-hidden) in the heading's cell, got {sizer}",
              len(sizer) == 1 and re.search(r'<b\b[^>]*mp-step-in-model-sizer[^>]*aria-hidden="true"', sizer[0]) is not None)


@test
def test_the_model_rows_hold_only_an_answers_height(ctx: Ctx):
    """3.6.0.16 U5 (the coordinator's ruling): the rows' kept height is taken from the first draw of an ANSWER (a read
    that worked), never from "reading" and never from the error row: an error row holds nothing (`holdsRoom`)."""
    js = """const h = M.mb.holdsRoom, a = {kind: "MINE", name: "sorter", model: "auto", first: "", line: "a line", can: true, now: true};
console.log(JSON.stringify(h ? [h(null), h("reading"), h({error: "busy"}), h(a)] : null));"""
    got = _run(["mb"], js, None)
    ctx.check(f"null, reading and an error hold nothing; an answer holds its rows' height, got {got}", got == [False, False, False, True])
    src = (SRC / "routes/crew/map/StepInModel.tsx").read_text(encoding="utf-8")
    ctx.check("StepInModel.tsx keeps the height only of an answer's draw (`holdsRoom(got)` guards the write of the kept height)",
              re.search(r"holdsRoom\(got\)\)\s*held\.current\s*=", src) is not None)


@test
def test_the_model_request_ends_with_the_sheet(ctx: Ctx):
    """O2-5, O2-8: ONE GET of crew/agent-model, sent at the block's first open (never at the sheet's click), aborted and
    its answer dropped when the sheet goes; no timer (the 1 s wait went with the sheet's wait for it); no interval; its
    POSTs (the pick, Undo) through `call(` with an abort signal. A close keeps the answer, the pick's line and Undo's
    token: they live in StepInModel itself, beside the open state, not in a part a close takes out of the page."""
    p = SRC / "routes/crew/map/StepInModel.tsx"
    src = p.read_text(encoding="utf-8") if p.is_file() else ""
    ctx.check("StepInModel.tsx exists", bool(src))
    ctx.check("one api.get( of crew/agent-model with the session and the agent",
              len(re.findall(r"\bapi\.get[<(]", src)) == 1 and '"crew/agent-model", { session: sid, agent: aid }' in src)
    ctx.check("its cleanup aborts the read when the sheet goes, and an aborted answer is dropped",
              "useEffect(() => () => live.current?.abort(), [])" in src and "ctl.signal.aborted ||" in src)
    ctx.check("no timer and no interval (no setTimeout(, no setInterval()", "setTimeout(" not in src and "setInterval(" not in src)
    comp = src.split("export function StepInModel", 1)[-1]
    ctx.check("the open state, the answer, the pick's line and Undo's token live in StepInModel (a close keeps them)",
              "useState(false)" in comp and "useModel(sid, aid)" in comp and "useState<After | null>(null)" in comp
              and comp.count("export function") == 0)
    posts = re.findall(r'\bcall(?:<[^>]*>)?\("POST", "(crew/agent-model(?:/undo)?)"[^;]*?ctl\.signal\)', src)
    ctx.check(f"the pick and Undo POST through call( with the abort signal, got {posts}",
              sorted(posts) == ["crew/agent-model", "crew/agent-model/undo"])
    ctx.check("no api.post( (it takes no signal)", "api.post" not in src)
    # controls hold still: the rows keep the height of their first draw (a pick's shorter line moves nothing under them),
    # Undo's room is held hidden until a pick brings it, and Undo's refusal is its own
    ctx.check("the rows hold their first draw's height (`minHeight: held.current`)", "minHeight: held.current" in src)
    ctx.check("Undo's room held hidden before a pick (`mp-step-in-model-held`)", "mp-step-in-model-held" in src)
    ctx.check("Undo's refusal reads as Undo's (`refused(e, true)`)", "refused(e, true)" in src)


@test
def test_a_groups_card_says_why_its_chosen_row_got_its_model(ctx: Ctx):
    """3.6.0.15: a group whose helpers are all done folds and its members' boxes (and their hovers) are hidden, so
    the group's card is where a person reads "Why this model: ..." for the row he chose (the real-use step
    auto-groups reads it there). A member's card keeps its own line; main's card and a workflow's have none."""
    src = (Path(__file__).resolve().parent.parent / "halo_harness/studio/ui/src/routes/crew/map/StepIn.tsx").read_text(encoding="utf-8")
    ctx.check("the head's why line is the member's own, else a group's chosen row's",
              'const why = t.why || (t.id.startsWith("group:") && m ? whyThisModel(m.reason) : "");' in src)
    ctx.check("the head draws that line under the one test id",
              src.count('data-testid="map-step-in-why">{why}</p>') == 1 and "{t.why}" not in src)
    ctx.check("the words come from the one place that writes them", 'whyThisModel, type Said } from "./truthBits"' in src)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
