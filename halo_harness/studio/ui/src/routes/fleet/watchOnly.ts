// 3.6.0.25 G: an agent of a Claude Code session Halo only shows (kind `guest`), as every card draws it: its cost reads
// "not known" (Claude Code keeps its own count and Halo does not read it), and the card's controls are off with the
// watch-only line as their title. 3.6.0.26 H: a hand-out worker's row (agent kind `halo-worker`) is Halo's own: its
// numbers show and its Stop works (it stops that job); its other controls stay off. Pure: node runs it in the tests
// (tests/test_studio_prompt_words.py).
import { cost, short } from "../orchestra/format";
import { clientOf, guestLine, isGuest, NOT_KNOWN } from "../session/promptWords";

type Kinded = { kind?: string | null; title?: string | null } | null | undefined;

export const WORKER_LINE = "a hand-out takes Stop only: Halo runs it for this Claude Code session";
/** 3.6.0.34 C: a worker's line names the client it runs for (another MCP client's: `halo mcp serve`). */
const workerLine = (session: Kinded): string => {
  const c = clientOf(session);
  return !c || c === "Claude Code" ? WORKER_LINE : `a hand-out takes Stop only: Halo runs it for ${c}`;
};

/** A hand-out worker's row in a Claude Code session (guest/hand_out.py): Halo runs it. */
export const isWorker = (agent: Kinded): boolean => String(agent?.kind || "") === "halo-worker";

/** A hand-out worker's cost: it runs on the person's own local model (guest.hand_out is off or local in this release),
 *  so Halo's words for that (guest/hand_out.py COST, the packet's), never a made-up "$0.0000". */
export const WORKER_COST = "free (local)";

/** An agent's cost on a card: "not known" in a Claude Code session, "free (local)" for its hand-out worker, else its figure. */
export const agentCost = (session: Kinded, usd: number | null | undefined, agent?: Kinded): string =>
  !isGuest(session) ? cost(usd) : isWorker(agent) ? WORKER_COST : NOT_KNOWN;

/** Why a card's controls are off in a Claude Code session (their title), else undefined. */
export const watchWhy = (session: Kinded, agent?: Kinded): string | undefined =>
  !isGuest(session) ? undefined : isWorker(agent) ? workerLine(session) : guestLine(session);

/** Why a card's Stop is off: a worker's Stop works; every other agent of a Claude Code session is watch only. */
export const stopWhy = (session: Kinded, agent?: Kinded): string | undefined => (isWorker(agent) ? undefined : watchWhy(session));

/** The pinned stream's meta line: the agent's state, its cost (agentCost), its harness's name cut to 16. */
export const pipMeta = (session: Kinded, state: string | null | undefined, usd: number | null | undefined,
                        harness: string | null | undefined, agent?: Kinded): string =>
  `${state ?? ""} · ${agentCost(session, usd, agent)} · ${short(harness || "", 16)}`;
