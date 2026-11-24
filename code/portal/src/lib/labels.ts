// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The French words for the API's enumerations (BRD-310). Presentation only: a value the API sends,
// shown in the PO's language, with the chip style that tells it apart.
import type { InvestCheck, Moscow, RiceName, Status } from "../api/types";
import type { IconName } from "./icons";

export const CHANNEL: Record<string, { label: string; source: string; icon: IconName; chip: string }> = {
  airtable: { label: "Commentaire", source: "Airtable", icon: "comment", chip: "chip-comment" },
  gmail: { label: "E-mail", source: "Gmail", icon: "email", chip: "chip-email" },
  jira: { label: "Ticket", source: "Jira", icon: "ticket", chip: "chip-ticket" },
};

export const REQUEST_KIND: Record<string, { label: string; chip: string }> = {
  feature: { label: "Fonctionnalité", chip: "chip-line" },
  improvement: { label: "Amélioration", chip: "chip-line" },
  bug: { label: "Bug", chip: "chip-bug" },
  question: { label: "Question", chip: "" },
  praise: { label: "Éloge", chip: "chip-good" },
  other: { label: "Autre", chip: "" },
};

export const SENTIMENT: Record<string, { label: string; className: string }> = {
  negative: { label: "négatif", className: "s-neg" },
  neutral: { label: "neutre", className: "s-neu" },
  positive: { label: "positif", className: "s-pos" },
};

export const TREND: Record<string, { label: string; icon: IconName; chip: string }> = {
  rising: { label: "en hausse", icon: "up", chip: "chip-trend-rising" },
  new: { label: "nouveau", icon: "spark", chip: "chip-trend-new" },
  stable: { label: "stable", icon: "right", chip: "chip-trend-stable" },
  declining: { label: "en baisse", icon: "down", chip: "chip-trend-declining" },
};

export const MOSCOW: Record<Moscow, { label: string; chip: string }> = {
  must: { label: "Must", chip: "chip-must" },
  should: { label: "Should", chip: "chip-should" },
  could: { label: "Could", chip: "chip-could" },
  wont: { label: "Won't", chip: "chip-wont" },
};
export const MOSCOW_ORDER: Moscow[] = ["must", "should", "could", "wont"];

export const STATUS: Record<Status, { label: string; button: string; chip: string }> = {
  candidate: { label: "candidat", button: "Candidat", chip: "chip-could" },
  selected: { label: "retenu", button: "Retenu", chip: "chip-brand" },
  discarded: { label: "écarté", button: "Écarté", chip: "chip-wont" },
  delivered: { label: "livré", button: "Livré", chip: "chip-good" },
};
export const STATUS_ORDER: Status[] = ["candidate", "selected", "discarded", "delivered"];
/** A closed item keeps its values and stories, but leaves the sprint and the ranking (BRD-118). */
export const isClosed = (status: Status) => status === "discarded" || status === "delivered";

export const RICE: { name: RiceName; letter: string; label: string }[] = [
  { name: "reach", letter: "R", label: "Portée" },
  { name: "impact", letter: "I", label: "Impact" },
  { name: "confidence", letter: "C", label: "Confiance" },
  { name: "effort", letter: "E", label: "Effort" },
];

/** The six INVEST checks, in INVEST order (BRD-123). */
export const INVEST: { name: InvestCheck; label: string }[] = [
  { name: "independent", label: "Indépendante" },
  { name: "negotiable", label: "Négociable" },
  { name: "valuable", label: "Utile" },
  { name: "estimable", label: "Estimable" },
  { name: "small", label: "Petite" },
  { name: "testable", label: "Testable" },
];

/** Why a story is not ready for a sprint, by the reason code the API sends (M20); INVEST ones are built. */
export const READINESS_REASON: Record<string, string> = {
  needs_split: "à découper",
  size_unknown: "points hors des tailles",
  criteria_count: "nombre de critères hors des réglages",
};

/** The story rules a refused answer broke (backend/domain/story_guardrails.py). */
export const BROKEN_STORY_RULE: Record<string, string> = {
  criteria_count: "nombre de critères",
  blank_criterion: "critère incomplet",
  off_scale: "points hors de l'échelle",
  blank_rationale: "raison des points manquante",
  blank_invest_note: "note INVEST manquante",
  missing_split: "découpage manquant",
};
