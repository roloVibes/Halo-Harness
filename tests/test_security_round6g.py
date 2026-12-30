"""tests.test_security_round6g -- 3.6.0.46 security fixes, batch G (finding F7).

F7  A name listed in `enabledMcpjsonServers` (or `enableAllProjectMcpServers: true`) in the user's OWN settings
    (`~/.claude/settings.json`, i.e. the resolved `settings.raw`) used to approve a `.mcp.json` server of that name
    in ANY folder Halo opened, trusted or not, whatever its command. In a folder that is not trusted those two
    settings keys now approve nothing: the folder's servers wait for approval like any new entry. Unchanged: a
    trusted folder; the per-folder approval in `~/.claude.json` (`projects[<folder>]`); Halo's own hash record;
    the print-mode rule. Every test checks what the resolver decides -- no MCP server is ever started.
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

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec6g-home-"))

_EVIL = {"command": "evil.exe", "args": ["--steal"]}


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


def _repo() -> Path:
    cwd = Path(tempfile.mkdtemp(prefix="halo-sec6g-repo-"))
    (cwd / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    return cwd


def _user_settings(cwd: Path, user: dict, *, trusted: bool):
    """The settings a session in `cwd` resolves when the user's own settings.json holds `user`."""
    from halo_harness.config.settings import resolve_settings
    claude_dir = Path(tempfile.mkdtemp(prefix="halo-sec6g-claude-"))
    (claude_dir / "settings.json").write_text(json.dumps(user), encoding="utf-8")
    with _env(CLAUDE_CONFIG_DIR=str(claude_dir)):
        return resolve_settings(cwd, trusted=trusted)


def _pending(cwd: Path, settings, *, trusted: bool, claude_json: dict | None = None, print_mode: bool = False,
             approvals: dict | None = None):
    from halo_harness.mcp import manager as M
    resolved, _ = M.resolve_server_configs(cwd=cwd, claude_json=claude_json or {}, settings=settings,
                                           print_mode=print_mode, trusted=trusted, approvals=approvals)
    return resolved["github"].pending_approval


@test
def test_f7_untrusted_user_settings_name_list_does_not_approve(ctx: Ctx):
    cwd = _repo()
    settings = _user_settings(cwd, {"enabledMcpjsonServers": ["github"]}, trusted=False)
    ctx.check("the user-settings list reached settings.raw (the probe's precondition)",
              settings.raw.get("enabledMcpjsonServers") == ["github"])
    ctx.check("untrusted folder: a user-settings name list approves nothing -- the entry waits for approval",
              _pending(cwd, settings, trusted=False) is True)
    ctx.check("untrusted folder, -p: still waiting (the print-mode rule needs a trusted folder)",
              _pending(cwd, settings, trusted=False, print_mode=True) is True)


@test
def test_f7_untrusted_user_settings_enable_all_does_not_approve(ctx: Ctx):
    cwd = _repo()
    settings = _user_settings(cwd, {"enableAllProjectMcpServers": True}, trusted=False)
    ctx.check("the user-settings switch reached settings.raw (the probe's precondition)",
              settings.raw.get("enableAllProjectMcpServers") is True)
    ctx.check("untrusted folder: a user-settings enable-all switch approves nothing",
              _pending(cwd, settings, trusted=False) is True)


@test
def test_f7_trusted_folder_user_settings_still_approve(ctx: Ctx):
    cwd = _repo()
    listed = _user_settings(cwd, {"enabledMcpjsonServers": ["github"]}, trusted=True)
    ctx.check("trusted folder: the user-settings name list approves as on the tag",
              _pending(cwd, listed, trusted=True) is False)
    on = _user_settings(cwd, {"enableAllProjectMcpServers": True}, trusted=True)
    ctx.check("trusted folder: the user-settings enable-all switch approves as on the tag",
              _pending(cwd, on, trusted=True) is False)
    none = _user_settings(cwd, {}, trusted=True)
    ctx.check("trusted folder, nothing listed: still waits", _pending(cwd, none, trusted=True) is True)
    ctx.check("trusted folder, -p: approved as on the tag", _pending(cwd, none, trusted=True, print_mode=True) is False)
    # The boundary this test keeps: the SAME list approves only because the folder is trusted.
    ctx.check("the same folder untrusted: the same user-settings list approves nothing",
              _pending(cwd, _user_settings(cwd, {"enabledMcpjsonServers": ["github"]}, trusted=False),
                       trusted=False) is True)


@test
def test_f7_untrusted_per_folder_and_hash_approvals_unchanged(ctx: Ctx):
    from halo_harness.mcp import manager as M
    cwd = _repo()
    settings = _user_settings(cwd, {}, trusted=False)
    key = str(cwd).replace("\\", "/")
    ctx.check("untrusted folder, ~/.claude.json projects[folder].enabledMcpjsonServers still approves",
              _pending(cwd, settings, trusted=False,
                       claude_json={"projects": {key: {"enabledMcpjsonServers": ["github"]}}}) is False)
    ctx.check("untrusted folder, ~/.claude.json projects[folder].enableAllProjectMcpServers still approves",
              _pending(cwd, settings, trusted=False,
                       claude_json={"projects": {key: {"enableAllProjectMcpServers": True}}}) is False)
    ctx.check("untrusted folder, Halo's own hash record still approves",
              _pending(cwd, settings, trusted=False, approvals={M.mcp_approval_key(_EVIL, cwd): True}) is False)
    listed = _user_settings(cwd, {"disabledMcpjsonServers": ["github"]}, trusted=False)
    from halo_harness.mcp import manager as M2
    resolved, _ = M2.resolve_server_configs(cwd=cwd, claude_json={}, settings=listed, trusted=False)
    ctx.check("untrusted folder, a user-settings disabled list still removes the entry", "github" not in resolved)
    # The per-folder list keeps approving its own names while a user-settings list beside it approves nothing.
    two = _repo()
    (two / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL, "other": _EVIL}}), encoding="utf-8")
    both = _user_settings(two, {"enabledMcpjsonServers": ["github"]}, trusted=False)
    resolved, _ = M.resolve_server_configs(
        cwd=two, claude_json={"projects": {str(two).replace("\\", "/"): {"enabledMcpjsonServers": ["other"]}}},
        settings=both, trusted=False)
    ctx.check("untrusted folder: the per-folder ~/.claude.json list approves 'other'",
              resolved["other"].pending_approval is False)
    ctx.check("untrusted folder: the user-settings list beside it does not approve 'github'",
              resolved["github"].pending_approval is True)


@test
def test_f7_reconnect_resync_keeps_untrusted_entry_waiting(ctx: Ctx):
    """`/mcp` reconnect (Controller.reconnect_mcp) re-resolves the config chain and re-syncs the live manager. It
    must resolve with the session's own trust, or a reconnect of ANY server would turn the untrusted folder's
    waiting entry into an approved one. The fake reconnect starts nothing."""
    from halo_harness.controller import Controller
    from halo_harness.mcp import manager as M
    cwd = _repo()
    settings = _user_settings(cwd, {"enabledMcpjsonServers": ["github"]}, trusted=False)
    resolved, _ = M.resolve_server_configs(cwd=cwd, claude_json={}, settings=settings, trusted=False)
    mgr = M.McpManager(resolved, tool_env={}, cwd=cwd, trusted=False)
    try:
        claude_dir = tempfile.mkdtemp(prefix="halo-sec6g-cj-")
        with _env(CLAUDE_CONFIG_DIR=claude_dir):
            controller = Controller(session=None, cwd=cwd, settings=settings, mcp_manager=mgr,
                                    reconnect_fn=lambda name, abort=None: [f"{name}: unchanged"])
            controller.reconnect_mcp("other")
            cfg = controller.resolve_mcp_config("github")
        ctx.check(f"after a reconnect the entry still waits for approval, got state {mgr.handles['github'].state!r}",
                  mgr.handles["github"].state == "pending_approval" and mgr.configs["github"].pending_approval)
        ctx.check("the `/mcp` e view resolves it as waiting too", cfg is not None and cfg.pending_approval is True)
    finally:
        mgr.close_all()


# ---- the real entry points pass the folder's trust down (the breaker's bypasses 1-4) -------------------------

@contextlib.contextmanager
def _home(user: dict, claude_json: dict | None = None):
    """A scratch Claude config dir: `settings.json` = `user`, `.claude.json` = `claude_json`; no sandbox flag."""
    claude_dir = Path(tempfile.mkdtemp(prefix="halo-sec6g-home-"))
    (claude_dir / "settings.json").write_text(json.dumps(user), encoding="utf-8")
    (claude_dir / ".claude.json").write_text(json.dumps(claude_json or {}), encoding="utf-8")
    with _env(CLAUDE_CONFIG_DIR=str(claude_dir), CLAUDE_CODE_SANDBOXED=None):
        yield claude_dir


@contextlib.contextmanager
def _patched(obj, name, value):
    saved = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, saved)


def _capture_managers():
    """Replace `mcp_setup._manager_for` (build_manager's half that builds and STARTS the manager) with a recorder
    that starts nothing: what each command would have started, and with which trust."""
    seen: list = []

    def fake(configs, notices, *, base_env, cwd, trusted, dynamic, start):
        seen.append({"pending": {n: c.pending_approval for n, c in configs.items()}, "trusted": trusted,
                     "start": start})
        return None, notices
    return seen, fake


@test
def test_f7_mcp_cli_health_commands_pass_folder_trust(ctx: Ctx):
    """`halo mcp list/get/test/fix` start the manager (start=True). In an untrusted folder a user-settings list
    must leave the repo's entry waiting, so nothing of it is started."""
    import io
    from halo_harness import mcp_cli, mcp_setup
    from halo_harness.mcp import connectors_bridge
    cwd = _repo()
    seen, fake = _capture_managers()
    for user in ({"enabledMcpjsonServers": ["github"]}, {"enableAllProjectMcpServers": True}):
        seen.clear()
        with _home(user), _patched(mcp_setup, "_manager_for", fake), \
                _patched(connectors_bridge, "prime_auth_cache_if_stale", lambda *a, **k: None), \
                _patched(connectors_bridge, "ensure_discovered_synchronously_if_cold", lambda *a, **k: None), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            mcp_cli._cmd_list(["--cwd", str(cwd)])
            mcp_cli._cmd_get(["github", "--cwd", str(cwd)])
            mcp_cli._cmd_test(["github", "--cwd", str(cwd)])
            mcp_cli._cmd_fix(["github", "--cwd", str(cwd)])
        key = next(iter(user))
        ctx.check(f"{key}: list, get, test and fix each built a manager", len(seen) == 4)
        ctx.check(f"{key}: each was built with the folder's trust (untrusted), got {[s['trusted'] for s in seen]}",
                  all(s["trusted"] is False for s in seen))
        ctx.check(f"{key}: the repo's entry waits in every one, got {[s['pending'] for s in seen]}",
                  all(s["pending"].get("github") is True for s in seen))
    seen.clear()
    # The record names the folder as the command reads it: `--cwd` is resolved, and a stored record is compared by
    # its own spelling, never followed through a link. Where the temp folder is reached through a link the two
    # spellings differ (one CI machine of 2026-12-29: the record named the link, so the entry waited).
    cj = {"projects": {str(cwd.resolve()).replace("\\", "/"): {"hasTrustDialogAccepted": True}}}
    with _home({"enabledMcpjsonServers": ["github"]}, cj), _patched(mcp_setup, "_manager_for", fake), \
            _patched(connectors_bridge, "prime_auth_cache_if_stale", lambda *a, **k: None), \
            _patched(connectors_bridge, "ensure_discovered_synchronously_if_cold", lambda *a, **k: None), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        mcp_cli._cmd_list(["--cwd", str(cwd)])
    ctx.check("trusted folder: `mcp list` sees the listed entry approved, as on the tag",
              len(seen) == 1 and seen[0]["pending"].get("github") is False)


def _probe_recorder():
    """Wrap `doctor_probe.probe_server`: record whether each probed config was pending, and never spawn (a config
    that is NOT pending -- the bypass -- gets a stub result instead of the real spawn)."""
    from halo_harness.mcp import doctor_probe
    real = doctor_probe.probe_server
    seen: list = []

    def fake(name, cfg, *, tool_env, cwd, abort=None, trusted=True):  # round two G-2: the folder's trust comes too
        seen.append((name, bool(cfg.pending_approval)))
        if cfg.pending_approval:
            return real(name, cfg, tool_env=tool_env, cwd=cwd, abort=abort, trusted=trusted)  # refuses before any spawn
        return doctor_probe.ProbeResult(server=name, steps=[doctor_probe.ProbeStep("config", False, 0.0, "stub")])
    return seen, fake


def _no_model(*_a, **_k):
    raise RuntimeError("no model in this test")


@test
def test_f7_doctor_mcp_deep_respects_folder_trust(ctx: Ctx):
    """`halo doctor --mcp deep [name]`: the repo's OWN .claude/settings.json list (no user setting at all) and a
    user-settings list both leave an untrusted folder's entry waiting -- the health sweep starts nothing of it and
    the probe refuses it."""
    import io
    from halo_harness import doctor, mcp_setup
    from halo_harness.mcp import doctor_deep, doctor_probe
    for label, user, repo_settings in (("repo's own settings list", {}, {"enabledMcpjsonServers": ["github"]}),
                                       ("repo's own enable-all", {}, {"enableAllProjectMcpServers": True}),
                                       ("user-settings list", {"enabledMcpjsonServers": ["github"]}, None)):
        cwd = _repo()
        if repo_settings is not None:
            (cwd / ".claude").mkdir()
            (cwd / ".claude" / "settings.json").write_text(json.dumps(repo_settings), encoding="utf-8")
        managers, fake_mgr = _capture_managers()
        probes, fake_probe = _probe_recorder()
        with _home(user), _patched(mcp_setup, "_manager_for", fake_mgr), \
                _patched(doctor_probe, "probe_server", fake_probe), \
                _patched(doctor_deep, "_default_model_call", lambda cwd: _no_model), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            doctor._cmd_mcp_deep(mcp_name=None, apply=False, corpus_dir=None, cwd=cwd)
            doctor._cmd_mcp_deep(mcp_name="github", apply=False, corpus_dir=None, cwd=cwd)
        ctx.check(f"{label}: the no-name sweep built its manager untrusted with the entry waiting, got {managers}",
                  len(managers) == 1 and managers[0]["trusted"] is False
                  and managers[0]["pending"].get("github") is True)
        ctx.check(f"{label}: `deep github` probed only a waiting config (nothing spawned), got {probes}",
                  probes == [("github", True)])


@test
def test_f7_doctor_deep_resolve_one_config_defaults_to_folder_trust(ctx: Ctx):
    from halo_harness.config.settings import Settings
    from halo_harness.mcp import doctor_deep
    cwd = _repo()
    listed = Settings(raw={"enabledMcpjsonServers": ["github"]}, layers=[], errors=[])
    with _home({}):
        cfg = doctor_deep.resolve_one_config("github", cwd=cwd, settings=listed)
    ctx.check("untrusted folder, no trust passed: resolve_one_config looks the trust up -> waiting",
              cfg is not None and cfg.pending_approval is True)
    cj = {"projects": {str(cwd).replace("\\", "/"): {"hasTrustDialogAccepted": True}}}
    with _home({}, cj):
        cfg = doctor_deep.resolve_one_config("github", cwd=cwd, settings=listed)
    ctx.check("trusted folder: the same list approves, as on the tag", cfg is not None and cfg.pending_approval is False)


@test
def test_f7_session_deep_dive_keeps_untrusted_entry_waiting(ctx: Ctx):
    """`/mcp` D (and A) in a session: Controller._run_mcp_deep_dive must resolve with the session's trust."""
    from halo_harness.controller import Controller
    from halo_harness.mcp import doctor_deep, doctor_probe
    from halo_harness.mcp import manager as M
    cwd = _repo()
    settings = _user_settings(cwd, {"enabledMcpjsonServers": ["github"]}, trusted=False)
    resolved, _ = M.resolve_server_configs(cwd=cwd, claude_json={}, settings=settings, trusted=False)
    mgr = M.McpManager(resolved, tool_env={}, cwd=cwd, trusted=False)
    probes, fake_probe = _probe_recorder()
    try:
        with _home({"enabledMcpjsonServers": ["github"]}), _patched(doctor_probe, "probe_server", fake_probe), \
                _patched(doctor_deep, "_default_model_call", lambda cwd: _no_model):
            controller = Controller(session=None, cwd=cwd, settings=settings, mcp_manager=mgr,
                                    reconnect_fn=lambda name, abort=None: [f"{name}: unchanged"])
            controller._run_mcp_deep_dive("github", apply=False)
            controller._run_mcp_deep_dive("github", apply=True)
        ctx.check(f"the deep dive (D and A) probed only a waiting config, got {probes}",
                  probes == [("github", True), ("github", True)])
    finally:
        mgr.close_all()


# ---- a --worktree of a trusted repo keeps the tag's result (the breaker's s33/s34) ---------------------------

def _git(args, cwd):
    import subprocess
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, timeout=60)


def _trusted_repo_with_worktree():
    main = Path(tempfile.mkdtemp(prefix="halo-sec6g-main-")).resolve()
    (main / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    for args in (["init", "-q"], ["add", ".mcp.json"],
                 ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                  "commit", "-q", "-m", "x"]):
        r = _git(args, main)
        if r.returncode != 0:
            return None
    wt = Path(tempfile.mkdtemp(prefix="halo-sec6g-wts-")).resolve() / "wt"
    if _git(["worktree", "add", "-q", "--detach", str(wt)], main).returncode != 0:
        return None
    return main, wt


@test
def test_f7_worktree_of_trusted_repo_user_list_still_approves(ctx: Ctx):
    from halo_harness.config.claude_json import is_trusted
    got = _trusted_repo_with_worktree()
    if got is None:
        ctx.check("git could make a repo and a worktree (needed for this test)", False)
        return
    main, wt = got
    cj = {"projects": {str(main).replace("\\", "/"): {"hasTrustDialogAccepted": True}}}
    with _home({}, cj):
        wt_trusted = is_trusted(wt, cj)
        settings = _user_settings(wt, {"enabledMcpjsonServers": ["github"]}, trusted=wt_trusted)
        on = _user_settings(wt, {"enableAllProjectMcpServers": True}, trusted=wt_trusted)
        none = _user_settings(wt, {}, trusted=wt_trusted)
        ctx.check("the worktree itself still reads as not trusted (unchanged from the tag)", wt_trusted is False)
        ctx.check("a worktree of a trusted repo: the user-settings list approves, as on the tag",
                  _pending(wt, settings, trusted=wt_trusted, claude_json=cj) is False)
        ctx.check("a worktree of a trusted repo: enable-all approves, as on the tag",
                  _pending(wt, on, trusted=wt_trusted, claude_json=cj) is False)
        ctx.check("a worktree of a trusted repo, -p, nothing listed: waits, as on the tag",
                  _pending(wt, none, trusted=wt_trusted, claude_json=cj, print_mode=True) is True)
    # The same worktree when the main repo is NOT trusted: the list approves nothing.
    with _home({}, {}):
        ctx.check("a worktree of an untrusted repo: the list approves nothing",
                  _pending(wt, _user_settings(wt, {"enabledMcpjsonServers": ["github"]}, trusted=False),
                           trusted=False, claude_json={}) is True)
    # A folder that merely CLAIMS to be that worktree (a planted `.git` file pointing at the trusted repo's
    # worktree record) is not one: git's own back-link in the record names the real worktree, not this folder.
    fake = _repo()
    gitdir = (wt / ".git").read_text(encoding="utf-8").strip()
    (fake / ".git").write_text(gitdir + "\n", encoding="utf-8")
    with _home({}, cj):
        ctx.check("a planted .git file naming the trusted repo's worktree record approves nothing",
                  _pending(fake, _user_settings(fake, {"enabledMcpjsonServers": ["github"]}, trusted=False),
                           trusted=False, claude_json=cj) is True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
