// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The French words for the API's enumerations (BRD-310). Presentation only: a value the API sends,
// shown in the PO's language, with the chip style that tells it apart.
import type { Moscow, RiceName, Status } from "../api/types";
import type { IconName } from "./icons";

export const CHANNEL: Record<string, { label: string; source: string; icon: IconName }> = {
  airtable: { label: "Commentaire", source: "Airtable", icon: "comment" },
  gmail: { label: "E-mail", source: "Gmail", icon: "email" },
  jira: { label: "Ticket", source: "Jira", icon: "ticket" },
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
  rising: { label: "en hausse", icon: "up", chip: "chip-dark" },
  new: { label: "nouveau", icon: "spark", chip: "chip-line" },
  stable: { label: "stable", icon: "right", chip: "" },
  declining: { label: "en baisse", icon: "down", chip: "" },
};

export const MOSCOW: Record<Moscow, { label: string; chip: string }> = {
  must: { label: "Must", chip: "chip-dark" },
  should: { label: "Should", chip: "chip-line" },
  could: { label: "Could", chip: "" },
  wont: { label: "Won't", chip: "chip-wont" },
};
export const MOSCOW_ORDER: Moscow[] = ["must", "should", "could", "wont"];

export const STATUS: Record<Status, { label: string; button: string }> = {
  candidate: { label: "candidat", button: "Candidat" },
  selected: { label: "retenu", button: "Retenu" },
  discarded: { label: "écarté", button: "Écarté" },
  delivered: { label: "livré", button: "Livré" },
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
