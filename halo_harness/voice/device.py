"""halo_harness.voice.device -- where a speech server runs (Halo 3.3.9.0 R1; docs/VOICE.md "The device"):

    choose(row, asked=None) -> {device, gpu_free_mib, cuda_free_mib (the free MiB when the engines see CUDA), line}
        asked: --device auto | cpu | cuda, else voice.device, else auto. auto is CUDA when the engines see a CUDA device
        (engines.devices()) and this machine's card (the hardware card of the Ollama host served here) has the
        model's GPU footprint free, else the CPU -- said in one line either way:
        "faster-whisper:small.en on the CPU: 0.9 GB RAM, the GPU keeps its 22,000 MiB for the chat model"
    gpu_free_mib() -> the card's free MiB (its budget minus the models loaded on it), or None with no card; 3.6.0.51:
        what is loaded is read at that moment (Ollama's /api/ps now), and a speech server already running on the card
        (the registry's voice rows on cuda) is counted too, at its catalog GPU footprint; and the SMALLER of that and
        what the card itself reports free now (card_free: nvidia-smi / rocm-smi through providers/ollama_hw), whenever
        the card can be read, so other programs on the card count. Ollama not answering and the card not readable:
        None, and auto says so (gpu_read's why, UNKNOWN)

Reads only: the card through local_sched/facts and the card's own free memory through providers/ollama_hw (fixture
readers and its runner seam in tests), never a request to a model.
"""

from __future__ import annotations

from typing import Optional

MIB = 2 ** 20


def _asked(asked: Optional[str]) -> str:
    if asked in ("auto", "cpu", "cuda"):
        return asked
    try:
        from halo_harness.theme import get_config_value
        v = str(get_config_value("voice.device", default=None) or "auto").lower()
    except Exception:
        v = "auto"
    return v if v in ("auto", "cpu", "cuda") else "auto"


SEAMS: dict = {}  # tests: "runner": fn(argv, timeout) -> nvidia-smi's stdout (providers/ollama_hw's own runner seam)
UNKNOWN = "Ollama did not answer and the card's own free memory could not be read"


def card_free() -> Optional[int]:
    """What the card itself reports free now, in bytes (nvidia-smi or rocm-smi through providers/ollama_hw, read again
    when older than 2 s), or None where it cannot be read (no tool; an Apple estimate is not a reading)."""
    try:
        from halo_harness.providers.ollama_hw import get_local_gpu_memory
        run = SEAMS.get("runner")
        g = get_local_gpu_memory(ttl_s=2.0, force=run is not None, runner=run)
        if g is None or g.estimated or g.vendor not in ("nvidia", "amd") or g.free_bytes is None:
            return None
        return int(g.free_bytes)
    except Exception:
        return None


def _loaded_now(F, host) -> "tuple[list, bool]":
    """What Ollama has loaded at this moment, and whether it answered (facts.loaded's order, its test seam too: a seam
    that gives None stands for no answer); no answer: the card's own cached list."""
    if "loaded" in F.SEAMS:
        got = F.SEAMS["loaded"](host)
        if got is not None:
            return [r for r in got if isinstance(r, dict)], True
    else:
        try:
            from halo_harness.providers.ollama_control import loaded as ps
            got = ps(host)
        except Exception:
            got = {"ok": False}
        if got.get("ok"):
            return [r for r in got.get("models") or [] if isinstance(r, dict)], True
    return [m for m in F.card(host).get("loaded") or [] if isinstance(m, dict)], False


def gpu_read() -> "tuple[Optional[int], Optional[str]]":
    """(the card's free MiB | None, why it is not known | None). Free is the SMALLER of the budget minus what Ollama
    has loaded now minus the speech servers on the card, and what the card itself reports free now (whichever of the
    two can be read); Ollama not answering and no reading of the card: None, with UNKNOWN."""
    try:
        from halo_harness.peers.ollama_share import served_here
        from halo_harness.local_sched import facts as F
        from halo_harness.providers.ollama import resolve_ollama_hosts
        host = next((h for h in resolve_ollama_hosts() if served_here(h.url)), None)
        card = F.card(host) if host is not None else {}
        own = card_free()
        if not card or not card.get("gpus"):
            return (own // MIB, None) if own is not None else (None, None)
        rows, answered = _loaded_now(F, host)
        if not answered and own is None:
            return None, UNKNOWN
        used = sum(int(r.get("size_vram") or 0) for r in rows)
        free = max(0, int(F.budget(card, host.name).get("budget") or 0) - used - speech_on_card())
        return min(free, own if own is not None else free) // MIB, None
    except Exception:
        return None, None


def gpu_free_mib() -> Optional[int]:
    return gpu_read()[0]


def speech_on_card(state_dir=None) -> int:
    """The bytes the speech servers running on the card hold (the registry's voice rows on cuda, alive), by the
    catalog's GPU footprint: Ollama's /api/ps does not see them."""
    try:
        from halo_harness.bg_run import pid_alive
        from halo_harness.providers.local_runtime import load_registry
        from halo_harness.voice import is_voice_runtime
        from halo_harness.voice.catalog import get
        from halo_harness.voice.ensure import _state
        out = 0
        for e in load_registry(_state(state_dir)):
            row = get(str(e.get("model") or "")) if is_voice_runtime(e.get("runtime")) and e.get("device") == "cuda" else None
            if row is not None and pid_alive(e.get("pid")):
                out += int(row.gpu_gb * 1e9)
        return out
    except Exception:
        return 0


def choose(row, asked: Optional[str] = None, *, free_mib: Optional[int] = -1, seen: Optional[list] = None) -> dict:
    """`free_mib` / `seen` stand in for the card and the engines' devices (tests); -1 / None read them."""
    from halo_harness.voice.engines import devices
    seen = devices() if seen is None else seen
    free, unknown = gpu_read() if free_mib == -1 else (free_mib, None)
    out = _choose(row, _asked(asked), free, seen, unknown)
    out["cuda_free_mib"] = out["gpu_free_mib"] if "cuda" in seen else None  # the load line's: voice-cpu reads it
    return out


def _choose(row, want: str, free: Optional[int], seen: list, unknown: Optional[str] = None) -> dict:
    need = int(round(row.gpu_gb * 1e9 / MIB))
    keeps = f", the GPU keeps its {free:,} MiB for the chat model" if isinstance(free, int) else ""
    cpu = f"{row.name} on the CPU: {row.cpu_gb:g} GB RAM{keeps}"
    gpu = f"{row.name} on the GPU: {row.gpu_gb:g} GB" + (f" of its {free:,} MiB free" if isinstance(free, int) else "")
    if want == "cpu":
        return {"device": "cpu", "gpu_free_mib": free, "line": cpu + " (--device cpu)"}
    if want == "cuda":
        tail = "" if "cuda" in seen else "; the engines see no CUDA device here, so its load may fail"
        return {"device": "cuda", "gpu_free_mib": free, "line": gpu + " (--device cuda)" + tail}
    if "cuda" not in seen:
        why = "the engines see no CUDA device"
    elif free is None:
        why = unknown or "no GPU card read for this machine"
    elif free < need:
        why = f"the GPU has {free:,} MiB free, it needs {need:,} there"
    else:
        return {"device": "cuda", "gpu_free_mib": free, "line": gpu + " (auto)"}
    return {"device": "cpu", "gpu_free_mib": free, "line": f"{cpu} (auto: {why})"}
