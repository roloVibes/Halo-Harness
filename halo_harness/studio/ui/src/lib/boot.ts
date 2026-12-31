// What the served page says about this harness (studio/setup_check_state.py boot_attrs; 3.6.0.48: the live session
// and the pack sections from the keyed GET boot, loadBoot) as data- attributes on <html>: read once on load.
// lib/store.ts re-exports these (3.3.2.0 R1: split out of it to keep it under the 250-line cap).
import type { PackSectionId } from "./store";
import { call, token } from "./api";

/** 3.6.0.48 (L889): the newest live session and the running packs' sections come from the keyed `GET /api/boot`
 *  (studio/session_open.py boot_data), never from the unkeyed index.html. The page waits for this before its first
 *  paint (the top-level await below: every module that imports this one, lib/store.ts and the packs' store among
 *  them, runs after it), so the readers below see them on <html> as before; no key, an older server or no answer
 *  within 4 s: the page paints without them (Agents first, a saved pack section waits for `GET pack/registry`). */
export async function loadBoot(): Promise<void> {
  if (!token()) return;
  try {
    const got = await call<{ live_session?: unknown; pack_sections?: unknown }>("GET", "boot", undefined, undefined, AbortSignal.timeout(4000));
    const root = document.documentElement.dataset;
    if (typeof got.live_session === "string") root.liveSession = got.live_session;
    if (Array.isArray(got.pack_sections) && got.pack_sections.length) root.packSections = JSON.stringify(got.pack_sections);
  } catch {
    /* the page paints without them */
  }
}

await loadBoot();

/** 3.1.4.0 R2: this harness's newest live session (3.6.0.48: from GET boot, loadBoot). */
export function bootLiveSession(): string {
  try {
    return document.documentElement.dataset.liveSession || "";
  } catch {
    return "";
  }
}

/** A running pack's own section as the served page names it (`data-pack-sections`, 3.2.1.0 R1). */
export type BootPackSection = { id: PackSectionId; pack: string; title: string };

/** 3.2.1.0 R1: the running packs' sections (3.6.0.48: from GET boot, loadBoot), so a saved
 *  pack section is the first paint; [] when the page names none (no pack runs, or an older server). */
export function bootPackSections(): BootPackSection[] {
  try {
    const raw = document.documentElement.dataset.packSections;
    const got: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(got)
      ? got.filter((s): s is BootPackSection => !!s && typeof s.id === "string" && s.id.includes("--") && typeof s.title === "string")
      : [];
  } catch {
    return [];
  }
}

/** 3.3.0.0 R3: the served page says no provider is set up yet (studio/setup_check_state.py boot_attrs). */
export function bootNoProvider(): boolean {
  try {
    return document.documentElement.dataset.noProvider === "1";
  } catch {
    return false;
  }
}
