"""scripts/realcheck/steps_click.py -- path-click (3.6.0.39 X6; the owner, 2026-12-15: "I want to click on files in the
chat of halo harness and then it open a browser to where that file is. So tired of copying locations. It should work
for Linux Kali, macOS, and windows").

A real `halo` in a terminal of its own (a pty, on Windows a pseudoconsole), the stand-in provider, a scratch project
holding `src/app.py`, `report.md` and `a folder/note one.txt`. One turn whose text names the full path of `note
one.txt`, `src/app.py:12`, `report.md` and `nofile.md`: the person's own prompt row shows them. Each is clicked with
the bytes a terminal sends for a click (an SGR press and release on one cell, steps_copy.drag_bytes' form), in a
terminal 400 columns wide so the long path stays on one row and the status bar has room for the whole line after
the session's folder (230 left it cut on Linux).

What a click must reach is the file manager's DOOR, never a real window:
  * Linux: stand-ins named `gdbus` and `xdg-open` (small `#!/bin/sh` scripts, first on the PATH of the halo it starts)
    write down each run; a made-up session bus address. A click on `src/app.py:12` and on `report.md` each runs the
    `gdbus` stand-in once with `ShowItems` and the file's own address; with the `gdbus` stand-in made to fail, a click
    on the full path runs `xdg-open` once on `a folder`; `nofile.md` runs neither and says nothing.
  * macOS and Windows (their starters are absolute system paths: no stand-in can stand first): HALO_NO_BROWSER=1, so
    the door says no. A click on `src/app.py:12` and on `report.md` each puts the line NO_WINDOW on the screen: the
    file was found and the click reached the door. `nofile.md` says nothing.
  * All three: the browser stand-in the harness sets is never asked (no web page), the session quits with Ctrl+C and
    nothing it started is left.
The step passes for no other reason: a click that is dropped, looked up in the wrong folder, sent to the browser, or
stopped before the door fails it."""
from __future__ import annotations

import os
import re
import shlex
import sys
import time
import urllib.parse
from pathlib import Path

from realcheck import fakes, screen
from realcheck.core import Fail, excerpt, wait_until
from realcheck.steps_a import _no_leftovers
from realcheck.steps_copy import cells, find

COLS, ROWS = 400, 40
NO_WINDOW = ("Cannot show that path in the file manager: no window can open on the machine Halo runs on "
             "(HALO_NO_BROWSER is set); select the path to copy it")
SAID = "Cannot show"  # the start of every line a click puts in the status bar when nothing was shown
SHOW_ITEMS = "org.freedesktop.FileManager1.ShowItems"
NOTICE_GONE_S = 14.0  # the status line stays 10 s (tui/path_click.NOTICE_S)
_WS = re.compile(r"\s+")


def door_here() -> str:
    """"bus" (Linux: stand-ins for gdbus and xdg-open) or "closed" (macOS, Windows: HALO_NO_BROWSER=1)."""
    return "bus" if sys.platform.startswith("linux") else "closed"


def stand_in(log: Path, fail_flag: "Path | None" = None) -> str:
    """A `#!/bin/sh` program that writes its run to `log` (`@@call`, `bus=<DBUS_SESSION_BUS_ADDRESS>`, one `arg=` line
    per argument) and exits 0, or 1 while `fail_flag` exists."""
    q = shlex.quote(str(log))
    body = ("#!/bin/sh\n{ printf '@@call\\n'; printf 'bus=%s\\n' \"$DBUS_SESSION_BUS_ADDRESS\"; "
            "for a in \"$@\"; do printf 'arg=%s\\n' \"$a\"; done; } >> " + q + "\n")
    if fail_flag is not None:
        body += "[ -e " + shlex.quote(str(fail_flag)) + " ] && exit 1\n"
    return body + "exit 0\n"


def calls(log: Path) -> list:
    """Each run a stand-in wrote down, in order: {"bus": address, "args": [argument, ...]}."""
    out: list = []
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.split("\n"):
        if line == "@@call":
            out.append({"bus": "", "args": []})
        elif out and line.startswith("bus="):
            out[-1]["bus"] = line[4:]
        elif out and line.startswith("arg="):
            out[-1]["args"].append(line[4:])
    return out


def item_uri(p: Path) -> str:
    """The `file://` address the file manager must be given for `p`: where it is named (its folder's links resolved,
    its own name not), percent-encoded (click-amendments X3)."""
    a = os.path.abspath(str(p))
    item = os.path.join(os.path.realpath(os.path.dirname(a)), os.path.basename(a))
    return "file://" + urllib.parse.quote(os.fsencode(item), safe="/")


def judge_show_items(run: "dict | None", want: Path, bus: str) -> str:
    """'' when `run` is one `gdbus` run asking the file manager over the session bus `bus` to pick `want` out; else
    what was wrong."""
    if run is None:
        return "the gdbus stand-in was not run"
    args = run["args"]
    bad = []
    if "--session" not in args or SHOW_ITEMS not in args:
        bad.append(f"it was not asked for {SHOW_ITEMS} on the session bus")
    if f"['{item_uri(want)}']" not in args:
        bad.append(f"it was not given {item_uri(want)!r}")
    if run["bus"] != bus:
        bad.append(f"its bus was {run['bus']!r}, not {bus!r}")
    return "; ".join(bad) + (f" (its arguments: {args})" if bad else "")


def said(grid: list, line: str) -> bool:
    """`line` stands on one row of the screen (a terminal may draw a space as a cursor move: spaces are not read)."""
    want = _WS.sub("", line)
    return any(want in _WS.sub("", "".join(row)) for row in grid)


def _click(t, at: "tuple[int, int]") -> None:
    x, y = at
    t.write(f"\x1b[<0;{x + 1};{y + 1}M".encode())
    time.sleep(0.15)
    t.write(f"\x1b[<0;{x + 1};{y + 1}m".encode())


def _grid(t) -> list:
    return cells(t.raw(), COLS, ROWS)


def _project(h) -> "tuple[Path, dict]":
    """(the folder with a space, {clicked words: the file it names}); `nofile.md` is named in the turn, not made."""
    folder = h.proj / "a folder"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "note one.txt").write_text("x\n", encoding="utf-8")
    (h.proj / "src").mkdir(parents=True, exist_ok=True)
    (h.proj / "src" / "app.py").write_text("x\n", encoding="utf-8")
    (h.proj / "report.md").write_text("x\n", encoding="utf-8")
    return folder, {"app.py": h.proj / "src" / "app.py", "report.md": h.proj / "report.md",
                    "note one.txt": folder / "note one.txt"}


def _stand_ins(h) -> dict:
    bin_dir = h.dir / "doorbin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    got = {"bin": bin_dir, "gdbus": h.dir / "gdbus-runs.txt", "xdg-open": h.dir / "xdg-open-runs.txt",
           "fail": h.dir / "gdbus-fails"}
    for name, fail in (("gdbus", got["fail"]), ("xdg-open", None)):
        p = bin_dir / name
        p.write_text(stand_in(got[name], fail), encoding="utf-8")
        p.chmod(0o755)
    return got


def _clicked(t, words: str, ev: dict) -> bool:
    at = find(_grid(t), words)
    ev.setdefault("found_at", {})[words] = at
    if at is None:
        return False
    _click(t, (at[0] + len(words) // 2, at[1]))
    return True


def _bus_clicks(t, files: dict, folder: Path, si: dict, bus: str, ev: dict, bad: list) -> None:
    """Linux: what each click made the door's stand-ins do."""
    g0, x0 = len(calls(si["gdbus"])), len(calls(si["xdg-open"]))
    ev["stand_in_runs_before_clicks"] = [g0, x0]
    if _clicked(t, "nofile.md", ev):
        time.sleep(2.5)
        if len(calls(si["gdbus"])) != g0 or len(calls(si["xdg-open"])) != x0:
            bad.append("a click on `nofile.md` (no such file) reached the file manager's door")
        if said(_grid(t), SAID):
            bad.append("a click on `nofile.md` (no such file) put a line in the status bar")
    for n, words in enumerate(("app.py", "report.md"), 1):
        if not _clicked(t, words, ev):
            continue
        runs = wait_until(lambda n=n: (lambda c: c if len(c) >= g0 + n else None)(calls(si["gdbus"])), 8.0) or []
        why = judge_show_items(runs[g0 + n - 1] if len(runs) >= g0 + n else None, files[words], bus)
        if why:
            bad.append(f"a click on `{words}`: {why}")
        if said(_grid(t), SAID):
            bad.append(f"a click on `{words}` said it could not show it: {excerpt(_status(t), 200)!r}")
    si["fail"].write_text("x", encoding="utf-8")  # the file manager does not answer the bus: the folder opens
    if _clicked(t, "note one.txt", ev):
        opened = wait_until(lambda: (lambda c: c if len(c) > x0 else None)(calls(si["xdg-open"])), 8.0) or []
        runs = calls(si["gdbus"])
        why = judge_show_items(runs[g0 + 2] if len(runs) > g0 + 2 else None, files["note one.txt"], bus)
        if why:
            bad.append(f"a click on the full path: {why}")
        if not opened:
            bad.append("a click on the full path, the file manager not answering the bus: xdg-open was not run")
        elif [os.path.realpath(a) for a in opened[x0]["args"]] != [os.path.realpath(str(folder))]:
            bad.append(f"a click on the full path ran xdg-open with {opened[x0]['args']}, not [{str(folder)!r}]")
    time.sleep(0.5)
    ev["gdbus_runs"] = [r["args"] for r in calls(si["gdbus"])]
    ev["xdg_open_runs"] = [r["args"] for r in calls(si["xdg-open"])]
    if len(ev["gdbus_runs"]) != g0 + 3 or len(ev["xdg_open_runs"]) != x0 + 1:
        bad.append(f"the door's stand-ins ran {len(ev['gdbus_runs']) - g0} x gdbus and {len(ev['xdg_open_runs']) - x0}"
                   " x xdg-open for the clicks, not 3 and 1")


def _status(t) -> str:
    """The line a click put on the screen (from SAID on), else the screen's last row."""
    rows = ["".join(row).rstrip() for row in _grid(t)]
    return next((r[r.find(SAID):] for r in rows if SAID in r), rows[-1] if rows else "")


def _closed_clicks(t, ev: dict, bad: list) -> None:
    """macOS, Windows (and a forced run elsewhere): the door says no window can open; that line on the screen shows
    the click found the file and reached the door."""
    if _clicked(t, "nofile.md", ev):
        time.sleep(2.5)
        if said(_grid(t), SAID):
            bad.append("a click on `nofile.md` (no such file) put a line in the status bar: "
                       f"{excerpt(_status(t), 200)!r}")
    for n, words in enumerate(("app.py", "report.md")):
        if n and not wait_until(lambda: not said(_grid(t), SAID), NOTICE_GONE_S):
            bad.append(f"the line of the click before `{words}` was still shown after {NOTICE_GONE_S:.0f} s: the next "
                       "click cannot be told apart")
            break
        if not _clicked(t, words, ev):
            continue
        if not wait_until(lambda: said(_grid(t), NO_WINDOW), 8.0):
            bad.append(f"a click on `{words}` did not put {NO_WINDOW!r} on the screen; the status row: "
                       f"{excerpt(_status(t), 200)!r}")
        ev.setdefault("lines", {})[words] = excerpt(_status(t), 200)


def path_click(ctx, door: str = ""):
    door = door or door_here()
    h = ctx.home("path-click")
    folder, files = _project(h)
    full = str(files["note one.txt"])
    env = ctx.env(h)
    si: dict = {}
    bus = "unix:path=" + str(h.dir / "no-bus")
    if door == "bus":
        si = _stand_ins(h)
        env["PATH"] = str(si["bin"]) + os.pathsep + env.get("PATH", "")
        env["DBUS_SESSION_BUS_ADDRESS"] = bus
    else:
        env["HALO_NO_BROWSER"] = "1"
    ev: dict = {"door": door, "full_path": full}
    bad: list = []
    t = ctx.terminal(h, env=env, cols=COLS, rows=ROWS)
    try:
        ev["session_up_s"] = round(screen.tui_ready(t, 60), 1)
        if not ev["session_up_s"]:
            raise Fail("the terminal session never showed its status line in 60 s: " + excerpt(t.plain(), 300), ev)
        from realcheck.steps_map import _say
        mark = _say(t, f"RC-ASK look at {full} and src/app.py:12 and report.md and nofile.md")
        if not t.wait_for(lambda s: fakes.ANSWER in s[mark:], 60):
            raise Fail("the session did not answer the turn in 60 s: " + excerpt(t.plain()[-600:], 300), ev)
        time.sleep(0.8)  # the last frame drawn
        ev["sgr_mouse_asked"] = b"\x1b[?1006h" in t.raw()
        if door == "bus":
            _bus_clicks(t, files, folder, si, bus, ev, bad)
        else:
            _closed_clicks(t, ev, bad)
        missing = [w for w, at in ev.get("found_at", {}).items() if at is None]
        if missing or len(ev.get("found_at", {})) < 4 - (door != "bus"):
            ev["screen"] = [("".join(row)).rstrip() for row in _grid(t) if "".join(row).strip()][-14:]
            bad.append(f"not on the screen, so not clicked: {missing or 'some of the words'}")
        ev["quit_keys"] = screen.quit_with_ctrl_c(t)
        ev["exit"] = t.poll()
        if ev["exit"] is None:
            bad.append(f"the session did not end on {ev['quit_keys']}")
    finally:
        if t.poll() is None:
            t.hard_kill()
        t.cleanup()
    _no_leftovers(ctx, h, "the session")
    opened = h.opened.read_text(encoding="utf-8").splitlines() if h.opened.is_file() else []
    asked = [ln for ln in opened if ln.strip()]
    ev["browser_asked"] = asked
    if asked:
        bad.append(f"the browser was asked to open {asked[:3]}: a click on a file must never open a web page")
    if bad:
        raise Fail("; ".join(bad), ev)
    if door == "bus":
        return ("clicks on `src/app.py:12` and `report.md` asked the file manager to pick each out over the bus; with "
                "the bus not answering the full path opened `a folder`; `nofile.md` nothing; no web page"), ev
    return ("clicks on `src/app.py:12` and `report.md` each reached the file manager's door; `nofile.md` nothing; "
            "no web page"), ev
