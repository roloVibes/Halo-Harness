// Local -> Voice, Dictation (3.6.0.51; docs/STUDIO-local-voice.md "Dictation"): the switch for the Prompt box's
// Dictate button and its key, and its picks, each saved the moment it is picked (POST settings/set, no Apply): the
// speech-to-text model (from the catalog, with its size and whether it is on this machine), where it runs (auto, the
// processor, the graphics card), this browser's microphone (saved by its label; the list needs the microphone allowed
// once, asked from a press), and how long the speech model stays loaded after a dictation. What is missing (the voice
// extra, the model) is said with the existing install line or Download. The stt server dictation started: one line
// (the model, where, its size, when it is released) and Release now (the server's Stop).
import { useEffect, useState } from "react";
import { useStore } from "../../lib/store";
import { Button } from "../../lib/ui";
import { setValue, settings, startSettings } from "../settings/store";
import { setting, keyLabel } from "../session/dictate";
import { allowMics, listMics, micPermission, onMicsChange, type Mic } from "./mics";
import { cancelDownload, download, server, useVoice } from "./voicestore";

const IDLE = [0, 30, 60, 300, 900];
const WHERE: Record<string, string> = { auto: "auto", cpu: "the processor", cuda: "the graphics card" };
const secs = (n: number) => (n === 0 ? "released after each dictation" : n < 120 ? `${n} s` : `${n / 60} min`);

function Mics() {
  const saved = useStore(settings, () => String(setting("voice.dictation_mic", "") || ""));
  const [mics, setMics] = useState<Mic[]>([]);
  const [perm, setPerm] = useState("unknown");
  const [err, setErr] = useState("");
  useEffect(() => {
    const read = () => void listMics().then(setMics).catch(() => setMics([]));
    void micPermission().then((p) => (setPerm(p), p === "granted" && read()));
    return onMicsChange(read);
  }, []);
  const ask = async () => {
    try {
      setMics(await allowMics());
      setPerm("granted");
      setErr("");
    } catch (e) {
      setErr(`The browser did not allow the microphone (${(e as { name?: string })?.name || String(e)}): allow it in the site settings (the icon in the address bar) and the system's microphone privacy setting.`);
    }
  };
  const here = !saved || mics.some((m) => m.label === saved);
  const why = mics.length ? " (not here now: the default records)" : ""; // no names yet: nothing to say it is gone
  return (
    <div className="vc-dict-row">
      <label className="mono">microphone{" "}
        <select value={saved} onChange={(e) => void setValue("voice.dictation_mic", e.target.value)} data-testid="voice-dict-mic">
          <option value="">System default</option>
          {mics.map((m) => <option key={m.id} value={m.label}>{m.label}</option>)}
          {!here && <option value={saved}>{saved}{why}</option>}
        </select>
      </label>
      {!mics.length && perm !== "denied" && (
        <Button size="sm" onClick={() => void ask()} data-testid="voice-dict-allow"
                title="The browser asks once; the microphone closes at once, only the names are read">Allow the microphone to list devices</Button>
      )}
      {perm === "denied" && <span className="mono muted" data-testid="voice-dict-denied">the microphone is refused here: allow it in the site settings</span>}
      {err && <span className="mono lc-said" data-testid="voice-dict-allow-said">{err}</span>}
    </div>
  );
}

function Missing() {
  const gone = useVoice((v) => v.view?.dictation?.missing);
  const confirm = useVoice((v) => v.confirm);
  if (!gone || !gone.length) return null;
  return (
    <ul className="vc-dict-missing" data-testid="voice-dict-missing">
      {gone.map((g) => (
        <li key={g.what} className="mono" data-what={g.what}>{g.line}{" "}
          {g.what === "model" && g.model && (confirm[g.model] ? (
            <span className="vc-confirm">
              <span data-testid="voice-dict-download-confirm">{confirm[g.model]}</span>
              <Button size="sm" variant="primary" onClick={() => void download(g.model || "", true)}>Download</Button>
              <Button size="sm" variant="ghost" onClick={() => cancelDownload(g.model || "")}>Cancel</Button>
            </span>
          ) : <Button size="sm" onClick={() => void download(g.model || "")} data-testid="voice-dict-download"
                      title="The size and the folder first; nothing downloads until you confirm">Download</Button>)}
        </li>
      ))}
    </ul>
  );
}

function Held() {
  const held = useVoice((v) => v.view?.dictation?.held);
  const busy = useVoice((v) => v.busy === "server|stt");
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!held) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [held]);
  if (!held) return null;
  const left = Math.max(0, Math.round(held.release_at - now / 1000));
  return (
    <p className="mono vc-dict-held" data-testid="voice-dict-held">
      {held.line} (in about {left} s).{" "}
      <Button size="sm" disabled={busy} onClick={() => void server("stt", "stop")} data-testid="voice-dict-release" title={held.cli}>Release now</Button>
    </p>
  );
}

export function VoiceDictation() {
  useEffect(() => startSettings(), []);
  const on = useStore(settings, () => setting("voice.dictation", false) === true);
  const model = useStore(settings, () => String(setting("voice.stt_model", "faster-whisper:small.en")));
  const device = useStore(settings, () => String(setting("voice.device", "auto")));
  const idle = useStore(settings, () => Number(setting("voice.dictation_idle_s", 60)));
  const key = useStore(settings, () => keyLabel());
  const d = useVoice((v) => v.view?.dictation);
  const rows = useVoice((v) => v.view?.catalog);
  const stt = (rows || []).filter((r) => r.kind === "stt");
  return (
    <section className="pool-block" aria-label="Dictation" data-testid="voice-dictation">
      <div className="rail-label mono">DICTATION · THE PROMPT BOX</div>
      <label className="mono vc-dict-switch">
        <input type="checkbox" role="switch" checked={on} onChange={(e) => void setValue("voice.dictation", e.target.checked)} data-testid="voice-dict-switch" />
        {" "}Dictation in the prompt box
      </label>
      <p className="mono muted vc-line">
        A Dictate button under Session's Prompt box, and {key}: what you say goes into the box at the caret as text.
        Nothing is sent until you press Send. Esc throws a recording away; a recording is at most {d?.max_s || 30} s.
      </p>
      <div className="vc-dict-row">
        <label className="mono">speech model{" "}
          <select value={model} onChange={(e) => void setValue("voice.stt_model", e.target.value)} data-testid="voice-dict-model">
            {stt.map((r) => (
              <option key={r.name} value={r.name} disabled={!r.built}>
                {r.name} · {r.present ? "on this machine" : r.built ? `not here: ${r.download_gb} GB to download` : "no engine in this build"} · {r.gpu_gb} GB on the card, {r.cpu_gb} GB on the processor
              </option>
            ))}
          </select>
        </label>
        <label className="mono">runs on{" "}
          <select value={device} onChange={(e) => void setValue("voice.device", e.target.value)} data-testid="voice-dict-device">
            {Object.entries(WHERE).map(([k, w]) => <option key={k} value={k}>{w}</option>)}
          </select>
        </label>
      </div>
      {d?.auto && <p className="mono muted vc-line" data-testid="voice-dict-auto">{d.auto}.</p>}
      {d?.where && <p className="mono vc-line" data-testid="voice-dict-where">{d.where}.</p>}
      <Missing />
      <Mics />
      <div className="vc-dict-row">
        <label className="mono">stays loaded after a dictation{" "}
          <select value={idle} onChange={(e) => void setValue("voice.dictation_idle_s", Number(e.target.value))} data-testid="voice-dict-idle">
            {(IDLE.includes(idle) ? IDLE : [...IDLE, idle].sort((a, b) => a - b)).map((n) => <option key={n} value={n}>{secs(n)}</option>)}
          </select>
        </label>
      </div>
      <p className="mono muted vc-line">
        A speech server that dictation started is stopped after that time without a dictation, so its memory (on the
        graphics card or not) is free for the session's own local model. A server you started yourself is never stopped.
      </p>
      <Held />
    </section>
  );
}
