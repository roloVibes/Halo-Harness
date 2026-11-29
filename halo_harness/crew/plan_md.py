"""halo_harness.crew.plan_md -- a plan's Markdown, made from its data and never written by hand (Halo 3.6.0.28 P1).

    render(plan) -> text      the same plan: the same bytes (no time, no path of this machine, LF only)
"""

from __future__ import annotations


def _items(lines: list, items, empty: str = "") -> None:
    if not items:
        if empty:
            lines.append(f"_{empty}_")
        lines.append("")
        return
    lines.extend(f"- {x}" for x in items)
    lines.append("")


def render(plan: dict) -> str:
    p = plan or {}
    state = "finished" if p.get("state") == "finished" else "being planned (the interview goes on)"
    lines = [f"# Plan: {p.get('name', '')}", "", f"Made by Halo's planner from your answers; {state}. Halo writes this file "
             "and plan.yaml from the plan it keeps: what you change here by hand stays until the plan next changes (an answer, "
             "an accepted objection), which writes both again.", "", "## Goal", "", p.get("goal") or "_missing_", "",
             "## Who it is for", "", p.get("for_whom") or "_missing_", "", "## Principles", ""]
    _items(lines, p.get("principles"), "none yet")
    spec = p.get("spec") or {}
    lines += ["## In scope", ""]
    _items(lines, spec.get("in_scope"), "none yet")
    lines += ["## Out of scope", ""]
    _items(lines, spec.get("out_of_scope"), "none yet")
    lines += ["## Decisions", ""]
    if not p.get("decisions"):
        lines += ["_none yet_", ""]
    for d in p.get("decisions") or []:
        others = [o for o in d.get("options") or [] if o != d.get("chosen")]
        lines.append(f"- **{d.get('question')}** {d.get('chosen')}" + (f" (also offered: {'; '.join(others)})" if others else ""))
        if d.get("why"):
            lines.append(f"  - why it matters: {d['why']}")
    lines.append("")
    lines += ["## Tasks", ""]
    if not p.get("tasks"):
        lines += ["_none yet_", ""]
    for t in p.get("tasks") or []:
        lines.append(f"### {t.get('id')}. {t.get('title')}")
        lines.append("")
        lines.append("- files: " + (", ".join(f"`{f}`" for f in t.get("files") or []) or "_none yet_"))
        lines.append("- check: " + (f"`{t['check']}`" if t.get("check") else "_none yet_"))
        if t.get("needs"):
            lines.append("- needs: " + ", ".join(t["needs"]))
        lines.append("")
    lines += ["## Risks", ""]
    _items(lines, p.get("risks"), "none named yet")
    lines += ["## Open questions", ""]
    _items(lines, p.get("open"), "none")
    lines += ["## Assumptions", ""]
    if not p.get("assumptions"):
        lines += ["_none_", ""]
    for a in p.get("assumptions") or []:
        lines.append(f"- **{a.get('question')}** taken: {a.get('took')} (you let the planner decide)")
    if p.get("assumptions"):
        lines.append("")
    lines += ["## Done when", ""]
    _items(lines, p.get("done_when"), "not said yet")
    lines += ["## What is still missing", ""]
    _items(lines, p.get("problems"), "nothing")
    return "\n".join(lines).rstrip("\n") + "\n"
