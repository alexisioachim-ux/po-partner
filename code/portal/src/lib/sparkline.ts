// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The geometry of a sparkline: weekly counts drawn left to right inside a margin, against a scale. The
// Tableau de bord gives every theme the same scale, the highest week of all, so a theme of four feedbacks
// stands taller than a theme of one; alone, a line is scaled to its own highest week.

export const SPARK_WIDTH = 120;
export const SPARK_HEIGHT = 30;
const MARGIN = 3;
const BASELINE = SPARK_HEIGHT - MARGIN;

function points(counts: number[], highest: number): [number, number][] {
  const top = Math.max(1, highest);
  const step = counts.length > 1 ? SPARK_WIDTH / (counts.length - 1) : 0;
  return counts.map((count, index) => [
    Math.round(index * step * 10) / 10,
    Math.round((BASELINE - (Math.min(count, top) / top) * (SPARK_HEIGHT - 2 * MARGIN)) * 10) / 10,
  ]);
}

const joined = (pairs: [number, number][]) => pairs.map(([x, y]) => `${x},${y}`).join(" ");

/** The line's points, « x,y x,y … », against `highest` (by default the line's own highest week). */
export function sparkPoints(counts: number[], highest = Math.max(...counts, 1)): string {
  return joined(points(counts, highest));
}

/** The area under the line, closed along the baseline; empty without counts. */
export function sparkArea(counts: number[], highest = Math.max(...counts, 1)): string {
  const line = points(counts, highest);
  if (line.length === 0) return "";
  return joined([[line[0][0], BASELINE], ...line, [line[line.length - 1][0], BASELINE]]);
}

/** Where the last week sits, for its dot; null without counts. */
export function sparkLast(counts: number[], highest = Math.max(...counts, 1)): [number, number] | null {
  const line = points(counts, highest);
  return line.length ? line[line.length - 1] : null;
}

/** The baseline's height, for the zero line. */
export const SPARK_BASELINE = BASELINE;
