// Plan a project (3.6.0.28 P1): the page's own words -- its door, its buttons and its labels. Every line the engine says
// (the head's facts, a turn's line, the plan's problems) comes from the server as written in crew/planner_words.py; the
// one engine line the page draws itself, "you decide", is DECIDE_LABEL there, copied here word for word
// (tests/test_builder_flows.py pins the two equal). Pure: node runs it.

export const DOOR = "Plan a project";
/** The door's one sentence (ruling 1): what it is, told apart from plan mode, the Map and Session's plan chip. */
export const DOOR_LINE = "Answer a few questions a round and the plan of the project you want is written beside the talk (not /plan's plan mode, the Map or Session's plan chip).";
/** The planner's own line under its title. */
export const TOP_LINE = "An interview in rounds: each answer fills the plan beside it, kept in its own plan.yaml and plan.md. It runs nothing in your project; plan mode (/plan), the Map and Session's plan chip are other things.";
export const BACK = "Back to the workflow";
export const PLANS = "This project's plans";
export const NEW_PLAN = "New plan";
export const NO_PLANS = "none yet";
export const GOAL = "What do you want to build?";
export const GOAL_HINT = "A few words: who it is for and what it does. The planner asks the rest.";
export const DEPTH = "Depth";
export const DEPTH_BUTTON: Record<string, string> = { quick: "Quick", standard: "Standard", deep: "Deep" };
export const MODEL = "Planner model";
export const START = "Start";
export const STOP = "Stop";
export const AGAIN = "Ask again";
/** Ask again's hover: a review that stopped runs its two calls again (their cost is in the review row); a round sends
 *  the same answers once more. */
export const againTitle = (kind?: string): string =>
  kind === "review" ? "The review once more: two calls, their cost said in the review row"
    : "The same answers once more: a new call, its cost said above";
export const SEND = "Send the answers";
export const ENOUGH = "Enough: finish the plan";
export const OWN = "Or your own words";
export const RECOMMENDED = "recommended";
export const WHY = "Why it matters:";
export const DECIDE_LABEL = "You decide (the recommended answer is kept as an assumption)";
export const KEYS = "Keys: 1-4 pick · D you decide · O your own words · Up / Down the question · Ctrl+Enter sends";
export const READING = "reading this project's plans...";

/** An open plan's head in ONE line: the model, what the plan has spent, what the next call costs (the server's own
 *  lines; a finished plan has no next call and no such line); every other fact unfolds under it on a click, so the round being asked is what the page shows. */
export const headBrief = (lines: { key: string; text: string }[]): string =>
  lines.filter((l) => l.key === "model" || l.key === "spent" || l.key === "next").map((l) => l.text).join(" · ");
export const HEAD_MORE = "Every fact of this plan: its cap, its depth, where its files are. Its model is the one it was started with.";

/** Enough's title while a round waits: it starts a call (the plan's last write), at the head's next cost. */
export const enoughTitle = (cost: string): string =>
  `Finish the plan: one last call writes it from what is known (${cost}); questions with no answer go to its open list`;

export const roundHead =(n: number, max: number, topic: string): string => `Round ${n} of ${max}: ${topic}`;

/** The plan's sections, in the order the plan is drawn. */
export const SECTION = {
  goal: "Goal", forWhom: "For", principles: "Principles", inScope: "In scope", outScope: "Out of scope",
  decisions: "Decisions", tasks: "Tasks", risks: "Risks", open: "Open questions", assumptions: "Assumptions",
  done: "Done when", problems: "What the plan still lacks", files: "Files",
} as const;
export const NONE_YET = "none yet";

const n = (k: number, one: string, many = `${one}s`) => `${k} ${k === 1 ? one : many}`;
/** The counts over the plan: known (decisions), open, assumed, tasks, problems. */
export const countsLine = (c: { known: number; open: number; assumed: number; tasks: number; problems: number }): string =>
  `${c.known} known · ${c.open} open · ${c.assumed} assumed · ${n(c.tasks, "task")} · ${n(c.problems, "problem")}`;

/** A plan in the list, on hover (hover = summary): its goal, where it is, when it last changed (any line of its
 *  record: a round asked, an answer, a stop). */
export function rowHover(r: { goal: string; state: string; round_n: number; rounds_max: number; depth: string; updated: number }): string {
  const when = r.updated ? new Date(r.updated * 1000).toLocaleString() : "";
  return `${r.goal}\n${r.state} · round ${r.round_n} of ${r.rounds_max} · ${r.depth}${when ? `\nlast change ${when}` : ""}`;
}

/** A task's state as a mark AND a word (PlanList's rule: colour is never alone): whole, or what it lacks. */
export function taskState(t: { files: string[]; check: string }): { mark: string; word: string; whole: boolean } {
  if (!t.files.length && !t.check) return { mark: "!", word: "no files, no check", whole: false };
  if (!t.files.length) return { mark: "!", word: "no files", whole: false };
  if (!t.check) return { mark: "!", word: "no check", whole: false };
  return { mark: "○", word: "to do", whole: true };
}

/** 3.6.0.29 P2: a finished plan becomes a workflow of his (crew/plan_setup.py; the preview's own line is the server's). */
export const SETUP = "Make a workflow from this plan";
export const SETUP_LINE = "It makes one workflow of yours: a step per task of the plan, then review and test. You see it here first as a preview to tick; this costs nothing and writes nothing until Apply.";
/** 3.6.0.32 W-C5: the review workflow that ships with Halo could not be read (the view's setup.review false) */
export const SETUP_LINE_NO_REVIEW = "It makes one workflow of yours: a step per task of the plan, and its review and test steps are missing: the review workflow that ships with Halo could not be read. You see it here first as a preview to tick; this costs nothing and writes nothing until Apply.";
export const setupLine = (review: boolean): string => (review ? SETUP_LINE : SETUP_LINE_NO_REVIEW);
export const OPEN_FLOW = "Open its form";
/** the press while the builder box under the planner holds a preview of its own (3.6.0.29 after the check, K6) */
export const SETUP_BUSY = "The builder box below is waiting for its reply: press this again when it has answered.";
export const SETUP_HELD = "The builder box below holds a preview of its own: Apply or Discard it there first, then press this again.";
export const madeLine = (wf: string): string =>
  `${wf} is in your workflows. Run it opens its form here with the task filled; nothing runs until you press Run there.`;
/** Run it's task, filled in: build the plan, its goal (the workflow's own line tells each step where plan.md is). */
export const runTask = (name: string, goal: string): string => `Build the plan ${name}: ${goal}`;

/** A task on hover (hover = summary): its id, its title, its files and its check in one card. */
export const taskHover = (t: { id: string; title: string; files: string[]; check: string; needs?: string[] }): string =>
  `${t.id}: ${t.title}\nfiles: ${t.files.join(", ") || "none"}\ncheck: ${t.check || "none"}${t.needs?.length ? `\nafter: ${t.needs.join(", ")}` : ""}`;

/** 3.6.0.30 P3: a finished plan reviewed by two readers before it reads ready (the engine's lines are the server's). */
export const REVIEW = "Review this plan";
export const reviewAgain = (n: number, max: number): string => `Review again (${n} of ${max})`;
/** The review row's one sentence: what runs and what it costs, before the press (the cost: the head's own estimate). */
export const reviewLine = (cost: string): string =>
  `Two readers, an architect and a critic, on this plan's own model, each without the other's answer: two calls; cost: ${cost}. Nothing in the plan changes until you accept an objection.`; // 3.6.0.33 O6
export const REVIEWS_DONE = "This plan has had its three reviews.";
export const BY: Record<string, { mark: string; word: string }> = {
  architect: { mark: "◇", word: "architect" }, critic: { mark: "△", word: "critic" }, both: { mark: "◇△", word: "architect and critic" },
};
export const PROPOSED = "Proposed:";
/** Over the engine's own list of what the change does (made from the change itself, not from the reader's words). */
export const IF_ACCEPTED = "If you accept, it:";
export const ACCEPT = "Accept";
export const REJECT = "Reject";
export const RULED: Record<string, { mark: string; word: string }> = {
  accepted: { mark: "✓", word: "accepted: the plan beside has it" }, rejected: { mark: "✕", word: "rejected: the plan is as it was" },
};
export const REVIEW_KEYS = "Keys: A accept · R reject · Up / Down the objection";
/** The line over the list: how many, to rule, accepted, rejected; "ready" when the plan is, else what is open. */
export function listHead(r: { objections: { ruled: string }[]; waiting: number; ready: boolean; line: string }): string {
  const a = r.objections.filter((o) => o.ruled === "accepted").length;
  const j = r.objections.filter((o) => o.ruled === "rejected").length;
  const head = `${n(r.objections.length, "objection")}: ${r.waiting} to rule · ${a} accepted · ${j} rejected`;
  return r.ready ? `${head} · ready` : r.waiting ? head : `${head} · ${r.line}`;
}
