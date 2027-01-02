"""halo_harness.providers.chatgpt_route -- `chatgpt:<model id>`: OpenAI's models on the user's ChatGPT plan (Halo
3.6.0.51; docs/MODELS-openai-codex.md "Sign in with ChatGPT").

* `parse`: provider `chatgpt`, dialect `openai-responses` always (OpenAI's plan route is the Responses API only).
* `signed_in` / `creds_for`: a ProviderCreds once a refresh token is stored (the base URL; the bearer is fetched per
  call by `bearer`, so an hour-long token never sits in a session), else None -- the ordinary "not configured" path.
* `refuse_for_others(ref)`: the one sentence (chatgpt_config.PLAN_ONLY) for every door that would hand a plan's model
  to something other than this Halo's own sessions: a guest's hand-out, a peer's request, the Anthropic-compatible
  proxy. A condition of OpenAI's program (its terms, section 3.1), not a safety filter.
"""

from __future__ import annotations

from typing import Optional

from halo_harness.providers.chatgpt_config import PLAN_ONLY, PREFIX, PROVIDER, is_plan_ref

DIALECT = "openai-responses"


def parse(raw: str, name: str, model_ref_cls):
    from halo_harness.providers.routing import InvalidModelError
    bare = name.strip()
    if not bare or any(c.isspace() for c in bare):
        raise InvalidModelError(f"no route: {raw!r} ({PREFIX} needs a model id from your ChatGPT plan's list, e.g. "
                                f"{PREFIX}gpt-6.2-sol; `halo chatgpt status` says whether you are signed in)")
    return model_ref_cls(raw=raw, provider=PROVIDER, model=bare, dialect=DIALECT)


def signed_in() -> bool:
    from halo_harness.providers import chatgpt_account as A
    from halo_harness.providers.chatgpt_tokens import refresh_token
    try:
        return bool(refresh_token()) and bool(A.load().get("client_id"))
    except Exception:
        return False


def creds_for(ref):
    if getattr(ref, "provider", "") != PROVIDER or not signed_in():
        return None
    from halo_harness.providers.chatgpt_config import api_url
    from halo_harness.providers.stream import ProviderCreds
    return ProviderCreds(base_url=api_url(), api_key="")


def not_configured_line() -> str:
    from halo_harness.providers.chatgpt_errors import not_signed_in
    return not_signed_in().line


def bearer(*, spent: str = "") -> str:
    """The access token for one call (`spent`: the one a 401 just refused); raises ProviderNotConfigured with the
    sign-in's one line when there is none (not signed in, or the refresh failed: the signed-out state)."""
    from halo_harness.providers import chatgpt_tokens as T
    from halo_harness.providers.chatgpt_net import ChatGPTError
    from halo_harness.providers.stream import ProviderNotConfigured
    try:
        return T.after_401(spent) if spent else T.access_token()
    except ChatGPTError as e:
        raise ProviderNotConfigured(e.line) from None


def refuse_for_others(ref) -> Optional[str]:
    """PLAN_ONLY for a `chatgpt:` ref (a ModelRef or its text) asked for by anything but this Halo's own
    sessions; None for every other ref."""
    return PLAN_ONLY if is_plan_ref(ref) else None
