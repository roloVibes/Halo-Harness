# What changed (the newest version entries of CHANGELOG.md, shipped with the package; `halo whatsnew` reads it)

## [3.6.0.38] - 2026-12-14

Seven points from using Halo as an MCP server for local models: thinking `off` on a local model now reaches the
Steward's calls, and the Steward, hand-outs and the Local pages say more of what they know. Two older faults found on
the way are put right.

Going back: `halo update --to v3.6.0.37` goes back. This version writes no new file, key or record kind. What it
writes are values of things 3.6.0.37 already reads: `ollama.steward.model` and `models.think.<ref>` (`off` or `low`)
from Make Steward; `body_flags.think: false` on the traffic line of a one-shot or compaction call (3.6.0.37 writes the
same on a turn's line); the new words of an empty answer in a row of the Steward's chat log (the same keys). One thing
you can write by hand is new: `"hand_out": false` on an `ollama.hosts` entry. 3.6.0.37 reads it as no mark.

After going back, what differs: a host without a key and with a local address that `"hand_out": false` kept out takes
hand-outs again, with no word about it (a host with a key stays out, as every keyed host not marked `true` does there;
so does a host whose address is not local); `halo_models` has no `steward` mark and lists hosts in config order; no
result carries `steward_note`; for a model whose dialect says thinking off, the Steward's calls, other one-shot calls
and compaction send no `think` value again (the Steward's notes can come back empty again; `models.think` still works,
and a model made the Steward with Make Steward keeps its `models.think`); the Steward's chat lacks the card of an ssh
host with no calls and no server-log event; the Steward's window rule counts every cut reply as a small window again;
every call of the Steward's model leaves a session file again; Local -> Steward shows one flat list with Use; the
Hosts button reads Warm.

### Fixed

- **Thinking `off` on a local model reaches the Steward's calls, every one-shot call and compaction (P1).** The
  setting (`halo models dialect <model> --set thinking=off`, or the Thinking pick on the Local card) reached only a
  session's own turns since 3.3.6.0. The Steward's notes, its chat and the host's duty, a hook's or the judge's call,
  the next-prompt guess, `/local`, the concierge, the crew builder and planner, eyes, improve, a local tuner model and
  the summary of a compaction still let a thinking model think; a short reply budget could go on thinking alone, and
  the answer came back empty (the Steward's 700 tokens). Each of those now sends `"think": false` (16 bytes) for a
  model whose dialect says off, on a host that speaks Ollama's own API, read from that model's own record, in a
  sub-agent too. `models.think.<ref>` and an effort you chose this session still come first. The session's own turn is
  sent what it was sent before. One request still sends none: the constrained JSON repair call. What else moves with
  it: the escalation judge of such a model now answers instead of returning nothing, so a low-confidence escalation
  (to the model you set for it, which can be a paid one) can follow where an empty answer read as confident. Not
  built: `think: false` on every small call whatever the dialect says; it would override a `native` you set.
- **The Steward's chat reads the card of every host with `ssh` (P2).** The chat (Local -> Steward, `halo ollama
  steward chat`) took its hardware cards only from hosts with calls (the Steward's own not counted) or a server-log
  event naming a model in the last 24 hours. A host that only serves the Steward's model, or one you just added, could
  be missing from what its model read, and the model said it was not listed. Now every `ollama.hosts` entry with `ssh`
  that has no block yet gets its card after the others: at most three hosts, each at most 8 lines of 160 characters;
  further ones are named in one line that points at the chat's `card` tool. Receivers: the Steward's model and, with
  "Ask a bigger model", the session's main model (its price line counts the block). The Steward's job and its note
  read the same hosts as before.
- **An empty answer in the Steward's chat says what is known.** The chat said "the model answered with a tool on its
  last round" for every empty answer. It keeps that line only when the last round really asked a tool. Otherwise it
  says how many tokens the model wrote and that a thinking model can spend its whole reply thinking: `the model wrote
  700 tokens and none of them was answer text; a thinking model can spend its whole reply thinking (turn it off: halo
  models dialect ol:small-model:4b@gpu-box --set thinking=off)`. The command is named only where it changes that
  model's next call: an `ol:` model on a host that speaks Ollama's own API, with no `models.think` choice for it
  that sends a think field (`default` sends none) and a dialect that does not say off already. With no token count:
  `the model's answer was empty`. At most 240 characters.
- **A reply cut by its own budget is no longer called a small window.** The Steward's window rule counted every cut
  reply (`done_reason: length`) as the window's and proposed a larger `num_ctx` for it, which `auto` mode applies: a
  reload at a larger window that could not have helped. A real hand-out showed it: a 640-token prompt, a reply cut at
  its 16,384-token budget, a window of 98,304, and the line "the window 98304 is too small for the prompts". Now a
  cut reply whose prompt (the larger of the server's count and Halo's own estimate) plus reply is under 90 % of the
  window sent is the reply rule's finding alone ("1 replies cut (0 at the window's end)"). A cut near the window's
  end, and one with a count missing (the window, the reply or the server's count of the prompt), stay the window
  rule's evidence.
- **A call of the Steward's model no longer leaves a session file.** Every such call (a note, a chat turn, the host's
  duty, the tuner) left the transcript its bare session starts, about 50 KB, in the `sessions` folder of the Halo
  home, where it was listed as a session. It is removed when the call ends. Files that earlier versions left stay.

### Added

- **`"hand_out": false` keeps a host out of hand-outs (P3).** Put it on the host's entry in `ollama.hosts` (by hand in
  `config.json`; with a key or without; only JSON `false` counts). `halo_models` and `halo_capabilities` then list the
  host as left out with "its entry says hand_out: false", `halo guest status` and the doctor say the same when no host
  qualifies, `halo_hand_out` refuses its models with one line (`<ref> cannot take a hand-out: its entry in
  ollama.hosts says hand_out: false; halo_models lists the models that can`), and a hand-out's worker never calls it.
  Your sessions, the Steward, `/local` and a planner's pricing keep using the host: a host that only serves the
  Steward can be shielded this way. The host Halo makes from `OLLAMA_HOST` has no entry: give it one to shield it. No
  command or Studio control sets the mark yet.
- **`halo_models` marks your Steward (P3).** `"steward": true` on the row of the Steward's model and on its host's
  block (or on that host's `left_out` entry). The model is a running Steward job's, else `ollama.steward.model`, else
  a local `compactionModel`; read from config, with no host read. A model the Steward picks by itself is marked only
  while its job runs; `none`, `off` or a model that is not an Ollama model: no mark. The tool's description says it in
  one sentence (597 of 600 characters).
- **One line from the Steward in a finished hand-out's result (P4).** With `ollama.steward.job` on, a hand-out
  (through `halo mcp serve` or the Claude Code plugin, Studio open or not) whose own turn calls carry a cut prompt, a
  reply that hit its budget or a CPU spill ends with `server.steward_note` in `halo_job_result` (and in a `wait`
  answer of `halo_hand_out`), at most 300 characters. First Halo's own rules, run once at the job's end inside the MCP
  server on that job's calls alone: no model, no request, nothing written. Then the Steward's model, only when: it is
  set by config (as for the mark above); it is an Ollama model of your own local host (never an `hf:` model, never a
  cloud model; a host that says `"hand_out": false` still serves it); no other hand-out runs on a host that is one
  machine with its host by their addresses; its host and the hand-out's are not one machine by their addresses, or it
  is loaded there now (one read of its loaded list); and the server is not already writing another job's line.
  Otherwise the line says why it was not asked. What the model says is said as what that model said; its proposals are
  dropped, nothing is applied. The job's end waits up to 8 seconds for the model's line and not at all when the server
  is closing; a line that comes later is in the next `halo_job_result`; a call that returns nothing after its 60
  seconds ends the line with "gave no line (no answer came within its 60 seconds, or the answer held no line)". No
  always-on helper: no Steward job starts for this, and the one thread per line ends with the server. The call's
  session build runs the short reads every session build runs: `git` in the Halo home and the card of the Steward's
  host (`nvidia-smi` at most once a minute, over `ssh` for an entry with `ssh`), each with its own limit of seconds,
  and the OS version from Python (on Windows that can be one `ver` command per process, with no limit of Halo's); no
  pack policy's process starts. With the setting off (the default), or with none of those events, the result is as
  before.
- **`halo doctor` names a proxy entry and a native entry that are one machine (P5).** With hand-outs on, one warning
  row when an entry marked `"dialect": "openai"` and a native Ollama entry that both qualify for hand-outs are one
  machine by their addresses. It names the two entries, never an address, and says what follows: through the proxy
  entry Halo cannot read what is loaded, so a hand-out's load guard does not hold there, and the profiles saved under
  the native entry's name do not apply to it. `docs/GUEST.md` gives the two ways out.
- **The Steward's model in three groups, and Make Steward (P6).** Local -> Steward -> THE STEWARD'S MODEL shows its
  candidates in three blocks: DEDICATED HOST (no session or role model is set to run on these hosts), LOCAL,
  CO-RESIDING (on a machine your session or role models run on) and CLOUD (closed at first draw). Halo tells the
  groups from `config.json` and the addresses alone. A host whose models could not be read is named under its group.
  **Make Steward** replaces Use: one press writes `ollama.steward.model` and the model's thinking by one rule
  (`models.think.<ref>` = `off` on a thinking model, `low` on gpt-oss; nothing on a model Halo does not read as
  thinking, when the same ref is also your session's, a role's or the compaction model, or on an OpenAI-dialect host).
  The words next to the button say what the press will write; the answer says what it wrote. An installed row whose
  model does not fit at the Steward's window by Halo's arithmetic shows the command that makes a full-GPU twin (`halo
  models twin <model> --window 8192 --host <host>`), except on an OpenAI-dialect host or for a twin; Studio does not
  run it. The CLOUD block holds the model picker with cloud rows only and their prices, the lines that say what a
  cloud Steward costs, and a Make Steward that writes the model only. `halo ollama steward candidates` ends each row
  with `[dedicated]` or `[co-residing]`; `--json` rows carry `group`.

### Changed

- **`halo_models` and `halo_capabilities` list native Ollama entries first (P5).** Entries marked `"dialect":
  "openai"` (a proxy in front of an Ollama) come after them; inside each kind your `ollama.hosts` order stays. Host
  blocks, model rows and left-out entries follow, so an answer cut at its 40 rows or 8,192 bytes drops the proxy's
  rows first. The order your sessions use, their default host and the model a hand-out takes when it names none do
  not change.
- **The button on a Local -> Hosts card reads Load (P7).** It read Warm, which small type made look like Warn. The
  words under the card, the keep-alive pick and the line for a host that gave no Ollama answer say Load too. The
  terminal command keeps its name (`halo local warm`), and the warm / cold words elsewhere stay.

### Known limits

- Thinking off: an OpenAI-dialect host entry and an `hf:local` server get no `think` field (Halo sends none on those
  wires); the constrained JSON repair call sends none; whether `think: false` cuts gpt-oss's thinking, or is refused
  by an Ollama for a model without the thinking capability, is not known.
- The Steward's chat: at most three extra ssh hosts' cards; a host without `ssh`, without calls and without a
  server-log event that names a model is still not among the cards; an ssh host that does not answer can hold a
  question up for about 25 seconds; an earlier wrong answer is sent again as an earlier turn for up to four questions.
- "One machine" is told from the addresses alone (the doctor's row, the Steward's groups, the Steward's line): a
  remote machine's name and its address, another interface, WSL or a container read as two machines. There the
  Steward's model can be asked with no read of its loaded list and load beside the worker's model.
- The Steward's line: a cut prompt on an OpenAI-dialect host is not seen; with `ollama.ledger` false there is no
  line; a cloud or `hf:` Steward model is not asked, nor, while no Steward job runs, a model the Steward would pick
  by itself; one line at a time per MCP server; a client that reads the result in the moment before the line is
  decided gets no `steward_note` yet; the MCP server keeps one small session object for each line it asked for until
  it ends (about 0.15 MB each).
- The reply rule's words for a cut reply ("the reply had no room") do not tell a reply that reached its own budget
  from one the window squeezed; its count "at the window's end" does only when the server's own counts fill the
  window.
- The shield: after `halo update --to v3.6.0.37` a host without a key and with a local address takes hand-outs again.
- Make Steward: the row in use has no button; on an OpenAI-dialect host it does not turn thinking off; the twin is a
  shown command, shown by Halo's fit arithmetic (the file's size and the context at 8,192). That arithmetic is too
  high for some models. Seen on real hosts: for one Gemma 4 model (sliding-window layers) it said 12.1 GB where Ollama
  had it loaded in 7.2 GB at a window twice as large, and for one Qwen 4 model 30.9 GB where Ollama had it loaded in
  20.1 GB. Such a row says "does not fit the card" (or "does not fit beside <model>") and shows a twin for a model
  that runs wholly on the GPU; a tag you named yourself (not Halo's `-halo` name) is not recognised as a twin.
- The Load button's hover names `halo local warm`.

What was run for real, by the builder and not by a person using Halo: on two real machines with real local models,
with a script as the MCP client (not Claude Code), on this round's code as it stood before its last fixes.

- Thinking off: on a real Ollama host the Steward's call carried `think: false` from the dialect record alone, where
  the code before this round sent no `think` field in the same home. The empty answer itself was not provoked again.
- The chat: the card of an ssh host with no calls but the Steward's own was in the chat's context, and one question
  about that host was answered in one call (the code before this round needed two calls and a tool).
- `halo_capabilities` and `halo_models`: the two native entries listed, the proxy entry left out with its reason,
  the `steward` mark on the model's row and on its host. With `"hand_out": false` on the Steward's host: the host
  under `left_out` with its reason, a hand-out to a model there refused at once with nothing loaded, and the
  Steward's model on that host still answered the chat.
- The Steward's candidates: from the command, the rows with their groups (dedicated, co-residing); from a running
  Studio's own API, the same number of rows in the same groups, each with what Make Steward would write. The press
  itself was not made: Studio refused the script (a write needs the owner's proof, which the script did not have).
- Two hand-outs whose reply hit its budget, with the Steward's model on a second machine: the rules' line came with
  the result, the model's line in a later `halo_job_result`. The first run showed the wrong cause that "A reply cut
  by its own budget" above puts right; the second, on the corrected code, named the reply's budget and left no
  session file.

What was not run:

- Linux: the whole suite ran in WSL on the build machine, on this version's code but for its last small fix (the two
  test modules of that fix ran there after it): bridge 102 of 102 and terminal 253 of 253 passed; of the other 9,118
  tests 8,777 passed, 332 were skipped and 9 failed. The nine fail the same way there on 3.6.0.37's code: six of
  Studio's copy tests and three that expect a browser in a default place (that box has one only through
  `HALO_CHROME`).
- Of the tests skipped there, 249 need node, which that WSL has not. The 28 modules that hold 227 of them ran on
  Windows (415 tests, all passed); the other 22, in five modules that drive a browser or open windows, ran on
  neither. The two tests that build the wheel were skipped there (no setuptools) and passed on Windows; two tests of
  the update's pip lock were skipped for the same reason and ran on neither.
- Hosted runners: one run, on this version's code before its last changes of words (notes, docs pages, one code
  comment). Every Linux and Windows job was green, and so was every macOS job that had run when this was written: the
  real-use checks, the upgrade check and two of the four suite shards (of the other two, one had found no runner and
  one was still running). The run on the final commit follows the push.
- On the build machine's Windows: each change's own test modules and the ones named above, not the whole suite.
  macOS: nowhere but on the hosted runners.
- In a real browser on real hosts: nothing. Studio's Steward page and the Load button were driven in headless Chrome
  in WSL, on stand-ins. Not run for real: Make Steward's press; a full-GPU twin made from the shown command; the
  order of a proxy entry and a native entry that both take hand-outs, and the doctor's row for two such entries on
  one machine; a Steward line for a cut prompt or a CPU spill, for two hand-outs at once, with Claude Code as the
  client, or with the Steward's model on the worker's own machine. No person has used these changes.

## [3.6.0.37] - 2026-12-09

Four faults put right and eleven additions, from an audit of 3.6.0.36 against an article on harness engineering.

Going back: `halo update --to v3.6.0.36` goes back. This version stores things 3.6.0.36 did not, and 3.6.0.36 reads or
ignores each. Shown against 3.6.0.36's own code: an optional `"before"` on a step line of `/rewind`'s
`shadow-index.jsonl` and the extra commits it names; a conversation taken back, in compaction's own stored form (a
`compacted` node with trigger `rewind` and the kept part written again as its tail); three new snapshot kinds,
`scoped_rule`, `skills` and `todos`, and the corrected Skills sentence in a new session's system text (sent as user
text there); a first line `[error class: <class>]` in a failed tool result; the five contract fields in a logged Agent
call (run without them there); two new keys, `test_run` and `own_answers`, in a helper's `agent-<id>.evidence.json`
(dropped on reading); `repeat.by` in a workflow file you copied (run as the old self-check); `ok: null` in the tests
row of an Orchestra `report.json` (in 3.6.0.36's Studio page too); `permissions.ask` entries the permission card
writes to `<project>/.claude/settings.local.json` (a key 3.6.0.36 obeys); the settings keys `agents.max_minutes`,
`turn.format_after_edit`, `turn.tests_before_stop` and `turn.ready_hooks_folder` in `~/.halo/config.json`, written
only when you set one (read by nothing there). Read in 3.6.0.36's code, not run: Halo's lines as text in a helper's
hand-back; new step values of a `rewind` node (printed as text); a `map_step` frame with state `waiting` (drawn as
"next"). In the browser only: Run it's last "Wait for me before:" pick.

After going back, what differs: in Studio's Feed backlog of a session that ran on 3.6.0.37 a failed call's row starts
with its `[error class: ...]` line; a held run is not possible (`--hold-before` is an unknown argument; a 3.6.0.37
Studio left running across the update starts a held run without the hold); a rewound session's trace, export and
resumed transcript show the kept part twice, under a "compaction (rewind)" row; old hand-backs keep Halo's lines as
text; a first edit cannot be put back; helpers have no time limit and no retry; the ready-made hooks and
settings.json's `fallbackModel` are off, and the saved ask rules keep asking; a copied workflow with `repeat.by` has
the step's last agent answer its own check; an Orchestra report written here says "tests pass" on its second line
beside the not-checked row. A session begun on 3.6.0.37 and continued on 3.6.0.36 keeps the tool list it was started
with: its model is still offered the Agent tool's five contract fields, which do nothing there (no test command is
run, no limit holds), and when its main is a local (lean) model it is sent those fields and the skills list with
every request, which 3.6.0.37 kept back from a lean main. A session started on 3.6.0.36 has neither.

### Fixed

- **`/rewind` and `/undo` put back what a file held before its first edit (P1).** Since `/rewind` came in 0.3.0 Halo
  kept a file's content only after each edit, so the first edit of a file could never be taken back: a rewind to the
  start of the first turn, or `/undo` of the first step, left it in place. Halo now keeps what each file held just
  before an edit. A file a step made is deleted; a tracked file that was clean before a Bash command comes back as its
  last commit holds it. A file over 10 MB has no copy from before its first edit; the card says
  `not kept (over 10 MB): <path>`. The handbook said `/rewind` also restored the conversation; no released version did
  (docs/CORRECTIONS.md).
- **A rule with `paths:` reaches the model (P2).** `docs/CONFIG.md` has said since 0.7.0 that a `.claude/rules/*.md`
  rule with `paths:` is given when a matching file is first touched. Nothing called the lookup: such a rule was held
  back and never given in any released version. Now it is given when a successful Read, Edit, Write or NotebookEdit
  first touches a matching file or a Glob returns one; again after a compaction, `/clear` or a conversation rewind.
  The model gets one user-role block a rule: `## <rule path>`, the line `(a rule for files matching <globs>; given
  because you touched <path>)` (five globs at most, then `and <N> more`) and the rule's text, cut at 8,000 characters;
  at most 3 rules and 24,000 characters in one step. A local (lean) session gets the same, as it gets CLAUDE.md. A
  helper that skips CLAUDE.md (Explore, Plan) and a `--bare` session get none.
- **Main is given its list of skills (P3).** Main's system text has said since 0.3.0 that skills are "listed when any
  are configured"; nothing listed them. At a new session, after `/clear` and after a compaction main now gets `The
  following skills are available for use with the Skill tool:` and one line a skill, `- <name>: <the first sentence of
  its description>`, sorted: at most 40 lines of 150 characters (6,104 characters at most; past 40, `- and <N> more:
  the Skill tool finds any skill by its name.`). Never a helper or `--bare`. A local (lean) main is sent nothing new:
  its copy leaves the list out. The sentence's direction is corrected: "reachable as a `/name` slash command and, when
  not marked disable-model-invocation, through the Skill tool too".
- **`fallbackModel` in settings.json is read (P4).** It was merged and read by nothing since 0.3.0 (`docs/CONFIG.md`
  has named it since 0.7.0); only `--fallback-model` worked. A session started in the terminal, with `halo -p` or from
  Studio now switches to it when its retries in a turn are used up, and says so in one line. One model, a comma list
  or a JSON list; the flag wins. Helpers and workflow steps do not take it.
- **`/undo` twice goes back two steps, and `/redo` works** (the second `/undo` restored the same step again). **A
  helper's Bash command in its own worktree no longer lets a later rewind delete your untracked files** in main's
  folder, and a helper's edits are filed under main's turn.
- **A rewind writes only what it undoes.** `/rewind`, `/undo` and `/redo` put back or delete only the files of the
  steps they undo; every other file stays as it is on disk, your own edits included. Before, a rewind to turn 2 also
  put back a file Halo edited in turn 1 and you edited by hand since, while its card named only turn 2's files. The
  card lists exactly what the rewind writes or deletes.
- **A helper that crashes ends properly.** Main read `Sub-agent dispatch failed: ...`, nothing was recorded, the
  terminal's card kept ticking and a background helper's crash was never told. Its record, its outcomes row
  ("failed"), its end and its meta are now written; main gets the marked result, and a background crash a notice.
- **Orchestra no longer runs a repo's test without a hook's rewrite.** When a PermissionRequest hook allowed the test
  command with a rewritten one (a sandbox wrapper, say), the original ran without it. Now neither runs, and the
  failing line says a hook rewrote it and the rewrite is not run unseen.

### Added

- **A helper's hand-back carries Halo's own record (P5).** The first line main reads inside `<task_result>` is Halo's,
  from what it recorded of the helper's calls: ``[Halo's record: tests: `python -m pytest -q` exit 0, 12 passed ·
  written: src/a.py, b.py (+40 -3)]`` (the last three test runs with the counts the command printed, the first three
  files written with the lines git counted, or "not known"). At most 600 characters; a fan-out result stays within
  30,000. The terminal's "sub-agent finished" note shows it, and Studio's sheet on the map under Last said. A local
  model gets the same line.
- **A time limit and one retry for helpers (P6).** Settings -> Agents and roles -> Helper time limit
  (`agents.max_minutes`, default 60 minutes, 0: none). Past it a helper makes no more model or tool calls; the time
  it is paused from Studio or waits for your answer to a card does not count. A helper that crashed or ran out of
  time is resumed once with its transcript and `Halo: your run ended (<why>). Continue the task and hand back your
  result.`; main reads first `[Halo retried this helper once: its first run crashed (<Type: msg>)]` or one of three
  other forms (600 characters at most). Not after the turn limit, a stop or refused calls. For refused calls main
  reads `[N calls of this helper were refused: Bash (<command>), ... Halo did not retry it. Ask the person what to
  do before you try this again.]` (three calls named), and you see `↳ helper worker: 2 calls refused; Halo did not
  retry it` in the terminal and Session's Feed.
- **Optional contract fields on a hand-off (P7).** The Agent tool takes `files` (50 paths of 500 characters),
  `acceptance` (10 checks of 300), `test` (one command of at most 2,000 characters), `max_turns` (1 to 40) and
  `max_minutes` (1 to 60, never above the helper time limit). The helper is told them after its task, as a hand-out to
  a local model is. `test` runs in the helper's folder after its last run, decided as that helper's own Bash call:
  allowed, it runs (120 s at most) and main reads ``check: Halo ran `<command>` after the hand-back: exit 1 · its own
  answers: 1 yes, 1 no`` in the record; else `not checked (as this helper's Bash call it would ask)`, `(the helper was
  stopped)` or `(the command could not start: ...)`. A cloud main's Agent tool grows by the five fields (607
  characters); a local (lean) session's Agent tool has none of them, byte for byte as in 3.6.0.36 (`halo gym handout`
  was not run for them).
- **The todo list comes back after a compaction (P9).** While any item is open, the model gets after the files-read
  list `Your todo list (your last TodoWrite call; send the whole list when you change it):` and one `[x]`, `[~]` or
  `[ ]` line an item: at most 30 items of 200 characters (6,250 characters at most). The list is the session's, or
  after a resume the last TodoWrite call that did not fail; `/clear` drops it, and after a conversation rewind it is
  the list of the kept messages. A local (lean) session gets the same.
- **A hold before one workflow step (P11).** Studio's Run it has "Wait for me before:" where the run is confirmed
  (steps 2 to n; the pick is kept for that workflow in this browser). In the terminal `halo workflows run <name>
  "<task>" --hold-before 2` asks `Step 2 (<name>) waits for you. Go on? [y/N]`; anything but y ends the run as
  `stopped while waiting before step 2 (<name>)`; with no terminal the run does not start. The hold is for that run
  only, never in the file. While it waits nothing is spent; in Studio the run's row, its box on the map, the Feed and
  the attention list say `waiting for you before step 2 (<name>)`, and the button beside Stop reads Go on. Nothing
  about it is sent to a model.
- **`/rewind` takes the conversation back too, and works from Studio (P12).** `/rewind turn N` of a turn of this run
  asks `[1] Files and conversation   [2] Cancel   [3] Files only   [4] Conversation only`; the conversation half takes
  back that prompt and all after it, and says `↩ Back to the start of turn N -- restored <k> file(s), deleted <d>,
  conversation now ends before "<first line>".`. It waits for a running turn or helper. In Studio, Session -> Prompt:
  a prompt's row has Rewind to here, a dialog that lists what it would put back or delete, the picks Files and
  conversation, Files only, Conversation only, and Rewind; also for a prompt from before a resume, in a terminal
  session or one Studio started. A session Studio started now records its edits for `/rewind`. The next request is,
  byte for byte, the one sent before that prompt; nothing new is sent.
- **"Always ask" from the terminal's permission card (P14).** A card with a suggested rule has a fifth answer on a
  line of its own, `[5] Yes, but always ask`: this call is allowed once, and each rule of the suggestion is learned as
  an ask rule and written to `permissions.ask` of `<project>/.claude/settings.local.json`. The line after reads `✓
  allowed once, always ask <call>`, the hint `1-5 answers the request above`; Studio's Feed shows "Answered in the
  terminal: Allow once, always ask". Nothing new is sent to a model.
- **Two ready-made hooks, off by default (P15).** Settings -> Steer and turn: Format after an edit
  (`turn.format_after_edit`), Tests before a stop (`turn.tests_before_stop`) and Folder of the two commands
  (`turn.ready_hooks_folder`), all empty, read at the next session; also `halo config set`. Each is one program run
  without a shell in the session's folder, found in PATH's folders only. The formatter runs after each successful edit
  with the file's path last; when the file changed the model reads on that edit's result `Halo ran the format command
  on <path>; the file changed. Read it again before you edit it.` (300 characters at most). The tests run when main
  wants to end its turn; a non-zero exit sends back ``Halo ran the test command before your turn could end: `<cmd>`
  exited <n>. Its last lines:``, those lines and `Fix what fails, then end your turn.` (1,800 characters at most), at
  most 2 times in one turn; then the turn ends with ``tests before a stop: `<cmd>` exited <n>, still failing after 2
  tries``. A time-out (600 s) or a start failure reads `not checked`. A local (lean) session gets the same two texts.

### Changed

- **A check's "no" goes back to the builder (P8).** A repeating step's check can be answered by another agent:
  `repeat: {until: ..., max: ..., by: <agent>}`, or "checked by" in Studio's Repeat row; the drawn step says ",
  checked by <agent>". From round 2 the step's agents get `What <agent> said when it answered the check:` and its
  answer (1,200 characters at most); another agent asked is also told to say what is wrong and where in ten lines. In
  `test-first` and `bug-fix` the coder's step is now checked by the tester, at most 3 times. The run still reads
  `verified: self-reported`: the tester's yes is an agent's assessment. Copies of those presets made before this
  version keep their old steps.
- **Orchestra says "not checked" when a goal has no test command (P10).** The check "Tests pass on the finished
  branch" read PASS with the note "no test command"; Halo ran nothing. It now has no mark and reads `not checked: the
  goal has no test command`, in `halo orchestra report`, the run's events and Studio's Report and Test pages. A goal
  with a test command reads as before.
- **The model is told a failed call's class (P13).** A failed result the model reads now starts with `[error class:
  <class>]`, one of `read_before_edit`, `multiple_matches`, `not_found`, `timeout`, `mcp_error` (31 characters at
  most). Never on a success, on `other`, on a call Halo rejected itself, on an error a hook made, on a command you
  stopped or on a helper's hand-back. The terminal's card, `/tasks`, Studio's Feed, stream-json and hooks keep the
  tool's own words. A local (lean) session gets the same. A command that ran out of time and printed "not found" is
  now `timeout`.

### Known limits

On docs/KNOWN-LIMITS.md, in short:

- `/rewind`: the model and tool list are not taken back. The kept part shows twice in the trace, export, Studio's
  record and a resumed transcript; `/stats` counts a conversation rewind as a compaction. Studio cannot rewind a `-p`
  run, a Claude Code session, a single step, `/undo` or `/redo`. Not put back: a file over 10 MB; of a Bash command, a
  file changed before it, deleted or renamed by it, ignored by git, outside a git repo, past the 5-second budget, or
  in Git LFS.
- Helpers: the record lists test runs and files written only, with the counts a command printed. The time limit is
  checked between steps. A retried helper may do some work twice. Main's turn is not ended for refused calls.
- A held run waits with no time limit; in Git Bash's own window without winpty a `--hold-before` run does not start. A
  check's answer is an agent's, whoever gives it. Not used: the fallback model an agent's More box saves; a CLAUDE.md
  in a folder below the start folder.
- Ready-made hooks: one program, no shell; on Windows an argument with `%`, `!`, `"` or a line break is not given to a
  `.cmd` or `.bat` program; one folder; a model can change the commands as it can change a hook today; project files
  the command loads run after a model edited them; no lock.

What was not run:

- Linux: not on a hosted runner before the push (the hosted run follows it). The whole suite ran in WSL on the build
  machine, on this version's code: bridge 102 of 102 and terminal 253 of 253 passed; of the other 9,080 tests 8,738
  passed, 332 were skipped and 10 failed. Nine of the ten fail the same way there on 3.6.0.36's code: six of Studio's
  copy tests and three that expect a browser in a default place (that box has one only through `HALO_CHROME`). The
  tenth, an older test of the notice for a measurement that was cut off, fails when it runs in the ten minutes before
  midnight (it ran at 23:56); run again, it passed.
- Of the tests skipped there, 249 need node, which that WSL has not. The 28 modules that hold 227 of them ran on
  Windows (415 tests, all passed); the other 22, in five modules that drive a browser or open windows, ran on
  neither. The two tests that build the wheel were skipped there (no setuptools) and passed on Windows; two tests of
  the update's pip lock were skipped for the same reason and ran on neither.
- Not run on macOS. Windows: each change's own test modules and the ones named above, not the whole suite. Studio's
  changes were driven in headless Chrome in WSL, on test rigs only. No real model was called, no real formatter or
  test suite was run by a ready-made hook, and no person has used these changes in a real terminal or browser.

## [3.6.0.36] - 2026-12-02

Eleven points from the owner's own use of 3.6.0.35. Nothing new is stored by this version: 3.6.0.35 reads everything
it writes, so `halo update --to v3.6.0.35` goes back. Studio's two new view choices (Full output, Timeline) are kept
in the browser only.

### Changed

- **Halo looks for local model servers only when you chose them.** Unless you set one up (an Ollama host, a local
  server entry, the `OLLAMA_HOST` variable, or a probe port list), nothing local is contacted when a model list is
  built (Studio's models, Roles, `/model`, `halo models`), when Setup opens, by `halo doctor` (also inside
  `halo init`), by a models refresh or Setup's Check, by the Local tab, or at the end of `halo ollama` and
  `halo local --terminal`. Each of these says in one line that no local server is set up. What you ask for still
  runs: Setup's "Find Ollama servers" and "Scan this network", `halo ollama discover [--lan]`, a pool scan, adding a
  host by its address, and a turn on a local model you name. A setup that already has an Ollama host works as
  before.
- **The Hello check tests more than one model.** Setup's Check step, `halo check` and `/check` now call, one after
  another: your default model, each model the map in use gives an agent, and Halo's default model of Databricks,
  OpenRouter and Anthropic when that provider is set up and none of those models is its own. A model of any other
  provider is called when it is the default or on the map; a local model is never added on top. One line per model;
  the check is red when any fails and its first line names them. The price is shown before it runs (the number of
  tiny calls and their sum; an unknown price stays unknown). A model silent for 2 minutes is stopped and its line
  says so.
- **Setup shows every workflow.** Setup's Map step (what `halo init` opens) lists under the maps every workflow Halo
  has, "Workflows (N)": the eight that ship, yours, the project's and an enabled pack's, each with where it comes
  from and what it is for. It is the list `halo workflows list` prints, read-only; nothing is chosen there.
- **A click on a full path opens its folder.** In the terminal's transcript and in Session's Feed in Studio, a click
  on a full path of a file or folder that exists opens the system's file manager at the folder that holds it (the
  file selected on Windows and macOS). A drag over a path still copies it and never opens anything. A path that is
  not there, a network path, or a place where no window can open gets one quiet line saying why. From Studio the
  window opens on the machine that runs Studio (the route needs the owner proof, like every route that starts a
  program). In the terminal a Windows path that a reply's Markdown drew without a backslash (the one before a name
  that begins with punctuation, as in `\.config` or `\_temp`) is found as it is on disk.
- **The terminal's chat box is larger and takes a click anywhere.** It is 3 rows tall when empty (was 1) and grows
  to 12 (was 8). A click on any part of it, the empty room and the prompt sign included, gives it the keys and the
  blinking cursor; a click on the transcript no longer takes the keys away (Tab still reaches the transcript).
- **Session's Feed has a one-row head.** Gone: the Steer button, the Thinking button, the agent and kind
  drop-downs, Change session and the LIVE word. Left: the counts, the "only <agent> x" chip while it applies, the
  mode, the session, Follow, Full output, Timeline, Screenshot, Export (the last two as icons). To steer, use
  "steer ▸" on a row or the `s` key; the Steer box with Pause and Stop opens at the Feed's foot as before. "N other
  sessions running" shows only while another session is open and opens the list of sessions.
- **The Feed shows more, and has Full output.** A thought and a message between agents show 8 lines before "show
  all" (was 4); a hand-back shows about twice as much and has "show all" when it is longer (it was cut with no way
  to see the rest). Full output shows every row whole, the later rows too, with every tool result open. The Feed
  keeps up to 20000 characters of a text or result (was 1600 and 4000); a row cut beyond that says so and that the
  session's transcript has it all.
- **The Session timeline is behind a button.** The strip is not drawn until the head's Timeline button turns it on.
- **No number on the Agents icon** in Studio's left rail. Agents' own tabs and the drawing are unchanged.

### Fixed

- **`/clear` starts the agents' drawing fresh.** After `/clear` (and an in-app resume of another session) Agents and
  Session's live drawer kept every finished helper of the conversation before and went on counting its groups, so
  a new helper could land in an old group's box. The finished helpers now leave, the groups count from 1 and main's
  turn counts start over. A helper still at work stays, with the rows above it. Nothing on disk is touched.
- **A click whose report arrives in two halves (Windows).** A mouse report split right after its first character,
  with a pause between the halves, was read as an Esc key and the click or its release was lost (a lost release
  left the cursor hidden). Such a report now waits for its rest, half a second at most.
- **The file name at the end of a path in a reply** (for example `report.md`) no longer opens a web page when
  clicked in the terminal.

### Not verified in the making

- The report "only the exact left corner of the terminal gives the cursor back" was not reproduced: no fault that
  depends on the column was found. The click and focus changes above were made and tested with Textual's pilot;
  whether the split report was the cause on the owner's terminal is not known.
- Not seen in a real Windows Terminal, and not run on macOS. No real file manager was opened in any test. No real
  model was called for the Hello check: the 2-minute stop uses the session's own interrupt and was shown with a
  stand-in.
- The Studio changes were driven in headless Chrome on Linux only, on the test rigs, not in a session of real work.
- With the Steer button gone from the head there is no one-click way to main's Pause and Stop when no row of main is
  in view.
- At the Feed's default width the session's name in the head has almost no room; the whole line is in its hover.

## [3.6.0.35] - 2026-11-30

One fix, found by a validating run on 3.6.0.34. No new capability.

### Fixed

- **A path rule in a project's own settings file protects the project's files.** A relative path in a rule from
  `<project>/.claude/settings.json` or `settings.local.json` (`Read(.env)`, `Edit(protected/**)`, also written with
  `./` or a leading `/`) was read against `<project>/.claude`, not against the project folder. A deny `Read(.env)`
  there did not refuse reading the project's `.env`, and an ask `Edit(protected/**)` did not ask before a change in
  `<project>/protected/`; under command consent a command that wrote there was not refused (seen in a real run).
  Such a rule is now read against the project folder. It stood the other way since at least 2.0.0. A rule that
  names a command (`Bash(python:*)`) was not affected. Rules in your own user settings
  (`~/.claude/settings.json`) are read as before, against `~/.claude`: that was not looked at for this release.

### Said on the limits page

- **A check whose test command was refused first**: when another command of the checking agent runs afterwards, its
  yes reads `met` and the run a success, and its no reads `not met` (seen with a no in one real run on 3.6.0.34).
  The page already said that "recovered" is counted by kind and that a yes can read `met` after a refused test
  command; it now says this order too. Nothing in how a run is settled changed.

### Not verified in the making

- The fix is tested with Halo's own loader of settings and the permission engine, in scratch projects, for the
  three spellings and both project files; no model was run for it. The real run that showed the fault is made
  again on this release's tag before any decision on it.
- A relative path rule in your user settings, a rooted one (`//...`) and a home one (`~/...`) were not run.
- No capability is called validated by this release.

## [3.6.0.34] - 2026-11-30

Corrections of words only: sentences of the docs, and words Halo prints, that a reading of 3.6.0.33 found saying
more than was shown. No new capability, and no behaviour changed.

### Fixed

- **Halo no longer calls a sub-agent's worktree isolated.** The note an Agent tool's result carries when a
  sub-agent's worktree is kept says "this sub-agent's own worktree"; with no git on PATH, `--worktree` and a
  sub-agent's option `isolation: worktree` say that git is needed to give it its own worktree; a log line says the
  same. A worktree is a second checkout, not isolation. The option keeps its name (`isolation`, Claude Code's own
  key).
- **Studio's refusal of the Pool preset as a role says what a pool is for** (one model too big for any one card),
  not that it serves one model across its members.
- **`halo mcp serve --old-tools` no longer says its tools "go with the next release".** They were still there in
  the next one. The line it prints on every start, the option's `--help` text, the line
  `python -m halo_harness.mcp.serve` prints and `docs/COMMANDS-mcp.md` now say they will go in a later release.

### Corrected in the README, the docs and the earlier notes

- **The corrections list is whole.** The two places the independent review found supported (`docs/PLANNER.md:170-173`
  and the table of `halo_capabilities`) have their entries, and the 3.6.0.33 entry for `docs/PLANNER.md:204` quotes
  the earlier sentence word for word, its first form kept beside it.
- **Sentences the review marked "not supported" that were still left are corrected**: the pool's line in the
  commands index, "any program that speaks MCP" in Companion Mode, the glossary's pool (and its packaged copy),
  "of any other client", the Studio pool page's line, and "verified outcomes" in the coach pack's README and three
  other pages. Each now says what its corrected copies say.
- **The limits page**: that a running Studio refuses a request made with an old launch token has not been shown in
  a real run (the 401 and the 403 are the design, tested on stand-ins); a few real runs were made on 3.6.0.33's code
  to try the tooling that collects the evidence, and they are not validation; `--old-tools` is still there, with
  no release named for it to go; a named agent beside an unnamed one is tested on stand-ins.
- **No sentence says a secret cannot appear somewhere.** Eight pages (Studio's security and Setup pages, Databricks,
  the handbook, config, the secrets of an isolated lane, the bug report, Copilot) say what Halo does with the value,
  by design, and what was shown: tested on stand-ins.
- **A narrowed tool list is a tool-level restriction, not isolation** (`docs/SUPERVISE.md`, "Isolated workers"; the
  heading and its anchor stay).
- **Consent's list**: its path item says "a path Halo can read in the command's own text", and the items tested on
  stand-ins name an agent's Write too. Eight places that describe a rule, a mode or a pack's policy now link to
  what these rules decide and what they do not (other pages that name a mode or a rule have no such link).
- Under the 3.6.0.32 notes' `--old-tools` paragraph a dated correction says the option is still there and that
  when it goes is the project owner's decision. `docs/CORRECTIONS.md` lists every sentence: where it stood, what it
  said word for word, what it says now.

### Not verified in the making

- Words only: no run of Halo was made for these corrections. The printed words are checked by tests on stand-ins,
  seen red on 3.6.0.33's words first. The other copies of each corrected sentence were found by searching for
  patterns: a sentence in words no pattern names can still be there.
- The line `--worktree` prints when Halo cannot make the worktree was not run: only the function that words it is
  tested. No model was run with the Agent tool's new words ("own worktree"), so whether a model reads them
  differently is not known.
- One independent review read these changes before the tag, and the commit that answered it was read again. They
  found three more places that named "the next release" for `--old-tools` (corrected above), and that a sentence
  this release had added about a path behind a variable said more than Halo does and is taken out: the permissions
  page says there what it said in 3.6.0.33, and what Halo does with such a path is not described.
- No capability is called validated by this release.

## [3.6.0.33] - 2026-11-30

Corrections only: what a workflow run says about itself, what the README, the docs and the earlier notes claimed, and
two faults found by running Halo for real. No new capability.

### Changed

- **A check that could not run leaves the task `not known`.** A step's check is answered by an agent. When a
  command of that agent was refused anywhere in the step and stayed refused, and no command of its own ran to its end
  in the round that decided the step, it could not look: its answer is still shown as it gave it, and the task now
  reads `not known`, whether it said yes or no. A refusal alone does not show that the work failed, and a yes given
  that way is not `met`. `halo workflows run` then exits 2 (a yes used to give 3; a no used to read `not met`). When
  its commands did run in that round and a later one was refused, its answer stands and the refusal is listed as
  blocking. Halo counts kinds, not commands: any command of that agent that ran there counts, whether or not it was
  the check's own. A refused change (an Edit, a Write) is not a check: it is counted as before.
- **A run's end reads the same everywhere.** How it ended, the task, how that is known, and whether it is a success:
  one line, in the same words, in the receipt, the last line `halo workflows run` prints (with the exit code), the
  Workflow tool's result, Run it's notification, the Feed, Live (on Auto, the run's member in its group) and Try it;
  Cost's row says a success or not a success and shows the line on hover. Nothing says `failed` for a run that ran
  to its end; before, the Feed and Live did. Only a success is drawn green, as before.
- **The receipt names who answered each check, and on which model.** When every agent of a run ran on one model the
  receipt says so in one line: each check's answer is then an assessment by an agent on that model, not independent
  evidence. The model named is the one Halo started the agent on.
- **The planner's ready line names the questions still open.** It said "the plan lacks nothing" while questions were
  open; "lacks nothing" meant only that no section was missing. It now says that, and names the open questions.
  Making a workflow from such a plan stays allowed. The plan's two readers are named as what they are: two calls on
  the plan's own model, each without the other's answer.
- **`halo mcp --help` and `halo mcp serve --help` say "for MCP clients"**, not "for any MCP client". What
  `halo_capabilities` answers about a host that needs a key says what the code does and what a search in tests
  found, not that the key can appear nowhere.

### Fixed

- **Tab then Enter that reach Halo together answer the waiting card.** A Tab in the box turns to a card that waits.
  The turn was made a moment after the key arrived, so an Enter right behind the Tab went to the box, answered
  nothing, and the card kept waiting. The Tab is now taken where it arrives. Found by this project's real-use check,
  which pressed the two keys an instant apart on one Windows run; sent together on purpose the Enter was lost in 9
  of 10 tries before the fix, and is taken every time after it (6 of 6 and 2 of 2 on Windows).
- **Ctrl+C on `halo workflows run` ends the run as stopped.** It ended with a Python traceback, the system's own
  exit code and no receipt (seen on 3.6.0.32 in a real terminal on Windows). Now what the run started is ended, its
  receipt is written and printed in the same words as every other end (`stopped by you`), and it exits 1, as the
  exit codes say. A second Ctrl+C while it ends ends it at once, still with 1 and no traceback. Ctrl+Break on
  Windows is taken the same way. `halo workflows try` stops its throwaway run the way Studio's Stop does, and a
  stopped Try it says the same end words, in the terminal and in Studio's head.
- **On Auto a workflow run that ran to its end is no longer called failed.** Its member in Agents -> 4 · Live and in
  Session's drawing said `failed` and its group counted `1 failed`, while the Feed said the run's end words. The
  member, its hover and its card now say the end words, the group counts it as `1 not a success`, and the line of
  what it does now reads `ran to its end in` and its time. While the pointer rests on the drawing the member keeps
  its height and says how the run ended; it takes the whole end words when the pointer leaves. The drawer's
  Dismiss, the Activity log, the steer line and a run's box on a map of yours say the end words too; the Agent
  panel's state says how the run ended (the whole end words on hover).
- **A step that was stopped reads `stopped`.** Its row in the workflow's box read `failed`, while the box's own
  count, the Feed and the receipt said stopped. It is drawn in the colour of a step that ended, not of one not yet
  reached. A step that failed still reads `failed`.
- **A Try it is not called failed in Attention when its run did not fail.** Its row said `Try it failed` for a run
  that ran to its end or was stopped at a cap; it now says how the run ended, as its end words do (`Try it ran to
  its end, not a success`, `Try it stopped at a cap`), with the reason under it as before. Halo's own journal line
  for a run that was not a success says the run's end words too.
- **A planner press in the instant after a call ends is taken.** A call wrote its last line, the page showed it, and
  the plan was handed back a moment later: an answer or a Review sent in between was refused with "it is asking"
  though nothing was running. A person is rarely that fast; a script is, and one test failed that way once on
  Linux. The press now waits for the hand-back, a second at most. While a call really runs it is refused at once,
  and so is a second press while the first is still being taken (a double press of Again starts one call). A press
  that was waiting when Studio closed is refused and starts nothing.
- **A stop that cuts a step's model call is read as a stop.** It could be read as that step failing, as its check's
  answer, or, in the last step, as the run running to its end. Studio's Stop gets the same correction. A run that a
  cost cap ended still says the cap, as before, whichever of the step's agents is listed first.
- **The installer no longer lets uv's own installer edit your shell startup files.** On a machine with no `uv`,
  Halo's installer installs it, and uv's own installer then added PATH lines to `~/.profile` and `~/.zshrc`
  without asking, also under `--no-modify-path`, though Halo's installer says it asks first (on Windows its text
  says it changes the user PATH). uv's installer is now run with its own switches that tell it to change nothing;
  the one change left is Halo's own step, which asks. On Windows the value those switches had in your session is
  put back afterwards. On Linux the fault was seen, and the patched script was shown, in a home made from nothing
  with no terminal, to leave no startup file. The Windows script got the same switch by reading it; it was not run.
  The documented one-line installer itself was not run from nothing for this release. If an earlier install added
  those lines, they only put `~/.local/bin` on your PATH. With no terminal to ask in, the installer's question is
  now answered no quietly; it used to end with a line about `/dev/tty`.
- **A usage error of `halo workflows run` or `try` exits 1** (it could not start). It gave 2, the code of a run that
  ran to its end with its task not met.
- The exit codes of `halo workflows run` are written in one place and printed and documented from it, word for word,
  with one sentence on when Halo's own errors (its folder, a file of its own) give 2 without a run's end words.

### Corrected in the README, the docs and the earlier notes

- **Sentences that said more than their evidence are corrected, and the trail is kept.** An independent reading of
  the evidence found sentences in the README, the docs and the notes of 3.6.0.32 and 3.6.0.30 that claimed more
  than any real run had shown (one model across several machines, picking a model by what succeeded, "any MCP
  client", "verified" outcomes, "independent" readers, runs said to be on a release they were not made on, exit
  codes no file had recorded). Each is corrected to what was shown. `docs/CORRECTIONS.md` lists every one: where it
  stood, what it said word for word, what it says now, what the evidence was.
- **Released notes are not rewritten.** Under each wrong paragraph of the notes of 3.6.0.32 and 3.6.0.30 a line
  that starts `Correction (2026-11-29, in 3.6.0.33):` is added; the released lines stay as they were.
- **`docs/KNOWN-LIMITS.md`, new**: the limits of this release in plain words, and first of all what has not been
  run for real for it.
- **What Halo's rules decide, and what they do not** (`docs/ARCHITECTURE-permissions.md`, new section). Modes,
  rules, hooks, a pack's policy and command consent decide whether a tool call runs; for a shell command Halo
  checks the paths it can read in the command's own text. A command that was allowed runs with your own rights: it
  can read and write wherever the system lets you, start other programs and reach the network, and a path inside a
  script or behind an interpreter's `-c` is not seen. None of them is isolation, a sandbox or a security boundary;
  a working folder and a worktree are not either.
- The list of what command consent never lifts says which item was run for real (one) and which are tested on
  stand-ins only, and that a command under consent can itself change files.

### Not verified in the making

- No capability is called validated by this release. The runs that would show it are made on this release's own
  tag, after it, against conditions written down before any of them.
- The new words of a run's end were built and tested with stand-ins, and the pictures of the Feed and of Live in the
  making were of rows put into a session. Late in the making a few real runs on one cheap cloud model were made on
  this code to try the tooling that will collect the evidence: they found two of the faults fixed just above (the
  member on Auto, the stopped step); the Try it row was found by reading the code while fixing them. They are not
  validation and nothing here rests on them.
- The Ctrl+C tests and the Tab/Enter check used a real terminal on Windows and on Linux, with a stand-in model.
  Ctrl+Break was not pressed by hand (it shares Ctrl+C's handler). A stop in the first instant of a run, before its
  session exists, is tested only at its guard.
- Nothing was run on a real Mac; the macOS tests ran on hosted machines only.

## [3.6.0.32] - 2026-11-29

A workflow run says what really happened and may run commands when you allow it for that run; other tools get one
door into Halo; a model you pick is the model you get. Nearly all of it comes from running Halo for real.

### Added

- **Three more workflows ship with Halo**: Test first (the coder writes the failing test, then makes it pass; the
  tester runs the tests), Bug fix (the tester reproduces the bug, the coder fixes it, the tester runs the
  reproduction and the tests again) and Idea check (the researcher looks at what exists and what it would take; the
  reviewer answers go, needs clarification or stop). They are in `halo workflows list` and in Studio's Workflows
  tab; Copy makes one yours. The format did not change.
- **Command consent for one run, off by default.** A step's agent cannot ask you during a run, so a command it
  would ask about was refused. Now you can name the agents of a workflow that may run commands without asking, for
  that one run: `halo workflows run NAME REQUEST --allow-commands coder,tester`, or the ticks in Studio's Run it.
  It answers only the ask that a permission mode makes for a command of a named agent. A deny rule, an ask rule
  of yours, a command that writes where an ask rule of yours for changes points, your own hook, a pack's policy,
  restricted mode, plan mode and a tool the agent does not have refuse as before; no agent gets a wider mode; a
  model cannot grant it; it is not kept anywhere as a setting and ends with the run. Know what you allow: a
  command can change files, so an agent that may not edit can still write one with a command; a path rule holds
  for a command only where Halo can read the path in it; and a command can reach outside the folder it runs in.
  Studio offers a tick for each agent whose commands the run would ask about. In a session at plan or don't-ask
  mode consent has no effect, and the line before the run says so.
- **`halo_capabilities`**, for a tool that uses Halo through `halo mcp serve`: what this installation can do
  right now, in a form a program reads (a versioned contract, the one execution policy `local`, the modes, the
  restrictions, the limits, the hosts that answer). Every row of its table says `tested`; a row says `validated`
  only against a recorded real run, and none does yet.
- **A host of yours with a key can take hand-outs when you mark it** (`"hand_out": true` on its entry in
  `ollama.hosts`). Halo itself checks, each time a job starts, that every address its name resolves to is this
  machine or your own network; a mark does not make a public address local. The key is not put in a worker's
  environment, its command line, a file it may read, a prompt, a result or a log. Keep it in Halo's env file: a
  key that is only in your shell's environment leaves the host out, with that reason.
- **Session's Cost drawer has a Model row**: the model now, its kind, window and price, and beside it the one model
  picker. Resting on a row shows what a switch would change before you pick; a pick switches at once and says so.
  A preview asks no model server; where Halo does not hold a fact it says "not known yet".

### Changed

- **A run says three things apart**: how its execution ended ("ran to its end", stopped, capped, failed), whether
  the task was done (met, not met, not known, no check), and how that is known (today: the agent's own word).
  Every call an agent was refused is recorded from its own record, not from its words, and is recovered (a call
  of the same kind later ran to its end in that step) or blocking. A run is a success only when it ran to its end,
  its task is met or it has no check, and no blocking refusal stands. `halo workflows run` exits 0 for a success,
  1 when the run did not run to its end, 2 when the task is not met or not known, 3 when the task is met by the
  agents' own word but a blocking refusal stands. A command that ran after a refused change recovers nothing:
  Halo cannot know the command made that change.
- **The tester's run counts.** In Test first, Bug fix and the workflow Halo makes from a plan, the tester's last
  step now has a check of its own, asked once: the run's outcome is the answer of an agent that did not build, as
  well as the builder's.
  Correction (2026-11-29, in 3.6.0.33): that agent runs on the same model as the builder and answers by its own
  word: a second assessment, not independent evidence.
- **`halo mcp serve` is the server the Claude Code plugin starts**: one server, the same tools, for any MCP
  client, with or without the plugin. The old raw tools (a shell, file writes, with no question from Halo) are
  off; `halo mcp serve --old-tools` still gives them FOR THIS RELEASE ONLY, says so on every start, and goes with
  the next. With hand-outs off a client is offered `halo_capabilities` alone, and the server opens no socket.
  A client is named by its own name in Studio, never "Claude Code" unless it says so.
  Correction (2026-11-29, in 3.6.0.33): no real client was run on 3.6.0.32; Claude Code through the plugin was
  run for real on 3.6.0.30; "any MCP client" is the design, not a shown fact (other clients are tested on
  stand-ins).
  Correction (2026-11-30, in 3.6.0.34): `halo mcp serve --old-tools` is still there in 3.6.0.33 and in 3.6.0.34,
  deprecated as before; it did not go with the next release. When it goes is the project owner's decision, not
  made yet.
- **One meaning per number** in a hand-out's result and in Studio: turns are the model calls the cap counts; after
  a job's end turns and tokens are the final counts. `docs/GUEST.md` has the table.
- **An empty model list says why**: `halo_models`, `halo guest status` and `halo doctor` name each host that was
  left out and the reason, and what would qualify.
- The shipped `code` workflow no longer says it works "in its own copy": no run makes a copy.
- The plugin's enable, disable and uninstall lines end in `--scope user`, in the docs and in what
  `halo guest install` prints: without it Claude Code takes the scope from the folder you are in.
- A hand-out's worker is told who handed it the task by that client's own name, and a read-only worker is no
  longer told to leave plan mode (it has nobody to show a plan to).

### Fixed

- **A workflow's step runs as the agent the workflow names.** In a session with a lineup, the lineup routed a
  step's agent by the words of its request: a workflow made from a plan is named `plan-...`, so its coder was run
  as the planner and built nothing. Found by a real run. A step's agent is never routed.
- **A model picked in Session's Prompt panel switches** in a session Studio started and in a one-shot run; before,
  the answer read as if it had and nothing changed. While a turn is running the line says that turn finishes on
  the old model.
- **A hand-out's worker is found on an installed Halo on Windows.** The bridge looked for it by the process it
  had started, which there is a launcher: the worker's row stayed at "starting, 0 turns" and a stop took about
  ten seconds. It is found by the session Halo gave it.
- A hand-out sent right after `halo_job` said "done" was now and then refused as "a hand-out runs now".
- Where no ripgrep is installed, a search limited to `**/*.py` found nothing in the searched folder's own files.
- The line "The page did not open" echoed the whole address, with any token in it; it shows where the address
  points and leaves the rest out.
- A hand-out's worker could read Halo's own secret files when its project was the home folder; inside a worker
  they are refused and every value in them is hidden.
- A map that names a workflow that is gone says so; a plan's setup that cannot read the shipped `review` says so.
- `python -m halo_harness.mcp.serve` was a second way to the raw tools; it serves nothing now.
- A check's answer that began with words like "No failures" was read as a no. A first word "no" counts only when it
  stands alone; an answer that is neither a yes nor a no leaves the task "not known", and the line shows it.

### Checked by running it for real

- 3.6.0.31's shorter request was checked after its release on three real cloud models: the same outcome on every
  one of ten one-line asks, the same kinds of tools, and 22 to 26 percent fewer prompt tokens for an ask. Its own
  notes say no real cloud model was called: that was true when they were written.
  Correction (2026-11-29, in 3.6.0.33): the record of that check was not kept with this release's evidence, and the
  per cent figure is not in the record that exists.
- `halo workflows run bug-fix` on a real cloud model, this release's code, three ways. In a home that lets
  changes run, with consent: the coder fixed the bug, the tester ran the reproduction and the tests and said yes;
  a success, exit 0. The same home without consent: every command refused, the tester said no; exit 2. A home at
  default with consent: the agent made its change with commands, its refused Edit calls stand; exit 3.
  Correction (2026-11-29, in 3.6.0.33): the three runs were made, but no saved file records an exit code: "exit 0",
  "exit 2" and "exit 3" here were not recorded from those runs.
- A plan, its two reviewers, the workflow made from it and its run, through Studio's own routes on a real cloud
  model, this release's code: without consent the run said "task: not met, not a success" (seven refused
  commands; the coder had said yes to its own checks, the tester said no); with consent it said "a success", and
  the agents' own records hold the test runs ("Ran 4 tests ... OK").
  Correction (2026-11-29, in 3.6.0.33): that run was a trial on the candidate before its last fixes, and its saved
  command records hold no results. The run on the released code was made after the tag: without consent 13
  commands were refused and the run was not a success; with consent 8 commands ran, among them the tests ("Ran 4
  tests ... OK"); the second run found the first run's files and built nothing new.
- On the release before this one: the window sweep on a real graphics card, and a real Claude Code session
  handing a read-only task to a local model with Studio showing the session and its worker.
  Correction (2026-11-29, in 3.6.0.33): those runs were made on 3.6.0.30, two releases before this one; nothing
  about hand-outs or the sweep was run on 3.6.0.32.

### Not verified in the making

- The runs above were driven through Studio's routes, not by a person at the page: how the page shows a run's
  end on this release has been seen in the browser tests only, with a stand-in model.
- `halo mcp serve` with a real Claude Code or another real client; a real host with a key; a real installed copy on
  Windows after the worker fix (it was shown with a stand-in launcher).
- Nothing on macOS but CI. Three macOS CI failures seen once each have no known cause; their tests now print more
  when they fail, which is not a fix.
- Known limits: a step's agent cannot ask you during a run (only consent, before it); in a home that refuses
  changes a step's Edit and Write calls are refused, consent does not lift that, and a run that made its change by
  commands there still lists the refused changes and is not a success; "recovered" is counted by kind, so a
  refused command followed by a different command reads as recovered; outside the tester's own check a step's
  check is the answer of the agent that did the work, and every check is an agent's word, not a mechanical one.

## [3.6.0.31] - 2026-11-29

Sent once: a session on a cloud model stops sending the same thing twice, about a quarter less in each call of main.

### Changed

- **A cloud session's request is about a quarter smaller.** Three things went out twice, or for nothing: every
  tool's first line was copied into the system text beside the tool's own description; the Agent tool was
  sent a second time under its old name Task; two tools for reading a tool server's resources were sent in a
  home with no tool server. Each is now sent once, or not at all. Measured on the checks' own home: a first
  request on a 200k cloud model went from about 17,580 tokens to about 13,830 (the system text from about
  4,200 to about 1,580); a one-line ask from about 53,000 bytes to about 38,200. Every later call main makes
  in the session is smaller by the same amount; a helper's own calls are as they were. Nothing was added to
  any request.
- **A local model's own session is sent what it was**: local sessions already sent each thing once. (Started
  with `prompt.lean off`, it is sent what it was, less two stale phrases: 39 bytes.) A local model that works
  inside a cloud session (it only compacts that session's history, or the session is switched to it with
  `prompt.lean off`) is sent that session's text, which is the shorter one now.
- A call by the old name Task still runs, and an older session with Task calls in it still reads and resumes:
  a session whose history calls Task keeps Task in its list.
  When you add a tool server in the middle of a session, its resource tools are offered from the next request.
- `halo local prompt <a cloud model>` shows the new numbers: its Task row says "the same tool as Agent (sent
  once)", and the resource tools are counted only when a tool server is configured.
- The checks hold the saving: the budget of a cloud session's first request and the real-use check's budget
  for a one-line ask were lowered to the new sizes, so the old size cannot come back unseen.

### Not verified in the making

- No real cloud model was called: that a model uses its tools the same way with the shorter text is unchecked
  (local models have run this way since the lean form shipped). macOS was run by CI only.

## [3.6.0.30] - 2026-11-28

Review before ready: two independent readers read a finished plan, and you accept or reject what they object to.
  Correction (2026-11-29, in 3.6.0.33): the two readers are two calls on the plan's own model, each without the
  other's answer: a second assessment, not independent evidence.

### Added

- **Review this plan** (Studio, Agents -> 2 · Workflows, on a finished plan). One press starts two readers, an
  architect (does the plan hang together, is anything over-built, what is missing) and a critic (what will
  break, which task has no real check, which assumption carries too much). Each reads the plan once and apart:
  neither sees the other's answer. The row says what runs and what it costs before you press: two calls on
  the plan's own model, "about $X", "free (local)" or "unknown" (never $0). Nothing starts by itself.
- **One short list of objections** (at most eight; a point both raised is listed once). Each says who raised
  it, what it is about, the problem, and the change proposed in plain words. **Accept** changes the plan (it
  is drawn beside, and its files are written); **Reject** leaves it as it was. By clicks, or by keys while the
  focus is in the list: `A` accept, `R` reject, Up / Down the objection. Each card also lists what accepting
  would change (a task added, changed or taken out; a line added or taken out), said by Halo from the change
  itself, so Accept is a yes to exactly what you see.
- **Ready.** The plan reads "ready" when it was reviewed, every objection is ruled and the plan lacks nothing.
  You may review again, at most three reviews a plan; what you rejected is not raised again in the same
  words. Your goal and your decisions stay yours: a reader's change cannot rewrite them, and a question you
  left unanswered stays open.
  Correction (2026-11-29, in 3.6.0.33): in real runs the line said the plan lacks nothing with one and with two
  questions still open; "lacks nothing" means no part of the plan is missing (its goal, who it is for, its tasks
  with their files and checks, when it is done), not that no question is open.
- A review has a Stop and ends with Studio like a round's call; a review that stopped offers Ask again (the
  two calls once more) with its own words. The plan's cap holds: when the first reader's call takes the plan
  to its cap, what that reader said is kept and a note says the second was not asked.
- `docs/PLANNER.md` gained "Review before ready"; the real-use check's `plan` step goes on to a review, an
  accepted and a rejected objection, and Studio killed during a review call.

### Fixed

- `plan.md` no longer tells you to edit `plan.yaml` (Halo never read it back). It says what is true: what you
  change in the plan's files by hand stays until the plan next changes. A review's press and a Reject leave such
  a file as you left it. When the plan changed after its workflow was made, the plan's row says so.
- Studio now reads a refused request's body before it answers, for a wrong token and another origin too. On
  Windows the refusal could arrive as a reset connection instead of its 401 / 403.

### Not in this release

- A second model for the readers, talking an objection through, versions of a plan, a setup proposed by a
  model. Making a workflow from the plan stays as it is, reviewed or not (its row is not shown while a review
  runs or has stopped). What an ordinary session's model is sent does not change.

### Not verified in the making

- No review on a real LOCAL model (the build machine's Ollama was not running). Two reviews on a real cloud
  model were run by hand (two calls each): the two readers raised different, concrete objections, and none
  was about the form of the plan. The page was driven in headless Chrome on Linux only.

## [3.6.0.29] - 2026-11-28

From a finished plan to a workflow: Plan a project now makes the workflow that builds the plan, for you to apply.

### Added

- **Make a workflow from this plan** (Studio, Agents -> 2 · Workflows, on a finished plan in a trusted project).
  One press shows one preview where the questions were: a new workflow of yours named `plan-<the plan's name>`,
  a step per task of the plan in the plan's order, then review and test. The press costs nothing (no model is
  called) and writes nothing. It is the builder's own preview: a tick per line, **Apply** writes the workflow
  to your workflows, the receipt has **Undo**, which removes it again.
- **The shape of that workflow.** Each task's step is done by the agent named coder, gets the task's title,
  its files and its check, hands on the diff and the result of the check, and repeats until that check holds,
  at most three times (a task with no check runs once, and its line says so). Then the two steps of the
  `review` workflow that ships with Halo. No new agent is made: a step uses this project's or your agent of
  that name when there is one, else the one that ships with Halo. One run may spend at most $2.00 (ask the
  builder to change that), and a run changes the files of the folder it runs in (with Run it: this project).
- **A run knows the plan.** The workflow's own line names the plan and where its `plan.md` is, and that line
  reaches every step's first request: each agent is told to read the plan first, wherever the workflow runs
  (Run it, a box on a map). Once the workflow is made, the plan offers **Run it**, which opens the page's Run it
  form with the task filled; nothing starts until you press Run there. **Open its form** opens the workflow.
- A plan's workflow is not made twice: when it exists the button gives way to Run it. What Apply answers (a
  preview that is gone after Studio started again, a line that was skipped) is said under the plan's own
  preview. Another plan opened meanwhile shows nothing of this one's preview.
- A finished plan that cannot become a workflow says why in one line where the button would be: it has no
  task, or it is kept in Halo's home (Studio in your home folder or a folder you have not trusted: there is no
  project for a run to build in).
- `docs/PLANNER.md` gained "From a plan to a workflow"; the real-use check's `plan` step now goes on to the
  setup, Apply, a run whose first request names the plan, and Undo.

### Not in this release

- The plan's review by two independent readers before it reads "ready", roles and a model per role proposed by
  a model, lines on a map, reading your project. What an ordinary session's model is sent does not change.

### Not verified in the making

- No run of a made workflow on a real model (the checks use the stand-in provider); no planner turn on a real
  LOCAL model (the build machine's Ollama was not running). The page was driven in headless Chrome on Linux only.

## [3.6.0.28] - 2026-11-28

Plan a project: Studio asks you about a project a few questions at a time and writes the plan beside the talk.

### Added

- **Plan a project** (Studio, Agents -> 2 · Workflows, the button at the top of the list). Say what you want to
  build; the planner asks in rounds of 3 to 5 questions, grouped by topic: the goal and who it is for, scope and
  what is out, constraints and data, interfaces and the quality bar, risks and what done means. Each question
  comes with 2 to 4 answers, the recommended one first, and one line on why the answer matters. Answer with a
  click or a key, in your own words, or with "You decide" (the recommended answer is kept as an assumption).
  "Enough" ends the interview at any round: the plan is finished from what is known, and what was not answered
  is listed as open. The same question is never asked twice, whatever the model repeats.
- **The plan builds beside the talk**: the goal and who it is for, principles, what is in and out of scope, each
  decision with the answers that were offered and why it mattered, small tasks each with its files and how it
  is checked, risks, open questions, assumptions, and what done means. A placeholder ("TBD", "to be decided",
  an empty check) is never taken as content: the plan's own "What the plan still lacks" list names it. The plan
  does not only grow: the model takes a line or a task out again when your answer settled it or it says it
  better, one line at a time; a question you left unanswered stays in the open list whatever the model sends.
- **You see what it costs before anything runs.** The planner has no default model: until you pick one from
  your models (the pick saves itself as `studio.planner.model`) nothing is called. Before the first question
  the page says the model, what this plan has spent, roughly what the next round costs ("free (local)" for a
  local model; "unknown", never $0, when Halo knows no price), the cap, the depth and where the files go.
  `studio.planner.cap_usd` (default 1.00) is what ONE plan may spend: at the cap nothing more is called and
  one line says so. The builder box and its day cap are untouched. Once a plan is open those facts are one
  line (the model, what the plan has spent, the next call's cost; a finished plan names no next call) so the
  questions are what the page shows; a click on the line shows every fact again. A plan keeps the model it was
  started with. An `ol:` model on a host entry that carries a key (an account somewhere, not your machine) is
  not called local or free: its calls count toward the cap.
- **Depth**: quick (one round), standard (about five), deep (about eight).
- **A local model is asked the way your session asks it.** Every call of a plan carries the window your own
  session asks for that model, so the model is not loaded a second time at another window. Before you start,
  the page says whether the model is loaded now and at which window, or that the first question loads it, or
  that another model is loaded and may be unloaded. When the model's window holds fewer rounds than the depth,
  the page says how many before the first call; a record that no longer fits is never sent cut.
- **Where it is written.** `<project>/.halo/plans/<name>/plan.yaml` and a `plan.md` made from it. The first
  time, a `.halo/plans/.gitignore` keeps plans out of git: delete that file to keep them in git. The talk (the
  rounds as asked and answered) is kept in Halo's home; the plan's files hold your goal, each question you
  answered and what you chose or typed. In your home folder, or in a folder you have not trusted, nothing is
  written into the folder: the plan goes under Halo's home and the page says where.
- **Stop, close, come back.** A round's call has a Stop (one that comes before the call was sent sends and
  charges nothing); closing Studio ends the wait; the same plan is there
  at the same question when you open it again, your answers kept ("Ask again" sends them once more). A reply
  that is cut off, put in a code block, wrapped in other words or sent twice is read and mended, or refused
  whole: the plan stays as it was and one line says what happened.
- `docs/PLANNER.md`, and a `plan` step in the real-use check (Studio killed during a planner call and started
  again: the same question, the files there, nothing left running).

### Not in this release

- The planner has not read your project (the page says so: it asks). A review of the plan, an orchestration
  proposed from it and Run from a plan are the next rounds. What an ordinary session's model is sent does not
  change, and nothing of this opens by itself.

### Not verified in the making

- No planner turn on a real LOCAL model (the build machine's Ollama was not running). Two short interviews on a
  real cloud model were run by hand (three calls each): the replies read as rounds and the plan filled. The
  page was driven in headless Chrome on Linux only; a browser on Windows or macOS was not.

## [3.6.0.27] - 2026-11-28

A hand-out no longer makes your local model load twice, and Claude Code is told what is loaded before it asks.

### Fixed

- **A hand-out's worker asks the window your own session asks.** In 3.6.0.26 a worker whose model was not loaded
  loaded it at a small window (8,192 or 16,384, with room for a reply of 2,048 or 4,096 tokens); your own Halo
  session on that model then asked its usual window and the server loaded the model a second time. Now: the
  model is loaded and the task fits its window: that window, nothing loads. Not loaded: the window a Halo
  session asks first, one load that serves both. A `read_only` worker whose model was not loaded no longer
  changes the window between its calls (one loaded at a smaller window is still loaded again at the larger one
  when a call outgrows it, and the result says so). The room for a reply grows with the window (a quarter of it).
- **Hand-outs use the Ollama server your Halo sessions use.** With no `ollama.hosts` entry, an `OLLAMA_HOST` set
  in your settings' `env` block now counts for `halo_models`, for the check and for the worker's calls, as it
  does for a session; before, a hand-out read the shell's environment only. The worker is given the address
  the bridge checked; it still reads no settings file itself.

### Added

- **`halo_models` says what is loaded now.** Each row has `loaded_now` (the window the server has the model
  loaded at, or false, or "not known"), and each host names everything loaded there.
- **Told before it waits.** A hand-out to a model that is NOT loaded, while another model is loaded on that
  host, starts nothing and answers one line: which model is loaded and at which window, that loading the asked
  one may unload it or wait behind it (a session using it then waits for it to load again), and the two ways
  on: hand the task to the loaded model, or call again with `load: true`. With no model named and Halo's
  default one of your local models, a loaded model of its host is taken before one that is not. A worker that
  `load: true` loaded beside another model keeps no spill it sees there: two models share the card then, and
  such a record would hold your later sessions on that model to a smaller window.
- **A job's result says what happened on the server** (`server`): the window its calls carried, and whether
  the model was loaded before: "was loaded", "loaded in N s", "loaded again at N (was loaded at M)", or that it
  is not known; with `load: true` also what was loaded before it. A load counts in the job's minutes.
- **A measurement that was cut off says so.** When Halo is killed in the middle of a window sweep or a
  calibration, the next `halo doctor --local` and the Local host's card say one line: which model may still be
  loaded (after a sweep: with every layer on the card) and until about when, the command that takes it off
  now, and which models were loaded before it (they load again on their next use). The line ends by itself
  once the server has let the model go. Halo loads and unloads nothing on its own for it.

### Changed

- **An agent's card in Studio no longer clips its head.** The state pill is always whole, the name keeps the
  room that is left, and "Watch in Session" with the cost move to the line below when the row is short. For
  every agent's card, not only a worker's.
- The five tools' descriptions, the server's instructions and docs/GUEST.md say the above: windows, loading,
  `load: true`, and that a worker's calls feed the same window records and traffic counts as your sessions.

### Tests

- Red first, each: a worker's first request asks the window a session of many turns asks on the same server
  and home (it asked 8,192); a `read_only` worker's second call asks the same; a model loaded at a window that
  holds the task is asked at that window in every call; the worker's calls reach the server the bridge checked
  and no other; `loaded_now`; every case of the start (loaded, nothing loaded, another loaded, `load: true`, no
  model named, the list not readable); the result's `server` words from what the server reported; the cut-off
  record (a live measurement is never named; the line; an old record is removed silently).
- A worker's first request is pinned: 2,128 bytes with no tools, 4,543 with the three read tools.
- What the independent check found, each with its test now: words that said a hand-out never loads a model
  beside another one (a model loaded at a window too small for the task is loaded again); the cut-off record
  counted from the measurement's start, so a long sweep's record went too early, and with the host's keep-alive
  instead of the one its loads carry; a result that said "was loaded" when the worker's own call had made the
  server load the model again.
- What the review found after that, each with its test now: a spill recorded while a `load: true` worker shared
  the card would have held later sessions to a smaller window; a keep-alive written in several parts (`1h30m`)
  was read as ten minutes, and one that is no number broke the measurement's start; the cut-off line said
  "every layer on the card" for a calibration too; a sentence of these notes about `read_only` said more than
  the code does.
- Two tests no longer wait on luck: the `/providers` test of the terminal app connected to real hosts; a map
  test now waits for the watcher's notice before it looks for the box.
- Real use, on a Windows PC: a real Claude Code session with hand-outs on, the model server a stand-in that
  says one model is loaded at 65,536 and another is not. Claude Code read `loaded_now`, asked for the model
  that was not loaded and got the line above, handed the task to the loaded one; the worker's two calls carried
  65,536; the result said window 65,536, "was loaded"; no row, job file or session was left.
- What a session's model is sent is pinned and unchanged; the words a worker is sent are unchanged; the window
  rule of `halo -p` for everyone else is unchanged.

### Known limits

- **Still no hand-out has run on a real local model in the making of this release.** Only a real server shows
  how long a load takes, whether two models fit your card side by side, and that asking another window loads a
  loaded model again on your Ollama version (Halo's earlier measurements say so; Ollama's documentation does
  not).
- Halo cannot see whether a loaded model is busy: a hand-out to the model your session is using waits its turn.
- A model another program loaded at a small window is used at that window when the task fits it, as a Halo
  session does: nothing loads, but the room for the reply is small.
- On a network host with an `ssh:` entry and no measured window, a worker chooses its window without the card's
  memory (a worker starts no `ssh`).
- A cut-off record whose process number now belongs to another live process is never named. `halo doctor
  --local --json` does not carry the line.
- Every other Known limit of 3.6.0.26 still holds.
