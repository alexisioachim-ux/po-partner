// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The ranked table, six columns (BRD-110 to BRD-112, BRD-205): rank and its move, the item and its origin,
// evidence, score (its formula on hover), MoSCoW, status. Tabs filter by origin; the title opens « Pourquoi ? ».
import { useState } from "react";

import type { Backlog, BacklogItem, FeatureEdit } from "../../api/types";
import { Icon } from "../../components/Icon";
import type { StagedEdits } from "../../lib/edits";
import { formatScore, plural } from "../../lib/format";
import { MOSCOW, STATUS } from "../../lib/labels";
import { formulaOf } from "./riceDisplay";

type Tab = "all" | "roadmap" | "feedback" | "discarded";
const TABS: { tab: Tab; label: string; keep: (item: BacklogItem) => boolean }[] = [
  { tab: "all", label: "Tous", keep: (item) => item.status !== "discarded" },
  { tab: "roadmap", label: "Roadmap", keep: (item) => item.status !== "discarded" && item.origin === "roadmap" },
  { tab: "feedback", label: "Retours clients", keep: (item) => item.status !== "discarded" && item.origin === "feedback" },
  { tab: "discarded", label: "Écartés", keep: (item) => item.status === "discarded" },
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
  const current = TABS.find((entry) => entry.tab === tab)!;
  const rows = view.items.filter(current.keep);

  return (
    <section className="stack" style={{ gap: 12 }}>
      <div className="seg" role="group" aria-label="Origine">
        {TABS.map((entry) => (
          <button key={entry.tab} type="button" className={entry.tab === tab ? "on" : ""} onClick={() => setTab(entry.tab)}>
            {entry.label} · {view.items.filter(entry.keep).length}
          </button>
        ))}
      </div>
      <div className="tablecard" role="table" aria-label="Backlog classé">
        <div className="tr th" role="row">
          <span role="columnheader">Rang</span>
          <span role="columnheader">Élément</span>
          <span role="columnheader">Preuves</span>
          <span role="columnheader">Score</span>
          <span role="columnheader">MoSCoW</span>
          <span role="columnheader">Statut</span>
        </div>
        {rows.length === 0 && (
          <div className="tr" role="row">
            <span />
            <span className="muted">Aucun élément ici.</span>
          </div>
        )}
        {rows.map((item) => (
          <Row key={item.id} item={item} edit={edits[item.id]} open={item.id === openId} onOpen={() => onOpen(item.id)} />
        ))}
      </div>
    </section>
  );
}

function Row({
  item,
  edit,
  open,
  onOpen,
}: {
  item: BacklogItem;
  edit: FeatureEdit | undefined;
  open: boolean;
  onOpen: () => void;
}) {
  const stagedRoadmap = edit?.roadmap_target !== undefined || edit?.roadmap_committed !== undefined;
  const stagedMoscow = edit?.moscow !== undefined || edit?.unlock?.includes("moscow");
  const classes = ["tr", "item", open ? "on" : "", item.modified ? "sim" : "", item.status === "discarded" ? "off" : ""];
  const moscow = item.moscow ? MOSCOW[item.moscow] : null;
  return (
    <div className={classes.join(" ")} role="row">
      <span className="rank" role="cell">
        {item.rank ?? "—"}
        <Movement item={item} />
      </span>
      <span role="cell" style={{ display: "flex", flexDirection: "column", gap: 3, minWidth: 0 }}>
        <button className="ttlbtn" type="button" onClick={onOpen} aria-label={`Pourquoi ? ${item.title}`}>
          {item.title}
          {item.modified && <span className="chip chip-pend">modifié</span>}
        </button>
        <span className="chips">
          {item.origin === "roadmap" && (
            <span className={`chip ${stagedRoadmap ? "chip-pend" : "chip-line"}`}>
              <Icon name="flag" small />
              Roadmap · {item.roadmap_target} · {item.roadmap_committed ? "engagé" : "prévu"}
            </span>
          )}
          {item.kind === "bug" && <span className="chip chip-bug">bug</span>}
          {item.rice === null && <span className="chip">à estimer</span>}
          {item.theme && <span className="muted small">{item.theme}</span>}
        </span>
      </span>
      <span role="cell" className="small" title={plural(item.customers, "client distinct", "clients distincts")}>
        <strong className="num">{item.evidence_count}</strong> {item.evidence_count > 1 ? "feedbacks" : "feedback"}
      </span>
      <span role="cell" className="score" title={`R × I × C ÷ E = ${formulaOf(item)}`}>
        {formatScore(item.score)}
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
