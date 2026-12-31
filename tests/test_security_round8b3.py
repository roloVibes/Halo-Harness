"""tests.test_security_round8b3 -- 3.6.0.48, batch B3: unpacking and the build backend.

  DC-3 / L1050 / EF-M3  a Python without tarfile's `filter=`: the by-hand path clears what the `data` filter clears
                        (set-user-id, set-group-id and sticky bits, group and other write; the archive's owner)
  EF-M2                 the by-hand check refuses a place it cannot resolve (a link chain longer than PATH_MAX)
                        instead of reading the unresolved rest as if it held no links
  EF-O3                 a .zip is unpacked into a new folder and moved into place: never written through a link or
                        junction already in the runtime folder
  SC-5 / L921a          the build backend in pyproject.toml is pinned to the version requirements-ci.lock builds with
"""
from __future__ import annotations

import errno
import io
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()

REPO = Path(__file__).resolve().parent.parent


def _old_python_extractall():
    """Play a Python whose extractall has no `filter=` (so the by-hand check runs), as test_security_round7_fetch."""
    real = tarfile.TarFile.extractall

    def fake(self, path=".", members=None, *, numeric_owner=False, **kw):
        if "filter" in kw:
            raise TypeError("extractall() got an unexpected keyword argument 'filter'")
        return real(self, path, members, numeric_owner=numeric_owner, filter="fully_trusted")
    return real, fake


def _mode_tar(path: Path) -> Path:
    with tarfile.open(path, "w") as tf:
        d = tarfile.TarInfo("bin")
        d.type, d.mode = tarfile.DIRTYPE, 0o3777
        d.uid, d.gid, d.uname, d.gname = 4242, 4242, "someone", "someone"
        tf.addfile(d)
        for name, mode in (("bin/llama-server", 0o4777), ("bin/notes.txt", 0o2666), ("bin/ro.txt", 0o400)):
            data = b"x"
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode = len(data), mode
            ti.uid, ti.gid, ti.uname, ti.gname = 4242, 4242, "someone", "someone"
            tf.addfile(ti, io.BytesIO(data))
    return path


@test
def test_dc3_by_hand_members_carry_the_data_filters_mode_and_no_owner(ctx: Ctx):
    """All systems: what _members_kept_inside hands to extractall."""
    from halo_harness.providers.local_runtime_fetch import _members_kept_inside
    top = Path(tempfile.mkdtemp(prefix="halo-r8b3-mode-")).resolve()
    dest = top / "rt"
    dest.mkdir()
    with tarfile.open(_mode_tar(top / "a.tar")) as tf:
        got = {m.name: m for m in _members_kept_inside(tf, dest)}
    uid = os.geteuid() if hasattr(os, "geteuid") else 0
    gid = os.getegid() if hasattr(os, "getegid") else 0
    want = {"bin": 0o755, "bin/llama-server": 0o755, "bin/notes.txt": 0o644, "bin/ro.txt": 0o600}
    for name, mode in want.items():
        m = got.get(name)
        ctx.check(f"{name}: mode {oct(mode)}, got {oct(m.mode) if m else None}", m is not None and m.mode == mode)
        ctx.check(f"{name}: the archive's owner is not kept, got {m and (m.uid, m.gid, m.uname, m.gname)}",
                  m is not None and (m.uid, m.gid, m.uname, m.gname) == (uid, gid, "", ""))


@test
def test_dc3_by_hand_unpack_writes_no_setuid_and_no_group_or_other_write(ctx: Ctx):
    """POSIX: the files written on the by-hand path."""
    if os.name == "nt":
        raise SkipTest("Windows keeps no set-user-id bit or group/other modes")
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="halo-r8b3-modew-")).resolve()
    dest = top / "rt"
    real, fake = _old_python_extractall()
    tarfile.TarFile.extractall = fake
    try:
        ok, why = unpack_archive(_mode_tar(top / "a.tar"), dest)
    finally:
        tarfile.TarFile.extractall = real
    ctx.check(f"the tarball unpacks, got {ok} {why!r}", ok is True)
    for name in ("bin", "bin/llama-server", "bin/notes.txt", "bin/ro.txt"):
        mode = stat.S_IMODE(os.stat(dest / name).st_mode)
        ctx.check(f"{name}: no set-user-id, set-group-id or sticky bit, got {oct(mode)}", not mode & 0o7000)
        ctx.check(f"{name}: no group or other write, got {oct(mode)}", not mode & 0o022)
    ctx.check("llama-server can still be run by its owner", os.stat(dest / "bin/llama-server").st_mode & 0o100)


def _chain_tar(path: Path) -> Path:
    """The CVE-2025-4517 shape: a place whose resolved name is longer than PATH_MAX, then a link through it whose
    target, read without the links, stays inside, and a file written through that link."""
    comp = "d" * (55 if sys.platform == "darwin" else 247)
    steps = "abcdefghijklmnop"
    with tarfile.open(path, "w") as tf:
        p = ""
        for s in steps:
            d = tarfile.TarInfo(os.path.join(p, comp) if p else comp)
            d.type, d.mode = tarfile.DIRTYPE, 0o755
            tf.addfile(d)
            ln = tarfile.TarInfo(os.path.join(p, s) if p else s)
            ln.type, ln.linkname = tarfile.SYMTYPE, comp
            tf.addfile(ln)
            p = os.path.join(p, comp) if p else comp
        linkpath = os.path.join(*steps, "l" * 254)
        ln = tarfile.TarInfo(linkpath)
        ln.type, ln.linkname = tarfile.SYMTYPE, os.path.join(*([".."] * len(steps)))
        tf.addfile(ln)
        esc = tarfile.TarInfo("escape")
        esc.type, esc.linkname = tarfile.SYMTYPE, linkpath + "/../"
        tf.addfile(esc)
        data = b"OUTSIDE-WRITE"
        f = tarfile.TarInfo("escape/written-outside.txt")
        f.size, f.mode = len(data), 0o644
        tf.addfile(f, io.BytesIO(data))
    return path


@test
def test_efm2_a_link_chain_past_path_max_is_refused_by_hand(ctx: Ctx):
    """POSIX: the real chain, with the by-hand path forced."""
    if os.name == "nt":
        raise SkipTest("POSIX only (symlink chains and PATH_MAX)")
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="halo-r8b3-chain-")).resolve()
    dest = top / "rt"
    real, fake = _old_python_extractall()
    tarfile.TarFile.extractall = fake
    try:
        ok, why = unpack_archive(_chain_tar(top / "a.tar"), dest)
    except OSError as e:
        ok, why = None, repr(e)
    finally:
        tarfile.TarFile.extractall = real
    ctx.check(f"the unpack is refused, got {ok} {why!r}", ok is False)
    ctx.check("nothing was written beside the runtime folder", not (top / "written-outside.txt").exists())


@test
def test_efm2_a_place_realpath_cannot_resolve_is_refused_by_hand(ctx: Ctx):
    """All systems: a realpath that gives up (as on ENAMETOOLONG) is read as 'not known to be inside'."""
    from halo_harness.providers import local_runtime_fetch as lrf
    top = Path(tempfile.mkdtemp(prefix="halo-r8b3-rp-")).resolve()
    dest = top / "rt"
    (dest / "deep").mkdir(parents=True)  # as written by the archive's first member
    with tarfile.open(top / "a.tar", "w") as tf:
        d = tarfile.TarInfo("deep")
        d.type, d.mode = tarfile.DIRTYPE, 0o755
        tf.addfile(d)
        ti = tarfile.TarInfo("deep/x.txt")
        ti.size = 1
        tf.addfile(ti, io.BytesIO(b"x"))
    real_rp = os.path.realpath

    def giving_up(p, *a, **kw):
        if "deep" in str(p):
            if kw.get("strict") or (a and a[0]):
                raise OSError(errno.ENAMETOOLONG, "File name too long", str(p))
            return os.path.abspath(p)
        return real_rp(p, *a, **kw)
    os.path.realpath = giving_up
    try:
        with tarfile.open(top / "a.tar") as tf:
            try:
                names = [m.name for m in lrf._members_kept_inside(tf, dest)]
                refused = False
            except lrf._MemberOutside as e:
                names, refused = str(e), True
    finally:
        os.path.realpath = real_rp
    ctx.check(f"a member whose place cannot be resolved is refused, got {names!r}", refused)


def _link_dir(link: Path, target: Path) -> bool:
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        if os.name != "nt":
            return False
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    return r.returncode == 0


@test
def test_efo3_zip_is_not_written_through_a_link_in_the_runtime_folder(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    top = Path(tempfile.mkdtemp(prefix="halo-r8b3-zip-")).resolve()
    outside = top / "outside"
    outside.mkdir()
    dest = top / "runtimes" / "b9999"
    dest.mkdir(parents=True)
    if not _link_dir(dest / "sub", outside):
        raise SkipTest("this host makes neither a symlink nor a junction")
    with zipfile.ZipFile(top / "a.zip", "w") as zf:
        zf.writestr("top.txt", "top")
        zf.writestr("sub/x.txt", "through the link")
    ok, why = unpack_archive(top / "a.zip", dest)
    ctx.check(f"the unpack is refused, got {ok} {why!r}", ok is False)
    ctx.check(f"nothing was written through the link, got {sorted(os.listdir(outside))}", not os.listdir(outside))
    ctx.check("no unpack folder is left beside the runtime folder",
              sorted(os.listdir(dest.parent)) == ["b9999"])
    # ordinary: a second asset into a folder an earlier one filled merges, and a same-named file is replaced
    dest2 = top / "runtimes" / "b1"
    with zipfile.ZipFile(top / "one.zip", "w") as zf:
        zf.writestr("llama-server.exe", "old")
        zf.writestr("lib/ggml.dll", "ggml")
    with zipfile.ZipFile(top / "two.zip", "w") as zf:
        zf.writestr("cudart64.dll", "cuda")
        zf.writestr("lib/cublas.dll", "cublas")
        zf.writestr("llama-server.exe", "new")
    ok1, why1 = unpack_archive(top / "one.zip", dest2)
    ok2, why2 = unpack_archive(top / "two.zip", dest2)
    ctx.check(f"both ordinary zips unpack, got {ok1} {why1!r} / {ok2} {why2!r}", ok1 is True and ok2 is True)
    got = {str(p.relative_to(dest2)).replace(os.sep, "/"): p.read_text() for p in dest2.rglob("*") if p.is_file()}
    ctx.check(f"the folder holds both, the later file replacing the earlier, got {got}",
              got == {"llama-server.exe": "new", "lib/ggml.dll": "ggml", "cudart64.dll": "cuda",
                      "lib/cublas.dll": "cublas"})
    ctx.check(f"no unpack folder is left, got {sorted(os.listdir(dest.parent))}",
              sorted(os.listdir(dest.parent)) == ["b1", "b9999"])
    shutil.rmtree(top, ignore_errors=True)


@test
def test_sc5_build_backend_pinned_to_the_ci_lock(ctx: Ctx):
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r"^\[build-system\]\s*\nrequires\s*=\s*\[([^\]]*)\]", text, re.M)
    ctx.check("pyproject.toml has a [build-system] requires list", m is not None)
    reqs = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    ctx.check(f"every build requirement is an exact pin, got {reqs}",
              bool(reqs) and all(re.fullmatch(r"[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.]*", r) for r in reqs))
    lock = (REPO / "requirements-ci.lock").read_text(encoding="utf-8")
    want = re.search(r"^setuptools==(\S+)", lock, re.M)
    ctx.check(f"setuptools is pinned to requirements-ci.lock's {want and want.group(1)}, got {reqs}",
              want is not None and f"setuptools=={want.group(1)}" in reqs)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
