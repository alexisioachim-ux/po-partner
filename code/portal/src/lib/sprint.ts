// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The sprints as the backlog screen draws them (BRD-167 to BRD-170). Presentation only: which items are in
// a sprint, in what order, which are carried over, and every date come from the API (`planning`); these
// functions place them on the page and word them in French.
import type { BacklogItem, Capacity, Sprint, SprintChoice } from "../api/types";

/** The widths of a sprint's bar, in percent of the larger of the capacity and the points it takes. */
export interface BarSegments {
  delivered: number; // what the sprint already delivered, at the actual points: it used the sprint
  roadmap: number;
  feedback: number;
  share: number; // where the roadmap's share sits, as a marker: never checked (BRD-163)
}

export function barSegments(capacity: Capacity): BarSegments {
  const scale = Math.max(capacity.capacity_points, capacity.used_points, 1);
  const percent = (points: number) => Math.round((points / scale) * 100);
  return {
    delivered: percent(capacity.delivered_points),
    roadmap: percent(capacity.roadmap_points),
    feedback: percent(capacity.feedback_points),
    share: percent(capacity.roadmap_share_points),
  };
}

/** A sprint's items in the API's order, each with the ended sprint it is carried over from. */
export function sprintRows(sprint: Sprint, items: BacklogItem[]): { item: BacklogItem; carriedOverFrom: number | null }[] {
  const byId = new Map(items.map((item) => [item.id, item]));
  return sprint.lines.flatMap((line) => {
    const item = byId.get(line.feature_id);
    return item ? [{ item, carriedOverFrom: line.carried_over_from }] : [];
  });
}

const DAY = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" });

/** « S13 » */
/** Whether a suggested request still fits in the next sprint, as its card says it (BRD-211); null when its effort is unknown. */
export function fitLine(effort: number | null | undefined, freePoints: number): { fits: boolean; text: string } | null {
  if (effort === null || effort === undefined) return null;
  return { fits: effort <= freePoints, text: `${effort} / ${freePoints} pts` };
}

export function sprintName(number: number): string {
  return `S${number}`;
}

/** « Livrés », the latest sprint first (S12, S11, …); within a sprint, the API's order. */
export function latestDeliveredFirst(items: BacklogItem[]): BacklogItem[] {
  return [...items].sort((a, b) => (b.target_sprint ?? 0) - (a.target_sprint ?? 0));
}

/** « S11 · livré »: the sprint a delivered item shipped in (BRD-170); null for an item not delivered. */
export function deliveredIn(item: Pick<BacklogItem, "status" | "target_sprint">): string | null {
  return item.status === "delivered" && item.target_sprint !== null ? `${sprintName(item.target_sprint)} · livré` : null;
}

/** « S13 · 30 nov. – 13 déc. » */
export function sprintLabel(sprint: SprintChoice): string {
  return `${sprintName(sprint.number)} · ${DAY.format(new Date(sprint.start))} – ${DAY.format(new Date(sprint.end))}`;
}

/** In « Retours clients », all of them, the bugs or the requested features (BRD-168). */
export type KindFilter = "all" | "bug" | "feature";

export const KIND_FILTERS: { kind: KindFilter; label: string }[] = [
  { kind: "all", label: "Tous" },
  { kind: "bug", label: "Bugs" },
  { kind: "feature", label: "Fonctionnalités" },
];

export function keepKind(item: BacklogItem, kind: KindFilter): boolean {
  return kind === "all" || item.kind === kind;
}

export function kindCounts(items: BacklogItem[]): Record<KindFilter, number> {
  return {
    all: items.length,
    bug: items.filter((item) => item.kind === "bug").length,
    feature: items.filter((item) => item.kind === "feature").length,
  };
}
