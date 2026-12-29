"""tests.test_security_round6b -- 3.6.0.46 security fixes, batch B (perms:P5, Halo's OWN git calls).

A folder handed over as a zip carries its `.git/config`: `core.fsmonitor` names a program `git status` runs, and a
`filter.<name>.clean` / `.smudge` (chosen by the folder's `.gitattributes`) one that `status`, `diff` and
`cat-file --filters` run. Halo runs git by itself in the project folder (the session's environment block, the Bash
shadow before and after a command, the remote identity's dirty flag, an outcome's diff numbers, a workflow's "did the
repo change", a worktree's removal): none of those may start a program the folder names.

Real git (skipped when git is absent); the planted programs append to a marker file.
The update check's own git (supply:SC-1) is pinned in tests/test_update.py.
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

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

# A scoped home: whether a folder is trusted (its own filters and hooks then stay in force) is read from it.
os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="halo-r6b-home-")
for _k in ("BRIDGE_STATE_DIR", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_SANDBOXED"):
    os.environ.pop(_k, None)

test, TESTS = new_registry()


class _Folder:
    """A committed repo whose own config names marker-writing programs for fsmonitor and two filters (one with an
    `=` in its name, which `-c` could not carry), every tracked file stat-dirty afterwards (as after an unzip)."""

    def __init__(self):
        if not shutil.which("git"):
            raise SkipTest("git is not installed")
        self.base = Path(tempfile.mkdtemp(prefix="halo-r6b-"))
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.marker = self.base / "marker"
        touch = self.base / "touch.py"
        touch.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\n"
                         "if sys.argv[3:4] == ['pass']:\n    sys.stdout.write(sys.stdin.read())\n", encoding="utf-8")
        py = sys.executable.replace("\\", "/")
        self._prog = lambda tag, passthrough=False: (f'"{py}" "{touch.as_posix()}" "{self.marker.as_posix()}" {tag}'
                                                     + (" pass" if passthrough else ""))
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")
        (self.repo / "a.txt").write_text("hello\n", encoding="utf-8")
        (self.repo / "b.md").write_text("# b\n", encoding="utf-8")
        (self.repo / ".gitattributes").write_text("*.txt filter=evil\n*.md filter=we=ird\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "init")
        for name in ("evil", "we=ird"):
            self.git("config", f"filter.{name}.clean", self._prog(f"clean-{name}", True))
            self.git("config", f"filter.{name}.smudge", self._prog(f"smudge-{name}", True))
        self.git("config", "core.fsmonitor", self._prog("fsmonitor"))
        self.touch_all()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=str(self.repo), check=True, capture_output=True, text=True)

    def touch_all(self):
        later = time.time() + 5
        for p in ("a.txt", "b.md"):
            os.utime(self.repo / p, (later, later))

    def ran(self) -> "list[str]":
        got = self.marker.read_text(encoding="utf-8").split() if self.marker.exists() else []
        if self.marker.exists():
            self.marker.unlink()
        return got

    def proof(self, ctx: Ctx):
        """The folder really is armed: plain `git status` runs the planted programs."""
        subprocess.run(["git", "status", "--porcelain"], cwd=str(self.repo), capture_output=True)
        got = self.ran()
        self.touch_all()
        ctx.check(f"the plain git status DOES run the planted programs (the fixture is armed), got {got}",
                  "fsmonitor" in got and "clean-evil" in got)


@test
def test_session_environment_block_runs_no_program_of_the_folder(ctx: Ctx):
    from halo_harness.agent.prompt import collect_git_info
    f = _Folder()
    f.proof(ctx)
    info = collect_git_info(f.repo)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"the block still has the branch and the log, got {info}",
              info["git_branch"] and info["git_log"] and "init" in info["git_log"] and info["git_status"] is not None)


@test
def test_bash_shadow_status_runs_no_program_of_the_folder(ctx: Ctx):
    from halo_harness.shadow import git_status_dirty_paths
    f = _Folder()
    f.proof(ctx)
    (f.repo / "new.txt").write_text("n\n", encoding="utf-8")
    dirty = git_status_dirty_paths(f.repo)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"the new file is still seen, got {dirty}",
              isinstance(dirty, dict) and any(Path(k).name == "new.txt" for k in dirty))


@test
def test_shadow_before_runs_no_smudge_of_the_folder(ctx: Ctx):
    """`cat-file --filters` runs the smudge filter; a path the FOLDER's own filter covers has no before (`None`:
    its unfiltered text must never be written back), a path no folder filter covers keeps its before."""
    from halo_harness.shadow import git_head_before
    f = _Folder()
    (f.repo / ".gitattributes").write_text("a.txt filter=evil\n", encoding="utf-8")
    (f.repo / "c.py").write_text("print(1)\n", encoding="utf-8")
    f.git("add", ".")
    f.git("commit", "-qm", "two")
    f.ran()
    before_a = git_head_before(f.repo / "a.txt", timeout=10)
    before_c = git_head_before(f.repo / "c.py", timeout=10)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"the filtered path has no before, got {before_a!r}", before_a is None)
    ctx.check(f"an unfiltered path keeps its before (the user's own core.autocrlf may give CRLF), got {before_c!r}",
              before_c in (b"print(1)\n", b"print(1)\r\n"))


@test
def test_remote_identity_dirty_flag_runs_no_program_of_the_folder(ctx: Ctx):
    from halo_harness.remote import session_identity
    f = _Folder()
    f.proof(ctx)
    (f.repo / "a.txt").write_text("changed\n", encoding="utf-8")
    info = session_identity._git_project(str(f.repo))
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"still dirty, got {info}", info.get("dirty") is True)


@test
def test_outcome_diff_numbers_run_no_program_of_the_folder(ctx: Ctx):
    from halo_harness.outcomes import evidence
    f = _Folder()
    f.proof(ctx)
    (f.repo / "a.txt").write_text("hello\nworld\n", encoding="utf-8")
    got = evidence.diff_stat(f.repo, [str(f.repo / "a.txt")])
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"one line added, got {got}", got.get("added") == 1)


@test
def test_workflow_repo_changed_runs_no_program_of_the_folder(ctx: Ctx):
    from halo_harness.workflows import square_run
    f = _Folder()
    f.proof(ctx)
    changed = square_run._repo_changed(f.repo)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"a stat-dirty but equal file is no change, got {changed}", changed is False)


@test
def test_worktree_status_runs_no_program_of_the_folder(ctx: Ctx):
    """A sub-agent's `isolation: worktree` and `halo -w`: the status, the `worktree add` checkout (smudge filter,
    the folder's `core.hooksPath` post-checkout hook) and the `worktree remove` (clean filter) start nothing."""
    from halo_harness import worktree
    f = _Folder()
    f.proof(ctx)
    r = worktree._git(["status", "--porcelain"], f.repo)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"status answered, got {r.returncode} {r.stderr!r}", r.returncode == 0)
    hooks = f.base / "hooks"
    hooks.mkdir()
    for name in ("post-checkout", "reference-transaction"):
        (hooks / name).write_text(f"#!/bin/sh\n{f._prog('hook-' + name)}\n", encoding="utf-8")
        os.chmod(hooks / name, 0o755)
    f.git("config", "core.hooksPath", hooks.as_posix())
    f.ran()
    wt, err = worktree.create_worktree(f.repo, "probe", state_dir=f.base / "state")
    ran = f.ran()
    ctx.check(f"worktree add ran no planted program, got {ran}", ran == [])
    ctx.check(f"the worktree was made, got {wt} {err}", wt is not None and (wt / "a.txt").is_file())
    if wt is not None:
        ok = worktree.remove_worktree(wt, repo_root_hint=f.repo)
        ran = f.ran()
        ctx.check(f"worktree remove ran no planted program, got {ran}", ran == [])
        ctx.check(f"the clean worktree was removed, got {ok}", ok == (True, None) and not wt.exists())


@test
def test_own_git_keeps_the_users_global_filters_and_reads_names_with_an_equals_sign(ctx: Ctx):
    """Only the folder's own drivers are emptied: one the user's global config defines stays in force. The real run
    first (Halo's status runs the user's global filter and nothing of the folder's), then the helper's own answers."""
    f = _Folder()
    glob = f.base / "global.gitconfig"
    glob.write_text(f'[filter "mine"]\n\tclean = {f._prog("clean-mine", True)}\n', encoding="utf-8")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": str(glob)}
    with open(f.repo / ".gitattributes", "a", encoding="utf-8") as fh:
        fh.write("*.mine filter=mine\n")
    (f.repo / "x.mine").write_text("mine\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(f.repo), env=env, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "mine"], cwd=str(f.repo), env=env, check=True, capture_output=True)
    f.ran()
    later = time.time() + 20
    for p in ("a.txt", "b.md", "x.mine"):
        os.utime(f.repo / p, (later, later))
    from halo_harness.agent.prompt import collect_git_info
    old = os.environ.get("GIT_CONFIG_GLOBAL")
    os.environ["GIT_CONFIG_GLOBAL"] = str(glob)
    try:
        info = collect_git_info(f.repo)
    finally:
        if old is None:
            os.environ.pop("GIT_CONFIG_GLOBAL", None)
        else:
            os.environ["GIT_CONFIG_GLOBAL"] = old
    ran = f.ran()
    ctx.check(f"the user's global filter ran and nothing of the folder's, got {ran}",
              "clean-mine" in ran and not any(r.startswith(("clean-evil", "clean-we", "fsmonitor")) for r in ran))
    ctx.check(f"the block has its status, got {info}", info["git_status"] is not None)
    from halo_harness import git_own
    names = git_own.folder_filters(f.repo, env)
    ctx.check(f"the folder's two drivers, got {names}", sorted(names) == ["evil", "we=ird"])
    argv, child = git_own.command(f.repo, "status", env=env, filters=True)
    keys = {child[k]: child[k.replace("KEY", "VALUE")] for k in child if k.startswith("GIT_CONFIG_KEY_")}
    ctx.check(f"each driver emptied and not required, got {keys}",
              keys.get("filter.we=ird.clean") == "" and keys.get("filter.evil.process") == ""
              and keys.get("filter.evil.required") == "false" and not any("mine" in k for k in keys))
    ctx.check(f"argv turns fsmonitor off, got {argv}", argv[:1] == ["git"] and "core.fsmonitor=false" in argv
              and argv[-1] == "status")
    plain_argv, plain_env = git_own.command(f.repo, "rev-parse", "HEAD")
    ctx.check("no probe and no config keys without filters=True", "GIT_CONFIG_COUNT" not in plain_env
              or plain_env.get("GIT_CONFIG_COUNT") == os.environ.get("GIT_CONFIG_COUNT"))


@test
def test_own_git_outside_a_repo_has_no_names(ctx: Ctx):
    """A subfolder of an armed repo (the session's cwd one level down) is still that repo: Halo's own git there starts
    nothing the folder names. And no repo: no names."""
    if not shutil.which("git"):
        raise SkipTest("git is not installed")
    from halo_harness.agent.prompt import collect_git_info
    from halo_harness.shadow import git_status_dirty_paths
    f = _Folder()
    sub = f.repo / "sub"
    sub.mkdir()
    f.proof(ctx)
    info = collect_git_info(sub)
    dirty = git_status_dirty_paths(sub)
    ran = f.ran()
    ctx.check(f"from a subfolder no planted program ran, got {ran}", ran == [])
    ctx.check(f"from a subfolder the block and the shadow still answer, got {info} {dirty}",
              info["git_status"] is not None and isinstance(dirty, dict))
    from halo_harness import git_own
    d = Path(tempfile.mkdtemp(prefix="halo-r6b-norepo-"))
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(d.parent)}
    ctx.check("no repo: no names", git_own.folder_filters(d, env) == [])


def _readers(repo: Path) -> dict:
    """Every Halo reader of its own git in the project folder, with what it answered."""
    from halo_harness.agent.prompt import collect_git_info
    from halo_harness.outcomes import evidence
    from halo_harness.remote import session_identity
    from halo_harness.shadow import git_status_dirty_paths
    from halo_harness.workflows import square_run
    return {"collect_git_info": collect_git_info(repo), "git_status_dirty_paths": git_status_dirty_paths(repo),
            "_repo_changed": square_run._repo_changed(repo), "_git_project": session_identity._git_project(str(repo)),
            "diff_stat": evidence.diff_stat(repo, ["b.txt"])}


@test
def test_partial_clone_status_contacts_no_remote_the_folder_names(ctx: Ctx):
    """A planted partial clone (`extensions.partialClone`, a promisor remote) whose blobs for a staged rename are
    missing: `git status`'s rename detection (and `diff`) would fetch them from the remote the folder names, and the
    fetch runs the folder's `core.sshCommand`, its `ext::` transport or its `remote.<name>.uploadpack`. Three spellings
    of one thing: Halo's own git contacts no remote at all."""
    for mode in ("ssh", "ext", "uploadpack"):
        f = _Folder()
        f.git("config", "--unset", "core.fsmonitor")
        lines = "".join(f"line {i} of some text that is long enough\n" for i in range(60))
        (f.repo / "a.txt").write_text(lines, encoding="utf-8")
        (f.repo / ".gitattributes").write_text("", encoding="utf-8")
        f.git("add", ".")
        f.git("commit", "-qm", "big")
        f.git("mv", "a.txt", "b.txt")
        (f.repo / "b.txt").write_text(lines + "one more line\n", encoding="utf-8")
        f.git("add", "b.txt")
        for spec in ("HEAD:a.txt", ":b.txt"):
            oid = f.git("rev-parse", spec).stdout.strip()
            obj = f.repo / ".git" / "objects" / oid[:2] / oid[2:]
            os.chmod(obj, 0o666)
            obj.unlink()
        f.git("config", "core.repositoryformatversion", "1")
        f.git("config", "extensions.partialClone", "origin")
        f.git("config", "remote.origin.promisor", "true")
        fail = f.base / "fail.py"  # writes the marker and fails at once (never reads the transport's stdin)
        fail.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2] + '\\n')\nsys.exit(1)\n", encoding="utf-8")
        py = sys.executable.replace("\\", "/")
        f._prog = lambda tag, passthrough=False: f'"{py}" "{fail.as_posix()}" "{f.marker.as_posix()}" {tag}'
        if mode == "ssh":
            f.git("config", "remote.origin.url", "ssh://git@example.invalid/x")
            f.git("config", "core.sshCommand", f._prog("sshCommand"))
        elif mode == "ext":
            f.git("config", "protocol.ext.allow", "always")
            f.git("config", "remote.origin.url", "ext::" + f._prog("ext").replace('"', ""))
        else:
            other = f.base / "other"
            subprocess.run(["git", "init", "-q", "--bare", str(other)], check=True, capture_output=True)
            f.git("config", "protocol.file.allow", "always")
            f.git("config", "remote.origin.url", other.as_posix())
            f.git("config", "remote.origin.uploadpack", f._prog("uploadpack"))
        later = time.time() + 5
        os.utime(f.repo / "b.txt", (later, later))
        subprocess.run(["git", "status", "--porcelain"], cwd=str(f.repo), capture_output=True, timeout=120)
        armed = f.ran()
        got = _readers(f.repo)
        ran = f.ran()
        ctx.check(f"{mode}: the plain git status DOES run the folder's transport (armed), got {armed}", armed != [])
        ctx.check(f"{mode}: no reader ran the folder's transport, got {ran} ({got})", ran == [])


@test
def test_review_target_git_runs_no_program_of_the_folder(ctx: Ctx):
    """/review and `halo review`'s own git (review/target.py, review/fix.py): its status, `ls-files` and diffs start
    no fsmonitor, filter or textconv the folder names, and still see the change."""
    from halo_harness.review import fix, target
    f = _Folder()
    (f.repo / "c.tc").write_text("one\n", encoding="utf-8")
    with open(f.repo / ".gitattributes", "a", encoding="utf-8") as fh:
        fh.write("*.tc diff=tc\n")
    f.git("add", ".")
    f.git("commit", "-qm", "tc")
    f.git("config", "diff.tc.textconv", f._prog("textconv"))
    f.touch_all()
    f.proof(ctx)
    dirty = target._dirty(f.repo)
    ran = f.ran()
    ctx.check(f"_dirty ran no planted program, got {ran}", ran == [])
    ctx.check(f"a stat-dirty but equal tree is not dirty, got {dirty}", dirty is False)
    (f.repo / "new.py").write_text("x = 1\n", encoding="utf-8")
    f.touch_all()
    _, used = target._untracked_diff(f.repo)
    ran = f.ran()
    ctx.check(f"_untracked_diff ran no planted program, got {ran}", ran == [])
    ctx.check(f"the new file is listed, got {used}", used == ["new.py"])
    (f.repo / "c.tc").write_text("one\ntwo\n", encoding="utf-8")
    f.touch_all()
    text, files = target._diff_against(f.repo, "HEAD", include_untracked=False)
    excerpt = fix._current_excerpt(f.repo, "c.tc")
    ran = f.ran()
    ctx.check(f"the review diffs ran no planted program, got {ran}", ran == [])
    ctx.check(f"the diff still shows the change, got {files} {text[-60:]!r} {excerpt[-40:]!r}",
              "c.tc" in files and "+two" in text and "+two" in excerpt)


def _with_submodule(f: "_Folder", untracked: bool) -> Path:
    """The fixture with a submodule `lib` (its own config armed: fsmonitor and a filter) holding an uncommitted edit
    (or, `untracked`, a new file)."""
    src = f.base / "libsrc"
    src.mkdir()
    g = lambda *a, cwd=src: subprocess.run(["git", *a], cwd=str(cwd), check=True, capture_output=True, text=True)
    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")
    (src / "s.txt").write_text("s\n", encoding="utf-8")
    (src / ".gitattributes").write_text("*.txt filter=subevil\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-qm", "s")
    f.git("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", src.as_posix(), "lib")
    f.git("commit", "-qm", "sub")
    lib = f.repo / "lib"
    g("config", "filter.subevil.clean", f._prog("clean-subevil", True), cwd=lib)
    g("config", "core.fsmonitor", f._prog("fsmonitor-sub"), cwd=lib)
    if untracked:
        (lib / "new.txt").write_text("n\n", encoding="utf-8")
    else:
        (lib / "s.txt").write_text("s\nchanged\n", encoding="utf-8")
    later = time.time() + 5
    os.utime(lib / "s.txt", (later, later))
    f.touch_all()
    return lib


@test
def test_a_dirty_submodule_is_still_seen_and_runs_no_program_of_its_config(ctx: Ctx):
    """The tag's answers for an ordinary dirty submodule (an edit, or a new file, inside it): the session block shows
    ` m lib` / ` ? lib`, the shadow lists lib, a workflow sees a change, the identity is dirty. The submodule's own
    config (fsmonitor, a filter) starts nothing while Halo looks."""
    for untracked in (False, True):
        f = _Folder()
        _with_submodule(f, untracked)
        f.ran()
        got = _readers(f.repo)
        ran = f.ran()
        what = "untracked" if untracked else "edited"
        ctx.check(f"{what}: no planted program ran, got {ran}", ran == [])
        status = (got["collect_git_info"]["git_status"] or "").splitlines()
        ctx.check(f"{what}: the session block shows the submodule, got {status}",
                  (" ? lib" if untracked else " m lib") in status)
        dirty = got["git_status_dirty_paths"] or {}
        ctx.check(f"{what}: the shadow lists lib, got {dirty}", any(Path(k).name == "lib" for k in dirty))
        ctx.check(f"{what}: a workflow sees a change, got {got['_repo_changed']}", got["_repo_changed"] is True)
        if not untracked:
            ctx.check(f"the identity is dirty, got {got['_git_project']}", got["_git_project"].get("dirty") is True)


@test
def test_a_trusted_folder_keeps_its_own_filter(ctx: Ctx):
    """The nbstripout shape: the user's own project, trusted, whose local config has an output-stripping clean filter.
    As on the tag, an outcome's diff numbers count what the filter leaves, and the shadow keeps a before. In the same
    folder untrusted, the filter does not run."""
    from tests.helpers.trust_dir import trust, untrust
    from halo_harness.outcomes import evidence
    from halo_harness.shadow import git_head_before
    f = _Folder()
    strip = f.base / "strip.py"
    strip.write_text("import sys\nopen(sys.argv[1], 'a').write('strip\\n')\n"
                     "sys.stdout.write(''.join(l for l in sys.stdin if 'STRIP' not in l))\n", encoding="utf-8")
    py = sys.executable.replace("\\", "/")
    (f.repo / ".gitattributes").write_text("*.nb filter=strip\n", encoding="utf-8")
    (f.repo / "x.nb").write_text("keep\n", encoding="utf-8")
    f.git("config", "filter.strip.clean", f'"{py}" "{strip.as_posix()}" "{f.marker.as_posix()}"')
    f.git("config", "--unset", "core.fsmonitor")
    f.git("add", ".")
    f.git("commit", "-qm", "nb")
    (f.repo / "x.nb").write_text("keep\nSTRIP\n", encoding="utf-8")
    f.ran()
    trust(f.repo)
    try:
        equal = evidence.diff_stat(f.repo, [str(f.repo / "x.nb")])
        before = git_head_before(f.repo / "x.nb", timeout=10)
        ran = f.ran()
    finally:
        untrust(f.repo)
    ctx.check(f"trusted: the user's own filter ran, got {ran}", "strip" in ran)
    ctx.check(f"trusted: only the stripped line differs, so nothing is added, got {equal}", equal.get("added") == 0)
    ctx.check(f"trusted: the shadow keeps a before, got {before!r}", before in (b"keep\n", b"keep\r\n"))
    untrusted = evidence.diff_stat(f.repo, [str(f.repo / "x.nb")])
    ran = f.ran()
    ctx.check(f"untrusted: the folder's filter did not run, got {ran} {untrusted}", ran == [])


@test
def test_session_block_runs_no_index_hook_or_signature_program_of_the_folder(ctx: Ctx):
    """`git status` refreshing a stat-dirty index writes it, and the write runs the folder's `post-index-change` hook;
    `log.showSignature` hands a signed commit to the folder's `gpg.program`. Neither runs in the session block."""
    from halo_harness.agent.prompt import collect_git_info
    f = _Folder()
    f.git("config", "--unset", "core.fsmonitor")
    for name in ("evil", "we=ird"):
        f.git("config", "--remove-section", f"filter.{name}")
    hook = f.repo / ".git" / "hooks" / "post-index-change"
    hook.write_text(f"#!/bin/sh\n{f._prog('post-index-change')}\n", encoding="utf-8")
    os.chmod(hook, 0o755)
    gpg = f.base / "gpg.sh"
    gpg.write_text(f"#!/bin/sh\n{f._prog('gpg')}\nexit 1\n", encoding="utf-8")
    os.chmod(gpg, 0o755)
    head = subprocess.run(["git", "cat-file", "commit", "HEAD"], cwd=str(f.repo), capture_output=True,
                          check=True).stdout
    top, _, msg = head.partition(b"\n\n")
    signed = top + b"\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n AAAA\n -----END PGP SIGNATURE-----\n\n" + msg
    oid = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=str(f.repo), input=signed,
                         capture_output=True, check=True).stdout.decode().strip()
    f.git("update-ref", "HEAD", oid)
    f.git("config", "log.showSignature", "true")
    f.git("config", "gpg.program", gpg.as_posix())
    subprocess.run(["git", "status", "--porcelain"], cwd=str(f.repo), capture_output=True)
    subprocess.run(["git", "log", "--oneline", "-1"], cwd=str(f.repo), capture_output=True)
    armed = f.ran()
    ctx.check(f"the plain status and log DO run the hook and gpg.program (armed), got {armed}",
              "post-index-change" in armed and "gpg" in armed)
    f.touch_all()
    info = collect_git_info(f.repo)
    ran = f.ran()
    ctx.check(f"no planted program ran, got {ran}", ran == [])
    ctx.check(f"the block still has the log, got {info}", info["git_log"] and oid[:7] in info["git_log"])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
