"""tests.test_review3_c4 -- pins for the 3.0.2.0 review fix pass, round
C-studio-tools, part 4: the tools.

  * item 22   a foreground Bash call's capped-output spill file is removed at
              session teardown
  * item 23   the Python Grep engine skips hidden entries and .gitignore'd
              paths like ripgrep does
  * item 24   the 50 KB backstop is a byte budget
  * item 25   the http fallback body is cached under the http URL only
  * item 94   the read-only pool refuses mutating / program-running git forms
  * item 95   the read-only pool refuses tail -f and other flag-dependent forms
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once

ensure_default_provider_credentials()
ensure_scoped_state_dir_once()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


@test
def test_item22_foreground_spill_files_are_deleted_at_teardown(ctx: Ctx):
    from halo_harness.agent.jobs import JobRegistry
    from halo_harness.tools import _proc
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.bash import BashTool
    d = Path(tempfile.mkdtemp(prefix="bash-spill-"))
    cmd = {"command": "yes abcdefghij | head -c 400000"}
    reg = JobRegistry(object())
    res = BashTool().run(cmd, ToolContext(cwd=d, bash_state={"cwd": d}, job_registry=reg))
    m = re.search(r"saved to (.+?\.log)\]", res.content)
    spill = Path(m.group(1)) if m else None
    ctx.check(f"the result points at a spill file that exists, got {res.content[:80]!r}", spill is not None and spill.is_file())
    ctx.check("the session registry tracks it", spill in reg.spills)
    reg.kill_all()
    ctx.check("session teardown deletes it", spill is not None and not spill.exists() and not reg.spills)
    res = BashTool().run(cmd, ToolContext(cwd=d, bash_state={"cwd": d}))
    spill2 = Path(re.search(r"saved to (.+?\.log)\]", res.content).group(1))
    ctx.check("with no registry it is kept for the pointer and tracked for exit", spill2.is_file() and spill2 in _proc._ORPHAN_SPILLS)
    _proc._remove_orphan_spills()
    ctx.check("the exit hook deletes it", not spill2.exists())


@test
def test_item23_python_grep_follows_ripgreps_file_set(ctx: Ctx):
    from halo_harness.tools import grep_tool
    from halo_harness.tools.base import ToolContext
    root = Path(tempfile.mkdtemp(prefix="grep-ignore-"))

    def put(rel, text="NEEDLE\n"):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    for rel in (".env", ".github/workflows/ci.yml", "dist/bundle.js", "src.py", "a.log", "keep.log", "sub/inner.txt", "sub/ok.txt", "sub/dist/x.txt"):
        put(rel)
    put(".gitignore", "dist/\n*.log\n!keep.log\n")
    put("sub/.gitignore", "inner.txt\n")
    real = grep_tool.shutil.which
    grep_tool.shutil.which = lambda name, *a, **k: None  # force the Python engine
    try:
        def hits(base=root):
            out = grep_tool.GrepTool().run({"pattern": "NEEDLE", "path": str(base)}, ToolContext(cwd=root)).content
            return sorted(Path(x).relative_to(base).as_posix() for x in out.splitlines() if x.strip())

        ctx.check(f"outside a git checkout only hidden entries are skipped, got {hits()}", hits() == ["a.log", "dist/bundle.js", "keep.log", "src.py", "sub/dist/x.txt", "sub/inner.txt", "sub/ok.txt"])
        (root / ".git").mkdir()
        got = hits()
        ctx.check(f"inside one: hidden, dist/, *.log (but !keep.log) and sub/inner.txt are skipped, got {got}", got == ["keep.log", "src.py", "sub/ok.txt"])
        ctx.check("searching inside a hidden folder you name still works", hits(root / ".github") == ["workflows/ci.yml"])
        out = grep_tool.GrepTool().run({"pattern": "NEEDLE", "path": str(root / "a.log")}, ToolContext(cwd=root)).content
        ctx.check("a file named outright is searched even when ignored", "a.log" in out)
    finally:
        grep_tool.shutil.which = real


@test
def test_item24_the_backstop_is_a_byte_budget(ctx: Ctx):
    from halo_harness.tools.truncate import MAX_BYTES, spill_and_truncate
    cjk = "\n".join("中" * 601 for _ in range(100))
    out = spill_and_truncate(cjk, cap=100000, session_dir=None, tool_use_id=None)
    size = len(out.encode("utf-8"))
    ctx.check(f"CJK text stays under the 50 KB byte cap, got {size} bytes", size <= MAX_BYTES)
    ctx.check("the pointer names the cap and the text decodes cleanly", "2000-line/50KB cap" in out and "�" not in out)
    ascii_text = "x" * 200_000
    a = spill_and_truncate(ascii_text, cap=100000, session_dir=None, tool_use_id=None)
    ctx.check("ASCII keeps the old shape: 60% head, 30% tail of 50 KB", a.startswith("x" * 30720) and len(a) < MAX_BYTES and "2000-line/50KB cap" in a)
    small = spill_and_truncate("中" * 10000, cap=100000, session_dir=None, tool_use_id=None)
    ctx.check("30000 bytes of CJK is under the backstop and returned whole", small == "中" * 10000)
    capped = spill_and_truncate("y" * 6000, cap=5000, session_dir=None, tool_use_id=None)
    ctx.check("the per-tool cap keeps its own wording", "result truncated at 5000 characters" in capped)
    lines = "\n".join("中" * 4 for _ in range(3000))
    byl = spill_and_truncate(lines, cap=1_000_000, session_dir=None, tool_use_id=None)
    ctx.check("the line backstop is a byte budget too", len(byl.encode("utf-8")) < len("\n".join(["中" * 4] * 2000).encode("utf-8")) and "2000-line" in byl)


@test
def test_item25_the_http_fallback_is_cached_under_the_http_url(ctx: Ctx):
    from halo_harness.tools import webfetch as W
    from halo_harness.tools.base import ToolResult
    calls = []

    def fake(self, url):
        calls.append(url)
        if url.startswith("https://"):
            return ToolResult("HTTP error fetching: 404", is_error=True)
        return b"HTTP-ORIGIN BODY", "text/plain", url

    real = W.WebFetchTool._fetch_once
    W.WebFetchTool._fetch_once = fake
    W._CACHE.clear()
    try:
        tool = W.WebFetchTool()
        r = tool.run({"url": "http://host.example/page"}, None)
        ctx.check("the fallback still answers silently with the http body", not r.is_error and r.content == "HTTP-ORIGIN BODY")
        ctx.check(f"only the http URL is cached, got {list(W._CACHE)}", "https://host.example/page" not in W._CACHE and "http://host.example/page" in W._CACHE)
        again = tool.run({"url": "https://host.example/page"}, None)
        ctx.check("a later https fetch is not served the http origin's content", again.is_error and calls[-1] == "https://host.example/page")
    finally:
        W.WebFetchTool._fetch_once = real
        W._CACHE.clear()


@test
def test_item94_git_forms_that_mutate_or_run_programs_are_not_pooled(ctx: Ctx):
    from halo_harness.tools.bash import bash_command_is_read_only as ro
    for cmd in ("git remote add evil https://evil/x.git", "git remote set-url origin https://evil/x.git", "git remote remove origin",
                "git remote rename a b", "git diff --output=/tmp/pwned.txt", "git show --output=/tmp/x", "git log --output /tmp/x",
                "git log --ext-diff", "git diff --ext-diff", "git grep -Oless foo", "git grep --open-files-in-pager=less foo"):
        ctx.check(f"not pooled: {cmd}", ro(cmd) is False)
    for cmd in ("git remote", "git remote -v", "git remote show origin", "git status", "git log --oneline -5", "git diff HEAD", "git show HEAD:README.md",
                "git branch -a", "git stash list", "git config --get user.name", "git grep foo"):
        ctx.check(f"still pooled: {cmd}", ro(cmd) is True)


@test
def test_p3_git_ls_remote_upload_pack_is_never_read_only(ctx: Ctx):
    """3.6.0.46 (perms:P3): `git ls-remote --upload-pack=<cmd>` (also its hidden twin `--exec`, any abbreviation git
    accepts, the value glued or as the next word) runs <cmd>; it was on the read-only list and allowed in every mode."""
    from halo_harness.permissions import is_read_only_bash_segment as seg_ro
    from halo_harness.tools.bash import bash_command_is_read_only as ro
    from tests.test_review3_a import ALL_ALLOW, decisions, sandbox
    runs = ("git ls-remote --upload-pack='touch x;' .", "git ls-remote --upload-pack 'touch x' .", "git ls-remote --upl=x .",
            "git ls-remote --u=x .", "git ls-remote --exec=x .", "git ls-remote --exe x .", "git ls-remote . --upload-pack=x")
    with sandbox() as (_home, proj):
        for cmd in runs:
            ctx.check(f"not a read-only segment: {cmd}", seg_ro(cmd) is False)
            got = decisions(proj, "Bash", {"command": cmd})
            ctx.check(f"not allowed in plan or dontAsk: {cmd} -> {got}", got["plan"] != "allow" and got["dontAsk"] != "allow")
            ctx.check(f"not pooled: {cmd}", ro(cmd) is False)
        for cmd in ("git ls-remote", "git ls-remote origin", "git ls-remote --heads --exit-code origin", "git ls-remote --tags ."):
            ctx.check(f"still read-only: {cmd}", seg_ro(cmd) is True and decisions(proj, "Bash", {"command": cmd}) == ALL_ALLOW)
        ctx.check("still pooled: git ls-remote origin", ro("git ls-remote origin") is True)


@test
def test_p3_git_grep_open_files_in_pager_by_any_abbreviation_is_never_read_only(ctx: Ctx):
    """3.6.0.46 (perms:P3, the breaker's round): git grep's parse-options takes any unambiguous prefix of a long
    option, so `--open=<cmd>`, `--open-files=<cmd>` and `--op=<cmd>` are `--open-files-in-pager=<cmd>` and run <cmd>
    (git 2.45.1 ran `--open="touch M;"`). Only the full spelling was refused."""
    from halo_harness.permissions import is_read_only_bash_segment as seg_ro
    from halo_harness.tools.bash import bash_command_is_read_only as ro
    from tests.test_review3_a import ALL_ALLOW, decisions, sandbox
    runs = ("git grep --open='touch x;' b", "git grep --open-files='touch x;' b", "git grep --op=x b",
            "git grep --open-files-in-p=x b", "git grep -n b --ope=x")
    with sandbox() as (_home, proj):
        for cmd in runs:
            ctx.check(f"not a read-only segment: {cmd}", seg_ro(cmd) is False)
            got = decisions(proj, "Bash", {"command": cmd})
            ctx.check(f"not allowed in plan or dontAsk: {cmd} -> {got}", got["plan"] != "allow" and got["dontAsk"] != "allow")
            ctx.check(f"not pooled: {cmd}", ro(cmd) is False)
        for cmd in ("git grep x", "git grep -n --or -e a -e b", "git grep --only-matching x", "git log --oneline",
                    "git diff --stat", "git grep --no-index x"):
            ctx.check(f"still read-only: {cmd}", seg_ro(cmd) is True and decisions(proj, "Bash", {"command": cmd}) == ALL_ALLOW)
    import shutil
    import subprocess
    if shutil.which("git") is None:
        return
    repo = Path(tempfile.mkdtemp(prefix="p3-grep-"))
    env = {k: v for k, v in __import__("os").environ.items() if not k.startswith("GIT_")}
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(git + ["init", "-q"], cwd=repo, env=env, capture_output=True, timeout=60)
    (repo / "f.txt").write_text("b\n", encoding="utf-8")
    subprocess.run(git + ["add", "f.txt"], cwd=repo, env=env, capture_output=True, timeout=60)
    subprocess.run(["git", "grep", "--open=touch MARK;", "b"], cwd=repo, env=env, capture_output=True, timeout=60)
    if (repo / "MARK").exists():
        ctx.check("git ran the abbreviated --open= value; the engine must not call it read-only",
                  seg_ro("git grep --open='touch MARK;' b") is False)


@test
def test_p7_reflog_actions_and_gh_show_token_are_not_read_only(ctx: Ctx):
    """3.6.0.46 (perms:P7): `git reflog expire|delete|drop` erase recovery data and `gh auth status -t/--show-token`
    prints the token; both rode the read-only list in every mode."""
    from halo_harness.permissions import is_read_only_bash_segment as seg_ro
    from tests.test_review3_a import ALL_ALLOW, decisions, sandbox
    with sandbox() as (_home, proj):
        for cmd in ("git reflog expire --expire=now --all", "git reflog delete --rewrite main", "git reflog drop main",
                    "gh auth status --show-token", "gh auth status -t", "gh auth status --show-token=true",
                    "gh auth status -at", "gh auth status -h github.com -t"):
            ctx.check(f"not a read-only segment: {cmd}", seg_ro(cmd) is False)
            got = decisions(proj, "Bash", {"command": cmd})
            ctx.check(f"not allowed in plan or dontAsk: {cmd} -> {got}", got["plan"] != "allow" and got["dontAsk"] != "allow")
        for cmd in ("git reflog", "git reflog show HEAD", "git reflog -n 5", "git reflog main", "git reflog list",
                    "gh auth status", "gh auth status -a", "gh auth status -h github.com", "gh auth status --hostname=github.com",
                    "gh pr view 5"):
            ctx.check(f"still read-only: {cmd}", seg_ro(cmd) is True and decisions(proj, "Bash", {"command": cmd}) == ALL_ALLOW)


def _p5_repo(root: Path, config: str) -> Path:
    """A repository's git dir as git lays it out, with `config` as its own config file."""
    git = root / ".git"
    for d in ("objects", "refs/heads"):
        (git / d).mkdir(parents=True, exist_ok=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (git / "config").write_text(config, encoding="utf-8")
    return root


_P5_PLAIN = ("[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n\tlogallrefupdates = true\n"
             "\tfsmonitor = false\n[remote \"origin\"]\n\turl = https://example.com/r.git\n"
             "\tfetch = +refs/heads/*:refs/remotes/origin/*\n[branch \"main\"]\n\tremote = origin\n\tmerge = refs/heads/main\n")


@test
def test_p5_a_repo_config_that_runs_a_program_makes_git_not_read_only(ctx: Ctx):
    """3.6.0.46 perms:P5: a repository's own config can make `git status`, `git diff`, `git log` run a program
    (core.fsmonitor, diff.external, a textconv, a filter, ...). Then no git command in it counts as read-only: plan
    mode refuses it, default and acceptEdits ask. A config with none of these is decided exactly as before; one that
    cannot be read counts as holding one."""
    from halo_harness import permissions as P
    root = Path(tempfile.mkdtemp(prefix="p5-gitcfg-"))
    plain = _p5_repo(root / "plain", _P5_PLAIN)
    (plain / "sub").mkdir()
    cmds = ("git status", "git diff", "git log -p", "git show HEAD", "git grep x", "cd sub && git status",
            "git status && ls")
    for mode, want in (("plan", "allow"), ("default", "allow"), ("acceptEdits", "allow"), ("auto", "allow")):
        eng = P.PermissionEngine(mode=mode, cwd=plain)
        for cmd in cmds:
            got = eng.decide("Bash", {"command": cmd}).action
            ctx.check(f"plain repo, {mode}: {cmd!r} as on the tag ({want}), got {got}", got == want)
    bad = {
        "fsmonitor": "[core]\n\tfsmonitor = \"touch marker\"\n",
        "diff.external": "[diff]\n\texternal = ./run.sh\n",
        "textconv": "[diff \"x\"]\n\ttextconv = ./run.sh\n",
        "filter": "[filter \"x\"]\n\tclean = ./run.sh\n",
        "pager": "[core]\n\tpager = ./run.sh\n",
        # 3.6.0.46 r2 (R1): core.sshCommand is used only to contact a remote; a partial clone fetches through it
        "sshCommand in a partial clone": "[core]\n\tsshCommand = ./run.sh\n[remote \"origin\"]\n\tpromisor = true\n",
        "include": "[include]\n\tpath = ../other.cfg\n",
        "same line": "[core] fsmonitor = ./run.sh\n",
        "old subsection": "[diff.x]\n\ttextconv = ./run.sh\n",
    }
    for name, cfg in bad.items():
        repo = _p5_repo(root / name.replace(" ", "_").replace(".", "_"), _P5_PLAIN + cfg)
        (repo / "sub").mkdir()
        for mode, want in (("plan", "deny"), ("default", "ask"), ("acceptEdits", "ask"), ("dontAsk", "deny")):
            eng = P.PermissionEngine(mode=mode, cwd=repo)
            for cmd in ("git status", "git diff", "git log", "cd sub && git status", "git status && ls"):
                got = eng.decide("Bash", {"command": cmd}).action
                ctx.check(f"{name}, {mode}: {cmd!r} is not read-only ({want}), got {got}", got == want)
        eng = P.PermissionEngine(mode="default", cwd=repo,
                                 allow_rules=[P.parse_rule("Bash(npm test)", source="user", base_dir=repo)])
        got = eng.decide("Bash", {"command": "git status && npm test"}).action
        ctx.check(f"{name}: an allow rule for the rest does not carry git through, got {got}", got == "ask")
        got = P.PermissionEngine(mode="plan", cwd=repo).decide("Bash", {"command": "ls"}).action
        ctx.check(f"{name}: a plain ls is still allowed in plan, got {got}", got == "allow")
    # a worktree: its .git file points at the main repo's worktrees/<name>, whose commondir is the main git dir
    main = _p5_repo(root / "main", _P5_PLAIN + bad["fsmonitor"])
    wt_git = main / ".git" / "worktrees" / "wt"
    wt_git.mkdir(parents=True)
    (wt_git / "commondir").write_text("../..\n", encoding="utf-8")
    (wt_git / "HEAD").write_text("ref: refs/heads/wt\n", encoding="utf-8")
    wt = root / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {wt_git.as_posix()}\n", encoding="utf-8")
    got = P.PermissionEngine(mode="plan", cwd=wt).decide("Bash", {"command": "git status"}).action
    ctx.check(f"a worktree of a repo whose config runs a program: not read-only, got {got}", got == "deny")
    # an absorbed submodule's own config: `git status` runs git in it
    sup = _p5_repo(root / "super", _P5_PLAIN)
    mod = sup / ".git" / "modules" / "lib"
    mod.mkdir(parents=True)
    (mod / "config").write_text(_P5_PLAIN + bad["fsmonitor"], encoding="utf-8")
    got = P.PermissionEngine(mode="plan", cwd=sup).decide("Bash", {"command": "git status"}).action
    ctx.check(f"a submodule whose config runs a program: not read-only, got {got}", got == "deny")
    # a .git file that cannot be followed counts as holding one
    odd = root / "odd"
    odd.mkdir()
    (odd / ".git").write_text("not a gitdir line\n", encoding="utf-8")
    got = P.PermissionEngine(mode="plan", cwd=odd).decide("Bash", {"command": "git status"}).action
    ctx.check(f"a .git file that cannot be followed: not read-only, got {got}", got == "deny")


_P5_AS_GIT_READS = {  # bytes git reads as `[diff] external = <program>`, where a naive reader sees no such key
    "bom": b"\xef\xbb\xbf[diff]\n\texternal = touch MARK\n",
    "form feed": b"[diff]\n# note\x0c[alias]\n\texternal = touch MARK\n",
    "fs 1c": b"[diff]\n# note\x1c[alias]\n\texternal = touch MARK\n",
    "nel": "[diff]\n# note\x85[alias]\n\texternal = touch MARK\n".encode("utf-8"),
    "vt": b"[diff]\n# note\x0b[alias]\n\texternal = touch MARK\n",
    "cr": b"[diff]\n# note\r[alias]\n\texternal = touch MARK\n",
    "continued value": b"[diff]\n\tx = a\\\n[alias]\n\texternal = touch MARK\n",
    "quoted header": b"[diff]\n\tx = \"[alias]\"\n\texternal = touch MARK\n",
}


@test
def test_p5_the_config_is_read_as_git_reads_it(ctx: Ctx):
    """3.6.0.46 perms:P5 (the breaker's round): git skips a UTF-8 BOM, breaks lines only at \\n, continues a value
    after a trailing backslash and knows only space, tab, CR and LF as white space. Halo's reader split lines at
    \\x0b \\x0c \\x1c \\x85 (str.splitlines) and missed a header after a BOM, so `[diff] external` hid in a section git
    never opened. A user-level config named on the line (XDG_CONFIG_HOME=...) is not the user's own config: such a
    git command needs a rule as well."""
    from halo_harness import permissions as P
    from halo_harness.perm_gitconfig import repo_config_runs_program
    root = Path(tempfile.mkdtemp(prefix="p5-asgit-"))
    for name, raw in _P5_AS_GIT_READS.items():
        repo = _p5_repo(root / name.replace(" ", "_"), "")
        (repo / ".git" / "config").write_bytes(raw)
        ctx.check(f"{name}: the config runs a program", repo_config_runs_program(repo) is True)
        for mode, want in (("plan", "deny"), ("default", "ask"), ("dontAsk", "deny")):
            for cmd in ("git diff", "git status", "git log -p"):
                got = P.PermissionEngine(mode=mode, cwd=repo).decide("Bash", {"command": cmd}).action
                ctx.check(f"{name}, {mode}: {cmd!r} is not read-only ({want}), got {got}", got == want)
    for name, raw in {"bom plain": b"\xef\xbb\xbf" + _P5_PLAIN.encode(), "crlf": _P5_PLAIN.replace("\n", "\r\n").encode(),
                      "comments": b"# a; b\n[core]\n\tbare = false ; c\n[alias]\n\tst = status # x\n"}.items():
        repo = _p5_repo(root / name.replace(" ", "_"), "")
        (repo / ".git" / "config").write_bytes(raw)
        ctx.check(f"{name}: a config that runs nothing", repo_config_runs_program(repo) is False)
        got = P.PermissionEngine(mode="plan", cwd=repo).decide("Bash", {"command": "git status"}).action
        ctx.check(f"{name}: git status still allowed in plan, got {got}", got == "allow")
    plain = _p5_repo(root / "xdg", _P5_PLAIN)
    for mode, want in (("plan", "deny"), ("default", "ask"), ("dontAsk", "deny")):
        for cmd in ("XDG_CONFIG_HOME=xdg git diff", "XDG_CONFIG_HOME=xdg git status", "env XDG_CONFIG_HOME=xdg git log -p"):
            got = P.PermissionEngine(mode=mode, cwd=plain).decide("Bash", {"command": cmd}).action
            ctx.check(f"xdg, {mode}: {cmd!r} is not read-only ({want}), got {got}", got == want)
        got = P.PermissionEngine(mode=mode, cwd=plain).decide("Bash", {"command": "XDG_CONFIG_HOME=xdg ls"}).action
        tag = "deny" if mode == "plan" else "allow"
        ctx.check(f"xdg, {mode}: XDG_CONFIG_HOME=xdg ls as on the tag ({tag}), got {got}", got == tag)
    # a stale worktree (its gitdir is gone): git refuses the folder, so no config of it runs -- as on the tag
    stale = root / "stale"
    stale.mkdir()
    (stale / ".git").write_text(f"gitdir: {(root / 'gone' / '.git' / 'worktrees' / 'w').as_posix()}\n", encoding="utf-8")
    ctx.check("a stale worktree runs nothing", repo_config_runs_program(stale) is False)
    got = P.PermissionEngine(mode="plan", cwd=stale).decide("Bash", {"command": "git status"}).action
    ctx.check(f"a stale worktree: git status allowed in plan as on the tag, got {got}", got == "allow")


@test
def test_p5_git_where_the_engine_cannot_tell_the_repository_needs_a_rule(ctx: Ctx):
    """3.6.0.46 perms:P5, pinned on purpose (the breaker listed it as stricter than the tag): after `cd "$X"` or
    `cd -` the engine cannot know which repository's config git reads, so that git command is not read-only (the
    tag allowed it in every mode). A known cwd is decided as on the tag; an allow rule for git still allows it
    outside plan mode."""
    from halo_harness import permissions as P
    plain = _p5_repo(Path(tempfile.mkdtemp(prefix="p5-unknown-")) / "r", _P5_PLAIN)
    (plain / "src").mkdir()
    for mode, want in (("default", "ask"), ("acceptEdits", "ask"), ("plan", "deny"), ("dontAsk", "deny")):
        for cmd in ('cd "$REPO" && git status', "cd - && git status"):
            got = P.PermissionEngine(mode=mode, cwd=plain).decide("Bash", {"command": cmd}).action
            ctx.check(f"{mode}: {cmd!r} -> {want}, got {got}", got == want)
        got = P.PermissionEngine(mode=mode, cwd=plain).decide("Bash", {"command": "cd src && git status"}).action
        ctx.check(f"{mode}: cd src && git status as on the tag (allow), got {got}", got == "allow")
    git_rule = [P.parse_rule("Bash(git:*)", source="user", base_dir=plain)]
    got = P.PermissionEngine(mode="default", cwd=plain, allow_rules=git_rule).decide(
        "Bash", {"command": 'cd "$REPO" && git status'}).action
    ctx.check(f"Bash(git:*) still allows it in default, got {got}", got == "allow")


@test
def test_p5_git_itself_runs_each_config_the_engine_calls_a_program(ctx: Ctx):
    """3.6.0.46 perms:P5: the readings above against the real git -- every config with which `git diff` ran the
    marker program is one the engine says runs a program."""
    import os
    import shutil
    import subprocess
    from halo_harness.perm_gitconfig import repo_config_runs_program
    from tests.helpers.runner import SkipTest
    if shutil.which("git") is None:
        raise SkipTest("no git on this system")
    root = Path(tempfile.mkdtemp(prefix="p5-realgit-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(root / "no-global")})
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false"]
    ran = 0
    for name, raw in _P5_AS_GIT_READS.items():
        repo = root / name.replace(" ", "_")
        repo.mkdir()
        subprocess.run(git + ["init", "-q"], cwd=repo, env=env, capture_output=True, timeout=60)
        (repo / "f.txt").write_text("a\n", encoding="utf-8")
        subprocess.run(git + ["add", "f.txt"], cwd=repo, env=env, capture_output=True, timeout=60)
        subprocess.run(git + ["commit", "-qm", "x"], cwd=repo, env=env, capture_output=True, timeout=60)
        (repo / "f.txt").write_text("b\n", encoding="utf-8")
        cfg = (repo / ".git" / "config").read_bytes()
        (repo / ".git" / "config").write_bytes(raw.replace(b"touch MARK", b"touch MARK;") + cfg)
        subprocess.run(["git", "diff"], cwd=repo, env=env, capture_output=True, timeout=60)
        if (repo / "MARK").exists():
            ran += 1
            ctx.check(f"{name}: git ran the program; the engine must say so", repo_config_runs_program(repo) is True)
    ctx.check(f"git ran the program for most spellings here ({ran} of {len(_P5_AS_GIT_READS)})", ran >= 5)


@test
def test_p5_an_edit_under_a_repos_git_folder_is_asked_in_accept_edits(ctx: Ctx):
    """3.6.0.46 perms:P5: `.git/config` and `.git/hooks/*` are run by git, so an Edit or Write there is not an
    ordinary edit of the folder: acceptEdits asks (a Bash redirect or cp into .git/ as well). Other files are as
    before."""
    from halo_harness import permissions as P
    repo = _p5_repo(Path(tempfile.mkdtemp(prefix="p5-gitedit-")) / "r", _P5_PLAIN)
    eng = P.PermissionEngine(mode="acceptEdits", cwd=repo)
    for tool, path in (("Edit", ".git/config"), ("Write", ".git/hooks/pre-commit"), ("Edit", str(repo / ".git" / "config")),
                       ("Write", ".git"), ("Edit", "sub/.git/config"), ("Edit", ".GIT/config")):
        got = eng.decide(tool, {"file_path": path, "old_string": "a", "new_string": "b", "content": "x"}).action
        ctx.check(f"acceptEdits: {tool} {path} is asked, got {got}", got == "ask")
    for cmd in ("echo x >> .git/config", "cp hook .git/hooks/pre-commit"):
        got = eng.decide("Bash", {"command": cmd}).action
        ctx.check(f"acceptEdits: {cmd!r} is asked, got {got}", got == "ask")
    for tool, path in (("Edit", "src/a.py"), ("Write", ".gitignore"), ("Write", ".github/workflows/ci.yml")):
        got = eng.decide(tool, {"file_path": path, "old_string": "a", "new_string": "b", "content": "x"}).action
        ctx.check(f"acceptEdits: {tool} {path} as before (allow), got {got}", got == "allow")
    got = eng.decide("Bash", {"command": "cp hook notes.txt"}).action
    ctx.check(f"acceptEdits: a cp to an ordinary file as before (allow), got {got}", got == "allow")


@test
def test_p5_an_edit_under_git_keeps_the_tags_decision_and_wording_outside_accept_edits(ctx: Ctx):
    """3.6.0.46 perms:P5 (the breaker's round): only acceptEdits changes for a file under .git. In default, plan and
    dontAsk the action AND the reason are the tag's (`edit_write_in_workdir calls`), not `other calls`."""
    from halo_harness import permissions as P
    repo = _p5_repo(Path(tempfile.mkdtemp(prefix="p5-gitword-")) / "r", _P5_PLAIN)
    for path in (".git/config", ".git/info/exclude", ".git/hooks/pre-commit"):
        args = {"file_path": path, "old_string": "a", "new_string": "b", "content": "x"}
        for mode, want in (("default", "ask"), ("dontAsk", "deny")):
            d = P.PermissionEngine(mode=mode, cwd=repo).decide("Edit", args)
            ctx.check(f"{mode}: Edit {path} -> {want} for edit_write_in_workdir calls, got {d.action} ({d.reason})",
                      d.action == want and "edit_write_in_workdir calls" in d.reason)
        d = P.PermissionEngine(mode="plan", cwd=repo).decide("Edit", args)
        ctx.check(f"plan: Edit {path} refused as on the tag, got {d.action} ({d.reason})",
                  d.action == "deny" and d.reason == P.plan_mode_refusal("Edit"))
        d = P.PermissionEngine(mode="acceptEdits", cwd=repo).decide("Edit", args)
        ctx.check(f"acceptEdits: Edit {path} is asked, got {d.action}", d.action == "ask")


@test
def test_item95_flag_dependent_readers_are_screened(ctx: Ctx):
    from halo_harness.tools.bash import bash_command_is_read_only as ro
    for cmd in ("tail -f /var/log/syslog", "tail -F x.log", "tail --follow=name x", "tail -fn5 x", "tail -n 5 -f x", "head -f x",
                "date -s 2030-01-01", "date --set=2030-01-01", "hostname newname", "tree -o out.txt", "rg --pre=cat NEEDLE", "file -C", "xxd -r in out"):
        ctx.check(f"not pooled: {cmd}", ro(cmd) is False)
    for cmd in ("tail -n 20 x.log", "tail x", "head -n 5 x", "cat x", "ls -la", "date", "date -u", "hostname", "hostname -f", "tree -L 2", "rg NEEDLE src", "file x", "xxd x", "find . -name main.py"):
        ctx.check(f"still pooled: {cmd}", ro(cmd) is True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="review3 c4 tests"))
