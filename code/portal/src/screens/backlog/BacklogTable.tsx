// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The backlog table, seven columns (BRD-110 to BRD-112, BRD-205): rank and its move, the item and its origin,
// evidence, effort in points (the AI's estimate, or the PO's points for a roadmap item), score (its formula
// on hover), MoSCoW, status. Tabs: all, the next sprint in its order with the
// cut line (BRD-167), the roadmap (target, « engagé », the PO's points; no score, BRD-162), customer requests
// with all / bugs / features in one click (BRD-168), discarded, delivered. The title opens the side panel.
import { useState } from "react";

import type { Backlog, BacklogItem, FeatureEdit } from "../../api/types";
import { Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { formatScore, plural } from "../../lib/format";
import { MOSCOW, STATUS, isClosed } from "../../lib/labels";
import { quarterLabel } from "../../lib/quarters";
import { KIND_FILTERS, type KindFilter, keepKind, kindCounts, sprintRows } from "../../lib/sprint";
import { formulaOf } from "./riceDisplay";

type Tab = "all" | "sprint" | "roadmap" | "feedback" | "discarded" | "delivered";
const TABS: { tab: Tab; label: string; keep: (item: BacklogItem) => boolean }[] = [
  { tab: "all", label: "Tous", keep: (item) => !isClosed(item.status) },
  { tab: "sprint", label: "Prochain sprint", keep: () => false }, // its rows come from the sprint's lines
  { tab: "roadmap", label: "Roadmap", keep: (item) => !isClosed(item.status) && item.origin === "roadmap" },
  { tab: "feedback", label: "Retours clients", keep: (item) => !isClosed(item.status) && item.origin === "feedback" },
  { tab: "discarded", label: "Écartés", keep: (item) => item.status === "discarded" },
  { tab: "delivered", label: "Livrés", keep: (item) => item.status === "delivered" },
];

export function BacklogTable({
  view,
  edits,
  openId,
  onOpen,
}: {
  view: Backlog;
  edits: StagedEdits;
  openId: string | null;
  onOpen: (id: string) => void;
}) {
  const [tab, setTab] = useState<Tab>("all");
  const [kind, setKind] = useState<KindFilter>("all");
  const current = TABS.find((entry) => entry.tab === tab)!;
  const sprint = sprintRows(view.sprint, view.items);
  const tabRows = view.items.filter(current.keep);
  const counts = kindCounts(tabRows);
  const rows = tab === "feedback" ? tabRows.filter((item) => keepKind(item, kind)) : tabRows;
  const count = (entry: (typeof TABS)[number]) =>
    entry.tab === "sprint" ? view.sprint.lines.length : view.items.filter(entry.keep).length;
  const row = (item: BacklogItem, below = false) => (
    <Row
      key={item.id}
      item={item}
      edit={edits[item.id]}
      open={item.id === openId}
      below={below}
      onOpen={() => onOpen(item.id)}
    />
  );

  return (
    <section className="stack" style={{ gap: 12 }}>
      <div className="tabsrow">
        <div className="seg" role="group" aria-label="Vue du backlog">
          {TABS.map((entry) => (
            <button key={entry.tab} type="button" className={entry.tab === tab ? "on" : ""} onClick={() => setTab(entry.tab)}>
              {entry.label} · {count(entry)}
            </button>
          ))}
        </div>
        {tab === "feedback" && (
          <div className="seg" role="group" aria-label="Type de retour client">
            {KIND_FILTERS.map((entry) => (
              <button
                key={entry.kind}
                type="button"
                className={entry.kind === kind ? "on" : ""}
                aria-pressed={entry.kind === kind}
                onClick={() => setKind(entry.kind)}
              >
                {entry.label} · {counts[entry.kind]}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="tablecard" role="table" aria-label="Backlog classé">
        <div className="tr th" role="row">
          <span role="columnheader">Rang</span>
          <span role="columnheader">Élément</span>
          <span role="columnheader">Preuves</span>
          <span role="columnheader">Effort</span>
          <span role="columnheader">Score</span>
          <span role="columnheader">MoSCoW</span>
          <span role="columnheader">Statut</span>
        </div>
        {tab === "sprint" ? (
          <>
            {sprint.fits.length + sprint.below.length === 0 && (
              <div className="tr" role="row">
                <span />
                <span className="muted">Rien d'engagé ni de Must : cochez « engagé » sur un élément de roadmap.</span>
              </div>
            )}
            {sprint.fits.map((item) => row(item))}
            {sprint.below.length > 0 && (
              <div className="tr cut" role="row">
                <span className="cutline" role="cell">
                  <Icon name="alert" small />
                  Ne tient pas dans le sprint · {plural(sprint.below.length, "élément", "éléments")}
                </span>
              </div>
            )}
            {sprint.below.map((item) => row(item, true))}
          </>
        ) : (
          <>
            {rows.length === 0 && (
              <div className="tr" role="row">
                <span />
                <span className="muted">Aucun élément ici.</span>
              </div>
            )}
            {rows.map((item) => row(item))}
          </>
        )}
      </div>
    </section>
  );
}

function Row({
  item,
  edit,
  open,
  below,
  onOpen,
}: {
  item: BacklogItem;
  edit: FeatureEdit | undefined;
  open: boolean;
  below: boolean;
  onOpen: () => void;
}) {
  const roadmap = item.origin === "roadmap";
  const stagedRoadmap = edit?.roadmap_target !== undefined || edit?.roadmap_committed !== undefined;
  const stagedMoscow = edit?.moscow !== undefined || edit?.unlock?.includes("moscow");
  const off = isClosed(item.status) || below;
  const classes = ["tr", "item", open ? "on" : "", item.modified ? "sim" : "", off ? "off" : ""];
  const moscow = item.moscow ? MOSCOW[item.moscow] : null;
  return (
    <div className={classes.join(" ")} role="row">
      <span className="rank" role="cell">
        {item.rank ?? "—"}
        <Movement item={item} />
      </span>
      <span role="cell" style={{ display: "flex", flexDirection: "column", gap: 3, minWidth: 0 }}>
        <button className="ttlbtn" type="button" onClick={onOpen} aria-label={`${roadmap ? "Ouvrir" : "Pourquoi ?"} ${item.title}`}>
          {item.title}
          {item.modified && <span className="chip chip-pend">modifié</span>}
        </button>
        <span className="chips">
          {roadmap && (
            <span className={`chip ${stagedRoadmap ? "chip-pend" : "chip-line"}`}>
              <Icon name="flag" small />
              Roadmap · {quarterLabel(item.roadmap_target)} · {item.roadmap_committed ? "engagé" : "prévu"}
            </span>
          )}
          {item.kind === "bug" && <span className="chip chip-bug">bug</span>}
          {!roadmap && item.rice === null && <span className="chip">à estimer</span>}
          {item.theme && <span className="muted small">{item.theme}</span>}
        </span>
      </span>
      {roadmap ? (
        <span role="cell" className="muted small">
          décidé par le PO
        </span>
      ) : (
        <span role="cell" className="small" title={plural(item.customers, "client distinct", "clients distincts")}>
          <strong className="num">{item.evidence_count}</strong> {item.evidence_count > 1 ? "feedbacks" : "feedback"}
        </span>
      )}
      <Effort item={item} staged={edit?.rice?.effort !== undefined} />
      <span role="cell" className="score" title={roadmap ? "Hors score : la roadmap est décidée par le PO" : `R × I × C ÷ E = ${formulaOf(item)}`}>
        {roadmap ? "—" : formatScore(item.score)}
      </span>
      <span role="cell">
        {moscow ? (
          <span className={`chip ${stagedMoscow ? "chip-pend" : moscow.chip}`}>
            {item.moscow_locked && <Icon name="lock" small />}
            {moscow.label}
          </span>
        ) : (
          <span className="muted">—</span>
        )}
      </span>
      <span role="cell" className="small">
        {STATUS[item.status].label}
      </span>
    </div>
  );
}

/** The effort in points: the PO's for a roadmap item, else the AI's estimate or the PO's adjusted value. */
function Effort({ item, staged }: { item: BacklogItem; staged: boolean }) {
  const roadmap = item.origin === "roadmap";
  const entry = item.rice?.effort;
  const adjusted = !roadmap && Boolean(entry?.locked);
  const title = roadmap ? "Points donnés par le PO" : adjusted ? "Ajusté par le PO" : "Estimé par l'IA";
  if (!entry) {
    return (
      <span role="cell" className="muted" title={roadmap ? "Points à donner" : "Pas encore estimé"}>
        {roadmap ? "?" : "—"}
      </span>
    );
  }
  return (
    <span role="cell" className="small" title={`${title} · ${entry.value} pts`}>
      <span className={staged ? "chip chip-pend" : adjusted ? "chip chip-po" : ""}>
        {adjusted && !staged && <Icon name="lock" small />}
        <strong className="num">{entry.value}</strong> pts
      </span>
    </span>
  );
}

function Movement({ item }: { item: BacklogItem }) {
  if (item.newly_ranked) return <span className="mv">nouveau</span>;
  if (!item.movement) return null;
  return (
    <span className="mv" title={item.movement > 0 ? "Monté depuis la référence" : "Descendu depuis la référence"}>
      <Icon name={item.movement > 0 ? "up" : "down"} small />
      {Math.abs(item.movement)}
    </span>
  );
}
