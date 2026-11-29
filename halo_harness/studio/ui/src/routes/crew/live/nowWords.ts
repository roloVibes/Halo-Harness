// What an agent does now, in one line (3.6.0.17 N1: moved here from nodeBits.ts, which re-exports it, so node can load
// it without React): the Agent panel's glance and the pinned agent's panel read it. A running tool is named by the ONE
// rule a box's NOW uses (truthToolWords.ts toolWords): "Bash ls -la", an MCP tool without its raw JSON arguments.
// 3.6.0.33 O2: a workflow run's node that ended says the run's end words (crew/run_truth.py end_words, its `square.end`),
// never its row state's word: "failed" is never said of a run that ran to its end.
import type { AgentRow } from "../../fleet/types";
import { toolWords } from "../map/truthToolWords";

const ENDED = ["done", "failed", "stopped"];

/** A workflow run's end words once its node ended ("" for any other row): the words every surface of its end shows. */
export const endWords = (a: Pick<AgentRow, "state" | "square">): string =>
  ENDED.includes(String(a.state || "")) ? String(a.square?.end || "") : "";

/** The drawer's head for a clicked box (map/BoxHead.tsx, 3.6.0.33 R-S5): a workflow run's node that ended says the
 * run's end words; any other agent its state word (paused, `waiting`'s word, its state, else "not started"). */
export function headState(a: { state?: string; row: Pick<AgentRow, "state" | "square"> }, waiting: string): string {
  return endWords(a.row) || (a.state === "paused" ? "paused" : a.state === "waiting" ? waiting : a.state || "not started");
}

/** One line: what the agent does now (waits on you, paused, queued, its tool, how it ended, else its task). */
export function nowText(a: AgentRow): string {
  if (a.state === "waiting") return "waits on you";
  if (a.state === "paused") return "paused: holds at its next step";
  if (a.state === "queued") return "queued";
  if (a.current) return toolWords(a.current);
  if (endWords(a)) return endWords(a);
  if (a.state === "done" || a.state === "failed" || a.state === "stopped") return `${a.state}${a.last_text ? ": " + a.last_text : ""}`;
  return a.task || "";
}
