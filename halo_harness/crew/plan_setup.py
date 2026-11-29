"""halo_harness.crew.plan_setup -- a finished plan becomes a workflow of his (Halo 3.6.0.29 P2; docs/PLANNER.md).

    status(w, name, cwd, state_dir) -> {workflow, made}          the plan's view: its workflow's name, made or not
    offer(w, name, st, cwd, state_dir) -> {rows, changes, line, workflow} | {error}

Halo's own code decides the setup: no model call, no thread, no process. The rows are the builder's own, made through
`tools.run` with one shared `made` list exactly as a builder turn makes them (`workflow_make`, then a `step_add` per
step), so every check and rule is the builder's; the caller holds them where Apply looks (`builder.hold`) and
`builder/apply` / `builder/undo` write and take them back. The shape: ONE workflow, no new agent; a step per task of the
plan, in its order (the agent named coder: the project's or his, else the one that ships with Halo; repeat until the
task's check, at most 3, when it has one),
then the two steps of the `review` workflow that ships with Halo (the tester's with a check asked once: the plan's
"Done when" and the tests, package T). Its `for` reaches every step's first request
(crew/runner_text.step_prompt): the plan's name, its goal, and where plan.md is, by its absolute path.
"""

from __future__ import annotations

from pathlib import Path

from halo_harness.crew import store, tools
from halo_harness.crew import planner_words as W
from halo_harness.crew.changes import public

MAX_USD = 2.00  # what one run of the made workflow may spend (its file's max_usd)
FOR_MOST = 600  # formats.workflow_problems: a workflow's `for`
NAME_MOST = 48  # formats.NAME: a letter first, at most 48
TITLE_MOST = 160


def plan_md(w: dict, name: str) -> str:
    """The plan's plan.md, by its absolute path (a run's folder is Studio's: a relative path read from elsewhere misses)."""
    return str((Path(w["plans"]) / name / "plan.md").absolute())


def _cut(text: str, most: int) -> str:
    t = " ".join(str(text or "").split())
    if len(t) <= most:
        return t
    return t[: most - 3].rstrip() + "..." if most > 3 else t[: max(0, most)]


def for_text(w: dict, name: str, goal: str) -> str:
    """`Build the plan <name>: <goal>` (the goal cut to fit) and `Read the plan first: <plan.md>`, at most 600. The
    path is never cut (it is how the plan's workflow is known again, `status`): where it leaves no room for the plan's
    name the line is the path's sentence alone, and '' where even that is over 600 (the setup is refused: SETUP_LONG)."""
    head, tail = W.SETUP_FOR.format(name=name, goal=""), W.SETUP_READ.format(path=plan_md(w, name))
    room = FOR_MOST - len(head) - len(tail)
    if room < 0:
        return tail.strip() if len(tail.strip()) <= FOR_MOST else ""
    goal = _cut(goal, room)
    if goal and goal[-1] not in ".!?":
        goal = _cut(goal + ".", room)
    return head + goal + tail


def _named(base: str, n: int) -> str:
    if n == 1:
        return base
    sfx = f"-{n}"
    return base[: NAME_MOST - len(sfx)].rstrip("-") + sfx


def _stale(wf: dict, plan, name: str) -> str:
    """'' while the made workflow's task steps are the plan's tasks as a setup would make them now; else the one line."""
    if not isinstance(plan, dict):
        return ""
    want = [(s["name"], (s.get("repeat") or {}).get("until")) for s in (_step(t) for t in plan.get("tasks") or [] if isinstance(t, dict))]
    have = [(s.get("name"), (s.get("repeat") or {}).get("until")) for s in wf.get("steps") or [] if isinstance(s, dict)]
    return "" if have[:len(want)] == want and len(have) >= len(want) else W.SETUP_STALE.format(workflow=name)


def status(w: dict, name: str, cwd, state_dir, plan=None) -> dict:
    """The workflow this plan makes: `plan-<name>` cut to a valid name; a name of his that is taken by another workflow
    gets -2, -3; a workflow of his whose `for` names this plan's plan.md IS this plan's (`made`), looked for among every
    name of the row before the first free one is taken (a name before it freed later does not unmake it)."""
    base = f"plan-{name}"[:NAME_MOST].rstrip("-")
    mark = W.SETUP_READ.format(path=plan_md(w, name)).strip()
    have = {p.stem for p in store.own_folder("workflow", state_dir=state_dir).glob("*.yaml")}
    names = [_named(base, n) for n in range(1, 100)]
    for cand in (c for c in names if c in have):
        got = store.load("workflow", cand, cwd=cwd, state_dir=state_dir, scope="yours") or {}
        if mark in str(got.get("for") or ""):
            return {"workflow": cand, "made": True, "note": _stale(got, plan, cand)}
    return {"workflow": next((c for c in names if c not in have), _named(base, 100)), "made": False, "note": ""}


def _step(t: dict) -> dict:
    check = " ".join(str(t.get("check") or "").split())
    files = ", ".join(t.get("files") or []) or W.SETUP_NO_FILES
    title = _cut(t.get("title"), TITLE_MOST)
    s = {"name": f"{t.get('id')} {title}", "agents": ["coder"],
         "gets": W.SETUP_GETS.format(id=t.get("id"), title=title, files=files, check=check or W.SETUP_NO_CHECK_WORDS),
         "hands": W.SETUP_HANDS}
    if check:
        s["repeat"] = {"until": W.SETUP_UNTIL.format(check=check.rstrip(". ") or check), "max": 3}
    return s


def _review(cwd, state_dir) -> list:
    """The two steps of the `review` workflow that ships with Halo (reviewer; tester, when: always), copied; the copy of
    the LAST (the tester's) asks the tester once whether the plan's own acceptance holds (package T: its answer decides
    the run's outcome with the coder's). The shipped file is never changed."""
    got = store.load("workflow", "review", cwd=cwd, state_dir=state_dir, scope="starter") or {}
    steps = [dict(store.step_clean(s)) for s in got.get("steps") or [] if isinstance(s, dict)]
    if steps:
        steps[-1]["repeat"] = {"until": W.SETUP_TEST_UNTIL, "max": 1}
    return steps


def refusal(w: dict, st: dict, made: dict) -> str:
    plan = st.get("plan") or {}
    if st.get("state") != "done":
        return W.SETUP_NOT_DONE.format(state=st.get("state") or "new")
    if not plan.get("tasks"):
        return W.SETUP_NO_TASK
    if w.get("why") != "project":
        return W.SETUP_HOME
    if made["made"]:
        return W.SETUP_MADE.format(workflow=made["workflow"])
    return ""


def offer(w: dict, name: str, st: dict, cwd, state_dir) -> dict:
    """The builder's rows for this plan's workflow (nothing written, nothing called), or {error: the one line}."""
    made = status(w, name, cwd, state_dir)
    why = refusal(w, st, made)
    if why:
        return {"error": why}
    wf, plan = made["workflow"], st["plan"]
    its_for = for_text(w, name, plan.get("goal") or st.get("goal"))
    if not its_for:
        return {"error": W.SETUP_LONG}
    rows: list = []
    ctx = {"cwd": cwd, "state_dir": state_dir, "selection": {}, "draft": None, "publish": None, "made": rows}
    res = tools.run("workflow_make", {"name": wf, "for": its_for,
                                      "steps": [], "max_usd": MAX_USD}, ctx)  # no own_copy: no run reads it yet
    if not res["rows"]:
        return {"error": res["text"]}
    rows += res["rows"]
    tasks = [t for t in plan.get("tasks") or [] if isinstance(t, dict)]
    review = _review(cwd, state_dir)
    for s in [_step(t) for t in tasks] + review:
        res = tools.run("step_add", {"workflow": wf, "step": s}, ctx)
        if not res["rows"]:
            return {"error": res["text"]}
        if "repeat" not in s and s.get("agents") == ["coder"]:
            res["rows"][0]["summary"] += W.SETUP_ONCE
        rows += res["rows"]
    # 3.6.0.32 W ruling 6: the shipped review not read (renamed, missing): its line says the two steps are missing
    line = (W.SETUP_LINE if review else W.SETUP_NO_REVIEW).format(workflow=wf, n=len(tasks), usd=MAX_USD)
    return {"rows": rows, "changes": public(rows), "line": line, "workflow": wf}
