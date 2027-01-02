"""tests.helpers.studio_dictate -- Halo 3.6.0.51 dictation in headless Chrome: Session's Prompt box and Local -> Voice's
Dictation block, with Chrome's FAKE microphone (`--use-fake-device-for-media-stream --use-fake-ui-for-media-stream
--use-file-for-fake-audio-capture=<a tone WAV>`, through chrome_driver.EXTRA_FLAGS in this driver's process only: no
real microphone opens, the fake one also stands in for the permission prompt) and a stand-in speech-to-text server
(tests/helpers/voice_rig.speech_servers: R1's real routes in process, a fake engine that answers fixed texts), over
tests/helpers/prompt_rig.py (a scripted fake session on its real control socket, an in-process Studio). No model
loads, nothing leaves 127.0.0.1 (a connect beyond it is refused and recorded in `blocked`).

Steps: `off` (voice.dictation off: no button), `press` (the button records, a second press: the text at the caret,
the draft's other text intact, the keyboard in the box, nothing sent, 16 kHz sent), `esc` (Esc throws it away), `key`
(Ctrl+Space starts and stops it), `closed` (Ctrl+Space with the Prompt panel closed opens it first), `devices` (the
Voice page's block: System default first, the fake inputs listed, a pick saved by its label; the switch), `gone` (a
saved microphone that is not here: the default records, said in a line), `refused` (the page's getUserMedia made to
refuse as a blocked permission does: the one line says how to allow it again), `no_grant` (a saved microphone that
is not the default one, on a page with no microphone grant yet, stood in for in the page: the default opens first, the
saved one reopens by its exact id, no "not here" line), `away` (voice.dictation switched off while it records: the
button goes away as it does when the Prompt panel folds or Session is left, and the recording ends with it).
The last stdout line is the JSON of what it saw (exit 2: no Chrome)."""
from __future__ import annotations

import os
import socket
import sys
import tempfile
import time
import wave
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tests.helpers import chrome_driver  # noqa: E402
from tests.helpers.chrome_driver import Driver  # noqa: E402
from tests.helpers.studio_prompt import INPUT, P, press  # noqa: E402
from tests.helpers.studio_voice import FLAGS  # noqa: E402

BTN = "document.querySelector('[data-testid=\"prompt-dictate\"]')"
LINE = "document.querySelector('[data-testid=\"prompt-dictate-line\"]')"
TEXTS = ["put this in the box", "and this by the key", "the panel opened first", "said with the default",
         "the saved one reopened"]
SENT: list = []  # what reached POST local/voice/dictate: {rate, bytes} (the page's own fetch cannot be wrapped)


def _spy() -> "tuple":
    """Studio's dictate route (in this process) records each body's rate and size, then answers as it would."""
    from halo_harness.studio import voice_act_api as A
    key = ("POST", "local/voice/dictate")
    real = A.ROUTES[key]

    def seen(req):
        b = req.body if isinstance(req.body, dict) else {}
        SENT.append({"rate": b.get("rate"), "bytes": len(str(b.get("pcm_b64") or ""))})
        return real(req)
    A.ROUTES[key] = seen
    return A.ROUTES, key, real


def _caret(c, at: int) -> None:
    c.js(f"(() => {{ const b = {INPUT}; b.focus(); b.setSelectionRange({at}, {at}); return 1; }})()")


def _open(c, rig, prompt: bool = True) -> None:
    c.go(rig.url(f"&session={rig.sid}" + ("&prompt=1" if prompt else "")))
    if prompt:
        c.wait(f"!!{P} && {P}.dataset.session === {rig.sid!r} && 'ok'", 40)
        c.wait(f"!!{INPUT} && 'box'", 20)


def _dictated(c, start, stop) -> None:
    """Start, the fake microphone plays into the recorder, stop; until the box has the answer or a line shows."""
    start()
    c.wait(f"{BTN}?.dataset.state === 'recording' && 'rec'", 20)
    time.sleep(1.3)
    stop()
    c.wait(f"{BTN}?.dataset.state === 'idle' && 'idle'", 30)


_WIDE = "document.querySelector('[data-panel-in=\"session-prompt\"]')"


def _widths(c) -> dict:
    """The Prompt box's width in the drawer as drawn (420 px) and in a wide panel (the drawer stretched to 900 px)."""
    out = {"drawer": c.js(f"Math.round({_WIDE}?.getBoundingClientRect().width || 0)"),
           "box": c.js(f"{INPUT}.getBoundingClientRect().width")}
    c.js(f"(() => {{ const d = {_WIDE}; d.dataset.was = d.style.width; d.style.width = '900px'; return 1; }})()")
    time.sleep(0.3)
    out.update(wide_drawer=c.js(f"Math.round({_WIDE}.getBoundingClientRect().width)"),
               wide_box=c.js(f"{INPUT}.getBoundingClientRect().width"))
    c.js(f"(() => {{ const d = {_WIDE}; d.style.width = d.dataset.was || ''; return 1; }})()")
    time.sleep(0.3)
    return out


def off(c, rig, ctx) -> dict:
    _open(c, rig)
    time.sleep(1.0)  # the settings read has landed
    return {"off_button": c.js(f"!!{BTN}"), "off_widths": _widths(c)}


def pressed(c, rig, ctx) -> dict:
    from halo_harness import theme
    theme.set_config_value("voice.dictation", True)
    _open(c, rig)
    out = {"on_button": c.wait(f"!!{BTN} && 'drawn'", 20), "label": c.js(f"{BTN}.getAttribute('aria-label')"),
           "title": c.js(f"{BTN}.title"), "pressed_idle": c.js(f"{BTN}.getAttribute('aria-pressed')"),
           "widths": _widths(c)}
    c.click_on(INPUT)
    c.type_text("hello world")
    _caret(c, 5)
    seen: dict = {}

    def start():
        c.click_on(BTN)
        c.wait(f"{BTN}?.dataset.state === 'recording' && 'rec'", 20)
        time.sleep(1.2)
        seen.update(rec_text=c.js(f"{BTN}.textContent"), rec_pressed=c.js(f"{BTN}.getAttribute('aria-pressed')"),
                    rec_label=c.js(f"{BTN}.getAttribute('aria-label')"),
                    rec_box=c.js(f"{INPUT}.getBoundingClientRect().width"))
    _dictated(c, start, lambda: c.click_on(BTN))
    out.update(seen)
    out["box"] = c.wait(f"{INPUT}.value !== 'hello world' && {INPUT}.value", 10)
    time.sleep(0.3)
    out.update(focused=c.js(f"document.activeElement === {INPUT}"), caret=c.js(f"{INPUT}.selectionStart"),
               users=rig.users(), sent=list(SENT), line=c.js(f"{LINE}?.textContent || ''"))
    return {"press": out}


def esc(c, rig, ctx) -> dict:
    before, n = c.js(f"{INPUT}.value"), ctx["info"]["stt"]["n"]
    c.click_on(BTN)
    c.wait(f"{BTN}?.dataset.state === 'recording' && 'rec'", 20)
    time.sleep(0.6)
    press(c, "Escape", "Escape", 27)
    state = c.wait(f"{BTN}?.dataset.state === 'idle' && 'idle'", 10)
    time.sleep(0.8)
    return {"esc": {"state": state, "box_same": c.js(f"{INPUT}.value") == before, "heard": ctx["info"]["stt"]["n"] - n,
                    "line": c.js(f"{LINE}?.textContent || ''")}}


def key(c, rig, ctx) -> dict:
    before = c.js(f"{INPUT}.value")
    _caret(c, len(before))
    ctrl_space = lambda: press(c, " ", "Space", 32, 2)  # noqa: E731
    _dictated(c, ctrl_space, ctrl_space)
    got = c.wait(f"{INPUT}.value !== {before!r} && {INPUT}.value", 10)
    return {"key": {"before": before, "box": got, "focused": c.js(f"document.activeElement === {INPUT}"), "users": rig.users()}}


def closed(c, rig, ctx) -> dict:
    """Session without the Prompt panel asked for: whether its box is there; Ctrl+Space then (it opens the panel first)."""
    _open(c, rig, prompt=False)
    c.js("localStorage.clear(); 1")  # the layout the earlier steps opened: Session's own again (the Prompt strip folded)
    _open(c, rig, prompt=False)
    c.wait("document.readyState === 'complete' && !!document.querySelector('.btn') && 'up'", 40)
    time.sleep(3.0)  # the section, its panels and the settings read are drawn
    had = c.js(f"!!{INPUT}")
    press(c, " ", "Space", 32, 2)
    try:
        rec = c.wait(f"{BTN}?.dataset.state === 'recording' && 'rec'", 20)
    except TimeoutError:
        rec = None
    if rec:
        time.sleep(1.0)
        press(c, " ", "Space", 32, 2)
        c.wait(f"{BTN}?.dataset.state === 'idle' && 'idle'", 30)
    return {"closed": {"box_before": had, "recorded": rec, "panel": c.js(f"!!{P}"), "box": c.js(f"{INPUT}?.value || ''")}}


def devices(c, rig, ctx) -> dict:
    from halo_harness.theme import get_config_value
    c.go(f"{ctx['base']}?mode=local&page=voice&tour=off#{ctx['frag']}")
    sel = "document.querySelector('[data-testid=\"voice-dict-mic\"]')"
    c.wait(f"!!{sel} && 'block'", 40)
    allow = "document.querySelector('[data-testid=\"voice-dict-allow\"]')"
    # The button stands only until the page has the names. Where the microphone is allowed already (Chrome's fake
    # one is, once a step has recorded) the page reads them by itself a moment after the block is drawn, and the
    # button goes: so the look and the press are ONE step in the page, and a button gone by then was not needed.
    out = {"allow_shown": c.js(f"(() => {{ const b = {allow}; if (b) b.click(); return !!b; }})()")}
    out["options"] = c.wait(f"{sel}.options.length > 1 && [...{sel}.options].map((o) => o.textContent)", 20)
    pick = out["options"][1]
    c.js(f"(() => {{ const s = {sel}; s.value = {pick!r}; s.dispatchEvent(new Event('change', {{bubbles: true}})); return 1; }})()")
    end = time.monotonic() + 10
    while time.monotonic() < end and get_config_value("voice.dictation_mic", default=None) != pick:
        time.sleep(0.2)
    out["saved"] = get_config_value("voice.dictation_mic", default=None)
    out["picked"] = pick
    out["where"] = c.js("document.querySelector('[data-testid=\"voice-dict-where\"]')?.textContent || ''")
    out["auto"] = c.js("document.querySelector('[data-testid=\"voice-dict-auto\"]')?.textContent || ''")
    out["switch"] = c.js("document.querySelector('[data-testid=\"voice-dict-switch\"]').checked")
    return {"devices": out}


def gone(c, rig, ctx) -> dict:
    from halo_harness import theme
    theme.set_config_value("voice.dictation_mic", "Gone Microphone")
    _open(c, rig)
    c.wait(f"!!{BTN} && 'drawn'", 20)
    c.click_on(INPUT)
    _dictated(c, lambda: c.click_on(BTN), lambda: c.click_on(BTN))
    return {"gone": {"line": c.wait(f"{LINE}?.textContent", 10), "box": c.js(f"{INPUT}.value")}}


# Every stream the page opens from here on is kept, so its tracks can be asked whether they still run.
_STREAMS = """(() => {
  const md = navigator.mediaDevices, gum = md.getUserMedia.bind(md);
  window.__streams = [];
  md.getUserMedia = async (c) => { const s = await gum(c); window.__streams.push(s); return s; };
  return 1;
})()"""
_LIVE = "(window.__streams || []).flatMap((s) => s.getTracks()).filter((t) => t.readyState === 'live').length"


def away(c, rig, ctx) -> dict:
    """The Dictate button goes away while it records (voice.dictation switched off here; the Prompt panel folding
    and Session being left take the button away the same way): the recording ends as Esc ends it, every track
    stops, nothing is heard, and the button is idle when it is drawn again."""
    from halo_harness import theme
    c.js(_STREAMS)
    n, sent = ctx["info"]["stt"]["n"], len(SENT)
    c.click_on(BTN)
    c.wait(f"{BTN}?.dataset.state === 'recording' && 'rec'", 20)
    time.sleep(0.6)
    out = {"live_while": c.js(_LIVE)}
    theme.set_config_value("voice.dictation", False)
    try:
        out["button"] = c.wait(f"!{BTN} && 'gone'", 20)
    except TimeoutError:
        out["button"] = "still drawn"
    time.sleep(1.0)
    out["live_after"] = c.js(_LIVE)
    theme.set_config_value("voice.dictation", True)
    try:
        out["state_back"] = c.wait(f"!!{BTN} && {BTN}.dataset.state", 20)
    except TimeoutError:
        out["state_back"] = None
    out.update(line=c.js(f"{LINE}?.textContent || ''"), heard=ctx["info"]["stt"]["n"] - n, sent=len(SENT) - sent)
    return {"away": out}


def refused(c, rig, ctx) -> dict:
    c.js("(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('blocked', 'NotAllowedError')); return 1; })()")
    c.click_on(BTN)
    line = c.wait(f"{LINE}?.dataset.error && {LINE}.textContent", 10)
    return {"refused": {"line": line, "state": c.js(f"{BTN}.dataset.state")}}


_OTHER = """(async () => {
  const s = await navigator.mediaDevices.getUserMedia({ audio: true });
  const tr = s.getAudioTracks()[0], opened = tr.getSettings().deviceId, name = tr.label;
  s.getTracks().forEach((t) => t.stop());
  const all = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'audioinput' && d.label
    && d.deviceId !== 'default' && d.deviceId !== 'communications');
  const other = all.find((d) => d.deviceId !== opened && d.label !== name);
  return other ? { label: other.label, id: other.deviceId, opened, name } : { label: '', id: '', opened, name };
})()"""

# A page address with no microphone grant yet: no names until getUserMedia has resolved once (the driver's fake-UI flag
# grants at once, so the page stands in for it); every getUserMedia's deviceId constraint is recorded.
_NO_GRANT = """(() => {
  const md = navigator.mediaDevices, gum = md.getUserMedia.bind(md), en = md.enumerateDevices.bind(md);
  window.__asks = []; let granted = false;
  md.getUserMedia = async (c) => {
    const d = c && c.audio && c.audio.deviceId;
    window.__asks.push(d ? (d.exact || d) : '');
    const s = await gum(c); granted = true; return s;
  };
  md.enumerateDevices = async () => (await en()).map((d) => granted ? d
    : { kind: d.kind, deviceId: '', groupId: '', label: '', toJSON() { return {}; } });
  return 1;
})()"""


def no_grant(c, rig, ctx) -> dict:
    """A saved microphone (not the default one) on a page address with no grant yet: the default opens first, the
    list is read again, the saved one reopens by its exact id, and no 'not here' line shows."""
    from halo_harness import theme
    c.go("about:blank")  # a fresh page: the step before replaced getUserMedia in this one
    _open(c, rig)
    c.wait(f"!!{BTN} && 'drawn'", 20)
    other = c.js(_OTHER) or {}
    out = {"other": other}
    if not other.get("id"):
        return {"no_grant": out}
    theme.set_config_value("voice.dictation_mic", other["label"])
    c.go("about:blank")
    _open(c, rig)  # a fresh page: the settings read again with the saved label
    c.wait(f"!!{BTN} && 'drawn'", 20)
    time.sleep(1.0)  # the settings read with the saved label has landed
    c.js(_NO_GRANT)
    c.click_on(INPUT)
    _dictated(c, lambda: c.click_on(BTN), lambda: c.click_on(BTN))
    out.update(asks=c.js("window.__asks"), line=c.js(f"{LINE}?.textContent || ''"),
               box=c.wait(f"{INPUT}.value.includes('the saved one reopened') && {INPUT}.value", 10))
    # The Voice page before the names can be read: the saved pick is shown, never called gone.
    c.go(f"{ctx['base']}?mode=local&page=voice&tour=off#{ctx['frag']}")
    sel = "document.querySelector('[data-testid=\"voice-dict-mic\"]')"
    c.wait(f"!!{sel} && {sel}.options.length > 1 && 'block'", 40)
    c.js(_NO_GRANT)
    c.js("navigator.mediaDevices.dispatchEvent(new Event('devicechange')); 1")
    out["page"] = c.wait(f"{sel}.options.length === 2 && [...{sel}.options].map((o) => o.textContent)", 10)
    return {"no_grant": out}


def switch_off(c, rig, ctx) -> dict:
    from halo_harness.theme import get_config_value
    c.go(f"{ctx['base']}?mode=local&page=voice&tour=off#{ctx['frag']}")
    sw = "document.querySelector('[data-testid=\"voice-dict-switch\"]')"
    c.wait(f"!!{sw} && {sw}.checked && 'on'", 40)
    c.click_on(sw)
    end = time.monotonic() + 10
    while time.monotonic() < end and get_config_value("voice.dictation", default=None) is not False:
        time.sleep(0.2)
    return {"switched": get_config_value("voice.dictation", default=None)}


def _wav(path: Path) -> Path:
    from halo_harness.voice.audio import tone
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(tone(2000))
    return path


class DictateDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}

    def __init__(self, argv=None, **kw):
        super().__init__(argv, **kw)
        self.tmp = Path(tempfile.mkdtemp(prefix="dict_studio-"))
        chrome_driver.EXTRA_FLAGS[:] = FLAGS + [f"--use-file-for-fake-audio-capture={_wav(self.tmp / 'say.wav')}"]

    @contextmanager
    def session(self, c):
        from halo_harness import theme
        from tests.helpers.prompt_rig import PromptRig
        from tests.helpers.voice_rig import speech_servers
        os.environ.update(BRIDGE_TEST_NO_BACKGROUND_NET="1", OLLAMA_HOST="http://127.0.0.1:9")
        blocked, real = [], socket.create_connection

        def guard(address, *a, **kw):
            if str(address[0]) not in ("127.0.0.1", "localhost", "::1"):
                blocked.append(str(address))
                raise OSError(f"the dictation driver keeps every request on 127.0.0.1 (asked {address[0]})")
            return real(address, *a, **kw)
        socket.create_connection = guard
        stt, _tts, info = speech_servers(TEXTS)
        routes, route_key, real_route = _spy()
        try:
            with PromptRig() as rig:
                theme.set_config_value("huggingface.local_servers", [{"name": "stt", "url": stt, "voice": True}])
                url = rig.url()
                ctx = {"info": info, "base": url.split("?", 1)[0], "frag": url.split("#", 1)[1]}
                try:
                    steps = (off, pressed, esc, key, closed, devices, gone, away, refused, no_grant, switch_off)
                    yield tuple((fn, (c, rig, ctx)) for fn in steps)
                finally:
                    self.out.update(blocked=blocked, stt_requests=info["stt"]["n"], tts_requests=info["tts"]["n"],
                                    users_end=rig.users())
        finally:
            routes[route_key] = real_route
            for s in info["servers"]:
                s.shutdown()
            socket.create_connection = real


if __name__ == "__main__":
    sys.exit(DictateDriver(sys.argv[1:]).main())
