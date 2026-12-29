"""tests.test_security_round7_fetch -- 3.6.0.46 round two, area E (Grep's ripgrep run; unpacking; the ripgrep download).

E-1   Grep's ripgrep branch passed no link setting of its own, so a person's ripgrep config file
      (RIPGREP_CONFIG_PATH) holding `--follow` made rg follow a committed symlink or a junction out of the project
      and return the outside file's lines. Halo now passes `--no-follow` on rg's command line (a command-line flag
      wins over the config file); nothing else of the config is overridden.
EF-1  A tar whose hard-link member names a member that is a symlink is refused: tarfile's fallback copies that
      symlink to the hard link's own path, where its relative target can point outside the runtime folder.
EF-O1 install_static_ripgrep writes the download under the asset name's last part only.
EF-O2 verify_digest takes sha256 and sha512 only, and returns False (never raises) for anything else.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()

os.environ.setdefault("BRIDGE_TEST_HOME", tempfile.mkdtemp(prefix="halo-sec7f-home-"))


def _rg_args_for(**kw):
    """Run _run_ripgrep_backend with `rg` faked and return the argument list it would hand to rg."""
    from halo_harness.tools import grep_tool
    seen = {}

    def fake_run(args, *a, **k):
        seen["args"] = list(args)
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="")

    real_which, real_run = grep_tool.shutil.which, grep_tool.subprocess.run
    grep_tool.shutil.which = lambda name, *a, **k: "/opt/fake/rg" if name == "rg" else real_which(name, *a, **k)
    grep_tool.subprocess.run = fake_run
    try:
        opts = dict(ignore_case=False, glob_pattern=None, file_type=None, output_mode="content",
                    show_line_numbers=True, before=0, after=0, head_limit=None, multiline=False)
        opts.update(kw)
        grep_tool._run_ripgrep_backend("PRIVATE KEY", Path(tempfile.gettempdir()), **opts)
    finally:
        grep_tool.shutil.which, grep_tool.subprocess.run = real_which, real_run
    return seen.get("args") or []


@test
def test_e1_rg_args_carry_no_follow(ctx: Ctx):
    """Every rg run Halo starts says --no-follow on the command line, whatever the other options."""
    for kw in ({}, {"ignore_case": True}, {"multiline": True}, {"glob_pattern": "*.md"}, {"file_type": "py"},
               {"output_mode": "files_with_matches"}):
        args = _rg_args_for(**kw)
        ctx.check(f"--no-follow is passed to rg for {kw or 'the plain search'}: {args!r}", "--no-follow" in args)
        # It sits among the options, before the pattern and the path (`-e PATTERN PATH` stay last).
        if "--no-follow" in args and "-e" in args:
            ctx.check("--no-follow comes before -e PATTERN PATH", args.index("--no-follow") < args.index("-e"))
        # Only the link setting is taken from the person's config: --no-config is not passed.
        ctx.check("the rest of the person's ripgrep config still applies (no --no-config)", "--no-config" not in args)


def _link_dir(target: Path, link: Path) -> bool:
    try:
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


@test
def test_e1_real_rg_with_follow_config_stays_inside(ctx: Ctx):
    """A real rg with RIPGREP_CONFIG_PATH holding `--follow`: Grep returns the project's own line only, not the
    lines of an outside file reached through a file symlink or a directory link (the reviewer's input)."""
    if not shutil.which("rg"):
        raise SkipTest("ripgrep (rg) is not on PATH here -- the argument test above covers this host")
    from halo_harness.permissions import PermissionEngine
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.grep_tool import GrepTool
    top = Path(tempfile.mkdtemp(prefix="halo-sec7f-rg-")).resolve()
    proj, outside = top / "proj", top / "outside"
    proj.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("PRIVATE KEY zOUTz\n", encoding="utf-8")
    (proj / "a.txt").write_text("PRIVATE KEY zINz\n", encoding="utf-8")
    made = []
    if _link_dir(outside, proj / "jdir"):
        made.append("dir link")
    try:
        os.symlink(outside / "secret.txt", proj / "notes.md")
        made.append("file symlink")
    except OSError:
        pass
    if not made:
        raise SkipTest("no link of either kind can be made here")
    rc = top / "rgfollow.rc"
    rc.write_text("--follow\n", encoding="utf-8")
    saved = os.environ.get("RIPGREP_CONFIG_PATH")
    os.environ["RIPGREP_CONFIG_PATH"] = str(rc)
    try:
        eng = PermissionEngine(mode="default", cwd=proj)
        inp = {"pattern": "PRIVATE KEY", "output_mode": "content"}
        out = GrepTool().run(inp, ToolContext(cwd=proj, permission_engine=eng)).content
    finally:
        if saved is None:
            os.environ.pop("RIPGREP_CONFIG_PATH", None)
        else:
            os.environ["RIPGREP_CONFIG_PATH"] = saved
    ctx.check(f"the project's own line is found ({made}): {out!r}", "zINz" in out)
    ctx.check(f"no line of the outside file comes back through a link ({made}): {out!r}", "zOUTz" not in out)


# ---------------------------------------------------------------------------
# EF-1: a hard link to a symlink member
# ---------------------------------------------------------------------------

def _tar(path: Path, members: list) -> Path:
    """A .tar.gz of `(kind, name, data_or_linkname)` members, as the reviewer's probe builds them."""
    with tarfile.open(path, "w:gz") as tf:
        for kind, name, extra in members:
            ti = tarfile.TarInfo(name)
            if kind == "file":
                data = extra.encode()
                ti.size = len(data)
                ti.mode = 0o755
                tf.addfile(ti, io.BytesIO(data))
                continue
            ti.mode = 0o755
            ti.type = {"dir": tarfile.DIRTYPE, "sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE}[kind]
            ti.linkname = extra or ""
            tf.addfile(ti)
    return path


def _old_python_extractall():
    """Play a Python whose extractall has no `filter=` (so the by-hand check runs)."""
    real = tarfile.TarFile.extractall

    def fake(self, path=".", members=None, *, numeric_owner=False, **kw):
        if "filter" in kw:
            raise TypeError("extractall() got an unexpected keyword argument 'filter'")
        return real(self, path, members, numeric_owner=numeric_owner, filter="fully_trusted")
    return real, fake


def _links_leaving(dest: Path) -> list:
    root = os.path.normcase(os.path.realpath(dest))
    out = []
    for dirpath, dirnames, filenames in os.walk(dest):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if os.path.islink(p):
                rp = os.path.normcase(os.path.realpath(p))
                if not (rp == root or rp.startswith(root.rstrip(os.sep) + os.sep)):
                    out.append(os.path.relpath(p, dest))
    return out


_J = os.sep.join
_HL_CASES = {
    # the reviewer's input: a dangling symlink inside from its own folder, a hard link to it at the top
    "hard link to a dangling symlink": [("dir", "a", None), ("dir", "a/b", None),
                                        ("sym", "a/b/t", _J(["..", "..", "SENTINEL.txt"])),
                                        ("hard", "llama-server", "a/b/t")],
    # M1's shape: the symlink's target exists inside
    "hard link to an existing symlink": [("dir", "a", None), ("dir", "a/b", None), ("file", "SENTINEL.txt", "inside"),
                                         ("sym", "a/b/t", _J(["..", "..", "SENTINEL.txt"])),
                                         ("hard", "h2", "a/b/t")],
    # the same symlink reached through a folder link, so the hard link's name is not the symlink member's name
    "hard link to a symlink through a folder link": [("dir", "a", None), ("dir", "a/b", None),
                                                     ("sym", "a/b/t", _J(["..", "..", "SENTINEL.txt"])),
                                                     ("sym", "d", "a"), ("hard", "llama-server", "d/b/t")],
}


def _run_hl_cases(ctx: Ctx, label: str):
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="halo-sec7f-tar-")).resolve()
    for i, (name, members) in enumerate(_HL_CASES.items()):
        case = top / f"c{i}"
        dest = case / "rt" / "b9999"
        dest.parent.mkdir(parents=True)
        (case / "SENTINEL.txt").write_text("OUTSIDE-SENTINEL", encoding="utf-8")
        try:
            ok, why = unpack_archive(_tar(case / "a.tar.gz", members), dest)
        except OSError as e:  # a host that cannot make the symlink at all
            ok, why = None, repr(e)
        ctx.check(f"{label}, {name}: the unpack is refused, got {ok} {why!r}", ok is False)
        ctx.check(f"{label}, {name}: no link in the runtime folder leads outside it, got {_links_leaving(dest)}",
                  not _links_leaving(dest) if dest.exists() else True)
        ctx.check(f"{label}, {name}: the outside file is untouched",
                  (case / "SENTINEL.txt").read_text(encoding="utf-8") == "OUTSIDE-SENTINEL")
    # ordinary release shapes still unpack: in-folder symlinks, a hard link to a file (also through `..`)
    good = [("dir", "build", None), ("dir", "build/bin", None), ("file", "build/bin/libggml.so.0", "lib"),
            ("sym", "build/bin/libggml.so", "libggml.so.0"), ("hard", "build/bin/copy.so", "build/bin/libggml.so.0"),
            ("dir", "lib", None), ("file", "lib/libllama.so", "llama"),
            ("hard", "build/hard.so", "build/../lib/libllama.so"), ("file", "build/bin/llama-server", "ELF")]
    dest = top / "good" / "rt" / "b1"
    dest.parent.mkdir(parents=True)
    ok, why = unpack_archive(_tar(top / "good" / "a.tar.gz", good), dest)
    ctx.check(f"{label}: an ordinary release tarball unpacks, got {ok} {why!r}", ok is True)
    ctx.check(f"{label}: its hard links read their files",
              ok and (dest / "build/bin/copy.so").read_text() == "lib" and (dest / "build/hard.so").read_text() == "llama")


@test
def test_ef1_hardlink_to_symlink_refused_with_the_data_filter(ctx: Ctx):
    """This Python's own `filter=` path: the `data` filter alone lets the copied symlink through."""
    if not hasattr(tarfile, "data_filter"):
        raise SkipTest("this Python's tarfile has no data filter")
    _run_hl_cases(ctx, "data filter")


@test
def test_ef1_hardlink_to_symlink_refused_by_hand(ctx: Ctx):
    """An older Python's path: _members_kept_inside checks each member just before it is written."""
    real, fake = _old_python_extractall()
    tarfile.TarFile.extractall = fake
    try:
        _run_hl_cases(ctx, "by hand")
    finally:
        tarfile.TarFile.extractall = real


# ---------------------------------------------------------------------------
# EF-O1: the download's file name
# ---------------------------------------------------------------------------

def _fake_rg_archive() -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        payload = b"#!/bin/sh\necho fake-rg\n"
        info = tarfile.TarInfo(name="ripgrep-16.0.0-x86_64-unknown-linux-musl/rg")
        info.size = len(payload)
        info.mode = 0o755
        tf.addfile(info, io.BytesIO(payload))
    return buf.getvalue()


@test
def test_efo1_ripgrep_download_stays_in_its_temp_folder(ctx: Ctx):
    """An asset name holding `../` used to place the download that many folders above the temp folder, and leave it."""
    from halo_harness.linux_fixes import install_static_ripgrep
    box = Path(tempfile.mkdtemp(prefix="halo-sec7f-tmp-")).resolve()
    deep = box / "t1" / "t2" / "t3"
    deep.mkdir(parents=True)
    archive = _fake_rg_archive()
    name = "../../../x-x86_64-unknown-linux-musl.tar.gz"
    release = {"assets": [{"name": name, "browser_download_url": "https://example.invalid/rg.tar.gz",
                           "digest": "sha256:" + hashlib.sha256(archive).hexdigest()}]}
    saved = tempfile.tempdir
    tempfile.tempdir = str(deep)
    try:
        ok, msg = install_static_ripgrep(box / "bin", system="Linux", machine="x86_64",
                                         fetch_json=lambda url: release, fetch_bytes=lambda url: archive,
                                         verify=lambda p: p.exists())
    finally:
        tempfile.tempdir = saved
    left = sorted(str(p.relative_to(box)) for p in box.rglob("*.tar.gz"))
    ctx.check(f"no download is left anywhere under the box, got {left}", left == [])
    ctx.check(f"the install itself still works (the digest matches), got ({ok}, {msg!r})", ok is True)
    ctx.check("the temp folder is empty afterwards", not any(deep.iterdir()))


@test
def test_efo1_llama_download_stays_in_its_work_folder(ctx: Ctx):
    """The same mistake in fetch_and_install_llama_server: the download was written, and then deleted, at the
    asset name read as a path -- so a `../` name also deleted a file of that name outside the work folder."""
    import zipfile
    from halo_harness.providers.local_runtime_fetch import fetch_and_install_llama_server
    box = Path(tempfile.mkdtemp(prefix="halo-sec7f-llama-")).resolve()
    work = box / "w1" / "w2"
    work.mkdir(parents=True)
    keep = box / "keep.zip"
    keep.write_bytes(b"the person's own file")
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("llama-server", b"pretend binary")
    data = zbuf.getvalue()
    assets = [{"name": "../../keep.zip", "browser_download_url": "https://example.invalid/keep.zip",
               "digest": "sha256:" + hashlib.sha256(data).hexdigest(), "size": len(data)}]
    ok, msg = fetch_and_install_llama_server(state_dir=box / "state", version_tag="b1", assets=assets,
                                             fetcher=lambda url, headers: (200, data), tmp_dir=work)
    ctx.check(f"the file outside the work folder is untouched, got exists={keep.exists()}",
              keep.exists() and keep.read_bytes() == b"the person's own file")
    ctx.check(f"the install itself still works (the digest matches), got ({ok}, {msg!r})", ok is True)
    ctx.check("the work folder is empty afterwards", not any(work.iterdir()))


# ---------------------------------------------------------------------------
# EF-O2: verify_digest's algorithms
# ---------------------------------------------------------------------------

@test
def test_efo2_verify_digest_takes_sha256_and_sha512_only(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import verify_digest
    d = Path(tempfile.mkdtemp(prefix="halo-sec7f-dig-"))
    p = d / "a.bin"
    data = b"release bytes"
    p.write_bytes(data)
    s256, s512 = hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()
    ctx.check("sha256 matches", verify_digest(p, f"sha256:{s256}") is True)
    ctx.check("SHA256 in capitals matches, as before", verify_digest(p, f"SHA256:{s256.upper()}") is True)
    ctx.check("a bare hex is read as sha256, as before", verify_digest(p, s256) is True)
    ctx.check("sha512 matches", verify_digest(p, f"sha512:{s512}") is True)
    ctx.check("a wrong sha256 does not", verify_digest(p, "sha256:" + "0" * 64) is False)
    ctx.check("md5 is not taken, even when it matches",
              verify_digest(p, "md5:" + hashlib.md5(data).hexdigest()) is False)
    ctx.check("sha1 is not taken, even when it matches", verify_digest(p, "sha1:" + hashlib.sha1(data).hexdigest()) is False)
    for odd in ("shake_128:abcd", "shake_256:" + "0" * 64, "nosuch:00", 12345, ["sha256", s256]):
        try:
            got = verify_digest(p, odd)
        except Exception as e:  # noqa: BLE001 -- the point is that nothing escapes
            got = f"raised {type(e).__name__}"
        ctx.check(f"{odd!r}: False, never an exception, got {got!r}", got is False)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
