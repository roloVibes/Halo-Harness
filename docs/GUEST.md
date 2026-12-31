# Halo for another harness: Claude Code, and other MCP clients

Read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude Code through the plugin was run for real on 3.6.0.30, 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, a script was the client in other real runs, other MCP clients are tested on stand-ins only): the one MCP server and its two ways in, what Studio shows of a Claude Code session (watch only) and of a client of `halo mcp serve`, how a bounded task is handed to your own local models, and a five-minute check you run yourself.

Halo is used in two ways. In **Native Mode** Halo is the orchestrator: you work in a Halo session (the terminal or
Studio) and its main hands work to its agents. In **Companion Mode** another harness (Claude Code, or another program
that speaks MCP) is the orchestrator and hands authorized, bounded work to Halo through Halo's MCP server, and Studio
shows that work. These are two words for how you work, not two apps and not a setting: the same Halo does both.
Claude Code through the plugin was run for real on 3.6.0.30, and on 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44 on
Windows, each installed from its tag (Claude Code in print mode, driven by a script, not by a person; on 3.6.0.44
twice, on its tag and again before 3.6.0.45's tag). A script of the builder's was the client in other real runs,
among them, on
3.6.0.38's code before its tag, `halo mcp serve` (`halo_capabilities` and `halo_models`) and two hand-outs to a real
local model, with the Steward's model on a second machine. Other MCP clients are tested on stand-ins only.

## One server, two ways in

Halo has one MCP server for another harness. It talks over its input and output and ends when its client ends it. It
opens no network port: with hand-outs off it opens no socket; with them on, its one listening socket is the loopback
control socket every Halo session opens (Studio reads the session through it), and each worker opens its own. Two ways
start it, and both give the same six tools, the same jobs and the same worker (what it is given and refused: "A sealed
run", below; tested on stand-ins, and run for real as said above):

- **Claude Code's plugin** (`halo guest install`, below). It starts the server for each Claude Code session and adds
  what only the plugin can: Studio shows that Claude Code session's own agents, their tools, its plan and objective.
- **`halo mcp serve`**, for MCP clients (tested on stand-ins; run for real only with a script as its client, on 3.6.0.38's code before its tag): add it the way that client adds a stdio server (for Claude Code without
  the plugin: `claude mcp add halo -- halo mcp serve`). No plugin, no hooks. With the plugin installed, do not also add
  `halo mcp serve` to the same Claude Code: you would get the tools twice.

The tools: `halo_capabilities` always; `halo_models`, `halo_hand_out`, `halo_job`, `halo_job_result` and `halo_job_stop`
once you turn hand-outs on (below). With hand-outs off only `halo_capabilities` is listed, and a call of one of those
five answers one line that says how to turn them on. Nothing else is offered: no session of yours, no workflow, no
setting, no control of Studio.

**What a client without the plugin gets, and does not get.** While hand-outs are on, Studio lists its session, named by the client's own name
(the one it gives when it connects; "MCP client" when it gives none; "Claude Code" only when it says so), with
**watch only** beside it, and draws each hand-out as a row under its main, with its model and step; that row's Stop
works, and its turns and tokens show in Session ("Where Studio shows them", below; tested on stand-ins). Studio does
**not** show the client's own agents, their tools, its plan or its objective: only the Claude Code plugin's hooks give
those. Halo does not know the cost or tokens of the client's own work.

**`halo_capabilities`** is the description of this installation now, in a form a program reads (contract
`halo-mcp/1`): whether hand-outs are on and how you turn them on, the execution policies (one in this release:
`local`, your own local models, on exactly when hand-outs are on; a request that names any other is refused with one
line), the modes and what a worker may do in each, the restrictions and the caps the code enforces, each capability
with whether it is available now and how far it is proven (`tested`: automated tests on stand-ins only; `validated`:
run for real and recorded, with the record's date, system and what was run; `not available`), which of your model hosts
answer now (each read once, and none while hand-outs are off) and what Studio shows of this client. It starts nothing.

## Claude Code's session in Studio (watch only)

With the plugin, Halo shows a Claude Code session in Studio's Session section, as one more session with its agent
blocks: the main agent, its sub-agents, the tool each one runs, the plan and the objective. It is **watch only**:
nothing is typed into the session from Studio and nothing steers it. You stay inside Claude Code.

## Turn it on

```
halo guest install
```

This writes a small Claude Code plugin folder under Halo's own folder (`~/.halo/guest-plugin`) and prints the
Claude Code commands that add and turn it on. Halo runs none of them; you run them yourself:

```
claude plugin marketplace add "<the folder it printed>"
claude plugin install halo-guest@halo-local
claude plugin enable halo-guest@halo-local --scope user
```

The plugin is installed switched off (`defaultEnabled: false`), so the third command is the one that turns it on.
`--scope user`: without it Claude Code takes the scope from the folder the command is run in, so the plugin would be
on only there.
From the next Claude Code session on, Studio lists it. `halo guest status` says whether a session is shown now, and
`halo doctor` has a row for it.

## Turn it off

```
claude plugin disable halo-guest@halo-local --scope user
```

To remove it: `halo guest uninstall` removes the folder and prints the commands that remove the plugin from Claude
Code (`claude plugin uninstall halo-guest@halo-local --scope user`, `claude plugin marketplace remove halo-local`).

Turn the plugin off in Claude Code before you remove Halo: Claude Code keeps its own copy of the plugin, and with
Halo gone that copy starts a Python that is no longer there (Claude Code then shows a hook error and a failed tool
server).

`halo update` ends the bridge as it ends Halo's other processes, and says so first in one line: the Claude Code
session itself keeps running, and its view in Studio comes back when that session reconnects its tool servers or at
its next start (`halo update --check` says the same line as what would happen and ends nothing).

## What Studio shows

- The session is listed like any other, named **Claude Code** with **watch only** beside it.
- Main's block and one block per sub-agent, each with the tool it runs now. A sub-agent's goal is the description
  of the Agent call that started it. Claude Code does not say which call started which sub-agent, and its hooks
  can arrive out of order, so Halo gives a goal only when that call is the one call of its kind waiting and no other
  call or sub-agent of that kind comes within two seconds of it; otherwise the card says **goal not known** (a goal
  shown and then joined within those two seconds by another of its kind goes back to **goal not known**).
- Wherever the session's name shows (Live, the Map, the agent cards) it reads **Claude Code · watch only**; an
  agent's cost reads **not known**, and its Pause, Stop, Steer and Take over are off.
- The objective (the first line of your latest prompt of four words or more) and the plan, from Claude Code's to-do
  list or its task events. On newer models Claude Code keeps no to-do list unless you turn its to-do tools on (its
  tools reference, https://code.claude.com/docs/en/tools-reference : `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`); without one
  the plan chip says "no plan yet", as for any session. Halo changes no setting of Claude Code's.
- Cost and tokens read **not known**: Claude Code keeps its own count, and Halo does not read it. A hand-out Halo runs
  for the session is Halo's own: its numbers show (Hand-outs, "Where Studio shows them", below).
- There is no Prompt box for it; Steer and Screenshot are off. Anything that would send into the session (a steer, a
  stop, an answer, a command) answers "watch only".

## What is read, and what is kept

Claude Code runs the plugin's hook for these events: SessionStart, UserPromptSubmit, PreToolUse, PostToolUse,
PostToolUseFailure, SubagentStart, SubagentStop, TaskCreated, TaskCompleted, Notification, Stop, StopFailure,
PreCompact, SessionEnd. The hook keeps only the documented fields it needs, cut to size, and this is all of it:

- a tool's name, its id and its input as one line of at most 300 characters (a to-do list as its steps, an Agent call
  as its description, type and the first line of its prompt), its response or error cut to 2 KB, whether it was interrupted, how long it took;
- a prompt's first 200 characters;
- the last reply of a turn (Stop) and of each sub-agent (SubagentStop), cut to 2 KB; a failed turn's error and its
  details (200 characters);
- a notification's text and title (200 characters each) and its type;
- a task's id, its subject and its description (200 characters each);
- the session's title (200 characters), how it started (startup, resume, clear), its model, why it ended, what
  started a compaction;
- on every line: the session id, the folder, a sub-agent's id and type, and a time stamp.

It does not keep the transcript's path, and Halo never reads the transcript file.

While the session lives, these lines sit in one spool file under Halo's run folder (`~/.halo/run/guest/`, readable
by you alone), with the session's registry row. When the session ends, both are removed. A bridge ended hard (`halo
update`'s stop on Windows, a closed console, a killed process) cannot remove them: from then on the hook writes
nothing there (the mark beside the spool names its bridge by its process id and start time, and the hook checks
that this bridge still runs), so the file never grows, and it is removed at the next of these: `halo update` right
after its stops, `halo guest status`, `halo guest uninstall`, `halo doctor`, a Studio start, a bridge's start.
Halo keeps no log of a Claude Code session; Claude Code keeps its own.

Halo reads, stores and forwards nothing of your Claude login, sets none of its variables and points nothing of
Claude Code at Halo. It starts nothing of Claude Code's. The hook always exits at once with nothing on its output,
so it can never slow or stop Claude Code. Nothing leaves your machine and no new port is opened: the bridge opens
the same loopback control socket every Halo session opens.

## How it works

- The hook (`note.py`, standard library only) appends one line to the spool of its own Claude Code process. With no
  bridge up, or when the bridge its mark names no longer runs, it writes nothing. The spool never passes 4 MB.
- What a hook costs: each tool call starts it twice (before and after the call); each start is one short Python
  process (on Windows two, a launcher and the interpreter, and it reads the process list once) that checks its
  bridge and appends one line. Claude Code runs it in the background and does not wait for it, and it ends itself
  within a second.
- The bridge (`halo guest serve`) is the plugin's way into the one server: Claude Code starts it as its own child, it
  offers the tools above, and it ends when Claude Code ends it. It turns the lines into the session's agent blocks
  and is listed for Studio exactly as a Halo session is.

## What Claude Code does not document, and what Halo does then

- **Which process the hook's parent is.** Halo matches a hook to its bridge by Claude Code's process id (the parent
  of both; a Windows Python launcher between them is stepped over). If the parent were another process, the hook
  finds no bridge and writes nothing: the session is not shown, and nothing wrong is shown. The session's id is the
  one the first line names (Claude Code's own session start comes before the bridge is up). A line whose folder is
  not the session's project folder (or one inside it), or of another session id than the session's, is dropped and
  counted; `halo guest status` prints the count. A /clear or a resume starts another id in the same session: the
  plan and the objective start again, and the finished sub-agents leave the tree (one still at work stays; 3.6.0.36).
- **Which Agent call started which sub-agent.** Paired by order and type; when that is not sure: "goal not known".
- **The order of async hooks.** Lines carry a time stamp and are ordered by it; a tool's result that comes before
  its call is paired by the tool's id.
- **The folder Claude Code starts its MCP server in.** The plugin passes Claude Code's project folder; when it is not
  given, the bridge's own folder is taken.

## Hand-outs: a client hands a bounded task to one of your local models

Off until you turn it on. With it on, the client (Claude Code, or a client of `halo mcp serve`), as main, can hand
one bounded task to an agent Halo runs on one of **your own** local models, and Studio shows that agent as a child of
the session's main (or, with the plugin, of the Claude Code sub-agent that asked, when that is sure). The point:
bounded work on your own machine, not on your Claude tokens.

**Turn it on**: `halo config set guest.hand_out local`, then start a new session in the client (or reconnect the
server, in Claude Code with `/mcp`): the server reads the setting once, when it starts. **Turn it off**: `halo config
set guest.hand_out off` and the same restart. `off` and `local` are the only values read; any other reads as off and
`halo doctor` says so.

The tools a client then sees (with the plugin, Claude Code names them `mcp__plugin_halo-guest_halo-guest__<tool>`):

- `halo_capabilities`: this installation now (above); it answers with hand-outs off too.

- `halo_models`: your local models Halo may use, with what Halo knows of each (the trained and the verified window,
  measured speed and cold load, tool calling, the tuner's guide line marked as the tuner's) and `loaded_now`: the window
  the server has it loaded at now (`{"window": N}`), `false` when it is not loaded, "not known" when the server's loaded
  list could not be read (one read per host per call); each host's block names everything loaded there (name and
  window). `best_window` (3.6.0.41; tested on stand-ins, and seen in real hand-outs through the plugin on 3.6.0.42's
  tag, on 3.6.0.43's tag, on 3.6.0.44's tag and on an installed 3.6.0.44 before 3.6.0.45's tag, each naming the
  sweep kept for the model: 81,920) is the window sweep's result for that model on that host,
  `{"window": N, "at", "why", "source": "the window sweep"}`: the pick of Studio's "Find the best window" or
  `halo local bench --sweep`, when and why (`"window": "no pick"` when it found none); "not known" when no sweep is
  kept, and "not known" with the reason when the sweep kept is of another build of the model or another server, or
  cannot be matched to this one (it is never shown as this build's). Neither trained, verified nor best window is the
  one a hand-out asks (below) unless the profile's window was set from it (Studio's "Use in Halo" sets it to the sweep's
  pick). What is not known says so. Native
  Ollama entries come before entries with `"dialect": "openai"` (in `hosts`, the rows, `left_out`, and so in what a cut
  of the list drops), each kind in its `ollama.hosts` order; `halo_capabilities` lists them in the same order. Your
  sessions' host order is not changed. `"steward": true` marks the row of your Steward's model and its host's block
  (or that host's `left_out` entry), and nothing else carries it: the model of a running Steward job, else
  `ollama.steward.model`, else a local `compactionModel`, read from config with no host read. With none of them set,
  a model the Steward picks itself is marked only while its job runs; `none`, `off` or a model that is not an
  Ollama model: no mark.
- `halo_hand_out`: one task (a goal, up to 10 acceptance checks, up to 50 files, a model, a mode, the caps, `load`); it
  answers when the job ends (`wait: false`: a job id at once).
- `halo_job`: a job's state, step, turns, tokens and minutes.
- `halo_job_result`: its answer text (in parts of 20,000 characters), its answer to each check (or "not answered"),
  what it was denied, turns, tokens, cost, and `server`: the window the worker's calls carried, whether the model "was
  loaded" before, was "loaded again at N (was loaded at M) in X s" (loaded at another window than its calls carried),
  was "loaded in N s" (the server's own load time), was "not loaded at the start; not known whether its calls loaded
  it" (the server reported no load of a second or more) or "not known", and with `load: true` what was loaded before
  it; with `ollama.steward.job` on and a cut prompt, a reply that hit its budget or a CPU spill in the job's own
  calls, `steward_note`: the Steward's line (below).
- `halo_job_stop`: stop a job.

**The numbers** (one meaning each, the same in `halo_job`, `halo_job_result` and Studio's Session view, below):

| Number | What it counts | When it is final |
|---|---|---|
| `turns` | the model's calls that could use tools: what the turn cap counts (a job the cap stopped also had one closing call without tools, not counted) | at the job's end, from the worker's own end record; while it runs, the last reading of the worker (at most a second old) |
| `tokens` `in` / `out` | every call's prompt and answer tokens, the closing call's included | the same |
| `minutes` | wall clock since the job started | at the job's end |
| `num_turns`, `usage` | the worker's own end record as `halo -p --output-format json` writes it: `num_turns` counts the prompts it was given (one for a hand-out), `usage` sums every call | at the end; `num_turns` is `null` and `usage` empty when the job ended with no record |
| `total_cost_usd`, `cost` | what the worker's calls cost: your own models are free (`cost` says "free (local)") | at the end |

Not known: a job that ended hard (no end record) keeps its last reading for `turns` and `tokens`.

**Where Studio shows them** (3.6.0.41, tested on stand-ins): in Session, the worker's lane in the Feed's timeline strip
(**Timeline** on the Feed's head) says them on a line under its bars while it runs, exact
(`2 turns · 2,593 in · 136 out`, never rounded to "2.6k"); the lane goes when the worker ends. The Cost panel keeps its
"not known" sentence for the client's own agents and gives each worker a line under it: its state, `turns`, `tokens`
in and out and `cost` as `halo_job` and `halo_job_result` give them, kept with the final numbers after the worker ends.
In real hand-outs through the plugin on 3.6.0.42's tag, on 3.6.0.43's tag, on 3.6.0.44's tag and on an installed
3.6.0.44 before 3.6.0.45's tag (on Windows, driven by a script) the lane said `1 turn · 1,201 in · 43 out` while the
worker ran in all but the third, whose two pictures taken while it ran show `0 turns · 0 in · 0 out`; after the worker
ended, the Cost panel's worker line gave its final turns and tokens in the last three, and on 3.6.0.42 it was not
drawn in its one picture at the end.

**Which models**: Ollama hosts only: `ol:<model>` or `ol:<model>@<host>` whose host has no key (in its entry in
`ollama.hosts` or in Halo's env file), or a key you marked (below), **and** whose address is local by the same test
`--offline` applies (loopback, a private address, a single-label or `.local` name, or an entry you marked
`offline_ok`), and whose entry does not say `"hand_out": false`.
**`"hand_out": false`** on an entry (with a key or without) keeps that host out of hand-outs: `halo_models` lists it
as left out ("its entry says hand_out: false"), `halo_hand_out` refuses its models and a worker never calls it; your
sessions, the Steward and `/local` keep using it. Only JSON `false` counts (`"false"`, `0` and `null` do nothing).
You set it by hand in `config.json`, as `true` (no tool and no model can set it); the host Halo makes from
`OLLAMA_HOST` has no entry: add one to shield it. Version 3.6.0.37 reads `false` as an absent mark: after
`halo update --to v3.6.0.37` a host without a key and with a local address that it kept out is listed again and
takes hand-outs; one with a key stays out with "it has a key and is not marked for hand-outs", one whose address is
not local with "its address is not local".
**A host of yours with a key** (an Ollama behind a gateway that wants one) serves a hand-out only when you mark its
entry yourself with `"hand_out": true` (absent means off; no tool and no model can set it) **and** Halo finds it local
itself when the job starts: every address its name resolves to then must be loopback, private or link-local, and
since 3.6.0.48 not a Teredo address (`2001::/32`) (`offline_ok` does not count here). Keep its key in Halo's env
file under the entry's `api_key_env`: a key that is only in the environment of the shell
that started the client leaves the host out, with that reason, and no name an entry keeps a key under is ever in a
worker's environment. The key stays in
Halo's provider layer: the worker's own process reads it from the env file into its host's settings in memory, and it
is not put in the worker's environment or on its command line. The tests (on stand-ins) searched files under the
project and `~/.halo`, prompts, tool results, jobs' results, logs and Studio's data for it and found it in none: no
exposure was observed in those places in those runs, which does not show that it can appear nowhere. When the project holds Halo's env file (a session started at your
home folder), a worker's Read of that file or of Halo's other secret files, and its Grep of a folder that holds one,
are refused and recorded; `tools.show_halo_secrets` does not count for a worker. Halo checks the name when the job
starts and again when the worker picks its host. Since 3.6.0.48 the worker then reaches that host direct, never
through a proxy, and keeps each connection to it, a reconnect too, only when the address it reached is loopback,
private or link-local (a Teredo address is not): one that lands anywhere else is closed before anything is sent,
and the call fails with "its address is not local now". A name that answers with another private address (another
machine on your network) still counts as local: mark only a name you control.
Anything else (an `hf:`, `or:`, `ant:`, `dbx:`, `local:` or `oai:` model, a Claude model, a keyless host on a public
address, a host with a key you did not mark) is refused with one line that says why and names the allowed ones; a
model on an entry that says `"hand_out": false` is refused with one line that says so and points to `halo_models`.
`halo_models` names every host it left out, by its entry's name, with why ("it has a key and is not marked for
hand-outs", "its address is not local", "its entry says hand_out: false", "it did not answer"), and when none
qualifies one line says what would
(`none_qualify`); `halo_capabilities`, `halo guest status` and `halo doctor` say the same. A host that qualifies but
did not answer is left out with "it did not answer" in `halo_models` and `halo_capabilities`, and with no host left
they say "no host answers now" (`none_answers`), not that none qualifies; status and the doctor read no host and add
no line then.
With hand-outs on, `halo doctor` warns when an entry with `"dialect": "openai"` and a native entry that both qualify
are one machine by their addresses (the same name or address, or both this machine's own; it reads no host, so
whether the proxy forwards to that Ollama is not known). Through the proxy entry Halo cannot read what is loaded, so a
hand-out's load guard does not hold there, and the profiles saved under the native entry's name do not apply to it.
Two ways out: hand out on the native entry's refs (`ol:<model>@<native entry>`), or put `"hand_out": false` on the
proxy's entry so no hand-out uses it (your sessions still can).
With no model named, Halo's default model is taken when it is one of these. Before a start Halo reads the host's
model list once: "does not answer" and "is not on <host>" are said before anything starts. The host is the one your
own session in that folder would call: with no `ollama.hosts` entry, `OLLAMA_HOST` from a settings `env` block
included; the worker (which reads no settings file) is given that same address.

**Its window, and your loaded model**: before a start Halo also reads the host's loaded list once. When the model is
loaded at a window that holds the task, the worker uses that window: nothing loads again. When it is not loaded, the
worker asks the window a Halo session of yours asks first on that model and host (for the window rules a worker is a
session of many turns), so one load serves both, and its reply's room is that window's. When it is loaded at a window
too small for the task, it is loaded again at that larger window (even with another model loaded beside it), and the
result says so. When another model is loaded there and this one is not, nothing starts: one line says which is loaded (and its window), that loading this one may
unload it (an idle one) or wait behind it (a busy one), and that a session using it then waits for it to load again;
the ways on are to hand the task to the loaded model (its ref) or to call again with `load: true`, which starts it.
With no model named and Halo's default not loaded, a loaded model of that host is taken first (the server's order).
When the list cannot be read the job starts, and its result says "not known". A worker's calls feed the same window
records (`ollama-fit.json`) and traffic counts as your sessions' calls do, with one exception: a worker started with
`load: true` beside another loaded model keeps no spill it sees there (two models share the card then: it is no
measure of the model alone, and it would hold your later sessions on that model to a smaller window).

**What a worker may do**: in mode `none` it has no tools and answers from what it was sent; in mode `read_only` its
only tools are Read, Grep and Glob, held to the session's project folder whatever the path or pattern (a read anywhere
else, a Glob pattern with `..` that climbs out included, is a recorded denial). Since 3.6.0.46 Grep's built-in search
skips a file whose real place, through a link or a Windows junction, is outside the folder it searches and the working
folders; before, it read it
([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#permissions-grammar-modes-and-what-auto-means-here)). It
runs in plan mode, and it is told
only what is true for it: it may read and search, it may not change files or run commands, and nobody approves a plan
(plan mode's own words, which send a session to ExitPlanMode, read-only Bash and the web, are not sent to a worker).
In both it runs **no** command, edits nothing, starts no sub-agent, no tool server and no `claude` (`--strict-mcp-config`
leaves out the claude.ai connectors too) and reaches nothing on the network but this machine and your own local hosts
(`--offline`); an ask is a recorded denial (nobody is asked), never a wait. It can never be given a Claude model, your
Claude login, a shell line or a Bash prompt. No mode edits.

**A sealed run**: no settings file changes what a worker may do. It runs `--bare` with no settings layer read
(`--setting-sources ""`) and its own Claude config folder (an empty folder of the job's): none of your hooks run
(Halo's, Claude Code's own, a project's, a plugin's), none of your allow rules, added folders, `env` block or
permission mode reach it, and nothing under `~/.claude` is read or written by it. Every model it would call (its
small model, a title, an escalation, a fallback) must be one of the models above: anything else is refused before a
request is built, so a gateway on this machine in front of a paid account is never reached. Its environment carries no
variable named as a secret: no name with TOKEN, KEY, SECRET, CREDENTIAL or PASSWORD in it, no `AWS_*`, no
`GOOGLE_APPLICATION_CREDENTIALS`, no proxy setting, no `HALO_MODEL` / `HALO_MODEL_SMALL`, and no name an `ollama.hosts`
entry keeps its key under (`api_key_env`): a filter on names, so a secret under another name is not looked for.

What the worker is given and refused is decided by Halo for each of its calls (the tools it is given, plan mode, where it may read);
it is not isolated from the folder or the machine: it is a process with your own rights, and what Halo's rules decide
and what they do not is in [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).

**Where its words go**: to the model on your own machine or your own local host, nothing else. The worker is a `halo
-p` process on your machine. What its model is sent: Halo's own system prompt for a `-p` run (the same for every
`halo -p`; no session's system prompt is changed), the environment block every session has (the folder, the system,
the date, the git branch, status and recent commits), and the task (a user prompt: who handed it, "a Claude Code
session" or the client's own name, "another program" when it gave none; the goal, the files' names, the checks). **No instruction file** (no CLAUDE.md, AGENTS.md or rules, yours or the project's), no memory and nothing of
your `~/.claude` goes into it. In `read_only` the files it reads in the project folder go to the model too.

**Stopping a job**: `halo_job_stop`, the worker's Stop in Studio (its row is Halo's own: its Stop works, its turns,
tokens and cost show in Session; every other row of the Claude Code session stays watch only), a cancel of the call in
Claude Code, `halo stop`, or the session's end. A stop asks the agent to end at its next step, then ends its process.

**Caps**: 12 turns (up to 40), 10 minutes of wall clock (up to 60; the model's load and any wait at the server count
in it), two jobs at once per session and one per host; a third is refused (no queue). A job that hits a cap answers
`stopped` with what it had.

**The Steward's line** (`server.steward_note`, 3.6.0.38): with `ollama.steward.job` on, a job whose own turn calls
(Halo's traffic records of its worker's session) carry a cut prompt, a reply that hit its budget or a CPU spill
(`cpu-spill` from the server's log) ends with one line of at most 300 characters. First Halo's rules on that job's
calls alone, run at the job's end in this server (no model, no network, nothing written): "Halo's rules, no model:
of this job's N calls, <what they carried>; <the most severe finding for its host and model, or no rule named a
cause>." Then the Steward's model, with the guide and the note format its notes always get, over that job's calls
alone, its proposals dropped (nothing is applied or kept), and only when: it is set by config (a running Steward
job's model, else `ollama.steward.model`, else a local `compactionModel`; a model the Steward would pick itself is
not asked); it is an Ollama model of your own local host (never `hf:` or a cloud model; a host whose entry says
`"hand_out": false` still serves it); no other hand-out runs on a host that is one machine with its host by their
addresses; its host and the job's are not one machine by their addresses, or it is loaded there now (one read of
its loaded list); and this server is writing no other job's line. Else the line ends with why it was not asked.
One machine is told from the addresses alone (the same name or address, or both this machine's own): a second
address of one machine (another interface, WSL, a container, or a remote machine's name beside its address) is not
recognised, so there
the model can be asked with no read of its loaded list (and load beside the worker's model), and a hand-out on that
address does not keep it from being asked. What the model says is said as what that model said. The job's end waits
up to 8 seconds for it, not at all once the server closes; a line that comes later is in a later `halo_job_result`
("is asked: a later halo_job_result has its line"). The call writes the traffic record a Steward call always writes
and the host's governor state; the transcript of its bare session is removed when it ends. Its session build runs the
short reads every session build runs: `git` in the Halo home and the card of the Steward's host (`nvidia-smi` at most
once a minute, over `ssh` for an entry with `ssh`), each with its own limit of seconds, and the OS version from
Python (on Windows that can be one `ver` command per process, with no limit of Halo's); no pack policy's process
starts. A call that returns nothing after its 60 seconds ends the line with "gave no line (no answer came within its
60 seconds, or the answer held no line)". This is not the hub's newest note that a member gets back with its ledger
push (also named `steward_note`).
After `halo update --to v3.6.0.37` no result carries it.

**What is kept**: each job's record and result, in the bridge's memory and in `~/.halo/run/guest/<pid>.job.<id>.json`
(yours alone) while the session lives, and beside it the job's own folder (`<pid>.job.<id>.plans/`: plan mode's plan
file and the worker's empty Claude config folder, removed when the job ends); removed at the session's end, and a dead
session's by the same sweeps as the spool. A worker keeps **no** session: no transcript, no entry in the session list,
no memory (`halo -c` after a hand-out continues your own last session, as before); what a worker ended hard leaves is
removed at the job's end and by the sweep. Halo's own counts of the traffic on your host (the Local tab's model, tokens
and timing, never words) count a worker's calls as they count every call. Halo writes nothing under `~/.claude`.

**Closing**: every worker ends with the bridge that started it, however the bridge ends (its input closes, it is killed
hard, Claude Code is killed, `halo update`, `halo stop`): on Windows the bridge's own Job holds it, on Linux and macOS
the worker watches the bridge and ends within two seconds of it going. `halo ps` lists a running worker with the kind
`guest-worker`, and a `halo (print)` session of the worker's beside it. Studio draws the worker under the session's
main, and its sessions list leaves it out, but while that session lives the Feed's chip of other sessions counts the
worker's own print session as one running in a terminal (real runs on 3.6.0.43's tag and on 3.6.0.44's tag, and one
on an installed 3.6.0.44 before 3.6.0.45's tag). A worker whose session is
gone shows as a session, so it can be stopped.

**Limits**: Halo cannot see whether a loaded model is busy (a hand-out with `load: true` may wait behind it). On a
network host with an `ssh:` entry and no measured window, a worker chooses its window without the card's memory
(`--offline` turns that probe off), so it can differ from your session's. A job does not outlive its session (no
resume); Claude Code does not document which sub-agent made an MCP call: the worker goes under that sub-agent only when the hook line of
the call (same tool, same arguments, close in time) is the only one, else under main.

## The five-minute check (you run it, on your own machine)

Nothing here is run for you: the builds of this release ran on stand-ins only (a fake Ollama, no real Claude Code).
On 3.6.0.30 a real Claude Code session, through the plugin, handed a read-only task to a real local model, with
Studio showing the session and its worker. On 3.6.0.40 hand-outs were run for real the same way on Windows, with
Claude Code in print mode, driven by a script, not by a person, and so they were on 3.6.0.42's, 3.6.0.43's and
3.6.0.44's tags (each installed from its tag) and once more on an installed 3.6.0.44 before 3.6.0.45's tag. Nothing
of this check has been run for real on this release.

1. Turn hand-outs on: `halo config set guest.hand_out local`.
2. Add the server to a client: Claude Code with the plugin (`halo guest install`, then the three `claude plugin ...`
   lines it prints), or another MCP client with `halo mcp serve` as its stdio server (tested on stand-ins only).
3. Start a new session there and ask it to call `halo_capabilities`: `hand_outs` says on, and your host `answers`.
4. One hand-out: ask it, for example, to hand the summary of `README.md` to your local model in mode `read_only`.
   The answer comes back with its checks.
5. See it in Studio: Session lists the session (named by the client) and the hand-out as a row under its main; with
   **Timeline** on, its lane says its turns and tokens while it runs, and Cost keeps its line after it ends.
6. Stop one: ask for a long hand-out with `wait: false`, then press Stop on its row in Studio (or ask the client to
   call `halo_job_stop`): its row says stopped, and `halo ps` shows no hand-out worker.
7. Turn it off: `halo config set guest.hand_out off` and reconnect: `halo_capabilities` says off, a hand-out answers
   the one line.

Write down what you saw (the date, the system, the client, the model). A row of `halo_capabilities` reads
`validated` only once such a record is written into Halo.

## Not in this release

An editing mode, paid or cloud models, MCP tasks, a queue, a second model reviewing a result, applying a patch,
resuming a job after its session ended, anything that tells a client when to hand out (a skill, a sub-agent
definition), reading the transcript (cost, tokens, replies as they are written), steering, a list of your sessions,
your workflows, a Claude Code session on another machine, and any network door.
