"""tests.test_browser_tool -- the built-in Browser tool (halo_harness/tools/browser.py, 3.6.0.6 W entry 3), with Halo's
browser (browser_cdp.Browser) replaced by a stand-in: it is in every platform's tool list; each action's answer has
its shape (title, address, text, numbered controls, "Picture: <path>" after a change, the picture given to the model
by screenshot exactly as the Screenshot tool gives its own); no browser installed answers entry 1's one line and
starts nothing; the permission engine decides open/read/screenshot/close as WebFetch for the same address and the
rest as a change; its whole cost on the wire is at most 500 tokens; a lean session at 16,384 gets it by name only
and its tool block does not grow. Run: python -m tests.test_browser_tool
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="browser-tool-home-"))
os.environ.setdefault("BRIDGE_TEST_NO_BACKGROUND_NET", "1")

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_N = __import__("itertools").count(1)
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


class FakeBrowser:
    """browser_cdp.Browser's methods, on a two-page site in memory."""
    made: list = []

    def __init__(self, profile=None, show=None, **kw):
        self.notes, self.name, self.started, self.closed = [], "Google Chrome", 0, False
        self.url, self.state, self.typed = "about:blank", "before", ""
        self.want_show = bool(show)
        FakeBrowser.made.append(self)

    def start(self):
        self.started += 1
        if self.want_show and self.started == 1:
            self.notes.insert(0, "A browser window is open on your desktop.")
        return self

    def open(self, url, wait_s=15):
        self.url = url
        return "slow" not in url

    def page(self):
        return {"title": "Test page", "url": self.url, "text": f"Hello\n{self.state}"}

    def controls(self):
        return [{"n": 1, "kind": "button", "words": "Press me"}, {"n": 2, "kind": "text box", "words": "your name"}], 2

    def press(self, target):
        from halo_harness.browser_cdp import BrowserError
        if str(target) not in ("1", "Press me"):
            raise BrowserError(f"No control matches '{target}'. Call read to see the list.")
        self.state = "after click"

    def type_into(self, target, text, enter=False):
        self.state = f"typed {text}{' and Enter' if enter else ''}"

    def key(self, name):
        self.state = f"key {name}"

    def scroll(self, where):
        self.state = f"scrolled {where}"

    def back(self):
        self.url = "file:///first.html"

    def js(self, expr):
        return "3"

    def screenshot(self):
        return PNG

    def close(self):
        self.closed = True


def _ctx(session="sess-browser-1", vision=False):
    from halo_harness.tools.base import ToolContext
    d = Path(tempfile.mkdtemp(prefix="browser-tool-sess-")) / f"{session}-{os.getpid()}-{next(_N)}"
    d.mkdir(parents=True)
    return ToolContext(cwd=Path(tempfile.gettempdir()), session_dir=d, vision=vision, model_ref="ol:tiny:3b@lan")


def _text(res) -> str:
    return res.content if isinstance(res.content, str) else json.dumps(res.content)


@test
def test_every_platform_has_the_browser_tool(ctx: Ctx):
    from halo_harness.tools.registry import default_tools, known_tool_names
    for plat in ("win32", "linux", "darwin"):
        ctx.check(f"{plat}: Browser in default_tools()", "Browser" in [t.name for t in default_tools(plat)])
    ctx.check("Studio's tool names list it", "Browser" in known_tool_names())


@test
def test_each_action_answers_the_page_and_a_change_ends_with_its_picture(ctx: Ctx):
    from halo_harness.tools import browser as T
    tool, c = T.BrowserTool(), _ctx()
    FakeBrowser.made.clear()
    with mock.patch("halo_harness.browser_cdp.Browser", FakeBrowser):
        r = tool.run({"action": "read"}, c)
        ctx.check(f"read before open says what to do, got {_text(r)!r}", r.is_error and _text(r) == T.NOT_OPEN)
        r = tool.run({"action": "open", "url": "https://example.com/a"}, c)
        out = _text(r)
        lines = out.splitlines()
        ctx.check(f"open: title, address, text, controls, picture, got {out!r}",
                  lines[0] == "Title: Test page" and lines[1] == "Address: https://example.com/a" and "Hello" in out
                  and "1. button: Press me" in out and "2. text box: your name" in out
                  and lines[-1].startswith("Picture: ") and lines[-1].endswith("page-1.png"))
        pic = Path(lines[-1][len("Picture: "):])
        ctx.check(f"the picture is in the session's attachments folder, got {pic}",
                  pic.is_file() and pic.parent.name == c.session_dir.name and pic.parent.parent.name == "attachments")
        ctx.check("one browser for the session, started once per call", len(FakeBrowser.made) == 1)
        for inp, want in (({"action": "click", "target": "1"}, "after click"),
                          ({"action": "type", "target": "2", "text": "Ada", "enter": True}, "typed Ada and Enter"),
                          ({"action": "key", "text": "PageDown"}, "key PageDown"),
                          ({"action": "scroll", "text": "down"}, "scrolled down"),
                          ({"action": "back"}, "Address: file:///first.html"),
                          ({"action": "js", "text": "1 + 2"}, "Result: 3")):
            out = _text(tool.run(inp, c))
            ctx.check(f"{inp['action']}: {want!r} and a picture, got {out[-160:]!r}",
                      want in out and out.splitlines()[-1].startswith("Picture: "))
        out = _text(tool.run({"action": "read"}, c))
        ctx.check("read: the page, no new picture", "Title: Test page" in out and "Picture:" not in out)
        r = tool.run({"action": "click", "target": "Sign in"}, c)
        ctx.check(f"a miss is a plain sentence, got {_text(r)!r}",
                  r.is_error and _text(r) == "No control matches 'Sign in'. Call read to see the list.")
        # batch 2 (rewritten to the truth: `show` was "not built yet" in batch 1): show restarts the session's
        # headless browser as a window, keeping no state; the answer begins with the window's line, then the load's
        out = _text(tool.run({"action": "open", "url": "https://example.com/slow", "show": True}, c))
        ctx.check(f"show: a window, said first; a slow load is said next, got {out[:240]!r}",
                  out.splitlines()[:2] == ["A browser window is open on your desktop.",
                                           "The page was still loading after 15 s; this is what it shows so far."])
        ctx.check("the headless one was ended and a shown one started",
                  FakeBrowser.made[0].closed and FakeBrowser.made[-1].want_show and len(FakeBrowser.made) == 2)
        tool.run({"action": "open", "url": "https://example.com/c", "show": True}, c)
        ctx.check("a shown one is kept for the next show", len(FakeBrowser.made) == 2)
        shot = tool.run({"action": "screenshot"}, c)
        body = _text(shot)
        ctx.check(f"screenshot: a model that cannot see gets the path and the note, got {body[:200]!r}",
                  "cannot see images" in body and "page-" in body)
        c2 = _ctx("sess-browser-1b", vision=True)
        tool.run({"action": "open", "url": "https://example.com/b"}, c2)
        seen = tool.run({"action": "screenshot"}, c2)
        ctx.check("a model that sees gets the image block", isinstance(seen.content, list)
                  and seen.content[1]["type"] == "image" and seen.content[0]["text"].startswith("Screenshot saved at"))
        b = FakeBrowser.made[1]
        r = tool.run({"action": "close"}, c)
        ctx.check(f"close ends it now and says so, got {_text(r)!r}", _text(r) == T.CLOSED and b.closed)
        T.close_for(c2.session_dir.name)


@test
def test_pictures_keep_the_newest_twenty(ctx: Ctx):
    from halo_harness.tools import browser as T
    tool, c = T.BrowserTool(), _ctx("sess-browser-20")
    with mock.patch("halo_harness.browser_cdp.Browser", FakeBrowser):
        for i in range(23):
            tool.run({"action": "scroll", "text": "down"} if i else {"action": "open", "url": "https://e.com"}, c)
        T.close_for(c.session_dir.name)
    from halo_harness.tools.screenshot import images_folder
    names = sorted(int(p.stem.split("-")[1]) for p in images_folder(c.session_dir.name).glob("page-*.png"))
    ctx.check(f"the newest 20 kept, got {names}", names == list(range(4, 24)))


@test
def test_a_browser_steps_words_come_from_one_place_for_the_card_and_live(ctx: Ctx):
    """W batch 2 entry 2: a Browser call's row reads, by action, the words below, in the terminal's tool card
    (Tool.summary) and in Studio's Live rows (agent_transcript.tool_label); the typed text is not in them."""
    from halo_harness.agent.agent_transcript import tool_label
    from halo_harness.tools import browser as T
    tool = T.BrowserTool()
    for inp, want in (({"action": "open", "url": "https://example.com/a"}, "Browser open https://example.com/a"),
                      ({"action": "read"}, "Browser read"),
                      ({"action": "click", "target": "Press me"}, "Browser click Press me"),
                      ({"action": "type", "target": "2", "text": "my secret words"}, "Browser type into 2"),
                      ({"action": "screenshot"}, "Browser screenshot"),
                      ({"action": "close"}, "Browser close")):
        ctx.check(f"the card: {want!r}, got {tool.summary(inp)!r}", tool.summary(inp) == want)
        ctx.check(f"Live: 'Browser: ' + the same words, got {tool_label('Browser', inp)!r}",
                  tool_label("Browser", inp) == "Browser: " + want[len("Browser "):])
    ctx.check("the typed text is in neither", "secret" not in tool.summary({"action": "type", "target": "2",
                                                                           "text": "my secret words"}))


@test
def test_a_window_on_request_or_by_the_setting_and_none_where_there_is_no_display(ctx: Ctx):
    """W batch 2 entry 2: `show` (or `browser.window` = shown) starts the browser WITHOUT the headless switch and the
    first answer says a window is open; with no display it says so and runs headless. No window is opened here."""
    from halo_harness import browser_cdp as B
    with mock.patch("halo_harness.theme.get_config_value", lambda k, default=None: default):
        ctx.check("unset: hidden", B.window_setting() == "hidden" and B.Browser("clean").want_show is False)
    with mock.patch("halo_harness.theme.get_config_value",
                    lambda k, default=None: "shown" if k == "browser.window" else default):
        ctx.check("the setting shown: every browser wants a window", B.Browser("clean").want_show is True)
    for display, head, want in ((True, False, B.WINDOW_OPEN), (False, True, B.NO_DISPLAY)):
        b = B.Browser("clean", show=True, exe="/opt/chrome")
        b.profile, b.notes = "/h/browser/clean-1", []
        with mock.patch.object(B, "has_display", lambda: display):
            b._pick_window()
        argv = b.argv()
        ctx.check(f"display {display}: headless {head}, got {argv}", ("--headless=new" in argv) is head)
        ctx.check(f"display {display}: the first line {want!r}, got {b.notes}", b.notes == [want])
    ctx.check("a headless one by default", "--headless=new" in B.Browser("clean", show=False, exe="/x").argv())
    ctx.check("the two lines word for word",
              B.WINDOW_OPEN == "A browser window is open on your desktop."
              and B.NO_DISPLAY == "No display here: the browser runs without a window.")


@test
def test_what_real_pages_do_is_said_first_word_for_word(ctx: Ctx):
    """W batch 2 entry 1: the lines an answer begins with (a page's box, a new tab, a load that did not end, a
    download), word for word, and the order they come in."""
    from halo_harness import browser_cdp as B
    from halo_harness.tools import browser as T
    ctx.check("a box", B.box_line("Are you\n sure?") == "The page showed a box: 'Are you sure?' (accepted).")
    ctx.check("a new tab", B.NEW_TAB == "A new tab opened; now on it.")
    ctx.check("a load", B.STILL_LOADING == "The page was still loading after 15 s; this is what it shows so far.")
    ctx.check("a download", B.downloaded_line("/a/report.pdf", 2048) == "Downloaded: /a/report.pdf (2 KiB).")
    ctx.check("limits: 15 s a load, 5 s a control", B.LOAD_WAIT_S == 15.0 and B.CONTROL_WAIT_S == 5.0)
    fb = FakeBrowser()
    fb.notes = [B.box_line("hi"), B.NEW_TAB]
    out = T.page_answer(fb, _ctx("sess-first"), loaded=False).splitlines()
    ctx.check(f"in the order they happened, then the load, then the page, got {out[:4]}",
              out[:4] == ["The page showed a box: 'hi' (accepted).", B.NEW_TAB, B.STILL_LOADING, "Title: Test page"])
    props = T.BrowserTool().input_schema["properties"]
    ctx.check("nothing new offered to a model", sorted(props) == ["action", "enter", "show", "target", "text", "url"])


@test
def test_no_browser_answers_the_one_line_and_starts_nothing(ctx: Ctx):
    from halo_harness.tools import browser as T
    started = []
    c = _ctx("sess-none")
    with mock.patch("halo_harness.browser_find.find_browser", lambda **k: None), \
            mock.patch.dict(os.environ, {"HALO_CHROME": ""}), \
            mock.patch("halo_harness.subprocess_safe.Popen", lambda *a, **k: started.append(a)):
        r = T.BrowserTool().run({"action": "open", "url": "https://example.com"}, c)
        T.close_for(c.session_dir.name)
    ctx.check(f"the line of entry 1, got {_text(r)!r}", r.is_error and _text(r) == (
        "No browser found: install Google Chrome, Chromium, Microsoft Edge or Brave, or set HALO_CHROME to a "
        "browser's path. Halo downloads none."))
    ctx.check("nothing started", not started)


@test
def test_permissions_open_read_as_webfetch_and_a_press_as_a_change(ctx: Ctx):
    from halo_harness import permissions as P
    from halo_harness.tools.browser import BrowserTool
    cwd = Path(tempfile.gettempdir())
    tool = BrowserTool()
    tool._page_url = "https://example.com/page"
    from halo_harness.tools import browser as T
    T._LAST["url"] = tool._page_url  # what the card's suggestion reads (the last address in this process)
    for mode in ("default", "acceptEdits", "plan", "dontAsk", "auto", "bypassPermissions"):
        eng = P.PermissionEngine(mode=mode, cwd=cwd)
        web = eng.decide("WebFetch", {"url": "https://example.com/page", "prompt": "x"}).action
        for action in ("open", "read", "screenshot", "close"):
            inp = {"action": action, "url": "https://example.com/page"} if action == "open" else {"action": action}
            got = eng.decide("Browser", inp, tool).action
            ctx.check(f"{mode}: {action} decided as WebFetch ({web}), got {got}", got == web)
        bash = eng.decide("Bash", {"command": "npm install"}).action
        for action in ("click", "type", "key", "scroll", "back", "js"):
            got = eng.decide("Browser", {"action": action, "target": "1", "text": "x"}, tool).action
            ctx.check(f"{mode}: {action} decided as a change (as a Bash that changes something, {bash}), got {got}", got == bash)
    eng = P.PermissionEngine(mode="default", cwd=cwd,
                             allow_rules=[P.parse_rule("Browser(domain:example.com)", source="user")])
    ctx.check("Browser(domain:example.com) allows open there",
              eng.decide("Browser", {"action": "open", "url": "https://example.com/x"}, tool).action == "allow")
    ctx.check("and read of the page open there",
              eng.decide("Browser", {"action": "read"}, tool).action == "allow")
    ctx.check("never another domain",
              eng.decide("Browser", {"action": "open", "url": "https://other.org/"}, tool).action == "ask")
    ctx.check("a rule that is not domain: is invalid, as WebFetch's",
              P.parse_rule("Browser(example.com)", source="user").kind == "invalid")
    d = P.PermissionEngine(mode="default", cwd=cwd).decide("Browser", {"action": "click", "target": "1"}, tool)
    ctx.check(f"the card's suggested rule is the page's domain, got {d.suggested_rule}",
              d.suggested_rule == "Browser(domain:example.com)")
    ctx.check("permission_content is '<action> <address>'",
              tool.permission_content({"action": "click", "target": "1"}) == "click https://example.com/page"
              and tool.permission_content({"action": "open", "url": "https://a.b/"}) == "open https://a.b/")


@test
def test_a_file_address_is_decided_as_a_read_of_its_path(ctx: Ctx):
    """3.6.0.46 listeners:LF-1: a `file:` address names a local file, so opening it (and reading or screenshotting
    the page it leaves) is decided as a Read of that path as well as a web read, the stricter of the two: plan mode
    asks for a file outside the working folders, a Read deny covers it, a `domain:` rule never matches it. Any other
    scheme but http, https and about:blank is a change. A file inside the folder is decided as before."""
    from halo_harness import permissions as P
    from halo_harness.tools.browser import BrowserTool
    root = Path(tempfile.mkdtemp(prefix="browser-file-"))
    proj, outside = root / "proj", root / "outside"
    proj.mkdir()
    outside.mkdir()
    (proj / "page.html").write_text("<p>x</p>", encoding="utf-8")
    (outside / "secret.txt").write_text("k", encoding="utf-8")
    inside_url, outside_url = (proj / "page.html").as_uri(), (outside / "secret.txt").as_uri()
    tool = BrowserTool()
    for url in (outside_url, outside_url.replace("file:///", "file://localhost/", 1), "FILE:" + outside_url[5:],
                "view-source:" + outside_url):
        got = P.PermissionEngine(mode="plan", cwd=proj).decide("Browser", {"action": "open", "url": url}, tool).action
        ctx.check(f"plan: open {url} is not allowed, got {got}", got != "allow")
    tool._page_url = outside_url
    for action in ("read", "screenshot"):
        got = P.PermissionEngine(mode="plan", cwd=proj).decide("Browser", {"action": action}, tool).action
        ctx.check(f"plan: {action} of a file page outside is not allowed, got {got}", got != "allow")
    tool._page_url = "https://example.com/page"
    for mode in ("default", "plan", "auto"):
        eng = P.PermissionEngine(mode=mode, cwd=proj)
        got = eng.decide("Browser", {"action": "open", "url": inside_url}, tool).action
        web = eng.decide("Browser", {"action": "open", "url": "https://example.com/"}, tool).action
        ctx.check(f"{mode}: a file inside the folder is decided as a web read ({web}), got {got}", got == web)
    deny = [P.parse_rule(f"Read(//{outside.resolve().as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]
    for mode in ("default", "plan", "auto"):
        got = P.PermissionEngine(mode=mode, cwd=proj, deny_rules=deny).decide(
            "Browser", {"action": "open", "url": outside_url}, tool).action
        ctx.check(f"{mode}: a Read deny covers a file: address, got {got}", got == "deny")
    eng = P.PermissionEngine(mode="default", cwd=proj,
                             allow_rules=[P.parse_rule("Browser(domain:localhost)", source="user")])
    got = eng.decide("Browser", {"action": "open", "url": "file://localhost/etc/passwd"}, tool).action
    ctx.check(f"Browser(domain:localhost) does not allow file://localhost/..., got {got}", got != "allow")
    ok = eng.decide("Browser", {"action": "open", "url": "http://localhost:3000/"}, tool).action
    ctx.check(f"and still allows http://localhost:3000/, got {ok}", ok == "allow")
    ctx.check("domain_rule_matches reads http(s) only",
              not P.domain_rule_matches("domain:localhost", "file://localhost/x")
              and P.domain_rule_matches("domain:localhost", "https://localhost/x"))
    for url in ("javascript:alert(1)", "chrome://settings", "data:text/html,<p>x</p>"):
        got = P.PermissionEngine(mode="plan", cwd=proj).decide("Browser", {"action": "open", "url": url}, tool).action
        ctx.check(f"plan: open {url} is a change, not a web read, got {got}", got == "deny")
    for url in ("about:blank", "example.com", "https://example.com/"):
        got = P.PermissionEngine(mode="plan", cwd=proj).decide("Browser", {"action": "open", "url": url}, tool).action
        ctx.check(f"plan: open {url} is still a web read, got {got}", got == "allow")


class FramedBrowser(FakeBrowser):
    """A stand-in whose page can go to another address by itself, and can hold frames (Page.getFrameTree)."""
    frames: list = []

    def frame_urls(self):
        return [self.url] + list(FramedBrowser.frames)


@test
def test_a_read_or_screenshot_is_held_to_the_live_page_and_its_frames(ctx: Ctx):
    """3.6.0.48 (L966 / A-path M4): Browser read and screenshot were decided on the address Halo noted at the end of
    the previous call; a page that went to a `file:` address by itself since, or showed one in a frame, gave that
    file's text or picture with no Read rule asked. Before a page's text or picture is answered, the live address and
    every frame's address that is a `file:` address other than the one decided is decided as a Read of its path:
    denied, or one that would ask, is refused (the refusal says to open the address). Web pages, frames that are not
    files, and the file page the call was decided on are answered as before."""
    from halo_harness import permissions as P
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    root = Path(tempfile.mkdtemp(prefix="browser-live-")).resolve()
    proj, secret, outside = root / "proj", root / "secret", root / "outside"
    for d in (proj, secret, outside):
        d.mkdir()
    (proj / "page.html").write_text("<p>x</p>", encoding="utf-8")
    (secret / "k.txt").write_text("k", encoding="utf-8")
    (outside / "o.txt").write_text("o", encoding="utf-8")
    secret_url, inside_url, outside_url = ((secret / "k.txt").as_uri(), (proj / "page.html").as_uri(),
                                           (outside / "o.txt").as_uri())
    deny = [P.parse_rule(f"Read(//{secret.as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]

    def run(mode, url, frames, actions=("read", "screenshot"), session="live"):
        eng = P.PermissionEngine(mode=mode, cwd=proj, deny_rules=deny)
        d = Path(tempfile.mkdtemp(prefix="browser-live-sess-")) / f"{session}-{os.getpid()}-{next(_N)}"
        d.mkdir(parents=True)
        c = ToolContext(cwd=proj, session_dir=d, permission_engine=eng)
        tool = T.BrowserTool()
        out = {}
        with mock.patch("halo_harness.browser_cdp.Browser", FramedBrowser):
            FramedBrowser.frames = []
            tool.run({"action": "open", "url": "https://example.com/a"}, c)
            b = FakeBrowser.made[-1]
            b.url = url  # the page went there by itself
            FramedBrowser.frames = list(frames)
            for action in actions:
                before = eng.decide("Browser", {"action": action}, tool).action
                out[action] = (before, tool.run({"action": action}, c))
            T.close_for(d.name)
        return out

    for mode in ("default", "plan", "auto", "dontAsk"):
        for url, frames in ((secret_url, []), ("https://example.com/a", [secret_url]),
                            ("https://example.com/a", ["about:srcdoc", secret_url.replace("file:///", "file://localhost/", 1)])):
            for action, (before, r) in run(mode, url, frames).items():
                ctx.check(f"{mode}: {action} with the page at {url} and frames {frames}: decided {before} on the noted"
                          f" address, refused now, got {_text(r)[:160]!r}",
                          r.is_error and "Hello" not in _text(r) and "Screenshot saved" not in _text(r)
                          and "denied by rule" in _text(r))
    for action, (before, r) in run("plan", outside_url, []).items():
        ctx.check(f"plan: {action} of a page that went outside the folder (a read that would ask) is refused and "
                  f"says to open it, got {_text(r)[:200]!r}",
                  r.is_error and "Hello" not in _text(r) and "open" in _text(r) and outside_url in _text(r))
    for mode in ("default", "plan", "auto"):
        for url, frames in (("https://example.com/b", []), ("https://example.com/b", ["about:blank", "https://x.example/"]),
                            (inside_url, []), ("https://example.com/b", [inside_url])):
            for action, (before, r) in run(mode, url, frames).items():
                ctx.check(f"{mode}: {action} at {url} with frames {frames} is answered as before, got {_text(r)[:160]!r}",
                          not r.is_error)
    # the file page the call itself was decided on is not asked again (an open approved on its card is answered)
    eng = P.PermissionEngine(mode="default", cwd=proj, deny_rules=deny)
    d = Path(tempfile.mkdtemp(prefix="browser-live-sess-")) / f"open-{os.getpid()}-{next(_N)}"
    d.mkdir(parents=True)
    c = ToolContext(cwd=proj, session_dir=d, permission_engine=eng)
    tool = T.BrowserTool()
    with mock.patch("halo_harness.browser_cdp.Browser", FramedBrowser):
        FramedBrowser.frames = []
        r = tool.run({"action": "open", "url": outside_url}, c)
        ctx.check(f"default: an open of a file outside (asked and approved on its card) is answered, got "
                  f"{_text(r)[:120]!r}", not r.is_error and "Hello" in _text(r))
        r = tool.run({"action": "read"}, c)
        ctx.check(f"and a read of that same page, got {_text(r)[:120]!r}", not r.is_error and "Hello" in _text(r))
        T.close_for(d.name)
    FramedBrowser.frames = []


@test
def test_a_file_address_with_no_slash_is_rooted_as_a_browser_roots_it(ctx: Ctx):
    """3.6.0.46 listeners:LF-1 (the breaker's round): the WHATWG parser a browser uses roots a `file:` path that has
    no slash after the scheme (`file:etc/passwd` is file:///etc/passwd); Halo read it as a path relative to the cwd.
    On Linux and macOS a host in a file: address is no other machine, so its path is the local path too."""
    import os
    from halo_harness import permissions as P
    from halo_harness.tools.browser import BrowserTool
    kind, path = P.browser_address_kind("file:etc/passwd")
    ctx.check(f"file:etc/passwd is the rooted /etc/passwd, got {kind} {path}",
              kind == "file" and str(path).replace("\\", "/") == "/etc/passwd")
    proj = Path(tempfile.mkdtemp(prefix="browser-rel-"))
    tool = BrowserTool()
    deny = [P.parse_rule("Read(//etc/**)", source="user", base_dir=proj)]
    urls = ["file:etc/passwd", "FILE:etc/passwd", "view-source:file:etc/passwd", "file:/etc/passwd", "file:///etc/passwd"]
    if os.name != "nt":
        urls += ["file:////etc/passwd", "file://127.0.0.1/etc/passwd", "file://x.localhost/etc/passwd",
                 "file://[::1]/etc/passwd"]
    for mode in ("default", "plan", "auto", "dontAsk"):
        for url in urls:
            got = P.PermissionEngine(mode=mode, cwd=proj, deny_rules=deny).decide(
                "Browser", {"action": "open", "url": url}, tool).action
            ctx.check(f"{mode}: open {url} is denied by Read(//etc/**), got {got}", got == "deny")
    for url in ("file:etc/passwd", "file:Users/u/.ssh/id_rsa"):
        got = P.PermissionEngine(mode="plan", cwd=proj).decide("Browser", {"action": "open", "url": url}, tool).action
        ctx.check(f"plan: open {url} (outside the folder) is not allowed, got {got}", got != "allow")


@test
def test_its_whole_cost_on_the_wire_is_at_most_500_tokens_and_the_description_says_webfetch(ctx: Ctx):
    from halo_harness.agent.prompt_diet import wire_tokens
    from halo_harness.tools.browser import BrowserTool
    defn = BrowserTool().definition()
    n = wire_tokens(defn)
    ctx.check(f"at most 500 tokens on the wire, got {n}", n <= 500)
    desc = defn["description"]
    ctx.check(f"at most three sentences, got {desc!r}", desc.count(". ") + 1 <= 3)
    ctx.check("it names WebFetch as the faster way", "WebFetch is faster" in desc)
    ctx.check("the ten actions", defn["input_schema"]["properties"]["action"]["enum"] == [
        "open", "read", "click", "type", "key", "scroll", "back", "js", "screenshot", "close"])


@test
def test_a_lean_session_at_16384_gets_browser_by_name_only(ctx: Ctx):
    from types import SimpleNamespace
    from halo_harness.agent.prompt_diet import by_name_line, diet
    from halo_harness.tools.registry import ToolRegistry, default_tools
    defs = ToolRegistry(default_tools("linux")).definitions()
    without = [d for d in defs if d["name"] != "Browser"]
    for window in (16384, 8192):
        s = SimpleNamespace(_measure_window=window, _measure_platform="linux")
        kept, dropped = diet(s, defs, "open a page", platform="linux")
        kept0, _d0 = diet(s, without, "open a page", platform="linux")
        ctx.check(f"{window}: Browser left out of the block", "Browser" in dropped and
                  "Browser" not in [d["name"] for d in kept])
        ctx.check(f"{window}: the block is unchanged by one token",
                  json.dumps(kept, sort_keys=True) == json.dumps(kept0, sort_keys=True))
        ctx.check(f"{window}: the by-name line names it", "Browser" in by_name_line(dropped))
    s = SimpleNamespace(_measure_window=32768, _measure_platform="linux")
    kept, dropped = diet(s, defs, "open a page", platform="linux")
    ctx.check(f"32,768: in the block when the 4,500 budget holds it, dropped {dropped}",
              "Browser" in [d["name"] for d in kept])


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
