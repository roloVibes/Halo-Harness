"""halo_harness.providers.chatgpt_doctor -- `halo doctor`'s one ChatGPT plan row (Halo 3.6.0.51).

No network: it reads whether a refresh token is stored and the account record (`<state>/chatgpt/account.json`).

    not signed in    [OK]   OpenAI (ChatGPT plan): not signed in (optional) -- `halo chatgpt signin`
    sign-in ended    [WARN] ... -> fix: halo chatgpt signin
    signed in        [OK]   OpenAI (ChatGPT plan): signed in (chatgpt: models) since <when>
"""

from __future__ import annotations

from halo_harness.providers.chatgpt_config import LABEL, SIGNIN_COMMAND


def row() -> str:
    from halo_harness.doctor import OK, WARN, _fix
    from halo_harness.providers import chatgpt_account as A
    from halo_harness.providers.chatgpt_route import signed_in
    acct = A.load()
    err = acct.get("last_error") if isinstance(acct.get("last_error"), dict) else None
    if not signed_in():
        if err and err.get("kind") in ("expired", "client"):
            return _fix(f"{WARN} {LABEL}: the sign-in has ended", cmd=SIGNIN_COMMAND)
        return f"{OK} {LABEL}: not signed in (optional) -- `{SIGNIN_COMMAND}` to use your plan's models"
    since = A.when(acct.get("signed_in_at"))
    tail = f"; the last call failed: {err.get('line')}" if err and err.get("line") else ""
    return f"{OK} {LABEL}: signed in (chatgpt: models){' since ' + since if since else ''}{tail}"


def entries() -> list:
    try:
        return [("chatgpt", row())]
    except Exception as e:
        from halo_harness.doctor import WARN
        return [("chatgpt", f"{WARN} {LABEL}: the check failed ({type(e).__name__})")]
