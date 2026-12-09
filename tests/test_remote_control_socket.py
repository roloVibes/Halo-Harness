"""tests.test_remote_control_socket -- Halo 2.0.9 round 2: the per-session
control socket (wire, token, feed, tee, slow subscriber, shutdown).

A real `Controller` + real `ControllerHandle` + real `ControlServer` over a
scripted `FakeSession`; a fake client talks the wire. The Windows loopback
half (token handshake) runs on Windows; the Unix-socket half (file modes)
runs on POSIX and is a SKIP on a platform without AF_UNIX.
"""
from __future__ import annotations

import os
import queue
import socket
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.remote_rig import Rig
from tests.helpers.runner import Ctx, SkipTest, new_registry, print_results, run_all

test, TESTS = new_registry()


def _drain_kinds(q) -> list:
    out = []
    while True:
        try:
            item = q.get_nowait()
        except queue.Empty:
            return out
        if item is not None:
            out.append(item.kind)


@test
def test_every_cmd_round_trips(ctx: Ctx):
    from halo_harness.remote.protocol import CMDS
    ctx.check("cmd set is the brief's thirteen plus round 4's `note`, 3.0.5.0's agent commands, 3.3.11.0's `receipts` "
              "and 3.6.0.15's agent_put and agent_gone, 3.6.0.37's rewind",
              set(CMDS) == {"status", "submit", "steer", "interrupt", "answer", "model", "effort", "mode",
                            "slash", "tail", "subscribe", "unsubscribe", "ping", "note", "agents", "agent_tail",
                            "agent_steer", "agent_stop", "pause", "resume", "shutdown", "agent_follow", "receipts",
                            "agent_put", "agent_gone", "rewind"})
    with Rig() as rig:
        c = rig.client()
        r = c.call("ping")
        ctx.check("ping ok", r["ok"] and r["result"]["pong"] and r["result"]["session_id"] == rig.session.log.session_id)
        r = c.call("status")["result"]
        ctx.check("status has mode/model/busy/pending", r["permission_mode"] == "default" and r["model"] == "mock/fake"
                  and r["busy"] is False and set(r["pending"]) == {"permission", "question", "plan", "approval"})
        r = c.call("submit", text="hello there")
        ctx.check("submit ok, not a steer while idle", r["ok"] and r["result"]["steered"] is False)
        ctx.check("the turn ran", rig.wait_idle())
        ctx.check("empty submit is an error", c.call("submit", text="  ")["ok"] is False)
        ctx.check("tail renders Markdown", "## User" in c.call("tail", n=5)["result"]["markdown"]
                  and "reply to: hello there" in c.call("tail", n=5)["result"]["markdown"])
        rig.session._busy.set()
        r = c.call("steer", text="actually, stop")
        rig.session._busy.clear()
        ctx.check("steer (alias of submit) while busy goes to Session.steer",
                  r["ok"] and r["result"]["steered"] is True and rig.session.steered == ["actually, stop"])
        ctx.check("interrupt sets abort", c.call("interrupt")["ok"] and rig.session.abort.is_set())
        r = c.call("mode", mode="plan")
        ctx.check("mode applied", r["ok"] and rig.session.permission_engine.mode == "plan")
        ctx.check("bad mode is an error", c.call("mode", mode="nonsense")["ok"] is False)
        r = c.call("model", ref="or:some/model")
        ctx.check("model resolved and queued", r["ok"] and rig.models == ["or:some/model"])
        r = c.call("model", ref="bad-ref")
        ctx.check("unresolvable model is ok:false with the resolver's text", not r["ok"] and "no such model" in r["error"])
        r = c.call("effort", level="high")
        ctx.check("effort goes through /effort", r["ok"] and "ran /effort high" in r["result"]["message"])
        ctx.check("bad effort is an error", c.call("effort", level="enormous")["ok"] is False)
        r = c.call("slash", name="cost", args="--all")
        ctx.check("slash name+args", r["ok"] and r["result"]["output"] == "ran /cost --all")
        ctx.check("slash line form", c.call("slash", line="/help me")["result"]["output"] == "ran /help me")
        ctx.check("unknown slash reported", "Unknown command" in c.call("slash", name="boom")["result"]["output"])
        ctx.check("subscribe ok", c.call("subscribe")["result"]["subscribed"] is True)
        ctx.check("unsubscribe ok", c.call("unsubscribe")["result"]["subscribed"] is False)
        for kind in ("permission", "question", "plan", "approval"):
            r = c.call("answer", kind=kind, request_id="nope", action="allow" if kind == "permission" else "accept")
            ctx.check(f"answer {kind} with nothing pending is ok:false", not r["ok"] and "no pending" in r["error"])
        ctx.check("unknown cmd is ok:false", c.call("explode")["ok"] is False)
        ctx.check("a non-object request is rejected, connection survives", c.call("ping")["ok"])


@test
def test_remote_commands_are_tagged_notes_not_user_bubbles(ctx: Ctx):
    with Rig() as rig:
        c = rig.client()
        c.call("submit", text="tag me")
        rig.wait_idle()
        c.call("mode", mode="auto")
        kinds_notes = []
        while True:
            try:
                ev = rig.controller.events.get_nowait()
            except queue.Empty:
                break
            if ev is not None and ev.kind == "system_note":
                kinds_notes.append(ev.data["text"])
        ctx.check("3.6.0.2 P1: no (remote) prompt note (the turn's row is the one copy)",
                  not [t for t in kinds_notes if t.startswith("(remote) prompt")])
        c.call("interrupt")  # a request with no Studio via keeps its `(remote) interrupt`
        later = []
        while True:
            try:
                ev = rig.controller.events.get_nowait()
            except queue.Empty:
                break
            if ev is not None and ev.kind == "system_note":
                later.append(ev.data["text"])
        ctx.check(f"an interrupt with no studio via is tagged, got {later}", later == ["(remote) interrupt"])
        ctx.check("mode change tagged too", any(t.startswith("(remote) mode auto") for t in kinds_notes))


@test
def test_windows_token_required_and_bad_token_dropped(ctx: Ctx):
    if os.name != "nt":
        raise SkipTest("token handshake is the Windows loopback half")
    from halo_harness.remote.client import ControlClient, parse_endpoint
    with Rig() as rig:
        kind, host, port = parse_endpoint(rig.server.endpoint)
        ctx.check("endpoint is loopback tcp", kind == "tcp" and host == "127.0.0.1")
        ctx.check("the listener is bound to loopback only", rig.server._sock.getsockname()[0] == "127.0.0.1")
        ctx.check("token is 32 hex chars", len(rig.server.token) == 32 and int(rig.server.token, 16) >= 0)
        good = rig.client()
        ctx.check("right token works", good.call("ping")["ok"])
        bad = ControlClient(rig.server.endpoint, "0" * 32)
        rig.clients.append(bad)
        try:
            first = bad.call("ping")
        except (ConnectionError, TimeoutError, OSError):
            first = {"ok": False}
        ctx.check("wrong token never gets a ping answer", first.get("ok") is not True)
        try:
            bad.call("ping")
            dropped = False
        except (ConnectionError, TimeoutError, OSError):
            dropped = True
        ctx.check("wrong-token connection is closed", dropped)
        none = ControlClient(rig.server.endpoint, None)  # no token line at all: the first request is the 'hello'
        rig.clients.append(none)
        try:
            r = none.call("ping")
        except (ConnectionError, TimeoutError, OSError):
            r = {"ok": False}
        ctx.check("a client that skips the token is dropped", r.get("ok") is not True)
        ctx.check("the server still serves the good client", good.call("ping")["ok"])
        raw = socket.create_connection((host, port), timeout=2)
        t0 = time.monotonic()
        raw.settimeout(8)
        data = raw.recv(10)
        ctx.check("silence past the 5 s handshake window closes the connection",
                  data == b"" and 4.0 <= time.monotonic() - t0 <= 7.5)
        raw.close()


@test
def test_posix_socket_file_modes(ctx: Ctx):
    if os.name == "nt" or not hasattr(socket, "AF_UNIX"):
        raise SkipTest("Unix-socket half: needs AF_UNIX")
    with Rig() as rig:
        path = rig.server.socket_path
        ctx.check("socket is <session>.ctl under run/", path.name == f"{rig.session.log.session_id}.ctl"
                  and path.parent.name == "run")
        ctx.check("socket mode 0600", (path.stat().st_mode & 0o777) == 0o600)
        ctx.check("run dir mode 0700", (path.parent.stat().st_mode & 0o777) == 0o700)
        ctx.check("no token on POSIX", rig.server.token is None)
        ctx.check("ping over the Unix socket", rig.client().call("ping")["ok"])
        server = rig.server
    ctx.check("socket file removed on close", not path.exists())
    del server


@test
def test_a_dry_model_says_what_a_switch_changes_and_moves_nothing(ctx: Ctx):
    """3.6.0.32 M: `model` with `dry: true` answers model_switch.plan's report for this session and that model and
    moves nothing: no queued swap, no log node, no status event, nothing saved; refused while a turn runs. A local
    target is answered from facts already held: with the model server's port closed, no connection is tried."""
    import socket as _socket
    from tests.helpers.model_switch_rig import Rig as SwitchRig, fill
    from halo_harness.controller import Controller
    from halo_harness.remote.control_socket import ControlServer
    from halo_harness.remote.handle import ControllerHandle
    with SwitchRig() as srig:
        session = srig.session("ol:big:30b@lan")
        fill(session, 40)
        from halo_harness.providers.ollama import get_catalog, resolve_ollama_host
        host = resolve_ollama_host("lan")
        get_catalog(host)  # the catalog this process holds, as a session that ran has; then an hour old, past its TTL
        from halo_harness.providers import ollama as _ollama
        with _ollama._CATALOG_LOCK:
            _ollama._CATALOG_CACHE[host.url] = (time.monotonic() - 3600, _ollama._CATALOG_CACHE[host.url][1])
        port = int(srig.mock.base_url.rsplit(":", 1)[1].strip("/"))
        srig.mock.stop()  # the model server's port is closed from here on
        controller = Controller(session=session, cwd=srig.fh["proj"], registry=None)
        handle = ControllerHandle(controller)
        handle.attach()
        server = ControlServer(handle).start()
        from halo_harness.remote.client import ControlClient
        client = ControlClient(server.endpoint, server.token)
        tried: list = []
        real_connect, real_cc = _socket.socket.connect, _socket.create_connection

        def _watch(sock, addr, *a):
            if isinstance(addr, tuple) and len(addr) >= 2 and addr[1] in (port, 9):
                tried.append(addr)
            return real_connect(sock, addr, *a)

        def _watch_cc(addr, *a, **kw):
            if isinstance(addr, tuple) and len(addr) >= 2 and int(addr[1]) in (port, 9):
                tried.append(addr)
            return real_cc(addr, *a, **kw)
        try:
            nodes = len(list(session.log.nodes()))
            _drain_kinds(controller.events)
            _socket.socket.connect, _socket.create_connection = _watch, _watch_cc
            r = client.call("model", ref="ol:small:9b@lan", dry=True)
            _socket.socket.connect, _socket.create_connection = real_connect, real_cc
            rep = r.get("result") or {}
            ctx.check(f"the report: window, its source, compaction, converted, tools, effort, load, both lines, got {r}",
                      r.get("ok") is True and rep.get("from") == "ol:big:30b@lan" and rep.get("to") == "ol:small:9b@lan"
                      and rep.get("window") == 32768 and rep.get("source") == "learned cap"
                      and rep.get("needs_compaction") is True and "caps" not in rep
                      and {"converted", "tools_max", "effort", "load_s", "reserve", "prompt_tokens"} <= set(rep)
                      and str(rep.get("line") or "").startswith("switching to ol:small:9b@lan: window 32,768 (learned cap)")
                      and "compacting to fit" in str(rep.get("line"))
                      and str(rep.get("after_line") or "").startswith("on ol:small:9b@lan: compacts before the first call"))
            ctx.check(f"no connection to the model server was tried, got {tried}", tried == [])
            ctx.check("the session is still on its model", session.model_ref.raw == "ol:big:30b@lan")
            ctx.check("nothing queued for the worker", controller.commands.empty())
            ctx.check("no log node written", len(list(session.log.nodes())) == nodes)
            went = _drain_kinds(controller.events)
            ctx.check(f"no event went out, got {went}", went == [])
            from halo_harness import launch_state
            ctx.check("nothing saved for the next launch", launch_state.resolve_last_model(srig.fh["proj"]) is None)
            session._busy.set()
            try:
                busy = client.call("model", ref="ol:small:9b@lan", dry=True)
            finally:
                session._busy.clear()
            ctx.check(f"refused with a plain line while a turn runs, got {busy}", busy.get("ok") is False
                      and busy.get("error") == "A turn is running: what a switch would change is read between turns.")
            ctx.check("still nothing queued", controller.commands.empty())
        finally:
            _socket.socket.connect, _socket.create_connection = real_connect, real_cc
            client.close()
            server.close()
            handle.detach()


@test
def test_a_dry_look_tries_no_connection_and_claims_no_window_it_does_not_hold(ctx: Ctx):
    """3.6.0.32 M, after the check: with the local auto-detect ALLOWED (BRIDGE_TEST_NO_BACKGROUND_NET unset) and
    EVERY connection refused and recorded, a dry look at an `hf:mlx/` repo, an `hf:local/` model on a configured
    server and an Ollama model whose host's list this session never read tries no connection at all. The Ollama
    answer claims no window and no compaction that the switch itself (which reads the list) would contradict."""
    import socket as _socket
    from tests.helpers.model_switch_rig import Rig as SwitchRig, fill
    from halo_harness.agent.model_switch import plan
    from halo_harness.controller import Controller
    from halo_harness.model import parse_model_ref
    from halo_harness.providers import huggingface_local_probe as _probe
    from halo_harness.providers.huggingface_local_resolve import reset_local_probe_cache
    from halo_harness.providers.ollama import reset_catalog_cache
    from halo_harness.remote import protocol
    from halo_harness.remote.handle import ControllerHandle
    from halo_harness.theme import set_config_value
    saved_net = os.environ.pop("BRIDGE_TEST_NO_BACKGROUND_NET", None)
    real_connect, real_cc = _socket.socket.connect, _socket.create_connection
    tried: list = []

    def _refuse(sock, addr, *a):
        tried.append(addr)
        raise ConnectionRefusedError("refused by the test")

    def _refuse_cc(addr, *a, **kw):
        tried.append(addr)
        raise ConnectionRefusedError("refused by the test")
    try:
        with SwitchRig() as srig:
            session = srig.session("or:vendor/model-x")  # a cloud session: nothing in it reads an Ollama host's list
            fill(session, 40)
            olref = parse_model_ref("ol:mid:14b@lan")
            real = plan(session, olref, model_profile=srig.resolve("ol:mid:14b@lan")[1], why="/model")  # reads the list
            reset_catalog_cache()  # ... which this session never held
            srig.mock.stop()
            set_config_value("huggingface.local_servers", [{"name": "box", "url": "http://127.0.0.1:9/v1"}])
            reset_local_probe_cache()
            _probe.reset_auto_detect_cache()
            controller = Controller(session=session, cwd=srig.fh["proj"], registry=None)
            handle = ControllerHandle(controller)
            nodes = len(list(session.log.nodes()))
            got = {}
            for ref in ("ol:mid:14b@lan", "hf:mlx/org/repo", "hf:local/org/thing@box"):
                tried.clear()
                _socket.socket.connect, _socket.create_connection = _refuse, _refuse_cc
                try:
                    got[ref] = protocol.run_cmd(handle, {"cmd": "model", "ref": ref, "dry": True}, None)
                except Exception as e:  # noqa: BLE001 -- the answer is checked below
                    got[ref] = {"error": f"{e}"}
                finally:
                    _socket.socket.connect, _socket.create_connection = real_connect, real_cc
                ctx.check(f"{ref}: no connection was tried, got {tried}", tried == [])
            ol = got["ol:mid:14b@lan"]
            ctx.check(f"the switch reads the list: window {real['window']:,} ({real['source']}), fits; got {real['line']}",
                      real["window"] == 65536 and real["needs_compaction"] is False)
            ctx.check(f"the dry look claims no window it does not hold, got {ol}",
                      ol.get("source") != "server default" and ol.get("window") in (None, real["window"]))
            ctx.check(f"and no compaction the switch would not make, got {ol.get('line')}",
                      not ol.get("needs_compaction") and "compacting" not in str(ol.get("line"))
                      and "compacts" not in str(ol.get("after_line")))
            ctx.check(f"and no effort word it cannot know, got {ol.get('effort')!r} (the switch: {real['effort']!r})",
                      ol.get("effort") in (None, real["effort"]))
            for ref in ("hf:mlx/org/repo", "hf:local/org/thing@box"):
                ctx.check(f"{ref}: a report, got {got[ref]}", str(got[ref].get("line") or "").startswith(f"switching to {ref}: "))
            ctx.check("the session is still on its model", session.model_ref.raw == "or:vendor/model-x")
            ctx.check("nothing queued for the worker", controller.commands.empty())
            ctx.check("no log node written", len(list(session.log.nodes())) == nodes)
    finally:
        _socket.socket.connect, _socket.create_connection = real_connect, real_cc
        if saved_net is not None:
            os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = saved_net
        _probe.reset_auto_detect_cache()


@test
def test_a_dry_look_refuses_what_the_switch_refuses(ctx: Ctx):
    """3.6.0.32 M, after the check: a model whose provider is not set up is answered with the switch's own "not
    configured" sentence, never "switching to ...: fits"; a decision-only Databricks endpoint (the switch routes it to
    the judge role) says so; nothing moves, no role is set."""
    from tests.helpers.model_switch_rig import Rig as SwitchRig, fill
    from halo_harness.controller import Controller
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.providers.stream import ProviderCreds
    from halo_harness.remote import protocol
    from halo_harness.remote.handle import ControllerHandle
    from halo_harness.theme import get_config_value
    keys = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")
    saved = {k: os.environ.pop(k, None) for k in keys}
    try:
        with SwitchRig() as srig:
            session = srig.session("ol:big:30b@lan")
            fill(session, 2)
            controller = Controller(session=session, cwd=srig.fh["proj"], registry=None)
            handle = ControllerHandle(controller)
            want = controller.set_model("ant:claude-sonnet-4-5")  # nothing is queued for a ref with no creds
            ctx.check(f"the switch refuses it, got {want!r}", bool(want) and "not configured" in str(want)
                      and controller.commands.empty())
            try:
                got = protocol.run_cmd(handle, {"cmd": "model", "ref": "ant:claude-sonnet-4-5", "dry": True}, None)
            except Exception as e:  # noqa: BLE001
                got = {"error": f"{e}"}
            ctx.check(f"the dry look says the switch's own sentence, got {got}", got == {"error": want})
            dbx = "dbx:databricks-openjev-qwen35-4b"
            judge = Controller(session=session, cwd=srig.fh["proj"], registry=None, model_resolver=lambda raw: (
                parse_model_ref(raw), ModelProfile(), ProviderCreds(base_url="http://127.0.0.1:9", api_key="x")))
            try:
                got = protocol.run_cmd(ControllerHandle(judge), {"cmd": "model", "ref": dbx, "dry": True}, None)
            except Exception as e:  # noqa: BLE001
                got = {"error": f"{e}"}
            ctx.check(f"a decision-only endpoint: the dry look says a pick sets the judge role, got {got}",
                      "`judge` role" in str(got.get("error")) and "session model is unchanged" in str(got.get("error")))
            ctx.check("and sets nothing", get_config_value("roles.judge", None) is None and judge.commands.empty()
                      and session.model_ref.raw == "ol:big:30b@lan")
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


def _deep_home() -> Path:
    """A home far past the 104 bytes macOS allows a socket path (and Linux's 108), as a deep home or project is."""
    deep = Path(tempfile.mkdtemp(prefix="remote-deep-")) / ("d" * 50) / ("e" * 50) / ("f" * 50)
    deep.mkdir(parents=True)
    return deep


@test
def test_a_burst_of_connects_queues_while_the_accept_loop_waits(ctx: Ctx):
    """3.6.0.4 S2: the socket listened with a backlog of 8, so while its accept loop lagged a burst of Studio's
    probes was refused at once (and one refused probe pruned the session's row). It listens with SOMAXCONN now.
    The accept loop is held on the server's own lock (after its first accept); refusals are counted, never timed."""
    from halo_harness.remote.client import probe
    with Rig() as rig:
        server = rig.server
        server._lock.acquire()
        try:
            refused = sum(1 for _ in range(40) if not probe(server.endpoint, timeout=2.0))
        finally:
            server._lock.release()
        ctx.check(f"40 connects while the accept loop waits: none refused, got {refused} refused", refused == 0)
        ctx.check("the server still answers afterwards", probe(server.endpoint, timeout=5.0))


@test
def test_a_deep_home_still_opens_its_control_socket(ctx: Ctx):
    """3.6.0.0 R12: on an Apple silicon Mac a session under /var/folders/.../T/... got no control socket (AF_UNIX path
    too long) and some sixty tests failed behind it. Every platform: a deep home still gives a session its socket."""
    from halo_harness.remote import registry
    with Rig(home=_deep_home()) as rig:
        ctx.check("the socket opened", bool(rig.server.endpoint))
        ctx.check("ping over it", rig.client().call("ping")["ok"])
        if os.name == "nt":
            return
        from halo_harness.remote.control_socket import path_fits, pointer_target
        named, bound = rig.server.socket_path, rig.server.bind_path
        ctx.check("run/<id>.ctl is the long name", named.name == f"{rig.session.log.session_id}.ctl"
                  and named.parent.name == "run" and not path_fits(named))
        ctx.check(f"the socket itself sits at a short path, got {bound}", path_fits(bound) and bound != named)
        ctx.check("the long name is a pointer to it", pointer_target(named) == bound)
        ctx.check("the endpoint is the short socket", rig.server.endpoint == f"unix:{bound}")
        ctx.check("socket and pointer are 0600", (bound.stat().st_mode & 0o777) == 0o600
                  and (named.stat().st_mode & 0o777) == 0o600)
        ctx.check("its folder is private", (bound.parent.stat().st_mode & 0o777) == 0o700)
        registry.sweep_stale_ctl(named.parent, now=time.time() + 3600)
        ctx.check("a sweep keeps a live session's pointer and socket", named.exists() and bound.exists())
    ctx.check("both removed on close", not named.exists() and not bound.exists())


@test
def test_a_crashed_deep_sessions_pointer_and_socket_are_swept(ctx: Ctx):
    if os.name == "nt" or not hasattr(socket, "AF_UNIX"):
        raise SkipTest("Unix-socket half: needs AF_UNIX")
    from halo_harness.remote import registry
    from halo_harness.remote.control_socket import short_dir
    deep = _deep_home() / "run"
    deep.mkdir()
    dead = short_dir() / f"r12-dead-{os.getpid()}.ctl"
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(dead))
    s.close()  # bound, never listening: what a crashed session leaves
    pointer = deep / "crashed.ctl"
    pointer.write_text(str(dead) + "\n", encoding="utf-8")
    registry.sweep_stale_ctl(deep, now=time.time() + 3600)
    ctx.check("the pointer and the socket it names are both gone", not pointer.exists() and not dead.exists())


@test
def test_a_socket_path_that_cannot_fit_is_one_plain_line(ctx: Ctx):
    if os.name == "nt" or not hasattr(socket, "AF_UNIX"):
        raise SkipTest("Unix-socket half: needs AF_UNIX")
    from halo_harness.remote import control_socket, runtime
    deep = _deep_home()
    saved = control_socket.short_dir
    control_socket.short_dir = lambda: deep  # a "short" folder that is not short
    try:
        with Rig(home=_deep_home(), serve=False) as rig:
            try:
                control_socket.ControlServer(rig.handle).start()
                err = None
            except control_socket.ControlSocketError as e:
                err = str(e)
            ctx.check(f"start raises one plain line, got {err!r}", bool(err) and "\n" not in err and "bytes" in err)
            act = runtime._open(rig.handle, rig.controller)
            ctx.check(f"the opener returns None with the same line, not a traceback, got {runtime.last_error()!r}",
                      act is None and runtime.last_error() == err)
    finally:
        control_socket.short_dir = saved



@test
def test_a_guest_socket_reads_and_answers_watch_only_to_everything_that_sends(ctx: Ctx):
    """3.6.0.25 G: the bridge of a Claude Code session serves ping, status, subscribe, agents, agent_tail and
    agent_follow; submit, steer, interrupt, answer, slash, shutdown, agent_steer, agent_stop answer "watch only"."""
    saved = {k: os.environ.get(k) for k in ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR")}
    os.environ.pop("BRIDGE_STATE_DIR", None)
    os.environ["BRIDGE_TEST_HOME"] = tempfile.mkdtemp(prefix="guest-sock-")
    bridge = client = None
    try:
        import json as _json
        from halo_harness.guest import note
        from halo_harness.guest.bridge import GuestBridge
        from halo_harness.remote.client import ControlClient
        project = Path(tempfile.mkdtemp(prefix="guest-proj-"))
        bridge = GuestBridge(os.getpid(), project).start()
        line = {"hook_event_name": "UserPromptSubmit", "session_id": "s-1", "cwd": str(project),
                "prompt": "Show me the plan of the release"}
        ctx.check("a hook line lands", note.write(_json.dumps(line).encode(), bridge.dir, bridge.claude_pid))
        bridge.poll()
        client = ControlClient(bridge.act.server.endpoint, bridge.act.server.token)
        ctx.check("ping", client.call("ping").get("ok") is True)
        status = client.call("status").get("result") or {}
        ctx.check(f"status: watch only, accepts no turn, cost not known: {status}",
                  status.get("watch_only") is True and status.get("accepts_turns") is False and status.get("cost_usd") is None
                  and status.get("busy") is True)
        rows = (client.call("agents").get("result") or {}).get("agents") or []
        ctx.check(f"agents: main with the objective, got {rows}",
                  rows and rows[0]["agent_id"] == "main" and rows[0]["objective"] == "Show me the plan of the release")
        tail = client.call("agent_tail", agent_id="main").get("result") or {}
        ctx.check(f"agent_tail: the bridge's own lines, got {tail}", [e["kind"] for e in tail.get("events") or []] == ["user"])
        ctx.check("agent_follow", client.call("agent_follow", agent_id="main").get("ok") is True)
        for cmd, fields in (("submit", {"text": "hi"}), ("steer", {"text": "hi"}), ("interrupt", {}),
                            ("answer", {"kind": "permission", "request_id": "r", "action": "allow"}),
                            ("slash", {"line": "/clear"}), ("tail", {}), ("mode", {"mode": "plan"}),
                            ("shutdown", {}), ("pause", {}), ("note", {"name": "fleet.message", "text": "x"}),
                            ("agent_steer", {"agent_id": "main", "text": "x"}), ("agent_stop", {"agent_id": "main"})):
            got = client.call(cmd, **fields)
            ctx.check(f"{cmd} answers watch only, got {got}",
                      got.get("ok") is False and str(got.get("error") or "").startswith("watch only"))
        ctx.check("subscribe", client.call("subscribe").get("ok") is True)
    finally:
        if client is not None:
            client.close()
        if bridge is not None:
            bridge.close()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
