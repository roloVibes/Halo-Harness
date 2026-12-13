"""tests.test_studio_steward_chat -- Halo 3.3.7.0 R5, Local -> Steward's chat box in headless Chrome through
tests/helpers/studio_steward_chat.py (skipped without one), over tests/helpers/chat_rig.ChatHome: a fake model on
127.0.0.1:0 answering fixed JSON (a card read, then an answer); no provider request, no real model:

1. the chat names the steward's model; one question typed and asked;
2. the question, the tool line and the answer show, the answer with its cost chip ("local, N s");
3. the model picker lists the roster's candidates (the host's catalog), the smallest first;
4. 3.6.0.38 (P6): the picker in three groups, Make Steward says what it writes and writes it, CLOUD closed at first
   draw, a host that gave no models named (a second and a third host reach Studio through the views' readers only).
Run: python -m tests.test_studio_steward_chat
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


def _got(ctx: Ctx) -> dict:
    info = driver_got(ctx, "tests.helpers.studio_steward_chat", why="the chat checks need headless Chrome",
                      cache=_RUN, timeout=480)
    return info


@test
def test_one_question_one_answer(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"the steward's model is named, got {got.get('model')!r}", "ol:steward-mock:1b@loop" in str(got.get("model")))
    ctx.check(f"the question shows, got {got.get('q')}", got.get("q") == ["what holds the card on loop?"])
    ctx.check(f"the tool line, got {got.get('tools')}", any(str(t).startswith("[card]") for t in got.get("tools") or []))
    ctx.check(f"the answer, got {got.get('answer')!r}", str(got.get("answer")).startswith("The card on loop is 24 GB"))
    ctx.check(f"two calls to the fake, got {got.get('calls')}", got.get("calls") == 2)


@test
def test_the_cost_chip_and_the_picker(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"the cost chip, got {got.get('cost')!r}", str(got.get("cost")).startswith("local, ")
              and str(got.get("cost")).endswith(" s"))
    ctx.check(f"the picker's co-residing group lists the roster's candidates of the session's host, the small one "
              f"first, got {got.get('candidates')}", (got.get("candidates") or [None])[0] == "ol:qwen3.5:9b@loop")


@test
def test_the_models_three_groups_and_make_steward(ctx: Ctx):
    """3.6.0.38 (P6): DEDICATED HOST, LOCAL, CO-RESIDING, CLOUD in that order; the dedicated row says what its press
    writes, and the press writes exactly that (ollama.steward.model and models.think off for its thinking model); the
    CLOUD block is closed at first draw; the host that gave no models is named under its group."""
    got = _got(ctx)
    ref = "ol:think-model:4b@gpu-box"
    ctx.check(f"the three headings in order, got {got.get('heads')}",
              got.get("heads") == ["DEDICATED HOST", "LOCAL, CO-RESIDING", "CLOUD"])
    ctx.check(f"gpu-box's row sits under DEDICATED HOST, got {got.get('row_group')!r}", got.get("row_group") == "dedicated")
    ctx.check(f"the CLOUD block is closed at first draw, got {got.get('cloud_open')!r}", got.get("cloud_open") is False)
    ctx.check(f"spare-box is named, got {got.get('not_read')}",
              ["dedicated", "'spare-box': no models read"] in (got.get("not_read") or []))
    says = f"Make Steward writes ollama.steward.model = {ref} and models.think[{ref}] = off: thinking off"
    ctx.check(f"the line under the button says what the press writes, got {got.get('says')!r}", got.get("says") == says)
    ctx.check(f"the answer says what was written, got {got.get('made')!r}",
              str(got.get("made")).startswith("wrote " + says[len("Make Steward writes "):] + " (config.json)"))
    ctx.check(f"config holds exactly that, got {got.get('config')}", got.get("config") == {"model": ref, "think": "off"})


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
