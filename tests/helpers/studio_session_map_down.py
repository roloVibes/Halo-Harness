"""tests.helpers.studio_session_map_down -- which session Session's Live drawer draws, and that it holds still (Halo
3.6.0.2 "Session map", R1 R2 R4 R5), in headless Chrome over tests/helpers/studio_session_rig.py (this harness's real
session A, three agents mid-work) and a second local session B (tests/helpers/studio_session.py `second_session`,
registered as started a minute before A). Each session's row in GET live is set per step through `Rows` (its map, busy,
started, parent, turns, its agents' states, or hidden as if it ended). No model is called.

    follows   B chosen in Session (`&session=`): the drawer and Cost speak of B, never "the first on a map" (R1)
    kept      the drawn session stays drawn while the other gets a turn and ends it (R1)
    turns     three turns of A: the map, its boxes, the head line and its top never change; main lit only in a turn (R2)
    noturn    a terminal session with no turn yet is drawn (R2)
    studio    an idle Studio-started session is never picked while another is open; once A ends, a pick the page made
              moves to the open one (3.6.0.11) and a pick by hand (a link) reads T8; alone the Studio one reads T10, draws
              no box and fetches no map (R4, R5)
    default   no pick: the Agent panel shows the newest working agent of the session shown (batch 7)
    stale     `&session=` of a session never listed: given up after two reads, Session as with no pick (batch 7)
    feed      3.6.0.11: the Feed's head names the session shown, the Feed has that session's lines only, the chip counts the other

    python -m tests.helpers.studio_session_map_down
The last stdout line is a JSON object of what it saw.
"""
from __future__ import annotations

import sys
import time
from contextlib import contextmanager
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from tests.helpers.chrome_driver import Driver  # noqa: E402

DRAWN = "document.querySelector('[data-testid=\"session-lit-map\"]')"
LINE = "document.querySelector('[data-testid=\"session-lit-line\"]')"
BOXES = "[...document.querySelectorAll('[data-testid=\"session-lit-box\"]')]"
COST = "document.querySelector('[data-testid=\"session-cost-detail\"]')"
# 3.6.0.2 R28 (P3 batch 6): the truth line is drawn from the row before the map is read; while it is read the drawing's
# root is `session-lit-map-wait`, so "drawn" is the drawing, or a line with no map to read (T8, T10)
WAIT = "document.querySelector('[data-testid=\"session-lit-map-wait\"]')"
FLEET_READS = "performance.getEntriesByType('resource').filter((e) => /\\/api\\/live(\\?|$)/.test(e.name)).length"
MAP_READS = "performance.getEntriesByType('resource').filter((e) => /\\/api\\/crew\\/map\\//.test(e.name)).length"
T10_SHOP = "New session from Studio, no message yet. It will run on shop."


class Rows:
    """GET live's rows of this harness with fields set per session (`set`), every agent's state set (`states`: an
    agent id, or "*" for the rest), or the session left out as if it ended (`hide`); restored on close."""

    def __init__(self, rig) -> None:
        from halo_harness.peers import local_view
        self.rig, self.lv, self.orig = rig, local_view, local_view.sessions
        self.fields: dict = {}
        self.states: dict = {}
        self.hidden: set = set()

        def sessions(list_live=None):
            out = []
            for r in self.orig(list_live):
                sid = r.get("session_id")
                if sid in self.hidden:
                    continue
                r = {**r, **self.fields.get(sid, {})}
                st = self.states.get(sid)
                if st:
                    r["agents"] = [{**a, "state": st.get(a.get("agent_id"), st.get("*", a.get("state")))} for a in r.get("agents") or []]
                out.append(r)
            return sorted(out, key=lambda r: (r.get("started") or 0, r.get("session_id") or ""))
        local_view.sessions = sessions
        local_view.forget()
        rig.closers.append(self.close)

    def set(self, sid: str, states: "dict | None" = None, **fields) -> None:
        self.fields.setdefault(sid, {}).update(fields)
        if states is not None:
            self.states[sid] = states
        self.refresh()

    def idle(self, sid: str, **fields) -> None:
        self.set(sid, {"*": "done"}, busy=False, status="idle", **fields)

    def turn(self, sid: str, **fields) -> None:
        self.set(sid, {"main": "running", "*": "done"}, busy=True, status="busy", **fields)

    def hide(self, sid: str) -> None:
        self.hidden.add(sid)
        self.refresh()

    def reset(self) -> None:
        self.fields.clear()
        self.states.clear()
        self.hidden.clear()
        self.refresh()

    def refresh(self) -> None:
        """Make the page read GET live again (a `sessions` frame), as Live.refresh does."""
        self.lv.forget()
        self.rig.server.events.publish({"session_id": None, "event": "sessions", "agent_id": None, "turn": None, "data": {}, "ts": time.time()})

    def close(self) -> None:
        self.lv.sessions = self.orig
        self.lv.forget()


def _page(c, rig, query: str) -> None:
    from tests.helpers.studio_session import boot_go, url
    boot_go(c, url(rig, query))
    c.wait("document.readyState !== 'loading'", 30)
    c.js("performance.setResourceTimingBufferSize(100000); 1")


def _reload(c, rows: Rows, n: int = 1) -> None:
    """Make the page read GET live `n` more times and wait for each answer (not a sleep)."""
    for _ in range(n):
        before = c.js(FLEET_READS) or 0
        rows.refresh()
        c.wait(f"{FLEET_READS} > {before}", 15)


def _read(c) -> dict:
    return c.js(f"""(() => {{ const m = {DRAWN}, l = {LINE};
      return {{ sid: m?.dataset.sid || l?.dataset.sid || '', map: m ? m.dataset.map : null,
               boxes: {BOXES}.map((b) => b.dataset.box).sort(), main: {BOXES}.find((b) => b.dataset.box === 'main')?.dataset.state || '',
               line: l?.textContent || '', state: l?.dataset.state || '', top: l ? Math.round(l.getBoundingClientRect().top * 2) / 2 : null,
               cost: {COST}?.dataset.session || '', text: (document.querySelector('[data-testid=\"session-map\"]')?.textContent || '').slice(0, 200) }}; }})()""") or {}


def _seed_shop(rig) -> None:
    from halo_harness.crew import store
    from tests.helpers.studio_map_live import MAP
    store.write_text(store.path_for("map", "shop", state_dir=rig.state), MAP)


def follows(c, rig, rows: Rows, a: str, b: str) -> dict:
    rows.reset()
    rows.set(a, map="shop")
    rows.turn(b, map="auto")
    _page(c, rig, f"mode=session&session={b}")
    c.wait(f"!!{DRAWN} && !!{COST}?.dataset.session", 30)
    return {"follows": _read(c)}


def kept(c, rig, rows: Rows, a: str, b: str) -> dict:
    rows.reset()
    rows.idle(a, map="shop")
    rows.idle(b, map="auto")
    _page(c, rig, "mode=session")
    c.wait(f"!!({DRAWN} || ({LINE} && !{WAIT})) && !!{COST}?.dataset.session", 30)
    seen = [_read(c)]
    x = seen[0].get("sid") or ""
    other = b if x == a else a
    rows.turn(other)
    _reload(c, rows, 2)
    seen.append(_read(c))
    rows.idle(other)
    _reload(c, rows, 2)
    seen.append(_read(c))
    return {"kept": seen}


def turns(c, rig, rows: Rows, a: str, b: str) -> dict:
    rows.reset()
    rows.idle(a, map="shop")
    rows.idle(b, map="auto")
    _page(c, rig, "mode=session")
    c.wait(f"!!{DRAWN} && {BOXES}.length >= 1 && !!{LINE}", 30)
    snaps, during = [_read(c)], []
    for _ in range(3):
        rows.turn(a)
        _reload(c, rows)
        c.wait(f"{BOXES}.find((b) => b.dataset.box === 'main')?.dataset.state === 'working'", 15)
        during.append(_read(c))
        rows.idle(a)
        _reload(c, rows)
        c.wait(f"{BOXES}.find((b) => b.dataset.box === 'main')?.dataset.state !== 'working'", 15)
        snaps.append(_read(c))
    return {"turns": snaps, "turns_during": during}


def noturn(c, rig, rows: Rows, a: str, b: str) -> dict:
    rows.reset()
    rows.idle(b, parent=None, turns=0, asked=False)
    _page(c, rig, f"mode=session&session={b}")
    try:
        c.wait(f"!!{DRAWN} && {BOXES}.length >= 1", 30)
    except TimeoutError:
        pass  # the read says what was there
    return {"noturn": _read(c)}


def studio(c, rig, rows: Rows, a: str, b: str) -> dict:
    out: dict = {}
    rows.reset()
    rows.idle(a)
    rows.idle(b, parent="studio:4242", turns=0, asked=False, started=time.time() + 60, map_next="shop")
    _page(c, rig, "mode=session")
    c.wait(f"!!({DRAWN} || ({LINE} && !{WAIT})) && !!{COST}?.dataset.session", 30)
    out["studio_first"] = _read(c)
    rows.hide(a)  # 3.6.0.11: the page's own pick follows the newest open session: the Studio one (T10)
    try:
        c.wait(f"{LINE}?.dataset.state === 'T10'", 15)
    except TimeoutError:
        pass
    out["studio_auto_ended"] = _read(c)
    rows.hidden.discard(a)
    rows.refresh()
    _page(c, rig, f"mode=session&session={a}")  # a pick by hand (a link) that ends is kept: T8 until another is picked
    c.wait(f"({DRAWN}?.dataset.sid || {LINE}?.dataset.sid) === '{a}' && !{WAIT}", 30)
    rows.hide(a)
    try:
        c.wait(f"{LINE}?.dataset.state === 'T8'", 15)
    except TimeoutError:
        pass
    out["studio_ended"] = _read(c)
    try:  # 3.6.0.11: Cost says the watched one ended and which one runs, with Change session
        c.wait("!!document.querySelector('[data-testid=\"session-cost-change\"]')", 15)
    except TimeoutError:
        pass
    out["studio_ended_cost"] = c.js("document.querySelector('[data-testid=\"session-cost-ended\"] .empty-title')?.textContent || ''")
    _page(c, rig, "mode=session")
    try:
        c.wait(f"{LINE}?.dataset.state === 'T10'", 30)
    except TimeoutError:
        pass
    _reload(c, rows)
    out["studio_alone"] = _read(c)
    out["studio_map_reads"] = c.js(MAP_READS)
    return out


AGENT = "document.querySelector('[data-testid=\"fleet-agent-detail\"]')"


def default(c, rig, rows: Rows, a: str, b: str) -> dict:
    """No pick: the Agent panel shows the newest working agent of the session Session shows (batch 7)."""
    rows.reset()  # A at work, as the rig runs it
    rows.idle(b)
    _page(c, rig, "mode=session&open=session-agent")
    try:
        c.wait(f"!!{AGENT}", 20)
    except TimeoutError:
        pass  # the read says what was there
    d = c.js(f"(() => ({{ key: {AGENT}?.dataset.key || '', state: {AGENT}?.dataset.state || '', cost: {COST}?.dataset.session || '',"
             f" empty: !!document.querySelector('[data-testid=\"fleet-agent-empty\"]') }}))()") or {}
    return {"default": d, "rig_sid": a}


def stale(c, rig, rows: Rows, a: str, b: str) -> dict:
    """A link to a session that ended before the page loaded: given up after two reads without it (batch 7)."""
    rows.reset()
    rows.set(a, map="shop")
    rows.idle(b)
    _page(c, rig, "mode=session&session=0e0e0e0e-ended-before-the-page")
    c.wait(f"{FLEET_READS} >= 1", 30)
    _reload(c, rows, 3)
    try:
        c.wait(f"{DRAWN}?.dataset.sid === '{a}' && {COST}?.dataset.session === '{a}'", 15)
    except TimeoutError:
        pass
    return {"stale": _read(c), "rig_sid": a}


FEED = "document.querySelector('[data-testid=\"session-feed-session\"]')"
FEED_LINES = "[...document.querySelectorAll('[data-testid=\"session-live-line\"]')]"


def _feed(c) -> dict:
    return c.js(f"""(() => {{ const f = {FEED};
      return {{ sid: f?.dataset.sid || '', words: f?.querySelector('[data-testid=\"session-feed-words\"]')?.textContent || '',
               others: f?.querySelector('[data-testid=\"session-feed-others\"][data-on]')?.textContent || '',
               change: !!f?.querySelector('[data-testid=\"session-feed-change\"]'),
               sids: [...new Set({FEED_LINES}.map((l) => (l.dataset.key || '').split('|')[1] || ''))] }}; }})()""") or {}


def feed(c, rig, rows: Rows, a: str, b: str) -> dict:
    """3.6.0.11 (reader E (d)): two sessions open; the Feed shows A's lines, then, B shown, none of A's; its head names
    the session shown and says "1 other session running"."""
    rows.reset()  # A at work, as the rig runs it
    rows.idle(b)
    _page(c, rig, f"mode=session&session={a}")
    try:
        c.wait(f"{FEED}?.dataset.sid === '{a}' && {FEED_LINES}.some((l) => (l.dataset.key || '').includes('|{a}|'))", 30)
    except TimeoutError:
        pass
    shown_a = _feed(c)
    _page(c, rig, f"mode=session&session={b}")
    try:
        c.wait(f"{FEED}?.dataset.sid === '{b}' && !!{FEED}?.querySelector('[data-on]')", 30)
    except TimeoutError:
        pass
    _reload(c, rows)
    shown_b = _feed(c)
    # 3.6.0.36: the head's Change session went; "1 other session running" is the head's door to the same list
    chip = f"{FEED}?.querySelector('[data-testid=\"session-feed-others\"]')"
    if c.js(f"!!{chip}"):
        c.click_on(chip)
        try:
            shown_b["list"] = c.wait("document.querySelectorAll('[data-testid=\"prompt-pick-item\"]').length", 5)
        except TimeoutError:
            shown_b["list"] = 0
        c.key("Escape")
    # the owner's case: Session shows A by itself, then he starts a newer session (B): Session follows it and says so
    _page(c, rig, "mode=session")
    c.wait(f"{FEED}?.dataset.sid === '{a}'", 30)
    rows.set(b, started=time.time() + 120)
    try:
        c.wait(f"{FEED}?.dataset.sid === '{b}' && !!{FEED}.querySelector('[data-line=moved]')", 20)
    except TimeoutError:
        pass
    out = {"feed_a": shown_a, "feed_b": shown_b, "feed_newer": _feed(c), "rig_sid": a}
    # the chip's room fits "N other sessions running" too: the words column never narrows when a second one starts
    out["chip_widths"] = c.js(f"""(() => {{ const b = {FEED}?.querySelector('[data-testid=\"session-feed-others\"]'); if (!b) return [];
      const w = [b.getBoundingClientRect().width]; const was = b.textContent; b.textContent = '12 other sessions running';
      w.push(b.getBoundingClientRect().width); b.textContent = was; return w; }})()""")
    out.update(_held(c, rig, rows, a, b))
    return out


def _held(c, rig, rows: Rows, a: str, b: str) -> dict:
    """The check of batch 2: Session shows A by itself; he clicks a row of A (the Steer box's target), or types into the
    open Steer box: a newer B does not take the page (the Feed's head and the Steer box speak of one session); the
    Steer box emptied, the next read moves it to B."""
    from tests.helpers.studio_session_steer import AREA, open_steer
    out: dict = {}
    for case in ("row", "typing"):
        rows.reset()  # A at work, as the rig runs it; B older
        rows.idle(b, started=time.time() - 600)
        _page(c, rig, "mode=session")
        c.wait(f"{FEED}?.dataset.sid === '{a}' && {FEED_LINES}.some((l) => (l.dataset.key || '').includes('|{a}|'))", 30)
        click = None
        if case == "row":
            mine = f"{FEED_LINES}.filter((l) => (l.dataset.key || '').includes('|{a}|'))"
            # 3.6.0.34: the OLDEST row of A is clicked and the target mark is awaited on THAT row. Before, the newest
            # row was clicked and the wait was "some row of A is marked": with no target chosen the Steer box's target
            # is main, and main's newest row carries the mark by itself, so that wait could pass with no click at all.
            # A click that did not land then left nothing of his to hold the page, and the step read "the newer
            # session took the page": the words of the red seen on Windows CI (3.6.0.32) and on Linux CI (3.6.0.34).
            # Making the click miss on purpose gives that red field for field; that the click missed on CI is NOT
            # shown. So the click is RECORDED, not trusted (the review of 3.6.0.34, R34-S2 and R34-N1): whether the
            # row carried the mark before any click (it must not: only then does the mark prove the click); how many
            # clicks it took (the test asks for ONE: a second click is never passed over in silence); and, for a click
            # that did not mark the row, where the row stood before it, just after it and five seconds later, what
            # lay under the click's point, and whether a click event REACHED the row. A row that moved, or a click
            # that never reached the row, is this rig's; a click that reached the row and left it unmarked would be
            # Halo's fault (a row standing still under the point is not enough to say so: a lost click looks the
            # same). The step first waits for the Feed to stop filling in (`settled`): the record's first run on the
            # PC showed the row moving under the click.
            first = f"{mine}[0]"
            stamp = f"{first}.querySelector('[data-testid=\"session-live-time\"]')"

            def into_view() -> None:  # what click_on does first: an element out of sight is scrolled to
                c.js(f"""(() => {{ const e = {stamp}; if (!e) return 0; const r = e.getBoundingClientRect();
                  const x = r.left + r.width / 2, y = r.top + r.height / 2;
                  const at = x >= 0 && y >= 0 && x <= innerWidth && y <= innerHeight ? document.elementFromPoint(x, y) : null;
                  if (r.width && (!at || !(e === at || e.contains(at) || at.contains(e)))) e.scrollIntoView({{block: 'center', inline: 'center'}});
                  return 1; }})()""")

            def look() -> dict:
                # `reached`: the click events that came to the first row since the watch below was set on it (a click
                # that never reaches the row is the rig's; one that reaches it and leaves it unmarked is Halo's)
                return c.js(f"""(() => {{ const e = {stamp}; if (!e) return {{gone: true}}; const r = e.getBoundingClientRect();
                  const x = r.left + r.width / 2, y = r.top + r.height / 2; const at = document.elementFromPoint(x, y);
                  return {{ x: Math.round(x), y: Math.round(y), rows: {mine}.length, marked: !!{first}.dataset.target,
                    under: at ? (at.dataset.testid || at.tagName) : null,
                    on_it: !!at && (e === at || e.contains(at) || at.contains(e)),
                    reached: window.__heldRowClicks || 0, watched: !!{first}.__heldRowWatch,
                    loads: performance.getEntriesByType('resource').length }}; }})()""") or {}

            def settled() -> dict:
                """The Feed has stopped filling in: for three seconds (thirteen looks, a quarter second apart) neither the
                number of A's rows nor the place of its first row changed (40 s at the most). SEEN on the PC with this
                record, the first time it ran: 6 rows before the click, 9 just after, the row 241 px higher and out of
                sight, the click gone to where it had been: each agent's rows come with their own answer. The step
                used to click as soon as ONE row of A was there. Stillness is a sign, not the state (the page's other
                reads go on, so the count of answers, `loads`, is recorded and not waited on): `still` is checked by
                the test, and a click that lands on a row yet to move is a red whose record shows the rows before
                and after."""
                last, same, looks, now = None, 0, 0, {}
                for _ in range(160):
                    now, looks = look(), looks + 1
                    key = (now.get("rows"), now.get("x"), now.get("y"))
                    same = same + 1 if key == last else 0
                    if same >= 12:
                        break
                    last = key
                    time.sleep(0.25)
                return {"rows": now.get("rows"), "looks": looks, "still": same >= 12}

            settle = settled()
            c.js(f"""(() => {{ const r = {first}; window.__heldRowClicks = 0;
              if (r && !r.__heldRowWatch) {{ r.__heldRowWatch = true; r.addEventListener('click', () => {{ window.__heldRowClicks += 1; }}, true); }}
              return 1; }})()""")
            click = {"settled": settle, "marked_before": bool(look().get("marked")), "clicks": 0, "misses": []}
            for _ in range(3):
                into_view()
                before = look()
                c.click_on(stamp)
                click["clicks"] += 1
                just_after = look()
                try:
                    c.wait(f"!!{first}?.dataset.target", 5)  # the row he clicked is the Steer box's target now
                    break
                except TimeoutError:
                    click["misses"].append({"before": before, "just_after": just_after, "later": look()})
            end = look()
            click["marked"], click["reached"] = bool(end.get("marked")), end.get("reached")
        else:
            open_steer(c)
            c.js(f"(() => {{ const t = {AREA}; Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(t, "
                 "'wait for the tests'); t.dispatchEvent(new Event('input', {bubbles: true})); return 1; })()")
        # What holds the page, read BEFORE the newer session comes and again after. (3.6.0.32 read it only after: when
        # the page has moved, the newer session has no lines, so that reading could only say zero, and on the second
        # red, 3.6.0.34, it told nothing.) This is a record, not a fix.
        holds = (f"(() => ({{ target_rows: {FEED_LINES}.filter((l) => l.dataset.target).length, lines: {FEED_LINES}.length, "
                 f"steer_box: (() => {{ try {{ return !!{AREA}; }} catch (e) {{ return false; }} }})() }}))()")
        held_before = c.js(holds)
        rows.set(b, started=time.time() + 180)
        _reload(c, rows, 2)
        got = _feed(c)
        got["held_before"], got["held_by"] = held_before, c.js(holds)
        if click is not None:
            got["click"] = click
        out[f"held_{case}"] = got
    c.js(f"(() => {{ const t = {AREA}; Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(t, ''); "
         "t.dispatchEvent(new Event('input', {bubbles: true})); return 1; })()")
    rows.refresh()
    try:
        c.wait(f"{FEED}?.dataset.sid === '{b}'", 20)
    except TimeoutError:
        pass
    out["held_freed"] = _feed(c)
    return out


class MapDownDriver(Driver):
    no_chrome = {"skip": "no Chrome found"}
    width, height = 1440, 900

    def run(self, steps, emit: bool = True) -> dict:
        """Every step runs even after one before it failed (each resets the rows and loads its own page), so each test
        shows its own red, not the first failed step's; `failed` names every step that raised."""
        errs = []
        for step in steps:
            super().run([step], emit=False)
            if "failed" in self.out:
                errs.append(self.out.pop("failed"))
        if errs:
            self.out["failed"] = " | ".join(errs)[:1600]
        if emit:
            import json
            print(json.dumps(self.out))
        return self.out

    @contextmanager
    def session(self, c):
        from tests.helpers.studio_session import collect_page_errors, second_session
        from tests.helpers.studio_session_rig import StudioSessionRig
        with StudioSessionRig() as rig:
            _seed_shop(rig)
            second_session(rig)
            rows = Rows(rig)
            from tests.helpers.studio_session import FAKE_SID
            collect_page_errors(c)
            args = (c, rig, rows, rig.act.session_id, FAKE_SID)
            yield tuple((fn, args) for fn in (follows, kept, turns, noturn, studio, default, stale, feed))


if __name__ == "__main__":
    sys.exit(MapDownDriver(sys.argv[1:]).main())
