// What an agent does now, in one line (3.6.0.17 N1: moved here from nodeBits.ts, which re-exports it, so node can load
// it without React): the Agent panel's glance and the pinned agent's panel read it. A running tool is named by the ONE
// rule a box's NOW uses (truthToolWords.ts toolWords): "Bash ls -la", an MCP tool without its raw JSON arguments.
// 3.6.0.33 O2: a workflow run's node that ended says the run's end words (crew/run_truth.py end_words, its `square.end`),
// never its row state's word: "failed" is never said of a run that ran to its end. 3.6.0.40: nor does it mark such a
// run failed (markState): its glyph, colour, pill and ring follow how the run ended, never the row's state.
import type { AgentRow } from "../../fleet/types";
import { toolWords } from "../map/truthToolWords";

const ENDED = ["done", "failed", "stopped"];
/** The fields of a row the end words read (an AgentRow, an overlay's or a group's row). */
type Ended = { state?: string | null; square?: { end?: string; life?: string; success?: boolean; hold?: string; assessment?: string } | null };

/** A workflow run's end words once its node ended ("" for any other row): the words every surface of its end shows. */
export const endWords = (a: Ended): string =>
  ENDED.includes(String(a.state || "")) ? String(a.square?.end || "") : "";

/** 3.6.0.44: the receipt's line that names a check's answer an assessment, once the run's node ended ("" for any
 *  other row, and for a run with no such line due): the Feed draws it under the run's end line (liveTree.ts) and the
 *  box's drawer under its head (map/BoxHead.tsx). A run from Run it showed the receipt's first line only. */
export const endAssessment = (a: Ended): string => (endWords(a) ? String(a.square?.assessment || "") : "");

/** 3.6.0.33 S5: how the run ended, the first of its end words ("ran to its end"), for a slot of a word or two (the Agent
 *  panel's pill and its glance's kicker), else "". */
export const endHow = (a: Ended): string => howOf(endWords(a));
/** How a run ended, from its end words: their first part ("ran to its end"; a run's member's short form, R2-S4). */
export const howOf = (words: string): string => words.split(" · ")[0];

/** 3.6.0.37 P11: a workflow run held before a step (crew/runner_hold.py on_row: its row paused, the words in
 *  `square.hold`): "waiting for you before step 2 (Check it)", else "". */
export const holdWords = (a: Ended): string => (a.state === "paused" ? String(a.square?.hold || "") : "");
/** A run's node in its own words: how it ended, else what it waits for (P11), else "". */
export const nodeWords = (a: Ended): string => endWords(a) || holdWords(a);

/** 3.6.0.33 S3: the run's lifecycle (`square.life`: done, failed, capped, stopped) once its node ended, else "": a
 *  member's NOW follows it (map/nowLine.ts), never the row's state. */
export const endLife = (a: Ended): string => (endWords(a) ? String(a.square?.life || "") : "");

/** 3.6.0.40: a run's ended node is marked the way a plain agent that ended the same way is marked: done for a success,
 *  `ended` (a calm □) for a run that ran to its end without one, `stopped` (by you or at a cap), `failed` only for a
 *  run that failed. Its row's state stays `failed` for every end that is not a success (crew/runner_session.py), so a
 *  mark read from the row drew a red ✕ beside words that said "ran to its end". */
export type EndMark = "done" | "ended" | "stopped" | "failed";
export const lifeMark = (life: string, success: boolean): EndMark =>
  life === "failed" ? "failed" : life === "stopped" || life === "capped" ? "stopped" : success ? "done" : "ended";
/** A run's ended node's mark, from `square.life` and `square.success`; "" for any other row and for a run under way. */
export const runMark = (a: Ended): EndMark | "" =>
  (endWords(a) ? lifeMark(String(a.square?.life || ""), !!a.square?.success) : "");
/** The state a surface marks a row with: a run's ended node's mark, else the row's own state. */
export const markState = (a: Ended): string => runMark(a) || String(a.state || "");
/** The Agent panel's pill for a mark: a row's state mapped as it always was; `ended` takes the plain pill ("none"). */
export const badgeOf = (st: string): string =>
  st === "running" ? "running" : st === "done" ? "finished" : st === "failed" || st === "stopped" ? "stopped"
    : st === "waiting" || st === "paused" ? "interrupted" : "none";

/** 3.6.0.33 S4: Dismiss's title on the drawer's head: a run's node names the run's end words, any other agent "failed". */
export const dismissTitle = (name: string, row: Ended): string =>
  `Seen: ${name}${endWords(row) ? `: ${endWords(row)}` : " failed"}; this hides it here`;

/** The drawer's head for a clicked box (map/BoxHead.tsx, 3.6.0.33 R-S5): a workflow run's node that ended says the
 * run's end words; any other agent its state word (paused, `waiting`'s word, its state, else "not started"). */
export function headState(a: { state?: string; row: Ended }, waiting: string): string {
  return nodeWords(a.row) || (a.state === "paused" ? "paused" : a.state === "waiting" ? waiting : a.state || "not started");
}

/** One line: what the agent does now (waits on you, paused, queued, its tool, how it ended, else its task). */
export function nowText(a: AgentRow): string {
  if (holdWords(a)) return holdWords(a); // P11: a run held before a step says so, never "paused"
  if (a.state === "waiting") return "waits on you";
  if (a.state === "paused") return "paused: holds at its next step";
  if (a.state === "queued") return "queued";
  if (a.current) return toolWords(a.current);
  if (endWords(a)) return endWords(a);
  if (a.state === "done" || a.state === "failed" || a.state === "stopped") return `${a.state}${a.last_text ? ": " + a.last_text : ""}`;
  return a.task || "";
}
