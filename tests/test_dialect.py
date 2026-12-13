"""tests.test_dialect -- Halo 3.3.6.0 R4 deliverable 2, the dialect record (providers/dialect.py, dialect_refine.py,
dialect_apply.py; stored at ollama.profiles["<host>|<model>"]["dialect"]) on a fixture home and profile:

1. the record from a battery profile: a weak system role -> user-turn, fences -> strip, thinking -> native and a
   reserve of at least 300, the reserve from the probes' longest answer, a printed end token -> a stop quirk,
   no tool calling -> tools_max 0, a JSON failure -> two repair attempts; each field's `from`;
2. the ledger's rules: a cut rate over 10 % of the last 20 calls raises the reserve one step, a loop seen turns the
   guard on; per ollama.steward.apply (auto writes `from: ledger`, review leaves a proposal, off nothing);
3. your edit always wins (marked `user`; the ledger never overwrites it); reset puts it back;
4. the applied body: stop quirks, the reserve floor, thinking off; the loop guard alone;
5. `halo models dialect` (--set, --reset, --json) and the Studio routes (GET / POST local/host/<n>/dialect,
   GET local/host/<n>/measured), a value that does not fit its field -> 422;
6. thinking off on a session's Ollama-native requests for that model (3.6.0.38 P1): a one-shot call reads its own
   ref's record, compaction's summary request, the session's own turn unmoved, one cached record per model, a bare
   stand-in never off; the repair call and a sub-agent's one-shot calls and summary not reached, and the docs say
   so (a fake Ollama on 127.0.0.1:0).
Run: python -m tests.test_dialect
"""
from __future__ import annotations

import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.logs_rig import LogsHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402
from tests.test_measured import BOX, _seed, profile  # noqa: E402

test, TESTS = new_registry()


def _ev(content: str, n: int = 60) -> dict:
    return {"content": content, "thinking": "", "tool_calls": [], "done_reason": "stop", "eval_count": n}


def _api(h, method, path, body=None, query=None):
    from halo_harness.studio.api import Request, dispatch
    return dispatch(Request(method=method, path=path, query=query or {}, body=body or {}, cwd=h.root, state_dir=h.state,
                            server=None))


@test
def test_the_record_from_a_profile(ctx: Ctx):
    from halo_harness.providers.dialect import from_profile, record
    with LogsHome(hosts=[BOX]) as h:
        p = profile("mute:24b", tools="no", output="prose", evidence={"json": _ev("{...}<|im_end|>", 700),
                                                                      "system": _ev("4", 3)})
        _seed(h.state, p)
        rec = record("box", "mute:24b", state_dir=h.state)
        ctx.check(f"weak system role -> user-turn (battery), got {rec['instruction_placement']} {rec['from']}",
                  rec["instruction_placement"] == "user-turn" and rec["from"]["instruction_placement"] == "battery")
        ctx.check(f"the reserve from the longest answer (700 x 2 -> 2048), got {rec['reply_reserve']}",
                  rec["reply_reserve"] == 2048)
        ctx.check(f"a printed end token is a stop quirk, got {rec['stop_quirks']}", rec["stop_quirks"] == ["<|im_end|>"]
                  and rec["from"]["stop_quirks"] == "battery")
        ctx.check(f"no tool calling -> tools_max 0, got {rec['tools_max']}", rec["tools_max"] == 0)
        ctx.check(f"a JSON failure -> two repair attempts, got {rec['json_repair']}", rec["json_repair"] == {"on": True, "attempts": 2})
        ctx.check(f"thinking -> native, got {rec['thinking']}", rec["thinking"] == "native" and rec["from"]["thinking"] == "battery")
        thinker, _src = from_profile(profile("t:27b", evidence={"json": _ev("x", 40)}))
        ctx.check(f"a thinking model's reserve is at least 300 (one step: 512), got {thinker['reply_reserve']}",
                  thinker["reply_reserve"] == 512)
        plain, src = from_profile(None)
        ctx.check(f"no profile: the defaults, from default, got {plain['instruction_placement']} {src['reply_reserve']}",
                  plain["instruction_placement"] == "system" and src["reply_reserve"] == "default"
                  and plain["loop_guard"] == {"on": False, "window": 40})


def _calls(h, model: str, n: int, cut: int = 0, loop: bool = False):
    now = time.time()
    for i in range(n):
        h.call(BOX, model, now - 200 + i, eval_tok_s=100.0, eval_count=100, kind="turn",
               done_reason="length" if i < cut else "stop", loop=loop and i == n - 1)


@test
def test_the_ledger_refines_it_per_the_apply_modes(ctx: Ctx):
    from halo_harness.providers.dialect import record, set_fields
    from halo_harness.providers.dialect_refine import refine
    from halo_harness.theme import set_config_value
    with LogsHome(hosts=[BOX]) as h:
        _seed(h.state, profile("cut:9b", reasoning="none", evidence={"json": _ev("x", 200)}))
        _calls(h, "cut:9b", 20, cut=3, loop=True)
        before = record("box", "cut:9b", state_dir=h.state)
        lines = refine("box", "cut:9b", state_dir=h.state, force=True)
        after = record("box", "cut:9b", state_dir=h.state)
        ctx.check(f"3 of 20 cut (15 %): the reserve one step up, got {before['reply_reserve']} -> {after['reply_reserve']}",
                  before["reply_reserve"] == 512 and after["reply_reserve"] == 1024 and after["from"]["reply_reserve"] == "ledger")
        ctx.check(f"a loop seen turns the guard on, got {after['loop_guard']}", after["loop_guard"]["on"] is True
                  and after["from"]["loop_guard"] == "ledger")
        ctx.check(f"each change said in one line, got {lines}", len(lines) == 2 and "3 of its last 20 replies were cut" in lines[0])
        ctx.check("refined at most once a minute", refine("box", "cut:9b", state_dir=h.state) == [])
        set_fields("box", "cut:9b", {"reply_reserve": 768}, by="user")
        _calls(h, "cut:9b", 20, cut=10)
        refine("box", "cut:9b", state_dir=h.state, force=True)
        mine = record("box", "cut:9b", state_dir=h.state)
        ctx.check(f"your edit wins: the ledger never raises a reserve you set, got {mine['reply_reserve']} {mine['from']}",
                  mine["reply_reserve"] == 768 and mine["from"]["reply_reserve"] == "user")
        _seed(h.state, profile("rev:9b", reasoning="none", evidence={"json": _ev("x", 200)}))
        _calls(h, "rev:9b", 20, cut=5)
        set_config_value("ollama.steward.apply", "review")
        said = refine("box", "rev:9b", state_dir=h.state, force=True)
        from halo_harness.ollama_steward.steward import read_journal
        props = [r for r in read_journal(h.state) if r.get("kind") == "proposal" and r.get("field") == "dialect"]
        ctx.check(f"review: a proposal, the record unchanged, got {said} {len(props)}",
                  "proposed" in said[0] and len(props) == 1 and record("box", "rev:9b", state_dir=h.state)["reply_reserve"] == 512
                  and props[0]["to"]["reply_reserve"] == 1024)
        set_config_value("ollama.steward.apply", "off")
        ctx.check("off: nothing", refine("box", "rev:9b", state_dir=h.state, force=True) == [])


@test
def test_the_applied_body_and_the_loop_guard(ctx: Ctx):
    from halo_harness.providers.dialect import set_fields
    from halo_harness.providers.dialect_apply import LoopGuard, apply_body, repair_attempts, strips
    with LogsHome(hosts=[BOX]) as h:
        _seed(h.state, profile("b:9b", reasoning="none", evidence={"json": _ev("ok<|eot_id|>", 900)}))
        set_fields("box", "b:9b", {"thinking": "off", "json_repair": {"on": False, "attempts": 1}, "strip_fences": False},
                   by="user")
        from halo_harness.model import parse_model_ref
        s = SimpleNamespace(model_ref=parse_model_ref("ol:b:9b@box"), state_dir=h.state, turn_count=1, settings=None,
                            route=SimpleNamespace(dialect="ollama"))
        body = apply_body(s, {"model": "b:9b", "options": {"num_ctx": 32768, "num_predict": 1024, "stop": ["</x>"]}})
        ctx.check(f"stop quirks added, the battery's reserve (2048) as a floor, think false, got {body}",
                  body["options"]["stop"] == ["</x>", "<|eot_id|>"] and body["options"]["num_predict"] == 2048
                  and body["think"] is False)
        kept = apply_body(s, {"model": "b:9b", "think": True, "options": {"num_predict": 4096}})
        ctx.check("a think the request set stays; a larger reserve stays", kept["think"] is True
                  and kept["options"]["num_predict"] == 4096)
        ctx.check("repair off -> 0 attempts; strip_fences off", repair_attempts(s) == 0 and strips(s) is False)
        cloud = SimpleNamespace(model_ref=parse_model_ref("or:anthropic/claude-haiku-4.5"), state_dir=h.state,
                                turn_count=1, settings=None)
        ctx.check("a cloud model's body is untouched", apply_body(cloud, {"max_tokens": 10}) == {"max_tokens": 10})
    g, words = LoopGuard(40), " ".join(f"w{i}" for i in range(40)) + " "
    got = None
    text = "Intro. " + words * 4
    for i in range(0, len(text), 25):
        got = g.feed(text[i:i + 25]) or got
        if got:
            break
    ctx.check(f"the same 40-token span three times stops it, the text cut after the first span, got {got} "
              f"{text[:g.cut_at][-12:]!r}", got == "stop" and g.cut_at is not None and "w39" in text[:g.cut_at])
    watch = LoopGuard(40, stop=False)
    ctx.check("a guard that is off only marks it", watch.feed(text) == "seen")
    ctx.check("ordinary prose never trips it", LoopGuard(40).feed(" ".join(f"t{i}" for i in range(600))) is None)


@test
def test_the_cli_and_the_studio_routes(ctx: Ctx):
    import json
    from halo_harness.catalog_cli import cmd_models
    with LogsHome(hosts=[BOX]) as h:
        _seed(h.state, profile("c:30b", evidence={"json": _ev("x", 100)}))
        code, text = h.cli(cmd_models, "dialect", "ol:c:30b@box")
        ctx.check(f"each field with its from, got {code} {text!r}", code == 0 and "instructions go in: user-turn (battery)" in text
                  and "loop guard: off, 40 tokens (default)" in text)
        code, text = h.cli(cmd_models, "dialect", "c:30b", "--host", "box", "--set", "reply_reserve=4096", "--set",
                           "loop_guard=on:60", "--set", "stop_quirks=<|end|>")
        ctx.check(f"--set marks them yours, got {code} {text!r}", code == 0 and "reply reserve (tokens): 4,096 (you" not in text
                  and "reply reserve (tokens): 4,096 (user)" in text and "loop guard: on, 60 tokens (user)" in text)
        code, text = h.cli(cmd_models, "dialect", "c:30b", "--host", "box", "--set", "thinking=sometimes")
        ctx.check(f"a value that does not fit: exit 2, the field's help, got {code} {text!r}", code == 2 and "thinking:" in text)
        code, text = h.cli(cmd_models, "dialect", "c:30b", "--host", "box", "--reset", "reply_reserve", "--json")
        rec = json.loads(text[text.index("{"):])
        ctx.check(f"--reset FIELD: the battery's again, the rest still yours, got {rec['from']}",
                  rec["from"]["reply_reserve"] == "battery" and rec["from"]["loop_guard"] == "user")
        code, got = _api(h, "GET", "local/host/box/dialect", query={"model": "c:30b"})
        ctx.check(f"GET dialect: the record, the view, the cli, got {code}", code == 200 and got["record"]["loop_guard"]["window"] == 60
                  and any(f["field"] == "tools_max" for f in got["view"]["fields"]) and got["cli"].startswith("halo models dialect"))
        code, got = _api(h, "POST", "local/host/box/dialect", body={"model": "c:30b", "set": {"instruction_placement": "system"}})
        ctx.check(f"POST set: yours, the cli line, got {code} {got.get('cli')}", code == 200
                  and got["record"]["instruction_placement"] == "system" and got["record"]["from"]["instruction_placement"] == "user"
                  and "--set instruction_placement=system" in got["cli"])
        code, got = _api(h, "POST", "local/host/box/dialect", body={"model": "c:30b", "set": {"reply_reserve": -3}})
        ctx.check(f"a bad value: 422 with the problem, got {code}", code == 422 and "reply_reserve" in got["error"])
        code, got = _api(h, "POST", "local/host/box/dialect", body={"model": "c:30b", "reset": ""})
        ctx.check(f"reset every field, got {got['record']['from']}", code == 200 and "user" not in got["record"]["from"].values())
        code, got = _api(h, "GET", "local/host/box/measured", query={"model": "c:30b"})
        ctx.check(f"GET measured, got {code} {got.get('lines')}", code == 200 and got["cli"] == "halo models measured c:30b --host box"
                  and any("187.5 tok/s" in x for x in got["lines"]))
        ctx.check("an unknown host: 404", _api(h, "GET", "local/host/nope/dialect", query={"model": "x"})[0] == 404)
        ctx.check("no model: 422", _api(h, "GET", "local/host/box/dialect")[0] == 422)


# ---- 3.6.0.38 P1: the dialect's thinking off reaches a session's Ollama-native requests for that model ---------

@contextmanager
def _ollama_session(own: str, *, small=None, records=None, think=None, effort=None):
    """(session, mock): a session built the way `halo -p` builds one (headless.build_session, real settings) on
    `ol:<own>` of a fake Ollama on 127.0.0.1:0 whose models all think; `records` {model: thinking} are stored as the
    user's dialect edits, `think` is `models.think`, `small` the session's small model."""
    import os
    from halo_harness import headless
    from halo_harness.providers.dialect import set_fields
    from tests.helpers.mock_ollama import MockUpstream, _finish_chat
    from tests.helpers.steward_seed import Home
    names = [own] + ([small] if small else [])

    def scn(handler, body):
        _finish_chat(handler, [{"message": {"role": "assistant", "content": "ok"}, "done": False},
                               {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop",
                                "prompt_eval_count": 20, "eval_count": 2, "eval_duration": 1000,
                                "prompt_eval_duration": 1000}])

    tags = {"models": [{"name": n, "model": n, "size": 1000, "digest": f"sha256:a{i}", "details": {
        "family": "qwen3", "parameter_size": "1B", "quantization_level": "Q4_0"}} for i, n in enumerate(names)]}
    show = {n: {"capabilities": ["completion", "thinking"], "details": {"family": "qwen3"},
                "model_info": {"qwen3.context_length": 32768}} for n in names}
    extra = {"ollama": {"auto_calibrate": False}, **({"models": {"think": think}} if think else {})}
    mock = MockUpstream(scenarios={n: scn for n in names}, tags_response=tags, show_responses=show).start()
    build = None
    try:
        with Home(hosts=[{"name": "loop", "url": mock.base_url}], extra=extra) as h:
            os.environ["OLLAMA_HOST"] = mock.base_url
            for model, thinking in (records or {}).items():
                set_fields("loop", model, {"thinking": thinking}, by="user")
            build = headless.build_session(cwd=h.root, model_ref_raw=f"ol:{own}", bare=True, print_mode=True,
                                           small_model_ref_raw=f"ol:{small}" if small else None, max_turns=1,
                                           effort=effort)
            yield build.session, mock
    finally:
        if build is not None and build.mcp_manager is not None:
            build.mcp_manager.close_all()
        mock.stop()


def _chats(mock) -> list:
    return [r["body"] for r in mock.requests if r["path"] == "/api/chat"]


@test
def test_a_one_shot_call_reads_the_dialect_record_of_its_own_ref(ctx: Ctx):
    """A one-shot call on a model other than the session's (a hook's, the judge's, the next-prompt guess) is sent what
    THAT model's record says, never the session's model's."""
    with _ollama_session("own-mock:1b", small="other-mock:1b",
                         records={"own-mock:1b": "native", "other-mock:1b": "off"}) as (s, mock):
        s.call_small_model(system_text="judge", user_text="the answer", max_tokens=200)
        chats = _chats(mock)
    ctx.check(f"the session's model native, the one-shot's off: think false on the one-shot, got "
              f"{[(c.get('model'), c.get('think', 'ABSENT')) for c in chats]}",
              chats and chats[-1].get("model") == "other-mock:1b" and chats[-1].get("think") is False)
    with _ollama_session("own-mock:1b", small="other-mock:1b",
                         records={"own-mock:1b": "off", "other-mock:1b": "native"}) as (s, mock):
        s.call_small_model(system_text="judge", user_text="the answer", max_tokens=200)
        chats = _chats(mock)
    ctx.check(f"the session's model off, the one-shot's native: no think key, got "
              f"{[(c.get('model'), c.get('think', 'ABSENT')) for c in chats]}",
              chats and chats[-1].get("model") == "other-mock:1b" and "think" not in chats[-1])


@test
def test_the_compaction_summary_request_follows_the_dialect(ctx: Ctx):
    """Compaction's summary request (its docstring: it never asks for thinking) carries think false for a model whose
    dialect says off; a native one sends no key, as before."""
    msgs = [{"role": "user", "content": [{"type": "text", "text": "the conversation so far"}]}]
    with _ollama_session("own-mock:1b", records={"own-mock:1b": "off"}) as (s, mock):
        got = s._run_summary_call("Summarise the conversation.", msgs, [], 4096)
        chats = _chats(mock)
    ctx.check(f"off: the summary request has think false, got {got[2]} "
              f"{[c.get('think', 'ABSENT') for c in chats]}", got[2] == "ok" and chats and chats[-1].get("think") is False)
    with _ollama_session("own-mock:1b", records={"own-mock:1b": "native"}) as (s, mock):
        got = s._run_summary_call("Summarise the conversation.", msgs, [], 4096)
        chats = _chats(mock)
    ctx.check(f"native: no think key, got {[c.get('think', 'ABSENT') for c in chats]}",
              got[2] == "ok" and chats and "think" not in chats[-1])


@test
def test_the_sessions_own_turn_is_sent_what_it_was_sent_before(ctx: Ctx):
    """The own turn's body: the same keys in the same order with the same values as printed at the base of
    3.6.0.38 (a scratch script of the build), for the dialect off and native, models.think on and off, an explicit
    effort."""
    keys = ["model", "messages", "stream", "options"]
    cases = (("off", None, None, False), ("native", None, None, "ABSENT"),
             ("off", {"ol:own-mock:1b": "on"}, None, True), ("off", {"ol:own-mock:1b": "off"}, None, False),
             ("off", None, "high", True))
    for thinking, think, effort, want in cases:
        with _ollama_session("own-mock:1b", records={"own-mock:1b": thinking}, think=think, effort=effort) as (s, mock):
            for _ev in s.turn("hi"):
                pass
            chats = _chats(mock)
        body = chats[-1] if chats else {}
        ctx.check(f"{thinking} / models.think {think} / effort {effort}: keys {keys}"
                  f"{' + think' if want != 'ABSENT' else ''}, options [num_ctx, num_predict], think {want}; got "
                  f"{list(body)} {list(body.get('options') or {})} {body.get('think', 'ABSENT')}",
                  list(body) == keys + (["think"] if want != "ABSENT" else [])
                  and list(body.get("options") or {}) == ["num_ctx", "num_predict"]
                  and body.get("think", "ABSENT") == want and type(body.get("think", "ABSENT")) is type(want))


@test
def test_each_ref_has_its_own_cached_record_and_a_bare_stand_in_is_never_off(ctx: Ctx):
    """record_for(session, ref): one slot per model under the same rule as before (per model and turn); a one-shot
    on another ref never drops the session's own; thinking_off never raises: no state dir and an unreadable record
    are "not off"; a session with a state dir and no settings (a sub-agent's) has its record read."""
    import halo_harness.providers.dialect as dialect_mod
    from halo_harness.model import parse_model_ref
    from halo_harness.providers.dialect import set_fields
    from halo_harness.providers.dialect_apply import DIALECT_SLOTS, record_for, thinking_off
    with LogsHome(hosts=[BOX]) as h:
        set_fields("box", "b:9b", {"thinking": "off"}, by="user")
        own, settings = parse_model_ref("ol:b:9b@box"), SimpleNamespace(effective_env=None)
        s = SimpleNamespace(model_ref=own, state_dir=h.state, turn_count=1, settings=settings)
        real, reads = dialect_mod.record, []
        dialect_mod.record = lambda host, model, **kw: reads.append(model) or real(host, model, **kw)
        try:
            record_for(s)
            others = [parse_model_ref(f"ol:o{i}:1b@box") for i in range(DIALECT_SLOTS + 2)]
            for ref in others:
                record_for(s, ref)
            ctx.check(f"the own record and each other ref's were read once, got {reads}",
                      reads == ["b:9b"] + [r.model for r in others])
            got = thinking_off(s), thinking_off(s, others[0])
            ctx.check(f"the own record is still cached after {len(others)} other refs (no read), its off holds, "
                      f"got {got} {reads[len(others) + 1:]}", got == (True, False) and reads[len(others) + 1:]
                      == [others[0].model])
            s.turn_count = 2
            record_for(s)
            ctx.check("the next turn reads it again (an edit applies from the next turn)", reads[-1] == "b:9b")
            dialect_mod.record = lambda *a, **kw: 1 / 0
            s.turn_count = 3
            ctx.check("an unreadable record: not off, no raise", thinking_off(s) is False)
        finally:
            dialect_mod.record = real
        ctx.check("a stand-in with no settings and no state dir: not off",
                  thinking_off(SimpleNamespace(model_ref=own)) is False)
        ctx.check("a state dir and no settings (a sub-agent's session): its record is read, off",
                  thinking_off(SimpleNamespace(model_ref=own, state_dir=h.state, turn_count=1, settings=None)) is True
                  and thinking_off(SimpleNamespace(model_ref=own, state_dir=h.state, turn_count=1)) is True
                  and thinking_off(SimpleNamespace(model_ref=own, state_dir=h.state, turn_count=1), others[0]) is False)
        ctx.check("no state dir: not off",
                  thinking_off(SimpleNamespace(model_ref=own, turn_count=1, settings=settings)) is False)
        ctx.check("nothing at all: not off", thinking_off(object(), None) is False and thinking_off(None) is False)


@test
def test_a_bare_session_with_no_settings_and_no_state_dir_builds_its_body(ctx: Ctx):
    """A Session made by hand (no settings, no state dir) builds its Ollama body without raising and without think."""
    import os
    import tempfile
    from halo_harness.agent.assemble import SessionContext
    from halo_harness.agent.loop import Session
    from halo_harness.model import ModelProfile, parse_model_ref
    from halo_harness.permissions import PermissionEngine
    from halo_harness.providers.stream import ProviderCreds
    from tests.helpers.mock_ollama import MockUpstream
    from tests.helpers.steward_seed import Home
    mock = MockUpstream().start()
    try:
        with Home(hosts=[{"name": "loop", "url": mock.base_url}]):
            os.environ["OLLAMA_HOST"] = mock.base_url
            cwd = Path(tempfile.mkdtemp(prefix="dialect-bare-cwd-"))
            s = Session(cwd=cwd, model_ref=parse_model_ref("ol:qwen3:30b"),
                        model_profile=ModelProfile(context_tokens=10_000, max_output_tokens=1_000),
                        creds=ProviderCreds(base_url=mock.base_url, api_key=""), state_dir=None,
                        model_label="ol:qwen3:30b", session_context=SessionContext(cwd=cwd, model_label="ol:qwen3:30b"),
                        max_turns=1, permission_engine=PermissionEngine(mode="auto", cwd=cwd))
            body = s._build_ollama_body_for_ref(
                ref=s.model_ref, route=s.route, profile=s.provider_profile, system_text="s",
                messages=[{"role": "user", "content": [{"type": "text", "text": "hi"}]}], tools=[], effort=None,
                requested_max_tokens=256, auto_calibrate=False, effort_explicit=False)
    finally:
        mock.stop()
    ctx.check(f"built, no think, got {sorted(body)}", body.get("model") == "qwen3:30b" and "think" not in body)


@test
def test_a_sub_agents_calls_get_the_dialects_thinking_off_and_the_docs_name_the_one_request_that_does_not(ctx: Ctx):
    """A session with no settings (a sub-agent's: agent/subagent.py builds its Session with the parent's state dir and
    without them) sends think false on its compaction summary and its one-shot calls too, as on its own turns, for a
    model whose dialect says off. One Ollama-native request still carries no think: the constrained JSON repair call
    (it builds its body itself, agent/loop.py `_attempt_tool_repair_once`). The docs say exactly that, never "every"."""
    import re
    msgs = [{"role": "user", "content": [{"type": "text", "text": "the conversation so far"}]}]
    schema = {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}
    with _ollama_session("own-mock:1b", records={"own-mock:1b": "off"}) as (s, mock):
        s._attempt_tool_repair_once(tool_name="Read", schema=schema, error_message="path: required", raw_input="{}")
        s.settings = None  # what a sub-agent's Session is
        s._run_summary_call("Summarise the conversation.", msgs, [], 4096)
        s.call_small_model(system_text="judge", user_text="the answer", max_tokens=8)
        for _ev in s.turn("hi"):
            pass
        sent = [b.get("think", "ABSENT") for b in _chats(mock)]
        repair = (_chats(mock) or [{}])[0]
    ctx.check(f"the repair call: no think, got {repair.get('think', 'ABSENT')} format={'format' in repair}",
              "format" in repair and "think" not in repair)
    ctx.check(f"no settings: the summary, the one-shot and the own turn all send think false; got {sent[1:]}",
              len(sent) >= 4 and all(t is False for t in sent[1:]))
    with _ollama_session("own-mock:1b", records={"own-mock:1b": "native"}) as (s, mock):
        s.settings = None
        s._run_summary_call("Summarise the conversation.", msgs, [], 4096)
        s.call_small_model(system_text="judge", user_text="the answer", max_tokens=8)
        sent = [b.get("think", "ABSENT") for b in _chats(mock)]
    ctx.check(f"no settings, a native record: no think key on the summary or the one-shot; got {sent}",
              len(sent) >= 2 and all(t == "ABSENT" for t in sent))
    root = Path(__file__).resolve().parent.parent
    cards = (root / "docs" / "MODELS-cards.md").read_text(encoding="utf-8")
    cards = cards.split("## How Halo talks to it: the dialect record", 1)[-1].split("| Field |", 1)[0]
    pages = {"docs/MODELS-cards.md": cards}
    for rel in ("docs/GLOSSARY.md", "halo_harness/templates/glossary/GLOSSARY.md"):
        m = re.search(r"\n## dialect record\n+(.+?)\n", (root / rel).read_text(encoding="utf-8"))
        pages[rel] = m.group(1) if m else ""
    for rel, words in pages.items():
        flat = " ".join(words.split())
        ctx.check(f"{rel}: the dialect's thinking off names the repair call and a sub-agent's calls, never 'every' "
                  f"request and never 'only' a sub-agent's turns",
                  "every Ollama-native request" not in flat and "repair call" in flat and "a sub-agent's too" in flat
                  and "only on its own turns" not in flat and "only to its own turns" not in flat)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
