// 3.6.0.36: the Session Feed's view choices, kept for this browser only, the way planFold.ts keeps the plan's fold
// (lib/store.ts writeLocal: a click is the choice, no Apply; nothing in the settings file, so 3.6.0.35 reads all a newer
// Halo wrote). Point 8 (the owner: "the timeline in studio session, cool but little usefulness, have that as a button if
// a user wants to see that but default off"): the timeline strip is drawn only while the head's Timeline is on ("1";
// absent or anything else: hidden).
import { createStore, useStore, writeLocal } from "../../lib/store";

const TIMELINE = "halo.studio.session-timeline";

function read(key: string): boolean {
  try {
    return localStorage.getItem(key) === "1";
  } catch {
    return false; // a private window: nothing remembered, off
  }
}

// Point 7 (the owner: "add a button to show the full output so i can follow the full output ... there should be a button
// to completely show full output"): while the head's Full output is on ("1"; absent: off) every row of the Feed is whole,
// the rows that arrive later too.
const FULL = "halo.studio.session-full-output";

const view = createStore<{ timeline: boolean; full: boolean }>({ timeline: read(TIMELINE), full: read(FULL) });
export const useTimelineShown = (): boolean => useStore(view, (s) => s.timeline);
export const useFullOutput = (): boolean => useStore(view, (s) => s.full);

export function toggleFullOutput(): void {
  const full = !view.get().full;
  view.update(() => ({ full }));
  writeLocal(FULL, full ? "1" : "0");
}

export function toggleTimeline(): void {
  const timeline = !view.get().timeline;
  view.update(() => ({ timeline }));
  writeLocal(TIMELINE, timeline ? "1" : "0");
}
