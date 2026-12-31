"""tests.test_security_round8c2 -- 3.6.0.48, batch C2: what `halo mcp` shows of a server entry.

  * alert 43 / L1019b / D-M2  `halo mcp list`/`get`/`fix` show a stdio entry's command and args AS WRITTEN (before
            `${VAR}` expansion), so a `${TOKEN}` prints as its name wherever the variable is set (a settings file's
            env block included) and whatever flag it follows
  * L1019a / D-2-t (the display rule)  a whole arg (or the part after its first `=`) equal to a secret-named
            variable's value is masked at any length; an arg, the part after `=`, or a url path segment that looks
            random is masked; the command passes the same mask
  * L1019c  the value after a secret-named flag is masked whatever it starts with (mcp_cli and the deep dive)
  * D-M3 / alert 45  the failure reason, the fix line and the install hint show the command as written and masked;
            the error text masks the values of secret-named variables
  * the places with no mask at the tag: the `halo mcp add` echo, the deep dive's prompt (command), the media status
            (`halo media` doctor lines and Studio's media status)
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-r8c2-home-"))

# built from pieces: test values, never a real provider's shape
SVC = "svc" + "Value" + "x" * 5            # 13 characters, word-like: not random, under no shape
RND = "Zq9" + "kP4" * 6 + "_w"            # 23 characters, mixed: looks random
SHORT = "q7" + "w9z2"                     # 6 characters
HEX = "ab12" * 10                         # a 40-character hex run


@contextlib.contextmanager
def _env(**kv):
    saved = {k: os.environ.get(k) for k in kv}
    try:
        for k, v in kv.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@contextlib.contextmanager
def _patched(obj, name, value):
    saved = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, saved)


def _run(fn, argv) -> str:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        fn(argv)
    return out.getvalue() + err.getvalue()


@test
def test_list_get_fix_show_the_entry_as_written(ctx: Ctx):
    """A stdio entry whose command and args take `${VAR}` values from a settings file's env block (one behind `-t`,
    one behind a flag with no secret word, one short): `halo mcp list`, `get` and `fix` print the names, never the
    values. The manager is the real one, resolved and expanded as a session does; only the spawn is replaced by a
    recorded command-not-found failure."""
    from halo_harness import mcp_cli, mcp_setup
    from halo_harness.mcp import connectors_bridge
    claude_dir = Path(tempfile.mkdtemp(prefix="halo-r8c2-cj-"))
    cwd = Path(tempfile.mkdtemp(prefix="halo-r8c2-cwd-"))
    (claude_dir / "settings.json").write_text(json.dumps({"env": {
        "MY_SVC_TOKEN": SVC, "MY_SERVICE_TOKEN": SHORT, "RUNNER_HOME": "/opt/" + RND}}), encoding="utf-8")
    entry = {"command": "${RUNNER_HOME}/no-such-runner-r8c2",
             "args": ["-t", "${MY_SVC_TOKEN}", "--header-value", "${MY_SERVICE_TOKEN}", "--x=${MY_SVC_TOKEN}"]}
    (claude_dir / ".claude.json").write_text(json.dumps({"mcpServers": {"svc": entry}}), encoding="utf-8")
    real = mcp_setup._manager_for
    expanded: list = []

    def no_spawn(configs, notices, *, base_env, cwd, trusted, dynamic, start):
        manager, notices = real(configs, notices, base_env=base_env, cwd=cwd, trusted=trusted, dynamic=dynamic,
                                start=False)
        for h in manager.handles.values():
            expanded.append((h.config.command, list(h.config.args)))
            h.state, h.error = "failed", "FileNotFoundError: [Errno 2] No such file or directory"
        return manager, notices

    for k in ("MY_SVC_TOKEN", "MY_SERVICE_TOKEN", "RUNNER_HOME"):
        os.environ.pop(k, None)
    with _env(CLAUDE_CONFIG_DIR=str(claude_dir), CLAUDE_CODE_SANDBOXED=None), \
            _patched(mcp_setup, "_manager_for", no_spawn), \
            _patched(connectors_bridge, "prime_auth_cache_if_stale", lambda *a, **k: None), \
            _patched(connectors_bridge, "ensure_discovered_synchronously_if_cold", lambda *a, **k: None):
        outs = {"list": _run(mcp_cli._cmd_list, ["--cwd", str(cwd)]),
                "get": _run(mcp_cli._cmd_get, ["svc", "--cwd", str(cwd)]),
                "fix": _run(mcp_cli._cmd_fix, ["svc", "--cwd", str(cwd)])}
    ctx.check(f"the session expanded the entry from the env block, got {expanded!r}",
              bool(expanded) and SVC in expanded[0][1] and RND in (expanded[0][0] or ""))
    for what, out in outs.items():
        ctx.check(f"`mcp {what}` prints no expanded value, got {out!r}",
                  SVC not in out and RND not in out and f" {SHORT}" not in out)
    ctx.check(f"`mcp list` prints the names as written, got {outs['list']!r}",
              "-t ${MY_SVC_TOKEN}" in outs["list"] and "${RUNNER_HOME}/no-such-runner-r8c2" in outs["list"]
              and "command not found on PATH: ${RUNNER_HOME}/no-such-runner-r8c2" in outs["list"])
    ctx.check(f"`mcp get` prints the command as written, got {outs['get']!r}",
              "Command: ${RUNNER_HOME}/no-such-runner-r8c2" in outs["get"] and "${MY_SERVICE_TOKEN}" in outs["get"])


@test
def test_status_keeps_the_entry_as_written(ctx: Ctx):
    from halo_harness.mcp.manager import McpManager, expand_config, parse_server
    cfg = parse_server("s", {"command": "${BIN}", "args": ["--k", "${TOK}"]}, scope="user")
    once, _ = expand_config(cfg, {"BIN": "/opt/run", "TOK": SVC})
    twice, _ = expand_config(once, {})
    ctx.check("the expanded config runs the values", once.command == "/opt/run" and once.args == ["--k", SVC])
    mgr = McpManager({"s": twice}, tool_env={}, cwd=Path(tempfile.gettempdir()))
    try:
        st = mgr.status()[0]
    finally:
        mgr.close_all()
    ctx.check(f"status() hands out the entry as written, got {st!r}",
              st.get("command_as_written") == "${BIN}" and st.get("args_as_written") == ["--k", "${TOK}"]
              and st.get("command") == "/opt/run")
    ctx.check("the configs still compare by what they run", once == twice)


@test
def test_the_display_rule_on_args(ctx: Ctx):
    from halo_harness import mcp_cli
    sa = mcp_cli.shown_args
    ctx.check("a whole arg equal to a secret-named variable's value is masked at any length",
              sa(["--org", SHORT], env={"DB_PASS": SHORT}) == ["--org", "<redacted>"])
    ctx.check("the part after `=` too", sa([f"--org={SHORT}"], env={"DB_PASS": SHORT}) == ["--org=<redacted>"])
    ctx.check("a short value inside a longer arg stays (the substring rule keeps 8 characters)",
              sa([f"x-{SHORT}-y"], env={"DB_PASS": SHORT}) == [f"x-{SHORT}-y"])
    ctx.check("a value after a secret-named flag that starts with `-` is masked",
              sa(["--token", "-abcdef123"], env={}) == ["--token", "<redacted>"])
    ctx.check("... and the arg after it reads as a flag again",
              sa(["--token", "-abcdef123", "--port", "8080"], env={}) == ["--token", "<redacted>", "--port", "8080"])
    ctx.check("a random-looking value after `-t` is masked", sa(["-t", RND], env={}) == ["-t", "<redacted>"])
    ctx.check("a random-looking value after `=` is masked", sa([f"--x={RND}"], env={}) == ["--x=<redacted>"])
    ctx.check("a hex run is masked", sa([HEX], env={}) == ["<redacted>"])
    ctx.check("a random-looking url path segment is masked",
              sa([f"https://h.example.com/{RND}/mcp"], env={}) == ["https://h.example.com/<redacted>/mcp"])
    ctx.check("-e keeps its pair rule", sa(["-e", f"A={SVC}", "-e", "--x"], env={}) == ["-e", "A=<redacted>", "-e", "--x"])
    ctx.check("a word-like short value after `-t` still prints (the limit that stays)",
              sa(["-t", SVC], env={}) == ["-t", SVC])
    for plain in (["-y", "@modelcontextprotocol/server-filesystem", "/home/u/p"], ["--version", "1.2.3-beta.4"],
                  ["server-filesystem-extra-long-name"], ["C:/Users/u/AppData/Local/x/node_modules/pkg/dist/index.js"],
                  ["--port", "8080"], ["--auth"]):
        ctx.check(f"{plain} prints as written", sa(plain, env={}) == plain)


@test
def test_command_is_masked_in_every_line(ctx: Ctx):
    from halo_harness import mcp_cli
    e = {"name": "s", "type": "stdio", "command": RND, "args": [], "state": "failed",
         "error": "FileNotFoundError: [Errno 2] No such file or directory"}
    line = mcp_cli.format_mcp_list_line(e)
    ctx.check(f"the list line masks a random-looking command, got {line!r}", RND not in line)
    ctx.check("the failure reason too", RND not in mcp_cli.failure_reason(e))
    ctx.check("the install hint and the fix line too",
              RND not in str(mcp_cli.install_hint(e)) and RND not in str(mcp_cli.fix_line_for(e)))
    e2 = dict(e, command="npx")
    ctx.check("an ordinary launcher keeps its hint", mcp_cli.install_hint(e2).startswith("install Node.js"))
    e3 = dict(e, command="/opt/bin/no-such-tool")
    ctx.check("an ordinary command is shown as written",
              "command not found on PATH: /opt/bin/no-such-tool" in mcp_cli.format_mcp_list_line(e3)
              and mcp_cli.install_hint(e3) == "install '/opt/bin/no-such-tool' and make sure it's on PATH")


@test
def test_failure_reason_masks_secret_variable_values(ctx: Ctx):
    from halo_harness import mcp_cli
    val = "abcdefgh" + "12345"
    with _env(API_TOKEN=val):
        e = {"name": "s", "type": "http", "url": "https://h.example.com/mcp", "state": "failed",
             "error": f"auth failed {val}"}
        line = mcp_cli.format_mcp_list_line(e)
    ctx.check(f"the error's value of a secret-named variable is masked, got {line!r}", val not in line)
    e = {"name": "s", "type": "http", "url": "https://h.example.com/mcp", "state": "failed",
         "error": f"auth failed {val}"}
    ctx.check("an env passed in counts too", val not in mcp_cli.format_mcp_list_line(e, env={"MY_KEY": val}))


@test
def test_mcp_add_echo_is_masked(ctx: Ctx):
    from halo_harness import mcp_cli
    cwd = Path(tempfile.mkdtemp(prefix="halo-r8c2-add-"))
    out = _run(mcp_cli._cmd_add, ["--scope", "project", "--cwd", str(cwd), "svc", "npx", "-y", "pkg",
                                  "--api-key", SVC, "-t", RND])
    ctx.check(f"the stdio echo masks the args, got {out!r}", "Added stdio" in out and SVC not in out and RND not in out
              and "npx -y pkg --api-key <redacted>" in out)
    out = _run(mcp_cli._cmd_add, ["--scope", "project", "--cwd", str(cwd), "-t", "http", "web",
                                  f"https://user:{SVC}@h.example.com/{RND}/mcp?token={SVC}"])
    ctx.check(f"the http echo cuts the url, got {out!r}", "Added http" in out and SVC not in out and RND not in out
              and "h.example.com" in out)
    saved = json.loads((cwd / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    ctx.check("the entry itself is written as typed", SVC in saved["svc"]["args"] and SVC in saved["web"]["url"])


@test
def test_deep_dive_masks_command_and_dash_value(ctx: Ctx):
    from halo_harness.mcp.doctor_deep import _masked_args, config_entry_for_prompt
    from halo_harness.mcp.manager import parse_server
    ctx.check("a value after a credential flag that starts with `-` is blanked",
              _masked_args(["--api-key", "-abcdef123"]) == ["--api-key", "***"])
    ctx.check("a random-looking value after `-t` is blanked", RND not in " ".join(_masked_args(["-t", RND])))
    cfg = parse_server("s", {"command": RND, "args": ["-y", "pkg"]}, scope="user")
    got = config_entry_for_prompt(cfg)
    ctx.check(f"the prompt's command is masked, got {got!r}", RND not in json.dumps(got) and got["args"] == ["-y", "pkg"])
    cfg = parse_server("s", {"command": "npx", "args": ["-y", "pkg"]}, scope="user")
    ctx.check("an ordinary command is sent as written", config_entry_for_prompt(cfg)["command"] == "npx")


def _media_entry():
    return {"type": "stdio", "command": "/usr/bin/python3", "args": ["-m", "x", "--api-key", SVC],
            "env": {"COMFY_URL": f"http://user:{SVC}@gpu-box:8188/?token={RND}"}}


@test
def test_media_status_masks_the_entry(ctx: Ctx):
    from halo_harness.media import comfy_client, setup_cli
    from halo_harness.media.comfy_client import ComfyError

    class _Dead:
        url = "http://gpu-box:8188"

        def __init__(self, *a, **k):
            pass

        def system_stats(self):
            raise ComfyError("not reachable")

    with _patched(setup_cli, "registered_entry", lambda cwd=None: _media_entry()):
        lines, _ok = setup_cli.doctor_lines(_Dead())
        text = "\n".join(lines)
        ctx.check(f"`halo media` doctor lines mask the entry, got {text!r}",
                  SVC not in text and RND not in text and "registered: mcpServers.comfyui -> /usr/bin/python3" in text
                  and "COMFY_URL=http://gpu-box:8188" in text)
        from halo_harness.studio import media_api
        with _patched(comfy_client, "ComfyClient", _Dead):
            got = media_api._probe("http://gpu-box:8188", None)
        dumped = json.dumps(got["registered"])
        ctx.check(f"Studio's media status masks the entry, got {dumped!r}",
                  SVC not in dumped and RND not in dumped and got["registered"]["command"] == "/usr/bin/python3"
                  and str(got["registered"]["url"]).startswith("http://gpu-box:8188"))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
