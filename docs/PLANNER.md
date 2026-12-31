# Plan a project (Studio: Agents -> 2 · Workflows)

Read this when you want Halo to interview you about a project you want to build, a few questions at a time, and write its plan beside the talk: where Plan a project is, what it says before it calls a model and what it costs, the depth, answering by clicks or keys, Stop and Enough, where the plan's files go, and how it differs from plan mode, the Map and Session's plan chip.

Plan a project came in Halo 3.6.0.28. It is the first part of a planner that will later also propose the agents and
workflows that build the plan; in this release it is the interview and the plan. The words below are the ones the page
shows. Its settings are in [Configuration](CONFIG.md); the tab it lives in is [2 · Workflows](STUDIO-workflows.md).

## Four things called "plan"

| What | Where | What it is |
|---|---|---|
| **Plan a project** (this page) | Studio, Agents -> 2 · Workflows, the list's top line | an interview in rounds that writes a project's plan (`plan.yaml`, `plan.md`) as you answer. You start it; a session never starts it, and what a session's model is sent does not change |
| plan mode | `/plan` in a session | the session's model plans before it edits; its plan is a file in Claude Code's plans folder (`~/.claude/plans/`) ([Slash commands](SLASH-COMMANDS.md)) |
| the Map | Agents -> 3 · Map | which agents and workflows your sessions run on and when one hands work on ([Map](STUDIO-map.md)) |
| Session's plan chip | Session's head, "Plan 3 of 7" | main's own to-do list exactly as main last wrote it ([Session](STUDIO-session.md)) |

## Open it

Agents -> **2 · Workflows**. The list on the left opens with one line at its top: the **Plan a project** button and one
sentence. A press puts the planner in the tab's main place, where the workflow form was; **Back to the workflow** gives
the place back (a call that is running goes on). A click on a workflow, **+ New workflow** or one that ships with Halo does the same.
Nothing opens by itself: a new page, or Studio started again, shows the workflow form until you press the door. There
is no new tab, key or slash command.

At the planner's top: **This project's plans** (newest first; hover one for its goal, where it is and when it last
changed; a click opens it at its question) and **New plan**. Under it the talk on the left, the plan on the right.

## Before the first question

The head says, before anything is called, each line as Halo writes it:

- the model: `Model: or:...`, `Model: ol:qwen3:30b@gpu-box (local)`, or `Pick a model for the planner: nothing runs
  until you pick one.` (then Start cannot be pressed and nothing is called);
- `Spent on this plan: nothing yet` (later `$0.0200`; a price Halo does not know is counted at $3 / $15 per million
  tokens and says so);
- `Next round: free (local)`, `about $0.0123` or `unknown` (never $0 for a price Halo does not know); for the last
  write `Next: the plan's last write, ...`;
- `Cap: $1.00 a plan (Settings -> Studio -> Planner)`;
- the depth: `Depth: Standard, at most 5 rounds`;
- where the files go (below) and, in a project, `.halo/plans/.gitignore keeps plans out of git: delete that file to keep
  them in git.` while that file is there (or the first plan writes it); once you deleted it, `There is no
  .halo/plans/.gitignore: git sees the plans in .halo/plans/, and they can be committed.`;
- `The talk (each round as asked and answered) is kept in Halo's home; the plan's files hold your goal, each question
  you answered and what you chose or typed.`;
- `The planner has not read this project: it asks.` (in this release it reads no file of yours);
- for a local model, from ONE read of what the server has loaded: it is loaded now at a window, or not loaded (the
  first question loads it, with Halo's measured cold-load seconds when it has them), or another model is loaded and may
  be unloaded (a session using it then waits for it to load again); and, when the model's window holds fewer rounds
  than the depth, `This model's 8,192 window holds 2 rounds of this plan: the interview stops asking after 2.` (or that
  it cannot hold one round: pick a model with a larger window).

Your press of **Start** is the yes: there is no second question.

Once a plan is open its head is one line (the model, what the plan has spent, what the next call costs), so the
questions are what the page shows; a click on the line shows every fact again. A finished plan's head names no next call:
nothing more is called for it unless you press Review this plan, whose row says its own cost ([Review before
ready](#review-before-ready)). The model's picker is a new plan's: a plan keeps the model it was started with.

## The model and the money

| Setting | Default | What it does |
|---|---|---|
| `studio.planner.model` | none | the planner's model, picked from your models in the head's **Planner model** field (the same picker as everywhere; local models are free). A pick saves itself. With none picked nothing is called; a decision-only (judge) endpoint is refused at Start with one line |
| `studio.planner.cap_usd` | `1.0` | what ONE plan may spend, in dollars, kept per plan. Before each call the estimate is charged and after it the real cost; a call ended in the middle is counted once. At the cap one line says so and nothing more is called for that plan: raise it in Settings -> Studio, or press Enough. A paid call whose reply names no price and no tokens counts what it was charged. A local model is free, so no cap (not even 0) stops it; an `ol:` model on a host entry that carries a key is an account somewhere, not your machine: it is priced as a model Halo knows no price for and its calls count |

The builder box's own model and day cap (`studio.builder.*`) are apart and unchanged. A local model is asked on the
server your own session in this folder reaches (its settings' `env` included: the head reads that same server), at the
window your own session asks it at, the same in every call of the plan, so a plan never makes Ollama load your
session's model again at another size.

## Depth and rounds

| Depth | Rounds | Topics |
|---|---|---|
| Quick | one | the essentials: the goal, the scope, what done means |
| Standard | about five | the goal and who it is for; scope and what is out; constraints and data; interfaces and the quality bar; risks and what done means |
| Deep | about eight | one topic a round: goal, scope, constraints, data, interfaces, quality, risks, done |

The depth is a cap on rounds; the head says it. Never the same question twice: a question the model asks again is
left out and the round's notes say so.

## A round

Three to five questions (fewer when the model sent fewer that could be read: repeats, questions without two to four
options or a reply cut short are left out; more than five are cut to five), each with two to four options: the
recommended one first (marked **recommended**), one line on
why the answer matters, **You decide (the recommended answer is kept as an assumption)**, and a box for your own words
(three lines at least; it grows). One answer a question. **Send the answers** waits until each question has one;
**Enough: finish the plan** sends what there is and finishes the plan: one last call writes it from what is known (its
cost is on the button's title and, on the depth's last round, in the head's `Next: the plan's last write, ...`);
questions with no answer go to its open list. Enough on a stopped plan makes no call.

The keys, while the focus is in the round (Agents' own keys `1`-`4`, `W`, `C`, `L` do not fire there):

| Key | Does |
|---|---|
| `1`-`4` | picks that option of the question in focus; the focus moves to the next question with no answer |
| `D` | you decide |
| `O` | the question's own-words box (`Esc` goes back to its options) |
| `Up` / `Down` | the question before / after |
| `Ctrl+Enter` (`Cmd+Enter`) | sends, once each question has an answer |

While the model is asked the line says `Asking the model for round 2...` (or `Writing the plan...`) and **Stop** ends the
wait: `Stopped: the model's reply is dropped when it comes. A call already billed is counted.` A stopped turn (Stop, a
refused or failed reply, the cap, Studio closed during the call) keeps the answers you sent and offers **Ask again** (the
same answers, a new call, its cost in the head) and, once a round has been asked, **Enough**. A Stop that comes before
the call was sent (Halo was still reading what a local server has loaded) sends and charges nothing. Stop ends Halo's wait, not the request: the model
still finishes the call it was sent (up to two minutes on a local server), and Ask again sends a new one beside it.
A reply that came cut, in a code block, wrapped in other
words or twice is read and mended and a note says what Halo did; one that cannot be read leaves the plan as it was.

## The plan

Beside the talk: the goal and who it is for; `3 known · 1 open · 2 assumed · 4 tasks · 1 problem`; principles; in
scope and out of scope; decisions (the question and what was chosen; a click shows the options and why); tasks, one line
each with a mark and a word (`○ to do`, or `! no check`, `! no files`) in a column that keeps its width, more than eight
scroll in their own box (hover: its files and check; a click: the same unfolded); risks; open questions; assumptions
(what "you decide" took); done when; **What the plan still lacks** (its own list: `Task t1 (Read the price feed): no
check.`, `Nothing says when it is done.`); and where its two files are. "TBD", "to be decided", a field that is only
"TODO", "Database: TBD", the planner's own template echoed back (`<path in the project>`) or an empty check never counts
as content; a todo app's own "todo" does. Lines in any script are told apart. The same answers give the same bytes.
The model may take a line or a task out again (an open point your answer settled, a line it now says better), one
line at a time; a question you left unanswered stays in the open list whatever the model sends.
While the plan has no "Who it is for", your answer to the first round's who-question fills it (3.6.0.43): the first
question of round 1 whose words start with "Who" or "Whom" and hold "for" or "use" (or "uses", "used", "using",
"user", "users"), such as "Who is this tool for?" or "Who will use it?", not "Who will maintain it after launch?". Your
pick fills it, or your own words (up to 400 characters there), or, when you chose You decide, the recommended option,
which is still listed under assumptions (neither the plan's "For:" nor `plan.md` marks it so). A placeholder answer
("None", "n/a", "TBD") fills nothing, and when you leave that question unanswered, no other answer is taken in its
place. The answer's own line in the record of the talk keeps those words (`for_whom`); a later reply of the planner may
reword them, and the plan's readers (two calls on the plan's own model) never change them. Tested on stand-ins (the
tests' scripted planner, through Studio's routes), and seen in five real plans on 3.6.0.43's tag and two on
3.6.0.44's tag (on Windows, driven by a script): round 1's first who-question was answered with your own words in
three (the planner called through Studio's routes) and with a pick in four (in Studio's page), and each answer filled
"Who it is for". Those seven are all this sentence counts: other real plans are on record and not counted here, among
them three of 3.6.0.44's code before its tag and those of the checks on 3.6.0.45's and 3.6.0.46's tags. A You decide
answer that fills it was not seen in the seven.
Opening a plan never rewrites a file you changed by hand; the next change of the plan (an answer, an accepted objection)
writes both files again from the data. Halo does not read your edits back: the plan it keeps is the record of your answers.

## Where it is written

- In a trusted folder that is not your home folder: `<project>/.halo/plans/<name>/plan.yaml` and `plan.md` (made from
  the data), and with the project's first plan `.halo/plans/.gitignore` with `*` (delete it to keep plans in git: it is
  not written again while a plan is there). `<project>` is the
  git top of Studio's folder. Paths in a plan are project-relative: a drive, a root, a home, a URL or a variable of
  the machine a model writes as a task's file is left out.
- In your home folder, or a folder you have not trusted: nothing is written into the folder; the files go to
  `<Halo's home>/plans/<folder key>/<name>/` and the head says where and why.
- The record of the talk (each round as asked and answered, in order) is `<Halo's home>/crew/.planner/<folder
  key>/<name>.jsonl`, one whole answer a line, and the plan's spend beside it. The plan's two files hold your goal, each
  question you answered with its options, and what you chose or typed: they are where the plan is, in the project or
  under Halo's home.
- A half-written file left by a kill is removed and never read as a plan.

## Closing and coming back

Close Studio, or have it end, during a call: the reply is dropped and the plan reads `Studio was closed during the call:
the reply was dropped. Ask again to send the same answers.` (or `Studio ended during the call: ...`). Start Studio again,
press the door and the plan in the list: the same question, with the answers you sent. Nothing of the planner outlives
Studio.

## From a plan to a workflow

On a finished plan, in a trusted project folder, the talk column offers one button, **Make a workflow from this plan**,
and one sentence. The press costs nothing and writes nothing: Halo's own code (no model is called) makes the builder's
preview of ONE new workflow of yours, drawn where the questions were (not in the builder box under it):

- its name is `plan-<the plan's name>`, cut to 48 characters; when a workflow of yours already has that name, `-2`,
  `-3` ... A plan whose workflow you made already is not made twice: the button gives way to Run it. (Halo knows the
  plan's workflow by its line naming the plan's file: change that line and the plan reads as not made.)
- a step per task of the plan, in the plan's order: the step's name is the task's id and title, the agent named coder
  does it (this project's or yours when there is one of that name, else the one that ships with Halo), it gets the task's title, its files and its check, and hands on the diff and the result of the
  check. A task with a check repeats until that check holds, at most 3 times; a task with no check runs once, and its
  line says so.
- then the two steps of the `review` workflow that ships with Halo: the reviewer, then the tester (always). The
  tester's step is asked once: "every line under "Done when" in the plan holds, and the tests pass" (its preview line
  shows it like any other; the `review` file itself is unchanged). When it cannot be read, the preview's line says
  that the review and test steps are missing (3.6.0.32).
- the agent that made the change says whether its check holds (the run's line names it: "coder said yes to the check
  after round 2"); the review and test steps after it send nothing back to it, and the tester's answer ("tester said
  yes to the check", "tester said no to the check") decides the run's outcome with the coder's. A workflow made and
  applied before this stays as you have it. Each step runs as the
  agent it names (the coder stays the coder, whatever the plan's words), and the run's end says three things apart
  (3.6.0.32): it ran to its end, its task met / not met / not known, and how that is known (self-reported: the
  coder's and the tester's own word), with the commands that ran and the calls that were refused counted from each agent's own record. It is a
  success only when its task is met and no refused call blocked a step; a coder that asks before commands has each
  command it would be asked about refused in a run where nobody can answer (a Bash command that only reads in the
  working folders still runs) unless you tick it on Run it's form for that run
  ([STUDIO-workflows.md](STUDIO-workflows.md#commands-without-asking-for-one-run-36032)).
- its line for every step: "Build the plan <name>: <its goal>. Read the plan first: <plan.md by its full path>", so
  each step's first request names the plan and tells the agent to read it first.
- no new agent: each step names an agent (coder, reviewer, tester), and a run takes yours of that name when you have
  one (this project's first), else the one that ships with Halo, on its own settings (Auto picks the model of one that ships with Halo).
- a run changes the files of the folder it runs in: with Run it here, the project folder Studio runs in, the same
  folder the plan belongs to; from a box on a map, the folder of the session that runs the map.
- `max_usd: 2.00`: what one run may spend; the run stops there. Ask the builder to change it, or change it in the
  workflow's file.

Each line has its tick, as every builder preview; **Apply** writes the workflow to your workflows
(`~/.halo/crew/workflows/`), the receipt has **Undo**, which removes the file again. Then the workflow is in the
Workflows list like any other, and you can box it on a map. The plan's row then offers **Run it**, which opens the page's
Run it form with the task filled ("Build the plan <name>: <goal>"; nothing starts until you press Run there, and its
line says what a run does and costs), and **Open its form**. To change the workflow, open it or ask the builder: a
request in the builder box works on what was applied.

A finished plan that cannot become a workflow shows one line where the button would be: it has no task, or it is
kept in Halo's home (Studio in your home folder or in a folder that is not trusted: there is no project for a run to
build in), or its folder's path is too long to name in a workflow's line. While the builder box below waits for a
reply, the press asks nothing and says so. What Apply answers there (the preview gone after Studio started again, a line skipped) is said under
the plan's own preview. While the builder box below holds a preview of its own, the press asks nothing and says so:
Apply or Discard that one first. Leaving the planner discards the plan's preview (it cost nothing; press again).

## Review before ready

A finished plan can be read by two readers before it says **ready**: an architect (does it hang together, is anything
over-built, what is missing) and a critic (what will break, which task has no real check, which assumption carries too
much). The two readers are two calls on the plan's own model, each without the other's answer: two assessments by one
model, never a second kind of proof. In the talk column, above the row that makes a workflow, **Review this plan** and one sentence say what runs and
what it costs: two calls on the plan's own model (the one it was started with), "about $X", "free (local)" or
"unknown", by the same estimate the head uses. Your press is the yes; nothing starts by itself.

- The two calls run one after the other, each with its own system text (Halo's words) and the same record: the plan,
  what you decided, what was assumed, what the plan still lacks, and the objections you rejected before (one raised
  again in the same words is left out). Neither reader sees the other's answer. Each call is charged before and settled
  after against the plan's own cap; at the cap the press answers one line and nothing is called. On a local model each
  call is sent at the window your session asks, and a record that does not fit is never sent. When the architect's
  call takes the plan to its cap, or the record no longer fits, before the critic's call, the architect's objections
  (paid for) are kept and a note says why the critic's part is missing.
- While it runs, the turn line says so and there is a **Stop** (after a Stop, or Studio's end, **Ask again** runs the
  review once more: two calls, their cost in the review row; **Enough** keeps the plan as it is with no call). A Stop
  between the two calls sends nothing more.
- Then ONE short list (at most eight): each objection a card with who raised it (a mark and the word: architect,
  critic, or both when they raised the same point in the same words), what it is about, the problem and "Proposed:
  ..." in plain words. **Accept** applies its change to the plan (drawn beside it at once, and written to `plan.yaml`
  and `plan.md`; a question you left unanswered stays open; your goal and who it is for are never changed by one: a
  reader doubts them as an open question or a risk); **Reject** leaves the plan as it is. With the focus in the list: `A`
  accepts, `R` rejects, Up / Down moves between objections. A ruled objection keeps its place and says how it was ruled.
- A reply that cannot be read leaves that reader's part out with a note; when neither can be read the review stops
  with one line and the plan is as it was. An objection with no problem or no real change (a placeholder, the
  system text's own example echoed back, what the plan holds already) is left out.
- The line over the list counts them (to rule, accepted, rejected) and says **ready** when there was at least one
  review, every objection is ruled, no section of the plan is missing and no review you pressed is running or stopped;
  otherwise it says what is still open. A ready line says "the plan lacks nothing" only while no question is open;
  with questions still open it names them: `Ready: reviewed, every objection ruled, no section missing, and 2
  questions are still open (...)` (3.6.0.33). Making a workflow from such a plan stays allowed. **Review again
  (2 of 3)** reads the plan once more while no objection waits: at most three reviews a plan.
- The talk keeps every review and ruling (one whole line each), so Studio closed or killed at any moment comes back
  with the same plan and the same list. Making a workflow from the plan is as it was, reviewed or not.

Each card also says, in Halo's own words made from the change itself, what accepting would do: the task it adds, changes
or takes out, the line it adds to a list or takes out of it. Accept is a yes to exactly that. A press of Review, the
review coming back and a Reject write no plan file you changed by hand; an accepted objection changes the plan, and both
files are written again from it. While a review runs or has stopped, the row that makes a workflow is not shown (Ask again
or Enough brings it back). When the plan changed after its workflow was made, the plan's row says that the workflow's
steps are no longer the plan's tasks.

## Not in this release

A second model for the readers, talking an objection through, versions of a plan side by side, agents or models
proposed from the plan (a model call), map lines drawn from it, one preview across the three tabs, a second door
("design a workflow"), reading your project, an interview in the terminal (no command or slash command starts one),
export.

## For developers

Routes (owner-only POSTs, `studio/planner_api.py`): `GET planner[?depth=]`, `GET planner/plan/<name>`, `POST
planner/start`, `POST planner/plan/<name>/answer`, `.../again`, `.../stop`, `.../setup` (a finished plan's workflow
as the builder's preview, held for the Workflows tab's builder conversation: `builder/apply` and `builder/undo` write
it and take it back), `.../review` and `.../rule {id, accept}` (review before ready: `crew/plan_review.py`, the readers'
texts in `crew/plan_review_text.py`); each change of a plan is also a `crew` feed frame `{"plan": {name, state, round_n, line}}`. The
engine is `crew/plan_*.py` (the setup: `crew/plan_setup.py`) and `crew/planner*.py` (every line it can say is in
`crew/planner_words.py`); the page is `studio/ui/src/routes/crew/plan/` and the door in
`routes/crew/flows/FlowList.tsx`. Tests: `tests/test_builder_flows.py` (the engine, its routes and the page's pure parts in
node), `tests/test_builder_workflows.py` (the setup: its rows, Apply, Undo, names, refusals, a run's first request),
`tests/test_studio_flows.py` (the page in headless Chrome: the door, the head, a round by clicks and by keys, a
restart, the setup, the review: `tests/helpers/studio_planner_review.py`), `tests/test_studio_hold_still.py` (`planner`), the realcheck `plan` step ([Development](DEVELOPMENT.md)).
