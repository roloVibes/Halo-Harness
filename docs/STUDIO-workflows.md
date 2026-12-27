# Studio: Agents -> 2 · Workflows and the step runner (3.6.0.0)

Read this when you make or change a workflow in Studio's Workflows tab, ask the builder box to draft one, try a workflow once before you use it, run one from a session, or want to know what runs underneath, what a repeat costs and what stops a run.

Part of [Halo Studio](STUDIO.md), which lists every part; the agents a workflow uses are made in [1 · Agents](STUDIO-builder.md), and the file format is [Crew files](CREW-FORMATS.md).

![The Workflows tab: the list on the left, a workflow's form with its steps, the steps drawn beside it, the builder docked below](media/studio-workflows-tab.png)

## The tab

Agents (`Alt+2`), then **2 · Workflows** (the `2` key). The switch reads **1 · Agents | 2 · Workflows | 3 · Map**; the old Workflows board of squares went in 3.6.0.0 R5, and `W` lands here.
`?mode=agents&view=flows` opens this tab; `&workflow=<name>` opens one workflow.
3.6.0.28: the list's top line is **Plan a project** (a button and one sentence): an interview in rounds that writes a
project's plan beside the talk, in this tab's main place until you press Back ([Plan a project](PLANNER.md)).

- **The list** (a drawer on the left, open with the tab): **+ New workflow**, then **Yours** (yours and this project's,
  each tagged `on the map` or `not on the map`; maps come with the Map tab, so in this version nothing is on one and a
  line under the list says so), then **Ships with Halo · Copy makes it yours** (bug-fix, code, idea-check, media, plan, research, review,
  test-first; [the eight](#what-ships-with-halo)): a click copies one
  into the form as yours, not saved yet.
- **The form**, in the order you think:
  1. **Name**, and where it is used.
  2. **What it is for**, in your words, with **Write it for me**: it fills the builder box with "Draft the steps from what
     it is for"; the builder drafts the steps from your agents and proposes a new agent only when none fits.
  3. **The steps, in order.** A row per step: its name; up / down; take it out; its agents as chips (several chips work
     at the same time; **+ agent** adds one of yours or one that ships with Halo; a chip naming an agent you do not have says so);
     **Gets**; **Hands on**; **When it runs** (always / only when the task needs ... / only when the task says ... / only
     when I ask); **Repeat until** with "at most N times" (10 at most) and "checked by" (the step's last agent, or
     another agent: its pick saves itself, and the drawn step says ", checked by <agent>"). **+ Add a step** picks one
     of your agents, or
     **Make a new agent for it**: the agent form opens filled in; Save there brings you back with the step added.
  4. **What it costs and writes**: a band per run from the catalog prices ("about $0.01 to $0.08 a run"; "unknown until
     the first run: Auto picks the model" for an agent on Auto), and what Save and a run write.
  5. **Try it on a throwaway copy** (below).
  6. **Save**, **Discard changes**, **Copy**, **Delete...** (it asks on the page; a workflow on a map is not deleted).
- **The steps, drawn**, beside the form: a box per step, an arrow between, a loop mark for a repeat. It reads the form
  and draws itself; you never wire it. Zoom the house way (Ctrl / Cmd + wheel, pinch, - % + Fit, `0`, a double-click);
  when its box gets wider or narrower it fits again unless you zoomed it by hand. It never fits below the zoom where
  its text is 12 px: then it scrolls, and a line under it says so.

## Try it

![Try it on a workflow: each step's result, the agents that ran, the checks of a repeat, the total](media/studio-workflows-try.png)

A test request runs **every step once, as the form holds it now** (saved or not):

1. The band is said before you send ("It costs one run: about ..."). A step naming an agent you do not have is said
   too, and the run does not start until it is made.
2. The run is its own process (`python -m halo_harness.crew.try_flow`) in a **throwaway copy** of the project (a
   detached git worktree of its last commit, removed after), as an agent's Try it: a print-mode session whose agents
   are the workflow's, each spawned as a child. An ask is answered no and listed.
3. As it runs: each step's state, the agents that ran with their time, cost and what they handed on, each repeat's
   check ("round 1: the check said no -- 1 test fails"), and how many rounds and why it stopped. **Stop** ends it.
4. A run that ends while you are elsewhere is an **Attention** row ("Try it finished: workflow <name>"); open lands on
   the workflow and its run.

## The builder on this tab

The box docked at the foot is the same builder as on 1 · Agents ([the builder](STUDIO-builder.md#the-builder)) with
its own conversation. Type "make a review workflow: my-reviewer, then tester, repeat until the tests pass, at most 3
times": **one preview** -- a create line for the workflow, a line per step, and, for an agent you do not have, a
**proposal card** with **make it** (the agent form, filled in; Save there brings you back and takes that agent's lines
out of the preview). The steps show as dashed **ghost steps** in the form and in the drawing, and a new workflow as a
dashed row in the list. One request may touch agents and workflows: one preview, one Apply, one Undo.
A finished plan's **Make a workflow from this plan** ([Plan a project](PLANNER.md#from-a-plan-to-a-workflow)) hands this
same preview its rows, made by Halo's code with these tools: drawn in the planner's column, its Apply and Undo the builder's own.

A line that lets an agent do more is amber and never ticked for you, a step's agent included; **a workflow line widens
nothing by itself** (what its agents may use is in each agent's own file). The tools here are `workflow_make`,
`workflow_change`, `workflow_copy`, `workflow_remove`, `step_add`, `step_change`, `step_move`, `step_remove`, plus
`try_agent` / `try_workflow`, which start the same throwaway run as the Try it button and write nothing (that run's
cost is the run's, not the builder's). The builder's daily cap covers its calls on every tab.

## What runs underneath: the step runner

`halo_harness/crew/runner.py` (with `runner_text.py`, `runner_when.py`; the session side in `runner_session.py`):

- **A step** spawns each of its agents as a child through `agent/subagent.py`, the Agent tool's own path, with the
  spec `crew/spec.py` builds from the agent's file. Several agents of one step run at the same time. Each child shares
  the session's permission engine and is never more permissive than the session. The agent a step names is that agent:
  its role, instructions and tools are its own, never routed to another by the words of its request (3.6.0.32).
- **The hand-on**: each agent's reply under its name is the next step's input, with that step's "Gets" words.
- **When it runs**: `always`; `{needs: [...]}` -- the request and its files need it (the router's needs: a PDF, an
  image, audio, video, a plan, a review, research; another word must be in the request); `{says: [...]}` -- the request
  says one of the words; `ask` -- only when the request names the step or one of its agents. A skipped step says why.
- **Repeat until**: after the step, ONE yes/no call ("Is this true now: <until>?") by the agent its `by` names
  ("checked by" in the form), else by the step's last agent; its first word decides. No: the step runs again with
  what it handed on and what that agent said when it answered the check (at most 1,200 characters of it), up to
  `max` rounds (default 3, never more than 10). An agent asked that did not make the change is asked to say, on a no,
  what is wrong and where, in at most ten lines. The receipt says how many rounds and why it stopped, and names the
  agent the check was asked of ("tester said yes to the check after round 2", "at most 3 times: tester never said yes
  to the check"; when the check call itself failed: "at most 3 times: coder did not answer the check (<the error>)").
  A check asked once (`max: 1`) says it plainly: "tester said yes to the check", "tester said no to the check". Only
  a step's own check sends work back to that step; a later step never does, and a test step with a check of its own
  (as in `test-first`, `bug-fix` and a plan's workflow) decides the run's outcome with the step before it.
  **What a repeat costs**: up to `max` times the step, plus one
  check per round -- the band's high end counts them.
- **The caps**: before every call the run checks the workflow's own `max_usd` (when its file sets one) and the
  session's cap (the lineup's budget left). Reaching either stops the run with one plain line and what was done so far;
  a child still running is stopped when its cost passes what is left.
- **Before any model call**, a step naming an agent that does not exist, or one whose file has a problem, stops the run
  with the problem line.
- **What Live sees**: the workflow is a node under the agent that ran it, each child is drawn as the workflow's, the
  hand-off and the result are talk between them (the frames Live draws for every sub-agent); a Try it run also writes
  `crew` frames for its record.
- `own_copy: true` makes no copy: a run changes the files of the folder it runs in (each agent with `more.worktree`
  gets its own worktree, as anywhere else). Where Halo shows a workflow whose file sets it (`halo workflows list` and
  `show`, the form's What it costs and writes) one line says so; the file stays as you wrote it. The `code` that
  ships with Halo no longer sets it (3.6.0.32).

## How a run ended, whether it did the task, and how that is known (3.6.0.32)

Every run says three things apart, in the same words wherever its end is shown (the receipt's first line, the last
line `halo workflows run` prints, the Workflow tool's result, Run it's notification, Live's row, the Try it record,
the Map's box, on Auto the run's member in its group, and the run's end line in the workflow's own lane in the Feed):
`ran to its end · task: not known · verified: none (a check could not run) · not a success`. The words name classes
and hold no count (3.6.0.44): the counts are on the line under them (`commands that ran: 0 · refused: 4 (4 blocking, 0
recovered)`) and on each step's own line. In the Feed the run's end line is the last line of the workflow's lane, or
the last but one when the line that names each check's answer an assessment stands under it (see below). No view
says `failed` for a run that ran to its end, and since 3.6.0.40 none marks it so: such a run gets a faint □ and a calm
edge, a run stopped by you or at a cap the stopped ■, and only a run that failed the red ✕; only a success is drawn
done (green). One place keeps the ✕: the Workflow tool's line in main's lane, because the tool's result is an error
for main whenever a run is not a success. On Auto a group counts a run that ran to its end without a success as
`not a success`, in the calm colour; a stopped run counts as `stopped`, and a run that failed as `failed`. These
marks are tested on stand-ins (in node, and in headless Chrome on Linux). Real runs from Studio on 3.6.0.40, driven
by a script, drew ✓ and a green edge for a success, the faint □ on the Feed and the calm edge on the run's box for a
run that ran to its end without one, and the stopped ■ on the Feed in one of two runs stopped from Studio; in one
more, which failed at its first step, the Feed drew the red ✕. Later real runs from Studio, driven by a script, drew
on the Feed the green ✓ of a success on 3.6.0.43's and 3.6.0.44's tags, the faint □ of a run that ran to its end
without one on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags, both also in real runs of 3.6.0.44's code before its tag,
and the stopped ■ in the run stopped from Studio on each of those three tags (`rc3642/SS`, `rc3643/SS`, `rc3644/SS`)
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#studio)).

- **how it ended**: `ran to its end` (every step ran), `failed`, `stopped at a cap`, `stopped by you`. Running to its
  end is never a success by itself. Studio's Stop on a running run's row asks first ("Stop bug-fix at its next
  step?"), then ends the run `stopped by you` before its next step or round; the call running then ends as it would
  (3.6.0.40: before, the run went on to its end). Tested on stand-ins, and seen in five real runs where a script
  pressed it in the page: two on 3.6.0.40, and one each on 3.6.0.42's, 3.6.0.43's and 3.6.0.44's tags (`rc3642/SS`,
  `rc3643/SS`, `rc3644/SS`).
- **the task**, per step and for the run: `met` (its check said yes), `not met` (its last answer was a no), `not
  known` (the check was never answered, its answer was neither a yes nor a no, the step never reached it, or its check
  could not run: see below), `no check` (the step has none; a skipped step too). The run: not met when any step is;
  else not known when any step is; else met when a step had a check.
- **how that is known**: `self-reported` (an agent of the workflow answered the check: its own assessment, the only
  kind a workflow has today) or `none`. The list also names `separate execution`, `cross-model`, `mechanical` and
  `human`; no run makes them yet.

**A check that could not run** (3.6.0.33). A step whose check was answered yes or no leaves its task `not known` when
both hold: the agent that answered the check has a refused command anywhere in the step (in any round) that no later
command of it recovered (by the rule of kinds, below), and no command of that agent ran to its end in the round that
decided the step (one that only reads does not count). Its answer then rests on nothing it could run, whatever the
answer was. The step's own line then reads `task: not known, none (its check could not run: N commands refused)`, N
being that agent's refused commands in the step, and the run's words read `verified: none (a check could not run)`, the
same words for one such step or several and for any N (3.6.0.44; before, the run's words carried the counts: `none (its
check could not run: N commands refused)`, or `none (K checks could not run: N commands refused)` for K such steps, so
two runs that ended alike read differently there: two real runs of one workflow on 3.6.0.43's tag, each with its task
not known, said `30 commands refused` and `19 commands refused`). The run's new words are tested on stand-ins; two real
runs of `bug-fix` on 3.6.0.44's code before its tag, without consent, both read `task: not known · verified: none (a
check could not run)`, with 42 and 39 refused calls (`pre3644/A` from a terminal, `pre3644/SB` from Studio). On
3.6.0.44's tag four real runs of `bug-fix` read the same (on Windows, on one cloud model, driven by a script):
`rc3644/A` and `rc3644/C` from a terminal without consent, with 40 and 33 refused calls, `rc3644/N` from a terminal
with consent for its coder alone, with 51 (all its tester's), and `rc3644/SB` from Studio's Run it without consent,
with 25; so did the first run of `rc3644/SD`, of a workflow made from a plan, from Studio's Run it without consent,
with 94. A yes given that way is not `met`, and a no given that way is not `not met`: a refusal
alone does not show that the work failed. The answer is still shown as it was given (`tester said no to the check`).
When a command of that agent did run to its end in the deciding round (its tests ran, then another command was
refused), its answer stands (`met` or `not met`) and the refusal stays listed as blocking, so a met run exits 3. Halo
counts kinds, not commands: any command of that agent that ran to its end there counts, whether or not it was the
check's own. A refused change (Edit, Write) does not do this: a change is not a check, and it stays a blocking refusal.
The run's how-it-is-known is `self-reported` only when its task is met or not met; a run whose task is not known, or
has no check, reads `none`.

**One model is one assessment.** The receipt names, per step, the agent that answered its check and the model it ran
on (when Halo knows it), and the run's record keeps the models its agents ran on. When every agent of a run ran on
one model, the receipt says so in one line: each check's answer is then an assessment by an agent on that model, not
independent evidence. A second agent on the same model is a separate assessment, not a second kind of proof. That line
reads `every agent of this run ran on <model>: each check's answer is an assessment by an agent on that model, not
independent evidence`. When the agents of a run ran on more than one model (3.6.0.43) and at least one check was
answered yes or no, one line says so and names each such check, who answered it and on which model (` on <model>` is
left out where Halo does not know it): `the agents of this run ran on 2 models: each check's answer is an assessment
by the agent that gave it (step 1: coder on <model>; step 3: tester on <model>)`. A step's line, after `its check
answered by <agent> on <model>`, now also says, for a check answered yes or no, when that agent checked its own work
(it is one of the step's own agents: the step's last agent answers its check unless the step names another) and when
it ran on the same model as another of the step's agents, whose work it checked: `coder checked its own work`,
`tester ran on the same model as coder, whose work it checked`, or `tester checked its own work and ran on the same
model as coder, whose work it checked`. These words are tested on stand-ins. In real runs on 3.6.0.43's tag, from a
terminal (`halo workflows run`, on Windows, driven by a script), the receipt printed the one-model line, the line for
agents on 2 models (one run, of a workflow made from a plan) and the first two forms of a step's words. In real runs
on 3.6.0.44's tag from a terminal the same way, and in one of 3.6.0.45's code before its tag (`pre3645/B`), the
receipt printed the one-model line and the first two forms again, and not the line for agents on 2 models. No real
run has printed the third form yet.

**In Studio that line stands with the run's end words** (3.6.0.44). A run a session makes on the step runner (from Run
it, or by the Workflow tool) now carries the line that names each check's answer an assessment where Studio shows the
run's end: in the Feed it is the line under the run's end line (shortened to 260 characters unless **Full output** is
on), and the head of the Feed of Agents → 4 · Live says it whole under its first line while that Feed shows the run
alone (a click on the run's name in one of its rows; on Auto not a click on the run's member). Run it's notification
at the run's end is the whole receipt (its first line and each line `halo workflows run` prints under it, down to what
the workflow handed back), and the run's record keeps the line (`assessment`) and the receipt's lines (`receipt`).
When no such line is due (no model is known, or the agents ran on more than one model and no check was answered yes or
no), none is drawn. Tested on stand-ins: the record, the run's node and the notification in a test of a session's run,
the Feed's two lines in headless Chrome on Linux; no test holds the head's line. Six real runs of 3.6.0.44's code
before its tag kept the line and the receipt's lines in the run's record and showed the run's end line and that line
as the Feed's last two rows; two of them showed the head's line, and Run it's notification was not looked at
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#not-run-for-real-for-this-release)). On 3.6.0.44's tag seven real runs from
Studio's Run it, driven by a script, did the same (`rc3644/SA`, `SB`, `SG`, `SS` and `SE`, the second run of
`rc3644/SD` and the plan's run of `rc3644/sitting_2026-12-26/A`), and the first run of `rc3644/SD` kept the line in
its record; in the plan's run the head showed the line too, and Run it's notification was again not looked at.

Beside them, facts read from each agent's own record, never from its words: the commands that ran to their end in the
round that decided each step (its last round), and every refused call (step, round, agent, tool, and why: nobody could
be asked, your session's mode refuses it, a hook refuses it, or a rule refuses it). A refusal is **recovered** only when
the refused thing later happened in its step: a call of the same kind (a command for a command, a change for a change)
ran to its end after it, by the same agent in the same round or in a later round of the step. Halo counts kinds, not
commands: a refused test run followed by a different command reads as recovered, so whether the task was done rests on
the checks' answers (the builder's, and the tester's own: each an assessment by the agent that gave it). A later round that ran nothing of that kind recovers nothing, and neither does a command that only reads (one that runs in every mode, such as
`git status` after refused tests), nor a TaskStop the tool answered with its own error (it stopped nothing); that
refusal, like any other, is **blocking**. A command that ran after a refused
change recovers nothing either: Halo cannot know that the command made that change, so the run lists the refused
changes and is not counted a success (in a home that refuses changes, give the session a mode that lets them run:
your own `permission_mode`). A command an agent sent to the background (`run_in_background`) only started, so it is
not counted as one that ran. One that Halo moved to the background when it reached its time limit is counted as one
that ran, though it had not ended: in a real run on 3.6.0.44's tag (`rc3644/D`) step 3's `commands that ran: 10`
holds such a command of its tester, which its TaskStop stopped later.
Recovered ones are listed and change nothing.

**Nothing is called recovered in a run that did not do its task** (3.6.0.44). When a run ends with its task `not met`
or `not known`, every refused call of the run is listed as blocking, in the run's counts and under each step (`refused:
47 (47 blocking, 0 recovered)`): nothing shows that a later call made good a refused one when the task was not done.
"Recovered" is said only in a run whose task is met or that has no check, where one refusal that stays blocking is what
makes the run not a success. Each step's outcome is decided first, by the rule of kinds above, and this listing changes
no step's outcome, not the run's, not whether it is a success and not its exit code (2 when it ran to its end, 1 when
it did not, either way). A step whose check could not run then counts every refused command of the agent that answered
it. While a run still runs, the frame of a step that has ended holds its refusals as the rule of kinds gave them; at
the run's end such a step's frame is sent again with the list as it stands (the Try it record keeps the later one).
Before 3.6.0.44 the rule of kinds also spoke in these runs: a real run on 3.6.0.43's tag whose two checks could not run
read `refused: 47 (45 blocking, 2 recovered)`: two refused Globs of its tester, because a later Glob of that agent ran
in the step. The new listing is tested on stand-ins; `pre3644/A` and `pre3644/SB`, named above, read `refused: 42 (42
blocking, 0 recovered)` and `refused: 39 (39 blocking, 0 recovered)`. On 3.6.0.44's tag the four runs of `bug-fix`
named above read `refused: 40 (40 blocking, 0 recovered)` (`rc3644/A`, two Globs of its tester among them), `33 (33
blocking, 0 recovered)`, `51 (51 blocking, 0 recovered)` and `25 (25 blocking, 0 recovered)`, the first run of
`rc3644/SD` `refused: 94 (94 blocking, 0 recovered)`, `rc3644/K`, whose task was not met, `refused: 1 (1 blocking, 0
recovered)`, and `rc3644/D`, whose task was not met, `refused: 6 (6 blocking, 0 recovered)`: five of them are its
tester's refused commands in step 1, after which other commands of that agent ran in the same round, so the rule of
kinds alone would read them as recovered.

**A TaskStop that names nothing running** (3.6.0.43). TaskStop stops a background shell or a helper by its id. One
that names nothing running (no id, or an id that is no shell or helper of the session, such as `done` or `None`) is
not asked about in `halo workflows run`, or in a run from Studio's Run it whose settings hold no `PermissionRequest`
hook for any tool: it runs, stops nothing, and the agent gets the tool's own error (`Either task_id or shell_id is
required`, or `Unknown shell_id/task_id 'done'. Known background shells: (none)`), so it is not a refused call and
blocks nothing. One that names a helper of the session, running or ended, is asked about as before,
so where nobody can answer it is refused and listed, and it blocks unless a later TaskStop in its step was carried out
(one the tool answered with its own error, as it answers one that names nothing, does not count). So was one that
names a background shell of the session until 3.6.0.44: since then it is not asked about where one that names nothing
running is not, and it runs: a shell still running is stopped (tested on stand-ins; seen in one real run on
3.6.0.44's tag, `rc3644/D`, from a terminal, with consent, where the tester's TaskStop for a shell of its own ran and
the tool answered `Stopped background job <id>.`:
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-a-background-shell-36044)). A rule of
yours for TaskStop decides it as before. In the real runs on 3.6.0.42's tag the receipts list 53 refused TaskStop
calls in ten runs; each one whose input the records keep named nothing running, and in four runs whose task was met
they alone made the run not a success. The rule for one that names nothing running is tested on stand-ins, and in two
real runs on 3.6.0.43's tag (one from a terminal, one from a press of Run it in Studio's page) such calls ran, each
answered with the tool's own error, and none was listed as refused; the calls, and where the rule holds, are in
[ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#a-taskstop-that-names-nothing-running-36043).

A run is **a success** only when it ran to its end, its task is met or it has no check, and no blocking refusal stands.
Only a success is drawn done (green). `halo workflows run` exits with one of four codes (the same sentences as
`halo workflows run --help` and [COMMANDS-workflows.md](COMMANDS-workflows.md#halo-workflows)):

- **0** a success: it ran to its end, its task was met or it has no check, and no refused call blocked a step
- **1** it did not run to its end (it failed, stopped at a cap or was stopped by you), or it could not start
- **2** it ran to its end and its task was not met or is not known; a check that could not run (the commands of the
  agent that answered it were refused) leaves the task not known, so it gives 2
- **3** it ran to its end and its task was met or it has no check, but a refused call blocked a step

Halo's own errors also exit 2, each with one line and without a run's end words: before the command is reached,
when Halo's own folder cannot be read, written or made (no run existed then); and while a command runs, when a file
of Halo's own cannot be read or written or a setting cannot be saved. A run that ran to its end always prints its
end words as its last line.

A stop from the keyboard (Ctrl+C; Ctrl+Break too on Windows) while `halo workflows run` runs ends the run as `stopped by
you`, which did not run to its end and gives **1**, with its receipt written and printed in the same words as every other
end (3.6.0.33).

## Commands without asking, for one run (3.6.0.32)

An agent whose careful setting asks before commands cannot ask you during a run, so each command it would be asked
about is refused where nobody can answer: where no `PermissionRequest` hook in your own settings answers it. In a run
from Studio's Run it such a hook is asked first, and an allow or a deny from it decides the call (read in the code, not
run); `halo workflows run` refuses the call before any hook. A Bash command that only reads (`git status`, `ls`, `cat`)
is not asked about: every mode allows it, so it runs without consent, and it can read files outside the run's folder. A
command with a redirect (`2>/dev/null` too), a `$(...)`, a backquote or a path before the program's name is not read as
one that only reads, so it is asked about: in Studio runs on 3.6.0.43's tag, and in one on 3.6.0.44's tag (`rc3644/SD`,
its first run), such reads of an agent without consent were refused. Your rules still hold for a command that only
reads (a deny or ask rule for the command, a Read rule for a path Halo can read in it). Nor is a TaskStop that names
nothing running (3.6.0.43) or a background shell of the session (3.6.0.44) asked about in `halo workflows run`, or in a
run from Studio's Run it whose settings hold no `PermissionRequest` hook for any tool: where its mode would ask, it
runs without consent. One that names a helper of the session is still asked about, so where nobody can answer it is
refused, and consent does not lift it
([what a run's receipt lists](#how-a-run-ended-whether-it-did-the-task-and-how-that-is-known-36032)). For one run you
can let named agents of the workflow run commands without being asked:
`halo workflows run <name> "<request>" --allow-commands coder,tester`, or the ticks on Studio's Run it form (one per
agent that asks, all off). It is off by default, and nothing else can give it: not the Workflow tool a model calls, a
map, Try it or a pack's run. Before the first step one line says who has it and whose asks will be refused (in a
session whose own mode is `plan` or `dontAsk` it says that consent takes no effect: consent answers only a mode's ask
about a command, and neither mode asks about one; in both a Bash command that only reads runs, as in every mode, and
each command that `default` would ask about is refused); each step line counts the commands that ran under it. Since
3.6.0.45 the record marks each of them too: the result line of such a command in its agent's session log
(`subagents/agent-<id>.jsonl` in the session's folder) carries `allowed_by: consent`. A command the mode itself allows
(a Bash command that only reads, for one) is not counted under consent and carries no mark; neither does a result line
that Halo writes in place of a missing one, for a call left unanswered when its turn was cut off or its process ended
hard ([KNOWN-LIMITS.md](KNOWN-LIMITS.md)).

What it allows: a command (Bash, PowerShell) of that agent that a permission mode would ask about (the agent's own
careful setting, or your session's own mode), whatever mode your session is in. What it never allows: a call a deny
rule refuses, a call an ask rule of yours names (asked, so refused where nobody can answer), a command that writes
where an ask rule of yours for changes points (a place Halo can read in the command's own text), a command reaching a
path a Read or Edit rule denies (a path Halo can read in the command's own text), a command your own PreToolUse hook
refuses or an enabled pack's policy refuses or asks about, a command sent to the background (its shell would outlive
the run), plan mode, `--restricted`, a tool the agent does not have, or any other agent of the run, a helper, a later
run or main. It never gives a wider mode: an agent that asks before changes is still asked before its Edit and Write
calls, so where nobody can answer those are refused.

**Run for real, or tested on stand-ins** (3.6.0.33; 3.6.0.40). A command under consent can itself change files, so a
refused Edit does not mean the file stayed as it was: a command of the same run may have made that change. Nor does a
refused command mean its work was not done: a deny or ask rule on a program's name refuses the commands in which Halo
can read that name, and a command that runs can do the same work by a route the rule does not see
([KNOWN-LIMITS.md](KNOWN-LIMITS.md#workflows-and-their-runs)). Of the list above, five items have been run for real (a
real model, a real run), each in its own run, each refused call listed in the run's receipt: an agent's Edit refused
under consent in a home at `default` (first on 3.6.0.32), a deny rule, a command that writes where an ask rule for
changes points (its refusal names the mode's ask, not the rule), another agent of the run (every command of the agent
not named refused while the named one's ran) and a later run without consent after one with it (every command refused).
Each of the five was seen on 3.6.0.39 and again on 3.6.0.40 (on Windows, on one cloud model), and each but the ask
rule's on 3.6.0.33 and 3.6.0.34 too (that one on 3.6.0.35). All five were seen again on 3.6.0.42's tag (on two cloud
models), on 3.6.0.43's tag (on one), where under the deny rule on `python` a consented command then ran the same
tests by the program's full path (the limit above), and on 3.6.0.44's tag (on one; `rc3644/E`, `D`, `K`, `N` and
`C`, from a terminal, driven by a script), where the deny rules refused six commands that named `python`, `python3`
or `py`, no command named the program by its full path, and the tests ran as `pytest`. In two real runs of
3.6.0.44's code before its tag (`pre3644/D`,
`pre3644b/D`) the tests ran as `conda run -n base python -m unittest` (the first, where the full path was refused as
well in both shells) and as `pytest` and `uv run pytest` (the second): each a tool that starts the program, which a
rule on its name does not see. A command sent to the background was refused under consent in one real run of 3.6.0.42's
code before its tag, with an agent's `needs` not yet passed on (three times; sent again in the foreground, it ran). Of
the rest, an agent's Write refused under consent was seen in a real run on 3.6.0.42's tag, beside its Edit, in a home
at `default`. Every other item is tested on stand-ins only today (the tests' scripted model in a scratch home): a call
an ask rule of yours names, a path a Read or Edit rule denies, your own PreToolUse hook, a pack's policy, plan mode,
`--restricted`, a tool the agent does not have, a helper and main. The mark on each command that ran under consent
(3.6.0.45) is tested on stand-ins and was seen in one real run of 3.6.0.45's code before its tag (`pre3645/B`): a run
from a terminal with consent for both agents, on Windows, on one cloud model, in which ten commands carried the mark,
the ten its three step lines counted, and five commands that only read carried none.

**A command can change files.** Consent for an agent's commands is consent for what those commands do: an agent that
may not edit can still write a file with a command (`echo ... > file`, `sed -i`). A path rule holds for a command only
where Halo can read the path in it (a redirect, `cp`, `mv`, `tee` and the like), not inside a program the command
starts (`python -c "..."`). A command can reach outside the folder it runs in: the folder is not a boundary. Name an
agent only when you would let it run any command your rules do not name. Consent is a permission, not a sandbox: what
Halo decides for a command and what it does not is in [ARCHITECTURE-permissions.md](ARCHITECTURE-permissions.md#what-these-rules-decide-and-what-they-do-not).

The consent is not kept as a setting anywhere and gives nothing to a later run; the record of the run says who had it
(its receipt names them, its step lines count the commands that ran under it, and since 3.6.0.45 the result line of
each such command in its agent's session log carries the mark).

A home with no `permission_mode` runs its sessions in `default`, and there, where nobody can answer, a run refuses its
agents' changes and every command they would be asked about (an agent never runs in a wider mode than its session; a
Bash command that only reads still runs); consent lifts only the named agents' commands, and your own
`permission_mode` setting decides about their Edit and Write calls.

## A hold before one step (3.6.0.37)

A run can wait for you before one of its steps. The hold is given when the run is started and is never stored in the
workflow file (a step's `hold` is not a field of a step). Two places give it:

- **Studio's Run it**: "Wait for me before:" where the run is confirmed, with "no step" (the default) and steps 2 to n
  by number and name. The pick saves itself, is kept for that workflow in this browser, and is shown before every run.
- **`halo workflows run <name> "<request>" --hold-before N`**: the terminal asks
  `Step N (<name>) waits for you. Go on? [y/N] `, and only y goes on. With no terminal to ask, the run does not start
  ([COMMANDS-workflows.md](COMMANDS-workflows.md#halo-workflows)).

One step a run; step 1 cannot hold; a step its "When it runs" skips holds nothing. Main's Workflow tool, a map's
workflow box and Try it give no hold. While a run waits no model is called and nothing is spent. In Studio its row
says `waiting for you before step N (<name>)` wherever the run is drawn (Live's row, the Map's box, the Feed's line),
and the button beside its Stop reads **Go on**: Go on runs the step; Stop ends the run as stopped. If Studio closes
while the run waits, the run ends as `stopped while waiting before step N (<name>)`. The hold is not a permission ask:
it answers no tool call and touches no permission rule. A hold before one stage of a pack workflow (Orchestra) is not
a thing yet.

## What ships with Halo

Eight workflows ship with Halo, read-only: Copy (or `halo workflows copy <name>`) makes one yours; `halo workflows run
<name> "<request>"` runs one as it is. Each uses only agents that ship with Halo. The most steps and checks a run makes
counts every round of a repeat and its check; each is one agent's whole turn, and its own tool calls, or a second ask
after an empty reply, are more model calls.

| Workflow | Its steps | Most steps and checks |
|---|---|---|
| `code` | coder makes the change, repeat until the tests that cover it pass (at most 3) | 6 |
| `plan` | planner turns the ask into numbered steps | 1 |
| `review` | reviewer, then tester (`always`) | 2 |
| `research` | researcher answers with sources | 1 |
| `media` | media-reader, when the task needs a PDF, images, audio or video | 1 |
| `test-first` (3.6.0.32) | coder writes only the failing test; coder makes it pass, repeat until the new test and the tests that cover the change pass, checked by tester (at most 3); tester runs the tests again (`always`) and is asked once whether they pass | 9 |
| `bug-fix` (3.6.0.32) | tester reproduces the bug and changes nothing; coder fixes it, repeat until the reproduction passes, checked by tester (at most 3); tester runs the reproduction and the tests again (`always`) and is asked once whether they pass | 9 |
| `idea-check` (3.6.0.32) | researcher looks at what exists (the repo, then the web) and what it would take, with sources; reviewer's verdict starts with go, needs clarification or stop, one line per reason | 2 |

`always` runs the step after the step before it ended, a repeat that never said yes too, as a step with no `when`
does; it does not run after a step that failed or past a cap. In `test-first` and `bug-fix` (3.6.0.37) the tester
answers the check of the coder's step: on a no the coder goes again with the tester's words, at most 3 times. The
tester's last step stays: it sends nothing back, and its answer to its own check decides the run's outcome with the
answer of the coder's step: a run is met only when both said yes. Either answer is an agent's assessment: the run
reads `verified: self-reported`. A copy of these made before 3.6.0.37 keeps its old steps (the coder checks itself).

## A session runs a workflow

A session's **Workflow** tool takes a saved workflow by name (`Workflow(name: "ship-a-fix", task: ...)`): yours or a
trusted project's (one that ships with Halo is copied first). A crew workflow's name wins over a square of the same name, it runs on
the step runner, and the receipt's first line says so: `crew workflow ship-a-fix · ran on the step runner · ran to its
end · task: met · verified: self-reported · a success · $0.0123 -- ...`, then the facts line and a line per step. The tool is offered when you have one, even with no square enabled.

## Routes

Every write is owner-only (the owner proof, [the shell](STUDIO-shell.md)); the write routes are in
`tests/fixtures/studio_write_routes.txt`.

| Route | What |
|---|---|
| `GET crew/workflows` | `{workflows, starters}`: name, for, steps, own_copy, max_usd, scope, new, problems, maps |
| `GET crew/workflow/<name>` | `{workflow, scope, path, problems, maps, writable, cost, writes, missing}` |
| `POST / PUT / DELETE crew/workflow/<name>` | make, save, delete one of yours (422 with the lines; 409 for one that ships with Halo, a name in use, a workflow on a map) |
| `POST crew/workflow-cost {workflow}` | the band, what it writes and the missing agents for the form as it stands |
| `POST crew/try {kind: workflow, body, request}` | starts a Try it on the step runner: `{try}`; progress on `/api/events` |
| `GET crew/run-asks/<name>` | `{workflow, asks, steps}`: the agents Run it's form offers a tick for (3.6.0.32); its steps' names, for "Wait for me before:" (3.6.0.37) |
| `POST crew/run {name, task, allow_commands?, hold_before?}` | Run it: a new session runs it; `allow_commands` the ticked agents (422 for one not of the workflow or with no command tool); `hold_before` the step it waits for you before (422 for step 1 or one that is not there) |
| `POST builder/ask {tab: workflows, ...}` | the builder on this tab (the rest as on 1 · Agents) |

Tests: `tests/test_step_runner.py` (side by side, hand-on, when, repeat-until, a check that never says yes, the caps,
a bad step), `tests/test_builder_workflows.py`, `tests/test_builder_injection.py`, `tests/test_crew_flow_api.py`
(the routes, the band, Try it on the mock upstream, the Workflow tool), `tests/test_studio_flows.py` (Chrome), and the
room rules over this tab in `tests/test_studio_room.py`.
