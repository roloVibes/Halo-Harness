"""tests.test_security_round8c_break -- 3.6.0.48, the breaker of tree C: where a fix of batches C1, C2, C3 does not hold.

Each test FAILS on the tree as the fixers left it; one test per way through.
  1. C1 / L1159b  two addresses glued together, the first closed by a quote or a bracket (`'https://a/x',https://
            user:pw@h/b`, `(https://a/x),https://...`): the part after the closer is kept as it stands, so the second
            address keeps its userinfo
  2. C2 / alert 43  a remote entry's url is shown expanded and cut; a secret-named variable's value carried in the
            url's path (`https://h/${MY_SVC_TOKEN}/mcp`) that is not random-looking prints in `halo mcp list`, though
            the same value is hidden in an arg
  3. C3 / alert 48  an Ollama host entry with no name whose url `mask_url` cannot read (a port over 65535, a bad
            bracket) is named by its url AS WRITTEN: its userinfo is printed and goes into the variable's name
  4. C1 / L1159a  the deep dive's step line (evidence a model reads) masks the values Halo put into the server's
            config only in the connect error, not in the log tail it folds in: a stdio server's stderr that echoes
            its configured key shows it
Run: python -m tests.test_security_round8c_break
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

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-r8cbrk-home-"))

# built from pieces: test values, never a real provider's shape
PW = "abc12345" + "XYZ"                    # 11 characters, word-like: under no shape
SVC = "svc" + "Value" + "x" * 5            # 13 characters, word-like: not random


class _Home:
    def __enter__(self):
        self.saved = os.environ.get("BRIDGE_TEST_HOME")
        self.dir = tempfile.mkdtemp(prefix="halo-r8cbrk-")
        os.environ["BRIDGE_TEST_HOME"] = self.dir
        return self

    def __exit__(self, *exc):
        if self.saved is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = self.saved
        shutil.rmtree(self.dir, ignore_errors=True)


def _shown(text) -> str:
    return str(text).replace(PW, "<PW>").replace(SVC, "<SVC>")


@test
def test_glued_addresses_after_a_closing_quote_are_cut_one_by_one(ctx: Ctx):
    """C1 says several addresses glued together are cut one by one. When the first stands in quotes or brackets and
    the second follows the closer, the second is never cut."""
    from halo_harness.mcp.errtext import scrub_error_text
    for text in (f"'https://a.example/x',https://user:{PW}@example.com/b",
                 f"(https://a.example/x),https://user:{PW}@example.com/b",
                 f"[https://a.example/x]https://user:{PW}@example.com/b"):
        out = scrub_error_text(text)
        ctx.check(f"the second address loses its userinfo: {_shown(text)!r} -> {_shown(out)!r}", PW not in out)


@test
def test_a_secret_variables_value_in_a_url_path_is_hidden_in_mcp_list(ctx: Ctx):
    """`halo mcp list` hides a secret-named variable's value wherever it stands in an arg (`shown_args`), but a remote
    entry's url is shown expanded and cut only by shape: the same value carried in the url's path prints."""
    from halo_harness.mcp_cli import format_mcp_list_line, shown_args
    env = {"MY_SVC_TOKEN": SVC}
    ctx.check("the value is hidden in an arg (the mask means to hide it)",
              SVC not in " ".join(shown_args(["--x", f"https://h.example/{SVC}/mcp"], env)))
    entry = {"name": "r", "type": "http", "url": f"https://h.example/{SVC}/mcp", "state": "connected"}
    line = format_mcp_list_line(entry, env)
    ctx.check(f"`halo mcp list` prints no value of a secret-named variable, got {_shown(line)!r}", SVC not in line)


@test
def test_an_ollama_host_with_an_unreadable_url_hides_its_userinfo(ctx: Ctx):
    """Alert 48: an entry with no name is shown by its masked url; an address `mask_url` cannot read is shown as
    written, so its password is printed (and becomes part of the env variable's name)."""
    from halo_harness.providers import ollama_key_migrate as M
    for url in (f"http://someone:{PW}@192.0.2.31:99999/api", f"http://someone:{PW}@[::1/api"):
        shown = M._shown_url(url)
        ctx.check(f"the host is named without its userinfo: {_shown(url)!r} -> {_shown(shown)!r}",
                  PW not in shown and "someone" not in shown)


@test
def test_the_deep_dive_line_hides_configured_values_in_the_log_tail(ctx: Ctx):
    """L1159a: the values Halo put into a server's config are masked in its error texts. The deep dive's handshake
    step folds in the server log's tail, scrubbed by shape only: a stdio server's stderr that echoes its configured
    key shows it in the line (the evidence a model reads)."""
    from halo_harness.mcp import doctor_probe
    from halo_harness.mcp.manager import McpServerConfig
    with _Home():
        from halo_harness.mcp import stdio as stdio_mod
        f = stdio_mod.open_errlog("brk")
        f.write(f"starting with key {PW}\nrejected: key {PW} is not valid\n")
        f.close()
        cfg = McpServerConfig(name="brk", type="stdio", scope="user", command="no-such-brk-server",
                              args=[], env={"MY_API_KEY": PW})
        saved = doctor_probe.run_handshake
        doctor_probe.run_handshake = lambda *a, **k: ({
            "state": "failed", "error": "McpError: Connection closed", "tool_count": 0,
            "tools_fetch_failed": False, "tools_fetch_failed_error": None}, 0.1)
        try:
            steps = doctor_probe.handshake_steps("brk", cfg, tool_env={}, cwd=Path(tempfile.gettempdir()))
        finally:
            doctor_probe.run_handshake = saved
        lines = [s.line() for s in steps]
        ctx.check(f"the step folds in the log tail, got {[_shown(x) for x in lines]!r}",
                  any("log tail" in x for x in lines))
        ctx.check(f"no configured value in the step line, got {[_shown(x) for x in lines]!r}",
                  not any(PW in x for x in lines))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
