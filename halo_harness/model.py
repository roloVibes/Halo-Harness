"""halo_harness.model -- model reference parsing and profile resolution for
the harness's own agent loop (plan D3). This sits ABOVE the proxy's own
providers.routing.route_model/resolve_profile: `ModelRef` is a richer parse
(keeps the `or:`/`dbx:`/`ant:` prefixes and bare vendor/model or
databricks-*/system.ai.* forms, PLUS a `routes.json` "aliases" table so a
short name like "sonnet" can resolve to a real ref) and `ModelProfile` adds
vision/reasoning/pricing on top of the proxy's plain
context_tokens/max_output_tokens pair -- all sourced from the SAME
models.json + routes.json the proxy already writes/reads
(providers/databricks.py's load_models_json, providers/config.py's
load_routes), so the harness and the proxy never disagree about a model's
capabilities.
"""

from __future__ import annotations

import difflib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from halo_harness.providers.databricks import load_dbx_endpoints_json, load_models_json
from halo_harness.providers.routing import InvalidModelError

_ANT_PREFIX = "ant:"
_DBX_PREFIX = "dbx:"
_OR_PREFIX = "or:"
# Halo 2.0.7: the generic OpenAI-compatible local-server route.
_LOCAL_PREFIX = "local:"
_OL_PREFIX = "ol:"
_HF_PREFIX = "hf:"
_HF_ENDPOINT_PREFIX = "endpoint/"
_HF_LOCAL_PREFIX = "local/"
_OAI_PREFIX = "oai:"
_XP_PREFIX = "xp:"
_CP_PREFIX = "cp:"  # 3.3.17.0 R2: cp:work, your work's Copilot (providers/copilot_route.py)
_CHATGPT_PREFIX = "chatgpt:"  # 3.6.0.51: OpenAI's models on the ChatGPT plan (providers/chatgpt_route.py)
# Halo 2.0.3 round 5f: `hf:mlx/<org>/<repo>` -- a Hub repo served by a
# Halo-managed `mlx_lm.server` (Apple Silicon only; see ModelRef.mlx).
_HF_MLX_PREFIX = "mlx/"
_MAX_ALIAS_HOPS = 4
# 3.1.5.0 R1: the two prefixes of the routes removed in 3.1.5.0. A ref
# still carrying one (a `--model`, a remembered last model, a config file,
# a bio) gets the one line below instead of being read as anything else
# (`cc:foo/bar` would otherwise parse as an OpenRouter vendor/model).
_REMOVED_ROUTE_PREFIXES = ("cc:", "cx:", "ts:")  # ts:: 3.4.0.0, TypeSafe left the core (providers/left_core.py)


def removed_route_message(raw: str) -> str:
    """The one line a `cc:`/`cx:`/`ts:` ref gets everywhere (headless, `/model`, a remembered last model, a config `model:`)."""
    from halo_harness.providers.left_core import removed_route_line
    return removed_route_line(raw)


def is_local_model_ref(ref: "ModelRef") -> bool:
    """Halo 2.0.3 round 5e: True for `ol:` (`provider == "ollama"`),
    `hf:local/*` and `hf:mlx/*` (both carry `provider == "huggingface"` and
    `local=True` -- see `ModelRef.local`'s own docstring: round 5f
    deliberately reuses the SAME flag for mlx) -- never a new "is this
    local" concept of its own. Used by both the hybrid-escalation policy
    (`agent.escalation`) and the saved-vs-cloud cost meter below to decide
    "is this session's model one that policy/meter should even look at"."""
    return ref.provider == "ollama" or (ref.provider == "huggingface" and ref.local)


def is_own_local_ref(ref: "ModelRef", env: Optional[dict] = None) -> bool:
    """3.6.0.26 H (a Claude Code hand-out, guest/hand_out.py): local AND his own -- `hf:local`/`hf:mlx`, or an `ol:` ref
    whose host entry carries no `api_key` (an entry with a key is an account somewhere, e.g. Ollama Cloud: an `ol:`
    prefix is a provider kind, not proof of his machine). A host name that is not configured: False. "A key" is also one
    kept in the env file and not loaded into this process: an entry naming `api_key_env` (3.3.13.1's migration writes
    that shape), or the synthesized default host with OLLAMA_API_KEY in the env file. After the review (the
    coordinator's ruling): OLLAMA HOSTS ONLY (`hf:local`/`hf:mlx` are not: a worker under --offline cannot start their
    server), and the host's URL must pass the same "local" test --offline applies (providers.http.is_local_host:
    loopback, a private address, a single-label or `.local` name, an `offline_ok` entry) -- a keyless host on a public
    address is not his machine either. 3.6.0.27 W: `env` (default this process's) is the one the host is resolved
    with (the hand-out bridge passes his session's: guest/hand_out.env_of). 3.6.0.32 C2: a host WITH a key too, when
    he marked its entry (`hand_out: true`) and Halo finds it local itself (own_local_why)."""
    return ref.provider == "ollama" and own_local_why(ref, env) == ""


HAND_OUT_MARK = "hand_out"  # 3.6.0.32 C2: his mark on an `ollama.hosts` entry with a key; absent = off, never inferred
# (3.6.0.38 C2: `false` on any entry keeps it out of hand-outs: hand_out_why)
KEYED_NOT_MARKED = "it has a key and is not marked for hand-outs"
NOT_LOCAL = "its address is not local"
KEY_NOT_IN_FILE = "its key is not in Halo's env file, and a worker is handed no key from the environment"
HAND_OUT_OFF = "its entry says hand_out: false"  # 3.6.0.38 C2 (P3): his shield on any entry, JSON false only


def own_local_why(ref: "ModelRef", env: Optional[dict] = None) -> str:
    """'' when `ref` is a model of his own local host a hand-out may use; else why not, in plain words that name no
    address and no key (halo_models, halo_capabilities, `halo guest status` and the doctor say it). A host with no key:
    local by --offline's test, as before (providers.http.is_local_host). 3.6.0.32 C2 (his decision, "approved when
    explicitly authorized and independently verified as local"): a host with a key ONLY when HE marked its entry
    (HAND_OUT_MARK true; the synthesized host never is) AND every address its name resolves to NOW is loopback,
    private or link-local (resolves_local: Halo's own check at the time of use; `offline_ok` does not count)."""
    if ref.provider != "ollama":
        return "it is not an Ollama host"
    import urllib.parse
    from halo_harness.providers.http import is_local_host
    from halo_harness.providers.ollama import resolve_ollama_host
    host = resolve_ollama_host(ref.host, env)
    if host is None:
        return "it is not configured"
    synthesized = getattr(host, "synthesized", False)
    named = [] if synthesized else _entries_named(host.name)
    keyed = bool(host.api_key) or (_env_file_has("OLLAMA_API_KEY") if synthesized
                                   else any(e.get("api_key") or e.get("api_key_env") for e in named))
    hostname = urllib.parse.urlparse(host.url or "").hostname
    if keyed:
        if synthesized or not named or not all(e.get(HAND_OUT_MARK) is True for e in named):
            return KEYED_NOT_MARKED
        if not all(_in_env_file(e["api_key_env"]) for e in named if isinstance(e.get("api_key_env"), str)):
            return KEY_NOT_IN_FILE  # a worker reads the key from Halo's env file only: it could not log in there
        if not resolves_local(hostname):
            return NOT_LOCAL
        import os
        if os.environ.get("HALO_HAND_OUT_WORKER") == "1":  # 3.6.0.48 D2 (O616): guest.WORKER_MARK
            from halo_harness.providers.http import pin_local
            pin_local(hostname)  # its connections too must land on a local address (no later lookup decides)
        return ""
    return "" if is_local_host(hostname, offline_ok=bool(getattr(host, "offline_ok", False))) else NOT_LOCAL


def hand_out_why(ref: "ModelRef", env: Optional[dict] = None) -> str:
    """3.6.0.38 C2 (P3): '' when a hand-out may use `ref`; else why not. HAND_OUT_OFF when any `ollama.hosts` entry of
    its host's name says `"hand_out": false` (JSON false only: "false", 0 and null do nothing; checked before any name
    lookup), else own_local_why. Only the hand-out path asks this (guest.hand_out.choose, hosts_why and _allowed;
    guest.worker_refuses): own_local_why and is_own_local_ref stay as they are, so his sessions, the Steward, /local
    and a planner's pricing (crew/planner_cap.py) keep using that host. The synthesized host has no entry: never.
    3.6.0.51: a `chatgpt:` ref is the ChatGPT plan's sentence (providers/chatgpt_config.PLAN_ONLY): OpenAI's terms."""
    if ref.provider == "chatgpt":
        from halo_harness.providers.chatgpt_config import PLAN_ONLY
        return PLAN_ONLY
    if ref.provider == "ollama":
        from halo_harness.providers.ollama import resolve_ollama_host
        host = resolve_ollama_host(ref.host, env)
        if host is not None and not getattr(host, "synthesized", False) and any(
                e.get(HAND_OUT_MARK) is False for e in _entries_named(host.name)):
            return HAND_OUT_OFF
    return own_local_why(ref, env)


def _entries_named(name: str) -> list:
    from halo_harness.theme import get_config_value
    raw = get_config_value("ollama.hosts", default=None)
    return [e for e in (raw if isinstance(raw, list) else []) if isinstance(e, dict)
            and (e.get("name") if isinstance(e.get("name"), str) and e.get("name") else e.get("url")) == name]


def resolves_local(hostname: Optional[str]) -> bool:
    """3.6.0.32 C2: True only when `hostname` resolves now and EVERY address it resolves to is loopback, private or
    link-local (an address literal is its own one address). Not resolved, or any public address: False."""
    import ipaddress
    import socket
    if not hostname:
        return False
    try:
        found = {str(i[4][0]).split("%", 1)[0] for i in socket.getaddrinfo(hostname, None)}
    except (OSError, UnicodeError, ValueError):
        return False
    if not found:
        return False
    for text in found:
        try:
            ip = ipaddress.ip_address(text)
        except ValueError:
            return False
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if getattr(ip, "teredo", None):  # 3.6.0.48: a Teredo address (2001::/32) tunnels to a public IPv4 machine
            return False
        if not (ip.is_loopback or ip.is_private or ip.is_link_local):
            return False
    return True


def _in_env_file(name: str) -> bool:
    """`name` set in Halo's env file itself (read purely), whatever this process's environment holds."""
    try:
        from halo_harness.config.paths import env_file_path
        from halo_harness.providers.config import _parse_env_file  # noqa: SLF001 (the env file's pure reader)
        return bool(_parse_env_file(env_file_path()).get(name))
    except Exception:
        return False


def _env_file_has(name: str) -> bool:
    """`name` set here or in Halo's env file (read purely: os.environ is not changed)."""
    import os
    if os.environ.get(name):
        return True
    try:
        from halo_harness.config.paths import env_file_path
        from halo_harness.providers.config import _parse_env_file  # noqa: SLF001 (the env file's pure reader)
        return bool(_parse_env_file(env_file_path()).get(name))
    except Exception:
        return True  # an env file that cannot be read: not proven keyless


def is_local_ref_string(raw) -> bool:
    """3.1.9.0 R1: `is_local_model_ref` for a catalog row's ref string -- a
    Hugging Face ROUTER ref (`hf:<org>/<model>`) is remote, only `hf:local/*`
    and `hf:mlx/*` are local. Only `ol:`/`hf:` refs can be (the two providers
    `is_local_model_ref` names), so nothing else is parsed."""
    if not isinstance(raw, str) or not raw.startswith(("ol:", "hf:")):
        return False
    try:
        return is_local_model_ref(parse_model_ref(raw, {}))
    except Exception:
        return False


def catalog_median_prices(*, source_label: bool = False):
    """Halo 2.0.3 round 5e: `(median_price_in, median_price_out)` in USD per
    token -- the saved-vs-cloud reference price when the session has no
    `routing.escalation.to` configured. "the catalog the picker knows"
    (brief wording) is read from the package-vendored fallback catalogs
    (`providers.models_dev.load_vendored_databricks_fallback`/`_openrouter_
    fallback` -- the SAME files `resolve_model_profile`'s own lowest-tier
    fallback already reads), never a live network fetch: computing a
    session's reference price must work exactly the same way under
    `--offline` as it does online, and these files ship with the package
    (always present, no prior `--refresh` required). Today only the
    Databricks fallback carries `cost.input`/`cost.output` fields (the
    OpenRouter one is behavior-only -- temperature/tool_id_format/... --
    with no pricing of its own); both are walked anyway so a future catalog
    update that adds pricing there is picked up with no code change.
    `(None, None)` when neither source has a single priced entry (should
    not happen in practice -- the vendored Databricks file always ships
    with 30+ priced rows -- but never raises either way).

    With `source_label=True`, returns `(median_in, median_out, label)`
    instead, `label` a short phrase for `/cost`'s own breakdown naming how
    many priced models the median was taken over."""
    import statistics
    from halo_harness.providers.models_dev import load_vendored_databricks_fallback, load_vendored_openrouter_fallback
    ins: "list[float]" = []
    outs: "list[float]" = []
    for table in (load_vendored_databricks_fallback(), load_vendored_openrouter_fallback()):
        for entry in (table or {}).values():
            if not isinstance(entry, dict):
                continue
            cost = entry.get("cost") if isinstance(entry.get("cost"), dict) else {}
            ci, co = cost.get("input"), cost.get("output")
            if isinstance(ci, (int, float)) and not isinstance(ci, bool):
                ins.append(ci / 1_000_000)
            if isinstance(co, (int, float)) and not isinstance(co, bool):
                outs.append(co / 1_000_000)
    med_in = statistics.median(ins) if ins else None
    med_out = statistics.median(outs) if outs else None
    if not source_label:
        return med_in, med_out
    label = f"catalog median across {len(ins)} priced model(s) (vendored fallback catalog, no network)"
    return med_in, med_out, label

# scope J: the home default is the first-party DeepSeek V4 endpoint on
# OpenRouter (verified live against GET /api/v1/models on 2026-09-23/24 --
# `deepseek/deepseek-v4.1-flash` exists and is pinned to the `deepseek`
# provider slug in providers/model_table.json); V3.2 is third-party-only
# now (per the research report) and is kept only as the documented fallback
# when V4.1 Flash isn't reachable.
DEFAULT_MODEL_REF = "or:deepseek/deepseek-v4.1-flash"
FALLBACK_MODEL_REF = "or:deepseek/deepseek-v3.2"


def resolve_default_model_raw(routes: Optional[dict] = None, env: Optional[dict] = None) -> str:
    """H12 Part A step 3: the ONE place both `-p` and the TUI (`headless.
    build_session` is the single shared session builder both go through)
    and `doctor --work`'s own probe resolve "the configured default model
    when nothing more specific was passed on the command line". Precedence:
    `HALO_MODEL` (legacy `BRIDGE_MODEL`/`ROLO_CLAUDE_MODEL`, still honoured)
    env var > `routes.json`'s own "default" alias (both
    pre-existing) > `~/.halo/config.json`'s `"model"` key (written
    by `halo init`'s step 3 or a plain `halo config set
    model ...`) > H14 scope C: `dbx:<ANTHROPIC_MODEL>` when the environment
    carries Claude Code's own Databricks work-box shape (`ANTHROPIC_MODEL`/
    `ANTHROPIC_DEFAULT_*_MODEL` resolving a real Databricks config) > the
    hardcoded `DEFAULT_MODEL_REF`. A `--model` flag/arg always wins over ALL
    of this -- callers check that FIRST, same as before this function
    existed (see `build_session`'s own call site).

    `env` (same must-do-6 shape every other resolver here takes) defaults to
    `os.environ`; only the new work-env step reads it (the two pre-existing
    steps keep using `os.environ`/routes.json unchanged, so every existing
    caller that passes no `env` is completely unaffected)."""
    from halo_harness.config.paths import env_compat
    routes = routes or {}
    env_or_routes = env_compat("MODEL") or routes.get("default")
    if env_or_routes:
        return env_or_routes
    from halo_harness.theme import get_config_value
    configured = get_config_value("model", default=None)
    if isinstance(configured, str) and configured:
        return configured
    env = env if env is not None else os.environ
    from halo_harness.providers.config import databricks_work_env_active
    if databricks_work_env_active(env):
        anthropic_model = env.get("ANTHROPIC_MODEL")
        if anthropic_model:
            return f"{_DBX_PREFIX}{anthropic_model}"
    return DEFAULT_MODEL_REF


NO_DEFAULT_MODEL_LINE = ("halo: no default model is set, and the built-in default {ref} needs an OpenRouter key. Pick "
                         "one in Studio's Setup (Default model) or with `halo config set model <ref>` (a model on an "
                         "Ollama host is ol:<name>), or set OPENROUTER_API_KEY.")


def no_default_model_line(model_raw: str, routes: Optional[dict] = None) -> Optional[str]:
    """fx studio pass 2: the line above when `model_raw` is the built-in default only because nothing names a model
    (no HALO_MODEL, no routes.json default, no config.json `model`); the caller says it when that default cannot run
    here. A Setup with only an Ollama host ended in 'OpenRouter not configured', a provider never chosen."""
    if model_raw != DEFAULT_MODEL_REF:
        return None
    from halo_harness.config.paths import env_compat
    from halo_harness.theme import get_config_value
    if env_compat("MODEL") or (routes or {}).get("default") or get_config_value("model", default=None):
        return None
    return NO_DEFAULT_MODEL_LINE.format(ref=DEFAULT_MODEL_REF)


def _cached_dbx_endpoint_names() -> "list[str]":
    """Every endpoint name in `~/.halo/dbx-endpoints.json` (best
    effort -- `[]` on any error, e.g. no cache yet, so a name-resolution
    check is always a cheap, offline, never-raising local read, exactly
    like `_cache_entry`/`refuse_if_non_chat` already are). 1.0.1 hotfix 6:
    backs BOTH `_is_cached_databricks_endpoint` (a bare name that matches a
    real cached endpoint resolves as Databricks even without the
    `databricks-`/`system.ai.` shape -- a workspace-custom endpoint name
    never has to) and the near-miss suggestion on an unresolvable ref."""
    try:
        from halo_harness.config.paths import bridge_home
        return list(load_dbx_endpoints_json(bridge_home()))
    except Exception:
        return []


def _is_cached_databricks_endpoint(name: str) -> bool:
    return name in _cached_dbx_endpoint_names()


def _databricks_model_ref(raw: str, bare: str) -> "ModelRef":
    """H14 scope D: the ONE place both `parse_model_ref`'s `dbx:`-prefixed
    and bare `databricks-*`/`system.ai.*` branches build a databricks
    `ModelRef` -- strips a `@anthropic` suffix / applies a `databricks.
    gateway.<endpoint>` override / picks the family's default dialect
    (`providers.dbx_routing.resolve_databricks_dialect`), and refuses a
    known non-chat endpoint (embeddings/whisper) with a clear message
    instead of quietly building a ModelRef nothing can actually drive."""
    _refuse_if_disabled("databricks")
    from halo_harness.providers.dbx_routing import refuse_if_non_chat, resolve_databricks_dialect
    clean, dialect = resolve_databricks_dialect(bare)
    err = refuse_if_non_chat(clean)
    if err:
        raise InvalidModelError(err)
    return ModelRef(raw=raw, provider="databricks", model=clean, dialect=dialect)


def _refuse_if_disabled(provider_key: str) -> None:
    """H15 item 21.3: a hand-typed ref whose provider resolves fine but
    isn't ENABLED is refused with the same one-line message `/model`'s own
    dim hint uses for a detected-but-disabled provider -- never silently
    allowed just because credentials happen to be present (item 21.1:
    detected credentials/a claude.ai login never enable anything on their
    own). A box with no `providers` block at all (every pre-H15 install,
    and most existing tests) is unaffected -- `is_provider_disabled_
    message` fails open in that case."""
    from halo_harness.providers.enablement import is_provider_disabled_message
    msg = is_provider_disabled_message(provider_key)
    if msg:
        raise InvalidModelError(msg)


@dataclass(frozen=True)
class ModelRef:
    raw: str
    provider: str  # "openrouter" | "databricks" | "anthropic" | "ollama" | "huggingface" | "openai" | "local" | "experiential" | "copilot" | "chatgpt"
    model: str  # bare upstream model id/name, dbx:/or:/ant:/ol:/hf:/oai:/xp:/local: prefix (and ol:'s @host / hf:'s endpoint/<name>) stripped
    dialect: str  # "openai-chat" | "anthropic-passthrough" | "ollama" | "openai-responses"
    # Halo 2.0.3 round 2: the `@<hostname>` part of `ol:<model>@<hostname>`
    # (research doc Q6/Q7) -- which entry of `ollama.hosts` this ref names;
    # `None` means "the default host" (`providers.ollama.resolve_ollama_
    # host(None)`). Halo 2.0.3 round 4 reuses this SAME field for
    # `hf:endpoint/<name>` -- which entry of `huggingface.endpoints` this
    # ref names (`providers.huggingface.resolve_huggingface_endpoint`);
    # `None` for an `hf:<org>/<model>` router ref. Round 5 reuses it a
    # THIRD way for `hf:local/<model>@<name>` -- which entry of
    # `huggingface.local_servers` this ref names (`providers.huggingface.
    # resolve_huggingface_local_server`); `None` for a bare `hf:local/
    # <model>` (the default server -- a configured manual entry, else the
    # first auto-detected one, see `providers.huggingface_local_probe.
    # resolve_local_server`). Always `None` for every other provider.
    host: Optional[str] = None
    # Round 5: True for every `hf:local/*` ref (both the bare and `@<name>`
    # shapes) -- the ONLY way to tell "a local-server ref with no `@name`"
    # (host=None, local=True) apart from "a router ref" (host=None,
    # local=False), since both leave `host` unset. An `hf:endpoint/<name>`
    # ref always has `host` set AND `local=False` -- never both this flag
    # and a dedicated endpoint at once. Always `False` for every other
    # provider/ref shape. Round 5f: also `True` for an `hf:mlx/<repo>` ref
    # (see `mlx` below) -- it rides the SAME hf:local profile/fit/role
    # tiers (`model.resolve_model_profile`, `roles.default_role_for_ref`),
    # since a Halo-managed mlx_lm.server is exactly as "local" as any other
    # `hf:local/*` server.
    local: bool = False
    # Round 5f: `True` for `hf:mlx/<org>/<repo>` only -- `ref.model` is then
    # the bare Hub repo id (e.g. "mlx-community/Qwen2.5-7B-Instruct-4bit"),
    # used VERBATIM as both the round 5c managed-server registry key and
    # the `mlx_lm.server --model` argument. Unlike a generic `hf:local/*`
    # ref (which only ever resolves to whatever is ALREADY running/
    # configured), `ref.mlx=True` tells `headless.build_session`/`doctor_
    # local.py`/`halo local serve` to ENSURE a managed server for this
    # EXACT repo id exists first (starting one, with a plain consent
    # notice, when it doesn't) -- see `providers.huggingface_mlx.
    # ensure_mlx_server`. Always `False` for every other provider/ref
    # shape, including every other `hf:` shape.
    mlx: bool = False


def parse_model_ref(raw: str, routes: Optional[dict] = None) -> ModelRef:
    """Parse a `--model`-style reference. Order: an exact match in
    `routes["aliases"]` is resolved first (recursively, up to
    `_MAX_ALIAS_HOPS` hops, so an alias may point at another alias) --
    everything after that is the same shape providers.routing.route_model
    accepts, minus its header-based tier-alias resolution (x-bridge-main/
    x-bridge-small are an HTTP-proxy-only concept; the harness resolves its
    own main/small refs directly from CLI flags/settings, never via
    headers). Raises InvalidModelError (same exception the proxy's own
    route_model raises, for one consistent vocabulary) when nothing matches.

    `ant:<name>` (the native-Anthropic-passthrough provider) runs its bare
    NAME through `providers.anthropic_aliases` (fable/opus/opus-5.5/.../
    sonnet/haiku -> real API ids) before falling back to pass-through (a
    full id, or a name that table doesn't know, is untouched -- see
    test_parse_ant_prefix's `ant:claude-opus-4` case). A BARE word with no
    prefix naming one of those aliases resolves to `ant:` when
    ANTHROPIC_API_KEY is set -- see
    providers.anthropic_aliases.default_bare_alias_route. A `cc:`/`cx:`
    ref (the routes removed in 3.1.5.0) raises `removed_route_message`.
    """
    routes = routes or {}
    aliases = routes.get("aliases") if isinstance(routes, dict) else None
    if not isinstance(aliases, dict):
        aliases = {}
    seen = set()
    resolved = raw
    hops = 0
    while resolved in aliases and resolved not in seen and hops < _MAX_ALIAS_HOPS:
        seen.add(resolved)
        if not isinstance(aliases[resolved], str):
            raise InvalidModelError(f"no route: alias {resolved!r} must name a model string (routes.json aliases)")
        resolved = aliases[resolved]
        hops += 1

    if resolved.startswith(_REMOVED_ROUTE_PREFIXES):
        raise InvalidModelError(removed_route_message(raw if resolved == raw else f"{raw} -> {resolved}"))
    if resolved.startswith(_DBX_PREFIX):
        bare = resolved[len(_DBX_PREFIX):]
        if not bare:
            raise InvalidModelError(f"no route: {raw!r} (dbx: needs a model id, e.g. dbx:databricks-gpt-5-mini)")
        return _databricks_model_ref(raw, bare)
    if resolved.startswith(_OR_PREFIX):
        bare = resolved[len(_OR_PREFIX):]
        _refuse_if_disabled("openrouter")
        if not bare:
            raise InvalidModelError(f"no route: {raw!r} (or: needs a model id, e.g. or:vendor/model)")
        return ModelRef(raw=raw, provider="openrouter", model=bare, dialect="openai-chat")
    if resolved.startswith(_OL_PREFIX):
        # Halo 2.0.3 round 2: `ol:<model>` (the default host) or
        # `ol:<model>@<hostname>` (a named entry in `ollama.hosts` -- a LAN
        # host or an Ollama Cloud entry addressed by whatever name the user
        # gave it in config; research doc section 7/Q7: the native request
        # shape is identical in all three cases, only `host.url`/`api_key`
        # differ). `partition` (not `split`) on the FIRST "@": an Ollama tag
        # itself may contain ":" (`qwen3:30b`) but never "@", so this is
        # unambiguous either way.
        bare = resolved[len(_OL_PREFIX):]
        model_part, _, host_part = bare.partition("@")
        _refuse_if_disabled("ollama")
        if not model_part:
            raise InvalidModelError(f"no route: {raw!r} (ol: needs a model, e.g. ol:qwen3:30b or ol:qwen3@my-host)")
        return ModelRef(raw=raw, provider="ollama", model=model_part, dialect="ollama", host=host_part or None)
    if resolved.startswith(_HF_PREFIX):
        # Halo 2.0.3 round 4: `hf:<org>/<model>` (optionally `:fastest`/
        # `:cheapest`/`:preferred`/`:<provider>`, passed through VERBATIM in
        # `ref.model` -- research doc section 9: the suffix is part of the
        # wire `model` field itself, never a separate parameter) routed to
        # the Inference Providers router, dialect "openai-chat" so this
        # reuses the SAME request/stream/profile code OpenRouter already
        # has (`providers.profiles.resolve_profile`'s generic openai-chat
        # fallback branch -- "tools supported, reasoning passthrough as
        # OpenRouter does, no host-specific fields" falls out of that
        # branch for free once `route.provider` is neither "openrouter" nor
        # "databricks"). `hf:endpoint/<name>` is the OTHER shape (a
        # dedicated Inference Endpoint, never the router): `host` carries
        # the bare `<name>` -- the SAME field `ol:<model>@<hostname>` uses
        # to name a config entry, reused here rather than adding a second
        # field for the identical concept (headless._resolve_creds checks
        # `ref.host` to decide which of the two credential sources to
        # resolve). An endpoint ref's `model` is also the bare `<name>`
        # (there is no separate model portion in this shape at all -- a
        # dedicated endpoint serves exactly one model, chosen at
        # provisioning time, never per request).
        bare = resolved[len(_HF_PREFIX):]
        _refuse_if_disabled("huggingface")
        if bare.startswith(_HF_ENDPOINT_PREFIX):
            name = bare[len(_HF_ENDPOINT_PREFIX):]
            if not name:
                raise InvalidModelError(
                    f"no route: {raw!r} (hf:endpoint/ needs a <name> naming a huggingface.endpoints entry)")
            return ModelRef(raw=raw, provider="huggingface", model=name, dialect="openai-chat", host=name)
        if bare.startswith(_HF_LOCAL_PREFIX):
            # Round 5: `hf:local/<model>` (the default local server -- a
            # configured `huggingface.local_servers` entry, else the first
            # auto-detected one) or `hf:local/<model>@<name>` (a NAMED
            # manual entry) -- `partition` on the first "@", same
            # unambiguous reasoning `ol:<model>@<hostname>` already uses
            # above (a local server's model id may itself contain "@" or
            # ":" about as often as an Ollama tag contains ":", i.e. never
            # in practice, but partition is still correct either way since
            # a server NAME is never expected to contain "@" itself).
            inner = bare[len(_HF_LOCAL_PREFIX):]
            model_part, _, server_name = inner.partition("@")
            if not model_part:
                raise InvalidModelError(
                    f"no route: {raw!r} (hf:local/ needs a <model>, e.g. hf:local/qwen3-30b or "
                    f"hf:local/qwen3-30b@my-server)")
            return ModelRef(raw=raw, provider="huggingface", model=model_part, dialect="openai-chat",
                             host=server_name or None, local=True)
        if bare.startswith(_HF_MLX_PREFIX):
            # Round 5f: `hf:mlx/<org>/<repo>` -- always parses, on every
            # platform (the one-sentence "MLX runs on Apple Silicon only"
            # refusal happens at RESOLVE time -- `providers.huggingface_mlx.
            # ensure_mlx_server` -- never at parse time, exactly like an
            # `hf:local/<model>` ref parses fine with no server running
            # yet). `repo` needs a real `<org>/<repo>` shape (at least one
            # internal "/", no leading/trailing slash, no whitespace) --
            # mlx_lm's own Hub convention, and the same registry key/
            # `--model` argument this ref resolves to verbatim.
            repo = bare[len(_HF_MLX_PREFIX):]
            if ("/" not in repo or repo.startswith("/") or repo.endswith("/")
                    or any(ch.isspace() for ch in repo)):
                raise InvalidModelError(
                    f"no route: {raw!r} (hf:mlx/ needs a <org>/<repo> Hugging Face Hub id, e.g. "
                    f"hf:mlx/mlx-community/Qwen2.5-7B-Instruct-4bit)")
            return ModelRef(raw=raw, provider="huggingface", model=repo, dialect="openai-chat",
                             host=None, local=True, mlx=True)
        if not bare:
            raise InvalidModelError(
                f"no route: {raw!r} (hf: needs <org>/<model>[:suffix], endpoint/<name>, local/<model>, "
                f"or mlx/<org>/<repo>)")
        return ModelRef(raw=raw, provider="huggingface", model=bare, dialect="openai-chat")
    if resolved.startswith(_XP_PREFIX):
        # Halo 2.0.4 round 2: `xp:<slug>` against the Experiential Labs
        # gateway (EXPLABS_API_KEY), the dialect decided HERE once: a Claude
        # slug (`xp:claude-*`) takes the Anthropic passthrough (/v1/messages,
        # x-api-key) so thinking stays native while an Anthropic-shaped rung
        # serves it (research doc 3.3: a fallback rung may still drop it, and
        # the transcript shows the gateway's disclosure); every other slug is
        # "openai-chat", or "openai-responses" per `experiential.dialect_
        # overrides` (no static required-id table yet, research doc 3.2).
        bare = resolved[len(_XP_PREFIX):]
        _refuse_if_disabled("experiential")
        if not bare:
            raise InvalidModelError(f"no route: {raw!r} (xp: needs a model slug, e.g. xp:space-bunny-alpha)")
        from halo_harness.providers.experiential import is_claude_slug, resolve_experiential_dialect
        if is_claude_slug(bare):
            return ModelRef(raw=raw, provider="experiential", model=bare, dialect="anthropic-passthrough")
        return ModelRef(raw=raw, provider="experiential", model=bare, dialect=resolve_experiential_dialect(bare))
    if resolved.startswith(_CHATGPT_PREFIX):  # 3.6.0.51: the plan pays, never an API key (oai: is the key's)
        from halo_harness.providers.chatgpt_route import parse as parse_chatgpt
        return parse_chatgpt(raw, resolved[len(_CHATGPT_PREFIX):], ModelRef)
    if resolved.startswith(_CP_PREFIX):  # 3.3.17.0 R2: one ref, a conversation with no tools
        from halo_harness.providers.copilot_route import parse_cp
        return parse_cp(raw, resolved[len(_CP_PREFIX):], ModelRef)
    if resolved.startswith(_OAI_PREFIX):
        # Halo 2.0.3 round 5i part 1: `oai:<model>` against the real
        # OpenAI API (`OPENAI_API_KEY`). Dialect is decided HERE, once,
        # per `docs/harness/OPENAI-RESEARCH.md`'s own table
        # (`providers.responses_request.resolve_openai_dialect`) --
        # exactly the two ids the Responses API reference names as
        # requiring it for function calling, plus `openai.dialect_
        # overrides` (always wins, either direction) -- never re-decided
        # later: every `Route(...)` construction site in this codebase
        # copies `ModelRef.dialect` straight through (`model_ref.dialect`),
        # so this is the one place that gets to choose.
        bare = resolved[len(_OAI_PREFIX):]
        _refuse_if_disabled("openai")
        if not bare:
            raise InvalidModelError(f"no route: {raw!r} (oai: needs a model id, e.g. oai:gpt-6-astra)")
        from halo_harness.providers.responses_request import resolve_openai_dialect
        return ModelRef(raw=raw, provider="openai", model=bare, dialect=resolve_openai_dialect(bare))
    if resolved.startswith(_LOCAL_PREFIX):
        # Halo 2.0.7 (the old 2.0.6 scope): the GENERIC local route --
        # `local:<model>` on the default OpenAI-compatible server, or
        # `local:<model>@<name>` naming an entry of `local.servers` in
        # config.json (LM Studio, llama.cpp server, vLLM, ...). Dialect is
        # plain openai-chat so the SAME request/stream/profile code
        # OpenRouter/HF already use serves it; `host` carries the server
        # name (same field ol:/hf:local already reuse for "which config
        # entry"). Partition on the first "@" -- a served model id may
        # contain ":" but never "@".
        bare = resolved[len(_LOCAL_PREFIX):]
        model_part, _, server_part = bare.partition("@")
        if not model_part:
            raise InvalidModelError(
                f"no route: {raw!r} (local: needs a model id, e.g. local:qwen3-30b-a3b "
                f"or local:model@my-lmstudio)")
        return ModelRef(raw=raw, provider="local", model=model_part,
                        dialect="openai-chat", host=server_part or None)
    if resolved.startswith(_ANT_PREFIX):
        from halo_harness.providers.anthropic_aliases import resolve_ant_alias
        bare = resolved[len(_ANT_PREFIX):]
        _refuse_if_disabled("anthropic")
        if not bare:
            raise InvalidModelError(f"no route: {raw!r} (ant: needs a model name, e.g. ant:sonnet)")
        return ModelRef(raw=raw, provider="anthropic", model=resolve_ant_alias(bare), dialect="anthropic-passthrough")
    if "/" in resolved and resolved.count("/") == 1:
        # The bare `vendor/model` OpenRouter form needs BOTH halves: a
        # leading or trailing slash (`/effort`, `vendor/`) or embedded
        # whitespace is a typo, not a model, and used to be accepted here
        # only to fail at request time with an upstream 400.
        vendor, _, model_part = resolved.partition("/")
        if vendor and model_part and not any(ch.isspace() for ch in resolved):
            _refuse_if_disabled("openrouter")
            return ModelRef(raw=raw, provider="openrouter", model=resolved, dialect="openai-chat")
    # 1.0.1 hotfix 6: a bare name resolves to the Databricks route whenever
    # it EITHER matches the generic `databricks-*`/`system.ai.*` shape OR is
    # literally a name in the cached endpoint catalog -- a workspace-custom
    # endpoint (no platform-standard prefix at all, e.g. "my-team-kimi")
    # used to fall straight through to the generic "no route" error below
    # even though `halo models` already knows it's real and chat-
    # capable.
    if (resolved.startswith("databricks-") or resolved.startswith("system.ai.")
            or _is_cached_databricks_endpoint(resolved)):
        return _databricks_model_ref(raw, resolved)

    from halo_harness.providers.anthropic_aliases import BARE_ALIAS_NAMES, default_bare_alias_route
    if resolved in BARE_ALIAS_NAMES:
        # H14 scope C: at work (Claude Code's own settings env resolves a
        # real Databricks config via ANTHROPIC_MODEL/ANTHROPIC_DEFAULT_*_
        # MODEL), a bare opus/sonnet/haiku maps through THAT env instead of
        # the ant: route -- checked FIRST, so ant: only ever applies "when
        # no Databricks env is active" (brief wording).
        from halo_harness.providers.config import databricks_default_model_for_tier, databricks_work_env_active
        if resolved in ("opus", "sonnet", "haiku") and databricks_work_env_active():
            dbx_model = databricks_default_model_for_tier(resolved)
            if dbx_model:
                return parse_model_ref(f"{_DBX_PREFIX}{dbx_model}", routes)
        if default_bare_alias_route() == "ant":
            return parse_model_ref(f"{_ANT_PREFIX}{resolved}", routes)
        raise InvalidModelError(
            f"{resolved!r} needs ANTHROPIC_API_KEY set (then use ant:{resolved}), or name the model on "
            f"another route, e.g. or:anthropic/<model>"
        )

    # 1.0.1 hotfix 6: "unknown names give a one-line error listing the three
    # closest cached endpoints" -- a bare name that looked like it might be
    # a Databricks endpoint (didn't resolve as anything else, and isn't a
    # vendor/model slash-form meant for OpenRouter) gets a near-miss
    # suggestion sourced from whatever's actually cached, same difflib
    # cutoff `catalog_cli.near_miss_slug` uses elsewhere. Silent (no hint
    # appended) when nothing is cached yet or nothing is close -- never
    # changes the base message's own wording/exit behavior.
    cached_names = _cached_dbx_endpoint_names()
    near = difflib.get_close_matches(raw, cached_names, n=3, cutoff=0.5) if cached_names else []
    hint = f" -- did you mean one of the cached Databricks endpoints: {', '.join(near)}?" if near else ""
    raise InvalidModelError(
        f"no route: {raw!r} (accepted forms are dbx:, or:, ant:, oai:, chatgpt:, xp:, ol:, hf:, cp:work, "
        f"vendor/model, a bare databricks-*/system.ai.* name, a Claude alias such as sonnet, or a routes.json "
        f"alias){hint}"
    )


@dataclass(frozen=True)
class ModelProfile:
    context_tokens: int = 128000
    max_output_tokens: int = 16384
    vision: bool = False
    # W4 unbuilt surfaces (MCP): "audio content from MCP tools passed
    # through as a typed block to models that accept audio, otherwise the
    # existing note" -- same shape/plumbing as `vision` above. 3.1.9.0 R1:
    # set from the catalog's own input modalities (OpenRouter's
    # `input_modalities`, models.dev's `modalities.input`) wherever `vision`
    # is; False when no source says the model takes audio.
    audio: bool = False
    reasoning: str = "none"  # "none" | "openai" | "native"
    parallel_tools: bool = True
    reasoning_passback: bool = False
    price_in: Optional[float] = None  # USD per token, prompt side
    price_out: Optional[float] = None  # USD per token, completion side
    # H5c Extra (from the H8 must-do list): USD per token for a prompt-cache
    # HIT (cache_read_input_tokens) and a cache-CREATION write
    # (cache_creation_input_tokens) respectively -- distinct from price_in
    # since every real vendor prices these well below the ordinary input
    # rate (a cache read is typically ~10% of price_in; a cache write is
    # typically ~125% of it). None when a source has no such breakdown --
    # CostMeter then falls back to pricing those tokens at the ordinary
    # price_in rate (the pre-H5c approximation), never at $0.
    price_cache_read: Optional[float] = None
    price_cache_write: Optional[float] = None


def _profile_from_models_json_entry(entry: dict) -> ModelProfile:
    context_tokens = entry.get("context_length") or 128000
    max_output_tokens = entry.get("max_output_tokens") or 16384

    vision = audio = False
    modalities = entry.get("input_modalities")
    if isinstance(modalities, list):
        vision = "image" in modalities
        audio = "audio" in modalities

    reasoning = "none"
    supported = entry.get("supported_parameters")
    if isinstance(supported, list) and any(p in supported for p in ("reasoning", "include_reasoning")):
        reasoning = "openai"

    price_in = price_out = price_cache_read = price_cache_write = None
    pricing = entry.get("pricing")
    if isinstance(pricing, dict):
        try:
            price_in = float(pricing["prompt"]) if pricing.get("prompt") is not None else None
        except (TypeError, ValueError):
            price_in = None
        try:
            price_out = float(pricing["completion"]) if pricing.get("completion") is not None else None
        except (TypeError, ValueError):
            price_out = None
        # H5c Extra: OpenRouter's own `/api/v1/models` pricing object names
        # these two fields `input_cache_read`/`input_cache_write` (same
        # per-token USD units as `prompt`/`completion` -- never per-million).
        try:
            price_cache_read = (float(pricing["input_cache_read"])
                                 if pricing.get("input_cache_read") is not None else None)
        except (TypeError, ValueError):
            price_cache_read = None
        try:
            price_cache_write = (float(pricing["input_cache_write"])
                                  if pricing.get("input_cache_write") is not None else None)
        except (TypeError, ValueError):
            price_cache_write = None

    return ModelProfile(
        context_tokens=context_tokens, max_output_tokens=max_output_tokens, vision=vision, audio=audio,
        reasoning=reasoning, price_in=price_in, price_out=price_out,
        price_cache_read=price_cache_read, price_cache_write=price_cache_write,
    )


def _profile_from_vendored_databricks_entry(entry: dict) -> ModelProfile:
    """H8 scope C: models.dev's own `databricks` provider entry (via
    providers.models_dev.databricks_profile_fields_from_models_dev) into a
    ModelProfile, defaults filling in anything that entry didn't have."""
    from halo_harness.providers.models_dev import databricks_profile_fields_from_models_dev
    fields = databricks_profile_fields_from_models_dev(entry)
    return ModelProfile(
        context_tokens=fields.get("context_tokens", 128000),
        max_output_tokens=fields.get("max_output_tokens", 16384),
        vision=bool(fields.get("vision", False)), audio=bool(fields.get("audio", False)),
        reasoning=fields.get("reasoning", "none"),
        price_in=fields.get("price_in"),
        price_out=fields.get("price_out"),
        price_cache_read=fields.get("price_cache_read"),
        price_cache_write=fields.get("price_cache_write"),
    )


def resolve_model_profile(ref: ModelRef, state_dir: Path, routes: Optional[dict] = None) -> ModelProfile:
    """`_resolve_model_profile` below; 3.3.3.1 ("costs are always dollars"):
    a Databricks ref then takes its dollar price from the owner's
    `databricks.prices.<endpoint>`, else Databricks' own published rate
    (providers/databricks_prices.py) -- a routes.json profile that names its
    own `price_in` keeps it unless the owner's override says otherwise."""
    profile = _resolve_model_profile(ref, state_dir, routes)
    if ref.provider == "databricks":
        from halo_harness.providers.databricks_prices import apply_to_profile
        explicit = ((routes or {}).get("profiles") or {}).get(ref.model) or {}
        profile = apply_to_profile(profile, ref.model, keep_explicit=explicit.get("price_in") is not None)
    return profile


def _resolve_model_profile(ref: ModelRef, state_dir: Path, routes: Optional[dict] = None) -> ModelProfile:
    """models.json (extended probe_openrouter_models data) < routes.json
    ["profiles"][ref.model or "default"] < H8 scope C: a vendored fallback
    catalog (providers/catalog/*.json -- OpenRouter's own model list for an
    `openrouter` ref, models.dev's `databricks` provider entry for a
    `databricks` ref) < the ModelProfile dataclass defaults. The vendored
    tier exists so a fresh install with no network yet -- most notably the
    work box, behind a VPN that may not be reachable -- still resolves real
    context/output/pricing/vision for a model this harness ships pinned
    defaults for, instead of the bare dataclass guess. A native Anthropic/
    Databricks-passthrough ref (dialect == "anthropic-passthrough") gets
    `reasoning="native"` unless a more specific source says otherwise -- a
    real Claude model always supports extended thinking, unlike an
    openai-chat-dialect model, where reasoning support depends on what the
    upstream actually advertises."""
    routes = routes or {}
    # H11 Part A: the `ant:` model_table rows (context/output/pricing for
    # the aliased Claude models) -- only when the name is one of the known
    # ones (anything else keeps falling through to the plain 200000/8192
    # native-passthrough default below).
    if ref.provider == "anthropic" and ref.dialect == "anthropic-passthrough":
        from halo_harness.providers.anthropic_aliases import profile_fields_for_ant_model
        fields = profile_fields_for_ant_model(ref.model)
        if fields:
            return ModelProfile(
                context_tokens=fields.get("context_tokens", 1_000_000),
                max_output_tokens=fields.get("max_output_tokens", 64_000),
                # H11b finding 7: this call site never read `fields["vision"]`
                # at all (the dataclass default, False, always won) -- every
                # real Claude model accepts image input, so this defaults
                # True even for a future table row that forgets the key.
                vision=bool(fields.get("vision", True)),
                reasoning="native",
                price_in=fields.get("price_in"), price_out=fields.get("price_out"),
                price_cache_read=fields.get("price_cache_read"), price_cache_write=fields.get("price_cache_write"),
            )

    if ref.provider == "local":
        # Halo 2.0.7 (the old 2.0.6 scope): per-server context discovery
        # for the generic local route -- the `context` field of the
        # `local.servers` entry this ref points at (LM Studio/llama.cpp/
        # vLLM servers fix context at launch time, so the owner declares
        # it once per server, never per model). No catalog tiers: a local
        # server was never listed by any router's /v1/models; the bare
        # dataclass default (128k) applies when the entry doesn't say.
        from halo_harness.theme import get_config_value
        servers = get_config_value("local.servers", {})
        if isinstance(servers, dict) and servers:
            name = ref.host if ref.host in servers else next(iter(servers))
            entry = servers.get(name) or {}
            ctx = entry.get("context") if isinstance(entry, dict) else None
            if isinstance(ctx, int) and ctx > 0:
                return ModelProfile(context_tokens=ctx)
        return ModelProfile()
    if ref.provider == "huggingface":
        # Halo 2.0.3 round 4 brief: just two tiers for `hf:` refs -- the
        # router catalog (below), else the bare dataclass default; never
        # OpenRouter's own models.json/routes.json profiles tiers (a
        # colliding id there would be a DIFFERENT model on a different
        # host) and never the vendored-fallback tier (that's keyed for
        # databricks/openrouter catalogs specifically). `ref.host` set
        # means an `hf:endpoint/<name>` ref -- a dedicated endpoint has no
        # catalog entry of its own (it was never listed by the router's
        # `GET /v1/models` at all), so this always falls to the dataclass
        # default for one. A router ref's `:suffix` (`:fastest`/`:cheapest`/
        # `:preferred`/`:<provider>`) is stripped before the catalog lookup
        # -- the catalog is keyed by bare `<org>/<model>`, never by the
        # routing suffix.
        #
        # Round 5: an `hf:local/*` ref (`ref.local`) is a THIRD tier, never
        # the router catalog above (a local server was never listed by
        # `GET /v1/models` on the router either) -- `providers.
        # huggingface_local_probe.cached_local_context_tokens` reads
        # whatever the resolved server's OWN `/v1/models` (or llama-
        # server's `/props`) reports for this exact model id, short-TTL
        # cached the same way `providers.ollama.get_catalog` is (research
        # doc section 8/10: most local servers fix context at launch time,
        # so Halo reads it back rather than requesting one); unknown (the
        # server is unreachable, or never reported a number) falls back to
        # the bare dataclass default, same as every other "nothing known
        # yet" case on this page.
        if ref.local:
            from halo_harness.providers.huggingface_local_resolve import cached_local_context_tokens
            ctx = cached_local_context_tokens(ref.host, ref.model, env=None)
            from halo_harness.providers.hf_profile import window  # 3.3.8.0 R2: the steward's window for the server
            ctx = window(ref, ctx)
            return ModelProfile(context_tokens=ctx) if ctx else ModelProfile()
        if ref.host is None:
            from halo_harness.providers.huggingface_catalog import load_hf_models_json
            bare_id = ref.model.split(":", 1)[0]
            entry = load_hf_models_json(state_dir).get(bare_id)
            if entry:
                return _profile_from_models_json_entry(entry)
        return ModelProfile()

    if ref.provider == "experiential":
        # Halo 2.0.4 round 2: the gateway's own `GET /v1/models` catalog
        # (`providers.experiential_catalog`) carries real context/price/
        # capability fields DIRECTLY, for every slug it lists -- including
        # a Claude one (`xp:claude-haiku-4.5`) -- so this one lookup runs
        # regardless of which dialect `ref.dialect` ended up being
        # (anthropic-passthrough/openai-chat/openai-responses); never the
        # models.dev cross-check the `openai` branch above needs (this
        # catalog is self-contained, unlike the bare OpenAI `/v1/models`).
        from halo_harness.providers.experiential_catalog import xp_picker_fields
        fields = xp_picker_fields(ref.model, state_dir)
        is_claude = ref.dialect == "anthropic-passthrough"
        if fields:
            price_in_pm, price_out_pm = fields.get("price_in_per_m"), fields.get("price_out_per_m")
            cache_r_pm, cache_w_pm = fields.get("price_cache_read_per_m"), fields.get("price_cache_write_per_m")
            return ModelProfile(
                context_tokens=fields.get("context_tokens") or (200000 if is_claude else 128000),
                max_output_tokens=fields.get("max_output_tokens") or (8192 if is_claude else 16384),
                vision=is_claude,
                reasoning="native" if is_claude else ("openai" if fields.get("supports_reasoning") else "none"),
                price_in=price_in_pm / 1_000_000 if isinstance(price_in_pm, (int, float)) else None,
                price_out=price_out_pm / 1_000_000 if isinstance(price_out_pm, (int, float)) else None,
                price_cache_read=cache_r_pm / 1_000_000 if isinstance(cache_r_pm, (int, float)) else None,
                price_cache_write=cache_w_pm / 1_000_000 if isinstance(cache_w_pm, (int, float)) else None,
            )
        # Halo 2.0.4 round 5 ("new labs coverage" deliverable 2 -- "the same
        # gap Databricks had"): the cached `experiential-models.json` has no
        # row for this slug yet (not refreshed, or genuinely new) -- try the
        # same vendor-family models.dev lookup the Databricks/OpenRouter
        # branches use (`vendor_family_profile_fields`) before falling to
        # the bare Claude/dataclass defaults below.
        from halo_harness.providers.models_dev import load_models_dev_json, vendor_family_profile_fields
        family_fields = vendor_family_profile_fields(ref.model, load_models_dev_json(state_dir))
        if family_fields:
            return ModelProfile(
                context_tokens=family_fields.get("context_tokens") or (200000 if is_claude else 128000),
                max_output_tokens=family_fields.get("max_output_tokens") or (8192 if is_claude else 16384),
                vision=bool(family_fields.get("vision", False)) or is_claude,
                reasoning="native" if is_claude else family_fields.get("reasoning", "none"),
                price_in=family_fields.get("price_in"), price_out=family_fields.get("price_out"),
                price_cache_read=family_fields.get("price_cache_read"),
                price_cache_write=family_fields.get("price_cache_write"),
            )
        if is_claude:
            return ModelProfile(context_tokens=200000, max_output_tokens=8192, reasoning="native", vision=True)
        return ModelProfile()

    if ref.provider == "chatgpt":
        # 3.6.0.51: the same models.dev facts as oai: (context, output, vision, reasoning) and NO price: the plan
        # pays (providers/chatgpt_cost.py); the account's own list stands in for the context window when
        # models.dev does not know the id.
        from dataclasses import replace
        from halo_harness.providers.chatgpt_catalog import load_models_json as _plan_models
        base = resolve_model_profile(ModelRef(raw=f"oai:{ref.model}", provider="openai", model=ref.model,
                                              dialect=ref.dialect), state_dir)
        ctx = (_plan_models(state_dir).get(ref.model) or {}).get("context_window")
        if base == ModelProfile() and isinstance(ctx, int):
            base = replace(base, context_tokens=ctx)
        return replace(base, price_in=None, price_out=None, price_cache_read=None, price_cache_write=None)

    if ref.provider == "openai":
        # Halo 2.0.3 round 5i part 1: two tiers, same shape huggingface's
        # own branch above uses -- `GET /v1/models` (`providers.openai_
        # catalog`) carries no context/pricing at all (docs/harness/
        # OPENAI-RESEARCH.md section 3, confirmed live), so the real
        # source here is models.dev's cross-check (the refreshed `~/.halo/
        # models-dev.json` cache first, else the vendored package
        # fallback), never that catalog file. Dataclass default when
        # neither source names this id (an id the live `/v1/models` probe
        # proved exists but models.dev doesn't carry yet).
        from halo_harness.providers.models_dev import (
            load_models_dev_json, load_vendored_openai_fallback, openai_entries_from_full_models_dev,
            openai_profile_fields_from_models_dev,
        )
        refreshed = openai_entries_from_full_models_dev(load_models_dev_json(state_dir)).get(ref.model)
        vendored = refreshed or load_vendored_openai_fallback().get(ref.model)
        if vendored:
            fields = openai_profile_fields_from_models_dev(vendored)
            return ModelProfile(
                context_tokens=fields.get("context_tokens", 128000),
                max_output_tokens=fields.get("max_output_tokens", 16384),
                vision=bool(fields.get("vision", False)),
                reasoning=fields.get("reasoning", "none"),
                price_in=fields.get("price_in"), price_out=fields.get("price_out"),
                price_cache_read=fields.get("price_cache_read"), price_cache_write=fields.get("price_cache_write"),
            )
        return ModelProfile()

    models = load_models_json(state_dir)
    entry = models.get(ref.model)
    if entry:
        profile = _profile_from_models_json_entry(entry)
        if ref.dialect == "anthropic-passthrough" and profile.reasoning == "none":
            profile = ModelProfile(**{**profile.__dict__, "reasoning": "native"})
        return profile

    profiles = routes.get("profiles") or {}
    raw_entry = profiles.get(ref.model) or profiles.get("default")
    if raw_entry:
        return ModelProfile(
            context_tokens=raw_entry.get("context_tokens") or 128000,
            max_output_tokens=raw_entry.get("max_output_tokens") or 16384,
            vision=bool(raw_entry.get("vision", False)),
            reasoning=raw_entry.get("reasoning", "native" if ref.dialect == "anthropic-passthrough" else "none"),
            parallel_tools=bool(raw_entry.get("parallel_tools", True)),
            reasoning_passback=bool(raw_entry.get("reasoning_passback", False)),
            price_in=raw_entry.get("price_in"),
            price_out=raw_entry.get("price_out"),
            price_cache_read=raw_entry.get("price_cache_read"),
            price_cache_write=raw_entry.get("price_cache_write"),
        )

    # H8 scope C: the vendored fallback tier -- consulted only once neither
    # a live/cached probe NOR an explicit routes.json profile had anything,
    # so it can never override a real probe or a user's own override.
    #
    # H9 whole-tree review finding 22: for `databricks`, this is now a
    # THREE-step chain, not one lookup -- verified: the vendored package
    # fallback's 30 rows included none of the plan's own work-default
    # models (`databricks-deepseek-v4-1-flash`, `-kimi-k3`, `-glm-5-3`),
    # so all three silently fell all the way through to the bare 128k/16k
    # dataclass guess, triggering auto-compaction at ~90k tokens instead of
    # the real ~773k these models actually support.
    if ref.provider == "databricks":
        from halo_harness.providers.models_dev import (
            databricks_entries_from_full_models_dev, load_models_dev_json, load_vendored_databricks_fallback,
        )
        # (a) the REFRESHED cache `halo models --refresh` wrote to
        # <state_dir>/models-dev.json -- fresher than the committed
        # vendored file, and (finding 22) never actually read by anything
        # until now (`load_models_dev_json` had no caller at all).
        refreshed_entry = databricks_entries_from_full_models_dev(load_models_dev_json(state_dir)).get(ref.model)
        vendored = refreshed_entry or load_vendored_databricks_fallback().get(ref.model)
        if vendored:
            profile = _profile_from_vendored_databricks_entry(vendored)
            if ref.dialect == "anthropic-passthrough" and profile.reasoning == "none":
                profile = ModelProfile(**{**profile.__dict__, "reasoning": "native"})
            return profile
        # Halo 2.0.4 round 5 ("Databricks enumeration"): neither this exact
        # endpoint id nor models.dev's own `databricks` provider entry (30
        # ids, confirmed stale against the newer families named in the
        # roadmap section) carries a row for it -- try the VENDOR's own
        # models.dev entry via the family fallback (strip "databricks-",
        # normalize version punctuation, parse a Bedrock-style external
        # endpoint id) before falling to (b)'s request-shaping-only
        # `model_table.json` row. `foundation_model_name` (scope I's own
        # `dbx-endpoints.json` cache, a plain file read -- no network)
        # often names the real model more precisely than the endpoint's own
        # (sometimes operator-chosen) `name`.
        from halo_harness.providers.databricks import load_dbx_endpoints_json
        from halo_harness.providers.models_dev import vendor_family_profile_fields
        endpoint_info = load_dbx_endpoints_json(state_dir).get(ref.model)
        foundation_model_name = (endpoint_info or {}).get("foundation_model_name") if isinstance(
            endpoint_info, dict) else None
        family_fields = vendor_family_profile_fields(
            ref.model, load_models_dev_json(state_dir), foundation_model_name=foundation_model_name)
        if family_fields:
            reasoning = family_fields.get("reasoning", "none")
            if ref.dialect == "anthropic-passthrough" and reasoning == "none":
                reasoning = "native"
            return ModelProfile(
                context_tokens=family_fields.get("context_tokens", 128000),
                max_output_tokens=family_fields.get("max_output_tokens", 16384),
                vision=bool(family_fields.get("vision", False)), audio=bool(family_fields.get("audio", False)),
                reasoning=reasoning,
                price_in=family_fields.get("price_in"), price_out=family_fields.get("price_out"),
                price_cache_read=family_fields.get("price_cache_read"),
                price_cache_write=family_fields.get("price_cache_write"),
            )
        # (b) model_table.json's own per-model row -- built for REQUEST
        # SHAPING (providers/profiles.py's ProviderProfile), not economics,
        # but it DOES already carry a real, hand-verified `context_tokens`/
        # `max_tokens_default` for every one of this harness's own pinned
        # work-default models (e.g. 1,048,576 for all three named above) --
        # a far better answer than the bare dataclass guess below, even
        # though it can't supply pricing/vision.
        from halo_harness.providers.profiles import load_model_table
        table_entry = (load_model_table().get("databricks") or {}).get(ref.model)
        if isinstance(table_entry, dict) and isinstance(table_entry.get("context_tokens"), int):
            reasoning = "native" if ref.dialect == "anthropic-passthrough" else (
                "native" if table_entry.get("reasoning_effort_supported") else "none")
            return ModelProfile(
                context_tokens=table_entry["context_tokens"],
                max_output_tokens=table_entry.get("max_tokens_cap") or table_entry.get("max_tokens_default")
                or 16384,
                reasoning=reasoning,
            )
    elif ref.provider == "openrouter":
        from halo_harness.providers.models_dev import load_vendored_openrouter_fallback
        vendored_entry = load_vendored_openrouter_fallback().get(ref.model)
        if vendored_entry:
            return _profile_from_models_json_entry(vendored_entry)
        # Halo 2.0.4 round 5 ("new labs coverage" deliverable 2 -- "the
        # same gap Databricks had"): an `or:<vendor>/<slug>` id with no
        # vendored OpenRouter row of its own (a brand-new listing `halo
        # models --refresh` hasn't re-synced yet) still gets a models.dev
        # vendor lookup -- `ref.model`'s own leading `<vendor>/` segment is
        # a much more reliable hint here than the bare-prefix guess the
        # Databricks/Experiential call sites fall back to, since an
        # OpenRouter id already names its vendor explicitly.
        from halo_harness.providers.models_dev import load_models_dev_json, vendor_family_profile_fields
        vendor_hint = ref.model.split("/", 1)[0] if "/" in ref.model else None
        family_fields = vendor_family_profile_fields(
            ref.model, load_models_dev_json(state_dir), vendor_hint=vendor_hint)
        if family_fields:
            return ModelProfile(
                context_tokens=family_fields.get("context_tokens", 128000),
                max_output_tokens=family_fields.get("max_output_tokens", 16384),
                vision=bool(family_fields.get("vision", False)), audio=bool(family_fields.get("audio", False)),
                reasoning=family_fields.get("reasoning", "none"),
                price_in=family_fields.get("price_in"), price_out=family_fields.get("price_out"),
                price_cache_read=family_fields.get("price_cache_read"),
                price_cache_write=family_fields.get("price_cache_write"),
            )

    if ref.dialect == "anthropic-passthrough":
        return ModelProfile(context_tokens=200000, max_output_tokens=8192, reasoning="native")
    return ModelProfile()


class CostMeter:
    """Accumulates a session's cost across turns. OpenRouter reports actual
    USD cost per response (when the request carried `"usage":{"include":true}`,
    which providers.translate.anthropic_to_openai does not set today -- H4's
    "cost meter" milestone item is what wires that request flag AND reads
    the resulting `usage.cost` field; until then every OpenRouter turn is
    also `None`/unknown, exactly like Databricks, so `has_cost_data` starts
    True and simply never flips to a real number in H0 -- that's expected,
    not a bug). Databricks never reports a raw `usage.cost` field on the
    wire at all, on any gateway dialect -- but since 1.0.1 hotfix 14, when
    this session's `ModelProfile` resolved a real per-token price for the
    Databricks endpoint (a models.dev `databricks` catalog entry; see
    `resolve_model_profile`'s three-tier chain above), `_fallback_cost`
    below computes a real running cost for it exactly like any other
    provider. Still "n/a" whenever no such price was resolved, which
    remains the common case for most endpoints.

    H5 scope D: when a response has no `usage.cost` (an OpenRouter reply
    that genuinely omitted it, or ANY other host/route -- `ant:`, Databricks
    Claude passthrough, a plain openai-chat gateway with no cost field),
    `_fallback_cost` applies OpenCode's own formula (Appendix G) --
    `input*price_in + output*price_out + reasoning*price_out` (reasoning
    billed at the OUTPUT rate), plus, since H5c, `cache_read*price_cache_read
    + cache_write*price_cache_write` as their OWN line items -- but ONLY
    when this meter was actually constructed with real per-token pricing
    (`price_in`/`price_out`, normally `ModelProfile.price_in`/`price_out`
    from models.json); with neither `usage.cost` nor pricing, behaviour is
    unchanged from before (`has_cost_data` flips False -- "n/a"). H5c Extra
    (from the H8 must-do list): `price_cache_read`/`price_cache_write` are
    optional independently of `price_in`/`price_out` -- a source with plain
    input/output pricing but no cache breakdown (most vendored/fallback
    rows) still gets a real fallback cost, with cache tokens folded into
    the ordinary `price_in` rate (never $0 -- the documented approximation
    this replaces only when the SPECIFIC cache rate isn't known); not the
    tiered-pricing/`context_over_200k` version of the formula."""

    def __init__(self, *, price_in: Optional[float] = None, price_out: Optional[float] = None,
                 price_cache_read: Optional[float] = None, price_cache_write: Optional[float] = None) -> None:
        self.total_usd: float = 0.0
        self.turns: int = 0
        # Halo 3.3.3.1 "cost counts what it knows": `total_usd` is the sum
        # of every PRICED call (this meter's and every finished child's);
        # `has_cost_data` means "complete" -- every part priced. A call
        # with no price leaves the total alone, flips `has_cost_data`
        # False and is counted in `unknown_calls`, its model ref named
        # once in `unknown_models`. `cost_fields()` is the one shape every
        # publisher sends.
        self.has_cost_data: bool = True
        self.unknown_calls: int = 0
        self.unknown_models: list = []
        self.price_in = price_in
        self.price_out = price_out
        self.price_cache_read = price_cache_read
        self.price_cache_write = price_cache_write
        # 1.0.1 hotfix 14: cumulative raw token totals, tracked regardless of
        # whether a dollar cost could be computed at all -- the status bar's
        # own "in 12k out 3k" fallback (`model_display.format_status_cost`)
        # when NO price is known for this session's model (the status bar
        # must show something other than a bare "$?").
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0
        # Halo 2.0.3 round 5e: "saved versus cloud" -- set ONLY by
        # `add_savings` below, which a session calls alongside `add_usage`
        # for an ol:/hf:local/hf:mlx turn only (never for a cloud-model
        # session -- `Session.__init__` never even resolves a reference
        # price for one). `saved_price_in`/`saved_price_out`/`saved_price_
        # source` are the ONE reference price this meter's whole running
        # `saved_usd` total was computed against, resolved once at session
        # start and pinned for the session's life (switching models
        # mid-session, e.g. a hybrid-escalation auto-switch, does not
        # reprice EARLIER turns -- the figure is "what was saved so far
        # under the policy that was active", not retroactively rebased).
        self.saved_usd: float = 0.0
        self.saved_turns: int = 0
        self.saved_price_in: Optional[float] = None
        self.saved_price_out: Optional[float] = None
        self.saved_price_source: Optional[str] = None

    def _accumulate_tokens(self, usage) -> None:
        if not isinstance(usage, dict):
            return
        input_tokens = usage.get("input_tokens")
        if isinstance(input_tokens, int):
            self.total_input_tokens += input_tokens
        output_tokens = usage.get("output_tokens")
        if isinstance(output_tokens, int):
            self.total_output_tokens += output_tokens

    def _fallback_cost(self, usage) -> Optional[float]:
        if not isinstance(usage, dict) or self.price_in is None or self.price_out is None:
            return None
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if not isinstance(input_tokens, int) or not isinstance(output_tokens, int):
            return None
        reasoning = usage.get("reasoning_tokens")
        reasoning = reasoning if isinstance(reasoning, int) else 0
        # H5c Extra: cache_read_input_tokens/cache_creation_input_tokens are
        # SEPARATE fields from input_tokens (see agent/loop.py's own
        # _total_prompt_tokens, which sums all three for context-window
        # accounting) -- before this fix they were silently left out of the
        # fallback formula entirely (not merely mispriced). Billed at their
        # OWN rate when this model's source supplied one, else at the
        # ordinary price_in rate (still billed, just approximated).
        cache_read = usage.get("cache_read_input_tokens")
        cache_read = cache_read if isinstance(cache_read, int) else 0
        cache_write = usage.get("cache_creation_input_tokens")
        cache_write = cache_write if isinstance(cache_write, int) else 0
        cache_read_rate = self.price_cache_read if self.price_cache_read is not None else self.price_in
        cache_write_rate = self.price_cache_write if self.price_cache_write is not None else self.price_in
        return (input_tokens * self.price_in + (output_tokens + reasoning) * self.price_out
                + cache_read * cache_read_rate + cache_write * cache_write_rate)

    def _note_unknown(self, models, calls: int = 1) -> None:
        self.has_cost_data = False
        self.unknown_calls += max(0, int(calls or 0))
        for m in models or ():
            if isinstance(m, str) and m and m not in self.unknown_models:
                self.unknown_models.append(m)

    def cost_fields(self) -> dict:
        """The ONE cost shape every publisher sends (3.3.3.1): `cost_usd`
        the priced sum, `cost_complete` whether every part was priced,
        `cost_unknown` the model refs that answered with no price."""
        return {"cost_usd": self.total_usd, "cost_complete": bool(self.has_cost_data),
                "cost_unknown": list(self.unknown_models)}

    def add_usage(self, provider: str, usage: Optional[dict], *, model: Optional[str] = None) -> Optional[float]:
        """Record one turn's usage; returns this turn's cost in USD, or None
        if unknown/unavailable for this provider or response.

        1.0.1 hotfix 14: Databricks used to hard-exit here before ever
        reaching `_fallback_cost` -- "gateway-type-blind, never reports
        cost" -- which made sense back when no per-endpoint Databricks
        price existed anywhere in the harness. Hotfix 12 gave
        `resolve_model_profile` a real per-endpoint price for a Databricks
        model whose name matches a models.dev `databricks` entry (used to
        build THIS meter's own `price_in`/`price_out` at session start), so
        Databricks now flows through the exact same
        `usage["cost"] -> _fallback_cost -> has_cost_data=False` pipeline as
        every other provider: still "n/a" whenever no price was resolved
        (the common case, unchanged), but a real running total whenever one
        was. `provider` is kept as a parameter (some callers still log it)
        but no longer branches here."""
        self.turns += 1
        self._accumulate_tokens(usage)
        cost = usage.get("cost") if isinstance(usage, dict) else None
        if isinstance(cost, (int, float)) and not isinstance(cost, bool):
            cost = float(cost)
            self.total_usd += cost
            return cost
        fallback = self._fallback_cost(usage)
        if fallback is not None:
            self.total_usd += fallback
            return fallback
        self._note_unknown([model] if model else [])
        return None

    def add_child_total(self, *, cost_usd: Optional[float], has_cost_data: bool = True, turns: int = 0,
                        cost_complete: Optional[bool] = None, cost_unknown: Optional[list] = None,
                        unknown_calls: int = 0) -> None:
        """H9 whole-tree review finding 13: rolls a sub-agent's ALREADY-
        COMPUTED cost total into this (the PARENT's) meter -- adds the
        child's own dollar figure directly rather than re-deriving it via
        `add_usage(provider, usage)`, which would price it against THIS
        meter's own `price_in`/`price_out` (the PARENT's model) even
        though a sub-agent may run an entirely different, differently-
        priced model (`Task(model=...)`/an AgentSpec's own `model:`
        frontmatter) -- re-deriving would silently mis-price every such
        child's spend. `has_cost_data` is ANDed (never OR'd): once any
        part of the session's total spend -- parent or any child -- is
        unknown (e.g. a Databricks child, which never reports cost),
        the COMBINED total is honestly unknown too, not a silent
        under-count presented as a complete figure.

        3.3.3.1: the child's priced part still joins `total_usd` (an
        unknown part no longer throws the known part away); `cost_complete`
        / `cost_unknown` are the child's own `cost_fields()` (they win over
        the older `has_cost_data` keyword), so the parent's `cost_unknown`
        names every model, at any depth, that answered with no price."""
        self.turns += turns
        if cost_usd is not None:
            self.total_usd += cost_usd
        complete = has_cost_data if cost_complete is None else cost_complete
        if not complete:
            self._note_unknown(cost_unknown or [], unknown_calls)

    def set_savings_reference(self, *, price_in: Optional[float], price_out: Optional[float],
                               source: str) -> None:
        """Pins the ONE reference price (USD/token) `add_savings` prices
        every turn against, and `source` (a short human phrase for `/cost`'s
        own breakdown -- e.g. `"escalation target or:anthropic/claude-..."`
        or `"catalog median (30 priced models)"`) naming WHY. Called once,
        at session start, only for an ol:/hf:local/hf:mlx session
        (`model.is_local_model_ref`) -- never for a cloud-model session, so
        `saved_usd` simply never accumulates for one (pinned by tests)."""
        self.saved_price_in = price_in
        self.saved_price_out = price_out
        self.saved_price_source = source

    def add_savings(self, usage: Optional[dict]) -> Optional[float]:
        """Mirrors `add_usage`'s own `_fallback_cost` arithmetic EXACTLY
        (input*price_in + (output+reasoning)*price_out, cache tokens at
        their own rate or price_in -- pinned the same way `_fallback_cost`
        already is) but against `saved_price_in`/`saved_price_out` instead
        of this meter's own `price_in`/`price_out` -- "what this turn's
        tokens would have cost on the reference price", added to the
        running `saved_usd` total. Returns None (and changes nothing) when
        no reference price was ever set (`set_savings_reference` never
        called -- a cloud-model session) or `usage` is unusable, exactly
        the same shape `add_usage`/`_fallback_cost` already use for "price
        unknown"."""
        if self.saved_price_in is None or self.saved_price_out is None:
            return None
        saved = self._fallback_cost_at(usage, price_in=self.saved_price_in, price_out=self.saved_price_out)
        if saved is None:
            return None
        self.saved_usd += saved
        self.saved_turns += 1
        return saved

    def _fallback_cost_at(self, usage, *, price_in: float, price_out: float) -> Optional[float]:
        """The SAME formula `_fallback_cost` uses, parameterized on a
        caller-given price pair instead of `self.price_in`/`self.price_out`
        -- factored out so `add_savings` (above) can never drift from the
        ordinary cost arithmetic's own pinned behaviour."""
        if not isinstance(usage, dict):
            return None
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if not isinstance(input_tokens, int) or not isinstance(output_tokens, int):
            return None
        reasoning = usage.get("reasoning_tokens")
        reasoning = reasoning if isinstance(reasoning, int) else 0
        cache_read = usage.get("cache_read_input_tokens")
        cache_read = cache_read if isinstance(cache_read, int) else 0
        cache_write = usage.get("cache_creation_input_tokens")
        cache_write = cache_write if isinstance(cache_write, int) else 0
        return (input_tokens * price_in + (output_tokens + reasoning) * price_out
                + cache_read * price_in + cache_write * price_in)


def cost_fields_of(meter) -> dict:
    """`meter.cost_fields()` for a real `CostMeter`, the same shape read off
    any stand-in (a test's SimpleNamespace) that only has `total_usd` /
    `has_cost_data` -- 3.3.3.1's one publisher shape."""
    fn = getattr(meter, "cost_fields", None)
    if callable(fn):
        return fn()
    total = getattr(meter, "total_usd", None)
    return {"cost_usd": float(total) if isinstance(total, (int, float)) else 0.0,
            "cost_complete": bool(getattr(meter, "has_cost_data", True)),
            "cost_unknown": list(getattr(meter, "unknown_models", None) or [])}


def known_cost(meter) -> Optional[float]:
    """The priced part of `meter`'s spend for a stored figure (a log node, the
    sessions registry): the total whenever anything is priced or the session
    is complete, None only when nothing at all had a price (never a 0.0 that
    a sum would read as "free")."""
    if meter is None:
        return None
    f = cost_fields_of(meter)
    return f["cost_usd"] if (f["cost_complete"] or f["cost_usd"] > 0) else None
