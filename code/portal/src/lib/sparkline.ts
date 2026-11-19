// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The points of a sparkline: weekly counts drawn left to right, the highest at the top, inside a margin.

export const SPARK_WIDTH = 120;
export const SPARK_HEIGHT = 30;
const MARGIN = 3;

export function sparkPoints(counts: number[]): string {
  if (counts.length === 0) return "";
  const highest = Math.max(1, ...counts);
  const step = counts.length > 1 ? SPARK_WIDTH / (counts.length - 1) : 0;
  return counts
    .map((count, index) => {
      const y = SPARK_HEIGHT - MARGIN - (count / highest) * (SPARK_HEIGHT - 2 * MARGIN);
      return `${Math.round(index * step * 10) / 10},${Math.round(y * 10) / 10}`;
    })
    .join(" ");
}
