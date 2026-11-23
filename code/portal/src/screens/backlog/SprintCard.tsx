// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The sprint card (BRD-113, BRD-163, BRD-167, BRD-170): the current and the next sprint, each a bar of planned
// points against the capacity (red when over, the PO's choice: nothing forced), the roadmap's share as a marker,
// the points delivered so far; later sprints in short; the velocity of the last sprints. The PO plans every
// sprint (BRD-169); the trade-offs follow in their own card (TradeOffCard). A click on the current or the next
// sprint opens its tab in the list below.
import type { Planning, Sprint } from "../../api/types";
import { Icon } from "../../components/Icon";
import { plural } from "../../lib/format";
import { barSegments, sprintLabel, sprintName } from "../../lib/sprint";

export function SprintCard({ planning, onOpen }: { planning: Planning; onOpen: (tab: "current" | "next") => void }) {
  return (
    <section className="card">
      <h2 className="h2">Sprints</h2>
      <div className="sprint">
        <SprintBlock title="Sprint en cours" sprint={planning.current} current onOpen={() => onOpen("current")} />
        <SprintBlock title="Prochain sprint" sprint={planning.next} onOpen={() => onOpen("next")} />
        <PlanningBlock planning={planning} />
      </div>
    </section>
  );
}

function SprintBlock({
  title,
  sprint,
  current = false,
  onOpen,
}: {
  title: string;
  sprint: Sprint;
  current?: boolean;
  onOpen: () => void;
}) {
  const capacity = sprint.capacity;
  const segments = barSegments(capacity);
  const excess = capacity.used_points - capacity.capacity_points;
  const aria = `${title} : ${capacity.used_points} points sur ${capacity.capacity_points}, dont ${capacity.delivered_points} livrés, ${capacity.roadmap_points} de roadmap et ${capacity.feedback_points} de retours clients à faire`;
  return (
    <div
      className="sprintlink"
      role="button"
      tabIndex={0}
      title={`Voir ${title.toLowerCase()} dans la liste`}
      onClick={onOpen}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onOpen();
        }
      }}
      style={{ flex: "1 1 240px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}
    >
      <span className="label">
        {title} · {sprintLabel(sprint)}
      </span>
      <span className="capbig num" title="Calculé par le code · capacité et part de la roadmap : réglages du PO">
        {capacity.used_points} / {capacity.capacity_points} pts
      </span>
      <div className="capwrap">
        <div className={capacity.exceeded ? "cap over" : "cap"} role="img" aria-label={aria}>
          <span className="d" style={{ width: `${segments.delivered}%` }} />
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
        {current && (
          <>
            <span className="sq" style={{ background: "var(--good)" }} />
            Livré <strong className="num">{capacity.delivered_points}</strong>
            <span style={{ marginLeft: 8 }} />
          </>
        )}
        <span className="sq" style={{ background: "var(--ink)" }} />
        Roadmap <strong className="num">{capacity.roadmap_points}</strong>
        <span className="sq" style={{ background: "var(--faint)", marginLeft: 8 }} />
        Retours clients <strong className="num">{capacity.feedback_points}</strong>
      </span>
      <span className="muted small">
        {plural(sprint.lines.length, "élément", "éléments")}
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
