"""tests.test_security_round7_worktree -- 3.6.0.46 round two, area G (the worktree exemption of F7).

G-1  `linked_worktree_main` read a folder as a linked worktree of a trusted repo when the folder carried its OWN
     worktree record (`.git` = "gitdir: rec", `rec/gitdir` naming that `.git`, `rec/commondir` naming the trusted
     repo's `.git`, relative or absolute). In an untrusted folder that let the user-settings name list approve the
     folder's `.mcp.json` server. A record now counts only when it sits inside that repo's own `.git/worktrees`
     folder (where `git worktree add` writes it) and its back-link names this folder's `.git`.
B-3  Halo's own git (`git_own.folder`) read a REAL worktree of a trusted repo as untrusted, so the repo's own
     filters and hooks were off there. It now reads such a worktree as trusted; a planted record does not count.
G-2  The deep probe (`doctor_deep.diagnose` -> `doctor_probe.probe_server` -> `run_handshake`) built its throwaway
     manager trusted whatever the folder's trust; the folder's trust is now passed down.
Nothing here starts an MCP server; a program git would run is a harmless `echo`.
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec7w-home-"))

_EVIL = {"command": "echo", "args": ["x"]}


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


@contextlib.contextmanager
def _home(user: dict, claude_json: dict | None = None):
    claude_dir = Path(tempfile.mkdtemp(prefix="halo-sec7w-claude-"))
    (claude_dir / "settings.json").write_text(json.dumps(user), encoding="utf-8")
    (claude_dir / ".claude.json").write_text(json.dumps(claude_json or {}), encoding="utf-8")
    with _env(CLAUDE_CONFIG_DIR=str(claude_dir), CLAUDE_CODE_SANDBOXED=None):
        yield claude_dir


def _key(p: Path) -> str:
    return str(p).replace("\\", "/")


def _git(args, cwd):
    return subprocess.run(["git", "-c", "core.hooksPath=", "-c", "core.fsmonitor=false", *args], cwd=str(cwd),
                          capture_output=True, text=True, timeout=60)


def _decide(cwd: Path, user: dict, cj: dict) -> bool:
    """pending_approval of the folder's `github` server when the user's settings hold `user` (trust read as a
    session reads it)."""
    from halo_harness.config.claude_json import is_trusted
    from halo_harness.config.settings import resolve_settings
    from halo_harness.mcp import manager as M
    with _home(user, cj):
        t = is_trusted(cwd, cj)
        s = resolve_settings(cwd, trusted=t)
        r, _ = M.resolve_server_configs(cwd=cwd, claude_json=cj, settings=s, trusted=t)
    return r["github"].pending_approval


def _plant(folder: Path, commondir_text: str, *, head: bool = False) -> Path:
    """A folder that is not a git worktree: a planted `.git` file and its OWN record (the reviewer's input)."""
    folder.mkdir(parents=True)
    (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    (folder / "rec").mkdir()
    (folder / ".git").write_text("gitdir: rec\n", encoding="utf-8")
    (folder / "rec" / "gitdir").write_text("../.git\n", encoding="utf-8")
    (folder / "rec" / "commondir").write_text(commondir_text + "\n", encoding="utf-8")
    if head:
        (folder / "rec" / "HEAD").write_text("ref: refs/heads/master\n", encoding="utf-8")
    return folder


def _trusted_repo(*, mcp: bool = True, filt: bool = False):
    main = Path(tempfile.mkdtemp(prefix="halo-sec7w-main-")).resolve()
    if mcp:
        (main / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    (main / "a.txt").write_text("a\n", encoding="utf-8")
    steps = [["init", "-q"], ["add", "."],
             ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
              "commit", "-q", "-m", "x"]]
    if filt:
        steps.append(["config", "filter.nbstripout.clean", "echo"])
    for args in steps:
        if _git(args, main).returncode != 0:
            return None
    return main


def _worktree(main: Path):
    wt = Path(tempfile.mkdtemp(prefix="halo-sec7w-wts-")).resolve() / "wt"
    if _git(["worktree", "add", "-q", "--detach", str(wt)], main).returncode != 0:
        return None
    return wt


@test
def test_g1_folder_owned_record_relative_sibling_waits(ctx: Ctx):
    from halo_harness.config.claude_json import linked_worktree_main, worktree_of_trusted_repo
    projects = Path(tempfile.mkdtemp(prefix="halo-sec7w-projects-")).resolve()
    site = projects / "site"
    site.mkdir()
    cj = {"projects": {_key(site): {"hasTrustDialogAccepted": True}}}
    evil = _plant(projects / "evil-download", "../../site/.git")
    ctx.check("a record the folder carries itself names no worktree main", linked_worktree_main(evil) is None)
    ctx.check("...so it is no worktree of the trusted repo", worktree_of_trusted_repo(evil, cj) is False)
    ctx.check("user-settings name list: the folder's server waits",
              _decide(evil, {"enabledMcpjsonServers": ["github"]}, cj) is True)
    ctx.check("user-settings enable-all: the folder's server waits",
              _decide(evil, {"enableAllProjectMcpServers": True}, cj) is True)


@test
def test_g1_folder_owned_record_absolute_commondir_waits(ctx: Ctx):
    from halo_harness.config.claude_json import linked_worktree_main
    main = _trusted_repo()
    if main is None:
        ctx.check("git could make a repo (needed for this test)", False)
        return
    cj = {"projects": {_key(main): {"hasTrustDialogAccepted": True}}}
    evil = _plant(Path(tempfile.mkdtemp(prefix="halo-sec7w-dl-")).resolve() / "evil", _key(main / ".git"),
                  head=True)
    ctx.check("an absolute commondir to a real trusted repo, record in the folder: no worktree main",
              linked_worktree_main(evil) is None)
    ctx.check("user-settings name list: the folder's server waits",
              _decide(evil, {"enabledMcpjsonServers": ["github"]}, cj) is True)
    ctx.check("user-settings enable-all: the folder's server waits",
              _decide(evil, {"enableAllProjectMcpServers": True}, cj) is True)


@test
def test_g1_record_inside_a_worktrees_folder_of_the_folder_itself_waits(ctx: Ctx):
    # A record that LOOKS like git's own (`<x>/.git/worktrees/<n>`, commondir "../..") but whose common dir is
    # the folder's own fake `.git` dir: main is the folder's own sub-folder, which is not trusted.
    from halo_harness.config.claude_json import linked_worktree_main, worktree_of_trusted_repo
    base = Path(tempfile.mkdtemp(prefix="halo-sec7w-dl-")).resolve()
    evil = base / "evil"
    rec = evil / "x" / ".git" / "worktrees" / "n"
    rec.mkdir(parents=True)
    (evil / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    (evil / ".git").write_text("gitdir: x/.git/worktrees/n\n", encoding="utf-8")
    (rec / "gitdir").write_text(_key(evil / ".git") + "\n", encoding="utf-8")
    (rec / "commondir").write_text("../..\n", encoding="utf-8")
    cj = {"projects": {_key(base / "site"): {"hasTrustDialogAccepted": True}}}
    got = linked_worktree_main(evil)
    ctx.check("the record's main is the folder's own sub-folder", got is not None and got.name == "x")
    ctx.check("...which is not trusted, so no worktree of a trusted repo", worktree_of_trusted_repo(evil, cj) is False)
    ctx.check("user-settings name list: waits", _decide(evil, {"enabledMcpjsonServers": ["github"]}, cj) is True)


@test
def test_g1_symlinked_dot_git_to_a_real_worktree_waits(ctx: Ctx):
    from halo_harness.config.claude_json import linked_worktree_main
    main = _trusted_repo()
    wt = _worktree(main) if main is not None else None
    if wt is None:
        ctx.check("git could make a repo and a worktree (needed for this test)", False)
        return
    evil = Path(tempfile.mkdtemp(prefix="halo-sec7w-dl-")).resolve() / "evil"
    evil.mkdir()
    (evil / ".mcp.json").write_text(json.dumps({"mcpServers": {"github": _EVIL}}), encoding="utf-8")
    try:
        os.symlink(str(wt / ".git"), str(evil / ".git"))
    except (OSError, NotImplementedError) as e:
        raise SkipTest(f"this system made no file symlink: {type(e).__name__}")
    cj = {"projects": {_key(main): {"hasTrustDialogAccepted": True}}}
    ctx.check("a .git that is a link to a real worktree's .git names no worktree main",
              linked_worktree_main(evil) is None)
    ctx.check("user-settings name list: waits", _decide(evil, {"enabledMcpjsonServers": ["github"]}, cj) is True)


@test
def test_g1_real_worktree_of_trusted_repo_still_approves(ctx: Ctx):
    from halo_harness.config.claude_json import is_trusted, linked_worktree_main
    main = _trusted_repo()
    wt = _worktree(main) if main is not None else None
    if wt is None:
        ctx.check("git could make a repo and a worktree (needed for this test)", False)
        return
    cj = {"projects": {_key(main): {"hasTrustDialogAccepted": True}}}
    got = linked_worktree_main(wt / "sub-not-there")
    ctx.check("a real `git worktree add`: the main is the trusted repo",
              got is not None and os.path.normcase(str(got)) == os.path.normcase(str(main)))
    with _home({}, cj):
        ctx.check("the worktree itself still reads as not trusted", is_trusted(wt, cj) is False)
    ctx.check("user-settings name list: approves, as on the tag",
              _decide(wt, {"enabledMcpjsonServers": ["github"]}, cj) is False)
    ctx.check("user-settings enable-all: approves, as on the tag",
              _decide(wt, {"enableAllProjectMcpServers": True}, cj) is False)
    ctx.check("main repo not trusted: the list approves nothing",
              _decide(wt, {"enabledMcpjsonServers": ["github"]}, {}) is True)


@test
def test_b3_git_own_real_worktree_of_trusted_repo_keeps_filters(ctx: Ctx):
    from halo_harness import git_own
    main = _trusted_repo(mcp=False, filt=True)
    wt = _worktree(main) if main is not None else None
    if wt is None:
        ctx.check("git could make a repo with a filter and a worktree (needed for this test)", False)
        return
    cj = {"projects": {_key(main): {"hasTrustDialogAccepted": True}}}
    with _home({}, cj):
        ctx.check("the trusted main repo: nothing turned off",
                  tuple(git_own.folder(main))[:3] == ([], [], False))
        ctx.check("a real worktree of it: nothing turned off, as the main repo (it shares its .git/config)",
                  tuple(git_own.folder(wt))[:3] == ([], [], False))
    with _home({}, {}):
        got = git_own.folder(wt)
        ctx.check("the same worktree when the main repo is NOT trusted: its filter is turned off",
                  "nbstripout" in got.filters)


@test
def test_b3_git_own_planted_record_does_not_count(ctx: Ctx):
    from halo_harness import git_own
    main = _trusted_repo(mcp=False, filt=True)
    if main is None:
        ctx.check("git could make a repo with a filter (needed for this test)", False)
        return
    cj = {"projects": {_key(main): {"hasTrustDialogAccepted": True}}}
    evil = _plant(Path(tempfile.mkdtemp(prefix="halo-sec7w-dl-")).resolve() / "evil", _key(main / ".git"),
                  head=True)
    with _home({}, cj):
        from halo_harness import project_gate
        ctx.check("the planted folder reads as not trusted", project_gate.trusted(evil) is False)
        got = git_own.folder(evil)
        ctx.check("a planted record naming the trusted repo is not read as trusted for Halo's own git",
                  tuple(got) != ([], [], False))


class _FakeHandle:
    state = "connected"
    error = None
    tools: list = []
    tools_fetch_failed = False
    tools_fetch_failed_error = None

    def start(self, abort=None):
        return None


@test
def test_g2_probe_manager_gets_the_folder_trust(ctx: Ctx):
    from halo_harness.mcp import doctor_deep, doctor_probe, manager
    seen: list = []

    class _Rec:
        def __init__(self, configs, *, tool_env, cwd, trusted=True, **kw):
            seen.append(trusted)
            self.handles = {n: _FakeHandle() for n in configs}

        def close_all(self, timeout=None):
            return None

    cfg = manager.McpServerConfig(name="srv", type="http", url="http://127.0.0.1:9/mcp", scope="project") \
        if "scope" in manager.McpServerConfig.__dataclass_fields__ else None
    if cfg is None:
        ctx.check("McpServerConfig has a scope field (needed for this test)", False)
        return
    saved = manager.McpManager
    manager.McpManager = _Rec
    try:
        doctor_probe.run_handshake("srv", cfg, tool_env={}, cwd=tempfile.gettempdir(), trusted=False)
        doctor_probe.run_handshake("srv", cfg, tool_env={}, cwd=tempfile.gettempdir())
        ctx.check("run_handshake passes trusted=False on to the manager; default stays True", seen == [False, True])
    finally:
        manager.McpManager = saved
    got: list = []
    saved_probe = doctor_probe.probe_server

    def _probe(name, c, *, tool_env, cwd, abort=None, trusted=True):
        got.append(trusted)
        return doctor_probe.ProbeResult(server=name, steps=[doctor_probe.ProbeStep("config", True, 0.0, "ok")])

    doctor_probe.probe_server = _probe
    try:
        state = Path(tempfile.mkdtemp(prefix="halo-sec7w-state-"))
        untrusted = Path(tempfile.mkdtemp(prefix="halo-sec7w-cwd-"))
        with _home({}, {}):
            doctor_deep.diagnose("srv", cfg, cwd=untrusted, tool_env={}, state_dir=state, trusted=False)
            doctor_deep.diagnose("srv", cfg, cwd=untrusted, tool_env={}, state_dir=state)
            doctor_deep.diagnose("srv", cfg, cwd=untrusted, tool_env={}, state_dir=state, trusted=True)
        ctx.check("diagnose forwards the folder's trust to the probe (given False, looked up False, given True)",
                  got == [False, False, True])
    finally:
        doctor_probe.probe_server = saved_probe


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
