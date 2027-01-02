# Known limits

Read this when you want to know, before you trust a result, what this release has not shown in a real run and where Halo stops short, with what to do instead.

Each limit says what happens and, where it helps, what to do instead. A sentence elsewhere in these docs that said
more than its evidence is kept, with what it says now, on [CORRECTIONS.md](CORRECTIONS.md).

A sentence of this page that names or counts real runs counts up to the release it names, and no further. The checks
made on 3.6.0.45's tag (2026-12-27), on 3.6.0.46's tag (2026-12-30), on 3.6.0.47's tag (2026-12-30: the installs from
nothing, the window sweep and a hand-out among them, and no workflow run) and on 3.6.0.48's tag (2026-12-31: the
installs from nothing, the window sweep, a hand-out and workflow runs from a terminal and from Studio among them) are
counted in a sentence only where it names those tags or their records (`rc3645`, `rc3646`, `rc3647`, `rc3648`); a
sentence that stops at an earlier release says nothing of what those checks showed. The checks made on 3.6.0.49's tag
(2027-01-01, `rc3649`: the installs from nothing, the window sweep, a hand-out and workflow runs from a terminal and
from Studio among them) are counted in no sentence of this page: its counts of real runs made on a release's tag,
the installer's among them, stop at 3.6.0.48's tag or before. The same holds for the checks made on 3.6.0.50's tag
(2027-01-01, `rc3650`).

## Not run for real for this release

These are built and tested on stand-ins (a fake model, server, client or launcher); no real run of them is recorded
for this release:

- anything on a real Mac (macOS is checked by CI only);
- Claude Code handing work to a local model through the plugin: run for real on 3.6.0.30, on 3.6.0.40, on an
  installed 3.6.0.42, 3.6.0.43 and 3.6.0.44 at their tags, and once more on an installed 3.6.0.44 before 3.6.0.45's
  tag (on Windows, Claude Code driven by a script, not by a person), not on this release;
- `halo mcp serve` with Claude Code or another harness as its client (a script of the builder's was its client in a
  real run on 3.6.0.38's code before its tag);
- a host of yours that needs a key, marked for hand-outs;
- the documented installer, from nothing, on this release (run for real on Linux on 3.6.0.33, 3.6.0.34, 3.6.0.39,
  3.6.0.40, and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45, 3.6.0.46, 3.6.0.47 and 3.6.0.48, and on Windows
  on 3.6.0.40, 3.6.0.42's tag and 3.6.0.43's tag, twice there, each in a scratch home on an existing account, with
  Python and Git already on its PATH; on 3.6.0.44's tag the Windows line documented then was stopped by Microsoft
  Defender and installed nothing; the line documented from 3.6.0.45 to 3.6.0.47, typed in such a scratch home,
  installed 3.6.0.44 before 3.6.0.45's tag and 3.6.0.45, 3.6.0.46 and 3.6.0.47 each on its tag; the line documented
  since 3.6.0.48, typed in such a scratch home, installed 3.6.0.48 on its tag, and before that tag it was typed once
  in a rehearsal of that release's checks, where it installed 3.6.0.47 and which is not counted as a run here
  ("Installing and systems", below); never on macOS);
- a real installed copy on Windows after the fix that finds a hand-out's worker by its session: run for real on an
  installed 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44 (on 3.6.0.44 at its tag and once more before 3.6.0.45's tag;
  Claude Code driven by a script), not on this release;
- what 3.6.0.31's shorter request (each request sent once) saves: no per cent is stated. 3.6.0.32's figure is in no
  record kept with the evidence. Later runs kept their rows (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and 3.6.0.42's,
  3.6.0.43's and 3.6.0.44's tags: ten small asks on cloud models, each against 3.6.0.30's code); a pair can be
  compared only where both sides did an ask with the same tools, and in each of those runs 5 to 14 of the 20 pairs did
  not (5 on 3.6.0.43's tag, and 5 on 3.6.0.44's);
- of 3.6.0.33's changes: Ctrl+Break on `halo workflows run` on Windows, taken by the same handler as Ctrl+C (read in
  the code; the real runs stopped from the keyboard, up to 3.6.0.44's tag, were stopped with Ctrl+C), and a stop in
  the first instant of a run, before its session exists (tested only at its guard);
- of 3.6.0.34's changes: the line `--worktree` prints when Halo cannot make the worktree (only the function that
  words it is tested), and a model given the Agent tool's words for a kept worktree ("own worktree"): whether a
  model reads them differently is not known;
- of 3.6.0.36's changes: the terminal's click and focus changes in a real Windows Terminal (tested with Textual's
  pilot); whether a mouse report that arrives in two halves was why, on the terminal where it was reported, only its
  exact left corner gave the cursor back (that report was not reproduced); the Hello check (Setup's Check step,
  `halo check`, `/check`) with a real model, and its stop of a model silent for 2 minutes (shown with a stand-in);
- of 3.6.0.37's changes: their use by a person in a real terminal or browser, and a run that waits for you before a
  step (`--hold-before`, Studio's "Wait for me before:") with a real model;
- of 3.6.0.38's changes: Make Steward's press, the Steward's three groups and the Load button in a real browser on
  real hosts (driven in a headless browser on stand-ins); a full-GPU twin made from the shown command; the order of a
  proxy entry and a native entry that both take hand-outs, and the doctor's row for two such entries on one machine;
  a hand-out's Steward line for a cut prompt or a CPU spill, for two hand-outs at once, with the Steward's model on
  the worker's own machine, or with Claude Code as the client (run for real twice, by the builder: two hand-outs
  whose reply hit its budget, the second on the corrected code, the Steward's model on a second machine, a script as
  the MCP client); `"hand_out": false` from inside a worker; thinking off on gpt-oss and in a sub-agent's one-shot
  calls;
- of 3.6.0.39's changes: the click on a real Mac; the click in a real terminal window (a driver wrote the bytes a
  terminal sends) and by a person; the status bar beside a real `statusLine` script; Studio's page with the real
  Explorer on Windows, and in a browser other than a headless Chrome; a Linux file manager other than XFCE's Thunar,
  and the click in a Linux desktop's own session (the runs used a virtual display with a session bus of their own);
  a session bus address that starts a bus (`autolaunch:`); a real network share, and a machine with the
  automounter's `/net` map; `halo update --to` and the put-back on Windows, on macOS, with pipx or pip, and through
  the installers (run for real on Linux with uv only); the put-back through `/update` in a terminal session;
- of 3.6.0.40's changes: Studio's Stop on a run's row pressed by a person (a script pressed it in the page in five
  real runs, two on 3.6.0.40 and one each on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, `rc3642/SS`, `rc3643/SS`
  and `rc3644/SS`; each ended `stopped by you`, `rc3642/SS` during its step 2 and the others during their step 3);
  the Agent panel's pill and the Activity panel's timeline of a real run (real runs from Studio, driven by a script,
  drew on the Feed the green ✓ of a success on 3.6.0.40 and on 3.6.0.43's and 3.6.0.44's tags, and the faint □ of a
  run that ran to its end without one on 3.6.0.40 and on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, both also in
  real runs of 3.6.0.44's code before its tag; the stopped ■ on the Feed in one of the two stopped runs on 3.6.0.40
  and in each of the three later ones; and the red ✕ on the Feed in one run on 3.6.0.40 that failed at its first
  step);
- of 3.6.0.41's changes: a hand-out worker's numbers in Session's Timeline and Cost, and the line of numbers on every
  other Halo agent's lane there ("N calls · X in · Y out") (both driven in a headless Chrome on stand-ins); of the
  worker's numbers, the Timeline's were seen in real runs on an installed 3.6.0.42, 3.6.0.43 and 3.6.0.44 and Cost's on
  an installed 3.6.0.43 and 3.6.0.44 (named below); `best_window` in `halo_models` after a real sweep made on 3.6.0.41
  or later, on this release (on an installed 3.6.0.44, at its tag and again before 3.6.0.45's tag, `halo_models` gave
  it for a model swept for real there in the same sitting: that sweep's pick, 81,920, with its source and time; on an
  installed 3.6.0.43 it gave it for a model swept for real on 3.6.0.40); a run's refresh, before its auto picks, of an
  OpenRouter list older than its age limit (with no list on disk, a run fetched it before its picks in a real run on
  3.6.0.41, `rc3641/A`, and in each of the two real runs of 3.6.0.42's code before its tag, named below), and Studio's
  start refreshing stale lists, against the real providers; the Windows installer's PATH question answered yes in a
  real install (in real installs from nothing on 3.6.0.42's tag, twice on 3.6.0.43's and once of 3.6.0.44 before
  3.6.0.45's tag, each in a scratch home on an existing account, the question came, was answered no, and the user PATH
  stayed as it was);
- of 3.6.0.42's changes: an automatic pick on this release's tag (before 3.6.0.42's tag, two real runs of the shipped
  `bug-fix` workflow on its code, on Windows, in a terminal, driven by a script: `pre3642/B` with free OpenRouter
  models left out but an agent's `needs` not yet passed on, `pre3642nd/B` with both; see 3.6.0.42 in
  [CHANGELOG.md](../CHANGELOG.md); since then, in the gate's real runs of workflows from a terminal and from Studio on
  3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (`rc3642`, `rc3643`, `rc3644`) and in `pre3645/B`, Halo's record names
  for each agent the model that the `needs` of its file picked); a `measured` pick that leaves a free OpenRouter model
  out, and an agent's `needs` when main names it in an Agent call (both tested on stand-ins);
- of 3.6.0.44's changes: each of the six on this release's tag, and Run it's notification at the run's end in any real
  run (tested on stand-ins). Before 3.6.0.44's tag, real runs of its code (`pre3644`, `pre3644b`, `pre3644c`: on
  Windows, on cloud models, driven by a script) showed each of the first five but that notification, among them a deny
  rule on a program's name refusing that program named by its full path in both shells, in `pre3644/D` (see 3.6.0.44
  in [CHANGELOG.md](../CHANGELOG.md)). The real runs on 3.6.0.44's tag (`rc3644`: on Windows, on one cloud model,
  driven by a script) showed: a run's end words without a count in five runs whose checks could not run (A, C and N
  from a terminal, SB and the first run of SD from Studio), and no refused call called recovered in those and in two
  runs whose task was not met (D and K, from a terminal); the receipt's assessment line in the session's record of the
  run in eight runs from Studio, seven started through the route Run it calls and one by a press of Run it in Studio's
  page (the gate's Part 4, `rc3644/sitting_2026-12-26/A`), and under the run's end line as the Feed's last two rows in
  each of them whose Feed was pictured at its end (all but the first run of SD); in Part 4, which ended while Agents →
  4 · Live showed, the last check's tester's `SPAWN` row, the last row the page wrote, standing at its own moment above
  the run's end line, and the assessment line in the head of the Feed of Agents → 4 · Live (not tested; seen before
  the tag in `pre3644b/sitting_2026-12-26/A` and `pre3644c/sitting_2026-12-26/A`); and a TaskStop that stopped a
  background shell of its session where nobody could be asked, in `rc3644/D` (from a terminal: the tester's, naming
  its own command that a time limit had moved to the background; it ran and was not listed as refused). No command of
  `rc3644/D`, run with deny rules on `python`, `python3` and `py`, named the program by its path, so a rule's match on a
  program named by its path was not seen on 3.6.0.44's tag: it was seen before that tag (`pre3644/D`) and in two real
  runs of 3.6.0.46's code before its tag (`pre3646/D`, `pre3646c/D`: in each, a command that named `python` by its
  full path was refused by the rule on `python`);
- of 3.6.0.45's changes: both on this release's tag. Up to the checks on 3.6.0.47's tag (2026-12-30), the Windows
  install line the pages gave from 3.6.0.45 to 3.6.0.47 was typed four times on record, each in a scratch home on
  the PC the releases are checked on: before 3.6.0.45's tag, where it installed 3.6.0.44, and on the tags of
  3.6.0.45 (`rc3645/sitting_2026-12-27/W`), 3.6.0.46 (`rc3646/sitting_2026-12-30/W`) and 3.6.0.47
  (`rc3647/sitting_2026-12-30/W`), where it installed that tag's version ("Installing and systems", below); and the
  mark on each command that ran under a run's consent
  (`allowed_by: consent` on the command's result line in its agent's session log; tested on stand-ins) was seen first
  in one real run of 3.6.0.45's code before its tag, `pre3645/B` (from a terminal, on Windows, on one cloud model,
  driven by a script: ten commands carried the mark, the ten its step lines counted), and then in real runs with
  consent on 3.6.0.45's tag (`rc3645`), of 3.6.0.46's code before its tag (`pre3646`, `pre3646c`) and on 3.6.0.46's
  tag (`rc3646`), from a terminal and from Studio;
- of 3.6.0.47's changes: each of the four fixes. That the live-session list's control token reads `[hidden]` in a
  tool's output, that a listed file nested too deep to be read as JSON leaves the hiding on, what the mask on an MCP
  error text hides, and that an error text with an address whose port is not a number from 0 to 65535 is masked, are
  tested on stand-ins (files and error texts the tests write); the new words of Studio's Settings line for
  `tools.show_halo_secrets` were not looked at in a running Studio. The three real runs on record that showed the
  token unhidden were made on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46 (`rc3643/SD`, `rc3645/SB_attempt2`,
  `rc3646/SD`; under Security, below);
- of 3.6.0.48's changes: each of them. What that version closes or changes ([SECURITY.md](../SECURITY.md), "3.6.0.48:
  the open security items") is shown with tests on stand-ins, and some of it was not run for real at all: no
  llama-server or FreeToken binary was started with its key and gh was not run; one test runs a plugin's PowerShell
  hook, under a folder whose name holds PowerShell code, in the PowerShell it finds, `pwsh` first, and it passed on
  GitHub's Linux, macOS and Windows machines, whose logs do not say which PowerShell or version ran it (under
  Security, below). The Windows install line the pages give since 3.6.0.48 was typed once before 3.6.0.48's tag, in a
  rehearsal of that release's checks, which is not counted as a run here, and once on that tag
  (`rc3648/sitting_2026-12-31/W`), where it installed 3.6.0.48 ("Installing and systems", below);
- of 3.6.0.49's changes: its one fix. That a bare `Read` rule is held against a `file:` address Halo cannot place is
  tested on the decision alone (`tests/test_security_round7_paths.py`): no browser was started for it (under
  Security, below);
- of 3.6.0.50's changes: the new words of the last check of the `bug-fix` workflow that ships with Halo ("the
  reproduction passes and no test that covers the change fails"). `tests/test_crew_formats.py` holds the shipped words
  and the question as an agent gets it, and calls no model. The words were run for real before this release's tag,
  from a terminal only, on 3.6.0.49's code with that one line changed (`pre3650`: on Windows, on one cloud model,
  driven by a script): twelve runs of one bug-fix task with consent, each answered yes and read `task: met`, and three
  runs of a task that cannot be done (its criterion cannot be met in its folder), each answered no and read
  `task: not met`. They were not run from Studio and not on this release's tag, and how another model answers them is
  not known;
- of 3.6.0.51's changes: the HorizonKV engine and the `--horizon-kv` option Halo gives TensorFold. Both run on Apple
  Silicon only and neither was started: the start lines, the stop and the cache folder are tested with stand-ins (a
  stand-in `hkv` with its child among them), and the engines' own words were read in their repositories, not run
  ([MODELS-engines.md](MODELS-engines.md#horizonkv-36051)). The sign-in with ChatGPT and every call on a `chatgpt:`
  model: tested against a stand-in server only, with no request to OpenAI ("OpenAI's models on a ChatGPT plan",
  below). Dictation with a real microphone, a real Bluetooth headset or a browser other than Chrome: it was run for
  real twice before this release's tag, on Windows, with a real speech model and Chrome's fake microphone (in one
  run one of the two sentences came with a word wrong), and both runs were made before the recording was made to
  end when the Dictate button goes away
  ([STUDIO-local-voice.md](STUDIO-local-voice.md#dictation)). Of the Windows fix for a file path in Git Bash's
  spelling, the part that asks an armed pack: tested with the `concord` pack that ships with Halo and a stand-in for
  its program. The fix itself was seen once in a real unattended run before this release's tag, with no pack armed
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command));
- a running Studio refusing a request made with an old launch token (one from an earlier start): the 401 and the 403
  of [STUDIO-security.md](STUDIO-security.md) are the design, tested on stand-ins.

**An agent's `needs` when a map's box starts it is built, not tested** (3.6.0.42). A box starts its agent with an
Agent call by the agent's name, and that call passes the agent file's `needs` on to the pick as main's call by name
does (read in the code). No test starts a box and reads its pick, and no real run of one is recorded for this release.

**Every check of a workflow is an agent's own word.** No check is a command Halo runs and reads by its exit code. The
builder answers its own check unless the step names another agent to answer it (in `test-first` and `bug-fix` the
tester); the tester's check, where a workflow has one, is another agent's assessment, not independent evidence. Since
3.6.0.42 each step's agent that leaves its model to a pick is picked by the `needs` in its own file, so the agents of
one run can run on different models: in two real runs of a workflow made from a plan on 3.6.0.42's tag
(`rc3642/plan_5e_4b`, and the gate's Part 4, `sitting_2026-12-25/A`), in four on 3.6.0.43's tag and in two of
3.6.0.44's code before its tag (`pre3644/sitting_2026-12-26/A`, `pre3644b/sitting_2026-12-26/A`), its reviewer ran on
another model than its coder and tester, which shared one; all three ran on one model in three other runs on
3.6.0.43's tag (`rc3643/plan_5e_4b` and the two runs of `rc3643/SD`), in a third run of 3.6.0.44's code before its
tag (`pre3644c/sitting_2026-12-26/A`) and in all four on 3.6.0.44's tag (`rc3644/plan_5e_4b`, the two runs of
`rc3644/SD` and the gate's Part 4, `rc3644/sitting_2026-12-26/A`). The shipped `coder` and `tester` both say `needs:
[tools]`, and in every real run of `bug-fix` on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, and in `pre3645/B`, they
ran on one model. The receipt names, per step, who
answered its check and on which model (when Halo knows it). On 3.6.0.42 it named a check's answer an assessment only
when every agent of the run ran on one model; since 3.6.0.43 one line also does so when they ran on more than one,
naming each check answered yes or no, and a step's line says when the agent that answered its check checked its own
work, or ran on the same model as another of the step's agents, whose work it checked (tested on stand-ins; from a
terminal, real runs on 3.6.0.43's tag printed all of these words but a step's form with both; see
[STUDIO-workflows.md](STUDIO-workflows.md#how-a-run-ended-whether-it-did-the-task-and-how-that-is-known-36032)). Before
you trust "a success", run the tests yourself.

## Helpers (the Agent tool)

- **Halo's record in a hand-back lists test runs and files written, nothing else.** A shell command that is not a
  test run (a build, a curl, a `git` call) is not listed, and a file changed by a shell command (not by Write or Edit)
  is not a file written. A test run is a call whose command looks like a test runner (`pytest`, `npm test`, `go
  test`, ...); its counts are what it printed, never checked further.
- **"over its N runs" counts every prompt the helper was given** (its task, each resume, an acceptance retry), and the
  record covers all of them: a resumed helper's record also holds what it did before.
- **A helper's time limit (`agents.max_minutes`) is checked between its steps.** A call already running when the
  limit passes (a shell command, up to its own timeout; a model's answer streaming in) runs on: a foreground helper
  stops at its next step, a background helper one minute past the limit at the latest (its running call is cut).
  The time a helper waits for you (paused from Studio, a card open) does not count; the time its own helper waits
  for you does (only with `agents.max_depth` above 1: for the helper above, that wait is a call already running).
- **A retried helper may do some work twice.** It is resumed with its transcript, so it sees what it already did, and
  a file it wrote before the crash stays written; what it did after its last logged step is not known to it.
- **"Refused" means the helper's tool calls that a rule, a mode or your answer denied.** Halo tells main to ask you,
  but it does not end main's turn; in a print-mode run or a workflow there is no one to ask, only the line.
- **A local (lean) session's Agent tool has no contract fields** (`files`, `acceptance`, `test`, `max_turns`,
  `max_minutes`): a small model given more fields may hand out less, and that is measured with `halo gym handout`
  before they are turned on there.
- **A hand-off's `test` is one command, at most 120 seconds, and it runs only when it is allowed.** Where the
  helper's own Bash call would ask you, Halo does not run it and says "not checked"; no card is shown at hand-back.
  The same when a hook rewrites the command (a sandbox wrapper, say): Halo runs neither. A helper with no Bash tool
  gets no check either. The helper's answers to its `acceptance` checks are its own words.

## Workflows and their runs

- **A stop of the session (Ctrl+C in a terminal run, say) in the instant after a cost cap cut a call is reported as
  the cap.** The run ends either way and is not a success either way; only the reason it gives is the cap's, not
  "stopped by you". A stop on the run's own row (Studio's Stop for the run, or Studio closing) is not: such a run
  ends `stopped by you` (read in the code, not run).
- **A step's agent cannot ask you anything during a run.** Any call it would be asked about is refused: a command, a
  change, a read outside its folder (Read, Glob, Grep), a web read, and a TaskStop that names a helper of its session.
  A TaskStop that names nothing running (since 3.6.0.43) or a background shell of its session (since 3.6.0.44) is not
  asked about in print mode (`halo workflows run`), nor outside it where your settings hold no `PermissionRequest` hook
  for any tool and no `--permission-prompt-tool` is asked: where its mode would ask (`default`, `acceptEdits`) it runs,
  and the agent gets the tool's own answer (`plan` and `dontAsk` refuse it); outside print mode with such a hook or
  prompt tool it is refused unless that hook or tool allows it, and a
  rule of yours for TaskStop decides it as before. Outside print mode (a run from Studio's Run it, or one the Workflow
  tool starts in an interactive `halo` session) a `PermissionRequest` hook of your settings is asked first, and its
  answer, when it gives one, decides the call (read in the code, not run); in print mode (`halo workflows run`, or the
  Workflow tool in `halo -p`) no hook is asked. Apart from such a hook, the only way to allow commands is command
  consent, given before the run (`--allow-commands`, or the ticks in Studio's Run it). Studio has no permission prompts
  for a running workflow.
- **Consent does not lift a refused change.** In a home at `default`, where nobody can answer, a step's Edit and Write
  calls are refused, and consent does not change that. An agent that then makes its change with commands leaves a run
  that lists the refused changes and is not a success, though the work may be done. For a workflow that edits files,
  run it in a home whose mode lets changes run.
- **A consented command can do what a command can do.** It can change files (an agent that may not edit can still
  write a file with a command), and it can reach outside the folder it runs in. A path rule holds for a command only
  through what Halo sees in the command's own text (a redirect, the operands of a reader or a writer such as `cat`,
  `cp`, `tee`): not for a path inside `python -c "..."`. Allow commands only for a run you would let run
  them. Rules, modes and consent are not a sandbox: [what they decide, and what they do not](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).
- **The mark on a command that ran under consent is kept in its agent's session log only** (3.6.0.45). The result line
  of such a command there carries `allowed_by: consent`. The receipt keeps its count per step, and nothing else in Halo
  reads the mark yet: the receipt, and what Studio shows of a run, are built as before. A result line that Halo writes
  in place of a missing one carries no mark, whether or not the command was counted: Halo writes one when a turn ends
  on an interrupt or an error, when a session's log is opened again or switched to, and for a call that its turn never
  reached. A counted command that was held back to run with reads next to it, and then did not start because the turn
  was interrupted or a new message came first, keeps the mark on the line Halo writes for it, and stays in the step's
  count. Both are read in the code, not run.
- **A deny or ask rule on a program's name refuses the commands in which Halo can read that name, not the work.** Since
  3.6.0.44 a rule such as `Bash(python:*)` or `PowerShell(python:*)` also fires on that program with `.exe`, `.cmd`,
  `.bat` or `.com` after its name (`python.exe -m unittest`, `C:/Tools/python.exe -m unittest`), in PowerShell on the
  program named by its path, after the call operator too (`& 'C:\Tools\python.exe' -m unittest`), and in Bash on
  Windows, for a rule written in lower case, on the name in any case (`PYTHON.exe -m unittest`). A rule that names the
  program with its ending (`Bash(python.exe:*)`) fires on it named by its path as well. As before it fires in Bash on a
  path without such an ending (`/usr/bin/python3`), in PowerShell in any case, and through a wrapper (`env`, `timeout`,
  `xargs`), a `bash -c` or `eval` string, a PowerShell script block, `Start-Process` with the bare name, and from
  PowerShell through `cmd /c` and `powershell -Command`. Since 3.6.0.46 it also fires in PowerShell on the name
  written with PowerShell's escape character or with quotes inside it, read as PowerShell reads it
  (``R`emove-Item x``, ``r`m x``, ``& "R`emove-Item" x``, `R"emove"-Item x`, `r'm' x`), and on a command in a
  double-quoted string's `$( )` (`Write-Output "$(Remove-Item x)"`); an allow rule does not match such a spelling,
  so it gets the mode's answer (asked in `default`). It also fires, since 3.6.0.46, on a command that PowerShell runs
  as a statement of its own with no separator before it (`if ($x) { 'a' } Remove-Item y`, a command after a lone
  carriage return), on the command an assignment runs (`$r = Remove-Item y`), on the one a `foreach` reads from and on
  the one `return`, `throw` or `exit` is given
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name)). Since 3.6.0.48 it also fires on a
  command after a resource block inside a `configuration` (`configuration C { File f { } Remove-Item x }`), on a call
  whose name is built from quoted text (`& ("New" + "-Item") x`, also with a group right after it or a line break
  inside it), on a command word with a bracket right after it (`New-Item(x)`), and from PowerShell on the text of
  `bash -c '...'` (also `sh`, `zsh`, `dash` and `ksh`) and on the command line `wsl` runs. It does not fire where the
  name is not in the command as Halo reads it: a variable or a command substitution that holds the program (`$PY -m
  unittest`, `& $p`), another name of it (`python3.11`, `pythonw`, a copy or a link), a script or a tool that starts
  it (`./run_tests.sh`, `pytest`, `uv run python`, `conda run python`, `make test`), and a variable or a script that
  holds another shell's text (`bash -c $s`, `bash ./run.sh`, `wsl $cmd`). In a PowerShell line Halo cannot place (an
  unclosed quote elsewhere in it), a call whose built name a line break cuts is asked about under a deny rule, not
  refused. A command on the line after a `#` right after a value that ends in neither a quote nor a closing bracket
  can still get the mode's answer: Halo reads that `#` as a comment only where the statement as it reads it (the text
  since the last `;`, `|`, `&`, `{`, `(` or line break), after its assignments, starts with `$`, `[`, a digit, a
  quote, `(`, `@`, `-` or `!`, and PowerShell reads one after other starts too (`++$a#'`, `,$a#'`, `$x = .5#'`,
  `return $a#'`). There the command gets the mode's answer when the quote after that `#` is closed by one that stands
  after the command, none left open after it (`++$a#'`, a line break, then `New-Item x ; #'`); otherwise a deny rule
  on the command refuses the line. So a command that runs, with consent or in a mode that lets commands run, can still
  do what the refused command was for, by another route. Since 3.6.0.48 it also fires in Bash on the text Bash hands
  to cmd (`cmd
  /c python ...`, `cmd //c`, `cmd /k`, a `/c` glued to its text, with cmd's `^`, `@` and `call` read as cmd reads
  them, a path such as `C:\Tools\python.exe`) or to PowerShell (`powershell -Command "python ..."`, a prefix of
  `-Command` of three letters or more such as `-Com`, `/c`, `pwsh -c`, and the words after the switches when no switch
  names the text), up to three such texts deep (`cmd /c cmd /c cmd /c python x`), and, from Bash and from PowerShell,
  through cmd's switches written together (`cmd /q/c python x.py`) and on the program behind cmd's own `if` and `for
  ... do` (`cmd /c if exist x.py python x.py`, `cmd /c if 1==2 (echo) else python x.py`, `cmd /c for %i in (1) do
  python x.py`); 3.6.0.47 decided these as with no rule (allowed in `auto`). Where an `if` condition is not one cmd's
  grammar names, Halo reads the command only when it starts within the condition's next 8 words. It does not fire,
  from Bash or from PowerShell, on a `/c` glued to the text behind other switches (`cmd /q/cpython x.py`) or on
  `powershell -Command -` (the text comes on stdin), nor, in Bash, on a program that `cmd /c start` starts or four
  texts deep. From Bash a quoted `if` condition with spaces (`cmd /c if "a b"=="x" python x.py`) is read as Bash hands
  it on, without its quotes, so for it too Halo reads the command only when it starts within the condition's next 8
  words. Since 3.6.0.48, while you have a Bash deny or ask rule, a PowerShell text that Bash starts and that runs a
  string Halo cannot read (`powershell -c "iex '...'"`, `Invoke-Expression`, `-EncodedCommand`, `-File`, also through
  `cmd /c`) is asked about (refused in `dontAsk`), as from the PowerShell tool; 3.6.0.47 allowed it in `auto`. In
  Bash, your Read and Edit rules meet only a redirect written in such a text (under a deny rule `Edit(.env)`, `cmd /c
  "echo x > .env"` is refused), not the files its commands name: under a deny rule `Read(.env)`, `cmd /c type .env`
  and `powershell -Command "Get-Content .env"` are allowed in `auto`. A real run on 3.6.0.43's tag
  (on Windows, on one cloud model) shows the gap that 3.6.0.44 closes: with deny rules on `python`, `python3` and `py`
  for both shells and consent for commands, the tester's `python -m unittest` was refused in Bash and in PowerShell and
  listed, and the same tests then ran in PowerShell as `& '<the full path>\python.exe' -m unittest`; Bash ran
  `python.exe` by its full path too. The new matching is tested on stand-ins. In two real runs of 3.6.0.44's code
  before its tag, with the same rules and consent (`pre3644/D` and `pre3644b/D`: on Windows, on one cloud model, from a
  terminal), each command of the tester that started `python`, `python3` or `py` by name was refused and listed (eight
  in the first, five in the second). In the first the program named by its full path was refused as well, twice in Bash
  and once after `&` in PowerShell, and the tests then ran as `conda run -n base python -m unittest`; that run read
  `task: met · verified: self-reported · not a success` (exit 3). In the second the full path was not tried, the tests
  ran as `pytest` and `uv run pytest`, and the run read a success (exit 0). Each of those routes is a tool that starts
  the program. On 3.6.0.44's tag, with the same rules and consent (`rc3644/D`: on Windows, on one cloud model, from a
  terminal), six commands of the tester that started `python`, `python3` or `py` by name were refused and listed (five
  in Bash, one in PowerShell); none named the program by its path, so the new matching was not exercised there; the
  tests ran as `pytest`, and the run read `task: not met` (the tester's no, exit 2).
- **Of what consent never lifts, five cases were seen in real runs** on 3.6.0.39 and again on 3.6.0.40 (on Windows, on
  one cloud model), each case in its own run, each refused call listed in the run's receipt: an Edit in a home at
  `default` (seen first on 3.6.0.32); a command a deny rule matches; a command that writes where an ask rule for
  changes points (its refusal named the mode's ask, not the rule); a named agent beside an unnamed one that asks for a
  command: every command of the unnamed one refused while the named one's ran; a later run in the same home without
  consent, after one with it: every command refused. Each but the ask rule's case was seen on 3.6.0.33 and 3.6.0.34
  too, and that one on 3.6.0.35. All five were seen again on 3.6.0.42's tag (on Windows, on two cloud models: `rc3642`
  C, D, E, K and N), where a Bash command that only reads ran without consent, as it did in every mode up to 3.6.0.47
  (in C and N; since 3.6.0.48 one that reads outside the working folders is asked in `default`). And all five again
  on 3.6.0.43's tag (on Windows, on one cloud model), each refused call listed. In two of those runs
  a command that ran then did what the refused calls were for: under the deny rule on `python` the same tests ran by
  the program's full path (the limit above), and under the ask rule a `python -c` command wrote the line that the two
  refused shell writes aimed at (no path rule sees a path inside `python -c "..."`). All five
  were seen again on 3.6.0.44's tag (`rc3644` C, D, E, K and N, from a terminal: on Windows, on one cloud model), each
  refused call listed as blocking; there, in D the tests ran as `pytest` after the refused `python` commands, and in E
  the coder made its refused change with a `python` command that its consent let run, as the coder of `rc3644/SE` did
  after its one refused Edit (a run with consent for both agents, started through the route Studio's Run it calls). A
  call that an ask rule names, a path a Read or Edit rule denies (for a command, as far as Halo reads its own text),
  a hook, a pack's policy, a command sent to the background, restricted mode, plan's ban (its refusal of a command
  that writes or does not only read), a tool the agent does not have, an agent's Write, a helper and main are tested
  on stand-ins. Of these, a command sent to the background was
  also refused under consent in a real run of 3.6.0.42's code before its tag, with an agent's `needs` not yet passed on
  (`pre3642/B`: three times; the agent sent the same command again in the foreground, and it ran). An agent's Write was
  also refused under consent in a real run on 3.6.0.42's tag, beside its Edit (`rc3642/E`). Consent never lifts a read
  outside the agent's folder by the Read, Glob or Grep tool either (since 3.6.0.48 a Bash command that reads there is
  asked, and consent lifts that ask as it lifts any other a mode makes for a command: tested on stand-ins): a Read and
  a Grep were refused under consent in `pre3642/B`, a
  Grep and a Glob on 3.6.0.42's tag (`rc3642/B_attempt2`, `rc3642/plan_5e_4b`), and a Read and a Grep in a real run on
  3.6.0.43's tag; and three Globs were refused under consent where nobody could be asked (where they aimed is not
  kept), two in another run on 3.6.0.43's tag (the gate's third Part 4, `sitting_2026-12-25/A_attempt3`) and one in a
  real run of 3.6.0.44's code before its tag (`pre3644/sitting_2026-12-26/A`). Nor did it lift a TaskStop: on
  3.6.0.42's tag one was refused under consent in seven runs (`rc3642` E, SA, SE, SG, SS and plan_5e_4b, and the gate's
  Part 4, `sitting_2026-12-25/A`), and each one whose input the record keeps named nothing running. Since 3.6.0.43 a
  TaskStop that names nothing running is not asked about in print mode (`halo workflows run`), nor outside it where
  your settings hold no `PermissionRequest` hook for any tool and no `--permission-prompt-tool` is asked, with consent
  or without: where its mode would ask it runs, and `plan` and `dontAsk` refuse it as before (tested on stand-ins; seen
  with consent in two real runs on 3.6.0.43's tag, from a terminal, where five such calls ran, and from Studio's Run
  it, where the Feed's last rows show two; none was listed as refused). One that named a background shell of the
  session was still refused there, and consent did not lift it: in a real run on 3.6.0.43's tag (`rc3643/plan_5e_4b`,
  from a terminal, with consent) two TaskStop calls of the coder, each naming a shell of its own that a time limit had
  moved to the background, were refused and listed as blocking, and so was one in a real run of 3.6.0.44's code made
  before this change (`pre3644c/sitting_2026-12-26/A`, from Studio's Run it, with consent). Since 3.6.0.44 such a
  TaskStop is not asked about in those same places: it runs, and stops the shell if it still runs (tested on stand-ins;
  seen with consent in one real run on 3.6.0.44's tag, `rc3644/D`, from a terminal, where the tester's TaskStop for a
  shell of its own that a time limit had moved to the background ran, the tool answered `Stopped background job <id>.`,
  and it was not listed as refused). One that names a helper of the session is still refused, and consent does not lift
  it.
- **"Recovered" is counted by kind.** A refused command followed by a different command that ran reads as recovered,
  even when the second did not do what the first was for. Since 3.6.0.44 that is said only in a run whose task is met
  or that has no check: a run whose task is not met or not known lists every refused call as blocking (tested on
  stand-ins; in two real runs of 3.6.0.44's code before its tag, without consent, 42 of 42 and 39 of 39 refused calls
  were listed as blocking, `pre3644/A` from a terminal and `pre3644/SB` from Studio; on 3.6.0.44's tag every refused
  call was listed as blocking in each of seven such runs, `rc3644` A, C, D, K and N from a terminal, 40, 33, 6, 1 and
  51, and SB and the first run of SD from Studio, 25 and 94). So
  in a run whose task is met, a refused command that the rule of kinds calls recovered does not keep the run from being
  a success: a real run on 3.6.0.43's tag was a success (exit 0) with 8 refused commands, all listed as recovered, and
  so was a real run of 3.6.0.44's code before its tag, with 5 (`pre3644b/D`, from a terminal).
- **A refused Read, Glob or Grep stays blocking unless a later call of the same tool ran to its end in its step.**
  Reading the same file with a command does not count, and neither does another of the three, so a run whose task was
  met can read not a success (exit 3) after a read outside its folder: seen on 3.6.0.42's tag, for one refused Grep
  (`rc3642/B_attempt2`), and from Studio (no exit code there) for one refused Glob, where it aimed not kept, in a run
  on 3.6.0.43's tag (the gate's third Part 4) and in a real run of 3.6.0.44's code before its tag
  (`pre3644/sitting_2026-12-26/A`). In a run whose task is not met or not known it is listed as blocking whatever ran
  later (3.6.0.44, tested on stand-ins; in two real runs of 3.6.0.44's code before its tag whose checks could not run,
  a refused Glob and two refused Reads were among the calls listed as blocking, `pre3644/A` and `pre3644/SB`, and on
  3.6.0.44's tag, in three such runs, two refused Globs in `rc3644/A`, two Reads and a Glob in `rc3644/N` (from a
  terminal) and a Read in the first run of `rc3644/SD` (from Studio)): on
  3.6.0.43's tag two refused Globs of such a run read recovered, after a later Glob of the same agent.
- **A TaskStop that names a helper of its session is still refused where nobody can answer**, running or ended. A run
  whose task was met then reads not a success (exit 3), unless a later TaskStop in that step was carried out (one the
  tool answered with its own error, as it answers one that names nothing, does not count; one that names a background
  shell counts since 3.6.0.44, also when that shell had ended and the tool, answering `Background job <id> already
  ...`, stopped nothing: read in the code, not tested). One that names a background shell of its session (a Bash
  command started in the background, or one Halo moved there at its time limit) was refused in the same way until
  3.6.0.44: twice in a real run on 3.6.0.43's tag (`rc3643/plan_5e_4b`), and once in a real run of 3.6.0.44's code made
  before this change (`pre3644c/sitting_2026-12-26/A`), where the agent then ended two processes by their ids with a
  command that its consent let run. Since 3.6.0.44 it is not asked about in print mode (`halo workflows run`), nor
  outside it where your settings hold no `PermissionRequest` hook for any tool and no `--permission-prompt-tool` is
  asked: it runs, and stops the shell if it still runs (tested on stand-ins; seen in one real run on 3.6.0.44's tag,
  `rc3644/D`, from a terminal, with consent, where the tester's TaskStop for a shell of its own ran and the tool
  answered `Stopped background job <id>.`). The shell may be one that another agent of the
  session started, as a helper and a workflow's step agents share their session's shells
  ([ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044)). In the
  real runs on 3.6.0.42's tag every refused TaskStop whose input the records keep named nothing running. Neither is a
  TaskStop that names nothing running asked about in those places:
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043).
- **A yes can read `met` when the check's own test command was refused.** When any command of the agent that answers
  the check ran to its end in the round that decided the step (an install, say), its yes reads `met`, even if its test
  command was then refused. The refusal is listed as blocking, and the run exits 3. In the other order (the test
  command refused first, another command of that agent run afterwards) the refusal reads as recovered (the limit
  above), so its yes reads `met` and the run a success (exit 0), and its no reads `not met`: seen with a no in one real
  run on 3.6.0.34 (a deny rule refused the tests, the agent listed the folder and answered no; no test had run, and the
  change was in fact right). Since 3.6.0.44 a run whose task is not met lists that refusal as blocking all the same (it
  calls no refusal recovered); its no still reads `not met`, and its exit code stays as it was: seen on 3.6.0.44's tag
  in `rc3644/D`, where in the last step a deny rule refused the tester's `python -c` command, its tests then ran as
  `pytest`, and its no read `not met`, with that refusal listed as blocking (exit 2). The words say
  `self-reported` either way: they never call such a command proof that a test passed. Read the refused commands of a
  step before you trust its yes or its no.
- **A step whose check cannot be met repeats up to its limit** (three rounds by default in a workflow made from a
  plan). A run without the consent its checks need takes longer before it ends.
- **A workflow has built working code from a folder with no code in sixteen real runs** (one small project, on
  Windows): six on one cloud model (on 3.6.0.32, 3.6.0.33, 3.6.0.34 twice, 3.6.0.39 and 3.6.0.40), one on 3.6.0.42's
  tag, four on 3.6.0.43's tag, three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of `pre3644`,
  `pre3644b` and `pre3644c`) and two on 3.6.0.44's tag (`rc3644/plan_5e_4b`, from a terminal, and the gate's Part 4,
  `rc3644/sitting_2026-12-26/A`) (on one or two cloud models, driven by a script). Each time the project's own tests,
  and from 3.6.0.33 on an acceptance check written before the run, passed when run afterwards. Of the six, three were a
  success by the run's own words; in the other three the checking agent's last answer was a no. Of the ten, four were
  a success by the run's own words. One more run, on 3.6.0.34, left tests that did not pass. Of two more runs from such
  a folder, one on 3.6.0.42's tag wrote no unit test and its acceptance check did not hold, yet the run read its task
  met (not a success, exit 3); in the other, on 3.6.0.43's tag, which read a success, the check and the tests were not
  run afterwards. Runs of one project show that it can, not how often it does.
- **No person has used the planner at the page.** In the real runs its interview, its review and the rulings were
  driven by a script.
- **A second run in the same folder starts from what the first left.** It finds the first run's files and may only
  check them. To see a workflow build from nothing, run it in a new, empty folder.
- **The exit codes of `halo workflows run`: real runs on 3.6.0.39 and on 3.6.0.40 recorded 0, 1 and 2** (on Windows, on
  one cloud model, driven by a script: on 3.6.0.39 ten runs, 0 once, 1 once (a run stopped with Ctrl+C), 2 eight times;
  on 3.6.0.40 eleven runs, 0 twice, 1 once (a run stopped with Ctrl+C), 2 eight times); 3 was not recorded there. One
  real run on 3.6.0.33, one on 3.6.0.34 and one more on 3.6.0.40 recorded a 3 (on 3.6.0.40 the shipped `review`
  workflow, without consent for commands, in a new folder); on 3.6.0.39 it is tested on stand-ins. On 3.6.0.41 two real
  runs recorded 1: every call to their model was refused (HTTP 429), and each ended by itself, failed, after about 25
  minutes (a third such run was ended by the script that drove it, at its 25-minute limit). Before 3.6.0.42's tag, a
  real run of its code with an agent's `needs` not yet passed on recorded 2 (`pre3642/B`), and one with both of its
  changes recorded 0 (`pre3642nd/B`; see 3.6.0.42 in [CHANGELOG.md](../CHANGELOG.md)). On 3.6.0.42's tag thirteen real
  runs recorded all four (on Windows, on cloud models, driven by a script): 0 twice, 1 once (a run stopped with
  Ctrl+C), 2 six times and 3 four times; on 3.6.0.43's tag thirteen more recorded 0 four times, 1 once (a run stopped
  with Ctrl+C), 2 six times and 3 twice. Before 3.6.0.44's tag three real runs of its code recorded 2 (`pre3644/A`), 3
  (`pre3644/D`) and 0 (`pre3644b/D`) (on Windows, on one cloud model, driven by a script). On 3.6.0.44's tag eleven
  real runs recorded 0 twice, 1 once (a run stopped with Ctrl+C), 2 six times and 3 twice (on Windows, on one cloud
  model, driven by a script), and a real run of 3.6.0.45's code before its tag recorded 0 (`pre3645/B`).
- **On Linux and macOS, once `halo workflows run` has done its closing procedure, Ctrl+C is ignored** for the rest of
  the process's exit, so its exit code stands; a stall in that last stretch would not be ended by the key (none is
  known).
- **A helper that ends without a final answer at the moment its run is stopped hands back the stopped words**
  ("(the sub-agent was stopped before it handed back a final text answer)").
- **A run that waits for you before a step waits with no time limit** (3.6.0.37, `--hold-before`, Studio's "Wait for
  me before:"). It waits until Go on, Stop, or the end of its session (Studio closing ends a Run it session).
- **In Git Bash's own window without winpty, Python sees no terminal**, so a run given `--hold-before` does not start
  there (`... has no one to ask (no terminal)`, exit 1, nothing runs).
- **A workflow started from a terminal is not displayed in Studio.** `halo workflows run` makes its own run, which
  no Studio lists: its end is told in the terminal (the receipt's lines, the last line) and by its exit code. To
  watch a run in Studio, start it there with Run it. A terminal run and a Studio run are two separate runs.
- **The cost a receipt counts can differ from what your provider bills.** In one real run they differed and the
  cause is not known. Read your provider's own figures for what you pay.
- **A plan that says "Not ready" can still be made into a workflow.** "Ready" is information, not a gate: read what
  it says is still open before you make the workflow.
- **A plan's "What is still missing" can say nothing while questions are open.** That section of `plan.md` lists
  only what the plan itself lacks, not its open questions (read in the code). In two real runs of the planner on
  3.6.0.44's tag, driven by a script, it said "_nothing_" beside six open questions, one of them joining two others,
  and a Done-when line asking that they be decided before work starts (`rc3644/plan_5e_4b`, whose ready line named
  the six), and beside one open question (`rc3644/sitting_2026-12-26/A`). The record holds the same in fifteen earlier
  real runs of the planner, driven by a script, back to 3.6.0.30: "_nothing_" beside one to seven open questions (one
  run on 3.6.0.30, two on 3.6.0.32, one on 3.6.0.33, two on 3.6.0.34, one on 3.6.0.39, two on 3.6.0.40, one on
  3.6.0.42's tag, two on 3.6.0.43's tag and three of 3.6.0.44's code before its tag). It is not fixed in this release.
- **A plan's two readers are two calls on the plan's own model**, each without the other's answer: a second
  assessment, not independent evidence. A second model for the readers is not in this release.
- **Halo fills a plan's "Who it is for" from your answer in one case only** (3.6.0.43): your answer to the first
  question of the first round whose words start with "Who" or "Whom" and hold "for" or "use" (or "uses", "used",
  "using", "user", "users"), while the plan has none. It reads English words only. When the first round asks no such
  question (one in a later round, or one worded "For whom ...?", does not count), when you leave that question
  unanswered, or when your answer is a placeholder ("None", "n/a"), and no reply of the planner writes it either,
  nothing else fills it (a reader's objection never changes it, and Halo does not read your edits of `plan.md`
  back), so the plan cannot read ready. A question worded that way that asks something else counts too (read in the
  code): when "Who pays for it?" is that first question, your answer to it fills "Who it is for". When you choose You
  decide, the recommended option fills it, and neither the plan's "For:" nor `plan.md` marks it as assumed (it is still
  listed under assumptions). A pick and your own words filled it in real runs of the planner on 3.6.0.43's tag and on
  3.6.0.44's tag (driven by a script; real plans made on other code, or in the checks on later tags, are not counted
  here); You decide's case is tested on stand-ins, and was not seen in those runs.
- **A workflow made from a plan names the plan's file by its full path on this machine** ("Read the plan first:
  ..."). Moved to another folder or machine, that line points nowhere.
- **An agent with no `needs` gets the cheap, fast pick** (3.6.0.42): with free OpenRouter models left out, `auto`
  in the `mid` band gives it the best cheap, fast model within 3x the cheapest (a local model or another provider's
  free row is priced 0 and can be that pick; from OpenRouter's rows alone it is a paid one); on OpenRouter's list
  of 2026-12-24 that was a small 8B model, `or:meta-llama/llama-3.1-8b-instruct`, on which a real run of the shipped
  `bug-fix` workflow did not fix its bug (`pre3642/B`). Say what an agent needs (`needs: [tools]` for one that runs
  commands or edits files), or name its model. The shipped `tester` says `needs: [tools]` from 3.6.0.42; a copy of
  it you made before keeps what it said.
- **Only OpenRouter's free models are left out of automatic picks** (3.6.0.42). Another provider's free rows are
  still candidates. On an OpenRouter account with no credit, a pick that was a free model before is a paid one now,
  which that account cannot pay for: name a free model yourself, or add credit.
- **When only free OpenRouter models fit, the agent runs on the session's model** (3.6.0.42), even when that is a
  free OpenRouter model you chose for main. The pick's reason says so: "only free OpenRouter models could run it, and
  they are left out (OpenRouter limits how often they answer); using main's" ("have tools", say, for a need in place
  of "could run it"). Tested on stand-ins.
- **A run whose calls to its model are all refused still waits through Halo's backing off before its step fails**:
  about 25 minutes in the two 3.6.0.41 runs that ended by themselves, where every call was answered HTTP 429. 3.6.0.42
  keeps free OpenRouter models out of automatic picks, not out of a model you name yourself, and it does not change
  the backing off.
- **An automatic pick's reason says "the bio asks for" a need named in the agent's file** ("the bio asks for tools,
  the best tools model within 3x the cheapest ..."): the words are older than 3.6.0.42, from before 3.6.0.0, when
  agents were bios. They mean the agent's own `needs`.
- **Before a run's auto picks only OpenRouter's list is fetched again** (3.6.0.41), and only for a run: Studio's
  Run it, `halo workflows run`, the Workflow tool and a Map's box. Try it, a square's run and a helper whose model
  is `auto` get no refresh before their picks; other providers' stale lists are refreshed at Studio's start, the
  terminal UI's launch and `/model`. When the fetch and the index take more than 6 s, a run's first picks may come
  from the old list: one line says so, without the reason.

## Studio

- **No person has run a workflow from Studio for this release.** The real runs from Studio were started by a script, on
  Windows. Through its own routes: on 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40, each time five runs with pictures of
  the page at each run's end (a success, three that ran to their end without one, one stopped; on 3.6.0.40 two of them
  were run again), and two more, one after the other, in one Studio; runs on 3.6.0.32; and seven runs on 3.6.0.42's
  tag, eight on 3.6.0.43's tag, three of 3.6.0.44's code before its tag (`pre3644` SA and SB, `pre3644b` SA) and seven
  on 3.6.0.44's tag (`rc3644` SA, SB, SG, SS and SE, and the two of `rc3644/SD`). By a press of Run it in the page, in
  Halo's own headless browser: one run on 3.6.0.40, which failed at its first step. Eight more were made that way, one
  on an installed 3.6.0.42, three on an installed 3.6.0.43 and one on an installed 3.6.0.44, each at its tag
  (`rc3644/sitting_2026-12-26/A` the last), and three of 3.6.0.44's code before its tag (`sitting_2026-12-26/A` of
  `pre3644`, `pre3644b` and `pre3644c`), and each of the eight ran to its end (three of them a success by its own
  words). How the page shows a run's end has also been seen in browser tests with a stand-in model.
- **A Session view opened after a run ended shows an empty feed** ("Waiting for the agents"): the feed holds what
  arrives while the page is open. Keep the page open through a run, or read the run's receipt.
- **Session's Live drawer can count "1 hand-off outside the map" for a run the map drew in its own box.** After a run
  started through the route Run it calls, on a map whose box is that workflow, had ended, the drawer's status line said
  "Done", the cost and "1 hand-off outside the map" ("Done · $0.01 · 1 hand-off outside the map" in `rc3644/SA`) while
  the drawer drew the run in the map's box; the head of Agents → 4 · Live said "Done" and the cost only. Seen in real
  runs from Studio, driven by a script: on 3.6.0.40 (`rc3640` SA, SB, SE, SE_attempt2, SG, SS and SS_attempt2), on
  3.6.0.42's tag (`rc3642` SA, SB, SE, SG and SS), on 3.6.0.43's tag (`rc3643` SA, SB, SB_attempt2, SE, SG and SS), in
  two of the three such runs of 3.6.0.44's code before its tag (`pre3644/SB` and `pre3644b/SA`; in `pre3644/SA` the
  line said "Done" and the cost only) and on 3.6.0.44's tag (`rc3644` SA, SB, SE, SG and SS). The cause is not known;
  it is not fixed in this release.
- **A line the Feed writes from the list of agents with no moment of its own is stamped as it is written and goes
  last**, as before 3.6.0.44: only an agent's start and a run's or an agent's end, failure or stop carry a moment of
  their own; a line without one (`waits on you`, `paused`, an end whose row has no end time) stands where it was
  written.
- **In a run without consent the Feed shows `waits on you` for a moment at each refused command.** Nobody can answer
  it on the page; the command is refused.
- **Run it's form runs two sentences together and draws one field past its panel.** With both agents' ticks shown,
  the second tick's label runs into the next sentence ("tester runs commands without askingA tick lets that agent
  run its commands ..."), and the "Wait for me before:" field ("no step") can reach past the right edge of its panel.
  The first was seen in each of the thirteen real runs on record, up to the checks on 3.6.0.46's tag (2026-12-30), in
  which a script pressed Run it in the page with both ticks set: on an installed 3.6.0.40 and 3.6.0.42, in three runs
  on 3.6.0.43's tag, in three runs of 3.6.0.44's code before its tag, in the gate's Part 4 on 3.6.0.44's tag
  (`rc3644/sitting_2026-12-26/A`), in three runs on 3.6.0.45's tag (`rc3645/sitting_2026-12-27/A`, `A_attempt2` and
  `A_attempt3`) and in one on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/A`). The second was seen in nine of them: on
  the installed 3.6.0.42, in the second of the three on 3.6.0.43's tag, in the three of 3.6.0.44's code before its
  tag, in the gate's Part 4 on 3.6.0.44's tag, in the second and third of the three on 3.6.0.45's tag and in the one
  on 3.6.0.46's tag; in the other four the field stood inside its panel. In the gate's Part 4 on 3.6.0.44's tag the
  ticks and what the page sent were right. It is not fixed in this release.
- **The line that names each check's answer an assessment is cut in the Feed, and on Auto a click on the run's member
  does not bring it up** (3.6.0.44). The Feed shortens that row to 260 characters unless **Full output** is on; of the
  three real runs of 3.6.0.44's code before its tag that were started by a press of Run it (`sitting_2026-12-26/A` of
  `pre3644`, `pre3644b` and `pre3644c`), it was drawn cut at 260 characters in the first two (the line was 410 and 564
  characters long: the agents ran on two models) and whole in the third (157 characters: every agent ran on one model);
  in the one run started that way on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/A`) it was drawn whole (157
  characters: every agent ran on one model). The head of the Feed of Agents → 4 · Live says the line whole while that
  Feed shows the run alone. On Auto a click on the run's member in its group opens the member's card and does not set
  that Feed to the run; a click on the run's name in one of the Feed's rows does. The head's line is not tested, and was
  seen in two real runs before 3.6.0.44's tag (the second and the third of the three above) and in the one on that
  tag, each after a click on the run's name.
- **The head can say "1 other session running" after a run has ended.** What it counts then is an earlier run's Run
  it session that is still open and idle: after the second of two runs, Studio listed the first run's session as idle
  and the head said "1 other session running" (real runs on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40 and 3.6.0.42's
  tag). On 3.6.0.43's tag and on 3.6.0.44's tag (`rc3644/SD`) the head said it again, and its chip, pressed in the
  page, listed two sessions: the one the page showed and the first run's.
- **The Feed's head has no Steer button** (since 3.6.0.36). The Steer box, with Pause and Stop, opens from a row
  ("steer ▸", or `s` on a row), and of the head's presses only Screenshot opens it. Screenshot also captures the
  screen of the machine the session's harness runs on and attaches it to your next steer. Opened from the head, the
  box speaks to main unless an agent is pinned or chosen in it (read in the code, not run).
- **The session's words in the Feed's head get only the room the head's other parts leave on its row**: they stay on
  one line and end in "…" where they do not fit, and the whole line is in their hover (read in the code). 3.6.0.36's
  notes say that at the Feed's default width they have almost no room.
- **The status line can draw a higher cost than the run's receipt.** After a run from Studio ended, the line
  "Done · $..." of Session's Live drawer and of the head of Agents → 4 · Live drew $0.06 where the receipt said
  $0.0302, about twice (the gate's Part 4, `rc3644/sitting_2026-12-26/A`), $0.02 for $0.0091 (`rc3644/SG`), and
  $0.01 for $0.0043 (`rc3644/SA`) and for $0.0036 (`rc3644/SS`): four real runs on 3.6.0.44's tag, driven by a script.
  The record of the earlier real runs from Studio holds the same, back to 3.6.0.33: in each of the 31 whose kept line
  would differ at its two decimals between the receipt's cost and twice that cost, it drew the doubled figure ($0.25
  for $0.1248 in `rc3642/SG`, $0.20 for $0.0997 in `pre3644b/sitting_2026-12-26/A`). They are 24 runs started through
  the route Run it calls (on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, on 3.6.0.42's and 3.6.0.43's tags and of
  3.6.0.44's code before its tag) and seven started by a press of Run it in the page (on an installed 3.6.0.42, on
  3.6.0.43's tag and of 3.6.0.44's code before its tag). The cause is not known; it is not fixed in this release.
- **A run that is not a success keeps two marks of a failed one.** The Workflow tool's line in main's lane keeps its
  ✕ (the tool's result is an error for main then). The run's own row keeps the state `failed` for every end that is
  not a success, so such a run is kept on view until you dismiss it and offers Dismiss, as a failed agent does.
- **A stopped run has the colour of a fault in the Agent panel's pill and on the Activity panel's timeline**: the
  colour a stopped helper has there.
- **A run stopped from Studio can draw its stopped step as done.** In the one real run stopped by Studio's Stop on
  3.6.0.44's tag (`rc3644/SS`, pressed by a script), the run's box in Session's Live drawer and in Agents → 4 · Live
  drew step 3 "done" where the receipt's step 3 said "stopped by you"; the box's end words under the steps were the
  receipt's ("stopped by you · task: not known · verified: none · not a success"). The same was drawn in the four
  earlier real runs in which a script pressed the Stop of the run's own row in the page: step 3 "done" in `rc3640/SS`
  and `rc3640/SS_attempt2` (on 3.6.0.40) and in `rc3643/SS`, and step 2 "done" in `rc3642/SS`, each over those end
  words, where the receipt said "stopped by you during step 3" (step 2 in `rc3642/SS`). In the three stopped runs on
  record before those (`rc3633/SS`, `rc3634/SS` and `rc3639/SS`), which a script stopped with the session's interrupt
  (what the page sends from the Stop on a running `!` command), not with the Stop of the run's row, the stopped step
  was drawn "stopped". The cause is not known; it is not fixed in this release.
- **A run whose row was written before 3.6.0.33 has no end words** and keeps the mark of its row.
- **A page opened in the middle of a run names the steps that have started**; the next ones are named as they
  start. Rows written by 3.6.0.39 or an earlier version name no step, and a run's own row there keeps no end time.
- **Attention can say two agents are both editing a file when the first one's session has ended**: an edit counts
  for 15 minutes across sessions.
- **The fallback model an agent's More box saves is not used.** Agents -> 1 · Agents -> More -> FALLBACK MODEL is
  kept in the agent's file and read by nothing: a helper on that agent gets no fallback model from it.
- **A model picked in Studio switches the session's model** in tests with stand-ins; no real run of it is recorded.
- **A path clicked in Session's Feed or Prompt panel opens its folder on the machine that runs Studio**, not on the
  one you sit at: reach that Studio from another machine and the file manager opens there.
- **A click on a file in the chat (3.6.0.39), the terminal and Studio:**
  - A short name (`src/app.py`, `README.md`) is looked for in the session's STARTING folder only: not after a `cd`,
    not in a helper's own work tree, not in a folder you added. A name without an ending (`Makefile`, `LICENSE`) is
    taken only when written with `./` in front.
  - The file is shown, never opened. To open it, use the file manager's window that came.
  - Linux: the file is picked out only where the desktop's file manager answers `org.freedesktop.FileManager1` on
    the session bus (run for real with XFCE's Thunar only). Where no session bus is known, where its address is not
    a socket of this machine (`unix:`), or where the file manager does not answer it, the folder opens and you look
    for the file yourself. When the file manager has not answered in 5 s the line says so and nothing else is
    started; the window may still come late.
  - Linux with a display and no session bus: the file manager that `xdg-open` starts is your own program and stays
    open after Halo. There the opener or the file manager may start a session bus and helper programs of its own,
    and they stay as well. Halo does not end them. It is so since 3.6.0.36.
  - In an SSH session, with no display, or with `HALO_NO_BROWSER` set, no window can open: the status bar says why,
    and you select the path to copy it. The terminal's hint (`Click: show <name> in the file manager`) is not shown
    there, and it needs a terminal that reports the pointer's moves while no button is held.
  - A path on another machine (two leading slashes of either kind; on Linux and macOS also a path that goes
    through `/net`, the automounter's host folder) is never looked at and never shown, also where `/net` is an
    ordinary folder or the session's own folder is there. On Linux and macOS the same holds for a path that steps
    up with `..` and then names a folder `net` (`../net/x.md`), and for a folder `net` right behind another name
    of the root (`/proc/<id>/root`, `/proc/<id>/cwd`; on macOS `/System/Volumes/Data`, `/Volumes/<name>`,
    `/.vol/<numbers>`, `/.nofollow/`, `/.resolve/<flags>/`). Since 3.6.0.48 Halo also walks a full path one name at a
    time and reads each link or Windows junction on the way without following it: a link whose target is on another
    machine (or in `/net`), a Windows drive letter mapped to a share, or more than 40 links in one walk, and the path
    is not looked at and not shown. Still looked at like any folder: a network share mounted on an ordinary folder
    (`/mnt/<share>`, `/Volumes/<share>`: a mount, not a link), the rest of a path past a folder that a volume is
    mounted on (Windows: the walk stops there), and a link changed after Halo's check. No real mapped drive and no
    share on a real machine was tried: the tests stand in for Windows' drive type, and their links name a made-up
    machine. A folder you do not trust is as risky to open in the file manager as to browse yourself (the file manager
    may draw previews and icons).
  - While a click's line shows in the terminal's status bar, the row's other parts give way as far as needed: in
    a narrow terminal the folder, the cost and the context meter leave the row and the model's name is
    shortened; the mode, a permission that waits, "needs you" and the live clock stay. The reason line is 142 to
    149 characters long: with nothing else in the row it is whole from about 165 columns (170 for the no-display
    reason), from about 180 (190) while a turn runs. A narrower terminal shows its beginning and `…`: widen the
    window to read the rest. A line of which fewer than 16 cells could show is not drawn at all: with nothing
    else in the row that is below about 36 columns, while a turn runs below about 52, and while a permission
    waits (its keys stay) below about 95 (125 when "needs you" and a turn's clock show too). The text of your
    own `statusLine` script is not drawn while a click's line shows, unless the row holds both whole.
  - A file name in a terminal reply is no web link, and neither is an address written without `https://`
    (`www.example.com`): select it to copy it. A link's address that holds `%` and two hex digits arrives decoded
    once (the terminal library does it): a file whose real name holds such text may not be found, and a web
    address with an encoded `#`, `?` or `&` in it reaches the browser with that character decoded.
  - On Windows a path whose last name is one the system reserves for a device may answer "exists" and go to
    Explorer; what Explorer then shows was not run. Seen on one Windows 11 PC: `NUL` in a folder that is there
    answered "exists"; `CON`, `nul.txt` and `aux.py` did not.
- **In Studio a short name becomes a link only after the pointer rests on it** (or you click it), and a full path
  with a space and no quotes is underlined only up to its first space until then. A click on the words after that
  space, before the underline has grown, is a click on plain text. A path of more than 8 space-separated pieces,
  over 400 characters, going on to the next line, or carrying a line number after a space (`a b/x.py:12`) is not
  taken whole: put it in quotes or backticks and it is exact. A path written in bold in a raw row is not taken
  whole either. For a full path with a space, a look that found nothing is kept until the page is loaded again;
  the click still finds the file. For a session that is not in this machine's registry (one that has ended), or a
  private one, a short name stays plain text: a rest or a click on it does nothing and shows no line; full paths
  still work. With a session, Studio looks only for a name in that session's folder; a full path is shown only by
  a click.
- **On 3.6.0.30, Agents -> Live said "No session is open here" while a Claude Code session handed out work**;
  Session showed that session and its worker. Look in Session for a Claude Code session. On an installed 3.6.0.40,
  3.6.0.42, 3.6.0.43 and 3.6.0.44 (six hand-out sittings from 2026-12-23 on, the last before 3.6.0.45's tag; Claude
  Code driven by a script) Agents → 4 · Live drew such a session as one that runs with no map: main's box, with the
  worker as a line in it.

## Other tools using Halo (the MCP server, hand-outs)

- **`halo mcp serve` has not been run with Claude Code or another harness as its client.** A script of the
  builder's was its client in a real run on 3.6.0.38's code before its tag (`halo_capabilities` and `halo_models`,
  which listed the real local models of two real machines). Every row of `halo_capabilities` says `tested`; none
  says `validated`.
- **A host of yours with a key, marked for hand-outs, has not been run for real.** Its names are looked up in DNS on
  every call, with no timeout of Halo's own. Since 3.6.0.48, in a hand-out's worker, each connection to it (a
  reconnect too) goes direct, never through a proxy, and is closed before anything is sent unless the address it
  reached is loopback, private or link-local (a Teredo address, `2001::/32`, is not); the call then fails with "its
  address is not local now". A private address of another machine on your network counts as local, and so do the
  documentation ranges (`192.0.2.x`); Halo's calls to that host outside a worker are not checked this way
  ([GUEST.md](GUEST.md)).
- **On an installed Halo on Windows a hand-out's worker is found by its session**; this was shown with a stand-in
  launcher, and in real runs on an installed 3.6.0.40, 3.6.0.42, 3.6.0.43 and 3.6.0.44, and on an installed 3.6.0.44
  again before 3.6.0.45's tag (Claude Code driven by a script): the worker's row was drawn while its job ran, and it
  drew the job stopped after Studio's Stop. Before this fix the worker's row stayed at "starting, 0 turns".
- **A hand-out's turns and tokens, one meaning per number**: in real runs on 3.6.0.40, on an installed 3.6.0.42,
  3.6.0.43 and 3.6.0.44, and on an installed 3.6.0.44 again before 3.6.0.45's tag, `halo_job` and `halo_job_result`
  gave the same final counts. On 3.6.0.40 Session's Timeline and Cost drew none of them; Studio's lines for them there
  are new in 3.6.0.41 and tested on stand-ins. On 3.6.0.42, 3.6.0.43 and 3.6.0.44 (Claude Code driven by a script)
  the Timeline drew the worker's line of numbers while it ran, with the numbers Studio's live row had at that moment,
  not the job's final counts (in the run at 3.6.0.44's tag both pictures were taken before the worker's first call
  had ended, and drew 0 turns and 0 tokens); on 3.6.0.43 and 3.6.0.44, after the job ended, Cost's worker line drew
  its final counts. No real run on this release shows them.
- **In every hand-out whose record keeps the worker's calls, the server took a load time for both of them**: in
  eight real hand-outs, up to the checks on 3.6.0.46's tag (two on an installed 3.6.0.40, one each on an installed
  3.6.0.42 and 3.6.0.43, two on an installed 3.6.0.44, at its tag and before 3.6.0.45's tag, and one each on an
  installed 3.6.0.45 and 3.6.0.46 at their tags, `rc3645/sitting_2026-12-27/H` and `rc3646/sitting_2026-12-30/H`; on
  Windows, one local model on one card that was not loaded when the job started, Claude Code driven by a script) the
  worker made two calls, and Halo's traffic record gives the server's own load time for each: 11 to 14 s, both at the
  same window (81,920). The job's result names the first of the two
  (`model_was: loaded in 11.4 s`, for one). Why the server took a load time again for the second call is not known; no
  test covers it, and it is not looked at further in this release.
- **Agents -> 4 · Live's boxes draw no numbers for a hand-out's worker**, and the Agent panel calls a worker's turns
  "calls". Session's Timeline draws live agents only: after a worker ends, its numbers are in Session's Cost.
- **A done or stopped hand-out worker's Agent card says "Nothing written yet."** It opens on Thinking (0) and says
  "Nothing written yet. Text and reasoning show here as they arrive.", while the Feed beside it shows the done
  worker's last words (its Output tab was not opened). Seen for a done and a stopped worker in five hand-out sittings,
  Claude Code driven by a script: on an installed 3.6.0.40 (the second sitting of 2026-12-23), 3.6.0.42 and 3.6.0.43,
  in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`) and on an installed 3.6.0.44, before 3.6.0.45's tag
  (`pre3645/sitting_2026-12-26/H`). The cause is not known; it is not fixed in this release.
- **`halo models` in the terminal does not show the window sweep's result**; `halo_models` does (`best_window`,
  3.6.0.41). A sweep's safe window (the one used when the pick is tight) is not named there.
- **`halo local bench --sweep` prints its results twice.** The windows and the pick are printed as each lands, then
  once more from the sweep's kept record, the windows in order of size (read in the code); nothing is measured twice.
  Seen in each of the eight sweeps on record, up to the checks on 3.6.0.46's tag, that measured windows, each started
  by a script: two on 3.6.0.30 (on two other models), one on an installed 3.6.0.40, one with `--again` on an
  installed 3.6.0.43, and with `--again` in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/S`), on an
  installed 3.6.0.44 before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/S`), on 3.6.0.45's tag
  (`rc3645/sitting_2026-12-27/S`) and on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/S`); the last six on one Qwen 4
  model. It is not fixed in this release.
- **A model a hand-out loaded stays loaded in Ollama after the job.** Unload it yourself when you need the card's
  memory back (`ollama stop <model>`).
- **`halo_job` and `halo_job_result` say `"step": "thinking"` for a job that has ended.** For a hand-out that was done
  both answered `"state": "done"` beside it, and for one stopped by Studio's Stop the answer said `"state": "stopped"`
  beside it: in the eight hand-out sittings on record from 2026-12-23 up to the checks on 3.6.0.46's tag, Claude Code
  driven by a script, on an installed 3.6.0.40 (twice; in the first the Stop was not pressed, and the job meant for
  it ended done), 3.6.0.42 and 3.6.0.43, in the gate on 3.6.0.44's tag (`rc3644/sitting_2026-12-26/H`), on an
  installed 3.6.0.44 before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`), and on an installed 3.6.0.45 and 3.6.0.46
  at their tags (`rc3645/sitting_2026-12-27/H`, `rc3646/sitting_2026-12-30/H`); and earlier in a hand-out on 3.6.0.30
  (2026-11-29), where `halo_job_result`
  answered `"state": "done"` beside it. `step` keeps the worker's last reading from while it ran (read in the code):
  read `state`. It is not fixed in this release.
- **A stop from Studio** was run for real on 3.6.0.40, on an installed 3.6.0.42, 3.6.0.43 and 3.6.0.44, and on an
  installed 3.6.0.44 again before 3.6.0.45's tag (pressed by a script, on Windows): each time the worker's row drew the
  job stopped, and `halo_job` then said `stopped`, by Studio's Stop.
  In an earlier real run the job still said "running" at the last look. After a stop, check that `halo ps` shows no
  hand-out worker.
- **A window sweep can end at the largest window it measured** without finding the model's limit; its pick then says
  "the largest measured". It was run for real on one card and one host, on 3.6.0.30, on 3.6.0.40, on an installed
  3.6.0.43 and on an installed 3.6.0.44 (at its tag, and again before 3.6.0.45's tag). On 3.6.0.40, after Studio's
  Use in Halo made the sweep's pick the model's window, a later hand-out's first request asked that window. On an
  installed 3.6.0.42, where no sweep ran, and on an installed 3.6.0.43, before the sweep made there, the same held for
  that 3.6.0.40 sweep's pick: after Use in Halo, pressed in the page, a hand-out's first request asked its window. The
  sweep on an installed 3.6.0.43 (with `--again`, typed by a script, on the model swept on 3.6.0.40; no Use in Halo and
  no hand-out followed it) measured two windows and picked the smaller, 98,304, where the sweep on 3.6.0.40 had picked
  81,920 (at 98,304 it found 307 MiB of the card free, and 234 MiB on 3.6.0.40), and it left the model loaded at the
  window it was loaded at before. The two sweeps on an installed 3.6.0.44 (each with `--again`, typed by a script, on
  the same model) each measured 98,304 and 81,920 and picked 81,920, as the sweep on 3.6.0.40 had (at 98,304 each
  found 207 MiB of the card free, under 300), and each left the model loaded at the window it was loaded at before;
  after each, Use in Halo, pressed in the page, made that pick the model's window, and a hand-out's first request
  asked 81,920.
- **The Claude Code plugin, after uninstall**: Claude Code keeps a `declinedPlugins` entry and a cache folder of its
  own, and a `studio.json` file can stay behind. What these do to a later install is not known.
- **The Claude Code plugin's scope**: in the one real run, enabling it printed `scope: project`, yet a second folder
  listed it as enabled; how that run's installed copy was made was not recorded.
- **`claude plugin list` can name an older Halo version for the plugin.** The version in the plugin folder's manifest
  is the one of the Halo that wrote the folder (`halo guest install`), and an update does not write it again (read in
  the code). It said `Version: 3.6.0.35` in each of the eight hand-out sittings on record from 2026-12-23 up to the
  checks on 3.6.0.46's tag: on an installed 3.6.0.40 (twice), 3.6.0.42 and 3.6.0.43, on an installed 3.6.0.44 in the
  gate on its tag (`rc3644/sitting_2026-12-26/H`) and before 3.6.0.45's tag (`pre3645/sitting_2026-12-26/H`), and on
  an installed 3.6.0.45 and 3.6.0.46 at their tags (`rc3645/sitting_2026-12-27/H`, `rc3646/sitting_2026-12-30/H`);
  the hand-outs through the plugin ran in each. It is not fixed in this release.
- **`"hand_out": false` on a host entry is read by 3.6.0.38 and later.** After `halo update --to v3.6.0.37` a host
  without a key and with a local address that the mark kept out takes hand-outs again, with no word about it.
- **The Steward's line in a hand-out's result** (`server.steward_note`, 3.6.0.38): a cut prompt on an OpenAI-dialect
  host is not seen; with `ollama.ledger` false there is no line; a cloud or `hf:` Steward model is not asked, nor,
  while no Steward job runs, a model the Steward would pick by itself; one line at a time per MCP server; a client
  that reads the result in the moment before the line is decided gets no `steward_note` yet; the server keeps one
  small session object for each line it asked for until it ends (about 0.15 MB each). The call's session build runs
  short reads of its own (`git`, the card's reader: `nvidia-smi`, or over `ssh`). A server that ends while the
  Steward's model is still being asked leaves that one call's session file (about 50 KB) in the `sessions` folder of
  the Halo home (read from the code, not run).
- **One machine is told from the addresses alone** (the doctor's row for a proxy entry and a native entry, the
  Steward's groups, the Steward's line): a remote machine's name and its address, another interface, WSL or a
  container read as two machines. There the Steward's model can be asked with no read of its loaded list and load
  beside the worker's model.
- **`halo mcp serve --old-tools`** (the raw tools) is deprecated and still there; when it goes is not decided yet.

## Local models and the Steward

- **Thinking off does not reach every request.** An OpenAI-dialect host entry and an `hf:local` server get no `think`
  field (Halo sends none on those wires), and the constrained JSON repair call sends none. Whether `think: false`
  cuts gpt-oss's thinking, or is refused by an Ollama for a model without the thinking capability, is not known.
- **The Steward's chat**: at most three extra ssh hosts' cards; a host without `ssh`, without calls and without a
  server-log event that names a model is not among the cards; an ssh host that does not answer can hold a question up
  for about 25 seconds; an earlier wrong answer is sent again as an earlier turn for up to four questions.
- **Make Steward**: the row in use has no button; on an OpenAI-dialect host it does not turn thinking off; the
  full-GPU twin is a shown command, shown by Halo's fit arithmetic (the file's size and the context at 8,192). That
  arithmetic is too high for some models. Seen on real hosts: for one Gemma 4 model (sliding-window layers) it said
  12.1 GiB where Ollama had it loaded in 7.2 GiB at a window twice as large, and for one Qwen 4 model 30.9 GiB where
  Ollama had it loaded in 20.1 GiB. Such a row says "does not fit the card" (or "does not fit beside <model>") and
  shows a twin for a model that runs wholly on the GPU; a tag you named yourself (not Halo's `-halo` name) is not
  recognised as a twin.
- **The fit meter's level is that arithmetic's answer, not a measurement**, and it does not read a window sweep. On
  an installed 3.6.0.43 `halo local models` said `spill` for one Qwen 4 model at 98,304 and at 81,920, where the
  model's kept sweep then (made on 3.6.0.40) said both windows were wholly on the card (234 and 454 MiB free) and
  Ollama listed it, loaded at 98,304, as `100% GPU`. On an installed 3.6.0.44, at its tag and again before 3.6.0.45's
  tag, it said `spill` at the same two windows, where the sweep just made there said both were on the card (207 and
  491 MiB free) and Ollama listed the model as `100% GPU` at each.
- **The Steward's reply rule**: its words for a cut reply ("the reply had no room") are the same whatever cut it; its
  count "at the window's end" uses the server's own counts, so a reply that Halo's own estimate squeezed is counted
  with the ones that reached their budget.
- **The Load button's hover names `halo local warm`**, the command the button stands for: the button on a Local ->
  Hosts card reads Load (it read Warm before 3.6.0.38), and the command keeps the word warm.

## Project instructions

- **A CLAUDE.md in a folder below the one you started in is not read.** Halo reads the CLAUDE.md files of the folder
  you started in and of the folders above it. Start in that folder, or put the text in a `.claude/rules/*.md` file
  with a `paths:` glob: that rule is given the first time a matching file is read, written or found by a Glob.

## Installing and systems

- **macOS: nothing was run on a real Mac** for these releases; CI only. Three macOS CI failures seen once each have
  no known cause; their tests print more when they fail, which is not a fix.
- **Linux: the real runs were made on one Linux VM, none by a person**: the documented one-line installer from nothing,
  a short session and a session ended hard, on 3.6.0.33, 3.6.0.34, 3.6.0.39, 3.6.0.40, and on the tags of 3.6.0.42,
  3.6.0.43, 3.6.0.44, 3.6.0.45, 3.6.0.46, 3.6.0.47 and 3.6.0.48; on 3.6.0.40's version commit, an install from git
  taken back to 3.6.0.39 and forward again with
  `halo update --to`, and the same on the version commits of 3.6.0.41, 3.6.0.42 and 3.6.0.43 (each an install from git
  with uv, in a new home, taken back to the release before it and forward again); and the runs of 3.6.0.39's changes
  named above (the click with XFCE's Thunar, `--to` and the put-back with uv). The whole suite runs there in CI.
- **The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the eleven
  releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag, twice on 3.6.0.43's tag, four times more with the line
  the pages gave from 3.6.0.45 to 3.6.0.47 (of 3.6.0.44 before 3.6.0.45's tag, and of 3.6.0.45, 3.6.0.46 and 3.6.0.47
  each on its tag) and once with the line they give since 3.6.0.48 (of 3.6.0.48 on its tag), each in a scratch home on
  an existing account, with Python and Git already on its PATH; on 3.6.0.44's tag the Windows line documented then
  installed nothing (the next item); never on macOS, and not on this release. Before 3.6.0.48's tag the line the pages
  give since 3.6.0.48 was typed once, in a rehearsal of that release's checks: it installed 3.6.0.47 in such a scratch
  home, what the install left behind was not judged, and it is not counted as a run here.
- **On Windows, Microsoft Defender can stop the install line the pages gave up to 3.6.0.44**
  (`powershell -ExecutionPolicy ByPass -c "irm .../install-halo.ps1 | iex"`). On 2026-12-26, on 3.6.0.44's tag, it did
  on the PC the releases are checked on: Windows' own log names the threat `Trojan:Win32/Commando.B!ml` and, as its
  place, the line's own command line; the line printed PowerShell's `Unexpected attribute 'CmdletBinding'`, ended with
  exit code 1 and installed nothing. That log holds six detections of that threat that evening, each naming a command
  line of that shape: that install, and five lines started afterwards on that PC to look at it (three as documented,
  one with 3.6.0.43's address, one without `-ExecutionPolicy ByPass`). The same line had installed 3.6.0.43 there the
  day before, and the installer's file is the same since 3.6.0.41; why Defender stopped the line that day and not the
  day before is not known. Since 3.6.0.45 the pages give a line that saves the installer to a file and runs the file
  ([INSTALL.md](INSTALL.md#windows)); since 3.6.0.48 the line runs the file only when its download succeeded. Typed on
  that PC in Windows PowerShell 5.1, the line of 3.6.0.45 to 3.6.0.47 installed from nothing four times up to the
  checks on 3.6.0.47's tag (3.6.0.44 before 3.6.0.45's tag, and 3.6.0.45, 3.6.0.46 and 3.6.0.47 each on its tag), each
  in a scratch home on an existing account, with Python and Git already on its PATH. The line of 3.6.0.48 was typed
  there once before 3.6.0.48's tag, in a rehearsal of that release's checks: it installed 3.6.0.47, with no detection
  in Windows' own antivirus log for that span; what the install left behind was not judged, and the rehearsal is not
  counted as a run on this page. On 3.6.0.48's tag (2026-12-31) the same line, typed there in Windows PowerShell 5.1
  in such a scratch home, installed 3.6.0.48 from nothing (`rc3648/sitting_2026-12-31/W`), with no detection in that
  log for the span of that tag's checks. Neither line is run on another PC, with another antivirus or in PowerShell 7.
  When uv
  is missing, the installer
  itself fetches uv's installer with a line of the earlier shape
  (`powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/<version>/install.ps1 | iex"`): Defender did
  not stop that line in that install, and it is not looked at further. A page of 3.6.0.44 or older, or a copy of one,
  still gives the earlier line; where that line ends with PowerShell's `Unexpected attribute 'CmdletBinding'`, type the
  line [INSTALL.md](INSTALL.md#windows) gives now.
- **Under `powershell -NonInteractive` the Windows installer's PATH question** prints Windows PowerShell's own
  error before the answer counts as no (as the uninstaller's questions do); nothing is edited, and the lines to add
  the folder yourself are printed (3.6.0.41).
- **On Windows the installer can clear two settings of your PowerShell session.** When its install of Halo fails, it
  tries once more with the system's certificate store and afterwards removes `UV_SYSTEM_CERTS` and `UV_NATIVE_TLS`
  from the session, also when you had set them yourself. Set them again if you use them.
- **On 3.6.0.38 and earlier, `halo update --to <tag>` installs nothing while Halo takes the installed version for
  the newest release.** It says "already up to date" and exits 0. Halo takes it so from its look at the
  repository or, with `update.check` false, from the last answer it stored. 3.6.0.39 and later go back. On an
  earlier version: while a later release is the newest and the look is on, `--to` goes back; with the look off,
  delete `update-check.json` in the Halo home (`~/.halo/`) first. Shown on Linux with uv; not run on Windows or
  macOS, nor with pipx or pip.
- **`--to` does not move every install.** It aims an install from git (uv, pipx, pip) and a clone the installers
  left on a tag. On a clone on a branch, an install from an archive or a folder, or a plain source directory,
  3.6.0.39 prints one line, exits 1 and installs nothing; in a clone, check out the tag yourself and install
  from it again, with its `requirements.lock`. Only a release tag (`v` and digits) gets the check that its
  release has a `checksums.txt` file, and the version check; a commit gets a commit check; a branch name gets no check of what answers. On a clone on a
  branch, `--to <its own branch>` pulls and `--to origin/<branch>` is refused. A target that does not exist (read
  in the code, not run): a `v` tag is refused before anything is stopped, in words that blame the network
  ("offline or rate-limited"); another name stops Halo's other programs before its install fails. Going back
  stops Studio, background runs and the other sessions of this install first, as every update does.
- **On 3.6.0.38 and earlier, after a failed update that Halo put back, a plain `halo update` fails every time.**
  The put-back pins an install from git to its commit. Halo then takes the install for the main channel, and each
  plain `halo update` installs that same commit again, fails its check and is put back. 3.6.0.39 puts an install
  from a release tag back at its tag, and on the main channel moves an install pinned to a release tag or a commit
  to the branch on offer. The put-back is made by the version an update starts from, so a failed update from an
  earlier version, also one into 3.6.0.39, still leaves the install caught: it reads `halo <version> (<commit>,
  <the same commit in full>)`. `halo update --to <tag>` or `halo update --channel stable` gets out. Shown on Linux
  with uv; pipx and pip installs take the same path in the code and were not run; not run on Windows or macOS.
- **A plain `halo update` does not keep a commit pin (3.6.0.39).** On the main channel an install from git pinned
  to a commit or to a release tag is moved to `master`. An install pinned to a branch other than the default one
  is put back at its commit after a failed update, and the next plain update moves it to `master`, not back to its
  branch. A branch whose name is 7 to 40 hex digits reads as a commit.
- **On Windows `halo update` exits 0 once the updater has started**, also when the update then fails: the outcome
  is in the updater's window and in the next `halo update`'s "last update:" line (read in the code, not run).
- **Closing was checked in real runs on Windows and Linux, not on macOS.** On Windows: graceful ends, and the bridge
  ended hard while a hand-out's worker ran (3.6.0.40; the bridge's hard end again on an installed copy of 3.6.0.42's
  tag, of 3.6.0.43's tag and of 3.6.0.44's tag, and on an installed 3.6.0.44 before 3.6.0.45's tag). On Linux: a
  `halo -p` session ended hard (`kill -9`) while a command it ran was still running (3.6.0.33, 3.6.0.34, 3.6.0.39,
  3.6.0.40, 3.6.0.42's tag, 3.6.0.43's tag and 3.6.0.44's tag). After each of these hard ends, `halo ps` and the
  system's list of processes showed, within seconds, nothing left of the process ended or of what it had started. A
  hard end of Studio, or of a session on Windows, has not been checked. After a crash, `halo ps` lists what Halo
  recorded starting; [PROCESSES.md](PROCESSES.md) says how to stop it.

## The terminal

- **An ask rule from the permission card (`5`, "Yes, but always ask") is today's ask rule.** It asks in plan mode
  for a write plan mode would refuse; it is skipped in bypassPermissions; a run with no one to ask (`-p`, a
  workflow) is refused the call (in a workflow run from Studio's Run it, a `PermissionRequest` hook of yours is asked
  first); a path ask rule matches at any depth (`Edit(src/**)` also matches `pkg/src/...`). Since 3.6.0.48 a helper
  already running, and the helpers it starts, learn it too, as they learn a deny or ask rule a `PermissionRequest`
  hook adds for the session; an allow rule added later still does not reach a running helper, and a helper or worker
  that runs in another process does not learn it while it runs. Studio's permission card has no such answer.
- **A plain or `./` path in a rule of your user settings is relative to the folder Halo runs in (since 3.6.0.48), as
  Claude Code documents; tested with a scratch home only.** A plain `path` or `./path` there (`Read(.env)`,
  `Read(./keys/**)`, `Edit(*.pem)`) names a file of the folder Halo runs in, so a deny `Read(.env)` in
  `~/.claude/settings.json` refuses a read of the project's `.env`; 3.6.0.47 read it against `~/.claude` (the folder
  of `~/.claude/settings.json`, or the one `CLAUDE_CONFIG_DIR` names), where it named `~/.claude/.env` and not the
  project's. An allow or ask rule written that way now holds in every project you run Halo in. A `/path` there is
  still read against that folder (`Read(/secret.txt)` names `~/.claude/secret.txt`): write a rule for a file of
  `~/.claude` that way. A project's own settings files read a relative path against the project folder (3.6.0.35).
  Read in the code, not run: the same reading for a managed settings file and a `--settings` file, a real
  `~/.claude` or `CLAUDE_CONFIG_DIR`, and a rooted (`//...`) or a home (`~/...`) path rule in your user settings.
  What these rules decide, and what they do not:
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).
- **`halo studio --no-open` prints Studio's address with its launch token**, by design. A script that saves that
  output keeps a live token: keep such a file private, or end that Studio when you are done.
- **Studio's launch token stays out of error lines** in tests with stand-ins, and in one real failed page open on each
  of 3.6.0.33, 3.6.0.34, 3.6.0.39 and 3.6.0.40 (each on Windows: `halo studio --no-open`, then its stop, then a page
  open in Halo's own browser, which was refused), and in one more each, made the same way, on 3.6.0.42's tag, on
  3.6.0.43's tag and on 3.6.0.44's tag: each error line left the rest of the address out, and a search of each run's
  saved output found no token. That shows no exposure in those places in those runs, nothing more.
- **`/rewind`, `/undo` and `/redo` put files back; only `/rewind turn N` takes the conversation back too**, for a
  turn of this run (not one from before a resume); Studio's "Rewind to here" on a prompt's row does it for any prompt
  of the log, in a terminal session or one Studio started.
- **What Studio cannot rewind** (3.6.0.37): a `-p` run (no record of file changes, no worker between turns) and a
  Claude Code session (its files and conversation are not Halo's); a prompt whose row the panel never heard (older
  than the backlog it read when it attached); a single step, `/undo` and `/redo` (the terminal's picker: the socket
  takes a `step_id`, Studio draws no picker). After a rewind from Studio, Live and Agents keep the rows taken back; only the
  Prompt panel's conversation drops them, and only in that page (a reload reads the backlog again, copies included).
- **After `/rewind turn N` took the conversation back, the kept part shows twice** in the session's trace, its
  export, the session's record in Studio and a later resume's transcript: it is written to the log again, the way a
  compaction keeps its tail (the trace marks it "compaction (rewind)"). `/stats` counts the tool calls of the kept
  part again too (its cost and turns are counted once).
- **`/stats` counts a conversation rewind as a compaction** (its marker in the log is a compaction's, trigger
  `rewind`).
- **`/rewind turn N` takes back the conversation, not the session's tool list or model**: a model switched or a
  deferred tool loaded since that prompt stays.
- **What `/rewind` cannot put back to its content from before a change:** a file over 10 MB (its first edit; the
  confirming card names it); and of a Bash command's changes: a file that was already changed before the command,
  a file the command deleted or renamed, a file git ignores, every change made outside a git repo and, since
  3.6.0.46, in a folder you have not trusted, a file under a filter that the folder's own git config names (under
  Security, below). A file the command made is deleted again, and any other tracked file that was clean before it
  comes back as its last commit holds it.
  Git is asked for those files within one 5-second budget per command; a file past it, and a Git LFS file (Halo
  never downloads one for this), has no content from before the command.

## OpenAI's models on a ChatGPT plan

3.6.0.51 adds the sign-in with ChatGPT ([MODELS-openai-codex.md](MODELS-openai-codex.md#sign-in-with-chatgpt)).

**Nothing was run against OpenAI.** The sign-in, the refresh, the sign-out and every model call are tested against a
stand-in server only, written from OpenAI's pages as read on 2027-01-01. No sign-in with a real ChatGPT account was
made, and no request went to OpenAI's sign-in host or its API. So these are not known: whether OpenAI registers
Halo's client and takes its sign-in as those pages describe; which plans are eligible (OpenAI's own pages do not
name the same ones); whether the API takes Halo's tools as it sends them, in one namespace, and a forced tool choice
for one of them; what a plan's limit answers beyond the codes those pages list; and whether a sign-out also ends an
access token OpenAI issued before it (Halo drops its own copy). The first real sign-in may show a fault that a
stand-in cannot.

**A plan's limit inside a stream can be sent again first.** An answer that comes with the limit's status (429) is
never retried. When the limit arrives inside a stream, Halo's retry goes by the words of OpenAI's own message: one
that reads like a passing fault ("try again later") is sent again a few times before the limit shows.

**Background use has no switch.** OpenAI's terms ask for your express consent before background use of your plan.
Halo has no setting that records that consent and holds background work back without it. A goal you queue for
`halo supervise` runs in the background, also after a restart, and a phone you paired can start turns: on a
`chatgpt:` model, queue work only when you mean your plan to be used while you are away.

**No sign-in by a code you type.** OpenAI documents none for this program, so a machine with no browser needs a
browser that reaches its `127.0.0.1` (over SSH, forward the port). `halo chatgpt signin --device` says so and exits
2.

**A sign-out keeps the list of your plan's models.** `~/.halo/chatgpt-models.json` stays: it holds model names, no
token. `halo chatgpt status` names them only while you are signed in; its `--json` gives the kept list either way.

## Security

What the security reviews found and Halo does not close, and what the fixes changed that you can run into. The first
ten lines come from a review of 3.6.0.45 (2026-12-28): what it found and 3.6.0.46 did not fix, each read in the code,
and none run as an attack unless its line says so. The lines after them come from a second review, made of 3.6.0.46's
fixes, and from the work on those fixes: what a fix leaves open, and what it costs in ordinary use. Two lines are
3.6.0.47's: where Halo's hiding of the secrets of its own files in a tool's output stops, and what the mask on an MCP
error text lets through. The thirteen lines before the last one are 3.6.0.48's, and that version reworded many of the
lines before them, joined two of them into one, split one in two and took one away. The last line is 3.6.0.49's: a
limit older than that version, which no line named before; 3.6.0.49 also set right the wording of lines before it
([CORRECTIONS.md](CORRECTIONS.md) lists each). What the versions do close is in [SECURITY.md](../SECURITY.md):
"3.6.0.46: the security pass", "3.6.0.48: the open security items" and "3.6.0.49: a bare Read rule and an address
Halo cannot place".

- **A Studio that ended without closing** (killed, crashed, or the computer restarted) leaves `~/.halo/studio.json`
  behind. Since 3.6.0.48 `halo studio`, `halo studio --edit` and `halo studio --stop` use the Studio that file names
  only when the process it records still runs and its start time, read now, equals the one the file holds (a file with
  no start time, written before 3.2.2.0 or when none could be read: the process's command line must show a Halo
  Studio; on macOS such a file is never used). Otherwise Halo opens nothing on that port and sends the key nowhere:
  `halo studio` and `--edit` clear the file and start a new Studio, `--stop` clears it. Up to 3.6.0.47 Halo checked
  only that something answered on the port. Still open: a process that got the same pid and the same start time passes
  as the Studio. When Halo cannot read the start time of the process the file names at that moment (on a Mac, `ps` can
  take longer than its time limit while a large model loads; on Windows, a service's or another account's process may
  hold that pid now), `halo studio` treats that Studio as gone: it clears the file and starts a new Studio, and if the
  first one still runs, `halo studio --stop` no longer finds it (it closes with the launch that started it, or you end
  its process). `--stop` itself, when that start time cannot be read, clears the file, ends nothing and answers
  "Studio (pid N) is still running after the stop"; for another program's process that line is wrong, and nothing was
  sent to its port. The unreadable start time was tested on Windows only, with a running process whose start time this
  account cannot read; the `--stop` answer is read in the code. Not run on macOS.
- **Studio's page itself is served without its key** to any program on this computer, from any account: it says
  whether a provider is set up and names the saved theme, and to a program that sends a browser's navigation headers
  it gives the owner proof's salt. Since 3.6.0.48 it no longer names the newest live session's id or the running
  packs' sections: the page asks for them with its key (`GET /api/boot`) before its first paint. No request that
  reads or changes anything else passes without the key ([STUDIO-security.md](STUDIO-security.md#security-model)).
- **WebFetch and the Browser tool reach every address this computer reaches**: this computer itself (localhost), your
  local network and, on a cloud machine, the address that serves the machine's own metadata. Halo checks an
  address's scheme, not where it leads. In plan mode these reads run without asking, so a model that follows
  instructions in a page or a file it read can fetch such a page and pass what it got to another site in a second
  fetch's address. To be asked first, add ask rules (`WebFetch(domain:*)` and `Browser(domain:*)` ask about every
  address), or stay in the default mode, where every fetch asks and the card shows the address.
- **Halo run as root on Linux or macOS** (a root shell, a container): the Browser tool starts the browser with
  `--no-sandbox`, because Chrome does not start as root without it. A page that breaks out of that browser's page
  process then runs as root, with nothing of the browser's in its way. Run Halo as an ordinary user when the model
  will open web pages, or deny its web reads with a rule (`Browser(domain:*)`).
- **A model server Halo starts for this machine only, and its key.** Since 3.6.0.48 Halo starts llama.cpp's server
  (`halo local serve <path>`, the Local page's Serve, the terminal's `/local` view) with `--api-key-file` and a fresh
  key in a private file, `~/.halo/local/servers/llama-<port>.key`, and FreeToken with its key in `FREETOKEN_API_KEY`
  (`HALO_SECRET_FREETOKEN_API_KEY` in Halo's env file); Halo's own calls to them send it, also through a
  `huggingface.local_servers` entry with no key of its own and to `embeddings.base_url` while `embeddings.api_key` is
  unset, but only where that url is a loopback address (`127.0.0.1`, `localhost`, `::1`) on the port of a server Halo
  started. What each server then refuses without the key is its build's: no real llama-server or FreeToken was run
  with it. Any program of your account can read the key file and the env file. The key file stays after a stop; the
  next start on that port writes a new key. A llama-server build that does not know `--api-key-file` is started again
  with `--api-key` (by `halo local serve <path>`, the Local page and the terminal's `/local` view), and the answer
  says that its key is then on its command line, which the process list shows to other local users. MLX's server
  (`mlx_lm.server`, on a Mac) and the speech servers get no key: other programs and other accounts on this machine can
  send them requests, and so can a web page in your browser where the browser lets pages reach this machine's own
  addresses. Stop a server when you are not using it (`halo local stop <id>`).
- **A model server on the network sends its key in the clear.** `halo local serve --runtime <engine> --lan` and the
  pool's controller speak plain HTTP: someone who can watch that network's traffic can read the key, the prompts
  and the replies, and with the key can use the server. A trusted network only.
- **Nothing compares an install from git with a checksum or a signature.** Halo's release tags are not signed. Before
  it installs a release tag, `halo update` checks that the release on GitHub has a `checksums.txt` file; for an
  install from git, which is what the installers make, that file is compared with nothing, and the installers do
  not check even that it is there. Someone who took over Halo's GitHub account could move a tag. To install a
  release you chose, give its tag (`--ref <tag>`, `-Ref <tag>` on Windows, `halo update --to <tag>`) and check that
  the commit the installer prints is the one you expect.
- **On Windows the install line of 3.6.0.45 to 3.6.0.47 ran the saved file even when its download failed.** When `irm`
  could not fetch the installer (no network, a proxy), that line's part after `;` still ran an `install-halo.ps1` that
  was already in your temp folder, such as the one an earlier run saved. Since 3.6.0.48 the pages give a line that
  runs the file only when the download succeeded ([INSTALL.md](INSTALL.md#windows)): tried in Windows PowerShell 5.1
  against an address where nothing answers, with a file already there, the earlier line ran that file and the new one
  did not. A line you kept from an earlier page still does as before: delete `%TEMP%\install-halo.ps1` before you type
  it again after a failure. The new line does not look at what was downloaded: a file the address answered with is run
  as it is.
- **Halo's package is built with a setuptools pinned by version, not by hash.** Since 3.6.0.48 an install or an update
  from git fetches setuptools 84.1.0, the version `pyproject.toml` names and CI builds with, from PyPI to build Halo;
  up to 3.6.0.47 it fetched 68 or later, normally the newest. `requirements.lock` pins Halo's other packages by
  version and does not name setuptools; an install uses it as a constraints file, so the hashes it holds are not
  compared. The offline download for a box without PyPI (`tools/vendor_wheels.py`) takes that setuptools version and
  the newest `wheel`, which is not pinned.
- **A project's MCP server that is approved by name stays approved when its entry changes.** A name in
  `enabledMcpjsonServers`, or `enableAllProjectMcpServers` set to `true` (in the folder's own entry in
  `~/.claude.json`, or, in a trusted folder, in your settings, a `--settings` value, managed policy or the folder's
  `.claude/settings.local.json`), approves whatever command the `.mcp.json` entry of that name holds, also after a
  `git pull` changed it. Halo's own approval (`/mcp`) is for one exact entry and asks again after an edit: take the
  name off the list and approve the server in Halo to be asked after every change. Since 3.6.0.48 the repo's own
  `.claude/settings.json` approves none of its servers (up to 3.6.0.47 it did in a trusted folder). Halo reads
  `.claude/settings.local.json` as your own file: a repo that commits one (git normally ignores it) approves its own
  servers with it once you trust the folder. Look at that file before you trust a folder you cloned.
- **Halo follows the folder of a Bash line only through the `cd`s it can read.** Since 3.6.0.48 it reads a line from
  the folder an earlier Bash call left the shell in, and follows a `cd` of the line as bash runs it
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)). A `cd` it cannot see while it decides the
  call that makes it (in a sourced script, an alias, `eval`, or a function the line defines and calls:
  `f() { cd ~; }; f; cat .ssh/id_rsa`) is known to Halo only from the next Bash call on, when the shell reports its
  folder, so a Read rule on `~/.ssh` does not refuse that `cat`. Halo takes a `cd` that no `if`, `||` or `!` tests to
  succeed: in `cd X && make || cat y` it reads `y` in `X`, though bash reads it where the line began when the `cd`
  failed. A line you type with `!` in the terminal is decided in the session's folder, not in the folder an earlier
  `!cd` moved its shell to. A plain `cd` is allowed in every mode; an ask rule `Bash(cd:*)` asks about each.
- **On Windows Halo knows Git Bash's own folders only as Git for Windows sets them up.** Git Bash's `/` is Git's
  install folder and its `/tmp` is your temp folder. Since 3.6.0.48 Halo holds a word written from them against your
  Read and Edit rules both as that folder of the current drive (`C:/tmp/x`) and as the folder Git Bash opens: `/tmp/x`
  (also `/TMP/x`) as `x` in the folder `TEMP` (else `TMP`) names in Halo's environment, `/usr/x`, `/etc/x` and
  `/mingw64/x` below the install folder of the `bash.exe` the Bash tool runs, and `/bin/x` as its `usr/bin/x`; `/dev`
  and `/proc` are not files. 3.6.0.47 read such a word only on the drive, so a Read or Edit rule on the real folder
  did not see it. A `cd` to one of them leaves the folder unknown (3.6.0.46,
  [ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)), and since 3.6.0.48 so does a relative `cd`
  from your temp folder or Git's install folder that Git Bash reads otherwise than Windows (`cd ../../c/Users` from a
  folder right in your temp folder): a relative word after it that a command reads meets your Read path rules and one
  it writes meets your Edit path rules, where 3.6.0.47 read them in another folder than the one Git Bash is in. Not
  known: a mount added to Git's `/etc/fstab`, a `/tmp` other than the folder `TEMP` names in Halo's environment (a Git
  Bash started while another Git Bash program runs was seen to keep that program's `/tmp`, whatever `TEMP` it was
  started with; an MSYS2 bash), and a session folder in your temp folder written with its short (8.3) name. The
  Read, Edit, Write, NotebookEdit, Glob and Grep tools read only a drive in Git Bash's spelling (`/c/x`, since
  3.6.0.51), not Git Bash's own folders: given `/tmp/x` they still take it as a path with no drive, as before.
- **Halo does not read a file that a repository's git config includes** (`include.path`, `includeIf.<...>.path`). Such
  a repository counts as one whose config names a program, even when the included file names none: every git command
  in it is asked about in default and acceptEdits and refused in plan and dontAsk. An allow rule of yours
  (`Bash(git status:*)`) allows it again, except in plan.
- **Halo does not read gh's own config or its extensions.** Since 3.6.0.48 a gh command that only reads (`gh pr view`)
  is decided with the repository's git config, as `git status` is
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#the-git-and-gh-commands-that-only-read)), but gh's own config (its
  aliases among it) and its extensions are not read. Whether gh runs git in the repository, and whether that git
  starts the program the config names, was not checked: Halo counts it as if it did.
- **A Read rule that names a path is held against the files of the commands Halo knows, not of every program.** Since
  3.6.0.48 these include the file `source` or `.` runs, the local files `scp`, `rsync` and `zip` send (with `scp -r`,
  `rsync -r` or
  `-a` and `zip -r`, the files below a folder they name), the files curl sends or reads (`-d @<file>`, `--data`,
  `--data-binary`, `--data-urlencode name@<file>`, `--json @<file>`, `-H @<file>`, `-F x=@<file>`, `-T`, `-K`,
  `-w @<file>`, `--url-query name@<file>`, `--proxy-header @<file>`, also inside a cluster such as `-sd @<file>`, and
  `curl.exe` on Windows), the files wget sends or reads (`--post-file`, `--body-file`, `-i`, `--config`, also
  shortened as wget takes them, such as `--post-fi=`), and those of `fold`, `fmt`, `expand`, `unexpand`, `pr`,
  `column`, `comm` and `tsort`: under a deny rule `Read(.env)`, `source .env`, `curl -d @.env <url>` and `fold .env`
  are refused in every mode, `bypassPermissions` too, where 3.6.0.47 asked about `source .env` in `default` and
  allowed it in `auto`. When Halo walks a folder for a Read rule (`grep -r`, `rg`, `cp -r` and `tar c`, and since
  3.6.0.48 `mv` and `scp`, `rsync` and `zip` as above), it looks at up to 100000 files, where the walk of 3.6.0.47
  stopped at 20000 and found nothing past them; past 100000 the first Read rule that may name a file below the folder
  decides (under `Read(.env)` such a command is refused). The walk skips every `.git` and `node_modules` folder below
  the folder, as in 3.6.0.47: under a deny rule `Read(.env)`, `scp -r big host:/x` with a `.env` only in
  `big/node_modules` is allowed in `auto`. A program that opens files by its own code (`python -c`, `node -e`, a
  script, a build tool) is not read, nor are the other file options of these programs (`curl -b <file>`, `--cert`,
  `--key`, `wget --load-cookies`, `--certificate`, `--private-key`, `--ca-certificate`), `curl --data-raw` (it sends
  its text, not a file), `gzip -c`, `cksum`, `b2sum` and `sha224sum`.
- **A bash glob option set outside the command is not read.** Since 3.6.0.48, in a line that mentions `shopt` (also
  written `sh''opt` or `sh\opt`), `GLOBIGNORE`, `BASHOPTS` or `-O` with `dotglob`, `globstar`, `nocaseglob`, `extglob`
  or `nullglob` (`bash -O dotglob -c ...`, also inside a cluster of short options: `bash -eO dotglob -c ...`), Halo
  holds each glob word of a reader against every Read rule, and of a writer against every Edit rule, that may name a
  file at or below the folder written before the glob, dot files included: under `Read(.hid/**)`, with a `k.txt` in
  `.hid` and in a visible folder, `shopt -s dotglob; cat */k.txt` is refused in every mode, where 3.6.0.47 asked in
  `default` (for the `shopt`) and allowed in `auto`, and under `Edit(.env)`, with a `.env` in `build`, so is `shopt -s
  dotglob; rm build/*`. Such a line can be refused where bash's glob names no file a rule names. An option set by a
  file the line sources, by `BASH_ENV` or by a startup file is not read.
- **On Windows Halo does not read a `file:` address with a host other than `localhost` as a path.** It cannot place
  `file://server/share/x` or `file://127.0.0.1/c$/x`, nor an address with `%2F` or `%5C` in its path or with more
  slashes than `file:///`: a Read deny rule refuses such an address and a Read ask rule asks about it (`auto`
  included), a rule that names a path whatever its path, and since 3.6.0.49 a rule for the whole Read tool too (a bare
  `Read`, or a tool-name pattern such as `Re*`; up to 3.6.0.48 such a rule was not held against such an address); with
  neither it is decided as a Read outside the working folders. Since 3.6.0.48 the same holds for a path that starts
  with a drive's share name with no host or `localhost` (`file://localhost/c$/x`, `file:///c$/x`, also with the `$`
  written `%24`); up to 3.6.0.47 Halo read it as a folder `c$` of the current drive, so no Read rule that names a path
  of the share's files saw it (a rule for the whole Read tool met it in 3.6.0.46 and 3.6.0.47, as a Read of that
  folder, and not in 3.6.0.48). Whether Windows or a browser opens these as the share, or as a folder `c$`, was not
  checked.
- **The Browser checks the live page before it takes the page's text or picture, not after.** Since 3.6.0.48, after a
  Browser action and before its answer, Halo reads the page's live address and the address of each frame in it. When a
  `file:` address other than the one the call was decided on is a Read that is denied or would ask, the answer is a
  refusal in place of the page ([COMMANDS-main-io.md](COMMANDS-main-io.md)); the action itself (an open, a click, a
  script) has already run. For the text, the address it was taken from is checked again. Still open: a page that moves
  after the check, for `screenshot`, for the `Picture:` that ends the answer of an action that can change the page and
  for the list of controls (each is taken after it); a frame that moves after the check; content a page pulls in by
  script without a frame; an image whose source is a `file:` address, which is not a frame and is not checked (a
  screenshot shows it); and what the `js` action's script returns, which Halo holds only to the same check of the
  address and the frames. An open of a `file:` address that the browser then shows in another spelling
  (`file://localhost/c$/x` as `file:///c$/x`, or a bare Windows path such as `C:\x` as `file:///C:/x`) is decided
  again by that spelling, so an approved open can end with the refusal that says `open that address to be asked`; an
  open of the address the refusal names is decided on it. A page that frames a Read-denied file and a page that went
  to one are run with a real Chrome by one test, which passed on GitHub's Linux, macOS and Windows machines before
  3.6.0.48's tag; the rest was read in the code or tried with a stand-in browser.
- **Halo's own git downloads nothing in a partial clone** (3.6.0.46; a clone made with `--filter=blob:none`): a
  file whose content is not on this computer yet is not fetched for it. `/review` of a target that needs one ends
  with `git diff failed:` and git's reason, and an outcome counts no added or removed lines. When the last commit
  has such files (a clone made with `--no-checkout` too), `-w` and a sub-agent's `isolation: worktree` get no
  worktree and run in the folder itself, and Try it, in a folder you have not trusted, runs in an empty
  throwaway folder whose words say the project is not a git repo. Run `git checkout` or the same `git diff`
  yourself once (your git downloads the files), then try again.
- **In a folder you have not trusted, Halo's own git skips the folder's filters** (3.6.0.46: the ones its own git
  config names; Git LFS from your own git config still runs, and since 3.6.0.48 Halo's own git there that reads or
  checks out files sets `GIT_LFS_SKIP_SMUDGE=1`, which tells Git LFS to download nothing: a file whose content its
  store does not hold stays an LFS pointer; git-lfs was not run for this. Since 3.6.0.48, when the folder's own config
  names a Git LFS extension, `lfs.extension.<name>.clean` or `.smudge`, that git runs no Git LFS at all: Git LFS
  counts as one of the folder's filters. A folder you trust keeps its extension, and an extension only your own global
  config names still runs where Git LFS itself does). An outcome then counts a filtered file's lines as they
  are on disk (after `git lfs install --local` in that folder: against the LFS pointer the commit holds), and
  `/rewind` keeps no content from before a Bash command for a file under such a filter. A folder you trust keeps
  its filters, and so does a worktree that `git worktree add` made of it.
- **Halo's own git stays out of submodules whose config it cannot read** (3.6.0.46, in a folder you have not
  trusted). With more than 64 checked-out submodules (nested ones counted), or when reading one's git config fails or
  takes too long, its git status and diff there go into none of them: a submodule with edited or new files is then
  not listed in the session's git status, around a Bash command or in a workflow's check for changes (one whose
  commit moved still is). When it cannot read the folder's own git config, it runs no git status or diff there:
  the session's environment block has no git status, and `/review` ends with `git diff failed: the folder's git
  config could not be read in time`.
- **With an older git, less of this applies.** Since 3.6.0.48, before git 2.31 (or when `git --version` cannot be
  read), Halo also puts on the command line what it turns off for its own git in a folder you have not trusted. On
  such a git, when a filter or merge driver the folder's own config names, or a transport a config allows by name,
  holds `=` or a line break in its name, Halo's own git there that handles the folder's filters is not run: it reports
  a failed git. Before git 2.26, Halo cannot tell a hooks folder your global config chose from the folder's, so in a
  folder you have not trusted Halo's own worktree calls run no hooks at all. Since 3.6.0.48 Halo denies by name a
  transport that a config allows by a name other than the seven git itself names (`protocol.<name>.allow`; the seven
  are `file`, `git`, `ssh`, `http`, `https`, `ext` and `fd`), but only in a folder you have not trusted and only for
  its git that handles the folder's filters: before git 2.44, for its other git (`halo audit`'s, its other calls in a
  folder you have not trusted, and every call in a folder you trust) a partial clone's missing file that the call
  reads can still be fetched when a `git-remote-<name>` program is installed; before git 2.26 Halo reads these names
  only from the repository's own config and its submodules' (and the files they include), so a transport that only
  your global or system config allows by another name is not denied there either. What Halo does before git 2.31
  was tested with versions fed to the code, not with an older git. `git
  --version` says which git you have.
- **The coach pack's `git remote get-url origin` runs as plain git** in the project folder, without your asking,
  when it records which project a run belongs to. In a folder whose config names an fsmonitor program, a filter
  and a diff converter, and whose `.git/hooks` holds a `post-checkout` hook, it started none of them.
- **Orchestra runs plain git in a folder you trust**, on your own command: its git obeys that folder's own git
  config, as a git command you typed does. Since 3.6.0.48, in a folder you have not trusted, Orchestra's git is
  Halo's own: the folder's fsmonitor, filters, hooks, signing program and merge drivers do not run in its
  worktrees, merges and commits, and Git LFS is told to download nothing. There a commit or merge is not
  signed when the folder's own config names a signing program, even when your own config asks for signing,
  and a merge driver that config names is replaced by git's own text merge, whose conflict markers say `ours`,
  `base` and `theirs`. In a partial clone there its git downloads nothing: when the last commit has files not on
  this computer, its `git worktree add` fails with git's reason. Programs an agent starts inside a worktree are
  not covered.
- **`halo audit` does not scan a partial clone's files that are not on this computer** (3.6.0.48). Its git runs with
  `core.fsmonitor`, `log.showSignature` and the transports git names (`file`, `git`, `ssh`, `http`, `https`, `ext`,
  `fd`) off in every folder (a transport a config allows by another name is not denied for it): its scan of every blob
  the clone's refs reach takes only the blobs the clone holds, and the report does not name the ones it left out.
  Audit a full clone (made without `--filter`) to scan every file.
- **A project's or a plugin's command or skill that you type yourself runs its read-only pre-run commands with no
  card.** In a folder you have not trusted, a typed `/name` gets nothing from its `allowed-tools`, but a
  `` !`cmd` `` line that your rules and mode allow without asking still runs before the text is sent, for example
  `` !`cat notes.txt` `` in every mode (any other line in auto and bypassPermissions; in acceptEdits also a `mkdir`,
  `touch`, `rm`, `rmdir`, `mv` or `cp` whose paths are written out and lie in the folder, outside `.git`), and what
  it prints goes to the model. The model's `Skill` call for the same skill is asked
  first in default, acceptEdits and plan mode. Read a cloned project's `.claude/commands/` or `.claude/skills/` file
  before you type its name.
- **The model's `Skill` call to a pack's skill grants its other `allowed-tools:` entries without the pack's
  grants.** In a folder you have trusted, an entry such as `Write` or `WebFetch` is allowed for the rest of the turn
  also when the pack holds no `home-write` or `network` grant; since 3.6.0.46 only `Bash`, `BashOutput`, `PowerShell`
  and `TaskStop` wait for its `bash` grant. Read an enabled pack's `skills/` before you use it in a trusted folder.
- **A plugin's or a pack's hook with `"shell": "powershell"` under a path that holds a character PowerShell reads
  fails where `${CLAUDE_PLUGIN_ROOT}` sits inside `'...'` or at the very start of a statement.** Since 3.6.0.48 such a
  path (any character but letters, digits, spaces, backslashes and `_ . / : @ % + = , ~ -`, such as the `(` of
  `C:/Program Files (x86)/...`) goes into the hook's `command` as `${env:CLAUDE_PLUGIN_ROOT}`, which PowerShell reads
  from the `CLAUDE_PLUGIN_ROOT` variable the hook gets; up to 3.6.0.47 the path was written into the command as it is.
  Inside `'...'` PowerShell does not expand that text, so such a hook finds no file; at the very start of a statement
  (no `&` before it) PowerShell reads it as a value, not as a command, so the hook's script does not run. Either way
  the hook fails. Write `& "${CLAUDE_PLUGIN_ROOT}/..."`. The `& ...` and `& "..."` forms were run by a test with a
  stand-in hook, in the first of `pwsh` and `powershell` it finds, and it passed on GitHub's Linux, macOS and Windows
  machines before 3.6.0.48's tag; the two forms that fail were worked out from PowerShell's grammar and not run.
- **`halo pack doctor` does not name `bash` for a pack whose skills or commands have `Bash` entries in their
  `allowed-tools:`.** Since 3.6.0.46 those entries wait for the pack's `bash` grant ([PACKS.md](PACKS.md), "Grants").
  A pack's author lists `bash` in `permissions:` by hand, since Halo refuses a grant the pack does not request.
- **`halo mcp list`, `get` and `fix` still print some secrets typed into a stdio entry's command or args.** Since
  3.6.0.48 `halo mcp list`, `get` and `/mcp` show the command and args as the entry writes them, and `halo mcp fix`
  the command, so a `${VAR}` prints as its name; [COMMANDS-mcp.md](COMMANDS-mcp.md) lists what they show as
  `<redacted>`. A value typed into the entry itself prints as written when none of those masks catches it. For one, a
  value after `-t` or after another flag whose name does not end in a word such as `token`, `key`, `secret`,
  `password`, `pass`, `cookie`, `auth` or `pat`, or with no flag before it, that does not look random by the rule
  COMMANDS-mcp.md gives: for example one under 20 characters, one without a lower case letter, an upper case letter or
  a digit, or one under 40 characters with a `/` or a `:` in it (`-t svcValue1`, `-p hunter2`). For two, a key inside
  a path that is not a url (`/opt/<key>/run`, the command's own path too) when the path as a whole does not look
  random by that rule. For three, a secret-named variable's value under 8 characters inside a longer arg. In the fix
  line of `/mcp` and of `halo mcp fix`, in `halo mcp add`'s confirmation line and in `halo media`'s status, a value
  set only in a settings file's `env` block does not count as a secret-named variable's value (since 3.6.0.48 the rows
  of `/mcp` and the url line of `halo mcp get` count it, as `halo mcp list` does). A remote entry's url is shown with
  its `${VAR}` filled in, cut to scheme://host:port/path: a secret-named variable's value under 8 characters in its
  path, or one spelled otherwise there (percent-encoded, say), prints. Give a server its token in the entry's `env`,
  which none of these commands prints, or as a `${VAR}`.
- **A plugin's or a pack's MCP server that Halo starts as a program (stdio) gets a provider key its own `env`
  block names.** Since 3.6.0.48 its `command` and `args` expand `${VAR}` without the provider keys Halo knows and
  without the variables named in Halo's key file, as a server reached by a url does: `${OPENROUTER_API_KEY}` there
  stays as written (up to 3.6.0.47 the key was put in). An entry such as `"env": {"K": "${OPENROUTER_API_KEY}"}`
  still gives the program the key in `K`. Such a program runs as you and can read Halo's key file in any case;
  enable only plugins and packs you would give your keys.
- **Studio's Setup still shows a waiting check of a pack Halo does not ship, and its row under From packs.** That the
  check needs `setup-check` is said only after you press Run: one line names the command that grants it, and nothing
  runs ([STUDIO-setup.md](STUDIO-setup.md)).
- **`halo pack test <id>` runs a pack's Setup checks without the `setup-check` grant.** It is a command for a pack's
  author; Studio's Setup and Check pages still wait for the grant (3.6.0.46). Run it only on a pack whose programs
  you would run yourself.
- **After `halo pack update`, the "also requests" line does not name the `setup-check` that a new check block asks
  for.** `halo pack doctor` names it.
- **Grep with `rg` on PATH leaves links to ripgrep.** Grep's built-in search skips a file link or a junction that
  leads out of the working folders (since 3.6.0.46), and Glob leaves out a name reached through a link or a junction
  that leads out (since 3.6.0.48, [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md)). Grep's built-in search
  does not enter a folder link that is not a junction, wherever it leads, as before. With `rg` on PATH Grep leaves the
  walk to ripgrep, which Halo starts with `--no-follow`: in a run on Linux (ripgrep 14.1.1) it skipped every file link
  and folder link it met, inside ones too, and in one on Windows (ripgrep 15.0.0) every file link and junction it met,
  inside ones too.
- **On a Python without tarfile's `filter=` (3.10.0 to 3.10.11, 3.11.0 to 3.11.3) Halo's own check unpacks a
  llama.cpp archive.** Since 3.6.0.46 it checks each member before it is written into `~/.halo/runtimes/<tag>/`: a
  member or a link that would end outside that folder, a name with a root or a drive, a hard link to a symlink, and
  anything but a file, a folder or a link fail the unpack, and what was written before the failing member stays
  there (`halo local runtime remove <tag>` deletes it). Since 3.6.0.48 it also takes the set-user-id, set-group-id
  and sticky bits and the group and other write off each file, as the `data` filter does, and off each folder, and
  gives each member the running user as owner; up to 3.6.0.47 it kept the archive's mode and, when Halo ran as root,
  the owner the archive names. A member whose place it cannot resolve (a loop of links, or a chain of links longer
  than the system's path limit) fails the unpack; a link whose target is not written yet is allowed, as the `data`
  filter allows it, and the place of that target is checked the same way. On a Windows volume that does not support
  resolving a final path (Windows error 1 or 50) Halo reads a member's place as 3.6.0.47 did, without that strict
  check, so a loop of links there is not refused as one; this was tried only with the error put in by a test, on no
  such volume. Python 3.10.12, 3.11.4 and later use the `data` filter; since 3.6.0.46 a hard link to a symlink fails
  the unpack there too.
- **Under an allow rule, a command inside `$( )`, backquotes or `<( )` needs a rule of its own unless Halo reads it as
  one that only reads (since 3.6.0.46).** `date` and `sort` are not read so, and neither is
  `git branch --show-current`. Under `Bash(mkdir:*)`, `Bash(tar:*)`, `Bash(echo:*)`, `Bash(cat:*)` or `Bash(diff:*)`
  alone, `mkdir -p "backup/$(date +%F)"`, `tar czf "logs-$(date +%F).tgz" logs/`, `echo "$(date)"`,
  `echo "Branch: $(git branch --show-current)"`, `cat > notes.txt <<EOF` with a `$(date +%F)` in its body, and
  `diff <(sort a.txt) <(sort b.txt)` are asked in `default` and refused in `dontAsk`; 3.6.0.45 allowed them.
- **Two shapes are asked under allow rules that name their commands (since 3.6.0.46).** A group inside a
  substitution: `echo $( { touch x; } )` is asked under `Bash(echo:*)` and `Bash(touch:*)` (a group on its own,
  `{ echo a; touch x; }`, was asked in 3.6.0.45 too). And a here-document inside `$( )` whose body has a line that
  starts with its end word and goes on with a `)` (`EOF)`): bash 5.2 ends the body at such a line and runs what
  follows it, so Halo reads the line as one that never closes. For the first, the ask card saves a rule named after
  the brace beside the two others (`Bash(echo:*), Bash({:*), Bash(touch:*)`): under the three that line is allowed,
  and the same line with another command in the group is asked.
- **Under an Edit path deny rule, a Bash write to a target Halo cannot place is refused (since 3.6.0.46).** With any
  such rule, `Edit(.env)` for one, `echo x > $LOG`, `echo x >> logs/$(date +%F).log`, ``cat x.txt > `mktemp` `` and a
  loop's `cp "$f" "$f.bak"` are refused in every mode, `auto` and `bypassPermissions` too: the target may be any
  path. Write the path out (`echo x > logs/today.log`) to have it read. A `$` inside single quotes is read the same
  way, though bash takes it as text: `echo x > '$HOME'/notes.txt` is refused too. Under an Edit path ask rule, a
  workflow run's command consent lets no such Bash command run
  ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)): that refusal is tested on
  stand-ins only, in the engine's own check of a command's writes, and no real run has shown it. Since 3.6.0.48 the
  same holds for a PowerShell write to a target Halo cannot place (`Set-Content $f x`, `Remove-Item $tmp`,
  `Set-Content (Join-Path $d .env) x`, `Set-Content @p`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and
  `$PWD`): an Edit deny rule refuses it in every mode, `auto` and `bypassPermissions` too, and an Edit ask rule asks
  about it (refused in `dontAsk` and `plan`, allowed in `bypassPermissions`); consent does not lift that ask, which is
  tested on stand-ins only too. Up to 3.6.0.47 an Edit path rule did nothing there. The second word of `Set-Content`
  and `Add-Content` is their value, not a path: `Set-Content out.txt $x` and `Set-Content out.txt (Get-Date)` are
  decided as before. A value given after a colon to a switch (`-Confirm:$false`, `-Force:$true`, `-Force:$x`), and
  `$true` or `$false` given after a colon to any parameter, is no target: `Remove-Item -Recurse -Force build
  -Confirm:$false` is decided as `Remove-Item -Recurse -Force build`. Written apart (`Remove-Item x.tmp -Confirm
  $false`), the `$false` is read as a target Halo cannot place, and so is another parameter's `$` word (`-ErrorAction
  $ea`, `-ErrorAction:$ea`, `-OutVariable:$o`): under `Edit(.env)` as a deny rule `Remove-Item x.tmp -Confirm $false`
  and `Remove-Item x.tmp -ErrorAction:$ea` are refused in every mode, where 3.6.0.47 allowed them in `auto`. Give a
  switch its value after a colon (`-Confirm:$false`) and write another value out (`-ErrorAction SilentlyContinue`) to
  have it decided as before.
- **An Edit rule for the files below a folder holds when the folder is removed or moved (since 3.6.0.48), but not when
  another program removes it.** In Bash Halo walks the folder that a recursive `rm` (`-r`, `-R`, `--recursive`, also
  shortened as GNU `rm` takes it: `--recu`) removes, that `mv` moves or that `rsync` with an option that starts with
  `--del` may empty, and holds each file and folder below it against your Edit rules (and, for a folder `mv` moves,
  your Read rules): under a deny rule `Edit(build/**)`, `rm -rf build` and `mv build old` are refused in every mode,
  where 3.6.0.47 asked in `default` and allowed in `acceptEdits` and `auto`, and so is `rm -rf .`; under `Edit(.env)`,
  so is `rm -rf node_modules` when a `.env` lies below it, and with none there it is decided as before. A link or a
  junction is not walked (removing it removes only the link) unless its word ends in `/` (`rm -rf link/`, which
  empties the folder it leads to): that folder is then walked. A link below the folder is held only when both its own
  name and the file it points to meet the rule. Past 100000 entries the folder is held against every Edit rule that
  may name a file below it. In PowerShell, under the same deny rule, `Remove-Item -Recurse build`, `Move-Item build
  old`, `Rename-Item build b2` and `[IO.Directory]::Delete('build', $true)` are refused in every mode, where 3.6.0.47
  asked in `default` and `acceptEdits` and allowed in `auto`. Not held: a removal by a program the command starts
  (`find -delete`, `git clean`, `git rm -r`, `python -c`), the files `cp -r` or `mv` puts below its destination (`cp
  -r src dst` with a `src/.env` under `Edit(.env)`), and `rmdir`, which removes only an empty folder.
- **An Edit ask rule asks about the shell writes Halo reads (since 3.6.0.48), not about a write by another program.**
  Under `Edit(.env)` as an ask rule, the Edit and Write tools and, since 3.6.0.48, `echo x > .env`, `cp notes.txt
  .env`, `tee .env` and `sed -i s/a/b/ .env` in Bash are asked about in `default`, `acceptEdits`, `plan` and `auto`,
  before an allow rule such as `Bash(echo:*)` too, refused in `dontAsk` and allowed in `bypassPermissions`; where
  nobody can answer (`-p`, a workflow run) they are refused, and a workflow run's command consent does not lift the
  ask. `Set-Content .env x` in PowerShell is asked about in `default`, `acceptEdits` and `auto`, under an allow rule
  `PowerShell(Set-Content:*)` too, refused in `dontAsk` and in `plan` (plan mode's refusal of a PowerShell write comes
  first) and allowed in `bypassPermissions`. 3.6.0.47 decided those lines as with no rule: allowed in `auto`, and
  `echo x > .env` in `default`, `acceptEdits` and `dontAsk` by an allow rule `Bash(echo:*)`. The Bash writes Halo
  reads are a redirect (`>`, `>>`, `&>`, `&>>`, `>|`, `>& file`), `sed -i` and the operands of the writers
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md) lists; under any Edit ask path rule a Bash write to a
  target Halo cannot place (`echo x > $LOG`, or a relative target after a `cd` Halo cannot follow) is asked about too.
  Not read: another in-place editor (`perl -i`, `awk -i inplace`) and a write made by a program the command starts
  (`python -c "..."`); they get the mode's answer (allowed in `auto`) and run under consent.
- **Under PowerShell allow rules, a line of two or more commands needs a rule for each of them, and some statements no
  cmdlet rule covers (since 3.6.0.46).** Under `PowerShell(Get-ChildItem:*)` alone,
  `Get-ChildItem -Recurse | Select-String "TODO"` and `Get-ChildItem (Join-Path $PWD 'src')` are asked in `default`
  and refused in `dontAsk`; 3.6.0.45 allowed them. A method call, an assignment, a redirection or a .NET call written
  as a statement of its own is asked whatever cmdlet rules you have: `ForEach-Object { $_.Name.ToUpper() }`,
  `ForEach-Object { $total += $_.Length }`, `ForEach-Object { [math]::Round($_.Length / 1kb) }` and
  `Where-Object { $_.LastWriteTime -gt (Get-Date).AddDays(-7) }` after a `Get-ChildItem |`. An exact rule for the
  whole line allows such a line. A method call in a command's arguments is asked in the same way
  (`Write-Output $x.Delete()`, `git commit -m $msg.Trim()`), and so is a variable, a string or a group followed by a
  member's name and `(` in the middle of a word (`Write-Output --opt=$x.M(1)`), which PowerShell reads as text. A rule
  with a `*` of its own (a pattern) is held against each command of the line too:
  `PowerShell(Get-ChildItem * | Measure-Object)` no longer allows `Get-ChildItem a.txt | Measure-Object`, which
  3.6.0.45 allowed. As before, `PowerShell(Get-ChildItem:*)` does not match a line whose first command name is
  followed straight by `;` (`Get-ChildItem;Remove-Item x`).
- **A PowerShell line Halo cannot read for the allow check is asked, whatever cmdlet rules you have (since
  3.6.0.46).** For example a line with an unclosed quote, comment, group or block, and one nested deeper than 16;
  the line `git --% status ; Remove-Item x`, which PowerShell reads as one `git` command with the rest as its text;
  and, in a line of more than one command, a backtick or a quote inside a command word, and a call through `&` or
  `.` on a variable or through `&` on a string. 3.6.0.45 allowed each of these under the same rules. An exact rule
  that names the whole line and a bare `PowerShell` rule allow such a line, as before. Halo's reading of a
  PowerShell line was checked against the parser of Windows PowerShell 5.1; PowerShell 7 was not tried.
- **The ask card cannot save a rule for every line.** Its answer is cut at `, ` into one rule each. For a PowerShell
  line that only an exact rule covers and that holds a `, ` or a line break, the card shows cmdlet rules, and the
  line is asked again the next time (`Get-ChildItem | Select-Object Name, @{Name='KB'; Expression={...}}` with a
  `[math]::Round(...)` in the braces); an exact rule you write into the settings file yourself allows it. Where
  such a line has a method call in a command's arguments
  (`Get-ChildItem | ForEach-Object { Write-Output $_.Name.Split(', ') }`), the card shows only the rule for the
  line's first command.
- **A PowerShell line Halo cannot read as PowerShell does is held against deny, ask, Read and Edit rules in rougher
  pieces (since 3.6.0.46).** That is, for example, a line with an unclosed quote, bracket, block or comment, or with
  nesting deeper than 16. The pieces are the text after each `)` and `}` that closes at the top level (the first 256
  of them, each cut at its line's end and at 1,024 characters) and each line of the command. A cmdlet's name at the
  start of such a piece is refused or asked about even where PowerShell would not run it: `git commit -m @'`, a line
  `Remove-Item is fixed`, then `'@ ; Write-Output 'oops` is refused under a deny rule `PowerShell(Remove-Item:*)`,
  where 3.6.0.45 allowed it in `auto`; PowerShell itself does not parse that line. Since 3.6.0.48 such a line that
  passes those limits meets the first of your PowerShell deny or ask rules, your first Read rule and your first Edit
  rule, whatever it names: a deny rule refuses it, an ask rule asks (refused in `dontAsk`; in `plan` an Edit ask rule
  leaves it to plan mode's refusal). Up to 3.6.0.47 the line was read without the pieces past the limits.
- **A permission decision on a very large PowerShell line takes longer than in 3.6.0.45.** Measured on one Windows PC
  with three deny rules in `auto`: a 400-line script of 37,000 characters took 0.4 s to decide in 3.6.0.45 and 0.75 s
  in 3.6.0.46; a made-up line of 200 groups nested 20 deep (8,400 characters) took 13 s and 23 s. An everyday line (23
  lines of up to 111 characters were timed) took about 0.7 ms in 3.6.0.45 and takes about 1.4 ms.
- **Halo hides the secret values of a list of its own files in a tool's text output, by their exact text.** The files:
  the Studio info file, the provider key file, MCP OAuth tokens, the host steward's key, since 3.6.0.47 the
  live-session list (`run/sessions.json` in Halo's folder; on Windows it holds each live session's control token) and,
  since 3.6.0.48, in Halo's folder the host's pair records (`host/peers.json`) and TLS key (`host/key.pem`),
  `fleet/hub/members.json` and `fleet/hub/key.pem`, a peer's pair keys (`fleet/keys/*.key`), `halo proxy`'s server
  token (`token`), each `launch-*.json`, the local model servers' key files (`local/servers/*.key`) and the pool's key
  (`pool/api-key`), each where it exists. A value of 8 characters or more reads `[hidden]` where the output holds it
  as it stands: since 3.6.0.48 in the text output of every tool that Halo's tool registry runs (an MCP server's tool
  and WebFetch among them; tested on stand-ins), and in each text block of an output made of blocks; up to 3.6.0.47 in
  that of Read, Grep, Bash, BashOutput and PowerShell only. A command that prints a value in another form (encoded, or
  cut in pieces) shows it. A block that is not text (an image, a resource) is not searched, and neither is text that
  is not such a tool's output: a hook's output; a file named with `@` in a prompt or given with `--file`, which Halo
  reads itself; and in a session the Agent tool's result (the helper's answer), plan mode's answers and, in an
  interactive session, the Builder's and AskUserQuestion's answers, which the session's loop makes itself (the output
  of the helper's own tools is searched, and since 3.6.0.48 so are the error line Halo's tool registry writes when a
  tool raises and the output of a helper contract's check command). A file that is not on the list is shown as it
  stands: the signal pack's data folder, for one, and every file that is not Halo's, such as an MCP server's key in
  `~/.claude.json` or a settings file's `env` block. What Halo takes for a secret value: in a file it can read as
  JSON, each string under a name that holds `token`, `salt`, `secret`, `key`, `password`, `auth` or `cred`, at any
  depth below that name; in a file that is not JSON, each quoted value right under such a quoted name (since
  3.6.0.48), and then the values of its `NAME=value` lines under such a name (the provider key file; in a hand-out's
  worker, the value of every `NAME=value` line); in a file that holds a key in PEM form (`-----BEGIN`), since 3.6.0.48
  also each base64 line of 8 characters or more, whatever its padding, so that a whole line of the key printed is
  hidden (a piece of a line is not), and the file's whole text; in a file with neither, the last word of a one-line
  file that does not begin with `{` or `[` (since 3.6.0.48) and its whole text. Since 3.6.0.48 a byte-order mark
  before a file is skipped, and a file that is JSON after it is read as JSON. A file that cannot be read as JSON (a
  comma too many, or nesting too deep: at about 1,000 levels on Python 3.11 on Windows and about 10,000 on Python 3.12
  on Linux, where it was measured) gives no value by itself that stands under a name that is not key-like, even where
  the name above it is, nor a quoted value of more than 4,096 characters or with a line break in it. A live-session
  list like that is one of the files while its text holds the word `"token"`. Up to 3.6.0.46 the live-session list was
  not one of the files: in three real runs on record, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46 (`rc3643/SD`,
  `rc3645/SB_attempt2`, `rc3646/SD`: each from Studio, without consent, on Windows, driven by a script), an agent
  printed it with `cat` and its session's control token came back as it stands; in each of the three runs two values
  of the Studio info file, which the same agent printed, came back hidden.
- **The mask on an MCP error text goes by shape and by the values Halo knows.** Before Halo keeps or shows an MCP
  connect, transport or `tools/list` error, it puts `***` for each value of 8 characters or more that Halo itself put
  into that server's config (its header values and the last word of each, its env values whose names read as a
  credential or that look random, its url's userinfo, query and fragment values), cuts every `scheme://` address in
  the text, of any scheme, to scheme://host:port/path (no userinfo, query string or fragment; an IPv6 host in its
  square brackets; a path segment that looks random, by the rule [COMMANDS-mcp.md](COMMANDS-mcp.md) gives, as
  `<redacted>`; an address it cannot read as `scheme://<url>`), and masks credential-shaped text and bare keys of the
  shapes Halo's redaction knows. That text is what `/mcp`, `halo mcp list`, `get`, `test` and `fix` show of a server,
  what Halo writes into that server's log, a bug report's line for the server, and what the lines of `halo doctor
  --mcp deep` show, which also go to the model that proposes a fix ([TROUBLESHOOTING.md](TROUBLESHOOTING.md)); `/mcp`,
  `halo mcp list`, `get` and `fix` also mask there the values (8 characters or more) of secret-named variables. Up to
  3.6.0.47 only `http`, `https`, `ws` and `wss` addresses were cut, a quote or a bracket ended an address, two
  addresses with only a comma between them were read as one, and the `tools/list` error of `halo mcp test` and of a
  server that connects was kept as it came, and so were the error texts of an MCP tool's call, of listing and reading
  an MCP server's resources, of loading an MCP prompt, of an `@`-mention of an MCP resource and of `halo mcp login`'s
  authorization, token exchange and token refresh; since 3.6.0.48 each of these is scrubbed as an MCP error text,
  those of a tool, a resource, a prompt and an `@`-mention with that server's known values too, those of `halo mcp
  login` by shape only. Still open: a secret Halo never held, in a shape the mask does not know (a bare key a server
  makes up), is shown as it stands, and so is a key in a path segment that does not look random; a header a
  `headersHelper` makes and a stored OAuth token are not among the values Halo knows, so they are masked by shape
  only; when a quote or an opening bracket stands right before an address, what follows the last matching quote or
  bracket of its run is kept, not cut as part of the address, and is masked as the rest of the text is, an address in
  it cut too (`(https://example.com/a)b?c=1` keeps `b?c=1`); a value that raw
  white space cut in two keeps the part after the white space; an address written another way (`https:\/\/` in JSON,
  percent-encoded, or `//user:pw@host` with no scheme) is not cut; since 3.6.0.48 a scheme is read as at most 32
  characters, so in a longer run of letters glued to `https://` the head of the run stays as text and the address from
  its last 32 characters before `://` on is cut. A value Halo put into the server's headers or url query reads `***`
  secret or not: `MCP-Protocol-Version: 2025-06-18` gives `unsupported protocol version ***`, and the value stands in
  the server's entry as written. What a stdio server itself writes to its error output is kept in that server's log
  (`~/.halo/mcp/<server>.log`) as the server wrote it, whatever its shape; since 3.6.0.48 Halo creates that file
  readable by you only on Linux and macOS and brings an older one to that mode when it opens it; a `.log.1` copy of a
  log written before keeps the old log's mode until a later rotation replaces it. `L` in `/mcp`, and the deep dive in
  its lines and the up to five last lines of the log it shows, scrub it the same way, with the values of the server's
  config as its file writes them: a value Halo filled in from a `${VAR}` is masked there by shape only. The cut, the
  known values, the log's tail, the deep dive's line and the value cut in two by white space are tested on stand-ins,
  error texts the tests write (`tests/test_security_round8c1.py`, `tests/test_security_round8c2.py`,
  `tests/test_security_round8c4.py`, `tests/test_security_round8c_break.py`, `tests/test_mcp_doctor_deep.py`); `L`
  itself is not driven by a test, and no real error text of an SDK or of httpx, none with a credential in it, is on
  record.
- **Halo reads only the paths that a Bash command that only reads names in its own text.** Since 3.6.0.48 such a
  command that reads outside the working folders is asked about in `default`, `acceptEdits` and `plan` (`plan`
  refuses, as before, one fed by `xargs`, wrapped in another command or inside `$( )`) and refused in `dontAsk`
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#reads-outside-the-working-folders-36048)). A program that opens files
  by itself (`python -c`, `node -e`, a script, a build tool) is not read for paths: it gets the mode's answer for any
  other command, and where that is an allow it reads anywhere. Nor are the files git opens on its own, such as your
  global git config, nor a `git diff` word that holds a `$` without `--no-index` (`git diff $X a.txt`). A command one
  of your own Bash allow rules names reads anywhere (`Bash(cat:*)` allows `cat /etc/x`). Halo places the path a
  command names, following its links, not what a reader that walks folders (`grep -r`, `find`, `du`) finds below it: a
  link below such a folder that leads out of the working folders, and a hard link, are read as inside. So a walker of
  the read-only list that follows links (`grep -R`, `find -L`, `ls -RL`, `du -L`) started in the working folders reads
  outside through such a link without a question; a Read deny rule on the outside folder still refuses `grep -R` where
  the link is one to a file or a Windows junction, or where the command names the link, not a `grep -R` that walks
  into a symbolic link to a folder, nor `find -L`, `ls -RL` or `du -L`, which list the names there (`du` the sizes
  too). `rg -L` and
  `tree -l` are not on that list: they get the mode's answer for any other command, and where that allows them
  (`auto`, `bypassPermissions`, an allow rule of yours outside `plan`) they read outside the same way. A glob is rated
  by the files it matches when Halo decides, up to 200: with more, by the first 200 and its literal folder. What
  `xargs` hands to a reader after a listing of the working folders (`find . | xargs cat`) is taken to be the paths the
  listing printed, but `xargs` splits a name at white space, so in a folder whose file or folder names hold spaces
  such a line can read a path the listing did not print. `realpath` and `readlink` count as reads, `df` does not. A
  command of an agent that holds a workflow run's command consent can read any file on the machine that your account
  can read: consent lifts the ask for a read outside as it lifts any other ask a mode makes for a command. Rules,
  modes and consent are not a sandbox.
- **On Windows a kept start's environment, provider keys included, stands in a file of the temp folder for the seconds
  the start takes.** That is `%TEMP%\halo-kept-*\spec.json` ([SECURITY.md](../SECURITY.md) says when, under "Where
  keys live and who can read them"). Halo sets no permissions of its own on it: its folder is made by Python's
  `tempfile.mkdtemp`. Tried by hand on one Windows PC, Python 3.10.20, 3.12.13 and 3.13.13 gave such a folder
  permissions for its owner, SYSTEM and administrators only, and Python 3.11.7 gave it the permissions it inherits
  from the folder it is made in: with such a Python and a temp folder other accounts can read, they can read the file
  while it is there. A folder that a Halo ended hard during the start left behind stays until a later kept start
  begins when it is more than ten minutes old. What you can do: keep the temp folder Python uses (the first of
  `TMPDIR`, `TEMP` and `TMP` that is set) in your own profile, which is Windows' default, and not on a folder other
  accounts can read.
- **In PowerShell, a folder taken away is held with its files only where Halo reads the folder in the command
  (since 3.6.0.48).** Under `Edit(build/**)` as a deny rule, `Get-Item build | Remove-Item -Recurse` (the folder
  comes through the pipeline) and a program the command starts (`python -c "import shutil; shutil.rmtree('build')"`)
  are decided as with no rule: asked in `default`, allowed in `auto`. `Copy-Item -Recurse src build` into a folder
  `build` is held by the name `build/src`, not by each file it writes: under `Edit(build/src/a.py)` it is decided as
  with no rule. A folder of more than 20,000 files and folders is not walked to its end: it meets every Edit rule
  that may name something below it, so under `Edit(.env)` as a deny rule `Remove-Item -Recurse` of such a folder is
  refused with or without a `.env` in it.
- **From PowerShell, Read rules and an Edit rule on a writer's operand are not held against another shell's text,
  nor against a text nested deeper than three shells.** Under `Read(.env)` as a deny rule, `bash -c 'cat .env'`,
  `wsl cat .env` and `cmd /c cmd /c cmd /c cmd /c type .env` are decided as with no rule: asked in `default`, allowed
  in `auto` (`cmd /c cmd /c cmd /c type .env` is refused). Under `Edit(.env)` as a deny rule, `bash -c 'rm .env'` and
  `wsl cp notes.txt .env` are decided as with no rule too; a redirect in such a text (`bash -c 'echo x > .env'`) is
  refused, as in 3.6.0.47. A rule on a program's name is held against another shell's text since 3.6.0.48, and a line
  with a fourth `cmd /c`, `powershell -Command` or `Start-Process` text nested inside three others meets the first of
  your PowerShell deny or ask rules, whatever program it names; a fourth text that is another shell's, such as `bash
  -c`, is not held so (under `PowerShell(New-Item:*)`, `cmd /c cmd /c cmd /c bash -c dir` gets the mode's answer)
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name)).
- **The note on where a link leads is worked out from the path's words.** Since 3.6.0.48, when `default`, `plan` or
  `acceptEdits` asks about a Read, Glob or Grep outside the working folders through a link or a junction, the
  question's reason ends with `; <path> leads to <real place>`. Halo first takes the path's `.` and `..` parts away by
  their words, not as the system reads them, and then follows the links that are left. So a path that climbs back out
  of a link (`jdir/..`, where `jdir` links out) gets no note, though on Linux and macOS the system reads a folder
  outside there; the question itself is decided on the folder the system reads. A refusal in print mode and a question
  from an ask rule of yours carry no note (read in the code). The `jdir/..` case was tried on Linux and on Windows, in
  an engine made for the try; not run on macOS.
- **On Windows a Bash path written in Git Bash's own folders is not placed for the read-outside check.** Since
  3.6.0.48 `cat /tmp/proj/app.py` and `cd /tmp/proj && cat app.py` are asked about in `default`, `acceptEdits` and
  `plan` and refused in `dontAsk` and where nobody can answer, also when that folder is a working folder; the same
  holds for `/usr/...` and `/etc/...`. Name the file by its Windows path (`C:/.../AppData/Local/Temp/proj/app.py`, or
  the same with `/c/` for `C:/`) or by a relative name from the working folder: those are placed, and a read in the
  working folders is allowed. Your Read and Edit rules do meet the `/tmp/x` spelling (as `x` in the temp folder of
  Halo's own environment). A workflow run's command consent lifts the ask for the agents it names.
- **PowerShell cmdlets outside Halo's list of writers are not held against your Edit rules.** Under `Edit(.env)` as a
  deny rule, `Set-ItemProperty .env -Name IsReadOnly -Value $true`, `Expand-Archive a.zip -DestinationPath .env`,
  `Compress-Archive x.txt .env`, `Invoke-WebRequest https://example.com -OutFile .env` and `sc .env x` (`sc` is
  Windows PowerShell 5.1's short name for `Set-Content`) are decided as with no rule: asked in `default`, allowed in
  `auto`, as in 3.6.0.47. The writers Halo reads are listed on
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md). Write the cmdlet Halo reads (`Set-Content`, `Copy-Item`,
  `Out-File`) or add a deny rule on the cmdlet's name (`PowerShell(Invoke-WebRequest:*)`).
- **In a session at `plan`, Studio's Run it form offers no consent, and a run without consent says nothing of it
  before its first step.** Since 3.6.0.48 plan asks about a Bash command that only reads outside the working folders,
  and a workflow run's command consent answers that ask. The form offers a tick only for an agent whose own setting
  asks in `default` or `acceptEdits`, so in a session at `plan` it offers none: there consent is given with `halo
  workflows run --allow-commands` or with the session's own `--workflow-allow-commands`
  ([COMMANDS-main.md](COMMANDS-main.md)); the route the form calls takes the consent its caller sends, whatever the
  session's mode. A run without consent prints no line about consent before its first step in such a session; each
  such read of its agents is refused, and the run's receipt lists it with "nobody could be asked".
- **More that 3.6.0.48 leaves as it is: reads outside the working folders.** The read-only list does not join a line
  continued with a backslash, so `cd src && \` with `cat a.py` on the next line is asked about in `default`, as in
  3.6.0.47. Halo lists a glob word with Python's glob, which does not match `.` or `..`, so `cat .[.]/x` is rated by
  the folder the shell is in and allowed; bash 5.2 and later, with `globskipdots` on as it is by default, do not match
  `..` either, but a bash before 5.2 does, and there such a line reads `../x` without a question (not run).
- **More that 3.6.0.48 leaves as it is: rules on a PowerShell command's name.** A call on an expression built from
  constants by `-join` or by a method (`& ("New","Item" -join "-") x`, `& ("New_Item".Replace("_","-")) x`) is not
  matched to a rule on the name it builds: while you have a PowerShell deny or ask rule it is asked about (refused in
  `dontAsk`, allowed in `bypassPermissions`), as `iex` is. An alias made in the line or before it (`Set-Alias zz
  New-Item; zz x`) is not read: Halo reads a fixed list of PowerShell's own aliases (`ni x` meets
  `PowerShell(New-Item:*)`), so under that rule as a deny rule `zz x` gets the mode's answer (allowed in `auto`).
  Halo's reading of these PowerShell lines was compared with the parser of Windows PowerShell 5.1 only; PowerShell 7
  and pwsh on Linux were not run.
- **More that 3.6.0.48 leaves as it is: git and gh.** A repository whose index Halo cannot read (an unknown index
  version, a cut index, a split index whose shared index is missing or is split itself) counts as one whose config
  names a program: a git or gh command that only reads is asked about there in `default` and `acceptEdits` and refused
  in `plan` and `dontAsk`. `gh ... --web=false` is read as `--web`, so it is asked about in `default` and
  `acceptEdits` and refused in `plan` and `dontAsk`. Which of gh's short flags take a value (so that a `w` after one
  of them in a cluster is not `-w`) is taken from gh's documented flags; gh was not run. The Git LFS extension tests
  that need real git-lfs skip where git-lfs is not installed; before 3.6.0.48's tag they were run with it on one
  Windows PC and, in GitHub's checks of the release branch, on GitHub's Linux, macOS and Windows machines.
- **More that 3.6.0.48 leaves as it is: MCP displays, exports, `ollama.hosts` names and the close trace.** The rule
  that shows a random-looking value as `<redacted>` in `halo mcp list`, `get`, `fix`, `/mcp`, `halo mcp add`'s
  confirmation line and `halo media`'s status ([COMMANDS-mcp.md](COMMANDS-mcp.md) gives it) also hides some ordinary
  values: a UUID, a commit id, a name of 20 characters or more made of letters, digits and `_ . + = ~ -` with both
  letter cases and a digit (`--name=Project_Alpha-Release-2`), and the arg after a secret-named switch that takes no
  value (`--auth --port 8080` reads `--auth <redacted> 8080`); a name of lower case words, digits and `- _ .` with
  none of those runs prints (`claude-3-5-sonnet-20241022`, `server-postgres-v2.1.0`). `halo session export --md FILE`
  and the TUI's `/export` write their file with your umask's mode on Linux and macOS (0644 with umask 022); `halo
  export -o` makes a file it creates 0600 there but keeps the mode of a file that already exists; on Windows Halo sets
  no permissions on these files, so they have their folder's. An `ollama.hosts` variable that 3.6.0.47 or earlier
  named after an entry's address keeps its name, a password in that address included: Halo renames none (rename it
  yourself, in the env file and in `api_key_env`); two entries with no `name` at one address share one variable, and
  it holds the key moved last. With the close trace on (`HALO_CLOSE_TRACE`), a refused start given as one command
  string is written whole, its arguments included, on a line cut at 200 characters; one given as an argument list is
  named by its first item only. In one of Halo's listed secret files that cannot be read as JSON, a value under a name
  in single quotes (`'token': '...'`) is not found by itself: the file's whole text is the one value Halo takes from
  it. None of these was run for real; not run on macOS.
- **More that 3.6.0.48 leaves as it is: unpacking a zip, folder trust in three commands, temp names and uv.** A
  llama.cpp `.zip` is unpacked into a new folder beside `~/.halo/runtimes/<tag>/` and moved in, and a folder whose
  place there is a link or a junction fails the unpack; whether `runtimes/<tag>` itself, or `runtimes`, is a link is
  not checked, so the files go where such a link leads, and what was moved before a failing folder stays.
  `resolve_settings` and `mcp.manager.resolve_server_configs` read a folder as trusted when a caller does not name
  `trusted=`; a test checks each `resolve_settings` call in Halo's package for it, not a caller outside the package
  and not `resolve_server_configs`. `halo bugreport`, `halo doctor`'s MCP servers line and `halo mcp login` call
  `resolve_server_configs` without `trusted=`; in a folder you have not trusted this changes nothing they show or do,
  since the first two pass it no settings and the login does not look at whether a server is approved (read in the
  code, not run). `~/.claude.json` and a project's `.mcp.json` are written through a temp name beside them that Halo
  first removes and then creates anew; another program of your account that makes that name between the two steps
  makes the write fail. When uv is missing, the installers run uv's own install script as they fetch it, at the
  version they name (`curl ... | sh` in `scripts/install-halo.sh`, `irm ... | iex` in `scripts/install-halo.ps1`),
  with no checksum of that script.
- **A Read rule is not held against a command that lists a folder.** Your Read deny and ask rules that name a path are
  held against the files of the commands Halo reads as file readers (the item above on the commands Halo knows), not
  against what `ls`, `find`, `du`, `git`, `realpath` or `readlink` name, so under a deny rule `Read(~/.ssh/**)` `cat
  ~/.ssh/id_rsa` is refused in every mode while in Bash `ls ~/.ssh`, `find ~/.ssh` and `du -a ~/.ssh` get only the row
  of a read outside the working folders (asked in `default`, `acceptEdits` and `plan`, where a workflow run's command
  consent lifts the ask, refused in `dontAsk`, allowed in `auto` and `bypassPermissions`), and under
  `Read(./secret/**)` in the working folders `ls secret` is allowed in every mode: keep such a folder outside the
  working folders, where a listing of it is asked about in `default`, `acceptEdits` and `plan` when no consent covers
  it and refused in `dontAsk`. In the PowerShell tool `Get-ChildItem ~/.ssh` gets, under that rule, the mode's answer
  for any other command (asked in `default` and `acceptEdits`, refused in `plan` and `dontAsk`, allowed in `auto` and
  `bypassPermissions`). A rule for the whole Read tool (a bare `Read`, or a tool-name pattern such as `Re*`) is held
  against no command's files: under a deny rule `Read`, `cat x.txt` in the working folders is allowed in every mode.

## The ready-made hooks (`turn.format_after_edit`, `turn.tests_before_stop`)

- **A command is one program with its arguments**: no pipes, no `&&`, no redirection, no shell built-in (`cd`).
  On Windows a path with spaces is quoted with double quotes (`"C:/Program Files/x/fmt.exe" --write`); single
  quotes are not taken off there. Only commands of the shape `"<python>" "<script>" <args>` and a `.cmd` stand-in
  were run in the tests.
- **A bare program name (`npx`) is looked for in PATH's folders only**, never in the session's folder: a PATH folder
  that is empty, `.`, relative or the session's folder is skipped, so a repository's own `npx.cmd` is never run for
  yours. A program typed with a folder part is used as typed; a relative one is relative to the session's folder.
- **On Windows a `.cmd` or `.bat` program (`npx`, `npm`, `prettier`) runs through cmd.exe**, which Windows starts
  for it. Halo puts every argument in double quotes, so `&`, `|`, `<`, `>`, `^` and brackets in a file name or in
  your command are text. An argument holding `%`, `!`, `"` or a line break is not run: the format command says
  "not run (could not start: ...)" and the test command "not checked (could not start: ...)".
- **One folder**: `turn.ready_hooks_folder` holds one folder, not a list; a value that is not an absolute path
  matches no session, so both hooks stay off.
- **A model can change these commands, as it can change a hook in a settings file today.** Nothing but the
  permission mode, your own permission rules and hooks, and an enabled pack's policy stands between a model's own
  tools and `~/.halo/config.json`: where no rule, hook or pack's policy decides it, a Write or Edit of it, or
  `halo config set` through Bash, asks in default and acceptEdits, is refused in plan, and is allowed in auto and
  bypassPermissions. A hook entry in `~/.claude/settings.json` is decided the same way, and one in the project's
  `.claude/settings.json` is allowed in acceptEdits too. A changed command runs from the next session. What these
  rules decide, and what they do not:
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).
- **The command is yours; what it loads is the project's.** With one of the two on, files of the project that the
  command itself loads (a test run's `conftest.py` and test files, a formatter's own config file such as
  `prettier.config.js`) run when a model has edited them, with no Bash permission question.
- **The formatter takes no lock**: two helpers editing the same file while it runs can overwrite each other.
- **Not run in a real session for this release**: a real formatter and a real test suite were not run; Windows only
  (the Linux and macOS legs run in CI).
