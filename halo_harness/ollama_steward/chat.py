"""halo_harness.ollama_steward.chat -- the steward's chat: the 3.3.4.0 steward agent run as a conversation over the
host's findings (Halo 3.3.7.0 R5; ROADMAP "the steward's chat"; the Steward page's chat box, `halo ollama steward
chat "<question>"`).

    ask(state_dir, question, *, bigger=False, caller=None, readers=None, model=None) -> Answer
    Answer = {answer, model, cost, seconds, tools [{tool, args, ok, text}], buttons [button], left_out [section],
              context_tokens, usage}
    bigger_cost(state_dir, question="") -> {model, line, tokens}   what "ask a bigger model" costs, said first

The model is the steward's own (agent.choose_model); "ask a bigger model" sends the same context once to the session's
main model (the configured `model`) and nothing else ever calls it. Each round the model answers one JSON object --
{"tool": <name>, "args": {...}} to use a tool (ollama_steward/chat_tools.py: the reads, propose, apply, bench,
battery), or {"answer": "..."} -- at most ROUNDS rounds. Its context: the job's (agent_prompt.context: the cards of
the hosts with calls, the calls, the events, the findings -- a paired host's folded in -- the fit plans), after the
job's cards the card of each configured `ssh` host the job's context lacks (3.6.0.38 P2: EXTRA_HOSTS, the rest named;
EXTRA_CARD_LINES lines of EXTRA_LINE_CHARS), the reservations and the bundles' verdict lines, the adviser's top
suggestions with their ids, and the last turns; held under the token budget (`ollama.steward.chat_tokens`, 6,000),
the events, then the calls, then the local servers, then the cards left out first (DROP) and said so. Every
row goes to the steward's session log (ollama_steward/chat_log.py); each answer carries its cost: "local, 4 s" or
the dollars.
"""

from __future__ import annotations

import json
import re
import time
from typing import Callable, Optional

ROUNDS = 4
TOKENS = 6000
EXTRA_HOSTS = 3  # 3.6.0.38 P2: at most this many configured ssh hosts with no card in the job's context get a block
EXTRA_CARD_LINES = 8  # ... of at most this many lines (the job's blocks' own count)
EXTRA_LINE_CHARS = 160  # ... each at most this many characters, " ..." at the cut
EMPTY_ANSWER_CHARS = 240  # 3.6.0.38 P1w: the most the line for an empty answer says (empty_line)
_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S)
_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_GUIDE: dict = {}

HEAD = """You are Halo's Ollama steward, talking with the person who runs these machines. Answer in plain words, at \
most six short lines, using only the numbers you are given or a tool returns. Each reply is ONE JSON object and \
nothing else:
  {"tool": "<name>", "args": {...}}   to read or do one thing (you see its answer, then reply again)
  {"answer": "<your answer>"}        when you can answer
A change is Halo-side only (a profile field), one per answer, and names the finding it acts on (its id). Retiring, \
downloading, a bench or the battery become a button the person presses; say what it costs. The tools:"""


def tokens_budget() -> int:
    try:
        from halo_harness.theme import get_config_value
        v = get_config_value("ollama.steward.chat_tokens", default=TOKENS)
        return int(v) if isinstance(v, int) and not isinstance(v, bool) and v >= 1000 else TOKENS
    except Exception:
        return TOKENS


def guide(*, bigger: bool = False) -> str:
    from halo_harness.ollama_steward.chat_tools import TOOLS
    if bigger:
        return HEAD.split(" Each reply is ONE")[0] + " Reply with your answer only (no tools: the steward's own model " \
            "read them; their answers are below)."
    if "rule" not in _GUIDE:  # 3.3.8.0 R2 (5b): the rules sentence joins the stable front, built once
        from halo_harness.ollama_steward.agent_prompt import _rule_sentence
        _GUIDE["rule"] = _rule_sentence()
    rule = f"\nThe rule: {_GUIDE['rule']}" if _GUIDE["rule"] else ""
    return HEAD + "\n" + "\n".join(f"  {n} {a}: {w}" for n, (a, w) in TOOLS.items()) + rule


def env_for(state_dir, readers: Optional[dict] = None) -> dict:
    from halo_harness.ollama_steward import steward
    from halo_harness.ollama_steward.host_fold import fold
    from halo_harness.ollama_steward.rules import gather, run_rules
    from halo_harness.providers.ollama import resolve_ollama_hosts
    from halo_harness.studio import ollama_hosts_view as V  # the cached views (60 s): a conversation reads no host twice
    readers = readers if readers is not None else V.readers()
    ctx = gather(state_dir, **readers)
    found = fold(state_dir, run_rules(ctx))
    hosts = list(resolve_ollama_hosts())
    return {"state": state_dir, "ctx": ctx, "found": found, "hosts": hosts, "mode": steward.mode(),
            **_extra(ctx, found, hosts, readers.get("card_reader"))}


def _extra(ctx: dict, found: list, hosts: list, card_reader: Optional[Callable]) -> dict:
    """3.6.0.38 P2: every configured host with `ssh` that the job's context gives no block (it had no calls): the
    first EXTRA_HOSTS read with the chat's own card reader (the adviser's 60 s cache by default), the rest named."""
    from halo_harness.ollama_steward.agent_prompt import _hosts_in
    have, names = set(_hosts_in(ctx, found)), []
    for h in hosts:
        if getattr(h, "ssh", None) and h.name not in have and h.name not in names:
            names.append(h.name)
    cards = []
    for name in names[:EXTRA_HOSTS]:
        try:
            card = card_reader(next(h for h in hosts if h.name == name)) if card_reader else None
        except Exception:
            card = None
        cards.append((name, card))
    return {"extra_cards": cards, "extra_rest": names[EXTRA_HOSTS:]}


def _cut(line: str) -> str:
    return line if len(line) <= EXTRA_LINE_CHARS else line[:EXTRA_LINE_CHARS - 4] + " ..."


def _extra_lines(env: dict) -> list:
    """The extra blocks, after the job's blocks in "Hardware cards:" (P2); each line under the caps above."""
    from halo_harness.ollama_steward.hardware import format_card
    out = []
    for name, card in env.get("extra_cards") or []:
        lines = format_card(card, host_name=name) if card else [f"'{name}': no card read"]
        out += [f"  {_cut(x)}" for x in lines[:EXTRA_CARD_LINES]]
    rest = env.get("extra_rest") or []
    if rest:
        out.append("  " + _cut(", ".join(f"'{n}'" for n in rest) + ": cards not shown here (the card tool reads one: "
                               '{"tool": "card", "args": {"host": "<name>"}})'))
    return out


# 3.3.8.0 R2 (5b): the prompt in the order it changes -- the guide (system) never, then the mode and the
# reservations and the adviser rarely, the cards and the servers per read, the calls per call, the findings and the
# events last, then the conversation and the question -- so a local server reuses the prompt's cached front (Ollama's
# KV prefix) from one round to the next. DROP is the order sections are left out when the budget is short.
ORDER = ("mode", "reservations", "adviser", "cards", "servers", "calls", "findings", "events")
DROP = ("events", "calls", "servers", "cards", "adviser", "reservations", "mode", "findings")


def _sections(env: dict) -> list:
    """[(name, text)] in ORDER (the stable ones first); `context` leaves them out in DROP's order."""
    from halo_harness.ollama_steward import agent_prompt as P
    from halo_harness.ollama_steward.rules import format_finding
    found = env["found"]
    out = [("findings", "Findings (here and on the paired hosts):\n" + ("\n".join(
        f"  {x}" for f in found for x in format_finding(f)) or "  none"))]
    try:
        from halo_harness.local_sched.reserve import all_lines
        held = all_lines(env["state"])
        out.append(("reservations", "Reservations:\n" + ("\n".join(f"  {r['host']}: {r['line']}" for r in held) or
                                                         "  none")))
    except Exception:
        pass
    try:
        from halo_harness.models_library.advise import advise
        got = advise(env["state"])
        env["advice"] = got["suggestions"]
        out.append(("adviser", "The roster adviser: " + got["head"] + "".join(
            f"\n  [{s['id']}] {s['line']}" for s in got["suggestions"][:4])))
    except Exception:
        pass
    try:
        from halo_harness.ollama_steward.hardware_servers import lines as server_lines, rows as server_rows
        srv = server_lines(server_rows(env["state"], env["ctx"].get("servers")))
        out.append(("servers", "Local servers (llama-server, LM Studio, mlx):\n" + ("\n".join(f"  {x}" for x in srv)
                                                                                     or "  none")))
    except Exception:
        pass
    full = P.context(env["ctx"], {"mode": env["mode"], "findings": found})
    parts = full.split("\n\n")
    out.append(("mode", "\n\n".join(p for p in parts if p.startswith("Mode:"))))
    out.append(("cards", "\n".join(["\n\n".join(p for p in parts if p.startswith("Hardware"))] + _extra_lines(env))))
    out.append(("calls", "\n\n".join(p for p in parts if p.startswith(("Calls per model", "Machines")))))
    out.append(("events", "\n\n".join(p for p in parts if p.startswith("The last"))))
    return sorted([(n, t) for n, t in out if t.strip()], key=lambda s: ORDER.index(s[0]))


def context(env: dict, question: str, history: list, *, budget: Optional[int] = None) -> "tuple[str, list, int]":
    from halo_harness.ollama_steward.agent_prompt import tokens
    budget = tokens_budget() if budget is None else budget
    head = "".join(f"Earlier -- Q: {q}\nA: {a}\n" for q, a in history) + f"The question: {question}"
    kept = _sections(env)
    left: list = []
    text = "\n\n".join([t for _n, t in kept] + [head])
    while kept and tokens(guide()) + tokens(text) > budget:
        drop = next(n for n in DROP if any(k == n for k, _t in kept))
        kept = [(k, t) for k, t in kept if k != drop]
        left.insert(0, drop)
        text = "\n\n".join([t for _n, t in kept] + [head])
    return text, left, tokens(guide()) + tokens(text)


def parse(text: str) -> dict:
    """{"tool", "args"} or {"answer"}; a reply that is not one JSON object is the answer as it is."""
    raw = _THINK.sub("", str(text or "")).strip()
    m = _FENCE.search(raw)
    body = m.group(1) if m else raw[raw.find("{"):raw.rfind("}") + 1] if "{" in raw and "}" in raw else ""
    try:
        got = json.loads(body) if body else None
    except ValueError:
        got = None
    if isinstance(got, dict) and isinstance(got.get("tool"), str):
        return {"tool": got["tool"].strip(), "args": got.get("args") if isinstance(got.get("args"), dict) else {}}
    if isinstance(got, dict) and isinstance(got.get("answer"), str):
        return {"answer": got["answer"].strip()}
    return {"answer": raw[:2000]}


def cost_words(usage: dict, model: str, seconds: float) -> str:
    from halo_harness.ollama_steward.agent import _is_local
    if usage.get("local") or _is_local(model):
        return f"local, {max(1, round(seconds))} s"
    if isinstance(usage.get("cost_usd"), (int, float)):
        return f"${usage['cost_usd']:.4f}"
    return f"{usage.get('input_tokens') or '?'} in / {usage.get('output_tokens') or '?'} out tokens, no price known"


def dialect_off_reaches(model: str) -> bool:
    """3.6.0.38: `halo models dialect <model> --set thinking=off` would change this model's next call. True only for
    an `ol:` ref (the record reaches no other model's call, providers/dialect_apply._target) on a host that speaks
    Ollama's own API (an OpenAI-dialect entry's wire carries no think field), with no `models.think.<ref>` that
    sends a think field (that setting comes first, agent/loop._build_ollama_body_for_ref; `default` sends none, so
    the record's off still reaches the call) and a stored record that does not say off already.
    Config reads only, no request; a host that does not resolve or anything unreadable: False (no remedy is named)."""
    ref = str(model or "")
    if not ref.startswith("ol:"):
        return False
    try:
        from halo_harness.local_sched.facts import host_named, split_ref
        from halo_harness.providers.dialect import stored
        from halo_harness.providers.effort_on import think_choice_for
        from halo_harness.providers.ollama import host_is_openai_dialect
        name, host_name = split_ref(ref)
        host = host_named(host_name)
        if host is None or host_is_openai_dialect(host) or think_choice_for(ref) not in (None, "default"):
            return False
        return stored(host, name).get("thinking") != "off"
    except Exception:
        return False


def empty_line(output_tokens, model: str, *, bigger: bool = False) -> str:
    """3.6.0.38 P1w: the answer when a reply had no answer text and asked no tool, from what the reply holds (its
    `output_tokens`); at most EMPTY_ANSWER_CHARS. The remedy (the dialect's thinking field) is named only where that
    command changes the model's next call (`dialect_off_reaches`), never for the bigger model."""
    n = output_tokens if isinstance(output_tokens, int) and not isinstance(output_tokens, bool) else 0
    if n <= 0:
        return "the model's answer was empty"
    fix = not bigger and dialect_off_reaches(model)
    line = f"the model wrote {n} tokens and none of them was answer text; a thinking model can spend its whole " \
           "reply thinking" + (f" (turn it off: halo models dialect {model} --set thinking=off)" if fix else "")
    return line[:EMPTY_ANSWER_CHARS]


def _model(state_dir, bigger: bool, model: Optional[str]) -> "tuple[Optional[str], str]":
    if model:
        return model, "given"
    if bigger:
        from halo_harness.checks.provider import default_model
        m = default_model()
        return (m or None), "the session's main model" if m else "no main model: set `model` in config.json"
    from halo_harness.ollama_steward.agent import choose_model
    return choose_model(state_dir=state_dir)


def ask(state_dir, question: str, *, bigger: bool = False, caller: Optional[Callable] = None,
        readers: Optional[dict] = None, model: Optional[str] = None) -> dict:
    from halo_harness.ollama_steward import chat_log, chat_tools
    from halo_harness.ollama_steward.agent import live_call
    caller = caller or live_call
    model, why = _model(state_dir, bigger, model)
    question = str(question or "").strip()
    chat_log.append(state_dir, {"role": "user", "text": question})
    out = {"answer": "", "model": model, "cost": "", "seconds": 0.0, "tools": [], "buttons": [], "left_out": [],
           "context_tokens": 0, "usage": {}}
    if not model:
        out["answer"] = f"no model to answer: {why}"
        chat_log.append(state_dir, {"role": "steward", "text": out["answer"], "model": None, "cost": ""})
        return out
    env = env_for(state_dir, readers)
    text, out["left_out"], out["context_tokens"] = context(env, question, chat_log.turns(state_dir))
    usage = {"input_tokens": 0, "output_tokens": 0, "cost_usd": None, "local": None}
    t0, answer = time.monotonic(), ""
    for i in range(1 if bigger else ROUNDS):
        try:
            reply = caller(model, guide(bigger=bigger), text, state_dir=state_dir) or {}
        except Exception as e:
            answer = f"the model did not answer ({type(e).__name__}: {str(e)[:160]})"
            break
        for k in ("input_tokens", "output_tokens"):
            usage[k] += int(reply.get(k) or 0)
        if isinstance(reply.get("cost_usd"), (int, float)):
            usage["cost_usd"] = (usage["cost_usd"] or 0.0) + reply["cost_usd"]
        usage["local"] = reply.get("local")
        p = parse(reply.get("text"))
        if "tool" not in p or bigger or i == ROUNDS - 1:
            answer = p.get("answer") or ("the model answered with a tool on its last round" if "tool" in p
                                         else empty_line(reply.get("output_tokens"), model, bigger=bigger))
            break
        got = chat_tools.run(env, p["tool"], p["args"])
        row = {"tool": p["tool"], "args": p["args"], "ok": got.get("ok"), "text": str(got.get("text") or "")[:1200]}
        if got.get("button"):
            b = chat_log.append(state_dir, {"role": "button", "text": got["text"], "action": got["button"]})
            out["buttons"].append({**got["button"], "id": b["id"]})
        out["tools"].append(row)
        chat_log.append(state_dir, {"role": "tool", **row})
        text += f"\n\nTOOL {p['tool']} {json.dumps(p['args'])}:\n{row['text']}"
    out["seconds"] = round(time.monotonic() - t0, 1)
    out.update(answer=answer, usage=usage, cost=cost_words(usage, model, out["seconds"]))
    chat_log.append(state_dir, {"role": "bigger" if bigger else "steward", "text": answer, "model": model,
                                "cost": out["cost"], "seconds": out["seconds"], "usage": usage,
                                "left_out": out["left_out"], "context_tokens": out["context_tokens"]})
    return out


def bigger_cost(state_dir, question: str = "", *, readers: Optional[dict] = None, env: Optional[dict] = None) -> dict:
    from halo_harness.ollama_steward import chat_log
    from halo_harness.checks.run import call_price
    model, why = _model(state_dir, True, None)
    if not model:
        return {"model": None, "line": why, "tokens": 0}
    _text, _left, n = context(env or env_for(state_dir, readers), question or "(your question)", chat_log.turns(state_dir))
    return {"model": model, "tokens": n, "line": f"ask {model} once: ~{n:,} tokens in -- {call_price(model, n, 600)}"}
