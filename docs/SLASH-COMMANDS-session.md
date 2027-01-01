# Slash commands: sessions, models and context

Read this when you manage the session, its model, memory, permissions or config from the prompt (`/clear`, `/model`, `/recall`, `/config` ...).

Part of [Slash commands, keys, and prompt prefixes](SLASH-COMMANDS.md), which lists every part.

## Built-in commands

### `/help`
Lists every registered command (built-ins, custom commands, skills, MCP
prompts), one line each, alphabetically, with its description.

### `/clear`
Starts a genuinely new session: fires `SessionEnd(clear)` then
`SessionStart(clear)`, builds a fresh session log, and clears the visible
transcript -- not just a view reset. The agents Studio draws start again too
(3.6.0.36): the helpers that finished leave the drawing (a helper still at
work stays), the groups count from 1 again and main's turn counts start over;
each helper's transcript stays in the old session's folder. An in-app
`/resume` of another session does the same; `/fork` keeps the conversation,
so it keeps its agents. Bare `-p` prints a no-op note (each
`-p` call is already a single fresh turn with nothing to clear).

### `/compact [instructions]`
Runs the real compaction algorithm synchronously (see
`docs/ARCHITECTURE.md`'s Compaction section) when a live session is
attached; an optional instructions string steers what the checkpoint
summary should emphasize. On a bare `-p` turn with no prior history, it's a
no-op note. A failed attempt leaves the conversation byte-for-byte
unchanged and says so.

### `/cost`
Total cost and turn count for the session so far, in dollars: the sum of
every priced call, the main model's and every sub-agent's (3.3.3.1). Its
second line (Halo 3.3.5.0 R4) is what the last request was made of, in
tokens: "prompt 30,756: system 3,587 · memory 9,900 · topics 6,400 · tools
2,100 · history 8,700 · you 69" (before the first request, what the next one
would hold; "· 1 repeated block taken out (N)" when a block was in it twice;
see [MODELS-prompt-budget.md](MODELS-prompt-budget.md#the-composition)). A
trailing `+` ("$3.6348+") means a part has no price, and one detail line
names it ("+ main's model databricks-glm-5-3 reports no price; this is what
the priced agents spent"); "n/a (no priced call yet)" only when nothing is
priced and nothing was spent. `/status` and the status bar show the same
figure with the same `+`. A second line (H15 part 2 addendum
4) appears once a background fetch has ever succeeded -- the same cached
figure the status bar's own "OR $12.40 left" segment (a balance only: a key's spend so far is not
shown in the bar) and `/providers` show, naming which of three kinds it is: "OpenRouter: $12.40
remaining (this key's own limit; key: <label>, as of HH:MM:SS)", "...
(account credits, via the management key; ...)", or "OpenRouter: $3.21
used so far (this key's spend so far -- no limit set, no management key
configured; ...)". Omitted entirely when OpenRouter isn't enabled or
nothing has been fetched yet. See `docs/ARCHITECTURE.md`'s status bar
section for exactly where the figure comes from and how often it refreshes.
Halo 2.0.3 round 5e: on an `ol:`/`hf:local`/`hf:mlx` session, a third line
("Saved vs cloud: ...") shows the running total of what the SAME input/
output tokens would have cost against the session's reference price (the
configured `routing.escalation.to`, or the vendored catalog's median price
when none is set), the reference price itself, and which one it is --
omitted entirely on a cloud-model session. See [MODELS.md](MODELS.md)'s
"Saved versus cloud" section for the arithmetic.
Halo 3.3.7.0 R3: under it, the loading tax -- local cost in seconds:
"loading: 7 loads, 3 m 02 s (qwen3.8:27b 4, qwen3-coder:30b 3)", the session's
loads and their seconds ([MODELS-ollama-steward-sched.md](MODELS-ollama-steward-sched.md)).

### `/why [turn]`
Halo 3.3.6.0 R4: why the newest answer (or turn N) came out as it did on a local model -- the prompt cut (where,
how much), memory over half the prompt, thinking only, no tools offered, an empty reply from a small budget, the
cache reused -- one line, then the details (the dialect in force, the degradation ladder's rungs), rebuilt from the
traffic ledger and the session log (`agent/postmortem.py`; `halo session postmortem`, Studio's **why?** on a Live
row). A turn with no local call says so.

### `/context`
A live breakdown of the current request's system/tools/messages/pruned
token counts against the model's context window, plus the token count at
which auto-compaction will trigger.

### `/model [ref]`
No argument: opens the model picker -- a filterable, arrow-key list
(`Up`/`Down`/`PageUp`/`PageDown`/`Home`/`End` move the highlight, typing
filters, `Enter` confirms, `Esc` cancels, `Ctrl+O` opens a short list to set a
ROLE for the highlighted model -- `roles.<name>`, the same table `/roles`
reads, see `docs/ROLES.md`; works from this screen's default state, filter
box included -- you never have to move focus off it first) grouped by
provider/family with one header per group (OpenRouter, `Anthropic API
(key)` -- only shown once `ANTHROPIC_API_KEY` is set --
`Databricks (<family>)` per family, an `Ollama (<host>)` group
per configured Ollama host, and an `hf:local/*`/`hf:mlx/*` group per
registered local server or served model-dirs file -- fix pass C-2: the
picker used to have no way to reach a local model by name at all).
Every row shows the SAME columns regardless of provider: context window,
max output, and USD/1M-token prices (`ctx=200k out=64k in=$1.00/M
out=$5.00/M`, blank -- never `?` -- for anything not published, including
every local row, which has no per-token price), plus,
for a Databricks row, a `[<family> · <path>]` tag naming which gateway
path it resolves to right now (see `docs/DATABRICKS.md`); an `ant:`
row's own tag instead names the resolved model id (e.g. `ant:opus` shows
`[-> claude-opus-5-5 (latest Opus)]`, see `docs/MODELS.md`'s alias table).
Halo 3.1.9.0: after the gym score (when the gym measured the model) each row
names the kinds the model is best at (`best at visual,pdf,code`, from the
best-at cache `halo models analyze` rebuilds -- see
[MODELS-references.md](MODELS-references.md#what-each-model-is-good-at-halo-3190)),
and `Ctrl+S` cycles name, price, context, speed and best (the model good at
the most kinds first).
Halo 3.3.15.0 R2: every picker row says what the model takes, right after
the ref: `takes=text,vision,pdf,tools,think` -- what it reads (`text` always,
then `vision`, `audio`, `video`, `pdf`), `image` when it makes images, then
`tools` and `think` when the catalog states them or this host measured them;
`takes=?` when the catalog states no inputs (`?` = not known, never blank).
The column header says so. The prices follow, so on a narrow terminal the
row keeps ref, takes and price and ellipsizes ctx and speed. When the
highlight moves, the subtitle line (the footer's) shows that model's honest
line -- "vision+pdf in, tools, reasoning, long context (1M), premium; no
audio", the best-at cache's, the same line `halo models analyze` prints --
and the footer comes back when nothing is highlighted. `/model <ref>`'s
one-line confirmation ends with the same words ("Model set to or:v/eyes --
saved as the default for next launch · takes text,vision,pdf,tools,think").
Databricks
pricing/context data comes from models.dev (refreshed by `/models
refresh`) when that endpoint is listed there, else from `model_table.json`
(context only), else blank -- never guessed. With a model reference (any
form `docs/MODELS.md` documents, including a bare `databricks-*`/
`system.ai.*` name or any name that matches a cached Databricks endpoint)
given directly as `/model <ref>`, switches the session to it immediately,
no picker -- mid-session model changes are logged as a fresh `meta` node.
Halo 3.3.5.0 R0: a switch says what it will do first, in one line ("switching
to ol:qwen3.5:9b@lan: window 32,768 (learned cap); this conversation is
48,210 tokens -> compacting to fit · effort: think off"), compacts on the
model being left when the target's window needs it (`trigger: "switch"`),
re-caps the tools, converts what the target cannot take (images to
captions, thinking blocks dropped, tool turns as text on a model with no
tools), then prints the report ("on ol:qwen3.5:9b@lan: compacted to 21,300
tokens; tools 64; reply reserve 8,192"); see
[MODELS-switching.md](MODELS-switching.md#switching-models-3350). The picker
says how many models it lists ("312 models", "12 of 312 models" while the
filter narrows it) and never cuts the list. Bare `/model` (print mode) names
the effort word and the window.
Halo 3.6.0.32: `/model <ref>` is one switch wherever the line comes from -- typed
in the terminal, picked in its picker, or sent from Studio's Prompt panel to a
session Studio started (no terminal) or to a one-shot run. Before, those last two
switched nothing and answered "Current model: <the old one>". The line is the
terminal's: "Model set to <ref> -- saved as the default for next launch" (a
one-shot run saves nothing: "Model set to <ref> -- for this run only; a one-shot
run saves no default"). While a turn runs, the switch waits for the turn's end and
the line says so: "Model set to <ref> -- the turn running now finishes on <old>;
the new model counts from the next call -- saved as the default for next launch".
Halo 3.3.5.0 R0b: `/model <ref>` prints the model's card first -- the `how`
lines, the exact way Halo will call it ("no think field (the model does not
think)", "no tools: answers only", "images as captions (no vision)", the
window and its reserve, the dialect) -- then the switch line. When the model
cannot run the main agent here (no tool calling, a window under 32,768, a
coder-only or embedding model) one more line says so and offers to keep it
as the coder lane under an orchestrator: `y` or Enter writes the lineup
`local-coder` and moves the session to the orchestrator, any other key goes
ahead with it as it is. Bare `/model` (print mode) ends with the current
model's card; the TUI picker's local rows carry the card's chips and the fit
word (`fits`, `tight`, `spill`, `no`). See [MODELS-cards.md](MODELS-cards.md).
A `cc:`/`cx:` ref (routes removed in 3.1.5.0) shows the one removed-route
line as the `/model` error instead.

### `/models [refresh]`
Bare: renders the cached Databricks table INSTANTLY, without touching the
network -- one row per endpoint (family, the family's default gateway
path, chat-capable yes/no by the endpoint's own `task`, plus the same
ctx/output/price columns `/model`'s picker shows) plus the catalog's age.
An old cache from before this table tracked gateway types shows `path
unknown (refresh needed)` rather than a silently wrong guess. `refresh`
re-lists the workspace catalog AND re-fetches models.dev's own pricing
data, both off the UI thread, and reports a one-line added/removed/changed
diff; on failure, the (unchanged) cached table is still shown, plus one
line naming the error. See `docs/DATABRICKS.md`.

### `/dbx`
An alias that always behaves like `/models refresh`, regardless of any
argument typed after it.

### `/xp routes <slug>`
Halo 2.0.4 round 2: prints the Experiential Labs gateway's waterfall rung
list for one model slug (`GET /api/models/<slug>/providers`) -- which
provider route(s) a model can resolve to, and `gateway.routing.route_id`
values to pin one. A real, bounded network call (needs `EXPLABS_API_KEY`
already configured); runs off the UI thread in the TUI, same as
`/providers`/`/doctor`. See "Experiential Labs" in `docs/MODELS.md`.

### `/mcp`
`[TUI-only for the interactive dialog]` -- lists configured MCP servers
with live health in `-p`; in the TUI, opens an interactive status dialog
(reconnect a server, approve a pending `.mcp.json` entry). 2.0.4 round 6
adds the deep dive: `D` diagnoses the highlighted server (resolve, a
real spawn+handshake with stdout/stderr, an env/PATH diff, a config-shape
check, then one proposed fix from a model) without applying anything;
`A` is the explicit yes -- diagnoses again and, when the proposal is a
config-edit/path/url fix, writes it and re-tests (a fix that verifies
healthy is remembered, so the identical failure elsewhere self-heals with
no model call next time). Each row shows its own last diagnosis (when,
the verdict, the fix proposed or applied) once one has run. See
`docs/TROUBLESHOOTING.md`'s "The deep dive" section, and `halo doctor
--mcp deep` (`docs/COMMANDS.md`) for the same thing from the CLI.

### `/ollama [--host NAME]` / `/ollama findings | plan | explain <kind>` / `/ollama hosts [--host NAME] [--refresh]`
Halo 3.3.4.0 R5: the Ollama steward's view, printed in the transcript (and
in `-p`): the mode and the steward job's status lines, the last note (and
a paired host's note), per host its card line, the last hour's
rollups (`halo ollama traffic --since 1h`) and its profiles, the Hugging
Face local servers' lines, and the review-mode proposals with `halo ollama
steward apply <id>`. `--host` narrows to one configured host. `/ollama
findings`, `/ollama plan` and `/ollama explain <kind>` print what `halo
ollama steward findings | plan` and `halo ollama explain` print. Nothing
calls a model or writes to a server. `/ollama hosts` is the per-host
analysis bare `/ollama` printed before 3.3.4.0 (Halo 2.0.3 round 3:
reachable, version, loaded models with `size` vs `size_vram`, trained vs.
effective context, the KV bytes per token, local GPU memory; `--refresh`
bypasses the catalog cache); in the TUI it opens the interactive dialog
(`r` re-reads live). See [MODELS-ollama-steward.md](MODELS-ollama-steward.md#in-studio).

### `/local [refresh]` / `/local add <path>` / `/local forget <path>` / `/local <question>`
Halo 2.0.3 round 5 widens this from Ollama-only (round 3); round 5c adds
`add`/`forget`. Bare `/local`
(or `/local refresh`) opens the shared local-model discovery view --
Ollama hosts, running Hugging Face local servers (auto-detected plus any
configured `huggingface.local_servers` entry), and the Hugging Face Hub
cache, merged into one list with a group label per source/host; `[TUI-
only for the interactive dialog]` -- in `-p`, prints the same text `halo
local` does (see `docs/COMMANDS.md`); in the TUI, opens an interactive
dialog (`r` re-reads live, and additionally probes every manual Hugging
Face entry -- a bare open never does). `/local <question>` (any other
text) answers `<question>` from the `small` role -- now an `ol:` OR `hf:`
ref -- via a one-shot call that never touches the main transcript's
context: the question and answer show up as a note, never as a logged
user/assistant turn, so nothing here is replayed into a later request.
Needs `roles.small` set to an `ol:`/`hf:` model (`/roles`, `/role small
ol:...`, or the model picker's `Ctrl+O` action); errors plainly, never
silently, when it isn't. Round 5b part 2: when the session's main model
is also `ol:` on the SAME host and `roles.small` resolves to a DIFFERENT
local model that would not fit beside it in GPU memory, `/local` answers
from the main model instead for this one question -- see
`docs/MODELS.md`'s "VRAM-aware role defaults" section. `/local add <path>`
adds a folder to `huggingface.model_dirs` (scanned recursively for
`.gguf` files and safetensors/MLX folders -- the fourth source the merged
view above shows); `/local forget <path>` removes one -- both persist to
`~/.halo/config.json` immediately and print a plain confirmation or
refusal, in `-p` and the TUI alike (there is no separate dialog for
these two -- see `docs/MODELS.md`'s "Finding and using file-backed
models"). Serving/importing a file (`halo local serve|import`, or the
`/local` dialog's `s` key) is a CLI/dialog action, not a second `/local`
sub-verb -- see `docs/COMMANDS.md`.

### `/memory`
Shows the auto-memory directory path, whether `MEMORY.md` exists, and how
many topic files are indexed. `/memory topics` (Halo 3.3.5.0 R4) lists every
topic file with its type and description: the lean prompt a local model gets
names only the newest (`prompt.topics_max`) and points here for the rest.

### `/recall <query>` (2.0.7, the old 2.0.6 scope)
Semantic search over auto-memory topics and past sessions on the LOCAL
embedding model -- ranks every indexed memory file and session log
(title, first prompt, last answer) by cosine similarity to the query and
shows the top 8 with scores. Needs `embeddings.model` set in
`~/.halo/config.json` (e.g. `"nomic-embed-text"` pulled on your Ollama
host; `embeddings.base_url`/`api_key` for an OpenAI-compatible server).
The index (`~/.halo/index/embeddings.jsonl`) refreshes incrementally
before each search; the CLI twin is `halo recall <query>`
(`docs/COMMANDS.md`).
3.1.8.0 R4: every hit carries its kind's chip -- `[memo]`, `[sess]`, `[lib]`,
`[finding]` and `[decision]` (with the entry's id, who wrote it and the day;
[KNOWLEDGE.md](KNOWLEDGE.md)) and `[note]` (your own notes,
`recall.sources`; [RECALL.md](RECALL.md)).

### `/ask <question>` (2.0.7 round 0e)
The concierge secretary: `roles.concierge` (e.g.
`or:z-ai/glm-5.3-flash` -- vision=True at a fraction of the main model's
price) answers quick questions and "what's been done" updates WITHOUT
waking the orchestrator -- a one-shot call over a deterministic digest of
the session's recent history (prompts, actions, tool results, status
notices), never through the session log: the question and answer render
as a command note, never a logged user/assistant turn, so nothing here is
replayed into a later request. The same role powers the eyes (images
arriving on a blind active model get concierge descriptions folded into
the turn) and the pending-notice digest (a status block the main model
would otherwise see verbatim is compressed to a couple of lines, with the
full text archived in the log). Unset -> `/ask` says how to configure it;
every other surface degrades silently to the pre-0e behavior. Set it with
`/roles` or `roles.concierge` in `~/.halo/config.json` -- see
[AGENTS.md](AGENTS.md).

### `/permissions`
Shows the active permission mode and the allow/ask/deny rule counts.
`[TUI-only]`: opens an interactive rules dialog instead of a text summary.
What these rules decide, and what they do not:
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).

### `/plan [on|off|status]` `[TUI-only switch]`
Halo 3.2.2.0 R4. `/plan on` switches to plan mode (the same as Shift+Tab
to it), `/plan off` leaves it for the mode it came from (`default` when
there is none), and `/plan` or `/plan status` says which mode is on and
where the plan file is. Either switch is told to the model before its next
call (the plan-mode note with the plan file's path, or "Plan mode is off:
implement the plan."). In plan mode (your deny and ask rules first) a
Read, Glob, Grep or read-only Bash command inside a working folder (not
one wrapped in another command, fed by `xargs` or led by a variable
setting such as `FOO=1`, which plan refuses wherever it reads), the read
tools and the web run, a Read, Glob, Grep or read-only Bash command
outside the working folders is asked about as in `default` (refused where
nobody can answer, as in print mode), and a write (an Edit or Write of the
plan file
excepted), or any PowerShell command (one that only reads too), is
refused with the way out named -- see
[Permissions](ARCHITECTURE-permissions.md). The plan itself is answered on
its card (keys first: `[1] Approve, auto-accept edits · [2] Approve, manual
· [3]/Esc Keep planning`, see [Cards](SLASH-COMMANDS-keys.md#cards-and-their-keys)),
not by typing `/plan`. In `-p`, prints whether plan mode is on; start a run
with `--permission-mode plan` there.

### `/voice [on|off|ptt|status]`
Halo 3.3.9.0 R2: talk to this session and hear it answer, entirely locally
([VOICE.md](VOICE.md#voice-in-a-session)). `/voice on` starts the voice loop
hands-free (`voice.mode`), starting the speech servers it needs with their
cost line first; `/voice ptt` turns it on (or switches it) to push-to-talk
(`Ctrl+Space` to talk, again to send; `voice.ptt_key`); `/voice off` stops
the loop and the speech servers it started; `/voice` or `/voice status`
says on or off, the stt and tts picks and where they run, the budget and
the last turn's latency card. What you say lands as `you said: ...` and is
submitted exactly as typed text (it steers a running turn); speaking over a
reply stops it. `halo voice on|off` reaches a running session through its
control socket. A missing piece is one line with its command (the voice
extra's install line, `halo voice devices`, `halo voice download <model>`).
In `-p`, says where voice runs (`halo voice`, `halo voice --input-file`).

### `/resume [id-or-text]` `[TUI-only picker]`
In `-p`: with text, reports the matching session id (you still pass it via
`-r` on the command line to actually resume); with nothing, lists recent
sessions for this directory. In the TUI, opens the session picker with a
live fuzzy filter over title/first prompt/cwd/model, pre-filtered by any
text typed after `/resume`. Picking a session (here or from Ctrl+P) switches
the live session to it between turns: the transcript is replaced by the
resumed conversation, and hooks and the cost meter follow
the new session. While a turn is running the pick is refused with a
notification; wait for it or press Esc, then pick again.

### `/status`
A one-screen dashboard: version, current model, cwd, permission mode, MCP
server count, theme, cost so far, and (Halo 3.1.9.0) the lineup this session
runs under -- "Lineup: auto (default) -- main delegates to a pool whose models
are picked for each task; change it with `halo config set team <name>` or
Studio Roles -> Apply" while no `team:` is set. Halo 3.3.5.0 R4: the line
under the cost is the last request's composition, the same line `/cost`
prints.

### `/config [key=value|where]`
Read-only in headless mode (shows `model=... permissionMode=... theme=...`
and refuses a write with a pointer to `~/.claude/settings.json`/`--settings`).
`/config where` prints the table `halo config where` prints: every file in
effect for this folder and home, what each sets, and which file wins a key
two files set (see [COMMANDS.md](COMMANDS.md)'s `halo config where`).
This is **not** the same store as `halo config` (which reads/writes
`~/.halo/config.json`, this harness's own settings) -- see
`docs/CONFIG.md`.

### `/skills`
Lists every discovered skill as `/name`.
