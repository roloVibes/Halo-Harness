"""halo_harness.providers.chatgpt_tokens -- the ChatGPT sign-in's tokens (Halo 3.6.0.51).

* The refresh token is the one secret Halo keeps: the env file (`HALO_ENV_FILE`, else ~/.config/halo/env) as
  `HALO_SECRET_CHATGPT_REFRESH`, written through `init_cli._write_env_var` (the writer `halo init` uses). OpenAI
  rotates it on every refresh (the docs: "Store and use the latest replacement"); the new one replaces the line.
* The access token (one hour) lives in this process's memory only, with its expiry; it is refreshed `EARLY_S` seconds
  before it expires, and once more when a call answers 401 (`after_401`). A refresh runs under a lock on the env
  file, and reads the stored token again inside it, so two Halo processes never spend the same rotating token.
* `signout` revokes the refresh token at OpenAI's revocation endpoint (named by OpenAI's discovery document), then
  removes the line and forgets the access token; the account record keeps the host id (and the client, unless
  `forget_client`).
* The env file decides who is signed in. Every Halo process reads the env file into its own environment when it
  starts, so a Studio or a session that was already running still holds the token after a sign-out elsewhere took
  the line out: with an env file there, its line (or its absence) is the answer, the process's own copy is not
  read, and an access token still in memory is dropped at the next call. So a sign-out ends the sign-in in every
  running Halo, and none of them writes a token back.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Callable, Optional

from halo_harness.providers.chatgpt_config import RESOURCE, SECRET_ENV, token_endpoint

EARLY_S = 120.0
REVOKE_TRIES = 3
_CACHE: dict = {}
_LOCK = threading.Lock()
NOW: Callable[[], float] = time.time  # a test's clock
SLEEP: Callable[[float], None] = time.sleep  # a test's wait between revocation tries


def _env_path():
    from halo_harness.init_cli import _env_file_path
    return _env_file_path()


def refresh_token() -> str:
    """The stored refresh token; '' when there is none. Wherever there is an env file, IT decides: another Halo
    may have refreshed since (its line is the newest token) or signed out (no line: '' here too, although this
    process's environment still holds the token it read at its start). This process's environment answers only
    when there is no env file at all (a token handed in by the environment alone)."""
    try:
        from halo_harness.config.paths import env_file_path
        from halo_harness.providers.config import _parse_env_file
        path = env_file_path()
        if path.is_file():
            return _parse_env_file(path).get(SECRET_ENV) or ""
    except Exception:
        pass
    return os.environ.get(SECRET_ENV, "")


def store_refresh(token: str) -> None:
    if not token:
        return
    from halo_harness.init_cli import _write_env_var
    _write_env_var(_env_path(), SECRET_ENV, token)
    os.environ[SECRET_ENV] = token


def forget_refresh() -> bool:
    """Drop the env file's line and this process's copy; True when one was there."""
    had = bool(os.environ.pop(SECRET_ENV, None))
    try:
        from halo_harness.config.paths import env_file_path
        p = env_file_path()
        if p.is_file():
            lines = p.read_text(encoding="utf-8").splitlines()
            pat = re.compile(rf"^\s*(export\s+)?{re.escape(SECRET_ENV)}\s*=")
            kept = [ln for ln in lines if not pat.match(ln)]
            if len(kept) != len(lines):
                from halo_harness.privateio import write_private_atomic
                write_private_atomic(p, "\n".join(kept) + ("\n" if kept else ""))
                had = True
    except OSError:
        pass
    return had


def remember(tokens: dict) -> dict:
    """Keep an answer's access token in memory and its (rotated) refresh token in the env file; the cache entry."""
    try:
        life = float(tokens.get("expires_in") or 3600)
    except (TypeError, ValueError):
        life = 3600.0
    entry = {"access_token": str(tokens.get("access_token") or ""), "expires_at": NOW() + life}
    with _LOCK:
        _CACHE["entry"] = entry
    if tokens.get("refresh_token"):
        store_refresh(str(tokens["refresh_token"]))
    return entry


def cached() -> Optional[dict]:
    with _LOCK:
        return _CACHE.get("entry")


def forget_access() -> None:
    with _LOCK:
        _CACHE.clear()


def _fresh(entry: Optional[dict]) -> bool:
    return bool(entry and entry.get("access_token") and float(entry.get("expires_at") or 0) - EARLY_S > NOW())


def refresh(*, spent: str = "") -> dict:
    """`grant_type=refresh_token` once, under the env file's lock; the new cache entry, or a ChatGPTError.
    `spent`: the access token a 401 just refused (another thread may have replaced it already)."""
    from halo_harness.filelock import file_lock
    from halo_harness.providers import chatgpt_account as A
    from halo_harness.providers import chatgpt_errors as E
    from halo_harness.providers.chatgpt_net import request
    with file_lock(_env_path(), timeout=30.0):
        entry = cached()
        if _fresh(entry) and entry["access_token"] != spent:  # another call refreshed while this one waited
            return entry
        token, client_id = refresh_token(), str(A.load().get("client_id") or "")
        if not token or not client_id:
            raise E.not_signed_in()
        reply = request("POST", token_endpoint(), form={"grant_type": "refresh_token", "client_id": client_id,
                                                       "refresh_token": token, "resource": RESOURCE})
        if reply.status != 200 or not isinstance(reply.data, dict) or not reply.data.get("access_token"):
            err = E.token_error(reply, refreshing=True)
            if err.kind == "expired":  # an unusable refresh token: cleared; the client is kept for the next sign-in
                forget_refresh()
                forget_access()
            elif err.kind == "client":
                forget_refresh()
                forget_access()
                A.signed_out(forget_client=True)
            A.note_error(err.kind, err.line)
            raise err
        entry = remember(reply.data)
    A.note_token(entry["expires_at"])
    return entry


def access_token() -> str:
    """A valid access token: the one in memory while it has more than EARLY_S seconds left, else a refresh. With
    no refresh token stored any more (another Halo signed out), the one in memory is dropped, not used: the
    refresh then answers with the not-signed-in line."""
    entry = cached()
    if _fresh(entry):
        if refresh_token():
            return entry["access_token"]
        forget_access()
    return refresh()["access_token"]


def after_401(spent: str) -> str:
    """A call answered 401 with `spent`: one refresh (unless another call already replaced it), the new token."""
    entry = cached()
    if _fresh(entry) and entry["access_token"] != spent:
        return entry["access_token"]
    forget_access()
    return refresh()["access_token"]


def revoke(token: str, client_id: str) -> "tuple[bool, str]":
    """POST token + token_type_hint + client_id to the revocation endpoint; (confirmed, why not). An empty 200 is
    success (also for a token already invalid); a network failure or a 5xx is tried REVOKE_TRIES times."""
    from halo_harness.providers.chatgpt_auth import discovery
    from halo_harness.providers.chatgpt_net import ChatGPTError, request
    why = ""
    for attempt in range(REVOKE_TRIES):
        if attempt:
            SLEEP(float(2 ** (attempt - 1)))
        try:
            url = discovery().get("revocation_endpoint") or ""
            if not url:
                return False, "OpenAI's discovery document names no revocation endpoint"
            reply = request("POST", url, form={"token": token, "token_type_hint": "refresh_token",
                                               "client_id": client_id}, timeout=10.0)
        except ChatGPTError as e:
            why = e.line
            continue
        if reply.status == 200:
            return True, ""
        why = f"the revocation endpoint answered {reply.status}"
        if reply.status < 500:
            return False, why
    return False, why


def signout(*, forget_client: bool = False) -> list:
    """Revoke, then forget the refresh token and the access token; the lines saying what happened."""
    from halo_harness.providers import chatgpt_account as A
    lines = []
    token, client_id = refresh_token(), str(A.load().get("client_id") or "")
    if token and client_id:
        ok, why = revoke(token, client_id)
        lines.append("OpenAI revoked the sign-in" if ok else
                     f"OpenAI did not confirm the revocation ({why}): disconnect Halo Harness in ChatGPT's settings "
                     "to be sure")
    lines.append(f"removed {SECRET_ENV} from the env file" if forget_refresh() else "no refresh token was stored")
    forget_access()
    if A.signed_out(forget_client=forget_client):
        lines.append("forgot the sign-in record" + (" and the client OpenAI issued" if forget_client else
                                                    " (kept the client id and this home's host id)"))
    return lines
