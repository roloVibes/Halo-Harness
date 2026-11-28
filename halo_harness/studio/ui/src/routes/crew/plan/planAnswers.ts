// Plan a project (3.6.0.28 P1): a round's answers and its keys, pure (node runs it: tests/test_builder_flows.py). A
// question takes ONE answer: an option (its index), his own words, or "you decide". The body sent is the contract's
// `{round, answers, enough}`; Send waits until each question has one, Enough sends what there is.
import type { Given, Question, Round } from "./planTypes";

export const WORDS_MAX = 1000;
export type Drafts = Record<string, Given>;

/** One answer kept, or null when it is not one (no pick in range, words empty or too long, no decide). */
export function cleanGiven(q: Question, g: Given | undefined): Given | null {
  if (!g) return null;
  if (g.decide) return { decide: true };
  if (typeof g.pick === "number") return g.pick >= 0 && g.pick < q.options.length && Number.isInteger(g.pick) ? { pick: g.pick } : null;
  const w = (g.words || "").trim();
  return w && w.length <= WORDS_MAX ? { words: w } : null;
}

/** Enough finishes a plan from what is known: offered once a round has been asked, while it waits for answers or its
 *  turn stopped. A plan stopped before any round came has nothing to finish from: Ask again is its way on. */
export const canEnough = (v: { state: string; round: unknown }): boolean =>
  (v.state === "answering" || v.state === "stopped") && !!v.round;

/** The ids of the questions with no answer yet. */
export const missing = (round: Round, drafts: Drafts): string[] =>
  round.questions.filter((q) => !cleanGiven(q, drafts[q.id])).map((q) => q.id);

/** The answer POST's body: every answered question, in the round's order. */
export function bodyOf(round: Round, drafts: Drafts, enough: boolean): { round: number; answers: ({ id: string } & Given)[]; enough: boolean } {
  const answers: ({ id: string } & Given)[] = [];
  for (const q of round.questions) {
    const g = cleanGiven(q, drafts[q.id]);
    if (g) answers.push({ id: q.id, ...g });
  }
  return { round: round.n, answers, enough };
}

/** What the page fills in from the round's `given` (the answers already sent: a stopped turn, a restart). */
export function draftsOf(round: Round | null): Drafts {
  const out: Drafts = {};
  for (const [id, g] of Object.entries(round?.given || {})) out[id] = { ...g };
  return out;
}

/** A new answer for one question replaces its old one (a pick clears typed words and the other way round). */
export function withAnswer(drafts: Drafts, id: string, g: Given): Drafts {
  const next = { ...drafts };
  if (!g.decide && g.pick === undefined && !(g.words || "")) delete next[id];
  else next[id] = g;
  return next;
}

export type KeyAction = { kind: "pick"; i: number } | { kind: "decide" } | { kind: "words" } | { kind: "next" } | { kind: "prev" }
  | { kind: "send" } | { kind: "leave" } | null;
type Mods = { ctrl?: boolean; meta?: boolean; alt?: boolean; shift?: boolean };

/** A key pressed in the round. `typing`: the focus is in a question's own-words box (then only Ctrl+Enter, which sends,
 *  and Escape, which goes back to the question's options, are the round's). `options`: how many the question has. */
export function keyAction(key: string, mods: Mods, options: number, typing: boolean): KeyAction {
  const cmd = !!(mods.ctrl || mods.meta);
  if (key === "Enter" && cmd) return { kind: "send" };
  if (typing) return key === "Escape" ? { kind: "leave" } : null;
  if (cmd || mods.alt) return null;
  if (/^[1-9]$/.test(key)) {
    const i = Number(key) - 1;
    return i < options ? { kind: "pick", i } : null;
  }
  const k = key.length === 1 ? key.toLowerCase() : key;
  if (k === "d") return { kind: "decide" };
  if (k === "o") return { kind: "words" };
  if (k === "ArrowDown" || k === "j") return { kind: "next" };
  if (k === "ArrowUp" || k === "k") return { kind: "prev" };
  return null;
}

/** Where the focus goes after an answer: the next question with no answer, else the next one, else Send (-1). */
export function nextOf(round: Round, drafts: Drafts, from: number): number {
  const qs = round.questions;
  for (let i = from + 1; i < qs.length; i++) if (!cleanGiven(qs[i], drafts[qs[i].id])) return i;
  for (let i = 0; i < from; i++) if (!cleanGiven(qs[i], drafts[qs[i].id])) return i;
  return -1;
}
