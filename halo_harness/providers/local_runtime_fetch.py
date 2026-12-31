"""halo_harness.providers.local_runtime_fetch -- Halo 2.0.3 round 5c (brief
item 3), FIX PASS after the live run: fetches a pinned llama.cpp release
asset for this OS/GPU backend into `~/.halo/runtimes/<tag>/`, verified
against the GitHub Releases API's own per-asset `digest` field (confirmed
live: `"sha256:<hex>"`). Never on PATH; `halo local runtime remove`
deletes it.

Live-run correction: `GET /releases/latest` points at the project's most
recent NON-binary release (tag `v0.5.0`, one asset) -- the actual compiled
builds are PRERELEASES tagged `b<number>` (confirmed live: newest seen
`b11398`, 36 assets). `fetch_release_list` lists `GET /releases?per_page=N`
instead; `select_release_and_assets` walks that list NEWEST-tag-first and
picks the first release that actually carries the asset(s) this OS/backend
needs (a given tag is not guaranteed to ship every asset).

Live-run correction: the CUDA pick is no longer "highest asset version <=
driver version" outright -- confirmed live (driver reporting CUDA 13.2,
assets only at 12.4/13.4): same-MAJOR builds whose minor is <= the driver's
minor win first (13.2 -> no 13.x qualifies, since 13.4's minor 4 > 2); when
none qualify, fall back to the highest available 12.x build (never a
different major); only when neither exists does the caller fall back to
Vulkan. A CUDA pick also drags in the paired `cudart-*` redistributable
UNLESS a CUDA toolkit is already on this machine (`has_cuda_runtime_
installed`: a `cudart64_*.dll` on PATH on Windows, `libcudart.so*` on
Linux).

The real network calls go through `providers.http.urlopen_tls` (round 5e:
folded into the offline-mode choke point -- `build_opener` keeps urllib's
default `HTTPRedirectHandler`, so the GitHub release asset's
`browser_download_url` redirect still auto-follows, same as the plain
`urllib.request.urlopen` this used before), injected via `fetcher` for
tests -- never `open_upstream` itself (a raw socket+TLS opener with no
redirect-following of its own).
"""

from __future__ import annotations

import glob
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Optional

log = logging.getLogger("bridge")

# Asset NAME patterns per (platform, backend), `sys.platform` values as the
# platform key -- `llama-<tag>-bin-<os>-<backend>[-<ver>]-<arch>.<ext>`.
# "cuda_runtime" is the paired `cudart-*` redistributable asset (a `%s`
# template filled with the chosen CUDA version string once known).
ASSET_PATTERNS = {
    ("linux", "cpu"): r"^llama-.+-bin-ubuntu-{arch}\.tar\.gz$",
    ("linux", "vulkan"): r"^llama-.+-bin-ubuntu-vulkan-{arch}\.tar\.gz$",
    ("linux", "cuda"): r"^llama-.+-bin-ubuntu-cuda-(?P<ver>[\d.]+)-{arch}\.tar\.gz$",
    ("linux", "cuda_runtime"): r"^cudart-llama-(?:.+-)?bin-ubuntu-cuda-%s-{arch}\.tar\.gz$",
    ("win32", "cpu"): r"^llama-.+-bin-win-cpu-{arch}\.zip$",
    ("win32", "vulkan"): r"^llama-.+-bin-win-vulkan-{arch}\.zip$",
    ("win32", "cuda"): r"^llama-.+-bin-win-cuda-(?P<ver>[\d.]+)-{arch}\.zip$",
    ("win32", "cuda_runtime"): r"^cudart-llama-(?:.+-)?bin-win-cuda-%s-{arch}\.zip$",
    ("darwin", "metal"): r"^llama-.+-bin-macos-arm64\.tar\.gz$",  # Metal: Apple Silicon only (see _pattern)
    ("darwin", "cpu"): r"^llama-.+-bin-macos-{arch}\.tar\.gz$",
}

_BUILD_TAG_RE = re.compile(r"^b(\d+)$")


def cpu_arch(machine: Optional[str] = None, platform_name: Optional[str] = None) -> str:
    """The CPU word llama.cpp's asset names use: "x64" or "arm64" (anything else as `platform.machine()` says it,
    which no asset matches). `machine` None: this machine's own when `platform_name` is None too; a caller that pins
    a platform without a machine (a hermetic test) gets that platform's usual CPU (arm64 on macOS, x64 elsewhere).
    An x86_64 Python under Rosetta on an Apple Silicon Mac reads x86_64; the hardware is asked, so it gets arm64 (the
    native Metal build, which runs whatever started it)."""
    read_here = machine is None and platform_name is None
    if machine is None:
        if platform_name is None:
            import platform
            machine = platform.machine()
        else:
            machine = "arm64" if platform_name == "darwin" else "x64"
    m = (machine or "").strip().lower()
    if m in ("x86_64", "amd64", "x64", "x86-64"):
        return "arm64" if read_here and sys.platform == "darwin" and _mac_hardware_is_arm64() else "x64"
    if m in ("arm64", "aarch64", "armv8", "arm64e"):
        return "arm64"
    return m or "unknown"


def _mac_hardware_is_arm64(runner=None) -> bool:
    """`sysctl -n hw.optional.arm64` is 1 on Apple Silicon, also inside a Rosetta process (an Intel Mac has no such key
    or 0). `runner(argv) -> stdout` is the test seam; never raises."""
    argv = ["sysctl", "-n", "hw.optional.arm64"]
    try:
        if runner is None:
            from halo_harness import subprocess_safe as subprocess
            out = subprocess.run(argv, capture_output=True, text=True, timeout=5).stdout
        else:
            out = runner(argv)
        return (out or "").strip() == "1"
    except Exception:  # noqa: BLE001 -- no sysctl, a timeout, anything: not Apple Silicon as far as we can tell
        return False


def _pattern(platform_name: str, backend: str, arch: str) -> Optional[str]:
    """ASSET_PATTERNS' entry with this CPU filled in; None when the build does not exist for it."""
    pattern = ASSET_PATTERNS.get((platform_name, backend))
    if not pattern or ((platform_name, backend) == ("darwin", "metal") and arch != "arm64"):
        return None
    return pattern.replace("{arch}", re.escape(arch))


def backend_candidates(*, platform_name: str, cuda_version: Optional[str], override: Optional[str] = None,
                       machine: Optional[str] = None) -> list:
    """Priority-ordered backends to try, best first. `override`
    (`--backend`) short-circuits to exactly that one choice -- explicit
    always wins, no fallback chain. Otherwise: Metal alone on an Apple
    Silicon Mac (no fallback), the x64 cpu build on an Intel Mac. On Linux
    and Windows, x64 and arm64 alike (llama.cpp ships CUDA and Vulkan
    builds for both): CUDA then Vulkan when the driver reported a CUDA
    version (the live-run's own "else Vulkan" correction); Vulkan alone
    otherwise. Any other CPU: its cpu build. `machine`: see `cpu_arch`."""
    if override:
        return [override]
    arch = cpu_arch(machine, platform_name)
    if platform_name == "darwin":
        return ["metal"] if arch == "arm64" else ["cpu"]
    if arch not in ("x64", "arm64"):
        return ["cpu"]
    if cuda_version:
        return ["cuda", "vulkan"]
    return ["vulkan"]


def _parse_version(v: str) -> tuple:
    try:
        return tuple(int(p) for p in v.split("."))
    except ValueError:
        return (0,)


def _select_cuda_candidate(assets: list, platform_name: str, cuda_version: Optional[str], arch: str = "x64"):
    """`(ver_str, asset)` for the winning CUDA build, or `None`. Rule
    (live-run correction, see module docstring): same major as the
    driver with minor <= the driver's minor wins (highest such minor);
    else the highest available 12.x build; else `None` (no 12.x either
    -- the caller falls back to Vulkan)."""
    pattern = _pattern(platform_name, "cuda", arch)
    if not pattern or not cuda_version:
        return None
    driver = _parse_version(cuda_version)
    driver_major = driver[0] if driver else None
    driver_minor = driver[1] if len(driver) > 1 else 0
    candidates = []
    for a in assets:
        m = re.match(pattern, a.get("name") or "")
        if not m:
            continue
        candidates.append((_parse_version(m.group("ver")), m.group("ver"), a))
    if not candidates:
        return None
    same_major = [c for c in candidates
                  if c[0][0] == driver_major and (c[0][1] if len(c[0]) > 1 else 0) <= driver_minor]
    if same_major:
        same_major.sort(key=lambda c: c[0])
        return same_major[-1][1], same_major[-1][2]
    twelve_x = [c for c in candidates if c[0][0] == 12]
    if twelve_x:
        twelve_x.sort(key=lambda c: c[0])
        return twelve_x[-1][1], twelve_x[-1][2]
    return None


def pick_assets(assets: "list[dict]", *, platform_name: str, backend: str,
                 cuda_version: Optional[str] = None, machine: Optional[str] = None) -> "Optional[list[dict]]":
    """One or two asset dicts (main + the paired `cudart-*` for CUDA) from
    ONE release's `assets` list -- `None` when nothing matches this
    (platform, backend, CPU) at all. `machine`: see `cpu_arch`."""
    arch = cpu_arch(machine, platform_name)
    if backend == "cuda":
        candidate = _select_cuda_candidate(assets, platform_name, cuda_version, arch)
        if candidate is None:
            return None
        ver_str, main = candidate
        runtime_tpl = _pattern(platform_name, "cuda_runtime", arch)
        runtime = None
        if runtime_tpl:
            runtime_pattern = runtime_tpl % re.escape(ver_str)
            runtime = next((a for a in assets if re.match(runtime_pattern, a.get("name") or "")), None)
        return [main, runtime] if runtime else [main]
    pattern = _pattern(platform_name, backend, arch)
    if not pattern:
        return None
    match = next((a for a in assets if re.match(pattern, a.get("name") or "")), None)
    return [match] if match else None


def _build_tag_releases_newest_first(releases: "list[dict]") -> "list[dict]":
    """Every release whose tag matches `^b\\d+$` (the live-run's own
    finding: THIS pattern, not the `prerelease` boolean, is what actually
    distinguishes a compiled-binary release here), newest numeric tag
    first."""
    tagged = []
    for r in releases or []:
        if not isinstance(r, dict):
            continue
        m = _BUILD_TAG_RE.match(r.get("tag_name") or "")
        if m:
            tagged.append((int(m.group(1)), r))
    tagged.sort(key=lambda t: t[0], reverse=True)
    return [r for _n, r in tagged]


def select_release_and_assets(releases: "list[dict]", *, platform_name: str, backend: str,
                               cuda_version: Optional[str] = None, machine: Optional[str] = None):
    """`(release, chosen_assets)` for the NEWEST `b<number>`-tagged
    release that actually carries the needed asset(s) -- `None` when no
    release in the list does. A given tag is not guaranteed to ship every
    asset, so this searches backward through the list rather than only
    ever looking at the newest one."""
    for release in _build_tag_releases_newest_first(releases):
        assets = release.get("assets")
        if not isinstance(assets, list):
            continue
        chosen = pick_assets(assets, platform_name=platform_name, backend=backend, cuda_version=cuda_version,
                             machine=machine)
        if chosen:
            return release, chosen
    return None


def has_cuda_runtime_installed(*, platform_name: Optional[str] = None, path_dirs: "Optional[list]" = None) -> bool:
    """Whether a CUDA toolkit/runtime is already on this machine (a
    `cudart64_*.dll` on `PATH` on Windows, `libcudart.so*` on Linux) --
    when True, the paired `cudart-*` redistributable asset is skipped.
    macOS has no CUDA at all, so this is always True (irrelevant) there.
    `path_dirs` replaces a `$PATH` split (the test seam); never raises."""
    platform_name = platform_name or sys.platform
    if platform_name not in ("win32", "linux"):
        return True
    if path_dirs is None:
        path_dirs = (os.environ.get("PATH") or "").split(os.pathsep)
    pattern = "cudart64_*.dll" if platform_name == "win32" else "libcudart.so*"
    for d in path_dirs:
        try:
            if glob.glob(os.path.join(d, pattern)):
                return True
        except OSError:
            continue
    return False


def verify_digest(file_path, digest: "Optional[str]") -> bool:
    """GitHub's per-asset `digest` field -- confirmed live, `"sha256:
    <hex>"`. `False` (never raises) on a missing/empty digest, an
    unrecognized algorithm name, or an actual mismatch. 3.6.0.46: only
    sha256 and sha512 are taken (not md5, sha1 or a shake digest)."""
    if not digest or not isinstance(digest, str):
        return False
    algo, _, hexval = digest.partition(":")
    if not hexval:
        algo, hexval = "sha256", digest
    if algo.lower() not in ("sha256", "sha512"):
        return False
    hasher = hashlib.new(algo.lower())
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                hasher.update(chunk)
    except OSError:
        return False
    return hasher.hexdigest().lower() == hexval.lower()


def _default_fetcher(url: str, headers: dict) -> "tuple[int, bytes]":
    import urllib.request
    from halo_harness.providers.http import urlopen_tls
    req = urllib.request.Request(url, headers=headers or {})
    with urlopen_tls(req, timeout=20) as resp:  # auto-follows the asset redirect
        return resp.status, resp.read()


def fetch_release_list(repo: str = "ggml-org/llama.cpp", *, per_page: int = 10, fetcher=None) -> Optional[list]:
    """`GET /repos/<repo>/releases?per_page=<n>` -- `None` on any failure
    (never raises). `fetcher(url, headers) -> (status, body_bytes)` is
    the full network seam; tests always inject their own, built from a
    fixture copied from the real releases JSON shape."""
    fetcher = fetcher or _default_fetcher
    try:
        status, body = fetcher(f"https://api.github.com/repos/{repo}/releases?per_page={per_page}",
                                {"Accept": "application/vnd.github+json"})
    except Exception as e:
        log.debug("local_runtime_fetch: fetch_release_list failed: %s", e)
        return None
    if status != 200:
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if isinstance(data, list) else None


def download_asset(url: str, dest_path, *, fetcher=None) -> "tuple[bool, str]":
    fetcher = fetcher or _default_fetcher
    try:
        status, body = fetcher(url, {})
    except Exception as e:
        return False, f"download failed: {e}"
    if status != 200:
        return False, f"download failed: HTTP {status}"
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(body)
    return True, f"downloaded {len(body)} bytes"


class _MemberOutside(Exception):
    pass


def _unanchored(name: str) -> bool:
    """A tar member or link name with no root and no drive, read both as a POSIX and as a Windows name."""
    from pathlib import PurePosixPath, PureWindowsPath
    return not any(p.anchor for p in (PurePosixPath(name), PureWindowsPath(name)))


def _members_kept_inside(tf, dest_dir):
    """3.6.0.46 (DC-3, bandit B202): for a Python whose extractall has no `filter=`, the members of a tarball, each
    checked just before extractall writes it (so the links already written count, as the `data` filter checks):
    only files, folders and links; no root or drive in a name or a link's target; the member's own place, and a
    link's target, are inside the destination once every link on the way is followed. `_MemberOutside` otherwise.
    3.6.0.48 (EF-M2): a place whose links cannot all be followed (a chain past PATH_MAX, a loop) is not inside;
    (DC-3, EF-M3) each member's mode and owner are those the `data` filter gives."""
    root = os.path.normcase(_real_or_raise(dest_dir))

    def inside(*parts) -> bool:
        try:
            p = os.path.normcase(_real_or_raise(os.path.join(dest_dir, *parts)))
        except OSError:
            return False
        return p == root or p.startswith(root.rstrip(os.sep) + os.sep)

    for m in tf.getmembers():
        if not (m.isfile() or m.isdir() or m.issym() or m.islnk()):
            raise _MemberOutside(f"{m.name!r} is not a file, a folder or a link")
        links = m.issym() or m.islnk()
        if not _unanchored(m.name) or (links and not _unanchored(m.linkname)) or not inside(m.name) \
                or (m.issym() and not inside(os.path.dirname(m.name), m.linkname)) \
                or (m.islnk() and not inside(m.linkname)):
            raise _MemberOutside(f"{m.name!r} would be written outside the destination")
        _refuse_hard_link_to_symlink(m, dest_dir)
        _as_the_data_filter_sets(m)
        yield m


def _real_or_raise(path, _again: bool = True) -> str:
    """os.path.realpath of `path`, but an OSError where a link on the way cannot be followed (the non-strict
    realpath then returns the rest unresolved, CVE-2025-4517). The part that does not exist yet holds no links: it is
    joined as written. A link whose target does not exist yet (a .so chain listed before its file) is allowed, as
    tarfile's `data` filter allows a missing target: its target's place is checked once more the same way, so a loop
    or a chain past PATH_MAX after it still raises. A volume where strict resolution is not supported at all
    (Windows error 1 or 50) is read with the non-strict realpath, as before 3.6.0.48."""
    head, tail = str(path), []
    while not os.path.lexists(head):
        parent, name = os.path.split(head)
        if parent == head:
            break
        if name:
            tail.append(name)
        head = parent
    try:
        real = os.path.realpath(head, strict=True)
    except FileNotFoundError:
        if not _again:
            raise
        return _real_or_raise(os.path.join(os.path.realpath(head), *reversed(tail)), _again=False)
    except OSError as e:
        if getattr(e, "winerror", None) not in (1, 50):
            raise
        real = os.path.realpath(head)
    return os.path.normpath(os.path.join(real, *reversed(tail)))


def _as_the_data_filter_sets(m):
    """3.6.0.48 (DC-3, EF-M3): the mode and owner tarfile's `data` filter gives a member: no set-user-id,
    set-group-id or sticky bit and no group or other write; a file the owner can read and write (and run only if
    the archive let its owner run it), a folder its owner can enter; the running user as owner (tarfile changes the
    owner only when run as root: the archive's names are cleared so that it cannot look them up)."""
    if m.isfile() or m.islnk():
        mode = m.mode & 0o755
        if not mode & 0o100:
            mode &= ~0o111
        m.mode = mode | 0o600
    elif m.isdir():
        m.mode = (m.mode & 0o755) | 0o700
    m.uid = os.geteuid() if hasattr(os, "geteuid") else 0
    m.gid = os.getegid() if hasattr(os, "getegid") else 0
    m.uname = m.gname = ""


def _refuse_hard_link_to_symlink(m, dest_dir):
    """3.6.0.46: a hard link whose target, as written so far, is a symlink. tarfile then copies that symlink to the
    hard link's own place, where its relative target can lead outside the destination (the `data` filter checks
    the target's place only)."""
    if m.islnk() and os.path.islink(os.path.join(dest_dir, m.linkname)):
        raise _MemberOutside(f"{m.name!r} is a hard link to a symlink")


def _data_filter_no_hard_link_to_symlink(member, dest_path):
    import tarfile
    new = tarfile.data_filter(member, dest_path)
    if new is not None:
        _refuse_hard_link_to_symlink(new, dest_path)
    return new


def _is_link_or_junction(path: str) -> bool:
    if os.path.islink(path):
        return True
    try:
        return bool(getattr(os.lstat(path), "st_file_attributes", 0) & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT
    except OSError:
        return False


def _move_into(src: str, dst: str) -> None:
    """3.6.0.48 (EF-O3): move what `src` holds into `dst`: a folder already there (a real one, from an earlier
    asset) is filled; a file replaces the one of its name (a rename replaces a link itself, never what it leads
    to); a folder whose place in `dst` is a link or a junction is `_MemberOutside`."""
    for name in sorted(os.listdir(src)):
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isdir(s) and not os.path.islink(s):
            if _is_link_or_junction(d):
                raise _MemberOutside(f"{name!r} is a link or junction already in the destination")
            if os.path.isdir(d):
                _move_into(s, d)
                continue
        os.replace(s, d)


def unpack_archive(archive_path, dest_dir) -> "tuple[bool, str]":
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    archive_path = str(archive_path)
    try:
        if archive_path.endswith(".zip"):
            import zipfile
            with zipfile.ZipFile(archive_path) as zf:
                # 3.3.14.0 R2 (REVIEW #35, PERMS-14): ZipFile.extractall takes no `filter=`; what keeps a member
                # inside dest_dir is zipfile's own name cleaning (it drops a drive, a leading slash and `..` parts)
                # 3.6.0.48 (EF-O3): into a new folder beside dest_dir, then moved into place, so that a link or
                # junction already in dest_dir is never written through
                import shutil
                fresh = tempfile.mkdtemp(prefix=".unpack-", dir=str(dest_dir.parent))
                try:
                    zf.extractall(fresh)
                    try:
                        _move_into(fresh, str(dest_dir))
                    except _MemberOutside as e:
                        return False, f"unpack failed: {e}"
                finally:
                    shutil.rmtree(fresh, ignore_errors=True)
        else:
            import tarfile
            with tarfile.open(archive_path) as tf:
                try:  # py3.12+: refuse path traversal/odd members (the `data` filter), and a hard link to a symlink
                    tf.extractall(dest_dir, filter=_data_filter_no_hard_link_to_symlink)
                except _MemberOutside as e:
                    return False, f"unpack failed: {e}"
                except TypeError:  # older Python without the `filter` kwarg: each member is checked by hand
                    try:
                        tf.extractall(dest_dir, members=_members_kept_inside(tf, dest_dir))
                    except _MemberOutside as e:
                        return False, f"unpack failed: {e}"
    except Exception as e:
        return False, f"unpack failed: {e}"
    return True, f"unpacked into {dest_dir}"


def consent_sentence(asset_names: "list[str]", total_size_bytes: int, dest_dir, *,
                      vulkan_alternative_size: Optional[int] = None) -> str:
    """Brief item 3: "names the size, the URL and the destination" --
    URLs are shown separately by the caller right before this sentence.
    Fix pass: also names the smaller `--backend vulkan` alternative's
    size when one was found, for a CUDA pick (two downloads, often
    hundreds of MB)."""
    from halo_harness.providers.ollama_panel import human_bytes
    names = " and ".join(asset_names)
    text = (f"Halo found no llama-server runtime on PATH or in {dest_dir} and can download {names} "
            f"({human_bytes(total_size_bytes)} total) and unpack it there -- never added to PATH, "
            f"removable later with `halo local runtime remove`.")
    if vulkan_alternative_size is not None:
        text += (f" A smaller, slower `--backend vulkan` build ({human_bytes(vulkan_alternative_size)}) "
                  f"is also available instead.")
    return text


def fetch_and_install_llama_server(*, state_dir, version_tag: str, assets: "list[dict]", fetcher=None,
                                    tmp_dir: Optional[Path] = None) -> "tuple[bool, str]":
    """Downloads, verifies (every asset's own `digest`), and unpacks the
    ALREADY-CHOSEN `assets` (see `select_release_and_assets`/
    `has_cuda_runtime_installed` -- this function re-selects nothing) into
    `~/.halo/runtimes/<version_tag>/`. Call only AFTER the caller already
    printed `consent_sentence` and got a yes. `(False, reason)` on the
    first failure; nothing already unpacked from an earlier asset is
    rolled back, matching "never silent" with a plain reason rather than
    a half-silent partial install."""
    from halo_harness.providers.local_runtime import runtimes_dir
    if not assets:
        return False, "no assets chosen to install"
    dest_dir = runtimes_dir(state_dir) / version_tag
    work_dir = Path(tmp_dir) if tmp_dir is not None else Path(tempfile.mkdtemp(prefix="halo-runtime-dl-"))
    try:
        for asset in assets:
            archive_path = work_dir / Path(asset["name"]).name  # 3.6.0.46: the name's last part, never a path
            ok, msg = download_asset(asset["browser_download_url"], archive_path, fetcher=fetcher)
            if not ok:
                return False, msg
            if not verify_digest(archive_path, asset.get("digest")):
                return False, f"digest verification failed for {asset['name']}"
            ok2, msg2 = unpack_archive(archive_path, dest_dir)
            if not ok2:
                return False, msg2
        return True, f"installed into {dest_dir}"
    finally:  # 3.3.14.0 R2 (REVIEW #35): the downloaded archives go, whether the install worked or not
        import shutil
        for asset in assets:
            (work_dir / Path(asset["name"]).name).unlink(missing_ok=True)
        if tmp_dir is None:
            shutil.rmtree(work_dir, ignore_errors=True)


def remove_runtime(state_dir, version_tag: Optional[str] = None) -> "tuple[bool, str]":
    """`halo local runtime remove [VERSION]` -- removes one installed
    version, or every installed version when `version_tag` is omitted."""
    import shutil
    from halo_harness.providers.local_runtime import runtimes_dir
    root = runtimes_dir(state_dir)
    target = (root / version_tag) if version_tag else root
    if not target.is_dir():
        return False, f"nothing installed at {target}"
    shutil.rmtree(target, ignore_errors=True)
    return True, f"removed {target}"
