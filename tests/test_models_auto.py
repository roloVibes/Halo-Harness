"""tests.test_models_auto -- the `auto` pick (Halo 3.1.9.0 R2, "the Auto
lineup"), halo_harness/models_auto.py, on R1's seeded catalog
(tests/helpers/catalog_facts_seed.py) built into a best-at index:

1. a need and a band choose the model, and the reason is one line naming the
   deciding need and the price (an image in the task + low: the cheapest
   vision model; planning + mid: the best reasoning model within 3x the
   cheapest; review + high: the strongest; no needs: cheap and fast; tools;
   a video, and a video no model takes falling back to vision);
2. no candidate -> main's model, saying so; an empty index says so too;
3. a tie goes to main's own model, then (band low) to a local one;
4. the same index gives the same pick whatever its order;
5. the needs: attachments, kind words, a long input, the media fallback;
   `models.needs` is validated on a bio;
6. 3.6.0.42: a free OpenRouter model (a `:free` variant, or a price stated
   as zero) is never an auto pick in any band, and the reason says when one
   would have been; with only free OpenRouter models fitting, main's model
   runs it, saying so; other providers' free rows and local ones still
   count; a free OpenRouter model a person names runs as named.
Fixture caches only, no model call. Run: python -m tests.test_models_auto
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers import catalog_facts_seed as S  # noqa: E402

test, TESTS = new_registry()
_ROWS: dict = {}


def _index() -> dict:
    """The seeded catalog's best-at rows (built once for the module)."""
    if not _ROWS:
        from halo_harness.models_best_at import rebuild
        with S.home("models-auto-") as (_root, state):
            env = S.seed(state)
            _ROWS.update(rebuild(state, list(S.rows_by_ref(state, env).values()))["rows"])
    return _ROWS


def _pick(**kw):
    from halo_harness.models_auto import pick
    kw.setdefault("main_ref", "or:v/eyes")
    return pick(None, rows=kw.pop("rows", _index()), **kw)


@test
def test_each_need_and_band_picks_and_says_why(ctx: Ctx):
    p = _pick(task_text="describe shot.png", band="low", role="media media")
    ctx.check(f"an image in the task, band low: the cheapest vision model, got {p.line()!r}",
              p.line() == "auto: dbx:databricks-gemini-9-flash -- an image in the task, the cheapest vision model "
                          "($0.10/$0.40 per 1M)" and p.kinds == ["vision"] and not p.fallback)
    p = _pick(needs=["reasoning"], task_text="plan the migration", band="mid", role="planner planner planner")
    ctx.check(f"planning, band mid: the best reasoning model within 3x the cheapest, got {p.line()!r}",
              p.line() == "auto: dbx:databricks-gemini-x-pro -- planning needs reasoning, the best reasoning model "
                          "within 3x the cheapest ($1.00/$4.00 per 1M)")
    p = _pick(needs=["reasoning"], task_text="review the diff", band="high", role="reviewer reviewer reviewer")
    ctx.check(f"review, band high: the strongest reasoning model, got {p.line()!r}",
              p.ref == "ant:opus" and p.reason.startswith("review needs reasoning, the strongest reasoning model ($4.00/"))
    p = _pick(task_text="write the release notes", band="mid", role="writer custom writer")
    ctx.check(f"no needs: cheap and fast, got {p.line()!r}",
              p.line() == "auto: or:v/cheap -- no special needs, the best cheap, fast model within 3x the cheapest "
                          "($0.10/$0.40 per 1M); same score as dbx:databricks-gemini-9-flash: cheaper")  # 3.3.16.2: the tie says why
    p = _pick(needs=["tools"], task_text="fix the bug", band="low", role="coder coder coder")
    ctx.check(f"tools, band low: the cheapest model that states tool calls, got {p.line()!r}",
              p.ref == "or:v/cheap" and p.reason.startswith("the bio asks for tools, the cheapest tools model"))
    p = _pick(task_text="watch clip.mp4", band="low", role="media")
    ctx.check(f"a video in the task: the cheapest video model, got {p.line()!r}",
              p.ref == "or:v/ears" and p.reason.startswith("a video in the task, the cheapest video model"))
    no_video = {r: e for r, e in _index().items() if "video" not in ((e.get("facts") or {}).get("modalities_in") or [])}
    p = _pick(task_text="watch clip.mp4", band="low", role="media", rows=no_video)
    ctx.check(f"no model takes video: vision reads the Media tool's frames, got {p.line()!r}",
              p.kinds == ["vision"] and "no model takes video, so vision reads the Media tool's frames: the cheapest "
                                        "vision model" in p.reason)
    ctx.check(f"the alternatives are the next candidates, best first, got {p.alternatives}",
              len(p.alternatives) == 3 and p.ref not in p.alternatives)
    every = [_pick(task_text=t, band=b) for t in ("a.png", "b.pdf", "x") for b in ("low", "mid", "high")]
    ctx.check("every reason is one line", all("\n" not in x.reason and x.reason for x in every))


@test
def test_no_candidate_and_no_index_run_on_mains_model(ctx: Ctx):
    no_audio = {r: e for r, e in _index().items() if "audio" not in ((e.get("facts") or {}).get("modalities_in") or [])}
    p = _pick(task_text="transcribe talk.wav", rows=no_audio, main_ref="or:v/eyes")
    ctx.check(f"no audio model: main's model, saying so, got {p.line()!r}",
              p.fallback and p.ref == "or:v/eyes" and p.reason == "no model in the catalog has audio; using main's")
    p = _pick(task_text="x", rows={}, main_ref="or:v/eyes")
    ctx.check(f"an empty index: main's model, saying how to build one, got {p.line()!r}",
              p.fallback and p.ref == "or:v/eyes" and "`halo models analyze` builds it" in p.reason)
    tool_less = {"xp:xp-text-1": _index()["xp:xp-text-1"]}
    p = _pick(task_text="x", rows=tool_less, main_ref="or:v/eyes")
    ctx.check(f"a model that states no tool calls is never picked, got {p.line()!r}", p.fallback)


@test
def test_a_tie_goes_to_main_then_to_a_local_model(ctx: Ctx):
    p = _pick(needs=["reasoning"], task_text="review", band="high", role="reviewer", main_ref="ant:opus-5.5")
    ctx.check(f"band high, main among the strongest: main's own model, got {p.line()!r}",
              p.ref == "ant:opus-5.5" and p.reason.endswith("; a tie, so main's own model"))

    def row(price, local):
        return {"kinds": ["bulk"], "scores": {"bulk": 1.0}, "facts": {"price_in_per_m": price, "price_out_per_m": price,
                                                                      "tools": True, "local": local}}
    rows = {"hf:free-model": row(0.0, False), "ol:qwen3:8b": row(0.0, True), "or:v/one-cent": row(0.01, False)}
    p = _pick(task_text="x", band="low", rows=rows, main_ref="or:v/main")
    ctx.check(f"band low, two free models: the local one, got {p.line()!r}",
              p.ref == "ol:qwen3:8b" and p.reason.endswith("(free, local); a tie, so the local one"))
    p = _pick(task_text="x", band="low", rows=rows, main_ref="hf:free-model")
    ctx.check(f"band low: main's own model comes before the local one, got {p.line()!r}",
              p.ref == "hf:free-model" and p.reason.endswith("; a tie, so main's own model"))


@test
def test_fit_and_warm_state_weigh_in(ctx: Ctx):
    """3.3.7.0 R3 (models_auto_local.py): a local model that does not fit beside main is left out while another
    remains, a cold one weighs its swap, a warm one keeps its score; the Pick's local_note says which."""
    from halo_harness.models_auto import _choose, _candidates

    def row(score):
        return {"kinds": ["bulk"], "scores": {"bulk": score, "fast": score}, "facts": {"tools": True, "local": True,
                                                                                       "price_in_per_m": 0.0, "price_out_per_m": 0.0}}
    rows = {"ol:big@pc": row(0.9), "ol:warm@pc": row(0.7), "ol:cold@pc": row(0.8)}
    state = {"ol:big@pc": {"fits": False, "warm": False, "swap_s": 25.0},
             "ol:warm@pc": {"fits": True, "warm": True, "swap_s": None},
             "ol:cold@pc": {"fits": True, "warm": False, "swap_s": 50.0}}
    p = _pick(task_text="x", band="high", rows=rows, main_ref="ol:main@pc", local_state=state)
    ctx.check(f"the thrashing 27 B left out, the cold one weighs its 50 s swap (0.8 x 0.75), the warm one wins, "
              f"got {p.line()!r}", p.ref == "ol:warm@pc" and p.local_note == "already warm"
              and p.line().endswith("; already warm") and "skipped ol:big@pc: it does not fit beside main" in p.reason)
    state["ol:cold@pc"]["swap_s"] = 10.0
    p = _pick(task_text="x", band="high", rows=rows, main_ref="ol:main@pc", local_state=state)
    ctx.check(f"a 10 s swap weighs less (0.8 x 0.95 > 0.7), got {p.line()!r}", p.ref == "ol:cold@pc"
              and p.local_note == "fits beside main, ~10 s to load")
    only = {"ol:big@pc": row(0.9)}
    p = _pick(task_text="x", band="high", rows=only, main_ref="ol:main@pc", local_state=state)
    ctx.check(f"nothing else: the swap is the price, said, got {p.line()!r}", p.ref == "ol:big@pc"
              and p.local_note == "does not fit beside main: needs a swap, 25 s")
    cands = _candidates(rows, [], "ol:main@pc")
    best = _choose(cands, [], "high", "ol:main@pc", local_state=state)[0]
    ctx.check(f"_choose takes the map too, got {best.ref}", best.ref == "ol:cold@pc")


@test
def test_the_pick_is_deterministic_given_the_index(ctx: Ctx):
    rows = _index()
    reversed_rows = dict(reversed(list(rows.items())))
    for kw in ({"task_text": "a.png", "band": "low"}, {"needs": ["reasoning"], "band": "mid", "role": "planner"},
               {"needs": ["long-context"], "band": "high"}, {"task_text": "x", "band": "mid"}):
        a, b, c = _pick(**kw), _pick(**kw), _pick(rows=reversed_rows, **kw)
        ctx.check(f"{kw}: the same pick every time and in any order, got {a.ref} / {b.ref} / {c.ref}",
                  (a.ref, a.reason, a.alternatives) == (b.ref, b.reason, b.alternatives) == (c.ref, c.reason, c.alternatives))


@test
def test_needs_from_the_task_the_kind_and_the_bio(ctx: Ctx):
    from halo_harness.agents_yaml import validate_agent_bio
    from halo_harness.models_auto import LONG_INPUT_CHARS, derive_needs, is_auto
    ctx.check("an attached image asks for vision", derive_needs((), "", [{"type": "image"}]) == [("vision", "an image attached")])
    ctx.check("an attached PDF path asks for pdf", derive_needs((), "", ["C:/docs/spec.PDF"]) == [("pdf", "a PDF attached")])
    ctx.check("audio and video paths in the text", [n for n, _w in derive_needs((), "a.mp3 then b.mkv")] == ["audio", "video"])
    ctx.check("a word that only looks like an extension is not one", derive_needs((), "remove the .move file") == [])
    ctx.check("the kind words: judge asks for reasoning", derive_needs((), "", (), "judge") == [("reasoning", "judging needs reasoning")])
    ctx.check("a long input asks for long-context", derive_needs((), "x" * (LONG_INPUT_CHARS + 1)) == [("long-context", "a long input")])
    ctx.check("a media agent naming no modality asks for vision", derive_needs((), "look at it", (), "media")[0][0] == "vision")
    ctx.check("the bio's needs, in NEEDS order", [n for n, _w in derive_needs(["tools", "reasoning"])] == ["reasoning", "tools"])
    ctx.check("`auto` is the literal, any case", is_auto("auto") and is_auto(" AUTO ") and not is_auto("default"))
    ok = validate_agent_bio({"models": {"preference": "auto", "needs": ["vision", "tools"]}})
    bad = validate_agent_bio({"models": {"preference": "auto", "needs": ["telepathy"]}})
    ctx.check(f"models.needs is validated, got {ok} / {bad}", ok == [] and bad and "models.needs" in bad[0])


# 3.6.0.42 (the stable gate on 3.6.0.41: every run's tester got `or:z-ai/glm-5.3:free`, and OpenRouter answered
# HTTP 429 to every call of it): free OpenRouter models are left out of auto and measured picks.
LEFT = "; free OpenRouter models are left out (OpenRouter limits how often they answer)"


def _row(pin, pout, score, *, local=False, ins=("text",)) -> dict:
    """A best-at row that calls tools and answers in text; `score` is every kind's (no needs: bulk and fast)."""
    return {"kinds": ["bulk"], "scores": {k: score for k in ("bulk", "fast", "visual", "video", "code")},
            "facts": {"price_in_per_m": pin, "price_out_per_m": pout, "tools": True, "local": local,
                      "modalities_in": list(ins), "modalities_out": ["text"]}}


FREE_BEST = {
    "or:z-ai/glm-9:free": _row(0.0, 0.0, 1.0),   # a `:free` variant: the best score at the lowest price
    "or:openrouter/free": _row(0.0, 0.0, 0.99),  # OpenRouter's free router: price 0, no `:free` suffix
    "or:v/cheap": _row(0.02, 0.04, 0.9),
    "or:v/strong": _row(2.0, 8.0, 0.95),
}
FREE_REFS = ("or:z-ai/glm-9:free", "or:openrouter/free")


@test
def test_a_free_openrouter_model_is_never_the_pick_in_any_band(ctx: Ctx):
    for band, want in (("low", "or:v/cheap"), ("mid", "or:v/cheap"), ("high", "or:v/strong")):
        p = _pick(task_text="x", band=band, rows=FREE_BEST, main_ref="or:v/main")
        ctx.check(f"band {band}: the free OpenRouter models score best, a paid one ({want}) runs it and the reason "
                  f"says they are left out, got {p.line()!r} {p.alternatives}",
                  p.ref == want and not p.fallback and p.reason.endswith(LEFT)
                  and not set(FREE_REFS) & set(p.alternatives))
    p = _pick(task_text="x", band="mid", rows=FREE_BEST, main_ref="or:z-ai/glm-9:free")
    ctx.check(f"main on a free OpenRouter model: that model is no candidate either, got {p.line()!r}",
              p.ref == "or:v/cheap" and p.reason.endswith(LEFT))
    local = {**FREE_BEST, "ol:qwen3:8b": _row(0.0, 0.0, 0.5, local=True)}
    p = _pick(task_text="x", band="low", rows=local, main_ref="or:v/main")
    ctx.check(f"band low with a local model: the local one (the cheapest), and nothing said of the free ones, which "
              f"would not have won it either, got {p.line()!r}",
              p.ref == "ol:qwen3:8b" and p.reason == "no special needs, the cheapest model (free, local)")
    for band, want in (("mid", "or:v/cheap"), ("high", "or:v/strong")):
        p = _pick(task_text="x", band=band, rows=local, main_ref="or:v/main")
        ctx.check(f"band {band} with a local model: {want}, got {p.line()!r}",
                  p.ref == want and p.reason.endswith(LEFT))
    tools = {**FREE_BEST, "or:v/strong": _row(0.03, 0.1, 0.95)}
    p = _pick(needs=["tools"], task_text="fix the bug", band="mid", rows=tools, role="coder", main_ref="or:v/main")
    ctx.check(f"tools, band mid: the best paid tools model within 3x the cheapest, got {p.line()!r}",
              p.ref == "or:v/strong" and p.reason.endswith(LEFT)
              and p.reason.startswith("the bio asks for tools, the best tools model within 3x the cheapest"))
    weak = {"or:v/weak:free": _row(0.0, 0.0, 0.3), "or:v/strong": FREE_BEST["or:v/strong"]}
    p = _pick(task_text="x", band="high", rows=weak, main_ref="or:v/main")
    ctx.check(f"a free OpenRouter model that would not have won: nothing said of it, got {p.line()!r}",
              p.ref == "or:v/strong" and p.reason == "no special needs, the best cheap, fast model ($2.00/$8.00 per 1M)")


@test
def test_a_free_suffix_or_a_zero_price_is_free_and_other_free_rows_still_count(ctx: Ctx):
    from halo_harness.models_auto import _candidates, is_free_openrouter
    zero = {"price_in_per_m": 0.0, "price_out_per_m": 0.0, "local": False}
    ctx.check("a `:free` ref with no price facts is free", is_free_openrouter("or:v/mystery:free", {"tools": True}))
    ctx.check("a `:free` ref is free whatever price its facts state",
              is_free_openrouter("or:v/odd:free", {"price_in_per_m": 0.5, "price_out_per_m": 1.0}))
    ctx.check("OpenRouter's free router (price 0, no suffix) is free", is_free_openrouter("or:openrouter/free", zero))
    ctx.check("a variable price (OpenRouter's -1) is no price, not free", not is_free_openrouter(
        "or:openrouter/auto", {"price_in_per_m": -1000000.0, "price_out_per_m": -1000000.0}))
    ctx.check("free in but paid out is not free",
              not is_free_openrouter("or:v/half", {"price_in_per_m": 0.0, "price_out_per_m": 0.4}))
    ctx.check("another provider's free row and a local one are not free OpenRouter rows",
              not is_free_openrouter("hf:free-model", zero) and not is_free_openrouter("xp:space-bunny-alpha", zero)
              and not is_free_openrouter("ol:qwen3:8b", {**zero, "local": True}))
    rows = {"or:v/mystery:free": {"kinds": ["bulk"], "scores": {"bulk": 1.0, "fast": 1.0},
                                  "facts": {"tools": True, "modalities_out": ["text"]}},
            "or:openrouter/free": _row(0.0, 0.0, 0.99), "hf:free-model": _row(0.0, 0.0, 0.3),
            "ol:qwen3:8b": _row(0.0, 0.0, 0.2, local=True), "or:openrouter/auto": _row(-1000000.0, -1000000.0, 0.4),
            "or:v/paid": _row(0.1, 0.4, 0.5)}
    left: list = []
    kept = [c.ref for c in _candidates(rows, [], "or:v/main", left)]
    ctx.check(f"the candidates keep the free hf: row, the local ol: row, the variable-price router and the paid one; "
              f"the two free OpenRouter rows are left out, got {kept} / {[c.ref for c in left]}",
              kept == ["hf:free-model", "ol:qwen3:8b", "or:openrouter/auto", "or:v/paid"]
              and [c.ref for c in left] == ["or:openrouter/free", "or:v/mystery:free"])
    ctx.check("without a list to fill, the same candidates",
              [c.ref for c in _candidates(rows, [], "or:v/main")] == kept)
    two = {k: rows[k] for k in ("or:v/mystery:free", "or:v/paid")}
    p = _pick(task_text="x", band="high", rows=two, main_ref="or:v/main")
    ctx.check(f"a `:free` row with no price facts is never the pick, got {p.line()!r}",
              p.ref == "or:v/paid" and p.reason.endswith(LEFT))


@test
def test_only_free_openrouter_models_fit_so_mains_model_runs_it_saying_so(ctx: Ctx):
    eyes = {"or:v/eyes:free": _row(0.0, 0.0, 0.9, ins=("text", "image")), "or:v/plain": _row(0.1, 0.4, 0.5)}
    p = _pick(task_text="describe shot.png", band="low", rows=eyes, main_ref="or:v/main")
    ctx.check(f"only a free OpenRouter model sees: main's model, saying so (not 'no model in the catalog has'), "
              f"got {p.line()!r}", p.fallback and p.ref == "or:v/main" and p.reason == (
                  "only free OpenRouter models have vision, and they are left out (OpenRouter limits how often they "
                  "answer); using main's"))
    only = {k: FREE_BEST[k] for k in FREE_REFS}
    p = _pick(task_text="x", rows=only, main_ref="or:z-ai/glm-9:free")
    ctx.check(f"no needs, only free OpenRouter models: main's model runs it, even a free one you chose, "
              f"got {p.line()!r}", p.fallback and p.ref == "or:z-ai/glm-9:free" and p.reason == (
                  "only free OpenRouter models could run it, and they are left out (OpenRouter limits how often they "
                  "answer); using main's"))
    video = {"or:v/ears:free": _row(0.0, 0.0, 0.9, ins=("text", "image", "video")),
             "or:v/eyes": _row(0.3, 1.2, 0.6, ins=("text", "image"))}
    p = _pick(task_text="watch clip.mp4", band="low", role="media", rows=video, main_ref="or:v/main")
    ctx.check(f"only a free OpenRouter model takes video: vision reads the frames, and the reason says why, "
              f"got {p.line()!r}", p.ref == "or:v/eyes" and p.kinds == ["vision"] and (
                  "a video in the task, only free OpenRouter models take video, and they are left out, so vision reads "
                  "the Media tool's frames: the cheapest vision model ($0.30/$1.20 per 1M)") in p.reason)


@test
def test_a_free_openrouter_model_a_person_names_still_runs(ctx: Ctx):
    """Only auto and measured picks leave free OpenRouter models out: a model named by the call, a `--role` override,
    the agent file or the model table runs as named (config/agents_md.resolve_agent_model, where a spawn's model is
    resolved), and only `auto` asks the pick."""
    from halo_harness.config.agents_md import resolve_agent_model

    class _Main:
        raw = "or:v/main"
    named, asked = "or:x/y:free", []

    def auto_pick():
        asked.append("asked")
        return "or:v/paid"
    with S.home("models-auto-named-") as (_root, state):
        os.environ["OPENROUTER_API_KEY"] = "sk-or-example"  # a stand-in: nothing is sent
        for where, kw in (("the call's own model", {"invocation_model": named}),
                          ("a --role override", {"role_name": "tester", "cli_role_overrides": {"tester": named},
                                                 "role_table": {"tester": "auto"}}),
                          ("the agent file's model:", {"frontmatter_model": named, "role_name": "tester",
                                                       "role_table": {"tester": "auto"}}),
                          ("the model table", {"role_name": "tester", "role_table": {"tester": named}})):
            ref, _profile = resolve_agent_model(parent_ref=_Main(), parent_profile=object(), state_dir=state,
                                                routes={}, auto_pick=auto_pick, **kw)
            ctx.check(f"{where}: runs on {named} as named, got {getattr(ref, 'raw', ref)!r}",
                      getattr(ref, "raw", None) == named)
        ctx.check(f"the pick was never asked, got {asked}", asked == [])
        ref, _profile = resolve_agent_model(role_name="tester", role_table={"tester": "auto"}, parent_ref=_Main(),
                                            parent_profile=object(), state_dir=state, routes={}, auto_pick=auto_pick)
        ctx.check(f"`auto` asks the pick, got {asked} {getattr(ref, 'raw', ref)!r}",
                  asked == ["asked"] and getattr(ref, "raw", None) == "or:v/paid")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
