// Plan a project (3.6.0.28 P1): the shapes of the planner's routes, as studio/planner_api.py answers them (the contract
// builder E keeps true: GET planner, GET planner/plan/<name>, POST start / answer / again / stop). Types only.

export type HeadLine = { key: string; text: string };
export type HeadWindow = { host: string; loaded: string; window: number; rounds_fit: number; cold_s: number | null };
/** The facts before any call (ruling 3 and 4): the page shows `lines` in order; the fields are for marks. */
export type Head = {
  model: string; picked: boolean; local: boolean;
  spent_usd: number; spent_words: string; next_words: string;
  cap_usd: number; at_cap: boolean; depth: string; rounds_max: number;
  where: { in_project: boolean; why: string; plan_dir: string };
  window: HeadWindow | null;
  lines: HeadLine[];
};

export type DepthId = "quick" | "standard" | "deep";
export type Depth = { id: DepthId; words: string };
export type PlanState = "asking" | "answering" | "stopped" | "done";
/** One plan of this project in the list (newest first). */
export type PlanRow = { name: string; goal: string; state: PlanState; round_n: number; rounds_max: number; depth: string; updated: number };
export type Index = { head: Head; depths: Depth[]; plans: PlanRow[] };

export type Question = { id: string; text: string; why: string; options: string[]; recommended: number };
/** One answer: an option's index, his own words, or "you decide". */
export type Given = { pick?: number; words?: string; decide?: boolean };
export type Round = { n: number; topic: string; topic_words: string; questions: Question[]; given: Record<string, Given> };

export type Task = { id: string; title: string; files: string[]; check: string; needs?: string[] };
export type Decision = { question: string; chosen: string; options: string[]; why: string; by: string };
export type Assumption = { question: string; took: string; why: string };
export type PlanDoc = {
  halo_plan: number; name: string; goal: string; for_whom: string; state: string;
  principles: string[]; spec: { in_scope: string[]; out_of_scope: string[] };
  decisions: Decision[]; tasks: Task[]; risks: string[]; open: string[];
  assumptions: Assumption[]; done_when: string[]; problems: string[];
};

export type View = {
  name: string; goal: string; depth: string; rounds_max: number; round_n: number;
  state: PlanState; line: string; notes: string[];
  turn: { kind: "round" | "finish" | "review"; n: number; since: number } | null;
  round: Round | null;
  plan: PlanDoc;
  counts: { known: number; open: number; assumed: number; tasks: number; problems: number };
  files: { plan_yaml: string; plan_md: string; in_project: boolean };
  head: Head;
  /** 3.6.0.29 P2: the workflow this plan makes (`plan-<name>`, or -2 past a name of his) and whether it is in his workflows. */
  /** `why`: the one line when this finished plan cannot become a workflow (no task; kept in Halo's home), else "". */
  setup: { workflow: string; made: boolean; why: string; note: string; review?: boolean };
  /** 3.6.0.30 P3: the readers' review of a finished plan (crew/plan_review.py). */
  review: Review;
};

export type ObjectionBy = "architect" | "critic" | "both";
/** One objection of a review: who raised it, what it is about, the problem, the change in plain words, how he ruled. */
/** `does`: what Accept would change now, in the engine's words made from the change itself (empty once ruled). */
export type Objection = { id: string; by: ObjectionBy; about: string; problem: string; say: string; ruled: "" | "accepted" | "rejected"; does: string[] };
/** `line`: ready, or what is still open (the engine's words); `cost_words`: the next review's two calls; `can`: one may start. */
export type Review = {
  n: number; max: number; objections: Objection[]; waiting: number; ready: boolean;
  line: string; cost_words: string; can: boolean;
};
