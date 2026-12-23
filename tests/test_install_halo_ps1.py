"""tests.test_install_halo_ps1 -- Halo 2.0.2 round 6: scripts/install-halo.ps1
(the Windows counterpart to install-halo.sh) stays syntactically valid
PowerShell, and its `-DryRun` mode genuinely never installs/uninstalls/clones
anything. Runs real PowerShell (`pwsh` preferred, `powershell` as a
fallback) -- skipped outright where neither exists (any non-Windows CI box
with no PowerShell Core installed).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent
SCRIPT = REPO_DIR / "scripts" / "install-halo.ps1"


def _require_powershell() -> str:
    for exe in ("pwsh", "powershell"):
        found = shutil.which(exe)
        if found:
            return exe
    raise SkipTest("no pwsh/powershell on PATH")


# 3.6.0.40: a dry run takes about 2 s. On a hosted Windows runner one did not end within the old 60 s (94.5 s in all),
# and the failure showed nothing the script had printed, so which step stalled is not known. The 34 s after the limit
# say a program the script had started held the test's output pipe: on Windows the test waits for every holder of its
# pipe after it stops the script. So the script writes to files here (no program can hold the test), the bound for
# "it does not end" is 180 s, a run that does not end is stopped with the programs it started, and the failure names
# those programs and shows what the script had printed by then; a run that ends but takes longer than SLOW_S passes
# with a note and its last lines.
DRY_RUN_LIMIT_S = 180.0
SLOW_S = 30.0


def _read(f) -> str:
    import locale
    f.seek(0)
    return f.read().decode(locale.getpreferredencoding(False), "replace").replace("\r\n", "\n")


def _started_by(pid: int) -> str:
    """The programs `pid` started that still run, one line each ('' when none)."""
    try:
        if sys.platform == "win32":
            cmd = ["powershell", "-NoProfile", "-Command", f"Get-CimInstance Win32_Process -Filter 'ParentProcessId="
                   f"{int(pid)}' | ForEach-Object {{ '{{0}} {{1}}' -f $_.ProcessId, $_.CommandLine }}"]
            rows = subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.splitlines()
        else:
            listing = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,args="], capture_output=True, text=True,
                                     timeout=60).stdout.splitlines()
            rows = []
            for line in listing:
                parts = line.split(None, 2)  # pid, parent pid, command line
                if len(parts) >= 2 and parts[1] == str(int(pid)):
                    rows.append(" ".join([parts[0]] + parts[2:]))
        return " | ".join(x.strip()[:200] for x in rows if x.strip())
    except Exception as exc:  # the listing is for the failure's words only
        return f"(not known: {exc})"


def _stop_all(proc) -> None:
    """The script and every program it started (the test's own child, by its process id)."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=60)
        else:
            import os
            import signal
            os.killpg(proc.pid, signal.SIGKILL)  # started in a session of its own
    except Exception:
        pass
    try:
        proc.kill()
        proc.wait(timeout=60)
    except Exception:
        pass


def _dry_run(ctx: Ctx, exe: str, *args: str, env=None):
    """The script run with `args`, its output written to files, within DRY_RUN_LIMIT_S; when it does not end, a failed
    check that names the programs it had started and says what it had printed so far."""
    import time
    argv = [exe, "-NoProfile", "-File", str(SCRIPT), *args]
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        t0 = time.monotonic()
        proc = subprocess.Popen(argv, stdout=out, stderr=err, env=env, start_new_session=sys.platform != "win32")
        try:
            code = proc.wait(timeout=DRY_RUN_LIMIT_S)
        except subprocess.TimeoutExpired:
            running = _started_by(proc.pid)
            _stop_all(proc)
            ctx.check(f"the dry run {list(args)} ends within {DRY_RUN_LIMIT_S:.0f} s; after "
                      f"{time.monotonic() - t0:.1f} s the programs it had started were [{running}], and it had printed "
                      f"stdout={_read(out)[-1500:]!r} stderr={_read(err)[-600:]!r}", False)
        took = time.monotonic() - t0
        result = subprocess.CompletedProcess(argv, code, _read(out), _read(err))
    if took > SLOW_S:
        tail = [x for x in result.stdout.splitlines() if x.strip()][-6:]
        print(f"  note: the dry run {list(args)} took {took:.1f} s (about 2 s is usual); its last lines: {tail!r}")
    return result


test, TESTS = new_registry()


@test
def test_install_halo_ps1_exists(ctx: Ctx):
    ctx.check(f"scripts/install-halo.ps1 exists, got {SCRIPT}", SCRIPT.is_file())


@test
def test_install_halo_ps1_parses_as_a_scriptblock(ctx: Ctx):
    """The brief's own check: `[scriptblock]::Create((Get-Content -Raw
    ...))` -- parses the file without running a single line of it."""
    exe = _require_powershell()
    # A single-quoted PowerShell string literal -- '' escapes a literal '
    # inside one, so a path containing a quote is still one argument.
    ps_literal = "'" + str(SCRIPT).replace("'", "''") + "'"
    command = f"[scriptblock]::Create((Get-Content -Raw -Path {ps_literal})) | Out-Null; Write-Host 'PARSE OK'"
    result = subprocess.run([exe, "-NoProfile", "-Command", command],
                             capture_output=True, text=True, timeout=30)
    ctx.check(f"{exe} parses the script with exit 0, got {result.returncode} "
              f"stdout={result.stdout!r} stderr={result.stderr!r}",
              result.returncode == 0 and "PARSE OK" in result.stdout)


@test
def test_install_halo_ps1_dry_run_no_clone_prints_commands_and_exits_0(ctx: Ctx):
    exe = _require_powershell()
    result = _dry_run(ctx, exe, "-NoClone", "-DryRun")
    out = result.stdout
    ctx.check(f"exits 0, got {result.returncode} stdout={out!r} stderr={result.stderr!r}", result.returncode == 0)
    ctx.check(f"prints the install command as a dry run, got {out!r}",
              "DRY RUN:" in out and "uv tool install --reinstall git+" in out)
    ctx.check(f"never claims to have actually verified an install, got {out!r}",
              "DRY RUN: would check halo is on PATH" in out)


@test
def test_install_halo_ps1_dry_run_clone_path_never_touches_the_filesystem(ctx: Ctx):
    exe = _require_powershell()
    scratch = Path(tempfile.mkdtemp(prefix="install-halo-ps1-dry-run-"))
    clone_dir = scratch / "Halo-Harness-clone-target"
    result = _dry_run(ctx, exe, "-DryRun", "-CloneDir", str(clone_dir))
    out = result.stdout
    ctx.check(f"exits 0, got {result.returncode} stdout={out!r} stderr={result.stderr!r}", result.returncode == 0)
    ctx.check(f"prints the git clone command as a dry run, got {out!r}",
              "DRY RUN:" in out and "git clone" in out and str(clone_dir) in out)
    ctx.check(f"the clone directory was never actually created, got exists={clone_dir.exists()}",
              not clone_dir.exists())


@test
def test_install_halo_ps1_installs_uv_without_letting_it_edit_the_user_path(ctx: Ctx):
    """3.6.0.33 (the fault seen on Linux, with the Linux script, in a home made from nothing; the Windows script was
    given the same switch by reading, it was not run): with no uv on the machine, uv's own installer edits the user
    PATH without asking, though this script says it asks first. uv's installer is run with every name the pinned
    install.ps1 reads to leave the user PATH alone (UV_NO_MODIFY_PATH, INSTALLER_NO_MODIFY_PATH), each set to 1.
    Rewritten to the truth (R2-S9, R2-N2): under the documented `irm ... | iex` this script runs in the person's own
    session, so the value each name had before is PUT BACK afterwards (it was removed). The wrapper (WithoutPathEdits)
    is run here in real PowerShell with a stand-in for uv's installer (a Python child that prints what it was given):
    never uv's installer itself. Red on 6dfbdb93: there is no wrapper; one name; the person's value was removed."""
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.find('Say "uv not found: installing it')
    end = text.find("uv still not on PATH", start)
    block = text[start:end] if start >= 0 and end > start else ""
    ctx.check("the block that installs uv is found", bool(block) and "install.ps1 | iex" in block)
    ctx.check(f"uv's installer runs inside the wrapper, and no name is removed outright, got {block!r}",
              "WithoutPathEdits { powershell -ExecutionPolicy ByPass -Command \"irm https://astral.sh/uv/" in block
              and "Remove-Item Env:UV_NO_MODIFY_PATH" not in text and "Remove-Item Env:INSTALLER_NO_MODIFY_PATH" not in text)
    at = text.find("function WithoutPathEdits")
    fn = text[at:text.find("\n}\n", at) + 3] if at >= 0 else ""
    ctx.check("the wrapper is found", fn.startswith("function WithoutPathEdits") and fn.endswith("}\n"))
    if sys.platform != "win32" and not shutil.which("pwsh"):
        raise SkipTest("no PowerShell to run the wrapper in")
    exe = _require_powershell()
    scratch = Path(tempfile.mkdtemp(prefix="install-halo-ps1-path-"))
    try:
        child = f"& '{sys.executable}' -c \"import os; print('child', *(os.environ.get(n, '-') for n in " \
                f"('UV_NO_MODIFY_PATH', 'INSTALLER_NO_MODIFY_PATH')))\""
        show = "Write-Output ('after ' + $(if ($null -eq $env:UV_NO_MODIFY_PATH) {'-'} else {$env:UV_NO_MODIFY_PATH}) + ' ' + " \
               "$(if ($null -eq $env:INSTALLER_NO_MODIFY_PATH) {'-'} else {$env:INSTALLER_NO_MODIFY_PATH}))"
        probe = scratch / "probe.ps1"
        probe.write_text("$env:UV_NO_MODIFY_PATH = 'mine'\nRemove-Item Env:INSTALLER_NO_MODIFY_PATH -ErrorAction "
                         f"SilentlyContinue\n{fn}\nWithoutPathEdits {{ {child} }}\n{show}\n"
                         f"try {{ WithoutPathEdits {{ throw 'the installer failed' }} }} catch {{ }}\n{show}\n", encoding="utf-8")
        r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(probe)], capture_output=True,
                           text=True, timeout=120)
        lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
        ctx.check(f"uv's installer is given both names as 1; the person's own value is put back and an unset name stays "
                  f"unset, also when the installer fails, got {lines} {r.stderr[-400:]!r}",
                  lines == ["child 1 1", "after mine -", "after mine -"])
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


@test
def test_install_halo_ps1_stops_while_halo_runs_from_the_tool_environment(ctx: Ctx):
    """3.6.0.0 fix package update-install: the installer is also the repair line for a 3.5.0.1 Windows install, and
    `uv tool install --reinstall` meets a locked python.exe while any halo (a session, 3.5's detached Studio, the LAN
    host) runs from the tool environment it replaces. The installer names it and stops before it installs; under
    -DryRun it says it would. A process whose command line names `<uv tool dir>\\halo-harness\\` stands in for it
    (UV_TOOL_DIR points `uv tool dir` at a scratch folder, so nothing real is looked at or touched)."""
    if sys.platform != "win32":
        raise SkipTest("the Windows installer's process check")
    exe = _require_powershell()
    if not shutil.which("uv"):
        raise SkipTest("no uv on PATH")
    scratch = Path(tempfile.mkdtemp(prefix="install-halo-ps1-running-"))
    env_dir = scratch / "tools" / "halo-harness" / "Scripts"
    env_dir.mkdir(parents=True)
    import os
    # 3.6.0.40: the stand-in outlives the dry run's bound (it is stopped below); the dry run as the two above
    stand_in = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(300)", str(env_dir / "halo.exe")])
    try:
        env = dict(os.environ, UV_TOOL_DIR=str(scratch / "tools"))
        result = _dry_run(ctx, exe, "-NoClone", "-DryRun", env=env)
    finally:
        stand_in.kill()
        stand_in.wait(timeout=10)
    out = result.stdout
    ctx.check(f"names the running halo by pid, got {out!r}",
              "Halo is running from the environment this install replaces" in out and f"pid {stand_in.pid}" in out)
    ctx.check(f"says what to close first, got {out!r}", "halo studio --stop" in out and "halo host stop" in out)
    ctx.check(f"-DryRun still exits 0, got {result.returncode} stderr={result.stderr!r}", result.returncode == 0)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
