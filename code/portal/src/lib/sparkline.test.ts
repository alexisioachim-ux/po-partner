// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { sparkArea, sparkLast, sparkPoints } from "./sparkline";

describe("sparkline points", () => {
  it("spreads the weeks over the width, the highest count at the top", () => {
    expect(sparkPoints([0, 2, 4, 2])).toBe("0,27 40,15 80,3 120,15");
  });
  it("draws a flat line at the bottom when nothing was said", () => {
    expect(sparkPoints([0, 0])).toBe("0,27 120,27");
    expect(sparkPoints([])).toBe("");
  });
  it("draws every theme against one scale when given one", () => {
    expect(sparkPoints([0, 1], 4)).toBe("0,27 120,21");
    expect(sparkPoints([0, 4], 4)).toBe("0,27 120,3");
  });
  it("closes the area on the baseline and finds the last week", () => {
    expect(sparkArea([0, 4], 4)).toBe("0,27 0,27 120,3 120,27");
    expect(sparkLast([0, 1], 4)).toEqual([120, 21]);
    expect(sparkArea([])).toBe("");
    expect(sparkLast([])).toBeNull();
  });
});
