# Studio: the step runner under a workflow, and the Workflows tab's routes

Read this when you want to know what runs underneath a workflow (the step runner), what a repeat costs and what stops a run, or call the Workflows tab's routes yourself.

Part of [Halo Studio](STUDIO.md), which lists every part. Both sections stood in
[STUDIO-workflows.md](STUDIO-workflows.md) up to 3.6.0.44 and are here word for word; the tab itself, how a run ended,
commands without asking and what ships with Halo are still there.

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
