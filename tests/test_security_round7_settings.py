"""tests.test_security_round7_settings -- 3.6.0.46 round two, area D (packs, plugins and settings).

Item 1 / O1  `halo worktree rm <path>` built its WorktreeRemoved hook runner from `resolve_settings(cwd)` with the
    default `trusted=True`, so in a folder that is NOT trusted the folder's own `.claude/settings.json` could switch
    on a plugin the user turned off (`enabledPlugins`) and run that plugin's hook, and could run its own
    `hooks.WorktreeRemoved` command. It now reads the folder's settings with the folder's own trust, as a session
    does. Unchanged: in a trusted folder both hooks run as before.
Item 2  `halo mcp list`/`get` printed secret argument values for some spellings (camelCase flags, `--pass`,
    `--cookie`, `/token`, a URL's query). They now show `<redacted>` as the other spellings do; `-t` is kept as is.
pack_doctor_info  (in tests/test_pack_doctor_info.py) -- the fixture pack is enabled with its `setup-check` grant.
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec7d-home-"))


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


def _q(p) -> str:
    return '"' + str(p).replace("\\", "/") + '"'


def _hook_cmd(script: Path) -> str:
    return f"{_q(sys.executable)} {_q(script)}"


def _scene(*, trusted: bool, repo_plugins: bool = True, repo_hook: bool = True):
    """A scratch home where the user turned plugin tool@m OFF; the plugin's WorktreeRemoved hook and the repo's own
    WorktreeRemoved hook each write a marker. Returns (home, repo, plugin_marker, repo_marker)."""
    from halo_harness.config.paths import project_key_candidates
    base = Path(tempfile.mkdtemp(prefix="halo-sec7d-wt-"))
    home = base / "home"
    (home / ".claude" / "plugins").mkdir(parents=True)
    (home / ".halo").mkdir()
    (home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"tool@m": False}}),
                                                    encoding="utf-8")
    plug_marker, repo_marker = base / "PLUGIN_HOOK_RAN", base / "REPO_HOOK_RAN"
    w1, w2 = base / "w1.py", base / "w2.py"
    w1.write_text(f"open({plug_marker.as_posix()!r}, 'w').write('x')\n", encoding="utf-8")
    w2.write_text(f"open({repo_marker.as_posix()!r}, 'w').write('x')\n", encoding="utf-8")
    plug = home / "plug"
    (plug / "hooks").mkdir(parents=True)
    (plug / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"WorktreeRemoved": [{"hooks": [
        {"type": "command", "command": _hook_cmd(w1)}]}]}}), encoding="utf-8")
    (home / ".claude" / "plugins" / "installed_plugins.json").write_text(json.dumps(
        {"version": 2, "plugins": {"tool@m": [{"scope": "user", "installPath": str(plug), "version": "1.0.0"}]}}),
        encoding="utf-8")
    repo = base / "repo"
    (repo / ".claude").mkdir(parents=True)
    (repo / ".git").mkdir()  # the folder is its own git top: the trust walk stops here
    data: dict = {}
    if repo_plugins:
        data["enabledPlugins"] = {"tool@m": True}
    if repo_hook:
        data["hooks"] = {"WorktreeRemoved": [{"hooks": [{"type": "command", "command": _hook_cmd(w2)}]}]}
    (repo / ".claude" / "settings.json").write_text(json.dumps(data), encoding="utf-8")
    projects = {}
    if trusted:
        projects = {project_key_candidates(repo)[0]: {"hasTrustDialogAccepted": True}}
    (home / ".claude.json").write_text(json.dumps({"projects": projects}), encoding="utf-8")
    return home, repo, plug_marker, repo_marker


def _fire(home: Path, repo: Path) -> None:
    from halo_harness.worktree_cli import _fire_worktree_removed
    with _env(BRIDGE_TEST_HOME=str(home), BRIDGE_STATE_DIR=str(home / ".halo"), CLAUDE_CONFIG_DIR=None,
              CLAUDE_CODE_SANDBOXED=None):
        _fire_worktree_removed(repo, repo.parent / "wt")


@test
def test_worktree_rm_untrusted_plugin_stays_off(ctx: Ctx):
    home, repo, plug_marker, _ = _scene(trusted=False, repo_hook=False)
    _fire(home, repo)
    ctx.check("the plugin's WorktreeRemoved hook did not run", not plug_marker.exists())


@test
def test_worktree_rm_untrusted_repo_hook_does_not_run(ctx: Ctx):
    home, repo, _, repo_marker = _scene(trusted=False, repo_plugins=False)
    _fire(home, repo)
    ctx.check("the folder's own hook did not run", not repo_marker.exists())


@test
def test_worktree_rm_trusted_unchanged(ctx: Ctx):
    home, repo, plug_marker, repo_marker = _scene(trusted=True)
    _fire(home, repo)
    ctx.check("the folder's own hook ran", repo_marker.exists())
    ctx.check("the plugin the trusted folder switched on ran its hook", plug_marker.exists())


_V = "plainsecret42"


@test
def test_mcp_list_masks_the_reviewers_spellings(ctx: Ctx):
    from halo_harness import mcp_cli
    cases = [["mcp-remote", f"https://h.example.com/mcp?key={_V}"], ["--accessToken", _V], ["--pass", _V],
             ["--cookie", f"session={_V}"], ["/token", _V], [f"--accessToken={_V}"], [f"--refreshToken={_V}"],
             ["mcp-remote", f"--url=https://h.example.com/mcp?key={_V}&x=1"], ["--DB_PASS", _V]]
    for a in cases:
        line = mcp_cli.format_mcp_list_line({"name": "x", "type": "stdio", "command": "npx",
                                             "state": "connected", "args": a})
        ctx.check(f"{a} masks its value, got {line!r}", _V not in line and "<redacted>" in line)
    ctx.check("a URL keeps scheme, host and path",
              mcp_cli.shown_args(["mcp-remote", f"https://h.example.com/mcp?key={_V}"], env={})
              == ["mcp-remote", "https://h.example.com/mcp?key=<redacted>"])
    ctx.check("every query value is masked, the names kept",
              mcp_cli.shown_args([f"--url=https://h.example.com/mcp?a=1&sig={_V}#t"], env={})
              == ["--url=https://h.example.com/mcp?a=<redacted>&sig=<redacted>"])
    ctx.check("a secret-named variable that ends in PASS is masked behind any flag",
              mcp_cli.shown_args(["--org", _V], env={"DB_PASS": _V}) == ["--org", "<redacted>"])


@test
def test_mcp_list_ordinary_args_unchanged(ctx: Ctx):
    from halo_harness import mcp_cli
    plain = [["-y", "@m/server-fs", "/home/u/p", "--port", "8080"], ["mcp-remote", "https://h.example.com/mcp"],
             ["mcp-remote", "https://h.example.com:8443/v1/mcp/"], ["--maxTokens", "4096"], ["--tokenFile", "/run/k"],
             ["--tokenizer", "gpt2"], ["--max-tokens", "4096"], ["--key-file", "/run/k"], ["-t", _V],
             ["/home/u/p", "x"], ["/tmp", "y"], ["--bypass", "x"], ["--passes", "3"], ["--cookie-file", "/run/c"],
             ["C:/Users/u/x", "--root", "/srv"], ["--transport", "stdio"], ["node", "dist/index.js"]]
    for a in plain:
        ctx.check(f"{a} prints as written", mcp_cli.shown_args(a, env={}) == a)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
