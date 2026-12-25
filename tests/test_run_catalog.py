"""tests.test_run_catalog -- Halo 3.6.0.41: a run's auto picks read a fresh OpenRouter list (crew/run_catalog.py), and
Studio's start refreshes stale catalogs as the terminal UI's launch does (studio/catalog_env.py).

The gate's run on 3.6.0.40 failed at step 1: the coder's auto pick chose `or:meta/muse-ember-1.1:free` from an
OpenRouter list written 12 days before, and OpenRouter answered 404 (that `:free` variant was gone); only the terminal
UI's launch, its /model and `halo models --refresh` ever refreshed a stale list. Everything here runs on stand-ins: a
scratch home, the provider's refresh replaced by a fake (no network), the catalog listing replaced by one row per id
of the list on disk, and a fake spawn that makes the REAL auto pick (models_auto.pick) from the REAL best-at index:

1. a stale list: fetched again and the index rebuilt from it BEFORE step 1's pick -- the pick is the new list's model
   (the same home without the fix picks the gone one);
2. a fresh list the index reads: nothing fetched, nothing said; a fresh list the index does not read yet (another
   process fetched it): not fetched, the index rebuilt before the pick;
3. the fetch fails: the run goes on with the list as it was (the pick is the old model) and one line says so; a fetch
   that does not answer is waited for at most the bound, then the same;
4. a workflow whose agents pin their models: nothing fetched;
5. Studio's start schedules the stale catalogs' refresh on a thread, through the very function the terminal UI's
   launch uses, and never waits for it; under the test seam or offline mode it starts nothing.
Run: python -m tests.test_run_catalog
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
# a model OpenRouter no longer lists (the gate's was the `:free` variant `meta/muse-ember-1.1:free`; since 3.6.0.42 no
# auto pick names a free OpenRouter model, so the stand-in is a paid one)
GONE = "meta/muse-ember-1.0"
NOW = "meta/muse-ember-1.1"        # what OpenRouter's list has today
KEY = "sk-or-example"              # never sent anywhere: the refresh is a fake
LINE = "auto picks:"


class _Home:
    """A scratch Halo home (BRIDGE_TEST_HOME / BRIDGE_STATE_DIR, an empty managed-settings folder); the test seam OFF --
    these tests replace the refresh itself, so nothing reaches a network -- and nothing from the shell: no OpenRouter
    key, offline switch, env file or settings folder of the machine's; Ollama on a closed port."""
    OFF = ("BRIDGE_TEST_NO_BACKGROUND_NET", "HALO_OFFLINE", "OPENROUTER_API_KEY", "HALO_AUTO_INDEX_BUILD", "HALO_ENV_FILE",
           "BRIDGE_ENV_FILE", "ROLO_CLAUDE_ENV_FILE", "CLAUDE_CONFIG_DIR")
    VARS = ("BRIDGE_TEST_HOME", "BRIDGE_STATE_DIR", "BRIDGE_TEST_MANAGED_DIR", "OLLAMA_HOST") + OFF

    def __enter__(self):
        self._saved = {k: os.environ.get(k) for k in self.VARS}
        self.root = Path(tempfile.mkdtemp(prefix="run-catalog-"))
        os.environ.update(BRIDGE_TEST_HOME=str(self.root), BRIDGE_STATE_DIR=str(self.root / ".halo"),
                          BRIDGE_TEST_MANAGED_DIR=str(self.root / "managed"), OLLAMA_HOST="http://127.0.0.1:9")
        for k in self.OFF:
            os.environ.pop(k, None)
        self.state, self.proj = self.root / ".halo", self.root / "proj"
        (self.state / "crew" / "agents").mkdir(parents=True)
        self.proj.mkdir()
        return self

    def __exit__(self, *exc):
        _join_workers()
        for k, v in self._saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.root, ignore_errors=True)


def _join_workers() -> None:
    """No thread of a test outlives its home: the pre-run worker and the index's rebuild end first."""
    for t in threading.enumerate():
        if t.name in ("halo-run-catalog", "halo-best-at-rebuild", "halo-studio-catalog-refresh"):
            t.join(30)


def _rows(state_dir) -> list:
    """The catalog listing's stand-in (models_best_at.catalog_rows): one paid, tool-calling text row per id on disk
    (3.6.0.42: a free OpenRouter row is never an auto pick)."""
    from halo_harness.providers.databricks import load_models_json
    return [{"ref": f"or:{mid}", "provider": "openrouter", "context_tokens": 128000, "max_output_tokens": 8192,
             "price_in_per_m": 0.1, "price_out_per_m": 0.4, "modalities_in": ["text"], "modalities_out": ["text"],
             "tools": True, "reasoning": {"kind": "none"}, "local": False}
            for mid in sorted(load_models_json(state_dir))]


def _write_list(state_dir, ids, days: float = 0) -> None:
    from halo_harness.providers.databricks import models_json_path, write_models_json
    write_models_json(state_dir, [{"id": i, "context_length": 128000} for i in ids])
    if days:
        t = time.time() - days * 86400
        os.utime(models_json_path(state_dir), (t, t))


def _list_and_index(home, ids, days: float = 0) -> None:
    """The list on disk and the best-at index the picks read, built from it (as the gate's home had them)."""
    from halo_harness import models_best_at as B
    _write_list(home.state, ids, days)
    B.rebuild(home.state, _rows(home.state))


def _agent(home, name: str, model: str) -> None:
    body = {"format": "agent/1", "name": name, "does": f"{name} does its part.", "model": model, "uses": ["read"],
            "careful": "ask-changes"}
    (home.state / "crew" / "agents" / f"{name}.yaml").write_text(json.dumps(body), encoding="utf-8")


def _wf(agent: str) -> dict:
    return {"format": "workflow/1", "name": "plan-a-small-command-line", "for": "Plan it, then build it.",
            "steps": [{"name": "t1 Define the test list", "agents": [agent], "gets": "the task", "hands": "the list"}]}


def _runtime(home, env: "dict | None" = None):
    """The run's session as a session has it: its `settings` (also its session context's), its home, its stop."""
    settings = SimpleNamespace(effective_env={"OPENROUTER_API_KEY": KEY} if env is None else env)
    session = SimpleNamespace(abort=threading.Event(), session_id=f"s-cat-{uuid.uuid4().hex[:8]}", state_dir=home.state,
                              settings=settings, session_context=SimpleNamespace(settings=settings), log=None)
    return SimpleNamespace(parent=session, agents={})


def _spawn(home, order: list):
    """Each step's child: the real auto pick from the real index, then a reply -- no model is called."""
    def spawn(runtime, tool_id, tool_input, tool_name, on_child):
        from halo_harness.models_auto import pick
        got = pick(home.state, needs=[], task_text=tool_input["prompt"], main_ref="", role=tool_input["subagent_type"])
        order.append(("pick", got.ref))
        return [], SimpleNamespace(content=f"ran on {got.ref}", is_error=False)
    return spawn


def _refresh(order: list, *, result=True, ids=(NOW,), hold: "threading.Event | None" = None):
    """refresh_openrouter_catalog_if_stale's stand-in: says it was asked (with which key), then writes `ids` and
    answers True, or answers `result` writing nothing; `hold` keeps it from answering until set."""
    def fake(state_dir, *, max_age_hours=None, force=False, env=None):
        order.append(("refresh", (env or {}).get("OPENROUTER_API_KEY")))
        if hold is not None:
            hold.wait(30)
        if result is True:
            _write_list(state_dir, ids)
        return result
    return fake


def _run(home, agent: str, order: list, lines: list, env: "dict | None" = None):
    from halo_harness.crew.runner_session import run_workflow
    return run_workflow(_runtime(home, env), _wf(agent), "Define the test list for a tally command.", cwd=home.proj,
                        tool_id="cat", spawn=_spawn(home, order), first=lines.append)


def _said(lines: list) -> list:
    return [x for x in lines if x.startswith(LINE)]


@test
def test_a_stale_list_is_fetched_and_indexed_before_the_runs_first_pick(ctx: Ctx):
    from halo_harness import models_best_at as B
    from halo_harness.crew import run_catalog
    from halo_harness.models_auto import pick
    from halo_harness.providers import databricks as D
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-coder", "auto")
        _list_and_index(home, [GONE], days=12)
        before = pick(home.state, needs=[], task_text="x", main_ref="", role="cat-coder").ref
        ctx.check(f"the home as the gate had it: the pick is the gone model, got {before}", before == f"or:{GONE}")
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order)):
            res, _text = _run(home, "cat-coder", order, lines)
        ctx.check(f"the list was fetched with the session's own key, THEN step 1 picked, got {order}",
                  order == [("refresh", KEY), ("pick", f"or:{NOW}")])
        ctx.check(f"the pick is the model the list has today, and the run ran, got {res.state} {res.models}",
                  res.state == "done" and f"or:{GONE}" not in res.models)
        ctx.check(f"the list on disk is the new one and the index reads it, got {sorted(D.load_models_json(home.state))}",
                  sorted(D.load_models_json(home.state)) == [NOW] and run_catalog.index_reads_list(home.state))
        ctx.check(f"nothing is said when it worked, got {_said(lines)}", _said(lines) == [])


@test
def test_a_fresh_list_is_not_fetched(ctx: Ctx):
    from halo_harness import models_best_at as B
    from halo_harness.providers import databricks as D
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-coder", "auto")
        _list_and_index(home, [NOW])  # written now, and the index built from it
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order)):
            _run(home, "cat-coder", order, lines)
        ctx.check(f"a fresh list: not fetched, the pick from it, got {order}", order == [("pick", f"or:{NOW}")])
        ctx.check(f"and nothing is said, got {_said(lines)}", _said(lines) == [])


@test
def test_a_fresh_list_the_index_does_not_read_yet_is_indexed_before_the_pick(ctx: Ctx):
    """Studio's start (or another process) fetched the list; the index was built from the old one. A pick answers from a
    stale index at once, so the run rebuilds it first -- without fetching the list again."""
    from halo_harness import models_best_at as B
    from halo_harness.providers import databricks as D
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-coder", "auto")
        _list_and_index(home, [GONE], days=12)
        _write_list(home.state, [NOW])  # fetched by someone else just now; the index still holds the old list
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order)):
            _run(home, "cat-coder", order, lines)
        ctx.check(f"not fetched again, and the pick is from the list on disk, got {order}",
                  order == [("pick", f"or:{NOW}")])
        ctx.check(f"nothing is said, got {_said(lines)}", _said(lines) == [])


@test
def test_a_failed_fetch_keeps_the_old_list_and_says_so_once(ctx: Ctx):
    from halo_harness import models_best_at as B
    from halo_harness.providers import databricks as D
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-coder", "auto")
        _list_and_index(home, [GONE], days=12)
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order, result=False)):
            res, _text = _run(home, "cat-coder", order, lines)
        ctx.check(f"asked once, then the run went on from the old list, got {order}",
                  order == [("refresh", KEY), ("pick", f"or:{GONE}")])
        want = "auto picks: OpenRouter's model list (12 days old) could not be refreshed; this run picks from it as it was"
        ctx.check(f"one line says so, got {_said(lines)}", _said(lines) == [want])
        ctx.check(f"the old list is kept, got {sorted(D.load_models_json(home.state))}",
                  sorted(D.load_models_json(home.state)) == [GONE] and res.state == "done")


@test
def test_a_fetch_that_does_not_answer_is_waited_for_at_most_the_bound(ctx: Ctx):
    from halo_harness import models_best_at as B
    from halo_harness.crew import run_catalog
    from halo_harness.providers import databricks as D
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-coder", "auto")
        _list_and_index(home, [GONE], days=12)
        order, lines, hold = [], [], threading.Event()
        try:
            with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order, result=False, hold=hold)), \
                    mock.patch.object(run_catalog, "WAIT_S", 0.5):
                t0 = time.monotonic()
                _run(home, "cat-coder", order, lines)
                took = time.monotonic() - t0
                hold.set()
                _join_workers()  # the fetch answers late (False): it changes nothing
        finally:
            hold.set()
        ctx.check(f"the run waited about the bound (0.5 s), not for the fetch, got {took:.2f} s", 0.4 <= took < 5)
        ctx.check(f"step 1 picked from the old list, got {order}", order == [("refresh", KEY), ("pick", f"or:{GONE}")])
        want = "auto picks: OpenRouter's model list (12 days old) was not refreshed within 0.5 s; this run picks from it as it was"
        ctx.check(f"one line says so, got {_said(lines)}", _said(lines) == [want])


@test
def test_pinned_models_fetch_nothing(ctx: Ctx):
    from halo_harness import models_best_at as B
    from halo_harness.crew.run_catalog import picks_auto
    from halo_harness.providers import databricks as D
    ctx.check("auto, measured and no model of its own leave it to a pick; a model of its own does not",
              picks_auto([{"model": "auto"}]) and picks_auto([{"model": "Measured"}]) and picks_auto([{"name": "x"}])
              and not picks_auto([{"model": "or:example/pinned"}, {"model": "ol:qwen3:8b@local"}]))
    with _Home() as home, mock.patch.object(B, "catalog_rows", _rows):
        _agent(home, "cat-pinned", "or:example/pinned")
        _list_and_index(home, [GONE], days=12)
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order)):
            _run(home, "cat-pinned", order, lines)
        ctx.check(f"a workflow whose agents pin their models: nothing fetched, got {order}",
                  [o for o in order if o[0] == "refresh"] == [])
        ctx.check(f"nothing said, got {_said(lines)}", _said(lines) == [])
        order, lines = [], []
        with mock.patch.object(D, "refresh_openrouter_catalog_if_stale", _refresh(order)):
            _run(home, "cat-pinned", order, lines, env={})  # (and with no OpenRouter key at all: nothing to fetch)
        ctx.check(f"no key: nothing fetched, got {order}", [o for o in order if o[0] == "refresh"] == [])


@test
def test_studios_start_schedules_the_refresh_the_terminals_launch_runs(ctx: Ctx):
    from halo_harness.providers import catalog_refresh
    from halo_harness.studio import catalog_env
    from halo_harness.tui.slash import catalog_auto_refresh_worker
    with _Home() as home:
        asked: list = []
        release = threading.Event()

        def fake(state_dir, env=None):
            asked.append((str(state_dir), isinstance(env, dict)))
            release.wait(30)
            return [], []
        try:
            with mock.patch.object(catalog_refresh, "refresh_stale_catalogs", fake):
                t0 = time.monotonic()
                t = catalog_env.refresh_in_background(home.state, home.proj)
                took = time.monotonic() - t0
                alive = t is not None and t.is_alive() and t.daemon
                release.set()
                if t is not None:
                    t.join(30)
                ctx.check(f"a daemon thread runs it and the start never waits for it, got {alive} in {took:.2f} s",
                          alive and took < 2)
                ctx.check(f"it refreshed this home's stale catalogs with Studio's env, got {asked}",
                          asked == [(str(home.state), True)])
                app = SimpleNamespace(controller=SimpleNamespace(state_dir=home.state,
                                                                 settings=SimpleNamespace(effective_env={})),
                                      call_from_thread=lambda fn, *a, **kw: fn(*a, **kw), notify=lambda *a, **kw: None)
                catalog_auto_refresh_worker(app)
                ctx.check(f"the terminal UI's launch runs the very same function, got {asked}",
                          asked == [(str(home.state), True), (str(home.state), True)])
        finally:
            release.set()
        os.environ["HALO_OFFLINE"] = "1"
        ctx.check("offline mode: nothing started", catalog_env.refresh_in_background(home.state, home.proj) is None)
        os.environ.pop("HALO_OFFLINE", None)
        os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = "1"
        ctx.check("the test seam: nothing started", catalog_env.refresh_in_background(home.state, home.proj) is None)


@test
def test_studios_start_server_starts_it(ctx: Ctx):
    """The wiring: `start_server` (`halo studio`, and `/studio` from a session) calls it with its home and folder, keeps
    what it started on the server, and returns (under the seam, as every Studio test runs)."""
    from halo_harness.studio import catalog_env
    from halo_harness.studio.server import start_server
    with _Home() as home:
        os.environ["BRIDGE_TEST_NO_BACKGROUND_NET"] = "1"
        seen: list = []
        mark = object()
        with mock.patch.object(catalog_env, "refresh_in_background", lambda sd, cwd=None: (seen.append((sd, cwd)), mark)[1]):
            srv = start_server(port=0, cwd=home.proj, state_dir=home.state)
        try:
            ctx.check(f"Studio's start asked for the refresh with its home and folder, got {seen}",
                      seen == [(home.state, home.proj)] and getattr(srv, "catalog_refresh", None) is mark)
        finally:
            watcher = getattr(srv, "files_watch", None)
            if watcher is not None:
                watcher.stop()
            stop_tap = getattr(srv, "local_tap_stop", None)
            if callable(stop_tap):
                stop_tap()
            srv.server_close()


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
