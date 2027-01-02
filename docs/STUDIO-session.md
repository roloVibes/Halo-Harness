# Studio: steering and exporting a session

Read this when you steer an agent from Session's Live column and want to know which agent and which call it reaches, or save a session as one Markdown file (the session export), or ask why an answer came out as it did, or type a turn into the session from Studio with the Prompt panel, or run a session from Studio with no terminal at all.

Part of [Halo Studio](STUDIO.md), which lists every part. The rest of the Session section (the map, Cost, the view bar's drawers) is in [Session](STUDIO-sections.md#session).

## The steer's target

Halo 3.3.0.0 R6. The Steer box at the foot of the Live column always says
who your words reach, on one line above the field:

```
Steering: ● coder · Bash (pytest -q), 12 s
```

The agent's name in its own colour with its state glyph, then what it does
right now, live from the feed: the tool it runs, what it runs on and for how
long; `thinking` while it works between tools; `waiting on you`, `paused`,
or its end state; `idle` when nothing runs.

The target is, in this order: the agent you chose, else the agent you
pinned (its tag, its lane, its row's **steer ▸**), else the session's main agent. The
Feed's head has no Steer button (3.6.0.36): a row's **steer ▸**, `s` on a row or **Screenshot** opens the box.
You choose it by:

- **clicking a row** in the column (its time, kind or text; the tag still
  pins, a tool row that opens still opens, an ask's keys still answer, a
  path opens its folder on the machine that runs Studio:
  [Session](STUDIO-sections.md#session));
- **clicking a node** on the map;
- **`s`** on a focused row (the row becomes the target and the field gets
  the keyboard);
- **`Tab`** in the field: the next live agent of the session, in tree
  order; **`Shift+Tab`** the previous one. The field keeps the keyboard and
  the text you typed.

The target row (the row you chose, else that agent's newest row) carries a
steady outline in the agent's colour, and so does its node on the map, with
its **steer** chip lit; the timeline lane of the target is lit too. When the
target changes the line says what it was for a few seconds (`(was main)`).

A steer you send lands as a row right under its target row:
`↳ steer to coder: check the tax rule`. The row the agent answers with (its
next text, tool call or output) carries **after your steer**, so you see
the effect. The turn-end marker (`◼ done · 42 s · 3 tools`, `◼ waiting on
you: ...`, `◼ stopped: ...`) is a row of the same list, and so (3.4.1.3) is background work that finished while the
session was idle (`◼ background work finished: ...`) and the turn the agent then takes by itself (`↻ Halo picks up
the finished background work`), with no prompt sent ([SUBAGENTS.md](SUBAGENTS.md)).

## Follow, and the view holding still

The column follows its newest row unless:

- **the Steer field has the keyboard**: while you type a steer the view
  does not move;
- **you scrolled up**.

New rows then append below without moving the view, and a pill at the foot
counts them: **N new rows · follow**. A click on the pill, `Escape` out of
the field, the header's **Follow** or a scroll down to the newest row
follows again.

When you choose a target its row is scrolled into view once. While that
choice is held, following never pushes its row out of view: the column
stops there and the pill counts what arrives. Following again (the pill,
`Escape`, Follow, a scroll to the bottom) lets the row go; the target stays.

## Keys

| Key | Where | What it does |
|---|---|---|
| `Tab` / `Shift+Tab` | the Steer field | the next / previous live agent becomes the target (with no other live agent, the focus moves on as usual) |
| `Enter` / `Shift+Enter` | the Steer field | send / a new line |
| `Escape` | the Steer field | leave the field and follow again |
| `s` | a focused row | that row's agent becomes the target and is pinned, exactly as the row's "steer ▸" does; the field gets the keyboard (its unsent text is kept per session) |
| `A` / `R` / `S` / `O` | the column | answer the newest ask card (`s` on a focused row steers instead) |
| `Esc` | the column | show every agent again after a pin |

## Live: the session drawn, top to bottom (3.6.0.2)

Two of Session's panels changed names in 3.6.0.2 (their hovers say so this release): the left drawer that draws the run
is **Live** (it was Map), and the main panel that shows what the agents say and do, line by line, is the **Feed** (it
was Live). **Map** is always the plan you build in Agents -> 3 · Map. The panels' ids (`session-map`, `session-live`)
and `?open=session-map` are unchanged.

**The truth block.** On top of Live, one block says which map the chosen session runs on and since when, in plain
sentences: "This session runs on shop, as it started at 2:26 PM. New sessions will too." When new sessions will run on
another map it says so, with a **New session** button that opens the New session form in the drawer's corner: "This
session keeps running on Auto (the default), as it started. Start a new session to run on review-flow." and "It
started at 2:25 PM, before review-flow was switched on at 2:31 PM." A session running a workflow that is a box on that
map reads "This session is running the workflow review from review-flow." first; when its own map was changed it adds
"shop changed at 2:40 PM; this session takes it at its next hand-off." The block keeps the same height from the first
draw (room for the longest of these sentences is held), so the drawing below never moves when a fact changes, and it is
never amber.

**The status line.** Under the block, one line, two lines tall from the first draw: who works on what, what it waits
for and the cost -- "tester working on the workflow review, step 3 of 6 · waiting for a model reply · $2.42", "Waiting
for you · $0.40" between turns, "Done · $1.10" when every agent finished.

**When no session is open.** Session's Start view says "No session is open here. New sessions will run on review-flow."
and, when this page saw a session build a map before it ended, "Your last session built the map review-flow at 2:40
PM. New sessions run on it." with **New session**, which takes you to the New session form. A session you were watching
that ends reads "This session ended at 2:41 PM. It ran on shop." until you pick another.

**The drawing.** Below, the session's map drawn top to bottom: main alone on the first row, its boxes two a row (one a
row when the drawer is narrower than 400 px), every word whole -- a box grows to hold a long name. A box shows no cost
of its own (3.6.0.1's lit Map did): its card has it, and the status line the session's total. It opens at 100 %
(3.6.0.1 opened it fitted, panning from main);
**Ctrl + wheel** (Cmd on a Mac) or a pinch zooms from 75 % to 200 %, `+` / `-` / `0` on the focused drawing, and the
**- / % / + / Fit** buttons beside **Open in Agents -> Live**. No box is ever cut by the drawer's edge: the drawing ends
under its last whole row and "↓ 1 more below" scrolls one row. While the pointer is on the drawing it holds still; a
box arriving waits until the pointer leaves.

**Live bigger than the Feed, or either alone** (3.6.0.0 R4b, the owner: "I should be able to adjust the sizes of each
box with that line in the middle"). The line between Live and the Feed drags both ways until the Feed is 360 px wide
(`Alt+Left` / `Alt+Right` on the drawing: 40 px a press); its width is kept across a reload. **Only this** in Live's
title line shows Live alone, with the whole stage -- the Feed stays open behind it and keeps following -- and **Only
this** on the Feed puts Live aside; **Show both** (or Live's button in the view bar) brings both back. The view bar says
"Live only", "Feed only" or "Live and Feed", and Session remembers it.

## Export: the session export, one Markdown file

**Export** sits on the Feed's head (and on its timeline strip while the head's **Timeline** shows it). It
saves the chosen session as one Markdown file the browser downloads,
`halo-trace-<session id>-<yyyy-mm-dd-hhmm>.md`:

- a header: the session id, the model, when it started and
  ended, the totals (turns, tool calls, tokens in and out, cost);
- then one `###` entry per row, in time order, each led by the clock and
  the agent with its tier and model: a user prompt, the assistant's text, a
  tool call with its name and a one-line summary of its arguments, the
  tool's result in a fenced block (at most 40 lines, then `... (N more
  lines)`), a steer with its target, a nudge, a permission answer, the
  turn-end marker, a compaction, an error. A sub-agent's rows carry its own
  name and model. 3.3.16.2: the model's thinking is a `thinking` row before
  the text it led to, and the talk between agents has its own rows: a
  sub-agent's first prompt reads `talk: main -> researcher (task)`, its last
  words `talk: researcher -> main (hand-back)` (in place of its last
  `assistant text`, never beside it), a Workflow square's receipt
  `talk: main -> square media (square)`.

Every text in the file passes the same redactor as `halo export --sanitize`,
and a path under a home folder reads `~`. The redactor is best-effort: it
takes out the key shapes it knows by their prefix, a `NAME=value` or
`"name": "value"` value whose name looks like a secret (a plain number,
`true`, `false` or `null` can be kept), the value of an authorization,
API-key or cookie header, a private key block, a JSON web token, a token
or a password in an address, a long random-looking token, and the current
value (4 characters or more) of each variable of this process whose name
looks like a secret. A key of another shape, kept under a name that does not look
like a key, can pass: read the file before you share it. In the tests a
planted fake key was masked (tested on stand-ins; no real export was
searched for this release).

The same bytes come from the terminal: `halo session export <id>` writes the
file in the current folder (`--md FILE` names it, `--md -` prints it; see
[`halo session export`](COMMANDS-sessions.md#halo-session-export)), and `/export`
in the TUI writes it beside the session log (`~/.halo/sessions/<project-slug>/`) and says the path. Studio
serves it at `GET /api/sessions/<sid>/trace.md` (`text/markdown`), behind
the same token as the rest of `/api/`.
The file that `halo session export` and `/export` write gets your umask's mode on Linux and macOS (0644 with the usual
umask 022) and, on Windows, the permissions of its folder. Of the export commands, only `halo export -o` (the raw log,
since 3.6.0.48) makes a file it creates 0600 on Linux and macOS.

## The Prompt panel (3.3.11.0 R1)

The owner: "a box to just type into like it is the tui but it's in session view, and you can open it if you want like
how the cost and map modules work. I love looking at live, but that's more for steering". **Prompt**
(`session-prompt`) is a drawer of Session (its button in the view bar, like Cost and Map); `Alt+Enter`, the
palette's "Prompt: type into this session", `?prompt=1` and `halo studio --session <id> --prompt` open it with the
keyboard in its box. It talks to the chosen session (the map's, else the newest live one here).

**The box** (3.3.15.0 R3: the one text box with `fill`, three lines at the least; it grows with the draft and takes the
panel's free height while the conversation is short, and a conversation taller than the panel scrolls on its own)
behaves like the terminal's prompt: `Enter` sends, `Shift+Enter` is a new line, `Up` / `Down` walk this
session's history (kept in this browser, per session; a private window keeps none) when the caret is on the first /
last line (3.6.0.17: on one long line that wraps in the box, Up and Down first move a screen line at a time, then to
the start or the end, then through the prompts you sent, as in the terminal). `/` opens the **slash list** -- the same table the TUI completes from (`commands/builtins.py`) plus the
session's project and user commands and skills, each with its arguments and one line of help (`GET
/api/sessions/<sid>/slash`) -- filtered as you type: `Up` / `Down` move in it, `Tab` (or `Enter` on a name not yet
complete) completes, `Esc` closes it. A `/` line runs in the session through the control socket's `slash` and its
output lands in the panel as the lines the terminal would print. (3.6.0.32: `/model <ref>` switches in every session,
one Studio started with no terminal too, and the answer is the terminal's line, "Model set to <ref> -- saved as the
default for next launch"; before, such a session switched nothing.) A line that starts with ! runs that command in the
session at once, as in the terminal: no model turn; its output shows here and in the Feed (3.6.0.12: a one-line `!`
goes through the same `slash` door, also while a turn runs, and an image chip beside it waits for the next prompt,
as in the terminal; with a second line it is a prompt; 3.6.0.17: a `!` or `/` line typed after a space or a blank
line runs the same way, as the terminal strips them, and a `/` line runs with an image chip waiting too). Under your line one answer line says `ran` and the output's lines, `asks first: answer below` (the ask card
is the panel's own; Allow runs it, and the terminal's card reads `Answered in Studio: Allow`), `denied: <reason>`
(shown once; the box is then empty, as the terminal's, and Up brings the line back), or
`still running: Stop is on its row; its output shows in the Feed`. A `!` command that still runs carries a Stop on its
row in the panel, and since 3.6.0.17 on its row in the Feed: it ends the command (and a running turn with it), as
`Esc` does in the terminal; closing Halo ends it too. Ctrl+V with an image, or an image file dropped on the
box, becomes the chip under it, as on the steer box; a dropped file path lands in the text.

**Dictate** (3.6.0.51) stands under the box while dictation is on (the switch on Local -> Voice,
`voice.dictation`), so the box keeps its width beside Send:
a press records this browser's microphone (the browser asks for it on the first press), the next press or
`Ctrl+Space` (`voice.dictation_key`) puts what you said into the box at the caret, and `Esc` throws a recording away.
Nothing is sent: you read the text and press Send. `Ctrl+Space` works while the box has the keyboard, and with the
panel folded it opens the panel first, as `Alt+Enter` does. A problem is one line beside Dictate (the microphone
refused, none found, busy or gone, the speech model missing, the 30 s limit, nothing heard). The steer box has no
Dictate. The microphone list, the speech model and how long it stays loaded are in
[STUDIO-local-voice.md](STUDIO-local-voice.md#dictation); its tests use Chrome's fake microphone and a stand-in
speech-to-text server, and it was run twice with a real speech model before this release's tag, never with a real
microphone.

**While a turn runs**, a send asks first (`submit` with `when_busy: refuse`): the busy line keeps your text and offers
**Queue it** (the session holds it, one turn at a time, and starts it the moment the running turn ends; the terminal's
prompt hint says "1 queued from Studio") and **Steer** (it goes into the running turn now). Cancel keeps the text in
the box.

**The conversation** reads like the terminal: your turns (marked **from Studio** when this page sent them; the
terminal's transcript shows the same `❯` row and nothing more), the assistant's text, each tool call on one line
(with a pack policy's line when one answered it), the turn's end line and the asks. An ask the terminal shows as a card
(a permission, a question, a plan, an approval) shows here with the same buttons -- Allow, Allow for this session,
Deny; the question's options; Approve the plan, Keep planning; Accept, Stop -- and answers through the socket's
`answer`. Live stays the stream for steering.

**Rewind to here** (3.6.0.37) sits on each of your prompts' rows, seen when the pointer is on the row or the keyboard
is on the link (its room is kept, so nothing moves). It opens one dialog, read from the session first (nothing moves
yet): what goes back to before that prompt -- each file it puts back or deletes -- and three picks, **Files and
conversation** (picked), **Files only**, **Conversation only**, with DOES / COSTS / WRITES, then **Rewind** and
**Cancel**. A pick that cannot work says why ("Halo changed no file since this prompt."). While a turn, a steer, a
queued turn or a background helper is live, the dialog says which one to wait for or stop, and has no Rewind. The
rewind runs in the session between turns, as the terminal's `/rewind turn N` does
([SLASH-COMMANDS-tui.md](SLASH-COMMANDS-tui.md)): the files half undoes every change Halo recorded since that prompt;
the conversation half takes back that prompt and everything after it. The panel then shows the line the terminal
shows (`↩ Back to the start of turn N -- ...`) in place of the rows it took back; a terminal session draws the same
line and redraws its conversation. A prompt from before a resume can be rewound here too (the terminal's card offers
its files only). The link shows only for a session that says it can rewind: a terminal session or one Studio started,
never a `-p` run or a Claude Code session. `/rewind` typed in the box answers one line pointing to the row.

**The receipt's four marks** sit beside each turn you sent: **sent** (Studio stored it, before it talked to the
session), **delivered** (the session took it), **read** (it is in the model's input: the user node the request is
built from carries the receipt's id, so the transcript is the evidence), **replied** (the turn that read it ended).
A mark lights cyan when reached (replied green); a failed send is red with the reason in its title (`busy`, `held`,
`expired` after 24 hours unread, or the socket's error). The ladder and its file are in
[REMOTE.md](REMOTE.md#receipts-33110-r1).

## A session without a terminal (3.3.11.0 R2)

**New session** starts one from Studio with no terminal open anywhere: on Session's Start view (while this harness
has no live session) and in the Prompt panel when no session is here. Pick the **model** -- the configured catalog,
grouped by provider, the rows the Setup default-model block lists, the default first -- and the **folder** (Studio's
own by default), then **New session**. Studio's server starts `halo --headless --session-for studio` as a child: the
same loop the terminal runs, the same session log, its control socket the only door
([REMOTE.md](REMOTE.md#a-session-without-a-terminal-33110-r2)). Session opens on it with the keyboard in the Prompt
box; it registers a moment later and shows on Agents -> Map and on Session's Map as a session of this harness, its chip saying
**no terminal**.

You drive it from the Prompt panel exactly as a terminal session: a turn, a `/` command, Queue it and Steer while a
turn runs. **Its asks wait for you there** -- a permission, a question, a plan, an approval shows in the panel with
the card's buttons and the turn holds until you answer. With no Studio page open, the Attention row says
"waiting on you in Studio", so whoever opens Studio next sees it.

**Closing the tab does not end it**; nor does stopping Studio. The Prompt header of a session with no terminal has
**Open in terminal** (copies `halo --cwd "<folder>" --resume <id>`, which opens the same log in a terminal once the
session ended) and **End session** (asks first, then sends `shutdown`: the session finishes its step and leaves the
registry). A Studio that restarts finds the sessions it started in `~/.halo/studio-sessions.json`.

## Why this answer? (3.3.6.0 R4)

Every text or output row of the Live column carries **why?** (`session-live-why`). A click opens the Inspector on the
Live panel -- no pop-up; Esc closes it -- with what the model saw for that turn, rebuilt from the traffic ledger and
the session log (`agent/postmortem.py`): one plain line ("the prompt was cut at 16,386 of 32,768; ... the task summary
at the front was dropped", or "nothing cut; 92 % of the prompt reused from cache") and the details beneath -- the
model and host, Ollama's read against what was sent, the prompt's parts (system, memory, topics, tools, history, you),
the tools offered, the reply's length and why it ended, the server log's kinds, the dialect in force, the degradation
ladder's rungs and a loop the guard saw. The row's agent and time pick the turn (a sub-agent's turn reads its own
lines). The same answer comes from `/why [turn]` in the TUI and `halo session postmortem [--session ID] [--turn N]
[--agent ID]`; Studio serves it at `GET /api/sessions/<sid>/postmortem?turn=&agent=&at=`
([MODELS-ollama-logs.md](MODELS-ollama-logs.md#the-answer-post-mortems-sources-3360-r4) lists the sources).

## Files

`ui/src/routes/session/steer.ts` (the target, the held row, Tab, `s`),
`follow.ts` (when the column follows), `LiveTarget.tsx` (the target line),
`LiveRows.tsx` (the outline, the steer row, "after your steer"),
`TraceExport.tsx` (Export), `Why.tsx` (why?, 3.3.6.0 R4), `routes/shared/liveFeed.ts` (`addSteer`),
`styles/session-target.css`; 3.3.11.0 R1 the Prompt panel: `Prompt.tsx`, `PromptComposer.tsx`, `PromptFeed.tsx`,
`promptStore.ts`, `promptSend.ts`, `styles/prompt.css`, `studio/sessions_prompt_api.py`, `remote/prompt_queue.py`,
`remote/receipts.py`, `remote/receipt_seams.py` (tests: `tests/test_studio_prompt.py` in headless Chrome,
`tests/test_remote_submit.py`, `tests/test_receipts.py`, `tests/test_sessions_api_prompt.py`);
3.3.11.0 R2 a session without a terminal: `NewSession.tsx`, `studio/sessions_new_api.py`, `halo_harness/headless_session.py`
(tests: `tests/test_studio_headless.py` in headless Chrome, `tests/test_sessions_new_api.py`, `tests/test_headless_session.py`,
`tests/test_attention_headless.py`);
`halo_harness/session_trace.py` (the trace),
`session_trace_cli.py` (`halo session export`), `studio/sessions_api.py`
(the route), `studio/postmortem_api.py` (Why this answer?). Tests: `tests/test_postmortem.py`, `tests/test_session_trace.py`,
`tests/test_studio_session_target.py` (headless Chrome).

## The steer's image and the Screenshot button

(3.3.6.0 R6.) Ctrl+V with an image on the clipboard, or an image file dropped on the Live column's Steer box, becomes a
chip under it: the file name, its width x height and size, and a remove button; one image per steer, 5 MB at most.
Send posts the steer with it (`live/<harness>/<sid>/command {cmd: steer, text, image: {media_type, data_b64}}`):
Studio writes the PNG to the session's images folder and the control socket's steer carries its path; the session
builds the same blocks the TUI's paste builds, its log keeps `image_path` only, and a steer sent while the turn works
lands at the steer's safe point. The **Screenshot** button in the Live header captures the screen of the machine the
session's harness runs on (a Mac or Kali driving this Studio captures this PC's screen, as its title says) and puts
the capture on the chip for the next steer. When the session's model cannot see, the chip carries the eyes offer's
line and its three buttons (Visual lane, Describe it, Text only; the one picked rides with the steer); a running
turn's own eyes card shows the same three above the target line. Typing a whole new prompt from Studio is the
Prompt panel's (3.3.11.0 R1, above), whose paste and drop take the same path.

## The mode word (3.4.1.0 R3)

The Live column's header says the session's **permission mode** as one small word (`session-mode`): auto, default,
acceptEdits, plan, bypassPermissions or dontAsk, with the mode's one-line meaning on hover (the words the model itself
is told each turn: auto, "every call runs except your own deny and ask rules"; plan, "read-only: the agent writes a plan
and asks you to approve it"; ...). It is read from the session's row (the registry's `mode`) and moves with the session's
own status frames, so Shift+Tab in the terminal or `/plan on` changes the word. Nothing shows before the session has
said its mode.
