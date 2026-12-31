"""halo_harness.mcp.oauth -- `halo mcp login`/`logout`: a generic OAuth 2.0
authorization-code (+ PKCE) flow for a remote (http/sse) MCP server (Halo
2.0.1 gap-list brief, W4b item 2). Vendor-neutral by design: no particular
provider is named anywhere in this module -- the flow is driven entirely by
the target server's own `oauth` config block (`mcp add --client-id ...
--client-secret ... --callback-port ...`, already parsed into
`McpServerConfig.oauth` by `mcp.manager.parse_server`) or, when that names
no explicit endpoints, OAuth 2.0 Authorization Server Metadata discovery
(RFC 8414, `<origin>/.well-known/oauth-authorization-server`). Tested only
against a fake local OAuth server (tests/helpers/fake_oauth_server.py) --
see docs/COMMANDS.md for exactly what was verified and what was not.

Tokens are stored under `~/.halo/mcp/oauth/<server-name>.json` -- NEVER in
any of Claude Code's own files.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import webbrowser
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlparse
from urllib.request import Request, urlopen

from halo_harness.config.paths import bridge_home
from halo_harness.mcp.errtext import scrub_error_text  # 3.6.0.48: every error line it makes
from halo_harness.http_bind import HTTPServer  # 3.6.0.0: binds without a reverse name lookup

DEFAULT_CALLBACK_TIMEOUT_S = 120.0


def oauth_dir() -> Path:
    return bridge_home() / "mcp" / "oauth"


def token_path(server_name: str) -> Path:
    safe = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in server_name) or "server"
    return oauth_dir() / f"{safe}.json"


def load_tokens(server_name: str) -> Optional[dict]:
    try:
        data = json.loads(token_path(server_name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def save_tokens(server_name: str, tokens: dict) -> Path:
    path = token_path(server_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    # review finding 26: an OAuth access/refresh token pair used to land
    # under the default umask (0644 on a typical Linux box) -- readable by
    # every other local user. `os.name != "nt"` guard (and best-effort,
    # like `providers/config.py::ensure_token`'s own identical pattern) --
    # Windows has no POSIX mode bits to set here, and `os.chmod` there can
    # only toggle the read-only attribute, which this would rather not
    # touch at all.
    if os.name != "nt":
        try:
            os.chmod(path.parent, 0o700)
        except OSError:
            pass
    data = dict(tokens)
    data["saved_at"] = time.time()
    from halo_harness.privateio import write_private_atomic  # finding 20: 0600 from birth
    write_private_atomic(path, json.dumps(data, indent=2, ensure_ascii=False))
    return path


def clear_tokens(server_name: str) -> bool:
    try:
        token_path(server_name).unlink()
        return True
    except OSError:
        return False


def _pkce_pair() -> "tuple[str, str]":
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def endpoint_error(url: object, label: str) -> Optional[str]:
    """2.0.10 round 3 (finding 8): an OAuth endpoint -- from the config or
    from a server's own metadata -- is accepted only as `https`, or `http`
    on a loopback host (a local dev server); anything else (`file:`, a
    custom scheme, a bare path, plaintext http to a remote host, control
    characters) reaches neither `webbrowser.open` nor a token POST."""
    if not isinstance(url, str) or not url:
        return f"{label} is missing"
    if any(ord(c) <= 0x20 or ord(c) == 0x7F for c in url):
        return f"{label} has whitespace or control characters"
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
    except ValueError:
        return f"{label} is not a valid URL"
    if parsed.scheme == "https" and host:
        return None
    if parsed.scheme == "http" and host in _LOOPBACK_HOSTS:
        return None
    return f"{label} must be an https URL (or http on localhost), got scheme {parsed.scheme or 'none'!r}"


def _validated_endpoints(auth_ep: object, token_ep: object, *, need_auth: bool = True) -> "Optional[str]":
    if need_auth and auth_ep:
        bad = endpoint_error(auth_ep, "authorization_endpoint")
        if bad:
            return bad
    if token_ep:
        return endpoint_error(token_ep, "token_endpoint")
    return None


def discover_endpoints(server_url: str, oauth_cfg: dict, *,
                        timeout: float = 10.0) -> "tuple[Optional[str], Optional[str], Optional[str]]":
    """`(authorization_endpoint, token_endpoint, error)` -- explicit
    `oauth.authorization_endpoint`/`oauth.token_endpoint` win outright;
    else RFC 8414 metadata discovery, generic (no vendor ever named)."""
    auth_ep, token_ep = oauth_cfg.get("authorization_endpoint"), oauth_cfg.get("token_endpoint")
    if auth_ep and token_ep:
        bad = _validated_endpoints(auth_ep, token_ep)
        return (None, None, bad) if bad else (auth_ep, token_ep, None)
    from halo_harness.mcp.doctor_probe import mask_url
    from halo_harness.mcp.errtext import scrub_error_text
    # 3.6.0.48 (code scan alerts 44/46): the discovery address is built from the host and the port only, never the
    # url's userinfo (`https://<token>@host/mcp`), and every address in these texts is shown through the cut; an
    # address that cannot be read gives one masked line, never a traceback (`run_login` never raises).
    try:
        parsed = urlparse(server_url or "")
        host, port = parsed.hostname, parsed.port
    except ValueError:
        return auth_ep, token_ep, f"could not read the server URL {mask_url(server_url)} to discover OAuth endpoints from"
    if not parsed.scheme or not parsed.netloc:
        return auth_ep, token_ep, "no server URL to discover OAuth endpoints from"
    if not host:
        return auth_ep, token_ep, f"could not read the server URL {mask_url(server_url)} to discover OAuth endpoints from"
    netloc = (f"[{host}]" if ":" in host else host) + (f":{port}" if port else "")
    metadata_url = urljoin(f"{parsed.scheme}://{netloc}", "/.well-known/oauth-authorization-server")
    try:
        with urlopen(Request(metadata_url, headers={"Accept": "application/json"}), timeout=timeout) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001 -- URLError, HTTPError, http.client.InvalidURL, OverflowError, ...
        return auth_ep, token_ep, (f"could not discover OAuth endpoints at {mask_url(metadata_url)}: "
                                   f"{scrub_error_text(f'{type(e).__name__}: {e}')}")
    if not isinstance(meta, dict):
        return auth_ep, token_ep, f"OAuth metadata at {mask_url(metadata_url)} is not a JSON object"
    auth_ep = auth_ep or meta.get("authorization_endpoint")
    token_ep = token_ep or meta.get("token_endpoint")
    bad = _validated_endpoints(auth_ep, token_ep)
    if bad:
        return None, None, f"OAuth metadata at {mask_url(metadata_url)} rejected: {scrub_error_text(bad)}"
    return auth_ep, token_ep, None


class _CallbackResult:
    def __init__(self) -> None:
        self.code: Optional[str] = None
        self.state: Optional[str] = None
        self.error: Optional[str] = None
        self.event = threading.Event()


def _make_handler(result: _CallbackResult):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            # P2 tail: `HTTPServer.handle_request()` serves exactly ONE
            # request, on ANY path -- a browser's own incidental request
            # (a favicon fetch, an http->https upgrade probe, anything
            # that happens to reach this ephemeral port before the real
            # `/callback` redirect does) used to consume that one slot, so
            # the genuine callback never got served at all and the
            # caller's own poll loop just timed out. A request for any
            # other path gets a plain 404 and never sets `result.event`,
            # so `_serve_until_matched`'s own loop below keeps waiting for
            # the real one.
            if urlparse(self.path).path != "/callback":
                body = b"not found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            qs = parse_qs(urlparse(self.path).query)
            result.code = (qs.get("code") or [None])[0]
            result.state = (qs.get("state") or [None])[0]
            result.error = (qs.get("error_description") or qs.get("error") or [None])[0]
            body = (b"halo: authorization received, you can close this tab." if result.code
                    else b"halo: authorization failed -- check the halo terminal.")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            result.event.set()

        def log_message(self, *args) -> None:  # silence BaseHTTPRequestHandler's default stderr logging
            pass

    return Handler


def _serve_until_matched(httpd: HTTPServer, result: _CallbackResult, deadline: float) -> None:
    """Background-thread target for `run_authorization_flow`'s callback
    server: loops `handle_request()` (each call serves exactly one
    request) until the real `/callback` request sets `result.event`, the
    caller's own `deadline` passes, or the socket is closed out from
    under it (`server_close()`, once the caller's own poll loop below
    gives up) -- any of which cleanly ends this thread. `httpd.timeout`
    bounds each individual `handle_request()` call so a quiet port
    doesn't block this loop past `deadline`/a closed socket forever."""
    httpd.timeout = 0.5
    while not result.event.is_set() and time.monotonic() < deadline:
        try:
            httpd.handle_request()
        except (OSError, ValueError):  # ValueError: the socket was closed under it (fd -1), as on a cancel
            return


_KNOWN_ANSWER_KEYS = frozenset((
    "access_token", "token_type", "expires_in", "expires_at", "refresh_token", "refresh_token_expires_in", "scope",
    "id_token", "issued_token_type", "error", "error_description", "error_uri", "token_endpoint", "state",
    "ok", "authed_user", "team", "enterprise", "bot_user_id", "app_id"))  # the nested answer of Slack's oauth.v2.access


def _answer_shape(tokens: object) -> str:
    """3.6.0.46 (code scan alerts 44/46): what a token answer with no top-level access_token holds, for its error
    line -- its OAuth error fields and its key names, never a value (a nested or a refresh-only answer holds a token,
    and `halo mcp login` prints this line)."""
    if not isinstance(tokens, dict):
        return f"a JSON {type(tokens).__name__}, not an object"
    from halo_harness.mcp.errtext import scrub_error_text
    # 3.6.0.48 (EF-M4): a key is a server's to write and may itself be a token: only the key names of a token
    # answer RFC 6749/7591/8693 and OpenID Connect use are named, the others counted; the error fields scrubbed.
    said = [f"{k}={scrub_error_text(tokens[k][:200])}" for k in ("error", "error_description")
            if isinstance(tokens.get(k), str)]
    named = sorted(str(k) for k in tokens if isinstance(k, str) and k in _KNOWN_ANSWER_KEYS)
    others = len(tokens) - len(named)
    keys = ", ".join(named + ([f"{others} other key{'s' if others != 1 else ''}"] if others else [])) or "none"
    return "; ".join(said + [f"keys: {keys}"])


def run_authorization_flow(*, server_name: str, server_url: str, oauth_cfg: dict,
                            callback_timeout: float = DEFAULT_CALLBACK_TIMEOUT_S,
                            open_browser: bool = True,
                            print_fn: Callable[[str], None] = print,
                            abort: "Optional[threading.Event]" = None) -> "tuple[Optional[dict], Optional[str]]":
    """`(tokens_or_None, error_or_None)` -- the full authorization-code (+
    PKCE) round trip against whatever endpoints `discover_endpoints`
    resolves. Blocks (bounded by `callback_timeout`, or until `abort` is
    set -- 2.0.2 review finding 14) waiting for the local callback; never
    raises."""
    auth_ep, token_ep, err = discover_endpoints(server_url, oauth_cfg)
    if err:
        return None, err
    if not auth_ep or not token_ep:
        return None, "no authorization/token endpoint configured or discoverable for this server"

    result = _CallbackResult()
    state = secrets.token_urlsafe(16)
    verifier, challenge = _pkce_pair()
    try:
        httpd = HTTPServer(("127.0.0.1", int(oauth_cfg.get("callback_port") or 0)), _make_handler(result))
    except OSError as e:
        return None, f"could not open a local callback port: {e}"
    redirect_uri = f"http://127.0.0.1:{httpd.server_address[1]}/callback"

    client_id = oauth_cfg.get("client_id") or "halo-mcp-client"
    params = {"response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri, "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    if oauth_cfg.get("scope"):
        params["scope"] = oauth_cfg["scope"]
    authorize_url = f"{auth_ep}{'&' if '?' in auth_ep else '?'}{urlencode(params)}"

    print_fn(f"halo mcp login {server_name}: open this URL to authorize (it may open automatically):")
    print_fn(f"  {authorize_url}")
    if open_browser:
        try:  # 3.6.0.0 R10: the person's browser, never Halo's child (no marker, out of the kill group)
            from halo_harness.closing import open_url
            open_url(authorize_url)
        except Exception:
            pass

    # 2.0.2 review finding 14 (major): a single `result.event.wait(timeout
    # =callback_timeout)` had no way to react to `abort` at all -- Esc on
    # the TUI's own McpStatus dialog (`action_cancel`) only ever set the
    # dialog's own `_busy_abort` Event, which nothing downstream of here
    # ever read, so the worker (and the dialog's "Cancelling..." hint)
    # stayed stuck until the full 120s timeout elapsed either way. Short
    # polls instead, so an `abort` set mid-wait is noticed within ~0.2s.
    deadline = time.monotonic() + callback_timeout
    threading.Thread(target=_serve_until_matched, args=(httpd, result, deadline),
                      daemon=True, name=f"halo-oauth-{server_name}").start()
    got = False
    while time.monotonic() < deadline:
        if abort is not None and abort.is_set():
            break
        if result.event.wait(timeout=0.2):
            got = True
            break
    try:
        httpd.server_close()
    except OSError:
        pass
    if not got:
        if abort is not None and abort.is_set():
            return None, "login cancelled"
        return None, f"timed out after {callback_timeout:.0f}s waiting for the browser redirect"
    if result.error:
        return None, f"authorization failed: {scrub_error_text(result.error)}"
    if not result.code or result.state != state:
        return None, "no authorization code received, or the state did not match (possible CSRF)"

    token_body = {"grant_type": "authorization_code", "code": result.code, "redirect_uri": redirect_uri,
                  "client_id": client_id, "code_verifier": verifier}
    if oauth_cfg.get("client_secret"):
        token_body["client_secret"] = oauth_cfg["client_secret"]
    try:
        req = Request(token_ep, data=urlencode(token_body).encode("ascii"),
                      headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
        with urlopen(req, timeout=15.0) as resp:
            tokens = json.loads(resp.read().decode("utf-8"))
    except (URLError, HTTPError, HTTPException, ValueError, TimeoutError) as e:
        return None, f"token exchange failed: {scrub_error_text(f'{type(e).__name__}: {e}')}"
    if not isinstance(tokens, dict) or not tokens.get("access_token"):
        return None, f"token endpoint did not return an access_token: {_answer_shape(tokens)}"
    # finding 8: pin the endpoint the code was exchanged at; a refresh uses
    # this one instead of re-discovering (a server whose metadata changes
    # later never receives the stored refresh_token / client_secret).
    tokens["token_endpoint"] = token_ep
    return tokens, None


def refresh_tokens(server_name: str, stored: dict, *, oauth_cfg: dict,
                    server_url: str = "") -> "tuple[Optional[dict], Optional[str]]":
    """finding 13 (W6a): `grant_type=refresh_token` against the SAME token
    endpoint `run_authorization_flow` uses -- `(new_tokens_or_None,
    error_or_None)`, saving the new tokens on success (same file
    `load_tokens` reads back). `None`, "no refresh_token on file" when
    `stored` (whatever `load_tokens(server_name)` returned) has none --
    a server that never issued one needs a full `halo mcp login` instead,
    never a silent no-op. Never raises."""
    refresh_token = stored.get("refresh_token") if isinstance(stored, dict) else None
    if not refresh_token:
        return None, "no refresh_token on file for this server"
    pinned = stored.get("token_endpoint") if isinstance(stored, dict) else None
    if oauth_cfg.get("token_endpoint"):
        token_ep, err = oauth_cfg["token_endpoint"], _validated_endpoints(None, oauth_cfg["token_endpoint"])
    elif pinned:
        token_ep, err = pinned, _validated_endpoints(None, pinned)
    else:
        _auth_ep, token_ep, err = discover_endpoints(server_url, oauth_cfg)
    if err:
        return None, err
    if not token_ep:
        return None, "no token endpoint configured or discoverable for this server"
    client_id = oauth_cfg.get("client_id") or "halo-mcp-client"
    body = {"grant_type": "refresh_token", "refresh_token": refresh_token, "client_id": client_id}
    if oauth_cfg.get("client_secret"):
        body["client_secret"] = oauth_cfg["client_secret"]
    try:
        req = Request(token_ep, data=urlencode(body).encode("ascii"),
                      headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
        with urlopen(req, timeout=15.0) as resp:
            tokens = json.loads(resp.read().decode("utf-8"))
    except (URLError, HTTPError, HTTPException, ValueError, TimeoutError) as e:
        return None, f"token refresh failed: {scrub_error_text(f'{type(e).__name__}: {e}')}"
    if not isinstance(tokens, dict) or not tokens.get("access_token"):
        return None, f"token endpoint did not return an access_token on refresh: {_answer_shape(tokens)}"
    # A refresh response commonly omits `refresh_token` (the old one stays
    # valid) -- carried over so a LATER refresh still has one to use.
    tokens.setdefault("refresh_token", refresh_token)
    tokens["token_endpoint"] = token_ep
    save_tokens(server_name, tokens)
    return tokens, None
