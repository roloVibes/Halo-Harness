// A finished plan's objections (3.6.0.30 P3): what a key does while the focus is in the list, and where the focus goes
// next. Pure: node runs it (tests/test_builder_flows.py).
import type { Objection } from "./planTypes";

export type ReviewAct = { kind: "accept" | "reject" | "next" | "prev" } | { kind: "swallow" } | null;

/** A rules, R rejects, Up / Down move between the objections; any other plain letter or digit is swallowed so no tab
 *  key of Agents fires from inside the list; a key with Ctrl, Alt or Meta is left alone. */
export function reviewKey(key: string, mods: { ctrl: boolean; meta: boolean; alt: boolean }): ReviewAct {
  if (mods.ctrl || mods.meta || mods.alt) return null;
  if (key === "a" || key === "A") return { kind: "accept" };
  if (key === "r" || key === "R") return { kind: "reject" };
  if (key === "ArrowDown") return { kind: "next" };
  if (key === "ArrowUp") return { kind: "prev" };
  if (key.length === 1 && /[\p{L}\p{N}]/u.test(key)) return { kind: "swallow" };
  return null;
}

/** After a ruling at `i`: the next objection still waiting (after it, then from the top), else `i` itself. */
export function nextWaiting(obs: Objection[], i: number): number {
  for (let k = 1; k <= obs.length; k++) {
    const j = (i + k) % obs.length;
    if (!obs[j].ruled) return j;
  }
  return i;
}

/** The review button's word: the first review, or "Review again (2 of 3)" while reviews are left. */
export const reviewWord = (r: { n: number; max: number }, first: string, again: (n: number, max: number) => string): string =>
  r.n ? again(r.n + 1, r.max) : first;
