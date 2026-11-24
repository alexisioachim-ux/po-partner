// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// French formats for everything the PO reads (BRD-310): numbers, money, percents, durations, dates.
// Presentation only: every number comes from the API; these functions only write it.

const LOCALE = "fr-FR";

/** What went wrong, as the API or the browser said it, for the end of a toast or a banner. */
export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** A number the French way, up to two decimals: 0,25 · 2 000. */
export function formatNumber(value: number): string {
  return new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 2 }).format(value);
}

/** A score as the table shows it: whole above 10, one decimal below; the exact value is in the formula. */
export function formatScore(value: number | null): string {
  if (value === null) return "—";
  return new Intl.NumberFormat(LOCALE, { maximumFractionDigits: value >= 10 ? 0 : 1 }).format(value);
}

/** A cost in US dollars: 0,40 $; a cost under a cent is not shown as nothing. */
export function formatUsd(amount: number | string): string {
  const value = Number(amount);
  if (value > 0 && value < 0.005) return "< 0,01 $";
  const text = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value);
  return `${text} $`;
}

/** A fraction as a percent: 0.8 → 80 %. */
export function formatPercent(fraction: number): string {
  return `${formatNumber(Math.round(fraction * 100))} %`;
}

/** A duration in seconds, one decimal: 11,2 s. */
export function formatSeconds(milliseconds: number): string {
  return `${new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 1 }).format(milliseconds / 1000)} s`;
}

/** The calendar day of a moment in a time zone (the browser's by default), as YYYY-MM-DD. */
function dayKey(moment: Date, timeZone?: string): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(moment);
}

function daysBetween(earlier: Date, later: Date, timeZone?: string): number {
  const start = Date.parse(dayKey(earlier, timeZone));
  const end = Date.parse(dayKey(later, timeZone));
  return Math.round((end - start) / 86_400_000);
}

function clock(moment: Date, timeZone?: string): string {
  return new Intl.DateTimeFormat(LOCALE, { timeZone, hour: "2-digit", minute: "2-digit" }).format(moment);
}

function dayMonth(moment: Date, timeZone?: string): string {
  return new Intl.DateTimeFormat(LOCALE, { timeZone, day: "numeric", month: "short" }).format(moment);
}

/** A moment told from now: à l'instant, il y a 4 min, il y a 2 h, hier, il y a 3 jours, le 3 nov. */
export function relativeTime(iso: string, now: Date, timeZone?: string): string {
  const moment = new Date(iso);
  const seconds = Math.max(0, (now.getTime() - moment.getTime()) / 1000);
  const days = daysBetween(moment, now, timeZone);
  if (seconds < 45) return "à l'instant";
  if (seconds < 3600) return `il y a ${Math.max(1, Math.round(seconds / 60))} min`;
  if (days === 0) return `il y a ${Math.round(seconds / 3600)} h`;
  if (days === 1) return "hier";
  if (days < 7) return `il y a ${days} jours`;
  return `le ${dayMonth(moment, timeZone)}`;
}

/** The absolute moment, for a hover: 19 nov. à 17:40. */
export function absoluteTime(iso: string, timeZone?: string): string {
  const moment = new Date(iso);
  return `${dayMonth(moment, timeZone)} à ${clock(moment, timeZone)}`;
}

/** The dashboard's reference time, as a sentence: since the last visit, or since Monday without one. */
export function sinceLabel(iso: string, lastVisit: boolean, now: Date, timeZone?: string): string {
  if (!lastVisit) return "Cette semaine, depuis lundi.";
  const moment = new Date(iso);
  const days = daysBetween(moment, now, timeZone);
  const day = days === 0 ? "aujourd'hui" : days === 1 ? "hier" : `le ${dayMonth(moment, timeZone)}`;
  return `Depuis votre dernière visite, ${day} à ${clock(moment, timeZone)}.`;
}

/** « 1 feedback » / « 3 feedbacks »: the plural on the noun only, as French writes counts. */
export function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return `${formatNumber(count)} ${count > 1 ? pluralForm : singular}`;
}
