// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { AnalyseNowResult, ChannelIngest } from "../api/types";
import { analyseNowOutcome } from "./analyseNow";

const read = (stored: number): ChannelIngest => ({ fetched: stored, stored, already_known: 0, skipped_blank: 0, busy: false });
const analysed = (batch: number): AnalyseNowResult["analyse"] => ({
  busy: false,
  unreachable_channels: 0,
  batch,
  analysed: batch,
  failed: 0,
  cost_usd: "0",
  outcome: batch ? "ok" : null,
});

describe("the toast of « Analyser maintenant »", () => {
  it("says what was analysed, or received for the next run", () => {
    expect(analyseNowOutcome({ ingest: { airtable: read(2) }, analyse: analysed(2) })).toBe("2 feedbacks analysés");
    expect(analyseNowOutcome({ ingest: { airtable: read(1) }, analyse: analysed(0) })).toBe(
      "1 feedback reçu, analysé au prochain passage",
    );
  });
  it("names a channel that could not be read instead of saying nothing is new", () => {
    const down = { error: "jira: 401: Not authorised" };
    expect(analyseNowOutcome({ ingest: { airtable: read(0), jira: down }, analyse: analysed(0) })).toBe(
      "Rien de nouveau à analyser · Jira non lu",
    );
    expect(analyseNowOutcome({ ingest: { gmail: down, jira: down }, analyse: analysed(0) })).toBe(
      "Rien de nouveau à analyser · Gmail, Jira non lus",
    );
  });
});
