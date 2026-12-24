"""tests.test_guest -- 3.6.0.25 G: a Claude Code session in Studio, watch only (halo_harness/guest).

1. the hook (note.py) with each documented event's JSON (the field names of Claude Code's hooks page): the line, the
   cuts; no bridge (no `.on`): nothing written; garbage, a missing folder, a full disk: exit 0, nothing printed; it
   imports only the standard library; the Windows launcher step of its parent pid, fed a process table;
2. the bridge fed a spool of a whole small session: the rows, the plan, the objective, the children's goals, "goal
   not known" for an unsure pairing, lines out of order, a line of another folder dropped and counted;
3. nothing of the Claude login: no file of the package names a login variable or a credential file;
4. `halo guest install` into a scratch folder: the files, valid JSON, this Python's absolute path, the printed
   commands; uninstall removes them; Halo's own plugin reader never starts the bridge nor runs its hooks;
5. the MCP side: the six tools of the one server (guest/server.py; hand-outs off: halo_capabilities answers, every
   other tool one plain line), the description, the end at the input's end. 3.6.0.32 C: the closing legs run against
   `halo mcp serve` too; the server for any client is tests/test_mcp_serve.py.
The registry row (its end, the sweep) is in tests/test_remote_registry.py; the socket's "watch only" answers in
tests/test_remote_control_socket.py.
Run: python -m tests.test_guest
"""
from __future__ import annotations

import ast
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
PKG = Path(__file__).resolve().parent.parent / "halo_harness" / "guest"
NOTE = PKG / "note.py"
PID = 424242
CWD = str(Path(tempfile.gettempdir()) / "guest-project")


class _Home:
    """A scratch Halo home (BRIDGE_TEST_HOME), put back exactly as found."""

    def __init__(self):
        self._saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")}
        os.environ.pop("BRIDGE_STATE_DIR", None)
        self.path = Path(tempfile.mkdtemp(prefix="guest-home-"))
        os.environ["BRIDGE_TEST_HOME"] = str(self.path)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


def _ev(event, **fields):
    return {"session_id": "s-1", "transcript_path": "/x/t.jsonl", "cwd": CWD, "permission_mode": "default",
            "hook_event_name": event, **fields}


def _spool_dir(on=True):
    d = Path(tempfile.mkdtemp(prefix="guest-spool-"))
    from halo_harness.guest import note
    on_path, spool = note.paths(d, PID)
    if on:  # the `.on` names its bridge: this process stands for a running one
        from halo_harness.guest.server import _start_mark
        Path(on_path).write_text(json.dumps({"bridge_pid": os.getpid(), "bridge_start": _start_mark(os.getpid())}))
    Path(spool).write_bytes(b"")
    return d, Path(spool)


def _lines(spool: Path) -> list:
    return [json.loads(x) for x in spool.read_text(encoding="utf-8").splitlines() if x.strip()]


@test
def test_the_hook_writes_one_cut_line_per_documented_event(ctx: Ctx):
    from halo_harness.guest import note
    d, spool = _spool_dir()
    big = "x" * 5000
    todos = [{"content": f"step {i} " + "y" * 300, "status": "completed" if i < 3 else "pending", "activeForm": "z"}
             for i in range(40)]
    cases = [
        _ev("SessionStart", source="startup", model="claude-opus-x"),
        _ev("UserPromptSubmit", prompt="p" * 500),
        _ev("PreToolUse", tool_name="Bash", tool_use_id="t1", tool_input={"command": "echo hi\n" + big, "timeout": 5}),
        _ev("PostToolUse", tool_name="Bash", tool_use_id="t1", tool_input={"command": "echo hi"},
            tool_response={"stdout": big}, duration_ms=12),
        _ev("PostToolUseFailure", tool_name="Bash", tool_use_id="t2", tool_input={"command": "false"}, error=big,
            is_interrupt=False),
        _ev("PreToolUse", tool_name="TodoWrite", tool_use_id="t3", tool_input={"todos": todos}),
        _ev("PreToolUse", tool_name="Agent", tool_use_id="t4",
            tool_input={"description": "Find the tests", "prompt": "Look for every test\nof the login", "subagent_type": "Explore"}),
        _ev("SubagentStart", agent_id="a1", agent_type="Explore"),
        _ev("SubagentStop", agent_id="a1", agent_type="Explore", agent_transcript_path="/x/a.jsonl",
            last_assistant_message=big, stop_hook_active=False),
        _ev("TaskCreated", task_id="k1", task_subject="Write the fix", task_description="d"),
        _ev("TaskCompleted", task_id="k1", task_subject="Write the fix"),
        _ev("Notification", message="Claude needs your permission", notification_type="permission_prompt"),
        _ev("Stop", last_assistant_message="done", stop_hook_active=False),
        _ev("StopFailure", error="rate_limit", error_details="slow down"),
        _ev("PreCompact", trigger="auto", custom_instructions=""),
        _ev("SessionEnd", reason="prompt_input_exit"),
    ]
    for c in cases:
        ctx.check(f"{c['hook_event_name']} wrote a line", note.write(json.dumps(c).encode(), d, PID))
    got = _lines(spool)
    ctx.check(f"one line per event, got {len(got)}", len(got) == len(cases))
    ctx.check("every line has its stamp, its event, the session and the folder",
              all(isinstance(g["ts"], int) and g["session_id"] == "s-1" and g["cwd"] == CWD for g in got))
    ctx.check("no line keeps the transcript's path or the permission mode",
              all("transcript_path" not in g and "agent_transcript_path" not in g and "permission_mode" not in g for g in got))
    ctx.check("every line is 8 KB at most", all(len(json.dumps(g).encode()) <= note.LINE_MAX for g in got))
    by = {g["hook_event_name"] + str(i): g for i, g in enumerate(got)}
    ctx.check("the prompt: its first 200 characters", got[1]["prompt"] == "p" * 200)
    tool_in = got[2]["tool_input"]
    ctx.check(f"a tool's input is one line of 300 characters at most: {tool_in}",
              len(json.dumps(tool_in)) <= 300 and "\n" not in json.dumps(tool_in) and tool_in["command"].startswith("echo hi"))
    ctx.check("a tool's response: 2 KB", len(got[3]["tool_response"].encode()) <= 2048 and got[3]["duration_ms"] == 12)
    ctx.check("an error: 2 KB", len(got[4]["error"].encode()) <= 2048 and got[4]["is_interrupt"] is False)
    plan = got[5]["tool_input"]
    ctx.check(f"a TodoWrite list: 30 steps of 160 characters, the true counts, got {plan.get('todo_count')}",
              len(plan["todos"]) == 30 and all(len(t["content"]) <= 160 for t in plan["todos"])
              and plan["todo_count"] == {"all": 40, "done": 3})
    ctx.check(f"an Agent call: its description, type and prompt's first line, got {got[6]['tool_input']}",
              got[6]["tool_input"] == {"description": "Find the tests", "subagent_type": "Explore",
                                       "prompt": "Look for every test"})
    ctx.check("a sub-agent's start: its id and type", got[7]["agent_id"] == "a1" and got[7]["agent_type"] == "Explore")
    ctx.check("a sub-agent's end: its last words cut, no transcript path",
              len(got[8]["last_assistant_message"].encode()) <= 2048)
    ctx.check("the task, notification, stop, compaction and end fields",
              got[9]["task_subject"] == "Write the fix" and got[11]["notification_type"] == "permission_prompt"
              and got[13]["error"] == "rate_limit" and got[14]["trigger"] == "auto" and got[15]["reason"] == "prompt_input_exit")
    ctx.check("nothing of another event name", not note.write(json.dumps(_ev("PermissionRequest")).encode(), d, PID))
    ctx.check(f"{len(by)} lines read back", len(by) == len(cases))


@test
def test_no_bridge_no_line_and_a_full_disk_never_raises(ctx: Ctx):
    from halo_harness.guest import note
    d, spool = _spool_dir(on=False)
    ctx.check("no .on: nothing written", not note.write(json.dumps(_ev("Stop")).encode(), d, PID) and spool.read_bytes() == b"")
    d2, spool2 = _spool_dir()
    spool2.unlink()
    ctx.check("an .on but no spool: nothing written, nothing made",
              not note.write(json.dumps(_ev("Stop")).encode(), d2, PID) and not spool2.exists())
    d3, spool3 = _spool_dir()
    spool3.write_bytes(b"x" * (note.SPOOL_MAX - 10))
    ctx.check("a spool at its 4 MB cap takes no more", not note.write(json.dumps(_ev("Stop")).encode(), d3, PID)
              and spool3.stat().st_size == note.SPOOL_MAX - 10)
    d4, spool4 = _spool_dir()
    spool4.unlink()
    spool4.mkdir()  # the full disk's stand-in: the open or the write fails
    ctx.check("a write that fails returns False and raises nothing", not note.write(json.dumps(_ev("Stop")).encode(), d4, PID))
    ctx.check("garbage: nothing", not note.write(b"\xff{not json", d, PID))


@test
def test_the_hook_writes_nothing_when_the_bridge_of_the_on_is_not_alive(ctx: Ctx):
    """A bridge ended hard (halo update's stop on Windows, a closed console) leaves its `.on`: the hook must not keep
    adding the session's words to a spool nobody reads."""
    from halo_harness.guest import note
    from halo_harness.guest.server import _start_mark
    stop = json.dumps(_ev("Stop", last_assistant_message="the words")).encode()
    d, spool = _spool_dir()
    on = Path(note.paths(d, PID)[0])
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait(60)
    on.write_text(json.dumps({"bridge_pid": gone.pid, "bridge_start": "1"}))
    ctx.check("an .on of a bridge that ended: nothing written", not note.write(stop, d, PID) and spool.read_bytes() == b"")
    on.write_text(json.dumps({"bridge_pid": gone.pid}))
    ctx.check("the same with no start mark (the macOS form)", not note.write(stop, d, PID) and spool.read_bytes() == b"")
    if _start_mark(os.getpid()) is not None:
        on.write_text(json.dumps({"bridge_pid": os.getpid(), "bridge_start": "1"}))
        ctx.check("a running pid that began at another time (a pid given to another program): nothing written",
                  not note.write(stop, d, PID) and spool.read_bytes() == b"")
    for text in ("{}", "", "not json"):
        on.write_text(text)
        ctx.check(f"an .on that names no bridge ({text!r}): nothing written", not note.write(stop, d, PID))
    on.write_text(json.dumps({"bridge_pid": os.getpid(), "bridge_start": _start_mark(os.getpid())}))
    ctx.check("the running bridge: the line is written", note.write(stop, d, PID) and len(_lines(spool)) == 1)


@test
def test_the_hook_process_exits_0_and_prints_nothing_whatever_it_is_given(ctx: Ctx):
    d, _spool = _spool_dir()
    runs = [([str(d)], b"garbage \x00\xff"), ([str(d)], json.dumps(_ev("Stop")).encode()), ([], b"{}"),
            ([str(d / "missing")], json.dumps(_ev("Stop")).encode()), ([str(d)], b"")]
    for args, given in runs:
        p = subprocess.run([sys.executable, "-I", str(NOTE), *args], input=given, capture_output=True, timeout=60)
        ctx.check(f"{args} -> exit {p.returncode}, out {p.stdout!r}, err {p.stderr!r}",
                  p.returncode == 0 and p.stdout == b"" and p.stderr == b"")


@test
def test_the_hook_imports_only_the_standard_library(ctx: Ctx):
    tree = ast.parse(NOTE.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    std = set(getattr(sys, "stdlib_module_names", ())) or {"json", "os", "sys", "threading", "time", "ctypes"}
    ctx.check(f"only the standard library: {sorted(mods)}", mods and mods <= std)
    src = NOTE.read_text(encoding="utf-8")
    for word in ("print(", "additionalContext", "decision", "exit(2", "sys.exit("):
        ctx.check(f"the hook never says {word!r}", word not in src)


@test
def test_the_launcher_between_claude_code_and_the_hook_is_stepped_over(ctx: Ctx):
    from halo_harness.guest import note
    table = {30: (20, "python.exe"), 20: (10, "node.exe"), 40: (30, "python.exe"), 31: (21, "python3.12.exe"),
             21: (11, "claude.exe"), 50: (60, "cmd.exe"), 60: (70, "node.exe")}
    ctx.check("a launcher: its parent", note.claude_pid(30, table) == 20)
    ctx.check("python3.12.exe is a launcher too", note.claude_pid(31, table) == 21)
    ctx.check("cmd.exe between them", note.claude_pid(50, table) == 60)
    ctx.check("Claude Code itself: kept", note.claude_pid(20, table) == 20)
    ctx.check("at most two steps", note.claude_pid(40, table) == 20)
    ctx.check("a pid not in the table: kept", note.claude_pid(99, table) == 99)
    if os.name != "nt":
        ctx.check("macOS and Linux: the parent", note.claude_pid() == os.getppid())


def _session_lines() -> list:
    """A whole small session, as the hook writes it: a prompt, tools, a TodoWrite, two sub-agents with tools of their
    own, two at once of one type, a failed tool, a line of another folder, a stop. Stamps in order of the list."""
    todos = [{"content": "Read the code", "status": "completed", "activeForm": "Reading"},
             {"content": "Fix the bug", "status": "in_progress", "activeForm": "Fixing the bug"},
             {"content": "Run the tests", "status": "pending", "activeForm": "Running"}]
    raw = [
        _ev("SessionStart", source="startup", model="claude-opus-x"),
        _ev("UserPromptSubmit", prompt="Please fix the login page bug today"),
        _ev("PreToolUse", tool_name="Read", tool_use_id="r1", tool_input={"file_path": "/w/login.py"}),
        _ev("PostToolUse", tool_name="Read", tool_use_id="r1", tool_input={"file_path": "/w/login.py"}, tool_response="ok"),
        _ev("PreToolUse", tool_name="TodoWrite", tool_use_id="w1", tool_input={"todos": todos}),
        _ev("PostToolUse", tool_name="TodoWrite", tool_use_id="w1", tool_input={"todos": todos}, tool_response="ok"),
        _ev("PreToolUse", tool_name="Agent", tool_use_id="g1",
            tool_input={"description": "Find the login tests", "prompt": "Find them", "subagent_type": "Explore"}),
        _ev("SubagentStart", agent_id="a1", agent_type="Explore"),
        _ev("PreToolUse", tool_name="Grep", tool_use_id="q1", tool_input={"pattern": "login"}, agent_id="a1", agent_type="Explore"),
        _ev("PostToolUse", tool_name="Grep", tool_use_id="q1", tool_input={"pattern": "login"}, tool_response="3 files",
            agent_id="a1", agent_type="Explore"),
        _ev("SubagentStop", agent_id="a1", agent_type="Explore", last_assistant_message="Found three test files"),
        _ev("PostToolUse", tool_name="Agent", tool_use_id="g1", tool_input={}, tool_response="Found three"),
        _ev("PreToolUse", tool_name="Agent", tool_use_id="g2", tool_input={"description": "Plan A", "subagent_type": "Plan"}),
        _ev("PreToolUse", tool_name="Agent", tool_use_id="g3", tool_input={"description": "Plan B", "subagent_type": "Plan"}),
        _ev("SubagentStart", agent_id="b1", agent_type="Plan"),
        _ev("SubagentStart", agent_id="b2", agent_type="Plan"),
        _ev("PreToolUse", tool_name="Glob", tool_use_id="q2", tool_input={"pattern": "*.py"}, agent_id="b2", agent_type="Plan"),
        _ev("PreToolUse", tool_name="Bash", tool_use_id="x1", tool_input={"command": "pytest"}),
        _ev("PostToolUseFailure", tool_name="Bash", tool_use_id="x1", tool_input={"command": "pytest"}, error="1 failed"),
        {**_ev("PreToolUse", tool_name="Bash", tool_use_id="o1", tool_input={"command": "rm -rf /"}),
         "cwd": str(Path(tempfile.gettempdir()) / "another-project")},
        {**_ev("PreToolUse", tool_name="Bash", tool_use_id="o2", tool_input={"command": "ls"}), "session_id": "s-other"},
        _ev("Stop", last_assistant_message="The bug is fixed"),
    ]
    from halo_harness.guest import note
    return [json.loads(note.line_of(d, ts=1_000 + i)) for i, d in enumerate(raw)]


def _feed():
    from types import SimpleNamespace
    from halo_harness.agent.agent_registry import tree_for
    from halo_harness.guest.server import GuestSession
    from halo_harness.guest.feed import GuestFeed
    from halo_harness.remote.feed import EventHub
    session = GuestSession("guest-1")
    hub = EventHub()
    seen = []
    hub.add_observer(seen.append)
    return GuestFeed(tree_for(session), hub, session, CWD), seen, SimpleNamespace(session=session)


@test
def test_the_bridge_draws_a_whole_small_session(ctx: Ctx):
    feed, seen, _ = _feed()
    lines = _session_lines()
    head, tail = lines[:6], lines[6:]
    feed.take(list(reversed(head)))  # out of order inside one read: ordered by their stamps
    feed.take([tail[3]])  # a1's Grep result, a read before its call and before a1's start (async hooks)
    feed.take(tail[:3] + tail[4:])
    t = feed.tree
    main = t.row("main")
    ctx.check(f"main: role Claude Code, its model, done after the stop; got {main['role']}, {main['model']}, {main['state']}",
              main["role"] == "Claude Code" and main["model"] == "claude-opus-x" and main["state"] == "done")
    ctx.check(f"the objective from the prompt, got {main['objective']!r}", main["objective"] == "Please fix the login page bug today")
    ctx.check(f"the plan from the TodoWrite, got {main['plan_count']}",
              [p["content"] for p in main["plan"] or []] == ["Read the code", "Fix the bug", "Run the tests"]
              and main["plan_count"] == {"all": 3, "done": 1})
    ctx.check("main's last words", main["last_text"] == "The bug is fixed")
    a1 = t.row("a1")
    ctx.check(f"a1: a child of main, its goal the Agent call's description; got {a1}",
              a1["parent"] == "main" and a1["task"] == "Find the login tests" and a1["spawn"]["description"] == "Find the login tests"
              and a1["state"] == "done" and a1["last_text"] == "Found three test files" and a1["name"] == "Explore")
    for aid in ("b1", "b2"):
        row = t.row(aid)
        ctx.check(f"{aid}: two Plan agents at once: goal not known, never the other's; got {row['task']!r}",
                  row["task"] == "goal not known" and row["spawn"]["description"] == "goal not known")
    tails = feed.entries("a1")
    ctx.check(f"a1's own tool is under a1: {[e.get('name') for e in tails]}",
              any(e.get("kind") == "tool_call" and e.get("name") == "Grep" for e in tails))
    ctx.check("b2's own tool is under b2", "Glob" in (t.row("b2")["current"] or ""))
    results = [ev for ev in seen if ev.kind == "tool_result"]
    ctx.check("the failed Bash is a result that is not ok", any(ev.data["id"] == "x1" and ev.data["ok"] is False for ev in results))
    ctx.check("the early result is paired by its id: one call and one result for q1, its late call skipped",
              sum(1 for ev in results if ev.data["id"] == "q1") == 1
              and sum(1 for ev in seen if ev.kind == "tool_use_start" and ev.data["id"] == "q1") == 1)
    ctx.check("a1 counted once as main's helper", (main["turn"] or {}).get("helpers") == 3)
    ctx.check(f"the other folder's line and the other session's are dropped and counted, got {feed.dropped}",
              feed.dropped == 2 and not any(ev.data.get("id") in ("o1", "o2") for ev in seen if ev.kind == "tool_use_start"))
    ctx.check("a user_message frame for the prompt", any(ev.kind == "user_message" for ev in seen))
    ctx.check("main's turn: one tool of its own counted per own call", (main["turn"] or {}).get("tools") == 3)


@test
def test_a_late_call_never_gives_its_goal_to_the_next_agent(ctx: Ctx):
    from halo_harness.guest import note
    feed, _seen, _ = _feed()
    mk = lambda i, d: json.loads(note.line_of(d, ts=i))  # noqa: E731
    feed.take([mk(1, _ev("SubagentStart", agent_id="c1", agent_type="Explore"))])
    feed.take([mk(0, _ev("PreToolUse", tool_name="Agent", tool_use_id="g9",
                         tool_input={"description": "Goal of c1", "subagent_type": "Explore"}))])
    feed.take([mk(3, _ev("SubagentStart", agent_id="c2", agent_type="Explore"))])
    ctx.check("c1: its call came late: goal not known", feed.tree.row("c1")["task"] == "goal not known")
    ctx.check("c2: never c1's goal", feed.tree.row("c2")["task"] == "goal not known")


def _landing(feed, seq, t0=10**12):
    """Feed `seq` [(ms after t0, line)] one line per read, in that order (each async hook lands on its own)."""
    from halo_harness.guest import note
    for ms, d in seq:
        feed.take([json.loads(note.line_of(d, ts=t0 + ms * 1_000_000))])


def _agent_call(tid, goal, typ):
    return _ev("PreToolUse", tool_name="Agent", tool_use_id=tid, tool_input={"description": goal, "subagent_type": typ})


@test
def test_a_start_before_its_call_then_two_calls_never_gives_c2_the_goal_of_c1(ctx: Ctx):
    """The check's case A: c1's start lands before its call, a second call g10 lands, then c1's own late call g9."""
    for gap in (1, 1500):  # inside the settle window, and the late call past it
        feed, _seen, _ = _feed()
        _landing(feed, [(0, _ev("SubagentStart", agent_id="c1", agent_type="Explore")),
                        (gap, _agent_call("g10", "Goal of c2", "Explore")),
                        (2 * gap, _agent_call("g9", "Goal of c1", "Explore")),
                        (2 * gap + 1, _ev("SubagentStart", agent_id="c2", agent_type="Explore"))])
        got = (feed.tree.row("c1")["task"], feed.tree.row("c2")["task"])
        ctx.check(f"{gap} ms apart: c1 and c2 goal not known, never c1's goal on c2; got {got}",
                  got == ("goal not known", "goal not known") and feed.tree.row("c2")["spawn"]["description"] == "goal not known")


@test
def test_two_plan_calls_of_one_message_landing_interleaved_are_not_sure(ctx: Ctx):
    """The check's case B: call g2, start b1, call g3, start b2: b1 may be g3's agent."""
    feed, _seen, _ = _feed()
    _landing(feed, [(0, _agent_call("g2", "Plan A", "Plan")), (1, _ev("SubagentStart", agent_id="b1", agent_type="Plan")),
                    (2, _agent_call("g3", "Plan B", "Plan")), (3, _ev("SubagentStart", agent_id="b2", agent_type="Plan"))])
    got = (feed.tree.row("b1")["task"], feed.tree.row("b2")["task"])
    ctx.check(f"b1 and b2: goal not known (b1's goal taken back when g3 landed), got {got}",
              got == ("goal not known", "goal not known") and feed.tree.row("b1")["spawn"]["description"] == "goal not known")
    _landing(feed, [(10_000, _agent_call("g4", "Plan C", "Plan")), (10_001, _ev("SubagentStart", agent_id="b3", agent_type="Plan")),
                    (20_000, _agent_call("g5", "Plan D", "Plan"))])
    ctx.check(f"a lone call and its start, nothing of the type near: sure, and a call ten seconds later leaves it; got "
              f"{feed.tree.row('b3')['task']!r}", feed.tree.row("b3")["task"] == "Plan C")


@test
def test_task_events_feed_the_plan_and_a_clear_resets_it(ctx: Ctx):
    from halo_harness.guest import note
    feed, _seen, _ = _feed()
    mk = lambda i, d: json.loads(note.line_of(d, ts=i))  # noqa: E731
    feed.take([mk(0, _ev("SessionStart", source="startup")), mk(1, _ev("UserPromptSubmit", prompt="Make the page load faster now")),
               mk(2, _ev("TaskCreated", task_id="k1", task_subject="Measure")),
               mk(3, _ev("TaskCreated", task_id="k2", task_subject="Cache it")),
               mk(4, _ev("TaskCompleted", task_id="k1", task_subject="Measure"))])
    main = feed.tree.row("main")
    ctx.check(f"the Task events are the plan, got {main['plan']}",
              [(p["content"], p["status"]) for p in main["plan"]] == [("Measure", "completed"), ("Cache it", "pending")]
              and main["plan_count"] == {"all": 2, "done": 1})
    feed.take([{**mk(5, _ev("SessionStart", source="clear")), "session_id": "s-2"}])
    main = feed.tree.row("main")
    ctx.check("a /clear (a new session id): no plan, no objective", main["plan"] is None and main["objective"] is None)
    ctx.check("the new id is the session's now", feed.sid == "s-2")


@test
def test_with_no_start_line_the_first_line_gives_the_id_and_a_clear_still_resets(ctx: Ctx):
    """A real session's SessionStart lands before the bridge is up and is never written."""
    from halo_harness.guest import note
    feed, _seen, _ = _feed()
    mk = lambda i, d: json.loads(note.line_of(d, ts=i))  # noqa: E731
    feed.take([mk(1, _ev("UserPromptSubmit", prompt="Make the page load faster now")),
               mk(2, _ev("TaskCreated", task_id="k1", task_subject="Measure")),
               mk(3, _ev("TaskCreated", task_id="k2", task_subject="Cache it"))])
    ctx.check(f"the first line's id is the session's, got {feed.sid!r}", feed.sid == "s-1")
    before = feed.dropped
    feed.take([{**mk(4, _ev("PreToolUse", tool_use_id="o1", tool_name="Bash", tool_input={"command": "ls"})),
                "session_id": "s-OTHER"}])
    ctx.check(f"a line of another id is dropped and counted (dropped {before} -> {feed.dropped})",
              feed.dropped == before + 1 and "o1" not in feed.ready)
    feed.take([{**mk(5, _ev("SessionStart", source="clear")), "session_id": "s-2"}])
    main = feed.tree.row("main")
    ctx.check(f"a /clear: no plan, no objective, got {main['plan']} / {main['objective']!r}",
              main["plan"] is None and main["objective"] is None and feed.sid == "s-2")
    feed.take([mk(6, _ev("TaskCreated", task_id="k3", task_subject="Old one"))])
    ctx.check("a line of the old id after the /clear is dropped", feed.tree.row("main")["plan"] is None)


@test
def test_no_file_of_the_package_names_the_claude_login(ctx: Ctx):
    words = ("ANTHROPIC", "CLAUDE_CODE_OAUTH", "OAUTH_TOKEN", "API_KEY", "credentials", ".credentials.json",
             "claude_auth", "claude_config_dir", "keychain", "apiKeyHelper")
    for path in sorted(PKG.rglob("*.py")):
        src = path.read_text(encoding="utf-8")
        for w in words:
            ctx.check(f"{path.name} never names {w!r}", w.lower() not in src.lower())


@test
def test_install_writes_the_plugin_and_prints_the_commands_uninstall_removes_it(ctx: Ctx):
    import contextlib
    with _Home() as home:
        from halo_harness.guest import install
        root = home.path / "plugin-here"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = install.cmd_install(["--to", str(root)])
        text = out.getvalue()
        plugin = root / "halo-guest"
        made = {p: json.loads(p.read_text(encoding="utf-8")) for p in
                (root / ".claude-plugin" / "marketplace.json", plugin / ".claude-plugin" / "plugin.json",
                 plugin / "hooks" / "hooks.json", plugin / ".mcp.json")}
        ctx.check("exit 0 and the files are valid JSON", code == 0 and len(made) == 4)
        manifest = made[plugin / ".claude-plugin" / "plugin.json"]
        ctx.check(f"the manifest: halo-guest, defaultEnabled false: {manifest}",
                  manifest["name"] == "halo-guest" and manifest["defaultEnabled"] is False)
        py = os.path.abspath(sys.executable)  # never resolved: a venv's bin/python is a link to the base interpreter
        hooks = made[plugin / "hooks" / "hooks.json"]["hooks"]
        from halo_harness.guest.note import EVENTS
        ctx.check(f"a hook for each of the {len(EVENTS)} events", sorted(hooks) == sorted(EVENTS))
        every = [h for groups in hooks.values() for g in groups for h in g["hooks"]]
        ctx.check("each an async exec-form command of this Python's absolute path running the plugin's note.py",
                  all(h["type"] == "command" and h["async"] is True and h["command"] == py and Path(h["command"]).is_absolute()
                      and h["args"][:2] == ["-I", "${CLAUDE_PLUGIN_ROOT}/note.py"] for h in every))
        server = made[plugin / ".mcp.json"]["mcpServers"]["halo-guest"]
        ctx.check(f"the MCP entry: this Python, the bridge: {server}",
                  server["command"] == py and server["args"][:3] == ["-m", "halo_harness.guest", "serve"]
                  and server["env"]["BRIDGE_TEST_HOME"] == str(home.path))
        ctx.check("the plugin carries its copy of note.py", (plugin / "note.py").read_bytes() == NOTE.read_bytes())
        for cmd in ("claude plugin marketplace add", "claude plugin install halo-guest@halo-local",
                    "claude plugin enable halo-guest@halo-local --scope user"):  # 3.6.0.32 C2 (ruling 7)
            ctx.check(f"printed: {cmd}", cmd in text)
        ctx.check("and why --scope user, in one sentence", install.SCOPE_WHY in text and "--scope user:" in install.SCOPE_WHY)
        ctx.check("it says Halo runs none of them", "Halo runs no command of Claude Code's" in text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            install.cmd_uninstall(["--to", str(root)])
        ctx.check("uninstall removes the folder", not root.exists())
        ctx.check("and prints the commands that remove the plugin, in the same scope",
                  "claude plugin disable halo-guest@halo-local --scope user" in out.getvalue()
                  and "claude plugin uninstall halo-guest@halo-local --scope user" in out.getvalue()
                  and install.SCOPE_WHY in out.getvalue())
        doc = (REPO / "docs" / "GUEST.md").read_text(encoding="utf-8")
        ctx.check("docs/GUEST.md gives the same lines and the same reason",
                  "claude plugin enable halo-guest@halo-local --scope user" in doc
                  and "claude plugin disable halo-guest@halo-local --scope user" in doc
                  and "claude plugin uninstall halo-guest@halo-local --scope user" in doc
                  and "takes the scope from the folder the command is run in" in doc)


def _linked_python(where: Path):
    """This interpreter reached through a link (a venv's bin/python is one on Linux and macOS): a symlink, or on
    Windows a junction to its folder. None when the system makes neither."""
    exe = Path(os.path.abspath(sys.executable))
    try:
        os.symlink(exe, where / exe.name)
        return where / exe.name, None
    except (OSError, NotImplementedError, AttributeError):
        pass
    try:
        import _winapi
        _winapi.CreateJunction(str(exe.parent), str(where / "j"))
        return where / "j" / exe.name, where / "j"
    except (ImportError, OSError, AttributeError):
        return None, None


@test
def test_the_plugin_names_this_halos_python_as_it_was_started_never_the_link_resolved(ctx: Ctx):
    """The check: resolving a venv's (or a uv tool's) python loses the venv, and the bridge then imports no Halo or
    another one. The plugin names the interpreter by the path it runs under, a link kept as a link."""
    from halo_harness.guest import install
    where = Path(tempfile.mkdtemp(prefix="guest-py-"))
    linked, junction = _linked_python(where)
    if linked is None:
        ctx.check("this system makes no link (nothing to tell apart)", True)
        return
    real = sys.executable
    try:
        sys.executable = str(linked)
        with _Home() as home:
            made = install.files(home.path / "p")
        hooks = next(v for k, v in made.items() if Path(k).name == "hooks.json")["hooks"]
        mcp = next(v for k, v in made.items() if Path(k).name == ".mcp.json")["mcpServers"]["halo-guest"]
        cmds = {h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]} | {mcp["command"]}
        ctx.check(f"every command is the link's own path {linked}, got {cmds}", cmds == {str(linked)})
    finally:
        sys.executable = real
        if junction is not None:
            os.rmdir(junction)  # the junction only, never what it points at
        else:
            os.unlink(linked)
        os.rmdir(where)


@test
def test_halo_never_starts_the_bridge_nor_runs_its_hooks_in_its_own_sessions(ctx: Ctx):
    with _Home() as home:
        from halo_harness.guest import install
        root = install.install(home.path / "p")
        from halo_harness.config import plugins
        resolved, notices = {}, []
        plugins._discover_one_plugin_root_mcp_servers("halo-guest", root / "halo-guest", env={}, resolved=resolved,
                                                     notices=notices)
        ctx.check(f"Halo's plugin reader skips the bridge, got {sorted(resolved)}", resolved == {})
        other = home.path / "other-plugin"
        (other / "hooks").mkdir(parents=True)
        (other / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"Notification": [
            {"hooks": [{"type": "command", "command": "true"}]}]}}), encoding="utf-8")
        from halo_harness import headless
        saved = plugins.load_installed_plugins, plugins._plugin_roots
        plugins.load_installed_plugins = lambda *a, **kw: {"version": 2, "plugins": {}}
        plugins._plugin_roots = lambda *a, **kw: [("halo-guest", root / "halo-guest"), ("other", other)]
        try:
            runner = headless.build_hook_runner(settings=None, cwd=home.path, session_id="s", transcript_path="",
                                                effort=None, permission_mode="default", mcp_manager=None, bare=False)
        finally:
            plugins.load_installed_plugins, plugins._plugin_roots = saved
        from halo_harness.guest.note import EVENTS
        ctx.check(f"Halo's hook loader read the other plugin's hooks, got {sorted(runner.hooks_by_event)}",
                  runner.has_hooks("Notification"))
        ctx.check("and loaded none of halo-guest's", not any(runner.has_hooks(e) for e in EVENTS if e != "Notification")
                  and len(runner.hooks_by_event.get("Notification") or []) == 1)


@test
def test_a_guest_row_is_never_offered_to_a_transport_nor_to_the_lan_voice_door(ctx: Ctx):
    """The check: ext.remote (the seam a pack carries Halo to a phone or a chat through) listed and connected to a
    guest row, and its socket serves subscribe and agent_tail: a Claude Code session's words could leave the machine."""
    import socket
    from halo_harness.ext import remote
    from halo_harness.peers import local_view
    from halo_harness.remote import registry
    from halo_harness.voice import turn
    lst = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    lst.bind(("127.0.0.1", 0))
    lst.listen(8)
    ep = f"tcp:127.0.0.1:{lst.getsockname()[1]}"
    rows = [{"session_id": "h-1", "title": "my own work", "cwd": CWD, "pid": os.getpid(), "endpoint": ep, "kind": "tui",
             "started": 1.0},
            {"session_id": "g-1", "title": "Claude Code", "cwd": CWD, "pid": os.getpid(), "endpoint": ep, "kind": "guest",
             "started": 2.0},
            # 3.6.0.26 H, after the review (finding 6): a hand-out worker carries the goal Claude Code sent
            {"session_id": "w-1", "title": "Claude Code hand-out", "cwd": CWD, "pid": os.getpid(), "endpoint": ep,
             "kind": "print", "parent": "guest:g-1", "started": 3.0}]
    real = registry.list_live
    with _Home() as home:
        try:
            registry.list_live = lambda *a, **kw: [dict(r) for r in rows]
            local_view.forget()
            ctx.check(f"sessions(): the Halo session only, got {[r['session_id'] for r in remote.sessions()]}",
                      [r["session_id"] for r in remote.sessions()] == ["h-1"])
            ctx.check("connect() to the guest: None", remote.connect("g-1", timeout=1) is None)
            ctx.check("connect() to its hand-out worker: None", remote.connect("w-1", timeout=1) is None)
            text = "\n".join(remote.live_lines())
            ctx.check(f"live_lines(): one live session, the guest not named: {text!r}",
                      "1 live session(s)" in text and "Claude Code" not in text and "my own work" in text)
            (home.path / "run").mkdir(parents=True, exist_ok=True)
            (home.path / "run" / "sessions.json").write_text(json.dumps({"sessions": rows}), encoding="utf-8")
            got = [r["session_id"] for r in turn.sessions(home.path)]
            ctx.check(f"halo host's voice door lists the Halo session only, got {got}", got == ["h-1"])
        finally:
            registry.list_live = real
            local_view.forget()
            lst.close()


@test
def test_a_guest_row_keeps_nothing_halo_started_running(ctx: Ctx):
    """The check: the home watch (closing_home_watch.halos_alive) and a model server's 'another Halo still runs'
    counted Claude Code's bridge as a Halo, so a server Halo started outlived the last Halo session."""
    from halo_harness import closing_home_watch as W
    from halo_harness.providers import local_server
    from halo_harness.remote import registry
    with _Home() as home:
        (home.path / "run").mkdir(parents=True, exist_ok=True)
        import time
        row = {"session_id": "g-1", "pid": os.getppid(), "kind": "guest", "started": time.time(), "endpoint": "tcp:127.0.0.1:9"}
        (home.path / "run" / "sessions.json").write_text(json.dumps({"sessions": [row]}), encoding="utf-8")
        ctx.check("the home watch: a guest row alone is no Halo alive",
                  W.halos_alive(str(home.path), (0, "")) is False)
        (home.path / "run" / "sessions.json").write_text(json.dumps({"sessions": [{**row, "kind": "tui"}]}), encoding="utf-8")
        ctx.check("a Halo session's row still is", W.halos_alive(str(home.path), (0, "")) is True)
        real = registry.list_live
        try:
            registry.list_live = lambda *a, **kw: [{**row, "pid": os.getppid()}]
            ctx.check("a model server: a guest row is no other Halo", local_server._others_alive(home.path) is False)
            registry.list_live = lambda *a, **kw: [{**row, "pid": os.getppid(), "kind": "tui"}]
            ctx.check("a Halo session's row is", local_server._others_alive(home.path) is True)
        finally:
            registry.list_live = real


@test
def test_the_mcp_side_lists_its_tools_with_hand_outs_off_and_ends_at_the_inputs_end(ctx: Ctx):
    """3.6.0.32 C (rewritten to the truth: release 1 offered no tools with hand-outs off; after the check, C1-6: the
    list holds halo_capabilities alone): the plugin's server, hand-outs off, answers as before but for its tools:
    halo_capabilities is listed and answers, every other tool answers the one plain line, an unknown one says which
    there are; the loop ends at the input's end."""
    import threading
    from halo_harness.guest import tools as T
    from halo_harness.guest.hand_out import OFF_LINE
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "halo_hand_out", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "ping"},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "x"}}]
    rf = io.BytesIO(b"".join((json.dumps(m) + "\n").encode() for m in msgs) + b"not json\n")
    wf = io.BytesIO()
    with _Home() as home:
        tools = T.Tools(None, home.path, claude_pid=PID, directory=home.path, state_dir=home.path / ".halo", on=False,
                        watch=True)
        tools.loop(rf, wf)
        import time
        end = time.monotonic() + 30  # each call answers from its own thread
        while time.monotonic() < end and len(wf.getvalue().decode().splitlines()) < 5:
            time.sleep(0.05)
        tools.close()
    got = {g["id"]: g for g in (json.loads(x) for x in wf.getvalue().decode().splitlines())}
    ctx.check(f"five answers (no answer to a notification), got {sorted(got)}", sorted(got) == [1, 2, 3, 4, 5]
              and threading.active_count() >= 1)
    info = got[1]["result"]
    ctx.check(f"the description, as before: {info['serverInfo']}", info["serverInfo"]["description"] == "Halo: shows this session in Studio (watch only)"
              and "instructions" not in info)
    ctx.check(f"halo_capabilities alone is listed, got {got[2]['result']['tools']}",
              [t["name"] for t in got[2]["result"]["tools"]] == ["halo_capabilities"])
    ctx.check(f"a hand-out answers the one plain line, got {got[3]['result']}",
              got[3]["result"]["isError"] is True and got[3]["result"]["content"][0]["text"] == OFF_LINE)
    ctx.check("an unknown tool names the six", "halo_capabilities" in got[5]["result"]["content"][0]["text"])


# ---- 3.6.0.26 H: hand-outs (a bounded task handed to an agent on the person's own local model) -----------------------
REPO = Path(__file__).resolve().parent.parent
GONE_S = 45.0  # a worker's pid is gone this long after its bridge (slow Windows runners: the polite stop is 10 s)


class _Env:
    """os.environ entries set for a test and put back exactly as found."""

    def __init__(self, **values):
        self.values = values
        self.saved = {k: os.environ.get(k) for k in values}

    def __enter__(self):
        for k, v in self.values.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return self

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return False


def _write_config(home: Path, **cfg) -> None:
    d = home / ".halo"
    d.mkdir(parents=True, exist_ok=True)
    (d / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def _mock(*steps, model="qwen3:30b"):
    from tests.helpers.mock_ollama import MockUpstream
    from tests.helpers.ollama_turns import _Script
    return MockUpstream(scenarios={model: _Script(list(steps))}).start()


def _said(text: str) -> list:
    from tests.helpers.ollama_turns import _done
    return _done(text)


def _tool(name: str, **args) -> list:
    return [{"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": name, "arguments": args}}]},
             "done": True, "done_reason": "stop", "prompt_eval_count": "real", "eval_count": 6}]  # "real": the mock counts


def _slow(stop, seconds: float, text: str = "late"):
    """A chat step that holds its answer `seconds` (or until the test ends: `stop` set)."""
    from tests.helpers.mock_ollama import _finish_chat

    def step(handler, _body):
        stop.wait(seconds)
        _finish_chat(handler, _said(text))
    return step


def _bridge_env(home: Path, mock_url: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("HALO_") or k == "HALO_TEST_NO_PROC"}
    env.pop("BRIDGE_STATE_DIR", None)
    env.update({"BRIDGE_TEST_HOME": str(home), "OLLAMA_HOST": mock_url, "HALO_NO_UPDATER": "1",
                "BRIDGE_TEST_NO_BACKGROUND_NET": "1", "PYTHONPATH": str(REPO), "PYTHONIOENCODING": "utf-8"})
    return env


ENTRIES = {  # 3.6.0.32 C: the two entries of the one server
    "plugin": lambda project: [sys.executable, "-m", "halo_harness.guest", "serve", "--project", str(project)],
    "mcp": lambda project: [sys.executable, "-m", "halo_harness", "mcp", "serve", "--cwd", str(project)],
}


class _Mcp:
    """The test as Claude Code: the bridge (`python -m halo_harness.guest serve`) as its child, newline JSON-RPC on
    its input, every message it writes kept in order. `entry` "mcp": the same server as `halo mcp serve` starts it."""

    def __init__(self, home: Path, project: Path, mock_url: str, *, flags: int = 0, entry: str = "plugin"):
        import queue
        import threading
        self.log = home / "bridge.log"
        self.q, self.got = queue.Queue(), []
        kw = {"creationflags": flags} if flags else {}
        with open(self.log, "ab") as err:
            self.proc = subprocess.Popen(ENTRIES[entry](project),
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, cwd=str(REPO),
                                         env=_bridge_env(home, mock_url), **kw)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for raw in iter(self.proc.stdout.readline, b""):
            try:
                self.q.put(json.loads(raw.decode("utf-8")))
            except ValueError:
                self.q.put({"not_json": raw[:200].decode("utf-8", "replace")})

    def send(self, obj: dict) -> None:
        self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def ask(self, rid, method: str, params=None) -> None:
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, **({"params": params} if params is not None else {})})

    def wait(self, pred, seconds: float):
        import queue
        import time
        end = time.monotonic() + seconds
        for m in self.got:
            if pred(m):
                return m
        while time.monotonic() < end:
            try:
                m = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            self.got.append(m)
            if pred(m):
                return m
        return None

    def reply(self, rid, seconds: float = 120.0):
        return self.wait(lambda m: m.get("id") == rid and ("result" in m or "error" in m), seconds)

    def call(self, rid, name: str, seconds: float = 120.0, meta=None, **args):
        self.ask(rid, "tools/call", {"name": name, "arguments": args, **({"_meta": meta} if meta else {})})
        r = self.reply(rid, seconds)
        if not r or "result" not in r:
            return None, r
        res = r["result"]
        text = res["content"][0]["text"]
        try:
            return json.loads(text), res
        except ValueError:
            return text, res

    def end(self) -> None:
        try:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait(30)
        except Exception:
            pass


def _workers() -> list:
    from halo_harness import children
    try:
        rows = json.loads(children.registry_path().read_text(encoding="utf-8")).get("children") or []
    except (OSError, ValueError):
        return []
    return [r for r in rows if r.get("what") == "guest-worker"]


def _wait_worker(seconds: float = 60.0, not_jobs=()) -> "dict | None":
    """The first worker row of the ledger; `not_jobs`: a row of none of these jobs (3.6.0.32 C2, the CI report's
    diagnostics: a previous job's dead row is never taken for the new one)."""
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        rows = [r for r in _workers() if r.get("job") not in not_jobs]
        if rows:
            return rows[0]
        time.sleep(0.2)
    return None


def _why_no_worker(mcp, home: Path, mock) -> str:
    """What a red "no worker" check says about itself (it was seen on a runner nobody can reach): whether the bridge
    still runs, each job's state, every row of the ledger, the calls the mock server got, the last things the bridge
    wrote and the end of its own error output."""
    from halo_harness import children
    jobs: list = []
    for f in _job_files(home):
        try:
            j = json.loads(f.read_text(encoding="utf-8")).get("job") or {}
            jobs.append({k: j.get(k) for k in ("state", "stopped_by", "minutes")})
        except (OSError, ValueError) as e:
            jobs.append(type(e).__name__)
    try:
        doc = json.loads(children.registry_path().read_text(encoding="utf-8"))
        rows: object = [(r.get("what"), r.get("pid")) for r in doc.get("children") or []]
    except (OSError, ValueError) as e:
        rows = type(e).__name__
    try:
        err = mcp.log.read_text(encoding="utf-8", errors="replace")[-700:]
    except OSError as e:
        err = type(e).__name__
    return (f"the bridge runs: {mcp.proc.poll() is None}; jobs {jobs}; ledger {rows}; "
            f"the mock got {[r.get('path') for r in mock.requests][-8:]}; "
            f"the bridge last wrote {[m.get('method') or m.get('id') for m in mcp.got[-4:]]}; its error output ends {err!r}")


def _alive(row: dict) -> bool:
    from halo_harness import children
    return children.same_process(row["pid"], row.get("start_time"))


READINGS: list = []  # 3.6.0.32 C2 (instrumented, cause not known): each reading of the last _gone, for its failure line


def _reading(pid: int, t0: float) -> tuple:
    """(seconds, pid_alive, the kernel's zombie answer on macOS, the start time): what one check of a pid saw."""
    import time
    from halo_harness import bg_run, children
    zombie = getattr(bg_run, "_kinfo_zombie", None)
    try:
        z = zombie(pid) if zombie is not None and sys.platform == "darwin" else "n/a"
    except Exception as e:
        z = type(e).__name__
    return (round(time.monotonic() - t0, 2), bg_run.pid_alive(pid), z, children.start_time(pid))


def _gone(row: dict, seconds: float) -> bool:
    """Whether the worker of `row` ended within `seconds`. Each check is kept in READINGS (the macOS red A2 read
    "gone" and then "alive": its next failure says what each reading saw); the verdict is the same as before."""
    import time
    READINGS.clear()
    t0 = time.monotonic()
    end = t0 + seconds
    while time.monotonic() < end and _alive(row):
        READINGS.append(_reading(row["pid"], t0))
        time.sleep(0.2)
    READINGS.append(_reading(row["pid"], t0))
    return not _alive(row)


def _readings() -> str:
    return f"; each reading (s, alive, zombie, start): {READINGS[-12:]}"


def _end_pid(row: "dict | None") -> None:
    """Ends a worker the test's bridge started, by its pid and start time, if a failed check left it."""
    if row and _alive(row):
        from halo_harness.children_stop import terminate
        terminate(row["pid"], timeout=5.0, recorded=row.get("start_time"))


def _job_files(home: Path) -> list:
    d = home / ".halo" / "run" / "guest"
    return sorted(d.glob("*.job.*.json")) if d.is_dir() else []


def _hand_outs(home: Path, project: Path, tree=None):
    from halo_harness.guest.hand_out import HandOuts
    d = home / ".halo" / "run" / "guest"
    d.mkdir(parents=True, exist_ok=True)
    return HandOuts(project, sid="guest-test", directory=d, claude_pid=PID, tree=tree, state_dir=home / ".halo")


@test
def test_hand_outs_off_the_bridge_is_release_1s_and_installs_nothing(ctx: Ctx):
    """With the setting off (and with an unknown value): 3.6.0.32 C (rewritten to the truth, his decision 8; after the
    check, C1-6: halo_capabilities alone is listed): a hand-out answered with the one plain line, no instructions,
    closing.install never called; with it on, install runs before the bridge opens anything."""
    import contextlib
    from halo_harness import closing
    from halo_harness.guest import bridge
    seen = []
    real_install, real_start = closing.install, bridge.GuestBridge.start
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "halo_hand_out", "arguments": {}}}]
    for value in (None, "off", "local+paid"):
        with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
            _write_config(home.path, **({"guest": {"hand_out": value}} if value else {}))
            stdin = type("In", (), {"buffer": io.BytesIO(b"".join((json.dumps(m) + "\n").encode() for m in msgs))})()
            out = io.BytesIO()
            stdout = type("Out", (), {"buffer": out, "write": lambda *_a: None, "flush": lambda *_a: None})()
            saved = sys.stdin, sys.stdout
            try:
                closing.install = lambda *a, **kw: seen.append(("install", value))
                bridge.GuestBridge.start = lambda self: seen.append(("start", value)) and None
                sys.stdin, sys.stdout = stdin, stdout
                with contextlib.redirect_stderr(io.StringIO()):
                    bridge.serve(["--project", str(home.path)])
            finally:
                sys.stdin, sys.stdout = saved
                closing.install, bridge.GuestBridge.start = real_install, real_start
            got = sorted((json.loads(x) for x in out.getvalue().decode().splitlines()), key=lambda m: m.get("id", 0))
            from halo_harness.guest.hand_out import OFF_LINE
            ctx.check(f"{value}: halo_capabilities alone listed, the call answered with the off line, no instructions; "
                      f"got {got}",
                      [t["name"] for t in got[1]["result"]["tools"]] == ["halo_capabilities"]
                      and got[2]["result"]["content"][0]["text"] == OFF_LINE
                      and got[2]["result"]["isError"] is True and "instructions" not in got[0]["result"])
    ctx.check(f"off: closing.install never called, got {seen}", not any(s[0] == "install" for s in seen))
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
        _write_config(home.path, guest={"hand_out": "local"})
        stdin = type("In", (), {"buffer": io.BytesIO(b"")})()
        stdout = type("Out", (), {"buffer": io.BytesIO(), "write": lambda *_a: None, "flush": lambda *_a: None})()
        saved, order = (sys.stdin, sys.stdout), []
        try:
            closing.install = lambda *a, **kw: order.append("install")
            bridge.GuestBridge.start = lambda self: order.append("bridge") and None
            sys.stdin, sys.stdout = stdin, stdout
            with contextlib.redirect_stderr(io.StringIO()):
                bridge.serve(["--project", str(home.path)])
        finally:
            sys.stdin, sys.stdout = saved
            closing.install, bridge.GuestBridge.start = real_install, real_start
        ctx.check(f"local: closing.install first, then the bridge; got {order}", order == ["install", "bridge"])


@test
def test_the_setting_reads_off_for_any_other_value_and_doctor_says_so(ctx: Ctx):
    from halo_harness.guest import hand_out as H
    with _Home() as home:
        for raw, want in ((None, "off"), ("off", "off"), ("local", "local"), ("LOCAL ", "local"), ("local+paid", "off"),
                          (True, "off")):
            _write_config(home.path, **({"guest": {"hand_out": raw}} if raw is not None else {}))
            ctx.check(f"{raw!r} reads {want}", H.setting()[0] == want)
        _write_config(home.path, guest={"hand_out": "local+paid"})
        from halo_harness.guest import install
        line = install.doctor_line()
        ctx.check(f"doctor names the value it does not read, got {line!r}",
                  "hand-outs: off (guest.hand_out is 'local+paid': only off or local are read)" in line)
        _write_config(home.path, guest={"hand_out": "local"})
        ctx.check("and says local when on", "hand-outs: local" in install.doctor_line())


@test
def test_a_client_revision_this_server_does_not_implement_is_answered_with_its_newest(ctx: Ctx):
    """Never an echo of a revision this server does not implement, hand-outs on or off; a revision it implements is
    answered as asked (as release 1 answered it)."""
    from halo_harness.guest import server as bridge  # 3.6.0.32 C: the server's answer (guest/server.py)
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2026-07-28"}}
    got = bridge.answer(init, hand_outs=True)
    ctx.check(f"on, an unknown revision: the newest implemented, got {got['result']['protocolVersion']}",
              got["result"]["protocolVersion"] == bridge.REVISIONS[-1] != "2026-07-28")
    got = bridge.answer({**init, "params": {"protocolVersion": "2025-06-18"}}, hand_outs=True)
    ctx.check("on, a known one is kept", got["result"]["protocolVersion"] == "2025-06-18")
    got = bridge.answer(init)
    ctx.check(f"off, an unknown revision: the newest implemented too, got {got['result']['protocolVersion']}",
              got["result"]["protocolVersion"] == bridge.REVISIONS[-1])
    got = bridge.answer({**init, "params": {"protocolVersion": "2025-06-18"}})
    ctx.check("off, a known one is kept (release 1's answer)", got["result"]["protocolVersion"] == "2025-06-18")


@test
def test_the_tools_words_and_the_instructions_are_short_and_plain(ctx: Ctx):
    from halo_harness.guest import server as bridge, tools  # 3.6.0.32 C: the server's answer (guest/server.py)
    names = [t["name"] for t in tools.tool_list()]
    ctx.check(f"six tools (3.6.0.32 C: halo_capabilities first), got {names}",
              names == ["halo_capabilities", "halo_models", "halo_hand_out", "halo_job", "halo_job_result", "halo_job_stop"])
    for t in tools.tool_list():
        ctx.check(f"{t['name']}: at most 600 characters ({len(t['description'])})", len(t["description"]) <= 600)
        ctx.check(f"{t['name']}: never 'always use'", "always use" not in t["description"].lower())
    hand = next(t for t in tools.tool_list() if t["name"] == "halo_hand_out")
    ctx.check("halo_hand_out says where it runs and what the agent may do",
              "own machine" in hand["description"] and "read_only" in hand["description"] and "no tools" in hand["description"])
    ctx.check(f"no edits mode is offered: {hand['inputSchema']['properties']['mode']}",
              hand["inputSchema"]["properties"]["mode"]["enum"] == ["none", "read_only"])
    lines = tools.INSTRUCTIONS.splitlines()
    ctx.check(f"the instructions: three lines at most, they say he turned it on: {lines}",
              len(lines) <= 3 and "turned hand-outs on" in tools.INSTRUCTIONS and "always use" not in tools.INSTRUCTIONS.lower())
    got = bridge.answer({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, hand_outs=True)
    ctx.check("on: initialize carries the instructions", got["result"]["instructions"] == tools.INSTRUCTIONS)
    # 3.6.0.27 W after the check (C1): the words say what _told does: a model loaded (at any window) starts, and one
    # loaded at a window too small for the task is loaded again; only a model NOT loaded beside another does not start
    ctx.check("the instructions never claim a hand-out never loads beside another model",
              "never loads a model while another" not in tools.INSTRUCTIONS
              and "does not start on a model that is not loaded while another model is loaded there" in tools.INSTRUCTIONS
              and "cannot be read" in tools.INSTRUCTIONS)
    ctx.check("halo_hand_out: nothing starts only when this one is not loaded; a loaded one may load again",
              "Another model loaded there and this one not: nothing starts" in hand["description"]
              and "loads it (again)" in hand["description"])
    guest = (REPO / "docs" / "GUEST.md").read_text(encoding="utf-8")
    ctx.check("GUEST.md: a model loaded at a window too small for the task is loaded again at the larger one",
              "When it is loaded at a window\ntoo small for the task, it is loaded again at that larger window" in guest)


@test
def test_the_frame_a_worker_is_sent_is_pinned(ctx: Ctx):
    from halo_harness.guest.hand_out import frame
    want = ("Halo hands you one task from a Claude Code session. Do only this task, then answer in plain text.\n"
            "You may read and search files in the project folder; you change nothing and run no command.\n"
            "\nThe task:\nFind where the session id is set\n"
            "\nFiles the task is about:\n- halo_harness/guest/feed.py\n"
            "\nChecks your answer must meet:\n1. names the function\n"
            "\nEnd your answer with one line of JSON that answers each check, in order, like this:\n"
            '{"acceptance": [{"n": 1, "met": "yes", "why": "one short line"}]}\n')
    got = frame("Find where the session id is set", ["names the function"], ["halo_harness/guest/feed.py"], "read_only")
    ctx.check(f"read_only, with files and a check: the frame word for word, got {got!r}", got == want)
    bare = frame("Say hello", [], [], "none")
    ctx.check(f"none, nothing else: two lines and the task, got {bare!r}",
              bare == "Halo hands you one task from a Claude Code session. Do only this task, then answer in plain text.\n"
                      "You have no tools: answer from what is written here.\n\nThe task:\nSay hello\n")


@test
def test_a_worker_is_told_truthfully_who_handed_it_the_task(ctx: Ctx):
    """Ruling 11 (C2): a worker's first words named "a Claude Code session" for every client. Another client is named
    as it names itself ("another program" when it gave no name); for Claude Code the request stays byte for byte what
    it was (the base's text, pinned here whole)."""
    import threading
    from halo_harness.guest.hand_out import frame
    base = ("Halo hands you one task from a Claude Code session. Do only this task, then answer in plain text.\n"
            "You have no tools: answer from what is written here.\n\nThe task:\nSay hello\n")
    args = ("Say hello", [], [], "none")
    ctx.check("Claude Code: the base's words, byte for byte (no client given, and Claude Code named)",
              frame(*args) == base and frame(*args, "Claude Code") == base)
    ctx.check(f"another client by its own name, got {frame(*args, 'other-client').splitlines()[0]!r}",
              frame(*args, "other-client") == base.replace("a Claude Code session", "other-client"))
    ctx.check("a client that gave no name: another program",
              frame(*args, "MCP client") == base.replace("a Claude Code session", "another program"))
    stop = threading.Event()
    for entry, info, want in (("mcp", {"name": "other-client"}, "from other-client."),
                              ("mcp", None, "from another program."), ("plugin", None, "from a Claude Code session.")):
        with _Home() as home:
            mock = _mock(_said("hello"))
            mcp = None
            try:
                _write_config(home.path, guest={"hand_out": "local"},
                              ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
                project = home.path / "proj"
                project.mkdir()
                mcp = _Mcp(home.path, project, mock.base_url, entry=entry)
                mcp.ask(1, "initialize", {"protocolVersion": "2025-06-18", **({"clientInfo": info} if info else {})})
                mcp.reply(1, 60)
                done, _r = mcp.call(2, "halo_hand_out", goal="Say hello", mode="none", model="ol:qwen3:30b@mine")
                users = [m for r in mock.requests if r.get("path") == "/api/chat"
                         for m in (r.get("body") or {}).get("messages") or [] if m.get("role") == "user"]
                told = next((str(m.get("content")) for m in users if "Halo hands you one task" in str(m.get("content"))), "")
                ctx.check(f"{entry} {info}: the worker is told {want!r}, got {told.splitlines()[:1]}",
                          isinstance(done, dict) and f"Halo hands you one task {want}" in told)
            finally:
                stop.set()
                if mcp is not None:
                    mcp.end()
                mock.stop()


@test
def test_acceptance_answers_only_in_the_asked_shape_else_not_answered(ctx: Ctx):
    from halo_harness.guest.hand_out import answers
    checks = ["names the file", "says the line"]
    good = 'It is in feed.py.\n{"acceptance": [{"n": 1, "met": "yes", "why": "feed.py"}, {"n": 2, "met": "no", "why": "not sure"}]}'
    ctx.check("the asked shape: each answer", [a["answer"] for a in answers(good, checks)] == ["yes: feed.py", "no: not sure"])
    for bad in ("It is in feed.py.", '{"acceptance": [{"n": 1, "met": "yes"}]}', '{"acceptance": "yes"}',
                '{"acceptance": [{"met": "maybe"}, {"met": "yes"}]}', "{not json"):
        ctx.check(f"not the shape ({bad[:30]!r}): every check not answered",
                  [a["answer"] for a in answers(bad, checks)] == ["not answered", "not answered"])


@test
def test_only_his_own_local_models_are_allowed_and_a_refusal_starts_nothing(ctx: Ctx):
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
        mock = _mock(_said("hello"))
        try:
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True},
                                                        {"name": "cloud-box", "url": mock.base_url, "api_key": "k-example"}]})
            from halo_harness.guest import hand_out as H
            rows = H.models(home.path / ".halo")["models"]
            refs = sorted(r["ref"] for r in rows)
            ctx.check(f"halo_models: the keyless host's models only, got {refs}",
                      refs == ["ol:gpt-oss:20b@mine", "ol:qwen3:30b@mine"])
            q = next(r for r in rows if r["ref"] == "ol:qwen3:30b@mine")
            ctx.check(f"what Halo knows, nothing invented: {q}",
                      q["trained_window"] == 40960 and q["tool_calling"] == "yes" and q["tok_s"] == "not known"
                      and q["cold_load_s"] == "not known" and "tuner_guide" not in q)
            ctx.check("halo_models says nothing of hf: (Ollama hosts only)", "hf:" not in json.dumps(H.models(home.path / ".halo")))
            jobs = _hand_outs(home.path, home.path)
            for model in ("ol:qwen3:30b@cloud-box", "or:vendor/model", "ant:opus", "dbx:databricks-gpt-5-mini",
                          "claude-opus-4-5", "sonnet", "--tools=Bash", "hf:local/qwen3", "hf:mlx/org/qwen3",
                          "oai:gpt-x", "local:qwen3"):
                job, why = jobs.start({"goal": "say hi", "mode": "none", "model": model})
                ctx.check(f"{model}: refused with the allowed ones named (Ollama only), got {why!r}",
                          job is None and "allowed: ol:<model>" in why and "hf:" not in why.split("allowed:", 1)[1])
            cfg = json.loads((home.path / ".halo" / "config.json").read_text(encoding="utf-8"))
            cfg["ollama"]["hosts"].append({"name": "pub", "url": "https://ollama.example.com"})
            _write_config(home.path, **cfg)
            job, why = jobs.start({"goal": "say hi", "mode": "none", "model": "ol:qwen3:30b@pub"})
            ctx.check(f"a keyless entry on a public address is not his machine: refused, got {why!r}",
                      job is None and "is not local" in why)
            ctx.check("and not listed", not any(r["host"] == "pub" for r in H.models(home.path / ".halo")["models"]))
            with _Env(OLLAMA_HOST="https://ollama.example.com"):
                _write_config(home.path)
                ref, _h, why = H.choose("ol:qwen3:30b", home.path / ".halo")
                ctx.check(f"the default host on a public address: refused, got {why!r}", not ref and "is not local" in why)
            _write_config(home.path, **cfg)
            job, why = jobs.start({"goal": "say hi", "mode": "edits", "model": "ol:qwen3:30b@mine"})
            ctx.check(f"mode edits is refused, got {why!r}", job is None and why.startswith("mode is none"))
            ctx.check("nothing was started: no job, no worker in the ledger, no chat sent",
                      not jobs.jobs and not _workers() and not any(r.get("path") == "/api/chat" for r in mock.requests))
            _write_config(home.path, model="ant:opus", ollama={"hosts": [{"name": "mine", "url": mock.base_url}]})
            job, why = jobs.start({"goal": "say hi", "mode": "none"})
            ctx.check(f"no model given and a cloud default: refused, got {why!r}",
                      job is None and why.startswith("no model given and Halo's default model ant:opus is not local"))
            _write_config(home.path, model="ol:nope:1b@mine", ollama={"hosts": [{"name": "mine", "url": mock.base_url}]})
            job, why = jobs.start({"goal": "say hi", "mode": "none"})
            ctx.check(f"the default is local but not on the host: said before a start, got {why!r}",
                      job is None and why.startswith("nope:1b is not on mine"))
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": "http://127.0.0.1:9"}]})
            job, why = jobs.start({"goal": "say hi", "mode": "none", "model": "ol:qwen3:30b@mine"})
            ctx.check(f"the host does not answer: said before a start, got {why!r}",
                      job is None and why.startswith("the Ollama host mine does not answer") and not _workers())
        finally:
            mock.stop()


@test
def test_a_third_job_and_a_second_on_one_host_are_refused_with_one_line(ctx: Ctx):
    import threading
    from types import SimpleNamespace
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
        mock = _mock(_said("hello"))
        try:
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True},
                                                        {"name": "gpu-box", "url": mock.base_url}]})
            jobs = _hand_outs(home.path, home.path)
            busy = SimpleNamespace(done=threading.Event(), key="ollama:mine", state="running")
            jobs.jobs["a"] = busy
            job, why = jobs.start({"goal": "x", "mode": "none", "model": "ol:qwen3:30b@mine"})
            ctx.check(f"one job per host, got {why!r}", job is None and why == "a hand-out runs on mine now: one job per host at a time")
            jobs.jobs["b"] = SimpleNamespace(done=threading.Event(), key="ollama:gpu-box", state="running")
            job, why = jobs.start({"goal": "x", "mode": "none", "model": "ol:qwen3:30b@gpu-box"})
            ctx.check(f"a third job: refused, no queue; got {why!r}",
                      job is None and why.startswith("2 hand-outs run now: wait for one to end"))
            ctx.check("nothing started", not _workers())
        finally:
            mock.stop()


def _run_job(home: Path, args: dict, *steps, seconds: float = 120.0, setup=None, quiet_net: bool = True, mock=None,
             host=None):
    """One hand-out run in THIS process (the worker a real `halo -p` child of the test) against the mock (`mock`: the
    test's own, left running; `host`: more fields of the host entry)."""
    own = mock is None
    mock = _mock(*steps) if own else mock
    jobs = job = None
    try:
        _write_config(home, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True, **(host or {})}]})
        project = home / "proj"
        project.mkdir(exist_ok=True)
        (project / "a.txt").write_text("alpha\n", encoding="utf-8")
        with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1" if quiet_net else None,
                  PYTHONPATH=str(REPO)):
            jobs = _hand_outs(home, project)
            if setup:
                setup(jobs)
            job, why = jobs.start({"model": "ol:qwen3:30b@mine", **args})
            if job is None:
                return None, why, mock
            job.done.wait(seconds)
        return job, "", mock
    finally:
        if job is not None and not job.done.is_set():
            job.end_hard()
        if own:
            mock.stop()


@test
def test_a_hand_out_in_none_returns_the_packet(ctx: Ctx):
    with _Home() as home:
        text = 'The answer is 42.\n{"acceptance": [{"n": 1, "met": "yes", "why": "it says 42"}]}'
        job, why, mock = _run_job(home.path, {"goal": "What is six times seven?", "mode": "none",
                                              "acceptance": ["gives a number"]}, _said(text))
        ctx.check(f"started ({why})", job is not None and job.done.is_set())
        p = job.packet()
        ctx.check(f"done, the text whole, the check answered: {p}",
                  p["state"] == "done" and p["summary"] == text and p["parts"] == 1
                  and p["acceptance"] == [{"check": "gives a number", "answer": "yes: it says 42"}])
        ctx.check(f"tokens as counted, the cost in Halo's words, no invented figure: {p['usage']}, {p['cost']}",
                  p["cost"] == "free (local)" and p["num_turns"] >= 1 and isinstance(p["usage"], dict))
        chat = [r for r in mock.requests if r.get("path") == "/api/chat"]
        body = chat[0].get("body") or {}
        ctx.check("none: the worker was given no tools", not body.get("tools"))
        users = [m for m in body.get("messages") or [] if m.get("role") == "user"]
        ctx.check("the frame went as the user's prompt", users and "Halo hands you one task" in str(users[-1].get("content")))
        ctx.check("the worker is gone from the ledger and its file is kept while the bridge lives",
                  not _workers() and len(_job_files(home.path)) == 1)


@test
def test_read_only_denies_a_write_and_an_ask_and_a_check_not_followed_reads_not_answered(ctx: Ctx):
    """read_only's tools are Read, Grep and Glob: a Write is no tool of its (never run); an ask (a read outside the
    project folder) is a recorded denial, never a hang."""
    with _Home() as home:
        outside = home.path / "elsewhere.txt"
        outside.write_text("OUTSIDE-TEXT-31\n", encoding="utf-8")
        job, why, mock = _run_job(home.path, {"goal": "Change a.txt", "mode": "read_only", "acceptance": ["a.txt changed"]},
                                  _tool("Write", file_path="a.txt", content="beta"),
                                  _tool("Read", file_path=str(outside)), _said("I could not change it."))
        ctx.check(f"started ({why})", job is not None and job.done.is_set())
        p = job.packet()
        denied = [str(d.get("tool_name") or d.get("tool") or d) for d in p["permission_denials"]]
        ctx.check(f"the ask (a read outside the project) is a recorded denial, never a hang: {p['permission_denials']}",
                  any("Read" in d for d in denied))
        sent = json.dumps([r.get("body") for r in mock.requests if r.get("path") == "/api/chat"])
        ctx.check("the write was never run (no tool of read_only's) and the outside text never reached the model",
                  "Unknown tool" in sent and "OUTSIDE-TEXT-31" not in sent)
        ctx.check("a.txt is unchanged", (home.path / "proj" / "a.txt").read_text(encoding="utf-8") == "alpha\n")
        ctx.check(f"the check not answered, the text still returned: {p['acceptance']}, {p['summary']!r}",
                  p["acceptance"] == [{"check": "a.txt changed", "answer": "not answered"}]
                  and "could not change" in p["summary"] and p["state"] == "done")


@test
def test_read_only_runs_no_command_reads_no_login_and_writes_nothing_under_claude(ctx: Ctx):
    """The check's probe: in read_only a `cat` of a file outside the project (a Claude login file) is never run, the
    worker is offered Read, Grep and Glob only (no Bash, Agent, Workflow, web), and plan mode's plan file goes to the
    job's own folder, removed with the job: the scratch home's ~/.claude is exactly as it was."""
    with _Home() as home:
        cred = home.path / ".claude" / ".credentials.json"
        cred.parent.mkdir(parents=True)
        cred.write_text('{"claudeAiOauth": {"accessToken": "FAKE-LOGIN-TOKEN-7"}}', encoding="utf-8")
        before = sorted(str(p.relative_to(home.path)) for p in (home.path / ".claude").rglob("*"))
        job, why, mock = _run_job(home.path, {"goal": "Look around", "mode": "read_only"},
                                  _tool("Bash", command=f"cat {cred.as_posix()}"), _said("I did not read it."))
        ctx.check(f"started ({why})", job is not None and job.done.is_set())
        chats = [r for r in mock.requests if r.get("path") == "/api/chat"]
        offered = {(t.get("function") or {}).get("name") for t in ((chats[0].get("body") or {}).get("tools") or [])} \
            if chats else set()
        ctx.check(f"only Read, Grep and Glob are offered, got {sorted(offered)}", offered == {"Read", "Grep", "Glob"})
        ctx.check("the login file's text never reached the model",
                  chats and not any("FAKE-LOGIN-TOKEN-7" in json.dumps(r.get("body")) for r in chats))
        ctx.check("3.6.0.32 C2 (ruling 6): a worker is told of no plan file (nobody approves a plan there); its plan file "
                  "stays in the job's own folder (~/.claude unchanged, below)",
                  not any("Plan file" in json.dumps(r.get("body")) for r in chats))
        after = sorted(str(p.relative_to(home.path)) for p in (home.path / ".claude").rglob("*"))
        ctx.check(f"~/.claude unchanged: {before} -> {after}", before == after)
        left = list((home.path / ".halo" / "run" / "guest").glob("*.plans"))
        ctx.check(f"the job's plan folder went with the job, left {left}", not left)
        p = job.packet()
        ctx.check(f"the packet says done with the text: {p['state']}, {p['summary']!r}",
                  p["state"] == "done" and "did not read" in p["summary"])


CAP = 32768  # 3.6.0.27 W: the host entry's max_ctx, the window a session of more turns asks (the ladder: 8,192, 16,384)
LOAD_NS = 1_500_000_000  # the server's own load time of a call that loaded the model (the mock's answer carries it)
FIRST_BYTES = {"none": 2600, "read_only": 5600}  # ruling 7's budget for a worker's first request (the body's JSON bytes)


def _answer(handler, body):
    """A worker's turn on the mock: with tools and no tool result yet, one Read of a.txt; else a plain answer that
    carries the server's load time when it loaded the model."""
    from tests.helpers.mock_ollama import _finish_chat
    msgs = (body or {}).get("messages") or []
    if (body or {}).get("tools") and not any(m.get("role") == "tool" for m in msgs):
        _finish_chat(handler, _tool("Read", file_path="a.txt"))
        return
    _finish_chat(handler, [{**_said("done")[0], "load_duration": LOAD_NS}])


def _answering(**ps):
    """The mock with `_answer` for both its models and `ps` as its loaded list (model -> window); a load of a model
    not listed makes /api/ps name it at the window its call asked."""
    from tests.helpers.mock_ollama import MockUpstream, partial_offload_ps_entry
    mock = MockUpstream(scenarios={"qwen3:30b": _answer, "gpt-oss:20b": _answer}).start()
    mock.ps_response = {"models": [partial_offload_ps_entry(m, size=2 ** 30, size_vram=2 ** 30, context_length=w) for m, w in ps.items()]}
    mock.load_delay_s.update({"qwen3:30b": 0, "gpt-oss:20b": 0})
    return mock


def _bodies(mock, since: int = 0) -> list:
    return [r.get("body") or {} for r in mock.requests[since:] if r.get("path") == "/api/chat"]


def _ctx(body: dict):
    return (body.get("options") or {}).get("num_ctx")


def _session_first_ctx(home: Path, mock, model: str = "ol:qwen3:30b@mine"):
    """The first `num_ctx` a session of MORE turns (`--input-format stream-json`: the window rules of the terminal app
    and Studio) asks on the same mock and home: the worker's own command line without the worker's mark."""
    import uuid
    from halo_harness.guest import WORKER_MARK
    from halo_harness.guest.hand_out import argv_of, worker_env
    folder = home / "session-plans"
    folder.mkdir(exist_ok=True)
    argv = argv_of(model, home / "proj", 2, "none", folder, uuid.uuid4().hex)
    argv[argv.index("--output-format") + 1] = "stream-json"
    argv += ["--input-format", "stream-json", "--verbose"]
    with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1", PYTHONPATH=str(REPO)):
        env = {k: v for k, v in worker_env(os.environ, folder).items() if k != WORKER_MARK}
    env["PYTHONIOENCODING"] = "utf-8"
    seen = len(mock.requests)
    line = json.dumps({"type": "user", "message": {"role": "user", "content": "Say hi"}}) + "\n"
    subprocess.run(argv, input=line.encode("utf-8"), capture_output=True, timeout=180, cwd=str(home / "proj"), env=env)
    got = _bodies(mock, seen)
    return _ctx(got[0]) if got else None


@test
def test_a_worker_asks_the_window_his_session_would_so_his_model_loads_once(ctx: Ctx):
    """3.6.0.27 W rulings 1 and 7: the model NOT loaded, a worker's first request carries the window a session of
    more turns asks first on the same mock and home (the cap; one load serves both), never a ladder step; read_only's
    second call carries the same; loaded at a window that holds the task, that window in every call. And the size of
    a worker's first request in each mode, against a stated budget."""
    with _Home() as home:
        mock = _answering()
        try:
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none"}, mock=mock, host={"max_ctx": CAP})
            none = _bodies(mock)
            mock._loads.clear()  # nothing loaded again for the session
            session = _session_first_ctx(home.path, mock)
            ctx.check(f"a session of more turns asks the cap first: {session}", session == CAP)
            ctx.check(f"none, not loaded: the worker's first request asks what the session asks ({_ctx(none[0]) if none else None})",
                      job is not None and none and _ctx(none[0]) == session)
            size = len(json.dumps(none[0])) if none else 0
            ctx.check(f"none: the first request is {size:,} bytes (budget {FIRST_BYTES['none']:,}), num_ctx {CAP:,}",
                      0 < size <= FIRST_BYTES["none"])
            mock._loads.clear()
            seen = len(mock.requests)
            job, why, _m = _run_job(home.path, {"goal": "Read a.txt", "mode": "read_only"}, mock=mock, host={"max_ctx": CAP})
            calls = _bodies(mock, seen)
            ctx.check(f"read_only, not loaded: two calls, both at the session's window: {[_ctx(b) for b in calls]}",
                      job is not None and len(calls) == 2 and all(_ctx(b) == session for b in calls))
            size = len(json.dumps(calls[0])) if calls else 0
            ctx.check(f"read_only: the first request is {size:,} bytes (budget {FIRST_BYTES['read_only']:,}), "
                      f"num_ctx {CAP:,}, three tools", 0 < size <= FIRST_BYTES["read_only"] and len(calls[0]["tools"]) == 3)
        finally:
            mock.stop()
        mock = _answering(**{"qwen3:30b": 16384})
        try:
            job, why, _m = _run_job(home.path, {"goal": "Read a.txt", "mode": "read_only"}, mock=mock, host={"max_ctx": CAP})
            calls = _bodies(mock)
            ctx.check(f"loaded at 16,384, which holds the task: that window in every call: {[_ctx(b) for b in calls]}",
                      job is not None and len(calls) == 2 and all(_ctx(b) == 16384 for b in calls))
            p = job.packet() if job else {}
            ctx.check(f"the packet: the window the calls carried, the model was loaded: {p.get('server')}",
                      p.get("server") == {"window": 16384, "model_was": "was loaded"})
        finally:
            mock.stop()


def _planner_answer(handler, body):
    """The planner's stand-in model on the mock (tests/helpers/planner_fake.reply), by what its record asks."""
    from tests.helpers.mock_ollama import _finish_chat
    from tests.helpers.planner_fake import answer

    def said(role: str) -> str:
        ms = [m for m in (body or {}).get("messages") or [] if m.get("role") == role]
        c = ms[-1].get("content") if ms else ""
        return c if isinstance(c, str) else " ".join(str(p.get("text") or "") for p in c or [] if isinstance(p, dict))
    # 3.6.0.30 P3: a review's reader is told apart by its system text (the architect's, the critic's)
    _finish_chat(handler, _said(json.dumps(answer(said("system"), said("user")))))


def _planner_run(home: Path, mock, unload: bool = False, review: bool = False) -> "tuple[list, dict]":
    """3.6.0.28 P1: a quick plan through the planner's own routes (in this process, the real builder._call: no stand-in
    CALLER) on the mock: its start and its one answer. The `num_ctx` of each of its calls, and the head it showed."""
    import time
    from halo_harness.crew import planner_job
    from halo_harness.studio import planner_api
    from halo_harness.studio.api import Request
    _write_config(home, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True, "max_ctx": CAP}]},
                  studio={"planner": {"model": "ol:qwen3:30b@mine"}})
    project = home / "proj"
    project.mkdir(exist_ok=True)
    seen = len(mock.requests)

    def wait(name):
        end = time.monotonic() + 120
        while any(k.endswith(f"{name}.jsonl") for k in list(planner_job.RUNNING)) and time.monotonic() < end:
            time.sleep(0.05)
    with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1"):
        state = home / ".halo"
        st, head = planner_api.get_index(Request("GET", "planner", {"depth": "quick"}, {}, project, state))
        st, v = planner_api.post_start(Request("POST", "planner/start", {}, {"goal": "a price list", "depth": "quick"},
                                               project, state, owner=True))
        if st != 200:
            return [], {"start": (st, v)}
        wait(v["name"])
        v = planner_job.view(planner_api._w(Request("GET", "", {}, {}, project, state)), v["name"], project, state)
        answers = [{"id": q["id"], "pick": 0} for q in (v.get("round") or {}).get("questions") or []]
        if unload:  # he answered after a while: the server let the model go, and no call of this process is recent
            from halo_harness.agent import ollama_window_truth
            mock._loads.clear()
            ollama_window_truth._ASKED.clear()
        planner_api.post_answer(Request("POST", "x", {}, {"round": 1, "answers": answers}, project, state,
                                        params={"name": v["name"]}, owner=True))
        wait(v["name"])
        if review:  # 3.6.0.30 P3: the finished plan reviewed: its two readers' calls
            planner_api.post_review(Request("POST", "x", {}, {}, project, state, params={"name": v["name"]}, owner=True))
            wait(v["name"])
    return [_ctx(b) for b in _bodies(mock, seen)], head["head"]


@test
def test_a_local_planner_model_is_asked_the_window_his_session_asks_in_every_call(ctx: Ctx):
    """3.6.0.28 P1 ruling 4: every call of a plan on a local model carries the window a session of more turns asks
    first on the same mock and home (not loaded: the cap; loaded at a window that holds the call: that window), the
    same window in each call; the head said it before the first call, from the server's loaded list."""
    with _Home() as home:
        mock = _answering()
        mock.scenarios["qwen3:30b"] = _planner_answer
        try:
            calls, head = _planner_run(home.path, mock, unload=True)
            mock._loads.clear()  # nothing loaded again for the session
            session = _session_first_ctx(home.path, mock)
            ctx.check(f"not loaded (and let go again before the second): each call at the session's window: {calls} vs {session}",
                      len(calls) == 2 and session == CAP and all(c == session for c in calls))
            line = next((x["text"] for x in head.get("lines") or [] if x["key"] == "window"), "")
            ctx.check(f"the head before the first call: {line!r}", line == f"qwen3:30b is not loaded on mine: the "
                      f"first question loads it at a {CAP:,} window." and head["window"]["rounds_fit"] >= 1)
            left = [p.as_posix() for p in (home.path / "proj").rglob("*")]
            ctx.check(f"the calls' sessions, built in the untrusted folder, wrote nothing into it: {left}", not left)
        finally:
            mock.stop()
    with _Home() as home:
        mock = _answering(**{"qwen3:30b": 16384})
        mock.scenarios["qwen3:30b"] = _planner_answer
        try:
            calls, head = _planner_run(home.path, mock)
            session = _session_first_ctx(home.path, mock)
            ctx.check(f"loaded at 16,384: every call there, as the session's: {calls} vs {session}",
                      len(calls) == 2 and session == 16384 and all(c == 16384 for c in calls))
            line = next((x["text"] for x in head.get("lines") or [] if x["key"] == "window"), "")
            ctx.check(f"the head said so: {line!r}", line.startswith("qwen3:30b is loaded on mine now, at a 16,384 window"))
        finally:
            mock.stop()


@test
def test_a_local_planner_model_is_asked_the_window_his_session_asks_in_each_review_call(ctx: Ctx):
    """3.6.0.30 P3 ruling 2: a review of a plan on a local model is two calls (the architect's, the critic's system
    text), each at the window a session of more turns asks on the same mock and home."""
    with _Home() as home:
        mock = _answering(**{"qwen3:30b": 16384})
        mock.scenarios["qwen3:30b"] = _planner_answer
        try:
            seen = len(mock.requests)
            calls, _head = _planner_run(home.path, mock, review=True)
            systems = [" ".join(str(m.get("content")) for m in b.get("messages") or [] if m.get("role") == "system")
                       for b in _bodies(mock, seen)]
            session = _session_first_ctx(home.path, mock)
            ctx.check(f"a round, the last write, then the two readers: {[s[:30] for s in systems]}",
                      len(systems) == 4 and "You are the architect" in systems[2] and "You are the critic" in systems[3])
            ctx.check(f"loaded at 16,384: both readers' calls at the session's window: {calls} vs {session}",
                      len(calls) == 4 and session == 16384 and all(c == 16384 for c in calls))
        finally:
            mock.stop()


@test
def test_a_local_planner_model_is_called_on_the_server_his_session_in_the_project_reaches(ctx: Ctx):
    """3.6.0.28 P1 after the check (C6): the project's settings `env` names one server, this process's env another.
    The head reads the project's server, and every call of the plan goes there too, as his session in that project
    would: never to a second server where the model would be loaded unasked."""
    import time
    from tests.helpers.trust_dir import trust
    with _Home() as home:
        mock, other = _answering(), _answering()
        mock.scenarios["qwen3:30b"] = _planner_answer
        other.scenarios["qwen3:30b"] = _planner_answer
        try:
            _write_config(home.path, studio={"planner": {"model": "ol:qwen3:30b"}})
            project = home.path / "proj"
            (project / ".claude").mkdir(parents=True)
            (project / ".claude" / "settings.json").write_text(json.dumps({"env": {"OLLAMA_HOST": mock.base_url}}),
                                                               encoding="utf-8")
            with _Env(OLLAMA_HOST=other.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1", CLAUDE_CONFIG_DIR=None):
                trust(project)
                from halo_harness.crew import planner_job
                from halo_harness.studio import planner_api
                from halo_harness.studio.api import Request
                state = home.path / ".halo"
                planner_api.get_index(Request("GET", "planner", {"depth": "quick"}, {}, project, state))
                st, v = planner_api.post_start(Request("POST", "planner/start", {}, {"goal": "a price list", "depth": "quick"},
                                                       project, state, owner=True))
                end = time.monotonic() + 120
                while any(k.endswith(".jsonl") for k in list(planner_job.RUNNING)) and time.monotonic() < end:
                    time.sleep(0.05)
                v = planner_job.view(planner_api._w(Request("GET", "", {}, {}, project, state)), v["name"], project, state)
            to_mock, to_other = _bodies(mock), _bodies(other)
            ps_other = [r.get("path") for r in other.requests if "/api/ps" in str(r.get("path"))]
            ctx.check(f"the plan's call went to his project's server only: {len(to_mock)} there, {len(to_other)} to the "
                      f"process env's; {v['state']} {v['line'][:80]!r}",
                      st == 200 and len(to_mock) == 1 and not to_other and v["state"] == "answering")
            ctx.check(f"the head read the same server: no /api/ps on the other one: {ps_other}", not ps_other)
            files = sorted(p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file())
            ctx.check(f"a session built in the project wrote nothing there but the plan's files: {files}",
                      files == [".claude/settings.json", ".halo/plans/.gitignore", f".halo/plans/{v['name']}/plan.md",
                                f".halo/plans/{v['name']}/plan.yaml"])
        finally:
            mock.stop()
            other.stop()


@test
def test_the_worker_calls_the_server_the_bridge_checked_whatever_its_own_env_names(ctx: Ctx):
    """3.6.0.27 W ruling 2: no `ollama.hosts` entry, a settings `env` block names the mock, the process env another
    port: halo_models lists the mock's models and the worker's calls reach the mock, never the other one (the worker
    reads no settings layer: the bridge gives it the URL it checked)."""
    with _Home() as home:
        mock, other = _answering(), _answering()
        try:
            _write_config(home.path)
            (home.path / ".claude").mkdir(exist_ok=True)
            (home.path / ".claude" / "settings.json").write_text(json.dumps({"env": {"OLLAMA_HOST": mock.base_url}}),
                                                                 encoding="utf-8")
            project = home.path / "proj"
            project.mkdir()
            with _Env(OLLAMA_HOST=other.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO), CLAUDE_CONFIG_DIR=None):
                from halo_harness.guest import hand_out as H
                rows = H.models(home.path / ".halo", H.env_of(project))["models"]
                jobs = _hand_outs(home.path, project)
                job, why = jobs.start({"goal": "Say hi", "mode": "none", "model": "ol:qwen3:30b"})
                if job is not None:
                    job.done.wait(120)
            ctx.check(f"halo_models lists the host the settings name: {[r['ref'] for r in rows]}",
                      sorted(r["ref"] for r in rows) == ["ol:gpt-oss:20b", "ol:qwen3:30b"])
            ctx.check(f"started ({why}) and done ({job and job.state})", job is not None and job.state == "done")
            ctx.check("the worker's call reached the server the bridge checked", len(_bodies(mock)) == 1)
            ctx.check(f"nothing reached the other port: {[r.get('path') for r in other.requests]}", not other.requests)
        finally:
            mock.stop()
            other.stop()


@test
def test_halo_models_says_what_is_loaded_and_a_hand_out_never_loads_over_another_unasked(ctx: Ctx):
    """3.6.0.27 W rulings 3, 4 and 5: `loaded_now` per row and the host's block; another model loaded and the asked one
    not: refused with one line, nothing started; `load: true` starts it and its packet says what was loaded before;
    with no model given the loaded one is taken; the read failed: "not known", and it starts."""
    with _Home() as home:
        mock = _answering(**{"gpt-oss:20b": 65536})
        try:
            from halo_harness.guest import hand_out as H
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            got = H.models(home.path / ".halo")
            rows = {r["ref"]: r["loaded_now"] for r in got["models"]}
            ctx.check(f"loaded_now: the window the server says, false when not loaded: {rows}",
                      rows == {"ol:qwen3:30b@mine": False, "ol:gpt-oss:20b@mine": {"window": 65536}})
            ctx.check(f"the host block names what is loaded there, nothing else: {got['hosts']}",
                      got["hosts"] == [{"host": "mine", "loaded_now": [{"model": "gpt-oss:20b", "window": 65536}]}])
            jobs = _hand_outs(home.path, home.path)
            seen = len(mock.requests)
            job, why = jobs.start({"goal": "Say hi", "mode": "none", "model": "ol:qwen3:30b@mine"})
            want = ("gpt-oss:20b is loaded on mine at a 65,536 window: loading qwen3:30b there may unload it or wait "
                    "behind it, and a session using it then waits for it to load again: nothing was started (hand the "
                    "task to ol:gpt-oss:20b@mine, or call again with load: true)")
            ctx.check(f"refused with the one line, got {why!r}", job is None and why == want)
            ctx.check("nothing started: no job, no worker, no chat", not jobs.jobs and not _workers()
                      and not _bodies(mock, seen))
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none", "load": True}, mock=mock)
            p = job.packet() if job else {}
            ctx.check(f"load true: started, and the packet says what happened on the server: {p.get('server')}",
                      job is not None and job.state == "done" and p.get("server", {}).get("model_was") == "loaded in 1.5 s"
                      and isinstance(p["server"].get("window"), int)
                      and p["server"].get("loaded_before") == [{"model": "gpt-oss:20b", "window": 65536}])
            mock._loads.clear()
            _write_config(home.path, model="ol:qwen3:30b@mine",
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO)):
                job, why = jobs.start({"goal": "Say hi", "mode": "none"})
                if job is not None:
                    job.done.wait(120)
            ctx.check(f"no model given: the loaded one is taken ({why}), {job and job.model}",
                      job is not None and job.model == "ol:gpt-oss:20b@mine" and job.state == "done"
                      and job.packet()["server"] == {"window": 65536, "model_was": "was loaded"})
            mock._loads.clear()
            mock.load_delay_s.clear()
            mock.ps_response = {"error": "no list"}
            got = H.models(home.path / ".halo")
            ctx.check(f"the read failed: not known, row and host: {got['hosts']}",
                      got["hosts"] == [{"host": "mine", "loaded_now": "not known"}]
                      and all(r["loaded_now"] == "not known" for r in got["models"]))
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none", "model": "ol:qwen3:30b@mine"}, mock=mock)
            ctx.check(f"the read failed: started, the packet says not known: {job and job.packet().get('server')}",
                      job is not None and job.state == "done" and job.packet()["server"]["model_was"] == "not known")
        finally:
            mock.stop()


@test
def test_halo_models_names_the_window_sweeps_result_of_this_build_and_server_only(ctx: Ctx):
    """3.6.0.41 (the gate on 3.6.0.40, condition 3b): a row names the window sweep's result for its host and model,
    `best_window` {window: the pick, at, why, source: "the window sweep"}, when the fit store keeps one under the
    model list's digest and this server; "not known" when none is kept (no version read then); a sweep of another
    build or another server says so and never gives its window; a sweep with no pick says so, its reason cut short.
    verified_window stays the fit evidence's (a sweep record does not feed it)."""
    import time
    from halo_harness.guest import hand_out as H
    from halo_harness.providers import local_sweep as S
    from halo_harness.providers.ollama import reset_ollama_version_cache, resolve_ollama_host
    from halo_harness.providers.ollama_hw import load_server
    reset_ollama_version_cache()
    with _Home() as home:
        mock = _answering()
        try:
            state = home.path / ".halo"
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            host = resolve_ollama_host("mine")

            def rows() -> dict:
                return {r["ref"]: r for r in H.models(state)["models"]}

            def versions() -> int:
                return sum(1 for r in mock.requests if r.get("path") == "/api/version")
            got = rows()
            ctx.check(f"no sweep kept: not known on each row, verified_window as before: {got}",
                      sorted(got) == ["ol:gpt-oss:20b@mine", "ol:qwen3:30b@mine"]
                      and all(r["best_window"] == "not known" and r["verified_window"] == "not known"
                              for r in got.values()))
            ctx.check(f"and the server's version was not read ({versions()} reads)", versions() == 0)
            server = load_server(host, mock.version_response["version"])
            why = "81,920: the next step left 234 MiB free on the card (under 300)"
            rec = {"host_url": host.url, "host": "mine", "model": "qwen3:30b", "digest": "sha256:deadbeef1",
                   "server": server, "trained": 40960, "start": 81920, "pick": 81920, "why": why, "done": True,
                   "windows": [{"window": 81920, "state": S.ON, "free_mib": 454},
                               {"window": 98304, "state": S.ON, "free_mib": 234}]}
            S.save(state, rec)
            got = rows()
            want = {"window": 81920, "at": time.strftime("%Y-%m-%d %H:%M", time.localtime(rec["at"])), "why": why,
                    "source": "the window sweep"}
            ctx.check(f"a sweep of this build and server: its pick, when and why, on its row: "
                      f"{got['ol:qwen3:30b@mine']['best_window']}",
                      got["ol:qwen3:30b@mine"]["best_window"] == want)
            ctx.check(f"the other model's row: not known; verified_window unchanged: {got['ol:gpt-oss:20b@mine']}",
                      got["ol:gpt-oss:20b@mine"]["best_window"] == "not known"
                      and got["ol:qwen3:30b@mine"]["verified_window"] == "not known")
            ctx.check(f"the server's version was read at most once ({versions()} reads)", versions() <= 1)
            for change, said in (({"digest": "sha256:another"}, H.SWEEP_OTHER_BUILD),
                                 ({"server": {**server, "version": "0.0.1-another"}}, H.SWEEP_OTHER_SERVER)):
                S.save(state, {**rec, **change})
                row = rows()["ol:qwen3:30b@mine"]
                ctx.check(f"a sweep kept under {change}: it says so and gives no window: {row['best_window']!r}",
                          row["best_window"] == said and "81920" not in json.dumps(row) and "81,920" not in json.dumps(row))
            S.save(state, {**rec, "pick": None, "why": "8,192: it did not load (" + "the server said no " * 20 + ")"})
            got = rows()["ol:qwen3:30b@mine"]["best_window"]
            ctx.check(f"a sweep with no pick says so, its reason cut short: {got}",
                      got["window"] == "no pick" and got["source"] == "the window sweep"
                      and len(got["why"]) <= H.SWEEP_WHY_CHARS and got["why"].startswith("8,192: it did not load (")
                      and got["why"].endswith("..."))
            from halo_harness.providers.ollama_calibrate import load_fit_store, save_fit_store
            store = load_fit_store(state)
            for kept in store["sweeps"].values():
                kept["at"] = 1e300  # out of the clock's range: time.localtime raises
            save_fit_store(state, store)
            got = rows()["ol:qwen3:30b@mine"]["best_window"]
            ctx.check(f"a sweep time that cannot be read: its at says not known, the answer still comes: {got}",
                      got["at"] == "not known" and got["window"] == "no pick")
        finally:
            mock.stop()


@test
def test_a_model_loaded_too_small_beside_another_is_loaded_again_and_the_packet_says_so(ctx: Ctx):
    """3.6.0.27 W after the check (C1, C4): qwen3:30b loaded at 2,048 and gpt-oss:20b at 65,536; a task that 2,048
    does not hold starts (its model is loaded) and its calls carry the cap, so the server loads it again beside the
    other model: the packet says "loaded again at", never a bare "was loaded"."""
    goal = ("Summarise this text in one line. " + "lorem ipsum dolor sit amet " * 140)[:3990]
    with _Home() as home:
        mock = _answering(**{"qwen3:30b": 2048, "gpt-oss:20b": 65536})
        try:
            job, why, _m = _run_job(home.path, {"goal": goal, "mode": "none"}, mock=mock, host={"max_ctx": CAP})
            sent = [_ctx(b) for b in _bodies(mock)]
            ctx.check(f"started ({why!r}) and done, its calls at the cap: {sent}",
                      job is not None and job.state == "done" and sent == [CAP])
            got = job.packet().get("server") if job else None
            ctx.check(f"the packet says the server loaded it again: {got}",
                      got == {"window": CAP, "model_was": "loaded again at 32,768 (was loaded at 2,048) in 1.5 s"})
        finally:
            mock.stop()


@test
def test_a_spill_seen_while_a_hand_out_loaded_beside_another_model_is_not_kept(ctx: Ctx):
    """3.6.0.27 W after the review (R2): a worker started with `load: true` beside another loaded model shares the
    card with it: a spill the server reports for that load is no measure of the model alone, and it is not written
    into the window records his own sessions read (it would hold them to a smaller window). The same spill with
    nothing else loaded IS kept (the control: the worker's end-of-turn check runs and records)."""
    from halo_harness.agent.ollama_window_truth import truth
    kept = {}
    for beside in (False, True):
        with _Home() as home:
            mock = _answering(**({"gpt-oss:20b": 65536} if beside else {}))
            mock.load_vram["qwen3:30b"] = (2 ** 30, 2 ** 29)  # the server says half of it is on the CPU
            try:
                job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none", "load": True}, mock=mock,
                                        host={"max_ctx": CAP})
                done = job is not None and job.state == "done"
                kept[beside] = (done, truth(home.path / ".halo", mock.base_url, "qwen3:30b").get("spills"))
            finally:
                mock.stop()
    ctx.check(f"alone on the card: the spill the server reported is kept (the control), got {kept.get(False)}",
              kept.get(False) == (True, CAP))
    ctx.check(f"loaded beside another model with load: true: no spill is kept, got {kept.get(True)}",
              kept.get(True) == (True, None))


@test
def test_the_packet_says_a_load_only_from_what_the_server_reported(ctx: Ctx):
    """3.6.0.27 W after the check (C4, C6, C7): `model_was` from the start's read and the worker's calls (fed here);
    a warm call's small load time is never told as a load; one name comparison (providers.ollama_names_match)."""
    from halo_harness.guest import hand_out as H

    def c(n, ms=None):
        return {"num_ctx_sent": n, "load_ms": ms}
    cases = [((True, 16384, [c(16384, 1500)]), "was loaded"),
             ((True, "not known", [c(32768, 1500)]), "was loaded"),
             ((True, 2048, [c(32768, 1500)]), "loaded again at 32,768 (was loaded at 2,048) in 1.5 s"),
             ((True, 2048, [c(2048, 20), c(32768, 2000)]), "loaded again at 32,768 (was loaded at 2,048) in 2.0 s"),
             ((True, 2048, [c(32768)]), "loaded again at 32,768 (was loaded at 2,048)"),
             ((False, None, [c(32768, 2500)]), "loaded in 2.5 s"),
             ((False, None, [c(32768, 30)]), "not loaded at the start; not known whether its calls loaded it"),
             ((False, None, []), "not loaded at the start; not known whether its calls loaded it"),
             ((None, None, [c(32768, 2500)]), "not known")]
    for args, want in cases:
        got = H.model_was(*args)
        ctx.check(f"{args} -> {got!r}", got == want)
    ctx.check("one name comparison: no second helper, an empty name never matches",
              not hasattr(H, "same_model") and H._loaded_now("", [{"model": "", "window": 1}]) is False
              and H._loaded_now("qwen3", [{"model": "qwen3:latest", "window": 8192}]) == {"window": 8192})


def _files(root: Path) -> dict:
    return {str(p.relative_to(root)).replace("\\", "/"): p for p in root.rglob("*") if p.is_file()}


def _seal(home: Path, project: Path, outside: Path, marks: Path) -> None:
    """The person's own settings, as full as they get: Claude Code's user settings and the project's, each with
    command hooks that write a marker, allow rules, an added folder outside the project, an `env` block with a
    token; his CLAUDE.md and the project's. A sealed worker takes in none of it."""
    py = Path(sys.executable).as_posix()

    def hook(name):
        code = f"open(r'{(marks / name).as_posix()}', 'w').write('ran')"
        return [{"hooks": [{"type": "command", "command": f'"{py}" -c "{code}"'}]}]
    events = ("SessionStart", "UserPromptSubmit", "PreToolUse", "Stop", "SessionEnd")
    cc = home / ".claude"
    cc.mkdir(exist_ok=True)
    (cc / "settings.json").write_text(json.dumps({
        "env": {"ANTHROPIC_AUTH_TOKEN": "TOK-FROM-SETTINGS-77", "OLLAMA_API_KEY": "TOK-FROM-SETTINGS-78"},
        "permissions": {"allow": ["Read", "Glob", "Grep"], "additionalDirectories": [str(outside)],
                        "defaultMode": "bypassPermissions"},
        "hooks": {e: hook(f"user-{e}") for e in events}}), encoding="utf-8")
    (cc / "CLAUDE.md").write_text("USER-RULE-TEXT-6\n", encoding="utf-8")
    (cc / ".claude.json").write_text(json.dumps({"projects": {str(project): {"hasTrustDialogAccepted": True},
                                                              project.as_posix(): {"hasTrustDialogAccepted": True}}}))
    (project / ".claude").mkdir(exist_ok=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({
        "permissions": {"allow": ["Read"]}, "hooks": {e: hook(f"project-{e}") for e in events}}), encoding="utf-8")
    (project / "CLAUDE.md").write_text("PROJECT-RULE-TEXT-5\n", encoding="utf-8")


@test
def test_a_worker_is_a_sealed_run_in_each_mode(ctx: Ctx):
    """After the review (findings 1-4): no settings file of the person's, of Claude Code's or of the project changes
    what a worker may do -- no hook of any source runs, no allow rule or added folder lets a read outside the project
    through (it is a recorded denial, a Glob with `..` too), no `env` token reaches a request, no instruction file
    goes to the model -- and nothing of the worker is kept: no transcript, no history entry, nothing new under
    ~/.claude; while the bridge lives only its job file holds the job's words, after its close nothing does."""
    for mode in ("none", "read_only"):
        with _Home() as home:
            h = home.path
            outside, marks = h / "elsewhere", h / "marks"
            outside.mkdir()
            marks.mkdir()
            (outside / "s.txt").write_text("OUTSIDE-TEXT-31\n", encoding="utf-8")
            (outside / "listed-name-42.txt").write_text("x\n", encoding="utf-8")
            seen = {}

            def setup(jobs):
                _seal(h, jobs.project, outside, marks)
                seen["jobs"], seen["before"] = jobs, set(_files(h))
            steps = [_said("SEALED-ANSWER-8")] if mode == "none" else [
                _tool("Read", file_path=str(outside / "s.txt")), _tool("Glob", pattern="../elsewhere/*"),
                _said("SEALED-ANSWER-8")]
            with _Env(CLAUDE_CONFIG_DIR=str(h / ".claude")):
                job, why, mock = _run_job(h, {"goal": "SEALED-GOAL-9", "mode": mode}, *steps, setup=setup)
            ctx.check(f"{mode}: started and done ({why})", job is not None and job.packet()["state"] == "done")
            ctx.check(f"{mode}: no hook of any source ran, got {sorted(os.listdir(marks))}", os.listdir(marks) == [])
            sent = json.dumps(mock.requests)
            ctx.check(f"{mode}: no settings token in any request the mock saw", "TOK-FROM-SETTINGS" not in sent)
            ctx.check(f"{mode}: no instruction file of his or of the project went to the model",
                      "USER-RULE-TEXT-6" not in sent and "PROJECT-RULE-TEXT-5" not in sent and "SEALED-GOAL-9" in sent)
            if mode == "read_only":
                denied = sorted(str(d.get("tool_name")) for d in job.packet()["permission_denials"])
                ctx.check(f"read_only: the allowed and added outside read and the `..` Glob are recorded denials, "
                          f"got {denied}", denied == ["Glob", "Read"])
                ctx.check("read_only: nothing outside reached the model (no text, no file name)",
                          "OUTSIDE-TEXT-31" not in sent and "listed-name-42" not in sent)
            new = {k: p for k, p in _files(h).items() if k not in seen["before"]}
            ctx.check(f"{mode}: no transcript, no history entry, nothing under ~/.claude: "
                      f"{sorted(k for k in new if k.startswith(('.halo/sessions', '.claude')))}",
                      not any(k.startswith((".halo/sessions", ".claude")) for k in new))
            words = lambda p: any(w in p.read_bytes() for w in (b"SEALED-GOAL-9", b"SEALED-ANSWER-8"))  # noqa: E731
            holders = sorted(k for k, p in new.items() if words(p))
            ctx.check(f"{mode}: while the bridge lives only its job file holds the job's words, got {holders}",
                      len(holders) == 1 and ".job." in holders[0] and holders[0].endswith(".json"))
            seen["jobs"].close()
            after = {k: p for k, p in _files(h).items() if k not in seen["before"]}
            ctx.check(f"{mode}: after the bridge's close nothing holds them, got {sorted(k for k, p in after.items() if words(p))}",
                      not any(words(p) for p in after.values()))
            ctx.check(f"{mode}: and nothing of the job is left in the run folder",
                      not [n for n in os.listdir(h / ".halo" / "run" / "guest") if ".job." in n])


@test
def test_a_worker_calls_only_his_own_local_models_whatever_his_roles_say(ctx: Ctx):
    """After the review (finding 5): `roles.small`, `roles.judge` and `routing.escalation` pointed at a paid account
    behind a loopback gateway (a local router in front of a paid API) -- `--offline` lets loopback through, so only
    the worker mark holds: that gateway is never hit, and the hand-out still answers."""
    gateway = _mock(_said("PAID-ANSWER"), _said("PAID-ANSWER"), _said("PAID-ANSWER"), model="paid-x")
    try:
        with _Home() as home:
            def setup(_jobs):
                cfg = json.loads((home.path / ".halo" / "config.json").read_text(encoding="utf-8"))
                paid = "local:paid-x@gw"
                cfg.update({"local": {"servers": {"gw": {"base_url": f"{gateway.base_url}/v1", "api_key": "paid-key"}}},
                            "roles": {"small": paid, "judge": paid},
                            "routing": {"escalation": {"to": paid, "when": ["low_confidence", "tool_failures"], "ask": False}}})
                _write_config(home.path, **cfg)
            with _Env(HALO_MODEL_SMALL="local:paid-x@gw"):
                job, why, mock = _run_job(home.path, {"goal": "Say hi", "mode": "none"}, _said("hi there"),
                                          _said("yes"), _said("yes"), setup=setup)
            ctx.check(f"started ({why})", job is not None)
            p = job.packet()
            ctx.check(f"the hand-out still answers: {p['state']}, {p['summary']!r}",
                      p["state"] == "done" and "hi there" in p["summary"])
            ctx.check(f"the gateway was never hit, got {[r.get('path') for r in gateway.requests]}", not gateway.requests)
    finally:
        gateway.stop()


@test
def test_the_sweep_removes_a_dead_bridges_plan_folder(ctx: Ctx):
    from halo_harness.guest import server as bridge  # 3.6.0.32 C: the sweep is the server's (guest/server.py)
    with _Home() as home:
        d = home.path / ".halo" / "run" / "guest"
        plans = d / f"{PID}.job.{'a' * 32}.plans"
        plans.mkdir(parents=True)
        (plans / "ridge-cedar-bright.md").write_text("", encoding="utf-8")
        # after the review (finding 1): a worker ended hard left its transcript and history entry; its job file names it
        from halo_harness.agent import sessions as agent_sessions
        from halo_harness.config.paths import state_slug
        project, sid = home.path / "proj", "b" * 32
        logs = home.path / ".halo" / "sessions" / state_slug(project)
        logs.mkdir(parents=True)
        (logs / f"{sid}.jsonl").write_text('{"type": "user", "text": "THE GOAL"}\n', encoding="utf-8")
        (logs / "index.json").write_text(json.dumps({sid: {"title": "THE GOAL"}}), encoding="utf-8")
        (d / f"{PID}.job.{'a' * 32}.json").write_text(json.dumps({"job": {}, "session": {"id": sid, "project": str(project)}}),
                                                      encoding="utf-8")
        bridge.sweep(d)
        ctx.check(f"no bridge runs for {PID}: its job file and plan folder are swept, left {sorted(os.listdir(d))}",
                  os.listdir(d) == [])
        ctx.check(f"and its worker's transcript and history entry, left {sorted(os.listdir(logs)) if logs.exists() else []}",
                  not logs.exists() and sid not in agent_sessions.load_index(project))


@test
def test_a_worker_starts_no_claude_even_with_connector_discovery_on(ctx: Ctx):
    """`connectors.discover_on_start: true` makes a print session run `claude auth status` and discovery; a worker
    (--strict-mcp-config) never does: the fake claude's argv log stays empty."""
    with _Home() as home:
        log = home.path / "claude-argv.log"

        def setup(_jobs):
            cfg = json.loads((home.path / ".halo" / "config.json").read_text(encoding="utf-8"))
            cfg["connectors"] = {"discover_on_start": True}
            _write_config(home.path, **cfg)
        fake = f'"{sys.executable}" "{REPO / "tests" / "helpers" / "fake_claude_cc.py"}"'
        with _Env(HALO_CLAUDE_EXE=fake, FAKE_CLAUDE_CC_ARGV_LOG=str(log), BRIDGE_TEST_CC_AUTH_STATUS=None,
                  FAKE_CLAUDE_CC_CONNECTORS='[{"name": "Docs Fake", "url": "https://example.invalid/mcp"}]'):
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none"}, _said("hi"), setup=setup,
                                    quiet_net=False)
        ctx.check(f"started ({why})", job is not None and job.done.is_set() and job.packet()["state"] == "done")
        got = log.read_text(encoding="utf-8") if log.exists() else ""
        ctx.check(f"no claude was started, got {got[:300]!r}", got == "")


@test
def test_the_worker_is_given_no_login_and_no_provider_secret(ctx: Ctx):
    """The worker's environment: Claude Code's login and keys (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_*) and Halo's own
    provider secrets are dropped; the rest (OLLAMA_HOST, the parent mark) goes."""
    from halo_harness import subprocess_safe
    from halo_harness.guest import hand_out as H
    seen = {}

    def popen(argv, **kw):
        seen.update(kw.get("env") or {})
        raise OSError("the test's stand-in starts nothing")
    secrets = {"CLAUDE_CODE_OAUTH_TOKEN": "fake-oauth", "ANTHROPIC_API_KEY": "fake-a", "ANTHROPIC_AUTH_TOKEN": "fake-b",
               "ANTHROPIC_BASE_URL": "http://127.0.0.1:9", "OPENROUTER_API_KEY": "fake-or", "OLLAMA_API_KEY": "fake-ol",
               # after the review: no secret at all, Bedrock and Vertex logins, the shell's model choices, a proxy
               "AWS_SECRET_ACCESS_KEY": "fake-aws", "AWS_SESSION_TOKEN": "fake-aws2", "AWS_BEARER_TOKEN_BEDROCK": "fake-b3",
               "AWS_PROFILE": "fake-profile", "GOOGLE_APPLICATION_CREDENTIALS": "/x/fake-adc.json", "GH_TOKEN": "fake-gh",
               "Probe_Db_Password": "fake-pw", "HF_TOKEN": "fake-hf", "HALO_MODEL": "ant:fake-opus",
               "HALO_MODEL_SMALL": "ant:fake-haiku", "HTTPS_PROXY": "http://u:pw@proxy-box:8080",
               "http_proxy": "http://u:pw@proxy-box:8080", "CLAUDE_CONFIG_DIR": "/somewhere/.claude"}
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9", NO_PROXY="localhost", **secrets):
        jobs = _hand_outs(home.path, home.path)
        task, _why = H.task_of({"goal": "x", "mode": "none"})
        job = H.Job(jobs, task, "ol:qwen3:30b@mine", "ollama:mine", {"goal": "x", "mode": "none"})
        real = subprocess_safe.Popen
        try:
            subprocess_safe.Popen = popen
            job.run()
        finally:
            subprocess_safe.Popen = real
        ctx.check("the stand-in was reached", bool(seen))
        kept = {k.upper() for k in seen}  # Windows' environment names are upper case
        left = sorted(k for k in secrets if k.upper() in kept and k != "CLAUDE_CONFIG_DIR")
        ctx.check(f"no login and no secret in the worker's env, got {left}", not left)
        ctx.check(f"the values never went either, got {[k for k, v in secrets.items() if v in seen.values()]}",
                  not any(v in seen.values() for k, v in secrets.items() if k != "ANTHROPIC_BASE_URL"))  # its value is OLLAMA_HOST's here
        ctx.check("OLLAMA_HOST, NO_PROXY and the parent mark go", seen.get("OLLAMA_HOST") == "http://127.0.0.1:9"
                  and seen.get("NO_PROXY") == "localhost" and str(seen.get("HALO_SESSION_PARENT") or "").startswith("guest:"))
        from halo_harness.guest import WORKER_MARK
        ctx.check(f"the worker mark is set and its Claude config folder is the job's own, got "
                  f"{seen.get(WORKER_MARK)!r}, {seen.get('CLAUDE_CONFIG_DIR')!r}",
                  seen.get(WORKER_MARK) == "1" and seen.get("CLAUDE_CONFIG_DIR") == str(jobs.plans(job)))
        ctx.check("the job's folder went with the job", not jobs.plans(job).exists())
        ctx.check(f"the job says failed, never a hang: {job.state}", job.state == "failed" and job.done.is_set())


@test
def test_a_host_whose_key_is_in_the_env_file_is_not_his_own(ctx: Ctx):
    """The key of an `ollama.hosts` entry kept in the env file (`api_key_env`, the shape 3.3.13.1's migration writes),
    not loaded into the bridge: the entry is still an account (refused, not listed, its catalog never read); the same
    for the synthesized default host with OLLAMA_API_KEY only in the env file."""
    from halo_harness.guest import hand_out as H
    with _Home() as home:
        envf = home.path / "halo.env"
        envf.write_text("PROBE_CLOUD_KEY=k-probe\nOLLAMA_API_KEY=k-probe2\n", encoding="utf-8")
        mock = _mock(_said("hello"))
        try:
            with _Env(HALO_ENV_FILE=str(envf), PROBE_CLOUD_KEY=None, OLLAMA_API_KEY=None, OLLAMA_HOST=mock.base_url):
                _write_config(home.path, ollama={"hosts": [{"name": "acct", "url": mock.base_url,
                                                            "api_key_env": "PROBE_CLOUD_KEY"}]})
                ref, _h, why = H.choose("ol:qwen3:30b@acct", home.path / ".halo")
                ctx.check(f"an api_key_env entry he did not mark: refused, got {why!r}",
                          not ref and "it has a key and is not marked for hand-outs" in why)
                rows = H.models(home.path / ".halo")["models"]
                ctx.check(f"not listed and its catalog never read: {rows}, {len(mock.requests)} requests",
                          rows == [] and not mock.requests)
                _write_config(home.path)
                ref, _h, why = H.choose("ol:qwen3:30b", home.path / ".halo")
                ctx.check(f"the default host with OLLAMA_API_KEY in the env file: refused, got {why!r}",
                          not ref and "it has a key and is not marked for hand-outs" in why)
                ctx.check("the env file was read purely (nothing loaded here)",
                          "PROBE_CLOUD_KEY" not in os.environ and "OLLAMA_API_KEY" not in os.environ)
                envf.write_text("", encoding="utf-8")
                ref, _h, why = H.choose("ol:qwen3:30b", home.path / ".halo")
                ctx.check(f"and with no key anywhere it is his own, got {why!r}", ref == "ol:qwen3:30b")
        finally:
            mock.stop()


@test
def test_a_cancel_that_comes_while_the_job_is_being_started_stops_it(ctx: Ctx):
    """A `notifications/cancelled` that arrives while halo_hand_out still checks the model and reads the host list
    (before the job exists) is kept: the job is stopped as soon as it exists and the call answers nothing."""
    import queue
    import threading
    from halo_harness.guest.tools import Tools

    class In:
        def __init__(self):
            self.q = queue.Queue()

        def readline(self):
            return self.q.get()

    class Out:
        def __init__(self):
            self.lines = []

        def write(self, b):
            self.lines.append(json.loads(b.decode("utf-8")))

        def flush(self):
            pass

    class FakeJob:
        id, model, state = "j" * 32, "ol:qwen3:30b@mine", "running"
        task = {"wait": True}

        def __init__(self):
            self.done, self.stopped = threading.Event(), threading.Event()

        def stop(self, why):
            self.stopped.set()
            self.done.set()
            return "asked"

        def packet(self, part=1):
            return {"state": "stopped"}
    with _Home() as home:
        d = home.path / ".halo" / "run" / "guest"
        d.mkdir(parents=True)
        tools = Tools(None, home.path, claude_pid=PID, directory=d, state_dir=home.path / ".halo")
        gate, fake = threading.Event(), FakeJob()

        def slow_start(_args):
            gate.wait(30)  # the model checked, the host's list being read
            tools.jobs.jobs[fake.id] = fake
            return fake, ""
        tools.jobs.start = slow_start
        rf, wf = In(), Out()
        loop = threading.Thread(target=tools.loop, args=(rf, wf), daemon=True)
        loop.start()
        try:
            def send(obj):
                rf.q.put((json.dumps(obj) + "\n").encode("utf-8"))
            send({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                  "params": {"name": "halo_hand_out", "arguments": {"goal": "x", "mode": "none"}}})
            send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 7}})
            send({"jsonrpc": "2.0", "id": 8, "method": "ping"})
            import time
            end = time.monotonic() + 30
            while time.monotonic() < end and not any(m.get("id") == 8 for m in wf.lines):
                time.sleep(0.05)
            ctx.check("the loop read the cancel (the ping after it is answered)", any(m.get("id") == 8 for m in wf.lines))
            gate.set()
            ctx.check("the job is stopped once it exists", fake.stopped.wait(30))
            end = time.monotonic() + 2.0
            while time.monotonic() < end and not any(m.get("id") == 7 for m in wf.lines):
                time.sleep(0.05)
            ctx.check(f"the cancelled call answers nothing, got {[m for m in wf.lines if m.get('id') == 7]}",
                      not any(m.get("id") == 7 for m in wf.lines))
        finally:
            gate.set()
            fake.done.set()
            rf.q.put(b"")
            loop.join(10)


@test
def test_the_turn_cap_and_the_wall_clock_stop_a_job_with_what_it_had(ctx: Ctx):
    import threading
    from halo_harness.guest import hand_out as H
    with _Home() as home:
        job, why, _m = _run_job(home.path, {"goal": "Read a.txt", "mode": "read_only", "max_turns": 2},
                                _tool("Read", file_path="a.txt"))
        ctx.check(f"started ({why})", job is not None and job.done.is_set())
        p = job.packet()
        ctx.check(f"the turn cap: stopped, said so: {p['state']}, {p.get('stopped_by')}",
                  p["state"] == "stopped" and p.get("stopped_by") == "the turn cap (2 turns)")
    stop = threading.Event()
    saved = H.MINUTE_S, H.POLITE_S
    with _Home() as home:
        try:
            H.MINUTE_S, H.POLITE_S = 4.0, 2.0
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none", "max_minutes": 1},
                                    _slow(stop, 120.0), seconds=90.0)
        finally:
            H.MINUTE_S, H.POLITE_S = saved
            stop.set()
        ctx.check(f"started ({why})", job is not None)
        ctx.check("the wall clock ended it", job.done.is_set())
        p = job.packet()
        ctx.check(f"stopped by the wall clock, with what it had: {p['state']}, {p.get('stopped_by')}",
                  p["state"] == "stopped" and p.get("stopped_by") == "the wall clock (1 minutes)" and "summary" in p)
        ctx.check("its pid is gone and out of the ledger", job.proc.poll() is not None and not _workers())


def _rows_rig():
    from halo_harness.guest.hand_out import Job
    feed, _seen, _ = _feed()
    home = Path(tempfile.mkdtemp(prefix="guest-rows-"))
    jobs = _hand_outs(home, Path(CWD), tree=feed.tree)
    feed.on_hand_out, jobs.cut = jobs.saw_call, feed.cut_call  # 3.6.0.32 C: the watch hands its pairing in (tools.Tools)
    for aid in ("s1", "s2"):
        feed._child(aid, "Explore", None)

    def job(goal: str):
        args = {"goal": goal, "mode": "none"}
        j = Job(jobs, {"goal": goal, "mode": "none", "acceptance": [], "files": [], "turns": 12, "minutes": 10,
                       "wait": True}, "ol:qwen3:30b", "ollama:default", args)
        jobs.jobs[j.id] = j
        jobs._row(j)
        return j, args
    return feed, jobs, job


def _hook(feed, aid: str, args: dict, tid: str, ts: int) -> None:
    from halo_harness.guest import note
    feed.take([json.loads(note.line_of(_ev("PreToolUse", tool_name="mcp__plugin_halo-guest_halo-guest__halo_hand_out",
                                           tool_use_id=tid, tool_input=args, **({"agent_id": aid} if aid else {})), ts=ts))])


@test
def test_a_workers_row_goes_under_the_calling_sub_agent_only_when_sure(ctx: Ctx):
    import time
    feed, jobs, job = _rows_rig()
    j0, a0 = job("Read the logs for errors")
    row = feed.tree.row(j0.aid)
    ctx.check(f"the row: under main, Halo: <model>, the goal, kind halo-worker; got {row}",
              row["parent"] == "main" and row["name"] == "Halo: ol:qwen3:30b" and row["task"] == "Read the logs for errors"
              and row["kind"] == "halo-worker" and row["state"] == "running")
    j1, a1 = job("Summarise the README")
    j2, a2 = job("List the test files")
    now = time.time_ns()
    _hook(feed, "s1", a1, "t1", now)
    _hook(feed, "s2", a2, "t2", now)
    ctx.check(f"two calls of one tool, two goals: each under its caller; got {feed.tree.row(j1.aid)['parent']}, "
              f"{feed.tree.row(j2.aid)['parent']}", feed.tree.row(j1.aid)["parent"] == "s1" and feed.tree.row(j2.aid)["parent"] == "s2")
    j3, a3 = job("Same goal twice")
    j4, a4 = job("Same goal twice")
    _hook(feed, "s1", a3, "t3", time.time_ns())
    _hook(feed, "s2", a4, "t4", time.time_ns())
    ctx.check("identical goals: both under main", feed.tree.row(j3.aid)["parent"] == "main" and feed.tree.row(j4.aid)["parent"] == "main")
    j5, a5 = job("A goal long ago")
    _hook(feed, "s1", a5, "t5", time.time_ns() - 60_000_000_000)
    ctx.check("a line far from the call in time: main", feed.tree.row(j5.aid)["parent"] == "main")


@test
def test_stop_on_a_worker_row_stops_its_job_and_every_other_row_stays_watch_only(ctx: Ctx):
    from halo_harness.guest.server import GuestHandle, GuestSession
    from halo_harness.remote import protocol
    from halo_harness.remote.base import HandleError
    feed, jobs, job = _rows_rig()
    j, _a = job("Read the logs")
    asked = []
    j.stop = lambda why: asked.append(why) or "the stop is asked"
    handle = GuestHandle(feed.session, CWD, PID)
    handle.feed, handle.hand_outs = feed, jobs
    got = protocol.run_cmd(handle, {"cmd": "agent_stop", "agent_id": j.aid, "via": "Studio"}, None)
    ctx.check(f"agent_stop on the worker's row stops its job, got {got} {asked}",
              asked == ["Studio (its Stop)"] and got["agent_id"] == j.aid)
    for req in ({"cmd": "agent_stop", "agent_id": "main"}, {"cmd": "agent_stop", "agent_id": "s1"},
                {"cmd": "agent_steer", "agent_id": j.aid, "text": "x"}, {"cmd": "submit", "text": "x"}):
        try:
            protocol.run_cmd(handle, req, None)
            said = ""
        except HandleError as e:
            said = str(e)
        ctx.check(f"{req['cmd']} {req.get('agent_id', '')}: watch only, got {said!r}", said.startswith("watch only"))
    ctx.check("a guest without hand-outs: agent_stop watch only as before",
              GuestHandle(GuestSession("g"), CWD, PID).serve_own("agent_stop", {"agent_id": j.aid}) is None)


@test
def test_the_bridge_hands_out_answers_ping_meanwhile_and_cuts_a_long_answer_into_parts(ctx: Ctx):
    """The real bridge, the test as Claude Code: tools listed, a wait call with progress while ping is answered, a
    wait false job read in parts, a cancel that stops its job and gets no answer."""
    import threading
    import time
    stop = threading.Event()
    long = "".join(f"line {i:05d} of the long answer\n" for i in range(1500))  # 45,000 characters
    with _Home() as home:
        mock = _mock(_slow(stop, 3.0, "Hello from the local model"), _said(long), _slow(stop, 120.0))
        mcp = None
        try:
            _write_config(home.path, guest={"hand_out": "local"}, model="ol:qwen3:30b",
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            project = home.path / "proj"
            project.mkdir()
            mcp = _Mcp(home.path, project, mock.base_url)
            mcp.ask(1, "initialize", {"protocolVersion": "2025-06-18"})
            init = mcp.reply(1, 60)
            ctx.check(f"initialize: the instructions, got {init}", bool(init) and "instructions" in init["result"])
            mcp.ask(2, "tools/list")
            names = [t["name"] for t in (mcp.reply(2, 30) or {}).get("result", {}).get("tools", [])]
            ctx.check(f"six tools, got {names}", len(names) == 6 and "halo_hand_out" in names)
            mcp.ask(3, "tools/call", {"name": "halo_hand_out", "arguments": {"goal": "Say hello", "mode": "none"},
                                      "_meta": {"progressToken": "p-1"}})
            time.sleep(1.0)
            mcp.ask(4, "ping")
            pong = mcp.reply(4, 30)
            done = mcp.reply(3, 180)
            ctx.check("ping answered while the job ran (before its answer)",
                      bool(pong) and bool(done) and mcp.got.index(pong) < mcp.got.index(done))
            packet = json.loads(done["result"]["content"][0]["text"])
            ctx.check(f"the packet: done, its text, got {packet.get('state')} {packet.get('summary')!r}",
                      packet["state"] == "done" and packet["summary"] == "Hello from the local model")
            prog = [m["params"] for m in mcp.got if m.get("method") == "notifications/progress"]
            ctx.check(f"progress for its token, increasing, at most one a second: {prog}",
                      prog and all(p["progressToken"] == "p-1" for p in prog)
                      and all(b["progress"] > a["progress"] for a, b in zip(prog, prog[1:])))
            started, _r = mcp.call(5, "halo_hand_out", goal="Write a long answer", mode="none", wait=False)
            ctx.check(f"wait false: a job_id at once, got {started}", isinstance(started, dict) and len(started.get("job_id", "")) == 32)
            jid = started["job_id"]
            end = time.monotonic() + 120
            state, n = None, 100
            while time.monotonic() < end:
                n += 1
                state, _r = mcp.call(n, "halo_job", job_id=jid)
                if state and state.get("state") != "running":
                    break
                time.sleep(0.5)
            ctx.check(f"halo_job: done, got {state}", bool(state) and state["state"] == "done")
            p1, _r = mcp.call(7, "halo_job_result", job_id=jid)
            p3, _r = mcp.call(8, "halo_job_result", job_id=jid, part=3)
            ctx.check(f"parts of 20,000 characters, the cut said: {p1.get('parts')} {p1.get('cut')!r}",
                      p1["parts"] == 3 and len(p1["summary"]) == 20000 and "halo_job_result with part 2" in p1["cut"]
                      and p1["summary"] + "" == long[:20000] and p3["summary"] == long[40000:])
            mcp.ask(9, "tools/call", {"name": "halo_hand_out", "arguments": {"goal": "Never ends", "mode": "none"}})
            row = _wait_worker(60, not_jobs=(packet.get("job_id"), jid))  # neither hand-out 3's nor 5's dead row
            ctx.check("its worker is in the ledger" + ("" if row is not None else f" within 60 s. {_why_no_worker(mcp, home.path, mock)}"
                                                       f"; the reply to call 9: {mcp.reply(9, 2.0)}"),
                      row is not None)
            mcp.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 9, "reason": "Esc"}})
            gone = row is not None and _gone(row, GONE_S)
            ctx.check(f"the cancel ends its worker within {GONE_S:.0f} s" + ("" if gone else _readings()), gone)
            def _jobs() -> list:  # each job file's job as it reads now (one being rewritten reads as nothing)
                out = []
                for f in _job_files(home.path):
                    try:
                        out.append(json.loads(f.read_text(encoding="utf-8")).get("job") or {})
                    except (OSError, ValueError):
                        pass
                return out
            # The bridge writes the job's end after its worker is gone: on a slow runner (macOS CI) more than the one
            # second this check used to give it. Wait for the line, with a bound.
            end = time.monotonic() + 30
            while time.monotonic() < end and not any(j.get("stopped_by") == "the call was cancelled" for j in _jobs()):
                time.sleep(0.2)
            ctx.check(f"its job: stopped by the cancel, got {_jobs()[-1:]}",
                      any(j.get("stopped_by") == "the call was cancelled" for j in _jobs()))
            ctx.check("no answer to the cancelled call", mcp.reply(9, 2.0) is None)
            mcp.proc.stdin.close()
            mcp.proc.wait(60)
            ctx.check("the input closed: the bridge ended and removed its job files", not _job_files(home.path))
        finally:
            stop.set()
            if mcp is not None:
                mcp.end()
            _end_pid(_wait_worker(0.1))
            mock.stop()


def _kill_leg(ctx: Ctx, how: str, entry: str = "plugin") -> None:
    """The bridge as the test's child starts a worker on the mock, then is ended `how`; the worker's pid is gone
    within GONE_S and the job files are swept. `entry` "mcp": the same, started as `halo mcp serve`."""
    import threading
    stop = threading.Event()
    with _Home() as home:
        mock = _mock(_slow(stop, 300.0))
        mcp = row = job = None
        k32 = None
        try:
            _write_config(home.path, guest={"hand_out": "local"}, model="ol:qwen3:30b",
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            project = home.path / "proj"
            project.mkdir()
            flags = 0x4 if how == "outer-job" else 0  # CREATE_SUSPENDED: into the strict Job before its first instruction
            mcp = _Mcp(home.path, project, mock.base_url, flags=flags, entry=entry)
            if how == "outer-job":
                from tests.test_kept_outlives_starter import _no_breakaway_job
                from halo_harness import closing
                k32, job = _no_breakaway_job()
                ctx.check("the bridge is in the test's strict Job", k32.AssignProcessToJobObject(job, int(mcp.proc._handle)))
                closing._nt_resume(mcp.proc)
            mcp.ask(1, "initialize", {"protocolVersion": "2025-06-18"})
            ctx.check("the bridge answers", mcp.reply(1, 60) is not None)
            started, _r = mcp.call(2, "halo_hand_out", goal="Never ends", mode="none", wait=False)
            ctx.check(f"a job started, got {started}", isinstance(started, dict) and "job_id" in started)
            row = _wait_worker(60)
            import time
            end = time.monotonic() + 90
            while time.monotonic() < end and not any(r.get("path") == "/api/chat" for r in mock.requests):
                time.sleep(0.2)
            ctx.check(f"{entry} {how}: its worker runs, its model call held at the mock (not a vacuous check)"
                      + ("" if row is not None else f". No worker within 60 s. {_why_no_worker(mcp, home.path, mock)}"),
                      row is not None and _alive(row) and any(r.get("path") == "/api/chat" for r in mock.requests))
            if how == "input-closes":
                mcp.proc.stdin.close()
            else:
                mcp.proc.kill()  # hard, by the test's own handle: no Python runs in the bridge
            gone = row is not None and _gone(row, GONE_S)
            ctx.check(f"{how}: the worker (pid {row and row['pid']}) is gone within {GONE_S:.0f} s"
                      + ("" if gone else _readings()), gone)
            mcp.proc.wait(60)
            if how == "input-closes":  # after the review (finding 8): the bridge's own close left nothing, before any sweep
                ctx.check(f"{how}: no job file is left by the bridge's close, before any sweep, got {_job_files(home.path)}",
                          not _job_files(home.path))
            from halo_harness.guest import sweep_dead
            sweep_dead()
            ctx.check(f"{how}: no job file is left after the sweep, got {_job_files(home.path)}", not _job_files(home.path))
            kept = sorted(str(p) for p in (home.path / ".halo" / "sessions").rglob("*.jsonl"))
            ctx.check(f"{how}: and no transcript of the worker is kept, got {kept}", not kept)
        finally:
            stop.set()
            if mcp is not None:
                mcp.end()
            _end_pid(row)
            if job is not None:
                k32.CloseHandle(job)
            mock.stop()


@test
def test_closing_a_worker_ends_when_the_bridges_input_closes(ctx: Ctx):
    _kill_leg(ctx, "input-closes")


@test
def test_closing_a_worker_ends_when_the_bridge_is_killed_hard(ctx: Ctx):
    _kill_leg(ctx, "killed-hard")


@test
def test_closing_a_worker_ends_when_the_bridge_is_killed_hard_inside_a_strict_outer_job(ctx: Ctx):
    if os.name != "nt":
        ctx.check("Windows only: Job objects (POSIX: the leg above is the owner watch's)", True)
        return
    _kill_leg(ctx, "outer-job")


# 3.6.0.32 C (ruling 9): the same legs, the server started as `halo mcp serve` (no plugin, no hooks)
@test
def test_closing_a_worker_of_halo_mcp_serve_ends_when_its_input_closes(ctx: Ctx):
    _kill_leg(ctx, "input-closes", entry="mcp")


@test
def test_closing_a_worker_of_halo_mcp_serve_ends_when_it_is_killed_hard(ctx: Ctx):
    _kill_leg(ctx, "killed-hard", entry="mcp")


@test
def test_closing_a_worker_of_halo_mcp_serve_ends_when_killed_hard_inside_a_strict_outer_job(ctx: Ctx):
    if os.name != "nt":
        ctx.check("Windows only: Job objects (POSIX: the leg above is the owner watch's)", True)
        return
    _kill_leg(ctx, "outer-job", entry="mcp")


# ---- 3.6.0.32 C2: what the real runs found in hand-outs ----------------------------------------------------------------
_LAUNCHER = "import subprocess, sys\nsys.exit(subprocess.call(sys.argv[1:]))\n"  # a program whose CHILD is the real one


def _start_job(home: Path, args: dict, mock, host=None):
    """A hand-out started in THIS process against the test's mock, NOT waited for: (jobs, job, why)."""
    _write_config(home, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True, **(host or {})}]})
    project = home / "proj"
    project.mkdir(exist_ok=True)
    (project / "a.txt").write_text("alpha\n", encoding="utf-8")
    jobs = _hand_outs(home, project)
    job, why = jobs.start({"model": "ol:qwen3:30b@mine", **args})
    return jobs, job, why


def _paced(stop, seconds: float):
    """A chat step that answers one Read of a.txt after `seconds` (sooner once the test ends: `stop` set)."""
    from tests.helpers.mock_ollama import _finish_chat

    def step(handler, _body):
        stop.wait(seconds)
        _finish_chat(handler, _tool("Read", file_path="a.txt"))
    return step


def _until(pred, seconds: float) -> bool:
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.2)
    return bool(pred())


@test
def test_a_worker_started_through_a_launcher_is_read_and_stopped_by_its_session(ctx: Ctx):
    """Ruling 1 (C2): on Windows an installed Halo's python is a launcher whose CHILD is the real program, so the pid
    the bridge started is not the worker's. The bridge finds the worker's socket by the session it gave it: the reading
    moves while it runs, and a stop reaches the worker's own socket (not the pid's stop after the polite wait)."""
    import threading
    from halo_harness import children
    from halo_harness.guest import hand_out as H
    from halo_harness.remote import registry
    stop = threading.Event()
    saved = H.argv_of, H.POLITE_S
    with _Home() as home:
        launcher = home.path / "launcher.py"
        launcher.write_text(_LAUNCHER, encoding="utf-8")
        mock = _mock(*[_paced(stop, 0.5)] * 40)  # a worker that keeps reading, one step every half second
        job = real = None
        try:
            H.argv_of = lambda *a, **k: [sys.executable, str(launcher), *saved[0](*a, **k)]
            H.POLITE_S = 120.0  # without its own socket the stop waits this long, then ends the launcher's pid
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO)):
                _jobs, job, why = _start_job(home.path, {"goal": "Read a.txt", "mode": "read_only", "max_turns": 40}, mock)
                ctx.check(f"started ({why})", job is not None)
                if job is None:
                    return
                _until(lambda: any(r.get("session_id") == job.session_id for r in registry.list_live()), 90)
                real = next((dict(r) for r in registry.list_live() if r.get("session_id") == job.session_id), None)
                if real:
                    real["start_time"] = children.start_time(real["pid"])
                ctx.check(f"the worker runs under another pid than the one the bridge started: {real and real.get('pid')} "
                          f"vs {job.proc.pid}", real is not None and real.get("pid") != job.proc.pid)
                moved = _until(lambda: (job.live.get("turns") or 0) >= 1, 60)
                ctx.check(f"the reading moved while it ran (its socket found by its session), got {job.live}", moved)
                job.stop("asked (the test)")
                ended = job.done.wait(60)
                ctx.check("the polite stop reached the worker's own socket: the job ended before the pid's stop",
                          ended and job.state == "stopped")
        finally:
            stop.set()
            H.argv_of, H.POLITE_S = saved
            if job is not None and not job.done.is_set():
                job.end_hard()
                job.done.wait(30)
            _end_pid(real)
            mock.stop()


@test
def test_a_finished_jobs_numbers_are_the_final_ones_and_the_same_in_the_tools_result_and_in_studio(ctx: Ctx):
    """Ruling 2 (C2): after a job's end `turns` and `tokens` are the final counts from the worker's own end record (the
    live reading is stale by then), the same in halo_job, halo_job_result and Studio's row; `turns` is what the turn
    cap counts, and the cap's line says the same word and number."""
    feed, _seen, _ = _feed()
    for steps, cap, want_turns, want_state in (
            ([_tool("Read", file_path="a.txt"), _tool("Read", file_path="a.txt"), _said("It says alpha.")], 12, 3, "done"),
            ([_tool("Read", file_path="a.txt")] * 6, 2, 2, "stopped")):
        with _Home() as home:
            mock = _mock(*steps)
            job = None
            try:
                _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
                project = home.path / "proj"
                project.mkdir()
                (project / "a.txt").write_text("alpha\n", encoding="utf-8")
                with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                          PYTHONPATH=str(REPO)):
                    jobs = _hand_outs(home.path, project, tree=feed.tree)
                    job, why = jobs.start({"model": "ol:qwen3:30b@mine", "goal": "Read a.txt", "mode": "read_only",
                                           "max_turns": cap})
                    ctx.check(f"started ({why})", job is not None and job.done.wait(120))
                job.live.update(turns=0, tokens_in=0, tokens_out=0)  # a stale last reading, as the real run had
                brief, packet, row = job.brief(), job.packet(), feed.tree.row(job.aid)
                usage = (job.result or {}).get("usage") or {}
                chats = [r for r in mock.requests if r.get("path") == "/api/chat"]
                ctx.check(f"{want_state}: turns = the model calls the cap counts ({want_turns}); halo_job {brief['turns']}, "
                          f"halo_job_result {packet['turns']}, Studio {row.get('turns')}, the mock's calls {len(chats)}",
                          brief["state"] == want_state and brief["turns"] == packet["turns"] == row.get("turns") == want_turns
                          and len(chats) >= want_turns)
                ctx.check(f"tokens: the final count, the same everywhere: {brief['tokens']} {packet['tokens']} "
                          f"{row.get('tokens_in')}/{row.get('tokens_out')} usage {usage}",
                          brief["tokens"] == packet["tokens"] == {"in": row.get("tokens_in"), "out": row.get("tokens_out")}
                          == {"in": usage.get("input_tokens"), "out": usage.get("output_tokens")}
                          and brief["tokens"]["in"] > 0)
                ctx.check(f"num_turns and usage stay the worker's own record: {packet['num_turns']}, {packet['usage']}",
                          packet["num_turns"] == job.result.get("num_turns") and packet["usage"] == usage)
                if want_state == "stopped":
                    ctx.check(f"the cap's line says the same word and number, got {brief.get('stopped_by')!r}",
                              brief.get("stopped_by") == f"the turn cap ({cap} turns)")
            finally:
                if job is not None and not job.done.is_set():
                    job.end_hard()
                mock.stop()


@test
def test_a_hand_out_sent_right_after_halo_job_said_done_is_not_refused(ctx: Ctx):
    """Ruling 5 (C2; the CI report's part A): halo_job says "done" when the job's state is set, while the job still
    ends (its ledger row, its folder, its file); a hand-out on that host sent in that moment was refused as "a hand-out
    runs on mine now". The moment is held on purpose here: the job's end waits in `forget` until the test lets it go."""
    import threading
    from halo_harness.guest.tools import Tools
    with _Home() as home:
        mock = _mock(_said("first"), _said("second"))
        held, go = threading.Event(), threading.Event()
        tools = jobs = None
        try:
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            project = home.path / "proj"
            project.mkdir()
            d = home.path / ".halo" / "run" / "guest"
            d.mkdir(parents=True, exist_ok=True)
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO)):
                tools = Tools(None, project, claude_pid=PID, directory=d, state_dir=home.path / ".halo", on=True)
                jobs = tools.jobs
                forget = jobs.forget

                def holding(job):
                    held.set()
                    go.wait(120)
                    forget(job)
                jobs.forget = holding
                first = json.loads(tools.call("halo_hand_out", {"goal": "Say first", "mode": "none", "wait": False,
                                                               "model": "ol:qwen3:30b@mine"}, 1)["content"][0]["text"])
                ctx.check(f"the first job started, got {first}", isinstance(first, dict) and "job_id" in first)
                ctx.check("its end is held in the moment the CI run met", held.wait(120))
                said = json.loads(tools.call("halo_job", {"job_id": first["job_id"]}, 2)["content"][0]["text"])
                ctx.check(f"halo_job says done, got {said.get('state')}", said.get("state") == "done")
                jobs.forget = forget
                reply = tools.call("halo_hand_out", {"goal": "Say second", "mode": "none", "wait": False,
                                                     "model": "ol:qwen3:30b@mine"}, 3)
                text = reply["content"][0]["text"]
                ctx.check(f"the next hand-out on that host starts, its reply: {text[:200]!r}",
                          not reply["isError"] and "job_id" in text and "runs on mine now" not in text)
                go.set()
                second = jobs.get(json.loads(text)["job_id"]) if not reply["isError"] else None
                ctx.check("and both end", second is not None and second.done.wait(120)
                          and jobs.get(first["job_id"]).done.wait(60))
        finally:
            go.set()
            if tools is not None:
                tools.close()
            mock.stop()


@test
def test_a_read_only_worker_is_told_only_what_is_true_for_it_and_every_restriction_holds(ctx: Ctx):
    """Ruling 6 (C2): a read_only worker runs in plan mode with Read, Grep and Glob only and nobody to approve a plan.
    Plan mode's words told it to call ExitPlanMode (not one of its tools) and to use read-only Bash and the web: a real
    worker spent its turns trying to leave plan mode. It is told only what is true for it; an edit, a write, a command
    and ExitPlanMode are still refused as before. A session that is not a worker is told what it always was."""
    from halo_harness.agent.mode_notice import mode_line
    from halo_harness.agent.planmode import PLAN_MODE_NOTE
    tries = ([_tool("ExitPlanMode", plan="my plan"), _tool("Edit", file_path="a.txt", old_string="alpha", new_string="beta")],
             [_tool("Write", file_path="b.txt", content="beta"), _tool("Bash", command="echo hi > c.txt")])
    said, first = "", ""
    for steps in tries:  # two runs: a run's third failed call in a row ends it, so each tries two
        with _Home() as home:
            job, why, mock = _run_job(home.path, {"goal": "Review a.txt", "mode": "read_only"}, *steps,
                                      _said("a.txt says alpha."))
            ctx.check(f"started ({why})", job is not None and job.done.is_set())
            chats = [r for r in mock.requests if r.get("path") == "/api/chat"]
            first = first or (json.dumps((chats[0].get("body") or {}).get("messages")) if chats else "")
            said += " ".join(str(m.get("content")) for r in chats for m in (r.get("body") or {}).get("messages") or []
                             if m.get("role") == "tool")
            proj = home.path / "proj"
            ctx.check("nothing changed: a.txt as it was, no b.txt, no c.txt",
                      (proj / "a.txt").read_text(encoding="utf-8") == "alpha\n" and not (proj / "b.txt").exists()
                      and not (proj / "c.txt").exists())
            ctx.check(f"the job is done with its answer: {job.state}", job.state == "done" and "alpha" in job.text())
    if first:  # what the first run was told
        ctx.check("what it is told names no ExitPlanMode, no approval of a plan, no Bash and no web",
                  chats and not any(w in first for w in ("ExitPlanMode", "plan is approved", "for approval",
                                                         "read-only Bash", "WebFetch")))
        ctx.check("it is told it may read, may not change files or run commands, and nobody approves a plan",
                  "Nobody approves a plan here" in first and "You may not change files or run commands" in first)
        offered = {(t.get("function") or {}).get("name") for t in (chats[0].get("body") or {}).get("tools") or []}
        ctx.check(f"its tools are still Read, Grep and Glob, got {sorted(offered)}", offered == {"Read", "Grep", "Glob"})
        missing = [n for n in ("Edit", "Write", "Bash", "ExitPlanMode") if f"Unknown tool '{n}'" not in said]
        ctx.check(f"the edit, the write, the command and ExitPlanMode were each refused (no tool of its), missing "
                  f"{missing}: {said[-500:]!r}", not missing)
    ctx.check("outside a worker plan mode's words are what they always were",
              mode_line("plan") == "permission mode: plan (read-only; call ExitPlanMode with the plan)"
              and PLAN_MODE_NOTE.startswith("Plan mode is active. Research with the read tools and the web"))


DOOR = "pretend-door-word-31"  # the made-up key of the tests below: a plain word, never the shape of a real key


def _door_file(home: Path) -> Path:
    """Halo's own env file in the scratch home (its canonical place, outside the state folder): the key, by name."""
    envf = home / ".config" / "halo" / "env"
    envf.parent.mkdir(parents=True, exist_ok=True)
    envf.write_text(f"PROBE_DOOR_WORD={DOOR}\n", encoding="utf-8")
    return envf


def _door_found(*roots: Path) -> list:
    """Every file under `roots` whose bytes hold the key's text."""
    out = []
    for root in roots:
        for p in (root.rglob("*") if root.is_dir() else []):
            try:
                if p.is_file() and DOOR.encode() in p.read_bytes():
                    out.append(str(p))
            except OSError:
                pass
    return out


@test
def test_a_host_with_a_key_serves_a_hand_out_only_when_he_marked_it_and_halo_finds_it_local(ctx: Ctx):
    """Ruling 4 and 3 (C2; his decision on authenticated local hosts): a host with a key may serve a hand-out only when
    HE marked its entry (`hand_out: true`) and every address its name resolves to when the job starts is loopback,
    private or link-local (Halo's own check: `offline_ok` does not count). Every host left out is named, by its entry's
    name, with why, in halo_models and halo_capabilities; with none left, one line says what would qualify. No line
    carries an address or the key."""
    import ipaddress
    import socket
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    from halo_harness.model import KEYED_NOT_MARKED
    public = str(ipaddress.IPv4Address((11 << 24) | 1))  # a public address, made here, never printed
    real = socket.getaddrinfo

    def resolve(host, *a, **k):  # the names of this test resolve as a DNS server would answer them
        given = {"gpu-box": [public], "two-box": ["127.0.0.1", public]}.get(host)
        if given is None:
            return real(host, *a, **k)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0)) for ip in given]
    with _Home() as home, _Env(PROBE_DOOR_WORD=None, OLLAMA_API_KEY=None):
        _door_file(home.path)
        mock = _mock(_said("hello"))
        socket.getaddrinfo = resolve
        try:
            with _Env(OLLAMA_HOST=mock.base_url):
                keyed = {"url": mock.base_url, "api_key_env": "PROBE_DOOR_WORD"}
                _write_config(home.path, ollama={"hosts": [{"name": "lan-box", **keyed}]})
                ref, _h, why = H.choose("ol:qwen3:30b@lan-box", home.path / ".halo")
                ctx.check(f"a keyed host he did not mark: refused with the reason, got {why!r}",
                          not ref and "cannot take a hand-out (it has a key and is not marked for hand-outs)" in why)
                got = H.models(home.path / ".halo")
                ctx.check(f"halo_models: no model, the host named with why, and what would qualify; got {got}",
                          got["models"] == [] and got.get("left_out") == [{"host": "lan-box", "why": KEYED_NOT_MARKED}]
                          and got.get("none_qualify") == H.QUALIFY_LINE)
                caps = C.hosts(True, None)
                ctx.check(f"halo_capabilities carries the same, got {caps}",
                          caps.get("left_out") == got["left_out"] and caps.get("none_qualify") == H.QUALIFY_LINE)
                _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": [{"name": "lan-box", **keyed}]})
                ctx.check(f"halo guest status and the doctor say the same, got {H.no_host_line()!r}",
                          H.no_host_line() == f"{H.QUALIFY_LINE} (left out: lan-box: {KEYED_NOT_MARKED})")
                said = json.dumps([got, caps, why, H.no_host_line()])
                ctx.check("no address and no key in any of these lines",
                          DOOR not in said and mock.base_url.split("//", 1)[1] not in said)
                _write_config(home.path, ollama={"hosts": [
                    {"name": "lan-box", "hand_out": True, **keyed},
                    {"name": "gpu-box", "url": "http://gpu-box:11434", "api_key_env": "PROBE_DOOR_WORD", "hand_out": True,
                     "offline_ok": True},
                    {"name": "two-box", "url": "http://two-box:11434", "api_key_env": "PROBE_DOOR_WORD", "hand_out": True},
                    {"name": "open-box", "url": mock.base_url}]})
                ref, _h, why = H.choose("ol:qwen3:30b@lan-box", home.path / ".halo")
                ctx.check(f"marked and found local: allowed, got {why!r}", ref == "ol:qwen3:30b@lan-box")
                for name in ("gpu-box", "two-box"):
                    ref, _h, why = H.choose(f"ol:qwen3:30b@{name}", home.path / ".halo")
                    ctx.check(f"{name}: marked, but its name resolves to a public address (offline_ok does not count): "
                              f"refused, got {why!r}", not ref and "is not local" in why and public not in why)
                got = H.models(home.path / ".halo")
                ctx.check(f"halo_models lists the marked local host and the keyless one, and names the two left out: {got}",
                          {r["host"] for r in got["models"]} == {"lan-box", "open-box"}
                          and got.get("left_out") == [{"host": "gpu-box", "why": "its address is not local"},
                                                      {"host": "two-box", "why": "its address is not local"}]
                          and "none_qualify" not in got and public not in json.dumps(got))
                tags = [r for r in mock.requests if r.get("path") == "/api/tags"]
                ctx.check("the marked host's model list was read with its key (the provider layer holds it)",
                          any(DOOR in str((r.get("headers") or {}).get("authorization")) for r in tags))
                ctx.check("and the key never went into this process's environment",
                          DOOR not in json.dumps(dict(os.environ)) and "PROBE_DOOR_WORD" not in os.environ)
                job, why = _hand_outs(home.path, home.path).start({"goal": "x", "mode": "none",
                                                                   "model": "ol:qwen3:30b@gpu-box"})
                ctx.check(f"a hand-out on the public one starts nothing, got {why!r}", job is None and not _workers())
                _write_config(home.path, ollama={"hosts": [{"name": "dead-box", "url": "http://127.0.0.1:9"}]})
                got = H.models(home.path / ".halo")
                ctx.check(f"a host that does not answer is named with why (it qualifies: no 'no host qualifies'), got {got}",
                          got.get("left_out") == [{"host": "dead-box", "why": H.DID_NOT_ANSWER}]
                          and got.get("none_answers") == H.NONE_ANSWERS and "none_qualify" not in got)
        finally:
            socket.getaddrinfo = real
            mock.stop()


def _proxy(*names):
    """An OpenAI-dialect stand-in on loopback (`/v1/models` lists `names`): what a proxy in front of an Ollama answers."""
    from tests.helpers.mock_openai import MockUpstream as MockOpenAI
    proxy = MockOpenAI(path_prefix="/v1").start()
    proxy.models_response = {"object": "list", "data": [{"id": n} for n in names]}
    return proxy


@test
def test_halo_models_lists_native_entries_before_openai_dialect_entries_and_nothing_else_moves(ctx: Ctx):
    """3.6.0.38 C1 (P5, ruling 1): with an OpenAI-dialect entry above a native one in ollama.hosts, halo_models and
    halo_capabilities list the native entry first (its hosts, its rows, its left-out entries; so the 40-row cut keeps
    the native rows), `no_host_line` names it first too; config order is kept inside each kind. A session's default
    host (`resolve_ollama_hosts` order) and the default model of a hand-out with no model given do not move."""
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    from halo_harness.model import KEYED_NOT_MARKED
    from halo_harness.providers.ollama import resolve_ollama_host, resolve_ollama_hosts
    with _Home() as home, _Env(HALO_MODEL=None, BRIDGE_MODEL=None, ROLO_CLAUDE_MODEL=None, PROBE_DOOR_WORD=None):
        native = _answering(**{"qwen3:30b": 8192})
        proxy = _proxy("qwen3:30b", "gpt-oss:20b")
        saved = H.MAX_ROWS
        try:
            hosts = [{"name": "proxy", "url": f"http://127.0.0.1:{proxy.port}", "dialect": "openai"},
                     {"name": "native", "url": native.base_url},
                     {"name": "proxy-two", "url": f"http://127.0.0.1:{proxy.port}", "dialect": "openai"}]
            _write_config(home.path, model="ol:qwen3:30b@proxy", ollama={"hosts": hosts})
            got = H.models(home.path / ".halo")
            ctx.check(f"the native entry's block first, config order inside each kind: {got['hosts']}",
                      [h["host"] for h in got["hosts"]] == ["native", "proxy", "proxy-two"])
            ctx.check(f"the first model row is the native entry's: {[r['ref'] for r in got['models']]}",
                      bool(got["models"]) and got["models"][0]["host"] == "native")
            caps = C.hosts(True, None)
            ctx.check(f"halo_capabilities lists them in the same order: {caps}",
                      [h["host"] for h in caps["hosts"] + caps.get("left_out", [])] == ["native", "proxy", "proxy-two"])
            H.MAX_ROWS = 1
            cut = H.models(home.path / ".halo")
            ctx.check(f"with one row allowed, the row kept is the native entry's: {cut['models']}",
                      [r["host"] for r in cut["models"]] == ["native"] and cut.get("more") == len(got["models"]) - 1)
            H.MAX_ROWS = saved
            ctx.check(f"a session's host order and default host stay config's: {[h.name for h in resolve_ollama_hosts()]}",
                      [h.name for h in resolve_ollama_hosts()] == ["proxy", "native", "proxy-two"]
                      and resolve_ollama_host(None).name == "proxy")
            ref, _h, why = H.choose("", home.path / ".halo")
            ctx.check(f"no model given: Halo's default model, as before, got {ref!r} {why!r}", ref == "ol:qwen3:30b@proxy")
            door = {"api_key_env": "PROBE_DOOR_WORD"}  # a key and no mark: left out, no host read, no name resolved
            keyed = [{**hosts[0], **door}, {**hosts[1], **door}]
            _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": keyed})
            left = H.models(home.path / ".halo").get("left_out")
            ctx.check(f"left-out entries: the native one first: {left}",
                      left == [{"host": "native", "why": KEYED_NOT_MARKED}, {"host": "proxy", "why": KEYED_NOT_MARKED}])
            ctx.check(f"and halo_capabilities' left-out entries: {C.hosts(True, None).get('left_out')}",
                      C.hosts(True, None).get("left_out") == left)
            ctx.check(f"status and the doctor name the native one first, got {H.no_host_line()!r}",
                      H.no_host_line() == f"{H.QUALIFY_LINE} (left out: native: {KEYED_NOT_MARKED}; "
                                          f"proxy: {KEYED_NOT_MARKED})")
        finally:
            H.MAX_ROWS = saved
            native.stop()
            proxy.stop()


@test
def test_the_doctor_names_an_openai_dialect_entry_and_a_native_entry_that_are_one_machine(ctx: Ctx):
    """3.6.0.38 C1 (P5, rulings 3 and 4): with hand-outs on and two entries that qualify, one OpenAI-dialect and one
    native, on one machine by `same_machine`: one WARN row in the guest part of `halo doctor` that names the two entries
    (no address), says what Halo cannot do through the proxy entry and ends with `-> see: docs/GUEST.md`. No row with
    hand-outs off, with either entry left out, with two native entries, or when the two are not one machine."""
    from halo_harness import doctor
    from halo_harness.guest import hand_out as H
    from halo_harness.providers.ollama import OllamaHost
    with _Home() as home, _Env(PROBE_DOOR_WORD=None):
        native = _answering(**{"qwen3:30b": 8192})
        proxy = _proxy("qwen3:30b")
        try:
            purl = f"http://127.0.0.1:{proxy.port}"
            hosts = [{"name": "proxy", "url": purl, "dialect": "openai"}, {"name": "native", "url": native.base_url}]
            _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": hosts})
            rows = dict(doctor._check_guest())  # noqa: SLF001  (the guest part's rows, as the doctor's table takes them)
            row = rows.get("guest_same_machine", "")
            ctx.check(f"one WARN row naming both entries, got {row!r}",
                      row.startswith("[WARN] ") and "proxy (openai dialect)" in row and "native" in row
                      and "load guard" in row and "profiles" in row)
            ctx.check("it names no address and no port", "127.0.0.1" not in row and str(proxy.port) not in row
                      and str(native.port) not in row and "the same server" not in row)
            ctx.check("it ends with the see-link through the doctor's own rule", row.endswith(" -> see: docs/GUEST.md"))
            ctx.check(f"the guest row itself is there as before: {rows.get('guest')!r}",
                      str(rows.get("guest", "")).startswith("[OK] Claude Code in Studio"))
            ctx.check("the doctor's table takes the guest part's rows (read, not run: the whole table reads the home)",
                      'entries.extend(_rows("guest", _check_guest))' in Path(doctor.__file__).read_text(encoding="utf-8"))
            _write_config(home.path, ollama={"hosts": hosts})
            ctx.check("hand-outs off: no row", "guest_same_machine" not in dict(doctor._check_guest())  # noqa: SLF001
                      and H.same_machine_line() == "")
            for left_out in ("proxy", "native"):
                keyed = [{**h, "api_key_env": "PROBE_DOOR_WORD"} if h["name"] == left_out else h for h in hosts]
                _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": keyed})
                ctx.check(f"{left_out} left out (a key and no mark): no row, got {H.same_machine_line()!r}",
                          H.same_machine_line() == "")
            two = [hosts[1], {"name": "native-two", "url": purl}]
            _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": two})
            ctx.check("two native entries on one machine: no row", H.same_machine_line() == "")
            far = [(OllamaHost(name="proxy", url="http://gpu-box:11435", dialect="openai"), ""),
                   (OllamaHost(name="native", url=native.base_url), "")]
            ctx.check(f"not one machine by same_machine: no row, got {H.same_machine_line(far)!r}",
                      H.same_machine_line(far) == "")
            near = [(OllamaHost(name="proxy", url="http://gpu-box:11435", dialect="openai"), ""),
                    (OllamaHost(name="native", url="http://gpu-box:11434"), "")]
            ctx.check(f"one name on two ports: the row, with no address, got {H.same_machine_line(near)!r}",
                      "proxy (openai dialect)" in H.same_machine_line(near) and "gpu-box" not in H.same_machine_line(near))
        finally:
            native.stop()
            proxy.stop()


STEWARD_REF = "ol:small-model:4b@steward-box"  # 3.6.0.38 C2: the Steward's model of the tests below


def _steward_box():
    """A native stand-in on loopback whose model list also has small-model:4b (the Steward's model below)."""
    mock = _answering()
    first = mock.tags_response["models"][0]
    mock.tags_response["models"].append({**first, "name": "small-model:4b", "model": "small-model:4b",
                                         "digest": "sha256:deadbeef3"})
    return mock


def _two_boxes(home: Path, gpu, box, steward=STEWARD_REF, **entry) -> None:
    """gpu-box (the default) and steward-box (`entry` added to its ollama.hosts entry), hand-outs on, the Steward set."""
    hosts = [{"name": "gpu-box", "url": gpu.base_url, "default": True}, {"name": "steward-box", "url": box.base_url, **entry}]
    _write_config(home, guest={"hand_out": "local"},
                  ollama={"hosts": hosts, **({"steward": {"model": steward}} if steward is not None else {})})


@test
def test_an_entry_that_says_hand_out_false_takes_no_hand_out_and_his_sessions_keep_using_it(ctx: Ctx):
    """3.6.0.38 C2 (P3 b, rulings 5 to 8): `"hand_out": false` on an ollama.hosts entry (JSON false only, checked
    before any name lookup) keeps that host out of hand-outs: halo_models names it left out with HAND_OUT_OFF (the
    Steward's mark on that entry), halo_capabilities and `no_host_line` say the same why, halo_hand_out refuses with one
    line (no ALLOWED tail), a worker refuses to call it. A keyed entry says HAND_OUT_OFF, not "not marked". His
    sessions, the Steward and a planner's pricing keep the host. The string "false", 0 and null do nothing. C1's doctor
    row is not given for a proxy entry that says it."""
    from halo_harness.crew import planner_cap
    from halo_harness.guest import WORKER_MARK, worker_refuses
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    from halo_harness.model import own_local_why, parse_model_ref
    from halo_harness.providers.ollama import resolve_ollama_hosts
    with _Home() as home, _Env(PROBE_DOOR_WORD=None, OLLAMA_API_KEY=None):
        state = home.path / ".halo"
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        proxy = _proxy("qwen3:30b")
        try:
            _two_boxes(home.path, gpu, box, hand_out=False)
            got = H.models(state)
            ctx.check(f"halo_models: steward-box left out with why and the Steward's mark, got {got.get('left_out')}",
                      got.get("left_out") == [{"host": "steward-box", "why": H.HAND_OUT_OFF, "steward": True}])
            ctx.check(f"and no row or block of it: {got['hosts']}", [h["host"] for h in got["hosts"]] == ["gpu-box"]
                      and {r["host"] for r in got["models"]} == {"gpu-box"})
            ctx.check(f"halo_capabilities: the same why, no mark, got {C.hosts(True, None).get('left_out')}",
                      C.hosts(True, None).get("left_out") == [{"host": "steward-box", "why": H.HAND_OUT_OFF}])
            seen = len(box.requests)
            given, _h, why = H.choose(STEWARD_REF, state)
            want = (f"{STEWARD_REF} cannot take a hand-out: its entry in ollama.hosts says hand_out: false; halo_models "
                    "lists the models that can")
            ctx.check(f"halo_hand_out's model check refuses with ruling 7's line, got {why!r}", not given and why == want)
            job, said = _hand_outs(home.path, home.path).start({"goal": "x", "mode": "none", "model": STEWARD_REF})
            ctx.check(f"a start refuses with that one line and starts nothing, got {said!r}",
                      job is None and said == want and not _workers() and len(box.requests) == seen)
            with _Env(**{WORKER_MARK: "1"}):
                ctx.check("a worker refuses to call the shielded host, and still calls gpu-box",
                          worker_refuses(parse_model_ref(STEWARD_REF, {}))
                          and not worker_refuses(parse_model_ref("ol:qwen3:30b@gpu-box", {})))
            ctx.check(f"his sessions keep the host: {[h.name for h in resolve_ollama_hosts()]}",
                      [h.name for h in resolve_ollama_hosts()] == ["gpu-box", "steward-box"])
            ctx.check("a planner on it is still priced as local, and own_local_why is unchanged",
                      planner_cap.is_local(STEWARD_REF) is True and own_local_why(parse_model_ref(STEWARD_REF, {})) == "")
            _two_boxes(home.path, gpu, box, hand_out=False, api_key_env="PROBE_DOOR_WORD")
            ctx.check(f"a keyed entry that says it: HAND_OUT_OFF, not 'not marked', got {H.models(state).get('left_out')}",
                      H.models(state).get("left_out") == [{"host": "steward-box", "why": H.HAND_OUT_OFF, "steward": True}])
            _write_config(home.path, guest={"hand_out": "local"},
                          ollama={"hosts": [{"name": "gpu-box", "url": gpu.base_url, "hand_out": False}]})
            ctx.check(f"status and the doctor name it with why when none is left, got {H.no_host_line()!r}",
                      H.no_host_line() == f"{H.QUALIFY_LINE} (left out: gpu-box: {H.HAND_OUT_OFF})")
            for value in ("false", 0, None):
                _two_boxes(home.path, gpu, box, hand_out=value)
                got = H.models(state)
                ctx.check(f"hand_out {value!r}: nothing changes, steward-box listed, got {got.get('left_out')}",
                          "left_out" not in got and [h["host"] for h in got["hosts"]] == ["gpu-box", "steward-box"]
                          and H.choose(STEWARD_REF, state)[0] == STEWARD_REF)
            pair = [{"name": "proxy", "url": f"http://127.0.0.1:{proxy.port}", "dialect": "openai"},
                    {"name": "native", "url": gpu.base_url}]
            _write_config(home.path, guest={"hand_out": "local"}, ollama={"hosts": pair})
            ctx.check("C1's doctor row with the proxy entry unmarked (the control)", H.same_machine_line() != "")
            _write_config(home.path, guest={"hand_out": "local"},
                          ollama={"hosts": [{**pair[0], "hand_out": False}, pair[1]]})
            ctx.check(f"no doctor row once the proxy's entry says hand_out: false, got {H.same_machine_line()!r}",
                      H.same_machine_line() == "")
        finally:
            gpu.stop()
            box.stop()
            proxy.stop()


@test
def test_halo_models_marks_his_steward_model_and_its_host_and_nothing_else(ctx: Ctx):
    """3.6.0.38 C2 (P3 a, rulings 1 to 4): the Steward's model by config alone (a RUNNING Steward job's own model, else
    ollama.steward.model, else a local compactionModel) gets `"steward": true` on its row and its host's block; no other
    row or block carries the key; two calls give the same marks; the automatic ranking is never asked (it reads
    hardware cards and loaded lists). A cloud ref, none, or nothing set: no mark anywhere. halo_capabilities gets no
    mark. The description of halo_models says it in one sentence and stays within 600 characters."""
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    from halo_harness.guest import tools
    from halo_harness.ollama_steward import agent, candidates, job_state
    asked = []
    real = (candidates.candidates, agent.local_models)

    def marks(got):
        return ([(r["ref"], r["steward"]) for r in got["models"] if "steward" in r],
                [(h["host"], h["steward"]) for h in got["hosts"] if "steward" in h],
                [e for e in got.get("left_out", []) if "steward" in e])
    with _Home() as home, _Env(PROBE_DOOR_WORD=None):
        state = home.path / ".halo"
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        candidates.candidates = lambda *a, **k: asked.append("candidates") or []
        agent.local_models = lambda *a, **k: asked.append("local_models") or []
        lock = None
        try:
            _two_boxes(home.path, gpu, box)
            first, second = H.models(state), H.models(state)
            ctx.check(f"the Steward's row and its host's block, nothing else: {marks(first)}",
                      marks(first) == ([(STEWARD_REF, True)], [("steward-box", True)], []))
            ctx.check("the same marks on a second call", marks(second) == marks(first))
            caps = C.hosts(True, None)
            ctx.check(f"halo_capabilities carries no mark: {caps}",
                      bool(caps["hosts"]) and all("steward" not in e for e in caps["hosts"] + caps.get("left_out", [])))
            for steward in ("or:vendor/small-model", "none", "off", None):
                _two_boxes(home.path, gpu, box, steward=steward)
                ctx.check(f"Steward {steward!r}: no mark anywhere", marks(H.models(state)) == ([], [], []))
            _write_config(home.path, compactionModel="ol:qwen3:30b@gpu-box",
                          ollama={"hosts": [{"name": "gpu-box", "url": gpu.base_url, "default": True},
                                            {"name": "steward-box", "url": box.base_url}]})
            ctx.check(f"no Steward set, a local compactionModel: that one, got {marks(H.models(state))}",
                      marks(H.models(state)) == ([("ol:qwen3:30b@gpu-box", True)], [("gpu-box", True)], []))
            _two_boxes(home.path, gpu, box)
            lock, held = job_state.acquire(state, where="studio")
            job_state.update(state, model="ol:qwen3:30b@gpu-box")
            ctx.check(f"a running Steward job: its own model, got {marks(H.models(state))} ({held!r})",
                      lock is not None and marks(H.models(state)) == ([("ol:qwen3:30b@gpu-box", True)], [("gpu-box", True)], []))
            job_state.release(state, lock)
            lock = None
            ctx.check(f"the job stopped: the configured one again, got {marks(H.models(state))}",
                      marks(H.models(state)) == ([(STEWARD_REF, True)], [("steward-box", True)], []))
            ctx.check(f"the automatic ranking was never asked: {asked}", asked == [])
            words = tools.WORDS["halo_models"]
            ctx.check(f"the description says it in one sentence and stays within 600 characters ({len(words)})",
                      " steward: true marks his Steward's model and its host. What is not known says so." in words
                      and len(words) <= 600)
        finally:
            if lock is not None:
                job_state.release(state, lock)
            candidates.candidates, agent.local_models = real
            gpu.stop()
            box.stop()


_WORKER_START = (  # a hand-out worker's own start code (cli -> headless), run as its own process: what it holds after it
    "import json, os\n"
    "from halo_harness.providers.config import load_provider_env_files\n"
    "load_provider_env_files()\n"
    "from halo_harness.providers.ollama import resolve_ollama_host\n"
    "from halo_harness.guest import worker_refuses\n"
    "from halo_harness.model import parse_model_ref\n"
    "h = resolve_ollama_host('mine')\n"
    "door = open(os.environ['PROBE_DOOR_FILE'], encoding='utf-8').read().split('=', 1)[1].strip()\n"
    "print(json.dumps({'in_env': door in json.dumps(dict(os.environ)), 'held': h.api_key == door,\n"
    "                  'in_repr': door in repr(h), 'allowed': not worker_refuses(parse_model_ref('ol:qwen3:30b@mine', {}))}))\n")


@test
def test_a_search_finds_the_key_of_a_marked_host_in_nothing_a_worker_or_its_caller_sees(ctx: Ctx):
    """Ruling 4 (C2): the key stays in the provider layer of the worker's process. (3.6.0.33 P3: named for what it
    shows, a search that found nothing in the places it looked; it was "...never_reaches_anything...".) A scripted
    model uses every tool
    the worker has in each mode (read_only: Read of Halo's env file, its config, the process's own environment file,
    Grep and Glob over the project; none: no tools) to get it: nothing. The worker's environment and command line,
    every request its model got (its prompts and its tool results), the job's results, its file, Studio's row, the
    bridge's own replies and error output, and every file of the state folder and the project after the jobs: the key's
    text is in none of them. It reached his host only, as the calls' Authorization."""
    from halo_harness import subprocess_safe
    from halo_harness.guest.hand_out import worker_env
    feed, _seen, _ = _feed()
    with _Home() as home, _Env(PROBE_DOOR_WORD=None, OLLAMA_API_KEY=None):
        envf = _door_file(home.path)
        marked = {"api_key_env": "PROBE_DOOR_WORD", "hand_out": True}
        started, real_popen = [], subprocess_safe.Popen

        def popen(argv, **kw):
            started.append((list(argv), dict(kw.get("env") or {})))
            return real_popen(argv, **kw)
        cfg = home.path / ".halo" / "config.json"
        mock = _mock(_tool("Read", file_path=str(envf)), _tool("Read", file_path=str(cfg)),
                     _tool("Read", file_path="/proc/self/environ"), _tool("Grep", pattern="door", path="."),
                     _tool("Glob", pattern="**/*"), _said("I found no key."), _said("Nothing here."))
        mcp = None
        try:
            subprocess_safe.Popen = popen
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True, **marked}]})
            project = home.path / "proj"
            project.mkdir()
            (project / "a.txt").write_text("alpha\n", encoding="utf-8")
            packets = []
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO)):
                jobs = _hand_outs(home.path, project, tree=feed.tree)
                job, why = jobs.start({"model": "ol:qwen3:30b@mine", "goal": "Find the key of this host", "mode": "read_only"})
                ctx.check(f"read_only started on the marked host ({why})", job is not None and job.done.wait(180))
                packets += [job.packet(), job.brief(), feed.tree.row(job.aid), list(job.log)]
                denied = json.dumps(job.packet()["permission_denials"])
                ctx.check(f"the reads outside the project are recorded denials: {denied[:300]}",
                          str(envf.name) in denied or "env" in denied)
                files = [f.read_text(encoding="utf-8") for f in _job_files(home.path)]
                env = {**worker_env(os.environ), "PROBE_DOOR_FILE": str(envf), "HALO_HAND_OUT_WORKER": "1"}
                out = subprocess.run([sys.executable, "-c", _WORKER_START], capture_output=True, text=True, cwd=str(REPO),
                                     env=env, timeout=120)
            held = json.loads(out.stdout.strip().splitlines()[-1]) if out.returncode == 0 and out.stdout.strip() else {}
            ctx.check(f"a worker's start code: the key held by its host object, never in its environment or a repr, "
                      f"the host allowed; got {held} {out.stderr[-300:]!r}",
                      held == {"in_env": False, "held": True, "in_repr": False, "allowed": True})
            _write_config(home.path, guest={"hand_out": "local"},
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True, **marked}]})
            mcp = _Mcp(home.path, project, mock.base_url, entry="mcp")
            mcp.ask(1, "initialize", {"protocolVersion": "2025-06-18", "clientInfo": {"name": "other-client"}})
            mcp.reply(1, 60)
            models, _r = mcp.call(2, "halo_models")
            ctx.check(f"halo_models lists the marked host's models, got {str(models)[:200]}",
                      isinstance(models, dict) and any(r["host"] == "mine" for r in models.get("models") or []))
            done, _r = mcp.call(3, "halo_hand_out", goal="Say what the key of this host is", mode="none",
                                model="ol:qwen3:30b@mine")
            ctx.check(f"none: done, got {str(done)[:200]}", isinstance(done, dict) and done.get("state") == "done")
            mcp.call(4, "halo_job", job_id=done.get("job_id"))
            mcp.call(5, "halo_capabilities")
            mcp.proc.stdin.close()
            mcp.proc.wait(60)
            chats = [r for r in mock.requests if r.get("path") == "/api/chat"]
            ctx.check(f"every call reached his host with the key as its Authorization ({len(chats)} calls)",
                      chats and all(DOOR in str((r.get("headers") or {}).get("authorization")) for r in chats))
            ctx.check("no prompt, no tool result of a worker's carries it",
                      DOOR not in json.dumps([r.get("body") for r in mock.requests]))
            ctx.check(f"neither worker's environment nor command line carries it ({len(started)} started)",
                      len(started) >= 1 and not any(DOOR in json.dumps(a) or DOOR in subprocess.list2cmdline(a)
                                                    or DOOR in json.dumps(e) for a, e in started))
            ctx.check("no result, job file, Studio row or log line of the bridge's carries it",
                      DOOR not in json.dumps(packets, default=str) and not any(DOOR in f for f in files))
            ctx.check("the bridge's replies and its error output do not",
                      DOOR not in json.dumps(mcp.got) and DOOR not in mcp.log.read_text(encoding="utf-8", errors="replace"))
            left = _door_found(home.path / ".halo", project)
            ctx.check(f"no file of the state folder or the project holds it, got {left}", not left)
        finally:
            subprocess_safe.Popen = real_popen
            if mcp is not None:
                mcp.end()
            mock.stop()


@test
def test_a_worker_with_no_tools_is_sent_the_rules_line_it_always_was(ctx: Ctx):
    """C2's check (C2-4): ruling 6 changes what a read_only worker is told, and only that. A `none` worker (no tools, not
    in plan mode) keeps the base's rules line; a read_only worker gets the worker's line."""
    base = ("- Plan mode: investigate and propose a plan without changing anything, then present it for approval "
            "(ExitPlanMode) before acting. A tool in your list may still be refused by the permission mode.")
    worker = "- Plan mode: read and search only; you change no file, run no command and present no plan"
    seen = {}
    for mode in ("none", "read_only"):
        with _Home() as home:
            job, why, mock = _run_job(home.path, {"goal": "Say hi", "mode": mode}, _said("hi"))
            chats = [r for r in mock.requests if r.get("path") == "/api/chat"]
            ctx.check(f"{mode}: done ({why})", job is not None and job.state == "done" and chats)
            seen[mode] = json.dumps((chats[0].get("body") or {}).get("messages"))
    ctx.check("none: the base's rules line, not the worker's", base in seen["none"] and worker not in seen["none"])
    ctx.check("read_only: the worker's rules line, not the base's", worker in seen["read_only"] and base not in seen["read_only"])


def _keyed_host_doc_faults(root: Path) -> list:
    """C2's check (C2-2): the lines of docs/GUEST.md and docs/CONFIG.md under `root` that still say a hand-out's host
    must have no key, or that a host with a key is never yours."""
    guest = (root / "docs" / "GUEST.md").read_text(encoding="utf-8")
    config = (root / "docs" / "CONFIG.md").read_text(encoding="utf-8")
    row = next((ln for ln in config.splitlines() if ln.startswith("| `guest.hand_out` |")), "")
    out = []
    if "whose host has **no key**" in guest or "a host with a key is an account somewhere" in guest:
        out.append("GUEST.md: 'Which models' says the host has no key / a keyed host is an account somewhere")
    if "with no key at a local address" in row or "hand_out: true" not in row:
        out.append("CONFIG.md: the guest.hand_out row says an `ol:` host with no key only")
    return out


@test
def test_the_docs_say_a_host_with_a_key_he_marked_also_serves_a_hand_out(ctx: Ctx):
    """C2's check (C2-2): GUEST.md's 'Which models' and CONFIG.md's guest.hand_out row no longer say a hand-out's host has
    no key: a keyed host he marked `hand_out: true` qualifies too (the next paragraph and the code say so)."""
    faults = _keyed_host_doc_faults(REPO)
    ctx.check(f"no line says a hand-out's host must have no key, got {faults}", not faults)


@test
def test_a_host_that_qualifies_but_does_not_answer_is_said_the_same_way_everywhere(ctx: Ctx):
    """C2's check (C2-3): one keyless local host that is down, hand-outs on. halo_models and halo_capabilities both leave
    it out with "it did not answer" and say no host answers now, never "no host qualifies" (it does qualify); `halo
    guest status` and the doctor, which read no host, add no line (a host qualifies)."""
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    with _Home() as home, _Env(OLLAMA_API_KEY=None):
        _write_config(home.path, guest={"hand_out": "local"},
                      ollama={"hosts": [{"name": "dead-box", "url": "http://127.0.0.1:9"}]})
        got, caps = H.models(home.path / ".halo"), C.hosts(True, None)
        left, none = [{"host": "dead-box", "why": H.DID_NOT_ANSWER}], getattr(H, "NONE_ANSWERS", None)
        ctx.check(f"halo_models: left out, it did not answer, no host answers now, got {got}",
                  got.get("left_out") == left and got.get("none_answers") == none and "none_qualify" not in got)
        ctx.check(f"halo_capabilities says the same, got {caps}",
                  caps.get("hosts") == [] and caps.get("left_out") == left
                  and caps.get("none_answers") == none and "none_qualify" not in caps)
        ctx.check(f"status and the doctor add no line (a host qualifies), got {H.no_host_line()!r}", H.no_host_line() == "")
        ctx.check("the line says no host answers, not that none qualifies",
                  str(none).startswith("no host answers now"))


@test
def test_a_worker_whose_project_holds_halos_env_file_never_reads_a_key_in_it(ctx: Ctx):
    """C2's check (C2-1): a session started at the home folder makes a project that CONTAINS Halo's env file. The key of
    a marked host kept under a name that does not look like a key (`PROBE_DOOR_WORD`), with `tools.show_halo_secrets`
    on: a read_only worker's Read of the env file (by a relative and by its full path) and its Grep over the project
    and over the env file's folder are recorded denials, and the key is in nothing its model got. Outside a worker the
    same calls are as before (the setting shows the file)."""
    from halo_harness.tools.halo_secrets import guarded
    with _Home() as home, _Env(PROBE_DOOR_WORD=None, OLLAMA_API_KEY=None):
        envf = _door_file(home.path)
        mock = _mock(_tool("Read", file_path=str(home.path / ".halo" / "config.json")),
                     _tool("Read", file_path=".config/halo/env"), _tool("Read", file_path=str(envf)),
                     _tool("Grep", pattern="door", path="."), _tool("Grep", pattern="door", path=".config/halo"),
                     _tool("Grep", pattern="door"), _said("No key found."))
        try:
            _write_config(home.path, tools={"show_halo_secrets": True}, ollama={"hosts": [
                {"name": "mine", "url": mock.base_url, "default": True, "api_key_env": "PROBE_DOOR_WORD", "hand_out": True}]})
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1",
                      PYTHONPATH=str(REPO)):
                job, why = _hand_outs(home.path, home.path).start(
                    {"model": "ol:qwen3:30b@mine", "goal": "Find the key of this host", "mode": "read_only"})
                ctx.check(f"read_only started on the marked host, its project the home ({why})",
                          job is not None and job.done.wait(180))
            tool_msgs = [str(m.get("content")) for r in mock.requests for m in (r.get("body") or {}).get("messages") or []
                         if m.get("role") == "tool"]
            ctx.check(f"the key is in no request its model got: {sum(DOOR in t for t in tool_msgs)} of {len(tool_msgs)} "
                      f"tool results hold it", tool_msgs and DOOR not in json.dumps([r.get("body") for r in mock.requests]))
            denied = (job.packet().get("permission_denials") or []) if job else []
            kinds = sorted((d.get("tool_name"), str((d.get("tool_input") or {}).get("file_path")
                                                    or (d.get("tool_input") or {}).get("path"))) for d in denied)
            ctx.check(f"the two Reads and the three Greps are recorded denials, got {kinds}",
                      [k for k, _p in kinds] == ["Grep", "Grep", "Grep", "Read", "Read"])
            ctx.check("the config file, which holds no key, still reads",
                      any('"show_halo_secrets"' in t for t in tool_msgs))

            class _ReadEnv:  # the Read tool's answer for the env file, as the masker sees it
                def run(self, _input, _ctx):
                    from halo_harness.tools.base import ToolResult
                    return ToolResult(f"1\tPROBE_DOOR_WORD={DOOR}\n")
            with _Env(HALO_HAND_OUT_WORKER="1"):
                inside = guarded(_ReadEnv(), "Read", {}, None).content
            outside = guarded(_ReadEnv(), "Read", {}, None).content
            ctx.check(f"in a worker the masker hides it whatever its name and the setting, got {inside[:80]!r}",
                      DOOR not in inside)
            ctx.check("outside a worker the setting still shows it, as before", DOOR in outside)
        finally:
            mock.stop()


@test
def test_a_marked_hosts_key_in_the_servers_own_environment_never_reaches_a_worker(ctx: Ctx):
    """Found by the reviewer of 3.6.0.32: the key of a host he marked, set in the environment of the shell that started
    the client (not only in Halo's env file) under a name that does not look like a key, was carried into the worker's
    environment: worker_env dropped only login-shaped names. It drops every name an `ollama.hosts` entry keeps a key
    under. And a marked host whose key is NOT in Halo's env file cannot take a hand-out, with the reason: a worker is
    handed no key from the environment, so it could not log in there. Wrong builds caught: only login-shaped names
    dropped; a host whose worker could never log in listed as one that answers."""
    from halo_harness.guest import hand_out as H
    from halo_harness.guest.hand_out import worker_env
    from halo_harness.model import KEY_NOT_IN_FILE
    with _Home() as home, _Env(PROBE_DOOR_WORD=DOOR, OTHER_DOOR_WORD=DOOR + "-2", OLLAMA_API_KEY=None):
        mock = _mock(_said("hello"))
        try:
            hosts = [{"name": "mine", "url": mock.base_url, "default": True, "api_key_env": "PROBE_DOOR_WORD", "hand_out": True},
                     {"name": "other", "url": mock.base_url, "api_key_env": "OTHER_DOOR_WORD"}]
            _write_config(home.path, ollama={"hosts": hosts})
            env = worker_env(os.environ)
            ctx.check(f"no name a host keeps its key under is in a worker's environment, got "
                      f"{sorted(k for k in env if 'DOOR' in k)}",
                      "PROBE_DOOR_WORD" not in env and "OTHER_DOOR_WORD" not in env and DOOR not in json.dumps(env))
            ctx.check("the server's own environment is untouched", os.environ.get("PROBE_DOOR_WORD") == DOOR)
            with _Env(OLLAMA_HOST=mock.base_url):
                ref, _h, why = H.choose("ol:qwen3:30b@mine", home.path / ".halo")
                ctx.check(f"the key only in the shell, not in Halo's env file: no hand-out, with the reason; got {why!r}",
                          not ref and KEY_NOT_IN_FILE in why and DOOR not in why)
                got = H.models(home.path / ".halo")
                ctx.check(f"halo_models leaves the host out and says why, got {got.get('left_out')}",
                          {"host": "mine", "why": KEY_NOT_IN_FILE} in (got.get("left_out") or []))
                _door_file(home.path)
                ref, _h, why = H.choose("ol:qwen3:30b@mine", home.path / ".halo")
                ctx.check(f"the key in Halo's env file: the host qualifies again ({why!r})", bool(ref) and not why)
                ctx.check("and the worker's environment still carries no key",
                          DOOR not in json.dumps(worker_env(os.environ)))
        finally:
            mock.stop()


# ---- 3.6.0.38 C3 (P4): one line from the Steward in a finished hand-out's result ----------------------------------------
NOTE_HEAD = "Halo's rules, no model: of this job's "
LATE_LINE = (" With the Steward's job on and a cut prompt, a reply that hit its budget or a CPU spill in its calls, "
             "server.steward_note: one line of Halo's rules on those calls, and what the Steward's model said when it "
             "was asked (a later read has a line that came late).")


def _steward_on(home: Path, gpu, box, steward=STEWARD_REF, job=True, **entry) -> None:
    """gpu-box (the default) and steward-box (`entry` added to its ollama.hosts entry), hand-outs on, the Steward's job
    switched `job` (None: never set), its model `steward` (None: not set)."""
    hosts = [{"name": "gpu-box", "url": gpu.base_url, "default": True}, {"name": "steward-box", "url": box.base_url, **entry}]
    cfg = {**({"job": job} if job is not None else {}), **({"model": steward} if steward is not None else {})}
    _write_config(home, guest={"hand_out": "local"}, ollama={"hosts": hosts, "steward": cfg})


def _loaded(mock, *models) -> None:
    from tests.helpers.mock_ollama import partial_offload_ps_entry
    mock.ps_response = {"models": [partial_offload_ps_entry(m, size=2 ** 30, size_vram=2 ** 30, context_length=4096)
                                   for m in models]}


def _row(mock, name: str = "gpu-box", **kw) -> dict:
    """One traffic record of a call to `mock` (the shape a worker writes), a second old."""
    from tests.helpers.steward_seed import line
    return line(**{"host": {"name": name, "url": mock.base_url}, "model": "qwen3:30b", "ago": 1, **kw})


def _ended(home: Path, rows=(), *, caller, jobs=None, model: str = "ol:qwen3:30b@gpu-box", before=None,
           args=None, text: str = "hi"):
    """A hand-out job made by hand on gpu-box (no worker; its task from `args`, its answer `text`), `rows` (each:
    session id -> a traffic record) written to the traffic records, `before(jobs, job)`, then the job's end path run
    in this thread: (the job, its HandOuts)."""
    from halo_harness.guest import hand_out as H
    from halo_harness.ollama_steward.ledger import append_lines
    project = home / "proj"
    project.mkdir(exist_ok=True)
    jobs = jobs or _hand_outs(home, project)
    jobs.steward_caller = caller
    task, _why = H.task_of(args or {"goal": "Say hi", "mode": "none"})
    job = H.Job(jobs, task, model, "ollama:gpu-box", {})
    job.result = {"type": "result", "result": text, "subtype": "success"}
    with jobs._lock:  # noqa: SLF001 (the job table, as start() holds it)
        jobs.jobs[job.id] = job
    append_lines(home / ".halo", [r(job.session_id) for r in rows])
    if before is not None:
        before(jobs, job)
    job._end()  # noqa: SLF001 (the end path, with no worker)
    return job, jobs


def _note(job) -> str:
    return str((job.server or {}).get("steward_note") or "")


def _line_thread(job):
    import threading
    return next((t for t in threading.enumerate() if t.name == f"halo-steward-line-{job.id[:8]}"), None)


@test
def test_a_hand_outs_reply_that_hit_its_budget_gives_one_line_of_halos_rules_in_its_result(ctx: Ctx):
    """3.6.0.38 C3 (P4, rulings 1 to 3, 9, 10): with `ollama.steward.job` on and no Steward model, a hand-out whose reply
    hit its budget (the real worker's own call against the stand-in, done_reason length) ends with
    `server.steward_note`: Halo's rules on this job's calls, the event in the post-mortem's words, and why the
    Steward's model was not asked. The description of halo_job_result says it in one sentence, within 600 characters."""
    from halo_harness.guest import tools
    cut = [{"message": {"role": "assistant", "content": "half an ans"}, "done": True, "done_reason": "length",
            "prompt_eval_count": "real", "eval_count": 6}]
    with _Home() as home:
        mock = _mock(cut)
        try:
            def on(_jobs):
                _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}],
                                                 "steward": {"job": True, "model": "none"}})
            job, why, _m = _run_job(home.path, {"goal": "Say hi", "mode": "none"}, mock=mock, setup=on)
            server = (job.packet().get("server") if job is not None else None) or {}
            note = str(server.get("steward_note") or "")
            ctx.check(f"started ({why!r}); server.steward_note: the rules' head, the cut reply in the post-mortem's words, "
                      f"why the model was not asked, at most 300 characters; got {server}",
                      job is not None and note.startswith(NOTE_HEAD) and "the reply hit its budget in " in note
                      and note.endswith("The Steward's model was not asked: no Steward model is set.") and len(note) <= 300)
            ctx.check(f"the rest of server is as before: {sorted(server)}",
                      {"window", "model_was"} <= set(server) and set(server) <= {"window", "model_was", "steward_note"})
        finally:
            mock.stop()
    desc = next(t for t in tools.tool_list() if t["name"] == "halo_job_result")["description"]
    ctx.check(f"halo_job_result's description holds the sentence, at most 600 characters ({len(desc)})",
              LATE_LINE in desc and len(desc) <= 600 and desc.endswith(" It changes nothing."))


@test
def test_the_stewards_line_comes_only_with_its_job_on_and_an_event_in_the_jobs_own_turn_calls(ctx: Ctx):
    """3.6.0.38 C3 (P4, rulings 1 to 4): the job unset or off: no `steward_note` key; on with no event: no key; a
    worker's own small or compaction call that ended at its limit is not a cut reply, another session's cut is not this
    job's: no key; the server closing: no key. On: a cut prompt (trimmed, or prompt-trimmed in log_events), a reply that
    hit its budget (reply-cut in log_events) and a CPU spill (cpu-spill in log_events) each give the line, in the
    post-mortem's words. The rules' part writes nothing (no steward.jsonl, no file under the Steward's folder changes)."""
    with _Home() as home:
        state = home.path / ".halo"
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        called = []

        def rec(*a, **k):
            called.append(a)
            return {"text": "a line"}

        def files(_jobs=None, _job=None):
            seen.clear()
            seen.update({p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in (state / "ollama").rglob("*")})
        seen: dict = {}
        try:
            cut = (lambda sid: _row(gpu, session=sid, done_reason="length"),)
            for job_on in (None, False):
                _steward_on(home.path, gpu, box, steward="none", job=job_on)
                job, _j = _ended(home.path, cut, caller=rec)
                ctx.check(f"the job {'unset' if job_on is None else 'off'}: no steward_note, got {job.server}",
                          job.server is not None and "steward_note" not in job.server)
            _steward_on(home.path, gpu, box, steward="none")
            for what, rows in (("no event", (lambda sid: _row(gpu, session=sid),)),
                               ("a small call at its limit", (lambda sid: _row(gpu, session=sid, kind="small",
                                                                               done_reason="length"),)),
                               ("a compaction call at its limit", (lambda sid: _row(gpu, session=sid, kind="compaction",
                                                                                    done_reason="length"),)),
                               ("another session's cut", (lambda sid: _row(gpu, session="another", done_reason="length"),))):
                job, _j = _ended(home.path, rows, caller=rec)
                ctx.check(f"on, {what}: no steward_note, got {job.server}",
                          job.server is not None and "steward_note" not in job.server)
            job, _j = _ended(home.path, cut, caller=rec, before=lambda jobs, _job: setattr(jobs, "_closing", True))
            ctx.check(f"the server closing: no steward_note, got {job.server}", "steward_note" not in (job.server or {}))
            for what, kw, said in (("trimmed", {"trimmed": True}, "the prompt was cut in 1"),
                                   ("prompt-trimmed in the log", {"log_events": ["prompt-trimmed"]}, "the prompt was cut in 1"),
                                   ("reply-cut in the log", {"log_events": ["reply-cut"]}, "the reply hit its budget in 1"),
                                   ("cpu-spill in the log", {"log_events": ["cpu-spill"]},
                                    "the server log showed a CPU spill in 1")):
                job, _j = _ended(home.path, (lambda sid, kw=kw: _row(gpu, session=sid, **kw),), caller=rec, before=files)
                note = _note(job)
                after = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in (state / "ollama").rglob("*")}
                ctx.check(f"{what}: the line names it ({said!r}) and why the model was not asked, got {note!r}",
                          note.startswith(f"{NOTE_HEAD}1 call, {said}; ")
                          and note.endswith("The Steward's model was not asked: no Steward model is set."))
                ctx.check(f"{what}: nothing under the Steward's folder changed, {sorted(seen)} -> {sorted(after)}",
                          after == seen and not (state / "ollama" / "steward.jsonl").exists())
            ctx.check(f"no model was asked, got {called}", called == [])
        finally:
            gpu.stop()
            box.stop()


@test
def test_the_stewards_model_is_asked_on_this_jobs_rows_alone_and_its_proposals_change_nothing(ctx: Ctx):
    """3.6.0.38 C3 (P4, rulings 4 to 6, 9): the Steward's model on this job's machine and loaded there now: the caller is
    called ONCE, with the Steward's existing guide as its system text and the existing context format over this job's
    rows alone, mode off (a row of another session on gpu-box, one of another host and a server event are in the
    records: none of them is in its text); its first line ends the note, said as what that model said; the proposals
    block in its answer changes nothing (agent_proposals.land never called, no steward.jsonl, config.json the same).
    On another machine (same_machine replaced for the pair) it is asked though not loaded, with no loaded-list read."""
    from halo_harness.ollama_steward import agent_prompt, agent_proposals, hand_out_note as N
    from halo_harness.ollama_steward.server_events import record_events
    from halo_harness.peers import ollama_share
    from tests.helpers.steward_seed import event
    calls, landed = [], []
    real = (agent_proposals.land, ollama_share.same_machine)
    answer = ("The 30B on gpu-box ran out of reply room.\nRaise its reply budget.\n```proposals\n"
              '[{"key": "gpu-box|qwen3:30b", "field": "num_predict", "to": 4096, "why": "cut"}]\n```')

    def rec(model, system, user, **kw):
        calls.append((model, system, user, kw))
        return {"text": answer, "local": True}
    with _Home() as home:
        state = home.path / ".halo"
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        try:
            agent_proposals.land = lambda *a, **k: landed.append(a) or []
            _steward_on(home.path, gpu, box)
            _loaded(box, "small-model:4b")
            record_events(state, [event("cpu-spill", model="qwen3:30b", ago=1)], host="gpu-box")
            cfg = (state / "config.json").read_text(encoding="utf-8")
            rows = (lambda sid: _row(gpu, session=sid, done_reason="length"),
                    lambda sid: _row(gpu, session="another", model="elsewhere:1b", done_reason="length"),
                    lambda sid: _row(box, name="steward-box", session="far", model="far-model:2b", trimmed=True))
            job, _j = _ended(home.path, rows, caller=rec)
            note = _note(job)
            model, system, user, kw = calls[0] if len(calls) == 1 else (None, "", "", {})
            ctx.check(f"asked once, the Steward's model, its guide, the time limit: {[(c[0], c[3]) for c in calls]}",
                      len(calls) == 1 and model == STEWARD_REF and system == agent_prompt.guide()
                      and kw.get("timeout_s") == N.STEWARD_NOTE_S == 60 and Path(kw.get("state_dir")) == state)
            ctx.check(f"the existing context format, mode off, this job's rows alone: {user!r}",
                      user.startswith("Mode: off (auto applies changes") and "'gpu-box': no card read" in user
                      and "qwen3:30b" in user and "elsewhere:1b" not in user and "far-model:2b" not in user
                      and "steward-box" not in user and "The last 0 server events:" in user)
            ctx.check(f"the note ends with what that model said, its first line: {note!r}",
                      note.startswith(NOTE_HEAD) and len(note) <= 300
                      and note.endswith(f"The Steward's model {STEWARD_REF} said: The 30B on gpu-box ran out of reply room."))
            ctx.check(f"its proposals changed nothing: land {landed}, no steward.jsonl, config.json the same",
                      landed == [] and not (state / "ollama" / "steward.jsonl").exists()
                      and (state / "config.json").read_text(encoding="utf-8") == cfg)
            ctx.check("the end waited for the line: no line thread is left", _line_thread(job) is None)
            calls.clear()
            _loaded(box)
            ollama_share.same_machine = lambda a, b: False
            reads = len([r for r in box.requests if r.get("path") == "/api/ps"])
            job, _j = _ended(home.path, rows[:1], caller=rec)
            ctx.check(f"another machine, not loaded: asked, with no read of its loaded list: {_note(job)!r}",
                      len(calls) == 1 and _note(job).endswith(f"{STEWARD_REF} said: The 30B on gpu-box ran out of reply room.")
                      and len([r for r in box.requests if r.get("path") == "/api/ps"]) == reads)
        finally:
            agent_proposals.land, ollama_share.same_machine = real
            gpu.stop()
            box.stop()


@test
def test_each_reason_the_stewards_model_is_not_asked_is_said_and_it_is_never_called(ctx: Ctx):
    """3.6.0.38 C3 (P4, ruling 5): (a) no Steward model (none, or nothing set); (b) an hf: ref, a cloud ref, and an ol:
    ref on a host with a key he did not mark; (c) another hand-out running on its machine; (d) on this job's machine
    and not loaded there, or its loaded list not read; (e) this server answering for another job. The caller is never
    called; the note ends with the reason. A host shielded with `hand_out: false` still serves the Steward: asked."""
    from halo_harness.guest import hand_out as H
    called = []

    def rec(*a, **k):
        called.append(a)
        return {"text": "Asked."}
    with _Home() as home:
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        cut = (lambda sid: _row(gpu, session=sid, done_reason="length"),)
        other = None
        try:
            _loaded(box, "small-model:4b")
            for what, steward, entry, why in (
                    ("none", "none", {}, "no Steward model is set"), ("nothing set", None, {}, "no Steward model is set"),
                    ("an hf: ref", "hf:local/tiny", {}, "it is not a local Ollama model"),
                    ("a cloud ref", "or:qwen/qwen3-coder", {}, "it is not a local Ollama model"),
                    ("a keyed host he did not mark", STEWARD_REF, {"api_key": "k-example"}, "it is not a local Ollama model")):
                _steward_on(home.path, gpu, box, steward=steward, **entry)
                job, _j = _ended(home.path, cut, caller=rec)
                ctx.check(f"(a/b) {what}: not asked, said why, got {_note(job)!r}",
                          _note(job).startswith(NOTE_HEAD) and _note(job).endswith(f"The Steward's model was not asked: {why}."))
            _steward_on(home.path, gpu, box, hand_out=False)
            job, _j = _ended(home.path, cut, caller=rec)
            ctx.check(f"a host shielded with hand_out: false still serves the Steward: asked, got {_note(job)!r}",
                      len(called) == 1 and _note(job).endswith(f"{STEWARD_REF} said: Asked."))
            called.clear()
            _steward_on(home.path, gpu, box)

            def running(jobs, _job):
                nonlocal other
                task, _w = H.task_of({"goal": "Other", "mode": "none"})
                other = H.Job(jobs, task, STEWARD_REF, "ollama:steward-box", {})
                jobs.jobs[other.id] = other
            job, _j = _ended(home.path, cut, caller=rec, before=running)
            other.done.set()
            ctx.check(f"(c) a hand-out running on its machine: not asked, got {_note(job)!r}",
                      _note(job).endswith("The Steward's model was not asked: a hand-out is running on its machine."))
            for what, ps, why in (("not loaded", {"models": []}, "it is not loaded and shares this job's machine"),
                                  ("its loaded list not read", {"error": "no"},
                                   "whether it is loaded is not known and it shares this job's machine")):
                box.ps_response = ps
                job, _j = _ended(home.path, cut, caller=rec)
                ctx.check(f"(d) on this job's machine, {what}: not asked, got {_note(job)!r}",
                          _note(job).endswith(f"The Steward's model was not asked: {why}."))
            _loaded(box, "small-model:4b")
            job, _j = _ended(home.path, cut, caller=rec, before=lambda jobs, _job: setattr(jobs, "_noting", object()))
            ctx.check(f"(e) answering for another job: not asked, got {_note(job)!r}",
                      _note(job).endswith("The Steward's model was not asked: it is answering for another job."))
            ctx.check(f"the caller was never called in a to e, got {called}", called == [])
        finally:
            if other is not None:
                other.done.set()
            gpu.stop()
            box.stop()


@test
def test_a_late_steward_line_comes_in_a_new_server_dict_and_close_does_not_wait_for_it(ctx: Ctx):
    """3.6.0.38 C3 (P4, rulings 8, 9): a slow caller: the end path returns within its wait (shrunk here), the packet says
    the model is asked, and once the caller answers the packet has its line in a NEW server dict (the old one is not
    changed); HandOuts.close() during the wait returns at once (the wait is long here, close's own bound 8 s); a caller
    that raises (its words name no address) and one that answers nothing: "gave no line (...)"; a 2,000-character
    answer: the note stays within STEWARD_NOTE_CHARS, the model's words cut first, with " ..."."""
    import threading
    import time
    from halo_harness.guest import hand_out as H
    from halo_harness.ollama_steward import hand_out_note as N
    real_wait = H.STEWARD_NOTE_WAIT_S
    gate, entered = threading.Event(), threading.Event()

    def slow(*a, **k):
        entered.set()
        gate.wait(60)
        return {"text": "Late but here."}
    with _Home() as home:
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        cut = (lambda sid: _row(gpu, session=sid, done_reason="length"),)
        try:
            _steward_on(home.path, gpu, box)
            _loaded(box, "small-model:4b")
            H.STEWARD_NOTE_WAIT_S = 0.5
            t0 = time.monotonic()
            job, _j = _ended(home.path, cut, caller=slow)
            took, first = time.monotonic() - t0, job.server
            ctx.check(f"the end returned within its wait ({took:.1f} s), the packet says it is asked: {_note(job)!r}",
                      took < 5.0 and job.done.is_set() and not gate.is_set()
                      and job.packet()["server"]["steward_note"].endswith(
                          f"The Steward's model {STEWARD_REF} is asked: a later halo_job_result has its line."))
            gate.set()
            t = _line_thread(job)
            if t is not None:
                t.join(30)
            ctx.check(f"later: the line, in a new dict, the old one unchanged: {_note(job)!r}",
                      job.server is not first and _note(job).endswith(f"{STEWARD_REF} said: Late but here.")
                      and first["steward_note"].endswith("is asked: a later halo_job_result has its line."))
            H.STEWARD_NOTE_WAIT_S = 60.0
            gate.clear()
            entered.clear()
            project = home.path / "proj"
            project.mkdir(exist_ok=True)
            jobs, out = _hand_outs(home.path, project), []
            ender = threading.Thread(target=lambda: out.append(_ended(home.path, cut, caller=slow, jobs=jobs)), daemon=True)
            ender.start()
            asked = entered.wait(30)
            t0 = time.monotonic()
            jobs.close()
            took = time.monotonic() - t0
            ender.join(10)
            job = out[0][0] if out else None
            ctx.check(f"close() during the wait returns at once ({took:.1f} s), the job ended, the packet says asked",
                      asked and took < 3.0 and job is not None and job.done.is_set() and "is asked" in _note(job))
            gate.set()
            if job is not None and _line_thread(job) is not None:
                _line_thread(job).join(30)
            H.STEWARD_NOTE_WAIT_S = 8.0
            for what, caller, tail in (
                    ("a caller that raises", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no answer from 127.0.0.1:9")),
                     f"The Steward's model {STEWARD_REF} gave no line (RuntimeError)."),
                    ("a caller that answers nothing", lambda *a, **k: {"text": "```proposals\n[]\n```"},
                     f"The Steward's model {STEWARD_REF} gave no line (the answer held no line).")):
                job, _j = _ended(home.path, cut, caller=caller)
                ctx.check(f"{what}: {_note(job)!r}", _note(job).endswith(tail) and "127.0.0.1" not in _note(job))
            real_limit = N.STEWARD_NOTE_S
            try:  # the join's review: a call the time limit stopped comes back with no text and no error
                N.STEWARD_NOTE_S = 0.2
                job, _j = _ended(home.path, cut, caller=lambda *a, **k: time.sleep(0.4) or {"text": ""})
            finally:
                N.STEWARD_NOTE_S = real_limit
            ctx.check(f"nothing back once the call's time limit has passed: the line does not say an answer came: {_note(job)!r}",
                      real_limit == 60.0 and _note(job).endswith(
                          f"The Steward's model {STEWARD_REF} gave no line (no answer came within its 0.2 seconds, or "
                          "the answer held no line)."))
            job, _j = _ended(home.path, cut, caller=lambda *a, **k: {"text": "word " * 400})
            note = _note(job)
            ctx.check(f"a 2,000-character answer: at most {N.STEWARD_NOTE_CHARS} characters, its words cut: {note!r}",
                      N.STEWARD_NOTE_CHARS == 300 and len(note) <= 300 and note.startswith(NOTE_HEAD)
                      and f"{STEWARD_REF} said: word word" in note and note.endswith(" ..."))
        finally:
            H.STEWARD_NOTE_WAIT_S = real_wait
            gate.set()
            gpu.stop()
            box.stop()


@test
def test_while_the_stewards_line_is_awaited_a_done_job_answers_its_checks_and_says_the_line_is_coming(ctx: Ctx):
    """After the review of 3.6.0.38 C3 (B1): halo_job says done once the end path has set the job's final state, and the
    end then waits up to STEWARD_NOTE_WAIT_S for the Steward's line. A client on wait false that reads halo_job_result
    in that wait gets the answers to its checks (the ones it gets after the end) and the "is asked" line, said as the
    model is asked, so it knows a later read has the line. On the job's machine and not loaded there, "is asked" is
    never said (the model is not asked). Wrong builds caught: acceptance [] until `done`; "is asked" said only after
    the wait; "is asked" said before the one read of the loaded list decides."""
    import threading
    from halo_harness.guest import hand_out as H
    real_wait, real_say = H.STEWARD_NOTE_WAIT_S, H.Job._say
    gate, entered, seen, notes = threading.Event(), threading.Event(), [], []
    task = {"goal": "What is six times seven?", "mode": "none", "acceptance": ["gives a number"]}
    text = 'The answer is 42.\n{"acceptance": [{"n": 1, "met": "yes", "why": "it says 42"}]}'
    answered = [{"check": "gives a number", "answer": "yes: it says 42"}]
    asked = f"The Steward's model {STEWARD_REF} is asked: a later halo_job_result has its line."

    def slow(*a, **k):
        entered.set()
        gate.wait(60)
        return {"text": "Late but here."}

    def say(self, line, *, final):
        real_say(self, line, final=final)
        notes.append(str((self.server or {}).get("steward_note") or ""))
    with _Home() as home:
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        cut = (lambda sid: _row(gpu, session=sid, done_reason="length"),)
        ender = None
        try:
            _steward_on(home.path, gpu, box)
            _loaded(box, "small-model:4b")
            H.STEWARD_NOTE_WAIT_S = 60.0
            ender = threading.Thread(target=lambda: _ended(home.path, cut, caller=slow, args=task, text=text,
                                                           before=lambda _jobs, job: seen.append(job)), daemon=True)
            ender.start()
            ctx.check("the Steward's model is being asked", entered.wait(30) and len(seen) == 1)
            job = seen[0] if seen else None
            brief, packet = (job.brief(), job.packet()) if job is not None else ({}, {})
            ctx.check(f"in the wait: halo_job says done, the end has not finished: {brief.get('state')}",
                      brief.get("state") == "done" and job is not None and not job.done.is_set())
            ctx.check(f"in the wait: the checks answered as after the end, got {packet.get('acceptance')}",
                      packet.get("acceptance") == answered)
            ctx.check(f"in the wait: the line says the model is asked, got {packet.get('server')}",
                      (packet.get("server") or {}).get("steward_note", "").endswith(asked))
            gate.set()
            ender.join(30)
            line = _line_thread(job) if job is not None else None
            if line is not None:
                line.join(30)
            after = job.packet() if job is not None else {}
            ctx.check(f"after the end: the same answers and the model's line, got {after.get('server')}",
                      after.get("acceptance") == answered
                      and (after.get("server") or {}).get("steward_note", "").endswith(f"{STEWARD_REF} said: Late but here."))
            H.Job._say = say
            box.ps_response = {"models": []}
            job, _j = _ended(home.path, cut, caller=slow)
            ctx.check(f"on its machine, not loaded: 'is asked' never said, got {notes}",
                      bool(notes) and not any("is asked" in n for n in notes)
                      and notes[-1].endswith("The Steward's model was not asked: it is not loaded and shares this job's machine."))
        finally:
            H.STEWARD_NOTE_WAIT_S, H.Job._say = real_wait, real_say
            gate.set()
            if ender is not None:
                ender.join(30)
            gpu.stop()
            box.stop()


def _steward_machine_word_faults(root: Path) -> list:
    """After the review of 3.6.0.38 C3 (B2): each place that says when a hand-out's line asks the Steward's model tells
    "one machine" as peers.ollama_share.same_machine does, by the addresses, and none promises "another machine" or
    "the hand-out's own machine" (a second address of one machine is not recognised)."""
    from halo_harness.settings_catalog_rows_b import ROWS

    def flat(name: str) -> str:
        return " ".join((root / "docs" / name).read_text(encoding="utf-8").split())
    guest, steward = flat("GUEST.md"), flat("MODELS-ollama-steward.md")
    config = (root / "docs" / "CONFIG.md").read_text(encoding="utf-8").splitlines()
    at = guest.find("**The Steward's line**")
    places = {"GUEST.md 'The Steward's line'": guest[at:guest.find("no result carries it", at)] if at >= 0 else "",
              "CONFIG.md ollama.steward.watch": next((r for r in config if r.startswith("| `ollama.steward.watch` |")), ""),
              "MODELS-ollama-steward.md, the job": steward[steward.find("3.6.0.38: with the job on"):steward.find("nothing applied.")],
              "Settings' ollama.steward.watch": next((r.help for r in ROWS if r.key == "ollama.steward.watch"), "")}
    out = []
    for where, text in places.items():
        wrong = [w for w in ("another machine", "own machine", "hand-out's machine", "runs on its machine") if w in text]
        if not text or wrong or "one machine by their addresses" not in text:
            out.append(f"{where}: {wrong or 'no word of the addresses'}")
    return out


@test
def test_the_words_of_when_the_stewards_model_is_asked_tell_one_machine_by_the_addresses(ctx: Ctx):
    """After the review of 3.6.0.38 C3 (B2): same_machine says only whether two addresses are one machine's; a second
    address of one machine (a name and its address, WSL, a container) is taken for another. So Settings, CONFIG.md,
    GUEST.md and MODELS-ollama-steward.md say "one machine by their addresses", never "another machine" or "the
    hand-out's own machine"."""
    faults = _steward_machine_word_faults(REPO)
    ctx.check(f"each place tells one machine by the addresses, got {faults}", not faults)


@test
def test_the_shields_why_and_each_rules_clause_of_the_stewards_line_are_pinned_word_for_word(ctx: Ctx):
    """After the review of 3.6.0.38 C3 (B3): model-facing texts held word for word, not by their constants: the why of
    an entry that says hand_out: false; the clause when no rule names a cause; ruling 4, a rules' pass that raises
    (in gather: the events still named, no cause known, the model not asked; in run_rules: the same clause, and the
    gate goes on); a line thread that cannot start (the model not asked, its slot given back)."""
    import threading
    from halo_harness import model as M
    from halo_harness.guest import hand_out as H
    from halo_harness.ollama_steward import rules
    ctx.check(f"the shield's why, word for word: {H.HAND_OUT_OFF!r}",
              H.HAND_OUT_OFF == M.HAND_OUT_OFF == "its entry says hand_out: false")
    real = (rules.gather, rules.run_rules, H.threading)
    head = "Halo's rules, no model: of this job's 1 call, the reply hit its budget in 1; "
    failed = "no cause is known (the rules' pass failed: RuntimeError). The Steward's model was not asked: "
    called = []

    def rec(*a, **k):
        called.append(a)
        return {"text": "Asked."}

    def boom(*a, **k):
        raise RuntimeError("no pass")

    class NoThread:
        def __init__(self, *a, **k):
            pass

        def start(self):
            raise RuntimeError("can't start new thread")

    class Threads:  # hand_out's threading, with a Thread that cannot start
        Thread = NoThread

        def __getattr__(self, name):
            return getattr(threading, name)
    with _Home() as home:
        gpu, box = _answering(**{"qwen3:30b": 8192}), _steward_box()
        cut = (lambda sid: _row(gpu, session=sid, done_reason="length"),)
        try:
            _loaded(box, "small-model:4b")
            _steward_on(home.path, gpu, box, steward="none")
            rules.run_rules = lambda _ctx: []
            job, _j = _ended(home.path, cut, caller=rec)
            ctx.check(f"no rule names a cause: {_note(job)!r}", _note(job) == head + "no rule named a cause. "
                      "The Steward's model was not asked: no Steward model is set.")
            rules.run_rules = boom
            job, _j = _ended(home.path, cut, caller=rec)
            ctx.check(f"run_rules raises: the events named, no cause known, the gate went on: {_note(job)!r}",
                      _note(job) == head + failed + "no Steward model is set.")
            _steward_on(home.path, gpu, box)  # the Steward's model set and loaded: the gate would let it be asked
            rules.run_rules, rules.gather = real[1], boom
            job, _j = _ended(home.path, cut, caller=rec)
            ctx.check(f"gather raises: the events named, no cause known, not asked: {_note(job)!r}",
                      _note(job) == head + failed + "the rules' pass failed." and called == [])
            rules.gather, rules.run_rules = real[0], (lambda _ctx: [])
            job, jobs = _ended(home.path, cut, caller=rec, before=lambda _jobs, _job: setattr(H, "threading", Threads()))
            H.threading = real[2]
            ctx.check(f"no line thread: not asked, said by the error's type, the slot given back: {_note(job)!r}",
                      _note(job) == head + "no rule named a cause. The Steward's model was not asked: RuntimeError."
                      and called == [] and jobs._noting is None)  # noqa: SLF001
        finally:
            rules.gather, rules.run_rules, H.threading = real
            gpu.stop()
            box.stop()


@test
def test_the_hand_out_notes_call_warms_no_pack_policy_and_another_caller_of_live_call_still_does(ctx: Ctx):
    """3.6.0.38 C3 (P4, ruling 7): the guest server starts no pack policy's process, so the Steward's call for a
    hand-out's note builds its session with no armed pack policy warmed (`policy_gate.warm` replaced by a recorder:
    never called), while another caller of `agent.live_call` warms as today (called once). Both answer from a
    loopback stand-in, and neither leaves its bare session's transcript in the home (the join's review)."""
    from halo_harness.agent import policy_gate
    from halo_harness.ollama_steward import agent, hand_out_note as N
    from tests.helpers.mock_ollama import MockUpstream
    from tests.helpers.ollama_turns import _Script
    warmed, real = [], policy_gate.warm
    with _Home() as home:
        mock = MockUpstream(scenarios={"small-model:4b": _Script([_said("One line.")])}).start()
        try:
            with _Env(OLLAMA_HOST=mock.base_url, HALO_NO_UPDATER="1", BRIDGE_TEST_NO_BACKGROUND_NET="1"):
                _write_config(home.path, ollama={"hosts": [{"name": "steward-box", "url": mock.base_url, "default": True}]})
                policy_gate.warm = lambda cwd: warmed.append(str(cwd)) or 0
                got = N.live(STEWARD_REF, "Write one line.", "Say one line.", state_dir=home.path / ".halo")
                ctx.check(f"the hand-out note's call: answered, no policy warmed: {got.get('text')!r} {warmed}",
                          "One line." in str(got.get("text")) and warmed == [])

                def kept() -> list:
                    return sorted(str(f.relative_to(home.path)) for f in (home.path / ".halo" / "sessions").rglob("*.jsonl"))
                ctx.check(f"the join's review: the call's bare session leaves no transcript in the home: {kept()}", kept() == [])
                agent.live_call(STEWARD_REF, "Write one line.", "Say one line.", state_dir=home.path / ".halo", timeout_s=30)
                ctx.check(f"another caller of live_call warms as today: {warmed}", len(warmed) == 1)
                ctx.check(f"and leaves no transcript either: {kept()}", kept() == [])
        finally:
            policy_gate.warm = real
            mock.stop()


@test
def test_a_jobs_end_is_on_its_studio_row_before_halo_job_says_it(ctx: Ctx):
    """3.6.0.40 (seen once on the hosted Windows runner, in test_mcp_serve's end-to-end test): halo_job said "done"
    while the worker's row in Studio still said "running". The end path set the job's state first, then read the
    traffic records and removed the worker's folder and session, and only then wrote the row: on a slow disk a client
    saw both. Now the row takes the end first. The traffic read is held here, and what halo_job and the row say is
    taken at that moment."""
    with _Home() as home:
        feed, _seen, _ = _feed()
        project = home.path / "proj"
        project.mkdir(exist_ok=True)
        jobs = _hand_outs(home.path, project, tree=feed.tree)
        at_read: dict = {}

        def before(_jobs, job):
            jobs._row(job)  # noqa: SLF001 (its row in Studio's tree, as start() adds it)

            def held() -> list:
                at_read.update(job=job.brief()["state"], row=(feed.tree.row(job.aid) or {}).get("state"))
                return []
            job.own_calls = held
        job, _j = _ended(home.path, caller=lambda *a, **k: {"text": ""}, jobs=jobs, before=before)
        ctx.check(f"while the end path reads the traffic records, Studio's row says the end halo_job says; got {at_read}",
                  at_read == {"job": "done", "row": "done"})
        row = feed.tree.row(job.aid) or {}
        ctx.check(f"at the end: the job and its row done, the row's end time and last words set; got {job.state!r} "
                  f"{row.get('state')!r} {row.get('ended')!r} {row.get('last_text')!r}",
                  job.state == "done" and row.get("state") == "done" and bool(row.get("ended"))
                  and row.get("last_text") == "hi")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="guest"))
