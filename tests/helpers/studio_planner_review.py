"""tests.helpers.studio_planner_review -- the step `review` of tests/helpers/studio_planner.py (Halo 3.6.0.30 P3):
review before ready, in headless Chrome, on the finished plan the steps before it left (the stand-in's two readers:
tests/helpers/planner_fake.answer; its gate holds their calls when the step says so).

    review   the row and its cost before the press (nothing called); the press: the turn line and Stop, no round drawn;
             the list of three (a mark and a word for who raised each, what it is about, the problem, "Proposed: ...");
             o1 accepted by a click (the plan beside it gains the task), o2 rejected by R and o3 accepted by A with the
             focus in the list (no Agents tab key fired, the focus moved on); ready; the review row, Back and the head's
             line measured before the press, while the call was held and once the list landed: nothing moved; a second
             review held while another plan is opened: that plan shows its own review, none of this one's cards
"""
from __future__ import annotations

import time

from tests.helpers.studio_planner import PL, VIEW, click, letter, t, ta

RECTS = ("Object.fromEntries(['plan-review-btn', 'plan-review-row', 'plan-back', 'plan-head-brief'].map((n) => {"
         " const e = document.querySelector(`[data-testid=planner] [data-testid=${n}]`); const r = e?.getBoundingClientRect();"
         " return [n, r ? [r.x, r.y].map(Math.round) : null]; }))")
CARDS = (f"{ta('plan-objection')}.map((e) => ({{id: e.dataset.id, by: e.querySelector('[data-testid=plan-objection-by]')?.innerText,"
         " about: e.querySelector('[data-testid=plan-objection-about]')?.innerText, problem: e.querySelector('[data-testid=plan-objection-problem]')?.innerText,"
         " say: e.querySelector('[data-testid=plan-objection-say]')?.innerText, ruled: e.querySelector('[data-testid=plan-objection-ruled]')?.innerText || '',"
         " acts: !!e.querySelector('[data-testid=plan-accept]') && !!e.querySelector('[data-testid=plan-reject]')}))")


def card(oid: str) -> str:
    return f"document.querySelector('[data-testid=plan-objection][data-id=\"{oid}\"]')"


def review(c, rig, fake, gate) -> dict:
    name = c.js(f"{PL}.dataset.plan")
    c.wait(f"!!{t('plan-review-btn')} && {PL}.dataset.state === 'done'", 30)
    v = rig.api("GET", f"planner/plan/{name}")[1]
    out = {"row": c.js(f"({{btn: {t('plan-review-btn')}.innerText, line: {t('plan-review-line')}.innerText, off: {t('plan-review-btn')}.disabled,"
                       f" list: !!{t('plan-objections')}, above: !!({t('plan-review')}.compareDocumentPosition({t('plan-setup')}) & 4)}})"),
           "cost": (v.get("review") or {}).get("cost_words")}
    calls = len(fake.calls)
    c.js(f"{t('plan-back')}.scrollIntoView({{block: 'start'}}); 1")
    rects = [c.js(RECTS)]
    out["calls_before_press"] = len(fake.calls) - calls  # the row drawn, the plan read: nothing called
    gate.clear()
    click(c, t("plan-review-btn"))
    c.wait(f"{PL}.dataset.state === 'asking' && !!{t('plan-stop')}", 30)
    time.sleep(2.5)  # reads of the plan land while the call is held (one a second, and the feed's)
    out["asking"] = c.js(f"({{line: {t('plan-line')}.innerText, stop: !!{t('plan-stop')}, round: !!{t('plan-round')},"
                         f" off: {t('plan-review-btn')}?.disabled}})")
    rects.append(c.js(RECTS))
    gate.set()
    c.wait(f"{PL}.dataset.state === 'done' && {ta('plan-objection')}.length === 3", 40)
    rects.append(c.js(RECTS))
    out["calls"] = len(fake.calls) - calls
    out["cards"] = c.js(CARDS)
    out["head"] = c.js(f"{t('plan-review-head')}.innerText")
    click(c, f"{card('o1')}.querySelector('[data-testid=plan-accept]')")
    c.wait(f"{card('o1')}?.dataset.ruled === 'accepted'", 30)
    out["plan_after_accept"] = c.js(f"{ta('plan-task')}.map((e) => e.innerText).join(' | ')")
    c.js(f"{card('o2')}.focus(); 1")
    letter(c, "r")
    c.wait(f"{card('o2')}?.dataset.ruled === 'rejected'", 30)
    c.wait("document.activeElement?.dataset?.id === 'o3' && 1", 10)
    out["focus_after_r"] = c.js("document.activeElement?.dataset?.id || ''")
    letter(c, "a")
    c.wait(f"{card('o3')}?.dataset.ruled === 'accepted' && {t('plan-review')}.dataset.ready === '1'", 30)
    c.js(f"{t('plan-back')}.scrollIntoView({{block: 'start'}}); 1")  # the keys' focus scrolled the list into view
    rects.append(c.js(RECTS))
    out["view_after_keys"] = c.js(VIEW)
    out["ready"] = c.js(f"({{head: {t('plan-review-head')}.innerText, ruled: {ta('plan-objection-ruled')}.map((e) => e.innerText),"
                        f" btn: {t('plan-review-btn')}?.innerText, setup: !!{t('plan-setup-btn')}}})")
    names = ["the call held", "the list landed", "ready"]
    out["review_still"] = {"measured": sorted(k for k, x in rects[0].items() if x), "moved": [
        f"{names[i - 1]}: {k} {rects[0][k]} -> {r.get(k)}" for i, r in enumerate(rects[1:], 1) for k in rects[0]
        if rects[0][k] and r.get(k) != rects[0][k]]}
    gate.clear()  # a second review held while another plan is opened
    click(c, t("plan-review-btn"))
    c.wait(f"{PL}.dataset.state === 'asking'", 30)
    click(c, "document.querySelector('[data-testid=plan-row][data-name=\"second-plan\"]')")
    c.wait(f"{PL}?.dataset.plan === 'second-plan' && !!{t('plan-review-row')}", 30)
    time.sleep(1.5)  # a read of the first plan would land now
    out["other"] = c.js(f"({{plan: {PL}.dataset.plan, n: {t('plan-review')}.dataset.n, cards: {ta('plan-objection')}.length,"
                        f" head: !!{t('plan-review-head')}, btn: {t('plan-review-btn')}?.innerText, line: {t('plan-review-line')}?.innerText}})")
    gate.set()
    click(c, f"document.querySelector('[data-testid=plan-row][data-name=\"{name}\"]')")
    c.wait(f"{PL}?.dataset.plan === '{name}' && {PL}.dataset.state === 'done' && {t('plan-review')}.dataset.n === '2'", 40)
    out["back"] = c.js(f"({{head: {t('plan-review-head')}.innerText, cards: {ta('plan-objection')}.length, btn: {t('plan-review-btn')}?.innerText}})")
    return {"review": out}  # under one key: the steps before it have a `calls` and a `back` of their own
