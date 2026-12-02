// The full paths in a row's text (3.6.0.36, the owner: "when halo gives a full path of a deliverable or file, can it
// launch the file explorer when clicked and go to the folder that hosts that file?"). Pure: the Session Feed draws each
// path it finds as a control that asks Studio to show it (POST files/reveal, routes/session/PathText.tsx). Which texts
// count depends on the platform of the harness the row is of (its `os` word, peers/identity.py): on Windows a drive
// path with either slash; on macOS and Linux a path from `/` with at least two parts, or `~/...`. A path starts after
// a space, a line break, a bracket, a quote or a backtick (never inside a word or a URL) and ends at a space, a quote or
// the row's cut; inside quotes or backticks it runs to the closing one on the same line, spaces and all. A full stop or
// a comma after it is the sentence's. The parts joined are the text again, character for character.

export type PathOs = "windows" | "posix";
export type PathPart = { text: string; path?: string };

/** The harness's `os` word ("windows", "linux", "darwin", ...) as the paths it writes; null when it is not known. */
export function pathOs(word: string | null | undefined): PathOs | null {
  const w = String(word || "").toLowerCase();
  if (!w) return null;
  return w.startsWith("win") ? "windows" : "posix";
}

const BEFORE = " \t\r\n([{<=,\"'`";
const QUOTE = "\"'`";
const STOP = /[\s"'`<>|*?…]/;
const CLOSE: Record<string, string> = { ")": "(", "]": "[", "}": "{", ">": "<" };
const SHAPE: Record<PathOs, RegExp> = { windows: /^[A-Za-z]:[\\/][^\\/\s]/, posix: /^(?:\/[^/\s]+\/[^/\s]|~\/[^/\s])/ };
const START: Record<PathOs, RegExp> = { windows: SHAPE.windows, posix: /^(?:\/[^/\s]|~\/[^/\s])/ }; // its first characters

/** Drop what ends a sentence, and a closing bracket the path did not open. */
function trimEnd(p: string): string {
  let s = p;
  while (s) {
    const c = s[s.length - 1];
    if (".,;:!?\"'`".includes(c) || (CLOSE[c] && !s.includes(CLOSE[c]))) s = s.slice(0, -1);
    else break;
  }
  return s;
}

/** The full path that starts at `i`, or "". */
function pathAt(text: string, i: number, os: PathOs): string {
  const prev = i > 0 ? text[i - 1] : " ";
  if (!BEFORE.includes(prev) || !START[os].test(text.slice(i, i + 4))) return "";
  let end = -1;
  if (QUOTE.includes(prev)) {
    const close = text.indexOf(prev, i);
    const line = text.indexOf("\n", i);
    if (close > i && (line < 0 || close < line)) end = close;
  }
  if (end < 0) {
    end = i;
    while (end < text.length && !STOP.test(text[end])) end++;
    if (text[end] === "…") return ""; // the row was cut inside it: no full path
  }
  const p = trimEnd(text.slice(i, end));
  return p.includes("…") || !SHAPE[os].test(p) ? "" : p;
}

/** `text` split into plain parts and full paths (`path` set; its `text` is the path as written). */
export function pathParts(text: string, os: PathOs | null): PathPart[] {
  if (!os || !text) return [{ text }];
  const out: PathPart[] = [];
  let from = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (os === "windows" ? text[i + 1] !== ":" : c !== "/" && c !== "~") continue;
    const p = pathAt(text, i, os);
    if (!p) continue;
    if (i > from) out.push({ text: text.slice(from, i) });
    out.push({ text: p, path: p });
    from = i + p.length;
    i = from - 1;
  }
  if (from < text.length || !out.length) out.push({ text: text.slice(from) });
  return out;
}

const DRAG_PX = 4;

/** Whether a press on a path is a click that opens its folder: the release where the press began (within a few
 *  pixels) and nothing selected. A press that moved is a drag, he is selecting, whether or not the browser selected
 *  anything (a drag that begins at the very left edge of a wrapped line selects nothing in Chrome). `down`/`up` are
 *  null for the keyboard (Enter, Space) and for a click with no press seen. */
export function isPathClick(down: [number, number] | null, up: [number, number] | null, selected: string): boolean {
  if (selected !== "") return false;
  if (!down || !up) return true;
  return Math.hypot(up[0] - down[0], up[1] - down[1]) <= DRAG_PX;
}
