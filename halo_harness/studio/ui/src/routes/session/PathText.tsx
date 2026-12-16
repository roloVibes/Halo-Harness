// A row's text in the Session view with each path in it a control (3.6.0.36, the owner: "when halo gives a full path
// of a deliverable or file, can it launch the file explorer when clicked and go to the folder that hosts that file?";
// 3.6.0.39: "I want to click on files in the chat of halo harness and then it open a browser to where that file is.
// So tired of copying locations"). A click asks Studio (POST files/reveal, studio/files_api.py) to open the folder that
// holds it, the file selected where the system can, on the machine that runs Studio. Nothing is asked when the row is
// drawn or while its text streams in. A full path is a control by its shape and the click asks. A short name (a path
// from the session's folder, or a file name; lib/fullPaths.ts) stays plain text (no class, no role, no tab stop) until
// the pointer rests on it 150 ms or a click lands on it: then ONE look asks Studio whether the session's own folder
// holds it (the server finds that folder from the session id; the page never sends a folder), and only a yes makes it
// a control. A yes is kept for the page's life, a no is not (the file may come later). A full path written with a
// space and no quotes is drawn up to the space; a rest on it or a click asks ONE look how far it goes (`more`, the
// rest of its line: the server finds the longest path that is there) and the control grows over it; its click sends
// the same `more`, and the server decides again (the page never builds the longer path itself). A tab that can only
// look asks nothing. The path stays the text it was (the row's textContent and its Copy are unchanged); a drag that
// selects it is no click; a double click opens one window. When Studio could not show it, its reason reads as one
// quiet line under the path for a few seconds (as Copy says "Select and copy it yourself"), drawn by CSS from
// `data-why`, so it is no text of the row. Which texts are paths follows the platform of the row's harness; a row of
// another machine's harness (a peer) has none: the path is not on this machine.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { api } from "../../lib/api";
import { growParts, isPathClick, pathOs, pathParts } from "../../lib/fullPaths";
import { useViewOnly } from "../../lib/ui/OwnerTab";
import { parseKey, useFleet } from "../fleet/store";

const WHY_MS = 6000;
const REST_MS = 150;
export const PATH_TITLE = "Open the folder that holds it, in the file manager of the machine that runs Studio";

/** The path platform of the row `k`'s harness when it is this machine's; null for a peer's or an unknown one. */
function useRowOs(k: string) {
  return useFleet((s) => {
    const h = s.harnesses.find((x) => x.id === parseKey(k).h);
    return h?.local ? pathOs(h.os) : null;
  });
}

/** Ask Studio to show it; "" when it did, else why not. A short name goes with its session: the server's folder. A
 *  full path cut at a space goes with the rest of its line: the server shows the longest one that is there. */
function show(path: string, sid?: string, more?: string): Promise<string> {
  const body = sid ? { path, session: sid } : more ? { path, more } : { path };
  return api.post<{ ok: boolean; why?: string }>("files/reveal", body)
    .then((r) => (r.ok ? "" : r.why || "the folder could not be opened"), (err) => String(err?.message || err));
}

const found = new Map<string, true>(); // "<session>\n<name>" a look found there: a control for the page's life
const asking = new Map<string, Promise<boolean>>(); // one look in flight per (session, name)

/** Whether the session's folder holds `rel` now: one look (never two at once for the same name); an error is a no. */
function look(sid: string, rel: string): Promise<boolean> {
  const id = sid + "\n" + rel;
  if (found.has(id)) return Promise.resolve(true);
  let p = asking.get(id);
  if (!p) {
    p = api.post<{ here?: boolean }>("files/reveal", { path: rel, session: sid, look: true })
      .then((r) => r?.here === true, () => false)
      .then((yes) => (asking.delete(id), yes && found.set(id, true), yes));
    asking.set(id, p);
  }
  return p;
}

const takes = new Map<string, number>(); // "<path>\n<more>": how far the server said it goes (page's life)
const taking = new Map<string, Promise<number>>(); // one look per (path, more)

/** How many characters of `more` the full path `path` takes (0: none, or the look failed). ONE look per (path, more)
 *  for the page's life. */
function lookTake(path: string, more: string): Promise<number> {
  const id = path + "\n" + more;
  let p = taking.get(id);
  if (!p) {
    p = api.post<{ take?: number }>("files/reveal", { path, more, look: true })
      .then((r) => (typeof r?.take === "number" && r.take > 0 ? Math.min(Math.floor(r.take), more.length) : 0),
        () => 0)
      .then((t) => (takes.set(id, t), t));
    taking.set(id, p);
  }
  return p;
}

type LinkProps = {
  text: string; path: string; sid?: string; asked?: Promise<string>; more?: string; grew?: () => void;
};

function PathLink({ text, path, sid, asked, more, grew }: LinkProps) {
  const [why, setWhy] = useState("");
  const viewOnly = useViewOnly();
  const timer = useRef(0);
  const rest = useRef(0);
  useEffect(() => () => {
    window.clearTimeout(timer.current);
    window.clearTimeout(rest.current);
  }, []);
  const said = (p: Promise<string>) => {
    window.clearTimeout(timer.current);
    setWhy("");
    void p.then((w) => {
      setWhy(w);
      if (w) timer.current = window.setTimeout(() => setWhy(""), WHY_MS);
    });
  };
  useEffect(() => void (asked && said(asked)), [asked]); // a click that waited for the look (ShortPath)
  const down = useRef<[number, number] | null>(null);
  // a full path cut at a space: may grow (never for a short name, never from a tab that can only look)
  const grows = !!more && !sid && !viewOnly;
  const ask = () => void (grows && lookTake(path, more!).then((t) => t > 0 && grew?.()));
  const resting = (e: MouseEvent) => {
    window.clearTimeout(rest.current);
    if (!e.buttons) rest.current = window.setTimeout(ask, REST_MS); // a held button: he is selecting
  };
  const go = (e: MouseEvent | KeyboardEvent) => {
    e.stopPropagation();
    window.clearTimeout(rest.current);
    if (e.detail > 1) return; // the second click of a double click: one window
    const began = down.current;
    down.current = null;
    // a drag is no click: he is selecting it to copy, whether or not the browser selected anything
    const at: [number, number] | null = "clientX" in e ? [e.clientX, e.clientY] : null;
    if (!isPathClick(began, at, String(window.getSelection() || ""))) return;
    ask();
    said(show(path, sid, grows ? more : undefined));
  };
  const hover = grows
    ? { onMouseEnter: resting, onMouseMove: resting, onMouseLeave: () => window.clearTimeout(rest.current) }
    : {};
  return (
    <span role="button" tabIndex={0} className="slv-path" data-testid="session-live-path" data-why={why || undefined}
          title={why || PATH_TITLE} {...hover}
          onMouseDown={(e) => (window.clearTimeout(rest.current), (down.current = [e.clientX, e.clientY]))}
          onClick={go}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), (down.current = null), go(e))}>
      {text}
    </span>
  );
}

/** A short name: plain text until a rest of the pointer or a click found it in the session's folder. */
function ShortPath({ text, rel, sid }: { text: string; rel: string; sid: string }) {
  const [yes, setYes] = useState(() => found.has(sid + "\n" + rel));
  const [asked, setAsked] = useState<Promise<string>>();
  const viewOnly = useViewOnly();
  const timer = useRef(0);
  const down = useRef<[number, number] | null>(null);
  const alive = useRef(true);
  useEffect(() => () => {
    alive.current = false;
    window.clearTimeout(timer.current);
  }, []);
  if (yes) return <PathLink text={text} path={rel} sid={sid} asked={asked} />;
  if (viewOnly || !sid) return <span>{text}</span>;
  const ask = () => look(sid, rel).then((y) => (y && alive.current && setYes(true), y));
  const rest = (e: MouseEvent) => {
    window.clearTimeout(timer.current);
    if (!e.buttons) timer.current = window.setTimeout(() => void ask(), REST_MS); // a held button: he is selecting
  };
  const click = (e: MouseEvent) => {
    window.clearTimeout(timer.current);
    const began = down.current;
    down.current = null;
    if (e.detail > 1 || !isPathClick(began, [e.clientX, e.clientY], String(window.getSelection() || ""))) return;
    // the row's own click goes on (this is plain text yet); the folder opens only when the look says it is there
    void ask().then((y) => y && alive.current && setAsked(show(rel, sid)));
  };
  return (
    <span onMouseEnter={rest} onMouseMove={rest} onMouseLeave={() => window.clearTimeout(timer.current)}
          onMouseDown={(e) => (window.clearTimeout(timer.current), (down.current = [e.clientX, e.clientY]))}
          onClick={click}>
      {text}
    </span>
  );
}

/** `text` of the row `k` with its paths as controls; `whole` (a tool's target drawn cut): when the whole of it is one
 *  path, the drawn text is that one control. A full path cut at a space is drawn grown as far as a look found. */
export function PathText({ text, k, whole }: { text: string; k: string; whole?: string }) {
  const os = useRowOs(k);
  const sid = parseKey(k).s;
  const [, setGrown] = useState(0);
  const grew = () => setGrown((n) => n + 1);
  const parts = useMemo(() => {
    const all = whole !== undefined ? pathParts(whole.trim(), os) : null;
    const one = all && all.length === 1 ? all[0] : null;
    return one?.path ? [{ text, path: one.path }] : one?.rel ? [{ text, rel: one.rel }] : pathParts(text, os);
  }, [text, whole, os]);
  if (parts.length === 1 && !parts[0].path && !parts[0].rel) return <>{text}</>;
  const shown = growParts(parts, (p) => takes.get(p.path + "\n" + p.more) || 0);
  let at = 0;
  return (
    <>
      {shown.map((p) => {
        const key = at; // where the part starts in the text: a control keeps its key when one before it grows
        at += p.text.length;
        return p.path ? <PathLink key={key} text={p.text} path={p.path} more={p.more} grew={grew} />
          : p.rel ? <ShortPath key={`r${key}\n${p.rel}`} text={p.text} rel={p.rel} sid={sid} /> : p.text;
      })}
    </>
  );
}
