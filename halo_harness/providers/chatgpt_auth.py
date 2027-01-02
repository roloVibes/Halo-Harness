"""halo_harness.providers.chatgpt_auth -- "Sign in with ChatGPT" for OpenAI's models on the user's plan (Halo
3.6.0.51; OpenAI's "Registration and sign-in" page for open-source apps, read 2027-01-01).

The browser is the sign-in: the person signs in and consents on OpenAI's own page; Halo never sees a password.

1. A one-answer listener on 127.0.0.1 (port 1455, any free port when that one is taken: only the port may vary),
   path /auth/callback, started BEFORE the browser opens. It answers the callback once and closes, or closes when
   the wait ends or the sign-in is cancelled. Another path gets a 404, and a request that does not carry this
   sign-in's `state` gets a 400: neither ends the wait, so a page or a program on this machine cannot end a
   sign-in by calling the listener first.
2. The authorize URL (`/api/accounts/authorize`): a fresh `state`, OIDC `nonce` and PKCE S256 pair per attempt;
   `client_id=dynamic_agent_client` plus `agent_name_hint=Halo Harness` the first time, the issued client id after;
   `ext_agent_host_id` always (this home's urn:uuid); `resource=https://api.openai.com/v1`; the scopes of
   chatgpt_config.SCOPES. `prompt=consent` only after the person declined plan use the last time.
3. The callback: the state checked (by the listener, and again here); an `iss` it names must be the sign-in
   host; `error=access_denied` stops; a first registration must carry the issued client id, a returning one
   must not carry another.
4. The code exchanged at `/api/accounts/oauth/token` (client id, code, verifier, the same redirect, the resource).
5. The ID token verified (signature against OpenAI's key set, issuer, audience, expiry, nonce: chatgpt_jwt.py), the
   granted scopes checked for chatgpt.tokens.use.direct, and for a returning account the same `sub` as before.
6. The refresh token to the env file, the access token to memory (chatgpt_tokens.py), the rest to account.json.

OpenAI's pages document no device-code flow for this program, so there is none: with no browser here the address
is printed to open in a browser on this machine. Tests swap `OPEN_BROWSER`; no test opens a real browser.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler
from typing import Callable, Optional

from halo_harness.http_bind import HTTPServer
from halo_harness.providers import chatgpt_account as A
from halo_harness.providers import chatgpt_errors as E
from halo_harness.providers import chatgpt_tokens as T
from halo_harness.providers.chatgpt_config import (
    APP_NAME, CALLBACK_PATH, CALLBACK_PORT, PLAN_SCOPE, REGISTER_CLIENT, RESOURCE, SCOPES, SIGNIN_COMMAND,
    authorize_endpoint, discovery_url, issuer, token_endpoint,
)
from halo_harness.providers.chatgpt_net import ChatGPTError, request

WAIT_S = 300.0
FIRST_PORT = CALLBACK_PORT  # tests set 0 (any free port), so no test ever holds 1455
OPEN_BROWSER: Optional[Callable[[str], bool]] = None  # a test's stand-in for the browser
_DISCOVERY: dict = {}


def pkce_pair() -> "tuple[str, str]":
    """(verifier, S256 challenge): 43 url-safe characters and the base64url of their SHA-256, no padding."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _open(url: str) -> bool:
    if OPEN_BROWSER is not None:
        return bool(OPEN_BROWSER(url))
    from halo_harness.studio.launch import _open as open_url
    return open_url(url)


def _on_issuer(url: str) -> bool:
    """True for an address on the sign-in host itself. OpenAI's examples resolve keys only from the configured
    issuer, so a key set or a revocation endpoint that the discovery document places elsewhere is not used."""
    u, i = urllib.parse.urlparse(url or ""), urllib.parse.urlparse(issuer())
    return bool(u.netloc) and (u.scheme, u.netloc) == (i.scheme, i.netloc)


def discovery() -> dict:
    """OpenAI's OpenID configuration (jwks_uri, revocation_endpoint), read once per process and issuer."""
    key = issuer()
    if key in _DISCOVERY:
        return _DISCOVERY[key]
    reply = request("GET", discovery_url(), timeout=10.0)
    doc = reply.data if reply.status == 200 and isinstance(reply.data, dict) else None
    if doc is None or str(doc.get("issuer") or "").rstrip("/") != key:
        raise ChatGPTError(f"ChatGPT: OpenAI's sign-in configuration could not be read (HTTP {reply.status}) -- "
                           "try again in a while.", "network", reply.status)
    out = {k: str(doc.get(k) or "") for k in ("jwks_uri", "revocation_endpoint")}
    out = {k: v for k, v in out.items() if v and _on_issuer(v)}
    _DISCOVERY[key] = out
    return out


def _jwks() -> dict:
    url = discovery().get("jwks_uri")
    if not url:
        raise ChatGPTError("ChatGPT: OpenAI's sign-in configuration names no key set, so the ID token cannot be "
                           "checked -- try again in a while.", "network")
    reply = request("GET", url, timeout=10.0)
    if reply.status != 200 or not isinstance(reply.data, dict):
        raise ChatGPTError(f"ChatGPT: OpenAI's key set could not be read (HTTP {reply.status}) -- try again in a "
                           "while.", "network", reply.status)
    return reply.data


class _OnePortServer(HTTPServer):
    """Never shares its port: no SO_REUSEADDR (on Windows that would let two listeners hold 1455 at once), and on
    Windows SO_EXCLUSIVEADDRUSE, so a port another program listens on is refused and the next free one is used."""
    allow_reuse_address = False

    def server_bind(self):
        import socket
        excl = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if excl is not None:
            self.socket.setsockopt(socket.SOL_SOCKET, excl, 1)
        super().server_bind()


class Loopback:
    """A listener on 127.0.0.1 for ONE callback: its `code`, `state`, `client_id`, `iss`, `error` once it has been
    hit. Given the sign-in's `state`, only a request that carries it is the callback: any other gets a 400, is
    counted in `strays` and does not end the wait."""

    def __init__(self, port: Optional[int] = None, state: str = "") -> None:
        port = FIRST_PORT if port is None else port
        self.code = self.state = self.client_id = self.iss = self.error = self.error_code = None
        self.hits = self.strays = 0
        self.expect = state
        self.done = threading.Event()
        owner = self

        class _Handler(BaseHTTPRequestHandler):
            timeout = 5  # a connection that sends nothing is dropped: it cannot hold the one listener

            def do_GET(self) -> None:  # noqa: N802 (http.server's name)
                u = urllib.parse.urlparse(self.path)
                if u.path != CALLBACK_PATH or owner.hits:
                    self._answer(404, b"Not found.")
                    return
                qs = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                if owner.expect and not hmac.compare_digest(str(qs.get("state") or "").encode("utf-8"),
                                                            owner.expect.encode("utf-8")):
                    owner.strays += 1  # not this sign-in's answer: the wait goes on
                    self._answer(400, b"Halo: this is not the sign-in Halo is waiting for.")
                    return
                owner.hits += 1
                owner.code, owner.state, owner.client_id = qs.get("code"), qs.get("state"), qs.get("client_id")
                owner.iss = qs.get("iss")
                owner.error_code = qs.get("error")
                owner.error = qs.get("error_description") or qs.get("error")
                self._answer(200, b"Halo: the ChatGPT sign-in came back. You can close this tab; the terminal or "
                                  b"Studio says how it ended." if owner.code else
                             b"Halo: the ChatGPT sign-in did not finish. The terminal or Studio says why.")
                owner.done.set()

            def _answer(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:  # the query holds the code: never printed
                pass

        try:
            self.server = _OnePortServer(("127.0.0.1", port), _Handler)
        except OSError:
            self.server = _OnePortServer(("127.0.0.1", 0), _Handler)  # 1455 is taken: any free port
        self.server.timeout = 0.25
        self.port = self.server.server_address[1]
        self.redirect_uri = f"http://127.0.0.1:{self.port}{CALLBACK_PATH}"
        self._closed = False
        self._thread = threading.Thread(target=self._serve, daemon=True, name="halo-chatgpt-loopback")
        self._thread.start()

    def _serve(self) -> None:
        try:
            while not self.hits and not self._closed:
                self.server.handle_request()
        except (OSError, ValueError):
            pass
        finally:
            self.close()

    def close(self) -> None:
        self._closed = True
        try:
            self.server.server_close()
        except OSError:
            pass
        self.done.set()

    def wait(self, timeout: float, abort: Optional[threading.Event] = None) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if abort is not None and abort.is_set():
                return False
            if self.done.wait(0.2):
                return self.hits > 0
        return False


def authorize_url(*, redirect_uri: str, state: str, nonce: str, challenge: str, client_id: str, host_id: str,
                  consent: bool = False) -> str:
    q = {"client_id": client_id or REGISTER_CLIENT}
    if not client_id:
        q["agent_name_hint"] = APP_NAME  # only on a first registration (the docs)
    q.update({"ext_agent_host_id": host_id, "response_type": "code", "redirect_uri": redirect_uri,
              "scope": " ".join(SCOPES), "resource": RESOURCE, "state": state, "nonce": nonce,
              "code_challenge_method": "S256", "code_challenge": challenge})
    if consent:
        q["prompt"] = "consent"
    return f"{authorize_endpoint()}?{urllib.parse.urlencode(q, quote_via=urllib.parse.quote)}"


def signin_line(opened: bool, wait_s: float, why_no_browser: str = "", port: int = CALLBACK_PORT) -> str:
    if why_no_browser:
        head = (f"No browser opens here ({why_no_browser}): open the page below in a browser on this machine (it "
                f"answers to 127.0.0.1:{port} here; over SSH, forward that port).")
    else:
        head = "Opened OpenAI's sign-in page in your browser." if opened else "Open this page to sign in:"
    return head + f" Waiting up to {wait_s / 60:.0f} minutes for the sign-in to finish there."


def _callback_client(loop: Loopback, saved: str) -> str:
    got = (loop.client_id or "").strip()
    if saved:
        if got and got != saved:
            raise ChatGPTError("ChatGPT: the sign-in came back with another client than this Halo's, so it was not "
                               f"used -- run `{SIGNIN_COMMAND}` again.", "signin")
        return saved
    if not got or got == REGISTER_CLIENT:
        raise ChatGPTError("ChatGPT: the sign-in did not finish registering Halo Harness (no client id came back) -- "
                           f"run `{SIGNIN_COMMAND}` again.", "signin")
    return got


def _exchange(client_id: str, code: str, verifier: str, redirect_uri: str) -> dict:
    reply = request("POST", token_endpoint(), form={"grant_type": "authorization_code", "client_id": client_id,
                                                   "code": code, "code_verifier": verifier,
                                                   "redirect_uri": redirect_uri, "resource": RESOURCE})
    if reply.status == 200 and isinstance(reply.data, dict) and reply.data.get("access_token"):
        return reply.data
    raise E.token_error(reply, refreshing=False)


def _checked_subject(tokens: dict, client_id: str, nonce: str) -> str:
    from halo_harness.providers.chatgpt_jwt import BadToken, verify
    try:
        return str(verify(str(tokens.get("id_token") or ""), _jwks(), issuer=issuer(), client_id=client_id,
                          nonce=nonce)["sub"])
    except BadToken as e:
        raise ChatGPTError(f"ChatGPT: the sign-in's ID token did not check out ({e}), so nothing was kept -- run "
                           f"`{SIGNIN_COMMAND}` again.", "signin") from None


def signin(*, say: Callable[[str], None] = print, wait_s: float = WAIT_S, abort: Optional[threading.Event] = None,
           on_url: Optional[Callable[[str], None]] = None) -> dict:
    """The whole browser flow; the account record, or a ChatGPTError (one line)."""
    host_id, acct = A.host_id(), A.load()
    saved = str(acct.get("client_id") or "")
    verifier, challenge = pkce_pair()
    state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    loop = Loopback(state=state)
    try:
        url = authorize_url(redirect_uri=loop.redirect_uri, state=state, nonce=nonce, challenge=challenge,
                            client_id=saved, host_id=host_id, consent=bool(acct.get("ask_consent")))
        if on_url is not None:
            on_url(url)
        why = ""
        if OPEN_BROWSER is None:
            from halo_harness.studio.setup_door import no_browser_reason
            why = no_browser_reason()
        opened = False if why else _open(url)
        say(signin_line(opened, wait_s, why, loop.port))
        say(f"  {url}")
        if not loop.wait(wait_s, abort):
            if abort is not None and abort.is_set():
                raise ChatGPTError("ChatGPT: the sign-in was cancelled.", "signin")
            if loop.strays:
                raise ChatGPTError("ChatGPT: an answer came back that did not carry this sign-in's state, so it was "
                                   f"not used, and no other came in time -- run `{SIGNIN_COMMAND}` again.", "signin")
            raise ChatGPTError(f"ChatGPT: the sign-in did not finish in the browser in time -- run `{SIGNIN_COMMAND}` "
                               "again.", "signin")
    finally:
        loop.close()
    if loop.state != state:
        raise ChatGPTError("ChatGPT: the answer did not carry this sign-in's state, so it was not used -- run "
                           f"`{SIGNIN_COMMAND}` again.", "signin")
    if loop.iss and str(loop.iss).rstrip("/") != issuer():
        raise ChatGPTError("ChatGPT: the answer names another sign-in host than OpenAI's, so it was not used -- run "
                           f"`{SIGNIN_COMMAND}` again.", "signin")
    if loop.error_code == "access_denied":
        A.save(ask_consent=True)
        raise E.declined()
    if loop.error or not loop.code:
        raise ChatGPTError(f"ChatGPT: the sign-in failed: {loop.error or 'no code came back'} -- run "
                           f"`{SIGNIN_COMMAND}` again.", "signin")
    client_id = _callback_client(loop, saved)
    try:
        tokens = _exchange(client_id, loop.code, verifier, loop.redirect_uri)
    except ChatGPTError as e:
        if e.kind == "client":  # its line says the next sign-in registers a new client: the refused one goes
            A.signed_out(forget_client=True)
        raise
    subject = _checked_subject(tokens, client_id, nonce)
    if saved and acct.get("subject") and subject != acct.get("subject"):
        raise ChatGPTError("ChatGPT: this sign-in is for another ChatGPT account than the one Halo's client belongs "
                           f"to, so it was not used -- `halo chatgpt signout --forget`, then `{SIGNIN_COMMAND}`.",
                           "signin")
    scopes = str(tokens.get("scope") or "").split()
    if PLAN_SCOPE not in scopes:
        A.save(client_id=client_id, subject=subject, ask_consent=True)
        raise E.declined()
    entry = T.remember(tokens)
    return A.note_signin(client_id=client_id, subject=subject, scopes=scopes, expires_at=entry["expires_at"])
