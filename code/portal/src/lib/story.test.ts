// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { StoryAnswer, StoryVersion } from "../api/types";
import { addInstruction, readinessLine, storyColumn, storyOutcome, versionLabel } from "./story";

function version(fields: Partial<StoryVersion>): StoryVersion {
  return {
    id: "s1",
    feature_id: "f1",
    version: 1,
    trigger: "command",
    instruction: null,
    created_at: "2026-11-23T17:40:00Z",
    story: {} as StoryVersion["story"],
    size: "M",
    readiness: { ready: true, validated_by_po: false, reasons: [] },
    validated_by_po_at: null,
    markdown: "## Titre",
    cost_usd: "0.04",
    latency_ms: 14000,
    ...fields,
  };
}

describe("the story column", () => {
  it("says whether the item has a story, whatever its version", () => {
    expect(storyColumn(null)).toBe("Non");
    expect(storyColumn(1)).toBe("Oui");
    expect(storyColumn(3)).toBe("Oui");
  });
});

describe("a version line", () => {
  it("says the number, how it was written, when, and whether it is the latest", () => {
    const regenerated = version({ version: 2, instruction: "Découpe en deux" });
    expect(versionLabel(regenerated, true, "UTC")).toBe("v2 · consigne du PO · 23 nov. à 17:40 · dernière");
    expect(versionLabel(version({ trigger: "automatic" }), false, "UTC")).toBe("v1 · auto · 23 nov. à 17:40");
    expect(versionLabel(version({}), false, "UTC")).toBe("v1 · à la demande · 23 nov. à 17:40");
  });

  it("never carries the instruction, however long: the page shows it under the list", () => {
    const long = version({ version: 2, instruction: "Réponses du client et de la squad : ".repeat(20) });
    expect(versionLabel(long, false, "UTC")).toBe("v2 · consigne du PO · 23 nov. à 17:40");
  });
});

describe("the readiness line", () => {
  it("names every reason the API gives, in its order", () => {
    const big = version({ size: "L", readiness: { ready: false, validated_by_po: false, reasons: ["needs_split", "invest_small"] } });
    expect(readinessLine(big)).toBe("L, à découper · INVEST : petite");
    expect(readinessLine(version({}))).toBe("Rien ne bloque : copiez-la pour la squad.");
  });

  it("says what the PO validated the story despite", () => {
    const validated = version({ readiness: { ready: true, validated_by_po: true, reasons: ["invest_estimable"] } });
    expect(readinessLine(validated)).toBe("Validée par le PO malgré : INVEST : estimable");
  });
});

describe("the outcome of a writing", () => {
  const answer = (fields: Partial<StoryAnswer>): StoryAnswer => ({
    outcome: "ok",
    broken_rules: [],
    story: version({ version: 3 }),
    cost_usd: "0.04",
    latency_ms: 14000,
    ...fields,
  });

  it("names the version written, or the rules that refused it", () => {
    expect(storyOutcome(answer({}))).toBe("Version 3 rédigée");
    expect(storyOutcome(answer({ outcome: "rules_broken", story: null, broken_rules: ["criteria_count"] }))).toBe(
      "Story refusée par les règles (nombre de critères) : la version précédente reste",
    );
    expect(storyOutcome(answer({ outcome: "error", story: null }))).toBe("La rédaction a échoué : la version précédente reste");
  });
});

describe("a quick instruction", () => {
  it("starts the text when nothing is typed, else goes on its own line after it", () => {
    expect(addInstruction("", "Découpe en deux")).toBe("Découpe en deux");
    expect(addInstruction("  ", "Découpe en deux")).toBe("Découpe en deux");
    expect(addInstruction("Le hors-ligne à part. ", "Mobile seulement")).toBe("Le hors-ligne à part.\nMobile seulement");
  });
});
