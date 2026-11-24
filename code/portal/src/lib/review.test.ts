// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { averageText, reviewTrend } from "./review";

describe("the nightly review's cards", () => {
  it("compares with the previous review at the tenth shown", () => {
    expect(reviewTrend(4.25, 3.9)).toBe("↑");
    expect(reviewTrend(3.5, 4)).toBe("↓");
    expect(reviewTrend(4.02, 3.98)).toBe("=");
    expect(reviewTrend(4, null)).toBeNull();
  });
  it("shows the average at the tenth, the French way", () => {
    expect(averageText(4.25)).toBe("4,3");
    expect(averageText(5)).toBe("5");
  });
});
