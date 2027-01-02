"""halo_harness.agent.policy_gate -- a pack's verdict decides a tool call (Halo 3.3.10.0 R2; docs/EXTENSION_API.md
"Policy hooks", docs/ARCHITECTURE-permissions.md "Pack policy hooks").

`agent/loop.py _resolve_tool_call` calls `decide` where it called `permission_engine.decide` (first, and after a
hook rewrote the input), `_finalize_tool_result` calls `after`. Every armed policy is asked; deny over ask over
allow: deny refuses with the pack's line, ask goes to the approval flow, allow leaves the call to the engine. With no
pack armed, `decide` is exactly the one `permission_engine.decide` call it replaced.

    before(name, tool_input, *, cwd, session, agent, permission_mode) -> the winning Verdict | None
    decide(session, item, name, tool_input, tool) -> Decision
    after(session, item, tr) -> ToolResult (pass: tr; redact: the pack's result; drop: the pack's line)
    fields(item) -> {"policy": {"line", "verdicts"}} | {}    the transcript tool row's and the events' field
    warm(cwd) -> how many armed policies' processes run now (session start, and arming in a session process)
"""

from __future__ import annotations

import contextlib
import logging
import os

log = logging.getLogger(__name__)
_seen = {"session": False}  # warm() ran here: this process asks verdicts, so arming starts the process too


def _P():
    from halo_harness.packs import policy as P
    return P


def _armed(cwd) -> list:
    """3.3.10.0 R3: when the pack catalog cannot be read, the last list `armed()` read in this process answers (an
    armed `on_error: deny` fence still denies); with nothing ever armed here that list is empty: no change."""
    try:
        return _P().armed(cwd=cwd)
    except Exception as e:  # said once per call
        try:
            last = list(_P()._last)
        except Exception:
            last = []
        log.warning("policy: the armed policies could not be read: %s%s", e, "; the last ones read here answer: " +
                    ", ".join(f"{p.pack}/{p.id}" for p in last) if last else "")
        return last


def agent_of(session) -> str:
    """The sub-agent's id, `worker:<lane>` in an Orchestra worker, else "" (the main agent)."""
    if getattr(session, "agent_id", None):
        return str(session.agent_id)
    lane = os.environ.get("HALO_ORCHESTRA_LANE")
    return f"worker:{lane}" if lane else ""


def _sid(session) -> str:
    return str(getattr(getattr(session, "log", None), "session_id", "") or "")


def _mode(pack_id: str):
    from halo_harness.packs import mode_state as M
    return M.read(pack_id)["mode"]


def is_pack(decision) -> bool:
    return str(getattr(decision, "source", "") or "").startswith("pack:")


def held_for_you(decision) -> bool:
    """3.4.1.2 (ENGINE-3): an ask a mode change never answers -- a pack's, an untrusted skill's, a hook's."""
    return is_pack(decision) or str(getattr(decision, "source", "") or "") in ("skill", "hook")


def skill_answered(slot: dict, decision) -> None:
    """3.4.1.2 (ENGINE-3): the person's allow on a Skill call's card is the yes its commands run on, once."""
    if (getattr(decision, "action", None) or (decision if isinstance(decision, dict) else {}).get("action")) == "allow":
        from halo_harness.tools.skill_gate import confirm
        confirm(slot.get("engine"), slot.get("tool_input"))


def line(v, at: str = "before") -> str:
    """`policy: deny -- fence: outside the project` (after the call: `policy after: redact -- ...`)."""
    return f"policy{'' if at == 'before' else ' after'}: {v.action} -- {v.policy}: {v.reason}"


def said(v, at: str = "before") -> str:
    """The line the model and the person read: the pack's reason, the pack and the rule named."""
    return f"{line(v, at)} (pack {v.pack}, rule {v.rule or '-'})"


def text(decision) -> str:
    """The refused call's text for a pack's decision (its line, as it is); '' for every other decision."""
    return str(decision.reason) if is_pack(decision) else ""


def hook_may(decision, hook_decision) -> bool:
    """A PreToolUse hook's allow never lifts a pack's ask (a hook's deny still wins: deny over ask)."""
    return not (is_pack(decision) and getattr(decision, "action", "") == "ask" and hook_decision == "allow")


def _row(v, at: str, winner: bool, **extra) -> dict:
    row = {"at": at, "pack": v.pack, "policy": v.policy, "verdict": v.action, "reason": v.reason, "rule": v.rule,
           "ms": v.ms, "winner": winner}
    return {**row, **({"error": v.error} if v.error else {}), **extra}


def _asked(pols, name, tool_input, *, cwd, session, agent, permission_mode) -> list:
    """Each armed policy's verdict on the call. 3.6.0.51: on Windows a file tool's path in Git Bash's spelling is
    read first, in place, as the permission engine reads it after them (permissions.git_bash_paths): a pack's
    verdict is about the file the tool opens, never about the spelling read as another path."""
    try:
        from halo_harness.permissions import git_bash_paths
        git_bash_paths(name, tool_input)
    except Exception:  # a value the reading cannot take: the engine's own decide() refuses the call
        pass
    P = _P()
    out = []
    for p in pols:
        req = P.request(p, name, tool_input, cwd=cwd, session=session, agent=agent, mode=_mode(p.pack),
                        permission_mode=permission_mode)
        v = P.ask(p, req, log=False)
        if v.asked:
            out.append((p, req, v))
    return out


def _record(asked: list, at: str, **extra) -> "tuple":
    P = _P()
    w = P.winner([v for _, _, v in asked])
    rows = []
    for p, req, v in asked:
        more = extra if v.action not in ("allow", "pass") else {}
        P.log_row(p, v, req, at=at, winner=v is w, **({"of": len(asked)} if len(asked) > 1 else {}), **more)
        rows.append(_row(v, at, v is w, **more))
    return w, rows


def before(name, tool_input, *, cwd, session: str = "", agent: str = "", permission_mode: str = "default"):
    """Every armed policy's verdict on one call, each logged, the winner named and returned (None: none asked)."""
    asked = _asked(_armed(cwd), name, tool_input, cwd=cwd, session=session, agent=agent, permission_mode=permission_mode)
    return _record(asked, "before")[0] if asked else None


def _keep(item: dict, at: str, rows: list) -> None:
    item["policy"] = [r for r in item.get("policy") or [] if r.get("at") != at] + rows


def decide(session, item: dict, name, tool_input, tool):
    d = _decide(session, item, name, tool_input, tool)
    if name == "Skill":  # 3.3.13.1 (PERMS-1): an untrusted skill's pre-run commands decide the call
        from halo_harness.tools.skill_gate import gate
        return gate(session, tool_input, d)
    return d


def _engine(session, engine, name, tool_input, tool):
    """The engine's decision; under a workflow run's command consent (3.6.0.32 R, crew/run_consent.py) its mode's ask
    answered by that consent HERE, before a pack's verdict and the person's PreToolUse hook act on it: their deny or ask
    stands over a consented command as over any allowed call. 3.6.0.43: a TaskStop that names nothing running, where
    nobody could answer its mode's ask, is allowed here (`_stops_nothing`), and the same stands over it. 3.6.0.44: so
    is one that names a background shell of the session (`_stops_a_shell`)."""
    with shell_folder(session, engine, name):
        d = engine.decide(name, tool_input, tool=tool)
        if getattr(session, "_run_consent", None) is not None:
            from halo_harness.crew.run_consent import lift
            d = lift(session, name, tool_input, tool, d)
    if name == "TaskStop":
        d = _stops_a_shell(session, tool_input, _stops_nothing(session, tool_input, d))
    return d


@contextlib.contextmanager
def shell_folder(session, engine, name):
    """3.6.0.48 L929: while a model's Bash call is decided, the engine walks the line from the folder the session's
    persistent shell is in (tools/bash.py runs the call there: an earlier call's `cd` moved it), not from the
    session's own folder; the engine is left as it was afterwards."""
    state = getattr(session, "_bash_state", None) if name == "Bash" else None
    live = state.get("cwd") if isinstance(state, dict) else None
    if live is None or not hasattr(engine, "bash_cwd"):
        yield
        return
    held = engine.bash_cwd
    engine.bash_cwd = live
    try:
        yield
    finally:
        engine.bash_cwd = held


STOPS_NOTHING = "this TaskStop names nothing running, and nobody could be asked: the tool answers it with its own error"


def _stops_nothing(session, tool_input, d):
    """3.6.0.43 (the gate on 3.6.0.42: the receipts of its 21 real runs list 53 refused TaskStop calls, each the mode's
    ask refused because nobody could be asked, each whose input the records keep naming nothing -- no id, "done",
    "None", "1"; four runs whose task was met read "not a success" for that alone). Such a call stops nothing whatever the answer: allowed, it runs and the model
    gets the tool's own error. `d` unchanged unless all three hold: the decision is the mode's own (no rule of the
    person's matched it), nobody could answer it, and the call names nothing running. Cannot tell: `d`."""
    try:
        if not (getattr(d, "mode_ask", False) and getattr(d, "matched_rule", None) is None):
            return d
        if not (_nobody_answers(session, d) and _names_nothing_running(session, tool_input)):
            return d
    except Exception:
        log.debug("TaskStop: could not tell whether it names something running", exc_info=True)
        return d
    from halo_harness.permissions import Decision
    return Decision("allow", STOPS_NOTHING, source="mode")


def _nobody_answers(session, d) -> bool:
    """Nobody could answer this decision, as agent/loop.py `_resolve_tool_call` would ask: print mode's refusal of its
    mode's ask (the engine's deny, asked of no one: neither a PermissionRequest hook nor a prompt tool is consulted on a
    deny), or an ask the loop would refuse at once -- the session is not interactive, has no live asks (a sub-agent of
    an interactive session asks there), has no PermissionRequest hook (it is asked first) and no prompt tool to ask."""
    if d.action == "deny":
        return True
    if d.action != "ask":
        return False
    if getattr(session, "interactive", False) or getattr(session, "_subagent_live_asks", False):
        return False
    hooks = getattr(session, "hook_runner", None)
    if hooks is not None and hooks.has_hooks("PermissionRequest"):
        return False
    if getattr(session, "permission_prompt_tool", None) and getattr(session, "permission_prompts", None) != "none":
        return False
    return True


def _names_nothing_running(session, tool_input) -> bool:
    """The id TaskStop reads (tools/task_stop.py: `task_id`, else `shell_id`) is missing, not a string or empty, or it
    names no job of the session's registry (any job, finished or not) and no entry of its helpers' task map (any
    entry). The tool reads the task map after loading it from the session's folder (`_hydrate_tasks_from_disk`, once
    per runtime); this reads it as it stands, without loading it: loading writes the task map and its flag, which a
    permission decision must not do, and an entry only loading adds is a helper of an earlier process (its
    `abort_event` is None), which the tool answers with its own error and does not stop."""
    ti = tool_input if isinstance(tool_input, dict) else {}
    job_id = ti.get("task_id") or ti.get("shell_id")
    if not job_id or not isinstance(job_id, str):
        return True
    registry = getattr(session, "job_registry", None)
    if registry is not None and job_id in (getattr(registry, "jobs", None) or {}):
        return False
    runtime = getattr(session, "agent_runtime", None)
    if runtime is not None and job_id in (getattr(runtime, "tasks", None) or {}):
        return False
    return True


STOPS_A_SHELL = ("this TaskStop names a background shell of this session, and nobody could be asked: it ends what a "
                 "command the session was let run started")


def _stops_a_shell(session, tool_input, d):
    """3.6.0.44 (three refused calls in two real runs: on 3.6.0.43's tag a coder's two TaskStop calls, and in a run of
    this release's code before its tag one more, each naming a background shell that Halo had moved a command of that
    coder to at its time limit with the words "TaskStop to stop it", each the mode's ask refused because nobody could
    be asked; after the third the coder listed the machine's Python processes and ended two by their ids). Such a call
    ends only what a command of this session started, and that command ran because a rule, the mode or the run's
    consent let it: allowed, the tool stops the shell. `d` unchanged unless all three hold: the decision is the mode's
    own (no rule of the person's matched it), nobody could answer it, and the id names a job of the session's registry
    (running or ended; an ended one the tool answers "already ..."). A helper's task id is decided as before. Cannot
    tell: `d`."""
    try:
        if not (getattr(d, "mode_ask", False) and getattr(d, "matched_rule", None) is None):
            return d
        if not (_nobody_answers(session, d) and _names_a_shell(session, tool_input)):
            return d
    except Exception:
        log.debug("TaskStop: could not tell whether it names a shell of the session", exc_info=True)
        return d
    from halo_harness.permissions import Decision
    return Decision("allow", STOPS_A_SHELL, source="mode")


def _names_a_shell(session, tool_input) -> bool:
    """The id TaskStop reads (`task_id`, else `shell_id`) names a job of the session's registry: a shell a Bash call of
    this session started in the background or was moved to (agent/jobs.py; a step's agent shares its run's registry)."""
    ti = tool_input if isinstance(tool_input, dict) else {}
    job_id = ti.get("task_id") or ti.get("shell_id")
    registry = getattr(session, "job_registry", None)
    return (bool(job_id) and isinstance(job_id, str) and registry is not None
            and job_id in (getattr(registry, "jobs", None) or {}))


def _decide(session, item: dict, name, tool_input, tool):
    from halo_harness.permissions import Decision
    engine = session.permission_engine
    pols = _armed(session.cwd)
    item["_policies"] = pols
    asked = _asked(pols, name, tool_input, cwd=session.cwd, session=_sid(session), agent=agent_of(session),
                   permission_mode=str(getattr(engine, "mode", "default"))) if pols else []
    if not asked:
        item.pop("policy", None)
        return _engine(session, engine, name, tool_input, tool)
    w, rows = _record(asked, "before")
    _keep(item, "before", rows)
    words = said(w)
    if w.action == "deny":
        return Decision("deny", words, source=w.source, permission_denial={
            "tool_name": name, "tool_input": tool_input, "reason": words, "suggested_rule": None,
            "pack": w.pack, "policy": w.policy, "rule": w.rule})
    d = _engine(session, engine, name, tool_input, tool)
    if w.action == "ask" and d.action != "deny":
        return Decision("ask", words, source=w.source)
    return d


def after(session, item: dict, tr):
    """The post-call verdicts of the armed `after: true` policies, in run order: each sees the result as the one
    before it left it; a drop ends the round."""
    pols = item.get("_policies")
    if pols is None:
        pols = _armed(session.cwd)
    P = _P()
    name = item.get("name") or ""
    pols = [p for p in pols or [] if p.after and P.matches(p, name)]
    if not pols:
        return tr
    from halo_harness.packs.policy_after import as_text, digest
    from halo_harness.tools.base import ToolResult
    engine = getattr(session, "permission_engine", None)
    original, current, asked, kept_last = as_text(tr.content), tr.content, [], None
    for p in pols:
        req = P.request(p, name, item.get("input"), cwd=session.cwd, session=_sid(session), agent=agent_of(session),
                        mode=_mode(p.pack), permission_mode=str(getattr(engine, "mode", "default")))
        v, kept = P.ask_after(p, req, current, tr.duration_ms, log=False)
        if not v.asked:
            continue
        asked.append((p, req, v))
        if v.action == "redact":
            current = kept_last = kept
        if v.action == "drop":
            break
    if not asked:
        return tr
    w, rows = _record(asked, "after", sha256=digest(original))
    _keep(item, "after", rows)
    if w.action == "drop":
        return ToolResult(content=said(w, "after"), is_error=tr.is_error, duration_ms=tr.duration_ms)
    if kept_last is not None:
        return ToolResult(content=current, is_error=tr.is_error, duration_ms=tr.duration_ms)
    return tr


def progress(session, item: dict, chunks: list) -> list:
    """3.3.14.0 R2 (REVIEW #11, PERMS-5): a call's live output (`tool_progress`) under an armed `after: true` policy
    that matches the tool is what the policy left of the result: the verdict is taken here, once, and kept on the item
    for the result (`item["_after_tr"]`); a drop sends no output, a redact sends the redacted text."""
    pols = item.get("_policies")
    pols = _armed(session.cwd) if pols is None else pols
    if not chunks or not any(p.after and _P().matches(p, item.get("name") or "") for p in pols or []):
        return list(chunks)
    before = item["result"]
    tr = item["_after_tr"] = after(session, item, before)
    if tr is before:
        return list(chunks)
    if any(r.get("at") == "after" and r.get("winner") and r.get("verdict") == "drop" for r in item.get("policy") or []):
        return []
    from halo_harness.packs.policy_after import as_text
    return [as_text(tr.content)]


def fields(item: dict) -> dict:
    """`{events.TOOL_POLICY_FIELD: {"line", "verdicts"}}` for a call a policy answered, else {} (no key at all)."""
    from halo_harness.events import TOOL_POLICY_FIELD
    rows = item.get("policy") if isinstance(item, dict) else None
    if not rows:
        return {}
    wins = [r for r in rows if r.get("winner")]
    text_ = "; ".join(f"policy{'' if r['at'] == 'before' else ' after'}: {r['verdict']} -- {r['policy']}: {r['reason']}"
                      for r in wins)
    return {TOOL_POLICY_FIELD: {"line": text_, "verdicts": list(rows)}}


def warm(cwd) -> int:
    """Start every armed policy's process now, so the first tool call pays no interpreter start."""
    _seen["session"] = True
    n = 0
    for p in _armed(cwd):
        try:
            n += _P().start(p) == ""
        except Exception as e:  # a process that cannot start is the first verdict's on_error, said then
            log.warning("policy %s/%s: %s", p.pack, p.id, e)
    return n


def on_armed(cwd=None) -> None:
    """mode_state after a write: in a process that runs sessions, the newly armed policies start at once."""
    if _seen["session"]:
        warm(cwd)
