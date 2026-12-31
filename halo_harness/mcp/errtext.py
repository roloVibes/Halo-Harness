"""halo_harness.mcp.errtext -- scrub an MCP connect/transport error text
before it is stored on a handle, printed by `/mcp`, `halo mcp list|get`,
bugreport, or appended to the per-server log.

A configured url is expanded (`?token=${PAT}` -> the real value) before it
is connected to, so an exception raised by httpx/the SDK (for example
`Client error '401 Unauthorized' for url 'https://host/sse?token=...'`)
carries the real query string. Every address in the text is cut down to
scheme://host:port/path and credential-shaped `key=value` / bearer text
and bare keys of a known shape (`sk-...`, `ghp_...`) are masked, the same
way the rest of the MCP display already treats a url.

The cut (3.6.0.48): an address is any `scheme://` (any scheme: `redis://`,
`postgres://`, `ws://`, ...) and runs to the next white space; two or more
addresses glued together (`http://a/x,https://b/y`) are split at each later
`scheme://` and cut one by one. Each is read by `urlparse` and shown as
scheme://host:port/path, with no userinfo, `;params`, query string or
fragment; a host that holds `:` (IPv6) keeps its square brackets; a path
segment that looks random (`redact.looks_random`) reads `<redacted>`; an
address that cannot be read, or has no host, reads `scheme://<url>`. When a
quote or an opening bracket stands right before the address, the address
ends at the last matching quote or bracket of its run, and what follows is
kept, any address in it cut the same way; otherwise, of an address with no query string or fragment, closing
quotes, brackets and `.,;:!?` at its end are kept as they stand (of one with
a query string or fragment they are part of what is dropped).
`known=` values (the values Halo itself put into the server's config: its
env, headers and url) are replaced by `***` wherever they stand, first.

Where it stops: a secret neither in Halo's config nor of a known shape (a
bare key a server makes up) is shown as it stands; a value that raw white
space cut in two keeps the part after the white space.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

# 3.6.0.48 (review): a scheme is at most 32 characters, so a long run with no `://` is tried once per start, not to
# its end from every start (that took minutes on a 1 MB run); a longer run before `://` keeps its head as text.
_RUN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,31}://\S*")
_SCHEME_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,31}://")
_CLOSERS = {"'": "'", '"': '"', "(": ")", "[": "]", "<": ">", "{": "}", "`": "`"}
_TAIL_CHARS = ".,;:!?'\")]}>`"
#: Values shorter than this are never replaced as a known value (a short value would hit ordinary words).
_KNOWN_MIN = 8


def _cut_piece(piece: str) -> str:
    """One address, cut (see the module docstring)."""
    from halo_harness.mcp.doctor_probe import mask_url
    tail = ""
    if "?" not in piece and "#" not in piece:
        core = piece.rstrip(_TAIL_CHARS)
        if "://" in core and core.index("://") + 3 <= len(core):
            piece, tail = core, piece[len(core):]
    masked = mask_url(piece)
    if masked == "?":
        scheme = piece.split("://", 1)[0]
        masked = f"{scheme}://<url>"
    return masked + tail


def _cut_run(run: str, opener: str) -> str:
    closer = _CLOSERS.get(opener)
    rest = ""
    if closer:
        at = run.rfind(closer, run.index("://") + 3)
        if at >= 0:
            run, rest = run[:at], run[at:]
    starts = [m.start() for m in _SCHEME_RE.finditer(run)][1:]
    pieces, last = [], 0
    for s in starts:
        if s > last:
            pieces.append(run[last:s])
            last = s
    pieces.append(run[last:])
    # what follows the closer is cut the same way (`'https://a/x',https://u:pw@h/b`): it is shorter than the run
    return "".join(_cut_piece(p) for p in pieces) + (cut_addresses(rest) if rest else "")


def cut_addresses(text: str) -> str:
    """Every address in `text` cut (the module docstring says how); never raises (an error gives `<url>` for
    every run of the text that looked like an address)."""
    def _sub(m: "re.Match") -> str:
        try:
            opener = m.string[m.start() - 1] if m.start() > 0 else ""
            return _cut_run(m.group(0), opener)
        except Exception:
            return "<url>"
    return _RUN_RE.sub(_sub, text)


def _mask_known(text: str, known: Optional[Iterable]) -> str:
    vals = sorted({str(v) for v in (known or ()) if isinstance(v, str) and len(v) >= _KNOWN_MIN},
                  key=len, reverse=True)
    for v in vals:
        text = text.replace(v, "***")
    return text


def _mask_bare_keys(text: str) -> str:
    from halo_harness.redact import _TOKEN_PATTERNS
    for pat in _TOKEN_PATTERNS:
        text = pat.sub("***", text)
    return text


def scrub_error_text(text: Optional[str], known: Optional[Iterable] = None) -> str:
    """URL query strings / userinfo / fragments / random path segments, `known` values, credential-shaped values
    and bare keys of a known shape removed, within the limits the module's docstring gives; never raises (an error
    inside it gives `<error text hidden>`, never the text as it came)."""
    if not text:
        return ""
    try:
        from halo_harness.mcp.doctor_probe import mask_secrets
        out = _mask_known(str(text), known)
        out = cut_addresses(out)
        return _mask_bare_keys(mask_secrets(out))
    except Exception:
        return "<error text hidden>"


def config_secret_values(cfg) -> "list[str]":
    """The values Halo itself put into one MCP server's config (after `${VAR}` expansion) that a server's error
    text may echo back: every header value (and its last word, the credential of `Bearer <x>`), every env value
    whose name reads as a credential or whose value looks random, and the userinfo and query values of its url.
    Never raises; values shorter than 8 characters are left out (see `_KNOWN_MIN`)."""
    out: "list[str]" = []
    try:
        from halo_harness.redact import looks_random
        for v in (getattr(cfg, "headers", None) or {}).values():
            if isinstance(v, str):
                out.append(v)
                out.append(v.split()[-1] if v.split() else v)
        try:
            from halo_harness.mcp.manager import _looks_like_credential
        except Exception:  # noqa: BLE001
            _looks_like_credential = lambda _n: False  # noqa: E731
        for k, v in (getattr(cfg, "env", None) or {}).items():
            if isinstance(v, str) and (_looks_like_credential(str(k)) or looks_random(v)):
                out.append(v)
        url = getattr(cfg, "url", None)
        if isinstance(url, str) and url:
            from urllib.parse import parse_qsl, unquote, urlsplit
            p = urlsplit(url)
            for part in (p.username, p.password):
                if part:
                    out.extend((part, unquote(part)))
            for blob in (p.query, p.fragment):
                for _k, v in parse_qsl(blob, keep_blank_values=False):
                    out.append(v)
                for raw in re.split(r"[&;]", blob):
                    if "=" in raw:
                        out.append(raw.split("=", 1)[1])
    except Exception:  # noqa: BLE001
        pass
    return [v for v in out if isinstance(v, str) and len(v) >= _KNOWN_MIN]


def scrub_for_manager(manager, text: Optional[str], server: Optional[str] = None) -> str:
    """`scrub_error_text` with the known values of `server`'s config (of every server's when `server` is None)
    taken from an `McpManager`'s handles; never raises."""
    known: "list[str]" = []
    try:
        handles = getattr(manager, "handles", None) or {}
        hs = [handles[server]] if server is not None and server in handles else (
            list(handles.values()) if server is None else [])
        for h in hs:
            known.extend(config_secret_values(getattr(h, "config", None)))
    except Exception:  # noqa: BLE001
        pass
    return scrub_error_text(text, known=known)
