"""tests.helpers.planner_fake -- the planner's stand-in model (Halo 3.6.0.28 P1): what tests/test_builder_flows.py's
planner tests and the realcheck `plan` step (scripts/realcheck/fakes.py) answer the planner's calls with.

`reply(user)` is the reply a model following crew/planner.SYSTEM sends to that record: for "NOW: round N" three
questions of round N's topic (each three options, the recommended first, one line why) and a small change of the plan;
for "NOW: finish" no question and the plan's last changes (every task with its files and a check). Made-up project
(a shop's price list), no name of anyone.

`Fake()` is a builder.CALLER: `shape` turns each reply the way real models send them -- "cut" (cut off in the middle
of its second question), "fenced" (a ```json block), "wrapped" (words before and after), "repeated" (the object
twice), "same" (round 1's questions again, whatever is asked), "junk" (no JSON), "no-for-whom" (3.6.0.43: no reply
writes for_whom, as one real model left it out of every reply of a plan); `shapes` a shape for one reader of a
review alone ({"critic": "junk"}); a reader of a review (3.6.0.30 P3) is answered by its system text (`answer`, the
architect's and the critic's objections, overlapping in one point); `hold` (an Event) holds every call
until it is set; `calls` keeps (system, user, how) of each call; each call costs CALL_USD (`local=True`: 0, local).
"""
from __future__ import annotations

import json
import re
import threading

CALL_USD = 0.02
TOPIC_QS = {
    "essentials": ["Who uses the price list first?", "What is left out of the first version?", "When is it done?"],
    "goal": ["Who uses the price list first?", "What should they do with it that they cannot today?",
             "How many items does it hold?"],
    "scope": ["What is left out of the first version?", "Do prices change by customer?", "Is there a search?"],
    "constraints": ["Which stack does it use?", "Where does it run?", "How long may the first version take?"],
    "interfaces": ["Which system sends the prices?", "Is there a public API?", "Who signs in?"],
    "risks": ["What must never happen?", "What happens when the feed is late?", "Who is told when it fails?"],
}


def _topic(user: str) -> str:
    m = re.search(r"NOW: round (\d+)", user)
    n = int(m.group(1)) if m else 1
    if "of at most 1." in user:
        return "essentials"
    return ["goal", "scope", "constraints", "interfaces", "risks", "risks", "risks", "risks"][min(n, 8) - 1]


def reply(user: str, *, same: bool = False, for_whom: bool = True) -> dict:
    if "NOW: finish" in user:
        return {"questions": [], "plan": {"done_when": ["The price list loads in the shop's page and the tests pass."],
                                          "tasks": [{"title": "Read the price feed", "files": ["shop/feed.py"],
                                                     "check": "python -m pytest tests/test_feed.py"},
                                                    {"title": "Show the list", "files": ["shop/list.py"],
                                                     "check": "the list page shows every item with its price"}]}}
    topic = "goal" if same else _topic(user)
    qs = [{"q": q, "why": f"It decides {q.lower().rstrip('?')}.", "options": [f"{q.split()[0]} A (recommended)",
                                                                              f"{q.split()[0]} B", "Neither"]}
          for q in TOPIC_QS.get(topic, TOPIC_QS["risks"])]
    plan = {"for_whom": "The shop's staff", "principles": ["Prices are read, never typed twice"],
            "tasks": [{"title": "Read the price feed", "files": ["shop/feed.py"], "check": "TBD"}],
            "risks": [f"A {topic} risk named in round {topic}"]}
    if not for_whom:  # 3.6.0.43: Fake(shape="no-for-whom")
        plan.pop("for_whom")
    return {"questions": qs, "plan": plan}


# 3.6.0.30 P3: the two readers of a finished plan (crew/plan_review_text.py), told apart by their system text. Their
# objections overlap in ONE point (the list page's check, the same words), so the merged list holds three.
SHARED = "The list page's check is a person looking, so nothing proves it still works after a change."
ARCHITECT_SAYS = [
    {"about": "t1", "problem": "The feed's format is never written down, so reading it rests on a guess.",
     "say": "Add a task that writes the feed's format down, with a test.",
     "change": {"tasks": [{"title": "Write down the feed's format", "files": ["docs/feed.md"],
                           "check": "python -m pytest tests/test_feed_format.py"}]}},
    {"about": "t2", "problem": SHARED, "say": "Check the list page with a test that loads it.",
     "change": {"tasks": [{"title": "Show the list", "check": "python -m pytest tests/test_list_page.py"}]}},
]
CRITIC_SAYS = [
    {"about": "t2", "problem": SHARED, "say": "Give the list page a test a machine runs.",
     "change": {"tasks": [{"title": "Show the list", "check": "python -m pytest tests/test_list_page.py -k shows"}]}},
    {"about": "risks", "problem": "Nothing says what happens when the feed sends a price of zero.",
     "say": "Name the risk of a zero price.", "change": {"risks": ["A price of zero reaches the shop's page."]}},
]


def reader(system: str) -> str:
    """'architect', 'critic', or '' (the interview's own call)."""
    s = str(system or "")
    return "architect" if "You are the architect" in s else "critic" if "You are the critic" in s else ""


def answer(system: str, user: str, *, same: bool = False, for_whom: bool = True) -> dict:
    """What a model following `system` sends to `user`: a reader's objections, or the interview's reply."""
    who = reader(system)
    if who:
        return {"objections": [dict(o) for o in (ARCHITECT_SAYS if who == "architect" else CRITIC_SAYS)]}
    return reply(user, same=same, for_whom=for_whom)


def shaped(obj: dict, shape: str) -> str:
    text = json.dumps(obj)
    if shape == "cut":
        mark = '{"q"' if '{"q"' in text else '{"about"'  # in its second question, or a reader's second objection
        second = text.find(mark, text.find(mark) + 1)
        return text[:second + 40]
    if shape == "fenced":
        return "```json\n" + json.dumps(obj, indent=1) + "\n```"
    if shape == "wrapped":
        return "Here is the next round.\n" + text + "\nI hope that helps."
    if shape == "repeated":
        return text + "\n" + text
    if shape == "junk":
        return "I would ask about the users first."
    return text


class Fake:
    def __init__(self, shape: str = "", local: bool = False, hold=None, shapes=None) -> None:
        self.shape, self.local, self.hold = shape, local, hold
        self.shapes = dict(shapes or {})  # 3.6.0.30 P3: a shape for one reader alone ({"critic": "junk"})
        self.calls: list = []
        self._lock = threading.Lock()
        self.entered = threading.Event()

    def __call__(self, model, system, user, *, state_dir=None, **how) -> dict:
        with self._lock:
            self.calls.append((system, user, how))
        self.entered.set()
        if self.hold is not None:
            self.hold.wait(60)
        obj = answer(system, user, same=self.shape == "same", for_whom=self.shape != "no-for-whom")
        shape = (self.shapes.get(reader(system)) if self.shapes else None) or self.shape
        text = shaped(obj, shape if shape not in ("same", "no-for-whom") else "")
        return {"text": text, "input_tokens": len(system + user) // 4, "output_tokens": len(text) // 4,
                "cost_usd": None if self.local else CALL_USD, "local": self.local}
