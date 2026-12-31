# Slash commands: themes, Studio and the TUI

Read this when you change themes, open Studio, copy, rewind or tune the TUI, run the guided first run or the checks, look up a word, or add your own commands, skills and images.

Part of [Slash commands, keys, and prompt prefixes](SLASH-COMMANDS.md), which lists every part.

## Built-in commands: themes, Studio and the TUI

### `/theme [name]`
No argument: shows the current theme and lists the ten palettes (3.3.12.0),
one line each with its posture and label, the current one marked. With a
name (`claude-dark`, `claude-light`, `holo`, `paper`, `midnight`, `ember`,
`forest`, `slate`, `dusk`, `dawn`, any with a `-daltonized`/`-ansi`
modifier), persists it to `~/.halo/config.json` -- the one `theme` key Studio
draws from too -- and (in the TUI) re-applies it live. An unknown name is one
line naming the ten. 3.3.12.0 R2: an enabled pack's palettes are listed after the ten under the pack's name and
set by their `<pack-id>/<id>` name (`/theme pack-theme/nightshade`), at once. In the TUI, Tab completes theme names. The game themes and their toggles were removed in
3.1.5.0. See the Themes section of the [handbook](HANDBOOK.md).

### `/studio` `[session|roles|design|orchestra|team|packs|setup] [url]`
Halo 3.1.4.0: bare `/studio` (or `/studio session`) opens Studio on the
session you are in: the **Session** dashboard (`Alt+1`; `?mode=session&session=<this
session's id>`), its map, activity, attention, agent and cost. `/studio
<section>` opens that section. Either way the Studio already running for this
home is focused (every open page switches), else the browser opens it, else
one is started, and one line says what happened: opened, focused, or here is
the URL. The same as `halo studio --session` from a shell.

Halo 2.1.0, modes in 3.0.2.0: the sections are `roles` and `design`;
3.0.4.0: `orchestra` too; 3.0.8.0: `team`, the team's board; 3.1.4.0: `session` (Org and Flow are gone
since 3.1.4.0; Design is the design pack's since 3.3.13.0: `/studio design--design`). Bare `/roles` is an
unchanged short form. Roles
is your lineups and agent bios as an editable graph in the browser.
`/studio url` (or `/studio <section> url`) prints the URL of the Studio
this session serves without opening a browser; over SSH, forward the port it
names and open the same URL. See [STUDIO.md](STUDIO.md).

**`/design [url]`** is not a built-in since 3.3.13.0 R2: it is the design pack's command (Halo 3.0.2.0 made it) (its `commands/design.md`, `studio: design` in the
frontmatter): opens Halo Studio on the pack's **Design** section: artboards (HTML prototypes in sandboxed frames,
renders from the ArtCraft apps), chat, comment pins, knobs, versions, variants, critique, contrast, exports and the
handoff. The same as `/studio design--design`; `/design url` prints the URL only. With the pack off, `/design` is one
line saying how to turn it on (`halo pack install design`, `halo pack enable design --grant-all`); see [the design
pack](../halo_harness/templates/packs/design/README.md).

### `/exit`, `/quit` `[TUI-only for /quit]`
`/exit` in `-p` is a no-op note (the call already ends after this turn).
`/quit` is a TUI-only alias that actually closes the app (same as `Ctrl+D`
on an empty prompt).

### `/copy [code [N]|tool|draft]` `[TUI-only]`
2.0.1 (W4c): copies text to the system clipboard with no mouse needed.
Bare `/copy` copies the last assistant reply; `/copy code` copies that
reply's last fenced code block exactly as written (`/copy code 2` for the
2nd block, counting from the top); `/copy tool` copies the last tool
call's full, untruncated output (the same text its own `o` pager shows).
Every form shows a toast naming what was copied and how many characters.
In `-p` there is no transcript or clipboard to copy to/from, so it is a
no-op note instead.

3.1.6.0: **`/copy draft` copies the chat box's unsent text.** Type it over
your draft (or after `Esc` / `Ctrl+U` cleared the box) and it copies the
draft the box held just before the command, `[Pasted text #n]`
placeholders expanded to the pasted text; a message you sent is no longer
a draft. **`Ctrl+Shift+C`** copies the whole draft in one key, wherever
focus is (many terminals keep `Ctrl+Shift+C` as their own copy key and
never pass it on; `/copy draft` works in every terminal, and `Ctrl+A` then
`Ctrl+C` in most). Drag over text to copy it; Ctrl+C copies the selection again, or the last reply when nothing is selected.
After the last reply is copied, a second `Ctrl+C` within 3 seconds asks to quit.

3.1.6.0: **after every copy the status line says exactly what landed:**
"copied N characters via xclip" (or `wl-copy`, `xsel`, `clip.exe`,
`pbcopy`). When no clipboard tool landed the line says why -- on Linux with
none on PATH: "no clipboard tool: sudo apt install xclip (or wl-clipboard
on Wayland); sent OSC 52, which <your terminal> may ignore"; over SSH:
OSC 52 is the only path to your local clipboard -- and **the text is also
saved to `~/.halo/clipboard.txt`** (only you can read it, overwritten by
the next such copy), which the line names, so the words are never lost.
The first mouse drag in the transcript or the chat box shows one hint: hold
`Shift` while dragging for the terminal's own selection.

2.0.7 (the copy-out fix): every copy also confirms WHICH mechanism
actually landed (the external-tool floor, worded as above since 3.1.6.0),
and a total failure becomes a visible error
with the fix spelled out. A transcript mouse-drag copies the SELECTED
RANGE (a grazing drag no longer copies whole widgets), a leading BOM is
stripped on paste reads, and `halo doctor`'s clipboard line states the
full write/read path verdict. **Over SSH on Linux (e.g. a Kali VM)**:
OSC 52 is the only path to your REAL local clipboard, and **tmux drops
it unless `set-clipboard` is on** -- halo detects this (`tmux set -gv
set-clipboard`) and both the copy failure and `halo doctor` name the
one-line fix: `tmux set -g set-clipboard on`, then detach and re-attach.
Without tmux, OSC 52 passes straight through SSH to Windows Terminal
and just works.

### `/rename <title>`
Sets the session's title, real in both `-p` and the TUI (no live worker
thread needed -- it's a plain index-file write).

### `/fork` `[TUI-only live switch]`
Copies the current session's log to a new session id right now, leaving
the original untouched. In `-p`, this only gives you the new id to `-r`
into afterward; the TUI additionally switches the live session to the fork
immediately.

### `/stats [--models] [--tools]`
Bare: turns/cost/per-model/per-tool counts for *this* session only (from
already-in-memory log nodes -- cheap, synchronous). `--models`/`--tools`
switch to the richer cross-session telemetry aggregation (run off the UI
thread in the TUI) documented under `halo stats` in
`docs/COMMANDS.md`.

### `/tasks` (Ctrl+T)
H8 scope A: lists every background Bash job started this session
(`run_in_background`, or a foreground command that outran its timeout),
with status and a truncated command line. Halo 2.0.2 round 3: in the
TUI, `/tasks`/Ctrl+T instead opens a full-height panel -- every
running, queued, background and finished sub-agent of this session
(a sub-agent's own descendants indented under their parent), plus the
shared task board on a second tab (`Tab` switches); Enter opens a live
transcript viewer of the highlighted agent; Ctrl+T again, or Esc,
closes it. Print mode has no panel, so it keeps the original plain-text
background-jobs listing. See `docs/SUBAGENTS.md`.

### `/plan [on|off|status]` `[TUI-only switch]`
Plan mode on or off from the prompt, or its status and plan file -- the
same switch as Shift+Tab, told to the model at its next call. The full
entry is in [Slash commands: sessions](SLASH-COMMANDS-session.md#plan-onoffstatus-tui-only-switch).

### `/workflows [list | show <ref> | test <ref>]`
Halo 3.3.16.0 R3: the workflow squares, the same lines `halo workflows`
prints: each square's contract line (`NAME · DOES · TAKES -> GIVES · band ·
depth`) with `*` on the ones this lineup enabled; `show` one square's contract,
`test` its check and a dry run of the router. The router reads what the
session's model takes from the same `takes` column `/model` shows. See
`docs/WORKFLOWS-squares.md`.

### `/whatsnew [<version>] [--since <version>] [--full]`
Halo 3.3.16.2: what this version changed, the same text `halo whatsnew`
prints -- the installed version's two-sentence summary and each `###`
heading with its first line; a version, `--full` for the whole entry,
`--since` for every entry after one. It reads the CHANGELOG entries the
package ships, so it works on an install with no repo. See
[Commands: health](COMMANDS-whatsnew.md#halo-whatsnew).

### `/orchestra [run]`
Halo 3.0.3.0: the latest Orchestra run of this folder's repo (or the run
named): its workflow steps, one row per worker lane (state, pieces sent
back, cost, holder, title) and the last run log lines. In the TUI it is a
panel like `/tasks` that refreshes when the run log grows (`r` refreshes,
Esc closes); elsewhere the same text prints. Runs start with `halo
orchestra new` and `halo orchestra run`. See `docs/ORCHESTRA.md`.

### `/rewind [step-id]` `[TUI-only]`
Restores the working tree (every file a Write/Edit/NotebookEdit touched,
shadow-copied step by step, plus every file a Bash command created or
modified in a git repo cwd -- a `git status` diff before and after the
command, both newly-untracked files and a pre-existing tracked file the
command changed) to a recorded point. In `-p`, this needs the interactive
confirmation card and is refused with a note. With no `step-id` in the
TUI, opens a picker; a `RewindCard` always confirms before touching real
files. The content from before each edit is kept, so the first edit can be
taken back: rewinding to the start of the first turn, or undoing the first
step, puts each file back to what it held before Halo changed it, and a
file first changed in a later turn goes back to what it held before that
turn. A file a step created is deleted. A tracked file that was clean
before a Bash command comes back as its last commit holds it. A rewind,
`/undo` or `/redo` writes or deletes only the files of the steps it undoes
(or re-applies), the ones its card lists; any other file is left as it is
on disk, your own edits included.

`/rewind turn N` goes back to the start of turn N. For a turn of this run
its card asks `[1] Files and conversation   [2] Cancel   [3] Files only
[4] Conversation only`: the files half undoes every step recorded since that
prompt; the conversation half takes back that prompt and everything after
it, so the next request is the one sent before it (the cost already spent
stays counted; the todo list is the one of the kept messages). It runs
between turns and is refused, with one line saying what to wait for or
stop, while a turn, a queued steer, a queued Studio turn or a background
helper is live. A turn from before a resume keeps the files-only card, which
says Studio can take its conversation back from that prompt's row. A step
rewind, `/undo` and `/redo` put back files only. Studio's Prompt panel does
the same from a prompt's row, "Rewind to here" (3.6.0.37; a session Studio
started records its edits for it too): see STUDIO-session.md.

Limits of the files half: a file over 10 MB has no
content from before its first edit (the card says
`not kept (over 10 MB): <path>`); a Bash command run outside a git repo
isn't shadow-copied at all; a file already dirty before the command that
the command modifies further isn't separately captured (the before/after
diff can't tell "still dirty" from "dirtied again"); a file the command
deleted, a rename/copy and a file git ignores aren't tracked either.

### `/undo`, `/redo` `[TUI-only]`
One step back/forward through the same shadow history `/rewind` uses;
`/undo` of the first step puts back what its files held before it.

### `/keybindings`
Prints the fully-resolved `{context: {chord: action}}` keymap (built-in
defaults merged with `~/.claude/keybindings.json`).

### `/editor` `[TUI-only]`
Halo 2.0.2 round C: the keyboard-independent twin of Ctrl+E -- opens the
current prompt draft in `$VISUAL`/`$EDITOR` exactly like the shortcut
does, so a terminal that never delivers the Ctrl+E chord to halo at all
(VS Code's integrated terminal on macOS being the reported case -- see
`docs/TROUBLESHOOTING.md`'s "a shortcut does nothing on macOS") still
has a way to reach it: typing a command always works. `$EDITOR`/
`$VISUAL` unset shows the same toast either way. In `-p`, there's no
prompt draft to edit at all; prints a note saying so.

### `/keys` `[TUI-only]`
Halo 2.0.2 round C: opens a tester dialog that shows the exact key NAME
halo's own app received for each press -- so you can tell whether halo
is receiving a shortcut at all before assuming it's broken (the
terminal may simply be eating it first). Esc leaves. A key bound to a
`priority=True` app-level shortcut (Ctrl+E, Ctrl+X, Ctrl+End) still
shows up here too, even though its own action also still fires -- both
are useful signal. In `-p`, there are no keystrokes to show; prints a
note saying so.

### `/intro` `[TUI-only]`
Replays the 2.0.0 launch intro (the typewriter line a fresh interactive
session shows above its first turn) -- a fresh `IntroLine` mounted at the
current transcript position and typed out again from scratch; any
keypress or a submitted prompt finishes it instantly, same as the
launch-time one. Since 3.2.2.0 the intro is the block-art wordmark alone,
revealed row by row with the ring in gold and the letters in a gradient,
then `halo <version>` under it; `/intro <n>` is still accepted and shows
the same art (the two one-liners of 2.0.3 are gone). In `-p`,
prints a note pointing at the interactive TUI (there is no transcript to
replay it into).

### `/tips`
Halo 2.0.1: prints every tip that applies to this session right now --
the curated list plus one generated line per registered command the
curated list doesn't already cover (custom commands and skills included),
filtered the SAME way the TUI's own rotating input placeholder is (a tip
naming Databricks/OpenRouter/`--chrome`/MCP is shown only once that
provider or feature is actually enabled/present). Identical output in
`-p` and the TUI.

### The guided first run (the first-run pack)
`/start` is the first-run pack's slash command (3.4.0.0; the first-run pack since 3.4.0.0 (`halo pack install first-run`, then `halo pack enable first-run --grant-all`)): it shows the guided first run's card and how to run it
(`halo start` in a terminal, or Run on the First run panel in Studio). With the pack off, `/start` says in one line
that it is a pack now. [The pack's README](../halo_harness/templates/packs/first-run/README.md).

### `/check [--all | --doctor --catalog --hello --gym] [--models REF,REF] [--explain]`
Halo 3.2.2.0: the checks Halo offers after setup, the same list as `halo
check` and the wizard's Summary, run off the UI thread with their lines in
the transcript: each check's title, what it does, what it costs and how
long it takes, then its result lines. No flag runs doctor, the catalog
refresh and the hello calls, one per model set up (the default-on three); `--gym` runs `halo gym
--quick` on `--models` (default: your default model and the start lineup's
models; local models only); `--explain` prints the five rows and runs
nothing. `--start` says the guided first run is the first-run pack's (3.4.0.0). See `docs/COMMANDS-init.md` (`halo check`).

### `/explain [thing]`
Halo 3.1.1.0: what a Halo word means -- its one paragraph from
`docs/GLOSSARY.md` in a card over the session (Esc or Enter closes it), the
same text `halo explain <thing>` prints and Studio's Glossary lists. The
match is loose (`/explain lineups`, `/explain handoff`, `/explain orch`); an
unknown word lists the closest ones, and bare `/explain` lists every word.
Outside the TUI it prints the paragraph.

`/coach` and `/improve` are the coach pack's slash commands (3.4.0.0; `halo pack install coach`, then `halo pack
enable coach --grant-all`): `/coach [run] [--model] [--apply ID [--yes]] [--probe [--k N] [--yes]] [--undo [ID]]`
prints the same card `halo coach` prints (`--apply` and `--probe` show the confirm card or the cost line first;
the same command with `--yes` does it), `/coach library ...` is `halo coach library`, and `/improve` prints what
`halo improve` prints (the TUI's card review left with the core). With the pack off each says in one line that
the coach is a pack now. See the pack's README (`halo_harness/templates/packs/coach/README.md`).

## Custom commands and skills

Discovered from the same directories Claude Code uses, in the same
precedence, alongside the built-ins above: `~/.claude/commands/`,
`.claude/commands/` (custom commands, one `.md` file per command, filename
minus extension is the invocation), `~/.claude/skills/`, `.claude/skills/`
(skills, one `SKILL.md` per directory). A skill's frontmatter may set
`disable-model-invocation: true` -- this hides it from the model's own
Skill *tool* only; the user can still always type it as `/name`. A skill
wins over a same-named custom command; neither ever overrides a built-in.

Both share one body-expansion pipeline
(`commands/registry.py::expand_command_body`):

1. **`$ARGUMENTS`** -> the raw text typed after the command name, verbatim.
   **`$0`..`$9`** -> the typed text's own whitespace/quote-split tokens,
   **0-based** (not 1-based). If neither placeholder appears anywhere in
   the body and arguments were actually given, `ARGUMENTS: <input>` is
   appended to the end automatically.
2. **`${CLAUDE_SKILL_DIR}`, `${CLAUDE_SESSION_ID}`, `${CLAUDE_PROJECT_DIR}`,
   `${CLAUDE_EFFORT}`** in a skill's body (the Skill tool and `/name`
   alike) -- substituted from the running session; a variable the caller
   can't supply (or whose value is empty) is left **unsubstituted** rather
   than silently becoming blank. Inside a `` !`cmd` `` span the value goes
   in as the span's shell reads it (3.2.1.0 R5): forward slashes on Windows
   (Git Bash), quoted when it holds a space. Since 3.6.0.46 a value with
   any character but letters, digits, spaces and `_ . / : @ % + = , ~ -`
   (a folder named `O'Brien` or `notes (old)`) is not put into a span: the
   span is not run and stops the skill with `pre-execution command not
   permitted`, naming the variable (your own skills too). The rest of the
   body gets the
   value as it is. A custom command's body (`commands/**/*.md`) gets none
   of these, and no body gets `${CLAUDE_PLUGIN_ROOT}`: both stay as written.
3. **`` !`cmd` ``** -- runs `cmd` and splices its stdout in place, gated by
   the *current* permission engine/mode exactly like an ordinary `Bash`
   call would be (`auto`/`bypassPermissions` allow it outright; the manual
   modes honor the user's own ask/deny rules) -- a command's own
   frontmatter `allowed-tools: Bash(...)` entries are registered as
   temporary session allow rules first, cleared again at the next user
   message. An unpermitted or nonzero-exit command **aborts the whole
   invocation**.
   Those entries are registered only for your own commands and skills
   (`~/.claude/commands`, `~/.claude/skills`, in any folder; since 3.6.0.46
   a project's skill that links to one of yours is the project's) and for
   a project's, a plugin's or an enabled pack's in a folder you have
   trusted (what makes a folder trusted: [CONFIG.md](CONFIG.md), under
   **Trust**; skills since 3.3.13.1, commands since 3.6.0.46; since
   3.6.0.46 a skill found in a parent folder's `.claude/skills` needs that
   parent folder trusted too); since 3.6.0.46 a pack's `Bash`,
   `BashOutput`, `PowerShell` and `TaskStop` entries also need its `bash`
   grant ([PACKS.md](PACKS.md), "Grants"). Any other command or skill gets
   none of them, its spans are decided like any Bash call, and when it
   declares `allowed-tools` its text ends with a line saying why. The
   model's `Skill` call to such a skill with spans is asked, every span on
   the card (since 3.6.0.46 a read-only one too), in default, acceptEdits
   and plan mode; dontAsk refuses it; auto and bypassPermissions decide
   each span as a Bash call; a span refused as a Bash call refuses the
   call in every mode. Your yes on the card runs those spans once. A typed
   `/name` has no card: a span your rules and mode allow without asking
   runs (a read-only one in the working folders such as `cat notes.txt`,
   in every mode; since 3.6.0.48 one that reads outside them only in auto,
   bypassPermissions or under an allow rule that covers it), any
   other stops it with `pre-execution command not permitted`. Since
   3.6.0.46 a typed `/name` is expanded once: a `` !`...` `` in a span's
   output (a printed file) or in an MCP prompt's text goes to the model as
   text and is not run; and the spans are the ones written in the body
   (with the typed arguments in), found before any `${CLAUDE_...}` value
   is filled in, so a filled value does not make one.

A command/skill body may also reference `@path` (a local file) or
`@server:resource` (an MCP resource) -- both are read and appended as a
**separate context snapshot**, never inlined into the text the model
actually receives as the command's own body.

MCP server prompts become their own slash commands automatically, named
`/mcp__<server>__<prompt>` -- typing one calls `prompts/get` and feeds the
result back as the turn's prompt, same "prompt"-kind contract as a custom
command.

## Image attachments

Halo 2.0.3.1: Ctrl+V and Shift+Insert, when the clipboard carries an
image rather than text, read it (a short subprocess call, off the UI
thread) and insert an attachment chip at the cursor -- `[Image #1
1024x768]` (or `[Image #1]` when the size can't be read). A real
terminal paste or Ctrl+V whose text is the path of an existing
`.png`/`.jpg`/`.jpeg`/`.gif`/`.webp` file (a drag from Explorer/Finder,
with or without quotes) attaches that file the same way instead of
inserting the path. Backspace removes the last chip when the input is
nothing but chip labels (no other text typed); typing real text around a
chip leaves it alone, same as a long pasted-text placeholder does. Select a
chip and type over it (or cut it, or clear the box) and its image is dropped
with it; the other chips keep their numbers. A slash command typed with chips
pending keeps them for the next real prompt. Up-arrow recall of a prompt that
held a long paste brings the pasted text back with it.
Every pending chip becomes a real image on the NEXT submit, carried all
the way to the model (shown inline in the transcript when the terminal
supports it, else the same caption text the chip itself showed); a
model that cannot see (3.3.6.0 R6) gets the eyes offer first: one line,
then the visual lane, a description or the text alone
([COMMANDS-main-io.md](COMMANDS-main-io.md#the-eyes-offer)). Over SSH (no remote clipboard reaches the terminal at all) every
reader comes back empty -- the one-line notice names the other two
ways in: `/paste <path>` or dragging a file.

- **`/paste`** -- reads the OS clipboard DIRECTLY (never through the
  terminal's own paste path) and inserts whatever it holds: text first
  (any size, through the same 4-line placeholder rule), then an image
  chip. This is the RELIABLE paste: a terminal that confirms its
  "large paste" warning and then silently drops the payload (observed
  on Windows -- the loss is in the console-event input layer below the
  terminal, not in halo) loses nothing here, because nothing travels
  through stdin. Uses a generous 10s clipboard read.
- **`/paste <path>`** -- attaches an existing image file by path, no
  clipboard involved.
- **`/images`** -- lists every pending attachment (its number, size,
  and saved path); **`/images clear`** removes all of them (Backspace removes the last one; same
  "chip-only input" rule Backspace follows -- with other text typed
  around a chip, only the internal record is dropped, the leftover
  label text is left for you to edit by hand).

### `/screenshot [window <title> | region x,y,w,h | display <n>]` (Halo 3.3.6.0)

One capture of this machine's display, attached to your next prompt the way `/paste <path>` attaches a file (the
chip): the whole screen, the window whose title contains `<title>`, a region in pixels, or one display. The PNG is
saved as `shot-<n>.png` in the session's images folder (`~/.halo/attachments/<session-id>/`). Windows captures
through PowerShell's System.Drawing, the Mac through `screencapture -x`, Linux through the first of grim (a region
through slurp), spectacle, gnome-screenshot, scrot or ImageMagick's import; with no display (an SSH session) it says
so in one line. The model takes one itself with the Screenshot tool. A model that cannot see gets the eyes offer
before the image is shared ([COMMANDS-main-io.md](COMMANDS-main-io.md#the-eyes-offer)).
