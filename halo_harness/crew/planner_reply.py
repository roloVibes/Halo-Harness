"""halo_harness.crew.planner_reply -- read the planner model's reply, mend it, or refuse it whole (Halo 3.6.0.28 P1).

    read(text) -> (obj | None, notes, why)

A reply is ONE JSON object (crew/planner.py SYSTEM). What a model really sends is read too: a code fence around it
(NOTE_FENCED), words before or after it (NOTE_WRAPPED), the object twice (NOTE_REPEATED: the first is read), an
object cut off at any byte (NOTE_CUT: closed after the last whole value, so a question or a task that was cut in the
middle is left out, never half taken). Nothing usable: `(None, notes, why)` and the caller keeps the last good plan.

    questions(obj, asked) -> (questions, notes)   the round's questions: 2 to 4 options each, at most 5, none asked before
    key(text)                                     the spelling two questions are compared by
"""

from __future__ import annotations

import json
import re

from halo_harness.crew import planner_words as W

_FENCE = re.compile(r"```[A-Za-z]*\s*\n?(.*?)(?:```|$)", re.S)
MAX_Q, MAX_OPTIONS, MIN_OPTIONS = 5, 4, 2


def _closers(s: str) -> "tuple[list, bool]":
    """The closers of `s`'s open brackets (innermost last) and whether it ends inside a string."""
    stack, in_str, esc = [], False, False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack:
            stack.pop()
    return stack, in_str


def _whole_here(stack: list) -> bool:
    """A cut may close here: between whole items of the reply's own lists (`questions`, `plan`'s lists: depth 2 and 3)
    or between whole fields of the reply or of `plan` (depth 1 and 2). Inside a question or a task it may not: a
    question with its options cut short would be taken as if whole."""
    if not stack:
        return True
    return (stack[-1] == "]" and len(stack) <= 3) or (stack[-1] == "}" and len(stack) <= 2)


def _mend(s: str):
    """The longest whole prefix of a cut object, closed: cut back to each `,` / `}` / `]` from the end."""
    cuts = [i for i, ch in enumerate(s) if ch in ",}]"]
    for i in reversed(cuts[-400:]):
        head = s[:i] if s[i] == "," else s[:i + 1]
        stack, in_str = _closers(head)
        if in_str or not _whole_here(stack):
            continue
        try:
            got = json.loads(head.rstrip().rstrip(",") + "".join(reversed(stack)))
        except ValueError:
            continue
        if isinstance(got, dict):
            return got
    return None


def read(text) -> "tuple[object, list, str]":
    s = str(text or "").strip()
    notes: list = []
    fence = _FENCE.search(s)
    if fence and "{" in fence.group(1):
        s = fence.group(1).strip()
        notes.append(W.NOTE_FENCED)
    start = s.find("{")
    if start < 0:
        return None, notes, W.WHY_NO_JSON
    if s[:start].strip():
        notes.append(W.NOTE_WRAPPED)
    dec = json.JSONDecoder()
    try:
        obj, end = dec.raw_decode(s[start:])
    except ValueError:
        obj = _mend(s[start:])
        if not isinstance(obj, dict):
            return None, notes, W.WHY_NO_JSON
        notes.append(W.NOTE_CUT)
        return obj, notes, ""
    rest = s[start + end:].strip()
    if rest.startswith("{"):
        notes.append(W.NOTE_REPEATED)
    elif rest and W.NOTE_WRAPPED not in notes:
        notes.append(W.NOTE_WRAPPED)
    if not isinstance(obj, dict):
        return None, notes, W.WHY_NO_JSON
    return obj, notes, ""


def key(text) -> str:
    """Its words in any script, case folded, punctuation dropped ('' for a text with no letter or digit: a key of ''
    is never a match)."""
    return " ".join(re.sub(r"[\W_]+", " ", str(text or "").casefold()).split())


def _line(v, most: int) -> str:
    return " ".join(str(v or "").split())[:most] if isinstance(v, (str, int, float)) else ""


def questions(obj, asked) -> "tuple[list, list]":
    """The round's questions from a read reply: each {text, why, options}; a question asked before (in `asked`, keys)
    or twice in this reply, or without 2 to 4 options, is left out and a note says how many."""
    raw = obj.get("questions") if isinstance(obj, dict) else None
    raw = raw if isinstance(raw, list) else []
    from halo_harness.crew.plan_doc import is_template
    seen, out, again, bad = set(asked or ()) - {""}, [], 0, 0
    for q in raw:
        if not isinstance(q, dict):
            bad += 1
            continue
        text = _line(q.get("q") or q.get("question") or q.get("text"), 300)
        opts = [o for o in (_line(x, 160) for x in (q.get("options") or [] if isinstance(q.get("options"), list) else []))
                if o and not is_template(o)]
        opts = list(dict.fromkeys(opts))[:MAX_OPTIONS]
        if not text or is_template(text) or len(opts) < MIN_OPTIONS:
            bad += 1
            continue
        k = key(text)
        if k and k in seen:
            again += 1
            continue
        if k:
            seen.add(k)
        out.append({"text": text, "why": _line(q.get("why"), 240), "options": opts})
    notes = []
    if again:
        notes.append(W.NOTE_ASKED.format(n=again, **W.plural(again)))
    if bad:
        notes.append(W.NOTE_MALFORMED.format(n=bad, **W.plural(bad)))
    if len(out) > MAX_Q:
        notes.append(W.NOTE_MORE)
    return out[:MAX_Q], notes
