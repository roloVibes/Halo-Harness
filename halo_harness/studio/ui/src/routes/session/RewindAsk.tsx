// 3.6.0.37 P12b: the dialog "Rewind to here" opens (rewind.ts): what a rewind to before that prompt would change, read
// from the session (`rewind` with `preview`: nothing written), in the DOES / COSTS / WRITES form of every confirmation;
// three picks (Files and conversation first), then Rewind and Cancel. A pick that cannot work says why, never hidden
// without a word; while something is live the dialog says the refusal's line and has no Rewind button.
import { Dialog } from "../../lib/ui";
import { closeRewind, doRewind, offWhy, openRewind, pickRewind, useRewind } from "./rewind";
import {
  REWIND_CANCEL, REWIND_COSTS, REWIND_DOES, REWIND_GO, REWIND_LINK, REWIND_LINK_TITLE, REWIND_OFF, REWIND_READING, REWIND_WHATS,
  REWIND_WORDS, REWIND_WRITES, rewindBefore, rewindFileLines,
} from "./promptWords";

/** The row's link: on a prompt's row of the feed, its room kept from the first draw (shown on hover and focus).
 *  A word at the end of the prompt's line (`link-btn`: the room rule R7 counts a link in a line of text as a word,
 *  not as a control that must be 28 px tall). */
export function RewindLink({ sid, seq, from, to }: { sid: string; seq: number; from: number; to: number }) {
  return (
    <button type="button" className="spp-rw-link link-btn mono" data-testid="prompt-rewind" data-seq={seq} title={REWIND_LINK_TITLE}
            onClick={() => void openRewind(sid, seq, from, to)}>
      {REWIND_LINK}
    </button>
  );
}

export function RewindAsk() {
  const a = useRewind((s) => s.ask);
  if (!a) return null;
  const p = a.preview;
  const can = !!p && !p.refused;
  const footer = (
    <>
      {can && (
        <button type="button" className="btn btn-primary btn-sm" data-testid="rewind-go" disabled={a.going || !!offWhy(p!, a.what)}
                onClick={() => void doRewind()}>
          <span className="btn-label">{REWIND_GO}</span>
        </button>
      )}
      <button type="button" className="btn btn-default btn-sm" data-testid="rewind-cancel" onClick={closeRewind}>
        <span className="btn-label">{REWIND_CANCEL}</span>
      </button>
    </>
  );
  const files = p && can ? rewindFileLines(a.what === "conversation" ? {} : p.files) : [];
  return (
    <Dialog open onClose={closeRewind} title={REWIND_LINK} testid="rewind-ask" footer={footer} top
            cost={can ? { does: REWIND_DOES[a.what], costs: REWIND_COSTS, writes: REWIND_WRITES[a.what] } : undefined}>
      {!p ? (
        <div className="muted" data-testid="rewind-reading">{a.error || REWIND_READING}</div>
      ) : (
        <div className="spp-rw" data-testid="rewind-body">
          {p.line && <div className="spp-rw-before" data-testid="rewind-before">{rewindBefore(p.line)}</div>}
          {p.refused ? (
            <div className="spp-rw-refused" data-testid="rewind-refused">{p.refused}</div>
          ) : (
            <div className="spp-rw-picks" role="radiogroup" aria-label={REWIND_LINK}>
              {REWIND_WHATS.map((w) => {
                const off = offWhy(p, w);
                return (
                  <label key={w} className="spp-rw-pick" data-testid="rewind-pick" data-what={w} data-off={off ? true : undefined}>
                    <input type="radio" name="rewind-what" checked={a.what === w} disabled={!!off} onChange={() => pickRewind(w)} />
                    <span>{REWIND_WORDS[w]}</span>
                    {off && <span className="muted" data-testid="rewind-off"> {REWIND_OFF}: {off}</span>}
                  </label>
                );
              })}
            </div>
          )}
          {files.length > 0 && <pre className="spp-rw-files mono" data-testid="rewind-files">{files.join("\n")}</pre>}
          {a.error && <div className="spp-rw-refused" data-testid="rewind-error">{a.error}</div>}
        </div>
      )}
    </Dialog>
  );
}
