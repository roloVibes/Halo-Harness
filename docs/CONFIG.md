# Configuration

Read this when you want to know which file sets what: every config file, key and environment variable Halo reads.

Exactly which files this harness reads (Claude Code's own config, unchanged)
and which it owns (its own small state under `~/.halo/`), how they're
merged, every environment variable, and precisely what is never written.
Permissions/hooks *behavior* (as opposed to where their config lives) is
covered in [ARCHITECTURE.md](ARCHITECTURE.md); Databricks credential
discovery specifically is covered in [DATABRICKS.md](DATABRICKS.md).

## Which file sets what, here: `halo config where`

`halo config where` prints every file below that is in effect for the folder
you run it in, what each one sets and which file wins when two set the same
key; `halo doctor --config` checks all of them against Halo's schemas and
validators. See [COMMANDS.md](COMMANDS.md)'s last section.

## Claude Code files -- read only, never written (except where noted)

### `settings.json` precedence

Five layers, later wins, merged by `config/settings.py::resolve_settings`:

| Layer | Path | Notes |
|---|---|---|
| `policySettings` (managed) | `C:\Program Files\ClaudeCode\managed-settings.json` (Windows) / `/etc/claude-code/managed-settings.json` / `/Library/Application Support/ClaudeCode/managed-settings.json`, plus every `*.json` under a sibling `managed-settings.d/` | highest precedence, always read, never trust-gated |
| `flagSettings` | `--settings` (inline JSON or a file path) | second-highest |
| `localSettings` | `<cwd>/.claude/settings.local.json` | |
| `projectSettings` | `<cwd>/.claude/settings.json` | |
| `userSettings` | `~/.claude/settings.json` (`$CLAUDE_CONFIG_DIR` if set) | lowest precedence |

`--setting-sources` restricts which of `user`/`project`/`local` are read at
all (`policySettings`/`flagSettings` are always included; an empty value reads
none of the three). Merge rules,
applied key by key across the whole stack: most scalar keys are plain
highest-layer-wins; a **list**-valued key is concatenated across every layer
that set it and de-duplicated (order-preserving) -- *unless* the
highest-precedence layer that touched it set something else entirely
(a scalar), in which case that wins outright, never merged; `env` and
`hooks` are always accumulated (a lower layer's own hook/env entry is never
discarded by a higher layer setting more); `permissions.allow/ask/deny/
additionalDirectories` follow the same list-concatenation rule, scoped to
that one sub-object. `fallbackModel`/`modelPicker`/`availableModels`/
`modelSettings` are whole-value, highest-layer-wins, never merged field by field.
`fallbackModel` (a model, a comma list or a list) is the fallback list of a session started from the command
line or from Studio when `--fallback-model` is not given; the flag wins. Like `model`, it is read from a project
you have not trusted too. A helper, a workflow step and Halo's own sessions do not take it.

**Trust**: an *untrusted* `project`/`local` layer has `permissions.allow`,
`permissions.additionalDirectories`, `permissions.defaultMode`, `env`, `hooks`,
`disableAllHooks`, `plansDirectory`,
`autoMemoryDirectory`, `enableAllProjectMcpServers`/`enabledMcpjsonServers`
and the command-naming keys (`statusLine`, `apiKeyHelper`,
`otelHeadersHelper`, ...) stripped before merging -- `permissions.deny`/`.ask`
always survive regardless of trust (a repo you haven't trusted yet can still
have its own denials honored, just never its own extra permissions/secrets/
hooks). Trust itself (`config/claude_json.py::is_trusted`) is true when any
of: `projects[cwd].hasTrustDialogAccepted` for `cwd` or an ancestor up to
the git root (or the filesystem root if not in a repo); `CLAUDE_CODE_SANDBOXED`
is set to any non-empty value; or `~/.halo/trust.json` has an entry
for the normalized cwd (this harness's own trust store -- written by a
future trust-prompt flow, not yet interactive).
Since 3.6.0.46 an untrusted layer's `enabledPlugins` may only switch
plugins off: its `false` entries are laid over what the layers below it
set, and its `true` entries and its list form are dropped. Since 3.6.0.46
`halo worktree rm` reads these layers with the trust of the folder it runs
in, as a session does: in a folder you have not trusted, neither the
folder's own `WorktreeRemoved` hook nor that of a plugin only its settings
switch on runs (before, both ran). Since 3.6.0.46 `halo recall` reads them
so too: in a folder you have not trusted, the `autoMemoryDirectory` of the
folder's `.claude/settings.local.json` is not taken (before, it was).

### Permissions and hooks

The rule grammar, mode table, and hook protocol are architecture, not
config -- see `docs/ARCHITECTURE.md`'s "Permissions" and "Hooks protocol"
sections. Configuration-relevant summary: `permissions.allow`/`.ask`/`.deny`
live inside `settings.json` at every layer above; hooks live in that same
file's top-level `hooks` key at every layer (concatenated, never
overridden -- every matching hook from every layer runs); a plugin's own
`hooks/hooks.json` is a separate, additional source, with
`${CLAUDE_PLUGIN_ROOT}` substituted first (per field since 3.2.1.0 R4: a
shell `command` gets the path as its shell reads it, forward slashes on
Windows; `args` and the rest get it as it is -- docs/ARCHITECTURE-permissions.md
"Hooks protocol"). There is no separate freestanding
`hooks.json` for an ordinary user/project outside a plugin. What these
rules decide, and what they do not:
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).

Halo's own two ready-made hooks, off until you give each a command, are `turn.format_after_edit` and
`turn.tests_before_stop` in `~/.halo/config.json` (Settings -> Steer and turn; no project file can set them). Each
is one program with its arguments, run without a shell in the session's folder (no pipes, no `&&`; on Windows a
`.cmd` or `.bat` program such as `npx` gets each argument in double quotes, and one holding `%`, `!` or `"` is not
run: [KNOWN-LIMITS.md](KNOWN-LIMITS.md#the-ready-made-hooks-turnformat_after_edit-turntests_before_stop)); they start
with the next session, are off under `--bare` and `disableAllHooks`, and `turn.ready_hooks_folder` keeps both to
sessions started in that folder or below it. A formatter that leaves files it does not know alone:
`halo config set turn.format_after_edit "npx prettier --write --ignore-unknown"` (the edited file's path is
added last; a file it changed is one line to the model, a failure one line to you). A test command:
`halo config set turn.tests_before_stop "python -m pytest -q -x"` (you see "tests before a stop: running ..."
before it runs; a failure goes back to the model with its last lines at most 2 times in one turn, then the turn ends
with one line to you; a time-out or a command that cannot start is "not checked"; a helper's stop never runs it).
The command is yours, what it loads is the project's: with one of the two on, project files the command itself
loads (a test run's `conftest.py` and test files, a formatter's own config file) run when a model has edited them,
without a Bash permission question.

### CLAUDE.md / AGENTS.md / rules / memory

Discovery order (`config/claude_md.py::discover_instructions`; `bare`/
`--bare` skips this whole section): managed `CLAUDE.md` (never excluded,
always loaded) -> `~/.claude/CLAUDE.md` + `~/.claude/rules/**/*.md` -> a
root-to-leaf walk of every ancestor directory from the filesystem root down
to `cwd` (root itself excluded), at each one: `CLAUDE.md` and/or
`.claude/CLAUDE.md`, then `AGENTS.md`/`.claude/AGENTS.md` if
`instructionFiles` calls for it (see below), then that ancestor's own
`.claude/rules/**/*.md`, then `CLAUDE.local.md`. A `.claude/rules/*.md` file
with a `paths:` frontmatter glob is **scoped** -- held back and only
given to the model the first time a matching file is Read/Edited/Written/Globbed this
session (once; again at the next match after a compaction or `/clear`), rather than loaded
unconditionally at launch like an ordinary `CLAUDE.md`. Its globs are matched relative to
the folder that holds that `.claude` folder (a `~/.claude/rules` rule: the session's folder):
`**` any depth, `*` one folder level, `{a,b}`; a glob without `/` matches a file name at any
depth. Letter case: the rule's folder and the touched file are resolved first and then compared
case-sensitively; on Windows resolving gives the spelling stored on disk (`SRC/x.py` matches `src/**` when the
folder is `src`), on macOS it keeps the spelling as typed, so another case does not match (not run on a Mac).
At most 8,000 characters of a rule
(the rest is cut and the cut names the file), and three rules or 24,000 characters at a
time (one that does not fit comes at its next match). A scoped rule's text is given as it is written: its
`@path` lines are not expanded. `@path`/`@~/path`/`@//abs/path` imports inside the other files above
are expanded recursively (max 4 hops, 4 MiB per file, cycle-safe). Since 3.4.1.2
(`config/claude_md_imports.py`): in an **untrusted** folder the project's files import only from inside the cwd
(your own `~/.claude/CLAUDE.md` still imports its `*.md` neighbours); under the Claude config folder only `*.md` is
ever imported, never `.credentials.json`, `settings*.json`, `projects/`, `history.jsonl` or session logs, trusted or
not; and every import passes the session's Read deny rules. Each refusal is a warning, printed once when the session
starts -- never silently included.

`settings.instructionFiles` (really
`pluginConfigs.<the agents-md plugin>.options.instructionFiles`, with a
legacy top-level `projectInstructions` mapping onto the same four values)
picks the `CLAUDE.md`/`AGENTS.md` policy per ancestor: `managed-only`
(nothing below the managed tier), `claude-md` (never read `AGENTS.md`),
`claude-md-or-agents-md` (the default -- `AGENTS.md` only where no
`CLAUDE.md` was found at that ancestor), or `claude-md-and-agents-md`
(both, always). `claudeMdExcludes` (a glob list) removes specific files from
this whole walk regardless of policy.

**Memory** (`config/memory.py`): the directory is
`~/.claude/projects/<slug-of-the-git-root-or-cwd>/memory/`, unless
`settings.autoMemoryDirectory` overrides it (that key is **never** honored
from an untrusted, or any, `projectSettings` layer -- policy/flag/local/user
only). `MEMORY.md` there is the index (capped at 200 lines / 25,000 bytes
when injected into a session, truncated with a marker beyond that); every
sibling `*.md` is a topic file, indexed by its own frontmatter
`name`/`description`/`type`/`modified` (checked at the top level first, a
nested `metadata:` block overriding per-key if present). `autoMemoryEnabled`
(default true) and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` both disable it
entirely.

### Skills, custom commands, agents

- **Skills**: `~/.claude/skills/`, `.claude/skills/`, one `SKILL.md` per
  directory. `disable-model-invocation: true` hides a skill from the
  model's own Skill *tool* only -- a user can still always type `/name`.
  Main is given the list of the skills its Skill tool may run (name and the
  first sentence of the description; at most 40 lines of 150 characters) at a
  session's start, after `/clear` and after a compaction; a helper is not, and
  a local or small-window main (the lean prompt) is not sent it.
- **Custom commands**: `~/.claude/commands/`, `.claude/commands/`, one
  `.md` file per command. See `docs/SLASH-COMMANDS.md` for the shared
  `$ARGUMENTS`/`` !`cmd` ``/`@path` body-expansion pipeline both of these
  (and skills) go through.
- **Agents** (`config/agents_md.py::discover_agents`), nearest-wins within
  each tier, later tier overrides an earlier one by `name`: three built-ins
  (`general-purpose`, `Explore`, `Plan`) -> `~/.claude/agents/**/*.md` ->
  every `.claude/agents/**/*.md` walking from `cwd` up to the git root
  (nearest directory wins) -> `--agents` (inline JSON or a file) -> plugin
  `agents/**/*.md` -> managed `agents/**/*.md` (highest). Frontmatter
  `tools:`/`disallowedTools:`/`skills:` accept a comma string or a YAML
  list; `model:` resolves invocation override -> frontmatter -> env
  `CLAUDE_CODE_SUBAGENT_MODEL`/`settings.subagentModel` -> the parent
  session's own model (`haiku` maps to the parent's *small* model
  specifically); a bare `Agent`/`Task` tools entry (or `Agent(name)`/
  `Task(name)`) restricts which `subagent_type`s that agent may itself
  invoke.

### Plans, keybindings, `~/.claude.json`, `.mcp.json`, plugins

- **Plans**: `~/.claude/plans/` by default, or `settings.plansDirectory`.
- **Keybindings**: `~/.claude/keybindings.json`, merged additively onto the
  built-in defaults (see `docs/SLASH-COMMANDS.md`).
- **`~/.claude.json`**: trust dialog state (`projects[cwd].
  hasTrustDialogAccepted`), user-scope `mcpServers`, and
  `projects[cwd].mcpServers` (local-scope MCP servers) -- read on every
  session; **written only by `halo mcp add`/`add-json`/`remove`**
  (see `docs/COMMANDS.md`), which preserve the file's own existing indent
  width, trailing newline, BOM, and every key they don't touch, exactly
  matching what the real `claude mcp add`/`remove` would do. No other code
  path in this harness ever writes this file.
- **`.mcp.json`** (project-scope MCP servers): read from `<cwd>/.mcp.json`;
  a server there needs first-time approval (`enabledMcpjsonServers`/
  `enableAllProjectMcpServers` in the folder's own entry in
  `~/.claude.json`, or, in a trusted folder or a git worktree of a trusted
  repo only, in a settings file (yours, a `--settings` file, managed
  policy or the folder's `.claude/settings.local.json`), or a
  print-mode run in a trusted folder, or a prior approval recorded in
  `~/.halo/mcp-approvals.json`, which holds for that exact entry in that
  one folder only) before it's ever started. Since 3.6.0.48 the repo's
  own `.claude/settings.json` approves none of its servers, trusted or
  not (up to 3.6.0.47 it did in a trusted folder): Halo skips the two
  keys there, as it skips `autoMemoryDirectory`. Only the JSON value
  `true` of `enableAllProjectMcpServers` approves them all (up to
  3.6.0.47 any value Python reads as true did, `"false"` among them),
  and a name list counts only its string items: a value that is not a
  list names nothing (up to 3.6.0.47 a number there stopped the reading
  of the folder's servers with an error). `-p` in an untrusted folder does
  not auto-approve them. Since 3.6.0.46 the two settings keys approve
  nothing in a folder you have not trusted, so a cloned repo cannot borrow
  a server name you listed. An entry there outranks a server of the same
  name that you added yourself: while it waits for approval, yours does
  not connect in that folder.
  Server names cannot contain `__` (it separates the
  server and tool in `mcp__<server>__<tool>`); such an entry shows as
  invalid. `${VAR}` in an entry expands from the environment minus the
  harness's own provider keys.
  A git worktree of a trusted repo counts for `enabledMcpjsonServers`/
  `enableAllProjectMcpServers` in a settings file only when its record
  sits in that repo's `.git/worktrees` (where `git worktree add` writes
  it) and names the worktree's `.git` file (3.6.0.46). A folder that
  carries such a record itself, or whose `.git` is a link, does not count
  as one, nor does a submodule's folder.
- **Plugins**: `~/.claude/plugins/installed_plugins.json` (both the V1
  single-dict and the real V2 per-scope-array manifest shapes), each
  enabled plugin's own `.mcp.json`/`.claude-plugin/plugin.json` (MCP
  servers) and `hooks/hooks.json` (hooks), with `${CLAUDE_PLUGIN_ROOT}`
  expanded to that plugin's own install directory.
  Since 3.6.0.46 a server of a plugin, of a pack or of `--plugin-dir` that
  is reached by a url (`http`, `sse`, `ws`) expands `${VAR}` in its url and
  headers without the provider keys Halo knows and without any variable
  named in Halo's key file (`~/.config/halo/env`): such a `${VAR}` stays as
  written, and `halo mcp list` prints a note that it is unset. To give such
  a server a token, export it in your shell under a name that is neither a
  provider key nor in that file. Since 3.6.0.48 a plugin's or a pack's
  server that Halo starts as a program (stdio) expands its `command` and
  `args` the same way; up to 3.6.0.47 they expanded from the whole
  environment Halo runs with. Its `env` block still expands from the whole
  environment, so a provider key that block names reaches the program.

## halo's own files

None of these are read by Claude Code; nothing here is ever confused with
the files above.

| Path | Holds |
|---|---|
| `~/.halo/config.json` | this harness's own settings -- see the key table below |
| `~/.config/halo/env` (`HALO_ENV_FILE`/legacy `BRIDGE_ENV_FILE` to override) | `OPENROUTER_API_KEY`/`DATABRICKS_HOST`/`DATABRICKS_TOKEN` etc., `KEY=value` lines, `#` comments, optional `export`; written mode 0600, dir 0700 (POSIX) by `halo init`. The PRE-2.0.0 location, `~/.config/vibes-hacker/env`, was read as a fallback through 2.0.4 (announced in the [2.0.1] CHANGELOG, WARNed by `halo doctor` since [2.0.2]) -- as of 2.0.5 round 3 it is no longer read at all; `halo init` still copies it forward into this file (with an import marker, one time) the first time it writes here, so nothing already configured there is lost, and the legacy file itself is never modified or deleted (other tools on the same box may still read it). |
| `~/.halo/learned-rules.json` | per-endpoint learned facts, keyed `"<provider>:<model>"`: `tools_rejected` (24h TTL), `reasoning_effort_with_tools`, `ignored_params` (the `xp:` gateway's disclosed-ignored-parameters header), `mcp_fix`, and `params` (Halo 2.0.5: `{"<field>": {"action": "drop"\|"clamp", "value", "error", "date"}}`, one entry per request field a live 400/422 proved this endpoint rejects -- 30-day TTL; `halo rules`/`/rules` lists these, `halo rules --forget <endpoint>`/`halo models refresh --forget-rules` clear them; see `docs/COMMANDS.md`) |
| `~/.halo/sessions/<project-slug>/<id>.jsonl` | one append-only session log per session (see `docs/ARCHITECTURE.md`) |
| `~/.halo/sessions/<project-slug>/index.json` | per-session title/first-prompt/turns/cost, for `/resume`'s picker and `-r <text>` |
| `~/.halo/models.json`, `dbx-endpoints.json`, `models-dev.json`, `ant-models.json` | cached model catalogs (`docs/MODELS.md`) |
| `~/.halo/ollama-capabilities.json` | the `ol:` capability probe's durable cache, keyed by model digest (`docs/MODELS.md`'s "Ollama" section) -- the `/api/tags`+`/api/show` catalog itself is cached in memory only, short TTL, never written to disk |
| `~/.halo/stats-cache.json` | telemetry aggregation cache, keyed by (path, size, mtime) |
| `~/.halo/mcp/tools-cache/<server>.json`, `~/.halo/mcp/<server>.log` | a lazy MCP server's cached tool list, and its stderr |
| `~/.halo/mcp-approvals.json` | remembered `.mcp.json` server approvals |
| `~/.halo/mcp/connectors.json` | cached claude.ai connectors (name/url/status/tools) discovered through `claude mcp list` -- see `docs/COMMANDS.md`'s "claude.ai connectors bridge" section |
| `~/.halo/mcp/oauth/<server-name>.json` | `halo mcp login`'s own OAuth tokens for one remote (http/sse) MCP server -- never written to any Claude Code file |
| `~/.halo/trust.json` | this harness's own trust-dialog store |
| `~/.halo/history.jsonl` | this harness's own prompt history (merged with Claude Code's own `~/.claude/history.jsonl` at read time, never written to) |
| `~/.halo/improve/dismissed.json`, `~/.halo/improve/<ts>.json` | `/improve` dismissed-candidate hashes, and saved candidate batches |
| `~/.halo/work-matrix-<date>.json` | `doctor --work --probe-all` reports (endpoint names only, never a host or token) |
| `~/.halo/sessions/<slug>/<id>/shadow/`, `shadow-index.jsonl` | `/rewind`'s git-shadow snapshots |
| `<state_dir>/routes.json` | optional, proxy-era per-box defaults (`aliases`, `default`/`small` model, per-model `profiles`) -- still read by the harness's own default-model resolution chain; see `routes.example.json` |
| `.halo/team.json` (project) or `~/.halo/team.json` | shared Databricks team preset -- see `docs/DATABRICKS.md` |
| `~/.halo/agents/<name>.yaml` (`.halo/agents/<name>.yaml` project) | an agent BIO -- models/tools/context/limits/output/environment/acceptance for one named agent; see [AGENTS.md](AGENTS.md) |
| `~/.halo/teams/<name>.yaml` (`.halo/teams/<name>.yaml` project) | a 3.5 lineup: not read since 3.6.0.0 (maps in `~/.halo/crew/maps/` replace them; [MOVING-from-3.5.md](MOVING-from-3.5.md)) |
| `~/.halo/packs/<id>/` (`.halo/packs/<id>/` project) | an installed PACK, read in place and never written by Halo: `pack.yaml` plus a Claude-plugin layout and its bios (`agents/*.yaml`, listed as `<id>--<name>`) and lineups (`teams/*.yaml`); see [PACKS.md](PACKS.md) |
| `~/.halo/packs/state.json`, `~/.halo/packs/journal.jsonl` | which packs are installed, from where, enabled and granted (0600); every file a pack's install, update or remove wrote or deleted, with its hash -- see [EXTENSION_API.md](EXTENSION_API.md) |
| `~/.halo/packs/.data/<id>/` | a pack's own place to write (`halo_harness.ext.write_private`) |

### `~/.halo/config.json` keys

Read/written with `halo config get/set` (dotted paths supported),
directly by the features that own them, or in Studio's Settings section
(Halo 3.3.3.0, `Alt+6`, `halo settings [group]`): every key below is a row
there, on the page the Studio column names, with its help line, its value
against its default, Reset to default and the exact `halo config set` line.
The rows come from one catalog (`halo_harness/settings_catalog.py`), and
`tests/test_settings_catalog.py` holds the catalog, the config schema and
this table to the same keys, so a new key lands in all three.

3.4.0.0: an enabled pack's own rows (`contributes.settings`) join the catalog on a page of their own,
**Settings -> From packs**, as `packs.settings.<pack>.<key>` (the coach pack's seven: `probe.k`,
`probe.budget_factor`, `library.cite`, `improve.enabled`, `improve.model`, `improve.since_days`,
`improve.max_candidates`; [the coach pack](../halo_harness/templates/packs/coach/README.md)). They show
only while the pack is enabled, so this table does not list them; the core keys `coach.*` and `improve.*`
they replace are ignored (`halo doctor --config` says so once, `halo config set` names the new key):

| Key | Default | Set by | Studio |
|---|---|---|---|
| `model` | unset (built-in default applies) | `halo init`, `halo config set model ...`; the model a new session starts on. Picking it (init, Studio's Setup or Settings, `halo config set model`) or resetting it (Settings' Reset to default) forgets the model `/model` remembered, in every folder, so the pick is what a session starts on; a `/model` made after it is remembered again and outranks it | Settings -> General |
| `team` | unset | not read since 3.6.0.0 (lineups are gone): a session runs on the map in use (`crew.map`, `halo maps use <name>`); a configured `team:` is named once in the old-files line ([MOVING-from-3.5.md](MOVING-from-3.5.md)) | Settings -> General |
| `agents.max_concurrent` | `4` | hand-edited; how many sub-agents may run at the same time | Settings -> Agents and roles |
| `workflows.enabled` | `["media"]` | `halo config set workflows.enabled ...`; the squares a session may hand work to through the `Workflow` tool (Halo 3.3.16.0 R3; 3.6.0.0: config is the one place) ([WORKFLOWS-squares.md](WORKFLOWS-squares.md)) | Settings -> Agents and roles |
| `workflows.when.<square>` | unset (the square's `covers`) | `halo config set workflows.when.<square> ...`; one square's rule for when main hands it work: `{needs: [...], words: [...], mode: auto\|named\|always\|off}` (Halo 3.3.16.3) ([WORKFLOWS-squares.md](WORKFLOWS-squares.md#when)) | Settings -> Agents and roles |
| `agents.max_depth` | `1` | hand-edited; how deep sub-agents may spawn sub-agents of their own (1 to 3) | Settings -> Agents and roles |
| `agents.max_minutes` | `60` | hand-edited or Settings; the minutes one sub-agent may run before Halo stops it at its next step (retried once, then its result says the limit ran out); `0`: no limit (Halo 3.6.0.37, [SUBAGENTS.md](SUBAGENTS.md#when-a-helper-fails-or-runs-too-long)) | Settings -> Agents and roles |
| `roles.enabled` | `true` | `halo init`'s Team step, Studio's Setup (One model for everything sets it `false`); `false` runs one model for everything, no role routing | Settings -> Agents and roles |
| `roles.editor` | unset (the form) | `halo config set roles.editor external` makes `/roles edit` open your `$EDITOR` instead of the form | Settings -> Agents and roles |
| `roles.<role>` | unset (the lineup's, else the built-in role table) | `halo roles point <role> <model>`, `halo config set roles.<role> <model>`; the model one role runs on (a model ref, or `{model, effort}`) -- see [ROLES.md](ROLES.md) | Settings -> Agents and roles |
| `theme` | unset = `instrument` (3.3.15.0 R4): Studio on a dark or a light system, the server's first paint, and the terminal (`instrument-ansi` on a terminal without truecolor); `claude-dark` in the terminal and "follow the system" in Studio before. `auto` follows the system: Studio draws `instrument` on a dark system and `paper` on a light one (the header's and Settings' "Follow the system" write it); a terminal cannot tell, so it draws the default. `halo config get theme` with it unset prints `(unset: instrument)`; `halo config unset theme` goes back to the default | 3.3.12.0: one palette for the terminal and Studio. `/theme`, the wizard's Theme step, `halo config set theme ...`, Studio's header menu and Settings -> Themes all write it. The eleven palettes (halo_harness/themes/palettes.py): `claude-dark`, `claude-light`, `holo`, `instrument` (3.3.15.0, Halo's default since R4), `paper`, `midnight`, `ember`, `forest`, `slate`, `dusk`, `dawn`; each also with a modifier, `-daltonized` (blue and orange for the accents and the status colours, never red against green) or `-ansi` (the 16-colour set of a terminal without truecolor; Studio draws the palette itself). Studio redraws at once; a running terminal follows on `/theme` or its next launch. 3.3.12.0 R2: it may name an enabled pack's palette, `<pack-id>/<id>` (`pack-theme/nightshade`, with the same modifiers; [EXTENSION_API.md](EXTENSION_API.md#themes)): choosing one keeps the value before it, and disabling or removing the pack writes that value back with one line; a pack palette whose pack is not enabled reads like a removed game theme. A game theme left here from before 3.1.5.0 (`doom`, `metroid`, `mario`, `beetlejuice`, `alien`) falls back to the default with one line at startup and in `halo doctor --config` | Settings -> General |
| `tools.show_halo_secrets` | `false` | Halo 3.6.0.0: Halo's own secret files -- the Studio info file (`studio.json`: its token and owner salt), the provider key file, MCP OAuth tokens, the host steward's key, since 3.6.0.47, the live-session list (`run/sessions.json`: on Windows each live session's control token) and, since 3.6.0.48, more of Halo's key files (among them the host's pair records and TLS key, a peer's pair keys, `halo proxy`'s server token, the local model servers' key files and the pool's key) -- still read; since 3.6.0.48 in the text output of every tool that Halo's tool registry runs (up to 3.6.0.47 in that of Read, Grep, Bash, BashOutput and PowerShell only) each of their secret values of 8 characters or more that the output holds as it stands reads `[hidden]`, with one line saying so (a value printed in another form shows; a block that is not text, a hook's output, a file named with `@` in a prompt or given with `--file`, a session's Agent tool result, plan mode's answers and, in an interactive session, the Builder's and AskUserQuestion's are not searched; which values Halo finds in a file, in one it cannot read as JSON too: [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)) (halo_harness/tools/halo_secrets.py); `true` shows them, except to a hand-out's worker | Settings -> General |
| `browser.profile` | `kept` | Halo 3.6.0.6: the profile of the browser the Browser tool drives. `kept`: Halo's own folder `~/.halo/browser/profile`, kept between sessions so a sign-in made once is there next time (never your own browser's profile; one browser uses it at a time, and a session that finds it in use starts clean and says so); `clean`: a throwaway profile per session, removed at its end. See [PROCESSES.md](PROCESSES.md) | Settings -> Browser |
| `browser.window` | `hidden` | Halo 3.6.0.6: `shown` opens the browser Halo drives as a window you can watch and sign in to, from each session's first use of the Browser tool (the tool's `show: true` does the same for one session); `hidden` runs it out of sight. Where there is no display, the browser runs without a window and the tool's first answer says so. The window ends with the session like the hidden one | Settings -> Browser |
| `images` | `"inline"` | `--no-inline-images` overrides per-run | Settings -> General |
| `intro` | `true` | `--no-intro` overrides per-run; set `false` to turn off the launch intro for good | Settings -> General |
| `tips` | `true` | `halo config set tips false` turns the rotating tips in the input line off (`/tips` still lists them) | Settings -> General |
| `permission_mode` | unset (Claude Code's own settings chain, else `default`) | `halo init`'s Permissions step, Studio's Setup, `halo config set permission_mode auto`; one of `auto`, `acceptEdits`, `default`, `plan` -- the mode every new session starts in (`--permission-mode` overrides it per run) | Settings -> General |
| `effort` | unset (the last-used effort, else the settings chain) | `halo config set effort high`; the reasoning effort a session starts with when no `--effort` flag and no last-used effort says otherwise (`low`, `medium`, `high`, `xhigh`, `max`) | Settings -> General |
| `model_memory` | `cwd` | `halo config set model_memory global`; whether `/model`'s last-used model and effort are remembered per folder (`cwd`) or once for every folder (`global`); a default model picked later (`model`) forgets the remembered model, not the effort | Settings -> General |
| `mcpPreload` | unset | hand-edited: a list of wire tool names to preload regardless of the catalog's own `alwaysLoad` rule | Settings -> General |
| `compactionModel` | unset (uses the session model) | hand-edited; its summary calls are billed at its own rates | Settings -> General |
| `studio.hover_cards` | `true` | Halo 3.3.16.1: resting the pointer on a box in Studio's Agents section (3.6.0.0: a box on the Map) for about 350 ms, or focusing it with the keyboard, shows one card of what the box is and does; a click still opens its detail. `false`: no card, the boxes keep their plain tooltips. Studio reads it at once | Settings -> Studio |
| `studio.alerts` | `none` | Halo 3.4.1.0 R4: Settings -> Studio -> Alerts (or `halo config set studio.alerts browser`); when something starts waiting on you (a permission, a question, a plan, a gate: a new row of the attention queue), ONE alert by this channel, naming what waits and on which session: `none` (the default) sends nothing; `browser` is the notification of each Studio page or glance whose browser allowed it -- the browser is asked once, on your click in the Alerts block, never on load -- and a click on it opens the ask ([STUDIO-live.md](STUDIO-live.md#the-alert)). Studio reads it at once | Settings -> Studio |
| `studio.builder.model` | (derived) | Halo 3.6.0.0 R1: the builder box's model in Studio's Agents tab ([STUDIO-builder.md](STUDIO-builder.md)); unset, the strongest reasoning model your model index names, else your main `model` | Settings -> Studio |
| `studio.builder.cap_usd` | `1.0` | Halo 3.6.0.0 R1: what the builder may spend in a day, in dollars, kept by Studio's server; past it a request answers with one line on how to raise it | Settings -> Studio |
| `studio.planner.model` | (none) | Halo 3.6.0.28: the model of [Plan a project](PLANNER.md) (Agents -> 2 · Workflows), picked from your models; unset, nothing is called until you pick one; a local model is free | Settings -> Studio |
| `studio.planner.cap_usd` | `1.0` | Halo 3.6.0.28: what ONE plan of [Plan a project](PLANNER.md) may spend, in dollars, kept per plan; past it one line says so and nothing more is called for that plan (the builder's day cap is apart) | Settings -> Studio |
| `crew.map` | (none) | Halo 3.6.0.0 R3: the map new sessions run on ([CREW-sessions.md](CREW-sessions.md)): Studio's Map tab **New sessions run on this**, `halo maps use <name>`; `--map <name>` runs one session on another; unset, new sessions run on Auto (the default) (also Agents -> 3 · Map, `halo maps use`) | Settings -> General |
| `databricks.gateway.<endpoint>` | unset | `halo init --provider databricks` (from a team.json `gateway_preference`), or hand-edited | Settings -> Providers |
| `databricks.dbu_price_usd` | `0.07` (USD per DBU: Databricks' AWS US East example price, read 2026-10-27; every cost Halo shows is in dollars) | team.json, `halo config set databricks.dbu_price_usd 0.0x`, or hand-edited | Settings -> Providers |
| `databricks.prices.<endpoint>` | unset (Databricks' published pay-per-token rate times `databricks.dbu_price_usd`, else unpriced and the total carries a `+`) | hand-edited: `{"in": 3.0, "out": 15.0}` USD per 1M tokens (`cache_read` / `cache_write` optional) | Settings -> Providers |
| `databricks.catalog_max_age_hours` | `24` | hand-edited | Settings -> Providers |
| `connectors.bridge` | `true` | `halo config set connectors.bridge false` disables claude.ai connector discovery and every `connector__<slug>` tool outright | Settings -> Connectors |
| `connectors.<slug>.enabled` | `true` | hand-edited; `false` removes just that one connector's tool | Settings -> Connectors |
| `connectors.<slug>.alwaysLoad` | `false` | hand-edited; preloads that connector's tool instead of leaving it to ToolSearch | Settings -> Connectors |
| `connectors.<slug>.max_turns` | `4` | hand-edited; forwarded as the bridge's own `claude -p --max-turns` | Settings -> Connectors |
| `connectors.discover_on_start` | `false` | `halo config set connectors.discover_on_start true`; print mode (`-p`) normally never blocks a run on a cold-cache connector discovery -- this opts every run in (the TUI always discovers in the background regardless; `--tools` naming a `connector__<slug>` tool, or a `ToolSearch` call mentioning "connector", also triggers it for just that run) | Settings -> Connectors |
| `providers.<name>.enabled` | unset (a provider whose credentials are found is on) | `halo providers enable/disable`, `halo init`, Studio's Setup; an explicit `true` or `false` always wins over detection | Settings -> Providers |
| `quit_on_double_ctrl_c` | `true` | `halo config set quit_on_double_ctrl_c false` turns off the "Quit Halo?" card the second Ctrl+C (within 3 s) opens -- every Ctrl+C press then just copies (`/exit`/`Ctrl+D`/`Ctrl+Q` still leave) | Settings -> General |
| `clipboard.crlf` | `false` | hand-edited; `true` makes a copy use `\r\n` line endings instead of `\n` | Settings -> General |
| `knowledge.write` | `true` | Halo 3.1.8.0 R4: the Orchestra judge and gate, the coach pack's Apply and the supervisor's answered decisions write findings and decisions to `~/.halo/knowledge/`; `false` turns every one of those writers off (the entries already there stay; `halo knowledge add` and the agents' `knowledge_add` still write); see [KNOWLEDGE.md](KNOWLEDGE.md) | Settings -> Knowledge and recall |
| `knowledge.gate_keep` | `50` | Halo 3.3.16.2: how many passed-gate records (a gate's "<unit> passes `<test>` at <sha>" finding) each project keeps, the newest; when the gate writes a new one the older ones past this number are forgotten. `0` keeps none; `halo knowledge prune --kind gate --older-than 7d` removes more by age; see [KNOWLEDGE.md](KNOWLEDGE.md) | Settings -> Knowledge and recall |
| `knowledge.brief` | `true` | Halo 3.1.8.0 R4: an Orchestra worker's brief carries up to three findings and decisions recall ranks for its job (only with embeddings configured and the store holding one), ending with the line that asks it to cite the id of any it reuses; `false` leaves the block out | Settings -> Knowledge and recall |
| `recall.sources` | `[]` | Halo 3.1.8.0 R4: folders of your own Markdown notes recall reads in place (an Obsidian vault is one): `halo config set recall.sources '["~/vault"]'` (one folder as a string works too; `~` is your home); every `.md` file under them is indexed as kind `note` and never written, `.obsidian/` and every other dot-folder skipped; `halo recall sources` lists them with their note counts; see [RECALL.md](RECALL.md#your-own-notes) | Settings -> Knowledge and recall |
| `models.roster` | `true` | Halo 3.1.9.0: the main session reads the model roster -- what each model in the catalog is good at, the strongest and the cheapest per kind, at most 40 lines -- as a user-role snapshot at its start, after `/clear` and after a compaction, and the Agent tool's description says so; `false` appends nothing (the system prompt never carries it either way). `HALO_MODELS_ROSTER=0`/`1` overrides it for one run. See [MODELS-references.md](MODELS-references.md#the-roster) | Settings -> Models |
| `models.learn` | `true` | Halo 3.1.9.0 R3: the `auto` pick weighs what was measured for the task's kind (a weight of 0.5 + 0.5 x the first-time success rate on each candidate's score) and the roster drops a model that keeps failing a kind, naming it with its numbers; `halo config set models.learn false` turns both off (the pick of 3.1.9.0 R2). It may also be an object holding the knobs below (`enabled: false` turns it off then); setting a knob while it is `false` makes it an object, which is on again. See [ROLES.md](ROLES.md#auto) | Settings -> Models |
| `models.learn.min_tasks` | `3` | Halo 3.1.9.0 R3: how many checked tasks of a kind a model needs before its rate weighs the pick or drops it | Settings -> Models |
| `models.learn.window_days` | `30` | Halo 3.1.9.0 R3: only outcome rows of the last N days count; `0` counts every row | Settings -> Models |
| `models.learn.drop_below` | `0.34` | Halo 3.1.9.0 R3: a model whose rate for a kind is below this (over `min_tasks` or more tasks) is dropped for the kind in the roster, `halo models --measured` / `analyze` and Studio's picker; `0` drops nothing | Settings -> Models |
| `models.think.<ref>` | unset | `/effort on`, `/effort off` or `/effort default` on a thinking local model (Halo 3.3.5.0 R0), or hand-edited as the `models.think` mapping (a ref holds dots of its own, so `halo config set` takes the whole mapping) | Settings -> Models |
| `prompt.lean` | `auto` | Halo 3.3.5.0 R4: `halo config set prompt.lean on`; the lean profile, what Halo sends a small model: the memory's topic index as one pointer line per topic file (its name and one sentence, the `prompt.topics_max` newest, then "N more: `/memory topics`"), MEMORY.md held to `prompt.memory_max_tokens`, the tool catalog capped by the window (under 16,384 the core tools, up to 32,768 the built-in set, under 65,536 sixty-four; the steward profile's `tools_max` wins; a model whose card says no tools gets none) with one line naming how many were not offered; `auto` is a local model (`ol:`, `hf:local`, `hf:mlx`) or a window under 64k, `off` sends everything as before (a cloud model's full prompt sends Agent once, copies no tool list and sends no MCP resource tools without a tool server: [MODELS-prompt-diet.md](MODELS-prompt-diet.md#sent-once-on-a-cloud-model-36031)). A cloud session with a large window is never changed. See [MODELS-prompt-budget.md](MODELS-prompt-budget.md#what-halo-sends-a-local-model) | Settings -> Models |
| `prompt.topics_max` | `12` | Halo 3.3.5.0 R4: under the lean profile, how many topic files the memory block names (the most recently touched) | Settings -> Models |
| `prompt.memory_max_tokens` | `4000` | Halo 3.3.5.0 R4: under the lean profile, MEMORY.md is held to this many tokens: its headings and the newest entries (the file's last lines) that fit, then one line saying how many older lines were not sent | Settings -> Models |
| `prompt.preflight` | `ask` | Halo 3.3.5.0 R4: a local request larger than the largest window its call can get (Ollama would cut it to half the window): `ask` shows one line and three choices (compact, a bigger-window model on the host, send anyway; compact on Enter in the TUI, three buttons in Studio's Live composer) and means `compact` where nobody can answer (`-p`, a sub-agent); `compact` compacts first; `send` sends it, ordered so the tail Ollama keeps holds the task | Settings -> Models |
| `prompt.shell` | `auto` | Halo 3.3.16.1: under the lean profile on Windows, the one shell tool offered (`auto`: Bash when Git Bash is found, else PowerShell; `bash`; `powershell`); the other stays callable by name and through ToolSearch. See [MODELS-prompt-diet.md](MODELS-prompt-diet.md#what-changed) | Settings -> Models |
| `worktree.remove_on_exit` | `false` | `halo config set worktree.remove_on_exit true`; a `-w/--worktree` session removes its OWN worktree (fires `WorktreeRemoved`) when it ends instead of leaving it on disk | Settings -> Worktree |
| `steer.restart_when_silent` | `true` | a steer typed while a model call has sent nothing yet aborts that call and resends it with the steer (`false`: the steer waits for the stream's next chunk); see [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Settings -> Steer and turn |
| `steer.silent_restart_s` | `60` | Halo 3.2.2.0 R4: a model call with no first token after this many seconds is aborted and resent once with the same messages (the transcript says `↳ no data for 60 s, resending the call`); the second try waits the provider's read timeout. `0` turns it off; a stream that has started is never cut. See [HANDBOOK.md](HANDBOOK.md#how-a-turn-ends) | Settings -> Steer and turn |
| `turn.nudge_promises` | `true` | Halo 3.2.2.0 R4: a reply that ends promising work ("Now I'll ...", "Let me ...") and calls no tool gets one notice, "You ended your turn while saying you would do more. Continue.", and one more model call (`↳ nudged: the reply promised work and stopped`); once per turn, never when the reply asks you something; `false` turns it off | Settings -> Steer and turn |
| `turn.format_after_edit` | unset | Halo 3.6.0.37: `halo config set turn.format_after_edit "<command>"`; a command Halo runs without a shell (on Windows a `.cmd` or `.bat` program gets each argument quoted for cmd.exe), in the session's folder, after each Edit, Write, MultiEdit or NotebookEdit that succeeded (a helper's too), with the edited file's path added last; at most 60 s; it never blocks the edit; when the file changed, the edit's result gets one line for the model ("Halo ran the format command on <path>; the file changed. Read it again before you edit it."); a failure, a time-out or a command that cannot start is one line to you; unset or empty: off; read at a session's start | Settings -> Steer and turn |
| `turn.tests_before_stop` | unset | Halo 3.6.0.37: `halo config set turn.tests_before_stop "<command>"`; a command Halo runs without a shell (on Windows a `.cmd` or `.bat` program gets each argument quoted for cmd.exe), in the session's folder, when the main agent wants to end its turn ("tests before a stop: running `<command>`" first); exit 0 says nothing; another exit code goes back to the model with the output's last lines (at most 1800 characters) at most 2 times in one turn (a pass starts the count again), and the next failure ends the turn with "tests before a stop: `<command>` exited <n>, still failing after 2 tries"; a time-out (600 s) or a command that cannot start is "tests before a stop: not checked (...)" and the turn ends; a helper's stop never runs it; unset or empty: off; read at a session's start | Settings -> Steer and turn |
| `turn.ready_hooks_folder` | unset | Halo 3.6.0.37: a folder (an absolute path, `~` allowed); the two commands above are added only to a session started in it or below it (compared as the system compares paths: without case on Windows); unset or empty: every session; read at a session's start | Settings -> Steer and turn |
| `background.when_done` | `continue` | Halo 3.4.1.3: a background sub-agent or Bash job that finishes while the session is idle. `continue`: one transcript line, the status bar and Studio's Attention row at once, then the main agent takes a turn by itself to read the results and report or carry on (finishes within 3 s are one turn; never while the input box holds text); `tell`: the line, the bar and the row only, your next message reads it; `wait`: nothing until your next message (the behaviour before). [SUBAGENTS.md](SUBAGENTS.md#when-background-work-finishes-while-the-session-is-idle-halo-3413) | Settings -> Steer and turn |
| `background.self_turns` | `3` | Halo 3.4.1.3: how many turns finished background work may start in a row with no message from you; past it, or at the session's spend cap, one line says so and Halo waits for your next message (`0`: never by itself) | Settings -> Steer and turn |
| `control.enabled` | `true` | Halo 3.0.5.0: every session (the TUI, `halo -p` and `--bg`, Orchestra workers) opens a local control socket and lists itself in `~/.halo/run/sessions.json`, so Studio, `halo remote` and a transport's bridge can see and drive it (see [REMOTE.md](REMOTE.md)); `halo config set control.enabled false` turns that off for sessions started afterwards; `/remote` shows whether this session's socket is on | Settings -> Remote |
| `harness.name` | `user@host` | this harness's name in the registry (`harness.name`) and the `by` on every command Studio and `halo remote` send | Settings -> Remote |
| `control.private` | `false` | every session starts private (as with `halo --private`): no control socket, no registry entry; `/private off` lists one again | Settings -> Remote |
| `host.allow_control` | `ask` | 3.3.7.0 R2: on a machine that runs `halo host`, it caps every peer's grant there (`none` = view only, strictly a monitor; `ask` = each `control` / `manage` request is queued for the owner, `host.ask_ttl_s`; `all` = the grants as given) | Settings -> Local |
| `caps.per_harness_usd_per_day` | unset | Halo 3.0.5.0 R4: when this harness's sessions started today have spent this many dollars, Studio pauses its live sessions (the `pause` command with reason `cap`: every agent holds at its next tool boundary) and raises a `cap` row in Studio's Attention queue; answering it resumes them for the rest of the day. `0` or unset: no cap. Studio's Costs panel sets it (`POST /api/live/caps`) (see [STUDIO-live-panels.md](STUDIO-live-panels.md#how-this-works-costs-and-caps)) | Settings -> Remote |
| `caps.per_project_usd_per_day` | unset | the same for every session on one repo (by its repo name) | Settings -> Remote |
| `attention.signal` | `true` | while a transport listens (the signal pack's bridge) and `remote.enabled` is on, each new row of the Attention queue (a permission, question, plan or approval card, a waiting agent, a cap, a conflict) is an `asks` note every transport may carry, prefixed with the harness name (3.3.13.0 R3, [REMOTE.md](REMOTE.md#transports)); `false` keeps the queue in Studio only | Settings -> Remote |
| `ollama.share` | `auto` | Halo 3.3.4.0 R2 (`fleet.ollama.share` before 3.5.0.0, still read): what of this machine's Ollama ledger a host it joined receives (one signed request every 30 s or 50 lines), stored in that host's own ledger with `from` set to this harness's name: `auto`, the calls to a host this machine does not serve itself (a host url that is not a loopback name or one of this machine's own addresses); `all`, every line (`true` is read the same); `off`, none (`false` too: the lines recorded while it is off are never sent later) (see [MODELS-ollama-steward.md](MODELS-ollama-steward.md)) | Settings -> Ollama |
| `remote.enabled` | `true` | every transport's switch (Halo 3.3.13.0 R3; until then the Signal bridge's, default `false`): a pack's bridge -- the signal pack's -- answers and the core's notes go out only while it is on ([REMOTE.md](REMOTE.md#transports)). The Signal bridge's own keys `remote.signal.enabled`, `remote.rate_per_minute`, `remote.verbosity`, `remote.stale_window_s` and `remote.pair_code_ttl_s` are the signal pack's settings now (`packs.settings.signal.on`, `.rate_per_minute`, `.verbosity`, `.stale_window_s`, `.pair_ttl_s`): `halo config get` or `set` of an old key says its new home in one line | Settings -> Remote |
| `supervise.tick_s` | `5` | Halo 3.1.8.0: seconds between two ticks of the supervisor (`halo supervise`, [SUPERVISE.md](SUPERVISE.md)) | Settings -> Supervise |
| `supervise.max_running` | `1` | how many goals the supervisor runs at once | Settings -> Supervise |
| `supervise.replan` | `none` | what the supervisor does with a run that drifts (3.1.8.0 R2, [SUPERVISE.md](SUPERVISE.md#replanning)): `none` stops only; `auto` asks the lead for a new plan for the lanes left and applies it; `review` parks it as a `goal plan` row (a goal with `plan: review` always reviews); `halo goal add --replan` sets it for one goal | Settings -> Supervise |
| `supervise.replan_forecast` | `1.25` | forecast drift: the live spend plus the lanes left at their forecast pass the goal's (or the queue's) cap times this | Settings -> Supervise |
| `supervise.replan_returns` | `2` | returns drift: a lane sent back this many times (by the gate or a failed merge) | Settings -> Supervise |
| `supervise.replan_block_s` | `600` | blocked drift: seconds a lane waited on a hand-off or a refused claim | Settings -> Supervise |
| `supervise.replan_stall_s` | `900` | stalled drift: seconds a writing lane logged no event | Settings -> Supervise |
| `supervise.replan_cooldown_s` | `300` | seconds after a goal's last replan before it may replan again | Settings -> Supervise |
| `supervise.replan_max` | `2` | replans per goal; past it a drift is left to the stops (`goal budget`, `goal gate`) | Settings -> Supervise |
| `supervise.asks` | `park` | a supervised `job` goal's permission card or question: `park` waits in Attention (at most `tick_s * 720`), `deny` denies it at once as any `halo -p` run | Settings -> Supervise |
| `supervise.budget_usd` | unset | the whole queue's spend cap -- every goal's spend together; a lane that would pass it does not start and the goal parks ([SUPERVISE.md](SUPERVISE.md#budgets-are-stops)) | Settings -> Supervise |
| `supervise.retries` | `1` | how many times a goal whose run stopped on a crash or a failed worker is retried from its checkpoint before it parks with `why: retries` | Settings -> Supervise |
| `supervise.max_minutes` | `0` | a goal's time limit (`0` = none); past it the run gets `request_stop` and the goal parks with `why: time` | Settings -> Supervise |
| `update.check` | `true` | `halo config set update.check false` turns off `halo update`/`/update`'s own check entirely (never shells out, never touches the network) | Settings -> Update |
| `update.notify` | `true` | `halo config set update.notify false` turns off just the once-a-day "update available" startup note (the check itself, and `/update`'s own dialog, still work) | Settings -> Update |
| `update.channel` | unset (derived from the install: `stable` when pinned to a `v*` tag, else `main`) | `halo update --channel stable\|main` | Settings -> Update |
| `ollama.hosts` | unset (synthesizes one default host from `OLLAMA_HOST`/`127.0.0.1:11434`) | hand-edited, or `halo init`'s Ollama tab; a list of `{name, url, default, keep_alive, max_ctx, num_parallel_hint, api_key_env, kv_cache_type, ssh, offline_ok, dialect, hand_out}` -- `ol:<model>@<hostname>` selects an entry by `name`; `hand_out: true` (3.6.0.32 C2, set by hand, off when absent) lets an entry WITH a key serve a hand-out, only while every address its name resolves to is loopback, private or link-local when the job starts (3.6.0.48: a Teredo address, `2001::/32`, does not count, and in a hand-out's worker each connection to it goes direct and must land on such an address; `offline_ok` does not count; [GUEST.md](GUEST.md) "Which models"); `hand_out: false` (3.6.0.38, set by hand, JSON `false` only) keeps any entry, with a key or without, out of hand-outs while your sessions, the Steward and `/local` keep using it; a saved key lives in the shared env file under the name `api_key_env` points at (never plaintext here -- an older `api_key` value still works: the next time Halo reads `ollama.hosts` an entry with no `api_key_env` has it moved to the env file and its variable's name put in `api_key_env`; it is dropped when the variable `api_key_env` already names holds the same key, and left where it is when that variable is unset or holds another key (where that variable is set, its value is the key sent); a value written like a variable name (`UPPER_SNAKE`) is not moved; see the list below the table); `offline_ok: true` marks a host that is not otherwise recognized as local (see `network.offline` below) explicitly local anyway; `"dialect": "openai"` marks the entry an OpenAI-dialect host (a gateway in front of Ollama serving only `/v1/chat/completions` + `/v1/models` -- the `ol:` route then rides the openai-chat machinery with the entry's own `url` + `api_key`, and enumeration reads `/v1/models`; an unrecognized value falls back to native with a `halo doctor` WARN), see `docs/LOCAL-MODELS.md`'s "OpenAI-dialect hosts" section; see `docs/MODELS.md`'s "Ollama" section | Settings -> Ollama |
| `ollama.tools_max` | unset (derived from the effective `num_ctx`'s context class -- under 16k: 16, 16k-32k: 32, 32k-64k: 64, 64k+: 128) | `halo config set ollama.tools_max 64`; overrides the `ol:` ProviderProfile's tool-catalog cap outright, still never below however many built-in tools this platform ships -- see `docs/MODELS.md`'s "Ollama" section | Settings -> Ollama |
| `ollama.auto_calibrate` | `true` | no effect since 3.6.0.0: no turn measures a model on its own any more (a turn learns from its own answer; `halo local measure` or Studio's Measure runs the ladder of loads when you ask) -- see `docs/LOCAL-MODELS.md` | Settings -> Ollama |
| `ollama.ledger` | `true` | Halo 3.3.4.0 R2: `halo config set ollama.ledger false`; every call to a local model server (an `ol:` host that is not Ollama's own cloud, an `hf:local` / `hf:mlx` server) appends one JSON line to `~/.halo/ollama/traffic.jsonl` (rotated to `traffic.1.jsonl` at 20 MB): the host, the model, the window sent and its source, the estimate, the counts, `done_reason`, the durations and the eval rate, trimmed, the status or error, the retry, the session and turn; `false` writes none. `halo ollama traffic` prints the rollups (see [MODELS-ollama-steward.md](MODELS-ollama-steward.md)) | Settings -> Ollama |
| `ollama.profiles` | unset (no profile: the window follows the estimate, the reply room and keep_alive the defaults) | Halo 3.3.4.0 R3: written by the steward (`halo ollama steward run` / `apply <id>`, reverted by `undo`), or by hand; a map of `"<host>\|<model>"` (the host's name on this machine; 3.3.7.0 R3: or `"<host>\|<model>\|<role>"`, a lane's own, read first and field by field over the two-part key, written by `halo ollama profile set ... --role <r>` or `halo local place --apply`) to `{num_ctx, num_predict, keep_alive, tools_max, host_for, compact_at, note, by, at}`, read before every call to that model: `num_ctx` is the window sent (it wins over the memory estimate, never over the learned cap in `~/.halo/ollama-fit.json` or the host's `max_ctx`), `num_predict` the least room the reply keeps (the prompt compacts first), `keep_alive` and `tools_max` over the host's, `host_for` asks the model on that host instead, `compact_at` (0.3-0.95, default 0.8) compacts before a call whose prompt passes that share of the window; a hub hands its profiles to its members with `by: "hub"`, never over a member's own `by: "user"` entry (see [MODELS-ollama-steward.md](MODELS-ollama-steward.md)) | Settings -> Ollama |
| `ollama.steward.apply` | `auto` | Halo 3.3.4.0 R3: what `halo ollama steward run` does with a finding's profile change: `auto` applies it and says one line (and a session's next call to that model shows the profile's note), `review` writes it down as a proposal for `halo ollama steward apply <id>`, `off` only reports the findings; every change is one line in `~/.halo/ollama/steward.jsonl`, at most one per host and model per ten minutes, never above a measured cap, and rolled back on its own when the next 10 calls go worse; server-side changes are only ever shown | Settings -> Ollama |
| `ollama.steward.slow_tok_s` | unset (by model size: up to 8B 15, 16B 10, 40B 6, larger 3 tokens per second) | Halo 3.3.4.0 R3: `halo config set ollama.steward.slow_tok_s 5`; the eval rate (p50) under which the steward calls a host a slow box for a model, one number for every size | Settings -> Ollama |
| `ollama.steward.model` | unset (the configured `compactionModel` when it is a local model, else (3.3.7.0 R5) the best steward candidate -- tool calls verified, fits beside the main model, `halo ollama steward candidates` -- else the smallest local model this machine lists by its size on disk, else none: the job runs the rules only and `halo ollama steward status` says "no steward model: set ollama.steward.model") | Halo 3.3.4.0 R4: `halo config set ollama.steward.model ol:qwen3.5:9b`; the model that writes the steward's plain-language note (at most 6 lines: what went wrong, the chain that led to it, what changed or what to run) and may propose a profile change, checked by the measured cap and the card's fit before it lands; a cloud model is used only when this names one; 3.3.4.0 R5: `none` turns the notes off on purpose (the rules still run; Settings -> Ollama's picker writes it); each note says its cost ("local, free", or the tokens and the dollars) (see [MODELS-ollama-steward.md](MODELS-ollama-steward.md)) | Settings -> Ollama |
| `ollama.steward.job` | `false` | Halo 3.3.4.0 R4; 3.6.0.0 R13: OFF unless you turn it on (`halo config set ollama.steward.job true`, or the switch in Settings -> Ollama; either applies at once, no restart). On, one steward job per state dir runs in the background of Studio and `halo host`: the server-log tail (every 2 s), the `/api/ps` poll, the resources sampler (every second), the rules (every 5 minutes while calls flow), the profile changes per `ollama.steward.apply` and the model's notes -- it can keep a CPU core busy on a laptop. 3.6.0.38: on, a hand-out that ends with a cut prompt, a reply that hit its budget or a CPU spill in its own turn calls also gets one line in its result (`halo_job_result`'s `server.steward_note`, [GUEST.md](GUEST.md)): Halo's rules on that job's calls alone, and the Steward model's line when it may be asked. Off, nothing of it runs and its readers say "the steward is off"; `halo ollama steward --watch` still runs it by hand | Settings -> Ollama |
| `ollama.steward.every_s` | `300` | Halo 3.3.4.0 R4: `halo config set ollama.steward.every_s 120`; how often the job runs the steward while calls flow (a ledger line in the last 15 minutes); a server event that passed its quiet period runs it at once | Settings -> Ollama |
| `ollama.steward.watch` | `false` | Halo 3.4.0.1: `halo config set ollama.steward.watch true`; the steward's job started with Studio may call its model on its own (a note when something is new) and probe a new model (the battery loads it); `false` (the default): opening Studio loads and calls no model, the job reads the logs and runs the rules, the steward explains when asked (its chat, `halo ollama explain`); `halo ollama steward --watch` always watches; 3.6.0.38: with `ollama.steward.job` on, a finished hand-out's line may ask the Steward's model, `true` or `false` here: only a local Ollama model, and, when its host and the hand-out's are one machine by their addresses, only when it is loaded there now (a second address of one machine is not recognised: [GUEST.md](GUEST.md)) | Settings -> Ollama |
| `ollama.steward.probe_new` | `true` | Halo 3.3.6.0 R1: `halo config set ollama.steward.probe_new false`; the steward's job runs the capability battery (`halo models probe`: about 9 requests, 1-3 minutes, it loads the model) on a model of the host this machine serves that has no profile for its digest and the server's Ollama version (a newly pulled or newly seen model, a changed digest, an Ollama upgrade), one at a time, only while the card is idle (no call in the ledger for 3 minutes: never while a session's call is in flight); `false` probes only when you ask (see [MODELS-ollama-steward.md](MODELS-ollama-steward.md)) | Settings -> Ollama |
| `ollama.steward.note_every_s` | `600` | Halo 3.3.4.0 R4: `halo config set ollama.steward.note_every_s 1800`; the steward's model writes at most one note per this many seconds, and only when a run found something the last note did not name, made a change, or saw a server alert | Settings -> Ollama |
| `ollama.steward.chat_tokens` | `6000` | Halo 3.3.7.0 R5: `halo config set ollama.steward.chat_tokens 12000`; the most context the steward's chat (Local -> Steward, `halo ollama steward chat`) sends its model -- the findings, the reservations, the adviser, the cards, the calls, the events, in that order; when it is short the events, then the calls, then the cards are left out and the answer says which (see [MODELS-ollama-steward-chat.md](MODELS-ollama-steward-chat.md)) | Settings -> Ollama |
| `ollama.tuner.model` | unset | Halo 3.6.0.25: the tuner model (any model reference Halo can call, picked in Settings -> Ollama with the model picker). Unset, no tuner and no request is ever made. Set, a model's card in Local -> Models -> Find the best window offers "Tune with <model>": it is sent the model's header facts, the server's version and settings, the sweep's table and the card's size (never a file path, a host name, an address or a user name), the cost is said first, it may ask Halo to measure one more window (the sweep's load cap) and it writes a diagnosis, server advice (an allow-list; never run) and a guide, each shown as written by it and removable | Settings -> Ollama |
| `ollama.hosts[].kv_cache_type` | unset (`f16`, the conservative default -- never under-estimates memory) | per-host-entry field in `ollama.hosts` (not its own top-level key); `"q8_0"`/`"q4_0"` when that host's own `OLLAMA_KV_CACHE_TYPE` server flag is set to match -- a HINT Halo cannot read back on its own, see `docs/MODELS.md`'s "KV cache type per host" | Settings -> Ollama |
| `ollama.hosts[].ssh` | unset (no ssh GPU read; the fit estimate relies on calibration/`/api/ps` alone) | per-host-entry field, e.g. `"ssh": "user@host"` -- an OPTIONAL read-only GPU probe over ssh for a REMOTE host, never required, never prompted for; see `docs/MODELS.md`'s "Optional ssh GPU read" section | Settings -> Ollama |
| `ollama.discover.ports` | `[11434]` | `halo config set ollama.discover.ports '[11434, 11435]'`; the ports `halo ollama discover` and the wizard's **Find Ollama servers** / **Scan this network** ask on every candidate address (Halo 3.2.3.0) -- add the port of a second daemon here; see `docs/MODELS-ollama.md`'s "Discovery" | Settings -> Ollama |
| `ollama.discover.subnets` | `[]` (the /24 of this machine's LAN address only) | `halo config set ollama.discover.subnets '["192.0.2.0/24"]'`; extra IPv4 CIDRs the network scan (`halo ollama discover --lan`) sweeps besides this machine's own /24 -- one wider than a /24 is skipped with one line | Settings -> Ollama |
| `huggingface.endpoints` | unset (no dedicated endpoints configured) | hand-edited; a list of `{name, url, token_env, default}` -- `hf:endpoint/<name>` selects an entry by `name`; each entry's own `url`/token are used as-is, never the router's `HF_TOKEN`/base URL; a saved token lives in the shared env file under the name `token_env` points at (an older `token` value still works and is migrated the next time the entry is saved); see `docs/MODELS.md`'s "Hugging Face" section | Settings -> Providers |
| `huggingface.bill_to` | unset (no header sent) | `halo config set huggingface.bill_to my-org`; a Team/Enterprise org name sent as `X-HF-Bill-To` on every ROUTER (`hf:<org>/<model>`) request only -- never on an `hf:endpoint/<name>` call | Settings -> Providers |
| `huggingface.local_servers` | unset (relies on auto-detection alone) | hand-edited, or `halo init`'s Hugging Face tab; a list of `{name, url, api_key_env, default, offline_ok, log, runtime}` -- `hf:local/<model>@<name>` selects an entry by `name`; `log` (3.3.8.0 R2): the path of that server's log the steward reads (llama-server's `--log-file`; a server Halo started and LM Studio need none), `runtime`: `llama-server`, `lmstudio` or `mlx` when the probe cannot tell ([MODELS-steward-servers.md](MODELS-steward-servers.md)); `max_ctx` (3.3.8.0 R3): the window every request to it is clamped to; the running pool writes the entry named `pool` itself (`url` on this machine's LAN address, `max_ctx` the fit's window, `api_key_env` `HALO_SECRET_POOL_API_KEY`, `log`, `runtime`, `members`, `model`, `cache`, `pool: true`) and removes it when it stops ([POOL.md](POOL.md#the-launch)); 3.3.8.0 R4: llama-server reads that key from `~/.halo/pool/api-key` (`--api-key-file`, a private file removed at stop), never from its command line; no new config key this round; `hf:local/<model>` (bare) prefers this list's default entry, else the first AUTO-detected local server; a saved key lives in the shared env file under the name `api_key_env` points at (an older `api_key` value still works and is migrated the next time the entry is saved); `offline_ok: true` marks a server not otherwise recognized as local (see `network.offline` below) explicitly local anyway; see `docs/MODELS.md`'s "Hugging Face" section | Settings -> Providers |
| `huggingface.local_probe_ports` | unset (`8080, 8000, 1234, 1919` -- see `docs/MODELS.md`; the last is a local engine's default port, [MODELS-engines.md](MODELS-engines.md)) | hand-edited; a list of ints overriding which ports the `hf:local/*` auto-detect sweep probes (loopback only); `HF_LOCAL_PROBE_PORTS` (env) wins over this when both are set | Settings -> Providers |
| `huggingface.llama_server_bin` | unset (`llama-server` on `PATH`, else a build `halo local serve` fetched into `~/.halo/runtimes/`) | `halo config set huggingface.llama_server_bin /opt/llama.cpp/build/bin/llama-server`, or hand-edited as a list (the program and its first arguments); the binary Local -> Hugging Face's Serve and `halo local serve` start (3.3.5.0 R5). The servers Halo starts are rows of `~/.halo/run/local-servers.json` (the registry the `hf:local/<model>` resolver reads), their logs `~/.halo/local/servers/<id>.log` -- see `docs/LOCAL-MODELS.md`'s "Managed local servers" | Settings -> Providers |
| `huggingface.engine_bins` | unset (each engine's own program on PATH) | Halo 3.3.13.0: hand-edited as a map of an engine id of [MODELS-engines.md](MODELS-engines.md) to its program (a path, or the program and its first arguments) that `halo local serve --runtime <id>` starts; the old `huggingface.freetoken_bin`, `huggingface.strata_bin` and `huggingface.tensorfold_bin` words are still read, and `halo doctor --local` names the new one | Settings -> Providers |
| `huggingface.engine_args` | unset (only Halo's own words) | Halo 3.6.0.51: hand-edited as a map of an engine id of [MODELS-engines.md](MODELS-engines.md) to a list of words, for example `{"horizonkv": ["--l4-frac", "1.0"]}`; `halo local serve --runtime <id>` adds them to the end of that engine's start line, after Halo's own words. They are the engine's own options that Halo does not set; Halo does not read them, and the whole line shows in the command it prints and in the first line of the server's log (`--- halo starts: ...`). A value that is not a list of strings starts nothing and says so | Settings -> Providers |
| `huggingface.voice_server_cmd` | unset (Halo's own, `python -m halo_harness.voice.server`) | Halo 3.3.9.0 R1: hand-edited as a list (the program and its first arguments); the speech server `halo local serve --stt` / `--tts` starts -- the tests point it at `tests/helpers/fake_voice_server.py` (see [VOICE.md](VOICE.md)) | Settings -> Providers |
| `huggingface.lmstudio_models_dir` | unset (`~/.lmstudio/models`, LM Studio's own documented default) | `halo config set huggingface.lmstudio_models_dir /path/to/models`; only needed when LM Studio's own in-app "Model Storage" setting moved the folder -- see `docs/MODELS.md`'s "LM Studio's own model folder" | Settings -> Providers |
| `huggingface.model_dirs` | unset (nothing scanned) | `/local add <path>`/`/local forget <path>` (persisted immediately), `halo init`'s "Local models" step, or hand-edited; a list of folder paths Halo scans recursively for `.gguf` files and safetensors/MLX model folders -- see `docs/MODELS.md`'s "Finding and using file-backed models" | Settings -> Providers |
| `huggingface.preferred_runtime` | unset (Halo picks the only valid runtime per file format: `llama-server` for `.gguf`, `mlx_lm` for safetensors/MLX on Apple Silicon) | `halo init`'s "Local models" step; `"llama-server"` or `"mlx_lm"` -- a `halo local serve --runtime` flag always wins over this; stored for a future round where the same file could genuinely be served more than one way | Settings -> Providers |
| `network.offline` | `false` | `halo config set network.offline true`; only local hosts are called -- every request to a remote host fails at once (see its own section below, and `offline_ok` on `ollama.hosts`) | Settings -> Network and routing |
| `routing.escalation` | unset (no escalation) | hand-edited; `{to: <cloud model ref>, when: [<triggers>], ask: true}` hands a local session's turn to a cloud model -- see its own section below | Settings -> Network and routing |
| `local.servers` | unset | hand-edited; named OpenAI-compatible local servers, `{<name>: {base_url, model}}`, a local route calls | Settings -> Local |
| `guest.hand_out` | `off` | Halo 3.6.0.26 H: `halo config set guest.hand_out local`; Halo's MCP server (Claude Code's plugin, `halo guest install`, or `halo mcp serve` for MCP clients; Claude Code through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, a script was the client in other real runs, other clients are tested on stand-ins only) offers the client five tools that hand one bounded task to an agent Halo runs on your own local model (an `ol:` host at a local address, with no key or with one you marked `hand_out: true`: Ollama hosts only); read when the session starts; any value but `off` or `local` reads as off (see [GUEST.md](GUEST.md)) | Settings -> Local |
| `local.ladder` | `["repair", "smaller-ask", "other-local", "bigger-local", "cloud", "ask"]` | Halo 3.3.6.0 R4: `halo config set local.ladder '["repair", "smaller-ask", "ask"]'`; the degradation ladder a failed local call (an empty reply, a reply with no tool call from a model that cannot call tools, the prompt cut twice, two failed tool calls) walks once per turn, one rung per failure, each rung one line: `repair` (asked again with what was wrong), `smaller-ask` (the lean prompt and the six most relevant tools), `other-local` (another probed local model with tools, through the switch), `bigger-local` (3.3.7.0 R3: under escalation's triggers, the next bigger probed local model that fits its card, the pivot's cost in the line; `routing.local_hop`), `cloud` (only when `routing.escalation` allows it), `ask` (one question with what was tried; the turn ends); the rungs taken go on the ledger line (`ladder`) and into `halo session postmortem`; `off` (or `[]`) turns it off (see [MODELS-ollama-logs.md](MODELS-ollama-logs.md)) | Settings -> Local |
| `local.min_resident_s` | `60` | Halo 3.3.7.0 R3: `halo config set local.min_resident_s 120`; the scheduler's minimum residency: a model it loaded (a pivot, `halo local warm`) is not unloaded by another pivot before this many seconds, so two lanes cannot thrash one card -- the pivot waits the rest and says how long; one pivot at a time per card either way (see [MODELS-ollama-steward-sched.md](MODELS-ollama-steward-sched.md)) | Settings -> Local |
| `routing.local_hop` | unset (on for a local-first session: its own model is local) | Halo 3.3.7.0 R3: `halo config set routing.local_hop false`; the local -> local hop: under `low_confidence` / `tool_failures` / `context_overflow` the next bigger probed local model that fits its card is tried before any cloud rung (the ladder's `bigger-local` rung, and the escalation points with or without a `routing.escalation` policy; `low_confidence` only when the policy's `when` names it, since it needs the judge's call), the pivot's cost said in the line (see [MODELS-ollama-steward-sched.md](MODELS-ollama-steward-sched.md)) | Settings -> Network and routing |
| `host.port` | `7431` | Halo 3.3.7.0 R1: the LAN port `halo host serve` listens on for paired peers (`--port` overrides it; `0` picks a free one) (see [HOST.md](HOST.md)) | Settings -> Local |
| `host.bind` | `0.0.0.0` | the address `halo host` listens on (every interface by default; `--bind` overrides it) | Settings -> Local |
| `host.enabled` | `true` | `false` keeps `halo host serve` (and the service `halo host install` wrote) from starting on this machine, in one line naming this key | Settings -> Local |
| `host.tail_max` | `400` | the most server-log lines `halo host` gives a peer in one `tail` (prompt sizes, never a request body: such a line is replaced by its size) | Settings -> Local |
| `host.ask_ttl_s` | `600` | Halo 3.3.7.0 R2: under `host.allow_control: ask` on the host machine, how long a peer's queued `control` / `manage` request waits for the owner (`halo host pending`, `halo host allow <id>`); once allowed, the same request from that peer runs once within it (see [HOST.md](HOST.md#grants)) | Settings -> Local |
| `host.cooldown_s` | `120` | Halo 3.3.7.0 R2: seconds between two fixes on the same host and model; a fix inside it answers 409 with one line naming this key | Settings -> Local |
| `host.changes_per_hour` | `10` | Halo 3.3.7.0 R2: the most fixes one peer lands on the host in an hour (429 past it, one line naming this key) | Settings -> Local |
| `host.verify_calls` | `5` | Halo 3.3.7.0 R2: after a profile fix the host measures this many calls of that host and model, then keeps it or reverts it (see [HOST.md](HOST.md#the-fix-loop)) | Settings -> Local |
| `host.verify_s` | `600` | Halo 3.3.7.0 R2: the most seconds the host waits for those calls; a window with no calls keeps the fix and says nothing was measured | Settings -> Local |
| `host.steward.enabled` | `false` | Halo 3.3.7.0 R2: `halo host steward on --model REF` / `off`; the duty steward, a separate opt-in process on the host machine running the steward on a small local model (never inside the host process) | Settings -> Local |
| `host.steward.model` | unset | Halo 3.3.7.0 R2: `halo host steward on --model REF`; the duty steward's model, kept at a short keep_alive and evicted when a peer's load needs the card; its footprint is the "M GB with the helper" line | Settings -> Local |
| `host.steward.every_s` | `300` | hand-edited; seconds between the duty steward's passes over `GET findings` | Settings -> Local |
| `voice.stt_model` | `faster-whisper:small.en` | Halo 3.3.9.0 R1: `halo config set voice.stt_model faster-whisper:large-v3-turbo`; the speech catalog's STT model the voice loop starts when no voice bundle is on (`halo voice models` lists the four) (see [VOICE.md](VOICE.md)) | Settings -> Local |
| `voice.tts_model` | `kokoro-82m` | Halo 3.3.9.0 R1: `halo config set voice.tts_model kokoro-82m`; the speech catalog's TTS model the voice loop starts when no voice bundle is on (see [VOICE.md](VOICE.md)) | Settings -> Local |
| `voice.device` | `auto` | Halo 3.3.9.0 R1: `halo config set voice.device cpu`; where a speech server runs when `--device` is not given: `auto` is CUDA when the engines see a CUDA device and the GPU has the model's footprint free, else the CPU -- said in one line (see [VOICE.md](VOICE.md#the-device)) | Settings -> Local |
| `voice.tts_voice` | `af_heart` | Halo 3.3.9.0 R1: `halo config set voice.tts_voice af_bella`; the Kokoro voice a speech request that names none speaks with | Settings -> Local |
| `voice.input_device` | unset (the system default) | Halo 3.3.9.0 R2: `halo config set voice.input_device "USB headset"`; the microphone the voice loop opens, by index or part of its name (`halo voice devices` marks it) (see [VOICE.md](VOICE.md#the-loop)) | Settings -> Local |
| `voice.output_device` | unset (the system default) | Halo 3.3.9.0 R2: `halo config set voice.output_device 3`; the speaker the replies play on | Settings -> Local |
| `voice.mode` | `hands-free` | Halo 3.3.9.0 R2: `halo config set voice.mode ptt`; hands-free sends what you say after a 250 ms pause and stops a reply you speak over, ptt sends only between two presses of the push-to-talk key | Settings -> Local |
| `voice.ptt_key` | `ctrl+space` | Halo 3.3.9.0 R2: `halo config set voice.ptt_key f8`; the TUI's push-to-talk key (press to talk, press again to send: a terminal sends no key release) | Settings -> Local |
| `voice.latency_budget_ms` | unset (the voice bundle's, else 1500) | Halo 3.3.9.0 R2: `halo config set voice.latency_budget_ms 1200`; what the latency card measures a turn against (the end of your speech to the reply's first sound; Part K's measured local loop is 750-900 ms) (see [VOICE.md](VOICE.md#the-latency-card)) | Settings -> Local |
| `voice.stt_server` | `local` | Halo 3.3.9.0 R3: `halo config set voice.stt_server stt@pc`; local is this machine's stt server, `stt@<host>` hears with that paired halo host's stt server over the LAN (a box with no GPU; the latency card says "stt on pc over the LAN (+N ms)") (see [VOICE.md](VOICE.md#through-the-host)) | Settings -> Local |
| `voice.tts_server` | `local` | Halo 3.3.9.0 R3: `halo config set voice.tts_server tts@pc`; local is this machine's tts server, `tts@<host>` speaks with that paired halo host's tts server over the LAN | Settings -> Local |
| `voice.dictation` | `false` | Halo 3.6.0.51: `halo config set voice.dictation true`, or the switch on Local -> Voice; a Dictate button under Session's Prompt box, and `Ctrl+Space`, put what you say into the box as text: nothing is sent until you press Send (see [STUDIO-local-voice.md](STUDIO-local-voice.md#dictation)) | Settings -> Local |
| `voice.dictation_mic` | unset (the browser's default) | Halo 3.6.0.51: the pick on Local -> Voice; the browser microphone dictation records with, saved by its label (a device id belongs to one page address); a label can hold a person's name, so the bug report writes `<device name>` in its place | Settings -> Local |
| `voice.dictation_idle_s` | `60` | Halo 3.6.0.51: `halo config set voice.dictation_idle_s 0`; seconds the speech-to-text server that dictation started stays loaded after the last dictation, then it is stopped to free its memory (on the graphics card or not); `0` stops it after each one; a server you started yourself is never stopped by dictation | Settings -> Local |
| `voice.dictation_key` | `ctrl+space` | Halo 3.6.0.51: `halo config set voice.dictation_key ctrl+shift+d`; the Studio key that starts and stops dictation in the prompt box, for a system where an input method owns `Ctrl+Space` | Settings -> Local |
| `host.refresh.enabled` | `true` | Halo 3.3.7.0 R4: `halo host refresh off` / `on`; the off-hours refresh on a machine that runs `halo host`: the capability battery and the quick bench for models whose profile is unverified, older than `host.refresh.max_age_days` or drifted, one model at a time, never during a session (see [HOST.md](HOST.md#the-off-hours-refresh-3370-r4)) | Settings -> Local |
| `host.refresh.window` | `22:00-07:00` | Halo 3.3.7.0 R4: `halo config set host.refresh.window "01:00-06:00"`; when the refresh may run, local time (it may wrap midnight); `off` disables it | Settings -> Local |
| `host.refresh.idle_min` | `20` | Halo 3.3.7.0 R4: minutes the card must have been idle first: no call in the ledger, no scheduler load, nothing foreign in `/api/ps`, no session on it | Settings -> Local |
| `host.refresh.max_age_days` | `14` | Halo 3.3.7.0 R4: a profile older than this many days is measured again | Settings -> Local |
| `pool.rpc_port` | `50052` | Halo 3.3.8.0 R1: `halo config set pool.rpc_port 50053`; the rpc-server port `halo pool add` gives a member with no port and `halo pool scan` (and Local -> Pool's Scan) probes (see [POOL.md](POOL.md)) | Settings -> Local |
| `pool.scan_subnets` | `[]` | Halo 3.3.8.0 R1: `halo config set pool.scan_subnets '["192.0.2.0/24"]'`; the CIDRs the pool's scan covers besides this machine's own /24 (a /24 at most each; `--subnet` overrides it for one scan) (see [POOL.md](POOL.md)) | Settings -> Local |
| `pool.claim_lease_s` | `120` | Halo 3.3.8.0 R3: `halo config set pool.claim_lease_s 300`; the lease of the pool's claim on every member (and of a bundle's claim a halo process holds): the halo that warmed it renews it every lease / 3 s, so a killed Studio's claims end within it (see [POOL.md](POOL.md#claims-with-a-lease)) | Settings -> Local |
| `pool.allow_wifi` | `false` | Halo 3.3.8.0 R3: `halo config set pool.allow_wifi true`; keep a Wi-Fi member when the pool launches (a slower decode: a round trip per layer boundary); off, the preflight leaves it out and says so (`--allow-wifi` or the page's switch keeps one for one launch) | Settings -> Local |
| `pool.bind` | unset | Halo 3.3.8.0 R3: `halo config set pool.bind 192.0.2.5`; the address the pool's llama-server listens on (peers reach it there, behind the generated key); unset, the LAN address this machine's halo host serves on | Settings -> Local |
| `pool.rpc_server_bin` | unset | Halo 3.3.8.0 R3: `halo config set pool.rpc_server_bin /opt/llama.cpp/rpc-server` (or `["program", "arg"]`); the rpc-server a pool worker's halo host runs; unset, `rpc-server` on PATH, else the one beside the llama-server Halo would run | Settings -> Local |
| `embeddings.model` | unset (embeddings off) | `halo config set embeddings.model nomic-embed-text`; the embeddings model recall ranks with -- see [RECALL.md](RECALL.md) | Settings -> Local |
| `embeddings.enabled` | `false` | hand-edited; `true` turns embeddings on with the default model when no model is named | Settings -> Local |
| `embeddings.host` | unset (the default Ollama host) | hand-edited; the `ollama.hosts` entry (by name) that serves embeddings | Settings -> Local |
| `embeddings.base_url` | unset | hand-edited; an OpenAI-compatible `/v1/embeddings` server used instead of Ollama | Settings -> Local |
| `embeddings.api_key` | unset | hand-edited; that server's key (masked by `halo config get`, never shown in Studio) | Settings -> Local |
| `comfy.url` | `http://127.0.0.1:8188` | `halo media init`; the ComfyUI server Media renders on -- see [MEDIA.md](MEDIA.md) | Settings -> Local |
| `governor.enabled` | `true` | `halo config set governor.enabled false`; the Governor paces every model call per host and backs off an overloaded gateway (`HALO_GOVERNOR=0`/`1` overrides it) | Settings -> Local |
| `governor.rate_rps` | `2.0` | hand-edited; requests per second per host the Governor starts from | Settings -> Local |
| `governor.max_inflight` | `2` | hand-edited; calls in flight per host at most | Settings -> Local |
| `governor.max_wait` | `120` | hand-edited; seconds a call may wait for its turn | Settings -> Local |
| `governor.max_retries` | `5` | hand-edited; retries of an overloaded call | Settings -> Local |
| `governor.hosts` | unset | hand-edited; per-host overrides of the Governor's numbers, `{<host>: {rate_rps, max_inflight, ...}}` | Settings -> Local |
| `openai.dialect_overrides` | unset (the built-in table alone: `gpt-6-astra`/`gpt-6.1-sol` default to the Responses dialect, every other `oai:` id to chat completions) | `halo config set openai.dialect_overrides '{"gpt-5": "responses"}'`; a map of bare `oai:` model id to `"chat"`/`"responses"` -- always wins over the table, in either direction; see `docs/MODELS.md`'s "OpenAI API" section | Settings -> Providers |
| `experiential.dialect_overrides` | unset (every `xp:` slug uses chat completions by default; no static required-dialect table) | `halo config set experiential.dialect_overrides '{"some-slug": "responses"}'`; same shape as `openai.dialect_overrides`, always wins over the default either direction; see `docs/MODELS.md`'s "Experiential Labs" section | Settings -> Providers |
| `experiential.tool_search` | `false` | `halo config set experiential.tool_search true`; opts into the gateway's `openrouter:tool_search`/`defer_loading` wire convention for Halo's own already-deferred tools on `xp:` routes -- off by default until a live check confirms the shape | Settings -> Providers |
| `experiential.routing.allow_fallbacks` | unset (the gateway's own default, effectively `true`) | `halo config set experiential.routing.allow_fallbacks false`; sent as `gateway.routing.allow_fallbacks` on every `xp:` request once set | Settings -> Providers |
| `experiential.routing.route_id` | unset | `halo config set experiential.routing.route_id rt_...`; pins every `xp:` request to one specific waterfall rung, from `/xp routes <slug>`'s own output | Settings -> Providers |
| `experiential.retry.max_attempts_per_route` | `1` (always sent -- Halo's own outer retry loop is the outer layer already) | `halo config set experiential.retry.max_attempts_per_route 2` | Settings -> Providers |
| `experiential.retry.max_total_attempts` | unset (the gateway's own default) | `halo config set experiential.retry.max_total_attempts 4` | Settings -> Providers |
| `experiential.retry.backoff` | unset (the gateway's own operator policy -- "omitting it keeps the existing policy" is a real, documented choice) | hand-edited; `{"type": "exponential", "base_delay_ms": ..., "max_delay_ms": ..., "multiplier": ...}` or `{"type": "none"}` | Settings -> Providers |
| `experiential.zdr` | `false` | `halo config set experiential.zdr true`; Halo 2.0.4 round 5 -- adds `"provider": {"zdr": true}` to every `xp:` request body (both the chat/Responses dialect and the Anthropic-shaped dialect for a Claude slug), demanding zero-data-retention routing for each one; never touches a bare `ant:`/Databricks-Claude-passthrough body; see `docs/MODELS.md`'s "Zero data retention" note under "Experiential Labs" | Settings -> Providers |
| `copilot.tenant` | unset | `halo config set copilot.tenant pretend-tenant` (your work's Entra tenant id or domain); 3.3.17.0 -- with `copilot.client_id` it turns on `halo copilot` and the `cp:work` model; [PROVIDERS-copilot.md](PROVIDERS-copilot.md) | Settings -> Providers |
| `copilot.client_id` | unset | `halo config set copilot.client_id 00000000-0000-0000-0000-000000000000`; the application id of your own Entra app registration (a public client, redirect `http://localhost`) -- [PROVIDERS-copilot.md](PROVIDERS-copilot.md) "Register the app" | Settings -> Providers |
| `copilot.api` | `workiq` | `halo config set copilot.api graph-beta`; which door `cp:work`, `halo copilot ask` and the `copilot_ask` tool use: `workiq` (the Work IQ API, billed as Copilot Credits) or `graph-beta` (Graph's preview Copilot Chat API, a Copilot licence per user) | Settings -> Providers |
| `copilot.web` | `true` | `halo config set copilot.web false`; whether Copilot may ground on the web as well as your work data (`--no-web` turns it off for one ask) | Settings -> Providers |
| `copilot.timezone` | unset (this system's IANA zone, else `UTC`) | `halo config set copilot.timezone Europe/London`; the time zone sent with each Copilot turn ("my meetings tomorrow") | Settings -> Providers |
| `copilot.scopes` | unset (the door's own list) | `halo config set copilot.scopes "<scope> offline_access openid profile"`; replaces the scopes the sign-in asks for, when your tenant names the Work IQ scope differently | Settings -> Providers |
| `packs.sources` | unset (a bare id is not looked up anywhere) | `halo config set packs.sources '["~/packs", "https://example.com/team/doc-review.git"]'`; folders holding packs (or one pack) and git urls of packs -- `halo pack install <id>` takes the first that holds `<id>`; a folder that is not there is a `halo pack doctor` line; see [PACKS.md](PACKS.md) | Settings -> Packs |
| `packs.settings.<id>` | the pack's own `config.defaults` (pack.yaml) | `halo config set packs.settings.doc-review.style long`; one pack's settings, checked against its `config.schema` (`halo pack doctor` names a value that does not fit); `halo pack remove` leaves them in place | Settings -> Packs |
| `packs.policy.budget_ms` | `2000` | `halo config set packs.policy.budget_ms 500`; 3.3.10.0 R1 (draft): how long a policy hook's answer is waited for, 1 to 60000 ms; a later, malformed or missing answer is the policy's `on_error` verdict, with a logged line; see [EXTENSION_API.md](EXTENSION_API.md#policy-hooks) | Settings -> Packs |

The Signal bridge's own settings (the signal-cli binary, account, identity model, transport, receive mode ...) are not `config.json` keys: since 3.3.13.0 they live in the signal pack's data folder (`~/.halo/packs/.data/signal/signal.json`), written by its `/signal link` and `/signal register` (the pack's README).

## Every environment variable

2.0.0 rename: every harness-owned knob's CANONICAL name is now `HALO_*`;
the legacy `BRIDGE_*` name (and, for the handful that briefly carried it,
`ROLO_CLAUDE_*`) each still work exactly as before, forever -- resolved in
that order (`HALO_*` first), with one DEBUG-level log line the first time a
legacy name is what actually supplied the value (`--debug`'s own log file).
A handful of test-only seams (`BRIDGE_STATE_DIR`, `BRIDGE_TEST_*`) are
deliberately NOT part of this -- they keep their bare `BRIDGE_` names for
good, with no `HALO_` twin, since the test suites depend on the exact name.

| Variable | Purpose |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter credential |
| `OPENROUTER_MANAGEMENT_KEY` | a SEPARATE, higher-privilege OpenRouter key (never the ordinary one above) for the whole-account balance (`GET /credits`) the status bar's "OR $X left" segment/`/cost`/`/providers` show (H15 part 2 addendum 4) -- optional; without it, that segment falls back to the ordinary key's own `/key` usage/limit figures |
| `HALO_OPENROUTER_BASE_URL` (legacy `BRIDGE_OPENROUTER_BASE_URL`) | override the OpenRouter base URL (default `https://openrouter.ai/api/v1`) |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN` | Databricks credential (see `docs/DATABRICKS.md` for the full discovery chain) |
| `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN` | Claude Code's own work-box env names -- read as a Databricks credential when the host matches a Databricks domain |
| `ANTHROPIC_API_KEY` | `ant:` route credential (`api.anthropic.com` directly) |
| `HALO_ANTHROPIC_BASE_URL` (legacy `BRIDGE_ANTHROPIC_BASE_URL`) | override the `ant:` route's own base URL (default `https://api.anthropic.com`) |
| `ANTHROPIC_MODEL`, `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL` | at a Databricks work box, set the default model and what bare `opus`/`sonnet`/`haiku` resolve to |
| `ANTHROPIC_CUSTOM_HEADERS` | one-or-more `Name: value` lines, merged onto every Databricks request |
| `HALO_DBX_BASE_URL`, `HALO_DBX_TOKEN` (legacy `BRIDGE_DBX_BASE_URL`/`BRIDGE_DBX_TOKEN`) | explicit override, wins outright over every other Databricks discovery step |
| `HALO_MODEL`, `HALO_MODEL_SMALL` (legacy `BRIDGE_MODEL`/`BRIDGE_MODEL_SMALL`) | override the resolved default main/small model (also used by `halo proxy`) |
| `HALO_ENV_FILE` (legacy `BRIDGE_ENV_FILE`) | path to the `KEY=value` env file (default `~/.config/halo/env`; the legacy `~/.config/vibes-hacker/env` fallback read was removed in 2.0.5 round 3 -- `halo init`'s one-time copy-forward is the migration) |
| `BRIDGE_STATE_DIR` | this harness's own state directory (default `~/.halo`; a test-only-style seam that keeps its bare `BRIDGE_` name for good -- see the note above) |
| `BRIDGE_TEST_HOME` | test/scratch seam: overrides `home()` everywhere (`~/.claude`, `~/.halo`, ...) -- never set this for real use |
| `HALO_CLAUDE_EXE` (legacy `BRIDGE_CLAUDE_EXE`) | override how the `claude` binary is launched (the claude.ai connectors bridge, `--chrome`) |
| `HALO_DUMP=1` (legacy `BRIDGE_DUMP=1`) | dump raw request/response JSON for debugging (proxy mode) |
| `HALO_CA_BUNDLE` (legacy `BRIDGE_CA_BUNDLE`) | a custom CA bundle path, tried after `NODE_EXTRA_CA_CERTS`/`REQUESTS_CA_BUNDLE` |
| `HALO_MODELS_ROSTER` | `0` keeps the model roster out of this run's context, `1` puts it in, whatever `models.roster` says (the test suite runs with `0`) |
| `HALO_AUTO_INDEX_BUILD` | `0`: an `auto` member's model pick reads `~/.halo/models/best-at.json` only and never builds the catalog itself (Halo 3.1.9.0; the test suite runs with `0`); unset, a stale index answers at once and is rebuilt in the background, a missing one is waited for at most 4 s |
| `HALO_TOOLS_CAPS`, `HALO_TOOLS_CAPS_BY`, `HALO_OPT_INS`, `HALO_SECRET_KEYS`, `HALO_SECRET_PASS` | set by an Orchestra run for one worker when its lineup or bio declares an opt-in (Halo 3.1.8.0 R5, [ISOLATION.md](ISOLATION.md)): the worker's tool capabilities and who set them, its report lines, and the NAMES of the broker keys its tool children never see (and the ones they may) -- names only, never a value; not for setting by hand |
| `HALO_INPUT_TRACE` | Windows only: a file to which the TUI appends every raw console input batch and what the parser was given (3.1.3.0), for diagnosing stray mouse-report text in the prompt from the terminal's own records |
| `CLAUDE_CONFIG_DIR` | relocate `~/.claude` (and `~/.claude.json`, honoring a legacy `<dir>/.config.json`) |
| `CLAUDE_CODE_SANDBOXED` | any non-empty value counts as "trusted" for the current directory |
| `CLAUDE_CODE_GIT_BASH_PATH` | override Git Bash's location on Windows |
| `CLAUDE_CODE_SUBAGENT_MODEL` | a settings-independent way to set the sub-agent model fallback |
| `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` | disables auto-memory entirely |
| `VISUAL`, `EDITOR` | external editor for `Ctrl+E` (prompt draft) and `/improve`'s `e` (edit a candidate) |
| `HALO_THEME` (legacy `CLAUDE_BRIDGE_THEME`, `ROLO_CLAUDE_THEME`) | override the resolved theme (checked in that order -- `HALO_THEME` first) |
| `NO_COLOR` | disables ANSI color in `stats`' rich-rendered tables |
| `RC_TERM_WIDTH` | pin `stats`' table width instead of auto-detecting the terminal |
| `DISABLE_COMPACT` | disable auto-compaction entirely (manual `/compact` still works) |
| `CLAUDE_CODE_AUTO_COMPACT_WINDOW` | override the compaction trigger's context-window figure |
| `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` | lower (never raise) the 80% compaction trigger percentage, 1-100 |
| `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` | consecutive `Stop`-hook-block cap before the turn is force-ended (default 8) |
| `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS` | override the `SessionEnd` hook time budget outright |
| `TMUX` | presence gates `doctor`'s tmux-mouse-mode check |
| `OLLAMA_HOST` | seeds the `ol:` default host's URL when `ollama.hosts` has no entries configured yet (Ollama's own documented var; a bare `host:port` is normalized to a full URL) |
| `OLLAMA_API_KEY` | seeds that SAME synthesized default host's `api_key` (Ollama Cloud, `Authorization: Bearer`) -- a configured `ollama.hosts` entry's own `api_key` always wins once one exists |
| `HF_TOKEN` | Hugging Face router credential (`hf:<org>/<model>`) -- the ONLY accepted name; `HUGGING_FACE_HUB_TOKEN`/`HF_API_TOKEN` are NOT read (neither was confirmed as a router-specific alias) |
| `HALO_HF_ROUTER_BASE_URL` (legacy `BRIDGE_HF_ROUTER_BASE_URL`) | override the Hugging Face router base URL (default `https://router.huggingface.co/v1`) -- never consulted for `hf:endpoint/<name>`, which always uses that entry's own configured `url` |
| `HF_HUB_CACHE` | the Hugging Face Hub local cache directory itself (used as-is); `/local`'s hub-cache scan walks this when set, else `$HF_HOME/hub`, else `~/.cache/huggingface/hub` |
| `HF_HOME` | the Hugging Face Hub root directory -- `/local`'s hub-cache scan walks `$HF_HOME/hub` when `HF_HUB_CACHE` is unset |
| `HF_ENDPOINT` | the Hugging Face Hub base URL a download reads (`halo local download`, Local -> Hugging Face; default `https://huggingface.co`, the `huggingface_hub` library's own variable: a mirror); under the test flag only a loopback hub is read |
| `HF_LOCAL_PROBE_PORTS` | comma-separated ints overriding which ports the `hf:local/*` auto-detect sweep probes (default `8080,8000,1234` -- see `docs/MODELS.md`); wins over `huggingface.local_probe_ports` when both are set |
| `OPENAI_API_KEY` | the real OpenAI API credential (`oai:<model>`) -- the ONLY name read, same as every other provider's single-key env var here |
| `HALO_OPENAI_BASE_URL` (legacy `BRIDGE_OPENAI_BASE_URL`) | override the OpenAI API base URL (default `https://api.openai.com/v1`) -- the test seam that stands in for the real API everywhere this round's own fake is used |
| `EXPLABS_API_KEY` | the Experiential Labs INFERENCE credential (`xp:<slug>`, prefix `xpl_`) -- calls models, reads `/api/v1/credits`/`/api/v1/usage`; the ONLY key Halo ever asks for or reads |
| `EXPLABS_PROVISIONING_KEY` | a SEPARATE, higher-privilege Experiential Labs key for key management and the full Spend API -- Halo never asks for or assumes this one; listed here only so a redaction pass still knows its name |
| `HALO_EXPERIENTIAL_BASE_URL` (legacy `BRIDGE_EXPERIENTIAL_BASE_URL`) | override the bare inference base URL (default `https://api.experientiallabs.ai/v1`) |
| `HALO_EXPERIENTIAL_ACCOUNT_BASE_URL` (legacy `BRIDGE_EXPERIENTIAL_ACCOUNT_BASE_URL`) | override the account base URL (default `https://api.experientiallabs.ai/api/v1`) -- credits/usage, separate from the inference root above |
| `HALO_SECRET_COPILOT_REFRESH` | the Copilot sign-in's refresh token (3.3.17.0), written to the env file by `halo copilot signin` and removed by `halo copilot signout`; not in `config.json`, and Halo does not write it to a log line or the transcript (by design; tested on stand-ins) -- [PROVIDERS-copilot.md](PROVIDERS-copilot.md) |
| `HALO_SECRET_CHATGPT_REFRESH` | the ChatGPT sign-in's refresh token (3.6.0.51), written to the env file by `halo chatgpt signin` or Studio's ChatGPT plan card and removed by `halo chatgpt signout`; not in `config.json`. Wherever there is an env file, its line alone says whether you are signed in: a copy in the environment is read only when there is no env file. Kept out of logs, bug reports and every tool's child process (tested on a stand-in) -- [MODELS-openai-codex.md](MODELS-openai-codex.md#sign-in-with-chatgpt) |
| `HALO_CHATGPT_ISSUER`, `HALO_CHATGPT_API_URL` | test-only seams (3.6.0.51): move OpenAI's sign-in host and its API root to the test suite's stand-in server (`tests/helpers/mock_chatgpt.py`) |
| `HALO_COPILOT_AUTHORITY`, `HALO_COPILOT_WORKIQ_URL`, `HALO_COPILOT_GRAPH_URL` | test-only seams (3.3.17.0): move the Entra host, the Work IQ A2A endpoint and the Graph root to the test suite's mock server (`tests/helpers/mock_copilot.py`) |

## Providers (`halo init --provider ...`)

1.0.1 hotfix 13: `init` selects a PROVIDER to set up, not a "preset" naming
a bundle of choices; the old `--preset home|work|claude` still works, as a
deprecated alias for `--provider openrouter|databricks|claude` respectively
(one-line notice printed, no behavior change).

| Provider | Default model | Credential asked for |
|---|---|---|
| `openrouter` | `or:deepseek/deepseek-v4.1-flash` | `OPENROUTER_API_KEY` |
| `databricks` | `dbx:databricks-deepseek-v4-1-flash` | `DATABRICKS_HOST` + `DATABRICKS_TOKEN` (host often already known -- see `docs/DATABRICKS.md`) |
| `anthropic` | `ant:sonnet` | `ANTHROPIC_API_KEY` |

Ollama, Hugging Face, OpenAI API (key) and Experiential Labs each get
their own tab in `halo init`'s INTERACTIVE
Providers step (Halo 2.0.3 round 5 for Ollama/Hugging Face, round 5i for
OpenAI, Halo 2.0.4 round 2 for Experiential Labs --
`init_providers.TAB_PROVIDERS`). `halo setup`/`/setup` never reach a
Providers step at all (their own step list is `roles`/`summary`
only -- see `docs/COMMANDS.md`'s `setup` section), so none of these tabs
appear there; only `halo init` itself shows them. None of these is a
`halo init --provider`/`--preset` CLI-flag CHOICE, though, and that's
deliberate: that flag drives the OLDER sequential, non-interactive
picker, which has no sensible single hardcoded default model for any of
them (unlike the three providers in the table above, which always have
one well-known catalog entry) -- the same reason that picker's own
no-TTY/Textual-failure fallback never offers any of these tabs. Configure
`HF_TOKEN`/`huggingface.endpoints`/`huggingface.local_servers`/
`ollama.hosts`/`OPENAI_API_KEY`/`EXPLABS_API_KEY` directly instead on a
non-interactive box (see `docs/MODELS.md`'s "Ollama"/"Hugging
Face"/"OpenAI API"/"Experiential Labs" sections). The
wizard's
own "Local models" step (round 5c, right after the Providers step) is
the SAME kind of interactive-only addition -- `huggingface.model_dirs`/
`huggingface.preferred_runtime` above are its two config keys; `/local
add`/`forget` manage the first one from a non-interactive box instead.

### Default permission mode (1.0.1 hotfix 18)

After the provider(s)/default model are settled, `init` also asks for a
**default permission mode** -- `auto` (recommended, listed first),
`acceptEdits`, `default`, `plan` -- written to `~/.halo/config.json`'s
own flat `permission_mode` key. Precedence for a session's actual starting
mode, highest first:

1. `--dangerously-skip-permissions`
2. `--permission-mode` (this run's own flag)
3. `~/.halo/config.json`'s `permission_mode` (this section)
4. `settings.json`'s `permissions.defaultMode` (user layer, or
   project/local for the manual modes, as before)
5. the hardcoded `default`

`halo doctor` prints the effective mode and which layer decided it.
Never touches `~/.claude/settings.json` -- `halo config set
permission_mode auto` (or any of the four modes) sets the same key directly
without re-running `init`. What these rules decide, and what they do not:
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).

As of the H14c fixpass (finding 9), this step (and the default-model pick
just before it) only ever writes a value you actually chose THIS run --
`--yes`/non-interactive and Esc both keep whatever is already in
`config.json` unchanged (writing nothing at all for `permission_mode` on a
fresh box, so layer 4 above still applies) instead of forcing `auto`/an
arbitrary other-provider's model over it.

### `network.offline` (Halo 2.0.3 round 5e, locality rule tightened in fix
pass C-1)

`~/.halo/config.json`'s `network.offline` -- `true`/`false`, default
`false`. Set directly (`halo config set network.offline true`) or through
`/offline on|off` (persists the same key); `--offline`/`HALO_OFFLINE=1`
override it for one process WITHOUT persisting anything (checked first,
ahead of this key). While on, the one HTTP choke point
(`halo_harness.providers.http`'s `open_upstream`/`urlopen_tls`) refuses any
connection whose host is not loopback (`127.0.0.1`/`localhost`/`::1`) or
ACTUALLY local by one of three tests:

- a private, loopback, link-local or IPv6 ULA IP literal (RFC1918,
  169.254.0.0/16/fe80::/10, fc00::/7, ...) -- never a hostname that merely
  *resolves* to one; computing this allow-list never itself makes a DNS query,
- a bare single-label name (`gpubox`, no dot) or an `.local` mDNS name,
- an `ollama.hosts`/`huggingface.local_servers` entry the user marked
  `offline_ok: true` explicitly.

Checked against every `ollama.hosts[].url` entry, every `huggingface.
local_servers[].url` entry, and every entry in the managed local-server
registry (`halo local serve`'s own `~/.halo/run/local-servers.json` --
always loopback by construction). A hostname that is merely *configured*
is no longer enough by itself: `ollama.com` (saved as an `ollama.hosts`
entry keyed by `api_key`, or reached via an ambient `OLLAMA_HOST=https://
ollama.com` with no config at all) and any other public hostname a user
pastes into either list are refused exactly like any other cloud host.
A loopback or allow-listed host is also never sent through
`HTTPS_PROXY`/`HTTP_PROXY`, and a redirect response is re-checked against
the same gate before it is ever followed.

Covers update checks (including the update command's own `git ls-remote`
fast path, never only its API fallback), catalog refreshes, the Hugging
Face router, OpenRouter, Databricks, Anthropic, the WebFetch/WebSearch
tools, `--plugin-url`'s `git clone`, and `hf:mlx`'s first-use model download. `halo update`'s apply
step (the actual reinstall, not just `--check`) returns an error result
instead of running `git pull`/`uv tool install`/`pip install --upgrade`.
The claude.ai connectors bridge's own background/cold-start discovery is
skipped (one DEBUG line) rather than refused, since its real network call
happens inside a spawned `claude` subprocess, outside this process's own
choke point -- an explicit `halo mcp list --refresh`/`/mcp` reconnect still
runs that subprocess regardless (same as running `claude mcp list`
directly in an offline shell would). A refusal is always one plain
sentence: `offline mode: not connecting to <host>` -- never retried, never
treated as a reason to try a `--fallback-model` entry. See
[COMMANDS.md](COMMANDS.md)'s `--offline` and
[SLASH-COMMANDS.md](SLASH-COMMANDS.md)'s `/offline`.

### `routing.escalation` (Halo 2.0.3 round 5e)

`~/.halo/config.json`'s `routing.escalation` -- hybrid escalation as an
explicit policy, local-first:

```json
{
  "routing": {
    "escalation": {
      "to": "or:anthropic/claude-haiku-4.5",
      "when": ["low_confidence", "tool_failures", "context_overflow"],
      "ask": true
    }
  }
}
```

- `to`: the cloud model ref to escalate to.
- `when`: any of `low_confidence` (the `judge` role's own one-word
  confidence check on the local model's final reply -- see `docs/
  ROLES.md`), `tool_failures` (two or more `is_error` tool results in the
  current turn), `context_overflow` (the existing compaction-overflow path
  fired this turn).
- `ask`: `true` (default) asks -- a plain notification naming the trigger
  and target, stays on the local model; `false` switches automatically for
  the rest of the turn (`tool_failures`/`context_overflow`) or from the
  next model call on (`low_confidence`, since the turn that triggered it
  is already over), with a transcript note ("escalated to \<ref\>:
  \<trigger\>").

Only ever evaluated on a local-model session (`ol:`/`hf:local`/`hf:mlx`) --
never on a cloud-model session, and never onto a target `network.offline`/
`--offline` would itself refuse (fix pass C-2): the session stays local,
with one plain notice naming the trigger, when the two conflict -- never a
silent switch onto a model every later request would then also be refused
for. A role-table entry's own `"escalation": false` turns it off for every
sub-agent built under that role (`halo config get roles`, `docs/ROLES.md`), regardless
of this top-level setting. An auto-switch (`ask: false`) leaves a real
trace, not just a 5-second toast: a permanent transcript line, an
immediate status-bar model update, and -- in print mode -- an
`escalations` entry on the `-p --output-format json` result object.
`/escalation` shows the active policy and this session's last few
decisions. See [MODELS.md](MODELS.md)'s "Hybrid escalation" section.

### Saved versus cloud (Halo 2.0.3 round 5e)

A local-model session (`ol:`/`hf:local`/`hf:mlx`) tracks what the same
input/output/cache tokens would have cost on a reference cloud price (the
configured `routing.escalation.to`, or, with no escalation policy at all,
the vendored catalog's median priced model) and reports the running total
as `saved_usd`. Fix pass C-2: it only ever accrues while the session is
CURRENTLY running on a local model -- after an escalation, a `/model`
switch, or a `--fallback-model` swap onto a cloud ref it stops growing
immediately, and resumes with no re-pinning needed the moment the session
is back on a local one (the reference price itself, once resolved, stays
pinned for the session's life either way). `/cost` shows the full
breakdown; the status bar appends "· saved $x" to the cost segment. See
[MODELS.md](MODELS.md)'s "Saved versus cloud" section.

## What is never written

- `~/.claude.json`, `~/.claude/settings.json` -- **never** touched by
  `init`/`doctor`/the agent loop; the ONE deliberate exception is
  `halo mcp add`/`add-json`/`remove` writing `~/.claude.json`'s
  `mcpServers` keys, precisely mirroring what `claude mcp add`/`remove`
  itself writes.
- `~/.claude/.credentials.json` -- **never opened at all**, not even to
  check it exists. The claude.ai connectors bridge's login check reads
  only `claude auth status`'s own JSON output.
- By design Halo does not write a provider API key or Databricks token
  into a session log, a cache file, or a `doctor`/`--config`/`stats` line
  -- `redact()` keeps the first four characters and elides the rest (tested
  on stand-ins). A tool's own output can still carry one into a transcript
  (a Bash `env` dump, a Read of a settings file): `halo export
  --sanitize`/`/export --sanitize` replace the key shapes the redactor
  knows in what they export, a best-effort step: a key of another shape,
  under a name that does not look like a key, can pass
  ([PRIVACY.md](PRIVACY.md)).
- An `ollama.hosts`/`huggingface.endpoints`/`huggingface.local_servers` key
  saved through `halo init`'s tabs is never written into `config.json` as
  plaintext either (fix pass C-1) -- it goes into the same shared env file
  `DATABRICKS_TOKEN`/`HF_TOKEN` already use, under a generated name
  (`HALO_SECRET_<KIND>_<NAME>`), and `config.json` keeps only that name
  (`api_key_env`/`token_env`). `~/.halo/config.json` is written 0600 on
  POSIX whenever the platform supports it, and `halo config list`/`config
  get` mask any secret-shaped value (an older plaintext `api_key`/`token`
  entry included) rather than printing it verbatim. A malformed config
  entry is ever only logged by its own `name`, never `%r` of the whole
  entry.
- When Halo reads `ollama.hosts` and an entry with no `api_key_env` still holds its key as an `api_key` value in
  `config.json`, it moves the key to the env file under a generated name (`HALO_SECRET_OLLAMA_<NAME>`), puts that name
  in `api_key_env` and prints one line naming the entry and the variable; `halo doctor --config` names such an entry
  until then. For an entry with no `name`, `<NAME>` and the printed line come from its address without its user name,
  password, query and fragment and, where Halo can read the address, with a random-looking path part as `<redacted>`
  (since 3.6.0.48; up to 3.6.0.47 the address as written gave them, a password in it included). A variable named by
  3.6.0.47 or earlier keeps its name: Halo renames none. If such a name holds a password, rename the variable by hand,
  in the env file and in `api_key_env`. Two entries with no `name` at the same address get the same variable, and the
  key moved last is the one it holds.
