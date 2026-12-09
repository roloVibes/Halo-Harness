"""tests.test_acceptance_round -- Halo 2.0.6 round 3: acceptance-gated
sub-agent returns.

The v2.0.4 model review's item 2, the part 2.0.5 round 5 left open: when
a sub-agent returns, the result is checked against its `acceptance`
criteria (3.6.0.0 R5b: a plain session's card's, crew/plain.py; a bio's
before, bios are gone); a failure gets ONE retry (the critique as a second
user turn on the SAME child -- it keeps its context); a second failure
escalates with the failure MARKED: the hand-back carries the note, the
cost rollup's `ok` counts it failed (round 2's cost-per-accepted), and
the task meta records the verdict. A run that errored never retries on
acceptance; a bio with no acceptance block is the byte-for-byte old path.

Driven end-to-end against the mock upstream exactly like the sub-agent
e2e suite: a scripted parent calls Task, a custom child scenario answers
by inspecting its own last user message (so the retry turn can be told
apart from the first).
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.mock_openai import MockUpstream, SCENARIOS, ScriptedTurns, _finish
from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from tests.test_subagent_e2e import _drain as _e2e_drain
from tests.test_subagent_e2e import (_general_purpose_spec, _new_session,
                                     _text_step, _tool_call_step)

test, TESTS = new_registry()

from halo_harness.agent import subagent as _subagent  # noqa: E402
_REAL_ACCEPTANCE = _subagent._return_acceptance_for  # 3.6.0.0 R5c: the real source, before any test puts its seam in

_LAST_NODES: list = [[]]


def _drain(session, prompt):
    """The e2e drain, plus a capture of the parent session's own log nodes
    (the rollup's `ok`/`bio` land there -- the round's core assertion)."""
    events = _e2e_drain(session, prompt)
    try:
        _LAST_NODES[0] = list(session.log.nodes())
    except Exception:
        _LAST_NODES[0] = []
    return events


_ACCEPT: dict = {}  # agent name -> its acceptance, for the next run (3.6.0.0 R5b: a bio held it; bios are gone)


def _write_acceptance_bio(cwd: Path, name: str, expect: str, critique=None) -> None:
    """The acceptance `name`'s hand-back is checked against. 3.6.0.0 R5b: bios are gone; a plain session's cards
    (crew/plain.py) carry one, so the gate stays and is driven here through its one seam, `_return_acceptance_for`."""
    from halo_harness.agent import subagent
    _ACCEPT[name] = {"expect": expect, **({"critique": critique} if critique else {})}
    if not getattr(subagent._return_acceptance_for, "_seam", False):
        real = subagent._return_acceptance_for

        def seam(spec, role_name, team_control, child):
            return _ACCEPT.get(spec.name) or real(spec, role_name, team_control, child)
        seam._seam = True
        subagent._return_acceptance_for = seam


def _child_scenario(first_text: str, retry_text: "str | None"):
    """Answers `first_text`; when the last user message is the critique
    (any message mentioning 'rejected'), answers `retry_text` instead."""
    def _scn(h, body):
        messages = (body or {}).get("messages") or []
        last_user = next((m.get("content", "") for m in reversed(messages)
                          if isinstance(m, dict) and m.get("role") == "user"), "")
        last_user = last_user if isinstance(last_user, str) else json.dumps(last_user)
        if retry_text is not None and "rejected" in last_user.lower():
            _finish(h, [
                {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
                {"choices": [{"index": 0, "delta": {"content": retry_text}}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ])
            return
        _finish(h, [
            {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
            {"choices": [{"index": 0, "delta": {"content": first_text}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        ])
    return _scn


def _run_one(mock, parent_scn, child_scn, *, cwd):
    SCENARIOS["acc-parent"] = parent_scn
    SCENARIOS["acc-child"] = child_scn
    session = _new_session(mock=mock, model="or:mock/acc-parent", cwd=cwd,
                           agents={"general-purpose": _general_purpose_spec()})
    from tests.helpers.trust_dir import trust
    trust(cwd)  # 3.4.1.2 (ENGINE-1): a project's bios load only in a trusted folder (the home _new_session scoped)
    try:
        return _drain(session, "delegate it")
    finally:
        _ACCEPT.clear()


def _rollup_nodes():
    return [n for n in _LAST_NODES[0] if n.get("type") == "usage" and n.get("agent_id")]


@test
def test_a_failed_acceptance_retries_once_then_passes(ctx: Ctx):
    mock = MockUpstream().start()
    cwd = Path(tempfile.mkdtemp(prefix="acc-pass-"))
    _write_acceptance_bio(cwd, "general-purpose", "FINAL TOKEN")
    try:
        parent = ScriptedTurns([
            _tool_call_step("Task", {"description": "work", "prompt": "do the work",
                                     "subagent_type": "general-purpose", "model": "or:mock/acc-child"}),
            _text_step("parent saw the accepted result"),
        ])
        child = _child_scenario("not the right answer", "here is the corrected FINAL TOKEN result")
        events = _run_one(mock, parent, child, cwd=cwd)

        tool_results = [e.data for e in events if e.kind == "tool_result"]
        agent_result = next(r for r in tool_results if "task_id" in (r.get("content") or ""))
        content = agent_result["content"]
        ctx.check(f"the RETRY's answer is what comes back, got {content!r}", "FINAL TOKEN" in content)
        ctx.check(f"no failure mark on a passing retry, got {content!r}",
                  "[acceptance gate:" not in content)
        nodes = _rollup_nodes()
        ctx.check(f"one rollup node, got {len(nodes)}", len(nodes) == 1)
        if nodes:
            ctx.check(f"the rollup is ok=True (accepted), got {nodes[0].get('ok')}",
                      nodes[0].get("ok") is True)
            ctx.check(f"the rollup carries the bio, got {nodes[0].get('bio')!r}",
                      nodes[0].get("bio") == "general-purpose")
    finally:
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


@test
def test_a_double_failure_is_returned_marked(ctx: Ctx):
    mock = MockUpstream().start()
    cwd = Path(tempfile.mkdtemp(prefix="acc-fail-"))
    _write_acceptance_bio(cwd, "general-purpose", "FINAL TOKEN",
                          critique="REJECTED: your answer must contain FINAL TOKEN.")
    try:
        parent = ScriptedTurns([
            _tool_call_step("Task", {"description": "work", "prompt": "do the work",
                                     "subagent_type": "general-purpose", "model": "or:mock/acc-child"}),
            _text_step("parent saw the marked result"),
        ])
        child = _child_scenario("still wrong", None)  # never satisfies
        events = _run_one(mock, parent, child, cwd=cwd)

        tool_results = [e.data for e in events if e.kind == "tool_result"]
        agent_result = next(r for r in tool_results if "task_id" in (r.get("content") or ""))
        content = agent_result["content"]
        ctx.check(f"the double failure is MARKED in the hand-back, got {content[:120]!r}",
                  "[acceptance gate:" in content and "2 attempts" in content)
        nodes = _rollup_nodes()
        ctx.check(f"one rollup node, got {len(nodes)}", len(nodes) == 1)
        if nodes:
            ctx.check(f"the rollup counts the task FAILED (ok=False), got {nodes[0].get('ok')}",
                      nodes[0].get("ok") is False)
        # exactly one retry happened: the child answered twice
        # the wire body carries the BARE model name (no "or:" route prefix)
        child_posts = [r for r in mock.requests
                       if (r.get("body") or {}).get("model") == "mock/acc-child"]
        ctx.check(f"first attempt + exactly one retry = 2 child turns, got {len(child_posts)}",
                  len(child_posts) == 2)
    finally:
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


def _crash_on(nth: set):
    """3.6.0.37 P6: a stand-in run of the helper that raises on the runs numbered in `nth` (1-based)."""
    real = _subagent._run_child_to_completion
    calls = []

    def runner(child, prompt_text, **kw):
        calls.append(prompt_text)
        if len(calls) in nth:
            raise RuntimeError("boom")
        return real(child, prompt_text, **kw)
    return real, runner, calls


def _agent_content(events) -> str:
    return next(r for r in (e.data for e in events if e.kind == "tool_result")
                if "task_id" in (r.get("content") or ""))["content"]


@test
def test_an_acceptance_retry_that_crashes_is_not_retried_again(ctx: Ctx):
    """3.6.0.37 P6: one retry in all -- the acceptance retry ran, so its crash gets no second retry from Halo; the
    helper still ends properly (before: the crash left run_agent_call and main read `Sub-agent dispatch failed`)."""
    mock = MockUpstream().start()
    cwd = Path(tempfile.mkdtemp(prefix="acc-crash-"))
    _write_acceptance_bio(cwd, "general-purpose", "FINAL TOKEN")
    real, runner, calls = _crash_on({2})
    _subagent._run_child_to_completion = runner
    try:
        parent = ScriptedTurns([
            _tool_call_step("Task", {"description": "work", "prompt": "do the work",
                                     "subagent_type": "general-purpose", "model": "or:mock/acc-child"}),
            _text_step("parent saw it"),
        ])
        content = _agent_content(_run_one(mock, parent, _child_scenario("not the right answer", "FINAL TOKEN"),
                                          cwd=cwd))
        ctx.check(f"two runs: the task and the acceptance retry, got {len(calls)}", len(calls) == 2)
        ctx.check(f"no retry line of Halo's, the crash marked, got {content[:300]!r}",
                  "[Halo retried" not in content
                  and "[sub-agent did not finish normally (error): the helper crashed: RuntimeError: boom" in content)
    finally:
        _subagent._run_child_to_completion = real
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


@test
def test_after_halos_retry_a_failed_acceptance_is_marked_not_sent_back(ctx: Ctx):
    """3.6.0.37 P6: one retry in all, the other way round -- Halo's retry of a crash ran, so an answer that fails its
    acceptance is returned marked without a critique run."""
    mock = MockUpstream().start()
    cwd = Path(tempfile.mkdtemp(prefix="acc-crash2-"))
    _write_acceptance_bio(cwd, "general-purpose", "FINAL TOKEN")
    real, runner, calls = _crash_on({1})
    _subagent._run_child_to_completion = runner
    try:
        parent = ScriptedTurns([
            _tool_call_step("Task", {"description": "work", "prompt": "do the work",
                                     "subagent_type": "general-purpose", "model": "or:mock/acc-child"}),
            _text_step("parent saw it"),
        ])
        content = _agent_content(_run_one(mock, parent, _child_scenario("not the right answer", "FINAL TOKEN"),
                                          cwd=cwd))
        ctx.check(f"two runs: the crash and Halo's retry, got {len(calls)}", len(calls) == 2)
        ctx.check(f"Halo's retry line, then the acceptance mark without a second retry, got {content[:500]!r}",
                  "[Halo retried this helper once: its first run crashed (RuntimeError: boom)]" in content
                  and "[acceptance gate: acceptance failed (acceptance 'FINAL TOKEN'); not sent back: Halo's one "
                      "retry was already used -- the result below failed its bio's acceptance criteria and is "
                      "returned marked]" in content)
    finally:
        _subagent._run_child_to_completion = real
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


@test
def test_no_acceptance_block_is_the_old_path(ctx: Ctx):
    mock = MockUpstream().start()
    cwd = Path(tempfile.mkdtemp(prefix="acc-none-"))
    # NO bio file at all: no gate, no retry, byte-for-byte the old flow
    try:
        parent = ScriptedTurns([
            _tool_call_step("Task", {"description": "work", "prompt": "do the work",
                                     "subagent_type": "general-purpose", "model": "or:mock/acc-child"}),
            _text_step("parent saw the result"),
        ])
        child = _child_scenario("a plain answer", "SHOULD NEVER BE SENT")
        events = _run_one(mock, parent, child, cwd=cwd)

        # the wire body carries the BARE model name (no "or:" route prefix)
        child_posts = [r for r in mock.requests
                       if (r.get("body") or {}).get("model") == "mock/acc-child"]
        ctx.check(f"no criteria -> exactly one child turn, got {len(child_posts)}",
                  len(child_posts) == 1)
        tool_results = [e.data for e in events if e.kind == "tool_result"]
        agent_result = next(r for r in tool_results if "task_id" in (r.get("content") or ""))
        ctx.check(f"the plain answer passes through unmarked, got {agent_result['content'][:80]!r}",
                  "a plain answer" in agent_result["content"]
                  and "[acceptance gate:" not in agent_result["content"])
        nodes = _rollup_nodes()
        if nodes:
            ctx.check("no criteria -> accepted (ok=True), same as the old path",
                      nodes[0].get("ok") is True)
    finally:
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


@test
def test_a_routed_plain_card_is_held_to_its_own_acceptance(ctx: Ctx):
    """3.6.0.0 R5c (the judge's S8): no seam -- the real source. A plain session routes "implement ..." to its coder card
    (crew/plain.py); the gate checks the hand-back against the card's own acceptance (templates/crew/plain/session.yaml:
    expect non-empty) and records the verdict in the task meta; a call no card claims ("do the work") has no gate. (A
    hand-back that fails `non-empty` is an empty completion, which the provider layer already turns into an error, so
    the retry itself is pinned through the seam above.)"""
    from halo_harness.agent import subagent
    mock = MockUpstream().start()
    held = subagent._return_acceptance_for
    subagent._return_acceptance_for = _REAL_ACCEPTANCE
    metas = {}
    try:
        for word, prompt in (("routed", "implement the retry in client.py"), ("unrouted", "do the work")):
            SCENARIOS["acc-parent"] = ScriptedTurns([
                _tool_call_step("Task", {"description": prompt, "prompt": prompt, "subagent_type": "general-purpose",
                                         "model": "or:mock/acc-child"}),
                _text_step("parent saw the result"),
            ])
            SCENARIOS["acc-child"] = _child_scenario("the retry is in client.py now", "SHOULD NEVER BE SENT")
            cwd = Path(tempfile.mkdtemp(prefix=f"acc-plain-{word}-"))
            session = _new_session(mock=mock, model="or:mock/acc-parent", cwd=cwd,
                                   agents={"general-purpose": _general_purpose_spec()})
            from halo_harness.crew.plain import load as plain  # the e2e rig is a bare session: give it the control a
            session.team_control = session.agent_runtime.team_control = plain()  # plain one holds (crew/plain.py)
            _drain(session, "delegate it")
            folder = session.log.dir / session.log.session_id / "subagents"
            found = []
            for f in sorted(folder.glob("*.json")):
                try:
                    found.append(json.loads(f.read_text(encoding="utf-8")))
                except (OSError, ValueError):
                    continue
            metas[word] = [m for m in found if isinstance(m, dict) and m.get("status") == "completed"]
        ctx.check("the real source answered (no seam in place)", subagent._return_acceptance_for is _REAL_ACCEPTANCE
                  and not getattr(_REAL_ACCEPTANCE, "_seam", False))
        ctx.check(f"the routed card's hand-back went through its acceptance and was accepted, got {metas.get('routed')}",
                  len(metas.get("routed") or []) == 1 and metas["routed"][0].get("accepted") is True)
        ctx.check(f"a call no card claims has no gate (no verdict), got {metas.get('unrouted')}",
                  len(metas.get("unrouted") or []) == 1 and "accepted" not in metas["unrouted"][0])
    finally:
        subagent._return_acceptance_for = held
        mock.stop()
        SCENARIOS.pop("acc-parent", None)
        SCENARIOS.pop("acc-child", None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
