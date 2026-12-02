// A row's text in the Session Feed with each full path in it a control (3.6.0.36, the owner: "when halo gives a full
// path of a deliverable or file, can it launch the file explorer when clicked and go to the folder that hosts that
// file?"). A click asks Studio (POST files/reveal, studio/files_api.py) to open the folder that holds it, the file
// selected where the system can, on the machine that runs Studio. Nothing is asked when the row is drawn: the click
// asks. The path stays the text it was (the row's textContent and its Copy are unchanged); a drag that selects it is
// no click. When Studio could not show it, its reason reads as one quiet line under the path for a few seconds (as
// Copy says "Select and copy it yourself"), drawn by CSS from `data-why`, so it is no text of the row. Which texts are
// paths follows the platform of the row's harness (lib/fullPaths.ts); a row of another machine's harness (a peer) has
// none: the path is not on this machine.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { api } from "../../lib/api";
import { isPathClick, pathOs, pathParts } from "../../lib/fullPaths";
import { parseKey, useFleet } from "../fleet/store";

const WHY_MS = 6000;
export const PATH_TITLE = "Open the folder that holds it, in the file manager of the machine that runs Studio";

/** The path platform of the row `k`'s harness when it is this machine's; null for a peer's or an unknown one. */
function useRowOs(k: string) {
  return useFleet((s) => {
    const h = s.harnesses.find((x) => x.id === parseKey(k).h);
    return h?.local ? pathOs(h.os) : null;
  });
}

function PathLink({ text, path }: { text: string; path: string }) {
  const [why, setWhy] = useState("");
  const timer = useRef(0);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const down = useRef<[number, number] | null>(null);
  const go = (e: MouseEvent | KeyboardEvent) => {
    e.stopPropagation();
    const began = down.current;
    down.current = null;
    // a drag is no click: he is selecting it to copy, whether or not the browser selected anything
    if (!isPathClick(began, "clientX" in e ? [e.clientX, e.clientY] : null, String(window.getSelection() || ""))) return;
    window.clearTimeout(timer.current);
    setWhy("");
    api.post<{ ok: boolean; why?: string }>("files/reveal", { path })
      .then((r) => (r.ok ? "" : r.why || "the folder could not be opened"), (err) => String(err?.message || err))
      .then((w) => {
        setWhy(w);
        if (w) timer.current = window.setTimeout(() => setWhy(""), WHY_MS);
      });
  };
  return (
    <span role="button" tabIndex={0} className="slv-path" data-testid="session-live-path" data-why={why || undefined} title={why || PATH_TITLE}
          onMouseDown={(e) => (down.current = [e.clientX, e.clientY])}
          onClick={go} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), (down.current = null), go(e))}>
      {text}
    </span>
  );
}

/** `text` of the row `k` with its full paths as controls; `whole` (a tool's target drawn cut): when the whole of it is
 *  one path, the drawn text is that one control. */
export function PathText({ text, k, whole }: { text: string; k: string; whole?: string }) {
  const os = useRowOs(k);
  const parts = useMemo(() => {
    const all = whole !== undefined ? pathParts(whole.trim(), os) : null;
    return all && all.length === 1 && all[0].path ? [{ text, path: all[0].path }] : pathParts(text, os);
  }, [text, whole, os]);
  if (parts.length === 1 && !parts[0].path) return <>{text}</>;
  return <>{parts.map((p, i) => (p.path ? <PathLink key={i} text={p.text} path={p.path} /> : p.text))}</>;
}
