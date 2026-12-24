"""halo_harness.crew.run_catalog -- a run's auto picks read a fresh OpenRouter list (Halo 3.6.0.41).

The gate's run on 3.6.0.40: a workflow made from a plan and started with Run it failed at step 1. Its coder (`model:
auto`) was picked `or:meta/muse-ember-1.1:free` from an OpenRouter list written 12 days before, and OpenRouter answered
HTTP 404 (that `:free` variant was gone). A stale list was refreshed only by the terminal UI's launch, its `/model` and
`halo models --refresh`; Studio's Run it and `halo workflows run` never refreshed it.

    before_picks(session, wf, resolve, say=None, *, wait_s=None) -> str       the one line said, or ""
    picks_auto(agents) -> bool                                                 an agent of these may leave its model to a pick

crew/runner_session.run_workflow calls `before_picks` once, before step 1 -- every door of a run goes through it:
Studio's Run it, `halo workflows run`, the Workflow tool, a map's box. When the workflow's agents pass the runner's own
preflight, one of them may leave its model to a pick (`auto`, `measured`, or no model of its own), OpenRouter is on
here and its key resolves:

* a STALE list (models.json missing, or older than `databricks.catalog_max_age_hours`, default 24: the OpenRouter
  refresh's own rule, providers/databricks.openrouter_catalog_is_stale) is fetched again through
  `refresh_openrouter_catalog_if_stale` (its post-failure backoff and single-flight lock; a refresh of the same list
  already running in this process is waited for); a fresh list is not fetched;
* then, when the best-at index every auto pick reads (models_best_at) was built from an older list, it is rebuilt
  from the list on disk. A pick answers from a stale index at once and rebuilds it only behind itself, so without
  this the run's first picks still came from the old list.

Both happen within `wait_s` (WAIT_S, 6 s); the run never waits longer. A fresh list the index already reads costs a
few file reads. When the fetch fails, or the fetch or the rebuild is not done in time, the run goes on with the list as it
was and ONE line says so: `say` (Studio's Run it shows it, `halo workflows run` prints it), the log, and the return
value. Nothing is asked under offline mode, the test seam (`BRIDGE_TEST_NO_BACKGROUND_NET=1`) or once Halo is leaving,
and a stop pressed during the wait ends the wait (the run then ends by its own path). Nothing new is stored: the
catalog file and the index are the ones a refresh and a pick always write.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

WAIT_S = 6.0         # the longest a run waits for the fetch and the index together
BUSY_WAIT_S = 30.0   # how long the worker waits on a refresh of the same list another caller is running
log = logging.getLogger(__name__)


def picks_auto(agents) -> bool:
    """True when one of these agent files may leave its model to a pick: `auto`, `measured`, or no model of its own
    (its model then comes from the model table, which can say `auto`)."""
    from halo_harness.models_auto import is_auto
    for raw in agents:
        if isinstance(raw, dict) and (is_auto(raw.get("model")) or not str(raw.get("model") or "").strip()):
            return True
    return False


def _env(session) -> "Optional[dict]":
    """The session's own trust-filtered `Settings.effective_env`, the one its model calls resolve keys with (its tool
    env has the keys stripped); None: a bare session (the providers then read the process's environment)."""
    settings = getattr(session, "settings", None)
    if settings is None:
        settings = getattr(getattr(session, "session_context", None), "settings", None)
    return getattr(settings, "effective_env", None)


def _age(state_dir) -> "Optional[str]":
    """"12 days old", "5 hours old", "40 minutes old"; None when the list was never fetched."""
    from halo_harness.providers.databricks import models_json_age_seconds
    age = models_json_age_seconds(state_dir)
    if age is None:
        return None
    age = max(0.0, float(age))
    if age >= 2 * 86400:
        return f"{int(age // 86400)} days old"
    if age >= 2 * 3600:
        return f"{int(age // 3600)} hours old"
    return f"{max(1, int(age // 60))} minutes old"


def index_reads_list(state_dir) -> bool:
    """The best-at index on disk was built from the models.json on disk now (the mtime it recorded is that file's)."""
    from halo_harness import models_best_at as B
    cache = B.load(state_dir)
    if not cache:
        return False
    return (cache.get("sources") or {}).get("models.json") == B.source_mtimes(state_dir).get("models.json")


def _rebuild(state_dir) -> bool:
    """The index rebuilt from the list on disk -- the picks' own background rebuild, started and waited for (so a pick
    made meanwhile never starts a second one); True when it reads that list."""
    from halo_harness import models_best_at as B
    if index_reads_list(state_dir):
        return True
    B.index(state_dir, stale_ok=True)  # a stale index answers at once and is rebuilt behind it, as a pick's read does
    B.wait_for_rebuild(state_dir, 120.0)
    return index_reads_list(state_dir)


def _work(state_dir, env, stale: bool, got: dict) -> None:
    from halo_harness.closing import leaving
    from halo_harness.providers import databricks as D
    try:
        if stale:
            ok = D.refresh_openrouter_catalog_if_stale(state_dir, env=env)
            end = time.monotonic() + BUSY_WAIT_S
            while ok is D.CATALOG_REFRESH_BUSY and time.monotonic() < end and not leaving():
                time.sleep(0.2)  # another caller is fetching this list: its answer is ours
                ok = D.refresh_openrouter_catalog_if_stale(state_dir, env=env)
            # True: fetched now; None: fresh by now (another fetched it), else skipped (a failure in the last 5 minutes)
            got["fresh"] = ok is True or (ok is None and not D.openrouter_catalog_is_stale(state_dir))
        else:
            got["fresh"] = True
        if got["fresh"]:
            got["index"] = _rebuild(state_dir)
    except Exception as e:  # never raises into the run
        got["error"] = type(e).__name__


def _line(got: dict, stale: bool, age: "Optional[str]", wait_s: float) -> str:
    if stale:
        subject = f"OpenRouter's model list ({age})" if age else "OpenRouter's model list (not fetched yet)"
        verb = "refreshed" if age else "fetched"
        result = "this run picks from it as it was" if age else "this run picks without it"
        if "fresh" not in got and "error" not in got:  # the fetch had not answered when the wait ended
            return f"auto picks: {subject} was not {verb} within {wait_s:g} s; {result}"
        if not got.get("fresh"):
            return f"auto picks: {subject} could not be {verb}; {result}"
    if not got.get("index"):  # not rebuilt in time (or not at all)
        return (f"auto picks: the model index was not rebuilt from OpenRouter's {'new' if stale else 'current'} list "
                f"within {wait_s:g} s, so this run's first picks may not use it")
    return ""


def before_picks(session, wf: dict, resolve: Callable, say: "Optional[Callable[[str], None]]" = None, *,
                 wait_s: "Optional[float]" = None) -> str:
    """See the module docstring. `resolve(name)` -> the agent's file (the run's own); `say(line)` hears the one line;
    `wait_s` defaults to WAIT_S."""
    state_dir = getattr(session, "state_dir", None)
    if state_dir is None:
        return ""
    wait_s = WAIT_S if wait_s is None else wait_s
    try:
        from halo_harness.closing import leaving
        from halo_harness.config.paths import background_net_disabled
        from halo_harness.providers.http import offline_mode_enabled
        if background_net_disabled() or offline_mode_enabled() or leaving():
            return ""
        from halo_harness.crew.runner import preflight
        bad, agents = preflight(wf, resolve)
        if bad or not picks_auto(agents.values()):
            return ""  # a run that does not start, or that picks no model
        env = _env(session)
        from halo_harness.providers import databricks as D
        from halo_harness.providers.config import resolve_openrouter
        from halo_harness.providers.enablement import is_enabled_with_env
        if not is_enabled_with_env("openrouter", env) or resolve_openrouter(env) is None:
            return ""
        stale = D.openrouter_catalog_is_stale(state_dir)
        if not stale and index_reads_list(state_dir):
            return ""  # a fresh list, and the index the picks read is built from it
        age = _age(state_dir)
    except Exception:
        return ""
    got: dict = {}
    t = threading.Thread(target=_work, args=(state_dir, env, stale, got), name="halo-run-catalog", daemon=True)
    try:
        t.start()
    except RuntimeError:  # no thread to be had: the run goes on as before
        return ""
    abort = getattr(session, "abort", None)
    deadline = time.monotonic() + max(0.0, float(wait_s))
    while t.is_alive() and time.monotonic() < deadline:
        if abort is not None and abort.is_set():
            return ""  # a stop: the run ends by its own path
        t.join(min(0.1, max(0.0, deadline - time.monotonic())))
    line = _line(dict(got), stale, age, wait_s)
    if line:
        log.info("%s", line)
        if say is not None:
            try:
                say(line)
            except Exception:
                pass
    return line
