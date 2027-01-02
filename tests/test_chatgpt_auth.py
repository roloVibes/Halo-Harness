"""tests.test_chatgpt_auth -- Halo 3.6.0.51: "Sign in with ChatGPT" against the stand-in (tests/helpers/mock_chatgpt.py).
RUN ONLY AGAINST A STAND-IN: no real browser, no network, scratch homes only.

The whole browser flow (registration, PKCE, state, nonce, the exact redirect, the ID token's signature), a returning
sign-in, a declined one, refresh before expiry and on a 401, rotation, sign-out with revocation, the env-file line
and the account record, and that no token reaches a log line, the record or an error.
"""
from __future__ import annotations

import json
import logging
import sys
import threading
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.chatgpt_rig import ChatGPTRig, follow
from tests.helpers.mock_chatgpt import CLIENT_ID_PREFIX, SUBJECT, jwk, sign, small_key, test_key
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()


def _qs(url: str) -> dict:
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}


def _answers(url: str) -> bool:
    """Whether something answers at `url`: any HTTP answer counts, a 400 too (the sign-in's listener gives a bare
    request that). False when the connection is refused or nothing answers."""
    import urllib.error
    import urllib.request
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2).close()
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


class _Logs(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


@test
def test_first_signin_registers_and_checks_everything(ctx: Ctx):
    logs = _Logs()
    logging.getLogger().addHandler(logs)
    logging.getLogger().setLevel(logging.DEBUG)
    try:
        with ChatGPTRig() as r:
            acct = r.signin()
            q = _qs(r.opened[0])
            ctx.check("the first sign-in registers through dynamic_agent_client", q.get("client_id") == "dynamic_agent_client")
            ctx.check("with the app's own name", q.get("agent_name_hint") == "Halo Harness")
            ctx.check("the host id is a urn:uuid", q.get("ext_agent_host_id", "").startswith("urn:uuid:"))
            ctx.check(f"the documented scope set, got {q.get('scope')!r}",
                      q.get("scope") == "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct")
            ctx.check("the redirect is 127.0.0.1 with /auth/callback",
                      q.get("redirect_uri", "").startswith("http://127.0.0.1:")
                      and q.get("redirect_uri", "").endswith("/auth/callback"))
            ctx.check("S256", q.get("code_challenge_method") == "S256")
            ctx.check("the resource is the API", q.get("resource") == "https://api.openai.com/v1")
            ctx.check("no prompt on a first sign-in", "prompt" not in q)
            ctx.check("the issued client is kept", acct.get("client_id") == f"{CLIENT_ID_PREFIX}1")
            ctx.check("the subject is kept", acct.get("subject") == SUBJECT)
            ctx.check("the host id is kept", acct.get("host_id") == q.get("ext_agent_host_id"))
            ex = [c for c in r.mock.calls("/oauth/token") if c[3].get("grant_type") == "authorization_code"][0][3]
            ctx.check("the exchange uses the issued client id", ex.get("client_id") == f"{CLIENT_ID_PREFIX}1")
            ctx.check("the exchange carries the same redirect", ex.get("redirect_uri") == q.get("redirect_uri"))
            ctx.check("no client secret", "client_secret" not in ex)
            env_text = r.env_file.read_text(encoding="utf-8")
            rt = [t for t in r.mock.refresh][0]
            ctx.check("the env file holds the refresh token line", f"HALO_SECRET_CHATGPT_REFRESH={rt}" in env_text)
            disk = r.every_file_text()
            ctx.check("no token anywhere else on disk", rt not in disk and not any(a in disk for a in r.mock.access))
            rec = json.loads((r.home / ".halo" / "chatgpt" / "account.json").read_text(encoding="utf-8"))
            ctx.check(f"the record holds only its keys, got {sorted(rec)}", set(rec) <= {
                "host_id", "client_id", "subject", "scopes", "signed_in_at", "access_expires_at", "ask_consent",
                "last_error"})
            ctx.check("no id token kept", "id_token" not in json.dumps(rec) and "eyJ" not in json.dumps(rec))
            code = [c for c in r.mock.calls("/oauth/token")][0][3].get("code")
            said = "\n".join(logs.lines)
            ctx.check("no code, verifier or token in a log line",
                      code not in said and rt not in said and ex.get("code_verifier") not in said)
    finally:
        logging.getLogger().removeHandler(logs)


@test
def test_returning_signin_reuses_the_client(ctx: Ctx):
    with ChatGPTRig() as r:
        first = r.signin()
        host = first["host_id"]
        from halo_harness.providers import chatgpt_tokens as T
        T.signout()
        r.opened.clear()
        again = r.signin()
        q = _qs(r.opened[0])
        ctx.check("the saved client id is sent", q.get("client_id") == first["client_id"])
        ctx.check("no agent_name_hint on a returning sign-in", "agent_name_hint" not in q)
        ctx.check("the same host id", q.get("ext_agent_host_id") == host and again["host_id"] == host)
        ctx.check("one client was ever issued", r.mock.clients == [first["client_id"]])


@test
def test_bad_answers_are_refused(ctx: Ctx):
    from halo_harness.providers.chatgpt_net import ChatGPTError
    for mode, words in (("bad_state", "state"), ("deny", "without permission"), ("no_plan", "without permission"),
                        ("no_client", "no client id")):
        # an answer with another state is not the callback: the listener answers 400 (the browser stand-in sees an
        # HTTP error) and the wait runs out, so that mode gets a browser that shrugs and a short wait
        with ChatGPTRig(browser=_follow_any if mode == "bad_state" else None) as r:
            r.mock.scenario["authorize"] = mode
            try:
                r.signin(wait_s=1.0) if mode == "bad_state" else r.signin()
                ctx.check(f"{mode}: refused", False)
            except ChatGPTError as e:
                ctx.check(f"{mode}: the line says why, got {e.line!r}", words in e.line)
            from halo_harness.providers.chatgpt_route import signed_in
            ctx.check(f"{mode}: not signed in after", not signed_in())
            if mode in ("deny", "no_plan"):
                r.opened.clear()
                r.signin()
                ctx.check(f"{mode}: the next sign-in asks for consent again", _qs(r.opened[0]).get("prompt") == "consent")
    with ChatGPTRig() as r:
        r.mock.scenario["id_token"] = "bad_sig"
        try:
            r.signin()
            ctx.check("a forged ID token is refused", False)
        except ChatGPTError as e:
            ctx.check(f"a forged ID token is refused, got {e.line!r}", "did not check out" in e.line)
        ctx.check("nothing was stored", "HALO_SECRET_CHATGPT_REFRESH" not in (
            r.env_file.read_text(encoding="utf-8") if r.env_file.exists() else ""))


def _follow_any(url: str) -> bool:
    """The browser, for an answer the listener refuses: the HTTP error is the browser's own page."""
    import urllib.error
    try:
        return follow(url)
    except urllib.error.HTTPError:
        return True


@test
def test_a_stray_request_does_not_end_the_sign_in(ctx: Ctx):
    """A page or a program on this machine that calls the listener first, with a state of its own, gets a 400 and
    the wait goes on: the real answer still finishes the sign-in. An `iss` that names another host is refused, and
    a key set or revocation endpoint outside the sign-in host is not used."""
    import urllib.error
    import urllib.request
    from halo_harness.providers import chatgpt_auth
    from halo_harness.providers.chatgpt_net import ChatGPTError
    from halo_harness.providers.chatgpt_route import signed_in
    seen = {}

    def browser(url: str) -> bool:
        stray = _qs(url)["redirect_uri"] + "?code=not-a-code&state=not-this-sign-in"
        try:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(stray, timeout=5).read()
            seen["stray"] = 200
        except urllib.error.HTTPError as e:
            seen["stray"] = e.code
        return follow(url)

    with ChatGPTRig(browser=browser) as r:
        got = r.signin()
        ctx.check(f"the stray request got a 400, got {seen.get('stray')}", seen.get("stray") == 400)
        ctx.check("and the real answer still finished the sign-in", bool(got.get("client_id")) and signed_in())
    loop = chatgpt_auth.Loopback(port=0, state="s-1")
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for query in ("", "?state=", "?state=s-2&code=x"):
            try:
                opener.open(loop.redirect_uri + query, timeout=5).read()
                ctx.check(f"{query!r}: refused", False)
            except urllib.error.HTTPError as e:
                ctx.check(f"{query!r}: a 400, got {e.code}", e.code == 400)
        ctx.check("three strays counted, no hit", loop.strays == 3 and loop.hits == 0 and not loop.done.is_set())
        opener.open(loop.redirect_uri + "?state=s-1&code=c-1&iss=https%3A%2F%2Felsewhere.example",
                    timeout=5).read()
        ctx.check("the answer with the state is the hit", loop.wait(2.0) and loop.code == "c-1"
                  and loop.iss == "https://elsewhere.example")
    finally:
        loop.close()

    def other_host(url: str) -> bool:  # the real redirect, with an `iss` that names another host
        class _Stop(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                seen["back"] = newurl
                return None
        try:
            urllib.request.build_opener(urllib.request.ProxyHandler({}), _Stop()).open(url, timeout=10).read()
        except urllib.error.HTTPError:
            pass
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            seen["back"] + "&iss=https%3A%2F%2Felsewhere.example", timeout=5).read()
        return True

    with ChatGPTRig(browser=other_host) as r:
        try:
            r.signin()
            ctx.check("an answer naming another sign-in host is refused", False)
        except ChatGPTError as e:
            ctx.check(f"an answer naming another sign-in host is refused, got {e.line!r}",
                      "another sign-in host" in e.line)
        ctx.check("and nothing was kept", not signed_in())
        ctx.check("an address on the sign-in host is used",
                  chatgpt_auth._on_issuer(r.mock.issuer + "/.well-known/jwks.json"))
        ctx.check("an address on another host is not, https or not",
                  not chatgpt_auth._on_issuer("https://elsewhere.example/keys") and not chatgpt_auth._on_issuer(""))


@test
def test_cancel_and_timeout_close_the_listener(ctx: Ctx):
    from halo_harness.providers import chatgpt_auth
    from halo_harness.providers.chatgpt_net import ChatGPTError
    with ChatGPTRig(browser=lambda url: True) as r:
        import time
        abort = threading.Event()
        seen = {}

        def poke():  # while the sign-in waits: does its listener answer? then cancel
            for _ in range(100):
                if "u" in seen:
                    break
                time.sleep(0.05)
            seen["open"] = _answers(_qs(seen["u"])["redirect_uri"]) if "u" in seen else None
            abort.set()
        threading.Thread(target=poke, daemon=True).start()
        try:
            chatgpt_auth.signin(say=lambda line: None, wait_s=10, abort=abort, on_url=lambda u: seen.update(u=u))
            ctx.check("cancelled", False)
        except ChatGPTError as e:
            ctx.check(f"cancel says so, got {e.line!r}", "cancelled" in e.line)
        redirect = _qs(seen["u"])["redirect_uri"]
        ctx.check(f"while the sign-in waited its listener answered (so the next check can fail), got "
                  f"{seen.get('open')}", seen.get("open") is True)
        ctx.check("the listener is closed after a cancel: nothing answers there", not _answers(redirect))
        try:
            chatgpt_auth.signin(say=lambda line: None, wait_s=0.5)
            ctx.check("timed out", False)
        except ChatGPTError as e:
            ctx.check(f"a timeout says so, got {e.line!r}", "in time" in e.line)


@test
def test_the_listener_never_shares_its_port(ctx: Ctx):
    """SECURITY.md: the sign-in listener never shares a port another program holds. While it listens, a second
    listener on its port (even one asking for SO_REUSEADDR) is refused; and when another listener holds the port it
    asks for, it takes another free port. 127.0.0.1 only; shown on Windows (SO_EXCLUSIVEADDRUSE) and wherever this
    module runs."""
    import socket
    from halo_harness.providers.chatgpt_auth import Loopback
    loop = Loopback(port=0)
    try:
        other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            other.bind(("127.0.0.1", loop.port))
            other.listen(1)
            ctx.check(f"a second listener on {loop.port} is refused while the sign-in listens", False)
        except OSError:
            ctx.check("a second listener on the sign-in's port is refused", True)
        finally:
            other.close()
    finally:
        loop.close()
    held = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # a program that allows sharing, as a lure
    held.bind(("127.0.0.1", 0))
    held.listen(1)
    try:
        taken = held.getsockname()[1]
        loop = Loopback(port=taken)
        try:
            ctx.check(f"the sign-in listener did not bind the held port {taken}, got {loop.port}",
                      loop.port != taken and loop.port > 0)
            ctx.check("its redirect names the port it took", loop.redirect_uri.endswith(f":{loop.port}/auth/callback"))
        finally:
            loop.close()
    finally:
        held.close()


@test
def test_refresh_before_expiry_rotates_and_on_401(ctx: Ctx):
    with ChatGPTRig() as r:
        r.signin()
        from halo_harness.providers import chatgpt_tokens as T
        first = T.access_token()
        ctx.check("a fresh token is served from memory", T.access_token() == first and not [
            c for c in r.mock.calls("/oauth/token") if c[3].get("grant_type") == "refresh_token"])
        old_rt = T.refresh_token()
        real_now = T.NOW
        try:
            T.NOW = lambda: real_now() + 3600 - 60  # within EARLY_S of the end
            second = T.access_token()
        finally:
            T.NOW = real_now
        refreshes = [c[3] for c in r.mock.calls("/oauth/token") if c[3].get("grant_type") == "refresh_token"]
        ctx.check("one refresh shortly before expiry", len(refreshes) == 1 and second != first)
        ctx.check("the refresh sends the issued client, no scope", refreshes[0].get("client_id", "").startswith(
            CLIENT_ID_PREFIX) and "scope" not in refreshes[0])
        ctx.check("the rotated refresh token replaced the line", T.refresh_token() != old_rt and
                  f"HALO_SECRET_CHATGPT_REFRESH={T.refresh_token()}" in r.env_file.read_text(encoding="utf-8"))
        third = T.after_401(second)
        ctx.check("a 401 refreshes once", third != second)
        ctx.check("another call's 401 on an already replaced token does not refresh again", T.after_401(second) == third)


@test
def test_a_failed_refresh_is_the_signed_out_state(ctx: Ctx):
    with ChatGPTRig() as r:
        r.signin()
        from halo_harness.providers import chatgpt_tokens as T
        from halo_harness.providers.chatgpt_net import ChatGPTError
        from halo_harness.providers.chatgpt_route import signed_in
        r.mock.scenario["refresh"] = "invalid"
        T.forget_access()
        try:
            T.access_token()
            ctx.check("refused", False)
        except ChatGPTError as e:
            ctx.check(f"the line names the sign-in, got {e.line!r}", "halo chatgpt signin" in e.line and e.kind == "expired")
        ctx.check("signed out after", not signed_in())
        from halo_harness.providers import chatgpt_account as A
        ctx.check("the client is kept for the next sign-in", bool(A.load().get("client_id")))
        from halo_harness.providers.chatgpt_doctor import row
        ctx.check(f"the doctor says it ended, got {row()!r}", "ended" in row() and "halo chatgpt signin" in row())


@test
def test_a_temporary_refresh_failure_keeps_the_sign_in(ctx: Ctx):
    with ChatGPTRig() as r:
        r.signin()
        from halo_harness.providers import chatgpt_tokens as T
        from halo_harness.providers.chatgpt_net import ChatGPTError
        from halo_harness.providers.chatgpt_route import signed_in
        r.mock.scenario["token"] = "500"
        T.forget_access()
        try:
            T.access_token()
        except ChatGPTError as e:
            ctx.check(f"a 500 says try again, got {e.line!r}", "try again" in e.line)
        ctx.check("still signed in after a 500", signed_in())
        # OpenAI: erase credentials only for the listed refresh codes, never for an answer it does not list
        for mode in ("odd", "detail"):
            kept = T.refresh_token()
            r.mock.scenario["refresh"] = mode
            T.forget_access()
            try:
                T.access_token()
                ctx.check(f"{mode}: refused", False)
            except ChatGPTError as e:
                ctx.check(f"{mode}: the line says kept and names the sign-in, got {e.line!r}",
                          "kept" in e.line and "halo chatgpt signin" in e.line and e.kind == "kept")
            ctx.check(f"{mode}: still signed in, the same refresh token",
                      signed_in() and T.refresh_token() == kept and f"HALO_SECRET_CHATGPT_REFRESH={kept}"
                      in r.env_file.read_text(encoding="utf-8"))
        ctx.check("and it works again after", bool(T.access_token()))


@test
def test_signout_revokes_and_removes(ctx: Ctx):
    with ChatGPTRig() as r:
        r.signin()
        from halo_harness.providers import chatgpt_account as A
        from halo_harness.providers import chatgpt_tokens as T
        rt = T.refresh_token()
        lines = T.signout()
        ctx.check(f"the revocation was confirmed, got {lines}", "OpenAI revoked the sign-in" in lines)
        rev = [c[3] for c in r.mock.calls("/oauth/revoke")][0]
        ctx.check("revoke sends token, hint and client", rev.get("token") == rt and
                  rev.get("token_type_hint") == "refresh_token" and rev.get("client_id", "").startswith(CLIENT_ID_PREFIX))
        ctx.check("the env line is gone", "HALO_SECRET_CHATGPT_REFRESH" not in r.env_file.read_text(encoding="utf-8"))
        acct = A.load()
        ctx.check("the host id and client stay, the sign-in facts go", acct.get("host_id") and acct.get("client_id")
                  and not acct.get("signed_in_at"))
        r.signin()
        r.mock.scenario["revoke"] = "500!"
        lines = T.signout(forget_client=True)
        ctx.check(f"an unconfirmed revocation says to disconnect in ChatGPT, got {lines}",
                  any("ChatGPT's settings" in ln for ln in lines))
        ctx.check("tried three times", len(r.mock.calls("/oauth/revoke")) == 1 + 3)
        ctx.check("forget drops the client, keeps the host", not A.load().get("client_id") and A.load().get("host_id"))


@test
def test_a_sign_out_in_another_halo_ends_the_sign_in_here(ctx: Ctx):
    """Every Halo process reads the env file into its own environment when it starts, so a Studio or a terminal
    session that was already running still holds the refresh token after `halo chatgpt signout` ran elsewhere and
    took the line out of the env file. The env file decides: here the sign-in is over too, the access token still
    in memory is not used, and nothing writes a token back (OpenAI may not have confirmed the revocation)."""
    import os
    from halo_harness.providers import chatgpt_route
    from halo_harness.providers import chatgpt_tokens as T
    from halo_harness.providers.chatgpt_config import SECRET_ENV
    from halo_harness.providers.chatgpt_net import ChatGPTError
    with ChatGPTRig() as r:
        r.signin()
        token = os.environ.get(SECRET_ENV, "")
        ctx.check("signed in: the environment and the env file hold the token, an access token is in memory",
                  bool(token) and token in r.env_file.read_text(encoding="utf-8") and chatgpt_route.signed_in()
                  and bool(T.cached()))
        # Another Halo signs out: the line leaves the env file. This process's environment is as it was, and the
        # stand-in still takes the token (a revocation OpenAI did not confirm).
        lines = r.env_file.read_text(encoding="utf-8").splitlines()
        kept = [ln for ln in lines if not ln.startswith(SECRET_ENV + "=")]
        r.env_file.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
        ctx.check("this process's environment still holds the token", os.environ.get(SECRET_ENV) == token)
        from halo_harness.isolation.lane import _without_plan_token
        ctx.check("an isolated lane gets neither the token's name nor the copy this process still holds",
                  _without_plan_token({SECRET_ENV: token, "OTHER": token, "KEPT": "x"}) == {"KEPT": "x"})
        before = len(r.mock.requests)
        ctx.check("no stored token is read here any more", T.refresh_token() == "")
        ctx.check("not signed in here either", not chatgpt_route.signed_in())
        try:
            T.access_token()
            ctx.check("the access token still in memory is not handed out", False)
        except ChatGPTError as e:
            ctx.check(f"the access token still in memory is not handed out: the line says to sign in, got {e.line!r}",
                      "halo chatgpt signin" in e.line)
        ctx.check("the access token in memory is dropped", T.cached() is None)
        try:
            T.after_401("spent")
            ctx.check("a 401's refresh gets no token either", False)
        except ChatGPTError:
            ctx.check("a 401's refresh gets no token either", True)
        ctx.check(f"nothing was sent to OpenAI for any of it, got {len(r.mock.requests) - before} requests",
                  len(r.mock.requests) == before)
        ctx.check("no token is written back to the env file",
                  SECRET_ENV not in r.env_file.read_text(encoding="utf-8"))
        r.env_file.unlink()
        ctx.check("with no env file at all, this process's environment answers", T.refresh_token() == token)


@test
def test_a_client_openai_no_longer_takes_is_dropped_at_the_sign_in(ctx: Ctx):
    """The token endpoint answers `invalid_client` when the code is exchanged. The line says the next sign-in
    registers a new client, so the saved one must be gone: kept, every next sign-in would send the refused client
    again."""
    from halo_harness.providers import chatgpt_account as A
    from halo_harness.providers import chatgpt_tokens as T
    from halo_harness.providers.chatgpt_net import ChatGPTError
    with ChatGPTRig() as r:
        first = r.signin()["client_id"]
        T.signout()
        ctx.check("signed out, the client kept", A.load().get("client_id") == first)
        r.mock.scenario["token"] = "client"
        try:
            r.signin()
            ctx.check("a refused client fails the sign-in", False)
        except ChatGPTError as e:
            ctx.check(f"the line says a new client is registered, got {e.kind} {e.line!r}", e.kind == "client"
                      and "registers a new client" in e.line)
        ctx.check(f"the refused client is dropped, got {A.load().get('client_id')!r}", not A.load().get("client_id"))
        again = r.signin()
        ctx.check(f"the next sign-in registers a new client and signs in, got {r.mock.clients}",
                  bool(again.get("client_id")) and again["client_id"] != first and len(r.mock.clients) == 2
                  and bool(T.refresh_token()))


@test
def test_jwt_checks(ctx: Ctx):
    import time
    from halo_harness.providers.chatgpt_jwt import BadToken, verify
    key = test_key()
    jwks = {"keys": [jwk(key)]}
    now = int(time.time())
    good = {"iss": "https://issuer.example", "aud": "c1", "sub": "s", "iat": now, "exp": now + 60, "nonce": "n1"}
    ctx.check("a good token checks out", verify(sign(good, key), jwks, issuer="https://issuer.example",
                                                client_id="c1", nonce="n1")["sub"] == "s")
    cases = {"wrong issuer": ({**good, "iss": "https://other.example"}, {}),
             "wrong audience": ({**good, "aud": "c2"}, {}),
             "expired": ({**good, "exp": now - 30}, {}),
             "wrong nonce": ({**good, "nonce": "n2"}, {}),
             "no subject": ({**good, "sub": ""}, {}),
             "empty sid": ({**good, "sid": ""}, {}),
             "not RS256": (good, {"alg": "HS256"}),
             "unknown key": (good, {"kid": "nope"})}
    for name, (claims, kw) in cases.items():
        try:
            verify(sign(claims, key, **kw), jwks, issuer="https://issuer.example", client_id="c1", nonce="n1")
            ctx.check(f"{name}: refused", False)
        except BadToken:
            ctx.check(f"{name}: refused", True)
    tok = sign(good, key)
    head, body, sig = tok.split(".")
    flipped = sig[:-2] + ("A" if sig[-2] != "A" else "B") + sig[-1]
    try:
        verify(f"{head}.{body}.{flipped}", jwks, issuer="https://issuer.example", client_id="c1", nonce="n1")
        ctx.check("a changed signature is refused", False)
    except BadToken:
        ctx.check("a changed signature is refused", True)
    for ops, ok in ((["verify"], True), (["sign"], False), ("verify", False)):
        try:
            verify(tok, {"keys": [dict(jwk(key), key_ops=ops)]}, issuer="https://issuer.example", client_id="c1",
                   nonce="n1")
            ctx.check(f"a key with key_ops {ops!r}: {'used' if ok else 'refused'}", ok)
        except BadToken:
            ctx.check(f"a key with key_ops {ops!r}: {'used' if ok else 'refused'}", not ok)
    from halo_harness.providers import chatgpt_jwt
    small = small_key(1024)  # a real key that signs correctly: only its size is wrong
    short = {"keys": [jwk(small)]}
    try:
        verify(sign(good, small), short, issuer="https://issuer.example", client_id="c1", nonce="n1")
        ctx.check("a 1024-bit key is refused although its signature is right", False)
    except BadToken as e:
        ctx.check(f"a 1024-bit key is refused for its size, got {e}", str(e) == "the signing key is too weak")
    held, chatgpt_jwt.MIN_BITS = chatgpt_jwt.MIN_BITS, 1024
    try:
        right = verify(sign(good, small), short, issuer="https://issuer.example", client_id="c1",
                       nonce="n1")["sub"] == "s"
    except BadToken:
        right = False
    finally:
        chatgpt_jwt.MIN_BITS = held
    ctx.check("the same key and token check out once the size rule alone is lifted: its size refused it", right)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="chatgpt auth tests"))
