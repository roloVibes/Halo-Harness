# Corrections

Read this when you want to know which sentences of the README, the docs and the released notes said more than their evidence, what each said, and what it says now.

This page keeps the trail of every sentence of Halo's README, docs and released notes that was corrected because it
said more than its evidence showed. Each entry gives where the sentence stood, what it said word for word, what it
says now, what the evidence showed, and the release that corrected it, newest first.

Released notes in [CHANGELOG.md](../CHANGELOG.md) are not rewritten: their lines stay as they were released, and a
dated line that starts `Correction (<date>, in <version>):` is added under each wrong one. The limits that still stand
are on [KNOWN-LIMITS.md](KNOWN-LIMITS.md).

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
  - Was: the two readers named with no word on what they are.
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
  - Now: the same, and after the paragraph's last sentence: "Claude Code through the plugin was run for real on
    3.6.0.30; other MCP clients are tested on stand-ins only."
  - The evidence: as for line 1.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:15`**
  - Was: "both give the same six tools, the same jobs and the same sealed worker:"
  - Now: "both give the same six tools, the same jobs and the same sealed worker (tested on stand-ins; not yet run
    with a real client):"
  - The evidence: tests with stand-ins only.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/GUEST.md:19`**
  - Was: "**`halo mcp serve`**, for any MCP client: add it the way that client adds a stdio server ..."
  - Now: "**`halo mcp serve`**, for any MCP client (tested on stand-ins; not yet run with a real client): add it the
    way that client adds a stdio server ..."
  - The evidence: tests with stand-ins only.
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
  - Now: "the same server the Claude Code plugin starts, for any MCP client (tested on stand-ins; not yet run with a
    real client), with no plugin and no hooks."
  - The evidence: tests with stand-ins only. Line 27 of the same page is a copy of what `halo mcp --help` prints
    ("Halo's MCP server for any MCP client") and stays as the program prints it.
  - Corrected in 3.6.0.33 (2026-11-29).
- **`docs/CONFIG.md:343`**
  - Was: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for any MCP client)"
  - Now: "(Claude Code's plugin, `halo guest install`, or `halo mcp serve` for any MCP client, tested on stand-ins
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

### Checked and left as they were

- **`docs/GLOSSARY.md:300`**: "Pooled inference is running one model across several machines' GPUs with llama.cpp
  RPC: ..." is a definition of the term, not a claim that Halo did it. Checked 2026-11-29 for 3.6.0.33.

### The released notes

Each line below is unchanged in [CHANGELOG.md](../CHANGELOG.md); the correction is added under it.

- **`CHANGELOG.md:57-59`** (3.6.0.32)
  - Was, and stays: "the run's outcome is the answer of an agent that did not build, as well as the builder's."
  - Added: "Correction (2026-11-29, in 3.6.0.33): that agent runs on the same model as the builder and answers by
    its own word: a second assessment, not independent evidence."
  - The evidence: a real run on 3.6.0.32: every agent of the run ran on one model.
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
