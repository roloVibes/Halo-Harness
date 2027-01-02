"""tests.test_chatgpt_provider -- Halo 3.6.0.51: `chatgpt:<model>` end to end through the real `-p` entry point, against
the stand-in (tests/helpers/mock_chatgpt.py). RUN ONLY AGAINST A STAND-IN: no real OpenAI, scratch homes only.

A streamed answer, a tool-call round trip, the body the plan route takes (no rejected field), the bearer, one refresh
on a 401, a plan limit said in OpenAI's own words, not signed in, the cost line, the picker rows, the child
environment, and no token anywhere in the home but the env file (HALO_DUMP on).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.chatgpt_rig import ChatGPTRig
from tests.helpers.fake_home import build_fake_home
from tests.helpers.mock_chatgpt import REJECTED
from tests.helpers.runner import Ctx, new_registry, print_results, run_all

REPO_DIR = Path(__file__).resolve().parent.parent
MODEL = "chatgpt:gpt-standin-1"
test, TESTS = new_registry()


def _run(fh, prompt, *, extra_args=None, timeout=60):
    env = dict(os.environ)  # the rig's HALO_* (the seams, HALO_ENV_FILE) and BRIDGE_TEST_HOME
    env.pop("BRIDGE_STATE_DIR", None)
    env.pop("HALO_SECRET_CHATGPT_REFRESH", None)  # the child reads the env file, as a real session does
    env.update({"BRIDGE_TEST_NO_BACKGROUND_NET": "1", "PYTHONPATH": str(REPO_DIR), "HALO_DUMP": "1"})
    args = [sys.executable, "-m", "halo_harness", "-p", prompt, "--model", MODEL, "--cwd", str(fh["proj"])]
    return subprocess.run(args + (extra_args or []), env=env, cwd=str(REPO_DIR), capture_output=True, text=True,
                          timeout=timeout)


def _responses(r) -> list:
    return [c for c in r.mock.calls("/v1/responses")]


@test
def test_a_streamed_answer_with_the_plan_body(ctx: Ctx):
    fh = build_fake_home()
    with ChatGPTRig(home=fh["home"]) as r:
        r.signin()
        res = _run(fh, "say hi please")
        ctx.check(f"exit 0, got {res.returncode} stderr={res.stderr[-600:]!r}", res.returncode == 0)
        ctx.check(f"the answer reached stdout, got {res.stdout!r}", "plan-pong" in res.stdout)
        calls = _responses(r)
        ctx.check(f"one /v1/responses call, got {len(calls)}", len(calls) >= 1)
        body, headers = calls[0][3], calls[0][2]
        ctx.check(f"the bearer is an access token the stand-in issued, got {headers.get('Authorization', '')[:12]!r}",
                  headers.get("Authorization", "")[7:] in r.mock.access)
        ctx.check("store false, stream true, input a list",
                  body.get("store") is False and body.get("stream") is True and isinstance(body.get("input"), list))
        ctx.check(f"no rejected field, got {sorted(k for k in REJECTED if k in body)}", not any(k in body for k in REJECTED))
        ctx.check("the model id on the wire", body.get("model") == "gpt-standin-1")
        extra = {k.lower() for k in headers} - {"host", "authorization", "content-type", "accept-encoding",
                                                 "content-length", "accept", "user-agent", "connection"}
        ctx.check(f"no other headers, got {sorted(extra)}", not extra)
        disk = r.every_file_text()
        secrets = list(r.mock.access) + list(r.mock.refresh) + list(r.mock.spent)
        ctx.check("the dumps, session records and logs hold no token", not any(t in disk for t in secrets))
        ctx.check("no token in the output", not any(t in res.stdout + res.stderr for t in secrets))


@test
def test_a_tool_call_round_trip(ctx: Ctx):
    fh = build_fake_home()
    note = fh["proj"] / "note.txt"
    note.write_text("CHATGPT_PLAN_ROUNDTRIP_MARKER\n", encoding="utf-8")
    with ChatGPTRig(home=fh["home"]) as r:
        r.signin()
        r.mock.scenario["tool_name"] = "Read!"
        r.mock.scenario["tool_args"] = {"file_path": str(note)}
        res = _run(fh, "read the note", extra_args=["--permission-mode", "auto"])
        ctx.check(f"exit 0, got {res.returncode} stderr={res.stderr[-600:]!r}", res.returncode == 0)
        calls = _responses(r)
        ctx.check(f"two calls, got {len(calls)}", len(calls) == 2)
        outs = [i for i in calls[-1][3].get("input") or [] if i.get("type") == "function_call_output"]
        ctx.check("the tool's result went back", outs and "CHATGPT_PLAN_ROUNDTRIP_MARKER" in str(outs[0].get("output")))
        tools = calls[0][3]["tools"]
        ctx.check(f"the tools go as one namespace of function tools, got {[t.get('type') for t in tools]}",
                  len(tools) == 1 and tools[0].get("type") == "namespace" and tools[0].get("name") == "halo"
                  and tools[0].get("description") and all(f.get("type") == "function" for f in tools[0]["tools"]))
        replay = [i for i in calls[-1][3].get("input") or [] if i.get("type") == "function_call"]
        ctx.check(f"the replayed call names the namespace, got {replay!r}",
                  replay and all(i.get("namespace") == "halo" for i in replay))


@test
def test_the_stand_in_refuses_flat_tools(ctx: Ctx):
    """The plan route's supported tools are namespaces (OpenAI's preview limits); the stand-in holds Halo to that, and
    `oai:` keeps the flat shape of the public API."""
    from tests.helpers.mock_chatgpt import _tool_problems
    flat = {"type": "function", "name": "Read", "description": "d", "parameters": {"type": "object"}, "strict": False}
    ctx.check("a flat tool is refused", _tool_problems({"tools": [flat], "input": []}) == ["tools"])
    space = {"type": "namespace", "name": "halo", "description": "d", "tools": [flat]}
    ctx.check("a namespace passes", _tool_problems({"tools": [space], "input": []}) == [])
    ctx.check("a namespace with no description is refused",
              _tool_problems({"tools": [{**space, "description": ""}], "input": []}) == ["tools"])
    call = {"type": "function_call", "call_id": "c", "name": "Read", "arguments": "{}"}
    ctx.check("a replayed call without its namespace is refused",
              _tool_problems({"tools": [space], "input": [call]}) == ["input.function_call.namespace"])
    from halo_harness.providers.profiles import resolve_profile
    from halo_harness.providers.responses_request import build_openai_responses_body
    from halo_harness.providers.routing import Route
    from halo_harness.tools.registry import ToolRegistry
    msgs = [{"role": "user", "content": "hi"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "Read", "input": {}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "ok"}]}]
    for provider, want in (("chatgpt", "namespace"), ("openai", "function")):
        route = Route(provider, "gpt-standin-1", "openai-responses")
        b = build_openai_responses_body(system_text="s", messages=msgs, tools=ToolRegistry().definitions(),
                                        route=route, profile=resolve_profile(route))
        ctx.check(f"{provider}: the tools' shape is {want}", {t["type"] for t in b["tools"]} == {want})
        fc = [i for i in b["input"] if i.get("type") == "function_call"]
        ctx.check(f"{provider}: the replayed call's namespace", fc and all(
            i.get("namespace") == ("halo" if provider == "chatgpt" else None) for i in fc))
        ctx.check(f"{provider}: the stand-in's verdict", (_tool_problems(b) == []) == (provider == "chatgpt"))


@test
def test_a_401_refreshes_once_and_goes_on(ctx: Ctx):
    fh = build_fake_home()
    with ChatGPTRig(home=fh["home"]) as r:
        r.signin()
        r.mock.scenario["responses"] = "401"
        res = _run(fh, "say hi please")
        ctx.check(f"exit 0 after one refresh, got {res.returncode} stderr={res.stderr[-600:]!r}", res.returncode == 0)
        refreshes = [c for c in r.mock.calls("/oauth/token") if c[3].get("grant_type") == "refresh_token"]
        ctx.check(f"the child refreshed (one for its first token, one after the 401), got {len(refreshes)}",
                  len(refreshes) == 2)
        ctx.check("the rotated token is in the env file", r.env_file.read_text(encoding="utf-8").count(
            "HALO_SECRET_CHATGPT_REFRESH=") == 1)


@test
def test_a_401_with_a_dead_refresh_is_signed_out(ctx: Ctx):
    fh = build_fake_home()
    with ChatGPTRig(home=fh["home"]) as r:
        r.signin()
        r.mock.scenario["responses"] = "401!"
        r.mock.scenario["refresh"] = "invalid-after-1"  # the child's first refresh (its first token) passes
        res = _run(fh, "say hi please")
        ctx.check(f"fails, got {res.returncode}", res.returncode != 0)
        ctx.check(f"one plain line names the sign-in, got {res.stderr[-400:]!r}", "halo chatgpt signin" in res.stderr)
        refreshes = [c for c in r.mock.calls("/oauth/token") if c[3].get("grant_type") == "refresh_token"]
        ctx.check(f"the call reached OpenAI and got its 401, and the refresh after it was the dead one, got "
                  f"{len(_responses(r))} calls and {len(refreshes)} refreshes",
                  len(_responses(r)) == 1 and len(refreshes) == 2)
        ctx.check("the dead sign-in's token is out of the env file",
                  "HALO_SECRET_CHATGPT_REFRESH=" not in r.env_file.read_text(encoding="utf-8"))


@test
def test_plan_limits_in_openais_words(ctx: Ctx):
    fh = build_fake_home()
    with ChatGPTRig(home=fh["home"]) as r:
        r.signin()
        r.mock.scenario["responses"] = "429!"
        res = _run(fh, "say hi please")
        ctx.check(f"fails, got {res.returncode}", res.returncode != 0)
        ctx.check(f"OpenAI's own message, got {res.stderr[-600:]!r}", "You have reached your usage limit." in res.stderr)
        ctx.check("the usage page is named", "chatgpt.com/settings/usage" in res.stderr)
        r.mock.scenario["responses"] = "failed"
        res = _run(fh, "say hi please")
        ctx.check(f"a mid-stream limit is said too, got {res.stderr[-600:]!r}",
                  "Usage limit reached." in res.stderr and "ChatGPT plan" in res.stderr)


@test
def test_not_signed_in_names_the_command(ctx: Ctx):
    fh = build_fake_home()
    with ChatGPTRig(home=fh["home"]) as r:
        res = _run(fh, "say hi please")
        ctx.check(f"fails, got {res.returncode}", res.returncode != 0)
        ctx.check(f"the line names halo chatgpt signin, got {res.stderr[-400:]!r}", "halo chatgpt signin" in res.stderr)
        ctx.check("nothing was sent", not _responses(r))


@test
def test_rejected_fields_answer_as_the_docs_say(ctx: Ctx):
    from halo_harness.providers.chatgpt_errors import plan_sentence
    from halo_harness.providers.errors import map_upstream_error
    body = {"error": {"code": "subscription_sharing_unsupported_capability", "message": "Unsupported parameter.",
                      "param": "temperature"}}
    status, jb, hdrs = map_upstream_error(400, body, "chatgpt")
    ctx.check(f"the line keeps the words and the param, got {jb!r}", "Unsupported parameter." in jb["error"]["message"]
              and "temperature" in jb["error"]["message"])
    ctx.check("not retried", hdrs.get("x-should-retry") == "false")
    _s, _j, h503 = map_upstream_error(503, {"error": {"code": "subscription_sharing_usage_unavailable"}}, "chatgpt")
    ctx.check("usage unavailable is retried later", h503.get("x-should-retry") == "true")
    ctx.check("another provider's body is untouched", plan_sentence({"error": {"code": "rate_limit"}}) == (None, None))
    from halo_harness.providers.responses_request import build_openai_responses_body
    from halo_harness.model import parse_model_ref
    from halo_harness.providers.profiles import resolve_profile
    from halo_harness.providers.routing import Route
    route = Route("chatgpt", "gpt-standin-1", "openai-responses")
    prof = resolve_profile(route)
    b = build_openai_responses_body(system_text="s", messages=[{"role": "user", "content": "hi"}], route=route,
                                    profile=prof, requested_max_tokens=1000)
    ctx.check("max_output_tokens is never sent on the plan route", "max_output_tokens" not in b)
    ctx.check("the ref parses to the Responses dialect", parse_model_ref(MODEL).dialect == "openai-responses")


@test
def test_cost_pickers_and_child_env(ctx: Ctx):
    from halo_harness.model_display import describe_cost
    from halo_harness.providers.chatgpt_cost import REASON
    with ChatGPTRig() as r:
        line = describe_cost({"cost_unknown": [MODEL], "cost_complete": False}, MODEL)
        ctx.check(f"the cost line gives the plan's reason, got {line!r}", REASON in str(line) and "$0.00" not in str(line))
        from halo_harness.providers.model_enumeration import build_model_rows
        from halo_harness.config.paths import bridge_home
        ctx.check("no chatgpt rows before a sign-in", not [x for x in build_model_rows(bridge_home())
                                                           if str(x.get("ref")).startswith("chatgpt:")])
        r.signin()
        from halo_harness.providers.chatgpt_catalog import refresh_if_stale
        ctx.check("the model list is read", refresh_if_stale(bridge_home(), force=True) is True)
        rows = [x for x in build_model_rows(bridge_home()) if str(x.get("ref")).startswith("chatgpt:")]
        ctx.check(f"the listed models in OpenAI's order, the hidden one left out, got {[x['ref'] for x in rows]}",
                  [x["ref"] for x in rows] == ["chatgpt:gpt-standin-1", "chatgpt:gpt-standin-2"])
        ctx.check("no price on a plan row", all(x.get("price_in_per_m") is None for x in rows))
        ctx.check("the group names the plan", rows[0]["group"].startswith("OpenAI (ChatGPT plan)"))
        from halo_harness.model import parse_model_ref, resolve_model_profile
        prof = resolve_model_profile(parse_model_ref(MODEL), bridge_home())
        ctx.check("the profile carries no price", prof.price_in is None and prof.price_out is None)
        ctx.check("the account's window stands in when models.dev has none", prof.context_tokens == 200000)
        from halo_harness.studio.models_check import _PROVIDER_WORDS, PREFIXES
        ctx.check("models_check knows the prefix and the word", ("chatgpt:", "OpenAI (ChatGPT plan)") in PREFIXES
                  and _PROVIDER_WORDS.get("chatgpt") == "OpenAI (ChatGPT plan)")
        from halo_harness.providers.config import tool_child_env
        child = tool_child_env(dict(os.environ))
        ctx.check("a tool's child never sees the refresh token", "HALO_SECRET_CHATGPT_REFRESH" not in child)
        from halo_harness.redact import _SECRET_ENV_NAMES, redact_for_bugreport, sanitize_text
        rt = os.environ.get("HALO_SECRET_CHATGPT_REFRESH", "")
        ctx.check("the name is in the secret list bugreport harvests", "HALO_SECRET_CHATGPT_REFRESH" in _SECRET_ENV_NAMES)
        ctx.check("redaction by name", rt and rt not in sanitize_text(f"HALO_SECRET_CHATGPT_REFRESH={rt}"))
        ctx.check("the bugreport redaction too", rt not in redact_for_bugreport(f"HALO_SECRET_CHATGPT_REFRESH={rt}"))


@test
def test_the_governor_hands_a_plan_429_straight_back(ctx: Ctx):
    """On api.openai.com the Governor paces and retries a 429; a plan's 429 is its usage limit (OpenAI: pause, do not
    retry), so a call marked `no_retry_429` gets the 429 back after one attempt. Another call is unchanged."""
    from halo_harness.providers.http import governed_upstream
    with ChatGPTRig():  # a scratch home: the Governor's state lives there
        class _R:
            def __init__(self, status):
                self.status, self.headers, self.resp, self.conn, self.body_bytes = status, {"retry-after": "0"}, None, None, None
        n = {"plan": 0, "other": 0}

        def plan():
            n["plan"] += 1
            return _R(429)
        got = governed_upstream("api.example.test", plan, {"agent": "main", "role": "main", "no_retry_429": True})
        ctx.check(f"one attempt, the 429 back, got {n['plan']} {got.status}", n["plan"] == 1 and got.status == 429)
        seq = [429, 200]

        def other():
            n["other"] += 1
            return _R(seq.pop(0))
        got = governed_upstream("api.example.test", other, {"agent": "main", "role": "main"})
        ctx.check(f"another call is still retried, got {n['other']} {got.status}", n["other"] == 2 and got.status == 200)


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped, label="chatgpt provider tests"))
