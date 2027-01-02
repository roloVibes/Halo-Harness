"""tests.test_voice_dictate -- Halo 3.6.0.51 dictation: speech to text into the Prompt box (studio/voice_dictate.py,
POST local/voice/dictate; docs/STUDIO-local-voice.md "Dictation"), without Chrome, on tests/helpers/hf_local_env.HfHome
(the fake speech server as `huggingface.voice_server_cmd`, speech models "on disk" as a few bytes) and the in-process
speech routes of tests/helpers/voice_rig.speech_servers. No real speech model, no microphone, no audio device, nothing
beyond 127.0.0.1:

1. the route with a running stt server: the text back with its model and where it ran; the session is sent nothing
   (its log holds no user turn), tts is never asked, no file under the home is new or changed, the text is in no log
   line and on no output; the refusals are one line with their cause (not base64, past 30 s, too short, nothing heard);
2. the guards: the token alone (no owner proof) is 403, no token 401, a foreign Origin 403, over a real Studio;
3. with no stt server running: dictation starts the stt server alone (tts stays stopped), holds it, says so on the
   Voice page (the model, where, its size, when it is released), and the idle release stops it after
   voice.dictation_idle_s (a moved clock); 0 stops it after the dictation; a server the Voice page started is never
   stopped by dictation; a missing model is cause `missing` with its download line, said on the Voice page too;
4. the settings rows: voice.dictation (off), voice.dictation_mic (unset), voice.dictation_idle_s (60),
   voice.dictation_key (ctrl+space), set as `halo config set` sets them;
5. the microphone's name never leaves the machine in a bug report (voice.dictation_mic, voice.input_device);
6. the card's free memory (voice/device.gpu_free_mib) reads what is loaded at that moment, and counts a speech server
   running on the card; the card's own reading (a stand-in nvidia-smi through providers/ollama_hw's runner seam) counts
   too, the smaller one wins; Ollama silent and no reading of the card: not known, and auto picks the processor with
   one line saying why;
7. a Talk turn (in process) or a terminal loop (another process) that finds the stt server dictation started running
   takes it at once (voice/ensure.py's mark): the idle release never stops it under them.
Run: python -m tests.test_voice_dictate
"""
from __future__ import annotations

import base64
import http.client
import io
import json
import logging
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.hf_local_env import HfHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.voice_files import put  # noqa: E402

test, TESTS = new_registry()
SAID = "put this in the box please"
SMALL = "faster-whisper:small.en"


def _pcm(seconds: float, rate: int = 16000) -> str:
    return base64.b64encode(b"\x10\x00" * int(seconds * rate)).decode("ascii")


class _Session:
    def __enter__(self):
        from halo_harness.controller import Controller
        from halo_harness.remote.control_socket import ControlServer
        from halo_harness.remote.handle import ControllerHandle
        from halo_harness.remote.registry import make_entry, register
        from tests.helpers.fake_remote_session import FakeRegistry, FakeSession
        self.session = FakeSession()
        self.controller = Controller(session=self.session, cwd=Path.cwd(), registry=FakeRegistry())
        self.controller.start()
        self.handle = ControllerHandle(self.controller)
        self.handle.attach()
        self.server = ControlServer(self.handle).start()
        register(make_entry(session_id=self.handle.session_id, cwd=Path.cwd(), endpoint=self.server.endpoint,
                            token=self.server.token))
        return self

    def users(self) -> list:
        return [n for n in self.session.log.nodes() if n.get("type") == "user"]

    def __exit__(self, *exc):
        for fn in (self.server.close, self.handle.detach, self.controller.quit):
            try:
                fn()
            except Exception:
                pass


def _files(root: Path) -> dict:
    out = {}
    for p in root.rglob("*"):
        if p.is_file():
            try:
                out[str(p)] = p.read_bytes()
            except OSError:
                pass
    return out


def _running(h, kind: str) -> bool:
    from halo_harness.voice.ensure import running
    return running(kind, h.state) is not None


@test
def test_the_route_with_a_running_stt_server(ctx: Ctx):
    from halo_harness import theme
    from halo_harness.studio import voice_dictate as D
    from tests.helpers.voice_rig import speech_servers
    D.reset()
    with HfHome() as h, _Session() as s:
        stt, _tts, info = speech_servers([SAID, ""])
        theme.set_config_value("huggingface.local_servers", [{"name": "stt", "url": stt, "voice": True}])
        before = _files(h.root)
        logs = io.StringIO()
        handler = logging.StreamHandler(logs)
        root = logging.getLogger()
        root.addHandler(handler)
        old = root.level
        root.setLevel(logging.DEBUG)
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
        finally:
            root.removeHandler(handler)
            root.setLevel(old)
        ctx.check(f"the text back, with its model and where it ran, got {code} {got}", code == 200 and got.get("text") == SAID
                  and got.get("model") == SMALL and got.get("where", "").startswith("on this machine") and isinstance(got.get("ms"), int))
        ctx.check(f"the session was sent nothing, got {s.users()}", s.users() == [])
        ctx.check(f"stt heard once, tts never asked, got {info['stt']['n']} {info['tts']['n']}", info["stt"]["n"] == 1 and info["tts"]["n"] == 0)
        ctx.check("tts was not started", not _running(h, "tts"))
        after = _files(h.root)
        new = sorted(set(after) - set(before))
        moved = sorted(k for k in before if k in after and before[k] != after[k])
        ctx.check(f"no file under the home is new or changed, got new {new[:5]} changed {moved[:5]}", not new and not moved)
        ctx.check("the text is in no file", not any(SAID.encode() in b for b in after.values()))
        ctx.check("the text is in no log line and on no output", SAID not in logs.getvalue() and SAID not in out.getvalue()
                  and SAID not in err.getvalue())
        ctx.check("the server that was found running is not dictation's", D.held(h.state) is None)
        code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
        ctx.check(f"nothing heard: 422, cause empty, got {code} {got}", code == 422 and got.get("cause") == "empty"
                  and got["error"].startswith("nothing was heard"))
        code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": "not base64!", "rate": 16000})
        ctx.check(f"not base64: 400, cause bad, got {code} {got}", code == 400 and got.get("cause") == "bad")
        code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(31), "rate": 16000})
        ctx.check(f"past 30 s: 413, cause limit, the limit said, got {code} {got}", code == 413 and got.get("cause") == "limit"
                  and "30 s" in got["error"])
        code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.05), "rate": 16000})
        ctx.check(f"too short: cause empty, got {code} {got}", code == 400 and got.get("cause") == "empty")
        ctx.check(f"still no turn in the session, got {s.users()}", s.users() == [])
        for srv in info["servers"]:
            srv.shutdown()


@test
def test_the_guards_over_a_real_studio(ctx: Ctx):
    from halo_harness.studio.owner_proof import HEADER, NEEDS_OWNER, header_for
    from tests.helpers.packs_studio import PackStudio
    body = {"pcm_b64": _pcm(0.5), "rate": 16000}
    with PackStudio() as s:
        status, got, _h = s.call("POST", "local/voice/dictate", body, owner=False)
        ctx.check(f"the token alone: 403 NEEDS_OWNER, got {status} {got}", status == 403 and got.get("error") == NEEDS_OWNER)
        status, _raw, _h = s.raw("/api/local/voice/dictate", method="POST", body=body, auth=False)
        ctx.check(f"no token: 401, got {status}", status == 401)
        c = http.client.HTTPConnection("127.0.0.1", s.srv.server_address[1], timeout=20)
        try:
            c.request("POST", "/api/local/voice/dictate", body=json.dumps(body), headers={
                "Authorization": "Bearer " + s.token, HEADER: header_for(s.srv), "Content-Type": "application/json",
                "Origin": "http://host.example"})
            r = c.getresponse()
            r.read()
            ctx.check(f"a foreign Origin: 403, got {r.status}", r.status == 403)
        finally:
            c.close()


@test
def test_dictation_starts_stt_alone_and_releases_it(ctx: Ctx):
    from halo_harness import theme
    from halo_harness.studio import voice_dictate as D
    from halo_harness.voice.engine_fake import TRANSCRIPT
    D.reset()
    with HfHome() as h:
        put(h.models, SMALL)
        put(h.models, "kokoro-82m")
        theme.set_config_value("voice.device", "cpu")  # the same on a machine whose engines see a card
        clock = [1_000_000.0]
        D.SEAMS["clock"] = lambda: clock[0]
        try:
            code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
            ctx.check(f"started stt and heard it, got {code} {got}", code == 200 and got.get("text") == TRANSCRIPT
                      and got.get("release_s") == 60 and "the processor" in got.get("where", ""))
            ctx.check("stt runs, tts was not started", _running(h, "stt") and not _running(h, "tts"))
            logs = [p.read_text(encoding="utf-8", errors="replace") for p in h.root.rglob("*.log")]
            ctx.check(f"the speech server's log says the seconds, never the text ({len(logs)} logs)", bool(logs)
                      and not any(TRANSCRIPT in t for t in logs))
            _c, view = h.api("GET", "local/voice")
            held = (view.get("dictation") or {}).get("held") or {}
            ctx.check(f"the Voice page says the model, where, its size and the release, got {held}",
                      held.get("model") == SMALL and held.get("device") == "cpu" and held.get("release_at") == clock[0] + 60
                      and held.get("line", "").startswith(f"dictation started {SMALL} on the processor, 0.9 GB: it is released 60 s"))
            ctx.check("59 s later it still runs", D.sweep(now=clock[0] + 59) is None and _running(h, "stt"))
            said = D.sweep(now=clock[0] + 61)
            ctx.check(f"past 60 s it is stopped, got {said!r}", str(said).startswith("stopped voice-stt stt") and not _running(h, "stt"))
            ctx.check("and no longer held", D.held(h.state) is None)
            theme.set_config_value("voice.dictation_idle_s", 0)
            code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
            ctx.check(f"0: released right after the dictation, got {code} {got.get('release_s')}", code == 200
                      and got.get("release_s") == 0 and not _running(h, "stt"))
            theme.set_config_value("voice.dictation_idle_s", 60)
            code, got = h.api("POST", "local/voice/server", {"kind": "stt", "op": "start"})
            ctx.check(f"the Voice page's Start, got {code}", code == 200 and _running(h, "stt"))
            code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
            ctx.check(f"dictation uses it, got {code}", code == 200 and got.get("text") == TRANSCRIPT)
            ctx.check("a server you started is not dictation's: never released", D.held(h.state) is None
                      and D.sweep(now=clock[0] + 10_000) is None and _running(h, "stt"))
        finally:
            D.SEAMS.pop("clock", None)
            D.reset()


_LOOP = ("import sys; sys.path.insert(0, sys.argv[2]); from halo_harness.voice.ensure import ensure; "
         "urls, started, _l = ensure(sys.argv[1], say=lambda t: None); print(bool(urls and urls.get('stt')), started)")


@test
def test_a_talk_turn_or_a_loop_takes_the_server_from_its_start(ctx: Ctx):
    """The moment Talk's turn (in Studio's process) or a terminal loop's /voice on (in another process) finds the stt
    server dictation started running, it is theirs: the idle release never stops it, though no turn was recorded."""
    import subprocess
    from halo_harness.studio import voice_dictate as D
    from halo_harness.voice.ensure import ensure, taken
    from halo_harness.voice.latency import rows
    D.reset()
    with HfHome() as h:
        put(h.models, SMALL)
        put(h.models, "kokoro-82m")
        from halo_harness import theme
        theme.set_config_value("voice.device", "cpu")
        clock = [1_000_000.0]
        D.SEAMS["clock"] = lambda: clock[0]
        try:
            code, _got = h.api("POST", "local/voice/server", {"kind": "tts", "op": "start"})
            ctx.check(f"tts started on the Voice page (so a turn starts nothing new), got {code}", code == 200 and _running(h, "tts"))
            code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
            ctx.check(f"dictation started stt and holds it, got {code} {got.get('release_s')}", code == 200
                      and D.held(h.state) is not None)
            urls, started, _lines = ensure(h.state, say=lambda _t: None)  # Talk's turn, at its start (voice_act_api._work)
            ctx.check(f"Talk's turn found both running and started nothing, got {started}", urls is not None and started == [])
            ctx.check(f"no turn recorded yet, got {rows(h.state, 5)}", rows(h.state, 5) == [])
            ctx.check("from that moment it is not dictation's", D.held(h.state) is None)
            ctx.check("past the idle time it still runs under the turn", D.sweep(now=clock[0] + 61) is None and _running(h, "stt"))
            code, _got = h.api("POST", "local/voice/server", {"kind": "stt", "op": "stop"})
            ctx.check(f"stopped for the next case, got {code}", code == 200 and not _running(h, "stt"))
            clock[0] += 1000
            code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
            ctx.check(f"dictation started a new stt server, got {code}", code == 200 and D.held(h.state) is not None)
            from halo_harness.providers.local_server import _entry
            pid = (_entry(h.state, "stt") or {}).get("pid")
            ctx.check(f"the mark names the old server, not this one, got {taken(h.state, 'stt')} for {pid}",
                      pid and taken(h.state, "stt") != pid)
            repo = str(Path(__file__).resolve().parent.parent)
            p = subprocess.run([sys.executable, "-B", "-c", _LOOP, str(h.state), repo], cwd=repo, capture_output=True,
                               text=True, timeout=120)
            ctx.check(f"a terminal loop's ensure in another process found it and started nothing, got {p.returncode} "
                      f"{p.stdout.strip()!r} {p.stderr.strip()[-300:]!r}", p.returncode == 0 and p.stdout.strip() == "True []")
            ctx.check("its mark is on disk", taken(h.state, "stt") is not None)
            ctx.check("dictation let it go at once", D.held(h.state) is None)
            ctx.check("past the idle time it still runs under the loop", D.sweep(now=clock[0] + 10_000) is None
                      and _running(h, "stt"))
        finally:
            D.SEAMS.pop("clock", None)
            D.reset()
            for kind in ("stt", "tts"):
                h.api("POST", "local/voice/server", {"kind": kind, "op": "stop"})


@test
def test_a_missing_model_is_said(ctx: Ctx):
    from halo_harness.studio import voice_dictate as D
    D.reset()
    with HfHome() as h:
        code, got = h.api("POST", "local/voice/dictate", {"pcm_b64": _pcm(0.5), "rate": 16000})
        ctx.check(f"409, cause missing, the download line, got {code} {got}", code == 409 and got.get("cause") == "missing"
                  and f"halo voice download {SMALL}" in got.get("error", ""))
        _c, view = h.api("GET", "local/voice")
        d = view.get("dictation") or {}
        gone = {m["what"]: m for m in d.get("missing") or []}
        ctx.check(f"the Voice page names the model and its size, got {gone}", set(gone) == {"model"}
                  and gone["model"]["model"] == SMALL and "0.5 GB" in gone["model"]["line"])
        ctx.check(f"where it runs and what auto does, got {d.get('where')!r} {d.get('auto')!r}",
                  str(d.get("where")).startswith("the speech runs on this machine: nothing leaves it")
                  and "fits beside what is loaded there at that moment" in str(d.get("auto")))


@test
def test_the_settings_rows(ctx: Ctx):
    import shlex
    from halo_harness.settings_catalog import cli_line, rows
    by = {r.key: r for r in rows()}
    want = {"voice.dictation": ("bool", False), "voice.dictation_mic": ("string", None),
            "voice.dictation_idle_s": ("int", 60), "voice.dictation_key": ("string", "ctrl+space")}
    for key, (kind, default) in want.items():
        r = by.get(key)
        ctx.check(f"{key}: a {kind} row, default {default!r}, group local, got {r}", r is not None and r.kind == kind
                  and r.default == default and r.group == "local" and r.effect == "now")
    ctx.check("halo config set voice.dictation true", cli_line("voice.dictation", True) == "halo config set voice.dictation true")
    with HfHome() as h:
        code, got = h.api("POST", "settings/set", {"key": "voice.dictation", "value": True})
        data = json.loads((h.state / "config.json").read_text(encoding="utf-8"))
        ctx.check(f"settings/set writes it as the terminal does, got {code} {data.get('voice')}", code == 200
                  and data.get("voice", {}).get("dictation") is True)
        code, got = h.api("POST", "settings/set", {"key": "voice.dictation_idle_s", "value": 0})
        ctx.check(f"0 is a good idle time, got {code}", code == 200)
    ctx.check("the key row's words parse", shlex.split(cli_line("voice.dictation_key", "ctrl+shift+d"))[-1] == "ctrl+shift+d")


@test
def test_the_microphone_name_stays_out_of_a_bug_report(ctx: Ctx):
    from halo_harness.bugreport import build_bugreport_text
    name = "Alexandra" + "'s " + "Headset"
    with HfHome() as h:
        cfg = json.loads((h.state / "config.json").read_text(encoding="utf-8"))
        cfg["voice"] = {"dictation": True, "dictation_mic": name + " (Bluetooth)", "input_device": name, "device": "auto"}
        (h.state / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        text = build_bugreport_text(session=None, settings=None, state_dir=h.state, cwd=h.root, include_content=False)
        ctx.check("the report has the config (sanity)", '"dictation": true' in text and '"device": "auto"' in text)
        ctx.check("neither microphone name is in it", "Alexandra" not in text and "Headset" not in text)
        ctx.check("the keys are there, their values replaced", '"dictation_mic": "<device name>"' in text
                  and '"input_device": "<device name>"' in text)


@test
def test_the_card_reads_what_is_loaded_now_and_counts_speech(ctx: Ctx):
    from halo_harness.local_sched import facts as F
    from halo_harness.providers.local_runtime import save_registry
    from halo_harness.voice import device as D
    from halo_harness.voice.catalog import get
    from halo_harness.voice.device import MIB, gpu_free_mib
    with HfHome() as h:
        try:
            F.SEAMS["loaded"] = lambda host: []
            empty = gpu_free_mib()
            F.SEAMS["loaded"] = lambda host: [{"model": "coder:7b", "size_vram": 6000 * MIB}]
            busy = gpu_free_mib()
            ctx.check(f"a model loaded since is counted at once, got {empty} then {busy}", isinstance(empty, int)
                      and isinstance(busy, int) and empty - busy == 6000)
            big = get("faster-whisper:large-v3-turbo")
            save_registry(h.state, [{"id": "stt", "kind": "voice-stt", "runtime": "voice-stt", "model": big.name,
                                     "device": "cuda", "pid": os.getpid(), "port": 9, "halo": True}])
            with_speech = gpu_free_mib()
            n = int(big.gpu_gb * 1e9) // MIB
            ctx.check(f"a speech server on the card is counted ({n} MiB), got {busy} then {with_speech}",
                      isinstance(with_speech, int) and busy - with_speech in (n, n + 1))
            save_registry(h.state, [{"id": "stt", "kind": "voice-stt", "runtime": "voice-stt", "model": big.name,
                                     "device": "cpu", "pid": os.getpid(), "port": 9, "halo": True}])
            ctx.check("one on the processor is not", gpu_free_mib() == busy)
            save_registry(h.state, [])
            # 3.6.0.51 (a full card on a real machine): the card's own reading counts too; the smaller one wins
            smi = lambda free: (lambda argv, timeout: f"24564, {24564 - free}, {free}, a 24 GB card\n"  # noqa: E731
                                if argv and argv[0] == "nvidia-smi" and "--query-gpu" in " ".join(argv) else None)
            D.SEAMS["runner"] = smi(103)
            ctx.check(f"the card itself says 103 MiB free: that wins over Ollama's list, got {gpu_free_mib()}",
                      gpu_free_mib() == 103)
            small = get("faster-whisper:small.en")
            got = D.choose(small, "auto", seen=["cpu", "cuda"])
            ctx.check(f"auto: the processor, one line saying why, got {got}", got["device"] == "cpu"
                      and "the GPU has 103 MiB free, it needs 477 there" in got["line"] and "\n" not in got["line"])
            D.SEAMS["runner"] = smi(20000)
            ctx.check(f"the card has more free than the budget leaves: the budget wins, got {gpu_free_mib()}",
                      gpu_free_mib() == busy)
            F.SEAMS["loaded"] = lambda host: None  # Ollama does not answer
            ctx.check(f"Ollama silent, the card read: the card's reading, got {gpu_free_mib()}", gpu_free_mib() == min(
                20000, empty))
            D.SEAMS.pop("runner", None)
            got = D.choose(small, "auto", seen=["cpu", "cuda"])
            ctx.check(f"Ollama silent and no card reading: not known, auto picks the processor and says why, got {got}",
                      D.gpu_free_mib() is None and got["device"] == "cpu"
                      and got["line"].endswith(f"(auto: {D.UNKNOWN})") and "\n" not in got["line"])
        finally:
            save_registry(h.state, [])
            F.SEAMS.pop("loaded", None)
            D.SEAMS.pop("runner", None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
