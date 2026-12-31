"""halo_harness.perm_words -- word-level helpers for the DENY/ASK side of
the permission engine (3.0.2.0 review fix pass, round A): `{a,b}` brace
expansion of a reader's file word, and the string a shell receives through
`-c`. Leaf module; it only finds text a shell would really use.
"""
from __future__ import annotations

import re

_SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
_C_CLUSTER_RE = re.compile(r"-[A-Za-z]*c[A-Za-z]*")


# ---- words -----------------------------------------------------------------

def brace_expand(word: str, _limit: int = 64) -> list:
    """`.{env,bak}` -> [`.env`, `.bak`] (nested groups too, at most `_limit`
    results); a word with no comma group comes back unchanged."""
    m = None
    depth = 0
    for i, c in enumerate(word):
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}" and depth:
            depth -= 1
            if depth == 0:
                m = (start, i)
                break
    if m is None:
        return [word]
    start, end = m
    inner, parts, buf, d = word[start + 1:end], [], [], 0
    for c in inner:
        if c == "," and d == 0:
            parts.append("".join(buf))
            buf = []
            continue
        d += c == "{"
        d -= c == "}" and d > 0
        buf.append(c)
    parts.append("".join(buf))
    if len(parts) < 2:
        tail = brace_expand(word[end + 1:], _limit)
        return [word[:end + 1] + t for t in tail][:_limit]
    out: list = []
    for p in parts:
        for w in brace_expand(word[:start] + p + word[end + 1:], _limit):
            out.append(w)
            if len(out) >= _limit:
                return out
    return out


_BASH_LONG = frozenset({"debug", "debugger", "dump-po-strings", "dump-strings", "help", "login", "noediting",
                        "noprofile", "norc", "posix", "pretty-print", "protected", "restricted", "verbose",
                        "version", "wordexp"})


def _shell_c_walk(tokens: list, glued: bool):
    """One reading of `SHELL [options] -c STRING`, as the shells read their own options. bash's long options stand
    first, with one dash or two (`-norc`, `--rcfile FILE`, `--init-file FILE`); then the short ones, letter by letter:
    `c` asks for the string, and an `o` or `O` takes a word as its option's name: the next word (bash, dash:
    `-eo pipefail`, `-euo pipefail`, `-O extglob`), or with `glued` the rest of its own word where there is one (zsh,
    ksh: `-oerrexit`). zsh's `--option-name` takes no word but `--emulate MODE`."""
    n, i, has_c = len(tokens), 1, False
    while i < n and tokens[i][:1] == "-":
        two = tokens[i][:2] == "--"
        name = tokens[i][2:] if two else tokens[i][1:]
        if name in ("rcfile", "init-file") or (two and name == "emulate"):
            i += 2
        elif name in _BASH_LONG:
            i += 1
        else:
            break
    while i < n and tokens[i][:1] in ("-", "+") and tokens[i] not in ("-", "--"):
        tok = tokens[i]
        i += 1
        if tok[:2] == "--":
            i += tok[2:] == "emulate"
            continue
        for k, ch in enumerate(tok[1:], 1):
            if ch == "c":
                has_c = True
            elif ch in "oO":
                if glued and k + 1 < len(tok):
                    break
                i += 1
    if tokens[i:i + 1] in (["--"], ["-"]):
        i += 1
    return tokens[i] if has_c and i < n else None


def shell_c_payloads(tokens: list) -> list:
    """3.6.0.48 (the pre-release reading): every command string `sh|bash|zsh|dash|ksh [options] -c STRING` may hand
    to the shell, [] for none. Up to 3.6.0.47 an `o` or `O` inside a cluster of options (`bash -eo pipefail -c
    '...'`) and bash's `--rcfile FILE` / `--init-file FILE` ended the reading before the `-c`, so the string met no
    deny, ask, Read or Edit rule and was not asked about as text Halo cannot scan. The shells differ on a word that
    goes on after its `o`, so both readings count, and the earlier reading with them (never fewer strings than
    before). `tokens` must start at the shell word (wrappers already stripped)."""
    if not tokens or tokens[0].replace("\\", "/").rsplit("/", 1)[-1] not in _SHELLS:
        return []
    out: list = []
    for got in (_shell_c_walk(tokens, False), _shell_c_walk(tokens, True), shell_c_payload(tokens)):
        if got and got not in out:
            out.append(got)
    return out


def shell_c_payload(tokens: list):
    """The command string `sh|bash|zsh|dash|ksh [-opts] -c STRING` (also a
    clustered `-lc`/`-ec`) hands to the shell, or None. `tokens` must start
    at the shell word (wrappers already stripped). The reading up to 3.6.0.47; `shell_c_payloads` is the whole one."""
    if not tokens or tokens[0].replace("\\", "/").rsplit("/", 1)[-1] not in _SHELLS:
        return None
    has_c = False
    i = 1
    while i < len(tokens) and tokens[i][:1] in ("-", "+") and tokens[i] not in ("-", "--"):
        tok = tokens[i]
        if _C_CLUSTER_RE.fullmatch(tok):
            has_c = True
        elif tok in ("-o", "+o", "-O", "+O"):
            i += 1
        i += 1
    if tokens[i:i + 1] == ["--"]:
        i += 1
    return tokens[i] if has_c and i < len(tokens) else None
