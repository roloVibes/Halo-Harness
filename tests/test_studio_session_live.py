"""tests.test_studio_session_live -- Session's Live column in a real browser
(Halo 3.1.5.0 R3, the owner: "the entire right side on the dashboard
landing page is like scrolling visually seeing everything working in real
time"; headless Chrome through the driver base,
tests/helpers/studio_session_live.py `live`; skipped without one).

Over this harness's real session (a lead, an implementer and a researcher
mid-work) plus three extra agents and scripted feed frames
(tests/helpers/studio_live_rig.py):

1. the arrangement (3.6.0.0 R0a, the stage): Live the main thing, the widest; Map in the left drawer, Cost in the
   right one; Agent / Activity / Attention closed, buttons in the view bar;
2. two agents' lines interleave in arrival order, each tagged with its
   agent's name; an agent's text joins its own recent line;
3. a tool row shows its target, its clock ticks while it runs (the map node
   shows "Bash Ns" too) and it takes its result's first line;
4. Follow is on; a scroll up pauses it, new lines count on the "↓ N new"
   pill, the pill resumes it at the bottom;
5. a tag click pins its agent (only its lines, the Steer box), Esc unpins;
   hovering a line lights that agent's node on the map;
6. an ask lands as an amber card with its A / R / S / O keys; a new agent's
   spawn and a finished agent's hand-back land as their own lines;
7. 1000 more lines keep the DOM at the newest 500, the rest named as older;
8. (3.6.0.0 R5: the capture tool's DOM count of both scenes went with the Roles scene.)
9. (3.1.7.0 R1) Fleet's time and KIND lead a tool, a text and a state row,
   stacked under 440 px; a click opens a tool row's whole result.
10. (3.6.0.17 N2) a running `!` command's row carries its own Stop; a model's tool row none.
11. (3.6.0.23 PV) the objective and the plan chip in the Feed's title bar, the Feed's head unmoved; the plan's list
    opens on a click (the one move), the fold kept across a reload.
12. (3.6.0.36, point 4) a full path in a row is a control: a click asks Studio to open its folder (a stand-in here).
13. (3.6.0.39) a short name (`out/report.md`) becomes a control only when a rest of the pointer found it in the
    session's own folder; a reply's code block carries its paths; the Prompt panel opens files too.
14. (3.6.0.39, X8) an unquoted full path with a space grows over its whole length after a rest; a click shows it whole.
15. (3.6.0.40) a workflow run's node is marked by how its run ended: □ (calm) ran to its end without a success, ■
    stopped, ✓ a success, ✕ (red) only a failed run.
16. (3.6.0.44) a run that ended while another section showed: back on Session the Feed's last rows are its end words
    and its receipt's assessment line; each helper's SPAWN row stands at the helper's own start time.
Run: python -m tests.test_studio_session_live
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.studio_session_plan import LONG_NOW, LONG_OBJ  # noqa: E402

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
_RUNS: dict = {}


def _driver(*argv: str) -> "tuple[subprocess.CompletedProcess, dict]":
    from tests.helpers.chrome_driver import driver_env, find_chrome
    if not find_chrome():
        raise SkipTest("no Chrome found (the Live column needs headless Chrome)")
    if argv not in _RUNS:
        r = subprocess.run([sys.executable, "-m", "tests.helpers.studio_session_live", *argv], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=500, env=driver_env(REPO), cwd=str(REPO))
        try:
            info = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            info = {}
        _RUNS[argv] = (r, info)
    r, info = _RUNS[argv]
    if info.get("skip"):
        raise SkipTest(info["skip"])
    return r, info


def _ran(ctx: Ctx, r, got) -> None:
    ctx.check(f"the driver ran, got {r.returncode} {got.get('failed')!r} {r.stderr[-600:]!r}", r.returncode == 0 and "failed" not in got)


@test
def test_the_default_arrangement_gives_live_the_right_side(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    a = got.get("arrangement") or {}
    live = a.get("session-live") or ["", 0]
    ctx.check(f"Feed is the main thing and the widest panel, got {a}", live[0] == "main" and all(live[1] > v[1] for k, v in a.items() if k != "session-live"))
    ctx.check(f"Live (the drawing) in the left drawer, Cost in the right one, got {a.get('session-map')} {a.get('session-cost')}",
              (a.get("session-map") or [""])[0] == "left" and (a.get("session-cost") or [""])[0] == "right")
    t = got.get("titles") or {}
    ctx.check(f"3.6.0.2 R35: the main panel reads Feed, the left drawer Live (ids unchanged), got {t}",
              t.get("session-live") == "Feed" and t.get("session-map") == "Live")
    closed = [a.get(k) for k in ("session-agent", "session-activity", "session-attention")]
    ctx.check(f"Agent, Activity, Attention: closed, buttons in the view bar, got {closed}", all(s and s[0] == "closed" for s in closed))
    ctx.check("Follow is on by default", got.get("follow_default") is True)


@test
def test_two_agents_interleave_in_arrival_order_with_their_tags(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    order = got.get("order") or []
    ctx.check(f"ALPHA (implementer), BRAVO (researcher), the implementer's tool, in that order, got {order}",
              [o[:2] for o in order] == [["impl", "text"], ["res", "text"], ["impl", "tool"]])
    ctx.check(f"each tagged with its agent's name, got {order}", [o[2] for o in order] == ["implementer", "researcher", "implementer"])
    ctx.check("the researcher's next words joined its own line", got.get("joined") is True)


@test
def test_a_tool_row_ticks_and_takes_its_result(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check(f"the row names its target, got {got.get('tool_target')!r}", got.get("tool_target") == "git status --short")
    e = got.get("elapsed") or ["", ""]
    secs = [int(m.group(1)) if (m := re.match(r"(\d+)s$", str(x or ""))) else -1 for x in e]
    ctx.check(f"its clock ticks while it runs, got {e}", secs[0] >= 0 and secs[1] >= secs[0] + 2)
    ctx.check(f"it takes its result's first line, got {got.get('result')!r}", str(got.get("result") or "").endswith("M basket.py"))


@test
def test_every_line_leads_with_fleets_time_and_kind_columns(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    kinds = [(got.get(k) or ["", ""])[1] for k in ("cols_tool", "cols_text", "cols_state")]
    ctx.check(f"HH:MM:SS and TOOL / TEXT / STATE on a tool, a text and a state row, got {kinds} {got.get('clock_ok')}", kinds == ["TOOL", "TEXT", "STATE"] and got.get("clock_ok") is True)
    ctx.check(f"the tool row reads like Fleet's log, got {got.get('tool_reads')!r}", got.get("tool_reads") == "runs Bash")
    w, n = got.get("wide") or {}, got.get("narrow") or {}
    row = lambda d, *k: max(d[x] for x in k) - min(d[x] for x in k) <= 8  # noqa: E731  (one row: baselines aligned)
    ctx.check(f"wide: time, kind, tag and body on one row, got {w}", bool(w) and row(w, "time", "kind", "tag", "body"))
    ctx.check(f"under 440 px: time, kind, tag on one row, the body under them, full width, got {n}",
              bool(n) and row(n, "time", "kind", "tag") and n["body"] >= n["tag_bottom"] - 1 and n["body_w"] >= 300 and n["body_h"] < 120)


@test
def test_a_tool_row_click_opens_its_whole_result(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check(f"a landed row with more than one line opens: both lines, got {got.get('tool_more')} {got.get('full')!r}",
              got.get("tool_more") is True and "M basket.py" in str(got.get("full")) and "?? notes.md" in str(got.get("full")))
    ctx.check(f"a second click closes it, got {got.get('full_closed')!r}", got.get("full_closed") == "closed")


@test
def test_a_running_bang_row_carries_stop(ctx: Ctx):
    """3.6.0.17 N2 (a thing that runs needs a way to stop it in every view that shows it): a running `!` command's row in
    the Feed carries its own Stop, as its row in the Prompt panel does (tests/helpers/studio_session_insight.py bang_stop)."""
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check(f"a model's Bash row (toolu_1) carries no Stop, got {got.get('model_row_stops')}", got.get("model_row_stops") == 0)
    ctx.check(f"the running `!` row reads Stop with its title, got {got.get('bang_stop')} {got.get('bang_error', '')}",
              got.get("bang_stop") == ["Stop", "Stop: ends this command now, and a running turn with it (Esc in the terminal does the same)"])
    ctx.check(f"a click asks this session's interrupt, once, got {got.get('bang_calls')}", got.get("bang_calls") == [[got.get("sid"), "interrupt"]])
    ctx.check(f"... and opens nothing, got {got.get('bang_opened')}", got.get("bang_opened") is False)
    run, end = got.get("bang_running") or {}, got.get("bang_ended") or {}
    s, ru = run.get("stop") or {}, run.get("runs") or {}
    ctx.check(f"the Stop is of text height (no taller than the row's words), got {s} {ru}",
              bool(s) and bool(ru) and s.get("height", 99) <= ru.get("height", 0) + 0.5)
    ctx.check(f"when the result lands the Stop is gone, got {end.get('stop')}", bool(end) and end.get("stop") is None)
    same = lambda a, b, *k: bool(a) and bool(b) and all(abs(a[x] - b[x]) <= 0.5 for x in k)  # noqa: E731
    ctx.check(f"the row's first line keeps its height and the elapsed time its place, got {run} {end}",
              same(run.get("runs"), end.get("runs"), "top", "bottom")
              and same(run.get("elapsed"), end.get("elapsed"), "top", "bottom", "right"))
    # the join's repair after the review: the Stop is drawn only on a session of THIS harness (a peer harness's `!` row
    # would post to this Studio's own door, which has no such session and answers 404): the rule's source, both parts
    src = (REPO / "halo_harness" / "studio" / "ui" / "src" / "routes" / "session" / "LiveTool.tsx").read_text(encoding="utf-8")
    ctx.check("the Stop is drawn only when the row's harness is the local one",
              re.search(r"const mine = useFleet\(\(s\) => parseKey\(l\.key\)\.h === localId\(s\)\)", src) is not None
              and re.search(r"isBang\(l\.id\) && !l\.ended && mine && \(", src) is not None)


@test
def test_follow_pauses_on_scroll_up_and_the_pill_resumes(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check("with Follow on, the newest line is in view", got.get("at_bottom") is True)
    ctx.check(f"a scroll up pauses it, got {got.get('paused')!r}", got.get("paused") == "paused")
    ctx.check(f"new lines count on the pill while it stays put, got {got.get('pill')!r} {got.get('stayed_up')}",
              re.match(r"\d+ new rows? · follow$", str(got.get("pill") or "").strip()) is not None and got.get("stayed_up") is True)
    ctx.check(f"the pill resumes it at the bottom, got {got.get('resumed')!r} {got.get('back_bottom')}",
              got.get("resumed") == "resumed" and got.get("back_bottom") is True)


@test
def test_a_tag_pins_esc_unpins_and_hover_lights_the_node(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check(f"a tag click pins its agent: only its lines, and opens no Steer box (3.6.0.11: Steer opens it), got {got.get('pinned')} {got.get('pinned_only')} {got.get('pinned_steer')}",
              got.get("pinned") == got.get("res_key") and got.get("pinned_only") is True and got.get("pinned_steer") is False)
    ctx.check(f"Esc shows everyone again, got {got.get('unpinned')!r} ({got.get('everyone_back')} agents)",
              got.get("unpinned") == "everyone" and (got.get("everyone_back") or 0) >= 4)


@test
def test_an_ask_lands_as_a_card_with_its_keys(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ask = got.get("ask") or ["", 0, ""]
    ctx.check(f"the reviewer's ask is an amber card with A / R / S / O, got {ask}",
              ask[0] == "reviewer" and ask[1] == 4 and "git push" in str(ask[2]))


@test
def test_a_spawn_and_a_finished_agent_land_in_the_column(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    sp = got.get("spawn_line") or ["", ""]
    ctx.check(f"a new agent's spawn line, tagged with it, naming who spawned it, got {sp}", sp[0] == "linter" and "main spawned it" in str(sp[1]))
    op = got.get("output_line") or ["", ""]
    ctx.check(f"an agent that finishes hands its last words back as a block, got {op}", op[0] == "docs" and op[1].startswith("CHANGES.md"))


@test
def test_a_thousand_lines_keep_the_dom_capped(ctx: Ctx):
    r, got = _driver("live")
    _ran(ctx, r, got)
    ctx.check(f"the newest 500 in the DOM of {got.get('total_lines')}, got {got.get('dom_lines')} in {got.get('flood_s')} s",
              got.get("dom_lines") == 500 and (got.get("total_lines") or 0) >= 1000)
    ctx.check(f"the rest are named as older, in Activity, got {got.get('older')!r}",
              re.match(r"\d+ older lines: the full log is in Activity", str(got.get("older") or "")) is not None)


def _gif_facts(path: Path) -> dict:
    """A GIF's signature, size, loop extension and frame count, read with the stdlib (GIF89a block walk)."""
    b = path.read_bytes()
    out = {"sig": b[:6], "w": int.from_bytes(b[6:8], "little"), "h": int.from_bytes(b[8:10], "little"), "loop": b"NETSCAPE2.0" in b[:4096], "frames": 0}
    i = 13 + (3 * 2 ** ((b[10] & 7) + 1) if b[10] & 0x80 else 0)
    while i < len(b) and b[i] != 0x3B:
        if b[i] == 0x21:  # an extension: its label, then sub-blocks
            i += 2
        elif b[i] == 0x2C:  # an image: its descriptor, its local table, the LZW byte, then sub-blocks
            out["frames"] += 1
            flags = b[i + 9]
            i += 10 + (3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0) + 1
        else:
            break
        while i < len(b) and b[i]:
            i += b[i] + 1
        i += 1
    return out


@test
def test_the_objective_and_the_plan_chip_in_the_feed_title_bar(ctx: Ctx):
    """3.6.0.23 PV after the first CI run, the coordinator's ruling (tests/helpers/studio_session_plan.py): the objective
    and the plan chip sit in the Feed panel's title bar from the first draw (the rig's prompt "Ship the basket discount
    fix", "no plan yet"), none of it in the head; the head and the Timeline do not move with no objective, a long one
    (an ellipsis in the bar, its hover whole) or a plan arriving (the list closed); a click opens the list (the one
    move, the objective whole at its top); a change of states keeps its height; the fold survives a reload; a click
    closes it and every place is back."""
    r, got = _driver("live")
    _ran(ctx, r, got)
    f = got.get("plan_first") or {}
    ctx.check(f"the title bar at the first draw: the objective, 'no plan yet' (28 px), no list, nothing in the head, got {f}",
              f.get("bar") is True and f.get("words") == "Ship the basket discount fix" and f.get("chip") == "no plan yet"
              and f.get("list") is False and f.get("in_head") is False and f.get("chip_h") == 28)
    p = got.get("plan_places") or []
    ctx.check(f"the Timeline's top, the head's and the bar's heights hold with no objective, a long one and a plan "
              f"arriving, got {p}", len(p) == 4 and all(x == p[0] for x in p) and (p[0][2] or 0) > 0)
    lo = got.get("plan_long_objective") or {}
    ctx.check(f"a long objective ends with an ellipsis in the bar, its hover whole, got {lo}",
              lo.get("ellipsis") is True and lo.get("ends") == "ellipsis" and lo.get("hover") == LONG_OBJ)
    pa = got.get("plan_arrived") or {}
    ctx.check(f"a plan arriving leaves the list closed, the chip 8 px or more from its neighbours, got {pa}",
              pa.get("list") is False and pa.get("expanded") == "false" and (pa.get("gap") or 0) >= 8)
    o, h = got.get("plan_opened") or [], got.get("plan_heights") or []
    ctx.check(f"a click opens the list (the one move), a change of states keeps the Timeline, got {o} after {p[-1:]}",
              len(o) == 2 and bool(p) and o[0] > p[0][0] and o[1] == o[0])
    oo = got.get("plan_open_objective") or {}
    ctx.check(f"the open list starts with the objective whole, wrapping, got {oo}", oo.get("words") == LONG_OBJ and oo.get("wraps") is True)
    ctx.check(f"the step that turns to 'doing' wraps in its activeForm words (so the height check means the twin), "
              f"got {got.get('plan_now_wraps')!r}", got.get("plan_now_wraps") is True)
    ctx.check(f"a change of states keeps the checklist's height, got {h}", len(h) == 2 and h[0] > 0 and h[0] == h[1])
    ctx.check(f"the chip's hover says the step in progress, got {got.get('plan_hover')!r}", got.get("plan_hover") == "Now: Fixing the discount order")
    ctx.check(f"each step a mark and a word, the one in progress in its activeForm words, got {got.get('plan_rows')}",
              got.get("plan_rows") == [["completed", "✓ done", "Read basket.py"], ["completed", "✓ done", "Fix the discount order"],
                                       ["in_progress", "▸ doing", LONG_NOW]])
    ro = got.get("plan_reload_open") or {}
    ctx.check(f"after a reload the list is still open (the fold kept), got {ro}",
              ro.get("chip") == "Plan 2 of 3" and ro.get("expanded") == "true" and ro.get("list") is True)
    cl = got.get("plan_closed") or {}
    ctx.check(f"a click closes it and every place is back, got {cl} vs {p[:1]}", cl.get("list") is False and bool(p) and cl.get("place") == p[0])
    rc = got.get("plan_reload_closed") or {}
    ctx.check(f"after a reload it is still closed, got {rc}", rc.get("chip") == "Plan 2 of 3" and rc.get("expanded") == "false" and rc.get("list") is False)


@test
def test_the_feed_head_is_one_row_with_follow_screenshot_and_export(ctx: Ctx):
    """3.6.0.36, point 10 (the owner: "session tab has many buttons that take space and we do not need - steer button
    above the feed we do not need ... remove thinking button; the drop down options above the live feed are not
    necessary; change session button - what does that do? ... that entire section about the live feed takes up space
    and should be removed or shrunk"): tests/helpers/studio_session_head.py."""
    r, got = _driver("head")
    _ran(ctx, r, got)
    ctl = got.get("controls") or []
    gone = ("session-live-steer-open", "live-think-view", "session-live-agent", "session-live-kind-pick", "session-feed-change", "select")
    ctx.check(f"no Steer, Thinking, agent pick, kind pick or Change session in the head, got {ctl}", bool(ctl) and not any(g in ctl for g in gone))
    ends = ["session-live-follow", "session-live-screenshot", "trace-export"]
    ctx.check(f"Follow, Screenshot and Export, in that order, got {ctl}", [x for x in ctl if x in ends] == ends)
    ctx.check(f"no LIVE word, got {got.get('kicker')}", got.get("kicker") == [])
    for k in ("row", "row_pinned"):
        row = got.get(k) or {}
        ctx.check(f"{k}: one row, every part within 12 px of the head's top (a second row starts 30 px down), the head at most "
                  f"44 px high, got {row}", bool(row.get("tops")) and max(row["tops"]) <= 12 and row.get("height", 99) <= 44)
    w = got.get("words") or {}
    ctx.check(f"the session in words on that row: one line, cut with an ellipsis, the whole line in its hover, got {w}",
              w.get("nowrap") is True and w.get("ellipsis") is True and " · " in str(w.get("title")))
    ctx.check(f"with no other session open, no 'other sessions running' chip, got {got.get('others')}", got.get("others") is False)
    a, b = got.get("ends_first") or {}, got.get("ends_pinned") or {}
    ctx.check(f"the buttons hold still while 41 lines arrive and a pin's chip comes, got {a} {b}", len(a) == 3 and a == b)


@test
def test_a_rows_steer_opens_the_steer_box_with_pause_and_stop(ctx: Ctx):
    """3.6.0.36, point 10 (the owner: "a user can click steer in the feed if they want to steer something")."""
    r, got = _driver("head")
    _ran(ctx, r, got)
    s = got.get("row_steer") or {}
    ctx.check(f"main's row's steer: the box on main, Pause and Stop in it, got {s}",
              s.get("key") == got.get("main_key") and s.get("pause") == "Pause" and s.get("stop") == "Stop")


@test
def test_follow_is_on_at_load_and_the_newest_row_takes_it_again(ctx: Ctx):
    """3.6.0.36, point 10 (the owner: "live button that follows what's hapening should be on by default"): on at load
    (store.ts `follow: true`); a scroll up pauses it; a scroll back to the newest row follows again (follow.ts onScroll)."""
    r, got = _driver("head")
    _ran(ctx, r, got)
    ctx.check(f"on at load, the button pressed, got {got.get('follow_at_load')}", got.get("follow_at_load") == ["true", "true"])
    ctx.check(f"a scroll up pauses it, the newest row again follows, got {got.get('paused')!r} {got.get('back')!r}",
              got.get("paused") == "paused" and got.get("back") == "following")


@test
def test_the_timeline_is_off_until_its_button_and_the_browser_keeps_the_choice(ctx: Ctx):
    """3.6.0.36, point 8 (the owner: "the timeline in studio session, cool but little usefulness, have that as a button if
    a user wants to see that but default off unless a user wants to see that")."""
    r, got = _driver("timeline")
    _ran(ctx, r, got)
    a, on, back, off = (got.get(k) or {} for k in ("at_load", "on", "reloaded", "off"))
    ctx.check(f"at load: no strip, the head's Timeline not pressed, its title, nothing kept, got {a}",
              a.get("strip") is False and a.get("lanes") is False and a.get("pressed") == "false" and a.get("title") == "Show the timeline"
              and a.get("label") == "Timeline" and a.get("kept") is None)
    ctx.check(f"a click draws it, pressed, kept in this browser, got {on}", on.get("strip") is True and on.get("lanes") is True and on.get("pressed") == "true" and on.get("kept") == "1")
    ctx.check(f"a reload draws it again, got {back}", back.get("strip") is True and back.get("pressed") == "true")
    ctx.check(f"a second click hides it, got {off}", off.get("strip") is False and off.get("pressed") == "false" and off.get("kept") == "0")
    src = (REPO / "halo_harness" / "studio" / "ui" / "src" / "routes" / "session" / "Live.tsx").read_text(encoding="utf-8")
    ctx.check("while hidden nothing is computed for it (phaseMap only when shown)", "timeline ? phaseMap(all) : null" in src)


@test
def test_a_thought_and_a_talk_show_eight_lines_and_a_cut_hand_back_says_show_all(ctx: Ctx):
    """3.6.0.36, point 7a (the owner: "the studio live feed is too short e.g., i want a few more lines before being cut off
    and i have to click show more"): eight lines (were four); a hand-back about twice as long (1800 characters, 19em;
    were 900, 9.5em) and, when cut, the same show all / show less (it was cut with no control)."""
    r, got = _driver("full")
    _ran(ctx, r, got)
    for k in ("think8", "talk8"):
        v = got.get(k) or {}
        ctx.check(f"{k}: fourteen lines clamped at eight with show all, got {v}", v.get("cut") is True and v.get("lines") == 8 and v.get("more") == "show all")
    cut, whole = got.get("out_cut") or [0, ""], got.get("out_all") or [0, ""]
    ctx.check(f"the 3000-character hand-back: about 1800 shown, show all, got {cut}", 1700 <= cut[0] <= 1810 and cut[1] == "show all")
    ctx.check(f"show all: all of it, then show less, got {whole}", whole[0] in (2999, 3000) and whole[1] == "show less")
    src = (REPO / "halo_harness" / "studio" / "ui" / "src" / "routes" / "fleet" / "StreamViews.tsx").read_text(encoding="utf-8")
    ctx.check("the Agents inspector's thoughts keep four lines (its Clamp takes no lines=)", "<Clamp " in src and "lines=" not in src)


@test
def test_full_output_shows_every_row_whole_and_new_rows_too(ctx: Ctx):
    """3.6.0.36, point 7b (the owner: "add a button to show the full output so i can follow the full output ... there
    should be a button to completely show full output")."""
    r, got = _driver("full")
    _ran(ctx, r, got)
    ctx.check(f"the head's Full output, off, its title, nothing kept, got {got.get('button')}",
              got.get("button") == ["Full output", "false", "Show every row in full, and keep doing so for new rows", None])
    f = got.get("full_on") or {}
    ctx.check(f"on: kept in this browser; the thought, the talk, a thought that came after, all whole, got {f}",
              f.get("kept") == "1" and f.get("think") is True and f.get("talk") is True and f.get("later") is True)
    ctx.check(f"on: the hand-back whole, the tool's result open, whole, in no small scrolling box, got {f}",
              f.get("out") in (2999, 3000) and (f.get("tool_open") or 0) >= 6000 and f.get("tool_box") == "none")
    ctx.check(f"on: Follow keeps the newest row in view, got {f}", f.get("follow") == "true" and f.get("at_bottom") is True)
    off = got.get("full_off") or {}
    ctx.check(f"off again: kept off, the thought clamped at eight again, got {off}", off.get("kept") == "0" and (off.get("think") or {}).get("lines") == 8)


@test
def test_texts_and_results_are_kept_to_20000_characters_and_a_cut_says_where_the_whole_is(ctx: Ctx):
    """3.6.0.36, point 7c ("completely"): the browser kept the last 1600 characters of a text and the first 4000 of a
    result (silently: "..."); now 20000, and past them the row says so at the cut and where the whole text is."""
    r, got = _driver("full")
    _ran(ctx, r, got)
    ctx.check(f"a 5000-character text whole, got {got.get('text5k')}", got.get("text5k") == 5000)
    t = got.get("text25k") or [0, ""]
    ctx.check(f"a 25000-character text: the last 20000 kept, the start says it is cut and where it all is, got {t}",
              t[0] == 20000 and str(t[1]).startswith("[cut here: the Feed keeps the last 20000 characters of this text; the session's transcript has it all]"))
    ctx.check(f"a 6599-character result whole (it was cut at 4000), got {got.get('r6k')}", got.get("r6k") == 6599)
    r25 = got.get("r25k") or [0, ""]
    ctx.check(f"a 27999-character result: the first 20000, then where it is cut and where it all is, got {r25}",
              str(r25[1]).endswith("[cut here: the Feed keeps the first 20000 of 27999 characters of this result; the session's transcript has them all]"))


@test
def test_three_hundred_long_rows_with_full_output_keep_the_page_usable(ctx: Ctx):
    """3.6.0.36, point 7d: 300 tool rows of 4000 characters each with Full output on. The measure is a count (rows and
    characters on the page), never a time: every row is in the page, every result open, the newest row in view, and a
    click on Full output is still taken (the test's last step)."""
    r, got = _driver("full")
    _ran(ctx, r, got)
    f = got.get("flood") or {}
    ctx.check(f"300 more rows, every result open, over a million characters on the page, the newest in view, got {f}",
              (f.get("rows") or 0) >= 300 and (f.get("open") or 0) >= 300 and (f.get("chars") or 0) >= 1_000_000
              and f.get("follow") == "true" and f.get("at_bottom") is True)
    ctx.check("Full output turned off again afterwards (the page still answered a click)", (got.get("full_off") or {}).get("kept") == "0")


@test
def test_the_committed_gifs_loop_at_1500x900_under_3mb(ctx: Ctx):
    for name in ("studio-session.gif",):  # 3.6.0.0 R5: the Roles GIF went with Cast
        path = REPO / "docs" / "media" / name
        ctx.check(f"docs/media/{name} exists", path.is_file())
        if not path.is_file():
            continue
        f = _gif_facts(path)
        ctx.check(f"{name}: a looping GIF89a at 1500 x 900, 24 frames or more, at most 3 MB, got {f} {path.stat().st_size} bytes",
                  f["sig"] == b"GIF89a" and (f["w"], f["h"]) == (1500, 900) and f["loop"] and f["frames"] >= 24 and path.stat().st_size <= 3 * 1024 * 1024)
    for name in ("studio-session.png", "studio-session-live.png"):
        path = REPO / "docs" / "media" / name
        ctx.check(f"docs/media/{name}: a PNG under 1 MB", path.is_file() and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and path.stat().st_size < 1024 * 1024)


@test
def test_a_full_path_in_a_row_opens_its_folder_on_a_click(ctx: Ctx):
    """3.6.0.36, point 4 (the owner: "when halo gives a full path of a deliverable or file, can it launch the file
    explorer when clicked and go to the folder that hosts that file?"); the file manager is a stand-in (nothing opens)."""
    r, got = _driver("paths")
    _ran(ctx, r, got)
    want = got.get("want_paths") or ["?"]
    ctx.check(f"the text row's full paths, plain and in inline code, are controls, got {got.get('text_paths')}", got.get("text_paths") == want)
    ctx.check(f"the row's text is what was said, character for character, got {got.get('text_before')!r}",
              got.get("text_before") == got.get("said") and got.get("text_after") == got.get("said"))
    ctx.check(f"a drag over a path selects it and asks nothing, got {got.get('drag_selected')!r} {got.get('drag_asked')}",
              bool(got.get("drag_selected")) and got.get("drag_asked") == [])
    ctx.check(f"a drag the browser selected nothing for is still a drag: nothing is asked, got {got.get('bare_drag')}",
              got.get("bare_drag") == ["", []])
    ctx.check(f"a click asks Studio to show that path, once, and does not choose the row, got {got.get('click_asked')} "
              f"{got.get('row_chosen')!r} (the press reached the path: {got.get('click_on_path')})", got.get("click_asked") == want[:1] and not got.get("row_chosen"))
    ctx.check(f"a path Studio could not show says why under it, got {got.get('why')!r} {got.get('why_shown')!r}",
              got.get("why") == got.get("not_here") and got.get("not_here") in str(got.get("why_shown")))
    tp = got.get("tool_paths") or []
    # the target is drawn cut at 90 characters ("…" at its end) when the path is longer: the control is then that cut
    # text and still asks for the whole path (the click below); the result always carries it whole
    drawn = tp[0][1] if tp else ""
    target_ok = drawn == want[0] or (len(want[0]) > 90 and drawn.endswith("…") and len(drawn) > 60 and want[0].startswith(drawn[:-1]))
    ctx.check(f"a tool row's target and result carry the path as a control, got {tp}",
              len(tp) == 2 and target_ok and tp[1][1] == want[0] and "slv-target" in tp[0][0] and "slv-result" in tp[1][0])
    ctx.check(f"a click on the target asks for it and does not open the tool row, got {got.get('tool_asked')} {got.get('tool_opened')!r} "
              f"(the press reached the path: {got.get('tool_reached')})",
              (got.get("tool_asked") or [])[2:] == want[:1] and not got.get("tool_opened"))
    src = (REPO / "halo_harness" / "studio" / "ui" / "src" / "routes" / "session" / "PathText.tsx").read_text(encoding="utf-8")
    ctx.check("a row of another machine's harness (a peer) gets no control: only a local harness's rows are read",
              "h?.local ? pathOs(h.os) : null" in src)


def _short(ctx: Ctx) -> dict:
    """3.6.0.39's part of the `paths` run (tests/helpers/studio_short_paths.py), after 3.6.0.36's on the same page."""
    r, got = _driver("paths")
    _ran(ctx, r, got)
    s = got.get("short") or {}
    ctx.check(f"the 3.6.0.39 scene ran to its end, got {s.get('error')!r}", "error" not in s and bool(s))
    ctx.check(f"the rig's session has a registry row whose folder is the project, got {s.get('cwd')!r} "
              f"{s.get('proj')!r}",
              bool(s.get("cwd")) and s.get("cwd") == s.get("proj"))
    return s


@test
def test_a_short_name_becomes_a_control_only_when_it_is_a_file(ctx: Ctx):
    """3.6.0.39 (the owner: "I want to click on files in the chat of halo harness and then it open a browser to where
    that file is"): a short name in a Feed row is plain text until a rest of the pointer finds it in the session's
    own folder; drawing and streaming ask nothing; a click shows it from that folder; a double click once; a drag
    nothing."""
    s = _short(ctx)
    cwd, name = s.get("cwd"), "out/report.md"
    ctx.check(f"drawn and grown over 50 stream frames (pointer away): no look, no reveal, no control, "
              f"got {s.get('drawn')}",
              s.get("drawn") == {"looks": [], "reveals": [], "controls": 0} and s.get("streamed_whole") is True)
    ctx.check(f"a short name not found yet is a plain span (no class, no role, no tab stop), "
              f"got {s.get('plain_html')!r}",
              s.get("plain_html") == "<span>gone.md</span>")
    ctx.check(f"a rest on a file that is there: one look with the session's folder, then a control, "
              f"got {s.get('rest_looks')} "
              f"{s.get('rest_control')} (reached: {s.get('rest_reached')})",
              s.get("rest_looks") == [[name, cwd]] and s.get("rest_control") is True)
    ctx.check(f"a rest on a name that is not there: one look, and it stays plain, got {s.get('gone_looks')} "
              f"{s.get('gone_plain')}",
              s.get("gone_looks") == [["gone.md", cwd]] and s.get("gone_plain") == [True, False])
    ctx.check(f"a click shows it with the session's folder as base and does not choose the row, got {s.get('click')} "
              f"{s.get('row_chosen')!r} (reached: {s.get('click_reached')})",
              s.get("click") == [[name, cwd]] and not s.get("row_chosen"))
    ctx.check(f"a double click opens one window, got {s.get('double')}", s.get("double") == [[name, cwd]])
    ctx.check(f"a drag over it opens nothing, got {s.get('drag')} (selected {s.get('drag_selected')!r})",
              s.get("drag") == [])
    ctx.check("the row's text is what was said, character for character, before and after",
              bool(s.get("said")) and s.get("text_before") == s.get("said") and s.get("text_after") == s.get("said"))


@test
def test_a_fenced_block_in_a_reply_carries_its_paths(ctx: Ctx):
    """3.6.0.39: the paths in a text reply's code block are controls too (they were plain there, unlike OUT, THINK and
    TALK); the block's code reads as written."""
    s = _short(ctx)
    fence = s.get("fence") or []
    full = fence[0] if fence else ""
    ctx.check(f"the block's full path and its short name (found already) are controls, got {fence}",
              len(fence) == 2 and full.endswith("report.md") and fence[1] == "out/report.md")
    ctx.check(f"the block's code is as written, got {s.get('fence_code')!r}",
              str(s.get("fence_code")).strip() == f"{full}\nout/report.md")
    ctx.check(f"a click on the block's full path shows it (no session folder needed), got {s.get('fence_click')}",
              s.get("fence_click") == [[full, None]])


@test
def test_the_prompt_panel_opens_files_too(ctx: Ctx):
    """3.6.0.39: the Prompt panel (the chat) carries the same controls: a reply's full path (a click once, a double
    click once, a drag nothing), its short name on a rest, a `!echo`'s output and its tool row's target."""
    s = _short(ctx)
    p = s.get("prompt") or {}
    cwd, name = s.get("cwd"), "out/report.md"
    full = (s.get("fence") or [""])[0]
    ctx.check(f"the Prompt panel's part ran to its end, got {p.get('error')!r} {p.get('row_html')!r} "
              f"{p.get('feed_paths')}", "error" not in p and bool(p))
    ctx.check(f"a reply's full path is a control; drawing it asked nothing, got {p.get('drawn')} "
              f"{p.get('drawn_asked')}",
              p.get("drawn") is True and p.get("drawn_asked") == [[], []])
    ctx.check(f"its short name is plain until a rest, got {p.get('short_plain')}",
              p.get("short_plain") == [True, False])
    ctx.check(f"a click on the full path shows it once, got {p.get('full_click')} (all: {p})",
              p.get("full_click") == [[full, None]])
    ctx.check(f"a double click once, got {p.get('full_double')}", p.get("full_double") == [[full, None]])
    ctx.check(f"a drag nothing, got {p.get('full_drag')}", p.get("full_drag") == [])
    ctx.check(f"a rest finds the short name in the session's folder, got {p.get('rest_looks')} {p.get('rest_control')}",
              p.get("rest_looks") == [[name, cwd]] and p.get("rest_control") is True)
    ctx.check(f"a click shows it from that folder, got {p.get('short_click')}", p.get("short_click") == [[name, cwd]])
    ctx.check("the reply's text is unchanged", p.get("text_same") is True)
    ctx.check(f"a slash command's output carries it, got {p.get('slash_control')} {p.get('slash_click')}",
              p.get("slash_control") is True and p.get("slash_click") == [[name, cwd]])
    ctx.check(f"the tool row (its target or its result) carries it, got {p.get('tool_control')} {p.get('tool_click')} "
              f"{p.get('tool_text')!r} (tool rows: {p.get('tools_seen')})",
              p.get("tool_control") is True and p.get("tool_click") == [[name, cwd]])


@test
def test_a_full_path_with_a_space_grows_on_a_rest_and_a_click_shows_it_whole(ctx: Ctx):
    """3.6.0.39, X8: an unquoted full path with a space (`<proj>/a folder/note one.txt`) is drawn up to its space and
    asks nothing while drawn or streamed; a rest asks ONE look and the control grows over the whole path; a click
    shows the whole path (the server decides); a double click once; a drag nothing; the row's text unchanged; a row
    clicked at once shows the whole path too."""
    r, got = _driver("paths")
    _ran(ctx, r, got)
    s = got.get("space") or {}
    ctx.check(f"the X8 scene ran to its end, got {s.get('error')!r}", "error" not in s and bool(s))
    note, head = s.get("note") or "?", s.get("head") or "?"
    d = s.get("drawn") or {}
    ctx.check(f"drawn and streamed (pointer away): no request reached the route, the control is the first word, "
              f"got {d}", d.get("looks") == [] and d.get("reveals") == [] and d.get("bodies") == []
              and d.get("controls") == [head] and s.get("streamed_whole") is True)
    looks = s.get("rest_looks") or []
    ctx.check(f"a rest: one look with the path and the rest of its line, nothing shown, got {looks} "
              f"{s.get('rest_reveals')} (reached: {s.get('rest_reached')})",
              len(looks) == 1 and looks[0][0] == head and str(looks[0][1]).startswith(note[len(head):])
              and s.get("rest_reveals") == [])
    ctx.check(f"... and the control grows over the whole path, got {s.get('grown')} {s.get('controls_grown')}",
              s.get("grown") is True and s.get("controls_grown") == [note])
    ctx.check(f"a second rest asks nothing, got {s.get('again_bodies')}", s.get("again_bodies") == [])
    cb = s.get("click_bodies") or []
    ctx.check(f"a click shows the whole path, one request with the path and the rest of its line, got {s.get('click')} "
              f"{cb} (reached: {s.get('click_reached')})",
              s.get("click") == [[note, None]] and len(cb) == 1 and sorted(cb[0]) == ["more", "path"]
              and cb[0].get("path") == head and not s.get("row_chosen"))
    ctx.check(f"a double click opens one window, got {s.get('double')}", s.get("double") == [[note, None]])
    ctx.check(f"a drag over it opens nothing, got {s.get('drag')} (selected {s.get('drag_selected')!r})",
              s.get("drag") == [])
    ctx.check("the row's text is what was said, character for character, drawn, grown and after",
              bool(s.get("said")) and s.get("text_before") == s.get("said") == s.get("text_grown")
              == s.get("text_after"))
    ctx.check(f"a row clicked at once (no rest): the whole path is shown and the control grows, got "
              f"{s.get('first_click')} {s.get('first_grown')} {len(s.get('first_looks') or [])} "
              f"(reached: {s.get('first_reached')})",
              s.get("first_click") == [[note, None]] and s.get("first_grown") is True
              and len(s.get("first_looks") or []) == 2 and s.get("text2") == s.get("said2"))


@test
def test_a_runs_node_is_marked_by_how_its_run_ended(ctx: Ctx):
    """3.6.0.40: a workflow run's node that ends while the Feed is open is marked by how its run ended
    (tests/helpers/studio_session_live.py runmark): its lane's tag and its STATE line say `ended` (□ in the calm
    --faint) for a run that ran to its end without a success, `stopped` (■, --faint) for a stopped run, `done`
    (✓, --ok) for a success and `failed` (✕, --bad) only for a run that failed. The node's row is `failed` for every
    end that is not a success (crew/runner_session.py), and 3.6.0.39 drew that row's mark: ✕ in --bad and a `failed`
    STATE line for a run that ran to its end and for a stopped run, beside their end words."""
    r, got = _driver("runmark")
    _ran(ctx, r, got)
    p, m = got.get("probe") or {}, got.get("marks") or {}
    ctx.check(f"the calm colour and the failed one read apart, got {p}",
              bool(p.get("--faint")) and p.get("--faint") != p.get("--bad"))
    want = {"run-ended": ["ended", "□", p.get("--faint"), "ended"],
            "run-stopped": ["stopped", "■", p.get("--faint"), "stopped"],
            "run-done": ["done", "✓", p.get("--ok"), "done"],
            "run-failed": ["failed", "✕", p.get("--bad"), "failed"]}
    for name, w in want.items():
        ctx.check(f"{name}: [its tag's state, glyph, glyph colour, its STATE line's state] is {w}, got {m.get(name)} "
                  f"(all: {m})", m.get(name) == w)


@test
def test_a_run_that_ended_while_another_section_showed_ends_the_feed_with_its_end_words(ctx: Ctx):
    """3.6.0.44: a workflow run's helpers start, and the run ends, while Agents shows; back on Session
    (tests/helpers/studio_session_live.py runaway) the Feed's last rows are the run's end words and, under them, the
    receipt's line that names a check's answer an assessment; each helper's SPAWN row stands before that helper's own
    first row and carries the helper's own start time. On 3.6.0.43 every helper that had started away landed as a SPAWN
    row stamped with the moment Session was shown again, AFTER the run's end line: in a real run on that tag the Feed
    ended with eleven spawn rows of one time and the run's end words were out of view; and no surface of a run from
    Run it said the assessment line.
    Two lines of one and the same time (a clock that ticks coarsely: Windows' under Python 3.12, where this test's
    first form failed with each SPAWN row under its helper's first line): the first helper's first line carries that
    helper's own start time to the last digit, and its SPAWN row still stands before it; a helper that was seen
    running before Session was left ends away at the run's own end time, and its line still stands before the run's
    end words."""
    r, got = _driver("runaway")
    _ran(ctx, r, got)
    rows, keys = got.get("rows") or [], got.get("keys") or {}
    run = keys.get("run")
    ctx.check(f"the Feed's last two rows are the run's end words, then its assessment line, got {rows[-2:]}",
              len(rows) >= 2 and rows[-2][:2] == [run, "state"] and rows[-2][3] == got.get("end")
              and rows[-1][:2] == [run, "state"] and rows[-1][3] == got.get("assessment"))
    at = {(r_[0], r_[1]): i for i, r_ in enumerate(rows)}  # the last row of each (key, kind)
    end_i = next((i for i, r_ in enumerate(rows) if r_[0] == run and r_[1] == "state"), -1)
    seen_i = next((i for i, r_ in enumerate(rows) if r_[0] == keys.get(got.get("seen")) and r_[1] == "output"
                   and got.get("seen_said") in r_[3]), -1)
    ctx.check(f"the helper that ended at the run's own end time says its last words BEFORE the run's end words (one "
              f"time, the run's end lines stay last), got its row {seen_i}, the end line {end_i} in {rows}",
              0 <= seen_i < end_i)
    times = []
    for name in ("away-coder", "away-reviewer", "away-tester"):
        k = keys.get(name)
        sp, tx = at.get((k, "spawn"), -1), at.get((k, "text"), -1)
        ctx.check(f"{name}: its SPAWN row stands before its own first row and before the run's end line, "
                  f"got spawn {sp}, text {tx}, end {end_i} in {rows}", 0 <= sp < tx < end_i)
        times.append(rows[sp][2] if sp >= 0 else None)
    ctx.check(f"each SPAWN row carries its helper's own start time (three starts a second apart: three times), "
              f"got {times}", None not in times and len(set(times)) == 3)
    ctx.check(f"no SPAWN row carries the run's end line's time or a later one (they started before it ended), got "
              f"{times} and the end line's {rows[end_i][2] if end_i >= 0 else None}",
              end_i >= 0 and all(t and t < rows[end_i][2] for t in times))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
