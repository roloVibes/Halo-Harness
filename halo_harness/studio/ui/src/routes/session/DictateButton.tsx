// The Prompt box's Dictate button (3.6.0.51; the logic is dictate.ts): drawn only while voice.dictation is on. A real
// toggle button: aria-pressed, the fixed label "Dictate", the key in its title; while it records, the icon, the word
// Recording and the seconds show it beyond colour. A press keeps the keyboard in the box (its mouse-down is stopped).
// The one line beside it, under the box (PromptComposer.tsx draws both in one row there): the error by its cause, or a note (the chosen microphone gone, the limit reached).
import { useEffect, type RefObject } from "react";
import { useStore } from "../../lib/store";
import { Button, Icon } from "../../lib/ui";
import { settings, startSettings } from "../settings/store";
import { MAX_S } from "../local/voicemic";
import { dictationOn, keyLabel, leave, setBox, toggle, useDict } from "./dictate";

/** Whether dictation is on (the Settings store: voice.dictation, read again when config.json moves). */
export function useDictation(): boolean {
  useEffect(() => startSettings(), []);
  return useStore(settings, () => dictationOn());
}

export function DictateButton({ box, off }: { box: RefObject<HTMLTextAreaElement | null>; off: boolean }) {
  const st = useDict((s) => s.state);
  const secs = useDict((s) => s.seconds);
  const key = useStore(settings, () => keyLabel());
  useEffect(() => {
    if (off) return;
    setBox(box.current);
    return () => {
      setBox(null);
      leave(); // no box to put text in: a recording that runs ends here, its microphone closed
    };
  }, [box, off]);
  const rec = st === "recording";
  const title = rec ? `Stop and put the text in the box (${key}); Esc throws it away` :
    `Dictate into this box: this browser's microphone, the text at the caret, nothing sent (${key}; up to ${MAX_S} s)`;
  return (
    <Button size="sm" icon={<Icon name={rec ? "stop" : "mic"} />} aria-pressed={rec} aria-label="Dictate" disabled={off || st === "working" || st === "opening"}
            onMouseDown={(e) => e.preventDefault()} onClick={() => void toggle()} title={title} data-testid="prompt-dictate"
            data-state={st} data-seconds={rec ? secs : undefined} className={rec ? "spp-dictate-on" : undefined}>
      Dictate{rec && <span className="spp-dictate-rec mono" data-testid="prompt-dictate-rec"> · Recording {secs} s</span>}
      {st === "working" && <span className="spp-dictate-rec mono"> · making the text</span>}
    </Button>
  );
}

export function DictateLine() {
  const error = useDict((s) => s.error);
  const note = useDict((s) => s.note);
  if (!error && !note) return null;
  return <p className="spp-dictate-line mono" data-testid="prompt-dictate-line" data-error={error ? true : undefined} role="status">{error || note}</p>;
}
