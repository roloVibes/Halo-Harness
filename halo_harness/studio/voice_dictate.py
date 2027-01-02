"""halo_harness.studio.voice_dictate -- dictation: speech to text INTO the prompt box (Halo 3.6.0.51; docs/
STUDIO-local-voice.md "Dictation", docs/VOICE.md). Reached through studio/voice_act_api.ROUTES (owner_only: the token,
the owner proof, the loopback peer and Studio's own Origin, as Talk).

    POST local/voice/dictate {pcm_b64, rate}   one recording from this browser (16-bit mono PCM; the page sends 16 kHz)
        -> 200 {text, ms, model, device, where, release_s}; the stt server alone is started when none runs
        (voice/ensure.ensure_stt: its cost line, never tts), the recording goes to voice/client.transcribe, and the
        text comes back to the page. Nothing is sent to a session, the audio is never written to disk and the text is
        never logged. A refusal is {error, cause}: cause is bad | limit | empty | missing | server
    held(state_dir) -> the stt server dictation started, while it runs: {model, device, gb, idle_s, release_at, line}
    sweep(now=None) -> the stop line once its idle time has passed, else None    block(state_dir, servers) -> the
        Voice page's Dictation block (where the speech runs, what is missing, `held`)

The release: a server that dictation started is stopped `voice.dictation_idle_s` seconds (default 60; 0: right after
each dictation) after its last dictation, so its memory, on the graphics card or not, is free again. A server dictation
found running (the Voice page's Start, `halo local serve --stt`, --keep, another Halo) is never stopped here; one the
Voice page stopped and started again, or that a voice turn (Talk, the terminal loop) used since, is no longer
dictation's: from the moment Talk's turn or the loop's /voice on finds it running (voice/ensure.py marks it taken in
<state>/voice/taken.json, which a loop in another process writes too), not only once a turn was recorded. A dictation-started server also ends with Studio, as every server Studio starts does.
"""

from __future__ import annotations

import base64
import threading
import time
from typing import Optional

IDLE_S = 60
SEAMS: dict = {}  # "clock": fn() -> wall seconds (tests move it)
_OWN: dict = {}  # {pid, model, device, last, idle_s, state}
_LOCK = threading.Lock()
_START = threading.Lock()
_BUSY = [0]  # dictations being transcribed now: never released under one
_TIMER: list = [None]


def _now() -> float:
    return (SEAMS.get("clock") or time.time)()


def idle_s() -> int:
    from halo_harness.theme import get_config_value
    v = get_config_value("voice.dictation_idle_s", default=None)
    try:
        return max(0, int(v)) if v is not None and not isinstance(v, bool) else IDLE_S
    except (TypeError, ValueError):
        return IDLE_S


def _entry(state_dir) -> Optional[dict]:
    from halo_harness.providers.local_server import _entry as entry
    return entry(state_dir, "stt")


def _mine(state_dir) -> bool:
    """Dictation's server still runs as it started it (the same pid), and no voice turn used it since."""
    if not _OWN:
        return False
    e = _entry(state_dir)
    if e is None or e.get("pid") != _OWN.get("pid"):
        return False
    from halo_harness.voice.ensure import taken
    if taken(state_dir, "stt") == _OWN.get("pid"):
        return False  # a Talk turn or a terminal loop took it when it started (voice/ensure.py): theirs from then on
    try:
        from halo_harness.voice.latency import rows
        last = rows(state_dir, 1)
        if last and float(last[-1].get("at") or 0) > float(_OWN.get("last") or 0):
            return False  # Talk or the loop heard with it after the last dictation: theirs now
    except (OSError, ValueError, TypeError):
        pass
    return True


def _arm(after: float) -> None:
    t = _TIMER[0]
    if t is not None:
        t.cancel()
    _TIMER[0] = threading.Timer(max(0.0, after) + 0.05, sweep)
    _TIMER[0].daemon = True
    _TIMER[0].start()


def reset() -> None:
    """Forget the server dictation started and its timer (tests; nothing is stopped)."""
    with _LOCK:
        t = _TIMER[0]
        if t is not None:
            t.cancel()
        _TIMER[0] = None
        _OWN.clear()


def sweep(now: Optional[float] = None) -> Optional[str]:
    """Stop the stt server dictation started once its idle time has passed; the line said, or None."""
    with _LOCK:
        if not _OWN:
            return None
        state = _OWN["state"]
        if not _mine(state):
            _OWN.clear()
            return None
        left = float(_OWN["last"]) + int(_OWN["idle_s"]) - (_now() if now is None else now)
        if left > 0 or _BUSY[0]:
            if now is None:
                _arm(max(left, 1.0))
            return None
        from halo_harness.providers.local_server import stop
        _OWN.clear()
        got = stop("stt", state_dir=state)
        return str(got.get("say") or "")


def held(state_dir) -> Optional[dict]:
    """The stt server dictation started and will release, while it runs (the Voice page's one line)."""
    with _LOCK:
        if not _mine(state_dir):
            return None
        own = dict(_OWN)
    from halo_harness.voice.catalog import get
    row = get(str(own["model"]))
    gb = (row.gpu_gb if own["device"] == "cuda" else row.cpu_gb) if row is not None else None
    where = "the graphics card" if own["device"] == "cuda" else "the processor"
    at = float(own["last"]) + int(own["idle_s"])
    size = f", {gb:g} GB" if gb is not None else ""
    return {"model": own["model"], "device": own["device"], "gb": gb, "idle_s": own["idle_s"], "release_at": at,
            "line": f"dictation started {own['model']} on {where}{size}: it is released {own['idle_s']} s after the last "
                    "dictation", "cli": "halo local stop stt"}


def _cause(lines: list) -> str:
    from halo_harness.voice import install_line
    text = " ".join(lines)
    return "missing" if (install_line() in text or "halo voice download" in text or "not present" in text) else "server"


def post_dictate(req):
    from halo_harness.voice import turn as T
    from halo_harness.voice.client import VoiceError, transcribe
    from halo_harness.voice.ensure import ensure_stt, picks
    from halo_harness.voice.remote import parse, setting
    b = req.body if isinstance(req.body, dict) else {}
    try:
        raw = base64.b64decode(str(b.get("pcm_b64") or ""), validate=True)
    except ValueError:
        return 400, {"error": "pcm_b64 is not base64: dictation sends the recording as 16-bit mono PCM", "cause": "bad"}
    r = str(b.get("rate") or "")
    rate = int(r) if r.isascii() and r.isdigit() else 16000
    try:
        pcm, _secs = T.pcm_of(raw, f"audio/pcm;rate={rate}")
    except T.TurnError as e:
        cause = "limit" if e.status == 413 else ("empty" if "shorter than" in e.line else "bad")
        line = f"the recording limit is {T.MAX_S:g} s: this one was longer" if cause == "limit" else (
            "nothing was heard: the recording was too short" if cause == "empty" else e.line)
        return e.status, {"error": line, "cause": cause}
    state = req.state_dir
    t0 = time.monotonic()
    with _START:  # one start at a time; the Voice page's reads (held) never wait on it
        url, started, lines = ensure_stt(state, say=lambda _t: None)
        if url is None:
            return 409, {"error": lines[-1] if lines else "the speech-to-text server did not start", "lines": lines,
                         "cause": _cause(lines)}
        with _LOCK:
            if started:
                e = _entry(state) or {}
                _OWN.clear()
                _OWN.update(pid=e.get("pid"), model=e.get("model"), device=e.get("device"), state=state)
            if _OWN:
                _OWN.update(last=_now(), idle_s=idle_s())
            _BUSY[0] += 1
    try:
        text = transcribe(url, pcm, T.RATE)
    except VoiceError as e:
        return 502, {"error": str(e), "cause": "server"}
    finally:
        with _LOCK:
            _BUSY[0] -= 1
            if _OWN:
                _OWN.update(last=_now(), idle_s=idle_s())
                _arm(float(_OWN["idle_s"]))
        release = int(_OWN["idle_s"]) if _OWN else None
        e = _entry(state) or {}
        if release == 0:
            sweep()
    model, device = picks(state)["stt"][0], None
    far = parse(setting("stt"))
    if far:
        where = f"on {far} over the LAN (voice.stt_server)"
    else:
        model, device = str(e.get("model") or model), e.get("device")
        where = "on this machine" + (f" ({'the graphics card' if device == 'cuda' else 'the processor'})" if device else "")
    out = {"text": text, "ms": int((time.monotonic() - t0) * 1000), "model": model, "device": device, "where": where,
           "release_s": release}
    if not text:
        return 422, {"error": "nothing was heard: the speech model gave no text", "cause": "empty", **out}
    return 200, out


AUTO = ("auto puts the speech model on the graphics card only when it fits beside what is loaded there at that moment "
        "(a session's local model counts, and other programs on the card wherever the card's own reading is there); "
        "otherwise, or when neither Ollama nor the card can be read, it runs on the processor")


def block(state_dir, srv: list) -> dict:
    """The Voice page's Dictation block: where the speech runs, what is missing (the extra, the model), the held line."""
    from halo_harness.voice import catalog, install_says
    from halo_harness.voice.engines import missing
    from halo_harness.voice.install import present
    from halo_harness.voice.launch import server_cmd
    stt = next((s for s in srv if s.get("kind") == "stt"), {})
    row, gone = catalog.get(str(stt.get("model") or "")), []
    if stt.get("remote"):
        where = f"the speech runs {stt['remote'].split(' (', 1)[0].replace('stt on ', 'on ', 1)}: the recording goes there"
    elif stt.get("running"):
        dev = "the graphics card" if stt.get("device") == "cuda" else "the processor"
        where = f"the speech runs on this machine, on {dev} ({stt.get('model')}): nothing leaves it"
    else:
        where = "the speech runs on this machine: nothing leaves it; the first dictation starts " + str(
            stt.get("cost") or "").replace("starting stt: ", "", 1)
        if row is not None and not server_cmd()[1] and missing(row.engine):
            gone.append({"what": "extra", "line": install_says("the voice extra's speech engines")})
        if row is not None and present(row) is None:
            gone.append({"what": "model", "model": row.name, "line": f"{row.name} is not on this machine: Download "
                         f"below says its size and its folder first ({row.download_gb:g} GB)"})
    return {"model": stt.get("model"), "where": where, "auto": AUTO, "missing": gone, "held": held(state_dir),
            "idle_s": idle_s(), "max_s": 30, "rate": 16000}
