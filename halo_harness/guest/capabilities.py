"""halo_harness.guest.capabilities -- `halo_capabilities`: the authoritative, versioned, machine-readable description of
THIS installation of Halo now, for MCP clients (3.6.0.32 C, HH-MCP release 1; the owner's section 3).

    answer(on, state_dir, env, client, watch, row) -> one short JSON answer (<= MAX_BYTES); it starts nothing

CLIENT-INDEPENDENT: nothing of the Claude Code plugin, its hooks or its session watch is imported here.

What it says, and where each part comes from:
* `contract`: CONTRACT and Halo's version;
* `hand_outs`, `execution_policies`: the setting (`guest.hand_out`, read once at the server's start); one policy in
  this build, `local`, on exactly when hand-outs are on. The list can hold other names in a later release; this one
  has none and refuses a request that names one (hand_out.task_of);
* `modes`, `restrictions`: what the code enforces, each restriction with the tests that drive it (RESTRICTIONS);
* `limits`: the code's own caps (hand_out.py), never a copy;
* `capabilities`: TABLE, WRITTEN BY HAND, NEVER COMPUTED. Every row that exists here is `tested` (automated tests on
  stand-ins only). Only the coordinator changes a row to `validated`, at a join, against a recorded real run, and
  then writes that run's record in the row: its date, the system, what was run (problems() refuses a row without one;
  tests/test_mcp_serve.py reads this literal). "Do not advertise unavailable or unvalidated functionality as proven";
* `hosts`: his own local model hosts (the ones halo_models lists), each read once (its model list, as a hand-out's
  start reads it) while hand-outs are on; "not known" when it cannot be read; none is read while they are off;
* `observability`: what Studio shows of THIS client, and what it does not.
"""

from __future__ import annotations

import json
import re
from typing import Optional

CONTRACT = "halo-mcp/1"
MAX_BYTES = 8192
MATURITY = ("validated", "tested", "not available")  # the closed list

# THE MATURITY TABLE: a literal, by hand. A row `validated` carries `record`: "<date>; <system>; <what was run>".
TABLE = {
    "describe_installation": {"tool": "halo_capabilities", "maturity": "tested", "record": ""},
    "discover_models": {"tool": "halo_models", "maturity": "tested", "record": ""},
    "hand_out": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},
    "read_job": {"tool": "halo_job", "maturity": "tested", "record": ""},
    "read_result_in_parts": {"tool": "halo_job_result", "maturity": "tested", "record": ""},
    "stop_job": {"tool": "halo_job_stop", "maturity": "tested", "record": ""},
    "keyed_local_hosts": {"tool": "halo_hand_out", "maturity": "tested", "record": ""},  # 3.6.0.32 C2
}
RECORD = re.compile(r"^\d{4}-\d{2}-\d{2}; (Windows|macOS|Linux)[^;]*; \S.{9,}$")

MODES = [
    {"mode": "none", "worker_may": "answer from what the call sends: no tools"},
    {"mode": "read_only", "worker_may": "read and search files in the project folder (Read, Grep, Glob): no edit, no "
                                        "command, no web, no sub-agent"},
]

_G = "tests/test_guest.py::"
_S = "tests/test_mcp_serve.py::"
RESTRICTIONS = [
    {"name": "one_level_of_delegation",
     "says": "a worker cannot hand out again: it starts with no tool server at all and only the tools of its mode",
     "proved_by": [_S + "test_a_worker_has_no_tool_server_and_cannot_hand_out_again",
                   _G + "test_halo_never_starts_the_bridge_nor_runs_its_hooks_in_its_own_sessions"]},
    {"name": "no_tool_servers_in_a_worker",
     "says": "a worker runs --strict-mcp-config --bare: no tool server, no connector, no plugin, no hook",
     "proved_by": [_S + "test_a_worker_has_no_tool_server_and_cannot_hand_out_again",
                   _G + "test_a_worker_starts_no_claude_even_with_connector_discovery_on",
                   _G + "test_a_worker_is_a_sealed_run_in_each_mode"]},
    {"name": "workers_end_with_their_server",
     "says": "every worker ends with the server that started it: its input closed, killed hard, killed hard inside a "
             "strict outer Job on Windows",
     "proved_by": [_G + "test_closing_a_worker_ends_when_the_bridges_input_closes",
                   _G + "test_closing_a_worker_ends_when_the_bridge_is_killed_hard",
                   _G + "test_closing_a_worker_ends_when_the_bridge_is_killed_hard_inside_a_strict_outer_job",
                   _G + "test_closing_a_worker_of_halo_mcp_serve_ends_when_its_input_closes",
                   _G + "test_closing_a_worker_of_halo_mcp_serve_ends_when_it_is_killed_hard",
                   _G + "test_closing_a_worker_of_halo_mcp_serve_ends_when_killed_hard_inside_a_strict_outer_job"]},
    {"name": "no_network_listener",
     "says": "the server talks over its input and output and opens no network port; its one listening socket is the "
             "loopback control socket every Halo session opens, and each worker opens its own (`halo mcp serve` with "
             "hand-outs off: none); a worker reaches only this machine and his own local model hosts (--offline)",
     "proved_by": [_S + "test_any_mcp_client_uses_halo_mcp_serve_end_to_end_and_studio_says_what_it_is",
                   _S + "test_halo_mcp_serve_opens_its_socket_only_while_hand_outs_are_on",
                   _S + "test_a_worker_has_no_tool_server_and_cannot_hand_out_again"]},
    {"name": "no_write_into_the_callers_folder",
     "says": "mode none has no tools; read_only has only Read, Grep and Glob in plan mode: a write is a recorded denial",
     "proved_by": [_G + "test_read_only_denies_a_write_and_an_ask_and_a_check_not_followed_reads_not_answered",
                   _S + "test_a_worker_has_no_tool_server_and_cannot_hand_out_again"]},
    {"name": "no_command_by_a_worker",
     "says": "no mode gives a worker a shell or any command tool",
     "proved_by": [_G + "test_read_only_runs_no_command_reads_no_login_and_writes_nothing_under_claude",
                   _S + "test_a_worker_has_no_tool_server_and_cannot_hand_out_again"]},
    {"name": "own_local_models_only",
     "says": "a worker runs and calls only his own local models (an Ollama host at a local address, with no key or "
             "with one he marked: keyed_local_hosts): never a paid, cloud or Claude model",
     "proved_by": [_G + "test_only_his_own_local_models_are_allowed_and_a_refusal_starts_nothing",
                   _G + "test_a_worker_calls_only_his_own_local_models_whatever_his_roles_say"]},
    {"name": "no_secret_in_a_worker",
     "says": "a worker's environment carries no login, key, token or proxy setting",
     "proved_by": [_G + "test_the_worker_is_given_no_login_and_no_provider_secret",
                   _G + "test_a_search_finds_the_key_of_a_marked_host_in_nothing_a_worker_or_its_caller_sees"]},
    {"name": "keyed_local_hosts",  # 3.6.0.32 C2: his decision on authenticated local hosts
     "says": "a host with a key serves a hand-out only when he marked its ollama.hosts entry hand_out: true and every "
             "address its name resolves to when the job starts is loopback, private or link-local (offline_ok does not "
             "count); its key is read into the provider layer of the worker's process, not put in its environment or on "
             "its command line; the tests found it in no file under the project or Halo's state folder, prompt, tool "
             "result, job's result, log or Studio's data they searched",
     "proved_by": [_G + "test_a_host_with_a_key_serves_a_hand_out_only_when_he_marked_it_and_halo_finds_it_local",
                   _G + "test_a_search_finds_the_key_of_a_marked_host_in_nothing_a_worker_or_its_caller_sees"]},
]


def problems(table: dict) -> list:
    """What is wrong with a maturity table: a word not on the closed list, or a row `validated` without its record
    (date; system; what was run). [] when nothing is."""
    out = []
    for name, row in (table or {}).items():
        word = (row or {}).get("maturity")
        if word not in MATURITY:
            out.append(f"{name}: {word!r} is not one of {', '.join(MATURITY)}")
        elif word == "validated" and not RECORD.match(str((row or {}).get("record") or "")):
            out.append(f"{name}: validated, but no record of the run (date; system; what was run)")
    return out


def limits() -> dict:
    """Every cap the code has, from the code."""
    from halo_harness.guest import hand_out as H
    return {"jobs_at_once": H.JOBS_CAP, "jobs_per_host": H.HOST_CAP, "goal_chars": H.GOAL_CHARS,
            "checks": H.CHECKS, "check_chars": H.CHECK_CHARS, "files": H.FILES, "file_path_chars": H.FILE_CHARS,
            "turns": H.TURNS, "turns_max": H.TURNS_CAP, "minutes": H.MINUTES, "minutes_max": H.MINUTES_CAP,
            "result_part_chars": H.PART, "model_rows": H.MAX_ROWS, "models_answer_bytes": H.MAX_BYTES,
            "stop_grace_s": H.POLITE_S}


def hosts(on: bool, env: Optional[dict]) -> dict:
    """His own local model hosts (the ones halo_models lists) and whether each answers now: one read of its model list
    each, only while hand-outs are on."""
    from halo_harness.guest import hand_out as H
    rows, left = [], []
    for host, why in H.hosts_why(env):
        if why:  # 3.6.0.32 C2 (ruling 3): every host left out, by its entry's name, with why (no host is read for it)
            left.append({"host": H.label(host), "why": why})
            continue
        if not on:
            rows.append({"host": host.name, "answers": "not known", "why": "not read: hand-outs are off"})
            continue
        try:
            names = H._names(host)  # noqa: SLF001  (the read a hand-out's start makes)
        except Exception:
            names = None
        if names is None:  # 3.6.0.32 C2 (check C2-3): left out with why, as halo_models says it
            left.append({"host": H.label(host), "why": H.DID_NOT_ANSWER})
            continue
        rows.append({"host": host.name, "answers": True, "models": len(names)})
    return {"hand_outs": "on" if on else "off", "hosts": rows, **({"left_out": left} if left else {}),
            **H.why_empty(rows, left)}


def observability(client: str, watch: bool, row: bool, on: bool = True) -> dict:
    """What Studio shows of this client: with the Claude Code plugin (`watch`), its session's agents too. `halo mcp
    serve` opens its row only while hand-outs are `on` (guest/server.serve)."""
    who = client or "not known"
    if not row:
        why = ("this session: sessions open no control socket here (control.enabled is false)" if on or watch else
               "this session: with hand-outs off this server opens no socket, so Studio does not list it")
        return {"client": who, "watch": watch, "studio_shows": [], "not_shown": [why]}
    shows = ["this session, as a row named by its client, watch only",
             "each hand-out as a row under its main, with its model, step, turns and tokens; its Stop works"]
    if watch:
        return {"client": who, "watch": True,
                "studio_shows": shows + ["the Claude Code session's own agents, their tools, its plan and objective "
                                         "(the plugin's hooks)"],
                "not_shown": ["the cost and tokens of the client's own agents (Halo does not read them)"]}
    return {"client": who, "watch": False, "studio_shows": shows,
            "not_shown": ["this client's own agents, their tools, its plan and its objective: only the Claude Code "
                          "plugin's hooks give those (docs/GUEST.md)"]}


def answer(*, on: bool, state_dir=None, env: Optional[dict] = None, client: str = "", watch: bool = False,
           row: bool = True) -> dict:
    """The whole answer. `on`: hand-outs are local; `client`: the name it gave itself; `watch`: the Claude Code plugin's
    session watch is on; `row`: Studio has this session's row. It starts no worker."""
    from halo_harness import __version__
    from halo_harness.guest.hand_out import OFF_LINE, SETTING
    out = {
        "contract": {"name": CONTRACT, "halo_version": __version__},
        "hand_outs": ({"on": True, "setting": f"{SETTING} local"} if on else
                      {"on": False, "turn_on": OFF_LINE.split(": ", 1)[1]}),
        "execution_policies": [{"name": "local", "enabled": bool(on)}],
        "modes": [dict(m) for m in MODES],
        "restrictions": [{"name": r["name"], "says": r["says"]} for r in RESTRICTIONS],
        "limits": limits(),
        "capabilities": [{"name": name, "tool": r["tool"], "available": bool(on) or name == "describe_installation",
                          "maturity": r["maturity"], **({"record": r["record"]} if r["maturity"] == "validated" else {})}
                         for name, r in TABLE.items()],
        "hosts": hosts(on, env),
        "observability": observability(client, watch, row, on),
    }
    while len(json.dumps(out)) > MAX_BYTES and out["hosts"]["hosts"]:
        out["hosts"]["hosts"].pop()
        out["hosts"]["more"] = out["hosts"].get("more", 0) + 1
    return out
