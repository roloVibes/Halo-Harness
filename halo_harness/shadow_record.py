"""halo_harness.shadow_record -- turns one finished tool call into a `/rewind` step (`shadow.ShadowStore`).

3.6.0.37 P1: split out of `tui/dispatch.py` so the recorder is callable without the terminal's widgets: every
function here takes a controller (and a cwd), never the app. The terminal's dispatch calls it on each `tool_result`;
a Studio-started session's drain can call the same functions (P12b).

Write/Edit/NotebookEdit: the session's loop reads the file's bytes just BEFORE the call (`capture_before`) and hands
them over on the event's in-process `shadow` field (never in its data: nothing a frame, a log line or stream-json
carries); the recorder reads the AFTER content when the result arrives. Bash: a git-status diff before and after the
command; a tracked file that was clean before gets its before from git itself (`shadow.git_head_before`).
"""

from __future__ import annotations

from pathlib import Path

SHADOW_TOOLS = frozenset({"Write", "Edit", "NotebookEdit"})
SHADOW_PATH_FIELD = {"Write": "file_path", "Edit": "file_path", "NotebookEdit": "notebook_path"}


def capture_before(name: str, input_data) -> "dict | None":
    """`{"before": {path: bytes | None | NOT_KEPT}}` for a Write/Edit/NotebookEdit about to run (the event's
    `shadow` field), or None for any other call or a path that cannot be read."""
    field = SHADOW_PATH_FIELD.get(name)
    path = input_data.get(field) if field and isinstance(input_data, dict) else None
    if not isinstance(path, str) or not path:
        return None
    from halo_harness.shadow import read_before
    try:
        return {"before": {path: read_before(path)}}
    except OSError:
        return None


def read_for_shadow(path: "Path"):
    """finding 8 (W6a): a binary file (an image, an archive, build output)
    a Bash command created or modified must round-trip byte-exact through
    `/rewind`/`/undo`/`/redo` -- reading it as text with `errors="replace"`
    (the old, unconditional behavior) mangled it the moment it was first
    captured, before `ShadowStore` even got a chance to store it right.
    Read as text only when the raw bytes actually ARE valid UTF-8 with no
    NUL byte; otherwise the raw `bytes` are kept, for `ShadowStore.
    record_step`/`_restore_commit` to write back with `write_bytes`. `None`
    (skip this file) only when it can't be read as a file at all."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" not in raw:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            pass
    return raw


def record_tool_step(controller, name: str, input_data, ok: bool, shadow=None, turn=None) -> None:
    """U5 scope B / W4a: a successful Write/Edit/NotebookEdit records the file's RESULTING content as one step,
    with its content from before the call (`shadow["before"]`, 3.6.0.37 P1: a file that was not there counts as
    created, so undo past this step deletes it). Best-effort: no store, an unreadable file ... skip silently."""
    if not ok or name not in SHADOW_TOOLS or not isinstance(input_data, dict):
        return
    file_path = input_data.get(SHADOW_PATH_FIELD.get(name, "file_path"))
    if not isinstance(file_path, str) or not file_path:
        return
    try:
        from halo_harness.shadow import enqueue_job, store_dir_for_controller, store_for_controller

        if store_dir_for_controller(controller) is None:
            return
        # The file is read NOW (its content right after this edit); the git
        # work runs on the shared shadow worker (finding 69), never here.
        content = read_for_shadow(Path(file_path))
        if content is None:
            return
        before = {k: v for k, v in ((shadow or {}).get("before") or {}).items() if k == file_path}

        def _record() -> None:
            store = store_for_controller(controller)
            if store is not None:
                store.record_step({file_path: content}, label=f"{name}({Path(file_path).name})",
                                  trigger="tool", turn=turn, before=before)

        enqueue_job(_record)
    except Exception:
        pass


def record_bash_step(controller, cwd, before: dict, turn=None) -> None:
    """W5 (carried from W4a): `before`/`after` are `git_status_dirty_paths`'s own `{path: status_code}` dicts
    (untracked AND tracked-modified) -- a path present in `after` but not `before` is something THIS command made
    dirty. An untracked one did not exist (created: undo deletes it); a tracked one was clean before, so its
    content before is its commit's (3.6.0.37 P1, Q4). Runs on the shadow worker."""
    from halo_harness.shadow import git_head_before, git_status_dirty_paths, store_for_controller
    after = git_status_dirty_paths(cwd)
    if after is None:
        return
    new_paths = sorted(p for p in after if p not in before)
    if not new_paths:
        return
    try:
        store = store_for_controller(controller)
        if store is None:
            return
        files = {}
        created = []
        kept_before = {}
        for p in new_paths:
            content = read_for_shadow(Path(p))
            if content is None:
                continue
            files[p] = content
            if after.get(p) == "??":
                created.append(p)
                continue
            old = git_head_before(p)
            if old is not None:
                kept_before[p] = old
        if files:
            label = "Bash(new file(s))" if len(created) == len(files) else "Bash(file changes)"
            store.record_step(files, label=label, trigger="tool", created=created, turn=turn, before=kept_before)
    except Exception:
        pass
