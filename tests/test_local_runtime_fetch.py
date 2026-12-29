"""tests.test_local_runtime_fetch -- Halo 2.0.3 round 5c, FIX PASS after
the live run: the llama.cpp release-LIST walk (never `/releases/latest`,
which points at a non-binary release live), the corrected CUDA
major/minor selection rule with 12.x fallback, the paired `cudart-*`
redistributable, `has_cuda_runtime_installed`, and digest verification --
against a fixture copied from the REAL releases JSON shape (tags,
prerelease flags, asset names, sizes, digests). Never the real network.
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()

_MB = 1024 * 1024


def _asset(name: str, size_mb: float) -> dict:
    return {"name": name, "browser_download_url": f"https://github.com/ggml-org/llama.cpp/releases/download/x/{name}",
            "digest": f"sha256:{hashlib.sha256(name.encode()).hexdigest()}", "size": int(size_mb * _MB)}


# Live-run fixture (facts from the fix-pass brief): /releases/latest would
# point here -- NOT a b-tagged binary release, must never be selected.
_NON_BINARY_RELEASE = {"tag_name": "v0.5.0", "prerelease": False,
                       "assets": [_asset("llama.cpp-v0.5.0-source.tar.gz", 2.0)]}

# The newest real binary release seen live: b11398, 36 assets (subset
# relevant to these tests reproduced here).
_B11398 = {"tag_name": "b11398", "prerelease": True, "assets": [
    _asset("llama-b11398-bin-win-cuda-12.4-x64.zip", 251.6),
    _asset("cudart-llama-b11398-bin-win-cuda-12.4-x64.zip", 373.3),
    _asset("llama-b11398-bin-win-cuda-13.4-x64.zip", 145.9),
    _asset("cudart-llama-b11398-bin-win-cuda-13.4-x64.zip", 403.9),
    _asset("llama-b11398-bin-win-vulkan-x64.zip", 31.8),
    _asset("llama-b11398-bin-win-cpu-x64.zip", 20.0),
    _asset("llama-b11398-bin-macos-arm64.tar.gz", 30.0),
    _asset("llama-b11398-bin-macos-x64.tar.gz", 28.0),
    _asset("llama-b11398-bin-ubuntu-x64.tar.gz", 22.0),
    _asset("llama-b11398-bin-ubuntu-cuda-12.8-x64.tar.gz", 240.0),
    _asset("cudart-llama-b11398-bin-ubuntu-cuda-12.8-x64.tar.gz", 360.0),
    _asset("llama-b11398-bin-ubuntu-cuda-13.4-x64.tar.gz", 150.0),
    _asset("cudart-llama-b11398-bin-ubuntu-cuda-13.4-x64.tar.gz", 400.0),
    _asset("llama-b11398-bin-ubuntu-vulkan-x64.tar.gz", 33.0),
    _asset("llama-b11398-bin-ubuntu-rocm-10.0-x64.tar.gz", 200.0),
]}

# A NEWER tag that only shipped a cpu asset (a real occurrence: a given
# tag is not guaranteed to carry every asset) -- pins "search backward
# through the list, never just the newest tag".
_B11399_PARTIAL = {"tag_name": "b11399", "prerelease": True,
                   "assets": [_asset("llama-b11399-bin-win-cpu-x64.zip", 20.1)]}

_RELEASE_LIST = [_B11399_PARTIAL, _NON_BINARY_RELEASE, _B11398]


@test
def test_backend_candidates_chain(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import backend_candidates
    ctx.check("darwin is metal-only, no fallback",
              backend_candidates(platform_name="darwin", cuda_version="12.8") == ["metal"])
    ctx.check("a driver CUDA version tries cuda then vulkan",
              backend_candidates(platform_name="win32", cuda_version="13.2") == ["cuda", "vulkan"])
    ctx.check("no driver -> vulkan alone",
              backend_candidates(platform_name="win32", cuda_version=None) == ["vulkan"])
    ctx.check("--backend overrides outright, no chain",
              backend_candidates(platform_name="win32", cuda_version="13.2", override="cpu") == ["cpu"])


@test
def test_select_release_and_assets_win32_driver_13_2_falls_back_to_cuda_12_4_pair(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="cuda",
                                                 cuda_version="13.2")
    ctx.check(f"the binary release, not v0.5.0, got {release['tag_name']}", release["tag_name"] == "b11398")
    names = sorted(a["name"] for a in chosen)
    ctx.check(f"12.4 main+cudart pair (13.4's minor 4 > driver minor 2), got {names}",
              names == ["cudart-llama-b11398-bin-win-cuda-12.4-x64.zip", "llama-b11398-bin-win-cuda-12.4-x64.zip"])


@test
def test_select_release_and_assets_win32_driver_13_4_picks_cuda_13_4_pair(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    _release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="cuda",
                                                  cuda_version="13.4")
    names = sorted(a["name"] for a in chosen)
    ctx.check(f"13.4 main+cudart pair (minor 4 <= driver minor 4), got {names}",
              names == ["cudart-llama-b11398-bin-win-cuda-13.4-x64.zip", "llama-b11398-bin-win-cuda-13.4-x64.zip"])


@test
def test_select_release_and_assets_linux_driver_12_8_picks_cuda_12_8_pair(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    _release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="linux", backend="cuda",
                                                  cuda_version="12.8")
    names = sorted(a["name"] for a in chosen)
    ctx.check(f"ubuntu cuda-12.8 pair, got {names}",
              names == ["cudart-llama-b11398-bin-ubuntu-cuda-12.8-x64.tar.gz",
                        "llama-b11398-bin-ubuntu-cuda-12.8-x64.tar.gz"])


@test
def test_select_release_and_assets_darwin_metal(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    _release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="darwin", backend="metal")
    ctx.check(f"macos-arm64, single asset, got {[a['name'] for a in chosen]}",
              [a["name"] for a in chosen] == ["llama-b11398-bin-macos-arm64.tar.gz"])


@test
def test_select_release_and_assets_no_nvidia_means_vulkan(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    _release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="vulkan",
                                                  cuda_version=None)
    ctx.check(f"win vulkan asset, got {[a['name'] for a in chosen]}",
              [a["name"] for a in chosen] == ["llama-b11398-bin-win-vulkan-x64.zip"])


@test
def test_select_release_and_assets_backend_override_vulkan(ctx: Ctx):
    """--backend vulkan: bypasses the cuda-version algorithm outright,
    even with a real driver version present."""
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    _release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="vulkan",
                                                  cuda_version="13.2")
    ctx.check(f"vulkan asset regardless of the driver version, got {[a['name'] for a in chosen]}",
              [a["name"] for a in chosen] == ["llama-b11398-bin-win-vulkan-x64.zip"])


@test
def test_select_release_and_assets_searches_backward_past_a_partial_newer_tag(ctx: Ctx):
    """b11399 (newest) ships only a cpu asset -- asking for vulkan must
    search backward to b11398 rather than failing outright."""
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    release, chosen = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="vulkan")
    ctx.check(f"found on the OLDER b11398, not the newer partial b11399, got {release['tag_name']}",
              release["tag_name"] == "b11398")
    ctx.check(f"the vulkan asset itself, got {[a['name'] for a in chosen]}",
              [a["name"] for a in chosen] == ["llama-b11398-bin-win-vulkan-x64.zip"])
    # cpu, however, IS on the newest tag -- confirms "newest that carries
    # the asset", not "always the second-newest".
    release_cpu, _chosen_cpu = select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="cpu")
    ctx.check(f"cpu found on the newest tag b11399, got {release_cpu['tag_name']}",
              release_cpu["tag_name"] == "b11399")


# ---- 3.6.0.0 fix pass (models-ollama): the build is the one for this machine's CPU ----------------------------------

_ARM_RELEASE = {"tag_name": "b11400", "prerelease": True, "assets": [
    _asset("llama-b11400-bin-win-cpu-x64.zip", 20.0),
    _asset("llama-b11400-bin-win-cpu-arm64.zip", 19.0),
    _asset("llama-b11400-bin-win-vulkan-x64.zip", 31.8),
    _asset("llama-b11400-bin-macos-arm64.tar.gz", 30.0),
    _asset("llama-b11400-bin-macos-x64.tar.gz", 28.0),
    _asset("llama-b11400-bin-ubuntu-x64.tar.gz", 22.0),
    _asset("llama-b11400-bin-ubuntu-vulkan-x64.tar.gz", 33.0),
]}


@test
def test_backend_candidates_follow_the_cpu(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import backend_candidates
    ctx.check("an Apple Silicon Mac: metal",
              backend_candidates(platform_name="darwin", cuda_version=None, machine="arm64") == ["metal"])
    ctx.check("an Intel Mac: the x64 cpu build, never the arm64 metal one",
              backend_candidates(platform_name="darwin", cuda_version=None, machine="x86_64") == ["cpu"])
    # llama.cpp ships arm64 CUDA and Vulkan builds for Linux and Windows (release b12426:
    # ubuntu-cuda-13.5-arm64, ubuntu-vulkan-arm64, win-cuda-13.5-arm64, win-vulkan-arm64): same chain as x64.
    ctx.check("an arm64 Linux box with an NVIDIA driver: cuda then vulkan (its GPU builds), never cpu only",
              backend_candidates(platform_name="linux", cuda_version="13.5", machine="aarch64") == ["cuda", "vulkan"])
    ctx.check("an arm64 Windows box with no NVIDIA driver: vulkan",
              backend_candidates(platform_name="win32", cuda_version=None, machine="ARM64") == ["vulkan"])
    ctx.check("an x64 Windows box keeps its chain",
              backend_candidates(platform_name="win32", cuda_version="13.2", machine="AMD64") == ["cuda", "vulkan"])
    ctx.check("a CPU llama.cpp ships no GPU build for (s390x): cpu",
              backend_candidates(platform_name="linux", cuda_version=None, machine="s390x") == ["cpu"])


# Asset names exactly as llama.cpp release b12426 lists them (gh api repos/ggml-org/llama.cpp/releases/tags/b12426):
# the Windows cudart redistributables carry no build tag, the Linux ones do.
_B12426 = {"tag_name": "b12426", "prerelease": True, "assets": [_asset(n, 100.0) for n in (
    "cudart-llama-b12426-bin-ubuntu-cuda-12.8-x64.tar.gz",
    "cudart-llama-b12426-bin-ubuntu-cuda-13.5-arm64.tar.gz",
    "cudart-llama-b12426-bin-ubuntu-cuda-13.5-x64.tar.gz",
    "cudart-llama-bin-win-cuda-12.4-x64.zip",
    "cudart-llama-bin-win-cuda-13.5-arm64.zip",
    "cudart-llama-bin-win-cuda-13.5-x64.zip",
    "llama-b12426-bin-macos-arm64.tar.gz",
    "llama-b12426-bin-macos-x64.tar.gz",
    "llama-b12426-bin-ubuntu-arm64.tar.gz",
    "llama-b12426-bin-ubuntu-cuda-12.8-x64.tar.gz",
    "llama-b12426-bin-ubuntu-cuda-13.5-arm64.tar.gz",
    "llama-b12426-bin-ubuntu-cuda-13.5-x64.tar.gz",
    "llama-b12426-bin-ubuntu-vulkan-arm64.tar.gz",
    "llama-b12426-bin-ubuntu-vulkan-x64.tar.gz",
    "llama-b12426-bin-ubuntu-x64.tar.gz",
    "llama-b12426-bin-win-cpu-arm64.zip",
    "llama-b12426-bin-win-cpu-x64.zip",
    "llama-b12426-bin-win-cuda-12.4-x64.zip",
    "llama-b12426-bin-win-cuda-13.5-arm64.zip",
    "llama-b12426-bin-win-cuda-13.5-x64.zip",
    "llama-b12426-bin-win-vulkan-arm64.zip",
    "llama-b12426-bin-win-vulkan-x64.zip")]}


@test
def test_arm64_linux_and_windows_get_their_gpu_builds_with_the_cuda_runtime(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets as sel

    def names(platform_name, backend, machine, cuda=None):
        got = sel([_B12426], platform_name=platform_name, backend=backend, machine=machine, cuda_version=cuda)
        return sorted(a["name"] for a in got[1]) if got else None
    got = names("linux", "cuda", "aarch64", "13.5")
    ctx.check(f"arm64 Linux cuda 13.5: the arm64 build and its cudart, got {got}",
              got == ["cudart-llama-b12426-bin-ubuntu-cuda-13.5-arm64.tar.gz",
                      "llama-b12426-bin-ubuntu-cuda-13.5-arm64.tar.gz"])
    got = names("linux", "vulkan", "aarch64")
    ctx.check(f"arm64 Linux vulkan: ubuntu-vulkan-arm64, got {got}", got == ["llama-b12426-bin-ubuntu-vulkan-arm64.tar.gz"])
    got = names("win32", "vulkan", "ARM64")
    ctx.check(f"arm64 Windows vulkan: win-vulkan-arm64, got {got}", got == ["llama-b12426-bin-win-vulkan-arm64.zip"])
    got = names("win32", "cuda", "ARM64", "13.5")
    ctx.check(f"arm64 Windows cuda 13.5: the arm64 build and its untagged cudart, got {got}",
              got == ["cudart-llama-bin-win-cuda-13.5-arm64.zip", "llama-b12426-bin-win-cuda-13.5-arm64.zip"])
    got = names("win32", "cuda", "AMD64", "12.4")
    ctx.check(f"x64 Windows cuda 12.4: the build and its untagged cudart, got {got}",
              got == ["cudart-llama-bin-win-cuda-12.4-x64.zip", "llama-b12426-bin-win-cuda-12.4-x64.zip"])


@test
def test_cpu_arch_reads_this_machine_and_sees_through_rosetta(ctx: Ctx):
    """`machine` None and no pinned platform: the real path reads platform.machine(); on a Mac an x86_64 Python under
    Rosetta reads x86_64 although the hardware is Apple Silicon (sysctl hw.optional.arm64 = 1), and gets arm64."""
    import platform
    from unittest import mock
    from halo_harness.providers import local_runtime_fetch as f
    with mock.patch.object(platform, "machine", lambda: "ARM64"):
        ctx.check(f"platform.machine() ARM64 -> arm64, got {f.cpu_arch()}", f.cpu_arch() == "arm64")
    with mock.patch.object(platform, "machine", lambda: "x86_64"), mock.patch.object(f.sys, "platform", "darwin"), \
            mock.patch.object(f, "_mac_hardware_is_arm64", lambda: True):
        ctx.check(f"x86_64 Python under Rosetta on Apple Silicon -> arm64, got {f.cpu_arch()}", f.cpu_arch() == "arm64")
    with mock.patch.object(platform, "machine", lambda: "x86_64"), mock.patch.object(f.sys, "platform", "darwin"), \
            mock.patch.object(f, "_mac_hardware_is_arm64", lambda: False):
        ctx.check(f"an Intel Mac stays x64, got {f.cpu_arch()}", f.cpu_arch() == "x64")
    ctx.check("sysctl says 1 -> Apple Silicon", f._mac_hardware_is_arm64(runner=lambda argv: "1\n") is True)
    ctx.check("sysctl says 0 -> not", f._mac_hardware_is_arm64(runner=lambda argv: "0\n") is False)

    def boom(argv):
        raise OSError("no sysctl")
    ctx.check("sysctl missing or failing -> not (never raises)", f._mac_hardware_is_arm64(runner=boom) is False)


@test
def test_the_asset_is_the_one_for_this_cpu_or_none(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets as sel

    def names(platform_name, backend, machine):
        got = sel([_ARM_RELEASE], platform_name=platform_name, backend=backend, machine=machine)
        return [a["name"] for a in got[1]] if got else None
    ctx.check("an Intel Mac's cpu build is macos-x64",
              names("darwin", "cpu", "x86_64") == ["llama-b11400-bin-macos-x64.tar.gz"])
    ctx.check("an Apple Silicon Mac's metal build is macos-arm64",
              names("darwin", "metal", "arm64") == ["llama-b11400-bin-macos-arm64.tar.gz"])
    ctx.check(f"an Intel Mac asked for metal never gets the arm64 build, got {names('darwin', 'metal', 'x86_64')}",
              "llama-b11400-bin-macos-arm64.tar.gz" not in (names("darwin", "metal", "x86_64") or []))
    ctx.check(f"an arm64 Windows box's cpu build is win-cpu-arm64, got {names('win32', 'cpu', 'ARM64')}",
              names("win32", "cpu", "ARM64") == ["llama-b11400-bin-win-cpu-arm64.zip"])
    ctx.check(f"an arm64 Windows box asked for vulkan, in a release with no win-vulkan-arm64: nothing, never the x64 "
              f"one, got {names('win32', 'vulkan', 'ARM64')}",
              names("win32", "vulkan", "ARM64") is None)
    ctx.check(f"an arm64 Linux box: no ubuntu arm64 build in this release, nothing, got "
              f"{names('linux', 'cpu', 'aarch64')}", names("linux", "cpu", "aarch64") is None)
    ctx.check(f"an x64 Linux box still gets ubuntu-x64, got {names('linux', 'cpu', 'x86_64')}",
              names("linux", "cpu", "x86_64") == ["llama-b11400-bin-ubuntu-x64.tar.gz"])


@test
def test_select_release_and_assets_none_when_nothing_matches(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import select_release_and_assets
    ctx.check("no rocm backend recognized at all -> None",
              select_release_and_assets(_RELEASE_LIST, platform_name="win32", backend="rocm") is None)


@test
def test_has_cuda_runtime_installed_via_injected_path_dirs(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import has_cuda_runtime_installed
    empty_dir = Path(tempfile.mkdtemp(prefix="no-cuda-"))
    ctx.check("nothing on PATH -> False (win32)",
              has_cuda_runtime_installed(platform_name="win32", path_dirs=[str(empty_dir)]) is False)
    ctx.check("nothing on PATH -> False (linux)",
              has_cuda_runtime_installed(platform_name="linux", path_dirs=[str(empty_dir)]) is False)
    win_dir = Path(tempfile.mkdtemp(prefix="has-cuda-win-"))
    (win_dir / "cudart64_120.dll").write_bytes(b"")
    ctx.check("cudart64_*.dll present -> True (win32)",
              has_cuda_runtime_installed(platform_name="win32", path_dirs=[str(win_dir)]) is True)
    linux_dir = Path(tempfile.mkdtemp(prefix="has-cuda-linux-"))
    (linux_dir / "libcudart.so.12").write_bytes(b"")
    ctx.check("libcudart.so* present -> True (linux)",
              has_cuda_runtime_installed(platform_name="linux", path_dirs=[str(linux_dir)]) is True)
    ctx.check("macOS has no CUDA -- always True (never blocks)",
              has_cuda_runtime_installed(platform_name="darwin", path_dirs=[str(empty_dir)]) is True)


@test
def test_verify_digest_matching_and_mismatching(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import verify_digest
    d = Path(tempfile.mkdtemp(prefix="digest-"))
    p = d / "asset.bin"
    data = b"pretend llama-server binary bytes"
    p.write_bytes(data)
    real_hex = hashlib.sha256(data).hexdigest()
    ctx.check("matching digest -> True", verify_digest(p, f"sha256:{real_hex}") is True)
    ctx.check("mismatching digest -> False", verify_digest(p, "sha256:" + "0" * 64) is False)
    ctx.check("missing digest -> False", verify_digest(p, None) is False)


@test
def test_consent_sentence_names_size_destination_and_vulkan_alternative(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import consent_sentence
    text = consent_sentence(["llama-b11398-bin-win-cuda-12.4-x64.zip", "cudart-llama-b11398-bin-win-cuda-12.4-x64.zip"],
                             (251.6 + 373.3) * _MB, "/home/u/.halo/runtimes/b11398",
                             vulkan_alternative_size=int(31.8 * _MB))
    ctx.check(f"names both assets, got {text!r}", "llama-b11398-bin-win-cuda-12.4-x64.zip" in text
              and "cudart-llama-b11398-bin-win-cuda-12.4-x64.zip" in text)
    ctx.check(f"names the destination, got {text!r}", "/home/u/.halo/runtimes/b11398" in text)
    from halo_harness.providers.ollama_panel import human_bytes
    ctx.check(f"mentions --backend vulkan as the smaller alternative with its size, got {text!r}",
              "--backend vulkan" in text and human_bytes(int(31.8 * _MB)) in text)


@test
def test_fetch_release_list_parses_a_fake_list_response(ctx: Ctx):
    import json as _json
    from halo_harness.providers.local_runtime_fetch import fetch_release_list

    def fetcher(url, headers):
        ctx.check(f"lists /releases, not /releases/latest, got {url}", "/releases?" in url and "latest" not in url)
        return 200, _json.dumps(_RELEASE_LIST).encode("utf-8")
    got = fetch_release_list(fetcher=fetcher)
    ctx.check(f"parsed as a list, got {type(got)}", isinstance(got, list) and len(got) == 3)


@test
def test_fetch_and_install_end_to_end_against_a_fake_release(ctx: Ctx):
    from halo_harness.providers.local_runtime import find_runtime_binary
    from halo_harness.providers.local_runtime_fetch import fetch_and_install_llama_server
    state_dir = Path(tempfile.mkdtemp(prefix="runtime-fetch-state-"))
    work_dir = Path(tempfile.mkdtemp(prefix="runtime-fetch-work-"))
    exe_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    zip_path = Path(tempfile.mktemp(suffix=".zip"))
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr(exe_name, b"pretend binary")
    asset_bytes = zip_path.read_bytes()
    asset_name = "llama-b11398-bin-win-cpu-x64.zip"
    assets = [{"name": asset_name, "browser_download_url": f"https://x/{asset_name}",
               "digest": f"sha256:{hashlib.sha256(asset_bytes).hexdigest()}", "size": len(asset_bytes)}]

    def fetcher(url, headers):
        return 200, asset_bytes
    ok, msg = fetch_and_install_llama_server(state_dir=state_dir, version_tag="b11398", assets=assets,
                                              fetcher=fetcher, tmp_dir=work_dir)
    ctx.check(f"install reports success, got {msg!r}", ok)
    found = find_runtime_binary("llama-server", state_dir=state_dir)
    ctx.check(f"the fetched binary is now findable, got {found}", found is not None)


@test
def test_fetch_and_install_fails_on_digest_mismatch(ctx: Ctx):
    from halo_harness.providers.local_runtime_fetch import fetch_and_install_llama_server
    state_dir = Path(tempfile.mkdtemp(prefix="runtime-fetch-bad-"))
    asset_name = "llama-b11398-bin-ubuntu-x64.tar.gz"
    assets = [{"name": asset_name, "browser_download_url": f"https://x/{asset_name}",
               "digest": "sha256:" + "0" * 64, "size": 5}]

    def fetcher(url, headers):
        return 200, b"wrong bytes"
    ok, msg = fetch_and_install_llama_server(state_dir=state_dir, version_tag="b11398", assets=assets,
                                              fetcher=fetcher)
    ctx.check(f"digest mismatch is refused, got ({ok}, {msg!r})", ok is False and "digest" in msg.lower())


@test
def test_remove_runtime(ctx: Ctx):
    from halo_harness.providers.local_runtime import runtimes_dir
    from halo_harness.providers.local_runtime_fetch import remove_runtime
    state_dir = Path(tempfile.mkdtemp(prefix="runtime-remove-"))
    target = runtimes_dir(state_dir) / "b11398"
    target.mkdir(parents=True)
    (target / "marker").write_text("x", encoding="utf-8")
    ok, msg = remove_runtime(state_dir, "b11398")
    ctx.check(f"remove succeeds, got {msg!r}", ok and not target.exists())
    ok2, msg2 = remove_runtime(state_dir, "b11398")
    ctx.check(f"removing again fails plainly, got {msg2!r}", not ok2)


def _tar(path: Path, members: list) -> Path:
    """A .tar.gz of `(name, kind, data_or_linkname)` members: kind is "file", "dir", "sym", "hard" or "fifo"."""
    import io
    import tarfile
    with tarfile.open(path, "w:gz") as tf:
        for name, kind, extra in members:
            info = tarfile.TarInfo(name)
            if kind == "file":
                info.size = len(extra)
                tf.addfile(info, io.BytesIO(extra))
                continue
            info.mode = 0o755  # a folder a release tarball holds is searchable (TarInfo's own default is 0o644)
            info.type = {"dir": tarfile.DIRTYPE, "sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE,
                         "fifo": tarfile.FIFOTYPE}[kind]
            info.linkname = extra or ""
            tf.addfile(info)
    return path


@test
def test_a_tar_member_out_of_the_runtime_folder_is_refused_without_the_filter_argument(ctx: Ctx):
    """3.6.0.46 (DC-3, bandit B202): on a Python with no `filter=` for extractall (3.10.0-3.10.11, 3.11.0-3.11.3) the
    unpack fell back to a plain extractall, and a release tarball with a `../`, an absolute or a link member wrote
    outside ~/.halo/runtimes/<tag> (its digest comes from the same API answer, so it proves transport only). That
    Python is played here by an extractall that refuses `filter=`; a member that leaves the folder fails the unpack."""
    import tarfile
    import os
    from halo_harness.providers.local_runtime_fetch import unpack_archive
    real = tarfile.TarFile.extractall

    def old_python(self, path=".", members=None, *, numeric_owner=False, **k):
        if "filter" in k:
            raise TypeError("extractall() got an unexpected keyword argument 'filter'")
        return real(self, path, members, numeric_owner=numeric_owner, filter="fully_trusted")

    top = Path(tempfile.mkdtemp(prefix="rt-tar-")).resolve()
    outside = top / "outside"
    outside.mkdir()
    bad = {"dotdot": [("../outside/a.txt", "file", b"x")],
           "deep dotdot": [("bin/../../outside/b.txt", "file", b"x")],
           "absolute": [((outside / "c.txt").as_posix(), "file", b"x")],
           "a link out, then a file through it": [("lnk", "sym", "../outside"), ("lnk/d.txt", "file", b"x")],
           "a link to the folder's own parent": [("up", "sym", ".."), ("up/outside/e.txt", "file", b"x")],
           "an absolute link": [("abs", "sym", outside.as_posix()), ("abs/f.txt", "file", b"x")],
           "a hard link out": [("h", "hard", "../outside/g.txt")],
           "a fifo": [("pipe", "fifo", None)],
           "a drive name": [("C:evil.txt", "file", b"x")],
           # a link that stays inside when made, and leaves once a later link replaces a folder on its way
           "a link made to leave by a later one": [("q", "sym", "p2/.."), ("p2", "sym", "."),
                                                   ("q/outside/h.txt", "file", b"x")]}
    tarfile.TarFile.extractall = old_python
    try:
        for i, (label, members) in enumerate(bad.items()):
            ok, why = unpack_archive(_tar(top / f"bad{i}.tar.gz", members), top / "rt" / f"bad{i}")
            ctx.check(f"{label}: the unpack fails, got {ok} {why!r}", ok is False and why.startswith("unpack failed"))
            ctx.check(f"{label}: nothing was written outside, got {sorted(p.name for p in outside.iterdir())}",
                      not any(outside.iterdir()))
        good = _tar(top / "good.tar.gz", [("build", "dir", None), ("build/bin", "dir", None),
                                          ("build/bin/llama-server", "file", b"#!bin\n"),
                                          ("build/bin/libggml.so.0", "file", b"lib"),
                                          ("build/bin/libggml.so", "sym", "libggml.so.0"),
                                          ("build/bin/sub", "sym", "."),
                                          ("build/bin/copy.so", "hard", "build/bin/libggml.so.0")])
        dest = top / "rt" / "good"
        ok, why = unpack_archive(good, dest)
        ctx.check(f"a release tarball with in-folder links unpacks, got {ok} {why!r}", ok is True)
        ctx.check("its files are there", (dest / "build/bin/llama-server").read_bytes() == b"#!bin\n"
                  and (dest / "build/bin/libggml.so").read_bytes() == b"lib"
                  and (dest / "build/bin/copy.so").read_bytes() == b"lib")
        # the breaker's regression: a `..` in a link that still ends inside the folder unpacks, as on 3.6.0.45 and
        # as the `data` filter allows it (bin/libllama.so -> ../lib/libllama.so)
        up = _tar(top / "up.tar.gz", [("lib", "dir", None), ("lib/libllama.so", "file", b"llama"),
                                      ("bin", "dir", None), ("bin/libllama.so", "sym", "../lib/libllama.so"),
                                      ("bin/hard.so", "hard", "bin/../lib/libllama.so")])
        dest = top / "rt" / "up"
        ok, why = unpack_archive(up, dest)
        ctx.check(f"a link up that stays inside unpacks, got {ok} {why!r}", ok is True)
        # (a link tarfile writes on Windows keeps the archive's `/`, which Windows cannot follow: its name is checked)
        ctx.check("its link reads the library", ok and (dest / "bin/hard.so").read_bytes() == b"llama" and (
            (dest / "bin/libllama.so").is_symlink() if os.name == "nt"
            else (dest / "bin/libllama.so").read_bytes() == b"llama"))
    finally:
        tarfile.TarFile.extractall = real
    ok, why = unpack_archive(_tar(top / "plain.tar.gz", [("x/llama-server", "file", b"y")]), top / "rt" / "plain")
    ctx.check(f"with this Python's own filter, a plain tarball still unpacks, got {ok} {why!r}", ok is True)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
