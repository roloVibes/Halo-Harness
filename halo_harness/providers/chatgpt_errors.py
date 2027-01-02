"""halo_harness.providers.chatgpt_errors -- the ChatGPT sign-in's failures in plain words, each with its one next step
(Halo 3.6.0.51; OpenAI's "Errors and recovery" page for open-source apps, read 2027-01-01).

    not signed in   ChatGPT: not signed in -- run `halo chatgpt signin`.
    ended           ChatGPT: the sign-in has ended (<OpenAI's words>) -- run `halo chatgpt signin` again.
    client          ChatGPT: OpenAI no longer accepts this Halo's client (<words>) -- run `halo chatgpt signin` ...
    declined        ChatGPT: the sign-in finished without permission to use your ChatGPT plan -- ...
    plan errors     a Responses answer with one of OpenAI's `subscription_sharing_*` codes: Halo's line, then OpenAI's
                    own message; never retried by Halo except where OpenAI says to retry later (the 503 codes)
"""

from __future__ import annotations

from typing import Optional

from halo_harness.providers.chatgpt_config import SIGNIN_COMMAND, USAGE_URL
from halo_harness.providers.chatgpt_net import ChatGPTError, Reply, error_code, error_text

SIGNIN = f"run `{SIGNIN_COMMAND}`"
# "Refresh errors": an unusable refresh token; clear it and sign in again with the saved client
UNUSABLE = ("invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired",
            "refresh_token_invalidated", "refresh_token_reused")


def not_signed_in() -> ChatGPTError:
    return ChatGPTError(f"ChatGPT: not signed in -- {SIGNIN}.", "signin")


def ended(why: str) -> ChatGPTError:
    return ChatGPTError(f"ChatGPT: the sign-in has ended ({why}) -- {SIGNIN} again.", "expired")


def client(why: str) -> ChatGPTError:
    return ChatGPTError(f"ChatGPT: OpenAI no longer accepts this Halo's client ({why}) -- {SIGNIN}: Halo registers "
                        "a new client.", "client")


def declined() -> ChatGPTError:
    return ChatGPTError("ChatGPT: the sign-in finished without permission to use your ChatGPT plan -- "
                        f"{SIGNIN} again and allow it, or use an OpenAI API key (oai: models).", "declined")


def token_error(reply: Reply, *, refreshing: bool) -> ChatGPTError:
    """A token endpoint's refusal, by its code (the docs' "Refresh errors"), else its words."""
    code, why = error_code(reply), error_text(reply)
    if code == "invalid_client":
        return client(why)
    if code in UNUSABLE:
        return ended(why) if refreshing else ChatGPTError(f"ChatGPT: the sign-in failed: {why} -- {SIGNIN} again.",
                                                          "signin", reply.status)
    if reply.status >= 500 or reply.status in (0, 429):
        return ChatGPTError(f"ChatGPT: OpenAI's sign-in answered {reply.status} ({why}); your sign-in is kept -- "
                            "try again in a while.", "network", reply.status)
    if refreshing:  # not one of the listed codes: the token is kept (the docs: erase only for the listed ones)
        return ChatGPTError(f"ChatGPT: OpenAI's sign-in answered {reply.status} ({why}); your sign-in is kept -- "
                            f"try again, and {SIGNIN} again if it keeps failing.", "kept", reply.status)
    return ChatGPTError(f"ChatGPT: the sign-in failed: {why} -- {SIGNIN} again.", "signin", reply.status)


# OpenAI's "Structured Responses errors" for this route: code -> (Halo's line, retry later?)
PLAN_CODES = {
    "subscription_sharing_user_not_eligible": (
        "ChatGPT plan use is not available for this account, workspace or policy.", False),
    "subscription_sharing_usage_limit_exceeded": (
        f"Your ChatGPT plan's usage limit (or this app's limit) is reached; see {USAGE_URL}.", False),
    "subscription_sharing_usage_unavailable": ("OpenAI could not check the plan's usage; try again later.", True),
    "subscription_sharing_unsupported_capability": (
        "This request uses something the ChatGPT plan route does not support.", False),
    "subscription_sharing_route_not_supported": ("The ChatGPT plan route does not take this kind of request.", False),
    "subscription_sharing_invalid_user": (f"OpenAI could not validate the signed-in account -- {SIGNIN} again.", False),
    "chatpass_v2_scope_not_authorized": ("The sign-in does not allow this operation.", False),
    "chatpass_v2_invalid_authorization_context": ("The sign-in does not allow this operation.", False),
    "subscription_sharing_user_unavailable": ("OpenAI could not read the account right now; try again later.", True),
}


def plan_sentence(body) -> "tuple[Optional[str], Optional[bool]]":
    """(Halo's line with OpenAI's own message after it, retry?) for a Responses error on this route; (None, None)
    when the body carries no code of the table (the generic per-status line then applies). A body shaped
    `{"detail": "..."}` (the docs: direct-route admission) keeps its words too."""
    if not isinstance(body, dict):
        return None, None
    err = body.get("error") if isinstance(body.get("error"), dict) else {}
    code = err.get("code") if isinstance(err.get("code"), str) else ""
    words = str(err.get("message") or body.get("detail") or "").strip().splitlines()
    said = f" (OpenAI: {words[0][:300]})" if words else ""
    if code in PLAN_CODES:
        line, retry = PLAN_CODES[code]
        param = err.get("param")
        tail = f" [{code}{', param ' + str(param) if param else ''}]"
        return f"ChatGPT plan: {line}{said}{tail}", retry
    if isinstance(body.get("detail"), str) and words:
        return f"ChatGPT plan: OpenAI did not take the request{said}", None
    return None, None
