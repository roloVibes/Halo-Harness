# Corrections

Read this when you want to know which sentences of the README, the docs and the released notes said more than their evidence, what each said, and what it says now.

This page keeps the trail of every sentence of Halo's README, docs and released notes that was corrected because it
said more than its evidence showed. Each entry gives where the sentence stood, what it said word for word, what it
says now, what the evidence showed, and the release that corrected it, newest first.

Released notes in [CHANGELOG.md](../CHANGELOG.md) are not rewritten: their lines stay as they were released, and a
dated line that starts `Correction (<date>, in <version>):` is added under each wrong one. The limits that still stand
are on [KNOWN-LIMITS.md](KNOWN-LIMITS.md).

## Corrected in 3.6.0.40 (2026-12-17)

Every place is the file and line as of tag `v3.6.0.39`. Each of these said less than the record of real runs: it named
as not run for real, or not checked, what real runs had shown. The runs are those made to validate 3.6.0.39, and for
exit 3 those made to validate 3.6.0.33 and 3.6.0.34.

- **`docs/KNOWN-LIMITS.md:82-85`**
  - Was: "**Of what consent never lifts, one case was seen in a real run**: Edit in a home at `default`. A deny rule,
    an ask rule, a hook, a pack's policy, restricted mode, plan mode and a tool the agent does not have are tested on
    stand-ins. A named agent beside an unnamed one that asks for a command is tested on stand-ins; it was not run for
    real."
  - Now: "**Of what consent never lifts, five cases were seen in real runs** on 3.6.0.39 (on Windows, on one cloud
    model), each case in its own run, each refused call listed in the run's receipt: an Edit in a home at `default`
    (seen first on 3.6.0.32); a command a deny rule matches; a command that writes where an ask rule for changes
    points (its refusal names the mode's ask, not the rule); a named agent beside an unnamed one that asks for a
    command: every command of the unnamed one refused while the named one's ran; a later run in the same home without
    consent, after one with it: every command refused. A call that an ask rule names, a path a Read or Edit rule
    denies, a hook, a pack's policy, a command sent to the background, restricted mode, plan mode, a tool the agent
    does not have, an agent's Write, a helper and main are tested on stand-ins."
  - The evidence: real runs on 3.6.0.39, on Windows, on one cloud model, each case in its own run, each under consent
    for commands but the later run. Deny rules for `python` in the project's own settings refused the nine commands
    they matched (test runs, in Bash and in PowerShell), and none ran. A command that would append to a file where an
    ask rule for changes points (`Edit(protected/**)`) was refused, and the file stayed as it was (the same SHA-256
    before and after); the refusal named the mode's ask, so the record does not show which of Halo's reasons refused
    it. Beside a named agent, every refusal (15) was the unnamed one's and every command that ran was the named one's.
    A later run in the same home without consent, after one with it, had all 29 of its commands refused. In a home at
    `default` the four Edits asked were refused and listed, and the file they were to change was the same before and
    after.
  - Corrected 2026-12-17, in 3.6.0.40.
- **`docs/KNOWN-LIMITS.md:104`**
  - Was: "**The exit codes of `halo workflows run` are tested on stand-ins.** No real run has recorded them yet."
  - Now: "**The exit codes of `halo workflows run`: real runs on 3.6.0.39 recorded 0, 1 and 2** (ten runs, on Windows,
    on one cloud model, driven by a script: 0 once; 1 once, a run stopped with Ctrl+C; 2 eight times); 3 was not
    recorded there. One real run on 3.6.0.33 and one on 3.6.0.34 recorded a 3; on 3.6.0.39 it is tested on stand-ins."
  - The evidence: the last line of each of ten real runs on 3.6.0.39 ends with its exit code, and the code each run
    exited with was saved beside it: 0 once, 1 once (a run stopped with Ctrl+C, typed into its terminal by the script
    that drove it), 2 eight times. The last line of a real run on 3.6.0.33, and of one on 3.6.0.34, ends "exit 3".
  - Corrected 2026-12-17, in 3.6.0.40.
- **`docs/KNOWN-LIMITS.md:305-306`**
  - Was: "**Studio's launch token stays out of error lines** in tests with stand-ins; no real failed page open on this
    release has been checked."
  - Now: "**Studio's launch token stays out of error lines** in tests with stand-ins, and in one real failed page open
    on 3.6.0.39 (on Windows: `halo studio --no-open`, then its stop, then a page open in Halo's own browser, which was
    refused): its error line left the rest of the address out, and a search of that run's saved output found no token.
    That shows no exposure in those places in that run, nothing more."
  - The evidence: on 3.6.0.39, on Windows, `halo studio --no-open` was started and stopped, and a page open in Halo's
    own browser was then refused (net::ERR_CONNECTION_REFUSED). Its error line named the address only up to its port,
    then "(the rest of the address is left out of this line)". A search found the token 0 times in the whole error
    text, in every file of the run's scratch home and in everything the script that drove it printed: no exposure in
    those places in that run, nothing more.
  - Corrected 2026-12-17, in 3.6.0.40.
- **`docs/STUDIO-workflows.md:199-206`**
  - Was: "Of the list above, one item has been run for real (a real model, a real run): an agent's Edit refused under
    consent in a home at `default` (3.6.0.32). Every other item is tested on stand-ins only today (the tests' scripted
    model in a scratch home): a deny rule, an ask rule of yours, a command that writes where an ask rule for changes
    points, a path a Read or Edit rule denies, your own PreToolUse hook, a pack's policy, a command sent to the
    background, plan mode, `--restricted`, a tool the agent does not have, an agent's Write refused under consent, and
    another agent of the run, a helper, a later run or main."
  - Now: "Of the list above, five items have been run for real (a real model, a real run), each in its own run, each
    refused call listed in the run's receipt: an agent's Edit refused under consent in a home at `default` (3.6.0.32,
    and again on 3.6.0.39), and on 3.6.0.39 (on Windows, on one cloud model) a deny rule, a command that writes where
    an ask rule for changes points (its refusal names the mode's ask, not the rule), another agent of the run (every
    command of the agent not named refused while the named one's ran) and a later run without consent after one with
    it (every command refused). Every other item is tested on stand-ins only today (the tests' scripted model in a
    scratch home): a call an ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a
    pack's policy, a command sent to the background, plan mode, `--restricted`, a tool the agent does not have, an
    agent's Write refused under consent, a helper and main."
  - The evidence: the runs of the first entry.
  - Corrected 2026-12-17, in 3.6.0.40.

## Corrected in 3.6.0.39 (2026-12-15)

Every place is the file and line as of tag `v3.6.0.38`. Each line below is unchanged in
[CHANGELOG.md](../CHANGELOG.md); the correction is added under its paragraph.

- **`CHANGELOG.md:17`** (3.6.0.38)
  - Was, and stays: "Going back: `halo update --to v3.6.0.37` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.38 that command installs nothing while Halo takes
    3.6.0.38 for the newest release: it says "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.38."
  - The evidence: on the released 3.6.0.38, installed from the public repository with the update check on,
    `halo update --to v3.6.0.37` said "already up to date -- 8a07ef3 is the newest on stable (v3.6.0.38)", exited 0
    and left 3.6.0.38 installed. Run 2026-12-15 on Linux, in a scratch install and on a Linux VM's own install.
    The command compared the installed commit with the newest on offer and returned before `--to` was read; that
    code stood in every release since 2.0.2. With `update.check` false and no stored answer Halo does not know the
    newest release, and there `--to` went on: this is how the going back had been shown.
  - Corrected 2026-12-15, in 3.6.0.39, with the command itself.
- **`CHANGELOG.md:213`** (3.6.0.37)
  - Was, and stays: "Going back: `halo update --to v3.6.0.36` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.37 that command installed nothing while Halo took
    3.6.0.37 for the newest release: it said "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.37."
  - The evidence: the same code is in 3.6.0.37 (read, not run there as the newest release: 3.6.0.38 had followed
    it), and its going back had been shown with `update.check` false in a home that had never looked. With 3.6.0.38
    the newest and the check on, `halo update --to v3.6.0.36` did go back from the released 3.6.0.37 (run 2026-12-15).
  - Corrected 2026-12-15, in 3.6.0.39.
- **`CHANGELOG.md:400-401`** (3.6.0.36)
  - Was, and stays: "3.6.0.35 reads everything it writes, so `halo update --to v3.6.0.35` goes back."
  - Added: "Correction (2026-12-15, in 3.6.0.39): from 3.6.0.36 that command installed nothing while Halo took
    3.6.0.36 for the newest release: it said "already up to date". The going back was shown with `update.check` false
    in a home that had never looked. The entry of 3.6.0.39 says what goes back from 3.6.0.36."
  - The evidence: the same code is in 3.6.0.36 (read, not run there as the newest release), and its going back
    had been shown with `update.check` false in a home that had never looked.
  - Corrected 2026-12-15, in 3.6.0.39.
- **`CHANGELOG.md:426-427`** (3.6.0.36)
  - Was, and stays: "A path that is not there, a network path, or a place where no window can open gets one quiet
    line saying why."
  - Added: "Correction (2026-12-15, in 3.6.0.39): a network path whose first two characters are a slash and a
    backslash, in either order, was not refused on Windows: the click looked at it, and that look already reaches
    out to the machine it names. Read in the code and shown with a recorder that counts every look at the disk,
    not on a real share. From 3.6.0.39 it is refused before anything looks."
  - The evidence: the rule compared the first two characters with two backslashes or two slashes. Windows reads
    a slash followed by a backslash (and the other order) as the start of a network path too. Run 2026-12-15 on
    Windows on the released file of 3.6.0.36 and of 3.6.0.38 (the same file in all three releases): for both
    mixed spellings it asked whether the network path exists, and for the two plain spellings it asked nothing.
    A recorder answered in the system's place, so nothing reached out; the host name was made up; no real
    share was used. Found by an independent review of 3.6.0.39 before its release.
  - Corrected 2026-12-15, in 3.6.0.39, with the rule itself.
- **`CHANGELOG.md:424-426`** (3.6.0.36)
  - Was, and stays: "In the terminal's transcript and in Session's Feed in Studio, a click on a full path of a file
    or folder that exists opens the system's file manager at the folder that holds it (the file selected on Windows
    and macOS)."
  - Added: "Correction (2026-12-15, in 3.6.0.39): on Windows a click on a path with a comma and no space did not
    show that path. For a folder named `d,run.bat` Explorer RAN the `run.bat` of the folder Halo's process works
    in; for a file named `docs,run.bat` it opened the folder with `run.bat` selected. Run with the real Explorer
    through the click's own function of 3.6.0.38, the same file in 3.6.0.36 and 3.6.0.37. From 3.6.0.39 the path
    stands in quotes."
  - The evidence: Explorer splits its own command line at commas, and the click handed it the path as an argument
    list, which is put in quotes only where an argument holds a space. Run 2026-12-15 on one Windows 11 PC with the
    real Explorer, on files made for the run (`.bat` files that only write a marker file beside themselves). The
    click's own function of the released 3.6.0.38, asked directly with no click, answered that the folder
    `d,run.bat` was shown, while Explorer ran the `run.bat` of the function's working folder; for the file
    `docs,run.bat` Explorer opened the folder with `run.bat` selected. The same command line started from another
    folder ran that folder's `run.bat`; with no such file anywhere Explorer opened the Documents folder. A path
    with a space was always in quotes and was shown as written. No session of a released Halo was clicked. Found
    by an independent review of 3.6.0.39 before its release, as a reading of Explorer's command line, then run.
  - Corrected 2026-12-15, in 3.6.0.39: Halo writes Explorer's command line itself, the path always inside quotes.

## Corrected in 3.6.0.37 (2026-12-08)

Every place is the file and line as of tag `v3.6.0.36`.

- **`docs/HANDBOOK.md:661-662`**
  - Was: "`/rewind` (and the TUI's undo) restores both the conversation log and any file a Write/Edit/NotebookEdit
    touched, via a shadow-copy mechanism"
  - Now: "`/rewind` (and the TUI's undo) restores files, and `/rewind turn N` of a turn of this run the
    conversation too: any file a Write/Edit/NotebookEdit touched, via a shadow-copy mechanism that keeps each
    file's content from before its first edit too"
  - The evidence: no released version took the conversation back; before 3.6.0.37 `/rewind` restored files only,
    and not a file's content from before its first edit.
  - Corrected 2026-12-08, in 3.6.0.37.

## Corrected in 3.6.0.34 (2026-11-30)

Every place is the file and line as of tag `v3.6.0.33`. A reading of 3.6.0.33 against the criteria of the stable
release found these sentences. Each entry is dated 2026-11-30 and was corrected in 3.6.0.34.

### This list itself

- **`docs/PLANNER.md:170-173`**
  - Was: "Each step runs as the agent it names (the coder stays the coder, whatever the plan's words), and the run's
    end says three things apart (3.6.0.32): it ran to its end, its task met / not met / not known, and how that is
    known (self-reported: the coder's and the tester's own word), with the commands that ran and the calls that were
    refused counted from each agent's own record."
  - Now: the same (the review found it supported).
  - The evidence: every real receipt says "verified: self-reported".
  - Checked 2026-11-30, in 3.6.0.34.
- **`halo_harness/guest/capabilities.py:35-43`** (the table `halo_capabilities` answers from)
  - Was: `"describe_installation": {"tool": "halo_capabilities", "maturity": "tested", "record": ""},`
    `"discover_models": {"tool": "halo_models", "maturity": "tested", "record": ""},`
    `"hand_out": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},`
    `"read_job": {"tool": "halo_job", "maturity": "tested", "record": ""},`
    `"read_result_in_parts": {"tool": "halo_job_result", "maturity": "tested", "record": ""},`
    `"stop_job": {"tool": "halo_job_stop", "maturity": "tested", "record": ""},`
    `"keyed_local_hosts": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},`
  - Now: the same (the review found it supported).
  - The evidence: every row says `tested` and none `validated`; no row has a recorded real run behind it.
  - Checked 2026-11-30, in 3.6.0.34.
- **`docs/CORRECTIONS.md`, the entry for `docs/PLANNER.md:204`** (in the 3.6.0.33 section below)
  - Was: a description in place of the earlier sentence.
  - Now: the earlier sentence word for word, from tag `v3.6.0.32`; the description is kept beside it, marked as the
    first form of that entry.
  - Corrected 2026-11-30, in 3.6.0.34.

### Sentences the review marked "not supported" that were still left

- **`docs/COMMANDS.md:66`** (the pool's row in the commands index)
  - Was: "you put several machines' GPUs together for one model: list or edit the pool's members, ..."
  - Now: "you want the commands for a pool (several machines' GPUs for one model; not run for real for this release):
    list or edit the pool's members, ...", as `docs/COMMANDS-pool.md:3` says.
  - The evidence: no run of the pool recorded; this copy was missed in 3.6.0.33.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/GUEST.md:6-7`**
  - Was: "In **Companion Mode** another harness (Claude Code, or any program that speaks MCP) is the orchestrator and
    hands authorized, bounded work to Halo through Halo's MCP server, and Studio shows that work."
  - Now: "In **Companion Mode** another harness (Claude Code, or another program that speaks MCP) is the orchestrator
    ...", as line 3 of the page says; the paragraph still ends "Claude Code through the plugin was run for real on
    3.6.0.30; other MCP clients are tested on stand-ins only."
  - The evidence: Claude Code through the plugin: a real run on 3.6.0.30; other clients: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34 (3.6.0.33 had kept the words and added the last sentence).
- **`docs/GUEST.md:3`** and **`docs/README.md:143`** (its line in the docs map)
  - Was: "... what Studio shows of a Claude Code session (watch only) and of any other client, how a bounded task is
    handed ..."
  - Now: "... what Studio shows of a Claude Code session (watch only) and of a client of `halo mcp serve`, how ..."
  - The evidence: no real run with a client other than Claude Code.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/GLOSSARY.md:288`** and its packaged copy **`halo_harness/templates/glossary/GLOSSARY.md:288`**
  - Was: "A pool (3.3.8.0) is a set of paired hosts whose GPU memory serves one model together, for a model too big
    for any one card."
  - Now: "A pool (3.3.8.0) is a set of paired hosts whose GPU memory is built to serve one model together, for a model
    too big for any one card; it is tested on stand-ins, and no real run of it is recorded for this release.", as
    `docs/POOL.md:5-6` says.
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/MODELS-engines.md:5`**
  - Was: "the pool, which spreads one model across several machines instead: [POOL.md](POOL.md)."
  - Now: "the pool, built to spread one model across several machines instead (tested on stand-ins; not run for real
    for this release): [POOL.md](POOL.md)."
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-local-pool.md:81`**
  - Was: "(the pool serves one model across its members, it fills no lineup role)"
  - Now: "(a pool is for one model too big for any one card; it fills no lineup role)", what the pool is for, as
    `docs/POOL.md:3` says.
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/models_library/presets_save.py:43`** (what Studio answers when the Pool preset is saved as a role)
  - Was: "the Pool preset fills no role: the pool serves one model across its members (halo pool recommend)"
  - Now: "the Pool preset fills no role: a pool is for one model too big for any one card (halo pool recommend)"
  - The evidence: as for the glossary.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/templates/packs/coach/README.md:37`** and **`docs/PACKS.md:650`**
  - Was: "The supervisor, replanning and verified outcomes stay in Halo's core;" (in PACKS.md "... stay in the core;")
  - Now: "The supervisor, replanning and outcomes as the agents report them stay in Halo's core;" (and "... in the
    core;")
  - The evidence: every real receipt says "verified: self-reported" (as for `README.md:122` in 3.6.0.33).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE-modules.md:227`**
  - Was: "verified outcomes and measured routing -- `outcomes/transcript.py` (a transcript's tool calls ..."
  - Now: "outcomes as the agents report them, and routing by measured success (tested on stand-ins) --
    `outcomes/transcript.py` (a transcript's tool calls ...", as `docs/OUTCOMES.md:1` says.
  - The evidence: as for the coach's README; routing by measured success has no real run recorded.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/EXTENSION_API.md:1276`**
  - Was: "(the coach reads verified outcomes through `outcomes.records` only)"
  - Now: "(the coach reads the outcomes the agents report through `outcomes.records` only)"
  - The evidence: as for the coach's README.
  - Corrected 2026-11-30, in 3.6.0.34.

### The limits page, and Studio's launch token

- **`docs/KNOWN-LIMITS.md:8-21`** ("Not run for real for this release")
  - Was: the list without the launch token.
  - Now: added, nothing removed: "a running Studio refusing a request made with an old launch token (one from an
    earlier start): the 401 and the 403 of [STUDIO-security.md](STUDIO-security.md) are the design, tested on
    stand-ins."
  - The evidence: no real run shows a live Studio refusing an earlier start's token.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-security.md:26-27`**
  - Was: "A request without it is a 401."
  - Now: "A request without it, or with a wrong one, is a 401 (by design; tested on stand-ins)."
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-security.md:32-35`**
  - Was: "a missing or wrong token is a 403, and the loopback, Host and Origin checks are the same as for every other
    call. The token never leaves the machine and the response is `Cache-Control: no-store`."
  - Now: "a missing or wrong token is a 403 (by design; tested on stand-ins), and the loopback, Host and Origin checks
    are the same as for every other call. The page sends the token only to this server, on loopback, and the
    response is `Cache-Control: no-store` (by design; tested on stand-ins); `halo studio --no-open` prints it
    ([KNOWN-LIMITS.md](KNOWN-LIMITS.md#the-terminal))."
  - The evidence: tests with stand-ins; `halo studio --no-open` prints the token by design, so "never leaves the
    machine" said more than Halo does.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:74-75`**
  - Was: "The real runs were driven through Studio's own routes by a script; how the page shows a run's end has been
    seen in browser tests with a stand-in model only."
  - Now: "The real runs were driven through Studio's own routes by a script. How the page shows a run's end has been
    seen in browser tests with a stand-in model, and in a few real runs made on 3.6.0.33's code to try the tooling
    that collects the evidence; those runs are not validation."
  - The evidence: the notes of 3.6.0.33 ("Not verified in the making") tell of those runs; the page said less.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:43-45`**
  - Was: "A named agent beside an unnamed one that asks for a command was not exercised."
  - Now: "A named agent beside an unnamed one that asks for a command is tested on stand-ins; it was not run for
    real."
  - The evidence: a test with a stand-in model refuses the other agent's command; `docs/STUDIO-workflows.md:201`
    marks it so. "Was not exercised" read as never tested.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/KNOWN-LIMITS.md:109`**
  - Was: "**`halo mcp serve --old-tools`** (the raw tools) is there for this one release only."
  - Now: "**`halo mcp serve --old-tools`** (the raw tools) is deprecated and still there; when it goes is not decided
    yet."
  - The evidence: the same was said of 3.6.0.32; the option is still in 3.6.0.33 and 3.6.0.34.
  - Corrected 2026-11-30, in 3.6.0.34.

### Secrets: what Halo does with them, and what was shown

- **`docs/DATABRICKS.md:54-59`**
  - Was: "**Nothing about the real workspace ever leaves the box**: the hostname and token live only in the local env
    file (or wherever Claude Code's own settings already put them) and are never written into a session log, a cache
    file, or printed by `doctor` -- `doctor --work` shows header **names** only, never values, and the workspace root
    itself is the only thing echoed back."
  - Now: "**Where the real workspace is kept**: by design the hostname and token are kept only in the local env file
    (...); Halo does not write them into a session log or a cache file, and `doctor` does not print them -- `doctor
    --work` shows header **names** only, not values, ... This is tested on stand-ins; no search for them was made in
    a real run for this release."
  - The evidence: tests with stand-ins; no real Databricks run for this release.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/HANDBOOK.md:255-258`**
  - Was: "**Nothing about the real workspace ever leaves the box**: the hostname and token live only in the local env
    file (or wherever Claude Code's own settings already put them) and are never written into a session log, a cache
    file, or printed by `doctor`."
  - Now: the same words as `docs/DATABRICKS.md` now has, up to "`doctor` does not print them", then "This is tested
    on stand-ins; no search for them was made in a real run for this release."
  - The evidence: as for `docs/DATABRICKS.md`.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/CONFIG.md:660-665`**
  - Was: "A provider API key or Databricks token is never written into a session log, a cache file, or a
    `doctor`/`--config`/`stats` line -- `redact()` keeps the first four characters and elides the rest; `halo export
    --sanitize`/`/export --sanitize` additionally scrub anything that slipped into a transcript via a tool's own
    output (a Bash `env` dump, a Read of a settings file)."
  - Now: "By design Halo does not write a provider API key or Databricks token into a session log, a cache file, or a
    `doctor`/`--config`/`stats` line -- `redact()` keeps the first four characters and elides the rest (tested on
    stand-ins). A tool's own output can still carry one into a transcript (a Bash `env` dump, a Read of a settings
    file): `halo export --sanitize`/`/export --sanitize` scrub that from what they export."
  - The evidence: tests with stand-ins; the page's own next words told of a key reaching a transcript, so the two
    now agree.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ISOLATION.md:169-170`**
  - Was: "The values go into the worker's environment only: never a file, never a transcript, never a frame."
  - Now: "Halo puts the values into the worker's environment only, not into a file, a transcript or a frame of its
    own (by design; tested on stand-ins; no search for them was made in a real run for this release)."
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/COMMANDS-sessions.md:322-323`**
  - Was: "a planted fake key never survives into the report from any of these sources."
  - Now: "in the tests a planted fake key was found in the report from none of these sources (tested on stand-ins;
    no search was made in a real run for this release)."
  - The evidence: a test with a planted key; what a test did not find was said as "never".
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/PROVIDERS-copilot.md:68-69`**
  - Was: "the **refresh token** in the env file as `HALO_SECRET_COPILOT_REFRESH` (never `config.json`, never a log
    line, never the transcript);"
  - Now: "the **refresh token** in the env file as `HALO_SECRET_COPILOT_REFRESH`, not `config.json`, and Halo does not
    write it to a log line or the transcript (by design; tested on stand-ins);"
  - The evidence: tests with stand-ins only.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-setup.md:115-116`**
  - Was: "Studio writes it to the env file and never sends it back: no answer, line or state carries it, only `set`,
    its source and its last four characters."
  - Now: "Studio writes it to the env file and does not send it back: Setup's answers, lines and state carry only
    `set`, its source and its last four characters (by design; tested on stand-ins)."
  - The evidence: tests with stand-ins only; "no line" read as any line anywhere.
  - Corrected 2026-11-30, in 3.6.0.34.

### Boundaries: a worktree, a tool list, consent's list, the rules

- **`halo_harness/agent/subagent.py:1395`** and **`:1399`** (an Agent tool's result, printed)
  - Was: "(this sub-agent's isolated worktree has uncommitted changes and was kept at ..." and "(this sub-agent's
    isolated worktree at {wt_path} was kept -- its status could not be checked)"
  - Now: "(this sub-agent's own worktree has uncommitted changes and was kept at ..." and "(this sub-agent's own
    worktree at {wt_path} was kept -- its status could not be checked)"
  - The evidence: a worktree is a second checkout, not isolation (`docs/ARCHITECTURE-permissions.md`).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/agent/subagent.py:432`** (a log line)
  - Was: "could not remove the unused isolation worktree %s"
  - Now: "could not remove the sub-agent's unused worktree %s"
  - The evidence: as above.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/worktree.py:62`** (printed by `--worktree` and for a sub-agent's `isolation: worktree`)
  - Was: "git not found on PATH -- install git to use worktree isolation"
  - Now: "git not found on PATH -- install git to give a sub-agent its own worktree (the option named `isolation:
    worktree`) or to use `--worktree`"
  - The evidence: as above; the option keeps its name (`isolation`, Claude Code's own key).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/SUPERVISE.md:258-263`** ("## Isolated workers": the heading and its anchor stay)
  - Was: "... so a lineup or bio that declares `isolation: container | user`, `secrets: broker` or
    `tools.capabilities` holds under the supervisor too ([ISOLATION.md](ISOLATION.md))."
  - Now: the same, then: "A narrowed tool list (`tools.capabilities`) is a tool-level restriction, not isolation: it
    decides which tools a worker is given, not what an allowed command can reach."
  - The evidence: a tool list decides which tool calls run, not what an allowed command reaches.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-workflows.md:189`**
  - Was: "a command reaching a path a Read or Edit rule denies,"
  - Now: "a command reaching a path a Read or Edit rule denies (a path Halo can read in the command's own text),"
  - The evidence: a path inside a script or behind `python -c` is not seen (said on the same page, fifteen lines on).
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/STUDIO-workflows.md:199-201`**
  - Was: "... `--restricted`, a tool the agent does not have, and another agent of the run, a helper, a later run or
    main."
  - Now: "... `--restricted`, a tool the agent does not have, an agent's Write refused under consent, and another
    agent of the run, a helper, a later run or main."
  - The evidence: a test with a stand-in model refuses a maker's Write under consent; only an Edit was run for real.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE.md:53`** (the index row of the rules' page)
  - Was: "Permissions: grammar, modes, and what "auto" means here · Hooks protocol · ..."
  - Now: "What these rules decide, and what they do not · Permissions: grammar, modes, and what "auto" means here ·
    ..."
  - The evidence: the page's first section was not named in its row.
  - Corrected 2026-11-30, in 3.6.0.34.
- Where a rule, a mode or a pack's policy is described without the boundary, one sentence is added, nothing removed:
  "What these rules decide, and what they do not:
  [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not)." Each
  "Was" is the sentence it now follows, which stays as it was:
  - **`docs/HANDBOOK.md:381-409`**: "A rule that does not parse is reported (a line at startup, `/permissions`,
    `halo doctor`) instead of silently doing nothing."
  - **`docs/COMMANDS-main.md:132-135`**: "... a name not of the workflow, an agent with no command tool, or the
    option with no name at all, and the run does not start (one line says why)."
  - **`docs/SLASH-COMMANDS-session.md:280-282`**: "`[TUI-only]`: opens an interactive rules dialog instead of a text
    summary."
  - **`docs/CONFIG.md:62-75`**: "There is no separate freestanding `hooks.json` for an ordinary user/project outside
    a plugin."
  - **`docs/CONFIG.md:516-534`**: "Never touches `~/.claude/settings.json` -- `halo config set permission_mode auto`
    (or any of the four modes) sets the same key directly without re-running `init`."
  - **`docs/COMMANDS-main-io.md:97-114`** (under `--permission-mode`): "See `docs/ARCHITECTURE.md`'s permissions
    section for exactly what each mode allows/asks/denies -- there is no classifier or heuristic layered on top of
    any of them."
  - **`docs/PACKS.md:587-604`**: "With no pack armed nothing changes; a pack without policies and modes is
    untouched."
  - **`docs/COMMANDS-packs.md:315-330`**: "These verbs write the record, run a verdict dry and read the verdicts
    back."
  - The evidence: what a rule, a mode or a pack's policy decides, and what an allowed command can still do, was one
    link away or more from these places.
  - Corrected 2026-11-30, in 3.6.0.34.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md); the correction is added under it.

- **`CHANGELOG.md:181-182`** (3.6.0.32)
  - Was, and stays: "`halo mcp serve --old-tools` still gives them FOR THIS RELEASE ONLY, says so on every start,
    and goes with the next."
  - Added: "Correction (2026-11-30, in 3.6.0.34): `halo mcp serve --old-tools` is still there in 3.6.0.33 and in
    3.6.0.34, deprecated as before; it did not go with the next release. When it goes is the project owner's
    decision, not made yet."
  - The evidence: the option is in the code of 3.6.0.33 and of 3.6.0.34.

### Three more sentences, and three places in this list

- **`halo_harness/mcp_cli.py:938`** (printed on every start of `halo mcp serve --old-tools`)
  - Was: "halo mcp serve --old-tools: deprecated; these tools go with the next release."
  - Now: "halo mcp serve --old-tools: deprecated; these tools will go in a later release."
  - The evidence: the option was still there in the next release and in this one.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/ARCHITECTURE-permissions.md:20-21`** (not changed in the end: it stands as in 3.6.0.33)
  - Stands: "A path inside a script the command runs, behind an interpreter's `-c` or `-e` (`python -c "..."`), or
    used by a program the command starts is not seen, so no path rule holds for it."
  - Two forms of it were written while this release was made. Neither is in a release; each said more than Halo
    does; both are taken out, and the page says nothing of a path behind a variable.
  - The first form (2026-11-30): "A path inside a script the command runs, behind a variable, made only when the
    command runs, behind an interpreter's `-c` or `-e` (`python -c "..."`), or used by a program the command starts
    is not seen, so no path rule holds for it." Its evidence then: "Halo reads the paths in a command's own text; a
    variable's value and a path made while the command runs are not in that text." Wrong for a reader Halo knows:
    with a Read path deny rule set, `cat $X/notes.txt` is refused. Found by the review of this release's changes.
  - The second form (2026-11-30): the sentence as it stands, and after it: "Nor does an Edit rule hold for a path
    the command writes that stands behind a variable or is made only when the command runs (`> $OUT/notes.txt`,
    `> $(...)`): Halo does not see it. (A reader is the other way round: with a Read path deny rule set, a command
    that reads a path Halo cannot work out, `cat $X/notes.txt`, is refused. `~`, `$HOME` and `$PWD` are filled in
    and checked.)" Wrong twice: a read by a program Halo does not know as a reader, or of a relative name after
    `cd $X`, is not refused; and an Edit rule does refuse a write under `~`, `$HOME` or `$PWD`. Found by the check
    of the commit that answered the review.
  - The evidence: the engine, asked for its decisions (no command run), by the review and by its check.
- **`docs/STUDIO-setup.md:116`**
  - Was: "config.json never holds a key: a key for an Ollama host, an endpoint or a local server goes to the env file
    as `HALO_SECRET_<KIND>_<NAME>` and config.json keeps that name."
  - Now: "By design config.json holds no key: a key for an Ollama host, an endpoint or a local server goes to the env
    file as `HALO_SECRET_<KIND>_<NAME>` and config.json keeps that name."
  - The evidence: tests with stand-ins only; "never" read as a fact about every case.
  - Corrected 2026-11-30, in 3.6.0.34.
- Three entries of 3.6.0.33 below named a place a line or two off, or left a link out of the sentence they quote.
  Their text stays as it was written; the places as they stand in `v3.6.0.32`: the entry `README.md:112-113` is
  lines 111-112 there; the entry `docs/PLANNER.md:228-229` starts at line 227; the "Was" of
  `docs/MODELS-references.md:189-190` is quoted with its link to ROLES.md, and its "Now" in the page has none
  because bios are gone. Found by the independent readers of this release's candidate (2026-11-30).

### Found by the review of this release's own changes

One independent review read this release's changes before its tag, and the commit that answered it was read again.
They found three more places that named "the next release" for `--old-tools`; that both forms of a sentence written
for `docs/ARCHITECTURE-permissions.md:20-21` said more than Halo does (see that entry above: the sentence stands as in
3.6.0.33); and two quotes in this list that were not word for word (the Agent tool's line, where `{path}` stood for
`{wt_path}`; and the first form of the 3.6.0.33 entry for `docs/GUEST.md:6-8`): both quotes are set right in place.

- **`halo_harness/mcp_cli.py:953`** (the option's `--help` text, printed)
  - Was: "deprecated, gone in the next release: the old raw tools (a shell and file writes with no question from
    Halo)"
  - Now: "deprecated; will go in a later release: the old raw tools (a shell and file writes with no question from
    Halo)"
  - The evidence: the option is in the code of 3.6.0.33 and of 3.6.0.34; when it goes is not decided.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`halo_harness/mcp/serve.py:89-90`** (printed by `python -m halo_harness.mcp.serve`)
  - Was: "the old raw tools start only with `halo mcp serve --old-tools` (deprecated, gone with the next release)"
  - Now: "the old raw tools start only with `halo mcp serve --old-tools` (deprecated; they will go in a later
    release)"
  - The evidence: as for the `--help` text.
  - Corrected 2026-11-30, in 3.6.0.34.
- **`docs/COMMANDS-mcp.md:130-131`**
  - Was: "`--old-tools` is deprecated, for this one release: these tools go with the next release, and every start
    says so in one line on stderr."
  - Now: "`--old-tools` is deprecated: these tools will go in a later release (which one is not decided), and every
    start says so in one line on stderr."
  - The evidence: as for the `--help` text; the line a start prints was corrected in the entry for
    `halo_harness/mcp_cli.py:938` above, and until this entry the page still said what that line no longer says.
  - Corrected 2026-11-30, in 3.6.0.34.

## Corrected in 3.6.0.33 (2026-11-29)

Every place is the file and line as of tag `v3.6.0.32`. "Tests with stand-ins only" means the tests use a fake model,
a fake server or a fake client, and no real run of it is recorded for the release.

### Workflows and the planner

- **`docs/STUDIO-workflows.md:109-110`**
  - Was: "Every run says three things apart, wherever its end is shown (the receipt, the Workflow tool's result, Run
    it's notification, Live's row, the Try it record, the Map's box, `halo workflows run`):"
  - Now: "Every run says three things apart, in the same words wherever its end is shown (the receipt's first line,
    the last line `halo workflows run` prints, the Workflow tool's result, Run it's notification, Live's row, the Try
    it record, the Map's box, and the last line of the workflow's own lane in the Feed)", with the words themselves,
    and: "No view says `failed` for a run that ran to its end; only a success is drawn done (green)."
  - The evidence: in a real run on 3.6.0.32 the Feed ended a run that ran to its end with `failed`, while its
    receipt said `ran to its end`. The views did not say the same words.
  - Corrected in 3.6.0.33 (2026-11-29), with the views themselves.
- **`docs/STUDIO-workflows.md:115-116`**
  - Was: "`not known` (the check was never answered, its answer was neither a yes nor a no, or the step never reached
    it)"
  - Now: "`not known` (the check was never answered, its answer was neither a yes nor a no, the step never reached it,
    or its check could not run: see below)", with a paragraph "A check that could not run".
  - The evidence: in a real run on 3.6.0.32 a tester whose test commands were all refused answered no, and the
    receipt read `task: not met`; the files passed their tests when a person ran them. A refusal alone does not
    show that the work failed.
  - Corrected in 3.6.0.33 (2026-11-29), with the receipt itself.
- **`docs/STUDIO-workflows.md:118-119`**
  - Was: "`self-reported` (the step's own agent answered its check: the only kind a workflow has today)"
  - Now: "`self-reported` (an agent of the workflow answered the check: its own assessment, the only kind a workflow
    has today)", with a paragraph "One model is one assessment".
  - The evidence: in every real run each agent ran on one model; a second agent on the same model gives a second
    assessment, not independent evidence.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md:126-127`**
  - Was: "so it is the checks (the builder's, and the tester's own) that say whether the task was done."
  - Now: "so whether the task was done rests on the checks' answers (the builder's, and the tester's own: each an
    assessment by the agent that gave it)."
  - The evidence: an agent's answer is that agent's assessment; no run has a check that is not an agent's word.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md:135-137`** and **`docs/COMMANDS-workflows.md:30-31`**
  - Was: the exit codes of `halo workflows run` in two different sentences (one of them left out "or could not
    start" for code 1).
  - Now: one list of the four codes, word for word the same on both pages and in `halo workflows run --help`; the
    sentence for 2 names a check that could not run.
  - The evidence: three places held three wordings; no real run had recorded an exit code.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/STUDIO-workflows.md`, beside the list of what command consent never lifts (after line 157)**
  - Was: the list alone, which read as if each item had been shown.
  - Now: added, nothing removed: a command under consent can itself change files, so a refused Edit does not mean
    the file stayed as it was; and which item was run for real (an Edit refused under consent in a home at
    `default`, on 3.6.0.32) and which are tested on stand-ins only (every other item).
  - The evidence: one item run for real; the others tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/PLANNER.md:204`**
  - Was: "A finished plan can be read by two readers before it says **ready**: an architect (does it hang together,
    is anything over-built, what is missing) and a critic (what will break, which task has no real check, which
    assumption carries too much)." (the sentence at `docs/PLANNER.md:202-204` of tag `v3.6.0.32`, quoted word for
    word on 2026-11-30, in 3.6.0.34)
  - The first form of this entry (3.6.0.33) gave in its place: "Was: the two readers named with no word on what they
    are."
  - Now: added: "The two readers are two calls on the plan's own model, each without the other's answer: two
    assessments by one model, never a second kind of proof."
  - The evidence: in the real runs both readers ran on the plan's own model.
  - Corrected in 3.6.0.33 (2026-11-29), with the planner's own line in Studio.
- **`docs/PLANNER.md:228-229`**
  - Was: "says **ready** when there was at least one review, every objection is ruled, the plan lacks nothing and no
    review you pressed is running or stopped; otherwise it says what is still open."
  - Now: "... no section of the plan is missing ..."; a ready line says "the plan lacks nothing" only while no
    question is open, and names the questions still open otherwise.
  - The evidence: in real runs the ready line said "the plan lacks nothing" with one and with two questions open.
  - Corrected in 3.6.0.33 (2026-11-29), with the ready line itself.

### The README

- **`README.md:87-88`**
  - Was: "An agent on `model: auto` gets a model picked for each task, which learns from what succeeded here."
  - Now: "An agent on `model: auto` gets a model picked for each task by what it needs; weighing what succeeded here
    is tested on stand-ins and was not seen in a real run."
  - The evidence: tests with stand-ins only; in the real runs on 3.6.0.32 the pick said "no model index yet" and
    used main's model.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:100-102`**
  - Was: "`halo host serve` lets every harness on your network read a machine's models and log, the pool runs one
    model across the GPUs of several machines, Halo finds the Ollama servers on your network, and it starts local
    servers for Hugging Face models."
  - Now: "`halo host serve` is built to let every harness on your network read a machine's models and log, and
    `halo pool` to run one model across the GPUs of several machines (llama.cpp RPC); both are tested on stand-ins,
    and no real run of either is recorded for this release. Halo finds the Ollama servers on your network, and it
    starts local servers for Hugging Face models."
  - The evidence: no run recorded of `halo host serve` or of the pool.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:120`**
  - Was: "Halo records what each agent's work showed (its tests, commands, files) and routes by it; a hand-off to a
    workflow leaves a receipt; ..."
  - Now: "Halo records the commands each agent ran and the calls it was refused, from the agent's own record; a
    hand-off to a workflow leaves a receipt; ..."
  - The evidence: a real run on 3.6.0.32 shows the agents' own command records and the receipts; no run shows
    routing by them.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:122`**
  - Was: the link text "Verified outcomes".
  - Now: the link text "Outcomes as the agents report them".
  - The evidence: every real receipt says "verified: self-reported".
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:126-127`**
  - Was: "The on-ramp: Halo reads `~/.claude` settings, `CLAUDE.md`, skills, commands, agents, hooks, MCP servers and
    memory in place, permission rules use Claude Code's grammar, and your claude.ai connectors reach whatever model
    drives Halo."
  - Now: the same sentence, ending "... reach whatever model drives Halo (not part of this release's real runs)."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).

### The docs

- **`docs/POOL.md:1`** (and its line in the docs map, `docs/README.md:35`)
  - Was: "The pool: one model across several machines"
  - Now: "The pool: built to run one model across several machines"
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:5-6`**
  - Was: "A **pool** (3.3.8.0 "Pooled") is a set of paired hosts whose GPU memory serves one model together over
    llama.cpp RPC: each worker runs `rpc-server`, ..."
  - Now: "A **pool** (3.3.8.0 "Pooled") is a set of paired hosts whose GPU memory is built to serve one model
    together over llama.cpp RPC; it is tested on stand-ins, and no real run of it is recorded for this release. Each
    worker runs `rpc-server`, ..."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:13-14`**
  - Was: "Every measured pooled decode is slower than the same model on one machine that can hold it: 21 % ..."
  - Now: "Published figures, and measurements made for 3.3.8.0 that are not in this release's evidence, show every
    pooled decode slower than the same model on one machine that can hold it: 21 % ..."
  - The evidence: no measurement in this release's evidence; part of the figures are llama.cpp's own.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:198`**
  - Was: the heading "Measured (3.3.8.0 R4)"
  - Now: the heading "What the bench measures (3.3.8.0 R4)"
  - The evidence: no measurement in this release's evidence; the section says what the bench measures when run.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-pool.md:3`** (and its line in the docs map, `docs/README.md:92`)
  - Was: "Read this when you put several machines' GPUs together for one model: list or edit ..."
  - Now: "Read this when you want the commands for a pool (several machines' GPUs for one model; not run for real for
    this release): list or edit ..."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/HOST.md:3`** (and its line in the docs map, `docs/README.md:34`)
  - Was: "Read this when a machine serves models and you want every harness on the LAN to read its card, its models,
    its log and its profiles without a session or ssh there."
  - Now: the same sentence, ending "... without a session or ssh there (`halo host serve` is built for that; it is
    not run for real for this release)."
  - The evidence: no run recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:3`** (and its line in the docs map, `docs/README.md:119`)
  - Was: "... how each outcome is recorded per agent and model, and how an agent can route to the model that
    succeeded most here."
  - Now: "... how each outcome is recorded per agent and model, and whether an agent can route to the model that
    succeeded most here (built for 3.5's bios; not shown by a real run)."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:8-9`**
  - Was: "a verdict reads the evidence, never the summary."
  - Now: "a verdict reads the evidence, never the summary (tested on stand-ins)."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:12-16`**
  - Was: "and `models.preference: measured` routes a bio to the model that has succeeded most at its kind here. Halo
    3.1.9.0 R3: the `auto` pick weighs the same numbers, the roster drops a model that keeps failing a kind, and
    `halo outcomes learned` / `forget` show and reset what was learned"
  - Now: "and `models.preference: measured` was built to route a 3.5 bio to the model that has succeeded most at its
    kind here. Halo 3.1.9.0 R3: [as it was] ... In 3.6 bios are gone; routing by measured success is tested on
    stand-ins only, and no real run of it is recorded for this release."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:240-241`**
  - Was: "**A bio that routes by what succeeded.** A coder bio with `preference: measured` and `needs: [tools]`."
  - Now: "**A bio that routes by what succeeded (a 3.5 feature; a stand-in example).** The models below are stand-ins
    (`or:mock/...`), not a real run. A coder bio with `preference: measured` and `needs: [tools]`."
  - The evidence: the example's own models are stand-ins.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/MODELS-references.md:189-190`**
  - Was: "A bio with `models.preference: measured` routes by these rates ([ROLES.md](ROLES.md#measured))."
  - Now: "A 3.5 bio with `models.preference: measured` was built to route by these rates; bios are gone in 3.6, and
    routing by these rates is tested on stand-ins only, not shown by a real run."
  - The evidence: tests with stand-ins only; bios are gone in 3.6.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:1`** (and its line in the docs map, `docs/README.md:142`)
  - Was: "Halo for another harness: Claude Code, and any MCP client"
  - Now: "Halo for another harness: Claude Code, and other MCP clients"
  - The evidence: Claude Code through the plugin: a real run on 3.6.0.30; other clients: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:3`** (and its line in the docs map, `docs/README.md:142`)
  - Was: "Read this when another harness should use Halo (Claude Code, or any program that speaks MCP): ..."
  - Now: "Read this when another harness should use Halo (Claude Code, or another program that speaks MCP; Claude
    Code through the plugin was run for real on 3.6.0.30, other MCP clients are tested on stand-ins only): ..."
  - The evidence: as for line 1.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:6-8`**
  - Was: "In **Companion Mode** another harness (Claude Code, or any program that speaks MCP) is the orchestrator and
    hands authorized, bounded work to Halo through Halo's MCP server, and Studio shows that work."
  - In 3.6.0.33 (the first form of this entry, word for word): "Now: the same, and after the paragraph's last
    sentence: "Claude Code through the plugin was run for real on 3.6.0.30; other MCP clients are tested on stand-ins
    only.""
  - Now (2026-11-30, in 3.6.0.34): "(Claude Code, or another program that speaks MCP)" in place of "(Claude Code, or
    any program that speaks MCP)", and the added sentence stays: see the 3.6.0.34 section above.
  - The evidence: as for line 1.
  - Corrected in 3.6.0.33 (2026-11-29), and again in 3.6.0.34 (2026-11-30).
- **`docs/GUEST.md:15`**
  - Was: "both give the same six tools, the same jobs and the same sealed worker:"
  - Now: "both give the same six tools, the same jobs and the same worker (what it is given and refused: "A sealed
    run", below; tested on stand-ins; not yet run with a real client):"
  - The evidence: tests with stand-ins only. "Sealed", said of the worker before the page says what that means, read
    as isolation; the worker is a process with your own rights ("A sealed run" says what it is given and refused, and
    that it is not isolated), so the word stays only where the page explains it.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:19`**
  - Was: "**`halo mcp serve`**, for any MCP client: add it the way that client adds a stdio server ..."
  - Now: "**`halo mcp serve`**, for MCP clients (tested on stand-ins; not yet run with a real client): add it the way
    that client adds a stdio server ..."
  - The evidence: tests with stand-ins only; a run with one client shows that client, never every client.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:307`**
  - Was: "Nothing here is run for you: the builds of this release ran on stand-ins only (a fake Ollama, no real Claude
    Code)."
  - Now: the same, then: "On 3.6.0.30 a real Claude Code session, through the plugin, handed a read-only task to a
    real local model, with Studio showing the session and its worker; nothing of this check has been run for real on
    a later release."
  - The evidence: it said less than was shown: real Claude Code runs exist, on 3.6.0.30.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-mcp.md:111-112`**
  - Was: "the same server the Claude Code plugin starts, for any MCP client, with no plugin and no hooks."
  - Now: "the same server the Claude Code plugin starts, for MCP clients (Claude Code through the plugin was run for
    real on 3.6.0.30; other clients are tested on stand-ins only), with no plugin and no hooks."
  - The evidence: tests with stand-ins only; Claude Code through the plugin was run for real on 3.6.0.30.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/COMMANDS-mcp.md:27`** (a copy of what `halo mcp --help` prints, and the printed words with it:
  `halo mcp --help` and `halo mcp serve --help`, `halo_harness/mcp_cli.py`)
  - Was: "serve                   Halo's MCP server for any MCP client: hand-outs to your local models"
  - Now: "serve                   Halo's MCP server for MCP clients: hand-outs to your local models" (and `halo mcp
    serve --help`: "Halo's MCP server for MCP clients: halo_capabilities and hand-outs to your own local models")
  - The evidence: no run shows every MCP client; "any" was the design, not a shown fact.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/CONFIG.md:343`**
  - Was: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for any MCP client)"
  - Now: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for MCP clients, tested on stand-ins
    only)"
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/ARCHITECTURE-modules.md:358`**
  - Was: "3.6.0.32 C: one MCP server, client-independent:"
  - Now: "3.6.0.32 C: one MCP server, client-independent by design (tested on stand-ins; not yet run with a real
    client):"
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/PACKS.md:689-690`**
  - Was: "**The live check** (the pack's `README.md` has it in full): a Halo session and a Codex session in one repo
    trading a prompt and a reply through Concord, and a Write to a file the Codex task claims getting the pack's
    line."
  - Now: "**A live check you can run** (the pack's `README.md` has it in full; no run of it is recorded for this
    release): a Halo session and a Codex session in one repo trading ..."
  - The evidence: no run recorded in this release's evidence.
  - Corrected in 3.6.0.33 (2026-11-29).

### What is shown, in the owner's fixed words: boundaries, clients, re-runs, searches

- **`docs/COMMANDS-main-misc.md:232`**
  - Was: "runs the session there instead of the real working tree -- isolates the session's own file edits from the
    repo you're actually looking at."
  - Now: "runs the session there instead of the real working tree -- keeps the session's own file edits apart from
    the checkout you are looking at (a second checkout, not isolation: the session's commands still reach the rest of
    the machine)."
  - The evidence: a worktree is a second checkout of the repository; nothing stops a command from reaching outside it
    (`docs/ARCHITECTURE-permissions.md`, "What these rules decide, and what they do not").
  - Corrected in 3.6.0.33 (2026-11-29).
- **`halo_harness/field_help.py:54`** (Studio's field help for `environment.worktree`)
  - Was: "run in its own git worktree (isolated edits)"
  - Now: "run in its own git worktree (a second checkout, not isolation)"
  - The evidence: as for `docs/COMMANDS-main-misc.md:232` above.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:165`**
  - Was: "With it on, the client (Claude Code, or any client of `halo mcp serve`), as main, can hand ..."
  - Now: "With it on, the client (Claude Code, or a client of `halo mcp serve`), as main, can hand ..."
  - The evidence: a run with one client shows that client, never every client.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:311`**
  - Was: "or any MCP client with `halo mcp serve` as its stdio server."
  - Now: "or another MCP client with `halo mcp serve` as its stdio server (tested on stand-ins only)."
  - The evidence: as for line 165; only Claude Code through the plugin was run for real (3.6.0.30).
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:218-220`**
  - Was: "The key stays in Halo's provider layer: the worker's own process reads it from the env file into its host's
    settings in memory, and it is never in the worker's environment, its command line, a file under the project or
    `~/.halo`, a prompt, a tool result, a job's result, a log or Studio's data."
  - Now: "... and it is not put in the worker's environment or on its command line. The tests (on stand-ins) searched
    files under the project and `~/.halo`, prompts, tool results, jobs' results, logs and Studio's data for it and
    found it in none: no exposure was observed in those places in those runs, which does not show that it can appear
    nowhere."
  - The evidence: what the code does (the environment and the command line it builds) is said as that; the rest is a
    search in tests that found nothing where it looked. The same words, shortened, are in what `halo_capabilities`
    answers (its `keyed_local_hosts` restriction), and the test it names is named for what it shows.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/OUTCOMES.md:1`** (and its line in the docs map, `docs/README.md:119`)
  - Was: "Verified outcomes and measured routing"
  - Now: "Outcomes as the agents report them, and routing by measured success, tested on stand-ins"
  - The evidence: an outcome is what the agent's own record shows, and no real run of measured routing is recorded.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/SUPERVISE.md:123`** (a heading, and the link to it in `docs/OUTCOMES.md:88`)
  - Was: "## Verified outcomes"
  - Now: "## Outcomes read from evidence", and its first line says it is tested on stand-ins, with no real run of an
    Orchestra goal recorded for this release.
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/ROLES.md:36-40`** ("### Measured")
  - Was: "`measured` is the `auto` pick with one rule first: ... wins ([OUTCOMES.md](OUTCOMES.md))."
  - Now: the same, then: "Routing by measured success is tested on stand-ins only; no real run of it is recorded for
    this release."
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GLOSSARY.md:300`** (and its packaged copy, `halo_harness/templates/glossary/GLOSSARY.md`)
  - Was: "... every layer boundary a network round trip, so decode is 21-55 % slower than on one node that could hold
    the model ..."
  - Now: "... every layer boundary a network round trip, so published figures (not measured for this release) put
    decode 21-55 % slower than on one node that could hold the model ..."
  - The evidence: the figures are published ones; none was measured for this release.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/POOL.md:3`** (and its line in the docs map, `docs/README.md:35`) and **`docs/STUDIO-local-pool.md:6`**
  - Was: "... or you want to know what the pool can and cannot do." and, on the Studio page, nothing on its standing.
  - Now: "... or you want to know what the pool can and cannot do (it is tested on stand-ins; no real run of it is
    recorded for this release)." and, on the Studio page: "The pool is tested on stand-ins; no real run of it is
    recorded for this release."
  - The evidence: tests with stand-ins only (as `docs/POOL.md:5-6` above).
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:112-113`**
  - Was: "If you already use Claude Code, Halo reads that setup where it is (settings, CLAUDE.md, skills, agents,
    commands, MCP servers) and Setup never writes to it."
  - Now: "If you already use Claude Code, Halo is built to read that setup where it is (...) and Setup never writes to
    it (not part of this release's real runs)."
  - The evidence: no run of this release read a real Claude Code setup.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`README.md:186`** (the concord pack's row)
  - Was: "Joins a repo's Concord workspace, so a session claims work and trades messages with other agents"
  - Now: "Built to join a repo's Concord workspace, so a session claims work and trades messages with other agents
    (not part of this release's real runs)"
  - The evidence: no run of the pack is recorded for this release.
  - Corrected in 3.6.0.33 (2026-11-29).

### Checked and left as they were

- **`halo_harness/field_help.py:28`**: "measured: the model that succeeded most here at its kind" says what the
  setting selects, not that it was shown. Checked 2026-11-29 for 3.6.0.33.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md); the correction is added under it.

- **`CHANGELOG.md:57-59`** (3.6.0.32)
  - Was, and stays: "the run's outcome is the answer of an agent that did not build, as well as the builder's."
  - Added: "Correction (2026-11-29, in 3.6.0.33): that agent runs on the same model as the builder and answers by
    its own word: a second assessment, not independent evidence."
  - The evidence: a real run on 3.6.0.32: every agent of the run ran on one model.
- **`CHANGELOG.md:60-64`** (3.6.0.32)
  - Was, and stays: "`halo mcp serve` is the server the Claude Code plugin starts: one server, the same tools, for any
    MCP client, with or without the plugin."
  - Added: "Correction (2026-11-29, in 3.6.0.33): no real client was run on 3.6.0.32; Claude Code through the plugin
    was run for real on 3.6.0.30; "any MCP client" is the design, not a shown fact (other clients are tested on
    stand-ins)."
  - The evidence: the release's records: the real Claude Code runs are of 3.6.0.30; `halo mcp serve` is tested with
    stand-in clients only.
- **`CHANGELOG.md:99-101`** (3.6.0.32)
  - Was, and stays: "3.6.0.31's shorter request was checked after its release on three real cloud models: the same
    outcome on every one of ten one-line asks, the same kinds of tools, and 22 to 26 percent fewer prompt tokens for
    an ask."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the record of that check was not kept with this release's evidence,
    and the per cent figure is not in the record that exists."
  - The evidence: no run recorded with the release's evidence.
- **`CHANGELOG.md:102-105`** (3.6.0.32)
  - Was, and stays: "`halo workflows run bug-fix` on a real cloud model, this release's code, three ways. ... a
    success, exit 0. ... exit 2. ... exit 3."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the three runs were made, but no saved file records an exit code:
    "exit 0", "exit 2" and "exit 3" here were not recorded from those runs."
  - The evidence: real runs on the candidate; no exit code recorded.
- **`CHANGELOG.md:106-109`** (3.6.0.32)
  - Was, and stays: "A plan, its two reviewers, the workflow made from it and its run, through Studio's own routes on
    a real cloud model, this release's code: without consent the run said "task: not met, not a success" (seven
    refused commands; the coder had said yes to its own checks, the tester said no); with consent it said "a
    success", and the agents' own records hold the test runs ("Ran 4 tests ... OK")."
  - Added: "Correction (2026-11-29, in 3.6.0.33): that run was a trial on the candidate before its last fixes, and its
    saved command records hold no results. The run on the released code was made after the tag: without consent 13
    commands were refused and the run was not a success; with consent 8 commands ran, among them the tests ("Ran 4
    tests ... OK"); the second run found the first run's files and built nothing new."
  - The evidence: a trial on the candidate before its last fixes; a real run on 3.6.0.32 after the tag.
- **`CHANGELOG.md:110-111`** (3.6.0.32)
  - Was, and stays: "On the release before this one: the window sweep on a real graphics card, and a real Claude Code
    session handing a read-only task to a local model with Studio showing the session and its worker."
  - Added: "Correction (2026-11-29, in 3.6.0.33): those runs were made on 3.6.0.30, two releases before this one;
    nothing about hand-outs or the sweep was run on 3.6.0.32."
  - The evidence: a real run on 3.6.0.30.
- **`CHANGELOG.md:160`** (3.6.0.30)
  - Was, and stays: "Review before ready: two independent readers read a finished plan, and you accept or reject what
    they object to."
  - Added: "Correction (2026-11-29, in 3.6.0.33): the two readers are two calls on the plan's own model, each without
    the other's answer: a second assessment, not independent evidence."
  - The evidence: real runs on 3.6.0.30 and 3.6.0.32: two lists of objections, from two calls on the plan's model.
- **`CHANGELOG.md:175-178`** (3.6.0.30)
  - Was, and stays: "The plan reads "ready" when it was reviewed, every objection is ruled and the plan lacks
    nothing."
  - Added: "Correction (2026-11-29, in 3.6.0.33): in real runs the line said the plan lacks nothing with one and with
    two questions still open; "lacks nothing" means no part of the plan is missing (its goal, who it is for, its
    tasks with their files and checks, when it is done), not that no question is open."
  - The evidence: real runs on 3.6.0.32.
