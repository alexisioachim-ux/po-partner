// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The words of the nightly review's card (M28). Presentation only: the averages come from the API.
import type { AgentScore } from "../api/types";
import { formatNumber } from "./format";

/** The reviewed agents' names, as the card shows them. */
export const REVIEWED_AGENT: Record<string, string> = {
  analyst: "Analyse",
  prioritizer: "Priorisation",
  writer: "Stories",
};

/** The arrow against the previous review, at the tenth the card shows; none without a previous review. */
export function reviewTrend(average: number, previous: number | null): "↑" | "↓" | "=" | null {
  if (previous === null) return null;
  const now = Math.round(average * 10);
  const before = Math.round(previous * 10);
  return now > before ? "↑" : now < before ? "↓" : "=";
}

/** « 4,2 / 5 sur 3 ↑ »: the average, how many outputs it covers, the arrow when there is one. */
export function scoreLine(score: AgentScore): string {
  const average = formatNumber(Math.round(score.average * 10) / 10);
  const trend = reviewTrend(score.average, score.previous_average);
  return `${average} / 5 sur ${score.count}${trend ? ` ${trend}` : ""}`;
}
