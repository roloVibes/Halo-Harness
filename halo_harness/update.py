"""halo_harness.update -- Halo 2.0.2 round 6: what is installed (PEP 610
`direct_url.json` plus a live checkout's own git HEAD) and what is available
upstream (git ls-remote / GitHub API, cached 24h in `~/.halo/update-check.json`).
Read by `halo --version`, `halo doctor`'s "install" line, `halo update`
(`update_cli.py`), and `/update` (`tui/slash.py`). Every subprocess and HTTP
call goes through `run()`/`http_get_json()` below -- nothing else in this
module (or its callers) shells out or opens a socket directly, so a test can
fake both seams and never touch the real network or install anything.
"""

from __future__ import annotations

from halo_harness.selfexec import python_argv  # 3.6.0.0 R10: never the working folder's copy
import json
import os
import re
import shutil
from halo_harness import subprocess_safe as subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

REPO_URL = "https://github.com/roloVibes/Halo-Harness"
API_BASE = "https://api.github.com/repos/roloVibes/Halo-Harness"
DIST_NAME = "halo-harness"
DEFAULT_BRANCH = "master"
CACHE_TTL_S = 24 * 3600
# TUI -> cli.main: run_tui() returning this exact int means "the user chose
# Enter on /update's dialog" -- 3.2.2.0 R3: cli.main starts the detached
# updater (update_detached.py: it waits for this process to end, stops what
# lingers, reinstalls, logs to ~/.halo/update.log) and exits; the install
# never runs while any halo process (this one included) holds the venv.
RESTART_EXIT_CODE = 91

# Halo 2.0.2 round C: "update.cache_ttl_s default 3600 for the startup
# note" -- was 24*3600 before this round, applied to EVERY non-refresh
# caller (today, only the startup note is one -- see `latest_available`'s
# own docstring). The config knob's own fallback default, and (unchanged)
# what `tests/test_update.py` seeds a deliberately-expired cache entry
# relative to directly (`upd.CACHE_TTL_S`), so that test adapts to
# whatever this is set to with no edit of its own needed.
CACHE_TTL_S = 3600

CHECK_TIMEOUT_S = 5  # the update check's `git ls-remote`: its budget (3.6.0.17 Z1: then its whole tree ends)

_UNSET = object()
_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?$")  # v3.0.1 and v3.0.1.0 alike
RAW_BASE = "https://raw.githubusercontent.com/roloVibes/Halo-Harness"


def _quote_for_shell(path: str) -> str:
    """Double-quote a real filesystem path for a `shell=True` command on
    both cmd.exe and POSIX shells -- only when it needs it (a space), so
    every existing plain-URL spec (never has one) keeps printing exactly
    as before. Good enough for a checkout's own path (never has an
    embedded `"`)."""
    return f'"{path}"' if path and (" " in path or "\t" in path) else path


def run(cmd, *, stop: Optional[Callable[[], bool]] = None, **kwargs):
    """The one subprocess seam this module uses -- tests monkeypatch
    `halo_harness.update.run`, never `subprocess.run` directly.

    3.6.0.17 Z1: with `stop` (the update check's git, waiting on the network in
    the background of a session) the program runs as `_run_tree` does."""
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("timeout", 10)
    if stop is not None:
        return _run_tree(cmd, stop, **kwargs)
    return subprocess.run(cmd, **kwargs)


_SLICE_S = 0.1


def _run_tree(cmd, stop: Callable[[], bool], *, timeout, capture_output: bool = False, **kw):
    """3.6.0.17 Z1: `cmd` started through Halo's own spawn path (marked; in this process's Job on Windows), its own
    process group on POSIX. When `timeout` runs out, or the moment `stop()` answers True (this halo is closing), its
    whole tree ends -- the helper git starts for https included -- and TimeoutExpired is raised at once: never a wait
    on a pipe that helper holds (a hanging network kept a closed Halo and both git processes alive).
    3.6.0.17 Z2-2: a halo already leaving starts no program at all, and ANY exception out of the wait (a Ctrl+C on
    the main thread of `halo update --check`) ends the whole tree before it goes on."""
    if stop():
        raise subprocess.TimeoutExpired(cmd, timeout)
    if capture_output:
        kw["stdout"] = kw["stderr"] = subprocess.PIPE
    if os.name != "nt":
        kw["start_new_session"] = True  # it leads its own session and group: _end_tree ends the group, the helper too
    p = subprocess.Popen(cmd, **kw)
    end = time.monotonic() + float(timeout)
    try:
        while True:
            try:
                out, err = p.communicate(timeout=max(0.0, min(_SLICE_S, end - time.monotonic())))
                return subprocess.CompletedProcess(p.args, p.returncode, out, err)
            except subprocess.TimeoutExpired:
                pass
            if stop() or time.monotonic() >= end:
                break
    except BaseException:
        _end_tree(p)
        raise
    _end_tree(p)
    raise subprocess.TimeoutExpired(cmd, timeout)


def _end_tree(p) -> None:
    """3.6.0.17 Z2-2: the whole tree `_run_tree` started. POSIX: git leads its own session, so its pid is its group's
    id, and while the group has a member (git not yet reaped, or its helper) that id is no other's: the group ends
    directly (never through getpgid, which can fail on a leader that has already ended). Windows: taskkill /T /F of
    its tree, while this Popen still holds git's handle (its pid is not reused).
    3.6.0.17 Z4 (S3): the group only while this Popen has not reaped git (`returncode is None`, never `poll()`, which
    would reap it here): an unreaped git, alive or ended, still holds its pid, so its group id is no other process's;
    once reaped, that pid may be another process's, leading a group of its own, and nothing is signalled."""
    if os.name != "nt":
        if p.returncode is None:
            import signal
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
    else:
        from halo_harness import closing
        closing._signal_tree(p.pid, hard=True)
    try:
        p.kill()
        p.wait(1.0)
    except (OSError, subprocess.TimeoutExpired):
        pass


def http_get_json(url: str, *, timeout: float = 5.0) -> Optional[dict]:
    """The one network seam this module uses -- the GitHub REST API, no
    auth. Never raises; `None` on any failure (offline, rate-limited, a
    malformed body). Tests monkeypatch this, never urllib.

    Round 5e: `urlopen_tls` itself refuses this call under `network.offline`
    (github.com is never loopback/allow-listed) -- caught by the same
    blanket `except Exception` every other failure already was, so the
    update check keeps its pre-5e "just comes back None" contract; one
    DEBUG line names the reason instead of folding silently into "any
    failure"."""
    try:
        import urllib.request
        from halo_harness.providers.http import OfflineBlocked, urlopen_tls
        req = urllib.request.Request(url, headers={"User-Agent": "halo",
                                                     "Accept": "application/vnd.github+json"})
        with urlopen_tls(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except OfflineBlocked as e:
        import logging
        logging.getLogger("bridge").debug("update: skipping update check -- %s", e)
        return None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 1. What is installed
# ---------------------------------------------------------------------------

def _direct_url() -> Optional[dict]:
    try:
        import importlib.metadata as im
        text = im.distribution(DIST_NAME).read_text("direct_url.json")
    except Exception:
        return None
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _checkout_root_on_pythonpath() -> Optional[Path]:
    """The checkout this very source file lives in, when it looks like a
    real git repo -- true for a bare PYTHONPATH run (`bin/halo`'s own
    fallback, this repo's test suite) AND for most editable installs
    (their `__file__` already resolves straight back to the checkout);
    `installed_build`'s editable branch prefers direct_url.json's own
    checkout URL first and only falls back to this."""
    root = Path(__file__).resolve().parent.parent
    return root if (root / ".git").exists() else None


def _git_head(checkout: Path, run_fn) -> "tuple[Optional[str], Optional[str]]":
    commit = branch = None
    try:
        r = run_fn(["git", "rev-parse", "HEAD"], cwd=str(checkout),  # 3.4.1.1 (45): `--short` grew to 8 here; 7 always
                   capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            commit = r.stdout.strip()[:7] or None
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        r = run_fn(["git", "branch", "--show-current"], cwd=str(checkout),
                   capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            branch = r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return commit, branch


def _note_exact_tag(info: dict, run_fn) -> None:
    """A detached checkout (the installers' `--detach <tag>`) has no branch;
    the tag it sits on is its requested revision, so `default_channel`
    reads it as a stable-channel install."""
    if info.get("commit") and not info.get("branch"):
        from halo_harness.update_checkout import exact_tag
        info["requested_revision"] = exact_tag(info["checkout"], run_fn)


def _url_to_path(url: Optional[str]) -> Optional[Path]:
    if not url or not url.startswith("file:"):
        return None
    from urllib.parse import urlparse
    from urllib.request import url2pathname
    parsed = urlparse(url)
    path = url2pathname(parsed.path)
    return Path(path) if path else None


def installed_build(*, direct_url: "object" = _UNSET, run_fn=None) -> dict:
    """{"version", "commit", "requested_revision", "checkout", "branch",
    "editable"}. `commit`/`branch` are short/plain strings or None --
    None everywhere means "could not be determined", never a crash
    (`halo --version`/`doctor` must still print something). `commit` is
    always the short (7-char) form so it compares equal to
    `latest_available()`'s own commits."""
    from halo_harness import __version__
    run_fn = run_fn or run
    info = {"version": __version__, "commit": None, "requested_revision": None,
            "checkout": None, "branch": None, "editable": False}
    d = _direct_url() if direct_url is _UNSET else direct_url
    if d is None:
        checkout = _checkout_root_on_pythonpath()
        if checkout is not None:
            info["checkout"] = str(checkout)
            info["commit"], info["branch"] = _git_head(checkout, run_fn)
            _note_exact_tag(info, run_fn)
        return info
    vcs_info = d.get("vcs_info") if isinstance(d, dict) else None
    dir_info = d.get("dir_info") if isinstance(d, dict) else None
    if isinstance(vcs_info, dict) and vcs_info.get("vcs") == "git":
        commit = vcs_info.get("commit_id")
        info["commit"] = commit[:7] if commit else None
        info["requested_revision"] = vcs_info.get("requested_revision")
    elif isinstance(dir_info, dict):
        # Finding 16: BOTH installers' default (`uv tool install
        # --reinstall .`, no --editable) produce this same `dir_info`
        # shape with no "editable" key at all -- resolving checkout/
        # commit/branch must not depend on that key, or a plain (never
        # editable) checkout install always reports commit=None, which
        # made `halo update`/doctor treat it as "always behind" forever.
        info["editable"] = bool(dir_info.get("editable"))
        checkout = _url_to_path(d.get("url")) or _checkout_root_on_pythonpath()
        if checkout is not None:
            info["checkout"] = str(checkout)
            info["commit"], info["branch"] = _git_head(checkout, run_fn)
            _note_exact_tag(info, run_fn)
    return info


def format_version_line(build: dict) -> str:
    """`halo 2.0.2 (c93480d, master)` -- the branch/revision parenthetical
    only appears once the commit itself is known; branch falls back to the
    git-vcs install's own `requested_revision` when there is no live
    checkout to ask `git branch --show-current`, and is left off entirely
    when NEITHER is known (a `git+URL` install with no explicit ref asked
    for -- true of this very box's own real install)."""
    from halo_harness import __version__
    version = build.get("version") or __version__
    commit = build.get("commit")
    if not commit:
        return f"halo {version}"
    branch = build.get("branch") or build.get("requested_revision")
    return f"halo {version} ({commit}, {branch})" if branch else f"halo {version} ({commit})"


def _uv_tool_has(name: str, run_fn) -> bool:
    if not shutil.which("uv"):
        return False
    try:
        r = run_fn(["uv", "tool", "list"], capture_output=True, text=True, timeout=10)
        return r.returncode == 0 and name in (r.stdout or "")
    except (OSError, subprocess.SubprocessError):
        return False


def _pipx_has(name: str, run_fn) -> bool:
    if not shutil.which("pipx"):
        return False
    try:
        r = run_fn(["pipx", "list"], capture_output=True, text=True, timeout=10)
        return r.returncode == 0 and f"package {name}" in (r.stdout or "")
    except (OSError, subprocess.SubprocessError):
        return False


def _spec_from_direct_url(d: dict) -> str:
    """`<spec>` for a reinstall command, kept exactly as the box's own
    install would resolve it: `git+<url>[@<requested_revision>]` for a
    git-vcs install, else the plain checkout path it was installed from."""
    vcs_info = d.get("vcs_info") if isinstance(d, dict) else None
    url = d.get("url") if isinstance(d, dict) else None
    if isinstance(vcs_info, dict) and vcs_info.get("vcs") == "git":
        base = f"git+{url}" if url else f"git+{REPO_URL}"
        rev = vcs_info.get("requested_revision")
        return f"{base}@{rev}" if rev else base
    return url or REPO_URL


def constraints_url(ref: Optional[str]) -> str:
    """The hash-locked requirements.lock of `ref` on GitHub (a constraints
    file: it pins versions; uv does not compare its hashes on install)."""
    return f"{RAW_BASE}/{ref or DEFAULT_BRANCH}/requirements.lock"


def _constraints_for(path: str, spec_ref: Optional[str]) -> Optional[str]:
    """What to pass as the dependency pin: the checkout's own
    requirements.lock when `path` is a clone that has one, the raw GitHub
    URL of the same ref for a git+ spec, else nothing."""
    if path.startswith("git+"):
        return constraints_url(spec_ref)
    lock = Path(path.strip('"'), "requirements.lock")
    return str(lock) if lock.is_file() else None


_EXTRAS_RE = re.compile(r"\[([A-Za-z0-9_.,\s-]+)\]")


def requested_extras(prefix: Optional[str] = None) -> "list[str]":
    """The extras this install was asked for (`voice`, `mlx`, ...): uv's receipt (`extras = [...]` on the
    halo-harness requirement) or pipx's metadata (`package_or_url`). [] for pip, which records none (3.6.0.0 fix:
    a reinstall that names no extra drops it, so `halo update` and every extra's install line carry these)."""
    prefix = sys.prefix if prefix is None else prefix
    found: "list[str]" = []
    try:
        receipt = Path(prefix, "uv-receipt.toml")
        if receipt.is_file():
            for req in re.findall(r"\{[^{}]*\}", receipt.read_text(encoding="utf-8")):
                if re.search(rf'name\s*=\s*"{DIST_NAME}"', req):
                    m = re.search(r"extras\s*=\s*\[([^\]]*)\]", req)
                    found += re.findall(r'"([^"]+)"', m.group(1)) if m else []
        meta = Path(prefix, "pipx_metadata.json")
        if meta.is_file():
            main = (json.loads(meta.read_text(encoding="utf-8")).get("main_package") or {})
            m = _EXTRAS_RE.search(str(main.get("package_or_url") or "").split("@", 1)[0])
            found += [x.strip() for x in m.group(1).split(",")] if m else []
    except (OSError, ValueError, AttributeError):
        return []
    return sorted({x for x in found if re.fullmatch(r"[A-Za-z0-9_.-]+", x)})


def with_extras(spec: str, extras) -> str:
    """`spec` asking for `extras`, quoted for any shell (brackets are a glob in sh and zsh): a git spec as
    `"halo-harness[a,b] @ git+..."`, a folder as `"<folder>[a,b]"`. Halo is not on PyPI, so a bare
    `halo-harness[x]` never resolves; unchanged when there is no extra."""
    names = sorted({str(x) for x in extras or () if x})
    if not names:
        return spec
    bare = spec.strip('"')
    if bare.startswith("git+"):
        return f'"{DIST_NAME}[{",".join(names)}] @ {bare}"'
    return f'"{bare}[{",".join(names)}]"'


def extra_install_line(extra: str, *, direct_url: "object" = _UNSET, prefix: Optional[str] = None) -> str:
    """The one command that adds `extra` to THIS install (3.6.0.0 fix: the old printed line named the bare
    halo-harness[voice] and could never resolve -- halo is installed from GitHub, the name is not on PyPI): the
    installer that made it, the same source (a git install's release tag or exact commit, a checkout's folder),
    every extra already asked for kept. No subprocess: it reads the install's own files only."""
    prefix = sys.prefix if prefix is None else prefix
    d = _direct_url() if direct_url is _UNSET else direct_url
    extras = sorted(set(requested_extras(prefix)) | {extra})
    spec, ref, editable, lock = f"git+{REPO_URL}", None, False, None
    vcs = d.get("vcs_info") if isinstance(d, dict) else None
    dir_info = d.get("dir_info") if isinstance(d, dict) else None
    if isinstance(vcs, dict) and vcs.get("vcs") == "git":
        rev, commit = vcs.get("requested_revision"), vcs.get("commit_id")
        ref = rev if rev and _TAG_RE.match(rev) else (commit or rev)
        spec = f"git+{d.get('url') or REPO_URL}" + (f"@{ref}" if ref else "")
    else:
        folder = (_url_to_path(d.get("url")) if isinstance(dir_info, dict) else None) or (
            _checkout_root_on_pythonpath() if d is None else None)
        if folder is not None:
            spec, editable = str(folder), bool(isinstance(dir_info, dict) and dir_info.get("editable"))
            lock = str(Path(folder, "requirements.lock")) if Path(folder, "requirements.lock").is_file() else None
    target = with_extras(spec, extras)
    if Path(prefix, "uv-receipt.toml").exists():
        lock = lock or (constraints_url(ref) if spec.startswith("git+") else None)
        pin = f" --constraints {_quote_for_shell(lock)}" if lock else ""
        return f"uv tool install --reinstall{pin}{' --editable' if editable else ''} {target}"
    if Path(prefix, "pipx_metadata.json").exists():
        return f"pipx install --force{' -e' if editable else ''} {target}"
    return f"{_quote_for_shell(sys.executable)} -m pip install{' -e' if editable else ''} {target}"


def _tool_reinstall_cmd(prefix: str, run_fn, *, editable: bool, path: str = ".",
                        spec_ref: Optional[str] = None) -> str:
    """Which of the three installers THIS install actually used, by the
    same two signals every branch below checks: the tool's own marker file
    sitting right next to the running venv (no TOML/JSON parsing needed --
    existence alone is the uv-tool/pipx tell), or (if that venv isn't the
    one we're even running from right now) `uv tool list`/`pipx list`
    naming this distribution. Falls back to plain pip. The reinstall keeps
    the dependency versions pinned to the repo's requirements.lock
    (`--constraints`), as the installer's own first install does, and the
    extras the install was asked for (`requested_extras`: a reinstall that
    names none drops them)."""
    path = _quote_for_shell(path)
    lock = _constraints_for(path, spec_ref)
    lock_q = _quote_for_shell(lock) if lock else None
    path = with_extras(path, requested_extras(prefix))
    if Path(prefix, "uv-receipt.toml").exists() or _uv_tool_has(DIST_NAME, run_fn):
        pin = f" --constraints {lock_q}" if lock_q else ""
        return f"uv tool install --reinstall{pin}{' --editable' if editable else ''} {path}"
    if Path(prefix, "pipx_metadata.json").exists() or _pipx_has(DIST_NAME, run_fn):
        pin = f' --pip-args="--constraint {lock_q}"' if lock_q else ""
        return f"pipx install --force{pin}{' -e' if editable else ''} {path}"
    # Finding 16: whichever bare `python` happens to be first on PATH is
    # not necessarily THIS install's own interpreter (a pyenv/conda shim,
    # a different venv) -- `sys.executable` is always the one halo itself
    # is running under right now, same interpreter pip would need to
    # target anyway.
    pin = f" --constraint {lock_q}" if lock_q else ""
    return f"{_quote_for_shell(sys.executable)} -m pip install --upgrade{pin}{' -e' if editable else ''} {path}"


def _cached_target(channel: Optional[str]) -> Optional[str]:
    """Where a detached clone moves when the caller named no target: the
    last answer `latest_available` cached for the channel (no network),
    else `origin/<branch>`."""
    from halo_harness.config.paths import bridge_home
    from halo_harness.update_checkout import pick_target
    ch = channel or default_channel()
    cached = _load_cache(bridge_home()).get(ch)
    return pick_target(ch, cached if isinstance(cached, dict) else None)


def _checkout_git_cmd(spec: str, run_fn, target: Optional[str], channel: Optional[str]) -> str:
    from halo_harness import update_checkout as uc
    detached = uc.is_detached(spec, run_fn)
    if detached and not target:
        target = _cached_target(channel)
    return uc.sync_cmd(spec, _quote_for_shell, detached=detached, target=target)


def install_kind(*, direct_url: "object" = _UNSET, prefix: Optional[str] = None, run_fn=None,
                 target: Optional[str] = None, channel: Optional[str] = None) -> dict:
    """{"kind", "spec", "reinstall_cmd"} -- `kind` is one of "uv_tool",
    "pipx", "pip", "editable_checkout", "dir_checkout", "bare_checkout",
    "source_dir", "unknown".
    `reinstall_cmd` is the exact command `halo update`/doctor's fix line
    runs or prints; always a plain string meant to be run with a shell
    (it may contain `&&`), never argv split for you. `None` for
    "source_dir" and "unknown" -- see those two kinds' own notes.
    `target`/`channel` matter only for a clone the installer left on a
    detached HEAD (a tag): the ref it is moved to (a tag, or
    `origin/<branch>`); see `update_checkout.pick_target`."""
    run_fn = run_fn or run
    prefix = sys.prefix if prefix is None else prefix
    d = _direct_url() if direct_url is _UNSET else direct_url
    if d is None:
        checkout = _checkout_root_on_pythonpath()
        if checkout is None:
            # Halo 2.0.2 round 6/C: no dist metadata (`direct_url.json`)
            # AND no `.git` here either -- a plain source directory (the
            # tar copy the test suite runs from being the known real
            # case) rather than a genuine install of any kind. Its own
            # named kind, not "unknown" -- `apply_update`/doctor's
            # install line both say something useful instead of the old
            # bare "could not determine how halo was installed" (there is
            # nothing to `git pull` and no package manager to reinstall
            # through; replacing the directory IS the only real fix).
            return {"kind": "source_dir", "spec": str(Path(__file__).resolve().parent.parent),
                    "reinstall_cmd": None}
        spec = str(checkout)
        # Finding 3: never a bare "git pull" -- `-C <checkout>` keeps the
        # pull tied to the real checkout no matter what directory `halo
        # update`/`/update` is actually invoked from.
        return {"kind": "bare_checkout", "spec": spec,
                "reinstall_cmd": _checkout_git_cmd(spec, run_fn, target, channel)}
    dir_info = d.get("dir_info") if isinstance(d, dict) else None
    if isinstance(dir_info, dict) and dir_info.get("editable"):
        checkout = _url_to_path(d.get("url")) or _checkout_root_on_pythonpath()
        spec = str(checkout) if checkout else "."
        tool_cmd = _tool_reinstall_cmd(prefix, run_fn, editable=True, path=spec)
        git_cmd = _checkout_git_cmd(spec, run_fn, target, channel) if checkout else "git pull"
        return {"kind": "editable_checkout", "spec": spec, "reinstall_cmd": f"{git_cmd} && {tool_cmd}"}
    if isinstance(dir_info, dict):
        # Finding 16: both installers' default (`uv tool install
        # --reinstall .`, no --editable) produce exactly this
        # non-editable local-dir_info shape. Without this branch it fell
        # through to the generic `spec = _spec_from_direct_url(d)` path
        # below, which reinstalls the frozen `file://` snapshot from the
        # moment of install -- no pull, ever -- even though the clone
        # right next to it keeps moving.
        checkout = _url_to_path(d.get("url")) or _checkout_root_on_pythonpath()
        if checkout is not None and (checkout / ".git").exists():
            spec = str(checkout)
            tool_cmd = _tool_reinstall_cmd(prefix, run_fn, editable=False, path=spec)
            git_cmd = _checkout_git_cmd(spec, run_fn, target, channel)
            return {"kind": "dir_checkout", "spec": spec, "reinstall_cmd": f"{git_cmd} && {tool_cmd}"}
    spec = _spec_from_direct_url(d)
    vcs_info = d.get("vcs_info") if isinstance(d, dict) else None
    spec_ref = vcs_info.get("requested_revision") if isinstance(vcs_info, dict) else None
    tool_cmd = _tool_reinstall_cmd(prefix, run_fn, editable=False, path=spec, spec_ref=spec_ref)
    kind = "uv_tool" if tool_cmd.startswith("uv ") else ("pipx" if tool_cmd.startswith("pipx") else "pip")
    return {"kind": kind, "spec": spec, "reinstall_cmd": tool_cmd}


# ---------------------------------------------------------------------------
# 2. What is available
# ---------------------------------------------------------------------------

def default_channel(build: Optional[dict] = None) -> str:
    """A config `update.channel` (written by `halo update --channel ...`,
    "remembers it in config" per the brief) always wins first. Otherwise:
    "stable" when the install was pinned to a `v*` tag (`--to v2.0.3`, or
    a release wheel's own `requested_revision`), else "main" (tracks
    whatever branch the install came from, `master` by default)."""
    from halo_harness.theme import get_config_value
    remembered = get_config_value("update.channel", None)
    if remembered in ("stable", "main"):
        return remembered
    build = build if build is not None else installed_build()
    rev = build.get("requested_revision") or build.get("branch") or ""
    return "stable" if _TAG_RE.match(rev) else "main"


def _cache_path(state_dir: Path) -> Path:
    return Path(state_dir) / "update-check.json"


def _load_cache(state_dir: Path) -> dict:
    try:
        data = json.loads(_cache_path(state_dir).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_cache(state_dir: Path, cache: dict) -> None:
    path = _cache_path(state_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + f".tmp{os.getpid()}-{threading.get_ident()}")
        tmp.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def _update_cache(state_dir: Path, change: "Callable[[dict], object]"):
    """review finding 92: reload the cache, apply `change(cache)` and save,
    all under the file lock, so a second halo process (another terminal, the
    launch-time worker) updating `update-check.json` at the same moment
    keeps both changes instead of the last writer erasing the first.
    `change` returns False to say "nothing changed, do not write"; anything
    else is handed back to the caller."""
    from halo_harness.filelock import file_lock
    with file_lock(_cache_path(state_dir)):
        cache = _load_cache(state_dir)
        outcome = change(cache)
        if outcome is not False:
            _save_cache(state_dir, cache)
    return outcome


def _newest_tag(names) -> Optional[str]:
    best = None
    for name in names or []:
        m = _TAG_RE.match(name or "")
        if not m:
            continue
        key = tuple(int(x or 0) for x in m.groups())
        if best is None or key > best[0]:
            best = (key, name)
    return best[1] if best else None


def _parse_ls_remote(output: str, channel: str) -> Optional[dict]:
    heads, tags = {}, {}
    for line in (output or "").splitlines():
        line = line.strip()
        if not line or "\t" not in line:
            continue
        sha, ref = line.split("\t", 1)
        if ref.endswith("^{}"):  # an annotated tag's own dereferenced-commit line
            ref = ref[:-3]
        if ref.startswith("refs/heads/"):
            heads[ref[len("refs/heads/"):]] = sha
        elif ref.startswith("refs/tags/"):
            tags[ref[len("refs/tags/"):]] = sha
    if channel == "stable":
        tag = _newest_tag(list(tags.keys()))
        return {"channel": channel, "commit": tags[tag][:7], "ref": tag, "reason": None} if tag else None
    sha = heads.get(DEFAULT_BRANCH)
    return {"channel": channel, "commit": sha[:7], "ref": DEFAULT_BRANCH, "reason": None} if sha else None


def _leaving() -> bool:
    from halo_harness import closing
    return closing.leaving()


def _git_outside_any_repo(state_dir=None) -> dict:
    """3.6.0.46 B (supply:SC-1): the update check's git runs in an empty folder of Halo's own, with
    GIT_CEILING_DIRECTORIES at its parent, so it reads no repository's config: the working folder's `.git/config`
    (a `url.<x>.insteadOf` to `ext::`, or to ssh with `core.sshCommand`) would otherwise start a program."""
    if state_dir is None:
        from halo_harness.config.paths import bridge_home
        state_dir = bridge_home()
    empty = Path(state_dir) / "run" / "git-empty"
    empty.mkdir(parents=True, exist_ok=True)
    return {"cwd": str(empty), "env": {**os.environ, "GIT_CEILING_DIRECTORIES": str(empty.parent)}}


def _fetch_latest(channel: str, *, run_fn, fetch_json, state_dir=None) -> dict:
    if shutil.which("git"):
        try:
            r = run_fn(["git", "ls-remote", "--heads", "--tags", REPO_URL],
                       capture_output=True, text=True, timeout=CHECK_TIMEOUT_S, stop=_leaving,
                       **_git_outside_any_repo(state_dir))
            if r.returncode == 0:
                parsed = _parse_ls_remote(r.stdout, channel)
                if parsed:
                    return parsed
        except (OSError, subprocess.SubprocessError):
            pass
    if _leaving():  # 3.6.0.17 Z1: a closing halo asks nothing more
        return {"channel": channel, "commit": None, "ref": None, "reason": "network unavailable"}
    if channel == "stable":
        data = fetch_json(f"{API_BASE}/tags", timeout=5)
        names = [t.get("name") for t in data if isinstance(t, dict)] if isinstance(data, list) else []
        tag = _newest_tag(names)
        if tag:
            sha = next((t.get("commit", {}).get("sha") for t in data if t.get("name") == tag), None)
            if sha:
                return {"channel": channel, "commit": sha[:7], "ref": tag, "reason": None}
        return {"channel": channel, "commit": None, "ref": None, "reason": "no tags found"}
    data = fetch_json(f"{API_BASE}/commits/{DEFAULT_BRANCH}", timeout=5)
    if isinstance(data, dict) and data.get("sha"):
        return {"channel": channel, "commit": data["sha"][:7], "ref": DEFAULT_BRANCH, "reason": None}
    return {"channel": channel, "commit": None, "ref": None, "reason": "network unavailable"}


def tag_checksums(tag: str, *, fetch_json=None) -> "Optional[list[dict]]":
    """2.0.6 round 8: the GitHub release assets of `tag` (e.g. "v2.0.6")
    -- `[{"name": ..., "browser_download_url": ...}, ...]`, or None when
    the release or its assets can't be read (offline, rate-limited, no
    such tag). The verification half of the signed-releases item: a tag
    whose release carries a `checksums.txt` was built by `scripts/
    release.py` (the tag's own `git archive` + its sha256); `halo update
    --verify` refuses to install a tag that has NO checksums asset when
    any other tag in the repo does (a missing artifact is a broken
    release, not a reason to install unverified)."""
    if fetch_json is None:
        fetch_json = http_get_json
    rel = fetch_json(f"https://api.github.com/repos/roloVibes/Halo-Harness/releases/tags/{tag}")
    if not isinstance(rel, dict):
        return None
    assets = rel.get("assets")
    return assets if isinstance(assets, list) else None


def latest_available(channel: Optional[str] = None, *, refresh: bool = False,
                      state_dir: Optional[Path] = None, build: Optional[dict] = None,
                      run_fn=None, fetch_json=None) -> dict:
    """{"channel", "commit", "ref", "reason", "source"} -- never raises,
    `commit` is None with a `reason` when nothing could be determined
    (offline, no git, rate-limited). Cached per channel in
    `~/.halo/update-check.json`, for `update.cache_ttl_s` seconds (config,
    default `CACHE_TTL_S` -- Halo 2.0.2 round C: "the 24h cache is for the
    startup note only, and its TTL should be 1h" -- this is the ONLY
    passive/launch-time caller, `tui/app.py`'s `_update_check_startup_
    worker`; every explicit caller, `--check`/`/update`, now passes
    `refresh=True` instead of relying on a short TTL alone). `refresh=True`
    ignores the cache's own freshness entirely and always queries live
    (still 5s-capped -- see `_fetch_latest`'s own `timeout=5` call sites)
    -- but the cache is still consulted as the FALLBACK when that live
    query genuinely fails (offline, rate-limited): a stale-but-real
    answer beats reporting "unknown" when something WAS known moments
    ago. Honours `BRIDGE_TEST_NO_BACKGROUND_NET=1` and config `update.
    check: false` -- both return the LAST cached answer (or "unknown")
    rather than ever touching the network from a test."""
    from halo_harness.config.paths import bridge_home, background_net_disabled
    from halo_harness.theme import get_config_value
    run_fn = run_fn or run
    fetch_json = fetch_json or http_get_json
    state_dir = state_dir if state_dir is not None else bridge_home()
    if channel is None:
        channel = default_channel(build)
    cache = _load_cache(state_dir)
    cached = cache.get(channel) if isinstance(cache, dict) else None
    now = time.time()
    try:
        cache_ttl_s = float(get_config_value("update.cache_ttl_s", default=CACHE_TTL_S))
    except (TypeError, ValueError):
        cache_ttl_s = CACHE_TTL_S
    if not refresh and isinstance(cached, dict) and (now - cached.get("checked_at", 0)) < cache_ttl_s:
        return {**cached, "source": "cache"}
    # Halo 2.0.3 fix pass C-1 (review finding 3): `network.offline` is
    # checked in the SAME place `update.check: false`/`BRIDGE_TEST_NO_
    # BACKGROUND_NET` already short-circuit this -- before this fix, the
    # TUI's launch-time worker, `/update` and `halo update --check` all
    # still ran `git ls-remote <public repo URL>` FIRST while offline
    # (the `fetch_json` fallback below was already gated via
    # `urlopen_tls`, but the git fast-path never was).
    from halo_harness.providers.http import offline_mode_enabled
    is_offline = offline_mode_enabled()
    checking_disabled = get_config_value("update.check", True) is False
    if checking_disabled or background_net_disabled() or is_offline:
        if isinstance(cached, dict):
            return {**cached, "source": "cache"}
        if is_offline:
            reason = "offline mode is on"
        else:
            reason = "update.check is off" if checking_disabled else "background network disabled"
        return {"channel": channel, "commit": None, "ref": None, "reason": reason, "source": "disabled"}
    result = _fetch_latest(channel, run_fn=run_fn, fetch_json=fetch_json, state_dir=state_dir)
    if result.get("commit") is None and isinstance(cached, dict):  # 3.3.16.0: the answer says it is the cache's (update_note.py)
        # round C: the live query (5s-capped) genuinely failed -- fall
        # back to the last known-good cached answer rather than reporting
        # "unknown" over something that WAS known moments ago. Never
        # overwrites the cache file with this failure either (the stale
        # entry is still the most recent REAL data this channel has).
        return {**cached, "source": "cache", "live_reason": result.get("reason") or "network unavailable"}
    if result.get("commit") is None and _leaving():  # 3.6.0.17 Z2-2: a quit is not a fact about the network
        return {**result, "source": "live"}
    result["checked_at"] = now
    _update_cache(state_dir, lambda c: c.__setitem__(channel, result))
    return {**result, "source": "live"}


def commit_is_ancestor(old_commit: Optional[str], new_commit: Optional[str], *, checkout: Optional[Path] = None,
                        run_fn=None) -> Optional[bool]:
    """Halo 2.0.2 round C: "'differs from <channel>' when the ordering
    is unknown and `git merge-base --is-ancestor` when a checkout
    exists" -- without this, `old_commit != new_commit` alone was always
    presented as "an update is available" (old is BEHIND new), which is
    simply assumed, never actually checked; a diverged or rebased-
    backward local checkout (or one deliberately pinned to an older/
    different ref) would print a misleading "update available" for a
    commit it can never cleanly fast-forward onto. True when `old_commit`
    really is a git ancestor of `new_commit` in a real local checkout
    (the ordinary, overwhelmingly common "genuinely behind" case); False
    when a checkout IS available and confirms it is NOT (`git merge-base
    --is-ancestor`'s own exit code 1) -- a real, checked "no" rather than
    a guess. None when there is no local checkout to ask at all (every
    caller keeps its EXISTING "assume available means ahead" wording in
    that case, unchanged -- a plain uv_tool/pip install's own commit
    comes from querying this SAME remote branch, so there is no new
    ambiguity to introduce just because there is no local git history to
    double-check it against), or when either commit is missing/equal."""
    run_fn = run_fn or run
    if checkout is None:
        checkout = _checkout_root_on_pythonpath()
    if checkout is None or not old_commit or not new_commit or old_commit == new_commit:
        return None
    try:
        r = run_fn(["git", "merge-base", "--is-ancestor", old_commit, new_commit],
                   cwd=str(checkout), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    # `git merge-base --is-ancestor` exits 0 (yes)/1 (no) by design; any
    # OTHER code (128 "not a valid object", a shallow clone missing one
    # of the two commits, ...) means the question genuinely couldn't be
    # answered here, not a confirmed "no" -- stays None, never a false
    # "diverged".
    return True if r.returncode == 0 else (False if r.returncode == 1 else None)


def commits_between(old_commit: Optional[str], new_commit: Optional[str], *, checkout: Optional[Path] = None,
                     limit: int = 15, run_fn=None, fetch_json=None) -> "tuple[list, Optional[int]]":
    """(lines, count) -- up to `limit` `git log --oneline` lines (newest
    first) from a real local checkout when one is available, else an empty
    list with just the ahead-by `count` from the GitHub compare API.
    `(None, None)`-shaped as `([], None)` when neither source can answer
    (no checkout, no network, or either commit unknown)."""
    run_fn = run_fn or run
    if checkout is None:
        checkout = _checkout_root_on_pythonpath()
    if checkout is not None and old_commit and new_commit:
        try:
            r = run_fn(["git", "log", "--oneline", f"-{limit}", f"{old_commit}..{new_commit}"],
                       cwd=str(checkout), capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                lines = [l for l in (r.stdout or "").splitlines() if l.strip()]
                return lines, len(lines)
        except (OSError, subprocess.SubprocessError):
            pass
    if old_commit and new_commit:
        fetch_json = fetch_json or http_get_json
        data = fetch_json(f"{API_BASE}/compare/{old_commit}...{new_commit}", timeout=5)
        if isinstance(data, dict) and isinstance(data.get("ahead_by"), int):
            return [], data["ahead_by"]
    return [], None


def note_due_today(state_dir: Path) -> bool:
    """True at most once per calendar day (UTC) -- flips the cache's own
    `notified_date` immediately, so a second call the same day (another
    launch, a concurrent worker) returns False without showing the note
    twice."""
    import datetime
    today = datetime.date.today().isoformat()
    def _claim(cache: dict):
        if cache.get("notified_date") == today:
            return False
        cache["notified_date"] = today
        return True

    return bool(_update_cache(state_dir, _claim))


# ---------------------------------------------------------------------------
# 3. Applying an update: another halo process, and the relaunch itself
# ---------------------------------------------------------------------------

def _base(tok: str) -> str:
    return tok.strip('"').replace("\\", "/").rsplit("/", 1)[-1].lower()


def _under_prefix(path: str, prefix: Optional[str]) -> bool:
    root = (prefix if prefix is not None else sys.prefix) or ""
    if not root:
        return False
    norm = lambda x: x.strip('"').replace("\\", "/").rstrip("/").lower()
    return norm(path).startswith(norm(root) + "/")


def _halo_sub(args: "list[str]") -> str:
    """What a halo invocation is, by its first word after the entry point."""
    first = args[0] if args else ""
    if first == "studio":
        return "studio"
    if first == "supervise":
        return "supervisor"
    if args[:2] == ["host", "serve"]:
        return "host"
    if args[:2] == ["guest", "serve"]:
        return "guest"  # 3.6.0.25 G: Claude Code's bridge (guest/install.py writes `-m halo_harness.guest serve`)
    return "halo"


def _halo_module(module: str, args: "list[str]") -> Optional[str]:
    """`-m <module> <args>` (or its bootstrap): halo_harness and its `cli` by their first word, the bg wrapper "bg",
    any other module of the package (the media server, ...) "halo"; None outside the package."""
    if module in ("halo_harness", "halo_harness.cli"):
        return _halo_sub(args)
    if module == "halo_harness._bg_wrapper":
        return "bg"
    if module == "halo_harness.guest":
        return _halo_sub(["guest", *args])
    return "halo" if module.startswith("halo_harness.") else None


# selfexec.BOOT's call, whole: `python [-u] -c <BOOT> <args>` is how R10 starts Halo's children on Python 3.10 (no
# `-P`) and how `persisted_argv` writes them on every Python (the host's unit: `halo_harness.cli`). Windows shows BOOT
# as one quoted token, `ps` as words.
_BOOT_CALL = re.compile(r"""runpy\.run_module\((['"])(halo_harness(?:\.\w+)*)\1, run_name='__main__', """
                        r"""alter_sys=True\)""")
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))  # a script of this install run by path (closing_home_watch.py)


def _halo_boot(rest: "list[str]") -> Optional[str]:
    """`-c <code> <args>`: halo when the code is selfexec's bootstrap of a halo_harness module."""
    text = " ".join(rest)
    m = _BOOT_CALL.search(text)
    if not m or not text.startswith("import sys;"):
        return None
    return _halo_module(m.group(2), text[m.end():].split())


def halo_what(cmdline: str, *, prefix: Optional[str] = None) -> Optional[str]:
    """What a process IS when it is a process of this halo install, by
    position, else None: "studio" (`halo studio`, `python -u -m halo_harness
    studio`), "supervisor" (`... supervise`), "host" (`... host serve`), "guest" (Claude Code's bridge, `... guest
    serve`, `-m halo_harness.guest serve`), "bg" (`python -m
    halo_harness._bg_wrapper`), "mlx"/"llama" (this install's own
    interpreter, under `prefix` = sys.prefix, running `mlx_lm.server`, or a
    `llama-server` under it), else "halo". A later token never counts, so
    `grep halo notes.txt`, `vim halo` and `man halo` are not halo, nor is an
    editor window titled after this repo or `tail -f ~/.halo/bridge.log`."""
    toks = [q or p for q, p in re.findall(r'"([^"]*)"|(\S+)', cmdline or "")]
    if not toks:
        return None
    first = _base(toks[0])
    if first in ("halo", "halo.exe"):
        return _halo_sub(toks[1:])
    if first in ("llama-server", "llama-server.exe"):
        return "llama" if _under_prefix(toks[0], prefix) else None
    if not first.startswith(("python", "pythonw")):
        return None
    rest = toks[1:]
    while rest and rest[0].startswith("-") and rest[0] not in ("-m", "-c"):
        rest = rest[1:]
    if rest and rest[0] == "-c":
        return _halo_boot(rest[1:])
    if rest and rest[0] == "-m":
        module = rest[1] if len(rest) > 1 else ""
        if module in ("mlx_lm.server", "mlx_lm") and _under_prefix(toks[0], prefix):
            return "mlx" if module == "mlx_lm.server" or rest[2:3] == ["server"] else None
        return _halo_module(module, rest[2:])
    if rest and _base(rest[0]) in ("halo", "halo.exe"):
        return _halo_sub(rest[1:])
    if rest and rest[0].lower().endswith(".py") and _under_prefix(rest[0], _PKG_DIR):
        return "halo"
    return None


def _is_halo_cmdline(cmdline: str) -> bool:
    """True for a process of this halo install (see `halo_what`)."""
    return halo_what(cmdline) is not None


def _ancestor_pids(this_pid: int, pid_to_ppid: "dict[int, int]") -> "set[int]":
    """`this_pid` plus every PID above it in the process tree (parent,
    grandparent, ...). Finding 2: on Windows, a `uv tool`/pipx/pip
    console-script install's own launcher stub (`~/.local/bin/halo.exe`)
    stays alive as the PARENT of the real `python.exe` that runs halo --
    that parent's own command line also names `halo`/`halo.exe` (it IS
    one), so excluding only `os.getpid()` left it counted as "another"
    halo process, and every real `halo update`/`/update` on Windows
    refused forever. Stops at the first pid missing from the map (the
    root, or a race where ps/CIM already lost it) or on a cycle
    (defensive; real process trees never have one)."""
    seen = {this_pid}
    pid = pid_to_ppid.get(this_pid)
    while pid is not None and pid not in seen:
        seen.add(pid)
        pid = pid_to_ppid.get(pid)
    return seen


# Windows PowerShell 5.1 writes in the console's OEM code page (437/850) and Python reads text in the ANSI one
# (cp1252): one u-umlaut (OEM byte 0x81, undefined in cp1252) in ANY process's command line emptied the whole list
# (3.6.0.0 fix). Asked for UTF-8 and read as UTF-8, a byte that still does not decode is replaced, never fatal.
PS_UTF8 = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "


def list_processes(*, run_fn=None, windows: Optional[bool] = None) -> "list[tuple[int, int, str]]":
    """`(pid, ppid, command line)` for every process (`Get-CimInstance
    Win32_Process` on Windows, `ps -eo pid,ppid,args` elsewhere); `[]` when
    the list cannot be read."""
    run_fn = run_fn or run
    windows = os.name == "nt" if windows is None else windows
    out: "list[tuple[int, int, str]]" = []
    try:
        if windows:
            r = run_fn(["powershell", "-NoProfile", "-Command",
                        PS_UTF8 + "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,CommandLine | "
                        "ConvertTo-Json -Compress"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=10)
            rows = json.loads(r.stdout) if (r.stdout or "").strip() else []
            rows = [rows] if isinstance(rows, dict) else (rows if isinstance(rows, list) else [])
            for row in rows:
                if not isinstance(row, dict):
                    continue
                pid, ppid = row.get("ProcessId"), row.get("ParentProcessId")
                if pid is not None and ppid is not None:
                    out.append((int(pid), int(ppid), str(row.get("CommandLine") or "")))
        else:
            r = run_fn(["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True, errors="replace", timeout=10)
            for line in (r.stdout or "").splitlines()[1:]:
                parts = line.strip().split(None, 2)
                if len(parts) < 3 or not parts[0].isdigit() or not parts[1].isdigit():
                    continue
                out.append((int(parts[0]), int(parts[1]), parts[2]))
    except Exception:
        return []
    return out


def other_halo_processes(*, run_fn=None, prefix: Optional[str] = None) -> "list[dict]":
    """Every OTHER process of this halo install on this machine:
    `{pid, ppid, what, cmd}` (`what` from `halo_what`) -- this process AND
    its whole ancestor chain (see `_ancestor_pids`) always excluded.
    Best-effort: a process list that cannot be read gives `[]`."""
    rows = list_processes(run_fn=run_fn)
    excluded = _ancestor_pids(os.getpid(), {pid: ppid for pid, ppid, _ in rows})
    found = []
    for pid, ppid, cmd in rows:
        if pid in excluded:
            continue
        what = halo_what(cmd, prefix=prefix)
        if what:
            found.append({"pid": pid, "ppid": ppid, "what": what, "cmd": cmd})
    return found


def launch_lineage(*, run_fn=None) -> "tuple[list[int], list[dict]]":
    """(launchers, openers). `launchers`: the CONTIGUOUS chain of plain halo processes right above this one (the
    Windows uv/pipx `halo.exe` stub that waits on this python) -- a detached updater waits for them to end.
    3.6.0.0 R13 (judge): the chain stops at the first process that is not a plain halo, so a Studio (or the
    supervisor) that opened this halo is never waited on as if it were this halo's launcher; `openers` are those
    Studio / supervisor processes right above the chain ({pid, what, cmd}): they are stopped, not waited for."""
    rows = list_processes(run_fn=run_fn)
    by_pid = {pid: (ppid, cmd) for pid, ppid, cmd in rows}
    me = os.getpid()
    seen, chain, openers = {me}, [], []
    pid = by_pid.get(me, (None, ""))[0]
    while pid in by_pid and pid not in seen and halo_what(by_pid[pid][1]) == "halo":
        seen.add(pid)
        chain.append(pid)
        pid = by_pid[pid][0]
    while pid in by_pid and pid not in seen:
        what = halo_what(by_pid[pid][1])
        if what not in ("studio", "supervisor"):
            break
        seen.add(pid)
        openers.append({"pid": pid, "what": what, "cmd": by_pid[pid][1]})
        pid = by_pid[pid][0]
    return sorted(chain), openers


def halo_ancestors(*, run_fn=None) -> "list[int]":
    """The launchers of `launch_lineage`: this halo's own `halo.exe` stub chain, nothing above it."""
    return launch_lineage(run_fn=run_fn)[0]


def halo_openers(*, run_fn=None) -> "list[dict]":
    """The openers of `launch_lineage`: a Studio or supervisor that started this halo."""
    return launch_lineage(run_fn=run_fn)[1]


def confirm_rows(rows: list, again: Callable) -> list:
    """3.6.0.1: one more look after the start times of `rows` ({pid, cmd, ppid?} from a process list) were read: keep
    a row only while `again()` -- a fresh look by the same reader -- still shows its pid running the same command (under
    the same parent, where both name one). A pid that vanished or now runs another program is dropped, so a start time
    read in between never becomes another program's identity; one reused after this look has another start time,
    which every stop (update_runner.proven, children.provably_same) refuses.
    A look that reads nothing (a list that cannot be read, or none of the rows left) never fails open: a row whose
    pid still runs is kept with start_time None (named, never ended by number; Windows /update refuses while it may
    run, and an opener stays out of reach of this halo's own stop); only a pid that no longer runs is dropped."""
    if not rows:
        return []
    try:
        fresh = {r["pid"]: r for r in (again() or []) if isinstance(r, dict) and "pid" in r}
    except Exception:
        fresh = {}
    if not fresh:
        from halo_harness import children
        return [dict(r, start_time=None) for r in rows if children.pid_running(r.get("pid"))]
    out = []
    for r in rows:
        f = fresh.get(r.get("pid"))
        if f is None or str(f.get("cmd") or "") != str(r.get("cmd") or ""):
            continue
        if r.get("ppid") is not None and f.get("ppid") is not None and f["ppid"] != r["ppid"]:
            continue
        out.append(r)
    return out


def other_halo_pids(*, run_fn=None) -> "list[int]":
    """The pids of `other_halo_processes` -- `scripts/release.py`'s check and
    the older callers."""
    return [row["pid"] for row in other_halo_processes(run_fn=run_fn)]


def relaunch_halo(extra_args: "list[str]", *, exec_fn: Optional[Callable] = None,
                   call_fn: Optional[Callable] = None) -> int:
    """Replaces THIS process with a fresh `halo <extra_args>` (`--continue`
    is always one of them, from the caller) -- never returns on a real
    `exec_fn` (the default, `os.execv`, POSIX only -- see below).
    `exec_fn`/`call_fn` are the test seams: a fake records the call and
    returns instead of truly exec'ing/launching, which is why this still
    has a (dead-code-in-production-on-POSIX) `return` for `exec_fn` to
    see.

    2.0.2 review finding 30: `os.execv` REPLACES this process outright --
    on Windows, that also exits the uv launcher `halo.exe` wrapper that
    started this one (its own parent), since replacing a process image
    doesn't keep a PARENT alive. The shell then takes the console back
    immediately, racing the relaunched TUI that's also trying to read/
    write it. `exec_fn` passed explicitly (every existing test) always
    wins outright, on any platform -- only the DEFAULT varies: on Windows
    it's `sys.exit(subprocess.call(argv))` (waits for a real child, same
    as the uv launcher itself already does for every other halo
    invocation), on POSIX it stays `os.execv`."""
    halo_path = shutil.which("halo") or shutil.which("halo.exe")
    if halo_path:
        argv = [halo_path, *extra_args]
    else:
        halo_path = sys.executable
        argv = [*python_argv(), *extra_args]
    if exec_fn is None and sys.platform == "win32":
        call_fn = call_fn or subprocess.call
        sys.exit(call_fn(argv))
    exec_fn = exec_fn or os.execv
    exec_fn(halo_path, argv)
    return 0
