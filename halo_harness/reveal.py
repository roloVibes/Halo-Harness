"""halo_harness.reveal -- show a file in the system's file manager (3.6.0.36; short names, Linux pick-out 3.6.0.39).

A path Halo showed is clicked, in the terminal or in Studio: the folder that holds the file opens, with the file
selected where the system can do that. Windows: Explorer `/select,`. macOS: `open -R` for a file AND a folder (an app
is a folder there, and `open X.app` would START it). Linux: the desktop's file manager is asked over the session bus
(`org.freedesktop.FileManager1`: `ShowItems` picks a file out, `ShowFolders` opens a folder) when a bus is known and
`gdbus` or `dbus-send` is there; when that fails, `xdg-open` opens the folder as before. The file manager is the
PERSON'S own program, started the way their editor is (closing.start_persons): no owner variables, out of Halo's Job,
no ledger row, so the closing procedure never counts it and never ends it. The bus client (`gdbus`) is Halo's own
short child (subprocess_safe), ended with Halo; the bus itself starts the file manager when it is not running.

A path may be full, or short: a path from a folder (`src/app.py`) or a file name (`README.md`). A short one is looked
for in ONE folder the caller names (`base`: the session's starting folder), never searched for, never with `..`, a
drive, a `~` or a leading slash. A full path written with a space and no quotes (Studio cuts it at the space) is
taken as far as the longest one that is there (`longest`: only looks, at most 16).

Nothing is ever run AS a program here: a file is selected, a folder is opened. The path travels as ONE argument, never
through a shell; for Explorer, which splits its own command line at commas, always inside quotes. The starters are
taken by their full paths only. A path is text a model may have written: only a path of something that exists on this
machine is shown, and a network path (two leading slashes of either kind, mixed or not, or the automounter's
`/net/<host>`, as the text or as the folder) is refused BEFORE anything looks at it (asking whether it exists would
already reach out to the machine it names). 3.6.0.48: the path is then walked part by part as the system walks it,
each link or junction READ (os.lstat, os.readlink: never followed), and one whose text is such a path stops it, as
does (Windows) a drive mapped to another machine; nothing past the walk is looked at before it passes. No path and no file name is ever logged or put into a reason this
module answers.
"""
from __future__ import annotations

import os
import posixpath
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path, PureWindowsPath
from typing import Callable, Optional

NOT_HERE = "not a full path of a file or folder that exists on this machine"
NOT_IN_FOLDER = "not found in the session's folder"
NO_ANSWER = "the file manager has not answered in 5 s"
SHOW_ITEMS_S = 5.0
MAX_SHORT = 400  # a short name longer than this is never looked for

_URI_OK = re.compile(r"file:///[A-Za-z0-9%/._~-]+")
_NT_FORM = re.compile(r"[\\/]\?\?[\\/]")


def _clean(path) -> str:
    return str(path or "").strip().strip('"').strip("'").strip()


def _reaches_net(text: str) -> bool:
    """Whether the walk the system makes through the POSIX path `text` reaches the automounter's `/net`. Where its host
    map is on (macOS, Linux with autofs), a look at `/net/<host>` makes the system reach out to the machine `<host>`.
    The parts are taken in order, as the system takes them (`.` stays, `..` steps up): yes as soon as the first folder
    is `net`, so `/net/<host>/../../tmp` is refused although it folds to `/tmp` (the system looks `<host>` up BEFORE it
    steps back). Yes too for a `net` that comes after a `..`: after a link on the disk, `..` leads where the text does
    not say (`/var/run/../net/<host>`). Other names of the root, the ones every machine has, are read as the root:
    on Linux `/proc/<id>/root` and `/proc/<id>/cwd` (a program's own folder: not known here); on macOS the data
    volume `/System/Volumes/Data` (where the automounter's `/net` is mounted since 10.15), a volume by its name
    (`/Volumes/<name>`: the start-up volume's name is a link to the root), a folder by its numbers
    (`/.vol/<volume>/<folder>`) and the two prefixes the system itself takes off a path before it walks the rest,
    `/.nofollow/` and `/.resolve/<flags>/`. macOS folds the case of a name. Text only: nothing here looks at a
    disk, so a link that somebody made on the disk is not seen (docs/KNOWN-LIMITS.md)."""
    mac = sys.platform == "darwin"
    walk: list = []
    stepped_up = False
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            stepped_up = True
            if walk:
                walk.pop()
            continue
        name = part.casefold() if mac else part
        if name == "net" and (stepped_up or not walk):
            return True
        walk.append(name)
        if mac:
            if (walk == ["system", "volumes", "data"] or walk == [".nofollow"]
                    or (len(walk) == 2 and walk[0] in ("volumes", ".resolve"))
                    or (len(walk) == 3 and walk[0] == ".vol")):
                walk.clear()
        elif name in ("root", "cwd") and walk[0] == "proc" and len(walk) >= 3:
            walk.clear()
    return False


def _network(text: str) -> bool:
    """A network or device path: never touched. Its first two characters are slashes of EITHER kind: `\\\\host\\share`,
    `//host/share`, `\\\\?\\...`, and the mixed forms `/\\host\\share` and `\\/host/share`, which Windows reads as the
    same network path; Windows' own namespace form, a slash, two question marks and a slash; and, off Windows, a path
    whose walk reaches `/net` (the automounter's host map: `_reaches_net`). Decided on the text alone (pathlib's pure
    reading of it is asked too): nothing here looks at a disk."""
    if len(text) >= 2 and text[0] in "/\\" and text[1] in "/\\":
        return True
    if _NT_FORM.match(text):  # the system's own namespace form (`\\??\\UNC\\host\\share`): the same rule
        return True
    if text[:1] == "/" and not _windows() and _reaches_net(text):
        return True
    try:
        return PureWindowsPath(text).drive.startswith("\\\\")
    except (TypeError, ValueError):
        return True


MAX_HOPS = 40  # links followed in one walk (the system's own bound is about as many)
_REPARSE_LINKS = (0xA000000C, 0xA0000003)  # Windows: a symbolic link, a junction (mount point)
_DRIVE_REMOTE = 4  # GetDriveTypeW: a drive mapped to a share on another machine


def _link_text(dest: str) -> "tuple[str, str]":
    """What a link's stored text (os.readlink: read, never followed) names, on the text alone: ("net", "") for a network
    path, ("volume", "") for Windows' own name of a local volume (`\\\\?\\Volume{...}\\`, a folder a volume is
    mounted on), else ("path", the text with Windows' `\\\\?\\` / `\\??\\` prefix taken off a drive path)."""
    if dest[:4] in ("\\\\?\\", "\\??\\", "//?/"):
        rest = dest[4:]
        if re.match(r"[A-Za-z]:([\\/]|$)", rest):
            return "path", rest
        if re.match(r"Volume\{[0-9A-Fa-f-]+\}([\\/]|$)", rest):
            return "volume", ""
        return "net", ""  # `UNC\\host\\share`, a device: never touched
    return ("net", "") if _network(dest) else ("path", dest)


def _drive_type(root: str) -> int:
    import ctypes
    return int(ctypes.windll.kernel32.GetDriveTypeW(root))  # type: ignore[attr-defined]


def _remote_drive(text: str) -> bool:
    """Windows: `text` is on a drive letter mapped to another machine (GetDriveTypeW reads this machine's own table:
    it reaches no other machine). False off Windows and for a path with no drive letter."""
    if not _windows():
        return False
    m = re.match(r"([A-Za-z]:)", text)
    if not m:
        return False
    try:
        return _drive_type(m.group(1).upper() + "\\") == _DRIVE_REMOTE
    except Exception:
        return False


def _is_link(st) -> bool:
    import stat as _stat
    return _stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in _REPARSE_LINKS


def _leads_away(path: str) -> bool:
    """Whether the walk the system makes through the full path `path` reaches another machine: a link or a junction on
    the way whose stored text is a network path or the automounter's `/net` (each hop read with os.lstat and
    os.readlink, which never follow it), or (Windows) a drive mapped to a share. A part that is not there ends the
    walk (the look that follows says it is missing). More than MAX_HOPS links: refused too."""
    text, hops = path, 0
    while True:
        if _network(text) or _remote_drive(text):
            return True
        parts = Path(text).parts
        if not parts:
            return False
        cur = Path(parts[0])
        for i in range(1, len(parts)):
            cur = cur / parts[i]
            try:
                st = os.lstat(cur)
            except (OSError, ValueError):
                return False
            if not _is_link(st):
                continue
            try:
                kind, dest = _link_text(os.readlink(cur))
            except (OSError, ValueError):
                continue  # a reparse point that names no path (an app's alias): the system reads it, not as a link
            if kind == "net":
                return True
            if kind == "volume":  # a local volume mounted on this folder: the walk cannot spell the rest
                return False
            hops += 1
            if hops > MAX_HOPS:
                return True
            dest = dest if os.path.isabs(dest) else os.path.join(os.path.dirname(str(cur)), dest)
            text = os.path.join(dest, *parts[i + 1:])
            break
        else:
            return False


def target(path) -> Optional[Path]:
    """The existing full path `path` names (`~` expanded), else None: relative, missing, empty, a network path."""
    text = _clean(path)
    if not text or any(ch in text for ch in "\x00\r\n"):
        return None
    if _network(text):  # a network or device path: never touched, not even to ask whether it exists
        return None
    try:
        expanded = os.path.expanduser(text)
        if _network(expanded):  # a home folder on a network share: the same rule
            return None
        p = Path(expanded)
        if not p.is_absolute() or _leads_away(str(p)) or not p.exists():  # 3.6.0.48: links and mapped drives too
            return None
    except (OSError, ValueError):
        return None
    return p


def _windows() -> bool:
    return sys.platform.startswith("win")


def target_in(text, base) -> Optional[Path]:
    """The existing path `text` names: a full path as `target` takes it; a short one (a path from a folder or a file
    name) only inside the folder `base`. None for anything else: no base, a network text or base, `..`, an empty part,
    a drive or a colon, a leading `~ / \\`, more than MAX_SHORT characters, missing. Nothing on disk is asked about
    before every rule on the text and the base has passed."""
    t = _clean(text)
    if not t or any(ch in t for ch in "\x00\r\n") or _network(t):
        return None
    try:
        if Path(os.path.expanduser(t)).is_absolute():
            return target(t)
    except (OSError, ValueError):
        return None
    if base is None or len(t) > MAX_SHORT or t[0] in "~/\\" or ":" in t:
        return None
    parts = re.split(r"[\\/]", t) if _windows() else t.split("/")
    if any(part in ("", "..") for part in parts):
        return None
    raw = str(base).strip()
    if not raw or any(ch in raw for ch in "\x00\r\n") or _network(raw):
        return None
    try:
        b = os.path.abspath(raw)
        if _network(b):
            return None
        folder = Path(b)
        p = folder / t
        if _network(str(p)):  # the folder and the name TOGETHER (a session in `/`, the name `net/<host>/x`)
            return None
        if _leads_away(str(p)):  # 3.6.0.48: a link on the way, or the folder's drive, that leads to another machine
            return None
        if not folder.is_dir():
            return None
        return p if p.exists() else None
    except (OSError, ValueError):
        return None


def looks_full(text) -> bool:
    """Whether `text` is no short name: empty, a network text, a leading `/`, `\\` or `~`, or a drive (`C:\\`, `C:/`).
    Text only: nothing on disk is asked."""
    t = _clean(text)
    return not t or _network(t) or t[0] in "/\\~" or re.match(r"[A-Za-z]:[\\/]", t) is not None


_looks_full = looks_full  # the name reveal() has used since 3.6.0.39's first half

MAX_LONGEST = 400  # a full path with a space (Studio, X8): no candidate longer than this
MAX_PIECES = 8  # the path and at most 7 words after it (the terminal's tui/path_click.py _MAX_PIECES)
MAX_LOOKS = 16  # at most this many `target` looks for one longest()
_TRAILING = ".,;:!?)]}>'\"`"  # what ends a sentence, never a path's (the terminal's _TRAILING)
_WORD = re.compile(r"[^ \t]+")


def _folds(tail: str) -> bool:
    """Whether the words after a cut path, as one candidate takes them, fold away on Windows: a first piece that adds
    only spaces and dots to the name before it (Windows drops those from a name's end, so the candidate would be the
    cut path itself), or a later piece of dots and spaces only (`..` steps to the folder above, `.` and `...` stay
    where they are). Such a candidate says nothing about a longer path that holds the space."""
    pieces = re.split(r"[\\/]", tail)
    if not pieces[0].strip(" \t."):
        return True
    return any("." in piece and not piece.strip(" \t.") for piece in pieces[1:])


def longest(path, more) -> "tuple[str, int]":
    """The longest full path that is there among `path + more[:k]`, where `more` is the text that follows `path` on
    its line (Studio cuts an unquoted full path at its first space or tab; this finds how far it goes, as the terminal
    does). k ends a word of `more` (a word = no space, no tab), for its first MAX_PIECES - 1 words, at most MAX_LONGEST
    characters in all; each also with the sentence's marks taken off its end (tried first: Windows says "there" for
    `a.txt.` too). Longest first; the first that `target` finds wins: (that text, how many characters of `more` it
    took). None there: (path, 0). Each candidate goes to `target` as it is (its rules hold: never a network path, a
    NUL, CR or LF, or a relative text), and a network `path` is refused before any look. A `more` that holds a step
    to the folder above (`..` as a piece of it) is never looked at: Windows folds such a step before it asks the
    disk, and the look's answer would say whether ANY path of the drive is there, not only a longer path that holds
    the space. The same holds for one candidate whose own words fold away (`_folds`: ` x\\..` before more words, a
    lone ` .`): it is skipped, never looked at. At most MAX_LOOKS looks; a look that fails on the disk is a no. Only
    looks: nothing is shown, opened or started here."""
    path, more = str(path or ""), str(more or "")
    head = _clean(path)
    if not head or not more or _network(head) or any(ch in path + more for ch in "\x00\r\n"):
        return path, 0
    if any(piece.strip(" \t") == ".." for piece in re.split(r"[\\/]", more)):
        return path, 0
    ends = [m.end() for m in _WORD.finditer(more)][:MAX_PIECES - 1]
    seen: set = set()
    looks = 0
    for k in reversed(ends):
        raw = more[:k]
        for tail in (raw.rstrip(_TRAILING).rstrip(" \t"), raw):
            if not tail.strip() or tail in seen or len(path) + len(tail) > MAX_LONGEST or _folds(tail):
                continue
            seen.add(tail)
            cand = path + tail
            if _network(_clean(cand)):
                continue
            if looks >= MAX_LOOKS:
                return path, 0
            looks += 1
            try:
                if target(cand) is not None:
                    return cand, len(tail)
            except (OSError, ValueError):
                continue
    return path, 0


def _which(name: str) -> Optional[str]:
    """`shutil.which` for one of Linux's starters, taken only when it answers a full path: an empty or relative entry
    in PATH makes it answer a file of the CURRENT folder, and a project's own `xdg-open` or `gdbus` is never run by a
    click."""
    found = shutil.which(name)
    return found if found and posixpath.isabs(found) else None


def _program(platform: str) -> Optional[str]:
    """The file manager's starter by its full path (never a bare name looked up beside the current folder)."""
    if platform.startswith("win"):
        return (os.environ.get("SystemRoot") or r"C:\Windows").rstrip("\\/") + "\\explorer.exe"
    if platform == "darwin":
        return "/usr/bin/open"
    return _which("xdg-open")


def _explorer_line(prog: str, path: str, is_dir: bool) -> Optional[str]:
    """Explorer's command line, written out, the path ALWAYS inside quotes. Explorer splits its own command line at
    commas (`/select,<object>`, `/root,<object>`), and an argument list is quoted for it only where an argument holds
    a space: a path with a comma and no space reached Explorer bare, and what follows the comma was an object of its
    own, which Halo never looked at. In quotes the whole path is one object (run for real with a comma in the name).
    None for a text that cannot stand in quotes: one holding a quote (no Windows name does), or ending in a
    backslash, which would escape the closing quote; a drive's root (`C:\\`) ends so and needs no quotes."""
    if '"' in path:
        return None
    if path.endswith("\\"):
        if not re.fullmatch(r"[A-Za-z]:\\", path):
            return None
        quoted = path
    else:
        quoted = '"' + path + '"'
    return subprocess.list2cmdline([prog]) + (" " if is_dir else " /select, ") + quoted


def argv_for(p: Path, platform: Optional[str] = None) -> "Optional[list | str]":
    """The command that shows `p`. Windows: a file selected in its folder, a folder opened; ONE command line string
    (`_explorer_line`: the path in quotes), which the system takes as it is, with no shell. macOS: `open -R`, for a
    file and a folder alike (shown in its parent, never opened: an app is a folder there). Linux: the folder that holds
    a file, or the folder itself. None when this machine has no such command (Linux without xdg-open), or when the
    path cannot be written for Explorer."""
    platform = sys.platform if platform is None else platform
    prog = _program(platform)
    if not prog:
        return None
    if platform == "darwin":
        return [prog, "-R", str(p)]
    is_dir = p.is_dir()
    if platform.startswith("win"):
        return _explorer_line(prog, str(p), is_dir)
    return [prog, str(p if is_dir else p.parent)]


def _bus(env) -> Optional[str]:
    """The session bus's address: the variable, else `$XDG_RUNTIME_DIR/bus` when it is there. None: no bus is known
    (and none is ever started for this). Only an address of sockets on this machine (`unix:`, every part of it) is
    taken from the variable: `autolaunch:` would make the bus client START a bus that outlives Halo, and `tcp:` names
    another machine."""
    addr = (env.get("DBUS_SESSION_BUS_ADDRESS") or "").strip()
    parts = [part.strip() for part in addr.split(";") if part.strip()]
    if parts and all(part.startswith("unix:") for part in parts):
        return addr
    run_dir = (env.get("XDG_RUNTIME_DIR") or "").strip()
    if not run_dir or not os.path.isabs(run_dir) or _network(run_dir):
        return None
    sock = os.path.join(run_dir, "bus")
    try:
        return "unix:path=" + sock if os.path.exists(sock) else None
    except (OSError, ValueError):
        return None


def _item_uri(p: Path) -> Optional[str]:
    """The `file://` address of `p` where it is NAMED (its folder's links resolved, its own name not: a link is shown
    as the link in the folder that holds it). None unless every character is a safe one (no `,` `'` `[` ever reaches
    the bus's text syntax)."""
    a = os.path.abspath(str(p))
    folder = os.path.dirname(a)
    item = a if folder == a else os.path.join(os.path.realpath(folder), os.path.basename(a))
    uri = "file://" + urllib.parse.quote(os.fsencode(item), safe="/")
    return uri if _URI_OK.fullmatch(uri) else None


def _show_items(p: Path, env, run: Optional[Callable]) -> Optional[str]:
    """Linux: ask the desktop's file manager over the session bus to pick the file out (`ShowItems`) or open the folder
    (`ShowFolders`). "" when it answered; NO_ANSWER when it did not answer in time (nothing more is started: it may
    still open late); None when this way is not there or failed (the caller opens the folder with xdg-open)."""
    addr = _bus(os.environ if env is None else env)
    if not addr:
        return None
    try:
        is_dir = p.is_dir()
        uri = _item_uri(p)
    except (OSError, ValueError):
        return None
    if not uri:
        return None
    method = "org.freedesktop.FileManager1." + ("ShowFolders" if is_dir else "ShowItems")
    gdbus = _which("gdbus")
    if gdbus:
        argv = [gdbus, "call", "--session", "--dest", "org.freedesktop.FileManager1", "--object-path",
                "/org/freedesktop/FileManager1", "--method", method, "['" + uri + "']", ""]
    else:
        dbus_send = _which("dbus-send")
        if not dbus_send:
            return None
        argv = [dbus_send, "--session", "--print-reply", "--reply-timeout=4000", "--dest=org.freedesktop.FileManager1",
                "/org/freedesktop/FileManager1", method, "array:string:" + uri, "string:"]
    if run is None:
        from halo_harness import subprocess_safe
        run = subprocess_safe.run
    try:  # Halo's own short child (marked, ended with Halo); its output is dropped, never logged
        done = run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=SHOW_ITEMS_S,
                   env=dict(os.environ, DBUS_SESSION_BUS_ADDRESS=addr))
    except subprocess.TimeoutExpired:
        return NO_ANSWER
    except (OSError, ValueError):
        return None
    return "" if getattr(done, "returncode", 1) == 0 else None


def reveal(path, *, base=None, platform: Optional[str] = None, env: Optional[dict] = None,
           start: Optional[Callable] = None, run: Optional[Callable] = None) -> str:
    """Show `path` in the file manager. "" when the file manager was started or answered; else the plain reason
    nothing opened (never holding the path). A short `path` is looked for in the folder `base` only (no `base`: only a
    full path is shown). `start` stands in for subprocess.Popen and `run` for the bus client's run in a test."""
    p = target_in(path, base)
    if p is None:
        return NOT_HERE if base is None or _looks_full(path) else NOT_IN_FOLDER
    from halo_harness import closing
    if closing.stop_asked():
        return "Halo is closing"
    from halo_harness.studio import setup_door  # the rule every door asks: never over SSH, never with no display
    why = setup_door.no_browser_reason(env, platform)
    if why:
        return f"no window can open on the machine Halo runs on ({why}); select the path to copy it"
    platform = sys.platform if platform is None else platform
    if not (platform.startswith("win") or platform == "darwin"):
        shown = _show_items(p, env, run)
        if shown is not None:
            return shown
    argv = argv_for(p, platform)
    if not argv:
        if platform.startswith("win"):
            return NOT_HERE  # a text Explorer's command line cannot hold (a quote in it): no such path exists there
        return "this machine has no command that opens a folder (xdg-open was not found)"
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
          "env": closing.scrubbed_env()}
    if os.name != "nt":
        kw["start_new_session"] = True  # off this terminal: its Ctrl+C and its hang-up never reach the window
    try:
        closing.start_persons(start or subprocess.Popen, argv, **kw)  # explorer.exe answers 1 on success: never read
    except Exception as exc:
        return f"the file manager did not start ({type(exc).__name__})"
    return ""
