#!/usr/bin/env bash
# install-halo.sh -- install Halo Harness (the successor of the pre-2.0
# tool) on Linux or macOS and make sure an old pre-2.0 install can never
# shadow it.
#
#   bash install-halo.sh            # clone to ~/Halo-Harness, check out the LATEST TAG, install, verify
#   bash install-halo.sh --ref v2.0.7   # a specific tag (or a branch / commit); --ref master tracks master
#   bash install-halo.sh --yes      # no questions (uninstalls an old pre-2.0 tool)
#   bash install-halo.sh --no-clone # install straight from GitHub, no clone
#   bash install-halo.sh --no-modify-path   # never edit a shell startup file (or HALO_NO_MODIFY_PATH=1)
#   bash install-halo.sh --dry-run  # print every command this script would
#                                    # run (installs, uninstalls, clone/pull),
#                                    # never actually runs them -- no network,
#                                    # no filesystem change, never prompts
#   HALO_CLONE_DIR=~/src/Halo-Harness bash install-halo.sh
#
# The default is the newest vX.Y.Z tag of the repository, never a moving branch;
# the script prints the tag and the commit it installs. With a clone, the
# dependencies are pinned to requirements.lock (exact versions: it is a
# constraints file, so uv pins versions but does not compare its hashes; CI
# installs it with --require-hashes).
#
# Step 5 may run `uv tool update-shell`, which appends a PATH line to your shell
# startup file (~/.bashrc, ~/.zshrc, ...). It asks first (auto-yes under --yes),
# lets uv print the file it changed, and is skipped with --no-modify-path or
# HALO_NO_MODIFY_PATH=1, or when ~/.local/bin is already on your PATH.
#
# Needs: git, curl, Python 3.10+. Installs uv if it is missing.
set -euo pipefail

# The previous project's tool name, built from parts so this script never
# spells it out (2.0.5 round 2d: the old name is off the front pages).
OLD_TOOL="rolo""-claude"

REPO_URL="https://github.com/roloVibes/Halo-Harness.git"
UV_INSTALLER_VERSION="0.11.14"   # the uv bootstrap is version-pinned, never "latest"
CLONE_DIR="${HALO_CLONE_DIR:-$HOME/Halo-Harness}"
YES=0
NO_CLONE=0
DRY_RUN=0
NO_MODIFY_PATH="${HALO_NO_MODIFY_PATH:-0}"
PATH_AT_START="$PATH"
REF=""
NEXT_IS_REF=0
for a in "$@"; do
  if [ "$NEXT_IS_REF" = 1 ]; then REF="$a"; NEXT_IS_REF=0; continue; fi
  case "$a" in
    --yes|-y) YES=1 ;;
    --no-clone) NO_CLONE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    --no-modify-path) NO_MODIFY_PATH=1 ;;
    --dir=*) CLONE_DIR="${a#--dir=}" ;;
    --ref=*) REF="${a#--ref=}" ;;
    --ref) NEXT_IS_REF=1 ;;
    -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
    *) echo "unknown option: $a"; exit 2 ;;
  esac
done

if [ "$NEXT_IS_REF" = 1 ]; then
  echo "--ref needs a value (a tag such as v2.0.7, a branch, or a commit)"; exit 2
fi

say() { printf '\n==> %s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }
# W3b: every REAL action (never a read-only detection) goes through run()
# in --dry-run mode -- prints the exact argv instead of executing it. Only
# for plain argv commands; a step with shell operators of its own (a pipe,
# a subshell, `&&`) gets its own explicit dry-run branch instead, right
# below each one.
run() {
  if [ "$DRY_RUN" = 1 ]; then printf 'DRY RUN: %s\n' "$*"; else "$@"; fi
}
# uv checks TLS against its own bundled roots; behind a proxy that re-signs traffic (or a box whose CA is only in the
# system store) it stops at "invalid peer certificate" where git and curl go through. A failed install is run once
# more on the system's store: UV_SYSTEM_CERTS is uv 0.11's name, UV_NATIVE_TLS the one before it.
uv_install() {
  uv tool install "$@" && return 0
  say "The install failed. Trying once more with the system's certificate store"
  UV_SYSTEM_CERTS=1 UV_NATIVE_TLS=1 uv tool install "$@"
}
confirm() {
  [ "$YES" = 1 ] && return 0
  if [ "$DRY_RUN" = 1 ]; then
    printf 'DRY RUN: would ask: %s [y/N]\n' "$1"
    return 1
  fi
  local r
  # the question is read from the terminal; with no terminal (a pipe with nothing behind it, a job) the answer is
  # no, and nothing is printed as an error (3.6.0.33: it used to end with "/dev/tty: No such device or address")
  { : </dev/tty; } 2>/dev/null || return 1
  read -r -p "$1 [y/N] " r </dev/tty || return 1
  [[ "$r" =~ ^[Yy] ]]
}

# 1. Python 3.10+ (detection only -- real either way, --dry-run still needs
#    the real answer to decide whether it would even proceed).
#    HALO_PYTHON names the one to use (a Mac's /usr/bin/python3 is often 3.9);
#    otherwise the names bin/halo tries, in its order. The one chosen is the
#    one uv builds Halo's environment from (`--python`). With none new enough
#    and none named, uv downloads Python 3.12 itself. A named one that is too
#    old is refused; the refusal says which pythons it looked at and what each is.
PY=""
LOOKED=""
if [ -n "${HALO_PYTHON:-}" ]; then set -- "$HALO_PYTHON"
else set -- python3 python python3.14 python3.13 python3.12 python3.11 python3.10; fi
for c in "$@"; do
  if have "$c"; then
    LOOKED="${LOOKED}  $(command -v "$c"): $("$c" --version 2>&1 | head -n 1)
"
    if "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
      PY="$c"; break
    fi
  elif [ -n "${HALO_PYTHON:-}" ]; then
    LOOKED="${LOOKED}  $c: not found
"
  fi
done
if [ -n "$PY" ]; then
  UV_PY="$(command -v "$PY")"
  case "$UV_PY" in /*) ;; */*) UV_PY="$PWD/$UV_PY" ;; esac
  say "Python: $UV_PY ($("$PY" --version 2>&1))"
elif [ -n "${HALO_PYTHON:-}" ]; then
  echo "Python 3.10 or newer is required. Looked at:"
  printf '%s' "$LOOKED"
  echo "Name a Python 3.10 or newer with HALO_PYTHON=/path/to/python3, or unset HALO_PYTHON to let uv download one, and run this again."
  exit 1
else
  UV_PY="3.12"
  say "No Python 3.10 or newer found. Looked at:"
  printf '%s' "${LOOKED:-  python3, python, python3.14 .. python3.10: none found
}"
  echo "uv will download Python ${UV_PY} for Halo's own environment (or name one with HALO_PYTHON=/path/to/python3)."
fi

# 2. uv (isolated tool installs; sidesteps PEP 668 on Kali/Debian)
if ! have uv; then
  if [ "$DRY_RUN" = 1 ]; then
    say "DRY RUN: uv not found -- would install it: curl -LsSf https://astral.sh/uv/${UV_INSTALLER_VERSION}/install.sh | UV_NO_MODIFY_PATH=1 sh"
  else
    say "uv not found: installing it from https://astral.sh/uv"
    # 3.6.0.33: uv's own installer is told not to edit any shell startup file (its own switch; the second name is
    # the one older installers read). Left to itself it added PATH lines to ~/.profile and ~/.zshrc without asking,
    # also under --no-modify-path. The one change to a startup file is step 5's below, which asks first.
    curl -LsSf https://astral.sh/uv/${UV_INSTALLER_VERSION}/install.sh | UV_NO_MODIFY_PATH=1 INSTALLER_NO_MODIFY_PATH=1 sh
    export PATH="$HOME/.local/bin:$PATH"
    have uv || { echo "uv still not on PATH; open a new shell and re-run."; exit 1; }
  fi
else
  say "uv: $(uv --version)"
fi

# 3. Remove the old pre-2.0 tool so it can never run by mistake.
#    (halo migrates the old state directory to ~/.halo by itself on first
#    run.)
if uv tool list 2>/dev/null | grep -q "^${OLD_TOOL} "; then
  say "Old pre-2.0 uv tool found"
  if confirm "Uninstall it (recommended)?"; then run uv tool uninstall "$OLD_TOOL"; fi
fi
if have pipx && pipx list 2>/dev/null | grep -q "package ${OLD_TOOL}"; then
  say "Old pre-2.0 pipx install found"
  if confirm "Uninstall it (recommended)?"; then run pipx uninstall "$OLD_TOOL"; fi
fi
if [ -n "$PY" ] && "$PY" -m pip show "$OLD_TOOL" >/dev/null 2>&1; then
  say "Old pre-2.0 pip install found"
  if confirm "Uninstall it (recommended)?"; then run "$PY" -m pip uninstall -y "$OLD_TOOL"; fi
fi

# 3b. Which version: --ref, else the newest vX.Y.Z tag -- never a moving branch.
#     Prints the tag and the commit that gets installed.
REF_SHA=""
RAW_URL="https://raw.githubusercontent.com/roloVibes/Halo-Harness"
resolve_ref() {
  local tags out
  if [ "$DRY_RUN" = 1 ]; then
    if [ -z "$REF" ]; then
      printf 'DRY RUN: git ls-remote --tags %s   (the newest vX.Y.Z tag becomes the install ref)\n' "$REPO_URL"
      REF="<latest-tag>"
    else
      printf 'DRY RUN: would install ref %s (git ls-remote %s resolves its commit)\n' "$REF" "$REPO_URL"
    fi
    return 0
  fi
  if [ -z "$REF" ]; then
    tags="$(git ls-remote --tags "$REPO_URL")" || { echo "Could not list the tags of $REPO_URL (network?). Re-run with --ref <tag>."; exit 1; }
    REF="$(printf '%s\n' "$tags" | sed -n 's#^[0-9a-f]*[[:space:]]refs/tags/\(v[0-9][0-9.]*\)$#\1#p' | sort -V | tail -n1)"
    [ -n "$REF" ] || { echo "No vX.Y.Z tag found at $REPO_URL. Re-run with --ref <ref>."; exit 1; }
  fi
  if printf '%s' "$REF" | grep -Eq '^[0-9a-f]{40}$'; then
    REF_SHA="$REF"
  else
    out="$(git ls-remote "$REPO_URL" "refs/tags/$REF" "refs/tags/$REF^{}" "refs/heads/$REF" 2>/dev/null || true)"
    REF_SHA="$(printf '%s\n' "$out" | { grep -F '^{}' || cat; } | awk 'NR==1{print $1}')"
  fi
  say "Installing ${REF} (commit ${REF_SHA:-resolved after checkout})"
}
resolve_ref

# 4. Install halo (2.0.1+ ships exactly one executable: halo)
if [ "$NO_CLONE" = 1 ]; then
  say "Installing halo straight from GitHub at $REF"
  if [ "$DRY_RUN" = 1 ]; then run uv tool install --reinstall --constraints "${RAW_URL}/${REF}/requirements.lock" "git+${REPO_URL%.git}@${REF}" --python "$UV_PY"
  else  # 3.4.1.2 (PACKS-10): the lock is fetched first and checked; without it nothing is installed (fails closed)
    LOCK="$(mktemp -d)/requirements.lock"
    if ! curl -fsSL "${RAW_URL}/${REF}/requirements.lock" -o "$LOCK" || ! grep -q -- '--hash=sha256:' "$LOCK"; then
      echo "Could not fetch requirements.lock for ${REF} (${RAW_URL}/${REF}/requirements.lock), so nothing was installed. Try again, install from a clone (drop --no-clone), or install without the pin on purpose: uv tool install --reinstall git+${REPO_URL%.git}@${REF}"
      exit 1
    fi
    uv_install --reinstall --constraints "$LOCK" "git+${REPO_URL%.git}@${REF}" --python "$UV_PY"; fi
else
  if [ -d "$CLONE_DIR/.git" ]; then
    say "Updating the clone at $CLONE_DIR"
    if [ "$DRY_RUN" = 1 ]; then printf 'DRY RUN: git -C %s fetch --tags --force origin\n' "$CLONE_DIR"
    else git -C "$CLONE_DIR" fetch --tags --force origin; fi
  else
    say "Cloning to $CLONE_DIR"
    if [ "$DRY_RUN" = 1 ]; then printf 'DRY RUN: git clone %s %s\n' "$REPO_URL" "$CLONE_DIR"
    else git clone "$REPO_URL" "$CLONE_DIR"; fi
  fi
  if [ "$DRY_RUN" = 1 ]; then
    printf 'DRY RUN: git -C %s checkout --detach %s\n' "$CLONE_DIR" "$REF"
  else
    target="$REF"
    git -C "$CLONE_DIR" rev-parse --verify -q "refs/remotes/origin/$REF^{commit}" >/dev/null 2>&1 && target="origin/$REF"
    git -C "$CLONE_DIR" checkout --detach "$target"
    say "Checked out $REF at commit $(git -C "$CLONE_DIR" rev-parse HEAD)"
  fi
  say "Installing halo from the clone (dependencies pinned by requirements.lock)"
  if [ "$DRY_RUN" = 1 ]; then printf 'DRY RUN: (cd %s && uv tool install --reinstall --constraints requirements.lock . --python %s)\n' "$CLONE_DIR" "$UV_PY"
  else [ -f "$CLONE_DIR/requirements.lock" ] || { echo "No requirements.lock in $CLONE_DIR at ${REF}, so nothing was installed (pick a newer --ref)."; exit 1; }
    (cd "$CLONE_DIR" && uv_install --reinstall --constraints requirements.lock . --python "$UV_PY"); fi
fi

# 5. PATH for the uv tools directory. `uv tool update-shell` edits a shell
#    startup file, so it is asked first (auto-yes under --yes), uv's own
#    "Updated configuration file: ..." line stays visible, and --dry-run
#    prints it instead of running it.
case ":$PATH_AT_START:" in *":$HOME/.local/bin:"*) ON_PATH=1 ;; *) ON_PATH=0 ;; esac
PATH_EDITED=0
if [ "$NO_MODIFY_PATH" = 1 ]; then
  say "Not editing any shell startup file (--no-modify-path)"
elif [ "$ON_PATH" = 1 ]; then
  say "~/.local/bin is already on your PATH; no shell startup file needs editing"
elif confirm "Add ~/.local/bin to PATH in your shell startup file (uv edits ~/.bashrc, ~/.zshrc, ...)?"; then
  run uv tool update-shell || true
  PATH_EDITED=1
elif [ "$DRY_RUN" = 1 ]; then
  printf 'DRY RUN: uv tool update-shell   (only if you answer yes)
'
fi
export PATH="$HOME/.local/bin:$PATH"
if [ "$ON_PATH" = 0 ] && [ "$PATH_EDITED" = 0 ]; then
  echo 'Add this to your shell rc, then open a new shell:  export PATH="$HOME/.local/bin:$PATH"'
fi

# 6. Verify: halo first on PATH, no pre-2.0 tool left anywhere on PATH
say "Verify"
if [ "$DRY_RUN" = 1 ]; then
  echo "DRY RUN: would check halo is on PATH, warn about a lingering pre-2.0 tool, then run: halo doctor"
else
  if ! have halo; then
    echo "halo is not on PATH yet: open a new shell (uv tools live in ~/.local/bin) and run: halo doctor"
    exit 1
  fi
  echo "halo: $(command -v halo)  ($(halo --version))"
  if have "$OLD_TOOL"; then
    echo "WARNING: an old pre-2.0 tool is still on PATH at $(command -v "$OLD_TOOL")."
    echo "         Remove it so it cannot run by mistake (halo doctor names the exact command)."
  fi
  halo doctor || true
fi

say "Done. Next:"
echo "  cd ~ && halo init      # pick a provider (Databricks at work, OpenRouter at home), then a live pong"
echo "  halo                   # the TUI, from any directory"
if [ "$NO_CLONE" = 0 ]; then
  echo "Updates later:  re-run this installer (it installs the newest tag), or: bash install-halo.sh --ref <tag>"
else
  echo "Updates later:  re-run this installer, or: uv tool install --reinstall git+${REPO_URL%.git}@<tag>"
fi
