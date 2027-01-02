"""halo_harness.voice.ensure -- the speech servers the voice loop needs (Halo 3.3.9.0 R2; docs/VOICE.md "The servers"):

    picks(state_dir=None) -> {"stt": (model, device), "tts": (model, device), "bundle": id | None, "budget_ms": int|None,
        "reserved": the claim's model as a ref (ol:<model>@<host>) | None}
        a voice bundle that is on (a claim in <state>/ollama/claims.json whose bundle needs stt / tts: voice-local,
        meta-glasses) picks with the verdict's rule (local_sched/bundle_voice.pick: a present model of its any_of, on
        the device the need allows); else voice.stt_model / voice.tts_model on voice.device
    running(kind, state_dir=None) -> the base url of a live `stt` / `tts` server, or None
    cost_line(kind, model, device) -> "starting stt: faster-whisper:small.en on the CPU: 0.9 GB RAM ... -- ~5 s to load"
    ensure(state_dir=None, say=print) -> (urls {stt, tts, link?} | None, started [kind], lines)
        a kind with no live server is started through R1's launch.serve (`halo local serve --stt | --tts`), the cost
        line said first; a failure stops what this call started and says the one line (not present: the download
        command; the extra: the install line). 3.3.9.0 R3: `voice.stt_server: stt@pc` takes that host's server
        (voice/remote.py): its url, "stt on pc over the LAN (+N ms)", and `link` {kind: {host, ms}} for the card.
        3.6.0.51: a server it finds running (a registry row with a pid) is marked taken: its pid in
        <state>/voice/taken.json, read by Studio's dictation (taken(state_dir, kind)), which then never stops it
    ensure_stt(state_dir=None, say=print) -> (url | None, started, lines)   3.6.0.51: the stt server alone, the same
        way (Studio's dictation: the prompt box's microphone; tts is never started for it)
    stop(started, state_dir=None) -> [line]  `/voice off` stops the servers the loop started, never one it found

A bundle never starts a process (a claim is a claim): the loop starts what it needs and stops what it started.
"""

from __future__ import annotations

from typing import Callable, Optional

LOAD_S_PER_GB = {"cpu": 4.0, "cuda": 2.0}
TAKEN = "taken.json"  # 3.6.0.51: {kind: pid} of a server a voice turn or the loop found running and took
_DEVICE = {"cpu": "cpu", "gpu": "cuda", "cpu-or-gpu": "auto"}


def _state(state_dir):
    if state_dir is not None:
        return state_dir
    from halo_harness.config.paths import bridge_home
    return bridge_home()


def _setting(key: str, default):
    from halo_harness.theme import get_config_value
    v = get_config_value(key, default=None)
    return v if isinstance(v, str) and v.strip() else default


def on_bundle(state_dir=None) -> Optional[dict]:
    """The voice bundle that is on here (the newest claim of a bundle with speech needs), as packs.bundles.find."""
    try:
        from halo_harness.local_sched.claims_file import local_file, read
        from halo_harness.packs.bundles import find
        for row in reversed(read(local_file(_state(state_dir)))):
            e = find(str(row.get("bundle") or ""), state_dir=state_dir)
            needs = ((e or {}).get("block") or {}).get("needs") or {}
            if "stt" in needs or "tts" in needs:
                return {**e, "claim": row}
    except Exception:
        return None
    return None


def picks(state_dir=None) -> dict:
    out = {"stt": (_setting("voice.stt_model", "faster-whisper:small.en"), None),
           "tts": (_setting("voice.tts_model", "kokoro-82m"), None), "bundle": None, "budget_ms": None, "reserved": None}
    e = on_bundle(state_dir)
    if e is None:
        return out
    from halo_harness.local_sched.bundle_voice import pick
    block = e["block"]
    out["bundle"], out["budget_ms"] = e["id"], block.get("latency_budget_ms")
    c = e.get("claim") or {}
    if c.get("model"):
        out["reserved"] = f"ol:{c['model']}@{c['host']}" if c.get("host") else f"ol:{c['model']}"
    for kind in ("stt", "tts"):
        need = (block.get("needs") or {}).get(kind)
        if need and need.get("any_of"):
            p = pick(kind, need)
            if p.get("model"):
                out[kind] = (p["model"], _DEVICE.get(need.get("device") or "cpu", "cpu"))
    return out


def running(kind: str, state_dir=None) -> Optional[str]:
    from halo_harness.bg_run import pid_alive
    from halo_harness.providers.local_server import _entry
    from halo_harness.voice.launch import entry
    row = _entry(_state(state_dir), kind)
    if row is not None and pid_alive(row.get("pid")) and row.get("base_url"):
        return str(row["base_url"])
    e = entry(kind)
    if e and e.get("voice") is True and e.get("url") and not e.get("pid"):
        return str(e["url"])  # a speech server started elsewhere and written here by hand
    return None


def cost_line(kind: str, model: str, device: Optional[str]) -> str:
    from halo_harness.voice.catalog import get
    from halo_harness.voice.device import choose
    row = get(model)
    if row is None:
        return f"starting {kind}: {model} (not in the speech catalog: halo voice models)"
    d = choose(row, device)
    gb = row.cpu_gb if d["device"] == "cpu" else row.gpu_gb
    secs = max(1, int(round(1 + gb * LOAD_S_PER_GB[d["device"]])))
    return f"starting {kind}: {d['line']} -- ~{secs} s to load (halo local serve --{kind} {model} --device {d['device']})"


def _one(kind: str, pk: dict, state, say: Callable) -> "tuple[Optional[str], bool, list, Optional[dict]]":
    """One kind: (its url | None, started here, lines, the LAN link | None) -- a host's server, a running one, or one
    started through R1's launch.serve with its cost line said first."""
    from halo_harness.voice import remote
    from halo_harness.voice.launch import serve
    if remote.parse(remote.setting(kind)) is not None:  # 3.3.9.0 R3: voice.<kind>_server names a host on the LAN
        r = remote.resolve(kind)
        if r.get("error"):
            return None, False, [r["error"]], None
        return r["url"], False, [r["line"]], {"host": r["host"], "ms": r["link_ms"]}
    url = running(kind, state)
    if url:
        return url, False, [], None
    model, device = pk[kind]
    first = cost_line(kind, model, device)
    say(first)
    code, said, reg = serve(kind, model, device=device, state_dir=state)
    if code != 0 or reg is None:
        return None, False, [first] + ([ln for ln in said if not ln.startswith("  ")][-2:] or said), None
    return str(reg["base_url"]), True, [first, f"{kind}: {model} on {reg['base_url']} ({reg['device']})"], None


def _taken_path(state):
    from pathlib import Path
    return Path(state) / "voice" / TAKEN


def _took(state, kind: str) -> None:
    """A voice turn or the loop took a `kind` server it found running: its pid goes into <state>/voice/taken.json, so
    Studio's dictation (in this process or another) knows from this moment that the server is no longer its own."""
    import json
    import os
    from halo_harness.providers.local_server import _entry
    row = _entry(state, kind)
    pid = row.get("pid") if row else None
    if not pid or taken(state, kind) == pid:
        return
    p = _taken_path(state)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            have = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            have = {}
        have = have if isinstance(have, dict) else {}
        have[kind] = pid
        tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(have), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def taken(state_dir, kind: str):
    """The pid of the last `kind` server a voice turn or the loop took while it ran (None: none)."""
    import json
    try:
        got = json.loads(_taken_path(_state(state_dir)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got.get(kind) if isinstance(got, dict) else None


def ensure(state_dir=None, say: Callable = print) -> "tuple[Optional[dict], list, list]":
    state = _state(state_dir)
    got, started, lines = {}, [], []
    pk = picks(state_dir)
    if pk["bundle"]:
        lines.append(f"the {pk['bundle']} bundle is on: its speech picks")
    links: dict = {}
    for kind in ("stt", "tts"):
        url, new, said, link = _one(kind, pk, state, say)
        if url is None:
            return None, [], lines + said + stop(started, state)
        lines += said
        got[kind] = url
        if not new and not link:
            _took(state, kind)  # 3.6.0.51: found running, so this turn or loop uses it from now (dictation lets go)
        if new:
            started.append(kind)
        if link:
            links[kind] = link
    if links:
        got["link"] = links
    return got, started, lines


def ensure_stt(state_dir=None, say: Callable = print) -> "tuple[Optional[str], bool, list]":
    """3.6.0.51: speech-to-text alone (Studio's dictation): (its url | None, started here, lines); tts never starts."""
    url, new, said, _link = _one("stt", picks(state_dir), _state(state_dir), say)
    return url, new, said


def stop(started: list, state_dir=None) -> list:
    from halo_harness.providers.local_server import stop as stop_server
    out = []
    for kind in started:
        r = stop_server(kind, state_dir=_state(state_dir))
        out.append(r.get("say") or f"stopped {kind}")
    return out
