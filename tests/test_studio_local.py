"""tests.test_studio_local -- Halo 3.3.5.0 R1 "the Local tab": Studio's Local section in headless Chrome through
tests/helpers/studio_local.py (skipped without one), over a scratch home with tests/helpers/local_seed.py's fixture
(the Ollama panel's hosts, ledger, cards and catalogs, and `box`, a fake Ollama on 127.0.0.1:0); the sampler reads
the fixture's nvidia-smi and /proc answers; no provider request, no model call:

1. Alt+9 opens Local with nothing open over it, on Resources (Alt+0 until 3.3.13.0 R2);
2. the eight pages in the rail's order (3.3.6.0 R3: Logs), each titled; none framed (3.3.7.0 R5 built Steward: its chat is
   tests/test_studio_steward_chat.py); Steward shows the job's status and the last note; each page names its ideas;
3. Resources: a strip per sampled host, moving on `resources` frames; every number titled with its source;
4. the traffic view's rows match the fixture ledger, its sparklines per host; a line written now arrives at the foot;
5. Hosts: the cards' numbers (pc's 90% VRAM, who calls it, why it has no control from here); Load and Unload on box
   reach the fake (a generate, then keep_alive 0); Make it fit writes the plan's profile change and Undo takes it back;
6. Models: every row with the card's chips and the fit meter; the intent filter's order (embed: the embedding model;
   code: the coder first) and its why line; the coder-lane button only where it applies, and it points roles.coder.
Run: python -m tests.test_studio_local
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.driver_got import got as driver_got  # noqa: E402

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
_RUN: dict = {}
PAGES = ["resources", "hosts", "models", "library", "huggingface", "logs", "benchmarks", "steward", "pool",
         "voice"]  # 3.3.6.0 R3: Logs; 3.3.8.0 R1: Pool; 3.3.9.0 R3: Voice


def _got(ctx: Ctx) -> dict:
    info = driver_got(ctx, "tests.helpers.studio_local", why="the Local tab checks need headless Chrome", cache=_RUN,
                      timeout=480)
    return info


@test
def test_alt9_and_the_seven_pages(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"Alt+3 (3.3.16.0 R2) opens Local with nothing over it, on Resources, got {got.get('alt9')} {got.get('alt9_open')} {got.get('alt9_page')}",
              got.get("alt9") == "Local" and got.get("alt9_open") == [0, 0] and got.get("alt9_page") == "resources")
    ctx.check(f"the rail's ten pages in order, got {got.get('rail')}", got.get("rail") == PAGES)
    titles = got.get("titles") or {}
    ctx.check(f"each page titled, got {titles}", [titles.get(p) for p in PAGES] ==
              ["Resources", "Hosts", "Models", "Library", "Hugging Face", "Logs", "Benchmarks", "Steward", "Pool",
               "Voice"])
    framed = got.get("framed") or {}
    ctx.check(f"no page is framed any more (Library is built, 3.3.5.0 R2; Hugging Face, R5; Benchmarks, 3.3.6.0 R5; "
              f"Steward, 3.3.7.0 R5), got {framed}", sorted(framed) == [])
    ctx.check(f"Steward: the job's status line and the last note, got {str(got.get('steward_status'))[:80]!r}",
              "steward job" in str(got.get("steward_status")) and str(got.get("steward_note") or "").startswith("The 27B spills"))
    ctx.check(f"each page names its ideas, got {got.get('ideas')!r}", str(got.get("ideas") or "").startswith("ideas here: "))


@test
def test_the_resources_strip_moves_and_says_where_each_number_came_from(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"a strip per sampled host, got {got.get('strips')}", got.get("strips") == ["box", "pc"])
    t0, t1 = (got.get("moved") or [0, 0])[:2]
    ctx.check(f"it moves on resources frames, got {got.get('moved')}", t1 > t0 > 0)
    ctx.check(f"the VRAM bar's figure and its holder (/api/ps: the driver names no bytes), got {got.get('vram')!r} {got.get('holder')!r}",
              str(got.get("vram") or "").startswith("VRAM ") and "of 24.0 GiB" in str(got.get("vram")) and got.get("holder") == "held by qwen3.8:27b")
    titles = dict(got.get("res_titles") or [])
    ctx.check(f"every number titled with its source, got {titles}",
              all(k in titles for k in ("local-res-vram", "local-res-holder", "local-res-gpu", "local-res-ram", "local-res-cpu", "local-res-temp"))
              and "nvidia-smi" in titles["local-res-gpu"] and "/proc/meminfo" in titles["local-res-ram"] and "/api/ps" in titles["local-res-holder"])
    ctx.check(f"the GPU sparkline draws the last minute, got {got.get('spark')}", (got.get("spark") or 0) >= 2)


@test
def test_the_traffic_view_follows_the_ledger(ctx: Ctx):
    got = _got(ctx)
    rows = got.get("trows") or []
    hosts = sorted({h for h, _m, _s in rows})
    ctx.check(f"the fixture ledger's 13 calls of the last 15 minutes, got {len(rows)} on {hosts}", len(rows) == 13
              and hosts == ["box", "llama-box", "pc"])
    states = sorted(s for _h, _m, s in rows if s != "ok")
    ctx.check(f"the trim, the cuts and the 500 marked, got {states}", states == ["500", "cut", "cut", "trimmed"])
    ctx.check(f"a sparkline per host, got {got.get('sparks')}", sorted(map(tuple, got.get("sparks") or [])) == [("box", 3), ("llama-box", 3), ("pc", 7)])
    ctx.check(f"a line written now arrives at the foot as a traffic frame, got {got.get('live_row')!r}", got.get("live_row") == "box")
    ctx.check("Follow keeps the newest row in view", got.get("follow_at_foot") is True)


@test
def test_the_hosts_page_and_its_controls(ctx: Ctx):
    got = _got(ctx)
    # 3.6.0.0 R8: a configured Ollama on another machine is controlled from here through Ollama's own API
    ctx.check(f"every host as a card, the controls where they apply, got {got.get('cards')}", (got.get("cards") or [])[:4] ==
              [["pc", "configured", "yes"], ["sagan", "configured", "yes"], ["box", "configured", "yes"], ["llama-box", "local server", "no"]])
    ctx.check(f"pc's numbers: 90% VRAM, who calls it, got {got.get('pc_vram')!r} {got.get('pc_users')!r}",
              got.get("pc_vram") == "90% VRAM" and got.get("pc_users") == "who calls it: this machine 12")
    ctx.check(f"pc: Load / Unload / Measure through Ollama's API, said on the card, got {got.get('pc_why')!r}",
              "through Ollama's own API" in str(got.get("pc_why")))
    # 3.6.0.38 P7: the button reads Load (Warm was misread as Warn); the warm / cold words elsewhere stay
    ctx.check(f"an installed model's button reads Load and the keep-alive pick names Load, got "
              f"{got.get('load_label')!r} {got.get('keep_label')!r}",
              got.get("load_label") == "Load" and "keep-alive for Load" in str(got.get("keep_label")))
    ctx.check(f"what each action does and costs, in plain words before it runs, got {got.get('pc_words')!r}",
              all(w in str(got.get("pc_words")) for w in ("Load: loads", "Unload: takes", "Measure: loads")))
    ctx.check(f"a Refresh on each configured Ollama card, got {got.get('refresh')}", got.get("refresh") == ["pc", "sagan", "box"])
    ctx.check(f"Measure beside Load on box's installed rows, got {got.get('measure_title')!r}",
              "halo local measure" in str(got.get("measure_title")))
    ctx.check(f"Load reached the fake (a generate), Unload sent keep_alive 0, got {got.get('loaded')} {got.get('unloaded')!r}",
              got.get("loaded") == ["qwen3.5:9b"] and got.get("unloaded") == 0)
    prof = got.get("fit_profiles") or {}
    ctx.check(f"Make it fit: the plan's chosen option as a steward profile, got {prof}",
              list(prof) == ["pc|qwen3-coder:30b"] and prof["pc|qwen3-coder:30b"].get("keep_alive") == "0"
              and prof["pc|qwen3-coder:30b"].get("by") == "steward")
    ctx.check(f"Undo takes it back, got {got.get('after_undo')}", got.get("after_undo") == {})


@test
def test_the_models_page_and_the_intent_filter(ctx: Ctx):
    got = _got(ctx)
    rows = got.get("mrows") or []
    ctx.check(f"every installed model per host, each with its chips and its meter, got {rows}", len(rows) == 6
              and all(chips and meter for *_x, chips, meter in rows) and [r[1] for r in rows if r[0] == "box"] ==
              ["qwen3.5:9b", "qwen3-coder:30b", "nomic-embed-text"])
    ctx.check(f"embed: the embedding model only, got {got.get('embed')}", got.get("embed") == ["nomic-embed-text"])
    ctx.check(f"code: the coder first on box, got {got.get('code_box')}", got.get("code_box") == ["qwen3-coder:30b", "qwen3.5:9b"])
    ctx.check(f"and one line says why this order, got {got.get('why')!r}", str(got.get("why") or "").startswith("why this order: coding models first"))
    lanes = got.get("lane_buttons") or []
    ctx.check(f"the coder lane offered where the model cannot orchestrate but can code (not the embedding model), got {lanes}",
              "qwen3-coder:30b" in lanes and "nomic-embed-text" not in lanes)
    ctx.check(f"the button points roles.coder and moves main, got {got.get('lane_said')!r} {got.get('lane_config')}",
              str(got.get("lane_said")).startswith("roles.coder = ol:qwen3-coder:30b@box")
              and got.get("lane_config") == ["ol:qwen3-coder:30b@box", "ol:qwen3.5:9b@box"])
    ctx.check(f"a new session runs a plain map, its coder on the model and main on the orchestrator, got {got.get('lane_runs')}",
              got.get("lane_runs") == ["auto", "ol:qwen3-coder:30b@box", "ol:qwen3.5:9b@box"])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
