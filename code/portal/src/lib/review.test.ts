// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { AgentScore } from "../api/types";
import { reviewTrend, scoreLine } from "./review";

const score = (average: number, previous: number | null, count = 3): AgentScore => ({
  agent: "writer",
  average,
  count,
  below_bar: average < 4,
  previous_average: previous,
  flagged: [],
});

describe("the nightly review's card", () => {
  it("compares with the previous review at the tenth shown", () => {
    expect(reviewTrend(4.25, 3.9)).toBe("↑");
    expect(reviewTrend(3.5, 4)).toBe("↓");
    expect(reviewTrend(4.02, 3.98)).toBe("=");
    expect(reviewTrend(4, null)).toBeNull();
  });
  it("says the average, the outputs it covers and the arrow", () => {
    expect(scoreLine(score(4.25, 3.9))).toBe("4,3 / 5 sur 3 ↑");
    expect(scoreLine(score(5, null, 1))).toBe("5 / 5 sur 1");
  });
});
