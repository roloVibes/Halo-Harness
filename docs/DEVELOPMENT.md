# Development

Read this when you work on Halo itself: the repo layout, the test suites and the release flow.

Repo layout, how to run the three test suites on Windows/WSL/Kali, the
briefs/review/acceptance workflow this project's own history follows, how
to extend the harness in the four most common ways, and the coding rules
that keep it that way. See [ARCHITECTURE.md](ARCHITECTURE.md) for how the
pieces you'd be extending fit together, and
[harness/README.md](harness/README.md) for the build-history index.

## Repo layout

```
halo_harness/            the package
  cli.py                 the halo entry point + flag table
  headless.py             -p print mode / the shared session builder
  controller.py            the TUI's glue between BridgeApp and Session
  agent/                   the session loop, log, derive/prune, compaction,
                           sub-agents, plan mode, jobs
  providers/               per-provider HTTP, compat profiles, model_table.json
  tools/                   built-in tools (Read/Write/Edit/Bash/...)
  mcp/                     the MCP client (stdio/http/sse), lazy start, cache
  config/                  settings/CLAUDE.md/memory/plugins/agents discovery
  commands/                slash-command registry, custom commands, skills
  tui/                     the Textual app, widgets, dialogs, dispatch
  improve/                 /improve: evidence clustering, drafting, apply
  studio/                  `halo studio`: the server, the JSON routes (one
                           `*_api.py` per area), the React shell in ui/
  live/                    this machine's sessions live: attention, caps, recording, the report card
  peers/                   another machine's models: pairing, the host door, the relay
  orchestra/               the Orchestra run pipeline and the post-run coach
  *_cli.py                 each `halo <subcommand>`'s own module
                           (orchestra_cli.py + orchestra_cli_views.py /
                           _run.py / _plan.py for `halo orchestra`)
bridge.py                 the original claude-bridge proxy (kept as `halo proxy`)
tests/                    the harness's own suite (tests/run_all.py)
test_bridge.py            the proxy's own black-box suite
test_tui.py               Textual pilots + SVG snapshots
docs/                     this documentation
docs/harness/             the build history: briefs, reviews, acceptance records
```

## Before you push

One command runs what CI runs, on this box, and says whether the commit may be pushed:

```sh
python scripts/prepush.py            # the whole gate
python scripts/prepush.py --quick    # static checks + the fast tier (while you work)
python scripts/prepush.py --status   # the last verdict, and whether it covers this tree
```

Commit first, run it, push the sha it called green. In order it runs: the pyflakes undefined-name gate; Studio's UI
build with the dist check, when a file under `halo_harness/studio/ui` differs from `origin/master` (or `--ui`); `halo
audit privacy` and `--commits` in a scratch home, given your private term list by file name (`HALO_PRIVACY_TERMS_FILE`;
with none it says, in one line, that the name checks are OFF: docs/PRIVACY.md); the fast tier of `tests/run_all.py` as
shards side by side (`--fast --shard i/N`, CI's flag, N = half the cores up to 12; `--jobs` changes it) with
`test_bridge.py` beside them; then the full tier (Chrome and the TUI pilots) with `test_tui.py` beside it, and
`docs/harness/tui-snapshots` is put back. A red static check stops the run; the suites all run, so one pass lists every
red with its module and test. Logs are in `.prepush/<sha>/`, the verdict in `.prepush/last.json` (never committed).

A shard that is red beside the others is run once more alone. Green alone is reported as **contended**: the gate
passes, and the test is one to look at (it needs a quiet box, and the runners are not quiet). Red alone is red. The
gate replaces running the three suites one after another (about 45 minutes here); CI on both platforms stays the
release gate (`scripts/release.py` reads `conclusion == success` for the exact sha).

### Names to use in examples and tests

The repository is public: a doc, a test, a fixture, a mockup or a plan never carries a real machine, user, address or
setup. Use these, the same everywhere: `tower` (a Windows PC with the big GPU; its user `you@tower`), `sagan` (a second
PC with a smaller card), `laptop` (a Mac), `linux-vm` ("the Linux VM"), the user `you` (also the profile
folder's name in a path), the address `192.0.2.x` (TEST-NET) and `*.example` / `example.com` for mail and hosts. Kali Linux is a
platform Halo runs on and is named as one; a model, a GPU or an amount of memory is named when it is the point.

## The three suites

```sh
python tests/run_all.py; echo exit=$?      # the harness's own suite (agent loop, tools, config, MCP, permissions, ...)
python test_tui.py; echo exit=$?           # Textual pilots + SVG snapshots (docs/harness/tui-snapshots/)
python test_bridge.py; echo exit=$?        # the claude-bridge proxy's own black-box suite
```

All three use mock upstreams throughout (`tests/helpers/mock_openai.py`,
`mock_anthropic.py`, `mock_databricks.py`, `fake_claude_cc.py` for the
claude.ai connectors bridge, `fake_mcp_server.py`) -- no live network call happens as part of a
normal run. `tests/run_all.py` discovers every `tests/test_*.py` module
automatically (`tests/helpers/runner.py`'s `new_registry()`/`@test`
pattern -- see any existing `test_*.py` file for the shape a new one
should follow) and prints one combined pass/fail count; it also snapshots
the *real* `~/.halo/sessions` directory before and after the run and
fails loudly if anything leaked there (a test that built a real `Session`
without scoping `BRIDGE_TEST_HOME` away from your actual machine state).

Since 3.1.0.0 every module gets its own fresh `BRIDGE_TEST_HOME` (a
subdirectory of the run's scratch root named after the module, removed
after it), and the state-dir caches are reset between modules
(`tests/helpers/run_all_support.py`). The suite has two tiers:
`python tests/run_all.py --fast` skips the modules marked `TIER = "full"`
(the ones that need headless Chrome or a Textual pilot), `--tier full`
runs only those, no flag runs everything. Since 3.3.8.1 CI runs `run_all` in four shards per platform (a
matrix job each; `test_bridge.py` and `test_tui.py` once, in shard 0's job): `python tests/run_all.py --shard 2/4`
runs the modules whose index in the sorted discovered list is 2 mod 4 (it composes with `--fast` and `--tier`), and
`python tests/run_all.py --shard-of tests.test_x` prints the shard a failing module runs in (`2/4`), so a red job's
module is re-run locally the same way. The job summary and the log artifact (`suite-logs-linux-2`) name the shard;
the run's conclusion stays one value. `docs/CONTRIBUTING.md` says which
to run when, and how a headless Chrome driver is built on
`tests/helpers/chrome_driver.py` (one Chrome at a time, the home scoped
first).

Every milestone in this project's history was required to stay green on
**Windows, WSL Ubuntu, and the Linux VM** -- Kali is the primary target
platform, Windows is the build host. Cross-checking from a Windows
checkout:

```sh
# WSL (rsync avoids 9p/DrvFS filesystem quirks a symlink/bind-mount would hide):
wsl -e bash -lc 'ulimit -n 4096; rsync -a --delete --exclude .git --exclude __pycache__ --exclude wheels --exclude build \
  /mnt/c/path/to/halo-harness/ ~/halo-harness-wt/ \
  && cd ~/halo-harness-wt && source ~/halo-harness-wt-venv/bin/activate \
  && python3 tests/run_all.py && python3 test_bridge.py && python3 test_tui.py'
```

```sh
# Kali (from Git Bash, over SSH; tar avoids the same filesystem-sharing quirks):
tar --exclude=.git --exclude=__pycache__ --exclude=wheels --exclude=build -czf - . \
  | ssh user@<host> 'rm -rf ~/halo-harness-wt && mkdir -p ~/halo-harness-wt && tar -xzf - -C ~/halo-harness-wt'
ssh user@<host> 'export PATH="$HOME/.local/bin:$HOME/bin:$PATH"; ulimit -n 4096; \
  cd ~/halo-harness-wt && source ~/halo-harness-wt-venv/bin/activate && \
  python3 tests/run_all.py && python3 test_bridge.py && python3 test_tui.py'
```

Both recipes need a one-time venv (`python3 -m venv ~/halo-harness-wt-venv &&
~/halo-harness-wt-venv/bin/pip install -e ~/halo-harness-wt`) created once
before the first run. `test_tui.py` regenerates
`docs/harness/tui-snapshots/*.svg` on every run (normalized, not
byte-diffed -- box-drawing/font metrics legitimately differ by terminal).

### The Chrome tier on Linux

`find_chrome()` (`tests/helpers/chrome_driver.py`) takes `HALO_CHROME`
first, then `google-chrome`, `google-chrome-stable`, `chromium`,
`chromium-browser` or `chrome` on PATH. A `HALO_CHROME` that is set is used
or nothing: a path, or a bare command name found on PATH (`chromium`); one
that names no browser is an error naming the variable and its value, never
a fall-back to the installed Chrome (3.6.0.1). `tests/run_all.py` clears every
`HALO_*` variable before the run except `HALO_CHROME` (3.2.1.0 R5), so on
a box whose Chromium is not on PATH you name it there:

```sh
# Kali / Debian: the distro's Chromium on PATH is enough
sudo apt install chromium
python3 tests/run_all.py --tier full < /dev/null

# WSL Ubuntu with no sudo: Playwright's Chromium, and the libraries it lacks
# from .debs unpacked (dpkg -x) under ~/chromelibs/root
export HALO_CHROME=$HOME/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome
export LD_LIBRARY_PATH=$HOME/chromelibs/root/usr/lib/x86_64-linux-gnu:$HOME/chromelibs/root/usr/lib/x86_64-linux-gnu/nss
python3 tests/run_all.py --tier full < /dev/null
```

A Chrome module on a box with no Chrome is skipped ("no Chrome found"), so
read the RESULT line's skipped count, not only the exit code: `0 skipped`
means every Chrome module ran. As root (a Kali root shell, a container)
Chrome will not start with its sandbox on ("Running as root without
--no-sandbox is not supported"), so every Chrome the suite and
`tools/capture_screens.py` start adds `--no-sandbox` when `os.geteuid() ==
0`, and only then (`chrome_driver.headless_flags()`). Run the suite as a
normal user all the same: a run as root leaves root-owned files in the
checkout and the scratch root.

What WSL is a twin for, and what it is not: WSL Ubuntu runs the Linux code
paths the way Kali and the CI runner do (bash and `/bin/sh`, POSIX paths,
`fcntl` locks, AF_UNIX sockets, the wizard's Linux-fixes step when `rg` is
not on PATH). Its browser and its clock are its own. Chrome for Testing
there shows a 1500x757 viewport at `--window-size=1500,900` (Windows Chrome:
1484x805), with wider fonts, so an element near the bottom of a panel or a
dialog can sit below the fold, and its pointer paths differ from the
runner's. A driver scrolls its target into view before it clicks, and where
the pointer path itself is lost it tries the pointer first and then the
element (`<step>_by: "element"` in its JSON line). WSL2's wall clock steps
back about a second at times; a timer that compares `Date.now()` with a
stored time must not assume its deadline has passed when it fires (Studio's
`useRecent` re-arms). A red on WSL is a red to look at; a green there is not
a green on the runner, which the release gate reads. On WSL (24 cores) the
full tier takes about 7 minutes (57 modules) and the fast tier about 31
(556 modules; ten of those minutes are one governor test that waits on a
socket timeout, as on Windows).

## Live and real-binary checks

The three suites above are fully hermetic (mocks only). A few things can
only be verified for real: the `ant:`/Databricks Claude passthrough routes
(`HALO_LIVE=1 python -m tests.live.test_passthrough`, never auto-run), the
real-`claude`-binary interop and ripgrep-backend tests already in the
ordinary suites (they SKIP cleanly without their one prerequisite, and
simply stop skipping on a box that has it), and a manual Playwright
screenshot round trip. See `docs/harness/LIVE-CHECKS.md` for the full
runbook (what to run, where, and what to expect back).

## realcheck: Halo driven the way a person drives it (3.6.0.0 R11)

Every bug the owner hit in one week of 3.5/3.6 (a launch that spins, a Studio left running overnight, a beep at
start, a theme that did not apply, an update that broke the install, a helper burning a core) passed the unit suites.
`scripts/realcheck.py` starts the real `halo` -- this checkout (`python -m halo_harness`), or with `--installed` the
`halo` on PATH -- as separate processes, in a terminal of their own where a person has one (a pty on Linux and macOS,
a pseudoconsole on Windows), in a scratch home and project, and judges what a person would see.

```
python scripts/realcheck.py                  # every step; exit 0 only when none failed
python scripts/realcheck.py --list           # the steps and their budgets
python scripts/realcheck.py --only closing no-reuse --json out.json
python scripts/realcheck.py --real-local ol:qwen3:1.7b@http://<host>:11434   # step 8 on a real Ollama too
python scripts/realcheck.py --browser none   # on your own machine: the eight browser steps SKIP, by name
python scripts/realcheck.py --browser chromium   # or a path: a separate browser for the Studio steps
python scripts/realcheck.py --name-the-end   # CI: one line saying how the checker itself ended, if not by its own exit
```

The eight steps that open a browser (`studio`, `session-map`, `auto-groups`, `auto-ready-lines`, `live-scene`, `made-at-once`, `browser`, `idle-cpu`) drive it headless with a throw-away profile
(`tests/helpers/cdp.py`): never your own Chrome profile, never a window on the desktop. By default they use
`HALO_CHROME`, else an installed Chrome. `--browser` (or the `REALCHECK_BROWSER` environment variable) changes that:
a path or a command name on PATH is the browser they use, and one that names nothing FAILs each of them saying so;
`none` makes each of them a SKIP that names the switch, before any `halo` starts (counted in the skipped total).

One line per step: name, PASS / FAIL / SKIP, seconds, and on FAIL what a person would have seen (`--json` keeps the
evidence: times, bytes, excerpts, the process list). Each step has a time budget; over it is a FAIL. The steps:
`starts` (--version / --help in 2 s, --help names every command cli.py runs), `first-run` (`halo init` in a fresh
home: the address in 2 s, the page in 2 s more, Setup's first read in 5 s, no BEL, instrument in the terminal and the
page), `theme` (`halo config set theme paper` is what the terminal's first frame and the page draw), `question`
(`halo -p` in 5 s; the request's bytes against the day-one size + 10%, `REQUEST_BYTES` in steps_a.py), `turn` (Read,
a sub-agent and the Workflow tool, from the session's own log), `copy-drag` (3.6.0.6, a session in a terminal gives
two answers; the terminal's own mouse sequences drag over words of the first; on release (a second drag too), and again on Ctrl+C, the
clipboard holds exactly those words, and after a click Ctrl+C holds the last answer; the clipboard is a small program
of the step's own, named as the system's clipboard program is, first on halo's PATH, that writes what it is given
into the scratch home; on Windows a second one of the same name lies in the folder halo runs in and must never be
started; no browser), `path-click` (3.6.0.39, a session in a terminal 400 columns wide gets one turn naming the full
path of `a folder/note one.txt`, `src/app.py:12`, `report.md` and `nofile.md`; each is clicked with the terminal's
own mouse bytes. On Linux stand-ins named `gdbus` and `xdg-open`, first on halo's PATH with a made-up session bus,
write down each run: `src/app.py:12` and `report.md` each ask the file manager over the bus (`ShowItems`) for that
file; with the bus stand-in failing, the full path opens `a folder` through `xdg-open`. On macOS and Windows, with
`HALO_NO_BROWSER=1`, the two clicks each put the no-window line on the screen: the click found the file and reached
the file manager's door. On all three `nofile.md` runs nothing and says nothing, the browser stand-in is never
asked, and nothing is left), `studio` (headless Chrome through every section: drawn
in 5 s, no failed /api call, no console error, `hold_still`, two early choices, one prompt from the Prompt panel;
SKIP without Chrome), `prompt` (3.6.0.2, one prompt in two views: its own Studio and a session in a terminal; a
prompt sent the way Studio's Prompt sends it shows once in the terminal, `/model` sent from Studio switches the model,
a permission ask answered from Studio reads `Answered in Studio: Allow` and the key that closes the card sends nothing,
a `!echo` line sent from Studio (3.6.0.12) runs in the terminal's session -- its Bash card on the terminal, one tool
row on Studio's feed, no model turn --, no user or host name in the session's log or on the screen, and after `/clear`
the new row's `follows` names the old id; each of its six asserts is reported alone), `session-map` (the owner's sentence, 3.6.0.2: a workflow asked for in a terminal session
gives one Builder card that says what it builds, Studio's Live button shows `new` within 5 s without opening
anything, the drawer draws the new map down and marked, Agents opens on Live, the next question's request carries
the facts note, two more turns leave the drawer as it was; each of its six asserts is reported alone), `auto-groups` (3.6.0.5, Auto's own groups: a session on Auto in a terminal, five replies of the fake model, drawn as four named, coloured groups in Session's Live drawer and in Agents -> Live; before any call no page uses the default's old name; `/status` says Auto; every helper says "Why this model:" where a person reads it, a helper of an open group in its hover, a helper of a folded group (all done: it folds to its head) in its group's card with its row chosen; each of its eight asserts is reported alone), `auto-ready-lines` (3.6.0.5, the true lines: in a home with one workflow of its own, a build on Auto asked for in a terminal session gives one card with no map, the folded card and Studio's head say the workflow and its agent are ready in this session now, `crew.map` is unchanged, and "use it now" draws the workflow as a group in the drawer; each of its six asserts is reported alone), `live-scene` (3.6.0.14, the drawing of a running session on Auto as a person sees it: a real session in a terminal hands out seven helpers of the fake model; it reads the order the page drew the groups in and first waits for the writer's all-done group to fold to its head; in Agents -> Live their words for what each does now, the heads (a cost as the page writes it: "$0.0024", "<$0.0001"), main's turn line, the slot naming the group that waits on you (below the view the down form, above it the up form) with its tail; in Session's drawer at its narrowest, with the pointer resting on a box of the drawing, nothing moves and a long tool's name reads "a tool · {s}" until the pointer leaves, then grows the box once; the task is typed only once the terminal said "mcp: 1 server(s) connected", and the helper is given the server's tool at once (`alwaysLoad`) with ToolSearch and the tool runs; at most four rings, none out of view, under the pointer or under the open box; the box opens in place from its own corner with nothing else moving, its Pause still, Pause then reads "Resume" and a second press "Pause"; in Session's drawer a box opened over another group's helper that ends keeps that helper from ringing; with reduced motion nothing unfolds and nothing rings; each of its asserts is reported alone; 3.6.0.14 and 3.6.0.15 ran it only when named, `--only live-scene`, while the two faults it found in the product (Session's drawer head grew under a resting pointer; on Windows a helper started before its MCP server connected) were open; they were repaired in 3.6.0.15, and since 3.6.0.16 it runs in every plain run, and so in CI on the three systems), `made-at-once` (3.6.0.15, a pick acts in the running session: a session on Auto in a terminal hands the built-in Judge a task; in Session's drawer its box opens, MODEL's "Change" opens the block, the picker's Refresh fills a fresh home's list and a pick of the step's second model makes `judge`; main is told once that it can start `judge` now, and starts `judge` on the picked model; Undo reads "Taken back: judge is gone." and main is told "[Halo] Taken back: judge can no longer be started in this session." once; an agent `sorter` saved in Agents' form reaches the same session, main told once; nothing left; it runs in every run), `browser` (3.6.0.6, Halo's own Browser tool on this system's installed browser: a real `halo -p` in a home whose `browser.profile` is `clean`, the fake model calling Browser open on a page the step serves on 127.0.0.1, click, screenshot, close: the reply carries the page's text after the click, a PNG is in the session's attachments folder, no process of the browser's tree listens on a socket, and after halo ended no process and no profile folder is left; first the same with halo ended hard in the middle: the browser is gone 5 s later), `plan` (3.6.0.28, Plan a project with no browser: a real `halo studio`, the planner's model set with `halo config set`, the fake model answering the planner's calls; a start brings the first round and the plan's files into the trusted project; an answer whose call the fake holds, and Studio killed hard in it: nothing left 5 s later; Studio started again shows the same plan at the same question with the answers kept, the files there, no `.tmp`, the killed call counted once, and Ask again brings the next round; since 3.6.0.29 Enough then finishes the plan, its workflow is set up with no model call, applied through the builder's own Apply, named by `halo workflows list`, run once on the fake model with its first request naming the plan's plan.md, and its Undo removes the file), `packs` (the shipped doc-review pack from the tree), `local` (`halo local ps|warm|unload` on a
fake Ollama named as another machine; one load for a one-shot, none for the next), `update` (`halo update --check`
online, offline and on the stable channel, in plain words), `closing` (seven launches -- a session, `halo init`,
`halo studio`, a one-shot mid-turn, a sub-agent mid-run, a session with an MCP server, a managed local model server
-- each ended by Ctrl+C, by its terminal closing and by a hard kill: 5 s later nothing started under that launch's
home may be alive), `no-reuse` (a second `halo init` starts its own Studio), `idle-cpu` (a session on Auto in a terminal hands one piece of work out; Studio's page opens Agents -> Live on it, opens the helper's box in place and closes it; then 60 s idle: Halo's processes together under 5% of one core, and the page's interval timers as many as before: the drawing and the box add none).

How it stays off the machine's own Halo: each launch gets its own folder under one scratch root (HOME, USERPROFILE,
APPDATA, XDG_*, TMP and BRIDGE_TEST_HOME all inside it); Halo's, the providers' and Claude Code's variables of the
shell are not passed; model calls go to the suite's fake provider (`BRIDGE_OPENROUTER_BASE_URL`, a made-up key) and
Ollama calls to a dead port or the suite's load-counting fake; the "browser" is a program in BROWSER that writes the
URL down. The process scan (`scripts/realcheck/procs.py`: /proc, `ps -E`, or the Windows process list and each
process's PEB) matches only a process whose command line or environment names that folder, one carrying a HALO_OWNER
value one of those carries, or a child of one; only those are ever ended, by pid, after their start time is checked.
No kill by name. Its own machinery is tested in `tests/test_realcheck.py` against stand-in commands.

Ctrl+C on Windows: a process started with CREATE_NEW_PROCESS_GROUP (how a CI runner starts a step) carries "ignore
Ctrl+C" and passes it to every child, which a person's terminal never does. The script clears it on itself before a
launch (`winproc.clear_own_ignore_ctrl_c`) and first asks the host (`term.ctrl_c_probe`): a typed Ctrl+C, else the
console's CTRL_C_EVENT; when neither reaches a test child, the closing table says "Ctrl+C is not deliverable on this
host" and those rows send Ctrl+Break instead, never passing that off as a Ctrl+C result.

CI: the `realcheck (linux|macos|windows)` jobs in suites.yml run it on pushes to master and rc/** and on pull
requests, the table in the job summary and the JSON as the `realcheck-<os>-<checkout|installed>` artifact. The
`realcheck (<os>, installed)` legs build the wheel, install it into a fresh virtualenv and drive that `halo`
(`--installed`), so a fault only an installed launcher shows can fail them; on Windows that leg also runs
`tests/test_closing.py` with the virtualenv's python (a launcher, unlike setup-python's interpreter). Since 3.6.0.0 all six
legs block: a red one fails the run, and `scripts/release.py` refuses a release unless every leg is green on the exact
commit (only `--emergency-skip-realcheck-gate` leaves them out, and says so). The 3.6.0.0 rounds that a FAIL was once "expected until" (R10, R12, R13) are all in, so no step
carries that tag any more (`tests/test_realcheck.py` checks it): every FAIL is a product bug, say what a person saw and
how to reproduce it. A closing row names every distinct program that was left, not only the first.

## The briefs/review/acceptance workflow

`docs/harness/` is this project's own build history, not user
documentation -- `docs/harness/README.md` indexes it. Each milestone (an
`H<n>-brief.md` or `U<n>-brief.md`) states scope and constraints *before*
the work; a `review-findings-*.md` is an independent bug-hunt pass over one
or more milestones afterward, each finding severity-tagged with a file:line,
a failure scenario, and a fix; an `ACCEPTANCE-<date>.md` is the
cross-platform (Windows/WSL/Kali) verification record for a batch of
milestones, with real command output. A new milestone's own brief is the
right place to record *why* a design decision was made -- this docs/
directory (the one you're reading) explains *what the code does now*, and
should never need to repeat that reasoning; when the two would say the same
thing, this docs/ directory wins on current behavior and the brief is left
as the historical record of intent.

## How to add a tool

1. Subclass `halo_harness.tools.base.Tool`: set `name`/`description`/
   `input_schema` (together, the exact Anthropic tool definition sent on
   the wire), implement `run(self, input: dict, ctx: ToolContext) ->
   ToolResult`, and optionally override `summary()` (a one-line card
   header) and `permission_content()` (what a permission rule matches
   against -- a path, a command, a URL; defaults to `""`).
2. Add it to `tools/registry.py::default_tools()` (guard a
   platform-specific tool, e.g. `PowerShellTool`, behind `sys.platform`
   inside that function, imported lazily so the other platform never even
   imports the module). A tool that should exist only for certain
   providers (`WebSearchTool` is only registered for an OpenRouter-backed
   session, not unconditionally) is added at session-construction time
   instead -- `default_tools()` is for every-session built-ins.
3. `ToolContext` carries everything a `run()` might need (cwd, the
   session's read-cache, an abort event, background-job registry, MCP
   manager, permission engine, ...) -- add a new field there, with a
   `None`/safe default, rather than smuggling state through a global.
4. Never raise out of `run()` for an ordinary failure -- return
   `ToolResult(content=<message>, is_error=True)`; `ToolRegistry.dispatch()`
   catches an actual exception anyway and turns it into an error result,
   but a clear, quoted message the model can act on is always better than
   a traceback string.
5. Add a `tests/test_tools_<name>.py` following the existing
   `tests/helpers/runner.py` pattern (see `tests/test_tools_read.py` for a
   simple example, `tests/test_tools_bash.py` for one with subprocess
   mocking).

## How to add a provider family

Request-shaping is entirely data-driven (`providers/model_table.json`),
never a per-model code branch:

1. Add a row under the right host (`"openrouter"` or `"databricks"`) keyed
   by the exact upstream model id, with whatever fields differ from the
   family default (`docs/MODELS.md` lists every field
   `providers/profiles.py::ProviderProfile` understands). Leave a field out
   entirely to inherit the coarse family default
   (`providers/profiles.py::_fallback_family_defaults`, or a family's own
   default in `resolve_profile`) -- most rows only need 3-5 fields.
2. If the family is genuinely new (not `claude`/`deepseek`/`kimi`/`glm`/
   `qwen`/`gemini`/`grok`/`minimax`/`gpt`), add a substring match to
   `providers/profiles.py::model_family()` first.
3. Add per-family system-prompt notation to `providers/prompt.py`'s
   `_FAMILY_NOTATION` table if the model needs specific tool-calling
   guidance (most open-weight families do -- see the existing Kimi entry,
   adapted from OpenCode's own).
4. If the model needs a genuinely new *mechanism* (not just a data value --
   a new `reasoning_replay`/`tool_id_format` shape), that logic lives in
   `providers/hooks.py` (reasoning replay/tool-id normalization/leak
   parsing), keyed off the same field names `model_table.json` rows set.
5. Add a `tests/test_profiles.py`-style row test asserting
   `resolve_profile()` produces what you expect for the new id.

## How to add a slash command

- **A user-authored one needs no code at all**: drop a `.md` file in
  `.claude/commands/` (project) or `~/.claude/commands/` (user) -- the
  filename (minus `.md`) is the invocation. See `docs/SLASH-COMMANDS.md`
  for the `$ARGUMENTS`/`` !`cmd` ``/`@path` body-expansion pipeline every
  custom command and skill shares.
- **A new built-in** goes in `halo_harness/commands/builtins.py`: write a
  `_cmd_<name>(args: str, facade: HeadlessFacade) -> str` function (the
  `HeadlessFacade` is a read-only view of session state -- see its own
  docstring for every field available), then add `"<name>": (kind,
  description, argument_hint, _cmd_<name>)` to `_BUILTIN_SPECS`. `kind` is
  `"core"` (works identically headless and in the TUI), `"ui"` (the
  headless version prints an honest "needs the interactive TUI" string;
  give it *real* interactive behavior by adding a handler to
  `halo_harness/tui/slash.py`'s own dispatch dict in `handle_slash`), or
  `"prompt"` (the returned string becomes the turn's actual prompt, not
  printed directly -- see `/init`).
- Add the new command's section to `docs/SLASH-COMMANDS.md`
  (`tests/test_docs_slash_commands.py` fails the suite otherwise).

## How to add a `doctor` check

Add a `_check_<name>() -> str` (or `-> Optional[str]` if it only sometimes
applies, e.g. only inside tmux) function to `halo_harness/doctor.py`
returning one line built with the module's own `OK`/`WARN`/`MISSING`
constants -- use `_fix(line, cmd=...)` or `_fix(line, see=...)` to attach
the exact fix command/reference a `WARN`/`MISSING` line always ends with.
Register it with a stable id in `_check_entries()`'s list (the id is what
`doctor --json` and `halo init`'s own summary key off -- never
reuse or reorder an existing id). Never let a check raise: wrap anything
that touches the network/filesystem/a subprocess in its own `try/except`
and degrade to a `WARN` naming what went wrong, since one bad check must
never take down the rest of `doctor`.

## Studio UI

Halo Studio's shell is a React + Vite + TypeScript app in
`halo_harness/studio/ui/` (React and React DOM are its only runtime
dependencies; every version is pinned exactly in `package.json` and
`package-lock.json`). Its built bundle is **committed** under
`halo_harness/studio/static/dist/` (`index.html`, `studio.js`,
`studio.css`), so `uv tool install` and `pip install` need no node at all.
Every section is React (3.0.7.0 R2 removed the classic plain-JS page,
`static/legacy/`); a checkout with no build answers `/` with one line
saying how to build it.

```sh
cd halo_harness/studio/ui
npm ci                                   # node 22 (.nvmrc); node_modules/ is never committed
halo studio --no-open --port 8765        # in another shell: the API the dev server talks to
HALO_STUDIO_PORT=8765 npm run dev        # http://127.0.0.1:5173/#t=<token from the line above>
npm run build                            # typecheck, then write ../static/dist
```

`npm run dev` proxies `/api` to that Studio
and drops the `Origin` header, so Studio's guard accepts the dev page; the
token is the `#t=` value `halo studio` printed. **Every UI change commits
the rebuilt `static/dist` with it.** The build is deterministic (same
sources, same bytes on Windows and Linux, node 22 or 24), and the CI job
`studio-ui` in `.github/workflows/suites.yml` runs `npm ci`, `npm run
build`, then `git diff --exit-code -- halo_harness/studio/static/dist`:
a stale or hand-edited dist fails it. The same job runs
`tests/test_studio_dist.py` (no remote URL in the dist, the routes, the
250-line cap on every `ui/src` file, the dependency list). After it, the
same job runs every test module that uses `tests/helpers/node_ts.py` (the
node halves of the pure-rule tests: layout, truth sentences, the session
pick, the prompt's words) with `HALO_NODE_TS_REQUIRED=1`: a node half that
cannot run (no node, no TypeScript) FAILS there instead of being skipped.
Elsewhere such a half skips and says why. The Python jobs stay node-free.

Where things go: a section is one entry in `ui/src/routes/index.tsx` (its
id, title, `Alt+N` key and default `PanelSpec[]`); a panel is a
`PanelSpec` with a `glance` face, an optional `detail` face and
`settings`, laid out by `lib/workspace/`; state lives in `lib/store.ts`
(`useStore(studio, selector)`); the live feed is `lib/events.ts`
(`onEvent(kind, fn)`); colours, motion and type come from
`styles/tokens.css` and `styles/motion.css` -- add no raw colours. A
section may also give a `rail` block (Orchestra: its runs) and a
`view` drawn instead of the bare workspace (Orchestra: the Start view until a
run is open); a PanelSpec may carry `about` (one line) and `help` (a few
lines) and is `collapsed` (a strip) or `optional` (added by the palette)
in the default arrangement.

### A slow box

GitHub's runners are slower than any box here, and a Studio check can pass
on every box and fail there because the page sees its answers in another
order. `HALO_STUDIO_SLOW_MS=<ms>` makes Studio's server hold every API
answer that many ms after the handler ran (a write is on disk, the page
hears of it late) and write every live-feed frame that many ms after it
came (`studio/server.py` `slow_ms_from_env`, `studio/events_sse.py`), so a
test reproduces the runner's order of events here first, then pins the fix.
It is a test flag: never set it outside tests. `tools/capture_studio.py`
`serve(slow_ms=...)` takes it (None passes the variable through), the
Studio rig's server reads it, and `chrome_driver.driver_env` scrubs `HALO_*`,
so a test puts it back in the driver's environment itself.
(3.6.0.0 R5: `tests/test_studio_slow_box.py` went with the Roles canvas and Live it ran on; set the
variable on any Chrome driver to see the runner's order.)

```sh
HALO_STUDIO_SLOW_MS=800 BRIDGE_TEST_NO_BACKGROUND_NET=1 python -m tests.test_studio_map
```

### Flake rules

The 3.3.8.0 candidate went through five CI heads in one day with no product bug: every red was one of these
classes, and `tests/test_flake_rules.py` (fast tier, about a second) fails on each with the file:line and the fix.

1. A host audit wait names the op (`rig.audited_op(op, n)`, `rig.audit_rows(n, op=, path=)`) or a baseline plus k
   (`audited(before + k)`), never `audited(<literal>)`: `audited(n)` counts every request, the pair and views too.
2. A test module reads the host audit only through those waits (a `before = len(read_audit(...))` baseline aside):
   the audit line lands after the reply.
3. A Chrome driver never reads a list with `c.js(` right after the click that starts a job (`-run]`, `-go]`,
   `-apply]`, `-bench]`, `-yes]`): it waits with `c.wait(` for the count it asserts.
4. A fake clock in a test that builds a rig stays ahead of the real one (the helper that does the date arithmetic
   compares with `time.time()`, as `tests/test_host_refresh.at` does) or is an epoch far from today.
5. Rows listed newest first by an `at` / `ts` / `started` stamp alone break the tie (`halo_harness.newest_first`):
   rows of one millisecond keep file order, the older first.
6. A driver reads every verdict before the step that changes its inputs. Not lintable in general; the one known
   case is pinned (`studio_pool_watch.py` yields bench, bundles, findings, adviser).

**A Chrome driver retries once, in the open.** When a driver run ends `failed` on a step's `TimeoutError` (not an
assertion, not a setup error), `chrome_driver.Driver.main` runs the whole session once more in a fresh process with a
fresh home (`tests/helpers/driver_retry.py`) and prints the second result with `"retried": "<the first failure>"`.
The modules read it through `tests/helpers/driver_got.py`, and the runner's line says it: `[PASS] test_x (12.3s)
(driver retried once: bench: TimeoutError: waited 20s for: ...)`; the CI job summary counts them (`grep retried`).
A second timeout fails as it would have. `HALO_DRIVER_NO_RETRY=1` turns it off, so a local red stays red.

### The fake speech engine (3.3.9.0 R1)

`HALO_VOICE_ENGINE=fake` makes the speech server's engine seam (`halo_harness/voice/engines.py`) load the fake engine
(`voice/engine_fake.py`): a fixed transcript for any audio, a 440 Hz sine of `HALO_VOICE_FAKE_MS` (500) ms per
sentence, `HALO_VOICE_FAKE_LOAD_S` to slow its load, `HALO_VOICE_FAKE_FAIL=1` to fail it, `HALO_VOICE_FAKE_DEVICES=
cpu,cuda` for the devices it reports. It is a test flag: never set it outside tests. The tests never install the
`voice` extra and never import a real engine; `huggingface.voice_server_cmd` points `halo local serve --stt | --tts` at
`tests/helpers/fake_voice_server.py` (the real server with the fake engine), the way `huggingface.llama_server_bin`
points at `fake_llama_server.py`, and `tests/helpers/voice_files.put` writes a speech model's files as a few bytes.

### The fake engine (3.3.13.0)

`huggingface.engine_bins.<id>` = [python, `tests/helpers/fake_engine.py`, `<id>`] (tests/helpers/engine_home.EngineHome)
stands in for every engine of the descriptor table (halo_harness/engines/descriptors.py): `--version` (the engine's own
line), the managed start the descriptor names (127.0.0.1 only, whatever `--host` says: `/health`, `/v1/models` with the
descriptor's `owned_by` or `meta.n_ctx` rows (the /health-detected shape), `/metrics` with `FAKE_ENGINE_WAITING`, chat completions with
`usage` after 30 ms, a key from the environment, `--api-key-file` or `--api-key-env` guarding every route but
`/health`), and a supervised engine's `launch --plan` (`FAKE_ENGINE_DOWNLOAD_GB`), `launch ... --no-tui` (the server
in a process of its own, the "Engine log" line), `launch --status` and `launch --stop --preset NAME`.
Since 3.6.0.51 it is `horizonkv` too: `info` prints `hkv info`'s lines, and `serve` runs a child process of its own
(as `hkv serve` runs mlx-lm's server) that writes its pid to `<FAKE_ENGINE_STATE>/hkv-child.pid` (`h.hkv_child()`),
lists models as mlx-lm's `/v1/models` does and records the model of each chat request in `hkv-asked`.
`FAKE_ENGINE_LOAD_S`, `FAKE_ENGINE_EXIT`; every argv it is given lands in `<FAKE_ENGINE_STATE>/argv` (`h.argv()`), a
scratch folder that also holds the supervisor's state; the rig's exit stops every server it started. Its lines are
`tests/helpers/engine_lines.py`'s, written from each engine's source and unverified against a live run; `SAMPLES` pins
what each descriptor's patterns make of them. `engines/adapter.SEAMS` (`run`, `which`, `os`, `machine`, `wsl`) answers
the program, PATH and the platform for a test; `EngineHome` points `HF_HUB_CACHE` at a scratch folder (`h.cached(repo)`).

### The fake audio (3.3.9.0 R2)

`HALO_VOICE_AUDIO=fake` makes `voice/audio.py`'s `Audio.open` return `voice/audio_fake.FakeAudio`: no device is opened;
`feed(pcm)` is what the microphone hears (cut into 32 ms frames), `captured` holds every chunk played, `hold=True`
keeps `play()` speaking until `release()` or a barge-in's `stop_output()` (which stamps the test's clock), and
`HALO_VOICE_FAKE_INPUTS` / `HALO_VOICE_FAKE_OUTPUTS` name the devices `halo voice devices` lists (empty: none).
With `HALO_VOICE_ENGINE=fake` the VAD is the fake too (any frame above the level gate's floor is speech). The loop's
tests (`tests/helpers/voice_rig.py`) drive a real `Controller` over a real `Session` whose model replies are scripted
on the mock upstream, R1's speech routes in process on 127.0.0.1:0, and a fake clock through `VoiceLoop(clock=)`; a
wait is a condition re-checked at each event the session's sink carries, never a sleep. Never set either flag outside
tests, and never install the `voice` extra into the test venv.

### The fake microphone in Chrome (3.3.9.0 R3)

Local -> Voice's Talk records with the browser's `getUserMedia`. Its driver (`tests/helpers/studio_voice.py`) launches
headless Chrome with **Chrome's fake media device** -- `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream
--use-file-for-fake-audio-capture=<a tone WAV it writes>` (and `--autoplay-policy=no-user-gesture-required`) -- through
`tests/helpers/chrome_driver.EXTRA_FLAGS`, which only that driver sets, in its own process: every other Chrome here
starts with the usual flags, and no Chrome opens a real microphone. The speech servers are R1's routes with fake
engines (one in process, one through `huggingface.voice_server_cmd`), the session a real Controller with a scripted
reply behind its control socket. Dictation's driver (`tests/helpers/studio_dictate.py`, 3.6.0.51) starts Chrome with
the same flags over the Prompt panel's rig (`tests/helpers/prompt_rig.py`) and one stand-in stt server in process.
The voice door's tests (`tests/helpers/voice_door_rig.DoorRig`) put the same speech
servers behind `host_act_rig.PeerRig`'s host as its `servers` reader and register the session in the host's home.

## Docs: the map and the split docs

[docs/README.md](README.md) is the map: every doc, under the task it serves,
with the same "Read this when ..." line the doc opens with
(`tests/test_docs_map.py` holds the two together). A new doc gets that
line under its title and one line in the map. A doc that grows past a few
hundred lines is split by task with `python tools/split_doc.py PLAN.json`
(the plan names each part's file, title, "Read this when" line and the line
it starts at): the original file stays as the short entry page with a
"## The parts" table, every part is at most 400 lines, and every
`DOC.md#anchor` link in README.md and docs/ follows its heading into the
part. A test that reads a split doc reads `tests/helpers/doc_parts.py`'s
`doc_text("DOC.md")` (the entry page and every part).

## Coding rules

- **OS-neutral by default**: `halo_harness/config/paths.py` is the one place that knows about Windows vs. POSIX
  home-directory shapes, Git Bash vs. `/bin/bash`, drive letters, etc. -- a new module goes through it (`home()`,
  `git_bash()`, `to_posix()`/`from_posix()`) rather than hardcoding a separator or a shell. A Windows-only or
  POSIX-only code path is guarded by `sys.platform`/`os.name`, imported lazily so the other platform never pays for
  (or crashes on) an import that assumes a binary/module that doesn't exist there.
- **No secrets in a child process's environment**: any subprocess this harness spawns (Bash, PowerShell, an MCP stdio
  server, a hook, the connectors bridge's `claude` subprocess) gets `providers/config.py::tool_child_env()` (strips the
  env-file's own keys plus the fixed provider-secret list) or, for a `claude` child,
  `mcp/claude_process.py::claude_child_env()` (additionally strips every `ANTHROPIC_*`/`CLAUDE_CODE_*`/`CLAUDE*`
  variable) -- never a raw `os.environ` passthrough.
- **Never write a Claude Code file** outside the one documented exception (`halo mcp add`/`add-json`/`remove` writing
  `~/.claude.json`'s `mcpServers` keys, byte-compatible with what `claude mcp add` itself writes) -- see
  `docs/CONFIG.md`'s "What is never written" section. A new feature that wants to persist something belongs in
  `~/.halo/config.json` (via `halo_harness.theme.get_config_value`/`set_config_value`, which supports dotted paths).
- **No safety/refusal/classifier logic, anywhere** -- this is a deliberate,
  repeatedly-reaffirmed project decision (see `docs/ARCHITECTURE.md`'s
  Permissions section), not an oversight to "fix" later. A permission
  decision is grammar and mode only; a hook is entirely the user's own
  gate.
- **`≤ 250 lines per Write/Edit tool call` is a worker-process rule for
  whoever is editing this repo with an AI coding agent, not a repo
  convention** -- there's no file-length limit on the code itself (see
  `agent/loop.py`, over 4000 lines, because splitting the session loop
  across files would scatter one coherent state machine).
- **A module is named for its one responsibility.** When a file grows, cut
  it where its responsibilities part and name each piece for what it does
  (`design_artboards_api.py`, `coach_mission_rules.py`, `live_send.py`),
  never `*_more.py`, `*2.py`, `*_extra*.py` or `*_rest.py`
  (`tests/test_invariants.py` fails on those). `docs/ARCHITECTURE.md`'s
  "Module map" lists every module of studio/, live/, orchestra/ and team/
  and the same test checks it against the tree: a rename or a split
  updates it. 3.1.0.0 R2 re-cut the last ones: `design_api_more.py`,
  `design_api_io.py`, `design_api_turns.py`, `flow_api_io.py`,
  `live_handoff_api.py`, `orchestra/coach_more.py`,
  `coach_rules.py`, `coach_facts.py`, `team/spec_check.py`,
  `team/spec_stages.py`, and `orchestra_cli*.py` split by verb kind.
- **Line endings are LF in the repo.** `.gitattributes` starts with
  `* text=auto eol=lf` (binaries `-text`, `bin/*.cmd` CRLF), so every
  checkout is LF whatever `core.autocrlf` says. A comparison of a text file's
  bytes folds CRLF to LF on both sides first (a copy written in text mode on
  Windows is CRLF); `tests/test_line_endings.py` checks the rule, the index
  and those comparisons.
- **`tests/run_all.py`'s own hygiene guards are load-bearing**: a new test
  that constructs a real `Session`/`SessionLog` must set `BRIDGE_TEST_HOME`
  (or otherwise scope itself away from your actual `~/.halo`) --
  the suite fails the whole run if it detects a new file under your real
  session directory afterward.
