"""halo_harness.crew.plan_store -- where a plan is written, its names, its record of the talk (Halo 3.6.0.28 P1).

    where(cwd, state_dir) -> {in_project, why, project, plans, talk, shown}
        why "project": <project>/.halo/plans/ (with .halo/plans/.gitignore `*` the first time); "home" (Studio runs in
        the home folder) and "untrusted" (the folder is not trusted): NOTHING in the folder, the plans go to
        <state>/plans/<folder key>/. The talk (each round as asked and answered) is always under
        <state>/crew/.planner/<folder key>/, never the project; the plan's files hold his goal and what he chose or typed.
    new_name(goal, taken)        names(where)        write_files(where, plan) -> {plan_yaml, plan_md}
    append(path, entry)          read(path) -> [entry]: one whole answer a line; a record cut at any byte reads back to
                                 its last whole line (the cut tail is cut off before the next line is added)
    sweep(folder)                a `.tmp` a kill left is removed, never read as a plan

`<folder key>`: the first 16 hex digits of the SHA-256 of config/paths.folder_key of the project (the git top of
Studio's folder, or the folder): no path of this machine in a file name.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from pathlib import Path

from halo_harness.crew import plan_doc, plan_md, store

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))}
LOCKS: dict = {}
_LOCKS_LOCK = threading.Lock()


def lock_of(path) -> threading.Lock:
    with _LOCKS_LOCK:
        return LOCKS.setdefault(str(path), threading.Lock())


def name_ok(name) -> bool:
    return bool(_NAME.match(str(name or "")))


def _is_home(project: Path) -> bool:
    from halo_harness.config.paths import folder_key, home
    try:
        return folder_key(project.absolute()) == folder_key(home().absolute()) or project.absolute().parent == project.absolute()
    except Exception:
        return True


def where(cwd, state_dir=None) -> dict:
    from halo_harness import project_gate
    from halo_harness.config.paths import folder_key
    project = store.repo_of(cwd)
    key = hashlib.sha256(folder_key(Path(project).absolute()).encode("utf-8")).hexdigest()[:16]
    state = store.state_dir_of(state_dir)
    talk = state / "crew" / ".planner" / key
    if _is_home(Path(project)):
        why = "home"
    else:
        why = "project" if project_gate.trusted(project) else "untrusted"
    plans = Path(project) / ".halo" / "plans" if why == "project" else state / "plans" / key
    shown = ".halo/plans/" if why == "project" else f"~/{_home_rel(plans)}/"
    return {"in_project": why == "project", "why": why, "project": Path(project), "plans": plans, "talk": talk,
            "shown": shown}


def _home_rel(path: Path) -> str:
    from halo_harness.config.paths import home
    try:
        return Path(path).absolute().relative_to(home().absolute()).as_posix()
    except ValueError:
        return Path(path).name


def shown_path(w: dict, name: str, file: str = "") -> str:
    return f"{w['shown']}{name}/{file}"


def new_name(goal: str, taken) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", str(goal or "").lower()).split()[:4]
    base = "-".join(words)[:40].strip("-") or "plan"
    if base in _RESERVED or base.split("-")[0] in _RESERVED:
        base = f"plan-{base}"[:40]
    have = set(taken or ())
    name, n = base, 2
    while name in have:
        name, n = f"{base}-{n}", n + 1
    return name


def journal(w: dict, name: str) -> Path:
    return w["talk"] / f"{name}.jsonl"


def names(w: dict) -> list:
    sweep(w["talk"])
    try:
        return sorted(p.stem for p in w["talk"].glob("*.jsonl") if name_ok(p.stem))
    except OSError:
        return []


def append(path: Path, entry: dict) -> None:
    """One whole line, flushed to the disk before it returns. A tail a kill cut off is removed first, so a new line
    never joins a broken one."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    with lock_of(path):
        with open(path, "a+b") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            if size:
                fh.seek(0)
                data = fh.read()
                keep = data.rfind(b"\n") + 1
                if keep != size:
                    fh.truncate(keep)
                fh.seek(0, os.SEEK_END)
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())


def read(path: Path) -> list:
    """Every whole line of the record, in order; a cut or broken line and everything after it is not read."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    out = []
    for raw in data.split(b"\n")[:-1]:  # the part after the last newline is a cut line (or nothing)
        try:
            entry = json.loads(raw.decode("utf-8"))
        except ValueError:
            break
        if not isinstance(entry, dict) or not entry.get("e"):
            break
        out.append(entry)
    return out


def sweep(folder) -> None:
    try:
        tmps = [p for p in Path(folder).glob(".*.tmp") if p.is_file()]
    except OSError:
        return
    for p in tmps:
        with lock_of(p.parent / p.name[1:].rsplit(".", 2)[0]):  # store.write_text's `.<name>.<ns>.tmp`: its file's lock
            try:
                p.unlink()
            except OSError:
                pass


GITIGNORE = "*\n"


def gitignore_due(w: dict) -> bool:
    """The project's first plan writes `.halo/plans/.gitignore`: none is there and no plan folder is there yet (a
    plans folder he or a clone made is no plan). Once a plan is there and he deleted the file, it stays deleted."""
    if not w["in_project"] or (w["plans"] / ".gitignore").exists():
        return False
    try:
        return not any((p / "plan.yaml").exists() for p in w["plans"].iterdir() if p.is_dir())
    except OSError:
        return True


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_files(w: dict, plan: dict, *, mend: bool = False) -> dict:
    """plan.yaml and plan.md of `plan` (each written whole, only when its bytes change); `.halo/plans/.gitignore` `*`
    with the project's first plan (gitignore_due). `mend` (opening a plan, a read): a file that is gone, or that still
    holds what Halo wrote last, is written; one he changed by hand is left as he left it (the next answer writes it).
    ONE writer of a plan's files at a time: the page reading a plan (a mend) meets its turn writing it, and two writers
    of one file at once (the note of what Halo wrote last, `.gitignore`) is an error on Windows."""
    folder = w["plans"] / plan["name"]
    with lock_of(w["plans"] / ".gitignore"):
        if gitignore_due(w):
            store.write_text(w["plans"] / ".gitignore", GITIGNORE)
    with lock_of(folder):
        _write(w, plan, folder, mend)
    return {"plan_yaml": shown_path(w, plan["name"], "plan.yaml"), "plan_md": shown_path(w, plan["name"], "plan.md"),
            "in_project": w["in_project"]}


def _write(w: dict, plan: dict, folder: Path, mend: bool) -> None:
    sweep(folder)
    marks_at = w["talk"] / f"{plan['name']}.files.json"
    try:
        marks = json.loads(marks_at.read_text(encoding="utf-8"))
        marks = marks if isinstance(marks, dict) else {}
    except (OSError, ValueError):
        marks = {}
    changed = False
    for file, text in (("plan.yaml", plan_doc.to_yaml(plan)), ("plan.md", plan_md.render(plan))):
        path, data = folder / file, text.encode("utf-8")
        with lock_of(path):
            try:
                now = path.read_bytes()
            except OSError:
                now = None
            if now != data and not (mend and now is not None and marks.get(file) != _sha(now)):
                store.write_text(path, text)
                now = data
            if now == data and marks.get(file) != _sha(data):
                marks[file], changed = _sha(data), True
    if changed:
        store.write_text(marks_at, json.dumps(marks, sort_keys=True))
