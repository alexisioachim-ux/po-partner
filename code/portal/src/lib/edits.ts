// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The PO's staged backlog edits, kept in the page until « Enregistrer » (BRD-117, M15).
// These functions only assemble the set the API receives; whether a value is allowed, and what the
// ranking and capacity become, is the API's answer to POST /backlog/simulation.
import type { FeatureEdit, Moscow, ProposedChange, RiceName, Status } from "../api/types";

export type StagedEdits = Record<string, FeatureEdit>;

type Change = Omit<FeatureEdit, "feature_id">;

/** The staged set with `change` merged into the edit of one item; empty parts are dropped. */
export function stage(edits: StagedEdits, featureId: string, change: Change): StagedEdits {
  const current = edits[featureId] ?? { feature_id: featureId };
  return withEdit(edits, { ...current, ...change, feature_id: featureId });
}

/** A RICE value set by the PO; it replaces a pending « rendre à l'agent » of the same input. */
export function setValue(edits: StagedEdits, featureId: string, name: RiceName, value: number): StagedEdits {
  const current = edits[featureId] ?? { feature_id: featureId };
  return withEdit(edits, {
    ...current,
    rice: { ...current.rice, [name]: value },
    unlock: current.unlock?.filter((item) => item !== name),
  });
}

/** The input given back to the agent; it replaces a pending value of the same input. */
export function giveBack(edits: StagedEdits, featureId: string, name: RiceName | "moscow"): StagedEdits {
  const current = edits[featureId] ?? { feature_id: featureId };
  const rice = { ...current.rice };
  if (name !== "moscow") delete rice[name];
  const unlock = [...(current.unlock ?? []).filter((item) => item !== name), name];
  return withEdit(edits, { ...current, rice, unlock, moscow: name === "moscow" ? undefined : current.moscow });
}

/** One staged part of an item undone: a value, a label, a status or a « rendre à l'agent ». */
export function discard(
  edits: StagedEdits,
  featureId: string,
  part: RiceName | "moscow" | "status" | "roadmap" | "unlock-moscow",
): StagedEdits {
  const current = edits[featureId];
  if (!current) return edits;
  const next: FeatureEdit = { ...current, rice: { ...current.rice } };
  if (part === "moscow") delete next.moscow;
  else if (part === "status") delete next.status;
  else if (part === "roadmap") {
    delete next.roadmap_target;
    delete next.roadmap_committed;
  } else if (part === "unlock-moscow") next.unlock = current.unlock?.filter((item) => item !== "moscow");
  else {
    delete next.rice![part];
    next.unlock = current.unlock?.filter((item) => item !== part);
  }
  return withEdit(edits, next);
}

/** « Appliquer en simulation »: the labels a trade-off proposes. */
export function applyTradeOff(edits: StagedEdits, changes: ProposedChange[]): StagedEdits {
  return changes.reduce((staged, change) => stage(staged, change.feature_id, { moscow: change.moscow }), edits);
}

/** « Garder tel quel »: the current labels of the items a trade-off names, kept and locked as they are. */
export function keepAsIs(
  edits: StagedEdits,
  changes: ProposedChange[],
  currentLabel: (featureId: string) => Moscow | null,
): StagedEdits {
  return changes.reduce((staged, change) => {
    const label = currentLabel(change.feature_id);
    return label ? stage(staged, change.feature_id, { moscow: label }) : staged;
  }, edits);
}

/** The status the PO picked. */
export function setStatus(edits: StagedEdits, featureId: string, status: Status): StagedEdits {
  return stage(edits, featureId, { status });
}

/** How many separate changes are staged, for the save bar. */
export function countChanges(edits: StagedEdits): number {
  return Object.values(edits).reduce(
    (total, edit) =>
      total +
      Object.keys(edit.rice ?? {}).length +
      (edit.unlock?.length ?? 0) +
      (edit.moscow ? 1 : 0) +
      (edit.status ? 1 : 0) +
      (edit.roadmap_target !== undefined || edit.roadmap_committed !== undefined ? 1 : 0),
    0,
  );
}

/** The set as the API takes it. */
export function asList(edits: StagedEdits): FeatureEdit[] {
  return Object.values(edits);
}

function withEdit(edits: StagedEdits, edit: FeatureEdit): StagedEdits {
  const cleaned = clean(edit);
  const next = { ...edits };
  if (cleaned) next[edit.feature_id] = cleaned;
  else delete next[edit.feature_id];
  return next;
}

function clean(edit: FeatureEdit): FeatureEdit | null {
  const result: FeatureEdit = { feature_id: edit.feature_id };
  if (edit.rice && Object.keys(edit.rice).length) result.rice = edit.rice;
  if (edit.unlock && edit.unlock.length) result.unlock = edit.unlock;
  if (edit.moscow) result.moscow = edit.moscow;
  if (edit.status) result.status = edit.status;
  if (edit.roadmap_target !== undefined) result.roadmap_target = edit.roadmap_target;
  if (edit.roadmap_committed !== undefined) result.roadmap_committed = edit.roadmap_committed;
  return Object.keys(result).length > 1 ? result : null;
}
