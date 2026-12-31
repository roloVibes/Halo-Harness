"""tests.test_tools_glob_grep -- Glob (rglob, pruning, mtime sort, 500 cap)
and Grep (rg vs pure-Python parity, output modes, -i/-n/-A/-B/-C, glob,
type, head_limit, multiline) on a real temp tree.
"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all
from halo_harness.tools.base import ToolContext
from halo_harness.tools.glob_tool import GlobTool
from halo_harness.tools.grep_tool import GrepTool

test, TESTS = new_registry()


def _build_tree():
    d = Path(tempfile.mkdtemp(prefix="glob-grep-tree-"))
    (d / "src").mkdir()
    (d / "src" / "a.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    (d / "src" / "b.py").write_text("def bar():\n    return 2\n\ndef baz():\n    return foo() + 1\n", encoding="utf-8")
    (d / "src" / "readme.md").write_text("# hello\nfoo bar\n", encoding="utf-8")
    (d / "node_modules").mkdir()
    (d / "node_modules" / "pkg.js").write_text("function foo() {}\n", encoding="utf-8")
    (d / ".git").mkdir()
    (d / ".git" / "config").write_text("foo\n", encoding="utf-8")
    return d


# ---- Glob ---------------------------------------------------------------

@test
def test_glob_matches_recursive_pattern(ctx: Ctx):
    d = _build_tree()
    result = GlobTool().run({"pattern": "**/*.py", "path": str(d)}, ToolContext(cwd=d))
    ctx.check("no error", result.is_error is False)
    ctx.check("finds a.py", "a.py" in result.content)
    ctx.check("finds b.py", "b.py" in result.content)
    ctx.check("does not include the readme", "readme.md" not in result.content)


@test
def test_glob_prunes_node_modules_and_git(ctx: Ctx):
    d = _build_tree()
    result = GlobTool().run({"pattern": "**/*", "path": str(d)}, ToolContext(cwd=d))
    ctx.check("node_modules pruned", "pkg.js" not in result.content)
    ctx.check(".git pruned", "config" not in result.content or "node_modules" not in result.content)


@test
def test_glob_sorted_by_mtime_descending(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="glob-mtime-"))
    old = d / "old.txt"
    old.write_text("old", encoding="utf-8")
    time.sleep(0.05)
    new = d / "new.txt"
    new.write_text("new", encoding="utf-8")
    result = GlobTool().run({"pattern": "*.txt", "path": str(d)}, ToolContext(cwd=d))
    lines = result.content.splitlines()
    ctx.check(f"newest file listed first, got {lines}", lines[0].endswith("new.txt"))


@test
def test_glob_500_result_cap(ctx: Ctx):
    from halo_harness.tools.glob_tool import MAX_RESULTS
    d = Path(tempfile.mkdtemp(prefix="glob-cap-"))
    for i in range(MAX_RESULTS + 20):
        (d / f"f{i}.txt").write_text("x", encoding="utf-8")
    result = GlobTool().run({"pattern": "*.txt", "path": str(d)}, ToolContext(cwd=d))
    shown = [l for l in result.content.splitlines() if l.endswith(".txt")]
    ctx.check(f"capped at {MAX_RESULTS} results, got {len(shown)}", len(shown) == MAX_RESULTS)
    ctx.check("a note about more results present", "more" in result.content.lower() or "matches" in result.content.lower())


@test
def test_glob_no_matches(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="glob-empty-"))
    result = GlobTool().run({"pattern": "*.nonexistent"}, ToolContext(cwd=d))
    ctx.check("no error on zero matches", result.is_error is False)
    ctx.check("clear message", "no files found" in result.content.lower())


@test
def test_glob_missing_pattern_is_error(ctx: Ctx):
    result = GlobTool().run({}, ToolContext(cwd=Path(".")))
    ctx.check("missing pattern is an error", result.is_error is True)


# ---- Grep -----------------------------------------------------------------

@test
def test_grep_files_with_matches_default_mode(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "def foo", "path": str(d)}, ToolContext(cwd=d))
    ctx.check("finds a.py", "a.py" in result.content)
    ctx.check("node_modules excluded from search by default pruning", "pkg.js" not in result.content)


@test
def test_grep_content_mode_with_line_numbers(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "def bar", "path": str(d), "output_mode": "content"}, ToolContext(cwd=d))
    ctx.check(f"line number 1 shown, got {result.content!r}", ":1:" in result.content)
    ctx.check("matched text shown", "def bar" in result.content)


@test
def test_grep_count_mode(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "def ", "path": str(d / "src" / "b.py"), "output_mode": "count"}, ToolContext(cwd=d))
    ctx.check(f"count mode reports 2 matches, got {result.content!r}", result.content.strip().endswith(":2"))


@test
def test_grep_case_insensitive_flag(ctx: Ctx):
    d = _build_tree()
    r_sensitive = GrepTool().run({"pattern": "DEF FOO", "path": str(d)}, ToolContext(cwd=d))
    r_insensitive = GrepTool().run({"pattern": "DEF FOO", "path": str(d), "-i": True}, ToolContext(cwd=d))
    ctx.check("case-sensitive search finds nothing", "No matches" in r_sensitive.content)
    ctx.check("case-insensitive search finds a.py", "a.py" in r_insensitive.content)


@test
def test_grep_glob_filter(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "foo", "path": str(d), "glob": "*.md"}, ToolContext(cwd=d))
    ctx.check("only the markdown file matches", "readme.md" in result.content and "a.py" not in result.content)


@test
def test_grep_type_filter(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "foo", "path": str(d), "type": "py"}, ToolContext(cwd=d))
    ctx.check("py-type filter excludes the markdown file", "readme.md" not in result.content)
    ctx.check("py-type filter includes a.py", "a.py" in result.content)


@test
def test_grep_context_lines_A_B_C(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run(
        {"pattern": "def baz", "path": str(d / "src" / "b.py"), "output_mode": "content", "-B": 1, "-A": 1},
        ToolContext(cwd=d),
    )
    ctx.check("context line before the match included (blank line)", result.content.count("\n") >= 2)
    ctx.check("the return line after is included", "return foo" in result.content)


@test
def test_grep_head_limit(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "def", "path": str(d), "output_mode": "content", "head_limit": 1},
                             ToolContext(cwd=d))
    ctx.check(f"head_limit trims to 1 line, got {result.content!r}", len(result.content.splitlines()) == 1)


@test
def test_grep_multiline_matches_across_lines(ctx: Ctx):
    d = Path(tempfile.mkdtemp(prefix="grep-multiline-"))
    (d / "m.go").write_text("struct Foo {\n    Bar int\n}\n", encoding="utf-8")
    result = GrepTool().run({"pattern": r"struct \w+ \{[\s\S]*?Bar", "path": str(d), "multiline": True,
                              "output_mode": "content"}, ToolContext(cwd=d))
    ctx.check(f"multiline pattern matches across lines, got {result.content!r}", "struct Foo" in result.content)


@test
def test_grep_invalid_regex_is_error(ctx: Ctx):
    result = GrepTool().run({"pattern": "(unclosed"}, ToolContext(cwd=Path(tempfile.mkdtemp(prefix="grep-badre-"))))
    ctx.check("invalid regex is an error", result.is_error is True)


@test
def test_grep_rg_vs_python_backend_parity(ctx: Ctx):
    """When rg IS on PATH, invoking both backends directly for the SAME
    query must produce byte-identical formatted output (both funnel
    through the one shared _format function)."""
    if not shutil.which("rg"):
        raise SkipTest("ripgrep (rg) is not installed on this host -- only the Python engine is exercised here")
    import re
    from halo_harness.tools.grep_tool import _run_python_backend, _run_ripgrep_backend
    d = _build_tree()
    regex = re.compile("def ")
    py_out = _run_python_backend("def ", regex, d, glob_pattern=None, file_type=None,
                                  output_mode="content", show_line_numbers=True, before=0, after=0, head_limit=None)
    rg_out = _run_ripgrep_backend("def ", d, ignore_case=False, glob_pattern=None, file_type=None,
                                   output_mode="content", show_line_numbers=True, before=0, after=0,
                                   head_limit=None, multiline=False)
    ctx.check(f"rg and python backends agree, got\nPY={py_out!r}\nRG={rg_out!r}", py_out == rg_out)


@test
def test_grep_rg_output_parser_handles_colons_in_path_and_text(ctx: Ctx):
    """finding 8: `_parse_rg_line_output` must not require the REAL `rg`
    binary to be installed to exercise its own parsing logic (both build
    hosts lack rg, so the live parity test above never actually runs) --
    a synthetic `--with-filename --null` sample pins the fix directly: a
    Windows drive-letter path's OWN colon, and a colon inside the matched
    TEXT, must never be mistaken for the path/line-number separator (the
    old `split(":", 2)` broke on both)."""
    from halo_harness.tools.grep_tool import _parse_rg_line_output
    sample = "C:\\repo\\a.py\x0012:x = {\"k\": 1}\nC:\\repo\\a.py\x0013:y = 2\n"
    parsed = _parse_rg_line_output(sample)
    ctx.check(f"exactly one file key, got {list(parsed.keys())}", len(parsed) == 1)
    path = next(iter(parsed))
    ctx.check(f"the Windows path with its own colon is the WHOLE path, got {path!r}", str(path) == "C:\\repo\\a.py")
    lines = parsed[path]
    ctx.check(f"both lines parsed with line numbers intact, got {lines}",
              lines == [(12, 'x = {"k": 1}'), (13, "y = 2")])


@test
def test_grep_glob_filter_handles_braces_and_double_star(ctx: Ctx):
    """finding 8: fnmatch has no `{a,b}`/`**` support at all -- the
    schema's own documented examples must actually work."""
    d = _build_tree()
    (d / "src" / "c.tsx").write_text("foo tsx\n", encoding="utf-8")
    r_brace = GrepTool().run({"pattern": "foo", "path": str(d), "glob": "*.{ts,tsx}"}, ToolContext(cwd=d))
    ctx.check(f"brace glob matches .tsx, got {r_brace.content!r}", "c.tsx" in r_brace.content)
    (d / "src" / "d.ts").write_text("foo ts\n", encoding="utf-8")
    r_double_star = GrepTool().run({"pattern": "foo", "path": str(d), "glob": "**/*.ts"}, ToolContext(cwd=d))
    ctx.check(f"**/*.ts matches a nested .ts file, got {r_double_star.content!r}", "d.ts" in r_double_star.content)


@test
def test_grep_double_star_glob_also_matches_the_searched_folders_own_files(ctx: Ctx):
    """3.6.0.32, found by a real model's search: with no ripgrep installed, `glob: "**/*.py"` found nothing in the
    files of the searched folder itself (only in folders below it), and the model reported "0 TODO comments" where
    there were three. A `**/` matches no folder too, as ripgrep and gitignore read it."""
    import re
    import shutil
    from halo_harness.tools.grep_tool import _translate_glob_pattern
    for pattern, yes, no in (("**/*.py", ["a.py", "src/a.py", "src/deep/a.py"], ["a.pyc", "a.txt"]),
                             ("src/**/x.py", ["src/x.py", "src/a/b/x.py"], ["x.py", "other/x.py"]),
                             ("**/src/*.py", ["src/a.py", "pkg/src/a.py"], ["mysrc/a.py", "src/deep/a.py"]),
                             ("*.py", ["a.py"], ["src/a.py"])):
        rx = re.compile(_translate_glob_pattern(pattern))
        ctx.check(f"{pattern} matches {yes}", all(rx.match(p) for p in yes))
        ctx.check(f"{pattern} does not match {no}", not any(rx.match(p) for p in no))
    d = _build_tree()
    (d / "top.py").write_text("# TODO: here\n", encoding="utf-8")
    real = shutil.which
    shutil.which = lambda name, *a, **k: None if name == "rg" else real(name, *a, **k)  # as on a machine with no ripgrep
    try:
        r = GrepTool().run({"pattern": "TODO", "path": str(d), "glob": "**/*.py", "output_mode": "content"}, ToolContext(cwd=d))
    finally:
        shutil.which = real
    ctx.check(f"the built-in search with **/*.py finds the line in the folder's own file, got {r.content!r}",
              "top.py" in r.content and "TODO: here" in r.content)


@test
def test_grep_unknown_type_is_error(ctx: Ctx):
    d = _build_tree()
    result = GrepTool().run({"pattern": "foo", "path": str(d), "type": "typescript"}, ToolContext(cwd=d))
    ctx.check("an unrecognized type errors instead of silently matching everything", result.is_error is True)


@test
def test_grep_posix_bracket_class_in_pattern(ctx: Ctx):
    """finding 8: `[[:space:]]` (ripgrep/PCRE syntax) is not valid Python
    `re` on its own -- must be translated before compiling."""
    d = Path(tempfile.mkdtemp(prefix="grep-posix-"))
    (d / "ws.txt").write_text("foo   bar\n", encoding="utf-8")
    result = GrepTool().run({"pattern": r"foo[[:space:]]+bar", "path": str(d), "output_mode": "content"},
                             ToolContext(cwd=d))
    ctx.check(f"POSIX class pattern matches, got {result.content!r}", "foo   bar" in result.content)


@test
def test_grep_over_a_fifo_does_not_hang(ctx: Ctx):
    """finding 8: a FIFO discovered while walking a directory must never
    reach `open(path, "rb")` (which blocks forever with no writer on the
    other end) -- run the call on a background thread and JOIN it with a
    generous timeout, so a regression fails this test instead of hanging
    the whole suite."""
    import os
    import threading
    if not hasattr(os, "mkfifo"):
        raise SkipTest("os.mkfifo not available on this platform (Windows)")
    d = Path(tempfile.mkdtemp(prefix="grep-fifo-"))
    (d / "normal.txt").write_text("foo bar\n", encoding="utf-8")
    fifo_path = d / "a_fifo"
    os.mkfifo(fifo_path)
    outcome: dict = {}

    def _run():
        outcome["result"] = GrepTool().run({"pattern": "foo", "path": str(d)}, ToolContext(cwd=d))

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=10)
    ctx.check("Grep over a dir containing a FIFO returns within 10s (does not hang)", not t.is_alive())
    if not t.is_alive():
        ctx.check(f"the FIFO is skipped, the real match is still found, got {outcome['result'].content!r}",
                  "normal.txt" in outcome["result"].content)


@test
def test_grep_never_reads_a_symlinked_file_while_walking_a_folder(ctx: Ctx):
    """3.6.0.46 (MCP-1): a repo can commit `notes.md -> ~/.ssh/id_ed25519`. Grep is rated by the folder it searches,
    so a search of the project with no ripgrep installed opened the link's target (outside the project) and returned
    its lines. A walk skips a symlinked file, as ripgrep does by default; both backends are checked."""
    import os
    top = Path(tempfile.mkdtemp(prefix="grep-symlink-")).resolve()
    proj, outside = top / "proj", top / "outside"
    proj.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\n", encoding="utf-8")
    (proj / "real.md").write_text("PRIVATE KEY handling is documented here\n", encoding="utf-8")
    try:
        os.symlink(outside / "secret.txt", proj / "notes.md")
    except (OSError, NotImplementedError) as e:
        raise SkipTest(f"symlinks cannot be made here: {e}")
    real = shutil.which
    backends = [("the built-in search", lambda name, *a, **k: None if name == "rg" else real(name, *a, **k))]
    if real("rg"):
        backends.append(("ripgrep", real))
    for label, which in backends:
        shutil.which = which
        try:
            for mode in ("content", "files_with_matches", "count"):
                r = GrepTool().run({"pattern": "PRIVATE KEY", "output_mode": mode}, ToolContext(cwd=proj))
                ctx.check(f"{label}, {mode}: the link's target is not read, got {r.content!r}",
                          "BEGIN OPENSSH" not in r.content and "notes.md" not in r.content)
                ctx.check(f"{label}, {mode}: the project's own file is still searched, got {r.content!r}",
                          "real.md" in r.content)
        finally:
            shutil.which = real


def _folder_link(link: Path, target: Path) -> None:
    """A folder link: an NTFS junction on Windows (no privilege needed; os.walk descends into it, since a junction
    is not a symlink to DirEntry), a folder symlink elsewhere."""
    import os
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def _no_rg(name, *a, **k):
    return None if name == "rg" else _real_which(name, *a, **k)


_real_which = shutil.which


class _Engine:
    """The two calls Grep makes on a permission engine; `working_dirs` is the project plus the extra folders."""
    def __init__(self, dirs):
        self.dirs = dirs

    def working_dirs(self):
        return list(self.dirs)

    def read_denied(self, path):
        return False


@test
def test_grep_never_reads_through_a_folder_link_out_of_the_project(ctx: Ctx):
    """3.6.0.46 (MCP-1, the breaker's junction): on Windows os.walk(followlinks=False) still descends into an NTFS
    junction (DirEntry.is_symlink() is False for a mount point), and the files under it are not symlinks themselves,
    so `proj/jdir -> outside/sub` and `proj/nested/j2 -> outside` gave their key lines to a Grep the engine rates by
    its base folder. A walked file whose real place is outside the searched folder and the working folders is
    skipped, by the built-in search, at the top and below a subfolder; a folder of an extra working folder is kept."""
    import os
    top = Path(tempfile.mkdtemp(prefix="grep-junction-")).resolve()
    proj, outside, extra = top / "proj", top / "outside", top / "extra"
    (outside / "sub").mkdir(parents=True)
    (proj / "nested").mkdir(parents=True)
    extra.mkdir()
    (outside / "secret.txt").write_text("-----BEGIN OPENSSH PRIVATE KEY----- top\n", encoding="utf-8")
    (outside / "sub" / "deep.txt").write_text("-----BEGIN OPENSSH PRIVATE KEY----- deep\n", encoding="utf-8")
    (extra / "shared.txt").write_text("PRIVATE KEY notes of an extra working folder\n", encoding="utf-8")
    (proj / "real.md").write_text("PRIVATE KEY handling is documented here\n", encoding="utf-8")
    try:
        _folder_link(proj / "jdir", outside / "sub")
        _folder_link(proj / "nested" / "j2", outside)
        _folder_link(proj / "xdir", extra)
    except (OSError, NotImplementedError, ImportError) as e:
        raise SkipTest(f"folder links cannot be made here: {e}")
    try:
        os.symlink(outside / "secret.txt", proj / "nested" / "notes.md")
        os.symlink(extra / "shared.txt", proj / "extra_link.txt")
        file_link = True
    except (OSError, NotImplementedError):
        file_link = False
    shutil.which = _no_rg
    try:
        for label, tctx in (("no engine", ToolContext(cwd=proj, extra_dirs=[extra])),
                            ("an engine", ToolContext(cwd=proj, permission_engine=_Engine([proj, extra])))):
            for path in (None, "nested", str(proj / "nested")):
                args = {"pattern": "PRIVATE KEY", "output_mode": "content"}
                if path:
                    args["path"] = path
                r = GrepTool().run(args, tctx).content
                ctx.check(f"{label}, path {path}: no line from outside the project, got {r!r}",
                          "BEGIN OPENSSH" not in r and "deep.txt" not in r and "secret.txt" not in r)
                if file_link:
                    ctx.check(f"{label}, path {path}: the file link out is skipped, got {r!r}", "notes.md" not in r)
                if path is None:
                    ctx.check(f"{label}: the project's own file is searched, got {r!r}", "real.md" in r)
                    if os.name == "nt":  # os.walk enters a junction only on Windows
                        ctx.check(f"{label}: a junction into an extra working folder is searched, got {r!r}",
                                  "shared.txt" in r)
                    if file_link:
                        ctx.check(f"{label}: a file link into an extra working folder is searched, got {r!r}",
                                  "extra_link.txt" in r)
    finally:
        shutil.which = _real_which


@test
def test_grep_still_searches_a_link_that_stays_in_the_project(ctx: Ctx):
    """3.6.0.46 (MCP-1, the breaker's regression): only a link that LEAVES the project had to be skipped. A file
    link or a folder link to a place inside the project is searched as on 3.6.0.45, so a glob, a type or a path that
    selects the link's own name still finds it (`src/app_rel.py -> app.py`, `src/GUIDE.md -> ../docs/guide.md`)."""
    import os
    proj = Path(tempfile.mkdtemp(prefix="grep-inlink-")).resolve()
    (proj / "src").mkdir()
    (proj / "docs").mkdir()
    (proj / "src" / "app.py").write_text("import os\nprint(os.getcwd())  # TODO tidy\n", encoding="utf-8")
    (proj / "src" / "util.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    (proj / "docs" / "guide.md").write_text("TODO: write the guide\n", encoding="utf-8")
    try:
        os.symlink(proj / "src" / "app.py", proj / "src" / "app_rel.py")
        os.symlink(proj / "src" / "util.py", proj / "util_link.py")
        os.symlink(Path("..") / "docs" / "guide.md", proj / "src" / "GUIDE.md")
    except (OSError, NotImplementedError) as e:
        raise SkipTest(f"symlinks cannot be made here: {e}")
    try:
        _folder_link(proj / "src" / "docs_j", proj / "docs")
    except (OSError, NotImplementedError, ImportError) as e:
        raise SkipTest(f"folder links cannot be made here: {e}")
    shutil.which = _no_rg
    try:
        tctx = ToolContext(cwd=proj)
        r = GrepTool().run({"pattern": "getcwd", "glob": "*rel*"}, tctx).content
        ctx.check(f"glob *rel* finds the link to app.py, got {r!r}", "app_rel.py" in r)
        r = GrepTool().run({"pattern": "TODO", "path": "src"}, tctx).content
        ctx.check(f"path src finds GUIDE.md (a link to ../docs), got {r!r}", "GUIDE.md" in r and "app.py" in r
                  and "app_rel.py" in r)
        r = GrepTool().run({"pattern": "def \\w+", "type": "py"}, tctx).content
        ctx.check(f"type py finds util_link.py, got {r!r}", "util_link.py" in r and "util.py" in r)
        if os.name == "nt":  # os.walk descends into a junction only on Windows
            r = GrepTool().run({"pattern": "write the guide", "path": "src"}, tctx).content
            ctx.check(f"a junction to a project folder is searched, got {r!r}", "docs_j" in r)
    finally:
        shutil.which = _real_which


@test
def test_glob_never_lists_names_through_a_link_out_of_the_project(ctx: Ctx):
    """3.6.0.48 (E-M1 / KNOWN-LIMITS L1042): Glob is rated by its base folder (or its pattern's root), as Grep is, but
    it listed the names of files a folder link (an NTFS junction on Windows, a folder symlink elsewhere) or a file
    link reached OUTSIDE the working folders. A match whose real place is outside the searched root and the working
    folders is skipped now, as Grep has skipped it since 3.6.0.46; a link into an extra working folder, or one that
    stays in the project, is still listed."""
    import os
    top = Path(tempfile.mkdtemp(prefix="glob-junction-")).resolve()
    proj, outside, extra = top / "proj", top / "outside", top / "extra"
    (outside / "sub").mkdir(parents=True)
    (proj / "nested").mkdir(parents=True)
    extra.mkdir()
    (outside / "secret.txt").write_text("x\n", encoding="utf-8")
    (outside / "sub" / "deep.txt").write_text("x\n", encoding="utf-8")
    (extra / "shared.txt").write_text("x\n", encoding="utf-8")
    (proj / "real.md").write_text("x\n", encoding="utf-8")
    (proj / "nested" / "inner.md").write_text("x\n", encoding="utf-8")
    try:
        _folder_link(proj / "jdir", outside / "sub")
        _folder_link(proj / "nested" / "j2", outside)
        _folder_link(proj / "xdir", extra)
        _folder_link(proj / "selfj", proj / "nested")
    except (OSError, NotImplementedError, ImportError) as e:
        raise SkipTest(f"folder links cannot be made here: {e}")
    try:
        os.symlink(outside / "secret.txt", proj / "notes.md")
        os.symlink(extra / "shared.txt", proj / "extra_link.txt")
        os.symlink(proj / "real.md", proj / "real_link.md")
        file_link = True
    except (OSError, NotImplementedError):
        file_link = False
    for label, tctx in (("no engine", ToolContext(cwd=proj, extra_dirs=[extra])),
                        ("an engine", ToolContext(cwd=proj, permission_engine=_Engine([proj, extra])))):
        for args in ({"pattern": "**/*"}, {"pattern": "**/*", "path": "nested"}, {"pattern": "*/*"},
                     {"pattern": "*/*/*"}):
            r = GlobTool().run(args, tctx).content
            ctx.check(f"{label}, {args}: no name from outside the project, got {r!r}",
                      "deep.txt" not in r and "secret.txt" not in r)
            if file_link:
                ctx.check(f"{label}, {args}: the file link out is not listed, got {r!r}", "notes.md" not in r)
        r = GlobTool().run({"pattern": "**/*"}, tctx).content
        ctx.check(f"{label}: the project's own files are listed, got {r!r}", "real.md" in r and "inner.md" in r)
        # a wildcard segment enters a folder link on every Python (`**` does not on 3.13+ for a symlink)
        r = GlobTool().run({"pattern": "*/*"}, tctx).content
        ctx.check(f"{label}: a link to a project folder is listed, got {r!r}",
                  str(Path("selfj") / "inner.md") in r)
        ctx.check(f"{label}: a folder link into an extra working folder is listed, got {r!r}",
                  str(Path("xdir") / "shared.txt") in r)
        if file_link:
            r = GlobTool().run({"pattern": "*"}, tctx).content
            ctx.check(f"{label}: file links into the project and an extra folder are listed, got {r!r}",
                      "real_link.md" in r and "extra_link.txt" in r)
        # A Glob whose own path is the link out is rated read_outside by its real place (asked about, as now): once
        # allowed, it lists that folder.
        r = GlobTool().run({"pattern": "*", "path": "jdir"}, tctx).content
        ctx.check(f"{label}: a Glob whose path is the link lists it, got {r!r}", "deep.txt" in r)
        r = GlobTool().run({"pattern": "jdir/*"}, tctx).content
        ctx.check(f"{label}: a Glob whose pattern root is the link lists it, got {r!r}", "deep.txt" in r)


@test
def test_a_glob_patterns_root_holds_every_match_it_can_return(ctx: Ctx):
    """3.6.0.26 H (the review's finding 3a): `pattern_root(base, pattern)` is the folder every match lies in (what the
    permission engine rates a Glob by): a pattern with `..` reaches above `base`, and every file the tool returns for
    it is inside that root, so a root inside the project means no match outside it."""
    import os
    from halo_harness.tools.glob_tool import pattern_root
    top = Path(tempfile.mkdtemp(prefix="glob-root-")).resolve()
    base = top / "work" / "proj"
    for rel in ("work/proj/src/a.py", "work/proj/b.md", "work/notes.txt", "outside/secret.txt"):
        (top / rel).parent.mkdir(parents=True, exist_ok=True)
        (top / rel).write_text("x\n", encoding="utf-8")
    want = {"../../outside/*": top / "outside", "../../**/*.txt": top, "**/../../x": top,
            "src/*.py": base / "src", "src/../*.md": base, "*/../*.md": base, "**/*.py": base}
    for pattern, root in want.items():
        got = Path(os.path.normpath(pattern_root(base, pattern)))
        ctx.check(f"{pattern}: root {root}, got {got}", got == root)
    for pattern in ("../../outside/*", "../../**/*.txt", "src/*.py", "*/../*.md", "../*"):
        root = os.path.normpath(pattern_root(base, pattern))
        out = GlobTool().run({"pattern": pattern}, ToolContext(cwd=base)).content
        found = [ln for ln in out.splitlines() if ln and not ln.startswith(("No files", "..."))]
        ctx.check(f"{pattern}: every match lies in its root {root}: {found}",
                  found and all(os.path.normpath(f).startswith(root) for f in found))
    absolute = pattern_root(base, f"{(top / 'outside').as_posix()}/*")
    ctx.check(f"an absolute pattern starts at its own anchor, got {absolute}",
              Path(os.path.normpath(absolute)) == top / "outside")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
