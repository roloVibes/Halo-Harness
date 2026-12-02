// The Setup section's store (3.3.0.0 R1): `GET setup/state` read once and
// again whenever config.json or a lineup moves on disk (`files_changed`: a
// `halo config set` in a terminal, another Studio, the wizard), each block's
// pick (what its Save writes, kept apart from what is saved, so a change on
// disk never loses one), and each block's last answer (the lines the server
// said, or its problems). Every Save posts through `act` (the Pack Manager's
// shape, routes/packs/manager/store.ts) and the answer is the fresh state.
import { api, ApiError } from "../../lib/api";
import { onFilesChanged } from "../../lib/filesLive";
import { createStore, setSectionStatus, useStore } from "../../lib/store";
import type { CardFields } from "../shared/ModelCard";
import type { PackSetup } from "./packSetup";
import type { FlowRow } from "./flowWords";

export type ThemeRow = { name: string; palette: Record<string, string> };
export type ModeRow = { id: string; label: string; note: string };
/** 3.6.0.0 R5: a row of the Map step (the Team step's lineups before). */
export type MapRow = { name: string; label: string; scope: string; description: string; boxes: number; lines: number; active: boolean; default: boolean;
  /** 3.6.0.5 A5: his own old file named auto or starter: opened and copied, never applied */
  old?: boolean };
export type ModelRow = { ref: string; provider: string; label: string; best_at: string; price: string; context: string; effort?: string;
  /** 3.3.15.0 R2: what it takes (halo_harness/model_takes.py). */
  takes?: string[] } & CardFields;
export type FieldRow = { id: string; label: string; secret: boolean; present: boolean; placeholder?: string };
export type ProviderInfo = {
  label: string;
  set: boolean;
  source: string;
  tail: string;
  enabled: boolean;
  reachable: string;
  catalog_count: number;
  detail: string;
  host_hint: string;
  fields: FieldRow[];
  /** 3.3.5.0 R0 (g): where each field's value came from ("typed here", "env file", "environment", "Claude Code's settings.json", ""). */
  field_sources?: Record<string, string>;
};
export type OllamaHost = { name: string; url: string; default: boolean; key_env: string };
export type HfEntry = { name: string; url: string; token_env?: string; key_env?: string };
export type LocalModels = { model_dirs: string[]; runtime: string; runtimes: ModeRow[]; detection: string[]; detecting?: boolean };
export type SetupData = {
  model: string;
  permission_mode: string;
  theme: string;
  theme_default: string;
  themes: ThemeRow[];
  permission_modes: ModeRow[];
  /** 3.6.0.11 SM: `runs` the map a new session starts (`auto` when the saved one has a problem), `problems` its lines. */
  team: { active: string; source: string; runs?: string; problems?: string[]; maps: MapRow[]; workflows?: FlowRow[] };
  models: ModelRow[];
  providers: Record<string, ProviderInfo>;
  env_file: string;
  ollama: { hosts: OllamaHost[] };
  huggingface: { token_set: boolean; endpoints: HfEntry[]; local_servers: HfEntry[] };
  local_models: LocalModels;
  // 3.3.0.0 R3 (studio/setup_check_state.py): the Check and Linux fixes blocks, the fresh-home flag, the cached rows' notes
  checks: CheckRow[];
  gym_models: { ref: string; cost: string }[];
  card?: string[]; // 3.4.0.0 B: gone (the guided first run's card is the first-run pack's)
  last_check: LastCheck | null;
  linux_fixes: { needed: boolean; items: { id: string; line: string }[]; platform: string };
  no_provider: boolean;
  model_notes: string[];
  /** 3.3.15.0 R6: a `halo init` terminal waits for Done (studio/init_waiting.py): it starts halo, Studio opens none. */
  init_waiting?: boolean;
  /** 3.3.1.0 R1: a short hash of this home's state dir (the key Setup's open page is remembered under). */
  home?: string;
  /** 3.3.3.0 R1: when the Summary's Done was last pressed for this home (studio/setup_done.py), or null. */
  done_at?: string | null;
  /** 3.3.11.0 R3: the enabled packs' own Setup blocks (studio/setup_packs_api.py); [] when none adds one. */
  packs?: PackSetup[];
  /** 3.6.0.0 fx: why config.json is not in effect (it does not parse or cannot be read); "" when it is. */
  config_error?: string;
  /** fix (local models only): whether Done can start a session (studio/setup_done.py ready): no model resolves -> the
   * line saying what is missing and the page that fixes it. */
  ready?: { ok: boolean; line: string; page: "providers" | "model" | ""; usable?: boolean };
};
export type CheckRow = { key: string; title: string; what: string; cost: string; time: string; writes: string; default_on: boolean };
export type CheckResult = { key: string; title: string; ok: boolean; lines: string[] };
export type LastCheck = { when: number; ok: boolean; stopped?: boolean; results: CheckResult[] };

/** The blocks that save something this round, by the key their Save writes. */
export type BlockId = "model" | "permission_mode" | "theme" | "team";
export type Answer = { ok: boolean; lines: string[]; details?: string[] }; // 3.3.5.0 R0 (h): details under a <details>

export type SetupState = {
  data: SetupData | null;
  loaded: boolean;
  error: string;
  busy: BlockId | "";
  picks: Partial<Record<BlockId, string>>;
  last: Partial<Record<BlockId, Answer>>;
};

/** A stable empty list for selectors (a new [] per read would redraw forever). */
export const NONE: never[] = [];

export const setup = createStore<SetupState>({ data: null, loaded: false, error: "", busy: "", picks: {}, last: {} });

export function useSetup<S>(select: (s: SetupState) => S): S {
  return useStore(setup, select);
}

/** What block `b` has saved now ("" when config.json has nothing). */
export function savedOf(d: SetupData | null, b: BlockId): string {
  if (!d) return "";
  return b === "team" ? d.team.active : d[b];
}

/** The value block `b` shows: its pick, else what is saved (the theme: the default when none is). */
export function shownOf(s: SetupState, b: BlockId): string {
  const pick = s.picks[b];
  if (pick !== undefined) return pick;
  const saved = savedOf(s.data, b);
  return b === "theme" ? saved || s.data?.theme_default || "" : saved;
}

export function changed(s: SetupState, b: BlockId): boolean {
  const pick = s.picks[b];
  return pick !== undefined && pick !== savedOf(s.data, b);
}

/** The block's own line: "saved", "1 changed" or "problem" (its last answer refused). */
export function blockWord(s: SetupState, b: BlockId): "saved" | "1 changed" | "problem" {
  if (s.last[b] && !s.last[b]!.ok) return "problem";
  return changed(s, b) ? "1 changed" : "saved";
}

export const providersSet = (d: SetupData | null) => Object.entries(d?.providers || {}).filter(([, v]) => v.set).map(([k]) => k);

/** The section's status line (the header): the providers set up, the default model, the map. */
export function showStatus(d: SetupData): void {
  const set = providersSet(d);
  setSectionStatus("setup", `${set.length ? set.join(", ") : "no provider"} · ${d.model || "no default model"} · map ${d.team.active}`);
}

let started = false;
let loading: Promise<void> | null = null;
let again = false;
let answers = 0;

/** A Save's answer is the fresh state: it is shown, and a read that started before it is dropped (3.3.0.0 R3). */
export function adoptAnswer(data: SetupData): void {
  answers += 1;
  setup.update(() => ({ data }));
  showStatus(data);
}

/** Read the state. A read asked for while one is under way runs once more after it (a change on disk it may have
 *  missed half-way); a read that a Save's answer overtook is read again rather than shown (3.3.0.0 R3). */
export async function loadSetup(): Promise<void> {
  if (loading) {
    again = true;
    return loading;
  }
  loading = (async () => {
    const seen = answers;
    try {
      const data = await api.get<SetupData>("setup/state");
      if (answers !== seen) again = true;
      else {
        setup.update(() => ({ data, loaded: true, error: "" }));
        showStatus(data);
        detectAgain(data);
      }
    } catch (e) {
      setup.update(() => ({ loaded: true, error: e instanceof Error ? e.message : String(e) }));
    } finally {
      loading = null;
      if (again) {
        again = false;
        void loadSetup();
      }
    }
  })();
  return loading;
}

let detectReads = 0;

/** 3.6.0.0 R14: the first read no longer waits for the machine's detection (the probes of each Ollama host, the
 *  local server ports and the GPU): while the answer says `detecting`, read again in 1.5 s (at most 40 times). */
function detectAgain(data: SetupData): void {
  if (!data.local_models?.detecting) {
    detectReads = 0;
    return;
  }
  if (detectReads >= 40) return;
  detectReads += 1;
  setTimeout(() => void loadSetup(), 1500);
}

/** Start once (the section's view or a panel): the first read and the files watcher. */
export function startSetup(): void {
  if (started) return;
  started = true;
  onFilesChanged(["config"], () => void loadSetup());
  void loadSetup();
}

export function pick(b: BlockId, value: string): void {
  setup.update((s) => ({ picks: { ...s.picks, [b]: value }, last: { ...s.last, [b]: undefined } }));
}

export function revert(b: BlockId): void {
  setup.update((s) => {
    const picks = { ...s.picks };
    delete picks[b];
    return { picks, last: { ...s.last, [b]: undefined } };
  });
}

/** POST one block's Save; the answer is the fresh state and the lines it wrote (or its problems). */
export async function act(path: string, body: Record<string, unknown>, block: BlockId): Promise<boolean> {
  setup.update(() => ({ busy: block }));
  try {
    const r = await api.post<SetupData & { lines?: string[]; details?: string[] }>(path, body);
    const { lines, details, ...data } = r;
    adoptAnswer(data as SetupData);
    const sent = body.map ?? body.value; // a pick made while this save ran is another value: it still stands
    setup.update((s) => {
      const picks = { ...s.picks };
      if (sent === undefined || picks[block] === sent) delete picks[block];
      return { picks, last: { ...s.last, [block]: { ok: true, lines: lines || [], details: details || [] } } };
    });
    return true; // 3.3.5.0 R0 (h): the block's foot says what was written, no toast
  } catch (e) {
    const lines = e instanceof ApiError && e.problems.length ? e.problems : [e instanceof Error ? e.message : String(e)];
    setup.update((s) => ({ last: { ...s.last, [block]: { ok: false, lines } } }));
    return false;
  } finally {
    setup.update(() => ({ busy: "" }));
  }
}

/** Save block `b`'s pick: the map through `setup/team` (3.6.0.0 R5), the three config keys through `setup/config`. */
export function save(b: BlockId): Promise<boolean> {
  const value = shownOf(setup.get(), b);
  return b === "team" ? act("setup/team", { map: value }, b) : act("setup/config", { key: b, value }, b);
}

/** 3.6.0.11 SM: every way out of a page saves the picks still standing, in the pages' order; false at the first refusal. */
const PICKED: BlockId[] = ["model", "permission_mode", "theme", "team"];
export const pending = (s: SetupState): boolean => PICKED.some((b) => changed(s, b));
export async function savePending(): Promise<boolean> {
  for (const b of PICKED) for (let n = 0; n < 2 && changed(setup.get(), b); n++) if (!(await save(b))) return false;
  return true;
}
