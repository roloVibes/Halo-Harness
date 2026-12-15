// The paths in a row's text (3.6.0.36, the owner: "when halo gives a full path of a deliverable or file, can it
// launch the file explorer when clicked and go to the folder that hosts that file?"; 3.6.0.39: "I want to click on files
// in the chat of halo harness and then it open a browser to where that file is"). Pure: the Session view draws each
// path it finds as a control that asks Studio to show it (POST files/reveal, routes/session/PathText.tsx). Which texts
// count depends on the platform of the harness the row is of (its `os` word, peers/identity.py).
// * A full path: on Windows a drive path with either slash; on macOS and Linux a path from `/` with at least two parts,
//   or `~/...`. It starts after a space, a line break, a bracket, a quote, a backtick or a `*` (never inside a word or a
//   URL) and ends at a space, a quote or the row's cut; inside quotes or backticks it runs to the closing one on the
//   same line, spaces and all. A full stop or a comma after it is the sentence's. A control by its shape alone.
// * A short name (3.6.0.39): a path from the session's folder (`src/app.py`, `./run`; on Windows also `src\app.py`,
//   `.\run.ps1`) or a file name (`README.md`, `.env`). Without `./` its last name ends in `.` and a letter (an ending of
//   up to ten letters or digits); no `..`, no `~`, no `:`. It starts at the text's start or after a space, a bracket, a
//   quote, `=`, `,` or `*`, and must end at the text's end, a space or a mark that ends a sentence or a bracket (`#` too:
//   a link written out); anything else right after it (a letter, `/`, `(`, `@`, `…`) makes it no candidate at all. It
//   is plain text until the session's folder is asked about it (PathText.tsx); the text alone never says it is a file.
// * A line tail (`:12`, `:12:3`) right after either is drawn with the control and never sent.
// The parts joined are the text again, character for character (tests/fixtures/path_candidates.json is the one table
// this grammar and the terminal's, tui/path_click.py, both answer).

export type PathOs = "windows" | "posix";
/** `path`: a full path (sent as is); `rel`: a short name, looked for in the session's folder. `text` is as drawn. */
export type PathPart = { text: string; path?: string; rel?: string };

/** The harness's `os` word ("windows", "linux", "darwin", ...) as the paths it writes; null when it is not known. */
export function pathOs(word: string | null | undefined): PathOs | null {
  const w = String(word || "").toLowerCase();
  if (!w) return null;
  return w.startsWith("win") ? "windows" : "posix";
}

const BEFORE = " \t\r\n([{<=,*\"'`";
const QUOTE = "\"'`";
const STOP = /[\s"'`<>|*?…]/;
const CLOSE: Record<string, string> = { ")": "(", "]": "[", "}": "{", ">": "<" };
const SHAPE: Record<PathOs, RegExp> = { windows: /^[A-Za-z]:[\\/][^\\/\s]/, posix: /^(?:\/[^/\s]+\/[^/\s]|~\/[^/\s])/ };
const START: Record<PathOs, RegExp> = { windows: SHAPE.windows, posix: /^(?:\/[^/\s]|~\/[^/\s])/ }; // its first characters
const TAIL = /^:\d{1,7}(?::\d{1,7})?(?!\d)/;
const LINE_AT = /:\d/g;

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

/** A full path's line tail: the first `:` (past a drive's) with a digit after it ends the path. [sent, drawn]. */
function cutTail(p: string, os: PathOs): [string, string] {
  LINE_AT.lastIndex = os === "windows" ? 2 : 0;
  const m = LINE_AT.exec(p);
  if (!m) return [p, p];
  const path = p.slice(0, m.index);
  const t = TAIL.exec(p.slice(m.index));
  return [path, path + (t ? t[0] : "")];
}

/** The full path that starts at `i` as [sent, drawn], or null. */
function pathAt(text: string, i: number, os: PathOs): [string, string] | null {
  const prev = i > 0 ? text[i - 1] : " ";
  if (!BEFORE.includes(prev) || !START[os].test(text.slice(i, i + 4))) return null;
  let end = -1;
  if (QUOTE.includes(prev)) {
    const close = text.indexOf(prev, i);
    const line = text.indexOf("\n", i);
    if (close > i && (line < 0 || close < line)) end = close;
  }
  if (end < 0) {
    end = i;
    while (end < text.length && !STOP.test(text[end])) end++;
    if (text[end] === "…") return null; // the row was cut inside it: no full path
  }
  const [p, drawn] = cutTail(trimEnd(text.slice(i, end)), os);
  return p.includes("…") || !SHAPE[os].test(p) ? null : [p, drawn];
}

const S_BEFORE = " \t\r\n([{<=,*\"'`";
const S_AFTER = ".,;:!?)]}>*\"'`#";
const NAME = /[\p{L}\p{N}_.+-]+/uy;
const ENDING = /\.[A-Za-z][A-Za-z0-9]{0,9}$/;
const SHORT_MAX = 400;

/** The short name that starts at `i` as [sent, drawn], or null (and no shorter one is tried). */
function shortAt(text: string, i: number, os: PathOs): [string, string] | null {
  if (i > 0 && !S_BEFORE.includes(text[i - 1])) return null;
  const sep = (c: string) => c === "/" || (os === "windows" && c === "\\");
  const dotted = text[i] === "." && sep(text[i + 1] || "");
  let j = dotted ? i + 2 : i;
  let last = j;
  for (;;) {
    NAME.lastIndex = j;
    const m = NAME.exec(text);
    if (!m) return null; // an empty name (`a//b`, `src/` then a space, a leading `/`, `~`, `\`)
    last = j;
    j += m[0].length;
    const name = m[0];
    if (name === "..") return null;
    if (sep(text[j] || "")) {
      j++;
      continue;
    }
    break;
  }
  while (j > last && text[j - 1] === ".") j--; // the sentence's full stops are not the name's
  const name = text.slice(last, j);
  if (!name || name === ".." || (!dotted && !ENDING.test(name))) return null;
  const sent = text.slice(i, j);
  if (sent.length > SHORT_MAX) return null;
  const t = TAIL.exec(text.slice(j, j + 17));
  const end = j + (t ? t[0].length : 0);
  const after = text[end];
  if (after !== undefined && !/\s/.test(after) && !S_AFTER.includes(after)) return null;
  return [sent, text.slice(i, end)];
}

/** `text` split into plain parts, full paths (`path` set) and short names (`rel` set); each `text` as written. */
export function pathParts(text: string, os: PathOs | null): PathPart[] {
  if (!os || !text) return [{ text }];
  const out: PathPart[] = [];
  let from = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const full = (os === "windows" ? text[i + 1] === ":" : c === "/" || c === "~") ? pathAt(text, i, os) : null;
    const found = full || shortAt(text, i, os);
    if (!found) continue;
    if (i > from) out.push({ text: text.slice(from, i) });
    out.push(full ? { text: found[1], path: found[0] } : { text: found[1], rel: found[0] });
    from = i + found[1].length;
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
