// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The words of « Analyser maintenant » (M27). Presentation only: the counts come from the API; a channel
// that could not be read is named, so its error reaches the PO instead of « Rien de nouveau ».
import type { AnalyseNowResult } from "../api/types";
import { plural } from "./format";
import { CHANNEL } from "./labels";

/** The toast after « Analyser maintenant », before its duration and cost: what was done, then any channel not read. */
export function analyseNowOutcome(result: AnalyseNowResult): string {
  let stored = 0;
  const unread: string[] = [];
  for (const [name, channel] of Object.entries(result.ingest)) {
    if ("error" in channel) unread.push(CHANNEL[name]?.source ?? name);
    else stored += channel.stored;
  }
  const head = result.analyse.batch
    ? plural(result.analyse.analysed, "feedback analysé", "feedbacks analysés")
    : stored
      ? `${plural(stored, "feedback reçu", "feedbacks reçus")}, analysé${stored > 1 ? "s" : ""} au prochain passage`
      : "Rien de nouveau à analyser";
  if (!unread.length) return head;
  return `${head} · ${unread.join(", ")} non lu${unread.length > 1 ? "s" : ""}`;
}
