"""halo_harness.remote.protocol -- the control socket's wire commands.

One JSON object per line. Request `{"id", "cmd", ...fields}`; response
`{"id", "ok": true, "result": {...}}` or `{"id", "ok": false, "error": str}`.
Event frames (after `subscribe`) carry `"event"` instead of `"id"`:
`{"event": kind, "data": {...}, "turn", "agent_id", "ts"}` where `kind` is
an `events.EVENT_KINDS` name or `text_chunk` (coalesced `text_delta`s).

`CMDS` is the exact command set. Each maps onto one `SessionHandle` method
(remote/handle.py); nothing here touches a Controller or Session directly.
The agent-level commands (`agents`, `agent_tail`, `agent_steer`,
`agent_stop`, `pause`, `resume`, `shutdown`, `agent_follow`; Halo 3.0.5.0
Fleet) live in remote/agent_control.py; old clients see the same wire.
"""

from __future__ import annotations

from typing import Any

from halo_harness.remote.agent_control import AGENT_CMDS
from halo_harness.remote.base import HandleError

CMDS = ("status", "submit", "steer", "interrupt", "answer", "model", "effort", "mode", "slash", "tail",
        "subscribe", "unsubscribe", "ping", "note", "receipts",  # receipts: 3.3.11.0 R1
        "rewind") + AGENT_CMDS  # rewind: 3.6.0.37 P12b (agent/rewind_door.py)
ANSWER_KINDS = ("permission", "question", "plan", "approval")
TAIL_DEFAULT = 20
TAIL_MAX = 200


def _str(req: dict, key: str, *alts: str) -> str:
    for k in (key, *alts):
        v = req.get(k)
        if isinstance(v, str):
            return v
    return ""


def _via(req: dict) -> str:
    """The request's `origin.via` ("" when it names none: the phone, a script)."""
    origin = req.get("origin")
    return str(origin.get("via") or "")[:32] if isinstance(origin, dict) else ""


def _answer(handle, req: dict) -> dict:
    kind = req.get("kind")
    if kind not in ANSWER_KINDS:
        raise HandleError(f"answer kind must be one of {', '.join(ANSWER_KINDS)}")
    # the card id is `request_id`; the brief's bare `id` of an answer is taken
    # as the card id too when no `request_id` is given (the correlation id
    # of the reply is then the same string).
    rid = _str(req, "request_id", "target", "id")
    via = _via(req)  # 3.6.0.2 P5: the terminal's line says where the answer came from
    if kind == "permission":
        ok = handle.answer_permission(rid, _str(req, "action", "decision"), scope=_str(req, "scope") or "once",
                                       message=_str(req, "message"), rule=_str(req, "rule") or None, via=via)
    elif kind == "question":
        ok = handle.answer_question(rid, req.get("answer"), via=via)
    elif kind == "plan":
        ok = handle.answer_plan(bool(req.get("approved")), feedback=_str(req, "feedback"),
                                 mode_after=_str(req, "mode_after") or None, via=via)
    else:
        ok = handle.answer_approval(rid, _str(req, "action"), instruction=_str(req, "instruction"), via=via)
    if not ok:
        raise HandleError(f"no pending {kind} request" + (f" {rid!r}" if rid else ""))
    return {"resolved": True}


def _note(handle, req: dict, conn) -> dict:
    """`{"cmd": "note", "name": "remote.attached", "peer": "<id prefix>",
    "attached": true|false}` -- the Signal bridge telling the session a
    phone attached or detached. A connection that closes takes its peers
    with it, so a crashed bridge never leaves the chip lit."""
    name = _str(req, "name")
    if name == "fleet.message":
        return _message(handle, req)
    if name != "remote.attached":
        raise HandleError(f"unknown note {name!r} (expected remote.attached or fleet.message)")
    peer = _str(req, "peer").strip()[:16]
    if not peer:
        raise HandleError("note remote.attached needs a peer")
    attached = bool(req.get("attached"))
    noted = getattr(conn, "noted", None)
    if noted is not None:
        (noted.add if attached else noted.discard)(peer)
    return {"attached": handle.set_remote_peer(peer, attached)}


def _message(handle, req: dict) -> dict:
    """`{"cmd": "note", "name": "fleet.message", "text", "via"?}` (3.0.5.0 R4, Fleet's People panel): a line
    the session's owner reads in the transcript and the TUI; the model never sees it. 3.6.0.2 P3: the line names
    the request's via ("Studio" when it names none), never a user or host: a `by` is not read."""
    text = " ".join(_str(req, "text").split())[:500]
    if not text:
        raise HandleError("a fleet.message note needs text")
    from halo_harness.remote.agent_control import _announce, _caller
    via = _caller(req)
    line = f"message from {via}: {text}"
    log = getattr(handle.session, "log", None)
    if log is not None:
        try:
            log.append_meta(control_note=line)
        except Exception:
            pass
    _announce(handle, line)
    return {"delivered": True, "via": via}


def _slash_answer(result, conn) -> dict:
    """3.6.0.2 P8: `slash` answers `{output, ran}` (a handle's plain string ran; a terminal's dict adds
    `terminal: true`, 3.6.0.15 OP2); P11: a `then` (the terminal's
    `/exit`) runs once the answer went out (`conn.then`, control_socket), or at once with no connection."""
    if not isinstance(result, dict):
        return {"output": "" if result is None else str(result), "ran": True}
    out = {"output": str(result.get("output") or ""), "ran": result.get("ran") is not False}
    out["terminal"] = True  # 3.6.0.15 OP2 (O2-3): a terminal's own table answered (Studio's pick says "as /model")
    then = result.get("then")
    if callable(then):
        if conn is not None:
            conn.then = then
        else:
            then()
    return out


def _has_terminal(handle) -> bool:
    """3.6.0.32 M: a terminal's own table answers this session's slash lines (the TUI's `slash_hook`, 3.6.0.2 P8)."""
    return callable(getattr(getattr(handle, "controller", None), "slash_hook", None))


def _images(handle, req: dict):
    """`image_path` (a file Studio wrote in the session's images folder) or `image` {media_type, data_b64} -> the
    WIRE block list the TUI's paste builds (agent/image_attach); `eyes_choice` rides on it to the offer."""
    path, inline = _str(req, "image_path"), req.get("image")
    if not path and not isinstance(inline, dict):
        return None
    from halo_harness.agent import image_attach
    from halo_harness.tools.imageutil import sniff_media_type
    try:
        if path:
            block = image_attach.image_block_from_path(path)
        else:
            import base64
            block = image_attach.image_block_from_bytes(base64.b64decode(str(inline.get("data_b64") or "")),
                                                        str(inline.get("media_type") or "image/png"),
                                                        image_attach.attachments_dir_for_session(handle.session))
    except (OSError, ValueError, image_attach.ImageTooLarge) as e:
        raise HandleError(f"the image could not be read: {e}")
    if not sniff_media_type(base64_bytes(block)):
        raise HandleError("the image is not a png, jpeg, gif or webp")
    choice = _str(req, "eyes_choice")
    return [{**block, **({"eyes_choice": choice} if choice in ("lane", "describe", "send") else {})}]


def base64_bytes(block: dict) -> bytes:
    import base64
    return base64.b64decode(((block.get("source") or {}).get("data")) or "")


def run_cmd(handle, req: dict, conn) -> Any:
    """Execute one request; `conn` offers `start_feed(kinds)` / `stop_feed()`."""
    cmd = req.get("cmd")
    if getattr(handle, "watch_only", False):  # 3.6.0.25 G: a Claude Code session (guest/bridge.py) only reads
        from halo_harness.guest import WATCH_CMDS, WATCH_ONLY_LINE
        if cmd not in WATCH_CMDS:
            own = getattr(handle, "serve_own", None)  # 3.6.0.26 H: a hand-out worker's row is Halo's (its Stop)
            got = own(cmd, req) if callable(own) else None
            if got is None:
                line = getattr(handle, "watch_only_line", None)  # 3.6.0.32 C: it names its client
                raise HandleError(line() if callable(line) else WATCH_ONLY_LINE)
            return got
    if cmd == "ping":
        return {"pong": True, "session_id": handle.session_id}
    if cmd == "status":
        return handle.status()
    if cmd in ("submit", "steer"):
        images = _images(handle, req)  # 3.3.6.0 R6: a steer may carry one image (Studio's paste, its screenshot)
        from halo_harness.remote.prompt_queue import submit_kw  # 3.3.11.0 R1: origin, when_busy, receipt
        kw = {**submit_kw(req), **({"images": images} if images else {})}
        return handle.submit(_str(req, "text"), **kw)
    if cmd == "interrupt":
        return handle.interrupt(via=_via(req))
    if cmd == "answer":
        from halo_harness.remote.receipt_seams import answered  # 3.3.11.0 R1: an answer's receipt
        return answered(handle, req, lambda: _answer(handle, req))
    if cmd == "receipts":
        from halo_harness.remote.receipt_seams import rows
        return {"receipts": rows(handle.session, handle.cwd)}
    if cmd == "model":
        if req.get("dry") is True:  # 3.6.0.32 M: what a switch would change; nothing moves
            dry = getattr(handle, "preview_model", None)
            if not callable(dry):
                raise HandleError("this session cannot say what a switch would change")
            return dry(_str(req, "ref", "model"))
        return handle.set_model(_str(req, "ref", "model"))
    if cmd == "effort":
        return handle.set_effort(_str(req, "level", "effort"))
    if cmd == "mode":
        return handle.set_mode(_str(req, "mode"))
    if cmd == "slash":
        line = _str(req, "line").strip()
        name, args = _str(req, "name"), _str(req, "args")
        # 3.6.0.12 BS: the door for a line the session handles itself takes a `!` line too (a `line`, or a
        # `name` that starts with `!`): it runs as the terminal runs it, never through `run_slash`
        if line.startswith("!") and not name:
            return handle.run_bang(line[1:].strip())
        if name.strip().startswith("!"):
            return handle.run_bang(f"{name.strip()[1:]} {args}".strip())
        if line.startswith("/") and not name:
            name, _, args = line[1:].partition(" ")
        if req.get("terminal_only") is True and not _has_terminal(handle):  # 3.6.0.32 M: Live's card asks a terminal only
            return {"output": "", "ran": False}
        return _slash_answer(handle.run_slash(name, args), conn)
    if cmd == "rewind":  # 3.6.0.37 P12b: {prompt_seq | step_id, what, preview}
        seq = req.get("prompt_seq")
        return handle.rewind(prompt_seq=seq if isinstance(seq, int) and not isinstance(seq, bool) else None,
                             step_id=_str(req, "step_id"), what=_str(req, "what") or "both",
                             preview=req.get("preview") is True)
    if cmd == "tail":
        n = req.get("n", TAIL_DEFAULT)
        n = n if isinstance(n, int) and not isinstance(n, bool) else TAIL_DEFAULT
        return {"markdown": handle.tail(max(1, min(n, TAIL_MAX)))}
    if cmd == "note":
        return _note(handle, req, conn)
    if cmd == "subscribe":
        kinds = req.get("kinds")
        conn.start_feed([k for k in kinds if isinstance(k, str)] if isinstance(kinds, list) else None)
        heard = getattr(handle, "subscribed", None)  # 3.6.0.6 P: a headless session's first listener (headless_session.py)
        if heard is not None:
            heard.set()
        return {"subscribed": True}
    if cmd == "unsubscribe":
        conn.stop_feed()
        return {"subscribed": False}
    if cmd in AGENT_CMDS:
        from halo_harness.remote import agent_control
        return agent_control.run(handle, req, conn)
    raise HandleError(f"unknown cmd {cmd!r} (expected one of {', '.join(CMDS)})")


def handle_request(handle, req: Any, conn) -> dict:
    rid = req.get("id") if isinstance(req, dict) else None
    if not isinstance(req, dict):
        return {"id": rid, "ok": False, "error": "request must be a JSON object"}
    try:
        return {"id": rid, "ok": True, "result": run_cmd(handle, req, conn)}
    except HandleError as e:
        return {"id": rid, "ok": False, "error": str(e)}
    except Exception as e:  # a bad request must never take the connection thread down
        return {"id": rid, "ok": False, "error": f"{type(e).__name__}: {e}"}
