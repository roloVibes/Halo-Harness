// Plan a project (3.6.0.28 P1): the planner's store. `open` is false on every load (nothing opens by itself): the door
// in 2 · Workflows' list opens it in the Workflows stage's main place, Back hands the place back to the workflow form.
// Before the first question it reads `GET planner?depth=` (the head and this project's plans); a start, an answer, Ask
// again and Stop are the contract's POSTs. While a call runs (`asking`) the plan is read again on each `crew` feed frame
// that names it and once a second (the contract: either is right), until it waits for answers, stopped or is done. The
// model pick saves itself to `studio.planner.model` (settings/set, as every Settings model row saves).
import { api, ApiError } from "../../../lib/api";
import { onEvent } from "../../../lib/events";
import { createStore, useStore } from "../../../lib/store";
import { builders, discardPreview } from "../builderStore";
import { draftsOf, withAnswer, bodyOf, type Drafts } from "./planAnswers";
import type { DepthId, Given, Head, Index, View } from "./planTypes";

export type PlannerState = {
  open: boolean;
  depth: DepthId;
  goal: string;
  index: Index | null;
  view: View | null;
  drafts: Drafts;
  busy: string;
  error: string;
};

export const planner = createStore<PlannerState>({ open: false, depth: "standard", goal: "", index: null, view: null, drafts: {}, busy: "", error: "" });

export function usePlanner<S>(select: (s: PlannerState) => S): S {
  return useStore(planner, select);
}

const POLL_MS = 1000;
let timer = 0;
let wired = false;
// Answers can land out of order (a slow first read of the head after a later one): only the newest request's answer is
// kept, one count for the head and one for the plan's view.
let indexSeq = 0;
let viewSeq = 0;

const errorOf = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** The door: the planner takes the Workflows stage's main place. */
export function openPlanner(): void {
  wirePlanFeed();
  planner.update(() => ({ open: true, error: "" }));
  void loadIndex();
}

/** 3.6.0.29 P2: where a plan's offered preview and its receipt are drawn: that plan's own row (setupStore). */
export const placeOf = (name: string): string => `plan:${name}`;

/** Back: the workflow form has its place again; the plan open stays as it is (a call that runs goes on). A plan's offered
 *  preview is drawn in its row alone: leaving discards it (it cost nothing; the press makes it again). */
export function closePlanner(): void {
  const b = builders.workflows.get();
  if (b.at && b.pending.length) discardPreview("workflows");
  planner.update(() => ({ open: false }));
}

/** The head for a new plan at the picked depth, and this project's plans. */
export async function loadIndex(): Promise<void> {
  const seq = ++indexSeq;
  try {
    const got = await api.get<Index>("planner", { depth: planner.get().depth });
    if (seq === indexSeq) planner.update(() => ({ index: got }));
  } catch (e) {
    if (seq === indexSeq) planner.update(() => ({ error: errorOf(e) }));
  }
}

export function setDepth(depth: DepthId): void {
  planner.update(() => ({ depth }));
  void loadIndex();
}

export const setGoal = (goal: string) => planner.update(() => ({ goal }));

/** A pick saves itself (no Apply); the head is read again (its cost lines, its window), and the open plan's. */
export async function pickModel(ref: string): Promise<void> {
  planner.update(() => ({ busy: "model", error: "" }));
  try {
    if (ref) await api.post("settings/set", { key: "studio.planner.model", value: ref });
    else await api.post("settings/unset", { key: "studio.planner.model" });
    await loadIndex();
    const v = planner.get().view;
    if (v) await reload(v.name);
  } catch (e) {
    planner.update(() => ({ error: errorOf(e) }));
  } finally {
    planner.update(() => ({ busy: "" }));
  }
}

/** A view arrived: kept, its round's answers filled from `given` when it is a round the page has not shown yet or one
 *  that is no longer waiting for answers, and the next read planned while a call runs. */
function took(v: View, seq: number): void {
  if (seq !== viewSeq) return;
  const cur = planner.get().view;
  const fresh = !cur || cur.name !== v.name || cur.round?.n !== v.round?.n || v.state !== "answering" || cur.state !== "answering";
  planner.update(() => ({ view: v, ...(fresh ? { drafts: draftsOf(v.round) } : {}) }));
  if (cur && cur.name === v.name && (cur.state !== v.state || cur.round_n !== v.round_n)) void loadIndex(); // the list's row follows
  window.clearTimeout(timer);
  if (v.state === "asking") timer = window.setTimeout(() => void reload(v.name), POLL_MS);
}

async function reload(name: string): Promise<void> {
  const cur = planner.get().view;
  if (!cur || cur.name !== name) return;
  const seq = ++viewSeq;
  try {
    took(await api.get<View>(`planner/plan/${name}`), seq);
  } catch (e) {
    if (seq === viewSeq) planner.update(() => ({ error: errorOf(e) }));
  }
}

/** 3.6.0.29 P2: the open plan read again (after an Apply or an Undo of its workflow, its `setup` follows). */
export function rereadPlan(): Promise<void> {
  const v = planner.get().view;
  return v ? reload(v.name) : Promise.resolve();
}

/** A plan of the list opens (a click; nothing opens by itself). */
export async function openPlan(name: string): Promise<void> {
  planner.update(() => ({ busy: "open", error: "", view: null, drafts: {} }));
  const seq = ++viewSeq;
  try {
    took(await api.get<View>(`planner/plan/${name}`), seq);
  } catch (e) {
    planner.update(() => ({ error: errorOf(e) }));
  } finally {
    planner.update(() => ({ busy: "" }));
  }
}

/** New plan: the head for a new one, the goal box empty. */
export function newPlan(): void {
  window.clearTimeout(timer);
  viewSeq++; // a read still on its way no longer opens the old plan
  planner.update(() => ({ view: null, drafts: {}, goal: "", error: "" }));
  void loadIndex();
}

/** A refusal that carries the head (no model, the cap, the window) shows that head; its line is the error. */
function refused(e: unknown): void {
  const head = e instanceof ApiError ? (e.data.head as Head | undefined) : undefined;
  planner.update((s) => ({ error: errorOf(e), ...(head && s.index ? { index: { ...s.index, head } } : {}) }));
}

async function post(path: string, body: object, what: string): Promise<void> {
  planner.update(() => ({ busy: what, error: "" }));
  const seq = ++viewSeq;
  try {
    took(await api.post<View>(path, body), seq);
    void loadIndex();
  } catch (e) {
    refused(e);
  } finally {
    planner.update(() => ({ busy: "" }));
  }
}

/** Start: his press is the yes (no second gate); the first round's call starts at once. */
export function startPlan(): Promise<void> {
  const s = planner.get();
  return post("planner/start", { goal: s.goal.trim(), depth: s.depth }, "start");
}

export function setAnswer(id: string, g: Given): void {
  planner.update((s) => ({ drafts: withAnswer(s.drafts, id, g) }));
}

/** Send (every question answered) or Enough (what there is; the rest goes to the plan's open list). */
export function sendAnswers(enough: boolean): Promise<void> {
  const s = planner.get();
  const r = s.view?.round;
  if (!s.view || !r) return Promise.resolve();
  const body = s.view.state === "stopped" && enough ? { round: r.n, answers: [], enough: true } : bodyOf(r, s.drafts, enough);
  return post(`planner/plan/${s.view.name}/answer`, body, enough ? "enough" : "send");
}

export function askAgain(): Promise<void> {
  const v = planner.get().view;
  return v ? post(`planner/plan/${v.name}/again`, {}, "again") : Promise.resolve();
}

export function stopTurn(): Promise<void> {
  const v = planner.get().view;
  return v ? post(`planner/plan/${v.name}/stop`, {}, "stop") : Promise.resolve();
}

/** 3.6.0.30 P3: Review this plan (his press is the yes: two calls, their cost said in the row), and a ruling. */
export function startReview(): Promise<void> {
  const v = planner.get().view;
  return v ? post(`planner/plan/${v.name}/review`, {}, "review") : Promise.resolve();
}

export function ruleOn(id: string, accept: boolean): Promise<void> {
  const v = planner.get().view;
  return v ? post(`planner/plan/${v.name}/rule`, { id, accept }, "rule") : Promise.resolve();
}

/** The feed: a frame that names the open plan reads it again (nothing is pushed whole). */
export function wirePlanFeed(): void {
  if (wired) return;
  wired = true;
  onEvent("crew", (f) => {
    const got = (f.data as { plan?: { name?: string } } | null)?.plan;
    const v = planner.get().view;
    if (got?.name && v && got.name === v.name) void reload(v.name);
  });
}
