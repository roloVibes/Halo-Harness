// A tool call in the Live column (3.1.5.0 R3; 3.1.7.0 R1 "insight on the
// tool rows"): one row that reads like the Fleet log's ("runs Bash", what it
// runs on, the time ticking while it runs), then the first line of its result
// when it lands. A click on the row (Enter or Space with the focus on it)
// opens the whole result under it, up to the first 20000 characters (3.6.0.36; past them it says where it is cut), and
// closes it again; only rows with more than that first line open. 3.6.0.36: while the head's Full output is on, it is open.
// 3.6.0.36: a full path in its target or its result opens its folder on a click (PathText.tsx).
// 3.3.10.0 R2: a call a pack's policy answered carries the verdict line under it.
// 3.6.0.17 N2: a running `!` command's row carries its own Stop (as its row in the Prompt panel does), just before the
// elapsed time, so the time keeps its place at the row's end when the Stop goes; a model's tool rows have none.
import { useState } from "react";
import { short } from "../orchestra/format";
import { localId, parseKey, useFleet, useNow } from "../fleet/store";
import type { LiveLine } from "../shared/liveFeed";
import { BrowserShot } from "./BrowserShot";
import { useFullOutput } from "./feedView";
import { PathText } from "./PathText";
import { BANG_STOP, BANG_STOP_TITLE, isBang } from "./promptWords";
import { stopBang } from "./promptSend";

/** 4s, 1m 05s. */
export function dur(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
}

export function ToolRow({ l }: { l: LiveLine }) {
  const now = useNow(!l.ended, 1000);
  const mine = useFleet((s) => parseKey(l.key).h === localId(s)); // a peer harness's `!` is not this Studio's to stop (its own door has no such session)
  const [clicked, setOpen] = useState(false);
  const full = useFullOutput(); // 3.6.0.36: the head's Full output: the result open, whole, in no small scrolling box
  const open = clicked || full;
  const took = l.ended && l.t0 && l.ended > l.t0 + 400 ? dur(l.ended - l.t0) : "";
  const more = (!!l.full && l.full.trim() !== (l.result || "").trim()) || !!l.pic;
  const toggle = () => more && !full && setOpen((o) => !o);
  return (
    <div className="slv-tool" data-running={!l.ended || undefined} data-error={l.error || undefined} data-open={(more && open) || undefined} data-more={more || undefined}>
      <div className="slv-tool-head" data-testid="session-live-tool" onClick={toggle} role={more ? "button" : undefined} tabIndex={more ? 0 : undefined} aria-expanded={more ? open : undefined}
           onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && more && (e.preventDefault(), e.stopPropagation(), toggle())}
           title={more && !full ? (open ? "Close the result" : "Open the whole result") : undefined}>
        <span className="slv-runs">runs</span>
        <span className="slv-tool-name mono">{l.tool}</span>
        {l.target && <span className="slv-target mono" title={l.target}><PathText text={short(l.target, 90)} whole={l.target} k={l.key} /></span>}
        {isBang(l.id) && !l.ended && mine && (
          <button type="button" className="og-link" data-testid="session-live-bang-stop" title={BANG_STOP_TITLE}
                  onKeyDown={(e) => e.stopPropagation()} onClick={(e) => (e.stopPropagation(), void stopBang(parseKey(l.key).s))}>{BANG_STOP}</button>
        )}
        <span className="slv-elapsed mono" data-testid="session-live-elapsed">{l.ended ? took : dur(now - l.t0)}</span>
        {l.policy && <div className="slv-policy mono" data-testid="session-live-policy" data-verdict={/^policy(?: after)?: (\w+)/.exec(l.policy)?.[1]}>{l.policy}</div>}
        {l.result !== undefined && (
          <div className="slv-result mono" data-testid="session-live-result">
            {more && <span className="slv-caret" aria-hidden="true">{open ? "▾ " : "▸ "}</span>}
            {l.error ? "✕ " : "→ "}<PathText text={l.result} k={l.key} />
          </div>
        )}
      </div>
      {more && open && l.pic && <BrowserShot path={l.pic} />}
      {more && open && <pre className="slv-full mono" data-testid="session-live-full"><PathText text={l.full || ""} k={l.key} /></pre>}
    </div>
  );
}
