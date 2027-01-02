// Talk's browser side (3.3.9.0 R3): the microphone through getUserMedia (the permission asked once, by the browser),
// recorded as 16-bit mono PCM at the audio context's rate until the second press (a terminal-style press-then-press,
// the same as the TUI's push-to-talk), and the reply's PCM played as it streams in (one AudioBuffer per piece, queued
// back to back) and kept, so the page's <audio> sink can play the whole reply again as a WAV. No PortAudio, nothing to
// install: the browser is the audio device. 3.6.0.51 dictation (routes/session/dictate.ts): startMic takes the chosen
// microphone's device id (asked for exactly, so a device that is gone fails instead of another opening), and stopMic
// may bring the recording to 16 kHz in the page (the speech model's rate: 30 s stays far under Studio's body limit).
export const MAX_S = 30;

type Rec = { ctx: AudioContext; stream: MediaStream; node: ScriptProcessorNode; parts: Float32Array[]; started: number };
let rec: Rec | null = null;

export function micReady(): boolean {
  return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
}

/** Resolves once the microphone gives its first sound (fx jb9: Talk says "recording" only then, so a person's first
 *  words are not lost while a slow machine opens it), or after FIRST_SOUND_MS whatever came. */
export const FIRST_SOUND_MS = 3000;

/** The microphone's stream (the chosen device asked for exactly, or the default one). */
export function openMic(deviceId = ""): Promise<MediaStream> {
  const audio: MediaTrackConstraints = { channelCount: 1, echoCancellation: true };
  if (deviceId) audio.deviceId = { exact: deviceId };
  return navigator.mediaDevices.getUserMedia({ audio });
}

/** `have`: a stream already opened by the same press (dictation's first ask, routes/local/mics.ts findMic). */
export async function startMic(deviceId = "", have: MediaStream | null = null): Promise<void> {
  const stream = have || (await openMic(deviceId));
  const ctx = new AudioContext();
  if (ctx.state === "suspended") await ctx.resume(); // the press is the gesture that lets it run
  const src = ctx.createMediaStreamSource(stream);
  const node = ctx.createScriptProcessor(4096, 1, 1);
  const parts: Float32Array[] = [];
  let heard: () => void = () => {};
  const first = new Promise<void>((resolve) => { heard = resolve; window.setTimeout(resolve, FIRST_SOUND_MS); });
  node.onaudioprocess = (ev) => {
    parts.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
    heard();
  };
  src.connect(node);
  node.connect(ctx.destination);
  rec = { ctx, stream, node, parts, started: performance.now() };
  await first;
}

export function recording(): boolean {
  return rec !== null;
}

/** Seconds recorded so far (0 when nothing records). */
export function recordedS(): number {
  return rec ? (performance.now() - rec.started) / 1000 : 0;
}

/** The second press: the utterance as base64 PCM16, its rate and its seconds (cut at MAX_S); `to` (dictation: 16000)
 *  resamples it in the page first. Every track stops here (a Bluetooth headset goes back to its music profile). */
export async function stopMic(to = 0): Promise<{ b64: string; rate: number; seconds: number }> {
  const r = rec;
  rec = null;
  if (!r) return { b64: "", rate: to || 16000, seconds: 0 };
  r.node.disconnect();
  r.stream.getTracks().forEach((t) => t.stop());
  const from = r.ctx.sampleRate;
  await r.ctx.close();
  const got = Math.min(r.parts.reduce((a, p) => a + p.length, 0), Math.floor(MAX_S * from));
  const flat = new Float32Array(got);
  let i = 0;
  for (const p of r.parts) for (let j = 0; j < p.length && i < got; j += 1, i += 1) flat[i] = p[j];
  const rate = to && to < from ? to : from;
  const n = rate === from ? got : Math.floor((got * rate) / from);
  const pcm = new Int16Array(n);
  for (let k = 0; k < n; k += 1) {
    const x = rate === from ? k : (k * from) / rate, a = Math.floor(x), b = Math.min(a + 1, got - 1);
    const v = flat[a] + (flat[b] - flat[a]) * (x - a); // linear, as the server's own resample (voice/turn.py)
    pcm[k] = Math.max(-32768, Math.min(32767, Math.round(v * 32767)));
  }
  return { b64: toB64(new Uint8Array(pcm.buffer)), rate, seconds: n / rate };
}

/** A recording thrown away (Esc): the tracks stop, nothing is kept. */
export async function dropMic(): Promise<void> {
  const r = rec;
  rec = null;
  if (!r) return;
  r.node.disconnect();
  r.stream.getTracks().forEach((t) => t.stop());
  await r.ctx.close();
}

function toB64(bytes: Uint8Array): string {
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

export function fromB64(b64: string): Uint8Array {
  const s = atob(b64);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i += 1) out[i] = s.charCodeAt(i);
  return out;
}

/** The reply's player: each piece scheduled after the last, and every byte kept for the sink's WAV. */
export class Player {
  private ctx: AudioContext | null = null;
  private at = 0;
  parts: Uint8Array[] = [];
  rate = 24000;

  play(b64: string, rate: number): number {
    const bytes = fromB64(b64);
    this.parts.push(bytes);
    this.rate = rate;
    try {
      if (!this.ctx) this.ctx = new AudioContext();
      if (this.ctx.state === "suspended") void this.ctx.resume();
      const pcm = new Int16Array(bytes.buffer, bytes.byteOffset, Math.floor(bytes.length / 2));
      const buf = this.ctx.createBuffer(1, Math.max(1, pcm.length), rate);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < pcm.length; i += 1) ch[i] = pcm[i] / 32768;
      const node = this.ctx.createBufferSource();
      node.buffer = buf;
      node.connect(this.ctx.destination);
      this.at = Math.max(this.at, this.ctx.currentTime);
      node.start(this.at);
      this.at += buf.duration;
    } catch {
      // no audio output here: the sink keeps the bytes for the <audio> element
    }
    return this.parts.reduce((a, p) => a + p.length, 0);
  }

  /** The whole reply as a WAV (the <audio> sink's source). */
  wav(): Blob {
    const n = this.parts.reduce((a, p) => a + p.length, 0);
    const head = new DataView(new ArrayBuffer(44));
    const w = (o: number, t: string) => [...t].forEach((c, i) => head.setUint8(o + i, c.charCodeAt(0)));
    w(0, "RIFF");
    head.setUint32(4, 36 + n, true);
    w(8, "WAVEfmt ");
    head.setUint32(16, 16, true);
    head.setUint16(20, 1, true);
    head.setUint16(22, 1, true);
    head.setUint32(24, this.rate, true);
    head.setUint32(28, this.rate * 2, true);
    head.setUint16(32, 2, true);
    head.setUint16(34, 16, true);
    w(36, "data");
    head.setUint32(40, n, true);
    return new Blob([head.buffer, ...this.parts.map((p) => p.slice().buffer)], { type: "audio/wav" });
  }

  reset(): void {
    this.parts = [];
    this.at = 0;
  }
}
