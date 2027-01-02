// This browser's microphones for dictation (3.6.0.51; docs/STUDIO-local-voice.md "Dictation"): the audio inputs of
// navigator.mediaDevices.enumerateDevices. Before the microphone was allowed once the browser gives no labels (and at
// most one empty entry), so the Voice page asks once, from a press ("Allow the microphone to list devices"), and reads
// the list again on `devicechange` (a headset connected or gone). The pick is saved by its label (voice.dictation_mic):
// a device id belongs to one page address, and Studio's port can change between launches. A Bluetooth headset is an
// ordinary input here; the page cannot tell it apart or choose its profile.
import { openMic } from "./voicemic";

export type Mic = { id: string; label: string };

const PSEUDO = new Set(["default", "communications"]); // Chrome's stand-ins for the system's choice

/** The audio inputs with a label (none before a grant). */
export async function listMics(): Promise<Mic[]> {
  const md = navigator.mediaDevices;
  if (!md || !md.enumerateDevices) return [];
  const all = await md.enumerateDevices();
  return all.filter((d) => d.kind === "audioinput" && d.label && !PSEUDO.has(d.deviceId)).map((d) => ({ id: d.deviceId, label: d.label }));
}

/** The microphone permission: granted | prompt | denied, or "unknown" where the browser cannot say. */
export async function micPermission(): Promise<string> {
  try {
    const st = await navigator.permissions.query({ name: "microphone" as PermissionName });
    return st.state;
  } catch {
    return "unknown";
  }
}

/** The one ask (a press): the browser's prompt, every track stopped at once, then the list with its labels. */
export async function allowMics(): Promise<Mic[]> {
  const s = await navigator.mediaDevices.getUserMedia({ audio: true });
  s.getTracks().forEach((t) => t.stop());
  return listMics();
}

/** The device id of the saved label now ("" when it is not here: the default microphone records). */
export function idFor(label: string, mics: Mic[]): string {
  return label ? mics.find((m) => m.label === label)?.id || "" : "";
}

/** Dictation's press with a saved label. Before a grant on this page address the names are empty, so the saved pick
 *  cannot be matched yet: the default microphone opens first (the press's own ask), the list is read again, and when
 *  the saved one is another device that stream stops and `id` says which to open exactly. `gone` only after a list
 *  that had names. `stream`: the default one kept when it is the one to record. */
export async function findMic(label: string): Promise<{ id: string; stream: MediaStream | null; gone: boolean }> {
  let mics = await listMics().catch(() => [] as Mic[]);
  let stream: MediaStream | null = null;
  if (!mics.length) {
    stream = await openMic("");
    mics = await listMics().catch(() => [] as Mic[]);
  }
  const id = idFor(label, mics);
  const track = stream?.getAudioTracks()[0]; // Chrome says "default" as the id of the default one: its name too
  if (stream && id && track?.getSettings().deviceId !== id && track?.label !== label) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
  return { id: stream ? "" : id, stream, gone: !id && mics.length > 0 };
}

export function onMicsChange(fn: () => void): () => void {
  const md = navigator.mediaDevices;
  if (!md || !md.addEventListener) return () => undefined;
  md.addEventListener("devicechange", fn);
  return () => md.removeEventListener("devicechange", fn);
}
