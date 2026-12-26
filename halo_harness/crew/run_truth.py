"""halo_harness.crew.run_truth -- what a workflow run says about itself: three things apart (Halo 3.6.0.32 R, the
owner's priority 1; docs/STUDIO-workflows.md "How a run ended, and whether it did the task").

    lifecycle     how the execution ended: the runner's `state` (done | failed | capped | stopped; other code reads
                  them). `done` means only "every step ran to its end" and a person reads exactly that (LIFE).
    outcome       whether the task was done, per step and for the run: met | not met | not known | no check (OUTCOMES).
    verification  how the outcome is known (VERIFICATIONS, the owner's five words and none): a workflow today has only
                  `self-reported` (the step's own agent answered its check); the other four are named, never made here.

With them, FACTS read from each child's own record (its session log, `permission_denials` when the log cannot be read),
never from an agent's words: the commands that ran to their end in the round that decided each step (its last round),
and every refused call -- `recovered` ONLY when the refused thing later happened in its step: a call of the same kind (a
command for a command, a change for a change) ran to its end after it, by the same agent in the same round or by any
agent of the step in a later round (its check included); else `blocking`. A later round that ran nothing of that kind
recovers nothing, and neither does a read-only command (one the engine runs in every mode: `git status` after refused
tests is not the tests). A command sent to the background only started: it is not one that ran to its end.

NOTHING IS CALLED RECOVERED IN A RUN THAT DID NOT DO ITS TASK (3.6.0.44, `finish`): in a run whose task is not met or
not known, every refused call is listed `blocking`. "Recovered" says a refusal did not stand in the way; with the task
not shown done Halo cannot say that. Each step's outcome is decided first, by the rule above; the listing follows the
run's outcome and changes no outcome, no success and no exit code (such a run is not a success and exits 2 either
way). A real run on 3.6.0.43's tag whose checks could not run listed 45 refused commands blocking and two refused
Globs recovered, because another Glob ran later in the step.

A CHECK THAT COULD NOT RUN (3.6.0.33 O1, the owner: "When required verification cannot run, the task outcome is unknown
unless other sufficient evidence establishes it. A permission denial alone does not prove the implementation failed."):
a step whose check was answered yes or no leaves the task `not known` (how it is known: `none`) when BOTH hold (3.6.0.33
R-M2 with R-S1, replacing O1's rule of the deciding round only): (a) the agent that answered the check has at least one
refused command that is `blocking` anywhere in the step (any round), and (b) no command of that agent that is not
read-only ran to its end in the round that decided the step. Its record keeps why (`unchecked`: that agent, its answer,
how many of its refused commands the step has: in a run with such a step every refusal is listed blocking, `finish`).
A yes given so is not `met`, a no given so is not `not met`.
The "other sufficient evidence" (criterion R6) is a command of that agent that ran to its end in the deciding round:
then the answer stands (`met` or `not met`) and the refusal stays listed as blocking (a met run then exits 3). A refused
change never does this (a change is not a check). Halo counts kinds, not commands: any command of that agent that ran
to its end counts, whether or not it was the check's own command.

A run is a success ONLY when it ran to its end, its outcome is met or no check, and no blocking refusal stands (the
owner: "Determine success from satisfied acceptance criteria, required verification and unresolved blocking
failures"). `halo workflows run` exits with `exit_code`; EXIT_MEANINGS says what each code means, in the words every
surface uses (`words`: how it ended · task: <outcome> · verified: <how that is known> · a success | not a success).
"""

from __future__ import annotations

import json
from pathlib import Path

OUTCOMES = ("met", "not met", "not known", "no check")
VERIFICATIONS = ("self-reported", "separate execution", "cross-model", "mechanical", "human", "none")
COMMAND_TOOLS = ("Bash", "PowerShell")
CHANGE_TOOLS = ("Edit", "Write", "NotebookEdit", "MultiEdit")
LIFE = {"done": "ran to its end", "failed": "failed", "capped": "stopped at a cap", "stopped": "stopped by you",
        "skipped": "skipped", "running": "running"}
ASKED_NOBODY = "nobody could be asked"
BY_A_RULE = "a rule refuses it"
BY_THE_MODE = "your session's mode refuses it"  # plan mode's ban, dontAsk's deny: no rule of the person's matched
BY_A_HOOK = "a hook refuses it"  # the person's PreToolUse hook
SHOWN = 3  # refused calls listed under a step; the rest are counted


def kind_of(tool: str) -> str:
    return "command" if tool in COMMAND_TOOLS else "change" if tool in CHANGE_TOOLS else str(tool or "?")


def why_of(text: str, by: str = "") -> str:
    """Why a call was refused: nobody could be asked (an ask in a run), else by the decision's source (`by`, the
    child's record: `denied_by`): the session's mode, a hook, or a rule (a rule's layer, a pack's policy)."""
    t = str(text or "")
    if "interactive approval" in t or "no interactive prompt" in t:
        return ASKED_NOBODY
    return BY_THE_MODE if by == "mode" else BY_A_HOOK if by == "hook" else BY_A_RULE


def _text(content) -> str:
    if isinstance(content, list):
        return " ".join(str(b.get("text") or "") for b in content if isinstance(b, dict))
    return str(content or "")


def facts_from_log(path) -> "list | None":
    """[{kind, tool, ran, why}] in the order the child's calls ended, from its session log; None when it cannot be
    read. A call ran to its end when the tool itself ran (its result carries `ms`, set only by the tool registry's
    dispatch); it was refused when its result is a permission denial (`error_class` denied_by_rule)."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except (OSError, TypeError, ValueError):
        return None
    out, inputs = [], {}
    for ln in lines:
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("type") == "assistant" and isinstance(row.get("content"), list):
            inputs.update({b.get("id"): b.get("input") for b in row["content"]
                           if isinstance(b, dict) and b.get("type") == "tool_use"})
        if not isinstance(row, dict) or row.get("type") != "tool_result" or not row.get("tool"):
            continue
        tool = str(row["tool"])
        given = inputs.get(row.get("tool_use_id"))
        given = given if isinstance(given, dict) else {}
        if row.get("error_class") == "denied_by_rule":
            out.append({"kind": kind_of(tool), "tool": tool, "ran": False,
                        "why": why_of(_text(row.get("content")), str(row.get("denied_by") or ""))})
        elif row.get("ms") is not None and not (tool in COMMAND_TOOLS and given.get("run_in_background")):
            # a call sent to the background only started its shell: not a command that ran to its end
            fact = {"kind": kind_of(tool), "tool": tool, "ran": True, "why": ""}
            if tool == "Bash" and _reads_only(given.get("command")):
                fact["ro"] = True  # runs in every mode: never the refused thing happening (settle)
            if tool == "TaskStop" and row.get("is_error"):
                # 3.6.0.43: a TaskStop the tool answered with its own error stopped nothing (one that names nothing
                # running now runs in a run: agent/policy_gate.py), so it is never a refused stop happening (settle)
                fact["ro"] = True
            out.append(fact)
    return out


def _reads_only(command) -> bool:
    """A Bash command the permission engine runs in every mode (its mode table's read-only category)."""
    from halo_harness.permissions import _bash_command_all_segments_readonly
    return isinstance(command, str) and bool(command.strip()) and _bash_command_all_segments_readonly(command)


def facts_from_denials(denials) -> list:
    """The child's `permission_denials` when its log could not be read: refused calls only, in their order."""
    return [{"kind": kind_of(str(d.get("tool_name") or "")), "tool": str(d.get("tool_name") or "?"), "ran": False,
             "why": why_of(str(d.get("reason") or ""))} for d in denials or [] if isinstance(d, dict)]


def settle(rec: dict, rounds: dict, verdict, has_check: bool) -> None:
    """A step's three things and its facts, into its record. `rounds` = {round: [(agent, Call), ...]} in call order
    (the step's calls, then its check); `verdict` = met / not met / not known once its last check was asked, else None."""
    rec["outcome"] = (verdict or "not known") if has_check else "no check"
    rec["verification"] = "self-reported" if rec["outcome"] in ("met", "not met") else "none"
    last = max(rounds) if rounds else 0
    refused: list = []
    ran_in = {rnd: {e["kind"] for _a, c in rounds[rnd] for e in getattr(c, "facts", None) or [] if e["ran"] and not e.get("ro")}
              for rnd in rounds}
    for rnd in sorted(rounds):
        by_agent: dict = {}
        for agent, call in rounds[rnd]:
            by_agent.setdefault(agent, []).extend(getattr(call, "facts", None) or [])
        for agent, events in by_agent.items():
            for j, e in enumerate(events):
                if e["ran"]:
                    continue
                # recovered ONLY when the refused thing later happened in this step: a call of its kind ran to its end
                # after it (the same agent, same round: parallel agents have no order) or in any later round; a
                # command that runs in every mode (read-only) never counts as the refused thing happening. A command
                # after a refused CHANGE recovers nothing either: Halo cannot know the command made that change (a
                # real run showed a false success when it counted: three edits refused, one command, "yes", no file
                # changed)
                later = (any(x["ran"] and not x.get("ro") and x["kind"] == e["kind"] for x in events[j + 1:])
                         or any(e["kind"] in ran_in[r] for r in rounds if r > rnd))
                refused.append({"round": rnd, "agent": agent, "tool": e["tool"], "why": e["why"],
                                "kind": "recovered" if later else "blocking"})
    calls = rounds.get(last) or []
    rec["commands"] = sum(1 for _a, c in calls for e in getattr(c, "facts", None) or [] if e["ran"] and e["kind"] == "command")
    rec["consented"] = sum(int(getattr(c, "consented", 0) or 0) for _a, c in calls)
    rec["refused"] = refused
    rec.pop("unchecked", None)
    rec.pop("work_by", None)
    if has_check and verdict is not None and calls:  # the check was asked: it is the last call of the deciding round
        asked, got = calls[-1]
        rec["checked_by"] = {"agent": asked, "model": str(getattr(got, "model", "") or "")}
        # 3.6.0.43: whose work that check was asked about (the deciding round's step calls), each on its call's model
        rec["work_by"] = [{"agent": a, "model": str(getattr(c, "model", "") or "")} for a, c in calls[:-1]]
        # R-M2 + R-S1: its blocking refused commands anywhere in the step, and none of its own commands (not read-only)
        # ran to its end in the deciding round
        n = sum(1 for d in refused if d["agent"] == asked and d["kind"] == "blocking" and kind_of(d["tool"]) == "command")
        ran_own = any(e["ran"] and not e.get("ro") and e["kind"] == "command"
                      for a, c in calls if a == asked for e in getattr(c, "facts", None) or [])
        if n and not ran_own and verdict in ("met", "not met"):  # its check could not run; the answer stays as given
            rec["outcome"], rec["verification"] = "not known", "none"
            rec["unchecked"] = {"agent": asked, "answer": "yes" if verdict == "met" else "no", "refused": n}


def run_outcome(outcomes: list) -> str:
    if "not met" in outcomes:
        return "not met"
    if "not known" in outcomes:
        return "not known"
    return "met" if "met" in outcomes else "no check"


def finish(res, steps: list) -> list:
    """The run's three things from its steps (a step never reached that has a check is `not known`), and success.
    3.6.0.44: in a run whose task is not met or not known no refusal is called recovered (`_none_recovered`); returns
    the steps whose record that changed, for their frames to be sent again (crew/runner.py _close)."""
    for s in res.steps:
        if "outcome" not in s:  # skipped, or a step the run never settled: no check of it was asked
            s.update(outcome="no check", verification="none", commands=0, consented=0, refused=[])
    outs = [s["outcome"] for s in res.steps] + ["not known" for st in steps[len(res.steps):]
                                                 if isinstance(st, dict) and isinstance(st.get("repeat"), dict)]
    res.outcome = run_outcome(outs)
    changed = [s for s in res.steps if _none_recovered(s)] if res.outcome in ("not met", "not known") else []
    # R-S2: how the run's outcome is known follows that outcome: none when it is not known or has no check
    res.verification = "self-reported" if res.outcome in ("met", "not met") else "none"
    res.refused = [{"n": s["n"], **d} for s in res.steps for d in s["refused"]]
    res.commands = sum(int(s["commands"]) for s in res.steps)
    res.success = (res.state == "done" and res.outcome in ("met", "no check")
                   and not any(d["kind"] == "blocking" for d in res.refused))
    return changed


def _none_recovered(s: dict) -> bool:
    """3.6.0.44, a step of a run whose task is not met or not known: each of its refused calls is listed blocking, and
    a check that could not run counts every refused command of the agent that answered it (they are all blocking
    now). The step's outcome stays as `settle` decided it. True when the step's record changed."""
    rows = [d for d in s.get("refused") or [] if isinstance(d, dict)]
    changed = any(d.get("kind") != "blocking" for d in rows)
    if changed:  # new rows, never the old ones changed in place: a frame already sent holds those (crew/runner.py)
        s["refused"] = rows = [{**d, "kind": "blocking"} for d in rows]
    un = s.get("unchecked")
    if isinstance(un, dict):
        n = sum(1 for d in rows if d.get("agent") == un.get("agent") and kind_of(str(d.get("tool") or "")) == "command")
        if n and n != un.get("refused"):
            s["unchecked"], changed = {**un, "refused": n}, True
    return changed


def stopped_words(recs, wf_steps) -> str:
    """R-S3: THE end words of a run stopped before its end, from the facts the runner uses (`finish`): a step that
    settled keeps its outcome; a skipped step has no check; the step under way and every step not reached count `not
    known` only when they have a check, else `no check`. `recs` = the steps' records (n, state, outcome, unchecked...),
    `wf_steps` = the workflow's own steps. `halo workflows try` and the Try it record say these."""
    by_n = {int(s.get("n") or 0): s for s in recs or [] if isinstance(s, dict)}
    wf = [st for st in wf_steps or [] if isinstance(st, dict)]
    outs, unchecked = [], []
    for i in range(1, (max([len(wf), *by_n], default=0) or 1) + 1):
        s = by_n.get(i) or {}
        check = isinstance(wf[i - 1].get("repeat"), dict) if i <= len(wf) else True  # no file: say no more than not known
        out = s.get("outcome") or ("no check" if s.get("state") == "skipped" or not check else "not known")
        outs.append(str(out))
        if s.get("unchecked"):
            unchecked.append(s["unchecked"])
    outcome = run_outcome(outs)
    return end_words("stopped", outcome, "self-reported" if outcome in ("met", "not met") else "none", False, unchecked)


def exit_code(res) -> int:
    if res.success:
        return 0
    if res.state != "done":
        return 1
    return 2 if res.outcome in ("not met", "not known") else 3


# O3: what each exit code of `halo workflows run` means, written ONCE here (workflows_cli.EXIT_CODES is made from it;
# docs/COMMANDS-workflows.md and docs/STUDIO-workflows.md carry the same sentences, tests/test_step_runner.py proves it)
EXIT_MEANINGS = (
    (0, "a success: it ran to its end, its task was met or it has no check, and no refused call blocked a step"),
    (1, "it did not run to its end (it failed, stopped at a cap or was stopped by you), or it could not start"),
    (2, "it ran to its end and its task was not met or is not known; a check that could not run (the commands of the "
        "agent that answered it were refused) leaves the task not known, so it gives 2"),
    (3, "it ran to its end and its task was met or it has no check, but a refused call blocked a step"),
)
# R-S4: the one code Halo's own start-up gives before the command is reached (cli.py main: state_home.problem)
EXIT_BEFORE = ("Halo's own errors also exit 2, each with one line and without a run's end words: before the command is "
               "reached, when Halo's own folder cannot be read, written or made (no run existed then); and while a "
               "command runs, when a file of Halo's own cannot be read or written or a setting cannot be saved. A run "
               "that ran to its end always prints its end words as its last line.")
EXIT_CODES = "exit codes: " + "; ".join(f"{c} {m}" for c, m in EXIT_MEANINGS) + ". " + EXIT_BEFORE


# -- the words a person reads ---------------------------------------------------------------------------------------

def verdict(res) -> str:
    return "a success" if res.success else "not a success"


def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


COULD_NOT_RUN = "a check could not run"


def known_words(verification: str, unchecked) -> str:
    """How the RUN's outcome is known, in words that never read as if something was checked when nothing could be
    (O1). 3.6.0.44: a class, with no count in it: `none (a check could not run)`, however many checks could not run
    and however many commands were refused. The three parts of a run's end are classes; two runs that ended the same
    way now read the same. Before, the words carried both counts (`2 checks could not run: 30 commands refused`), so
    two real runs of one scenario that differed only in how many commands their agents tried read differently. The
    counts stay where facts are: each such step's own line (`step_known`) and the receipt's facts line."""
    rows = [u for u in unchecked or [] if isinstance(u, dict)]
    return f"{verification or 'none'} ({COULD_NOT_RUN})" if rows else str(verification or "none")


def step_known(verification: str, unchecked: dict) -> str:
    """A STEP's own words when its check could not run: how many commands of the agent that answered it were refused
    (the words a step's line always had; Studio's step rows say the same, ui flows/runTruth.ts)."""
    cmds = _n(int((unchecked or {}).get("refused") or 0), "command refused", "commands refused")
    return f"{verification or 'none'} (its check could not run: {cmds})"


def end_words(state: str, outcome: str, verification: str, success: bool, unchecked=()) -> str:
    """O2: THE words of a run's end, wherever it is shown: how it ended · task: <outcome> · verified: <how that is
    known> · a success | not a success. Every surface takes them from here (the frames and records carry them)."""
    return (f"{LIFE.get(state, state)} · task: {outcome} · verified: {known_words(verification, unchecked)} · "
            f"{'a success' if success else 'not a success'}")


def words(res) -> str:
    return end_words(res.state, res.outcome, res.verification, res.success,
                     [s["unchecked"] for s in res.steps if s.get("unchecked")])


def head(name: str, res) -> str:
    """The receipt's first line: the three things apart, the verdict, the cost, the one line."""
    return f"crew workflow {name} · ran on the step runner · {words(res)} · ${res.cost_usd:.4f} -- {res.line}"


def last_line(res) -> str:
    """The last line `halo workflows run` prints: the same words, and the exit code they give."""
    return f"{words(res)} · exit {exit_code(res)}"


def models_line(res) -> str:
    """O4: one plain line when every agent of the run ran on one model. 3.6.0.43: when they ran on more than one, one
    plain line naming each check answered yes or no as an assessment by the agent that gave it, on the model its step
    line names (crew/runner.py receipt); '' when no check was answered, or no model is known."""
    models = [m for m in getattr(res, "models", None) or [] if m]
    if len(models) == 1:
        return (f"every agent of this run ran on {models[0]}: each check's answer is an assessment by an agent on that "
                "model, not independent evidence")
    named = []
    for s in getattr(res, "steps", None) or []:
        by = (s.get("checked_by") or {}) if isinstance(s, dict) else {}
        if by.get("agent") and answered(s):
            named.append(f"step {s.get('n')}: {by['agent']}" + (f" on {by['model']}" if by.get("model") else ""))
    if len(models) < 2 or not named:
        return ""
    return (f"the agents of this run ran on {len(models)} models: each check's answer is an assessment by the agent "
            f"that gave it ({'; '.join(named)})")


def answered(s: dict) -> bool:
    """A step's check was answered yes or no: its task met or not met, or a yes or no given whose check could not run
    (`unchecked`: the task not known, the answer still the agent's)."""
    return s.get("outcome") in ("met", "not met") or bool(s.get("unchecked"))


def _listed(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def checked_work(s: dict) -> str:
    """3.6.0.43: the step line's words after who answered its check on which model (crew/runner.py receipt), for a
    check answered yes or no (`answered`): that agent checked its own work when it did the step's work itself, and it
    ran on the same model as the step's agents whose work it checked. '' for neither, for a check not answered yes or no
    (its call failed, or its reply was neither: there is no answer to say it of), or nothing known of the work."""
    by = s.get("checked_by") or {}
    agent, model = str(by.get("agent") or ""), str(by.get("model") or "")
    if not agent or not answered(s):
        return ""
    work = [w for w in s.get("work_by") or [] if isinstance(w, dict)]
    own = any(w.get("agent") == agent for w in work)
    same = list(dict.fromkeys(str(w.get("agent")) for w in work
                              if w.get("agent") and w.get("agent") != agent and model and w.get("model") == model))
    if not (own or same):
        return ""
    if not same:
        return f"{agent} checked its own work"
    told = f"ran on the same model as {_listed(same)}, whose work it checked"
    return f"{agent} checked its own work and {told}" if own else f"{agent} {told}"


def _refused_words(rows: list) -> str:
    b = sum(1 for d in rows if d["kind"] == "blocking")
    return f"refused: {len(rows)} ({b} blocking, {len(rows) - b} recovered)"


def facts_line(res) -> str:
    """The receipt's second line: what ran and what was refused, as facts."""
    bits = [f"commands that ran: {res.commands}"]
    if res.refused:
        bits.append(_refused_words(res.refused))
    return " · ".join(bits)


def step_bits(s: dict) -> "list[str]":
    """A step line's task, facts and refused words (crew/runner.py receipt)."""
    out = s.get("outcome") or "no check"
    task = f"task: {out}" + (f", {s.get('verification')}" if out in ("met", "not met") else "")
    if s.get("unchecked"):  # O1: the step's own words say its check could not run
        task += f", {step_known(s.get('verification'), s['unchecked'])}"
    ran = f"commands that ran: {int(s.get('commands') or 0)}"
    if s.get("consented"):
        ran += f" ({int(s['consented'])} under consent)"
    bits = [task, ran]
    if s.get("refused"):
        bits.append(_refused_words(s["refused"]))
    return bits


def refused_lines(s: dict) -> "list[str]":
    rows = sorted(s.get("refused") or [], key=lambda d: d["kind"] != "blocking")  # blocking first
    out = [f"  refused ({d['kind']}): round {d['round']}, {d['agent']}, {d['tool']}: {d['why']}" for d in rows[:SHOWN]]
    if len(rows) > SHOWN:
        out.append(f"  and {len(rows) - SHOWN} more refused")
    return out


def try_line(rec: dict) -> str:
    """The Try it record's line for a run that ran to its end and is not a success (crew/trial_flow.py): the end
    frame's own words (O2), then how many refused calls blocked a step."""
    said = str(rec.get("words") or "") or end_words(
        str(rec.get("flow_state") or "done"), str(rec.get("outcome") or "not known"),
        str(rec.get("verification") or "none"), rec.get("success") is True,
        [s.get("unchecked") for s in rec.get("steps") or [] if isinstance(s, dict) and s.get("unchecked")])
    blocked = sum(1 for d in rec.get("refused") or [] if isinstance(d, dict) and d.get("kind") == "blocking")
    return said + (f"; {blocked} refused call(s) blocked a step" if blocked else "")
