// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The words of the story page and the backlog's « Story » column (M20). Presentation only: the verdict and
// its reasons come from the API (BRD-307); this file only says them in French.
import type { StoryAnswer, StoryVersion } from "../api/types";
import { absoluteTime } from "./format";
import { BROKEN_STORY_RULE, INVEST, READINESS_REASON } from "./labels";

/** The readiness reasons the API gives (backend/domain/story_readiness.py), named once for the story page. */
export const NEEDS_SPLIT = "needs_split";
export const SIZE_UNKNOWN = "size_unknown";
export const CRITERIA_COUNT = "criteria_count";
export const INVEST_FAILED_PREFIX = "invest_";

/** The backlog's « Story » column: whether the item has a story, any version. */
export function storyColumn(storyVersion: number | null): "Oui" | "Non" {
  return storyVersion === null ? "Non" : "Oui";
}

/** One reason the API gives, in French: « L, à découper », « INVEST : petite ». */
export function reasonLabel(reason: string, size: string | null): string {
  if (reason === NEEDS_SPLIT) return `${size ?? "?"}, ${READINESS_REASON[reason]}`;
  if (reason.startsWith(INVEST_FAILED_PREFIX)) {
    const name = reason.slice(INVEST_FAILED_PREFIX.length);
    const check = INVEST.find((entry) => entry.name === name);
    return `INVEST : ${(check?.label ?? name).toLowerCase()}`;
  }
  return READINESS_REASON[reason] ?? reason;
}

/** The line under the verdict: what stops the story, that nothing does, or what the PO validated it despite. */
export function readinessLine(version: StoryVersion): string {
  const { ready, validated_by_po: byPo, reasons } = version.readiness;
  const named = reasons.map((reason) => reasonLabel(reason, version.size)).join(" · ");
  if (byPo) return `Validée par le PO malgré : ${named}`;
  return ready ? "Rien ne bloque : copiez-la pour la squad." : named;
}

/**
 * One line of the « Version » list: « v2 · consigne du PO · 23 nov. à 18:40 · dernière ». The instruction
 * itself is not in the line, however short: the page shows it in full under the list.
 */
export function versionLabel(version: StoryVersion, latest: boolean, timeZone?: string): string {
  const how = version.trigger === "automatic" ? "auto" : version.instruction ? "consigne du PO" : "à la demande";
  const parts = [`v${version.version}`, how, absoluteTime(version.created_at, timeZone)];
  if (latest) parts.push("dernière");
  return parts.join(" · ");
}

/** A quick instruction the PO clicks, added on its own line after what they already typed. */
export function addInstruction(typed: string, quick: string): string {
  const before = typed.trimEnd();
  return before ? `${before}\n${quick}` : quick;
}

/** The toast after « Rédiger la story » or « Régénérer », before its duration and cost. */
export function storyOutcome(answer: StoryAnswer): string {
  if (answer.outcome === "ok" && answer.story) return `Version ${answer.story.version} rédigée`;
  if (answer.outcome === "rules_broken") {
    const rules = answer.broken_rules.map((rule) => BROKEN_STORY_RULE[rule] ?? rule).join(", ");
    return `Story refusée par les règles (${rules}) : la version précédente reste`;
  }
  return "La rédaction a échoué : la version précédente reste";
}
