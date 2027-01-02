"""halo_harness.chatgpt_cli -- `halo chatgpt`: use OpenAI's models on your ChatGPT plan, with no API key (Halo 3.6.0.51;
docs/COMMANDS-chatgpt.md, docs/MODELS-openai-codex.md "Sign in with ChatGPT").

    halo chatgpt                      the same as `halo chatgpt status`
    halo chatgpt signin               opens OpenAI's sign-in page in your browser; the models come as chatgpt:<id>
    halo chatgpt signout [--forget]   revoke the sign-in at OpenAI, remove the refresh token; --forget also drops
                                      the client OpenAI issued (the next sign-in registers again)
    halo chatgpt status [--json]      signed in or not, since when, the models listed (no network)
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

VERBS = ("signin", "signout", "status")
BEFORE = "Opens OpenAI's sign-in page in your browser. Uses your ChatGPT plan, no API key."


def _state_dir():
    from halo_harness.config.paths import bridge_home
    return bridge_home()


def status_facts() -> dict:
    """What `status`, Studio's card and the doctor read (no network, never a token)."""
    from halo_harness.providers import chatgpt_account as A
    from halo_harness.providers.chatgpt_catalog import load_models_json
    from halo_harness.providers.chatgpt_route import signed_in
    acct = A.load()
    err = acct.get("last_error") if isinstance(acct.get("last_error"), dict) else None
    return {"signed_in": signed_in(), "signed_in_at": acct.get("signed_in_at"),
            "access_expires_at": acct.get("access_expires_at"), "registered": bool(acct.get("client_id")),
            "models": list(load_models_json(_state_dir())), "last_error": err}


def status_lines() -> list:
    from halo_harness.providers import chatgpt_account as A
    f = status_facts()
    if not f["signed_in"]:
        lines = ["ChatGPT: not signed in -- run `halo chatgpt signin` to use your plan's models (chatgpt:<model>)."]
    else:
        since = A.when(f["signed_in_at"])
        lines = ["ChatGPT: signed in" + (f" since {since}" if since else "") + "; usage counts toward your plan's "
                 "allowance (chatgpt.com/settings/usage)."]
        lines.append("models: " + (", ".join(f"chatgpt:{m}" for m in f["models"]) or
                                   "none listed yet (`halo models --refresh` asks OpenAI)"))
    if f["last_error"] and f["last_error"].get("line"):
        lines.append(f"last problem: {f['last_error']['line']}")
    return lines


def _parser(verb: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=f"halo chatgpt {verb}")
    if verb == "signin":
        p.description = BEFORE
        p.add_argument("--device", action="store_true",
                       help="not offered: OpenAI documents no code-to-type sign-in for this program")
    elif verb == "signout":
        p.description = "Revoke the sign-in at OpenAI and remove the refresh token."
        p.add_argument("--forget", action="store_true", help="also drop the client OpenAI issued to this Halo")
    else:
        p.description = "Signed in or not, since when, the models listed."
        p.add_argument("--json", action="store_true", help="the facts as JSON")
    return p


def cmd_chatgpt(argv: Optional[list] = None) -> int:
    argv = list(argv or [])
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.split("\n\n", 1)[1].rstrip())
        return 0
    verb = argv[0] if argv and argv[0] in VERBS else "status"
    rest = argv[1:] if argv and argv[0] in VERBS else argv
    if argv and argv[0] not in VERBS and not argv[0].startswith("-"):
        print(f"halo chatgpt: no verb {argv[0]!r} (one of {', '.join(VERBS)})", file=sys.stderr)
        return 2
    args = _parser(verb).parse_args(rest)
    from halo_harness.providers.chatgpt_net import ChatGPTError
    try:
        return globals()[f"_do_{verb}"](args)
    except ChatGPTError as e:
        print(e.line, file=sys.stderr)
        return 1


def _do_status(args) -> int:
    if getattr(args, "json", False):
        print(json.dumps(status_facts(), indent=2))
        return 0
    for line in status_lines():
        print(line)
    return 0


def _do_signin(args) -> int:
    if args.device:
        print("halo chatgpt: OpenAI documents no code-to-type sign-in for this program. `halo chatgpt signin` prints "
              "the page's address when no browser opens here; open it in a browser on this machine.", file=sys.stderr)
        return 2
    from halo_harness.providers.chatgpt_auth import signin
    from halo_harness.providers.chatgpt_catalog import refresh_if_stale
    print(BEFORE)
    signin()
    got = refresh_if_stale(_state_dir(), force=True)
    print("ChatGPT: signed in. Use a model as chatgpt:<model>; `halo chatgpt status` lists them"
          + ("" if got is True else " once OpenAI's list can be read (`halo models --refresh`)")
          + ". The refresh token is in the env file; `halo chatgpt signout` revokes it.")
    return 0


def _do_signout(args) -> int:
    from halo_harness.providers.chatgpt_tokens import signout
    print("ChatGPT: signed out -- " + "; ".join(signout(forget_client=bool(args.forget))) + ".")
    return 0
