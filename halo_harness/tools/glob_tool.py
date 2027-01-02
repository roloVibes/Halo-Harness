"""halo_harness.tools.glob_tool -- the Glob tool (H2 scope A). Wording
matches Claude Code's own Glob tool exactly. Recursive glob (`**` included),
mtime-descending sort, a 500-result cap, and `.git`/`node_modules`/`.venv`/
`__pycache__` pruned out of every result regardless of how permissive the
pattern is (module named glob_tool.py, not glob.py, purely so nothing here
is ever mistaken for -- or shadows -- the stdlib `glob` module by a reader
skimming file names)."""

from __future__ import annotations

import os
from pathlib import Path

from halo_harness.perm_shell import windows_drive_glob, windows_drive_path
from halo_harness.tools.base import Tool, ToolContext, ToolResult
from halo_harness.tools.grep_tool import _real_inside

DESCRIPTION = (
    "- Fast file pattern matching tool that works with any codebase size\n"
    "- Supports glob patterns like \"**/*.js\" or \"src/**/*.ts\"\n"
    "- Returns matching file paths sorted by modification time\n"
    "- Use this tool when you need to find files by name patterns\n"
    "- When you are doing an open ended search that may require multiple rounds of globbing and "
    "grepping, use the Agent tool instead (if available)"
)

_PRUNE_DIRS = frozenset({".git", "node_modules", ".venv", "__pycache__"})
MAX_RESULTS = 500


def pattern_root(base: Path, pattern: str) -> Path:
    """3.6.0.26 H (the review's finding 3a): the deepest folder EVERY match of `pattern` searched from `base` lies in
    -- what the permission engine rates a Glob by (permissions._categorize), as a Read of that path would be. `..`
    climbs (`../../outside/*` is `<base>/../../outside`), an absolute pattern starts at its own anchor, the literal
    segments before the first wildcard go down. `*` is one segment (`*/..` cancels); `**` counts as no segment, the
    highest it can reach (`**/../x` reaches `<base>/../x`)."""
    path = Path(windows_drive_glob(pattern))  # 3.6.0.51: `/c/x/*` starts at C:/x on Windows, as Git Bash reads it
    root = Path(path.anchor) if path.anchor else Path(base)
    stack: list = []
    for seg in (path.parts[1:] if path.anchor else path.parts):
        if seg in ("", "."):
            continue
        if seg == "..":
            at = next((i for i in range(len(stack) - 1, -1, -1) if stack[i] != "**"), None)
            if at is None:
                root = root.parent
            else:
                del stack[at]
            continue
        stack.append("**" if seg == "**" else "*" if any(c in seg for c in "*?[{") else seg)
    prefix = []
    for seg in stack:
        if seg in ("*", "**"):
            break
        prefix.append(seg)
    return root.joinpath(*prefix)


class GlobTool(Tool):
    name = "Glob"
    description = DESCRIPTION
    is_read_only = True
    input_schema = {
        "type": "object",
        "properties": {
            "pattern": {"type": "string", "description": "The glob pattern to match files against"},
            "path": {"type": "string", "description": (
                "The directory to search in. If not specified, the current working directory will "
                "be used. IMPORTANT: Omit this field to use the default directory. DO NOT enter "
                "\"undefined\" or \"null\" - simply omit it for the default behavior. Must be a "
                "valid directory path if provided."
            )},
        },
        "required": ["pattern"],
    }

    def summary(self, input: dict) -> str:
        return f"Glob({input.get('pattern', '')})"

    def permission_content(self, input: dict) -> str:
        return windows_drive_path(input.get("path", "")) if isinstance(input, dict) else ""

    def run(self, input: dict, ctx: ToolContext) -> ToolResult:
        pattern = input.get("pattern") if isinstance(input, dict) else None
        if not pattern or not isinstance(pattern, str):
            return ToolResult("The pattern parameter is required", is_error=True)
        pattern = windows_drive_glob(pattern)  # 3.6.0.51: Git Bash's `/c/x` is C:/x on Windows

        base_str = windows_drive_path(input.get("path")) if isinstance(input, dict) else None
        base = Path(base_str) if base_str else ctx.cwd
        if not base.is_absolute():
            base = ctx.cwd / base
        if not base.exists():
            return ToolResult(f"Path does not exist: {base}", is_error=True)
        if not base.is_dir():
            return ToolResult(f"Path is not a directory: {base}", is_error=True)

        try:
            candidates = list(base.glob(pattern))
        except (ValueError, NotImplementedError, OSError) as e:
            return ToolResult(f"Invalid glob pattern {pattern!r}: {e}", is_error=True)

        matches = []
        # finding 15: files a Read deny rule names never appear in results.
        engine = getattr(ctx, "permission_engine", None)
        reader = getattr(engine, "read_denied", None)
        # 3.6.0.48 (E-M1): Glob is rated by its base or its pattern's root (pattern_root), as Grep is by its folder, so
        # a match is listed only when its real place is that root, the base, or a working folder: a name reached
        # through a file link or a folder link (an NTFS junction) out of them is skipped, as Grep skips it.
        dirs_of = getattr(engine, "working_dirs", None)
        roots = list(dirs_of()) if callable(dirs_of) else [ctx.cwd] + list(getattr(ctx, "extra_dirs", None) or [])
        real_roots = []
        for r in [base, pattern_root(base, pattern)] + roots:
            try:
                real_roots.append(os.path.normcase(str(Path(r).resolve())))
            except (OSError, RuntimeError, ValueError):
                pass
        folder_inside: dict = {}  # a folder's real place is looked up once, not once per file in it
        for p in candidates:
            try:
                if p.is_symlink():
                    inside = _real_inside(p, real_roots)
                else:
                    inside = folder_inside.get(p.parent)
                    if inside is None:
                        inside = folder_inside[p.parent] = _real_inside(p.parent, real_roots)
                    # a pattern with no wildcard names one file, and its root is that file: its own real place
                    inside = inside or _real_inside(p, real_roots)
                if not inside:
                    continue
                if reader is not None and reader(p):
                    continue
                if not p.is_file():
                    continue
                if any(part in _PRUNE_DIRS for part in p.relative_to(base).parts[:-1]):
                    continue
                mtime = p.stat().st_mtime
            except OSError:
                continue
            matches.append((mtime, p))

        matches.sort(key=lambda t: t[0], reverse=True)
        total = len(matches)
        matches = matches[:MAX_RESULTS]
        if not matches:
            return ToolResult("No files found")
        lines = [str(p) for _, p in matches]
        if total > MAX_RESULTS:
            lines.append(f"... [showing {MAX_RESULTS} of {total} matches; narrow the pattern for the rest]")
        return ToolResult("\n".join(lines))
