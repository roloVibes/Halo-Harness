"""halo_harness.agent.helper_contract -- optional contract fields on a hand-off (Halo 3.6.0.37 P7).

The Agent tool's `files`, `acceptance`, `max_turns` and `max_minutes` are the hand-out tool's own fields
(guest/tools.py), with its caps (imported from guest/hand_out.py); `test` is a command Halo runs after the hand-back.

* A value that is wrong is left out with ONE line for main (`[Halo ran this helper without ...]`, first inside
  `<task_result>`); the helper runs. Lists longer than their cap are cut to it, numbers are clamped (C7-5; a
  string of digits is read as its number);
  `max_minutes` is never above `agents.max_minutes` (agent/helper_clock.py).
* The helper is told its contract only when a field was sent: CONTRACT_BLOCK's lines after its prompt (the hand-out's
  own sentences plus TEST_SAYS and LIMITS_SAY). A call with none of the fields runs as before, byte for byte.
* `test` is decided EXACTLY as a Bash call of that helper (orchestra/test_decide.decide_with with the helper's own
  permission engine and hooks: the pack policies, the rules and mode, PreToolUse, PermissionRequest). Allow: it runs
  through the helper's Bash tool in the helper's folder with its abort, at most CHECK_TIMEOUT_MS, PostToolUse fired;
  ask or deny: it is not run and no card is shown. Its exit code and a short tail go into the helper's evidence.json
  (`test_run`); only the exit code goes into Halo's record line (outcomes/handback_line.py); the output never
  reaches main.
* `acceptance`: the helper's own answers (guest/hand_out.answers) are counted into `own_answers`; said as its
  answers, never as checked.

Used by every way a helper is started (agent/helper_retry.run): foreground, background, a resume, each child of a
`count` (a `batch` item does not take them; on a map chain only the first hop gets them, crew/map_run.py).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from halo_harness.guest import hand_out as H
from halo_harness.tools.bash import DEFAULT_TIMEOUT_MS

log = logging.getLogger("bridge")

TEST_CHARS = 2000  # a longer command is left out, never cut (a cut command is another command)
CHECK_TIMEOUT_MS = DEFAULT_TIMEOUT_MS  # 120 s, a Bash call's own default
LINE_CAP = 600
TEST_SAYS = "When you hand back, Halo runs this command in your folder and reports its exit code: `{command}`"
LIMITS_SAY = "Your limits: at most {what}."
LEFT_OUT = "[Halo ran this helper without {fields}]"
STARTED_NOTES = ("[command aborted]", "[command timed out")  # tools/bash.py's notes of a command it had started


@dataclass
class Contract:
    files: list = field(default_factory=list)
    acceptance: list = field(default_factory=list)
    test: str = ""
    max_turns: Optional[int] = None
    max_minutes: Optional[int] = None
    left_out: list = field(default_factory=list)  # ["max_turns (not a whole number)", ...]

    @property
    def given(self) -> bool:
        return bool(self.files or self.acceptance or self.test or self.max_turns or self.max_minutes)

    def lines(self) -> list:
        """Halo's line for main about the fields it left out (none: [])."""
        if not self.left_out:
            return []
        out = LEFT_OUT.format(fields=", ".join(self.left_out))
        return [out if len(out) <= LINE_CAP else out[:LINE_CAP - 4] + "...]"]

    def prompt(self, text: str) -> str:
        """`text` with the contract after it; `text` itself when no field was sent."""
        if not self.given:
            return text
        lines = []
        if self.files:
            lines += [H.FILES_HEAD] + [f"- {f}" for f in self.files]
        if self.acceptance:
            lines += [H.CHECKS_HEAD] + [f"{i}. {c}" for i, c in enumerate(self.acceptance, 1)]
            lines += [H.ANSWER_HOW, H.ANSWER_SHAPE]
        if self.test:
            lines.append(TEST_SAYS.format(command=self.test))
        limits = [f"{self.max_turns} model call{'' if self.max_turns == 1 else 's'}"] if self.max_turns else []
        if self.max_minutes:
            from halo_harness.agent.helper_clock import minutes_words
            limits.append(minutes_words(self.max_minutes))
        if limits:
            lines.append(LIMITS_SAY.format(what=" and ".join(limits)))
        return f"{text}\n\n" + "\n".join(lines)

    def apply(self, child) -> None:
        """The turn limit on the helper (never above a limit it already has)."""
        if self.max_turns:
            have = getattr(child, "max_turns", None)
            child.max_turns = min(have, self.max_turns) if isinstance(have, int) and have > 0 else self.max_turns

    def after(self, child, agent_id: str, *, stopped: bool = False) -> dict:
        """After the helper's last run: the command run (or not) and its own answers, for its evidence.json. A helper
        that was `stopped` (Esc, the session's abort, TaskStop, a stop from Studio): the command is neither decided
        nor started and no hook is asked (`decided: "stopped"`)."""
        out: dict = {}
        if self.test:
            out["test_run"] = (dict(_record(self.test), decided="stopped") if stopped
                               else run_check(child, self.test, agent_id=agent_id))
        if self.acceptance:
            from halo_harness.agent.subagent import _final_text_from_log
            said = [a["answer"] for a in H.answers(_final_text_from_log(child), self.acceptance)]
            out["own_answers"] = {"asked": len(self.acceptance), "yes": sum(a.startswith("yes") for a in said),
                                  "no": sum(a.startswith("no:") for a in said)}
        return out


NONE = Contract()


def _strs(value, most: int, each: int) -> "Optional[list]":
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        return None
    return [" ".join(x.split())[:each] for x in value if x.strip()][:most]


def _int(value, cap: int) -> "Optional[int]":
    if isinstance(value, str) and re.fullmatch(r"\s*[0-9]+\s*", value):  # a number sent as a string of digits
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return max(1, min(cap, int(value)))


def of(tool_input) -> Contract:
    """The contract of one Agent call (NONE when it sent none of the fields)."""
    args = tool_input if isinstance(tool_input, dict) else {}
    c = Contract()
    for key, most, each, words in (("files", H.FILES, H.FILE_CHARS, "a list of paths"),
                                   ("acceptance", H.CHECKS, H.CHECK_CHARS, "a list of checks")):
        if args.get(key) is not None:
            got = _strs(args[key], most, each)
            if got is None:
                c.left_out.append(f"{key} (not {words})")
            else:
                setattr(c, key, got)
    test = args.get("test")
    if test is not None:
        if not isinstance(test, str):
            c.left_out.append("test (not a command)")
        elif len(test.strip()) > TEST_CHARS:
            c.left_out.append(f"test (longer than {TEST_CHARS:,} characters)")
        else:
            c.test = test.strip()
    for key, cap in (("max_turns", H.TURNS_CAP), ("max_minutes", H.MINUTES_CAP)):
        if args.get(key) is not None:
            got = _int(args[key], cap)
            if got is None:
                c.left_out.append(f"{key} (not a whole number)")
            else:
                setattr(c, key, got)
    if c.max_minutes:
        from halo_harness.agent.helper_clock import limit_minutes
        setting = limit_minutes()
        c.max_minutes = min(c.max_minutes, setting) if setting > 0 else c.max_minutes
    return c if (c.given or c.left_out) else NONE


def _record(command: str) -> dict:
    return {"command": command, "decided": "none", "why": "", "exit": None, "ran_past_s": None, "tail": "",
            "started": False}


def run_check(child, command: str, *, agent_id: str) -> dict:
    """`command` as a Bash call of `child`: decided by its own engine and hooks, run only on an allow."""
    from halo_harness.agent import policy_gate as G
    from halo_harness.orchestra.test_decide import decide_with
    from halo_harness.outcomes.evidence import exit_of, tail_of
    rec = _record(command)
    registry = getattr(child, "tool_registry", None)
    tool = registry.get("Bash") if registry is not None else None
    if tool is None:  # the helper has no Bash tool: it could not run the command itself either
        return rec
    tool_use_id = f"halo-check-{agent_id}"
    engine = child.permission_engine
    mode = str(getattr(engine, "mode", "default") or "default")
    try:
        action, why = decide_with(command, cwd=child.cwd, engine=engine, hooks=getattr(child, "hook_runner", None),
                                  mode=mode, session=child, sid=G._sid(child), agent=G.agent_of(child),
                                  tool_use_id=tool_use_id, tool=tool)
    except Exception as e:  # nothing decided it, so it does not run
        action, why = "deny", f"the rules did not read ({type(e).__name__}: {e})"
    rec.update(decided=action, why=str(why or ""))
    if action != "allow":
        return rec
    from halo_harness.hooks import env_file_path
    from halo_harness.tools.base import ToolContext
    from halo_harness.tools.halo_secrets import hidden_text  # 3.6.0.48: this call does not pass the tool registry
    tool_input = {"command": command, "timeout": CHECK_TIMEOUT_MS}
    ctx = ToolContext(cwd=Path(child.cwd), abort=child.abort, bash_state={}, env=getattr(child, "tool_env", None),
                      tool_use_id=tool_use_id, env_file=env_file_path(child.log.session_id))
    try:
        tr = tool.run(tool_input, ctx)
    except Exception as e:
        log.debug("the contract's command could not run", exc_info=True)
        rec.update(started=False, tail=hidden_text(f"{type(e).__name__}: {e}")[:H.CHECK_CHARS])
        return rec
    text = tr.content if isinstance(tr.content, str) else str(tr.content)
    rec.update(exit=exit_of({"text": text, "done": True, "is_error": tr.is_error}), tail=tail_of(hidden_text(text)))
    # an error result without the Bash tool's note of a started command (aborted, timed out) and without an exit code
    # is a command it never launched (no shell found, a launch error): "Halo ran" is never said of it
    rec["started"] = (not tr.is_error or rec["exit"] is not None or any(n in text for n in STARTED_NOTES))
    if "[command timed out" in text:
        rec["ran_past_s"] = CHECK_TIMEOUT_MS // 1000
    try:
        child._apply_post_tool_use_hooks("Bash", tool_use_id, tool_input, tr)
    except Exception:
        log.debug("PostToolUse for the contract's command failed", exc_info=True)
    return rec
