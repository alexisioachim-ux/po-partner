// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The sprint card (BRD-113, BRD-116, BRD-163, BRD-164): the recommendation, « Plan ou retours ? » with its
// two answers, and the Must items against the capacity, split roadmap / customer feedback / free.
import type { Backlog, ProposedChange, TradeOff } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { absoluteTime, formatUsd, plural } from "../../lib/format";
import { MOSCOW } from "../../lib/labels";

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
      <div className="row">
        <h2 className="h2">Prochain sprint</h2>
        {recommendation && (
          <AiMark
            title={`Recommandation de la priorisation · ${absoluteTime(recommendation.made_at)} · ${plural(
              recommendation.items_estimated,
              "élément estimé",
              "éléments estimés",
            )} · ${formatUsd(recommendation.cost_usd)}`}
          />
        )}
      </div>
      <div className="sprint">
        <div style={{ flex: "2 1 420px", minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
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
          {toSettle.length > 0 && (
            <div className="stack" style={{ gap: 8 }}>
              <span className="label">Plan ou retours ? · à arbitrer</span>
              {toSettle.map(({ tradeOff }) => (
                <Signal key={tradeOff.summary} tradeOff={tradeOff} edits={edits} onApply={onApply} onKeep={onKeep} />
              ))}
            </div>
          )}
        </div>
        <CapacityBlock view={view} />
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
          {applied ? "Appliqué en simulation" : "Plan gardé en simulation"} : enregistrez pour confirmer.
        </span>
      ) : (
        <span className="row" style={{ gap: 6 }}>
          <button className="btn btn-sm btn-dark" type="button" onClick={() => onApply(tradeOff.changes)}>
            Appliquer en simulation
          </button>
          <button className="btn btn-sm" type="button" onClick={() => onKeep(tradeOff.changes)}>
            Garder le plan
          </button>
        </span>
      )}
    </div>
  );
}

function CapacityBlock({ view }: { view: Backlog }) {
  const capacity = view.capacity;
  const scale = Math.max(capacity.capacity_points, capacity.must_points, 1);
  const percent = (points: number) => `${Math.round((points / scale) * 100)}%`;
  const aria = `Must : ${capacity.must_points} points sur ${capacity.capacity_points}, dont ${capacity.roadmap_points} de roadmap et ${capacity.feedback_points} de retours clients`;
  return (
    <div style={{ flex: "1 1 240px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}>
      <span className="label">Capacité · Must du sprint</span>
      <span className="capbig num" title="Calculé par le code · capacité et réserve : réglages du PO">
        {capacity.must_points} / {capacity.capacity_points} pts
      </span>
      <div className={capacity.exceeded ? "cap over" : "cap"} role="img" aria-label={aria}>
        <span className="r" style={{ width: percent(capacity.roadmap_points) }} />
        <span className="f" style={{ width: percent(capacity.feedback_points) }} />
      </div>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--ink)" }} />
        Roadmap <strong className="num">{capacity.roadmap_points}</strong>
        <span className="muted small">sur {capacity.roadmap_reserved_points} réservés</span>
      </span>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--faint)" }} />
        Retours clients <strong className="num">{capacity.feedback_points}</strong>
      </span>
      <span className="legrow">
        <span className="sq" style={{ background: "var(--line-2)" }} />
        Libre <strong className="num">{capacity.free_points}</strong>
      </span>
      {capacity.exceeded && (
        <p className="warn">
          <Icon name="alert" small />
          <span>Les Must dépassent la capacité de {capacity.must_points - capacity.capacity_points} pts : à arbitrer.</span>
        </p>
      )}
      {capacity.unestimated_musts > 0 && (
        <span className="muted small">{plural(capacity.unestimated_musts, "Must sans effort estimé", "Must sans effort estimé")}, hors total.</span>
      )}
    </div>
  );
}
