"""tests.helpers.mock_chatgpt -- a loopback stand-in for OpenAI's "Sign in with ChatGPT" program (Halo 3.6.0.51):
the sign-in host (discovery, key set, authorize, token, revoke) and the API root (/v1/models, /v1/responses).
RUN ONLY AGAINST A STAND-IN: nothing here is OpenAI, no real account, no real token.

    with MockChatGPT() as m:
        os.environ.update(m.env())          # HALO_CHATGPT_ISSUER / HALO_CHATGPT_API_URL
        m.scenario["responses"] = "401"     # one-shot failure modes, see the handlers

What it checks, per OpenAI's pages for open-source apps (read 2027-01-01):
  authorize   client_id (dynamic_agent_client + agent_name_hint the first time, the issued id after, no hint then),
              ext_agent_host_id as urn:uuid, response_type=code, redirect_uri exactly http://127.0.0.1:<port>/auth/callback,
              the plan scopes, resource, state, nonce, S256 challenge; redirects (302) with code, scope, state, client_id
  token       authorization_code: the issued client id, the code's verifier (S256), the same redirect_uri and
              resource; answers access + refresh + an RS256-signed ID token (the nonce, aud = the client id)
              refresh_token: the issued client id, resource, no scope; rotates (a spent one answers
              refresh_token_reused)
  revoke      token + token_type_hint + client_id -> an empty 200
  models      a bearer it issued -> {"models": [...]} with one hidden model
  responses   a bearer it issued (else 401 {"detail"}), store false, stream true, input a list, none of the fields the
              route rejects (else 400 subscription_sharing_unsupported_capability naming the param); tools only as
              namespaces, never flat, and a replayed function_call with its namespace (_tool_problems); streams a tool
              call (with its namespace) when tools are offered and no tool result came back yet, else text
The signing key is made at run time from two random primes (no key is stored in the tree).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

from halo_harness.http_bind import HTTPServer

CLIENT_ID_PREFIX = "oaiapp_" + "standin"
SUBJECT = "user-" + "standin-1"
KID = "standin-key-1"
REJECTED = ("background", "conversation", "max_output_tokens", "max_tool_calls", "metadata", "moderation",
            "multi_agent", "prompt", "prompt_cache_retention", "safety_identifier", "temperature", "top_logprobs",
            "top_p", "truncation", "user", "previous_response_id")
_REDIRECT = re.compile(r"^http://127\.0\.0\.1:\d{1,5}/auth/callback$")
_KEY: dict = {}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _is_probable_prime(n: int) -> bool:
    if n < 4:
        return n in (2, 3)
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d, r = d // 2, r + 1
    for _ in range(24):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits: int) -> int:
    while True:
        c = secrets.randbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if _is_probable_prime(c):
            return c


def test_key() -> dict:
    """{n, e, d} of a 2048-bit RSA key made once per process from random primes."""
    if not _KEY:
        e = 65537
        while True:
            p, q = _prime(1024), _prime(1024)
            phi = (p - 1) * (q - 1)
            if p != q and phi % e and (p * q).bit_length() == 2048:
                break
        _KEY.update(n=p * q, e=e, d=pow(e, -1, phi))
    return _KEY


def small_key(bits: int = 1024) -> dict:
    """{n, e, d} of a real RSA key of `bits` bits (two random primes of half that size): one that signs correctly
    and is too short for Halo (providers/chatgpt_jwt.MIN_BITS)."""
    e = 65537
    while True:
        p, q = _prime(bits // 2), _prime(bits // 2)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e and (p * q).bit_length() == bits:
            return {"n": p * q, "e": e, "d": pow(e, -1, phi)}


def jwk(key: dict, kid: str = KID) -> dict:
    n, e = key["n"], key["e"]
    return {"kty": "RSA", "kid": kid, "alg": "RS256", "use": "sig",
            "n": _b64(n.to_bytes((n.bit_length() + 7) // 8, "big")), "e": _b64(e.to_bytes(3, "big"))}


def sign(claims: dict, key: dict, *, kid: str = KID, alg: str = "RS256") -> str:
    """An RS256 JWT over `claims` (EMSA-PKCS1-v1_5 with SHA-256, then m^d mod n)."""
    head = _b64(json.dumps({"alg": alg, "kid": kid, "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims).encode())
    k = (key["n"].bit_length() + 7) // 8
    info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(f"{head}.{body}".encode()).digest()
    block = b"\x00\x01" + b"\xff" * (k - len(info) - 3) + b"\x00" + info
    sig = pow(int.from_bytes(block, "big"), key["d"], key["n"]).to_bytes(k, "big")
    return f"{head}.{body}.{_b64(sig)}"


def pkce_ok(verifier: str, challenge: str) -> bool:
    return _b64(hashlib.sha256((verifier or "").encode("ascii")).digest()) == challenge


_TOOL_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")


def _tool_problems(body: dict) -> list:
    """The route's "Supported tools" (OpenAI's preview limits): function tools grouped in namespaces, in the shape of
    the function-calling guide's "Defining namespaces" (type, name, description, tools of at least one function). A
    flat top-level function tool is refused here. A replayed function_call must name a namespace the request sent."""
    tools = body.get("tools")
    if tools is None:
        return []
    if not isinstance(tools, list) or not tools:
        return ["tools"]
    spaces: set = set()
    for t in tools:
        inner = t.get("tools") if isinstance(t, dict) else None
        if (not isinstance(t, dict) or t.get("type") != "namespace" or not _TOOL_NAME.match(str(t.get("name") or ""))
                or not str(t.get("description") or "").strip() or not isinstance(inner, list) or not inner):
            return ["tools"]
        for f in inner:
            if not isinstance(f, dict) or f.get("type") != "function" or not _TOOL_NAME.match(str(f.get("name") or "")):
                return ["tools.tools"]
        spaces.add(t["name"])
    for i in body.get("input") or []:
        if isinstance(i, dict) and i.get("type") == "function_call" and i.get("namespace") not in spaces:
            return ["input.function_call.namespace"]
    return []


class _Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):  # a client that closed early is no failure of the stand-in
        pass


class MockChatGPT:
    def __init__(self) -> None:
        self.key = test_key()
        self.codes: dict = {}       # code -> {challenge, redirect_uri, client_id, nonce, scope}
        self.access: set = set()
        self.refresh: dict = {}     # refresh token -> client id
        self.spent: set = set()
        self.revoked: list = []
        self.clients: list = []     # client ids issued
        self.scenario: dict = {}    # endpoint -> failure mode (consumed once unless it ends with "!")
        self.requests: list = []    # (method, path, headers, form or JSON body)
        self.n = 0
        self.lock = threading.Lock()
        self.server = _Server(("127.0.0.1", 0), self._handler())
        self.port = self.server.server_address[1]
        self.issuer = f"http://127.0.0.1:{self.port}"
        self.models = [{"slug": "gpt-standin-1", "display_name": "Stand-in One", "visibility": "list",
                        "context_window": 200000},
                       {"slug": "gpt-standin-hidden", "display_name": "Hidden", "visibility": "hide"},
                       {"slug": "gpt-standin-2", "display_name": "Stand-in Two", "visibility": "list"}]

    def env(self) -> dict:
        return {"HALO_CHATGPT_ISSUER": self.issuer, "HALO_CHATGPT_API_URL": f"{self.issuer}/v1"}

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def take(self, endpoint: str) -> str:
        mode = self.scenario.get(endpoint, "")
        if mode and not mode.endswith("!"):
            self.scenario.pop(endpoint, None)
        return mode.rstrip("!")

    def _next(self, kind: str) -> str:
        with self.lock:
            self.n += 1
            return f"{kind}-{self.n}-" + secrets.token_hex(4)

    def calls(self, path_part: str) -> list:
        return [r for r in self.requests if path_part in r[1]]

    def _tokens(self, client_id: str, nonce: str, scope: str) -> dict:
        at, rt = self._next("at"), self._next("rt")
        self.access.add(at)
        self.refresh[rt] = client_id
        out = {"access_token": at, "refresh_token": rt, "token_type": "Bearer", "expires_in": 3600, "scope": scope,
               "earliest_refresh_at": int(time.time()) + 60}
        if nonce is not None:
            now = int(time.time())
            claims = {"iss": self.issuer, "aud": client_id, "sub": SUBJECT, "iat": now, "exp": now + 600,
                      "nonce": nonce, "sid": "sid-" + "standin"}
            if self.take("id_token") == "bad_sig":
                claims["sub"] = "someone-else"
                tok = sign(claims, self.key)
                head, body, sig = tok.split(".")
                out["id_token"] = f"{head}.{_b64(json.dumps({**claims, 'sub': SUBJECT}).encode())}.{sig}"
            else:
                out["id_token"] = sign(claims, self.key)
        return out

    def _handler(self):
        mock = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _send(self, status, obj=None, headers=None, raw=None):
                data = raw if raw is not None else (b"" if obj is None else json.dumps(obj).encode("utf-8"))
                self.send_response(status)
                if obj is not None:
                    self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _raw(self) -> bytes:
                n = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(n) if n else b""

            def _bearer(self) -> str:
                auth = self.headers.get("Authorization") or ""
                return auth[7:] if auth.startswith("Bearer ") else ""

            def do_GET(self):  # noqa: N802
                u = urllib.parse.urlparse(self.path)
                qs = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                mock.requests.append(("GET", u.path, dict(self.headers.items()), qs))
                if u.path == "/.well-known/openid-configuration":
                    return self._send(200, {"issuer": mock.issuer, "jwks_uri": f"{mock.issuer}/.well-known/jwks.json",
                                            "authorization_endpoint": f"{mock.issuer}/api/accounts/authorize",
                                            "token_endpoint": f"{mock.issuer}/api/accounts/oauth/token",
                                            "revocation_endpoint": f"{mock.issuer}/api/accounts/oauth/revoke"})
                if u.path == "/.well-known/jwks.json":
                    return self._send(200, {"keys": [jwk(mock.key)]})
                if u.path == "/api/accounts/authorize":
                    return self._authorize(qs)
                if u.path == "/v1/models":
                    if mock.take("models") == "401" or self._bearer() not in mock.access:
                        return self._send(401, {"detail": "not accepted"})
                    return self._send(200, {"models": mock.models})
                return self._send(404, {"detail": "no such path"})

            def _authorize(self, qs):
                problems = []
                cid = qs.get("client_id", "")
                first = cid == "dynamic_agent_client"
                if first and qs.get("agent_name_hint") != "Halo Harness":
                    problems.append("agent_name_hint")
                if not first and ("agent_name_hint" in qs or cid not in mock.clients):
                    problems.append("client_id")
                if not re.match(r"^urn:uuid:[0-9a-f-]{36}$", qs.get("ext_agent_host_id", "")):
                    problems.append("ext_agent_host_id")
                if qs.get("response_type") != "code":
                    problems.append("response_type")
                if not _REDIRECT.match(qs.get("redirect_uri", "")):
                    problems.append("redirect_uri")
                scopes = qs.get("scope", "").split()
                # the sign-in table's whole scope row (identity, then plan usage)
                for s in ("openid", "profile", "email", "offline_access", "resource.invoke",
                          "chatgpt.tokens.use.direct"):
                    if s not in scopes:
                        problems.append("scope")
                if qs.get("resource") != "https://api.openai.com/v1":
                    problems.append("resource")
                if qs.get("code_challenge_method") != "S256" or len(qs.get("code_challenge", "")) != 43:
                    problems.append("code_challenge")
                if not qs.get("state") or not qs.get("nonce"):
                    problems.append("state/nonce")
                if problems:
                    return self._send(400, {"error": "invalid_request", "error_description": ",".join(problems)})
                mode = mock.take("authorize")
                redirect = qs["redirect_uri"]
                if mode == "deny":
                    q = {"error": "access_denied", "state": qs["state"]}
                else:
                    issued = cid
                    if first:
                        issued = f"{CLIENT_ID_PREFIX}{len(mock.clients) + 1}"
                        mock.clients.append(issued)
                    granted = " ".join(s for s in scopes if mode != "no_plan" or s != "chatgpt.tokens.use.direct")
                    code = mock._next("code")
                    mock.codes[code] = {"challenge": qs["code_challenge"], "redirect_uri": redirect,
                                        "client_id": issued, "nonce": qs["nonce"], "scope": granted}
                    q = {"code": code, "scope": granted,
                         "state": "not-the-state" if mode == "bad_state" else qs["state"]}
                    if first or mode == "other_client":
                        q["client_id"] = issued if mode != "other_client" else CLIENT_ID_PREFIX + "other"
                    if mode == "no_client":
                        q.pop("client_id", None)
                return self._send(302, None, {"Location": redirect + "?" + urllib.parse.urlencode(q)})

            def do_POST(self):  # noqa: N802
                u = urllib.parse.urlparse(self.path)
                raw = self._raw()
                if u.path.startswith("/api/"):
                    form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("ascii")).items()}
                    mock.requests.append(("POST", u.path, dict(self.headers.items()), form))
                    if u.path == "/api/accounts/oauth/token":
                        return self._token(form)
                    if u.path == "/api/accounts/oauth/revoke":
                        if mock.take("revoke") == "500":
                            return self._send(500, {"error": "server_error"})
                        if form.get("token_type_hint") != "refresh_token" or not form.get("client_id"):
                            return self._send(400, {"error": "invalid_request"})
                        mock.revoked.append(form.get("token"))
                        mock.refresh.pop(form.get("token"), None)
                        return self._send(200, None)
                if u.path == "/v1/responses":
                    try:
                        body = json.loads(raw or b"{}")
                    except ValueError:
                        body = {}
                    mock.requests.append(("POST", u.path, dict(self.headers.items()), body))
                    return self._responses(body)
                return self._send(404, {"detail": "no such path"})

            def _token(self, form):
                grant = form.get("grant_type")
                mode = mock.take("token")
                if mode == "500":
                    return self._send(500, {"error": "server_error"})
                if mode == "client":  # OpenAI no longer takes the client
                    return self._send(401, {"error": "invalid_client", "error_description": "unknown client"})
                if form.get("resource") != "https://api.openai.com/v1":
                    return self._send(400, {"error": "invalid_target"})
                if grant == "authorization_code":
                    c = mock.codes.pop(form.get("code", ""), None)
                    if (c is None or form.get("client_id") != c["client_id"]
                            or form.get("redirect_uri") != c["redirect_uri"]
                            or not pkce_ok(form.get("code_verifier", ""), c["challenge"])):
                        return self._send(400, {"error": "invalid_grant", "error_description": "bad code"})
                    return self._send(200, mock._tokens(c["client_id"], c["nonce"], c["scope"]))
                if grant == "refresh_token":
                    rt = form.get("refresh_token", "")
                    if "scope" in form:
                        return self._send(400, {"error": "invalid_request", "error_description": "scope"})
                    mode = mock.take("refresh")
                    if mode.startswith("invalid-after-"):  # N refreshes pass, then every one is refused
                        left = int(mode.rsplit("-", 1)[1])
                        mock.scenario["refresh"] = f"invalid-after-{left - 1}" if left > 1 else "invalid!"
                        mode = ""
                    if mode == "odd":  # an answer with a code OpenAI's list does not name
                        return self._send(400, {"error": "something_else", "error_description": "not listed"})
                    if mode == "detail":  # a {detail} body, as before the stream
                        return self._send(403, {"detail": "Temporarily not accepted."})
                    if mode == "invalid" or rt in mock.spent:
                        return self._send(400, {"error": "refresh_token_reused" if rt in mock.spent else
                                                "invalid_grant", "error_description": "refresh token not usable"})
                    if mock.refresh.get(rt) != form.get("client_id"):
                        return self._send(400, {"error": "invalid_grant", "error_description": "unknown token"})
                    mock.refresh.pop(rt)
                    mock.spent.add(rt)
                    out = mock._tokens(form["client_id"], None, "openid offline_access resource.invoke "
                                                                 "chatgpt.tokens.use.direct")
                    return self._send(200, out)
                return self._send(400, {"error": "unsupported_grant_type"})

            def _responses(self, body):
                mode = mock.take("responses")
                if mode == "401" or self._bearer() not in mock.access:
                    return self._send(401, {"detail": "The sign-in was not accepted."})
                if mode == "429":
                    return self._send(429, {"error": {"code": "subscription_sharing_usage_limit_exceeded",
                                                      "message": "You have reached your usage limit.",
                                                      "type": "usage_limit"}})
                bad = [k for k in REJECTED if k in body]
                if body.get("store") is not False or body.get("stream") is not True or not isinstance(
                        body.get("input"), list):
                    bad.append("store/stream/input")
                if any(isinstance(i, dict) and i.get("type") == "message" and i.get("role") == "system"
                       for i in body.get("input") or []):
                    bad.append("input.system")
                bad += _tool_problems(body)
                if bad:
                    return self._send(400, {"error": {"code": "subscription_sharing_unsupported_capability",
                                                      "message": "Unsupported parameter.", "param": bad[0]}})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                events = []
                if mode == "failed":
                    events = [{"type": "response.failed", "response": {"error": {
                        "code": "subscription_sharing_usage_limit_exceeded", "message": "Usage limit reached."}}}]
                elif body.get("tools") and not any(i.get("type") == "function_call_output" for i in body["input"]):
                    space = body["tools"][0]
                    name = (mock.scenario.get("tool_name") or space["tools"][0].get("name")).rstrip("!")
                    args = json.dumps(mock.scenario.get("tool_args") or {})
                    item = {"type": "function_call", "id": "fc1", "call_id": "call1", "name": name,
                            "namespace": space["name"], "arguments": args}
                    events = [{"type": "response.output_item.added", "output_index": 0, "item": {**item, "arguments": ""}},
                              {"type": "response.function_call_arguments.done", "item_id": "fc1", "output_index": 0,
                               "arguments": args},
                              {"type": "response.output_item.done", "output_index": 0, "item": item}]
                else:
                    item = {"type": "message", "id": "m1", "role": "assistant", "content": []}
                    events = [{"type": "response.output_item.added", "output_index": 0, "item": item},
                              {"type": "response.output_text.delta", "item_id": "m1", "output_index": 0,
                               "delta": "plan-pong"},
                              {"type": "response.output_item.done", "output_index": 0,
                               "item": {**item, "content": [{"type": "output_text", "text": "plan-pong"}]}}]
                if mode != "failed":
                    events.append({"type": "response.completed", "response": {
                        "id": "r1", "status": "completed", "usage": {"input_tokens": 12, "output_tokens": 3}}})
                for ev in events:
                    self.wfile.write(f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n".encode("utf-8"))
                self.wfile.flush()
                self.close_connection = True

        return H
