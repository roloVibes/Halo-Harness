"""halo_harness.outcomes.handback_line -- Halo's own record of a helper's work as ONE line (3.6.0.37 P5).

Written by Halo, never by the helper: the first line inside the `<task_result>` main reads (the foreground result, a
background notice, a resume, each section of a fan-out), the second line of the terminal's "sub-agent finished" note
and a line of Studio's sheet on the map. Built from the helper's `agent-<id>.evidence.json` (outcomes/session.py), the
one source of all three:

    [Halo's record: tests: `python -m pytest -q` exit 0, 12 passed · written: src/a.py, b.py (+40 -3)]
    [Halo's record: tests: `npm test` exit not known · written: no file]
    [Halo's record over its 2 runs: tests: none run · written: a.py, b.py (line counts not known)]
    [Halo's record: not known -- the record of its calls could not be read]

Tests: the last three test runs the record holds (a command cut at 90 characters), then "and N more"; an exit and the
counts are what the command printed. Written: the first three files, then "and N more", then the lines added and
removed when git counted them. "over its N runs": the record covers every prompt the helper was given (its task, each
resume, an acceptance retry). At most `LINE_CAP` characters. Programs that parse a hand-back call `strip()` first.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from halo_harness.outcomes.evidence import Evidence, load
from halo_harness.outcomes.lines import SHOWN, TARGET_CAP, _cut, test_line

HEAD = "[Halo's record"
LINE_CAP = 600
NOT_KNOWN = f"{HEAD}: not known -- the record of its calls could not be read]"
# 3.6.0.37 P6: Halo's retry or refusal line (agent/helper_retry.py) may come first, before the record line
_HALO_LINES = r"(?:\[(?:Halo retried this helper once|\d+ calls? of this helper (?:was|were) refused)[^\n]*\]\n)*"
_AFTER_TAG = re.compile(r'(<task_result task_id="[^"]*">\n)(' + _HALO_LINES + r')(\[Halo\'s record[^\n]*\])\n')


def line(ev, *, runs: int = 1) -> str:
    """The line for `ev` (an Evidence, its dict, or None when the record could not be read)."""
    if ev is None:
        return NOT_KNOWN
    ev = ev if isinstance(ev, Evidence) else Evidence.from_dict(ev)
    if not ev.transcript:
        return NOT_KNOWN
    tests = list(ev.tests or [])
    said = "; ".join(test_line(t, unknown="not known") for t in tests[-SHOWN:])
    tests_part = "tests: " + (said + (f" and {len(tests) - SHOWN} more" if len(tests) > SHOWN else "") if tests
                              else "none run")
    files = list(ev.written or [])
    if files:
        d = ev.diff or {}
        stat = (f" (+{d.get('added', 0)} -{d.get('removed', 0)})" if d.get("added") or d.get("removed")
                else " (line counts not known)")
        written = ("written: " + ", ".join(_cut(p, TARGET_CAP) for p in files[:SHOWN])
                   + (f" and {len(files) - SHOWN} more" if len(files) > SHOWN else "") + stat)
    else:
        written = "written: no file"
    head = HEAD + (f" over its {runs} runs" if runs > 1 else "")
    out = " ".join(f"{head}: {tests_part} · {written}]".split())
    return out if len(out) <= LINE_CAP else out[:LINE_CAP - 4] + "...]"


def runs_of(nodes) -> int:
    """The prompts a helper was given: its log's user nodes with no `kind` (agent/log.py append_user)."""
    return sum(1 for n in nodes or () if isinstance(n, dict) and n.get("type") == "user" and n.get("kind") is None)


def for_row(row: Optional[dict], nodes) -> str:
    """The line of a helper whose record `record_subagent` just wrote (`row`: its return, None when it failed)."""
    path = (row or {}).get("evidence")
    return line(load(path) if path else None, runs=runs_of(nodes))


def for_transcript(transcript, nodes) -> str:
    """The line without its brackets for the helper whose transcript is `transcript` (Studio's sheet); "" when no
    record file lies beside it."""
    if not transcript:
        return ""
    path = Path(transcript).with_name(Path(transcript).stem + ".evidence.json")
    return plain(line(load(path), runs=runs_of(nodes))) if path.is_file() else ""


def plain(text: str) -> str:
    """The line without its outer brackets (the terminal's note and the sheet)."""
    return text[1:-1] if text.startswith(HEAD) and text.endswith("]") else text


def found(text: str) -> str:
    """Halo's lines right after the `<task_result ...>` tag `text` starts with, as one line (the record line, after
    a retry or refusal line of 3.6.0.37 P6 when there is one); "" when it has none."""
    m = _AFTER_TAG.match(text) if isinstance(text, str) else None
    return " ".join([*m.group(2).split("\n")[:-1], m.group(3)]) if m else ""


def head(text: str) -> str:
    """The `<task_result ...>` tag `text` starts with and Halo's lines under it; "" when it has none."""
    m = _AFTER_TAG.match(text) if isinstance(text, str) else None
    return m.group(0).rstrip("\n") if m else ""


def strip(text: str) -> str:
    """`text` without Halo's lines after each `<task_result ...>` tag: what a program read before 3.6.0.37."""
    return _AFTER_TAG.sub(r"\1", text) if isinstance(text, str) else text
