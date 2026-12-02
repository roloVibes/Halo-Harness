"""halo_harness.crew_cli_parts -- what `halo agents` and `halo workflows` share (Halo 3.6.0.0 R5): list a kind's files
nearest first, show one, make one of yours from a starter (or a blank one), copy one to edit (3.6.0.0 R5d), open one to edit (your $VISUAL / $EDITOR on
your file, else Studio's tab on it), and wait for a Try it run to end.

Every file is in ~/.halo/crew/<kind>s/ (yours) or a trusted project's .halo/crew/<kind>s/; the starters ship read-only
(halo_harness/templates/crew/). Nothing here writes anything but the one file of yours a `new` asks for.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

TABS = {"agent": "1 · Agents", "workflow": "2 · Workflows", "map": "3 · Map"}


def list_rows(kind: str, cwd, state_dir=None) -> list:
    """The rows `halo <kind>s list` prints, in its order (3.6.0.36 D point 1: the ONE source of that list and of Setup's
    Map step's workflows, studio/setup_state.team_block): `name`, `scope`, `for` (what it does; a workflow's whole),
    `shadowed` (an earlier row has the name) and the file's row itself as `row`."""
    from halo_harness.crew import store
    seen, out = set(), []
    for r in store.rows(kind, cwd=cwd, state_dir=state_dir):
        what = str(r.get("does") or r.get("for") or "").strip().replace("\n", " ")
        what = what if kind == "workflow" else what[:70]  # 3.6.0.32 W: a workflow's `for` whole (what it does, when to pick it)
        out.append({"name": r["name"], "scope": r["_scope"], "for": what, "shadowed": r["name"] in seen, "row": r})
        seen.add(r["name"])
    return out


def print_list(kind: str, cwd: Path, extra=None) -> int:
    from halo_harness.crew import store
    rows = list_rows(kind, cwd)
    if not rows:
        print(f"no {kind}s (the ones that ship with Halo are missing: check the install)")
        return 0
    for x in rows:
        r, what = x["row"], x["for"]
        bad = f"  problem: {r['_problems'][0]}" if r.get("_problems") else ""
        more = f"  {extra(r)}" if extra else ""
        print(f"  {r['name']:<22} {store.scope_words(r['_scope'], short=True):<8}{' (shadowed)' if x['shadowed'] else ''} {what}{more}{bad}")
        said = store.own_copy_line(r) if kind == "workflow" else ""
        if said:  # 3.6.0.32 W ruling 5: his file says own_copy: true; what a run does today, under its row
            print(f"    {said}")
    return 0


def show(kind: str, name: str, cwd: Path) -> int:
    from halo_harness.crew import store
    got = store.load(kind, name, cwd=cwd)
    if got is None:
        print(f"halo {kind}s show: no {kind} named {name!r} (halo {kind}s list)", file=sys.stderr)
        return 1
    print(f"# {got['_path']} ({store.scope_words(got['_scope'])})")
    print(store.dump(store.clean(got)).rstrip())
    used = store.used_by(name, cwd=cwd) if kind == "agent" else store.maps_with(name, cwd=cwd)
    if used:
        print(f"# used by: {', '.join(used)}")
    said = store.own_copy_line(got) if kind == "workflow" else ""
    if said:  # 3.6.0.32 W ruling 5: the file is his and stays as it is; the line says what a run does today
        print(f"# {said}")
    return 0


def new(kind: str, name: str, start: "str | None", cwd: Path, blank: dict) -> int:
    from halo_harness.crew import store
    from halo_harness.crew.formats import name_problem
    bad = name_problem(name)
    if bad:
        print(f"halo {kind}s new: {bad}", file=sys.stderr)
        return 2
    if store.find(kind, name, cwd=cwd, scope="yours"):
        print(f"halo {kind}s new: you have a {kind} named {name} already (halo {kind}s edit {name})", file=sys.stderr)
        return 1
    if start:
        got = store.load(kind, start, cwd=cwd)
        if got is None:
            print(f"halo {kind}s new: no {kind} named {start!r} to start from (halo {kind}s list)", file=sys.stderr)
            return 1
        raw = {**store.clean(got), "name": name}
    else:
        raw = {**blank, "name": name}
    path = store.path_for(kind, name)
    store.write_text(path, store.dump(raw))
    print(f"wrote {path}" + (f" (from {start})" if start else "") + f"; halo {kind}s edit {name} opens it")
    return 0


def copy(kind: str, name: str, as_name: "str | None", cwd: Path) -> int:
    """`halo <kind>s copy <name> [--as <new>]` (3.6.0.0 R5d): your own copy to edit (crew/store.py own_copy)."""
    from halo_harness.crew import store
    try:
        path, new = store.own_copy(kind, name, as_name=as_name, cwd=cwd)
    except ValueError as e:
        print(f"halo {kind}s copy: {e}", file=sys.stderr)
        return 1
    print(f"wrote {path} (a copy of {name}); halo {kind}s edit {new} opens it")
    return 0


def edit(kind: str, name: str, cwd: Path) -> int:
    from halo_harness.crew import store
    found = store.find(kind, name, cwd=cwd)
    if found is None:
        print(f"halo {kind}s edit: no {kind} named {name!r} (halo {kind}s list)", file=sys.stderr)
        return 1
    path, scope = found
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if scope != "starter" and editor and sys.stdin.isatty():
        try:
            from halo_harness.closing import scrubbed_env, start_persons  # the person's editor: never ended with Halo
            return start_persons(subprocess.call, [*editor_argv(editor), str(path)], env=scrubbed_env())
        except (OSError, ValueError) as e:  # 3.6.0.0 R5 fix: one plain line, never a traceback
            print(f"halo {kind}s edit: your editor ({editor}) did not start ({type(e).__name__}): set VISUAL or EDITOR "
                  f"to one that runs, or open it in Studio: halo studio --edit {kind}:{name}", file=sys.stderr)
            return 1
    if scope == "starter":
        own = path.stem  # 3.6.0.5: the found file's own name (`starter` finds auto), which own_copy really copies
        print(f"{own} ships with Halo (read-only): halo {kind}s copy {own} makes yours (my-{own})")
    print(f"opening Studio on it: halo studio --edit {kind}:{name} (Agents -> {TABS[kind]})")
    from halo_harness.studio_edit_cli import open_in_studio
    return open_in_studio(kind, name, no_open=False, prog=f"halo {kind}s edit")


def editor_argv(editor: str) -> list:
    """$VISUAL / $EDITOR as an argv: a path that exists as it is (a Windows "Program Files" path, spaces and all),
    else the words, quotes honoured."""
    import shlex
    if Path(editor.strip().strip('"')).is_file():
        return [editor.strip().strip('"')]
    words = shlex.split(editor, posix=os.name != "nt")
    return [w.strip('"') for w in words] or [editor]


WAIT_S = 3600.0  # the longest a terminal waits on a Try it run (it runs inside this command, so it ends with it)


def wait_try(rec: dict, state_dir=None, poll: float = 0.5, limit: float = WAIT_S) -> dict:
    """Wait for a Try it run to end; its record. Bounded (3.6.0.0 R5 fix): a record that is gone, `limit` seconds, or
    Ctrl+C end the wait with a record that says why."""
    from halo_harness.crew import trial
    if rec.get("state") not in ("running", "stopping"):
        return rec
    tid = rec.get("id")
    end = time.monotonic() + limit
    try:
        while True:
            got = trial.get(str(tid), state_dir)
            if got is None:
                return {**rec, "state": "lost", "error": f"the Try it record {tid} is gone; nothing more to wait for"}
            if got.get("state") not in ("running", "stopping"):
                return got
            if time.monotonic() >= end:
                return {**got, "state": "cut short", "error": f"stopped after {int(limit)} s without an end; try it in Studio "
                                                              "(Agents -> 1 · Agents) for a longer run"}
            time.sleep(poll)
    except KeyboardInterrupt:  # P1 (F7): a stop from the keyboard stops the run by Try it's own Stop (crew/trial.py)
        return _stop_try(rec, str(tid), state_dir, poll)


STOP_WAIT_S = 60.0  # the stopped run's own end (its process ended, its copy dropped, its record written)


def _stop_try(rec: dict, tid: str, state_dir, poll: float) -> dict:
    """Stop a Try it run the way Studio's Stop does and wait for its record's end; a second stop ends the wait at once."""
    from halo_harness.crew import trial
    try:
        trial.stop(tid, state_dir)
        end = time.monotonic() + STOP_WAIT_S
        while time.monotonic() < end:
            got = trial.get(tid, state_dir)
            if got is not None and got.get("state") not in ("running", "stopping"):
                return got
            time.sleep(poll)
    except KeyboardInterrupt:
        return {**rec, "state": "stopped", "error": "ended at once by a second stop; its record may not have been written"}
    return {**rec, "state": "stopped", "error": f"stopped; its end was not written within {int(STOP_WAIT_S)} s"}


def stopped_words(rec: dict, wf=None) -> str:
    """P1: a stopped workflow's Try it in the words of every other end. 3.6.0.33 R-S3: from the one function the
    runner's facts give (crew/run_truth.stopped_words), with the workflow the Try it was started with."""
    from halo_harness.crew.run_truth import stopped_words as words
    return words(rec.get("steps"), (wf or {}).get("steps"))


def say_try(rec: dict, wf=None) -> int:
    cost = rec.get("cost_usd")
    money = f", ${cost:.4f}" if isinstance(cost, (int, float)) else ""
    print(f"Try it {rec.get('state')}: {rec.get('agent')}{money} on {rec.get('model') or 'each agent its own model'}")
    if rec.get("state") == "stopped" and rec.get("kind") == "workflow":  # P1 (F7): the words of every other end
        print(stopped_words(rec, wf))
    for s in rec.get("steps") or []:
        print(f"  step {s.get('n', '?')}: {s.get('name', '')} -- {s.get('state', '')}")
    text = str(rec.get("reply") or rec.get("error") or "").strip()
    if text:
        print(text)
    return 0 if rec.get("state") == "done" else 1
