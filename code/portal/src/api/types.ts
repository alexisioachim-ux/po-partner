// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The API's read models, as TypeScript types: a mirror of backend/repository/*read_model*.py (LLD §23 to §25).
// Amounts in USD arrive as strings (Python decimals); dates as ISO strings in UTC.

export type Iso = string;
export type Usd = string;
export type RiceName = "reach" | "impact" | "confidence" | "effort";
export type Moscow = "must" | "should" | "could" | "wont";
export type Status = "candidate" | "selected" | "discarded" | "delivered";
export type Origin = "roadmap" | "feedback";

export interface RiceInput {
  value: number;
  rationale: string;
  locked: boolean;
  agent_value: number | null;
}

export interface FeatureView {
  id: string;
  rank: number | null;
  previous_rank: number | null;
  rank_changed_at: Iso | null;
  score: number | null;
  title: string;
  kind: "feature" | "bug";
  origin: Origin;
  roadmap_target: string | null;
  roadmap_committed: boolean;
  status: Status;
  moscow: Moscow | null;
  moscow_locked: boolean;
  moscow_by_agent: Moscow | null;
  moscow_rationale: string | null;
  rice: Partial<Record<RiceName, RiceInput>> | null;
  risks: string[];
  dependencies: string[];
  evidence_count: number;
  customers: number;
  theme: string | null;
  theme_trend: string | null;
  prioritised_at: Iso | null;
  prioritization_attempts: number;
}

export interface BacklogItem extends FeatureView {
  movement: number | null;
  newly_ranked: boolean;
  modified: boolean;
}

export interface Capacity {
  sprint_points: number;
  roadmap_points: number;
  feedback_points: number;
  free_points: number;
  capacity_points: number;
  roadmap_share_points: number; // the roadmap's share, a marker, never checked (BRD-210)
  exceeded: boolean;
  lines_without_points: number;
}

/** One line of the next sprint: the committed roadmap first, then the Must requests by rank (BRD-167). */
export interface SprintLine {
  feature_id: string;
  points: number | null;
  fits: boolean;
}

export interface Sprint {
  lines: SprintLine[];
  capacity: Capacity;
}

export interface ProposedChange {
  feature_id: string;
  title: string;
  moscow: Moscow;
}

export interface TradeOff {
  summary: string;
  changes: ProposedChange[];
  settled: boolean;
}

export interface Recommendation {
  text: string;
  trade_offs: TradeOff[];
  made_at: Iso;
  items_estimated: number;
  cost_usd: Usd;
}

export interface Scales {
  reach_max: number;
  impact: number[];
  confidence: number[];
  effort: number[];
}

export interface Backlog {
  items: BacklogItem[];
  sprint: Sprint;
  recommendation: Recommendation | null;
  scales: Scales;
  quarters: string[]; // the target quarters to pick from, `2027-Q1`, this quarter first
  simulated: boolean;
}

export interface Evidence {
  quote: string | null;
  customer_label: string;
  segment: string | null;
  tier: string | null;
  source: string;
  link: string | null;
  written_at: Iso;
}

export interface FeatureDetail extends FeatureView {
  description: string | null;
  by_segment: Record<string, number>;
  by_plan: Record<string, number>;
  evidence: Evidence[];
  theme_counts_by_week: Record<string, number>;
}

/** Everything the PO staged for one item: what `POST /backlog/simulation` and `/backlog/edits` take. */
export interface FeatureEdit {
  feature_id: string;
  rice?: Partial<Record<RiceName, number>>;
  unlock?: Array<RiceName | "moscow">;
  moscow?: Moscow;
  status?: Status;
  roadmap_target?: string;
  roadmap_committed?: boolean;
}

/** A roadmap item the PO adds: always a feature, sized by the PO, never estimated (HLD-125). */
export interface RoadmapItemInput {
  title: string;
  description: string;
  roadmap_target: string; // a quarter, `2027-Q1`
  roadmap_committed: boolean;
  effort: number | null;
}

export interface Theme {
  id: string;
  name: string;
  description: string | null;
  trend: "new" | "rising" | "stable" | "declining";
  counts_by_week: Record<string, number>;
  weekly_counts: number[];
  recent_feedbacks: number;
  feedbacks: number;
  segments: Record<string, number>;
  features: { id: string; title: string; kind: string; rank: number | null }[];
  bug_features: number;
  created_at: Iso;
}

export interface Feedback {
  id: string;
  source: string;
  source_ref: string;
  link: string | null;
  written_at: Iso;
  received_at: Iso;
  status: "ingested" | "analysed" | "failed";
  segment: string | null;
  tier: string | null;
  summary: string | null;
  sentiment: "negative" | "neutral" | "positive" | null;
  urgency: string | null;
  requests: { kind: string; title: string; quote: string | null }[];
  themes: string[];
}

export type DecisionKind =
  | "scheduler_failing"
  | "trade_off"
  | "capacity_exceeded"
  | "new_theme"
  | "feedbacks_waiting"
  | "items_not_estimated"
  | "feedbacks_failed";

export interface DecisionCard {
  kind: DecisionKind;
  count: number;
  subject_id: string | null;
  subject: string | null;
  details: string[];
}

export interface Overview {
  since: Iso;
  since_last_visit: boolean;
  workspace: { product: string; po_name: string };
  figures: { new_feedbacks: number; new_themes: number; rank_changes: number };
  to_decide: DecisionCard[];
  highlights: { items: string[]; calls: number; feedbacks: number; cost_usd: Usd; latest_at: Iso | null };
  scheduler: {
    last_run_at: Iso | null;
    last_run_status: string | null;
    interval_seconds: number;
    stale: boolean;
    sources: string[];
    feedbacks_waiting: number;
    feedbacks_failed: number;
  };
  cost_today_usd: Usd;
  refresh_seconds: number;
}

export interface AnalyseNowResult {
  ingest: Record<string, { stored: number }>;
  analyse: { busy: boolean; batch: number; analysed: number; failed: number; cost_usd: Usd; outcome: string | null };
}

export interface PrioritiseNowResult {
  busy: boolean;
  batch: number;
  estimated: number;
  refused: number;
  cost_usd: Usd;
  outcome: string | null;
}
