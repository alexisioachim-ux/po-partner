// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// How a RICE value is written and typed: confidence as a percent, the others as numbers, each with the
// unit of the PO's scales. The scale itself is checked by the API (a refused value comes back 422).
import type { BacklogItem, RiceName, Scales } from "../../api/types";
import { formatNumber, formatPercent } from "../../lib/format";

export function showValue(name: RiceName, value: number | undefined): string {
  if (value === undefined) return "—";
  return name === "confidence" ? formatPercent(value) : formatNumber(value);
}

/** The value typed by the PO, in the API's unit; null when it is not a number. */
export function readTyped(name: RiceName, typed: string): number | null {
  const value = Number.parseFloat(typed.replace("%", "").replace(",", ".").trim());
  if (!Number.isFinite(value)) return null;
  return name === "confidence" ? Math.round(value) / 100 : value;
}

/** What the PO types to start from: the value as shown, without its unit. */
export function draftOf(name: RiceName, value: number | undefined): string {
  if (value === undefined) return "";
  return name === "confidence" ? String(Math.round(value * 100)) : formatNumber(value).replace(/\s/g, "");
}

export function unitOf(name: RiceName, scales: Scales): string {
  if (name === "reach") return "équipes / trimestre";
  if (name === "confidence") return "%";
  if (name === "effort") return "points";
  return `${formatNumber(Math.min(...scales.impact))} à ${formatNumber(Math.max(...scales.impact))}`;
}

/** The allowed values, for the refusal message. */
export function scaleText(name: RiceName, scales: Scales): string {
  if (name === "reach") return `un entier de 0 à ${formatNumber(scales.reach_max)}`;
  const values = scales[name].map((value) => showValue(name, value));
  return values.join(" · ");
}

/** The published formula with the item's values: R × I × C ÷ E. */
export function formulaOf(item: BacklogItem): string {
  const rice = item.rice;
  if (!rice?.reach || !rice.impact || !rice.confidence || !rice.effort) return "pas encore estimé";
  const parts = [rice.reach.value, rice.impact.value, rice.confidence.value, rice.effort.value].map(formatNumber);
  return `${parts[0]} × ${parts[1]} × ${parts[2]} ÷ ${parts[3]} = ${item.score === null ? "—" : formatNumber(item.score)}`;
}
