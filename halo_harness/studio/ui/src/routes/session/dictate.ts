// Dictation into the Prompt box (3.6.0.51, the owner: "Can halo harness use your mic for voice to text?"; docs/
// STUDIO-local-voice.md "Dictation"). With voice.dictation on, the Dictate button under the box (DictateButton.tsx) or
// the dictation key (voice.dictation_key, Ctrl+Space; shell/keys.ts) records this browser's microphone -- the one
// picked on Local -> Voice, saved by its label and matched to its device id now; gone: the default one, said in a
// line -- until the second press (or the key again); Esc throws it away. Every track stops the moment recording
// stops. The recording goes at 16 kHz to POST local/voice/dictate (the stt server alone, on this machine), and the
// text that comes back is put AT THE CARET of the box (a selection is replaced, a space added where one is needed),
// the keyboard stays there, and nothing is sent: Send is yours. The browser asks for the microphone on the first
// press, never when a page loads. An error is one plain line under the box, by its cause.
import { api, ApiError } from "../../lib/api";
import { createStore, studio, useStore } from "../../lib/store";
import { settings } from "../settings/store";
import { dropMic, MAX_S, micReady, recordedS, startMic, stopMic } from "../local/voicemic";
import { findMic } from "../local/mics";
import { setDraft } from "./promptDraft";
import { openPrompt, prompt } from "./promptStore";

export type DictState = "idle" | "opening" | "recording" | "working";
type Dict = { state: DictState; seconds: number; error: string; note: string };
export const dict = createStore<Dict>({ state: "idle", seconds: 0, error: "", note: "" });
export const useDict = <S,>(select: (s: Dict) => S): S => useStore(dict, select);

export const RATE = 16000;
const VOICE_PAGE = "Local, Voice";

/** A setting's value as the Settings store read it (its default while unset). */
export function setting(key: string, fallback: unknown): unknown {
  const v = settings.get().values[key];
  return v ? (v.set ? v.value : v.default ?? fallback) : fallback;
}
export const dictationOn = (): boolean => setting("voice.dictation", false) === true;
export const keyWord = (): string => String(setting("voice.dictation_key", "ctrl+space") || "ctrl+space").trim().toLowerCase();

/** "ctrl+space" -> "Ctrl+Space" (the tooltip and the help). */
export const keyLabel = (k = keyWord()): string => k.split("+").map((p) => (p ? p[0].toUpperCase() + p.slice(1) : p)).join("+");

/** The dictation key from its words: ctrl, alt, shift (meta too, though Cmd is not used by default) and one key. */
export function isKey(e: KeyboardEvent, word = keyWord()): boolean {
  const parts = word.split("+").map((p) => p.trim()).filter(Boolean);
  const key = parts.pop() || "";
  if (!key || parts.includes("ctrl") !== e.ctrlKey || parts.includes("alt") !== e.altKey
      || parts.includes("shift") !== e.shiftKey || parts.includes("meta") !== e.metaKey) return false;
  const code = (e.code || "").toLowerCase(), k = (e.key || "").toLowerCase();
  return code === key || code === `key${key}` || code === `digit${key}` || k === key || (key === "space" && k === " ");
}

/** The text put at [a, b) of `value`: a space before and after where the neighbours need one; the caret after it. */
export function insertAt(value: string, a: number, b: number, text: string): { value: string; caret: number } {
  const before = value.slice(0, a), after = value.slice(b), t = text.trim();
  const lead = before && !/\s$/.test(before) ? " " : "", tail = after && !/^\s/.test(after) ? " " : "";
  return { value: before + lead + t + tail + after, caret: (before + lead + t).length };
}

let box: HTMLTextAreaElement | null = null;
let asked = 0; // the key opened the Prompt panel: start once its box is there (within a few seconds)
let pending = false, thrown = false, timer = 0;

/** The Prompt box, while dictation can put text into it (DictateButton.tsx). */
export function setBox(el: HTMLTextAreaElement | null): void {
  box = el;
  if (el && asked && Date.now() - asked < 4000) {
    asked = 0;
    void toggle();
  }
}

const set = (p: Partial<Dict>) => dict.update(() => p);
const fail = (error: string) => set({ state: "idle", seconds: 0, error });

/** The browser's refusal in plain words, by its cause. */
export function micWhy(e: unknown): string {
  const name = (e as { name?: string })?.name || "";
  if (name === "NotAllowedError" || name === "SecurityError")
    return "The microphone was refused. Allow it again in the browser's site settings (the icon in the address bar), and check the system's microphone privacy setting.";
  if (name === "NotFoundError") return `No microphone was found. Connect one, or pick one on ${VOICE_PAGE}.`;
  if (name === "NotReadableError" || name === "AbortError") return "The microphone is busy or failed: another program may hold it.";
  if (name === "OverconstrainedError") return `The chosen microphone is gone. Pick another on ${VOICE_PAGE}.`;
  return `The microphone did not open: ${String(e)}`;
}

/** The server's refusal by its cause (studio/voice_dictate.py). */
function serverWhy(e: unknown): string {
  if (!(e instanceof ApiError)) return `Dictation failed: ${String(e)}`;
  const cause = String(e.data.cause || "");
  if (cause === "missing") return `The speech model or the voice extra is missing: ${e.message}. ${VOICE_PAGE} says what to install or download.`;
  if (cause === "empty") return "Nothing was heard. Speak closer to the microphone, or pick another on " + VOICE_PAGE + ".";
  return e.message;
}

function escKey(e: KeyboardEvent): void {
  if (e.key !== "Escape" || dict.get().state === "idle") return;
  e.preventDefault();
  e.stopImmediatePropagation();
  void discard();
}

function quiet(): void {
  window.clearInterval(timer);
  timer = 0;
  window.removeEventListener("keydown", escKey, true);
}

async function start(): Promise<void> {
  if (!window.isSecureContext || !micReady())
    return fail("The microphone works only on this machine's own address (127.0.0.1 or localhost): open the address halo studio printed.");
  set({ state: "opening", seconds: 0, error: "", note: "" });
  thrown = false;
  window.addEventListener("keydown", escKey, true);
  const label = String(setting("voice.dictation_mic", "") || "");
  let id = "", note = "", have: MediaStream | null = null;
  if (label) {
    let gone = false;
    try {
      ({ id, stream: have, gone } = await findMic(label)); // no names before a grant: the default opens, then the list
    } catch (e) {
      return (quiet(), fail(micWhy(e)));
    }
    if (gone) note = `The chosen microphone (${label}) is not here: the default microphone records.`;
  }
  try {
    await startMic(id, have);
  } catch (e) {
    const name = (e as { name?: string })?.name || "";
    if (!id || (name !== "OverconstrainedError" && name !== "NotFoundError")) return (quiet(), fail(micWhy(e)));
    note = `The chosen microphone (${label}) is gone: the default microphone records.`;
    try {
      await startMic("");
    } catch (e2) {
      return (quiet(), fail(micWhy(e2)));
    }
  }
  if (thrown) return void (await dropMic()); // Esc while it opened: the tracks stop now
  set({ state: "recording", seconds: 0, note });
  timer = window.setInterval(() => {
    const s = recordedS();
    set({ seconds: Math.floor(s) });
    if (s >= MAX_S) void finish(true);
  }, 250);
}

async function finish(limit = false): Promise<void> {
  quiet();
  window.addEventListener("keydown", escKey, true); // Esc while it is heard: the text is not put in
  set({ state: "working" });
  const got = await stopMic(RATE);
  try {
    if (got.seconds < 0.1) return fail("Nothing was heard: the recording was too short.");
    const r = await api.post<{ text: string }>("local/voice/dictate", { pcm_b64: got.b64, rate: got.rate });
    if (thrown) return;
    put(r.text || "");
    const said = limit ? `The recording limit (${MAX_S} s) was reached: what came before it is in the box.` : "";
    set({ state: "idle", seconds: 0, error: "", note: said || dict.get().note });
  } catch (e) {
    if (!thrown) fail(serverWhy(e));
  } finally {
    window.removeEventListener("keydown", escKey, true);
  }
}

/** The text at the box's caret (its selection replaced); the keyboard back in the box; nothing sent. */
function put(text: string): void {
  if (!text.trim()) return;
  const draft = prompt.get().draft, el = box && box.isConnected ? box : null;
  const a = el ? Math.min(el.selectionStart, draft.length) : draft.length, b = el ? Math.min(el.selectionEnd, draft.length) : draft.length;
  const got = insertAt(draft, a, b, text);
  setDraft(got.value, a);
  window.setTimeout(() => {
    if (!el || !el.isConnected) return;
    el.focus({ preventScroll: true });
    el.setSelectionRange(got.caret, got.caret);
  }, 0);
}

/** Esc: the recording (or the text on its way) is thrown away; every track stops. */
export async function discard(): Promise<void> {
  thrown = true;
  quiet();
  await dropMic();
  set({ state: "idle", seconds: 0, error: "", note: "Dictation discarded." });
}

/** The Dictate button went away (the Prompt panel folded, Session left, dictation switched off) while it recorded
 *  or the text was on its way: it ends as Esc ends it. Every track stops and nothing is put in. */
export function leave(): void {
  if (dict.get().state !== "idle") void discard();
}

/** The button and the key: start, or stop and put the text in. */
export async function toggle(): Promise<void> {
  if (pending) return;
  pending = true;
  try {
    const st = dict.get().state;
    if (st === "recording") await finish();
    else if (st === "idle") await start();
  } finally {
    pending = false;
  }
}

/** The dictation key (shell/keys.ts, the capture phase): only with dictation on and Session on the screen; with the
 *  Prompt panel closed it opens first (as Alt+Enter) and the recording starts once its box is there. */
export function onDictationKey(e: KeyboardEvent): void {
  if (e.defaultPrevented || !isKey(e) || !dictationOn() || studio.get().section !== "session") return;
  e.preventDefault();
  if (e.repeat) return;
  if (box && box.isConnected) return void toggle();
  if (dict.get().state === "recording") return void toggle();
  asked = Date.now();
  openPrompt();
}
