// The Prompt panel's conversation (3.3.11.0 R1): the chosen session read the way the terminal reads it -- your
// turns (with the receipt's four marks: sent, delivered, read, replied; 3.6.0.2 P24: nothing marks which box a turn
// was typed in), the assistant's text, each tool call folded to one line (with the pack policy's line when one
// answered it), the asks with the TUI card's buttons (answered through the socket's `answer`; P23: an ask answered
// anywhere shows one line in their place), a steer's one row with the muted steering line (P22), `Interrupted.`
// under a turn stopped from anywhere (P20) and a slash command's output lines. It reads the stream the Live panel
// already keeps (shared/liveFeed.ts, the session's main agent) plus the turns and outputs of promptStore.ts.
// 3.6.0.11: a prompt typed before Studio attached (the backlog's `asked` line of main) is a turn too (promptRows.ts).
// 3.6.0.37 P12b: a prompt's row carries "Rewind to here" (RewindAsk.tsx) when the session says it can rewind.
// 3.6.0.39: a file named in a reply (its code blocks too), a tool's target or result, a slash command's output, a note
// or your own turn is a control that shows it in the file manager (PathText.tsx), as in the Feed; ask cards are not.
// Each row is memo'd, so a text frame draws again only the line it changed.
import { memo, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useBorn } from "../../lib/motion/born";
import { CopyButton, Empty } from "../../lib/ui";
import { replySource } from "../../lib/copyText";
import { short } from "../orchestra/format";
import { keyOf } from "../fleet/store";
import { useLive, type LiveLine } from "../shared/liveFeed";
import { LADDER, STATE_WORDS, usePrompt, type Out, type Receipt, type Turn } from "./promptStore";
import { PathText } from "./PathText";
import { feedRows } from "./promptRows";
import { answer, stopBang } from "./promptSend";
import { askLabel, BANG_STOP, BANG_STOP_TITLE, isBang, STEERING } from "./promptWords";
import { REPLY_TITLE, ReplyText } from "./ReplyText";
import { RewindLink } from "./RewindAsk";
import { useRewind } from "./rewind";

const MAX_ROWS = 240;

/** The receipt's four marks beside your turn; the state's word (and a failure's reason) in the title. 3.3.15.0 L1:
 *  a rung reached after the page drew climbs (`data-climb`, 160 ms after the one before, once: styles/motion.css). */
export function Marks({ r }: { r: Receipt | undefined }) {
  const at = r ? LADDER.indexOf(r.state) : -1;
  const [born] = useBorn();
  const [base, setBase] = useState(born ? -1 : at); // the rungs on before the page drew stay still
  const failed = r?.state === "failed";
  const title = !r ? "no receipt (typed in the terminal)" : `${STATE_WORDS[r.state] || r.state}${r.reason ? `: ${r.reason}` : ""}`;
  return (
    <span className="spp-marks" data-testid="prompt-receipt" data-state={r?.state || "none"} title={title} aria-label={title}>
      {LADDER.map((s, i) => {
        const climb = i <= at && i > base && !failed;
        return <i key={s} className="spp-mark" data-step={s} data-on={i <= at || undefined} data-failed={failed || undefined} data-climb={climb || undefined}
                  style={climb ? ({ "--climb": i - base - 1 } as CSSProperties) : undefined} onAnimationEnd={i === at ? () => setBase(at) : undefined} />;
      })}
    </span>
  );
}

type AskButton = { label: string; fields: Record<string, unknown> };

// A button's words are THE table's for its answer with no typed words (promptWords.ts askLabel); the buttons send what
// 3.6.0.1's sent.
const button = (kind: string, fields: Record<string, unknown>, sent = fields): AskButton => ({ label: askLabel(kind, fields), fields: sent });

function buttonsFor(kind: string, options: string[], draft: string): AskButton[] {
  const words = draft.trim();
  if (kind === "permission")
    return [button(kind, { action: "allow", scope: "once" }), button(kind, { action: "allow", scope: "session" }),
            button(kind, { action: "deny" }, { action: "deny", ...(words ? { message: words } : {}) })];
  if (kind === "question")
    return [...options.map((o) => button(kind, { answer: o })), ...(words ? [{ label: "Answer with what you typed", fields: { answer: words } }] : [])];
  if (kind === "plan") return [button(kind, { approved: true }), button(kind, { approved: false }, { approved: false, feedback: words })];
  return [button(kind, { action: "accept" }), button(kind, { action: "stop" })];
}

function Ask({ sid, l }: { sid: string; l: LiveLine }) {
  const id = l.id || "";
  const card = `${id}#${l.n}`; // a session may ask with the same id again: each card is its own
  const info = usePrompt((s) => s.asks[id]);
  const mine = usePrompt((s) => s.answered[card]);
  const heard = usePrompt((s) => s.heard[id]); // P23: `ask_answered`, from any side, after this card was asked
  const done = mine || (heard && heard.ts >= l.ts ? heard.line : "");
  const draft = usePrompt((s) => s.draft);
  const kind = info?.kind || l.ask || "permission";
  return (
    <div className="spp-ask" data-testid="prompt-ask" data-kind={kind} data-answered={done ? true : undefined}
      data-heard={heard ? true : undefined}>
      <div className="spp-ask-what">{l.text}</div>
      {done ? (
        <div className="mono muted" data-testid="prompt-ask-done">{done}</div>
      ) : (
        <div className="spp-ask-keys">
          {buttonsFor(kind, info?.options || [], draft).map((b) => (
            <button key={b.label} type="button" className="btn btn-default btn-sm" data-testid="prompt-ask-btn" data-label={b.label}
                    onClick={() => void answer(sid, kind, id, b.fields, card)} title={`${b.label}: answers this ${kind} card in the session`}>
              <span className="btn-label">{b.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

const LiveBody = memo(function LiveBody({ sid, l }: { sid: string; l: LiveLine }) {
  if (l.kind === "ask") return <Ask sid={sid} l={l} />;
  if (l.kind === "tool") {
    const row = (
      <div className="spp-tool mono" data-testid="prompt-tool" data-error={l.error || undefined} data-running={!l.ended || undefined}>
        <span className="spp-dot">⏺</span> {l.tool}
        {l.target ? <>{" "}<PathText text={short(l.target, 70)} k={l.key} whole={l.target} /></> : ""}
        {l.result !== undefined && (
          <span className="muted"> {l.error ? "✕" : "→"} <PathText text={short(l.result, 110)} k={l.key} /></span>
        )}
        {l.policy && <div className="spp-policy" data-testid="prompt-tool-policy">{l.policy}</div>}
      </div>
    );
    if (l.ended || !isBang(l.id)) return row;
    return ( // 3.6.0.12 BS: a `!` command that still runs carries its own Stop (the session's interrupt)
      <div className="spp-bang">
        {row}
        <button type="button" className="btn btn-default btn-sm" data-testid="prompt-bang-stop" title={BANG_STOP_TITLE} onClick={() => void stopBang(sid)}>
          <span className="btn-label">{BANG_STOP}</span>
        </button>
      </div>
    );
  }
  if (l.kind === "you")
    return (
      <div className="spp-steer" data-testid="prompt-steer-row">
        <span className="mono muted">↳ steer: </span>
        <PathText text={short(l.text, 300)} k={l.key} />
      </div>
    );
  if (l.kind === "state" || l.kind === "error") return <div className="spp-state mono" data-state={l.state || (l.kind === "error" ? "failed" : "")}>{short(l.text, 200)}</div>;
  return <Reply l={l} />;
});

/** 3.6.0.6 C: a reply, its code blocks each with a Copy, and its own Copy on the line under it (room from the first draw). */
const Reply = memo(function Reply({ l }: { l: LiveLine }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <div ref={box}>
      <ReplyText text={l.text} className="spp-text" testid="prompt-text" k={l.key} />
      <div className="spp-reply-foot">
        <CopyButton testid="copy-reply" text={() => replySource(l)} of={() => box.current?.querySelector("[data-reply]")} title={REPLY_TITLE} />
      </div>
    </div>
  );
});

type TurnProps = { t: Turn; r?: Receipt; sid: string; k: string; rewind: boolean; last: number };
// a turn heard before Studio attached is made again on every frame (promptRows.ts asTurn): the same turn by its fields
const sameTurn = (a: Turn, b: Turn) =>
  (Object.keys(a) as (keyof Turn)[]).every((f) => a[f] === b[f]) && Object.keys(a).length === Object.keys(b).length;

const TurnRow = memo(function TurnRow({ t, r, sid, k, rewind, last }: TurnProps) {
  return (
    <div className="spp-row spp-you" data-testid="prompt-turn" data-ts={t.ts} data-via={t.via || undefined}
         data-receipt={t.receipt || undefined}
         data-steer={t.steer || undefined}
         data-receipt-state={r?.state || undefined}>
      <span className="spp-you-mark mono">›</span>
      <span className="spp-you-text"><PathText text={t.text} k={k} /></span>
      {rewind && !t.steer && t.seq !== undefined && <RewindLink sid={sid} seq={t.seq} from={t.ts} to={last} />}
      {t.receipt && <Marks r={r} />}
      {t.steer && <div className="spp-steering mono muted" data-testid="prompt-steering">{STEERING}</div>}
    </div>
  );
}, (a, b) => a.r === b.r && a.sid === b.sid && a.k === b.k && a.rewind === b.rewind && a.last === b.last
  && sameTurn(a.t, b.t));

const OutRow = memo(function OutRow({ o, k }: { o: Out; k: string }) {
  if (o.note)
    return (
      <div className="spp-row spp-note mono muted" data-testid="prompt-note">
        <PathText text={o.lines.join("\n")} k={k} />
      </div>
    );
  return (
    <div className="spp-row spp-out" data-testid="prompt-slash-out" data-error={o.error || undefined}>
      <div className="spp-out-cmd mono">{o.line}</div>
      <pre className="spp-out-lines mono" data-testid="prompt-slash-lines">
        <PathText text={o.lines.join("\n")} k={k} />
      </pre>
    </div>
  );
});

const LineRow = memo(function LineRow({ sid, l }: { sid: string; l: LiveLine }) {
  return (
    <div className="spp-row" data-kind={l.kind} data-testid="prompt-line" data-n={l.n} data-ts={l.ts}>
      <LiveBody sid={sid} l={l} />
    </div>
  );
});

export function PromptFeed({ sid, hid, rewind = false }: { sid: string; hid: string; rewind?: boolean }) {
  const key = keyOf(hid, sid, "main");
  const lines = useLive((s) => s.lines);
  const turns = usePrompt((s) => s.turns);
  const outs = usePrompt((s) => s.outs);
  const receipts = usePrompt((s) => s.receipts);
  const cuts = useRewind((s) => s.cuts);
  const box = useRef<HTMLDivElement>(null);
  const rows = useMemo(() => feedRows(turns, lines, outs, sid, key, MAX_ROWS, cuts), [turns, lines, outs, sid, key, cuts]); // promptRows.ts
  const last = rows.length ? rows[rows.length - 1].ts : 0;
  useEffect(() => {
    const el = box.current;
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 120) el.scrollTop = el.scrollHeight;
  }, [rows]);
  if (!rows.length)
    return <Empty title="Type below" testid="prompt-empty" body="Your turns, the replies, each tool call on one line and the asks land here, as the terminal shows them. A line starting with / runs that command." />;
  return (
    <div className="spp-feed" ref={box} data-testid="prompt-feed">
      {rows.map((r) =>
        r.turn ? <TurnRow key={"t" + r.turn.n} t={r.turn} r={receipts[r.turn.receipt]} sid={sid} k={key} rewind={rewind}
                          last={last} />
        : r.out ? <OutRow key={"o" + r.out.n} o={r.out} k={key} />
        : <LineRow key={"l" + r.line!.n} sid={sid} l={r.line!} />,
      )}
    </div>
  );
}
