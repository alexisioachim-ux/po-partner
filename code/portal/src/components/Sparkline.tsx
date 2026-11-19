// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { SPARK_HEIGHT, SPARK_WIDTH, sparkPoints } from "../lib/sparkline";

/** A theme's weekly counts as a line; the numbers are in the label for screen readers. */
export function Sparkline({ counts, fixed = false }: { counts: number[]; fixed?: boolean }) {
  return (
    <svg
      className={fixed ? "spark fixed" : "spark"}
      viewBox={`0 0 ${SPARK_WIDTH} ${SPARK_HEIGHT}`}
      preserveAspectRatio="none"
      role="img"
      aria-label={`Par semaine : ${counts.join(", ")}`}
    >
      <polyline points={sparkPoints(counts)} />
    </svg>
  );
}
