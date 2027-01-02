"""tests.test_chatgpt_limits -- Halo 3.6.0.51: a ChatGPT plan's models serve this Halo's own sessions only (OpenAI's
Sign in with ChatGPT terms, section 3.1). Every door that would hand one to something else answers the one sentence:
a guest's hand-out (the MCP tool halo_hand_out), a hand-out worker, a host or peer operation naming a model, and the
Anthropic-compatible routing table; and an isolated lane stops on one, never carrying the refresh token in.
RUN ONLY AGAINST A STAND-IN: nothing here signs in or calls out.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all

test, TESTS = new_registry()
REF = "chatgpt:gpt-standin-1"


def _sentence() -> str:
    from halo_harness.providers.chatgpt_config import PLAN_ONLY
    return PLAN_ONLY


@test
def test_the_sentence(ctx: Ctx):
    s = _sentence()
    ctx.check(f"one sentence naming OpenAI's program, got {s!r}", s.count(". ") == 0 and s.endswith(".")
              and "own sessions only" in s and "OpenAI" in s)


@test
def test_a_guest_hand_out_is_refused(ctx: Ctx):
    from halo_harness.guest.hand_out import choose
    state = Path(tempfile.mkdtemp(prefix="halo-chatgpt-limits-"))
    ref, parsed, why = choose(REF, state, env={})
    ctx.check(f"halo_hand_out refuses a chatgpt: model with the sentence, got {why!r}",
              ref == "" and parsed is None and why == _sentence())
    ref, parsed, why = choose("chatgpt:", state, env={})
    ctx.check(f"even a bare prefix, got {why!r}", why == _sentence())


@test
def test_a_hand_out_worker_is_refused(ctx: Ctx):
    from halo_harness.guest import WORKER_MARK, worker_refuses
    from halo_harness.model import hand_out_why, parse_model_ref
    ref = parse_model_ref(REF)
    ctx.check("the hand-out test says the sentence", hand_out_why(ref) == _sentence())
    old = os.environ.get(WORKER_MARK)
    os.environ[WORKER_MARK] = "1"
    try:
        ctx.check("a hand-out worker refuses to call it", worker_refuses(ref) is True)
    finally:
        if old is None:
            os.environ.pop(WORKER_MARK, None)
        else:
            os.environ[WORKER_MARK] = old
    ctx.check("outside a worker nothing changes (his own sessions use it)", worker_refuses(ref) is False)


@test
def test_host_and_peer_operations_are_refused(ctx: Ctx):
    from halo_harness.host.ops import table, validate
    ops = [op for op in table().values() if "model" in op.params]
    ctx.check(f"operations that name a model exist, got {len(ops)}", len(ops) > 0)
    for op in ops:
        params = {k: (REF if k == "model" else ("box" if k == "host" else 11434 if k == "port" else 1))
                  for k in op.params}
        _clean, problems = validate(op, params)
        ctx.check(f"{op.name}: the sentence, got {problems!r}", any(_sentence() in p for p in problems))
    _c, problems = validate(ops[0], {k: ("qwen3:8b" if k == "model" else "box" if k == "host" else 11434)
                                     for k in ops[0].params})
    ctx.check("a local model name is not refused by this", not any(_sentence() in p for p in problems))


@test
def test_the_served_routing_table_is_refused(ctx: Ctx):
    from halo_harness.providers.routing import InvalidModelError, route_model
    try:
        route_model(REF, {}, None)
        ctx.check("refused", False)
    except InvalidModelError as e:
        ctx.check(f"the sentence, got {e}", str(e) == _sentence())
    try:
        route_model("claude-sonnet", {"x-bridge-main": REF}, None)
        ctx.check("an alias naming one is refused", False)
    except InvalidModelError as e:
        ctx.check(f"an alias naming one is refused, got {e}", str(e) == _sentence())


@test
def test_the_guest_model_list_never_offers_one(ctx: Ctx):
    """halo_models (guest/hand_out.models) is built from Ollama hosts only: with a ChatGPT sign-in in a scratch home
    and no Ollama host, it lists no chatgpt: row."""
    from tests.helpers.chatgpt_rig import ChatGPTRig
    with ChatGPTRig() as r:
        r.signin()
        from halo_harness.config.paths import bridge_home
        from halo_harness.guest.hand_out import models
        got = models(bridge_home(), env={"OLLAMA_HOST": "http://127.0.0.1:9"})
        refs = [str(m.get("ref")) for m in got.get("models") or []]
        ctx.check(f"no chatgpt: model offered to a guest, got {refs}", not any(x.startswith("chatgpt:") for x in refs))


@test
def test_an_isolated_lane_never_gets_the_plan(ctx: Ctx):
    """An isolated (container) lane on a chatgpt: model stops with one line before anything starts; and a lane on
    another model never carries the refresh token into the sandbox, even when its isolation's env names it. No docker
    runs: the worker's runner is a recorder."""
    from halo_harness.isolation.lane import PLAN_NOT_ISOLATED
    from halo_harness.orchestra.adapters import spawn_worker
    from tests.helpers.isolation_rig import IsoEnv, Recorder, run_with_lane
    name = "HALO_SECRET_CHATGPT_REFRESH"
    value = "rt-" + "standin-" + "isolation-1"
    with IsoEnv() as e:
        e.tool("docker")
        e.lineup("boxed", {"agents": [{"agent": "coder", "role": "main"}],
                           "isolation": {"mode": "container", "image": "halo-test:1", "env": [name]}})
        e.bio("coder", {})
        old = os.environ.get(name)
        os.environ[name] = value
        try:
            _repo, run_dir, lane = run_with_lane(lineup="boxed")
            rec = Recorder()
            got = spawn_worker(REF, run_dir=run_dir, runner=rec)(lane)
            ctx.check(f"a chatgpt: lane stops with the line, got {got!r}",
                      got == {"ok": False, "error": PLAN_NOT_ISOLATED} and not rec.calls)
            _repo, run_dir, lane = run_with_lane(lineup="boxed")
            rec = Recorder()
            got = spawn_worker("or:cheap/model", run_dir=run_dir, runner=rec)(lane)
            argv, env = rec.calls[0]["argv"], rec.calls[0]["env"]
            ctx.check(f"another model runs, got {got!r}", got.get("ok") is True)
            ctx.check("the refresh token's name is not passed into the container", ["-e", name] not in
                      [argv[i:i + 2] for i in range(len(argv) - 1)])
            ctx.check("and its value is not in the sandbox's environment or argv",
                      env.get(name) is None and not any(value in a for a in argv))
            state = Path(run_dir) / "state-2"
            seeded = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in state.rglob("*") if p.is_file())
            ctx.check("nor in the seeded state folder", value not in seeded and not (state / "chatgpt").exists())
            # a secret reference of the lane's that reads the token under ANOTHER name: held back by its value
            e.lineup("boxed2", {"agents": [{"agent": "reader", "role": "main"}], "secrets": {"broker": "env"},
                                "isolation": {"mode": "container", "image": "halo-test:1"}})
            e.bio("reader", {"environment": {"secrets": [{"env": "SERVICE_TOKEN", "ref": "ENV:" + name},
                                                        {"env": "OTHER_VALUE", "ref": "ENV:OTHER_SOURCE_FOR_TEST"}]}})
            os.environ["OTHER_SOURCE_FOR_TEST"] = "another-value"
            try:
                _repo, run_dir, lane = run_with_lane(lineup="boxed2", bio="reader")
                rec = Recorder()
                got = spawn_worker("or:cheap/model", run_dir=run_dir, runner=rec)(lane)
            finally:
                os.environ.pop("OTHER_SOURCE_FOR_TEST", None)
            argv, env = rec.calls[0]["argv"], rec.calls[0]["env"]
            pairs = [argv[i:i + 2] for i in range(len(argv) - 1)]
            ctx.check(f"a lane whose secret reference reads the token under another name runs, got {got!r}",
                      got.get("ok") is True)
            ctx.check("the token is held back under that name too: no -e for it, no value anywhere",
                      ["-e", "SERVICE_TOKEN"] not in pairs and "SERVICE_TOKEN" not in env
                      and value not in env.values() and not any(value in a for a in argv))
            ctx.check("the lane's other secret still reaches it", ["-e", "OTHER_VALUE"] in pairs
                      and env.get("OTHER_VALUE") == "another-value")
        finally:
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old
    with IsoEnv() as e:  # the bio's own model, with no --model
        e.tool("docker")
        e.lineup("boxed", {"agents": [{"agent": "coder", "role": "main"}], "isolation": "container"})
        e.bio("coder", {"models": {"preference": REF}})
        _repo, run_dir, lane = run_with_lane(lineup="boxed", bio="coder")
        rec = Recorder()
        got = spawn_worker(None, run_dir=run_dir, runner=rec)(lane)
        ctx.check(f"a bio on a chatgpt: model stops too, got {got!r}",
                  got.get("error") == PLAN_NOT_ISOLATED and not rec.calls)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="chatgpt limits tests"))
