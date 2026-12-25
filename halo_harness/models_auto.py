"""halo_harness.models_auto -- the `auto` model reference (Halo 3.1.9.0 R2,
"the Auto lineup").

A bio whose `models.preference` is `auto` (the auto lineup's pool,
templates/agents/auto-*.yaml) names no model: `pick` chooses one when the
agent spawns, from R1's best-at index (`models_best_at.index`) and what the
task needs:

* the needs: the bio's `models.needs`, plus what the task carries -- an image
  path (or an attached image) asks for `vision`, an audio / video / PDF one
  for `audio` / `video` / `pdf`; a planner, reviewer or judge asks for
  `reasoning`; a task longer than `LONG_INPUT_CHARS` asks for `long-context`;
  a media agent whose task names no modality asks for `vision`;
* the candidates: the index's rows that state every need (an unstated fact
  is not a yes), answer in text and do not state "no tool calls" (every
  agent works through its tools); a video need no model has falls back to
  vision (the Media tool turns a video into frames). 3.6.0.42: never a free
  OpenRouter model (`is_free_openrouter`: a `:free` variant, or a price
  stated as zero, as OpenRouter's free router `or:openrouter/free` has):
  OpenRouter limits how often they answer, and the 3.6.0.41 gate's runs got
  HTTP 429 on every call of one. A model a person names is never changed;
  local models and other providers' free rows stay candidates;
* the band (the lineup's `budget.band`): `low` the cheapest candidate, `mid`
  the best one within `MID_WINDOW` x the cheapest paid one (local ones and
  other providers' free ones always count), `high` the strongest. "Best" is
  the mean of the index's scores for the kinds behind the needs (`NEED_KINDS`;
  reasoning takes the better of code and research); with no needs it is
  cheap and fast (bulk and measured speed);
* a tie goes to the session's own model, then (band low) to a local one,
  then the cheaper, then model_rank's newer version, larger context, a provider
  with a key, then the ref's name (3.3.16.2); no candidate -> main's model;
* 3.1.9.0 R3 (outcomes/learn.py): what was measured for the task's kind
  weighs each score (`relearn`), and the reason says when it moved the pick.

The reason is one line naming the deciding need and the price ("an image in
the task, the cheapest vision model ($0.30/$1.20 per 1M)"); `Pick.line()` is
what Studio and the child's first note show. Deterministic given the index.
3.6.0.42: it ends `FREE_OR_LEFT_OUT` when the band's rule over the candidates
with the free OpenRouter rows would have chosen one of those; with no
candidate because only free OpenRouter rows fit, it says that, not "no model
in the catalog has ...", and main's model runs it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import NamedTuple, Optional

AUTO = "auto"
MEASURED = "measured"  # 3.1.8.0 R3: picked at spawn by measured success (outcomes/routing.py), else as `auto`
BANDS = ("low", "mid", "high")
DEFAULT_BAND = "mid"
NEEDS = ("vision", "audio", "video", "pdf", "reasoning", "tools", "long-context", "work-data")  # work-data: 3.3.17.0 R2
NEED_KINDS = {"vision": "visual", "audio": "audio", "video": "video", "pdf": "pdf", "tools": "code",
              "long-context": "research", "work-data": "research"}
DECIDE_ORDER = ("work-data", "vision", "audio", "video", "pdf", "long-context", "reasoning", "tools")
MID_WINDOW = 3.0
LONG_CONTEXT_TOKENS = 128_000
LONG_INPUT_CHARS = 100_000
REASONING_WORDS = (("plan", "planning"), ("review", "review"), ("judge", "judging"))
_EXTS = {
    "vision": ("png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "heic", "heif"),
    "audio": ("mp3", "wav", "flac", "m4a", "ogg", "opus", "aac", "wma"),
    "video": ("mp4", "mov", "mkv", "webm", "avi", "m4v", "wmv"),
    "pdf": ("pdf",),
}
_EXT_RE = {need: re.compile(r"\.(?:" + "|".join(exts) + r")\b", re.IGNORECASE) for need, exts in _EXTS.items()}
_WHAT = {"vision": "an image", "audio": "audio", "video": "a video", "pdf": "a PDF"}
_MODALITIES = ("vision", "audio", "video", "pdf")
FREE_OR_WHY = "OpenRouter limits how often they answer"  # 3.6.0.42: why a free OpenRouter model is never picked
FREE_OR_LEFT_OUT = f"free OpenRouter models are left out ({FREE_OR_WHY})"


@dataclass
class Pick:
    ref: str                                          # the model (main's when `fallback`)
    reason: str                                       # one line: the deciding need and the price
    kinds: list = field(default_factory=list)         # the needs the pick was made for
    alternatives: list = field(default_factory=list)  # the next candidates, best first
    fallback: bool = False                            # True: no candidate, main's model runs it
    how: str = AUTO                                   # 3.1.9.0 R3: `auto` or `measured` (the row's `picked`)
    local_note: str = ""                              # 3.3.7.0 R3: already warm / fits beside main / needs a swap

    def line(self) -> str:
        return f"auto: {self.ref or 'main'} -- {self.reason}" + (f"; {self.local_note}" if self.local_note else "")

    def fall_back(self, main_ref: str, why: str) -> None:
        self.ref, self.reason, self.fallback = main_ref, f"{why}; using main's", True


def is_auto(value) -> bool:
    """A model picked when the agent spawns: `auto`, or (3.1.8.0 R3) `measured`."""
    return isinstance(value, str) and value.strip().lower() in (AUTO, MEASURED)


def is_measured(value) -> bool:
    return isinstance(value, str) and value.strip().lower() == MEASURED


def spawn_word(value) -> str:
    """`measured` or `auto`: the source word a picked-at-spawn model shows."""
    return MEASURED if is_measured(value) else AUTO


def _attachment_need(item) -> Optional[str]:
    if isinstance(item, dict):
        kind = str(item.get("type") or item.get("media_type") or "").lower()
        for prefix, need in (("image", "vision"), ("audio", "audio"), ("input_audio", "audio"), ("video", "video"),
                             ("document", "pdf"), ("application/pdf", "pdf")):
            if kind.startswith(prefix):
                return need
        item = item.get("path") or item.get("image_path") or ""
    text = str(item or "")
    return next((need for need in _MODALITIES if _EXT_RE[need].search(text)), None)


def derive_needs(needs=(), task_text: str = "", attachments=(), role: str = "") -> list:
    """`[(need, why), ...]` in NEEDS order, each need once; `why` says where
    it came from ("an image in the task", "planning needs reasoning")."""
    found: dict = {}
    for item in attachments or ():
        need = _attachment_need(item)
        if need:
            found.setdefault(need, f"{_WHAT[need]} attached")
    for need in _MODALITIES:
        if _EXT_RE[need].search(task_text or ""):
            found.setdefault(need, f"{_WHAT[need]} in the task")
    words = (role or "").lower()
    for word, what in REASONING_WORDS:
        if word in words:
            found.setdefault("reasoning", f"{what} needs reasoning")
            break
    for need in needs or ():
        need = str(need).strip().lower()
        if need in NEEDS:
            found.setdefault(need, f"the bio asks for {need}")
    if len(task_text or "") > LONG_INPUT_CHARS:
        found.setdefault("long-context", "a long input")
    if "media" in words and not any(n in found for n in _MODALITIES):
        found["vision"] = "media work naming no modality"
    return [(need, found[need]) for need in NEEDS if need in found]


def has(facts: dict, need: str) -> bool:
    """True when the row STATES the need (None / unstated is not a yes)."""
    mi = facts.get("modalities_in") if isinstance(facts.get("modalities_in"), list) else []
    if need == "vision":
        return "image" in mi
    if need in ("audio", "video"):
        return need in mi
    if need == "pdf":
        return "pdf" in mi or "file" in mi
    if need == "reasoning":
        r = facts.get("reasoning")
        return isinstance(r, dict) and r.get("kind") in ("native", "openai")
    if need == "tools":
        return facts.get("tools") is True
    if need == "long-context":
        ctx = facts.get("context_tokens")
        return isinstance(ctx, (int, float)) and not isinstance(ctx, bool) and ctx >= LONG_CONTEXT_TOKENS
    return False


def strength(entry: dict, needs: list) -> float:
    s = entry.get("scores") or {}
    num = lambda k: float(s.get(k) or 0)
    if not needs:
        return round(0.7 * num("bulk") + 0.3 * num("fast"), 3)
    parts = [max(num("code"), num("research")) if n == "reasoning" else num(NEED_KINDS[n]) for n in needs]
    return round(sum(parts) / len(parts), 3)


def price_words(facts: dict) -> str:
    if facts.get("local"):
        return "free, local"
    pin, pout = facts.get("price_in_per_m"), facts.get("price_out_per_m")
    if not isinstance(pin, (int, float)) or isinstance(pin, bool):
        return "price unknown"
    pout = pout if isinstance(pout, (int, float)) and not isinstance(pout, bool) else pin
    return "free" if pin <= 0 and pout <= 0 else f"${pin:.2f}/${pout:.2f} per 1M"


class _Cand(NamedTuple):
    ref: str
    score: float
    price: Optional[float]
    local: bool
    facts: dict


def is_free_openrouter(ref, facts: dict) -> bool:
    """3.6.0.42: an OpenRouter row (`or:`) that is free -- its ref ends `:free`, whatever its price facts say, or
    its price is stated as zero (blended price 0, what `price_words` calls "free": OpenRouter's free router
    `or:openrouter/free` has no suffix). A variable price (OpenRouter's -1) is no price, not free; a local row
    never counts."""
    ref, facts = str(ref or ""), facts if isinstance(facts, dict) else {}
    if not ref.startswith("or:") or facts.get("local") is True:
        return False
    if ref.lower().endswith(":free"):
        return True
    from halo_harness.capabilities_strengths import blended_price
    return blended_price({**facts, "ref": ref}) == 0.0


def _candidates(entries: dict, needs: list, main_ref: str, left_out: Optional[list] = None) -> list:
    """The rows that may run the task (the module docstring). 3.6.0.42: a free OpenRouter row is never one; each
    that would have been one is appended to `left_out` when a list is given (the reason's words)."""
    from halo_harness.capabilities_strengths import blended_price
    out = []
    for ref in sorted(entries):
        e = entries[ref] if isinstance(entries[ref], dict) else {}
        f = e.get("facts") if isinstance(e.get("facts"), dict) else {}
        mo = f.get("modalities_out")
        if f.get("tools") is False or (isinstance(mo, list) and "text" not in mo):
            continue
        if all(has(f, n) for n in needs):
            cand = _Cand(ref, strength(e, needs), blended_price({**f, "ref": ref}), f.get("local") is True, f)
            if not is_free_openrouter(ref, f):
                out.append(cand)
            elif left_out is not None:
                left_out.append(cand)
    return out


def _choose(cands: list, needs: list, band: str, main_ref: str, weights: Optional[dict] = None,
            local_state: Optional[dict] = None) -> tuple:
    """`(chosen, ordered, rule, tie)` -- the band's rule over the candidates. `weights` (3.1.9.0 R3,
    outcomes/learn.py): `{ref: factor}` on each score; band low weighs it right after the price. `local_state`
    (3.3.7.0 R3, models_auto_local.py): fits / warm / swap_s per local candidate, weighed first."""
    if local_state:
        from halo_harness.models_auto_local import weigh
        cands = weigh(cands, local_state)[0]
    from halo_harness import model_rank as R  # 3.3.16.2: past the band's rule, newer, larger context, keyed, name
    inf, label, rk = float("inf"), ("+".join(needs) + " model") if needs else "", R.family_ranks([c.ref for c in cands])
    w = lambda c: (weights or {}).get(c.ref, 1.0)  # noqa: E731
    cands = [c._replace(score=round(c.score * w(c), 4)) for c in cands] if weights else cands
    priced, tail = [c for c in cands if c.price is not None], (lambda c: (rk.get(c.ref, 0), R.term("context", c, rk)))
    key = lambda c: (-c.score, c.ref != main_ref, c.price if c.price is not None else inf, *tail(c))  # noqa: E731
    names = ("score", "main", "cheaper", "newer", "context")  # the terms of `key`, for the tie's words
    if band == "low":
        names = ("cheaper", "learned", "main", "local", "score", "newer", "context")
        key = lambda c: (c.price if c.price is not None else inf, -w(c), c.ref != main_ref, not c.local,  # noqa: E731
                         -c.score, *tail(c))
        ordered, primary = R.ranked(priced or cands, key), (lambda c: (c.price, w(c)))
        rule = f"the cheapest {label or 'model'}"
    elif band == "mid":
        cap = min(paid) * MID_WINDOW if (paid := [c.price for c in priced if c.price > 0]) else 0.0
        pool = [c for c in priced if c.price <= cap + 1e-9] or cands
        ordered, primary = R.ranked(pool, key), (lambda c: c.score)
        rule = f"the best {label or 'cheap, fast model'} within {MID_WINDOW:g}x the cheapest"
    else:
        ordered, primary = R.ranked(cands, key), (lambda c: c.score)
        rule = f"the strongest {label}" if label else "the best cheap, fast model"
    if not priced and band != "high":
        rule += " (no candidate states a price: by score)"
    return ordered[0], ordered, rule, R.auto_tie(ordered, primary, key, names, main_ref, band)


def load_rows(state_dir) -> dict:
    """The best-at index's rows: a stale index answers at once (rebuilt behind
    it), a missing one is waited for at most `FIRST_BUILD_WAIT_S`; {} when
    none. `HALO_AUTO_INDEX_BUILD=0` (the test suite) reads the file only."""
    if state_dir is None:
        return {}
    try:
        import os
        from halo_harness.models_best_at import index, load
        cache = load(state_dir) if os.environ.get("HALO_AUTO_INDEX_BUILD") == "0" else index(state_dir, stale_ok=True)
    except Exception:
        return {}
    rows = cache.get("rows") if isinstance(cache, dict) else None
    return rows if isinstance(rows, dict) else {}


def pick(state_dir, *, needs=(), task_text: str = "", attachments=(), band: str = DEFAULT_BAND,
         main_ref: str = "", role: str = "", rows: Optional[dict] = None, kind: str = "",
         stats: Optional[dict] = None, learn: Optional[dict] = None, local_state: Optional[dict] = None) -> Pick:
    """The model an `auto` agent runs on, and why (the module docstring). `role`: the agent's alias / bio kind; `rows`:
    the index's (default read); 3.1.9.0 R3 `kind` (default from `role`), `stats` / `learn` (outcomes/learn.py)."""
    from halo_harness.models_auto_work import work_pick  # 3.3.17.0 R2: a work-data need -> cp:work when signed in
    if (got := work_pick(needs, main_ref)) is not None:
        return got
    found = derive_needs(needs, task_text, attachments, role)
    wanted, why = [n for n, _w in found], dict(found)
    band = band if band in BANDS else DEFAULT_BAND
    entries = load_rows(state_dir) if rows is None else rows
    if not entries:
        return Pick(main_ref, "no model index yet (`halo models analyze` builds it); using main's", wanted, [], True)
    free_out: list = []  # 3.6.0.42: the free OpenRouter rows left out that would have been candidates
    cands, note = _candidates(entries, wanted, main_ref, free_out), ""
    if not cands and "video" in wanted:
        relaxed = [n for n in wanted if n != "video"] + ([] if "vision" in wanted else ["vision"])
        relaxed = [n for n in NEEDS if n in relaxed]
        relaxed_out: list = []
        cands = _candidates(entries, relaxed, main_ref, relaxed_out)
        if cands:
            took = ("only free OpenRouter models take video, and they are left out" if free_out
                    else "no model takes video")
            wanted, note, free_out = relaxed, f"{took}, so vision reads the Media tool's frames: ", relaxed_out
    from halo_harness.providers.placement import auto_gate  # 3.3.6.0 R1: no tool calling -> never an agent
    cands, gated = auto_gate(cands, state_dir)
    if not cands:
        has = "+".join(wanted) or ("tools" if gated else "")
        none = (f"only free OpenRouter models {f'have {has}' if has else 'could run it'}, and they are left out "
                f"({FREE_OR_WHY})") if free_out else f"no model in the catalog has {has}"
        return Pick(main_ref, ("; ".join(gated[:1] + [""]) if gated else "") + f"{none}; using main's", wanted, [],
                    True)
    from halo_harness.models_auto_local import note_for, state_for, weigh  # 3.3.7.0 R3: fit + warm state weigh in
    local_state = state_for(cands, main_ref, state_dir) if local_state is None else local_state
    cands, skipped = weigh(cands, local_state)
    gated = gated + skipped
    left = ""  # 3.6.0.42: the band's rule with the free OpenRouter rows back in would have chosen one of them
    if free_out and _choose(cands + free_out, wanted, band, main_ref)[0].ref in {c.ref for c in free_out}:
        left = f"; {FREE_OR_LEFT_OUT}"
    from halo_harness.outcomes.learn import relearn  # 3.1.9.0 R3: what was measured weighs in
    (best, ordered, rule, tie), learned = relearn(state_dir, cands, wanted, band, main_ref,
                                                  _choose(cands, wanted, band, main_ref), kind=kind, role=role,
                                                  stats=stats, cfg=learn)
    deciding = next((why[n] for n in DECIDE_ORDER if n in why), "no special needs")
    reason = (f"{deciding}, {note}{rule} ({price_words(best.facts)}){tie}{learned}{left}"
              + (f"; {gated[0]}" if gated else ""))
    return Pick(best.ref, reason, wanted, [c.ref for c in ordered[1:4]], local_note=note_for(best.ref, local_state))
