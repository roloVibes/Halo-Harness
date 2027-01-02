"""tests.test_chatgpt_cli -- Halo 3.6.0.51: `halo chatgpt signin | signout | status`, its registration beside
`halo copilot`, the doctor row (no network), the console setup's line naming it, and `halo models` listing the plan's
models. RUN ONLY AGAINST A STAND-IN (tests/helpers/mock_chatgpt.py): no real browser, scratch homes only.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.chatgpt_rig import ChatGPTRig
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()


def _cli(argv) -> "tuple[int, str, str]":
    from halo_harness.chatgpt_cli import cmd_chatgpt
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cmd_chatgpt(argv)
        except SystemExit as e:
            code = int(e.code or 0)
    return code, out.getvalue(), err.getvalue()


@test
def test_registered_like_copilot(ctx: Ctx):
    from halo_harness import cli_commands, completion_cli
    src = Path(cli_commands.__file__).read_text(encoding="utf-8")
    ctx.check("cli_commands names halo chatgpt", '"chatgpt", "halo_harness.chatgpt_cli:cmd_chatgpt"' in src)
    ctx.check("completion knows the word", "chatgpt" in Path(completion_cli.__file__).read_text(encoding="utf-8"))


@test
def test_status_signin_signout(ctx: Ctx):
    with ChatGPTRig() as r:
        code, out, _ = _cli(["status"])
        ctx.check(f"not signed in names the command, got {out!r}", code == 0 and "halo chatgpt signin" in out)
        from halo_harness.providers.chatgpt_doctor import row
        calls = len(r.mock.requests)
        ctx.check(f"the doctor row: not signed in, optional, got {row()!r}", "not signed in (optional)" in row())
        ctx.check("the doctor made no call", len(r.mock.requests) == calls)
        code, _o, err = _cli(["signin", "--device"])
        ctx.check(f"--device says no code flow is documented, got {err!r}", code == 2 and "documents no" in err)
        code, out, err = _cli(["signin"])
        ctx.check(f"signin exits 0, got {code} {err!r}", code == 0)
        ctx.check(f"it says what it does first, got {out!r}", out.startswith("Opens OpenAI's sign-in page in your browser."))
        code, out, _ = _cli(["status"])
        ctx.check(f"status lists the plan's models, got {out!r}", "signed in" in out and "chatgpt:gpt-standin-1" in out
                  and "gpt-standin-hidden" not in out)
        code, out, _ = _cli(["status", "--json"])
        facts = json.loads(out)
        secrets = list(r.mock.access) + list(r.mock.refresh)
        ctx.check("status --json has no token", facts["signed_in"] is True and not any(t in out for t in secrets))
        ctx.check(f"the doctor row: signed in, got {row()!r}", "signed in (chatgpt: models)" in row())
        from halo_harness.catalog_cli import cmd_models
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                cmd_models([])
            except SystemExit:
                pass
        ctx.check(f"halo models lists the plan's group, got {buf.getvalue()[-400:]!r}",
                  "OpenAI (ChatGPT plan) (chatgpt:)" in buf.getvalue() and "chatgpt:gpt-standin-2" in buf.getvalue())
        code, out, _ = _cli(["signout"])
        ctx.check(f"signout revokes, got {out!r}", code == 0 and "OpenAI revoked the sign-in" in out)
        code, out, _ = _cli(["status"])
        ctx.check("then not signed in", "not signed in" in out)


@test
def test_errors_are_one_line(ctx: Ctx):
    with ChatGPTRig() as r:
        r.mock.scenario["authorize"] = "deny"
        code, out, err = _cli(["signin"])
        ctx.check(f"a declined sign-in: exit 1, one line, got {err!r}", code == 1 and err.count("\n") == 1
                  and "without permission" in err)
        code, _o, err = _cli(["nope"])
        ctx.check("an unknown verb", code == 2 and "one of signin, signout, status" in err)


@test
def test_the_console_setup_names_it(ctx: Ctx):
    from io import StringIO
    from rich.console import Console
    from halo_harness import init_cli
    from halo_harness.studio import launch
    real = launch.existing_url
    try:
        launch.existing_url = lambda *_a, **_k: ""
        buf = StringIO()
        init_cli._studio_line(Console(file=buf, width=300), printed=False)
    finally:
        launch.existing_url = real
    ctx.check(f"the console setup names halo chatgpt signin, got {buf.getvalue()!r}",
              "halo chatgpt signin" in buf.getvalue() and "no API key" in buf.getvalue())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="chatgpt cli tests"))
