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


MORE_CASES = [  # [name, os, text, [[path, more or None], ...]]
    ["a folder with a space", "posix", "see /srv/My Project/report.md. then",
     [["/srv/My", " Project/report.md. then"]]],
    ["a tab", "posix", "/srv/My\tProject/x.md", [["/srv/My", "\tProject/x.md"]]],
    ["the rest of its line only", "posix", "at /srv/My Project/a.md\nsecond line", [["/srv/My", " Project/a.md"]]],
    ["Windows", "windows", "C:\\Program Files\\Halo\\x.md and", [["C:\\Program", " Files\\Halo\\x.md and"]]],
    ["inside backticks: exact already", "posix", "`/srv/My Docs/a.md` x", [["/srv/My Docs/a.md", None]]],
    ["inside quotes: exact already", "posix", "\"/srv/My Docs/a.md\" x", [["/srv/My Docs/a.md", None]]],
    ["a sentence's full stop", "posix", "/srv/a/b.md. Next", [["/srv/a/b.md", None]]],
    ["the text's end", "posix", "at /srv/a/b.md", [["/srv/a/b.md", None]]],
    ["a line break", "posix", "/srv/a/b.md\nnext", [["/srv/a/b.md", None]]],
    ["a line tail", "posix", "/srv/x/a.py:12 more", [["/srv/x/a.py", None]]],
    ["only spaces after it", "posix", "/srv/a/b   ", [["/srv/a/b", None]]],
    ["two on a line", "posix", "/srv/a b and /srv/c d", [["/srv/a", " b and /srv/c d"], ["/srv/c", " d"]]],
]

MORE_JS = """
const m = await import(%s);
const out = {cases: {}};
for (const [name, os, text] of %s) {
  const parts = m.pathParts(text, os);
  out.cases[name] = {paths: parts.filter((p) => p.path !== undefined).map((p) => [p.path, p.more ?? null]),
                     joined: parts.map((p) => p.text).join("") === text};
}
const long = m.pathParts("/srv/a " + "w".repeat(500), "posix");
out.long = long[0].more.length;
const text = "see /srv/My Project/report.md. then";
const parts = m.pathParts(text, "posix");
const view = (ps) => ps.map((p) => [p.text, p.path ?? null, p.rel ?? null]);
const grown = m.growParts(parts, (p) => (p.more ? 18 : 0));
out.grown = view(grown);
out.grownMore = grown[1].more;
out.partial = view(m.growParts(parts, (p) => (p.more ? 5 : 0)));
const joined = (ps) => ps.map((p) => p.text).join("") === text;
out.joins = [grown, m.growParts(parts, () => 9999), m.growParts(parts, () => -3), m.growParts(parts, () => 5)]
  .map(joined);
out.none = JSON.stringify(m.growParts(parts, () => 0)) === JSON.stringify(parts);
out.drawn = view(parts);
console.log(JSON.stringify(out));
"""


@test
def test_a_full_path_cut_at_a_space_carries_the_rest_of_its_line(ctx: Ctx):
    """X8 (node): a full path part that ended at a space or a tab carries `more`, the rest of its line (at most 400
    characters); one closed by a quote or a backtick, a sentence's mark, a line tail, a line break or the text's end
    does not. growParts grows a control over what the server said and keeps the text character for character."""
    got = _node(MORE_JS % (json.dumps(FULL_PATHS.resolve().as_uri()), json.dumps([c[:3] for c in MORE_CASES])))
    for name, _os, _text, want in MORE_CASES:
        g = (got.get("cases") or {}).get(name) or {}
        ctx.check(f"{name}: {want}, got {g.get('paths')}", g.get("paths") == want and g.get("joined") is True)
    ctx.check(f"more is at most 400 characters, got {got.get('long')}", got.get("long") == 400)
    ctx.check(f"drawn: the control is the first word, got {got.get('drawn')}",
              got.get("drawn") == [["see ", None, None], ["/srv/My", "/srv/My", None], [" ", None, None],
                                   ["Project/report.md", None, "Project/report.md"], [". then", None, None]])
    ctx.check(f"grown by 18: one control over the whole path, the full stop after it plain, got {got.get('grown')}",
              got.get("grown") == [["see ", None, None], ["/srv/My Project/report.md", "/srv/My", None],
                                   [". then", None, None]] and got.get("grownMore") == " Project/report.md. then")
    ctx.check(f"grown by 5: a part it covers in part goes on as plain text, got {got.get('partial')}",
              got.get("partial") == [["see ", None, None], ["/srv/My Proj", "/srv/My", None],
                                     ["ect/report.md", None, None], [". then", None, None]])
    ctx.check(f"the text is the same, character for character, however far it grows, got {got.get('joins')}",
              got.get("joins") == [True, True, True, True] and got.get("none") is True)


class _Studio:
    """A Studio server on a scratch home with this machine's registry holding a session whose folder holds src/app.py,
    a private one, and one whose cwd is no text; reveal's two doors and the registry's probing reads are stand-ins."""

    def __init__(self, real: bool = False):
        self.asked: list = []
        self.looks: list = []
        self.probed: list = []
        self.real = real  # True: reveal's own functions answer (the caller stands in for the start of a program)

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
        self.far = "s-far-1"  # a session whose folder is a network share
        registry.register(registry.make_entry(session_id=self.far, cwd="\\\\gpu-box\\share", endpoint="unix:/nowhere"))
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
                if self.fail_look:
                    raise OSError(f"[Errno 5] the disk failed reading {path}")
                return "" if Path(path).exists() else reveal.NOT_HERE
            return "" if target_in(path, kw["base"]) is not None else "not found in the session's folder"

        def probing(*a, **kw):
            self.probed.append(a)
            raise RuntimeError("the route probed the registry")
        if not self.real:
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
        from halo_harness.studio import files_api
        got = s.post({"path": full})
        ctx.check(f"a click on a full path the disk fails: the plain reason, its error is never sent, got {got}",
                  got == (200, {"ok": False, "why": files_api.FAILED}) and "app.py" not in json.dumps(got[1]))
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
            cut = str(Path(s.folder) / "zq-cut")
            s.post({"path": cut, "more": " zq-more/zq-file.md then"})
            s.post({"path": cut, "more": " zq-more/zq-file.md then", "look": True})
            s.post({"path": cut, "more": "zq-bad"})
            s.post({"path": cut, "more": " zq-more", "session": s.sid})
        finally:
            sys.stderr = saved_err
            root.removeHandler(handler)
            root.setLevel(saved_level)
            os.environ.pop("HALO_STUDIO_LOG", None)
    text = caught.getvalue()
    ctx.check(f"the log was on: it names the route's requests, got {text[:300]!r}", "/api/files/reveal" in text)
    ctx.check(f"no path, name or folder in any log line, got {text[:600]!r}", "zq-" not in text)


def _spaced(folder: str):
    """`<folder>/a folder/note one.txt` made, and the page's view of it: the path cut at its space and the rest."""
    note = Path(folder) / "a folder" / "note one.txt"
    note.parent.mkdir(exist_ok=True)
    note.write_text("1\n", encoding="utf-8")
    head = str(Path(folder) / "a")
    return str(note), head, str(note)[len(head):]


@test
def test_the_route_shows_the_longest_full_path_that_is_there(ctx: Ctx):
    """X8: {path, more} shows reveal.longest's answer through reveal.reveal (no keyword); {path, more, look: true}
    answers {take} alone (how far the control grows, in the page's characters) and starts nothing; nothing longer
    there: take 0 and the click shows the path itself as {path} would."""
    with _Studio() as s:
        note, head, rest = _spaced(s.folder)
        more = rest + ". then"
        got = s.post({"path": head, "more": more, "look": True})
        ctx.check(f"a look: take is how much of more the path takes, nothing started, got {got} {s.asked}",
                  got == (200, {"take": len(rest)}) and s.asked == [])
        got = s.post({"path": head, "more": more})
        ctx.check(f"a click: the whole path is shown, with no keyword, got {got} {s.asked}",
                  got == (200, {"ok": True}) and s.asked == [(note, {})])
        s.asked.clear()
        got = s.post({"path": head, "more": " nothing/here.md then", "look": True})
        ctx.check(f"nothing longer there: take 0, got {got}", got == (200, {"take": 0}))
        got = s.post({"path": head, "more": " nothing/here.md then"})
        ctx.check(f"... and the click shows the path itself (not there: today's words), got {got} {s.asked}",
                  got[1].get("why") is not None and s.asked == [(head, {})])
        emoji = Path(s.folder) / "a \U0001F600 b.md"
        emoji.write_text("e\n", encoding="utf-8")
        got = s.post({"path": str(Path(s.folder) / "a"), "more": " \U0001F600 b.md now", "look": True})
        ctx.check(f"take counts as the page counts (an emoji is 2 of its 8), got {got}", got == (200, {"take": 8}))
        ctx.check("the look and the click never asked the registry or a short-name look", s.looks == [] and
                  s.probed == [])


@test
def test_the_more_forms_are_exact(ctx: Ctx):
    """X8: `more` is text of 1 to 400 characters starting with a space or a tab, with no NUL, CR or LF; never with a
    session; `look` needs a session or `more`, never both; the owner proof and the loopback rule hold."""
    from halo_harness.studio import files_api
    from halo_harness.studio.owner_proof import NEEDS_OWNER
    with _Studio() as s:
        p = str(Path(s.folder) / "a")
        bad = [{"path": p, "more": 7}, {"path": p, "more": ""}, {"path": p, "more": "x y"}, {"path": p, "more": None},
               {"path": p, "more": " a\nb"}, {"path": p, "more": " a\rb"}, {"path": p, "more": " a\x00b"},
               {"path": p, "more": " " + "x" * 400}, {"path": p, "more": " b", "session": s.sid},
               {"path": p, "more": " b", "session": s.sid, "look": True}, {"path": p, "more": " b", "look": False},
               {"path": p, "more": " b", "look": "true"}, {"path": p, "more": " b", "app": "calc.exe"},
               {"path": 7, "more": " b"}, {"more": " b"}, {"more": " b", "look": True}]
        answers = [s.post(b) for b in bad]
        ctx.check(f"every other body: 422 with the words, nothing asked, got {answers} {s.asked}",
                  all(st == 422 and a.get("error") == files_api.BODY and a.get("problems") for st, a in answers)
                  and s.asked == [])
        ok = [s.post({"path": p, "more": m, "look": True})[0] for m in ("\tb", " " + "x" * 399)]
        ctx.check(f"a tab first, and 400 characters: taken, got {ok}", ok == [200, 200])
        for body in ({"path": p, "more": " b"}, {"path": p, "more": " b", "look": True}):
            got = s.post(body, heads=s.token)
            ctx.check(f"{sorted(body)} with the token alone: 403, nothing asked, got {got} {s.asked}",
                      got[0] == 403 and got[1].get("error") == NEEDS_OWNER and s.asked == [])
            got = s.post(body, host=f"gpu-box:{s.port}")
            ctx.check(f"{sorted(body)} naming another host: 403, nothing asked, got {got[0]} {s.asked}",
                      got[0] == 403 and s.asked == [])


@test
def test_with_a_session_a_full_path_is_never_looked_up(ctx: Ctx):
    """The Studio review's finding 1: with `session` only a short name is looked for; a text that looks full (a
    leading `/`, `\\` or `~`, a drive, a network text) answers {here: false} or NOT_IN_FOLDER with no look at all."""
    from halo_harness import reveal
    with _Studio() as s:
        full = str(Path(s.folder) / "src" / "app.py")
        for text in (full, "~/zq.md", "C:\\x\\y.md", "C:/x/y.md", "/etc/hosts", "\\x\\y", "//gpu-box/share/x.md"):
            got = s.post({"path": text, "session": s.sid, "look": True})
            ctx.check(f"a look at {text!r} with a session: here false, no look, got {got} {s.looks}",
                      got == (200, {"here": False}) and s.looks == [])
            got = s.post({"path": text, "session": s.sid})
            ctx.check(f"a click on {text!r} with a session: NOT_IN_FOLDER, nothing asked, got {got} {s.asked}",
                      got == (200, {"ok": False, "why": reveal.NOT_IN_FOLDER}) and s.asked == [] and s.looks == [])
        got = s.post({"path": full})
        ctx.check(f"{{path}} stays the form for a full path, got {got} {s.asked}",
                  got == (200, {"ok": True}) and s.asked == [(full, {})])


class _Disk:
    """Every os.stat / os.lstat / Path.exists / Path.is_dir / Path.is_file / os.path.isdir call, recorded."""

    def __enter__(self):
        self.seen: list = []
        self._saved = [(os, "stat", os.stat), (os, "lstat", os.lstat), (Path, "exists", Path.exists),
                       (Path, "is_dir", Path.is_dir), (Path, "is_file", Path.is_file),
                       (os.path, "isdir", os.path.isdir), (os.path, "exists", os.path.exists)]
        for owner, name, real in self._saved:
            setattr(owner, name, self._wrap(name, real))
        return self

    def _wrap(self, name, real):
        def rec(*a, **kw):
            self.seen.append((name, str(a[0]) if a else ""))
            return real(*a, **kw)
        return rec

    def naming(self, word: str) -> list:
        return [c for c in self.seen if word in c[1]]

    def __exit__(self, *exc):
        for owner, name, real in self._saved:
            setattr(owner, name, real)
        return False


def _shown(start) -> str:
    """The path a start names: the last item of an argument list; Explorer's ONE command line ends in the path, in
    quotes (3.6.0.39)."""
    if isinstance(start, str):
        return start.rsplit('"', 2)[1] if start.endswith('"') and start.count('"') >= 2 else ""
    return start[-1] if start else ""


def _starter(start) -> str:
    """The program a start runs: the first item of an argument list, the first word of Explorer's command line."""
    if isinstance(start, str):
        return start[1:].split('"', 1)[0] if start.startswith('"') else start.split(" ", 1)[0]
    return start[0] if start else ""


class _RealEnv:
    """A window may open (no HALO_NO_BROWSER, no SSH, a display on Linux), no session bus, and on Linux an `xdg-open`
    on PATH (never run: closing.start_persons is the stand-in, the START of a program, nothing else)."""

    KEYS = ("HALO_NO_BROWSER", "SSH_CONNECTION", "SSH_TTY", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "DISPLAY",
            "PATH")

    def __enter__(self):
        import shutil
        import stat
        from halo_harness import closing
        self._env = {k: os.environ.get(k) for k in self.KEYS}
        for k in ("HALO_NO_BROWSER", "SSH_CONNECTION", "SSH_TTY", "DBUS_SESSION_BUS_ADDRESS"):
            os.environ.pop(k, None)
        os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp(prefix="zq-run-")  # no `bus` in it: no bus
        if sys.platform.startswith("linux"):
            os.environ["DISPLAY"] = ":99"
            if not shutil.which("xdg-open"):
                bin_dir = tempfile.mkdtemp(prefix="zq-bin-")
                fake = Path(bin_dir) / "xdg-open"
                fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
                os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
        self.started: list = []
        self._closing, self._start = closing, closing.start_persons
        closing.start_persons = lambda fn, args, **kw: self.started.append(
            args if isinstance(args, str) else list(args))  # Explorer's is ONE command line, a string
        return self

    def __exit__(self, *exc):
        self._closing.start_persons = self._start
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


@test
def test_the_route_with_reveals_own_functions(ctx: Ctx):
    """The Studio review's finding 2: the route against the REAL reveal.target_in, reveal.target, reveal.longest and
    reveal.reveal (only the start of a program is a stand-in): a short name that is there and one that is not, in a
    real folder registered as a session's; a full path in a look with a session (here false, nothing on the disk
    asked); a network name and a network folder refused with nothing on the disk asked about them; a full path with a
    space found whole."""
    from halo_harness import reveal
    with _Studio(real=True) as s, _RealEnv() as env:
        app = Path(s.folder) / "src" / "app.py"
        got = s.post({"path": "src/app.py", "session": s.sid, "look": True})
        ctx.check(f"a look at a short name that is there: here, nothing started, got {got} {env.started}",
                  got == (200, {"here": True}) and env.started == [])
        got = s.post({"path": "src/app.py", "session": s.sid})
        shown = _shown(env.started[-1]) if env.started else ""
        ctx.check(f"a click on it: one start that names the file or its folder, got {got} {env.started}",
                  got == (200, {"ok": True}) and len(env.started) == 1 and shown in (str(app), str(app.parent)))
        got = [s.post({"path": "gone.md", "session": s.sid, "look": True}),
               s.post({"path": "gone.md", "session": s.sid})]
        ctx.check(f"a short name that is not there: not here; the click says so, got {got}",
                  got == [(200, {"here": False}), (200, {"ok": False, "why": reveal.NOT_IN_FOLDER})])
        with _Disk() as d:
            got = s.post({"path": str(app), "session": s.sid, "look": True})
            ctx.check(f"a full path in a look with a session: here false, nothing on the disk asked about it, got "
                      f"{got} {d.naming('app.py')}", got == (200, {"here": False}) and d.naming("app.py") == [])
            far = [s.post(b) for b in (
                {"path": "//gpu-box/share/x.md"}, {"path": "\\\\gpu-box\\share\\x.md"},
                {"path": "//gpu-box/share/x", "more": " y.md now", "look": True},
                {"path": "//gpu-box/share/x", "more": " y.md now"},
                {"path": '"', "more": " //gpu-box/share/x.md", "look": True},
                {"path": "x.md", "session": s.far, "look": True}, {"path": "x.md", "session": s.far})]
            ctx.check(f"network names and a network folder: refused, got {far}",
                      far == [(200, {"ok": False, "why": reveal.NOT_HERE})] * 2 + [(200, {"take": 0})]
                      + [(200, {"ok": False, "why": reveal.NOT_HERE}), (200, {"take": 0}), (200, {"here": False}),
                         (200, {"ok": False, "why": reveal.NOT_IN_FOLDER})])
            ctx.check(f"... with nothing on the disk asked about them, got {d.naming('gpu-box')}",
                      d.naming("gpu-box") == [])
            n_before = len(d.seen)
            s.post({"path": "src/app.py", "session": s.sid, "look": True})
            ctx.check(f"(the recorder sees the looks: a short name that is there was looked at, got "
                      f"{d.naming('app.py')[:3]})", len(d.seen) > n_before and bool(d.naming("app.py")))
        note, head, rest = _spaced(s.folder)
        got = s.post({"path": head, "more": rest + ". then", "look": True})
        ctx.check(f"a full path with a space: take reaches its end, got {got}", got == (200, {"take": len(rest)}))
        n = len(env.started)
        got = s.post({"path": head, "more": rest + ". then"})
        shown = _shown(env.started[-1]) if len(env.started) > n else ""
        ctx.check(f"... and the click shows that file (or its folder), got {got} {env.started[n:]}",
                  got == (200, {"ok": True}) and len(env.started) == n + 1
                  and shown in (note, str(Path(note).parent)))
        ctx.check(f"nothing was ever started but the file manager's starter, got {env.started}",
                  all(Path(_starter(a)).name.lower() in ("explorer.exe", "open", "xdg-open") for a in env.started))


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


@test
def test_a_full_path_cut_at_a_space_is_asked_about_only_on_a_rest_or_a_click(ctx: Ctx):
    """X8, by the source: the look `{path, more, look: true}` is asked from the 150 ms rest or the click only, ONE per
    (path, more) for the page's life; never from a short name's control or a tab that can only look (it clicks as
    today, `{path}`); the click sends `{path, more}`; the drawn parts are grown by growParts."""
    src = (SESSION / "PathText.tsx").read_text(encoding="utf-8")
    ctx.check("the look sends the path, the rest of its line and look alone", "{ path, more, look: true }" in src)
    ctx.check("one look per (path, more): kept in a module Map, asked once",
              "const taking = new Map<string, Promise<number>>()" in src and "taking.set(id, p)" in src)
    ctx.check("only a full path, only from a tab that is his", "const grows = !!more && !sid && !viewOnly;" in src)
    ctx.check("the click sends more only when it may grow", "show(path, sid, grows ? more : undefined)" in src
              and "more ? { path, more } : { path }" in src)
    ctx.check("the rest is a one-shot timer, armed with no button held, cleared on a press",
              "rest.current = window.setTimeout(ask, REST_MS)" in src and "window.clearTimeout(rest.current), (down"
              in src)
    ctx.check("the drawn parts are grown by what the server said", "growParts(parts, (p) => takes.get(" in src)
    ctx.check("no interval timer, no animation-frame loop",
              "setInterval" not in src and "requestAnimationFrame" not in src)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
