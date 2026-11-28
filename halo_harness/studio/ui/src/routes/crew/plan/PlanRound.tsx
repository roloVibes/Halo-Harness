// Plan a project (3.6.0.28 P1, ruling 10): the round being asked, by clicks AND by keys. Each question: its options (the
// recommended one first and marked, one line on why the answer matters), "you decide" (an assumption with the
// recommended answer) and a box for his own words; one answer a question. Keys while the focus is in the round
// (planAnswers.keyAction): 1-4 pick an option, D you decide, O the own-words box (Escape back), Up / Down the question,
// Ctrl+Enter sends; an answer moves the focus on to the next question with none. Handled keys are not Agents' tab keys.
// Send waits for an answer to each question; Enough sends what there is. A round that is not waiting (a call runs, it
// stopped) shows the answers sent, not to be changed.
import { useRef, type KeyboardEvent } from "react";
import { Button, TextBox } from "../../../lib/ui";
import { canEnough, cleanGiven, keyAction, missing, nextOf, type Drafts } from "./planAnswers";
import * as T from "./plannerWords";
import { askAgain, sendAnswers, setAnswer, stopTurn, usePlanner } from "./planStore";
import type { Given, Question, View } from "./planTypes";

function QuestionBox({ q, i, g, live }: { q: Question; i: number; g: Given | undefined; live: boolean }) {
  const answered = !!cleanGiven(q, g);
  const words = g && g.words !== undefined ? g.words : "";
  return (
    <fieldset className="pl-q" data-testid="plan-q" data-id={q.id} data-qi={i} data-answered={answered ? "1" : undefined} disabled={!live}>
      <legend className="pl-q-text">{i + 1}. {q.text}</legend>
      {q.why && <div className="cw-line pl-q-why" data-testid="plan-q-why">{T.WHY} {q.why}</div>}
      <div className="pl-opts" role="radiogroup" aria-label={q.text}>
        {q.options.map((o, k) => (
          <button key={k} type="button" role="radio" aria-checked={g?.pick === k} className="pl-opt" data-testid="plan-opt" data-k={k}
                  onClick={() => setAnswer(q.id, { pick: k })} title={`${k + 1}: ${o}`}>
            <span className="mono pl-opt-key" aria-hidden="true">{k + 1}</span>
            <span className="pl-opt-text">{o}</span>
            {k === q.recommended && <span className="cw-tag" data-tag="new">{T.RECOMMENDED}</span>}
          </button>
        ))}
        <button type="button" role="radio" aria-checked={!!g?.decide} className="pl-opt" data-testid="plan-decide"
                onClick={() => setAnswer(q.id, { decide: true })} title={`D: ${T.DECIDE_LABEL}`}>
          <span className="mono pl-opt-key" aria-hidden="true">D</span>
          <span className="pl-opt-text">{T.DECIDE_LABEL}</span>
        </button>
      </div>
      <TextBox value={words} placeholder={T.OWN} aria-label={`${T.OWN}: ${q.text}`} data-testid="plan-words" maxLength={1000} maxRows={6}
               onChange={(e) => setAnswer(q.id, { words: e.target.value })} />
    </fieldset>
  );
}

/** The focus target of question `i`: its chosen option, else its first. */
function focusQ(box: HTMLElement | null, i: number): void {
  const q = box?.querySelectorAll<HTMLElement>("[data-testid=plan-q]")[i];
  (q?.querySelector<HTMLElement>("[aria-checked=true]") || q?.querySelector<HTMLElement>("[role=radio]"))?.focus();
}

export function PlanRound({ v }: { v: View }) {
  const drafts = usePlanner((s) => s.drafts);
  const busy = usePlanner((s) => s.busy);
  const box = useRef<HTMLDivElement>(null);
  const r = v.round!;
  const live = v.state === "answering" && !busy;
  const left = missing(r, drafts);
  const after = (now: Drafts, i: number) => window.setTimeout(() => {
    const n = nextOf(r, now, i);
    if (n >= 0) focusQ(box.current, n);
    else box.current?.querySelector<HTMLElement>("[data-testid=plan-send]")?.focus();
  }, 0);
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!live) return;
    const el = e.target as HTMLElement;
    const qi = Number(el.closest<HTMLElement>("[data-qi]")?.dataset.qi ?? -1);
    const q = r.questions[qi];
    const act = keyAction(e.key, { ctrl: e.ctrlKey, meta: e.metaKey, alt: e.altKey, shift: e.shiftKey }, q?.options.length ?? 0, el.tagName === "TEXTAREA");
    if (!act || (!q && act.kind !== "send")) return;
    e.preventDefault();
    e.stopPropagation();
    if (act.kind === "send") { if (!left.length) void sendAnswers(false); return; }
    if (act.kind === "pick" || act.kind === "decide") {
      const g: Given = act.kind === "pick" ? { pick: act.i } : { decide: true };
      setAnswer(q.id, g);
      after({ ...drafts, [q.id]: g }, qi);
    } else if (act.kind === "words") {
      box.current?.querySelectorAll<HTMLElement>("[data-testid=plan-q]")[qi]?.querySelector<HTMLElement>("textarea")?.focus();
    } else if (act.kind === "leave") focusQ(box.current, qi);
    else focusQ(box.current, Math.max(0, Math.min(r.questions.length - 1, qi + (act.kind === "next" ? 1 : -1))));
  };
  return (
    <div className="pl-round" ref={box} data-testid="plan-round" data-n={r.n} data-live={live || undefined} onKeyDown={onKey}>
      <div className="pl-round-head">
        <b data-testid="plan-round-head">{T.roundHead(r.n, v.rounds_max, r.topic_words)}</b>
        <span className="cw-line">{T.KEYS}</span>
      </div>
      {v.notes.map((n, i) => <div key={i} className="cw-line" data-testid="plan-note">{n}</div>)}
      {r.questions.map((q, i) => <QuestionBox key={q.id} q={q} i={i} g={drafts[q.id]} live={live} />)}
      {v.state === "answering" && (
        <div className="cw-row pl-send">
          <Button variant="primary" disabled={!live || left.length > 0} onClick={() => void sendAnswers(false)} data-testid="plan-send"
                  title={left.length ? `Each question needs an answer first (${left.length} left), or press Enough` : "Ctrl+Enter"}>{T.SEND}</Button>
          <Button disabled={!live} onClick={() => void sendAnswers(true)} data-testid="plan-enough"
                  title={T.enoughTitle(v.head.next_words)}>{T.ENOUGH}</Button>
        </div>
      )}
    </div>
  );
}

/** What runs now, or how the last turn ended, and the ways on: Stop while a call runs; Ask again once it stopped, and Enough
 *  when a round has been asked (planAnswers.canEnough: before any round there is nothing to finish from). Its
 *  row is kept (one control's height) in every state, so the round under it does not move when a call starts or ends. */
export function TurnLine({ v }: { v: View }) {
  const busy = usePlanner((s) => s.busy);
  return (
    <div className="pl-turn" data-testid="plan-turn" data-state={v.state}>
      <span className="pl-turn-line" data-testid="plan-line" data-tone={v.state === "stopped" ? "warn" : undefined}>{v.line}</span>
      {v.state === "asking" && <Button onClick={() => void stopTurn()} disabled={!!busy} data-testid="plan-stop">{T.STOP}</Button>}
      {v.state === "stopped" && (
        <Button variant="primary" onClick={() => void askAgain()} disabled={!!busy} data-testid="plan-again"
                title="The same answers once more: a new call, its cost said above">{T.AGAIN}</Button>
      )}
      {v.state === "stopped" && canEnough(v) && (
        <Button onClick={() => void sendAnswers(true)} disabled={!!busy} data-testid="plan-enough"
                title="Finish the plan from what is known, with no more calls">{T.ENOUGH}</Button>
      )}
    </div>
  );
}
