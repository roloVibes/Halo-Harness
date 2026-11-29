// From a finished plan to a workflow (3.6.0.29 P2): under a finished plan's line in the talk column. Not made yet: one
// button and one sentence (what it makes; it costs nothing and writes nothing until Apply). The press draws the
// builder's OWN preview (Builder.tsx `Preview`, its ticks, Apply, Discard) and, after Apply, its receipt with Undo here,
// in the planner's column, and not in the dock under it meanwhile (builderStore `at`). Made: Run it (the page's one Run
// it form, the task filled; nothing runs until Run is pressed there) and Open its form. The row's buttons come first
// and sit at its top in its kept room, so nothing moves when the preview, the receipt or a reread view lands
// (tests/helpers/studio_planner.py `setup`).
import { useEffect, useRef } from "react";
import { Button } from "../../../lib/ui";
import { Preview, Receipt } from "../Builder";
import { useBuilder } from "../builderStore";
import { RunItForm } from "../flows/RunFlow";
import { RUN_IT } from "../flows/runWords";
import { useRunForm, keyOf } from "../flows/runFlowStore";
import * as T from "./plannerWords";
import { makeSetup, openPlanFlow, runPlan } from "./setupStore";
import { placeOf, rereadPlan, usePlanner } from "./planStore";
import type { View } from "./planTypes";

export function PlanSetup({ v }: { v: View }) {
  const here = placeOf(v.name); // this plan's own place: another plan's preview or receipt is never drawn here
  const waiting = useBuilder((s) => s.at === here && s.pending.length > 0, "workflows");
  const receipt = useBuilder((s) => (s.receipt?.at === here ? s.receipt.undo : ""), "workflows");
  const busy = usePlanner((s) => s.busy);
  const wf = v.setup?.workflow || "";
  const running = useRunForm((s) => s.at === keyOf(here, wf) && !s.sid);
  const seen = useRef("");
  useEffect(() => { // an Apply here (a receipt came) or its Undo (it went): the plan's `made` follows
    if (receipt !== seen.current) void rereadPlan();
    seen.current = receipt;
  }, [receipt]);
  // a finished plan that cannot become a workflow (no task; kept in Halo's home) says why, in the server's words: no button
  if (!v.setup) return null;
  if (v.setup.why) return <div className="cw-line pl-setup-why" data-testid="plan-setup-why">{v.setup.why}</div>;
  const made = v.setup.made;
  return (
    <div className="pl-setup" data-testid="plan-setup" data-made={made ? "1" : "0"} data-workflow={wf}>
      <div className="pl-setup-row" data-testid="plan-setup-row">
        {made ? (
          <>
            <Button variant="primary" disabled={running} onClick={() => void runPlan(v)} data-testid="plan-run">{RUN_IT}</Button>
            <Button onClick={() => void openPlanFlow(wf)} data-testid="plan-open-flow">{T.OPEN_FLOW}</Button>
            <span className="cw-line pl-setup-line" data-testid="plan-setup-line">{T.madeLine(wf)}</span>
          </>
        ) : (
          <>
            <Button variant="primary" disabled={!!busy || waiting} onClick={() => void makeSetup(v.name)} data-testid="plan-setup-btn">{T.SETUP}</Button>
            <span className="cw-line pl-setup-line" data-testid="plan-setup-line">{T.setupLine(v.setup.review !== false)}</span>
          </>
        )}
      </div>
      {made && v.setup.note && <div className="cw-line" data-tone="warn" data-testid="plan-setup-note">{v.setup.note}</div>}
      <Preview tab="workflows" at={here} />
      <Receipt tab="workflows" at={here} />
      {made && <RunItForm name={wf} where={here} />}
    </div>
  );
}
