"""tests.test_security_round8c4 -- 3.6.0.48, the second fixer of tree C: the edges of the four ways the breaker found.

  1. the cut: what follows a closer is cut again, and ordinary text after a closer is kept as it stands
  2. `halo mcp list`: a secret-named variable's value in a remote url's path reads `<redacted>`; a url with no such
     value is shown as before
  3. alert 48: an unreadable Ollama url keeps no userinfo when its password holds `/`, `?` or `#`, and two such
     hosts on different addresses keep different names
  4. the server log's tail masks the configured values given to it (`known=`), and only those
Run: python -m tests.test_security_round8c4
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-r8c4-home-"))

PW = "abc12345" + "XYZ"
SVC = "svc" + "Value" + "x" * 5


@test
def test_after_a_closer_ordinary_text_stays_and_addresses_are_cut(ctx: Ctx):
    from halo_harness.mcp.errtext import scrub_error_text
    plain = "failed for url 'https://a.example/x', retrying (attempt 2)"
    ctx.check("ordinary text after a closer is kept", scrub_error_text(plain) == plain)
    out = scrub_error_text(f"see ('https://a.example/x') and \"https://b.example/y\",https://u:{PW}@c.example/z")
    ctx.check(f"each address cut, got {out.replace(PW, '<PW>')!r}", PW not in out and "c.example/z" in out)


@test
def test_a_url_without_a_secret_value_is_shown_as_before(ctx: Ctx):
    from halo_harness.mcp_cli import format_mcp_list_line
    env = {"MY_SVC_TOKEN": SVC, "OTHER_NAME": "plainpathpart"}
    line = format_mcp_list_line({"name": "r", "type": "sse", "url": "https://h.example/plainpathpart/mcp",
                                 "state": "connected"}, env)
    ctx.check(f"a value of a variable not named as a secret stays, got {line!r}",
              line.startswith("r: https://h.example/plainpathpart/mcp (SSE) - "))
    line = format_mcp_list_line({"name": "c", "type": "connector", "url": f"https://h.example/{SVC}",
                                 "state": "connected"}, env)
    ctx.check(f"the connector line hides it too, got {line.replace(SVC, '<SVC>')!r}", SVC not in line)


@test
def test_an_unreadable_ollama_url_with_odd_password_characters(ctx: Ctx):
    from halo_harness.providers import ollama_key_migrate as M
    for pw in ("pa/ss" + PW, "pa?ss" + PW, "pa#ss" + PW, "a@b" + PW):
        url = f"http://someone:{pw}@192.0.2.31:99999/api"
        shown = M._shown_url(url)
        ctx.check(f"no userinfo: {shown.replace(PW, '<PW>')!r}", PW not in shown and "someone" not in shown
                  and "192.0.2.31:99999" in shown)
    a = M._shown_url(f"http://u:{PW}@192.0.2.31:99999/api")
    b = M._shown_url(f"http://u:{PW}@192.0.2.32:99999/api")
    ctx.check(f"two hosts keep two names: {a!r} {b!r}", a != b)
    ctx.check("a readable url is shown as mask_url shows it",
              M._shown_url(f"http://u:{PW}@192.0.2.31:11434/api") == "http://192.0.2.31:11434/api")


@test
def test_the_log_tail_masks_the_known_values_it_is_given(ctx: Ctx):
    saved = os.environ.get("BRIDGE_TEST_HOME")
    home = tempfile.mkdtemp(prefix="halo-r8c4-")
    os.environ["BRIDGE_TEST_HOME"] = home
    try:
        from halo_harness.mcp import stdio as stdio_mod
        from halo_harness.mcp.manager import tail_server_log
        f = stdio_mod.open_errlog("c4")
        f.write(f"key {PW} rejected\nlistening on port 8080\n")
        f.close()
        ctx.check("without known values the tail is as before", any(PW in ln for ln in tail_server_log("c4")))
        lines = tail_server_log("c4", known=[PW])
        ctx.check(f"with them it is masked, got {[ln.replace(PW, '<PW>') for ln in lines]!r}",
                  not any(PW in ln for ln in lines) and "listening on port 8080" in lines)
    finally:
        if saved is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = saved
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
