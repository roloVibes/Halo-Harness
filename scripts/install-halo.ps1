#!/usr/bin/env pwsh
# install-halo.ps1 -- install Halo Harness (the successor of the pre-2.0
# tool) on Windows and make sure an old pre-2.0 install can never shadow
# it. Mirrors scripts/install-halo.sh (same steps, same flags, same spirit).
#
#   powershell -ExecutionPolicy ByPass -File install-halo.ps1   # clone, check out the LATEST TAG, install
#   .\install-halo.ps1 -Ref v2.0.7  # a specific tag (or branch / commit); -Ref master tracks master
#   .\install-halo.ps1 -Yes          # no questions (uninstalls an old pre-2.0 tool)
#   .\install-halo.ps1 -NoClone      # install straight from GitHub, no clone
#   .\install-halo.ps1 -NoModifyPath   # never edit the user PATH (or $env:HALO_NO_MODIFY_PATH=1)
#   .\install-halo.ps1 -DryRun       # print every command this script would
#                                     # run (installs, uninstalls, clone/pull),
#                                     # never actually runs them -- no network,
#                                     # no filesystem change, never prompts
#   .\install-halo.ps1 -CloneDir C:\src\Halo-Harness
#
# The default is the newest vX.Y.Z tag of the repository, never a moving branch;
# the script prints the tag and the commit it installs. With a clone, the
# dependencies are pinned to requirements.lock (exact versions: it is a
# constraints file, so uv pins versions but does not compare its hashes; CI
# installs it with --require-hashes).
#
# Step 5 may run `uv tool update-shell`, which adds ~\.local\bin to your user PATH.
# It asks first (auto-yes under -Yes), lets uv print what it changed, and is
# skipped with -NoModifyPath or HALO_NO_MODIFY_PATH=1, or when ~\.local\bin is
# already on your user PATH or the machine PATH (the PATH a new window starts
# with). -DryRun prints it instead of running it. When the folder is on neither
# and it is not run (the answer is not yes, or -NoModifyPath), the lines to add
# it yourself are printed.
#
# Needs: git, Python 3.10+. Installs uv if it is missing.
[CmdletBinding()]
param(
    [switch]$Yes,
    [switch]$NoClone,
    [switch]$DryRun,
    [switch]$NoModifyPath,
    [string]$Ref = "",
    [string]$CloneDir = $(if ($env:HALO_CLONE_DIR) { $env:HALO_CLONE_DIR } else { "$HOME\Halo-Harness" })
)

# The previous project's tool name, built from parts so this script never
# spells it out (2.0.5 round 2d: the old name is off the front pages).
$OldTool = "rolo" + "-claude"

$RepoUrl = "https://github.com/roloVibes/Halo-Harness.git"
$RepoUrlNoGit = "https://github.com/roloVibes/Halo-Harness"
$RawUrl = "https://raw.githubusercontent.com/roloVibes/Halo-Harness"
$UvInstallerVersion = "0.11.14"   # the uv bootstrap is version-pinned, never "latest"
# Deliberately NOT "Stop": several steps below call a native .exe (pip,
# git, uv) whose normal, non-fatal stderr chatter (progress output, a
# "not found" warning on a routine existence check) would otherwise be
# promoted into a script-ending exception. Every step that must actually
# stop the script on failure checks $LASTEXITCODE itself instead.
$ErrorActionPreference = "Continue"

function Say($msg) { Write-Host "`n==> $msg" }
function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

# Every REAL action (never a read-only detection) goes through Run -- prints
# the exact command instead of executing it under -DryRun. Only for plain
# argv-shaped external commands; a step with its own control flow (clone-or-
# pull, the uv self-installer) gets its own explicit dry-run branch instead.
function Run {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$CommandParts)
    if ($DryRun) { Write-Host "DRY RUN: $($CommandParts -join ' ')" }
    else { & $CommandParts[0] @($CommandParts[1..($CommandParts.Length - 1)]) }
}

# uv checks TLS against its own bundled roots; behind a proxy that re-signs traffic it stops at "invalid peer
# certificate" where git goes through. A failed install is run once more on the system's certificate store:
# UV_SYSTEM_CERTS is uv 0.11's name, UV_NATIVE_TLS the one before it.
function UvInstall {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$InstallArgs)
    if ($DryRun) { Write-Host "DRY RUN: uv tool install $($InstallArgs -join ' ')"; return }
    uv tool install @InstallArgs
    if ($LASTEXITCODE -eq 0) { return }
    Say "The install failed. Trying once more with the system's certificate store"
    $env:UV_SYSTEM_CERTS = "1"; $env:UV_NATIVE_TLS = "1"
    try { uv tool install @InstallArgs }
    finally { Remove-Item Env:UV_SYSTEM_CERTS, Env:UV_NATIVE_TLS -ErrorAction SilentlyContinue }
}

# uv's own installer (the pinned install.ps1) leaves the user PATH alone when UV_NO_MODIFY_PATH or
# INSTALLER_NO_MODIFY_PATH is set: both are set for its run. Under `irm ... | iex` this script runs in your own session,
# so the value each had before is put back afterwards (an unset one stays unset), also when the installer fails.
function WithoutPathEdits([scriptblock]$Run) {
    $was = @{}
    foreach ($n in @("UV_NO_MODIFY_PATH", "INSTALLER_NO_MODIFY_PATH")) {
        $was[$n] = [Environment]::GetEnvironmentVariable($n, "Process")
        [Environment]::SetEnvironmentVariable($n, "1", "Process")
    }
    try { & $Run }
    finally {
        foreach ($n in $was.Keys) {
            # A name that was unset is REMOVED again: handing a null back through SetEnvironmentVariable gives an empty
            # text, and PowerShell 7.5 and later keep that as a set, empty value.
            if ($null -eq $was[$n]) { Remove-Item "Env:$n" -ErrorAction SilentlyContinue }
            else { Set-Item "Env:$n" $was[$n] }
        }
    }
}

function Confirm($prompt) {
    if ($Yes) { return $true }
    if ($DryRun) { Write-Host "DRY RUN: would ask: $prompt [y/N]"; return $false }
    $r = Read-Host "$prompt [y/N]"
    return $r -match '^[Yy]'
}

# 3.6.0.41: the PATH a NEW window starts with: the user PATH and the machine PATH as stored (only read here). Not
# $env:PATH, which step 2 changes once it has installed uv (and a shell may carry a PATH of its own): read from it,
# step 5 said "already on your PATH", asked nothing and printed no line, and a new window did not find halo.
function StoredPaths {
    @([Environment]::GetEnvironmentVariable("Path", "User"), [Environment]::GetEnvironmentVariable("Path", "Machine"))
}

# Whether $Dir is an entry of one of the ;-separated $Lists: case and a trailing \ do not count, and %NAME% in an
# entry (a stored PATH is REG_EXPAND_SZ) is expanded for the comparison only.
function PathListsHave([string]$Dir, [object[]]$Lists) {
    $norm = { param($p) [Environment]::ExpandEnvironmentVariables("$p").Trim().Replace('/', '\').TrimEnd('\') }
    $want = & $norm $Dir
    foreach ($entry in @($Lists | ForEach-Object { "$_" -split ';' })) {
        $e = & $norm $entry
        if ($e -and [string]::Equals($e, $want, [StringComparison]::OrdinalIgnoreCase)) { return $true }
    }
    return $false
}

# 1. Python 3.10+ (detection only -- real either way, -DryRun still needs the
#    real answer to decide whether it would even proceed).
$PyCmd = $null
foreach ($c in @("py", "python", "python3")) {
    if (Have $c) {
        $ok = & $c -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $PyCmd = $c; break }
    }
}
if (-not $PyCmd) {
    Write-Host "Python 3.10 or newer is required (check: python --version)."
    exit 1
}
Say "Python: $(& $PyCmd --version)"

# 2. uv (isolated tool installs)
if (-not (Have "uv")) {
    if ($DryRun) {
        Say "DRY RUN: uv not found -- would install it: irm https://astral.sh/uv/$UvInstallerVersion/install.ps1 | iex"
    } else {
        Say "uv not found: installing it from https://astral.sh/uv"
        # 3.6.0.33: uv's own installer is told not to change the user PATH (its own switches, WithoutPathEdits above).
        # By its text, left to itself it adds its folder to the user PATH without asking, also under -NoModifyPath.
        # The one change is step 5's below, which asks first.
        WithoutPathEdits { powershell -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/$UvInstallerVersion/install.ps1 | iex" }
        $env:PATH = "$HOME\.local\bin;$env:PATH"
        if (-not (Have "uv")) { Write-Host "uv still not on PATH; open a new terminal and re-run."; exit 1 }
    }
} else {
    Say "uv: $(uv --version)"
}

# 2b. A halo running from the tool environment this install replaces (a session, a Studio, the LAN host) holds its
#     python.exe, and the reinstall stops halfway (3.5.0.1 left a Studio running on its own). Read-only check; it
#     stops here before anything changes, and -DryRun says it would.
if ((Have "uv") -and ($env:OS -eq "Windows_NT")) {
    $ToolEnv = (Join-Path (uv tool dir 2>$null | Select-Object -First 1) "halo-harness").ToLower() + "\"
    $HaloExe = (Join-Path (uv tool dir --bin 2>$null | Select-Object -First 1) "halo.exe").ToLower()
    $Running = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.ProcessId -ne $PID -and (("$($_.ExecutablePath)".ToLower() -eq $HaloExe) -or
            "$($_.ExecutablePath)".ToLower().StartsWith($ToolEnv) -or "$($_.CommandLine)".ToLower().Contains($ToolEnv)) })
    if ($Running.Count -gt 0) {
        $Pids = ($Running | ForEach-Object { "pid $($_.ProcessId)" }) -join ", "
        $Msg = "Halo is running from the environment this install replaces ($Pids): close every Halo window, run " +
               "``halo studio --stop`` (and ``halo host stop`` if this machine runs the LAN host), then run this again."
        if ($DryRun) { Write-Host "DRY RUN: would stop here: $Msg" } else { Write-Host $Msg; exit 1 }
    }
}

# 3. Remove the old pre-2.0 tool so it can never run by mistake.
#    (halo migrates the old state directory to ~/.halo by itself on first
#    run.)
if ((uv tool list 2>$null) -match "^$OldTool ") {
    Say "Old pre-2.0 uv tool found"
    if (Confirm "Uninstall it (recommended)?") { Run uv tool uninstall $OldTool }
}
if ((Have "pipx") -and ((pipx list 2>$null) -match "package $OldTool")) {
    Say "Old pre-2.0 pipx install found"
    if (Confirm "Uninstall it (recommended)?") { Run pipx uninstall $OldTool }
}
& $PyCmd -m pip show $OldTool 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    Say "Old pre-2.0 pip install found"
    if (Confirm "Uninstall it (recommended)?") { Run $PyCmd -m pip uninstall -y $OldTool }
}

# 3b. Which version: -Ref, else the newest vX.Y.Z tag -- never a moving branch.
#     Prints the tag and the commit that gets installed.
$RefSha = ""
function Resolve-Ref {
    if ($DryRun) {
        if (-not $script:Ref) {
            Write-Host "DRY RUN: git ls-remote --tags $RepoUrl   (the newest vX.Y.Z tag becomes the install ref)"
            $script:Ref = "<latest-tag>"
        } else {
            Write-Host "DRY RUN: would install ref $($script:Ref) (git ls-remote $RepoUrl resolves its commit)"
        }
        return
    }
    if (-not $script:Ref) {
        $tags = git ls-remote --tags $RepoUrl
        if ($LASTEXITCODE -ne 0 -or -not $tags) {
            Write-Host "Could not list the tags of $RepoUrl (network?). Re-run with -Ref <tag>."; exit 1
        }
        $names = @($tags | ForEach-Object { if ($_ -match 'refs/tags/(v[0-9][0-9.]*)$') { $Matches[1] } })
        if (-not $names) { Write-Host "No vX.Y.Z tag found at $RepoUrl. Re-run with -Ref <ref>."; exit 1 }
        $script:Ref = ($names | Sort-Object { [version]($_.Substring(1)) } | Select-Object -Last 1)
    }
    if ($script:Ref -match '^[0-9a-f]{40}$') {
        $script:RefSha = $script:Ref
    } else {
        $lines = @(git ls-remote $RepoUrl "refs/tags/$($script:Ref)" "refs/tags/$($script:Ref)^{}" "refs/heads/$($script:Ref)" 2>$null)
        $peeled = @($lines | Where-Object { $_ -like '*^{}' })
        $pick = if ($peeled.Count) { $peeled[0] } elseif ($lines.Count) { $lines[0] } else { "" }
        if ($pick) { $script:RefSha = ($pick -split '\s+')[0] }
    }
    $shown = if ($script:RefSha) { $script:RefSha } else { "resolved after checkout" }
    Say "Installing $($script:Ref) (commit $shown)"
}
Resolve-Ref

# 4. Install halo (2.0.1+ ships exactly one executable: halo)
if ($NoClone) {
    Say "Installing halo straight from GitHub at $Ref"
    $Lock = Join-Path ([IO.Path]::GetTempPath()) "halo-requirements-$PID.lock"  # 3.4.1.2 (PACKS-10): fetched first, or nothing installs
    if (-not $DryRun) { try { Invoke-WebRequest -UseBasicParsing "$RawUrl/$Ref/requirements.lock" -OutFile $Lock } catch { }
        if (-not ((Test-Path $Lock) -and (Select-String -Path $Lock -SimpleMatch '--hash=sha256:' -Quiet))) {
            Write-Host "Could not fetch requirements.lock for $Ref ($RawUrl/$Ref/requirements.lock), so nothing was installed. Try again, install from a clone (drop -NoClone), or install without the pin on purpose: uv tool install --reinstall git+$RepoUrlNoGit@$Ref"; exit 1 } }
    UvInstall --reinstall --constraints $(if ($DryRun) { "$RawUrl/$Ref/requirements.lock" } else { $Lock }) "git+$RepoUrlNoGit@$Ref"
} else {
    if (Test-Path (Join-Path $CloneDir ".git")) {
        Say "Updating the clone at $CloneDir"
        if ($DryRun) { Write-Host "DRY RUN: git -C $CloneDir fetch --tags --force origin" }
        else { git -C $CloneDir fetch --tags --force origin }
    } else {
        Say "Cloning to $CloneDir"
        if ($DryRun) { Write-Host "DRY RUN: git clone $RepoUrl $CloneDir" }
        else { git clone $RepoUrl $CloneDir }
    }
    if ($DryRun) {
        Write-Host "DRY RUN: git -C $CloneDir checkout --detach $Ref"
    } else {
        $target = $Ref
        git -C $CloneDir rev-parse --verify -q "refs/remotes/origin/$Ref^{commit}" *> $null
        if ($LASTEXITCODE -eq 0) { $target = "origin/$Ref" }
        git -C $CloneDir checkout --detach $target
        if ($LASTEXITCODE -ne 0) { Write-Host "Could not check out $Ref in $CloneDir."; exit 1 }
        Say "Checked out $Ref at commit $(git -C $CloneDir rev-parse HEAD)"
    }
    Say "Installing halo from the clone (dependencies pinned by requirements.lock)"
    if ($DryRun) { Write-Host "DRY RUN: (cd $CloneDir && uv tool install --reinstall --constraints requirements.lock .)" }
    else { Push-Location $CloneDir; try { UvInstall --reinstall --constraints requirements.lock . } finally { Pop-Location } }
}

# 5. PATH for the uv tools directory. `uv tool update-shell` changes the user
#    PATH, so it is asked first (auto-yes under -Yes), uv's own output stays
#    visible, and -DryRun prints it instead of running it. Whether it is
#    already on your PATH is read from the PATH a new window starts with
#    (StoredPaths), never from this process's own.
$LocalBin = "$HOME\.local\bin"
$OnPath = PathListsHave $LocalBin (StoredPaths)
$PathEdited = $false
if ($NoModifyPath -or $env:HALO_NO_MODIFY_PATH -eq "1") {
    Say "Not editing the user PATH (-NoModifyPath)"
} elseif ($OnPath) {
    Say "$LocalBin is already on your user PATH or the machine PATH; nothing to edit"
} elseif (Confirm "Add $LocalBin to your user PATH (uv tool update-shell edits it)?") {
    Run uv tool update-shell
    $PathEdited = $true
} elseif ($DryRun) {
    Write-Host "DRY RUN: uv tool update-shell   (only if you answer yes)"
}
$env:PATH = "$LocalBin;$env:PATH"
if (-not $OnPath -and -not $PathEdited) {
    Write-Host "$LocalBin is not on your user PATH or the machine PATH: a new terminal starts without it."
    Write-Host 'For one terminal:   $env:PATH = "$HOME\.local\bin;$env:PATH"'
    Write-Host "For every new one:  uv tool update-shell   (after the line above; it adds the folder to your user PATH)"
}

# 6. Verify: halo first on PATH, no pre-2.0 tool left anywhere on PATH
Say "Verify"
if ($DryRun) {
    Write-Host "DRY RUN: would check halo is on PATH, warn about a lingering pre-2.0 tool, then run: halo doctor"
} else {
    if (-not (Have "halo")) {
        Write-Host "halo is not on PATH yet: open a new terminal (uv tools live in %USERPROFILE%\.local\bin) and run: halo doctor"
        exit 1
    }
    $haloPath = (Get-Command halo).Source
    Write-Host "halo: $haloPath  ($(halo --version))"
    if (Have $OldTool) {
        $old = (Get-Command $OldTool).Source
        Write-Host "WARNING: an old pre-2.0 tool is still on PATH at $old."
        Write-Host "         Remove it so it cannot run by mistake (halo doctor names the exact command)."
    }
    try { halo doctor } catch {}
}

Say "Done. Next:"
Write-Host "  cd ~ ; halo init      # pick a provider (Databricks at work, OpenRouter at home), then a live pong"
Write-Host "  halo                  # the TUI, from any directory"
if (-not $NoClone) {
    Write-Host "Updates later:  re-run this installer (it installs the newest tag), or: .\install-halo.ps1 -Ref <tag>"
} else {
    Write-Host "Updates later:  re-run this installer, or: uv tool install --reinstall git+$RepoUrlNoGit@<tag>"
}
Write-Host "Or just:        halo update    (or /update inside halo)"
