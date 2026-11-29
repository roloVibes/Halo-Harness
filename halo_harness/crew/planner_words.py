"""halo_harness.crew.planner_words -- every line the planner can show a person (Halo 3.6.0.28 P1; docs/PLANNER.md).

One source for the engine and for the contract builder S draws the screen from (the planner's head, the lines of a
turn, the problems of a plan). `{x}` is filled in by the engine; nothing else of the planner writes a sentence.
"""

from __future__ import annotations

# -- the head: the facts before any call ----------------------------------------------------------------------------
MODEL_NONE = "Pick a model for the planner: nothing runs until you pick one."
DECISION_ONLY = "{model} answers decisions only and cannot plan: pick another model for the planner. Nothing was started."
MODEL = "Model: {model}"
MODEL_LOCAL = "Model: {model} (local)"
SPENT = "Spent on this plan: {spent}"
NEXT_ROUND = "Next round: {cost}"
NEXT_FINISH = "Next: the plan's last write, {cost}"
CAP = "Cap: ${cap:.2f} a plan (Settings -> Studio -> Planner)"
DEPTH = "Depth: {words}, at most {n} round{s}"
WHERE_PROJECT = "Files: {dir}plan.yaml and plan.md, in this project"
GIT = "{gitignore} keeps plans out of git: delete that file to keep them in git."
GIT_SEEN = "There is no .halo/plans/.gitignore: git sees the plans in .halo/plans/, and they can be committed."
WHERE_HOME = "Files: {dir}, in Halo's home: this is your home folder, so nothing is written into it."
WHERE_UNTRUSTED = "Files: {dir}, in Halo's home: this folder is not trusted, so nothing is written into it."
TALK = ("The talk (each round as asked and answered) is kept in Halo's home; the plan's files hold your goal, each "
        "question you answered and what you chose or typed.")
NOT_READ = "The planner has not read this project: it asks."

# what a call costs, in the head's words
FREE = "free (local)"
ABOUT = "about ${usd:.4f}"
UNKNOWN = "unknown"
SPENT_USD = "${usd:.4f}"
SPENT_UNKNOWN = "${usd:.4f} counted (a price Halo does not know counts at $3 / $15 per million tokens)"
NOTHING_YET = "nothing yet"

# -- a local model: from ONE read of the server's loaded list --------------------------------------------------------
LOADED_THIS = "{model} is loaded on {host} now, at a {loaded:,} window: the plan's calls ask {window:,}."
NOT_LOADED = "{model} is not loaded on {host}: the first question loads it at a {window:,} window{cold}."
COLD = " (about {s:.0f} s, as Halo measured it)"
OTHER_LOADED = ("{others} {are} loaded on {host}: loading {model} may unload {them}, and a session using {one} then "
                "waits for it to load again.")
PS_UNKNOWN = "{host} did not say what is loaded: the first question may load {model} at a {window:,} window."
NO_WINDOW = "Halo could not learn the window {model} is asked at on {host}: nothing was started."
FITS_FEWER = "This model's {window:,} window holds {n} round{s} of this plan: the interview stops asking after {n}."
FITS_NONE = "This model's {window:,} window cannot hold one round of this plan: pick a model with a larger window."

# -- depths and topics ------------------------------------------------------------------------------------------------
DEPTH_WORDS = {"quick": "Quick: one round", "standard": "Standard: about five rounds", "deep": "Deep: about eight rounds"}
TOPIC_WORDS = {
    "essentials": "The essentials: the goal, the scope, what done means",
    "goal": "The goal and who it is for",
    "scope": "Scope, and what is out",
    "constraints": "Constraints: stack, hosting, budget, time",
    "data": "Data",
    "interfaces": "Interfaces and integrations",
    "quality": "The quality bar and tests",
    "risks": "Risks, and what must never happen",
    "done": "What done means",
}
DECIDE_LABEL = "You decide (the recommended answer is kept as an assumption)"

# -- a turn ------------------------------------------------------------------------------------------------------------
ASKING = "Asking the model for round {n}..."
FINISHING = "Writing the plan..."
STOPPED = "Stopped: the model's reply is dropped when it comes. A call already billed is counted."
CLOSED = "Studio was closed during the call: the reply was dropped. Ask again to send the same answers."
INTERRUPTED = "Studio ended during the call: no reply was kept. Ask again to send the same answers."
FAILED = "The model did not answer ({error}): the plan is as it was. Ask again, or press Enough."
REFUSED = "The model's reply could not be read as a round ({why}): the plan is as it was. Ask again, or press Enough."
WHY_NO_JSON = "no JSON object in it"
WHY_NO_QUESTION = "no question with two to four options in it"
WHY_ALL_ASKED = "every question in it was asked before"
CAP_REACHED = ("This plan's cap (${cap:.2f}) is reached (${spent:.4f} spent): nothing more is called. Raise the "
               "planner's cap in Settings -> Studio -> Planner, or press Enough.")
CAP_NEXT = ("The next call (about ${est:.4f}) would pass this plan's cap (${cap:.2f}, ${spent:.4f} spent): nothing "
            "was called. Raise the planner's cap in Settings -> Studio -> Planner, or press Enough.")
RECORD_TOO_BIG = ("The plan's record no longer fits this model's {window:,} window: nothing was sent. Press Enough "
                  "to finish the plan with what is known.")
DONE = "The plan is finished: {known} known, {open} open, {assumed} assumed."
DONE_NO_CALL = "The plan is finished from what is known, with no last call ({why})."
WHY_CAP = "this plan's cap is reached"
WHY_WINDOW = "its record does not fit the model's window"
WHY_STOPPED = "you pressed Enough while it was stopped"

# a reply that was read and mended (the round's notes)
NOTE_CUT = "The model's reply was cut off: Halo kept what was whole in it."
NOTE_FENCED = "The model put its reply in a code block: Halo read what was inside."
NOTE_WRAPPED = "The model wrapped its reply in other words: Halo read the part that was the round."
NOTE_REPEATED = "The model sent its reply more than once: Halo read it once."
NOTE_ASKED = "{n} question{s} the model asked again {were} left out."
NOTE_MALFORMED = "{n} question{s} without two to four options {were} left out."
NOTE_MORE = "The model asked more than five questions: Halo kept the first five."

# -- the plan's own list of what is missing ----------------------------------------------------------------------------
PROBLEM_GOAL = "The goal is missing."
PROBLEM_FOR = "Who it is for is missing."
PROBLEM_NO_TASK = "No task yet."
PROBLEM_FILES = "Task {id} ({title}): no files."
PROBLEM_CHECK = "Task {id} ({title}): no check."
PROBLEM_DONE = "Nothing says when it is done."

# -- the routes' errors ----------------------------------------------------------------------------------------------
E_GOAL = "the body needs the goal (what you want to build), at most 2,000 characters"
E_DEPTH = "depth is quick, standard or deep"
E_NO_PLAN = "no such plan in this project"
E_NOT_ANSWERING = "this plan is not waiting for answers (it is {state})"
E_ROUND = "these answers are for round {n}; the plan is at round {m}"
E_ANSWER = "each answer names a question of this round and gives a pick, words or decide: {id}"
E_MISSING = "every question of this round needs an answer, or press Enough: {ids}"
E_NOT_RUNNING = "nothing to stop: no call is running for this plan"
E_NOT_STOPPED = "nothing to ask again: the plan is {state}"

# -- 3.6.0.29 P2: from a finished plan to a workflow (crew/plan_setup.py, POST planner/plan/<name>/setup) ---------------
SETUP_FOR = "Build the plan {name}: {goal}"
SETUP_READ = " Read the plan first: {path}"
SETUP_GETS = "the task {id}: {title}; its files: {files}; its check: {check}"
SETUP_NO_FILES = "none named"
SETUP_NO_CHECK_WORDS = "none named"
SETUP_HANDS = "the diff and the result of the check"
SETUP_UNTIL = "{check}"  # the check in its own words (its last full stop off)
SETUP_ONCE = " · the plan names no check for this task: it runs once"
# package T: the made workflow's last step (the shipped review's Test, copied) asks the tester this once (max 1)
SETUP_TEST_UNTIL = 'every line under "Done when" in the plan holds, and the tests pass'
SETUP_LINE = ("One workflow, {workflow}: a step per task of the plan ({n}), then review and test. Its steps are done by "
              "the agents named coder, reviewer and tester (this project's or yours when there is one of that name, else "
              "the ones that ship with Halo), and each is told to read plan.md first. A run changes the files of the folder "
              "it runs in (Run it here: this project) and may spend at most ${usd:.2f} (ask the builder to change that). "
              "Nothing is written until Apply; Undo removes it.")
SETUP_NO_REVIEW = ("One workflow, {workflow}: a step per task of the plan ({n}), and its review and test steps are missing: "
                   "the review workflow that ships with Halo could not be read. Its steps are done by the agent named coder "
                   "(this project's or yours when there is one of that name, else the one that ships with Halo), told to read "
                   "plan.md first. A run changes the files of the folder it runs in (Run it here: this project) and may spend "
                   "at most ${usd:.2f} (ask the builder to change that). Nothing is written until Apply; Undo removes it.")
SETUP_NOT_DONE = "This plan is not finished yet ({state}): a workflow is made from a finished plan."
SETUP_NO_TASK = "This plan has no task: a workflow needs a step per task."
SETUP_HOME = ("This plan is kept in Halo's home (its folder is your home folder or not trusted): there is no project "
              "for a run to build in. Open Studio in a trusted project folder and plan there.")
SETUP_LONG = ("This plan's folder has too long a path to name in a workflow (its line holds 600 characters): plan in a "
              "project folder with a shorter path.")
SETUP_STALE = ("The plan changed since the workflow {workflow} was made (or the workflow was edited): its steps are not "
               "the plan's tasks now. To make it again from the plan, delete it in your workflows first.")
SETUP_MADE = "The workflow {workflow} is made from this plan already: open it in your workflows, or Run it."
E_CID = "the body needs the conversation_id of the Workflows tab's builder (letters, digits, - and _)"

# -- 3.6.0.30 P3: two readers review a finished plan (crew/plan_review.py, POST planner/plan/<name>/review and /rule) ---
BY_WORDS = {"architect": "the architect", "critic": "the critic", "both": "the architect and the critic"}
REVIEWING = ("Two readers are reading the plan, one after the other: two calls on its own model, each without the "
             "other's answer (review {n} of 3)...")  # 3.6.0.33 O6
REVIEW_BACK = "Review {n} is back: {k} objection{s} to rule."
REVIEW_EMPTY = "Review {n} is back: neither reader objects to anything."
REVIEW_REFUSED = ("Neither reader's reply could be read ({why}): the plan is as it was. Ask again, or press Enough to "
                  "keep the plan as it is.")
REVIEW_CAP = ("This review's two calls (about ${est:.4f}) would pass this plan's cap (${cap:.2f}, ${spent:.4f} spent): "
              "nothing was called. Raise the planner's cap in Settings -> Studio -> Planner.")
REVIEW_TOO_BIG = "The plan no longer fits this model's {window:,} window for a review: nothing was sent."
REVIEW_NOT_DONE = "This plan is not finished yet ({state}): a review reads a finished plan."
REVIEW_HELD = "A review of this plan stopped: Ask again, or Enough, before another review."
RULED_ACCEPTED = "{id} accepted: the plan has its change."
RULED_REJECTED = "{id} rejected: the plan is as it was."
# what accepting an objection's change does, said by Halo from the change itself (crew/plan_effects.py)
DOES_ADD_TASK = 'adds the task "{title}"'
DOES_CHANGE_TASK = 'changes {id} "{title}": {what}'
DOES_DROP_TASK = 'takes out the task {id} "{title}"'
DOES_ADD_LINE = 'adds to {list}: "{text}"'
DOES_DROP_LINE = 'takes out of {list}: "{text}"'
DOES_NOTHING = "changes nothing now: the plan already has it"
DOES_PART = {"files": "its files", "check": "its check", "needs": "what it needs first", "title": "its words"}
DOES_LIST = {"principles": "the principles", "in_scope": "what is in scope", "out_of_scope": "what is out of scope",
             "risks": "the risks", "open": "the open questions", "done_when": "what done means"}
REVIEW_WAITING = "{n} objection{s} of the last review {are} waiting: rule on each first."
REVIEW_MAX = "This plan has had its three reviews: no more are run."
REVIEW_NO_TASK = "This plan has no task: a review reads a plan with tasks."
READY = "Ready: reviewed, every objection ruled, and the plan lacks nothing."  # only while no question is open
# 3.6.0.33 O5: never "lacks nothing" while a question is open; the line names them (making a workflow stays allowed)
READY_OPEN = "Ready: reviewed, every objection ruled, no section missing, and {n} question{s} {are} still open ({qs})."
NOT_READY = "Not ready: {what}."
OPEN_NO_REVIEW = "no review yet"
OPEN_TO_RULE = "{n} objection{s} to rule"
OPEN_LACKS = "the plan still lacks {n} thing{s} ({first})"
OPEN_REVIEW_TURN = "review {n} is not back yet"
REVIEW_CLOSED = ("Studio was closed during the review: its replies were dropped. Ask again to run the review once more "
                 "(two calls, their cost said in the review row).")
REVIEW_INTERRUPTED = ("Studio ended during the review: no reply was kept. Ask again to run the review once more (two "
                      "calls, their cost said in the review row).")
WHY_NO_OBJECTIONS = "no list of objections in it"
NOTE_READER_LEFT ="The {by}'s reply could not be read ({why}): its part is left out."
NOTE_READER_FAILED = "The {by} did not answer ({error}): its part is left out."
NOTE_READER_MORE = "The {by} sent more than five objections: Halo kept the first five."
NOTE_OBJ_EMPTY = "{n} objection{s} with no problem or no real change {were} left out."
NOTE_OBJ_REJECTED = "{n} objection{s} you rejected before {were} left out."
NOTE_OBJ_SAME = "{n} point{s} both readers raised {are} listed once."
NOTE_OBJ_MORE = "The readers sent more than eight objections: Halo kept the first eight."
E_RULE = "the body needs the objection's id and accept: true or false"
E_NOT_WAITING = "nothing to rule: {id} is not an objection waiting for your ruling"


def plural(n: int) -> dict:
    """{s, were, are}: the words that follow a count."""
    return {"s": "" if n == 1 else "s", "were": "was" if n == 1 else "were", "are": "is" if n == 1 else "are"}
