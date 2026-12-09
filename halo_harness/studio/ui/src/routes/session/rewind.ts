// 3.6.0.37 P12b, rewind from Studio: "Rewind to here" on a prompt's row of the Session feed (PromptFeed.tsx) opens one
// dialog (RewindAsk.tsx) filled from the session's answer to `rewind` with `preview` (agent/rewind_door.py: nothing is
// written), with three picks; Rewind sends `rewind` with the pick and the session answers its line once its worker did
// it (or the one line saying why not). After a rewind that took the conversation back, that prompt's row and every row
// after it leave the feed (the `cuts`, kept in memory only) and the line shows in their place. A prompt is named by its
// log seq (its `user_message` frame or transcript entry carries it).
import { api, ApiError } from "../../lib/api";
import { createStore, useStore } from "../../lib/store";
import { addNote } from "./promptStore";
import type { Cut } from "./promptRows";
import { REWIND_WHATS, type RewindFiles, type RewindWhat } from "./promptWords";

export type Half = RewindFiles & { ok: boolean; why: string };
export type Preview = { refused: string; prompt: number | null; turn: number | null; line: string; files: Half; conversation: Half };
export type RewindAsk = { sid: string; seq: number; from: number; to: number; preview: Preview | null; error: string; what: RewindWhat; going: boolean };
type State = { ask: RewindAsk | null; cuts: Cut[] };

export const rewind = createStore<State>({ ask: null, cuts: [] });
export const useRewind = <S,>(pick: (s: State) => S): S => useStore(rewind, pick);

async function send<T>(sid: string, body: Record<string, unknown>): Promise<T> {
  const r = await api.post<{ result?: T }>(`sessions/${encodeURIComponent(sid)}/command`, { cmd: "rewind", ...body });
  return (r.result || {}) as T;
}

const why = (e: unknown): string => (e instanceof ApiError ? e.message : String(e)) || "the session did not answer";

/** "" when the pick can work, else its reason (the files half needs a file Halo changed since that prompt). */
export function offWhy(p: Preview, what: RewindWhat): string {
  if (what === "files") return p.files.ok ? "" : p.files.why;
  if (what === "conversation") return p.conversation.ok ? "" : p.conversation.why;
  return !p.files.ok ? p.files.why : p.conversation.ok ? "" : p.conversation.why;
}

const firstPick = (p: Preview): RewindWhat => REWIND_WHATS.find((w) => !offWhy(p, w)) || "both";
const same = (a: RewindAsk | null, sid: string, seq: number) => !!a && a.sid === sid && a.seq === seq;

/** The row's link: the dialog opens at once and fills when the preview comes back. `from`: the row's time; `to`: the
 *  newest row's time now (the rows a rewind takes out of the feed). */
export async function openRewind(sid: string, seq: number, from: number, to: number): Promise<void> {
  rewind.update(() => ({ ask: { sid, seq, from, to, preview: null, error: "", what: "both", going: false } }));
  try {
    const p = await send<Preview>(sid, { prompt_seq: seq, preview: true });
    rewind.update((s) => (same(s.ask, sid, seq) ? { ask: { ...s.ask!, preview: p, what: firstPick(p) } } : {}));
  } catch (e) {
    rewind.update((s) => (same(s.ask, sid, seq) ? { ask: { ...s.ask!, error: why(e) } } : {}));
  }
}

export const closeRewind = (): void => rewind.update(() => ({ ask: null }));
export const pickRewind = (what: RewindWhat): void => rewind.update((s) => (s.ask ? { ask: { ...s.ask, what } } : {}));

/** Rewind with the pick: done -> the line in the feed (and the rows taken back out of it); refused -> its line in the
 *  dialog, which then has no Rewind button. */
export async function doRewind(): Promise<void> {
  const a = rewind.get().ask;
  if (!a?.preview || a.going) return;
  rewind.update((s) => (s.ask ? { ask: { ...s.ask, going: true } } : {}));
  try {
    const r = await send<{ state?: string; line?: string }>(a.sid, { prompt_seq: a.seq, what: a.what });
    if (r.state === "refused") {
      rewind.update((s) => (same(s.ask, a.sid, a.seq) ? { ask: { ...s.ask!, going: false, preview: { ...a.preview!, refused: String(r.line || "") } } } : {}));
      return;
    }
    if (r.state === "done" && a.what !== "files") rewind.update((s) => ({ cuts: [...s.cuts, { sid: a.sid, from: a.from, to: a.to }] }));
    addNote(a.sid, String(r.line || ""));
    closeRewind();
  } catch (e) {
    rewind.update((s) => (same(s.ask, a.sid, a.seq) ? { ask: { ...s.ask!, going: false, error: why(e) } } : {}));
  }
}
