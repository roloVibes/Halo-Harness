"""halo_harness.studio.sessions_api -- the live sessions Studio can answer
(Halo 3.0.4.0 round R5). Same guard as every Studio route.

    GET  sessions                 [{session_id, title, cwd, mode, kind, started, pid, harness, project, parent,
                                    status, busy, pending, model, agents, status_age_s}]
    POST sessions/<sid>/command {cmd: answer|interrupt|steer|submit|shutdown|pause|resume|note|screenshot, kind?,
                                 request_id?, action?, instruction?, text?, reason?, agent_id?, image?, eyes?, ...}
                                  (3.3.6.0 R6: a steer's image and the screenshot, studio/session_eyes_api.py)
                                  (3.3.11.0 R1: slash and tail, a submit's when_busy, the receipts and
                                   GET sessions/<sid>/slash | receipts: studio/sessions_prompt_api.py)
                                  -> {ok, result}; 404 for a session not in the registry, 502 with the socket's error
    sessions/<sid>/agents...      the agent tree, one agent's tail and its commands (studio/live_agents_api.py, 3.0.5.0)
    GET  sessions/<sid>/trace.md  the session as one Markdown trace (3.3.0.0 R6: session_trace.py), text/markdown
    GET  sessions/<sid>/postmortem?turn=&agent=&at=  Why this answer? (3.3.6.0 R4: studio/postmortem_api.py)
    GET|POST sessions/new, GET sessions/started  a session with no terminal (3.3.11.0 R2: studio/sessions_new_api.py)

The rows come from `remote/registry.list_live()` (never an endpoint or a
token) plus each session's `status` over its control socket: every call
has a `STATUS_TIMEOUT_S` timeout, they run side by side on their own
threads, the request waits at most `STATUS_WAIT_S` for them and a session
that has not answered keeps its last cached status (`status_age_s` says how
old). A status is reused for `STATUS_TTL_S`; `agents` counts the sub-agents
running right now (3.0.5.0). `status` is `waiting` (a
permission, question, plan or approval card is open), `busy`, `idle` or
`unknown`. A command is forwarded as the control protocol's request
(`remote/protocol.py`): an `answer` with `kind: approval` resolves an org
position's approval card in a TUI session the way the phone bridge does.
"""

from __future__ import annotations

from halo_harness.studio.owner_proof import owner_only  # 3.4.1.2: the handlers that change what runs
import re
import threading
import time

STATUS_TIMEOUT_S = 1.0
STATUS_WAIT_S = 1.5
STATUS_TTL_S = 2.0
COMMAND_TIMEOUT_S = 5.0
REWIND_TIMEOUT_S = 25.0  # 3.6.0.37 P12b: the socket waits for the worker's line (agent/rewind_door.py WAIT_S)
REWIND_FIELDS = ("prompt_seq", "step_id", "what", "preview")
COMMANDS = ("answer", "interrupt", "steer", "submit", "shutdown", "pause", "resume", "note",  # note: 3.0.5.0 R4
            "screenshot",  # 3.3.6.0 R6: a capture for the next steer (studio/session_eyes_api.py)
            "slash", "tail",  # 3.3.11.0 R1: the Prompt panel (studio/sessions_prompt_api.py)
            "rewind")  # 3.6.0.37 P12b: a prompt row's "Rewind to here" (agent/rewind_door.py)
CONTROL_COMMANDS = ("shutdown", "pause", "resume")  # 3.0.5.0: sent with via = Studio (3.6.0.2 P18: no name)
ANSWER_FIELDS = ("kind", "request_id", "action", "instruction", "scope", "message", "rule", "answer", "approved",
                 "feedback", "mode_after")
_cache: dict = {}
_lock = threading.Lock()


def _list_live() -> list:
    from halo_harness.remote import registry
    # a private session never registers; an entry marked private anyway is never shown
    return [r for r in registry.list_live() if isinstance(r, dict) and r.get("session_id") and not r.get("private")]


def _client(entry: dict, timeout: float):
    from halo_harness.remote.client import ControlClient, default_token_for
    return ControlClient(str(entry.get("endpoint") or ""), default_token_for(entry), timeout=timeout)


def _fetch(entry: dict) -> None:
    client = None
    try:
        client = _client(entry, STATUS_TIMEOUT_S)
        resp = client.call("status")
        data = resp.get("result") if resp.get("ok") and isinstance(resp.get("result"), dict) else None
    except Exception:
        data = None
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
    if data is not None:
        data = {k: v for k, v in data.items() if k not in ("token", "endpoint")}
        with _lock:
            _cache[entry["session_id"]] = (time.monotonic(), data)


def statuses(entries: list) -> dict:
    """{session_id: (age_s, status dict)} -- fresh calls for stale ones, at most STATUS_WAIT_S of waiting."""
    now = time.monotonic()
    with _lock:
        stale = [e for e in entries if now - _cache.get(e["session_id"], (-1e9, None))[0] >= STATUS_TTL_S]
    threads = [threading.Thread(target=_fetch, args=(e,), daemon=True, name="halo-studio-status") for e in stale]
    for t in threads:
        t.start()
    deadline = time.monotonic() + STATUS_WAIT_S
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))
    now = time.monotonic()
    with _lock:
        return {e["session_id"]: (round(now - _cache[e["session_id"]][0], 2), _cache[e["session_id"]][1])
                for e in entries if e["session_id"] in _cache}


def _state(data) -> str:
    if not isinstance(data, dict):
        return "unknown"
    pending = data.get("pending") if isinstance(data.get("pending"), dict) else {}
    if any(pending.get(k) for k in ("permission", "question", "plan", "approval")):
        return "waiting"
    return "busy" if data.get("busy") else "idle"


def list_sessions(req):
    from halo_harness.guest import drawn_in_its_guest  # 3.6.0.26 H: a hand-out worker is a row of its guest's tree
    live = _list_live()
    entries = [e for e in live if not drawn_in_its_guest(e, live)]
    got = statuses(entries)
    rows = []
    for e in sorted(entries, key=lambda r: (r.get("started") or 0, r.get("session_id"))):
        age, data = got.get(e["session_id"], (None, None))
        from halo_harness.remote.registry import public_entry
        row = public_entry(e)
        row.update(status=_state(data), busy=bool((data or {}).get("busy")), pending=(data or {}).get("pending"),
                   model=(data or {}).get("model"), agents=(data or {}).get("agents"), status_age_s=age,
                   rewind=(data or {}).get("rewind") is True)  # 3.6.0.37 P12b: a prompt row's "Rewind to here"
        rows.append(row)
    return 200, rows


def post_command(req):
    sid = req.params["sid"]
    cmd = str(req.body.get("cmd") or "")
    if cmd not in COMMANDS:
        return 422, {"error": f"cmd is one of {', '.join(COMMANDS)}, got {cmd!r}", "problems": []}
    if cmd in CONTROL_COMMANDS:
        from halo_harness.studio import live_agents_api
        fields = {**live_agents_api.caller(), "reason": str(req.body.get("reason") or "")}
        if req.body.get("agent_id"):
            fields["agent_id"] = str(req.body["agent_id"])
        status, result = live_agents_api.forward(sid, cmd, fields)
        with _lock:
            _cache.pop(sid, None)
        return (200, {"ok": True, "result": result}) if status == 200 else (status, result)
    entry = next((e for e in _list_live() if e.get("session_id") == sid), None)
    if entry is None:
        return 404, {"error": f"no live session {sid!r}"}
    from halo_harness.studio import session_eyes_api as eyes  # 3.3.6.0 R6: the steer's image, the screenshot
    if cmd == "screenshot":
        return eyes.screenshot(sid, req.body)
    from halo_harness.studio import sessions_prompt_api as P  # 3.3.11.0 R1: origin, when_busy, slash, tail, receipts
    fields = {}
    if cmd == "answer":
        fields = {k: req.body[k] for k in ANSWER_FIELDS if k in req.body}
    if cmd in ("answer", "interrupt"):  # 3.6.0.2 P18: the terminal says "Answered in Studio" / draws no remote note
        fields["origin"] = dict(P.ORIGIN)
    elif cmd in ("steer", "submit"):
        status, image = eyes.image_fields(sid, req.body)
        if status != 200:
            return status, image
        fields = {"text": str(req.body.get("text") or ""), **image}
    elif cmd == "rewind":  # 3.6.0.37 P12b
        fields = {k: req.body[k] for k in REWIND_FIELDS if k in req.body}
    elif cmd == "note":  # 3.0.5.0 R4: Fleet's Message, a line the owner reads (remote/protocol.py `_message`)
        from halo_harness.studio.live_agents_api import caller
        fields = {"name": "fleet.message", "text": str(req.body.get("text") or ""), **caller()}  # P18: via, no name
    bad, extra = P.fields_for(cmd, req.body) if cmd in ("submit", "steer", "slash", "tail") else (None, {})
    if bad is not None:
        return bad
    fields.update(extra)
    answered, pending = P.before(sid, entry, cmd, req.body, fields)
    if answered is not None:
        return answered
    bridge = getattr(getattr(req, "server", None), "events", None)
    bang = cmd == "slash" and str(fields.get("line") or "").startswith("!")  # 3.6.0.12 BS: its rows reach the Feed
    if (cmd in ("submit", "steer") or bang) and bridge is not None:  # fx studio batch 2: Studio listens before the turn can answer
        try:
            bridge.ensure_attached(entry)
        except Exception:
            pass
    client = None
    try:
        client = _client(entry, REWIND_TIMEOUT_S if cmd == "rewind" else COMMAND_TIMEOUT_S)
        resp = client.call(cmd, **fields)
    except Exception as e:  # refused, closed, timed out
        return 502, {"error": f"session {sid}: {type(e).__name__}: {e}"}
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
    with _lock:
        _cache.pop(sid, None)  # the next list asks again
    if pending.row is not None or cmd in ("slash", "tail"):
        return P.after(pending, resp)
    if not resp.get("ok"):
        return 502, {"error": str(resp.get("error") or "the session refused the command")}
    return 200, {"ok": True, "result": resp.get("result")}


def get_trace(req):
    """3.3.0.0 R6: the session as one Markdown trace (session_trace.py), the bytes `halo session export` writes."""
    from halo_harness.session_trace_cli import find_session_log, trace_for_path
    from halo_harness.studio.raw_body import RawBody
    path, why = find_session_log(req.params["sid"])
    if path is None:
        return 404, {"error": why}
    return 200, RawBody(trace_for_path(path).encode("utf-8"), "text/markdown; charset=utf-8")


ROUTES = [("GET", r"^sessions$", list_sessions),
          ("POST", r"^sessions/(?P<sid>[A-Za-z0-9_.:-]+)/command$", owner_only(post_command)),  # 3.4.1.2 (SERVERS-1)
          ("GET", r"^sessions/(?P<sid>[A-Za-z0-9_.-]+)/trace\.md$", get_trace)]
from halo_harness.studio.live_agents_api import ROUTES as _AGENT_ROUTES  # noqa: E402  (3.0.5.0: the agent routes)
ROUTES[len(ROUTES):] = _AGENT_ROUTES
from halo_harness.studio.postmortem_api import ROUTES as _WHY_ROUTES  # noqa: E402  (3.3.6.0 R4: Why this answer?)
ROUTES[len(ROUTES):] = _WHY_ROUTES
from halo_harness.studio.session_eyes_api import ROUTES as _EYES_ROUTES  # noqa: E402  (3.3.6.0 R6: the chip's offer)
ROUTES[len(ROUTES):] = _EYES_ROUTES
from halo_harness.studio.sessions_prompt_api import ROUTES as _PROMPT_ROUTES  # noqa: E402  (3.3.11.0 R1: the Prompt panel)
ROUTES[len(ROUTES):] = _PROMPT_ROUTES
from halo_harness.studio.sessions_new_api import ROUTES as _NEW_ROUTES  # noqa: E402  (3.3.11.0 R2: no terminal)
ROUTES[len(ROUTES):] = _NEW_ROUTES


def dispatch_sessions(req):
    for method, pattern, fn in ROUTES:
        m = re.match(pattern, req.path)
        if m and method == req.method:
            req.params = dict(m.groupdict())
            return fn(req)
    if any(re.match(p, req.path) for _, p, _ in ROUTES):
        return 405, {"error": "method not allowed"}
    return 404, {"error": f"no route for {req.method} /api/{req.path}"}
