"""halo_harness.providers.chatgpt_net -- one HTTP call of the ChatGPT sign-in (Halo 3.6.0.51).

Every request goes through `providers.http.urlopen_tls` (the TLS policy, the CA bundle and offline mode apply; an
offline refusal raises before a socket opens). An answer of any status is returned, never raised:
`Reply(status, headers, data, text)`. Nothing here logs: a form (a code, a verifier, a refresh token) and an answer
(an access token, an ID token) never reach a log line or an error message.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Optional

TIMEOUT_S = 30.0
MAX_BYTES = 1 << 20  # an answer larger than this is not an OAuth or catalog answer


class ChatGPTError(Exception):
    """One plain line: what went wrong and the one next step. `kind` names it for the doctor row and the tests:
    signin, expired, declined, client, offline, network, answer, limit."""

    def __init__(self, line: str, kind: str = "answer", status: Optional[int] = None):
        super().__init__(line)
        self.line, self.kind, self.status = line, kind, status


@dataclass
class Reply:
    status: int
    headers: dict = field(default_factory=dict)
    data: object = None
    text: str = ""


def _decode(raw: bytes) -> "tuple[object, str]":
    text = raw.decode("utf-8", "replace") if raw else ""
    try:
        return (json.loads(text) if text.strip() else None), text
    except ValueError:
        return None, text


def user_agent() -> str:
    from halo_harness import __version__
    return f"halo-harness/{__version__}"


def request(method: str, url: str, *, form: Optional[dict] = None, bearer: str = "",
            timeout: float = TIMEOUT_S) -> Reply:
    """One call; `form` is sent url-encoded; `bearer` becomes the Authorization header."""
    from halo_harness.providers.http import UpstreamConnectError, is_offline_refusal_message, urlopen_tls
    hdrs = {"Accept": "application/json", "User-Agent": user_agent()}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode("ascii")
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    if bearer:
        hdrs["Authorization"] = f"Bearer {bearer}"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    host = urllib.parse.urlparse(url).hostname or "the sign-in host"
    try:
        with urlopen_tls(req, timeout=timeout) as resp:
            parsed, text = _decode(resp.read(MAX_BYTES))
            return Reply(resp.status, dict(resp.headers.items()), parsed, text)
    except urllib.error.HTTPError as e:
        try:
            raw = e.read(MAX_BYTES)
        except Exception:
            raw = b""
        parsed, text = _decode(raw)
        return Reply(e.code, dict(e.headers.items()) if e.headers else {}, parsed, text)
    except UpstreamConnectError as e:
        msg = str(e)
        if is_offline_refusal_message(msg):
            raise ChatGPTError(f"ChatGPT: {msg} (turn offline mode off to sign in)", "offline") from None
        raise ChatGPTError(f"ChatGPT: cannot reach {host}: {msg}", "network") from None
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        why = getattr(e, "reason", None) or e
        raise ChatGPTError(f"ChatGPT: cannot reach {host}: {why}", "network") from None


def error_code(reply: Reply) -> str:
    """The answer's machine-readable code: OAuth's `error`, or a Responses `error.code`; '' when none."""
    d = reply.data
    if isinstance(d, dict):
        err = d.get("error")
        if isinstance(err, str):
            return err
        if isinstance(err, dict) and isinstance(err.get("code"), str):
            return err["code"]
    return ""


def error_text(reply: Reply) -> str:
    """The answer's own words, one line: `error_description`, `error.message`, `detail`, `error`, else HTTP <n>."""
    d = reply.data
    if isinstance(d, dict):
        err = d.get("error")
        for v in (d.get("error_description"), err.get("message") if isinstance(err, dict) else None,
                  d.get("detail"), err if isinstance(err, str) else None):
            if isinstance(v, str) and v.strip():
                return v.strip().splitlines()[0][:300]
    return f"HTTP {reply.status}"
