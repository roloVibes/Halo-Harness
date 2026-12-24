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


def _function(text: str, name: str) -> str:
    """`function <name> ...` up to its closing brace alone on a line, as the script writes it ('' when not there)."""
    at = text.find(f"\nfunction {name}")
    end = text.find("\n}\n", at) if at >= 0 else -1
    return text[at + 1:end + 3] if at >= 0 and end > at else ""


# 3.6.0.41: step 5 (the PATH step) run on its own in a child PowerShell. The stand-ins print what Say, Run and
# Read-Host were given (Run runs nothing), and StoredPaths gives each case's user PATH and machine PATH, so no registry
# is read and nothing is run or changed.
_STEP5_STANDINS = r"""
$ErrorActionPreference = "Continue"
function Say($msg) { Write-Host "SAY: $msg" }
function Run { Write-Host ("RAN: " + ($args -join ' ')) }
function StoredPaths { $script:Stored }
"""
_READ_HOST_STANDIN = 'function Read-Host([string]$Prompt) { Write-Host "ASKED: $Prompt"; return $script:Answer }\n'
# Before the cases: ~\.local\bin on this process's PATH, as step 2 leaves it once it has installed uv (the condition
# the gate met). Each case: the switches, the answer typed, the stored PATHs (user, machine).
_STEP5_CASES = r"""
$H = "$HOME\.local\bin"
Write-Host "LOCALBIN: $H"
$env:PATH = "$H;$env:PATH"
$env:HALO_TEST_HOME = $HOME
$other = 'C:\example\tools;C:\example\more'
$cases = [ordered]@{
%s
}
foreach ($name in $cases.Keys) {
    $c = $cases[$name]
    $script:Yes = [bool]$c.Yes; $script:DryRun = [bool]$c.DryRun; $script:NoModifyPath = [bool]$c.NoModifyPath
    if ($c.EnvNoModify) { $env:HALO_NO_MODIFY_PATH = '1' }
    else { Remove-Item Env:HALO_NO_MODIFY_PATH -ErrorAction SilentlyContinue }
    $script:Answer = $c.Answer; $script:Stored = $c.Stored
    Write-Host "CASE $name"
    Step5
    Write-Host ("FIRST: " + ($env:PATH -split ';')[0])
    Write-Host "END $name"
}
"""


def _run_step5(exe: str, text: str, scratch: Path, cases_ps: str, *, read_host_standin: bool, extra=()):
    """Step 5 of `text` with the stand-ins, each case of `cases_ps` in turn, in `exe` with a scratch home and no
    terminal (stdin is empty); (exit code, ~\\.local\\bin as the child spelled it, {case: what it printed}, stderr)."""
    import os
    import re
    start = text.find("\n# 5. PATH for the uv tools directory")
    end = text.find("\n# 6. Verify", start)
    block = text[start:end] if start >= 0 and end > start else ""
    parts = [_function(text, "Confirm"), _function(text, "PathListsHave"), block]
    if not all(parts):
        missing = [n for n, p in zip(("Confirm", "PathListsHave", "step 5"), parts) if not p]
        return None, "", {}, f"not found in the script: {missing}"
    probe = scratch / "step5.ps1"
    probe.write_text(_STEP5_STANDINS + (_READ_HOST_STANDIN if read_host_standin else "") + parts[0] + "\n" + parts[1]
                     + "\nfunction Step5 {\n" + block + "\n}\n" + _STEP5_CASES % cases_ps, encoding="utf-8")
    home = scratch / "home"
    home.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.upper() != "HALO_NO_MODIFY_PATH"}
    env.update(USERPROFILE=str(home), HOME=str(home))
    r = subprocess.run([exe, "-NoProfile", *extra, "-ExecutionPolicy", "Bypass", "-File", str(probe)],
                       capture_output=True, text=True, timeout=120, env=env, stdin=subprocess.DEVNULL)
    out = r.stdout.replace("\r\n", "\n")
    local_bin = next((x[len("LOCALBIN: "):].strip() for x in out.splitlines() if x.startswith("LOCALBIN: ")), "")
    seen = {m.group(1): m.group(2) for m in re.finditer(r"^CASE ([^\n]+)\n(.*?)^END \1$", out, re.M | re.S)}
    return r.returncode, local_bin, seen, r.stderr


@test
def test_install_halo_ps1_path_step_goes_by_the_path_a_new_window_gets(ctx: Ctx):
    """3.6.0.41 (the gate's Part 5 on v3.6.0.40, Windows from nothing in a scratch profile): step 5 decided "already on
    your PATH" from this process's PATH, which step 2 had just given ~\\.local\\bin, so it asked nothing, printed no
    line, and a new PowerShell did not find halo. It decides by the user PATH and the machine PATH as stored now (read
    only; a case and a trailing backslash do not count, %NAME% is expanded for the comparison). When the folder is on
    neither: it asks, -Yes is a yes, a no or no answer edits nothing and prints the line to add it, -NoModifyPath and
    HALO_NO_MODIFY_PATH=1 leave it and print the line, -DryRun prints the command. The step runs in real PowerShell
    with stand-ins (above); the last part runs the real Read-Host in Windows PowerShell with no terminal to answer in.
    Red on 7218b4c6: there is no PathListsHave, and the step reads $env:PATH."""
    text = SCRIPT.read_text(encoding="utf-8")
    stored = _function(text, "StoredPaths")
    ctx.check(f"the stored PATHs are read with GetEnvironmentVariable, user and machine, got {stored!r}",
              '[Environment]::GetEnvironmentVariable("Path", "User")' in stored
              and '[Environment]::GetEnvironmentVariable("Path", "Machine")' in stored)
    import re
    writes = re.findall(r"SetEnvironmentVariable\([^)]*\b(?:User|Machine)\b|Set-ItemProperty|New-ItemProperty|\bsetx\b"
                        r"|\breg(?:\.exe)? add\b|HKCU:|HKLM:", text, re.I)
    ctx.check(f"the script itself never writes the user PATH or the machine PATH (uv tool update-shell does, when the "
              f"answer is yes), got {writes}", not writes)
    on_path = [x.strip() for x in text.splitlines() if x.strip().startswith("$OnPath =")]
    ctx.check(f"the decision reads the stored PATHs, never $env:PATH, got {on_path}",
              on_path == ["$OnPath = PathListsHave $LocalBin (StoredPaths)"])
    if sys.platform != "win32" and not shutil.which("pwsh"):
        raise SkipTest("no PowerShell to run the step in")
    exe = _require_powershell()
    scratch = Path(tempfile.mkdtemp(prefix="install-halo-ps1-step5-"))
    try:
        cases = "\n".join((
            "'no' = @{ Answer = 'n'; Stored = @($other, $other) }",
            "'no answer' = @{ Answer = $null; Stored = @($other, $null) }",
            "'yes' = @{ Answer = 'y'; Stored = @($other, $other) }",
            "'-Yes' = @{ Yes = $true; Stored = @($other, $other) }",
            "'-NoModifyPath' = @{ NoModifyPath = $true; Answer = 'y'; Stored = @($other, $other) }",
            "'HALO_NO_MODIFY_PATH=1' = @{ EnvNoModify = $true; Answer = 'y'; Stored = @($other, $other) }",
            "'-DryRun' = @{ DryRun = $true; Answer = 'y'; Stored = @($other, $other) }",
            "'on the user PATH' = @{ Answer = 'y'; Stored = @(\"$other;$($H.ToUpper())\\\", $other) }",
            "'on the machine PATH' = @{ Answer = 'y'; Stored = @($null, \"%HALO_TEST_HOME%\\.local\\bin;$other\") }",
            "'near misses' = @{ Answer = 'n'; Stored = @(\"$H-old;$H\\sub\", ($H -replace '\\\\bin$', '')) }",
        ))
        code, local_bin, seen, err = _run_step5(exe, text, scratch, cases, read_host_standin=True)
        ctx.check(f"the step runs, every case ends, got exit {code}, cases {sorted(seen)}, stderr {err[-600:]!r}",
                  code == 0 and local_bin.endswith(".local\\bin") and len(seen) == 10)
        ask = f"Add {local_bin} to your user PATH (uv tool update-shell edits it)? [y/N]"
        line = '$env:PATH = "$HOME\\.local\\bin;$env:PATH"'
        # case: (asked, uv tool update-shell run, the lines to add it printed, "already on" said)
        expect = {"no": (True, False, True, False), "no answer": (True, False, True, False),
                  "yes": (True, True, False, False), "-Yes": (False, True, False, False),
                  "-NoModifyPath": (False, False, True, False), "HALO_NO_MODIFY_PATH=1": (False, False, True, False),
                  "-DryRun": (False, False, True, False), "on the user PATH": (False, False, False, True),
                  "on the machine PATH": (False, False, False, True), "near misses": (True, False, True, False)}
        for name, (asked, ran, told, already) in expect.items():
            got = seen.get(name, "")
            now = (f"ASKED: {ask}" in got, "RAN: uv tool update-shell" in got,
                   f"{local_bin} is not on your user PATH or the machine PATH" in got and line in got,
                   f"SAY: {local_bin} is already on your user PATH or the machine PATH; nothing to edit" in got)
            ctx.check(f"{name}: (asked, run, the line printed, already on) is {(asked, ran, told, already)}, got {now} "
                      f"from {got!r}", now == (asked, ran, told, already))
            ctx.check(f"{name}: ~\\.local\\bin stays first on this process's PATH for the later steps, got {got!r}",
                      f"FIRST: {local_bin}\n" in got)
        for name in ("-NoModifyPath", "HALO_NO_MODIFY_PATH=1"):
            ctx.check(f"{name} says it leaves the user PATH alone, got {seen.get(name, '')!r}",
                      "SAY: Not editing the user PATH (-NoModifyPath)" in seen.get(name, ""))
        ctx.check(f"-DryRun prints the question and the command, got {seen.get('-DryRun', '')!r}",
                  f"DRY RUN: would ask: {ask}" in seen.get("-DryRun", "")
                  and "DRY RUN: uv tool update-shell   (only if you answer yes)" in seen.get("-DryRun", ""))
        if sys.platform != "win32" or not shutil.which("powershell"):
            return  # the documented line's own host (Windows PowerShell) is not here; the cases above stand
        for extra in ((), ("-NonInteractive",)):  # no terminal: stdin is empty; or a host that may not ask at all
            code, local_bin, seen, err = _run_step5("powershell", text, scratch,
                                                    "'no terminal' = @{ Stored = @($other, $other) }",
                                                    read_host_standin=False, extra=extra)
            got = seen.get("no terminal", "")
            ctx.check(f"no terminal {list(extra)}: the answer is no, nothing is run, the line is printed, got exit "
                      f"{code} {got!r} {err[-400:]!r}",
                      code == 0 and "RAN:" not in got and line in got and "already on" not in got
                      and f"{local_bin} is not on your user PATH or the machine PATH" in got)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


@test
def test_install_halo_ps1_dry_run_asks_though_this_process_has_the_folder(ctx: Ctx):
    """3.6.0.41: the whole script, as a dry run in Windows PowerShell (the host of the documented line), in a scratch
    home whose ~\\.local\\bin is on this process's PATH (as step 2 leaves it) and, being new, on neither stored PATH:
    it asks and prints the line to add it, never "already on your PATH" (7218b4c6 said that). The stored PATHs are
    only read; UV_TOOL_DIR points uv at a scratch folder."""
    if sys.platform != "win32" or not shutil.which("powershell"):
        raise SkipTest("the user PATH and the machine PATH are Windows' own")
    import os
    scratch = Path(tempfile.mkdtemp(prefix="install-halo-ps1-new-window-"))
    try:
        home = scratch / "home"
        local_bin = home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        (scratch / "tools").mkdir()
        env = {k: v for k, v in os.environ.items() if k.upper() != "HALO_NO_MODIFY_PATH"}
        env.update(USERPROFILE=str(home), HOME=str(home), UV_TOOL_DIR=str(scratch / "tools"),
                   PATH=str(local_bin) + os.pathsep + os.environ.get("PATH", ""))
        result = _dry_run(ctx, "powershell", "-NoClone", "-DryRun", env=env)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    out = result.stdout
    ctx.check(f"exits 0, got {result.returncode} stderr={result.stderr[-600:]!r}", result.returncode == 0)
    ctx.check(f"it asks before it changes the user PATH, got {out[-1500:]!r}",
              f"DRY RUN: would ask: Add {local_bin} to your user PATH (uv tool update-shell edits it)? [y/N]" in out
              and "DRY RUN: uv tool update-shell   (only if you answer yes)" in out)
    ctx.check(f"it prints the line to add it, got {out[-1500:]!r}",
              f"{local_bin} is not on your user PATH or the machine PATH" in out
              and '$env:PATH = "$HOME\\.local\\bin;$env:PATH"' in out)
    ctx.check(f"it never says the folder is already on the PATH, got {out[-1500:]!r}", "is already on your" not in out)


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
