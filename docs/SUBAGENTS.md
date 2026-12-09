# Sub-agent visibility and scale

Read this when you watch or limit sub-agents: the tasks panel, concurrency and depth.

Halo 2.0.2 round 3 (brief C): the tasks panel (`/tasks`, Ctrl+T), the
`agents.max_concurrent`/`agents.max_depth` config knobs, the Agent tool's
`count`/`batch` parameters, and the shared task board (`TaskCreate`/
`TaskUpdate`/`TaskList`). Builds on [ROLES.md](ROLES.md) (per-role model/
effort). Verified against
`halo_harness/agent/subagent.py`, `halo_harness/tui/dialogs/tasks.py`,
`halo_harness/tools/task_board.py`, `halo_harness/tools/agent.py`, and
`halo_harness/tui/widgets/statusbar.py`.

## The tasks panel

`/tasks` and Ctrl+T open a full-height panel with two tabs (`Tab`
switches between them):

- **Agents** -- every running, queued, background and finished sub-agent
  (and background Bash job) of this session: role, model,
  status, elapsed time, tool-call count and cost so far. A sub-agent's
  own descendants are indented under their parent. A finished agent
  stays listed for the rest of the session, with its final status
  (`done`/`error`) and result.
- **Board** -- the shared task board (see below).

| Key | Does |
|---|---|
| `Tab` | switch between the Agents and Board tabs |
| `Enter` (Agents tab) | open a live transcript viewer of the highlighted agent |
| `Ctrl+T` / `Esc` | close the panel |

Refreshes once a second for as long as it stays open. Data comes
straight off disk (`subagents/agent-<id>.meta.json` + each child's own
`agent-<id>.jsonl`), so it is correct even right after a `-c` resume,
before a single new turn has run.

### The transcript viewer

Enter on an agent row opens a live, follow-mode reader of that agent's
own `subagents/agent-<id>.jsonl` (one entry per model/tool event,
polled every second while open):

| Key | Does |
|---|---|
| `PgUp` / `PgDn` | scroll (PgUp turns off follow mode, so a live-growing log doesn't yank the view back down mid-read) |
| `o` | open the full, untruncated log in the same pager a tool card's own `o` uses |
| `Esc` | back to the tasks panel |

### The status bar

`agents N` (the count of sub-agents currently *running* -- a queued
fan-out job doesn't count until it actually starts) appears next to
`needs you` whenever N > 0, and is omitted entirely at 0, same
convention as every other optional segment.

## Scale: config and the concurrency queue

| Key | Default | Meaning |
|---|---|---|
| `agents.max_concurrent` | 4 | how many sub-agents one call/turn may run at once; any positive integer. A lineup's `delegation.max_parallel` overrides this for every member under that team. |
| `agents.max_depth` | 1 | how many levels of delegation are allowed; 1-3. A lineup's `delegation.max_depth` overrides this (unclamped). |
| `agents.max_minutes` | 60 | the minutes one sub-agent may run before Halo stops it; 0: no limit ([below](#when-a-helper-fails-or-runs-too-long)). |

`halo config set agents.max_concurrent 8` / `halo config set
agents.max_depth 2` (or `/config agents.max_concurrent=8`). Beyond the
concurrency cap, a spawn (a separate Agent tool_use block in one turn,
or a `count`/`batch` job -- see below) **queues**: the tasks panel shows
it as `queued` immediately (a `subagent_queued` event fires for every
job up front, in spawn order, before the pool has even looked at any of
them) and it **starts as a slot frees**, in the order it was spawned.

The cap is **session-wide**, not per-call:
two separate `count`/`batch` calls in the same turn, or a nested
delegation chain, share the SAME counter, so they can never multiply
past the configured limit between them. The counter is also
**resizable** -- the limit is re-read from `agents.max_concurrent` (or
the lineup's own override) at every single spawn, not fixed once when the
session started, so a config change made mid-session (`/config`, or
`/setup`) applies starting with the very next spawn rather than only
the next session. A parent that is itself waiting on its own children
gives its slot back for the duration of that wait, and each child takes
a real slot of its own -- without this, a cap smaller than the nesting
depth (e.g. `agents.max_concurrent: 1` with a parent delegating to a
child that delegates again) would deadlock: the parent would block
holding its slot while waiting for a child that can never acquire one.

## `count` / `batch`: several sub-agents in one Agent-tool call

The Agent tool accepts two extra, mutually-exclusive parameters:

- **`count`** (integer): spawns that many identical copies of `prompt`.
- **`batch`** (a list of `{prompt, role?, model?, effort?, description?}`
  objects): spawns one sub-agent per entry, each with its own prompt and
  optional per-item overrides (falling back to the call's own top-level
  `role`/`model`/`effort` when an item omits one).

Either way, the parent **waits on every child** and gets back **one
combined result**: one `<task_result>` section per child, in SPAWN
order (never completion order -- a slow 2nd job never reshuffles a fast
5th one ahead of it). Concurrency is capped exactly like several
separate Agent calls in one turn already are (`agents.max_concurrent`,
above). `count`/`batch` cannot be combined with `run_in_background` --
the parent is already waiting on every child, so there is nothing left
for backgrounding to do.

The orchestrator's own system prompt (the Agent tool's own guidance
line, drawn from its `description`) tells the model it may spawn
several agents in one call this way, and that `/tasks` shows them.

## Halo's record in every hand-back (3.6.0.37)

When a helper hands back, the first line inside its `<task_result>` is written by Halo, not by the helper. It is read
from the helper's own record (`agent-<id>.evidence.json` beside its transcript, written as it ended):

```
[Halo's record: tests: `python -m pytest -q` exit 0, 12 passed · written: src/a.py, b.py (+40 -3)]
```

- **tests**: the last three test runs among its shell calls, each with its exit code and the counts the command
  printed (then "and N more"); "exit not known" when the call timed out, was stopped or cut; "tests: none run".
- **written**: the first three files it wrote (then "and N more"), with the lines added and removed when git counted
  them, else "(line counts not known)"; "written: no file".
- "over its N runs" when the helper was given more than one prompt (a resume with `task_id`, an acceptance retry):
  the record covers them all. "[Halo's record: not known -- the record of its calls could not be read]" when no
  record could be written or read.

Every hand-back carries it: a foreground result, a background helper's notice, a resume and each section of a
`count`/`batch` result. When the combined `count`/`batch` result is cut to 30,000 characters, the line of each section
whose start was cut follows the cut text as `child i/n (task_id=...): [Halo's record: ...]`. The line is never shown
to a program that reads the helper's words: `/review`, a workflow step's next step and its checks, and a map chain's
next hop read the hand-back without it. The terminal's "sub-agent finished" note shows it as its second line, and
Studio's sheet on the map shows it under the helper's Last said. What it cannot say:
[KNOWN-LIMITS.md](KNOWN-LIMITS.md).

## When a helper fails or runs too long

Halo 3.6.0.37. The same rule holds for every way a helper runs: in the foreground, in the background, a resume
(`task_id`) and each child of `count`/`batch`.

- **Time limit**: `agents.max_minutes` (default 60, `0` = no limit; Settings -> Agents and roles, Helper time
  limit). A helper past it makes no further model call and runs no further tool call; the calls it had planned read
  `not run: the helper's time limit (60 minutes) ran out`. A background helper whose running call goes on for a
  minute past the limit is stopped as TaskStop stops it. The limit counts the time a helper runs: while it is paused
  from Studio, or waits for your answer to a permission card, a question or a plan, its clock stands still.
- **Retried once**: a helper that crashed (an error out of its run, or a model call that failed for a passing cause:
  a rate limit, a closed stream, an empty or malformed answer, a provider failure) or whose time limit ran out is
  resumed once, the same helper with its transcript, with a fresh limit and this one turn:
  `Halo: your run ended (it crashed: RuntimeError: x). Continue the task and hand back your result.`
  Main then reads, first inside the `<task_result>`, before Halo's record:
  `[Halo retried this helper once: its first run crashed (RuntimeError: x)]`, or, when the retry ended the same way,
  `[Halo retried this helper once; the retry also ended: its time limit of 60 minutes ran out]` (an error result
  when it crashed). A helper that still crashed ends like any other: its record, its outcome, its meta and its end
  event are written, and a background helper's notice comes.
- **Never retried**: the turn limit, a prompt a hook blocked, Esc, a stop from Studio, TaskStop, and a helper whose
  calls were refused. One retry in all: a card's acceptance retry runs only when Halo's did not, and the other way
  round (then the answer is returned marked `not sent back: Halo's one retry was already used`).
- **Refused calls**: Halo does not retry the helper; main reads (not as an error)
  `[3 calls of this helper were refused: Bash (rm -rf build), Write (src/x.py), Bash (curl ...). Halo did not retry
  it. Ask the person what to do before you try this again.]` (three shown, each cut at 60 characters), and you see
  one line in the terminal and in Studio's Session feed: `↳ helper <name>: 3 calls refused; Halo did not retry it`.
  Main's turn goes on. `/review`, a workflow step and a map chain read the helper's words without these lines.

## A hand-off's contract: files, checks, a test, limits (3.6.0.37)

An `Agent` call may carry five optional fields; a call with none of them runs exactly as before.

- `files` (at most 50 paths) and `acceptance` (at most 10 checks): the helper is told them after its task, in the
  words a hand-out to a local model uses, and is asked to end its answer with one JSON line answering each check.
- `max_turns` (1 to 40) and `max_minutes` (1 to 60, never above `agents.max_minutes`): its limits, also told to it.
- `test`: a command Halo runs in the helper's folder after it hands back. It is decided exactly as a Bash call of
  that helper (its rules and mode, pack policies, PreToolUse and PermissionRequest hooks): an allow runs it through
  the Bash tool, at most 120 seconds, PostToolUse fired; an ask or a deny does not run it, and no card is shown. A
  hook that rewrites the command (PreToolUse or PermissionRequest) counts as an ask: neither command is run. After
  a stop (Esc, TaskStop, a stop from Studio) the command is neither decided nor run, and no hook is asked.

Halo's record then says what Halo ran and what the helper itself answered (its words, never called checked):
``· check: Halo ran `npm test` after the hand-back: exit 1 · its own answers: 1 yes, 1 no``, or
``· check `npm test`: not checked (as this helper's Bash call it would ask)`` (or `(the helper was stopped)`, or
`(the command could not start: <why>)` when the Bash tool never launched it). The command's exit code and last 12
lines are kept in the helper's `agent-<id>.evidence.json` (`test_run`); its output never reaches main. A value of a
wrong kind is left out with one line first in the result (`[Halo ran this helper without max_turns (not a whole
number)]`) and the helper runs; a longer list is cut to its cap and a number outside its range is clamped. A limit
sent as a string of digits (`"5"`) is read as that number. `count` children all take the fields; `batch` items do
not; on a map chain only the first hop gets them. A local (lean) session's copy of the Agent tool does not have the
fields.

## A helper and an MCP server's tools

A helper may use every tool its parent may use when the helper starts, an MCP server's tools included, within its own
`tools:` line: `tools: Read` gets no MCP tool, `tools: Read, mcp__<server>__*` gets that server's tools and no other
server's. A deny rule or `--disallowedTools` holds for a helper as for main; nothing widens a helper beyond its parent.
The helper finds a deferred tool with `ToolSearch`, or has it at once when the tool or its server says `alwaysLoad`. A
server that connects after the session started is found too, and a lazy server a helper starts reaches main as well. A
tool main loads later does not reach a helper already running.

A helper that started before a server connected (the terminal connects its servers behind the first paint, and a
stdio server starts slower on Windows) finds that server's tools with `ToolSearch`: its search looks at what main can
find at that moment, within the helper's own `tools:` line, and loads what it asked for. Such a tool is not pushed into
the running helper, `alwaysLoad` or not, so a direct call before the search answers "Unknown tool
'mcp__<server>__<tool>'. If this is a real MCP tool that just isn't loaded in this conversation yet, call ToolSearch
with query "select:mcp__<server>__<tool>" to load it, then call it again". A helper started after the server connected
has its `alwaysLoad` tools at once. The terminal says when its servers are in: "mcp: {n} server(s) connected".

The one gap: a helper whose `tools:` names only `mcp__<server>__*` tools (no `ToolSearch`) gets `ToolSearch` only when
it has a deferred tool at its start, so a lazy server nobody has started yet stays out of its reach (as it does for a
main session started with `--tools` that leaves `ToolSearch` out).

## The shared task board

`TaskCreate`/`TaskUpdate`/`TaskList` -- a small JSON-backed TODO list at
`~/.halo/sessions/<session-id>/tasks.json`, shared by every sub-agent of
the SAME session (however deeply nested) through the exact same file,
so a lead can hand out work and its sub-agents can claim
and report on it:

| Field | Meaning |
|---|---|
| `id` | the task's own id (returned by `TaskCreate`) |
| `title` | a short description |
| `status` | `open` \| `claimed` \| `done` \| `blocked` |
| `owner` | free text (the claiming agent's own name/title -- nothing tracks "who am I" automatically; the caller supplies it) |
| `notes` | free text, settable at any time |
| `result` | a free-text pointer to the outcome (a file path, a one-line summary, ...) |
| `kind` | Halo 2.0.2 round 7: `"task"` (default) or `"goal"` -- a run's own goal |
| `parent` | Halo 2.0.2 round 7: another task's own id this one works toward, optional |

`TaskCreate(title, notes?, parent?)` adds an `open` task (Round 7:
`parent` links it under another task, typically a run's own goal,
so `/tasks`' board tab can show goal -> tasks -> results instead of a
flat list). `TaskUpdate(id, status?, owner?, notes?, result?)` updates
one -- claiming (`status: "claimed"`) **requires `owner`** and is
**refused** if the task isn't currently `open`, under the same
process-wide lock every read-modify-write cycle takes: this is an
**atomic task checkout** -- two agents racing to claim the same task
resolve to exactly one winner, never a lost update or a double-claim.
`TaskList()` prints every task, any status. This is distinct from
`TodoWrite` (one model's own private, whole-list-replacing todos) -- the
task board is shared and additive.

This is the SAME board the tasks panel's own "Board" tab shows live.


## The live agent tree and what Studio can do to an agent

Halo 3.0.5.0 (round R1): every sub-agent at every depth is something
you can list, watch, steer, pause and stop, from Studio, from `halo remote`
or over the control socket ([REMOTE.md](REMOTE.md#agent-level-commands-3050)
has the wire). Verified against
`halo_harness/agent/agent_registry.py`, `agent_observe.py`, `agent_hooks.py`,
`agent_inbox.py`, `agent_transcript.py` and `halo_harness/remote/agent_control.py`.

**The tree.** Each session keeps a live tree of its agents: the main agent is
the root (`main`); every Agent/Task call, count/batch job, team
member and background sub-agent registers under the agent that spawned it the
moment it is built (a queued fan-out job as soon as it is minted), and the
session's background Bash jobs are leaves under main (`job:<id>`). A row has
`agent_id, parent, name, role, bio, lineup, model, kind, task` (the first line
of what it was asked), `since, state` (`queued`, `running`, `waiting` on a
card, `paused`, `done`, `failed`, `stopped`), `turns` (its model calls),
`cost_usd, current` (the tool in flight with one line of its arguments, or
`thinking`), `last_text` (the last 200 characters it wrote) and `transcript`
(its own `subagents/agent-<id>.jsonl`). `/agents live` prints it in the TUI;
`halo remote agents <session>` from any terminal; `agent_tail` reads one
agent's transcript as entries (its prompt, text, reasoning, tool calls and
results, the agents it spawned, its hand-back, and the commands it received).

**Steer.** A steer is delivered to THAT agent, not to main:

- `nudge` (the default): the note goes to the agent's inbox and is applied
  right before its next model call, as a user-role note `[steer from
  Studio] <text>`, through the path a typed steer takes (UserPromptSubmit
  hooks run on it). The tool calls already planned this round still run.
- `redirect`: the same, and the rest of the agent's current tool round is
  left unrun (`not run: redirected from Studio`), so its next model
  call starts from the note: `Redirect: the rest of your current task is
  replaced. Your task is now: <text>`. Its `task` in the tree becomes the
  note's first line. A round the agent planned after it read the note is not
  cut.
- For the main agent a steer is today's steer (the text steers the turn in
  flight, or starts the next one).
- A finished agent takes no steer.

**Stop.** `agent_stop` stops that agent and every agent under it at their
next tool boundary: the flag is checked before every tool call and before
every model call, so a model call already streaming finishes first and a
running tool call finishes too. The calls it had not started are answered
`not run: stopped from Studio`. Its parent receives the ordinary
hand-back, shaped `stopped from Studio: <reason>` followed by what the
agent had written so far, and carries on with its own turn (a stopped child
is not sent back for an acceptance retry). For the main agent a stop is the
turn-level interrupt. A background Bash job is killed.

**Pause and resume.** `pause` holds an agent and its subtree (or, without an
agent id, every agent of the session) at the next tool boundary until
`resume`; its state reads `paused` meanwhile, and a stop, a shutdown or Esc
end the hold too. `shutdown` ends every agent at its next boundary and then
closes the session.

**What the parent sees.** One line in its own transcript for a steer, stop or
pause (`<agent> steered from Studio: <first 80 characters>`, `...
stopped from Studio: <reason>`, `... paused from Studio`, once
per pause), the same line in the TUI, and for a stop the hand-back above as
the Agent tool's result. The agent's own transcript records every command
(`cmd`, `via`; no user or host name).

**What a steer never does.** It is a user-role note like any typed steer:
it never widens a permission, approves or answers a card, changes an
Orchestra claim or skips a gate (an approval gate, a pipeline gate, a
budget). The owner's permission engine still decides every tool call the
agent makes, exactly as before; `by` is a label naming who sent it.

## When background work finishes while the session is idle (Halo 3.4.1.3)

A background sub-agent (`run_in_background`) or Bash job that finishes while no turn runs no longer waits for your next
message to be noticed (`halo_harness/agent/bg_pickup.py`). At once, with no model call: one line in the transcript
(`◼ background work finished: job build the docs -- exit 0 -- Halo picks it up in a few seconds, no message needed`),
the same on the status bar, and on Studio a `background_done` row in Attention (Session's Attention, the glance, the
browser alert: [STUDIO-live.md](STUDIO-live.md#the-alert)). Then the main agent takes a turn **by itself**
(`↻ Halo picks up the finished background work (no message from you)`): it reads the results under the status-notice
frame, which tells the model the block is not from you, and reports them or carries on. That turn has no message of
yours in the log (a `bg_turn` meta node marks it).

- Finishes that land within a few seconds of each other (`WINDOW_S`, 3 s) are one turn.
- Never while you type: with text in the TUI's input box, or an ask open, the turn waits until you send or clear it
  (a sent message reads the results with your words, as before).
- At most `background.self_turns` (default 3) such turns in a row with no message from you; the session's spend cap
  (a lineup's budget, a paused session) stops them too. When either stops one, one line says so; your next message
  reads the results and starts the count over.
- `background.when_done` (Settings -> Steer and turn): `continue` (the default, all of the above), `tell` (the line,
  the status bar and the Studio row only; your next message reads it), `wait` (nothing until your next message, the
  behaviour before 3.4.1.3).
- A finish while a turn runs, `-p` and the other headless runs are unchanged: the next turn reads it.
