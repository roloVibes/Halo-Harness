"""tests.test_studio_session_steer -- Session's Live column, Halo 3.1.7.0 R1
"Session has what Fleet has, and the steer is always at hand" (the owner,
2026-10-20: "I want what fleet has with tool running too within the session
tab. More of insight and ability to jump in and steer"), in a real browser
(headless Chrome through the driver base, tests/helpers/studio_session_steer.py
`steer`; skipped without one). Over this harness's real session (a lead, an
implementer and a researcher mid-work behind the real Controller) plus three
extra agents and scripted feed frames (tests/helpers/studio_live_rig.py), with
Studio's command route to the session recorded:

0. 3.6.0.11 (the owner: "Keep it off as default, open it with the steer
   button, and add the ability to close it"): at load there is no Steer box
   and the foot takes no room; the header's Steer opens it on main with the
   keyboard in it; x closes it and the rows grow by its room; the text typed
   and not sent is there on the next open; Esc in the field closes it;
1. opened, with nothing pinned the Steer box sits at the column's foot addressed to
   main ("STEER main"), Pause and Stop beside it; a steer typed there lands as
   a YOU line at once and reaches main's command route (delivered);
2. a line's tag shows "steer" on hover and a map node shows its chip: the
   click pins that agent, the box talks to it and has the keyboard; the agent
   pick follows the pin, its "every agent" goes back to main;
3. the timeline strip: one lane per live agent of this session, 5 / 15 / 60
   min; a lane click pins it (the lane lit, the pick and the box follow);
4. the kind pick "tools" hides the text rows (your steer stays); every kind
   brings them back;
5. a finished agent's box is disabled with one line, Pause and Stop with it;
6. Stop asks first (the confirm names main; Cancel sends nothing); Pause
   reaches main's route;
7. in Fleet the node's chip opens the Agent panel's Steer box, focused.
Run: python -m tests.test_studio_session_steer
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
_RUN: dict = {}


def _driver() -> "tuple[subprocess.CompletedProcess, dict]":
    from tests.helpers.chrome_driver import driver_env, find_chrome
    if not find_chrome():
        raise SkipTest("no Chrome found (the Live column needs headless Chrome)")
    if not _RUN:
        r = subprocess.run([sys.executable, "-m", "tests.helpers.studio_session_steer", "steer"], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=500, env=driver_env(REPO), cwd=str(REPO))
        try:
            info = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            info = {}
        _RUN["r"], _RUN["info"] = r, info
    r, info = _RUN["r"], _RUN["info"]
    if info.get("skip"):
        raise SkipTest(info["skip"])
    return r, info


def _ran(ctx: Ctx, r, got) -> None:
    ctx.check(f"the driver ran, got {r.returncode} {got.get('failed')!r} {r.stderr[-600:]!r}", r.returncode == 0 and "failed" not in got)


@test
def test_the_steer_box_is_off_until_asked_for_and_x_or_esc_closes_it(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    a = got.get("at_load") or {}
    ctx.check(f"at load: no box, no data-steer, the foot takes no room, got {a}", a.get("box") is False and a.get("data_steer") is False and a.get("foot_h") == 0)
    # 3.6.0.36 (the owner: "steer button above the feed we do not need, a user can click steer in the feed"): rewritten
    # from "the header's Steer button" to the truth: no Steer in the head; a row's "steer ▸" opens the box
    ctx.check(f"no Steer button in the head, got {a}", a.get("head_steer") == 0)
    o = got.get("opened") or {}
    ctx.check(f"main's row's steer opens the box on main, the keyboard in it, got {o}",
              o.get("key") == got.get("main_key") and o.get("focused") is True and o.get("data_steer") == "true")
    ctx.check(f"the close button says what it does, got {got.get('close_words')}", got.get("close_words") == ["Close the steer box (Esc)", "Close the steer box (Esc)"])
    ctx.check(f"x closes it and the rows take its room, got {got.get('closed')!r}, grew {got.get('grew')} px",
              got.get("closed") == "closed" and (got.get("grew") or 0) >= 100)
    ctx.check(f"the text typed and not sent is there on the next open, got {got.get('draft_back')!r}", got.get("draft_back") == "DRAFT not sent yet")
    ctx.check(f"Esc in the field closes it, got {got.get('esc_closed')!r}", got.get("esc_closed") == "closed")


@test
def test_the_steer_box_is_there_with_nothing_pinned_and_talks_to_main(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    b = got.get("box_main") or {}
    ctx.check(f"nothing pinned: the box at the foot, addressed to main, it takes text, got {b}",
              b.get("key") == got.get("main_key") and b.get("main") is True and str(b.get("head")).lower() == "steer main" and b.get("enabled") is True and b.get("pinned") == "")
    ctx.check(f"Pause and Stop beside it, for main, got {b.get('pause')} {b.get('stop')}", b.get("pause") == ["Pause", True] and b.get("stop") == ["Stop", True])


@test
def test_a_steer_sent_from_the_column_echoes_as_you_and_reaches_main(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    ctx.check(f"a YOU line for main at once, got {got.get('you_line')} in {got.get('you_s')} s",
              got.get("you_line") == [got.get("main_key"), "YOU"] and float(got.get("you_s", 9)) < 2)
    s = got.get("steer_route") or {}
    ctx.check(f"it reached main's command route on this session and was delivered, got {s}",
              s.get("sid") == got.get("sid") and s.get("agent_id") == "main" and s.get("mode") == "nudge" and s.get("status") == 200 and s.get("delivered") in ("steer", "turn"))
    ctx.check("acknowledged and the box cleared", got.get("steer_ack") == "steered" and got.get("steer_cleared") is True)


@test
def test_steer_on_a_tags_hover_pins_it_and_focuses_the_box(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    ctx.check(f"hidden until the line is hovered, then shown, got {got.get('tag_hidden')!r} -> {got.get('tag_shown')!r}", got.get("tag_hidden") == "0" and got.get("tag_shown") == "1")
    t = got.get("tag_steer") or {}
    ctx.check(f"the click: the researcher pinned, the box to it, the keyboard in it, got {t}",
              t.get("pinned") == got.get("res_key") and t.get("key") == got.get("res_key") and str(t.get("head")).lower() == "steer researcher" and t.get("focused") is True)
    # 3.6.0.36: rewritten from "the agent pick follows the pin" (the pick went): the head's chip names the pin, its x
    # shows every agent again and the box goes back to main
    ctx.check(f"the chip names the pin; its x goes back to main, got {got.get('pick_after_tag')!r} {got.get('pick_cleared')}",
              str(got.get("pick_after_tag")).startswith("only researcher") and got.get("pick_cleared") == "main")


@test
def test_the_strip_has_a_lane_per_live_agent_and_a_lane_click_pins(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    lanes = got.get("lanes") or []
    ctx.check(f"one lane per live agent of this session, got {len(lanes)} for {len(got.get('live_nodes') or [])}",
              len(lanes) >= 6 and lanes == got.get("live_nodes") and got.get("spans") == ["5 min", "15 min", "60 min"])
    # 3.6.0.36: rewritten from "the pick follows" and "the agent pick's rows" (the pick went): the head's chip names it
    ctx.check(f"a lane click pins the tester: the lane lit, the chip and the box follow, got {got.get('lane_pinned')} {got.get('lane_lit')} {got.get('pick_after_lane')!r}",
              got.get("lane_pinned") == got.get("tester_key") and got.get("lane_lit") is True and str(got.get("pick_after_lane")).startswith("only tester")
              and got.get("box_after_lane") == got.get("tester_key"))


@test
def test_the_head_has_no_pick_and_every_kind_of_row_shows(ctx: Ctx):
    # 3.6.0.36 (the owner: "the drop down options above the live feed are not necessary"): rewritten from
    # test_the_kind_pick_hides_the_text_rows: the kind pick and the agent pick are gone, every kind of row shows
    r, got = _driver()
    _ran(ctx, r, got)
    before = got.get("kinds_before") or {}
    ctx.check(f"text rows and tool rows both show, got {before}", (before.get("text") or 0) >= 1 and (before.get("tool") or 0) >= 1)
    ctx.check(f"no drop-down in the head, got {got.get('head_selects')}", got.get("head_selects") == 0)


@test
def test_a_finished_agents_box_is_disabled_with_one_line(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    d = got.get("done_box") or {}
    ctx.check(f"the docs agent finished: its box disabled, one line saying so, Pause and Stop too, got {d}",
              d.get("enabled") is False and got.get("done_disabled") is True and "has finished" in str(d.get("placeholder")) and "\n" not in str(d.get("placeholder"))
              and d.get("pause") == ["Pause", False] and d.get("stop") == ["Stop", False])
    ctx.check(f"every agent again: main, enabled, got {got.get('back_to_main')}", (got.get("back_to_main") or {}).get("enabled") is True)


@test
def test_stop_asks_first_and_pause_reaches_mains_route(ctx: Ctx):
    r, got = _driver()
    _ran(ctx, r, got)
    ctx.check(f"Stop opens the confirm naming main, got {got.get('stop_dialog')!r}", "Stop main?" in str(got.get("stop_dialog")))
    ctx.check(f"Cancel closes it and sends nothing, got {got.get('stop_cancelled')} {got.get('stop_sent')}", got.get("stop_cancelled") == "closed" and got.get("stop_sent") == [])
    p = got.get("pause_route") or {}
    ctx.check(f"Pause reached main's command route, got {p} {got.get('pause_ack')!r}",
              p.get("sid") == got.get("sid") and p.get("agent_id") == "main" and p.get("status") == 200 and got.get("pause_ack") == "paused")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
