// A run's end said in three things apart (3.6.0.32 R, the owner's priority 1; crew/run_truth.py is the same words in
// Python): how its execution ended (never the bare word "done": it reads "ran to its end"), whether the task was done
// (met / not met / not known / no check) and how that is known (self-reported / none), with the facts read from each
// agent's own record (the commands that ran, the calls that were refused). Pure, so tests/test_run_flow_ui.py runs it
// in node. FlowTry.tsx draws a Try it run with it.

export type Refused = { round: number; agent: string; tool: string; why: string; kind: "recovered" | "blocking"; n?: number };
export type StepTruth = { state: string; outcome?: string; verification?: string; commands?: number; consented?: number;
                          refused?: Refused[]; unchecked?: { agent?: string; answer?: string; refused?: number } };
export type RunTruth = { state: string; flow_state?: string; success?: boolean; outcome?: string; verification?: string;
                         words?: string };

const LIFE: Record<string, string> = {
  done: "ran to its end", failed: "failed", capped: "stopped at a cap", stopped: "stopped by you", skipped: "skipped",
  running: "running", waiting: "waiting", stopping: "stopping", "not run": "not run",
};

/** A step's lifecycle in words. */
export const stepState = (state: string): string => LIFE[state] || state;

const refusedWords = (rows: Refused[]): string => {
  const b = rows.filter((d) => d.kind === "blocking").length;
  return `refused: ${rows.length} (${b} blocking, ${rows.length - b} recovered)`;
};

/** The step's task, facts and refused words, as the receipt's step line says them; "" before the step settled. */
export function truthLine(s: StepTruth): string {
  if (!s.outcome) return "";
  let task = `task: ${s.outcome}` + (s.outcome === "met" || s.outcome === "not met" ? `, ${s.verification}` : "");
  if (s.unchecked) { // 3.6.0.33 O1: its check could not run (run_truth.py step_bits, the same words)
    const n = Number(s.unchecked.refused) || 0;
    task += `, ${s.verification || "none"} (its check could not run: ${n} command${n === 1 ? "" : "s"} refused)`;
  }
  let ran = `commands that ran: ${s.commands || 0}`;
  if (s.consented) ran += ` (${s.consented} under consent)`;
  return [task, ran, ...(s.refused?.length ? [refusedWords(s.refused)] : [])].join(" · ");
}

/** One line per refused call, blocking first (the receipt's own words). */
export const refusedLines = (s: StepTruth): string[] =>
  [...(s.refused || [])].sort((a, b) => Number(a.kind !== "blocking") - Number(b.kind !== "blocking"))
    .map((d) => `refused (${d.kind}): round ${d.round}, ${d.agent}, ${d.tool}: ${d.why}`);

/** The head of a finished run: a success, or what it was instead -- never a green "done" for one that is not. */
export function runWord(r: RunTruth): string {
  if (r.words && r.state !== "running") return r.words; // 3.6.0.33 O2: the end frame's own words, as the receipt says them
  if (r.state === "done") return "ran to its end · a success";
  if (r.state === "failed" && r.flow_state === "done") return "ran to its end · not a success";
  return LIFE[r.state] || r.state;
}

