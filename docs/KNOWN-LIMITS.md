# Known limits

Read this when you want to know, before you trust a result, what this release has not shown in a real run and where Halo stops short, with what to do instead.

Each limit says what happens and, where it helps, what to do instead. A sentence elsewhere in these docs that said
more than its evidence is kept, with what it says now, on [CORRECTIONS.md](CORRECTIONS.md).

A sentence of this page that names or counts real runs counts up to the release it names, and no further. The checks
made on 3.6.0.45's tag (2026-12-27) and on 3.6.0.46's tag (2026-12-30) are counted in a sentence only where it names
those tags or their records (`rc3645`, `rc3646`); a sentence that stops at an earlier release says nothing of what
those checks showed.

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
  3.6.0.40, and on the tags of 3.6.0.42, 3.6.0.43, 3.6.0.44, 3.6.0.45 and 3.6.0.46, and on Windows on 3.6.0.40,
  3.6.0.42's tag and 3.6.0.43's tag, twice there, each in a scratch home on an existing account, with Python and Git
  already on its PATH; on 3.6.0.44's tag the Windows line documented then was stopped by Microsoft Defender and
  installed nothing, and the line documented since 3.6.0.45, typed in such a scratch home, installed 3.6.0.44 before
  3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46 on its tag ("Installing and systems", below); never on macOS);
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
- of 3.6.0.45's changes: both on this release's tag. Up to the checks on 3.6.0.46's tag (2026-12-30), the Windows
  install line the pages give since 3.6.0.45 was typed three times on record, each in a scratch home on the PC the
  releases are checked on: before 3.6.0.45's tag, where it installed 3.6.0.44, on 3.6.0.45's tag
  (`rc3645/sitting_2026-12-27/W`) and on 3.6.0.46's tag (`rc3646/sitting_2026-12-30/W`), where it installed that
  tag's version ("Installing and systems", below); and the mark on each command that ran under a run's consent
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
  ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#a-powershell-commands-name)). Halo knows PowerShell's keywords from a
  fixed list: after the block of a keyword that a module adds (a DSC resource inside a `configuration`) it does not
  read a statement of its own, and whether PowerShell runs one there was not tried. It does not fire where the name is
  not in the command as Halo
  reads it: a variable or a command substitution that holds the program (`$PY -m unittest`, `& $p`), another name of it
  (`python3.11`, `pythonw`, a copy or a link), a script or a tool that starts it (`./run_tests.sh`, `pytest`, `uv run
  python`, `conda run python`, `make test`), from Bash another shell's string (`cmd /c python ...`, `powershell
  -Command "python ..."`), and from PowerShell `bash -c` or `wsl`. So a command that runs, with consent or in a mode
  that lets commands run, can still do what the refused command was for, by another route. A real run on 3.6.0.43's tag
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
  changes points (its refusal names the mode's ask, not the rule); a named agent beside an unnamed one that asks for a
  command: every command of the unnamed one refused while the named one's ran; a later run in the same home without
  consent, after one with it: every command refused. Each but the ask rule's case was seen on 3.6.0.33 and 3.6.0.34
  too, and that one on 3.6.0.35. All five were seen again on 3.6.0.42's tag (on Windows, on two cloud models: `rc3642`
  C, D, E, K and N), where a Bash command that only reads ran without consent, as it does in every mode (in C and N).
  And all five again on 3.6.0.43's tag (on Windows, on one cloud model), each refused call listed. In two of those runs
  a command that ran then did what the refused calls were for: under the deny rule on `python` the same tests ran by
  the program's full path (the limit above), and under the ask rule a `python -c` command wrote the line that the two
  refused shell writes aimed at (no path rule sees a path inside `python -c "..."`). All five
  were seen again on 3.6.0.44's tag (`rc3644` C, D, E, K and N, from a terminal: on Windows, on one cloud model), each
  refused call listed as blocking; there, in D the tests ran as `pytest` after the refused `python` commands, and in E
  the coder made its refused change with a `python` command that its consent let run, as the coder of `rc3644/SE` did
  after its one refused Edit (a run with consent for both agents, started through the route Studio's Run it calls). A
  call that an ask rule names, a path a Read or Edit rule denies (for a command, as far as Halo reads its own text),
  a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the agent does not
  have, an agent's Write, a helper and main are tested on stand-ins. Of these, a command sent to the background was
  also refused under consent in a real run of 3.6.0.42's code before its tag, with an agent's `needs` not yet passed on
  (`pre3642/B`: three times; the agent sent the same command again in the foreground, and it ran). An agent's Write was
  also refused under consent in a real run on 3.6.0.42's tag, beside its Edit (`rc3642/E`). Consent never lifts a read
  outside the agent's folder (Read, Glob, Grep) either: a Read and a Grep were refused under consent in `pre3642/B`, a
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
    `/.vol/<numbers>`, `/.nofollow/`, `/.resolve/<flags>/`). The rule reads the path's TEXT: a drive letter
    mapped to another machine, or a link on the disk that leads to one (or into `/net`), is looked at like any
    folder. A folder you do not trust is as risky to open in the file manager as to browse yourself (the file
    manager may draw previews and icons).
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
  every call, with no timeout of Halo's own, and a resolver that changes its answer between the check and the call
  is a limit ([GUEST.md](GUEST.md)).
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
  3.6.0.43, 3.6.0.44, 3.6.0.45 and 3.6.0.46; on 3.6.0.40's version commit, an install from git taken back to 3.6.0.39
  and forward again with
  `halo update --to`, and the same on the version commits of 3.6.0.41, 3.6.0.42 and 3.6.0.43 (each an install from git
  with uv, in a new home, taken back to the release before it and forward again); and the runs of 3.6.0.39's changes
  named above (the click with XFCE's Thunar, `--to` and the put-back with uv). The whole suite runs there in CI.
- **The documented one-line installer has been run from nothing on Linux and on Windows**: on Linux on the nine
  releases above, on Windows on 3.6.0.40, on 3.6.0.42's tag and twice on 3.6.0.43's tag, and three times more with the
  line the pages give since 3.6.0.45: of 3.6.0.44 before 3.6.0.45's tag, of 3.6.0.45 on its tag and of 3.6.0.46 on its
  tag (each in a scratch home on an existing account, with Python and Git already on its PATH); on 3.6.0.44's tag the
  Windows line documented then installed nothing (the next item); never on macOS, and not on this release.
- **On Windows, Microsoft Defender can stop the install line the pages gave up to 3.6.0.44**
  (`powershell -ExecutionPolicy ByPass -c "irm .../install-halo.ps1 | iex"`). On 2026-12-26, on 3.6.0.44's tag, it did
  on the PC the releases are checked on: Windows' own log names the threat `Trojan:Win32/Commando.B!ml` and, as its
  place, the line's own command line; the line printed PowerShell's `Unexpected attribute 'CmdletBinding'`, ended with
  exit code 1 and installed nothing. That log holds six detections of that threat that evening, each naming a command
  line of that shape: that install, and five lines started afterwards on that PC to look at it (three as documented,
  one with 3.6.0.43's address, one without `-ExecutionPolicy ByPass`). The same line had installed 3.6.0.43 there the
  day before, and the installer's file is the same since 3.6.0.41; why Defender stopped the line that day and not the
  day before is not known. Since 3.6.0.45 the pages give a line that saves the installer to a file and runs the file
  ([INSTALL.md](INSTALL.md#windows)). Typed on that PC in Windows PowerShell 5.1, it installed from nothing three
  times up to the checks on 3.6.0.46's tag: 3.6.0.44 before 3.6.0.45's tag, 3.6.0.45 on its tag and 3.6.0.46 on its
  tag (each in a scratch home on an existing account, with Python and Git already on its PATH). It is not run on
  another PC, with another antivirus or in PowerShell 7. When uv is missing, the installer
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
  first); a path ask rule matches at any depth (`Edit(src/**)` also matches `pkg/src/...`); a helper already running
  keeps the rules it started with. Studio's permission card has no such answer.
- **A relative path in a rule of your user settings is read against `~/.claude`** (the folder of
  `~/.claude/settings.json`, or the one `CLAUDE_CONFIG_DIR` names), not against the project: a deny `Read(.env)`
  there does not name a project's `.env`. Only a project's own settings files are read against the project folder
  (3.6.0.35). Read in the code; a relative, a rooted (`//...`) or a home (`~/...`) path rule in your user settings
  has not been run. What these rules decide, and what they do not:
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

## Security

What two security reviews found and 3.6.0.46 does not close, and what its fixes changed that you can run into. The
first ten lines are what a review of 3.6.0.45 (2026-12-28) found and this version does not fix: each was read in the
code, and none was run as an attack unless its line says so. The lines after them come from a second review, made of
the fixes, and from the work on the fixes: what a fix leaves open, and what it costs in ordinary use. What 3.6.0.46
does close is in [SECURITY.md](../SECURITY.md), "3.6.0.46: the security pass". The last two lines are 3.6.0.47's:
where Halo's hiding of the secrets of its own files in a tool's output stops, and what the mask on an MCP error text
lets through.

- **A Studio that ended without closing** (killed, crashed, or the computer restarted) leaves `~/.halo/studio.json`
  behind. The next `halo studio`, `halo studio --edit` or `halo studio --stop` then checks only that something
  answers on the port that file names, not that it is the Studio the file describes. If another program holds that
  port by then, Halo opens your browser on that program's page and hands it the old Studio's key, which no longer
  works. That page can read what earlier Studio pages saved in this browser for that address (prompts you sent
  among it), and it can look like Studio. After a crash or a restart, delete `~/.halo/studio.json` before you run
  `halo studio`, and type no key into a Studio page you did not expect.
- **Studio's page itself is served without its key** to any program on this computer, from any account: it names the
  newest live session's id and the running packs' sections. No request that reads or changes anything else passes
  without the key ([STUDIO-security.md](STUDIO-security.md#security-model)).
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
- **A model server Halo starts for this machine only has no key** (llama.cpp's server, MLX's and FreeToken's, started
  without `--lan`). Other programs and other accounts on this machine can send it prompts, and so can a web page in
  your browser where the browser lets pages reach this machine's own addresses; what such a page can read back
  depends on the server's build and was not checked. Stop the server when you are not using it (`halo local stop
  <id>`).
- **A model server on the network sends its key in the clear.** `halo local serve --runtime <engine> --lan` and the
  pool's controller speak plain HTTP: someone who can watch that network's traffic can read the key, the prompts
  and the replies, and with the key can use the server. A trusted network only.
- **Nothing compares an install from git with a checksum or a signature.** Halo's release tags are not signed. Before
  it installs a release tag, `halo update` checks that the release on GitHub has a `checksums.txt` file; for an
  install from git, which is what the installers make, that file is compared with nothing, and the installers do
  not check even that it is there. Someone who took over Halo's GitHub account could move a tag. To install a
  release you chose, give its tag (`--ref <tag>`, `-Ref <tag>` on Windows, `halo update --to <tag>`) and check that
  the commit the installer prints is the one you expect.
- **On Windows the install line runs the saved file even when its download failed.** When `irm` cannot fetch the
  installer (no network, a proxy), the part after `;` still runs an `install-halo.ps1` that is already in your temp
  folder, such as the one an earlier run saved. Delete `%TEMP%\install-halo.ps1` before you type the line again
  after a failure. Typed in Windows PowerShell 5.1 against an address where nothing answers: the file already there
  ran.
- **The tool that builds Halo's package is not pinned.** An install or an update from git fetches setuptools (68 or
  later, normally the newest) from PyPI to build Halo. `requirements.lock` pins Halo's other packages by version
  and does not name setuptools; an install uses it as a constraints file, so the hashes it holds are not compared.
- **A project's MCP server that is approved by name stays approved when its entry changes.** A name in
  `enabledMcpjsonServers`, or `enableAllProjectMcpServers` (in the folder's own entry in `~/.claude.json`, or in a
  settings file in a trusted folder), approves whatever command the `.mcp.json` entry of that name holds, also after
  a `git pull` changed it. Halo's own approval (`/mcp`) is for one exact entry and asks again after an edit: take
  the name off the list and approve the server in Halo to be asked after every change.
- **Halo decides a Bash command in the session's folder and the `cd`s of that same command, not in a folder an
  earlier Bash call moved to.** The Bash tool keeps its folder from one call to the next. After an allowed `cd ~`, a
  later `cat .ssh/id_rsa` is read as a file of the project, so a Read rule on `~/.ssh` does not refuse it; after an
  allowed `cd` into another repository, a `git status` is judged by the config of the session folder's repository,
  not of the one git runs in. A plain `cd` is allowed in every mode; an ask rule `Bash(cd:*)` asks about each.
- **A `cd` inside a `#` comment after a `;` still moves the folder Halo reads the next commands in.** Halo cuts a
  line at a `;` inside a comment, so `cd ~; ls # ; cd <project>` with `cat .ssh/id_rsa` on the next line is read as a
  `cat` in the project, while bash runs it in your home: a Read rule on `~/.ssh` does not refuse it.
- **On Windows Halo does not know where Git Bash's own folders are.** Git Bash's `/` is Git's install folder and its
  `/tmp` is your temp folder. Halo reads a path written from them (`/tmp/x`, `/usr/x`, `/etc/x`) as that folder of
  the current drive (`C:/tmp/x`), so a Read or Edit rule on the real folder does not see it. Since 3.6.0.46 a `cd`
  to one of them leaves the folder unknown ([ARCHITECTURE-shell.md](ARCHITECTURE-shell.md#paths-in-a-bash-command)),
  but a `cd` whose `..` climb goes on with `c/` (`cd ../../c/Users` from a folder right in your temp folder) is read
  from the drive, so the relative words after it are read in another folder than the one Git Bash is in.
- **Halo does not read a file that a repository's git config includes** (`include.path`, `includeIf.<...>.path`). Such
  a repository counts as one whose config names a program, even when the included file names none: every git command
  in it is asked about in default and acceptEdits and refused in plan and dontAsk. An allow rule of yours
  (`Bash(git status:*)`) allows it again, except in plan.
- **A `gh` command is decided without the repository's git config.** `gh pr status` and `gh pr view` count as
  commands that only read in a repository whose own config names a program or whose hooks folder holds
  `post-index-change`, where `git status` does not. Whether gh runs git there, and whether that git starts the
  program, was not checked.
- **A Read rule is held against the files of the readers Halo knows, not of every program.** A file given to `source`
  or `.`, to `curl -d @<file>`, `curl -T` or `wget --post-file=`, or to `scp`, `rsync` or `zip` is not checked
  against your Read rules: under `Read(.env)`, `source .env` is asked in `default` and allowed in `auto`, as in
  3.6.0.45.
- **A bash glob option set earlier in the same command is not read.** After `shopt -s dotglob` Halo lists a glob's
  files as if the option were off: under `Read(.hid/**)`, with a `k.txt` in `.hid` and in a visible folder,
  `shopt -s dotglob; cat */k.txt` is asked in `default` (for the `shopt`) and allowed in `auto`. The same for what a
  command writes or removes: under `Edit(.env)`, with a `.env` in `build`, `shopt -s dotglob; rm build/*` is asked in
  `default` and allowed in `auto`, though `build/*` then names `build/.env`. Checked for `dotglob` only.
- **On Windows Halo does not read a `file:` address with a host other than `localhost` as a path.** It cannot place
  `file://server/share/x` or `file://127.0.0.1/c$/x`, nor an address with `%2F` or `%5C` in its path or with more
  slashes than `file:///`: any Read deny rule refuses such an address, whatever its path, a Read ask rule asks
  about it (`auto` included), and with neither it is decided as a Read outside the working folders.
  `file://localhost/c$/x` is read as a folder `c$` of the current drive, so no Read rule for the share's files sees
  it. Whether Windows or a browser opens these as the share was not checked.
- **A Browser read or screenshot is decided on the address Halo noted at the end of an earlier Browser call.** A
  page that has moved itself to a `file:` address since then, or that shows one in a frame, is not decided as a
  Read of that file. Read in the code; no browser was started for it.
- **Halo's own git downloads nothing in a partial clone** (3.6.0.46; a clone made with `--filter=blob:none`): a
  file whose content is not on this computer yet is not fetched for it. `/review` of a target that needs one ends
  with `git diff failed:` and git's reason, and an outcome counts no added or removed lines. When the last commit
  has such files (a clone made with `--no-checkout` too), `-w` and a sub-agent's `isolation: worktree` get no
  worktree and run in the folder itself, and Try it, in a folder you have not trusted, runs in an empty
  throwaway folder whose words say the project is not a git repo. Run `git checkout` or the same `git diff`
  yourself once (your git downloads the files), then try again.
- **In a folder you have not trusted, Halo's own git skips the folder's filters** (3.6.0.46: the ones its own git
  config names; Git LFS from your own git config still runs). An outcome then counts a filtered file's lines as they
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
- **With an older git, less of this applies.** Before git 2.31, the filters a folder's own config names are not
  emptied for Halo's own git (git does not read the setting Halo passes them in). Before git 2.26, Halo cannot tell a
  hooks folder your global config chose from the folder's, so in a folder you have not trusted Halo's own worktree
  calls run no hooks at all. Before git 2.44, a partial clone's missing file can still be fetched when the folder's
  config allows a transport of its own (`protocol.<name>.allow`) and a `git-remote-<name>` program is installed.
  `git --version` says which git you have.
- **The coach pack's `git remote get-url origin` runs as plain git** in the project folder, without your asking,
  when it records which project a run belongs to. In a folder whose config names an fsmonitor program, a filter
  and a diff converter, and whose `.git/hooks` holds a `post-checkout` hook, it started none of them.
- **Orchestra and `halo audit` run plain git** in the project folder, on your own command: their git obeys the
  folder's own git config in every folder, as a git command you typed does. In a folder you have not trusted,
  Orchestra's `git worktree add` runs the folder's filters and `post-checkout` hook.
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
- **A plugin's or a pack's hook with `"shell": "powershell"` gets `${CLAUDE_PLUGIN_ROOT}` in its `command` as the
  folder's path is written, whatever that path holds.** Since 3.6.0.46 any other command hook reads a path with a
  character but letters, digits, spaces and `_ . / : @ % + = , ~ -` from the `CLAUDE_PLUGIN_ROOT` variable instead.
  Keep a plugin with PowerShell hooks, and a `--plugin-dir`, under a path of those characters.
- **`halo pack doctor` does not name `bash` for a pack whose skills or commands have `Bash` entries in their
  `allowed-tools:`.** Since 3.6.0.46 those entries wait for the pack's `bash` grant ([PACKS.md](PACKS.md), "Grants").
  A pack's author lists `bash` in `permissions:` by hand, since Halo refuses a grant the pack does not request.
- **`halo mcp list` and `halo mcp get` still print a secret in some args.** A value after `-t`, or after another flag
  whose name does not end in a word such as `token`, `key`, `secret`, `password`, `pass`, `cookie`, `auth` or `pat`,
  prints as written but for what is hidden in it too: a key shape Halo's redaction knows, the value (8 characters
  or more) of a variable of the environment Halo runs with whose name ends in such a word (a settings file's `env`
  block does not count), and the values in a url's query or fragment. So does a value that is an arg of its own and
  starts with `-` (`--token`, then `-abc`): Halo reads it as a flag, never as the value of the flag before it. Give a
  server its token in the entry's `env`, which neither command prints.
- **A plugin's or a pack's MCP server that Halo starts as a program (stdio) expands `${VAR}` from the whole
  environment Halo runs with**, provider keys included: `${OPENROUTER_API_KEY}` in its `args` or `env` is put in with
  the key. Since 3.6.0.46 only a server reached by a url expands without them. Such a program runs as you and can
  read Halo's key file in any case; enable only plugins and packs you would give your keys.
- **`halo pack enable <id> --grant-all` asks only about the grants that run a pack's code with your power.** For a
  pack Halo does not ship it prints and asks about `studio-script`, `studio-routes`, `doctor`, `services`, `hooks`,
  `setup-check` and `cli:<verb>`; its `mcp:<server>` grants come with no question of their own, and a granted MCP
  server that Halo starts as a program runs with your rights. Name each grant (`--grant NAME`) to choose.
- **Studio's Setup still shows a waiting check of a pack Halo does not ship, and its row under From packs.** That the
  check needs `setup-check` is said only after you press Run: one line names the command that grants it, and nothing
  runs ([STUDIO-setup.md](STUDIO-setup.md)).
- **`halo pack test <id>` runs a pack's Setup checks without the `setup-check` grant.** It is a command for a pack's
  author; Studio's Setup and Check pages still wait for the grant (3.6.0.46). Run it only on a pack whose programs
  you would run yourself.
- **After `halo pack update`, the "also requests" line does not name the `setup-check` that a new check block asks
  for.** `halo pack doctor` names it.
- **Glob still lists the names of files that a link leads to outside the working folders.** A Glob over a project
  lists a file link that leads out of it and, on Windows, the files under a junction that leads out: their paths,
  not their contents (seen in runs on Windows and Linux). Grep's built-in search skips them since 3.6.0.46; it does
  not enter a folder link that is not a junction, wherever it leads, as before. With `rg` on PATH Grep leaves the
  walk to ripgrep, which Halo starts with `--no-follow`: in a run on Linux ripgrep skipped every file link and folder
  link it met, inside ones too, and in one on Windows (ripgrep 15.0.0) every file link and junction it met, inside
  ones too. A Read deny rule for the
  folder the link leads to (`Read(//<folder>/**)`) keeps those files out of Glob's answer.
- **On a Python without tarfile's `filter=` (3.10.0 to 3.10.11, 3.11.0 to 3.11.3) Halo's own check unpacks a
  llama.cpp archive.** Since 3.6.0.46 it checks each member before it is written into `~/.halo/runtimes/<tag>/`: a
  member or a link that would end outside that folder, a name with a root or a drive, a hard link to a symlink, and
  anything but a file, a folder or a link fail the unpack, and what was written before the failing member stays
  there (`halo local runtime remove <tag>` deletes it). Unlike the `data` filter of a newer Python, it keeps a file's
  mode as the archive gives it, a set-user-id bit included, and when Halo runs as root also the owner the archive
  names. Python 3.10.12, 3.11.4 and later use the `data` filter; since 3.6.0.46 a hard link to a symlink fails the
  unpack there too.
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
  stand-ins only, in the engine's own check of a command's writes, and no real run has shown it. For a PowerShell
  write to a target Halo cannot place (`Set-Content $f x`; it places `$HOME`, `$env:USERPROFILE`, `$env:HOME` and
  `$PWD`) an Edit path rule does nothing, as in 3.6.0.45: under an ask rule consent lets it run.
- **An Edit rule for the files below a folder does not hold when the folder itself is removed or moved.** Under
  `Edit(build/**)` as a deny rule, `rm build/key.txt` is refused, and `rm -rf build` and `mv build old` are decided as
  with no rule: asked in `default`, allowed in `acceptEdits` and `auto`. The same for `Remove-Item -Recurse build` and
  `Move-Item build old` in PowerShell (asked in `default` and `acceptEdits`, allowed in `auto`), and as in 3.6.0.45.
  Halo holds the words of a command against the rule, not the files below a folder it names.
- **An Edit ask rule does not ask about a shell write.** Under `Edit(.env)` as an ask rule, the Edit and Write tools
  are asked about in every mode but `dontAsk` (refused) and `bypassPermissions` (allowed). `echo x > .env` in Bash and
  `Set-Content .env x` in PowerShell are decided as with no rule: allowed in `auto`, and `echo x > .env` in `default`
  by an allow rule `Bash(echo:*)`. An Edit deny rule does refuse them, and a Read ask rule does ask about a shell
  reader (`cat .env`). As in 3.6.0.45. A workflow run's command consent does hold the rule: it lets no command run
  in which Halo sees a write to the rule's place (in a redirect, or as the operand of a writer such as `cp`, `tee` or
  `Set-Content`) and, since 3.6.0.46, no Bash command that writes to a target Halo cannot place
  ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)). A PowerShell write to a
  target Halo cannot place (`Add-Content $f checked`), and a write made by a program the command starts
  (`python -c "..."`), run under consent.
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
  where 3.6.0.45 allowed it in `auto`; PowerShell itself does not parse that line. Past those limits the line is read
  without these pieces.
- **A permission decision on a very large PowerShell line takes longer than in 3.6.0.45.** Measured on one Windows PC
  with three deny rules in `auto`: a 400-line script of 37,000 characters took 0.4 s to decide in 3.6.0.45 and 0.75 s
  in 3.6.0.46; a made-up line of 200 groups nested 20 deep (8,400 characters) took 13 s and 23 s. An everyday line (23
  lines of up to 111 characters were timed) took about 0.7 ms in 3.6.0.45 and takes about 1.4 ms.
- **Halo hides the secret values of five kinds of its own files in a tool's output, by their exact text, and in five
  tools only.** The secret values of the Studio info file, the provider key file, MCP OAuth tokens, the host steward's
  key and, since 3.6.0.47, the live-session list (`run/sessions.json` in Halo's folder; on Windows it holds each live
  session's control token) read `[hidden]` in the output of Read, Grep, Bash, BashOutput and PowerShell where that
  output holds a value as it stands, 8 characters or more. A command that prints a value in another form (encoded, or
  cut in pieces) shows it, and the output of any other tool is not searched. What Halo takes for a secret value: in a
  file it can read as JSON (the Studio info file, an MCP OAuth token file, the live-session list), each string under a
  name that holds `token`, `salt`, `secret`, `key`, `password`, `auth` or `cred`; in a file that is not JSON, the
  values of its `NAME=value` lines under such a name (the provider key file; in a hand-out's worker, the value of
  every `NAME=value` line) or, where it has no `NAME=value` line, its whole text (the host steward's key). So one of
  the first three that cannot be read as JSON (a byte-order mark before it, a comma too many, or nesting too deep: at
  about 1,000 levels on Python 3.11 on Windows and about 10,000 on Python 3.12 on Linux, where it was measured) is
  read as plain text, by the rule for a file that is not JSON: without a `NAME=value` line in it, the values inside it
  are not found one by one and only its whole text is hidden, where an output holds all of it as it stands. A
  live-session list like that is one of the files while its text holds the word `"token"`. Other files that hold a
  secret are not among the five kinds and are shown as they stand: the host pair keys (`fleet/keys/` on a peer,
  `host/peers.json` on a host), which [SECURITY.md](../SECURITY.md) lists with the provider keys and the MCP OAuth
  tokens under "Where keys live and who can read them", for one; a host's TLS key (`host/key.pem`) and `halo proxy`'s
  server token (`token`), each in Halo's folder, for two more. Up to 3.6.0.46 the live-session list was not one of the
  five: in three real runs on record, on the tags of 3.6.0.43, 3.6.0.45 and 3.6.0.46 (`rc3643/SD`,
  `rc3645/SB_attempt2`, `rc3646/SD`: each from Studio, without consent, on Windows, driven by a script), an agent
  printed it with `cat` and its session's control token came back as it stands; in the run on 3.6.0.46's tag two
  values of the Studio info file came back hidden.
- **The mask on an MCP error text goes by shape.** Before Halo keeps an MCP connect or transport error it cuts each
  `http`, `https`, `ws` or `wss` address it finds in the text to its scheme, host, port and path and masks the text by
  shape: that text is what `/mcp`, `halo mcp list` and `halo mcp get` show of a server that is down, what Halo itself
  writes into that server's log, and a bug report's line for the server. The printed lines of `halo doctor --mcp
  deep`, which also go to the model that proposes a fix, are masked by the same shapes
  ([TROUBLESHOOTING.md](TROUBLESHOOTING.md) gives them). A secret in a shape the mask does not know (a bare key, for
  one) is printed as it stands. The cut has limits of its own. It finds an address that begins `http://`, `https://`,
  `ws://` or `wss://` with no letter, digit or `_` right before it, so an address of another scheme is not cut. It
  ends an address at the first white space, quote, `<`, `>`, `)` or `]`: what follows such a character inside a path
  or a query string stays in the text, where a named value is still masked by shape and the rest of a value that the
  character cut in two is shown. Any `.`, `,`, `;`, `:`, `!` or `?` at an address's end stays in the text. An address
  with a host in square brackets (an IPv6 address) ends at that host's `]`: the part before it reads `<url>`, and its
  port, path and query string stay in the text, masked by shape only. Two addresses with no such character between
  them (only a comma, say) are read as one, and the second is not cut as an address of its own:
  `http://example.com/a,https://user:abc12345@example.com/b` comes back as it stands, the second's userinfo with it.
  Two error texts do not pass through the cut and the mask where they are made: the one that `halo mcp test` and `t`
  in `/mcp` print when the test call's `tools/list` fails is printed as it came, and the one Halo keeps of a server
  that connects and then fails to list its tools is kept as it came (`host.mcp_probe` gives it to a pack so, and the
  deep dive prints it masked by shape, its addresses not cut). What a stdio server itself writes to its error output
  is kept in that server's log (`~/.halo/mcp/<server>.log`) as the server wrote it, whatever its shape: `L` in `/mcp`
  shows it so, and the deep dive shows up to five of the log's last lines, masked. The shapes, the cut and where it
  stops are tested on stand-ins (error texts the tests write); the two error texts that do not pass through them are
  read in the code; no real error text with a credential in it is on record.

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
