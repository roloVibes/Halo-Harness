// Review before ready (3.6.0.30 P3): in the talk column of a finished plan, above the row that makes a workflow. The
// review row: its button and one sentence that says what runs and its cost (the server's estimate for two calls),
// "Review again (2 of 3)" after a review while reviews are left; his press is the yes, nothing starts by itself. While
// it runs, the turn line above says so and has Stop. Under the row ONE list of objections: each a card with a mark AND a
// word for who raised it, what it is about, the problem, "Proposed: ..." and Accept / Reject, by clicks and by keys
// while the focus is in the list (reviewList.reviewKey: A, R, Up / Down; no Agents tab key fires there). A ruled
// objection keeps its place and says how it was ruled. One line over the list counts them and says "ready" when the
// plan is. The row keeps its room from the first draw, so nothing moves when data lands
// (tests/helpers/studio_planner.py `review`).
import { useRef, type KeyboardEvent } from "react";
import { Button } from "../../../lib/ui";
import * as T from "./plannerWords";
import { ruleOn, startReview, usePlanner } from "./planStore";
import { nextWaiting, reviewKey, reviewWord } from "./reviewList";
import type { Objection, View } from "./planTypes";

function Card({ o, i, live }: { o: Objection; i: number; live: boolean }) {
  const by = T.BY[o.by] || { mark: "?", word: o.by };
  const ruled = o.ruled ? T.RULED[o.ruled] : null;
  return (
    <li className="pl-obj" tabIndex={0} data-testid="plan-objection" data-id={o.id} data-oi={i} data-by={o.by} data-ruled={o.ruled || undefined}
        aria-label={`${o.id}, ${by.word}: ${o.problem}`}>
      <div className="pl-obj-head">
        <span className="pl-obj-by" data-testid="plan-objection-by"><span aria-hidden="true">{by.mark}</span> {by.word}</span>
        {o.about && <span className="mono pl-obj-about" data-testid="plan-objection-about">{o.about}</span>}
        <span className="mono muted">{o.id}</span>
      </div>
      <div className="pl-obj-problem" data-testid="plan-objection-problem">{o.problem}</div>
      <div className="pl-obj-say" data-testid="plan-objection-say"><b>{T.PROPOSED}</b> {o.say}</div>
      {!ruled && o.does?.length > 0 && (
        <div className="pl-obj-does" data-testid="plan-objection-does">
          <span className="pl-obj-does-head">{T.IF_ACCEPTED}</span>
          <ul>{o.does.map((d, k) => <li key={k}>{d}</li>)}</ul>
        </div>
      )}
      <div className="pl-obj-acts">
        {ruled ? (
          <span className="pl-obj-ruled" data-testid="plan-objection-ruled" data-tone={o.ruled === "accepted" ? "good" : undefined}>
            <span aria-hidden="true">{ruled.mark}</span> {ruled.word}
          </span>
        ) : (
          <>
            <Button size="sm" variant="primary" disabled={!live} onClick={() => void ruleOn(o.id, true)} data-testid="plan-accept" title="A">{T.ACCEPT}</Button>
            <Button size="sm" disabled={!live} onClick={() => void ruleOn(o.id, false)} data-testid="plan-reject" title="R">{T.REJECT}</Button>
          </>
        )}
      </div>
    </li>
  );
}

export function PlanReview({ v }: { v: View }) {
  const busy = usePlanner((s) => s.busy);
  const box = useRef<HTMLUListElement>(null);
  const r = v.review;
  if (!r) return null;
  const live = v.state === "done" && !busy;
  const left = r.n < r.max;
  const focus = (i: number) => box.current?.querySelectorAll<HTMLElement>("[data-testid=plan-objection]")[i]?.focus();
  const onKey = (e: KeyboardEvent<HTMLUListElement>) => {
    const act = reviewKey(e.key, { ctrl: e.ctrlKey, meta: e.metaKey, alt: e.altKey });
    const i = Number((e.target as HTMLElement).closest<HTMLElement>("[data-oi]")?.dataset.oi ?? -1);
    const o = r.objections[i];
    if (!act || !o) return;
    e.preventDefault();
    e.stopPropagation();
    if (act.kind === "next" || act.kind === "prev") focus(Math.max(0, Math.min(r.objections.length - 1, i + (act.kind === "next" ? 1 : -1))));
    else if ((act.kind === "accept" || act.kind === "reject") && live && !o.ruled) {
      const now = r.objections.map((x, k) => (k === i ? { ...x, ruled: act.kind === "accept" ? "accepted" as const : "rejected" as const } : x));
      void ruleOn(o.id, act.kind === "accept").then(() => window.setTimeout(() => focus(nextWaiting(now, i)), 0));
    }
  };
  return (
    <div className="pl-review" data-testid="plan-review" data-n={r.n} data-ready={r.ready ? "1" : "0"}>
      <div className="pl-review-row" data-testid="plan-review-row">
        {left && (
          <Button variant={r.n ? undefined : "primary"} disabled={!live || !r.can} onClick={() => void startReview()} data-testid="plan-review-btn"
                  title={r.can ? T.reviewLine(r.cost_words) : r.line}>{reviewWord(r, T.REVIEW, T.reviewAgain)}</Button>
        )}
        <span className="cw-line pl-review-line" data-testid="plan-review-line">{left ? T.reviewLine(r.cost_words) : T.REVIEWS_DONE}</span>
      </div>
      {r.n > 0 && (
        <>
          <div className="cw-line pl-review-head" data-testid="plan-review-head" data-tone={r.ready ? "good" : undefined} title={r.line}>
            {T.listHead(r)}
          </div>
          {v.state === "done" && v.notes.map((n, i) => <div key={i} className="cw-line" data-testid="plan-review-note">{n}</div>)}
          {r.objections.length > 0 && (
            <>
              <span className="cw-line">{T.REVIEW_KEYS}</span>
              <ul className="pl-objs" ref={box} data-testid="plan-objections" onKeyDown={onKey}>
                {r.objections.map((o, i) => <Card key={o.id} o={o} i={i} live={live} />)}
              </ul>
            </>
          )}
        </>
      )}
    </div>
  );
}
