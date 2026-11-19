// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { LAST_SEEN_KEY, markSeen, visitSince } from "./lastVisit";

class MemoryStore {
  private values = new Map<string, string>();
  getItem(key: string) {
    return this.values.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.values.set(key, value);
  }
}

describe("the last visit", () => {
  it("is absent on a first visit, and stays absent for the whole visit", () => {
    const local = new MemoryStore();
    const session = new MemoryStore();
    expect(visitSince(local, session)).toBeNull();
    markSeen(local, new Date("2026-11-19T10:00:00Z"));
    expect(visitSince(local, session)).toBeNull(); // a reload in the same visit
  });

  it("is the time last seen, read once per visit", () => {
    const local = new MemoryStore();
    local.setItem(LAST_SEEN_KEY, "2026-11-18T17:40:00.000Z");
    const session = new MemoryStore();
    expect(visitSince(local, session)).toBe("2026-11-18T17:40:00.000Z");
    markSeen(local, new Date("2026-11-19T10:00:00Z"));
    expect(visitSince(local, session)).toBe("2026-11-18T17:40:00.000Z");
    expect(visitSince(local, new MemoryStore())).toBe("2026-11-19T10:00:00.000Z"); // the next visit
  });

  it("gives no last visit when storage refuses access", () => {
    const refusing = {
      getItem: () => {
        throw new Error("denied");
      },
      setItem: () => {
        throw new Error("denied");
      },
    };
    expect(visitSince(refusing, refusing)).toBeNull();
    expect(() => markSeen(refusing, new Date())).not.toThrow();
  });
});
