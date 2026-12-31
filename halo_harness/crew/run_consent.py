"""halo_harness.crew.run_consent -- command consent for ONE workflow run (Halo 3.6.0.32 R, the owner's decision of
2026-11-29: "per-run command consent now, disabled by default"; docs/STUDIO-workflows.md "Commands without asking,
for one run").

The person names which of THIS workflow's agents may run commands without being asked, for THIS run, at exactly two
doors: `halo workflows run NAME REQUEST --allow-commands coder,tester` and Studio's Run it form (POST crew/run's
`allow_commands`, carried to the session it starts on its argv). No other door carries it: the Workflow tool a model
calls, a map's own call, Try it and a pack's run never do (a model cannot grant it to itself or to another agent).

    Consent(names)          the run's own object, in memory only; `end()` when the run ends (runner_session does,
                            in a finally): never written to config, settings, an agent's or a workflow's file, the
                            session's saved state, or any log that is read back as a setting
    Grant                   what ONE child of a consented agent holds (`child._run_consent`, set when the step runner
                            starts it): a helper that child starts is a new session and holds none
    lift(session, name, tool_input, tool, decision) -> Decision
                            the ONLY thing consent changes: the person's own answer, given before the run, to the ask a
                            command of that agent raises in it. Applied to the ENGINE's decision only
                            (agent/policy_gate.py `_engine`), so a pack's verdict and the person's PreToolUse hook act on
                            its answer as on any allowed call: their deny or ask still refuses the command. A COMMAND
                            call (Bash, PowerShell) whose decision is an ask MADE BY A PERMISSION MODE (the agent's
                            careful mode or the session's own, whichever the child runs at: `Decision.mode_ask`, no rule
                            matched) is allowed, whatever the session's mode is -- the ask for a line that reads
                            outside the working folders (3.6.0.48, `read_outside`) like any other: a consented agent
                            can run any program, and a program reads any file. Anything else comes back unchanged: a
                            deny rule, an explicit ask rule (asked, so in a run refused), a Read/Edit path rule a command
                            reaches, plan mode (a deny of its own), a call sent to the background (its shell would
                            outlive the call, and the run), a change (Edit/Write) of an agent that asks before changes,
                            a tool the agent does not have (never reaches here). No wider mode is ever given. A call it
                            let through is counted (`Grant.count`) by agent/loop.py when nothing on top refused it.
    problems(names, wf, agents) -> [line]   a name not of this workflow, or an agent with no command tool
    line(consented, asking, mode) -> str    the one plain line said before the first step
"""

from __future__ import annotations

import threading
from typing import Optional

from halo_harness.crew.formats import agents_of

COMMAND_TOOLS = ("Bash", "PowerShell")


class Consent:
    def __init__(self, names=()) -> None:
        self.names = tuple(dict.fromkeys(str(n).strip() for n in names or () if str(n).strip()))
        self._live = True
        self._lock = threading.Lock()

    def live(self) -> bool:
        return self._live

    def end(self) -> None:
        self._live = False

    def grant(self, agent: str) -> "Optional[Grant]":
        return Grant(self, agent) if self._live and agent in self.names else None


class Grant:
    def __init__(self, consent: Consent, agent: str) -> None:
        self.consent, self.agent, self.used = consent, agent, 0

    def live(self) -> bool:
        return self.consent.live()

    def count(self) -> None:
        with self.consent._lock:  # noqa: SLF001
            self.used += 1


def lift(session, name: str, tool_input, tool, decision):
    grant = getattr(session, "_run_consent", None)
    if (grant is None or not grant.live() or name not in COMMAND_TOOLS or not getattr(decision, "mode_ask", False)
            or getattr(decision, "matched_rule", None) is not None
            or (isinstance(tool_input, dict) and tool_input.get("run_in_background"))):  # R2-S1: nothing that outlives the run
        return decision
    if _writes_where_an_ask_rule_points(session, name, tool_input):
        return decision
    # 3.6.0.48: a line that reads outside the working folders (the mode's `read_outside` ask, Q12) is lifted like
    # every other ask a mode makes for a command. The join first left it unlifted; replayed against the commands real
    # agents typed in kept runs that refused loops over the folder's own files, scratch files in the temp folder and
    # every relative read after the shell had been moved, and a met run ended "not a success" on one such refusal.
    # A consented agent can run any program, and a program reads any file: leaving the plain read unlifted held
    # nothing back (tests/test_security_round8r_consent.py).
    from halo_harness.permissions import Decision
    return Decision("allow", f"you let {grant.agent} run commands without asking, for this run only", source="consent")


def _writes_where_an_ask_rule_points(session, name: str, tool_input) -> bool:
    """True when the command writes to a path one of the person's own ASK rules for Edit names (`echo x >
    secret/k` under `ask Edit(secret/**)`): the engine checks a command's write targets against deny rules only, so
    no rule has matched and the ask reads as the mode's. Consent lifts nothing then: the rule is the person's, and it
    asks (found by the reviewer of 3.6.0.32). Cannot tell: True (nothing is lifted)."""
    engine = getattr(session, "permission_engine", None)
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if engine is None or not isinstance(command, str):
        return True
    try:
        if name == "Bash":
            return engine._bash_write_deny_hit(command, action="ask") is not None  # noqa: SLF001
        from halo_harness import permissions_ps
        return permissions_ps.write_hit(engine, command, action="ask") is not None
    except Exception:
        return True


def has_commands(raw: dict) -> bool:
    from halo_harness.crew.spec import tools_of
    return any(t in COMMAND_TOOLS for t in tools_of(raw)[0])


NO_NAMES = "it names no agent (name them, comma-separated: --allow-commands coder,tester)"


def session_problems(name: str, names, cwd) -> "list[str]":
    """A session's own `--workflow-allow-commands` (crew/flow_run.py): the names checked as `halo workflows run` checks
    them, against the workflow the session would run; [] when it has no such workflow (the run says so itself)."""
    from halo_harness.crew import flow_door, store
    wf = flow_door.named(name, cwd)
    if wf is None:
        return []
    wf = store.clean(wf)
    mine = set(agents_of(wf))  # P8: the agent a check is asked of too
    return problems(names, wf, {n: store.clean(store.load("agent", n, cwd=cwd) or {}) for n in mine})


def problems(names, wf: dict, agents: dict) -> "list[str]":
    """The lines for names that cannot have consent in a run of `wf` (`agents`: {name: its file}); [] when all can."""
    mine = agents_of(wf)  # P8: the agent a check is asked of too
    out = []
    for n in names:
        if n not in mine:
            out.append(f"{n} is not an agent of the workflow {wf.get('name')} (its agents: {', '.join(dict.fromkeys(mine)) or 'none'})")
        elif not has_commands(agents.get(n) or {}):
            out.append(f"{n} has no command tool (its uses has no bash), so there is nothing to allow")
    return out


def given(raw) -> "Optional[list[str]]":
    """A door's option as it was given: None when it was not given at all, else its names ([] when it names none:
    an error the run reports, R2-S2)."""
    return None if raw is None else split(raw)


def split(text) -> "list[str]":
    if isinstance(text, (list, tuple)):
        return [str(t).strip() for t in text if str(t).strip()]
    return [t.strip() for t in str(text or "").split(",") if t.strip()]


def _and(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def asking(wf: dict, agents: dict, session_mode: str, consented) -> "list[str]":
    """The workflow's agents whose asks will be refused in this run (nobody can answer them): an agent whose careful
    mode (under the session's) asks, unless consent lifts all it asks (a consented agent that asks before changes
    still asks before them)."""
    from halo_harness.crew.spec import MODES
    from halo_harness.perm_clamp import clamp
    out = []
    for n in agents_of(wf):  # P8: the agent a check is asked of too
        mode = clamp(MODES.get((agents.get(n) or {}).get("careful"), "default"), session_mode or "default")
        if mode not in ("default", "acceptEdits"):
            continue
        if n in consented and mode == "acceptEdits":
            continue
        out.append(f"{n} (before changes)" if n in consented else n)
    return out


# a session's mode whose refusal of a command is no ask: consent lifts nothing there, but (3.6.0.48) the one ask plan
# makes for a command, the ask about a Bash line that only reads outside the working folders
REFUSING_MODES = ("plan", "dontAsk")


def line(consented, asks, session_mode: str = "") -> str:
    """The one plain line before the first step: who has consent for this run, whose asks will be refused; in a session
    whose own mode refuses commands (plan, dontAsk), that consent takes no effect (R2-M4). 3.6.0.48: plan asks about
    one kind of command now (a Bash command that only reads outside the working folders: `read_outside` in the mode
    table) and `lift` answers that ask like any other, so at plan the line says that; "none takes effect" stood above
    a step that counted a command under consent."""
    consented, asks = list(consented or ()), list(asks or ())
    if consented and session_mode == "plan":
        return (f"Consent for this run: in your session's mode (plan) {_and(consented)} may run one kind of command "
                "without asking, a Bash command that only reads outside the working folders: plan never asks about "
                "another command that consent could answer, and consent answers only a mode's ask (a Bash command "
                "that only reads, in the working folders, needs no consent in any mode).")
    if consented and session_mode in REFUSING_MODES:
        return (f"Consent for this run: none takes effect: your session's mode ({session_mode}) never asks about a "
                "command that consent could answer, and consent answers only a mode's ask (a Bash command that only "
                "reads, in the working folders, needs no consent in any mode).")
    if not consented and not asks:
        return ""
    head = (f"Consent for this run: {_and(consented)} may run commands without asking." if consented
            else "Consent for this run: none.")
    return head + (f" Asks of {_and(asks)} will be refused: nobody can answer them during a run." if asks else "")
