"""tests.helpers.studio_session_model -- Session's Cost drawer, its Model row (Halo 3.6.0.33 M, "the model you pick is
the model you get"), a step of tests/helpers/studio_session_cost_map.py's `costmap` run over this harness's real
session (tests/helpers/studio_session_rig.py; its gated helpers released first, so main is between turns):

    the row: MODEL, the model now and its price words; THE picker beside it;
    a pointer that keeps moving over the rows asks nothing; resting on one row 400 ms asks GET
    crew/agent-model/preview once and its slot says what the switch changes; resting on it again asks nothing more;
    no row moves while the preview lands;
    a click on the row switches main at once (POST crew/agent-model, no Apply): the line says what it did and the
    Cost drawer then names the new model.

No model is called (the rig's mock upstream answers); the page counts its own preview requests (a wrapped fetch)."""
from __future__ import annotations

import time

from tests.helpers.session_rig import wait_for

ROWS = "[...document.querySelectorAll('[data-testid=\"model-select-dialog\"] [data-testid=\"session-model-row\"]')]"
SLOT = "document.querySelector('[data-testid=\"session-model-rest\"]')"
COUNT = "window.__m33_previews"


def _seen(c, expr: str, timeout: float):
    try:
        return c.wait(expr, timeout)
    except TimeoutError:
        return None


def _row(i: int) -> str:
    return f"{ROWS}[{i}]"


def _rest_on(c, i: int) -> None:
    """The pointer onto row `i` (two moves: the picker takes the highlight only from a pointer that moves), then still."""
    x, y, w, h = c.rect(_row(i))
    c.mouse("mouseMoved", x + w / 2 - 3, y + h / 2)
    c.mouse("mouseMoved", x + w / 2, y + h / 2)


def model_row(c, rig) -> dict:
    out: dict = {}
    for gate in ("a", "b"):
        rig.release(gate)
    out["idle"] = bool(wait_for(lambda: not rig.session.busy and "idle", 90, 0.2))
    out["facts"] = _seen(c, "document.querySelector('[data-testid=\"session-model-facts\"]')?.textContent", 20)
    out["now"] = c.js("document.querySelector('[data-testid=\"session-cost-model\"]')?.title || ''")
    c.js(f"""(() => {{ if (!window.__m33_fetch) {{ window.__m33_fetch = window.fetch; {COUNT} = 0;
      window.fetch = (...a) => {{ if (String(a[0] && a[0].url || a[0]).includes('agent-model/preview')) {COUNT}++; return window.__m33_fetch(...a); }}; }} return 1; }})()""")
    c.click_on("document.querySelector('[data-testid=\"session-model-select\"] [data-testid=\"model-select\"]')")
    out["rows"] = _seen(c, f"{ROWS}.length >= 4 && {ROWS}.length", 30) or 0
    out["slot_first"] = c.js(f"{SLOT} ? [{SLOT}.textContent, {SLOT}.getBoundingClientRect().height] : null")
    refs = c.js(f"{ROWS}.map((r) => r.dataset.ref)") or []
    targets = [i for i, r in enumerate(refs) if r and r != out["now"] and r.startswith("or:")][:2]
    out["targets"] = [refs[i] for i in targets]
    if len(targets) < 2:
        return out
    t, u = targets
    for i in range(min(8, len(refs))):  # a pointer that keeps moving: 100 ms a row, never 400 ms still
        _rest_on(c, i)
        time.sleep(0.1)
    out["moving_asked"] = c.js(COUNT)
    tops = c.js(f"{ROWS}.slice(0, 8).map((r) => Math.round(r.getBoundingClientRect().top))")
    _rest_on(c, t)
    out["preview"] = _seen(c, f"{SLOT}?.dataset.ref === {refs[t]!r} && {SLOT}.querySelector('[data-testid=\"session-model-preview\"]')?.textContent", 20)
    out["rest_asked"] = c.js(COUNT)
    out["rows_held"] = c.js(f"{ROWS}.slice(0, 8).map((r) => Math.round(r.getBoundingClientRect().top))") == tops
    out["slot_after"] = c.js(f"{SLOT}.getBoundingClientRect().height")
    _rest_on(c, u)
    _seen(c, f"{SLOT}?.dataset.ref === {refs[u]!r} && {SLOT}.querySelector('[data-testid=\"session-model-preview\"]') && 1", 20)
    _rest_on(c, t)
    _seen(c, f"{SLOT}?.dataset.ref === {refs[t]!r} && 1", 5)
    time.sleep(0.6)
    out["kept_asked"] = c.js(COUNT)
    x, y, w, h = c.rect(_row(t))
    c.click(x + w / 2, y + h / 2)
    out["said"] = _seen(c, "document.querySelector('[data-testid=\"session-model-said\"]')?.textContent", 20)
    out["switched"] = _seen(c, f"document.querySelector('[data-testid=\"session-cost-model\"]')?.title === {refs[t]!r} && 'yes'", 20)
    out["session_model"] = getattr(rig.session.model_ref, "raw", None)
    return out
