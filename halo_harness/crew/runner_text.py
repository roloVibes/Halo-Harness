"""halo_harness.crew.runner_text -- the words the step runner sends and reads (Halo 3.6.0.0 R2, crew/runner.py).

    step_prompt(wf, step, i, request, carry, prev, rnd, agent, said)   what one agent of a step is asked (said:
                                      what the check's agent answered last round, P8)
    hand_on(calls) -> text            each agent's reply under its name: the next step's input
    check_prompt(until, hand, step, by)   the one yes/no question after a step that repeats, asked of `by`
    said_yes(text) -> bool            the check's answer: its first word is yes
    answer(text) -> str               "yes", "no" (a no that stands alone), or "" (neither: not known)

Everything the agents and the person wrote (the request, what a step handed on) goes in labelled as what it is.
"""

from __future__ import annotations

import re

from halo_harness.crew.formats import checker_of

_YES = re.compile(r"^\W*(yes|no)\b", re.I)


def short(text, n: int = 160) -> str:
    t = str(text or "").strip()
    return t if len(t) <= n else t[: n - 3] + "..."


def first_line(text) -> str:
    for ln in str(text or "").splitlines():
        if ln.strip():
            return short(ln.strip(), 200)
    return ""


CHECK_SAID_MAX = 1200  # P8 (3.6.0.37): at most this much of the check's answer goes back to the next round


def step_prompt(wf: dict, step: dict, i: int, request: str, carry: str, prev: str, rnd: int, agent: str,
                said: str = "") -> str:
    others = [a for a in step.get("agents") or [] if a != agent]
    lines = [f"You are {agent}, working on step {i} \"{step.get('name')}\" of the workflow {wf.get('name')}"
             f" ({str(wf.get('for') or '').strip()})."]
    if others:
        lines.append(f"{', '.join(others)} work on this step at the same time as you; do your own part.")
    lines.append(f"The request:\n{request}")
    gets = str(step.get("gets") or "").strip()
    if carry:
        lines.append(f"You get {gets or 'what the step before handed on'}. What the step before handed on:\n{carry}")
    elif gets:
        lines.append(f"You get: {gets} (from the request above).")
    hands = str(step.get("hands") or "").strip()
    if rnd > 1 and prev:
        until = str((step.get("repeat") or {}).get("until") or "")
        lines.append(f"Round {rnd}: after the last round the check \"{until}\" said no. What this step handed on then:\n{prev}\n"
                     "Do the step again and fix what kept the check from saying yes.")
        if str(said or "").strip():  # P8 C8-1: what the agent that answered the check said, labelled as its words
            lines.append(f"What {checker_of(step)} said when it answered the check:\n{short(said, CHECK_SAID_MAX)}")
    lines.append(f"Hand on {hands or 'your result'}: end your reply with it, plainly.")
    return "\n\n".join(lines)


def hand_on(calls: list) -> str:
    """`[(name, Call)]` -> one text: each agent's reply under its name (one agent: its reply alone)."""
    good = [(n, c) for n, c in calls if c.ok]
    if len(good) == 1 and len(calls) == 1:
        return str(good[0][1].text or "").strip()
    return "\n\n".join(f"{n}:\n{str(c.text or '').strip()}" for n, c in good)


def check_prompt(until: str, hand: str, step: dict, by: str = "") -> str:
    """`by`: the agent asked (P8). When it is not the step's last agent, a no is asked to say what is wrong and where
    (its words go back to the step's agents); a self-check's prompt is as it always was."""
    agents = step.get("agents") or []
    more = ("If it is no, then say what is wrong and where, in at most ten lines: the step is done again and its agents "
            "are sent these words.\n") if by and (not agents or by != agents[-1]) else ""
    return (f"A check after the step \"{step.get('name')}\". Change nothing. Is this true now: \"{until}\"?\n"
            "Look if you need to, then answer with one word first -- yes or no -- and one line why.\n"
            f"{more}\nWhat the step handed on:\n{hand}")


_ALONE = re.compile(r"\W*$|[ \t]*[.,:;!?*_)\u2013\u2014\n-]")


def answer(text) -> str:
    """A check's answer as its first word says it: "yes", "no", or "" when it is neither. A first word "no" counts
    only when it stands alone (the end, or punctuation after it): "No failures. All 3 tests passed." is not a no (a
    real run read it as one). "" is never a quiet no: the step's task is then not known."""
    t = str(text or "")
    m = _YES.match(t)
    if not m:
        return ""
    if m.group(1).lower() == "yes":
        return "yes"
    return "no" if _ALONE.match(t[m.end():]) else ""


def said_yes(text) -> bool:
    return answer(text) == "yes"
