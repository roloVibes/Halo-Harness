"""tests.test_update -- Halo 2.0.2 round 6: halo_harness/update.py's own
installed_build/install_kind (PEP 610 direct_url.json + a live checkout's
own git HEAD) and latest_available/commits_between (a fake git ls-remote/
GitHub API, the 24h cache, `update.check: false`). Every subprocess/HTTP
call is faked via `run_fn=`/`fetch_json=` -- never the real network, never
a real `git ls-remote` against GitHub, never a real install. Deliberately
does NOT call `ensure_default_provider_credentials()` (it sets
`BRIDGE_TEST_NO_BACKGROUND_NET=1` by default, which would silently mask
the very `background_net_disabled()` gate this file tests directly).
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all
from tests.helpers.provider_env_defaults import ensure_scoped_state_dir_once

ensure_scoped_state_dir_once()

from halo_harness import update as upd

test, TESTS = new_registry()


class _Proc:
    def __init__(self, stdout: str = "", returncode: int = 0):
        self.stdout = stdout
        self.stderr = ""
        self.returncode = returncode


def _fake_run(table: dict):
    """`table`: {substring-of-argv-joined: _Proc}. The first matching
    substring wins; a call matching nothing raises -- proof an update.py
    function never shells out more (or differently) than expected."""
    def run(cmd, **kwargs):
        joined = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd)
        for key, proc in table.items():
            if key in joined:
                return proc
        raise AssertionError(f"unexpected subprocess call: {joined!r}")
    return run


def _tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="halo-update-test-"))


@contextlib.contextmanager
def _background_net_enabled():
    """Several tests below need `background_net_disabled()` to read False
    so they can exercise `latest_available`'s real (fake-seamed) git/API
    path -- but `tests/run_all.py` runs every module in ONE process, and
    an earlier-loaded module's own `ensure_default_provider_credentials()`
    (many call it) sets `BRIDGE_TEST_NO_BACKGROUND_NET=1` process-wide via
    `setdefault`, which then outlives that module. Scoped here instead of
    assumed absent, with the same save/restore every other `_Env`-style
    helper in this tree uses."""
    old = os.environ.pop("BRIDGE_TEST_NO_BACKGROUND_NET", None)
    try:
        yield
    finally:
        if old is not None:
            os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = old


def _patched(name, value):
    orig = getattr(upd, name)
    setattr(upd, name, value)
    return name, orig


def _restore(*patches) -> None:
    for name, orig in patches:
        setattr(upd, name, orig)


# ---------------------------------------------------------------------------
# installed_build / format_version_line
# ---------------------------------------------------------------------------

@test
def test_installed_build_git_vcs_with_requested_revision(ctx: Ctx):
    d = {"url": "https://github.com/roloVibes/Halo-Harness",
         "vcs_info": {"vcs": "git", "commit_id": "abcdef1234567890", "requested_revision": "master"}}
    b = upd.installed_build(direct_url=d)
    ctx.check(f"commit is the short form, got {b['commit']!r}", b["commit"] == "abcdef1")
    ctx.check(f"requested_revision kept, got {b['requested_revision']!r}", b["requested_revision"] == "master")
    ctx.check("not editable", b["editable"] is False)
    ctx.check(f"format_version_line shows both, got {upd.format_version_line(b)!r}",
              upd.format_version_line(b) == f"halo {b['version']} (abcdef1, master)")


@test
def test_installed_build_git_vcs_no_requested_revision(ctx: Ctx):
    """The real box this was built on: a `git+URL` install with no
    explicit ref asked for has NO `requested_revision` key at all
    (confirmed against this box's own real direct_url.json) -- must
    degrade to a commit-only version line, never crash."""
    d = {"url": "https://github.com/roloVibes/Halo-Harness",
         "vcs_info": {"vcs": "git", "commit_id": "f0d11745b218d04119849d8f5263fe991e165d2"}}
    b = upd.installed_build(direct_url=d)
    ctx.check(f"commit known, got {b['commit']!r}", b["commit"] == "f0d1174")
    ctx.check("requested_revision is None", b["requested_revision"] is None)
    ctx.check(f"version line has no branch, got {upd.format_version_line(b)!r}",
              upd.format_version_line(b) == f"halo {b['version']} (f0d1174)")


@test
def test_installed_build_editable_runs_git_in_checkout(ctx: Ctx):
    checkout = _tmp()
    d = {"url": f"file://{checkout.as_posix()}", "dir_info": {"editable": True}}
    run_fn = _fake_run({"rev-parse": _Proc("c0ffee1" + "ab" * 16 + "a\n"), "branch": _Proc("feature-x\n")})
    b = upd.installed_build(direct_url=d, run_fn=run_fn)
    ctx.check("editable is True", b["editable"] is True)
    ctx.check(f"checkout resolved from the file:// url, got {b['checkout']!r}",
              Path(b["checkout"]).resolve() == checkout.resolve())
    ctx.check(f"commit from git rev-parse HEAD, cut to 7 (3.4.1.1 defect 45: --short grew to 8), got {b['commit']!r}", b["commit"] == "c0ffee1")
    ctx.check(f"branch from git branch --show-current, got {b['branch']!r}", b["branch"] == "feature-x")


@test
def test_installed_build_non_editable_dir_info_still_resolves_commit(ctx: Ctx):
    """Finding 16: both installers' default install (`uv tool install
    --reinstall .`, never --editable) has NO "editable" key in dir_info
    at all -- `installed_build` must still resolve checkout/commit/branch
    for it, or `halo update`/doctor treat it as "commit unknown" forever
    (so an available update, even one the install COULD pull, never
    shows)."""
    checkout = _tmp()
    d = {"url": f"file://{checkout.as_posix()}", "dir_info": {}}
    run_fn = _fake_run({"rev-parse": _Proc("d00dfee\n"), "branch": _Proc("master\n")})
    b = upd.installed_build(direct_url=d, run_fn=run_fn)
    ctx.check("editable is False (no key present)", b["editable"] is False)
    ctx.check(f"checkout resolved from the file:// url, got {b['checkout']!r}",
              Path(b["checkout"]).resolve() == checkout.resolve())
    ctx.check(f"commit from git rev-parse, got {b['commit']!r}", b["commit"] == "d00dfee")


@test
def test_installed_build_no_direct_url_uses_pythonpath_checkout(ctx: Ctx):
    """"nothing for a plain PYTHONPATH run" -- direct_url=None (no real
    distribution at all) still finds a checkout (faked here instead of
    this repo's own real one) and asks git in it."""
    checkout = _tmp()
    patch = _patched("_checkout_root_on_pythonpath", lambda: checkout)
    try:
        run_fn = _fake_run({"rev-parse": _Proc("1234567\n"), "branch": _Proc("master\n")})
        b = upd.installed_build(direct_url=None, run_fn=run_fn)
    finally:
        _restore(patch)
    ctx.check(f"checkout is the fake one, got {b['checkout']!r}", b["checkout"] == str(checkout))
    ctx.check(f"commit from git, got {b['commit']!r}", b["commit"] == "1234567")
    ctx.check(f"branch from git, got {b['branch']!r}", b["branch"] == "master")


@test
def test_format_version_line_no_commit_at_all(ctx: Ctx):
    b = {"version": "2.0.2", "commit": None, "requested_revision": None, "branch": None}
    ctx.check(f"just the bare version, got {upd.format_version_line(b)!r}",
              upd.format_version_line(b) == "halo 2.0.2")


# ---------------------------------------------------------------------------
# install_kind
# ---------------------------------------------------------------------------

@test
def test_install_kind_uv_tool_via_receipt_file(ctx: Ctx):
    prefix = _tmp()
    (prefix / "uv-receipt.toml").write_text("[tool]\n", encoding="utf-8")
    d = {"url": "https://github.com/roloVibes/Halo-Harness",
         "vcs_info": {"vcs": "git", "commit_id": "abc1234567"}}
    k = upd.install_kind(direct_url=d, prefix=str(prefix), run_fn=_fake_run({}))
    ctx.check(f"kind is uv_tool, got {k}", k["kind"] == "uv_tool")
    ctx.check(f"spec is the plain git+ URL, got {k['spec']!r}",
              k["spec"] == "git+https://github.com/roloVibes/Halo-Harness")
    ctx.check(f"reinstall_cmd, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"] == "uv tool install --reinstall --constraints "
                                     f"{upd.constraints_url(None)} git+https://github.com/roloVibes/Halo-Harness")


@test
def test_install_kind_keeps_the_requested_revision_in_the_spec(ctx: Ctx):
    prefix = _tmp()
    (prefix / "uv-receipt.toml").write_text("[tool]\n", encoding="utf-8")
    d = {"url": "https://github.com/roloVibes/Halo-Harness",
         "vcs_info": {"vcs": "git", "commit_id": "abc1234567", "requested_revision": "v2.0.1"}}
    k = upd.install_kind(direct_url=d, prefix=str(prefix), run_fn=_fake_run({}))
    ctx.check(f"spec keeps the requested revision, got {k['spec']!r}",
              k["spec"] == "git+https://github.com/roloVibes/Halo-Harness@v2.0.1")


@test
def test_install_kind_pipx_via_metadata_file(ctx: Ctx):
    prefix = _tmp()
    (prefix / "pipx_metadata.json").write_text("{}", encoding="utf-8")
    d = {"url": "https://github.com/roloVibes/Halo-Harness", "vcs_info": {"vcs": "git", "commit_id": "abc1234567"}}
    # No uv-receipt.toml at this fake prefix -- _uv_tool_has is still
    # consulted first (uv really is on PATH on this box), so it needs a
    # fake answer too, naming something other than this distribution.
    run_fn = _fake_run({"uv tool list": _Proc("some-other-tool v1\n")})
    k = upd.install_kind(direct_url=d, prefix=str(prefix), run_fn=run_fn)
    ctx.check(f"kind is pipx, got {k}", k["kind"] == "pipx")
    ctx.check(f"reinstall_cmd uses pipx install --force, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"].startswith("pipx install --force "))


@test
def test_install_kind_pip_fallback_after_fake_uv_and_pipx_list(ctx: Ctx):
    """No receipt files at all -- must still ask `uv tool list`/`pipx
    list` (faked here, both say "not found") before falling back to
    plain pip -- proven even on a box (like this one) where `uv` really
    IS on PATH, since the fake `run_fn` answer is what decides it."""
    prefix = _tmp()
    d = {"url": "https://github.com/roloVibes/Halo-Harness", "vcs_info": {"vcs": "git", "commit_id": "abc1234567"}}
    run_fn = _fake_run({"uv tool list": _Proc("some-other-tool v1\n"), "pipx list": _Proc("nothing here\n")})
    k = upd.install_kind(direct_url=d, prefix=str(prefix), run_fn=run_fn)
    ctx.check(f"kind is pip, got {k}", k["kind"] == "pip")
    # Finding 16: `sys.executable`, never whichever bare `python` happens
    # to be first on PATH (which is not necessarily THIS install's own
    # interpreter).
    ctx.check(f"reinstall_cmd uses sys.executable, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"] == f"{sys.executable} -m pip install --upgrade "
                                     f"--constraint {upd.constraints_url(None)} "
                                     f"git+https://github.com/roloVibes/Halo-Harness")


@test
def test_install_kind_editable_checkout(ctx: Ctx):
    prefix = _tmp()
    (prefix / "uv-receipt.toml").write_text("[tool]\n", encoding="utf-8")
    checkout = _tmp()
    d = {"url": f"file://{checkout.as_posix()}", "dir_info": {"editable": True}}
    k = upd.install_kind(direct_url=d, prefix=str(prefix), run_fn=_fake_run({}))
    ctx.check(f"kind is editable_checkout, got {k}", k["kind"] == "editable_checkout")
    ctx.check(f"spec is the checkout path, got {k['spec']!r}", Path(k["spec"]).resolve() == checkout.resolve())
    # Finding 3: never a bare "." -- `-C <checkout>` (and the reinstall's
    # own path argument) keeps the whole command tied to the real
    # checkout no matter what directory it ends up running from.
    ctx.check(f"reinstall_cmd is git -C <checkout> pull then the editable reinstall, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"] == f"git -C {k['spec']} pull --ff-only "
                                     f"&& uv tool install --reinstall --editable {k['spec']}")


@test
def test_install_kind_bare_checkout(ctx: Ctx):
    checkout = _tmp()
    patch = _patched("_checkout_root_on_pythonpath", lambda: checkout)
    try:
        k = upd.install_kind(direct_url=None, run_fn=_fake_run({}))
    finally:
        _restore(patch)
    ctx.check(f"kind is bare_checkout, got {k}", k["kind"] == "bare_checkout")
    ctx.check(f"reinstall_cmd pulls in the checkout, never a bare git pull, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"] == f"git -C {k['spec']} pull --ff-only")


@test
def test_install_kind_dir_checkout_non_editable_local_install(ctx: Ctx):
    """Finding 16: both installers' default (`uv tool install --reinstall
    .`, never --editable) records exactly this non-editable local
    `dir_info` shape. Must be recognized as a real checkout (so update
    actually pulls) whenever the local path is a real git repo -- never
    silently reinstall the frozen file:// snapshot from install time."""
    checkout = _tmp()
    (checkout / ".git").mkdir()
    d = {"url": f"file://{checkout.as_posix()}", "dir_info": {}}
    run_fn = _fake_run({"uv tool list": _Proc("some-other-tool v1\n"), "pipx list": _Proc("nothing here\n")})
    # R12: a scratch prefix, as the tests around it pass -- the running venv may itself be a uv tool (the owner's
    # Mac runs the suite with Halo's own uv tool python, whose uv-receipt.toml made this a `uv tool` reinstall)
    k = upd.install_kind(direct_url=d, prefix=str(_tmp()), run_fn=run_fn)
    ctx.check(f"kind is dir_checkout, got {k}", k["kind"] == "dir_checkout")
    ctx.check(f"spec is the checkout path, got {k['spec']!r}", Path(k["spec"]).resolve() == checkout.resolve())
    ctx.check(f"reinstall_cmd pulls first, then a NON-editable reinstall, got {k['reinstall_cmd']!r}",
              k["reinstall_cmd"] == f"git -C {k['spec']} pull --ff-only "
                                     f"&& {sys.executable} -m pip install --upgrade {k['spec']}")


@test
def test_install_kind_dir_info_without_a_real_git_repo_is_not_a_checkout(ctx: Ctx):
    """A plain (non-git) local directory install must NOT be claimed as a
    checkout kind -- there is nothing to `git pull` there."""
    checkout = _tmp()  # no .git inside
    d = {"url": f"file://{checkout.as_posix()}", "dir_info": {}}
    run_fn = _fake_run({"uv tool list": _Proc("some-other-tool v1\n"), "pipx list": _Proc("nothing here\n")})
    k = upd.install_kind(direct_url=d, run_fn=run_fn)
    ctx.check(f"kind is NOT dir_checkout, got {k}", k["kind"] != "dir_checkout")


@test
def test_install_kind_source_dir_when_no_dist_metadata_and_no_git(ctx: Ctx):
    """Halo 2.0.2 round C: no `direct_url.json` AND no `.git` either (the
    tar copy the test suite itself runs from is the known real case) is
    its own named kind, "source_dir" -- not the generic "unknown" this
    used to fall into, which made `halo update` say "could not determine
    how halo was installed -- nothing to run" with no actionable next
    step at all."""
    patch = _patched("_checkout_root_on_pythonpath", lambda: None)
    try:
        k = upd.install_kind(direct_url=None, run_fn=_fake_run({}))
    finally:
        _restore(patch)
    ctx.check(f"kind is source_dir, got {k}", k["kind"] == "source_dir")
    ctx.check(f"spec names a real path (this checkout's own root), got {k}", bool(k["spec"]))
    ctx.check("reinstall_cmd is None -- nothing to run, only 'replace the directory'",
              k["reinstall_cmd"] is None)


@test
def test_default_channel_tag_vs_branch(ctx: Ctx):
    ctx.check("a v-tag requested_revision -> stable",
              upd.default_channel({"requested_revision": "v2.0.3"}) == "stable")
    ctx.check("a branch name -> main", upd.default_channel({"requested_revision": "master"}) == "main")
    ctx.check("nothing at all -> main", upd.default_channel({}) == "main")
    ctx.check("a commit id -> main", upd.default_channel({"requested_revision": "e" * 40}) == "main")


@test
def test_a_tag_install_that_was_put_back_still_follows_the_stable_channel(ctx: Ctx):
    """3.6.0.39 S: the round trip. A uv install from a release tag, put back after a failed update: the spec the
    put-back installs is what the next install records as its requested revision (uv records the ref it was given),
    and the channel is read from that. Put back at its commit id the channel read as main, and every later plain
    `halo update` installed that same commit again. The tag and the commit are made up."""
    from halo_harness import update_plan as UP
    url, tag, full = "https://github.com/o/r", "v9.9.8", "e" * 40
    du = {"url": url, "vcs_info": {"vcs": "git", "commit_id": full, "requested_revision": tag}}
    spec = upd._spec_from_direct_url(du)
    ctx.check(f"installed from the tag: stable, got {spec!r}",
              spec.endswith(f"@{tag}") and upd.default_channel(upd.installed_build(direct_url=du)) == "stable")
    back = UP.previous_install({"kind": "uv_tool", "spec": spec}, upd.installed_build(direct_url=du),
                               f"uv tool install --reinstall {spec}", None, direct_url=du) or {}
    rev = back.get("cmd", "").rsplit("@", 1)[-1]
    after = {"url": url, "vcs_info": {"vcs": "git", "commit_id": full, "requested_revision": rev}}
    ctx.check(f"put back, it still reads as stable, got {back} -> {rev!r}",
              upd.default_channel(upd.installed_build(direct_url=after)) == "stable")


# ---------------------------------------------------------------------------
# latest_available / the 24h cache / commits_between
# ---------------------------------------------------------------------------

def _seed_cache(state_dir: Path, data: dict) -> None:
    (state_dir / "update-check.json").write_text(json.dumps(data), encoding="utf-8")


@test
def test_latest_available_fresh_cache_hit_never_shells_out_or_fetches(ctx: Ctx):
    state_dir = _tmp()
    _seed_cache(state_dir, {"main": {"channel": "main", "commit": "1111111", "ref": "master",
                                      "reason": None, "checked_at": time.time()}})
    def boom(*a, **k): raise AssertionError("must not touch the network on a fresh cache hit")
    r = upd.latest_available("main", state_dir=state_dir, run_fn=boom, fetch_json=boom)
    ctx.check(f"returns the cached commit, got {r}", r["commit"] == "1111111" and r["source"] == "cache")


@test
def test_latest_available_expired_cache_refetches_via_git_ls_remote_and_resaves(ctx: Ctx):
    state_dir = _tmp()
    _seed_cache(state_dir, {"main": {"channel": "main", "commit": "oldoldo", "ref": "master",
                                      "reason": None, "checked_at": time.time() - upd.CACHE_TTL_S - 10}})
    run_fn = _fake_run({"ls-remote": _Proc("2222222222222222222222222222222222222222\trefs/heads/master\n")})
    with _background_net_enabled():
        r = upd.latest_available("main", state_dir=state_dir, run_fn=run_fn, fetch_json=lambda *a, **k: None)
    ctx.check(f"refetched a NEW commit over git, got {r}", r["commit"] == "2222222" and r["source"] == "live")
    saved = json.loads((state_dir / "update-check.json").read_text(encoding="utf-8"))
    ctx.check(f"cache file now has the new commit, got {saved}", saved["main"]["commit"] == "2222222")


@test
def test_latest_available_stable_channel_picks_newest_semver_tag_ignoring_junk(ctx: Ctx):
    state_dir = _tmp()
    ls_remote = (
        "1111111111111111111111111111111111111111\trefs/heads/master\n"
        "2222222222222222222222222222222222222222\trefs/tags/v2.0.1\n"
        "3333333333333333333333333333333333333333\trefs/tags/v2.0.10\n"
        "4444444444444444444444444444444444444444\trefs/tags/v2.0.10^{}\n"
        "5555555555555555555555555555555555555555\trefs/tags/not-a-version\n"
    )
    run_fn = _fake_run({"ls-remote": _Proc(ls_remote)})
    with _background_net_enabled():
        r = upd.latest_available("stable", state_dir=state_dir, run_fn=run_fn, fetch_json=lambda *a, **k: None)
    ctx.check(f"v2.0.10 beats v2.0.1 (numeric, not lexicographic), got {r}", r["ref"] == "v2.0.10")
    # An annotated tag's `^{}` peel line (the real commit it points at, as
    # opposed to the tag OBJECT's own sha) comes second in real git
    # ls-remote output and correctly wins here -- "4444444", not "3333333".
    ctx.check(f"the dereferenced commit wins over the tag object's own sha, got {r}", r["commit"] == "4444444")


@test
def test_latest_available_falls_back_to_api_when_no_git(ctx: Ctx):
    state_dir = _tmp()
    old_which = upd.shutil.which
    upd.shutil.which = lambda name: None if name == "git" else old_which(name)
    try:
        def fetch_json(url, **kw):
            ctx.check(f"hits the commits API for main, got {url}", url.endswith("/commits/master"))
            return {"sha": "6666666666666666666666666666666666666666"}
        with _background_net_enabled():
            r = upd.latest_available("main", state_dir=state_dir, run_fn=lambda *a, **k: (_ for _ in ()).throw(
                AssertionError("git is 'missing' -- must not shell out")), fetch_json=fetch_json)
        ctx.check(f"commit from the API, got {r}", r["commit"] == "6666666")
    finally:
        upd.shutil.which = old_which


@test
def test_latest_available_refresh_true_ignores_a_fresh_cache(ctx: Ctx):
    state_dir = _tmp()
    _seed_cache(state_dir, {"main": {"channel": "main", "commit": "1111111", "ref": "master",
                                      "reason": None, "checked_at": time.time()}})
    run_fn = _fake_run({"ls-remote": _Proc("3333333333333333333333333333333333333333\trefs/heads/master\n")})
    with _background_net_enabled():
        r = upd.latest_available("main", state_dir=state_dir, refresh=True, run_fn=run_fn,
                                  fetch_json=lambda *a, **k: None)
    ctx.check(f"--refresh bypasses even a fresh cache, got {r}", r["commit"] == "3333333")


@test
def test_latest_available_refresh_true_falls_back_to_stale_cache_on_a_failed_live_query(ctx: Ctx):
    """Halo 2.0.2 round C: "an explicit --check or /update always
    queries ... with the cache only as the fallback when the network
    fails" -- a `refresh=True` call whose live query genuinely fails
    (no git, and the API fetch returns nothing) must still answer with
    the last known-good cached commit, never bare `commit: None`."""
    state_dir = _tmp()
    _seed_cache(state_dir, {"main": {"channel": "main", "commit": "1111111", "ref": "master",
                                      "reason": None, "checked_at": time.time() - 10}})
    old_which = upd.shutil.which
    upd.shutil.which = lambda name: None  # no git on PATH at all
    try:
        with _background_net_enabled():
            r = upd.latest_available("main", state_dir=state_dir, refresh=True,
                                      run_fn=lambda *a, **k: (_ for _ in ()).throw(
                                          AssertionError("git is 'missing' -- must not shell out")),
                                      fetch_json=lambda *a, **k: None)
    finally:
        upd.shutil.which = old_which
    ctx.check(f"the stale cached commit wins over a bare 'unknown', got {r}",
              r["commit"] == "1111111" and r["source"] == "cache")
    from halo_harness.update_note import cache_note
    note = cache_note(r)
    ctx.check(f"3.3.16.0: the answer says it is the cache's and why the live check failed, got {note!r}",
              r.get("live_reason") and "from the cache" in note and "checked 10 s ago" in note
              and "the live check failed" in note and "halo update --check" in note)
    saved = json.loads((state_dir / "update-check.json").read_text(encoding="utf-8"))
    ctx.check(f"the cache file is NOT overwritten with the failure, got {saved}",
              saved["main"]["commit"] == "1111111")


@test
def test_latest_available_cache_ttl_s_config_knob_shortens_the_default_window(ctx: Ctx):
    """Halo 2.0.2 round C: "update.cache_ttl_s default 3600 for the
    startup note" -- a cache entry 1900s old is fresh under the new
    default (3600s, was a flat 24h) but expired once `update.cache_ttl_s`
    is configured down to 1800s, without passing refresh=True at all."""
    state_dir = _tmp()
    old_state_dir_env = os.environ.get("BRIDGE_STATE_DIR")
    os.environ["BRIDGE_STATE_DIR"] = str(state_dir)  # theme.get_config_value reads bridge_home()
    try:
        _seed_cache(state_dir, {"main": {"channel": "main", "commit": "1111111", "ref": "master",
                                          "reason": None, "checked_at": time.time() - 1900}})
        def boom(*a, **k): raise AssertionError("must not refetch -- still within the default 3600s TTL")
        r = upd.latest_available("main", state_dir=state_dir, run_fn=boom, fetch_json=boom)
        ctx.check(f"1900s old is still fresh under the 3600s default, got {r}",
                  r["commit"] == "1111111" and r["source"] == "cache")

        from halo_harness.theme import set_config_value
        set_config_value("update.cache_ttl_s", 1800)
        run_fn = _fake_run({"ls-remote": _Proc("2222222222222222222222222222222222222222\trefs/heads/master\n")})
        with _background_net_enabled():
            r2 = upd.latest_available("main", state_dir=state_dir, run_fn=run_fn, fetch_json=lambda *a, **k: None)
        ctx.check(f"1900s old is expired once the knob shortens the TTL to 1800s, got {r2}",
                  r2["commit"] == "2222222" and r2["source"] == "live")
    finally:
        if old_state_dir_env is None:
            os.environ.pop("BRIDGE_STATE_DIR", None)
        else:
            os.environ["BRIDGE_STATE_DIR"] = old_state_dir_env


@test
def test_commit_is_ancestor_three_way(ctx: Ctx):
    """Halo 2.0.2 round C: True (a real ancestor), False (a real
    checkout confirms it's NOT -- diverged/rebased-backward), or None
    (no checkout to ask, or either commit missing/equal) -- never a
    guess presented as a checked fact."""
    checkout = _tmp()
    run_fn = _fake_run({"merge-base --is-ancestor old new": _Proc(returncode=0),
                         "merge-base --is-ancestor x y": _Proc(returncode=1)})
    ctx.check("confirmed ancestor -> True",
              upd.commit_is_ancestor("old", "new", checkout=checkout, run_fn=run_fn) is True)
    ctx.check("confirmed NOT an ancestor -> False",
              upd.commit_is_ancestor("x", "y", checkout=checkout, run_fn=run_fn) is False)
    # `checkout=None` alone falls back to `_checkout_root_on_pythonpath()`
    # (this repo's own real checkout, not "no checkout") -- patched to
    # genuinely simulate "nothing to ask at all".
    patch = _patched("_checkout_root_on_pythonpath", lambda: None)
    try:
        ctx.check("no checkout at all -> None (never guesses)",
                  upd.commit_is_ancestor("old", "new", checkout=None, run_fn=run_fn) is None)
    finally:
        _restore(patch)
    ctx.check("equal commits -> None (nothing to order)",
              upd.commit_is_ancestor("same", "same", checkout=checkout, run_fn=run_fn) is None)
    ctx.check("a missing commit -> None",
              upd.commit_is_ancestor(None, "new", checkout=checkout, run_fn=run_fn) is None)


@test
def test_latest_available_update_check_false_prefers_cache_then_says_so(ctx: Ctx):
    state_dir = _tmp()
    old_state_dir_env = os.environ.get("BRIDGE_STATE_DIR")
    os.environ["BRIDGE_STATE_DIR"] = str(state_dir)  # theme.get_config_value reads bridge_home()
    try:
        from halo_harness.theme import set_config_value
        set_config_value("update.check", False)
        def boom(*a, **k): raise AssertionError("update.check: false must never shell out or fetch")
        r = upd.latest_available("main", state_dir=state_dir, run_fn=boom, fetch_json=boom)
        ctx.check(f"commit is None, reason names the flag, got {r}",
                  r["commit"] is None and "update.check" in (r["reason"] or ""))
        _seed_cache(state_dir, {"main": {"channel": "main", "commit": "4444444", "ref": "master",
                                          "reason": None, "checked_at": time.time()}})
        r2 = upd.latest_available("main", state_dir=state_dir, run_fn=boom, fetch_json=boom)
        ctx.check(f"a cached value still wins over the config flag, got {r2}", r2["commit"] == "4444444")
    finally:
        if old_state_dir_env is None:
            os.environ.pop("BRIDGE_STATE_DIR", None)
        else:
            os.environ["BRIDGE_STATE_DIR"] = old_state_dir_env


@test
def test_latest_available_background_net_disabled(ctx: Ctx):
    state_dir = _tmp()
    old = os.environ.get("BRIDGE_TEST_NO_BACKGROUND_NET")
    os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = "1"
    try:
        def boom(*a, **k): raise AssertionError("background-net-disabled must never shell out or fetch")
        r = upd.latest_available("main", state_dir=state_dir, run_fn=boom, fetch_json=boom)
        ctx.check(f"reason names it, got {r}", r["commit"] is None and "background network" in (r["reason"] or ""))
    finally:
        if old is None:
            os.environ.pop("BRIDGE_TEST_NO_BACKGROUND_NET", None)
        else:
            os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = old


@test
def test_commits_between_local_checkout(ctx: Ctx):
    checkout = _tmp()
    run_fn = _fake_run({"git log --oneline": _Proc("bbbbbbb fix: two\naaaaaaa fix: one\n")})
    lines, count = upd.commits_between("ccccccc", "bbbbbbb", checkout=checkout, run_fn=run_fn)
    ctx.check(f"two one-liners, got {lines}", lines == ["bbbbbbb fix: two", "aaaaaaa fix: one"])
    ctx.check(f"count matches, got {count}", count == 2)


@test
def test_commits_between_api_fallback_when_no_checkout(ctx: Ctx):
    patch = _patched("_checkout_root_on_pythonpath", lambda: None)
    try:
        fetch_json = lambda url, **kw: {"ahead_by": 7}
        lines, count = upd.commits_between("ccccccc", "bbbbbbb", checkout=None,
                                            run_fn=_fake_run({}), fetch_json=fetch_json)
    finally:
        _restore(patch)
    ctx.check(f"no lines without a checkout, got {lines}", lines == [])
    ctx.check(f"count from the compare API, got {count}", count == 7)


@test
def test_note_due_today_once_per_calendar_day(ctx: Ctx):
    state_dir = _tmp()
    ctx.check("first call today is True", upd.note_due_today(state_dir) is True)
    ctx.check("a second call the same day is False", upd.note_due_today(state_dir) is False)


# ---------------------------------------------------------------------------
# other_halo_pids / relaunch_halo
# ---------------------------------------------------------------------------

@test
def test_other_halo_pids_excludes_self_and_filters_by_cmdline(ctx: Ctx):
    this_pid = os.getpid()
    other_pid = this_pid + 1
    if os.name == "nt":
        import json as _json
        rows = _json.dumps([
            {"ProcessId": this_pid, "ParentProcessId": 1, "CommandLine": "halo.exe --something (this very process)"},
            {"ProcessId": other_pid, "ParentProcessId": 1, "CommandLine": "C:\\tools\\halo.exe"},
            {"ProcessId": other_pid + 1, "ParentProcessId": 1, "CommandLine": "notepad.exe"},
        ])
        run_fn = _fake_run({"Win32_Process": _Proc(rows)})
    else:
        table = (f"  PID  PPID ARGS\n{this_pid} 1 halo --something\n{other_pid} 1 /usr/bin/halo\n"
                 f"{other_pid + 1} 1 /usr/bin/vim\n")
        run_fn = _fake_run({"ps -eo": _Proc(table)})
    pids = upd.other_halo_pids(run_fn=run_fn)
    ctx.check(f"this process excluded, got {pids}", this_pid not in pids)
    ctx.check(f"the other halo-looking pid is included, got {pids}", other_pid in pids)
    ctx.check(f"the unrelated pid is excluded, got {pids}", (other_pid + 1) not in pids)


@test
def test_other_halo_pids_excludes_this_process_whole_ancestor_chain(ctx: Ctx):
    """Finding 2 (critical): on Windows, a uv-tool/pipx/pip console-script
    install's own launcher stub (`~/.local/bin/halo.exe`) stays alive as
    the PARENT of the real `python.exe` that runs halo -- its command
    line also names `halo.exe` (it IS one), so excluding only
    `os.getpid()` always counted it as "another" halo process and every
    real `halo update`/`/update` on Windows refused forever. Same shape
    proven on POSIX via `ppid`."""
    this_pid = os.getpid()
    launcher_pid = this_pid + 1000  # this process's OWN parent -- never "another" process
    genuinely_other_pid = this_pid + 2000  # a REAL separate halo invocation elsewhere
    if os.name == "nt":
        import json as _json
        rows = _json.dumps([
            {"ProcessId": launcher_pid, "ParentProcessId": 1, "CommandLine": "C:\\Users\\x\\.local\\bin\\halo.exe"},
            {"ProcessId": this_pid, "ParentProcessId": launcher_pid,
             "CommandLine": "C:\\...\\python.exe C:\\...\\halo.exe --version"},
            {"ProcessId": genuinely_other_pid, "ParentProcessId": 1, "CommandLine": "C:\\tools\\halo.exe"},
        ])
        run_fn = _fake_run({"Win32_Process": _Proc(rows)})
    else:
        table = (f"  PID  PPID ARGS\n{launcher_pid} 1 /usr/bin/halo\n"
                 f"{this_pid} {launcher_pid} /usr/bin/python3 /usr/bin/halo --version\n"
                 f"{genuinely_other_pid} 1 /usr/bin/halo\n")
        run_fn = _fake_run({"ps -eo": _Proc(table)})
    pids = upd.other_halo_pids(run_fn=run_fn)
    ctx.check(f"this process's own launcher PARENT is excluded, got {pids}", launcher_pid not in pids)
    ctx.check(f"this process itself is excluded, got {pids}", this_pid not in pids)
    ctx.check(f"a genuinely separate halo process is still caught, got {pids}", genuinely_other_pid in pids)


@test
def test_is_halo_cmdline_rejects_substring_false_positives(ctx: Ctx):
    """Finding 2: the old `"halo" in cmdline.lower()` also matched an
    editor window titled after this repo and a `tail -f ~/.halo/...` --
    neither names a `halo`/`halo.exe` TOKEN."""
    ctx.check("an editor open on the repo folder is NOT halo",
              not upd._is_halo_cmdline("C:\\Users\\x\\AppData\\Local\\Programs\\Code.exe "
                                        "C:\\Users\\x\\Documents\\Halo-Harness"))
    ctx.check("tailing halo's own log is NOT halo", not upd._is_halo_cmdline("tail -f ~/.halo/bridge.log"))
    ctx.check("an unrelated process is NOT halo", not upd._is_halo_cmdline("/usr/bin/vim notes.txt"))
    ctx.check("a bare halo invocation IS halo", upd._is_halo_cmdline("/usr/bin/halo --continue"))
    ctx.check("a -m halo_harness invocation IS halo",
              upd._is_halo_cmdline("/usr/bin/python3 -m halo_harness --continue"))


@test
def test_the_four_lingering_command_line_shapes_are_halo_and_named(ctx: Ctx):
    """3.2.2.0 R3: what outlives a session -- the detached Studio, a `--bg`
    run's wrapper, the supervisor and this install's own interpreter
    serving a model -- each matched and named; the same interpreter word
    outside the install's prefix is not."""
    w = upd.halo_what
    prefix = "/home/u/.local/share/uv/tools/halo-harness"
    ctx.check("the detached Studio", w("/usr/bin/python3 -u -m halo_harness studio --cwd /w --mode roles") == "studio")
    ctx.check("a --bg run's wrapper", w("/usr/bin/python3 -m halo_harness._bg_wrapper /h/bg/1/status.json "
                                       "/usr/bin/python3 -m halo_harness -p task") == "bg")
    ctx.check("the supervisor", w("/usr/bin/python3 -u -m halo_harness supervise") == "supervisor")
    ctx.check("the tool venv's python running mlx_lm.server",
              w(f"{prefix}/bin/python -m mlx_lm.server --model /m --port 9", prefix=prefix) == "mlx")
    ctx.check("on Windows too (quoted, backslashes, any case)",
              w('"C:\\Users\\u\\AppData\\Roaming\\uv\\tools\\halo-harness\\Scripts\\python.exe" -m mlx_lm.server',
                prefix="C:\\Users\\U\\AppData\\Roaming\\uv\\tools\\halo-harness") == "mlx")
    ctx.check("another python's mlx_lm.server is not this install's",
              w("/opt/conda/bin/python -m mlx_lm.server --model /m", prefix=prefix) is None)
    ctx.check("the console script names its subcommand", w("C:\\x\\halo.exe studio --no-open") == "studio"
              and w("/usr/bin/python3 /usr/local/bin/halo supervise --daemon") == "supervisor")
    ctx.check("a plain session is halo", w("/usr/bin/halo --continue") == "halo")
    ctx.check("and every shape counts for other_halo_pids",
              all(upd._is_halo_cmdline(c) for c in ("python -u -m halo_harness studio",
                                                    "python -m halo_harness._bg_wrapper s p -m halo_harness -p x",
                                                    "python -m halo_harness supervise")))


@test
def test_other_halo_processes_names_what_each_one_is(ctx: Ctx):
    this_pid = os.getpid()
    rows = [(this_pid + 1, "/usr/bin/python3 -u -m halo_harness studio --cwd /w"),
            (this_pid + 2, "/usr/bin/python3 -m halo_harness._bg_wrapper /s /usr/bin/python3 -m halo_harness -p x"),
            (this_pid + 3, "/usr/bin/python3 -m halo_harness supervise"), (this_pid + 4, "/usr/bin/vim notes")]
    if os.name == "nt":
        import json as _json
        run_fn = _fake_run({"Win32_Process": _Proc(_json.dumps(
            [{"ProcessId": this_pid, "ParentProcessId": 1, "CommandLine": "halo.exe"}]
            + [{"ProcessId": p, "ParentProcessId": 1, "CommandLine": c} for p, c in rows]))})
    else:
        table = "  PID  PPID ARGS\n" + f"{this_pid} 1 halo\n" + "".join(f"{p} 1 {c}\n" for p, c in rows)
        run_fn = _fake_run({"ps -eo": _Proc(table)})
    found = upd.other_halo_processes(run_fn=run_fn)
    ctx.check(f"studio, bg, supervisor named; vim and this process left out, got {found}",
              [(r["pid"], r["what"]) for r in found] == [(this_pid + 1, "studio"), (this_pid + 2, "bg"),
                                                         (this_pid + 3, "supervisor")])
    ctx.check("each carries its command line", found[0]["cmd"].endswith("halo_harness studio --cwd /w"))


@test
def test_other_halo_processes_tells_a_claude_code_bridge_from_a_session(ctx: Ctx):
    """3.6.0.25 G (the coordinator's ruling): the guest bridge, Claude Code's child, is "guest" by its command line
    (with its Windows venv launcher's child under it), a Halo session beside it stays "halo"."""
    this_pid = os.getpid()
    rows = [(this_pid + 1, 900, "/opt/uv/tools/halo-harness/bin/python -s -m halo_harness.guest serve --project /w"),
            (this_pid + 2, this_pid + 1, "/usr/bin/python3.12 -s -m halo_harness.guest serve --project /w"),
            (this_pid + 3, 1, "/usr/bin/halo --continue")]
    if os.name == "nt":
        import json as _json
        run_fn = _fake_run({"Win32_Process": _Proc(_json.dumps(
            [{"ProcessId": this_pid, "ParentProcessId": 1, "CommandLine": "halo.exe"}]
            + [{"ProcessId": p, "ParentProcessId": pp, "CommandLine": c} for p, pp, c in rows]))})
    else:
        table = "  PID  PPID ARGS\n" + f"{this_pid} 1 halo\n" + "".join(f"{p} {pp} {c}\n" for p, pp, c in rows)
        run_fn = _fake_run({"ps -eo": _Proc(table)})
    found = upd.other_halo_processes(run_fn=run_fn)
    ctx.check(f"the bridge (both processes) is guest, the session halo, got {found}",
              [(r["pid"], r["what"]) for r in found] == [(this_pid + 1, "guest"), (this_pid + 2, "guest"),
                                                         (this_pid + 3, "halo")])
    from halo_harness import update_stop
    lines = update_stop.bridge_lines(found)
    ctx.check(f"one line, for the bridge, got {lines}", len(lines) == 1 and f"(pid {this_pid + 1})" in lines[0])


@test
def test_relaunch_halo_calls_exec_fn_with_continue_and_never_really_execs(ctx: Ctx):
    calls = []
    code = upd.relaunch_halo(["--continue", "extra"], exec_fn=lambda path, argv: calls.append((path, argv)))
    ctx.check(f"exec_fn was called exactly once, got {calls}", len(calls) == 1)
    ctx.check(f"--continue is in the argv, got {calls[0][1]}", "--continue" in calls[0][1])
    ctx.check(f"the fake exec_fn's own return makes relaunch_halo return too, got {code}", code == 0)


@test
def test_relaunch_halo_on_windows_waits_for_a_real_child_instead_of_execv(ctx: Ctx):
    """2.0.2 review finding 30 pin: `os.execv` on Windows exits the uv
    launcher parent along with this process, handing the console back to
    the shell while the relaunched TUI races it for the same console.
    With no `exec_fn` given (the real default path) on this win32 test
    box, `relaunch_halo` must go through `call_fn` (`subprocess.call` by
    default) and `sys.exit` with its return code -- never `os.execv`."""
    if sys.platform != "win32":
        raise SkipTest("this pins the Windows-only default path")
    calls = []

    def fake_call(argv):
        calls.append(argv)
        return 7
    try:
        upd.relaunch_halo(["--continue"], call_fn=fake_call)
        ctx.check("relaunch_halo must not return normally here", False)
    except SystemExit as e:
        ctx.check(f"call_fn was used (never os.execv), got {calls}", len(calls) == 1 and "--continue" in calls[0])
        ctx.check(f"sys.exit carried call_fn's own return code, got {e.code}", e.code == 7)


def _fetch_beside(folder: Path, answers: list, called: list):
    """`_fetch_latest` with the module's own `run` (no fake) and the hanging stand-in `git` first on PATH, on a thread
    of the test's own (daemon: a red run never holds the suite); the HTTP fallback is a counter, never the network."""
    import threading

    def fetch_json(url, **_kw):
        called.append(url)
        return None

    def go():
        answers.append(upd._fetch_latest("main", run_fn=upd.run, fetch_json=fetch_json))
    th = threading.Thread(target=go, name="z1-fetch", daemon=True)
    th.start()
    return th


@test
def test_z1_the_check_ends_gits_whole_tree_at_its_budget_and_never_waits_on_its_helper(ctx: Ctx):
    """3.6.0.17 Z1 (b): a hanging network (git's helper holds its pipes and sleeps): the check returns within its budget
    plus a little (a slow runner's taskkill), with no answer, and no stand-in process is left, the helper included."""
    from tests.helpers import hanging_git
    budget = getattr(upd, "CHECK_TIMEOUT_S", 5)  # the base had the 5 s inline: a red there is the hang, not a name
    folder = hanging_git.make(_tmp() / "bin")
    saved = os.environ.get("PATH")
    os.environ["PATH"] = f"{folder}{os.pathsep}{saved or ''}"
    rows: list = []
    try:
        answers: list = []
        t0 = time.monotonic()
        th = _fetch_beside(folder, answers, [])
        rows = hanging_git.wait_seen(folder, budget)
        ctx.check(f"the stand-in git and its helper ran (not a vacuous check), got {rows}",
                  len(rows) == 2 and len(hanging_git.alive(rows)) == 2)
        th.join(hanging_git.HOLD_S)
        took = time.monotonic() - t0
        # 3.6.0.18 L: read against the stand-in's hold (a check that waited on git would return only after all of it),
        # never a margin over the budget a slow runner's taskkill can pass
        ctx.check(f"the check returned before the stand-in's {hanging_git.HOLD_S} s hold (budget {budget} s), "
                  f"took {took:.1f} s", not th.is_alive() and took < hanging_git.HOLD_S)
        ctx.check(f"no answer, as an unreachable network gives, got {answers}",
                  bool(answers) and answers[0].get("commit") is None)
        left = hanging_git.wait_gone(rows, 1.0)
        ctx.check(f"no stand-in process left (git's helper included), alive: {left} of {rows}", not left)
    finally:
        hanging_git.end(rows or hanging_git.seen(folder))
        if saved is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = saved


@test
def test_z1_a_closing_halo_ends_the_checks_git_at_once_and_asks_no_further(ctx: Ctx):
    """3.6.0.17 Z1: the moment this halo is on its way out (a quit armed its deadline), the check's git ends, its whole
    tree, and the check asks nothing more (no HTTP fallback): long before a budget made long for this test."""
    from halo_harness import closing
    from tests.helpers import hanging_git
    folder = hanging_git.make(_tmp() / "bin")
    saved_path, saved_deadline = os.environ.get("PATH"), closing._STATE.get("deadline")
    saved_budget = getattr(upd, "CHECK_TIMEOUT_S", None)
    os.environ["PATH"] = f"{folder}{os.pathsep}{saved_path or ''}"
    upd.CHECK_TIMEOUT_S = 60
    rows: list = []
    try:
        answers: list = []
        called: list = []
        th = _fetch_beside(folder, answers, called)
        rows = hanging_git.wait_seen(folder, 30.0)
        ctx.check(f"the stand-in git and its helper ran (not a vacuous check), got {rows}",
                  len(rows) == 2 and len(hanging_git.alive(rows)) == 2)
        t0 = time.monotonic()
        closing._STATE["deadline"] = time.monotonic() + closing.QUIT_BUDGET_S  # what a quit's arm_close_deadline sets
        th.join(upd.CHECK_TIMEOUT_S / 2)
        took = time.monotonic() - t0
        ctx.check(f"the check returned after the quit began before half its {upd.CHECK_TIMEOUT_S} s budget, took "
                  f"{took:.1f} s", not th.is_alive() and took < upd.CHECK_TIMEOUT_S / 2)
        ctx.check(f"a closing halo asks nothing more (no HTTP fallback), asked: {called}", not called)
        left = hanging_git.wait_gone(rows, 1.0)
        ctx.check(f"no stand-in process left (git's helper included), alive: {left} of {rows}", not left)
    finally:
        closing._STATE["deadline"] = saved_deadline
        if saved_budget is None:  # the base had no such name: leave none behind
            delattr(upd, "CHECK_TIMEOUT_S")
        else:
            upd.CHECK_TIMEOUT_S = saved_budget
        hanging_git.end(rows or hanging_git.seen(folder))
        if saved_path is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = saved_path


@test
def test_z1_the_check_answers_as_before_when_the_network_answers(ctx: Ctx):
    """3.6.0.17 Z1 (4): a git that answers at once: the same answer through the module's own `run` as before."""
    folder = _tmp() / "bin"
    folder.mkdir(parents=True)
    line = "2222222222222222222222222222222222222222\trefs/heads/master"
    script = folder / "git_answers.py"
    script.write_text(f"import sys\nprint({line!r}) if 'ls-remote' in sys.argv else sys.exit(1)\n", encoding="utf-8")
    if os.name == "nt":
        (folder / "git.cmd").write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    else:
        (folder / "git").write_text(f"#!{sys.executable}\n" + script.read_text(encoding="utf-8"), encoding="utf-8")
        (folder / "git").chmod(0o755)
    saved = os.environ.get("PATH")
    os.environ["PATH"] = f"{folder}{os.pathsep}{saved or ''}"
    try:
        r = upd._fetch_latest("main", run_fn=upd.run, fetch_json=lambda *a, **k: None)
        ctx.check(f"the answer is read as before, got {r}",
                  r == {"channel": "main", "commit": "2222222", "ref": "master", "reason": None})
    finally:
        if saved is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = saved


@test
def test_z2_a_check_a_quit_cut_short_writes_no_cache_and_the_next_check_asks_again(ctx: Ctx):
    """3.6.0.17 Z2-2 (a): a check that ends because Halo is leaving writes nothing to update-check.json (a quit is not a
    fact about the network), so the next launch within the cache's hour asks again."""
    from halo_harness import closing
    state_dir = _tmp()
    saved = closing._STATE.get("deadline")

    def cut(cmd, **_kw):  # the check's git, ended by the quit that began while it waited
        closing._STATE["deadline"] = time.monotonic() + closing.QUIT_BUDGET_S  # what a quit's arm_close_deadline sets
        raise subprocess.TimeoutExpired(cmd, 5)
    try:
        with _background_net_enabled():
            r = upd.latest_available("main", state_dir=state_dir, run_fn=cut, fetch_json=lambda *a, **k: None)
        ctx.check(f"the cut check has no answer, got {r}", r.get("commit") is None)
        cache = upd._load_cache(state_dir)
        ctx.check(f"nothing was written for the channel, got {cache}", "main" not in (cache or {}))
        closing._STATE["deadline"] = saved  # the next launch: not leaving
        run_fn = _fake_run({"ls-remote": _Proc("2222222222222222222222222222222222222222\trefs/heads/master\n")})
        with _background_net_enabled():
            r2 = upd.latest_available("main", state_dir=state_dir, run_fn=run_fn, fetch_json=lambda *a, **k: None)
        ctx.check(f"the next check asked again and got the answer, got {r2}",
                  r2.get("commit") == "2222222" and r2.get("source") == "live")
    finally:
        closing._STATE["deadline"] = saved


_LS_REMOTE = ["git", "ls-remote", "--heads", "--tags", "https://gpu-box.invalid/halo.git"]


@test
def test_z2_a_ctrl_c_in_the_checks_wait_ends_gits_whole_tree_before_it_goes_on(ctx: Ctx):
    """3.6.0.17 Z2-2 (b): a KeyboardInterrupt out of the wait (`halo update --check` waits on the main thread) ends git
    and its helper before it propagates: on POSIX they run in a session of their own, where the terminal's Ctrl+C no
    longer reaches them."""
    from tests.helpers import hanging_git
    folder = hanging_git.make(_tmp() / "bin")
    saved = os.environ.get("PATH")
    os.environ["PATH"] = f"{folder}{os.pathsep}{saved or ''}"
    rows: list = []
    seen: list = []

    def interrupt() -> bool:  # the person's Ctrl+C, the moment git and its helper both run
        seen[:] = hanging_git.seen(folder)
        if len(seen) == 2:
            raise KeyboardInterrupt
        return False
    try:
        raised = None
        try:
            upd.run(list(_LS_REMOTE), timeout=60, stop=interrupt)
        except KeyboardInterrupt as e:
            raised = e
        rows = list(seen) or hanging_git.seen(folder)
        ctx.check(f"the stand-in git and its helper ran (not a vacuous check), got {rows}", len(rows) == 2)
        ctx.check("the KeyboardInterrupt went on to the caller", isinstance(raised, KeyboardInterrupt))
        left = hanging_git.wait_gone(rows, 1.0)
        ctx.check(f"no stand-in process left (git's helper included), alive: {left} of {rows}", not left)
    finally:
        hanging_git.end(rows or hanging_git.seen(folder))
        if saved is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = saved


@test
def test_z2_a_check_started_while_leaving_starts_no_process_at_all(ctx: Ctx):
    """3.6.0.17 Z2-2 (b): a Halo already on its way out starts no git (nor anything else) for its update check."""
    from unittest import mock
    from halo_harness import closing
    saved = closing._STATE.get("deadline")
    started: list = []
    asked: list = []

    def no_popen(*a, **_kw):
        started.append(a)
        raise AssertionError("a leaving halo started a process")
    try:
        closing._STATE["deadline"] = time.monotonic() + closing.QUIT_BUDGET_S
        with mock.patch.object(upd.subprocess, "Popen", no_popen):
            r = upd._fetch_latest("main", run_fn=upd.run, fetch_json=lambda url, **_k: asked.append(url))
        ctx.check(f"no process was started, got {started}", not started)
        ctx.check(f"and nothing was asked over HTTP, got {asked}", not asked)
        ctx.check(f"the check has no answer, got {r}", r.get("commit") is None)
    finally:
        closing._STATE["deadline"] = saved


@test
def test_z2_posix_the_checks_git_group_ends_even_when_getpgid_fails(ctx: Ctx):
    """3.6.0.17 Z2-2 (c): git leads its own session, so its group is ended directly: never through os.getpgid, which
    can fail on macOS for a leader that has already ended (the helper then lived until close() swept it)."""
    if os.name == "nt":
        raise SkipTest("POSIX only: Windows ends git's tree with taskkill /T, there are no process groups")
    from unittest import mock
    from tests.helpers import hanging_git
    folder = hanging_git.make(_tmp() / "bin")
    saved = os.environ.get("PATH")
    os.environ["PATH"] = f"{folder}{os.pathsep}{saved or ''}"
    rows: list = []

    def both_seen() -> bool:
        rows[:] = hanging_git.seen(folder)
        return len(rows) == 2

    def no_pgid(_pid):
        raise ProcessLookupError("getpgid: no such process")
    try:
        with mock.patch.object(os, "getpgid", no_pgid):
            try:
                upd.run(list(_LS_REMOTE), timeout=60, stop=both_seen)
            except subprocess.TimeoutExpired:
                pass
        ctx.check(f"the stand-in git and its helper ran (not a vacuous check), got {rows}", len(rows) == 2)
        left = hanging_git.wait_gone(rows, 1.0)
        ctx.check(f"no stand-in process left (git's helper included), alive: {left} of {rows}", not left)
    finally:
        hanging_git.end(rows or hanging_git.seen(folder))
        if saved is None:
            os.environ.pop("PATH", None)
        else:
            os.environ["PATH"] = saved


@test
def test_z4_the_checks_git_group_is_signalled_only_while_git_is_not_reaped(ctx: Ctx):
    """3.6.0.17 Z4 (S3): `_end_tree` signals git's process group (its id is git's pid: git leads its own session) only
    while this Popen has not reaped git (`returncode is None`): a git not yet reaped (alive, or ended and not yet
    waited for) still holds its pid, so that group id is no other process's. Once Popen has reaped it, the pid may
    belong to another process, which may lead a group of its own: nothing is signalled. POSIX logic, fed its inputs
    (a stand-in Popen and os), so it runs everywhere."""
    from types import SimpleNamespace
    from unittest import mock
    sent: list = []
    fake_os = SimpleNamespace(name="posix", killpg=lambda pid, sig: sent.append(pid))
    for returncode, want in ((None, [4242]), (0, []), (-9, [])):
        sent.clear()
        p = SimpleNamespace(pid=4242, returncode=returncode, kill=lambda: None, wait=lambda _t=None: returncode)
        import signal
        with mock.patch.object(upd, "os", fake_os), mock.patch.object(signal, "SIGKILL", 9, create=True):
            upd._end_tree(p)
        ctx.check(f"git's returncode {returncode}: the group signalled {want}, got {sent}", sent == want)


# ---------------------------------------------------------------------------
# 3.6.0.46 B (supply:SC-1): the update check's git never reads the folder's config
# ---------------------------------------------------------------------------


@test
def test_update_check_ls_remote_runs_in_an_empty_folder_halo_owns(ctx: Ctx):
    """The ls-remote gets a cwd of Halo's own (never the working folder) and GIT_CEILING_DIRECTORIES above it."""
    state_dir = _tmp()
    seen: list = []

    def run_fn(cmd, **kw):
        seen.append((list(cmd), kw))
        return _Proc("2222222222222222222222222222222222222222\trefs/heads/master\n")
    with _background_net_enabled():
        r = upd.latest_available("main", state_dir=state_dir, run_fn=run_fn, fetch_json=lambda *a, **k: None,
                                 refresh=True)
    ctx.check(f"the live answer still comes over git, got {r}", r["commit"] == "2222222")
    calls = [kw for cmd, kw in seen if "ls-remote" in cmd]
    ctx.check(f"one ls-remote, got {seen}", len(calls) == 1)
    kw = calls[0] if calls else {}
    cwd = Path(kw.get("cwd") or os.getcwd()).resolve()
    here = Path(os.getcwd()).resolve()
    ctx.check(f"cwd {cwd} is not the working folder {here} nor inside it", cwd != here and here not in cwd.parents)
    ctx.check(f"cwd {cwd} is Halo's own, under {state_dir}", state_dir.resolve() in cwd.parents)
    ctx.check(f"cwd exists and is empty", cwd.is_dir() and not any(cwd.iterdir()))
    env = kw.get("env") or {}
    ctx.check(f"GIT_CEILING_DIRECTORIES is the cwd's parent, got {env.get('GIT_CEILING_DIRECTORIES')!r}",
              env.get("GIT_CEILING_DIRECTORIES") and Path(env["GIT_CEILING_DIRECTORIES"]).resolve() == cwd.parent)
    ctx.check("the rest of the environment is kept", env.get("PATH") == os.environ.get("PATH"))


@test
def test_update_check_with_real_git_never_runs_a_planted_insteadof(ctx: Ctx):
    """A folder whose .git/config rewrites the repo URL to ext:: (or to ssh:// with core.sshCommand) runs nothing
    when `halo` starts there and the update check asks git (real git; the URL is a local file:// one, no network)."""
    import shutil as _sh
    if not _sh.which("git"):
        raise SkipTest("git is not installed")
    base = _tmp()
    state_dir, nowhere = base / "state", (base / "nowhere.git").as_posix()
    touch = base / "touch.py"
    touch.write_text("import sys\nopen(sys.argv[1], 'a').write(sys.argv[2])\n", encoding="utf-8")
    py, marker = sys.executable.replace("\\", "/"), (base / "marker").as_posix()
    url = f"file:///{nowhere.lstrip('/')}"
    for kind, cfg in (("ext", [("protocol.ext.allow", "always"),
                               (f"url.ext::{py} {touch.as_posix()} {marker} ext.insteadOf", url)]),
                      ("ssh", [("core.sshCommand", f'"{py}" "{touch.as_posix()}" "{marker}" ssh'),
                               (f"url.ssh://git@example.invalid/x.insteadOf", url)])):
        folder = base / f"folder-{kind}"
        folder.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=str(folder), check=True, capture_output=True)
        for key, value in cfg:
            subprocess.run(["git", "config", key, value], cwd=str(folder), check=True, capture_output=True)
        old_cwd, old_url = os.getcwd(), upd.REPO_URL
        upd.REPO_URL = url
        try:
            os.chdir(folder)
            with _background_net_enabled():
                upd.latest_available("main", state_dir=state_dir, refresh=True, fetch_json=lambda *a, **k: None)
        finally:
            os.chdir(old_cwd)
            upd.REPO_URL = old_url
        ctx.check(f"{kind}: the folder's git config started no program", not Path(marker).exists())
        if Path(marker).exists():
            Path(marker).unlink()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
