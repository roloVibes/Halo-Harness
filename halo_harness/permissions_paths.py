"""halo_harness.permissions_paths -- Halo 3.3.13.1 (plans/REVIEW-2026-11.md #2, PERMS-2): Windows spellings of a
local file that a drive-anchored path rule missed. With `Read(.env)` denied, `\\\\?\\C:\\<proj>\\.env` and
`\\\\localhost\\C$\\<proj>\\.env` decided allow and the Read tool returned the file.

    plain_drive(posix, windows=None) -> str
        `//?/C:/x` and `//./C:/x` -> `C:/x`; `//?/UNC/host/share/x` -> `//host/share/x`, then
        `//localhost/C$/x`, `//127.0.0.1/C$/x`, `//[::1]/C$/x` and `//<this host>/C$/x` -> `C:/x`
        (permissions._abs_posix runs every target and rule base through it on Windows)
    unc_ask(engine, tool_name, tool_input, tool) -> Rule | None
        any other `\\\\`-rooted path for a path tool, while a deny or ask path rule exists that covers that tool:
        the rule the call is asked about (the engine cannot tell which file a network path names)
"""

from __future__ import annotations

import dataclasses
import os
import re
import socket
from typing import Optional

_LONG_UNC = re.compile(r"^//[?.]/UNC/(.*)$", re.IGNORECASE)
_LONG_DRIVE = re.compile(r"^//[?.]/([A-Za-z]:(?:/.*)?)$")
_ADMIN_SHARE = re.compile(r"^//([^/]+)/([A-Za-z])\$(/.*)?$")
_PATH_KEYS = ("file_path", "path", "notebook_path")


def _this_host() -> set:
    names = {"localhost", "127.0.0.1", "[::1]", "::1"}
    try:
        host = socket.gethostname()
        names |= {host.lower(), host.split(".")[0].lower()}
    except OSError:
        pass
    return names


def plain_drive(s: str, windows: Optional[bool] = None) -> str:
    """A posix-style absolute path with the long-path and this machine's admin-share prefixes taken off."""
    if not (os.name == "nt" if windows is None else windows) or not s.startswith("//"):
        return s
    m = _LONG_UNC.match(s)
    if m:
        s = "//" + m.group(1)
    else:
        m = _LONG_DRIVE.match(s)
        if m:
            return m.group(1)
    m = _ADMIN_SHARE.match(s)
    if m and m.group(1).lower() in _this_host():
        return f"{m.group(2).upper()}:{m.group(3) or '/'}"
    return s


_GLOB_PART_UNREAD = re.compile(r"\[[:=.]|[?*+@!]\(")


def _part_may_be(pattern: str, name: str, dots: bool = True) -> bool:
    """A glob word's one part may match `name` in bash, whatever its shell options (case and a leading dot are
    ignored; a class or an extended pattern may match anything). r3: `dots=False` keeps bash's own leading-dot
    rule: a part that starts with `*` or `?` does not name a dot file (`build/*` is not `build/.env`)."""
    from fnmatch import fnmatchcase
    if _GLOB_PART_UNREAD.search(pattern):
        return True
    if not dots and name.startswith(".") and pattern[:1] in ("*", "?"):
        return False
    return fnmatchcase(name.lower(), pattern.replace("[^", "[!").lower())


def rule_reaches_folder(value: str, base_posix: str, folder: str, *, rest: Optional[str] = None,
                        windows: Optional[bool] = None, dots: bool = True) -> bool:
    """3.6.0.46 perms:P4 (r2): True when a deny or ask path rule's value may name a file at or below `folder` (an
    absolute posix path), the literal folder of a glob word: the rule's literal part (before its first glob
    character) lies at or below the folder, or the folder lies inside what the rule's pattern covers. A relative
    value (`.env`, `secrets/**`) may match at any depth below its base (`base_posix`): it covers all of the base,
    for a path that has its first part (`.env`, `secrets`). With `rest` (the glob word's parts below the folder)
    the word's parts must also be able to reach the rule: `nothing*/k` from the folder never reaches `secret/`."""
    win = os.name == "nt" if windows is None else windows
    v = value.replace("\\", "/")
    first = ""
    if v.startswith("//"):
        full = v[2:] if re.match(r"^[A-Za-z]:", v[2:]) else v[1:]
    elif v == "~" or v.startswith("~/"):
        full = os.path.expanduser("~").replace("\\", "/") + v[1:]
    elif re.match(r"^[A-Za-z]:/", v):
        full = v
    else:
        full = base_posix.rstrip("/") + "/**"
        first = (v[2:] if v.startswith("./") else v.lstrip("/")).split("/")[0]
    cut = min((full.find(c) for c in "*?[{" if c in full), default=-1)
    root = full if cut < 0 else full[:cut]
    f = folder.replace("\\", "/").rstrip("/") + "/"
    if win:
        root, f = root.lower(), f.lower()
    parts = None if rest is None else [p for p in rest.replace("\\", "/").split("/") if p]
    named = bool(first) and not any(c in first for c in "*?[{")  # a relative rule's literal first part

    def has_first(more: list) -> bool:  # below a relative rule's base, a part of the path must be `first`
        return not named or any(_part_may_be(p, first, dots) for p in more)

    if (root.rstrip("/") + "/").startswith(f):  # the rule's literal part is at or below the folder
        if parts is None:
            return True
        below = root[len(f):].split("/")
        for i, p in enumerate(parts):
            if i >= len(below) or not below[i]:
                return has_first(parts[i:])  # the word goes on below the rule's literal part
            if i == len(below) - 1 and cut >= 0:
                return True  # that part ends mid-name (`~/.ss*`)
            if not _part_may_be(p, below[i], dots):
                return False
        return True  # the word ends at or above the rule's folder
    inside = f.startswith(root) if cut >= 0 else f.startswith(root.rstrip("/") + "/")
    if inside and parts is not None and named and first.lower() not in f.lower().split("/"):
        return has_first(parts)  # the folder is below a relative rule's base, and has no `first` part
    return inside


def _raw_path(tool_input, tool) -> str:
    if tool is not None:
        try:
            got = tool.permission_content(tool_input)
            if isinstance(got, str) and got:
                return got
        except Exception:
            pass
    for key in _PATH_KEYS:
        v = tool_input.get(key) if isinstance(tool_input, dict) else None
        if isinstance(v, str) and v:
            return v
    return ""


def unc_ask(engine, tool_name: str, tool_input, tool, *, windows: Optional[bool] = None):
    """The rule to ask about for a network path the engine cannot map to a drive, or None."""
    if not (os.name == "nt" if windows is None else windows):
        return None
    from halo_harness.permissions import _applicable_path_rule_source_tools
    raw = _raw_path(tool_input, tool)
    s = raw.replace("\\", "/")
    if not s.startswith("//") or not plain_drive(s, True).startswith("//"):
        return None
    for rules, action in ((engine.deny_rules, "deny"), (engine.ask_rules, "ask")):
        tools = _applicable_path_rule_source_tools(tool_name, action)
        hit = next((r for r in rules if r.kind == "path" and r.tool in tools and not r.negated), None)
        if hit is not None:
            return dataclasses.replace(hit, raw=f"{hit.raw}; {raw[:120]} is a network path that cannot be matched "
                                                f"to a drive, so the call is asked")
    return None
