// Setup's Map step, its workflows (3.6.0.36 D point 1, the owner's "init doesnt show all of the available workflows"):
// the words of the read-only list under the maps -- pure, so tests/test_auto_name_ui.py runs it in node. The rows are
// studio/setup_state.team_block's `workflows`, the rows `halo workflows list` prints (crew_cli_parts.list_rows: one
// source, so the two lists cannot disagree). Nothing is picked or written from this list.

/** One workflow: its name, where it comes from (crew/store.scope_words: "ships with Halo", "yours", "project",
 *  "pack"), what it is for (whole), and `shadowed` when an earlier row has the same name. */
export type FlowRow = { name: string; where: string; for: string; shadowed: boolean };

/** The list's head with its count. */
export const flowsHead = (rows: readonly FlowRow[]): string => `Workflows (${rows.length})`;

/** The one line under the head: where a workflow is run from (routes/crew/flows/runWords.ts RUN_IT; workflows_cli.py). */
export const FLOWS_LINE = "You run a workflow from Agents -> 2 · Workflows (Run it), or with halo workflows run <name> <request>.";

/** A row's chip: where it comes from, as `halo workflows list` marks a shadowed name. */
export const flowWhere = (r: FlowRow): string => (r.shadowed ? `${r.where} (shadowed)` : r.where);

/** What the list draws, row by row: the name, the chip, the `for` whole (never cut). */
export const flowLines = (rows: readonly FlowRow[]): { name: string; chip: string; text: string }[] =>
  rows.map((r) => ({ name: r.name, chip: flowWhere(r), text: r.for }));
