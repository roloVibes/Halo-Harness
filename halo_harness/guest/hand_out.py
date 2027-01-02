"""halo_harness.guest.hand_out -- a client (Claude Code through its plugin, or any MCP client through `halo mcp serve`),
as main, hands one bounded task to an agent Halo runs on the person's OWN local model (Halo 3.6.0.26 H; 3.6.0.32 C;
docs/GUEST.md "Hand-outs"). OFF until he sets `guest.hand_out local`. CLIENT-INDEPENDENT: nothing of the Claude Code
plugin, its hooks or its session watch is imported here (the watch hands in its pairing: HandOuts.cut).

    setting() -> (value, raw)         read once by the bridge at its start: "off" | "local" (anything else reads "off")
    env_of(project) -> env            3.6.0.27 W: the environment his own session there resolves an Ollama host with
    choose(model, state_dir, env) -> (ref, host, line)   the model checked as his own (model.hand_out_why); '' = ok
    on_host(ref, env) -> line         one read of the host's model list before a start ('' = it is there)
    loaded_on(host) -> [{model, window}] | None   3.6.0.27 W: one read of the server's loaded list (None: not known)
    models(state_dir, env) -> rows    what Halo KNOWS of each allowed model (never a guess), <= MAX_ROWS, <= MAX_BYTES
    best_window(state_dir, host, name, digest) -> a row's best_window   3.6.0.41: the window sweep's result
    frame(goal, acceptance, files, mode) -> the worker's user prompt (the session's system prompt is never touched)
    HandOuts                          the bridge's jobs: start, state, result in parts, stop; its child rows in the tree

A worker is `halo -p --output-format json --strict-mcp-config --offline` (no tool server, nothing but loopback and his
own local hosts on the network) and a SEALED run (argv_of, worker_env: `--bare`, no settings layer, its own empty
Claude config folder, no session kept, no secret in its environment, every model it would call checked as his own
local one: guest.worker_refuses), a CHILD of the bridge started through subprocess_safe.Popen after the bridge ran
closing.install() (Windows: born in the bridge's Job; POSIX: its own session, watching the bridge) and recorded in the
children ledger as the bridge's. Its prompt goes on stdin. `none` = `--tools ""`, `read_only` = `--permission-mode
plan --tools Read,Grep,Glob` (its plan file in the job's own folder): a print run turns every ask (a read outside the
project folder) into a recorded denial, so nothing waits for a person. The wall clock is this
module's timer: the polite `shutdown` on the worker's socket, then closing's stop of the pid (children_stop). A job's
record lives in this process and in `<guest dir>/<claude pid>.job.<id>.json` (0600) while the bridge lives; the
bridge's end removes it, guest.sweep_dead removes a dead bridge's.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Callable, Optional

SETTING = "guest.hand_out"
VALUES = ("off", "local")
TURNS, TURNS_CAP = 12, 40
MINUTES, MINUTES_CAP = 10, 60
JOBS_CAP, HOST_CAP = 2, 1
# a task's own caps: task_of enforces them, the tool's schema and halo_capabilities' limits read them (C1-7)
GOAL_CHARS, CHECKS, CHECK_CHARS, FILES, FILE_CHARS = 4000, 10, 300, 50, 500
PART = 20_000  # characters of the answer per part
MAX_ROWS, MAX_BYTES = 40, 8192
MINUTE_S = 60.0  # the wall clock's minute (a test's clock is shorter)
POLL_S = 1.0  # the worker's socket read, and at most one progress notification, per second
POLITE_S = 10.0  # after the polite shutdown, closing's stop of the pid
PAIR_NS = 5_000_000_000  # a hook line of the call and the call itself land this close together
LOG_LINES = 20
TOOL = "halo_hand_out"  # its hook line names it mcp__plugin_halo-guest_halo-guest__halo_hand_out
COST = "free (local)"
READ_ONLY_TOOLS = "Read,Grep,Glob"  # read_only's whole tool set: no Bash, PowerShell, Agent, Workflow or web
ALLOWED = ("allowed: ol:<model> or ol:<model>@<host> on an Ollama host at a local address (your own machine or "
           "network) with no key, or with a key and `hand_out: true` on its entry in ollama.hosts")
# 3.6.0.32 C2 (ruling 3): what halo_models, halo_capabilities, `halo guest status` and the doctor say when no host qualifies
QUALIFY_LINE = ("no host qualifies: a hand-out runs on an Ollama host in ollama.hosts whose address is local, with no key, "
                "or with a key and `hand_out: true` on its entry (Halo then checks that its name resolves to local "
                "addresses only)")
DID_NOT_ANSWER = "it did not answer"
# 3.6.0.32 C2 (check C2-3): every host that qualifies was read once and none answered (it qualifies: not QUALIFY_LINE)
NONE_ANSWERS = ("no host answers now: the hosts that qualify for a hand-out (left_out names them) did not answer one "
                "read of their model list; is Ollama running there?")
OFF_LINE = "hand-outs are off: `halo config set guest.hand_out local` turns them on (then reconnect this server)"
POLICIES = ("local",)  # 3.6.0.32 C: the execution policies of this build (guest/capabilities.py); no other name is read
from halo_harness.model import HAND_OUT_OFF  # noqa: E402  (3.6.0.38 C2: halo_models' why for a shielded entry)
# 3.6.0.38 C2 (ruling 7): halo_hand_out's refusal of a model whose host entry says hand_out: false
OFF_ENTRY = "its entry in ollama.hosts says hand_out: false; halo_models lists the models that can"
# 3.6.0.38 C3 (P4): a job's end waits this long for the Steward's model's line (not at all once the server closes)
STEWARD_NOTE_WAIT_S = 8.0


def setting() -> "tuple[str, object]":
    try:
        from halo_harness.theme import get_config_value
        raw = get_config_value(SETTING, None)
    except Exception:
        raw = None
    value = raw.strip().lower() if isinstance(raw, str) else "off"
    return (value if value in VALUES else "off"), raw


def setting_line() -> str:
    """`halo doctor`'s and `halo guest status`' words for the setting."""
    value, raw = setting()
    if raw is not None and value == "off" and not (isinstance(raw, str) and raw.strip().lower() == "off"):
        return f"hand-outs: off ({SETTING} is {raw!r}: only off or local are read)"
    return ("hand-outs: local (Claude Code, or another MCP client through `halo mcp serve`, may hand bounded tasks to "
            "your own local models)" if value == "local"
            else "hand-outs: off")


# ---- the model ------------------------------------------------------------------------------------------------------
def _routes(state_dir) -> dict:
    try:
        from halo_harness.providers.config import load_routes
        path = Path(state_dir) / "routes.json"
        return load_routes(path if path.exists() else None) or {}
    except Exception:
        return {}


def env_of(project) -> dict:
    """3.6.0.27 W (ruling 2): the environment his own Halo session in `project` resolves an Ollama host with -- the
    settings' `env` block over this process's (config.settings.Settings.effective_env, trust-filtered as a session's).
    The bridge lists, resolves and checks a host with it, and a worker on a host made from OLLAMA_HOST (no
    `ollama.hosts` entry) is given the URL the bridge checked (worker_env's `ollama_url`): the sealed worker reads no
    settings layer, so what halo_models listed and the check allowed is where its calls go."""
    try:
        from halo_harness.config.claude_json import is_trusted, load_claude_json
        from halo_harness.config.settings import resolve_settings
        return resolve_settings(project, trusted=is_trusted(project, load_claude_json())).effective_env
    except Exception:
        return dict(os.environ)


def choose(model, state_dir, env=None) -> "tuple[str, object, str]":
    """(the ref the worker runs, its parsed ModelRef, '') or ('', None, the one line said)."""
    from halo_harness.model import NOT_LOCAL, hand_out_why, parse_model_ref, resolve_default_model_raw
    routes = _routes(state_dir)
    given = " ".join(str(model or "").split())[:200]
    default = not given
    if default:
        try:
            given = str(resolve_default_model_raw(routes) or "")
        except Exception:
            given = ""
        if not given:
            return "", None, f"no model given and Halo has no default model; {ALLOWED}"
    if given.startswith("-"):
        return "", None, f"{given} is not a model ref; {ALLOWED}"
    try:
        ref = parse_model_ref(given, routes)
        why = hand_out_why(ref, env) if ref.provider == "ollama" else NOT_LOCAL
    except Exception:
        ref, why = None, NOT_LOCAL
    from halo_harness.providers.chatgpt_route import refuse_for_others  # 3.6.0.51: the ChatGPT plan's sentence
    plan = refuse_for_others(ref if ref is not None else given)
    if plan:
        return "", None, plan
    if why:
        head = f"no model given and Halo's default model {given}" if default else given
        if why == HAND_OUT_OFF:  # 3.6.0.38 C2 (ruling 7): no ALLOWED tail (it would call this local host allowed)
            return "", None, f"{head} cannot take a hand-out: {OFF_ENTRY}"
        head += " is not local" if why == NOT_LOCAL else f" cannot take a hand-out ({why})"
        return "", None, f"{head}; {ALLOWED}"
    return given, ref, ""


def _host(ref, env=None):
    from halo_harness.providers.ollama import resolve_ollama_host
    return resolve_ollama_host(ref.host, env) if ref.provider == "ollama" else None


def host_key(ref, env=None) -> str:
    host = _host(ref, env)
    return f"ollama:{host.name}" if host is not None else f"{ref.provider}:local"


def _names(host) -> Optional[set]:
    from halo_harness.providers import ollama as O
    if O.host_is_openai_dialect(host):
        payload = O.probe_openai_models(host, timeout=5.0)
        tags = None if payload is None else {"models": O._openai_models_as_tags(payload)}  # noqa: SLF001 (its catalog's reader)
    else:
        tags = O.fetch_tags(host, timeout=5.0)
    if not isinstance(tags, dict):
        return None
    return {str(m.get("name") or m.get("model") or "") for m in tags.get("models") or [] if isinstance(m, dict)}


def on_host(ref, env=None) -> str:
    """'' when the model is on its host; else the line said before anything starts (hf: has no list to read)."""
    host = _host(ref, env)
    if host is None:
        return ""
    try:
        names = _names(host)
    except Exception:
        names = None
    if names is None:
        return f"the Ollama host {host.name} does not answer: nothing was started"
    if ref.model not in names and f"{ref.model}:latest" not in names:
        return f"{ref.model} is not on {host.name}: nothing was started (halo_models lists what is)"
    return ""


def loaded_on(host) -> "Optional[list]":
    """3.6.0.27 W (ruling 3): what the server says is loaded now, `[{model, window}]` (its name and its window as the
    server gives them, nothing else), from ONE read of its loaded list (`/api/ps`, the timeout of the other reads);
    None when the read failed (an OpenAI-dialect host has no such list: None, nothing is read)."""
    from halo_harness.providers import ollama as O
    if host is None or O.host_is_openai_dialect(host):
        return None
    try:
        got = O.fetch_ps(host, timeout=5.0)
    except Exception:
        got = None
    rows = got.get("models") if isinstance(got, dict) else None
    if not isinstance(rows, list):
        return None
    out = []
    for m in rows:
        name = str((m or {}).get("name") or (m or {}).get("model") or "") if isinstance(m, dict) else ""
        if name:
            w = m.get("context_length")
            out.append({"model": name, "window": w if isinstance(w, int) and not isinstance(w, bool) else "not known"})
    return out


def _loaded_now(name: str, loaded: "Optional[list]"):
    from halo_harness.providers.ollama import ollama_names_match
    if loaded is None:
        return "not known"
    hit = next((e for e in loaded if ollama_names_match(e["model"], name)), None)
    return {"window": hit["window"]} if hit else False


QUICK_MS = 1000  # a first call's server load time under this does not show a load of the worker's (a warm call reports a little)


def model_was(was_loaded: "Optional[bool]", window, calls: list) -> str:
    """3.6.0.27 W (ruling 5, after the check): what the packet says of the model's load. `was_loaded` and `window`: the
    start's read of the loaded list (None: not read); `calls`: the worker's calls in Halo's traffic records
    (`num_ctx_sent`, `load_ms` = the server's own load time of that call). Loaded at another window than a call
    carried: the server loaded it again at that call's window."""
    def ms_of(c):
        v = c.get("load_ms")
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if was_loaded is None:
        return "not known"
    if was_loaded:
        other = next((c for c in calls if isinstance(window, int) and isinstance(c.get("num_ctx_sent"), int)
                      and c["num_ctx_sent"] != window), None)
        if other is None:
            return "was loaded"
        took = f" in {ms_of(other) / 1000.0:.1f} s" if ms_of(other) is not None else ""
        return f"loaded again at {other['num_ctx_sent']:,} (was loaded at {window:,}){took}"
    ms = next((ms_of(c) for c in calls if ms_of(c) is not None), None)
    if ms is not None and ms >= QUICK_MS:
        return f"loaded in {ms / 1000.0:.1f} s"
    return "not loaded at the start; not known whether its calls loaded it"


def waits_line(model: str, host_name: str, loaded: list, refs: list) -> str:
    """3.6.0.27 W (ruling 4): the line said before a start when another model is loaded on the host and this one is
    not: which is loaded (its window), what loading this one may do, and the two ways on."""
    def at(e) -> str:
        return f"at a {e['window']:,} window" if isinstance(e.get("window"), int) else "at a window it does not name"
    if len(loaded) == 1:
        head, them, using = f"{loaded[0]['model']} is loaded on {host_name} {at(loaded[0])}", "it", "it"
    else:
        names = ", ".join(f"{e['model']} ({at(e)})" for e in loaded[:-1]) + f" and {loaded[-1]['model']} ({at(loaded[-1])})"
        head, them, using = f"{names} are loaded on {host_name}", "them", "one of them"
    ways = f"hand the task to {' or '.join(refs)}, or call again with load: true" if refs else "call again with load: true"
    return (f"{head}: loading {model} there may unload {them} or wait behind {them}, and a session using {using} then "
            f"waits for it to load again: nothing was started ({ways})")


def _allowed(ref_raw: str, state_dir, env) -> bool:
    try:
        from halo_harness.model import hand_out_why, parse_model_ref
        return hand_out_why(parse_model_ref(ref_raw, _routes(state_dir)), env) == ""
    except Exception:
        return False


def _chats(host, refs: list) -> str:
    """The first of `refs` (the server's order) that is not an embedding-only model by its catalog; '' when none."""
    from halo_harness.providers.ollama import ollama_names_match
    try:
        from halo_harness.providers.ollama import get_catalog
        caps = {str(e.get("name") or e.get("model") or ""): e.get("capabilities") or []
                for e in get_catalog(host).get("models") or [] if isinstance(e, dict)}
    except Exception:
        caps = {}
    for r in refs:
        name = r[3:].rsplit("@", 1)[0] if "@" in r else r[3:]
        c = next((v for k, v in caps.items() if ollama_names_match(k, name)), [])
        if not ("embedding" in c and "completion" not in c):
            return r
    return ""


def _yes_no(value) -> str:
    return "yes" if value is True else "no" if value is False else "not known"


def _known(m: dict, key: str):
    v = ((m or {}).get(key) or {}).get("value")
    return v if v is not None else "not known"


# 3.6.0.41: a halo_models row's `best_window`, the window sweep's result (providers/local_sweep.py; its record in the
# fit store under "sweeps"): never one of another build of the model or of another server
SWEEP_SOURCE = "the window sweep"
SWEEP_WHY_CHARS = 160
SWEEP_OTHER_BUILD = ("not known: the window sweep kept for it was measured on another build of this model (another "
                     "digest)")
SWEEP_OTHER_SERVER = ("not known: the window sweep kept for it was measured under another server (another Ollama "
                      "version or other fit settings)")
SWEEP_UNTOLD = ("not known: a window sweep is kept for it, but whether it was measured on this build and this server "
                "cannot be told (a digest or the server's version is not known)")


def best_window(state_dir, host, name: str, digest, versions: Optional[dict] = None):
    """The window sweep's result for `name` on `host`: {window (the sweep's pick, or "no pick"), at (its date and time),
    why (the sweep's reason, cut short), source} when the sweep kept is of this build (`digest`, from the host's model
    list) and of this server (its version, read at most once per host per halo_models call (`versions`) and only when
    a sweep is kept, with the host's fit settings: local_sweep.load's rule); "not known" when none is kept; else the
    line that says why it is not this build's (never its window)."""
    from halo_harness.providers import local_sweep as S
    try:
        rec = S.load(state_dir, host.url, name, any_build=True)
    except Exception:
        rec = None
    if not isinstance(rec, dict):
        return "not known"
    if not digest or not rec.get("digest"):
        return SWEEP_UNTOLD
    if rec["digest"] != digest:
        return SWEEP_OTHER_BUILD
    versions = {} if versions is None else versions
    if host.url not in versions:
        try:
            from halo_harness.providers.ollama import cached_ollama_version
            versions[host.url] = cached_ollama_version(host)
        except Exception:
            versions[host.url] = None
    try:
        from halo_harness.providers.ollama_hw import load_server
        server = load_server(host, versions[host.url])
    except Exception:
        server = None
    if server is None or not isinstance(rec.get("server"), dict):
        return SWEEP_UNTOLD
    if rec["server"] != server:
        return SWEEP_OTHER_SERVER
    pick, at = rec.get("pick"), rec.get("at")
    why = " ".join(str(rec.get("why") or "").split()) or "no pick yet: the sweep did not reach its end"
    if len(why) > SWEEP_WHY_CHARS:
        why = why[:SWEEP_WHY_CHARS - 3].rstrip() + "..."
    try:  # never time.localtime(None): that is now
        when = (time.strftime("%Y-%m-%d %H:%M", time.localtime(at))
                if isinstance(at, (int, float)) and not isinstance(at, bool) else "not known")
    except (ValueError, OverflowError, OSError):
        when = "not known"
    return {"window": pick if isinstance(pick, int) and not isinstance(pick, bool) else "no pick", "at": when,
            "why": why, "source": SWEEP_SOURCE}


def label(host) -> str:
    """A host as a line names it: its entry's name, never its address (an entry with no name is named by its url)."""
    name = str(getattr(host, "name", "") or "")
    try:
        import ipaddress
        ipaddress.ip_address(name.strip("[]"))
        return "an ollama.hosts entry with no name"
    except ValueError:
        pass
    return "an ollama.hosts entry with no name" if not name or any(c in name for c in ":/") else name


def hosts_why(env=None) -> list:
    """3.6.0.32 C2 (ruling 3): [(host, why)] for every host Halo has (`ollama.hosts`, or the one made from
    OLLAMA_HOST); why '' = a hand-out may use it (model.hand_out_why: no host is read, a name may be resolved; 3.6.0.38
    C2: an entry that says hand_out: false is left out with HAND_OUT_OFF).
    3.6.0.38 C1 (P5): native entries before OpenAI-dialect entries, config order kept inside each kind (a stable sort
    here only: halo_models, halo_capabilities and no_host_line follow; a session's host order does not move)."""
    from halo_harness.model import hand_out_why, parse_model_ref
    from halo_harness.providers.ollama import host_is_openai_dialect, resolve_ollama_hosts
    try:
        found = list(resolve_ollama_hosts(env))
    except Exception:
        found = []
    out = []
    for host in found:
        tail = "" if getattr(host, "synthesized", False) else f"@{host.name}"
        try:
            why = hand_out_why(parse_model_ref(f"ol:x{tail}", {}), env)
        except Exception:
            why = "its entry could not be read"
        out.append((host, why))
    out.sort(key=lambda hw: host_is_openai_dialect(hw[0]))
    return out


def no_host_line(env=None, rows=None) -> str:
    """`halo guest status`' and the doctor's words when hand-outs are on and no host qualifies ('' otherwise): each host
    left out by its entry's name with why, and what would qualify. It reads no host. `rows`: a `hosts_why` the caller
    already made (the doctor makes one pass for its guest rows)."""
    if setting()[0] != "local":
        return ""
    rows = hosts_why(env) if rows is None else rows
    if any(not why for _h, why in rows):
        return ""
    left = "; ".join(f"{label(h)}: {why}" for h, why in rows)
    return QUALIFY_LINE + (f" (left out: {left})" if left else "")


def same_machine_line(rows=None, env=None) -> str:
    """3.6.0.38 C1 (P5): the doctor's words when hand-outs are on and an OpenAI-dialect entry and a native entry that
    both qualify are one machine by their addresses (`peers.ollama_share.same_machine`); '' otherwise. It names the
    entries, never an address, and reads no host: whether the proxy forwards to that Ollama is not known."""
    if setting()[0] != "local":
        return ""
    from halo_harness.peers.ollama_share import same_machine
    from halo_harness.providers.ollama import host_is_openai_dialect
    rows = hosts_why(env) if rows is None else rows
    ok = [h for h, why in rows if not why]
    pairs = [(p, n) for p in ok if host_is_openai_dialect(p) for n in ok
             if not host_is_openai_dialect(n) and same_machine(p.url, n.url)]
    said = "; ".join(
        f"{label(p)} (openai dialect) and {label(n)} are one machine by their addresses in ollama.hosts: through "
        f"{label(p)} Halo cannot read what is loaded, so a hand-out's load guard does not hold there, and the profiles "
        f"saved under {label(n)}'s name do not apply to {label(p)}" for p, n in pairs)
    return f"Hand-out hosts: {said}" if said else ""


def why_empty(hosts: list, left: list) -> dict:
    """With no host listed: {none_answers: NONE_ANSWERS} when a host that qualifies got no answer, else
    {none_qualify: QUALIFY_LINE}; {} when a host is listed (halo_models and halo_capabilities say the same)."""
    if hosts:
        return {}
    if any(r.get("why") == DID_NOT_ANSWER for r in left):
        return {"none_answers": NONE_ANSWERS}
    return {"none_qualify": QUALIFY_LINE}


def steward_by_config(state_dir) -> Optional[str]:
    """3.6.0.38 C2 (P3, ruling 1): the Steward's model ref by Studio's own rule with no host read, or None: a RUNNING
    Steward job's own model (its state file, as studio/ollama_steward_api.get_steward reads it), else
    ollama_steward.agent.choose_model with no local rows (config alone: ollama.steward.model, else a local
    compactionModel; none / off give None). Never the automatic ranking (it reads hardware cards and loaded lists), so
    the answer is the same on every call while nothing changes."""
    try:
        from halo_harness.ollama_steward import job_state
        st = job_state.status(state_dir)
        if st.get("running"):
            model = st.get("model")
            return model.strip() if isinstance(model, str) and model.strip() else None
        from halo_harness.ollama_steward.agent import choose_model
        return choose_model(state_dir=state_dir, local=[])[0]
    except Exception:
        return None


def _steward_at(state_dir, env) -> "Optional[tuple[str, str]]":
    """(host name, model name) of steward_by_config when it is an Ollama ref on a host Halo has; else None."""
    try:
        from halo_harness.model import parse_model_ref
        from halo_harness.providers.ollama import resolve_ollama_host
        raw = steward_by_config(state_dir)
        ref = parse_model_ref(raw, _routes(state_dir)) if raw else None
        host = resolve_ollama_host(ref.host, env) if ref is not None and ref.provider == "ollama" else None
        return (host.name, ref.model) if host is not None else None
    except Exception:
        return None


def models(state_dir, env=None) -> dict:
    """{models: [...], more?, hosts, left_out?, none_qualify?}: the models of the Ollama hosts a hand-out may use, each
    with what Halo knows of it and whether the server has it loaded now (`loaded_now`); each host's block names
    everything loaded there. 3.6.0.32 C2 (ruling 3): every host left out, by its entry's name, with why; when none
    qualifies, QUALIFY_LINE. 3.6.0.38 C2 (P3): `steward: true` on the row of the Steward's model (steward_by_config)
    and on its host's block, or its left-out entry; no other row, block or entry carries the key. 3.6.0.41: each row's
    `best_window` (best_window), beside `verified_window` (the fit evidence of a load), which stays as it was."""
    from halo_harness.providers.measured import measured_for
    from halo_harness.providers.ollama import get_catalog, ollama_names_match
    from halo_harness.ollama_steward.tuner_notes import by_line, read as read_notes
    rows, hosts, left, versions = [], [], [], {}
    s_host, s_model = _steward_at(state_dir, env) or (None, None)
    for host, why in hosts_why(env):
        ref_tail = "" if getattr(host, "synthesized", False) else f"@{host.name}"
        mark = {"steward": True} if host.name == s_host else {}
        if why:
            left.append({"host": label(host), "why": why, **mark})
            continue
        try:
            catalog = get_catalog(host)
        except Exception:
            catalog = {}
        loaded = loaded_on(host)
        if not (catalog.get("models") or []) and loaded is None:
            left.append({"host": label(host), "why": DID_NOT_ANSWER, **mark})
            continue
        hosts.append({"host": host.name, "loaded_now": loaded if loaded is not None else "not known", **mark})
        for entry in catalog.get("models") or []:
            name = str((entry or {}).get("name") or (entry or {}).get("model") or "")
            if not name:
                continue
            caps = entry.get("capabilities") or []
            info = entry.get("model_info") or {}
            trained = next((v for k, v in info.items() if str(k).endswith(".context_length") and isinstance(v, int)), None)
            m = measured_for(host, name, state_dir=state_dir)
            window = _known(m, "window")
            row = {"ref": f"ol:{name}{ref_tail}", "host": host.name,
                   "trained_window": trained if trained else "not known",
                   "verified_window": window.get("verified") or "not known" if isinstance(window, dict) else window,
                   "best_window": best_window(state_dir, host, name, entry.get("digest"), versions),
                   "tok_s": _known(m, "tok_s"), "cold_load_s": _known(m, "load_s"),
                   "tool_calling": _yes_no(True if "tools" in caps else False if caps else None),
                   "loaded_now": _loaded_now(name, loaded), "cost": COST}
            guide = read_notes(state_dir, host.name, name, digest=entry.get("digest")).get("guide")
            if guide and guide.get("text"):
                row["tuner_guide"] = f"the tuner's guide ({by_line(guide)}): {str(guide['text'])[:300]}"
            if mark and ollama_names_match(name, s_model):
                row["steward"] = True
            rows.append(row)
    out = {"models": rows[:MAX_ROWS], "hosts": hosts, **({"left_out": left} if left else {}), **why_empty(hosts, left)}
    if len(rows) > MAX_ROWS:
        out["more"] = len(rows) - MAX_ROWS
    while out["models"] and len(json.dumps(out)) > MAX_BYTES:
        out["models"].pop()
        out["more"] = len(rows) - len(out["models"])
    return out


# ---- what the worker is sent ----------------------------------------------------------------------------------------
def handed_by(client: Optional[str]) -> str:
    """3.6.0.32 C2 (ruling 11): who handed the task, as the worker is told it: Claude Code's words as they always were;
    another client by the name it gave itself; "another program" when it gave none."""
    from halo_harness.guest import TITLE
    from halo_harness.guest.server import CLIENT
    if not client or client == TITLE:
        return "a Claude Code session"
    return "another program" if client == CLIENT else client


def frame(goal: str, acceptance: list, files: list, mode: str, client: Optional[str] = None) -> str:
    """The worker's user prompt: who handed the task, the goal, the files, the checks and the one JSON line that answers
    them."""
    lines = [f"Halo hands you one task from {handed_by(client)}. Do only this task, then answer in plain text.",
             "You have no tools: answer from what is written here." if mode == "none" else
             "You may read and search files in the project folder; you change nothing and run no command.",
             "", "The task:", goal.strip()]
    if files:
        lines += ["", FILES_HEAD] + [f"- {f}" for f in files]
    if acceptance:
        lines += ["", CHECKS_HEAD] + [f"{i}. {c}" for i, c in enumerate(acceptance, 1)]
        lines += ["", ANSWER_HOW, ANSWER_SHAPE]
    return "\n".join(lines) + "\n"


# frame's own sentences; a helper's contract (agent/helper_contract.py, 3.6.0.37 P7) tells them too
FILES_HEAD = "Files the task is about:"
CHECKS_HEAD = "Checks your answer must meet:"
ANSWER_HOW = "End your answer with one line of JSON that answers each check, in order, like this:"
ANSWER_SHAPE = '{"acceptance": [{"n": 1, "met": "yes", "why": "one short line"}]}'


def answers(text: str, checks: list) -> list:
    """Each check with the worker's answer when its last JSON line gave all of them in the asked shape; else every
    one "not answered" (never invented)."""
    for line in reversed((text or "").strip().splitlines()):
        s = line.strip().strip("`").strip()
        if not (s.startswith("{") and '"acceptance"' in s):
            continue
        try:
            got = json.loads(s).get("acceptance")
        except (ValueError, AttributeError):
            break
        if (isinstance(got, list) and len(got) == len(checks)
                and all(isinstance(g, dict) and str(g.get("met") or "").lower() in ("yes", "no") for g in got)):
            return [{"check": c, "answer": f"{str(g['met']).lower()}: {' '.join(str(g.get('why') or '').split())[:300]}"}
                    for c, g in zip(checks, got)]
        break
    return [{"check": c, "answer": "not answered"} for c in checks]


def argv_of(model: str, project, turns: int, mode: str, folder, session_id: str) -> list:
    """The worker's command line, from the helper Studio's new-session start uses (selfexec.python_argv). A SEALED
    run (after the review): `--bare` (no hook of any source, no plugin, no CLAUDE.md or other instruction file, no
    memory read or written, no sub-agent definitions, no tool server), `--setting-sources ""` (no user, project or
    local settings file: no allow rule, added folder, `env` block or permission mode from a file; the job's own
    `--settings` is all it has), `--no-session-persistence` with the bridge's `session_id` (no transcript, no history
    entry; the bridge removes what a hard end leaves), and its own model as its small model. read_only: plan mode
    AND only READ_ONLY_TOOLS (plan mode alone allows read-only Bash anywhere, sub-agents and web reads); `folder` is
    the job's own folder (plan mode's plan file; the worker's Claude config folder, worker_env)."""
    from halo_harness.selfexec import python_argv
    argv = [*python_argv(unbuffered=True), "-p", "--output-format", "json", "--strict-mcp-config", "--offline",
            "--bare", "--setting-sources", "", "--settings",
            json.dumps({"disableAllHooks": True, "plansDirectory": str(folder)}),
            "--no-session-persistence", "--session-id", session_id,
            "--model", model, "--small-model", model, "--cwd", str(project), "--max-turns", str(turns)]
    if mode == "none":
        return argv + ["--tools", ""]
    return argv + ["--permission-mode", "plan", "--tools", READ_ONLY_TOOLS]


PROXY_NAMES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")  # any case: a worker calls only hosts a proxy never carries


def worker_env(environ, folder=None, ollama_url: Optional[str] = None) -> dict:
    """The worker's environment: this process's, minus every secret (providers.config.child_env_without_login: any
    name with TOKEN, KEY, SECRET, CREDENTIAL or PASSWORD, every AWS_* and Google's application login, Claude Code's
    own), the proxy settings (a proxy URL can hold a password, and loopback and his local hosts are never proxied:
    providers.http.pick_proxy), the model choices of the person's shell (HALO_MODEL, HALO_MODEL_SMALL: argv names
    the worker's one model) and an orchestra run's mark; plus WORKER_MARK (every model it would call is checked as
    his own local one) and, with `folder`, Claude Code's config folder pointed at the job's own empty folder
    (providers.config.child_env_without_login: nothing under ~/.claude is read or written by a worker). The worker
    reads the env file itself, for his own keyless hosts only. 3.6.0.27 W (ruling 2): `ollama_url`, the URL the
    bridge resolved and checked for a host made from OLLAMA_HOST (env_of), is the worker's OLLAMA_HOST."""
    from halo_harness.guest import WORKER_MARK
    from halo_harness.providers.config import child_env_without_login
    from halo_harness.remote.session_identity import PARENT_ENV
    env = child_env_without_login(dict(environ), config_folder=folder)
    from halo_harness.guest import BESIDE_MARK
    from halo_harness.providers.config import host_key_names
    drop = {"HALO_ORCHESTRA_RUN", PARENT_ENV, "HALO_MODEL", "HALO_MODEL_SMALL", BESIDE_MARK}
    # the name a host keeps its key under need not look like a key: a key set in the shell that started the client
    # never rides into a worker (found by the reviewer of 3.6.0.32); the provider layer reads it from Halo's env file
    drop |= host_key_names()
    env = {k: v for k, v in env.items() if k not in drop and k.upper() not in PROXY_NAMES}
    env[WORKER_MARK] = "1"
    if ollama_url:
        env["OLLAMA_HOST"] = ollama_url
    return env


# ---- the arguments ---------------------------------------------------------------------------------------------------
def _int(args: dict, key: str, default: int, cap: int) -> int:
    v = args.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    return max(1, min(cap, int(v)))


def _strs(value, most: int, each: int) -> "Optional[list]":
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > most or not all(isinstance(x, str) for x in value):
        return None
    return [" ".join(x.split())[:each] for x in value if x.strip()]


def task_of(args: dict) -> "tuple[Optional[dict], str]":
    policy = args.get("execution_policy")
    if policy is not None and policy not in POLICIES:
        return None, (f"there is no execution policy {' '.join(str(policy).split())[:40]!r} in this installation: "
                      "halo_capabilities lists the ones it has")
    goal = args.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        return None, f"goal is the task in plain words (at most {GOAL_CHARS:,} characters)"
    mode = args.get("mode")
    if mode not in ("none", "read_only"):
        return None, "mode is none (no tools) or read_only (reads in the project folder); nothing else in this release"
    acceptance, files = _strs(args.get("acceptance"), CHECKS, CHECK_CHARS), _strs(args.get("files"), FILES, FILE_CHARS)
    if acceptance is None:
        return None, f"acceptance is a list of at most {CHECKS} checks, each at most {CHECK_CHARS} characters"
    if files is None:
        return None, f"files is a list of at most {FILES} paths"
    return {"goal": goal.strip()[:GOAL_CHARS], "mode": mode, "acceptance": acceptance, "files": files,
            "turns": _int(args, "max_turns", TURNS, TURNS_CAP), "minutes": _int(args, "max_minutes", MINUTES, MINUTES_CAP),
            "wait": args.get("wait") is not False, "load": args.get("load") is True}, ""


# ---- one job ----------------------------------------------------------------------------------------------------------
def _private(path: Path, data: dict) -> None:
    from halo_harness.guest.server import _private_file
    try:
        _private_file(path, json.dumps(data).encode("utf-8"))
    except OSError:
        pass


class Job:
    def __init__(self, owner: "HandOuts", task: dict, model: str, key: str, args: dict) -> None:
        self.id = uuid.uuid4().hex
        self.owner, self.task, self.model, self.key = owner, task, model, key
        self.aid = f"halo-{self.id[:12]}"
        self.session_id = uuid.uuid4().hex  # the worker's own session (--session-id): what a hard end leaves is removed
        self.state = "running"
        self.t0, self.t_ns = time.monotonic(), time.time_ns()
        self.t1: Optional[float] = None
        self.cut = owner.cut(args) if owner.cut is not None else None  # as the plugin's hook cuts the call's input
        self.parent = "main"
        self.proc = None
        self.entry: Optional[dict] = None
        self.live: dict = {"current": "starting", "turns": 0, "tokens_in": 0, "tokens_out": 0, "last_text": ""}
        self.result: Optional[dict] = None  # the worker's json line
        self.log: deque = deque(maxlen=LOG_LINES)
        self.why = ""  # why it was stopped
        self.done = threading.Event()
        self.step = 0  # progress, increasing
        self._stop_asked = threading.Event()
        self._client = None
        # 3.6.0.27 W: the host's loaded list read once at the start (None: not known), whether this model was in it,
        # the URL a worker on a host made from OLLAMA_HOST is given (env_of), and what the server did (at the end)
        self.before: Optional[list] = None
        self.was_loaded: Optional[bool] = None
        self.loaded_window = None  # the window the start's read named for this job's model (when it was loaded)
        self.ollama_url: Optional[str] = None
        self.beside = False  # started with load: true while another model was loaded there (guest.BESIDE_MARK)
        self.server: Optional[dict] = None
        self._note_lock = threading.Lock()  # 3.6.0.38 C3: who writes server's steward_note last (_say)
        self._note_final = False
        # 3.6.0.38 C3, after the review (B1): the end path has read the worker's end record and set the final state
        # (halo_job says it from here): the checks are answered from here, not only once `done` is set
        self.settled = False

    # what is said of it
    def minutes(self) -> float:
        return round(((self.t1 or time.monotonic()) - self.t0) / 60.0, 2)

    def counts(self) -> "tuple[int, int, int]":
        """(turns, tokens in, tokens out): ONE meaning each, the same in the tool's results and in Studio's row
        (3.6.0.32 C2; docs/GUEST.md "The numbers"). turns: the model's calls that could use tools, what the turn cap
        counts; tokens: every call's prompt and answer tokens. While the job runs: the last reading of the worker's own
        socket; after its end: the FINAL counts from the worker's own end record (`model_calls`, `usage`), the last
        reading only where the record has none (a job ended hard has no record)."""
        r = self.result or {}
        usage = r.get("usage") if isinstance(r.get("usage"), dict) else {}

        def num(v, fallback) -> int:
            return v if isinstance(v, int) and not isinstance(v, bool) else int(fallback or 0)
        return (num(r.get("model_calls"), self.live.get("turns")), num(usage.get("input_tokens"), self.live.get("tokens_in")),
                num(usage.get("output_tokens"), self.live.get("tokens_out")))

    def brief(self) -> dict:
        turns, t_in, t_out = self.counts()
        return {"job_id": self.id, "state": self.state, "model": self.model, "mode": self.task["mode"],
                "goal": self.task["goal"][:200], "step": self.live.get("current") or "", "turns": turns,
                "tokens": {"in": t_in, "out": t_out},
                "minutes": self.minutes(), **({"stopped_by": self.why} if self.why else {})}

    def text(self) -> str:
        return str((self.result or {}).get("result") or self.live.get("last_text") or "")

    def packet(self, part: int = 1) -> dict:
        text = self.text()
        parts = max(1, -(-len(text) // PART))
        part = max(1, min(part, parts))
        r = self.result or {}
        usage = r.get("usage") if isinstance(r.get("usage"), dict) else {}
        out = {**self.brief(), "summary": text[(part - 1) * PART:part * PART], "part": part, "parts": parts,
               "acceptance": answers(text, self.task["acceptance"]) if self.settled else [],
               "permission_denials": r.get("permission_denials") or [], "num_turns": r.get("num_turns"),
               "usage": usage, "total_cost_usd": r.get("total_cost_usd"), "cost_complete": r.get("cost_complete"),
               "cost": COST, "stop_reason": r.get("stop_reason"), "subtype": r.get("subtype")}
        if self.server is not None:
            out["server"] = self.server
        if parts > 1:
            more = f"; call halo_job_result with part {part + 1} for the next" if part < parts else ""
            out["cut"] = (f"the answer is {len(text):,} characters, cut into {parts} parts of {PART:,}: this is part "
                          f"{part} (characters {(part - 1) * PART + 1:,} to {min(len(text), part * PART):,}){more}")
        if self.state == "failed":
            out["exit_code"] = self.proc.returncode if self.proc is not None else None
            out["log_tail"] = "\n".join(self.log)[-2048:]
        return out

    def own_calls(self) -> list:
        """Halo's own traffic records of the worker's session (ollama_steward/ledger), read ONCE at the job's end."""
        from halo_harness.ollama_steward.ledger import read_calls
        since = time.monotonic() - self.t0 + 120.0
        return [c for c in read_calls(self.owner.state_dir, since=since) if c.get("session") == self.session_id]

    def server_said(self, calls: Optional[list] = None) -> dict:
        """3.6.0.27 W (ruling 5): what happened on the server, from what Halo already has: the windows the worker's
        calls carried (`calls`: own_calls), whether the model was loaded before (the start's read of the loaded list
        and the server's own load times: `model_was`), and with `load: true` what was loaded before it. Not known says
        so. 3.6.0.38 C3 (P4): `steward_note` is added after it, by steward_note (only with the Steward's job on and
        an event in the job's own turn calls)."""
        calls = self.own_calls() if calls is None else calls
        windows = list(dict.fromkeys(c["num_ctx_sent"] for c in calls if isinstance(c.get("num_ctx_sent"), int)))
        out: dict = {"window": windows[0] if len(windows) == 1 else windows or "not known",
                     "model_was": model_was(self.was_loaded, self.loaded_window, calls)}
        if self.task.get("load"):
            out["loaded_before"] = self.before if self.before is not None else "not known"
        return out

    def steward_note(self, calls: list) -> None:
        """3.6.0.38 C3 (P4): `server.steward_note`, one line, only when `ollama.steward.job` is on (this process's
        config, read as `setting()` reads guest.hand_out), the server is not closing, and this job's own TURN calls
        carry a cut prompt, a reply that hit its budget or a CPU spill (ollama_steward/hand_out_note.py). In line:
        Halo's rules on those calls alone (no model, no network, nothing written). Then the Steward's model, only
        when HandOuts.steward_gate lets it, on ONE daemon thread this end waits for at most STEWARD_NOTE_WAIT_S (not
        at all once the server closes); a line that comes later replaces `server` with a new dict (_say)."""
        from halo_harness.agent.postmortem import turn_rows
        from halo_harness.ollama_steward import hand_out_note as N
        from halo_harness.ollama_steward.job import enabled
        from halo_harness.providers.ollama import resolve_ollama_hosts
        owner = self.owner
        rows = turn_rows(calls)
        said = N.events(rows) if rows and not owner._closing and enabled() else ""
        if not said:
            return
        env = env_of(owner.project)
        ctx, found, clause = N.rules_part(owner.state_dir, rows, resolve_ollama_hosts(env))

        def say(tail: str, words: str = "") -> str:
            return N.note(len(rows), said, clause, tail, words)
        why, ask = owner.steward_gate(self, env) if ctx is not None else ("the rules' pass failed", None)
        if ask is None:
            self._say(say(f"The Steward's model was not asked: {why}."), final=True)
            return
        back = threading.Event()
        try:
            threading.Thread(target=self._steward_line, args=(ask, ctx, found, say, back), daemon=True,
                             name=f"halo-steward-line-{self.id[:8]}").start()
        except Exception as e:  # no thread: nothing asked, the slot is given back
            owner.steward_done(self)
            self._say(say(f"The Steward's model was not asked: {type(e).__name__}."), final=True)
            return
        end = time.monotonic() + STEWARD_NOTE_WAIT_S
        while not back.is_set() and not owner._closing and time.monotonic() < end:
            back.wait(min(0.1, max(0.0, end - time.monotonic())))

    def _steward_line(self, ask: tuple, ctx: dict, found: list, say: Callable, back: threading.Event) -> None:
        """The thread: on this job's machine, ONE read of the Steward host's loaded list (the load guard's own
        reader) and nothing more unless its model is loaded there; then "is asked" (after the review, B1: a client
        that reads the result during the end's wait knows a later read has the line) and the one call; its first
        line, said as what that model said. Nothing is applied, landed or written."""
        from halo_harness.ollama_steward import hand_out_note as N
        from halo_harness.peers.ollama_share import same_machine
        raw, ref, host, mine = ask
        try:
            if mine is None or same_machine(host.url, mine.url):
                got = _loaded_now(ref.model, loaded_on(host))
                if not isinstance(got, dict):
                    why = ("it is not loaded and shares this job's machine" if got is False else
                           "whether it is loaded is not known and it shares this job's machine")
                    self._say(say(f"The Steward's model was not asked: {why}."), final=True)
                    return
            self._say(say(f"The Steward's model {raw} is asked: a later halo_job_result has its line."), final=False)
            t0 = time.monotonic()
            try:
                words = N.ask(raw, ctx, found, self.owner.steward_caller or N.live, state_dir=self.owner.state_dir)
            except Exception as e:  # its type only: a message can name an address
                self._say(say(f"The Steward's model {raw} gave no line ({type(e).__name__})."), final=True)
                return
            # a call its time limit stopped comes back with no text and no error (agent/loop.call_small_model): past
            # the limit, the line does not say an answer came
            none = ("the answer held no line" if time.monotonic() - t0 < N.STEWARD_NOTE_S else
                    f"no answer came within its {N.STEWARD_NOTE_S:g} seconds, or the answer held no line")
            self._say(say(f"The Steward's model {raw} said: ", words) if words
                      else say(f"The Steward's model {raw} gave no line ({none})."), final=True)
        except Exception as e:
            self._say(say(f"The Steward's model {raw} gave no line ({type(e).__name__})."), final=True)
        finally:
            self.owner.steward_done(self)
            back.set()

    def _say(self, text: str, *, final: bool) -> None:
        """`server` replaced by a NEW dict with `steward_note` (a reader may be writing the old one out); once a final
        line is said, nothing replaces it."""
        with self._note_lock:
            if self._note_final:
                return
            self._note_final = final
            self.server = {**(self.server or {}), "steward_note": text}

    # its life
    def run(self) -> None:
        try:
            self._start()
            self._watch()
        except Exception as e:  # never a hang: a job that could not run says so
            self.log.append(f"{type(e).__name__}: {e}")
            self.state = "failed"
        finally:
            self._end()

    def _start(self) -> None:
        from halo_harness import subprocess_safe as subprocess
        from halo_harness.remote.session_identity import PARENT_ENV
        folder = self.owner.plans(self)
        folder.mkdir(parents=True, exist_ok=True)
        argv = argv_of(self.model, self.owner.project, self.task["turns"], self.task["mode"], folder, self.session_id)
        env = worker_env(os.environ, folder, ollama_url=self.ollama_url)
        env.update({PARENT_ENV: f"guest:{self.owner.sid}", "PYTHONIOENCODING": "utf-8"})
        if self.beside:
            from halo_harness.guest import BESIDE_MARK
            env[BESIDE_MARK] = "1"
        kw: dict = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
                    "cwd": str(self.owner.project), "env": env}
        if os.name == "nt":
            kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            kw["start_new_session"] = True  # its own session: a signal to the bridge's group is not its end
        self.proc = subprocess.Popen(argv, **kw)
        from halo_harness import children
        self.entry = children.register(self.proc.pid, "guest-worker", argv, job=self.id)
        self.owner.save(self)
        self._out = []
        self._readers = [threading.Thread(target=fn, daemon=True, name=f"halo-handout-{what}-{self.id[:8]}")
                         for fn, what in ((self._read_out, "out"), (self._read_err, "err"))]
        for t in self._readers:
            t.start()
        prompt = frame(self.task["goal"], self.task["acceptance"], self.task["files"], self.task["mode"],
                       getattr(self.owner, "client", None))
        try:
            self.proc.stdin.write(prompt.encode("utf-8"))
            self.proc.stdin.close()
        except OSError:
            pass

    def _read_out(self) -> None:
        try:
            self._out.append(self.proc.stdout.read())
        except (OSError, ValueError):
            pass

    def _read_err(self) -> None:
        try:
            for raw in iter(self.proc.stderr.readline, b""):
                self.log.append(raw.decode("utf-8", "replace").rstrip()[:200])
        except (OSError, ValueError):
            pass

    def _watch(self) -> None:
        limit = self.t0 + self.task["minutes"] * MINUTE_S
        while self.proc.poll() is None:
            if time.monotonic() >= limit and not self._stop_asked.is_set():
                self.stop(f"the wall clock ({self.task['minutes']} minutes)")
            self._read_socket()
            self.owner.tick(self)
            try:
                self.proc.wait(POLL_S)
            except Exception:
                pass

    def _read_socket(self) -> None:
        """The worker's main row from its own socket's `agents` (its tool now, turns, tokens, last words). The socket is
        found by the session the bridge gave the worker (`--session-id`), never by the pid it started: an installed
        Halo's python can be a launcher whose CHILD is the real program, registered under another pid (3.6.0.32 C2)."""
        try:
            if self._client is None:
                from halo_harness.remote import registry
                from halo_harness.remote.client import ControlClient, default_token_for
                row = next((r for r in registry.list_live() if isinstance(r, dict)
                            and r.get("session_id") == self.session_id), None)
                if row is None:
                    return
                self._client = ControlClient(str(row.get("endpoint") or ""), default_token_for(row), timeout=2.0)
            rows = (self._client.call("agents").get("result") or {}).get("agents") or []
        except Exception:
            self._drop_client()
            return
        main = next((r for r in rows if isinstance(r, dict) and not r.get("parent")), None)
        if main:
            for k in ("current", "turns", "tokens_in", "tokens_out", "last_text"):
                if main.get(k) is not None:
                    self.live[k] = main[k]

    def _drop_client(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                client.close()
            except Exception:
                pass

    def stop(self, why: str, polite_s: Optional[float] = None) -> str:
        """The polite `shutdown` on its socket, then (POLITE_S later) closing's stop of the pid. Its words."""
        if self.done.is_set():
            return f"the job has ended ({self.state})"
        if self._stop_asked.is_set():
            return "the stop was asked already; the job has not ended yet"
        self._stop_asked.set()
        self.why = why
        threading.Thread(target=self._stop_now, args=(why, POLITE_S if polite_s is None else polite_s), daemon=True,
                         name=f"halo-handout-stop-{self.id[:8]}").start()
        return "the stop is asked: the agent ends at its next step, its process within seconds"

    def _stop_now(self, why: str, polite_s: float) -> None:
        try:
            if self._client is None:
                self._read_socket()
            if self._client is not None:
                self._client.call("shutdown", via="halo guest", reason=f"hand-out stopped: {why}")
        except Exception:
            pass
        if self.done.wait(polite_s):
            return
        self.end_hard()

    def end_hard(self) -> None:
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            if self.entry is not None:
                from halo_harness.children_stop import stop_entry
                stop_entry(self.entry, timeout=5.0)
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass

    def _end(self) -> None:
        proc = self.proc
        if proc is not None:
            try:
                proc.wait(30)
            except Exception:
                self.end_hard()
        for t in getattr(self, "_readers", ()):
            t.join(5.0)
        raw = b"".join(getattr(self, "_out", []) or [])
        for line in reversed(raw.decode("utf-8", "replace").splitlines()):
            if line.startswith("{"):
                try:
                    got = json.loads(line)
                except ValueError:
                    continue
                if isinstance(got, dict) and got.get("type") == "result":
                    self.result = got
                    break
        self._drop_client()
        self.t1 = time.monotonic()
        r = self.result or {}
        state = self.state
        if self._stop_asked.is_set() or r.get("capped") == "max_turns":
            state = "stopped"
            self.why = self.why or f"the turn cap ({self.task['turns']} turns)"
        elif state != "failed":
            state = "done" if r and not r.get("is_error") else "failed"
        # 3.6.0.40: Studio's row takes the end BEFORE halo_job can say it. What follows (the traffic read, the removal
        # of the worker's folder and session) takes a while on a slow disk; with the state set first, halo_job said
        # "done" while the worker's row in Studio still said "running" for that long.
        try:
            self.owner.row_ended(self, state)
        except Exception:
            pass
        self.state = state
        self.settled = True
        if self.proc is not None:
            from halo_harness import children
            children.unregister(self.proc.pid)
        calls: list = []
        try:
            calls = self.own_calls()  # ONE traffic read per job end: server_said and the Steward's line share it
            self.server = self.server_said(calls)
        except Exception:
            pass
        try:
            if self.server is not None:
                self.steward_note(calls)  # 3.6.0.38 C3 (P4): before done, so a `wait` answer carries it
        except Exception:
            pass
        try:
            self.owner.forget(self)
            self.owner.ended(self)  # its file is saved BEFORE done: close() waits on done, then removes it (finding 8)
        finally:
            self.done.set()


class HandOuts:
    """The jobs of one bridge. `tree`/`feed` None: no Studio rows (sessions open no socket here)."""

    def __init__(self, project, *, sid: str, directory: Path, claude_pid: int, tree=None, state_dir=None,
                 notify: Optional[Callable] = None) -> None:
        self.project, self.sid, self.dir, self.claude_pid = Path(project), sid, Path(directory), int(claude_pid)
        self.tree = tree
        self.notify = notify  # (job) -> None: a progress notification for a waiting call, at most one a second
        if state_dir is None:
            from halo_harness.providers.config import default_state_dir
            state_dir = default_state_dir()
        self.state_dir = Path(state_dir)
        self.jobs: "dict[str, Job]" = {}
        self._closing = False
        self.lines: deque = deque(maxlen=64)  # the hook lines of hand-out calls: {agent, input, ts}
        # the plugin's session watch: (the call's arguments) -> the input its hook line carries (feed.GuestFeed.cut_call);
        # None without the watch (`halo mcp serve`): no hook line comes, a worker's row stays under main
        self.cut: Optional[Callable] = None
        self.client: Optional[str] = None  # 3.6.0.32 C2: the client's own name (guest/tools.Tools); None: Claude Code's words
        self._lock = threading.RLock()
        # 3.6.0.38 C3 (P4): (model, system, user, *, state_dir, timeout_s) -> {"text"}: the Steward's one call for a
        # finished job's line (None: hand_out_note.live, no pack policy warmed); the job whose line is being written
        self.steward_caller: Optional[Callable] = None
        self._noting: Optional[object] = None

    def running(self) -> list:
        with self._lock:
            return [j for j in self.jobs.values() if not j.done.is_set()]

    def steward_gate(self, job: Job, env) -> "tuple[str, Optional[tuple]]":
        """3.6.0.38 C3 (P4, ruling 5 a, b, c, e; d is the line thread's): ('', (ref string, ModelRef, its host, this
        job's host)) when the Steward's model may be asked for `job`'s line, and this server's one line slot is
        taken; else (why not, None). Its model by config alone (steward_by_config); an Ollama model of his own local
        host (model.own_local_why: never hand_out_why, a host shielded from hand-outs still serves the Steward; never
        an hf: ref, whose session starts a server, never a cloud one); no other hand-out running on its machine
        (peers.ollama_share.same_machine); no other line being written (one at a time, no queue)."""
        from halo_harness.model import own_local_why, parse_model_ref
        from halo_harness.peers.ollama_share import same_machine
        raw = steward_by_config(self.state_dir)
        if not raw:
            return "no Steward model is set", None
        routes = _routes(self.state_dir)
        try:
            ref = parse_model_ref(raw, routes)
            host = _host(ref, env) if ref.provider == "ollama" and own_local_why(ref, env) == "" else None
        except Exception:
            ref, host = None, None
        if host is None:
            return "it is not a local Ollama model", None

        def host_of(j: Job):
            try:
                return _host(parse_model_ref(j.model, routes), env)
            except Exception:
                return None
        for other in self.running():
            h = host_of(other) if other is not job else None
            if h is not None and same_machine(h.url, host.url):
                return "a hand-out is running on its machine", None
        with self._lock:
            if self._noting is not None:
                return "it is answering for another job", None
            self._noting = job
        return "", (raw, ref, host, host_of(job))

    def steward_done(self, job: Job) -> None:
        with self._lock:
            if self._noting is job:
                self._noting = None

    def path(self, job: Job) -> Path:
        return self.dir / f"{self.claude_pid}.job.{job.id}.json"

    def plans(self, job: Job) -> Path:
        """read_only's plan-mode folder (`plansDirectory`): beside the job's file, removed with it."""
        return self.dir / f"{self.claude_pid}.job.{job.id}.plans"

    def save(self, job: Job) -> None:
        if self._closing:  # close() removes the files: nothing is written again once it began (finding 8)
            return
        _private(self.path(job), {"job": job.brief(), "session": {"id": job.session_id, "project": str(self.project)},
                                  **({"result": job.result} if job.result else {})})

    def forget(self, job: Job) -> None:
        """Nothing of a worker is kept after its job: its own folder, and its session (forget_session)."""
        _rmtree(self.plans(job))
        forget_session(self.project, job.session_id)

    def start(self, args: dict) -> "tuple[Optional[Job], str]":
        task, why = task_of(args if isinstance(args, dict) else {})
        if task is None:
            return None, why
        env = env_of(self.project)
        model, ref, why = choose(args.get("model"), self.state_dir, env)
        if not model:
            return None, why
        key = host_key(ref, env)
        with self._lock:
            # 3.6.0.32 C2 (the CI report's part A): only a job whose state is running counts here. halo_job says "done"
            # the moment the state is set, while the job still ends (its row, its folder, its file); close() still
            # waits on `done` (finding 8)
            live = [j for j in self.running() if j.state == "running"]
            if len(live) >= JOBS_CAP:
                return None, f"{JOBS_CAP} hand-outs run now: wait for one to end (halo_job), or stop one (halo_job_stop)"
            if sum(j.key == key for j in live) >= HOST_CAP:
                return None, f"a hand-out runs on {key.split(':', 1)[1]} now: one job per host at a time"
            job = Job(self, task, model, key, args)
            self.jobs[job.id] = job  # held before the host is read: a third call meanwhile is refused
        try:
            why = on_host(ref, env) or self._told(job, ref, env, default=not " ".join(str(args.get("model") or "").split()))
        except Exception:  # (after the review, R5) never a job left in the table that was not started
            why = "the Ollama host could not be read: nothing was started"
        if why:
            with self._lock:
                self.jobs.pop(job.id, None)
            return None, why
        self._row(job)
        threading.Thread(target=job.run, daemon=True, name=f"halo-handout-{job.id[:8]}").start()
        return job, ""

    def _told(self, job: Job, ref, env, *, default: bool) -> str:
        """3.6.0.27 W (ruling 4): the host's loaded list, read once. Its model loaded, nothing loaded, or the read
        failed ("not known"): '' (start). Another model loaded and this one not: with `load: true` start; with no
        model given, a loaded allowed model of that host is taken (the server's order); else the line said before a
        start, with the two ways on. Never raises."""
        host = _host(ref, env)
        if host is None:
            return ""
        job.ollama_url = host.url if getattr(host, "synthesized", False) else None
        loaded = job.before = loaded_on(host)
        if loaded is None:
            return ""
        from halo_harness.providers.ollama import ollama_names_match
        mine = next((e for e in loaded if ollama_names_match(e["model"], ref.model)), None)
        job.was_loaded, job.loaded_window = mine is not None, (mine or {}).get("window")
        if job.was_loaded or not loaded:
            return ""
        if job.task["load"]:
            job.beside = True  # (after the review, R2) loaded beside another model: a spill seen there is not kept
            return ""
        tail = "" if getattr(host, "synthesized", False) else f"@{host.name}"
        refs = [r for r in (f"ol:{e['model']}{tail}" for e in loaded) if _allowed(r, self.state_dir, env)]
        if default:
            pick = _chats(host, refs)
            if pick:
                e = next(e for e in loaded if f"ol:{e['model']}{tail}" == pick)
                job.model, job.was_loaded, job.loaded_window = pick, True, e["window"]
                return ""
        return waits_line(ref.model, host.name, loaded, refs)

    def get(self, job_id) -> Optional[Job]:
        with self._lock:
            return self.jobs.get(str(job_id or ""))

    def by_row(self, aid: str) -> Optional[Job]:
        with self._lock:
            return next((j for j in self.jobs.values() if j.aid == aid), None)

    # ---- the rows --------------------------------------------------------------------------------------------------
    def _row(self, job: Job) -> None:
        if self.tree is None:
            return
        from halo_harness.agent.agent_hooks import spawn_of
        from halo_harness.guest import WORKER_KIND
        self.tree.add(job.aid, parent="main", name=f"Halo: {job.model}", role="Halo", kind=WORKER_KIND,
                      model=job.model, task=job.task["goal"].splitlines()[0][:200],
                      spawn=spawn_of(self.tree, "main", job.task["goal"]), state="running", current="starting",
                      since=time.time())
        self.tree.helper_started(job.aid)
        self.pair()

    def tick(self, job: Job) -> None:
        if self.tree is not None:
            live = job.live
            self.tree.update(job.aid, current=str(live.get("current") or "thinking")[:200], turns=live.get("turns"),
                             tokens_in=live.get("tokens_in"), tokens_out=live.get("tokens_out"))
        self.pair()
        job.step += 1
        if self.notify is not None:
            self.notify(job)

    def row_ended(self, job: Job, state: str) -> None:
        """3.6.0.40: the worker's row takes its end (the state, the time, the last words, the final counts) the moment
        the end is known, before the job's own state says it (Job._end), so halo_job and Studio's row agree."""
        if self.tree is None:
            return
        r = job.result or {}
        turns, t_in, t_out = job.counts()  # 3.6.0.32 C2: the numbers halo_job and halo_job_result give, the same
        self.tree.update(job.aid, state=state, current="", ended=time.time(), last_text=job.text()[-2048:],
                         turns=turns, tokens_in=t_in, tokens_out=t_out,
                         **({"cost_usd": r["total_cost_usd"]} if isinstance(r.get("total_cost_usd"), (int, float)) else {}))

    def ended(self, job: Job) -> None:
        self.save(job)  # the row took the end already (row_ended)

    def saw_call(self, agent: str, given: dict, ts: int) -> None:
        """The feed read a hook line of a hand-out call (who called it, its cut input, its stamp)."""
        with self._lock:
            self.lines.append({"agent": agent or "main", "input": given, "ts": int(ts or 0)})
        self.pair()

    def pair(self) -> None:
        """A worker's row goes under the calling sub-agent only when sure: exactly one hook line of the same cut
        arguments within PAIR_NS of the call, that line matching no other call; else under main."""
        if self.tree is None:
            return
        with self._lock:
            jobs = [j for j in self.jobs.values() if time.time_ns() - j.t_ns <= 4 * PAIR_NS]
            near = lambda j, ln: ln["input"] == j.cut and abs(ln["ts"] - j.t_ns) <= PAIR_NS  # noqa: E731
            for j in jobs:
                mine = [ln for ln in self.lines if near(j, ln)]
                twins = [k for k in self.jobs.values() if k is not j and k.cut == j.cut and abs(k.t_ns - j.t_ns) <= PAIR_NS]
                sure = len(mine) == 1 and not twins
                parent = mine[0]["agent"] if sure else "main"
                if parent != "main" and self.tree.row(parent) is None:
                    parent = "main"
                if parent != j.parent:
                    from halo_harness.agent.agent_hooks import spawn_of
                    j.parent = parent
                    self.tree.update(j.aid, parent=parent, spawn=spawn_of(self.tree, parent, j.task["goal"]))

    # ---- the end -----------------------------------------------------------------------------------------------------
    def close(self, polite_s: float = 1.0, wait_s: float = 8.0) -> None:
        """The bridge ends (Claude Code gives a stdio server well under a second before its signals): every job is
        stopped (politely, then by closing's stop) and its file removed."""
        self._closing = True
        live = self.running()
        for job in live:
            job.stop("the bridge is ending", polite_s=polite_s)
        end = time.monotonic() + wait_s
        for job in live:
            job.done.wait(max(0.0, end - time.monotonic()))
            if not job.done.is_set():
                job.end_hard()
        with self._lock:
            jobs = list(self.jobs.values())
        for job in jobs:
            try:
                os.unlink(self.path(job))
            except OSError:
                pass
            self.forget(job)


def forget_session(project, session_id: str) -> None:
    """A worker's session transcript and its history entry (`--no-session-persistence` removes them at a graceful
    end; this removes what a hard end left: the job's end, HandOuts.close and the sweep of a dead bridge's job file,
    guest/server.sweep). Never raises."""
    from halo_harness.safe_id import is_safe_session_id
    if not is_safe_session_id(session_id or ""):
        return
    from halo_harness.agent import sessions as agent_sessions
    from halo_harness.config.paths import bridge_home, state_slug
    project = Path(project)
    for cwd in dict.fromkeys((project, project.resolve())):
        try:
            log_dir = bridge_home() / "sessions" / state_slug(cwd)  # where agent/log.SessionLog writes
            if not log_dir.is_dir():
                continue
            agent_sessions.forget_session(cwd, session_id)
            for leftover in (log_dir / f"{session_id}.jsonl", log_dir / session_id):
                if leftover.is_dir():
                    _rmtree(leftover)
                elif leftover.exists():
                    leftover.unlink()
            if not any(p.suffix == ".jsonl" or p.is_dir() for p in log_dir.iterdir()):
                _rmtree(log_dir)  # no session of the person's in it: the folder the worker made goes too
        except Exception:
            pass


def _rmtree(path: Path) -> None:
    import shutil
    shutil.rmtree(path, ignore_errors=True)
