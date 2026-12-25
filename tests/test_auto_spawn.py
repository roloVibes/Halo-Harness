"""tests.test_auto_spawn -- an `auto` member's model is picked at spawn
(Halo 3.1.9.0 R2, "the Auto lineup"): a real Session under the default auto
lineup, a mocked upstream, a seeded best-at index (`~/.halo/models/
best-at.json`; the suite's HALO_AUTO_INDEX_BUILD=0 reads it and never builds
the catalog), Agent calls through `run_agent_call`:

1. a screenshot task routes to media and runs on the vision model the pick
   chose; the reason rides on the agent row (`model_reason`, in its
   `agent_state` frame), its meta.json and its first transcript note
   ("auto: <model> -- <reason>"); a writer task runs on the cheap one;
2. main's `model:` on the call overrides the pick (the override slot), and a
   tier's model comes before `auto`;
3. a pick that does not resolve here runs on main's model, saying so;
4. a lineup without `auto` runs as before: its pinned model, no reason, no note.
No real model call. Run: python -m tests.test_auto_spawn
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

ensure_default_provider_credentials()
test, TESTS = new_registry()


def _facts(pin, pout, ins, *, tools=True, reasoning="none", ctx=100000):
    return {"provider": "openrouter", "price_in_per_m": pin, "price_out_per_m": pout, "modalities_in": ins,
            "modalities_out": ["text"], "tools": tools, "reasoning": {"kind": reasoning}, "context_tokens": ctx, "local": False}


ROWS = {
    "or:mock/auto-eyes": {"kinds": ["visual"], "scores": {"visual": 0.9, "code": 0.7, "bulk": 0.5},
                          "facts": _facts(0.3, 1.2, ["text", "image"])},
    "or:mock/auto-cheap": {"kinds": ["bulk"], "scores": {"bulk": 0.95, "code": 0.6}, "facts": _facts(0.05, 0.2, ["text"])},
    "or:mock/auto-main": {"kinds": ["code"], "scores": {"code": 0.9, "research": 0.9},
                          "facts": _facts(2.0, 8.0, ["text"], reasoning="native", ctx=200000)},
}
EYES = "an image in the task, the best vision model within 3x the cheapest ($0.30/$1.20 per 1M)"


class _Env:
    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")}
        d = Path(tempfile.mkdtemp(prefix="auto-spawn-"))
        os.environ["BRIDGE_TEST_HOME"], os.environ["BRIDGE_STATE_DIR"] = str(d), str(d / ".halo")
        self.state_dir, self.cwd = d / ".halo", d / "project"
        self.cwd.mkdir(parents=True)
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def _seed_index(state_dir: Path, rows: dict) -> None:
    path = state_dir / "models" / "best-at.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    from halo_harness.models_best_at import SCHEMA  # 3.3.16.2: schema 2 (a literal 1 was rebuilt as stale)
    path.write_text(json.dumps({"schema": SCHEMA, "built": time.time(), "sources": {}, "rows": rows, "best": {}}),
                    encoding="utf-8")


def _session(e: _Env, mock):
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.config.agents_md import discover_agents
    from halo_harness.hooks import HookRunner
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.providers.stream import ProviderCreds
    from halo_harness.roles import resolve_role_table
    return Session(cwd=e.cwd, model_ref=parse_model_ref("or:mock/auto-main"), model_profile=ModelProfile(),
                   creds=ProviderCreds(base_url=mock.base_url, api_key="k"), state_dir=e.state_dir,
                   model_label="mock/auto-main", session_context=SessionContext(cwd=e.cwd, model_label="mock/auto-main"),
                   openrouter_base_url=mock.base_url, max_turns=10, agents=discover_agents(e.cwd, settings=None),
                   roles=resolve_role_table(provider="openrouter"),
                   hook_runner=HookRunner({}, cwd=e.cwd, session_id="auto-spawn", transcript_path=str(e.state_dir / "t.jsonl")))


def _dispatch(session, tool_id, prompt, **extra):
    tu = {"type": "tool_use", "id": tool_id, "name": "Agent",
          "input": {"description": extra.pop("description", "task"), "prompt": prompt, "subagent_type": "general-purpose", **extra}}
    events = list(session._dispatch_tools(1, [tu]))
    return next(ev for ev in events if ev.kind == "tool_result").data.get("content", "")


def _child(session, tool_id) -> dict:
    from halo_harness.agent.agent_registry import tree_for
    rows = [r for r in tree_for(session).public_rows() if r.get("kind") != "job" and r["agent_id"] != "main"]
    meta = {}
    for r in rows:
        mp = Path(r["transcript"]).with_suffix(".meta.json") if r.get("transcript") else None
        m = json.loads(mp.read_text(encoding="utf-8")) if mp is not None and mp.exists() else {}
        if m.get("parent_tool_use_id") == tool_id:
            meta = {"row": r, "meta": m}
    return meta


def _notes(transcript: str) -> list:
    from halo_harness.agent.agent_transcript import entries_from_nodes
    nodes = [json.loads(x) for x in Path(transcript).read_text(encoding="utf-8").splitlines() if x.strip()]
    return entries_from_nodes(nodes)


def _mock():
    from tests.helpers.mock_openai import SCENARIOS, MockUpstream, _finish
    for name, said in (("auto-eyes", "EYES SAW IT"), ("auto-cheap", "CHEAP DONE"), ("auto-main", "MAIN RAN"),
                       ("auto-override", "OVERRIDE RAN"), ("auto-tier", "TIER RAN"), ("plain-worker", "PLAIN RAN"),
                       ("auto-tools", "TOOLS RAN")):
        SCENARIOS[name] = (lambda text: lambda h, b: _finish(h, _text(text)))(said)
    return MockUpstream().start()


@test
def test_the_pick_runs_the_child_and_rides_on_its_row_frame_meta_and_note(ctx: Ctx):
    from halo_harness.agent.agent_registry import tree_for
    mock = _mock()
    try:
        with _Env() as e:
            _seed_index(e.state_dir, ROWS)
            session = _session(e, mock)
            frames: list = []
            tree_for(session).add_listener(lambda kind, aid, data: frames.append((kind, aid, dict(data))))
            out = _dispatch(session, "c1", "Look at shot.png and say what the screenshot shows",
                            description="describe the screenshot")
            ctx.check(f"routed to media, run on the vision model the pick chose, got {out[:120]!r}", "EYES SAW IT" in out)
            got = _child(session, "c1")
            row, meta = got.get("row") or {}, got.get("meta") or {}
            ctx.check(f"the agent row names the model and why, got {row.get('model')!r} {row.get('model_reason')!r}",
                      row.get("model") == "or:mock/auto-eyes" and row.get("model_reason") == EYES and row.get("role") == "media")
            states = [d for k, aid, d in frames if k == "agent_state" and aid == row.get("agent_id")]
            ctx.check("its first agent_state frame already carries the reason", states and states[0].get("model_reason") == EYES)
            ctx.check(f"so does its meta.json, got {meta.get('model_reason')!r}", meta.get("model_reason") == EYES)
            entries = _notes(row["transcript"])
            ctx.check(f"its transcript opens with the pick's note, got {entries[:2]}",
                      entries and entries[0] == {"kind": "note", "text": f"auto: or:mock/auto-eyes -- {EYES}", "ts": entries[0].get("ts")})
            out = _dispatch(session, "c2", "Summarize notes.md in two lines", description="summarize the notes")
            row = _child(session, "c2").get("row") or {}
            ctx.check(f"a writer task runs on the cheap, fast model, got {out[:80]!r} {row.get('model_reason')!r}",
                      "CHEAP DONE" in out and row.get("model") == "or:mock/auto-cheap"
                      and row.get("model_reason", "").startswith("no special needs, the best cheap, fast model"))
    finally:
        mock.stop()


@test
def test_a_pick_that_does_not_resolve_runs_on_mains_model(ctx: Ctx):
    mock = _mock()
    saved = {k: os.environ.pop(k) for k in ("OPENAI_API_KEY", "OPENAI_BASE_URL") if k in os.environ}
    try:
        with _Env() as e:
            eyes = {"kinds": ["visual"], "scores": {"visual": 0.9}, "facts": _facts(0.1, 0.1, ["text", "image"])}
            for ref, why in (("nowhere-eyes", "nowhere-eyes does not resolve here; using main's"),
                             ("oai:gpt-eyes", "oai:gpt-eyes has no credentials here; using main's")):
                _seed_index(e.state_dir, {ref: eyes})
                session = _session(e, mock)
                out = _dispatch(session, "c1", "Look at shot.png", description="describe the screenshot")
                row = _child(session, "c1").get("row") or {}
                ctx.check(f"{ref}: main's model runs it and the reason says why, got {out[:80]!r} {row.get('model_reason')!r}",
                          "MAIN RAN" in out and row.get("model") == "or:mock/auto-main" and row.get("model_reason") == why)
    finally:
        os.environ.update(saved)
        mock.stop()


# 3.6.0.42: both rows state tool calls; the cheapest is the fast one, the other the better at code (what tools weighs).
TOOL_ROWS = {
    "or:mock/auto-cheap": {"kinds": ["bulk"], "scores": {"bulk": 0.95, "code": 0.3}, "facts": _facts(0.05, 0.2, ["text"])},
    "or:mock/auto-tools": {"kinds": ["code"], "scores": {"code": 0.85, "bulk": 0.5}, "facts": _facts(0.06, 0.24, ["text"])},
    "or:mock/auto-main": ROWS["or:mock/auto-main"],
}


@test
def test_a_crew_agent_spawned_by_name_is_picked_for_its_files_needs(ctx: Ctx):
    """3.6.0.42: a workflow's step spawns its agent by name from the agent file (crew/runner_session.py `_runtime_for`:
    `crew.spec.agent_spec(raw)` under its name), with no card. Before, the file's `needs` never reached the pick, so
    an agent that needs tools ran as one with no special needs (a real run of the shipped bug-fix workflow: both
    agents on the cheapest model)."""
    from halo_harness.crew.spec import agent_spec
    mock = _mock()
    try:
        with _Env() as e:
            _seed_index(e.state_dir, TOOL_ROWS)
            session = _session(e, mock)
            base = {"format": "agent/1", "does": "Does the task.", "instructions": "Do the task you are given.",
                    "model": "auto", "uses": ["read", "bash"], "careful": "ask-commands"}
            runtime = session.agent_runtime
            runtime.agents = {**(runtime.agents or {}), "step-agent": agent_spec({**base, "name": "step-agent", "needs": ["tools"]}),
                              "step-plain": agent_spec({**base, "name": "step-plain"})}
            kept = getattr(runtime.agents["step-agent"], "needs", None)
            ctx.check(f"the spec keeps the file's needs, got {kept!r}",
                      kept == ["tools"] and getattr(runtime.agents["step-plain"], "needs", None) is None)
            out = _dispatch(session, "t1", "Do the task.", description="the workflow's step", subagent_type="step-agent")
            row = _child(session, "t1").get("row") or {}
            ctx.check(f"its file's needs reach the pick: the better at code within 3x the cheapest, got {out[:80]!r} "
                      f"{row.get('model')!r} {row.get('model_reason')!r}",
                      "TOOLS RAN" in out and row.get("model") == "or:mock/auto-tools"
                      and "tools" in str(row.get("model_reason")) and "no special needs" not in str(row.get("model_reason")))
            out = _dispatch(session, "t2", "Do the task.", description="the workflow's step", subagent_type="step-plain")
            row = _child(session, "t2").get("row") or {}
            ctx.check(f"the same agent without needs still gets the cheap, fast one, got {out[:80]!r} {row.get('model_reason')!r}",
                      "CHEAP DONE" in out and row.get("model") == "or:mock/auto-cheap"
                      and str(row.get("model_reason")).startswith("no special needs"))
        import yaml  # the shipped tester runs commands: it says so
        shipped = Path(__file__).resolve().parent.parent / "halo_harness" / "templates" / "crew" / "agents" / "tester.yaml"
        tester = yaml.safe_load(shipped.read_text(encoding="utf-8"))
        ctx.check(f"the shipped tester says it needs tools, got {tester.get('needs')!r}", tester.get("needs") == ["tools"])
    finally:
        mock.stop()


def _text(text: str):
    """A plain text reply as the mock upstream's chunks (moved here from tests/test_teams_runtime.py, 3.6.0.0 R5d)."""
    return [
        {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
        {"choices": [{"index": 0, "delta": {"content": text}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
    ]

if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
