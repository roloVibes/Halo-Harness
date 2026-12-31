"""tests.test_security_round8c1 -- 3.6.0.48, batch C1: one cut for every address Halo shows or keeps, and every MCP
error text scrubbed where it is made.

  * L1159a  values Halo put into a server's config (headers, credential env values, the url's userinfo and query)
            are masked in its error texts; bare keys of a known shape too
  * L1159b  the address cut: any scheme, glued addresses one by one, IPv6 brackets, `scheme://<url>`, random path
            segments, nothing raises
  * L1159c  `test_round_trip`'s error and `tools_fetch_failed_error` are scrubbed where they are made
  * L1159d  what `L` and the deep dive show of `~/.halo/mcp/<server>.log` is scrubbed; the file is created private
  * EF-M4   the OAuth token answer's shape names known keys only and counts the others
  * alerts 44/46  OAuth discovery never puts the url's userinfo in its address or its error line, never raises
  * alert 32  the per-server log is created 0600 (POSIX)
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
# built from pieces: a test value, never a real provider's shape
VALUE = "s3cr3t" + "Value" + "_0123456789"
KEY = "sk-" + "Zq9" * 8


class _Home:
    def __enter__(self):
        self.saved = os.environ.get("BRIDGE_TEST_HOME")
        self.dir = tempfile.mkdtemp(prefix="r8c1-")
        os.environ["BRIDGE_TEST_HOME"] = self.dir
        return self.dir

    def __exit__(self, *exc):
        if self.saved is None:
            os.environ.pop("BRIDGE_TEST_HOME", None)
        else:
            os.environ["BRIDGE_TEST_HOME"] = self.saved


def _shown(s: str) -> str:
    return s.replace(VALUE, "<value>").replace(KEY, "<key>")


@test
def test_looks_random_rule(ctx: Ctx):
    from halo_harness.redact import looks_random
    for v in ("Zx81kQ2mP0aLw9vB3nR7tY", "a" + "0123456789abcdef" * 2, "ab_" + "Q1w2E3r4T5y6U7i8O9p0", VALUE,
              "123e4567-e89b-12d3-a456-426614174000"):
        ctx.check(f"{v!r} looks random", looks_random(v))
    for v in ("server-filesystem", "@modelcontextprotocol/server-filesystem", "1.2.3", "8080", "sse", "mcp",
              "/usr/local/lib/node_modules/server/dist/index.js", "a-plain-package-name-of-words", "C:\\Users\\x\\y",
              "user:pass@example.com", "",
              # ordinary names a person needs to see: lower case words, digits and - _ . at any length
              "a-model-3-5-name-20241022", "my-database-2024-backup.sqlite", "server_postgres_v2_2024",
              "server-postgres-v2.1.0", "my_server_config_2024", "v1.2.3-beta.4+build.567890"):
        ctx.check(f"{v!r} does not look random", not looks_random(v))


@test
def test_a_file_address_keeps_its_path(ctx: Ctx):
    """A `file:` address in an error text has no host: its path is shown (as the versions before showed it), with no
    query and no fragment, and a random-looking segment of it reads `<redacted>`."""
    from halo_harness.mcp.doctor_probe import mask_url
    from halo_harness.mcp.errtext import scrub_error_text
    ctx.check("a file address keeps its path", mask_url("file:///etc/app/config.json") == "file:///etc/app/config.json")
    ctx.check("its query and fragment go", mask_url("file:///etc/app/config.json?k=v#x") == "file:///etc/app/config.json")
    ctx.check("a random segment of it reads <redacted>",
              mask_url(f"file:///srv/{VALUE}/x.json") == "file:///srv/<redacted>/x.json")
    got = scrub_error_text("cannot open file:///etc/app/config.json: no such file")
    ctx.check(f"in an error text the path stays, got {got!r}", "file:///etc/app/config.json" in got)
    ctx.check("an address with no host and another scheme still reads as unreadable", mask_url("https:///x") == "?")


@test
def test_the_cut_of_an_address(ctx: Ctx):
    from halo_harness.mcp.doctor_probe import mask_url
    from halo_harness.mcp.errtext import scrub_error_text
    for what, text, want in (
            ("two addresses with a comma between them are cut one by one",
             f"tried http://example.com/a,https://user:{VALUE}@example.com/b", "tried http://example.com/a,https://example.com/b"),
            ("an address of another scheme is cut",
             f"ConnectError: redis://default:{VALUE}@example.com:6379/0", "ConnectError: redis://example.com:6379/0"),
            ("a host in square brackets keeps them and the address is cut whole",
             f"for url 'http://[::1]:8080/sse?sig={VALUE}'", "for url 'http://[::1]:8080/sse'"),
            ("an address right after `_` is cut",
             f"x_http://example.com/sse?sig={VALUE}", "x_http://example.com/sse"),
            ("a `)` inside a query string is part of the query",
             f"for url http://example.com/sse?token=abc){VALUE}", "for url http://example.com/sse"),
            ("a `]` inside a path keeps the query dropped",
             f"for url http://example.com/a[1]?sig={VALUE}", "for url http://example.com/a[1]"),
            ("a random path segment reads <redacted>",
             f"404 for https://example.com/mcp/{VALUE}/sse", "404 for https://example.com/mcp/<redacted>/sse"),
            ("an address that cannot be read reads scheme://<url>",
             f"bad http://[::1/sse?sig={VALUE} here", "bad http://<url> here"),
            ("an address with no query keeps its closing quote and full stop",
             "for url 'https://example.com/sse'.", "for url 'https://example.com/sse'."),
            ("an ordinary address is cut as before",
             f"Client error '401 Unauthorized' for url 'https://example.com/sse?token={VALUE}'",
             "Client error '401 Unauthorized' for url 'https://example.com/sse'"),
            ("a bare key of a known shape is masked", f"auth failed: {KEY} rejected", "auth failed: *** rejected")):
        out = scrub_error_text(text)
        ctx.check(f"{what}: got {_shown(out)!r}", out == want)
    ctx.check("mask_url keeps an IPv6 host's brackets", mask_url("http://[::1]:8080/sse?x=1") == "http://[::1]:8080/sse")
    for bad in ("http://[::1/sse", "http://h:99999/a", "https://h:80a/b", 12, "http://["):
        try:
            got = mask_url(bad)
        except Exception as e:  # noqa: BLE001
            got = f"raised {type(e).__name__}"
        ctx.check(f"mask_url({bad!r}) gives `?`, got {got!r}", got == "?")


@test
def test_known_config_values_are_masked(ctx: Ctx):
    from halo_harness.mcp.errtext import config_secret_values, scrub_error_text
    from halo_harness.mcp.manager import McpServerConfig
    bare = "plainpw" + "x9y8z7"
    out = scrub_error_text(f"auth failed: {bare} rejected", known=[bare])
    ctx.check(f"a known value is masked, got {out!r}", bare not in out and "***" in out)
    cfg = McpServerConfig(name="k", type="http", url=f"https://u:{bare}@example.com/mcp?k={VALUE}", scope="user",
                          headers={"X-Custom": "hdr" + bare})
    vals = config_secret_values(cfg)
    ctx.check("the url's password, its query value and a header value are known",
              bare in vals and VALUE in vals and "hdr" + bare in vals)
    cfg2 = McpServerConfig(name="s", type="stdio", command="x", args=[], env={"MY_TOKEN": "tok" + bare, "MODE": "production"},
                           scope="user")
    vals2 = config_secret_values(cfg2)
    ctx.check(f"a credential env value is known, an ordinary one is not: {vals2!r}",
              "tok" + bare in vals2 and "production" not in vals2)


def _handle(cfg):
    from halo_harness.mcp.client import McpLoop
    from halo_harness.mcp.manager import McpServerHandle
    loop = McpLoop()
    return McpServerHandle(cfg, loop, tool_env=dict(os.environ), cwd=REPO, trusted=True), loop


class _Session:
    def __init__(self, exc):
        self.exc = exc

    async def list_tools(self):
        raise self.exc


@test
def test_round_trip_and_tools_fetch_errors_are_scrubbed(ctx: Ctx):
    from halo_harness.mcp.manager import McpServerConfig
    bare = "hdrsecret" + "77xq"
    cfg = McpServerConfig(name="rt", type="http", url=f"https://h.example.com/x?token={VALUE}", scope="user",
                          headers={"X-Key": bare})
    exc = Exception(f"401 for url https://h.example.com/x?token={VALUE} (server said key {bare})")
    h, loop = _handle(cfg)
    try:
        h._session = _Session(exc)
        r = h.test_round_trip()
        ctx.check(f"test_round_trip's error is scrubbed, got {_shown(r['error'])!r}",
                  VALUE not in r["error"] and bare not in r["error"] and "h.example.com/x" in r["error"])

        async def fake_open(_timeout):
            return contextlib.AsyncExitStack(), _Session(exc), None
        h._session = None
        h._open_transport = fake_open
        try:
            loop.run(h._connect_once(), timeout=20)
        except Exception as e:  # noqa: BLE001
            ctx.check(f"connect ran, raised {type(e).__name__}", False)
        got = h.tools_fetch_failed_error or ""
        ctx.check(f"tools_fetch_failed_error is scrubbed, got {_shown(got)!r}",
                  h.tools_fetch_failed and VALUE not in got and bare not in got and "h.example.com/x" in got)
    finally:
        try:
            h.close()
        except Exception:  # noqa: BLE001
            pass
        loop.close()


@test
def test_server_log_tail_scrubbed_and_file_private(ctx: Ctx):
    with _Home():
        from halo_harness.mcp import stdio as stdio_mod
        from halo_harness.mcp.manager import tail_server_log
        f = stdio_mod.open_errlog("x")
        f.write(f"Authorization: Bearer {VALUE}\nfetch https://u:{VALUE}@example.com/a?sig={VALUE}\n")
        f.close()
        lines = tail_server_log("x")
        ctx.check(f"the tail is scrubbed, got {[_shown(ln) for ln in lines]!r}",
                  lines and not any(VALUE in ln for ln in lines) and any("https://example.com/a" in ln for ln in lines))
        if os.name != "nt":
            mode = os.stat(stdio_mod.errlog_path("x")).st_mode & 0o777
            ctx.check(f"the log is 0600, got {oct(mode)}", mode == 0o600)
            dmode = os.stat(stdio_mod.errlog_path("x").parent).st_mode & 0o777
            ctx.check(f"its folder is 0700, got {oct(dmode)}", dmode == 0o700)


@test
def test_deep_dive_line_cuts_addresses(ctx: Ctx):
    from halo_harness.mcp.doctor_probe import ProbeStep
    line = ProbeStep("tools_list", False, 0.1, f"for url 'http://[::1]:8080/sse?sig={VALUE}'").line()
    ctx.check(f"the step line cuts the address, got {_shown(line)!r}", VALUE not in line and "http://[::1]:8080/sse" in line)


@test
def test_address_readers_never_raise(ctx: Ctx):
    from halo_harness import mcp_cli
    from halo_harness.mcp.doctor_probe import port_and_tls_step, resolve_url_step
    from halo_harness.mcp.manager import McpServerConfig
    for url in ("http://[::1/sse", "http://example.com:99999/a"):
        try:
            got = mcp_cli.failure_reason({"state": "failed", "error": "ConnectionRefusedError: refused", "url": url})
        except Exception as e:  # noqa: BLE001
            got = f"raised {type(e).__name__}"
        ctx.check(f"failure_reason with {url!r} does not raise, got {got!r}", not got.startswith("raised"))
        cfg = McpServerConfig(name="u", type="http", url=url, scope="user")
        for fn in (resolve_url_step, port_and_tls_step):
            try:
                step = fn(cfg)
                got = f"{step.ok}"
            except Exception as e:  # noqa: BLE001
                got = f"raised {type(e).__name__}"
            ctx.check(f"{fn.__name__} with {url!r} gives a failed step, got {got!r}", got == "False")
    got = mcp_cli.failure_reason({"state": "failed", "error": "connection refused", "url": "http://[::1]:8080/a"})
    ctx.check(f"an IPv6 host keeps its brackets, got {got!r}", got == "connection refused on [::1]:8080")
    row = mcp_cli.format_mcp_list_line({"name": "connector__x", "type": "connector", "state": "connected",
                                        "url": f"https://example.com/mcp?token={VALUE}"})
    ctx.check(f"a connector row with no host cuts its url, got {_shown(row)!r}", VALUE not in row and "example.com/mcp" in row)


@test
def test_oauth_discovery_never_shows_userinfo(ctx: Ctx):
    from halo_harness.mcp import oauth
    # a dead loopback port: the fetch fails at once
    for url in (f"https://{VALUE}@127.0.0.1:9/mcp", f"https://user:{VALUE}@127.0.0.1:9/mcp",
                f"https://127.0.0.1:99999/mcp?k={VALUE}", f"https://[::1/mcp?k={VALUE}"):
        try:
            a, t, err = oauth.discover_endpoints(url, {}, timeout=2.0)
        except Exception as e:  # noqa: BLE001
            err = f"raised {type(e).__name__}: {e}"
        err = err or ""
        ctx.check(f"discovery of {_shown(url)!r} gives one masked line, got {_shown(err)!r}",
                  bool(err) and VALUE not in err and not err.startswith("raised") and "\n" not in err)


@test
def test_oauth_answer_shape_names_known_keys_only(ctx: Ctx):
    from halo_harness.mcp.oauth import _answer_shape
    tok_key = "tok-" + VALUE + "abcdefghijklmnop"
    out = _answer_shape({tok_key: 1, "token_type": "bearer", "weird": 2, "error": f"bad {KEY}"})
    ctx.check(f"the shape has no unknown key and no key value, got {_shown(out).replace(tok_key, '<tokkey>')!r}",
              tok_key not in out and "weird" not in out and KEY not in out and "token_type" in out and "2 other keys" in out)


@test
def test_other_mcp_error_texts_are_scrubbed(ctx: Ctx):
    from halo_harness.tools.mcp_tool import McpTool
    from halo_harness.mcp.manager import McpServerConfig

    class _H:
        config = McpServerConfig(name="srv", type="http", url=f"https://example.com/m?token={VALUE}", scope="user")

    class _Mgr:
        handles = {"srv": _H()}

        def call(self, *a, **k):
            raise RuntimeError(f"500 for https://example.com/m?token={VALUE}")

        def read_resource(self, *a, **k):
            raise RuntimeError(f"500 for https://example.com/m?token={VALUE}")

        def get_prompt(self, *a, **k):
            raise RuntimeError(f"500 for https://example.com/m?token={VALUE}")

        def resources(self):
            raise RuntimeError(f"500 for https://example.com/m?token={VALUE}")

    from halo_harness.tools.mcp_tool import ListMcpResourcesTool, ReadMcpResourceTool
    from halo_harness.commands.registry import _make_mcp_prompt_run
    mgr = _Mgr()
    ctxo = type("C", (), {"abort": None, "mcp_manager": mgr})()
    tool = McpTool.__new__(McpTool)
    tool.manager, tool.server_name, tool.tool_name, tool.name = mgr, "srv", "t", "mcp__srv__t"
    for what, run in (("an MCP tool call failure", lambda: tool.run({}, ctxo).content),
                      ("a resource list failure", lambda: ListMcpResourcesTool.__new__(ListMcpResourcesTool).run({}, ctxo).content),
                      ("a resource read failure", lambda: ReadMcpResourceTool.__new__(ReadMcpResourceTool).run(
                          {"server": "srv", "uri": "r://x"}, ctxo).content),
                      ("an MCP prompt failure", lambda: _make_mcp_prompt_run(mgr, "srv", "p", [])("", None))):
        try:
            text = str(run())
        except Exception as e:  # noqa: BLE001
            text = f"raised {type(e).__name__}: {e}"
        ctx.check(f"{what} is scrubbed, got {_shown(text)!r}",
                  VALUE not in text and "example.com/m" in text and not text.startswith("raised"))
    from halo_harness.mcp.errtext import scrub_for_manager
    got = scrub_for_manager(mgr, f"x https://example.com/m?token={VALUE} y", "srv")
    ctx.check(f"scrub_for_manager scrubs, got {_shown(got)!r}", VALUE not in got)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
