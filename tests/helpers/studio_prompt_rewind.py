"""tests.helpers.studio_prompt_rewind -- 3.6.0.37 P12b, "Rewind to here" on a prompt's row of Session's feed, through
real pointer moves and clicks in headless Chrome over tests/helpers/prompt_rig.py (the scripted fake session behind the
real Controller and its real control socket, an in-process Studio). The session's side of the socket's `rewind`
(agent/rewind_door.py `preview` and `run`) is a stand-in here (the fake session keeps no log a rewind could take back;
tests/test_sessions_api_prompt.py drives the real one): it answers the preview the test names and records each run.
tests/test_studio_prompt.py runs it as a subprocess:

    python -m tests.helpers.studio_prompt_rewind rewind

The last stdout line is a JSON object of what it saw (exit 2: no Chrome). No model is called."""
from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from tests.helpers.chrome_driver import Driver  # noqa: E402
from tests.helpers.studio_prompt import INPUT, TURNS, enter, opened, turn_of, typed  # noqa: E402

ASK = "document.querySelector('[data-testid=\"rewind-ask\"]')"
DONE_LINE = "↩ Back to the start of turn 2 -- restored 1 file(s), deleted 0, conversation now ends before \"second rewind turn\"."
REFUSED = "A turn is running: wait for it or Stop it, then rewind."


class StandIn:
    """The session's answers to `rewind` (rewind_door.preview / run), by `mode`; `runs` records each rewind."""

    def __init__(self) -> None:
        self.mode, self.runs, self.previews = "files", [], []
        from halo_harness.agent import rewind_door
        self._mod, self._saved = rewind_door, (rewind_door.preview, rewind_door.run)
        rewind_door.preview, rewind_door.run = self.preview, self.run

    def preview(self, controller, prompt_seq=None, step_id=""):
        self.previews.append(prompt_seq)
        files = {"ok": True, "why": "", "restore": ["a.txt"], "delete": [], "not_kept": []} if self.mode == "files" else \
            {"ok": False, "why": "Halo changed no file since this prompt.", "restore": [], "delete": [], "not_kept": []}
        return {"refused": REFUSED if self.mode == "refused" else "", "prompt": prompt_seq, "step": "", "turn": 2,
                "line": "second rewind turn", "files": files, "conversation": {"ok": True, "why": ""}}

    def run(self, controller, prompt_seq=None, step_id="", what="both"):
        self.runs.append((prompt_seq, what))
        return {"state": "done", "line": DONE_LINE}

    def close(self) -> None:
        self._mod.preview, self._mod.run = self._saved


def _rect(c, expr: str) -> list:
    return c.js(f"(() => {{ const r = {expr}.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }})()")


def _picks(c) -> list:
    return c.js(f"[...{ASK}.querySelectorAll('[data-testid=\"rewind-pick\"]')].map((p) => [p.dataset.what, "
                f"p.querySelector('input').checked, !!p.dataset.off, p.textContent])")


def rewind(c, rig, stand: StandIn) -> dict:
    for text in ("first rewind turn", "second rewind turn"):
        typed(c, text)
        enter(c)
        c.wait(f"{turn_of(text)} && 'turn'", 15)
    c.wait("[...document.querySelectorAll('[data-testid=\"prompt-text\"]')].map((x) => x.textContent).join(' ')"
           ".split('fake session').length >= 3 && 'replies'", 20)
    second = turn_of("second rewind turn")
    link = f"{second}.querySelector('[data-testid=\"prompt-rewind\"]')"
    out = {"links": c.wait(f"{TURNS}.filter((t) => t.querySelector('[data-testid=\"prompt-rewind\"]')).length === 2 && 2", 15),
           "seqs": c.js(f"{TURNS}.map((t) => t.querySelector('[data-testid=\"prompt-rewind\"]')?.dataset.seq)")}
    c.mouse("mouseMoved", 2, 2)
    text = f"{second}.querySelector('.spp-you-text')"
    out["hidden_before_hover"] = c.js(f"getComputedStyle({link}).opacity")
    before = _rect(c, text)
    x, y, w, h = _rect(c, second)
    c.mouse("mouseMoved", x + w / 3, y + h / 2)
    out["shown_on_hover"] = c.wait(f"getComputedStyle({link}).opacity === '1' && 'shown'", 5)
    out["text_held_still"] = _rect(c, text) == before
    c.click_on(link)
    out["picks_files"] = c.wait(f"{ASK} && {ASK}.querySelectorAll('[data-testid=\"rewind-pick\"]').length === 3 && 'picks'", 10) and _picks(c)
    out["before_line"] = c.js(f"{ASK}.querySelector('[data-testid=\"rewind-before\"]')?.textContent")
    out["files_lines"] = c.js(f"{ASK}.querySelector('[data-testid=\"rewind-files\"]')?.textContent")
    out["cost"] = c.js(f"[...{ASK}.querySelectorAll('[data-testid=\"dialog-cost\"] dt')].map((d) => d.textContent)")
    c.click_on(f"{ASK}.querySelector('[data-testid=\"rewind-go\"]')")
    out["ask_closed"] = c.wait(f"!{ASK} && 'closed'", 10)
    out["note"] = c.wait("[...document.querySelectorAll('[data-testid=\"prompt-note\"]')].map((n) => n.textContent).find((t) => t.includes('Back to the start'))", 10)
    out["second_gone"] = c.wait(f"!{second} && 'gone'", 10)
    out["first_stays"] = c.js(f"!!{turn_of('first rewind turn')}")
    out["runs"] = list(stand.runs)
    stand.mode = "no_files"
    c.click_on(f"{turn_of('first rewind turn')}.querySelector('[data-testid=\"prompt-rewind\"]')")
    out["picks_no_files"] = c.wait(f"{ASK} && {ASK}.querySelectorAll('[data-testid=\"rewind-pick\"]').length === 3 && 'picks'", 10) and _picks(c)
    c.click_on(f"{ASK}.querySelector('[data-testid=\"rewind-cancel\"]')")
    c.wait(f"!{ASK} && 'closed'", 10)
    stand.mode = "refused"
    c.click_on(f"{turn_of('first rewind turn')}.querySelector('[data-testid=\"prompt-rewind\"]')")
    out["refused"] = c.wait(f"{ASK}?.querySelector('[data-testid=\"rewind-refused\"]')?.textContent", 10)
    out["refused_no_go"] = c.js(f"!{ASK}.querySelector('[data-testid=\"rewind-go\"]')")
    c.click_on(f"{ASK}.querySelector('[data-testid=\"rewind-cancel\"]')")
    c.wait(f"!{ASK} && 'closed'", 10)
    out["runs_after"] = list(stand.runs)
    users = len(rig.users())
    typed(c, "/rewind")
    enter(c)
    out["typed"] = c.wait("[...document.querySelectorAll('[data-testid=\"prompt-slash-lines\"]')].map((x) => x.textContent).find((t) => t.includes('Rewind to here'))", 10)
    out["typed_sent_nothing"] = len(rig.users()) == users and c.js(f"{INPUT}.value") == ""
    return {"rewind": out}


class RewindDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}

    @contextmanager
    def session(self, c):
        from tests.helpers.prompt_rig import PromptRig
        with PromptRig() as rig:
            stand = StandIn()
            try:
                yield ((opened, (c, rig)), (rewind, (c, rig, stand)))
            finally:
                stand.close()


if __name__ == "__main__":
    sys.exit(RewindDriver(sys.argv[1:]).main())
