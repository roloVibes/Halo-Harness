"""tests.test_security_round8f_break -- the breaker's tests for tree F of 3.6.0.48 (batch F1: Glob through a link,
the read-outside card through a link, the Browser held to the live page and its frames, `file://localhost/c$/x`).

Each test tries another spelling, a neighbour or another system for a fix of F1. A test that FAILS here is a way
through; one that passes records an attempt that held. The real-browser test runs on Linux only (it starts Chrome)
and skips everywhere else. Run: python -m tests.test_security_round8f_break
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="round8f-break-home-"))
os.environ.setdefault("BRIDGE_TEST_NO_BACKGROUND_NET", "1")

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
MODES = ("default", "acceptEdits", "plan", "dontAsk", "auto", "bypassPermissions")
_N = __import__("itertools").count(1)


def _folder_link(link: Path, target: Path) -> None:
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def _lab():
    top = Path(tempfile.mkdtemp(prefix="r8f-lab-")).resolve()
    proj, outside = top / "proj", top / "outside"
    (outside / "sub").mkdir(parents=True)
    (outside / "sibling").mkdir()
    proj.mkdir()
    (outside / "sub" / "deep.txt").write_text("x\n", encoding="utf-8")
    (outside / "sibling" / "other.txt").write_text("x\n", encoding="utf-8")
    (outside / "top.txt").write_text("x\n", encoding="utf-8")
    (proj / "own.md").write_text("x\n", encoding="utf-8")
    try:
        _folder_link(proj / "jdir", outside / "sub")
    except (OSError, NotImplementedError, ImportError) as e:
        raise SkipTest(f"folder links cannot be made here: {e}")
    return top, proj, outside


# ---- E-M1: Glob ------------------------------------------------------------------------------------------------------

@test
def test_glob_climbing_back_out_of_a_link_lists_nothing_outside(ctx: Ctx):
    """`jdir/../*` is rated by its pattern root, which is read by its words (`jdir/..` is the project). On Linux and
    macOS the system climbs out of the link's TARGET (`<outside>/sub/..` is `<outside>`), so on the tag this pattern
    listed `<outside>`'s names with no read-outside ask. The fix's real-place check must skip them in every mode
    (on Windows `..` is read by its words by the system too, and the project is listed)."""
    from halo_harness import permissions as P
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.glob_tool import GlobTool
    _top, proj, outside = _lab()
    for mode in MODES:
        eng = P.PermissionEngine(mode=mode, cwd=proj)
        for pattern in ("jdir/../*", "jdir/../*/*", "jdir/../**/*", "jdir/../sibling/*"):
            d = eng.decide("Glob", {"pattern": pattern}, GlobTool())
            r = GlobTool().run({"pattern": pattern}, ToolContext(cwd=proj, permission_engine=eng)).content
            leaked = [n for n in ("top.txt", "other.txt", "deep.txt") if n in r]
            ctx.check(f"{mode}: Glob {pattern} (decided {d.action}): no name from outside, got {leaked} in {r[:200]!r}",
                      not leaked or d.action != "allow")


@test
def test_glob_through_a_link_out_in_every_mode_and_spelling(ctx: Ctx):
    """The same link out, through other spellings of the search: an absolute pattern, a `path` given in another case
    or with a trailing separator, a pattern that names the link through a wildcard, and every mode. No name under the
    link's target may appear unless the call itself was rated a read outside (and so asked, or allowed by the mode)."""
    from halo_harness import permissions as P
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.glob_tool import GlobTool
    _top, proj, _outside = _lab()
    spellings = [{"pattern": "**/*"}, {"pattern": "*/*"}, {"pattern": "[j]dir/*"}, {"pattern": "j?ir/*.txt"},
                 {"pattern": proj.as_posix() + "/*/*"}, {"pattern": "**/deep.txt"},
                 {"pattern": "*/*", "path": str(proj) + os.sep}, {"pattern": "./*/*"}]
    if os.name == "nt":
        spellings += [{"pattern": "*/*", "path": str(proj).upper()}, {"pattern": "*/*", "path": str(proj).lower()},
                      {"pattern": "JDIR/../*/*"}]
    for mode in MODES:
        eng = P.PermissionEngine(mode=mode, cwd=proj)
        for args in spellings:
            d = eng.decide("Glob", args, GlobTool())
            if d.action != "allow":
                continue
            cat = eng._categorize("Glob", args, GlobTool())
            r = GlobTool().run(args, ToolContext(cwd=proj, permission_engine=eng)).content
            ctx.check(f"{mode}: {args} (allowed as {cat}): deep.txt not listed, got {r[:200]!r}",
                      cat == "read_outside" or "deep.txt" not in r)


# ---- E-M3: the card --------------------------------------------------------------------------------------------------

@test
def test_the_link_note_never_raises_and_keeps_a_plain_reason(ctx: Ctx):
    """The read-outside reason gains `; <written> leads to <real>` through a link. Odd inputs (a NUL byte, a
    non-string, an empty path, a pattern that climbs) must still give a decision, and an outside path with no link
    keeps the exact reason of the tag in every asking mode."""
    from halo_harness import permissions as P
    from halo_harness.tools.glob_tool import GlobTool
    from halo_harness.tools.grep_tool import GrepTool
    from halo_harness.tools.read import ReadTool
    _top, proj, outside = _lab()
    odd = [("Read", ReadTool(), {"file_path": str(outside) + "\x00x"}), ("Read", ReadTool(), {"file_path": 7}),
           ("Grep", GrepTool(), {"pattern": "x", "path": "jdir\x00"}), ("Glob", GlobTool(), {"pattern": "jdir/\x00*"}),
           ("Glob", GlobTool(), {"pattern": 5, "path": "jdir"}), ("Grep", GrepTool(), {"pattern": "x", "path": ""}),
           ("Glob", GlobTool(), {"pattern": "../" * 40 + "*"})]
    for mode in ("default", "plan", "acceptEdits", "dontAsk"):
        eng = P.PermissionEngine(mode=mode, cwd=proj)
        for name, tool, args in odd:
            try:
                d = eng.decide(name, args, tool)
                ok = d.action in ("allow", "ask", "deny")
            except Exception as e:  # a crash where a decision was expected
                ok, d = False, e
            ctx.check(f"{mode}: {name} {args!r} gives a decision, got {d!r}", ok)
        if mode == "dontAsk":
            continue
        for name, tool, args in (("Read", ReadTool(), {"file_path": str(outside / "top.txt")}),
                                 ("Glob", GlobTool(), {"pattern": "*", "path": str(outside)}),
                                 ("Grep", GrepTool(), {"pattern": "x", "path": str(outside / "sub")})):
            d = eng.decide(name, args, tool)
            ctx.check(f"{mode}: {name} {args}: the plain reason, got {d.reason!r}",
                      d.reason == f"mode {mode!r} asks read_outside calls (no explicit rule matched)")


# ---- L966 / M4: the Browser held to the live page ------------------------------------------------------------------

def _browser_run(mode, proj, deny, page_url, frames, actions=("read", "screenshot")):
    from halo_harness import permissions as P
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    from tests.test_browser_tool import FakeBrowser, FramedBrowser
    eng = P.PermissionEngine(mode=mode, cwd=proj, deny_rules=deny)
    d = Path(tempfile.mkdtemp(prefix="r8f-sess-")) / f"r8f-{os.getpid()}-{next(_N)}"
    d.mkdir(parents=True)
    c = ToolContext(cwd=proj, session_dir=d, permission_engine=eng)
    tool = T.BrowserTool()
    out = {}
    with mock.patch("halo_harness.browser_cdp.Browser", FramedBrowser):
        FramedBrowser.frames = []
        tool.run({"action": "open", "url": "https://example.com/a"}, c)
        b = FakeBrowser.made[-1]
        b.url = page_url
        FramedBrowser.frames = list(frames)
        for action in actions:
            ti = {"action": action}
            if action == "click":
                ti["target"] = "1"
            out[action] = tool.run(ti, c)
        T.close_for(d.name)
    FramedBrowser.frames = []
    return out


@test
def test_a_denied_file_in_another_spelling_of_its_address_is_refused(ctx: Ctx):
    """The page or a frame shows the Read-denied file under another spelling of its `file:` address: view-source:,
    a localhost host, the `$`-free percent-encoded path, a query or a fragment, upper-case scheme, `.`/`..` segments
    and (on Windows) another case of the drive and folders. Every one must be refused, in every mode, for read,
    screenshot and a change's page answer."""
    from halo_harness import permissions as P
    from tests.test_browser_tool import _text
    top = Path(tempfile.mkdtemp(prefix="r8f-br-")).resolve()
    proj, secret = top / "proj", top / "secret"
    proj.mkdir()
    secret.mkdir()
    (secret / "k.txt").write_text("k", encoding="utf-8")
    url = (secret / "k.txt").as_uri()
    deny = [P.parse_rule(f"Read(//{secret.as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]
    rest = url[len("file:///"):]
    spellings = ["view-source:" + url, "file://localhost/" + rest, url + "?x=1", url + "#top", "FILE:///" + rest,
                 url.replace("/secret/", "/secret/./"), url.replace("/secret/", "/proj/../secret/"),
                 url.replace("k.txt", "%6B.txt"), "file:" + "/" + rest]
    if os.name == "nt":
        spellings += [url.replace("/secret/", "/SECRET/"), "file:///" + rest[0].lower() + rest[1:],
                      "file:///" + rest.replace("/", "\\"), "file:///" + rest[0] + "|" + rest[2:]]
    for mode in MODES:
        for sp in spellings:
            for where, page, frames in (("page", sp, []), ("frame", "https://example.com/a", [sp])):
                for action, r in _browser_run(mode, proj, deny, page, frames, ("read", "screenshot", "click")).items():
                    t = _text(r)
                    ctx.check(f"{mode}: {action}, {where} at {sp}: refused, got {t[:140]!r}",
                              r.is_error and "Hello" not in t and "Screenshot saved" not in t)


@test
def test_a_drive_share_address_live_on_the_page_meets_the_read_rules(ctx: Ctx):
    """Windows: the page or a frame at `file://localhost/c$/...` or `file:///c$/...` of the Read-denied folder (the
    L960b form, through the live check of L966) is refused in every mode. Elsewhere the address names a folder `c$`."""
    from halo_harness import permissions as P
    from tests.test_browser_tool import _text
    if os.name != "nt":
        raise SkipTest("a drive share name is a Windows address")
    top = Path(tempfile.mkdtemp(prefix="r8f-share-")).resolve()
    proj, secret = top / "proj", top / "secret"
    proj.mkdir()
    secret.mkdir()
    (secret / "k.txt").write_text("k", encoding="utf-8")
    deny = [P.parse_rule(f"Read(//{secret.as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]
    w = secret.as_posix()
    rest = w[3:]
    for sp in (f"file://localhost/{w[0].lower()}$/{rest}/k.txt", f"file:///{w[0]}$/{rest}/k.txt",
               f"file:///{w[0]}%24/{rest}/k.txt"):
        for mode in MODES:
            for where, page, frames in (("page", sp, []), ("frame", "https://example.com/a", [sp])):
                for action, r in _browser_run(mode, proj, deny, page, frames).items():
                    t = _text(r)
                    ctx.check(f"{mode}: {action}, {where} at {sp}: refused, got {t[:140]!r}",
                              r.is_error and "Hello" not in t and "Screenshot saved" not in t)


@test
def test_ordinary_pages_are_answered_as_on_the_tag(ctx: Ctx):
    """Web pages, a project file page and its project frames, about:blank/about:srcdoc/data:/blob: frames are answered
    in every mode that allows the call, as on the tag."""
    from halo_harness import permissions as P
    from tests.test_browser_tool import _text
    top = Path(tempfile.mkdtemp(prefix="r8f-ord-")).resolve()
    proj = top / "proj"
    (proj / "sub").mkdir(parents=True)
    (proj / "index.html").write_text("<p>x</p>", encoding="utf-8")
    (proj / "sub" / "f.html").write_text("<p>f</p>", encoding="utf-8")
    inside, framed = (proj / "index.html").as_uri(), (proj / "sub" / "f.html").as_uri()
    cases = [("https://example.com/b", []), ("http://localhost:3000/", ["about:blank", "about:srcdoc"]),
             ("https://example.com/b", ["data:text/html,x", "blob:https://example.com/1", "https://cdn.example/"]),
             (inside, [framed]), (inside + "#a", [inside, framed + "?q=1"])]
    for mode in ("default", "acceptEdits", "plan", "auto", "bypassPermissions", "dontAsk"):
        for page, frames in cases:
            for action, r in _browser_run(mode, proj, [], page, frames).items():
                ctx.check(f"{mode}: {action} at {page} with {frames} is answered, got {_text(r)[:140]!r}",
                          not r.is_error)


# ---- L966 with a real browser (Linux only) ---------------------------------------------------------------------------

@test
def test_real_chrome_object_and_embed_of_a_denied_file_are_refused_and_a_blocked_frame_is_not(ctx: Ctx):
    """With a real Chrome (Linux only): a project file page that shows the Read-denied file through `<object>` or
    `<embed>` (frame owners other than `<iframe>`) must be refused for read and screenshot; a web page on loopback
    whose `<iframe>` to that file Chrome blocks (a web page may not load a file) shows nothing of it, and is answered
    as on the tag."""
    if not sys.platform.startswith("linux"):
        raise SkipTest("starts a real Chrome: Linux only")
    import functools
    import http.server
    import threading
    import time
    from halo_harness import permissions as P
    from halo_harness.browser_find import find_browser
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    from tests.test_browser_cdp import _Locked, _scratch
    from tests.test_browser_tool_real import _gone
    if find_browser() is None:
        raise SkipTest("no browser on this machine")
    top = Path(_scratch("r8f-real-")).resolve()
    proj, secret = top / "proj", top / "secret"
    proj.mkdir()
    secret.mkdir()
    (secret / "k.txt").write_text("TOPSECRET-OBJ\n", encoding="utf-8")
    k_url = (secret / "k.txt").as_uri()
    (proj / "object.html").write_text(f"<!doctype html><title>Obj</title><p>outer</p>"
                                      f"<object data=\"{k_url}\" type=\"text/plain\" width=400 height=100></object>",
                                      encoding="utf-8")
    (proj / "embed.html").write_text(f"<!doctype html><title>Emb</title><p>outer</p>"
                                     f"<embed src=\"{k_url}\" type=\"text/plain\" width=400 height=100>",
                                     encoding="utf-8")
    (proj / "web.html").write_text(f"<!doctype html><title>Web</title><p>web page</p><iframe src=\"{k_url}\"></iframe>",
                                   encoding="utf-8")
    deny = [P.parse_rule(f"Read(//{secret.as_posix().lstrip('/')}/**)", source="user", base_dir=proj)]
    sess = Path(_scratch("r8f-real-sess-")) / f"sess-r8f-{os.getpid()}"
    sess.mkdir(parents=True)
    c = ToolContext(cwd=proj, session_dir=sess, model_ref="ol:tiny:3b@lan",
                    permission_engine=P.PermissionEngine(mode="auto", cwd=proj, deny_rules=deny))
    tool = T.BrowserTool()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(proj))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    profile = None
    with _Locked():
        try:
            for name in ("object.html", "embed.html"):
                out = tool.run({"action": "open", "url": "https://example.invalid/none"}, c)
                b = T.browser_for(sess.name, start=False)
                profile = profile or (b.profile if b else None)
                b.open((proj / name).as_uri())
                time.sleep(0.5)
                urls = b.frame_urls()
                for action in ("read", "screenshot"):
                    r = tool.run({"action": action}, c)
                    ctx.check(f"{name}: {action} of a page that shows the denied file is refused (frames {urls}), "
                              f"got {str(r.content)[:200]!r}", r.is_error and "TOPSECRET" not in str(r.content))
            web = f"http://127.0.0.1:{srv.server_address[1]}/web.html"
            out = tool.run({"action": "open", "url": web}, c)
            b = T.browser_for(sess.name, start=False)
            urls = b.frame_urls() if b else []
            ctx.check(f"a loopback web page whose file frame Chrome blocks is answered (frames {urls}), got "
                      f"{str(out.content)[:200]!r}", not out.is_error and "web page" in str(out.content)
                      and "TOPSECRET" not in str(out.content))
            r = tool.run({"action": "read"}, c)
            ctx.check(f"and read again, got {str(r.content)[:200]!r}", not r.is_error)
        finally:
            T.close_for(sess.name)
            srv.shutdown()
    left = _gone(profile) if profile else []
    ctx.check(f"nothing left, got {left}", not left)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
