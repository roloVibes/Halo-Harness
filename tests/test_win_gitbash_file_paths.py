r"""tests.test_win_gitbash_file_paths -- Halo 3.6.0.51: on Windows the Bash tool is Git Bash, whose output spells a
file `/c/<folder>/f.py`. The Read, Edit, Write, NotebookEdit, Glob and Grep tools, and the permission engine before
them, read that spelling as drive C, as Git Bash does (perm_shell.windows_drive_path, which keeps the shell side's own
reading, `_msys_drive`): the engine judges the real file, rules written for it apply, and the tool opens it.
The pure-function tests take windows=True/False and run everywhere; the engine and tool halves run on Windows only
(they build real paths from a temp folder); the POSIX half runs off Windows only.
Run: python -m tests.test_win_gitbash_file_paths
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once  # noqa: E402
ensure_scoped_state_dir_once()
ensure_default_provider_credentials()

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
WIN = os.name == "nt"

# Git-Bash spellings read as a drive -> the Windows spelling.
_DRIVE = {
    "/c/data/proj/f.py": "C:\\data\\proj\\f.py",
    "/C/data/f.py": "C:\\data\\f.py",
    "/d": "D:\\",
    "/d/": "D:\\",
    "/c/data/proj/": "C:\\data\\proj",
    "/cygdrive/c/data/f.py": "C:\\data\\f.py",
    "/proc/cygdrive/e/x/y.txt": "E:\\x\\y.txt",
    "/c/data//proj/./f.py": "C:\\data\\proj\\f.py",
    "/c/data/sub/../f.py": "C:\\data\\f.py",
}
# Everything else is returned as it came.
_KEEP = ["C:\\data\\f.py", "C:/data/f.py", "c:/data", "D:", "//host/share/f.py", "\\\\host\\share\\f.py",
         "//?/C:/data/f.py", "\\\\?\\C:\\data\\f.py", "//./C:/data", "f.py", "sub/f.py", "./f.py", "../f.py",
         "rel/c/x", "/cc/x", "/mnt/c/data/f.py", "/tmp/x.txt", "/usr/bin/x", "/etc/hosts", "/home", "/dev/null",
         "/", "", "~/f.py"]


def _gb(p: Path) -> str:
    """The Git-Bash spelling of a Windows path: C:\\a\\b -> /c/a/b."""
    s = p.as_posix()
    return "/" + s[0].lower() + s[2:]


# ---- the pure function ------------------------------------------------------------------------------------------

@test
def test_a_git_bash_drive_path_gets_its_windows_spelling(ctx: Ctx):
    from halo_harness.perm_shell import bash_drive_path, windows_drive_path
    for raw, want in _DRIVE.items():
        got = windows_drive_path(raw, windows=True)
        ctx.check(f"windows: {raw} -> {want}, got {got!r}", got == want)
        ctx.check(f"{raw}: the same reading as the shell side", got == str(PureWindowsPath(bash_drive_path(raw, True))))
        ctx.check(f"{raw}: pathlib prints it the same", str(PureWindowsPath(got)) == got)
        ctx.check(f"{raw}: a second pass changes nothing", windows_drive_path(got, windows=True) == got)
    for raw in _KEEP:
        got = windows_drive_path(raw, windows=True)
        ctx.check(f"windows: {raw!r} is left as it is, got {got!r}", got == raw)
    for raw in (None, 5, b"/c/x"):
        ctx.check(f"windows: non-string {raw!r} is left as it is", windows_drive_path(raw, windows=True) is raw)


@test
def test_off_windows_nothing_is_changed(ctx: Ctx):
    from halo_harness.perm_shell import windows_drive_glob, windows_drive_path
    for raw in list(_DRIVE) + _KEEP:
        ctx.check(f"not Windows: {raw!r} is an ordinary path", windows_drive_path(raw, windows=False) == raw)
    for raw in ("/c/data/*.py", "/cygdrive/c/**/*.txt", "/c/*"):
        ctx.check(f"not Windows: pattern {raw!r} unchanged", windows_drive_glob(raw, windows=False) == raw)


@test
def test_an_absolute_glob_pattern_gets_its_drive_head(ctx: Ctx):
    from halo_harness.perm_shell import windows_drive_glob
    cases = {"/c/data/*.py": "C:\\data\\*.py", "/c/data/**/x/*.txt": "C:\\data\\**\\x\\*.txt", "/c/*": "C:\\*",
             "/cygdrive/d/src/[ab].py": "D:\\src\\[ab].py", "/c/data/f.py": "C:\\data\\f.py"}
    for raw, want in cases.items():
        got = windows_drive_glob(raw, windows=True)
        ctx.check(f"windows: pattern {raw} -> {want}, got {got!r}", got == want)
    for raw in ("*.py", "**/*.py", "src/*.py", "/tmp/*", "/*", "C:/data/*", "//host/share/*", "rel/c/*", "", None):
        ctx.check(f"windows: pattern {raw!r} unchanged", windows_drive_glob(raw, windows=True) == raw)


# ---- the engine (Windows) ---------------------------------------------------------------------------------------

def _win_lab() -> dict:
    if not WIN:
        raise SkipTest("Git Bash paths: runs on Windows")
    root = Path(tempfile.mkdtemp(prefix="gbpath-")).resolve()
    work = root / "work"
    (work / ".git").mkdir(parents=True)
    (work / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (work / "f.py").write_text("a = 1\n", encoding="utf-8")
    (work / "secret.txt").write_text("FAKE\n", encoding="utf-8")
    (root / "outside.txt").write_text("out\n", encoding="utf-8")
    return {"root": root, "work": work}


def _tools() -> dict:
    from halo_harness.tools.edit import EditTool
    from halo_harness.tools.glob_tool import GlobTool
    from halo_harness.tools.grep_tool import GrepTool
    from halo_harness.tools.notebook_edit import NotebookEditTool
    from halo_harness.tools.read import ReadTool
    from halo_harness.tools.write import WriteTool
    return {"Read": ReadTool(), "Edit": EditTool(), "Write": WriteTool(), "NotebookEdit": NotebookEditTool(),
            "Glob": GlobTool(), "Grep": GrepTool()}


def _input(name: str, path: str) -> dict:
    if name == "Read":
        return {"file_path": path}
    if name == "Edit":
        return {"file_path": path, "old_string": "a", "new_string": "b"}
    if name == "Write":
        return {"file_path": path, "content": "x"}
    if name == "NotebookEdit":
        return {"notebook_path": path, "new_source": "x", "cell_id": "a"}
    return {"pattern": "*" if name == "Glob" else "FAKE", "path": path}


def _pair(eng, name: str, win: Path):
    tools = _tools()
    a = eng.decide(name, _input(name, str(win)), tool=tools[name])
    b = eng.decide(name, _input(name, _gb(win)), tool=tools[name])
    return (a.action, a.source), (b.action, b.source), b


def _engine(cwd: Path, mode: str, **rules):
    from halo_harness import permissions as P
    return P.PermissionEngine(mode=mode, cwd=cwd, **rules)


@test
def test_edit_inside_the_folder_by_its_git_bash_spelling(ctx: Ctx):
    lab = _win_lab()
    work = lab["work"]
    eng = _engine(work, "acceptEdits")
    for name in ("Read", "Edit"):
        win, gb, d = _pair(eng, name, work / "f.py")
        ctx.check(f"acceptEdits: {name} by /c/... is answered as by C:\\..., got {gb} vs {win} ({d.reason})", gb == win)
        ctx.check(f"acceptEdits: {name} inside the folder is allowed, got {gb}", gb[0] == "allow")


@test
def test_the_engine_judges_the_real_file(ctx: Ctx):
    lab = _win_lab()
    work, root = lab["work"], lab["root"]
    eng = _engine(work, "acceptEdits")
    win, gb, d = _pair(eng, "Edit", work / ".git" / "config")
    ctx.check(f"acceptEdits: Edit of .git/config by /c/... as by C:\\..., got {gb} vs {win} ({d.reason})", gb == win)
    for name in ("Read", "Edit", "Write"):
        win, gb, d = _pair(eng, name, root / "outside.txt")
        ctx.check(f"acceptEdits: {name} outside by /c/... as by C:\\..., got {gb} vs {win}", gb == win)
    for name in ("Write", "NotebookEdit", "Glob", "Grep"):
        target = work if name in ("Glob", "Grep") else work / ("n.ipynb" if name == "NotebookEdit" else "new.txt")
        win, gb, d = _pair(eng, name, target)
        ctx.check(f"acceptEdits: {name} inside by /c/... as by C:\\..., got {gb} vs {win} ({d.reason})", gb == win)
        ctx.check(f"acceptEdits: {name} inside is allowed, got {gb}", gb[0] == "allow")
    got = eng._categorize("Edit", {"file_path": _gb(work / "f.py")}, None)
    ctx.check(f"reached without decide(), the engine reads /c/... as the file inside, got {got}",
              got == "edit_write_in_workdir")
    d = eng.decide("Edit", _input("Edit", _gb(work / "f.py")))
    ctx.check(f"decide() without the tool object: allowed, got {d.action}", d.action == "allow")
    g = eng.decide("Glob", {"pattern": _gb(work) + "/*.py"}, tool=_tools()["Glob"])
    ctx.check(f"acceptEdits: Glob with a /c/... pattern inside is allowed, got {g.action} ({g.reason})",
              g.action == "allow")
    g = eng.decide("Glob", {"pattern": _gb(root) + "/*.txt"}, tool=_tools()["Glob"])
    ctx.check(f"acceptEdits: Glob with a /c/... pattern outside is asked, got {g.action}", g.action == "ask")
    for mode in ("default", "plan", "dontAsk", "acceptEdits"):
        eng = _engine(work, mode)
        for name in ("Read", "Edit", "Write"):
            for target in (work / "f.py", root / "outside.txt"):
                win, gb, _ = _pair(eng, name, target)
                ctx.check(f"{mode}: {name} {target.name} by /c/... as by C:\\..., got {gb} vs {win}", gb == win)


@test
def test_rules_written_for_the_file_hold_for_the_git_bash_spelling(ctx: Ctx):
    from halo_harness import permissions as P
    lab = _win_lab()
    work, root = lab["work"], lab["root"]
    secret = work / "secret.txt"
    for text in (f"Read(/{_gb(secret)})", "Read(secret.txt)", f"Read({secret.as_posix()})"):
        deny = [P.parse_rule(text, source="user", base_dir=work, action="deny")]
        for mode in ("acceptEdits", "default", "plan", "dontAsk", "auto"):
            eng = _engine(work, mode, deny_rules=deny)
            d = eng.decide("Read", {"file_path": _gb(secret)}, tool=_tools()["Read"])
            ctx.check(f"{mode}: deny rule {text.replace(str(work.as_posix()), '<w>')} refuses /c/..., got {d.action}",
                      d.action == "deny")
        g = _engine(work, "acceptEdits", deny_rules=deny).decide(
            "Grep", {"pattern": "FAKE", "path": _gb(secret)}, tool=_tools()["Grep"])
        ctx.check(f"a Read deny rule refuses Grep of /c/..., got {g.action}", g.action == "deny")
    outside = root / "outside.txt"
    allow = [P.parse_rule(f"Read(/{_gb(outside)})", source="user", base_dir=work, action="allow"),
             P.parse_rule("Edit(f.py)", source="user", base_dir=work, action="allow")]
    eng = _engine(work, "default", allow_rules=allow)
    d = eng.decide("Read", {"file_path": _gb(outside)}, tool=_tools()["Read"])
    ctx.check(f"default: a Read allow rule lets /c/... of the file outside in, got {d.action}", d.action == "allow")
    d = eng.decide("Edit", _input("Edit", _gb(work / "f.py")), tool=_tools()["Edit"])
    ctx.check(f"default: a relative Edit allow rule holds for /c/..., got {d.action}", d.action == "allow")
    edeny = [P.parse_rule(f"Edit(/{_gb(work)}/.git/**)", source="user", base_dir=work, action="deny")]
    d = _engine(work, "bypassPermissions", deny_rules=edeny).decide(
        "Edit", _input("Edit", str(work / ".git" / "config")), tool=_tools()["Edit"])
    ctx.check(f"a //c/... Edit deny rule still holds for C:\\..., got {d.action}", d.action == "deny")


@test
def test_decide_hands_the_tool_the_windows_spelling(ctx: Ctx):
    lab = _win_lab()
    work = lab["work"]
    eng = _engine(work, "acceptEdits")
    tools = _tools()
    for name, key, target in (("Read", "file_path", work / "f.py"), ("Edit", "file_path", work / "f.py"),
                              ("Write", "file_path", work / "new.txt"), ("NotebookEdit", "notebook_path", work / "n.ipynb"),
                              ("Glob", "path", work), ("Grep", "path", work)):
        ti = _input(name, _gb(target))
        eng.decide(name, ti, tool=tools[name])
        ctx.check(f"{name}: the input now holds {target.name}'s Windows spelling, got {ti[key]!r}", ti[key] == str(target))
    ti = {"pattern": _gb(work) + "/*.py"}
    eng.decide("Glob", ti, tool=tools["Glob"])
    ctx.check(f"Glob: an absolute /c/... pattern gets its drive, got {ti['pattern']!r}", ti["pattern"] == str(work) + "\\*.py")
    ti = {"file_path": "f.py"}
    eng.decide("Read", ti, tool=tools["Read"])
    ctx.check("a bare name is left as it is", ti["file_path"] == "f.py")
    from halo_harness.tools.glob_tool import pattern_root
    ctx.check("pattern_root reads a /c/... pattern as its drive", pattern_root(work, _gb(work) + "/*.py") == work)


# ---- the tools (Windows) ----------------------------------------------------------------------------------------

@test
def test_the_tools_open_the_real_file(ctx: Ctx):
    from halo_harness.tools.base import ToolContext
    lab = _win_lab()
    work = lab["work"]
    tools = _tools()
    tc = ToolContext(cwd=work)
    r = tools["Read"].run({"file_path": _gb(work / "f.py")}, tc)
    ctx.check(f"Read by /c/... reads the file, got {r.content!r}", not r.is_error and "a = 1" in r.content)
    e = tools["Edit"].run({"file_path": str(work / "f.py"), "old_string": "a = 1", "new_string": "a = 2"}, tc)
    ctx.check(f"Edit by C:\\... after a Read by /c/...: done, got {e.content!r}", not e.is_error)
    tc2 = ToolContext(cwd=work)
    tools["Read"].run({"file_path": str(work / "f.py")}, tc2)
    e = tools["Edit"].run({"file_path": _gb(work / "f.py"), "old_string": "a = 2", "new_string": "a = 3"}, tc2)
    ctx.check(f"Edit by /c/... after a Read by C:\\...: done, got {e.content!r}", not e.is_error)
    ctx.check("the real file changed", (work / "f.py").read_text(encoding="utf-8") == "a = 3\n")
    w = tools["Write"].run({"file_path": _gb(work / "made.txt"), "content": "made\n"}, tc2)
    ctx.check(f"Write by /c/... makes the real file, got {w.content!r}",
              not w.is_error and (work / "made.txt").read_text(encoding="utf-8") == "made\n")
    nb = work / "n.ipynb"
    nb.write_text(json.dumps({"cells": [{"cell_type": "code", "id": "a", "metadata": {}, "outputs": [],
                                         "execution_count": None, "source": ["x = 1\n"]}],
                              "metadata": {}, "nbformat": 4, "nbformat_minor": 5}), encoding="utf-8")
    tc3 = ToolContext(cwd=work)
    tools["Read"].run({"file_path": _gb(nb)}, tc3)
    n = tools["NotebookEdit"].run({"notebook_path": _gb(nb), "cell_id": "a", "new_source": "x = 2"}, tc3)
    ctx.check(f"NotebookEdit by /c/... edits the real notebook, got {n.content!r}",
              not n.is_error and "x = 2" in "".join(json.loads(nb.read_text(encoding="utf-8"))["cells"][0]["source"]))
    g = tools["Glob"].run({"pattern": "*.py", "path": _gb(work)}, tc3)
    ctx.check(f"Glob with a /c/... path lists the real files, got {g.content!r}",
              not g.is_error and str(work / "f.py") in g.content)
    s = tools["Grep"].run({"pattern": "FAKE", "path": _gb(work), "output_mode": "files_with_matches"}, tc3)
    ctx.check(f"Grep with a /c/... path searches the real folder, got {s.content!r}",
              not s.is_error and "secret.txt" in s.content)
    for name in ("Read", "Edit", "Write", "NotebookEdit"):
        key = "notebook_path" if name == "NotebookEdit" else "file_path"
        tool = tools[name]
        ctx.check(f"{name}: permission_content gives the Windows spelling",
                  tool.permission_content({key: _gb(work / "f.py")}) == str(work / "f.py"))
        r = tool.run(_input(name, "f.py"), ToolContext(cwd=work))
        want = f"The {key} parameter must be an absolute path, not a relative path: 'f.py'"
        ctx.check(f"{name}: a bare name gets the same error as before, got {r.content!r}", r.is_error and r.content == want)


# ---- POSIX ------------------------------------------------------------------------------------------------------

@test
def test_on_posix_a_real_path_reads_as_before(ctx: Ctx):
    if WIN:
        raise SkipTest("POSIX paths: runs off Windows")
    from halo_harness.perm_shell import windows_drive_path
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.read import ReadTool
    d = Path(tempfile.mkdtemp(prefix="gbpath-posix-")).resolve()
    (d / "f.txt").write_text("hello\n", encoding="utf-8")
    ctx.check("the default reading leaves /c/x alone here", windows_drive_path("/c/x") == "/c/x")
    r = ReadTool().run({"file_path": str(d / "f.txt")}, ToolContext(cwd=d))
    ctx.check(f"a real path is read as before, got {r.content!r}", not r.is_error and "hello" in r.content)
    ctx.check("permission_content is the path as given",
              ReadTool().permission_content({"file_path": "/c/x"}) == "/c/x")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
