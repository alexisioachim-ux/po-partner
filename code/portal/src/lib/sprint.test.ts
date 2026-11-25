// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { BacklogItem, Capacity } from "../api/types";
import {
  barSegments,
  deliveredIn,
  fitLine,
  keepKind,
  kindCounts,
  latestDeliveredFirst,
  sprintLabel,
  sprintName,
  sprintRows,
} from "./sprint";

const CAPACITY: Capacity = {
  used_points: 30,
  planned_points: 30,
  roadmap_points: 16,
  feedback_points: 14,
  free_points: 10,
  capacity_points: 40,
  roadmap_share_points: 20,
  exceeded: false,
  lines_without_points: 0,
  delivered_points: 0,
};

function item(id: string, kind: "feature" | "bug" = "feature"): BacklogItem {
  return { id, kind } as BacklogItem;
}

describe("a sprint's bar", () => {
  it("draws each source against the capacity, with the share as a marker", () => {
    expect(barSegments(CAPACITY)).toEqual({ delivered: 0, roadmap: 40, feedback: 35, share: 50 });
  });

  it("keeps what the sprint delivered in the bar, at the actual points", () => {
    const halfDone = { ...CAPACITY, used_points: 38, roadmap_points: 16, feedback_points: 6, planned_points: 22, delivered_points: 16 };
    expect(barSegments(halfDone)).toEqual({ delivered: 40, roadmap: 40, feedback: 15, share: 50 });
  });

  it("scales to the points the sprint takes when they exceed the capacity", () => {
    const over = { ...CAPACITY, used_points: 50, planned_points: 50, roadmap_points: 30, feedback_points: 20, exceeded: true };
    const segments = barSegments(over);
    expect(segments.delivered + segments.roadmap + segments.feedback).toBe(100);
    expect(segments.share).toBe(40);
  });
});

describe("a sprint's rows", () => {
  it("keeps the API's order and the sprint each item is carried over from", () => {
    const sprint = {
      number: 13,
      start: "2026-11-30",
      end: "2026-12-13",
      capacity: CAPACITY,
      lines: [
        { feature_id: "c", points: 8, carried_over_from: 12 },
        { feature_id: "a", points: 21, carried_over_from: null },
      ],
    };
    const rows = sprintRows(sprint, [item("a"), item("b"), item("c")]);
    expect(rows.map((row) => [row.item.id, row.carriedOverFrom])).toEqual([
      ["c", 12],
      ["a", null],
    ]);
  });

  it("names a sprint with its dates", () => {
    expect(sprintName(13)).toBe("S13");
    expect(sprintLabel({ number: 13, start: "2026-11-30", end: "2026-12-13" })).toBe("S13 · 30 nov. – 13 déc.");
  });

  it("says which sprint a delivered item shipped in, and nothing for any other item", () => {
    expect(deliveredIn({ status: "delivered", target_sprint: 11 })).toBe("S11 · livré");
    expect(deliveredIn({ status: "selected", target_sprint: 12 })).toBeNull();
    expect(deliveredIn({ status: "discarded", target_sprint: null })).toBeNull();
  });

  it("lists delivered items from the latest sprint down, keeping the order within a sprint", () => {
    const delivered = (id: string, target_sprint: number) => ({ ...item(id), target_sprint }) as BacklogItem;
    const items = [delivered("a", 9), delivered("b", 11), delivered("c", 12), delivered("d", 11), delivered("e", 10)];
    expect(latestDeliveredFirst(items).map((row) => row.id)).toEqual(["c", "b", "d", "e", "a"]);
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

describe("fitLine", () => {
  it("says whether a suggestion still fits in what the next sprint has left", () => {
    expect(fitLine(3, 9)).toEqual({ fits: true, text: "3 / 9 pts" });
    expect(fitLine(9, 9)?.fits).toBe(true);
    expect(fitLine(13, 9)).toEqual({ fits: false, text: "13 / 9 pts" });
    expect(fitLine(null, 9)).toBeNull();
  });
});
