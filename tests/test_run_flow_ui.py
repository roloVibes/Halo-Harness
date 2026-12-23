"""tests.test_run_flow_ui -- Halo 3.6.0.6 P (batch 2, entries 2 and 3): Run it, the ONE control that starts a real run of a
crew workflow from Studio (ui routes/crew/flows/RunFlow.tsx; its words and rules in runWords.ts, its form in
runFlowStore.ts). Pure: node, every platform (tests/helpers/node_ts.py), plus the source facts that hold the views to it.

1. the words, word for word: Run it, Run, Cancel, the line before Run (with the folder), the receipt, Watch it in Live,
   the goal drawer's head "Workflows", the palette's "Run a workflow";
2. what a row is offered: an enabled pack's, yours and this project's are run by name; one that ships with Halo is not
   (Copy makes it yours); a row with problems is offered off, its hover the first problem; the request is POST crew/run
   {name, task} with the task trimmed; Run is on once a task is typed and nothing is under way;
3. every view that shows a workflow offers it through RunFlow (Workflows beside Try it, the goal drawer, the Pack
   Manager, a pack's section drawn by Studio, a workflow box on the Map, the palette), only runFlowStore.ts posts the
   route, and a pack page's scoped client is not given it.
Run: python -m tests.test_run_flow_ui
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
SRC = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src"
FLOWS = SRC / "routes" / "crew" / "flows"
WORDS = FLOWS / "runWords.ts"
LINE = ("Starts a new session in ~/work/shop that runs this workflow's steps on your models. It can change files there. "
        "Cost and time depend on the models its steps use.")


def node(body: str):
    from tests.helpers import node_ts
    js = f"const M = await import({json.dumps(WORDS.resolve().as_uri())});\nconst out = {{}};\n{body}\nconsole.log(JSON.stringify(out));"
    return node_ts.run(js)


@test
def test_the_words_are_the_rulings(ctx: Ctx):
    got = node("""
out.words = [M.RUN_IT, M.RUN, M.CANCEL, M.WATCH, M.RUN_HEAD, M.RUN_A_WORKFLOW, M.RUN_PATH];
out.line = M.runLine('~/work/shop');
out.started = M.startedLine('3f9c2a1b');
""")
    ctx.check(f"the buttons, heads and route, got {got.get('words')}",
              got.get("words") == ["Run it", "Run", "Cancel", "Watch it in Live", "Workflows", "Run a workflow", "crew/run"])
    ctx.check(f"the line before Run, word for word, got {got.get('line')!r}", got.get("line") == LINE)
    ctx.check(f"the receipt, got {got.get('started')!r}", got.get("started") == "Started: session 3f9c2a1b.")


@test
def test_what_each_row_is_offered_and_the_request(ctx: Ctx):
    got = node("""
const rows = [{name: 'doc-review--review-docs', scope: 'pack', problems: []}, {name: 'mine', scope: 'yours'},
              {name: 'here', scope: 'project', problems: []}, {name: 'code', scope: 'starter', problems: []},
              {name: 'broken', scope: 'yours', problems: ['step 1 names an agent that does not exist: ghost', 'second']}];
out.offers = rows.map((r) => M.offer(r));
out.runnable = M.runnable(rows).map((r) => r.name);
out.body = M.runBody('doc-review--review-docs', '  Review docs/a.md \\n');
out.can = [M.canRun('', false), M.canRun('  ', false), M.canRun('x', true), M.canRun('x', false)];
""")
    offers = got.get("offers") or []
    ctx.check(f"a pack's, yours and the project's are offered and on, got {offers[:3]}",
              offers[:3] == [{"show": True, "off": ""}] * 3)
    ctx.check(f"one that ships with Halo is not offered (Copy makes it yours), got {offers[3:4]}", offers[3:4] == [{"show": False, "off": ""}])
    ctx.check(f"a row with problems is off, its hover the first problem, got {offers[4:]}",
              offers[4:] == [{"show": True, "off": "step 1 names an agent that does not exist: ghost"}])
    ctx.check(f"the rows a view lists, got {got.get('runnable')}", got.get("runnable") == ["doc-review--review-docs", "mine", "here", "broken"])
    ctx.check(f"POST crew/run's body, the task trimmed, got {got.get('body')}",
              got.get("body") == {"name": "doc-review--review-docs", "task": "Review docs/a.md", "allow_commands": []})
    ctx.check(f"Run is on only with a task and nothing under way, got {got.get('can')}", got.get("can") == [False, False, False, True])


@test
def test_every_view_offers_the_one_run_it(ctx: Ctx):
    read = lambda p: p.read_text(encoding="utf-8")  # noqa: E731
    views = {"Workflows, beside Try it": (FLOWS / "FlowTry.tsx", "<RunItButton"),
             "the Run a goal drawer": (SRC / "routes" / "orchestra" / "WorkflowPicker.tsx", "<RunFlow"),
             "the Pack Manager": (SRC / "routes" / "packs" / "manager" / "Details.tsx", "<PackFlows"),
             "a pack's section, drawn by Studio": (SRC / "App.tsx", "<PackFlows"),
             "a workflow box on the Map": (SRC / "routes" / "crew" / "map" / "MapBox.tsx", "<MapRunIt"),
             "the palette": (SRC / "shell" / "commands.ts", "flowCommands()")}
    missing = [k for k, (p, mark) in views.items() if mark not in read(p)]
    ctx.check(f"every view offers Run it, these do not: {missing}", not missing)
    ctx.check("the Try it beside it is untouched (its button and words)",
              'data-testid="flow-try-send">Try it</Button>' in read(FLOWS / "FlowTry.tsx"))
    posting = sorted(str(p.relative_to(SRC)) for p in SRC.rglob("*.ts*") if "RUN_PATH" in read(p) and "api.post" in read(p))
    ctx.check(f"only runFlowStore.ts posts the route, got {posting}", posting == [str(Path("routes/crew/flows/runFlowStore.ts"))])
    others = sorted(str(p.relative_to(SRC)) for p in SRC.rglob("*.ts*") if '"crew/run"' in read(p) and p.name != "runWords.ts")
    ctx.check(f"no other file names the route, got {others}", not others)
    ctx.check("a pack page's scoped client is not given the route", "crew/run" not in read(SRC / "packlib" / "scoped.ts"))


@test
def test_watch_it_in_live_is_not_held_on_an_empty_drawing(ctx: Ctx):
    """Batch 2 repair (the checker's first finding): Watch it in Live lands on Agents -> 4 · Live with the pointer over the
    drawing, and the drawing kept "under the pointer" (runFrame.ts useHeld, 3.6.0.2 R12) was its first one: no box at all,
    so the run's group was never drawn until the pointer left. A drawing with no box is never held (drawnAll), in Agents'
    Live and in Session's drawer alike."""
    from tests.test_map_groups import _stubbed
    js = """const d = m.drawnAll;
console.log(JSON.stringify([d([], {}), d([{id: "main"}], {main: 107}), d([{id: "main"}, {id: "group:1"}], {main: 107}), d([{id: "a"}], {})]));"""
    got = _stubbed("routes/crew/map/runFrame.ts", js)
    ctx.check(f"no box: nothing to hold; every box measured: held; one unmeasured: not yet, got {got}", got == [False, True, False, False])
    read = lambda p: p.read_text(encoding="utf-8")  # noqa: E731
    ctx.check("Agents -> 4 · Live holds only a drawing with its boxes measured (drawnAll)",
              "useHeld<G>(held, map, fresh, drawnAll(fresh.boxes, heights))" in read(SRC / "routes" / "agents" / "LiveDraw.tsx"))
    ctx.check("Session's Live drawer the same",
              "drawnAll(live.boxes, heights))" in read(SRC / "routes" / "session" / "MapDown.tsx"))


@test
def test_run_its_ticks_are_off_say_what_they_do_and_send_the_list(ctx: Ctx):
    """Package R ruling 6: the form offers one tick per agent that asks before commands (GET crew/run-asks, read before
    the form opens: nothing moves), all off, and one line of what a tick means; Run sends exactly the ticked list.
    Wrong builds caught: a tick on by default, a list sent with an unticked agent, a line that calls the folder a
    boundary or a sandbox."""
    got = node("""
out.line = M.CONSENT_LINE; out.label = M.tickLabel('coder'); out.path = M.asksPath('plan-x');
out.none = M.runBody('plan-x', ' go ');
out.one = M.runBody('plan-x', 'go', M.toggled(['coder', 'tester'], [], 'coder'));
out.both = M.toggled(['coder', 'tester'], ['tester'], 'coder');
out.off = M.toggled(['coder', 'tester'], ['coder', 'tester'], 'coder');
""")
    ctx.check(f"the line, word for word, got {got.get('line')!r}", got.get("line") ==
              "A tick lets that agent run its commands without asking you, in this run only. A command can reach outside the folder it runs in.")
    ctx.check(f"the tick's words and the route, got {got.get('label')!r} {got.get('path')!r}",
              got.get("label") == "coder runs commands without asking" and got.get("path") == "crew/run-asks/plan-x")
    ctx.check(f"nothing ticked: an empty list; one ticked: that one; in the form's order; untick: out; got "
              f"{got.get('none')} {got.get('one')} {got.get('both')} {got.get('off')}",
              got.get("none") == {"name": "plan-x", "task": "go", "allow_commands": []}
              and got.get("one") == {"name": "plan-x", "task": "go", "allow_commands": ["coder"]}
              and got.get("both") == ["coder", "tester"] and got.get("off") == ["tester"])
    low = str(got.get("line") or "").lower()
    ctx.check("the line never calls the folder a boundary or a sandbox", "boundary" not in low and "sandbox" not in low)
    store, form = (FLOWS / "runFlowStore.ts").read_text(encoding="utf-8"), (FLOWS / "RunFlow.tsx").read_text(encoding="utf-8")
    body = store[store.index("export async function openRun"):store.index("export function toggleAllow")]
    ctx.check("the ticks are read before the form opens, and it opens with none ticked",
              "await Promise.all([loadFolder(), api.get" in body and "asks, allow: [], steps," in body)  # P11: + its steps
    ctx.check("Run posts the ticked list; the form draws a tick per agent and the one line",
              "runBody(s.name, s.text, s.allow, s.hold)" in store and 'checked={s.allow.includes(a)}' in form  # P11: + the hold
              and "{CONSENT_LINE}" in form and "s.asks.map(" in form)


@test
def test_a_try_it_run_is_drawn_in_three_things_apart(ctx: Ctx):
    """Package R ruling 4 (FlowTry.tsx through flows/runTruth.ts): a step's lifecycle is never the bare word done, its
    task, how that is known and its facts are the receipt's own words, refused calls blocking first; the head is "a
    success" only for one, "not a success" for a run that ran to its end without one. Wrong builds caught: a raw state
    drawn, a met step without how it is known, a not-a-success run drawn as done."""
    from tests.helpers import node_ts
    mod = (FLOWS / "runTruth.ts").resolve().as_uri()
    got = node_ts.run(f"""const M = await import({json.dumps(mod)});
const s = {{state: 'done', outcome: 'met', verification: 'self-reported', commands: 2, consented: 1,
  refused: [{{round: 1, agent: 'coder', tool: 'Bash', why: 'nobody could be asked', kind: 'recovered'}},
            {{round: 2, agent: 'coder', tool: 'Write', why: 'a rule refuses it', kind: 'blocking'}}]}};
const out = {{states: ['done', 'skipped', 'capped', 'stopped'].map(M.stepState), truth: M.truthLine(s), lines: M.refusedLines(s),
  none: M.truthLine({{state: 'done', outcome: 'no check', verification: 'none', commands: 0}}), waiting: M.truthLine({{state: 'running'}}),
  heads: [{{state: 'done', success: true}}, {{state: 'failed', flow_state: 'done', success: false}}, {{state: 'failed', flow_state: 'failed'}},
          {{state: 'stopped'}}].map(M.runWord)}};
console.log(JSON.stringify(out));""")
    ctx.check(f"a step's lifecycle in words, got {got.get('states')}",
              got.get("states") == ["ran to its end", "skipped", "stopped at a cap", "stopped by you"])
    ctx.check(f"the step's task, how known and facts, got {got.get('truth')!r} {got.get('none')!r} {got.get('waiting')!r}",
              got.get("truth") == "task: met, self-reported · commands that ran: 2 (1 under consent) · refused: 2 (1 blocking, 1 recovered)"
              and got.get("none") == "task: no check · commands that ran: 0" and got.get("waiting") == "")
    ctx.check(f"refused calls, blocking first, got {got.get('lines')}", got.get("lines") == [
        "refused (blocking): round 2, coder, Write: a rule refuses it", "refused (recovered): round 1, coder, Bash: nobody could be asked"])
    ctx.check(f"the head: a success only for one, got {got.get('heads')}",
              got.get("heads") == ["ran to its end · a success", "ran to its end · not a success", "failed", "stopped by you"])
    src = (FLOWS / "FlowTry.tsx").read_text(encoding="utf-8")
    ctx.check("FlowTry draws the step's state, its truth line, its refused calls and the head through runTruth.ts",
              "{stepState(s.state)}" in src and "truthLine(s)" in src and "refusedLines(s)" in src and "{runWord(r)}" in src
              and "{s.state}</span>" not in src)


@test
def test_a_map_boxs_run_that_is_not_a_success_is_not_drawn_done(ctx: Ctx):
    """Package R ruling 4 (map/overlayBlocks.ts): a workflow box's run on the Map is drawn done only for a success; a
    run whose end frame says it ran to its end but is not a success is never drawn done. 3.6.0.40: drawn as it ended:
    such a run is `ended`, one stopped by you or at a cap `stopped`, and only a run that failed `failed` (on v3.6.0.39
    every end that was not a success was drawn failed: the gate saw the failed mark on a run that ran to its end and on
    a stopped one). Wrong builds caught: the block drawn from the lifecycle alone; every such end drawn failed."""
    from tests.helpers import node_ts
    mod = (SRC / "routes" / "crew" / "map" / "overlayBlocks.ts").resolve().as_uri()
    got = node_ts.run(f"""const M = await import({json.dumps(mod)});
const m = {{boxes: [{{id: 'b1', workflow: 'ship'}}], lines: []}};
const ev = (state, success) => [{{event: 'map_step', data: {{workflow: 'ship', box: 'b1', kind: 'start', steps: ['Make']}}}},
  {{event: 'map_step', data: {{workflow: 'ship', box: 'b1', kind: 'step', n: 1, name: 'Make', state: 'done'}}}},
  {{event: 'map_step', data: {{workflow: 'ship', box: 'b1', kind: 'end', state, success}}}}];
console.log(JSON.stringify([['done', false], ['done', true], ['stopped', false], ['capped', false], ['failed', false]]
  .map(([s, ok]) => M.blocksOf(m, [], ev(s, ok), () => '').ship.state)));""")
    ctx.check(f"ran to its end, not a success: ended; a success: done; stopped by you or at a cap: stopped; failed: "
              f"failed, got {got}", got == ["ended", "done", "stopped", "stopped", "failed"])


WORDS_ABC = {"a": ("done", "done", True, "ran to its end · task: met · verified: self-reported · a success"),
             "b": ("failed", "done", False, "ran to its end · task: not known · verified: none (its check could not run: 4 "
                                            "commands refused) · not a success"),
             "c": ("failed", "failed", False, "failed · task: not known · verified: none · not a success")}


@test
def test_a_hold_is_picked_where_the_run_is_confirmed_and_its_row_says_the_waiting_words(ctx: Ctx):
    """P11 (3.6.0.37): Run it's form has one select, "Wait for me before:", with "no step" and steps 2 to n by number and
    name; the pick is kept for that workflow in the browser (a step no longer there reads as no step) and rides POST
    crew/run as `hold_before` (none: the body of before). While the run waits its row (paused, `square.hold`,
    crew/runner_hold.py on_row) says the waiting words wherever it is drawn -- Live's row (nowText), the drawer's head
    (headState), the Map's box (overlay `doing`), a group member's NOW (nowLine), the Feed's line and tag, Session's
    target -- never "paused" and never "thinking"; the Resume beside its Stop reads "Go on". Red before P11."""
    from tests.helpers import node_ts
    uri = lambda p: json.dumps((SRC / "routes" / p).resolve().as_uri())  # noqa: E731
    words = "waiting for you before step 2 (Check it)"
    got = node_ts.run(f"""const M = await import({uri("crew/flows/runWords.ts")});
const N = await import({uri("crew/live/nowWords.ts")});
const O = await import({uri("crew/map/overlay.ts")});
const L = await import({uri("crew/map/nowLine.ts")});
const P = await import({uri("fleet/pauseFact.ts")});
const node = {{agent_id: 'sq-1', parent: 'main', name: 'ship', kind: 'square', state: 'paused', pause_set: true,
              square: {{name: 'ship', engine: 'steps', hold: {json.dumps(words)}}}}};
const m = {{boxes: [{{id: 'b1', workflow: 'ship'}}], lines: []}};
const out = {{label: M.HOLD_LABEL, none: M.NO_HOLD, choices: M.holdChoices(['Write it', 'Check it', 'Ship it']),
  one: M.holdChoices(['Only']), key: M.holdKey('plan-x'),
  kept: ['3', '2', '1', '4', null, 'x'].map((s) => M.keptHold(s, ['a', 'b', 'c'])),
  body: M.runBody('plan-x', ' go ', [], 2), plain: M.runBody('plan-x', ' go '),
  live: N.nowText(node), head: N.headState({{state: 'paused', row: node}}, 'waits'), hold: N.holdWords(node),
  running: N.holdWords({{...node, state: 'running'}}), said: N.nodeWords(node),
  box: O.overlay(m, [node], [], 0).boxes.b1.doing,
  now: L.nowOf({{raw: 'paused', started: 0, ended: 0, hold: {json.dumps(words)}}}, 0).text,
  paused: L.nowOf({{raw: 'paused', started: 0, ended: 0}}, 0).text,
  go: P.pauseWord(node), resume: P.pauseWord({{state: 'paused'}})}};
console.log(JSON.stringify(out));""")
    ctx.check(f"the select's words and choices, got {got.get('label')!r} {got.get('none')!r} {got.get('choices')} {got.get('one')}",
              got.get("label") == "Wait for me before:" and got.get("none") == "no step"
              and got.get("choices") == [{"n": 0, "label": "no step"}, {"n": 2, "label": "2 · Check it"}, {"n": 3, "label": "3 · Ship it"}]
              and got.get("one") == [{"n": 0, "label": "no step"}])
    ctx.check(f"kept per workflow in the browser; a step not there reads as no step, got {got.get('key')} {got.get('kept')}",
              got.get("key") == "halo.run.hold.plan-x" and got.get("kept") == [3, 2, 0, 0, 0, 0])
    ctx.check(f"the body: hold_before when picked, the body of before when not, got {got.get('body')} {got.get('plain')}",
              got.get("body") == {"name": "plan-x", "task": "go", "allow_commands": [], "hold_before": 2}
              and got.get("plain") == {"name": "plan-x", "task": "go", "allow_commands": []})
    shown = {k: got.get(k) for k in ("live", "head", "hold", "said", "box", "now")}
    ctx.check(f"every place says the waiting words: {shown}", all(v == words for v in shown.values()))
    ctx.check(f"a plain pause still reads paused; a running row has no hold words, got {got.get('paused')!r} {got.get('running')!r}",
              got.get("paused") == "paused" and got.get("running") == "")
    ctx.check(f"the Resume beside Stop reads Go on for a hold, Resume for a pause, got {got.get('go')} {got.get('resume')}",
              got.get("go") == "Go on" and got.get("resume") == "Resume")
    src = {p: (SRC / "routes" / p).read_text(encoding="utf-8") for p in
           ("shared/liveTree.ts", "session/Live.tsx", "crew/map/Feed.tsx", "session/LiveTarget.tsx", "crew/flows/RunFlow.tsx",
            "crew/flows/runFlowStore.ts", "crew/map/overlayGroups.ts", "crew/map/GroupMember.tsx", "session/LiveSteer.tsx",
            "crew/map/BoxHead.tsx")}
    ctx.check("the Feed's line and tag, Session's row tag and target, a group member's NOW read the hold's words",
              'holdWords(r.a) || "paused: holds at its next step"' in src["shared/liveTree.ts"]
              and "said: nodeWords(r.a) || undefined" in src["session/Live.tsx"]
              and "said: nodeWords(a.row) || undefined" in src["crew/map/Feed.tsx"]
              and "return nodeWords(a) || String(a.state)" in src["session/LiveTarget.tsx"]
              and "hold: holdWords(r)" in src["crew/map/overlayGroups.ts"] and "m.life, m.hold)" in src["crew/map/GroupMember.tsx"])
    ctx.check("Session's steer row and the drawer's head say Go on through pauseWord",
              "pauseWord(a)" in src["session/LiveSteer.tsx"] and "pauseWord(r)" in src["crew/map/BoxHead.tsx"])
    ctx.check("the form draws the select from the start (read with the ticks) and the store keeps the pick in the browser",
              'data-testid="run-flow-hold"' in src["crew/flows/RunFlow.tsx"] and "{HOLD_LABEL}" in src["crew/flows/RunFlow.tsx"]
              and "localStorage.setItem(holdKey(" in src["crew/flows/runFlowStore.ts"]
              and "runBody(s.name, s.text, s.allow, s.hold)" in src["crew/flows/runFlowStore.ts"])


@test
def test_the_feed_lives_row_and_the_maps_box_say_the_runs_end_words(ctx: Ctx):
    """3.6.0.33 O2: the run's node in the agent tree carries `square.end` (crew/runner_session.py, run_truth.end_words);
    for (a) a success, (b) a run that ran to its end whose check could not run and (c) a run that failed: Live's row
    (nowWords.ts nowText), the Feed's last line for the lane (liveTree.ts, through nowWords.ts endWords), the Map's box
    (overlay.ts: its state row and its hover's now), the drawing's block (overlayBlocks.ts `words`, from the end frame)
    and the Try it head (runTruth.ts runWord) all say those words; only (a) is drawn done; none says "failed" for (b).
    Red on 8c03a0f3: Live's row read "failed: ...", the Map's box "done" (its children's rows) with no words."""
    from tests.helpers import node_ts
    uri = lambda p: json.dumps((SRC / "routes" / p).resolve().as_uri())  # noqa: E731
    got = node_ts.run(f"""const N = await import({uri("crew/live/nowWords.ts")});
const O = await import({uri("crew/map/overlay.ts")});
const R = await import({uri("crew/flows/runTruth.ts")});
const cases = {json.dumps(WORDS_ABC)};
const out = {{}};
for (const [k, [state, life, success, end]] of Object.entries(cases)) {{
  const node = {{agent_id: 'sq-1', parent: 'main', name: 'ship', kind: 'square', state, last_text: end,
                square: {{name: 'ship', engine: 'steps', end, life, success}}}};
  const kid = {{agent_id: 'a1', parent: 'sq-1', name: 'maker', state: 'done', crew: {{workflow: 'ship', step: 1, agent: 'maker'}}}};
  const m = {{boxes: [{{id: 'b1', workflow: 'ship'}}], lines: []}};
  const ev = [{{event: 'map_step', data: {{workflow: 'ship', box: 'b1', kind: 'end', state: life, success, words: end}}}}];
  const ov = O.overlay(m, [node, kid], ev, 0);
  out[k] = {{live: N.nowText(node), feed: N.endWords(node), box: ov.boxes.b1.end, doing: ov.boxes.b1.doing,
             drawn: ov.boxes.b1.state, block: ov.blocks.ship.words, tryit: R.runWord({{state, flow_state: life, success, words: end}}),
             running: N.endWords({{...node, state: 'running'}})}};
}}
console.log(JSON.stringify(out));""")
    for k, (state, life, success, end) in WORDS_ABC.items():
        g = got.get(k) or {}
        shown = {n: g.get(n) for n in ("live", "feed", "box", "doing", "block", "tryit")}
        ctx.check(f"({k}) every view says {end!r}: {shown}", all(v == end for v in shown.values()))
        ctx.check(f"({k}) drawn done only for a success: {g.get('drawn')}", (g.get("drawn") == "done") is success)
        ctx.check(f"({k}) a run under way has no end words yet", g.get("running") == "")
    src = {p: (SRC / "routes" / p).read_text(encoding="utf-8") for p in
           ("shared/liveTree.ts", "crew/map/LitBits.tsx", "crew/map/MapBox.tsx", "session/LiveRows.tsx", "session/DownBox.tsx",
            "crew/map/RunRows.tsx", "session/CostParts.tsx")}
    ctx.check("Live's drawing of the run's box (and Session's) ends with the end words; Cost's row never says failed",
              'data-testid="session-map-block-end">{end}' in src["crew/map/RunRows.tsx"]
              and 'a.square?.success ? "a success" : "not a success"' in src["session/CostParts.tsx"])
    ctx.check("the Feed's lane line, the Map box's state row and title, the Feed tag's hover and the drawing's hover "
              "read the end words",
              "squareEnd(r.a).slice(0, 300)" in src["shared/liveTree.ts"] and "{ob.end || STATE_WORDS[ob.state]}" in src["crew/map/LitBits.tsx"]
              and "ob?.end || STATE_WORDS[state]" in src["crew/map/MapBox.tsx"] and "who.said || who.state" in src["session/LiveRows.tsx"]
              and "blk?.words || ob?.end || litState(b, L.ov).end || STATE_WORDS[st]" in src["session/DownBox.tsx"])  # S5: + a helper's


@test
def test_the_drawers_head_for_a_runs_box_says_the_runs_end_words(ctx: Ctx):
    """3.6.0.33 R-S5 (the review's S5): the drawer's head for a clicked box (crew/map/BoxHead.tsx) prints `<name> ·
    <state>`; for a workflow run's node that ended it prints the run's end words (nowWords.ts headState, through the
    endWords helper Live and Cost use), so it never says "failed" for a run that ran to its end; any other agent keeps
    its state word. The Dismiss button is left exactly as it was. A stopped Try it's head (runTruth.ts runWord) says
    the record's whole words (R-S3). Red on 9c42af84: nowWords.ts has no headState; BoxHead printed the row's state."""
    from tests.helpers import node_ts
    uri = lambda p: json.dumps((SRC / "routes" / p).resolve().as_uri())  # noqa: E731
    got = node_ts.run(f"""const N = await import({uri("crew/live/nowWords.ts")});
const R = await import({uri("crew/flows/runTruth.ts")});
const cases = {json.dumps(WORDS_ABC)};
const out = {{}};
for (const [k, [state, life, success, end]] of Object.entries(cases)) {{
  const row = {{agent_id: 'sq-1', parent: 'main', name: 'ship', kind: 'square', state, last_text: end,
               square: {{name: 'ship', engine: 'steps', end, life, success}}}};
  out[k] = N.headState({{state, row}}, 'waits on you');
}}
const plain = (state) => N.headState({{state, row: {{state}}}}, 'waits on you');
out.others = [plain('failed'), plain('running'), plain('paused'), plain('waiting'), plain('')];
out.running_run = N.headState({{state: 'running', row: {{state: 'running', square: {{end: 'x'}}}}}}, 'waits on you');
const sw = 'stopped by you · task: no check · verified: none · not a success';
out.tryit = R.runWord({{state: 'stopped', words: sw}}) === sw;
console.log(JSON.stringify(out));""")
    for k, (_state, _life, _success, end) in WORDS_ABC.items():
        ctx.check(f"({k}) the head says {end!r}, got {got.get(k)!r}", got.get(k) == end)
    ctx.check(f"another agent keeps its state word, got {got.get('others')}",
              got.get("others") == ["failed", "running", "paused", "waits on you", "not started"])
    ctx.check(f"a run under way says its state, got {got.get('running_run')!r}", got.get("running_run") == "running")
    ctx.check("a stopped Try it's head says the record's whole words", got.get("tryit") is True)
    src = (SRC / "routes" / "crew" / "map" / "BoxHead.tsx").read_text(encoding="utf-8")
    # 3.6.0.33 S4 rewrote this check to the truth: Dismiss is still offered on the same rows, its title is dismissTitle's
    ctx.check("BoxHead takes its state words from headState, and Dismiss is offered as it was",
              "headState(a, STATE_WORDS.waiting)" in src and '{a.state === "failed" && !gone && (' in src
              and 'data-testid="map-feed-dismiss"' in src and "title={dismissTitle(a.name, r)}>Dismiss</Button>" in src)


@test
def test_every_other_place_that_names_a_runs_node_says_its_end_words(ctx: Ctx):
    """3.6.0.33 S5 (brief S, the sweep): a workflow run's node that ran to its end can also sit on a map of his as main's
    helper (its workflow no box of the map) or off the map (its parent on no box). The overlay hands each its run's end
    words (overlayBlocks.ts runEnd, through nowWords.ts endWords) and every place that printed the state word of such a
    row prints them instead: the box's face and hover (LitMini.tsx litState / LitFace, DownBox.tsx, MapBox.tsx), the
    helper's rows (LitBits.tsx), the drawer's list (FeedParts.tsx), the strip (Strip.tsx), the card's rows (StepIn.tsx),
    Session's steer target (LiveTarget.tsx, LiveSteer.tsx), the Agent panel's pill and its glance's kicker (Agent.tsx:
    the first of the three parts, the whole words on its hover), Session's Activity log (pload.ts) and the tag's hover in
    Agents -> 4 · Live's Feed (Feed.tsx, as Session's Feed already does). Red on bbe5f6e5: the helper and the stranger
    had no end words."""
    from tests.helpers import node_ts
    uri = lambda p: json.dumps((SRC / "routes" / p).resolve().as_uri())  # noqa: E731
    life, success, end = WORDS_ABC["b"][1:]  # its row state is the overlay's own: 'failed' in sq below
    got = node_ts.run(f"""const O = await import({uri("crew/map/overlay.ts")});
const sq = (id, parent) => ({{agent_id: id, parent, name: 'ship', kind: 'square', state: 'failed', last_text: {json.dumps(end)},
  square: {{name: 'ship', engine: 'steps', end: {json.dumps(end)}, life: {json.dumps(life)}, success: {json.dumps(success)}}}}});
const main = {{agent_id: 'main', parent: null, name: 'main', kind: 'main', state: 'running'}};
const m = {{boxes: [{{id: 'code', agent: 'coder'}}], lines: [{{from: 'main', to: 'code', when: 'always'}}]}};
const ov = O.overlay(m, [main, sq('sq-1', 'main'), sq('sq-2', 'ghost'), {{agent_id: 'h1', parent: 'main', name: 'x', state: 'failed'}}], [], 0);
console.log(JSON.stringify({{helpers: ov.helpers.map((h) => [h.aid, h.state, h.end || '']), strangers: ov.strangers.map((x) => [x.aid, x.state, x.end || ''])}}));""")
    # 3.6.0.40: such a node is marked as its run ended (`ended`, never failed); a plain helper that failed keeps failed
    ctx.check(f"main's helper that is a run's node carries its end words (marked as its run ended); another helper none, "
              f"got {got.get('helpers')}", got.get("helpers") == [["sq-1", "ended", end], ["h1", "failed", ""]])
    ctx.check(f"a run's node off the map carries them too (marked as its run ended), got {got.get('strangers')}",
              got.get("strangers") == [["sq-2", "ended", end]])
    src = {p: (SRC / "routes" / p).read_text(encoding="utf-8") for p in
           ("crew/map/LitMini.tsx", "session/DownBox.tsx", "crew/map/MapBox.tsx", "crew/map/LitBits.tsx", "crew/map/FeedParts.tsx",
            "crew/map/Strip.tsx", "crew/map/StepIn.tsx", "session/LiveTarget.tsx", "session/LiveSteer.tsx", "fleet/Agent.tsx",
            "crew/map/overlayBlocks.ts", "fleet/pload.ts", "crew/map/Feed.tsx", "fleet/Pip.tsx")}
    want = {"crew/map/LitMini.tsx": ["end: (h ? h.end : ov?.boxes[b.id]?.end) || \"\"", "{end || STATE_WORDS[st]}"],
            "session/DownBox.tsx": ["blk?.words || ob?.end || litState(b, L.ov).end || STATE_WORDS[st]", "${end || STATE_WORDS[st]}"],
            "crew/map/MapBox.tsx": ["helper.end || STATE_WORDS[helper.state]", "helper?.end || ob?.end || STATE_WORDS[state]"],
            "crew/map/LitBits.tsx": ["{h.end || STATE_WORDS[h.state]}"],
            "crew/map/FeedParts.tsx": ["{h.end || STATE_WORDS[h.state]}"],
            "crew/map/Strip.tsx": ["{x.end || STATE_WORDS[x.state]}"],
            "crew/map/StepIn.tsx": ["endWords(a) || STATE_WORDS[stateOf("],
            "session/LiveTarget.tsx": ["nodeWords(a) || String(a.state)"],  # P11: nodeWords = endWords, else a hold's
            "session/LiveSteer.tsx": ["has finished (${endWords(a) || a.state})", "${endWords(a) || a.state}${t.main"],
            "fleet/Agent.tsx": ["title={endWords(a) || undefined}", "(endHow(a) || String(a.state || \"?\")).toUpperCase()",
                                "(endHow(ref.a) || String(ref.a.state || \"\")).toUpperCase()"],
            "crew/map/overlayBlocks.ts": ["find((r) => endWords(r))"],
            "fleet/pload.ts": ["${endWords(r.a) || state}"],
            "crew/map/Feed.tsx": ["said: nodeWords(a.row) || undefined"],  # P11: nodeWords = endWords, else a hold's
            "fleet/Pip.tsx": ["pipMeta(ref.s, endHow(a) || a.state"]}  # 3.6.0.40: the pinned stream's line, not `failed`
    for p, needles in want.items():
        ctx.check(f"{p} says a run's node's end words where it said its state word", all(n in src[p] for n in needles))
    # R2-S5: the glance's kicker keeps its separator's space on both sides for every agent ("RUNNING · $0.0100")
    ctx.check("the glance's kicker reads '{STATE} · {cost}', a space on both sides of the separator",
              ".toUpperCase()} · {agentCost(ref.s, ref.a.cost_usd, ref.a)}</div>" in src["fleet/Agent.tsx"])


@test
def test_dismiss_on_a_runs_box_names_the_runs_end_words(ctx: Ctx):
    """3.6.0.33 S4 (brief S): Dismiss's title on the drawer's head said "Seen: {name} failed; this hides it here" for a
    workflow run's node that ran to its end; it says "Seen: {name}: {end words}; this hides it here" for a run's node
    (nowWords.ts dismissTitle, through endWords) and keeps "failed" for any other agent. Red on bbe5f6e5: nowWords.ts had
    no dismissTitle."""
    from tests.helpers import node_ts
    uri = json.dumps((SRC / "routes" / "crew" / "live" / "nowWords.ts").resolve().as_uri())
    got = node_ts.run(f"""const N = await import({uri});
const cases = {json.dumps(WORDS_ABC)};
const out = {{}};
for (const [k, [state, life, success, end]] of Object.entries(cases))
  out[k] = N.dismissTitle('ship', {{state, square: {{end, life, success}}}});
out.plain = N.dismissTitle('coder', {{state: 'failed'}});
out.how = Object.values(cases).map(([state, life, success, end]) => N.endHow({{state, square: {{end, life, success}}}}));
out.how.push(N.endHow({{state: 'failed'}}));
console.log(JSON.stringify(out));""")
    ctx.check(f"S5 how a run ended, for the Agent panel's pill and kicker: the first of its end words, got {got.get('how')}",
              got.get("how") == ["ran to its end", "ran to its end", "failed", ""])
    for k, (_state, _life, _success, end) in WORDS_ABC.items():
        ctx.check(f"({k}) Dismiss names the run's end words, got {got.get(k)!r}",
                  got.get(k) == f"Seen: ship: {end}; this hides it here")
    ctx.check(f"(b) never 'failed' for a run that ran to its end, got {got.get('b')!r}", "failed" not in str(got.get("b")))
    ctx.check(f"another agent keeps its words, got {got.get('plain')!r}", got.get("plain") == "Seen: coder failed; this hides it here")


# 3.6.0.40: every place that draws the mark of a workflow run's node (its glyph, its colour, its pill, its motion), the
# line that says it reads the one rule (nowWords.ts markState / runMark)
MARK_SITES = {"session/LiveRows.tsx": ['ended: "□"'],
              "session/Live.tsx": ["state: markState(r.a)"],
              "crew/map/Feed.tsx": ["state: runMark(a.row) || a.state"],
              "shared/liveTree.ts": ["text: squareEnd(r.a).slice(0, 300), state: markState(r.a)"],
              "session/LiveTarget.tsx": ['const state = t.ref ? markState(t.ref.a) : "";'],
              "session/CostParts.tsx": ['data-state={markState(a) || "none"}'],
              "fleet/Agent.tsx": ["data-state={badgeOf(markState(a))}"],
              "fleet/store.ts": ['switch (a ? markState(a) : "")', 'case "ended":'],
              "fleet/pload.ts": ["const state = markState(r.a);"],
              "session/DownBox.tsx": ['ended: "ended", stopped: "stopped"']}


@test
def test_a_runs_ended_node_is_marked_by_how_its_run_ended(ctx: Ctx):
    """3.6.0.40 (the gate on v3.6.0.39, fault 1): a workflow run's own row is `failed` for every end that is not a success
    (crew/runner_session.py), and every surface took the run's MARK from that row: a red ✕, a red line, a red pill, beside
    words that said "ran to its end" or "stopped by you". The mark now follows how the run ended (nowWords.ts markState,
    from `square.life` and `square.success`): done for a success, `ended` (a calm □) for a run that ran to its end
    without one, `stopped` (■) for a run stopped by you or at a cap, `failed` only for a run that failed; a row that is
    not a run's ended node (a run under way, a held run, any other agent, a row with no end words) keeps its own state.
    The Agent panel's pill maps a mark as it mapped a row's state, `ended` to its plain pill. Every place that draws such
    a mark reads the rule, and no style gives `ended` a colour of its own: each place's calm base draws it. Red on
    v3.6.0.39: nowWords.ts had no markState."""
    import re
    from tests.helpers import node_ts
    uri = json.dumps((SRC / "routes" / "crew" / "live" / "nowWords.ts").resolve().as_uri())
    got = node_ts.run(f"""const N = await import({uri});
const sq = (state, life, success, end = 'x') => ({{state, square: {{end, life, success}}}});
const plain = ['running', 'queued', 'waiting', 'paused', 'done', 'stopped', 'failed', ''];
console.log(JSON.stringify({{
  runs: [sq('done', 'done', true), sq('failed', 'done', false), sq('failed', 'stopped', false),
         sq('failed', 'capped', false), sq('failed', 'failed', false)].map(N.markState),
  live: [N.markState(sq('running', '', false)), N.markState({{state: 'paused', square: {{hold: 'w'}}}})],
  plain: plain.map((state) => N.markState({{state}})), want: plain,
  bare: N.markState({{state: 'failed', square: {{life: 'done', success: false}}}}),
  badge: ['running', 'done', 'ended', 'stopped', 'failed', 'waiting', 'paused', 'queued', ''].map(N.badgeOf)}}));""")
    ctx.check(f"a success done, ran to its end ended, stopped by you or at a cap stopped, failed failed, got "
              f"{got.get('runs')}", got.get("runs") == ["done", "ended", "stopped", "stopped", "failed"])
    ctx.check(f"a run under way and a held run keep their state, got {got.get('live')}",
              got.get("live") == ["running", "paused"])
    ctx.check(f"every other row keeps its own state, got {got.get('plain')}",
              bool(got.get("want")) and got.get("plain") == got.get("want"))
    ctx.check(f"a row with no end words keeps its state, got {got.get('bare')!r}", got.get("bare") == "failed")
    ctx.check(f"the pill: as a row's state mapped, ended plain, got {got.get('badge')}", got.get("badge") == [
        "running", "finished", "none", "stopped", "stopped", "interrupted", "interrupted", "none", "none"])
    for p, needles in MARK_SITES.items():
        text = (SRC / "routes" / p).read_text(encoding="utf-8")
        ctx.check(f"{p} draws a run's node's mark through the rule: missing {[n for n in needles if n not in text]}",
                  all(n in text for n in needles))
    styles = {str(p.relative_to(SRC)): p.read_text(encoding="utf-8") for p in SRC.rglob("*.css")}
    keyed = sorted(k for k, t in styles.items() if re.search(r"""data-(?:state|raw)\s*=\s*["']?ended["']?\s*\]""", t))
    ctx.check(f"no style selects the mark `ended` (each place's calm base draws it), got {keyed}", bool(styles) and not keyed)


@test
def test_the_workflows_form_draws_with_its_band(ctx: Ctx):
    """Batch 2 repair (the checker's second finding): the band ("What it costs and writes" above Try it, and the estimate
    beside it) came 0.3 s after the form, and its lines pushed Try it and Run it down by about 90 px. A saved workflow is
    opened with its band read in the same step (flowStore.ts openFlow: one POST crew/workflow-cost, as before), so the
    form's first draw holds it and the row never moves by itself."""
    src = (FLOWS / "flowStore.ts").read_text(encoding="utf-8")
    body = src[src.index("export async function openFlow"):src.index("export function newFlow")]
    ctx.check("openFlow reads the band before it puts the form, and asks once (no second, debounced read)",
              'bandOf(w)' in body and "put(w, w, { name, scope: r.scope }, \"\", r.maps, band, r.sig || \"\")" in body)  # 3.6.0.9 V: + its hash


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
