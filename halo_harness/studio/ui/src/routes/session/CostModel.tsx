// session-cost-model-row (3.6.0.33 M, "the model you pick is the model you get"; the owner, 2026-11-14: switch a
// session's model and SEE what he switches to and what the switch costs him). Session's Cost drawer: the model now,
// what it is (the card's own words), the session's window and the row's price in / out (a local model: no API cost),
// and beside it THE model picker. Resting the pointer on a row for 400 ms (shared/picker/rest.ts) asks, once per model,
// GET crew/agent-model/preview (the session's own dry `model`: nothing moves) and its slot under the list says what the
// switch would change: the new window and whether this conversation fits or is compacted, what is converted, the load
// of a local model, the price next to today's. A pick switches at once through main's own pick (POST crew/agent-model,
// the Live card's door; no Apply) and its line says what it did; the line's room is there from the first draw.
import { useEffect, useRef, useState } from "react";
import { api, ApiError, call } from "../../lib/api";
import { shortModel } from "../../lib/modelName";
import { useCatalog } from "../shared/catalog";
import { ModelSelect } from "../shared/ModelSelect";
import { priceOf } from "../shared/picker/PickerParts";
import type { ModelRow } from "../crew/models/types";
import type { SessionRow } from "../fleet/types";
import { tok } from "./CostParts";

type Report = { line?: string; after_line?: string; error?: string; /** 409: main was in a turn; a rest asks again */ again?: boolean };

export const NO_API_COST = "local: no API cost";
/** The row's own price facts in words: per million tokens in / out; a local model has no API cost (no new word list). */
function priceWords(m?: ModelRow): string {
  if (!m) return "price not known";
  if (m.local) return NO_API_COST;
  if (m.price_note) return m.price_note;
  if (m.price_in === null && m.price_out === null) return m.price && m.price !== "?" ? m.price : "price not known";
  return `${priceOf(m)} in / out per M`;
}
const mainOf = (ss: SessionRow) =>
  (ss.agents || []).find((a) => a.agent_id === "main" || (!a.parent && String(a.kind || "") === "main"))?.agent_id || "main";
const said = (e: unknown) =>
  (e instanceof ApiError && typeof e.data?.line === "string" ? e.data.line : e instanceof Error ? e.message : String(e));

/** The preview slot's words for `ref`: what the session answered, or why not yet. */
function Rested({ r, row, now }: { r?: Report | "reading"; row?: ModelRow; now?: ModelRow }) {
  if (!r) return <span className="muted">rest the pointer on a model: what switching to it changes shows here</span>;
  if (r === "reading") return <span className="muted">reading what the switch would change...</span>;
  if (r.error) return <span data-testid="session-model-preview-error">{r.error}</span>;
  return (
    <span data-testid="session-model-preview">
      <span className="sco-rest-line">{r.line}</span>
      <span className="sco-rest-line">{r.after_line}</span>
      <span className="sco-rest-line">price: {priceWords(row)} · now: {priceWords(now)}</span>
    </span>
  );
}

export function CostModel({ ss }: { ss: SessionRow }) {
  const { models } = useCatalog();
  const model = ss.model || "";
  const row = models.find((m) => m.ref === model);
  const [answers, setAnswers] = useState<Record<string, Report | "reading">>({});
  const [line, setLine] = useState("");
  const [busy, setBusy] = useState(false);
  const live = useRef<AbortController[]>([]);
  useEffect(() => () => live.current.forEach((c) => c.abort()), []); // the drawer went: every request is dropped
  // kept per model, for this session on this model at this many turns (a new turn or a switch asks again)
  const key = (ref: string) => `${ss.session_id} ${model} ${ss.turns ?? 0} ${ref}`;
  const put = (k: string, v: Report | "reading" | undefined) =>
    setAnswers((a) => { const n = { ...a }; if (v === undefined) delete n[k]; else n[k] = v; return n; });
  const onRest = (ref: string) => {
    const k = key(ref);
    const had = answers[k];
    if ((had && (had === "reading" || !had.again)) || ref === model) return;
    const ctl = new AbortController();
    live.current.push(ctl);
    put(k, "reading");
    api.get<Report>("crew/agent-model/preview", { session: ss.session_id, ref }, ctl.signal).then(
      (r) => ctl.signal.aborted || put(k, r),
      (e) => ctl.signal.aborted || put(k, { error: said(e), again: e instanceof ApiError && e.status === 409 }));
  };
  const rested = (ref: string | undefined) =>
    ref === model && ref ? <span className="muted">the session runs on this model now</span>
      : <Rested r={ref ? answers[key(ref)] : undefined} row={models.find((m) => m.ref === ref)} now={row} />;
  const pick = (ref: string) => {
    if (!ref) return;
    const ctl = new AbortController();
    live.current.push(ctl);
    setBusy(true);
    call<{ line?: string }>("POST", "crew/agent-model", { session: ss.session_id, agent: mainOf(ss), model: ref }, undefined, ctl.signal)
      .then((r) => ctl.signal.aborted || setLine(String(r?.line || "")), (e) => ctl.signal.aborted || setLine(said(e)))
      .finally(() => ctl.signal.aborted || setBusy(false));
  };
  const what = row?.card?.what;
  const win = typeof ss.context_limit === "number" && ss.context_limit > 0 ? `window ${tok(ss.context_limit)}` : "";
  return (
    <div className="sco-model" data-testid="session-cost-model-row">
      <div className="sco-model-facts mono" data-testid="session-model-facts">
        <span className="rail-label">MODEL</span>
        <b title={model}>{shortModel(model) || "-"}</b>
        {what ? <span data-testid="session-model-what"> · {what}</span> : null}
        {win ? <span data-testid="session-model-window"> · {win}</span> : null}
        <span data-testid="session-model-price"> · {priceWords(row)}</span>
      </div>
      <ModelSelect label="Switch to" value={model} onPick={pick} testid="session-model-select" tid="session-model"
                   forMain compact noTest busy={busy} onRest={onRest} rested={rested} />
      <div className="sco-model-said mono" data-testid="session-model-said">{line}</div>
    </div>
  );
}
