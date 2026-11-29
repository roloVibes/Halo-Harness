"""halo_harness.crew.plan_effects -- what accepting a reader's change does to the plan, in Halo's words (3.6.0.30 P3).

    effects(plan, change, keep=()) -> [line]

An objection's card shows the reader's own words for its proposal; the change itself is data he never sees. So that
Accept is a yes to what is on the card, Halo applies the change to a copy (plan_doc.apply, every rule of it) and says
each difference: a task added, changed (its files, its check) or taken out; a line added to a list or taken out of it.
A change that changes nothing now (an earlier ruling already did it) says so.
"""

from __future__ import annotations

from halo_harness.crew import plan_doc
from halo_harness.crew import planner_words as W

_LISTS = (("principles", ""), ("in_scope", "spec"), ("out_of_scope", "spec"), ("risks", ""), ("open", ""), ("done_when", ""))


def _cut(text, most: int = 140) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= most else t[: most - 3].rstrip() + "..."


def _list(plan: dict, field: str, under: str) -> list:
    got = (plan.get(under) or {}).get(field) if under else plan.get(field)
    return got if isinstance(got, list) else []


def effects(plan: dict, change, keep=()) -> list:
    after = plan_doc.apply(plan, change, keep=keep)
    old = {t["id"]: t for t in plan.get("tasks") or []}
    new = {t["id"]: t for t in after.get("tasks") or []}
    out = [W.DOES_DROP_TASK.format(id=i, title=_cut(t["title"])) for i, t in old.items() if i not in new]
    for i, t in new.items():
        if i not in old:
            out.append(W.DOES_ADD_TASK.format(title=_cut(t["title"])))
        elif t != old[i]:
            what = [W.DOES_PART[k] for k in ("files", "check", "needs") if t.get(k) != old[i].get(k)]
            out.append(W.DOES_CHANGE_TASK.format(id=i, title=_cut(t["title"]), what=" and ".join(what) or W.DOES_PART["title"]))
    for field, under in _LISTS:
        a, b = _list(plan, field, under), _list(after, field, under)
        out += [W.DOES_DROP_LINE.format(list=W.DOES_LIST[field], text=_cut(x)) for x in a if x not in b]
        out += [W.DOES_ADD_LINE.format(list=W.DOES_LIST[field], text=_cut(x)) for x in b if x not in a]
    return out or [W.DOES_NOTHING]
