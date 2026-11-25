// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The backlog table, eight columns (BRD-110 to BRD-112, BRD-205): rank and its move, the item with its origin
// and sprint, evidence, effort in points (the AI's estimate, or the PO's points for a roadmap item), score
// (its formula on hover), MoSCoW, status, and whether it has a story (M20). Tabs: the current sprint and the next one in the API's order, items
// carried over flagged (BRD-167); all; the roadmap by sprint (BRD-162); customer requests with all / bugs /
// features in one click (BRD-168), the Musts not planned proposed for the next sprint with « Planifier »
// (BRD-169); discarded; delivered. The title opens the side panel.
import { useState } from "react";

import type { Backlog, BacklogItem, FeatureEdit } from "../../api/types";
import { Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { formatScore, plural } from "../../lib/format";
import { MOSCOW, STATUS, isClosed } from "../../lib/labels";
import {
  KIND_FILTERS,
  type KindFilter,
  deliveredIn,
  keepKind,
  kindCounts,
  latestDeliveredFirst,
  sprintName,
  sprintRows,
} from "../../lib/sprint";
import { storyColumn } from "../../lib/story";
import { formulaOf } from "./riceDisplay";

export type BacklogTab = "current" | "next" | "all" | "roadmap" | "feedback" | "discarded" | "delivered";
type Tab = BacklogTab;
const SPRINT_TABS: Tab[] = ["current", "next"];
export const BACKLOG_LIST_ID = "backlog-list"; // the sprint card scrolls to it
const TABS: { tab: Tab; label: string; keep: (item: BacklogItem) => boolean }[] = [
  { tab: "current", label: "Sprint en cours", keep: () => false }, // its rows come from the sprint's lines
  { tab: "next", label: "Prochain sprint", keep: () => false },
  { tab: "all", label: "Tous", keep: (item) => !isClosed(item.status) },
  { tab: "roadmap", label: "Roadmap", keep: (item) => !isClosed(item.status) && item.origin === "roadmap" },
  { tab: "feedback", label: "Retours clients", keep: (item) => !isClosed(item.status) && item.origin === "feedback" },
  { tab: "discarded", label: "Écartés", keep: (item) => item.status === "discarded" },
  { tab: "delivered", label: "Livrés", keep: (item) => item.status === "delivered" },
];

export function BacklogTable({
  view,
  edits,
  openId,
  tab,
  onTab,
  onOpen,
  onPlan,
}: {
  view: Backlog;
  edits: StagedEdits;
  openId: string | null;
  tab: Tab; // chosen here or from the sprint card, so it lives in the screen
  onTab: (tab: Tab) => void;
  onOpen: (id: string) => void;
  onPlan: (id: string, sprint: number) => void;
}) {
  const [kind, setKind] = useState<KindFilter>("all");
  const current = TABS.find((entry) => entry.tab === tab)!;
  const planning = view.planning;
  const sprintOf = { current: planning.current, next: planning.next } as Record<Tab, typeof planning.current>;
  const kept = view.items.filter(current.keep);
  const tabRows = tab === "delivered" ? latestDeliveredFirst(kept) : kept;
  const counts = kindCounts(tabRows);
  const rows = tab === "feedback" ? tabRows.filter((item) => keepKind(item, kind)) : tabRows;
  const count = (entry: (typeof TABS)[number]) =>
    SPRINT_TABS.includes(entry.tab) ? sprintOf[entry.tab].lines.length : view.items.filter(entry.keep).length;
  const row = (item: BacklogItem, carriedOverFrom: number | null = null) => (
    <Row
      key={item.id}
      item={item}
      edit={edits[item.id]}
      open={item.id === openId}
      current={planning.current.number}
      next={planning.next.number}
      carriedOverFrom={carriedOverFrom}
      onOpen={() => onOpen(item.id)}
      onPlan={() => onPlan(item.id, planning.next.number)}
    />
  );
  const sprintTab = SPRINT_TABS.includes(tab) ? sprintRows(sprintOf[tab], view.items) : null;

  return (
    <section id={BACKLOG_LIST_ID} className="stack" style={{ gap: 12 }}>
      <div className="tabsrow">
        <div className="seg" role="group" aria-label="Vue du backlog">
          {TABS.map((entry) => (
            <button key={entry.tab} type="button" className={entry.tab === tab ? "on" : ""} onClick={() => onTab(entry.tab)}>
              {SPRINT_TABS.includes(entry.tab) ? `${entry.label} (${sprintName(sprintOf[entry.tab].number)})` : entry.label} ·{" "}
              {count(entry)}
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
          <span role="columnheader">Story</span>
        </div>
        {sprintTab ? (
          <>
            {sprintTab.length === 0 && (
              <div className="tr" role="row">
                <span />
                <span className="muted">Rien de planifié dans ce sprint : choisissez « Sprint » sur un élément.</span>
              </div>
            )}
            {sprintTab.map((entry) => row(entry.item, entry.carriedOverFrom))}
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
  current,
  next,
  carriedOverFrom,
  onOpen,
  onPlan,
}: {
  item: BacklogItem;
  edit: FeatureEdit | undefined;
  open: boolean;
  current: number;
  next: number;
  carriedOverFrom: number | null;
  onOpen: () => void;
  onPlan: () => void;
}) {
  const roadmap = item.origin === "roadmap";
  const stagedSprint = edit?.target_sprint !== undefined;
  const stagedMoscow = edit?.moscow !== undefined || edit?.unlock?.includes("moscow");
  const off = isClosed(item.status);
  const delivered = deliveredIn(item);
  const carried = carriedOverFrom ?? (item.target_sprint !== null && item.target_sprint < current && !off ? item.target_sprint : null);
  const classes = ["tr", "item", open ? "on" : "", item.modified ? "sim" : "", off ? "off" : ""];
  const moscow = item.moscow ? MOSCOW[item.moscow] : null;
  return (
    <div
      className={classes.join(" ")}
      role="row"
      onClick={(event) => {
        // anywhere on the row opens the item; its own buttons, lists and links keep their action
        if ((event.target as HTMLElement).closest("button, a, select, input, textarea")) return;
        onOpen();
      }}
    >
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
          {/* the sprint first, so every row's chips line up */}
          {item.target_sprint !== null && !off && (
            <span className={`chip ${stagedSprint ? "chip-pend" : item.late ? "chip-bug" : carried !== null ? "chip-line" : "chip-dark"}`}>
              {carried !== null
                ? `reporté de ${sprintName(carried)}${item.late ? " · en retard" : ""}`
                : item.target_sprint === current
                  ? `${sprintName(current)} · en cours`
                  : sprintName(item.target_sprint)}
            </span>
          )}
          {delivered && <span className="chip chip-line">{delivered}</span>}
          {item.target_sprint === null && stagedSprint && <span className="chip chip-pend">non planifié</span>}
          {item.proposed && !stagedSprint && (
            <span className="chip chip-line" title="Must : l'IA le propose pour le prochain sprint ; vous décidez">
              proposé pour {sprintName(next)}
              <button className="btn btn-sm" type="button" onClick={onPlan} style={{ marginLeft: 4, minHeight: 20, padding: "0 6px" }}>
                Planifier
              </button>
            </span>
          )}
          {roadmap && (
            <span className="chip chip-line">
              <Icon name="flag" small />
              Roadmap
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
        <span className={`chip ${STATUS[item.status].chip}`}>{STATUS[item.status].label}</span>
      </span>
      <span role="cell" className="small" title={item.story_version ? `Story, version ${item.story_version}` : "Pas encore de story"}>
        {item.story_version === null ? (
          <span className="muted">{storyColumn(null)}</span>
        ) : (
          <span className="chip chip-good">{storyColumn(item.story_version)}</span>
        )}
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
