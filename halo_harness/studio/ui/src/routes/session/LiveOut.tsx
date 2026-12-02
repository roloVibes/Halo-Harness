// An output or hand-back block in the Feed (split from LiveRows.tsx in 3.6.0.36, the owner: "the studio live feed is too
// short e.g., i want a few more lines before being cut off and i have to click show more"): about twice what it showed
// before (OUT_CHARS characters, `.slv-out-text` 19em high; it was 900 and 9.5em), and when it is cut it says so with the
// same "show all" / "show less" as a thought (it was cut with no control). While the head's Full output is on it is whole.
import { useLayoutEffect, useRef, useState } from "react";
import { short } from "../orchestra/format";
import type { LiveLine } from "../shared/liveFeed";
import { useFullOutput } from "./feedView";
import { PathText } from "./PathText";

export const OUT_CHARS = 1800;

export function OutBlock({ l }: { l: LiveLine }) {
  const full = useFullOutput();
  const [all, setAll] = useState(false);
  const [over, setOver] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const whole = all || full;
  useLayoutEffect(() => {
    const el = box.current;
    if (el && !whole) setOver(l.text.length > OUT_CHARS || el.scrollHeight > el.clientHeight + 1);
  }, [l.text, whole]);
  return (
    <div className="slv-out" data-state={l.state} data-whole={whole || undefined}>
      <div className="slv-out-head mono">{l.state === "done" ? "DONE · ITS LAST WORDS" : "HANDS BACK"}</div>
      <div ref={box} className="slv-out-text" data-reply=""><PathText text={whole ? l.text : short(l.text, OUT_CHARS)} k={l.key} /></div>
      {!full && (over || all) && (
        <button type="button" className="og-link mono slv-more" data-testid="live-show-all" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "show less" : "show all"}
        </button>
      )}
    </div>
  );
}
