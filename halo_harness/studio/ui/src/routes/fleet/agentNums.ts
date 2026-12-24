// 3.6.0.41 (the gate on v3.6.0.40, conditions 1c and 9b: Session never drew a hand-out worker's turns and tokens): an
// agent's own numbers in words, EXACT with en-US grouping ("2,593", never tok()'s "2.6k"), for its lane in the Timeline
// and a hand-out worker's line in Session -> Cost. A worker's (agent kind `halo-worker`) are halo_job's: its turns and
// its tokens in and out, one meaning each (its row takes them from the same counts: guest/hand_out.py Job.counts;
// docs/GUEST.md "The numbers"). Every other agent's count is its model calls ("calls", as its Cost line says it). Only
// what the row carries is said, and nothing for a row whose numbers Halo does not count: an agent of a Claude Code (or
// another MCP client's) session that is not a worker, a Bash job or a workflow square's node (workflows/receipts.py
// node: a run, not a model; their 0 is the row's start value, not a count).
// Pure: node runs it in the tests (tests/test_studio_worker_numbers.py).
import { isGuest } from "../session/promptWords";
import { isWorker } from "./watchOnly";

type Row = { kind?: string | null; turns?: number | null; tokens_in?: number | null; tokens_out?: number | null };
type Sess = { kind?: string | null } | null | undefined;
/** Each part's words, "" when the row does not carry that number. */
export type Nums = { turns: string; tin: string; tout: string };

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const UNCOUNTED = ["job", "square"]; // a Bash job's row, a workflow square's node: no model call of their own

/** 2593 -> "2,593": the whole number grouped by threes (en-US), never cut to k or M. */
export const exact = (v: number): string => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");

/** The numbers the row carries ("2 turns", "2,593 in", "136 out"); null when it carries none or Halo does not count them. */
export function numsOf(s: Sess, a: Row | null | undefined): Nums | null {
  if (!a || (isGuest(s) && !isWorker(a)) || UNCOUNTED.includes(String(a.kind || ""))) return null;
  const t = num(a.turns), i = num(a.tokens_in), o = num(a.tokens_out);
  if (t == null && i == null && o == null) return null;
  const unit = isWorker(a) ? "turn" : "call";
  return { turns: t == null ? "" : `${exact(t)} ${unit}${t === 1 ? "" : "s"}`, tin: i == null ? "" : `${exact(i)} in`,
           tout: o == null ? "" : `${exact(o)} out` };
}

/** One line: "2 turns · 2,593 in · 136 out" (the parts it has); "" for none. */
export const numsLine = (n: Nums | null): string => (n ? [n.turns, n.tin, n.tout].filter(Boolean).join(" · ") : "");
