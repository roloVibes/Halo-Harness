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
COUNT = "performance.getEntriesByType('resource').filter((e) => e.name.includes('agent-model/preview')).length"


def _seen(c, expr: str, timeout: float):
    try:
        return c.wait(expr, timeout)
    except TimeoutError:
        return None


def _row(i: int) -> str:
    return f"{ROWS}[{i}]"


def _rest_on(c, i: int) -> None:
    """The pointer onto row `i` (two moves: the picker takes the highlight only from a pointer that moves), then still.
    A row out of the list's sight is scrolled to first, as a person would."""
    c.js(f"{_row(i)}.scrollIntoView({{block: 'nearest'}}), 1")
    x, y, w, h = c.rect(_row(i))
    c.mouse("mouseMoved", x + w / 2 - 3, y + h / 2)
    c.mouse("mouseMoved", x + w / 2, y + h / 2)


FAKE = {"fakeco/m33-alpha": (3.0, 15.0, 131072), "fakeco/m33-beta": (0.5, 1.5, 65536)}  # in, out per M; window


def _seed(rig) -> None:
    """Two OpenRouter rows in this home's catalog (never a real provider: no turn runs on them; the rig's own home)."""
    import json
    from halo_harness.theme import set_config_value
    path = rig.state / "models.json"
    rows = json.loads(path.read_text("utf-8")) if path.is_file() else {}
    rows.update({k: {"context_length": w, "pricing": {"prompt": f"{i / 1e6:.10f}", "completion": f"{o / 1e6:.10f}"}}
                 for k, (i, o, w) in FAKE.items()})
    path.write_text(json.dumps(rows), encoding="utf-8")
    set_config_value("providers.openrouter.enabled", True)


def model_row(c, rig) -> dict:
    import os
    saved = os.environ.get("BRIDGE_OPENROUTER_BASE_URL")
    os.environ["BRIDGE_OPENROUTER_BASE_URL"] = rig.mock.base_url  # the model switched to resolves to the rig's mock
    try:
        return _model_row(c, rig)
    finally:
        if saved is None:
            os.environ.pop("BRIDGE_OPENROUTER_BASE_URL", None)
        else:
            os.environ["BRIDGE_OPENROUTER_BASE_URL"] = saved


def _model_row(c, rig) -> dict:
    out: dict = {}
    for gate in ("a", "b"):
        rig.release(gate)
    out["idle"] = bool(wait_for(lambda: not rig.session.busy and "idle", 90, 0.2))
    _seed(rig)
    c.go("about:blank")  # a fresh load of Studio's own link reads the catalog again and keeps the tab the owner's
    c.go(rig.url("session"))
    out["facts"] = _seen(c, "document.querySelector('[data-testid=\"session-model-facts\"]')?.textContent", 20)
    out["now"] = c.js("document.querySelector('[data-testid=\"session-cost-model\"]')?.title || ''")
    c.js("performance.setResourceTimingBufferSize(10000), 1")  # the page's preview requests are counted from its own timing
    c.click_on("document.querySelector('[data-testid=\"session-model-select\"] [data-testid=\"model-select\"]')")
    out["rows"] = _seen(c, f"{ROWS}.length >= 4 && {ROWS}.length", 30) or 0
    out["slot_first"] = c.js(f"{SLOT} ? [{SLOT}.textContent, {SLOT}.getBoundingClientRect().height] : null")
    refs = c.js(f"{ROWS}.map((r) => r.dataset.ref)") or []
    out["refs"] = refs
    targets = [i for i, r in enumerate(refs) if r in tuple(f"or:{k}" for k in FAKE)][:2]
    out["targets"] = [refs[i] for i in targets]
    if len(targets) < 2:
        return out
    t, u = targets
    for i in range(min(6, len(refs))):  # a pointer that keeps moving: 100 ms a row, never 400 ms still
        _rest_on(c, i)
        time.sleep(0.1)
    out["moving_asked"] = c.js(COUNT)
    _rest_on(c, t)
    tops = c.js(f"{ROWS}.map((r) => Math.round(r.getBoundingClientRect().top))")
    out["preview"] = _seen(c, f"{SLOT}?.dataset.ref === {refs[t]!r} && {SLOT}.querySelector('[data-testid=\"session-model-preview\"]')?.textContent", 20)
    out["rest_asked"] = c.js(COUNT)
    out["slot_text"] = c.js(f"[{SLOT}?.dataset.ref, {SLOT}?.textContent]")
    out["rows_held"] = c.js(f"{ROWS}.map((r) => Math.round(r.getBoundingClientRect().top))") == tops
    out["slot_after"] = c.js(f"{SLOT}.getBoundingClientRect().height")
    _rest_on(c, u)
    _seen(c, f"{SLOT}?.dataset.ref === {refs[u]!r} && {SLOT}.querySelector('[data-testid=\"session-model-preview\"]') && 1", 20)
    _rest_on(c, t)
    _seen(c, f"{SLOT}?.dataset.ref === {refs[t]!r} && 1", 5)
    time.sleep(0.6)
    out["kept_asked"] = c.js(COUNT)
    # a row in sight beside t (a scroll first would hold the highlight still: the moves would cross nothing)
    cand = sorted((i for i in range(len(refs)) if i not in (t, u) and refs[i] != out.get("now")), key=lambda i: abs(i - t))
    if cand:  # a pointer that crosses a row and keeps moving out of the list never rested on it: nothing is asked
        before = c.js(COUNT)
        _rest_on(c, cand[0])
        lx, ly, lw, lh = c.rect(f"{ROWS}[0].closest('.rm-table')")
        for k in range(12):
            c.mouse("mouseMoved", lx + 20 + 6 * k, ly + lh + 12 + 6 * k)
            time.sleep(0.1)
        time.sleep(2.0)
        # the slot names the row a wait ended on at once (a request's timing entry lands only when it is answered)
        out["leave_slot"] = c.js(f"{SLOT}?.dataset.ref || ''")
        out["leave_ref"], out["leave_asked"] = refs[cand[0]], c.js(COUNT) - before
    c.js(f"{_row(t)}.scrollIntoView({{block: 'nearest'}}), 1")
    x, y, w, h = c.rect(_row(t))
    c.click(x + w / 2, y + h / 2)
    out["said"] = _seen(c, "document.querySelector('[data-testid=\"session-model-said\"]')?.textContent", 20)
    out["switched"] = _seen(c, f"document.querySelector('[data-testid=\"session-cost-model\"]')?.title === {refs[t]!r} && 'yes'", 20)
    out["session_model"] = getattr(rig.session.model_ref, "raw", None)
    return out
