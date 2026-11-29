# The wizard interaction model

Read this when you change or add a wizard screen: the ten rules every screen follows.

**3.4.0.0: the terminal wizard's step screens left** (Setup is Studio's, [STUDIO-setup.md](STUDIO-setup.md); `halo init
--terminal` is a plain console setup, [COMMANDS-init.md](COMMANDS-init.md)). The rules below stay the interaction
model Studio's Setup pages and the terminal's list screens (`/agents`, `/teams`, the editors and views) follow; the
modules they name under `tui/dialogs/` for the wizard (`init_wizard.py`, `step_rail.py`, `setup_mode.py`,
`team_step.py`) are gone.

Halo 2.0.5 round 2c (`plans/ROADMAP.md` "ADDED 2026-10-06 ~10:05": "the
wizard stops being clunky"). Ten rules, followed by every wizard screen --
`halo init`, `halo setup`, `/setup`, `/agents`, `/teams`, every editor
(`OrgEditor`, `RolesEditor`) and every view (`AgentBioView`, `LineupView`)
they open. 3.1.1.0: bios and lineups (3.5 words, gone in 3.6) were edited in Studio; the terminal showed
them read-only and `e` opens Studio on them (see "The Team step" below).
Verified against `halo_harness/tui/dialogs/init_wizard.py`, `wizard_ux.py`,
`step_rail.py`, `autocomplete.py`, `setup_mode.py`, and `team_step.py`.

## Setup in Studio comes first (Halo 3.3.0.0)

`halo init` opens Halo Studio on its **Setup** section; the terminal wizard is
the fallback: `--terminal`, SSH, no browser. Since 3.3.1.0 Setup is the wizard
as pages: the same step rail in the same order (Providers, Local models,
Default model, Permissions, Theme, Team, Linux fixes only when the box needs
them, Check, Summary), one block per page with Back / Next, and the Summary
last with a Change jump per row. Rules 4 (the rail, Ctrl+Left / Ctrl+Right
outside a text field), 7 (focus on the content when a page opens) and 10
(Change jumps) hold there; nothing opens on its own. It writes the same files
through the same writers ([STUDIO-setup.md](STUDIO-setup.md)).

Since 3.3.3.0 Setup ends in a running halo. The Summary's last button is
**Done: start halo**: it writes `~/.halo/setup-done.json`, Studio goes to
Session, and the terminal that ran `halo init` -- which has waited with one
line on screen, "Setup is open in your browser: <url>. This terminal starts
halo when you press Done there (Ctrl+C: stop here; `halo` later starts it)."
-- prints the Summary's four lines (provider, default model, lineup -- the 3.5 word it still prints --, last
check) and starts halo as bare `halo` does, in the directory `halo init` ran
from, paired with the running Studio: after init both the terminal halo and
Studio run, and the session shows in Studio's Session section (3.3.15.0). The
wait outlasts a busy Studio (a long check); Done answers "halo is starting in
your terminal" while an init waits, and with none waiting opens a terminal
running halo itself or says "no terminal found to start halo in; run `halo`
yourself". Ctrl+C stops the wait, starts nothing and closes the Studio init
started (3.6.0.0 R10: "Stopped here: Studio closes with this command; `halo
init` opens Setup again."); `halo init --no-launch` (or `HALO_INIT_NO_LAUNCH=1`)
opens Setup and starts no halo after Done: the Studio it started runs while the
command does (Ctrl+C there closes it), and a Studio already running for this
home is used and the command returns.
The terminal wizard's Finish starts halo the same way (after the ticked
checks, and after `halo start` when that row was ticked and it succeeded); a
quit, a failed live pong or `--no-launch` starts nothing, and the paths that
start nothing end on "Start halo with `halo`; `halo studio` opens Studio
beside it ...".

| You run | What opens |
|---|---|
| `halo init` (a terminal, no `--provider` / `--yes`) | Studio on Setup (`?mode=setup&first=1`: nothing pops up, the rail's line says "set up this box"); a running Studio is reused; the terminal waits for the Summary's Done, then starts halo (3.3.3.0) |
| `halo init --no-launch` | Studio on Setup, served from this terminal until Ctrl+C (a Studio already running for this home is used and the command returns); no halo after Done, nor after the terminal wizard |
| `halo init --terminal` | the terminal wizard, as below |
| `halo init --step <key>`, `--team`, `--no-live` | the terminal wizard (they are its flags) |
| `halo init` with no browser (`HALO_NO_BROWSER`, `SSH_CONNECTION`, Linux with no `DISPLAY` / `WAYLAND_DISPLAY`, or a browser that does not take the URL) | the URL and the port-forward line `halo studio` prints, then the terminal wizard |
| `halo setup [team\|roles]`, `/setup [team\|roles]` | Setup on the Team page (`?mode=setup&block=team`); `--terminal` keeps the terminal screen |
| `halo start` with no provider | "Open Setup in Studio? [Y/n]": Enter opens Setup, `n` runs the terminal wizard |
| `halo init --provider ... --yes`, or no terminal | the console flow, unchanged |

The rules below are the terminal screens' rules; they hold for every screen
`halo init --terminal` shows.

## The 90-second version

Three words, in this order: **agent -> workflow -> map** ([AGENTS.md](AGENTS.md)).

- An **agent** is one file saying what it does, which model it runs on and which tools it may use. `coder`,
  `planner`, `reviewer`, `researcher`, `tester`, `writer` and others ship with Halo. (`halo agents`.)
- A **workflow** is steps of agents: `code`, `plan`, `research`, `review`, `media`, `test-first`, `bug-fix` and
  `idea-check` ship. (`halo workflows`.)
- A **map** connects the agents and workflows main may hand work to: `auto` (Auto, the default) and `ship-it` ship, and you can copy
  one and make it yours. (`halo maps`.)
- The **model table** names a model per role: `halo config get roles` shows it; `halo roles point <role>
  <model>` sets one.
- Your **session** runs on the map in use; with roles off, **one model for everything**, the default model you
  picked.

Three ways to pick a map:

1. **Setup** -- `halo init`, or `halo setup map` for that one page.
2. **The command line** -- `halo maps use <name>` picks the map sessions run on; `halo maps use --none` is One
   model for everything (roles off) and `halo maps use --off` the default again (roles on).
3. **Studio** -- Agents -> 3 · Map.

Bios and lineups were the 3.5 words for these; they are gone, and
[MOVING-from-3.5.md](MOVING-from-3.5.md) says what to use instead. Where a section below still names them, it
describes the 3.5 screens.

Everything below is the field-by-field reference; nothing in it changed.

## The ten rules

> 3.5: where this section names a bio, a lineup or the Team step it describes the 3.5 screens; bios and lineups are gone ([MOVING-from-3.5.md](MOVING-from-3.5.md)).

1. **Highlight is selection** for a one-of choice (default model,
   permission mode, theme, a lineup): the highlighted row IS the chosen
   one, marked with a check (`✓`); Next moves on -- no confirm button.
2. **Enter does the obvious thing** on a highlighted row: show a bio or a
   lineup (`e` there opens Studio on it), pick a picker row, use the
   highlighted lineup. Space
   toggles an on/off row. Buttons stay for the mouse, but are never the
   only path.
3. **Autocomplete inside a model field**: typing filters the enumerated
   rows in a dropdown under the field; Enter picks, Escape closes the
   dropdown (never the screen underneath it). Ctrl+P still opens the full
   picker, with its price/context/speed columns.
4. **A step rail** across the top of every step (Providers, Local models,
   Default model, Permissions, Theme, Team, Summary): the current
   step highlighted, done steps ticked. Ctrl+Left/Ctrl+Right are Back/Next
   from anywhere.
5. **Quick setup by default**: the first screen offers "Quick setup" (a
   provider key, your default model, and which lineup of agents runs your
   work -- the Team step, with the default `auto` lineup preselected since 3.1.9.0) and
   "Full setup" (every step). Quick is the highlighted default; the Summary
   names the lineup that was applied.
6. **One sentence at the top of each step**: what it decides and the
   current choice -- "Default model: `<ref>`. Enter to change."
7. **Focus lands on the content** (the list, or the first field) the
   instant a screen opens -- never on a button. The focused control and
   the highlighted row look different.
8. **At most two levels deep** (a list, then its editor). Save shows a
   one-line toast; a problem stays inline, next to the field it's about.
   Escape is always Back, and never destructive -- it never writes a
   partial/unsaved edit over a file that already had something in it.
9. **The footer reads the same everywhere**: Enter choose, Space toggle,
   Ctrl+N new, Ctrl+E edit, Del delete, Ctrl+S save, Esc back -- a screen
   that doesn't offer one of these simply doesn't show it.
10. **The Summary has "Change" jumps**: one row per step this run actually
    used, jumping straight back into it.

## The step rail

```
Providers  >  Local models  >  [Default model]  >  Permissions  >  Theme  >  Team  >  Summary
```

Current step bold+reversed, done steps prefixed with `✓` and dimmed,
steps still ahead plain. `halo init --step <key-or-number>` jumps straight
to one step (`docs/COMMANDS.md`'s own `--step STEP` row); Ctrl+Left/
Ctrl+Right walk it one step at a time from inside any step, including one
with a text field focused (both chords are priority bindings for exactly
this reason).

## Quick setup vs. Full setup

> 3.5: where this section names a bio, a lineup or the Team step it describes the 3.5 screens; bios and lineups are gone ([MOVING-from-3.5.md](MOVING-from-3.5.md)).

The very first screen of a genuine `halo init` (never a `--step .../
/setup .../halo setup ...` entry, which already knows where it's going):

| Choice | What runs | What it leaves |
|---|---|---|
| **Quick setup** (default, highlighted) | Providers -> Default model -> Team -> Summary | Whatever the Team step applied: since 3.1.9.0 the preselected row is the default `auto` lineup, which writes no `team:` and keeps roles on (main on the default model, a pool whose models are picked for each task -- `docs/ROLES.md`'s "The Auto lineup"); "One model for everything" turns roles off and clears `team:`; picking another lineup applies it and turns roles on. |
| **Full setup** | Every step: Providers, Local models, Default model, Permissions, Theme, Team, Linux fixes (Linux only, only when needed), Summary | Whatever each step's own section of this doc/`docs/AGENTS.md`/`docs/ROLES.md` says it writes. |

Nothing is ever permanently closed off by picking Quick: `halo init --step
team` (or `halo setup`/`/setup`) reaches Full setup's own steps any time
afterward.

## The Team step (rule 11)

> 3.5: this is the 3.5 Team step (a list of lineups); lineups are gone. In 3.6 Setup's page is Map (`halo setup map`) and it picks a map ([MOVING-from-3.5.md](MOVING-from-3.5.md)).

One screen, titled "Team" (Halo 2.1.0 round B1 rebuilt it; Quick setup now
includes it). Top to bottom:

- **A plain-words header** (3.1.9.0): "Halo runs the auto lineup (the
  default) unless you pick a lineup of your own: main hands each sub-task to
  an agent whose model is picked for it. A lineup gives each job (planning,
  coding, reviewing, research) its own agent and model; One model for
  everything runs every job on one."
- **A Custom roles switch** (3.0.2.0): off is one model for everything,
  on is a lineup. The switch and the list below are one choice: switching
  on highlights the first lineup (or the active one), switching off
  highlights the first row, and highlighting a lineup turns the switch on.
- **The lineup list.** The FIRST row is always **"One model for
  everything"** -- applying it writes `roles.enabled: false` and (3.1.9.0)
  clears `team:` (it used to write `team: standard`). Then every
  reachable lineup (shipped, user, project) with its role count, its
  one-line description and a scope badge. The active one carries the check
  mark; while no `team:` is set that is the `auto` row, marked "(default)",
  and a fresh install highlights it -- Next on it writes no `team:` (a
  future default follows), Next on another lineup applies it.
- **A live preview** of the highlighted row (beside the list from 100
  columns up, below it otherwise): a tree `role -> agent -> model` with the
  model's price and context window when the catalog knows them, the
  lineup's `about:` text, any warnings, and one cost line -- "Roughly $X per
  turn at these prices", or "price unknown for `<model>`" when a model has
  no price (never a blank that reads as free). For the first row it is the
  sentence "Halo uses `<default model>` for everything, including the
  sub-agents it spawns on its own, and still asks you questions when it
  needs to." `tui/dialogs/team_preview.py` (`preview_lines`, `cost_hint`)
  builds the same text for the command line.
- **Buttons**: **Use this lineup** (apply now), **Edit in Studio**
  (3.1.1.0; also Ctrl+E) and **Open Studio (Roles)**. Edit in Studio opens
  Studio on the highlighted lineup's inspector (`halo studio --edit
  lineup:<name>`): a Studio already running for this home switches its open
  page to it, else one starts in the background and opens your browser; the
  line under the buttons says which, with the URL (over SSH that URL is the
  way in). Open Studio (Roles) opens the Roles canvas the same way. Studio
  closes with the launch that started it (3.6.0.0 R10: a session, `halo
  init`, `halo studio`; a shell command that starts one holds its terminal
  while it serves) or with `halo studio --stop`
  ([PROCESSES.md](PROCESSES.md#studio-belongs-to-the-launch-that-started-it)).
  Editing lineups and
  bios happens there; the terminal shows them: Enter on a row opens the
  read-only lineup view (its `e` opens Studio too, `t` tests a row's
  model), Ctrl+N writes a new lineup and opens it in Studio, Ctrl+A lists
  the bios (Enter shows one, `e` edits it in Studio).

A plain Next applies whichever row is highlighted (rule 1) and always
writes `roles.enabled` explicitly: off for the first row, on for any
lineup. With roles off the main agent still spawns sub-agents for big
jobs and hands surveys and mechanical steps to cheaper models (the system
prompt and the Agent tool both say so). Keys: Esc back, Ctrl+Left/Ctrl+Right
step. The body scrolls, so every control is reachable at 80x24. The Summary step then names what was
applied: the lineup with one line per resolved role ("Lineup: auto (the
default; change it with `halo config set team <name>` or Studio Roles ->
Apply)" while no `team:` is set), or "One model for everything: `<model>`".

`halo init --step team` reaches it directly; `--step agents` and `--step
roles` are kept as plain aliases (so is the pre-existing `/setup roles`/
`halo setup roles`, and the new, equally-spelled `/setup team`/`halo setup
team`) -- all four land on the exact same screen.

## The Ollama tab: found servers (3.2.3.0)

The Providers step's Ollama tab (and `halo init`'s tabbed view) opens with
two buttons above the typed fields: **Find Ollama servers** asks this
machine's doors at once (`OLLAMA_HOST`, loopback on
`ollama.discover.ports`, this machine's LAN address, Docker, WSL; a few
seconds) and **Scan this network** also sweeps the network, with a
progress line ("scanning <subnet> ... N s", about 10 s). Each server found
is one row with a tick: its name, address, version and the models it
serves. A configured one is ticked and dimmed; a new one starts unticked.
Save adds the ticked new rows as `ollama.hosts` entries (never
repointing an existing host; the first entry stays the default), and the
typed fields still work for a host the scan cannot reach. When the Save
added hosts, a one-line offer follows: "Calibrate the found models now
(loads each model once; about N minutes: Enter runs it, Esc skips)".
Enter runs the calibration in a worker, one progress line per model
("qwen3:30b on gpubox: 32k fits, 65k does not (2 min 10 s)"); Esc skips
it, or once it runs closes the view while the measuring carries on in the
background as long as setup stays open, recording each model as it ends
(rule 8: Esc never undoes anything). When the measuring ends with models
that fit, the view asks "make tuned twins of the models that fit? (Enter
/ n)": Enter makes a tuned twin of each (`halo ollama tune`, one line
each), n or Esc skips. The
Local models step shows the same rows read-only above its detection
lines, which now list every local Ollama found ("Ollama at
127.0.0.1:11434: 3 models", "Ollama at 127.0.0.1:11435: 1 model, not
added"). With `--no-live` the offer is not made.

## The Summary's checks (3.2.2.0)

> 3.5: the rows that name a lineup describe the 3.5 Team step and the first-run pack, which is not yet moved to maps ([MOVING-from-3.5.md](MOVING-from-3.5.md)).

Under the lineup lines, the Summary lists the checks Halo offers after
setup, one row each: its title, then in muted text what it does, what it
costs, how long it takes and what it writes. The rows and their defaults:
**Doctor** (on), **Model catalog** (on), **Hello**, one one-turn call to
your default model (on), **Model gym, quick** (off; the models it would
run on are listed under the rows, local ones ticked: the gym does not run
cloud models) and **The guided first run** (off; `halo start`, one real
Orchestra run that rehearses your lineup on your models; 3.3.15.0: only for
a custom lineup -- on the Auto lineup the row is left out and one line says
to pick or build a lineup in Roles first). Focus lands on the rows; Space or Enter
ticks one (rule 2). Finish runs the ticked ones in order, printing each
one's title, `[OK]` or `[!!]` and its result lines on the Summary, then the
written-files lines; Finish again closes setup. With nothing ticked, or only
the guided first run, Finish closes at once; the guided first run starts
after the wizard closes, and Esc while the checks run closes setup without
it. Then, from `halo init` (3.3.3.0), halo itself starts in the same
terminal unless `--no-launch` was given. A `/setup` Summary has the first four rows. `halo check` runs the same
list from a shell (`docs/COMMANDS-init.md`).

## Autocomplete field sites (rule 3)

> 3.5: where this section names a bio, a lineup or the Team step it describes the 3.5 screens; bios and lineups are gone ([MOVING-from-3.5.md](MOVING-from-3.5.md)).

| Site | Field | Suggests |
|---|---|---|
| Role template editor (`/roles edit`) | A quick filter above the role list | Every enumerated model ref, assigned to the role currently highlighted below it |

(3.1.1.0: a bio's and a lineup's model fields are Studio's -- its model
picker table on the bio form, a model choice on a lineup card.)

Typing narrows the dropdown (prefix matches first, then substring, same
ranking `model_picker.autocomplete_suggestions` uses); Enter picks the highlighted suggestion;
Escape closes the dropdown without leaving the screen underneath it
unless the dropdown was already closed, in which case Escape does
whatever it always does there (rule 8).

## The chrome every step shares

`tui/dialogs/wizard_ux.py` (the mixin/helper deliverable 2 names):
`mark_checked` (rule 1's check mark), `focus_first` (rule 7), `one_sentence`
(rule 6), `toast` (rule 8's save confirmation), `footer_hint` (rule 9's
sentence, built only from the chords a screen actually offers).
`tui/dialogs/step_rail.py` carries the rail text and the Ctrl+Left/
Ctrl+Right chords; `tui/dialogs/autocomplete.py` carries the dropdown
widget pair. All three are plain, Textual-free-at-the-top-level helper
modules reused by every step and editor named above -- never re-
implemented per screen.

## See also

- `docs/HANDBOOK.md`'s 10-minute walkthrough for the step-by-step flow in
  prose.
- `docs/COMMANDS.md`'s `halo init`/`halo setup` sections for every flag.
- `docs/AGENTS.md` for agents, workflows and maps, and `docs/MOVING-from-3.5.md` for where bios and
  lineups went (gone in 3.6).
- `docs/ROLES.md` for `roles.enabled` and the role-table resolution chain the "One model for everything"
  state relies on.
