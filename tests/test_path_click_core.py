"""tests.test_path_click_core -- 3.6.0.39, the shared core of "click a file in the chat" (no window, no Textual).

The owner: "I want to click on files in the chat of halo harness and then it open a browser to where that file is. So
tired of copying locations. It should work for Linux Kali, macOS, and windows".

  * halo_harness/reveal.py: a short name (a path from the session's folder, a file name) is looked for in the folder
    given only; a network text or folder is refused before any look; macOS shows a folder in its parent (`open -R`,
    an app is a folder there and `open X.app` starts it); Linux asks the desktop's file manager over the session bus to
    pick the file out (ShowItems) or open the folder (ShowFolders), else the folder opens with xdg-open as before; no
    reason holds the path; the no-window words name the machine and the way to copy.
  * halo_harness/tui/path_click.py: the grammar against the one table both grammars run
    (tests/fixtures/path_candidates.json); what a link of a reply is (a web address or a path, never a program).
Nothing here starts a program: every start and every bus call is a stand-in.
"""
from __future__ import annotations

TIER = "fast"

import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TABLE = REPO / "tests" / "fixtures" / "path_candidates.json"

test, TESTS = new_registry()


class _Starts:
    """A stand-in for subprocess.Popen: records each start, starts nothing."""

    def __init__(self, fail: bool = False):
        self.seen: list = []
        self.fail = fail

    def __call__(self, argv, **kw):
        self.seen.append((argv if isinstance(argv, str) else list(argv), kw))  # Explorer's is ONE line, a string
        if self.fail:
            raise OSError("no such program")
        return self


class _Runs:
    """A stand-in for the bus client's run: records each call, answers `code` (or raises `exc`)."""

    def __init__(self, code: int = 0, exc=None):
        self.seen: list = []
        self.code, self.exc = code, exc

    def __call__(self, argv, **kw):
        self.seen.append((list(argv), kw))
        if self.exc is not None:
            raise self.exc
        return subprocess.CompletedProcess(argv, self.code, b"()", b"")


class _Which:
    """reveal's shutil.which replaced: answers a full path for the names given."""

    def __init__(self, reveal, names):
        self.reveal, self.names = reveal, dict(names)

    def __enter__(self):
        self.saved = self.reveal.shutil.which
        self.reveal.shutil.which = lambda name: self.names.get(name)
        return self

    def __exit__(self, *exc):
        self.reveal.shutil.which = self.saved
        return False


def _project() -> Path:
    base = Path(tempfile.mkdtemp(prefix="click-core-"))
    (base / "src").mkdir()
    (base / "src" / "app.py").write_text("x", encoding="utf-8")
    (base / "report.md").write_text("x", encoding="utf-8")
    (base / ".env").write_text("x", encoding="utf-8")
    return base


@test
def test_a_short_name_is_looked_for_in_the_given_folder_only(ctx: Ctx):
    from halo_harness import reveal
    base = _project()
    got = {t: reveal.target_in(t, base) for t in ("report.md", "src/app.py", "./src/app.py", ".env")}
    ctx.check(f"a file name and a path from the folder are found there, got {got}",
              got["report.md"] == base / "report.md" and got["src/app.py"] == base / "src" / "app.py"
              and got["./src/app.py"] == base / "src" / "app.py" and got[".env"] == base / ".env")
    if sys.platform.startswith("win"):
        ctx.check("Windows: a backslash separates too",
                  reveal.target_in("src\\app.py", base) == base / "src" / "app.py")
    refused = ["../report.md", "src/../report.md", "~x", "~/report.md-not-there", "/report.md", "\\report.md",
               "C:report.md", "a:b", "src//app.py", "a" * 398 + ".md", "gone.md", "", "report.md\nx"]
    got = {t[:20]: reveal.target_in(t, base) for t in refused}
    ctx.check(f"`..`, `~`, a leading slash, a drive or a colon, an empty part, 401 characters, a missing name: "
              f"none, got {got}", all(v is None for v in got.values()))
    ctx.check("no folder given: a short name is never looked for", reveal.target_in("report.md", None) is None)
    ctx.check("a folder that is a file: nothing", reveal.target_in("report.md", base / "report.md") is None)
    full = str(base / "report.md")
    ctx.check("a full text acts as target, with a folder or without",
              reveal.target_in(full, base) == reveal.target(full) == Path(full)
              and reveal.target_in(full, None) == Path(full))
    ctx.check("a missing full path: none", reveal.target_in(str(base / "gone.md"), base) is None)


@test
def test_a_network_base_or_name_is_refused_before_any_look(ctx: Ctx):
    from halo_harness import closing, reveal  # imported before the looks are recorded
    from halo_harness.tui import path_click
    base = _project()
    looks: list = []
    saved = {}
    ctx.check("reveal and closing are loaded before the looks are recorded", bool(closing and reveal))

    def rec(owner, name):
        real = getattr(owner, name)
        saved[(owner, name)] = real

        def stand_in(*a, **k):
            looks.append((name, str(a[0]) if a else ""))
            return real(*a, **k)
        setattr(owner, name, stand_in)
    for owner, name in ((Path, "exists"), (Path, "is_dir"), (Path, "stat"), (Path, "is_file"), (os, "stat"),
                        (os, "lstat"), (os.path, "exists"), (os.path, "isdir"), (os.path, "realpath")):
        rec(owner, name)
    try:
        texts = ["\\\\gpu-box\\share\\x.txt", "//gpu-box/share/x.txt", "\\\\?\\C:\\x.txt", '"//gpu-box/share/x"']
        # 3.6.0.39: the MIXED forms, which Windows reads as the same network path (a review's finding: the rule took
        # only two slashes of the same kind, and one look at a path that begins with a slash and a backslash
        # already reached out to the machine it names)
        texts += ["/\\gpu-box\\share\\x.bat", "\\/gpu-box/share/x.bat", "/\\.\\UNC\\gpu-box\\share\\x", "\\/?/C:/x.txt",
                  '"/\\gpu-box/share/x"', " /\\gpu-box/share/x.txt", "\\??\\UNC\\gpu-box\\share\\x.txt",
                  "/??/UNC/gpu-box/share/x.txt"]
        got = [reveal.target_in(t, base) for t in texts]
        got += [reveal.target(t) for t in texts]
        got += [reveal.target_in("report.md", b) for b in ("\\\\gpu-box\\share", "//gpu-box/share", "//gpu-box",
                                                           "/\\gpu-box\\share", "\\/gpu-box/share")]
        whys = [reveal.reveal(t, base=base, env={}, start=_Starts(), run=_Runs()) for t in texts]
        whys += [reveal.reveal("report.md", base="//gpu-box/share", env={}, start=_Starts(), run=_Runs())]
        kind, text = path_click.link_kind("//gpu-box/share/x.bat")
        link_why = reveal.reveal(text, base=base, env={}, start=_Starts(), run=_Runs())
        kind2, text2 = path_click.link_kind("%5C%5Cgpu-box%5Cshare%5Cx.bat")
        link_why2 = reveal.reveal(text2, base=base, env={}, start=_Starts(), run=_Runs())
        mixed = []
        for href in ("/%5Cgpu-box%5Cshare%5Cx.bat", "/\\gpu-box\\share\\x.bat", "%5C/gpu-box/share/x.bat",
                     "%2F%5Cgpu-box/share/x.bat"):
            k, text3 = path_click.link_kind(href)
            mixed.append((k, reveal.reveal(text3, base=base, env={}, start=_Starts(), run=_Runs())))
        # the plain text of a reply, as a click and a rest of the pointer read it (the grammar offers these forms)
        line = "see /\\gpu-box\\share\\x.bat and \\/gpu-box/share/y.bat here"
        at = [path_click.path_at(line, line.index(name), target=lambda t: reveal.target_in(t, base), windows=w)
              for name in ("x.bat", "y.bat") for w in (True, False)]
        bus = reveal._bus({"XDG_RUNTIME_DIR": "//gpu-box/run"})
        bus2 = reveal._bus({"XDG_RUNTIME_DIR": "/\\gpu-box/run"})
    finally:
        for (owner, name), real in saved.items():
            setattr(owner, name, real)
    ctx.check(f"every network text and folder: nothing, got {got}", all(g is None for g in got))
    ctx.check(f"reveal says why and starts nothing, got {whys}", all(w for w in whys))
    ctx.check(f"a link's network address is a path that is refused too, got {kind} {link_why!r} {kind2} {link_why2!r}",
              kind == kind2 == "path" and link_why == link_why2 == reveal.NOT_HERE)
    ctx.check(f"the mixed forms as a link's address: a path, refused, got {mixed}",
              all(k == "path" and why == reveal.NOT_HERE for k, why in mixed))
    ctx.check(f"the mixed forms in a reply's text: no file is answered for them, got {at}",
              all(found is False for _text, found in at))
    ctx.check("a network runtime folder is no bus", bus is None and bus2 is None)
    ctx.check(f"not one look at the disk, got {looks}", looks == [])


class _Looks:
    """Every look at the disk the click's core can make, recorded (then made as asked)."""

    NAMES = ((Path, "exists"), (Path, "is_dir"), (Path, "stat"), (Path, "is_file"), (os, "stat"), (os, "lstat"),
             (os.path, "exists"), (os.path, "isdir"), (os.path, "realpath"))

    def __enter__(self):
        self.seen: list = []
        self._saved = [(owner, name, getattr(owner, name)) for owner, name in self.NAMES]
        for owner, name, real in self._saved:
            setattr(owner, name, self._wrap(name, real))
        return self

    def _wrap(self, name, real):
        def stand_in(*a, **k):
            self.seen.append((name, str(a[0]) if a else ""))
            return real(*a, **k)
        return stand_in

    def __exit__(self, *exc):
        for owner, name, real in self._saved:
            setattr(owner, name, real)
        return False


class _Platform:
    """sys.platform for the length of one text-only question (nothing else runs inside)."""

    def __init__(self, name: str):
        self.name = name

    def __enter__(self):
        self.saved = sys.platform
        sys.platform = self.name
        return self

    def __exit__(self, *exc):
        sys.platform = self.saved
        return False


@test
def test_the_automounters_host_folder_is_a_network_path(ctx: Ctx):
    """3.6.0.39, a review's finding: where the automounter's host map is on (macOS, Linux with autofs), `/net/<host>`
    is the machine `<host>`, and one look at a path under it makes the system reach out to that machine. The rule is
    read on the text AS THE SYSTEM WALKS IT (a second finding: `/net/<host>/../../tmp` folds to `/tmp`, but the
    system looks `<host>` up before it steps back): refused as soon as the first folder is `net`, and for a `net`
    after a `..` (a link on the disk, then `..`). The root's other names count as the root. Windows has no such
    folder."""
    from halo_harness import closing, reveal  # imported before the looks are recorded
    from halo_harness.tui import path_click
    ctx.check("reveal and closing are loaded before the looks are recorded", bool(closing and reveal))
    under = ["/net/gpu-box/share/x.md", "/net/gpu-box", "/net", "/net/", "/./net/gpu-box/x.md", "/../net/gpu-box/x.md",
             "/srv/../net/gpu-box/x.md", "/net/./gpu-box/../gpu-box/x.md", '"/net/gpu-box/share/x.md"',
             "/net/gpu-box/../../tmp", "/net/gpu-box/../../tmp/x.md", "/net/gpu-box/..", "/var/run/../net/gpu-box/x.md",
             "/srv/a/b/../net/gpu-box"]
    beside = ["/network/x.md", "/srv/net/x.md", "/netx", "net/x.md", "/srv/net", "/srv/net/../x.md", "/home/u/net/x.md",
              "/proc/net/x", "/System/net/x.md", "/Volumes/net", "/.vol/net/x.md", "/System/Volumes/net/x.md",
              "/home/u/proj/root/x.md", "./net/x.md", "src/net/core.py", "/.resolve/net", "/srv/.nofollow/net/x.md"]
    roots = {"linux": ["/proc/self/root/net/gpu-box/x.md", "/proc/1/root/net/gpu-box", "/proc/self/cwd/net/gpu-box",
                       "/proc/self/task/7/root/net/gpu-box/x.md", "/proc/self/root/proc/self/root/net/gpu-box",
                       "/proc/thread-self/root/../net/gpu-box"],
             "darwin": ["/System/Volumes/Data/net/gpu-box/x.md", "/system/volumes/data/NET/gpu-box",
                        "/Volumes/Made Up HD/net/gpu-box/x.md", "/.vol/16777220/2/net/gpu-box",
                        "/System/Volumes/Data/Volumes/Made Up HD/Net/gpu-box", "/.nofollow/net/gpu-box/x.md",
                        "/.resolve/1/net/gpu-box", "/.nofollow/System/Volumes/Data/net/gpu-box",
                        "/.resolve/1/.vol/16777220/2/net/gpu-box"],
             "win32": []}
    for name, want_under, want_case in (("linux", True, False), ("darwin", True, True), ("win32", False, False)):
        with _Platform(name):
            got = [reveal._network(reveal._clean(t)) for t in under]
            other = [reveal._network(t) for t in beside]
            case = reveal._network("/Net/gpu-box/x.md")
            own = [reveal._network(t) for t in roots[name]]
        ctx.check(f"{name}: a text whose walk reaches /net is a network path: {want_under}, got {got}",
                  all(g is want_under for g in got))
        ctx.check(f"{name}: a folder that only looks like it is none, got {other}", not any(other))
        ctx.check(f"{name}: `/Net` in another case: {want_case} (macOS folds the case of a name), got {case}",
                  case is want_case)
        ctx.check(f"{name}: /net under another name of the root is a network path, got {own}", all(own))
    if os.name != "posix":
        raise SkipTest("the looks under /net are asked about on Linux and macOS only (Windows has no such folder)")
    base = _project()
    with _Looks() as looks:
        got = [reveal.target(t) for t in under] + [reveal.target_in(t, base) for t in under]
        got += [reveal.target_in("report.md", b) for b in ("/net/gpu-box/share", "/net", "/srv/../net/gpu-box")]
        got += [reveal.target_in("net/gpu-box/x.md", "/")]  # the folder and the name TOGETHER name it
        got += [reveal.target(t) for t in roots.get(sys.platform, [])]
        whys = [reveal.reveal(t, base=base, env={"DISPLAY": ":0"}, start=_Starts(), run=_Runs()) for t in under]
        far = [reveal.longest("/net/gpu-box/a", " b c.md"), reveal.longest("/srv/../net/gpu-box/a", " b")]
        line = "see /net/gpu-box/share/x.md here"
        at = path_click.path_at(line, line.index("x.md"), target=lambda t: reveal.target_in(t, base), windows=False)
        bus = reveal._bus({"XDG_RUNTIME_DIR": "/net/gpu-box/run"})
    ctx.check(f"a text or a folder under /net: nothing, got {got}", all(g is None for g in got))
    ctx.check(f"reveal says the plain reason and starts nothing, got {set(whys)}",
              all(w == reveal.NOT_HERE for w in whys))
    ctx.check(f"a path cut at a space under /net: not looked for, got {far}", [took for _text, took in far] == [0, 0])
    ctx.check(f"in a reply's text: no file is answered for it, got {at}", at[1] is False)
    ctx.check("a runtime folder under /net is no bus", bus is None)
    ctx.check(f"not one look at the disk, got {looks.seen}", looks.seen == [])


@test
def test_explorers_command_line_holds_the_path_in_quotes(ctx: Ctx):
    """3.6.0.39, a review's finding, then seen with the real Explorer: Explorer splits its own command line at commas,
    and an argument list quotes an argument only where it holds a space. A path with a comma and no space reached
    Explorer bare: for a FILE it selected another file of the folder, and for a FOLDER named `d,run.bat` it RAN the
    `run.bat` of the current folder. The command line is written out here, the path always inside quotes."""
    from halo_harness import reveal
    prog = "C:\\Windows\\explorer.exe"
    line = reveal._explorer_line
    ctx.check("a file: /select, then the path in quotes",
              line(prog, "C:\\p\\docs,run.bat", False) == 'C:\\Windows\\explorer.exe /select, "C:\\p\\docs,run.bat"')
    ctx.check("a folder: the path in quotes",
              line(prog, "C:\\p\\d,run.bat", True) == 'C:\\Windows\\explorer.exe "C:\\p\\d,run.bat"')
    ctx.check("a path with a space, `&`, `^`, `%`, `;`, `=`: the same quotes, nothing else added",
              line(prog, "C:\\my docs\\R&D ^a %b%;c=d.md", False)
              == 'C:\\Windows\\explorer.exe /select, "C:\\my docs\\R&D ^a %b%;c=d.md"')
    ctx.check("a drive's root ends in a backslash and stands bare (a backslash would escape the closing quote)",
              line(prog, "C:\\", True) == "C:\\Windows\\explorer.exe C:\\")
    ctx.check("a text that cannot stand in quotes is never written: a quote in it, a backslash at its end",
              line(prog, 'C:\\p\\a".md', False) is None and line(prog, 'C:\\p\\a" /root,"x', True) is None
              and line(prog, "C:\\p\\folder\\", True) is None and line(prog, "\\", True) is None)
    ctx.check("the system's folder with a space: the program in quotes of its own",
              line("C:\\Win dows\\explorer.exe", "C:\\p\\a.md", False)
              == '"C:\\Win dows\\explorer.exe" /select, "C:\\p\\a.md"')
    base = _project()
    comma_file = base / "docs,run.bat"
    comma_file.write_text("x", encoding="utf-8")
    comma_dir = base / "d,run.bat"
    comma_dir.mkdir()
    for p, is_dir in ((comma_file, False), (comma_dir, True)):
        st = _Starts()
        why = reveal.reveal(str(p), platform="win32", env={}, start=st)
        got = st.seen[0][0] if st.seen else None
        ctx.check(f"a click on {p.name}: ONE command line that ends in the whole path in quotes, got {got!r}",
                  why == "" and len(st.seen) == 1 and isinstance(got, str)
                  and got.endswith((" " if is_dir else " /select, ") + '"' + str(p) + '"')
                  and got.count('"') == 2 and not st.seen[0][1].get("shell"))
    if os.name == "posix":  # no Windows name holds a quote: such a file can only be made off Windows
        odd = base / 'a" b.md'
        odd.write_text("x", encoding="utf-8")
        st = _Starts()
        why = reveal.reveal(str(odd), platform="win32", env={}, start=st)
        ctx.check(f"a name with a quote, asked for Windows: nothing starts, the plain reason, got {why!r} "
                  f"{[s[0] for s in st.seen]}", why == reveal.NOT_HERE and st.seen == [])


@test
def test_a_starter_found_beside_the_current_folder_is_never_run(ctx: Ctx):
    """3.6.0.39, a review's finding: an empty or relative entry in PATH makes `shutil.which` answer a file of the
    CURRENT folder (the session's project). Linux's starters are taken by a full path only."""
    from halo_harness import reveal
    f = _project() / "report.md"
    for found in ("xdg-open", "./xdg-open", "bin/xdg-open", ".\\xdg-open"):
        with _Which(reveal, {"xdg-open": found}):
            st = _Starts()
            why = reveal.reveal(str(f), platform="linux", env={"DISPLAY": ":0"}, start=st)
            ctx.check(f"xdg-open answered as {found!r}: not taken, nothing starts, got {why!r} "
                      f"{[s[0] for s in st.seen]}",
                      reveal._program("linux") is None and st.seen == [] and "xdg-open was not found" in why)
    with _Which(reveal, {"xdg-open": XDG}):
        ctx.check("a full path is taken", reveal._program("linux") == XDG and reveal._which("xdg-open") == XDG)
    if os.name != "posix":
        return
    env = {"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/9/bus"}
    for names in ({"gdbus": "gdbus", "dbus-send": "./dbus-send", "xdg-open": XDG},
                  {"gdbus": "bin/gdbus", "xdg-open": XDG}):
        with _Which(reveal, names):
            st, rn = _Starts(), _Runs(0)
            why = reveal.reveal(str(f), platform="linux", env=env, start=st, run=rn)
            ctx.check(f"the bus clients answered as {names}: never run, the folder opens with the full xdg-open, got "
                      f"{why!r} {[r[0] for r in rn.seen]} {st.seen and st.seen[0][0]}",
                      why == "" and rn.seen == [] and len(st.seen) == 1 and st.seen[0][0] == [XDG, str(f.parent)])


@test
def test_macos_shows_a_folder_in_its_parent_and_never_opens_it(ctx: Ctx):
    from halo_harness import reveal
    base = _project()
    app = base / "Calc.app"
    (app / "Contents").mkdir(parents=True)
    ctx.check("argv for an app folder: open -R", reveal.argv_for(app, "darwin") == ["/usr/bin/open", "-R", str(app)])
    for p in (app, base, base / "report.md"):
        st = _Starts()
        why = reveal.reveal(str(p), platform="darwin", env={}, start=st)
        ctx.check(f"macOS, {p.name}: shown with open -R, got {why!r} {st.seen and st.seen[0][0]}",
                  why == "" and len(st.seen) == 1 and st.seen[0][0] == ["/usr/bin/open", "-R", str(p)])


def _posix_only():
    if os.name != "posix":
        raise SkipTest("the Linux bus step builds a POSIX file address: run on Linux or macOS")


def _uri(p: Path) -> str:
    a = os.path.abspath(str(p))
    item = os.path.join(os.path.realpath(os.path.dirname(a)), os.path.basename(a))
    return "file://" + urllib.parse.quote(os.fsencode(item), safe="/")


GDBUS = "/usr/bin/gdbus"
XDG = "/usr/bin/xdg-open"


def _gdbus_argv(method: str, uri: str) -> list:
    return [GDBUS, "call", "--session", "--dest", "org.freedesktop.FileManager1", "--object-path",
            "/org/freedesktop/FileManager1", "--method", "org.freedesktop.FileManager1." + method,
            "['" + uri + "']", ""]


@test
def test_linux_asks_the_file_manager_to_pick_the_file_out_first(ctx: Ctx):
    _posix_only()
    from halo_harness import reveal
    base = _project()
    folder = base / "a folder"
    folder.mkdir()
    odd = folder / "a b,c'd%e#f\u00e9.txt"
    odd.write_text("x", encoding="utf-8")
    env = {"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/9/bus"}
    with _Which(reveal, {"gdbus": GDBUS, "xdg-open": XDG, "dbus-send": "/usr/bin/dbus-send"}):
        st, rn = _Starts(), _Runs(0)
        why = reveal.reveal(str(odd), platform="linux", env=env, start=st, run=rn)
        argv, kw = rn.seen[0] if rn.seen else ([], {})
        ctx.check(f"a file: ShowItems through gdbus, the exact argument list, got {argv}",
                  why == "" and len(rn.seen) == 1 and argv == _gdbus_argv("ShowItems", _uri(odd)))
        ctx.check("no xdg-open after the file manager answered", st.seen == [])
        sent = argv[-2] if argv else ""
        ctx.check(f"space, comma, quote, percent, hash and an accent are encoded, got {sent}",
                  all(s in sent for s in ("%20", "%2C", "%27", "%25", "%23", "%C3%A9"))
                  and "," not in sent[2:-2] and "'" not in sent[2:-2] and " " not in sent)
        ctx.check("the bus client: no shell, nothing read from the terminal, its output captured, 5 s at most, the bus "
                  "named in its environment",
                  not kw.get("shell") and kw.get("stdin") == subprocess.DEVNULL and kw.get("capture_output") is True
                  and kw.get("timeout") == reveal.SHOW_ITEMS_S == 5.0
                  and kw.get("env", {}).get("DBUS_SESSION_BUS_ADDRESS") == env["DBUS_SESSION_BUS_ADDRESS"])
        run_dir = base / "run"
        run_dir.mkdir()
        (run_dir / "bus").write_text("", encoding="utf-8")
        rn = _Runs(0)
        why = reveal.reveal(str(odd), platform="linux", env={"DISPLAY": ":0", "XDG_RUNTIME_DIR": str(run_dir)},
                            start=_Starts(), run=rn)
        told = rn.seen and rn.seen[0][1].get('env', {}).get('DBUS_SESSION_BUS_ADDRESS')
        ctx.check(f"only XDG_RUNTIME_DIR/bus: the child is told unix:path=..., got {told}",
                  why == "" and len(rn.seen) == 1
                  and rn.seen[0][1]["env"]["DBUS_SESSION_BUS_ADDRESS"] == "unix:path=" + str(run_dir / "bus"))
        rn = _Runs(0)
        why = reveal.reveal(str(folder), platform="linux", env=env, start=_Starts(), run=rn)
        ctx.check("a folder: ShowFolders with the folder's own address (the folder itself opens), got "
                  f"{[r[0] for r in rn.seen]}",
                  why == "" and len(rn.seen) == 1 and rn.seen[0][0] == _gdbus_argv("ShowFolders", _uri(folder)))
        real = base / "real.txt"
        real.write_text("x", encoding="utf-8")
        link = folder / "link.txt"
        try:
            link.symlink_to(real)
        except OSError:
            link = None
        if link is not None:
            rn = _Runs(0)
            reveal.reveal(str(link), platform="linux", env=env, start=_Starts(), run=rn)
            got = rn.seen and rn.seen[0][0][-2]
            ctx.check(f"a link is shown as the link in its folder, not as its target, got {got}",
                      rn.seen and rn.seen[0][0][-2].endswith("/a%20folder/link.txt']"))
    with _Which(reveal, {"dbus-send": "/usr/bin/dbus-send", "xdg-open": XDG}):
        rn = _Runs(0)
        why = reveal.reveal(str(odd), platform="linux", env=env, start=_Starts(), run=rn)
        ctx.check(f"no gdbus: dbus-send, its own argument list, got {rn.seen and rn.seen[0][0]}",
                  why == "" and len(rn.seen) == 1 and rn.seen[0][0] == [
                      "/usr/bin/dbus-send", "--session", "--print-reply", "--reply-timeout=4000",
                      "--dest=org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                      "org.freedesktop.FileManager1.ShowItems", "array:string:" + _uri(odd), "string:"])


@test
def test_only_a_bus_of_this_machine_is_asked_and_none_is_ever_started(ctx: Ctx):
    """3.6.0.39, a review's finding: `autolaunch:` in the variable made the bus client START a bus (one that outlives
    Halo), and `tcp:` names another machine. Only `unix:` addresses are taken, every part of them."""
    from halo_harness import reveal
    base = _project()
    run_dir = base / "run"
    run_dir.mkdir()
    taken = ["unix:path=/run/user/9/bus", "unix:abstract=/tmp/dbus-made-up,guid=0123",
             "unix:path=/run/user/9/bus;unix:path=/tmp/second"]
    refused = ["autolaunch:", "autolaunch:scope=*user", "unix:path=/run/user/9/bus;autolaunch:",
               "tcp:host=gpu-box,port=1", "launchd:env=DBUS_LAUNCHD_SESSION_BUS_SOCKET", "nonce-tcp:host=gpu-box",
               ";", " "]
    for addr in taken:
        ctx.check(f"{addr!r} is the bus", reveal._bus({"DBUS_SESSION_BUS_ADDRESS": addr}) == addr)
    for addr in refused:
        got = reveal._bus({"DBUS_SESSION_BUS_ADDRESS": addr, "XDG_RUNTIME_DIR": str(run_dir)})
        ctx.check(f"{addr!r} is no bus (no socket in the runtime folder either), got {got!r}", got is None)
    (run_dir / "bus").write_text("", encoding="utf-8")
    got = reveal._bus({"DBUS_SESSION_BUS_ADDRESS": "autolaunch:", "XDG_RUNTIME_DIR": str(run_dir)})
    ctx.check(f"with the socket there, the socket is the bus, never the address that starts one, got {got!r}",
              got == "unix:path=" + os.path.join(str(run_dir), "bus"))
    target = base / "report.md"
    target.write_text("x", encoding="utf-8")
    with _Which(reveal, {"gdbus": GDBUS, "xdg-open": XDG, "dbus-send": "/usr/bin/dbus-send"}):
        st, rn = _Starts(), _Runs(0)
        why = reveal.reveal(str(target), platform="linux", start=st, run=rn,
                            env={"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "autolaunch:"})
        ctx.check(f"a click with only `autolaunch:` known: the bus client is never run, the folder opens, got {why!r} "
                  f"{[r[0] for r in rn.seen]} {[s[0] for s in st.seen]}",
                  why == "" and rn.seen == [] and len(st.seen) == 1)


@test
def test_linux_falls_back_to_the_folder_and_never_opens_two_windows(ctx: Ctx):
    _posix_only()
    from halo_harness import reveal
    base = _project()
    f = base / "report.md"
    env = {"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/9/bus"}
    with _Which(reveal, {"gdbus": GDBUS, "xdg-open": XDG}):
        for name, rn in (("the bus answered 1 (no file manager owns the name)", _Runs(1)),
                         ("gdbus could not start", _Runs(exc=OSError("gone")))):
            st = _Starts()
            why = reveal.reveal(str(f), platform="linux", env=env, start=st, run=rn)
            ctx.check(f"{name}: the folder opens with xdg-open, got {why!r} {st.seen and st.seen[0][0]}",
                      why == "" and len(rn.seen) == 1 and len(st.seen) == 1 and st.seen[0][0] == [XDG, str(base)])
        st = _Starts()
        why = reveal.reveal(str(f), platform="linux", env=env, start=st,
                            run=_Runs(exc=subprocess.TimeoutExpired([GDBUS], 5.0)))
        ctx.check(f"no answer in 5 s: said so, and nothing else is started (it may still open), got {why!r}",
                  why == reveal.NO_ANSWER and st.seen == [])
        for name, e in (("no bus known", {"DISPLAY": ":0"}),
                        ("a runtime folder without a bus", {"DISPLAY": ":0", "XDG_RUNTIME_DIR": str(base)}),
                        ("a relative runtime folder", {"DISPLAY": ":0", "XDG_RUNTIME_DIR": "run"})):
            st, rn = _Starts(), _Runs(0)
            why = reveal.reveal(str(f), platform="linux", env=e, start=st, run=rn)
            ctx.check(f"{name}: the bus is never asked, the folder opens, got {why!r} {[r[0] for r in rn.seen]}",
                      why == "" and rn.seen == [] and st.seen and st.seen[0][0] == [XDG, str(base)])
    with _Which(reveal, {"xdg-open": XDG}):
        st, rn = _Starts(), _Runs(0)
        why = reveal.reveal(str(f), platform="linux", env=env, start=st, run=rn)
        ctx.check("neither gdbus nor dbus-send: the bus is never asked, the folder opens, got "
                  f"{[r[0] for r in rn.seen]}",
                  why == "" and rn.seen == [] and st.seen and st.seen[0][0] == [XDG, str(base)])
    with _Which(reveal, {"gdbus": GDBUS, "xdg-open": XDG}):
        st, rn = _Starts(), _Runs(0)
        why = reveal.reveal(str(f), platform="linux", env={}, start=st, run=rn)
        ctx.check(f"no display: neither the bus nor xdg-open, got {why!r}", rn.seen == [] and st.seen == [] and why)


@test
def test_no_answer_of_reveal_holds_the_path(ctx: Ctx):
    from halo_harness import closing, reveal
    base = Path(tempfile.mkdtemp(prefix="click-core-")) / "SECRETDIRq7"
    base.mkdir()
    f = base / "SECRETNAMEz9.md"
    f.write_text("x", encoding="utf-8")
    whys = {
        "full, missing": reveal.reveal(str(base / "SECRETGONEx1.md"), env={}, start=_Starts()),
        "short, missing": reveal.reveal("SECRETGONEx1.md", base=base, env={}, start=_Starts()),
        "short, no folder": reveal.reveal("SECRETNAMEz9.md", env={}, start=_Starts()),
        "over SSH": reveal.reveal(str(f), env={"SSH_CONNECTION": "x"}, start=_Starts()),
        "no display": reveal.reveal(str(f), platform="linux", env={}, start=_Starts()),
        "start failed": reveal.reveal("SECRETNAMEz9.md", base=base, platform="win32", env={}, start=_Starts(fail=True)),
    }
    with _Which(reveal, {}):
        whys["no xdg-open"] = reveal.reveal(str(f), platform="linux", env={"DISPLAY": ":0"}, start=_Starts())
    if os.name == "posix":
        with _Which(reveal, {"gdbus": GDBUS}):
            whys["no answer"] = reveal.reveal(str(f), platform="linux", start=_Starts(),
                                              env={"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/x"},
                                              run=_Runs(exc=subprocess.TimeoutExpired(["x"], 5)))
    saved = closing.stop_asked
    closing.stop_asked = lambda: True
    try:
        whys["closing"] = reveal.reveal(str(f), env={}, start=_Starts())
    finally:
        closing.stop_asked = saved
    ctx.check(f"every case says why, got {whys}", all(whys.values()))
    ctx.check(f"a short name gone from the folder: {reveal.NOT_IN_FOLDER!r}, got {whys['short, missing']!r}",
              whys["short, missing"] == reveal.NOT_IN_FOLDER == "not found in the session's folder")
    ctx.check("a full path, or a short name with no folder: NOT_HERE, unchanged",
              whys["full, missing"] == whys["short, no folder"] == reveal.NOT_HERE
              == "not a full path of a file or folder that exists on this machine")
    held = {k: v for k, v in whys.items() if "SECRET" in v}
    ctx.check(f"no reason holds the path or a name of it, got {held}", held == {})


@test
def test_the_no_window_words_name_the_machine_and_the_way_to_copy(ctx: Ctx):
    from halo_harness import reveal
    f = _project() / "report.md"
    ssh = reveal.reveal(str(f), platform="win32", env={"SSH_CONNECTION": "x"}, start=_Starts())
    ctx.check(f"over SSH, got {ssh!r}",
              ssh == "no window can open on the machine Halo runs on (this is an SSH session); "
              "select the path to copy it")
    nodisp = reveal.reveal(str(f), platform="linux", env={}, start=_Starts())
    ctx.check(f"no display, got {nodisp!r}", nodisp == "no window can open on the machine Halo runs on "
              "(no DISPLAY or WAYLAND_DISPLAY); select the path to copy it")
    line = f"Cannot show that path in the file manager: {nodisp}"
    ctx.check(f"the longest line fits the status bar's 160 characters ({len(line)})", len(line) <= 160)


def _rows():
    return json.loads(TABLE.read_text(encoding="utf-8"))["rows"]


@test
def test_the_shared_table_of_forms_holds_in_python(ctx: Ctx):
    """tests/fixtures/path_candidates.json, B8: path_at mid-drawn, a look that says yes to exactly the sent texts ->
    (sent, True); a short one with a look that says no -> (None, False); a never word, a look that says yes to all ->
    (None, False); offered() by shape only says the same."""
    from halo_harness.tui.path_click import offered, path_at
    rows = _rows()
    ctx.check(f"the table holds rows ({len(rows)})", len(rows) >= 10)
    for row in rows:
        text = row["text"]
        for win in ({"windows": [True], "posix": [False]}.get(row["os"]) or [True, False]):
            sents = {p[1] for p in row["parts"]}
            yes = (lambda t, s=sents: Path(t) if t in s else None)
            no = (lambda t: None)
            pos = 0
            for drawn, sent, kind in row["parts"]:
                at = text.index(drawn, pos)
                pos = at + len(drawn)
                name = f"[{'win' if win else 'posix'}] {text!r}: {drawn!r}"
                for col in (at, at + len(drawn) // 2, at + len(drawn) - 1):
                    got = path_at(text, col, target=yes, windows=win)
                    ctx.check(f"{name} at {col - at}: want ({sent!r}, True), got {got}", got == (sent, True))
                    ctx.check(f"{name} at {col - at}: offered by its shape", offered(text, col, windows=win))
                if kind in "RB":
                    got = path_at(text, at + len(drawn) // 2, target=no, windows=win)
                    ctx.check(f"{name}: not there -> (None, False), got {got}", got == (None, False))
            for word in row["never"]:
                at = text.index(word)
                name = f"[{'win' if win else 'posix'}] {text!r}: never {word!r}"
                for col in range(at, at + len(word)):
                    got = path_at(text, col, target=lambda t: Path(t or "x"), windows=win)
                    if got != (None, False):
                        ctx.check(f"{name} at {col - at}: want (None, False), got {got}", False)
                        break
                    if offered(text, col, windows=win):
                        ctx.check(f"{name} at {col - at}: never offered", False)
                        break
                else:
                    ctx.check(f"{name}: no candidate covers it", True)


@test
def test_a_link_of_a_reply_is_a_web_address_or_a_path_never_a_program(ctx: Ctx):
    from halo_harness.tui.path_click import link_kind
    cases = {
        "https://example.com/a": ("web", "https://example.com/a"),
        "HTTP://EXAMPLE.COM": ("web", "HTTP://EXAMPLE.COM"),
        "mailto:a@example.com": ("web", "mailto:a@example.com"),
        "tool.bat": ("path", "tool.bat"),
        "./run.sh": ("path", "./run.sh"),
        "C:/x/tool.bat": ("path", "C:/x/tool.bat"),
        "C:%5Cx%5Ctool.bat": ("path", "C:\\x\\tool.bat"),
        "docs/a.md#L12": ("path", "docs/a.md"),
        "src/app.py:12": ("path", "src/app.py"),
        "src/app.py:12:3": ("path", "src/app.py"),
        "my%20notes/a.md": ("path", "my notes/a.md"),
        "//host/share/x.bat": ("path", "//host/share/x.bat"),
        "file:///C:/x/a.md": ("path", "file:///C:/x/a.md"),
        "ftp://example.com/x": ("path", "ftp://example.com/x"),
        "javascript:alert(1)": ("path", "javascript:alert(1)"),
        "www.example.com": ("path", "www.example.com"),
        "https://example.com/\r\nx": ("path", "https://example.com/\r\nx"),
        # 3.6.0.39, a review's finding: Textual hands the address over decoded once, and a space or a quote in it
        # would be an argument of its own where the person's BROWSER is a command line. One word, always.
        "https://example.com/a --made-up-flag=x": ("web", "https://example.com/a%20--made-up-flag=x"),
        'https://example.com/a" --made-up-flag="x': ("web", "https://example.com/a%22%20--made-up-flag=%22x"),
        "https://example.com/a\tb'c": ("web", "https://example.com/a%09b%27c"),
        "https://example.com/a%20b?q=1&r=2#frag": ("web", "https://example.com/a%20b?q=1&r=2#frag"),
        "https://example.com/caf\u00e9": ("web", "https://example.com/caf%C3%A9"),
        "mailto:a@example.com?subject=two words": ("web", "mailto:a@example.com?subject=two%20words"),
        "": ("none", ""),
        "#top": ("none", ""),
    }
    for href, want in cases.items():
        got = link_kind(href)
        ctx.check(f"{href!r}: want {want}, got {got}", got == want)
        if got[0] == "web":
            ctx.check(f"{href!r}: the web address is one word with no quote in it, got {got[1]!r}",
                      not any(ch in got[1] for ch in " \t\"'<>^|`") and got[1].isascii())


@test
def test_a_file_name_is_no_web_link_in_a_reply_parser(ctx: Ctx):
    """X2: fuzzy links off in the reply's parser: a bare file name, `www.example.com` and `example.com` are text; a
    scheme link and a mail address stay links."""
    from halo_harness.tui.widgets.transcript import AssistantText
    md = AssistantText.reply_parser()

    def links(text):
        return [c.attrs.get("href") for tok in md.parseInline(text) for c in (tok.children or [])
                if c.type == "link_open"]
    for text in ("app.py", "README.md", "main.rs", "x.sh", "www.example.com", "example.com", "report.md"):
        ctx.check(f"{text!r} is text, got {links(text)}", links(text) == [])
    ctx.check("https:// stays a link", links("see https://example.com/a now") == ["https://example.com/a"])
    ctx.check("a mail address stays a mailto link", links("a@example.com") == ["mailto:a@example.com"])


# -- 3.6.0.48 (batch D1, O569): a link or a mapped drive that leads to another machine --------------------------------

def _symlink_or_skip(dest: str, link: Path, is_dir: bool = False) -> None:
    try:
        os.symlink(dest, link, target_is_directory=is_dir)
    except (OSError, NotImplementedError) as e:  # Windows without the symlink right (no developer mode, no admin)
        raise SkipTest(f"this account cannot make a symbolic link here: {type(e).__name__}")


class _NoStat:
    """Records every os.stat (what Path.exists, is_dir and is_file call); os.lstat and os.readlink stay as they are."""
    def __init__(self):
        self.calls: list = []
        self._real = os.stat

    def __enter__(self):
        def stat(path, *a, **k):
            self.calls.append(str(path))
            return self._real(path, *a, **k)
        os.stat = stat
        return self

    def __exit__(self, *exc):
        os.stat = self._real


@test
def test_a_link_whose_target_is_a_network_path_is_never_looked_through(ctx: Ctx):
    from halo_harness import reveal
    root = Path(tempfile.mkdtemp(prefix="halo-reveal-link-"))
    share = "\\\\gpu-box\\share\\x" if sys.platform.startswith("win") else "//gpu-box/share/x"
    link = root / "to-share"
    _symlink_or_skip(share, link, is_dir=True)
    with _NoStat() as seen:
        got = reveal.target(str(link))
        got_file = reveal.target(str(link / "report.txt"))
        got_in = reveal.target_in("to-share/report.txt", root)
        looked = reveal.target_in("to-share", root)
    ctx.check(f"the link itself is refused, got {got}", got is None)
    ctx.check(f"a file under it is refused, got {got_file}", got_file is None)
    ctx.check(f"a short name through it is refused, got {got_in} {looked}", got_in is None and looked is None)
    ctx.check(f"nothing was stat()ed through the link, got {seen.calls}", not any("to-share" in c for c in seen.calls))


@test
def test_a_link_into_net_is_refused_off_windows(ctx: Ctx):
    if sys.platform.startswith("win"):
        raise SkipTest("the automounter's /net is not a Windows path")
    from halo_harness import reveal
    root = Path(tempfile.mkdtemp(prefix="halo-reveal-net-"))
    _symlink_or_skip("/net/gpu-box/x", root / "to-net", is_dir=True)
    _symlink_or_skip("../" * 12 + "net/gpu-box", root / "up-to-net", is_dir=True)  # relative: climbs to / then net
    _symlink_or_skip(str(root / "to-net"), root / "hop", is_dir=True)  # a link to the link
    with _NoStat() as seen:
        got = [reveal.target(str(root / n / "y")) for n in ("to-net", "up-to-net", "hop")]
    ctx.check(f"each is refused, got {got}", got == [None, None, None])
    ctx.check(f"nothing was stat()ed through them, got {seen.calls}", not any(str(root) in c for c in seen.calls))


@test
def test_an_ordinary_link_inside_this_machine_is_still_shown(ctx: Ctx):
    from halo_harness import reveal
    root = Path(tempfile.mkdtemp(prefix="halo-reveal-local-"))
    real = root / "real"
    real.mkdir()
    (real / "a.txt").write_text("x", encoding="utf-8")
    if sys.platform.startswith("win"):  # a junction needs no special right on Windows
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "link"), str(real)], capture_output=True)
        if r.returncode != 0:
            raise SkipTest("mklink /J failed")
    else:
        os.symlink("real", root / "link", target_is_directory=True)  # relative, as most links are
    got = reveal.target(str(root / "link" / "a.txt"))
    ctx.check(f"a file through a local link is shown, got {got}", got is not None and got.name == "a.txt")
    ctx.check("and by its short name in the folder", reveal.target_in("link/a.txt", root) is not None)
    ctx.check("a plain path is shown as before", reveal.target(str(real / "a.txt")) is not None)


@test
def test_the_link_text_forms_are_read_without_a_look(ctx: Ctx):
    """What a link's stored text (os.readlink) says, read on every system: Windows' `\\?\` forms included."""
    from halo_harness import reveal
    cases = {
        "\\\\?\\C:\\Users\\x": ("path", "C:\\Users\\x"),
        "\\??\\D:\\y": ("path", "D:\\y"),
        "\\\\?\\UNC\\gpu-box\\share": ("net", ""),
        "\\??\\UNC\\gpu-box\\share": ("net", ""),
        "\\\\?\\Volume{0a1b2c3d-0000-0000-0000-000000000000}\\": ("volume", ""),
        "\\\\gpu-box\\share": ("net", ""),
        "//gpu-box/share": ("net", ""),
        "real": ("path", "real"),
    }
    for text, want in cases.items():
        got = reveal._link_text(text)
        ctx.check(f"{text!r} reads as {want}, got {got}", got == want)


@test
def test_a_drive_mapped_to_another_machine_is_never_looked_at(ctx: Ctx):
    """Windows: a drive whose type is DRIVE_REMOTE (a mapped share) is refused before any look; the drive type is
    injected here, so the rule runs on every system."""
    from halo_harness import reveal
    asked: list = []
    real = reveal._drive_type
    reveal._drive_type = lambda root: asked.append(root) or (4 if root.upper() == "Z:\\" else 3)
    saved = reveal._windows
    reveal._windows = lambda: True
    try:
        ctx.check("a mapped drive is remote", reveal._remote_drive("Z:\\reports\\a.txt") is True)
        ctx.check("a local drive is not", reveal._remote_drive("C:\\reports\\a.txt") is False)
        ctx.check("a path with no drive letter is not asked about", reveal._remote_drive("/tmp/x") is False)
    finally:
        reveal._drive_type = real
        reveal._windows = saved
    ctx.check(f"each drive was asked by its root, got {asked}", asked == ["Z:\\", "C:\\"])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
