"""tests.helpers.chatgpt_rig -- a scratch home with the ChatGPT sign-in pointed at the stand-in (Halo 3.6.0.51).

    with ChatGPTRig() as r:          # BRIDGE_TEST_HOME = a fresh temp dir, HALO_ENV_FILE inside it, the stand-in's
        r.signin()                   # seams set, the browser = a urllib follower (never a real browser)
        r.mock.scenario["responses"] = "401"

Every variable it touches (BRIDGE_TEST_HOME, BRIDGE_STATE_DIR, HALO_*) is put back on exit; the access-token cache and
the discovery cache are cleared on the way in and out; the callback listener takes any free port (never 1455).
"""

from __future__ import annotations

import os
import shutil
import tempfile
import urllib.request
from pathlib import Path

from tests.helpers.mock_chatgpt import MockChatGPT

_PREFIXES = ("HALO_", "BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")


def follow(url: str) -> bool:
    """The browser: GET the authorize URL and follow its redirect to the loopback."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=10) as resp:
        resp.read()
    return True


class ChatGPTRig:
    def __init__(self, *, browser=None, home=None):
        self.opened: list = []
        self.browser = browser
        self.given_home = home  # a home made elsewhere (tests.helpers.fake_home), removed by its maker

    def __enter__(self):
        self._saved = {k: v for k, v in os.environ.items() if k.startswith(_PREFIXES)}
        for k in list(self._saved):
            os.environ.pop(k, None)
        self.home = Path(self.given_home) if self.given_home else Path(tempfile.mkdtemp(prefix="halo-chatgpt-"))
        os.environ["BRIDGE_TEST_HOME"] = str(self.home)
        self.env_file = self.home / ".config" / "halo" / "env"
        os.environ["HALO_ENV_FILE"] = str(self.env_file)
        os.environ["HALO_NO_BROWSER"] = "1"
        os.environ.setdefault("BRIDGE_TEST_NO_BACKGROUND_NET", "1")
        self.mock = MockChatGPT().__enter__()
        os.environ.update(self.mock.env())
        from halo_harness.providers import chatgpt_auth, chatgpt_tokens
        chatgpt_tokens.forget_access()
        chatgpt_auth._DISCOVERY.clear()
        self._open, self._port, self._sleep = chatgpt_auth.OPEN_BROWSER, chatgpt_auth.FIRST_PORT, chatgpt_tokens.SLEEP
        chatgpt_auth.OPEN_BROWSER = self._browser
        chatgpt_auth.FIRST_PORT = 0
        chatgpt_tokens.SLEEP = lambda s: None
        return self

    def _browser(self, url: str) -> bool:
        self.opened.append(url)
        return (self.browser or follow)(url)

    def signin(self, **kw) -> dict:
        from halo_harness.providers.chatgpt_auth import signin
        return signin(say=lambda line: None, wait_s=kw.pop("wait_s", 10), **kw)

    def every_file_text(self) -> str:
        """Every file under the scratch home, as one text (for "no secret on disk outside the env file")."""
        out = []
        for p in self.home.rglob("*"):
            if p.is_file() and p != self.env_file:
                try:
                    out.append(p.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    pass
        return "\n".join(out)

    def __exit__(self, *exc):
        from halo_harness.providers import chatgpt_auth, chatgpt_tokens
        chatgpt_auth.OPEN_BROWSER, chatgpt_auth.FIRST_PORT, chatgpt_tokens.SLEEP = self._open, self._port, self._sleep
        chatgpt_tokens.forget_access()
        chatgpt_auth._DISCOVERY.clear()
        self.mock.__exit__(*exc)
        for k in [k for k in os.environ if k.startswith(_PREFIXES)]:
            os.environ.pop(k, None)
        os.environ.update(self._saved)
        if not self.given_home:
            shutil.rmtree(self.home, ignore_errors=True)
        return False
