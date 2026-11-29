"""halo_harness.agent.model_switch_dry -- 3.6.0.33 M ("the model you pick is the model you get"): what a switch would
change, before anything moves. The control socket's `model` with `dry: true` answers it (remote/handle.py,
remote/print_handle.py); Studio's Cost drawer asks it while the pointer rests on a model (GET
crew/agent-model/preview).

    preview(session, ref, model_profile) -> dict

The report is `model_switch.plan`'s, with `after_line` (the words the step prints once it moved): the window and
where it comes from, whether this conversation fits or is compacted, what is converted, tools, effort, the load time
of a local model. NOTHING MOVES: no queue, no log node, no status event, nothing saved (plan reads; only
`model_switch.finish` writes, and this never calls it). An `ol:` target is answered from facts this process already
holds -- the catalog it last read, the steward profile and the learned cap on disk, the server version it already
knows -- so a preview opens no connection to a model server.
"""

from __future__ import annotations

BUSY_LINE = "A turn is running: what a switch would change is read between turns."
DROPPED = ("caps",)
# what a preview answers: plan()'s report without its caps, and after_line (the suite's stand-in answers the same keys)
REPORT_KEYS = ("from", "to", "why", "window", "source", "ceiling", "prompt_tokens", "compacted", "converted",
               "tools_max", "reserve", "effort", "effort_kind", "target_tokens", "compact_at", "needs_compaction",
               "load_s", "load_source", "line", "after_line")


def _held_catalog(host):
    """The catalog this process last read from `host`, whatever its age; None when it read none."""
    from halo_harness.providers import ollama as O
    with O._CATALOG_LOCK:
        got = O._CATALOG_CACHE.get(host.url)
    return got[1] if got else None


def _held_version(host):
    from halo_harness.providers import ollama as O
    with O._VERSION_CACHE_LOCK:
        return O._version_cache.get(host.url)


def held_facts(session, ref) -> dict:
    """plan()'s keyword facts for `ref`, from what is held: {catalog_row, profile, tools_probe, readers}."""
    if getattr(ref, "provider", "") != "ollama":
        return {}
    from halo_harness.agent.model_switch import _env
    from halo_harness.providers.ollama import resolve_ollama_host
    from halo_harness.providers.ollama_hw import catalog_row
    try:
        host = resolve_ollama_host(ref.host, _env(session))
    except Exception:  # a host the config cannot name: the report says the window is unknown
        host = None
    state_dir = getattr(session, "state_dir", None)

    def _learned(h, model, row=None):
        from halo_harness.providers.ollama_calibrate import lookup_learned_cap
        if state_dir is None:
            return None
        return lookup_learned_cap(state_dir, host_url=h.url, model=model, digest=(row or {}).get("digest"),
                                  ollama_version=_held_version(h))

    readers = {"catalog": lambda h: _held_catalog(h) if h is not None else None, "learned_cap": _learned}
    if host is None:
        return {"profile": {}, "readers": readers}
    catalog = _held_catalog(host)
    row = catalog_row(catalog, ref.model) if catalog else None
    from halo_harness.ollama_steward.profiles import lookup
    profile = lookup(host, ref.model, role=getattr(session, "role_name", None) or "") or {}
    probe = None
    digest = (row or {}).get("digest")
    if digest and state_dir is not None:
        from halo_harness.providers.ollama_capability import load_capability_cache
        entry = load_capability_cache(state_dir).get(digest)
        probe = entry.get("tool_calls") if isinstance(entry, dict) else None
    # an empty profile ({}) still tells plan() the facts were given: it never reads them again itself
    return {"catalog_row": row, "profile": profile, "tools_probe": probe, "readers": readers}


def preview(session, ref, model_profile) -> dict:
    """What `/model <ref>` would do to `session` now; refused (ValueError, BUSY_LINE) while a turn runs."""
    if getattr(session, "busy", False):
        raise ValueError(BUSY_LINE)
    from halo_harness.agent.model_switch import after_line, plan
    report = plan(session, ref, model_profile=model_profile, why="/model", **held_facts(session, ref))
    out = {k: v for k, v in report.items() if k not in DROPPED}
    out["after_line"] = after_line(report)
    return out
