"""halo_harness.commands.custom -- `.claude/commands/**/*.md` +
`~/.claude/commands/**/*.md` (U0 scope B): each becomes a `kind="prompt"`
SlashCommand namespaced by its subdirectory (`.claude/commands/git/commit.md`
-> `/git:commit`), frontmatter via `config/frontmatter.py`. `@path` mentions
inside a command's body are intentionally left untouched here -- expanding
them is the core agent loop's job, not the command registry's.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from halo_harness.commands.registry import Registry, SlashCommand, expand_command_body
from halo_harness.config.frontmatter import parse as parse_frontmatter


def _namespaced_name(root: Path, md_path: Path) -> str:
    rel = md_path.relative_to(root).with_suffix("")
    return ":".join(rel.parts)


def _allowed_tools_list(fm: dict) -> list:
    allowed = fm.get("allowed-tools") if isinstance(fm, dict) else None
    if isinstance(allowed, str):
        from halo_harness.permissions import split_tool_rule_list
        return split_tool_rule_list(allowed)
    return allowed if isinstance(allowed, list) else []


def _make_run(body: str, allowed_tools: list, path: Optional[Path] = None, name: str = ""):
    def _run(args_text: str, facade) -> str:
        # finding 9: route `!cmd` pre-execution through the REAL session's
        # permission engine + stripped tool env when one is attached
        # (every real -p/TUI invocation); a bare/unit-test facade with no
        # session falls back to expand_command_body's own old strict-
        # frontmatter-only gate.
        session = getattr(facade, "session", None)
        grant, decide, dropped = allowed_tools, None, ""
        # 3.6.0.46 (trust:F2, trust:F3): a project's or a plugin's command, as its skills. With no session (`halo pack
        # test`'s fake one) there is no engine: the strict gate of its own frontmatter decides, as before.
        if path is not None and getattr(session, "permission_engine", None) is not None:
            from halo_harness.tools.skill_gate import for_slash
            grant, decide, dropped = for_slash(path, facade.cwd, allowed_tools, session, kind="command", name=name)
        result = expand_command_body(
            body, args_text, allowed_tools=grant, cwd=facade.cwd,
            permission_engine=getattr(session, "permission_engine", None),
            env=getattr(session, "tool_env", None), decide=decide,
        )
        if result.error:
            return f"halo: {result.error}" + dropped
        return result.text + dropped
    return _run


def _discover_dir(commands_dir: Path, *, source: str, name_prefix: Optional[str] = None) -> list:
    """`name_prefix` (W5, carried from W4a: a plugin root's own `commands/`
    tree) renames each command `<name_prefix>:<rel-path-name>`, the same
    `<plugin>:<name>` convention `commands/skills.py`'s own plugin skills
    use (binary-facts sec.11)."""
    if not commands_dir.is_dir():
        return []
    out = []
    for path in sorted(commands_dir.rglob("*.md")):
        if not path.is_file():
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fm, body = parse_frontmatter(raw)
        fm = fm if isinstance(fm, dict) else {}
        name = _namespaced_name(commands_dir, path)
        # 3.3.12.0 R4: a plugin's (a pack's) entry command, commands/<its name>.md, is also `/<its name>` when no
        # other command has that name (Registry.add registers an alias only then; a builtin keeps its own)
        entry = (name_prefix,) if name_prefix and name == name_prefix else ()
        if name_prefix:
            name = f"{name_prefix}:{name}"
        from halo_harness.commands.pack_run import make_run, pack_of, run_of  # 3.3.13.0 R3: a command runs a program
        pack = pack_of(commands_dir.parent) if name_prefix and "run" in fm else None  # 3.3.14.0 R1 (#9): granted bash
        run = run_of(fm, commands_dir.parent, pack) if pack is not None else None
        if run is not None:
            out.append(SlashCommand(name=name, description=fm.get("description", "") or "", kind="core",
                                    argument_hint=fm.get("argument-hint"), source="custom", path=path, aliases=entry,
                                    run=make_run(commands_dir.parent, run, name, body, pack.id)))
            continue
        studio = str(fm.get("studio") or "").strip() if name_prefix else ""  # 3.3.13.0 R2: opens the pack's section
        if studio:
            from halo_harness.commands.pack_studio import studio_run
            run, kind = studio_run(name_prefix, studio), "core"
        else:
            run, kind = _make_run(body, _allowed_tools_list(fm), *((path, name) if source != "user" else ())), "prompt"
        out.append(SlashCommand(
            name=name, description=fm.get("description", "") or "", kind=kind,
            argument_hint=fm.get("argument-hint"), source="custom", path=path, aliases=entry, run=run,
        ))
    return out


def register_custom_commands(reg: Registry, *, cwd: Path, home: Optional[Path] = None,
                              plugin_roots: Optional[list] = None) -> None:
    """Project `.claude/commands/**/*.md` registered first, so it wins a
    same-namespaced collision against the user's own copy (`Registry.add`
    never replaces an existing entry); then `~/.claude/commands/**/*.md`;
    then each `plugin_roots` entry's own `commands/**/*.md` (W5, carried
    from W4a: `--plugin-dir`/`--plugin-url`, Claude Code's plugin layout --
    `<plugin_root>/commands/`, no `.claude/` wrapper, since the root itself
    already IS the plugin's own directory)."""
    from halo_harness.config.paths import home as home_fn

    project_dir = Path(cwd) / ".claude" / "commands"
    user_home = Path(home) if home is not None else home_fn()
    user_dir = user_home / ".claude" / "commands"
    from halo_harness.tools.skill_gate import _inside  # 3.6.0.46: a session in the home folder: these are his own
    own = _inside(project_dir, user_dir) and _inside(user_dir, project_dir)
    for cmd in _discover_dir(project_dir, source="user" if own else "project"):
        reg.add(cmd)

    for cmd in _discover_dir(user_dir, source="user"):
        reg.add(cmd)

    if plugin_roots:
        from halo_harness.plugin_fetch import plugin_name_for_root
        for root in plugin_roots:
            prefix = plugin_name_for_root(root)
            for cmd in _discover_dir(Path(root) / "commands", source="plugin", name_prefix=prefix):
                reg.add(cmd)
