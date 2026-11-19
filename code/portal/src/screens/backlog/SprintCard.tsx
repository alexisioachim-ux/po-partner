// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The sprint card (BRD-113, BRD-116, BRD-163, BRD-167): the next sprint's budget first (the committed roadmap
// and the customer requests marked Must against the capacity, the roadmap's share as a marker), the
// trade-offs between customer requests with their two answers, and the AI's recommendation folded under
// « Pourquoi ? ». The roadmap stays outside the AI: the PO decides it (HLD-125).
import type { Backlog, ProposedChange, TradeOff } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { absoluteTime, formatUsd, plural } from "../../lib/format";
import { MOSCOW } from "../../lib/labels";
import { barSegments } from "../../lib/sprint";

export function SprintCard({
  view,
  stored,
  edits,
  onApply,
  onKeep,
}: {
  view: Backlog;
  stored: Backlog;
  edits: StagedEdits;
  onApply: (changes: ProposedChange[]) => void;
  onKeep: (changes: ProposedChange[]) => void;
}) {
  const recommendation = view.recommendation;
  const storedTradeOffs = stored.recommendation?.trade_offs ?? [];
  const toSettle = (recommendation?.trade_offs ?? [])
    .map((tradeOff, index) => ({ tradeOff, storedSettled: storedTradeOffs[index]?.settled ?? false }))
    .filter(({ tradeOff, storedSettled }) => tradeOff.changes.length > 0 && !storedSettled);
  const stated = (recommendation?.trade_offs ?? []).filter((tradeOff) => tradeOff.changes.length === 0);

  return (
    <section className="card">
      <h2 className="h2">Prochain sprint</h2>
      <div className="sprint">
        <BudgetBlock view={view} />
        <div style={{ flex: "2 1 420px", minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
          {toSettle.length > 0 && (
            <div className="stack" style={{ gap: 8 }}>
              <span className="label">Arbitrages entre retours clients · à décider</span>
              {toSettle.map(({ tradeOff }) => (
                <Signal key={tradeOff.summary} tradeOff={tradeOff} edits={edits} onApply={onApply} onKeep={onKeep} />
              ))}
            </div>
          )}
          <details>
            <summary className="row" style={{ gap: 6 }}>
              Pourquoi ? · la recommandation de l'IA pour les retours clients
              {recommendation && (
                <AiMark
                  title={`Recommandation de la priorisation · ${absoluteTime(recommendation.made_at)} · ${plural(
                    recommendation.items_estimated,
                    "élément estimé",
                    "éléments estimés",
                  )} · ${formatUsd(recommendation.cost_usd)}`}
                />
              )}
            </summary>
            <div className="stack" style={{ gap: 10, marginTop: 10 }}>
              <p>{recommendation?.text || "Pas encore de recommandation : elle arrive avec la première priorisation."}</p>
              {stated.length > 0 && (
                <ul className="hl" style={{ marginTop: 0 }}>
                  {stated.map((tradeOff) => (
                    <li key={tradeOff.summary}>
                      <span className="b" />
                      <span className="small">{tradeOff.summary}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </details>
        </div>
      </div>
    </section>
  );
}

function Signal({
  tradeOff,
  edits,
  onApply,
  onKeep,
}: {
  tradeOff: TradeOff;
  edits: StagedEdits;
  onApply: (changes: ProposedChange[]) => void;
  onKeep: (changes: ProposedChange[]) => void;
}) {
  const applied = tradeOff.changes.every((change) => edits[change.feature_id]?.moscow === change.moscow);
  const staged = tradeOff.settled; // settled in this view only because of staged edits
  return (
    <div className="signal">
      <p>{tradeOff.summary}</p>
      <span className="muted small">
        Proposé :{" "}
        {tradeOff.changes.map((change) => `${change.title} → ${MOSCOW[change.moscow].label}`).join(" · ")}
      </span>
      {staged ? (
        <span className="small" style={{ color: "var(--po)", fontWeight: 500 }}>
          {applied ? "Appliqué en simulation" : "Gardé tel quel en simulation"} : enregistrez pour confirmer.
        </span>
      ) : (
        <span className="row" style={{ gap: 6 }}>
          <button className="btn btn-sm btn-dark" type="button" onClick={() => onApply(tradeOff.changes)}>
            Appliquer en simulation
          </button>
          <button className="btn btn-sm" type="button" onClick={() => onKeep(tradeOff.changes)}>
            Garder tel quel
          </button>
        </span>
      )}
    </div>
  );
}

function BudgetBlock({ view }: { view: Backlog }) {
  const capacity = view.sprint.capacity;
  const segments = barSegments(capacity);
  const aria = `Prochain sprint : ${capacity.sprint_points} points sur ${capacity.capacity_points}, dont ${capacity.roadmap_points} de roadmap engagée et ${capacity.feedback_points} de retours clients Must`;
  return (
    <div style={{ flex: "1 1 260px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}>
      <span className="label">Budget · {plural(view.sprint.lines.length, "élément", "éléments")}</span>
      <span className="capbig num" title="Calculé par le code · capacité et part de la roadmap : réglages du PO">
        {capacity.sprint_points} / {capacity.capacity_points} pts
      </span>
      <div className="capwrap">
        <div className={capacity.exceeded ? "cap over" : "cap"} role="img" aria-label={aria}>
          <span className="r" style={{ width: `${segments.roadmap}%` }} />
          <span className="f" style={{ width: `${segments.feedback}%` }} />
        </div>
        <span
          className="capmark"
          style={{ left: `${segments.share}%` }}
          title={`Part de la roadmap : ${capacity.roadmap_share_points} pts, indicative`}
        />
      </div>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--ink)" }} />
        Roadmap engagée <strong className="num">{capacity.roadmap_points}</strong>
        <span className="muted small">part indicative {capacity.roadmap_share_points}</span>
      </span>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--faint)" }} />
        Retours clients Must <strong className="num">{capacity.feedback_points}</strong>
      </span>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--line-2)" }} />
        Libre <strong className="num">{capacity.free_points}</strong>
      </span>
      {capacity.exceeded && (
        <p className="warn">
          <Icon name="alert" small />
          <span>
            Le sprint dépasse la capacité de {capacity.sprint_points - capacity.capacity_points} pts : décochez un élément
            engagé ou passez un Must en Should.
          </span>
        </p>
      )}
      {capacity.lines_without_points > 0 && (
        <span className="muted small">
          {plural(capacity.lines_without_points, "élément sans points", "éléments sans points")}, hors total.
        </span>
      )}
    </div>
  );
}
