"""halo_harness.providers.chatgpt_account -- what Halo keeps of the ChatGPT sign-in that is not a secret (Halo
3.6.0.51): `<state>/chatgpt/account.json`.

    {"host_id": "urn:uuid:...", "client_id": "<the client OpenAI issued>", "subject": "<the ID token's sub>",
     "scopes": [...], "signed_in_at": <epoch>, "access_expires_at": <epoch>, "ask_consent": bool,
     "last_error": {"kind", "line", "at"} | null}

* `host_id` names this Halo home to OpenAI (`ext_agent_host_id`): a urn:uuid made once, kept across sign-ins and
  sign-outs (OpenAI's docs: "Restarting the tool or signing in again does not by itself create a new host").
* `client_id` is the client OpenAI issued at the first sign-in; later sign-ins reuse it. `subject` is the checked
  ID token's opaque `sub`, kept only so a later sign-in can be refused when it comes back for another account.
  Sign-out keeps both (the docs: "Retain its account/client mapping and this host's ID"); `halo chatgpt signout
  --forget` drops them so the next sign-in registers a new client (another account).
* No token, code, verifier, name or e-mail address is ever written here. `halo chatgpt status`, the doctor row and
  Studio's card read this file, so none of them makes a network call.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

_KEYS = ("host_id", "client_id", "subject", "scopes", "signed_in_at", "access_expires_at", "ask_consent", "last_error")
_SIGNIN_KEYS = ("scopes", "signed_in_at", "access_expires_at", "last_error")


def path() -> Path:
    from halo_harness.providers.chatgpt_config import state_dir
    return state_dir() / "account.json"


def load() -> dict:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data: dict) -> dict:
    try:
        from halo_harness.privateio import write_private_atomic
        p = path()
        p.parent.mkdir(parents=True, exist_ok=True)
        write_private_atomic(p, json.dumps(data, indent=2, ensure_ascii=False))
    except OSError:
        pass
    return data


def save(**fields) -> dict:
    """Merge `fields` (the known keys only) into the file and return the whole record."""
    data = load()
    data.update({k: v for k, v in fields.items() if k in _KEYS})
    return _write(data)


def host_id() -> str:
    """This home's `ext_agent_host_id`: made once (a UUIDv4 as `urn:uuid:`), then always the same."""
    got = load().get("host_id")
    if isinstance(got, str) and got.startswith("urn:uuid:"):
        return got
    made = f"urn:uuid:{uuid.uuid4()}"
    save(host_id=made)
    return made


def signed_out(*, forget_client: bool = False) -> bool:
    """Drop the sign-in's facts (and with `forget_client` the client and the subject); the host id stays.
    True when there was something to drop."""
    data = load()
    gone = _SIGNIN_KEYS + (("client_id", "subject", "ask_consent") if forget_client else ())
    had = any(data.get(k) for k in gone)
    _write({k: v for k, v in data.items() if k not in gone})
    return had


def note_error(kind: str, line: str) -> None:
    save(last_error={"kind": kind, "line": line, "at": time.time()})


def note_token(expires_at: float) -> None:
    save(access_expires_at=float(expires_at), last_error=None)


def note_signin(*, client_id: str, subject: str, scopes, expires_at: float) -> dict:
    return save(client_id=client_id, subject=subject, scopes=sorted(set(scopes)), signed_in_at=time.time(),
                access_expires_at=float(expires_at), ask_consent=False, last_error=None)


def when(epoch) -> str:
    """`2027-01-01 14:05` local time, '' for nothing."""
    if not isinstance(epoch, (int, float)) or isinstance(epoch, bool) or epoch <= 0:
        return ""
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(epoch))
