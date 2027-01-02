"""halo_harness.providers.chatgpt_cost -- a ChatGPT plan's model in the cost meter (Halo 3.6.0.51).

A `chatgpt:` turn adds no dollars: it counts toward the plan's allowance, never per token here. Its model profile has
no price, so the meter marks the session's cost incomplete the 3.3.3.1 way (`has_cost_data = False`, the ref in
`cost_unknown`): the status bar shows the priced part with its `+` (or the token counts) and never `$0.00`; `/cost`,
`/status` and Studio's Cost panel say the reason line below instead of "reports no price" (the Copilot precedent,
providers/copilot_cost.py).
"""

from __future__ import annotations

from halo_harness.providers.chatgpt_config import PREFIX

REASON = "ChatGPT plan: counts toward your plan's allowance"


def is_chatgpt(model) -> bool:
    return str(model or "").startswith(PREFIX)


def split_unknown(unknown) -> "tuple[list, str]":
    """(the unknown refs that are not on the plan, the plan's reason or '')."""
    refs = [str(m) for m in unknown or [] if m]
    rest = [m for m in refs if not is_chatgpt(m)]
    return rest, (REASON if len(rest) != len(refs) else "")
