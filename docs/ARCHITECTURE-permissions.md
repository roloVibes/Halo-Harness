# Architecture: permissions, hooks and MCP

Read this when you change permission rules and modes, the hooks protocol, or how MCP servers start and cache.

Part of [Architecture](ARCHITECTURE.md), which lists every part.

## What these rules decide, and what they do not

**What Halo decides.** Whether a tool call runs, before it runs: by the session's mode, your rules (allow, ask,
deny), your hooks (`PreToolUse`) and an enabled pack's policy; for one workflow run, command consent
(`--allow-commands`, or the ticks of Studio's Run it) answers in advance the ask a mode raises for a named agent's
command, and nothing else ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)).
For a shell command (Bash, PowerShell) Halo reads the command's own text: for Bash, whether it only reads (every mode
allows such a command on paths in the working folders, `plan` not every one, and since 3.6.0.48 one that reads outside
them gets its own row below; one with a redirect, `2>/dev/null` included, a `$(...)`, a backquote or a path before the
program's name never counts as one, and in Studio runs on 3.6.0.43's tag, and in one on 3.6.0.44's tag (`rc3644/SD`,
its first run), such reads of an agent without consent were refused), and for both, the paths it can see there (a
redirect, the operands of a reader or a writer such as `cat`, `cp`, `mv`, `tee`, `rm`, `Get-Content`, `Set-Content`),
which it holds against your Read and Edit path rules (`permissions.py`, `permissions_bash_io.py`, `permissions_ps.py`).
Halo has no read-only list for PowerShell: a PowerShell command that only reads is decided as every other PowerShell
call. After your deny and ask rules (as for every call, below), `auto` and `bypassPermissions` allow it, `plan` refuses
it (an allow rule of yours does not change that), an allow rule of yours allows it (since 3.6.0.46 a line of more
than one command only when each of its commands is allowed by an allow rule of yours or is an expression that runs
no command: [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#what-an-allow-rule-covers)), and else it is "Everything
else" in the table below: asked in `default` and `acceptEdits`, refused in `dontAsk`.

**How Halo reads a shell line (3.6.0.46).** [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md) says what Halo reads in
a Bash or PowerShell line for your rules, its commands and its paths, what an allow rule covers there, and which git
and gh commands count as ones that only read. Since 3.6.0.46, in `acceptEdits` an Edit, Write or NotebookEdit under a
`.git` folder, and a `cp`, `mv`, `rm`, `touch`, `mkdir` or `rmdir` into one, is asked. On Windows, since 3.6.0.51,
the Read, Edit, Write, NotebookEdit, Glob and Grep tools read a path in Git Bash's spelling (`/c/x/f.py`,
`/cygdrive/c/x/f.py`) as that drive (`C:\x\f.py`) before an armed pack's policy, the rules and the mode table see
it: a file inside the working folder written that way is a read or an edit inside it, in `acceptEdits` too, and a
rule written for the file holds for it. What is not read that way (Git Bash's own folders such as `/tmp`, WSL's
`/mnt/c`) is in [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command).

**What it does not decide.** A shell command that was allowed, by a rule, by a mode or by command consent, runs with
your own rights: it can read and write wherever the operating system lets your user, start other programs and reach the
network. A path inside a script the command runs, behind an interpreter's `-c` or `-e` (`python -c "..."`), or used by
a program the command starts is not seen, so no path rule holds for it. A refused Edit therefore does not mean the file
stayed as it was while commands may run: an allowed command can change it. A deny or ask rule on a program's name
(`Bash(python:*)`) is held against the name as the command's own text gives it: a program that a variable holds, that
runs under another name, or that a script or a tool the command starts runs in turn is not seen, so no such rule holds
for it; what the rule does see, and since which release, is on
[KNOWN-LIMITS.md](KNOWN-LIMITS.md#workflows-and-their-runs).

**The words.** A mode, a rule, command consent, a working folder and a worktree are none of them isolation, a sandbox
or a security boundary: they decide which tool calls Halo makes, not what an allowed command can reach. Separation
that the operating system enforces is what [ISOLATION.md](ISOLATION.md) describes: `isolation: container | user` for
an Orchestra worker, with `halo isolation` and `halo secrets`, a 3.5 lineup's or bio's opt-ins. 3.6 still ships that
code, and it is applied only where an Orchestra lane starts a worker whose 3.5 lineup or bio declares one; nothing
else 3.6 starts (a session, a workflow's step, a map's agent, a hand-out's worker) runs under it, and no run of it is
recorded for this release.

## Permissions: grammar, modes, and what "auto" means here

`permissions.py::PermissionEngine.decide(tool_name, tool_input, tool)` is
grammar and modes **only** -- the owner's explicit "no cyber blocks" decision:
there is no classifier, no destructive-command list, no protected-path
list, and no security-tool flagging anywhere in this engine or the tool
layer. `Tool.is_read_only`/`is_destructive` exist purely for the read-only
concurrency pool and a tool card's own display; the permission engine never
reads either one to gate or auto-deny anything.

`decide()`'s own order, every call, every mode:

1. A `deny` rule match → deny, always (checked before anything else, in
   every mode including `bypassPermissions`).
2. Not in `bypassPermissions`: an `ask` rule match → resolve as an ask
   (interactive: a real card; print mode: a clean deny naming what would
   have been asked, since there is no one to answer it).
3. `auto` or `bypassPermissions` mode, nothing denied/asked above → **allow
   outright**. This is the entire definition of "auto mode": allow
   everything not matched by the user's own explicit deny/ask rule. No
   other logic runs.
4. An `allow` rule match → allow; since 3.6.0.48 not for a Bash read outside that no rule of yours names (row below).
5. Otherwise, the **mode table** below decides.

| Category | `default` | `acceptEdits` | `plan` | `dontAsk` |
|---|---|---|---|---|
| Read inside a working dir | allow | allow | allow | allow |
| Read outside a working dir | ask | ask | ask | deny |
| Read-only Bash in a working dir (PowerShell has none: see "Everything else") | allow | allow | allow | allow |
| Read-only Bash outside a working dir, or on a path Halo cannot place (3.6.0.48) | ask | ask | ask | deny |
| A read tool (`read_tool`, below) | allow | allow | allow | allow |
| The web reads: WebFetch, WebSearch (`web_read`) | ask | ask | allow | deny |
| Edit/Write inside a working dir | ask | allow | deny | deny |
| Everything else | ask | ask | deny | deny |

(`auto` and `bypassPermissions` never consult this table at all -- step 3
above already resolved them.) The **read tools** (3.2.2.0 R4,
`READ_TOOL_NAMES` in permissions.py) are LS, BashOutput, ToolSearch, Skill,
knowledge_search, recall, ListMcpResourcesTool, ReadMcpResourceTool,
TaskList, and every MCP tool whose server marks it `readOnlyHint` in its
`tools/list` annotations (`McpTool.read_only`, kept in the per-server tools
cache too; a server that sends no annotations leaves its tools in
"Everything else"). Read, Glob and Grep keep their own path-aware rows. A handful of tools are categorized outside
this table entirely, in every mode: `TodoWrite`/`ToolSearch`, the task
board's `TaskCreate`/`TaskUpdate` and `SendUserMessage` (no side effects
requiring permission; `UNGATED_TOOL_NAMES`), `AskUserQuestion` (allowed
everywhere except `dontAsk`, where it errors instead of hanging),
`Agent`/`Task`/`Workflow` (`DELEGATE_TOOL_NAMES`: handing work to
sub-agents is never mode-gated -- each sub-agent's own permissions, the
depth-1 and the concurrency caps are the real guardrail; 3.6.0.0 R16 put
Workflow here, so `halo -p` runs it in the default mode; a deny or ask rule
written for `Agent` -- bare, `Task` or `Agent(<type>)` -- decides a Workflow
call the same way, and a bare `Agent` deny removes Workflow from the
catalog too; in plan mode a workflow on the Orchestra engine is refused by
the tool itself), and
`EnterPlanMode` in print mode (always allowed -- it only ever *narrows*
what happens next). tests/test_tool_modes.py pins every built-in tool's
row by mode. Plan mode additionally always allows
Write/Edit on exactly the one active plan file, regardless of the table
above.

**Grep and links (3.6.0.46).** Grep is rated by the folder it searches. Its built-in search (used when `rg` is not on
PATH) reads a file it finds there only when the file's real place, links and Windows junctions followed, is that
folder or a working folder: a file link or a junction that leads elsewhere is skipped, with no card and no denial, and
one that stays inside is searched. Before 3.6.0.46 it read what such a link or junction led to, wherever that was. To
search a file outside, give its path, or the link's, as Grep's `path`: that is a read outside the working folders.
Since 3.6.0.48 Glob lists a name only when its real place is in the folder it lists, in its pattern's root or in a
working folder: a name reached through a file link, a folder link or a junction that leads elsewhere is left out, and
one that stays inside is listed. A Glob whose `path` or pattern names the link itself is a read outside the working
folders, and once allowed it lists that folder. When `default`, `plan` or `acceptEdits` asks about a Read, Glob or
Grep outside the working folders whose path, with its `.` and `..` taken away by their words, leads through a link
elsewhere, the question's reason ends with `; <path> leads to <real place>` (3.6.0.48). With `rg` on PATH ripgrep does
the walk; that, and what the note leaves out, is in [KNOWN-LIMITS.md](KNOWN-LIMITS.md#security).

**Plan mode refuses writes in plain words** (3.2.2.0 R4). Its write check
runs after your deny and ask rules and before `allow` rules (an allow rule
for `Bash(npm:*)` does not let `npm install` run in plan mode): Edit/Write
outside the plan file, a Bash command that is not read-only, every
PowerShell command (with no read-only list for PowerShell, one that only
reads is refused too), and any tool in "Everything else" (an MCP tool
without `readOnlyHint` included) are refused with one text that says what
the call does and the way out:

    plan mode: Write writes; research with the read tools and the web, then call
    ExitPlanMode with the plan (Shift+Tab or /plan off leaves plan mode)

(`plan mode: this Bash command writes; ...` for Bash, the tool's own name
for the rest -- `plan_mode_refusal` in permissions.py). After your rules,
plan mode lets these reads through: Read/Glob/Grep and read-only Bash inside a working folder, the read tools
above, WebFetch and WebSearch; it asks about a Read, Glob, Grep or read-only Bash command outside the working
folders, as `default` does (refused where nobody can answer, as in print mode), refuses, as before, read-only
Bash wrapped in another command (`timeout 5 cat x.txt`) or fed by `xargs`, wherever it reads, and refuses a
PowerShell command even when it only reads. The model is told when plan
mode starts and ends, however it was switched (agent/mode_notice.py): the same note EnterPlanMode gives,
with the plan file's path, before the next model call after Shift+Tab,
`/plan on`, config or `--permission-mode plan`; "Plan mode is off:
implement the plan." after Shift+Tab, `/plan off` or the plan card's
approve; and each turn carries one line naming the current mode
(`permission mode: plan (read-only; call ExitPlanMode with the plan)`).

Rule grammar (`parse_rule`) matches Claude Code's own exactly: `Tool` (bare,
the whole tool), `Tool(content)` (exact/prefix/glob string, or a `path`
value for a path-taking tool, or `domain:` for WebFetch), `Bash(cmd:*)`-
style glob content with real shell-segment-aware matching (a read-only
allowlist recognizes common git/gh read subcommands so `git status`/`git
log`/etc. need no explicit rule, except, since 3.6.0.46, in the cases
[ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read) names),
`mcp__server`/`mcp__server__tool`/
`mcp__server__*`, `Agent(subagent_type)`, `Skill(name)`, and a
deny/ask-only `Tool(param:value)` form. Rules are assembled once per
session (`build_rules_from_settings`) from the merged settings chain (see
`docs/CONFIG.md`) plus `--allowedTools`/`--disallowedTools` plus a session's
own interactively-granted rules; only `deny`/`ask` rules from an *untrusted*
project/local settings layer survive -- an untrusted layer's own `allow`
entries are dropped before the engine is even built.

A `Read(path)` / `Edit(path)` deny rule also covers the shells: Bash's file
readers (`cat`, `grep -r`, `cp`, `< file`) and redirect-out targets, and
(3.3.14.0, `halo_harness/permissions_ps.py`) PowerShell's readers and writers:
`Get-Content` / `cat` / `gc` / `type`, `Select-String`, `Import-Csv`,
`Set-Content`, `Add-Content`, `Out-File`, `Clear-Content`, `New-Item`,
`Remove-Item`, `Copy-Item` / `Move-Item`, `>` / `>>` and `[IO.File]::*`, with
`cd` tracked per segment and the `\\?\` / `\\host\C$\` spellings normalised; a `Read(path)` ask rule asks for the same
readers, and since 3.6.0.48 an `Edit(path)` ask rule asks for the same writers (3.6.0.47 allowed `Set-Content .env x`
in `auto`). 3.4.1.2 (`permissions_bash_io.py`): Bash's `tee`, `cp`, `mv`, `install`, `ln`, `rm`, `unlink`, `shred`,
`truncate`, `dd of=`, `curl -o`, `wget -O` and `rsync` targets are checked against Edit deny, and the
sources of `mv`, `ln`, `dd if=` and `truncate -r` against Read deny; PowerShell adds `Tee-Object`, `Rename-Item`,
`Export-Clixml` / `Export-Csv`, `Format-Hex`, `Import-Clixml`, an item piped into a reader (`Get-Item .env |
Get-Content`), the `${C:\path}` variable form and `[IO.StreamReader]::new` / `New-Object IO.StreamWriter`.
Interpreters (`python -c`, `node -e`) stay out of scope: the engine does not read code.
Since 3.6.0.48 the rules meet more of Bash's readers and writers: [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md).

**Modes and the people they wait for (3.4.1.2).** A sub-agent's engine reads its mode clamped to its parent's current
one (`perm_clamp.py`): switching the main session to plan, or from auto to default, reaches every live and background
child at its next call, never raising one above its own. A mode change answers a parked card only when the card is
the mode table's own ask: a pack's, a hook's or an untrusted skill's ask stays up for you, and an untrusted skill's
commands run on your own allow on its card, nothing else.

Seven mode **names** exist (`default`/`manual` is a display alias for the
same mode, `acceptEdits`, `plan`, `dontAsk`, `auto`, `bypassPermissions`);
`Shift+Tab` cycles the first four of these in the TUI.

**`decide()`'s outcome is not the last word -- the user's own hooks still
run after it, in every mode.** `PreToolUse` (and, on an `ask` outcome,
`PermissionRequest`) fires for every call regardless of what `decide()` just
returned, including a call `auto`/`bypassPermissions` already allowed
outright -- a `PreToolUse` hook can still block the call, rewrite its input
(`decide()` is then re-run against the rewrite, so a rewritten call can't
silently dodge a rule that now matches it), or flip the decision itself. So
the precise, complete statement of what `auto` mode allows is: **everything
not matched by the user's own deny/ask rule *or* blocked by the user's own
hook** -- never a built-in judgment call, but a hook the user configured
themselves is exactly as much "the user's own rule" as a permission rule
is.

### Pack policy hooks: the gate before `decide()` (3.3.10.0 R2)

A pack's policy hook ([EXTENSION_API.md](EXTENSION_API.md#policy-hooks)) is the one more voice, and it speaks first:
`agent/loop.py _resolve_tool_call` calls `agent/policy_gate.py decide`, which asks every armed policy about the
call and takes the winner (deny over ask over allow) before the engine runs. The order, for one call:

1. **The armed pack policies** (`policy.armed(cwd)`: the pack runs here with `hooks` granted, `mode.json` arms the
   policy, its `when.modes` takes the mode; `when.tools` names the call). **deny** refuses the call with the pack's
   line (`policy: deny -- fence: outside the project (pack policy-fence, rule outside-project)`) and the engine is
   not asked; **ask** asks the engine too, and the call goes to the approval flow with the pack's line unless your
   own deny rule matched (deny wins); **allow**, or no policy asked, is the engine alone, exactly as before.
2. **`decide()`**: your deny / ask / allow rules and the mode table, above.
3. **PreToolUse**: a rewrite of the input runs 1 and 2 again on the new input; its allow never lifts a pack's ask.
4. On an ask, **PermissionRequest** (a rewrite runs 1 and 2 again), then the card or `--permission-prompt-tool`;
   a permission mode cycle while the card is up never answers a pack's ask.
5. The call runs; then a policy with `after: true` gives its post-call verdict (pass, redact, drop) **before** the
   PostToolUse hooks, so they, the model and the transcript see the redacted result.

The plan specials stay outside the engine as before; only a pack's deny gates them, like your deny rules. A
sub-agent's and an Orchestra worker's calls take the same path. The Governor is not on this path at all: it paces
model requests at the provider choke point (`providers/http.py`), never a tool call. With no pack armed step 1 is
`policy.armed()` returning an empty list and nothing else (no process, no row, the same `decide()` call count), so
the precise statement of what `auto` allows becomes: everything not matched by your own deny / ask rule, your own
hook, or the verdict of a pack policy you armed.

### A TaskStop that names nothing running (3.6.0.43)

TaskStop stops a background shell or a helper by its id (`task_id`, or `shell_id`). It is in "Everything else" in the
table above: asked in `default` and `acceptEdits`, refused in `plan` and `dontAsk`, and allowed in `auto` and
`bypassPermissions` (step 3 of `decide()`'s order). Where that ask has nobody to answer it, `agent/policy_gate.py`
(`_stops_nothing`, right after `decide()` and a run's command consent) allows a TaskStop that names nothing running.
The call then runs and stops nothing, and the model gets the tool's own error: `Either task_id or shell_id is
required`, or `Unknown shell_id/task_id 'done'. Known background shells: (none)` (the session's shells are named in
place of `(none)` when it has some). All three must hold:

- the decision is the mode table's own ask: no rule of yours matched the call, so a deny, ask or allow rule for
  TaskStop decides it as before;
- nobody could answer it: print mode refuses the mode's ask (`halo -p`, `halo workflows run` and `try`; a refusal is
  asked of no `PermissionRequest` hook and no prompt tool), or the session is not interactive, gets no live card from
  its parent (a helper of an interactive session, a background one included, can get one), and has no
  `PermissionRequest` hook (for any tool) and no `--permission-prompt-tool` (one with `--permission-prompts none`
  asks nobody). A workflow's step agent in Studio is such a session where your settings give it no
  `PermissionRequest` hook;
- it names nothing running: it has no id, an empty one or one that is not text, or the id is no job of the session's
  job registry (finished or not) and no entry of the helpers' task map the session sees (any entry, the run's own
  agents among them in a workflow run). A helper of an earlier process that only the session's folder still lists
  counts as nothing running: the tool loads it and answers with its own error, stopping nothing.

The allow's source is the mode, not consent. A pack's deny or ask and your PreToolUse hook still stand over it, as
over any allowed call. On 3.6.0.43 everything else was decided as before: a TaskStop that named a shell or helper of
the session, running or ended, was asked about, so where nobody could answer it was refused. Since 3.6.0.44 one that
names a background shell of the session is allowed there too (the next section); one that names a helper is still asked
about. Tested on stand-ins (`tests/test_policy_gate.py`, `tests/test_crew_flow_run.py`), and seen in two real runs on
3.6.0.43's tag (on Windows, driven by a script, with consent): from a terminal (`halo workflows run`) five TaskStop
calls of its coder and tester that named nothing running (`None`, `done`, `T1`) ran, each answered with the tool's own
error, and the receipt lists no refusal of them; from a press of Run it in Studio's page the Feed's last rows show two
of its coder (`complete`, `final`) answered the same way, and the receipt lists no refusal.

### A TaskStop that names a background shell (3.6.0.44)

A background shell is a job of the session's job registry (`agent/jobs.py`): a command that a Bash call started with
`run_in_background`, or one that Halo moved to the background when it reached its time limit or when you sent a message
while it ran. The tool's result then tells the model to use `TaskStop to stop it`. A helper shares its session's
registry, and so do the step agents of a workflow run. Where the mode's ask for a TaskStop has nobody to answer it,
`agent/policy_gate.py` (`_stops_a_shell`, right after `_stops_nothing`) allows one that names such a job, and the tool
stops the shell (`Stopped background job <id>.`; one that has ended it answers `Background job <id> already ...` and
stops nothing). All three must hold: the decision is the mode table's own ask (a deny, ask or allow rule of yours for
TaskStop decides it as before); nobody could answer it, as in the section above; and the id (`task_id`, else
`shell_id`) names a job of that registry, running or ended. That job may be one another agent of the session started: a
helper or a step agent that nobody can answer for stops a shell of the session's own agent, or of another step's agent,
as it stops one of its own (read in the code; the tests stop a shell of the calling agent's own session, none that
another agent started). A helper's task id is decided as before: asked about, so refused where nobody can answer. The
allow's source is the mode, not consent, and a pack's deny or ask and your PreToolUse hook still stand over it.

Why: the command that the shell runs was itself let run, by a rule of yours, your own answer, the mode or the run's
consent, and stopping it ends only what that command started. Before, such a call was refused where nobody could answer
and listed as blocking: twice in a real run on 3.6.0.43's tag (`rc3643/plan_5e_4b`, from a terminal, with consent), and
once in a real run of 3.6.0.44's code made before this change (`pre3644c/sitting_2026-12-26/A`, from Studio's Run it,
with consent), where the agent then ended two processes by their ids with a PowerShell command. Tested on stand-ins
(`tests/test_policy_gate.py`: the decision, and a session's loop that stops a real shell;
`tests/test_crew_flow_run.py`: a run whose command is moved to the background at its time limit and stopped by its
TaskStop). It ran in one real run on 3.6.0.44's tag (`rc3644/D`, from a terminal, on Windows, driven by a script,
with consent): a command of its tester that Halo had moved to the background at its 120-second limit was stopped by
the tester's TaskStop (`Stopped background job <id>.`), and the receipt lists no refusal of it.

## Hooks protocol

`hooks.py` implements Claude Code's hook protocol verbatim -- matcher +
`if`-rule filtering, five handler types run in parallel, and the
`Stop`/`SessionEnd` special cases -- with, again, no safety heuristics of
its own: a hook is entirely the user's own gate.

- **Handler types**: `command` (a shell command; `shell: "bash"` forces
  real bash even on POSIX, where the unmarked default is `/bin/sh`),
  `http` (a URL call), `mcp_tool` (calls a tool on a configured MCP
  server), `prompt` (a small-model call, template `$ARGUMENTS` → the JSON
  payload), `agent` (same as `prompt`, semantically -- both are
  "informational only" about which model runs it, always the session's
  small model).
- **A plugin's `${CLAUDE_PLUGIN_ROOT}`** (3.2.1.0 R4): a plugin's (or a
  pack's) `hooks/hooks.json` is filled per field. In a `command` hook's
  shell `command` the path goes in as the hook's shell reads it: forward
  slashes on Windows (Git Bash runs it, and would eat a backslash), quoted
  when it holds a space or another character the shell reads (bare:
  `sh ${CLAUDE_PLUGIN_ROOT}/run.sh` from `D:\Tools\My Packs\p` is
  `sh 'D:/Tools/My Packs/p'/run.sh`; on Linux from `/opt/packs/p` it is
  `sh /opt/packs/p/run.sh`), and escaped instead inside the command's own
  `"..."` or `'...'`. `shell: "powershell"` gets the path as it is, but since 3.6.0.48 a path with a character
  PowerShell reads goes in as `${env:CLAUDE_PLUGIN_ROOT}` ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#security)). The exec
  form's `args` (no shell), every other field and the child's `CLAUDE_PLUGIN_ROOT` env var get the path as it is.
  Both forms run on every platform; the exec form is the recommended one (`packs/interpreter.py` `expand_hook`).
- **Matcher**: omitted/`""`/`"*"` → matches everything; a
  `^[A-Za-z0-9_,|-]*$`-shaped string → an exact name list split on `,`/`|`;
  anything else → an unanchored regex (an invalid one skips that hook with
  a logged warning, never crashes).
- **`if`**: reuses `permissions.py`'s own rule grammar/matching, so a
  hook's own conditional gate is the identical syntax to a `settings.json`
  permission rule.
- **Events actually fired**: `SessionStart`/`SessionEnd`,
  `UserPromptSubmit`, `PreToolUse`/`PostToolUse`(`Failure`),
  `PostToolBatch`, `PermissionRequest`/`PermissionDenied`,
  `Stop`/`SubagentStart`/`SubagentStop`, `PreCompact`/`PostCompact`, and (W4a/
  W5) `TaskCreated`/`TaskCompleted`, `FileChanged`, `CwdChanged`,
  `DirectoryAdded`, `ConfigChange`, `InstructionsLoaded`, `MessageDisplay`,
  `Setup`, `WorktreeCreated`/`WorktreeRemoved`,
  `PreModelSwitch`/`PostModelSwitch`, `UserPromptExpansion`, `StopFailure`.
  A configured hook for an event Claude Code also defines but this build
  doesn't fire yet (`ElicitationRequest`, `ElicitationResponse` --
  `hooks.NOT_EMITTED_V1`'s full set) parses fine and is silently never
  triggered, rather than erroring.
- **Combining outcomes**: several hooks matching the same event run
  concurrently; their outcomes combine as `deny > defer > ask > allow` for
  the permission decision, `additional_context` concatenated, the *last*
  `updated_input`/`set_mode` wins (well-defined since result order follows
  match order, not completion order).
- **`Stop`/`SubagentStop`**: a consecutive-block cap
  (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`, default 8) force-ends the turn with an
  explanatory system message once a hook has blocked that many times in a
  row, so a misbehaving Stop hook can never wedge a session forever.
- **`SessionEnd`**: a real time budget (default 1.5s, raised to the largest
  matched hook's own `timeout` up to a 60s cap, or
  `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS` outright) -- every matched hook
  runs concurrently within that one shared window, never sequentially.
- **Child environment**: every hook subprocess gets `tool_child_env()`-
  stripped env (no provider API keys) plus `CLAUDE_PROJECT_DIR`/
  `CLAUDE_PLUGIN_ROOT`/`CLAUDE_EFFORT`/`CLAUDE_ENV_FILE` (for the four
  events whose whole point is exporting more env for later Bash calls to
  pick up: `SessionStart`, and three not-yet-emitted events it's ready for).

## MCP: scopes, lazy start, cache, plugin servers

`mcp/manager.py::resolve_server_configs()` assembles the final `{name:
McpServerConfig}` map, first-name-wins, in this exact order: `managed-
mcp.json` (if present at all, **exclusive** -- every other source is
skipped) → else `--mcp-config` (repeatable) and this run's own `--chrome`/
`--playwright` dynamic entries, same precedence tier → (stop here under
`--strict-mcp-config`) → local `projects[cwd].mcpServers` in
`~/.claude.json` → `<cwd>/.mcp.json` (subject to `.mcp.json`-server-only
approval/`disabledMcpjsonServers`) → user `mcpServers` in `~/.claude.json`
→ installed-plugin-provided servers (lowest precedence). Managed
`allowedMcpServers`/`deniedMcpServers` and a project's own
`disabledMcpServers` (no "json") are applied last, on every path,
regardless of which tier a name came from. Every surviving entry then gets
`${VAR}`/`${VAR:-default}` expansion against the session's effective
environment.

**Lazy by default** (H13): a server connects only the first time one of its tools is actually called, or when `/mcp`
explicitly reconnects it -- `alwaysLoad` servers and one marked `"mcpLazy": false` (per-server, or globally via a
top-level `"mcpLazy": false` in `settings.json`) connect eagerly at session start instead. A per-server cache under
`~/.halo/mcp/tools-cache/<server>.json`, keyed by a hash of the server's own identity-relevant config fields
(command/args/env/url/ headers -- never `cwd`/`timeout`/scope, which don't change what `tools/list` returns), keeps a
lazy server's tool names/descriptions known -- and therefore searchable/preloadable by `ToolSearch` -- with **zero
live connections**. A cache hit seeds a `"cached"` handle state directly; a miss (first run, or the identity-relevant
config changed) connects that server for real, once, to learn its tools and write the cache. Every server needing a
real first-time connect does so **concurrently**, one shared timeout window for the whole batch, never one-at-a-time.

Handle states: `pending` → `pending_approval` (an unapproved `.mcp.json` server) → `cached` → `connecting` →
`connected` | `failed` | `needs_auth` | `closed`. The status bar's "MCP n/m" counts only real connections, so a fresh
session with several lazy servers typically starts at "MCP 0/m" and climbs as tools are actually used.

Plugin-provided servers (`config/plugins.py`) are discovered from
`~/.claude/plugins/installed_plugins.json` (both the V1 single-dict and the
real V2 per-scope-array manifest shapes), each plugin's own `.mcp.json` or
`.claude-plugin/plugin.json`, with `${CLAUDE_PLUGIN_ROOT}` expanded to that
one plugin's own install directory. A discovered plugin server is named
`plugin_<plugin>_<server>` on the wire (`mcp__plugin_<plugin>_<server>__
<tool>`), sanitized the same way any other server name is -- nothing
downstream needs to know a tool came from a plugin at all.
