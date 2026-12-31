"""halo_harness.shadow -- git-shadow snapshots for `/rewind` (U5 scope B).

Every Write/Edit/Bash-that-changed-files step records the RESULTING content
of every file it touched into a real, isolated git repository under
`~/.halo/sessions/<slug>/<session_id>/shadow/` (mirroring OpenCode's
own snapshot mechanism and Claude Code's `file-history`), keyed as one git
commit per step. `/rewind <step>` (aliases `/undo` steps back, `/redo`
steps forward) restores the REAL working tree to that step. 3.6.0.37 (judge
F-1): only the files of the steps a rewind undoes (or a redo re-applies) are
written or deleted; a file no such step touched is left as it is on disk.

A real absolute path (Windows drive letters included) is "mangled" into a
safe, collision-free relative path inside the shadow repo (`_mangle`/
`_unmangle`) so the SAME shadow repo can track files from anywhere the
session touched, not just one subtree.

A file a LATER step created is deleted when rewinding past it (W4a), and
3.6.0.37 P1: a step also keeps each file's content from BEFORE it (a
separate commit its `before` key names, when that differs from what the
shadow holds), so a file first changed after the target goes back to what
it held before that first change, and the first edit can be undone.
"""

from __future__ import annotations

import functools
import json
import os
import queue
import re
from halo_harness import subprocess_safe as subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from halo_harness.privateio import private_mkdir, private_opener
from halo_harness.textlines import split_lines

_DRIVE_RE = re.compile(r"^([A-Za-z]):/(.*)$")
_HASH_RE = re.compile(r"^[0-9a-f]{40,64}$")

# 3.6.0.37 P1 (Q3): the largest file whose content from BEFORE an edit is kept, so its first edit can be put back.
# Only this "before" copy has a cap (what a step kept AFTER a change has none). Over it the file is "not kept": the
# confirming card of a rewind that would need it says `  not kept (over 10 MB): <path>`.
SHADOW_BEFORE_MAX_BYTES = 10 * 1024 * 1024
NOT_KEPT_LINE = "  not kept (over 10 MB): {path}"
_NOT_KEPT_PREFIX = "not kept: "  # a line of a before commit's message (the commit is the store's own, never listed)
_BEFORE_TIMEOUT_S = 5.0  # git's own answer for a Bash command's tracked file; past it: no before, never a hang
# 3.6.0.37 (judge F-2): ONE time budget for all of a Bash command's before-reads from git together; a file not read
# within it has no before, and the step is still recorded at once
BASH_BEFORE_BUDGET_S = 5.0
# judge F-3: what git answers for a Git LFS file when it may not download it; such a text is never a "before"
_LFS_POINTER = b"version https://git-lfs.github.com/spec/"


class _NotKept:
    def __repr__(self) -> str:
        return "NOT_KEPT"


NOT_KEPT = _NotKept()  # a "before" value: the file was there, over SHADOW_BEFORE_MAX_BYTES


def read_before(path) -> "bytes | None | _NotKept":
    """The bytes a file holds right now, read just before a Write/Edit/NotebookEdit runs: `None` when no file is
    there (the call creates it), `NOT_KEPT` when it is over `SHADOW_BEFORE_MAX_BYTES`. Raises OSError when a file
    is there but cannot be read (the caller keeps no before for it)."""
    p = Path(path)
    try:
        size = p.stat().st_size
    except FileNotFoundError:
        return None
    if not p.is_file():
        raise OSError("not a file")
    if size > SHADOW_BEFORE_MAX_BYTES:
        return NOT_KEPT
    return p.read_bytes()


def git_head_before(path, timeout: float = _BEFORE_TIMEOUT_S) -> "bytes | _NotKept | None":
    """3.6.0.37 P1 (Q4): a tracked file that was clean before a Bash command held what its commit holds; its bytes
    as git checks them out (`cat-file --filters`, so a CRLF checkout comes back CRLF). `NOT_KEPT` over the cap;
    `None` on any error or past `timeout` (no before: never a failed command, never a hang).

    Judge F-2/F-3: ONE git process, which never downloads (`GIT_LFS_SKIP_SMUDGE=1`) and never asks
    (`GIT_TERMINAL_PROMPT=0`); at most the cap plus one byte is read (over it: `NOT_KEPT`); a Git LFS pointer is no
    before (`None`: its text must never be written over the real file). The process is ended on every way out."""
    if timeout is None or timeout <= 0:
        return None
    deadline = time.monotonic() + timeout
    p = Path(path)
    env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0"}
    from halo_harness import git_own  # 3.6.0.46 B: the folder's own smudge filter is never run
    try:
        got = git_own.folder(p.parent, env, timeout=max(0.1, deadline - time.monotonic()))
        names = got.filters  # 3.6.0.48 B1: the whole Folder goes on (the transports it names are denied too)
        if git_own.folder_filter_of(p, names, env, timeout=max(0.1, deadline - time.monotonic())) is not None:
            return None  # the folder's own filter covers it: its smudged text is unknown, no before (as for LFS)
        argv, env = git_own.command(p.parent, "-C", str(p.parent), "cat-file", "--filters", f"HEAD:./{p.name}",
                                    env=env, filters=got)
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env=env)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    got: dict = {}

    def _read() -> None:
        try:
            got["data"] = proc.stdout.read(SHADOW_BEFORE_MAX_BYTES + 1)
        except (OSError, ValueError):
            got["data"] = None
    reader = threading.Thread(target=_read, name="shadow-before", daemon=True)
    reader.start()
    try:
        reader.join(max(0.0, deadline - time.monotonic()))
        data = None if reader.is_alive() else got.get("data")
        if data is None:
            return None
        if len(data) > SHADOW_BEFORE_MAX_BYTES:
            return NOT_KEPT
        if proc.wait(timeout=max(0.1, deadline - time.monotonic())) != 0 or data.startswith(_LFS_POINTER):
            return None
        return data
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    finally:
        _end_reader(proc, reader)


def _end_reader(proc, reader) -> None:
    """The before-read's git process ends here whatever happened (killed when still running), and its reader too."""
    try:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)
    except Exception:
        pass
    reader.join(5)
    try:
        proc.stdout.close()
    except Exception:
        pass

# vibes/review.md finding 69: snapshots ran git on the TUI thread and raced
# the Bash snapshot worker (two stores loading/appending the same index).
# Every snapshot job now goes through ONE FIFO worker thread (`enqueue_job`),
# and the mutating `ShadowStore` methods hold `SHADOW_LOCK`, so a rewind on
# another thread can never interleave with a recording step.
SHADOW_LOCK = threading.RLock()
_JOBS: "queue.Queue" = queue.Queue()
_JOB_STATE: dict = {"thread": None}
_JOB_START = threading.Lock()


def _job_loop() -> None:
    while True:
        fn = _JOBS.get()
        try:
            fn()
        except Exception:
            pass  # a shadow snapshot is a convenience, never an error
        finally:
            _JOBS.task_done()


def enqueue_job(fn) -> None:
    """Run `fn` on the shared shadow worker thread, strictly in submission
    order; never blocks the caller."""
    with _JOB_START:
        if _JOB_STATE["thread"] is None or not _JOB_STATE["thread"].is_alive():
            t = threading.Thread(target=_job_loop, name="shadow-jobs", daemon=True)
            _JOB_STATE["thread"] = t
            t.start()
    _JOBS.put(fn)


def drain_jobs(timeout: float = 10.0) -> bool:
    """Wait (off the UI thread only) until every queued snapshot has run;
    True when the queue emptied inside `timeout`."""
    deadline = time.monotonic() + timeout
    while _JOBS.unfinished_tasks:
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.01)
    return True


def _locked(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with SHADOW_LOCK:
            return method(self, *args, **kwargs)
    return wrapper


def _mangle(path: Path) -> str:
    """Absolute real path -> a safe, unique relative path inside the shadow
    repo. A Windows drive letter becomes its own top segment
    (`C:\\Users\\x` -> `_drive_C/Users/x`); a POSIX absolute path just
    drops its leading slash. Two different real files never collide."""
    # Backslashes are separators only on Windows (or in a Windows-style
    # drive path); on POSIX a backslash is an ordinary file-name character,
    # and turning it into "/" would store and restore a DIFFERENT path
    # (`back\slash.txt` -> `back/slash.txt`), 3.0.2.1.
    s = str(path)
    if os.name == "nt" or _DRIVE_RE.match(s.replace("\\", "/")):
        s = s.replace("\\", "/")
    m = _DRIVE_RE.match(s)
    if m:
        drive, rest = m.groups()
        return f"_drive_{drive.upper()}/{rest}"
    return s.lstrip("/")


def _unmangle(rel: str) -> Path:
    if rel.startswith("_drive_"):
        rest = rel[len("_drive_"):]
        drive, _, tail = rest.partition("/")
        return Path(f"{drive}:/{tail}")
    return Path("/" + rel)


class ShadowStore:
    """One session's shadow repo + step index. `session_dir` is the
    directory a step's snapshot lives under -- callers pass
    `bridge_home()/"sessions"/<slug>/<session_id>` (a NEW directory,
    alongside that session's existing `<session_id>.jsonl` log file, which
    `agent/log.py`'s `SessionLog` already owns -- this module never touches
    that file)."""

    def __init__(self, session_dir: Path):
        self.session_dir = Path(session_dir)
        self.dir = self.session_dir / "shadow"
        private_mkdir(self.dir)  # finding 24: 0700, parents created here included
        self._index_path = self.session_dir / "shadow-index.jsonl"
        self.steps: "list[dict]" = self._load_index()
        self.cursor = len(self.steps) - 1  # -1: no steps yet
        self._ensure_repo()

    # ---- git plumbing ---------------------------------------------------

    def _cmd(self, *args: str) -> "list[str]":
        """Every shadow git call runs with the user's signing, hooks and
        path quoting switched off for THIS repo: a global `commit.gpgsign`
        with no usable key, a `core.hooksPath`/template hook that fails, or
        C-quoted path output must never cost a snapshot or a restore."""
        no_hooks = str(self.dir / ".git" / "halo-no-hooks")  # never created: no hooks run
        return ["git", "-C", str(self.dir), "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={no_hooks}",
                "-c", "core.quotePath=false", *args]

    def _git(self, *args: str) -> "subprocess.CompletedProcess":
        return subprocess.run(self._cmd(*args), capture_output=True, text=True,
                               encoding="utf-8", errors="replace")

    def _git_bytes(self, *args: str) -> "subprocess.CompletedProcess":
        """finding 8 (W6a): binary-safe sibling of `_git` above, for
        `git show` alone -- `_git`'s own `text=True, errors="replace"`
        mangles any blob that isn't valid UTF-8 (a binary file a Bash
        command created/modified), so `_apply` below reads the
        raw bytes through this instead and writes them back verbatim."""
        return subprocess.run(self._cmd(*args), capture_output=True)

    def _ensure_repo(self) -> None:
        if (self.dir / ".git").exists():
            return
        self._git("init", "-q")
        self._git("config", "user.email", "shadow@halo.local")
        self._git("config", "user.name", "halo shadow")
        # finding 8 (W6a): this repo must round-trip every byte exactly,
        # text or binary alike -- a user/system `core.autocrlf=true`
        # (common on a real Windows box, picked up from global/system git
        # config since a fresh `git init` inherits it) silently normalizes
        # CRLF->LF on `add`/`commit`, discarding a file's own native line
        # endings regardless of how Python wrote the shadow working-tree
        # copy. `-text` in `.gitattributes` additionally stops git from
        # treating ANY path here as text at all (the belt to this
        # suspenders): no line-ending conversion, no "LF will be replaced
        # by CRLF" warnings, ever, for this one repo.
        self._git("config", "core.autocrlf", "false")
        self._git("config", "core.safecrlf", "false")
        try:
            (self.dir / ".gitattributes").write_text("* -text\n", encoding="utf-8", newline="\n")
        except OSError:
            pass
        if sys.platform == "win32":
            # The shadow repo sits under <state>/sessions/<cwd slug>/<id>/shadow,
            # deep enough that git objects can exceed Windows' 260-char path
            # limit on a long home or cwd; git supports long paths when told to.
            self._git("config", "core.longpaths", "true")

    # ---- index persistence -----------------------------------------------

    def _load_index(self) -> "list[dict]":
        if not self._index_path.exists():
            return []
        out = []
        try:
            # cut at "\n" only: a label or path holding U+2028/U+0085/VT/FF stays one record
            for line in split_lines(self._index_path.read_text(encoding="utf-8", errors="replace")):
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
        except OSError:
            pass
        return out

    def _append_index(self, step: dict) -> None:
        try:
            with open(self._index_path, "a", encoding="utf-8", opener=private_opener) as f:
                f.write(json.dumps(step, ensure_ascii=False) + "\n")
        except OSError:
            pass

    # ---- recording ---------------------------------------------------

    def _head(self) -> str:
        return self._git("rev-parse", "--verify", "-q", "HEAD").stdout.strip()

    def _commit_before(self, before: dict, label: str) -> "Optional[str]":
        """3.6.0.37 P1: write each file's content from BEFORE this step into the shadow worktree where it differs
        from what the shadow holds for that path (its first edit, or a change made outside Halo since), and commit
        that first. A file that was not there is taken out of that commit; one over the cap is named in its message
        when the shadow never held it. Returns the commit's hash, or None when nothing differed."""
        changed: "list[str]" = []
        not_kept: "list[str]" = []
        for real_path, data in before.items():
            rel = _mangle(Path(real_path))
            dest = self.dir / rel
            try:
                if data is NOT_KEPT:
                    if not dest.is_file():
                        not_kept.append(real_path)
                    continue
                if data is None:
                    if dest.is_file():
                        dest.unlink()
                        changed.append(rel)
                    continue
                if dest.is_file() and dest.read_bytes() == data:
                    continue
                private_mkdir(dest.parent)
                dest.write_bytes(data)
            except OSError:
                continue
            changed.append(rel)
        if not changed and not not_kept:
            return None
        start = self._head()
        if changed:
            self._git("add", "-A", "-f", "--", *changed)
        message = f"before {label or 'snapshot'}" + "".join(
            f"\n\n{_NOT_KEPT_PREFIX}{json.dumps(p, ensure_ascii=False)}" for p in sorted(not_kept))
        committed = self._git("commit", "-q", "--no-verify", "--no-gpg-sign", "--allow-empty", "-m", message)
        head = self._head()
        if committed.returncode != 0 or not _HASH_RE.match(head) or head == start:
            return None
        return head

    @_locked
    def record_step(self, files: "dict[str, str]", *, label: str, trigger: str = "tool",
                     created: "Optional[list]" = None, turn: "Optional[int]" = None,
                     before: "Optional[dict]" = None, ts: "Optional[float]" = None) -> dict:
        """`files`: `{absolute_path_str: resulting_content}` -- the content
        of every file this step touched, AFTER the change. Writes each into
        the shadow repo, commits, and appends one step to the index.
        `{}`/no real change -> returns `{}` and records nothing (a no-op
        step is never worth a rewind target).

        `turn` (2.0.6 round 6): the TURN this step belongs to (from the
        tool_result event itself), so `turn_checkpoints`/`rewind_to_turn_
        start` can offer one-key rollback of a whole turn's edits -- the
        v2.0.4 review's "snapshot the changed files at each turn boundary
        so one key rolls back a turn's edits after a bad agent run".
        None on pre-round-6 steps (and any caller without a turn at hand):
        those simply do not group into checkpoints.

        `created` (U5 scope B / W4a: "steps record files CREATED so undo
        deletes them"): the subset of `files` that did NOT exist on disk
        before this step ran (the caller knows this -- Write creates a file
        that didn't exist, Edit/NotebookEdit-on-an-existing-notebook never
        do). Recorded on the step so `rewind_to` can delete them when the
        cursor moves back past this step -- restoring an EARLIER commit's
        tree, which never had these paths, must also remove them from the
        REAL working tree, not just leave the content of files it DOES
        track stale.

        `before` (3.6.0.37 P1): `{path: bytes | None | NOT_KEPT}`, each
        file's content from BEFORE this step (`None`: it was not there, so
        it counts as created). Where it differs from what the shadow holds,
        it is committed first and the step names that commit as `before`,
        so a rewind to before this step can put the first edit back."""
        if not files:
            return {}
        before = {p: b for p, b in (before or {}).items() if p in files}
        before_hash = self._commit_before(before, label) if before else None
        mangled: "list[str]" = []
        for real_path, content in files.items():
            rel = _mangle(Path(real_path))
            dest = self.dir / rel
            private_mkdir(dest.parent)
            try:
                # finding 8 (W6a): ALWAYS written as bytes now, `str`
                # content included -- `write_text` on Windows translates
                # every bare "\n" to "\r\n" on the way out, same as
                # `read_text` translates "\r\n" back to "\n" on the way
                # in. A caller that captured raw bytes untranslated (this
                # module's own `_apply`/`record_step` callers in
                # tui/dispatch.py read real files with `read_bytes()`, not
                # `read_text()`, precisely so a binary file round-trips
                # byte-exact) hands a STRING here that may already
                # contain a literal "\r\n" -- `write_text` would then add
                # a SECOND "\r" in front of it ("\r\n" -> "\r\r\n"),
                # corrupting an ordinary CRLF text file's own line
                # endings. Encoding back to bytes here keeps the WHOLE
                # pipeline (capture -> store -> restore) byte-exact, with
                # no text-mode translation anywhere in it.
                data = content if isinstance(content, bytes) else content.encode("utf-8", errors="replace")
                dest.write_bytes(data)
            except OSError:
                continue
            mangled.append(rel)
        if not mangled:
            return {}
        # vibes/review.md finding 23: `-f` forces past `.gitignore` and
        # exclude files -- the shadow repo exists to snapshot EVERYTHING
        # for `/rewind`, but a recorded .gitignore made later snapshots
        # silently skip matching files, so /rewind could not restore them.
        prior = self._head()
        self._git("add", "-A", "-f", "--", *mangled)
        committed = self._git("commit", "-q", "--no-verify", "--no-gpg-sign", "--allow-empty",
                              "-m", label or "snapshot")
        head = self._git("rev-parse", "--verify", "-q", "HEAD")
        commit_hash = head.stdout.strip()
        # a failed commit records NO step: a stale HEAD (or the literal
        # "HEAD" on an empty repo) as the step hash would make /undo,
        # /redo and /rewind restore the wrong content
        if committed.returncode != 0 or head.returncode != 0 or not _HASH_RE.match(commit_hash) \
                or commit_hash == prior:
            return {}
        created_set = (set(created or ()) & set(files)) | {p for p, b in before.items() if b is None}
        step = {
            # 3.6.0.37 P12b: `ts` is when the tool call ended (its event's time), never when the shadow worker got to
            # it: a slow first commit stamped turn 1's step after turn 2's prompt, so a rewind to turn 2 undid it too
            "id": commit_hash[:12], "hash": commit_hash, "ts": ts if isinstance(ts, (int, float)) else time.time(),
            "label": label or "snapshot", "trigger": trigger, "files": sorted(files),
            "created": sorted(created_set),
        }
        if turn is not None:
            step["turn"] = int(turn)
        if before_hash:
            step["before"] = before_hash
        self.steps.append(step)
        self.cursor = len(self.steps) - 1
        self._append_index(step)
        return step

    # ---- restoring -----------------------------------------------------

    # ---- 2.0.6 round 6: turn checkpoints ----------------------------------

    def turn_checkpoints(self) -> "list[dict]":
        """One entry per TURN that has at least one shadow step -- the
        v2.0.4 review's "one key rolls back a turn's edits after a bad
        agent run". `{turn, steps, files, created, first_label, rewind_to}`:
        `rewind_to` is the id of the LAST step of the PREVIOUS turn (the
        state the tree should return to), or None when this is the first
        turn with steps -- rewinding then means "back to the session's
        start" (every created file deleted, nothing restored). Steps
        without turn info (pre-round-6 logs) never group; an empty list
        means no checkpoints exist for this session."""
        out: "list[dict]" = []
        last_step_of_prev_turn: "Optional[dict]" = None
        i = 0
        steps = self.steps
        while i < len(steps):
            turn = steps[i].get("turn")
            if turn is None:
                i += 1
                continue
            j = i
            files: "set[str]" = set()
            created: "set[str]" = set()
            while j < len(steps) and steps[j].get("turn") == turn:
                files.update(steps[j].get("files") or [])
                created.update(steps[j].get("created") or [])
                j += 1
            out.append({
                "turn": turn, "steps": j - i, "files": sorted(files), "created": sorted(created),
                "first_label": steps[i].get("label") or "snapshot",
                "rewind_to": (last_step_of_prev_turn or {}).get("id"),
                "first": steps[i].get("id"),
            })
            last_step_of_prev_turn = steps[j - 1]
            i = j
        return out

    @_locked
    def rewind_to_turn_start(self, turn: int) -> "Optional[dict]":
        """Restore the working tree to the START of `turn` -- the state
        just before its first step ran. That is the LAST step of the
        previous turn when one exists (`rewind_to` does the real work,
        including deleting later-created files), or the session's own
        start otherwise: every file any step CREATED is deleted and
        nothing is restored (the tree predates every snapshot). Returns
        the same `{"step", "files", "deleted"}` shape `rewind_to` does
        (a synthesized pseudo-step for the session-start case), or None
        when the turn has no checkpoints."""
        first = self._turn_first_index(turn)
        if first is None:
            return None
        restored, deleted = self._apply(first - 1)
        if first > 0:
            return {"step": self.steps[first - 1], "files": restored, "deleted": deleted}
        # 3.6.0.37 P1: the session's own start -- every file back to what it held before its first edit (when
        # kept), everything a step CREATED goes away
        return {"step": {"id": "session-start", "label": f"start of turn {turn}", "files": [],
                         "created": [], "deleted": []},
                "files": restored, "deleted": deleted}

    def _index_since(self, ts) -> "Optional[int]":
        return next((i for i, s in enumerate(self.steps) if (s.get("ts") or 0) >= ts), None)

    def since(self, ts) -> dict:
        """3.6.0.37 P12a: what `rewind_since(ts)` would undo -- `{files, created, not_kept}` of every step recorded
        at or after `ts` (a prompt's time); nothing written."""
        i = self._index_since(ts)
        if i is None:
            return {"files": [], "created": [], "not_kept": []}
        return self._summary(i - 1)

    @_locked
    def rewind_since(self, ts) -> dict:
        """3.6.0.37 P12a: the files half of `/rewind turn N` for a turn of this run: the tree as it was before the
        first step recorded at or after its prompt's time `ts`, so that turn's steps and every later one are undone
        (by time: the shadow's turn numbers start again after a resume). Nothing recorded since: nothing to do."""
        i = self._index_since(ts)
        if i is None:
            return {"step": None, "files": [], "deleted": []}
        restored, deleted = self._apply(i - 1)
        return {"step": self.steps[i - 1] if i > 0 else self._start_step(), "files": restored, "deleted": deleted}

    def _turn_first_index(self, turn: int) -> "Optional[int]":
        cps = {c["turn"]: c for c in self.turn_checkpoints()}  # the LAST run of steps with that number
        cp = cps.get(turn)
        if cp is None:
            return None
        return next((i for i, s in enumerate(self.steps) if s.get("id") == cp["first"]), None)

    def _target_of(self, step_id: str) -> "Optional[int]":
        """The index a rewind to `step_id` leaves the cursor at: the step's own index (the tree after it), -1 for
        `session-start`, the step before turn N's first one for `turn-<N>-start`; None when there is no such point."""
        if step_id == "session-start":
            return -1 if self.steps else None
        if step_id.startswith("turn-") and step_id.endswith("-start") and step_id[5:-6].isdigit():
            first = self._turn_first_index(int(step_id[5:-6]))
            return None if first is None else first - 1
        step = self._find(step_id)
        return None if step is None else self.steps.index(step)

    def _held(self, specs: "set[tuple[str, str]]") -> "set[tuple[str, str]]":
        """Which `(commit, mangled path)` pairs the shadow holds a file for: one `git cat-file --batch-check`."""
        specs = sorted(s for s in specs if "\n" not in s[1])
        if not specs:
            return set()
        got = subprocess.run(self._cmd("cat-file", "--batch-check"), capture_output=True,
                             input="".join(f"{c}:{rel}\n" for c, rel in specs).encode("utf-8"))
        lines = (got.stdout or b"").decode("utf-8", errors="replace").split("\n")
        return {spec for spec, line in zip(specs, lines) if len(line.split(" ")) == 3 and line.split(" ")[1] == "blob"}

    def _plan(self, target: int) -> "tuple[dict, list, list]":
        """3.6.0.37 (judge F-1): what moving the cursor to `target` writes, and NOTHING else. Back: the paths of the
        steps it undoes (after `target`, up to the cursor), each to what it held before the FIRST of them that touched
        it (a file that step created is deleted). Forward (redo): the paths of the steps it re-applies, as `target`
        left them. A path no such step touched is never written, even when the shadow holds an older copy of it.
        Returns ({path: commit to write it from}, [paths to delete], [paths not kept: over the cap])."""
        lo, hi = sorted((target, self.cursor))
        firsts: "dict[str, tuple[str, int]]" = {}
        for k in range(lo + 1, hi + 1):
            for p in self.steps[k].get("files") or []:
                firsts.setdefault(str(Path(p)), (p, k))
        if target > self.cursor:
            return {p: self.steps[target]["hash"] for p, _k in firsts.values()}, [], []

        def source(k: int) -> "Optional[str]":
            # a step of 3.6.0.36 (no before) or one whose before was what the shadow held: the step before it
            return self.steps[k].get("before") or (self.steps[k - 1]["hash"] if k > 0 else None)

        held = self._held({(source(k), _mangle(Path(p))) for p, k in firsts.values() if source(k)})
        writes: "dict[str, str]" = {}
        deletes: "list[str]" = []
        left: "dict[str, list]" = {}
        for p, k in firsts.values():
            src = source(k)
            if src and (src, _mangle(Path(p))) in held:
                writes[p] = src
            elif p in (self.steps[k].get("created") or []):
                if Path(p).is_file():
                    deletes.append(p)
            elif self.steps[k].get("before"):
                left.setdefault(self.steps[k]["before"], []).append(p)
        return writes, deletes, self._over_cap(left)

    def _over_cap(self, left: "dict[str, list]") -> "list[str]":
        """Of the paths a rewind leaves as they are, those its before commit names as over the cap (one git call)."""
        if not left:
            return []
        shown = self._git("show", "-s", "--format=%H%x00%B%x01", *left)
        out: "list[str]" = []
        for record in (shown.stdout or "").split("\x01"):
            commit, _, body = record.strip().partition("\x00")
            for line in body.splitlines():
                if line.startswith(_NOT_KEPT_PREFIX):
                    try:
                        path = json.loads(line[len(_NOT_KEPT_PREFIX):])
                    except ValueError:
                        continue
                    if path in left.get(commit, ()):
                        out.append(path)
        return out

    def _summary(self, target: int) -> dict:
        """What `_apply(target)` would write: `{files: every path written or deleted, created: the deleted ones,
        not_kept: [...]}`; nothing written."""
        writes, deletes, over = self._plan(target)
        return {"files": sorted(set(writes) | set(deletes)), "created": sorted(deletes), "not_kept": over}

    def _apply(self, target: int) -> "tuple[list, list]":
        """Move the cursor to `target` (-1: before the first step), writing and deleting exactly `_plan`'s paths.
        Reads each blob through `_git_bytes` and writes it back with `write_bytes` (finding 8, W6a: byte-exact)."""
        writes, deletes, _over = self._plan(target)
        restored: "list[str]" = []
        for real_path, commit in sorted(writes.items()):
            shown = self._git_bytes("show", f"{commit}:{_mangle(Path(real_path))}")
            if shown.returncode != 0:
                continue
            try:
                Path(real_path).parent.mkdir(parents=True, exist_ok=True)
                Path(real_path).write_bytes(shown.stdout)
                restored.append(real_path)
            except OSError:
                continue
        deleted: "list[str]" = []
        for real_path in sorted(deletes):
            try:
                Path(real_path).unlink()
                deleted.append(real_path)
            except OSError:
                continue
        self.cursor = target
        return restored, deleted

    def preview(self, step_id: str) -> dict:
        """What a rewind to `step_id` (a step, `session-start`, `turn-<N>-start`) would write: `_summary`'s shape."""
        target = self._target_of(step_id)
        return {"files": [], "created": [], "not_kept": []} if target is None else self._summary(target)

    def not_kept_for(self, step_id: str) -> "list[str]":
        """3.6.0.37 P1 (Q3): the files a rewind to `step_id` would need to put back to their content from before
        their first edit, where that content was over the cap. `step_id`: a step's id (the tree after it),
        `session-start`, or `turn-<N>-start`."""
        return self.preview(step_id)["not_kept"]

    @_locked
    def rewind_to(self, step_id: str) -> "Optional[dict]":
        """Restore the working tree to the step whose `id` (or full
        `hash`) is `step_id`. Returns `{"step": step, "files": [...],
        "deleted": [...]}`, or `None` if no step matches.

        W4a ("steps record files CREATED so undo deletes them"): every
        step AFTER the target (`steps[target_index + 1:]`) that CREATED a
        path -- one neither this nor any earlier step ever tracked before --
        has that real file deleted, since the target commit's own tree
        (just restored above) never had it either; redoing forward past
        that step naturally re-creates it again (`_apply` already
        writes back everything the LATER target's own tree lists). A path
        also written by an earlier-or-equal step is never deleted even if
        it's (wrongly) listed as `created` somewhere -- belt-and-suspenders,
        though `record_step` itself only ever marks true first-appearances.

        3.6.0.37 P1: a file first touched AFTER the target goes back to
        its content from before that first touch (its step's `before`
        commit), when kept. `session-start` is the tree before the first
        step (`undo` of the first step).

        3.6.0.37 (judge F-1): only the paths of the steps it undoes (or,
        forward, re-applies) are written or deleted (`_plan`); every other
        file is left exactly as it is on disk."""
        target = self._target_of(step_id) if step_id == "session-start" or self._find(step_id) else None
        if target is None:
            return None
        restored, deleted = self._apply(target)
        step = self._start_step() if target < 0 else self.steps[target]
        return {"step": step, "files": restored, "deleted": deleted}

    def _start_step(self) -> dict:
        """The pseudo step "before the first step" that `/undo` of the first step confirms against."""
        first = self.steps[0]
        return {"id": "session-start", "label": f"before {first.get('label') or 'snapshot'}",
                "ts": first.get("ts", 0), "files": list(first.get("files") or []), "created": []}

    def _first_can_be_undone(self) -> bool:
        """A step recorded before 3.6.0.37 has no before: its undo would put nothing back, so none is offered."""
        first = self.steps[0] if self.steps else {}
        return bool(first.get("before") or first.get("created"))

    def undo(self) -> "Optional[dict]":
        """Move the cursor one step back and restore to it. `None` when
        nothing is left to undo (3.6.0.37 P1: the first step itself can
        be undone, back to what its files held before it)."""
        target = self.preview_undo()
        return self.rewind_to(target["id"]) if target is not None else None

    def redo(self) -> "Optional[dict]":
        """Move the cursor one step forward and restore to it. `None` if
        already at (or past) the last step -- nothing left to redo."""
        target = self.preview_redo()
        return self.rewind_to(target["id"]) if target is not None else None

    def _find(self, step_id: str) -> "Optional[dict]":
        for step in self.steps:
            if step_id in (step.get("id"), step.get("hash")):
                return step
        return None

    def list_steps(self) -> "list[dict]":
        return list(self.steps)

    def preview_undo(self) -> "Optional[dict]":
        """The step `undo()` would restore to, without side effects (the
        confirmation card reads this to show what it's about to do)."""
        if self.cursor < 0 or not self.steps:
            return None
        if self.cursor == 0:
            return self._start_step() if self._first_can_be_undone() else None
        return self.steps[self.cursor - 1]

    def preview_redo(self) -> "Optional[dict]":
        if self.cursor >= len(self.steps) - 1:
            return None
        return self.steps[self.cursor + 1]


#  Porcelain v1 status codes meaning "this path has real, uncommitted
# CONTENT on disk right now" for a previously-TRACKED file -- used by
# `git_status_dirty_paths` below. Deliberately excludes a bare delete
# ("D", no resulting content to shadow-copy at all) and a rename/copy
# ("R"/"C" -- the NUL-delimited porcelain format emits the OLD path as a
# second token with no inline marker, which `git_status_dirty_paths`'s
# single-token-per-entry parse below does not attempt to disambiguate; the
# same "documented limit" the untracked-only v1 parse already carried for
# anything past its own narrow `??` filter).
_MODIFIED_TRACKED_CODES = frozenset({"M ", " M", "MM", "A ", "AM"})


def git_status_dirty_paths(cwd) -> "Optional[dict]":
    """W5 (carried from W4a): the FULL picture `git_status_untracked_paths`
    (below) only ever gave half of -- `{absolute_path_str: status_code}`
    for every `git status --porcelain=v1` entry that means "this path has
    real, uncommitted content on disk right now": untracked (`??`) AND a
    pre-existing TRACKED file with real worktree/index changes
    (`_MODIFIED_TRACKED_CODES`). `None` under the exact same conditions
    `git_status_untracked_paths` already documents (not a git repo, `git`
    itself unreachable, or the call times out).

    `tui/dispatch.py`'s own before/after Bash-shadow workers call this
    once on each side of a command and diff the two dicts BY KEY (a path
    present after but not before) -- this is what finally captures "a
    command modified an already-tracked file" (W4a's own documented scope
    cut): a path that was ALREADY dirty before the command ran is excluded
    either way (same key in both dicts), the one residual limitation this
    bounded before/after diff still carries (it cannot tell a file that was
    modified, then modified AGAIN by this command, from one left alone --
    both show the same status code on both sides)."""
    from halo_harness import git_own  # 3.6.0.46 B: the folder's git config starts no program
    try:
        argv, env = git_own.command(cwd, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                                    filters=True)
        result = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=5, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    # finding 9 (W6a): `git status --porcelain` reports every path RELATIVE
    # TO THE REPO ROOT, never relative to `cwd` -- joining straight to
    # `cwd` (the old code) was only ever right when `cwd` WAS the repo
    # root; from any subdirectory, every path doubled its own leading
    # segment (e.g. `sub/new.txt` under `cwd=<repo>/sub` became `<repo>/
    # sub/sub/new.txt`), so nothing a command created there was ever
    # actually found. `git rev-parse --show-toplevel` is the one true
    # root `--porcelain` paths are already relative to.
    try:
        root_result = subprocess.run(
            git_own.command(cwd, "rev-parse", "--show-toplevel")[0], cwd=str(cwd), capture_output=True, text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if root_result.returncode != 0:
        return None
    repo_root = Path(root_result.stdout.strip())
    out: dict = {}
    for entry in (result.stdout or "").split("\x00"):
        if len(entry) < 4:
            continue
        code, rel = entry[:2], entry[3:]
        if not rel or (code != "??" and code not in _MODIFIED_TRACKED_CODES):
            continue
        try:
            out[str((repo_root / rel).resolve())] = code
        except OSError:
            continue
    return out


def git_status_untracked_paths(cwd) -> "Optional[set]":
    """W4a: the Bash half of "Bash and NotebookEdit changes are shadow-
    copied via a git status diff before and after the command when the cwd
    is a git repo". Pure and synchronous -- the CALLER (`tui/dispatch.py`,
    via a `run_worker(..., thread=True)`) is responsible for keeping this
    off the UI thread, exactly like `_git_branch`'s own subprocess call.

    Returns the set of absolute paths `git status --porcelain=v1` reports
    as untracked ('??') right now, or `None` when `cwd` isn't a git repo,
    `git` itself isn't reachable, or the call times out -- the documented
    limit for a non-git directory (no shadow-copy for Bash there at all).

    W5: implemented via `git_status_dirty_paths` now (one subprocess call/
    parse shared with the tracked-modified case below) -- the public
    contract here (a bare set of untracked-only paths, `None` outside a
    repo) is UNCHANGED, so every existing caller/test keeps working byte-
    for-byte; `tui/dispatch.py`'s own Bash-shadow workers call
    `git_status_dirty_paths` directly now for the fuller picture."""
    dirty = git_status_dirty_paths(cwd)
    if dirty is None:
        return None
    return {p for p, code in dirty.items() if code == "??"}


def store_for_controller(controller) -> "Optional[ShadowStore]":
    """A `ShadowStore` rooted at this controller's CURRENT session's shadow
    directory (`<session_log_dir>/<session_id>/shadow/`), or `None` when
    there's no real session to key it off (a bare `FakeController` in a
    test that hasn't opted in). `controller.shadow_dir`, when present, is
    an explicit test seam that skips the `.session.log` lookup entirely --
    a scripted test can point it straight at a temp directory. Stateless on
    purpose: every call re-reads the on-disk step index, so two callers
    (the tool-result recorder in `tui/dispatch.py`, the `/rewind` family in
    `tui/slash.py`) never need to share one cached instance to see each
    other's writes."""
    where = store_dir_for_controller(controller)
    return ShadowStore(where) if where is not None else None


def store_dir_for_controller(controller) -> "Optional[Path]":
    """The directory `store_for_controller` would root a store at, without
    building the store (no git work), so a caller on the TUI thread can ask
    "is there a store at all?" cheaply."""
    explicit = getattr(controller, "shadow_dir", None)
    if explicit is not None:
        return Path(explicit)
    log = getattr(getattr(controller, "session", None), "log", None)
    if log is None:
        return None
    return Path(log.dir) / log.session_id
