// Plan a project (3.6.0.28 P1, rulings 3 and 4 shown): the facts before any call -- the head's lines in the server's
// order (the model or "pick a model", what this plan spent, what the next round costs, the cap, the depth, where the
// files go and that git does not see them, that the talk stays in Halo's home, that the planner has not read the project,
// and for a local model what is loaded and the window, and how many rounds it holds) -- and the planner's model, picked
// from his models (the shared picker; a pick saves itself). For a new plan: what he wants to build, the depth, Start.
// Once a plan is open its head is ONE line (HeadFold) and the picker is gone: a plan keeps the model it was started with.
import { Button, TextBox } from "../../../lib/ui";
import { ModelSelect } from "../../shared/ModelSelect";
import * as T from "./plannerWords";
import { pickModel, setDepth, setGoal, startPlan, usePlanner } from "./planStore";
import type { DepthId, Head } from "./planTypes";

const DEPTHS: DepthId[] = ["quick", "standard", "deep"];

export function HeadLines({ head }: { head: Head }) {
  return (
    <ul className="pl-head" data-testid="plan-head" data-picked={head.picked || undefined} data-local={head.local || undefined}>
      {head.lines.map((l) => (
        <li key={l.key} className="pl-head-line" data-testid="plan-head-line" data-key={l.key}>{l.text}</li>
      ))}
    </ul>
  );
}

/** An open plan's head: one line, and under it on a click every fact (a new plan shows them all: HeadLines). */
export function HeadFold({ head }: { head: Head }) {
  return (
    <details className="pl-fold" data-testid="plan-head-fold">
      <summary className="pl-fold-line" data-testid="plan-head-brief" title={T.HEAD_MORE}>{T.headBrief(head.lines)}</summary>
      <HeadLines head={head} />
    </details>
  );
}

export function ModelRow({ head }: { head: Head }) {
  const busy = usePlanner((s) => s.busy === "model");
  return (
    <div className="pl-model" data-testid="plan-model">
      <ModelSelect label={T.MODEL} value={head.model} onPick={(ref) => void pickModel(ref)} testid="plan-model-field" busy={busy}
                   compact noTest tid="plan-model" />
    </div>
  );
}

/** A new plan: the goal box (three lines at least, growing), the depth, Start (not pressable before a model is picked). */
export function NewPlan({ head }: { head: Head }) {
  const goal = usePlanner((s) => s.goal);
  const depth = usePlanner((s) => s.depth);
  const busy = usePlanner((s) => s.busy);
  const can = head.picked && !!goal.trim() && goal.trim().length <= 2000 && !busy;
  return (
    <div className="pl-new" data-testid="plan-new">
      <label className="cw-label" htmlFor="plan-goal">{T.GOAL}</label>
      <TextBox id="plan-goal" value={goal} placeholder={T.GOAL_HINT} maxLength={2000} data-testid="plan-goal" maxRows={8}
               onChange={(e) => setGoal(e.target.value)}
               onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && can) { e.preventDefault(); void startPlan(); } }} />
      <div className="cw-row pl-depths" role="radiogroup" aria-label={T.DEPTH}>
        <span className="cw-label pl-inline-label">{T.DEPTH}</span>
        {DEPTHS.map((d) => (
          <Button key={d} size="sm" role="radio" aria-checked={depth === d} variant={depth === d ? "primary" : "default"}
                  onClick={() => setDepth(d)} data-testid="plan-depth" data-id={d}>{T.DEPTH_BUTTON[d]}</Button>
        ))}
        <span className="pl-gap" />
        <Button variant="primary" disabled={!can} onClick={() => void startPlan()} data-testid="plan-start"
                title={head.picked ? "Starts the first round's call at once: the lines above say what it costs" : head.lines[0]?.text}>
          {T.START}
        </Button>
      </div>
    </div>
  );
}
