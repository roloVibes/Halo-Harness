"""halo_harness.providers.ollama -- Halo 2.0.3 round 2: host config, the
native-API GET probes (`/api/version`, `/api/tags`, `/api/show`, `/api/ps`),
the per-host catalog cache, and the context-ownership rule for the `ol:`
provider. The native `/api/chat` request builder lives in
`providers.ollama_request`; the NDJSON streaming decoder lives in
`providers.ollama_stream` -- split the same way `databricks.py`/`dbx_routing.py`
and `oai_stream.py`/`stream.py` already are, so no one file grows past the
250-line-per-write house habit while it's being built.

Design per `plans/2.0.3-ollama-round2-brief.md` "Round 2" and
`docs/harness/LOCAL-MODELS-RESEARCH.md` sections 1/2/4/7: one dialect
("ollama") reaches a local daemon, a named LAN host, or Ollama Cloud, all
through the SAME native `/api/chat` wire shape -- only `base_url` and
(cloud-only) an `Authorization: Bearer <api_key>` header differ (research
doc Q7). Halo 2.0.5 round 5 adds ONE opt-out per host entry:
`"dialect": "openai"` (an OpenAI-dialect gateway in front of Ollama) --
the `ol:` ref then rides the openai-chat machinery and this module's
catalog/probes read `/v1/models` instead (see `host_is_openai_dialect`/
`apply_host_dialect` below). Every host is addressed by name
(`ol:<model>@<hostname>`); never a literal LAN address in this file or in
any test/doc (`tests/test_privacy_scan.py`).
"""

from __future__ import annotations

import http.client
import json
import logging
import os
import socket
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Optional

log = logging.getLogger("bridge")

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
# research doc Q2: the hard outer cap Halo never requests past, regardless
# of what a model's trained context or a host's own max_ctx override claim.
HARD_CONTEXT_CAP = 131072
# research doc Q2: no fetched page gives a sane floor for "nothing else is
# known at all" (no `/api/show` yet, no host override) -- a deliberately
# conservative placeholder so a first request before the catalog has ever
# loaded still sends SOME `options.num_ctx` rather than inventing a number
# that looks authoritative; every later request on the same model uses the
# real trained context once `/api/show` has been read once.
#
# Review fix pass (finding 4): the ORIGINAL placeholder, 8192, is below
# Halo's own measured minimum prompt cost (plans/2.0.3-release-notes-for-
# fix-pass.md round 3: "a one-word turn on a 27B model ... costs about
# 10.2k prompt tokens", built-in tool definitions plus the system prompt,
# before the user says anything) -- every fallback-path request therefore
# overflowed on its FIRST attempt, every single time, forcing the retry
# in `providers.stream` to fire unconditionally. 16384 comfortably covers
# that measured floor with room for an actual reply; shrinking the prompt
# itself (compact tool descriptions, a reduced built-in set per context
# class) is the round 6 decision's own "moved to 2.0.6 hardening" scope
# (same file), not reopened here -- this is only the placeholder NUMBER.
FALLBACK_NUM_CTX = 16384
# Round 5b MUST-FIX (plans/2.0.3-release-notes-for-fix-pass.md, the LAN-
# host live run): a REMOTE host with NOTHING known at all (no host.max_ctx,
# no learned cap, no live fit estimate) used to fall through to
# HARD_CONTEXT_CAP (131072) and load a 30B MoE partially offloaded on a
# 24 GB card. A remote host can't get an OS-level GPU read (no `ssh`
# configured) the way a local host always can, so "nothing known" is a
# real, common outcome for it in a way it mostly isn't locally -- 32768 is
# the conservative default `resolve_num_ctx_and_source` substitutes for
# the hard cap in that one specific case; `ollama.hosts[].max_ctx` is the
# documented explicit override when an operator wants something else.
REMOTE_UNKNOWN_DEFAULT_NUM_CTX = 32768
# research doc section 6: compaction trigger for a local route, same 75% of
# num_ctx the 2.0.5 brief's Phase 1 specifies.
COMPACTION_TRIGGER_FRACTION = 0.75
_CATALOG_TTL_S = 30.0
_READ_TIMEOUT_S = 10.0
_VERSION_PROBE_TIMEOUT_S = 1.5


@dataclass(frozen=True)
class OllamaHost:
    """One entry of `ollama.hosts` (`~/.halo/config.json`). `url` always
    carries a scheme (`http://`/`https://`) -- a bare `host:port` from
    `OLLAMA_HOST` is normalized to `http://host:port` at resolve time, never
    stored bare. `api_key`, when set, is sent as `Authorization: Bearer
    <api_key>` on every request to this host (Ollama Cloud; research doc
    Q7) -- every other host is unauthenticated BY DEFINITION (research doc
    section 4: "no authentication exists in Ollama itself"), never assumed
    to have one."""
    name: str
    url: str
    default: bool = False
    keep_alive: Optional[str] = None
    max_ctx: Optional[int] = None
    num_parallel_hint: Optional[int] = None
    api_key: Optional[str] = field(default=None, repr=False)  # 3.6.0.34 C2: never in a repr (a log line, an error)
    # Round 5b: a hint for this host's `OLLAMA_KV_CACHE_TYPE` server flag
    # (docs.ollama.com/faq.md: "f16" (default), "q8_0", "q4_0" -- Ollama
    # exposes no per-model readback of what's actually running, so this is
    # a HINT the operator sets to match their own server config, never
    # auto-detected). `None`/unrecognized falls back to f16 in
    # `providers.ollama_fit.kv_bytes_per_elem_for` -- the conservative
    # choice (never under-estimates memory the way guessing a smaller
    # quantized type for an f16 host would).
    kv_cache_type: Optional[str] = None
    # Round 5b: `"user@host"` for an OPTIONAL ssh GPU read on a remote
    # host (`providers.ollama_hw.probe_remote_gpu_memory`) -- never
    # required, never prompted for; `None` (the default) leaves this
    # host's fit estimate exactly as before (its own `/api/ps` only).
    ssh: Optional[str] = None
    # Halo 2.0.3 fix pass C-1 (review finding 1): an explicit "this host
    # is local" marker the user sets in config.json (`offline_ok: true`)
    # -- the one escape hatch `providers.http.allowlisted_local_hosts`
    # honours for a host whose URL is neither a private/loopback IP
    # literal nor a bare/`.local` name (e.g. a self-hosted box reachable
    # only by a real DNS name the user knows is their own). Never set by
    # anything in this harness itself; false by default, same as every
    # other local/LAN host before this field existed.
    offline_ok: bool = False
    # Halo 2.0.5 round 5: `"openai"` opts this host entry into the OpenAI
    # dialect -- an OpenAI-dialect GATEWAY in front of Ollama (a no-think
    # proxy serving only `/v1/chat/completions` + `/v1/models`, with the
    # entry's own `api_key` as its bearer) can then be used as an `ol:`
    # host: requests ride `providers.http.call_openai_chat` and the
    # catalog/enumeration read is `GET /v1/models`, both with this host's
    # own url/api_key. `None` (or any unrecognized value -- see
    # `_parse_dialect_field`) keeps the native `/api/chat` dialect
    # exactly as before this field existed; only the literal "openai"
    # (case-insensitive) means the OpenAI dialect.
    dialect: Optional[str] = None
    # Halo 3.3.5.0 R3: True on the ONE host `resolve_ollama_hosts` makes up
    # from `OLLAMA_HOST` / 127.0.0.1:11434 when `ollama.hosts` is empty --
    # under BRIDGE_TEST_NO_BACKGROUND_NET no catalog reader reads it
    # (providers/ollama_guard.py). Not part of equality.
    synthesized: bool = field(default=False, compare=False)


def _parse_dialect_field(raw) -> Optional[str]:
    """Halo 2.0.5 round 5: the `ollama.hosts[].dialect` value, stripped and
    lowercased. Only the literal "openai" changes any behavior
    (`host_is_openai_dialect`); any OTHER non-empty value is kept as-is so
    `halo doctor`'s ollama check can NAME it in its WARN line while the
    entry falls back to the native dialect everywhere else. `None`/blank/
    non-string -> `None` (native, the pre-2.0.5 behavior exactly)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    return raw.strip().lower()


def _normalize_host_url(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return DEFAULT_OLLAMA_URL
    if "://" not in raw:
        raw = f"http://{raw}"
    return raw.rstrip("/")


def connectable_url(raw: str) -> str:
    """jb10: the address to CONNECT to for an address a server LISTENS on. `OLLAMA_HOST=0.0.0.0:11434` (or `[::]`)
    tells Ollama to serve every address; a client connecting to it fails on Windows (WinError 10049), so it is the
    same port on 127.0.0.1. Anything else is `_normalize_host_url` unchanged."""
    url = _normalize_host_url(raw)
    parsed = urllib.parse.urlparse(url)
    if parsed.hostname not in ("0.0.0.0", "::"):
        return url
    try:
        port = parsed.port
    except ValueError:
        return url
    return f"{parsed.scheme}://127.0.0.1" + (f":{port}" if port else "") + parsed.path.rstrip("/")


def normalize_ollama_model_name(name: Optional[str]) -> Optional[str]:
    """Halo 2.0.3 round 5c FIX PASS (live run): Ollama's own tag
    convention -- a name with no explicit `:<tag>` means `:latest`.
    Confirmed live: `halo local import <gguf> --name halo-live-test` (no
    tag) is stored by Ollama as `halo-live-test:latest`, so `/api/tags`/
    `/api/ps` both report THAT name back -- a bare `ol:halo-live-test`
    ref then failed to match its own catalog/loaded-model row anywhere
    names were compared by raw string equality, silently losing the
    trained-context lookup and falling back to the conservative 8192
    default, which then overflowed on a real prompt. `None`/empty is
    returned as-is (nothing to normalize)."""
    if not name:
        return name
    return name if ":" in name else f"{name}:latest"


def ollama_names_match(a: Optional[str], b: Optional[str]) -> bool:
    """The ONE helper every Ollama name comparison in this codebase must
    go through (catalog lookup, trained-context lookup, the fit
    estimate's `/api/ps` matching, VRAM-aware role checks, calibration,
    panel rows, `/local`) -- comparing raw strings directly silently
    misses an untagged ref against its own `:latest`-qualified catalog/
    loaded-model row (this fix pass's own root cause). `False` when
    either side is empty/None -- never a vacuous match."""
    if not a or not b:
        return False
    return normalize_ollama_model_name(a) == normalize_ollama_model_name(b)


def _resolve_secret_field(d: dict, *, plain_key: str, env_key: str) -> Optional[str]:
    """Halo 2.0.3 fix pass C-1 (review finding 16): `env_key` (e.g.
    `"api_key_env"`), when set to a non-empty variable NAME, wins -- the
    real secret lives in the shared env file (`init_providers.py`'s own
    `save_tab_credentials`, loaded into `os.environ` by `providers.config.
    load_provider_env_files()`), and config.json only ever keeps the name
    that points at it. Falls back to `plain_key` (e.g. `"api_key"`) so an
    existing PLAINTEXT value written before this fix still works --
    "migrated" the next time that entry is saved again, never rewritten
    just by being read."""
    env_name = d.get(env_key)
    if isinstance(env_name, str) and env_name:
        import os
        value = os.environ.get(env_name)
        if value:
            return value
    plain = d.get(plain_key)
    return plain if isinstance(plain, str) and plain else None


def _marked_key(d: dict) -> Optional[str]:
    """3.6.0.34 C2 (his decision: authenticated local hosts): an entry HE marked for hand-outs (`hand_out: true`) whose
    key name (`api_key_env`) is not loaded into this process -- a hand-out worker loads no key into its environment
    (providers.config._load_for_a_worker) -- gets its key read purely from Halo's env file, held only in this host's
    object (the provider layer): never in os.environ, a command line, a file Halo writes, a prompt or a log."""
    name = d.get("api_key_env")
    if d.get("hand_out") is not True or not isinstance(name, str) or not name:
        return None
    try:
        from halo_harness.providers.config import _parse_env_file
        from halo_harness.config.paths import env_file_path
        return _parse_env_file(env_file_path()).get(name) or None
    except Exception:
        return None


# jf-connect: a saved 0.0.0.0 / [::] host url is read as 127.0.0.1 on Windows only. There a connect to it never
# worked (WinError 10049), so nothing was ever recorded under it. On Linux and macOS it reaches the local server,
# so 3.6.0.0 used it and keyed its calibrations (learned window, prompt speed) by that exact url: it is read as
# saved there, as in 3.6.0.0. Tests set the constant.
_HEAL_LISTEN_URL_AT_READ = os.name == "nt"


def _host_from_dict(d: dict) -> Optional[OllamaHost]:
    url = d.get("url")
    if not isinstance(url, str) or not url:
        return None
    name = d.get("name") if isinstance(d.get("name"), str) and d.get("name") else url
    try:
        urllib.parse.urlparse(_normalize_host_url(url)).port
    except ValueError:
        log.debug("ollama: skipped a config.json ollama.hosts entry with an unusable url (name=%r)", name)
        return None
    max_ctx = d.get("max_ctx")
    num_parallel_hint = d.get("num_parallel_hint")
    return OllamaHost(  # 3.6.0.1: on Windows a listen address saved as the url (0.0.0.0 / [::]) is read as 127.0.0.1
        name=name, url=connectable_url(url) if _HEAL_LISTEN_URL_AT_READ else _normalize_host_url(url),
        default=bool(d.get("default", False)),
        keep_alive=d.get("keep_alive") if isinstance(d.get("keep_alive"), str) else None,
        max_ctx=int(max_ctx) if isinstance(max_ctx, (int, float)) and not isinstance(max_ctx, bool) else None,
        num_parallel_hint=(int(num_parallel_hint)
                           if isinstance(num_parallel_hint, (int, float)) and not isinstance(num_parallel_hint, bool)
                           else None),
        api_key=_resolve_secret_field(d, plain_key="api_key", env_key="api_key_env") or _marked_key(d),
        kv_cache_type=d.get("kv_cache_type") if isinstance(d.get("kv_cache_type"), str) and d.get("kv_cache_type")
        else None,
        ssh=d.get("ssh") if isinstance(d.get("ssh"), str) and d.get("ssh") else None,
        offline_ok=bool(d.get("offline_ok", False)),
        dialect=_parse_dialect_field(d.get("dialect")),
    )


def resolve_ollama_hosts(env: Optional[dict] = None) -> "list[OllamaHost]":
    """`ollama.hosts` from `~/.halo/config.json` (list of `{name, url,
    default, keep_alive, max_ctx, num_parallel_hint, api_key}`); when that
    list is empty/absent, synthesizes exactly ONE default host from
    `OLLAMA_HOST` (research doc section 4's documented env var; a bare
    `host:port` is normalized to a full URL, never assumed to already carry
    a scheme) falling back to `127.0.0.1:11434` (Ollama's own documented
    default when `OLLAMA_HOST` is unset), and -- convenience, not in the
    brief's own config-key list but matching research doc Q7's documented
    Ollama Cloud var -- an ambient `OLLAMA_API_KEY` becomes that ONE
    synthesized host's `api_key` so a cloud-only setup (`OLLAMA_HOST=https://
    ollama.com`, `OLLAMA_API_KEY=...`, nothing in config.json yet) works with
    zero `halo config set` calls. Never raises; a malformed config entry
    (no `url`) is skipped, logged at DEBUG."""
    import os
    env = env if env is not None else os.environ
    from halo_harness.theme import get_config_value
    from halo_harness.providers.ollama_key_migrate import migrate  # 3.3.13.1: a key VALUE moves to the env file
    raw_hosts = migrate(get_config_value("ollama.hosts", default=None))
    hosts: "list[OllamaHost]" = []
    if isinstance(raw_hosts, list):
        for entry in raw_hosts:
            if isinstance(entry, dict):
                host = _host_from_dict(entry)
                if host is not None:
                    hosts.append(host)
                else:
                    # Halo 2.0.3 fix pass C-1 (review finding 17): never
                    # %r the whole entry -- it may carry a plaintext
                    # api_key. Log the entry's own name only.
                    log.debug("ollama: skipped a config.json ollama.hosts entry with no url (name=%r)",
                              entry.get("name") if isinstance(entry, dict) else None)
    if hosts:
        return hosts
    url = connectable_url(env.get("OLLAMA_HOST") or DEFAULT_OLLAMA_URL)
    api_key = env.get("OLLAMA_API_KEY") or None
    return [OllamaHost(name="default", url=url, default=True, api_key=api_key, synthesized=True)]


def resolve_ollama_host(name: Optional[str] = None, env: Optional[dict] = None) -> Optional[OllamaHost]:
    """The host `ol:<model>@<name>` (or bare `ol:<model>`, `name=None`)
    selects: an exact (case-insensitive) name match, else the entry with
    `default: true`, else the first configured entry, else None only when
    `resolve_ollama_hosts` itself returned an empty list (never happens
    today -- it always synthesizes at least one -- but a caller should not
    have to assume that)."""
    hosts = resolve_ollama_hosts(env)
    if not hosts:
        return None
    if name:
        for h in hosts:
            if h.name.lower() == name.lower():
                return h
        return None
    for h in hosts:
        if h.default:
            return h
    return hosts[0]


def host_is_openai_dialect(host: Optional[OllamaHost]) -> bool:
    """Halo 2.0.5 round 5: True only when `host.dialect` is exactly
    "openai" (the one value `_parse_dialect_field` and the docs treat as
    the OpenAI-dialect opt-in). Every other value -- `None` (the default)
    or an unrecognized string -- is native, so a typo'd config value can
    never half-switch a host onto the wrong wire shape: it just falls
    back to native with a doctor WARN naming the value."""
    return host is not None and bool(host.dialect) and str(host.dialect).strip().lower() == "openai"


def openai_base_url_for_host(host: OllamaHost) -> Optional[str]:
    """Halo 2.0.5 round 5: the base_url the openai-chat machinery needs
    for an OpenAI-dialect host -- `providers.http.call_openai_chat` posts
    `<base_url>/chat/completions`, so the host entry's own `url` (a bare
    `http://host:port`, the same shape every native entry uses) gains a
    `/v1` segment here; an entry that already ends in `/v1` is used
    verbatim. `None` for every native host (the caller keeps `host.url`,
    the pre-2.0.5 behavior exactly)."""
    if not host_is_openai_dialect(host):
        return None
    base = (host.url or "").rstrip("/")
    return base if base.endswith("/v1") else f"{base}/v1"


def apply_host_dialect(ref, env: Optional[dict] = None):
    """Halo 2.0.5 round 5: the ONE ModelRef.dialect override point for an
    `ol:` ref on an OpenAI-dialect host. `parse_model_ref` is pure
    routes-only (it cannot see `~/.halo/config.json`), so the "which wire
    shape does this host speak" decision is made HERE, where the host
    entry is already resolved: a ref whose named host entry sets
    `dialect: "openai"` comes back with `dialect="openai-chat"` (a fresh
    dataclass via `dataclasses.replace`, never a mutation), so every
    Route built from it -- `Session.__init__`/`set_model`/
    `call_small_model`/the compaction override -- dispatches through
    `call_openai_chat` with this host's own url/key (`headless.
    _resolve_creds` builds those creds the same way).

    Identity-preserving for every other ref (the SAME object comes back,
    never a copy): `call_small_model` compares `ref is self.model_ref`
    and must keep seeing the main model as itself. Idempotent -- a ref
    already carrying "openai-chat" comes back unchanged, so a ref
    overridden once at Session construction survives a second application
    with its identity intact. The native default is NEVER touched:
    `dialect` unset, a native entry, or an unrecognized value all keep
    the parse-time "ollama" dialect exactly as before this round."""
    if getattr(ref, "provider", None) != "ollama":
        return ref
    if getattr(ref, "dialect", None) == "openai-chat":
        return ref
    host = resolve_ollama_host(getattr(ref, "host", None), env)
    if not host_is_openai_dialect(host):
        return ref
    import dataclasses
    return dataclasses.replace(ref, dialect="openai-chat")


# research doc section 1/6: gpt-oss is the only model documented with
# GRADED think levels (low/medium/high); qwen3 and deepseek-r1 are
# documented thinking-capable but bool-only as far as the fetched docs
# showed. Substring match on the bare model id/tag -- same coarse style
# `profiles.model_family` already uses, not a model_table.json row (that
# table has no Ollama-host rows at all).
_GPT_OSS_EFFORT_TO_THINK = {
    # Review fix pass (finding 16): "none"/"minimal" (valid after an oai:
    # session carries its own effort value across) used to fall through
    # `.get(effort, "high")` straight to the GRADED "high" level -- the
    # exact opposite of "off". Both now map to gpt-oss's own lowest graded
    # level, "low" (gpt-oss has no bool-off equivalent; the fix text's own
    # "map none/minimal/low to False" means THIS model family's "low").
    "none": "low", "minimal": "low", "low": "low", "medium": "medium", "high": "high", "xhigh": "high", "max": "high",
}
# Review fix pass (finding 16): every bool-only (non-gpt-oss) effort value
# that must map to `think: False` -- the old rule was `effort != "low"`,
# which left "none"/"minimal" mapping to True (thinking ON) right alongside
# "medium"/"high"/etc.
_THINKING_OFF_EFFORTS = ("low", "none", "minimal")


def think_value_for_effort(effort: Optional[str], model_id: str, *, supports_thinking: bool = True):
    """The `think` field's value for one request (`True`/`False`/a graded
    level string/`None` to omit the field, i.e. "use the model's own
    default" per research doc section 1). `effort is None` (nothing
    configured anywhere) omits the field entirely rather than guessing a
    value the user never asked for. gpt-oss gets its own three graded
    levels; every other model is bool-only -- off for low effort (research
    doc section 6: "off for low effort on models that default to thinking"),
    on for medium and above. This bypasses `providers.profiles.map_effort`/
    `clamp_effort` entirely -- those build `reasoning_effort`/`thinking.
    budget_tokens` fields that don't exist on this dialect's wire shape.

    Review fix pass (finding 16): `supports_thinking` (default `True`,
    "benefit of the doubt" for a caller with no catalog to check against --
    this bare dialect-level builder never fetches one itself; `agent/
    loop.py`'s `_build_ollama_body_for_ref` is the one real caller that
    resolves it from the catalog row's own declared `capabilities` list
    and passes the real answer) OMITS the field entirely, same as `effort
    is None`, when it is `False` -- a model without the `thinking`
    capability (qwen3-coder, llama, gemma, mistral) never gets sent
    `think` at all; Ollama answers that with a 400 "does not support
    thinking" otherwise. `none`/`minimal` (valid after an `oai:`
    session carries its own effort value across) now map OFF exactly like
    `low` -- see `_THINKING_OFF_EFFORTS`/`_GPT_OSS_EFFORT_TO_THINK`."""
    if not effort or not supports_thinking:
        return None
    low = (model_id or "").lower()
    if "gpt-oss" in low:
        return _GPT_OSS_EFFORT_TO_THINK.get(effort, "high")
    return effort not in _THINKING_OFF_EFFORTS


def resolve_num_ctx_and_source(trained_context: Optional[int], host_max_ctx: Optional[int] = None,
                                fit_estimate=None, *, hard_cap: int = HARD_CONTEXT_CAP,
                                fallback_when_unknown: int = FALLBACK_NUM_CTX,
                                learned_cap: Optional[int] = None, remote: bool = False,
                                remote_unknown_ceiling: int = REMOTE_UNKNOWN_DEFAULT_NUM_CTX,
                                recorded_does_not_fit: bool = False, cpu_only: bool = False,
                                fit_source: str = "fit estimate"):
    """Round 2/3's context-ownership rule, extended by round 5b with a
    learned calibration cap and a conservative remote-unknown ceiling,
    and by the review fix pass (findings 5/6) below -- returns `(num_ctx,
    source)` where `source` is ONE short phrase naming whichever
    candidate actually won ("learned cap", "fit estimate", "host
    max_ctx", "fallback", "trained context", "remote default",
    "conservative default", or "hard cap"); `compute_num_ctx` below is
    the number-only wrapper every pre-5b caller keeps using unchanged.

    Every candidate that's actually known is a SIMULTANEOUS entry in one
    `min(...)` -- never an elif-style override chain where a bigger
    `host_max_ctx`/`learned_cap` could win over a SMALLER live
    `fit_estimate` (that would risk the exact overload this whole round
    exists to prevent):

    - Review fix pass (finding 6): `learned_cap` (`halo ollama
      calibrate`'s own measured ground truth) used to REPLACE
      `fit_estimate` entirely once known -- a stale cap measured on an
      idle GPU then kept winning once something ELSE (an image server, a
      media transcoder) later held some of that VRAM, loading the
      session partially offloaded. `learned_cap` and `fit_estimate` are
      now BOTH independent candidates in the same `min(...)` whenever
      `fit_estimate` is a real positive int -- whichever is actually
      smaller right now wins, exactly the "never lets a bigger ... win
      over a SMALLER live fit_estimate" rule this docstring already
      claimed (the one that LOSES here is the OLDER "REPLACES... a
      measured fact always outranks a computed guess" claim just above
      it, which this fix removes: it was never true against a smaller
      live reading and the code didn't match it either). `fit_estimate
      is WEIGHTS_DO_NOT_FIT` still contributes nothing numeric (it is
      not a positive int) -- there is no live reading to compare the cap
      against in that case, so the measured cap is free to stand alone.
    - A REMOTE host (`remote=True`) with NOTHING ELSE known at all (no
      `host_max_ctx`, no usable fit/learned-cap candidate, no recorded
      does-not-fit) gets `remote_unknown_ceiling` (32768) as an EXTRA
      candidate alongside `hard_cap` (131072) -- never REPLACING
      `hard_cap` (`min` picks the smaller 32768 regardless), so an
      operator who sets `host_max_ctx` bigger than 32768 still gets
      exactly that, still never past 131072.
    - Review fix pass (finding 5): a LOCAL host with nothing known gets
      the SAME treatment, not the trained_context/hard_cap this used to
      silently fall through to -- "local" was never a reason to assume a
      usable OS GPU-memory reading exists (a CPU-only box, a VM, AMD on
      Windows with no rocm-smi, Intel, Linux AMD via sysfs all read as
      "nothing known" here too). `cpu_only=True` (the caller positively
      knows this box has no GPU at all, not just "couldn't read" one)
      tightens that local default to 8192 instead of 32768 -- a CPU-only
      box pays for KV cache out of system RAM, not a GPU's own budget.
    - Review fix pass (finding 5): `recorded_does_not_fit=True` (a prior
      `halo ollama calibrate`/auto-calibration attempt measured this
      model does NOT fit even at the calibration floor, recorded on
      disk) is treated exactly like a live `WEIGHTS_DO_NOT_FIT` reading
      -- `fallback_when_unknown` joins the pool instead of the model a
      measurement already proved doesn't fit getting the largest window
      available. Like the live sentinel, a `learned_cap` (proof it DOES
      fit at some size) still overrides a stale does-not-fit record.

    `fit_estimate` is one of three things: a positive int (an ordinary
    candidate), `None` (genuinely unknown -- simply skipped), or
    `providers.ollama_fit.WEIGHTS_DO_NOT_FIT` (round 3 fix pass: a model
    whose own WEIGHTS don't fit in free memory -- `fallback_when_unknown`
    joins the pool instead of the hard cap being left to win, UNLESS
    `learned_cap` is also known, in which case the measured ground truth
    that it DOES fit at some size wins outright and the fallback is never
    added at all). When `trained_context` itself is unknown, ALSO falls
    back to `fallback_when_unknown`. Always >= 1, never raises."""
    from halo_harness.providers.ollama_fit import WEIGHTS_DO_NOT_FIT
    weights_do_not_fit = fit_estimate is WEIGHTS_DO_NOT_FIT
    has_learned = isinstance(learned_cap, int) and not isinstance(learned_cap, bool) and learned_cap > 0
    fit_candidate = (fit_estimate if isinstance(fit_estimate, int) and not isinstance(fit_estimate, bool)
                      and fit_estimate > 0 else None)
    does_not_fit = (weights_do_not_fit or bool(recorded_does_not_fit)) and not has_learned
    has_host_max = isinstance(host_max_ctx, int) and not isinstance(host_max_ctx, bool) and host_max_ctx > 0
    nothing_known = not has_host_max and not has_learned and fit_candidate is None and not does_not_fit
    candidates = [(hard_cap, "hard cap")]
    if isinstance(trained_context, int) and not isinstance(trained_context, bool) and trained_context > 0:
        candidates.append((trained_context, "trained context"))
    if has_host_max:
        candidates.append((host_max_ctx, "host max_ctx"))
    if fit_candidate is not None:
        # 3.6.0.20 E2: `fit_source` names an observation that raised the estimate (ollama_hw.observed_floor)
        candidates.append((fit_candidate, fit_source if fit_source in ("learned cap", "seen to fit") else "fit estimate"))
    if has_learned:
        candidates.append((learned_cap, "learned cap"))
    if nothing_known:
        if remote:
            candidates.append((remote_unknown_ceiling, "remote default"))
        else:
            candidates.append((8192 if cpu_only else remote_unknown_ceiling, "conservative default"))
    if trained_context is None or does_not_fit:
        candidates.append((fallback_when_unknown, "fallback"))
    value = min(v for v, _ in candidates)
    priority = ("learned cap", "seen to fit", "fit estimate", "host max_ctx", "fallback", "trained context",
                "remote default", "conservative default", "hard cap")
    label = min((l for v, l in candidates if v == value), key=priority.index)
    return max(1, value), label


def compute_num_ctx(trained_context: Optional[int], host_max_ctx: Optional[int] = None,
                     fit_estimate=None, *, hard_cap: int = HARD_CONTEXT_CAP,
                     fallback_when_unknown: int = FALLBACK_NUM_CTX,
                     learned_cap: Optional[int] = None, remote: bool = False,
                     remote_unknown_ceiling: int = REMOTE_UNKNOWN_DEFAULT_NUM_CTX,
                     recorded_does_not_fit: bool = False, cpu_only: bool = False) -> int:
    """The number-only wrapper around `resolve_num_ctx_and_source` -- see
    that function's own docstring for the full rule. Every pre-5b caller
    (three positional args, no `learned_cap`/`remote`) gets EXACTLY the
    same number as before; this is additive, not a breaking change."""
    value, _source = resolve_num_ctx_and_source(
        trained_context, host_max_ctx, fit_estimate, hard_cap=hard_cap,
        fallback_when_unknown=fallback_when_unknown, learned_cap=learned_cap, remote=remote,
        remote_unknown_ceiling=remote_unknown_ceiling, recorded_does_not_fit=recorded_does_not_fit,
        cpu_only=cpu_only,
    )
    return value


def ollama_overflow_retry_ceiling(*, trained_context: Optional[int] = None, host_max_ctx: Optional[int] = None,
                                   fit_estimate=None, learned_cap: Optional[int] = None, remote: bool = False,
                                   hard_cap: int = HARD_CONTEXT_CAP, fallback_when_unknown: int = FALLBACK_NUM_CTX,
                                   remote_unknown_ceiling: int = REMOTE_UNKNOWN_DEFAULT_NUM_CTX,
                                   recorded_does_not_fit: bool = False, cpu_only: bool = False) -> int:
    """Halo 2.0.3 round 5c FIX PASS: the retry ceiling `providers.stream.
    _run_phase1_ollama`'s "prompt exceeds num_ctx" 400 handler checks
    before asking for a bigger window.

    Review fix pass (finding 4): this used to be `min(learned_cap,
    host_max_ctx, fit_estimate, hard_cap)` ONLY -- `trained_context`, the
    remote-unknown default, and the weights-do-not-fit/trained-unknown
    fallback were left out of the `min`, on the theory (recorded in the
    old docstring here and on `providers.stream.CompletionRequest.
    ollama_ctx_retry_ceiling`) that including them risked asking PAST
    them. That reasoning was backwards: leaving a smaller bound OUT of a
    `min(...)` is exactly what lets the result exceed it -- a remote host
    with nothing known could retry up to `hard_cap` (131072) instead of
    staying at `remote_unknown_ceiling` (32768), a weights-do-not-fit
    model could retry past `fallback_when_unknown`, and a model could
    retry past its own `trained_context`. Delegates to `resolve_num_ctx_
    and_source` -- the EXACT SAME candidate set (and the exact same
    "measured learned_cap outranks a computed fit_estimate, but never
    bypasses trained_context/hard_cap" rule) that decided the CURRENT
    `options.num_ctx` in the first place, so the ceiling this returns can
    never license a number the initial decision itself would have
    refused. `_ollama_overflow_retry_num_ctx` is what actually sizes the
    retry within this ceiling, from the server's own reported prompt
    size -- see that function's own docstring for why a retry can still
    fire even when the ceiling equals the number already sent (a model
    resident at a SMALLER context than this decision now allows, e.g.
    loaded earlier under a more conservative read).

    Halo 3.2.3.0 R1: the prompt floor (`providers.ollama_prompt`) raises
    `num_ctx` above the smaller `min()` candidates (a saved cap, the
    remote default, a fallback) up to the trained context / the memory
    estimate / `host_max_ctx` / the hard cap; the retry ceiling is that
    same `window_ceiling`, never below the `min()` itself."""
    from halo_harness.providers.ollama_prompt import window_ceiling
    value, _source = resolve_num_ctx_and_source(
        trained_context, host_max_ctx, fit_estimate, hard_cap=hard_cap,
        fallback_when_unknown=fallback_when_unknown, learned_cap=learned_cap, remote=remote,
        remote_unknown_ceiling=remote_unknown_ceiling, recorded_does_not_fit=recorded_does_not_fit,
        cpu_only=cpu_only,
    )
    fit_int = fit_estimate if isinstance(fit_estimate, int) and not isinstance(fit_estimate, bool) else None
    return max(value, window_ceiling(trained_context=trained_context, fit_estimate=fit_int,
                                     host_max_ctx=host_max_ctx, hard_cap=hard_cap))


# Review fix pass (finding 4), "remember a successful retry for the rest
# of the session": process-lifetime only, keyed by (host base_url, the
# exact wire model string) -- NEVER persisted to disk (that's `halo ollama
# calibrate`'s own on-disk ground truth, a different store with its own
# digest/version gating, round 2.0.5+ territory). A model that needed a
# bigger `num_ctx` than this decision chain would otherwise compute once
# this session should not repeat the overflow-400-then-retry round trip
# on its very next turn too -- `providers.agent.loop._build_ollama_body_
# for_ref` folds a remembered value in as an EXTRA learned_cap-like
# candidate (never bypassing trained_context/hard_cap -- it still only
# ever competes in the same `min(...)` as everything else).
_RETRY_MEMORY_LOCK = threading.Lock()
_remembered_retry_num_ctx: "dict[tuple[str, str], int]" = {}


def remember_ollama_retry_num_ctx(host_base_url: str, model: str, num_ctx: int) -> None:
    """Records that `model` on `host_base_url` was just proven to run at
    `num_ctx` by a successful overflow retry. Never raises; silently a
    no-op for a non-positive/non-int `num_ctx` or a falsy key."""
    if not host_base_url or not model:
        return
    if not isinstance(num_ctx, int) or isinstance(num_ctx, bool) or num_ctx <= 0:
        return
    with _RETRY_MEMORY_LOCK:
        _remembered_retry_num_ctx[(host_base_url, model)] = num_ctx


def lookup_remembered_ollama_retry_num_ctx(host_base_url: str, model: str) -> Optional[int]:
    """The remembered num_ctx for `(host_base_url, model)`, or `None` --
    never raises."""
    with _RETRY_MEMORY_LOCK:
        return _remembered_retry_num_ctx.get((host_base_url, model))


def reset_remembered_ollama_retries() -> None:
    """Test seam: clears every remembered retry -- this is process-global
    state, so a hermetic test that exercises it must reset it first."""
    with _RETRY_MEMORY_LOCK:
        _remembered_retry_num_ctx.clear()


def compaction_trigger_tokens(num_ctx: int) -> int:
    """75% of `num_ctx` (research doc section 6) -- the same local-route
    compaction trigger the 2.0.5 brief's Phase 1 specifies, computed from
    whatever `num_ctx` THIS request actually sent rather than a second,
    possibly-stale copy of the context math. 3.3.4.0 R3: the session loop
    never called this one; its per-model trigger before the call is
    `agent/ollama_window_steward.compact_due` (a profile's `compact_at`)."""
    return max(1, int(num_ctx * COMPACTION_TRIGGER_FRACTION))


def _auth_headers(host: OllamaHost) -> dict:
    return {"Authorization": f"Bearer {host.api_key}"} if host.api_key else {}


def _get_json(host: OllamaHost, path: str, *, timeout: float = _READ_TIMEOUT_S,
               method: str = "GET", body: Optional[dict] = None):
    """One-shot GET/POST + JSON-decode against `host.url + path`; returns
    the parsed body on a 200, `None` on ANY failure (connect error, non-200,
    bad JSON) -- every caller here is a best-effort probe/catalog read,
    never a turn-blocking call, so "couldn't reach it" and "reached it but
    said something odd" both just mean "nothing to report" rather than an
    exception a background thread would have to catch anyway.
    `request_json` below is the same call with the failure kind kept."""
    return request_json(host, path, timeout=timeout, method=method, body=body).body


@dataclass(frozen=True)
class JsonReply:
    """One `request_json` answer: `body` on a 200, else `None` with
    `failure` = "timeout" (the socket read ran past `timeout`),
    "unreachable" (the connect phase failed), "http" (a non-200, `status`
    set), "unreadable" (a 200 that is not JSON -- a proxy's page; `error`
    holds its first words; 3.6.0.0 R8 fix pass) or "error" (a malformed
    response, a dropped connection). 3.3.6.0 R6: `error` is the server's own
    `error` text of a non-200 (the vision probe reads it)."""
    body: object = None
    failure: Optional[str] = None
    status: Optional[int] = None
    error: Optional[str] = None


def _error_text(raw: bytes) -> Optional[str]:
    try:
        got = json.loads(raw.decode("utf-8", "replace")) if raw else None
    except ValueError:
        return raw.decode("utf-8", "replace")[:300] if raw else None
    return str(got.get("error"))[:300] if isinstance(got, dict) and got.get("error") else None


def request_json(host: OllamaHost, path: str, *, timeout: float = _READ_TIMEOUT_S,
                 method: str = "GET", body: Optional[dict] = None) -> JsonReply:
    """`_get_json` with the failure kind visible (Halo 3.2.3.0 R1: a
    calibration load that ran out of its budget is "unknown", never "the
    model is not resident"). Never raises."""
    from halo_harness.providers.http import UpstreamConnectError, open_upstream
    full_path = path
    conn = None
    try:
        # Parsed inside the try: a non-numeric port or an unbalanced IPv6
        # bracket raises ValueError, which is one more "nothing to report".
        parsed = urllib.parse.urlparse(host.url)
        hostname = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        tls = parsed.scheme == "https"
        full_path = parsed.path.rstrip("/") + path
        headers = {"Accept-Encoding": "identity", "Content-Type": "application/json"}
        headers.update(_auth_headers(host))
        body_bytes = json.dumps(body).encode("utf-8") if body is not None else None
        conn = open_upstream(hostname, port, tls, connect_timeout=timeout)
        if conn.sock:
            conn.sock.settimeout(timeout)
        conn.request(method, full_path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        if resp.status != 200:
            log.debug("ollama: %s %s -> HTTP %s", method, full_path, resp.status)
            return JsonReply(failure="http", status=resp.status, error=_error_text(raw))
        try:
            return JsonReply(body=json.loads(raw.decode("utf-8", "replace")) if raw else {}, status=200)
        except ValueError:
            # 3.6.0.0 R8 fix pass M2: the server answered, with something that is not JSON (a proxy's HTML page):
            # "unreadable", never "did not answer"
            text = " ".join(raw.decode("utf-8", "replace").split())[:60]
            return JsonReply(failure="unreadable", status=200, error=text)
    except UpstreamConnectError as e:
        log.debug("ollama: %s %s unreachable: %s", method, full_path, e)
        return JsonReply(failure="unreachable", error=str(e))  # its words (a refused connection says so)
    except (TimeoutError, socket.timeout) as e:
        log.debug("ollama: %s %s timed out after %ss: %s", method, full_path, timeout, e)
        return JsonReply(failure="timeout")
    except (OSError, ValueError, http.client.HTTPException) as e:
        # P2 tail: `http.client.HTTPException` (BadStatusLine,
        # IncompleteRead, ...) isn't an OSError subclass -- a malformed or
        # truncated response from `conn.getresponse()`/`resp.read()` used
        # to propagate straight out of this best-effort probe, uncaught,
        # instead of degrading to "nothing to report" like every other
        # failure shape here already does.
        log.debug("ollama: %s %s failed: %s", method, full_path, e)
        return JsonReply(failure="error")
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def probe_version(host: OllamaHost, *, timeout: float = _VERSION_PROBE_TIMEOUT_S) -> Optional[dict]:
    """`GET /api/version` -- the enablement probe (brief: "background GET
    /api/version with a short timeout"). `None` means unreachable; the
    caller decides what that means for `/ollama`/doctor display, never this
    function (never raises, never logs above DEBUG -- an unreachable local
    host is the ordinary case on most boxes, not a warning-worthy one)."""
    return _get_json(host, "/api/version", timeout=timeout)


_VERSION_CACHE_LOCK = threading.Lock()
_version_cache: "dict[str, str]" = {}  # host.url -> version string, this process only


def cached_ollama_version(host: OllamaHost, *, timeout: float = _VERSION_PROBE_TIMEOUT_S) -> Optional[str]:
    """Review fix pass (finding 10): the version STRING only, cached per
    `host.url` for the REST OF THIS PROCESS once a probe succeeds --
    `providers.ollama_hw.resolve_context_decision`'s own per-turn hot
    path (and `agent/loop.py`'s auto-calibration gate) can now pass
    `ollama_version` to `lookup_learned_cap`/`has_calibration_entry`
    without paying for a fresh `/api/version` probe on every single turn:
    only the FIRST lookup on a given host this process pays for one: a
    stale cap left over from an Ollama upgrade (commit 9af8dac's own
    promise) is now actually caught, not just the digest half of it.
    `None` is NEVER cached (a probe that fails this time may succeed the
    next -- an asleep host simply never gates on version staleness, same
    degrade-to-"don't know" posture as every other probe in this file)."""
    with _VERSION_CACHE_LOCK:
        cached = _version_cache.get(host.url)
    if cached is not None:
        return cached
    info = probe_version(host, timeout=timeout)
    version = (info or {}).get("version") if isinstance(info, dict) else None
    if version:
        with _VERSION_CACHE_LOCK:
            _version_cache[host.url] = version
    return version


def known_ollama_version(host_url: str) -> Optional[str]:
    """3.6.0.21 R1: the version `cached_ollama_version` found for `host_url` in this process, or None: never a probe
    (a load seen after a call is kept with what the session's own decision already read)."""
    with _VERSION_CACHE_LOCK:
        return _version_cache.get(host_url)


def reset_ollama_version_cache() -> None:
    """Test seam: force the next `cached_ollama_version` call on any host
    to re-probe rather than reading a stale in-process cache entry."""
    with _VERSION_CACHE_LOCK:
        _version_cache.clear()


def fetch_tags(host: OllamaHost, *, timeout: float = _READ_TIMEOUT_S) -> Optional[dict]:
    """`GET /api/tags` -- `{"models": [{name, model, modified_at, size,
    digest, details: {family, families, parameter_size,
    quantization_level, format, parent_model}}]}` (research doc Q1)."""
    return _get_json(host, "/api/tags", timeout=timeout)


def fetch_show(host: OllamaHost, model: str, *, timeout: float = _READ_TIMEOUT_S) -> Optional[dict]:
    """`POST /api/show {"model": <name>}` -- `modelfile`, `parameters`,
    `template`, `details`, `capabilities` (list), and `model_info` (the
    `<family>.context_length` trained-context field this provider's
    context-ownership rule reads; research doc Q1)."""
    return _get_json(host, "/api/show", method="POST", body={"model": model}, timeout=timeout)


PS_READ_TIMEOUT_S = 3.0
_PS_GAVE_UP: "dict[str, float]" = {}  # host.url -> monotonic time a read ran out of its time


def ps_gave_up_at(host_url: str) -> Optional[float]:
    return _PS_GAVE_UP.get(host_url)


def fetch_ps(host: OllamaHost, *, timeout: float = PS_READ_TIMEOUT_S) -> Optional[dict]:
    """`GET /api/ps` -- currently-loaded models: `size` vs `size_vram`
    (partial CPU offload), `expires_at`, and the loaded `context_length`
    (research doc Q1/Q3). 3.6.0.0 R8 fix pass F6: 3 s at most (a cheap
    read; a server that stopped answering costs seconds, not ten a call);
    a read that ran out of its time is noted (`ps_gave_up_at`)."""
    t0 = time.monotonic()
    got = _get_json(host, "/api/ps", timeout=timeout)
    if got is None and time.monotonic() - t0 >= 0.9 * timeout:
        _PS_GAVE_UP[host.url] = time.monotonic()
    elif got is not None:
        _PS_GAVE_UP.pop(host.url, None)
    return got


def probe_openai_models(host: OllamaHost, *, timeout: float = _READ_TIMEOUT_S) -> Optional[dict]:
    """Halo 2.0.5 round 5: `GET /v1/models` for an OpenAI-dialect host --
    the gateway's own model list (the OpenAI shape `{"object": "list",
    "data": [{"id": ...}]}`), sent with the host entry's own bearer when
    `api_key` is set. This is the reachability/catalog stand-in for a
    host whose native probes (`/api/version`, `/api/tags`) 404 because
    only the OpenAI paths are served. `None` on ANY failure, same
    best-effort never-raises contract as every other probe in this
    file."""
    return _get_json(host, "/v1/models", timeout=timeout)


def _openai_models_as_tags(payload: Optional[dict]) -> "list[dict]":
    """Halo 2.0.5 round 5: translate an OpenAI `/v1/models` payload into
    the native `/api/tags` row shape every catalog reader expects --
    `{"model": id, "name": id}` per entry. `details`/`digest`/
    `capabilities`/`model_info` have no OpenAI counterpart and are
    simply absent (every reader -- `_ollama_rows`, `trained_context_for`,
    the fit estimate -- already treats them as optional and degrades to
    "nothing known" without failing)."""
    rows: "list[dict]" = []
    for entry in ((payload or {}).get("data") or []):
        if not isinstance(entry, dict):
            continue
        model_id = entry.get("id")
        if isinstance(model_id, str) and model_id:
            rows.append({"model": model_id, "name": model_id})
    return rows


def _open_conn(host: OllamaHost, *, timeout: float):
    from halo_harness.providers.http import open_upstream
    parsed = urllib.parse.urlparse(host.url)
    hostname = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    tls = parsed.scheme == "https"
    conn = open_upstream(hostname, port, tls, connect_timeout=timeout)
    if conn.sock:
        conn.sock.settimeout(timeout)
    return conn, parsed.path.rstrip("/")


def check_blob_exists(host: OllamaHost, digest_hex: str, *, timeout: float = 30.0) -> Optional[bool]:
    """Halo 2.0.3 round 5c FIX PASS (live run, build 0.34.2): `HEAD /api/
    blobs/sha256:<hex>` -- `True` (200, already present), `False` (404,
    needs uploading), `None` (unreachable/unexpected -- the caller treats
    this the same as `False`, i.e. "try uploading anyway", since a create
    attempt would fail for the same reason regardless)."""
    import http.client
    from halo_harness.providers.http import UpstreamConnectError
    conn = None
    try:
        conn, root = _open_conn(host, timeout=timeout)
        headers = {"Accept-Encoding": "identity"}
        headers.update(_auth_headers(host))
        conn.request("HEAD", f"{root}/api/blobs/sha256:{digest_hex}", headers=headers)
        resp = conn.getresponse()
        resp.read()
        if resp.status == 200:
            return True
        if resp.status == 404:
            return False
        return None
    except (UpstreamConnectError, OSError, ValueError, http.client.HTTPException) as e:
        log.debug("ollama: check_blob_exists failed: %s", e)
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def upload_blob(host: OllamaHost, digest_hex: str, file_path, *, on_progress=None,
                 timeout: float = 600.0) -> "tuple[bool, str]":
    """Halo 2.0.3 round 5c FIX PASS: `POST /api/blobs/sha256:<hex>` with
    the file's RAW bytes streamed from disk in fixed-size chunks (never
    reading the whole file into memory -- these are commonly hundreds of
    MB) -- 201 on success. `on_progress(bytes_sent, total_bytes)`, when
    given, is called after every chunk."""
    import http.client
    from pathlib import Path as _Path
    from halo_harness.providers.http import UpstreamConnectError
    path = _Path(file_path)
    size = path.stat().st_size
    conn = None
    try:
        conn, root = _open_conn(host, timeout=timeout)
        headers = {"Accept-Encoding": "identity", "Content-Type": "application/octet-stream",
                   "Content-Length": str(size)}
        headers.update(_auth_headers(host))
        conn.putrequest("POST", f"{root}/api/blobs/sha256:{digest_hex}")
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.endheaders()
        sent = 0
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                conn.send(chunk)
                sent += len(chunk)
                if on_progress is not None:
                    try:
                        on_progress(sent, size)
                    except Exception:
                        log.debug("ollama: upload_blob on_progress callback raised", exc_info=True)
        resp = conn.getresponse()
        resp.read()
        if resp.status in (200, 201):
            return True, f"uploaded {sent} bytes"
        return False, f"HTTP {resp.status}"
    except (UpstreamConnectError, OSError, ValueError, http.client.HTTPException) as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def create_model(host: OllamaHost, name: str, *, files: Optional[dict] = None, on_status=None,
                  timeout: float = 300.0, from_model: Optional[str] = None,
                  parameters: Optional[dict] = None) -> "tuple[bool, str]":
    """Halo 2.0.3 round 5c (brief item 4, "option B"), FIX PASS: `POST
    /api/create {"model": name, "files": {"<basename>": "sha256:<hex>"},
    "stream": true}` -- the live run found the OLDER `modelfile` form
    obsolete (`HTTP 400 {"error":"neither 'from' or 'files' was
    specified"}` on build 0.34.2); `files` names already-uploaded blobs
    by their own sha256 digest (`check_blob_exists`/`upload_blob` above
    run first). Streams NDJSON status lines (the same one-object-per-line
    shape `/api/chat`'s own stream uses) to `on_status`. Returns `(True,
    "success")` on the final `{"status": "success"}` line, `(False,
    message)` on an `{"error": ...}` line, a non-200 response, or any
    transport failure. Halo 3.2.3.0 R3: `from_model` + `parameters` is the
    derived-model form (`{"from": <model>, "parameters": {...}}`: the new
    model shares `from_model`'s blobs; `providers.ollama_tune`'s twins)."""
    import http.client
    from halo_harness.providers.http import UpstreamConnectError
    conn = None
    try:
        conn, root = _open_conn(host, timeout=timeout)
        headers = {"Accept-Encoding": "identity", "Content-Type": "application/json"}
        headers.update(_auth_headers(host))
        payload: dict = {"model": name, "stream": True}
        if files is not None:
            payload["files"] = files
        if from_model:
            payload["from"] = from_model
        if parameters:
            payload["parameters"] = parameters
        body = json.dumps(payload).encode("utf-8")
        conn.request("POST", f"{root}/api/create", body=body, headers=headers)
        resp = conn.getresponse()
        if resp.status != 200:
            return False, f"HTTP {resp.status}"
        last_status = None
        while True:
            raw_line = resp.readline()
            if not raw_line:
                break
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            if on_status is not None:
                try:
                    on_status(obj)
                except Exception:
                    log.debug("ollama: create_model on_status callback raised", exc_info=True)
            if obj.get("error"):
                return False, str(obj["error"])
            if obj.get("status"):
                last_status = obj["status"]
                if last_status == "success":
                    return True, "success"
        return (last_status == "success"), (last_status or "no response from /api/create")
    except UpstreamConnectError as e:
        return False, f"unreachable: {e}"
    except (OSError, ValueError, http.client.HTTPException) as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE: dict = {}  # host.url -> (monotonic_ts, catalog_dict)
_CATALOG_BUILDING: dict = {}  # 3.6.0.0 R14: host.url -> Event: one catalog read per host at a time


def _build_catalog(host: OllamaHost) -> dict:
    if host_is_openai_dialect(host):
        # Halo 2.0.5 round 5: an OpenAI-dialect host has no `/api/tags`/
        # `/api/show` to merge -- `/v1/models` IS the whole catalog (a
        # gateway in front of Ollama 404s both native paths).
        return {"models": _openai_models_as_tags(probe_openai_models(host)), "fetched_at": time.time()}
    tags = fetch_tags(host) or {}
    models = []
    for entry in (tags.get("models") or []):
        if not isinstance(entry, dict):
            continue
        name = entry.get("model") or entry.get("name")
        row = dict(entry)
        if name:
            show = fetch_show(host, name) or {}
            row["model_info"] = show.get("model_info") if isinstance(show.get("model_info"), dict) else {}
            row["capabilities"] = show.get("capabilities") if isinstance(show.get("capabilities"), list) else []
            if isinstance(show.get("details"), dict):
                row["details"] = {**(row.get("details") or {}), **show["details"]}
            if isinstance(show.get("projector_info"), dict):  # 3.3.4.0 R3: the fit counts the projector
                row["projector_info"] = show["projector_info"]
            # Halo 3.2.3.0 R3: a tuned twin's row names its original
            from halo_harness.providers.ollama_tune_rows import catalog_twin_fields
            row.update(catalog_twin_fields(host, name, show))
        models.append(row)
    return {"models": models, "fetched_at": time.time()}


def get_catalog(host: OllamaHost, *, ttl_s: float = _CATALOG_TTL_S, force: bool = False) -> dict:
    """`{"models": [...]}` merging `/api/tags` with a per-model `/api/show`,
    cached per `host.url` with a short TTL (brief: "/api/tags + /api/show
    per model, cached per host with a short TTL") -- re-fetched once the
    cache entry is older than `ttl_s`, or always when `force` is set (an
    explicit refresh command). A host that's unreachable right now returns
    the LAST good cache entry if one exists (never worse than silently
    empty); refreshed again on the next call once `ttl_s` elapses."""
    while True:
        with _CATALOG_LOCK:
            cached = _CATALOG_CACHE.get(host.url)
            now = time.monotonic()
            if cached is not None and not force and (now - cached[0]) < ttl_s:
                return cached[1]
            flight = _CATALOG_BUILDING.get(host.url)
            if force or flight is None:
                mine = not force
                if mine:
                    flight = _CATALOG_BUILDING[host.url] = threading.Event()
                break
        # 3.6.0.0 R14: another caller is reading this host's catalog right now (Studio's first page load asks from
        # several requests at once): wait for its answer instead of a second /api/tags + one /api/show per model
        flight.wait(_READ_TIMEOUT_S * 3)
        with _CATALOG_LOCK:
            cached = _CATALOG_CACHE.get(host.url)
        if cached is not None:  # what that read answered (an unreachable host's last good entry included)
            return cached[1]
    try:
        fresh = _build_catalog(host)
        if not fresh["models"] and cached is not None:  # unreachable now: the last good entry, its age kept
            return cached[1]
        with _CATALOG_LOCK:
            _CATALOG_CACHE[host.url] = (now, fresh)
        return fresh
    finally:
        if mine:
            with _CATALOG_LOCK:
                _CATALOG_BUILDING.pop(host.url, None)
            flight.set()


def reset_catalog_cache() -> None:
    """Test seam: force the next get_catalog() call on any host to re-fetch (3.6.0.0 R14: and the next shared local
    view, providers/local_view_cache.py, to be built from it)."""
    with _CATALOG_LOCK:
        _CATALOG_CACHE.clear()
    from halo_harness.providers.local_view_cache import forget
    forget()


def trained_context_for(catalog: dict, model: str) -> Optional[int]:
    """`model_info["<family>.context_length"]` for `model` in an already-
    fetched `catalog` (research doc Q1/Q2) -- `None` when the model isn't in
    the catalog yet, or the field isn't present under any key ending in
    `.context_length` (the exact `<family>` prefix varies per model).
    FIX PASS: matched via `ollama_names_match` (an untagged `model` must
    still find its own `:latest`-qualified catalog row)."""
    for row in catalog.get("models") or []:
        if not isinstance(row, dict) or not (ollama_names_match(row.get("model"), model)
                                              or ollama_names_match(row.get("name"), model)):
            continue
        info = row.get("model_info") or {}
        family = (row.get("details") or {}).get("family")
        if family and isinstance(info.get(f"{family}.context_length"), int):
            return info[f"{family}.context_length"]
        for key, value in info.items():
            if key.endswith(".context_length") and isinstance(value, int):
                return value
    return None


def probe_hosts_background(hosts, *, on_result=None, timeout: float = _VERSION_PROBE_TIMEOUT_S) -> None:
    """Fire one daemon thread per host calling `probe_version` and handing
    `(host, result_dict_or_None)` to `on_result` -- honours `BRIDGE_TEST_
    NO_BACKGROUND_NET` like every other background probe in the codebase (a
    no-op then, never touching the network even to a loopback address a
    test's own mock server might be listening on). Fire-and-forget: no
    thread is joined here, matching every other background catalog/balance
    worker in this codebase."""
    from halo_harness.config.paths import background_net_disabled
    if background_net_disabled():
        return

    def _one(h: OllamaHost) -> None:
        result = probe_version(h, timeout=timeout)
        if on_result is not None:
            try:
                on_result(h, result)
            except Exception:
                log.debug("ollama: probe_hosts_background on_result callback raised", exc_info=True)

    for h in hosts:
        t = threading.Thread(target=_one, args=(h,), daemon=True, name=f"ollama-probe-{h.name}")
        t.start()
