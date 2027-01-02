// Each agent's own share of the session's spend, for Session's Cost panel
// (3.1.8.0 R6). An agent row's `cost_usd` is its own session meter's running
// total, and a sub-agent's spend is rolled into its parent's meter when it
// finishes (agent/subagent.py), so a parent's figure already holds every
// finished child's: its own share is its figure minus its finished
// children's, and a finished child is counted once, on its own row. The main
// agent's figure is the session's total (the terminal's), the higher of its
// row and the session row (whichever source moved last). The shares add up to
// the session's total plus what running sub-agents have spent so far (their
// spend joins the total when they finish).
// 3.3.3.1 "cost counts what it knows": the session's `cost_usd` is the priced
// part of the spend; `cost_complete === false` with the main agent's own model
// in `cost_unknown` means main's own calls had no price, so its line says
// "no price" (`unpricedMain`) instead of a $0.0000 that reads as free.
import type { AgentRow, SessionRow } from "../fleet/types";

const FINISHED = ["done", "failed", "stopped"];
const usd = (a: AgentRow) => Number(a.cost_usd) || 0;

/** An agent as the shares read it: an agent row, or a Live node (id, parent, state, cost). */
export type Spender = { id: string; parent?: string | null; state?: string | null; usd: number };
const ofRow = (a: AgentRow): Spender => ({ id: a.agent_id, parent: a.parent, state: a.state, usd: usd(a) });

/** id -> what that agent spent itself (never below zero); `total` = the session's figure (main's floor). */
export function sharesOf(agents: Spender[], total = 0): Map<string, number> {
  const out = new Map<string, number>();
  for (const a of agents) {
    const base = a.parent ? a.usd : Math.max(total, a.usd);
    const kids = agents.filter((k) => k.parent != null && k.parent === a.id && FINISHED.includes(String(k.state)));
    out.set(a.id, Math.max(0, Math.round((base - kids.reduce((s, k) => s + k.usd, 0)) * 1e6) / 1e6));
  }
  return out;
}

/** agent_id -> what that agent spent itself (never below zero). */
export function ownCosts(ss: SessionRow): Map<string, number> {
  return sharesOf((ss.agents || []).map(ofRow), Number(ss.cost_usd) || 0);
}

/** 3.6.0.11: what these agents spent, a finished one counted once (on its own row, never again in its parent's): the
 *  sum of their shares. Session's status line, Agents -> Live's head line and Live's sentence all read this. */
export function spentBy(agents: (AgentRow | Spender)[], total = 0): number {
  const xs = agents.map((a) => ("agent_id" in a ? ofRow(a as AgentRow) : (a as Spender)));
  return Math.round([...sharesOf(xs, total).values()].reduce((s, v) => s + v, 0) * 1e6) / 1e6;
}

/** A model ref without its route prefix (`dbx:databricks-glm-5-3` -> `databricks-glm-5-3`). */
export const bareModel = (m: string | null | undefined) => String(m || "").replace(/^[a-z]+:/, "");

/** True when the session is incomplete and `model` is one of the refs that answered with no price. */
export function isUnpriced(ss: SessionRow, model: string | null | undefined): boolean {
  if (ss.cost_complete !== false || !model) return false;
  const want = bareModel(model);
  return (ss.cost_unknown || []).some((m) => bareModel(m) === want);
}

/** The main agent's id when its own calls had no price (and it spent nothing priced itself), else null. */
export function unpricedMain(ss: SessionRow, own: Map<string, number>): string | null {
  const main = (ss.agents || []).find((a) => !a.parent);
  if (!main || !isUnpriced(ss, main.model || ss.model)) return null;
  return (own.get(main.agent_id) || 0) > 0 ? null : main.agent_id;
}

// 3.3.17.0 R2: Copilot (`cp:work`, the `copilot_ask` tool) is billed by the tenant, never per token: its part of an
// incomplete cost says that reason instead of "reports no price" (providers/copilot_cost.py REASON).
export const COPILOT_REASON = "Copilot: billed by your tenant (credits or licence)";
// 3.6.0.51: a ChatGPT plan's model (`chatgpt:`) counts toward the plan's allowance (providers/chatgpt_cost.py REASON).
export const CHATGPT_REASON = "ChatGPT plan: counts toward your plan's allowance";
const isCp = (m: string | null | undefined) => /^cp:/.test(String(m || ""));
const isPlan = (m: string | null | undefined) => /^chatgpt:/.test(String(m || ""));
const isCopilot = (m: string | null | undefined) => isCp(m) || isPlan(m); // billed elsewhere, never per token here

/** The Copilot and ChatGPT plan reasons when the session's incomplete cost includes such a part, else "". */
export function copilotLine(ss: SessionRow): string {
  if (ss.cost_complete !== false) return "";
  const u = ss.cost_unknown || [];
  return [u.some(isCp) ? COPILOT_REASON : "", u.some(isPlan) ? CHATGPT_REASON : ""].filter(Boolean).join("; ");
}

/** "main's model databricks-glm-5-3 reports no price: ..." for the ticker's title, or "" when complete. */
export function partialTitle(ss: SessionRow): string {
  if (ss.cost_complete !== false) return "";
  const main = bareModel(((ss.agents || []).find((a) => !a.parent) || {}).model || ss.model);
  const cp = copilotLine(ss);
  const unknown = (ss.cost_unknown || []).filter((m) => !isCopilot(m)).map(bareModel);
  if (cp && !unknown.length) return `${cp}: this is what the priced agents spent`;
  const others = unknown.filter((m) => m !== main);
  const who = [unknown.includes(main) ? `main's model ${main}` : "", others.join(", ")].filter(Boolean).join(" and ") || "a model";
  return `${who} ${who.includes(" and ") || others.length > 1 ? "report" : "reports"} no price${cp ? `; ${cp}` : ""}: this is what the priced agents spent`;
}
