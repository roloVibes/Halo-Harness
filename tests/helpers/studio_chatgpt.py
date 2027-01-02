"""tests.helpers.studio_chatgpt -- the "Sign in with ChatGPT" card of Setup -> Providers in headless Chrome (Halo
3.6.0.51), real clicks through the driver base over a scratch home (capture_studio's seeded_home), Studio served in a
thread of this process, the stand-in (tests/helpers/mock_chatgpt.py) in place of OpenAI. RUN ONLY AGAINST A STAND-IN.
The "browser" the sign-in opens is a stub (never a real browser: `HALO_NO_BROWSER=1` stays set):

1. the Providers page opens with nothing popped up and no call to the stand-in; the card sits right after the OpenAI
   API card, says "not signed in" and the one line of what Sign in does;
2. Sign in, with a stub that never follows the page: "waiting" and a Cancel; Cancel ends it (its listener closes);
3. Sign in, with a stub that follows the page after a pause: "waiting", then "signed in" with the plan's models; the
   refresh token is in the env file and nowhere in the page;
4. Sign out: not signed in, the revocation said.
The last stdout line is the JSON of what it saw (exit 2: no Chrome)."""
from __future__ import annotations

import os
import shutil
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from tests.helpers.chrome_driver import Driver  # noqa: E402
from tests.helpers.studio_packs_steps import q, qa  # noqa: E402
from tests.helpers.studio_setup_pages import OPEN, goto  # noqa: E402

CARD = "[data-testid=setup-chatgpt]"
MARK = f"({q('[data-testid=setup-chatgpt-mark]')}?.textContent || '')"
STATUS = qa("[data-testid=setup-chatgpt-status]") + ".map((r) => r.textContent).join('\\n')"
LINE = f"({q('[data-testid=setup-chatgpt-signin-line]')}?.textContent || '')"


def _click(c, sel: str, done: str) -> str:
    btn = q(sel)
    c.wait(f"!!{btn} && !{btn}.disabled", 15)
    c.js(f"{btn}.scrollIntoView({{block: 'center'}}); 1")
    time.sleep(0.2)
    c.click_on(btn)
    try:
        c.wait(done, 6)
        return "pointer"
    except TimeoutError:
        c.js(f"{btn}?.click(); 1")
        c.wait(done, 15)
        return "element"


def first_look(c, url, ctx) -> dict:
    c.go(url)
    goto(c, "providers")
    c.wait(f"!!{q(CARD)}", 30)
    time.sleep(1.0)
    return {"popups": c.js(OPEN), "status0": c.js(STATUS), "mark0": c.js(MARK),
            "before": c.js(f"({q('[data-testid=setup-chatgpt-before]')}?.textContent || '')"),
            "after": c.js(f"{q(CARD)}.previousElementSibling?.getAttribute('data-name') || ''"),
            "calls0": len(ctx["mock"].requests), "opened0": len(ctx["opened"])}


def cancel(c, url, ctx) -> dict:
    ctx["follow"] = False
    out = {"cancel_signin_by": _click(c, "[data-testid=setup-chatgpt-signin]", f"{MARK} === 'waiting'")}
    out["waiting_line"] = c.js(LINE)
    out["cancel_by"] = _click(c, "[data-testid=setup-chatgpt-cancel]", f"{MARK} === '-'")
    out["cancel_line"] = c.js(LINE)
    time.sleep(1.0)
    import urllib.error
    import urllib.request
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ctx["opened"][-1].split("redirect_uri=")[1]
                                                                          .split("&")[0].replace("%3A", ":")
                                                                          .replace("%2F", "/"), timeout=2)
        out["listener_closed"] = False
    except urllib.error.HTTPError:  # an answer, a 400 too (a bare request gets that): the listener still runs
        out["listener_closed"] = False
    except Exception:
        out["listener_closed"] = True
    return out


def signin(c, url, ctx) -> dict:
    ctx["follow"] = True
    out = {"signin_by": _click(c, "[data-testid=setup-chatgpt-signin]", f"{MARK} === 'waiting' || {MARK} === 'signed in'")}
    out["signed_mark"] = c.wait(f"{MARK} === 'signed in' && {MARK}", 30)
    out["status1"] = c.js(STATUS)
    env = ctx["env_file"].read_text(encoding="utf-8") if ctx["env_file"].is_file() else ""
    out["env_has_refresh"] = "HALO_SECRET_CHATGPT_REFRESH=rt-" in env
    page = c.js("document.documentElement.outerHTML")
    secrets = list(ctx["mock"].access) + list(ctx["mock"].refresh) + list(ctx["mock"].spent)
    out["token_in_page"] = any(t in page for t in secrets)
    return out


def signout(c, url, ctx) -> dict:
    out = {"signout_by": _click(c, "[data-testid=setup-chatgpt-signout]", f"{MARK} === '-'")}
    out["status2"] = c.js(STATUS)
    out["lines2"] = c.js(f"({q('[data-testid=setup-chatgpt-lines]')}?.textContent || '')")
    return out


class ChatGPTDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}

    @contextmanager
    def session(self, c):
        from capture_studio import seeded_home, serve
        from tests.helpers.chatgpt_rig import follow
        from tests.helpers.mock_chatgpt import MockChatGPT
        from halo_harness.providers import chatgpt_auth, chatgpt_tokens
        state = seeded_home()
        os.environ["HALO_ENV_FILE"] = str(state.parent / "halo-env")
        os.environ["HALO_NO_BROWSER"] = "1"
        mock = MockChatGPT().__enter__()
        os.environ.update(mock.env())
        opened: list = []
        ctx = {"state": state, "env_file": state.parent / "halo-env", "opened": opened, "mock": mock, "follow": True}

        def browser(target: str) -> bool:  # the person takes a moment in the tab, then the redirect lands (or never)
            opened.append(target)
            if ctx["follow"]:
                threading.Timer(2.5, follow, [target]).start()
            return True
        chatgpt_auth.OPEN_BROWSER, chatgpt_auth.FIRST_PORT = browser, 0
        chatgpt_tokens.forget_access()
        chatgpt_auth._DISCOVERY.clear()
        srv, url = serve(state, True)
        url = url.replace("mode=orchestra&feed=off", "mode=setup&tour=off")
        try:
            yield tuple((fn, (c, url, ctx)) for fn in (first_look, cancel, signin, signout))
        finally:
            chatgpt_auth.OPEN_BROWSER, chatgpt_auth.FIRST_PORT = None, chatgpt_auth.CALLBACK_PORT
            chatgpt_tokens.forget_access()
            chatgpt_auth._DISCOVERY.clear()
            mock.__exit__(None, None, None)
            srv.shutdown()
            srv.server_close()
            for k in [k for k in os.environ if k.startswith(("HALO_CHATGPT_", "HALO_SECRET_CHATGPT"))]:
                os.environ.pop(k, None)
            shutil.rmtree(state.parent, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(ChatGPTDriver(sys.argv[1:]).main())
