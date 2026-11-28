"""halo_harness.studio.local_hosts_view -- Halo 3.3.5.0 R1: the Local tab's
Hosts page, every server Halo knows as one card (the routes are
studio/local_api.py). Built on the Ollama panel's view
(studio/ollama_hosts_view.hosts_view: the card, the findings, the fit plan),
never a model call and never a write to a server.

    hosts(state_dir) -> {hosts: [host], at, mode}
    host {name, url, kind, source (configured | discovered | local server |
          managed server (3.3.5.0 R5: one Halo started; `managed` {id, pid, port, model, flags, ready, alive, log,
          stop_cli, log_cli}) | member), version, host {addr, url, name, started, last_seen, audit_count, error} | None
          (3.3.7.0 R1: the paired halo host that serves it, host_client.host_block), served_here, served_by, loaded [{model, size,
          size_vram, vram_pct, expires, context_length}], card_lines, profiles
          {model: profile}, users [{from, calls}] (the ledger's `from`, 24 h),
          finding (the newest open one's line) | None, findings, plan {says,
          fits_now, chosen {kind, says, lose, fits, changes}} | None, models
          [names], controls {ok, via, why}, log {state, line, path, why, debug, tail_cli, rung} | None (3.3.6.0 R3)}

`controls` says whether Load / Unload / keep-alive work from here: a host this
machine serves, yes; a host a paired halo host serves, through it (its
`host.allow_control` and this peer's grant); anything else no, with the reason.
"""

from __future__ import annotations

import time
from typing import Optional

from halo_harness.ollama_steward.host_reads import host_block  # 3.3.7.0 R1

KINDS = {"ollama": "Ollama", "openai": "OpenAI-dialect gateway"}


def kind_of(host) -> str:
    from halo_harness.providers.ollama import host_is_openai_dialect
    return KINDS["openai" if host_is_openai_dialect(host) else "ollama"]


def _loaded(rows) -> list:
    out = []
    for x in rows or []:
        size, vram = x.get("size"), x.get("size_vram")
        pct = round(100.0 * vram / size) if isinstance(size, int) and size > 0 and isinstance(vram, int) else None
        out.append({"model": x.get("model"), "size": size, "size_vram": vram, "vram_pct": pct,
                    "expires": x.get("expires"), "context_length": x.get("context_length")})
    return out


def _benched(rows: list, host_name: str) -> list:
    """3.3.6.0 R5: each loaded model's speed card line ("187 tok/s at 32k, the bench"), when the bench ran it here."""
    try:
        from halo_harness.config.paths import bridge_home
        from halo_harness.providers.local_bench_runs import speed_index
        idx = speed_index(bridge_home(), host_name)
    except Exception:
        idx = {}
    for r in rows:
        sp = idx.get(r.get("model")) or {}
        r["bench"] = (f"{sp['tok_s']:.0f} tok/s at {sp['at_window'] // 1024}k (the bench"
                      + (", over the LAN from " + str(sp.get("measured_from") or "a peer") if sp.get("over_lan") else "") + ")"
                      if isinstance(sp.get("tok_s"), (int, float)) and isinstance(sp.get("at_window"), int) else None)
    return rows


def users_by_host(state_dir) -> dict:
    """{host name here: [{from, calls}]} over the last 24 h (None = this machine)."""
    from halo_harness.ollama_steward.ledger import read_calls
    from halo_harness.studio.local_traffic import _ctx
    from halo_harness.studio.ollama_hosts_view import line_host
    hosts, servers = _ctx()
    out: dict = {}
    for x in read_calls(state_dir, since=86400.0):
        h = line_host(x, hosts, servers)
        who = out.setdefault(h, {})
        who[x.get("from")] = who.get(x.get("from"), 0) + 1
    return {h: sorted(({"from": k, "calls": v} for k, v in who.items()), key=lambda r: -r["calls"]) for h, who in out.items()}


OLLAMA_API = "Ollama's API"


API_READER = "/api/version and /api/ps"  # ollama_steward/hardware.hardware_card's note for its read of the server


def silent(card: Optional[dict]) -> str:
    """Why the card's last read of the server got no Ollama answer (nothing listening, or something that is not
    Ollama: a sign-in page, a 401, a redirect), else "". A read that was not made (the test flag, a seeded card) is
    not a silence."""
    for s in (card or {}).get("sources") or []:
        if isinstance(s, dict) and s.get("reader") == API_READER and s.get("ok") is False \
                and s.get("detail") != "background reads are off":
            return str(s.get("detail") or "no answer")
    return ""


def controls(host_url: str, host_name: str, served: bool, *, configured_ollama: bool = False, quiet: str = "") -> dict:
    """{ok, via, why, member?, member_host?} for Load / Unload on this host from here; 3.3.7.0 R2: `via: "host"` (ok)
    when a paired halo host serves it and this peer holds its `control` grant (studio/local_host_acts.host_controls);
    else the line that says how. 3.6.0.0 R8: an `ollama.hosts` entry (native Ollama) no paired halo host serves is
    controlled from here through Ollama's own API (`via: "Ollama's API"`: /api/generate with keep_alive, /api/pull,
    /api/ps) -- nothing runs on that machine but Ollama; a halo host that serves it keeps its own rules. `quiet`
    (`silent(card)`): the last read got no Ollama answer -- Warm, Unload and Measure wait, saying why, until Refresh
    reads one (a paired halo host says its own "did not answer")."""
    gone = "" if not (quiet and configured_ollama) else (
        f"{host_name} did not answer as Ollama when it was last read ({quiet}): Warm, Unload and Measure wait "
        f"until it does (Refresh reads it again; halo local ps --host {host_name})")
    if served:
        return {"ok": False, "via": "", "why": gone} if gone else {"ok": True, "via": "this machine", "why": ""}
    from halo_harness.studio.local_host_acts import host_controls
    hc = host_controls(host_url, host_name) if host_url else None
    if hc is not None and hc["ok"]:
        return hc
    if hc is None and configured_ollama:
        return {"ok": False, "via": "", "why": gone} if gone else {"ok": True, "via": OLLAMA_API, "why": ""}
    got = _served_by(host_url, host_name)
    return got if hc is None else hc


def _served_by(host_url: str, host_name: str) -> dict:
    from halo_harness.ollama_steward.resources_share import serving
    from halo_harness.providers.local_bench_link import offer_line  # 3.3.8.1: one wording, the two commands
    who = serving(host_url, host_name)
    return {"ok": False, "via": "", "why": offer_line(host_url, host_name), **(who or {})}


def _finding(fs: list) -> Optional[str]:
    open_ = [f for f in fs if not f.get("applied")]
    return (open_[-1].get("finding") if open_ else None) or None


def _plan(p: Optional[dict]) -> Optional[dict]:
    if not p:
        return None
    ch = p.get("chosen")
    opt = p["options"][ch] if isinstance(ch, int) and 0 <= ch < len(p.get("options") or []) else None
    keep = ("kind", "says", "lose", "fits", "changes", "server_hint")
    return {"says": p.get("says"), "fits_now": p.get("fits_now"), "chosen": {k: opt.get(k) for k in keep} if opt else None}


def _configured(h: dict, host_obj, users: dict) -> dict:
    card = h.get("card") or {}
    from halo_harness.studio.ollama_hosts_view import catalog_of
    names = [str(r.get("model") or r.get("name")) for r in (catalog_of(host_obj).get("models") or []) if isinstance(r, dict)]
    return {"name": h["name"], "url": h["url"], "kind": kind_of(host_obj), "source": "configured",
            "version": (card.get("server") or {}).get("version"), "served_here": h["served_here"],
            "served_by": "this machine" if h["served_here"] else "another machine",
            "loaded": _benched(_loaded(h.get("loaded")), h["name"]), "card_lines": h.get("card_lines") or [],
            "profiles": {k.split("|", 1)[1]: v for k, v in (h.get("profiles") or {}).items()},
            "users": users.get(h["name"], []), "finding": _finding(h.get("findings") or []),
            "findings": len([f for f in h.get("findings") or [] if not f.get("applied")]), "plan": _plan(h.get("plan")),
            "models": names, "log": _log(host_obj),
            "controls": controls(h["url"], h["name"], h["served_here"], quiet=silent(h.get("card")),
                                 configured_ollama=host_obj is not None and kind_of(host_obj) == KINDS["ollama"]),
            "host": None if h["served_here"] else host_block(h["url"]), "cut_off": _cut_off(h["url"])}


def _cut_off(url: str) -> list:
    """3.6.0.27 W: the line of a measurement of this server that was cut off (providers/ollama_measure_guard.cut_off)."""
    try:
        from halo_harness.config.paths import bridge_home
        from halo_harness.providers.ollama_measure_guard import cut_off
        return cut_off(bridge_home(), url)
    except Exception:
        return []


def _log(host_obj) -> Optional[dict]:
    """3.3.6.0 R3: the host's log status line (ollama_steward/log_status.py), for the card's one line."""
    if host_obj is None:
        return None
    try:
        from halo_harness.config.paths import bridge_home
        from halo_harness.ollama_steward.log_status import status
        st = status(bridge_home(), host_obj)
        return {k: st.get(k) for k in ("state", "line", "path", "why", "debug", "tail_cli", "rung")}
    except Exception:
        return None


def _blank(name: str, url: str, kind: str, source: str, why: str, **kw) -> dict:
    row = {"name": name, "url": url, "kind": kind, "source": source, "version": None, "served_here": False,
           "served_by": "", "loaded": [], "card_lines": [], "profiles": {}, "users": [], "finding": None, "findings": 0,
           "plan": None, "models": [], "controls": {"ok": False, "via": "", "why": why}}
    row.update(kw)
    return row


def _discovered(configured_urls: set) -> list:
    from halo_harness.providers.ollama_discover import url_key
    from halo_harness.studio import setup_discover_jobs as J
    rows = list(J.found())
    try:
        from halo_harness.providers import ollama_discover as D
        rows += list(D._cache[2]) if D._cache else []  # the 60 s cache as it is: no probe from here
    except Exception:
        pass
    out, seen = [], set(configured_urls)
    for r in rows:
        key = url_key(r.url)
        if r.configured or key in seen:
            continue
        seen.add(key)
        out.append(_blank(r.name, r.url, "Ollama", "discovered", "add it to hosts first (Add to hosts writes the "
                          "ollama.hosts entry)", version=r.version, models=list(r.models), served_here=r.where != "lan",
                          served_by="this machine" if r.where != "lan" else "another machine",
                          host=host_block(r.url) if r.where == "lan" else None))
    return out


def _members(known: set) -> list:
    from halo_harness.ollama_steward.resources import STORE
    out = []
    for name in STORE.hosts():
        s = STORE.latest(name) or {}
        if not s.get("from") or name in known:
            continue
        loaded = [{"model": x.get("name"), "size": None, "size_vram": x.get("bytes"), "vram_pct": None, "expires": None,
                   "context_length": None} for x in s.get("holders") or [] if x.get("kind") == "model"]
        row = _blank(name, s.get("url") or "", "Ollama", "member", "", served_by=s["from"], loaded=loaded)
        row["controls"] = controls(s.get("url") or "", name, False)
        row["host"] = host_block(s.get("url") or "")
        out.append(row)
    return out


def managed_cards(state_dir, users: dict) -> list:
    """3.3.5.0 R5: the servers Local -> Hugging Face started (providers/local_server.py), one card each."""
    from halo_harness.providers.local_server import servers
    out = []
    for e in servers(state_dir):
        alive = bool(e.get("alive"))
        keep = ("id", "pid", "port", "model", "model_path", "flags", "sources", "ready", "keep", "log")
        out.append(_blank(e["id"], f"http://127.0.0.1:{e.get('port')}", e.get("kind") or "llama-server", "managed server",
                          "" if alive else "its process is gone (halo local servers; Stop drops the row)",
                          served_here=True, served_by="this machine", models=[e.get("model")], users=users.get(e["id"], []),
                          managed={**{k: e.get(k) for k in keep}, "alive": alive, "stop_cli": f"halo local stop {e['id']}",
                                   "log_cli": f"halo local log {e['id']}"}))
        out[-1]["controls"] = {"ok": alive, "via": "this machine", "why": out[-1]["controls"]["why"]}
    return out


def hosts(state_dir, *, now: Optional[float] = None) -> dict:
    from halo_harness.providers.ollama import resolve_ollama_hosts
    from halo_harness.providers.ollama_discover import url_key
    from halo_harness.studio.ollama_hosts_view import hosts_view
    now = time.time() if now is None else now
    view = hosts_view(state_dir, now=now)
    objs = {h.name: h for h in resolve_ollama_hosts()}
    users = users_by_host(state_dir)
    out = [_configured(h, objs.get(h["name"]), users) for h in view["hosts"] if h["name"] in objs]
    for s in [x for x in view["local_servers"] if x.get("source") in (None, "manual")]:  # Halo's: managed_cards
        out.append(_blank(s["name"], s["url"], "local server (OpenAI dialect)", "local server",
                          "Halo did not start this server: it is stopped where it was started (Local -> Hugging Face "
                          "starts and stops Halo's own)", users=users.get(s["name"], []), models=[m["model"] for m in s["models"]],
                          finding=_finding(s.get("findings") or []), findings=len(s.get("findings") or [])))
    out += managed_cards(state_dir, users)
    out += _discovered({url_key(h.url) for h in objs.values()})
    out += _members({r["name"] for r in out})
    return {"hosts": out, "at": now, "mode": view.get("mode")}
