"""halo_harness.config.claude_md -- CLAUDE.md / AGENTS.md instruction
discovery, comment stripping, and @import expansion (plan D-CFG). Hand-
written (not drafted): the fence-detection logic needs literal triple-
backtick strings, which repeatedly confused the OpenRouter-drafting
pipeline's own code-fence extraction -- see wip/harness/spec-H0-config-
claude_md.md for the full behavioral spec this implements.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from halo_harness.config.paths import claude_config_dir, home, managed_dir

_MAX_IMPORT_HOPS = 4
_MAX_FILE_BYTES = 4 * 1024 * 1024  # 4 MiB

# `(?<![\w`@])@((?:~/|\.{1,2}/|//?)?[^\s`'"()<>]+)` -- an @mention that is
# NOT preceded by a word char, backtick, or another '@' (so "user@host" or
# "@@x" don't trigger), capturing a path-shaped token.
_IMPORT_RE = re.compile(r"(?<![\w`@])@((?:~/|\.{1,2}/|//?)?[^\s`'\"()<>]+)")

# A line that (after stripping leading whitespace) opens or closes a fenced
# code block: three-or-more of the SAME fence character (backtick or tilde).
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})")


@dataclass
class InstructionFile:
    path: Path
    text: str
    source: str


@dataclass
class ScopedRule:
    """A `.claude/rules/*.md` file whose frontmatter has a `paths:` glob (or
    comma-separated string) -- loaded on first matching Read/Edit/Glob
    rather than unconditionally at launch [bin sec.7, finding 9], unlike an
    unscoped rule (which behaves exactly like a CLAUDE.md and lands in
    `InstructionBundle.files` instead)."""
    path: Path
    text: str
    patterns: list
    # 3.6.0.37 P2 (in memory only): the folder the globs are relative to -- the one that holds the rule's `.claude`
    # folder; a user rule's (~/.claude/rules) is the session's folder. None: the process's folder.
    base: "Path | None" = None


def _glob_spellings(pat: str) -> list:
    """`pat` and the spellings in which a `**/` stands for no folder at all (gitignore: `a/**/b` matches `a/b`)."""
    out = [pat]
    for p in out:
        for alt in ([p[3:]] if p.startswith("**/") else []) + ([p.replace("/**/", "/", 1)] if "/**/" in p else []):
            if alt and alt not in out:
                out.append(alt)
    return out


def scoped_rule_match(rule: ScopedRule, touched_path) -> "str | None":
    """3.6.0.37 P2: the touched path relative to the rule's folder (forward slashes) when one of the rule's `paths:`
    globs matches it, else None. The globs go through the matcher the permission rules use
    (permissions.path_rule_regex: `**` any depth, `*` one segment, `{a,b}`); a glob with no `/` matches a file name
    at any depth, one with a `/` is anchored at the rule's folder. Both paths are resolved first (as a permission
    rule's target is), so the comparison is case-sensitive against the spelling the file system gives."""
    from halo_harness.permissions import _abs_posix, path_rule_regex
    base = Path(rule.base) if rule.base is not None else Path.cwd()
    p = Path(str(touched_path))
    if not p.is_absolute():
        p = base / p
    try:
        target, root = _abs_posix(p), _abs_posix(base).rstrip("/")
    except (OSError, ValueError, RuntimeError):
        return None
    if not target.startswith(root + "/"):
        return None
    for pat in rule.patterns:
        for spelling in _glob_spellings(str(pat).replace("\\", "/")):
            try:
                regex, _is_abs = path_rule_regex(spelling, base, any_depth="/" not in spelling.strip("/"))
            except (OSError, ValueError, RuntimeError):
                continue
            if regex.match(target):
                return target[len(root) + 1:]
    return None


@dataclass
class InstructionBundle:
    files: list = field(default_factory=list)
    scoped_rules: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def render(self) -> str:
        if not self.files:
            return ""
        return "\n\n".join(f"## {f.path}\n\n{f.text}" for f in self.files)

    def scoped_rules_for(self, touched_path) -> list:
        """Rules whose `paths:` glob matches `touched_path` (`scoped_rule_match`: an absolute path, or one relative
        to the rule's own folder)."""
        return [r for r in self.scoped_rules if scoped_rule_match(r, touched_path) is not None]


# ---- fence-aware helpers ----------------------------------------------------

def _fenced_line_mask(text: str) -> list:
    """Return a list, one bool per line of `text.splitlines()`, True when
    that line is INSIDE a fenced code block (the fence delimiter lines
    themselves count as inside, matching how a comment/import touching a
    delimiter line should still be left alone)."""
    lines = text.splitlines()
    mask = [False] * len(lines)
    fence_char = None
    fence_len = 0
    in_fence = False
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        m = _FENCE_RE.match(stripped)
        if m:
            token = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = token[0]
                fence_len = len(token)
                mask[i] = True
            elif token[0] == fence_char and len(token) >= fence_len:
                mask[i] = True
                in_fence = False
                fence_char = None
                fence_len = 0
            else:
                mask[i] = True  # a fence-shaped line of the WRONG char, still inside
        else:
            mask[i] = in_fence
    return mask


def strip_block_html_comments(text: str) -> str:
    """Remove <!-- ... --> spans that cover one or more WHOLE lines, leaving
    a comment that sits inside a fenced code block untouched. Works line-
    oriented: a comment is only stripped when both its opening `<!--` and
    closing `-->` are found outside any fence; an inline (same-line,
    non-block) comment is left alone -- this project's own CLAUDE.md-style
    files only ever use the block form for this purpose."""
    lines = text.splitlines(keepends=True)
    mask = _fenced_line_mask(text)

    # Work on the whole non-fenced text as one blob so a comment spanning
    # multiple lines is still caught, then re-stitch with the fenced lines
    # left untouched.
    out = []
    i = 0
    n = len(lines)
    while i < n:
        if mask[i]:
            out.append(lines[i])
            i += 1
            continue
        # Not fenced: look for a comment start on this (or the running)
        # non-fenced text starting here.
        line = lines[i]
        start_idx = line.find("<!--")
        if start_idx == -1:
            out.append(line)
            i += 1
            continue
        # Search forward (only across further NON-fenced lines) for -->.
        buf = line
        j = i
        end_idx = buf.find("-->", start_idx)
        while end_idx == -1 and j + 1 < n and not mask[j + 1]:
            j += 1
            buf += lines[j]
            end_idx = buf.find("-->", start_idx)
        if end_idx == -1:
            # No closer found before EOF or a fence boundary -- leave as-is.
            out.append(line)
            i += 1
            continue
        cleaned = buf[:start_idx] + buf[end_idx + 3:]
        out.append(cleaned)
        i = j + 1
    return "".join(out)


def _is_inside_inline_code(line: str, pos: int) -> bool:
    """True if character index `pos` in `line` falls inside a `` `...` ``
    inline code span (simple odd/even backtick-run counting)."""
    count_before = 0
    idx = 0
    while idx < pos:
        if line[idx] == "`":
            run = 1
            while idx + run < len(line) and line[idx + run] == "`":
                run += 1
            count_before += 1
            idx += run
        else:
            idx += 1
    return count_before % 2 == 1


def _find_imports(text: str) -> list:
    """Return [(match_text_without_leading_@, start, end), ...] for every
    @import token in `text` that is outside a fenced block and outside an
    inline code span."""
    mask = _fenced_line_mask(text)
    lines = text.splitlines(keepends=True)
    bare_lines = text.splitlines()
    results = []
    offset = 0
    for i, line in enumerate(lines):
        bare = bare_lines[i] if i < len(bare_lines) else line.rstrip("\n")
        if not mask[i]:
            for m in _IMPORT_RE.finditer(bare):
                if not _is_inside_inline_code(bare, m.start()):
                    results.append(m.group(1))
        offset += len(line)
    return results


# ---- import expansion -------------------------------------------------------

def _resolve_import_target(token: str, importer_dir: Path) -> Path:
    if token.startswith("~/"):
        return (home() / token[2:]).resolve()
    if token.startswith("//"):
        return Path(token[1:]).resolve()
    if token.startswith("/"):
        return Path(token).resolve()
    return (importer_dir / token).resolve()


def _expand_one(
    file_path: Path,
    text: str,
    source: str,
    *,
    cwd: Path,
    trusted: bool,
    skip_unapproved_silently: bool,
    warnings: list,
    visited: set,
    hop: int,
    out: list,
) -> None:
    """Append `InstructionFile(file_path, text, source)` to `out`, then
    recursively append any @imports it contains (already comment-stripped
    text is expected)."""
    out.append(InstructionFile(path=file_path, text=text, source=source))
    if hop >= _MAX_IMPORT_HOPS:
        return

    from halo_harness.config.claude_md_imports import refused  # 3.4.1.2 (ENGINE-2): the import rule, one place
    for token in _find_imports(text):
        target = _resolve_import_target(token, file_path.parent)
        if target in visited:
            continue  # cycle-safe: skip silently
        if not target.exists() or not target.is_file():
            warnings.append(f"import not found: {target} (from {file_path})")
            continue
        try:
            size = target.stat().st_size
        except OSError:
            warnings.append(f"import not found: {target} (from {file_path})")
            continue
        if size > _MAX_FILE_BYTES:
            warnings.append(f"skipped {target} (larger than 4 MiB)")
            continue
        why = refused(target, file_path, cwd=cwd, trusted=trusted)
        if why:  # a refusal is a warning the owner sees (InstructionBundle.warnings: /memory, halo doctor)
            if not (skip_unapproved_silently and why.startswith("import not approved")):
                warnings.append(why)
            continue
        try:
            imported_text = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            warnings.append(f"import not found: {target} (from {file_path})")
            continue
        imported_text = strip_block_html_comments(imported_text)
        visited.add(target)
        _expand_one(
            target, imported_text, f"import:{target}",
            cwd=cwd, trusted=trusted, skip_unapproved_silently=skip_unapproved_silently,
            warnings=warnings, visited=visited, hop=hop + 1, out=out,
        )


# ---- top-level file loading --------------------------------------------------

def _load_one(
    path: Path, source: str, *, cwd: Path, trusted: bool, skip_unapproved_silently: bool,
    warnings: list, out: list, seen: set,
) -> bool:
    """Load one root-level instruction file (not itself an @import target)
    if it exists and passes the size check; returns True iff it was loaded
    (used by the AGENTS.md-fallback / CLAUDE.md-presence tracking above).
    `seen` is ONE set shared across the WHOLE discover_instructions() call
    (finding 10) -- a file already loaded anywhere (managed/user/an earlier
    ancestor/an earlier import) is silently skipped here instead of
    reappearing, and the same set backs @import cycle-safety in
    `_expand_one` so an import shared by two different root files is only
    ever included once."""
    resolved = path.resolve()
    if resolved in seen:
        return False
    if not path.exists() or not path.is_file():
        return False
    try:
        size = path.stat().st_size
    except OSError:
        return False
    if size > _MAX_FILE_BYTES:
        warnings.append(f"skipped {path} (larger than 4 MiB)")
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    text = strip_block_html_comments(text)
    seen.add(resolved)
    _expand_one(
        path, text, source, cwd=cwd, trusted=trusted,
        skip_unapproved_silently=skip_unapproved_silently, warnings=warnings,
        visited=seen, hop=0, out=out,
    )
    return True


def _ancestors_root_to_leaf(cwd: Path) -> list:
    """cwd and every ancestor, root-first, EXCLUDING the bare filesystem
    root itself (`C:\\`, `/`) -- Claude Code never treats the root as a
    project directory [finding 9]. Test seam: BRIDGE_TEST_ANCESTOR_ROOT
    stops the walk at (and includes) that directory instead of the real
    filesystem root -- otherwise a fixture built under the OS temp dir
    (e.g. `C:\\Users\\you\\AppData\\Local\\Temp\\...`) would also probe
    real ancestors like the actual `C:\\Users\\you` for a CLAUDE.md that
    has nothing to do with the fixture (finding 14)."""
    cwd = cwd.resolve()
    boundary = os.environ.get("BRIDGE_TEST_ANCESTOR_ROOT")
    chain = [cwd] + list(cwd.parents)
    if boundary:
        boundary_resolved = Path(boundary).resolve()
        trimmed = []
        for p in chain:
            trimmed.append(p)
            if p == boundary_resolved:
                break
        chain = trimmed
        chain.reverse()
        return chain
    chain.reverse()  # root first
    return chain[1:] if len(chain) > 1 else chain


def _pattern_spellings(pat: str) -> "tuple[str, ...]":
    """The pattern as written and, 3.6.0.0 R12, with its literal folder part spelled by `folder_key`: a file path
    here is resolved (macOS: /var is /private/var), so a pattern written through the symlink matched nothing."""
    cut = min([i for i in (pat.find(c) for c in "*?[") if i >= 0], default=len(pat))
    head, sep, _ = pat[:cut].rpartition("/")
    if not sep or not head:
        return (pat,)
    from halo_harness.config.paths import folder_key
    if os.name == "nt" and os.path.isabs(head):
        # the file is resolve()d (a junction, a subst or mapped drive followed), so the pattern's folder is
        # spelled the same way; only used to match, never stored
        try:
            resolved = os.path.realpath(head).replace("\\", "/")
        except (OSError, ValueError):
            resolved = head
    else:
        resolved = folder_key(head).replace("\\", "/")
    return (pat,) if resolved == head else (pat, resolved + pat[len(head):])


def _excluded(path: Path, patterns: list) -> bool:
    if not patterns:
        return False
    norm = str(path.resolve()).replace("\\", "/")
    return any(fnmatch.fnmatch(norm, p) for pat in patterns for p in _pattern_spellings(pat))


def _split_paths_field(value) -> list:
    """A rule's `paths:` frontmatter is documented as "globs (list or comma
    string, braces)" [bin sec.7] -- accept either shape."""
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        # 3.6.0.37 P2-f: a comma inside braces (`src/*.{ts,tsx}`) is part of its pattern, not a split
        parts, depth, cur = [], 0, ""
        for ch in value:
            depth += (ch == "{") - (ch == "}" and depth > 0)
            if ch == "," and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
        parts.append(cur)
        return [p.strip() for p in parts if p.strip()]
    return []


def _load_rules_dir(
    rules_dir: Path, source: str, *, cwd: Path, trusted: bool, skip_unapproved_silently: bool,
    warnings: list, out: list, scoped_out: list, seen: set, base: "Path | None" = None,
) -> None:
    """Load every `*.md` under `rules_dir` (recursively): a file with a
    `paths:` frontmatter key is SCOPED (appended to `scoped_out`, not
    rendered at launch); an unscoped rule loads immediately like a CLAUDE.md
    file [bin sec.7: "unscoped rules load at launch like .claude/CLAUDE.md"]."""
    if not rules_dir.is_dir():
        return
    for path in sorted(rules_dir.rglob("*.md")):
        resolved = path.resolve()
        if resolved in seen or not path.is_file():
            continue
        try:
            if path.stat().st_size > _MAX_FILE_BYTES:
                warnings.append(f"skipped {path} (larger than 4 MiB)")
                continue
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        from halo_harness.config.frontmatter import parse as parse_frontmatter
        fm, body = parse_frontmatter(raw)
        patterns = _split_paths_field(fm.get("paths")) if isinstance(fm, dict) else []
        seen.add(resolved)
        text = strip_block_html_comments(body if fm else raw)
        if patterns:
            scoped_out.append(ScopedRule(path=path, text=text, patterns=patterns, base=base or rules_dir.parent.parent))
        else:
            _expand_one(path, text, source, cwd=cwd, trusted=trusted,
                        skip_unapproved_silently=skip_unapproved_silently,
                        warnings=warnings, visited=seen, hop=0, out=out)


def discover_instructions(
    cwd,
    settings,
    trusted: bool,
    bare: bool = False,
    skip_unapproved_silently: bool = False,
) -> InstructionBundle:
    """managed -> ~/.claude/CLAUDE.md + ~/.claude/rules/** -> root-to-leaf
    walk (CLAUDE.md / .claude/CLAUDE.md / AGENTS.md fallback / .claude/rules/**
    / CLAUDE.local.md, at EVERY ancestor, filesystem root excluded) [bin
    sec.7, finding 9]; one `seen` path-set for the whole call dedups a file
    reachable through more than one route (finding 10, e.g. cwd==home makes
    `~/.claude/CLAUDE.md` and the home ancestor's `.claude/CLAUDE.md`
    literally the same file). `instructionFiles=="managed-only"` suppresses
    everything below the managed tier."""
    if bare:
        return InstructionBundle(files=[], scoped_rules=[], warnings=[])

    cwd = Path(cwd)
    claude_md_excludes = list(getattr(settings, "claude_md_excludes", None) or [])
    instruction_files = getattr(settings, "instruction_files", None) or "claude-md-or-agents-md"

    warnings: list = []
    files: list = []
    scoped_rules: list = []
    seen: set = set()
    from halo_harness.config.claude_md_imports import use
    use(settings, cwd)  # 3.4.1.2 (ENGINE-2): every import passes this session's Read deny rules
    common = dict(cwd=cwd, trusted=trusted, skip_unapproved_silently=skip_unapproved_silently,
                  warnings=warnings, seen=seen)

    # 1. Managed CLAUDE.md -- never subject to claudeMdExcludes, always loaded.
    _load_one(managed_dir() / "CLAUDE.md", "managed", out=files, **common)
    if instruction_files == "managed-only":
        return InstructionBundle(files=files, scoped_rules=scoped_rules, warnings=warnings)

    # 2. ~/.claude/CLAUDE.md + ~/.claude/rules/** (loaded first [bin sec.7]).
    user_path = claude_config_dir() / "CLAUDE.md"
    if not _excluded(user_path, claude_md_excludes):
        _load_one(user_path, "user", out=files, **common)
    elif user_path.exists():
        warnings.append(f"excluded by claudeMdExcludes: {user_path}")
    _load_rules_dir(claude_config_dir() / "rules", "user:rules", out=files, scoped_out=scoped_rules, base=cwd.resolve(),
                    **common)

    # 3. Root-to-leaf ancestor walk.
    for directory in _ancestors_root_to_leaf(cwd):
        found_claude_md = False
        for candidate, tag in ((directory / "CLAUDE.md", f"project:{directory}"),
                                (directory / ".claude" / "CLAUDE.md", f"project:{directory}/.claude")):
            if candidate.exists():
                if _excluded(candidate, claude_md_excludes):
                    warnings.append(f"excluded by claudeMdExcludes: {candidate}")
                    continue
                if _load_one(candidate, tag, out=files, **common):
                    found_claude_md = True

        want_agents = (
            instruction_files == "claude-md-and-agents-md"
            or (instruction_files == "claude-md-or-agents-md" and not found_claude_md)
        )
        if want_agents and instruction_files != "claude-md":
            for candidate, tag in ((directory / "AGENTS.md", f"project:{directory}"),
                                    (directory / ".claude" / "AGENTS.md", f"project:{directory}/.claude")):
                if candidate.exists() and candidate.resolve() not in seen:
                    if _excluded(candidate, claude_md_excludes):
                        warnings.append(f"excluded by claudeMdExcludes: {candidate}")
                        continue
                    _load_one(candidate, tag + ":agents", out=files, **common)

        # .claude/rules/** at THIS ancestor, then CLAUDE.local.md at THIS
        # ancestor (finding 9: per-ancestor, not just once at cwd).
        _load_rules_dir(directory / ".claude" / "rules", f"project:{directory}/.claude/rules",
                        out=files, scoped_out=scoped_rules, **common)
        local_path = directory / "CLAUDE.local.md"
        if local_path.exists():
            if _excluded(local_path, claude_md_excludes):
                warnings.append(f"excluded by claudeMdExcludes: {local_path}")
            else:
                _load_one(local_path, f"local:{directory}", out=files, **common)

    return InstructionBundle(files=files, scoped_rules=scoped_rules, warnings=warnings)
