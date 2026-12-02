"""halo_harness.agent.agent_observe -- how a session's own events move its
row in the agent tree (Halo 3.0.5.0 "Fleet" round R1; the tree itself is
agent/agent_registry.py).

    turn start      -> running, `current` "thinking", `task` (main: every turn;
                       a sub-agent: the first line of what it was asked)
    message_start   -> `current` "thinking"
    tool_use_ready  -> `current` "<Tool>: <one line of its arguments>"
    tool_result     -> the next tool still in flight, else "thinking"; a successful
                       TodoWrite's list becomes `plan` (3.6.0.23 PV, capped:
                       PLAN_MAX steps, PLAN_TEXT characters a text)
    a card opens    -> waiting (permission_request, question, plan_review)
    text_delta      -> `last_text` (the last LAST_TEXT characters)
    message_end     -> `turns` + 1, `cost_usd` (the session's own running total),
                       `tokens_in` / `tokens_out` (its meter's totals, 3.1.8.0 R6)
    turn end        -> done | failed | stopped (from the turn's turn_done reason,
                       or stopped when Studio stopped it)

A followed agent's events also become `agent_event` entries
(agent/agent_transcript.py's `LiveText`). 3.3.16.2: every agent's thinking
becomes `thinking_chunk` frames (fleet/think.py `ThinkFeed`), one id per thought.
"""

from __future__ import annotations

import time

from halo_harness.agent.agent_transcript import LiveText, first_line, tool_label
from halo_harness.live.think import ThinkFeed

LAST_TEXT = 200
END_STATE = {"end_turn": "done", "max_tokens": "done", "interrupted": "stopped", "error": "failed",
             "max_turns": "failed", "blocked": "failed"}
ASKS = ("permission_request", "question", "plan_review")
PLAN_MAX = 30  # 3.6.0.23 PV: the steps a row keeps of one TodoWrite list
PLAN_TEXT = 160  # and the characters of each step's content and activeForm
PLAN_STATES = ("pending", "in_progress", "completed")
OBJECTIVE_WORDS = 4  # 3.6.0.23 PV: a prompt's first line of fewer words ("yes", "go on") keeps main's objective


def plan_of(todos) -> "tuple[list, dict]":
    """TodoWrite's `todos` as a row keeps them: [{content, status, activeForm, n}] (n: its number in the whole list),
    capped (PLAN_MAX, PLAN_TEXT; past the cap the step in progress is still kept: the first PLAN_MAX - 1 and it), and
    the true counts of the whole list {all, done} (`plan_count`), so a cut list never reads as the whole one."""
    steps = []
    for t in todos if isinstance(todos, list) else []:
        if isinstance(t, dict) and isinstance(t.get("content"), str):
            status = t.get("status") if t.get("status") in PLAN_STATES else "pending"
            steps.append({"content": first_line(t["content"], PLAN_TEXT), "status": status,
                          "activeForm": first_line(t.get("activeForm") or "", PLAN_TEXT), "n": len(steps) + 1})
    kept = steps[:PLAN_MAX]
    now = next((t for t in steps if t["status"] == "in_progress"), None)
    if now is not None and now["n"] > PLAN_MAX:
        kept = steps[:PLAN_MAX - 1] + [now]
    return kept, {"all": len(steps), "done": sum(t["status"] == "completed" for t in steps)}


def step_in_progress(plan) -> str:
    """The content of the step in progress of a row's `plan` ("" with none)."""
    return next((t["content"] for t in plan or () if isinstance(t, dict) and t.get("status") == "in_progress"), "")


def _running(row: dict) -> None:
    if row.get("state") in ("queued", "waiting", "done", "failed"):
        row["state"] = "running"


def _typed(session) -> str:
    """The line the person typed for this turn when it differs from the text main is sent (controller.run_slash: a
    skill's or a custom command's expanded body); "" for a plain prompt."""
    meta = getattr(session, "_turn_meta", None)
    return first_line(meta.get("typed")) if isinstance(meta, dict) and meta.get("typed") else ""


class ObserveMixin:
    """Mixed into `AgentTree` (which provides lock, rows, _commit, _publish,
    _emit, _new_row, _ref and the per-agent scratch dicts)."""

    def started(self, aid: str, session, text: str) -> None:
        with self.lock:
            row = self.rows.get(aid) or self._new_row(aid, kind="subagent")
            before = dict(row)
            if aid == self.root_id or not row.get("task"):
                row["task"] = first_line(text)
            said = _typed(session) or first_line(text)  # a slash command's own line, not its expanded body
            if aid == self.root_id and len(said.split()) >= OBJECTIVE_WORDS:
                row["objective"] = said
            if row.get("state") != "paused":
                row["state"] = "running"
            model = getattr(getattr(session, "model_ref", None), "raw", None)
            row["current"], row["model"] = "thinking", model or row.get("model")
            if aid != self.root_id:  # 3.6.0.15 F4: a resumed helper is live again
                row["ended"] = None
            self._reason.pop(aid, None)
            self._inflight.pop(aid, None)
            self._todo_in.pop(aid, None)
            self._sessions[aid] = self._ref(session)
            pub = self._commit(aid, row, before, force=True)
        self._publish(pub)

    def conversation_reset(self) -> None:
        """3.6.0.23 PV after the review: `/clear` and an in-app resume start another conversation, so main's row drops
        its `plan` and `objective` (the row's other fields stay) and is published (Session.clear, pump_resume).
        3.6.0.36 point 11: the tree becomes the tree of the new conversation: every helper not at work (done, failed,
        stopped) goes with what was kept for it, unless a row under it is still at work (that one stays, and every row
        above it up to main); the group numbers start again from 1; main's turn counters go back to "before main's
        first turn". Nothing on disk is touched (each helper's transcript stays in the old session's folder)."""
        from halo_harness.agent.agent_registry import LIVE_STATES
        with self.lock:
            row = self.rows.get(self.root_id)
            if row is None:
                return
            keep = {self.root_id}
            for aid, r in self.rows.items():
                if r.get("state") in LIVE_STATES:
                    keep.update(self.lineage(aid))
            gone = [aid for aid in self.rows if aid not in keep]
            for aid in gone:
                self._drop(aid)
            self.__dict__.pop("group_n", None)
            before = dict(row)
            row["plan"] = row["plan_count"] = row["objective"] = None
            row["turn"] = row["turn_total"] = None
            self._todo_in.pop(self.root_id, None)
            pub = self._commit(self.root_id, row, before, force=True)
        self._publish(pub)

    def _drop(self, aid: str) -> None:
        """Under the lock: one finished helper leaves the tree with everything kept for it (point 11)."""
        self.rows.pop(aid, None)
        timer = self._held.pop(aid, None)
        if timer is not None:
            timer.cancel()
        for table in (self._live, self._think, self._inflight, self._todo_in, self._last_pub, self._reason, self._said,
                      self._sessions, self.__dict__.get("_talk_open") or {}):
            table.pop(aid, None)
        self.followed.discard(aid)
        self._helped.discard(aid)
        self.controls.clear(aid)  # its pause, stop, cut and inbox (the row is gone: nothing is published)

    def observe(self, aid: str, ev) -> None:
        kind, data = getattr(ev, "kind", ""), getattr(ev, "data", None) or {}
        with self.lock:
            row = self.rows.get(aid)
            if row is None:
                return
            entries = self._live.setdefault(aid, LiveText()).feed(ev) if aid in self.followed else ()
            thoughts = self._think.setdefault(aid, ThinkFeed()).feed(ev)
            before = dict(row)
            if kind == "text_delta":
                row["last_text"] = (row.get("last_text", "") + str(data.get("text") or ""))[-LAST_TEXT:]
                self._said[aid] = (self._said.get(aid, "") + str(data.get("text") or ""))[-LAST_TEXT:]
            elif kind == "message_start":
                self._said[aid] = ""  # 3.3.16.3: a spawn's `lead` is this reply's own text
                row["current"] = "thinking"
                _running(row)
            elif kind == "tool_use_ready":
                label = tool_label(str(data.get("name") or "?"), data.get("input"))
                self._inflight.setdefault(aid, {})[data.get("id")] = label
                if data.get("name") == "TodoWrite":  # 3.6.0.23 PV: the list waits for the call's result
                    given = data.get("input")
                    self._todo_in.setdefault(aid, {})[data.get("id")] = (
                        given.get("todos") if isinstance(given, dict) else None)
                row["current"] = label
                _running(row)
            elif kind == "tool_result":
                inflight = self._inflight.get(aid) or {}
                inflight.pop(data.get("id"), None)
                todos = (self._todo_in.get(aid) or {}).pop(data.get("id"), None)
                if todos is not None and data.get("ok") is True:  # a refused list changes nothing
                    row["plan"], row["plan_count"] = plan_of(todos)
                row["current"] = next(reversed(list(inflight.values())), "thinking")
                _running(row)
            elif kind in ASKS and row.get("state") == "running":
                row["state"] = "waiting"
            elif kind == "message_end":
                row["turns"] = (row.get("turns") or 0) + 1
                if isinstance(data.get("cost_usd"), (int, float)):
                    row["cost_usd"] = round(float(data["cost_usd"]), 6)
                for src, field in (("total_input_tokens", "tokens_in"), ("total_output_tokens", "tokens_out")):
                    v = data.get(src)
                    if isinstance(v, int) and not isinstance(v, bool):
                        row[field] = v
            elif kind == "turn_done":
                self._reason[aid] = data.get("reason")
            pub = self._commit(aid, row, before)
        self._publish(pub)
        for d in thoughts:
            self._emit("thinking_chunk", aid, d)
        for entry in entries:
            self._emit("agent_event", aid, entry)

    def ended(self, aid: str) -> None:
        with self.lock:
            row = self.rows.get(aid)
            if row is None:
                return
            before = dict(row)
            stopped = self.controls.stop_record(aid) is not None
            row["state"] = "stopped" if stopped else END_STATE.get(self._reason.pop(aid, None), "done")
            row["current"] = ""
            row["pause_set"] = False  # 3.6.0.15 F3: an agent that ended holds no pause a Resume could take back
            if aid != self.root_id:  # 3.6.0.15 F4: the end time goes out with the end state (not main: since = session)
                row["ended"] = time.time()
            self._inflight.pop(aid, None)
            self._todo_in.pop(aid, None)
            live = self._live.get(aid)
            entries = live.flush() if live is not None else []
            think = self._think.get(aid)
            thoughts = think.end() if think is not None else []
            pub = self._commit(aid, row, before, force=True)
        self._publish(pub)
        for d in thoughts:
            self._emit("thinking_chunk", aid, d)
        for entry in entries:
            self._emit("agent_event", aid, entry)
