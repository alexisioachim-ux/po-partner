// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The cards for the next sprint (BRD-116, BRD-211), folded open. A suggestion names one unplanned customer
// request worth planning into it, and says whether it still fits in what the next sprint has left, as the
// simulation stands; an arbitrage offers to take `waits` out of the next sprint and plan `gains` instead. The PO plans the suggestion or makes the swap, staged in simulation then saved, or ignores the card
// and keeps the plan; the MoSCoW labels, which are for the quarter, never move. Only the cards still to decide
// in what is stored are shown. The AI's recommendation for the next sprint is still written, not shown
// (owner, 2026-11-23).
import type { Backlog, TradeOff } from "../../api/types";
import { AiMark } from "../../components/Icon";
import { absoluteTime, formatUsd, plural } from "../../lib/format";
import { fitLine, sprintName } from "../../lib/sprint";

export function TradeOffCard({
  view,
  stored,
  onPlan,
  onSwap,
}: {
  view: Backlog;
  stored: Backlog;
  onPlan: (featureId: string) => void; // into the next sprint
  onSwap: (gainsId: string, waitsId: string) => void; // `waits` out of the next sprint, `gains` in
}) {
  const recommendation = view.recommendation;
  const storedCards = stored.recommendation?.trade_offs ?? [];
  const toDecide = (recommendation?.trade_offs ?? [])
    .filter((_, index) => storedCards[index]?.status === "to_decide")
    .sort((a, b) => Number(b.waits !== null) - Number(a.waits !== null)); // arbitrages first
  const next = sprintName(view.planning.next.number);
  const freePoints = view.planning.next.capacity.free_points;
  const effortOf = (featureId: string) =>
    view.items.find((item) => item.id === featureId)?.rice?.effort?.value ?? null;

  return (
    <details className="card" open>
      <summary>
        <span className="h2">Suggestions et arbitrages · à décider</span>{" "}
        {recommendation && (
          <AiMark
            title={`Cartes de la priorisation · ${absoluteTime(recommendation.made_at)} · ${plural(
              recommendation.items_estimated,
              "élément estimé",
              "éléments estimés",
            )} · ${formatUsd(recommendation.cost_usd)}`}
          />
        )}
      </summary>
      <div className="stack" style={{ gap: 8, marginTop: 12 }}>
        {toDecide.length === 0 ? (
          <p className="muted small">
            {recommendation
              ? "Rien à suggérer ni à arbitrer pour le prochain sprint."
              : "Pas encore de carte : elles arrivent avec la première priorisation."}
          </p>
        ) : (
          toDecide.map((card) => (
            <Card
              key={`${card.gains.feature_id}-${card.waits?.feature_id ?? "suggestion"}`}
              card={card}
              next={next}
              fit={card.waits ? null : fitLine(effortOf(card.gains.feature_id), freePoints)}
              onPlan={onPlan}
              onSwap={onSwap}
            />
          ))
        )}
      </div>
    </details>
  );
}

function Card({
  card,
  next,
  fit,
  onPlan,
  onSwap,
}: {
  card: TradeOff;
  next: string;
  fit: { fits: boolean; text: string } | null; // suggestions only
  onPlan: (featureId: string) => void;
  onSwap: (gainsId: string, waitsId: string) => void;
}) {
  const waits = card.waits;
  return (
    <div className="signal">
      <span className="row" style={{ gap: 6 }}>
        <span className="chip chip-ai">{waits ? "Arbitrage" : "Suggestion"}</span>
        <strong className="small">
          {waits
            ? `${next} : sortir « ${waits.title} » pour « ${card.gains.title} » ?`
            : `${next} : « ${card.gains.title} » ?`}
        </strong>
        {card.status === "to_decide" && fit && (
          <span
            className="small num"
            style={{ marginLeft: "auto", color: fit.fits ? "var(--good)" : "var(--bad)", fontWeight: 500 }}
            title={fit.fits ? "Tient dans ce que le prochain sprint peut encore prendre" : "Ne tient pas dans ce que le prochain sprint peut encore prendre"}
          >
            {fit.text}
          </span>
        )}
      </span>
      <p>{card.summary}</p>
      {card.status === "settled" && (
        <span className="small" style={{ color: "var(--po)", fontWeight: 500 }}>
          {waits ? "Échangé" : "Planifié"} en simulation : enregistrez pour confirmer.
        </span>
      )}
      {card.status === "outdated" && (
        <span className="muted small">Plus d'actualité avec vos changements en simulation.</span>
      )}
      {card.status === "to_decide" && (
        <span className="row" style={{ gap: 6 }}>
          {waits ? (
            <button
              className="btn btn-sm btn-dark"
              type="button"
              title={`Sortir « ${waits.title} » de ${next} et y planifier « ${card.gains.title} »`}
              onClick={() => onSwap(card.gains.feature_id, waits.feature_id)}
            >
              Échanger
            </button>
          ) : (
            <button
              className="btn btn-sm btn-dark"
              type="button"
              title={`Planifier « ${card.gains.title} » en ${next}`}
              onClick={() => onPlan(card.gains.feature_id)}
            >
              Planifier
            </button>
          )}
        </span>
      )}
    </div>
  );
}
