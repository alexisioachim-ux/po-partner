// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { BacklogItem, Capacity } from "../api/types";
import { barSegments, keepKind, kindCounts, sprintRows } from "./sprint";

const CAPACITY: Capacity = {
  sprint_points: 30,
  roadmap_points: 16,
  feedback_points: 14,
  free_points: 10,
  capacity_points: 40,
  roadmap_share_points: 20,
  exceeded: false,
  lines_without_points: 0,
};

function item(id: string, kind: "feature" | "bug" = "feature"): BacklogItem {
  return { id, kind } as BacklogItem;
}

describe("the budget bar", () => {
  it("draws each source against the capacity, with the share as a marker", () => {
    expect(barSegments(CAPACITY)).toEqual({ roadmap: 40, feedback: 35, share: 50 });
  });

  it("scales to the sprint's points when they exceed the capacity", () => {
    const over = { ...CAPACITY, sprint_points: 50, roadmap_points: 30, feedback_points: 20, exceeded: true };
    const segments = barSegments(over);
    expect(segments.roadmap + segments.feedback).toBe(100);
    expect(segments.share).toBe(40);
  });
});

describe("the sprint rows", () => {
  it("keeps the API's order and splits at the cut line", () => {
    const items = [item("a"), item("b"), item("c"), item("d")];
    const sprint = {
      lines: [
        { feature_id: "c", points: 8, fits: true },
        { feature_id: "a", points: 21, fits: true },
        { feature_id: "b", points: 13, fits: false },
      ],
      capacity: CAPACITY,
    };
    const rows = sprintRows(sprint, items);
    expect(rows.fits.map((row) => row.id)).toEqual(["c", "a"]);
    expect(rows.below.map((row) => row.id)).toEqual(["b"]);
  });
});

describe("the kind filter of « Retours clients »", () => {
  const items = [item("a", "bug"), item("b"), item("c"), item("d", "bug"), item("e")];

  it("counts all, bugs and features", () => {
    expect(kindCounts(items)).toEqual({ all: 5, bug: 2, feature: 3 });
  });

  it("keeps the kind picked", () => {
    expect(items.filter((row) => keepKind(row, "bug")).map((row) => row.id)).toEqual(["a", "d"]);
    expect(items.filter((row) => keepKind(row, "all"))).toHaveLength(5);
  });
});
