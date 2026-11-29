"""halo_harness.field_help -- the one plain line per field of a bio and a lineup
(and, 3.2.0.0 R1, of a pack's pack.yaml: `PACK`)
(Halo 3.1.1.0 R3: "one editor of record"). The TUI's read-only views
(tui/dialogs/agent_bio_editor.py, tui/dialogs/lineup_editor.py) show these
lines under each field, and Studio's bio form and lineup inspector show the
same lines: Studio reads them from `GET /api/field-help`
(studio/field_help_api.py), the bundle carries no copy.

Keys are `section.key` (a bio's `models.preference`, a lineup section's
`delegation.mode`); a lineup section's own line is its meaning. A field with
no entry shows no line (its label says it all).
"""

from __future__ import annotations

#: The bio's identity fields (no section; they never inherit through `extends`).
IDENTITY = {
    "name": "how /agent calls and lineups name this bio",
    "description": "one line: what this agent is for",
    "kind": "which family it belongs to (main, subagent, researcher, judge, reviewer, custom, media)",
    "tags": "search labels, comma separated",
    "extends": "inherit every field of another bio; the fields set here win",
    "from_pack": "the pack and version this bio was cloned from (pack@1.0.0); it changes nothing at run time",
}

#: One line per bio field, `section.key`.
BIO = {
    "models.preference": "the model this agent runs on, when it runs (auto: picked for each task; measured: the model that succeeded most here at its kind, else auto)",
    "models.fallback": "what to switch to when the preferred model keeps failing",
    "models.needs": "with preference auto or measured: what the picked model must have (vision, audio, video, pdf, reasoning, tools, long-context)",
    "models.effort": "how hard the model thinks (higher = better, slower, pricier)",
    "models.thinking": "let the model's own native thinking blocks through",
    "models.capabilities": "what the model must do (long-context, vision, tools ...): the best catalog model with every one; none: your default model",
    "models.context_budget": "cap this agent's context at a fraction (0-1) of the model's window",
    "tools.allow": "the only tools this agent may call (blank = the default set)",
    "tools.deny": "tools to withhold from this agent, even when allowed elsewhere",
    "tools.mcp_servers": "which MCP servers' tools this agent may call",
    "tools.permission_mode": "how permission asks are decided for this agent's tool calls",
    "tools.needs": "a pack bio's grants (bash, network, home-write, mcp:<server>): halo pack enable <id> --grant <need>",
    "tools.rules": "extra allow/ask/deny rules, one per line, the settings.json grammar (deny Bash(git push*))",
    "tools.capabilities": "the only capabilities this agent's tools come from (read, edit, bash, web, agent, mcp:<server>, media, recall)",
    "environment.secrets": "env names this agent's workers get from the secret broker at spawn ({env, ref}), never from a file",
    "environment.pass_to_tools": "broker keys this agent's tool children (Bash, MCP) may see too",
    "context.files": "files put in front of this agent's prompt (its reading list)",
    "context.skills": "skills this agent may invoke",
    "context.memory": "a private memory namespace (blank = no auto-memory)",
    "context.prompt_notes": "lines added after the bio's prompt (a coach card's Apply fills this)",
    "limits.max_iterations": "stop after this many model turns (0 = no cap)",
    "limits.timeout": "stop the whole run after this long (20m, 2h, 90s, 1d)",
    "limits.max_budget_usd": "stop when this agent's own spend passes this",
    "limits.concurrency": "how many copies may run at once",
    "output.handoff": "how the result returns: a summary, the full text, or structured",
    "output.report_to": "which position its results go back to",
    "environment.worktree": "run in its own git worktree (a second checkout, not isolation)",
    "environment.offline": "never touch the network",
    "acceptance.prompt": "the one-line smoke prompt `halo doctor --agents` runs",
    "acceptance.expect": "what a passing answer looks like (a substring, or non-empty)",
    "schedule.cron": "a 5-field cron expression; set this or every, not both",
    "schedule.every": "a period like 30m, 1h30m or 45s; set this or cron, not both",
    "schedule.prompt": "what the agent is asked each time the schedule fires",
    "schedule.model": "a model for the scheduled runs only (blank: the bio's own)",
    "triggers": "start this agent on a file change, a halo event or a message (from a role), once each time",
    "hooks": "commands run before or after a tool call, at the start or the finish (edit as YAML)",
}

#: One line per lineup section: what it is for.
LINEUP_SECTIONS = {
    "delegation": "how the main agent hands work to the others (mode, how many at once, the hand-back shape)",
    "routing": "which role or alias a kind of task goes to",
    "budget": "when delegation stops: money, turns, time, for the whole lineup",
    "escalation": "when a stuck member switches to a bigger model",
    "context": "the files, skills and memory every member starts with",
    "permissions": "the lineup's own permission mode and rules, on top of each bio's own",
    "pipeline": "stages that run in order; a required gate must pass",
    "acceptance": "the one smoke prompt `halo doctor --teams` runs through this lineup, and the test and review an Orchestra run on it starts with",
    "tiers": "stacks of members: main alone in tier 0; each tier spawns only into the next one down; "
             "a tier may name its own model and a trigger that starts it",
}

#: 3.3.16.0 R1b: what Halo does when a lineup leaves a section out, read from the code that applies it (the comment
#: names it). Studio's inspector shows it as "not set = Halo does ..."; the TUI's lineup view prints the same words.
LINEUP_DEFAULTS = {
    # teams_runtime.TeamControl.delegation/handoff_text; agent/subagent.effective_max_concurrent, effective_max_depth
    "delegation": "the main agent picks who gets each task; up to 4 run at once (agents.max_concurrent), only main "
                  "spawns (agents.max_depth 1), and a member's text comes back as it wrote it",
    # teams_runtime.TeamControl.route_call (no routing: a card's use_for words, else the role the call names)
    "routing": "a task goes to the card whose 'use for' words it names, else to the role the main agent asks for",
    # teams_runtime.TeamControl.budget_refusal (no caps: never stops); models_auto.DEFAULT_BAND
    "budget": "no lineup cap: each member stops at its own bio's limits; an auto member's model pick uses band mid",
    # teams_runtime.TeamControl.escalation_decision (no `to`: no switch)
    "escalation": "nothing happens until you set it: a stuck member stays on its model",
    # teams_runtime.TeamControl.member_context_addition, member_memory (no namespace: no shared memory)
    "context": "each member starts with its own bio's context only: no shared files, skills or memory",
    # agent/subagent._build_child_session (no team mode: the bio's, else the parent's, clamped to the parent's)
    "permissions": "each member runs in its bio's permission mode, else your session's, never looser than yours",
    # teams_runtime.TeamControl.stage_for, gate_block (no stages: no gate)
    "pipeline": "no stages: a member's result comes back with no gate to pass",
    # packs/lineup_run.run_defaults, goal_defaults (no acceptance: the goal's own test, plan auto)
    "acceptance": "nothing happens until you set it: an Orchestra run on it takes the test you give and runs its "
                  "plan without a pause",
    # teams_tiers.effective_tiers (one implicit tier, `all`); teams_runtime.TeamControl.tier_gate (undeclared: no gate)
    "tiers": "one tier holds every card: any member may spawn any other, within delegation's depth",
    # isolation/spec.resolve (no isolation: none); orchestra/workers.start_workers (a worktree per lane)
    "isolation": "workers run as you on this machine; an Orchestra run gives each lane its own git worktree",
}

#: One line per lineup section field, `section.path` (`section` alone: a section edited as one value).
LINEUP_FIELDS = {
    "delegation.mode": "manual, by-skill (routes by the words in a task) or round-robin",
    "delegation.max_parallel": "how many members may run at the same time",
    "delegation.max_depth": "1: only main spawns; a three-tier stack needs 2",
    "delegation.handoff": "how a member's result comes back: a summary, the full text, or structured",
    "delegation.forward_text": "show the member's text as it writes, not only at the end",
    "routing": "task kind -> member; default catches the rest",
    "budget.max_budget_usd": "stop delegating when the lineup's spend passes this",
    "budget.max_total_turns": "stop after this many turns across all members",
    "budget.max_wall_time": "stop after this long (3h, 45m, 1d)",
    "budget.agents_may_exceed": "a member may go past its own bio's budget",
    "budget.band": "an auto member's model pick: low the cheapest that fits, mid the best within 3x, high the strongest",
    "escalation.triggers": "what counts as stuck: tool failures, a context overflow, an exhausted budget",
    "escalation.to": "the model a stuck member switches to",
    "escalation.ask": "ask first (the approval card) before switching",
    "escalation.allow_fallbacks": "try the bio's own fallbacks before escalating",
    "context.files": "files every member reads",
    "context.skills": "skills every member may invoke",
    "context.memory.namespace": "the shared memory every member reads",
    "context.memory.writers": "the members that may write the shared memory",
    "permissions.mode": "the permission mode for every member's tool calls",
    "permissions.rules.deny": "rules every member is held to: these tool calls never run",
    "permissions.rules.ask": "these tool calls ask first",
    "permissions.rules.allow": "these tool calls run without asking",
    "permissions.offline": "no network tools for any member",
    "pipeline.stages": "one row per stage, in order: its name, the role or alias that runs it, its gate",
    "acceptance.prompt": "the smoke prompt",
    "acceptance.expect": "what a passing answer looks like (a substring, or non-empty)",
    "acceptance.test": "the test command an Orchestra run on this lineup starts with (halo orchestra new --lineup)",
    "acceptance.review": "an Orchestra run on this lineup pauses for the plan's review before it runs",
    "tiers": "tier 0 holds main alone; members left out join the last tier",
    # 3.1.6.0 R1: the Roles canvas's tier controls (Add tier, the box head, the box menu)
    "tiers.add": "a new tier box: name it, Enter adds it, then drag cards in (the first one also puts main alone in tier 0)",
    "tiers.rename": "double-click the name to rename the tier; Enter keeps it, Escape drops it",
    "tiers.menu": "this tier's own menu: rename, model, trigger, max parallel, delete",
    "tiers.model": "what this tier's members run on, unless a card names its own model or its bio pins one",
    "tiers.trigger": "starts this tier's lead (its first card) with the prompt, while a session on this lineup runs; "
                     "the lead may spawn its own tier and the next",
    "tiers.max_parallel": "how many of this tier's members may run at once (blank: no cap)",
    "tiers.purpose": "what this tier is for, in a few words (\"thinking\", \"the workers\"): its block's title, the Feed's group title",
    "tiers.delete": "remove the tier; its cards fall to the last tier (tier 0 stays)",
}

#: One line per field of a lineup's assignment (a card on the Roles canvas).
ASSIGNMENT = {
    "role": "which job this row picks the model for (main, subagent, reviewer ...)",
    "agent": "the bio that runs that job; a price shows in the costs",
    "as": "the name routing, tiers, positions and bios call this row by",
    "instances": "how many copies may run at once",
    "use_for": "words in a task that route it here, comma separated",
    "models": "a model for this row only (blank: the bio's own)",
    "description": "one line: what this lineup is for",
    "about": "how the pieces work together; members read it as 'How this team works'",
    "extends": "another lineup to inherit sections from",
    "workflows": "the pack workflows this lineup runs (a pack's lineup names its pack's own)",
    "from_pack": "the pack and version this lineup was cloned from (pack@1.0.0); it changes nothing at run time",
    "isolation": "where this lineup's Orchestra workers run: here as you (none), in a per-run container (on the host network unless network: none), or as a scoped OS user",
    "secrets": "where the workers' secret env values come from at spawn: the host's environment (none), 1password or env",
    "capabilities": "the only capabilities every member's tools come from; a tier, a card or a bio may name its own",
}

#: 3.1.4.0 R4: the one model control (Studio's ModelSelect) wherever an agent is configured.
MODEL_SELECT = {
    "runs_on": "the model this card runs on today: its own model, else its bio's",
    "card": "a model for this card only; the picker's first row keeps the bio's own",
    "main": "the lineup's main card: a session on this lineup starts on it",
    "bio": "the model every card on this bio runs on, unless the card names its own",
    "orchestra": "the model the lead and the workers run on; the picker's first row keeps the lineup's roles",
    "design": "the model this project's turns run on; the picker's first row keeps the default model",
    "team": "a stage runs on its lead member's lineup card: change the model there",
    "more": "the models you have, by provider: search, sort by price or context; a ref the list lacks is its last row",
    "test": "a one-token round trip through the same path a session uses",
    "refresh": "pull every enabled provider's model list again",
}


#: 3.2.0.0 R1: one line per key of a pack's pack.yaml (docs/EXTENSION_API.md "The manifest").
PACK = {
    "id": "the pack's id and namespace: its folder, and the prefix of every name it offers (doc-review)",
    "name": "the name a person reads",
    "version": "the pack's own version, semver (1.2.0)",
    "description": "one line: what the pack adds",
    "author": "who maintains it (a name, or name, email and url)",
    "license": "its license, an SPDX id such as MIT",
    "halo_api": "the extension API versions it works with ({min: '1.0', max: '1.9'})",
    "halo": "the Halo versions it works with (halo --version)",
    "capabilities": "what it can do, as names (docs.review)",
    "requires": "other packs it needs, each with a version or a range; and (3.3.12.0) the tools it needs, each {kind, name, install, url, license, why}: Halo never installs one",
    "contributes.agents": "its bios (agents/<name>.yaml, listed as <id>--<name>) and plugin agents (agents/<name>.md)",
    "contributes.teams": "its lineups (teams/<name>.yaml, listed as <id>--<name>)",
    "contributes.skills": "its skills folder (skills), each skill named <id>:<skill>",
    "contributes.commands": "its commands folder (commands), each command named <id>:<command>",
    "contributes.hooks": "its hooks file (hooks/hooks.json); loads once you grant hooks",
    "contributes.mcp": "its MCP servers (from .mcp.json); each starts once you grant mcp:<server>",
    "contributes.studio": "what it adds to Studio: sections after Orchestra, panels, palette lines, a settings form, its event lines and attention rows",
    "contributes.capabilities": "the capabilities it brings (each with what it requires of a host) and its inspector lines",
    "contributes.fleet": "contributes.capabilities under its name before extension API 1.4 (read the same; its mission key is ignored)",
    "contributes.artifacts": "its artifact schemas (artifacts/<name>.json): a workflow output's type, drawn by its x-halo-view",
    "contributes.events": "the event kinds it publishes on Studio's live feed; a kind's schema is events/<kind>.json",
    "contributes.workflows": "its workflows (workflows/<name>.yaml), compiled to Orchestra runs: halo orchestra new --workflow <id>/<name>",
    "contributes.policy": "3.3.10.0: its policy hooks -- a command in the pack whose allow, deny or ask decides each matching tool call once armed (after: true, its result too: pass, redact, drop; halo pack policy)",
    "contributes.modes": "3.3.10.0: its runtime modes (id, label, theme); turning one on arms the policies that name it (halo pack mode)",
    "contributes.themes": "3.3.12.0: its own palettes (id, label, posture: dark | light, palette: every token as #rrggbb); each is the theme <pack-id>/<id> while the pack is enabled (/theme, Settings -> Themes)",
    "contributes.setup": "3.3.11.0: its own Setup blocks (id, title, kind: form | check | note, after); shown in Setup while the pack is enabled (halo setup <pack>)",
    "contributes.services": "3.3.13.0: programs the supervisor keeps running while the pack is enabled (name, run, autostart, restart, health, log); needs the services grant (halo supervise services)",
    "contributes.cli": "3.4.0.0 (draft): its own top-level verbs (verb, module, help): halo <verb> runs the module's main(argv); needs the cli:<verb> grant",
    "contributes.slash": "3.4.0.0 (draft): its own slash commands (name, module, help): /<name> runs the module's run(args, facade); needs the cli:<name> grant",
    "contributes.doctor": "3.4.0.0 (draft): rows of halo doctor (id, module, help), the module's rows(ctx); needs the doctor grant",
    "contributes.settings": "3.4.0.0 (draft): rows of Studio's Settings (key, title, help, type, default), each packs.settings.<id>.<key>",
    "config.schema": "the shape of its settings (packs.settings.<id> in config.json)",
    "config.defaults": "the settings it starts with; yours win",
    "permissions": "what it asks you to grant: mcp:<server>, hooks, bash, network, home-write, studio-script, studio-routes",
    "migrations": "what changes for you between two versions ({from, to, note, settings: {old: new}}); halo pack update prints it first and renames those settings",
    "bundle": "3.3.7.0 R5: a capability bundle's resource claim -- needs (role -> any_of models, window, device), reservation (the model it holds), routing (where other work goes), latency_budget_ms",
}


def as_json() -> dict:
    """What `GET /api/field-help` answers."""
    return {"identity": dict(IDENTITY), "bio": dict(BIO), "lineup_sections": dict(LINEUP_SECTIONS),
            "lineup_fields": dict(LINEUP_FIELDS), "assignment": dict(ASSIGNMENT), "model_select": dict(MODEL_SELECT),
            "pack": dict(PACK), "lineup_defaults": dict(LINEUP_DEFAULTS)}


def bio_line(section: str, key: str = "") -> str:
    """The line for a bio field (`bio_line("models", "preference")`), or ''."""
    if not key:
        return IDENTITY.get(section) or BIO.get(section) or ""
    return BIO.get(f"{section}.{key}", "")


def lineup_line(section: str, path: str = "") -> str:
    """The line for a lineup section (no path: its meaning) or one of its fields, or ''."""
    if not path:
        return LINEUP_SECTIONS.get(section, "")
    return LINEUP_FIELDS.get(f"{section}.{path}", "")


def lineup_default(section: str) -> str:
    """3.3.16.0 R1b: what Halo does when the lineup leaves `section` out, or ''."""
    return LINEUP_DEFAULTS.get(section, "")
