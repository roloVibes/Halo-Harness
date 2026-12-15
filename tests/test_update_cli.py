"""tests.test_update_cli -- Halo 2.0.2 round 6: `halo update` (cmd_update,
apply_update). Every piece of halo_harness.update that would shell out,
fetch, list processes, or exec is monkeypatched to a canned fake -- this
file never runs a real install, never lists real processes for a real
refusal, and never execs anything.
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from tests.helpers.provider_env_defaults import ensure_scoped_state_dir_once

ensure_scoped_state_dir_once()

from halo_harness import update as upd
from halo_harness import update_cli
from halo_harness import update_stop

test, TESTS = new_registry()


class _Proc:
    def __init__(self, stdout: str = "", returncode: int = 0):
        self.stdout = stdout
        self.stderr = ""
        self.returncode = returncode


def _patch_all(*, installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=None,
                run_returncode=0, after_version="halo 2.0.3 (bbbbbbb, master)", ordering=None):
    """One shared fake rig for the whole report-building + apply chain --
    every test below tweaks just the bits it cares about via the kwargs.
    `ordering` (round C): `commit_is_ancestor`'s own three-way answer --
    None (the default, "no checkout to ask") keeps every existing test's
    "available" wording exactly as before this knob existed; a test that
    wants the new "differs from" wording passes `ordering=False`."""
    orig = {name: getattr(upd, name) for name in
            ("installed_build", "latest_available", "install_kind", "commits_between",
             "commit_is_ancestor", "other_halo_pids", "other_halo_processes", "run", "halo_ancestors", "halo_openers")}
    orig["update_stop._stop"] = update_stop._stop
    # 3.6.0.0 R13: the install runs in the standalone updater; here it runs in this process over the fakes below
    from tests.helpers.update_inline import inline
    orig["update_cli.launch"] = update_cli.launch
    update_cli.launch = inline
    upd.installed_build = lambda **kw: {"version": "2.0.2", "commit": installed_commit,
                                         "requested_revision": None, "checkout": None,
                                         "branch": "master", "editable": False}
    upd.latest_available = lambda *a, **kw: {"channel": "main", "commit": available_commit,
                                              "ref": "master", "reason": None, "source": "cache"}
    upd.install_kind = lambda **kw: {"kind": "uv_tool", "spec": "git+https://github.com/roloVibes/Halo-Harness",
                                      "reinstall_cmd": "uv tool install --reinstall "
                                                        "git+https://github.com/roloVibes/Halo-Harness"}
    upd.commits_between = lambda *a, **kw: (["bbbbbbb fix: a thing"], 1)
    upd.commit_is_ancestor = lambda *a, **kw: ordering
    upd.other_halo_pids = lambda **kw: list(other_pids or [])
    upd.halo_ancestors = lambda **kw: []  # 3.6.0.0 R13: the Windows updater waits for these; never a real process list
    upd.halo_openers = lambda **kw: []
    # 3.2.2.0 R3: the scan's details and the stop itself are fakes too -- a
    # test never lists or ends a real process.
    upd.other_halo_processes = lambda **kw: [{"pid": p, "ppid": 1, "what": "halo", "cmd": "halo --continue"}
                                             for p in (other_pids or [])]
    stopped = orig.setdefault("stopped", [])
    update_stop._stop = lambda entry, **kw: stopped.append(entry) or {"what": entry["what"], "pid": entry["pid"],
                                                                      "ok": True, "cmd": []}

    def _fake_run(cmd, **kwargs):
        if isinstance(cmd, list) and cmd[:1] == ["halo"]:
            return _Proc(stdout=after_version + "\n")
        return _Proc(returncode=run_returncode)
    upd.run = _fake_run
    return orig


def _restore_all(orig: dict) -> None:
    update_stop._stop = orig.pop("update_stop._stop")
    update_cli.launch = orig.pop("update_cli.launch", None)
    orig.pop("stopped", None)
    for name, value in orig.items():
        setattr(upd, name, value)


def _capture(fn, *args) -> "tuple[int, str, str]":
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(*args)
    return code, out.getvalue(), err.getvalue()


@test
def test_cmd_update_check_exit_0_when_up_to_date(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"exit 0, got {code}", code == 0)
        ctx.check(f"reports installed and available, got {out!r}", "installed:" in out and "available" in out)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_check_exit_10_when_update_available(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"exit 10, got {code}", code == 10)
        ctx.check(f"lists the commit(s) between, got {out!r}", "bbbbbbb fix: a thing" in out)
        ctx.check(f"names the exact reinstall command, got {out!r}",
                  "uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness" in out)
        ctx.check(f"says 'available' (ordering unknown/no checkout keeps the old wording), got {out!r}",
                  "available (main): bbbbbbb" in out)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_check_says_when_its_answer_is_the_cache(ctx: Ctx):
    """3.3.16.0 (rolo, 2026-11-10: a box behind a dead router read "3.3.14.0 is the latest" and `halo update` said
    up to date while v3.3.15.0 existed): an answer `latest_available` took from the cache prints the note -- from
    the cache, its age, the live failure -- on the available line and on "already up to date"."""
    import time
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")
    upd.latest_available = lambda *a, **kw: {"channel": "main", "commit": "aaaaaaa", "ref": "master", "reason": None,
                                             "source": "cache", "checked_at": time.time() - 6 * 3600,
                                             "live_reason": "network unavailable"}
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check: the available line carries the cache note, got {code} {out!r}",
                  code == 0 and "available (main): aaaaaaa, master (from the cache, checked 6 h ago; the live check failed: "
                  "network unavailable -- run `halo update --check` again when you are online)" in out)
        code, out, _err = _capture(update_cli.cmd_update, [])
        ctx.check(f"apply: 'already up to date' carries it too, got {code} {out!r}",
                  code == 0 and "already up to date" in out and "(from the cache, checked 6 h ago" in out)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_check_exit_1_when_unknown(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    upd.latest_available = lambda *a, **kw: {"channel": "main", "commit": None, "ref": None,
                                              "reason": "network unavailable", "source": "disabled"}
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"exit 1, got {code}", code == 1)
        ctx.check(f"names the reason, got {out!r}", "network unavailable" in out)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_check_never_applies_anything(ctx: Ctx):
    """--check must never call the reinstall command (upd.run) at all --
    proven by a run_fn that explodes on anything but `halo --version`."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    def boom(cmd, **kw):
        raise AssertionError(f"--check must never run anything, got {cmd!r}")
    upd.run = boom
    try:
        code, _out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"still reports exit 10, got {code}", code == 10)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_without_check_always_queries_live_not_just_with_refresh(ctx: Ctx):
    """Halo 2.0.2 round C: "an explicit --check or /update always
    queries ... with the cache only as the fallback" -- a bare `halo
    update` (no --check, no --refresh) must reach `latest_available`
    with `refresh=True` regardless; the old code only did that when
    `--refresh` was ALSO passed, so a within-TTL cache answer could sit
    stale under an explicit check."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")
    seen = {}
    real_latest_available = upd.latest_available

    def spy(*a, **kw):
        seen["refresh"] = kw.get("refresh")
        return real_latest_available(*a, **kw)
    upd.latest_available = spy
    try:
        _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check passes refresh=True, got {seen}", seen.get("refresh") is True)
        _capture(update_cli.cmd_update, [])
        ctx.check(f"a bare 'halo update' ALSO passes refresh=True (no --refresh given), got {seen}",
                  seen.get("refresh") is True)
    finally:
        _restore_all(orig)


@test
def test_cmd_update_reports_differs_from_when_a_checkout_confirms_not_an_ancestor(ctx: Ctx):
    """Halo 2.0.2 round C: "'differs from <channel>' when the ordering
    is unknown and git merge-base --is-ancestor when a checkout exists"
    -- a real local checkout that confirms the installed commit is NOT
    an ancestor of the available one (diverged, or pinned to a different
    ref) must say "differs from", never the "available" wording that
    implies a clean, ordinary upgrade path."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", ordering=False)
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"exit code is unchanged (still 10 -- commits differ either way), got {code}", code == 10)
        ctx.check(f"says 'differs from', not 'available', got {out!r}", "differs from (main): bbbbbbb" in out)
        ctx.check("the word 'available' never appears as the label itself",
                  "available (main):" not in out)
    finally:
        _restore_all(orig)


@test
def test_apply_update_source_dir_names_the_real_fix_instead_of_could_not_determine(ctx: Ctx):
    """Halo 2.0.2 round 6/C: a plain source directory (no .git, no dist
    metadata -- the tar copy the test suite itself runs from is the
    known real case) used to fall into the generic "could not determine
    how halo was installed -- nothing to run"; now says plainly that
    replacing the directory is the fix, naming its real path."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    upd.install_kind = lambda **kw: {"kind": "source_dir", "spec": "/opt/halo-source-copy", "reinstall_cmd": None}
    try:
        code, _out, err = _capture(update_cli.apply_update)
        ctx.check(f"exit 1 (nothing to run), got {code}", code == 1)
        ctx.check(f"names the real path and 'replace the directory', got {err!r}",
                  "/opt/halo-source-copy" in err and "replace the directory" in err)
        ctx.check("never the old generic 'could not determine' wording", "could not determine" not in err)
    finally:
        _restore_all(orig)


@test
def test_apply_update_stops_another_halo_process_and_says_so(ctx: Ctx):
    """3.2.2.0 R3: the default stops what still runs (the scan's halo here,
    a fake stop) before the install, one line each."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    stopped = orig["stopped"]
    try:
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"installs, exit 0, got {code}", code == 0 and "uv tool install --reinstall" in out)
        ctx.check(f"pid 4242 went to the stop, got {stopped}", [e["pid"] for e in stopped] == [4242])
        ctx.check(f"and a line says so, got {out!r}", "halo update: stopped: halo (pid 4242)" in out)
    finally:
        _restore_all(orig)


@test
def test_apply_update_keep_running_refuses_and_names_each_process(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    stopped = orig["stopped"]
    try:
        code, out, err = _capture(lambda: update_cli.apply_update(keep_running=True))
        ctx.check(f"refuses, exit 1, got {code}", code == 1)
        ctx.check(f"names the pid, what it is and how to stop it, got {err!r}",
                  "halo (pid 4242): halo --continue" in err and "stop it with: /quit in that session" in err)
        ctx.check(f"stops nothing and installs nothing, got {stopped} {out!r}",
                  not stopped and "uv tool install" not in out)
    finally:
        _restore_all(orig)


_BRIDGE = "python -s -m halo_harness.guest serve --project /w"
_SAID = ("a Claude Code session is shown in Studio through Halo's bridge (pid 5001); the update {} the bridge; the "
         "Claude Code session itself keeps running; its view in Studio comes back when that session reconnects its "
         "tool servers or at its next start")


def _with_bridge():
    """A Halo session (4242) and a guest bridge: Claude Code's child 5001 and, as Windows' venv launcher makes it,
    the real interpreter 5002 under it with the same words."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242, 5001, 5002])
    rows = [(4242, 1, "halo --continue"), (5001, 900, _BRIDGE), (5002, 5001, _BRIDGE)]
    upd.other_halo_processes = lambda **kw: [{"pid": p, "ppid": pp, "what": upd.halo_what(c), "cmd": c}
                                             for p, pp, c in rows]
    return orig


@test
def test_apply_update_says_the_line_once_then_ends_the_claude_code_bridge(ctx: Ctx):
    """3.6.0.25 G (the coordinator's ruling): `halo update` ends a running guest bridge as it ends Halo's other
    processes, and before it ends one it says so, one line per bridge."""
    orig = _with_bridge()
    stopped = orig["stopped"]
    try:
        code, out, _err = _capture(update_cli.apply_update)
        said = "halo update: " + _SAID.format("ends")
        ctx.check(f"installs, exit 0, got {code}", code == 0 and "uv tool install --reinstall" in out)
        ctx.check(f"the line once, got {out!r}", out.count(said) == 1 and out.count("Halo's bridge") == 1)
        ctx.check(f"the bridge is in the set that is ended, the session too, got {stopped}",
                  [e["pid"] for e in stopped] == [4242, 5001, 5002])
        ctx.check(f"said before the bridge's stop line, got {out!r}",
                  out.index(said) < out.index("Claude Code bridge (pid 5001)") and
                  out.index("halo (pid 4242)") < out.index(said))
    finally:
        _restore_all(orig)


@test
def test_check_and_keep_running_say_what_would_happen_and_end_nothing(ctx: Ctx):
    orig = _with_bridge()
    stopped = orig["stopped"]
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check: exit 10, the line as what would happen, once, got {code} {out!r}",
                  code == 10 and out.count("halo update: " + _SAID.format("would end")) == 1)
        code, out, err = _capture(lambda: update_cli.apply_update(keep_running=True))
        ctx.check(f"--keep-running: refuses, says the line once as what would happen, got {code} {err!r}",
                  code == 1 and err.count(_SAID.format("would end")) == 1)
        ctx.check(f"and nothing is ended or installed, got {stopped} {out!r}",
                  not stopped and "uv tool install" not in out)
    finally:
        _restore_all(orig)


@test
def test_no_bridge_no_line(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    try:
        outs = [_capture(update_cli.cmd_update, ["--check"])[1], _capture(update_cli.apply_update)[1],
                "".join(_capture(lambda: update_cli.apply_update(keep_running=True))[1:])]
        ctx.check(f"no bridge line anywhere, got {outs}", not any("bridge" in o for o in outs))
    finally:
        _restore_all(orig)


@test
def test_apply_update_force_stops_nothing_and_installs(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    stopped = orig["stopped"]
    try:
        code, out, _err = _capture(lambda: update_cli.apply_update(force=True))
        ctx.check(f"--force proceeds anyway, got {code}", code == 0)
        ctx.check(f"runs the reinstall command live, got {out!r}",
                  "uv tool install --reinstall" in out)
        ctx.check(f"and stops nothing, got {stopped}", stopped == [] and "stopped:" not in out)
    finally:
        _restore_all(orig)


def _sleeping_child():
    import subprocess
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@test
def test_halo_update_stops_a_lingering_registered_process_for_real(ctx: Ctx):
    """A children.json entry (scoped home) pointing at a sleeping child of
    this test: the default `halo update` really ends it and says so; the
    scan stays a fake (it never lists this host's processes)."""
    from halo_harness import children
    from halo_harness import children_stop
    child = _sleeping_child()
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[])
    update_stop._stop = children_stop.stop_entry  # the real stop, for this child only
    try:
        children.register(child.pid, "bg", [sys.executable, "-m", "halo_harness", "-p", "x"], bg_id="ab12cd34")
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"installs, exit 0, got {code}", code == 0)
        ctx.check(f"says what it stopped, got {out!r}", f"halo update: stopped: background run (pid {child.pid})" in out)
        try:
            child.wait(timeout=10)
        except Exception:
            pass
        ctx.check("the lingering process ended", child.poll() is not None)
        ctx.check("and left children.json", all(e["pid"] != child.pid for e in children.load()))
    finally:
        children.unregister(child.pid)
        if child.poll() is None:
            child.kill()
        child.wait(timeout=10)
        _restore_all(orig)


@test
def test_keep_running_names_the_registered_process_and_its_stop_command(ctx: Ctx):
    from halo_harness import children
    child = _sleeping_child()
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[])
    try:
        children.register(child.pid, "bg", [sys.executable, "-m", "halo_harness", "-p", "x"], bg_id="ab12cd34")
        code, out, err = _capture(update_cli.cmd_update, ["--keep-running"])
        ctx.check(f"refuses, exit 1, got {code}", code == 1)
        ctx.check(f"names it and the command that stops it, got {err!r}",
                  f"background run (pid {child.pid})" in err and "stop it with: halo bg stop ab12cd34" in err)
        ctx.check("the process keeps running and nothing installs", child.poll() is None and "uv tool install" not in out)
    finally:
        children.unregister(child.pid)
        child.kill()
        child.wait(timeout=10)
        _restore_all(orig)


@test
def test_apply_update_runs_in_the_checkout_cwd_never_the_process_cwd(ctx: Ctx):
    """Finding 3 (critical): for an editable/bare/local-dir checkout kind,
    the reinstall command must run WITH `cwd` set to the real checkout --
    never in whatever directory `halo update`/`/update` happened to be
    invoked from (usually an unrelated project repo) -- and must leave
    THIS process's own cwd completely untouched either way."""
    checkout = Path(tempfile.mkdtemp(prefix="halo-update-checkout-"))
    other_project = Path(tempfile.mkdtemp(prefix="halo-update-unrelated-project-"))
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    upd.install_kind = lambda **kw: {"kind": "editable_checkout", "spec": str(checkout),
                                      "reinstall_cmd": f"git -C {checkout} pull --ff-only && echo reinstalled"}
    seen_cwd = []

    def fake_run(cmd, **kwargs):
        if isinstance(cmd, list) and cmd[:1] == ["halo"]:
            return _Proc(stdout="halo 2.0.3 (bbbbbbb, master)\n")
        seen_cwd.append(kwargs.get("cwd"))
        return _Proc(returncode=0)
    upd.run = fake_run
    old_cwd = os.getcwd()
    os.chdir(str(other_project))
    try:
        code, _out, _err = _capture(update_cli.apply_update)
        ctx.check(f"exit 0, got {code}", code == 0)
        ctx.check(f"the reinstall ran with cwd == the checkout, got {seen_cwd}", seen_cwd == [str(checkout)])
        # R12: getcwd() is the resolved spelling (macOS: the temp folder is under /private)
        ctx.check(f"this PROCESS's own cwd is untouched, got {os.getcwd()!r}",
                  Path(os.getcwd()).resolve() == other_project.resolve())
    finally:
        os.chdir(old_cwd)
        _restore_all(orig)


@test
def test_apply_update_reports_before_and_after_from_a_fresh_halo_dash_dash_version(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb",
                       after_version="halo 2.0.3 (bbbbbbb, master)")
    try:
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"exit 0, got {code}", code == 0)
        ctx.check(f"before line names the OLD commit, got {out!r}", "before halo 2.0.2 (aaaaaaa, master)" in out)
        ctx.check(f"after line comes from a FRESH `halo --version`, got {out!r}",
                  "after  halo 2.0.3 (bbbbbbb, master)" in out)
    finally:
        _restore_all(orig)


@test
def test_apply_update_retries_once_on_the_system_store_after_a_certificate_failure(ctx: Ctx):
    """3.3.16.0 (the owner's Kali, 2026-11-10): uv stopped at "invalid peer certificate: UnknownIssuer"; the
    updater runs the uv command once more on the system's certificate store and says why; a second failure names
    what to check. The store is asked for through the environment (UV_SYSTEM_CERTS, and UV_NATIVE_TLS for a uv
    before 0.11), never the flag uv renamed."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    ran = []

    def fake_run(cmd, **kwargs):
        if isinstance(cmd, list) and cmd[:1] == ["halo"]:
            return _Proc(stdout="halo 2.0.3 (bbbbbbb, master)\n")
        ran.append((cmd, kwargs.get("env") or {}))
        if (kwargs.get("env") or {}).get("UV_SYSTEM_CERTS") == "1":
            return _Proc(stdout="Installed 1 executable: halo", returncode=0)
        return _Proc(stdout="error: Error while accessing remote requirements file\n  Caused by: invalid peer "
                     "certificate: UnknownIssuer", returncode=1)
    upd.run = fake_run
    try:
        code, out, _err = _capture(lambda: update_cli.apply_update(cmd="uv tool install --reinstall git+https://x/y"))
        ctx.check(f"the same command twice, the second with the system store asked for, got {[c for c, _ in ran]}",
                  len(ran) == 2 and ran[0][0] == ran[1][0] and "--native-tls" not in ran[1][0] and not ran[0][1]
                  and ran[1][1].get("UV_NATIVE_TLS") == "1" and "PATH" in {k.upper() for k in ran[1][1]})
        ctx.check(f"the line to paste carries the variables, got {out!r}", "UV_SYSTEM_CERTS" in out)
        ctx.check(f"it says why and ends 0, got {code} {out!r}",
                  code == 0 and "did not trust a certificate" in out and "after  halo 2.0.3 (bbbbbbb, master)" in out)
    finally:
        _restore_all(orig)


@test
def test_apply_update_fetches_the_lock_itself_and_fails_closed_when_it_cannot(ctx: Ctx):
    """3.3.16.0: the lock is fetched by halo into a local file; 3.4.1.2 (PACKS-10): a failed fetch installs nothing."""
    from halo_harness import update_install as UI
    url = "https://raw.githubusercontent.com/roloVibes/Halo-Harness/master/requirements.lock"
    cmd = f"uv tool install --reinstall --constraints {url} git+https://github.com/roloVibes/Halo-Harness"
    local, note = UI.pin_locally(cmd, fetch=lambda u: b"textual==0.80.0\nrich==13.0.0\n")
    ctx.check(f"fetched: the command points at a local copy and nothing is said, got {local!r} {note!r}",
              url not in local and "--constraints " in local and local.endswith("requirements.lock\" git+https://github.com/roloVibes/Halo-Harness")
              and note == "")
    def boom(u):
        raise OSError("certificate verify failed: unable to get local issuer certificate")
    dropped, note = UI.pin_locally(cmd, fetch=boom)
    ctx.check(f"PACKS-10: not fetched: nothing to run, the line says how to go on, got {dropped!r} {note!r}", dropped is None
              and "nothing was installed" in note and note.endswith("on purpose: uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness"))
    ctx.check("a command without a pin is untouched", UI.pin_locally("pip install -U x", fetch=boom) == ("pip install -U x", ""))
    ctx.check("the version is the banner's last line",
              UI.last_line("  _  _   _   _    ___  \n |_||_| |_| |_|  | | | \n\nhalo 3.3.14.0 (28d0b24)\n") == "halo 3.3.14.0 (28d0b24)")


@test
def test_apply_update_nonzero_reinstall_returncode_is_a_failure(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", run_returncode=1)
    try:
        code, _out, _err = _capture(update_cli.apply_update)
        ctx.check(f"the reinstall command's own failure propagates, got {code}", code == 1)
    finally:
        _restore_all(orig)


@test
def test_slash_update_hands_off_to_the_detached_updater(ctx: Ctx):
    """3.2.2.0 R3: `/update` never installs inside the halo process (its
    `halo.exe` parent holds the venv on Windows) and never relaunches it:
    `cli._apply_update_and_relaunch` hands over to update_detached with the
    `halo --continue` hint. The hand-off itself is a fake here."""
    from halo_harness import cli as cli_mod
    from halo_harness import update_detached
    calls, applied, relaunched = [], [], []
    saved = (update_detached.run_after_exit, update_cli.apply_update, upd.relaunch_halo)
    update_detached.run_after_exit = lambda **kw: calls.append(kw) or 0
    update_cli.apply_update = lambda **kw: applied.append(kw) or 0
    upd.relaunch_halo = lambda args, **kw: relaunched.append(args) or 0
    try:
        code = cli_mod._apply_update_and_relaunch(["--continue", "--model", "or:a/b"])
        ctx.check(f"exit 0, the updater was handed the work once, got {code} {calls}", code == 0 and len(calls) == 1)
        ctx.check(f"the hint resumes the session with the same flags, got {calls}",
                  calls[0].get("resume_hint") == "halo --continue --model or:a/b")
        ctx.check(f"no in-process install and no relaunch, got {applied} {relaunched}", not applied and not relaunched)
    finally:
        update_detached.run_after_exit, update_cli.apply_update, upd.relaunch_halo = saved


@test
def test_cmd_update_to_retargets_the_spec_in_the_printed_command(ctx: Ctx):
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")  # what is on offer is installed
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check", "--to", "v9.9.9"])
        ctx.check(f"3.6.0.39: exit 10 -- --to names another build, so something would be installed (it was 0), got {code}",
                  code == 10)
        ctx.check(f"the printed command targets v9.9.9, got {out!r}",
                  "git+https://github.com/roloVibes/Halo-Harness@v9.9.9" in out)
    finally:
        _restore_all(orig)


@test
def test_up_to_date_prints_no_reinstall_command(ctx: Ctx):
    """3.0.2.0: the reinstall command read as something to type (and its
    `&&` is not PowerShell 5.1); an up-to-date install prints none of it."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")
    try:
        code, out, _err = _capture(update_cli.cmd_update, [])
        ctx.check(f"plain `halo update` says up to date with the commit and channel, got {out!r}",
                  code == 0 and "already up to date -- aaaaaaa is the newest on main" in out)
        ctx.check("and prints no command at all", "uv tool install" not in out and "to apply" not in out)
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check on an up-to-date install prints no command either, got {out!r}", "uv tool install" not in out)
    finally:
        _restore_all(orig)
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check with an update pending names halo update as the thing to run, got {out!r}",
                  code == 10 and "to apply: halo update  (it runs: " in out and "update command:" not in out)
    finally:
        _restore_all(orig)


@test
def test_an_older_release_is_called_older_and_never_installed_by_accident(ctx: Ctx):
    """3.6.0.0 R13 (a laptop: `halo update --check` on a main-line build said the stable release was "3 commit(s)
    ahead" when applying it would move the machine BACK): versions are compared; --check says OLDER in plain words;
    a plain `halo update` asks for --to or --channel main; `--to <tag>` still moves back on purpose, its checksums
    checked, and a release without them is refused in one line."""
    from tests.helpers.update_inline import PLANS
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="ccccccc",
                      after_version="halo 3.5.0.1 (ccccccc, v3.5.0.1)")
    saved = (upd.default_channel, upd.tag_checksums)
    upd.installed_build = lambda **kw: {"version": "3.6.0.0", "commit": "aaaaaaa", "requested_revision": None,
                                         "checkout": None, "branch": "master", "editable": False}
    upd.latest_available = lambda *a, **kw: {"channel": "stable", "commit": "ccccccc", "ref": "v3.5.0.1",
                                              "reason": None, "source": "live"}
    upd.default_channel = lambda build=None: "stable"
    upd.commits_between = lambda *a, **kw: ([], 3)
    upd.tag_checksums = lambda tag, **kw: [{"name": "checksums.txt"}]
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check: nothing newer (exit 0), said in plain words, no commit count, got {code} {out!r}",
                  code == 0 and "the newest release, 3.5.0.1, is OLDER than this build (3.6.0.0, aaaaaaa); "
                  "`halo update` would move you back" in out and "commit(s)" not in out)
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, [])
        ctx.check(f"a plain `halo update` does not move back; it names --to and --channel main, got {code} {err!r}",
                  code == 1 and "not moving back" in err and "--to v3.5.0.1" in err and "--channel main" in err
                  and len(PLANS) == before and "uv tool install" not in out)
        code, out, err = _capture(update_cli.cmd_update, ["--to", "v3.5.0.1"])
        ctx.check(f"--to v3.5.0.1 moves back on purpose and checks that version answers, got {code} {out[-300:]!r}",
                  code == 0 and PLANS[-1]["expect"].get("version") == "3.5.0.1" and "@v3.5.0.1" in out)
        upd.tag_checksums = lambda tag, **kw: [{"name": "source.tar.gz"}]
        code, out, err = _capture(update_cli.cmd_update, ["--to", "v3.5.0.1"])
        ctx.check(f"a release without checksums: refused in one line (--no-verify is the way round), got {err!r}",
                  code == 1 and err.strip().count("\n") == 0 and "no checksums.txt" in err and "--no-verify" in err)
        upd.latest_available = lambda *a, **kw: {"channel": "stable", "commit": "ccccccc", "ref": "v3.6.1.0",
                                                  "reason": None, "source": "live"}
        upd.tag_checksums = lambda tag, **kw: [{"name": "checksums.txt"}]
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"a NEWER release is still an update (exit 10), got {code} {out!r}", code == 10 and "OLDER" not in out)
    finally:
        upd.default_channel, upd.tag_checksums = saved
        _restore_all(orig)


# ---- 3.6.0.39: `halo update --to <an older release>` from the newest release. The tags are made up, so these tests
# hold after every real release.
_GIT = "git+https://github.com/roloVibes/Halo-Harness"
_NEW, _OLD = "v9.9.9", "v9.9.8"


def _on_the_newest_release(*, channel="stable", after_version=f"halo {_OLD[1:]} (ccccccc, {_OLD})"):
    """This install IS what is on offer: a uv tool install pinned to the tag _NEW, its command carrying that tag's
    lock as a real one does; the stable channel offers _NEW at the same commit (channel "main": the branch's head).
    Nothing reaches the network and nothing of this environment is read: the lock is never fetched (pin_locally
    hands the command back), the release's checksums are a fake that records what was asked for, no install metadata
    is read. The fake install then answers `after_version`. Returns (orig, extra, asked) for `_leave`."""
    from halo_harness import update_install as UI
    spec = f"{_GIT}@{_NEW}"
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa", after_version=after_version)
    extra = {"default_channel": upd.default_channel, "tag_checksums": upd.tag_checksums,
             "_direct_url": upd._direct_url, "pin_locally": UI.pin_locally}
    asked: list = []
    upd.installed_build = lambda **kw: {"version": _NEW[1:], "commit": "aaaaaaa", "requested_revision": _NEW,
                                         "checkout": None, "branch": None, "editable": False}
    upd.latest_available = lambda *a, **kw: {"channel": channel, "commit": "aaaaaaa",
                                              "ref": _NEW if channel == "stable" else "master",
                                              "reason": None, "source": "live"}
    upd.install_kind = lambda **kw: {"kind": "uv_tool", "spec": spec, "reinstall_cmd":
                                      f"uv tool install --reinstall --constraints {upd.constraints_url(_NEW)} {spec}"}
    upd.commits_between = lambda *a, **kw: ([], None)
    upd.default_channel = lambda build=None: channel
    upd.tag_checksums = lambda tag, **kw: asked.append(tag) or [{"name": "checksums.txt"}]
    upd._direct_url = lambda: None
    UI.pin_locally = lambda cmd, fetch=None: (cmd, "")
    return orig, extra, asked


def _leave(orig: dict, extra: dict) -> None:
    from halo_harness import update_install as UI
    UI.pin_locally = extra.pop("pin_locally")
    for name, value in extra.items():
        setattr(upd, name, value)
    _restore_all(orig)


def _went_back(ctx: Ctx, label: str, code: int, out: str, err: str, launched: list) -> None:
    plan = launched[0] if launched else {}
    cmd = (plan.get("install") or {}).get("cmd") or ""
    ctx.check(f"{label}: 'already up to date' is not said for another tag, got {code} {out[-300:]!r} {err!r}",
              "already up to date" not in out)
    ctx.check(f"{label}: one install is handed to the updater, got {len(launched)}", len(launched) == 1)
    ctx.check(f"{label}: its command installs {_OLD} with {_OLD}'s lock and names {_NEW} nowhere, got {cmd!r}",
              cmd.endswith(f"{_GIT}@{_OLD}") and upd.constraints_url(_OLD) in cmd and _NEW not in cmd)
    ctx.check(f"{label}: the updater checks that {_OLD[1:]} answers afterwards, got {plan.get('expect')!r}",
              (plan.get("expect") or {}).get("version") == _OLD[1:])
    ctx.check(f"{label}: the fake install answers {_OLD[1:]}, so the run ends 0, got {code}", code == 0)


@test
def test_to_an_older_release_goes_back_from_the_newest_release(ctx: Ctx):
    """3.6.0.39 (found while showing the way back from 3.6.0.38, installed from the public repository into a fresh
    home): on the newest release `halo update --to <the one before>` answered "already up to date" and installed
    nothing, exit 0 -- the commit on offer was the installed one, and that ended the run before --to was read. It went
    back only where Halo did not know the newest release (update checks off in a home that had never looked), which
    is how the way back had been shown. Red on v3.6.0.38 (cmd_update's `if code == 0`)."""
    from tests.helpers.update_inline import PLANS
    for channel in ("stable", "main"):
        orig, extra, asked = _on_the_newest_release(channel=channel)
        try:
            before = len(PLANS)
            code, out, err = _capture(update_cli.cmd_update, ["--to", _OLD])
            _went_back(ctx, f"on {channel}", code, out, err, PLANS[before:])
            ctx.check(f"on {channel}: the checksums of {_OLD}'s release were asked for, got {asked}", asked == [_OLD])
        finally:
            _leave(orig, extra)
    orig, extra, _asked = _on_the_newest_release()
    upd.latest_available = lambda *a, **kw: {"channel": "stable", "commit": None, "ref": None,
                                              "reason": "network unavailable", "source": "live"}
    try:
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, ["--to", _OLD])
        _went_back(ctx, "nothing known on offer (it went back before, and still does)", code, out, err, PLANS[before:])
    finally:
        _leave(orig, extra)


@test
def test_to_an_older_release_goes_back_when_the_offer_is_the_cache(ctx: Ctx):
    """3.6.0.39: the same with what is on offer read from the cache -- `update.check` false after an earlier look:
    the real latest_available over an update-check.json written here. Red on v3.6.0.38 ("already up to date ...
    (from the cache ...)"): switching the check off was no way round once any look had been cached."""
    import json
    import time
    from halo_harness.theme import set_config_value
    from tests.helpers.update_inline import PLANS
    state_dir = Path(tempfile.mkdtemp(prefix="halo-upd-to-"))
    old_state_dir_env = os.environ.get("BRIDGE_STATE_DIR")
    os.environ["BRIDGE_STATE_DIR"] = str(state_dir)
    orig, extra, _asked = _on_the_newest_release()
    upd.latest_available = orig["latest_available"]  # the real one: with the check off it answers from the cache
    try:
        (state_dir / "update-check.json").write_text(json.dumps({"stable": {
            "channel": "stable", "commit": "aaaaaaa", "ref": _NEW, "reason": None,
            "checked_at": time.time() - 3600}}), encoding="utf-8")
        set_config_value("update.check", False)
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, ["--to", _OLD])
        ctx.check(f"what is on offer came from the cache, got {out[:300]!r}",
                  f"available (stable): aaaaaaa, {_NEW} (from the cache" in out)
        _went_back(ctx, "the offer from the cache", code, out, err, PLANS[before:])
    finally:
        _leave(orig, extra)
        if old_state_dir_env is None:
            os.environ.pop("BRIDGE_STATE_DIR", None)
        else:
            os.environ["BRIDGE_STATE_DIR"] = old_state_dir_env


@test
def test_to_the_build_that_is_installed_installs_nothing(ctx: Ctx):
    """3.6.0.39: --to names what is installed -- the ref on offer, or the installed commit in any length or case --
    and nothing is installed, said in the words of before. A name that only STARTS like the commit is another ref."""
    from tests.helpers.update_inline import PLANS
    orig, extra, asked = _on_the_newest_release()
    try:
        for to in (_NEW, "aaaaaaa", "AAAAAAA", "aaaaaaa" + "0" * 33):
            before = len(PLANS)
            code, out, _err = _capture(update_cli.cmd_update, ["--to", to])
            ctx.check(f"--to {to}: already up to date, nothing handed to the updater, got {code} {out!r}",
                      code == 0 and f"already up to date -- aaaaaaa is the newest on stable ({_NEW})" in out
                      and len(PLANS) == before)
            code, out, _err = _capture(update_cli.cmd_update, ["--check", "--to", to])
            ctx.check(f"--check --to {to}: exit 0, no command, nothing to apply, got {code} {out!r}",
                      code == 0 and "to apply" not in out and "uv tool install" not in out and len(PLANS) == before)
        ctx.check(f"no release's checksums were asked for, got {asked}", asked == [])
    finally:
        _leave(orig, extra)
    orig, extra, _asked = _on_the_newest_release(after_version=f"halo {_NEW[1:]} (aaaaaaa, aaaaaaa-fix)")
    try:
        before = len(PLANS)
        code, out, _err = _capture(update_cli.cmd_update, ["--to", "aaaaaaa-fix"])
        ctx.check(f"a branch named like the commit is another ref and is installed, got {code} {out[-200:]!r}",
                  code == 0 and len(PLANS) == before + 1
                  and PLANS[-1]["install"]["cmd"].endswith(f"{_GIT}@aaaaaaa-fix"))
    finally:
        _leave(orig, extra)
    orig, extra, _asked = _on_the_newest_release(channel="main")
    try:
        before = len(PLANS)
        code, out, _err = _capture(update_cli.cmd_update, ["--to", "master"])
        ctx.check(f"on the main line, --to the branch whose head is installed: up to date, got {code} {out!r}",
                  code == 0 and "already up to date -- aaaaaaa is the newest on main (master)" in out
                  and len(PLANS) == before)
    finally:
        _leave(orig, extra)


@test
def test_check_with_to_names_the_command_to_type(ctx: Ctx):
    """3.6.0.39: `halo update --check --to X` ended "to apply: halo update" -- and that command, typed, moved to the
    newest release (or said "already up to date"), never to X -- and exited 0 on the newest release. The line carries
    the --to now and the exit is 10 (something would be installed); --check still installs and runs nothing."""
    from tests.helpers.update_inline import PLANS
    orig, extra, _asked = _on_the_newest_release()

    def boom(cmd, **kw):
        raise AssertionError(f"--check must never run anything, got {cmd!r}")
    upd.run = boom
    try:
        before = len(PLANS)
        code, out, _err = _capture(update_cli.cmd_update, ["--check", "--to", _OLD])
        ctx.check(f"on the newest release: the line names --to {_OLD} and the command it runs, got {out!r}",
                  f"to apply: halo update --to {_OLD}  (it runs: uv tool install --reinstall --constraints "
                  f"{upd.constraints_url(_OLD)} {_GIT}@{_OLD})" in out)
        ctx.check(f"exit 10: something would be installed (it was 0), got {code}", code == 10)
        ctx.check("--check hands nothing to the updater and says no 'already up to date'",
                  len(PLANS) == before and "already up to date" not in out)
    finally:
        _leave(orig, extra)
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check", "--to", _OLD])
        ctx.check(f"with an update pending too: the line names --to {_OLD}, exit 10, got {code} {out!r}",
                  code == 10 and f"to apply: halo update --to {_OLD}  (it runs: " in out and f"@{_OLD}" in out)
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"without --to the line is the plain command, got {out!r}",
                  code == 10 and "to apply: halo update  (it runs: " in out and "--to" not in out)
    finally:
        _restore_all(orig)


_CLONE = {"kind": "dir_checkout", "spec": "/x/clone",
          "reinstall_cmd": "git -C /x/clone pull --ff-only && uv tool install --reinstall /x/clone"}


@test
def test_to_on_an_install_it_cannot_aim_is_refused_before_anything_is_stopped(ctx: Ctx):
    """3.6.0.39: a clone on a branch is moved with `git pull` whatever --to names; an install from an archive is
    installed from the same source again; a plain source directory has no command. `--to X` there stopped every
    other halo program, then failed its version check and put the old install back -- or, for a branch name (which
    gets no check), said done having moved nothing; on the newest release it said "already up to date". Now: one
    line, exit 1, nothing stopped or installed, with --check too."""
    from tests.helpers.update_inline import PLANS
    archive = "https://example.invalid/halo-9.9.9.tar.gz"
    kinds = [("a clone on a branch", _CLONE, "it is a clone on a branch (/x/clone)"),
             ("an install from an archive", {"kind": "uv_tool", "spec": archive,
                                             "reinstall_cmd": f"uv tool install --reinstall {archive}"},
              f"it was not installed from git (uv_tool: {archive})"),
             ("a plain source directory", {"kind": "source_dir", "spec": "/x/src", "reinstall_cmd": None},
              "it runs from a plain source directory (/x/src)")]
    for label, kind, words in kinds:
        for offered in ("aaaaaaa", "bbbbbbb"):  # this install is what is on offer / an update is pending
            orig = _patch_all(installed_commit="aaaaaaa", available_commit=offered, other_pids=[4242])
            upd.install_kind = lambda **kw: dict(kind)
            try:
                for argv in (["--to", _OLD], ["--check", "--to", _OLD], ["--to", "some-branch"]):
                    before = len(PLANS)
                    code, out, err = _capture(update_cli.cmd_update, argv)
                    ctx.check(f"{label}, offer {offered}, {argv}: one line says why, exit 1, got {code} {out!r} {err!r}",
                              code == 1 and err.strip().count("\n") == 0 and words in err
                              and f"halo update: --to {argv[-1]} cannot move this install" in err
                              and "Nothing was stopped or installed" in err)
                    ctx.check(f"{label}, offer {offered}, {argv}: nothing handed to the updater, nothing stopped, "
                              f"no 'done', no 'up to date', no command to type, got {out!r}",
                              len(PLANS) == before and orig["stopped"] == [] and "done" not in out
                              and "up to date" not in out and "to apply" not in out)
            finally:
                _restore_all(orig)
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    upd.install_kind = lambda **kw: dict(_CLONE)
    try:
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, ["--to", "master"])  # the fake clone is on master
        ctx.check(f"--to the clone's own branch is what the pull does, and goes on, got {code} {out[-200:]!r} {err!r}",
                  code == 0 and len(PLANS) == before + 1 and "pull --ff-only" in PLANS[-1]["install"]["cmd"])
    finally:
        _restore_all(orig)


@test
def test_to_moves_a_clone_the_installer_left_on_a_tag(ctx: Ctx):
    """3.6.0.39: the installers' clone sits on a tag (detached) and is moved with `git checkout --detach <target>`:
    from the newest release, --to the one before goes back there too (it said "already up to date")."""
    from tests.helpers.update_inline import PLANS
    orig, extra, _asked = _on_the_newest_release()
    upd.install_kind = lambda **kw: {"kind": "dir_checkout", "spec": "/x/clone", "reinstall_cmd":
                                      "git -C /x/clone fetch --tags --force origin && git -C /x/clone checkout --detach "
                                      f"{kw.get('target') or _NEW} && uv tool install --reinstall /x/clone"}
    try:
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, ["--to", _OLD])
        cmd = PLANS[-1]["install"]["cmd"] if len(PLANS) > before else ""
        ctx.check(f"one install is handed over, and it checks out {_OLD}, got {code} {cmd!r} {out[-200:]!r} {err!r}",
                  code == 0 and len(PLANS) == before + 1 and f"checkout --detach {_OLD} " in cmd
                  and "already up to date" not in out)
        ctx.check(f"the updater checks that {_OLD[1:]} answers afterwards, got {PLANS[-1]['expect']!r}",
                  PLANS[-1]["expect"].get("version") == _OLD[1:])
    finally:
        _leave(orig, extra)


@test
def test_a_failed_install_hands_back_the_previous_install(ctx: Ctx):
    """3.6.0.0 R13: the plan carries what puts the install back -- the git commit installed now and a lock of
    this environment -- and a failed install runs it (here inline, over the fakes; tests/test_update_runner.py runs
    the real updater against a scratch tool environment)."""
    from tests.helpers.update_inline import PLANS
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", run_returncode=1,
                      after_version="halo 2.0.2 (aaaaaaa, master)")
    ran = []

    def fake_run(cmd, **kwargs):
        if isinstance(cmd, list) and cmd[:1] == ["halo"]:
            return _Proc(stdout="halo 2.0.2 (aaaaaaa, master)\n")
        ran.append(cmd)
        return _Proc(returncode=1 if len(ran) == 1 else 0)
    upd.run = fake_run
    saved_du, upd._direct_url = upd._direct_url, lambda: None  # this test environment's own metadata stays out
    try:
        code, out, _err = _capture(update_cli.cmd_update, [])
        plan = PLANS[-1]
        ctx.check(f"the plan names the previous spec at its commit and a lock file, got {plan.get('restore')}",
                  (plan.get("restore") or {}).get("cmd", "").endswith("git+https://github.com/roloVibes/Halo-Harness@aaaaaaa"))
        ctx.check(f"the install ran, failed, and the restore ran, got {ran}", len(ran) == 2 and ran[1].endswith("@aaaaaaa"))
        ctx.check(f"one line says the old one is back, exit 1, got {code} {out[-400:]!r}",
                  code == 1 and "halo 2.0.2 (aaaaaaa, master) was put back and answers again" in out)
    finally:
        upd._direct_url = saved_du
        _restore_all(orig)


@test
def test_cmd_update_channel_flag_is_remembered_in_config(ctx: Ctx):
    state_dir = Path(tempfile.mkdtemp(prefix="halo-update-channel-"))
    old_state_dir_env = os.environ.get("BRIDGE_STATE_DIR")
    os.environ["BRIDGE_STATE_DIR"] = str(state_dir)
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="aaaaaaa")
    try:
        ctx.check("no remembered channel yet", upd.default_channel({}) == "main")
        _capture(update_cli.cmd_update, ["--check", "--channel", "stable"])
        ctx.check("3.6.0.0 R13: `--check --channel stable` reports only and writes nothing",
                  upd.default_channel({}) == "main" and not (state_dir / "config.json").exists())
        _capture(update_cli.cmd_update, ["--channel", "stable"])
        ctx.check("--channel stable (no --check) is now remembered by default_channel()",
                  upd.default_channel({}) == "stable")
    finally:
        _restore_all(orig)
        if old_state_dir_env is None:
            os.environ.pop("BRIDGE_STATE_DIR", None)
        else:
            os.environ["BRIDGE_STATE_DIR"] = old_state_dir_env


# ---- the judge's pass (3.6.0.0 R13) ----
@test
def test_an_updater_that_cannot_start_stops_nothing_first(ctx: Ctx):
    """Judge should-fix 1 and 2: the reasons the updater cannot start are checked BEFORE any process is stopped;
    BRIDGE_STATE_DIR (a user's own setting) never blocks an update, only HALO_NO_UPDATER and a test home do."""
    from halo_harness import update_plan as UP
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    stopped = orig["stopped"]
    update_cli.launch = None  # the real launch path, whose guard refuses here (HALO_NO_UPDATER / a test home)
    saved_env = {k: os.environ.get(k) for k in ("HALO_NO_UPDATER", "BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")}
    try:
        os.environ["HALO_NO_UPDATER"] = "1"
        code, out, err = _capture(update_cli.apply_update)
        ctx.check(f"refused in one line, and nothing stopped, got {code} {stopped} {err!r}",
                  code == 1 and stopped == [] and "switched off here" in err and err.strip().count("\n") == 0)
        os.environ.pop("HALO_NO_UPDATER")
        os.environ.pop("BRIDGE_TEST_HOME", None)
        os.environ["BRIDGE_STATE_DIR"] = str(Path(tempfile.mkdtemp(prefix="r13-statedir-")))
        ctx.check("BRIDGE_STATE_DIR alone does not switch the updater off",
                  UP.launch_refusal(python=["/opt/py/python3", "-I"]) is None)
        ctx.check("no outside Python is a reason too (said before anything stops)",
                  "no Python outside" in (UP.launch_refusal(python=[]) or ""))
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _restore_all(orig)


@test
def test_a_studio_that_opened_this_halo_is_left_to_the_updater(ctx: Ctx):
    """Judge must-fix 3: a Studio above this halo is named up front, never stopped from inside its own tree (that
    would end this halo too) and never waited on: the updater stops it once this halo has exited."""
    from tests.helpers.update_inline import PLANS
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242, 400])
    stopped = orig["stopped"]
    upd.halo_openers = lambda **kw: [{"pid": 400, "what": "studio", "cmd": "halo studio"}]
    from halo_harness import children
    saved = children.start_time  # 3.6.0.1: a confirmed opener has a start time (never whatever pid 400 is here)
    children.start_time = lambda pid: "T400" if pid == 400 else saved(pid)
    try:
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"named up front, got {out!r}", "Studio (pid 400) opened this halo; the updater stops it" in out)
        ctx.check(f"the other halo stopped here, the opener not, got {[e['pid'] for e in stopped]}",
                  [e["pid"] for e in stopped] == [4242])
        ctx.check(f"the opener is in the updater's stop list, got {PLANS[-1].get('stop_pids')}",
                  code == 0 and PLANS[-1].get("stop_pids") == [400] and 400 not in PLANS[-1].get("wait_pids", []))
    finally:
        children.start_time = saved
        _restore_all(orig)


@test
def test_an_opener_whose_pid_is_gone_on_a_second_look_is_not_in_the_plan(ctx: Ctx):
    """3.6.0.1: the opener's start time is read after the process list; one more look keeps it only while its pid
    still runs the same command, so a pid reused in between never lends another program's start time to the plan."""
    from tests.helpers.update_inline import PLANS
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242])
    from halo_harness import children
    looks = []
    upd.halo_openers = lambda **kw: looks.append(1) or ([{"pid": 400, "what": "studio", "cmd": "halo studio"}]
                                                         if len(looks) == 1 else [])
    saved = children.pid_running
    children.pid_running = lambda pid: pid != 400  # the opener's pid no longer runs
    try:
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"not named, not in the plan, got {code} {out!r} {PLANS[-1].get('stop_pids')}",
                  code == 0 and "pid 400" not in out and 400 not in (PLANS[-1].get("stop_pids") or [])
                  and len(looks) == 2)
    finally:
        children.pid_running = saved
        _restore_all(orig)


@test
def test_an_opener_still_running_when_the_second_look_reads_nothing_is_never_stopped_from_inside(ctx: Ctx):
    """Checker (batch 1): a second look that cannot be read dropped the opener, so `skip` lost it and this halo
    could stop the Studio that opened it from inside its own tree. Kept, with no start time (never ended by
    number): named, left to the updater, which holds the install while it may still run.
    3.6.0.1 (ledger-update batch 2): the up-front line said "the updater stops it once this halo has exited" about
    that opener, while the updater refuses to end a pid with no recorded start time. The line now says it will NOT
    be stopped and what the person does, in the very words the updater uses when it reaches that pid."""
    from tests.helpers.update_inline import PLANS
    from halo_harness import children
    from halo_harness import update_runner as R
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[4242, 400])
    stopped = orig["stopped"]
    looks = []
    upd.halo_openers = lambda **kw: looks.append(1) or ([{"pid": 400, "what": "studio", "cmd": "halo studio"}]
                                                         if len(looks) == 1 else [])
    saved = children.pid_running
    children.pid_running = lambda pid: True
    try:
        code, out, _err = _capture(update_cli.apply_update)
        ctx.check(f"named up front, got {out!r}", "Studio (pid 400) opened this halo" in out)
        ctx.check(f"never promised a stop that will not happen, got {out!r}", "the updater stops it" not in out)
        ctx.check(f"says it is not stopped, in the updater's own words, got {out!r}",
                  R.unproven_stop_words(400, os.name == "nt") in out)
        ctx.check(f"never stopped from inside, got {[e['pid'] for e in stopped]}",
                  [e["pid"] for e in stopped] == [4242])
        ctx.check(f"left to the updater with no start time, got {PLANS[-1:]}",
                  PLANS and PLANS[-1].get("stop_pids") == [400]
                  and all((PLANS[-1].get("stop_starts") or {}).get(k) is None for k in (400, "400")))
    finally:
        children.pid_running = saved
        _restore_all(orig)


@test
def test_the_plan_names_each_opener_and_says_whether_the_run_was_forced(ctx: Ctx):
    """3.6.0.1 (jf-update): the updater's final refusal names an opener it could not prove by what it is (a Studio
    was called "halo") and adds the --force clause only after a forced run; the plan carries both facts."""
    from tests.helpers.update_inline import PLANS
    from halo_harness import children
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[])
    upd.halo_openers = lambda **kw: [{"pid": 400, "what": "studio", "cmd": "halo studio"}]
    saved = children.pid_running
    children.pid_running = lambda pid: True
    try:
        got = {}
        for force in (False, True):
            _capture(lambda: update_cli.apply_update(force=force))
            got[force] = dict(PLANS[-1]) if PLANS else {}
        ctx.check(f"the opener is named as a Studio, got {got[False].get('stop_what')!r}",
                  got[False].get("stop_what") == {"400": "Studio"})
        ctx.check(f"forced or not, said, got {got[False].get('force')!r} {got[True].get('force')!r}",
                  got[False].get("force") is False and got[True].get("force") is True)
    finally:
        children.pid_running = saved
        _restore_all(orig)


@test
def test_keep_running_never_advises_ending_by_number_a_row_halo_cannot_prove(ctx: Ctx):
    """3.6.0.1 (jf-update): `--keep-running` listed a ledger row with no recorded start time (its pid may be another
    program's now) as "stop it with: taskkill /PID N" (or "kill N"). Such a row gets the words /update uses
    (update_stop.unproven_line: `halo ps --forget N` for its record); a row with a start time keeps its command."""
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb", other_pids=[])
    stopped = orig["stopped"]
    rows = [{"pid": 4321, "what": "pack", "cmd": ["node", "helper.js"], "start_time": None},
            {"pid": 4322, "what": "pack", "cmd": ["node", "other.js"], "start_time": "t1"}]
    saved = update_stop.lingering
    update_stop.lingering = lambda state_dir=None, **kw: [dict(r) for r in rows]
    try:
        code, out, err = _capture(lambda: update_cli.apply_update(keep_running=True))
        ctx.check(f"refuses, exit 1, stops nothing, got {code} {stopped}", code == 1 and not stopped)
        ctx.check(f"no taskkill / kill advice for the unproven row, got {err!r}",
                  "taskkill /PID 4321" not in err and "kill 4321" not in err)
        ctx.check(f"its record can be forgotten, got {err!r}", "halo ps --forget 4321" in err)
        ctx.check(f"the row with a start time keeps its stop command, got {err!r}",
                  f"stop it with: {update_stop.stop_command(rows[1])}" in err)
    finally:
        update_stop.lingering = saved
        _restore_all(orig)


@test
def test_an_archive_install_of_the_current_tag_is_not_called_older(ctx: Ctx):
    """Judge should-fix: a build whose commit is unknown is "unknown", never "older"."""
    got = update_cli.older_release({"version": "3.5.0.1", "commit": None, "requested_revision": None},
                                   {"commit": "aaaaaaa", "ref": "v3.5.0.1"}, "stable")
    ctx.check(f"commit unknown -> None, got {got!r}", got is None)
    got = update_cli.older_release({"version": "3.6.0.0", "commit": "c0ffee1"}, {"commit": "aaaaaaa", "ref": "v3.5.0.1"},
                                   "stable")
    ctx.check("a known main-line build ahead of the tag still is told", got and "OLDER" in got)


@test
def test_a_build_ahead_of_the_main_line_is_told_and_nothing_is_offered(ctx: Ctx):
    """3.6.0.0 fix (realcheck on every release candidate): a checkout whose HEAD is AHEAD of the branch head on
    offer (release.py's version commit on rc/<version>, a local commit) was told "differs from (main) ... to apply:
    halo update" with exit 10, and `halo update` would have moved it back. The checkout's git says the offer is an
    ancestor of this build: said in plain words, exit 0, no install line, and a plain `halo update` installs nothing.
    With no checkout to ask, or a real divergence, the old answer stands."""
    from tests.helpers.update_inline import PLANS
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb")
    upd.commit_is_ancestor = lambda old, new, **kw: (old, new) == ("bbbbbbb", "aaaaaaa")  # the offer is behind
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"--check: exit 0, says this build is ahead and the offer older, no install line, got {code} {out!r}",
                  code == 0 and "ahead of master (bbbbbbb)" in out and "older" in out and "to apply:" not in out)
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, [])
        ctx.check(f"a plain `halo update` installs nothing and says why, got {code} {out!r} {err!r}",
                  code == 0 and len(PLANS) == before and "nothing to install" in out and "ahead of master" in out)
        upd.commit_is_ancestor = lambda old, new, **kw: False  # diverged: neither leads to the other
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        ctx.check(f"a real divergence keeps 'differs from' and exit 10, got {code} {out!r}",
                  code == 10 and "differs from (main): bbbbbbb" in out and "ahead of" not in out)
    finally:
        _restore_all(orig)


# ---- 3.6.0.39 S: a git install pinned to a commit on the main channel (a put-back left it so, or --to, or the extras
# line). The tags and the commit are made up, as above.
_PIN = "aaaaaaa" + "5" * 33  # the installed commit, in full
_MAIN_EXPECT = {"not_commit": "aaaaaaa", "label": "master (bbbbbbb)"}


def _pinned(rev, *, channel=None, kind=None):
    """A uv tool install from git pinned to `rev` (its requested revision; None: no pin), its command carrying that
    ref's lock as a real one does (`kind` replaces it). On offer, another commit (bbbbbbb): master on main, _NEW on
    stable. The channel is read for real, from the pin and a scratch config home (`channel` writes update.channel
    there). Nothing reaches the network. Returns what `_unpin` puts back."""
    from halo_harness import update_install as UI
    from halo_harness.theme import set_config_value
    home = os.environ.get("BRIDGE_STATE_DIR")
    os.environ["BRIDGE_STATE_DIR"] = str(Path(tempfile.mkdtemp(prefix="halo-upd-pin-")))
    if channel:
        set_config_value("update.channel", channel)
    spec = f"{_GIT}@{rev}" if rev else _GIT
    orig = _patch_all(installed_commit="aaaaaaa", available_commit="bbbbbbb",
                      after_version=f"halo {_NEW[1:]} (bbbbbbb, master)")
    extra = {"tag_checksums": upd.tag_checksums, "_direct_url": upd._direct_url, "pin_locally": UI.pin_locally}
    upd.installed_build = lambda **kw: {"version": _OLD[1:], "commit": "aaaaaaa", "requested_revision": rev,
                                         "checkout": None, "branch": None, "editable": False}
    upd.latest_available = lambda channel=None, *a, **kw: {"channel": channel, "commit": "bbbbbbb", "reason": None,
                                                            "ref": _NEW if channel == "stable" else "master",
                                                            "source": "live"}
    plain = {"kind": "uv_tool", "spec": spec,
             "reinstall_cmd": f"uv tool install --reinstall --constraints {upd.constraints_url(rev)} {spec}"}
    upd.install_kind = lambda **kw: dict(kind or plain)
    upd.tag_checksums = lambda tag, **kw: [{"name": "checksums.txt"}]
    vcs = {"vcs": "git", "commit_id": _PIN, **({"requested_revision": rev} if rev else {})}
    upd._direct_url = lambda: {"url": _GIT[4:], "vcs_info": vcs}
    UI.pin_locally = lambda cmd, fetch=None: (cmd, "")
    return orig, extra, home


def _unpin(orig: dict, extra: dict, home) -> None:
    _leave(orig, extra)
    os.environ.pop("BRIDGE_STATE_DIR", None) if home is None else os.environ.update(BRIDGE_STATE_DIR=home)


def _runs(out: str) -> str:
    """The command a `--check` names ("to apply: ... (it runs: <cmd>)"), or ""."""
    line = next((ln for ln in out.splitlines() if "(it runs: " in ln), "")
    return line.split("(it runs: ", 1)[1].rstrip()[:-1] if line else ""


@test
def test_a_commit_pin_on_main_moves_to_the_branch_with_the_same_check(ctx: Ctx):
    """3.6.0.39 S (shown end to end with uv on Linux): after one failed update that Halo put back, a uv install from
    git is pinned to its full commit id and its channel reads main. A plain `halo update` installed that same commit
    again, the check "anything but the installed commit" failed and the old one was put back, exit 1 -- every run,
    each one stopping Studio and every other halo program first. Now it moves to the branch on offer, with that
    branch's lock, and the check is the same."""
    from tests.helpers.update_inline import PLANS
    saved = _pinned(_PIN)
    try:
        code, out, _err = _capture(update_cli.cmd_update, ["--check"])
        runs = _runs(out)
        ctx.check(f"--check: exit 10, the command installs master with master's lock, got {code} {runs!r}",
                  code == 10 and runs.endswith(f" {_GIT}@master") and upd.constraints_url("master") in runs
                  and _PIN not in runs)
        before = len(PLANS)
        code, out, err = _capture(update_cli.cmd_update, [])
        plan = PLANS[-1] if len(PLANS) > before else {}
        cmd = (plan.get("install") or {}).get("cmd") or ""
        ctx.check(f"one install handed over: master, with master's lock, the pin nowhere, got {cmd!r}",
                  len(PLANS) == before + 1 and cmd.endswith(f" {_GIT}@master")
                  and upd.constraints_url("master") in cmd and _PIN not in cmd)
        ctx.check(f"the check is still 'anything but the installed commit', got {plan.get('expect')!r}",
                  plan.get("expect") == _MAIN_EXPECT)
        ctx.check(f"the way back is the install as it is, got {plan.get('restore')!r}",
                  ((plan.get("restore") or {}).get("cmd") or "").endswith(f"{_GIT}@{_PIN}"))
        ctx.check(f"the fake install answers bbbbbbb: exit 0, got {code} {out[-300:]!r} {err!r}", code == 0)
    finally:
        _unpin(*saved)


@test
def test_slash_update_moves_the_same_commit_pin_on_main(ctx: Ctx):
    """3.6.0.39 S: `/update` builds its command a second time (update_detached.reinstall_cmd); a correction in
    `halo update` alone left it looping. The same pin through that function itself, not a stand-in."""
    from halo_harness import update_detached as UD
    saved = _pinned(_PIN)
    try:
        cmd, kind = UD.reinstall_cmd()
        ctx.check(f"master, with master's lock, the pin nowhere, got {cmd!r}",
                  (cmd or "").endswith(f" {_GIT}@master") and upd.constraints_url("master") in cmd
                  and _PIN not in cmd)
        ctx.check(f"the same check, got {kind.get('expect')!r}", kind.get("expect") == _MAIN_EXPECT)
        ctx.check(f"the way back is built from the install as it is, got {kind.get('current_cmd')!r}",
                  str(kind.get("current_cmd")).endswith(f"{_GIT}@{_PIN}") and not kind.get("older"))
        cmd, kind = UD.reinstall_cmd(to=_OLD)
        ctx.check(f"--to still goes where it says, got {cmd!r} {kind.get('expect')!r}",
                  (cmd or "").endswith(f" {_GIT}@{_OLD}") and (kind.get("expect") or {}).get("version") == _OLD[1:])
    finally:
        _unpin(*saved)


@test
def test_the_update_dialog_and_the_report_show_the_command_that_runs(ctx: Ctx):
    """3.6.0.39 S: `/update`'s dialog and the `-p /update` report showed the install's own command, its pin, while the
    command that ran was the moved one: on the stable channel the installed tag's and not the newest tag's, and with
    the pin move on main too. Both show what update_detached.reinstall_cmd builds: the command that runs."""
    from halo_harness import update_detached as UD
    from halo_harness.commands import builtins as B
    from halo_harness.tui import slash

    class _App:  # what the worker asks of the app: the dialog is built off the UI thread and handed over
        def __init__(self):
            self.pushed: list = []

        def call_from_thread(self, fn, *args):
            return fn(*args)

        def push_screen(self, dialog, callback=None):
            self.pushed.append(dialog)

    for label, rev, ends in (("main, a commit pin", _PIN, f" {_GIT}@master"),
                             ("stable, a tag pin", _OLD, f" {_GIT}@{_NEW}")):
        saved = _pinned(rev)
        try:
            runs = UD.reinstall_cmd()[0] or ""
            ctx.check(f"{label}: what runs moves the pin, got {runs!r}", runs.endswith(ends) and rev not in runs)
            app = _App()
            slash._update_worker(app)
            shown = app.pushed[0].command if app.pushed else None
            ctx.check(f"{label}: the dialog shows the command that runs, got {shown!r}", shown == runs)
            report = B._cmd_update("", None)
            ctx.check(f"{label}: the -p report names the command that runs, got {report[-300:]!r}",
                      f"(halo update runs: {runs})" in report and f"@{rev}" not in report)
        finally:
            _unpin(*saved)


@test
def test_only_a_tag_or_commit_pin_of_a_git_install_on_main_is_moved(ctx: Ctx):
    """3.6.0.39 S: what the move leaves alone -- the stable channel, --to, an install with no pin, a branch pin, a
    clone -- and what it moves besides a full commit: a short one, and a tag pin whose config says main."""
    clone = {"kind": "dir_checkout", "spec": "/x/clone",
             "reinstall_cmd": "git -C /x/clone pull --ff-only && uv tool install --reinstall /x/clone"}
    lock = upd.constraints_url
    cases = [("stable, a tag pin: to the newest tag, as before", _OLD, None, None, [], f"{_GIT}@{_NEW}", lock(_NEW)),
             ("main, --to: where --to says", _PIN, None, None, ["--to", _OLD], f"{_GIT}@{_OLD}", lock(_OLD)),
             ("main, no pin: as it is", None, None, None, [], f" {_GIT}", lock(None)),
             ("main, a branch pin: as it is", "rc/x", None, None, [], f"{_GIT}@rc/x", lock("rc/x")),
             ("main, a clone on a tag: as it is", _OLD, "main", clone, [], clone["reinstall_cmd"], None),
             ("main, a short commit pin: moved", "aaaaaaa", None, None, [], f"{_GIT}@master", lock("master")),
             ("a tag pin, update.channel main in config: moved", _OLD, "main", None, [], f"{_GIT}@master",
              lock("master"))]
    for label, rev, channel, kind, argv, ends, lock_url in cases:
        saved = _pinned(rev, channel=channel, kind=kind)
        try:
            code, out, _err = _capture(update_cli.cmd_update, ["--check", *argv])
            runs = _runs(out)
            ctx.check(f"{label}: got {code} {runs!r}",
                      code == 10 and runs.endswith(ends) and (lock_url is None or lock_url in runs))
        finally:
            _unpin(*saved)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
