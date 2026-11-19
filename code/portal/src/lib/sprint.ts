// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The next sprint as the backlog screen draws it (BRD-167, BRD-168). Presentation only: which items are in
// the sprint, in what order and where the cut line falls come from the API (`sprint.lines`); these
// functions place them on the page.
import type { BacklogItem, Capacity, Sprint } from "../api/types";

/** The widths of the budget bar, in percent of the larger of the capacity and the sprint's points. */
export interface BarSegments {
  roadmap: number;
  feedback: number;
  share: number; // where the roadmap's share sits, as a marker: never checked (BRD-163)
}

export function barSegments(capacity: Capacity): BarSegments {
  const scale = Math.max(capacity.capacity_points, capacity.sprint_points, 1);
  const percent = (points: number) => Math.round((points / scale) * 100);
  return {
    roadmap: percent(capacity.roadmap_points),
    feedback: percent(capacity.feedback_points),
    share: percent(capacity.roadmap_share_points),
  };
}

/** The sprint's items in order: those that fit, then those below the cut line. */
export function sprintRows(sprint: Sprint, items: BacklogItem[]): { fits: BacklogItem[]; below: BacklogItem[] } {
  const byId = new Map(items.map((item) => [item.id, item]));
  const fits: BacklogItem[] = [];
  const below: BacklogItem[] = [];
  for (const line of sprint.lines) {
    const item = byId.get(line.feature_id);
    if (item) (line.fits ? fits : below).push(item);
  }
  return { fits, below };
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
