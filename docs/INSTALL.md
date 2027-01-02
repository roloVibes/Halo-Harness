# Install

Read this when you install, upgrade or update Halo.

One install, one command, then `halo` works from any directory -- the same
way `claude` does once it's on PATH. This page is the short version;
[docs/harness/INSTALL.md](harness/INSTALL.md) is the exhaustive one (PEP
668 detail, an offline work-box recipe, per-terminal notes, reproducible
installs via `requirements.lock`).

**Upgrading from a pre-2.0 install (1.0.1)?** The plain install commands
below work as-is, whether or not the 1.0.1 tool is still installed under
its old name -- see "Upgrading from a pre-2.0 install" below for why, and
for the (still recommended, just no longer required) old-tool uninstall
step.

## One line per platform

Prerequisite everywhere: Python 3.10+. [`uv`](https://docs.astral.sh/uv/getting-started/installation/)
is recommended but optional -- every command below has a plain-`pip`
alternative that needs no `uv` at all.

### Fresh install, nothing downloaded yet (Linux / macOS)

```sh
curl -fsSL https://raw.githubusercontent.com/roloVibes/Halo-Harness/v3.6.0.51/scripts/install-halo.sh | bash
```

`scripts/install-halo.sh` checks for Python 3.10+, installs `uv` if it is
missing, offers to uninstall an old pre-2.0 install (uv, pipx or pip) so
it can never run by mistake, clones to `~/Halo-Harness` (or fetches an
existing clone), checks out the newest `vX.Y.Z` tag (or `--ref <tag|branch|commit>`) and prints the tag and
commit, runs `uv tool install --reinstall --constraints requirements.lock .` (exact dependency versions;
a constraints file pins versions only -- uv does not compare its hashes on install, CI does with `pip install
--require-hashes`), checks PATH, verifies that
`halo` is the installed command, and finishes with `halo doctor`. Options:
`--yes` (no questions), `--no-modify-path` (see below), `--ref <tag>` (default: the newest tag), `--no-clone` (install straight from GitHub at that ref),
`--dry-run` (print every command it would run -- installs, uninstalls,
clone/pull -- without running any of them; never prompts), `HALO_CLONE_
DIR=/some/dir`. Then `cd ~ && halo init`. The sections below are the same
steps by hand.

**Shell startup file.** When `~/.local/bin` is not already on your PATH, the
installer offers to run `uv tool update-shell`, which appends a PATH line to
your shell startup file (`~/.bashrc`, `~/.zshrc`, ...; on Windows it changes the
user PATH). It asks first (auto-yes under `--yes`), lets uv print the file it
changed, and `--dry-run` only prints the command. With no terminal to ask in,
`install-halo.sh` takes the answer as no: nothing is edited and the line to add
yourself is printed. Pass `--no-modify-path`
(`-NoModifyPath` on Windows) or set `HALO_NO_MODIFY_PATH=1` to leave your startup
files alone and add `export PATH="$HOME/.local/bin:$PATH"` yourself.

### From a clone (recommended -- this is also how you get `git pull` updates)

```sh
git clone https://github.com/roloVibes/Halo-Harness.git
cd Halo-Harness
uv tool install --reinstall .
```

`--reinstall` works whether or not `halo` is already installed, so it is
the ONE command you run both the first time and every later time -- see
"After every `git pull`" below.

> **Windows: nothing of halo may be running for a hand-run reinstall.** A
> `halo` session, a `halo studio` server, a `--bg` run, the supervisor or a
> `halo proxy` keeps `halo.exe` open, and `uv tool install --reinstall`
> then fails with `failed to remove directory
> '...\uv\tools\halo-harness\Scripts': Access is denied` AFTER it has
> already emptied the old environment, which leaves `halo` printing
> `ModuleNotFoundError: No module named 'halo_harness'`. Run the same
> command again once they are gone; it rebuilds cleanly. `halo update`
> does this for you (3.2.2.0): it stops every other process of this
> install first and says what it stopped (`--keep-running` names them and
> installs nothing instead).

No `uv`? `pipx install --force -e .` is the alternative (`pip install
--user -e .` works too) -- `halo`'s own distribution installs exactly one
executable, `halo` itself, so none of these ever touch a separate,
already-installed 1.0.1 tool (see the upgrade note above).
**Kali
2024.x+/Debian trixie+ enable PEP 668**, so a bare `pip install --user`
refuses with `error: externally-managed-environment` on system Python;
`uv tool install`/`pipx install` both sidestep it entirely (they install
into an isolated environment, never system/apt Python), which is why
they're listed first.

### Directly from GitHub (no clone at all)

```sh
uv tool install git+https://github.com/roloVibes/Halo-Harness --constraints https://raw.githubusercontent.com/roloVibes/Halo-Harness/master/requirements.lock
```

The constraints file pins the dependency versions to the repository's
`requirements.lock` (without it, the latest versions resolve; uv does not
check the lock's hashes). 3.4.1.2: `install-halo.sh --no-clone` / `install-halo.ps1 -NoClone` and `halo update` fetch
the lock first and install nothing when they cannot, saying how to install without it on purpose. Nothing to `cd` into first -- good for a box that only ever needs to RUN
`halo`, never to `git pull` it. You cannot update this install with `git
pull` (there is no local clone); re-run the same command to pick up a new
release instead.

### Windows

```powershell
irm https://raw.githubusercontent.com/roloVibes/Halo-Harness/v3.6.0.51/scripts/install-halo.ps1 -OutFile $env:TEMP\install-halo.ps1; if ($?) { powershell -ExecutionPolicy ByPass -File $env:TEMP\install-halo.ps1 }
```

Type it in PowerShell, not in `cmd` (`irm`, `$env:TEMP` and `$?` are PowerShell's). It saves the installer to your
temp folder and, when that download succeeded, runs the file in a new Windows PowerShell; an option goes before the
closing brace (`... -File $env:TEMP\install-halo.ps1 -Yes }`).
Since 3.6.0.48 the line runs nothing when the download fails (no network, a proxy): `irm` prints its error and the
part in braces is skipped. The line this page gave from 3.6.0.45 to 3.6.0.47 had no such check: its part after `;`
ran an `install-halo.ps1` that was already in your temp folder, such as the one an earlier run saved. The line does
not look at what was downloaded: a file the address answered with is run as it is.

Up to 3.6.0.44 this page gave another line, which piped the installer into `iex` inside a new PowerShell
(`powershell -ExecutionPolicy ByPass -c "irm .../install-halo.ps1 | iex"`). On 2026-12-26 Microsoft Defender stopped
that line on the PC the releases are checked on: its log names the threat `Trojan:Win32/Commando.B!ml` and, as the
threat's place, the line's own command line, not the installer's file (the same file since 3.6.0.41). The line
printed PowerShell's `Unexpected attribute 'CmdletBinding'` and nothing was installed. If an older page's line ends so
for you, use the line above; [KNOWN-LIMITS.md](KNOWN-LIMITS.md) says what was run with it.

Mirrors `install-halo.sh` exactly: installs `uv` if missing, offers to
uninstall an old pre-2.0 install (uv, pipx or pip), clones to
`%USERPROFILE%\Halo-Harness` (or fetches an existing clone), checks out the newest tag, runs `uv tool
install --reinstall --constraints requirements.lock .`, checks PATH, and finishes with `halo doctor`.
Same options too: `-Yes`, `-Ref <tag>`, `-NoClone`, `-DryRun`, `-CloneDir <path>`. By
hand, from PowerShell:

```powershell
git clone https://github.com/roloVibes/Halo-Harness.git
cd Halo-Harness
uv tool install --reinstall .
cd ~
halo init
```

## Then: cd anywhere, type `halo`

```sh
cd ~                 # or /tmp, or any other project directory at all
halo init            # one time: opens Studio on Setup -- providers, local models, model, permission mode, theme, checks
halo                 # full-screen TUI -- reads THIS directory's CLAUDE.md, rules, settings, .mcp.json
```

The first thing after install: `halo init` opens Halo Studio on its **Setup** section (3.3.0.0), one page of
forms you fill in any order, each with its own Save; it writes keys to the env file and the rest to
`~/.halo/config.json`, the files the terminal wizard writes. Over SSH, on a box with no `DISPLAY`, or with
`HALO_NO_BROWSER=1`, it prints Setup's URL with the port-forward line and runs the terminal wizard instead;
`halo init --terminal` asks for the terminal wizard anywhere. That wizard has Back/Skip/Next buttons and never
exits to the console between steps. `halo setup team` reopens Setup on its Team block later (`--terminal`: the
terminal screen).

That's the whole point of installing it: `halo`, once on PATH, is a real
console script, not a script that only works from inside this checkout --
run it from your home directory, `/tmp`, or any project, and it reads
*that* directory's `CLAUDE.md` chain, `.claude/rules`, project/local
settings, `.mcp.json`, skills, commands and agents, exactly the way
`claude` does, plus the user-level files under `~/.claude` as always.
`halo doctor`'s "command on PATH" check (and `init`'s own summary line)
names which copy of `halo` you're actually running and says so plainly
when it ISN'T the installed one -- see docs/harness/INSTALL.md's own
"Verify" section.

## The clone directory is for `git pull` only

Once installed, the checkout you cloned has exactly one job left: pulling
future updates. It is never needed again to RUN `halo` -- there is no
"run it from inside the checkout" mode you're supposed to use day to day
(`bin/halo`/`bin/halo.cmd` inside it are a fallback for a box with no
install done yet at all, not the normal path).

### After every `git pull`

```sh
cd /path/to/Halo-Harness   # back in the clone, for this one step only
git pull
uv tool install --reinstall .      # or: pipx install --force -e .
cd ~                                # done -- back to running `halo` from anywhere
```

A clone the installer made sits on a detached tag, where `git pull` cannot
work ("You are not currently on a branch"). Move it with `git fetch --tags
--force origin && git checkout --detach <tag>` (or `origin/master`) instead
of `git pull`, then run the same reinstall -- or just use `halo update`, which
does exactly that.

The exact same reinstall command as the first install, every time --
`halo doctor`/`halo init`'s PATH check names this command for your box if
you ever forget and the installed copy drifts out of date. On Windows,
close every other `halo` (sessions, `halo studio`, `halo proxy`) before
this step, or use `halo update`, which checks for them.

## Update

```sh
halo update            # or /update inside halo
```

`halo update --check` prints installed vs. available and the exact
command for however `halo` was installed, then (unless `--check`) runs
it and reports the before/after commit by re-running `halo --version`.
The manual command, per install kind: `uv tool install --reinstall
<spec>` (uv tool), `pipx install --force <spec>` (pipx), `python -m pip
install --upgrade <spec>` (pip), `git pull` then the same reinstall
(editable checkout), or plain `git pull` (bare checkout on PYTHONPATH). A
checkout left on a detached tag by the installer uses `git fetch --tags --force
origin && git checkout --detach <tag>` in place of `git pull`. Every reinstall
keeps the dependency versions pinned to `requirements.lock` (`--constraints`;
pip and pipx get a copy without its hashes: pip cannot check hashes for a git
or folder install and refuses the whole install when a constraint has them).
On the stable channel a plain `halo update` moves a `git+https` install pinned
at a tag to the newest tag. On the main channel it moves an install pinned at a
release tag or a commit to the branch on offer (3.6.0.39). After it installs a newer version its last lines are that version's summary;
`halo whatsnew` (or `/whatsnew`) shows what it changed, from the changelog the package ships (3.3.16.2).

**Going back to an older release:** `halo update --to v<version>` installs that release (Halo first checks that
the release has a `checksums.txt` file, without comparing that file with what it installs; Halo's other programs of
this install are stopped, and the version that answers is checked). It aims an
install from git (uv, pipx, pip) and a clone the installer left on a tag; on a clone on a branch, an install from an
archive or a folder, or a plain source directory it says so and installs nothing (3.6.0.39). On 3.6.0.38 and earlier
it installs nothing while Halo takes the installed version for the newest release:
[KNOWN-LIMITS.md](KNOWN-LIMITS.md#installing-and-systems) has the ways round it.

**If `halo update` stops at `invalid peer certificate: UnknownIssuer`** (an install older than 3.3.16.0):
uv checks TLS against its own bundled roots, not the system store, so a network that re-signs
traffic, or a CA that only the system store has, fails the check, and the old updater could not
retry. 3.3.16.0 fixed the updater and both installers (they retry on the system store and say
so), but an older install cannot update itself past it. This line repairs it once, on every uv
version (`UV_SYSTEM_CERTS` is uv 0.11's name, `UV_NATIVE_TLS` the one before it):

```sh
UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1 uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness
```

```powershell
$env:UV_SYSTEM_CERTS='1'; $env:UV_NATIVE_TLS='1'; uv tool install --reinstall git+https://github.com/roloVibes/Halo-Harness
```

Append `@v<version>` to pin a release. Running the installer one-liner again does the same.
[Troubleshooting](TROUBLESHOOTING.md#halo-update-stops-at-invalid-peer-certificate-unknownissuer)
has the entry by its error text.

**From 3.5.0.1, once.** On Windows, do not run `halo update` in a shell to leave 3.5.0.1: its updater
runs the reinstall from inside the running halo, which holds the files it replaces, and can leave the
tool environment without the package. Type `/update` in a session instead: it hands the install to a
script that runs after that halo has exited. Or close every Halo window, run `halo studio --stop`
(3.5 leaves a Studio running on its own), and run the repair line; the Windows installer does the same
and stops, naming the process, while a halo still runs from the environment it replaces:

```powershell
uv tool install --reinstall --constraints https://raw.githubusercontent.com/roloVibes/Halo-Harness/v3.6.0.0/requirements.lock "git+https://github.com/roloVibes/Halo-Harness@v3.6.0.0"
```

On every platform, if you turned on `halo host install`, run `halo host stop` before the update:
3.5.0.1's updater does not see the LAN host, so on Windows it holds the files and on macOS and Linux it
keeps running the old code. The unit starts it again at your next login (or `halo host serve`). From
3.6.0.0 on, `halo update` sees the host, a Studio and every other halo process, and stops them itself.

**Windows note:** the install can't be replaced while any halo process
still has it open. `halo update` stops them before it installs (3.2.2.0):
the Studio, background runs, schedule fires, other halo sessions and the
supervisor (started again on the new version afterwards), one line each;
`--keep-running` names each one and the command that stops it and installs
nothing; `--force` installs without stopping anything (scripts). `/update`
inside the TUI quits halo and the update runs after it exits: a detached
updater (`cmd.exe /c` on Windows, `sh` elsewhere) waits for halo to end,
stops what lingers, runs the reinstall and `halo --version`, all appended
to `~/.halo/update.log`; `halo --continue` then picks the session up
again.

## Uninstall

```sh
uv tool uninstall halo-harness      # or: pipx uninstall halo-harness
                                     # or: pip uninstall halo-harness
rm -rf ~/.halo                      # optional -- state, sessions, cached catalogs
```

A clone made for `git pull` (not needed to RUN `halo`, see above) can
just be deleted too.

## Upgrading from a pre-2.0 install (1.0.1)

`halo` is a rename, not a fresh product -- 1.0.1's installed console
script still carries the previous project's name. As of 2.0.1, `halo`'s
own distribution ships exactly one executable (`halo` itself, never a
second entry under the old name), so installing it never aborts or
conflicts with a still-installed 1.0.1 tool. Uninstalling the old tool
first is still recommended, so the stale command can't run by mistake --
`halo doctor` WARNs if one is still on PATH and prints the exact
uninstall command for whatever it finds. See
[docs/harness/INSTALL.md's "Upgrading from a pre-2.0 install"](harness/INSTALL.md#upgrading-from-a-pre-20-install-101)
for the uninstall command per installer and what happens to the old
state directory (renamed to `~/.halo`, no link left behind, so the
separate 1.0.1 install must not be run again afterward).

## Verify

```sh
halo --version          # halo 2.0.1
halo doctor              # read-only environment check -- every WARN/MISSING line names its own fix
```

**On an Apple Silicon Mac**, once the install above is verified, see
[docs/MAC.md](MAC.md) for a full quick-start covering the Mac's own
Ollama daemon and the optional, experimental `mlx` extra
(its install line is in MAC.md) (`hf:mlx/<org>/<repo>`, round 5f) -- off by
default and only installable on macOS/arm64 in the first place.

**To talk to a session, and for speech-to-text and text-to-speech on this machine** (3.3.9.0), the engines and the
audio are an optional extra: `uv tool install --reinstall --constraints https://raw.githubusercontent.com/roloVibes/Halo-Harness/master/requirements.lock "halo-harness[voice] @ git+https://github.com/roloVibes/Halo-Harness"` (faster-whisper, kokoro-onnx,
onnxruntime, numpy, soundfile, and sounddevice for the microphone and the speaker). On Linux (Kali included)
sounddevice needs PortAudio from the system: `sudo apt install libportaudio2`. Without the extra the catalog,
downloads, `halo voice devices` and `halo voice stats` work, and `halo voice`, `/voice on` and `serve` print that one
line; `halo doctor --voice` says which you have, and `halo voice devices` lists the microphones and speakers. See
[docs/VOICE.md](VOICE.md).

**For local models (Ollama, Hugging Face) and the OpenAI API**, see [docs/LOCAL-MODELS.md](LOCAL-MODELS.md) for
the end-to-end guide once `halo` itself is installed.

See the [README](../README.md) for the 10-minute walkthrough and
[docs/harness/INSTALL.md](harness/INSTALL.md) for everything this page
doesn't cover: offline/work-box installs, Windows detail, PATH
troubleshooting, and per-terminal notes for the TUI.
