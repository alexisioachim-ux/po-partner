// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The words of the nightly review's cards (M28). Presentation only: the averages and the bar come from the API.
import { formatNumber } from "./format";

/** The reviewed agents' names, as the cards show them. */
export const REVIEWED_AGENT: Record<string, string> = {
  analyst: "Analyse",
  prioritizer: "Priorisation",
  writer: "Stories",
};

/** An average at the tenth the card shows: « 4,3 ». */
export function averageText(average: number): string {
  return formatNumber(Math.round(average * 10) / 10);
}

/** The arrow against the previous review, at the tenth shown; none without a previous review. */
export function reviewTrend(average: number, previous: number | null): "↑" | "↓" | "=" | null {
  if (previous === null) return null;
  const now = Math.round(average * 10);
  const before = Math.round(previous * 10);
  return now > before ? "↑" : now < before ? "↓" : "=";
}
