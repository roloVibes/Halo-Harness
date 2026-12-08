"""tests.test_goal_run_report_page -- Halo 3.6.0.3 package B batch 1, "a finished goal run's report gets its own page",
the pure half (node through tests/helpers/node_ts.py, and source checks; every platform). The browser half is
tests/test_studio_report_card.py (the doors: `&run=<id>`, the palette; the drawer's title and its button) and
tests/test_studio_ui.py's plan run (a run that ends with its page open offers "Open its report"), on the Linux VM and CI.

1. the Map drawer's titles: `goal` = "Run a goal"; a goal run's `run:<id>` and `report:<id>` = "Goal run"; no page is
   titled "History" (batch 3: History left; an old `history` page name reads "Run a goal");
2. what stays when History leaves (the goal run's doors, the goal form, the report, the report card) imports neither
   History's store nor Compare's: the cut can take them without breaking what stays;
3. no sentence of the goal run's pages sends him to History.
Run: python -m tests.test_goal_run_report_page
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
SRC = Path(__file__).resolve().parent.parent / "halo_harness" / "studio" / "ui" / "src"
CREW = SRC / "routes" / "crew"

# What stays when History is cut (B2+ and its build judge): none of these may import History's store or Compare's.
STAYS = ["run/door.ts", "run/GoalDrawer.tsx", "run/goalStore.ts", "run/RunReport.tsx", "run/reportStore.ts",
         "live/ReportCard.tsx", "live/cardData.ts"]
# The words a person reads that may still say History in routes/crew/run/, each with its reason (data, not code).
# 3.6.0.3 B file 05 (the cut): the palette line's GROUP is "Agents" now, so nothing is skipped any more.
SKIP: dict = {}


def node(mod: str, body: str):
    from tests.helpers import node_ts
    js = f"const M = await import({json.dumps((SRC / mod).resolve().as_uri())});\nconst out = {{}};\n{body}\nconsole.log(JSON.stringify(out));"
    return node_ts.run(js)


def _code(text: str) -> str:
    """The source without its comments (a `//` inside a quoted string or after a colon -- a URL -- is kept)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?<![:\"'`])//[^\n]*", "", text)


@test
def test_the_map_drawers_titles(ctx: Ctx):
    got = node("routes/crew/map/drawerTitle.ts", """
out.goal = M.mapPageTitle('goal');
out.run = M.mapPageTitle('run:20261117-101500-ab12');
out.report = M.mapPageTitle('report:20261117-101500-ab12');
out.history = M.mapPageTitle('history');
""")
    ctx.check(f"the goal form's page is 'Run a goal', got {got.get('goal')!r}", got.get("goal") == "Run a goal")
    ctx.check(f"a goal run's pages are 'Goal run', got {got.get('run')!r} / {got.get('report')!r}",
              got.get("run") == "Goal run" and got.get("report") == "Goal run")
    ctx.check(f"no page is titled History (it left), got {got.get('history')!r}", got.get("history") == "Run a goal")


@test
def test_what_stays_imports_neither_historys_store_nor_compares(ctx: Ctx):
    hits = []
    for rel in STAYS:
        f = CREW / rel
        ctx.check(f"{rel} is there", f.is_file())
        if not f.is_file():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"""from\s+["'][./]*(?:live/)?(historyStore|compareStore)["']""", line):
                hits.append(f"{rel}:{n}: {line.strip()}")
    ctx.check(f"none of what stays imports historyStore or compareStore, got {hits}", not hits)
    card = (CREW / "live" / "cardData.ts").read_text(encoding="utf-8")
    ctx.check("the card's Cell is defined in cardData.ts", re.search(r"export type Cell\s*=", card) is not None)
    report = (CREW / "live" / "ReportCard.tsx").read_text(encoding="utf-8")
    ctx.check("History's own card page (CardPage) left ReportCard.tsx for History", "CardPage" not in _code(report))


@test
def test_no_goal_run_sentence_sends_him_to_history(ctx: Ctx):
    hits = []
    for f in sorted((CREW / "run").glob("*.ts*")):
        code = _code(f.read_text(encoding="utf-8"))
        for why in SKIP:
            code = code.replace(why, "")
        for n, line in enumerate(code.splitlines(), 1):
            if SAYS_HISTORY.search(line):
                hits.append(f"{f.name}: {line.strip()[:140]}")
    ctx.check(f"no sentence of a goal run's pages names History, got {hits}", not hits)


# a word "history" a person reads, also at a sentence's end ("... lands in History."); not an identifier
# (historyStore, toggleHistory, lane.history, history.length) and not a testid (history-report)
SAYS_HISTORY = re.compile(r"(?i)(?<![.\w-])history(?![\w-]|\.\w)")


@test
def test_the_word_test_sees_history_at_a_sentences_end(ctx: Ctx):
    for said in ("its report lands in History.", "its report is in History.", "Back to History", "History's page"):
        ctx.check(f"the word test sees {said!r}", SAYS_HISTORY.search(said) is not None)
    for code in ("lane.history.length", "history.length", "historyStore", "toggleHistory(false)", 'data-testid="history-report-error"'):
        ctx.check(f"the word test skips the code {code!r}", SAYS_HISTORY.search(code) is None)


@test
def test_a_goal_with_no_test_command_reads_not_checked_in_studio(ctx: Ctx):
    """3.6.0.37 P10: Studio's report words read the tests check's null as the CLI does (orchestra/report.py): Copy's
    second line says not checked, never "tests pass", the row has no mark; a report with a test command is unchanged."""
    got = node("routes/orchestra/format.ts", """
const base = {run_id: 'r1', status: 'finished', stop_reason: '', branch: 'orchestra/r1', finished: null, tests_ok: true,
  cost_usd: 0, elapsed_s: 1, lanes: []};
const none = {...base, checks: [{id: 'tests_pass_finished_branch', ok: null, detail: 'not checked: the goal has no test command'}]};
const ran = {...base, checks: [{id: 'tests_pass_finished_branch', ok: true, detail: '`python -m unittest` exit 0'}]};
const old = {...base, checks: [{id: 'tests_pass_finished_branch', ok: true, detail: 'no test command'}]};
out.none = M.reportText(none).split('\\n'); out.ran = M.reportText(ran).split('\\n');
out.words = [M.testsWords(none), M.testsWords(ran), M.testsWords(old), M.testsWords({...base, tests_ok: false, checks: []})];
out.not = M.testsNotChecked(none); out.not_ran = M.testsNotChecked(ran);
""")
    none, ran = got.get("none") or [], got.get("ran") or []
    ctx.check(f"Copy's second line says not checked, got {none[1:2]}",
              none[1:2] == ["  tests not checked: the goal has no test command; cost $0.0000; 1.0s"])
    ctx.check(f"the row has the blank mark, got {none[-1:]}",
              none[-1:] == ["          tests_pass_finished_branch           not checked: the goal has no test command"])
    ctx.check("no line says the tests pass", not any("tests pass" in l or "PASS" in l for l in none))
    ctx.check(f"a command that ran still reads pass and PASS, got {ran}",
              ran[1].startswith("  tests pass; cost") and ran[-1].startswith("    PASS  tests_pass_finished_branch"))
    ctx.check(f"the words: not checked / pass / an old report's pass / do not pass, got {got.get('words')}",
              got.get("words") == ["not checked: the goal has no test command", "pass", "pass", "do not pass"])
    ctx.check("the tests row's null is read as not checked", got.get("not") is True and got.get("not_ran") is False)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
