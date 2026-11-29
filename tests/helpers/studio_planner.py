"""tests.helpers.studio_planner -- Plan a project (Halo 3.6.0.28 P1) in headless Chrome, over tests/helpers/crew_rig.py
(a scratch home, the trusted git repo `shop`) with the planner's stand-in model as builder.CALLER
(tests/helpers/planner_fake.py; a gate holds its calls when the step says so). tests/test_studio_flows.py reads what it saw:

    door     2 · Workflows' list: the door's line at its top; nothing of the planner is open on load; the door opens it in
             the main place; Back gives the place to the workflow form again
    head     no model picked: the head says pick a model, Start is not pressable with a goal typed, nothing was called;
             a model picked: the head's lines before the first question (model, spent, next, cap, depth, where, git,
             talk, read), nothing called yet
    clicks   Start: round 1 by clicks (an option, you decide, his own words), Send; the plan beside it fills (the
             assumption, the tasks as a mark and a word, the counts, the files); once the plan is open its head is one
             line and the first question is on the page; a click on the line shows every fact
    keys     round 2 by keys only: 1 picks and moves on, D decides, O goes to the words box, Ctrl+Enter sends; Agents'
             tab keys did not fire; the answers sent are the ones keyed
    still    a held call: Stop, the head's one line, the plans and Back measured while the page reads the plan again,
             then as the next round lands: nothing of them moved
    restart  round 3 sent, its call held, Studio ended and started again: the page opens on the workflow form (nothing
             opens by itself); the plan from the list shows round 3 with the answers sent and the one line; Ask again
             brings round 4; Enough finishes it; plan.yaml and plan.md in the project, no `.tmp`
    setup    (3.6.0.29 P2) the finished plan's button: the builder's preview in the planner's column, not in the dock,
             nothing called; Apply: the workflow in the list, the receipt's Undo here; Run it opens with the task
             filled; Undo: the file gone, the button back; the row's first button never moved. After the check: the
             dock's conversation open meanwhile (so "not in the dock" can fail); another plan opened while the preview
             is held draws none of it; the preview gone on the server -> Apply -> its line in the plan's row
    review   (3.6.0.30 P3, tests/helpers/studio_planner_review.py) the row and its cost; the list; accept by a click,
             reject and accept by keys; the plan beside it changed; ready; nothing moved; another plan shows its own

    python -m tests.helpers.studio_planner [DIR]     DIR: also save studio-planner.png
No model is called: the stand-in answers every call."""
from __future__ import annotations

import base64
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tests.helpers.chrome_driver import Driver  # noqa: E402

VIEW = "document.querySelector('[data-testid=\"agents\"]')?.dataset.view"
SHOTS: list = []
MODS = {"ctrl": 2}


def t(name: str) -> str:
    return f"document.querySelector('[data-testid=\"{name}\"]')"


def ta(name: str) -> str:
    return f"[...document.querySelectorAll('[data-testid=\"{name}\"]')]"


def click(c, expr: str, timeout: float = 30) -> None:
    c.wait(f"!!({expr}) && !({expr}).disabled", timeout)
    c.js(f"({expr}).click(); 1")


def press(c, key: str, code: str, vk: int, mods: int = 0, text: str = "") -> None:
    c.call("Input.dispatchKeyEvent", type="keyDown", key=key, code=code, windowsVirtualKeyCode=vk, modifiers=mods, **({"text": text} if text else {}))
    c.call("Input.dispatchKeyEvent", type="keyUp", key=key, code=code, windowsVirtualKeyCode=vk, modifiers=mods)


def letter(c, ch: str) -> None:
    press(c, ch, f"Digit{ch}" if ch.isdigit() else f"Key{ch.upper()}", ord(ch.upper()), text=ch)


STATE = "({state: document.querySelector('[data-testid=planner]')?.dataset.state, line: " + t("plan-line") + "?.innerText, err: " + t("plan-error") + "?.innerText})"


def answering(c, n: int, timeout: float = 40) -> None:
    from tests.helpers.studio_crew import said
    said(c, f"{t('planner')}?.dataset.state === 'answering' && {t('plan-round')}?.dataset.n === '{n}' && {t('plan-round')}?.dataset.live === 'true'", STATE, timeout)


def soon(c, expr: str, want: str, timeout: float = 5):
    """`expr` once it reads `want` (a focus moves a task after the key), else what it read last."""
    from tests.helpers.studio_crew import until
    return until(lambda: c.js(expr), lambda v: v == want, timeout)


def shot(c, name: str) -> None:
    if SHOTS:
        (Path(SHOTS[0]) / name).write_bytes(base64.b64decode(c.call("Page.captureScreenshot", format="png")["data"]))


def door(c, rig) -> dict:
    c.go(rig.url("&view=workflows"))
    c.wait(f"{VIEW} === 'workflows' && !!{t('plan-door')} && !!{t('flow-new')}", 40)
    out = {"door": c.js(f"({{line: {t('plan-door-line')}.innerText, first: {t('flow-list')}.querySelector('button')?.dataset.testid,"
                        f" open: !!{t('planner')}}})")}
    click(c, t("plan-door"))
    c.wait(f"!!{t('plan-head')}", 30)
    out["opened"] = c.js(f"({{planner: !!{t('planner')}, form: !!{t('flow-head')}, top: {t('plan-top-line')}?.innerText}})")
    click(c, t("plan-back"))
    out["back"] = c.wait(f"!{t('planner')} && !!{t('flow-head')} && 'form'", 20)
    return out


def head(c, rig, fake) -> dict:
    from halo_harness.theme import set_config_value
    click(c, t("plan-door"))
    c.wait(f"!!{t('plan-head')}", 30)
    c.js(f"{t('plan-goal')}.focus(); 1")
    c.call("Input.insertText", text="a price list for the shop")
    lines = f"{ta('plan-head-line')}.map((l) => [l.dataset.key, l.innerText])"
    out = {"none": c.js(f"({{lines: {lines}, start: {t('plan-start')}.disabled}})")}
    set_config_value("studio.planner.model", "or:mock/crew-try")
    click(c, f"{t('planner')}.querySelector('[data-testid=plan-depth][data-id=quick]')")
    click(c, f"{t('planner')}.querySelector('[data-testid=plan-depth][data-id=standard]')")
    from tests.helpers.studio_crew import said
    said(c, f"{t('plan-head')}?.dataset.picked === 'true' && !{t('plan-start')}.disabled",
         f"({{picked: {t('plan-head')}?.dataset.picked, start: {t('plan-start')}?.disabled, goal: {t('plan-goal')}?.value,"
         f" model: {ta('plan-head-line')}[0]?.innerText, err: {t('plan-error')}?.innerText}})", 30)
    out["picked"] = c.js(f"({{lines: {lines}, start: {t('plan-start')}.disabled, round: !!{t('plan-round')}}})")
    out["calls_before"] = len(fake.calls)
    return out


def _choose(c, qi: int, testid: str, k: "int | None" = None) -> None:
    sel = f"[data-testid=plan-opt][data-k=\"{k}\"]" if k is not None else f"[data-testid={testid}]"
    click(c, f"document.querySelectorAll('[data-testid=plan-q]')[{qi}].querySelector('{sel}')")


# the bottom edge of the box the talk scrolls in (the stage's panel): what is above it is on the page without a scroll
ROOM = ("(() => { let e = document.querySelector('[data-testid=plan-talk]'); while (e && !/auto|scroll/.test(getComputedStyle(e).overflowY))"
        " e = e.parentElement; return Math.round((e || document.documentElement).getBoundingClientRect().bottom); })()")


def clicks(c, rig, fake) -> dict:
    click(c, t("plan-start"))
    answering(c, 1)
    qs = f"{ta('plan-q')}.map((q) => ({{opts: q.querySelectorAll('[data-testid=plan-opt]').length, rec: q.querySelector('[data-testid=plan-opt] .cw-tag')?.closest('[data-testid=plan-opt]')?.dataset.k,"\
         " why: !!q.querySelector('[data-testid=plan-q-why]'), decide: q.querySelector('[data-testid=plan-decide] .pl-opt-text')?.innerText, words: !!q.querySelector('textarea')}))"
    out = {"round1": c.js(f"({{head: {t('plan-round-head')}.innerText, qs: {qs}, send: {t('plan-send')}.disabled, headShown: !!{t('plan-head')}}})")}
    # an open plan: the head is one line, the first question is on the page without a scroll; a click shows every fact
    fold = f"{t('plan-head-fold')}?.open"
    out["fold"] = c.js(f"({{brief: {t('plan-head-brief')}?.innerText, open: {fold}, picker: !!{t('planner')}.querySelector('[data-testid=model-select]'),"
                       f" q_bottom: Math.round(document.querySelector('[data-testid=plan-q] [data-testid=plan-opt]').getBoundingClientRect().bottom),"
                       f" room: {ROOM}}})")
    click(c, t("plan-head-brief"))
    c.wait(f"{fold} === true", 10)
    out["fold"]["open_lines"] = c.js(f"{ta('plan-head-line')}.filter((l) => l.checkVisibility()).length")
    click(c, t("plan-head-brief"))
    c.wait(f"{fold} === false", 10)
    _choose(c, 0, "plan-opt", 1)
    _choose(c, 1, "plan-decide")
    c.js("document.querySelectorAll('[data-testid=plan-q]')[2].querySelector('textarea').focus(); 1")
    c.call("Input.insertText", text="the shop's staff")
    c.wait(f"!{t('plan-send')}.disabled", 10)
    click(c, t("plan-send"))
    answering(c, 2)
    c.wait(f"{ta('plan-assumption')}.length > 0", 20)
    out["plan1"] = c.js(f"({{counts: {t('plan-counts')}.innerText, assumptions: {ta('plan-assumption')}.length,"
                        f" tasks: {ta('plan-task-state')}.map((s) => s.innerText), files: {ta('plan-file')}.map((f) => f.innerText),"
                        f" problems: {ta('plan-problem')}.map((p) => p.innerText), rows: {ta('plan-row')}.map((r) => r.dataset.name)}})")
    click(c, t("plan-task-btn"))
    out["task_detail"] = c.wait(f"{t('plan-task-detail')}?.innerText", 10)
    out["task_hover"] = c.js(f"{t('plan-task-btn')}.title")
    out["name"] = c.js(f"{t('planner')}.dataset.plan")
    return out


def keys(c, rig, fake, gate) -> dict:
    gate.clear()  # the call after this round's send is held: its `given` is read while it waits
    c.js("document.querySelectorAll('[data-testid=plan-q]')[0].querySelector('[data-testid=plan-opt]').focus(); 1")
    letter(c, "1")
    out = {"focus_after_1": soon(c, "document.activeElement?.closest('[data-testid=plan-q]')?.dataset.qi", "1")}
    letter(c, "d")
    soon(c, "document.activeElement?.closest('[data-testid=plan-q]')?.dataset.qi", "2")
    letter(c, "o")
    out["in_words"] = soon(c, "document.activeElement?.tagName + ':' + document.activeElement?.closest('[data-testid=plan-q]')?.dataset.qi", "TEXTAREA:2")
    c.call("Input.insertText", text="only the staff")
    press(c, "Enter", "Enter", 13, MODS["ctrl"])
    c.wait(f"{t('planner')}?.dataset.state === 'asking' && !!{t('plan-stop')}", 30)
    out["view_after_keys"] = c.js(VIEW)
    name = c.js(f"{t('planner')}.dataset.plan")
    v = rig.api("GET", f"planner/plan/{name}")[1]
    out["given2"] = [v["round"]["n"], list((v["round"].get("given") or {}).values())]
    return out


RECTS = f"Object.fromEntries(['plan-back', 'plan-new-btn', 'plan-stop', 'plan-head-brief', 'plan-top-line'].map((n) => {{" \
        "const e = document.querySelector(`[data-testid=planner] [data-testid=${n}]`); const r = e?.getBoundingClientRect();" \
        " return [n, r ? [r.x, r.y, r.width, r.height].map(Math.round) : null]; }))"


def still(c, rig, fake, gate) -> dict:
    import time
    c.js(f"{t('plan-back')}.scrollIntoView({{block: 'start'}}); 1")  # measured where a person sees them
    first = c.js(RECTS)
    time.sleep(2.5)  # two reads of the plan land while the call is held (one a second, and the feed's)
    held = c.js(RECTS)
    gate.set()
    answering(c, 3)
    landed = c.js(RECTS)
    moved = [f"{k}: {first[k]} -> {held.get(k)}" for k in first if first[k] != held.get(k)]
    moved += [f"{k}: {first[k]} -> {landed.get(k)} once the round landed" for k in first
              if k != "plan-stop" and first[k] and first[k][:2] != (landed.get(k) or [None, None])[:2]]
    return {"still": {"measured": sorted(k for k, v in first.items() if v), "moved": moved}}


def restart(c, rig, fake, gate) -> dict:
    name = c.js(f"{t('planner')}.dataset.plan")
    _choose(c, 0, "plan-opt", 2)
    _choose(c, 1, "plan-opt", 0)
    _choose(c, 2, "plan-decide")
    gate.clear()
    click(c, t("plan-send"))
    c.wait(f"{t('planner')}?.dataset.state === 'asking'", 30)
    old = rig.server
    for fn in (old.shutdown, old.server_close):  # Studio ends during the held call
        fn()
    rig.studio()
    gate.set()  # the old call returns now: its reply belongs to nobody
    c.go("about:blank")
    c.go(rig.url("&view=workflows"))
    c.wait(f"{VIEW} === 'workflows' && !!{t('plan-door')}", 40)
    out = {"after_restart_open": c.js(f"!!{t('planner')}")}
    click(c, t("plan-door"))
    click(c, f"document.querySelector('[data-testid=plan-row][data-name=\"{name}\"]')")
    c.wait(f"{t('planner')}?.dataset.plan === '{name}' && {t('planner')}?.dataset.state === 'stopped' && !!{t('plan-round')}", 30)
    out["kept"] = c.js(f"({{n: {t('plan-round')}.dataset.n, line: {t('plan-line')}.innerText, again: !!{t('plan-again')},"
                       " checked: [...document.querySelectorAll('[data-testid=plan-q]')].map((q) => q.querySelector('[aria-checked=true]')?.dataset.testid"
                       " + ':' + (q.querySelector('[aria-checked=true]')?.dataset.k ?? ''))})")
    click(c, t("plan-again"))
    answering(c, 4)
    out["again"] = c.js(f"{t('plan-round')}.dataset.n")
    shot(c, "studio-planner.png")
    click(c, t("plan-enough"))
    c.wait(f"{t('planner')}?.dataset.state === 'done'", 40)
    out["done"] = c.js(f"({{line: {t('plan-line')}?.innerText, round: !!{t('plan-round')}, tasks: {ta('plan-task-state')}.map((s) => s.innerText)}})")
    plans = rig.proj / ".halo" / "plans"
    out["files"] = [(plans / name / "plan.yaml").is_file(), (plans / name / "plan.md").is_file(), (plans / ".gitignore").is_file(),
                    sorted(p.name for p in plans.rglob("*.tmp"))]
    return out


PL = "document.querySelector('[data-testid=planner]')"
# the setup row's first button and the row itself: where a person sees them, before and after each landing
ROW = ("(() => { const r = document.querySelector('[data-testid=planner] [data-testid=plan-setup-row]'); const b = r?.querySelector('button');"
       " const q = (e) => e ? [e.getBoundingClientRect().x, e.getBoundingClientRect().y].map(Math.round) : null;"
       " return {row: q(r), first: q(b), wf: document.querySelector('[data-testid=plan-setup]')?.dataset.workflow}; })()")


DOCK = "document.querySelector('[data-builder-tab=workflows]')"
CID = "workflows-check1"


def _second_plan(rig, name: str) -> None:
    """A second finished plan in the project, written as the interview leaves one (a start, then its last write)."""
    from halo_harness.crew import plan_store
    w = plan_store.where(rig.proj, rig.state)
    path = plan_store.journal(w, name)
    plan_store.append(path, {"e": "start", "v": 1, "name": name, "goal": "a second plan", "depth": "quick", "rounds_max": 1,
                             "model": "or:mock/crew-try", "at": 1.0})
    plan_store.append(path, {"e": "final", "patch": {"tasks": [{"title": "Write the page", "files": ["shop/page.py"], "check": ""}]},
                             "line": "The plan is finished.", "at": 2.0})


def setup(c, rig, fake) -> dict:
    """3.6.0.29 P2: the finished plan -> the button -> the builder's preview in the planner's column (not in the dock,
    whose conversation is open with his messages, so it would draw a preview of its own there) -> Apply -> the workflow in
    the list, the receipt's Undo here -> Run it opens with the task filled; the row's first button measured before the
    press, once the preview landed, once the plan reads as made. After the check: another plan opened while the
    preview is held draws none of it; the preview gone on the server (Studio started again) -> Apply -> its line here."""
    import json
    name = c.js(f"{t('planner')}.dataset.plan")
    _second_plan(rig, "second-plan")
    c.js(f"localStorage.setItem('halo.studio.builder.workflows', {json.dumps(json.dumps({'cid': CID, 'msgs': [{'me': True, 'text': 'a request of his'}, {'text': 'a reply'}]}))}); 1")
    c.go("about:blank")
    c.go(rig.url("&view=workflows"))
    c.wait(f"{VIEW} === 'workflows' && !!{t('plan-door')}", 40)
    click(c, t("plan-door"))
    click(c, f"document.querySelector('[data-testid=plan-row][data-name=\"{name}\"]')")
    click(c, f"{DOCK}.querySelector('[data-testid=builder-toggle]')")
    c.wait(f"!!{DOCK}.querySelector('[data-testid=builder-conversation]')", 20)
    c.wait(f"!!{t('plan-setup-btn')}", 30)
    out = {"offered": c.js(f"({{btn: {t('plan-setup-btn')}.innerText, line: {t('plan-setup-line')}.innerText,"
                           f" made: {t('plan-setup')}.dataset.made, wf: {t('plan-setup')}.dataset.workflow}})")}
    calls = len(fake.calls)
    c.js(f"{t('plan-setup-row')}.scrollIntoView({{block: 'start'}}); 1")
    rows = [c.js(ROW)]
    click(c, t("plan-setup-btn"))
    c.wait(f"!!{PL}.querySelector('[data-testid=builder-preview]')", 30)
    rows.append(c.js(ROW))
    out["preview"] = c.js(f"({{here: !!{PL}.querySelector('[data-testid=builder-preview]'), lines: {PL}.querySelectorAll('[data-testid=builder-line]').length,"
                          " ticked: [...document.querySelectorAll('[data-testid=planner] [data-testid=builder-tick]')].every((x) => x.checked),"
                          f" dock: !!{DOCK}.querySelector('[data-testid=builder-preview]'),"
                          f" dock_open: !!{DOCK}.querySelector('[data-testid=builder-conversation]'),"
                          f" offer: {PL}.querySelector('[data-testid=builder-offer-line]')?.innerText}})")
    out["calls"] = len(fake.calls) - calls
    wf = rows[0].get("wf") or ""
    click(c, f"{PL}.querySelector('[data-testid=builder-apply]')")
    c.wait(f"!!{t('plan-run')} && !!{PL}.querySelector('[data-testid=builder-receipt]')", 30)
    c.wait(f"!!document.querySelector('[data-testid=flow-item][data-name=\"{wf}\"]')", 30)
    rows.append(c.js(ROW))
    path = rig.state / "crew" / "workflows" / f"{wf}.yaml"
    out["applied"] = {"file": path.is_file(), "listed": True, "made": c.js(f"{t('plan-setup')}.dataset.made"),
                      "undo_here": c.js(f"!!{PL}.querySelector('[data-testid=builder-undo]')"),
                      "dock_receipt": c.js("!!document.querySelector('[data-builder-tab=workflows] [data-testid=builder-receipt]')")}
    click(c, t("plan-run"))
    c.wait(f"!!{PL}.querySelector('[data-testid=run-flow-form]')", 30)
    out["run"] = c.js(f"({{task: {PL}.querySelector('[data-testid=run-flow-task]')?.value, name: {PL}.querySelector('[data-testid=run-flow-name]')?.innerText,"
                      f" line: {PL}.querySelector('[data-testid=run-flow-line]')?.innerText}})")
    out["calls_after"] = len(fake.calls) - calls  # Run it opened its form: nothing ran
    click(c, f"{PL}.querySelector('[data-testid=run-flow-cancel]')")
    shot(c, "studio-planner-setup.png")
    click(c, f"{PL}.querySelector('[data-testid=builder-undo]')")
    c.wait(f"!!{t('plan-setup-btn')} && !document.querySelector('[data-testid=flow-item][data-name=\"{wf}\"]')", 30)
    out["undone"] = {"file": path.is_file(), "button": c.js(f"!!{t('plan-setup-btn')}")}
    # another plan opened while this one's preview is held: nothing of it there, its own button pressable
    click(c, t("plan-setup-btn"))
    c.wait(f"!!{PL}.querySelector('[data-testid=builder-preview]')", 30)
    click(c, "document.querySelector('[data-testid=plan-row][data-name=\"second-plan\"]')")
    c.wait(f"{PL}?.dataset.plan === 'second-plan' && !!{t('plan-setup-btn')}", 30)
    out["other"] = c.js(f"({{preview: !!{PL}.querySelector('[data-testid=builder-preview]'), receipt: !!{PL}.querySelector('[data-testid=builder-receipt]'),"
                        f" off: {t('plan-setup-btn')}.disabled, wf: {t('plan-setup')}.dataset.workflow}})")
    click(c, f"document.querySelector('[data-testid=plan-row][data-name=\"{name}\"]')")
    c.wait(f"{PL}?.dataset.plan === '{name}' && !!{PL}.querySelector('[data-testid=builder-preview]')", 30)
    out["setup_back"] = True
    from halo_harness.crew import builder
    builder.forget(rig.state, CID)  # what a Studio started again holds for it: nothing
    click(c, f"{PL}.querySelector('[data-testid=builder-apply]')")
    out["gone"] = c.wait(f"{PL}.querySelector('[data-testid=builder-said]')?.innerText", 30)
    out["gone_preview"] = c.js(f"!!{PL}.querySelector('[data-testid=builder-preview]')")
    click(c, f"{PL}.querySelector('[data-testid=builder-discard]')")
    c.wait(f"!{PL}.querySelector('[data-testid=builder-preview]') && !!{t('plan-setup-btn')}", 30)
    moved = []
    for i, r in enumerate(rows[1:], 1):
        if r.get("row") != rows[0].get("row") or r.get("first") != rows[0].get("first"):
            moved.append(f"{['the preview landed', 'made'][i - 1]}: {rows[0]} -> {r}")
    out["setup_still"] = {"moved": moved, "measured": rows[0]}
    return out


class PlannerDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}
    width, height = 1500, 900

    @contextmanager
    def session(self, c):
        from halo_harness.crew import builder
        from tests.helpers.crew_rig import CrewRig
        from tests.helpers.planner_fake import Fake
        from tests.helpers.studio_planner_review import review  # 3.6.0.30 P3: review before ready
        from tests.helpers.trust_dir import trust
        SHOTS[:] = self.argv[:1]
        with CrewRig() as rig:
            trust(rig.proj)
            gate = threading.Event()
            gate.set()
            fake = Fake(hold=gate)
            builder.CALLER = fake
            rig.studio()
            try:
                yield ((door, (c, rig)), (head, (c, rig, fake)), (clicks, (c, rig, fake)), (keys, (c, rig, fake, gate)),
                       (still, (c, rig, fake, gate)), (restart, (c, rig, fake, gate)), (setup, (c, rig, fake)),
                       (review, (c, rig, fake, gate)))
            finally:
                gate.set()


if __name__ == "__main__":
    sys.exit(PlannerDriver(sys.argv[1:]).main())
