"""tests.test_path_click_studio -- Halo 3.6.0.39 (the owner: "I want to click on files in the chat of halo harness and
then it open a browser to where that file is. So tired of copying locations. It should work for Linux Kali, macOS, and
windows"): Studio's half, with no browser.

* lib/fullPaths.ts answers the one table of forms (tests/fixtures/path_candidates.json) that the terminal's grammar
  (tui/path_click.py) answers too, and stays fast on a long row (node).
* POST files/reveal takes a short name with the session's id: the server finds the session's starting folder from its
  registry row (one plain read; the page never sends a folder), `look` only asks whether it is there, and a session
  that is unknown or private has no folder. The exact bodies, the owner proof and the loopback rule hold; no path is
  ever logged.
* The Prompt panel draws its paths through PathText and draws again only the row a frame changed (by the source).

halo_harness.reveal.reveal and reveal.target_in are stand-ins here (set as module attributes, put back after): nothing
opens, and these tests run before the terminal's half lands.
Run: python -m tests.test_path_click_studio
"""
from __future__ import annotations

import io
import json
import logging
import os
import sys
import tempfile
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
UI = REPO / "halo_harness" / "studio" / "ui" / "src"
FULL_PATHS = UI / "lib" / "fullPaths.ts"
TABLE = REPO / "tests" / "fixtures" / "path_candidates.json"
_MISSING = object()

TABLE_JS = """
const m = await import(%s);
const rows = %s;
const out = [];
for (const row of rows) {
  for (const os of row.os === "both" ? ["windows", "posix"] : [row.os]) {
    const parts = m.pathParts(row.text, os);
    const cands = [], spans = [];
    let at = 0;
    for (const p of parts) {
      if (p.path !== undefined || p.rel !== undefined) {
        cands.push([p.text, p.path !== undefined ? p.path : p.rel, p.path !== undefined ? "F" : "S"]);
        spans.push([at, at + p.text.length]);
      }
      at += p.text.length;
    }
    const covered = row.never.filter((w) => {
      for (let i = row.text.indexOf(w); i >= 0; i = row.text.indexOf(w, i + 1))
        if (spans.some(([a, b]) => i < b && i + w.length > a)) return true;
      return false;
    });
    out.push({os, text: row.text, joined: parts.map((p) => p.text).join("") === row.text, cands, covered});
  }
}
console.log(JSON.stringify(out));
"""

SPEED_JS = """
const m = await import(%s);
const words = ["see", "src/app%%d.py:12", "and", "README%%d.md,", "the", "v9.9.9", "e.g.", "km/h", "/srv/work/a%%d.md",
               "foo.bar()", "(./run%%d)", "and/or", "x"];
let text = "", n = 0;
while (text.length < 20000) { const w = words[n %% words.length].replace("%%d", String(n)); text += w + " "; n++; }
text = text.slice(0, 20000);
const out = {};
for (const os of ["posix", "windows"]) {
  const times = [];
  let parts = [];
  for (let k = 0; k < 5; k++) {
    const t0 = performance.now();
    parts = m.pathParts(text, os);
    times.push(performance.now() - t0);
  }
  times.sort((a, b) => a - b);
  out[os] = {median: times[2], cands: parts.filter((p) => p.path !== undefined || p.rel !== undefined).length,
             joined: parts.map((p) => p.text).join("") === text};
}
const worst = "(a.b ".repeat(4000) + "a/".repeat(2000) + ".".repeat(4000);
const t0 = performance.now(); m.pathParts(worst, "windows"); out.worst = performance.now() - t0;
console.log(JSON.stringify(out));
"""


def _node(js: str):
    from tests.helpers import node_ts
    got = node_ts.run(js)
    if not got:
        raise SkipTest("no node that runs .ts")
    return got


@test
def test_the_shared_table_of_forms_holds_in_node(ctx: Ctx):
    """B8: every row of the one table, on its platform (both for 'both'): the candidates in order, each drawn (a line
    tail included) and sent (the tail left off), a full path as `path`, a short name as `rel`; the parts joined are the
    text; no `never` word is covered by a candidate."""
    rows = json.loads(TABLE.read_text(encoding="utf-8"))["rows"]
    got = _node(TABLE_JS % (json.dumps(FULL_PATHS.resolve().as_uri()), json.dumps(rows)))
    want = []
    for row in rows:
        for os_ in (("windows", "posix") if row["os"] == "both" else (row["os"],)):
            want.append((os_, row["text"], [[d, s, "F" if k == "F" else "S"] for d, s, k in row["parts"]]))
    ctx.check(f"one answer for each row and platform, got {len(got)} of {len(want)}", len(got) == len(want))
    for (os_, text, parts), g in zip(want, got):
        ctx.check(f"{os_} {text!r}: the candidates {parts}, got {g.get('cands')}", g.get("cands") == parts)
        ctx.check(f"{os_} {text!r}: the parts joined are the text", g.get("joined") is True)
        ctx.check(f"{os_} {text!r}: no never-word is a candidate, got {g.get('covered')}", g.get("covered") == [])


@test
def test_finding_paths_in_a_long_row_stays_fast(ctx: Ctx):
    """A row of 20,000 characters with hundreds of candidates is split in under 100 ms (median of 5), on both
    platforms; a row made to be slow (brackets, slashes, dots) too."""
    got = _node(SPEED_JS % json.dumps(FULL_PATHS.resolve().as_uri()))
    for os_ in ("posix", "windows"):
        g = got.get(os_) or {}
        ctx.check(f"{os_}: 200 candidates or more, the text whole, under 100 ms, got {g}",
                  (g.get("cands") or 0) >= 200 and g.get("joined") is True and (g.get("median") or 1e9) < 100)
    ctx.check(f"a row made to be slow: under 100 ms, got {got.get('worst')}", (got.get("worst") or 1e9) < 100)


class _Studio:
    """A Studio server on a scratch home with this machine's registry holding a session whose folder holds src/app.py,
    a private one, and one whose cwd is no text; reveal's two doors and the registry's probing reads are stand-ins."""

    def __init__(self):
        self.asked: list = []
        self.looks: list = []
        self.probed: list = []

    def __enter__(self):
        from halo_harness import reveal
        from halo_harness.remote import registry
        from halo_harness.studio.owner_proof import HEADER, header_for
        from halo_harness.studio.server import start_server
        from tests.helpers.config_seed import ConfigHome
        self._home = ConfigHome()
        home = self._home.__enter__()
        self.folder = str(Path(tempfile.mkdtemp(prefix="zq-session-folder-", dir=str(home.home))).resolve())
        (Path(self.folder) / "src").mkdir()
        (Path(self.folder) / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.sid, self.private, self.odd = "s-here-1", "s-private-1", "s-odd-1"
        registry.register(registry.make_entry(session_id=self.sid, cwd=self.folder, endpoint="unix:/nowhere"))
        hidden = registry.make_entry(session_id=self.private, cwd=self.folder, endpoint="unix:/nowhere")
        hidden["private"] = True
        registry.register(hidden)
        odd = registry.make_entry(session_id=self.odd, cwd=self.folder, endpoint="unix:/nowhere")
        odd["cwd"] = 7
        registry.register(odd)
        self._saved = [(reveal, "reveal", reveal.reveal), (reveal, "target_in", getattr(reveal, "target_in", _MISSING)),
                       (registry, "list_live", registry.list_live), (registry, "entry_for", registry.entry_for)]
        self.fail_look = False

        def target_in(text, base):
            self.looks.append((text, base))
            if self.fail_look:
                raise OSError(f"[Errno 5] the disk failed reading {base}/{text}")
            if base is None or os.path.isabs(text):
                return None
            p = Path(base) / text
            return p if p.exists() else None

        def fake_reveal(path, **kw):
            self.asked.append((path, kw))
            if "base" not in kw:
                return "" if Path(path).exists() else reveal.NOT_HERE
            return "" if target_in(path, kw["base"]) is not None else "not found in the session's folder"

        def probing(*a, **kw):
            self.probed.append(a)
            raise RuntimeError("the route probed the registry")
        reveal.reveal, reveal.target_in = fake_reveal, target_in
        registry.list_live, registry.entry_for = probing, probing
        self.srv = start_server(port=0, cwd=home.home, state_dir=home.state)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]
        self.token = {"Authorization": "Bearer " + self.srv.token, "Content-Type": "application/json"}
        self.owner = {**self.token, HEADER: header_for(self.srv)}
        return self

    def post(self, body, heads=None, host=None):
        from tests.helpers import kept_http
        raw = json.dumps(body).encode("utf-8")
        h = {**(self.owner if heads is None else heads), "Content-Length": str(len(raw))}
        if host:
            h["Host"] = host
        st, data, _ = kept_http.request(self.port, "POST", "/api/files/reveal", raw, h, who=self.srv.token)
        try:
            return st, json.loads(data.decode("utf-8") or "{}")
        except ValueError:
            return st, {}

    def __exit__(self, *exc):
        try:
            self.srv.shutdown()
            self.srv.server_close()
        finally:
            for mod, name, value in self._saved:
                if value is _MISSING:
                    if hasattr(mod, name):
                        delattr(mod, name)
                else:
                    setattr(mod, name, value)
            self._home.__exit__(*exc)
        return False


@test
def test_the_route_finds_a_short_name_in_the_sessions_own_folder(ctx: Ctx):
    """{path, session}: reveal asked with the session's registry cwd as `base`; {path, session, look: true}: answers
    whether it is there and starts nothing; {path} stays today's full-path call with no kwargs."""
    with _Studio() as s:
        got = s.post({"path": "src/app.py", "session": s.sid})
        ctx.check(f"a click on a short name: reveal asked once with the session's folder, ok, got {got} {s.asked}",
                  got == (200, {"ok": True}) and s.asked == [("src/app.py", {"base": s.folder})])
        s.asked.clear()
        s.looks.clear()
        got = s.post({"path": "src/app.py", "session": s.sid, "look": True})
        ctx.check(f"a look at a file that is there: here, nothing started, got {got} {s.asked} {s.looks}",
                  got == (200, {"here": True}) and s.asked == [] and s.looks == [("src/app.py", s.folder)])
        got = s.post({"path": "gone.md", "session": s.sid, "look": True})
        ctx.check(f"a look at a name that is not there: not here, nothing started, got {got} {s.asked}",
                  got == (200, {"here": False}) and s.asked == [])
        got = s.post({"path": "gone.md", "session": s.sid})
        ctx.check(f"a click on a name gone by then: reveal's own reason, got {got}",
                  got == (200, {"ok": False, "why": "not found in the session's folder"}))
        s.asked.clear()
        full = str(Path(s.folder) / "src" / "app.py")
        got = s.post({"path": full})
        ctx.check(f"a full path alone: reveal asked with it and no keyword (as 3.6.0.36), got {got} {s.asked}",
                  got == (200, {"ok": True}) and s.asked == [(full, {})])
        s.fail_look = True
        got = s.post({"path": "src/app.py", "session": s.sid, "look": True})
        ctx.check(f"a look the disk fails: not here, and its error (it names the path) is never sent, got {got}",
                  got == (200, {"here": False}) and "app.py" not in json.dumps(got[1]))
        ctx.check(f"nothing probed the registry's sessions (no lock, no socket), got {s.probed}", s.probed == [])


@test
def test_the_route_never_trusts_the_page_for_a_folder(ctx: Ctx):
    """An unknown session, a private one, one whose cwd is no text: no folder (NOT_RUNNING / not here), nothing asked.
    The exact bodies of B5, else 422; the token without the owner proof 403; a request naming another host 403."""
    from halo_harness.studio import files_api
    from halo_harness.studio.owner_proof import NEEDS_OWNER
    with _Studio() as s:
        for sid, what in (("s-nobody", "an unknown session"), (s.private, "a private session"),
                          (s.odd, "a cwd that is no text")):
            got = s.post({"path": "src/app.py", "session": sid})
            ctx.check(f"{what}: a click says it is not running here, nothing asked, got {got} {s.asked}",
                      got == (200, {"ok": False, "why": files_api.NOT_RUNNING}) and s.asked == [])
            got = s.post({"path": "src/app.py", "session": sid, "look": True})
            ctx.check(f"{what}: a look says not here and looks at nothing, got {got} {s.looks}",
                      got == (200, {"here": False}) and s.looks == [])
        bad = [
            {"path": "src/app.py", "session": s.sid, "cwd": s.folder},
            {"path": "src/app.py", "session": s.sid, "base": s.folder},
            {"path": "src/app.py", "folder": s.folder},
            {"path": "src/app.py", "look": True},
            {"path": "src/app.py", "session": s.sid, "look": False},
            {"path": "src/app.py", "session": s.sid, "look": 1},
            {"path": "src/app.py", "session": s.sid, "look": "true"},
            {"path": "src/app.py", "session": 7},
            {"path": "src/app.py", "session": None},
            {"path": ["src/app.py"], "session": s.sid},
            {"session": s.sid},
            {"session": s.sid, "look": True},
            {},
            ["src/app.py"],
        ]
        answers = [s.post(b) for b in bad]
        ctx.check(f"every other body: 422 with what is wrong, nothing asked or looked at, got {answers} "
                  f"{s.asked} {s.looks}",
                  all(st == 422 and a.get("error") == files_api.BODY and a.get("problems") for st, a in answers)
                  and s.asked == [] and s.looks == [])
        for body in ({"path": "src/app.py", "session": s.sid}, {"path": "src/app.py", "session": s.sid, "look": True}):
            got = s.post(body, heads=s.token)
            ctx.check(f"{sorted(body)} with the token alone: 403, nothing asked, got {got} {s.asked} {s.looks}",
                      got[0] == 403 and got[1].get("error") == NEEDS_OWNER and s.asked == [] and s.looks == [])
            got = s.post(body, host=f"gpu-box:{s.port}")
            ctx.check(f"{sorted(body)} naming another host: 403, nothing asked, got {got[0]} {s.asked} {s.looks}",
                      got[0] == 403 and s.asked == [] and s.looks == [])
        ctx.check(f"the registry's probing reads were never called, got {s.probed}", s.probed == [])


@test
def test_the_route_logs_no_path(ctx: Ctx):
    """With Studio's request log on (HALO_STUDIO_LOG) and every logger caught: each form of the route, a refused
    body, a failed look; the log holds the requests and not one path or folder."""
    caught = io.StringIO()
    handler = logging.StreamHandler(caught)
    root = logging.getLogger()
    saved_err, saved_level = sys.stderr, root.level
    with _Studio() as s:
        os.environ["HALO_STUDIO_LOG"] = "1"
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        sys.stderr = caught
        try:
            name = "zq-secret/zq-file.md"
            s.post({"path": name, "session": s.sid})
            s.post({"path": name, "session": s.sid, "look": True})
            s.post({"path": name, "session": "s-nobody"})
            s.post({"path": str(Path(s.folder) / name)})
            s.post({"path": name, "session": s.sid, "cwd": s.folder})
            s.fail_look = True
            s.post({"path": name, "session": s.sid, "look": True})
        finally:
            sys.stderr = saved_err
            root.removeHandler(handler)
            root.setLevel(saved_level)
            os.environ.pop("HALO_STUDIO_LOG", None)
    text = caught.getvalue()
    ctx.check(f"the log was on: it names the route's requests, got {text[:300]!r}", "/api/files/reveal" in text)
    ctx.check(f"no path, name or folder in any log line, got {text[:600]!r}", "zq-" not in text)


SESSION = UI / "routes" / "session"


@test
def test_the_prompt_panel_draws_its_paths_and_one_row_per_frame(ctx: Ctx):
    """By the source (the browser half is tests/test_studio_session_live.py): the Prompt panel's reply, tool target and
    result, slash output, notes and his own turns go through PathText with the row's key; ask cards do not; each row
    is memo'd; the reply keeps its Copy."""
    feed = (SESSION / "PromptFeed.tsx").read_text(encoding="utf-8")
    for piece in ("<PathText text={short(l.target, 70)} k={l.key} whole={l.target} />",
                  "<PathText text={short(l.result, 110)} k={l.key} />", 'testid="prompt-text" k={l.key}',
                  "<PathText text={t.text} k={k} />", "<PathText text={o.lines.join(\"\\n\")} k={k} />",
                  '<div className="spp-ask-what">{l.text}</div>'):
        ctx.check(f"PromptFeed.tsx holds {piece}", piece in feed)
    for name in ("LiveBody", "Reply", "TurnRow", "OutRow", "LineRow"):
        ctx.check(f"{name} is memo'd", f"memo(function {name}(" in feed)
    ctx.check("the reply keeps ReplyText and its Copy of the source",
              all(w in feed for w in ("<ReplyText", "<CopyButton", "replySource(")))
    reply = (SESSION / "ReplyText.tsx").read_text(encoding="utf-8")
    ctx.check("a code block's body goes through PathText, its Copy still copies the code as written",
              "<PathText text={s.body} k={k} />" in reply and "text={() => s.body}" in reply)


@test
def test_a_short_name_is_asked_about_only_on_a_rest_or_a_click(ctx: Ctx):
    """By the source: one 150 ms one-shot timer from the pointer's own moves, no interval and no poller; a held button
    arms nothing; a view-only tab asks nothing; the look carries the session id and never a folder; a double click's
    second click opens nothing."""
    src = (SESSION / "PathText.tsx").read_text(encoding="utf-8")
    ctx.check("a rest of 150 ms", "REST_MS = 150" in src)
    ctx.check("no interval timer, no animation-frame loop",
              "setInterval" not in src and "requestAnimationFrame" not in src)
    ctx.check("the look sends the path, the session and look alone",
              "{ path: rel, session: sid, look: true }" in src and "cwd" not in src and "base:" not in src)
    ctx.check("a tab that can only look asks nothing", "useViewOnly()" in src and "if (viewOnly || !sid)" in src)
    ctx.check("a held button arms no look", "if (!e.buttons)" in src)
    ctx.check("the second click of a double click opens nothing", src.count("e.detail > 1") == 2)
    ctx.check("the pinned texts stay",
              all(w in src for w in ("h?.local ? pathOs(h.os) : null", "isPathClick(", "onMouseDown")))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
