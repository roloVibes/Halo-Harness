"""halo_harness.crew.plan_doc -- a plan as data: its shape, the patches that change it, its problems (Halo 3.6.0.28 P1).

    empty(name, goal) -> plan        apply(plan, patch, project=None) -> plan (a new dict; the old one is untouched)
    decide(plan, q, chosen) / assume(plan, q) / leave_open(plan, text)    what an answer does
    problems(plan) -> [line]         to_yaml(plan) -> text (the same plan: the same bytes)    counts(plan)

The shape (docs/PLANNER.md; the next round of the planner reads it): halo_plan, name, goal, for_whom, state,
principles, spec {in_scope, out_of_scope}, decisions [{question, chosen, options, why, by}], tasks [{id, title, files,
check, needs}], risks, open, assumptions [{question, took, why}], done_when, problems. A model changes it by small
patches (crew/planner.py SYSTEM): a field left out stays, a list adds what is new, a task with a known title is
changed in place, "drop" takes a line of a list or a task out. A placeholder ("TBD", "to be decided", an empty check) is never taken as content: the field stays
empty and `problems` names what is missing. Paths in a task are project-relative; one outside the project is left out.
"""

from __future__ import annotations

import copy
import re
from pathlib import PurePosixPath, PureWindowsPath

from halo_harness.crew import planner_reply
from halo_harness.crew import planner_words as W

LISTS = ("principles", "risks", "open", "done_when")
SPEC = ("in_scope", "out_of_scope")
MOST_ITEMS, MOST_TASKS, MOST_FILES = 30, 40, 12
# A placeholder is the WHOLE field ("TBD", "todo.", "To be decided"), a label and a marker ("Database: TBD"), or a
# marker that is no word of a sentence anywhere (tbd, fixme; TODO / XXX in capitals): a todo app's own "todo" is content.
_PHRASE = r"to be (?:decided|determined|defined|confirmed|done)"
_HOLDER = re.compile(rf"^\W*(?:tbd|tba|tbc|todo|fixme|xxx|{_PHRASE})\W*$"
                     rf"|^[^:]{{1,60}}:\s*(?:tbd|tba|tbc|fixme|{_PHRASE}|(?-i:TODO|XXX))\W*$"
                     r"|\b(?:tbd|fixme)\b|\b(?-i:TODO|XXX)\b"
                     r"|^\s*(?:n/?a|none|unknown|\?+|-+|\.+|…|handle edge cases|etc\.?)\s*$", re.I)
_TEMPLATE = re.compile(r"^\s*(?:<[^<>]*>|\.\.\.|…)\s*$")  # SYSTEM's own template ("<path in the project>"), echoed


def empty(name: str, goal: str) -> dict:
    return {"halo_plan": 1, "name": name, "goal": _text(goal, 2000), "for_whom": "", "state": "interviewing",
            "principles": [], "spec": {"in_scope": [], "out_of_scope": []}, "decisions": [], "tasks": [], "risks": [],
            "open": [], "assumptions": [], "done_when": [], "problems": []}


def is_placeholder(text) -> bool:
    s = str(text or "").strip()
    return not s or bool(_HOLDER.search(s)) or is_template(s)


def is_template(text) -> bool:
    """A text of SYSTEM's template echoed back (crew/planner.py): '<one question>', '<another>', '...'."""
    return bool(_TEMPLATE.match(str(text or "")))


def _text(v, most: int) -> str:
    return " ".join(str(v).split())[:most] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def _content(v, most: int) -> str:
    s = _text(v, most)
    return "" if is_placeholder(s) else s


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _key(s: str) -> str:
    return planner_reply.key(s)  # words in any script; '' (no letter or digit) never matches


def _add(items: list, new, most: int = MOST_ITEMS) -> None:
    have = {_key(x) for x in items} - {""}
    for v in new if isinstance(new, list) else [new] if isinstance(new, str) else []:
        s = _content(v, 300)
        k = _key(s)
        if s and (not k or k not in have) and s not in items and len(items) < most:
            items.append(s)
            have.add(k)


def rel_path(p) -> str:
    """A task's file as the project spells it: forward slashes, no `./`; '' for an absolute path or one that leaves
    the project (`..`), so no path of this machine reaches the plan."""
    s = _text(p, 300).replace("\\", "/")
    if not s or is_placeholder(s) or PureWindowsPath(s).drive or s.startswith(("/", "~", "$", "%")) or set(s) & set("<>:"):
        return ""  # a drive, a root, a home, a variable of the machine, a URL (`:`): no path of the project
    parts = [x for x in PurePosixPath(s).parts if x not in (".", "")]
    return "" if not parts or ".." in parts else "/".join(parts)


def _task(plan: dict, raw: dict) -> None:
    title = _content(raw.get("title") or raw.get("task"), 200)
    if not title:
        return
    files = [f for f in (rel_path(x) for x in _list(raw.get("files"))) if f]
    check = _content(raw.get("check"), 400)
    needs = [_text(x, 12) for x in _list(raw.get("needs")) if _text(x, 12)]
    k = _key(title)
    hit = next((t for t in plan["tasks"] if (_key(t["title"]) == k if k else t["title"] == title)), None)
    if hit is None:
        if len(plan["tasks"]) >= MOST_TASKS:
            return
        n = 1 + max([int(t["id"][1:]) for t in plan["tasks"] if t["id"][1:].isdigit()] or [0])
        hit = {"id": f"t{n}", "title": title, "files": [], "check": "", "needs": []}
        plan["tasks"].append(hit)
    if files:
        hit["files"] = list(dict.fromkeys(files))[:MOST_FILES]
    if check:
        hit["check"] = check
    if needs:
        hit["needs"] = needs


DROP_FROM = ("open", "risks", "done_when", "principles", "out_of_scope", "in_scope")  # then a task, last


def _drop(out: dict, patch: dict, held: set) -> None:
    """Each line of "drop" takes ONE line out, by its words: of the first list of DROP_FROM that holds it (an answer
    settled a line of "open": that one, never a same-worded line of the scope or a task), else the task of that title.
    Never a question he left unanswered (`held`). "drop_tasks", the field's older name, names tasks alone."""
    for k in dict.fromkeys(_key(_text(x, 300)) for x in _list(patch.get("drop"))):
        if not k:
            continue
        for field in DROP_FROM:
            items = out["spec"][field] if field in SPEC else out[field]
            hit = [x for x in items if _key(x) == k and not (field == "open" and k in held)]
            if hit:
                items.remove(hit[0])
                break
        else:
            out["tasks"] = [t for t in out["tasks"] if _key(t["title"]) != k]
    old = {_key(_text(x, 200)) for x in _list(patch.get("drop_tasks"))} - {""}
    out["tasks"] = [t for t in out["tasks"] if _key(t["title"]) not in old]


def apply(plan: dict, patch, project=None, keep=()) -> dict:
    """`keep`: the questions he left unanswered (crew/planner.py): no reply takes one of them out of "open"."""
    del project  # paths are judged by their spelling alone (rel_path): no file of the project is read
    out = copy.deepcopy(plan)
    if not isinstance(patch, dict):
        return _settle(out)
    for field, most in (("goal", 2000), ("for_whom", 400)):
        s = _content(patch.get(field), most)
        if s:
            out[field] = s
    _drop(out, patch, {_key(x) for x in keep})  # BEFORE what the patch adds: a line it sends may say an older one better
    for field in LISTS:
        _add(out[field], patch.get(field))
    for field in SPEC:
        _add(out["spec"][field], patch.get(field))
    for raw in _list(patch.get("tasks")):
        if isinstance(raw, dict):
            _task(out, raw)
    return _settle(out)


def decide(plan: dict, q: dict, chosen: str) -> dict:
    out = copy.deepcopy(plan)
    out["decisions"].append({"question": q["text"], "chosen": _text(chosen, 1000), "options": list(q["options"]),
                             "why": q.get("why") or "", "by": "you"})
    return _settle(out)


def assume(plan: dict, q: dict) -> dict:
    out = copy.deepcopy(plan)
    out["assumptions"].append({"question": q["text"], "took": q["options"][0], "why": q.get("why") or ""})
    return _settle(out)


def leave_open(plan: dict, text: str) -> dict:
    """A question he left unanswered, listed as open in its own words: Halo's line, so no placeholder rule reads it
    (a question about a "TBD" date is a question)."""
    out = copy.deepcopy(plan)
    s, have = _text(text, 300), {_key(x) for x in out["open"]}
    if s and _key(s) not in have and s not in out["open"]:
        out["open"].append(s)
    return _settle(out)


def finished(plan: dict) -> dict:
    out = copy.deepcopy(plan)
    out["state"] = "finished"
    return _settle(out)


def problems(plan: dict) -> list:
    out = []
    if not plan.get("goal"):
        out.append(W.PROBLEM_GOAL)
    if not plan.get("for_whom"):
        out.append(W.PROBLEM_FOR)
    if not plan.get("tasks"):
        out.append(W.PROBLEM_NO_TASK)
    for t in plan.get("tasks") or []:
        if not t.get("files"):
            out.append(W.PROBLEM_FILES.format(id=t["id"], title=t["title"]))
        if not t.get("check"):
            out.append(W.PROBLEM_CHECK.format(id=t["id"], title=t["title"]))
    if not plan.get("done_when"):
        out.append(W.PROBLEM_DONE)
    return out


def _settle(plan: dict) -> dict:
    plan["problems"] = problems(plan)
    return plan


def counts(plan: dict) -> dict:
    return {"known": len(plan.get("decisions") or []), "open": len(plan.get("open") or []),
            "assumed": len(plan.get("assumptions") or []), "tasks": len(plan.get("tasks") or []),
            "problems": len(plan.get("problems") or [])}


def to_yaml(plan: dict) -> str:
    import yaml
    return yaml.safe_dump(plan, sort_keys=False, allow_unicode=True, default_flow_style=False, width=110)
