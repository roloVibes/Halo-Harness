"""halo_harness.studio.crew_flow_api -- the Workflows tab's routes (Halo 3.6.0.0 R2; docs/STUDIO-workflows.md "Routes").

    GET    crew/workflows                {workflows: [row], starters: [row], rows: [every row]}  a row: name, for, steps,
                                         own_copy, max_usd, scope, new, problems, maps (the maps it is on)
    GET    crew/workflow/<name>          {workflow, scope, path, sig, problems, maps, writable, cost, writes, missing}
                                         (`sig`, and POST / PUT's: the file's hash, studio/files_live.py)
    POST   crew/workflow/<name> {workflow}   a new workflow of yours (409 when you have one by that name; 422 the lines)
    PUT    crew/workflow/<name> {workflow}   save it (a starter: 409, Copy makes yours)
    DELETE crew/workflow/<name>          delete yours (409 while a map has a box for it, saying which)
    POST   crew/workflow-cost {workflow} {cost, writes, problems, missing}: the band for the form as it stands, unsaved
    POST   crew/try {kind: workflow, body, request}   Try it on the step runner (crew/trial_flow.py)
    GET    crew/run-asks/<name>             3.6.0.32 R: {workflow, asks}: the agents Run it's form offers a tick for
    POST   crew/run {name, task, cwd?, model?, allow_commands?}  3.6.0.6 P: Run it -- 202 {session_id, workflow, cwd, ...}: a new session
                                         runs that workflow by name on the task (crew/flow_run.py); 404 no such workflow

`cost` = {low, high, unknown: [agent], cap, line} (crew/flow_cost.py); `writes` the lines on what Save and a run write;
`missing` the agents a step names that are not agents of yours. Every write is owner-only (studio/owner_proof.py).
"""

from __future__ import annotations

from halo_harness.crew import flow_cost, runner, store
from halo_harness.crew.formats import agents_of, step_agents, workflow_problems
from halo_harness.studio.files_live import file_sig  # 3.6.0.9 V: what the page holds is what is on disk
from halo_harness.studio.owner_proof import owner_only

ROW_KEYS = ("name", "for", "steps", "own_copy", "max_usd")


def _resolve(req):
    def one(name: str):
        got = store.load("agent", name, cwd=req.cwd, state_dir=req.state_dir)
        return store.clean(got) if got else None
    return one


def _row(r: dict, req) -> dict:
    out = {k: r.get(k) for k in ROW_KEYS if k in r}
    out.update(name=r["name"], scope=r["_scope"], new=bool(r.get("_new")), problems=r["_problems"])
    out["maps"] = store.maps_with(r["name"], cwd=req.cwd, state_dir=req.state_dir) if r["_scope"] != "starter" else []
    return out


def get_workflows(req):
    rows = store.rows("workflow", cwd=req.cwd, state_dir=req.state_dir)
    every = [_row(r, req) for r in rows]
    return 200, {"workflows": [r for r in every if r["scope"] != "starter"], "starters": [r for r in every if r["scope"] == "starter"],
                 "rows": every}


def facts(wf: dict, req) -> dict:
    resolve = _resolve(req)
    missing = []
    for s in wf.get("steps") or []:
        for a in step_agents(s):  # P8: the agent a check is asked of too
            if a not in missing and resolve(a) is None:
                missing.append(a)
    return {"cost": flow_cost.band(wf, resolve, req.state_dir), "writes": flow_cost.writes(wf, resolve, req.state_dir), "missing": missing}


def get_workflow(req):
    name, scope = req.params["name"], str((req.query or {}).get("scope") or "")
    got = store.load("workflow", name, cwd=req.cwd, state_dir=req.state_dir, scope=scope)
    if got is None:
        return 404, {"error": f"no workflow named {name!r}"}
    body = store.clean(got)
    return 200, {"workflow": body, "scope": got["_scope"], "path": got["_path"], "sig": file_sig(got["_path"]),
                 "problems": workflow_problems(body, name=name),
                 "maps": store.maps_with(name, cwd=req.cwd, state_dir=req.state_dir), "writable": got["_scope"] not in ("starter", "pack"),
                 **facts(body, req)}


def _body(req, name: str):
    raw = (req.body or {}).get("workflow")
    if not isinstance(raw, dict):
        return None, (400, {"error": "the body needs a 'workflow' mapping"})
    raw = store.clean({**raw, "name": name, "format": raw.get("format") or "workflow/1"})
    probs = workflow_problems(raw, name=name)
    if probs:
        return None, (422, {"error": probs[0], "problems": probs})
    return raw, None


def _pack_refusal(req, name: str):
    """3.6.0.6 P: an enabled pack's workflow is the pack's: no write, no delete, the one sentence (crew/store.py)."""
    said = store.pack_read_only("workflow", name, cwd=req.cwd, state_dir=req.state_dir)
    return (409, {"error": said, "problems": []}) if said else None


def post_workflow(req):
    name = req.params["name"]
    if refused := _pack_refusal(req, name):
        return refused
    raw, err = _body(req, name)
    if err:
        return err
    if store.find("workflow", name, cwd=req.cwd, state_dir=req.state_dir, scope="yours"):
        return 409, {"error": f"you have a workflow named {name} already: pick another name", "problems": []}
    path = store.path_for("workflow", name, state_dir=req.state_dir)
    store.write_text(path, store.dump(raw))
    return 200, {"ok": True, "path": str(path), "workflow": raw, "sig": file_sig(path)}


def put_workflow(req):
    name = req.params["name"]
    if refused := _pack_refusal(req, name):
        return refused
    raw, err = _body(req, name)
    if err:
        return err
    found = store.find("workflow", name, cwd=req.cwd, state_dir=req.state_dir)
    if found and found[1] == "starter":
        return 409, {"error": f"{name} ships with Halo: Copy makes it yours", "problems": []}
    project = bool(found and found[1] == "project")
    path = store.path_for("workflow", name, cwd=req.cwd, state_dir=req.state_dir, project=project)
    store.write_text(path, store.dump(raw))
    return 200, {"ok": True, "path": str(path), "workflow": raw, "sig": file_sig(path)}


def delete_workflow(req):
    name = req.params["name"]
    found = store.find("workflow", name, cwd=req.cwd, state_dir=req.state_dir, scope="yours")
    if not found:
        return _pack_refusal(req, name) or (404, {"error": f"no workflow of yours named {name!r}"})
    maps = store.maps_with(name, cwd=req.cwd, state_dir=req.state_dir)
    if maps:
        return 409, {"error": f"{name} is on the map {', '.join(maps)}: take it off there first", "problems": maps}
    store.write_text(found[0], None)
    return 200, {"ok": True}


def post_cost(req):
    raw = (req.body or {}).get("workflow")
    if not isinstance(raw, dict):
        return 400, {"error": "the body needs a 'workflow' mapping"}
    raw = store.clean({**raw, "format": "workflow/1"})
    return 200, {**facts(raw, req), "problems": workflow_problems(raw, name=str(raw.get("name") or ""))}


def post_try_flow(req, publish):
    from halo_harness.crew import trial_flow
    body = req.body or {}
    raw, request = body.get("body"), str(body.get("request") or "").strip()
    if not isinstance(raw, dict) or not request:
        return 400, {"error": "the body needs the workflow ('body') and a test request ('request')"}
    wf = store.clean({**raw, "format": "workflow/1"})
    probs = workflow_problems(wf, name=str(wf.get("name") or ""))
    problems, agents = runner.preflight(wf, _resolve(req))
    probs = probs or problems
    if probs:
        return 422, {"error": probs[0], "problems": probs}
    rec = trial_flow.start_flow(wf, agents, request, cwd=req.cwd, state_dir=req.state_dir, publish=publish)
    return 200, {"try": rec}


TASK_MAX = 8000  # the task rides on the session's argv (Windows' command line holds 32k characters)


def run_argv(name: str, task: str, allow=(), hold: int = 0) -> tuple:
    """The session's argv for a run: the task joined to its option with "=", so a task that starts with "-" is never
    read as an option of its own (argparse takes everything after the "=" as the value). 3.6.0.32 R: the ticked
    agents' command consent rides the same way, for that one run (the session holds it in memory only). 3.6.0.37 P11:
    so does "Wait for me before:" (the step the run holds before, crew/runner_hold.py)."""
    return (("--run-workflow", name, "--workflow-task=" + task)
            + (("--workflow-allow-commands=" + ",".join(allow),) if allow else ())
            + (("--workflow-hold-before=" + str(int(hold)),) if hold else ()))


def hold_of(given, wf: dict) -> tuple:
    """P11: Run it's "Wait for me before:" -> (the step, "") or (0, why not); none given (absent, null, 0): (0, "")."""
    from halo_harness.crew.runner_hold import problem
    if given is None or given == 0 and not isinstance(given, bool):
        return 0, ""
    if not isinstance(given, int) or isinstance(given, bool):
        return 0, "the step to wait before is a number"
    why = problem([s for s in wf.get("steps") or [] if isinstance(s, dict)], given)
    return (0, why) if why else (given, "")


def asks_of(wf: dict, resolve, session_mode: str = "default") -> list:
    """R ruling 6: the ticks Run it's form offers, in step order: the agents of `wf` that have a command tool and whose
    commands this run would ask about, by the run's own rule (crew/run_consent.asking: the agent's careful mode under
    the session's, so an agent with careful "own" asks too in a home at default). None in a home whose mode refuses
    commands without asking (plan, dontAsk): at dontAsk consent has no effect, and at plan it answers one ask only
    (3.6.0.48: a Bash command that only reads outside the working folders), which `halo workflows run
    --allow-commands` gives and this form does not offer (docs/KNOWN-LIMITS.md)."""
    from halo_harness.crew.run_consent import asking, has_commands
    names = agents_of(wf)  # P8: the agent a check is asked of too
    agents = {n: resolve(n) or {} for n in names}
    ask = set(asking(wf, agents, session_mode, ()))
    return [n for n in names if n in ask and has_commands(agents[n])]


def get_run_asks(req):
    """R: GET crew/run-asks/<name> -> {asks, steps}: the agents Run it's form offers a tick for (all off); P11: its
    steps' names, for "Wait for me before:"."""
    from halo_harness.crew import flow_door
    name = req.params["name"]
    wf = flow_door.named(name, req.cwd, req.state_dir)
    if wf is None:
        return 404, {"error": f"no workflow named {name!r} that a session runs (yours, this project's or an enabled pack's)"}
    from halo_harness.crew.map_session import configured_mode  # the mode the session Run it starts will have
    clean = store.clean(wf)
    return 200, {"workflow": str(wf.get("name") or name), "asks": asks_of(clean, _resolve(req), configured_mode(req.cwd)),
                 # P11: the steps "Wait for me before:" offers (2 to n), by name
                 "steps": [str(s.get("name") or "") for s in clean.get("steps") or [] if isinstance(s, dict)]}


def post_run(req):
    """3.6.0.6 P: Run it -- a real run of a crew workflow (an enabled pack's, yours, this project's) on a task. A new
    session, started as POST sessions/new starts one (Studio's child; it ends with Studio), runs it by name on its own
    command pump (crew/flow_run.py: the Workflow tool's code, no model asked); 202 says the session, workflow, folder."""
    from halo_harness.crew import flow_door
    from halo_harness.studio import sessions_new_api as N
    body = req.body if isinstance(req.body, dict) else {}
    name, task = str(body.get("name") or "").strip(), str(body.get("task") or "").strip()
    cwd, why = N._cwd_of(req, body.get("cwd"))  # noqa: SLF001  the same folder rules as a new session
    if cwd is None:
        return 422, {"error": why, "problems": [why]}
    wf = flow_door.named(name, cwd, req.state_dir) if name else None
    if wf is None:
        return 404, {"error": f"no workflow named {name!r} that a session runs (yours, this project's or an enabled pack's)"}
    if not task:
        return 422, {"error": "say what the workflow should work on: the task is empty", "problems": ["task"]}
    if len(task) > TASK_MAX:
        return 422, {"error": f"the task is {len(task)} characters; a run takes at most {TASK_MAX}", "problems": ["task"]}
    clean = store.clean(wf)
    probs = workflow_problems(clean, name=str(clean.get("name") or "")) or runner.preflight(clean, _resolve(req))[0]
    if probs:
        return 422, {"error": probs[0], "problems": probs}
    from halo_harness.crew import run_consent
    allow = run_consent.split(body.get("allow_commands") if isinstance(body.get("allow_commands"), list) else [])
    bad = run_consent.problems(allow, clean, {n: (_resolve(req)(n) or {}) for n in allow})
    if bad:  # R ruling 6: before anything runs
        return 422, {"error": bad[0], "problems": bad}
    hold, why = hold_of(body.get("hold_before"), clean)  # P11: before anything runs
    if why:
        return 422, {"error": f"Wait for me before: {why}", "problems": ["hold_before"]}
    full = str(wf.get("name") or name)
    status, out = N.start(req, cwd, body.get("model"), run_argv(full, task, allow, hold))
    return status, ({**out, "workflow": full} if status == 202 else out)


_NAME = r"(?P<name>[a-z][a-z0-9-]{0,47})"
ROUTES: list = [
    ("GET", r"^crew/workflows$", get_workflows),
    ("GET", rf"^crew/workflow/{_NAME}$", get_workflow),
    ("POST", rf"^crew/workflow/{_NAME}$", owner_only(post_workflow)),
    ("PUT", rf"^crew/workflow/{_NAME}$", owner_only(put_workflow)),
    ("DELETE", rf"^crew/workflow/{_NAME}$", owner_only(delete_workflow)),
    ("POST", r"^crew/workflow-cost$", owner_only(post_cost)),
    ("POST", r"^crew/run$", owner_only(post_run)),  # 3.6.0.6 P: Run it
    ("GET", rf"^crew/run-asks/{_NAME}$", get_run_asks),  # 3.6.0.32 R: Run it's ticks
]
