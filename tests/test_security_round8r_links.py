"""tests.test_security_round8r_links -- 3.6.0.48, the review's fixes for links, the Browser's live page and unpacking.

  links-browser#0   Glob lists a pattern that names one exact file (no wildcard) outside the working folders once
                    it is allowed, as the tag did; a name reached through a link out of the rated root stays skipped
  links-browser#1   a live frame address urlsplit cannot read (`file://[x/a`) gives a Browser answer, not a ValueError
  packs-install#0   by hand (no tarfile `filter=`): a symlink to a symlink whose own target comes later in the archive
                    is accepted (a missing target is allowed, as the `data` filter allows it); loops still are not
  packs-install#1   by hand: a volume where strict resolution is not supported (Windows error 1 or 50) is read with
                    the non-strict realpath, as on the tag, instead of failing every unpack
  links-x1          tools/vendor_wheels.py downloads the build backend version pyproject.toml requires
"""
from __future__ import annotations

import errno
import io
import os
import sys
import tarfile
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
REPO = Path(__file__).resolve().parent.parent
MODES = ("default", "acceptEdits", "plan", "dontAsk", "auto", "bypassPermissions")
_N = __import__("itertools").count(1)


def _folder_link(link: Path, target: Path) -> None:
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


# ---- links-browser#0: Glob of one exact file --------------------------------------------------------------------

def _glob_lab():
    top = Path(tempfile.mkdtemp(prefix="r8rl-glob-")).resolve()
    proj, other, outside = top / "proj", top / "other", top / "outside"
    (other / "docs").mkdir(parents=True)
    (outside / "sub").mkdir(parents=True)
    proj.mkdir()
    (other / "README.md").write_text("x\n", encoding="utf-8")
    (other / "docs" / "a.md").write_text("x\n", encoding="utf-8")
    (outside / "sub" / "deep.txt").write_text("x\n", encoding="utf-8")
    (outside / "top.txt").write_text("x\n", encoding="utf-8")
    (proj / "own.md").write_text("x\n", encoding="utf-8")
    linked = True
    try:
        _folder_link(proj / "jdir", outside / "sub")
    except (OSError, NotImplementedError, ImportError):
        linked = False
    return top, proj, linked


def _glob(mode, proj, pattern):
    from halo_harness import permissions as P
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.glob_tool import GlobTool
    eng = P.PermissionEngine(mode=mode, cwd=proj)
    d = eng.decide("Glob", {"pattern": pattern}, GlobTool())
    r = GlobTool().run({"pattern": pattern}, ToolContext(cwd=proj, permission_engine=eng)).content
    return d.action, r


@test
def test_glob_lists_one_exact_file_outside_once_allowed(ctx: Ctx):
    """A pattern with no wildcard names one file; its pattern root is that file. The joined code checked a plain
    file by its folder only, so the file the engine rated (asked about, or allowed in bypassPermissions) was dropped
    and Glob said 'No files found'. The tag listed it."""
    _top, proj, linked = _glob_lab()
    cases = [("../other/README.md", "README.md"), ("../other/docs/a.md", "a.md")]
    if linked:
        cases.append(("jdir/deep.txt", "deep.txt"))
    for pattern, name in cases:
        action, r = _glob("bypassPermissions", proj, pattern)
        ctx.check(f"bypassPermissions: Glob {pattern} (decided {action}) lists {name}, got {r[:200]!r}",
                  action == "allow" and name in r)
        action, _r = _glob("default", proj, pattern)
        ctx.check(f"default: Glob {pattern} is asked about, as on the tag, got {action}", action == "ask")


@test
def test_glob_one_exact_file_does_not_open_a_way_past_the_root(ctx: Ctx):
    """What stays skipped: a name whose real place is not the rated root (`jdir/../top.txt` climbs out of the link's
    target on Linux and macOS while its root reads `<proj>/top.txt`), and a wildcard through the link."""
    _top, proj, linked = _glob_lab()
    if not linked:
        raise SkipTest("folder links cannot be made here")
    for mode in MODES:
        for pattern in ("jdir/../top.txt", "jdir/../*"):
            action, r = _glob(mode, proj, pattern)
            ctx.check(f"{mode}: Glob {pattern} (decided {action}) names nothing from outside, got {r[:200]!r}",
                      "top.txt" not in r or action != "allow")
    action, r = _glob("default", proj, "own.md")
    ctx.check(f"an exact file inside is listed and allowed, got {action} {r[:120]!r}", action == "allow" and "own.md" in r)


# ---- links-browser#1: a frame address urlsplit rejects ------------------------------------------------------------

@test
def test_browser_read_with_an_unreadable_frame_address_answers(ctx: Ctx):
    from halo_harness import permissions as P
    from halo_harness.tools import browser as T
    from halo_harness.tools.base import ToolContext
    from tests.test_browser_tool import FakeBrowser, FramedBrowser
    proj = Path(tempfile.mkdtemp(prefix="r8rl-br-")).resolve()
    for mode in ("default", "bypassPermissions"):
        eng = P.PermissionEngine(mode=mode, cwd=proj)
        d = Path(tempfile.mkdtemp(prefix="r8rl-sess-")) / f"r8rl-{os.getpid()}-{next(_N)}"
        d.mkdir(parents=True)
        c = ToolContext(cwd=proj, session_dir=d, permission_engine=eng)
        tool = T.BrowserTool()
        with mock.patch("halo_harness.browser_cdp.Browser", FramedBrowser):
            FramedBrowser.frames = []
            try:
                tool.run({"action": "open", "url": "https://example.com/"}, c)
                FakeBrowser.made[-1].url = "https://example.com/"
                FramedBrowser.frames = ["file://[x/a"]
                for action in ("read", "screenshot"):
                    try:
                        r = tool.run({"action": action}, c)
                        got = (type(r).__name__, r.is_error, str(r.content)[:160])
                    except Exception as e:  # noqa: BLE001 -- the fault is an exception escaping run()
                        got = ("RAISE", repr(e))
                    ctx.check(f"{mode}: {action} with a frame at file://[x/a answers, got {got}",
                              got[0] == "ToolResult")
                    ctx.check(f"{mode}: {action} with such a frame is refused as an address Halo cannot place, "
                              f"got {got}", got[0] == "ToolResult" and got[1]
                              and "could not resolve a path" in got[2])
            finally:
                T.close_for(d.name)
                FramedBrowser.frames = []


# ---- packs-install#0/#1: the by-hand tar check ----------------------------------------------------------------------

def _old_python_extractall():
    real = tarfile.TarFile.extractall

    def fake(self, path=".", members=None, *, numeric_owner=False, **kw):
        if "filter" in kw:
            raise TypeError("extractall() got an unexpected keyword argument 'filter'")
        return real(self, path, members, numeric_owner=numeric_owner, filter="fully_trusted")
    return real, fake


def _sym(name, target):
    ti = tarfile.TarInfo(name)
    ti.type, ti.linkname = tarfile.SYMTYPE, target
    return ti


def _so_chain_tar(path: Path, links_out: bool = False) -> Path:
    with tarfile.open(path, "w") as tf:
        d = tarfile.TarInfo("bin")
        d.type, d.mode = tarfile.DIRTYPE, 0o755
        tf.addfile(d)
        tf.addfile(_sym("bin/libggml.so.0", "../../outside-missing/x" if links_out else "libggml.so.0.9.4"))
        tf.addfile(_sym("bin/libggml.so", "libggml.so.0"))
        data = b"ELF"
        ti = tarfile.TarInfo("bin/libggml.so.0.9.4")
        ti.size, ti.mode = len(data), 0o755
        tf.addfile(ti, io.BytesIO(data))
    return path


def _can_symlink(top: Path) -> bool:
    try:
        os.symlink("nowhere", top / "probe-link")
        os.remove(top / "probe-link")
        return True
    except (OSError, NotImplementedError):
        return False


@test
def test_by_hand_a_link_to_a_link_written_before_its_target_is_accepted(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="r8rl-so-")).resolve()
    if not _can_symlink(top):
        raise SkipTest("symlinks cannot be made here")
    dest = top / "rt"
    real, fake = _old_python_extractall()
    tarfile.TarFile.extractall = fake
    try:
        ok, why = unpack_archive(_so_chain_tar(top / "a.tar"), dest)
    finally:
        tarfile.TarFile.extractall = real
    ctx.check(f"the .so chain unpacks, got {ok} {why!r}", ok is True)
    ctx.check("the chain leads to the file", (dest / "bin" / "libggml.so").read_bytes() == b"ELF" if ok else False)


@test
def test_by_hand_a_dangling_link_out_and_a_loop_stay_refused(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="r8rl-so-out-")).resolve()
    if not _can_symlink(top):
        raise SkipTest("symlinks cannot be made here")
    real, fake = _old_python_extractall()
    loop = top / "loop.tar"
    with tarfile.open(loop, "w") as tf:
        tf.addfile(_sym("a", "b"))
        tf.addfile(_sym("b", "a"))
        tf.addfile(_sym("c", "a/x"))
    tarfile.TarFile.extractall = fake
    try:
        r_out = unpack_archive(_so_chain_tar(top / "out.tar", links_out=True), top / "rt1")
        r_loop = unpack_archive(loop, top / "rt2")
    finally:
        tarfile.TarFile.extractall = real
    ctx.check(f"a link to a missing place outside is refused, got {r_out}", r_out[0] is False)
    ctx.check(f"a link through a loop is refused, got {r_loop}", r_loop[0] is False)


@test
def test_by_hand_real_or_raise_allows_a_missing_target_only(ctx: Ctx):
    """All systems, by injected realpath: FileNotFoundError from the strict realpath (a dangling link on the way) is
    read with the non-strict one and checked again; a loop (ELOOP) still raises."""
    from halo_harness.providers import local_runtime_fetch as lrf
    top = Path(tempfile.mkdtemp(prefix="r8rl-rp-")).resolve()
    (top / "rt" / "bin").mkdir(parents=True)
    real_rp = os.path.realpath
    target = str(top / "rt" / "bin" / "libggml.so.0.9.4")

    def dangling(p, *a, **kw):
        strict = kw.get("strict") or (a and a[0])
        if str(p).endswith("libggml.so.0"):
            if strict:
                raise FileNotFoundError(errno.ENOENT, "No such file or directory", str(p))
            return target
        return real_rp(p, *a, **kw)

    def looping(p, *a, **kw):
        if str(p).endswith("libggml.so.0") and (kw.get("strict") or (a and a[0])):
            raise OSError(errno.ELOOP, "Too many levels of symbolic links", str(p))
        return real_rp(p, *a, **kw)
    with mock.patch.object(lrf.os.path, "lexists", lambda p: True if str(p).endswith("libggml.so.0")
                           else os.path.exists(p) or os.path.islink(p)):
        with mock.patch.object(lrf.os.path, "realpath", dangling):
            try:
                got = lrf._real_or_raise(top / "rt" / "bin" / "libggml.so.0")
            except OSError as e:
                got = repr(e)
        ctx.check(f"a dangling link's target is its place, got {got!r}",
                  os.path.normcase(str(got)) == os.path.normcase(real_rp(target)))
        with mock.patch.object(lrf.os.path, "realpath", looping):
            try:
                got = lrf._real_or_raise(top / "rt" / "bin" / "libggml.so.0")
            except OSError as e:
                got = e
        ctx.check(f"a loop still raises, got {got!r}", isinstance(got, OSError))


@test
def test_by_hand_a_volume_without_strict_resolution_still_unpacks(ctx: Ctx):
    """All systems, by injected realpath: strict resolution fails with Windows error 1 (ERROR_INVALID_FUNCTION) or 50
    (ERROR_NOT_SUPPORTED) for every place, as GetFinalPathNameByHandle does on some network, subst and RAM drives.
    The joined code failed every by-hand unpack there; the tag's non-strict realpath worked."""
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="r8rl-vol-")).resolve()
    real_rp = os.path.realpath
    for code in (1, 50):
        def unsupported(p, *a, **kw):
            if kw.get("strict") or (a and a[0]):
                e = OSError(errno.EINVAL, "Incorrect function", str(p))
                e.winerror = code
                raise e
            return real_rp(p)
        with tarfile.open(top / f"v{code}.tar", "w") as tf:
            d = tarfile.TarInfo("bin")
            d.type, d.mode = tarfile.DIRTYPE, 0o755
            tf.addfile(d)
            ti = tarfile.TarInfo("bin/llama-server")
            ti.size, ti.mode = 1, 0o755
            tf.addfile(ti, io.BytesIO(b"x"))
            ti = tarfile.TarInfo("../escape.txt")
            ti.size = 1
            tf.addfile(ti, io.BytesIO(b"x"))
        dest = top / f"rt{code}"
        real, fake = _old_python_extractall()
        tarfile.TarFile.extractall = fake
        try:
            with mock.patch("os.path.realpath", unsupported):
                ok, why = unpack_archive(top / f"v{code}.tar", dest)
        finally:
            tarfile.TarFile.extractall = real
        ctx.check(f"winerror {code}: the member climbing out is still refused, got {ok} {why!r}",
                  ok is False and "escape.txt" in why)
        ctx.check(f"winerror {code}: the ordinary member was checked and written before it, got {why!r}",
                  (dest / "bin" / "llama-server").exists())
        ctx.check(f"winerror {code}: nothing outside", not (top / "escape.txt").exists())


# ---- links-x1: the offline wheels folder's build backend -----------------------------------------------------------

@test
def test_vendor_wheels_downloads_the_build_backend_pyproject_requires(ctx: Ctx):
    import re
    sys.path.insert(0, str(REPO / "tools"))
    import vendor_wheels
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r"^\[build-system\]\s*\nrequires\s*=\s*\[([^\]]*)\]", text, re.M)
    reqs = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    ctx.check(f"pyproject.toml has build requirements, got {reqs}", bool(reqs))
    with tempfile.TemporaryDirectory() as d:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = vendor_wheels.download_build_backend(out_dir=Path(d), dry_run=True)
    out = buf.getvalue()
    argv_line = next((ln for ln in out.splitlines() if " download " in ln), "")
    ctx.check(f"dry-run exits 0, got {rc}", rc == 0)
    for r in reqs:
        ctx.check(f"the download asks for {r}, got {argv_line!r}", f" {r} " in f" {argv_line} ")
    ctx.check(f"no unpinned setuptools is asked for, got {argv_line!r}",
              not re.search(r"\ssetuptools(?!==)", argv_line))


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
