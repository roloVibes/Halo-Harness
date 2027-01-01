"""tests.test_crew_formats -- Halo 3.6.0.0 R1: the three crew formats and their loader (halo_harness/crew/formats.py,
store.py, spec.py; docs/CREW-FORMATS.md).

1. every shipped starter is a good file of its format (10 agents, 8 workflows since 3.6.0.32, 2 maps);
2. a bad agent, workflow or map answers one plain line per problem;
3. a map whose lines make a circle has its problem line, naming the circle;
4. the loader: yours, a project's (a trusted folder only) and the starters, each with its scope; `used_by`;
5. an agent of yours is what the Agent tool can spawn by name (config/agents_md.discover_agents), its tools from
   `uses`, its permission mode from `careful`; a connected tool's entry keeps that server's tools only.
Run: python -m tests.test_crew_formats
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.config_seed import ConfigHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
GOOD = {"format": "agent/1", "name": "sec", "does": "Reviews.", "model": "auto", "uses": ["read"], "careful": "ask-changes"}


@test
def test_every_starter_is_good(ctx: Ctx):
    from halo_harness.crew import store
    from halo_harness.crew.formats import PROBLEMS
    for kind, want in (("agent", 10), ("workflow", 8), ("map", 2)):  # 3.6.0.32 W: test-first, bug-fix, idea-check
        files = sorted((store.SHIPPED / store.KINDS[kind]).glob("*.yaml"))
        ctx.check(f"{want} shipped {kind} starters, got {[p.stem for p in files]}", len(files) == want)
        for p in files:
            bad = PROBLEMS[kind](store.read(p), name=p.stem)
            ctx.check(f"{kind} {p.stem} is good, got {bad}", bad == [])
    names = {p.stem for p in (store.SHIPPED / "agents").glob("*.yaml")}
    ctx.check("the design's ten agents", names == {"main", "planner", "researcher", "coder", "implementer", "reviewer", "tester",
                                                    "writer", "media-reader", "ops"})
    # 3.6.0.32 W ruling 1: the three new ones in the format as it is -- only agents that ship, the first line of the five
    # with this version, `for:` two whole sentences; no step key the format does not have (workflow_problems above)
    shapes = {"test-first": ["coder", "coder", "tester"], "bug-fix": ["tester", "coder", "tester"], "idea-check": ["researcher", "reviewer"]}
    for name, agents in shapes.items():
        p = store.SHIPPED / "workflows" / f"{name}.yaml"
        raw = store.read(p) or {}
        first = p.read_text(encoding="utf-8").splitlines()[0]
        ctx.check(f"{name}: the first line of the five with this version, got {first!r}",
                  first == "# Ships with Halo (3.6.0.32): read-only; Copy makes yours.")
        got = [a for s in raw.get("steps") or [] for a in s.get("agents") or []]
        ctx.check(f"{name}: its agents, each one that ships, got {got}", got == agents and set(got) <= names)
        said = str(raw.get("for") or "")
        ctx.check(f"{name}: for is two whole sentences, got {said!r}", said.count(". ") == 1 and said.endswith(".") and len(said) <= 600)
        ctx.check(f"{name}: the format as it is (no own_copy, no max_usd), got {sorted(raw)}",
                  sorted(raw) == ["for", "format", "name", "steps"])
    code = store.read(store.SHIPPED / "workflows" / "code.yaml") or {}
    ctx.check(f"3.6.0.32 W ruling 5: code says what it does, no own_copy, its step and repeat as they were, got {code}",
              code.get("for") == "Make a change, test it, hand back the report." and "own_copy" not in code
              and code.get("steps") == [{"name": "Make the change", "agents": ["coder"], "gets": "the task",
                                         "hands": "the diff and the test result",
                                         "repeat": {"until": "the tests that cover the change pass", "max": 3}}])


@test
def test_the_bug_fix_check_does_not_ask_about_tests_that_may_not_exist(ctx: Ctx):
    """The last check of the shipped bug-fix workflow (changed in 3.6.0.50). Its sentence was "the
    reproduction passes and the tests that cover the change pass". Where no test covers the change, the agent that is
    asked "Is this true now" said yes in some real runs and no in others on the same facts, so a correct fix ended
    "task: not met" now and then. The sentence now names a failure: a change that no test covers is not a no, and a
    covering test that fails still is. The coder's round keeps its own check."""
    from halo_harness.crew import runner_text as T
    from halo_harness.crew import store
    raw = store.read(store.SHIPPED / "workflows" / "bug-fix.yaml") or {}
    steps = raw.get("steps") or []
    ctx.check(f"bug-fix has its three steps, got {[s.get('name') for s in steps]}", len(steps) == 3)
    want = "the reproduction passes and no test that covers the change fails"
    last = steps[-1] if steps else {}
    ctx.check(f"the last check's sentence, asked once, got {last.get('repeat')}", last.get("repeat") == {"until": want, "max": 1})
    ctx.check(f"the last step runs always, by the tester, got {last.get('when')!r} {last.get('agents')}",
              last.get("when") == "always" and last.get("agents") == ["tester"])
    ctx.check(f"the coder's round keeps its check, got {steps[1].get('repeat') if len(steps) > 1 else None}",
              len(steps) > 1 and steps[1].get("repeat") == {"until": "the reproduction passes", "max": 3, "by": "tester"})
    asked = T.check_prompt(want, "Nothing failed. 2 tests ran, all passed.", last, by="tester")
    ctx.check(f"the question as the agent gets it, got {asked[:200]!r}",
              f'Is this true now: "{want}"?' in asked and "tests that cover the change pass" not in asked)


@test
def test_bad_files_say_what_is_wrong(ctx: Ctx):
    from halo_harness.crew.formats import agent_problems, map_problems, workflow_problems
    ctx.check("a good agent has no problem", agent_problems(GOOD, name="sec") == [])
    cases = [({**GOOD, "format": "agent/2"}, "format"), ({**GOOD, "name": "Sec Rev"}, "name"), ({**GOOD, "does": ""}, "does"),
             ({**GOOD, "uses": ["read", "shell"]}, "uses"), ({**GOOD, "careful": "yolo"}, "careful"),
             ({**GOOD, "needs": ["pdf"], "model": "or:x/y"}, "needs"), ({**GOOD, "more": {"max_usd": -1}}, "more.max_usd"),
             ({**GOOD, "more": {"hooks": {}}}, "more.hooks"), ({**GOOD, "extends": "x"}, "extends"),
             ({**GOOD, "uses": ["read", "read"]}, "uses")]
    for raw, word in cases:
        got = agent_problems(raw, name=raw.get("name") if isinstance(raw.get("name"), str) and raw["name"] == "sec" else "")
        ctx.check(f"{word}: a line naming it, got {got}", any(g.startswith(word) or word in g for g in got))
    ctx.check("the file's name must be the agent's", agent_problems(GOOD, name="other")[0].startswith("name:"))
    wf = {"format": "workflow/1", "name": "ship", "for": "x", "steps": [{"name": "a", "agents": ["coder"], "when": {"says": []},
                                                                        "repeat": {"until": "x", "max": 40}, "after": 1}]}
    got = workflow_problems(wf, name="ship")
    ctx.check(f"a workflow: its when, its repeat, the unknown field, got {got}",
              len(got) == 3 and any("when" in g for g in got) and any("repeat" in g for g in got) and any("after" in g for g in got))
    # P11 (3.6.0.37, C11-2): a hold is given when a run starts, never stored: `hold` stays refused as a step's key with
    # the line v3.6.0.36 gives, so both versions treat such a file alike
    held = {"format": "workflow/1", "name": "ship", "for": "x",
            "steps": [{"name": "a", "agents": ["coder"]}, {"name": "b", "agents": ["coder"], "hold": True}]}
    got = workflow_problems(held, name="ship")
    ctx.check(f"a step's hold is not a field of a step, got {got}",
              got == ["step 2: hold is not a field of a step (name, agents, gets, hands, when, repeat)"])
    ok = {"format": "workflow/1", "name": "ship", "for": "x", "steps": [{"name": "a", "agents": ["coder"]}], "max_usd": 0.5}
    ctx.check("3.6.0.0 R2: a workflow's own max_usd", workflow_problems(ok) == [] and
              workflow_problems({**ok, "max_usd": 0})[0].startswith("max_usd") and workflow_problems({**ok, "max_usd": True}))
    mp ={"format": "map/1", "name": "m", "boxes": [{"id": "a", "agent": "x"}, {"id": "a", "workflow": "y"}],
          "lines": [{"from": "a", "to": "main", "when": "always"}, {"from": "main", "to": "zz", "when": "sometimes"}]}
    got = map_problems(mp, name="m")
    ctx.check(f"a map: the taken id, a line to main, a box not there, its when, got {got}", len(got) == 4)


@test
def test_a_circle_is_named_and_kept_out(ctx: Ctx):
    from halo_harness.crew.formats import circle, map_problems
    boxes = [{"id": i, "agent": i} for i in ("plan", "ship", "review")]
    lines = [{"from": "main", "to": "plan", "when": "always"}, {"from": "plan", "to": "ship", "when": "always"},
             {"from": "ship", "to": "review", "when": "always"}]
    ok = {"format": "map/1", "name": "m", "boxes": boxes, "lines": lines}
    ctx.check("a chain is no circle", map_problems(ok, name="m") == [] and circle(lines) == [])
    loop = {**ok, "lines": lines + [{"from": "review", "to": "plan", "when": "always"}]}
    got = map_problems(loop, name="m")
    ctx.check(f"the line back makes a circle, named in order, got {got}", got == [
        "the lines make a circle (plan -> ship -> review -> plan): a loop lives inside a workflow as repeat until"])
    ctx.check("a box handing work to itself", circle([{"from": "a", "to": "a"}]) == ["a", "a"])


@test
def test_the_loader_and_its_scopes(ctx: Ctx):
    from halo_harness.crew import store
    with ConfigHome() as h:
        store.write_text(store.path_for("agent", "sec", state_dir=h.state), store.dump(GOOD))
        proj = h.repo / ".halo" / "crew" / "agents" / "sec.yaml"
        store.write_text(proj, store.dump({**GOOD, "does": "the project's"}))
        rows = store.rows("agent", cwd=h.repo, state_dir=h.state)
        scopes = sorted({r["_scope"] for r in rows if r["name"] == "sec"})
        ctx.check(f"an untrusted folder's crew is not read, got {scopes}", scopes == ["yours"])
        ctx.check("a starter is found by name", store.find("agent", "reviewer", cwd=h.repo, state_dir=h.state)[1] == "starter")
        wf = {"format": "workflow/1", "name": "ship", "for": "x", "steps": [{"name": "a", "agents": ["sec"]}]}
        store.write_text(store.path_for("workflow", "ship", state_dir=h.state), store.dump(wf))
        ctx.check(f"used_by names the workflow, got {store.used_by('sec', state_dir=h.state)}", store.used_by("sec", state_dir=h.state) == ["workflow ship"])
        from halo_harness import project_gate
        was = project_gate.trusted
        project_gate.trusted = lambda cwd=None: True
        try:
            got = store.load("agent", "sec", cwd=h.repo, state_dir=h.state)
            ctx.check(f"a trusted folder's file is nearest, got {got.get('_scope')}", got.get("_scope") == "project" and got["does"] == "the project's")
        finally:
            project_gate.trusted = was


@test
def test_an_agent_of_yours_is_spawnable_by_name(ctx: Ctx):
    from halo_harness.config.agents_md import discover_agents
    from halo_harness.crew import store
    with ConfigHome() as h:
        raw = {**GOOD, "name": "gate", "uses": ["read", "bash", "mcp:github"], "careful": "own", "more": {"max_turns": 7, "offline": True}}
        store.write_text(store.path_for("agent", "gate", state_dir=h.state), store.dump(raw))
        specs = discover_agents(h.repo)
        spec = specs.get("gate")
        ctx.check("the Agent tool's list has it", spec is not None and spec.source == "crew:yours")
        if spec is None:
            return
        ctx.check(f"careful own = the auto mode, got {spec.permission_mode}", spec.permission_mode == "auto")
        ctx.check(f"max_turns 7, its does as its description, got {spec.max_turns}", spec.max_turns == 7 and spec.description == "Reviews.")
        tools = spec.resolved_tools(["Read", "Glob", "Grep", "Edit", "Bash", "WebFetch", "mcp__github__get_pr", "mcp__other__x", "TodoWrite"])
        ctx.check(f"read + bash + github's tools, no edit, no other server, offline: no web, got {tools}",
                  set(tools) == {"Read", "Glob", "Grep", "Bash", "mcp__github__get_pr", "TodoWrite"})
        store.write_text(store.path_for("agent", "gate", state_dir=h.state), "format: agent/1\nname: gate\n")
        ctx.check("a file with problems is left out", "gate" not in discover_agents(h.repo))


@test
def test_a_write_waits_for_a_reader(ctx: Ctx):
    """A record written while a reader holds the file open (Windows refuses the swap then) still lands."""
    import tempfile
    import threading
    import time
    from halo_harness.crew import store
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "run.json"
        store.write_text(path, "one")
        held = threading.Event()

        def reader():
            with open(path, "r", encoding="utf-8"):
                held.set()
                time.sleep(0.3)
        t = threading.Thread(target=reader)
        t.start()
        held.wait(5)
        store.write_text(path, "two")
        t.join()
        left = [p.name for p in Path(d).iterdir()]
        ctx.check(f"the new text is there and no temp file is left, got {path.read_text(encoding='utf-8')!r} {left}",
                  path.read_text(encoding="utf-8") == "two" and left == ["run.json"])


@test
def test_a_read_waits_for_a_write(ctx: Ctx):
    """3.6.0.0 R2 (found by the gate): on Windows a read that meets a record's swap fails with PermissionError, and a page
    polling a running Try it got a 404. trial.get reads again; 2000 reads beside a busy writer all find the record."""
    import json
    import tempfile
    import threading
    from halo_harness.crew import store, trial
    with tempfile.TemporaryDirectory() as d:
        rec = {"id": "t0123456789", "started": 0, "pad": "x" * 2000}
        path = Path(d) / "crew" / ".try" / "t0123456789.json"
        store.write_text(path, json.dumps(rec))
        stop = threading.Event()

        def writer():
            while not stop.is_set():
                store.write_text(path, json.dumps(rec))
        t = threading.Thread(target=writer, daemon=True)
        t.start()
        try:
            misses = sum(1 for _ in range(2000) if trial.get("t0123456789", d) is None)
        finally:
            stop.set()
            t.join(5)
        ctx.check(f"every read found the record, got {misses} misses", misses == 0)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
