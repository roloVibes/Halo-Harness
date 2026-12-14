"""tests.test_steward_chat -- Halo 3.3.7.0 R5: the steward's chat (ollama_steward/chat.py, chat_tools.py, chat_acts.py,
chat_log.py; studio/local_steward_chat_api.py; `halo ollama steward chat`), over tests/helpers/chat_rig.ChatHome: a
fake model on 127.0.0.1:0 answering fixed JSON, one reply per call, through the real live call (agent.live_call):

1. a read: the model asks for the card, then answers; the tool's answer went into its next prompt; the log has the
   question, the tool and the answer, the answer with its cost ("local, N s") and the steward's model;
2. a proposal that lands: num_predict citing the window finding -- the profile has it (auto mode);
3. one refused by the guard: num_ctx above the measured cap is dropped with the reason, a change citing no finding is
   refused, and a second change in one answer waits;
4. a bench becomes a button (the bench route, the CLI line); nothing ran;
5. "ask a bigger model": its cost said first (bigger_cost), then one call to the session's main model, a `bigger` row;
6. the CLI prints the answer and the cost; GET / POST local/steward/chat answer the log and a turn.
Never a real model or server.
Run: python -m tests.test_steward_chat
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.helpers.provider_env_defaults import ensure_default_provider_credentials  # noqa: E402
ensure_default_provider_credentials()

from tests.helpers.chat_rig import MAIN, STEWARD, ChatHome  # noqa: E402
from tests.helpers.runner import Ctx, new_registry, print_results, run_all  # noqa: E402

test, TESTS = new_registry()
KEY = "loop|qwen3.8:27b"


def _ask(h, q: str, **kw):
    from halo_harness.ollama_steward.chat import ask
    return ask(h.state, q, **kw)


def _profile():
    from halo_harness.ollama_steward.profiles import all_profiles
    return all_profiles().get(KEY) or {}


@test
def test_a_read_then_the_answer_and_the_log(ctx: Ctx):
    from halo_harness.ollama_steward.chat_log import read
    with ChatHome([{"tool": "card", "args": {"host": "loop"}},
                   {"answer": "The 24 GB card on loop holds nothing else; the 27B's prompts reach 31k of 32k."}]) as h:
        got = _ask(h, "what holds the card on loop?")
        ctx.check(f"the answer, got {got['answer']!r}", got["answer"].startswith("The 24 GB card on loop"))
        ctx.check(f"one tool, the card, got {got['tools']}", [t["tool"] for t in got["tools"]] == ["card"]
                  and "'loop'" in got["tools"][0]["text"])
        ctx.check(f"two calls to the steward's model, got {h.calls(STEWARD)}", h.calls(STEWARD) == 2 and h.calls(MAIN) == 0)
        bodies = [str(r.get("body")) for r in h.mock.requests if str(r.get("path")).startswith("/api/chat")]
        ctx.check(f"the tool's answer went into the next prompt, got {len(bodies)} chat calls",
                  len(bodies) == 2 and "TOOL card" not in bodies[0] and 'TOOL card {"host": "loop"}' in bodies[1])
        ctx.check(f"the cost: local, seconds, got {got['cost']!r}", got["cost"].startswith("local, ") and got["cost"].endswith(" s"))
        rows = read(h.state)
        ctx.check(f"the log: question, tool, answer, got {[r['role'] for r in rows]}", [r["role"] for r in rows]
                  == ["user", "tool", "steward"] and rows[-1]["model"] == f"ol:{STEWARD}@loop"
                  and rows[-1]["cost"] == got["cost"] and rows[0]["text"] == "what holds the card on loop?")
        ctx.check(f"the context is in budget, said, got {got['context_tokens']} {got['left_out']}",
                  0 < got["context_tokens"] <= 6000)


@test
def test_a_proposal_that_lands(ctx: Ctx):
    with ChatHome([]) as h:
        fid = h.finding
    with ChatHome([{"tool": "propose", "args": {"key": KEY, "field": "num_predict", "to": 4096, "why": "room for the reply",
                                                "finding": fid}},
                   {"answer": "num_predict is 4,096 on loop now: the reply has room."}]) as h:
        ctx.check(f"the rig's finding, got {h.finding!r}", h.finding == fid and fid)
        got = _ask(h, "give the 27B's reply more room")
        t = got["tools"][0]
        ctx.check(f"it landed, said, got {t}", t["tool"] == "propose" and t["ok"] and "num_predict 4096" in t["text"])
        ctx.check(f"the profile has it, got {_profile()}", _profile().get("num_predict") == 4096)


@test
def test_the_guard_refuses_one(ctx: Ctx):
    with ChatHome([]) as h:
        fid = h.finding
    with ChatHome([{"tool": "propose", "args": {"key": KEY, "field": "num_ctx", "to": 999999, "why": "bigger",
                                                "finding": fid}},
                   {"tool": "propose", "args": {"key": KEY, "field": "num_ctx", "to": 65536, "why": "no finding"}},
                   {"answer": "The window stays: 999,999 is above what the card measured."}]) as h:
        got = _ask(h, "make the window as big as possible")
        a, b = got["tools"][0], got["tools"][1]
        ctx.check(f"above the cap: dropped with the reason, got {a}", not a["ok"] and "above" in a["text"]
                  and "65536" in a["text"])
        ctx.check(f"no finding cited: refused, the ids named, got {b}", not b["ok"]
                  and b["text"].startswith("a change names the finding it acts on: ") and fid in b["text"])
        ctx.check(f"nothing changed, got {_profile()}", "num_ctx" not in _profile())


@test
def test_a_bench_becomes_a_button(ctx: Ctx):
    with ChatHome([{"tool": "bench", "args": {"model": "qwen3.8:27b", "host": "loop", "quick": True}},
                   {"answer": "A quick bench measures the 27B; press Bench when the card is free."}]) as h:
        got = _ask(h, "how fast is the 27B?")
        b = got["buttons"][0] if got["buttons"] else {}
        ctx.check(f"the one button, got {b}", b.get("verb") == "bench" and b.get("route") == "local/host/loop/bench"
                  and b.get("body") == {"model": "qwen3.8:27b", "quick": True}
                  and b.get("cli") == "halo local bench --host loop --model qwen3.8:27b --quick")
        from halo_harness.ollama_steward.chat_log import read
        ctx.check("the button is in the log", any(r["role"] == "button" and r["action"]["verb"] == "bench" for r in read(h.state)))
        ctx.check(f"nothing ran: no generate, got {h.mock.generated}", h.mock.generated == [])


@test
def test_ask_a_bigger_model(ctx: Ctx):
    from halo_harness.ollama_steward.chat import bigger_cost
    with ChatHome([], main_steps=["The main model's answer: lower the coder's window to 16k."]) as h:
        c = bigger_cost(h.state, "what should I do?")
        ctx.check(f"the cost said first, got {c}", c["model"] == f"ol:{MAIN}@loop" and c["line"].startswith(
            f"ask ol:{MAIN}@loop once: ~") and "free (a local model)" in c["line"])
        got = _ask(h, "what should I do?", bigger=True)
        ctx.check(f"one call to the main model, none to the steward's, got {h.calls(MAIN)} {h.calls(STEWARD)}",
                  h.calls(MAIN) == 1 and h.calls(STEWARD) == 0 and got["answer"].startswith("The main model's answer"))
        from halo_harness.ollama_steward.chat_log import read
        ctx.check("a bigger row", read(h.state)[-1]["role"] == "bigger")


@test
def test_the_cli_and_the_studio_routes(ctx: Ctx):
    from halo_harness.ollama_steward.cli_steward import cmd_ollama_steward
    from halo_harness.studio.api import Request, dispatch
    with ChatHome([{"answer": "Nothing is wrong on loop."}, {"answer": "Still fine."}]) as h:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cmd_ollama_steward(["chat", "is anything wrong?"])
        text = out.getvalue()
        ctx.check(f"the CLI: the answer, then the model and the cost, got {rc} {text!r}", rc == 0
                  and text.startswith("Nothing is wrong on loop.\n") and f"(ol:{STEWARD}@loop: local, " in text)

        def call(method, path, body=None):
            return dispatch(Request(method=method, path=path, query={}, body=body or {}, cwd=Path(h.root),
                                    state_dir=h.state, server=None))
        st, body = call("POST", "local/steward/chat", {"question": "and now?"})
        ctx.check(f"POST local/steward/chat, got {st} {body.get('answer')!r}", st == 200 and body["answer"] == "Still fine."
                  and body["cost"].startswith("local, "))
        st, body = call("GET", "local/steward/chat")
        ctx.check(f"GET: the log and the model, got {[r['role'] for r in body.get('rows') or []]}", st == 200
                  and [r["role"] for r in body["rows"]] == ["user", "steward", "user", "steward"]
                  and body["model"] == f"ol:{STEWARD}@loop")
        st, body = call("POST", "local/steward/chat", {})
        ctx.check(f"no question: 422, got {st}", st == 422)


@test
def test_the_prompts_front_is_byte_identical_from_round_to_round(ctx: Ctx):
    """3.3.8.0 R2 (5b): the guide (system), then the sections that change least, the findings and the events after
    them, the conversation and the question last: a round's prompt starts with the round before's, and a new question
    keeps every section's bytes in front of it (Ollama reuses the KV prefix)."""
    import json as _json
    from halo_harness.ollama_steward import chat
    with ChatHome([{"tool": "card", "args": {"host": "loop"}}, {"answer": "one"}, {"answer": "two"}]) as h:
        _ask(h, "first question?")
        _ask(h, "second question?")
        bodies = [r.get("body") for r in h.mock.requests if str(r.get("path")).startswith("/api/chat")]
    msgs = [b if isinstance(b, dict) else _json.loads(b) for b in bodies]
    system = [next(m["content"] for m in b["messages"] if m["role"] == "system") for b in msgs]
    user = [b["messages"][-1]["content"] for b in msgs]
    ctx.check(f"three calls, got {len(msgs)}", len(msgs) == 3)
    ctx.check("the system text is the same every call, the rules sentence in it", len(set(system)) == 1
              and "The rule:" in system[0])
    ctx.check("round 2 of a question starts with round 1's prompt, byte for byte", user[1].startswith(user[0]))
    front = user[0].split("Calls per model")[0]  # the calls change with every call (the steward's own among them)
    ctx.check(f"a new question keeps the stable sections' bytes in front ({len(front):,} characters)",
              len(front) > 200 and user[2].startswith(front) and "Earlier -- Q: first question?" in user[2][len(front):])
    order = [user[0].find(x) for x in ("Mode:", "Hardware cards:", "Calls per model", "Findings (here", "The last ")]
    ctx.check(f"the stable parts first, the findings and events last, got {order}", -1 not in order and order == sorted(order))
    ctx.check("the budget drops the events first", chat.DROP[0] == "events" and chat.DROP[-1] == "findings")


# ---- 3.6.0.38 P2: the chat gets the card of every configured host with `ssh` (the extra blocks) -----------------

def _dead_url() -> str:
    """A loopback url nothing listens on, its own port (the card cache is keyed by the url)."""
    import socket
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}"
    finally:
        s.close()


def _with_hosts(h, ssh: list, plain: tuple = (), cards: "dict | None" = None) -> None:
    """`loop` plus one entry per name in `ssh` (with `ssh`) and in `plain` (without), each at its own dead port; the
    card reader answers a card per host name (`cards[name]`, else the rig's), None for a name mapped to None."""
    from halo_harness.studio import ollama_hosts_view as V
    from halo_harness.theme import set_config_value
    from tests.helpers.steward_seed import card
    set_config_value("ollama.hosts", [{"name": "loop", "url": h.url}]
                     + [{"name": n, "url": _dead_url(), "ssh": n} for n in ssh]
                     + [{"name": n, "url": _dead_url()} for n in plain])
    cards = cards or {}

    def read(host):
        if host.name in cards:
            return None if cards[host.name] is None else {**cards[host.name], "read_at": "fixture"}
        return {**card(total_mib=24564, kv="q8_0"), "read_at": "fixture"}
    V.READERS["card"] = read
    V.reset_cache()


def _cards_part(text: str) -> str:
    return "Hardware cards:" + text.split("Hardware cards:", 1)[1].split("\n\n", 1)[0] if "Hardware cards:" in text else ""


@test
def test_the_chat_gets_the_card_of_a_configured_ssh_host_with_no_calls(ctx: Ctx):
    import json as _json
    from tests.helpers.steward_seed import card
    with ChatHome([{"answer": "gpu-box has a 10 GiB card."}]) as h:
        _with_hosts(h, ["gpu-box"], plain=("lan-box",), cards={"gpu-box": card(total_mib=10240)})
        got = _ask(h, "what does gpu-box have?")
        bodies = [r.get("body") for r in h.mock.requests if str(r.get("path")).startswith("/api/chat")]
    user0 = (bodies[0] if isinstance(bodies[0], dict) else _json.loads(bodies[0]))["messages"][-1]["content"] if bodies else ""
    part = _cards_part(user0)
    ctx.check(f"the answer came back, got {got['answer']!r}", got["answer"] == "gpu-box has a 10 GiB card.")
    ctx.check(f"gpu-box's card is in the Hardware cards part, got {part!r}", "  Hardware of 'gpu-box' (read fixture):"
              in part and "  GPU 0: a 24 GB card [CUDA] 10.0 GiB, 10.0 GiB free" in part)
    ctx.check("after loop's block, which keeps its place", part.find("Hardware of 'loop'") != -1
              and part.find("Hardware of 'loop'") < part.find("Hardware of 'gpu-box'"))
    ctx.check(f"lan-box (no ssh) is not in that part, got {part!r}", "lan-box" not in part)


@test
def test_an_ssh_host_whose_card_is_not_read_says_so(ctx: Ctx):
    from halo_harness.ollama_steward import chat
    with ChatHome([]) as h:
        _with_hosts(h, ["gpu-box"], cards={"gpu-box": None})
        part = _cards_part(chat.context(chat.env_for(h.state), "q", [])[0])
    ctx.check(f"'gpu-box': no card read, got {part!r}", part.endswith("\n  'gpu-box': no card read"))


@test
def test_the_extra_blocks_have_their_caps(ctx: Ctx):
    from halo_harness.ollama_steward import chat
    from tests.helpers.steward_seed import card
    names = [f"box-{i}" for i in range(1, 6)]
    long_other = [{"name": "p" * 400, "bytes": 0}]
    failed = [{"ok": False, "reader": f"reader-{i}", "detail": "no answer"} for i in range(8)]  # 12 lines in all
    with ChatHome([]) as h:
        _with_hosts(h, names, cards={"box-1": card(others=long_other), "box-2": {**card(), "sources": failed}})
        part = _cards_part(chat.context(chat.env_for(h.state), "q", [])[0])
    blocks = [n for n in names if f"Hardware of '{n}'" in part]
    ctx.check(f"three blocks, got {blocks}", blocks == names[:3] and chat.EXTRA_HOSTS == 3)
    last = part.split("\n")[-1]
    ctx.check(f"one line names the other two and the card tool, got {last!r}", last ==
              "  'box-4', 'box-5': cards not shown here (the card tool reads one: "
              '{"tool": "card", "args": {"host": "<name>"}})')
    other = next((x for x in part.split("\n") if x.startswith("  other: ")), "")
    ctx.check(f"a 400-character line is cut at {chat.EXTRA_LINE_CHARS} with ' ...', got {len(other)} {other[-8:]!r}",
              chat.EXTRA_LINE_CHARS == 160 and len(other) == 2 + 160 and other.endswith("p ..."))
    extra = part.split("Hardware of 'box-1'")[1].split("\n")
    ctx.check("no extra line passes the cap", all(len(x) <= 2 + 160 for x in part.split("\n")) and len(extra) > 3)
    rows = part.split("\n")
    at = {n: next((i for i, x in enumerate(rows) if x.startswith(f"  Hardware of '{n}'")), -1) for n in names[:3]}
    two = rows[at["box-2"]:at["box-3"]] if -1 < at["box-2"] < at["box-3"] else []
    ctx.check(f"a card of 12 lines gives a block of {chat.EXTRA_CARD_LINES}, got {len(two)}: {two[-1:]!r}",
              chat.EXTRA_CARD_LINES == 8 and len(two) == 8 and two[-1] == "  not read: reader-3 (no answer)")


@test
def test_the_jobs_note_context_does_not_move_with_ssh_hosts(ctx: Ctx):
    """His words name the chat: the job's note (agent_prompt.context over rules.gather) gets no extra host."""
    from halo_harness.ollama_steward import agent_prompt as P
    from halo_harness.ollama_steward import chat
    from halo_harness.ollama_steward.rules import gather, run_rules
    from halo_harness.studio import ollama_hosts_view as V

    def job_text(state):
        g = gather(state, **V.readers())
        return P.context(g, {"mode": "review", "findings": run_rules(g)})
    with ChatHome([]) as h:
        _with_hosts(h, [])
        before = job_text(h.state)
        _with_hosts(h, ["gpu-box", "box-2"])
        after, env = job_text(h.state), chat.env_for(h.state)
        chat_ctx = P.context(env["ctx"], {"mode": "review", "findings": env["found"]})
    ctx.check("the job's text is byte for byte the same with two ssh hosts configured", before == after
              and "gpu-box" not in after and "Hardware of 'loop'" in after)
    ctx.check("the chat's ctx holds no extra card: the extra blocks live beside it",
              "gpu-box" not in (env["ctx"].get("cards") or {}) and chat_ctx == after)


@test
def test_a_chat_with_no_ssh_host_gets_no_extra_line(ctx: Ctx):
    from halo_harness.ollama_steward import agent_prompt as P
    from halo_harness.ollama_steward import chat
    with ChatHome([]) as h:
        _with_hosts(h, [], plain=("lan-box",))
        env = chat.env_for(h.state)
        text = chat.context(env, "q", [])[0]
        parts = P.context(env["ctx"], {"mode": env["mode"], "findings": env["found"]}).split("\n\n")
    ctx.check("the cards section is the job context's Hardware part, byte for byte",
              _cards_part(text) == "\n\n".join(p for p in parts if p.startswith("Hardware")) and "lan-box" not in
              _cards_part(text))


@test
def test_the_bigger_models_price_counts_the_extra_block(ctx: Ctx):
    from halo_harness.ollama_steward import chat, chat_log
    from tests.helpers.steward_seed import card
    with ChatHome([]) as h:
        _with_hosts(h, [])
        without = chat.bigger_cost(h.state, "q")["tokens"]
        _with_hosts(h, ["gpu-box"], cards={"gpu-box": card(total_mib=10240)})
        c = chat.bigger_cost(h.state, "q")
        text, _left, n = chat.context(chat.env_for(h.state), "q", chat_log.turns(h.state))
    ctx.check(f"the count grew by the block and is the text's, got {without} -> {c['tokens']} ({n})",
              c["tokens"] > without and c["tokens"] == n and "Hardware of 'gpu-box'" in text
              and f"~{n:,} tokens in" in c["line"])


# ---- 3.6.0.38 P1w: the chat's line for an empty answer says what Halo knows ---------------------------------------

@test
def test_an_empty_answer_says_what_is_known(ctx: Ctx):
    from halo_harness.ollama_steward import chat
    from halo_harness.ollama_steward.chat_log import read

    def caller(reply):
        return lambda *a, **k: dict(reply)
    plain = "the model wrote 700 tokens and none of them was answer text; a thinking model can spend its whole reply thinking"
    ref, empty = f"ol:{STEWARD}@loop", {"text": "", "output_tokens": 700}
    with ChatHome([]) as h:
        from halo_harness.providers import dialect
        from halo_harness.providers.effort_on import set_think_choice
        from halo_harness.theme import get_config_value, set_config_value
        spent = _ask(h, "why?", caller=caller(empty))
        row = read(h.state)[-1]
        bare = _ask(h, "why?", caller=caller({"text": ""}))
        tool = _ask(h, "why?", caller=caller({"text": '{"tool": "card", "args": {"host": "loop"}}', "output_tokens": 9}))
        big = _ask(h, "why?", bigger=True, caller=caller(empty))
        cloud = _ask(h, "why?", model="or:vendor/reasoner", caller=caller(empty))
        long = chat.empty_line(700, "ol:" + "m" * 100 + "@loop")
        # the join's review: the command is named only where it changes the model's next call
        set_think_choice(ref, "on")
        think_on = _ask(h, "why?", caller=caller(empty))
        set_think_choice(ref, "off")
        think_off = _ask(h, "why?", caller=caller(empty))
        set_think_choice(ref, "default")  # no think field is sent for it, so the record's off reaches the call
        think_default = _ask(h, "why?", caller=caller(empty))
        set_think_choice(ref, None)
        dialect.set_fields("loop", STEWARD, {"thinking": "off"})
        already = _ask(h, "why?", caller=caller(empty))
        dialect.reset("loop", STEWARD, "thinking")
        again = _ask(h, "why?", caller=caller(empty))
        set_config_value("ollama.hosts", list(get_config_value("ollama.hosts", default=[]))
                         + [{"name": "proxy", "url": h.url + "/v1", "dialect": "openai"}])
        proxy = _ask(h, "why?", model=f"ol:{STEWARD}@proxy", caller=caller(empty))
        gone = _ask(h, "why?", model=f"ol:{STEWARD}@no-such-host", caller=caller(empty))
    a = spent["answer"]
    ctx.check(f"700 tokens and no answer text, the remedy with the model's ref, word for word, got {a!r}",
              a == f"{plain} (turn it off: halo models dialect {ref} --set thinking=off)" and "tool" not in a
              and len(a) <= chat.EMPTY_ANSWER_CHARS == 240)
    ctx.check(f"models.think set for the ref (on, then off): it comes first, so no dialect command, got "
              f"{think_on['answer']!r} / {think_off['answer']!r}", think_on["answer"] == plain == think_off["answer"])
    ctx.check(f"models.think says default (no think field is sent for it): the command is named, got "
              f"{think_default['answer']!r}", think_default["answer"] == a)
    ctx.check(f"the stored record says off already: no command to run again, got {already['answer']!r}; the field "
              f"reset: the command is back, got {again['answer']!r}", already["answer"] == plain and again["answer"] == a)
    ctx.check(f"an OpenAI-dialect host entry (its wire carries no think field) and a host that does not resolve: no "
              f"command, got {proxy['answer']!r} / {gone['answer']!r}", proxy["answer"] == plain == gone["answer"])
    ctx.check(f"the log's answer row carries the same line, got {row.get('text')!r}", row.get("text") == a
              and row.get("role") == "steward")
    ctx.check(f"no token count: the answer was empty, got {bare['answer']!r}", bare["answer"] == "the model's answer was empty")
    ctx.check(f"a tool on every round: today's line, got {tool['answer']!r} after {len(tool['tools'])} tools",
              tool["answer"] == "the model answered with a tool on its last round" and len(tool["tools"]) == chat.ROUNDS - 1)
    ctx.check(f"the bigger model: no local-model remedy, word for word, got {big['answer']!r}", big["answer"] == plain)
    ctx.check(f"a model that is not an ol: ref gets no dialect command (its record reaches no call), got {cloud['answer']!r}",
              cloud["answer"] == plain and chat.empty_line(700, "hf:local/small-model") == plain)
    ctx.check(f"a long ref: the line is cut at {chat.EMPTY_ANSWER_CHARS} characters, got {len(long)}",
              chat.EMPTY_ANSWER_CHARS == 240 and len(long) == 240 and long.startswith("the model wrote 700 tokens"))


@test
def test_make_steward_writes_what_its_row_said(ctx: Ctx):
    """3.6.0.38 (P6): Make Steward is ONE request (POST local/steward/model): ollama.steward.model, and models.think
    for that ref by the rule -- off on a plain thinking model, low on gpt-oss (it has no off), nothing on a model Halo
    does not read as thinking, nothing when the ref is also a role's model, nothing on an OpenAI-dialect host (its
    calls go out on the OpenAI wire, which never carries models.think); a cloud ref writes the model only. The row
    says the same words before the press (GET local/steward/candidates `make`), the answer after it."""
    from halo_harness.providers.effort_on import think_choice_for
    from halo_harness.studio.api import Request, dispatch
    from halo_harness.theme import get_config_value
    from tests.helpers.sched_rig import SchedHome
    think = {"size": 4000000000, "capabilities": ["completion", "tools", "thinking"],
             "details": {"quantization_level": "Q4_K_M", "parameter_size": "8B"}}
    models = {"plain-think:8b": think, "gpt-oss:20b": think, "role-think:8b": think,
              "small-model:4b": {**think, "capabilities": ["completion", "tools"]}}
    with SchedHome(hosts=[{"name": "gpu-box", "url": "http://gpu-box:11434"},
                          {"name": "proxy", "url": "http://proxy-box:11435", "dialect": "openai"}]) as h:
        h.catalogs["gpu-box"] = {"models": [{"model": m, "name": m, **row} for m, row in models.items()]}
        h.catalogs["proxy"] = {"models": [{"model": "plain-think:8b", "name": "plain-think:8b", **think}]}
        h.config(**{"roles.worker": "ol:role-think:8b@gpu-box"})

        def call(method, path, body=None):
            return dispatch(Request(method=method, path=path, query={}, body=body or {}, cwd=Path(h.root),
                                    state_dir=h.state, server=None))
        ref = {m: f"ol:{m}@gpu-box" for m in models}
        proxy = "ol:plain-think:8b@proxy"
        st, got = call("GET", "local/steward/candidates")
        said = {c["model"]: c.get("make") for c in got.get("candidates") or []}
        base = "Make Steward writes ollama.steward.model = {r}"
        want = {ref["plain-think:8b"]: base + " and models.think[{r}] = off: thinking off",
                ref["gpt-oss:20b"]: base + " and models.think[{r}] = low: thinking low (this model has no off)",
                ref["small-model:4b"]: base + "; no thinking setting for this model",
                ref["role-think:8b"]: base + "; also your worker model: its thinking stays as it is",
                proxy: base + "; models.think is not written: Halo does not send it to an OpenAI-dialect host"}
        for r, words in want.items():
            ctx.check(f"before the press, {r}: got {said.get(r)!r}", said.get(r) == words.format(r=r))
        ref["proxy"] = proxy
        for m, value in (("plain-think:8b", "off"), ("gpt-oss:20b", "low"), ("small-model:4b", None), ("role-think:8b", None),
                         ("proxy", None)):
            st, body = call("POST", "local/steward/model", {"model": ref[m]})
            ctx.check(f"{m}: 200, the answer says what was written, got {st} {body}", st == 200 and body.get("model") == ref[m]
                      and body.get("think") == value and body.get("line", "").startswith(
                          "wrote " + want[ref[m]].format(r=ref[m])[len("Make Steward writes "):] + " (config.json)"))
            ctx.check(f"{m}: config holds exactly that, got {get_config_value('ollama.steward.model')} "
                      f"{think_choice_for(ref[m])}", get_config_value("ollama.steward.model") == ref[m]
                      and think_choice_for(ref[m]) == value)
        st, body = call("POST", "local/steward/model", {"model": "or:vendor/model"})
        ctx.check(f"a cloud ref: the model only, got {st} {body} {get_config_value('models.think')}", st == 200
                  and body.get("think") is None and get_config_value("ollama.steward.model") == "or:vendor/model"
                  and get_config_value("models.think") == {ref["plain-think:8b"]: "off", ref["gpt-oss:20b"]: "low"})
        cloud = got.get("cloud") or []
        ctx.check(f"the cloud block's lines come from the server's numbers, got {cloud}",
                  any("up to 700 tokens out" in x and "it does not watch now" in x for x in cloud)
                  and any("up to 4 calls" in x and "6,000 tokens" in x for x in cloud)
                  and any("'?': price not known" in x for x in cloud)
                  and cloud[-1] == "Make Steward here writes ollama.steward.model only.")


@test
def test_the_twin_command_shows_only_where_it_works(ctx: Ctx):
    """3.6.0.38 (P6): a row whose model does not fit at the steward's window (fits_beside_main False) shows the command
    that makes a full-GPU twin -- never run from Studio -- when its host takes it over Ollama's own API; a row that
    fits, a twin, and an OpenAI-dialect host show none."""
    from halo_harness.studio.api import Request, dispatch
    from tests.helpers.sched_rig import BIG, CODER, SMALL, SchedHome
    from tests.helpers.steward_seed import card
    with SchedHome(card=card(total_mib=32768, kv="q8_0"),
                   hosts=[{"name": "proxy", "url": "http://proxy-box:11435", "dialect": "openai"}]) as h:
        h.catalogs["proxy"] = {"models": [{"model": BIG, "name": BIG, "size": 16804059546, "capabilities": ["tools"]}]}
        h.cards["proxy"] = card(total_mib=10240, kv="q8_0")  # the 27B does not fit there either
        h.config(**{"model": f"ol:{CODER}@pc"})
        st, got = dispatch(Request(method="GET", path="local/steward/candidates", query={}, body={}, cwd=Path(h.root),
                                   state_dir=h.state, server=None))
        by = {c["model"]: c for c in got.get("candidates") or []}
        big = by.get(f"ol:{BIG}@pc", {})
        ctx.check(f"the 27B crowds main out on pc: its twin's command and what it does, got {big.get('twin')}",
                  big.get("fits_beside_main") is False and big.get("twin") == {
                      "cli": f"halo models twin {BIG} --window 8192 --host pc",
                      "says": f"makes {BIG.replace(':', '-halo:', 1)} on pc, loads it there at 8,192 and times one warm "
                              "call; it asks Ollama for every layer on the GPU; the twin then shows as its own row"})
        ctx.check(f"a row that fits: none, got {by.get(f'ol:{SMALL}@pc', {}).get('twin')}",
                  f"ol:{SMALL}@pc" in by and by[f"ol:{SMALL}@pc"].get("twin") is None)
        proxy = by.get(f"ol:{BIG}@proxy", {})
        ctx.check(f"an OpenAI-dialect host: none, got {proxy.get('fits_beside_main')} {proxy.get('twin', 'no row')}",
                  "twin" in proxy and proxy["twin"] is None)


# ---- 3.6.0.25 T: the tuner (ollama_steward/tuner.py, tuner_notes.py) on the bench's fake -------------------------

TUNER = "ant:tuner-test"


def _script(replies: list, seen: list, cost: float = 0.0012):
    """A tuner that answers `replies` round by round (then {"done"}), recording what each round was sent."""
    import json

    def call(model, system, user, *, state_dir=None):
        seen.append({"model": model, "system": system, "user": user})
        r = replies[len(seen) - 1] if len(seen) <= len(replies) else {"done": "finished"}
        return {"text": json.dumps(r), "input_tokens": 1000, "output_tokens": 50, "cost_usd": cost, "local": False}
    return call


def _bench_rig():
    from tests.helpers.bench_rig import BenchRig
    return BenchRig(["sw-up:8b"])


def _mem(rig):
    def read():
        used = sum(int(e.get("size_vram") or 0) for e in (rig.mock.ps_response or {}).get("models") or [])
        return {"used": used, "free": 24 * 2 ** 30 - used, "total": 24 * 2 ** 30}
    return read


@test
def test_no_tuner_picked_no_request_and_the_closed_line(ctx: Ctx):
    from halo_harness.ollama_steward import tuner as T
    with _bench_rig() as rig:
        seen: list = []
        got = T.run(rig.state, rig.host, "sw-up:8b", caller=_script([{"done": "x"}], seen))
        ctx.check(f"no tuner: nothing sent, one line, got {got.get('say')!r}", not seen and got["rounds"] == 0
                  and got["say"].startswith("no tuner model is set"))
        n = len(rig.mock.requests)
        off = T.offer(rig.state, rig.host, "sw-up:8b")
        ctx.check(f"the closed line says what a tuner would do, no request, got {off}", off["tuner"] is None
                  and "write a diagnosis, server advice and a guide" in off["line"] and len(rig.mock.requests) == n)


@test
def test_the_tuner_job_proposals_texts_and_what_is_sent(ctx: Ctx):
    import getpass
    from halo_harness.ollama_steward import tuner as T
    from halo_harness.ollama_steward import tuner_notes as N
    from halo_harness.providers.local_sweep_run import sweep
    with _bench_rig() as rig:
        sweep(rig.host, "sw-up:8b", state_dir=rig.state, card=rig.card, start=98304, max_loads=2, sessions=lambda: [],
              memory=_mem(rig))
        off = T.offer(rig.state, rig.host, "sw-up:8b", tuner=TUNER, card=rig.card)
        ctx.check(f"said before: which model, what is sent, the cost, what it writes, got {off}", off["tuner"] == TUNER
                  and off["sends"].endswith("no file path, no host name, no address, no user name")
                  and "(at most 8 rounds)" in off["cost"] and off["writes"].startswith("nothing to the Ollama store")
                  # after the review: each window it asks for is a load, said before
                  and "each window it asks for is a load on fake: Halo unloads what is loaded and puts it back after, "
                      "at most 6 loads" in off["writes"])
        seen: list = []
        replies = [{"tool": "measure", "args": {"window": 65536}}, {"tool": "measure", "args": {"window": 49152}},
                   {"tool": "measure", "args": {"window": 262144}},
                   {"tool": "measure", "args": {"window": 40960, "num_batch": 512}},
                   {"tool": "write", "args": {"kind": "diagnosis", "text": "it spills at its start: the window is too large"}},
                   {"tool": "write", "args": {"kind": "advice", "settings": [
                       {"key": "OLLAMA_KV_CACHE_TYPE", "value": "q8_0", "why": "halves the KV cache"},
                       {"key": "OLLAMA_SCHED_SPREAD", "value": "1", "why": "not a setting it may advise"}]}},
                   {"tool": "write", "args": {"kind": "guide", "best_at": ["short code edits"], "avoid": ["long PDFs"],
                                               "text": "a quick coder"}},
                   {"done": "tuned"}]
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script(replies, seen), card=rig.card,
                    memory=_mem(rig))
        ctx.check(f"measured, kept, refused, counted, got {got.get('say')!r}", got["measured"] == 2 and got["kept"] == 1
                  and got["refused"] == 2 and got["dropped"] == 1 and got["rounds"] == 8)
        from halo_harness.providers import local_sweep as S
        rec = S.load(rig.state, rig.host.url, "sw-up:8b")
        ctx.check(f"the proposal became the pick only by the sweep's rule, got {rec['pick']} {rec['why']!r}",
                  rec["pick"] == 65536 and sorted(r["window"] for r in rec["windows"]) == [49152, 65536, 81920, 98304])
        notes = N.read(rig.state, "fake", "sw-up:8b", digest="sha256:sw-up-8b")
        ctx.check(f"the three texts kept with who and when, got {sorted(notes)}", sorted(notes) == ["advice", "diagnosis", "guide"]
                  and all(n["by"] == TUNER and isinstance(n["at"], float) and not n["older_build"] for n in notes.values())
                  and [s["key"] for s in notes["advice"]["settings"]] == ["OLLAMA_KV_CACHE_TYPE"]
                  and notes["advice"]["settings"][0]["server"] and N.by_line(notes["guide"]).startswith(f"written by {TUNER}, "))
        ctx.check(f"its cost at the end, got {got.get('cost')!r}", got["cost"] == "$0.0096" and "cost $0.0096" in got["say"])
        sent = "\n".join(s["system"] + "\n" + s["user"] for s in seen)
        private = [x for x in (rig.host.url, rig.mock.base_url.split("//")[1], str(rig.state), str(rig.home.root), "127.0.0.1",
                               getpass.getuser()) if x and x in sent]
        ctx.check(f"nothing private in what is sent (no path, host, address, user), found {private}",
                  not private and '"window": 65536' in sent and "sw-up:8b" in sent)
        ctx.check("removable", N.remove(rig.state, "fake", "sw-up:8b", "guide")
                  and "guide" not in N.read(rig.state, "fake", "sw-up:8b"))
        other = N.read(rig.state, "fake", "sw-up:8b", digest="sha256:newer")
        ctx.check("another build of the tag: marked, not dropped", other["advice"]["older_build"] is True)


@test
def test_the_tuner_stops_and_runs_eight_rounds_at_most(ctx: Ctx):
    import threading
    from halo_harness.ollama_steward import tuner as T
    with _bench_rig() as rig:
        seen: list = []
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script([{"tool": "facts"}] * 20, seen))
        ctx.check(f"eight rounds at most, got {got['rounds']} rounds, {len(seen)} calls", got["rounds"] == 8 and len(seen) == 8)
        stop, seen = threading.Event(), []
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script([{"tool": "facts"}] * 20, seen),
                    stop=stop, on_line=lambda s: stop.set() if s.startswith("round 1:") else None)
        ctx.check(f"Stop: no round after it, the cost shown, got {got.get('say')!r}", got["stopped"] and len(seen) == 1
                  and "(stopped)" in got["say"] and "cost $0.0012" in got["say"])


@test
def test_a_tuner_measure_waits_for_an_idle_host(ctx: Ctx):
    """After the check: a window the tuner asks for runs only after the idle-host check (ruling 1), at every proposal:
    a call on the host in the last minute refuses it, counted, nothing loaded; the route refuses a start the same way."""
    from halo_harness.ollama_steward import tuner as T
    from tests.helpers.steward_seed import line
    with _bench_rig() as rig:
        rig.home.calls(line(host={"name": "fake", "url": rig.mock.base_url}, model="other:1b", ago=5))
        seen: list = []
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script([{"tool": "measure", "args": {"window": 65536}}], seen),
                    card=rig.card, memory=_mem(rig))
        loads = [x for x in rig.mock.bench_calls if x[0] == "sw-up:8b"]
        ctx.check(f"refused and counted, nothing loaded, the tool says why, got {got.get('say')!r} {len(loads)} loads",
                  got["refused"] == 1 and got["measured"] == 0 and not loads and "answered a call" in seen[-1]["user"])


@test
def test_a_diagnosis_after_a_spilling_start_that_stepped_down(ctx: Ctx):
    """After the check: ruling 10(a) reads the sweep's START, not its smallest window: a start that spilled and stepped
    down to a window on the card keeps the diagnosis; a start on the card refuses it."""
    from halo_harness.ollama_steward import tuner as T
    from halo_harness.providers.local_sweep_run import sweep
    diag = [{"tool": "write", "args": {"kind": "diagnosis", "text": "it spills at its start"}}]
    with _bench_rig() as rig:
        sweep(rig.host, "sw-up:8b", state_dir=rig.state, card=rig.card, start=98304, sessions=lambda: [], memory=_mem(rig))
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script(diag, []), card=rig.card)
        ctx.check(f"98,304 spilled, 65,536 on the card: kept, got {got.get('say')!r}", got["refused"] == 0
                  and "diagnosis" in got["texts"])
    with _bench_rig() as rig:
        sweep(rig.host, "sw-up:8b", state_dir=rig.state, card=rig.card, start=32768, max_loads=2, sessions=lambda: [],
              memory=_mem(rig))
        seen: list = []
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script(diag, seen), card=rig.card)
        ctx.check(f"a start on the card: refused, got {got.get('say')!r}", got["refused"] == 1 and not got["texts"]
                  and "loads wholly on the card at its start" in seen[-1]["user"])
    with _bench_rig() as rig:  # after the review: no sweep at all, so no start row: refused and counted
        seen = []
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner=TUNER, caller=_script(diag, seen), card=rig.card)
        ctx.check(f"no start row: refused, got {got.get('say')!r} {seen[-1]['user'][-200:]!r}", got["refused"] == 1
                  and not got["texts"] and "no diagnosis is kept" in seen[-1]["user"])


def _scrub_env(user: str):
    import os
    saved = {k: os.environ.get(k) for k in ("USER", "USERNAME", "LOGNAME")}
    for k in saved:
        os.environ[k] = user

    def back():
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return back


@test
def test_the_request_body_with_a_user_named_tag_and_an_error_with_a_path(ctx: Ctx):
    """After the check: the real call (agent.live_call) to the mock upstream for a model whose tag carries the user name
    and whose load fails with an Ollama error that carries a path: neither reaches the request body."""
    import json
    from halo_harness.ollama_steward import tuner as T
    from tests.helpers.bench_rig import BenchRig
    from tests.helpers.mock_ollama import _finish_chat
    back = _scrub_env("tester")
    try:
        with BenchRig(["tester-coder:8b"]) as rig:
            n = [0]

            def scn(h, body):
                n[0] += 1
                say = '{"tool": "measure", "args": {"window": 32768}}' if n[0] == 1 else '{"done": "ok"}'
                _finish_chat(h, [{"message": {"role": "assistant", "content": say}, "done": False},
                                 {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop",
                                  "prompt_eval_count": 900, "eval_count": 9, "eval_duration": 1000,
                                  "prompt_eval_duration": 1000}])
            rig.mock.scenarios["tuner-mock:1b"] = scn
            rig.mock.tags_response["models"].append({"name": "tuner-mock:1b", "model": "tuner-mock:1b", "size": 1000,
                                                     "digest": "sha256:tm", "details": {"family": "qwen3"}})
            rig.mock.show_responses["tuner-mock:1b"] = {"capabilities": ["completion"], "details": {"family": "qwen3"},
                                                        "model_info": {"qwen3.context_length": 32768}}
            got = T.run(rig.state, rig.host, "tester-coder:8b", tuner="ol:tuner-mock:1b@fake", card=rig.card)
            sent = "\n".join(json.dumps(r.get("body"), ensure_ascii=False) for r in rig.mock.requests
                             if r.get("path") == "/api/chat" and (r.get("body") or {}).get("model") == "tuner-mock:1b")
    finally:
        back()
    leaks = [x for x in ("tester", "/data/", "blobs") if x in sent]
    ctx.check(f"two rounds, the failed load's answer sent scrubbed, got {got.get('say')!r}, leaks {leaks}",
              got["rounds"] == 2 and "<name>-coder:8b" in sent and "did not load" in sent and "<path>" in sent and not leaks)
    # after the review: the reviewer's probes through the same real call: a tag behind a LAN registry, a user name with
    # a space inside the Windows path of the error, and an /api/ path that is no Ollama endpoint
    from tests.helpers import mock_ollama_bench as MB
    reg = "nas.lan:5000/team/tester-coder:8b"
    MB.SWEEP[reg] = {**MB.spec("tester-coder:8b"), "fail": SPACED_ERR + " (see /api/home/user/x)"}
    back = _scrub_env("Pat Tester")
    try:
        with BenchRig([reg]) as rig:
            n = [0]
            rig.mock.scenarios["tuner-mock:1b"] = scn
            rig.mock.tags_response["models"].append({"name": "tuner-mock:1b", "model": "tuner-mock:1b", "size": 1000,
                                                     "digest": "sha256:tm", "details": {"family": "qwen3"}})
            rig.mock.show_responses["tuner-mock:1b"] = {"capabilities": ["completion"], "details": {"family": "qwen3"},
                                                        "model_info": {"qwen3.context_length": 32768}}
            got = T.run(rig.state, rig.host, reg, tuner="ol:tuner-mock:1b@fake", card=rig.card)
            sent = "\n".join(json.dumps(r.get("body"), ensure_ascii=False) for r in rig.mock.requests
                             if r.get("path") == "/api/chat" and (r.get("body") or {}).get("model") == "tuner-mock:1b")
    finally:
        back()
        MB.SWEEP.pop(reg, None)
    leaks = [x for x in ("Pat", "Tester", "tester", "nas.lan", ":5000", "profiles", "blobs", "someone") if x in sent]
    ctx.check(f"the probes through the real call: two rounds, scrubbed, got {got.get('say')!r}, leaks {leaks}",
              got["rounds"] == 2 and "<address>/team/<name>-coder:8b" in sent and "did not load" in sent and not leaks)


@test
def test_the_request_body_on_the_mock_upstream_holds_nothing_private(ctx: Ctx):
    """The real call (agent.live_call) to a tuner on the tests' mock upstream: the request body the upstream got."""
    import getpass
    import json
    from halo_harness.ollama_steward import tuner as T
    from tests.helpers.mock_ollama import _finish_chat
    with _bench_rig() as rig:
        def scn(h, body):
            _finish_chat(h, [{"message": {"role": "assistant", "content": '{"done": "nothing to add"}'}, "done": False},
                             {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop",
                              "prompt_eval_count": 900, "eval_count": 9, "eval_duration": 1000, "prompt_eval_duration": 1000}])
        rig.mock.scenarios["tuner-mock:1b"] = scn
        rig.mock.tags_response["models"].append({"name": "tuner-mock:1b", "model": "tuner-mock:1b", "size": 1000,
                                                 "digest": "sha256:tm", "details": {"family": "qwen3", "parameter_size": "1B"}})
        rig.mock.show_responses["tuner-mock:1b"] = {"capabilities": ["completion"], "details": {"family": "qwen3"},
                                                    "model_info": {"qwen3.context_length": 32768}}
        got = T.run(rig.state, rig.host, "sw-up:8b", tuner="ol:tuner-mock:1b@fake", card=rig.card)
        bodies = [json.dumps(r.get("body"), ensure_ascii=False) for r in rig.mock.requests
                  if r.get("path") == "/api/chat" and (r.get("body") or {}).get("model") == "tuner-mock:1b"]
        sent = "\n".join(bodies)
        private = [x for x in (rig.mock.base_url.split("//")[1], str(rig.state), str(rig.home.root), "127.0.0.1",
                               getpass.getuser()) if x and x in sent]
        ctx.check(f"one round, the body carries the facts and nothing private, got {got.get('say')!r} {len(bodies)} "
                  f"bodies, found {private}", got["rounds"] == 1 and len(bodies) == 1 and "sw-up:8b" in sent
                  and "The facts:" in sent and not private)


@test
def test_the_scrub(ctx: Ctx):
    import os
    from halo_harness.ollama_steward.tuner import scrub
    from halo_harness.providers.ollama import OllamaHost
    saved = {k: os.environ.get(k) for k in ("USER", "USERNAME")}
    os.environ["USER"] = os.environ["USERNAME"] = "pat-tester"
    try:
        host = OllamaHost(name="gpu-box", url="http://gpu-box.lan:11434")
        got = scrub("pat-tester loads D:\\models\\blobs\\sha256-ab from /opt/ollama/models and ~/models on gpu-box "
                    "(gpu-box.lan, http://gpu-box.lan:11434/api/ps, 192.0.2.10:11434, 2001:db8::1, \\\\share\\x) prologue",
                    host)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    leaks = [x for x in ("pat-tester", "models\\blobs", "/opt/", "~/models", "gpu-box", "192.0.2", "2001:db8", "share")
             if x in got]
    ctx.check(f"no user, path, host or address left, got {got!r} (leaks {leaks})", not leaks and "prologue" in got
              and got.count("<path>") >= 3 and got.count("<address>") >= 3)
    # after the check: a name next to '-' or '_' (a model tag), a host name with a digit after it, any absolute POSIX
    # path, an address after a word character, an Ollama error that carries a path
    back = _scrub_env("pat")
    try:
        host = OllamaHost(name="gpu-box", url="http://gpu-box.lan:11434")
        cases = {"pat-coder:latest": "<name>-coder:latest", "pat_coder:latest": "<name>_coder:latest",
                 "qwen3:8b-gpu-box": "qwen3:8b-<name>", "gpu-box2": "<name>2", "PAT-coder": "<name>-coder",
                 "/data/ollama/models/blobs/sha256-ab": "<path>", "/run/media/disk/x": "<path>", "/models/blobs/x": "<path>",
                 "x_10.1.2.3": "x_<address>", "x_C:\\models\\a": "x_<path>",
                 "open /data/ollama/models/blobs/sha256-ab12: no such file": "open <path> no such file",
                 "patch the compat layer, 120 tok/s, /api/ps did not answer": "patch the compat layer, 120 tok/s, /api/ps did not answer"}
        got = {k: scrub(k, host) for k in cases}
    finally:
        back()
    wrong = {k: v for k, v in got.items() if v != cases[k]}
    ctx.check(f"every case scrubbed, nothing else touched, wrong {wrong}", not wrong)
    # after the review: a user name with a space inside a Windows path (the path pass stops at the space), each part
    # of such a name alone, a registry or LAN host in front of a model tag, and an /api/ path that is no Ollama endpoint
    back = _scrub_env("Pat Tester")
    try:
        host = OllamaHost(name="gpu-box", url="http://gpu-box.lan:11434")
        cases = {SPACED_ERR: "Error: open <path> The system cannot find the file",
                 "/srv/Pat Tester/models/x: gone": "<path> gone", "Tester said so, and pat": "<name> said so, and <name>",
                 "registry.corp.example:5000/team/model:latest": "<address>/team/model:latest",
                 "model nas.lan:5000/team/coder:latest": "model <address>/team/coder:latest",
                 "hf.co/someone/Qwen-GGUF:Q4": "hf.co/someone/Qwen-GGUF:Q4",
                 "/api/home/user/x": "<path>", "/api/someonex/y": "<path>",
                 "/api/ps and /api/tags did not answer": "/api/ps and /api/tags did not answer",
                 "llama3.1:8b, 120 tok/s, 1.5/2": "llama3.1:8b, 120 tok/s, 1.5/2"}
        got = {k: scrub(k, host) for k in cases}
    finally:
        back()
    wrong = {k: v for k, v in got.items() if v != cases[k]}
    ctx.check(f"a spaced name, a host in a tag, a non-endpoint /api/ path scrubbed, wrong {wrong}", not wrong)


SPACED_ERR = "Error: open D:\\profiles\\Pat Tester\\.ollama\\models\\blobs\\sha256-1: The system cannot find the file"


if __name__ == "__main__":
    ctx = Ctx()
    results, passed, failed, skipped = run_all(TESTS, ctx)
    sys.exit(print_results(results, passed, failed, skipped))
