"""tests.test_mcp_serve -- `halo mcp serve`, Halo's ONE MCP server for another harness (3.6.0.32 C, HH-MCP release 1;
docs/GUEST.md, docs/COMMANDS-mcp.md).

1. `halo mcp serve` is the server the Claude Code plugin starts (guest/server.py): the same six tools, the same jobs,
   the same sealed worker; any MCP client, no plugin, no hooks. A client Halo did not write (the MCP SDK's own
   `ClientSession`, a runtime dependency already) drives it over its input and output against a fake Ollama: start,
   tools, capabilities, a hand-out, its result, a stop, the server's end; and what Studio reads of that client.
2. The tool list is exactly what he allowed (decision 5); with hand-outs off, halo_capabilities and the list answer and
   every other tool answers one plain line (decision 8).
3. `halo_capabilities`: the versioned contract, the one execution policy, the modes, restrictions and limits the
   code enforces, the hand-written maturity table (never `validated` without its record), the hosts, what Studio shows.
4. The client-independent side imports nothing of the Claude-specific side.
5. The old raw tools (Bash, Write, ...) only with `--old-tools`, which says on every start that they go: the four
   tests of release 2.0.1, now tests of the option.
Run: python -m tests.test_mcp_serve
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials, ensure_scoped_state_dir_once  # noqa: E402

# 3.6.0.32: `halo mcp serve` is the hand-out server now and makes its run folder (<home>/.halo/run/guest) on every
# start. This module started it with no scratch home (the old raw-tools server kept no state), so the suite's guard
# found the REAL ~/.halo made on every CI system. The module's own scratch home, as every other module has:
ensure_default_provider_credentials()
ensure_scoped_state_dir_once()

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.helpers.fake_mcp_server import running_manager  # noqa: E402
from halo_harness.mcp.manager import McpServerConfig  # noqa: E402

REPO_DIR = Path(__file__).resolve().parent.parent
GUEST = REPO_DIR / "halo_harness" / "guest"
test, TESTS = new_registry()
SIX = ["halo_capabilities", "halo_models", "halo_hand_out", "halo_job", "halo_job_result", "halo_job_stop"]
RAW = ("Bash", "PowerShell", "Read", "Write", "Edit", "Glob", "Grep", "NotebookEdit", "TodoWrite", "WebFetch")


def _serve_config(cwd: Path, *flags: str) -> dict:
    """`halo mcp serve` as a client starts it: the real command line (`python -m halo_harness` is `halo`)."""
    return {"halo-serve": McpServerConfig(name="halo-serve", type="stdio", command=sys.executable, env=_home_env(),
                                          args=["-m", "halo_harness", "mcp", "serve", *flags, "--cwd", str(cwd)])}


def _home_env() -> dict:
    """The scratch home (this module's, or a test's own) for a server the MCP manager starts. The manager gives a
    server an environment of its own, not this process's: without this the server ran against the REAL home and made
    its run folder there (CI's guard, 3.6.0.32)."""
    env = {k: os.environ[k] for k in ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR") if os.environ.get(k)}
    assert env, "a server is never started without a scratch home"
    return {**env, "OLLAMA_HOST": "http://127.0.0.1:9", "HALO_NO_UPDATER": "1"}


# ---- the old raw tools: only with --old-tools ------------------------------------------------------------------------
@test
def test_serve_lists_the_curated_tool_subset(ctx: Ctx):
    """`--old-tools` (deprecated; still there): the old curated subset, as release 2.0.1 gave it."""
    with running_manager(_serve_config(REPO_DIR, "--old-tools")) as mgr:
        status = next(s for s in mgr.status() if s["name"] == "halo-serve")
        ctx.check(f"connected, got {status}", status["state"] == "connected")
        tool_names = {t[1] for t in mgr.all_tools()}
        for expected in ("mcp__halo-serve__Read", "mcp__halo-serve__Bash", "mcp__halo-serve__Write",
                          "mcp__halo-serve__Edit", "mcp__halo-serve__Glob", "mcp__halo-serve__Grep"):
            ctx.check(f"{expected} exposed, got {sorted(tool_names)}", expected in tool_names)
        for excluded in ("mcp__halo-serve__Agent", "mcp__halo-serve__AskUserQuestion",
                          "mcp__halo-serve__ToolSearch", "mcp__halo-serve__TaskStop"):
            ctx.check(f"{excluded} is never exposed (needs a live session/agent runtime)",
                      excluded not in tool_names)


@test
def test_serve_read_tool_actually_works(ctx: Ctx):
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-cwd-"))
    sample = cwd / "hello.txt"
    sample.write_text("hello from halo mcp serve\n", encoding="utf-8")
    with running_manager(_serve_config(cwd, "--old-tools")) as mgr:
        result = mgr.call("halo-serve", "Read", {"file_path": str(sample)})
        text = "".join(getattr(c, "text", "") or "" for c in (result.content or []))
        ctx.check(f"real file content came back, got {text!r}", "hello from halo mcp serve" in text)
        ctx.check("not an error", not bool(getattr(result, "is_error", False)))


@test
def test_serve_write_tool_actually_writes(ctx: Ctx):
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-cwd-write-"))
    target = cwd / "out.txt"
    with running_manager(_serve_config(cwd, "--old-tools")) as mgr:
        result = mgr.call("halo-serve", "Write", {"file_path": str(target), "content": "written via mcp serve\n"})
        ctx.check("not an error", not bool(getattr(result, "is_error", False)))
        ctx.check(f"the file really exists with the right content, got {target.exists()}", target.exists())
        ctx.check("content matches", target.read_text(encoding="utf-8") == "written via mcp serve\n")


@test
def test_serve_tool_crash_is_a_clean_mcp_error_not_a_dead_server(ctx: Ctx):
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-cwd-crash-"))
    with running_manager(_serve_config(cwd, "--old-tools")) as mgr:
        result = mgr.call("halo-serve", "Read", {"file_path": str(cwd / "does-not-exist.txt")})
        ctx.check("a missing file is reported as an error result", bool(getattr(result, "is_error", False)))
        # the server process must still be alive for a SECOND call right after
        mgr.call("halo-serve", "Read", {"file_path": str(cwd)})
        ctx.check(f"server survives a tool-level error, got state={mgr.status()}",
                  next(s for s in mgr.status() if s["name"] == "halo-serve")["state"] == "connected")


# 3.6.0.34: the line said "these tools go with the next release"; they were still there in the next two. It now says
# only what is true whichever release takes them out: when they go is the owner's decision.
OLD_LINE = ("halo mcp serve --old-tools: deprecated; these tools will go in a later release. They hand the client a shell "
            "(Bash, PowerShell) and file writes (Write, Edit, NotebookEdit) with no question from Halo, keep no state "
            "and show nothing in Studio. Without --old-tools, halo mcp serve is Halo's hand-out server "
            "(docs/COMMANDS-mcp.md).")


def _stderr_of_a_start(cwd: Path, *flags: str) -> str:
    """One start of `halo mcp serve` whose input is closed at once: what it wrote on its error output."""
    env = {**os.environ, "OLLAMA_HOST": "http://127.0.0.1:9", "HALO_NO_UPDATER": "1", "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([sys.executable, "-m", "halo_harness", "mcp", "serve", *flags, "--cwd", str(cwd)],
                       input=b"", capture_output=True, cwd=str(REPO_DIR), env=env, timeout=120)
    return p.stderr.decode("utf-8", "replace")


@test
def test_old_tools_say_on_every_start_that_they_go_and_why(ctx: Ctx):
    """Decision 1: the option says, on every start, to stderr, that its tools are deprecated, will go in a later
    release, and why. The default start says nothing of them."""
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-old-"))
    for n in (1, 2):
        err = _stderr_of_a_start(cwd, "--old-tools")
        ctx.check(f"start {n}: the line, word for word, on stderr; got {err[-600:]!r}", OLD_LINE in err)
    err = _stderr_of_a_start(cwd)
    ctx.check(f"the default start: no word of the old tools, got {err[-400:]!r}", "--old-tools" not in err)
    doc = " ".join((REPO_DIR / "docs" / "COMMANDS-mcp.md").read_text(encoding="utf-8").split())
    ctx.check("COMMANDS-mcp.md names the option and its security limits in plain words, and no release for it to go",
              "--old-tools" in doc and "no question from Halo" in doc
              and "these tools will go in a later release (which one is not decided)" in doc
              and "go with the next release" not in doc and "for this one release" not in doc)


@test
def test_no_place_says_the_old_tools_go_with_the_next_release(ctx: Ctx):
    """3.6.0.34, the review of its own changes (finding R34-M1): the line printed on a start had been corrected, and
    three other places still named "the next release" for these tools: the option's help text, the line
    `python -m halo_harness.mcp.serve` prints, and docs/COMMANDS-mcp.md (checked just above). The tools were still
    there in the next two releases; when they go is the owner's decision. Red on 4be6a42e: the help text and the
    moved line said "gone in the next release" and "gone with the next release"."""
    env = {**os.environ, "OLLAMA_HOST": "http://127.0.0.1:9", "HALO_NO_UPDATER": "1", "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([sys.executable, "-m", "halo_harness", "mcp", "serve", "--help"], capture_output=True,
                       cwd=str(REPO_DIR), env=env, timeout=120)
    helped = " ".join(p.stdout.decode("utf-8", "replace").split())
    ctx.check(f"--help: deprecated, to go in a later release, no release named; got {helped[-420:]!r}",
              "--old-tools" in helped and "deprecated; will go in a later release" in helped
              and "next release" not in helped)
    from halo_harness.mcp.serve import MOVED_LINE
    ctx.check(f"the line `python -m halo_harness.mcp.serve` prints: the same, got {MOVED_LINE!r}",
              "deprecated; they will go in a later release" in MOVED_LINE and "next release" not in MOVED_LINE)


@test
def test_the_docs_say_which_socket_the_server_opens(ctx: Ctx):
    """Ruling 10 and decision 4 (the check's C1-2): GUEST.md and COMMANDS-mcp.md never say "no listener". They say what
    is true: no network port; with hand-outs off no socket; with them on one listening socket, the loopback control
    socket every Halo session opens (Studio reads the session through it), and each worker opens its own."""
    for page in ("GUEST.md", "COMMANDS-mcp.md"):
        doc = " ".join((REPO_DIR / "docs" / page).read_text(encoding="utf-8").split())
        ctx.check(f"{page}: never 'no listener'", "no listener" not in doc)
        ctx.check(f"{page}: says which socket and when", "no network port" in doc and "with hand-outs off it opens no socket"
                  in doc and "the loopback control socket every Halo session opens" in doc and "each worker opens its own"
                  in doc)
    from halo_harness.guest import capabilities as C
    says = next(r["says"] for r in C.RESTRICTIONS if r["name"] == "no_network_listener")
    ctx.check(f"halo_capabilities says the same, got {says!r}", "no network port" in says and "hand-outs off: none" in says)


# ---- the default: the one server, exactly the tools he allowed --------------------------------------------------------
@test
def test_the_default_server_has_none_of_the_raw_tools(ctx: Ctx):
    """`halo mcp serve` with no option: the tools of the plugin's server and nothing of the raw ones (Halo's own MCP
    client lists them). Rewritten to the truth after the check (C1-6): hand-outs are off in this home, so the list is
    halo_capabilities alone (the six with them on: the SDK test below)."""
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-default-"))
    with running_manager(_serve_config(cwd)) as mgr:
        status = next(s for s in mgr.status() if s["name"] == "halo-serve")
        ctx.check(f"connected, got {status}", status["state"] == "connected")
        names = sorted(t[1].split("__", 2)[-1] for t in mgr.all_tools())
        ctx.check(f"hand-outs off: halo_capabilities alone, got {names}", names == ["halo_capabilities"])
        ctx.check("none of the raw tools", not set(names) & set(RAW))


@test
def test_the_old_modules_own_entry_is_no_second_door_to_the_raw_tools(ctx: Ctx):
    """His decision 1 (the check's C1-1): the raw tools start only through `halo mcp serve --old-tools`, which says on
    every start that they go. The old developer entry `python -m halo_harness.mcp.serve <dir>` serves none of them: it
    says where they went, on stderr, and ends."""
    cwd = Path(tempfile.mkdtemp(prefix="halo-serve-module-"))
    cfg = {"halo-serve": McpServerConfig(name="halo-serve", type="stdio", command=sys.executable, env=_home_env(),
                                         args=["-m", "halo_harness.mcp.serve", str(cwd)])}
    with running_manager(cfg) as mgr:
        names = sorted(t[1].split("__", 2)[-1] for t in mgr.all_tools())
        ctx.check(f"no raw tool from the module's own entry, got {names}", not set(names) & set(RAW))
    env = {**os.environ, "OLLAMA_HOST": "http://127.0.0.1:9", "HALO_NO_UPDATER": "1", "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([sys.executable, "-m", "halo_harness.mcp.serve", str(cwd)], input=b"", capture_output=True,
                       cwd=str(REPO_DIR), env=env, timeout=120)
    err = p.stderr.decode("utf-8", "replace")
    ctx.check(f"it ends with a line that names the one option, got exit {p.returncode}, {err[-400:]!r}",
              p.returncode != 0 and "halo mcp serve --old-tools" in err and "deprecated" in err)


@test
def test_the_tool_list_is_exactly_what_he_allowed(ctx: Ctx):
    """Decision 5: model discovery, delegation and the caller's own jobs, and the description of this installation:
    any other name (a session, a workflow, a setting, Studio control) fails this test. Rewritten to the truth after the
    check (C1-6, rulings 5 and 11): with hand-outs off the list holds halo_capabilities alone (the five still answer
    their one line when called), so a session of a person who left hand-outs off carries one tool, not six."""
    from halo_harness.guest import server, tools
    names = [t["name"] for t in tools.tool_list()]
    ctx.check(f"the six, in order, got {names}", names == SIX)
    for hand_outs in (False, True):
        for watch in (False, True):
            got = server.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, hand_outs=hand_outs, watch=watch)
            listed = [t["name"] for t in got["result"]["tools"]]
            want = SIX if hand_outs else ["halo_capabilities"]
            ctx.check(f"tools/list (hand-outs {'on' if hand_outs else 'off'}, watch {watch}): {want}, got {listed}",
                      listed == want)
    for t in tools.tool_list():
        ctx.check(f"{t['name']}: at most 600 characters ({len(t['description'])})", len(t["description"]) <= 600)
    caps = next(t for t in tools.tool_list() if t["name"] == "halo_capabilities")
    ctx.check("halo_capabilities takes nothing and is read only",
              caps["inputSchema"] == {"type": "object", "properties": {}, "additionalProperties": False}
              and caps["annotations"]["readOnlyHint"] is True)


def _serve_in_process(home: Path, msgs: list, entry: str = "mcp") -> list:
    """server.serve (entry mcp) or the plugin's bridge.serve (entry plugin) on a fake input, its door held shut (no
    row, no socket): the replies. closing.install is recorded, never run."""
    import contextlib
    import io
    from halo_harness import closing
    from halo_harness.guest import bridge, server
    seen: list = []
    doors: list = []  # "door": `halo mcp serve` opened its row and socket; "watch": the plugin's watch opened its own
    real_install, real_start, real_bridge = closing.install, server.Door.start, bridge.GuestBridge.start
    stdin = type("In", (), {"buffer": io.BytesIO(b"".join((json.dumps(m) + "\n").encode() for m in msgs))})()
    out = io.BytesIO()
    stdout = type("Out", (), {"buffer": out, "write": lambda *_a: None, "flush": lambda *_a: None})()
    saved = sys.stdin, sys.stdout
    try:
        closing.install = lambda *a, **kw: seen.append("install")
        server.Door.start = lambda self: doors.append("door") and None
        bridge.GuestBridge.start = lambda self: doors.append("watch") and None
        sys.stdin, sys.stdout = stdin, stdout
        with contextlib.redirect_stderr(io.StringIO()):
            (server.serve if entry == "mcp" else bridge.serve)(["--project", str(home)])
    finally:
        sys.stdin, sys.stdout = saved
        closing.install, server.Door.start, bridge.GuestBridge.start = real_install, real_start, real_bridge
    got = [json.loads(x) for x in out.getvalue().decode().splitlines()]
    return got + [{"installs": seen, "doors": doors}]


@test
def test_hand_outs_off_capabilities_and_the_list_answer_every_other_tool_one_line(ctx: Ctx):
    """Decision 8, for `halo mcp serve` exactly as for the plugin: with hand-outs off the list and halo_capabilities
    answer (it says they are off and how he turns them on), every other tool answers the one plain line, nothing is
    installed or started, no host is read. After the check (C1-6): the list holds halo_capabilities alone; (C1-5,
    decision 4) `halo mcp serve` opens no row and no socket, and its answer says why Studio does not list it."""
    from tests.test_guest import _Env, _Home, _workers, _write_config
    from halo_harness.guest.hand_out import OFF_LINE
    calls = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18",
                                                                         "clientInfo": {"name": "other-client"}}},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
             {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "halo_capabilities", "arguments": {}}}]
    calls += [{"jsonrpc": "2.0", "id": 10 + i, "method": "tools/call", "params": {"name": n, "arguments": {"job_id": "x"}}}
              for i, n in enumerate(SIX[1:])]
    for entry in ("mcp", "plugin"):
        with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
            _write_config(home.path, ollama={"hosts": [{"name": "mine", "url": "http://127.0.0.1:9", "default": True}]})
            got = _serve_in_process(home.path, calls, entry)
            by_id = {g.get("id"): g for g in got if "id" in g}
            listed = [t["name"] for t in by_id[2]["result"]["tools"]]
            ctx.check(f"{entry}: the list answers halo_capabilities alone, got {listed}", listed == ["halo_capabilities"])
            caps = json.loads(by_id[3]["result"]["content"][0]["text"])
            ctx.check(f"{entry}: halo_capabilities answers, hand-outs off and how to turn them on: {caps.get('hand_outs')}",
                      by_id[3]["result"]["isError"] is False and caps["hand_outs"]["on"] is False
                      and "halo config set guest.hand_out local" in caps["hand_outs"]["turn_on"])
            ctx.check(f"{entry}: the policy local is there and off: {caps['execution_policies']}",
                      caps["execution_policies"] == [{"name": "local", "enabled": False}])
            ctx.check(f"{entry}: no host is read while hand-outs are off: {caps['hosts']}",
                      all(h["answers"] == "not known" and "hand-outs are off" in h["why"] for h in caps["hosts"]["hosts"]))
            for i, n in enumerate(SIX[1:]):
                r = by_id[10 + i]["result"]
                ctx.check(f"{entry}: {n} answers the one plain line, got {r['content'][0]['text']!r}",
                          r["isError"] is True and r["content"][0]["text"] == OFF_LINE)
            ctx.check(f"{entry}: closing.install never ran and nothing started, got {got[-1]}",
                      got[-1]["installs"] == [] and not _workers())
            ctx.check(f"{entry}: no instructions while off", "instructions" not in by_id[1]["result"])
            ctx.check(f"{entry}: `halo mcp serve` opens no row and no socket while off; the plugin's watch opens its own "
                      f"as before; got {got[-1]['doors']}", got[-1]["doors"] == ([] if entry == "mcp" else ["watch"]))
            if entry == "mcp":
                ctx.check(f"mcp: Studio shows nothing, and the answer says why, got {caps['observability']}",
                          caps["observability"]["studio_shows"] == []
                          and caps["observability"]["not_shown"] == [OFF_ROW])


OFF_ROW = "this session: with hand-outs off this server opens no socket, so Studio does not list it"


@test
def test_halo_mcp_serve_opens_its_socket_only_while_hand_outs_are_on(ctx: Ctx):
    """Decision 4 (the check's C1-5): `halo mcp serve` had no socket before this release; with hand-outs on it opens the
    one loopback control socket every Halo session opens (Studio shows the session and its hand-outs through it, and
    their Stop works), with them off none."""
    from tests.test_guest import _Env, _Home, _write_config
    init = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"clientInfo": {"name": "other-client"}}}]
    for value, want in ((None, []), ("off", []), ("local", ["door"])):
        with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
            _write_config(home.path, **({"guest": {"hand_out": value}} if value else {}))
            got = _serve_in_process(home.path, init, "mcp")
            ctx.check(f"guest.hand_out {value}: the row and socket opened {want}, got {got[-1]['doors']}",
                      got[-1]["doors"] == want)


# ---- halo_capabilities ------------------------------------------------------------------------------------------------
@test
def test_capabilities_say_what_this_installation_can_do_now(ctx: Ctx):
    """Ruling 4: the whole answer, off and on; the limits are the code's own caps; one read per host; never a worker."""
    from tests.test_guest import _Env, _Home, _mock, _said, _workers, _write_config
    from halo_harness import __version__
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    from halo_harness.guest import tools as T
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
        mock = _mock(_said("unused"))
        try:
            _write_config(home.path, guest={"hand_out": "local"},
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True},
                                            {"name": "gpu-box", "url": "http://127.0.0.1:9"}]})
            state = home.path / ".halo"
            off = C.answer(on=False, state_dir=state, env=dict(os.environ), client="other-client", watch=False, row=True)
            ctx.check(f"one short JSON answer, off: {len(json.dumps(off))} bytes", len(json.dumps(off)) <= C.MAX_BYTES)
            ctx.check(f"the contract: halo-mcp/1 and Halo's version, got {off['contract']}",
                      off["contract"] == {"name": "halo-mcp/1", "halo_version": __version__})
            ctx.check("the keys, in order", list(off) == ["contract", "hand_outs", "execution_policies", "modes",
                                                         "restrictions", "limits", "capabilities", "hosts", "observability"])
            ctx.check(f"off: the policy local off; hosts not read; got {off['hosts']}",
                      off["execution_policies"] == [{"name": "local", "enabled": False}]
                      and [h["host"] for h in off["hosts"]["hosts"]] == ["mine", "gpu-box"]
                      and not any(r.get("path") == "/api/tags" for r in mock.requests))
            before = len(mock.requests)
            on = C.answer(on=True, state_dir=state, env=dict(os.environ), client="other-client", watch=False, row=True)
            tags = [r for r in mock.requests[before:] if r.get("path") == "/api/tags"]
            ctx.check(f"on: one read of the model list per host that answers (the mock), got {len(tags)}", len(tags) == 1)
            hosts = {h["host"]: h for h in on["hosts"]["hosts"]}
            ctx.check(f"on: mine answers, gpu-box (a dead port) is left out with why, as halo_models says (C2-3); "
                      f"got {hosts} {on['hosts'].get('left_out')}",
                      hosts["mine"]["answers"] is True and "gpu-box" not in hosts
                      and on["hosts"].get("left_out") == [{"host": "gpu-box", "why": "it did not answer"}]
                      and on["hosts"]["hand_outs"] == "on" and "none_qualify" not in on["hosts"]
                      and "none_answers" not in on["hosts"])
            ctx.check(f"on: the policy local on, got {on['execution_policies']}",
                      on["execution_policies"] == [{"name": "local", "enabled": True}])
            ctx.check(f"the modes that work, each with what a worker may do: {on['modes']}",
                      [m["mode"] for m in on["modes"]] == ["none", "read_only"]
                      and "no tools" in on["modes"][0]["worker_may"] and "Read, Grep, Glob" in on["modes"][1]["worker_may"])
            want = {"jobs_at_once": H.JOBS_CAP, "jobs_per_host": H.HOST_CAP, "goal_chars": 4000, "checks": 10,
                    "check_chars": 300, "files": 50, "file_path_chars": 500, "turns": H.TURNS, "turns_max": H.TURNS_CAP,
                    "minutes": H.MINUTES, "minutes_max": H.MINUTES_CAP, "result_part_chars": H.PART,
                    "model_rows": H.MAX_ROWS, "models_answer_bytes": H.MAX_BYTES, "stop_grace_s": H.POLITE_S}
            ctx.check(f"every cap the code has, from the code, got {on['limits']}", on["limits"] == want)
            hand = T.SCHEMAS["halo_hand_out"]["properties"]
            ctx.check("the limits are the ones the tool's schema states",
                      hand["goal"]["maxLength"] == want["goal_chars"] and hand["acceptance"]["maxItems"] == want["checks"]
                      and hand["acceptance"]["items"]["maxLength"] == want["check_chars"]
                      and hand["files"]["maxItems"] == want["files"] and hand["files"]["items"]["maxLength"] == want["file_path_chars"]
                      and hand["max_turns"]["maximum"] == want["turns_max"] and hand["max_minutes"]["maximum"] == want["minutes_max"])
            rows = {c["name"]: c for c in on["capabilities"]}
            ctx.check(f"the capabilities: each thing a client can do, its tool, available, maturity; got {sorted(rows)}",
                      sorted(rows) == sorted(C.TABLE) and {c["tool"] for c in on["capabilities"]} == set(SIX)
                      and all(c["maturity"] in C.MATURITY for c in on["capabilities"]))
            ctx.check("off: only the description of the installation is available",
                      [c["name"] for c in off["capabilities"] if c["available"]] == ["describe_installation"])
            ctx.check("on: every row is available", all(c["available"] for c in on["capabilities"]))
            ctx.check("never a row validated in this build (only the coordinator sets one, against a recorded run)",
                      all(c["maturity"] == "tested" for c in on["capabilities"]))
            names = [r["name"] for r in on["restrictions"]]
            ctx.check(f"the restrictions the code enforces, got {names}",
                      names == ["one_level_of_delegation", "no_tool_servers_in_a_worker", "workers_end_with_their_server",
                                "no_network_listener", "no_write_into_the_callers_folder", "no_command_by_a_worker",
                                "own_local_models_only", "no_secret_in_a_worker", "keyed_local_hosts"])
            keyed = next((c for c in on["capabilities"] if c["name"] == "keyed_local_hosts"), {})
            ctx.check(f"3.6.0.32 C2: the policy for hosts with a key has its row, tested, never validated: {keyed}",
                      keyed.get("tool") == "halo_hand_out" and keyed.get("maturity") == "tested")
            ctx.check(f"what Studio shows of a client without the plugin, and what it does not: {on['observability']}",
                      on["observability"]["client"] == "other-client" and on["observability"]["watch"] is False
                      and any("own agents" in s and "Claude Code plugin" in s for s in on["observability"]["not_shown"]))
            plug = C.answer(on=True, state_dir=state, env=dict(os.environ), client="Claude Code", watch=True, row=True)
            ctx.check(f"the plugin's: its agents are shown, got {plug['observability']}",
                      any("agents" in s for s in plug["observability"]["studio_shows"]) and plug["observability"]["watch"] is True)
            none = C.answer(on=True, state_dir=state, env=dict(os.environ), client="other-client", watch=False, row=False)
            ctx.check(f"no row (sessions open no socket here): Studio shows nothing, got {none['observability']}",
                      none["observability"]["studio_shows"] == [] and "control.enabled" in none["observability"]["not_shown"][0])
            ctx.check("it never starts a worker", not _workers())
        finally:
            mock.stop()


@test
def test_the_limits_are_what_a_hand_out_refuses(ctx: Ctx):
    """Ruling 4, "say only what the code enforces" (the check's C1-7): each list and length cap halo_capabilities
    states is the one hand_out.task_of enforces. At the cap a request passes; one past it is refused (a list) or cut (a
    text, a number). A build whose task_of took more than the limits say turns this red."""
    from halo_harness.guest import capabilities as C
    from halo_harness.guest import hand_out as H
    lim = C.limits()
    base = {"goal": "x", "mode": "none"}
    for key, cap in (("acceptance", lim["checks"]), ("files", lim["files"])):
        task, why = H.task_of({**base, key: [f"item {i}" for i in range(cap)]})
        ctx.check(f"{key}: {cap} pass, got {why!r}", task is not None and len(task[key]) == cap)
        task, why = H.task_of({**base, key: [f"item {i}" for i in range(cap + 1)]})
        ctx.check(f"{key}: {cap + 1} are refused with one line, got {why!r}", task is None and why and "\n" not in why)
    for key, cap in (("acceptance", lim["check_chars"]), ("files", lim["file_path_chars"])):
        task, _ = H.task_of({**base, key: ["c" * (cap + 7)]})
        ctx.check(f"{key}: each cut at {cap} characters, got {len(task[key][0])}", len(task[key][0]) == cap)
    task, _ = H.task_of({**base, "goal": "g" * (lim["goal_chars"] + 7)})
    ctx.check(f"the goal is cut at {lim['goal_chars']}, got {len(task['goal'])}", len(task["goal"]) == lim["goal_chars"])
    task, _ = H.task_of({**base, "max_turns": 10_000, "max_minutes": 10_000})
    ctx.check(f"turns and minutes stop at their caps, got {task['turns']} {task['minutes']}",
              task["turns"] == lim["turns_max"] and task["minutes"] == lim["minutes_max"])
    task, _ = H.task_of(dict(base))
    ctx.check(f"left out: the defaults the limits name, got {task['turns']} {task['minutes']}",
              task["turns"] == lim["turns"] and task["minutes"] == lim["minutes"])


@test
def test_a_refused_command_names_the_client_never_claude_code(ctx: Ctx):
    """Ruling 6 (the check's C1-4): the control socket of a `halo mcp serve` session answers a command that would send
    into a session (submit, interrupt, set_mode, ...) with a line that names its client; the plugin's line, Claude
    Code's, is word for word as before."""
    from halo_harness.guest import WATCH_ONLY_LINE
    from halo_harness.guest.server import GuestHandle, GuestSession
    from halo_harness.remote import protocol
    from halo_harness.remote.base import HandleError
    ctx.check("the plugin's line, word for word", WATCH_ONLY_LINE == "watch only: Halo shows this Claude Code session and "
                                                                     "sends nothing into it")
    for client, want in (("other-client", "watch only: Halo shows this other-client session and sends nothing into it"),
                         ("Claude Code", WATCH_ONLY_LINE)):
        h = GuestHandle(GuestSession("guest-1-2", client), REPO_DIR, 7)
        for cmd in ("submit", "interrupt", "set_mode", "run_slash"):
            try:
                protocol.run_cmd(h, {"cmd": cmd, "text": "x", "mode": "plan"}, None)
                said = None
            except HandleError as e:
                said = str(e)
            ctx.check(f"{client}: {cmd} over the socket answers {want!r}, got {said!r}", said == want)
        for fn in (lambda: h.submit("x"), lambda: h.tail(5)):
            try:
                fn()
                said = None
            except HandleError as e:
                said = str(e)
            ctx.check(f"{client}: the handle's own refusal, got {said!r}", said == want)


@test
def test_the_restrictions_are_each_proved_by_a_test_that_exists(ctx: Ctx):
    """Say only what the code enforces: each restriction names the tests that drive it, and each named test exists."""
    from halo_harness.guest import capabilities as C
    src = {p.name: p.read_text(encoding="utf-8") for p in (REPO_DIR / "tests").glob("test_*.py")}
    for r in C.RESTRICTIONS:
        ctx.check(f"{r['name']}: proved by at least one test", bool(r["proved_by"]))
        for ref in r["proved_by"]:
            module, func = ref.split("::")
            ctx.check(f"{r['name']}: {ref} exists", f"def {func}(" in src.get(module.split("/")[-1], ""))


@test
def test_the_maturity_table_is_written_by_hand_and_never_says_validated_without_a_record(ctx: Ctx):
    """"Do not advertise unavailable or unvalidated functionality as proven": the table is a literal in its module
    (never computed), every word is from the closed list, and a row `validated` needs its record (date, system, what
    was run) in that same literal. The checker is shown red on a table that breaks it."""
    from halo_harness.guest import capabilities as C
    tree = ast.parse((GUEST / "capabilities.py").read_text(encoding="utf-8"))
    node = next((n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "TABLE" for t in n.targets)), None)
    ctx.check("TABLE is assigned once, at the module's top", node is not None)
    literal = ast.literal_eval(node.value) if node is not None else None
    ctx.check("and it is a literal written by hand, the same as the module's value", literal == C.TABLE)
    ctx.check(f"the closed list, got {C.MATURITY}", C.MATURITY == ("validated", "tested", "not available"))
    ctx.check(f"the table passes its checker, got {C.problems(C.TABLE)}", C.problems(C.TABLE) == [])
    bad = {"hand_out": {"tool": "halo_hand_out", "maturity": "validated", "record": ""},
           "read_job": {"tool": "halo_job", "maturity": "proven", "record": ""},
           "stop_job": {"tool": "halo_job_stop", "maturity": "validated", "record": "it worked"}}
    said = C.problems(bad)
    ctx.check(f"validated without a record, a word not on the list, a record with no date or system: each named, got {said}",
              len(said) == 3)
    good = {"hand_out": {"tool": "halo_hand_out", "maturity": "validated",
                         "record": "2026-11-29; Windows 11, the PC; Claude Code handed one task to a local model"}}
    ctx.check("a validated row with its record passes", C.problems(good) == [])


@test
def test_a_request_that_names_another_execution_policy_is_refused(ctx: Ctx):
    from tests.test_guest import _Env, _hand_outs, _Home, _workers
    with _Home() as home, _Env(OLLAMA_HOST="http://127.0.0.1:9"):
        jobs = _hand_outs(home.path, home.path)
        for name in ("cloud", "paid", "remote", "", 3):
            job, why = jobs.start({"goal": "x", "mode": "none", "execution_policy": name})
            ctx.check(f"{name!r}: refused with one plain line, got {why!r}",
                      job is None and why.startswith("there is no execution policy") and "\n" not in why)
        job, why = jobs.start({"goal": "x", "mode": "none", "execution_policy": "local", "model": "ant:opus"})
        ctx.check(f"local passes the policy check (the model check then answers), got {why!r}",
                  job is None and "is not local" in why)
        ctx.check("nothing started", not jobs.jobs and not _workers())


@test
def test_a_worker_has_no_tool_server_and_cannot_hand_out_again(ctx: Ctx):
    """The restrictions halo_capabilities states, in the worker's own command line and environment (one level of
    delegation: with no tool server a worker has no halo_hand_out; no command; no write; nothing but local hosts)."""
    from halo_harness.guest import WORKER_MARK
    from halo_harness.guest.hand_out import argv_of, worker_env
    folder = Path(tempfile.mkdtemp(prefix="halo-serve-argv-"))
    for mode, tools in (("none", ""), ("read_only", "Read,Grep,Glob")):
        argv = argv_of("ol:qwen3:30b", folder, 12, mode, folder, "0" * 32)
        ctx.check(f"{mode}: no tool server, no plugin, no hook: --strict-mcp-config --bare, no --mcp-config; got {argv[-14:]}",
                  "--strict-mcp-config" in argv and "--bare" in argv and "--mcp-config" not in argv)
        ctx.check(f"{mode}: only this machine and his local hosts on the network (--offline)", "--offline" in argv)
        given = argv[argv.index("--tools") + 1]
        ctx.check(f"{mode}: its whole tool set is {tools!r}, no shell, no edit, no Agent; got {given!r}",
                  given == tools and not {"Bash", "PowerShell", "Write", "Edit", "Agent", "Workflow"} & set(given.split(",")))
        if mode == "read_only":
            ctx.check("read_only: in plan mode", argv[argv.index("--permission-mode") + 1] == "plan")
    env = worker_env({"PATH": "x", "ANTHROPIC_API_KEY": "k", "HTTPS_PROXY": "http://u:p@proxy"}, folder)
    ctx.check(f"its environment marks it a worker (every model it calls checked as his own) and carries no key, got "
              f"{sorted(env)}", env.get(WORKER_MARK) == "1" and "ANTHROPIC_API_KEY" not in env and "HTTPS_PROXY" not in env)


# ---- the boundary: client-independent / Claude-specific ---------------------------------------------------------------
CLIENT_INDEPENDENT = ("server.py", "tools.py", "hand_out.py", "capabilities.py", "__init__.py")
CLAUDE_SPECIFIC = ("bridge", "feed", "note", "install")


def _guest_imports(path: Path) -> set:
    """Every module of halo_harness.guest a file imports, at its top or inside a function."""
    out = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.module:
            if n.module == "halo_harness.guest" or (n.level == 1 and not n.module):
                out |= {a.name for a in n.names}
            elif n.module.startswith("halo_harness.guest."):
                out.add(n.module.split(".")[2])
            elif n.level == 1:
                out.add(n.module.split(".")[0])
        elif isinstance(n, ast.Import):
            out |= {a.name.split(".")[2] for a in n.names if a.name.startswith("halo_harness.guest.")}
    return out


@test
def test_the_client_independent_side_imports_nothing_claude_specific(ctx: Ctx):
    """His section 1: the server, the capability contract, the tools, the jobs and the worker do not depend on the
    plugin install, the hooks or the Claude Code session watch. Read in the source, and in a running `halo mcp serve`."""
    for name in CLIENT_INDEPENDENT:
        got = _guest_imports(GUEST / name) & set(CLAUDE_SPECIFIC)
        ctx.check(f"{name} imports none of {CLAUDE_SPECIFIC}, got {sorted(got)}", not got)
    cli = ast.parse((REPO_DIR / "halo_harness" / "mcp_cli.py").read_text(encoding="utf-8"))
    serve = next(n for n in cli.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_serve")
    mods = {n.module for n in ast.walk(serve) if isinstance(n, ast.ImportFrom)}
    ctx.check(f"`halo mcp serve` starts guest.server, never the plugin's entry, got {sorted(mods)}",
              "halo_harness.guest.server" in mods and not any(m.split(".")[-1] in CLAUDE_SPECIFIC for m in mods if m))
    probe = ("import sys, io\n"
             "sys.stdin = type('I', (), {'buffer': io.BytesIO(b'')})()\n"
             "from halo_harness.mcp_cli import cmd_mcp\n"
             "cmd_mcp(['serve', '--cwd', sys.argv[1]])\n"
             "print(sorted(m for m in sys.modules if m.startswith('halo_harness.guest')), file=sys.stderr)\n")
    home = Path(tempfile.mkdtemp(prefix="halo-serve-imports-"))
    env = {**os.environ, "BRIDGE_TEST_HOME": str(home), "OLLAMA_HOST": "http://127.0.0.1:9", "HALO_NO_UPDATER": "1"}
    env.pop("BRIDGE_STATE_DIR", None)
    p = subprocess.run([sys.executable, "-c", probe, str(home)], capture_output=True, cwd=str(REPO_DIR), env=env, timeout=120)
    loaded = (p.stderr.decode("utf-8", "replace").strip().splitlines() or [""])[-1]
    ctx.check(f"a running `halo mcp serve` loaded none of the Claude-specific modules, got {loaded}",
              "halo_harness.guest.server" in loaded and not any(f"halo_harness.guest.{m}'" in loaded for m in CLAUDE_SPECIFIC))


# ---- any client: a client implementation Halo did not write ------------------------------------------------------------
def _sdk_drive(home: Path, project: Path, mock_url: str, script, seconds: float = 300.0):
    """The MCP SDK's own client (`mcp.ClientSession` over `mcp.client.stdio`: not Halo's code) starts `halo mcp serve`
    as its child and runs `script(session)`; the server's end is the SDK's (its input closed)."""
    import anyio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    import mcp.types as types
    from tests.test_guest import _bridge_env
    params = StdioServerParameters(command=sys.executable, args=["-m", "halo_harness", "mcp", "serve", "--cwd", str(project)],
                                   env=_bridge_env(home, mock_url), cwd=str(REPO_DIR))
    out: dict = {}

    async def main():
        with anyio.fail_after(seconds):
            with open(home / "server.err", "w", encoding="utf-8") as err:
                async with stdio_client(params, errlog=err) as (r, w):
                    async with ClientSession(r, w, client_info=types.Implementation(name="other-client", version="1.0")) as s:
                        out["init"] = await s.initialize()
                        await script(s, out)
    anyio.run(main)
    return out


def _text_of(result) -> "dict | str":
    text = "".join(getattr(c, "text", "") or "" for c in (result.content or []))
    try:
        return json.loads(text)
    except ValueError:
        return text


@test
def test_any_mcp_client_uses_halo_mcp_serve_end_to_end_and_studio_says_what_it_is(ctx: Ctx):
    """Rulings 6 and 7: a client that is not Claude Code (no plugin, no hooks, its own name in `initialize`) and whose
    code is not Halo's starts `halo mcp serve` over a fake Ollama: it lists the tools, reads capabilities, hands out,
    reads the job and its result in parts, stops a second job, and ends the server. Studio's row is named by the
    client's own name (never "Claude Code"), the worker is a row under its main, the socket is loopback only."""
    import threading
    import time
    from tests.test_guest import (GONE_S, _end_pid, _gone, _Home, _job_files, _mock, _said, _slow, _wait_worker,
                                  _workers, _write_config)
    from halo_harness.remote import registry
    from halo_harness.remote.client import ControlClient, default_token_for
    stop = threading.Event()
    with _Home() as home:
        mock = _mock(_said("Hello from the local model"), _slow(stop, 300.0))
        seen: dict = {}
        try:
            _write_config(home.path, guest={"hand_out": "local"}, model="ol:qwen3:30b",
                          ollama={"hosts": [{"name": "mine", "url": mock.base_url, "default": True}]})
            project = home.path / "proj"
            project.mkdir()

            def studio():
                rows = [r for r in registry.list_live() if isinstance(r, dict) and r.get("kind") == "guest"]
                if len(rows) != 1:
                    return {"rows": rows}
                row = rows[0]
                client = ControlClient(str(row.get("endpoint") or ""), default_token_for(row), timeout=5.0)
                try:
                    agents = (client.call("agents").get("result") or {}).get("agents") or []
                    status = client.call("status").get("result") or {}
                finally:
                    client.close()
                return {"row": row, "agents": agents, "status": status}

            async def script(s, out):
                out["tools"] = [t.name for t in (await s.list_tools()).tools]
                out["caps"] = _text_of(await s.call_tool("halo_capabilities", {}))
                started = _text_of(await s.call_tool("halo_hand_out", {"goal": "Say hello", "mode": "none", "wait": False}))
                out["started"] = started
                jid = started["job_id"] if isinstance(started, dict) else ""
                end = time.monotonic() + 180
                while time.monotonic() < end:
                    state = _text_of(await s.call_tool("halo_job", {"job_id": jid}))
                    if not isinstance(state, dict) or state.get("state") != "running":
                        break
                    import anyio
                    await anyio.sleep(0.5)
                out["state"] = state
                out["result"] = _text_of(await s.call_tool("halo_job_result", {"job_id": jid, "part": 1}))
                import anyio
                out["studio"] = await anyio.to_thread.run_sync(studio)
                second = _text_of(await s.call_tool("halo_hand_out", {"goal": "Never ends", "mode": "none", "wait": False}))
                second = second if isinstance(second, dict) else {}
                out["second"] = second
                worker = await anyio.to_thread.run_sync(lambda: _wait_worker(60))
                out["worker"] = worker
                out["stop"] = _text_of(await s.call_tool("halo_job_stop", {"job_id": second.get("job_id", "")}))
                out["gone"] = worker is not None and await anyio.to_thread.run_sync(lambda: _gone(worker, GONE_S))
                out["after_stop"] = _text_of(await s.call_tool("halo_job", {"job_id": second.get("job_id", "")}))

            seen = _sdk_drive(home.path, project, mock.base_url, script)
            info = seen["init"].server_info
            ctx.check(f"initialize: the server, its name, and words for any client, got {info}",
                      info.name == "halo-guest" and "Claude Code" not in (seen["init"].instructions or "")
                      and "turned hand-outs on" in (seen["init"].instructions or ""))
            ctx.check(f"the six tools, got {seen.get('tools')}", seen.get("tools") == SIX)
            caps = seen.get("caps") or {}
            ctx.check(f"capabilities: hand-outs on, the host answers, the client named; got {caps.get('hosts')} "
                      f"{caps.get('observability')}",
                      caps.get("hand_outs", {}).get("on") is True and caps["hosts"]["hosts"][0]["answers"] is True
                      and caps["observability"]["client"] == "other-client")
            ctx.check(f"the job ran to done, got {seen.get('state')}", (seen.get("state") or {}).get("state") == "done")
            res = seen.get("result") or {}
            ctx.check(f"its result in parts: the text, part 1 of 1; got {res.get('summary')!r} {res.get('parts')}",
                      res.get("summary") == "Hello from the local model" and res.get("part") == 1 and res.get("parts") == 1)
            st = seen.get("studio") or {}
            row = st.get("row") or {}
            ctx.check(f"Studio's row: a guest session named by the client, never Claude Code; got {row.get('title')!r} "
                      f"{row.get('parent')!r}",
                      row.get("title") == "other-client" and str(row.get("parent") or "").startswith("mcp-client:")
                      and (st.get("status") or {}).get("title") == "other-client")
            main = next((a for a in st.get("agents") or [] if not a.get("parent")), {})
            workers = [a for a in st.get("agents") or [] if a.get("kind") == "halo-worker"]
            ctx.check(f"its main row is the client, never Claude Code; the worker a row under it; got {main.get('role')!r} "
                      f"{[(w.get('name'), w.get('parent'), w.get('state')) for w in workers]}",
                      main.get("role") == "other-client" and len(workers) == 1 and workers[0].get("parent") == "main"
                      and workers[0].get("state") == "done")
            ep = str(row.get("endpoint") or "")
            ctx.check(f"the one socket is the loopback control socket every session opens, got {ep!r}",
                      ep.startswith(("tcp:127.0.0.1:", "unix:", "pipe:")) or ep.startswith("/") or "\\\\.\\pipe\\" in ep)
            ctx.check(f"no spool of the Claude Code session watch for a generic client, got "
                      f"{sorted(p.name for p in (home.path / '.halo' / 'run' / 'guest').glob('*'))}",
                      not list((home.path / ".halo" / "run" / "guest").glob("*.jsonl")))
            w = seen.get("worker") or {}
            cmd = " ".join(str(x) for x in (w.get("cmd") or [])) if isinstance(w.get("cmd"), list) else str(w.get("cmd") or "")
            ctx.check(f"the second job's worker: the sealed run, no tool server, his local model; got {cmd[-300:]!r}",
                      bool(w) and "--strict-mcp-config" in cmd and "--bare" in cmd and "--offline" in cmd
                      and "ol:qwen3:30b" in cmd)
            ctx.check(f"halo_job_stop: asked, the worker gone within {GONE_S:.0f} s, the job stopped; got {seen.get('stop')} "
                      f"{(seen.get('after_stop') or {}).get('state')}",
                      "stop is asked" in str((seen.get("stop") or {}).get("said")) and seen.get("gone") is True)
            end = time.monotonic() + 30
            while time.monotonic() < end and (_job_files(home.path) or [r for r in registry.list_live() if r.get("kind") == "guest"]):
                time.sleep(0.2)
            ctx.check(f"the server's end (its input closed): no row, no job file, no worker; got "
                      f"{_job_files(home.path)} {_workers()}",
                      not _job_files(home.path) and not [r for r in registry.list_live() if r.get("kind") == "guest"]
                      and not [r for r in _workers() if _gone(r, 0.1) is False])
        finally:
            stop.set()
            _end_pid(seen.get("worker") if isinstance(seen, dict) else None)
            mock.stop()


@test
def test_halo_guest_status_and_doctor_never_call_another_clients_session_claude_code(ctx: Ctx):
    """A row of `halo mcp serve` (parent `mcp-client:`) is printed by its client's name, and the doctor's Claude Code
    row counts only the plugin's sessions; the plugin's lines are as they were."""
    import contextlib
    import io
    from tests.test_guest import _Home
    from halo_harness.guest import install
    rows = [{"kind": "guest", "title": "other-client", "parent": "mcp-client:7", "cwd": "/w/a", "endpoint": "x"},
            {"kind": "guest", "title": "Claude Code", "parent": "claude-code:8", "cwd": "/w/b", "endpoint": "y"}]
    real = install.bridges, install.guest_status
    with _Home() as home:
        try:
            install.bridges = lambda: rows
            install.guest_status = lambda r: {"dropped": 0, "hand_out": "local", "jobs": []}
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                install.cmd_status([])
            text = out.getvalue()
            ctx.check(f"the other client by its name, the plugin's as before; got {text!r}",
                      "other-client session shown, watch only (halo mcp serve): /w/a" in text
                      and "Claude Code session shown, watch only: /w/b (claude-code:8)" in text
                      and "Claude Code session shown, watch only: /w/a" not in text)
            install.plugin_root().mkdir(parents=True, exist_ok=True)
            line = install.doctor_line()
            ctx.check(f"doctor: one Claude Code session (the plugin's), got {line!r}", "1 session shown now" in line)
        finally:
            install.bridges, install.guest_status = real


@test
def test_a_client_is_named_by_what_it_says_and_only_claude_code_is_claude_code(ctx: Ctx):
    from halo_harness.guest.server import CLIENT, client_of
    cases = [({"name": "claude-code", "version": "2"}, "Claude Code"), ({"name": "x", "title": "Claude Code"}, "Claude Code"),
             ({"name": "other-client"}, "other-client"), ({"name": "  my\tclient \n"}, "my client"), ({}, CLIENT),
             (None, CLIENT), ({"name": "c" * 90}, "c" * 40), ({"name": "a\x07b"}, "ab")]
    for info, want in cases:
        ctx.check(f"{info!r} -> {want!r}, got {client_of(info)!r}", client_of(info) == want)
    ctx.check(f"a client that names itself nothing: {CLIENT!r}", CLIENT == "MCP client")


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
