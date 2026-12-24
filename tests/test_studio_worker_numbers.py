"""tests.test_studio_worker_numbers -- 3.6.0.41 (the gate on v3.6.0.40, conditions 1c and 9b: Studio's Session view
never drew a hand-out worker's turns and tokens): the words of an agent's own numbers (routes/fleet/agentNums.ts, run
under node; skipped without a node that runs .ts) and where Session draws them, read in the source. The drawing itself,
in headless Chrome over a guest bridge and its hand-out job, is tests/test_studio_session.py's (`numbers`).

1. a worker's numbers are halo_job's, exact with en-US grouping ("2 turns · 2,593 in · 136 out", never tok()'s "2.6k"),
   "1 turn" alone; any other Halo agent's count is its model calls ("calls"); only what the row carries is said;
2. nothing for a row whose numbers Halo does not count: an agent of a Claude Code session that is not a worker (its 0
   is the row's start value), a Bash job, a workflow square's node, a row with no number;
3. the Timeline draws them on a line under the lane's bars (the lane grows by that line, never over the bars); Cost
   gives each worker of a guest session its own line (its numbers, its cost words) under the "not known" sentence, read
   from the session's rows (an ended worker's too).
Run: python -m tests.test_studio_worker_numbers
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
ROUTES = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src" / "routes"
NUMS = ROUTES / "fleet" / "agentNums.ts"

# halo_job's and halo_job_result's numbers of the gate's job on v3.6.0.40 (and the row Studio held for it)
JOB = {"turns": 2, "tokens": {"in": 2593, "out": 136}}

JS = """
const m = await import(%s);
const g = { kind: "guest", title: "Claude Code" }, t = { kind: "tui" };
const worker = (x) => ({ kind: "halo-worker", name: "Halo: ol:qwen3:30b", ...x });
const job = %s;
console.log(JSON.stringify({
  exact: [0, 7, 136, 1000, 2593, 1234567].map(m.exact),
  parts: m.numsOf(g, worker({ turns: job.turns, tokens_in: job.tokens.in, tokens_out: job.tokens.out })),
  line: m.numsLine(m.numsOf(g, worker({ turns: job.turns, tokens_in: job.tokens.in, tokens_out: job.tokens.out }))),
  one: m.numsLine(m.numsOf(g, worker({ turns: 1, tokens_in: 1204, tokens_out: 37 }))),
  start: m.numsLine(m.numsOf(g, worker({ turns: 0 }))),
  big: m.numsLine(m.numsOf(g, worker({ turns: 12, tokens_in: 1234567, tokens_out: 45678 }))),
  halo: [m.numsLine(m.numsOf(t, { kind: "subagent", turns: 3, tokens_in: 12000, tokens_out: 900 })), m.numsLine(m.numsOf(t, { turns: 1 })),
         m.numsLine(m.numsOf(t, { tokens_in: 5, tokens_out: 0 }))],
  none: [m.numsOf(g, { kind: null, turns: 0 }), m.numsOf(g, { kind: "subagent", turns: 0, tokens_in: 5 }), m.numsOf(t, { kind: "job", turns: 0 }),
         m.numsOf(t, { kind: "square", turns: 0 }), m.numsOf(t, { kind: "subagent" }), m.numsOf(t, null), m.numsLine(null)],
}));
"""


@test
def test_a_workers_numbers_are_halo_jobs_exact_and_nothing_halo_does_not_count_is_said(ctx: Ctx):
    from tests.helpers import node_ts
    got = node_ts.run(JS % (json.dumps(NUMS.resolve().as_uri()), json.dumps(JOB)))
    if got is None:
        return
    ctx.check(f"whole numbers grouped by threes (en-US), never cut to k or M, got {got['exact']}",
              got["exact"] == ["0", "7", "136", "1,000", "2,593", "1,234,567"])
    want = f"{JOB['turns']} turns · {JOB['tokens']['in']:,} in · {JOB['tokens']['out']:,} out"  # Python's own grouping
    ctx.check(f"the worker's line is halo_job's numbers word for word ({want!r}), got {got['line']!r}", got["line"] == want == "2 turns · 2,593 in · 136 out")
    ctx.check(f"each part on its own (Cost's line draws them apart), got {got['parts']}",
              got["parts"] == {"turns": "2 turns", "tin": "2,593 in", "tout": "136 out"})
    ctx.check(f"one turn is 'turn'; what the row carries only; big numbers whole: {got['one']!r} {got['start']!r} {got['big']!r}",
              got["one"] == "1 turn · 1,204 in · 37 out" and got["start"] == "0 turns"
              and got["big"] == "12 turns · 1,234,567 in · 45,678 out")
    ctx.check(f"any other Halo agent's count is its model calls (Cost's word), got {got['halo']}",
              got["halo"] == ["3 calls · 12,000 in · 900 out", "1 call", "5 in · 0 out"])
    ctx.check(f"nothing for a Claude Code session's own agents, a Bash job, a square's node, a row with no number; got {got['none']}",
              got["none"] == [None, None, None, None, None, None, ""])


@test
def test_session_draws_them_on_the_lane_under_its_bars_and_on_a_line_per_worker_in_cost(ctx: Ctx):
    src = {p: (ROUTES / p).read_text(encoding="utf-8") for p in ("fleet/Timeline.tsx", "session/Cost.tsx", "session/CostWorkers.tsx")}
    tl, cost, workers = src["fleet/Timeline.tsx"], src["session/Cost.tsx"], src["session/CostWorkers.tsx"]
    ctx.check("the Timeline: each lane's line from agentNums, the lane grows by it, the line under the bars",
              "numsLine(numsOf(row.r.s, row.r.a))" in tl and 'data-testid="fleet-lane-nums"' in tl
              and "height={LANE + (nums ? NUMS : 0)}" in tl and "y={y + LANE + NUMS / 2 + 4}" in tl and "const y = tops[i];" in tl)
    ctx.check("Cost: a guest session's sentence goes through GuestCost (its workers' lines under it)",
              "<GuestCost ss={ss} hid={hid} none={<Empty title={`Cost and tokens: ${NOT_KNOWN}`}" in cost)
    ctx.check("CostWorkers: every worker row of the session (ended ones too), its numbers and cost words, a line per agent",
              "(ss.agents || []).filter(isWorker)" in workers and "numsOf(ss, a)" in workers and "agentCost(ss, a.cost_usd, a)" in workers
              and 'data-testid="session-cost-worker" data-key={k}' in workers and "isLive" not in workers)
    nums = (ROUTES / "fleet" / "agentNums.ts").read_text(encoding="utf-8")
    ctx.check("no rounding on these lines: neither imports CostParts (tok's 2.6k)", "CostParts" not in workers and "CostParts" not in nums)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
