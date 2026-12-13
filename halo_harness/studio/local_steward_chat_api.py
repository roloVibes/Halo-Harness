"""halo_harness.studio.local_steward_chat_api -- the Steward page's chat box and model picker (Halo 3.3.7.0 R5;
docs/STUDIO-local-steward.md; studio/local_api.dispatch_local sends `local/steward/*` here). The same loopback /
origin / token guard as every Studio route.

    GET  local/steward/chat              {rows: the steward's session log (ollama/steward-chat.jsonl), model, why}
    POST local/steward/chat {question, bigger?}   one turn (ollama_steward/chat.ask): the steward's own model, or the
                                         session's main model once with bigger -- its answer, cost, tools and buttons
    GET  local/steward/bigger-cost?question=   what "ask a bigger model" costs, said before the button is pressed
    GET  local/steward/candidates        {candidates, line, chosen, why, not_read, cloud}: the models that could run
                                         the steward here, each with its group, `make` (what Make Steward writes, said
                                         before the press) and `twin` (a shown command) -- 3.6.0.38 (P6)
    POST local/steward/model {model}     Make Steward (3.6.0.38; Use before): ollama.steward.model and, by
                                         `make_plan`, models.think for that ref; answers what it wrote

A chat's button (retire, add, bench, battery) goes to the route that already does that one thing (the page posts it);
nothing here runs one.
"""

from __future__ import annotations

from typing import Optional


def _body(req) -> dict:
    return req.body if isinstance(req.body, dict) else {}


def get_chat(req):
    from halo_harness.ollama_steward.agent import choose_model
    from halo_harness.ollama_steward.chat_log import read
    model, why = choose_model(state_dir=req.state_dir)
    return 200, {"rows": read(req.state_dir, limit=80), "model": model, "why": why,
                 "cli": 'halo ollama steward chat "<question>"'}


def post_chat(req):
    from halo_harness.ollama_steward.chat import ask
    b = _body(req)
    q = str(b.get("question") or "").strip()
    if not q:
        return 422, {"error": "the chat takes {question}", "problems": ["question: what to ask the steward"]}
    got = ask(req.state_dir, q[:2000], bigger=b.get("bigger") is True)
    return (200 if got.get("model") else 409), got


def get_bigger_cost(req):
    from halo_harness.ollama_steward.chat import bigger_cost
    return 200, bigger_cost(req.state_dir, str((req.query or {}).get("question") or ""))


def _catalog(ref: str) -> Optional[dict]:
    """A copy of the catalog the candidates read for this ref's host (the 60 s view; card_of memoises into rows)."""
    from halo_harness.local_sched.facts import host_named, split_ref
    from halo_harness.studio import ollama_hosts_view as V
    h = host_named(split_ref(ref)[1])
    return {"models": [dict(r) for r in V.catalog_of(h).get("models") or [] if isinstance(r, dict)]} if h else None


def _shared(ref: str) -> list:
    """The work models whose ref string is exactly `ref`: `models.think` is keyed by it, so their thinking would move."""
    from halo_harness.checks.provider import default_model
    from halo_harness.roles import configured_role_table
    from halo_harness.theme import get_config_value
    refs = [("session", default_model())] + [(k, v.get("model") if isinstance(v, dict) else v)
                                              for k, v in configured_role_table().items()]
    refs.append(("compaction", get_config_value("compactionModel", default=None)))
    return list(dict.fromkeys(label for label, r in refs if isinstance(r, str) and r.strip() == ref))


def make_plan(ref: str) -> dict:
    """3.6.0.38 (P6): what Make Steward writes for `ref` -> {model, think: "off" | "low" | None, says}. The think
    setting by the model card's options (model_card_api._effort): off on a plain one, low on a graded one (gpt-oss
    has no off), none when Halo does not read it as a thinking model or when the ref is also a session or role model.
    None on an OpenAI-dialect host: its calls go out on the OpenAI wire (providers.ollama.apply_host_dialect), and
    models.think reaches only the Ollama body (agent/loop._build_ollama_body_for_ref).
    A cloud ref (or "none") writes the model only. `says` is the row's words before the press and the answer's after."""
    ref = str(ref or "").strip()
    says, think = f"ollama.steward.model = {ref}", None
    if ref.startswith("ol:"):
        from halo_harness.local_sched.facts import host_named, split_ref
        from halo_harness.providers.ollama import host_is_openai_dialect
        from halo_harness.studio.model_card_api import _effort
        here = _effort(ref, _catalog(ref))
        shared = _shared(ref)
        if here.get("kind") != "think":
            says += "; no thinking setting for this model"
        elif shared:
            says += f"; also your {', '.join(shared)} model: its thinking stays as it is"
        elif host_is_openai_dialect(host_named(split_ref(ref)[1])):
            says += "; models.think is not written: Halo does not send it to an OpenAI-dialect host"
        else:
            think = "off" if "off" in (here.get("options") or []) else "low"
            says += f" and models.think[{ref}] = {think}: " + (
                "thinking off" if think == "off" else "thinking low (this model has no off)")
    return {"model": ref, "think": think, "says": says}


def twin_line(c: dict) -> Optional[dict]:
    """3.6.0.38 (P6): the command that makes a full-GPU twin, shown (not run) on an installed row whose model does not
    fit at the steward's window (its `fits_beside_main` False), on a host the command reaches over Ollama's own API
    (halo models twin: /api/show, /api/create, a load and one warm call); none on an OpenAI-dialect host or a twin."""
    from halo_harness.local_sched.facts import host_named, split_ref
    from halo_harness.ollama_steward.candidates import WINDOW
    from halo_harness.providers.ollama import host_is_openai_dialect
    from halo_harness.providers.ollama_tune_names import origin_from_twin_name, twin_name
    if not c.get("installed") or c.get("fits_beside_main") is not False:
        return None
    model, h = split_ref(c.get("model") or "")[0], host_named(c.get("host"))
    if h is None or host_is_openai_dialect(h) or origin_from_twin_name(model):
        return None
    return {"cli": f"halo models twin {model} --window {WINDOW} --host {h.name}",
            "says": f"makes {twin_name(model)} on {h.name}, loads it there at {WINDOW:,} and times one warm call; it "
                    "asks Ollama for every layer on the GPU; the twin then shows as its own row"}


def cloud_lines(state_dir) -> list:
    """3.6.0.38 (P6): the CLOUD block's cost words, from the code's own numbers."""
    from halo_harness.ollama_steward import job_state
    from halo_harness.ollama_steward.agent import MAX_TOKENS, note_every_s
    from halo_harness.ollama_steward.chat import ROUNDS, tokens_budget
    st = job_state.status(state_dir)
    now = bool(st.get("running")) and job_state.watching(str(st.get("where") or ""))
    every = note_every_s()
    gap = (f"at most one per {every / 60:g} min" if every >= 60 else f"at most one per {every:g} s") if every > 0 \
        else "with no gap between them"
    return ["On a cloud model every call costs money.",
            f"A note is one call of up to {MAX_TOKENS} tokens out, {gap}, written only while the job watches "
            f"(halo ollama steward --watch, or ollama.steward.watch): {'it watches now' if now else 'it does not watch now'}.",
            f"A chat question is up to {ROUNDS} calls; Halo trims their context toward {tokens_budget():,} tokens in "
            "(ollama.steward.chat_tokens), and each later call adds what the tools answered.",
            "Each model's price in / out is on its row in the picker ('?': price not known).",
            "Make Steward here writes ollama.steward.model only."]


def get_candidates(req):
    from halo_harness.ollama_steward.agent import choose_model
    from halo_harness.ollama_steward.candidates import candidates, line, not_read
    host = str((req.query or {}).get("host") or "").strip() or None
    cands = candidates(req.state_dir, host)
    for c in cands:  # 3.6.0.38 (P6): what the press writes, said before it; the twin's command where it works
        c["make"] = f"Make Steward writes {make_plan(c['ref'])['says']}" if c.get("installed") else None
        c["twin"] = twin_line(c)
    model, why = choose_model(state_dir=req.state_dir)
    return 200, {"candidates": cands, "line": line(cands), "chosen": model, "why": why,
                 "not_read": not_read(host), "cloud": cloud_lines(req.state_dir), "cli": "halo ollama steward candidates"}


def post_model(req):
    from halo_harness.providers.effort_on import set_think_choice
    from halo_harness.theme import set_config_value
    model = str(_body(req).get("model") or "").strip()
    if not model:
        return 422, {"error": "the picker takes {model}: a candidate's ref, or none", "problems": ["model"]}
    plan = make_plan(model)
    try:
        set_config_value("ollama.steward.model", model)
        if plan["think"]:
            set_think_choice(model, plan["think"])
    except Exception as e:  # config.json does not parse: its own line
        return 422, {"error": str(e), "problems": [str(e)]}
    return 200, {"ok": True, "model": model, "think": plan["think"],
                 "line": f"wrote {plan['says']} (config.json): the steward's notes and its chat use it from the next call"}


ROUTES = {("GET", "local/steward/chat"): get_chat, ("POST", "local/steward/chat"): post_chat,
          ("GET", "local/steward/bigger-cost"): get_bigger_cost, ("GET", "local/steward/candidates"): get_candidates,
          ("POST", "local/steward/model"): post_model}
PATHS = {p for _m, p in ROUTES}


def dispatch_steward_chat(req):
    if req.path not in PATHS:
        return None
    fn = ROUTES.get((req.method, req.path))
    return fn(req) if fn else (405, {"error": "method not allowed"})
