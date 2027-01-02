"""halo_harness.providers.chatgpt_catalog -- the models a ChatGPT sign-in may use (Halo 3.6.0.51).

OpenAI's "Models and inference" page for open-source apps (read 2027-01-01): `GET <api>/models` with the same access
token answers `{"models": [{"slug", "display_name", "visibility", ...}]}`; the models meant for a picker are those
with `visibility: "list"`, in the server's order. Kept in its own file, `<state>/chatgpt-models.json` (one file per
host, never shared with `openai-models.json`: the API key and the plan may see different lists):

    {"<slug>": {"display_name": "...", "context_window": <int, when the answer gives one>}, ...}

Context windows and capabilities come from models.dev as for `oai:` (model.resolve_model_profile); the answer's own
`context_window` stands in only for a slug models.dev does not list. No price is ever shown: the plan pays.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Optional

_BACKOFF_S = 300.0
_LOCK = threading.Lock()
_FAILED_AT: dict = {}


def models_json_path(state_dir) -> Path:
    return Path(state_dir) / "chatgpt-models.json"


def load_models_json(state_dir) -> dict:
    try:
        data = json.loads(models_json_path(state_dir).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def models_json_age_seconds(state_dir) -> Optional[float]:
    try:
        return time.time() - models_json_path(state_dir).stat().st_mtime
    except OSError:
        return None


def parse_models(data) -> dict:
    """The listed models of a `/models` answer, in its order; {} for any other shape."""
    out: dict = {}
    for m in (data.get("models") if isinstance(data, dict) else None) or []:
        if not isinstance(m, dict) or m.get("visibility") != "list":
            continue
        slug = m.get("slug")
        if not isinstance(slug, str) or not slug.strip() or any(c.isspace() for c in slug):
            continue
        row = {"display_name": str(m.get("display_name") or slug)}
        ctx = m.get("context_window")
        if isinstance(ctx, int) and not isinstance(ctx, bool) and ctx > 1:
            row["context_window"] = ctx
        out[slug] = row
    return out


def fetch_models() -> dict:
    """One `GET /models` with the account's token; raises ChatGPTError (not signed in, the refusal's words)."""
    from halo_harness.providers import chatgpt_tokens as T
    from halo_harness.providers.chatgpt_config import api_url
    from halo_harness.providers.chatgpt_net import ChatGPTError, error_text, request
    token = T.access_token()
    reply = request("GET", f"{api_url()}/models", bearer=token)
    if reply.status == 401:
        reply = request("GET", f"{api_url()}/models", bearer=T.after_401(token))
    if reply.status != 200:
        raise ChatGPTError(f"ChatGPT: the model list answered {reply.status} ({error_text(reply)})", "answer",
                           reply.status)
    return parse_models(reply.data)


def write_models_json(state_dir, models: dict) -> None:
    try:
        Path(state_dir).mkdir(parents=True, exist_ok=True)
        path = models_json_path(state_dir)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(models, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


def refresh_if_stale(state_dir, *, max_age_hours: Optional[float] = None, force: bool = False,
                     env: Optional[dict] = None) -> Optional[bool]:
    """The `refresh_*_if_stale` contract of every catalog: None when nothing needed doing (fresh, backing off after
    a failure, or not signed in); True written; False failed (the old file is kept)."""
    from halo_harness.providers.chatgpt_route import signed_in
    key = str(state_dir)
    try:
        if max_age_hours is None:
            from halo_harness.theme import get_config_value
            max_age_hours = get_config_value("databricks.catalog_max_age_hours", default=24)
        age = models_json_age_seconds(state_dir)
        if not force and float(max_age_hours) > 0 and age is not None and max(0.0, age) < float(max_age_hours) * 3600:
            return None
        failed = _FAILED_AT.get(key)
        if not force and failed is not None and time.monotonic() - failed < _BACKOFF_S:
            return None
        if not signed_in():
            return None
        from halo_harness.providers.databricks import CATALOG_REFRESH_BUSY
        if not _LOCK.acquire(blocking=False):
            return CATALOG_REFRESH_BUSY
        try:
            write_models_json(state_dir, fetch_models())
            _FAILED_AT.pop(key, None)
            return True
        except Exception:
            _FAILED_AT[key] = time.monotonic()
            return False
        finally:
            _LOCK.release()
    except Exception:
        return False


def picker_fields(slug: str, state_dir) -> dict:
    """`{context_tokens?, facts?}` for a picker row: models.dev as for oai: (never a price), else the answer's own
    context window."""
    from halo_harness.providers.openai_catalog import oai_picker_fields
    fields = {k: v for k, v in oai_picker_fields(slug, state_dir).items() if not k.startswith("price_")}
    if "context_tokens" not in fields:
        ctx = (load_models_json(state_dir).get(slug) or {}).get("context_window")
        if isinstance(ctx, int):
            fields["context_tokens"] = ctx
    return fields


GROUP = "OpenAI (ChatGPT plan) (chatgpt:)"
PRICE_WORDS = "your ChatGPT plan"


def picker_rows(state_dir) -> list:
    """The `chatgpt:` group's rows once signed in, in the account's own order; [] otherwise (and on any error: a
    catalog read never fails on this). No price columns: the plan pays."""
    try:
        from halo_harness.providers.chatgpt_route import signed_in
        if not signed_in():
            return []
        out = []
        for slug, entry in load_models_json(state_dir).items():
            fields = picker_fields(slug, state_dir)
            out.append({"ref": f"chatgpt:{slug}", "context_tokens": fields.get("context_tokens"),
                        "max_output_tokens": None, "price_in_per_m": None, "price_out_per_m": None,
                        "price_words": PRICE_WORDS, "price_note": PRICE_WORDS, "provider": "chatgpt", "group": GROUP,
                        "label": str((entry or {}).get("display_name") or slug), **(fields.get("facts") or {})})
        return out
    except Exception:
        return []


def print_rows(say, state_dir) -> None:
    """`halo models`' ChatGPT plan section, never a dollar figure."""
    rows = picker_rows(state_dir)
    if not rows:
        return
    say(f"\n{GROUP} (signed in; counts toward your plan's allowance):")
    for r in rows:
        ctx = r.get("context_tokens")
        say(f"{r['ref']:<48} {ctx if ctx else '?':>8}  {r['label']}")
