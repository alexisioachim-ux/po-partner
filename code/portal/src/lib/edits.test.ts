// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import {
  applyTradeOff,
  asList,
  countChanges,
  discard,
  giveBack,
  keepAsIs,
  setStatus,
  setValue,
} from "./edits";

const A = "item-a";
const B = "item-b";

describe("staged edits", () => {
  it("collects values, labels and statuses per item and counts them", () => {
    let edits = setValue({}, A, "effort", 13);
    edits = setValue(edits, A, "reach", 400);
    edits = setStatus(edits, B, "selected");
    expect(asList(edits)).toEqual([
      { feature_id: A, rice: { effort: 13, reach: 400 } },
      { feature_id: B, status: "selected" },
    ]);
    expect(countChanges(edits)).toBe(3);
  });

  it("swaps a value for a « rendre à l'agent » of the same input, and back", () => {
    const given = giveBack(setValue({}, A, "effort", 13), A, "effort");
    expect(given[A]).toEqual({ feature_id: A, unlock: ["effort"] });
    expect(setValue(given, A, "effort", 8)[A]).toEqual({ feature_id: A, rice: { effort: 8 } });
  });

  it("drops an item once nothing is staged for it", () => {
    const edits = discard(setValue({}, A, "effort", 13), A, "effort");
    expect(edits).toEqual({});
    expect(countChanges(edits)).toBe(0);
  });

  it("applies a trade-off's labels, or keeps the current ones", () => {
    const changes = [
      { feature_id: A, title: "Permissions", moscow: "must" as const },
      { feature_id: B, title: "SSO", moscow: "should" as const },
    ];
    expect(asList(applyTradeOff({}, changes))).toEqual([
      { feature_id: A, moscow: "must" },
      { feature_id: B, moscow: "should" },
    ]);
    const current = { [A]: "should", [B]: "must" } as const;
    expect(asList(keepAsIs({}, changes, (id) => current[id as keyof typeof current]))).toEqual([
      { feature_id: A, moscow: "should" },
      { feature_id: B, moscow: "must" },
    ]);
  });
});
