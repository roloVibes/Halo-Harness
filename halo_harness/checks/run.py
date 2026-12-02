"""halo_harness.checks.run -- what each core check runs, and the cost line it states
(Halo 3.2.2.0 R2; checks/run.py until 3.4.0.0 B; the list itself is checks/catalog.py).

Every `run_<key>(ctx)` calls the function Halo already has for the job and
returns its result lines; it raises `CheckFailed(lines)` when the check
failed:

    doctor   doctor.run_checks                      fails on a MISSING line
    catalog  studio.models_refresh.refresh          fails when no provider's list came back
    hello    init_cli._run_live_pong (the pong)     on each model set up (hello_models); fails when any model
                                                    gives no valid reply within HELLO_TIMEOUT_S
    gym      gym_run.run_gym(quick=True)            fails when every model came back with only errors
"""

from __future__ import annotations

from pathlib import Path

#: The hello call, roughly: a bare one-turn session's prompt in, one word out.
HELLO_TOKENS = (2_000, 10)
GYM_LOCAL_ONLY = "not run: the gym's battery runs local models only (ol:, hf:local/, hf:mlx/)"


class CheckFailed(Exception):
    """The check ran and failed; `lines` are its result lines."""

    def __init__(self, lines):
        super().__init__("; ".join(lines) if lines else "failed")
        self.lines = list(lines)


def _state_dir(ctx) -> Path:
    if ctx.state_dir is not None:
        return Path(ctx.state_dir)
    from halo_harness.config.paths import bridge_home
    return Path(bridge_home())


def is_local(ref: str) -> bool:
    from halo_harness.model import is_local_ref_string
    return is_local_ref_string(ref)


def _call_usd(ref: str, tokens_in: int, tokens_out: int, rows: dict):
    """One call's price in dollars at the catalog's price; 0.0 for a local model; None when the catalog has none."""
    if is_local(ref):
        return 0.0
    from halo_harness.providers.model_enumeration import price_of as _price
    row = rows.get(ref)
    pin, pout = _price(row, "price_in_per_m"), _price(row, "price_out_per_m")
    if pin is None or pout is None:
        return None
    return (tokens_in * pin + tokens_out * pout) / 1_000_000


def call_price(ref: str, tokens_in: int, tokens_out: int, rows=None) -> str:
    """"free (local)", "about $X at <ref>'s catalog price" or "price unknown for <ref>"."""
    if is_local(ref):
        return "free (a local model)"
    from halo_harness.providers.model_enumeration import rows_by_ref
    usd = _call_usd(ref, tokens_in, tokens_out, rows_by_ref() if rows is None else rows)
    if usd is None:
        return f"price unknown for {ref} (the catalog has no price for it)"
    return f"about ${usd:.4f} at {ref}'s catalog price"


# -- doctor -------------------------------------------------------------------
def run_doctor(ctx) -> "list[str]":
    from halo_harness.doctor import run_checks
    lines, ok = run_checks(cwd=ctx.cwd)
    if not ok:
        raise CheckFailed(lines)
    return list(lines)


# -- catalog ------------------------------------------------------------------
def run_catalog(ctx) -> "list[str]":
    if ctx.no_live:
        return ["skipped: --no-live"]
    from halo_harness.studio.catalog_env import catalog_env
    from halo_harness.studio.models_refresh import refresh
    record = refresh(_state_dir(ctx), catalog_env(ctx.cwd))
    outcomes = record.get("outcomes") or []
    if not outcomes:
        return ["no provider is set up yet, so there is no list to fetch: halo init sets one up"]
    lines = [f"[{'ok' if o.get('ok') else '!!'}] {o.get('name')}: {o.get('line')}" for o in outcomes]
    if not any(o.get("ok") for o in outcomes):
        raise CheckFailed(lines)
    return lines


# -- hello --------------------------------------------------------------------
def _provider_of(ref: str) -> str:
    try:
        from halo_harness.model import parse_model_ref
        return parse_model_ref(ref, {}).provider
    except Exception:
        from halo_harness.studio.models_fallback import provider_of
        return provider_of(ref)


NOT_LISTED = ("the providers set up could not be listed ({why}), so no other provider's default model was called: "
              "only the default model and the map's models were")


def hello_models(ctx, problems=None) -> "list[str]":
    """3.6.0.36 A2a: the models the hello check calls, each once: the default model, then each model the map in use
    pins to an agent (`gym_candidates`), then one model for each other cloud provider set up that none of those
    covers, its default (`PROVIDER_DEFAULT_MODEL`). Never an extra local model: one is called only when it is the
    default or pinned by the map (loading another could push the loaded one off the card)."""
    if not ctx.model:
        return []
    models = gym_candidates(ctx)
    covered = {_provider_of(m) for m in models}
    try:
        from halo_harness.init_providers import PROVIDER_DEFAULT_MODEL, configured_providers
        for provider in configured_providers():
            ref = PROVIDER_DEFAULT_MODEL.get(provider)
            if ref and provider not in covered and ref not in models and not is_local(ref):
                models.append(ref)
                covered.add(provider)
    except Exception as exc:  # never a silent pass on fewer models: run_hello turns red and says so
        if problems is not None:
            problems.append(NOT_LISTED.format(why=type(exc).__name__))
    return models


def hello_cost(ctx, rows=None) -> str:
    """One model: "one tiny call, <its price>"; more: their count, the sum, then each model's price (an unknown one
    stays unknown and is left out of the sum, a local one is free)."""
    models = hello_models(ctx)
    if not models:
        return "nothing: no default model is set yet"
    if rows is None and not all(is_local(m) for m in models):
        from halo_harness.providers.model_enumeration import rows_by_ref
        rows = rows_by_ref()
    if len(models) == 1:
        return "one tiny call, " + call_price(models[0], *HELLO_TOKENS, rows=rows)
    usd = {m: _call_usd(m, *HELLO_TOKENS, rows or {}) for m in models}
    known = [u for u in usd.values() if u is not None]
    unknown = len(models) - len(known)
    if not known:
        total = "price unknown"
    elif all(is_local(m) for m in models):
        total = "free (local models)"
    elif not unknown:
        total = f"about ${sum(known):.4f} in all"
    else:
        total = f"about ${sum(known):.4f} for the priced ones, {unknown} price{'s' if unknown > 1 else ''} unknown"
    each = "; ".join(f"{m}: " + ("free (a local model)" if is_local(m) else "price unknown" if usd[m] is None
                                 else f"about ${usd[m]:.4f}") for m in models)
    return f"{len(models)} tiny calls, one per model, {total}: {each}"


#: 3.6.0.36 A2d: one pong's bound, in seconds; a model still silent then is stopped and its line says so.
HELLO_TIMEOUT_S = 120


def run_hello(ctx) -> "list[str]":
    if ctx.no_live:
        return ["skipped: --no-live"]
    if not ctx.model:
        return ["skipped: no default model is set yet (halo init sets one)"]
    from halo_harness import init_cli
    problems: list = []
    models = hello_models(ctx, problems)
    lines, failed = [], []
    for ref in models:
        ok, line = init_cli._run_live_pong(ref, Path(ctx.cwd), timeout=HELLO_TIMEOUT_S)
        if not ok:
            failed.append(ref)
        lines.append(line if line.startswith("model=") else f"{ref}: {line}")
    passed = len(models) - len(failed)
    head = f"{passed} of {len(models)} model{'s' if len(models) > 1 else ''} answered pong"
    if failed or problems:
        raise CheckFailed([head + (f"; failed: {', '.join(failed)}" if failed else ""), *lines, *problems,
                           "Next: `halo doctor` explains what's missing."])
    return [head, *lines]


# -- gym ----------------------------------------------------------------------
def gym_candidates(ctx) -> "list[str]":
    """The models the gym row offers: the default model, then the models the map in use pins (an agent's own model),
    in that order, each once (3.6.0.0 R5b: the map, where it was the lineup)."""
    out: "list[str]" = []

    def add(ref) -> None:
        if isinstance(ref, str) and ref and ref not in ("default", "auto") and ref not in out:
            out.append(ref)
    add(ctx.model)
    try:
        from halo_harness.crew.in_use import role_table  # 3.6.0.0 R5b: the map in use, its agents' own models
        from halo_harness.roles import role_value_parts
        for value in (role_table(cwd=ctx.cwd, state_dir=ctx.state_dir) or {}).values():
            add(role_value_parts(value)[0])
    except Exception:
        pass
    return out


def gym_models(ctx) -> "list[str]":
    return list(ctx.gym_models) if ctx.gym_models is not None else gym_candidates(ctx)


def gym_model_cost(ref: str) -> str:
    return "free, a few minutes" if is_local(ref) else GYM_LOCAL_ONLY


def gym_cost(ctx) -> str:
    models = gym_models(ctx)
    if not models:
        return "nothing to run: no model is picked"
    return "; ".join(f"{ref}: {gym_model_cost(ref)}" for ref in models)


def run_gym(ctx) -> "list[str]":
    from halo_harness.gym import overall_score
    from halo_harness.gym_run import run_gym as gym_entry
    models = gym_models(ctx)
    if not models:
        return ["nothing to run: no model is picked (halo check --gym --models REF,REF)"]
    local = [m for m in models if is_local(m)]
    lines = [f"{m}: {GYM_LOCAL_ONLY}" for m in models if m not in local]
    if not local:
        return lines
    results = gym_entry(local, quick=True, state_dir=_state_dir(ctx))
    scored = 0
    for ref, result in zip(local, results):
        score = overall_score(result)
        errors = list(result.get("errors") or [])
        if score is not None:
            scored += 1
            lines.append(f"{ref}: overall {score:.2f}" + (f" ({len(errors)} error(s))" if errors else ""))
        else:
            lines.append(f"{ref}: no score: " + ("; ".join(errors) or "nothing was measured"))
    lines.append("each model's card: halo gym show <model>")
    if not scored:
        raise CheckFailed(lines)
    return lines

