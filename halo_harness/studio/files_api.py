"""halo_harness.studio.files_api -- a path clicked in Session's Feed or Prompt panel opens the file manager at its
folder (3.6.0.36, the owner: "when halo gives a full path of a deliverable or file, can it launch the file explorer
when clicked and go to the folder that hosts that file?"; 3.6.0.39: "I want to click on files in the chat of halo
harness and then it open a browser to where that file is. So tired of copying locations").

    POST files/reveal {path}                          -> 200 {ok: true} | 200 {ok: false, why}
    POST files/reveal {path, session}                 -> the same, `path` looked for in that session's folder
    POST files/reveal {path, session, look: true}     -> 200 {here: true} | 200 {here: false}   (starts nothing)
    any other body (another key, a `path` or `session` that is no text, `look` that is not true, `look` without a
    session)                                          -> 422 {error, problems}

`{path}` is a full path, as in 3.6.0.36 (reveal.reveal(path), nothing more). With `session` the path may be short (a
path from the session's folder, or a file name): the folder is the session's STARTING folder, found here from the
session id by one plain read of this machine's registry (registry.row: no lock, no probe); the page never sends a
folder. A session that is not in the registry, or one marked private, has none: the click says NOT_RUNNING, the look
says no. `look` asks only whether it is there (reveal.target_in), for the page's control on a rest of the pointer.

It starts a program on this machine, so it sits behind the same checks as every route that does: the loopback rule
(server.py `_local_only`), the launch token and the owner proof (`owner_only`). reveal decides what is shown (something
that exists here; never a network path) and how. The window opens on the machine that runs Studio. The path is never
logged and rides only in the body; a look that fails on the disk answers no (its error, which may name the path, is
never sent).
"""
from __future__ import annotations

from typing import Optional

from halo_harness.studio.owner_proof import owner_only

BODY = ("the body is {\"path\": \"<a path>\"}, optionally with \"session\": \"<the session id>\" and then"
        " \"look\": true, and nothing else")
NOT_RUNNING = "that session is not running on this machine"
FAILED = "the folder could not be opened"
FORMS = ({"path"}, {"path", "session"}, {"path", "session", "look"})


def _problems(body) -> list:
    if not isinstance(body, dict):
        return ["path"]
    keys = set(body)
    bad = sorted(str(k) for k in keys - {"path", "session", "look"})
    if not isinstance(body.get("path"), str):
        bad.append("path")
    if "session" in keys and not isinstance(body.get("session"), str):
        bad.append("session")
    if "look" in keys and (body.get("look") is not True or "session" not in keys):
        bad.append("look")
    return bad if bad or keys in FORMS else ["path"]


def _folder(session_id: str) -> Optional[str]:
    """The session's starting folder from this machine's registry, or None (no row, a private row, no text cwd)."""
    from halo_harness.remote import registry
    r = registry.row(session_id)
    if not isinstance(r, dict) or r.get("private"):
        return None
    cwd = r.get("cwd")
    return cwd if isinstance(cwd, str) and cwd else None


def post_reveal(req):
    body = req.body
    bad = _problems(body)
    if bad:
        return 422, {"error": BODY, "problems": bad}
    from halo_harness import reveal
    path = body["path"]
    if "session" not in body:
        why = reveal.reveal(path)
        return 200, ({"ok": True} if not why else {"ok": False, "why": why})
    folder = _folder(body["session"])
    if body.get("look") is True:
        try:
            here = folder is not None and reveal.target_in(path, folder) is not None
        except (OSError, ValueError):
            here = False
        return 200, {"here": here}
    if folder is None:
        return 200, {"ok": False, "why": NOT_RUNNING}
    try:
        why = reveal.reveal(path, base=folder)
    except (OSError, ValueError):
        why = FAILED
    return 200, ({"ok": True} if not why else {"ok": False, "why": why})


ROUTES = [("POST", r"^files/reveal$", owner_only(post_reveal))]
