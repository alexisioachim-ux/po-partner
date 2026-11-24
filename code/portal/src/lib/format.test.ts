// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import {
  absoluteTime,
  errorText,
  formatNumber,
  formatPercent,
  formatScore,
  formatSeconds,
  formatUsd,
  plural,
  relativeTime,
  sinceLabel,
} from "./format";

const NOW = new Date("2026-11-19T15:00:00Z");
const space = (text: string) => text.replace(/[\u202f\u00a0]/g, " ");

describe("numbers and money, the French way", () => {
  it("writes decimals with a comma and thousands with a space", () => {
    expect(formatNumber(0.25)).toBe("0,25");
    expect(space(formatNumber(2000))).toBe("2 000");
  });
  it("rounds scores for the table", () => {
    expect(formatScore(55.38)).toBe("55");
    expect(formatScore(4.44)).toBe("4,4");
    expect(formatScore(null)).toBe("—");
  });
  it("writes dollars with two decimals and never hides a cost under a cent", () => {
    expect(formatUsd("0.418000")).toBe("0,42 $");
    expect(formatUsd(0)).toBe("0,00 $");
    expect(formatUsd(0.004)).toBe("< 0,01 $");
  });
  it("writes percents and seconds", () => {
    expect(space(formatPercent(0.8))).toBe("80 %");
    expect(space(formatSeconds(11234))).toBe("11,2 s");
  });
  it("puts the plural on the noun", () => {
    expect(plural(1, "feedback")).toBe("1 feedback");
    expect(plural(3, "feedback")).toBe("3 feedbacks");
    expect(plural(2, "nouveau motif", "nouveaux motifs")).toBe("2 nouveaux motifs");
  });
});

describe("dates told from now", () => {
  it("counts minutes, hours, then days", () => {
    expect(relativeTime("2026-11-19T14:59:50Z", NOW, "UTC")).toBe("à l'instant");
    expect(relativeTime("2026-11-19T14:56:00Z", NOW, "UTC")).toBe("il y a 4 min");
    expect(relativeTime("2026-11-19T12:00:00Z", NOW, "UTC")).toBe("il y a 3 h");
    expect(relativeTime("2026-11-18T22:00:00Z", NOW, "UTC")).toBe("hier");
    expect(relativeTime("2026-11-16T10:00:00Z", NOW, "UTC")).toBe("il y a 3 jours");
    expect(relativeTime("2026-11-03T10:00:00Z", NOW, "UTC")).toBe("le 3 nov.");
  });
  it("gives the absolute moment for a hover", () => {
    expect(absoluteTime("2026-11-18T17:40:00Z", "UTC")).toBe("18 nov. à 17:40");
  });
  it("names the reference time of the dashboard", () => {
    expect(sinceLabel("2026-11-18T17:40:00Z", true, NOW, "UTC")).toBe("Depuis votre dernière visite, hier à 17:40.");
    expect(sinceLabel("2026-11-19T09:05:00Z", true, NOW, "UTC")).toBe(
      "Depuis votre dernière visite, aujourd'hui à 09:05.",
    );
    expect(sinceLabel("2026-11-03T08:00:00Z", true, NOW, "UTC")).toBe("Depuis votre dernière visite, le 3 nov. à 08:00.");
    expect(sinceLabel("2026-11-16T00:00:00Z", false, NOW, "UTC")).toBe("Cette semaine, depuis lundi.");
  });
  it("says what went wrong, from an error or anything thrown", () => {
    expect(errorText(new Error("no such feature"))).toBe("no such feature");
    expect(errorText("timeout")).toBe("timeout");
  });
});
