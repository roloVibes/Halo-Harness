"""tests.test_security_round7_git -- 3.6.0.46, the second review round, area A-git: when a git or gh command counts
as one that only reads.

  item 1  a `.git` folder counts only when it is a git folder (HEAD names a ref or an object, `objects` and `refs`
          are there), as git's own search does; otherwise the search goes on upward (an empty `sub/.git` hid the
          parent repository's config)
  item 2  `git grep -iO<cmd>`: a word of short flags that holds `O` opens the files in <cmd>
  item 3  a `post-index-change` hook in the folder git takes its hooks from (`.git/hooks`, or the one a local
          `core.hooksPath` names): `git status` and `git diff` write the index and run it
  item 4  `time XDG_CONFIG_HOME=x git status`: the assignment after a wrapper still names git's user config
  item 5  BROWSER, GH_BROWSER, GH_CONFIG_DIR, SSH_ASKPASS, SSH_ASKPASS_REQUIRE (and GH_FORCE_TTY, XDG_CONFIG_HOME)
          before a git or gh command; PAGER and GH_PAGER are decided as before
  item 6  `git stash list|show` get the checks of the other read-only subcommands (`--output=<file>`, `--ext-diff`)
  R1, R2  keys only a remote contact uses (core.sshCommand, credential.helper, ...) count only for a subcommand
          that contacts a remote, or in a partial clone
  r4      `git remote -v <subcommand>`: the subcommand is the first word after `-v` / `--verbose` (with `-v` in
          front, add, remove, rename, set-url, prune and update counted as commands that only read)
  M1      core.alternateRefsCommand names a program
  M3, R6  an integer value of core.fsmonitor (and of pager.<cmd>) is a boolean to git

Where a test needs a program that git would run, it is a `touch` of a marker file in a temp folder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once

ensure_default_provider_credentials()
ensure_scoped_state_dir_once()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

_PLAIN = ("[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n\tlogallrefupdates = true\n"
          "[remote \"origin\"]\n\turl = https://example.com/r.git\n"
          "\tfetch = +refs/heads/*:refs/remotes/origin/*\n[branch \"main\"]\n\tremote = origin\n\tmerge = refs/heads/main\n")
_RUNS = "[core]\n\tfsmonitor = \"touch marker\"\n"
_NOT_RO = {"plan": "deny", "default": "ask", "acceptEdits": "ask", "dontAsk": "deny"}
_RO = {"plan": "allow", "default": "allow", "acceptEdits": "allow", "dontAsk": "allow"}


def _root(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=f"r7git-{prefix}-"))


def _repo(root: Path, config: str = "") -> Path:
    """A repository's git dir as git lays it out, with _PLAIN + `config` as its own config."""
    git = root / ".git"
    for d in ("objects", "refs/heads", "hooks"):
        (git / d).mkdir(parents=True, exist_ok=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "config").write_text(_PLAIN + config, encoding="utf-8")
    for d in ("sub", "src"):
        (root / d).mkdir(exist_ok=True)
    return root


def _decide(mode: str, cwd: Path, cmd: str) -> str:
    from halo_harness import permissions as P
    return P.PermissionEngine(mode=mode, cwd=cwd).decide("Bash", {"command": cmd}).action


def _check(ctx: Ctx, label: str, cwd: Path, cmds, want: dict) -> None:
    for cmd in cmds:
        for mode, w in want.items():
            got = _decide(mode, cwd, cmd)
            ctx.check(f"{label}, {mode}: {cmd!r} -> {w}, got {got}", got == w)


def _git_env(root: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(root / "no-global")})
    return env


def _real_repo(root: Path, env: dict) -> Path:
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false"]
    root.mkdir(parents=True)
    subprocess.run(git + ["init", "-q"], cwd=root, env=env, capture_output=True, timeout=60)
    (root / "f.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(git + ["add", "f.txt"], cwd=root, env=env, capture_output=True, timeout=60)
    subprocess.run(git + ["commit", "-qm", "x"], cwd=root, env=env, capture_output=True, timeout=60)
    return root


def _hook(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\ntouch MARK\n", encoding="utf-8", newline="\n")
    os.chmod(path, 0o755)
    return path


# ---- item 1 ---------------------------------------------------------------------------------------------------


@test
def test_item1_a_folder_named_git_that_is_no_git_folder_does_not_hide_the_parent_repo(ctx: Ctx):
    """The reviewer's input: bad/.git/config names a program, bad/sub/.git is an empty folder. Git skips that
    folder (setup.c: is_git_directory) and runs bad's config from bad/sub; Halo read the empty folder as the repo."""
    from halo_harness.perm_gitconfig import repo_config_runs_program
    root = _root("item1")
    bad = _repo(root / "bad", _RUNS)
    (bad / "sub" / ".git").mkdir()
    ctx.check("an empty sub/.git: the parent's config is the one git reads", repo_config_runs_program(bad / "sub") is True)
    ctx.check("the parent itself as before", repo_config_runs_program(bad) is True)
    _check(ctx, "empty sub/.git, cwd bad", bad, ("cd sub && git status",), _NOT_RO)
    _check(ctx, "empty sub/.git, cwd bad/sub", bad / "sub", ("git status", "git diff"), _NOT_RO)
    # a HEAD git cannot read is no git folder either; nor is a folder without `refs`
    for name, make in (("garbage HEAD", lambda g: (g / "HEAD").write_text("not a ref\n", encoding="utf-8")),
                       ("no refs", lambda g: shutil.rmtree(g / "refs"))):
        sub = bad / name.replace(" ", "_")
        _repo(sub)
        make(sub / ".git")
        ctx.check(f"{name}: the parent's config", repo_config_runs_program(sub) is True)
    # the same reading for a folder that looks like a bare repository (HEAD, objects, refs in the folder itself)
    fake_bare = bad / "fakebare"
    for d in ("objects", "refs"):
        (fake_bare / d).mkdir(parents=True)
    (fake_bare / "HEAD").write_text("garbage\n", encoding="utf-8")
    (fake_bare / "config").write_text(_PLAIN, encoding="utf-8")
    ctx.check("a bare-looking folder with a HEAD git cannot read: the parent's config",
              repo_config_runs_program(fake_bare) is True)
    # a real git folder in sub stops the search, as git's does; plain repos are as before
    ok = _repo(bad / "okrepo")
    ctx.check("a valid sub repository with a plain config runs nothing", repo_config_runs_program(ok) is False)
    (ok / ".git" / "HEAD").write_text("0123456789abcdef0123456789abcdef01234567\n", encoding="utf-8")
    ctx.check("a detached HEAD (an object id) is a git folder too", repo_config_runs_program(ok) is False)
    plain = _repo(root / "plain")
    (plain / "sub" / ".git").mkdir()
    ctx.check("an empty sub/.git under a plain repo runs nothing", repo_config_runs_program(plain / "sub") is False)
    _check(ctx, "empty sub/.git under a plain repo", plain, ("cd sub && git status", "git status"),
           {"plan": "allow", "default": "allow", "dontAsk": "allow"})
    bare = root / "bare.git"
    for d in ("objects", "refs"):
        (bare / d).mkdir(parents=True)
    (bare / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (bare / "config").write_text(_PLAIN + _RUNS, encoding="utf-8")
    ctx.check("a real bare repository whose config runs a program", repo_config_runs_program(bare) is True)
    if shutil.which("git") is None:
        return
    real = root / "real"
    env = _git_env(root)
    _real_repo(real, env)
    (real / "sub" / ".git").mkdir(parents=True)
    with open(real / ".git" / "config", "a", encoding="utf-8") as fh:
        fh.write("[diff]\n\texternal = touch MARK;\n")
    (real / "f.txt").write_text("b\n", encoding="utf-8")
    subprocess.run(["git", "diff"], cwd=real / "sub", env=env, capture_output=True, timeout=60)
    if (real / "MARK").exists() or (real / "sub" / "MARK").exists():
        ctx.check("git ran the parent's diff.external from sub; the engine must say so",
                  repo_config_runs_program(real / "sub") is True)


# ---- item 2 ---------------------------------------------------------------------------------------------------


@test
def test_item2_git_grep_short_flags_holding_O_run_a_program(ctx: Ctx):
    """git grep's parse-options reads `-iOecho` as -i then -O with `echo` as its value: the matched files are
    opened in `echo`. Only a word starting `-O` was refused."""
    from halo_harness.permissions import is_read_only_bash_segment as seg_ro
    plain = _repo(_root("item2") / "r")
    runs = ("git grep -iOecho foo", "git grep -nOecho foo", "git grep -3Oecho foo", "git grep -inO foo",
            "git grep -iO'touch x;' foo")
    for cmd in runs:
        ctx.check(f"not a read-only segment: {cmd}", seg_ro(cmd) is False)
    _check(ctx, "plain repo", plain, runs, {"plan": "deny", "default": "ask", "dontAsk": "deny"})
    still = ("git grep foo", "git grep -n foo", "git grep -in foo", "git grep -e FOO", "git grep -eFOO x",
             "git grep -iefoo x", "git grep -A3 foo", "git grep -C2 -n foo")
    for cmd in still:
        ctx.check(f"still read-only: {cmd}", seg_ro(cmd) is True)
    _check(ctx, "plain repo", plain, still, _RO)
    if shutil.which("git") is None:
        return
    root = _root("item2real")
    env = _git_env(root)
    real = _real_repo(root / "r", env)
    subprocess.run(["git", "grep", "-iOtouch MARK;", "a"], cwd=real, env=env, capture_output=True, timeout=60)
    if (real / "MARK").exists():
        ctx.check("git ran the value of -O inside -iO; the engine must not call it read-only",
                  seg_ro("git grep -iO'touch MARK;' a") is False)


# ---- item 3 ---------------------------------------------------------------------------------------------------


@test
def test_item3_a_post_index_change_hook_makes_git_not_read_only(ctx: Ctx):
    """`git status` and `git diff` write the index when its stat data changed (always so in a folder just unpacked)
    and then run the `post-index-change` hook of the folder git takes its hooks from."""
    from halo_harness.perm_gitconfig import repo_config_runs_program
    root = _root("item3")
    cmds = ("git status", "git diff", "git log", "cd sub && git status")
    r = _repo(root / "dothooks")
    _hook(r / ".git" / "hooks" / "post-index-change")
    ctx.check(".git/hooks/post-index-change runs on git status", repo_config_runs_program(r) is True)
    _check(ctx, ".git/hooks/post-index-change", r, cmds, _NOT_RO)
    plain_hooks = _repo(root / "otherhooks")
    _hook(plain_hooks / ".git" / "hooks" / "pre-commit")
    (plain_hooks / ".git" / "hooks" / "post-index-change.sample").write_text("x", encoding="utf-8")
    _check(ctx, "other hooks only", plain_hooks, cmds, _RO)
    # core.hooksPath alone counts for nothing (.husky is in very many repositories)
    husky = _repo(root / "husky", "[core]\n\thooksPath = .husky\n")
    _hook(husky / ".husky" / "pre-commit")
    _hook(husky / ".husky" / "_" / "pre-push")
    ctx.check("core.hooksPath = .husky without the hook runs nothing", repo_config_runs_program(husky) is False)
    _check(ctx, "core.hooksPath = .husky, no post-index-change", husky, cmds, _RO)
    _check(ctx, "core.hooksPath = .husky, no post-index-change, cwd src", husky / "src", ("git status",), _RO)
    # the hook written a moment ago is seen: the folder is read when the command is decided
    from halo_harness import permissions as P
    eng = P.PermissionEngine(mode="plan", cwd=husky)
    ctx.check("before the hook: allowed in plan", eng.decide("Bash", {"command": "git status"}).action == "allow")
    _hook(husky / ".husky" / "post-index-change")
    ctx.check("after the hook: refused in plan (same engine)", eng.decide("Bash", {"command": "git status"}).action == "deny")
    _check(ctx, "core.hooksPath = .husky with post-index-change", husky, cmds, _NOT_RO)
    _check(ctx, "core.hooksPath = .husky with post-index-change, cwd src (relative to the top)", husky / "src",
           ("git status",), _NOT_RO)
    # an absolute core.hooksPath; one Halo cannot turn into one folder
    elsewhere = root / "elsewhere"
    _hook(elsewhere / "post-index-change")
    absr = _repo(root / "abs", f"[core]\n\thooksPath = {elsewhere.as_posix()}\n")
    ctx.check("an absolute core.hooksPath holding the hook", repo_config_runs_program(absr) is True)
    nohook = _repo(root / "devnull", "[core]\n\thooksPath = /dev/null\n")
    ctx.check("core.hooksPath = /dev/null runs nothing", repo_config_runs_program(nohook) is False)
    for name, value in (("tilde", "~/hooks"), ("prefix", "%(prefix)/hooks"), ("empty", "\"\"")):
        odd = _repo(root / f"odd_{name}", f"[core]\n\thooksPath = {value}\n")
        ctx.check(f"core.hooksPath {value}: cannot tell the folder, counts as running", repo_config_runs_program(odd) is True)
    # a linked worktree takes the hooks of the common git dir; a submodule's own hooks run on the super's status
    main = _repo(root / "main")
    _hook(main / ".git" / "hooks" / "post-index-change")
    wt_git = main / ".git" / "worktrees" / "wt"
    wt_git.mkdir(parents=True)
    (wt_git / "commondir").write_text("../..\n", encoding="utf-8")
    (wt_git / "HEAD").write_text("ref: refs/heads/wt\n", encoding="utf-8")
    wt = root / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {wt_git.as_posix()}\n", encoding="utf-8")
    ctx.check("a linked worktree of a repo with the hook", repo_config_runs_program(wt) is True)
    sup = _repo(root / "super")
    mod = sup / ".git" / "modules" / "lib"
    for d in ("objects", "refs"):
        (mod / d).mkdir(parents=True)
    (mod / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (mod / "config").write_text("[core]\n\tworktree = ../../../lib\n", encoding="utf-8")
    ctx.check("a super with a plain submodule runs nothing", repo_config_runs_program(sup) is False)
    _hook(mod / "hooks" / "post-index-change")
    ctx.check("a submodule's post-index-change hook", repo_config_runs_program(sup) is True)
    sup2 = _repo(root / "super2")
    (sup2 / ".gitmodules").write_text("[submodule \"lib\"]\n\tpath = lib\n\turl = https://example.com/lib.git\n",
                                      encoding="utf-8")
    lib = _repo(sup2 / "lib", "[core]\n\thooksPath = .husky\n")
    ctx.check("a submodule with core.hooksPath and no hook runs nothing", repo_config_runs_program(sup2) is False)
    _hook(lib / ".husky" / "post-index-change")
    ctx.check("a submodule's core.hooksPath folder holding the hook", repo_config_runs_program(sup2) is True)
    if shutil.which("git") is None:
        return
    env = _git_env(root)
    for name, hookdir in (("dotgit", ".git/hooks"), ("hookspath", ".husky")):
        real = _real_repo(root / f"real_{name}", env)
        if hookdir == ".husky":
            subprocess.run(["git", "config", "core.hooksPath", ".husky"], cwd=real, env=env, capture_output=True, timeout=60)
        _hook(real / hookdir / "post-index-change")
        t = time.time() + 5
        os.utime(real / "f.txt", (t, t))
        subprocess.run(["git", "status"], cwd=real, env=env, capture_output=True, timeout=60)
        if (real / "MARK").exists():
            ctx.check(f"{name}: git status ran post-index-change; the engine must say so",
                      repo_config_runs_program(real) is True)


# ---- item 4 ---------------------------------------------------------------------------------------------------


@test
def test_item4_xdg_config_home_after_a_wrapper_names_a_user_config(ctx: Ctx):
    """`time` is a bash reserved word: `time XDG_CONFIG_HOME=xdg git status` still hands git xdg/git/config."""
    plain = _repo(_root("item4") / "r")
    _check(ctx, "plain repo", plain, ("time XDG_CONFIG_HOME=xdg git status", "time XDG_CONFIG_HOME=xdg git diff",
                                      "time -p XDG_CONFIG_HOME=xdg git log", "nohup XDG_CONFIG_HOME=xdg git log",
                                      "time A=1 XDG_CONFIG_HOME=xdg git status"),
           {"plan": "deny", "default": "ask", "dontAsk": "deny"})
    _check(ctx, "plain repo, as before", plain, ("time git status", "time git diff", "XDG_CONFIG_HOME=xdg ls"),
           {"plan": "deny", "default": "allow", "dontAsk": "allow"})


# ---- item 5 ---------------------------------------------------------------------------------------------------


@test
def test_item5_env_words_that_name_a_program_for_git_or_gh(ctx: Ctx):
    """gh runs $GH_BROWSER / $BROWSER for --web and reads its config (browser, pager) from $GH_CONFIG_DIR or
    $XDG_CONFIG_HOME/gh; GH_FORCE_TTY makes gh start its pager on a pipe; git's and ssh's prompts run
    $SSH_ASKPASS. These words were dropped before the read-only test."""
    plain = _repo(_root("item5") / "r")
    runs = ("BROWSER=echo gh pr view 1 --web", "GH_BROWSER=echo gh repo view --web",
            "SSH_ASKPASS=echo git ls-remote https://example.com/x.git",
            "SSH_ASKPASS_REQUIRE=force git ls-remote origin", "GH_CONFIG_DIR=cfg gh pr view 1 --web",
            "GH_FORCE_TTY=1 gh pr list", "XDG_CONFIG_HOME=cfg gh pr view 1 --web", "time BROWSER=echo gh repo view --web",
            "A=1 GH_BROWSER=echo gh pr view --web")
    _check(ctx, "plain repo", plain, runs, {"plan": "deny", "default": "ask", "dontAsk": "deny"})
    # as before: a pager word (no terminal, no pager), and these words before any other command
    _check(ctx, "plain repo, as before", plain,
           ("PAGER=cat git log", "GH_PAGER=cat gh pr list", "PAGER=cat gh pr view 1", "BROWSER=none ls",
            "SSH_ASKPASS=x ls", "GH_CONFIG_DIR=x cat f"),
           {"plan": "deny", "default": "allow", "dontAsk": "allow"})
    from halo_harness import permissions as P
    npm = [P.parse_rule("Bash(npm start)", source="user", base_dir=plain)]
    got = P.PermissionEngine(mode="default", cwd=plain, allow_rules=npm).decide(
        "Bash", {"command": "BROWSER=none npm start"}).action
    ctx.check(f"an allow rule still matches BROWSER=none npm start, got {got}", got == "allow")


# ---- item 6 ---------------------------------------------------------------------------------------------------


@test
def test_item6_git_stash_list_and_show_get_the_read_only_checks(ctx: Ctx):
    """stash list hands its options to git log and stash show to the diff machinery: --output=<file> creates or
    truncates that file, --ext-diff runs the configured diff program."""
    from halo_harness.permissions import is_read_only_bash_segment as seg_ro
    plain = _repo(_root("item6") / "r")
    runs = ("git stash list --output=notes.txt", "git stash show --output=notes.txt", "git stash show --ext-diff",
            "git stash list -p --ext-diff", "git stash show --output notes.txt")
    for cmd in runs:
        ctx.check(f"not a read-only segment: {cmd}", seg_ro(cmd) is False)
    _check(ctx, "plain repo", plain, runs, {"plan": "deny", "default": "ask", "dontAsk": "deny"})
    still = ("git stash list", "git stash show", "git stash show -p", "git stash show stash@{1}", "git stash list -p",
             "git stash show --stat")
    for cmd in still:
        ctx.check(f"still read-only: {cmd}", seg_ro(cmd) is True)
    _check(ctx, "plain repo", plain, still, _RO)
    for cmd in ("git stash", "git stash pop", "git stash drop"):
        ctx.check(f"as before, not read-only: {cmd}", seg_ro(cmd) is False)


# ---- R1, R2 ---------------------------------------------------------------------------------------------------


_REMOTE_ONLY = {
    "core.sshCommand": "[core]\n\tsshCommand = ssh -i ~/.ssh/work_key\n",
    "credential.helper store": "[credential]\n\thelper = store\n",
    "credential.helper manager": "[credential]\n\thelper = manager\n",
    "credential.<url>.helper": "[credential \"https://example.com\"]\n\thelper = store\n",
    "core.askPass": "[core]\n\taskPass = ./ask.sh\n",
    "core.gitProxy": "[core]\n\tgitProxy = ./proxy.sh\n",
    "remote.<r>.uploadpack": "[remote \"origin\"]\n\tuploadpack = ./up.sh\n",
    "protocol.allow": "[protocol]\n\tallow = always\n",
}


@test
def test_r1_r2_keys_only_a_remote_contact_uses_count_only_there(ctx: Ctx):
    """A local core.sshCommand (a second account's key) or credential.helper made every git status, diff and log
    asked. Such keys run only when git contacts a remote: for ls-remote, remote, fetch and any subcommand Halo
    cannot name, or in a partial clone, where any command can fetch a missing object through the remote."""
    from halo_harness.perm_gitconfig import repo_config_runs_program
    root = _root("r1r2")
    for i, (name, cfg) in enumerate(_REMOTE_ONLY.items()):
        r = _repo(root / f"k{i}", cfg)
        ctx.check(f"{name}: a local command runs nothing", repo_config_runs_program(r, remote=False) is False)
        ctx.check(f"{name}: a remote contact runs it", repo_config_runs_program(r, remote=True) is True)
        _check(ctx, name, r, ("git status", "git diff", "git log", "cd sub && git status", "git status && git log -1"),
               _RO)
        _check(ctx, name, r, ("git ls-remote origin", "git remote show origin", "git status && git ls-remote origin"),
               _NOT_RO)
        for mark_name, mark in (("promisor", "[remote \"origin\"]\n\tpromisor = true\n\tpartialclonefilter = blob:none\n"),
                                ("extensions.partialClone", "[extensions]\n\tpartialClone = origin\n"),
                                ("partialclonefilter", "[remote \"origin\"]\n\tpartialclonefilter = blob:none\n")):
            p = _repo(root / f"k{i}_{mark_name.replace('.', '_')}", cfg + mark)
            ctx.check(f"{name} in a partial clone ({mark_name}): a local command runs it",
                      repo_config_runs_program(p, remote=False) is True)
            _check(ctx, f"{name}, partial clone ({mark_name})", p, ("git status", "git log"), _NOT_RO)
    nopc = _repo(root / "promisor_false", _REMOTE_ONLY["core.sshCommand"] + "[remote \"origin\"]\n\tpromisor = false\n")
    _check(ctx, "promisor = false is no partial clone", nopc, ("git status",), _RO)
    # every other key counts as before, for any subcommand
    for name, cfg in (("core.fsmonitor", _RUNS), ("core.pager", "[core]\n\tpager = less -FRX\n"),
                      ("diff.external", "[diff]\n\texternal = ./d.sh\n"), ("gpg.program", "[gpg]\n\tprogram = gpg2\n"),
                      ("filter", "[filter \"lfs\"]\n\tclean = git-lfs clean -- %f\n"),
                      ("include", "[include]\n\tpath = ../x.cfg\n")):
        r = _repo(root / f"other_{name.replace('.', '_')}", cfg)
        ctx.check(f"{name}: a local command still counts", repo_config_runs_program(r, remote=False) is True)
        _check(ctx, name, r, ("git status", "git log"), _NOT_RO)
    ctx.check("the default reading counts the remote keys (an unknown caller)",
              repo_config_runs_program(_repo(root / "default_arg", _REMOTE_ONLY["core.sshCommand"])) is True)


_REMOTE_LISTS = ("git remote", "git remote -v", "git remote --verbose", "git remote -v -v", "git remote show -n origin",
                 "git remote -v show -n origin", "git remote show origin -n", "cd sub && git remote -v",
                 "git remote -v && git status")
_REMOTE_CONTACTS = ("git remote show origin", "git remote -v show origin", "git remote show", "git remote show -- -n",
                    "git ls-remote origin")
_REMOTE_CHANGES = ("git remote add x https://example.com/x.git", "git remote prune origin", "git remote -v update")


@test
def test_r3_git_remote_and_remote_v_contact_no_remote(ctx: Ctx):
    """Round three: round two counted every `git remote ...` as a remote contact, so with a local core.sshCommand or
    credential.helper `git remote` and `git remote -v` were asked (refused in plan and dontAsk); 3.6.0.45 allowed them
    and they contact nothing. Of the read-only forms only `show` contacts the remote, and not with `-n`."""
    root = _root("r3remote")
    for i, name in enumerate(_REMOTE_ONLY):  # core.sshCommand and credential.helper first among them
        r = _repo(root / f"k{i}", _REMOTE_ONLY[name])
        _check(ctx, name, r, _REMOTE_LISTS, _RO)
        _check(ctx, name, r, _REMOTE_CONTACTS, _NOT_RO)
        _check(ctx, name, r, _REMOTE_CHANGES, _NOT_RO)
        pc = _repo(root / f"k{i}_pc", _REMOTE_ONLY[name] + "[remote \"origin\"]\n\tpromisor = true\n")
        _check(ctx, f"{name}, partial clone", pc, ("git remote", "git remote -v", "git remote show -n origin"), _NOT_RO)
    # no such key: the read-only forms are allowed as on 3.6.0.45; add, prune and update are not read-only (update
    # with `-v` in front counted as read-only on 3.6.0.45: the test below)
    plain = _repo(root / "plain")
    _check(ctx, "no remote key", plain, _REMOTE_LISTS + _REMOTE_CONTACTS, _RO)
    _check(ctx, "no remote key", plain, _REMOTE_CHANGES, _NOT_RO)


_REMOTE_V_CHANGES = ("git remote -v add x https://example.com/x.git",
                     "git remote -v set-url origin https://example.com/y.git",
                     "git remote --verbose set-url origin https://example.com/y.git",
                     "git remote -v -v set-url origin https://example.com/y.git",
                     "git remote -v remove origin", "git remote -v rename origin o2", "git remote -v prune origin",
                     "git remote -v update", "git remote -v set-head origin -a", "git remote -v set-branches origin main")


@test
def test_r4_a_git_remote_subcommand_after_v_is_read_as_that_subcommand(ctx: Ctx):
    """git takes `-v` / `--verbose` before the subcommand: `git remote -v set-url origin <url>` changes the remote as
    `git remote set-url origin <url>` does. 3.6.0.45 read only the first word after `remote`, so with `-v` in front
    add, remove, rename, set-url, prune and update counted as commands that only read (allowed in every mode, plan
    included). Each is decided as the same command without its `-v` now; the listing forms and `show` stay read-only."""
    plain = _repo(_root("r4remote") / "plain")
    _check(ctx, "plain repo", plain, _REMOTE_V_CHANGES, _NOT_RO)
    for cmd in _REMOTE_V_CHANGES:
        bare = " ".join(w for w in cmd.split() if w not in ("-v", "--verbose"))
        for mode in _NOT_RO:
            ctx.check(f"{mode}: {cmd!r} is decided as {bare!r}", _decide(mode, plain, cmd) == _decide(mode, plain, bare))
    _check(ctx, "plain repo", plain, ("git remote", "git remote -v", "git remote --verbose", "git remote -v -v",
                                      "git remote show origin", "git remote -v show origin",
                                      "git remote -v show -n origin"), _RO)


# ---- M1, M3 ---------------------------------------------------------------------------------------------------


@test
def test_m1_alternate_refs_command_names_a_program(ctx: Ctx):
    from halo_harness.perm_gitconfig import _runs, repo_config_runs_program
    ctx.check("core.alternateRefsCommand = echo names a program", _runs("core", None, "alternaterefscommand", "echo") is True)
    r = _repo(_root("m1") / "r", "[core]\n\talternateRefsCommand = echo\n")
    ctx.check("a repo with it", repo_config_runs_program(r, remote=False) is True)
    _check(ctx, "core.alternateRefsCommand", r, ("git rev-list --alternate-refs HEAD", "git log --alternate-refs"), _NOT_RO)
    # a hook that the repository's config names (a newer git's `hook.<name>.command`) counts whatever its event
    ctx.check("hook.x.command = echo names a program", _runs("hook", "x", "command", "echo") is True)
    ctx.check("an empty hook value does not", _runs("hook", "x", "command", "") is False)
    h = _repo(_root("m1") / "h", '[hook "x"]\n\tcommand = echo\n\tevent = post-index-change\n')
    ctx.check("a repo with a config-named hook", repo_config_runs_program(h, remote=False) is True)


@test
def test_m3_an_integer_fsmonitor_or_pager_value_is_a_boolean(ctx: Ctx):
    """git reads core.fsmonitor and pager.<cmd> with git_parse_maybe_bool: an integer (`2`, `0x10`, `1k`) is a
    boolean, not a program; anything else that is not a boolean word is a program, spaces inside quotes kept."""
    from halo_harness.perm_gitconfig import _runs
    for v in ("2", "0", "1", "-1", "0x10", "1k", "007", "+3", "true", "FALSE", "yes", "off", ""):
        ctx.check(f"core.fsmonitor = {v!r} is a boolean", _runs("core", None, "fsmonitor", v) is False)
        ctx.check(f"pager.log = {v!r} is a boolean", _runs("pager", None, "log", v) is False)
    for v in ("echo", "./run.sh", "2 ", " true", "08", "0x", "1kb", "99999999999", "touch marker"):
        ctx.check(f"core.fsmonitor = {v!r} names a program", _runs("core", None, "fsmonitor", v) is True)
    root = _root("m3")
    for v in ("2", "0"):
        r = _repo(root / f"fsm{v}", f"[core]\n\tfsmonitor = {v}\n")
        _check(ctx, f"core.fsmonitor = {v}", r, ("git status", "git diff", "git log"), _RO)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
