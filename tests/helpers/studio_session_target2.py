"""tests.helpers.studio_session_target2 -- the second half of
tests/helpers/studio_session_target.py's `target` run (Halo 3.3.0.0 R6):
Tab / Shift+Tab in the Steer field cycling the target among the session's
live agents (the field keeping the keyboard and its text), Escape out of the
field following again, `s` on a focused row making its agent the target with
the field focused, and Export: the download's name and its text read back
through the page (URL.createObjectURL wrapped), the bytes the route serves.
No model is called."""
from __future__ import annotations

import json
import time

from tests.helpers.studio_session_steer import AREA, BOX, COL, LINES, timeline_on
from tests.helpers.studio_session_target import PILL, press

LIVE = ("queued", "running", "waiting", "paused")
TARGET_KEY = f"({COL}.dataset.target || '')"


def _clear_field(c) -> None:
    c.js(f"(() => {{ const a = {AREA}; Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(a, ''); "
         "a.dispatchEvent(new Event('input', {bubbles: true})); return 1; })()")


def keys(c, lv) -> dict:
    """Tab / Shift+Tab cycle the target, the text stays; Escape follows again; `s` on a row steers it."""
    out: dict = {}
    c.click_on(AREA)
    c.wait(f"document.activeElement === {AREA} && 1", 5)
    _clear_field(c)
    c.type_text("KEEP")
    c.wait(f"{AREA}.value === 'KEEP' && 1", 5)  # the text has landed before Tab (Windows run 43145508827: '')
    before = c.js(TARGET_KEY)
    # 3.6.0.36: the agent pick went; the live agents in the order Tab walks them are the timeline's lanes (turned on)
    timeline_on(c)
    c.js(f"{AREA}.focus(); 1")
    live = c.js(f"[...{COL}.querySelectorAll('[data-testid=\"session-live-timeline\"] [data-testid=\"fleet-lane\"]')].map((l) => l.dataset.key)") or []
    out["tab_live"], out["tab_before"] = live, before
    out["tab_expected"] = live[(live.index(before) + 1) % len(live)] if before in live else (live[0] if live else "")
    press(c, "Tab", "Tab", 9)
    out["tab_after"] = c.wait(f"{TARGET_KEY} !== {json.dumps(before)} && {TARGET_KEY}", 5)
    out["tab_kept"] = c.js(f"[document.activeElement === {AREA}, {AREA}.value]")
    out["tab_line"] = c.js(f"{COL}.querySelector('[data-testid=\"live-target\"]').dataset.key")
    press(c, "Tab", "Tab", 9, shift=True)
    out["shift_tab"] = c.wait(f"{TARGET_KEY} === {json.dumps(before)} && {TARGET_KEY}", 5)
    out["esc_paused"] = c.js(f"!{COL}.dataset.follow")
    press(c, "Escape", "Escape", 27)
    # 3.6.0.11: Escape in the field also closes the box (its text is kept for the next open)
    out["esc_follows"] = c.wait(f"{COL}.dataset.follow === 'true' && !{PILL} && !{BOX} && 'follows'", 5) or False
    impl = lv.key("implementer")
    lv.say("implementer", "GOLF writes the change. ")
    row = f"{LINES}.filter((l) => l.dataset.key === '{impl}').pop()"
    c.wait(f"!!{row}", 10)
    c.js(f"{row}.scrollIntoView({{block: 'center'}}); {row}.focus(); 1")
    # keep focusing until the row holds it: on the Windows runner (f9cb274) the feed re-drew the line between the
    # focus() and the read, so the element focused was no longer the one found
    out["row_focused"] = bool(c.wait(f"(() => {{ const r = {row}; if (!r) return false; "
                                     f"if (document.activeElement !== r) r.focus(); return document.activeElement === r; }})()", 5))
    press(c, "s", "KeyS", 83)
    out["s_key"] = c.wait(f"{TARGET_KEY} === '{impl}' && document.activeElement === {AREA} && {TARGET_KEY}", 5)
    out["s_text"] = c.js(f"{AREA}?.value ?? null")  # `s` opened the box again: the text typed before Escape is there
    out["s_pinned"] = c.js(f"{COL}.dataset.pinned || ''")  # 3.6.0.17 P4: `s` pins, as the row's "steer ▸" does
    out["impl_key"] = impl
    press(c, "Escape", "Escape", 27)
    if c.js(f"{COL}.dataset.pinned || ''"):  # Esc on a row shows everyone again (the pin is put back as it was)
        c.wait(f"!{BOX} && 'closed'", 5)
        c.js(f"(() => {{ const r = {row}; if (r) r.focus(); return 1; }})()")
        press(c, "Escape", "Escape", 27)
        c.wait(f"!{COL}.dataset.pinned && 'all'", 5)
    return out


HOOK = ("(() => { if (window.__traceHook) return 1; window.__traceHook = 1; const make = URL.createObjectURL; "
        "URL.createObjectURL = (b) => { window.__traceBlob = b; return make.call(URL, b); }; "
        "const click = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { "
        "if (this.dataset.testid === 'trace-link') { window.__traceName = this.download; return; } return click.call(this); }; return 1; })()")


def export(c, rig) -> dict:
    """Export on the header: the browser gets halo-trace-<sid>-<stamp>.md, its text the route's trace."""
    from halo_harness.session_trace_cli import find_session_log, trace_for_path
    out: dict = {"sid": rig.act.session_id}
    timeline_on(c)  # 3.6.0.36: the strip (and its Export) is drawn once the head's Timeline is on
    out["buttons"] = c.js(f"[...{COL}.querySelectorAll('[data-testid=\"trace-export\"]')].map((b) => [b.dataset.where, b.textContent.trim(), !b.disabled, b.getAttribute('aria-label')])")
    c.js(HOOK)
    path, why = find_session_log(rig.act.session_id)
    out["log_found"] = why or "found"
    before = trace_for_path(path) if path else ""
    c.click_on(f"{COL}.querySelector('[data-testid=\"trace-export\"][data-where=\"head\"]')")
    out["name"] = c.wait("window.__traceName", 15)
    text = c.js("window.__traceBlob.text()") or ""
    after = trace_for_path(path) if path else ""
    out["head"] = text.split("\n", 1)[0]
    out["has_totals"] = "\n- Totals: turns " in text
    out["same_as_route"] = text in (before, after)
    out["toast"] = c.wait("document.querySelector('.toasts')?.textContent.includes('Saved halo-trace-') && 'saved'", 10) or False
    time.sleep(0.2)
    return out
