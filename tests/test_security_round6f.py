"""tests.test_security_round6f -- 3.6.0.46 security fix round, batch F.

SEC-3  a ~/.claude.json that `halo mcp add` creates holds -H header values
       and -e env values: the temp file it is written through is created
       owner-only (0600) from birth, so a new file is 0600; an existing
       file still keeps its own mode
DC-2   the Linux ripgrep auto-install compares GitHub's per-asset `digest`
       with the downloaded archive before it extracts anything; a missing
       or wrong digest, and an `rg` that does not run, end with the
       existing package-manager fallback line and leave no `rg` behind

Siblings: test_security_round5c (supply chain), test_mcp_cli, test_init_cli.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()


def _in_test_home(fn):
    """Run `fn(home)` with claude_json_path() pointed at a fresh folder."""
    with tempfile.TemporaryDirectory() as td:
        saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "CLAUDE_CONFIG_DIR")}
        os.environ["BRIDGE_TEST_HOME"] = td
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
        try:
            return fn(Path(td))
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


# ---------------------------------------------------------------------------
# SEC-3
# ---------------------------------------------------------------------------

@test
def test_sec3_claude_json_temp_file_is_created_owner_only(ctx: Ctx):
    """All systems: the temp file is opened through os.open with mode 0o600
    (the mode a new file is born with), not through a umask-mode write."""
    from halo_harness import mcp_cli as C

    def _run(home):
        real_open = os.open
        seen = []

        def spy(path, flags, mode=0o777, *a, **k):
            seen.append((str(path), mode, flags))
            return real_open(path, flags, mode, *a, **k)

        with mock.patch("os.open", spy):
            C._write_claude_json_raw({"mcpServers": {"s": {"type": "http", "url": "https://example.com/mcp",
                                                           "headers": {"Authorization": "Bearer " + "x" * 20}}}}, 2)
        tmp_opens = [(p, m, f) for p, m, f in seen if ".claude.json.tmp" in p]
        ctx.check(f"the temp file is created by os.open, got {seen}", bool(tmp_opens))
        ctx.check(f"with mode 0o600, got {[oct(m) for _, m, _ in tmp_opens]}",
                  bool(tmp_opens) and all(m == 0o600 for _, m, _ in tmp_opens))
        ctx.check("and with O_CREAT", bool(tmp_opens) and all(f & os.O_CREAT for _, _, f in tmp_opens))
        data = json.loads((home / ".claude.json").read_text(encoding="utf-8"))
        ctx.check("the file holds what was written", data["mcpServers"]["s"]["url"] == "https://example.com/mcp")
        ctx.check("no temp file left behind", not list(home.glob(".claude.json.tmp*")))
    _in_test_home(_run)


@test
def test_sec3_new_claude_json_is_0600_and_existing_keeps_its_mode(ctx: Ctx):
    """POSIX (Linux, macOS): a ~/.claude.json Halo creates under umask 022
    is 0600; a file that already exists keeps its own mode (0644 stays)."""
    if os.name == "nt":
        raise SkipTest("POSIX mode bits; Windows follows the profile folder's ACL (the unit test above runs there)")
    from halo_harness import mcp_cli as C

    def _run(home):
        old = os.umask(0o022)
        try:
            C._store_entry(scope="user", name="s", entry={"type": "http", "url": "https://example.com/mcp",
                                                           "headers": {"Authorization": "Bearer " + "x" * 20}}, cwd=home)
            path = home / ".claude.json"
            mode = stat.S_IMODE(path.stat().st_mode)
            ctx.check(f"a new ~/.claude.json is 0600, got {oct(mode)}", mode == 0o600)
            os.chmod(path, 0o644)
            C._store_entry(scope="user", name="t", entry={"type": "stdio", "command": "t"}, cwd=home)
            mode2 = stat.S_IMODE(path.stat().st_mode)
            ctx.check(f"an existing file keeps its own mode (0644), got {oct(mode2)}", mode2 == 0o644)
            data = json.loads(path.read_text(encoding="utf-8"))
            ctx.check("both servers are in the file", set(data["mcpServers"]) == {"s", "t"})
        finally:
            os.umask(old)
    _in_test_home(_run)


# ---------------------------------------------------------------------------
# DC-2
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


def _release(digest):
    asset = {"name": "ripgrep-16.0.0-x86_64-unknown-linux-musl.tar.gz",
             "browser_download_url": "https://example.invalid/rg.tar.gz"}
    if digest is not None:
        asset["digest"] = digest
    return {"assets": [asset]}


def _install(dest: Path, release: dict, archive: bytes, verify=None):
    from halo_harness.linux_fixes import install_static_ripgrep
    return install_static_ripgrep(dest, system="Linux", machine="x86_64",
                                  fetch_json=lambda url: release, fetch_bytes=lambda url: archive,
                                  verify=verify or (lambda p: p.exists()))


@test
def test_dc2_matching_digest_installs(ctx: Ctx):
    from halo_harness.linux_fixes import ripgrep_fallback_message
    archive = _fake_rg_archive()
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "bin"
        ok, msg = _install(dest, _release("sha256:" + hashlib.sha256(archive).hexdigest()), archive)
        ctx.check(f"a matching sha256 digest installs, got ({ok}, {msg!r})", ok and msg == str(dest / "rg"))
        ctx.check("rg is on disk", (dest / "rg").is_file())
        ctx.check("the fallback line is not the success message", msg != ripgrep_fallback_message())


@test
def test_dc2_wrong_digest_refuses_and_leaves_no_rg(ctx: Ctx):
    from halo_harness.linux_fixes import ripgrep_fallback_message
    archive = _fake_rg_archive()
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "bin"
        ran = []
        ok, msg = _install(dest, _release("sha256:" + "0" * 64), archive, verify=lambda p: ran.append(p) or True)
        ctx.check(f"a wrong digest is refused with the fallback line, got ({ok}, {msg!r})",
                  ok is False and msg == ripgrep_fallback_message())
        ctx.check("no rg was written", not (dest / "rg").exists())
        ctx.check("the downloaded binary was never run", ran == [])


@test
def test_dc2_missing_digest_refuses_and_leaves_no_rg(ctx: Ctx):
    from halo_harness.linux_fixes import ripgrep_fallback_message
    archive = _fake_rg_archive()
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "bin"
        for label, digest in (("no digest key", None), ("an empty digest", "")):
            ok, msg = _install(dest, _release(digest), archive)
            ctx.check(f"{label} is refused with the fallback line, got ({ok}, {msg!r})",
                      ok is False and msg == ripgrep_fallback_message())
            ctx.check(f"{label}: no rg was written", not (dest / "rg").exists())


@test
def test_dc2_rg_that_does_not_run_is_removed(ctx: Ctx):
    from halo_harness.linux_fixes import ripgrep_fallback_message
    archive = _fake_rg_archive()
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "bin"
        ok, msg = _install(dest, _release("sha256:" + hashlib.sha256(archive).hexdigest()), archive,
                           verify=lambda p: False)
        ctx.check(f"a failed `rg --version` ends with the fallback line, got ({ok}, {msg!r})",
                  ok is False and msg == ripgrep_fallback_message())
        ctx.check("the rg that did not run is not left behind", not (dest / "rg").exists())


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
