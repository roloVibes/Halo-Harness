"""halo_harness.ollama_steward.hand_out_note -- Halo 3.6.0.38 (P4): the Steward's one line for ONE finished hand-out,
`server.steward_note` in halo_job_result (docs/GUEST.md "Hand-outs"). Client-independent: nothing of the guest is
imported here; guest/hand_out.Job calls it at a job's end. (The hub's newest Steward note, also called `steward_note`
in peers/ollama_share.py, is another thing.)

    events(rows) -> "the reply hit its budget in 1, ..." | ''   the job's own turn calls, in agent/postmortem's words
    rules_part(state_dir, rows, hosts) -> (ctx, findings, clause)   Halo's rules over these rows ALONE: no model, no
        network, no process, nothing written (rules.gather with lines=rows, events=[], no card, no catalog, no
        server; then rules.run_rules); clause: the most severe finding of the job's host and model, or why none
    ask(model, ctx, findings, caller, state_dir=) -> the first line of the model's note ('' = none); the Steward's
        existing guide and context format (agent_prompt), mode off; a proposals block in the answer is DROPPED
    live(...)          the call: agent.live_call with no armed pack policy warmed (no pack policy's process starts in
        the guest server; the session build's own short reads still run: git in the Halo home, the card's reader)
    note(calls, said, clause, tail, words) -> the line, at most STEWARD_NOTE_CHARS (the model's words cut first)

Nothing here writes: no steward.jsonl row, no profile change, no proposal landed. The model's call writes the one
traffic record every Steward call writes (`kind: small`, `by: steward`) and the host's governor state every call
updates; the transcript its bare session starts is removed when the call ends (agent._drop_transcript).
"""

from __future__ import annotations

from typing import Callable, Optional

STEWARD_NOTE_CHARS = 300  # the whole note; cut with MORE, the model's words first, then the rules' finding
STEWARD_NOTE_S = 60.0  # the model's one call (agent.live_call's own 120 s is a background note's)
MODEL_KEEP = 80  # what of the model's part (its tail and words) is kept before the rules' finding is cut
MORE = " ..."


def events(rows: list) -> str:
    """What the job's own turn calls carry, in the post-mortem's words with their counts; '' when nothing."""
    from halo_harness.agent.postmortem import BUDGET_HIT, PROMPT_CUT, SPILL_SEEN, budget_hit, prompt_cut, spill_seen
    counts = ((PROMPT_CUT, sum(1 for x in rows if prompt_cut(x))), (BUDGET_HIT, sum(1 for x in rows if budget_hit(x))),
              (SPILL_SEEN, sum(1 for x in rows if spill_seen(x))))
    return ", ".join(f"{words} in {n}" for words, n in counts if n)


def rules_part(state_dir, rows: list, hosts: list) -> "tuple[Optional[dict], list, str]":
    """(the rules' context over these rows alone, the findings of their host and model, most severe first, the
    clause the note says). A pass that raises: no cause is said known."""
    try:
        from halo_harness.ollama_steward.rules import gather, run_rules
        ctx = gather(state_dir, lines=rows, events=[], cards={}, catalogs={}, servers=[], hosts=hosts)
    except Exception as e:
        return None, [], f"no cause is known (the rules' pass failed: {type(e).__name__})"
    try:
        keys = {g["key"] for g in ctx["groups"]}
        found = [f for f in run_rules(ctx) if f.get("key") in keys]
    except Exception as e:
        return ctx, [], f"no cause is known (the rules' pass failed: {type(e).__name__})"
    return ctx, found, (str(found[0].get("finding") or "") if found else "") or "no rule named a cause"


def ask(model: str, ctx: dict, found: list, caller: Callable, *, state_dir) -> str:
    """ONE call of the Steward's model with the texts its notes always get; its first note line ('' = none)."""
    from halo_harness.ollama_steward import agent_prompt
    from halo_harness.ollama_steward.agent import parse
    reply = caller(model, agent_prompt.guide(), agent_prompt.context(ctx, {"mode": "off", "findings": found}),
                   state_dir=state_dir, timeout_s=STEWARD_NOTE_S)
    lines, _proposals, _why = parse((reply or {}).get("text"))  # the proposals are dropped: nothing is landed
    return lines[0] if lines else ""


def live(model: str, system_text: str, user_text: str, *, state_dir=None, timeout_s: float = STEWARD_NOTE_S) -> dict:
    from halo_harness.ollama_steward.agent import live_call
    return live_call(model, system_text, user_text, state_dir=state_dir, timeout_s=timeout_s, warm_policies=False)


def _cut(text: str, room: int) -> str:
    return text if len(text) <= room else text[:max(0, room - len(MORE))].rstrip() + MORE


def note(calls: int, said: str, clause: str, tail: str, words: str = "") -> str:
    """`Halo's rules, no model: of this job's <N> calls, <said>; <clause>. <tail><words>`, at most STEWARD_NOTE_CHARS:
    the model's part is cut first (to MODEL_KEEP), then the clause; the head is never cut."""
    def rules(c: str) -> str:
        return f"Halo's rules, no model: of this job's {calls} call{'' if calls == 1 else 's'}, {said}; {c}."
    model = f" {tail}{words}"
    head = rules(clause)
    if len(head) + len(model) <= STEWARD_NOTE_CHARS:
        return head + model
    keep = min(len(model), MODEL_KEEP)
    if STEWARD_NOTE_CHARS - len(head) >= keep:
        return head + _cut(model, STEWARD_NOTE_CHARS - len(head))
    over = len(head) + keep - STEWARD_NOTE_CHARS
    return _cut(rules(_cut(clause, max(len(MORE), len(clause) - over))) + _cut(model, keep), STEWARD_NOTE_CHARS)
