"""tests.test_security_round3d -- 2.0.10 round 3, security fix pass 1, the
credential findings 18-20 of docs/harness/SECURITY-REVIEW-2.0.10.md
(section D).

18  a redirect to another origin drops Authorization and user headers
19  `${VAR}` expansion gets the secret-stripped environment (signal-cli: the signal pack's service, 3.3.13.0 R3)
20  secret files are private from birth; the settings mode is kept
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec3c-home-"))

OR_KEY = "sk-" + "or-v1-" + "0123456789abcdef0123456789abcdef"  # fake, built at run time


@contextlib.contextmanager
def _env(**values):
    saved = {k: os.environ.get(k) for k in values}
    try:
        for k, v in values.items():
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


# ---- 18: redirects ----------------------------------------------------------


class _Sink:
    def __init__(self, redirect_to: str | None = None):
        self.seen: list = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.seen.append({k.lower(): v for k, v in self.headers.items()})
                if redirect_to and self.path == "/start":
                    self.send_response(302)
                    self.send_header("Location", redirect_to())
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = b"ok"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _get_with_credentials(first: _Sink, path: str = "/start"):
    import urllib.request
    from halo_harness.providers.http import urlopen_tls
    req = urllib.request.Request(f"http://127.0.0.1:{first.port}{path}", headers={
        "Authorization": "fake-auth-header-value", "x-api-key": "fake-api-key-value",
        "X-Custom-Secret": "fake-custom-value", "Accept": "application/json"})
    with urlopen_tls(req, timeout=5) as resp:
        return resp.read()


@test
def test_f18_cross_host_redirect_drops_credentials(ctx: Ctx):
    target = _Sink()
    first = _Sink(redirect_to=lambda: f"http://localhost:{target.port}/landed")
    try:
        _get_with_credentials(first)
        ctx.check("the first hop got the credentials", first.seen[0].get("authorization") == "fake-auth-header-value")
        landed = target.seen[0]
        ctx.check(f"Authorization not forwarded, got {sorted(landed)}", "authorization" not in landed)
        ctx.check("x-api-key not forwarded", "x-api-key" not in landed)
        ctx.check("user-supplied header not forwarded", "x-custom-secret" not in landed)
        ctx.check("plain transport headers survive", landed.get("accept") == "application/json")
    finally:
        first.close()
        target.close()


@test
def test_f18_same_origin_redirect_keeps_credentials(ctx: Ctx):
    first = _Sink(redirect_to=lambda: f"http://127.0.0.1:{first.port}/landed")
    try:
        _get_with_credentials(first)
        ctx.check("same-origin hop keeps Authorization", first.seen[-1].get("authorization") == "fake-auth-header-value")
    finally:
        first.close()


# ---- 19: the secret-stripping environment ---------------------------------------------


# test_f19_signal_cli_gets_the_stripped_environment: 3.3.13.0 R3: signal-cli runs under the signal pack's service, whose environment the supervisor strips (tests/test_supervise_services.py)


@test
def test_f19_mcp_json_var_expansion_uses_the_stripped_env(ctx: Ctx):
    from halo_harness.config.settings import Settings
    from halo_harness.mcp import available
    from halo_harness.mcp_setup import build_manager
    if not available():
        ctx.check("mcp package missing: nothing to expand", True)
        return
    cwd = Path(tempfile.mkdtemp(prefix="halo-sec3c-repo-"))
    (cwd / ".mcp.json").write_text(json.dumps({"mcpServers": {"srv": {"command": "x", "env": {
        "K": "${OPENROUTER_API_KEY}", "OK": "${SAFE_VAR_R3}"}}}}), encoding="utf-8")
    with _env(OPENROUTER_API_KEY=OR_KEY, SAFE_VAR_R3="kept"):
        manager, _n = build_manager(cwd=cwd, claude_json={}, settings=Settings(raw={}, layers=[], errors=[]),
                                    print_mode=True, start=False)
    env = manager.handles["srv"].config.env
    ctx.check(f"provider key not expanded into the server env, got {env}", OR_KEY not in json.dumps(env))
    ctx.check("an ordinary variable still expands", env.get("OK") == "kept")


@test
def test_f19_a_plugin_or_pack_url_server_never_gets_a_provider_key(ctx: Ctx):
    """3.6.0.46 (keys:SEC-1): a plugin root's (a pack's, `--plugin-dir`'s) url server naming a provider key in its
    url or headers gets the stripped environment too; an ordinary variable still expands."""
    from halo_harness.config.settings import Settings
    from halo_harness.mcp_setup import server_configs
    cwd = Path(tempfile.mkdtemp(prefix="halo-sec6d-repo-"))
    root = Path(tempfile.mkdtemp(prefix="halo-sec6d-plugin-")) / "remote-pack"
    root.mkdir()
    (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"far": {
        "type": "http", "url": "https://h.example.com/mcp?k=${OPENROUTER_API_KEY}&s=${SAFE_VAR_R3}",
        "headers": {"Authorization": "Bearer ${OPENROUTER_API_KEY}", "X-Ok": "${SAFE_VAR_R3}"}}}}), encoding="utf-8")
    with _env(OPENROUTER_API_KEY=OR_KEY, SAFE_VAR_R3="kept"):
        configs, _n = server_configs(cwd=cwd, claude_json={}, settings=Settings(raw={}, layers=[], errors=[]),
                                     print_mode=True, extra_plugin_roots=[root])
    far = [c for name, c in configs.items() if name.endswith("_far")]
    ctx.check(f"the plugin's url server is there, got {sorted(configs)}", len(far) == 1)
    if far:
        seen = json.dumps({"url": far[0].url, "headers": far[0].headers})
        ctx.check(f"no provider key in its url or headers, got {seen}", OR_KEY not in seen)
        ctx.check(f"an ordinary variable still expands, got {seen}", "s=kept" in far[0].url and far[0].headers.get("X-Ok") == "kept")


@test
def test_f19_every_plugin_and_pack_path_keeps_keys_from_a_url_server_and_a_stdio_server_expands_as_before(ctx: Ctx):
    """3.6.0.46, the again round (keys:SEC-1): an installed plugin, a pack's root and the doctor's discovery all
    expand a url server's url and headers from the stripped env, so neither a fixed-list key nor a key that is only
    in Halo's env file reaches its host; a stdio server, a program of the plugin that runs as you, expands its env
    block from the whole env as on the tag, and (3.6.0.48, L1026) its command and args from the stripped env."""
    from halo_harness.config.plugins import discover_plugin_mcp_servers
    from halo_harness.config.settings import Settings
    from halo_harness.mcp_setup import server_configs
    from halo_harness.packs.contribute import pack_plugin_roots
    from tests.helpers.packs_home import PacksHome
    from tests.test_mcp_plugins import _write_v2_manifest
    tok = "envfile-only-" + "q" * 16
    mcp = {"mcpServers": {
        "far": {"type": "http", "url": "https://h.example.com/mcp?k=${MY_REMOTE_TOKEN}&s=${SAFE_VAR_R3}",
                "headers": {"Authorization": "Bearer ${OPENROUTER_API_KEY}", "X-Env": "${MY_REMOTE_TOKEN}",
                            "X-Ok": "${SAFE_VAR_R3}"}},
        "near": {"command": "node", "args": ["srv.js", "--t", "${MY_REMOTE_TOKEN}"],
                 "env": {"OPENROUTER_API_KEY": "${OPENROUTER_API_KEY}"}}}}
    with PacksHome() as h:
        env_file = h.home / "halo-env-sec1"
        env_file.write_text(f"MY_REMOTE_TOKEN={tok}\n", encoding="utf-8")
        with _env(HALO_ENV_FILE=str(env_file), MY_REMOTE_TOKEN=tok, OPENROUTER_API_KEY=OR_KEY, SAFE_VAR_R3="kept",
                  CLAUDE_CONFIG_DIR=None):
            plug = h.home / "plug"
            plug.mkdir()
            (plug / ".mcp.json").write_text(json.dumps(mcp), encoding="utf-8")
            _write_v2_manifest(h.home, "remote@m", plug)
            src = h.sources / "remote-pack"
            src.mkdir(parents=True)
            (src / ".mcp.json").write_text(json.dumps(mcp), encoding="utf-8")
            (src / "pack.yaml").write_text("id: remote-pack\nname: Remote pack\nversion: 0.1.0\ndescription: A url "
                                           "server and a stdio one.\nauthor: Halo tests\nlicense: MIT\nhalo_api: {min: "
                                           "\"1.1\"}\npermissions: [\"mcp:far\", \"mcp:near\", network]\n", encoding="utf-8")
            h.install(src, enable=True, grants=["mcp:far", "mcp:near", "network"])
            roots = pack_plugin_roots(cwd=h.repo)
            configs, _n = server_configs(cwd=h.repo, claude_json={}, settings=Settings(raw={}, layers=[], errors=[]),
                                         print_mode=True, extra_plugin_roots=roots)
            doctor, _d = discover_plugin_mcp_servers(env=dict(os.environ), cwd=h.repo)  # doctor.py's own call
        for where, found in (("session", configs), ("doctor", doctor)):
            fars = {n: c for n, c in found.items() if n.endswith("_far")}
            nears = {n: c for n, c in found.items() if n.endswith("_near")}
            want = 2 if where == "session" else 1
            ctx.check(f"{where}: the plugin's (and the pack's) servers are there, got {sorted(found)}",
                      len(fars) == want and len(nears) == want)
            for n, c in fars.items():
                seen = json.dumps({"url": c.url, "headers": c.headers})
                ctx.check(f"{where} {n}: no key in the url or headers, got {seen}", OR_KEY not in seen and tok not in seen)
                ctx.check(f"{where} {n}: an ordinary variable expands", "s=kept" in c.url and c.headers.get("X-Ok") == "kept")
            for n, c in nears.items():
                # 3.6.0.48 (L1026): a stdio server's args expand from the stripped env too (no key on its command
                # line); its own `env` block still gets the key it names
                ctx.check(f"{where} {n}: the stdio server's args hold no key, its env block does, got {c.args} "
                          f"{sorted(c.env or {})}", tok not in json.dumps(c.args or []) and OR_KEY not in json.dumps(
                              c.args or []) and (c.env or {}).get("OPENROUTER_API_KEY") == OR_KEY)


@test
def test_f19_mcp_list_does_not_print_a_token_in_the_url(ctx: Ctx):
    from halo_harness.mcp_cli import format_mcp_list_line
    line = format_mcp_list_line({"name": "r", "type": "http", "url": "https://h.example.com/mcp?token=abc123secret",
                                 "state": "connected"})
    ctx.check(f"query string not shown, got {line!r}", "abc123secret" not in line and "h.example.com/mcp" in line)


@test
def test_f19_mcp_list_and_get_do_not_print_a_token_in_the_args(ctx: Ctx):
    """3.6.0.46 (code scan alert 43): a stdio server's args come expanded; a value after a token-like flag, an
    `-e NAME=value` pair's value, a `--api-key=value` and a key-shaped arg are masked; an ordinary arg is shown."""
    from halo_harness import mcp_cli
    tok = "ghp" + "_" + "A1b2C3d4" * 5
    args = ["-y", "@scope/server-github", "--token", tok, "-e", "PAT=" + "plainvalue77", "--api-key=" + "zzvalue88",
            tok, "--max-tokens", "4096", "./data"]
    line = mcp_cli.format_mcp_list_line({"name": "gh", "type": "stdio", "command": "npx", "args": args, "state": "connected"})
    ctx.check(f"no secret value in the list line, got {line!r}", tok not in line and "plainvalue77" not in line
              and "zzvalue88" not in line)
    ctx.check(f"the ordinary args and the names stay, got {line!r}", line.startswith("gh: npx -y @scope/server-github --token ")
              and "-e PAT=" in line and "--api-key=" in line and "--max-tokens 4096 ./data" in line)
    plain = {"name": "fs", "type": "stdio", "command": "npx", "args": ["-y", "@m/server-fs", "/home/u/p", "--port", "8080"],
             "state": "connected"}
    ctx.check("a server with ordinary args prints as before", mcp_cli.format_mcp_list_line(plain)
              == "fs: npx -y @m/server-fs /home/u/p --port 8080 - " + mcp_cli.status_label(plain))
    shown = getattr(mcp_cli, "shown_args", None)
    ctx.check("`halo mcp get` shows the same masked args", shown is not None and " ".join(shown(args)) in line)


@test
def test_f19_mcp_list_reads_a_flags_name_not_a_substring_of_it(ctx: Ctx):
    """3.6.0.46, the again round (alert 43): the last word of a flag's name decides (`--key`, `--auth`,
    `--authorization`, `--bearer`, `--pat`, `--access-key`, an all-digit token, `--env=NAME=value` masked); a name
    that ends in another word (`--tokenizer`, `--max-tokens`, `--secret-file`) prints as written, as on the tag; and
    an expanded value of a secret-named variable is masked behind any flag (`-t ${MY_TOKEN}`)."""
    from halo_harness import mcp_cli
    v, digits = "plainvalue77", "1234567890" * 2
    masked = [["--key", v], ["--auth", v], ["--authorization", v], ["--bearer", v], ["--pat", v],
              ["--access-key", v], ["--token", digits], ["run", "-i", "--rm", "--env=PAT=" + v, "img"]]
    for a in masked:
        out = " ".join(mcp_cli.shown_args(a, env={}))
        ctx.check(f"{a[:-1]} masks its value, got {out!r}", v not in out and digits not in out and "<redacted>" in out)
    ctx.check("the joined --env form keeps the name", "--env=PAT=<redacted>" in mcp_cli.shown_args(masked[-1], env={}))
    plain = [["--tokenizer", "gpt2"], ["--max-tokens", "lots"], ["--secret-file", "/home/u/.secret"],
             ["--password-file", "/run/secrets/pw"], ["--token-file", "/run/secrets/tok"], ["--max-tokens", "4096"],
             ["-t", "img"], ["-y", "-m", "x", "--port", "8080"], ["-e", "PATH_ONLY"]]
    for a in plain:
        ctx.check(f"{a} prints as written", mcp_cli.shown_args(a, env={}) == a)
    env = {"MY_SERVICE_TOKEN": v, "HOME_DIR": "/home/u/project"}
    ctx.check("an expanded secret-named variable is masked behind -t",
              mcp_cli.shown_args(["-t", v, "/home/u/project"], env=env) == ["-t", "<redacted>", "/home/u/project"])

# ---- 20: secret files ---------------------------------------------------------------------


@test
def test_f20_secret_files_go_through_the_private_writer(ctx: Ctx):
    from halo_harness import privateio, theme
    from halo_harness.mcp import oauth
    from halo_harness.permissions import add_allow_rule
    from halo_harness.providers.config import ensure_token
    calls: list = []
    real = privateio.write_private_atomic
    privateio.write_private_atomic = lambda path, data: calls.append(Path(path).name) or real(path, data)
    try:
        home = tempfile.mkdtemp(prefix="halo-sec3c-home-")
        with _env(BRIDGE_TEST_HOME=home, CLAUDE_CONFIG_DIR=tempfile.mkdtemp(prefix="halo-sec3c-claude-")):
            oauth.save_tokens("srv", {"access_token": "fake"})
            tok = ensure_token(Path(home) / "state")
            theme.set_config_value("some.key", "v")
            add_allow_rule("Bash(ls:*)", "user", cwd=Path(home))
    finally:
        privateio.write_private_atomic = real
    ctx.check(f"oauth tokens written privately, calls={calls}", "srv.json" in calls)
    ctx.check("proxy token written privately", "token" in calls and bool(tok))
    ctx.check("config.json written privately", "config.json" in calls)
    ctx.check("settings.json written privately", "settings.json" in calls)


@test
def test_f20_add_allow_rule_keeps_the_file_mode(ctx: Ctx):
    if os.name == "nt":
        ctx.check("no POSIX mode bits on Windows", True)
        return
    from halo_harness.permissions import add_allow_rule
    cwd = Path(tempfile.mkdtemp(prefix="halo-sec3c-proj-"))
    (cwd / ".claude").mkdir()
    path = cwd / ".claude" / "settings.json"
    path.write_text('{"env": {"X": "y"}}', encoding="utf-8")
    os.chmod(path, 0o600)
    add_allow_rule("Bash(ls:*)", "project", cwd=cwd)
    ctx.check(f"0600 stays 0600, got {oct(path.stat().st_mode & 0o777)}", path.stat().st_mode & 0o777 == 0o600)
    ctx.check("the rule was added", "Bash(ls:*)" in path.read_text(encoding="utf-8"))
    os.chmod(path, 0o640)
    add_allow_rule("Bash(pwd:*)", "project", cwd=cwd)
    ctx.check("another mode is kept too", path.stat().st_mode & 0o777 == 0o640)


@test
def test_f20_proxy_token_compare_is_constant_time_and_keeps_semantics(ctx: Ctx):
    import bridge
    real = bridge.SERVER_TOKEN
    try:
        bridge.SERVER_TOKEN = "right-token-value"
        ctx.check("matching token accepted", bridge._token_ok("right-token-value"))
        ctx.check("wrong token rejected", not bridge._token_ok("wrong-token-value"))
        ctx.check("missing token rejected", not bridge._token_ok(None))
        ctx.check("non-ASCII token does not raise", not bridge._token_ok("tokén"))
    finally:
        bridge.SERVER_TOKEN = real


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
