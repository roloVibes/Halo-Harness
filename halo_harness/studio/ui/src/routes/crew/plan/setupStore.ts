// From a finished plan to a workflow (3.6.0.29 P2; crew/plan_setup.py; setupStore.ts: PlanSetup.tsx and a planSetup.ts would
// be one file on Windows and macOS): the press asks POST planner/plan/<name>/setup
// for the builder's own rows (nothing is called, nothing written), held on the server for the Workflows tab's builder
// conversation, and hands them to that tab's builder store to draw HERE (`placeOf(name)`: that plan's own row), not in
// the dock (a preview the dock holds is never dropped for it: the press says so instead): its ticks, Apply
// (POST builder/apply) and the receipt's Undo (POST builder/undo) are the builder's own. Run it opens the one Run it
// form of the page (runFlowStore) for the made workflow, the task filled; nothing runs until Run is pressed there.
import { api } from "../../../lib/api";
import { builders, offer } from "../builderStore";
import { openFlow } from "../flows/flowStore";
import { openRun, setRunText } from "../flows/runFlowStore";
import type { Change } from "../types";
import { closePlanner, placeOf, planner } from "./planStore";
import { SETUP_BUSY, SETUP_HELD, runTask } from "./plannerWords";
import type { View } from "./planTypes";

const errorOf = (e: unknown) => (e instanceof Error ? e.message : String(e));

export async function makeSetup(name: string): Promise<void> {
  const b = builders.workflows.get();
  if (b.sending) { // the box's request is on its way: its reply owns the preview (the server holds ONE per conversation)
    planner.update(() => ({ error: SETUP_BUSY }));
    return;
  }
  if (b.pending.length && !b.at) { // the box's own preview (a reply he may have paid for) is never dropped for this one
    planner.update(() => ({ error: SETUP_HELD }));
    return;
  }
  planner.update(() => ({ busy: "setup", error: "" }));
  try {
    const r = await api.post<{ changes: Change[]; line: string; workflow: string }>(`planner/plan/${name}/setup`,
      { conversation_id: builders.workflows.get().cid });
    if (builders.workflows.get().sending) planner.update(() => ({ error: SETUP_BUSY })); // a request of the box went out meanwhile
    else offer("workflows", r.changes || [], r.line || "", placeOf(name));
  } catch (e) {
    planner.update(() => ({ error: errorOf(e) }));
  } finally {
    planner.update(() => ({ busy: "" }));
  }
}

/** Run it: the form opens under the plan's row, the task filled (build the plan, its goal). */
export async function runPlan(v: View): Promise<void> {
  await openRun(placeOf(v.name), v.setup.workflow);
  setRunText(runTask(v.name, v.goal));
}

/** The workflow's form: the planner hands the main place back and the made workflow opens in it. */
export async function openPlanFlow(wf: string): Promise<void> {
  closePlanner();
  await openFlow(wf);
}
