"""tests.test_checks_catalog -- Halo 3.2.2.0 R2: the five checks Halo offers (3.3.7.0 R5: the steward candidates)
after setup (halo_harness/checks/catalog.py, run.py; tests/test_start_checks.py until 3.4.0.0 B, when the guided
first run left for the first-run pack, whose Setup block is its row now).

1. the five rows in order, each with its what / cost / time / writes, the
   first three on by default
2. `explain`: a row per check, [x] for the ticked ones, then its detail line
3. each `run` through stubs (no model call, no network): doctor, catalog,
   hello, gym (a cloud model is named, not run)
4. `run_one` turns an unexpected error into one line; `run_many` keeps the
   order and stops when asked
5. the cost lines: hello at the catalog price, the gym per model
Run: python -m tests.test_checks_catalog
"""
from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_scoped_state_dir_once
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

ensure_scoped_state_dir_once()
test, TESTS = new_registry()


@contextmanager
def _patched(module, **values):
    saved = {k: getattr(module, k, _MISSING) for k in values}
    try:
        for k, v in values.items():
            setattr(module, k, v)
        yield
    finally:
        for k, v in saved.items():
            if v is _MISSING:
                delattr(module, k)
            else:
                setattr(module, k, v)


_MISSING = object()


def _ctx(**kw):
    from halo_harness.config.paths import bridge_home
    from halo_harness.checks.catalog import CheckCtx
    return CheckCtx(cwd=Path.cwd(), state_dir=Path(bridge_home()), **kw)


@test
def test_five_rows_in_order_with_their_defaults(ctx: Ctx):
    from halo_harness.checks import catalog as C
    ctx.check(f"the five keys in order, got {C.KEYS}", C.KEYS == ("doctor", "catalog", "hello", "steward", "gym"))
    ctx.check(f"the first three on, got {C.DEFAULT_KEYS}", C.DEFAULT_KEYS == ("doctor", "catalog", "hello"))
    fields = ("key", "title", "what", "cost", "time", "writes", "default_on", "run")
    ctx.check("every row has every field", all(all(f in c for f in fields) and callable(c["run"]) for c in C.CHECKS))
    ctx.check("doctor and catalog are free; hello one tiny call per model", C.check("doctor")["cost"] == "free"
              and C.check("catalog")["cost"].startswith("free") and C.check("hello")["cost"] == "one tiny call per model")
    ctx.check("hello says what it tests (3.6.0.36 A2f)", "every model set up" in C.check("hello")["what"]
              and "your default model, which" not in C.check("hello")["what"])
    ctx.check("the gym is minutes per model and writes its cards", "per model" in C.check("gym")["time"]
              and "~/.halo/gym/" in C.check("gym")["writes"])
    ctx.check("ordered() keeps the list's order; start is no core check (3.4.0.0 B)",
              C.ordered(["start", "doctor", "nope", "gym"]) == ["doctor", "gym"])


@test
def test_explain_is_a_row_per_check(ctx: Ctx):
    from halo_harness.checks import catalog as C
    from tests.helpers.custom_lineup import custom_lineup
    with custom_lineup():
        lines = C.explain()
    ctx.check(f"two lines per check, got {len(lines)}", len(lines) == 10)
    ctx.check(f"the defaults ticked, got {lines[::2]}", lines[::2] == ["[x] Doctor (doctor)", "[x] Model catalog (catalog)",
                                                                       "[x] Hello (hello)", "[ ] Steward candidates (steward)",
                                                                       "[ ] Model gym, quick (gym)"])
    ctx.check("each detail line: what, cost, time, writes", all(l.startswith("    ") and ". Cost: " in l and ". Time: " in l
                                                                and ". Writes: " in l for l in lines[1::2]))
    with custom_lineup():
        ctx.check("explain(keys) ticks those", C.explain(["gym"])[8].startswith("[x] Model gym"))


@test
def test_doctor_catalog_and_hello_run_through_stubs(ctx: Ctx):
    from halo_harness import doctor, init_cli
    from halo_harness.checks import catalog as C
    from halo_harness.studio import catalog_env, models_refresh
    with _patched(doctor, run_checks=lambda cwd=None: (["[OK] config", "[WARN] a note"], True)):
        ctx.check("doctor: its lines, ok", C.run_one("doctor", _ctx()) == (True, ["[OK] config", "[WARN] a note"]))
    with _patched(doctor, run_checks=lambda cwd=None: (["[MISSING] halo on PATH"], False)):
        ctx.check("doctor: a MISSING line fails it", C.run_one("doctor", _ctx()) == (False, ["[MISSING] halo on PATH"]))
    outcomes = [{"name": "openrouter", "ok": True, "line": "ok, 300 models"}, {"name": "lan", "ok": False, "line": "timed out"}]
    with _patched(models_refresh, refresh=lambda s, e, **k: {"outcomes": outcomes}), _patched(catalog_env, catalog_env=lambda cwd=None: {}):
        ok, lines = C.run_one("catalog", _ctx())
        ctx.check(f"catalog: one line per provider, ok while one came back, got {ok} {lines}", ok and lines ==
                  ["[ok] openrouter: ok, 300 models", "[!!] lan: timed out"])
        with _patched(models_refresh, refresh=lambda s, e, **k: {"outcomes": outcomes[1:]}):
            ctx.check("catalog: none came back fails it", C.run_one("catalog", _ctx())[0] is False)
        with _patched(models_refresh, refresh=lambda s, e, **k: {"outcomes": []}):
            ok, lines = C.run_one("catalog", _ctx())
            ctx.check(f"catalog: no provider says so, got {lines}", ok and "halo init" in lines[0])
    ctx.check("catalog: --no-live skips it", C.run_one("catalog", _ctx(no_live=True)) == (True, ["skipped: --no-live"]))
    seen = []
    pong = lambda m, cwd, timeout=None: (seen.append(m) or (True, f"model={m} reply='pong' cost=$0.000010"))
    with _only_these_models(), _patched(init_cli, _run_live_pong=pong):
        ctx.check("hello: the count, then the pong line", C.run_one("hello", _ctx(model="or:v/m"))[1] ==
                  ["1 of 1 model answered pong", "model=or:v/m reply='pong' cost=$0.000010"] and seen == ["or:v/m"])
        ok, lines = C.run_one("hello", _ctx(model=""))
        ctx.check(f"hello: no default model skips it, got {lines}", ok and lines[0].startswith("skipped: no default model"))
    with _only_these_models(), _patched(init_cli, _run_live_pong=lambda m, cwd, timeout=None: (False, "live call failed: boom")):
        ok, lines = C.run_one("hello", _ctx(model="or:v/m"))
        ctx.check(f"hello: no valid reply fails it, the model named, got {lines}", not ok
                  and lines[:2] == ["0 of 1 model answered pong; failed: or:v/m", "or:v/m: live call failed: boom"])
    ctx.check("hello: --no-live skips it", C.run_one("hello", _ctx(model="or:v/m", no_live=True))[1] == ["skipped: --no-live"])


@contextmanager
def _only_these_models(pinned=None, providers=()):
    """3.6.0.36 A2: the map in use pins `pinned` ({agent: model}); `providers` are the cloud providers set up."""
    from halo_harness import init_providers
    from halo_harness.crew import in_use
    with _patched(in_use, role_table=lambda cwd=None, state_dir=None: dict(pinned or {})), \
            _patched(init_providers, configured_providers=lambda: list(providers)):
        yield


@test
def test_hello_tests_every_model_set_up(ctx: Ctx):
    """3.6.0.36 A2a-c: the default model, each model the map pins, one default model of each other cloud provider set
    up; each once, never an extra local one; one line each; red when any fails, the first line counts and names them;
    the price is the sum of the tiny calls with their count."""
    from halo_harness import init_cli
    from halo_harness.checks import catalog as C
    from halo_harness.checks import run as R
    from halo_harness.init_providers import PROVIDER_DEFAULT_MODEL as D
    from halo_harness.providers import model_enumeration
    pinned = {"coder": "or:v/pinned", "reader": "ol:qwen3:8b", "again": "or:v/m", "free": "auto"}
    want = ["or:v/m", "or:v/pinned", "ol:qwen3:8b", D["databricks"], D["anthropic"]]
    seen = []

    def pong(m, cwd, timeout=None):
        seen.append(m)
        if m == D["anthropic"]:
            return False, "live call failed: HTTPError: 401"
        return True, f"model={m} provider=p reply='pong' cost=$0.000010"
    with _only_these_models(pinned, ("databricks", "openrouter", "anthropic")), _patched(init_cli, _run_live_pong=pong):
        ctx.check(f"the models, in order, each once, got {R.hello_models(_ctx(model='or:v/m'))}",
                  R.hello_models(_ctx(model="or:v/m")) == want)
        ok, lines = C.run_one("hello", _ctx(model="or:v/m"))
        ctx.check(f"every model is called once, got {seen}", seen == want)
        ctx.check(f"one failure turns it red; the first line counts and names it, got {lines}", not ok
                  and lines[0] == f"4 of 5 models answered pong; failed: {D['anthropic']}")
        ctx.check(f"one line per model, got {lines}", lines[1:6] == [f"model={m} provider=p reply='pong' cost=$0.000010"
                  if m != D["anthropic"] else f"{m}: live call failed: HTTPError: 401" for m in want])
        rows = {"or:v/m": {"price_in_per_m": 1.0, "price_out_per_m": 2.0},
                "or:v/pinned": {"price_in_per_m": 1.0, "price_out_per_m": 2.0}}
        with _patched(model_enumeration, rows_by_ref=lambda: rows):
            got = C.cost_line(C.check("hello"), _ctx(model="or:v/m"))
        ctx.check(f"the price: the count and the sum, unknown stays unknown, a local one free, got {got!r}",
                  got.startswith("5 tiny calls, one per model, about $0.0040 for the priced ones, 2 prices unknown: ")
                  and "ol:qwen3:8b: free (a local model)" in got and f"{D['anthropic']}: price unknown" in got)
    seen.clear()
    with _only_these_models({"coder": "or:v/m"}, ("openrouter",)), _patched(init_cli, _run_live_pong=pong):
        ok, lines = C.run_one("hello", _ctx(model="ol:tiny:1b"))
        ctx.check(f"a provider already covered gets no extra model; never an extra local one, got {seen} {lines}",
                  ok and seen == ["ol:tiny:1b", "or:v/m"] and lines[0] == "2 of 2 models answered pong")
    seen.clear()

    def no_list():
        raise RuntimeError("the env file cannot be read")
    from halo_harness import init_providers
    from halo_harness.crew import in_use
    with _patched(in_use, role_table=lambda cwd=None, state_dir=None: {}), \
            _patched(init_providers, configured_providers=no_list), _patched(init_cli, _run_live_pong=pong):
        ok, lines = C.run_one("hello", _ctx(model="or:v/m"))
        ctx.check(f"the providers set up cannot be listed: the default is still called, and the check is red and says "
                  f"that the other providers were not looked at (never a silent pass), got {ok} {seen} {lines}",
                  not ok and seen == ["or:v/m"] and lines[0].startswith("1 of 1 model answered pong")
                  and any("could not be listed (RuntimeError)" in line for line in lines))


@test
def test_one_hanging_model_does_not_hang_hello(ctx: Ctx):
    """3.6.0.36 A2d: each pong has a bound; a model that does not answer within it is stopped (the session's own
    interrupt) and its line says it ran out of time. A stand-in timer fires at once: nothing waits."""
    import threading
    from types import SimpleNamespace
    from halo_harness import headless, init_cli
    from halo_harness.checks import catalog as C
    from halo_harness.checks import run as R
    bounds = []
    with _only_these_models(), _patched(init_cli, _run_live_pong=lambda m, cwd, timeout=None: (bounds.append(timeout)
                                                                                                 or (True, "pong"))):
        C.run_one("hello", _ctx(model="or:v/m"))
    ctx.check(f"hello gives each pong a bound, got {bounds}", bounds == [R.HELLO_TIMEOUT_S] and R.HELLO_TIMEOUT_S > 0)
    abort, hung = threading.Event(), []

    def turn(_prompt):
        if not abort.wait(3.0):  # without a bound this model never answers: the test notes it and moves on
            hung.append(True)
        return
        yield
    session = SimpleNamespace(abort=abort, permission_denials=[], turn=turn, _fire_session_end=lambda r: None,
                              job_registry=SimpleNamespace(kill_all=lambda: None))
    build = SimpleNamespace(session=session, mcp_manager=None, session_log=SimpleNamespace(session_id="s1"),
                            model_ref=SimpleNamespace(raw="or:v/slow", provider="openrouter"))

    class _Now:
        def __init__(self, seconds, fire):
            self.seconds, self.fire = seconds, fire

        def start(self):
            self.fire()

        def cancel(self):
            pass
    try:
        with _patched(headless, build_session=lambda **k: build), _patched(init_cli, _pong_timer=_Now):
            ok, line = init_cli._run_live_pong("or:v/slow", Path.cwd(), timeout=7)
    except Exception as e:
        ok, line = None, f"{type(e).__name__}: {e}"
    ctx.check(f"the model is stopped at its bound and its line says so, got {ok} {line!r} hung={hung}", ok is False
              and not hung and abort.is_set() and line == "model=or:v/slow ran out of time: no answer within 7 s, "
              "so Halo stopped the call")


@test
def test_gym_runs_through_stubs(ctx: Ctx):
    from halo_harness import gym_run
    from halo_harness.checks import catalog as C
    ran = []

    def fake_gym(refs, quick=False, state_dir=None, on_each=None):
        ran.append((list(refs), quick))
        return [{"tool_call_accuracy": {"score": 1.0}, "edit_success": {"score": 0.5}, "errors": []} for _ in refs]
    with _patched(gym_run, run_gym=fake_gym):
        ok, lines = C.run_one("gym", _ctx(gym_models=["ol:qwen3", "or:v/cloud"]))
        ctx.check(f"gym: the local model runs --quick, got {ran}", ran == [(["ol:qwen3"], True)])
        ctx.check(f"gym: the cloud one is named, not run; the score shown, got {lines}", ok
                  and lines[0].startswith("or:v/cloud: not run") and "ol:qwen3: overall 0.75" in lines)
        ran.clear()
        ok, lines = C.run_one("gym", _ctx(gym_models=["or:v/cloud"]))
        ctx.check(f"gym: only cloud models runs nothing, got {ran} {lines}", ok and ran == [] and len(lines) == 1)
        ok, lines = C.run_one("gym", _ctx(gym_models=[]))
        ctx.check(f"gym: nothing picked says so, got {lines}", ok and lines[0].startswith("nothing to run"))
    with _patched(gym_run, run_gym=lambda refs, **k: [{"errors": ["unreachable"]} for _ in refs]):
        ok, lines = C.run_one("gym", _ctx(gym_models=["ol:qwen3"]))
        ctx.check(f"gym: no score at all fails it, got {lines}", not ok and "unreachable" in lines[0])


@test
def test_run_one_and_run_many(ctx: Ctx):
    from halo_harness.checks import catalog as C
    saved = {c["key"]: c["run"] for c in C.CHECKS}
    order = []

    def boom(_ctx):
        raise TypeError("bad value")
    try:
        for c in C.CHECKS:
            c["run"] = (lambda k: (lambda _c: order.append(k) or [k + " ok"]))(c["key"])
        C.check("hello")["run"] = boom
        seen = []
        from tests.helpers.custom_lineup import custom_lineup
        with custom_lineup():
            out = C.run_many(["hello", "gym", "doctor"], _ctx(), on_each=lambda k, ok, l: seen.append((k, ok)))
        ctx.check(f"in the list's order, an error is one line, got {out}", out == [("doctor", True, ["doctor ok"]),
                  ("hello", False, ["TypeError: bad value"]), ("gym", True, ["gym ok"])])
        ctx.check(f"on_each before and after each, got {seen}", seen == [("doctor", None), ("doctor", True), ("hello", None),
                  ("hello", False), ("gym", None), ("gym", True)])
        order.clear()
        out = C.run_many(C.KEYS, _ctx(), stop=lambda: len(order) >= 2)
        ctx.check(f"stop() ends the list before the next one, got {order}", order == ["doctor", "catalog"] and len(out) == 2)
    finally:
        for c in C.CHECKS:
            c["run"] = saved[c["key"]]


@test
def test_cost_lines(ctx: Ctx):
    from halo_harness.checks import catalog as C
    from halo_harness.checks import run as R
    from halo_harness.providers import model_enumeration
    rows = {"or:v/m": {"price_in_per_m": 1.0, "price_out_per_m": 2.0}}
    with _patched(model_enumeration, rows_by_ref=lambda: rows):
        got = C.cost_line(C.check("hello"), _ctx(model="or:v/m"))
        ctx.check(f"hello: the catalog price of one tiny call, got {got!r}", got == "one tiny call, about $0.0020 at or:v/m's catalog price")
        ctx.check("hello: a local model is free", C.cost_line(C.check("hello"), _ctx(model="ol:qwen3")).endswith("free (a local model)"))
        ctx.check("hello: an unpriced model is named", "price unknown for or:v/x" in C.cost_line(C.check("hello"), _ctx(model="or:v/x")))
    got = C.cost_line(C.check("gym"), _ctx(gym_models=["ol:qwen3", "or:v/m"]))
    ctx.check(f"gym: per model, got {got!r}", got == "ol:qwen3: free, a few minutes; or:v/m: " + R.GYM_LOCAL_ONLY)
    ctx.check("no ctx: the static cost", C.cost_line(C.check("gym")) == C.check("gym")["cost"])
    cands = R.gym_candidates(_ctx(model="ol:qwen3"))
    ctx.check(f"the gym's candidates start with the default model, once, got {cands}", cands[:1] == ["ol:qwen3"]
              and len(cands) == len(set(cands)) and "default" not in cands)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
