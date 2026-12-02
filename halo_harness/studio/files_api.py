"""halo_harness.studio.files_api -- a full path clicked in Session's Feed opens the file manager at its folder (3.6.0.36,
the owner: "when halo gives a full path of a deliverable or file, can it launch the file explorer when clicked and go to
the folder that hosts that file?").

    POST files/reveal {path}   -> 200 {ok: true} | 200 {ok: false, why}   (422: a body that is not exactly {path: text})

It starts a program on this machine, so it sits behind the same two checks as every route that does: the loopback rule
(server.py `_local_only`) and the owner proof (`owner_only`). It asks halo_harness.reveal.reveal and nothing else:
reveal decides what is shown (a full path of something that exists here; never a network path) and how. The window
opens on the machine that runs Studio. The path is never logged.
"""
from __future__ import annotations

from halo_harness.studio.owner_proof import owner_only

BODY = "the body is {\"path\": \"<a full path>\"} and nothing else"


def post_reveal(req):
    body = req.body if isinstance(req.body, dict) else {}
    path = body.get("path")
    if set(body) != {"path"} or not isinstance(path, str):
        return 422, {"error": BODY, "problems": ["path"]}
    from halo_harness import reveal
    why = reveal.reveal(path)
    return 200, ({"ok": True} if not why else {"ok": False, "why": why})


ROUTES = [("POST", r"^files/reveal$", owner_only(post_reveal))]
