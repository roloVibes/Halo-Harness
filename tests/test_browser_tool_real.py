"""tests.test_browser_tool_real -- the Browser tool with a real installed browser (3.6.0.6 W entry 3; the Linux VM and
every CI leg, which have Chrome): (1) through the TOOL: open a `file://` page and get its title, text and numbered
controls; click by number changes the text; type fills the box; screenshot writes a PNG into the session's
attachments folder; close; nothing left. (2) A REAL `halo -p` session, its model the suite's fake OpenAI upstream
scripted to call Browser (open, click, type, screenshot, close): the page opens in the real browser, is read, pressed
and pictured, and when halo has exited no process carries the browser's profile or the scratch home.
Run: python -m tests.test_browser_tool_real
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_browser_cdp import _Locked, _pages, _scratch, _tree_pids  # noqa: E402  (sets a scratch home first)
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
DONE = "BROWSER-REAL-DONE"
SCAN_S = 5.0


def _gone(needle: str, seconds: float = SCAN_S) -> list:
    end = time.monotonic() + seconds
    left = _tree_pids(needle)
    while left and time.monotonic() < end:
        time.sleep(0.2)
        left = _tree_pids(needle)
    return left


def _chrome_facts(path) -> str:
    """3.6.0.32 C2 (the macOS red C, instrumented, cause not known): on a failed start, Chrome's version and the
    updater processes seen now (macOS only: on Windows nothing is run, a browser window never opens)."""
    import subprocess
    if sys.platform != "darwin" or not path:
        return ""
    plist = Path(path).parents[1] / "Info.plist"
    try:
        version = subprocess.run(["/usr/libexec/PlistBuddy", "-c", "Print CFBundleShortVersionString", str(plist)],
                                 capture_output=True, text=True, timeout=10).stdout.strip()
        rows = [ln for ln in subprocess.run(["ps", "-axo", "pid,lstart,comm"], capture_output=True, text=True,
                                            timeout=10).stdout.splitlines() if "googleupdater" in ln or "ksinstall" in ln]
    except (OSError, subprocess.SubprocessError) as e:
        return f"; Chrome's facts not read: {type(e).__name__}"
    return f"; Chrome's version {version or 'not known'}; updater processes now: {rows[:6]}"


@test
def test_through_the_tool_a_real_page_is_read_pressed_typed_and_pictured(ctx: Ctx):
    from halo_harness.browser_find import find_browser
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    sess = Path(_scratch("browser-real-sess-")) / f"sess-real-{os.getpid()}"
    sess.mkdir(parents=True)
    c = ToolContext(cwd=sess, session_dir=sess, model_ref="ol:tiny:3b@lan")
    tool, url = T.BrowserTool(), _pages()
    profile = None
    with _Locked():
        try:
            out = tool.run({"action": "open", "url": url}, c).content
            b = T.browser_for(sess.name, start=False)
            profile = b.profile if b else None
            ok = ("Title: Halo test page" in out and "Hello from the W page" in out and "1. button: Press me" in out
                  and "2. text box: your name" in out and out.splitlines()[-1].startswith("Picture: "))
            ctx.check(f"open: title, text, numbered controls, picture, got {out[:300]!r}"
                      + ("" if ok else _chrome_facts(find_browser())), ok)
            out = tool.run({"action": "click", "target": "1"}, c).content
            ctx.check(f"click by number changes the text, got {out[:200]!r}", "after click" in out)
            out = tool.run({"action": "type", "target": "2", "text": "Ada", "enter": True}, c).content
            ctx.check(f"type fills the box, got {out[:200]!r}", "sent Ada" in out)
            shot = tool.run({"action": "screenshot"}, c).content
            path = json.loads(shot.splitlines()[0])["path"]
            ctx.check(f"screenshot: a PNG in the session's attachments folder, got {path}",
                      Path(path).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
                      and Path(path).parent.name == sess.name and Path(path).parent.parent.name == "attachments")
            out = tool.run({"action": "close"}, c).content
            ctx.check(f"close says so, got {out!r}", out == T.CLOSED)
        finally:
            T.close_for(sess.name)
    left = _gone(profile) if profile else ["no profile"]
    ctx.check(f"nothing left, got {left}", not left)


@test
def test_through_the_tool_a_file_frame_or_a_page_gone_to_a_denied_file_is_refused(ctx: Ctx):
    """3.6.0.48 (L966): with a real browser, Browser.frame_urls reads the live page and its frames, and a read or a
    screenshot of a page that frames a Read-denied file, or went to one by itself, is refused; the page that frames
    nothing denied is read as before."""
    from halo_harness import permissions as P
    from halo_harness.browser_find import find_browser
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    top = Path(_scratch("browser-real-frame-")).resolve()
    proj, secret = top / "proj", top / "secret"
    proj.mkdir()
    secret.mkdir()
    (secret / "k.txt").write_text("TOPSECRET-FRAME\n", encoding="utf-8")
    k_url = (secret / "k.txt").as_uri()
    (proj / "framed.html").write_text(f"<!doctype html><title>Framed</title><body><p>outer</p>"
                                      f"<iframe src=\"{k_url}\"></iframe></body>", encoding="utf-8")
    (proj / "plain.html").write_text("<!doctype html><title>Plain</title><body><p>plain page</p></body>",
                                     encoding="utf-8")
    deny = [P.parse_rule(f"Read(//{secret.as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]
    sess = Path(_scratch("browser-real-sess-")) / f"sess-frame-{os.getpid()}"
    sess.mkdir(parents=True)
    c = ToolContext(cwd=proj, session_dir=sess, model_ref="ol:tiny:3b@lan",
                    permission_engine=P.PermissionEngine(mode="auto", cwd=proj, deny_rules=deny))
    tool = T.BrowserTool()
    profile = None
    with _Locked():
        try:
            out = tool.run({"action": "open", "url": (proj / "plain.html").as_uri()}, c)
            b = T.browser_for(sess.name, start=False)
            profile = b.profile if b else None
            ctx.check(f"a plain file page in the project is read, got {out.content[:160]!r}",
                      not out.is_error and "plain page" in out.content)
            b.open((proj / "framed.html").as_uri())
            urls = b.frame_urls()
            ctx.check(f"frame_urls names the page and its frame, got {urls}",
                      any(u.endswith("framed.html") for u in urls) and any(u.endswith("k.txt") for u in urls))
            for action in ("read", "screenshot"):
                r = tool.run({"action": action}, c)
                ctx.check(f"{action} of a page that frames a denied file is refused, got {str(r.content)[:200]!r}",
                          r.is_error and "denied by rule" in str(r.content))
            b.open((proj / "plain.html").as_uri())
            tool.run({"action": "read"}, c)
            b.eval(f"location.href = {json.dumps(k_url)}")
            time.sleep(1.0)
            r = tool.run({"action": "read"}, c)
            ctx.check(f"a page that went to a denied file by itself is refused, got {str(r.content)[:200]!r}",
                      r.is_error and "TOPSECRET" not in str(r.content))
        finally:
            T.close_for(sess.name)
    left = _gone(profile) if profile else ["no profile"]
    ctx.check(f"nothing left, got {left}", not left)


@test
def test_through_the_tool_real_pages_answers_begin_with_what_happened(ctx: Ctx):
    """W batch 2 entry 1 through the TOOL: a new tab, a page's box, an endless load and a download each begin the
    answer with their line; the download lands in the session's attachments folder."""
    from halo_harness.browser_find import find_browser
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.screenshot import images_folder
    from tests.test_browser_cdp import _Site
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    sess = Path(_scratch("browser-real-sess2-")) / f"sess-pages-{os.getpid()}"
    sess.mkdir(parents=True)
    c = ToolContext(cwd=sess, session_dir=sess, model_ref="ol:tiny:3b@lan")
    tool = T.BrowserTool()
    with _Locked(), _Site() as site:
        try:
            tool.run({"action": "open", "url": site + "/tabs.html"}, c)
            out = tool.run({"action": "click", "target": "New tab"}, c).content
            ctx.check(f"a new tab: said first, its page read, got {out[:120]!r}",
                      out.splitlines()[0] == "A new tab opened; now on it." and "Title: Second" in out)
            tool.run({"action": "open", "url": site + "/boxes.html"}, c)
            out = tool.run({"action": "click", "target": "Alert"}, c).content
            ctx.check(f"a box: said first, the page went on, got {out[:120]!r}",
                      out.splitlines()[0] == "The page showed a box: 'Saved!' (accepted)." and "after alert" in out)
            out = tool.run({"action": "open", "url": site + "/slow.html"}, c).content
            ctx.check(f"an endless load: said first, the text that is there, got {out[:160]!r}",
                      out.splitlines()[0] == "The page was still loading after 15 s; this is what it shows so far."
                      and "the text that is there" in out)
            tool.run({"action": "open", "url": site + "/dl.html"}, c)
            out = tool.run({"action": "click", "target": "Get the report"}, c).content
            got = images_folder(sess.name) / "report.txt"
            ctx.check(f"a download: said first, in the session's attachments folder, got {out[:200]!r}",
                      out.splitlines()[0] == f"Downloaded: {got} (1 KiB)." and got.is_file())
        finally:
            T.close_for(sess.name)


def text_step(text: str) -> list:
    """One streamed assistant message (scripts/realcheck/fakes.py's shape)."""
    return [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
            {"choices": [{"index": 0, "delta": {"content": text}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]


def tool_step(*calls) -> list:
    """One assistant message calling tools: `calls` = (name, arguments, call id)."""
    tcs = [{"index": i, "id": cid, "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
           for i, (n, a, cid) in enumerate(calls)]
    return [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": tcs}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]


def _script(state: dict, steps: list):
    """The fake model: one Browser call per answer, `steps` in order, then DONE."""
    from tests.helpers.mock_openai import _finish

    def answer(h, body):
        msgs = (body or {}).get("messages") or []
        results = [m for m in msgs if isinstance(m, dict) and m.get("role") == "tool"]
        state["results"] = [m.get("content") for m in results]
        done = len(results)
        if done < len(steps):
            return _finish(h, tool_step(("Browser", steps[done], f"call_browser_{done}")))
        return _finish(h, text_step(DONE))
    return answer


def _home() -> "tuple[Path, Path, Path]":
    """A scratch halo home, its state folder and a project folder (removed when this run exits)."""
    d = Path(_scratch("browser-real-halo-"))
    home, proj, state_dir = d / "home", d / "proj", d / "home" / "state"
    for p in (home, proj, state_dir):
        p.mkdir(parents=True, exist_ok=True)
    return home, proj, state_dir


def _halo(home: Path, proj: Path, state_dir: Path, steps: list) -> "tuple[int, str, str, list]":
    """One real `halo -p` on `home`, its model the fake upstream calling Browser with `steps`: (exit code, stdout,
    stderr, the tool results the model got back). Ended in a `finally` if it is still running."""
    from tests.helpers.mock_openai import SCENARIOS, MockUpstream
    state: dict = {}
    saved = SCENARIOS.get("browserreal")
    SCENARIOS["browserreal"] = _script(state, steps)
    mock = MockUpstream()
    mock.models_response = {"data": [{"id": "mock/browserreal", "name": "browserreal", "context_length": 131072,
                                      "pricing": {"prompt": "0", "completion": "0"}, "supported_parameters": ["tools"]}]}
    mock.start()
    scrub = ("HALO_", "BRIDGE_", "OPENROUTER_", "ANTHROPIC_", "DATABRICKS_", "OPENAI_", "CLAUDE_")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(scrub)}
    env.update(HOME=str(home), USERPROFILE=str(home), BRIDGE_TEST_HOME=str(home), BRIDGE_STATE_DIR=str(state_dir),
               OLLAMA_HOST="http://127.0.0.1:9", HALO_NO_UPDATER="1", OPENROUTER_API_KEY="sk-or-test-not-a-key",
               BRIDGE_OPENROUTER_BASE_URL=mock.base_url, PYTHONPATH=str(ROOT))
    given = home / "systemp"  # the system's temp folder this halo sees (W batch 3: nothing of the browser may land there)
    given.mkdir(exist_ok=True)
    env.update(TMP=str(given), TEMP=str(given), TMPDIR=str(given))
    if sys.platform == "win32":  # a real Windows home has these; Chrome waits forever on a USERPROFILE without them
        appdata = home / "AppData"
        for sub in ("Local", "Roaming"):
            (appdata / sub).mkdir(parents=True, exist_ok=True)
        env.update(APPDATA=str(appdata / "Roaming"), LOCALAPPDATA=str(appdata / "Local"))
    if os.environ.get("HALO_CHROME"):
        env["HALO_CHROME"] = os.environ["HALO_CHROME"]
    if os.environ.get("HALO_TEST_NO_PROC"):
        env["HALO_TEST_NO_PROC"] = os.environ["HALO_TEST_NO_PROC"]
    p = None
    try:
        with _Locked():
            p = subprocess.Popen([sys.executable, "-m", "halo_harness", "-p", "open the test page and press on it",
                                  "--model", "or:mock/browserreal", "--permission-mode", "auto"], cwd=str(proj), env=env,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            out, err = p.communicate(timeout=240)
        return p.returncode, out, err, [r if isinstance(r, str) else json.dumps(r) for r in state.get("results") or []]
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.communicate(timeout=30)
        mock.stop()
        if saved is None:
            SCENARIOS.pop("browserreal", None)
        else:
            SCENARIOS["browserreal"] = saved


@test
def test_a_real_halo_session_drives_the_browser_and_leaves_nothing(ctx: Ctx):
    from halo_harness.browser_find import find_browser
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    home, proj, state_dir = _home()
    code, out, err, res = _halo(home, proj, state_dir, [
        {"action": "open", "url": _pages()},
        {"action": "click", "target": "1"},
        {"action": "type", "target": "your name", "text": "Ada", "enter": True},
        {"action": "screenshot"},
        {"action": "close"}])
    ctx.check(f"halo answered and exited 0, got {code} {out[-200:]!r} {err[-400:]!r}", code == 0 and DONE in out)
    ctx.check(f"five Browser results came back, got {len(res)}", len(res) == 5)
    if len(res) == 5:
        ctx.check(f"open read the real page, got {res[0][:200]!r}",
                  "Title: Halo test page" in res[0] and "1. button: Press me" in res[0])
        ctx.check(f"the press changed it, got {res[1][:160]!r}", "after click" in res[1])
        ctx.check(f"the typing and Enter reached it, got {res[2][:160]!r}", "sent Ada" in res[2])
        ctx.check(f"its picture was taken, got {res[3][:200]!r}", ".png" in res[3])
        ctx.check(f"closed, got {res[4]!r}", res[4] == "The browser is closed.")
        pics = list((state_dir / "attachments").glob("*/page-*.png"))
        ctx.check(f"the pictures are in the session's attachments folder, got {len(pics)}", len(pics) >= 4)
    profile = state_dir / "browser" / "profile"
    ctx.check("the session used Halo's kept profile, which stays", profile.is_dir())
    left = _gone(str(profile))
    ctx.check(f"no process carries the browser's profile, got {left}", not left)
    left = _gone(str(home))
    ctx.check(f"nothing of the session is left running, got {left}", not left)
    temps = sorted(os.listdir(home / "systemp"))  # on the base, Windows: scoped_dir<pid>_* of the browser (26 MB)
    ctx.check(f"nothing is left in the system's temp folder the session had, got {temps[:6]}", not temps)


class _CookiePage:
    """A page on 127.0.0.1 (port 0: the system picks a free one) for as long as the `with` lasts: a cookie needs an
    http address, a file:// page keeps none."""

    def __enter__(self) -> str:
        import http.server
        import threading

        class Page(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = b"<!doctype html><title>Sign-in page</title><p>a page that keeps a cookie</p>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        self.th = threading.Thread(target=self.srv.serve_forever, name="cookie-page", daemon=True)
        self.th.start()
        return f"http://127.0.0.1:{self.srv.server_address[1]}/"

    def __exit__(self, *exc):
        self.srv.shutdown()
        self.srv.server_close()
        self.th.join(10)


@test
def test_a_sign_in_on_the_kept_profile_outlives_a_session_that_ends_without_close(ctx: Ctx):
    """The kept profile is the default so that a sign-in made once is there next time. Session 1 signs in (a lasting
    cookie) and ends the normal way WITHOUT calling close; session 2 on the same home finds the cookie. The browser is
    ended by the session's own Browser.close, never by the quit's ledger stop: no "stopped: browser" line."""
    from halo_harness.browser_find import find_browser
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    home, proj, state_dir = _home()
    with _CookiePage() as url:
        code, out, err, res = _halo(home, proj, state_dir, [
            {"action": "open", "url": url},
            {"action": "js", "text": "document.cookie = 'signedin=yes; max-age=86400; path=/'; document.cookie"}])
        ctx.check(f"session 1 signed in and exited 0, got {code} {res[-1:]!r} {err[-300:]!r}",
                  code == 0 and len(res) == 2 and "signedin=yes" in res[1])
        ctx.check(f"session 1's end stopped nothing that was left over, got {err[-300:]!r}", "stopped:" not in err)
        left = _gone(str(home))
        ctx.check(f"session 1 left nothing running, got {left}", not left)
        code, out, err, res = _halo(home, proj, state_dir, [
            {"action": "open", "url": url},
            {"action": "js", "text": "'cookie=[' + document.cookie + ']'"},
            {"action": "close"}])
    ctx.check(f"session 2 exited 0, got {code} {err[-300:]!r}", code == 0 and len(res) == 3)
    ctx.check(f"session 2 is still signed in, got {res[1:2]!r}", len(res) > 1 and "cookie=[signedin=yes]" in res[1])
    left = _gone(str(home))
    ctx.check(f"nothing of either session is left running, got {left}", not left)


def _studio_session(rig, steps: list, how: str, server=None) -> "tuple[list, str]":
    """One session with no terminal that calls Browser with `steps` and is then ended `how`: "end" is Studio's own
    End session (the session's `shutdown`, what studio/sessions_api.py forwards); "stop" is Studio stopping (the
    session Studio started gets sessions_new_api.end_started, then the closing procedure's hard end of what is left).
    (the tool results, what happened)."""
    from tests.helpers.session_rig import wait_for
    rig.state_steps[:] = steps
    rig.results[:] = []
    if how == "stop":
        status, row = rig.api(server, "POST", "sessions/new", {"model": "or:mock/headless", "cwd": str(rig.proj)})
        if status != 202:
            return [], f"Studio did not start a session: {status} {row}"
        entry = rig.entry(row["session_id"])
        rig.pids.append(row["pid"])
    else:
        rig.start("--permission-mode", "auto")
        entry = wait_for(lambda: next((r for r in rig.rows() if r.get("pid") == rig.pids[-1]), None), 60, 0.1)
    if not entry:
        return [], f"the session never registered: {rig.child_log()[-600:]}"
    c = rig.client(entry)
    c.call("submit", text="open the page", when_busy="refuse")
    wait_for(lambda: len(rig.results) >= len(steps) and rig.idle(c, 5.0), 120, 0.3)
    got = list(rig.results)
    pid = entry["pid"]
    from halo_harness.bg_run import pid_alive
    if how == "stop":
        from halo_harness.studio.sessions_new_api import end_started
        end_started()
        said = "Studio's stop left the session running; the closing procedure ended it hard" if pid_alive(pid) else ""
        if pid_alive(pid):
            from halo_harness.children_stop import terminate
            terminate(pid, timeout=5.0)
    else:
        c.call("shutdown", by="the test", via="studio", reason="End session")
        said = "" if wait_for(lambda: not pid_alive(pid) or None, 30, 0.1) else "the session did not end in 30 s"
    return got, said


@test
def test_a_sign_in_outlives_studio_ending_the_session_and_studio_stopping(ctx: Ctx):
    """W batch 3 entry 2 (c) and (d): a session started the way Studio starts one signs in (a lasting cookie) and is
    ended WITHOUT the tool's close, by Studio's End session, and once by Studio stopping; each time the next session
    on the same home finds the cookie (Halo's kept profile) and nothing of the browser is left running."""
    from halo_harness.browser_find import find_browser
    from tests.helpers.headless_rig import HeadlessRig
    from tests.helpers.mock_openai import SCENARIOS, _finish
    if find_browser() is None:
        ctx.check("a browser on this machine", False)
        return
    rig = HeadlessRig()
    rig.state_steps, rig.results = [], []

    def answer(h, body):
        msgs = (body or {}).get("messages") or []
        results = [m.get("content") for m in msgs if isinstance(m, dict) and m.get("role") == "tool"]
        rig.results[:] = [r if isinstance(r, str) else json.dumps(r) for r in results]
        if len(results) < len(rig.state_steps):
            return _finish(h, tool_step(("Browser", rig.state_steps[len(results)], f"call_b_{len(results)}")))
        return _finish(h, text_step(DONE))
    SCENARIOS["headless"] = answer
    set_cookie = "document.cookie = 'signedin=yes; max-age=86400; path=/'; document.cookie"
    try:
        with _Locked(), _CookiePage() as url:
            server = rig.studio()
            rig.spawn_env()
            for how in ("end", "stop"):
                res, said = _studio_session(rig, [{"action": "open", "url": url}, {"action": "js", "text": set_cookie}],
                                            how, server)
                ctx.check(f"({how}) the session signed in, got {res[-1:]!r} {said}",
                          len(res) == 2 and "signedin=yes" in res[1])
                ctx.check(f"({how}) ended by its own way out (never the hard end), got {said!r}", not said)
                left = _gone(str(rig.state / "browser" / "profile"))
                ctx.check(f"({how}) nothing carries the kept profile after, got {left}", not left)
                res, said = _studio_session(rig, [{"action": "open", "url": url},
                                                  {"action": "js", "text": "'cookie=[' + document.cookie + ']'"},
                                                  {"action": "close"}], "end")
                ctx.check(f"({how}) the next session is still signed in, got {res[1:2]!r}",
                          len(res) > 1 and "cookie=[signedin=yes]" in res[1])
                # signed out again, so the second way out proves its own cookie
                _studio_session(rig, [{"action": "open", "url": url},
                                      {"action": "js", "text": "document.cookie = 'signedin=; max-age=0; path=/'"},
                                      {"action": "close"}], "end")
    finally:
        rig.close()
        left = rig.survivors()
        ctx.check(f"no session left running, got {left}", not left)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
