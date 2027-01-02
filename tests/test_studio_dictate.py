"""tests.test_studio_dictate -- Halo 3.6.0.51 dictation in headless Chrome through tests/helpers/studio_dictate.py
(skipped without one): Chrome's FAKE microphone (no real microphone), a stand-in speech-to-text server (a fake engine
with fixed texts, no model), a scripted session behind its control socket; never a request beyond 127.0.0.1:

1. with voice.dictation off the Prompt box has no Dictate button; on, the button is drawn: a toggle (aria-pressed)
   whose label stays "Dictate", its key in its title; a press records (Recording and the seconds show), a second press
   puts the text AT THE CARET with the draft's other text intact, the keyboard stays in the box, the recording went at
   16 kHz, and NOTHING is sent to the session;
2. Esc while it records throws it away: nothing heard, the box as it was;
3. Ctrl+Space starts and stops it from the box; with the Prompt panel not asked for, Ctrl+Space opens it first;
4. Local -> Voice's Dictation block: System default first, the browser's inputs listed after one ask, a pick saved by
   its label (voice.dictation_mic); a saved microphone that is not here: the default records, said in one line; the
   page's getUserMedia refusing as a blocked permission does: the one line says how to allow it again (the browser's
   site settings, the system's privacy setting); on a page with no microphone grant yet (stood in for in the page:
   no names until the first getUserMedia) a saved microphone that is not the default one: the default opens first,
   the saved one reopens by its exact id, no "not here" line, and the Voice page does not call it gone; the switch
   turns voice.dictation off;
5. the Dictate button going away while it records (voice.dictation switched off; the Prompt panel folding and
   Session being left take it away the same way): the microphone's tracks stop, nothing is heard, and the button is
   idle when it is drawn again.
Run: python -m tests.test_studio_dictate
"""
from __future__ import annotations

TIER = "full"  # headless Chrome: the full tier

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.driver_got import got as driver_got  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
_RUN: dict = {}


def _got(ctx: Ctx) -> dict:
    info = driver_got(ctx, "tests.helpers.studio_dictate", why="the dictation checks need headless Chrome", cache=_RUN,
                      timeout=360)
    ctx.check(f"nothing left 127.0.0.1, got {info.get('blocked')}", not info.get("blocked"))
    ctx.check(f"nothing was ever sent to the session, got {info.get('users_end')}", info.get("users_end") == [])
    ctx.check(f"tts was never asked, got {info.get('tts_requests')}", info.get("tts_requests") == 0)
    return info


@test
def test_the_button_puts_the_text_at_the_caret_and_sends_nothing(ctx: Ctx):
    got = _got(ctx)
    ctx.check(f"off: no Dictate button, got {got.get('off_button')}", got.get("off_button") is False)
    p = got.get("press") or {}
    ctx.check(f"on: the button, a toggle labelled Dictate with its key in the title, got {p}", p.get("on_button") == "drawn"
              and p.get("label") == "Dictate" and p.get("pressed_idle") == "false" and "Ctrl+Space" in str(p.get("title")))
    ctx.check(f"recording shows beyond colour, the label fixed, got {p.get('rec_text')!r} {p.get('rec_pressed')}",
              "Recording" in str(p.get("rec_text")) and " s" in str(p.get("rec_text")) and p.get("rec_pressed") == "true"
              and p.get("rec_label") == "Dictate")
    w0, w1 = got.get("off_widths") or {}, p.get("widths") or {}
    ctx.check(f"the drawer as drawn (420 px) and a wide panel (900 px), got {w0} {w1}", w0.get("drawer") == w1.get("drawer") == 420
              and w0.get("wide_drawer") == w1.get("wide_drawer") == 900)
    ctx.check(f"Dictate costs the box no width (at most 4 px narrower than with dictation off), in the drawer, in a wide "
              f"panel and while it records, got off {w0} on {w1} recording {p.get('rec_box')}",
              all(isinstance(w.get(k), (int, float)) for w in (w0, w1) for k in ("box", "wide_box"))
              and w1["box"] >= w0["box"] - 4 and w1["wide_box"] >= w0["wide_box"] - 4
              and isinstance(p.get("rec_box"), (int, float)) and p["rec_box"] >= w0["box"] - 4)
    want = "hello put this in the box world"
    ctx.check(f"the text at the caret, the rest intact, got {p.get('box')!r}", p.get("box") == want)
    ctx.check(f"the keyboard in the box, the caret after the text, got {p.get('focused')} {p.get('caret')}",
              p.get("focused") is True and p.get("caret") == len("hello put this in the box"))
    ctx.check(f"nothing sent, got {p.get('users')}", p.get("users") == [])
    ctx.check(f"the recording went at 16 kHz, got {p.get('sent')}", bool(p.get("sent")) and all(x["rate"] == 16000 for x in p["sent"]))


@test
def test_esc_discards_and_the_key_toggles(ctx: Ctx):
    got = _got(ctx)
    e = got.get("esc") or {}
    ctx.check(f"Esc: idle, nothing heard, the box as it was, got {e}", e.get("state") == "idle" and e.get("heard") == 0
              and e.get("box_same") is True and e.get("line") == "Dictation discarded.")
    k = got.get("key") or {}
    ctx.check(f"Ctrl+Space starts and stops it, the text at the end, got {k}", k.get("box") == k.get("before", "") + " and this by the key"
              and k.get("focused") is True and k.get("users") == [])
    cl = got.get("closed") or {}
    ctx.check(f"with the Prompt panel folded (no box), Ctrl+Space opens it first and records, got {cl}",
              cl.get("box_before") is False and cl.get("panel") is True
              and cl.get("recorded") == "rec" and "the panel opened first" in str(cl.get("box")))


@test
def test_the_microphones_and_the_lines(ctx: Ctx):
    got = _got(ctx)
    d = got.get("devices") or {}
    opts = d.get("options") or []
    ctx.check(f"System default first, the browser's inputs after it, got {opts}", len(opts) >= 2 and opts[0] == "System default")
    ctx.check(f"a pick is saved by its label, got {d.get('saved')!r} for {d.get('picked')!r}", d.get("saved") == d.get("picked")
              and bool(d.get("saved")))
    ctx.check(f"where the speech runs and what auto does, got {d.get('where')!r} {d.get('auto')!r}",
              "the speech runs on this machine" in str(d.get("where")) and str(d.get("auto")).startswith("auto puts the speech model"))
    ctx.check("the switch shows on", d.get("switch") is True)
    g = got.get("gone") or {}
    ctx.check(f"a microphone not here: the default records, said, the text still lands, got {g}",
              g.get("line") == "The chosen microphone (Gone Microphone) is not here: the default microphone records."
              and "said with the default" in str(g.get("box")))
    r = got.get("refused") or {}
    ctx.check(f"a refused permission: how to allow it again, got {r}", "site settings" in str(r.get("line"))
              and "microphone privacy setting" in str(r.get("line")) and r.get("state") == "idle")
    n = got.get("no_grant") or {}
    o = n.get("other") or {}
    ctx.check(f"the fake device has a second input that is not the default one, got {o}", bool(o.get("id")))
    ctx.check(f"no grant yet: the default opens first, then the saved one by its exact id, got {n.get('asks')}",
              n.get("asks") == ["", o.get("id")])
    ctx.check(f"no grant yet: no false 'not here' line, the text lands, got {n.get('line')!r} {n.get('box')!r}",
              "not here" not in str(n.get("line")) and "the saved one reopened" in str(n.get("box")))
    ctx.check(f"the Voice page before the names can be read: the saved pick, not called gone, got {n.get('page')}",
              n.get("page") == ["System default", o.get("label")])
    ctx.check(f"the switch turns it off, got {got.get('switched')!r}", got.get("switched") is False)


@test
def test_the_recording_ends_when_the_button_goes_away(ctx: Ctx):
    a = _got(ctx).get("away") or {}
    ctx.check(f"while it recorded a track was live (so the next checks can fail), got {a.get('live_while')}",
              isinstance(a.get("live_while"), int) and a["live_while"] >= 1)
    ctx.check(f"dictation switched off: the button went away, got {a.get('button')!r}", a.get("button") == "gone")
    ctx.check(f"every track stopped with it, got {a.get('live_after')} still live", a.get("live_after") == 0)
    ctx.check(f"drawn again the button is idle and the line says what happened, got {a.get('state_back')!r} "
              f"{a.get('line')!r}", a.get("state_back") == "idle" and a.get("line") == "Dictation discarded.")
    ctx.check(f"nothing was heard and nothing was sent to be heard, got {a.get('heard')} {a.get('sent')}",
              a.get("heard") == 0 and a.get("sent") == 0)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
