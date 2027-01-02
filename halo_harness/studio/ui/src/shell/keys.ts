// Global keys: the digit keys switch sections in the registry's order (routes/index.tsx SECTIONS; 3.1.6.0 R6: Session Alt+1;
// 3.3.16.0 R2: Agents Alt+2, Local Alt+3, Packs Alt+4, Setup Alt+5, Settings Alt+6 -- Fleet folded into Agents;
// then the pack's own sections: Alt+7, Alt+8, Alt+9, Alt+0, the others by their rail row), Ctrl/Cmd+K toggles the palette,
// `?` (Shift+/) opens "How this works" for the section (a focused panel
// takes `?` first for its own help), Esc closes the palette, then the
// Inspector. A key a panel, a menu or a dialog already handled (its default
// prevented) stops there. 3.3.2.0 R1: F toggles Focus (useFocusKey, after the
// hop keys: where F already follows an agent or the Log, or fits the Roles
// canvas, that F wins and Shift+F is Focus). 3.3.11.0 R1: Alt+Enter opens Session's Prompt panel, the keyboard in its box.
// 3.6.0.51: Ctrl+Space (voice.dictation_key) starts and stops dictation into that box while voice.dictation is on and
// Session shows (routes/session/dictate.ts), in the capture phase, so it works while the box has the keyboard; the
// Prompt panel opens first when it is closed. Cmd is not used: on a Mac it is Ctrl+Space too.
import { useEffect } from "react";
import { closeHelp, goSection, openHelp, studio, toggleFocus } from "../lib/store";
import { sections } from "../routes";
import { openPrompt } from "../routes/session/promptStore";
import { onDictationKey } from "../routes/session/dictate";
import { startSettings } from "../routes/settings/store";

const TYPING = "input, textarea, select, [contenteditable]";

export function useGlobalKeys(): void {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      const mod = e.ctrlKey || e.metaKey;
      if (mod && !e.altKey && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        studio.update((s) => ({ paletteOpen: !s.paletteOpen }));
        return;
      }
      // 3.3.5.0 R1: Digit0 is the tenth slot; Digit1..9 the first nine (3.3.16.0 R2: the six core, then packs')
      const slot = /^Digit[0-9]$/.test(e.code) ? (Number(e.code.slice(5)) || 10) : 0;
      const def = e.altKey && !mod && !e.shiftKey && slot ? sections()[slot - 1] : undefined;
      if (def && def.kbd) {
        e.preventDefault();
        goSection(def.id);
        return;
      }
      if (e.altKey && !mod && !e.shiftKey && e.key === "Enter") {
        e.preventDefault();
        openPrompt();
        return;
      }
      const typing = (e.target as HTMLElement | null)?.closest?.(TYPING);
      if (e.key === "?" && !mod && !e.altKey && !typing) {
        e.preventDefault();
        const s = studio.get();
        if (s.help) closeHelp();
        else openHelp(s.section);
        return;
      }
      if (e.key === "Escape") {
        const s = studio.get();
        // what Esc closed is taken: the hop keys (Esc unpins the mini stream) leave it alone
        if (s.paletteOpen) (e.preventDefault(), studio.update(() => ({ paletteOpen: false })));
        else if (s.inspector) (e.preventDefault(), studio.update(() => ({ inspector: null })));
      }
    };
    window.addEventListener("keydown", onKey);
    startSettings(); // voice.dictation and its key (read once, again when config.json moves)
    window.addEventListener("keydown", onDictationKey, true);
    return () => (window.removeEventListener("keydown", onKey), window.removeEventListener("keydown", onDictationKey, true));
  }, []);
}

/** 3.3.2.0 R1: F (or Shift+F) outside a text field, with nothing open over the page, toggles Focus. App registers
 *  it after the hop keys (routes/fleet/hop.ts), so an F a section already uses is taken there first. */
export function useFocusKey(): void {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      if (e.key !== "f" && e.key !== "F") return;
      if ((e.target as HTMLElement | null)?.closest?.(TYPING)) return;
      const s = studio.get();
      if (s.paletteOpen || s.help || document.querySelector("[role=dialog]")) return;
      e.preventDefault();
      toggleFocus();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
