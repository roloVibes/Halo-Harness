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

const view = createStore<{ timeline: boolean }>({ timeline: read(TIMELINE) });
export const useTimelineShown = (): boolean => useStore(view, (s) => s.timeline);

export function toggleTimeline(): void {
  const timeline = !view.get().timeline;
  view.update(() => ({ timeline }));
  writeLocal(TIMELINE, timeline ? "1" : "0");
}
