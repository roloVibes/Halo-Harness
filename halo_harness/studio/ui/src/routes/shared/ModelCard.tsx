// The model card in Studio (3.3.5.0 R0b; studio/model_card_api.py): what a
// model IS -- think, tools, vision, its purpose, its window -- as chips on a
// row (CardChips), the exact way Halo will call it and the roles it can hold
// as the row's expandable detail (CardDetail, data-testid=model-card), and,
// for the model picked as the main one, ModelCardPanel: the card read again
// (GET models/card), the fit meter, and when it cannot orchestrate here the
// one plain line with the offer -- keep it as the coder lane under an
// orchestrator (POST models/lane writes the lineup and makes it active;
// data-testid=model-offer-lane) -- or go ahead anyway, which needs nothing.
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { Button } from "../../lib/ui";
import { FitMeter, type Fit } from "../../lib/ui/FitMeter";
import type { SpeedCard } from "../local/benchstore";
import type { FitEvidenceView } from "./FitEvidence";
import { EyeChip, eyeOf } from "./EyeChip"; // 3.3.6.0 R6
import { CardBlocks, type CardBlocksView } from "./ModelCardBlocks";

export type CardView = {
  chips: Record<string, string>;
  how: string[];
  /** 3.3.5.0 R4: what the server log said about it (providers/model_card_quirks.py). */
  quirks?: { kind: string; say: string }[];
  fit_for: Record<string, boolean>;
  fit_why: Record<string, string>;
  purpose?: string;
  thinks?: string;
  tools?: string;
  /** 3.3.6.0 R6: true / false / null (nothing says), its truth and `sources.vision` (providers/vision_fact.py). */
  vision?: boolean | null;
  vision_truth?: string | null;
  embedding_only?: boolean;
  /** 3.6.0.33 M: the card's words for what it is ("a coding model", "an embedding model"; model_card_words.what_words). */
  what?: string;
  /** 3.6.0.25 T: the guide a tuner model wrote (ollama_steward/tuner_notes.py): its text, never Halo's measurement. */
  guide?: { text?: string; best_at?: string[]; avoid?: string[]; by?: string; by_line: string };
  sources?: Record<string, string>;
  kind?: string;
  window?: { tokens: number | null; source?: string };
  /** 3.3.6.0 R1: the battery's profile in words (providers/model_card_blocks.py), each role's mark, the probe. */
  blocks?: CardBlocksView;
  fit_source?: Record<string, "verified" | "expected">;
  system_role?: string | null;
  speed?: { tok_s?: number | null; ttft_ms?: number | null; cold_load_s?: number | null; at_window?: number | null; stale?: string } | null;
  probe?: { date: string; at: number; line: string; agentic_ready: boolean; interactive: string; quirks: string[]; sits: string; stale: boolean } | null;
  /** 3.3.6.0 R3: the last load on its host as the server log says it (providers/fit_evidence.py). */
  fit_evidence?: FitEvidenceView | null;
  /** 3.3.6.0 R4: the Models rows' speed chip from the measured card, the KV dial (the window chip's title). */
  speed_chip?: string;
  kv_dial?: { text: string; crash?: string; action?: string } | null;
  /** 3.3.6.0 R5: the bench's speed card (providers/local_bench_runs.view), its stale mark. */
  speed_card?: SpeedCard | null;
};
export type CardFields = { card?: CardView; fit?: Fit };
type Offer = { lineup: string; coder: string; orchestrator: string; why: string; command: string };
type Check = { line: string; offer: Offer | null; offer_line: string };
type CardAnswer = CardFields & { ref: string; check: Check | null };

const ORDER = ["think", "tools", "purpose", "window"]; // 3.3.6.0 R6: the eye chip stands where "vision" was
const ROLE_WORDS: Record<string, string> = { orchestrator: "orchestrator", coder: "coder lane", reviewer: "reviewer", small: "small", eyes: "eyes" };

export function CardChips({ card }: { card?: CardView }) {
  if (!card) return null;
  const chip = (k: string) => (
    <span key={k} className="og-chip mono mcard-chip" data-chip={k} data-value={card.chips[k]}
          title={k === "window" ? `window ${card.window?.tokens ?? "?"} (${card.window?.source || "unknown"})` : undefined}>
      {card.chips[k]}
    </span>
  );
  const shown = ORDER.filter((k) => card.chips?.[k]);
  return (
    <span className="mcard-chips" data-testid="model-card-chips">
      {shown.filter((k) => k === "think" || k === "tools").map(chip)}
      {!card.embedding_only && <EyeChip fact={eyeOf(card)} />}
      {shown.filter((k) => k !== "think" && k !== "tools").map(chip)}
    </span>
  );
}

export function CardDetail({ card, refName, open }: { card?: CardView; refName: string; open?: boolean }) {
  if (!card) return null;
  return (
    <details className="mcard" data-testid="model-card" data-ref={refName} open={open}>
      <summary className="mono muted">how Halo calls it</summary>
      <ul className="mcard-how mono" data-testid="model-card-how">
        {card.how.map((h) => <li key={h}>{h}</li>)}
      </ul>
      <div className="mcard-roles mono" data-testid="model-card-roles">
        {Object.entries(card.fit_for || {}).map(([role, ok]) => (
          <span key={role} className="mcard-role" data-role={role} data-ok={ok || undefined} data-mark={card.fit_source?.[role]}
                title={(ok ? "" : card.fit_why?.[role] || "") + (card.fit_source?.[role] === "verified" ? " (verified: probed)" : " (expected)")}>
            {ok ? "✓" : "·"} {ROLE_WORDS[role] || role}
          </span>
        ))}
      </div>
      <CardBlocks blocks={card.blocks} refName={refName} />
      {card.guide && (
        <div className="mcard-guide" data-testid="model-card-guide" title="a text the tuner model wrote, not a measurement">
          <div className="rail-label mono">GUIDE · {card.guide.by_line}</div>
          {card.guide.text && <p className="lc-why">{card.guide.text}</p>}
          {card.guide.best_at?.length ? <p className="lc-why">good at: {card.guide.best_at.join("; ")}</p> : null}
          {card.guide.avoid?.length ? <p className="lc-why">avoid: {card.guide.avoid.join("; ")}</p> : null}
        </div>
      )}
    </details>
  );
}

/** The picked model's card with the fit meter and, when it cannot orchestrate, the line and the lane offer. */
export function ModelCardPanel({ refName, offer = true, onLane }: { refName: string; offer?: boolean; onLane?: () => void }) {
  const [got, setGot] = useState<CardAnswer | null>(null);
  const [said, setSaid] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setGot(null);
    setSaid(null);
    if (!refName) {
      return;
    }
    let live = true;
    api.get<CardAnswer>(`models/card?ref=${encodeURIComponent(refName)}`).then((r) => {
      if (live) setGot(r);
    }, () => {
      if (live) setGot(null);
    });
    return () => {
      live = false;
    };
  }, [refName]);
  if (!refName || !got) return null;
  const lane = async () => {
    setBusy(true);
    try {
      const r = await api.post<{ lines: string[] }>("models/lane", { ref: refName });
      setSaid({ ok: true, text: (r.lines || []).join(" · ") });
      onLane?.();
    } catch (e) {
      setSaid({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setBusy(false);
    }
  };
  const check = got.check;
  return (
    <div className="mcard-panel" data-testid="model-card-panel" data-ref={refName}>
      <div className="mcard-head">
        <span className="mono">{refName}</span>
        <CardChips card={got.card} />
        <FitMeter fit={got.fit} />
      </div>
      <CardDetail card={got.card} refName={refName} open />
      {offer && check && (
        <div className="mcard-check" data-testid="model-check">
          <span className="mcard-line" data-testid="model-check-line">{check.line}</span>
          {check.offer ? (
            <span className="mcard-offer">
              <Button size="sm" variant="primary" disabled={busy || !!said?.ok} onClick={() => void lane()} data-testid="model-offer-lane"
                      title={`points roles.coder at ${check.offer.coder} and moves main to ${check.offer.orchestrator}: a new session hands code work to it`}>
                {busy ? "Writing..." : `Keep it as the coder lane under ${check.offer.orchestrator}`}
              </Button>
              <span className="muted">or go ahead anyway: it is saved as it is</span>
            </span>
          ) : <span className="muted">{check.offer_line}</span>}
        </div>
      )}
      {said && <div className="mcard-said mono" data-ok={said.ok || undefined} data-testid="model-offer-said">{said.text}</div>}
    </div>
  );
}
