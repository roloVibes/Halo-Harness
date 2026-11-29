"""tests.test_remote_print_mode -- Halo 2.0.9 round 2: print mode (`halo -p`,
which `--bg` re-runs) opens the same control socket (behind config
`remote.enabled` until 3.0.5.0, `control.enabled` and on by default since; the
end-to-end test still sets the old key, which no longer matters). `PrintModeHandle` is unit-tested against the scripted
session; one end-to-end test drives a real `halo -p --input-format
stream-json` child (mock upstream) over its socket. The loopback+token half
runs on Windows, the Unix-socket half on POSIX -- the child picks the
transport, the test reads the endpoint (and token) from the registry.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.fake_home import build_fake_home
from tests.helpers.fake_remote_session import FakeRegistry, FakeSession
from tests.helpers.mock_openai import MockUpstream
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent
test, TESTS = new_registry()


class _Queue:
    def __init__(self):
        self.items = []

    def put(self, item):
        self.items.append(item)


@test
def test_print_handle_surface(ctx: Ctx):
    from halo_harness import events
    from halo_harness.remote.handle import HandleError
    from halo_harness.remote.print_handle import PrintModeHandle
    s = FakeSession()
    q = _Queue()
    h = PrintModeHandle(s, Path("."), input_queue=q, registry=FakeRegistry(), facade=object())
    h.attach()
    sub = h.subscribe()
    stream = [events.message_start(turn=1), events.text_delta("ab", turn=1), events.text_delta("cd", turn=1),
              events.message_end(turn=1), events.turn_done(turn=1)]
    seen = list(h.tee(iter(stream)))
    ctx.check("tee yields every event unchanged for the sink", [e.kind for e in seen] == [e.kind for e in stream])
    frames = []
    while True:
        f = sub.get(0.2)
        if f is None:
            break
        frames.append(f)
    ctx.check("the hub got a copy: message_start, ONE text_chunk 'abcd', message_end, turn_done",
              [f["event"] for f in frames] == ["message_start", "text_chunk", "message_end", "turn_done"]
              and frames[1]["data"]["text"] == "abcd")
    ctx.check("idle submit feeds the stream-json input queue", h.submit("next turn") == {"steered": False, "queued": True}
              and q.items == [{"text": "next turn", "images": None}])
    s._busy.set()
    ctx.check("busy submit is a steer", h.submit("change course")["steered"] is True and s.steered == ["change course"])
    s._busy.clear()
    ctx.check("mode write + status published", h.set_mode("auto")["mode"] == "auto" and s.permission_engine.mode == "auto")
    ctx.check("status carries kind=print and the pending map", h.status()["kind"] == "print" and "pending" in h.status())
    ctx.check("interrupt sets abort", h.interrupt()["interrupted"] and s.abort.is_set())
    ctx.check("slash goes through the command registry", h.run_slash("cost", "x") == "ran /cost x")
    ctx.check("unknown slash is reported", "Unknown command" in h.run_slash("boom"))
    s.log.add("user", "q1")
    ctx.check("tail renders the log as Markdown", "## User" in h.tail(3) and "q1" in h.tail(3))
    for bad in (lambda: h.set_mode("nope"), lambda: h.set_effort("enormous"), lambda: h.answer_permission("p", "maybe")):
        try:
            bad()
            raised = False
        except HandleError:
            raised = True
        ctx.check("bad input raises HandleError", raised)
    one_shot = PrintModeHandle(s, Path("."))
    try:
        one_shot.submit("more")
        err = ""
    except HandleError as e:
        err = str(e)
    ctx.check("a single-prompt run has no input queue and says so", "stream-json" in err)
    h.detach()


def _wait_entry(home: Path, timeout: float = 25.0):
    path = home / ".halo" / "run" / "sessions.json"
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            rows = json.loads(path.read_text("utf-8")).get("sessions") or []
        except (OSError, ValueError):
            rows = []
        if rows:
            return rows[0]
        time.sleep(0.1)
    return None


@test
def test_halo_dash_p_serves_its_control_socket(ctx: Ctx):
    from halo_harness.remote import client as rclient
    fh = build_fake_home()
    home = Path(fh["home"])
    cfg = home / ".halo" / "config.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"remote": {"enabled": True}}), encoding="utf-8")
    mock = MockUpstream().start()
    from tests.helpers.mock_openai import SCENARIOS
    SCENARIOS["model2"] = SCENARIOS["model"]  # 3.6.0.33 M: the model a slash line switches to answers as the first
    env = dict(os.environ)
    env.pop("BRIDGE_STATE_DIR", None)
    for k in [k for k in env if k.startswith(("HALO_", "ANTHROPIC_"))]:  # ANTHROPIC_: the dry look's "not configured"
        env.pop(k, None)
    env.update({"BRIDGE_TEST_HOME": str(home), "BRIDGE_OPENROUTER_BASE_URL": mock.base_url,
                "OPENROUTER_API_KEY": "test-key", "PYTHONPATH": str(REPO_DIR), "BRIDGE_TEST_NO_BACKGROUND_NET": "1"})
    proc = subprocess.Popen(
        [sys.executable, "-m", "halo_harness", "-p", "--model", "or:mock/model", "--cwd", str(fh["proj"]),
         "--input-format", "stream-json", "--output-format", "stream-json"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(REPO_DIR), text=True)
    client = None
    try:
        entry = _wait_entry(home)
        ctx.check("the print-mode run registered itself", entry is not None)
        endpoint = entry["endpoint"]
        ctx.check("endpoint matches the platform transport",
                  endpoint.startswith("tcp:127.0.0.1:") if os.name == "nt" else endpoint.startswith("unix:"))
        client = rclient.ControlClient(endpoint, rclient.default_token_for(entry))
        st = client.call("status")["result"]
        ctx.check("status says kind=print with this session's id", st["kind"] == "print" and st["session_id"] == entry["session_id"])
        ctx.check(f"the run accepts turns over the socket from the moment it registers, got {st.get('accepts_turns')!r}",
                  st.get("accepts_turns") is True)
        client.call("subscribe")
        end = time.monotonic() + 20  # the slow Linux runner once took the submit as a steer of the startup turn (ee033ec)
        while client.call("status")["result"].get("busy") and time.monotonic() < end:
            time.sleep(0.2)
        r = client.call("submit", text="drive this turn over the socket")
        ctx.check(f"submit queued as the next turn, got {r!r}", r["ok"] and r["result"]["queued"] is True)
        done = client.wait_event("turn_done", 25)
        ctx.check("the feed delivered the turn's events", done is not None)
        ctx.check("a turn driven by the socket reached the mock upstream", len(mock.requests) >= 1)
        ctx.check("tail shows the socket-driven turn", "pong" in client.call("tail", n=4)["result"]["markdown"])
        ctx.check("mode over the socket", client.call("mode", mode="plan")["result"]["mode"] == "plan")
        # 3.6.0.33 M: Studio's Prompt panel sends `/model <ref>` as a slash line; a one-shot run switched nothing and
        # answered "Current model: <old>". Now it switches that run, says the line, and saves no default.
        dry = client.call("model", ref="or:mock/model2", dry=True)
        ctx.check(f"a dry model answers the report and moves nothing, got {dry}",
                  dry.get("ok") is True and (dry.get("result") or {}).get("to") == "or:mock/model2"
                  and "after_line" in (dry.get("result") or {}) and client.call("status")["result"]["model"] == "or:mock/model")
        # after the check: a model whose provider is not set up is answered with the switch's own sentence
        nope, want = client.call("model", ref="ant:claude-sonnet-4-5", dry=True), client.call("model", ref="ant:claude-sonnet-4-5")
        ctx.check(f"a dry look says what the switch says for a provider not set up, got {nope} (the switch: {want})",
                  nope.get("ok") is False and want.get("ok") is False and "not configured" in str(want.get("error"))
                  and nope.get("error") == want.get("error") and client.call("status")["result"]["model"] == "or:mock/model")
        r = client.call("slash", line="/model or:mock/model2")
        out_line = str((r.get("result") or {}).get("output") or "")
        ctx.check(f"the slash line switches this run and says so, got {r}",
                  out_line.startswith("Model set to or:mock/model2 -- for this run only; a one-shot run saves no default")
                  and client.call("status")["result"]["model"] == "or:mock/model2")
        r = client.call("submit", text="a turn on the new model")
        ctx.check("the next turn ran", r.get("ok") is True and client.wait_event("turn_done", 25) is not None)
        wire = [(q.get("body") or {}).get("model") for q in mock.requests if q.get("method") == "POST"]
        ctx.check(f"its call went to the new model, got {wire[-1:]}", wire[-1:] == ["mock/model2"])
        state = home / ".halo" / "state.json"
        saved = json.loads(state.read_text("utf-8")).get("last_model") if state.is_file() else None
        ctx.check(f"no default saved, got {saved}", not saved)
        client.close()
        client = None
        out, err = proc.communicate(timeout=30)  # closes stdin itself (EOF ends the run)
        ctx.check(f"child exits 0 once stdin closes, got {proc.returncode} {err[-300:]!r}", proc.returncode == 0)
        ctx.check("the sink still printed the turn's result line (the tee did not eat events)",
                  any(json.loads(l).get("type") == "result" for l in out.splitlines() if l.startswith("{")))
        ctx.check("endpoint refuses after the run ends", not rclient.probe(endpoint))
        ctx.check("registry entry removed on exit", _wait_entry(home, 0.5) is None)
    finally:
        if client is not None:
            client.close()
        try:
            proc.kill()
        except Exception:
            pass
        mock.stop()
        SCENARIOS.pop("model2", None)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
