"""halo_harness.studio.setup_chatgpt_api -- the "Sign in with ChatGPT" card of Setup -> Providers (Halo 3.6.0.51;
docs/MODELS-openai-codex.md "Sign in with ChatGPT", docs/STUDIO-setup.md). Same loopback / origin / token guard as every
Studio route; the answers carry no token, ever.

    GET  setup/chatgpt              the card's state (below); no network
    POST setup/chatgpt/signin       starts the sign-in on the machine Studio runs on -> 202 {...state}: OpenAI's page
                                    opens through Halo's opener (the card also shows its address, for when no tab
                                    opened: the sign-in answers on this machine's 127.0.0.1); 409 while one is waiting
    POST setup/chatgpt/cancel       ends a waiting sign-in (its listener closes) -> 200 {...state}
    POST setup/chatgpt/signout      revoke at OpenAI, remove the refresh token -> 200 {...state, lines}

    state = {signed_in, status: [line], models: [ref], before: line,
             signin: {state: idle|waiting|done|failed, line, url}}
"""

from __future__ import annotations

import threading
import time

_LOCK = threading.Lock()
_JOB: dict = {"state": "idle", "line": "", "url": "", "at": 0.0}
_ABORT: dict = {"event": None}


def job() -> dict:
    with _LOCK:
        return {k: v for k, v in _JOB.items() if k != "at"}


def _set_job(**fields) -> None:
    with _LOCK:
        _JOB.update(fields, at=time.time())


def state() -> dict:
    from halo_harness.chatgpt_cli import BEFORE, status_facts, status_lines
    facts = status_facts()
    return {"signed_in": facts["signed_in"], "status": status_lines(),
            "models": [f"chatgpt:{m}" for m in facts["models"]], "before": BEFORE, "signin": job()}


def _run(abort: threading.Event) -> None:
    from halo_harness.providers.chatgpt_auth import signin
    from halo_harness.providers.chatgpt_net import ChatGPTError
    try:
        signin(say=lambda _line: None, abort=abort, on_url=lambda url: _set_job(url=url))
        try:
            from halo_harness.config.paths import bridge_home
            from halo_harness.providers.chatgpt_catalog import refresh_if_stale
            refresh_if_stale(bridge_home(), force=True)
        except Exception:
            pass
        _set_job(state="done", line="Signed in. Your plan's models are listed as chatgpt:<model>.", url="")
    except ChatGPTError as e:
        _set_job(state="idle" if abort.is_set() else "failed", line=e.line, url="")
    except Exception as e:  # one line on the card, never a traceback
        _set_job(state="failed", line=f"ChatGPT: the sign-in failed ({type(e).__name__})", url="")


def post_signin(req):
    if job()["state"] == "waiting":
        return 409, {"error": "a sign-in is already waiting: finish it in the browser, or cancel it", "problems": []}
    abort = threading.Event()
    _ABORT["event"] = abort
    _set_job(state="waiting", url="", line="Finish in the browser tab that opened (OpenAI's sign-in page); this card "
                                        "updates when you do.")
    threading.Thread(target=_run, args=(abort,), daemon=True, name="halo-chatgpt-signin").start()
    return 202, state()


def post_cancel(req):
    ev = _ABORT.get("event")
    if ev is not None:
        ev.set()
    _set_job(state="idle", line="The sign-in was cancelled.", url="")
    return 200, state()


def post_signout(req):
    from halo_harness.providers.chatgpt_tokens import signout
    lines = signout()
    _set_job(state="idle", line="", url="")
    return 200, {**state(), "lines": ["Signed out: " + "; ".join(lines) + "."]}


ROUTES = {"setup/chatgpt": ("GET", lambda req: (200, state())), "setup/chatgpt/signin": ("POST", post_signin),
          "setup/chatgpt/cancel": ("POST", post_cancel), "setup/chatgpt/signout": ("POST", post_signout)}


def dispatch_setup_chatgpt(req):
    if req.path not in ROUTES:
        return None
    method, fn = ROUTES[req.path]
    return fn(req) if req.method == method else (405, {"error": "method not allowed"})
