"""halo_harness.agent.rewind_door -- Studio's door to `/rewind` (3.6.0.37 P12b): the control socket's `rewind`.

    {"cmd": "rewind", "prompt_seq": <a prompt's log seq> | "step_id": <a /rewind step>,
     "what": "both" | "files" | "conversation", "preview": true | false}

`preview` writes nothing: it answers what a rewind to that prompt would change (`preview`'s shape below), so Studio's
dialog can say it before anything moves. Without it the rewind runs through the Controller on the session's worker,
between turns, with every refusal of the terminal's `/rewind turn N` (agent/conversation_rewind.py), and the answer
waits for the worker's line: `{state: done | refused | queued, line}`. A terminal session shows the same line and
redraws, as after its own rewind. A `step_id` (a step of the terminal's picker) goes back in files only.

The prompt is named by its log seq (the `user_message` frame and the transcript entry carry it), so a turn from before
a resume can be rewound here too (its cut is the prompt itself). Nothing here is stored but what the rewind writes.
"""

from __future__ import annotations

import threading
from typing import Optional

from halo_harness.agent import conversation_rewind as cr

WHATS = ("both", "files", "conversation")
WAIT_S = 15.0  # the worker's files half waits up to 5 s for queued snapshots; the rest is quick
LINE_QUEUED = "The rewind is queued: it runs when the session is free, and says its line there."
LINE_STEP_FILES = "A step goes back in files only."
LINE_NO_STEP = "That step is not among this session's recorded steps: nothing was put back."
WHY_NO_STORE = "This session keeps no record of file changes for /rewind."
WHY_NO_FILES = "Halo changed no file since this prompt."


def studio_words(line: str) -> str:
    """A refusal in Studio's words (no Esc, no /rewind there)."""
    return cr.IN_STUDIO.get(line, line)


def _refusal(controller) -> str:
    return studio_words(cr.live_refusal(controller.session, held=controller.rewind_held()))


class _NoSteps:
    """The file history of a session that never recorded a step (it has no shadow folder): read as empty, so a
    preview answers as for an empty store without making one (building a `ShadowStore` makes the folder and its git)."""
    steps: list = []

    def since(self, ts) -> dict:
        return {"files": [], "created": [], "not_kept": []}

    def preview(self, step_id: str) -> dict:
        return {"files": [], "created": [], "not_kept": []}


def _store(controller):
    from halo_harness.shadow import drain_jobs, store_dir_for_controller, store_for_controller
    drain_jobs(5.0)  # finding 69: what was queued lands before it is read
    try:
        where = store_dir_for_controller(controller)
        if where is not None and not (where / "shadow").is_dir():
            return _NoSteps()  # preview writes nothing, under the session's state folder too
        kept = getattr(controller, "_shadow_store", None)  # judge F-1: the cursor the rewind itself will use
        return kept() if callable(kept) else store_for_controller(controller)
    except Exception:  # a log with no folder (no store): the files half is "not available"
        return None


def _files(store, since: Optional[dict]) -> dict:
    if store is None:
        return {"ok": False, "why": WHY_NO_STORE, "restore": [], "delete": [], "not_kept": []}
    since = since or {"files": [], "created": [], "not_kept": []}
    created = set(since.get("created") or [])
    out = {"ok": bool(since.get("files")), "why": "" if since.get("files") else WHY_NO_FILES,
           "restore": [p for p in since.get("files") or [] if p not in created], "delete": sorted(created),
           "not_kept": list(since.get("not_kept") or [])}
    return out


def _step_since(store, step_id: str) -> Optional[dict]:
    """judge F-1: exactly the files a rewind to that step writes or deletes (`ShadowStore.preview`)."""
    steps = list(getattr(store, "steps", None) or [])
    if not any(s.get("id") == step_id for s in steps):
        return None
    return store.preview(step_id)


def preview(controller, prompt_seq=None, step_id: str = "") -> dict:
    """`{refused, prompt, step, turn, line, files: {ok, why, restore, delete, not_kept}, conversation: {ok, why}}`:
    `refused` is the one line saying why nothing can be rewound now ("" when it can)."""
    refused = _refusal(controller)
    store = _store(controller)
    if step_id:
        since = _step_since(store, step_id) if store is not None else None
        return {"refused": refused or ("" if since is not None else LINE_NO_STEP), "prompt": None,
                "step": step_id, "turn": None, "line": "", "files": _files(store, since),
                "conversation": {"ok": False, "why": LINE_STEP_FILES}}
    ent = cr.entry_for_prompt(controller.session, prompt_seq)
    if ent is None:
        return {"refused": refused or cr.LINE_NO_PROMPT, "prompt": prompt_seq, "step": "", "turn": None, "line": "",
                "files": _files(None, None), "conversation": {"ok": False, "why": cr.LINE_NO_PROMPT}}
    since = store.since(ent["ts"]) if store is not None else None
    return {"refused": refused, "prompt": ent["prompt"], "step": "", "turn": ent.get("turn"), "line": ent["line"],
            "files": _files(store, since), "conversation": {"ok": True, "why": ""}}


def run(controller, prompt_seq=None, step_id: str = "", what: str = "both") -> dict:
    """The rewind itself; `{state, line}`."""
    if what not in WHATS:
        raise ValueError(f"what is one of {', '.join(WHATS)}, got {what!r}")
    if step_id:
        return _run_step(controller, step_id, what)
    heard: dict = {}
    over = threading.Event()

    def said(line: str, done: bool) -> None:
        heard.update(line=line, done=done)
        over.set()

    line = controller.rewind_conversation(files=what != "conversation", prompt_seq=prompt_seq,
                                          conversation=what != "files", said=said)
    if line:
        return {"state": "refused", "line": studio_words(line)}
    if not over.wait(WAIT_S):
        return {"state": "queued", "line": LINE_QUEUED}
    return {"state": "done" if heard.get("done") else "refused", "line": studio_words(heard.get("line") or "")}


def _run_step(controller, step_id: str, what: str) -> dict:
    if what != "files":
        return {"state": "refused", "line": LINE_STEP_FILES}
    refused = _refusal(controller)
    if refused:
        return {"state": "refused", "line": refused}
    from halo_harness import events
    from halo_harness.shadow import drain_jobs
    drain_jobs(5.0)
    result = controller.rewind_apply(step_id)
    if result is None:
        return {"state": "refused", "line": LINE_NO_STEP}
    line = (f"↩ Back to step {step_id} -- restored {len(result.get('files') or [])} file(s), "
            f"deleted {len(result.get('deleted') or [])}.")
    controller.events.put(events.system_note(line))
    return {"state": "done", "line": line}
