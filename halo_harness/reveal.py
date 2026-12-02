"""halo_harness.reveal -- show a file in the system's file manager (3.6.0.36).

A full path Halo showed is clicked, in the terminal or in Studio: the folder that holds the file opens, with the file
selected where the system can do that (Windows and macOS; on Linux the folder opens). The file manager is the PERSON'S
own program, started the way their editor is (closing.start_persons): no owner variables, out of Halo's Job, no ledger
row, so the closing procedure never counts it and never ends it.

Nothing is ever run AS a program here: a file is selected, a folder is opened. The path travels as ONE argument, never
through a shell. A path is text a model may have written: only a full path of something that exists on this machine
is shown, and a network path (two leading slashes) is refused BEFORE anything looks at it (asking whether it exists
would already reach out to the machine it names).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

NOT_HERE = "not a full path of a file or folder that exists on this machine"


def target(path) -> Optional[Path]:
    """The existing full path `path` names (`~` expanded), else None: relative, missing, empty, a network path."""
    text = str(path or "").strip().strip('"').strip("'").strip()
    if not text or any(ch in text for ch in "\x00\r\n"):
        return None
    if text[:2] in ("\\\\", "//"):  # a network or device path: never touched, not even to ask whether it exists
        return None
    try:
        p = Path(os.path.expanduser(text))
        if not p.is_absolute() or not p.exists():
            return None
    except (OSError, ValueError):
        return None
    return p


def _program(platform: str) -> Optional[str]:
    """The file manager's starter by its full path (never a bare name looked up beside the current folder)."""
    if platform.startswith("win"):
        return (os.environ.get("SystemRoot") or r"C:\Windows").rstrip("\\/") + "\\explorer.exe"
    if platform == "darwin":
        return "/usr/bin/open"
    return shutil.which("xdg-open")


def argv_for(p: Path, platform: Optional[str] = None) -> Optional[list]:
    """The command that shows `p`: its folder with the file selected (Windows, macOS), else its folder. None when
    this machine has no such command (Linux without xdg-open)."""
    platform = sys.platform if platform is None else platform
    prog = _program(platform)
    if not prog:
        return None
    is_dir = p.is_dir()
    if platform.startswith("win"):
        return [prog, str(p)] if is_dir else [prog, "/select,", str(p)]
    if platform == "darwin":
        return [prog, str(p)] if is_dir else [prog, "-R", str(p)]
    return [prog, str(p if is_dir else p.parent)]


def reveal(path, *, platform: Optional[str] = None, env: Optional[dict] = None,
           start: Optional[Callable] = None) -> str:
    """Show `path` in the file manager. "" when the file manager was started; else the plain reason nothing opened.
    `start` stands in for subprocess.Popen in a test."""
    p = target(path)
    if p is None:
        return NOT_HERE
    from halo_harness import closing
    if closing.stop_asked():
        return "Halo is closing"
    from halo_harness.studio import setup_door  # the rule every door asks: never over SSH, never with no display
    why = setup_door.no_browser_reason(env, platform)
    if why:
        return f"no window can open here ({why})"
    argv = argv_for(p, platform)
    if not argv:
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
