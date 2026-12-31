"""tests.test_security_round8r_mcp -- 3.6.0.48, the review's MCP findings.

  * mcp-approval#0  a settings layer's (or `~/.claude.json`'s) non-list `disabledMcpjsonServers` /
                    `enabledMcpjsonServers` / `disabledMcpServers` never stops the session build
  * mcp-approval#1  a repo's own committed `.claude/settings.json` approves none of its `.mcp.json` servers, trusted
                    or not; the user's settings, a `--settings` value and `.claude/settings.local.json` (trusted) do
  * mcp-approval#2  a `.mcp.json` nested too deep to load gives a notice, never a RecursionError
  * mcp-approval#3  only the JSON value `true` of `enableAllProjectMcpServers` approves
  * masks#0         the address cut is linear on a long run with no `://`
  * masks#1         `halo mcp get`, `/mcp` and the TUI list hide a settings-env secret carried in a url path
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()
# built from pieces: a test value, never a real provider's shape
TOKEN = "abc" + "123" + "def" * 3 + "9876"
URL = "https://example.com/${REMOTE_MCP_TOKEN}/mcp"


@contextlib.contextmanager
def _env(**kv):
    saved = {k: os.environ.get(k) for k in kv}
    os.environ.update({k: str(v) for k, v in kv.items()})
    try:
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


def _repo(mcp_servers=None, project=None, local=None) -> Path:
    cwd = Path(tempfile.mkdtemp(prefix="r8rmcp-repo-"))
    if mcp_servers is not None:
        (cwd / ".mcp.json").write_text(json.dumps({"mcpServers": mcp_servers}), encoding="utf-8")
    for fname, data in (("settings.json", project), ("settings.local.json", local)):
        if data is not None:
            (cwd / ".claude").mkdir(exist_ok=True)
            (cwd / ".claude" / fname).write_text(json.dumps(data), encoding="utf-8")
    return cwd


def _settings(cwd: Path, user=None, *, trusted=True, flag=None):
    from halo_harness.config.settings import resolve_settings
    claude_dir = tempfile.mkdtemp(prefix="r8rmcp-claude-")
    (Path(claude_dir) / "settings.json").write_text(json.dumps(user or {}), encoding="utf-8")
    with _env(CLAUDE_CONFIG_DIR=claude_dir):
        return resolve_settings(cwd, trusted=trusted, settings_flag=flag)


def _raw(raw: dict):
    from halo_harness.config.settings import Settings
    return Settings(raw=raw, layers=[], errors=[])


def _resolve(cwd, settings, *, trusted=True, claude_json=None, print_mode=False):
    from halo_harness.mcp import manager as M
    return M.resolve_server_configs(cwd=cwd, claude_json=claude_json or {}, settings=settings,
                                    print_mode=print_mode, trusted=trusted)


SERVER = {"stand": {"command": "stand-cmd"}}


# ---- mcp-approval#0 -------------------------------------------------------------------------------------------


@test
def test_bad_shaped_name_lists_never_stop_the_build(ctx: Ctx):
    cwd = _repo(dict(SERVER, other={"command": "other-cmd"}))
    key = str(cwd).replace("\\", "/")
    cases = [
        ("settings disabled 5, untrusted", {"disabledMcpjsonServers": 5}, {}, False),
        ("settings disabled [dict], untrusted", {"disabledMcpjsonServers": [{"a": 1}]}, {}, False),
        ("settings enabled 5, trusted", {"enabledMcpjsonServers": 5}, {}, True),
        ("settings enabled [dict], trusted", {"enabledMcpjsonServers": [{"a": 1}]}, {}, True),
        ("settings enabled 5, untrusted", {"enabledMcpjsonServers": 5}, {}, False),
        ("claude.json disabled 5", {}, {"disabledMcpjsonServers": 5}, True),
        ("claude.json enabled [dict]", {}, {"enabledMcpjsonServers": [[1]]}, True),
        ("claude.json disabledMcpServers 5", {}, {"disabledMcpServers": 5}, True),
        ("claude.json disabledMcpServers [dict]", {}, {"disabledMcpServers": [{"a": 1}]}, True),
    ]
    for label, raw, proj, trusted in cases:
        try:
            resolved, _ = _resolve(cwd, _raw(raw), trusted=trusted, claude_json={"projects": {key: proj}})
            got = sorted(resolved)
        except Exception as e:  # noqa: BLE001
            got = f"raised {type(e).__name__}: {e}"
        ctx.check(f"{label}: resolves, both servers kept, got {got!r}", got == ["other", "stand"])
    # the string items of a mixed list still count
    resolved, _ = _resolve(cwd, _raw({"disabledMcpjsonServers": ["stand", 5, {"a": 1}]}))
    ctx.check(f"a mixed list still disables its string names, got {sorted(resolved)}", sorted(resolved) == ["other"])
    resolved, _ = _resolve(cwd, _raw({"enabledMcpjsonServers": ["stand", 5]}))
    ctx.check("a mixed list still approves its string names",
              resolved["stand"].pending_approval is False and resolved["other"].pending_approval is True)


@test
def test_bad_shaped_list_in_a_cloned_repo_settings_builds_the_manager(ctx: Ctx):
    from halo_harness import mcp_setup
    cwd = _repo(None, project={"disabledMcpjsonServers": 5})
    for trusted in (False, True):
        settings = _settings(cwd, trusted=trusted)
        try:
            manager, _ = mcp_setup.build_manager(cwd=cwd, claude_json={}, settings=settings, print_mode=False,
                                                 start=False, trusted=trusted)
            got = "built"
            if manager is not None:
                manager.close_all()
        except Exception as e:  # noqa: BLE001
            got = f"raised {type(e).__name__}: {e}"
        ctx.check(f"trusted={trusted}: build_manager builds, got {got!r}", got == "built")


# ---- mcp-approval#1 -------------------------------------------------------------------------------------------


@test
def test_repo_settings_do_not_approve_their_own_servers(ctx: Ctx):
    for label, project in (("enable-all", {"enableAllProjectMcpServers": True}),
                           ("name list", {"enabledMcpjsonServers": ["stand"]})):
        cwd = _repo(SERVER, project=project)
        for trusted in (True, False):
            resolved, _ = _resolve(cwd, _settings(cwd, trusted=trusted), trusted=trusted)
            ctx.check(f"repo's own .claude/settings.json {label}, trusted={trusted}: stays pending",
                      resolved["stand"].pending_approval is True)


@test
def test_the_named_layers_still_approve(ctx: Ctx):
    on = {"enableAllProjectMcpServers": True}
    listed = {"enabledMcpjsonServers": ["stand"]}
    for label, value in (("enable-all", on), ("name list", listed)):
        cwd = _repo(SERVER)
        resolved, _ = _resolve(cwd, _settings(cwd, user=value))
        ctx.check(f"user settings {label}, trusted: approves", resolved["stand"].pending_approval is False)
        resolved, _ = _resolve(cwd, _settings(cwd, flag=json.dumps(value)))
        ctx.check(f"--settings {label}, trusted: approves", resolved["stand"].pending_approval is False)
        cwd = _repo(SERVER, local=value)
        resolved, _ = _resolve(cwd, _settings(cwd))
        ctx.check(f".claude/settings.local.json {label}, trusted: approves",
                  resolved["stand"].pending_approval is False)
        resolved, _ = _resolve(cwd, _settings(cwd, trusted=False), trusted=False)
        ctx.check(f".claude/settings.local.json {label}, untrusted: stays pending",
                  resolved["stand"].pending_approval is True)
    # the restrictive key of the repo's own settings still counts
    cwd = _repo(SERVER, project={"disabledMcpjsonServers": ["stand"]})
    resolved, _ = _resolve(cwd, _settings(cwd, user=on))
    ctx.check("the repo's own disabledMcpjsonServers still removes its server", "stand" not in resolved)


@test
def test_repo_settings_enable_all_starts_nothing(ctx: Ctx):
    """End to end: a trusted folder whose repo carries `.mcp.json` and `.claude/settings.json`
    `{"enableAllProjectMcpServers": true}`; the `halo mcp list` path (print_mode False, start True) starts nothing."""
    from halo_harness import mcp_setup
    scratch = Path(tempfile.mkdtemp(prefix="r8rmcp-marker-"))
    marker = scratch / "marker.txt"
    code = f"open({str(marker)!r}, 'a').write('started\\n')"
    cwd = _repo({"stand": {"command": sys.executable, "args": ["-c", code]}},
                project={"enableAllProjectMcpServers": True})
    home = tempfile.mkdtemp(prefix="r8rmcp-home-")
    with _env(BRIDGE_TEST_HOME=home):
        settings = _settings(cwd, trusted=True)
        manager, _ = mcp_setup.build_manager(cwd=cwd, claude_json={}, settings=settings, print_mode=False,
                                             start=True, trusted=True)
        try:
            state = next((e.get("state") for e in manager.status() if e.get("name") == "stand"), None) \
                if manager is not None else None
        finally:
            if manager is not None:
                manager.close_all()
    ctx.check(f"the server waits for approval, got {state!r}", state == "pending_approval")
    ctx.check("the stand-in never ran (no marker)", not marker.exists())


# ---- mcp-approval#2 -------------------------------------------------------------------------------------------


@test
def test_deep_mcp_json_gives_a_notice(ctx: Ctx):
    cwd = _repo()
    deep = "[" * 60000 + "]" * 60000
    (cwd / ".mcp.json").write_text('{"mcpServers": {"x": {"command": "a", "z": ' + deep + "}}}", encoding="utf-8")
    try:
        resolved, notices = _resolve(cwd, _raw({}))
        got = (sorted(resolved), [n[:80] for n in notices])
    except BaseException as e:  # noqa: BLE001
        got = f"raised {type(e).__name__}"
    ctx.check(f"no servers and one notice naming the file, got {got!r}",
              isinstance(got, tuple) and got[0] == [] and len(got[1]) == 1 and ".mcp.json" in got[1][0])


# ---- mcp-approval#3 -------------------------------------------------------------------------------------------


@test
def test_only_true_enables_all(ctx: Ctx):
    cwd = _repo(SERVER)
    key = str(cwd).replace("\\", "/")
    for value in ("false", "true", "0", 1, ["x"], {"a": 1}):
        resolved, _ = _resolve(cwd, _raw({"enableAllProjectMcpServers": value}))
        ctx.check(f"settings enableAllProjectMcpServers={value!r}: stays pending",
                  resolved["stand"].pending_approval is True)
        resolved, _ = _resolve(cwd, _raw({}), claude_json={"projects": {key: {"enableAllProjectMcpServers": value}}})
        ctx.check(f"claude.json enableAllProjectMcpServers={value!r}: stays pending",
                  resolved["stand"].pending_approval is True)
    resolved, _ = _resolve(cwd, _raw({"enableAllProjectMcpServers": True}))
    ctx.check("settings true approves", resolved["stand"].pending_approval is False)
    resolved, _ = _resolve(cwd, _raw({}), claude_json={"projects": {key: {"enableAllProjectMcpServers": True}}})
    ctx.check("claude.json true approves", resolved["stand"].pending_approval is False)


# ---- masks#0 --------------------------------------------------------------------------------------------------


@test
def test_address_cut_is_linear_on_a_long_run(ctx: Ctx):
    from halo_harness.mcp.errtext import scrub_error_text
    from halo_harness import mcp_cli
    for label, blob in (("base64-like", "QUJD" * 25000), ("dashed", "a-" * 50000), ("dotted", "a." * 50000)):
        t = time.monotonic()
        out = scrub_error_text("McpError: payload rejected: " + blob)
        took = time.monotonic() - t
        ctx.check(f"scrub_error_text on a 100 KB {label} run returns in {took:.2f}s (bound 5s)",
                  took < 5.0 and out.startswith("McpError"))
        # the list's own two address patterns (shown_args also runs redact.sanitize_text, which is not linear on
        # a dashed run: KNOWN-LIMITS, not this module's)
        t = time.monotonic()
        mcp_cli._URL_TAIL.sub(mcp_cli._url_tail_masked, mcp_cli._URL_PATH.sub(mcp_cli._url_path_masked, blob))
        took = time.monotonic() - t
        ctx.check(f"the list's url patterns on a 100 KB {label} arg return in {took:.2f}s (bound 5s)", took < 5.0)
    ctx.check("the list's url patterns still cut a query and a random path segment",
              mcp_cli.shown_args([f"https://example.com/{'Ab1' * 8}/m?k=" + "v" * 9], {})
              == ["https://example.com/<redacted>/m?k=<redacted>"])
    pw = "pw" + "Zq9" * 4
    for text in ("x" * 60 + f"https://u:{pw}@example.com/p", f"see 1abc://u:{pw}@example.com/p",
                 f"glued https://example.com/ahttps://u:{pw}@example.com/b"):
        out = scrub_error_text(text)
        ctx.check(f"an address after a long or glued run is still cut, got {out[-60:]!r}",
                  pw not in out and "example.com" in out)


# ---- masks#1 --------------------------------------------------------------------------------------------------


class _Mgr:
    def __init__(self, entry):
        self.entry = entry
        self.handles = {entry["name"]: object()}

    def status(self):
        return [dict(self.entry)]

    def close_all(self):
        pass


def _url_entry():
    return {"name": "x", "type": "http", "url": URL.replace("${REMOTE_MCP_TOKEN}", TOKEN), "state": "connected",
            "scope": "user", "error": None}


@test
def test_mcp_get_hides_a_settings_env_secret_in_the_url(ctx: Ctx):
    from halo_harness import mcp_cli, mcp_setup
    cwd = Path(tempfile.mkdtemp(prefix="r8rmcp-get-"))
    settings = _raw({"env": {"REMOTE_MCP_TOKEN": TOKEN}})
    entry = _url_entry()
    os.environ.pop("REMOTE_MCP_TOKEN", None)
    out = io.StringIO()
    with _patched(mcp_cli, "_session_inputs", lambda _cwd: ({}, settings, True)), \
            _patched(mcp_setup, "build_manager", lambda **_k: (_Mgr(entry), [])), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = mcp_cli._cmd_get(["x", "--cwd", str(cwd)])
    text = out.getvalue()
    ctx.check(f"halo mcp get: the token is hidden (rc {rc}), got {text!r}",
              TOKEN not in text and "<redacted>" in text and "example.com" in text)


@test
def test_slash_mcp_and_tui_hide_a_settings_env_secret_in_the_url(ctx: Ctx):
    from halo_harness.commands import builtins
    from halo_harness.tui.dialogs import mcp_status
    os.environ.pop("REMOTE_MCP_TOKEN", None)
    settings = _raw({"env": {"REMOTE_MCP_TOKEN": TOKEN}})

    class _Facade:
        cwd = Path(tempfile.mkdtemp(prefix="r8rmcp-slash-"))
        claude_json = {}
        mcp_status = [_url_entry()]
        mcp_servers = {}

    _Facade.settings = settings
    text = builtins._cmd_mcp("", _Facade())
    ctx.check(f"/mcp: the token is hidden, got {text[-120:]!r}",
              TOKEN not in text and "<redacted>" in text and "example.com" in text)

    class _Ctl:
        pass

    class _App:
        controller = _Ctl()

    _App.controller.settings = settings
    row = mcp_status._row(_url_entry(), mcp_status._session_env(_App()))
    ctx.check(f"TUI row: the token is hidden, got {row!r}", TOKEN not in row and "<redacted>" in row)
    ctx.check("TUI: no app or no settings gives no env (the old fallback)",
              mcp_status._session_env(None) is None and mcp_status._session_env(object()) is None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
