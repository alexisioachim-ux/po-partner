// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Pourquoi ? », level a (BRD-114): instant, no AI call. MoSCoW and status; the four RICE inputs, each
// edited in place next to its reason (BRD-117); the formula; quotes; folded: evidence by plan, the theme's
// trend, the two neighbours, risks and dependencies. The PO's hand shows: « ajusté par le PO », with the
// agent's value and « Rendre à l'agent » (BRD-166); a staged change shows dashed until it is saved.
// Every item has its sprint (BRD-169: the current one, the next, a later one, or none) and its status; « Livré »
// asks the points the item actually took, prefilled with its effort (BRD-118). A roadmap item gets its own
// panel: outside the AI (HLD-125), it has a status, a sprint and the PO's points, nothing to explain.
// Both panels open the item's story page from « User story », beside MoSCoW and the status (M20).
// Below the folded details, the assistant's deeper « Pourquoi ? » and « Approfondir » (M23, ExplanationCard).
import { useState, type KeyboardEvent } from "react";
import { Link } from "react-router";

import type { Backlog, BacklogItem, FeatureDetail, FeatureEdit, Moscow, RiceName, Status, Theme } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import { Sparkline } from "../../components/Sparkline";
import type { discard } from "../../lib/edits";
import { formatNumber, formatScore, plural } from "../../lib/format";
import { CHANNEL, MOSCOW, MOSCOW_ORDER, RICE, STATUS, STATUS_ORDER, TREND, isClosed } from "../../lib/labels";
import { sprintLabel } from "../../lib/sprint";
import { ExplanationCard } from "./ExplanationCard";
import { draftOf, formulaOf, readTyped, scaleText, showValue, unitOf } from "./riceDisplay";

const QUOTES_SHOWN = 3;

export interface PanelActions {
  setValue: (id: string, name: RiceName, value: number, label: string, allowed: string) => Promise<void>;
  giveBack: (id: string, name: RiceName | "moscow") => void;
  discard: (id: string, part: Parameters<typeof discard>[2]) => void;
  setMoscow: (id: string, moscow: Moscow) => void;
  setStatus: (id: string, status: Status, actualPoints?: number) => void;
  setSprint: (id: string, sprint: number | null) => void;
}

export function WhyPanel({
  item,
  storedItem,
  detail,
  detailError,
  edit,
  view,
  themes,
  actions,
  stagedChanges,
  onClose,
}: {
  item: BacklogItem | null;
  storedItem: BacklogItem | null;
  detail: FeatureDetail | null;
  detailError: boolean;
  edit: FeatureEdit | null;
  view: Backlog;
  themes: Theme[];
  actions: PanelActions;
  stagedChanges: number; // unsaved edits: leaving the backlog would drop them
  onClose: () => void;
}) {
  if (!item) {
    return (
      <aside className="side" aria-label="Pourquoi ce classement">
        <div className="spread">
          <span className="muted">Cet élément n'existe plus.</span>
          <CloseButton onClose={onClose} />
        </div>
      </aside>
    );
  }
  if (item.origin === "roadmap") {
    return (
      <RoadmapPanel
        item={item}
        detail={detail}
        edit={edit}
        view={view}
        actions={actions}
        stagedChanges={stagedChanges}
        onClose={onClose}
      />
    );
  }
  const ranked = view.items.filter((row) => row.rank !== null);
  const above = item.rank ? ranked.find((row) => row.rank === item.rank! - 1) : undefined;
  const below = item.rank ? ranked.find((row) => row.rank === item.rank! + 1) : undefined;
  const theme = themes.find((entry) => entry.name === item.theme);

  return (
    <aside className="side" aria-label="Pourquoi ce classement">
      <div className="spread" style={{ alignItems: "flex-start" }}>
        <div>
          <span className="label">
            Pourquoi ? · {item.rank ? `rang ${item.rank}` : isClosed(item.status) ? STATUS[item.status].label : "non classé"} · Retours
            clients
          </span>
          <h2 className="h2" style={{ fontSize: 18, marginTop: 2 }}>
            {item.title}
          </h2>
        </div>
        <CloseButton onClose={onClose} />
      </div>

      <div className="spread" style={{ alignItems: "flex-start" }}>
        <div className="stack" style={{ gap: 8 }}>
          <Segmented
            label="MoSCoW"
            options={MOSCOW_ORDER.map((value) => ({ value, label: MOSCOW[value].label }))}
            current={item.moscow}
            staged={edit?.moscow !== undefined || Boolean(edit?.unlock?.includes("moscow"))}
            onPick={(value) => actions.setMoscow(item.id, value)}
          />
          <StatusControl item={item} edit={edit} scales={view.scales} actions={actions} />
        </div>
        <StoryButton item={item} stagedChanges={stagedChanges} />
      </div>
      <SprintSelect item={item} edit={edit} view={view} actions={actions} />

      <div className="rice">
        {RICE.map((field) => (
          <InputCard key={field.name} field={field} item={item} storedItem={storedItem} edit={edit} scales={view.scales} actions={actions} />
        ))}
      </div>
      <div className="formula" title="Calculé par le code, vérifiable à la main">
        <strong>Score</strong> = R × I × C ÷ E = <span className="num">{formulaOf(item)}</span>
      </div>

      <MoscowReason item={item} edit={edit} actions={actions} />

      <div>
        <span className="label">Ce que disent les clients · {plural(item.evidence_count, "feedback")}</span>
        {detailError && <p className="muted small">Les citations ne se chargent pas pour l'instant.</p>}
        {detail && <Quotes detail={detail} />}
      </div>

      <details>
        <summary>Preuves par offre, tendance, voisins, risques</summary>
        <div className="stack" style={{ gap: 14, marginTop: 12 }}>
          {detail && <PlanBars byPlan={detail.by_plan} />}
          <div className="row" style={{ gap: 14 }}>
            <div>
              <span className="label">Tendance du motif</span>
              <div className="small" style={{ marginTop: 2 }}>
                {theme ? `${theme.name} · ${TREND[theme.trend].label} · ${theme.weekly_counts.join(" → ")}` : "Pas de motif propre"}
              </div>
            </div>
            {theme && <Sparkline counts={theme.weekly_counts} fixed />}
          </div>
          <div className="stack" style={{ gap: 6 }}>
            <Neighbour label="Au-dessus" item={above} fallback="— (premier du classement)" />
            <Neighbour label="En dessous" item={below} fallback="— (dernier du classement)" />
          </div>
          <div className="small">
            <strong>Risques</strong> · {item.risks.length ? item.risks.join(" ; ") : "aucun identifié"}
            <br />
            <strong>Dépendances</strong> · {item.dependencies.length ? item.dependencies.join(" ; ") : "aucune"}
          </div>
        </div>
      </details>

      <ExplanationCard key={item.id} featureId={item.id} detail={detail} />
    </aside>
  );
}

function RoadmapPanel({
  item,
  detail,
  edit,
  view,
  actions,
  stagedChanges,
  onClose,
}: {
  item: BacklogItem;
  detail: FeatureDetail | null;
  edit: FeatureEdit | null;
  view: Backlog;
  actions: PanelActions;
  stagedChanges: number;
  onClose: () => void;
}) {
  return (
    <aside className="side" aria-label="Élément de roadmap">
      <div className="spread" style={{ alignItems: "flex-start" }}>
        <div>
          <span className="label">Roadmap · décidé par le PO, hors IA</span>
          <h2 className="h2" style={{ fontSize: 18, marginTop: 2 }}>
            {item.title}
          </h2>
        </div>
        <CloseButton onClose={onClose} />
      </div>
      <div className="spread" style={{ alignItems: "flex-start" }}>
        <StatusControl item={item} edit={edit} scales={view.scales} actions={actions} />
        <StoryButton item={item} stagedChanges={stagedChanges} />
      </div>
      <SprintSelect item={item} edit={edit} view={view} actions={actions} />
      <PointsCard item={item} edit={edit} scales={view.scales} actions={actions} />
      {detail?.description && <p className="small">{detail.description}</p>}
      <p className="muted small">
        Ni estimé ni classé par l'IA : la roadmap est décidée par le produit. Vous la planifiez sprint par sprint ; une
        fois livré, passez-le en « Livré ».
      </p>
    </aside>
  );
}

function PointsCard({
  item,
  edit,
  scales,
  actions,
}: {
  item: BacklogItem;
  edit: FeatureEdit | null;
  scales: Backlog["scales"];
  actions: PanelActions;
}) {
  const points = item.rice?.effort?.value ?? null;
  const staged = edit?.rice?.effort !== undefined;
  const allowed = scales.effort.join(", ");
  return (
    <div className={`input-card ${staged ? "pending" : ""}`}>
      <span className="label">Points · donnés par le PO</span>
      <span className="row">
        <select
          className="valin"
          style={{ width: 90, fontSize: 14, fontWeight: 600 }}
          value={points ?? ""}
          onChange={(event) => void actions.setValue(item.id, "effort", Number(event.target.value), "Points", allowed)}
          aria-label="Points de l'élément de roadmap"
        >
          {points === null && <option value="">?</option>}
          {scales.effort.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <span className="small">pts</span>
        {staged && (
          <button className="btn btn-sm" type="button" onClick={() => actions.discard(item.id, "effort")}>
            Annuler
          </button>
        )}
      </span>
    </div>
  );
}

function CloseButton({ onClose }: { onClose: () => void }) {
  return (
    <button className="btn btn-sm icon-btn" type="button" onClick={onClose} aria-label="Fermer">
      <Icon name="close" />
    </button>
  );
}

/** « User story »: the item's story page (M20); off while edits wait, since leaving the backlog drops them. */
function StoryButton({ item, stagedChanges }: { item: BacklogItem; stagedChanges: number }) {
  if (stagedChanges > 0) {
    return (
      <button className="btn btn-story" type="button" disabled title="Enregistrez ou annulez d'abord vos modifications">
        <Icon name="story" />
        User story
      </button>
    );
  }
  const title = item.story_version === null ? "Pas encore de story : la page propose de la rédiger" : `Story, version ${item.story_version}`;
  return (
    <Link className="btn btn-story" to={`/backlog/${item.id}/story`} title={title}>
      <Icon name="story" />
      User story
    </Link>
  );
}

function Segmented<T extends string>({
  label,
  options,
  current,
  staged,
  onPick,
}: {
  label: string;
  options: { value: T; label: string }[];
  current: T | null;
  staged: boolean;
  onPick: (value: T) => void;
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((option) => {
        const on = option.value === current;
        return (
          <button
            key={option.value}
            type="button"
            className={on ? (staged ? "pend" : "on") : ""}
            aria-pressed={on}
            onClick={() => !on && onPick(option.value)}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

function InputCard({
  field,
  item,
  storedItem,
  edit,
  scales,
  actions,
}: {
  field: (typeof RICE)[number];
  item: BacklogItem;
  storedItem: BacklogItem | null;
  edit: FeatureEdit | null;
  scales: Backlog["scales"];
  actions: PanelActions;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const entry = item.rice?.[field.name];
  const stored = storedItem?.rice?.[field.name];
  const stagedValue = edit?.rice?.[field.name] !== undefined;
  const stagedBack = Boolean(edit?.unlock?.includes(field.name));
  const pending = stagedValue || stagedBack;
  const locked = Boolean(entry?.locked) && !pending;
  const agentValue = stored?.locked ? stored.agent_value : stored?.value;
  const unit = unitOf(field.name, scales);

  function commit() {
    if (draft === null) return;
    const typed = readTyped(field.name, draft);
    setDraft(null);
    if (typed === null || typed === entry?.value) return;
    void actions.setValue(item.id, field.name, typed, field.label, scaleText(field.name, scales));
  }

  function onKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") commit();
    if (event.key === "Escape") setDraft(null);
  }

  const rationale = entry?.rationale || (entry ? "Valeur posée par le PO, sans raison de l'agent." : "Pas encore estimé : la prochaine priorisation donnera sa valeur et sa raison.");
  return (
    <div className={`input-card ${pending ? "pending" : locked ? "locked" : ""}`}>
      <span className="label">
        {field.label} · {unit}
      </span>
      {field.name === "effort" ? ( // points: one of the scale's values, like a roadmap item's
        <span className="row" style={{ gap: 6 }}>
          <select
            className="valin"
            style={{ width: 90, fontSize: 14, fontWeight: 600 }}
            value={entry?.value ?? ""}
            onChange={(event) =>
              void actions.setValue(item.id, field.name, Number(event.target.value), field.label, scaleText(field.name, scales))
            }
            aria-label={`${field.label} en ${unit}`}
          >
            {(entry?.value === undefined || entry?.value === null) && <option value="">?</option>}
            {scales.effort.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
          {entry && !locked && !pending && <AiMark title="Estimé par l'IA, avec sa raison" />}
        </span>
      ) : draft !== null ? (
        <input
          className="valin"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKey}
          onBlur={commit}
          aria-label={`${field.label} en ${unit}`}
          autoFocus
        />
      ) : (
        <button
          className="valbtn"
          type="button"
          onClick={() => setDraft(draftOf(field.name, entry?.value))}
          title="Cliquez pour simuler une autre valeur"
          aria-label={`${field.label} : ${showValue(field.name, entry?.value)} ${unit}, modifier`}
        >
          {showValue(field.name, entry?.value)}
          {entry && !locked && !pending && <AiMark title="Estimé par l'IA, avec sa raison" />}
        </button>
      )}
      {locked && (
        <span className="row" style={{ gap: 6 }}>
          <span className="chip chip-po">
            ajusté par le PO{agentValue !== undefined && agentValue !== null ? ` · l'agent : ${showValue(field.name, agentValue)}` : ""}
          </span>
          {entry?.agent_value !== null && entry?.agent_value !== undefined && (
            <button className="btn btn-sm btn-po" type="button" onClick={() => actions.giveBack(item.id, field.name)}>
              Rendre à l'agent
            </button>
          )}
        </span>
      )}
      {pending && (
        <span className="row" style={{ gap: 6 }}>
          <span className="chip chip-pend">
            {stagedBack
              ? "rendu à l'agent · non enregistré"
              : `modifié${agentValue !== undefined && agentValue !== null ? ` · l'agent : ${showValue(field.name, agentValue)}` : ""}`}
          </span>
          <button className="btn btn-sm" type="button" onClick={() => actions.discard(item.id, field.name)}>
            Annuler
          </button>
        </span>
      )}
      <p>{(locked || stagedValue) && entry?.rationale ? `L'agent : ${rationale}` : rationale}</p>
    </div>
  );
}

function MoscowReason({ item, edit, actions }: { item: BacklogItem; edit: FeatureEdit | null; actions: PanelActions }) {
  const stagedLabel = edit?.moscow !== undefined;
  const stagedBack = Boolean(edit?.unlock?.includes("moscow"));
  const locked = item.moscow_locked && !stagedLabel && !stagedBack;
  return (
    <div>
      <span className="label">MoSCoW · {item.moscow ? MOSCOW[item.moscow].label : "pas encore classé"}</span>
      {locked && (
        <span className="row" style={{ gap: 6, marginTop: 4 }}>
          <span className="chip chip-po">
            ajusté par le PO{item.moscow_by_agent ? ` · l'agent : ${MOSCOW[item.moscow_by_agent].label}` : ""}
          </span>
          {item.moscow_by_agent && (
            <button className="btn btn-sm btn-po" type="button" onClick={() => actions.giveBack(item.id, "moscow")}>
              Rendre à l'agent
            </button>
          )}
        </span>
      )}
      {(stagedLabel || stagedBack) && (
        <span className="row" style={{ gap: 6, marginTop: 4 }}>
          <span className="chip chip-pend">{stagedBack ? "rendu à l'agent · non enregistré" : "modifié · non enregistré"}</span>
          <button
            className="btn btn-sm"
            type="button"
            onClick={() => actions.discard(item.id, stagedBack ? "unlock-moscow" : "moscow")}
          >
            Annuler
          </button>
        </span>
      )}
      <p style={{ margin: "4px 0 0", fontSize: 13 }}>
        {item.moscow_rationale
          ? `${item.moscow_locked || stagedLabel ? "L'agent : " : ""}${item.moscow_rationale}`
          : "Pas encore de raison : la prochaine priorisation la donnera."}
      </p>
    </div>
  );
}

function StatusControl({
  item,
  edit,
  scales,
  actions,
}: {
  item: BacklogItem;
  edit: FeatureEdit | null;
  scales: Backlog["scales"];
  actions: PanelActions;
}) {
  const [asking, setAsking] = useState(false);
  const estimate = item.rice?.effort?.value ?? null;
  const [points, setPoints] = useState<number | null>(estimate);
  const pick = (status: Status) => (status === "delivered" ? setAsking(true) : actions.setStatus(item.id, status));
  return (
    <div className="stack" style={{ gap: 8 }}>
      <Segmented
        label="Statut"
        options={STATUS_ORDER.map((value) => ({ value, label: STATUS[value].button }))}
        current={item.status}
        staged={edit?.status !== undefined}
        onPick={pick}
      />
      {asking && (
        <div className="input-card pending" role="dialog" aria-label="Effort réel">
          <span className="label">Livré · effort réel ?</span>
          <span className="row">
            <select
              className="valin"
              style={{ width: 90, fontSize: 14, fontWeight: 600 }}
              value={points ?? ""}
              onChange={(event) => setPoints(event.target.value ? Number(event.target.value) : null)}
              aria-label="Points réellement pris"
              autoFocus
            >
              {points === null && <option value="">?</option>}
              {scales.effort.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
            <span className="small">pts{estimate !== null ? ` · estimé ${estimate}` : ""}</span>
            <button
              className="btn btn-sm btn-dark"
              type="button"
              onClick={() => {
                actions.setStatus(item.id, "delivered", points ?? undefined);
                setAsking(false);
              }}
            >
              Valider
            </button>
            <button className="btn btn-sm" type="button" onClick={() => setAsking(false)}>
              Annuler
            </button>
          </span>
        </div>
      )}
    </div>
  );
}

function SprintSelect({
  item,
  edit,
  view,
  actions,
}: {
  item: BacklogItem;
  edit: FeatureEdit | null;
  view: Backlog;
  actions: PanelActions;
}) {
  const staged = edit?.target_sprint !== undefined;
  const planning = view.planning;
  const past = item.target_sprint !== null && item.target_sprint < planning.current.number;
  return (
    <div className={`input-card ${staged ? "pending" : ""}`}>
      <span className="label">Sprint · vous décidez</span>
      <span className="row">
        <select
          className="valin"
          style={{ width: 220, fontSize: 14, fontWeight: 600 }}
          value={item.target_sprint ?? ""}
          onChange={(event) => actions.setSprint(item.id, event.target.value ? Number(event.target.value) : null)}
          aria-label="Sprint de l'élément"
          disabled={isClosed(item.status)}
        >
          <option value="">Non planifié</option>
          {past && <option value={item.target_sprint!}>{`S${item.target_sprint} · terminé, reporté`}</option>}
          {planning.choices.map((choice) => (
            <option key={choice.number} value={choice.number}>
              {sprintLabel(choice)}
              {choice.number === planning.current.number ? " · en cours" : ""}
              {choice.number === planning.next.number ? " · prochain" : ""}
            </option>
          ))}
        </select>
        {staged && (
          <button className="btn btn-sm" type="button" onClick={() => actions.discard(item.id, "sprint")}>
            Annuler
          </button>
        )}
      </span>
    </div>
  );
}

function Quotes({ detail }: { detail: FeatureDetail }) {
  const quoted = detail.evidence.filter((entry) => entry.quote).slice(0, QUOTES_SHOWN);
  if (quoted.length === 0) {
    return (
      <p className="muted small" style={{ margin: "6px 0 0" }}>
        Aucune citation pour l'instant.
      </p>
    );
  }
  return (
    <>
      {quoted.map((entry, index) => {
        const channel = CHANNEL[entry.source];
        return (
          <div className="qrow" key={`${entry.customer_label}-${index}`}>
            <p className="quote">« {entry.quote} »</p>
            <span className="muted small">
              <span className={`chip ${channel?.chip ?? ""}`}>
                {channel && <Icon name={channel.icon} small />}
                {channel?.label ?? entry.source}
              </span>{" "}
              Client {entry.customer_label} · {entry.tier ?? "offre ?"}
              {entry.link && (
                <>
                  {" · "}
                  <a href={entry.link} target="_blank" rel="noreferrer">
                    Ouvrir l'original
                  </a>
                </>
              )}
            </span>
          </div>
        );
      })}
    </>
  );
}

function PlanBars({ byPlan }: { byPlan: Record<string, number> }) {
  const entries = Object.entries(byPlan).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) return <span className="muted small">Aucune preuve par offre.</span>;
  const total = entries.reduce((sum, [, count]) => sum + count, 0);
  return (
    <div className="bars">
      {entries.map(([plan, count]) => (
        <div className="barrow" key={plan}>
          <span>{plan === "unknown" ? "Non renseignée" : plan}</span>
          <span className="bar">
            <span style={{ width: `${Math.round((count / total) * 100)}%` }} />
          </span>
          <span className="num" style={{ textAlign: "right" }}>
            {count}
          </span>
        </div>
      ))}
    </div>
  );
}

function Neighbour({ label, item, fallback }: { label: string; item: BacklogItem | undefined; fallback: string }) {
  const rice = item?.rice;
  const values = rice
    ? ` — R ${formatNumber(rice.reach?.value ?? 0)} · I ${formatNumber(rice.impact?.value ?? 0)} · C ${showValue("confidence", rice.confidence?.value)} · E ${formatNumber(rice.effort?.value ?? 0)}`
    : "";
  return (
    <div className="nb">
      <span className="muted small">{label}</span>
      <span>{item ? `${item.rank} · ${item.title} · ${formatScore(item.score)}${values}` : fallback}</span>
    </div>
  );
}
