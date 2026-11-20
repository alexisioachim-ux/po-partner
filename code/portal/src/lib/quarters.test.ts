// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { pickerQuarters, quarterLabel } from "./quarters";

describe("roadmap quarters", () => {
  it("shows a stored quarter in French, and anything else as it is", () => {
    expect(quarterLabel("2027-Q1")).toBe("T1 2027");
    expect(quarterLabel("2026-Q4")).toBe("T4 2026");
    expect(quarterLabel("Sprint 12")).toBe("Sprint 12");
    expect(quarterLabel(null)).toBe("?");
  });

  it("offers the coming quarters and keeps an item's past one", () => {
    const offered = ["2026-Q4", "2027-Q1"];
    expect(pickerQuarters(offered, "2027-Q1")).toEqual(offered);
    expect(pickerQuarters(offered, "2026-Q2")).toEqual(["2026-Q2", "2026-Q4", "2027-Q1"]);
    expect(pickerQuarters(offered, null)).toEqual(offered);
  });
});
