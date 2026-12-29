"""halo_harness.perm_shell -- shell-form normalisation tables for the DENY and
ASK side of the permission engine (2.0.10 review, findings 12, 13).

A deny or ask rule the user wrote (`Bash(rm:*)`, `Bash(git push:*)`) must
still fire when the same command is reached through a compound keyword
(`if ...; then rm x; fi`, `for f in a; do rm $f; done`, `! rm x`), a wrapper
(`watch`, `flock`, `strace`, `unshare`, ...), or a tool's global options
(`git -C x push`, `docker --context x run`, `kubectl -n x delete`).

Everything here only ever ADDS candidate strings for deny/ask matching. It
is a leaf module (no import of permissions.py) and never touches the allow
side, and it adds no judgement about which commands are dangerous.
"""
from __future__ import annotations

import os
import posixpath
import re
import shlex

# Words that precede the real command inside a compound statement.
# (`time` is a wrapper, not a control word: its own `-p` is stripped too.)
CONTROL_WORDS = frozenset({"if", "then", "else", "elif", "do", "while", "until", "!", "coproc"})

# Extra transparent wrappers for deny/ask (permissions._DENY_STRIP_WRAPPERS
# is the union of its own set and this one).
EXTRA_WRAPPERS = frozenset({
    "exec", "watch", "flock", "unshare", "chroot", "strace", "ltrace", "fakeroot",
    "fakeroot-sysv", "nsenter", "taskset", "chrt", "setarch", "runuser", "pkexec",
    "unbuffer", "eatmydata", "proxychains", "proxychains4", "torsocks", "caffeinate",
    "busybox", "setpriv", "firejail",
})

# Options that consume a separate value token, per wrapper.
EXTRA_WRAPPER_VALUE_OPTS = {
    "exec": {"-a"},
    "watch": {"-n", "--interval"},
    "flock": {"-w", "--timeout", "-E", "--conflict-exit-code"},
    "unshare": {"-R", "-w", "--root", "--wd", "--propagation", "--map-user", "--map-group", "--setgroups"},
    "strace": {"-o", "-e", "-p", "-s", "-u", "-E", "-a", "-I", "-P", "-O", "-b", "-X", "-S", "-U"},
    "ltrace": {"-o", "-e", "-p", "-s", "-u", "-n", "-a", "-l"},
    "fakeroot": {"-l", "-i", "-s", "-b", "--lib", "--faked"},
    "fakeroot-sysv": {"-l", "-i", "-s", "-b", "--lib", "--faked"},
    "nsenter": {"-t", "--target", "-S", "-G", "--setuid", "--setgid", "-w", "--wd"},
    "taskset": {"-c", "--cpu-list"},
    "chrt": {"-T", "-P", "-D"},
    "runuser": {"-u", "-g", "-G", "-l", "-s", "-c"},
    "pkexec": {"--user"},
    "chroot": {"--userspec", "--groups"},
    "setpriv": {"--reuid", "--regid", "--groups", "--inh-caps", "--bounding-set", "--ruid", "--euid"},
}

# Positional operands a wrapper takes BEFORE the command (name -> count).
EXTRA_WRAPPER_POSITIONAL = {"flock": 1, "chroot": 1, "setarch": 1, "taskset": 1}
# `taskset -c LIST cmd` / `taskset -p ...` carry no mask positional.
POSITIONAL_SKIPPED_BY = {"taskset": {"-c", "--cpu-list", "-p", "--pid"}}
# Wrappers whose positional chrt priority is a bare number.
NUMERIC_AFTER_OPTS = frozenset({"timeout", "nice", "chrt"})
# A bare number or a timeout duration (`5`, `+3`, `0.5`, `5s`, `1m`, `2h`, `1d`).
NUMERIC_ARG_RE = re.compile(r"[+-]?\d+(?:\.\d+)?[smhd]?")

# Wrappers that take their command as a `-c STRING` payload.
_C_PAYLOAD_WRAPPERS = frozenset({"flock", "runuser", "su"})


def tokenize(segment: str) -> list:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def strip_case_prefix(tokens: list) -> bool:
    """Drop a `case WORD in` head and a leading `pattern)` token in place
    (so `case a in a) rm x` and the later arm `b) rm y` surface `rm ...`).
    Returns True when something was dropped."""
    changed = False
    if tokens and tokens[0] == "case" and "in" in tokens:
        del tokens[:tokens.index("in") + 1]
        changed = True
    if tokens and tokens[0].endswith(")") and "(" not in tokens[0].lstrip("("):
        tokens.pop(0)
        changed = True
    return changed


# ---- finding 13: tool-global options between the binary and the verb -------

_NPM_VALUE = {"--prefix", "--workspace", "-w", "--registry", "--userconfig", "--globalconfig",
              "--cache", "--loglevel", "--tag", "--otp", "--scope", "--location", "--include",
              "--omit", "--install-strategy", "--fetch-retries"}
_DOCKER_VALUE = {"--context", "-c", "-H", "--host", "--config", "-l", "--log-level",
                 "--tlscacert", "--tlscert", "--tlskey"}
_COMPOSE_VALUE = {"-f", "--file", "-p", "--project-name", "--profile", "--env-file",
                  "--project-directory", "--ansi", "--parallel", "--progress"}
_KUBECTL_VALUE = {"-n", "--namespace", "--context", "--kubeconfig", "-s", "--server", "--cluster",
                  "--user", "--token", "--as", "--as-group", "-v", "--v", "--cache-dir",
                  "--certificate-authority", "--client-certificate", "--client-key", "--request-timeout"}
_GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env",
              "--exec-path", "--attr-source"}

TOOL_GLOBAL_VALUE_OPTS = {
    "git": _GIT_VALUE,
    "docker": _DOCKER_VALUE, "podman": _DOCKER_VALUE,
    "kubectl": _KUBECTL_VALUE, "oc": _KUBECTL_VALUE,
    "helm": {"-n", "--namespace", "--kube-context", "--kubeconfig", "--kube-apiserver",
             "--kube-token", "--registry-config", "--repository-config", "--repository-cache"},
    "npm": _NPM_VALUE, "npx": _NPM_VALUE,
    "pnpm": {"-C", "--dir", "--filter", "-F", "--workspace-root", "--reporter", "--loglevel"},
    "yarn": {"--cwd", "--registry", "--cache-folder", "--modules-folder", "--network-timeout"},
    "cargo": {"-C", "--config", "--color", "--manifest-path", "-Z"},
    "uv": {"--directory", "--project", "--config-file", "--cache-dir", "--color", "-p", "--python"},
    "pip": {"--python", "--log", "--proxy", "--retries", "--timeout", "--cache-dir", "--cert"},
    "pip3": {"--python", "--log", "--proxy", "--retries", "--timeout", "--cache-dir", "--cert"},
    "gh": {"-R", "--repo", "--hostname"},
    "terraform": set(),
    "aws": {"--profile", "--region", "--output", "--endpoint-url", "--query", "--ca-bundle",
            "--cli-read-timeout", "--cli-connect-timeout"},
    "systemctl": {"-H", "--host", "-M", "--machine", "-t", "--type", "-p", "--property", "-n", "--lines", "-o", "--output"},
    "make": {"-C", "--directory", "-f", "--file", "-j", "--jobs", "-I", "--include-dir"},
}


def _drop_leading_options(tokens: list, value_opts) -> bool:
    """Remove leading `-x` / `--opt[=v]` words (and the value token of a
    value-taking option written without `=`) from `tokens` in place. A `+toolchain`
    word (cargo, rustup) is dropped too."""
    changed = False
    while tokens and (tokens[0].startswith("+") and len(tokens[0]) > 1 or
                      (tokens[0].startswith("-") and tokens[0] != "-")):
        if tokens[0] == "--":
            break
        opt = tokens.pop(0)
        changed = True
        if opt.startswith("-") and "=" not in opt and opt in value_opts and tokens:
            tokens.pop(0)
    return changed


def strip_tool_global_options(candidate: str) -> str:
    """`git -C x push` -> `git push`; `docker --context x compose -f f up` ->
    `docker compose up`. Returns "" when the candidate is not one of the
    tools above or has no global options to drop."""
    tokens = tokenize(candidate.strip())
    if len(tokens) < 2:
        return ""
    head = tokens[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    head = re.sub(r"\.(exe|cmd|bat)$", "", head)
    if head not in TOOL_GLOBAL_VALUE_OPTS:
        return ""
    rest = tokens[1:]
    changed = _drop_leading_options(rest, TOOL_GLOBAL_VALUE_OPTS[head])
    if head in ("docker", "podman") and rest[:1] == ["compose"]:
        tail = rest[1:]
        if _drop_leading_options(tail, _COMPOSE_VALUE):
            rest = ["compose"] + tail
            changed = True
    if not changed or not rest:
        return ""
    return " ".join([tokens[0]] + rest)


# ---- payloads carried as a string or as exec arguments ----------------------

def payload_strings(segment: str) -> list:
    """Command text a wrapper hands to a shell or to exec: `flock f -c
    'rm x'`, `runuser u -c 'rm x'`, `find . -exec rm {} ;`. Each is a mini
    command line the deny/ask matcher scans like a segment. The wrapper may
    sit behind other words (`do find ...`, `sudo find ...`)."""
    tokens = tokenize(segment.strip())
    out: list = []
    heads = [i for i, t in enumerate(tokens) if t.replace("\\", "/").rsplit("/", 1)[-1] in _C_PAYLOAD_WRAPPERS]
    if heads:
        for i in range(heads[0] + 1, len(tokens) - 1):
            if tokens[i] in ("-c", "--command"):
                out.append(tokens[i + 1])
    flags = ("-exec", "-execdir", "-ok", "-okdir", "--exec", "--exec-batch")
    i = 0
    while i < len(tokens):
        if tokens[i] in flags:
            j = i + 1
            body = []
            while j < len(tokens) and tokens[j] not in (";", "+", chr(92) + ";"):
                body.append(tokens[j])
                j += 1
            if body:
                out.append(" ".join(body))
                quoted = shlex.join(body)  # keeps `sh -c 'rm {}'` one payload word
                if quoted != out[-1]:
                    out.append(quoted)
            i = j
        i += 1
    return out


_GIT_BASH_DRIVE = re.compile(r"^(?:/cygdrive)?/([A-Za-z])(?:/(.*))?$")
_MSYS_ROOT_PREFIX = re.compile(r"^/proc/(?:self|\d+)/root(?=/|$)|^/proc/cygdrive(?=/)|^/cygdrive(?=/)")
_TILDE_USER = re.compile(r"^~([A-Za-z0-9_][A-Za-z0-9._-]*)(/.*)?$")
_TILDE_UNKNOWN = re.compile(r"^~(?:-|[+-]?\d+)(?=/|$)")


def _msys_drive(posix: str) -> "str | None":
    """`C:/x` for an absolute MSYS path that names a drive once MSYS has collapsed its `.`, `..` and repeated
    slashes (lexically, as it does before it maps the path) and taken off a `/proc/cygdrive` or `/cygdrive` mount
    prefix, or a `/proc/self/root` (`/proc/<pid>/root`: Git Bash's own `/`); None for any other path (`//host/x`
    is a network path)."""
    if not posix.startswith("/") or (posix.startswith("//") and not posix.startswith("///")):
        return None
    p = posixpath.normpath("/" + posix.lstrip("/"))
    for _ in range(8):  # `/proc/self/root/cygdrive/c/x`: each prefix in turn
        m = _MSYS_ROOT_PREFIX.match(p)
        if m is None:
            break
        p = p[m.end():] or "/"
    m = _GIT_BASH_DRIVE.match(p)
    return f"{m.group(1).upper()}:/{m.group(2) or ''}" if m else None


def bash_mount_path(token: str, windows: "bool | None" = None) -> bool:
    """3.6.0.46 perms:P4 (r2): on Windows, True for a rooted word Git Bash reads as one of its own folders, not a
    drive (`/`, `/usr/bin`, `/tmp`, `/etc`: Git Bash's `/` is Git's install folder, not the drive's root). False
    for a drive (`/c/x`), a network path (`//host/x`), any other word, and elsewhere."""
    if not (os.name == "nt" if windows is None else windows):
        return False
    s = token.replace("\\", "/")
    if not s.startswith("/") or (s.startswith("//") and not s.startswith("///")):
        return False
    return _msys_drive(s) is None


def msys_rule_value(value: str, windows: "bool | None" = None) -> str:
    """3.6.0.46 perms:P4 (r2): on Windows a path rule written in Git Bash's spelling, `//c/x` or `//cygdrive/c/x`,
    names the drive: `//C:/x`. Any other value, and every value elsewhere, is returned unchanged."""
    if not (os.name == "nt" if windows is None else windows) or not value.startswith("//") \
            or value.startswith("///"):
        return value
    drive = _msys_drive(value[1:])
    return "//" + drive if drive is not None else value


def bash_drive_path(token: str, windows: "bool | None" = None) -> str:
    """3.6.0.46 perms:P4: Git Bash (the Bash tool on Windows) opens `/c/x` and `/cygdrive/c/x` as `C:/x` -- and
    `/./c/x`, `/tmp/../c/x` and `/proc/cygdrive/c/x` too: MSYS collapses `.` and `..` before it maps a path. On
    Windows such a word becomes `C:/x`. Elsewhere, and for any other word, the word is returned unchanged."""
    if not (os.name == "nt" if windows is None else windows):
        return token
    drive = _msys_drive(token)
    return drive if drive is not None else token


def bash_relative_drive_path(token: str, cwd, windows: "bool | None" = None) -> "str | None":
    """3.6.0.46 perms:P4: on Windows, a relative word whose `..` climb above the drive's root from `cwd`: Windows
    stops at `C:/`, but Git Bash goes on to its own `/` (the cwd `C:/a` is `/c/a` there), so
    `../../c/Users/x` from `C:/a` opens `C:/Users/x`. That path; None for every other word, and elsewhere."""
    climb = _climb(token, cwd, windows)
    if climb is None or climb[0] < climb[1] + 1:
        return None  # it stays on the drive (at most at /c, which is C:/ for both readings)
    return _msys_drive("/" + climb[2])


def _climb(token: str, cwd, windows: "bool | None") -> "tuple[int, int, str] | None":
    """(the `..` steps the word starts with once normalised, the depth of the drive cwd, the rest) on Windows;
    None for a word that does not climb, a cwd that is not on a drive, and elsewhere. The word is normalised
    first (`./../x` and `sub/../../x` climb too: MSYS and Windows both collapse `.` and `..` lexically), and so
    is the cwd (`C:/a/..` is at the drive's top)."""
    if not (os.name == "nt" if windows is None else windows) or cwd is None:
        return None
    cwd_s = str(cwd).replace("\\", "/")
    if not re.match(r"^[A-Za-z]:/", cwd_s + "/"):
        return None
    # C:/a/b/c -> 3; /c/a/b/c is 4 deep
    depth = len([p for p in posixpath.normpath("/" + cwd_s[2:]).split("/") if p])
    rel =posixpath.normpath(token.replace("\\", "/"))
    if rel != ".." and not rel.startswith("../"):
        return None
    parts = rel.split("/")
    ups = next((i for i, part in enumerate(parts) if part != ".."), len(parts))
    return ups, depth, "/".join(parts[ups:])


def bash_climb_leaves_drive(token: str, cwd, windows: "bool | None" = None) -> bool:
    """3.6.0.46 perms:P4 (r2): on Windows, True for a relative word whose `..` climb from `cwd` goes past the
    drive's root into a Git Bash folder that is not a drive (`cd ../../..` from `C:/a/b` is Git Bash's `/`, Git's
    install folder, while Windows stops at `C:/`). False for every other word, and elsewhere."""
    climb = _climb(token, cwd, windows)
    return climb is not None and climb[0] >= climb[1] + 1 and _msys_drive("/" + climb[2]) is None


def bash_mount_drive_path(token: str, cwd, windows: "bool | None" = None) -> "str | None":
    """3.6.0.46 perms:P4 (r2, M1): on Windows, the drive path a relative word names when its `..` climb stops short
    of the drive's root in the Windows reading but goes on with a one-letter folder, `cygdrive/<letter>` or
    `proc/` (`../../c/Users/x`): from a folder under a Git Bash mount (`/tmp` is %TEMP%) the same climb reaches
    Git Bash's `/`, so the word may be `/c/Users/x`. That path, held against the rules beside the Windows reading;
    None for every other word, and elsewhere."""
    climb = _climb(token, cwd, windows)
    if climb is None or climb[0] < 1 or climb[0] >= climb[1] + 1:
        return None
    if not re.match(r"^(?:[A-Za-z](?:/|$)|cygdrive/[A-Za-z](?:/|$)|proc/)", climb[2]):
        return None
    return _msys_drive("/" + climb[2])


_GLOB_PY_UNREAD = re.compile(r"\[[:=.]|[?*+@!]\(")  # `[[:alpha:]]`, `[[=a=]]`, extglob `@(x)`, `!(x)`
_GLOB_FIRST = re.compile(r"[*?\[]|[+@!]\(")


def bash_glob_for_python(word: str) -> str:
    """3.6.0.46 perms:P4 (r2): a bash glob word as Python's glob reads it the same: bash's `[^x]` is `[!x]` (Python
    reads `[^x]` as the set of `^` and `x`)."""
    return word.replace("[^", "[!")


def glob_unread_by_python(word: str) -> bool:
    """3.6.0.46 perms:P4 (r2): True for a glob word bash reads in a way Python's glob does not: a character class
    (`[[:alpha:]]`), an equivalence class, or an extended pattern (`@(x)`, `!(x)`, `+(x)`)."""
    return bool(_GLOB_PY_UNREAD.search(word))


def glob_literal_folder(word: str) -> str:
    """3.6.0.46 perms:P4 (r2): the folder part of a glob word before its first glob character (`/a/b/se*/k` ->
    `/a/b/`); '' when the glob starts in the word's first part."""
    m = _GLOB_FIRST.search(word)
    head = (word[:m.start()] if m else word).replace("\\", "/")
    return head[:head.rfind("/") + 1]


def expand_home_token(token: str) -> str:
    """`~` / `~/x` / `~name/x` / `$HOME/x` / `${HOME}/x` -> the home path, the way
    the shell would expand them; `~-` / `~N` (the shell's $OLDPWD and directory
    stack) -> a `$` word the callers treat as unresolved; on Windows a Git Bash
    `/c/x` -> `C:/x` (3.6.0.46 perms:P4); any other token is returned unchanged."""
    if token == "~" or token.startswith("~/"):
        return bash_drive_path(os.path.expanduser(token))
    m = _TILDE_UNKNOWN.match(token)
    if m:
        return "$OLDPWD" + token[m.end():]
    if _TILDE_USER.match(token):  # an unknown name stays as written, as the shell leaves it
        return bash_drive_path(os.path.expanduser(token))
    for prefix in ("${HOME}", "$HOME"):
        if token == prefix or token.startswith(prefix + "/"):
            return os.path.expanduser("~") + token[len(prefix):]
    return bash_drive_path(token)


def expand_pwd_token(token: str, cwd) -> str:
    """`$PWD/x` / `${PWD}/x` -> the live cwd joined with the rest; unchanged
    when the cwd is unknown (None) or the token does not start with it."""
    if cwd is None:
        return token
    for prefix in ("${PWD}", "$PWD", "~+"):  # `~+` is the shell's $PWD (3.6.0.46 perms:P4)
        if token == prefix or token.startswith(prefix + "/"):
            return str(cwd).replace("\\", "/") + token[len(prefix):]
    return token
