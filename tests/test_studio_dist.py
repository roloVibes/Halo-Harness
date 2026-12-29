"""tests.test_studio_dist -- Halo 3.0.3.0 round R3: the React shell's committed
build. static/dist holds index.html + studio.js + studio.css (stable names,
no remote URL anywhere); `GET /` serves it under a CSP without
'unsafe-inline'; 3.0.7.0 R2: the classic page (/legacy/) is gone, and a
checkout without a build answers `/` with one line saying how to build the
UI; the UI sources stay under 250 lines a file; the package.json has no
runtime dependency beyond react/react-dom and pins exact versions; the
wheel's package-data names dist (and no longer legacy).

CI's studio-ui job runs this after `npm run build` and the drift check.
Run: python tests/test_studio_dist.py
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once

ensure_default_provider_credentials()
ensure_scoped_state_dir_once()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
STUDIO = REPO / "halo_harness" / "studio"
DIST = STUDIO / "static" / "dist"
UI = STUDIO / "ui"


class _Studio:
    def __enter__(self):
        from halo_harness.studio.server import start_server
        state = Path(tempfile.mkdtemp(prefix="studio-dist-")) / ".halo"
        state.mkdir()
        self.srv = start_server(port=0, cwd=state.parent, state_dir=state)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=10) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)


@test
def test_dist_exists_with_stable_names_and_no_remote_url(ctx: Ctx):
    for name in ("index.html", "studio.js", "studio.css"):
        ctx.check(f"static/dist/{name} exists", (DIST / name).is_file())
    page = (DIST / "index.html").read_text(encoding="utf-8")
    ctx.check("index.html loads ./studio.js and ./studio.css", 'src="./studio.js"' in page and 'href="./studio.css"' in page)
    files = [p for p in DIST.rglob("*") if p.is_file()]
    hits = [p.name for p in files if re.search(rb"https?://", p.read_bytes())]
    ctx.check(f"no http:// or https:// in any dist file, got {hits}", files and not hits)
    ctx.check("no source maps are shipped", not any(p.suffix == ".map" for p in files))
    attrs = (REPO / ".gitattributes").read_text(encoding="utf-8")
    ctx.check(".gitattributes keeps the dist LF", "halo_harness/studio/static/dist/* text eol=lf" in attrs)


@test
def test_root_serves_the_shell_and_nothing_else(ctx: Ctx):
    with _Studio() as s:
        status, body, headers = s.get("/")
        csp = headers.get("Content-Security-Policy", "")
        ctx.check("GET / is the shell", status == 200 and b'id="root"' in body and b"studio.js" in body)
        ctx.check(f"the shell's CSP is strict, got {csp!r}", "default-src 'self'" in csp and "connect-src 'self'" in csp
                  and "unsafe-inline" not in csp)
        same = lambda b: re.sub(rb"\?b=[0-9a-f]+", b"", b)  # noqa: E731  (3.6.0.0 R0a: each page names its own studio.js load)
        ctx.check("GET /index.html is the same page", same(s.get("/index.html")[1]) == same(body))
        ctx.check("each served page names its script with its own query (studio/shell_assets.py)",
                  re.search(rb'src="\./studio\.js\?b=[0-9a-f]{12}"', body) is not None and s.get("/")[1] != body)
        st, js, h = s.get("/studio.js")
        ctx.check("studio.js is served as JavaScript", st == 200 and "javascript" in h.get("Content-Type", "") and len(js) > 1000)
        ctx.check("3.0.7.0 R2: /legacy/ is gone", s.get("/legacy/index.html")[0] == 404 and s.get("/legacy/")[0] == 404)
        ctx.check("a path out of dist is a 404", s.get("/../server.py")[0] == 404 and s.get("/%2e%2e/server.py")[0] == 404)
        ctx.check("an unknown file is a 404", s.get("/nope.js")[0] == 404)


@test
def test_a_static_path_that_is_not_a_plain_dist_name_is_refused_before_the_disk(ctx: Ctx):
    """3.6.0.46 (code scan alert 5): `/%5C%5Chost%5Cs%5Cx` is the UNC path `\\\\host\\s\\x` on Windows, and resolving
    it BEFORE the containment check sent an SMB/WebDAV request out (the owner's NTLM hash with it). A name with a
    backslash, a colon or a NUL is a 404 before any path is resolved; the three real files are served as before, and
    so is a `..` that stays in dist (`/assets/../index.html`, 200 on 3.6.0.45: '..' alone cannot name a share or a
    drive, and the containment check after resolve() still refuses `/../server.py`). Path.resolve is watched (and
    refused for these names, so nothing reaches a network)."""
    import pathlib
    real_resolve = pathlib.Path.resolve
    touched: list = []

    def watched(self, *a, **k):
        if "evilhost" in str(self) or "zz9" in str(self):
            touched.append(str(self))
            raise OSError("test: this path must not be resolved")
        return real_resolve(self, *a, **k)

    pathlib.Path.resolve = watched
    try:
        with _Studio() as s:
            for path in ("/%5C%5Cevilhost%5Cs%5Cx", "/%5Cevilhost%5Cx", "/C:/evilhost/x", "/C:evilhost",
                         "/%2F%2Fnot-here/x", "/a%00evilhost", "/zz9/..%5C..%5Cevilhost", "/x/%2e%2e/C:/zz9"):
                try:
                    status = s.get(path)[0]
                except Exception as e:  # noqa: BLE001 -- a dropped connection is a wrong answer, not a crash
                    status = repr(e)
                ctx.check(f"{path} is a 404, got {status}", status == 404)
            for name in ("/", "/index.html", "/studio.css", "/studio.js", "/assets/../index.html",
                         "/assets/%2e%2e/studio.js"):
                ctx.check(f"{name} is still served", s.get(name)[0] == 200)
            for name in ("/../server.py", "/assets/../../server.py", "/%2e%2e/%2e%2e/server.py"):
                ctx.check(f"{name} (out of dist) is still a 404", s.get(name)[0] == 404)
    finally:
        pathlib.Path.resolve = real_resolve
    ctx.check(f"no such path was resolved, got {touched}", not touched)


@test
def test_without_a_build_root_says_how_to_build_it(ctx: Ctx):
    from halo_harness.studio import server
    saved = server.DIST
    server.DIST = Path(tempfile.mkdtemp(prefix="no-dist-")) / "dist"
    try:
        with _Studio() as s:
            status, body, headers = s.get("/")
            ctx.check("GET / is one line saying how to build the UI", status == 200 and b"npm run build" in body and b"<script" not in body)
            ctx.check("with the shell's strict CSP", "unsafe-inline" not in headers.get("Content-Security-Policy", ""))
            ctx.check("anything else is a 404", s.get("/studio.js")[0] == 404 and s.get("/app.js")[0] == 404)
    finally:
        server.DIST = saved


@test
def test_url_for_the_shell(ctx: Ctx):
    from halo_harness.studio import server
    from halo_harness.studio.launch import url_from_info
    with _Studio() as s:
        ctx.check("the shell URL is / with the token fragment", server.url_for(s.srv, "agents").endswith(f"/?mode=agents#t={s.srv.token}"))
    ctx.check("a reused Studio's URL", url_from_info({"port": 4, "token": "x"}, "roles") == "http://127.0.0.1:4/?mode=roles#t=x")
    import io
    from contextlib import redirect_stderr, redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        try:
            server.cmd_studio(["--help"])
        except SystemExit:
            pass
    ctx.check("3.0.7.0 R2: `halo studio --help` has no --legacy any more", "--mode" in buf.getvalue() and "--legacy" not in buf.getvalue())


@test
def test_ui_sources_stay_small_and_dependencies_minimal(ctx: Ctx):
    src = [p for p in (UI / "src").rglob("*") if p.suffix in (".ts", ".tsx", ".css")]
    ctx.check("the UI has sources", len(src) >= 20)
    long = [f"{p.relative_to(UI)}={n}" for p in src if (n := len(p.read_text(encoding="utf-8").splitlines())) > 250]
    ctx.check(f"every ui/src file is at most 250 lines, over: {long}", not long)
    pkg = json.loads((UI / "package.json").read_text(encoding="utf-8"))
    ctx.check(f"runtime deps are react and react-dom only, got {sorted(pkg.get('dependencies', {}))}",
              sorted(pkg.get("dependencies", {})) == ["react", "react-dom"])
    dev = pkg.get("devDependencies", {})
    ctx.check("dev deps are the toolchain only", set(dev) <= {"typescript", "vite", "@vitejs/plugin-react", "@types/react", "@types/react-dom"})
    pins = {**pkg.get("dependencies", {}), **dev}
    ctx.check(f"every version is exact, got {pins}", all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in pins.values()))
    ctx.check("package-lock.json is committed beside it", (UI / "package-lock.json").is_file())
    ctx.check(".nvmrc names the node major", (UI / ".nvmrc").read_text(encoding="utf-8").strip() in ("22", "24"))
    ignore = (REPO / ".gitignore").read_text(encoding="utf-8")
    ctx.check("node_modules is ignored", "node_modules/" in ignore)


@test
def test_wheel_package_data_names_dist_only(ctx: Ctx):
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    ctx.check("package-data has studio/static/dist/*", '"studio/static/dist/*"' in text)
    ctx.check("package-data no longer names studio/static/legacy", "studio/static/legacy" not in text)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="studio dist tests"))
