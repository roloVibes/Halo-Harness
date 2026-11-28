"""tests.helpers.planner_fake -- the planner's stand-in model (Halo 3.6.0.28 P1): what tests/test_builder_flows.py's
planner tests and the realcheck `plan` step (scripts/realcheck/fakes.py) answer the planner's calls with.

`reply(user)` is the reply a model following crew/planner.SYSTEM sends to that record: for "NOW: round N" three
questions of round N's topic (each three options, the recommended first, one line why) and a small change of the plan;
for "NOW: finish" no question and the plan's last changes (every task with its files and a check). Made-up project
(a shop's price list), no name of anyone.

`Fake()` is a builder.CALLER: `shape` turns each reply the way real models send them -- "cut" (cut off in the middle
of its second question), "fenced" (a ```json block), "wrapped" (words before and after), "repeated" (the object
twice), "same" (round 1's questions again, whatever is asked), "junk" (no JSON); `hold` (an Event) holds every call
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


def reply(user: str, *, same: bool = False) -> dict:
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
    return {"questions": qs, "plan": plan}


def shaped(obj: dict, shape: str) -> str:
    text = json.dumps(obj)
    if shape == "cut":
        second = text.find('{"q"', text.find('{"q"') + 1)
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
    def __init__(self, shape: str = "", local: bool = False, hold=None) -> None:
        self.shape, self.local, self.hold = shape, local, hold
        self.calls: list = []
        self._lock = threading.Lock()
        self.entered = threading.Event()

    def __call__(self, model, system, user, *, state_dir=None, **how) -> dict:
        with self._lock:
            self.calls.append((system, user, how))
        self.entered.set()
        if self.hold is not None:
            self.hold.wait(60)
        obj = reply(user, same=self.shape == "same")
        text = shaped(obj, self.shape if self.shape != "same" else "")
        return {"text": text, "input_tokens": len(system + user) // 4, "output_tokens": len(text) // 4,
                "cost_usd": None if self.local else CALL_USD, "local": self.local}
