// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The sprint card (BRD-113, BRD-116, BRD-163, BRD-167, BRD-170): the current and the next sprint, each a bar
// of planned points against the capacity (red when over, the PO's choice: nothing forced), the roadmap's
// share as a marker, the points delivered so far; later sprints in short; the velocity of the last sprints.
// Then the trade-offs between customer requests with their two answers, and the AI's recommendation for the
// next sprint folded under « Pourquoi ? ». The PO plans every sprint (BRD-169).
import type { Backlog, Planning, ProposedChange, Sprint, TradeOff } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { absoluteTime, formatUsd, plural } from "../../lib/format";
import { MOSCOW } from "../../lib/labels";
import { barSegments, sprintLabel, sprintName } from "../../lib/sprint";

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
      <h2 className="h2">Sprints</h2>
      <div className="sprint">
        <SprintBlock title="Sprint en cours" sprint={view.planning.current} current />
        <SprintBlock title="Prochain sprint" sprint={view.planning.next} />
        <PlanningBlock planning={view.planning} />
      </div>
      <div className="sprint">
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
              Pourquoi ? · ce que l'IA propose pour le prochain sprint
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

function SprintBlock({ title, sprint, current = false }: { title: string; sprint: Sprint; current?: boolean }) {
  const capacity = sprint.capacity;
  const segments = barSegments(capacity);
  const excess = capacity.planned_points - capacity.capacity_points;
  const aria = `${title} : ${capacity.planned_points} points prévus sur ${capacity.capacity_points}, dont ${capacity.roadmap_points} de roadmap et ${capacity.feedback_points} de retours clients`;
  return (
    <div style={{ flex: "1 1 240px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}>
      <span className="label">
        {title} · {sprintLabel(sprint)}
      </span>
      <span className="capbig num" title="Calculé par le code · capacité et part de la roadmap : réglages du PO">
        {capacity.planned_points} / {capacity.capacity_points} pts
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
        Roadmap <strong className="num">{capacity.roadmap_points}</strong>
        <span className="sq" style={{ background: "var(--faint)", marginLeft: 8 }} />
        Retours clients <strong className="num">{capacity.feedback_points}</strong>
      </span>
      <span className="muted small">
        {plural(sprint.lines.length, "élément", "éléments")}
        {current ? ` · livré ${capacity.delivered_points} pts` : ""}
        {capacity.lines_without_points > 0
          ? ` · ${plural(capacity.lines_without_points, "élément sans points", "éléments sans points")}, hors total`
          : ""}
      </span>
      {capacity.exceeded && (
        <p className="warn">
          <Icon name="alert" small />
          <span>{excess} pts au-dessus de la capacité</span>
        </p>
      )}
    </div>
  );
}

function PlanningBlock({ planning }: { planning: Planning }) {
  return (
    <div style={{ flex: "1 1 200px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}>
      <span className="label">Vélocité · {plural(planning.history.length, "dernier sprint", "derniers sprints")}</span>
      <span className="capbig num" title="Moyenne des points livrés par sprint terminé, calculée par le code">
        {planning.velocity ?? "—"} <span className="muted small">/ {planning.capacity_points} pts</span>
      </span>
      {planning.history.map((record) => (
        <span className="legrow" key={record.number}>
          {sprintName(record.number)} · livré <strong className="num">{record.delivered_points}</strong>
          {record.carried_over > 0 && <span className="muted small">· {plural(record.carried_over, "reporté", "reportés")}</span>}
        </span>
      ))}
      {planning.later.length > 0 && (
        <>
          <span className="label">Ensuite</span>
          {planning.later.map((sprint) => (
            <span className="legrow" key={sprint.number} title={sprintLabel(sprint)}>
              {sprintName(sprint.number)} · <strong className="num">{sprint.planned_points}</strong> / {planning.capacity_points} pts
              <span className="muted small">· {plural(sprint.items, "élément", "éléments")}</span>
            </span>
          ))}
        </>
      )}
    </div>
  );
}
