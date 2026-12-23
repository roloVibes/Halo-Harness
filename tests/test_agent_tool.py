"""tests.test_agent_tool -- the Agent/Task tool end-to-end (H6 scope B):
a real `agent.loop.Session` dispatching a real `Agent` tool_use against a
mocked upstream, via `Session._dispatch_tools` directly (same pattern
test_loop_tools.py's own loop-breaker test uses) -- child answers, parent
sees the wrapped <task_result>; two parallel agents; depth-1 refusal;
unknown subagent_type; subagent log files + .meta.json; background
completion notice; task_id resume.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all
from tests.helpers.fake_home import build_fake_home
from tests.helpers.mock_openai import MockUpstream
from tests.helpers.provider_env_defaults import ensure_default_provider_credentials

# H15 part 2 addendum 3.1: a believable default credential (never a real
# one) keeps every `or:mock/...` ref below resolving exactly as it did
# before parse_model_ref started refusing an auto-detected-disabled
# provider; each test here already scopes its OWN BRIDGE_TEST_HOME.
ensure_default_provider_credentials()

test, TESTS = new_registry()


def _make_session(fh, *, scenario: str, mock: MockUpstream, agent_depth: int = 0, max_turns: int = 50,
                   roles: "dict|None" = None, cli_roles: "dict|None" = None):
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.config.agents_md import discover_agents
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.providers.stream import ProviderCreds

    session_ctx = SessionContext(cwd=fh["proj"], model_label=f"mock/{scenario}")
    model_ref = parse_model_ref(f"or:mock/{scenario}")
    agents = discover_agents(fh["proj"], settings=None)
    return Session(
        cwd=fh["proj"], model_ref=model_ref, model_profile=ModelProfile(),
        creds=ProviderCreds(base_url=mock.base_url, api_key="k"),
        state_dir=Path(tempfile.mkdtemp(prefix="agent-tool-test-")), model_label=f"mock/{scenario}",
        session_context=session_ctx, openrouter_base_url=mock.base_url, max_turns=max_turns,
        agents=agents, agent_depth=agent_depth, roles=roles, cli_roles=cli_roles,
    )


def _text_chunk(text: str, *, finish: str = "stop"):
    return [
        {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
        {"choices": [{"index": 0, "delta": {"content": text}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
    ]


def _agent_tool_call_chunks(tool_id: str, subagent_type: str, prompt: str, *, description: str = "task",
                             extra_input: "dict|None" = None, name: str = "Agent"):
    input_obj = {"description": description, "prompt": prompt, "subagent_type": subagent_type}
    if extra_input:
        input_obj.update(extra_input)
    return [
        {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
        {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "id": tool_id, "type": "function",
             "function": {"name": name, "arguments": json.dumps(input_obj)}},
        ]}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
    ]


def _run_agent_dispatch(session, tool_id: str, subagent_type: str, prompt: str, *, extra_input=None, name="Agent"):
    tu = {"type": "tool_use", "id": tool_id, "name": name,
          "input": {"description": "task", "prompt": prompt, "subagent_type": subagent_type, **(extra_input or {})}}
    return list(session._dispatch_tools(1, [tu]))


@test
def test_agent_call_child_answers_and_parent_gets_wrapped_result(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        mock_scn = "agent-e2e-child"
        from tests.helpers.mock_openai import SCENARIOS
        SCENARIOS[mock_scn] = lambda h, b: __import__("tests.helpers.mock_openai", fromlist=["_finish"])._finish(
            h, _text_chunk("The child's final answer is 42."))
        session = _make_session(fh, scenario=mock_scn, mock=mock)
        events_seen = _run_agent_dispatch(session, "call_1", "general-purpose", "What is the answer?")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("exactly one tool_result for the Agent call", len(results) == 1)
        content = results[0].data.get("content", "")
        ctx.check("result is ok (not an error)", results[0].data.get("ok") is True)
        ctx.check("<task_result> wrapper present", content.startswith("<task_result task_id="))
        ctx.check("child's own answer text is inside the wrapper", "42" in content)

        subagent_starts = [e for e in events_seen if e.kind == "subagent_start"]
        subagent_ends = [e for e in events_seen if e.kind == "subagent_end"]
        ctx.check("a subagent_start event was forwarded", len(subagent_starts) == 1)
        ctx.check("a subagent_end event was forwarded", len(subagent_ends) == 1)
        ctx.check("subagent_start carries an agent_id", bool(subagent_starts[0].agent_id))
        ctx.check("child text_delta events are tagged with the SAME agent_id",
                  any(e.kind == "text_delta" and e.agent_id == subagent_starts[0].agent_id for e in events_seen))
    finally:
        mock.stop()


@test
def test_task_alias_behaves_identically_to_agent(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        mock_scn = "agent-e2e-task-alias"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[mock_scn] = lambda h, b: _finish(h, _text_chunk("alias works"))
        session = _make_session(fh, scenario=mock_scn, mock=mock)
        events_seen = _run_agent_dispatch(session, "call_1", "general-purpose", "hi", name="Task")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("Task tool_use dispatches successfully", results and results[0].data.get("ok") is True)
        ctx.check("child's answer reached the wrapper", "alias works" in results[0].data.get("content", ""))
    finally:
        mock.stop()


@test
def test_unknown_subagent_type_is_a_clean_error(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        session = _make_session(fh, scenario="agent-unused", mock=mock)
        events_seen = _run_agent_dispatch(session, "call_1", "totally-not-a-real-agent-type", "do a thing")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("one tool_result", len(results) == 1)
        ctx.check("marked as an error", results[0].data.get("ok") is False)
        ctx.check("mentions the unknown type", "totally-not-a-real-agent-type" in results[0].data.get("summary", ""))
    finally:
        mock.stop()


@test
def test_depth_1_session_refuses_to_spawn_a_sub_agent(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        # A Session built with agent_depth=1 simulates being INSIDE a
        # sub-agent already (agent/subagent.py sets this for every real
        # child) -- its own Agent tool call must refuse outright, never
        # even reaching the model-call machinery for a grandchild.
        session = _make_session(fh, scenario="agent-unused", mock=mock, agent_depth=1)
        events_seen = _run_agent_dispatch(session, "call_1", "general-purpose", "go deeper")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("one tool_result", len(results) == 1)
        ctx.check("refused as an error", results[0].data.get("ok") is False)
        ctx.check("mentions the depth limit", "depth" in results[0].data.get("summary", "").lower())
    finally:
        mock.stop()


@test
def test_two_parallel_agent_calls_in_one_message_both_complete(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn_a, scn_b = "agent-parallel-a", "agent-parallel-b"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[scn_a] = lambda h, b: _finish(h, _text_chunk("result from A"))
        SCENARIOS[scn_b] = lambda h, b: _finish(h, _text_chunk("result from B"))
        session = _make_session(fh, scenario="agent-parallel-unused", mock=mock)
        tu_a = {"type": "tool_use", "id": "call_a", "name": "Agent",
                "input": {"description": "task a", "prompt": "do a", "subagent_type": "general-purpose",
                          "model": f"or:mock/{scn_a}"}}
        tu_b = {"type": "tool_use", "id": "call_b", "name": "Agent",
                "input": {"description": "task b", "prompt": "do b", "subagent_type": "general-purpose",
                          "model": f"or:mock/{scn_b}"}}
        events_seen = list(session._dispatch_tools(1, [tu_a, tu_b]))
        results = {e.data["id"]: e for e in events_seen if e.kind == "tool_result"}
        ctx.check("both Agent calls produced a tool_result", set(results) == {"call_a", "call_b"})
        ctx.check("call_a got A's own answer", "result from A" in results["call_a"].data.get("content", ""))
        ctx.check("call_b got B's own answer", "result from B" in results["call_b"].data.get("content", ""))
        starts = [e for e in events_seen if e.kind == "subagent_start"]
        ctx.check("two distinct sub-agent ids were used", len({e.agent_id for e in starts}) == 2)
    finally:
        mock.stop()


@test
def test_subagent_log_files_and_meta_json_written(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn = "agent-log-files"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[scn] = lambda h, b: _finish(h, _text_chunk("logged answer"))
        session = _make_session(fh, scenario=scn, mock=mock)
        _run_agent_dispatch(session, "call_1", "general-purpose", "log me")
        subagents_dir = session.log.dir / session.log.session_id / "subagents"
        ctx.check("subagents/ directory exists under the parent session dir", subagents_dir.is_dir())
        jsonl_files = list(subagents_dir.glob("agent-*.jsonl"))
        meta_files = list(subagents_dir.glob("agent-*.meta.json"))
        ctx.check("exactly one child .jsonl log", len(jsonl_files) == 1)
        ctx.check("exactly one child .meta.json", len(meta_files) == 1)
        meta = json.loads(meta_files[0].read_text(encoding="utf-8"))
        ctx.check("meta records the agent type", meta.get("type") == "general-purpose")
        ctx.check("meta records completed status", meta.get("status") == "completed")
        ctx.check("meta records the parent_tool_use_id", meta.get("parent_tool_use_id") == "call_1")
        child_nodes = [json.loads(line) for line in jsonl_files[0].read_text(encoding="utf-8").splitlines() if line]
        ctx.check("child log has its own system node", any(n.get("type") == "system" for n in child_nodes))
    finally:
        mock.stop()


@test
def test_background_agent_returns_immediately_and_notices_next_turn(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn = "agent-background"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        def _slow_then_answer(h, b):
            time.sleep(0.3)
            _finish(h, _text_chunk("background result ready"))
        SCENARIOS[scn] = _slow_then_answer
        session = _make_session(fh, scenario="agent-background-unused", mock=mock)
        tu = {"type": "tool_use", "id": "call_bg", "name": "Agent",
              "input": {"description": "bg task", "prompt": "work in the background",
                        "subagent_type": "general-purpose", "run_in_background": True,
                        "model": f"or:mock/{scn}"}}
        t0 = time.monotonic()
        events_seen = list(session._dispatch_tools(1, [tu]))
        elapsed = time.monotonic() - t0
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("returns promptly (doesn't block on the 0.3s child)", elapsed < 0.25)
        ctx.check("immediate result mentions running in the background", "background" in results[0].data.get("content", "").lower())

        # Give the background thread time to finish, then start a NEW turn
        # and confirm the notice is applied (dsh: "report completion as a
        # user-role notice in the next step").
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and not session._pending_agent_notices:
            time.sleep(0.05)
        ctx.check("a background completion notice was queued", len(session._pending_agent_notices) == 1)
        turn_events = list(session._apply_pending_agent_notices(2))
        # 2.0.7 round 0b: status_notice event, never user_message.
        status_evs = [e for e in turn_events if e.kind == "status_notice"]
        ctx.check("the notice was applied as a status_notice event", len(status_evs) == 1)
        ctx.check("the notice text carries the child's result", "background result ready" in status_evs[0].data.get("text", ""))
        ctx.check("notices are cleared after being applied once", session._pending_agent_notices == [])
    finally:
        mock.stop()


@test
def test_task_id_resumes_the_same_child_session(ctx: Ctx):
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn = "agent-resume"
        from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
        SCENARIOS[scn] = ScriptedTurns([_text_chunk("first answer"), _text_chunk("second answer, remembers context")])
        session = _make_session(fh, scenario=scn, mock=mock)
        first_events = _run_agent_dispatch(session, "call_1", "general-purpose", "start the task")
        first_result = [e for e in first_events if e.kind == "tool_result"][0]
        # Pull the task_id back out of the wrapper the same way the model would read it.
        content = first_result.data["content"]
        task_id = content.split('task_id="', 1)[1].split('"', 1)[0]
        ctx.check("a task_id was produced", bool(task_id))

        tu_resume = {"type": "tool_use", "id": "call_2", "name": "Agent",
                     "input": {"description": "continue", "prompt": "keep going", "task_id": task_id}}
        second_events = list(session._dispatch_tools(2, [tu_resume]))
        second_result = [e for e in second_events if e.kind == "tool_result"][0]
        ctx.check("resuming succeeds (not an error)", second_result.data.get("ok") is True)
        ctx.check("resumed with the SAME task_id", f'task_id="{task_id}"' in second_result.data["content"])

        subagents_dir = session.log.dir / session.log.session_id / "subagents"
        jsonl_files = list(subagents_dir.glob("agent-*.jsonl"))
        ctx.check("still only ONE child log file (resumed, not a new one)", len(jsonl_files) == 1)
        child_nodes = [json.loads(line) for line in jsonl_files[0].read_text(encoding="utf-8").splitlines() if line]
        user_texts = [b.get("text", "") for n in child_nodes if n.get("type") == "user"
                      for b in (n.get("content") or []) if isinstance(b, dict)]
        ctx.check("both prompts landed in the SAME child log",
                  any("start the task" in t for t in user_texts) and any("keep going" in t for t in user_texts))
    finally:
        mock.stop()


@test
def test_agent_role_override_resolves_model_from_role_table(ctx: Ctx):
    """V2c (H15): `Agent(role="researcher")` overrides general-purpose's own
    default role (orchestrator) for just this call -- the child must
    actually run against the model the ROLE TABLE names for "researcher",
    not the parent's own model, proven end to end by which mock scenario
    answers (MockUpstream dispatches on the wire `model` field)."""
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        parent_scn, role_scn = "agent-role-parent", "agent-role-researcher"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[role_scn] = lambda h, b: _finish(h, _text_chunk("answer from the researcher-role model"))
        session = _make_session(fh, scenario=parent_scn, mock=mock,
                                 roles={"researcher": f"or:mock/{role_scn}"})
        events_seen = _run_agent_dispatch(session, "call_1", "general-purpose", "research this",
                                           extra_input={"role": "researcher"})
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("Agent(role=) call succeeds", results and results[0].data.get("ok") is True)
        ctx.check("child ran against the ROLE TABLE's model, not the parent's own",
                  "answer from the researcher-role model" in results[0].data.get("content", ""))
    finally:
        mock.stop()


@test
def test_agent_cli_role_override_beats_role_table(ctx: Ctx):
    """V2c (H15) precedence: a CLI `--role` override (`cli_roles`, threaded
    the same way a top-level `--role name=model` flag would be) wins over
    the persisted role table for the SAME role name."""
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        parent_scn, table_scn, cli_scn = "agent-role-parent2", "agent-role-table-loses", "agent-role-cli-wins"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[cli_scn] = lambda h, b: _finish(h, _text_chunk("answer from the CLI override"))
        session = _make_session(fh, scenario=parent_scn, mock=mock,
                                 roles={"researcher": f"or:mock/{table_scn}"},
                                 cli_roles={"researcher": f"or:mock/{cli_scn}"})
        events_seen = _run_agent_dispatch(session, "call_1", "Researcher", "research this")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("Researcher (built-in, role=researcher) call succeeds",
                  results and results[0].data.get("ok") is True)
        ctx.check("CLI --role override wins over the persisted role table",
                  "answer from the CLI override" in results[0].data.get("content", ""))
    finally:
        mock.stop()


@test
def test_custom_agent_file_role_frontmatter_resolves_from_role_table(ctx: Ctx):
    """V2c (H15): a CUSTOM `.claude/agents/*.md` file's own `role:`
    frontmatter (no `model:` of its own) works exactly like a built-in's
    fixed default role -- discovered fresh (not one of the 6 built-ins),
    invoked with NO `role=` call-time override, and still resolves its
    model from the role table for the role its OWN file names."""
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        agents_dir = fh["proj"] / ".claude" / "agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        (agents_dir / "my-reviewer.md").write_text(
            "---\n"
            "name: my-reviewer\n"
            "description: A custom, project-defined reviewer agent\n"
            "role: reviewer\n"
            "---\n"
            "You are a custom reviewer agent.\n",
            encoding="utf-8",
        )
        parent_scn, role_scn = "agent-role-custom-parent", "agent-role-custom-reviewer"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[role_scn] = lambda h, b: _finish(h, _text_chunk("answer from the custom agent's own role"))
        session = _make_session(fh, scenario=parent_scn, mock=mock, roles={"reviewer": f"or:mock/{role_scn}"})
        events_seen = _run_agent_dispatch(session, "call_1", "my-reviewer", "review this")
        results = [e for e in events_seen if e.kind == "tool_result"]
        ctx.check("the custom agent's own call succeeds", results and results[0].data.get("ok") is True)
        ctx.check("resolved from the role table via the FILE's own role: frontmatter",
                  "answer from the custom agent's own role" in results[0].data.get("content", ""))
    finally:
        mock.stop()


def _tool_step(tool_id: str, name: str, args: dict):
    return [
        {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
        {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "id": tool_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}},
        ]}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
    ]


def _record_of(content: str) -> str:
    """The line right after the hand-back's opening tag (3.6.0.37 P5)."""
    head, _, rest = content.partition("\n")
    return rest.partition("\n")[0] if head.startswith("<task_result task_id=") else ""


@test
def test_the_hand_back_carries_halos_record_first_and_a_resume_says_over_its_runs(ctx: Ctx):
    """3.6.0.37 P5: a helper that runs a test command and writes a file hands back with Halo's own record as the first
    line inside <task_result>, built from the evidence.json just written; the subagent_end event carries it for the
    terminal's note; a resume of the same task says "over its 2 runs"."""
    from halo_harness.outcomes.evidence import load
    from halo_harness.outcomes.handback_line import line
    from halo_harness.permissions import PermissionEngine
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn = "agent-record-line"
        from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
        cmd = "echo 3 passed # pytest"
        SCENARIOS[scn] = ScriptedTurns([_tool_step("c1", "Bash", {"command": cmd}),
                                        _tool_step("c2", "Write", {"file_path": str(Path(fh["proj"]) / "a.py"),
                                                                   "content": "x = 1\n"}),
                                        _text_chunk("Ran the tests and wrote a.py.")])
        session = _make_session(fh, scenario=scn, mock=mock)
        session.permission_engine = PermissionEngine(mode="bypassPermissions", cwd=fh["proj"])
        events_seen = _run_agent_dispatch(session, "call_1", "general-purpose", "run the tests")
        content = [e for e in events_seen if e.kind == "tool_result" and e.agent_id is None][0].data.get("content", "")
        rec = _record_of(content)
        ev_file = next((session.log.dir / session.log.session_id / "subagents").glob("agent-*.evidence.json"))
        ctx.check(f"the first line inside the tag is the record of its test run and its file, got {rec!r}",
                  rec.startswith(f"[Halo's record: tests: `{cmd}` exit 0, 3 passed · written: a.py"))
        ctx.check("built from the evidence.json just written", rec == line(load(ev_file)))
        ctx.check("the child's own words follow it", content.split("\n")[2] == "Ran the tests and wrote a.py.")
        ends = [e for e in events_seen if e.kind == "subagent_end"]
        ctx.check(f"subagent_end carries the same record without brackets, got {ends[0].data.get('record')!r}",
                  ends and ends[0].data.get("record") == rec[1:-1])
        task_id = content.split('task_id="', 1)[1].split('"', 1)[0]
        tu = {"type": "tool_use", "id": "call_2", "name": "Agent",
              "input": {"description": "continue", "prompt": "once more", "task_id": task_id}}
        again = [e for e in session._dispatch_tools(2, [tu])
                 if e.kind == "tool_result" and e.agent_id is None][0].data.get("content", "")
        ctx.check(f"a resume's record covers both runs, got {_record_of(again)!r}",
                  _record_of(again).startswith(f"[Halo's record over its 2 runs: tests: `{cmd}` exit 0, 3 passed · "
                                               "written: a.py"))
    finally:
        mock.stop()


@test
def test_a_background_notice_and_each_fan_out_section_carry_the_record(ctx: Ctx):
    """3.6.0.37 P5: the background notice's <task_result> and each `count` section start with Halo's record."""
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    none = "[Halo's record: tests: none run · written: no file]"
    try:
        scn = "agent-record-bg"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[scn] = lambda h, b: _finish(h, _text_chunk("background words"))
        session = _make_session(fh, scenario=scn, mock=mock)
        _run_agent_dispatch(session, "call_bg", "general-purpose", "bg", extra_input={"run_in_background": True})
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and not session._pending_agent_notices:
            time.sleep(0.05)
        notice = (session._pending_agent_notices or [""])[0]
        ctx.check(f"the background notice: the record first inside the tag, got {notice!r}",
                  _record_of(notice.partition("\n")[2]) == none and "background words" in notice)
        content = [e for e in _run_agent_dispatch(session, "call_fan", "general-purpose", "fan",
                                                  extra_input={"count": 2}) if e.kind == "tool_result"][0].data["content"]
        sections = content.split("--- child ")[1:]
        ctx.check(f"each of the two sections starts with its record, got {content!r}",
                  len(sections) == 2 and all(_record_of(s.partition("\n")[2]) == none for s in sections))
    finally:
        mock.stop()


@test
def test_a_cut_fan_out_keeps_every_sections_record(ctx: Ctx):
    """3.6.0.37 P5: the combined 30,000 cut of a fan-out drops a middle section's text; its record line stays inside
    the cut (`child i/n (task_id=...): [Halo's record ...]` after the cut text), and the whole stays within the cap."""
    from halo_harness.agent.subagent import RESULT_CAP
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    try:
        scn = "agent-record-cut"
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS[scn] = lambda h, b: _finish(h, _text_chunk("long words " * 2300))  # each section longer than the head
        session = _make_session(fh, scenario=scn, mock=mock)
        content = [e for e in _run_agent_dispatch(session, "call_cut", "general-purpose", "fan",
                                                  extra_input={"count": 3}) if e.kind == "tool_result"][0].data["content"]
        ids = [s.split(")", 1)[0] for s in content.split("(task_id=")[1:]]
        middle = [i for i in ids if f"child 2/3 (task_id={i})" in content]
        ctx.check(f"the result was cut and stays within the cap, got {len(content)}",
                  "characters omitted" in content and len(content) <= RESULT_CAP)
        last = [i for i in ids if f"child 3/3 (task_id={i})" in content]
        ctx.check(f"the cut children's records follow the cut text, got the end {content[-400:]!r}",
                  bool(middle) and bool(last) and content.endswith(
                      f"\n\nchild 2/3 (task_id={middle[0]}): [Halo's record: tests: none run · written: no file]"
                      f"\nchild 3/3 (task_id={last[0]}): [Halo's record: tests: none run · written: no file]"))
        from halo_harness.agent.subagent import _combine_sections, _wrap_task_result
        rec = "[Halo's record: tests: none run · written: " + ", ".join(["x" * 80] * 3) + " and 9 more (+1 -0)]"
        many = [f"--- child {i + 1}/300 (task_id=t{i}) ---\n" + _wrap_task_result("w" * 900, f"t{i}", record=rec)
                for i in range(300)]
        big = _combine_sections(many, [f"t{i}" for i in range(300)], session_dir=None, tool_use_id=None)
        ctx.check(f"a batch of 300 long records stays within the cap, got {len(big)}",
                  len(big) <= RESULT_CAP and big.rstrip().endswith("...]") and "child 300/300 (task_id=t299)" in big)
        ctx.check("the first child's record stays where it was, in the head",
                  content.split("\n")[2] == "[Halo's record: tests: none run · written: no file]"
                  and content.count("[Halo's record") == 3)
    finally:
        mock.stop()


def _crashing_runner(times: int):
    """3.6.0.37 P6: a stand-in for the helper's run that raises `times` times, then runs it for real; `calls` counts."""
    from halo_harness.agent import subagent
    real = subagent._run_child_to_completion
    calls = []

    def runner(child, prompt_text, **kw):
        calls.append(prompt_text)
        if len(calls) <= times:
            raise RuntimeError("boom")
        return real(child, prompt_text, **kw)
    return real, runner, calls


def _halo_lines(content: str) -> list:
    """The lines right after the hand-back's opening tag up to and with Halo's record line."""
    body = content.partition("\n")[2].split("\n")
    out = []
    for ln in body:
        out.append(ln)
        if ln.startswith("[Halo's record"):
            break
    return out


@test
def test_a_helper_that_crashes_once_is_resumed_once_and_its_answer_comes_back(ctx: Ctx):
    """3.6.0.37 P6: an exception out of a helper's run is retried ONCE, as the same helper resumed with Halo's one
    sentence; main reads the retry line first, then Halo's record, then the helper's words."""
    from halo_harness.agent import subagent
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real, runner, calls = _crashing_runner(1)
    subagent._run_child_to_completion = runner
    try:
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS["agent-crash-once"] = lambda h, b: _finish(h, _text_chunk("done after the retry"))
        session = _make_session(fh, scenario="agent-crash-once", mock=mock)
        evs = _run_agent_dispatch(session, "call_1", "general-purpose", "do it")
        res = [e for e in evs if e.kind == "tool_result" and e.agent_id is None][0].data
        lines = _halo_lines(res.get("content", ""))
        ctx.check(f"the helper ran twice, the second time on Halo's sentence, got {calls!r}",
                  calls == ["do it", "Halo: your run ended (it crashed: RuntimeError: boom). Continue the task and "
                                     "hand back your result."])
        ctx.check(f"the retry line first, then the record, got {lines!r}",
                  lines[:1] == ["[Halo retried this helper once: its first run crashed (RuntimeError: boom)]"]
                  and len(lines) == 2 and lines[1].startswith("[Halo's record"))
        ctx.check("the answer is not an error and carries the helper's words",
                  res.get("ok") is True and "done after the retry" in res.get("content", ""))
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


@test
def test_a_helper_that_crashes_twice_ends_properly_with_its_record_row_end_event_and_meta(ctx: Ctx):
    """3.6.0.37 P6: a helper whose retry also crashed has its record, its outcomes row, its end event and its meta
    marked ended; main reads the retry line, the record and the 'did not finish normally' mark (an error result).
    Before: `Sub-agent dispatch failed: RuntimeError: boom` and nothing recorded."""
    from halo_harness.agent import subagent
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real, runner, calls = _crashing_runner(5)
    subagent._run_child_to_completion = runner
    try:
        session = _make_session(fh, scenario="agent-crash-unused", mock=mock)
        evs = _run_agent_dispatch(session, "call_1", "general-purpose", "do it")
        res = [e for e in evs if e.kind == "tool_result" and e.agent_id is None][0].data
        content = res.get("content", "")
        lines = _halo_lines(content)
        ctx.check(f"one retry only, got {len(calls)} runs", len(calls) == 2)
        ctx.check(f"the retry line says the retry also crashed, got {lines!r}",
                  lines[:1] == ["[Halo retried this helper once; the retry also ended: it crashed (RuntimeError: boom)]"])
        ctx.check(f"the record follows, then today's mark, got {content!r}",
                  len(lines) == 2 and lines[1].startswith("[Halo's record")
                  and "[sub-agent did not finish normally (error): the helper crashed: RuntimeError: boom" in content)
        ctx.check("an error result", res.get("ok") is False)
        ends = [e for e in evs if e.kind == "subagent_end"]
        ctx.check("its end event was sent (the card stops ticking)", len(ends) == 1 and ends[0].data.get("is_error"))
        sub = session.log.dir / session.log.session_id / "subagents"
        metas = [json.loads(p.read_text(encoding="utf-8")) for p in sub.glob("agent-*.meta.json")]
        ctx.check(f"its meta is marked ended, got {metas!r}",
                  len(metas) == 1 and metas[0].get("status") == "completed" and metas[0].get("is_error") is True)
        ctx.check("its record (evidence.json) was written", len(list(sub.glob("agent-*.evidence.json"))) == 1)
        from halo_harness.outcomes.records import path as outcomes_path
        where = outcomes_path(session.state_dir)
        rows = [json.loads(x) for x in where.read_text(encoding="utf-8").splitlines() if x.strip()] \
            if where.is_file() else []
        ctx.check(f"its outcomes row says failed, got {rows!r}", any(r.get("outcome") == "failed" for r in rows))
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


@test
def test_a_fan_out_child_and_a_resume_take_the_same_retry(ctx: Ctx):
    """3.6.0.37 P6: the one place holds for a `count` child (its section starts with the retry line, the other's does
    not) and for a resume (`task_id`)."""
    import threading
    from halo_harness.agent import subagent
    from halo_harness.outcomes.handback_line import found
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real = subagent._run_child_to_completion
    lock, calls = threading.Lock(), []

    def runner(child, prompt_text, **kw):
        with lock:
            calls.append(prompt_text)
            first = len(calls) == 1
        if first:
            raise RuntimeError("boom")
        return real(child, prompt_text, **kw)
    subagent._run_child_to_completion = runner
    retried = "[Halo retried this helper once: its first run crashed (RuntimeError: boom)]"
    try:
        from tests.helpers.mock_openai import SCENARIOS, _finish
        SCENARIOS["agent-fan-crash"] = lambda h, b: _finish(h, _text_chunk("section words"))
        session = _make_session(fh, scenario="agent-fan-crash", mock=mock)
        content = [e for e in _run_agent_dispatch(session, "call_fan", "general-purpose", "fan",
                                                  extra_input={"count": 2}) if e.kind == "tool_result"][0].data["content"]
        heads = [found(s.partition("\n")[2]) for s in content.split("--- child ")[1:]]
        ctx.check(f"one section starts with the retry line, both with the record, got {heads!r}",
                  len(heads) == 2 and sum(h.startswith(retried + " [Halo's record") for h in heads) == 1
                  and all("[Halo's record" in h for h in heads) and len(calls) == 3)
        task_id = content.split("task_id=", 1)[1].split(")", 1)[0]
        with lock:
            calls.clear()
        tu = {"type": "tool_use", "id": "call_2", "name": "Agent",
              "input": {"description": "continue", "prompt": "once more", "task_id": task_id}}
        again = [e for e in session._dispatch_tools(2, [tu]) if e.kind == "tool_result" and e.agent_id is None]
        ctx.check(f"a resume that crashed once is retried once, got {again[0].data.get('content', '')[:200]!r}",
                  _halo_lines(again[0].data.get("content", ""))[:1] == [retried] and len(calls) == 2)
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


@test
def test_a_background_helper_that_crashes_gives_main_a_notice(ctx: Ctx):
    """3.6.0.37 P6: before, a background helper that raised died with its thread and main was never told."""
    from halo_harness.agent import subagent
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real, runner, calls = _crashing_runner(5)
    subagent._run_child_to_completion = runner
    try:
        session = _make_session(fh, scenario="agent-bg-crash-unused", mock=mock)
        _run_agent_dispatch(session, "call_bg", "general-purpose", "bg", extra_input={"run_in_background": True})
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and not session._pending_agent_notices:
            time.sleep(0.05)
        notice = (session._pending_agent_notices or [""])[0]
        ctx.check(f"a notice arrived with the retry line first inside the tag, got {notice!r}",
                  notice.startswith("[Background sub-agent 'general-purpose' finished")
                  and _halo_lines(notice.partition("\n")[2])[:1]
                  == ["[Halo retried this helper once; the retry also ended: it crashed (RuntimeError: boom)]"])
        ctx.check(f"one retry only, got {len(calls)}", len(calls) == 2)
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


@test
def test_a_helper_past_its_time_limit_is_stopped_at_its_next_step_resumed_once_then_stopped(ctx: Ctx):
    """3.6.0.37 P6: `agents.max_minutes` (an injected clock, never a real wait): the helper runs no further call once
    its limit ran out (`not run: the helper's time limit (1 minute) ran out`), is resumed once with a fresh limit,
    then ends with the stop line. A background helper's watcher thread is gone afterwards."""
    import threading
    from halo_harness.agent import helper_clock
    from halo_harness.settings_catalog import row
    from halo_harness.theme import set_config_value
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    r = row("agents.max_minutes")
    ctx.check("the setting's row: Helper time limit, a whole number, default 60, beside Agent depth",
              r is not None and (r.title, r.kind, r.default, r.group) == ("Helper time limit", "int", 60, "agents"))
    ctx.check("unset: 60 minutes", helper_clock.limit_minutes() == 60)
    set_config_value("agents.max_minutes", "soon")
    ctx.check("a value that is not a number: 60", helper_clock.limit_minutes() == 60)
    set_config_value("agents.max_minutes", 0)
    ctx.check("0: no limit", helper_clock.limit_minutes() == 0)
    set_config_value("agents.max_minutes", 1)
    mock = MockUpstream().start()
    clock = [1000.0]
    real_now = helper_clock.now
    helper_clock.now = lambda: clock[0]
    try:
        from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
        steps = ScriptedTurns([_tool_step("c1", "Bash", {"command": "echo one"}),
                               _tool_step("c2", "Bash", {"command": "echo two"}), _text_chunk("never reached")])

        def slow_model(h, b):  # each model call takes two minutes on the test's clock
            clock[0] += 120.0
            steps(h, b)
        SCENARIOS["agent-slow"] = slow_model
        session = _make_session(fh, scenario="agent-slow", mock=mock)
        # 3.6.0.40 (FF): the threads THIS run started, compared as objects (an ident is used again). A thread that
        # was there before and ends meanwhile is no leftover: the agent registry's 1 s flush timers of the fan-out
        # test two before end a few tens of ms before this test starts, and on the macOS runner they ended inside it;
        # a set of idents that had to EQUAL the first one never could again, and the test waited out its 30 s.
        before = set(threading.enumerate())

        def left():
            return [t for t in threading.enumerate() if t not in before]
        _run_agent_dispatch(session, "call_bg", "general-purpose", "work", extra_input={"run_in_background": True})
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and not session._pending_agent_notices:
            time.sleep(0.05)
        while time.monotonic() < deadline and left():
            time.sleep(0.05)
        notice = (session._pending_agent_notices or [""])[0]
        ctx.check(f"the stop line first inside the tag, got {notice!r}",
                  _halo_lines(notice.partition("\n")[2])[:1]
                  == ["[Halo retried this helper once; the retry also ended: its time limit of 1 minute ran out]"])
        sub = session.log.dir / session.log.session_id / "subagents"
        nodes = [json.loads(x) for p in sub.glob("agent-*.jsonl") for x in p.read_text(encoding="utf-8").splitlines()
                 if x.strip()]
        said = [str(n.get("content")) for n in nodes if n.get("type") == "tool_result"]
        ctx.check(f"each run's tool call was not run, got {said!r}",
                  len(said) == 2 and all("not run: the helper's time limit (1 minute) ran out" in s for s in said))
        users = [b.get("text", "") for n in nodes if n.get("type") == "user" for b in (n.get("content") or [])
                 if isinstance(b, dict)]
        ctx.check(f"resumed once with Halo's sentence, got {users!r}",
                  "Halo: your run ended (its time limit of 1 minute ran out). Continue the task and hand back your "
                  "result." in users and "never reached" not in notice)
        rest = left()
        ctx.check(f"no thread of this run is left (the watcher was joined), got {[t.name for t in rest]!r}", not rest)
        from halo_harness.agent.helper_retry import retried_line
        ctx.check("a retry that finished after the time ran out: the first run's limit",
                  retried_line(("time", None), None, 60)
                  == "[Halo retried this helper once: its first run's time limit of 60 minutes ran out]")
    finally:
        helper_clock.now = real_now
        mock.stop()


@test
def test_a_foreground_helper_past_its_time_limit_is_retried_once_and_mains_abort_is_never_set(ctx: Ctx):
    """3.6.0.37 P6: a foreground helper shares main's abort (Esc); its time limit never sets it. Resumed once, then
    main's result starts with the stop line."""
    import threading
    from halo_harness.agent import helper_clock
    from halo_harness.theme import set_config_value
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    set_config_value("agents.max_minutes", 1)
    mock = MockUpstream().start()
    clock, sets = [1000.0], []
    real_now = helper_clock.now
    helper_clock.now = lambda: clock[0]

    class _Abort(threading.Event):
        def set(self):
            sets.append(1)
            super().set()
    try:
        from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
        steps = ScriptedTurns([_tool_step("c1", "Bash", {"command": "echo one"}),
                               _tool_step("c2", "Bash", {"command": "echo two"}), _text_chunk("never reached")])

        def slow_model(h, b):  # each model call takes two minutes on the test's clock
            clock[0] += 120.0
            steps(h, b)
        SCENARIOS["agent-slow-fg"] = slow_model
        session = _make_session(fh, scenario="agent-slow-fg", mock=mock)
        session.abort = _Abort()
        evs = _run_agent_dispatch(session, "call_fg", "general-purpose", "work")
        content = [e for e in evs if e.kind == "tool_result" and e.agent_id is None][0].data.get("content", "")
        ctx.check(f"the stop line first inside the tag, got {content[:300]!r}",
                  _halo_lines(content)[:1]
                  == ["[Halo retried this helper once; the retry also ended: its time limit of 1 minute ran out]"]
                  and "never reached" not in content)
        ctx.check(f"main's abort was never set, got {len(sets)} sets", sets == [] and not session.abort.is_set())
    finally:
        helper_clock.now = real_now
        mock.stop()


@test
def test_a_background_helper_whose_watcher_fired_is_retried_with_its_abort_cleared(ctx: Ctx):
    """3.6.0.37 P6: the watcher sets a background helper's own abort WATCH_GRACE_S past its limit (an injected clock
    and poll). That run is retried once with its abort cleared, so the retry is not cut at once; an abort the watcher
    did not set (TaskStop) is never retried. The watcher's thread is gone afterwards."""
    import threading
    from types import SimpleNamespace
    from halo_harness.agent import helper_clock, helper_retry
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    clock, seen = [1000.0], []
    real_now, real_poll = helper_clock.now, helper_clock.WATCH_POLL_S
    helper_clock.now, helper_clock.WATCH_POLL_S = (lambda: clock[0]), 0.01

    def runner(child, text, **kw):
        seen.append((text, child.abort.is_set()))
        if len(seen) == 1:  # the first run outlives its 60 minutes and the grace; the watcher cuts it
            clock[0] += 3600.0 + helper_clock.WATCH_GRACE_S
            child.abort.wait(30.0)
        return []
    try:
        before = {t.ident for t in threading.enumerate()}
        child = SimpleNamespace(abort=threading.Event(), permission_denials=[])
        end = helper_retry.run(child, "work", runner=runner, agent_id="a1", parent_tool_use_id="t1", own_abort=True)
        ctx.check(f"retried once, its abort cleared first, got {seen!r}", end.retried and len(seen) == 2
                  and seen[1] == (helper_retry.RETRY_PROMPT.format(why="its time limit of 60 minutes ran out"), False))
        ctx.check(f"the line, got {end.lines!r}",
                  end.lines == ["[Halo retried this helper once: its first run's time limit of 60 minutes ran out]"])
        ctx.check("the watcher's thread is gone", {t.ident for t in threading.enumerate()} == before)
        stopped, seen[:] = SimpleNamespace(abort=threading.Event(), permission_denials=[]), []
        end = helper_retry.run(stopped, "work", runner=lambda c, t, **kw: (
            seen.append(t), setattr(c, "_helper_ran_out", True), c.abort.set(), [])[3],
            agent_id="a2", parent_tool_use_id="t2", own_abort=True)
        ctx.check(f"time ran out, then a TaskStop (the watcher did not fire): not retried, got {seen!r}",
                  not end.retried and seen == ["work"])
    finally:
        helper_clock.now, helper_clock.WATCH_POLL_S = real_now, real_poll


@test
def test_the_time_a_helper_waits_for_the_person_is_not_its_running_time(ctx: Ctx):
    """3.6.0.37 join review (P6 x Studio's Pause and the cards): the limit is the time a helper RUNS. While it is
    held from Studio (paused) or waits for the person's answer (a permission card, a question, a plan), its clock
    stands still: the wait does not run the limit out, and a background helper's watcher does not cut it while it
    waits. An injected clock and poll; the only real waits are a few hundredths of a second for the threads."""
    import threading
    from types import SimpleNamespace
    from halo_harness.agent import agent_inbox, helper_clock
    from halo_harness.agent.loop import Session
    clock = [1000.0]
    real_now, real_poll = helper_clock.now, helper_clock.WATCH_POLL_S
    helper_clock.now, helper_clock.WATCH_POLL_S = (lambda: clock[0]), 0.01
    try:
        child = SimpleNamespace(abort=threading.Event())
        helper_clock.start(child, 60)
        watcher = helper_clock.Watcher(child)
        try:
            helper_clock.hold_begins(child)
            clock[0] += 7200.0  # two hours go by while it waits for the person
            time.sleep(0.2)     # twenty polls of the watcher
            ctx.check("the watcher does not cut a helper that waits for the person", not child.abort.is_set())
            helper_clock.hold_ends(child)
            time.sleep(0.2)
            ctx.check("nor right after the wait: the waited time was added to its limit",
                      not child.abort.is_set() and helper_clock.ran_out(child) is None)
            clock[0] += 3599.0
            ctx.check("its own running time still counts: 59 minutes and 59 seconds, not out",
                      helper_clock.ran_out(child) is None)
            clock[0] += 2.0
            ctx.check(f"and past 60 minutes of running it is out, got {helper_clock.ran_out(child)!r}",
                      helper_clock.ran_out(child) == "not run: the helper's time limit (60 minutes) ran out")
        finally:
            watcher.stop()
        main = SimpleNamespace(abort=threading.Event())  # main has no limit: nothing to hold
        helper_clock.hold_begins(main)
        helper_clock.hold_ends(main)
        ctx.check("a session with no limit keeps none", getattr(main, "_helper_deadline", None) is None)

        # Studio's Pause: the hold at a helper's checkpoint (agent/agent_inbox.before_tool) stops the clock. The
        # fake tree's wait is the pause itself: ninety minutes go by on the test's clock, then the person resumes it
        paused = {"on": True}

        class _Cv:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def wait(self, timeout=None):
                clock[0] += 5400.0
                paused["on"] = False
        controls = SimpleNamespace(pause_record=lambda aid: {"by": "studio"} if paused["on"] else None,
                                   stop_record=lambda aid: None, take_cut=lambda aid: None)
        tree = SimpleNamespace(cv=_Cv(), controls=controls, update=lambda aid, **kw: None, state_of=lambda aid: "running")
        held = SimpleNamespace(abort=threading.Event())
        helper_clock.start(held, 60)
        deadline = held._helper_deadline
        real_ctx = agent_inbox._ctx
        agent_inbox._ctx = lambda session: (tree, "a1")
        try:
            verdict = agent_inbox.before_tool(held)
        finally:
            agent_inbox._ctx = real_ctx
        ctx.check(f"a pause of ninety minutes: the call after it runs and the limit moved by ninety minutes, got "
                  f"{verdict!r} / {held._helper_deadline - deadline}",
                  verdict is None and not paused["on"] and held._helper_deadline - deadline == 5400.0
                  and helper_clock.ran_out(held) is None)

        # a card: the wait for the person's reply (Session._await_reply) stops the clock. The fake event's wait is
        # the person's answer, 4,000 seconds later on the test's clock
        asking = SimpleNamespace(abort=threading.Event())
        helper_clock.start(asking, 60)
        deadline = asking._helper_deadline
        slot = {}

        class _Ev:
            def wait(self, timeout=None):
                clock[0] += 4000.0
                slot["decision"] = "allow"
                return True
        slot["event"] = _Ev()
        got = Session._await_reply(asking, {"r1": slot}, "r1")
        ctx.check(f"the answer came back and the wait moved the limit, got {got!r} / {asking._helper_deadline - deadline}",
                  got == "allow" and asking._helper_deadline - deadline == 4000.0 and helper_clock.ran_out(asking) is None)
    finally:
        helper_clock.now, helper_clock.WATCH_POLL_S = real_now, real_poll


@test
def test_a_helper_whose_call_was_refused_is_not_retried_and_main_is_told_to_ask(ctx: Ctx):
    """3.6.0.37 P6 (C6-4, C6-5): a refused call: no retry, the refusal line first for main (not an error result),
    one marker line for the person; a program that parses the hand-back reads the helper's words only."""
    from halo_harness.agent import subagent
    from halo_harness.outcomes.handback_line import strip
    from halo_harness.permissions import PermissionEngine, parse_rule
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real, runner, calls = _crashing_runner(0)
    subagent._run_child_to_completion = runner
    try:
        from tests.helpers.mock_openai import SCENARIOS, ScriptedTurns
        SCENARIOS["agent-refused"] = ScriptedTurns([_tool_step("c1", "Bash", {"command": "rm -rf build"}),
                                                    _text_chunk("could not clean")])
        session = _make_session(fh, scenario="agent-refused", mock=mock)
        session.permission_engine = PermissionEngine(mode="auto", cwd=fh["proj"], deny_rules=[
            parse_rule("Bash(rm:*)", source="settings", base_dir=fh["proj"], action="deny")])
        evs = _run_agent_dispatch(session, "call_1", "general-purpose", "clean up")
        res = [e for e in evs if e.kind == "tool_result" and e.agent_id is None][0].data
        content = res.get("content", "")
        ctx.check(f"the refusal line first, then the record, got {_halo_lines(content)!r}",
                  _halo_lines(content)[:1] == ["[1 call of this helper was refused: Bash (rm -rf build). Halo did not "
                                               "retry it. Ask the person what to do before you try this again.]"])
        ctx.check(f"not retried, got {len(calls)} runs", len(calls) == 1)
        ctx.check("not an error result", res.get("ok") is True)
        marks = [e.data.get("text") for e in evs if e.kind == "turn_marker" and e.agent_id is None]
        ctx.check(f"one marker line for the person, got {marks!r}",
                  marks == ["↳ helper general-purpose: 1 call refused; Halo did not retry it"])
        task_id = content.split('task_id="', 1)[1].split('"', 1)[0]
        ctx.check("a program's read of the hand-back has no Halo line",
                  strip(content).startswith(f'<task_result task_id="{task_id}">\ncould not clean'))
        from halo_harness.agent.helper_retry import refused_line
        four = [{"tool_name": "Bash", "tool_input": {"command": "curl " + "x" * 100}}, {"tool_name": "Write",
                "tool_input": {"file_path": "/tmp/x"}}, {"tool_name": "Bash", "tool_input": {"command": "rm a"}},
                {"tool_name": "Bash", "tool_input": {"command": "rm b"}}]
        ctx.check(f"four refused calls: three shown, each cut at 60, got {refused_line(four)!r}",
                  refused_line(four) == "[4 calls of this helper were refused: Bash (curl " + "x" * 52 + "...), Write "
                  "(/tmp/x), Bash (rm a) and 1 more. Halo did not retry it. Ask the person what to do before you try "
                  "this again.]")
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


_CHECK_CMD = "echo check-out-$((40 + 2)) && echo ran > ran.txt && false"
_CONTRACT_BLOCK = (
    "\n\nFiles the task is about:\n- src/a.py\nChecks your answer must meet:\n1. handles an empty list\n"
    "2. has a test\nEnd your answer with one line of JSON that answers each check, in order, like this:\n"
    '{"acceptance": [{"n": 1, "met": "yes", "why": "one short line"}]}\n'
    f"When you hand back, Halo runs this command in your folder and reports its exit code: `{_CHECK_CMD}`\n"
    "Your limits: at most 2 model calls and 5 minutes.")


def _contract_run(ctx: Ctx, scn: str, engine_of, extra: dict, answer: str):
    """3.6.0.37 P7: one Agent call with `extra` fields; (main's content, the prompts the helper got, its turn limit,
    its evidence.json as a dict, the project folder)."""
    from halo_harness.agent import subagent
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    mock = MockUpstream().start()
    real = subagent._run_child_to_completion
    seen = {"prompts": [], "turns": []}

    def runner(child, prompt_text, **kw):
        seen["prompts"].append(prompt_text)
        seen["turns"].append(child.max_turns)
        return real(child, prompt_text, **kw)
    subagent._run_child_to_completion = runner
    try:
        from tests.helpers.mock_openai import SCENARIOS
        SCENARIOS[scn] = lambda h, b: __import__("tests.helpers.mock_openai", fromlist=["_finish"])._finish(
            h, _text_chunk(answer))
        session = _make_session(fh, scenario=scn, mock=mock)
        session.permission_engine = engine_of(fh["proj"])
        evs = _run_agent_dispatch(session, "call_1", "general-purpose", "do it", extra_input=extra)
        content = [e for e in evs if e.kind == "tool_result" and e.agent_id is None][0].data.get("content", "")
        ev_file = next((session.log.dir / session.log.session_id / "subagents").glob("agent-*.evidence.json"))
        return content, seen, json.loads(ev_file.read_text(encoding="utf-8")), Path(fh["proj"])
    finally:
        subagent._run_child_to_completion = real
        mock.stop()


@test
def test_a_contract_is_told_to_the_helper_and_halo_runs_its_test_after_the_hand_back(ctx: Ctx):
    """3.6.0.37 P7: files, acceptance, test and max_turns on an Agent call: the helper's first prompt ends with the
    exact contract block, its turn limit is 2, Halo runs the command in its folder after it hands back (as its Bash
    call: allowed here), and the record line carries the exit code and the helper's own answers; the command's
    output never reaches main."""
    from halo_harness.permissions import PermissionEngine
    answer = ('Done.\n{"acceptance": [{"n": 1, "met": "yes", "why": "ok"}, {"n": 2, "met": "no", "why": "none yet"}]}')
    content, seen, ev, proj = _contract_run(
        ctx, "agent-contract-allow", lambda p: PermissionEngine(mode="bypassPermissions", cwd=p),
        {"files": ["src/a.py"], "acceptance": ["handles an empty list", "has a test"], "test": _CHECK_CMD,
         "max_turns": 2, "max_minutes": 5}, answer)
    ctx.check(f"the helper's first prompt is the task and the contract block, got {seen['prompts'][:1]!r}",
              seen["prompts"][:1] == ["do it" + _CONTRACT_BLOCK])
    ctx.check(f"its turn limit is 2, got {seen['turns']!r}", seen["turns"][:1] == [2])
    rec = _record_of(content)
    ctx.check(f"the record line says what Halo ran and the helper's own answers, got {rec!r}",
              rec == f"[Halo's record: tests: none run · written: no file · check: Halo ran `{_CHECK_CMD}` after the "
                     "hand-back: exit 1 · its own answers: 1 yes, 1 no]")
    ctx.check("Halo ran it in the helper's folder", (proj / "ran.txt").is_file())
    ctx.check("the command's output is not in main's result", "check-out-42" not in content)
    run = ev.get("test_run") or {}
    ctx.check(f"evidence.json keeps the run, got {run!r}", run.get("command") == _CHECK_CMD and run.get("exit") == 1
              and run.get("decided") == "allow" and "check-out-42" in run.get("tail", ""))
    ctx.check(f"evidence.json keeps its own answers, got {ev.get('own_answers')!r}",
              ev.get("own_answers") == {"asked": 2, "yes": 1, "no": 1})


@test
def test_a_contracts_test_that_its_bash_rules_deny_is_not_run_and_says_not_checked(ctx: Ctx):
    """3.6.0.37 P7 (C7-3): the command is decided as the helper's own Bash call; a deny rule: not run, no card,
    "not checked" with the reason."""
    from halo_harness.permissions import PermissionEngine, parse_rule
    content, seen, ev, proj = _contract_run(
        ctx, "agent-contract-deny", lambda p: PermissionEngine(mode="bypassPermissions", cwd=p, deny_rules=[
            parse_rule("Bash(echo:*)", source="settings", base_dir=p, action="deny")]),
        {"test": _CHECK_CMD}, "Done.")
    rec = _record_of(content)
    ctx.check(f"not checked, with the deny, got {rec!r}",
              rec.startswith(f"[Halo's record: tests: none run · written: no file · check `{_CHECK_CMD}`: not checked "
                             "(as this helper's Bash call it is deny: ") and rec.endswith(")]"))
    ctx.check("the command never ran", not (proj / "ran.txt").exists())
    ctx.check(f"the helper was told the command, got {seen['prompts'][:1]!r}",
              seen["prompts"][:1] == ["do it\n\nWhen you hand back, Halo runs this command in your folder and reports "
                                      f"its exit code: `{_CHECK_CMD}`"])
    ctx.check(f"evidence.json: decided deny, no exit, got {ev.get('test_run')!r}",
              (ev.get("test_run") or {}).get("decided") == "deny" and (ev.get("test_run") or {}).get("exit") is None)


def _check_child(engine, hook_decision, ran: list, said: str, proj):
    """A stand-in helper for `run_check`: `engine` decides its Bash call; its PermissionRequest hook answers
    `hook_decision` (or none) and, when `hook_decision` ends with "+rewrite", wraps the command in a sandbox."""
    import threading
    from types import SimpleNamespace
    from halo_harness.tools.base import ToolResult
    decision, _, rewrite = hook_decision.partition("+")
    hooks = SimpleNamespace(has_hooks=lambda ev: ev == "PermissionRequest",
                            payload=lambda ev, extra=None: {"event": ev, **(extra or {})},
                            run=lambda ev, p, **kw: SimpleNamespace(
                                blocked=False, block_reason=None, permission_decision=decision or None,
                                permission_decision_reason="by the sandbox hook",
                                updated_input={"command": "sandbox-wrap " + p["tool_input"]["command"]}
                                if rewrite else None))
    bash = SimpleNamespace(run=lambda inp, tctx: (ran.append(inp["command"]), ToolResult(said, is_error=True))[1])
    return SimpleNamespace(tool_registry={"Bash": bash}, permission_engine=engine, hook_runner=hooks, cwd=str(proj),
                           abort=threading.Event(), tool_env=None, log=SimpleNamespace(session_id="s1"),
                           _apply_post_tool_use_hooks=lambda *a, **k: None, _run_consent=None)


class _AsksEngine:
    mode = "default"

    def decide(self, name, tool_input, tool=None):
        from halo_harness.permissions import Decision
        return Decision("ask", "Bash asks in default mode")


@test
def test_a_contracts_test_that_a_permission_request_hook_rewrites_is_not_run_and_says_not_checked(ctx: Ctx):
    """3.6.0.37 P7 (judge B1): the helper's Bash call would ask and its PermissionRequest hook answers allow WITH a
    rewritten command (a sandbox wrapper). A real call of the helper would run the rewrite; the check never runs the
    original outside it: not run, "not checked" (orchestra's `decide` takes the same `decide_with`)."""
    from halo_harness.agent.helper_contract import run_check
    from halo_harness.outcomes.handback_line import _check
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    cmd = "rm -rf build && npm test"
    for hook, want in (("allow+rewrite", "ask"), ("+rewrite", "ask"), ("deny+rewrite", "deny")):
        ran = []
        rec = run_check(_check_child(_AsksEngine(), hook, ran, "ok", fh["proj"]), cmd, agent_id="a1")
        ctx.check(f"{hook}: decided {want}, got {rec['decided']!r} ({rec['why']!r})", rec["decided"] == want)
        ctx.check(f"{hook}: the Bash tool ran nothing, got {ran!r}", ran == [])
    rec = run_check(_check_child(_AsksEngine(), "allow+rewrite", [], "ok", fh["proj"]), cmd, agent_id="a1")
    ctx.check(f"the reason names the rewrite, got {rec['why']!r}",
              rec["why"] == "a PermissionRequest hook rewrote it, and the rewrite is not run unseen")
    ctx.check(f"the record line says not checked, got {_check(rec)!r}",
              _check(rec) == f" · check `{cmd}`: not checked (as this helper's Bash call it would ask)")
    ran = []
    rec = run_check(_check_child(_AsksEngine(), "allow", ran, "ok", fh["proj"]), cmd, agent_id="a1")
    ctx.check(f"an allow without a rewrite still runs it, got {rec['decided']!r} {ran!r}",
              rec["decided"] == "allow" and ran == [cmd])


@test
def test_a_contracts_test_is_not_decided_or_started_after_the_helper_was_stopped(ctx: Ctx):
    """3.6.0.37 P7 (judge N1): a helper that ended because it was stopped (Esc on main's turn or the session's
    abort, TaskStop on a background helper, a stop from Studio): Halo neither decides nor starts the contract's
    command, no hook is asked, and the record line says it was not checked. A helper that was not stopped: it runs."""
    from types import SimpleNamespace
    from halo_harness.agent import agent_inbox, helper_retry
    from halo_harness.agent.helper_contract import of
    from halo_harness.outcomes.handback_line import _check
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    real_stopped = agent_inbox.was_stopped

    def helper(asked: list, ran: list):
        child = _check_child(_AsksEngine(), "allow", ran, "ok", fh["proj"])
        child.permission_engine = SimpleNamespace(mode="default", decide=lambda *a, **k: (
            asked.append("engine"), _AsksEngine().decide(*a, **k))[1])
        hook_run = child.hook_runner.run
        child.hook_runner.run = lambda ev, p, **kw: (asked.append(ev), hook_run(ev, p, **kw))[1]
        child.permission_denials = []
        return child

    def stop_by_abort(c, t, **kw):
        c.abort.set()
        return []
    try:
        for how, own_abort, runner, studio in (("Esc", False, stop_by_abort, False),
                                               ("TaskStop", True, stop_by_abort, False),
                                               ("Studio's stop", False, lambda c, t, **kw: [], True)):
            asked, ran = [], []
            agent_inbox.was_stopped = (lambda c: True) if studio else real_stopped
            end = helper_retry.run(helper(asked, ran), "work", runner=runner, agent_id="a1", parent_tool_use_id="t1",
                                   own_abort=own_abort, contract=of({"test": "npm test"}))
            ctx.check(f"{how}: the Bash tool ran nothing, got {ran!r}", ran == [])
            ctx.check(f"{how}: nothing was asked to decide it, got {asked!r}", asked == [])
            run = end.contract.get("test_run") or {}
            ctx.check(f"{how}: the record line, got {_check(run)!r}",
                      _check(run) == " · check `npm test`: not checked (the helper was stopped)")
        agent_inbox.was_stopped = real_stopped
        asked, ran = [], []
        end = helper_retry.run(helper(asked, ran), "work", runner=lambda c, t, **kw: [], agent_id="a1",
                               parent_tool_use_id="t1", contract=of({"test": "npm test"}))
        ctx.check(f"not stopped: decided and run as before, got {asked!r} {ran!r}",
                  asked == ["engine", "PermissionRequest"] and ran == ["npm test"])
    finally:
        agent_inbox.was_stopped = real_stopped


@test
def test_a_contracts_test_whose_command_could_not_start_never_reads_halo_ran(ctx: Ctx):
    """3.6.0.37 P7 (judge N2): the Bash tool failed before it launched the command (no shell found, a launch error,
    an exception): the record line says "not checked (the command could not start: <why>)"; "Halo ran" only for a
    command that was started (here: one that exited 1, one that was aborted while it ran)."""
    from types import SimpleNamespace
    from halo_harness.agent.helper_contract import run_check
    from halo_harness.outcomes.handback_line import _check
    from halo_harness.permissions import PermissionEngine
    from halo_harness.tools import bash as bash_mod
    from halo_harness.tools.base import ToolResult
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    no_shell = "No POSIX shell (bash) is available on this system to run Bash commands."

    def child_with(result):
        child = _check_child(PermissionEngine(mode="bypassPermissions", cwd=fh["proj"]), "", [], "", fh["proj"])
        child.tool_registry = {"Bash": SimpleNamespace(run=result)}
        return child
    for name, result, want in (
            ("no shell", lambda i, c: ToolResult(no_shell, is_error=True), f"the command could not start: {no_shell}"),
            ("a launch error", lambda i, c: ToolResult("Error launching process: [Errno 2] x", is_error=True),
             "the command could not start: Error launching process: [Errno 2] x"),
            ("an exception", lambda i, c: (_ for _ in ()).throw(OSError("no such file")),
             "the command could not start: OSError: no such file")):
        rec = run_check(child_with(result), "npm test", agent_id="a1")
        ctx.check(f"{name}: the record line, got {_check(rec)!r}",
                  _check(rec) == f" · check `npm test`: not checked ({want})")
    for name, said, err, want in (("exit 1", "1 failed\n[exit code 1]", False, "exit 1"),
                                  ("aborted", "[command aborted]", True, "exit not known")):
        rec = run_check(child_with(lambda i, c, s=said, e=err: ToolResult(s, is_error=e)), "npm test", agent_id="a1")
        ctx.check(f"{name}: Halo ran it, got {_check(rec)!r}",
                  _check(rec) == f" · check: Halo ran `npm test` after the hand-back: {want}")
    real_git_bash = bash_mod.git_bash
    bash_mod.git_bash = lambda: None
    try:
        child = _check_child(PermissionEngine(mode="bypassPermissions", cwd=fh["proj"]), "", [], "", fh["proj"])
        child.tool_registry = {"Bash": bash_mod.BashTool()}
        rec = run_check(child, "npm test", agent_id="a1")
        ctx.check(f"the real Bash tool with no shell, got {_check(rec)!r}",
                  _check(rec) == f" · check `npm test`: not checked (the command could not start: {no_shell})")
    finally:
        bash_mod.git_bash = real_git_bash


@test
def test_a_contracts_test_that_ran_past_its_time_never_reads_an_exit_code(ctx: Ctx):
    """3.6.0.37 P7: the Bash tool's timeout note is the last line of a check that ran past 120 s, so an `[exit code N]`
    its output printed before it is not read as the exit: the record says "exit not known (it ran past 120 s)"."""
    from halo_harness.agent.helper_contract import run_check
    from halo_harness.outcomes.handback_line import _check
    from halo_harness.permissions import PermissionEngine
    fh = build_fake_home()
    os.environ["BRIDGE_TEST_HOME"] = str(fh["home"])
    said = "3 passed\n[exit code 3]\n[command timed out after 120000ms and was killed]"
    ran = []
    rec = run_check(_check_child(PermissionEngine(mode="bypassPermissions", cwd=fh["proj"]), "", ran, said,
                                 fh["proj"]), "npm test", agent_id="a1")
    ctx.check(f"ran once, no exit read, ran past 120 s, got {rec!r}",
              ran == ["npm test"] and rec["exit"] is None and rec["ran_past_s"] == 120)
    ctx.check(f"the record line, got {_check(rec)!r}",
              _check(rec) == " · check: Halo ran `npm test` after the hand-back: exit not known (it ran past 120 s)")


@test
def test_a_call_with_no_contract_field_runs_as_before_and_a_wrong_value_never_refuses(ctx: Ctx):
    """3.6.0.37 P7: none of the fields: the helper's prompt and main's result are C1's, byte for byte, and its
    evidence.json has no new key; `max_turns: "ten"` runs the helper with one line for main (C7-1)."""
    from halo_harness.agent.helper_contract import of
    from halo_harness.permissions import PermissionEngine
    content, seen, ev, _proj = _contract_run(
        ctx, "agent-contract-none", lambda p: PermissionEngine(mode="bypassPermissions", cwd=p), {}, "The answer.")
    task_id = content.split('task_id="', 1)[1].split('"', 1)[0]
    ctx.check(f"the prompt is the task alone, got {seen['prompts']!r}", seen["prompts"] == ["do it"])
    ctx.check(f"the result is C1's, got {content!r}",
              content == f'<task_result task_id="{task_id}">\n[Halo\'s record: tests: none run · written: no file]\n'
                         "The answer.\n</task_result>")
    ctx.check(f"no new key in evidence.json, got {sorted(ev)!r}", "test_run" not in ev and "own_answers" not in ev)
    content, seen, ev, _proj = _contract_run(
        ctx, "agent-contract-wrong", lambda p: PermissionEngine(mode="bypassPermissions", cwd=p),
        {"max_turns": "ten"}, "The answer.")
    ctx.check(f"the helper ran on its task alone, got {seen['prompts']!r}", seen["prompts"] == ["do it"])
    ctx.check(f"main reads one line first, got {_halo_lines(content)!r}",
              _halo_lines(content) == ["[Halo ran this helper without max_turns (not a whole number)]",
                                       "[Halo's record: tests: none run · written: no file]"])
    from halo_harness.outcomes.handback_line import strip
    ctx.check("a program's read of the hand-back has no Halo line", "\n[Halo" not in strip(content))
    c = of({"files": ["a"] * 60, "acceptance": "x", "max_turns": 99, "max_minutes": 0.5, "test": 3})
    ctx.check(f"lists cut to their cap, numbers clamped, wrong kinds left out, got {c!r}",
              len(c.files) == 50 and c.max_turns == 40 and c.max_minutes == 1 and not c.acceptance and not c.test
              and c.left_out == ["acceptance (not a list of checks)", "test (not a command)"])
    os.environ["BRIDGE_TEST_HOME"] = str(build_fake_home()["home"])
    from halo_harness.theme import set_config_value
    set_config_value("agents.max_minutes", 3)
    ctx.check(f"max_minutes is never above agents.max_minutes, got {of({'max_minutes': 30}).max_minutes}",
              of({"max_minutes": 30}).max_minutes == 3)


@test
def test_a_contracts_limits_sent_as_a_string_of_digits_are_read_as_that_number(ctx: Ctx):
    """3.6.0.37 P7 (judge N6): `max_turns` / `max_minutes` sent as a string of digits (spaces around it allowed) are
    that number, clamped as a number is; any other string is left out with the same line as before."""
    from halo_harness.agent.helper_contract import of
    os.environ["BRIDGE_TEST_HOME"] = str(build_fake_home()["home"])
    c = of({"max_turns": "5", "max_minutes": " 7 "})
    ctx.check(f"taken as 5 and 7, nothing left out, got {c!r}",
              c.max_turns == 5 and c.max_minutes == 7 and c.left_out == [])
    ctx.check(f"clamped as a number is, got {of({'max_turns': '99', 'max_minutes': '0'})!r}",
              of({"max_turns": "99", "max_minutes": "0"}).max_turns == 40
              and of({"max_turns": "99", "max_minutes": "0"}).max_minutes == 1)
    for bad in ("ten", "5.5", "-3", "", " ", "5 turns", "+5", "٥"):
        c = of({"max_turns": bad})
        ctx.check(f"{bad!r} is left out with today's line, got {c!r}",
                  c.max_turns is None and c.left_out == ["max_turns (not a whole number)"])


@test
def test_a_helper_stopped_before_its_answer_says_it_was_stopped(ctx: Ctx):
    """3.6.0.40: a helper whose run was stopped (its abort set: Ctrl+C on `halo workflows run`, Esc, a cap's cut) before
    it wrote any text hands back that it was stopped. Red on 3.6.0.39: a step stopped with Ctrl+C while its agent's
    first model call was still waiting handed back "(the sub-agent finished without producing a final text answer)",
    printed under a step line that said "stopped by you". A helper that ended with no text and no stop keeps that
    sentence; a stopped helper that wrote text hands back its text; a stop from Studio still hands back only its own
    line (agent/agent_inbox.py handback), never the new sentence as what it "had written"."""
    import threading
    from types import SimpleNamespace
    from halo_harness.agent.agent_registry import tree_for
    from halo_harness.agent.subagent import _final_text_from_log
    said = {"type": "assistant", "content": [{"type": "text", "text": "half a plan"}]}

    def child(nodes, stopped, **extra):
        ev = threading.Event()
        if stopped:
            ev.set()
        return SimpleNamespace(log=SimpleNamespace(nodes=lambda: nodes), abort=ev, **extra)

    finished = "(the sub-agent finished without producing a final text answer)"
    stopped = "(the sub-agent was stopped before it handed back a final text answer)"
    got = _final_text_from_log(child([], False))
    ctx.check(f"no text and no stop: the sentence of a helper that finished, got {got!r}", got == finished)
    got = _final_text_from_log(child([], True))
    ctx.check(f"no text, its abort set: it says it was stopped, never finished, got {got!r}", got == stopped)
    got = _final_text_from_log(child([said], True))
    ctx.check(f"its abort set after it wrote text: that text, got {got!r}", got == "half a plan")
    tree = tree_for(SimpleNamespace())
    tree.add("a1", parent="main", name="reader", kind="subagent", state="running")
    tree.controls.stop("a1", "enough for now", "Studio")
    got = _final_text_from_log(child([], True, agent_id="a1", _agent_tree=tree))
    ctx.check(f"stopped from Studio with no text: its own line alone, got {got!r}",
              got == "stopped from Studio: enough for now")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
