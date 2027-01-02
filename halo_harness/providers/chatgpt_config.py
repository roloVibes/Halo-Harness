"""halo_harness.providers.chatgpt_config -- the fixed facts of "Sign in with ChatGPT" (Halo 3.6.0.51;
docs/MODELS-openai-codex.md "Sign in with ChatGPT").

OpenAI's program for open-source apps (developers.openai.com/siwc, "ChatGPT plan usage in your open-source app",
read 2027-01-01): the app registers a client of the user's own through `dynamic_agent_client`, the user signs in on
OpenAI's page, and the access token calls the PUBLIC Responses API at https://api.openai.com/v1. Usage counts toward
the plan's allowance. Models used this way are `chatgpt:<model id>`, never `oai:` (the API key's refs), so who pays
is never in doubt.

Test seams (test-only, read only here): `HALO_CHATGPT_ISSUER` (the sign-in host, default https://auth.openai.com)
and `HALO_CHATGPT_API_URL` (the API root, default https://api.openai.com/v1). The stand-in server
(tests/helpers/mock_chatgpt.py) answers both. The `resource` sent to OpenAI is always RESOURCE: it names the API, it
is not an address.
"""

from __future__ import annotations

import os
from pathlib import Path

PREFIX = "chatgpt:"
PROVIDER = "chatgpt"
LABEL = "OpenAI (ChatGPT plan)"
APP_NAME = "Halo Harness"  # agent_name_hint: the app's own name (the terms, section 1)
SECRET_ENV = "HALO_SECRET_CHATGPT_REFRESH"
ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
REGISTER_CLIENT = "dynamic_agent_client"  # the first-time registration entry point, never saved or exchanged with
PLAN_SCOPE = "chatgpt.tokens.use.direct"
# The documented set (the sign-in table's scope row): the identity scopes `openid profile email`, then the three
# plan-usage scopes. No page says a smaller set is accepted, so Halo asks for all of them; it still keeps no name or
# e-mail address of the account (only the ID token's opaque `sub`, see chatgpt_account.py).
SCOPES = ("openid", "profile", "email", "offline_access", "resource.invoke", PLAN_SCOPE)
CALLBACK_PATH = "/auth/callback"
CALLBACK_PORT = 1455  # the docs' example port; any free port when it is taken (only the port may vary)
SIGNIN_COMMAND = "halo chatgpt signin"
USAGE_URL = "https://chatgpt.com/settings/usage"
# The one sentence every door that would hand a plan's model to something else answers (the terms, section 3.1).
PLAN_ONLY = ("A ChatGPT plan's models serve this Halo's own sessions only, by the terms of OpenAI's "
             "Sign in with ChatGPT program.")


def issuer() -> str:
    return (os.environ.get("HALO_CHATGPT_ISSUER") or ISSUER).rstrip("/")


def api_url() -> str:
    return (os.environ.get("HALO_CHATGPT_API_URL") or RESOURCE).rstrip("/")


def authorize_endpoint() -> str:
    return issuer() + "/api/accounts/authorize"


def token_endpoint() -> str:
    return issuer() + "/api/accounts/oauth/token"


def discovery_url() -> str:
    return issuer() + "/.well-known/openid-configuration"


def state_dir() -> Path:
    from halo_harness.config.paths import bridge_home
    return bridge_home() / "chatgpt"


def is_plan_ref(ref) -> bool:
    """True for a `chatgpt:` ref: a ModelRef (provider "chatgpt") or its raw text."""
    if getattr(ref, "provider", None) == PROVIDER:
        return True
    return str(getattr(ref, "raw", ref) or "").strip().lower().startswith(PREFIX)
