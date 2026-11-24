// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { SPARK_BASELINE, SPARK_HEIGHT, SPARK_WIDTH, sparkArea, sparkLast, sparkPoints } from "../lib/sparkline";

/**
 * A theme's weekly counts: a zero line, the area under the curve, the curve and a dot on the last week, in the
 * trend's colour (its class, `trend-<trend>`). The numbers are in the label for screen readers.
 */
export function Sparkline({
  counts,
  highest,
  trend,
  fixed = false,
}: {
  counts: number[];
  highest?: number;
  trend?: string;
  fixed?: boolean;
}) {
  const last = sparkLast(counts, highest);
  return (
    <svg
      className={`spark ${fixed ? "fixed" : ""} ${trend ? `trend-${trend}` : ""}`}
      viewBox={`0 0 ${SPARK_WIDTH} ${SPARK_HEIGHT}`}
      preserveAspectRatio="none"
      role="img"
      aria-label={`Par semaine : ${counts.join(", ")}`}
    >
      <line className="zero" x1={0} y1={SPARK_BASELINE} x2={SPARK_WIDTH} y2={SPARK_BASELINE} />
      <polygon className="area" points={sparkArea(counts, highest)} />
      <polyline points={sparkPoints(counts, highest)} />
      {last && <line className="dot" x1={last[0]} y1={last[1]} x2={last[0]} y2={last[1]} />}
    </svg>
  );
}
