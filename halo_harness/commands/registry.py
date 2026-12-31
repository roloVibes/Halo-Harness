"""halo_harness.commands.registry -- `SlashCommand` + `Registry` (U0 scope B),
plus the `$ARGUMENTS`/`$0..$9`/`` !`cmd` `` substitution shared by a custom
command's and a skill's prompt body (plan D-TUI: "same fields as skills
minus name/paths"; binary facts/plan: 0-based `$ARGUMENTS[N]`/`$N`, no
placeholder -> `ARGUMENTS: <input>` appended, `` !`cmd` `` pre-execution
gated by `allowed-tools`, a failed/unpermitted command aborts the
invocation). `@path` expansion is explicitly left for the core (the agent
loop's own prompt assembly), never done here.
"""

from __future__ import annotations

import os
import re
import shlex
from halo_harness import subprocess_safe as subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

_BACKTICK_CMD_RE = re.compile(r"!`([^`]*)`")


def _hidden_command_names() -> "set[str]":
    """Halo 2.0.2 round 7 (init wizard brief, "Modes"): `roles`/`role`
    while `roles.enabled` is False -- hidden from `/help`, tab-completion and the generated-tip pool
    (`tui/tips.py`), never from `resolve()` itself (typing the command
    directly still works -- this is a discoverability default, not a
    refusal; the harness never gates behaviour this way). Best-effort:
    any error reading the config just means "nothing hidden" rather than
    breaking `/help`/completion outright."""
    hidden: "set[str]" = set()
    try:
        from halo_harness.roles import roles_mode_enabled
        if not roles_mode_enabled():
            hidden.update({"roles", "role"})
    except Exception:
        pass
    return hidden


@dataclass
class SlashCommand:
    name: str  # e.g. "help", "git:commit", "anthropic-skills:dataviz" (no leading "/")
    description: str = ""
    kind: str = "core"  # "ui" | "core" | "prompt"
    argument_hint: Optional[str] = None
    aliases: tuple = ()
    source: str = "builtin"  # "builtin" | "custom" | "skill"
    path: Optional[Path] = None
    run: Optional[Callable] = None  # (args_text: str, facade) -> str
    # H4 scope C: a skill's OWN frontmatter, separate from `user-invocable`
    # (which gates the `/` slash surface instead) -- `disable-model-
    # invocation: true` hides it from the Skill TOOL only; a skill may
    # still be typed as `/name` by the user even when this is False.
    model_invocable: bool = True
    allowed_tools: tuple = ()
    context_mode: Optional[str] = None  # None | "fork" | "agent" (frontmatter `context:`)

    def invocation(self) -> str:
        return f"/{self.name}"


class Registry:
    """A flat name -> SlashCommand map plus an alias map (a synced skill's
    bare name, when it doesn't collide -- binary facts sec.11). Callers
    control precedence entirely by the ORDER/METHOD they register in:
    `add()` never overwrites an existing name; `add_skill()` (skills.py's
    own registration path) DOES overwrite a same-named CUSTOM command (plan:
    "a skill wins over a same-named command") but never a builtin."""

    def __init__(self):
        self._commands: dict = {}
        self._aliases: dict = {}  # alias -> primary name

    def add(self, cmd: SlashCommand, *, replace: bool = False) -> bool:
        if cmd.name in self._commands and not replace:
            return False
        self._commands[cmd.name] = cmd
        self._register_aliases(cmd)
        return True

    def add_skill(self, cmd: SlashCommand) -> bool:
        existing = self._commands.get(cmd.name)
        if existing is not None and existing.source == "builtin":
            return False
        self._commands[cmd.name] = cmd
        self._register_aliases(cmd)
        return True

    def _register_aliases(self, cmd: SlashCommand) -> None:
        for alias in cmd.aliases:
            if alias not in self._commands and alias not in self._aliases:
                self._aliases[alias] = cmd.name

    def resolve(self, name: str) -> Optional[SlashCommand]:
        name = name.lstrip("/")
        if name in self._commands:
            return self._commands[name]
        if name in self._aliases:
            return self._commands.get(self._aliases[name])
        return None

    def complete(self, prefix: str) -> list:
        prefix = prefix.lstrip("/")
        hidden = _hidden_command_names()
        names = sorted((set(self._commands) | set(self._aliases)) - hidden)
        seen = set()
        out = []
        for n in names:
            if not n.startswith(prefix):
                continue
            cmd = self.resolve(n)
            if cmd is not None and id(cmd) not in seen:
                seen.add(id(cmd))
                out.append(cmd)
        return out

    def help_rows(self) -> list:
        """`[(invocation, description), ...]`, primary names only (not
        aliases), sorted alphabetically -- minus whatever `_hidden_
        command_names` excludes right now (Halo 2.0.2 round 7: `roles`/
        `role` while its own mode switch is off)."""
        hidden = _hidden_command_names()
        return [(f"/{name}", self._commands[name].description) for name in sorted(self._commands) if name not in hidden]

    def all(self) -> list:
        """Every registered command minus `_hidden_command_names()` --
        `tui/tips.py::generated_tips_for_registry` reads this, so a
        hidden command never grows an auto-generated tip either."""
        hidden = _hidden_command_names()
        return [self._commands[name] for name in sorted(self._commands) if name not in hidden]

    @staticmethod
    def discover(cwd, home=None, *, plugin_roots: Optional[list] = None) -> "Registry":
        from halo_harness.commands.builtins import register_builtins
        from halo_harness.commands.custom import register_custom_commands
        from halo_harness.commands.skills import register_skills

        reg = Registry()
        register_builtins(reg)
        register_custom_commands(reg, cwd=Path(cwd), home=home, plugin_roots=plugin_roots)
        register_skills(reg, cwd=Path(cwd), home=home, plugin_roots=plugin_roots)
        from halo_harness.commands.pack_studio import register_moved  # 3.3.13.0 R2: /design with its pack off
        register_moved(reg, cwd)  # 3.4.0.0 B: and a pack's own /<name>, a word that left the core
        return reg


def _make_mcp_prompt_run(mcp_manager, server: str, prompt_name: str, arg_names: list) -> Callable:
    """One `/mcp__<server>__<prompt>`'s `run` -- calls `prompts/get` and
    joins every returned message's own text into the turn's actual prompt
    (this command's `kind` is "prompt", same contract as a custom command
    or a skill: the returned string becomes `final_prompt`, never printed
    directly). Argument mapping is necessarily best-effort: a slash
    command's own input is one freeform string, while an MCP prompt
    declares its own named arguments -- a single-argument prompt gets the
    WHOLE typed text verbatim (the common case, e.g. a "topic" or "query"
    argument); more than one is mapped positionally by shell-style
    splitting."""
    def _run(args_text: str, facade) -> str:
        arguments: dict = {}
        if arg_names:
            if len(arg_names) == 1:
                if args_text:
                    arguments[arg_names[0]] = args_text
            else:
                # ruff B905: strict=False is deliberate here, not just the
                # lint default -- the USER typed args_text, so it may
                # legitimately have fewer or more space-separated tokens
                # than arg_names; zip's own shorter-wins truncation is
                # exactly "extra args ignored, missing ones left unset",
                # not a bug to crash over.
                for name, value in zip(arg_names, split_args(args_text), strict=False):
                    arguments[name] = value
        try:
            result = mcp_manager.get_prompt(server, prompt_name, arguments)
        except Exception as e:
            from halo_harness.mcp.errtext import scrub_for_manager  # 3.6.0.48: the error text scrubbed
            return (f"[could not load MCP prompt {server}:{prompt_name}: "
                    f"{scrub_for_manager(mcp_manager, f'{type(e).__name__}: {e}', server)}]")
        texts = []
        for message in getattr(result, "messages", None) or []:
            content = getattr(message, "content", None)
            text = getattr(content, "text", None)
            if isinstance(text, str):
                texts.append(text)
            elif isinstance(content, list):
                for block in content:
                    block_text = getattr(block, "text", None)
                    if isinstance(block_text, str):
                        texts.append(block_text)
        return "\n\n".join(texts) if texts else (args_text or "")
    return _run


def register_mcp_prompts(reg: "Registry", mcp_manager) -> None:
    """H8 scope E (deferred by H3): every connected MCP server's own
    prompts (`prompts/list`) become `/mcp__<server>__<prompt>` slash
    commands -- Claude Code's own naming convention for MCP-provided
    surfaces, mirroring `mcp__<server>__<tool>` tool names. `mcp_manager=
    None` (no MCP client this session, or `--bare`) is a no-op. A prompt
    name colliding with an existing command is skipped (`add()`'s own
    "never overwrites" rule -- a builtin or a project's own custom command
    always wins over a same-named MCP prompt)."""
    if mcp_manager is None:
        return
    for server, prompt in mcp_manager.prompts():
        prompt_name = getattr(prompt, "name", None)
        if not prompt_name:
            continue
        description = getattr(prompt, "description", None) or f"MCP prompt {prompt_name!r} from server {server!r}"
        arg_names = [a.name for a in (getattr(prompt, "arguments", None) or []) if getattr(a, "name", None)]
        hint = " ".join(f"<{a}>" for a in arg_names) or None
        cmd = SlashCommand(
            name=f"mcp__{server}__{prompt_name}", description=description, kind="prompt", argument_hint=hint,
            source="mcp", run=_make_mcp_prompt_run(mcp_manager, server, prompt_name, arg_names),
        )
        reg.add(cmd)


# =============================================================================
# Shared prompt-body substitution (custom.py + skills.py).
# =============================================================================

@dataclass
class ExpansionResult:
    text: str
    error: Optional[str] = None


def split_args(args_text: str) -> list:
    try:
        return shlex.split(args_text)
    except ValueError:
        return args_text.split()


def substitute_arguments(body: str, args_text: str) -> str:
    """`$ARGUMENTS` -> the raw joined text; `$ARGUMENTS[N]`/`$0`..`$9` ->
    0-based whitespace/quote-split tokens (skills/commands convention --
    explicitly NOT 1-based). No placeholder used AND arguments were given
    -> append `ARGUMENTS: <input>`.

    vibes/review.md finding 48: substitution is now ONE pass over the
    body that (a) never re-scans what it inserts -- `$ARGUMENTS`'s text
    used to be inserted first and then `$5` INSIDE the user's own
    arguments was replaced by the command's 5th token; (b) skips
    single-quoted spans entirely, so `$1` inside an awk body
    (`awk '{print $1}'`) stays literal exactly as the shell itself would
    leave it; (c) implements the `$ARGUMENTS[N]` form the module
    docstring already promised."""
    tokens = split_args(args_text)
    used = [False]

    def _repl(m):
        tok = m.group(0)
        if tok == "$ARGUMENTS":
            used[0] = True
            return args_text
        if tok.startswith("$ARGUMENTS["):
            used[0] = True
            idx = int(m.group(1))
            return tokens[idx] if 0 <= idx < len(tokens) else ""
        used[0] = True
        i = int(tok[1:])
        return tokens[i] if i < len(tokens) else ""

    pattern = re.compile(r"\$ARGUMENTS\[(\d+)\]|\$ARGUMENTS|\$[0-9]")
    parts = []
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if c == "'" and (i == 0 or body[i - 1].isspace() or body[i - 1] in "(=`"):
            # single-quoted span: literal, never substituted. Only a quote
            # that STARTS a shell token and has a closing quote on the same
            # line opens one -- an apostrophe inside a word ("user's",
            # "Don't") is prose and must not hide a later $ARGUMENTS
            # (review item 71).
            j = body.find("'", i + 1)
            eol = body.find(chr(10), i + 1)
            if j != -1 and (eol == -1 or j < eol):
                parts.append(body[i:j + 1])
                i = j + 1
                continue
        m = pattern.match(body, i)
        if m:
            parts.append(_repl(m))
            i = m.end()
            continue
        parts.append(c)
        i += 1
    out = "".join(parts)
    if not used[0] and args_text:
        out = out.rstrip("\n") + f"\n\nARGUMENTS: {args_text}"
    return out


def substitute_claude_vars(text: str, extra_vars: Optional[dict]) -> str:
    """finding 12 (major, h4-h5-h3c review): `${CLAUDE_SKILL_DIR}`/
    `${CLAUDE_SESSION_ID}`/`${CLAUDE_PROJECT_DIR}`/`${CLAUDE_EFFORT}` (the
    documented variables a skill/command body may reference -- mirrors
    `${CLAUDE_PLUGIN_ROOT}`'s own already-working substitution in
    config/plugins.py, generalised) substituted against `extra_vars`
    (`{NAME: value}`, value coerced to `str`; a var the caller didn't
    supply, or whose value is falsy/None, is left UNSUBSTITUTED rather
    than silently becoming an empty string, so a skill author can tell
    the difference between "genuinely empty" and "not wired up yet"). A
    no-op for a body with no `${...}` at all, or `extra_vars=None`."""
    if not extra_vars or "${" not in text:
        return text
    out = text
    for name, value in extra_vars.items():
        if value is None or value == "":
            continue
        out = out.replace(f"${{{name}}}", str(value))
    return out


def fill_claude_vars_in_commands(text: str, extra_vars: Optional[dict]) -> str:
    """3.2.1.0 R5: inside each `` !`cmd` `` span a `${CLAUDE_...}` value goes
    in as the span's shell reads it (Git Bash on Windows, bash on POSIX) --
    the rule a plugin hook's shell `command` has (3.2.1.0 R4,
    `packs/interpreter.fill_shell`): forward slashes on Windows, `shlex`-
    quoted where it sits bare (only a path with a space or another character
    the shell reads gets quotes), escaped inside the command's own "..." or
    '...'. Pasted as text, `!`sh ${CLAUDE_SKILL_DIR}/x.sh`` lost its
    backslashes on Windows ("No such file or directory"). The prose around
    the spans is left for `substitute_claude_vars` (the value as it is)."""
    if not extra_vars or "${" not in text or "!`" not in text:
        return text
    return _BACKTICK_CMD_RE.sub(lambda m: "!`" + _fill_command(m.group(1), extra_vars) + "`", text)


def _fill_command(command: str, extra_vars: Optional[dict]) -> str:
    """One span's command with each `${CLAUDE_...}` filled for its shell (fill_claude_vars_in_commands' rule)."""
    if not extra_vars or "${" not in command:
        return command
    from halo_harness.packs.interpreter import fill_shell, shell_path
    values = {f"${{{name}}}": (shlex.quote(shell_path(str(value))), shell_path(str(value)))
              for name, value in extra_vars.items() if value is not None and value != ""}
    return fill_shell(command, values) if values else command


class _UnfilledValue(Exception):
    """3.6.0.46 (round 2): a span's `${CLAUDE_...}` value holds a character the shell reads (a folder named
    `$(touch x)`): it is not filled in, so what runs can never differ from the span the card showed."""


_PLAIN_PUNCT = frozenset(" _./:@%+=,~-")


def _fill_span(command: str, extra_vars: Optional[dict], shell: bool) -> str:
    for name, value in (extra_vars or {}).items():
        if value is None or value == "" or f"${{{name}}}" not in command:
            continue
        from halo_harness.packs.interpreter import shell_path
        if not all(ch.isalnum() or ch in _PLAIN_PUNCT for ch in shell_path(str(value))):
            raise _UnfilledValue(f"the value of ${{{name}}} holds a character other than letters, digits, spaces and "
                                 "_ . / : @ % + = , ~ -, so it is not filled into a command")
    return _fill_command(command, extra_vars) if shell else substitute_claude_vars(command, extra_vars)


def _preexec_command_permitted(command: str, allow_rules: list) -> bool:
    """Strict: ONLY an explicit Bash allow rule counts -- unlike the
    permission engine's own `bash_allow_matches` (used for an interactive
    tool call), there is NO read-only-commands-never-need-a-rule carve-out
    here. A command file's `` !`cmd` `` pre-execution list is deliberately
    minimal-trust: every command it runs before the model ever sees the
    prompt must be named, in full, in its OWN frontmatter."""
    from halo_harness.permissions import _pattern_matches_text, bash_allow_matches
    stripped = command.strip()
    return any(rule.kind in ("exact", "prefix", "glob") and _pattern_matches_text(rule.kind, rule.value, stripped)
               for rule in allow_rules) and bash_allow_matches(stripped, allow_rules)  # 3.6.0.46 r3: every command


def run_preexec_commands(body: str, *, allowed_tools: Optional[list] = None, cwd: Path,
                          permission_engine: Optional[object] = None,
                          env: Optional[dict] = None, decide=None, fill=None,
                          prose=None) -> ExpansionResult:  # 3.3.13.1: decide
    """Replace every `` !`cmd` `` span with that command's stripped stdout.

    3.6.0.46 (perms:P2, the breaker): `fill` makes each span's command, `prose` each piece of text between the
    spans; the spans are found BEFORE either runs, so a value filled into the text can never make a new span (a
    folder path ending in '!' before a backtick did, after the untrusted-skill card had read the body).

    finding 9 (major, h4-h5-h3c review) -- two auto-mode leftovers fixed:
    (1) the pre-fix version refused, in EVERY permission mode including
    `auto`/`bypassPermissions`, any command not named verbatim in the
    command's OWN frontmatter `allowed-tools` ("a skill whose
    `` !`git status` `` isn't in its frontmatter fails even in
    bypassPermissions" -- verified); (2) it ran via
    `subprocess.run(shell=True)` (`/bin/sh`, i.e. `dash` on Kali/Debian --
    `[[ ... ]]` fails -- or `cmd.exe` on Windows) with the harness's raw
    `os.environ`, provider API keys included, and no deny-rule/hook check
    at all.

    When `permission_engine` is supplied (every real session call site),
    each frontmatter Bash rule is first registered as a TEMPORARY session
    allow rule (mirrors the Skill tool's own tool-calling `allowed-tools`,
    cleared at the next user message -- so it still works standalone, with
    no separate user-authored rule needed), then EVERY `!cmd` span is
    routed through `permission_engine.decide("Bash", ...)` -- `auto`/
    `bypassPermissions` allow it outright, `default`/`acceptEdits`/`plan`
    honour the user's own ask/deny rules (an `ask` outcome is treated as a
    denial here: there is no interactive card at pre-execution time,
    before the model has even seen the prompt). Executed via the SAME
    shell-selection function the Bash tool itself uses (`config.paths.
    git_bash()`: `/bin/bash -lc` on POSIX, Git Bash on Windows -- never
    `/bin/sh`/`cmd.exe`) and `env` (the caller's own `tool_child_env()`-
    stripped environment -- never a raw `os.environ` read here).
    `permission_engine=None` (a caller that never built one, e.g. a
    standalone unit test) falls back to the OLD strict-frontmatter-only
    gate and raw `subprocess.run(shell=True, env=env)` for backward
    compatibility.

    An unpermitted/denied or nonzero-exit command ABORTS the whole
    invocation (D-TUI: "a failed command aborts the invocation") -- the
    first such span stops and this returns with `.error` set."""
    from halo_harness.permissions import parse_rule

    frontmatter_bash_rules = [r.strip() for r in (allowed_tools or [])
                               if isinstance(r, str) and r.strip().startswith("Bash")]

    if permission_engine is not None:
        for rule_text in frontmatter_bash_rules:
            permission_engine.add_session_allow_rule(rule_text, temporary=True)
    else:
        allow_rules = [parse_rule(r, source="frontmatter", base_dir=Path(cwd), action="allow")
                       for r in frontmatter_bash_rules]

    out_parts = []
    pos = 0
    for m in _BACKTICK_CMD_RE.finditer(body):
        try:
            command = fill(m.group(1)) if fill is not None else m.group(1)
        except _UnfilledValue as e:  # 3.6.0.46 (round 2): the span as the card showed it, not run
            return ExpansionResult(text="", error=f"pre-execution command not permitted: {m.group(1)!r} ({e})")
        out_parts.append(prose(body[pos:m.start()]) if prose is not None else body[pos:m.start()])

        if permission_engine is not None:
            decision = (decide or permission_engine.decide)("Bash", {"command": command})  # packs too (skill_gate)
            if decision.action != "allow":
                return ExpansionResult(text="", error=(
                    f"pre-execution command not permitted: {command!r} ({decision.reason})"))
            from halo_harness.config.paths import git_bash
            shell_path = git_bash()
            if shell_path is None:
                return ExpansionResult(text="", error=(
                    f"pre-execution command failed to start: {command!r} (no POSIX shell available)"))
            argv = [str(shell_path), "-lc", command]
        else:
            if not _preexec_command_permitted(command, allow_rules):
                return ExpansionResult(text="", error=(
                    f"pre-execution command not permitted by this command's allowed-tools: {command!r} "
                    f"(add a matching Bash(...) rule to its frontmatter)"))
            argv = command  # shell=True below

        try:
            proc = subprocess.run(argv, shell=(permission_engine is None), cwd=str(cwd), env=env,
                                   capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            return ExpansionResult(text="", error=f"pre-execution command failed to start: {command!r} ({e})")
        if proc.returncode != 0:
            return ExpansionResult(text="", error=(
                f"pre-execution command exited {proc.returncode}: {command!r}\n{proc.stderr}"))
        out_parts.append(proc.stdout.rstrip("\n"))
        pos = m.end()
    out_parts.append(prose(body[pos:]) if prose is not None else body[pos:])
    return ExpansionResult(text="".join(out_parts))


def expand_command_body(body: str, args_text: str, *, allowed_tools: Optional[list] = None, cwd: Path,
                         permission_engine: Optional[object] = None, env: Optional[dict] = None,
                         claude_vars: Optional[dict] = None, decide=None) -> ExpansionResult:
    """`$ARGUMENTS`/`$N` substitution, then `${CLAUDE_...}` variable
    substitution (finding 12), then `` !`cmd` `` pre-execution -- the one
    entry point custom.py/skills.py/controller.py/tools/skill.py all
    call. `permission_engine`/`env` (finding 9) are threaded straight
    through to `run_preexec_commands`; `claude_vars` to
    `substitute_claude_vars`. All optional for a caller with no real
    session (a standalone unit test). 3.2.1.0 R5: a variable inside a
    `` !`cmd` `` span is filled for the POSIX shell that runs it
    (`fill_claude_vars_in_commands`) -- with a permission engine (Git Bash
    on Windows), and always on POSIX; the no-engine fallback on Windows runs
    the span with `shell=True` (cmd.exe), so it keeps the plain value."""
    substituted = substitute_arguments(body, args_text)
    # 3.6.0.46 (perms:P2): the spans are the ones in this text (skill_gate.spans reads the same); the variables go
    # into each span's command and into the prose apart, never into the text the spans are found in
    shell = permission_engine is not None or os.name != "nt"
    return run_preexec_commands(substituted, allowed_tools=allowed_tools, cwd=cwd,
                                 permission_engine=permission_engine, env=env, decide=decide,
                                 fill=lambda c: _fill_span(c, claude_vars, shell),
                                 prose=lambda t: substitute_claude_vars(t, claude_vars))


# =============================================================================
# H4 scope C: `@path` attachments in an EXPANDED command/skill body -- read
# via the same path-resolution a Read tool call would use and appended as
# SNAPSHOTS (never inlined into the prompt text itself), mirroring
# config/claude_md.py's own `@import` convention but for arbitrary file
# mentions in a slash-invoked prompt body. The `@`-mention text itself is
# left untouched in the submitted turn -- the model still sees exactly what
# the command/skill author wrote, plus the real file content alongside it.
# =============================================================================

_AT_MENTION_RE = re.compile(r"(?<![\w`@])@((?:~/|\.{1,2}/|//?)?[^\s`'\"()<>]+)")
_AT_MENTION_MAX_BYTES = 200_000


def extract_at_mentions(text: str, *, cwd: Path) -> "list[Path]":
    """Every `@path` mention that resolves to a REAL, existing regular
    file under (or reachable from) `cwd` -- a mention that doesn't
    resolve is left alone for the model to notice/ask about, never an
    error here. Deduplicated, in first-seen order."""
    out: "list[Path]" = []
    seen: set = set()
    for m in _AT_MENTION_RE.finditer(text or ""):
        raw = m.group(1).rstrip(".,;:!?)")
        if not raw:
            continue
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = Path(cwd) / p
        try:
            resolved = p.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        out.append(resolved)
    return out


AT_MENTION_DENIED_NOTE = "(not attached: a Read deny rule matches this file)"


def at_mention_read_denied(path, permission_engine) -> bool:
    """Review 3 item 65: True when the session's own deny rules cover a
    Read of `path` -- rule hits only (a mode's ask/deny for paths outside
    the folder does not apply to a mention the user wrote)."""
    if permission_engine is None:
        return False
    decision = permission_engine.decide("Read", {"file_path": str(path)})
    return getattr(decision, "action", None) == "deny" and getattr(decision, "matched_rule", None) is not None


def read_at_mention_snapshots(text: str, *, cwd: Path, max_bytes: int = _AT_MENTION_MAX_BYTES,
                              permission_engine=None) -> "list[tuple[str, str]]":
    """`[(path_str, content_text), ...]` for every `@path` mention
    `extract_at_mentions` finds -- best-effort: an unreadable or
    oversized file is silently skipped (its `@mention` stays in the
    submitted text either way; a model that needs it can still Read it
    directly), never raised. A file a Read deny rule covers gets
    `AT_MENTION_DENIED_NOTE` in place of its content."""
    out: "list[tuple[str, str]]" = []
    for path in extract_at_mentions(text, cwd=cwd):
        if at_mention_read_denied(path, permission_engine):
            out.append((str(path), AT_MENTION_DENIED_NOTE))
            continue
        try:
            if path.stat().st_size > max_bytes:
                continue
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        out.append((str(path), content))
    return out
