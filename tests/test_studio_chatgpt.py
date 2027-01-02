"""tests.test_studio_chatgpt -- the "Sign in with ChatGPT" card of Setup -> Providers in the page (Halo 3.6.0.51).
Headless Chrome through tests/helpers/studio_chatgpt.py (skipped without one) over a scratch home, the stand-in in place
of OpenAI, the browser a stub. RUN ONLY AGAINST A STAND-IN: no pop-up and no call on load, the card right after the
OpenAI API card with its one line; Sign in shows waiting and a Cancel that ends it; Sign in then signed in; Sign out.

Run: python -m tests.test_studio_chatgpt
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.driver_got import got as driver_got  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_RUN: dict = {}
BEFORE = "Opens OpenAI's sign-in page in your browser. Uses your ChatGPT plan, no API key."


def _got(ctx: Ctx) -> dict:
    return driver_got(ctx, "tests.helpers.studio_chatgpt", why="the ChatGPT card needs headless Chrome", cache=_RUN,
                      timeout=300, tail=600)


@test
def test_the_card_on_load(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"nothing pops up on load, got {got.get('popups')}", got.get("popups") == [False, False, 0])
    ctx.check(f"no call to OpenAI's stand-in and no page opened on load, got {got.get('calls0')}/{got.get('opened0')}",
              got.get("calls0") == 0 and got.get("opened0") == 0)
    ctx.check(f"right after the OpenAI API card, got {got.get('after')!r}", got.get("after") == "openai")
    ctx.check(f"not signed in, got {got.get('status0')!r}", "not signed in" in str(got.get("status0")) and got.get("mark0") == "-")
    ctx.check(f"the one line before anything opens, got {got.get('before')!r}", got.get("before") == BEFORE)


@test
def test_waiting_and_cancel(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"waiting says where to finish, got {got.get('waiting_line')!r}",
              str(got.get("waiting_line")).startswith("Finish in the browser tab that opened"))
    ctx.check(f"Cancel ends it, got {got.get('cancel_line')!r}", "cancelled" in str(got.get("cancel_line")))
    ctx.check("its listener closed", got.get("listener_closed") is True)


@test
def test_sign_in_then_out(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"signed in, got {got.get('signed_mark')!r} {got.get('status1')!r}", got.get("signed_mark") == "signed in"
              and "chatgpt:gpt-standin-1" in str(got.get("status1")))
    ctx.check("the refresh token is in the env file and never in the page",
              got.get("env_has_refresh") is True and got.get("token_in_page") is False)
    ctx.check(f"Sign out: not signed in, revoked, got {got.get('status2')!r} {got.get('lines2')!r}",
              "not signed in" in str(got.get("status2")) and "OpenAI revoked the sign-in" in str(got.get("lines2")))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
