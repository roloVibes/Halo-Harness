"""tests.test_sessions_api_prompt -- Halo 3.3.11.0 R1: Studio's routes for the Prompt panel
(studio/sessions_api.py, studio/sessions_prompt_api.py) over a live control socket (the remote tests' fake
session behind the real Controller, opened through `runtime.start_for_controller`).

1. GET sessions/<sid>/slash: the builtins table (name, group, help, args) and the project's own commands;
2. a slash command's output comes back as its lines (`slash` joins COMMANDS); `tail` too;
3. `submit` from Studio carries origin {via: studio, by}; with `when_busy: refuse` while a turn runs it answers
   200 {busy: true, line} and the receipt is failed(busy); `queue` holds the turn (200) and a second `queue`
   answers 409 with the line; a bad when_busy is a 422;
4. GET sessions/<sid>/receipts lists the rows.
No model is called.
Run: python -m tests.test_sessions_api_prompt
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.session_rig import SessionRig, wait_for  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()


def _live(rig):
    from halo_harness.controller import Controller
    from halo_harness.remote import runtime
    from tests.helpers.fake_remote_session import FakeRegistry, FakeSession
    session = FakeSession()
    session.cwd = rig.cwd
    c = Controller(session=session, cwd=rig.cwd, registry=FakeRegistry()).start()
    rig.controllers.append(c)
    return session, c, runtime.start_for_controller(c)


def _req(rig, method: str, path: str, body=None):
    from halo_harness.studio.api import Request
    from halo_harness.studio.sessions_api import dispatch_sessions
    return dispatch_sessions(Request(owner=True, method=method, path=path, query={}, body=body or {}, cwd=rig.cwd, state_dir=rig.cwd))


@test
def test_the_slash_list_and_a_slash_commands_lines(ctx: Ctx):
    with SessionRig() as rig:
        (rig.cwd / ".claude" / "commands").mkdir(parents=True)
        (rig.cwd / ".claude" / "commands" / "pp-hello.md").write_text("---\ndescription: say hello to the panel\n"
                                                                      "argument-hint: <name>\n---\nSay hello to $ARGUMENTS\n", encoding="utf-8")
        session, controller, act = _live(rig)
        sid = act.session_id
        status, rows = _req(rig, "GET", f"sessions/{sid}/slash")
        names = {r["name"]: r for r in rows} if status == 200 else {}
        ctx.check(f"200 and the builtins, got {status} {len(names)}", status == 200 and {"cost", "help", "model", "effort"} <= set(names))
        ctx.check(f"each row has name, group, help, args, got {names.get('effort')}",
                  set(names.get("effort") or {}) >= {"name", "group", "help", "args"} and names["effort"]["args"] == "[level]")
        ctx.check(f"the project's own command is listed, got {names.get('pp-hello')}",
                  (names.get("pp-hello") or {}).get("help") == "say hello to the panel" and names["pp-hello"]["args"] == "<name>")
        ctx.check("an unknown session is a 404", _req(rig, "GET", "sessions/nobody/slash")[0] == 404)
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "slash", "line": "/cost --all"})
        ctx.check(f"a slash's output comes back as its lines, got {status} {body}", status == 200
                  and body["result"]["output"] == "ran /cost --all" and body["result"]["lines"] == ["ran /cost --all"])
        ctx.check("a slash with nothing to run is a 422", _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "slash", "line": "cost"})[0] == 422)
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "hello the panel"})
        ctx.check("a turn ran", status == 200 and wait_for(lambda: session.turn_count == 1 and not session.busy, 8))
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "tail", "n": 4})
        ctx.check(f"tail answers its Markdown, got {status}", status == 200 and "hello the panel" in body["result"]["markdown"])


@test
def test_refuse_and_queue_while_busy(ctx: Ctx):
    with SessionRig() as rig:
        session, controller, act = _live(rig)
        sid = act.session_id
        _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "please ask first"})
        ctx.check("the turn parks on its card", wait_for(lambda: "perm_1" in session._permission_waiters, 8))
        ctx.check("a bad when_busy is a 422", _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "x", "when_busy": "soon"})[0] == 422)
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "not yet", "when_busy": "refuse", "client_id": "pp-r1"})
        ctx.check(f"refuse: 200 busy with the line, got {status} {body}", status == 200 and body.get("busy") is True
                  and "queue" in body.get("line", "").lower() and body["receipt"]["state"] == "failed" and body["receipt"]["reason"] == "busy")
        ctx.check("refuse took nothing", session.steered == [])
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "after this one", "when_busy": "queue"})
        ctx.check(f"queue: 200, held, delivered, got {status} {body}", status == 200 and body["result"].get("queued") is True
                  and body["receipt"]["state"] == "delivered")
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "and another", "when_busy": "queue"})
        ctx.check(f"a second queue: 409 with the line, got {status} {body}", status == 409 and body.get("held") is True
                  and "already queued" in body.get("error", "") and body["receipt"]["reason"] == "held")
        _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "answer", "kind": "permission", "request_id": "perm_1", "action": "allow"})
        ctx.check("the held turn runs after the first", wait_for(lambda: session.turn_count == 2 and not session.busy, 8))
        rows = _req(rig, "GET", f"sessions/{sid}/receipts")[1]["receipts"]
        kinds = [(r["kind"], r["state"]) for r in rows]
        ctx.check(f"the receipts list every send, got {kinds}", kinds == [("prompt", "replied"), ("prompt", "failed"),
                  ("prompt", "replied"), ("prompt", "failed"), ("answer", "replied")])


@test
def test_halo_studio_session_prompt_names_the_prompt(ctx: Ctx):
    import contextlib
    import io
    from halo_harness.studio.launch import _query
    from halo_harness.studio.session_open import SectionTarget, cli_target
    with SessionRig() as rig:
        session, controller, act = _live(rig)
        sid = act.session_id
        t, note = cli_target(sid[:10], prompt=True)
        ctx.check(f"a prefix finds the session, the Prompt asked for, got {t} {note!r}", t.session == sid and t.prompt and not note)
        ctx.check(f"the URL asks for it, got {t.query()}", t.query() == f"?mode=session&session={sid}&prompt=1")
        ctx.check(f"so does the focus frame, got {t.focus()}", t.focus() == {"edit": "", "mode": "session", "session": sid, "prompt": True})
        ctx.check("the text rides through launch's query", _query("session", t.text) == t.query()
                  and SectionTarget.from_text(t.text) == t and _query("session", sid) == f"?mode=session&session={sid}")
        ctx.check(f"the one-line outcome names the flag, got {t.cli!r}", t.cli == f"halo studio --session {sid} --prompt")
        bare, _ = cli_target("", prompt=True)
        ctx.check("--prompt alone: the newest live session", bare.session == sid and bare.prompt)
        from halo_harness.studio.api import Request
        from halo_harness.studio.focus_api import post_focus
        status, body = post_focus(Request(owner=True, method="POST", path="focus", query={}, body=t.focus(), cwd=rig.cwd, state_dir=rig.cwd))
        ctx.check(f"POST focus keeps prompt, got {status} {body}", status == 200 and body.get("prompt") is True)
        from halo_harness.studio.server import cmd_studio
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.suppress(SystemExit):
            cmd_studio(["--help"])
        ctx.check("`halo studio --help` lists --prompt", "--prompt" in buf.getvalue())


def _bang_rig(rig):
    """3.6.0.12 BS: the live session, a tap on the Controller's events (what Studio's feed reads), a socket client,
    and a permission engine that allows `echo` and asks for anything else (the fake session has none of its own)."""
    from halo_harness.permissions import Decision
    from halo_harness.remote.client import ControlClient
    session, controller, act = _live(rig)
    session.permission_engine.decide = lambda name, inp, tool=None: Decision(
        "allow" if str((inp or {}).get("command", "")).startswith("echo") else "ask", "asks first")
    tapped: list = []
    controller.add_event_tap(tapped.append)
    rig.bang_sid = act.session_id  # Studio's route names the session by its id
    return session, controller, tapped, ControlClient(act.endpoint, act.server.token, timeout=10.0)


def _pair(tapped) -> tuple:
    return ([e.data.get("id") for e in tapped if e.kind == "tool_use_start"],
            [e.data.get("id") for e in tapped if e.kind == "tool_result"])


@test
def test_a_bang_line_through_the_slash_door_runs_as_in_the_terminal(ctx: Ctx):
    with SessionRig() as rig:
        session, controller, tapped, client = _bang_rig(rig)
        try:
            reply = client.call("slash", line="!echo hi-from-the-door")
            result = reply.get("result") or {}
            ctx.check(f"slash with a ! line answers ran with the output, got {reply}", reply.get("ok") is True
                      and result.get("state") == "ran" and "hi-from-the-door" in str(result.get("output"))
                      and result.get("ran") is True and str(result.get("id", "")).startswith("inline_"))
            ctx.check(f"it started NO turn, got {session.turn_count}", session.turn_count == 0)
            ctx.check("the tap carries one tool_use_start / tool_result pair",
                      wait_for(lambda: _pair(tapped)[1] == [result.get("id")], 5) and _pair(tapped)[0] == [result.get("id")])
            reply = client.call("slash", name="!echo", args="named-door")
            result = reply.get("result") or {}
            ctx.check(f"a `name` that starts with ! takes the same path, got {reply}",
                      result.get("state") == "ran" and "named-door" in str(result.get("output")))
        finally:
            client.close()


@test
def test_a_bang_ask_over_the_socket_runs_after_an_allow(ctx: Ctx):
    with SessionRig() as rig:
        session, controller, tapped, client = _bang_rig(rig)
        try:
            reply = client.call("slash", line="!touch made-by-the-door.txt")
            result = reply.get("result") or {}
            ctx.check(f"an asking ! answers asked, got {reply}", result.get("state") == "asked" and result.get("id"))
            asks = [e.data for e in tapped if e.kind == "permission_request"]
            ctx.check(f"a permission_request is on the tap, got {asks}", len(asks) == 1 and asks[0].get("id") == result.get("id")
                      and asks[0].get("name") == "Bash" and asks[0].get("own") is False)
            ctx.check("nothing ran yet", not (rig.cwd / "made-by-the-door.txt").exists())
            reply = client.call("answer", kind="permission", request_id=result.get("id"), action="allow")
            ctx.check(f"the answer was taken, got {reply}", reply.get("ok") is True)
            ctx.check("the command RAN after the allow", wait_for(lambda: (rig.cwd / "made-by-the-door.txt").exists(), 8))
            ctx.check("its tool rows reach the tap", wait_for(lambda: len(_pair(tapped)[1]) == 1, 5))
            ctx.check(f"no turn, got {session.turn_count}", session.turn_count == 0)
        finally:
            client.close()


@test
def test_a_bang_line_through_studios_route_runs_with_no_turn_and_no_receipt(ctx: Ctx):
    """3.6.0.12 BS batch 2: Studio's Prompt box sends a one-line `!` through the slash door of ITS route."""
    with SessionRig() as rig:
        session, controller, tapped, client = _bang_rig(rig)
        client.close()
        sid = rig.bang_sid
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "slash", "line": "!echo hi-from-studio"})
        result = (body or {}).get("result") or {}
        ctx.check(f"200 with state ran and the output as lines, got {status} {body}", status == 200
                  and result.get("state") == "ran" and any("hi-from-studio" in ln for ln in result.get("lines") or []))
        ctx.check(f"no turn, got {session.turn_count}", session.turn_count == 0)
        ctx.check(f"no receipt row, got {body.get('receipt') if isinstance(body, dict) else body}",
                  isinstance(body, dict) and "receipt" not in body)
        ctx.check("the tap carries one tool_use_start / tool_result pair", wait_for(lambda: len(_pair(tapped)[1]) == 1, 5))
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "slash", "line": "!touch asked-by-studio.txt"})
        ctx.check(f"an asking ! answers asked, got {status} {body}", status == 200
                  and ((body or {}).get("result") or {}).get("state") == "asked")
        ctx.check("a bare word is still a 422", _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "slash", "line": "echo"})[0] == 422)


@test
def test_studios_stop_ends_a_running_bang_command(ctx: Ctx):
    """3.6.0.12 BS: Studio's Stop (the socket's `interrupt`) ends a `!` command that runs, as the terminal's Esc does."""
    with SessionRig() as rig:
        session, controller, tapped, client = _bang_rig(rig)
        try:
            reply = client.call("slash", line="!echo started; sleep 60")
            result = reply.get("result") or {}
            ctx.check(f"a long ! answers running, got {reply}", result.get("state") == "running" and result.get("id"))
            reply = client.call("interrupt", via="studio")
            ctx.check(f"the Stop was taken, got {reply}", reply.get("ok") is True)
            ctx.check("Stop ended the command: its tool_result came long before the sleep would end",
                      wait_for(lambda: _pair(tapped)[1] == [result.get("id")], 20))
            rows = [e.data for e in tapped if e.kind == "tool_result"]
            ctx.check(f"its row says it was stopped, got {rows}", bool(rows) and "[command aborted]" in str(rows[0].get("content")))
            # a Stop ends the commands running then: one started while the stopped one is still ending runs to its end
            first = (client.call("slash", line="!echo again; sleep 60").get("result") or {})
            client.call("interrupt", via="studio")
            after = (client.call("slash", line="!echo after-the-stop").get("result") or {})
            ctx.check(f"a ! right after a Stop is its own command: it ran, got {first.get('state')} then {after}",
                      after.get("state") == "ran" and "after-the-stop" in str(after.get("output"))
                      and "[command aborted]" not in str(after.get("output")))
        finally:
            client.close()


@test
def test_a_bang_line_on_a_print_run_says_it_needs_a_session(ctx: Ctx):
    from halo_harness.remote import protocol
    from halo_harness.remote.base import HandleError
    from halo_harness.remote.print_handle import PrintModeHandle
    from tests.helpers.fake_remote_session import FakeSession
    with SessionRig() as rig:
        handle = PrintModeHandle(FakeSession(), rig.cwd)
        said = ""
        try:
            protocol.run_cmd(handle, {"cmd": "slash", "line": "!echo hi"}, None)
        except HandleError as e:
            said = str(e)
        ctx.check(f"the sentence, got {said!r}", said == "a ! command needs a session in the terminal app or one Studio started")


def _rw_scenario(rig):
    """3.6.0.37 P12b's stand-in model: PROMPT-first makes made.txt "one"; PROMPT-second writes it "two" and makes
    new.txt; after its tool results each says "<word> done"."""
    import json
    from tests.helpers.mock_openai import _finish

    def step(handler, body):
        msgs = (body or {}).get("messages") or []
        asked = [i for i, m in enumerate(msgs) if m.get("role") == "user" and "PROMPT-" in json.dumps(m)]
        last = asked[-1] if asked else 0
        said = json.dumps(msgs[last])
        word = "second" if "PROMPT-second" in said else ("third" if "PROMPT-third" in said else "first")
        start = [{"choices": [{"index": 0, "delta": {"role": "assistant"}}]}]
        if any(m.get("role") == "tool" for m in msgs[last:]):
            _finish(handler, start + [{"choices": [{"index": 0, "delta": {"content": f"{word} done"}}]},
                                      {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}])
            return
        writes = [(str(rig.cwd / "made.txt"), "one\n")] if word == "first" else \
            [(str(rig.cwd / "other.txt"), "other\n")] if word == "third" else \
            [(str(rig.cwd / "made.txt"), "two\n"), (str(rig.cwd / "new.txt"), "made\n")]
        calls = [{"index": i, "id": f"call_{word}_{i}", "type": "function", "function": {
            "name": "Write", "arguments": json.dumps({"file_path": p, "content": c})}} for i, (p, c) in enumerate(writes)]
        _finish(handler, start + [{"choices": [{"index": 0, "delta": {"tool_calls": calls}}]},
                                  {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}])
    from tests.helpers.mock_openai import SCENARIOS
    SCENARIOS["pp-rewind"] = step
    rig.scenarios.append("pp-rewind")
    return "or:mock/pp-rewind"


def _rw_live(rig, *, socket: bool = True, model: str = ""):
    """A real Session (bypass: its Writes run) behind the real Controller, drained the way a session Studio started
    is drained (headless_session.drain on its own thread), its control socket open."""
    import threading
    from halo_harness import headless_session
    from halo_harness.remote import runtime
    session = rig.session(model or _rw_scenario(rig))
    session.permission_engine.mode = "bypassPermissions"
    controller = rig.controller(session)
    done = threading.Event()
    drainer = threading.Thread(target=headless_session.drain, args=(controller, done), daemon=True)
    drainer.start()
    rig.controllers.insert(0, type("Stop", (), {"quit": lambda _s: (done.set(), drainer.join(5))})())
    act = runtime.start_for_controller(controller) if socket else None
    return session, controller, act


def _prompt_seqs(session) -> list:
    return [n["seq"] for n in session.log.nodes() if n.get("type") == "user" and n.get("kind") is None]


def _turn_over(session, n: int, timeout: float = 20.0) -> bool:
    """Turn `n` ran to its END: the session is not busy and its log holds that turn's timeline node, the last thing
    `Session.turn` writes. `turn_count == n and not busy` is not that: the count rises at the turn's START, a config
    read before `busy` is set (agent/loop.py `_turn_inner`), so the pair is also true for a moment while the turn
    begins, and a prompt sent then steers that turn instead of starting the next. 3.6.0.37's first run on a hosted
    macOS runner failed "turn 2 ran" after the wait's whole 20 s; the test below holds that moment open."""
    def over():
        return session.turn_count == n and not session.busy and any(
            x.get("type") == "meta" and (x.get("timeline") or {}).get("turn") == n for x in session.log.nodes())
    return bool(wait_for(over, timeout))


@test
def test_a_session_studio_started_records_its_edits_for_rewind(ctx: Ctx):
    """3.6.0.37 P12b (F2): a session with no terminal (`halo --headless`, Studio's New session) records a `/rewind`
    step for each edit, as the terminal's dispatch does: its drain used to read and drop every event."""
    from halo_harness.shadow import drain_jobs
    with SessionRig() as rig:
        session, controller, _act = _rw_live(rig, socket=False)
        controller.submit("PROMPT-first")
        ctx.check("the turn ran", _turn_over(session, 1))
        steps = wait_for(lambda: drain_jobs(10.0) and controller.shadow_steps(), 10) or []
        ctx.check(f"one step for the Write, with its file, got {steps}",
                  len(steps) == 1 and str(rig.cwd / "made.txt") in (steps[0].get("files") or []))
        ctx.check(f"it carries the turn, got {steps[:1]}", bool(steps) and steps[0].get("turn") == 1)


@test
def test_a_turns_start_is_not_taken_for_its_end(ctx: Ctx):
    """The wait these tests use (`_turn_over`). A turn's start is held open here, where its count has risen and `busy`
    is not yet set: the pair `turn_count == n and not busy` says the turn is over, the wait does not; let go, the turn
    runs and the wait says so at its end."""
    import threading
    with SessionRig() as rig:
        session, controller, _act = _rw_live(rig, socket=False, model="or:mock/small")
        at_start, go = threading.Event(), threading.Event()
        set_busy = session._busy.set

        def held():  # the turn's own `_busy.set()`: the count is risen, busy is not set until `go`
            at_start.set()
            go.wait(30)
            set_busy()
        session._busy.set = held
        try:
            controller.submit("hello")
            ctx.check("the turn reached its start", at_start.wait(20))
            ctx.check(f"there the count is 1 and busy is not set, got {session.turn_count} {session.busy}",
                      session.turn_count == 1 and not session.busy)
            ctx.check("the wait does not take that for the turn's end", not _turn_over(session, 1, 0.4))
        finally:
            go.set()
        ctx.check("let go, the turn runs to its end and the wait says so", _turn_over(session, 1))


@test
def test_rewind_from_studio_previews_then_takes_files_and_conversation_back(ctx: Ctx):
    """3.6.0.37 P12b: the socket's `rewind` through Studio's route. A prompt's `user_message` frame carries its log
    seq; the session row says `rewind: true`; `preview` answers what would change and writes nothing; "both" puts
    the files back and takes the conversation back to before that prompt (the terminal's line); "files" on an earlier
    prompt leaves the conversation; a seq that is no prompt is refused with one line."""
    from halo_harness.agent import conversation_rewind as cr
    from halo_harness.agent.derive import derive_request
    from halo_harness.shadow import drain_jobs
    with SessionRig() as rig:
        session, controller, act = _rw_live(rig)
        sid = act.session_id
        reader = rig.reader(act)
        notes, new = rig.cwd / "made.txt", rig.cwd / "new.txt"
        for n, text in ((1, "PROMPT-first"), (2, "PROMPT-second")):
            _st, sent = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": text})
            ctx.check(f"turn {n} ran, a turn of its own; the submit answered {(sent or {}).get('result')}, "
                      f"the count is {session.turn_count}", _turn_over(session, n))
        wait_for(lambda: drain_jobs(10.0) and len(controller.shadow_steps()) == 3, 10)
        s1, s2 = (_prompt_seqs(session) + [None, None])[:2]
        heard = [f.get("data", {}).get("seq") for f in reader.of("user_message")]
        ctx.check(f"each prompt's user_message frame carries its seq, got {heard} for {[s1, s2]}", heard == [s1, s2])
        rows = {r["session_id"]: r for r in _req(rig, "GET", "sessions")[1]}
        ctx.check(f"the session's row says it can rewind, got {rows.get(sid, {}).get('rewind')}",
                  rows.get(sid, {}).get("rewind") is True)
        n_nodes = len(session.log.nodes())
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s2, "preview": True})
        pv = (body or {}).get("result") or {}
        ctx.check(f"preview: 200, nothing refused, its line and turn, got {status} {pv}", status == 200
                  and pv.get("refused") == "" and pv.get("line") == "PROMPT-second" and pv.get("turn") == 2)
        ctx.check(f"preview: the files it puts back and deletes, got {pv.get('files')}",
                  (pv.get("files") or {}).get("ok") is True and (pv.get("files") or {}).get("restore") == [str(notes)]
                  and (pv.get("files") or {}).get("delete") == [str(new)])
        ctx.check(f"preview: the conversation can go back, got {pv.get('conversation')}",
                  (pv.get("conversation") or {}).get("ok") is True)
        ctx.check("preview wrote nothing", notes.read_text() == "two\n" and new.exists()
                  and len(session.log.nodes()) == n_nodes)
        cut = cr.entry(session, 2)["cut"]
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s2, "what": "both"})
        res = (body or {}).get("result") or {}
        ctx.check(f"both: done with the terminal's line, got {status} {res}", status == 200 and res.get("state") == "done"
                  and res.get("line") == cr.done_line(2, "PROMPT-second", {"files": [str(notes)], "deleted": [str(new)]}))
        ctx.check(f"the files are back, got {notes.read_text()!r} {new.exists()}", notes.read_text() == "one\n" and not new.exists())
        ctx.check("the conversation is what it was before that prompt",
                  derive_request(session.log)[1] == derive_request(session.log, upto=cut)[1])
        ctx.check("the log ends with the rewind node", session.log.nodes()[-1].get("step_id") == "turn-2-start")
        n_nodes = len(session.log.nodes())
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s1, "what": "files"})
        res = (body or {}).get("result") or {}
        ctx.check(f"files only: done, the files line with no word of the conversation, got {res}", res.get("state") == "done"
                  and res.get("line") == cr.done_line(1, "PROMPT-first", {"files": [], "deleted": [str(notes)]}, conversation=False))
        ctx.check(f"files only: the file turn 1 made is gone, got {notes.exists()}", not notes.exists())
        ctx.check("files only: the conversation stays (one rewind node more)", len(session.log.nodes()) == n_nodes + 1
                  and cr.entry(session, 1) is not None)
        session._rewind_turns.clear()  # as after a resume: turn 1 is no turn of this run; its prompt is still in the log
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s1, "preview": True})
        pv = (body or {}).get("result") or {}
        ctx.check(f"a prompt from before a resume: no turn, its line, the conversation can go back, got {pv}",
                  pv.get("refused") == "" and pv.get("turn") is None and pv.get("line") == "PROMPT-first"
                  and (pv.get("conversation") or {}).get("ok") is True)
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s1, "what": "conversation"})
        res = (body or {}).get("result") or {}
        ctx.check(f"conversation only: its line names an earlier turn, got {res}", res.get("state") == "done"
                  and res.get("line") == cr.done_line(None, "PROMPT-first", None))
        ctx.check("the conversation is what it was before the first prompt",
                  derive_request(session.log)[1] == derive_request(session.log, upto=s1)[1])
        ctx.check("its rewind node names the prompt", session.log.nodes()[-1].get("step_id") == f"prompt-{s1}-start")
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": 1, "preview": True})
        pv = (body or {}).get("result") or {}
        ctx.check(f"a seq that is no prompt: refused with one line, got {pv}", pv.get("refused") == cr.LINE_NO_PROMPT)


@test
def test_a_rewind_from_studio_leaves_a_file_no_undone_step_touched(ctx: Ctx):
    """3.6.0.37 (judge F-1) through Studio's door: Halo writes made.txt in turn 1, the person edits it by hand, turn 2
    makes other.txt. The preview of a rewind to turn 2's prompt lists other.txt only, and the rewind deletes it and
    leaves the person's made.txt as it is (it used to write turn 1's content back over it)."""
    from halo_harness.agent import conversation_rewind as cr
    from halo_harness.shadow import drain_jobs
    with SessionRig() as rig:
        session, controller, act = _rw_live(rig)
        sid = act.session_id
        made, other = rig.cwd / "made.txt", rig.cwd / "other.txt"
        _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "PROMPT-first"})
        ctx.check("turn 1 ran", _turn_over(session, 1))
        wait_for(lambda: drain_jobs(10.0) and len(controller.shadow_steps()) == 1, 10)
        made.write_text("by hand\n")
        _st, sent = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "PROMPT-third"})
        ctx.check(f"turn 2 ran, a turn of its own; the submit answered {(sent or {}).get('result')}, "
                  f"the count is {session.turn_count}", _turn_over(session, 2))
        wait_for(lambda: drain_jobs(10.0) and len(controller.shadow_steps()) == 2, 10)
        s2 = (_prompt_seqs(session) + [None, None])[1]
        _status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s2, "preview": True})
        files = ((body or {}).get("result") or {}).get("files") or {}
        ctx.check(f"preview: other.txt to delete, nothing to put back, got {files}",
                  files.get("restore") == [] and files.get("delete") == [str(other)])
        _status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": s2, "what": "files"})
        res = (body or {}).get("result") or {}
        ctx.check(f"the rewind's line names what it did, got {res}", res.get("state") == "done" and res.get("line") ==
                  cr.done_line(2, "PROMPT-third", {"files": [], "deleted": [str(other)]}, conversation=False))
        ctx.check(f"other.txt is gone and made.txt keeps the hand edit, got {made.read_text()!r} {other.exists()}",
                  made.read_text() == "by hand\n" and not other.exists())


@test
def test_rewind_preview_on_a_session_with_no_file_history_leaves_its_state_folder_as_it_was(ctx: Ctx):
    """3.6.0.37 P12b: `preview` writes nothing, under the session's state folder too: a session that never edited a
    file gets no shadow folder (no git repo) from Studio's dialog opening; the files half says no file changed."""
    from halo_harness.agent import rewind_door
    from halo_harness.shadow import drain_jobs
    with SessionRig() as rig:
        session, controller, _act = _rw_live(rig, socket=False, model="or:mock/small")
        controller.submit("hello")
        ctx.check("the turn ran", _turn_over(session, 1))
        drain_jobs(10.0)
        root = Path(session.log.dir)
        seen = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
        pv = rewind_door.preview(controller, prompt_seq=_prompt_seqs(session)[0])
        after = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
        ctx.check(f"the state folder is as it was, new: {sorted(set(after) - set(seen))[:3]}", after == seen)
        ctx.check(f"the files half: no file changed, got {pv.get('files')}", (pv.get("files") or {}).get("ok") is False
                  and (pv.get("files") or {}).get("why") == rewind_door.WHY_NO_FILES)


@test
def test_rewind_from_studio_is_refused_while_a_turn_runs_and_where_there_is_no_door(ctx: Ctx):
    """3.6.0.37 P12b: while a turn runs the preview and the rewind both answer the refusal's line (Studio's words) and
    nothing is written; a print run's handle has no rewind (`rewind: false` in its status, the command refused)."""
    from halo_harness.agent import conversation_rewind as cr
    from halo_harness.remote import protocol
    from halo_harness.remote.base import HandleError
    from halo_harness.remote.print_handle import PrintModeHandle
    from tests.helpers.fake_remote_session import FakeSession
    with SessionRig() as rig:
        session, controller, act = _live(rig)
        sid = act.session_id
        _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "submit", "text": "please ask first"})
        ctx.check("the turn parks on its card", wait_for(lambda: "perm_1" in session._permission_waiters, 8))
        n_nodes = len(session.log.nodes())
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": 0, "preview": True})
        pv = (body or {}).get("result") or {}
        ctx.check(f"preview while a turn runs: the line, got {status} {body}", pv.get("refused") == cr.IN_STUDIO[cr.LINE_TURN])
        status, body = _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "rewind", "prompt_seq": 0, "what": "both"})
        res = (body or {}).get("result") or {}
        ctx.check(f"rewind while a turn runs: refused, got {res}", res.get("state") == "refused"
                  and res.get("line") == cr.IN_STUDIO[cr.LINE_TURN])
        ctx.check("nothing written", len(session.log.nodes()) == n_nodes)
        _req(rig, "POST", f"sessions/{sid}/command", {"cmd": "answer", "kind": "permission", "request_id": "perm_1", "action": "allow"})
        handle = PrintModeHandle(FakeSession(), rig.cwd)
        ctx.check(f"a print run's status says rewind false, got {handle.status().get('rewind')}", handle.status().get("rewind") is False)
        said = ""
        try:
            protocol.run_cmd(handle, {"cmd": "rewind", "prompt_seq": 0, "preview": True}, None)
        except HandleError as e:
            said = str(e)
        ctx.check(f"a print run refuses the command, got {said!r}", said == "this session cannot rewind from Studio")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
