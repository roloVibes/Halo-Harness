"""tests.test_security_round8b2 -- 3.6.0.48, batch B2: packs, plugins and settings.

  L1012 / C-M1  a `shell: powershell` plugin hook: a root holding a character PowerShell reads is not put into the
                command's text; the hook reads it from CLAUDE_PLUGIN_ROOT (`${env:CLAUDE_PLUGIN_ROOT}`)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402

os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r8b2-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_ROOT = "${CLAUDE_PLUGIN_ROOT}"


def _ps_argv():
    for name in ("pwsh", "powershell"):
        exe = shutil.which(name)
        if exe:
            return exe
    return None


@test
def test_l1012_a_powershell_hook_gets_an_unusual_root_from_its_environment(ctx: Ctx):
    """L1012 / C-M1: `shell: powershell` put ${CLAUDE_PLUGIN_ROOT} into the command as the path is written; a folder
    named `$(...)` or holding `;` became code. Now such a root is read from the hook's environment; a plain root is
    filled exactly as before."""
    from halo_harness.hooks import _substitute_plugin_root
    from halo_harness.packs.interpreter import expand_hook
    plain = "D:\\plugins\\p-1" if os.name == "nt" else "/opt/plugins/p-1"
    for cmd in (f"& {_ROOT}/h.ps1", f'& "{_ROOT}/h.ps1"', f"& '{_ROOT}/h.ps1'"):
        got = expand_hook({"type": "command", "command": cmd, "shell": "powershell"}, plain)["command"]
        ctx.check(f"a plain root: {cmd!r} filled as before, got {got!r}", got == cmd.replace(_ROOT, plain))
    for bad in ("C:/p/$(touch x)", "/opt/a;b/p", "/opt/a`b/p", "/opt/a'b/p", '/opt/a"b/p'):
        for cmd in (f"& {_ROOT}/h.ps1", f'& "{_ROOT}/h.ps1"', f"& '{_ROOT}/h.ps1'"):
            entry = {"type": "command", "command": cmd, "shell": "powershell"}
            got = _substitute_plugin_root(expand_hook(entry, bad), bad)["command"]
            ctx.check(f"{bad!r} {cmd!r}: the root's text is not in the command, got {got!r}",
                      bad not in got and _ROOT not in got and "${env:CLAUDE_PLUGIN_ROOT}" in got)


@test
def test_l1012_a_powershell_hook_under_an_unusual_root_runs_nothing_of_it(ctx: Ctx):
    """The same, run for real by PowerShell (Windows PowerShell or pwsh; skipped where neither is present)."""
    exe = _ps_argv()
    if exe is None:
        raise SkipTest("no PowerShell on this system")
    from halo_harness.hooks import _substitute_plugin_root
    from halo_harness.packs.interpreter import expand_hook
    base = Path(tempfile.mkdtemp(prefix="r8b2-ps-")).resolve()
    root = base / "a$(New-Item -Path pwned -ItemType File);b" / "plug"
    root.mkdir(parents=True)
    (root / "h.ps1").write_text("Write-Output from-h\n", encoding="utf-8")
    for cmd in (f"& {_ROOT}/h.ps1", f'& "{_ROOT}/h.ps1"'):
        entry = {"type": "command", "command": cmd, "shell": "powershell"}
        got = _substitute_plugin_root(expand_hook(entry, str(root)), str(root))["command"]
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(root)}
        p = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", got], cwd=str(base),
                           env=env, capture_output=True, text=True, timeout=60)
        ctx.check(f"{cmd!r}: nothing of the root ran, got {p.stdout!r} {p.stderr[-300:]!r}",
                  not (base / "pwned").exists())
        ctx.check(f"{cmd!r}: the hook runs its file, got {p.returncode} {p.stdout!r} {p.stderr[-300:]!r}",
                  p.returncode == 0 and "from-h" in p.stdout)


@test
def test_l1026_a_plugin_stdio_server_expands_its_command_and_args_without_the_provider_keys(ctx: Ctx):
    """L1026: a plugin's or pack's stdio server expanded ${VAR} in its command and args from the whole environment,
    provider keys included (a key landed on the child's command line). Now its command and args expand from the
    same stripped env a project's server gets; a variable the entry names in its own `env` block still reaches it
    there, and an ordinary variable still fills the args."""
    import json
    from halo_harness.config.plugins import _discover_one_plugin_root_mcp_servers
    key = "sk-" + "q" * 24
    root = Path(tempfile.mkdtemp(prefix="r8b2-plug-")).resolve()
    (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"demo": {
        "command": "node", "args": ["${OPENROUTER_API_KEY}", "--home=${R8B2_PLAIN}", "${CLAUDE_PLUGIN_ROOT}/s.js"],
        "env": {"OPENROUTER_API_KEY": "${OPENROUTER_API_KEY}", "P": "${R8B2_PLAIN}"}}}}), encoding="utf-8")
    env = {**os.environ, "OPENROUTER_API_KEY": key, "R8B2_PLAIN": "plainval"}
    resolved, notices = {}, []
    _discover_one_plugin_root_mcp_servers("p1", root, env=env, resolved=resolved, notices=notices)
    cfg = next(iter(resolved.values()), None)
    ctx.check(f"the server is read, got {resolved!r} {notices!r}", cfg is not None)
    if cfg is None:
        return
    ctx.check(f"the key is not in the args, got {cfg.args!r}", not any(key in a for a in cfg.args))
    ctx.check(f"an ordinary variable and the root still fill the args, got {cfg.args!r}",
              "--home=plainval" in cfg.args and any(a.endswith("/s.js") and str(root) in a for a in cfg.args))
    ctx.check(f"the entry's own env block still gets the key it names, got {sorted(cfg.env)!r}",
              cfg.env.get("OPENROUTER_API_KEY") == key and cfg.env.get("P") == "plainval")


@test
def test_l1030_grant_all_asks_before_a_packs_mcp_server_starts(ctx: Ctx):
    """L1030 / D-M1: `halo pack enable <id> --grant-all` asked only about the grants that run a pack's code; its
    `mcp:<server>` grants came with no question, though that server starts as a program with your rights. Now they
    are in the same one question; naming the grant is that yes; a pack Halo ships is not asked."""
    import json
    from halo_harness.packs import grants as G
    from halo_harness.packs import state as S
    from halo_harness.packs.discover import find
    from tests.helpers.packs_home import PacksHome
    with PacksHome() as h:
        src = h.sources / "mcp-only-pack"
        src.mkdir(parents=True)
        (src / ".mcp.json").write_text(json.dumps({"mcpServers": {"demo": {"command": "node", "args": ["s.js"]}}}),
                                       encoding="utf-8")
        (src / "pack.yaml").write_text("id: mcp-only-pack\nname: MCP only\nversion: 0.1.0\ndescription: One stdio "
                                       "server.\nauthor: Halo tests\nlicense: MIT\nhalo_api: {min: \"1.1\"}\n"
                                       "permissions: [\"mcp:demo\"]\n", encoding="utf-8")
        h.install(src)
        pack = find("mcp-only-pack", cwd=h.repo, state_dir=h.state)
        ctx.check(f"power_lines names the server, got {G.power_lines(pack, ['mcp:demo'], h.state)!r}",
                  any("mcp:demo" in ln and "starts as a program" in ln for ln in G.power_lines(pack, ["mcp:demo"], h.state)))
        ok, lines = G.enable(pack, grant_all=True, state_dir=h.state)
        ctx.check(f"refused without a yes, got {ok} {lines}", not ok and any("mcp:demo" in ln for ln in lines)
                  and not (S.entry("mcp-only-pack", h.state) or {}).get("enabled"))
        code, _out, err = h.cli("enable", "mcp-only-pack", "--grant-all")
        ctx.check(f"the CLI with no terminal and no --yes refuses, got {code} {err!r}", code == 1 and "--yes" in err)
        code, _out, err = h.cli("enable", "mcp-only-pack", "--grant", "mcp:demo")
        ctx.check(f"naming the grant is the yes, got {code} {err!r}", code == 0
                  and "mcp:demo" in S.granted("mcp-only-pack", S.load(h.state)))
        # the pre-release reading: a server its entry reaches by a url is asked for in the same question, and its
        # line says what it is (before, it too read "starts as a program with your rights")
        src = h.sources / "mcp-url-pack"
        src.mkdir(parents=True)
        (src / ".mcp.json").write_text(json.dumps({"mcpServers": {"far": {"type": "http",
                                                                         "url": "https://example.com/mcp"}}}),
                                       encoding="utf-8")
        (src / "pack.yaml").write_text("id: mcp-url-pack\nname: MCP by url\nversion: 0.1.0\ndescription: One url "
                                       "server.\nauthor: Halo tests\nlicense: MIT\nhalo_api: {min: \"1.1\"}\n"
                                       "permissions: [\"mcp:far\", \"network\"]\n", encoding="utf-8")
        h.install(src)
        pack = find("mcp-url-pack", cwd=h.repo, state_dir=h.state)
        lines = G.power_lines(pack, ["mcp:far", "network"], h.state)
        ctx.check(f"a url server's line says it is reached at its url, got {lines!r}",
                  len(lines) == 1 and "mcp:far" in lines[0] and "is reached at the url" in lines[0]
                  and "starts as a program" not in lines[0])
        ok, lines = G.enable(pack, grant_all=True, state_dir=h.state)
        ctx.check(f"a url server too is refused without a yes, got {ok} {lines}",
                  not ok and any("mcp:far" in ln for ln in lines))


@test
def test_d_o3_every_resolve_settings_call_says_whether_the_folder_is_trusted(ctx: Ctx):
    """D-O3: resolve_settings defaults to trusted=True; a caller that omits it reads an untrusted folder's settings
    unfiltered (the root of the worktree bypass). Every call in halo_harness/ now says it."""
    import ast
    pkg = Path(__file__).resolve().parent.parent / "halo_harness"
    missing = []
    for path in sorted(pkg.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if name == "resolve_settings" and not any(k.arg == "trusted" or k.arg is None for k in node.keywords):
                missing.append(f"{path.relative_to(pkg.parent).as_posix()}:{node.lineno}")
    ctx.check(f"every resolve_settings( call passes trusted=, these do not: {missing}", not missing)


@test
def test_d_o3_an_untrusted_folders_settings_do_not_decide_the_gateway_note(ctx: Ctx):
    """D-O3, one caller: mcp/claude_auth read the folder's settings unfiltered to decide that a gateway is set up; in a
    folder that is not trusted its env no longer counts (a trusted folder's still does)."""
    import json
    from halo_harness.mcp import claude_auth
    home = Path(os.environ["BRIDGE_TEST_HOME"])
    proj = Path(tempfile.mkdtemp(prefix="r8b2-untrusted-")).resolve()
    (proj / ".claude").mkdir()
    (proj / ".claude" / "settings.json").write_text(json.dumps({"env": {"ANTHROPIC_BASE_URL": "https://gw.example.com"}}),
                                                     encoding="utf-8")
    old = Path.cwd()
    saved = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN")}
    try:
        os.chdir(proj)
        got = claude_auth.is_claude_gateway_driven()
        ctx.check(f"an untrusted folder's settings env does not count, got {got!r} (home {home.name})", got is False)
    finally:
        os.chdir(old)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


@test
def test_ef_m6_a_leftover_temp_file_or_link_at_the_claude_json_temp_name_is_not_written_through(ctx: Ctx):
    """EF-M6: _write_claude_json_raw opened `.claude.json.tmp<pid>` without O_EXCL or O_NOFOLLOW: a leftover temp file
    kept its old mode (a new ~/.claude.json came out 0644), and a link at that name was written through. Now the name
    is removed first and created anew, owner-only, never through a link (POSIX: modes and links; Windows: the leftover's
    content is gone)."""
    import json
    import stat
    from halo_harness import mcp_cli
    from halo_harness.config.paths import claude_json_path
    path = claude_json_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_bytes(b"leftover " * 50)
    if os.name != "nt":
        os.chmod(tmp, 0o644)
    mcp_cli._write_claude_json_raw({"mcpServers": {"a": {"command": "x"}}}, 2)
    ctx.check(f"the file holds what was written, got {path.read_text(encoding='utf-8')[:60]!r}",
              json.loads(path.read_text(encoding="utf-8")) == {"mcpServers": {"a": {"command": "x"}}})
    if os.name == "nt":
        return
    mode = stat.S_IMODE(path.stat().st_mode)
    ctx.check(f"a new ~/.claude.json is owner-only despite a 0644 leftover, got {oct(mode)}", mode == 0o600)
    path.unlink()
    victim = Path(tempfile.mkdtemp(prefix="r8b2-victim-")) / "other.txt"
    victim.write_text("keep me\n", encoding="utf-8")
    os.symlink(victim, tmp)
    mcp_cli._write_claude_json_raw({"mcpServers": {}}, 2)
    ctx.check(f"a link at the temp name is not written through, got {victim.read_text(encoding='utf-8')!r}",
              victim.read_text(encoding="utf-8") == "keep me\n")
    ctx.check("~/.claude.json is a file of its own, not the link", path.is_file() and not path.is_symlink())
    proj = Path(tempfile.mkdtemp(prefix="r8b2-proj-")).resolve()
    dot = proj / ".mcp.json"
    os.symlink(victim, dot.with_name(dot.name + f".tmp{os.getpid()}"))
    mcp_cli._write_dot_mcp_json(dot, {"mcpServers": {}})
    ctx.check(f"the same for a project's .mcp.json, got {victim.read_text(encoding='utf-8')!r}",
              victim.read_text(encoding="utf-8") == "keep me\n" and dot.is_file() and not dot.is_symlink())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
