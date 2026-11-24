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
  target_sprint: number | null; // the sprint the PO planned it into; null: not planned (M19)
  actual_points: number | null; // the points it took, once delivered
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
  story_version: number | null; // the latest version of its story; null: none yet (M17)
}

export interface BacklogItem extends FeatureView {
  movement: number | null;
  newly_ranked: boolean;
  modified: boolean;
  proposed: boolean; // a Must request not planned: the AI proposes it for the next sprint
  late: boolean; // open and carried over at least twice
}

export interface Capacity {
  used_points: number; // open lines plus what the sprint already delivered, at the actual points
  planned_points: number; // the open lines
  roadmap_points: number;
  feedback_points: number;
  free_points: number;
  capacity_points: number;
  roadmap_share_points: number; // the roadmap's share, a marker, never checked (BRD-210)
  exceeded: boolean; // shown red, never blocked: the PO's choice (BRD-113)
  lines_without_points: number;
  delivered_points: number;
}

/** One line of a sprint: carried-over items first, then the roadmap, then requests by rank (BRD-167). */
export interface SprintLine {
  feature_id: string;
  points: number | null;
  carried_over_from: number | null;
}

export interface Sprint {
  number: number;
  start: string; // ISO date
  end: string;
  lines: SprintLine[];
  capacity: Capacity;
}

export interface SprintChoice {
  number: number;
  start: string;
  end: string;
}

/** The sprints (M19): the current and the next in full, later ones in short, the record of ended ones. */
export interface Planning {
  current: Sprint;
  next: Sprint;
  later: (SprintChoice & { planned_points: number; items: number })[];
  choices: SprintChoice[];
  history: { number: number; delivered_points: number; carried_over: number }[];
  velocity: number | null;
  capacity_points: number;
}

export interface TradeOffSide {
  feature_id: string;
  title: string;
}

export type TradeOffStatus = "to_decide" | "settled" | "outdated";

export interface TradeOff {
  gains: TradeOffSide;
  waits: TradeOffSide | null; // null: a suggestion
  summary: string;
  status: TradeOffStatus;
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
  planning: Planning;
  recommendation: Recommendation | null;
  scales: Scales;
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
  explanation: string | null; // the latest deeper « Pourquoi ? » (M22, HLD-133)
  explained_at: Iso | null;
}

/** Everything the PO staged for one item: what `POST /backlog/simulation` and `/backlog/edits` take. */
export interface FeatureEdit {
  feature_id: string;
  rice?: Partial<Record<RiceName, number>>;
  unlock?: Array<RiceName | "moscow">;
  moscow?: Moscow;
  status?: Status;
  target_sprint?: number | null; // sent only when changed; null means not planned
  actual_points?: number; // only with « livré »
}

/** A roadmap item the PO adds: always a feature, sized and planned by the PO, never estimated (HLD-125). */
export interface RoadmapItemInput {
  title: string;
  description: string;
  effort: number | null;
  target_sprint: number | null;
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
  | "carried_over"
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

/** The nightly review (M28): one agent's average, its previous average, the outputs below the bar. */
export interface AgentScore {
  agent: string;
  average: number;
  count: number;
  below_bar: boolean;
  previous_average: number | null;
  flagged: { score: number; broken_rules: string[]; note: string; feature_id: string | null }[];
}

export interface AgentReview {
  reviewed_at: Iso;
  cost_usd: Usd;
  agents: AgentScore[];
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
  agent_review: AgentReview | null;
}

/** One channel read by « Analyser maintenant » (backend/services/ingest.py, IngestResult). */
export interface ChannelIngest {
  fetched: number;
  stored: number;
  already_known: number;
  skipped_blank: number;
  busy: boolean;
}

/** A channel that could not be read: its error, never a record (routes_command.py, ChannelError). */
export interface ChannelError {
  error: string;
}

/** POST /commands/analyse-now (routes_command.py, AnalyseNowAnswer). */
export interface AnalyseNowResult {
  ingest: Record<string, ChannelIngest | ChannelError>;
  analyse: {
    busy: boolean;
    unreachable_channels: number;
    batch: number;
    analysed: number;
    failed: number;
    cost_usd: Usd;
    outcome: string | null;
  };
}

export interface PrioritiseNowResult {
  busy: boolean;
  batch: number;
  estimated: number;
  refused: number;
  cost_usd: Usd;
  outcome: string | null;
}

export type InvestCheck = "independent" | "negotiable" | "valuable" | "estimable" | "small" | "testable";

/** What the writer wrote for one version (backend/agents/writer/schema.py). */
export interface StoryDraft {
  title: string;
  as_a: string;
  i_want: string;
  so_that: string;
  acceptance_criteria: { given: string; when: string; then: string }[];
  points: number;
  points_rationale: string;
  assumptions: string[];
  open_questions: string[];
  invest: Record<InvestCheck, { passed: boolean; note: string }>;
  split_suggestion: { title: string; summary: string }[];
}

/** One stored version of an item's story (M17), with its verdict « Prête pour le sprint ? » (M20). */
export interface StoryVersion {
  id: string;
  feature_id: string;
  version: number;
  trigger: "automatic" | "command";
  instruction: string | null;
  created_at: Iso;
  story: StoryDraft;
  size: string | null; // null when the PO's sizes no longer hold its points
  readiness: { ready: boolean; validated_by_po: boolean; reasons: string[] }; // validated_by_po: ready on the PO's word
  validated_by_po_at: Iso | null; // « Validation PO » on this version
  markdown: string;
  cost_usd: Usd;
  latency_ms: number;
}

/** `GET /features/{id}/stories`: the versions, latest first, and the PO's quick instructions. */
export interface FeatureStories {
  versions: StoryVersion[];
  quick_instructions: string[];
}

/** `POST /features/{id}/stories`: what happened, and the version stored when one was. */
export interface StoryAnswer {
  outcome: string; // ok, rules_broken, or the call's refusal, invalid_output, error
  broken_rules: string[];
  story: StoryVersion | null;
  cost_usd: Usd;
  latency_ms: number;
}

/** Where the PO writes to the assistant from: the screen, and the item open on it (M23, LLD §33). */
export interface ChatScreen {
  name: string;
  feature_id: string | null;
}

/** One event of an assistant turn, as `POST /chat` and `/features/{id}/explanation` stream them (LLD §33). */
export type ChatEvent =
  | { event: "tool_call"; data: { id: string; tool: string; label: string } }
  | { event: "tool_result"; data: { id: string; ok: boolean; needs_confirmation: boolean; duration_ms: number } }
  | { event: "text_delta"; data: { text: string } }
  | { event: "done"; data: { conversation_id: string; text: string; cost_usd: Usd; duration_ms: number } }
  | { event: "error"; data: { conversation_id: string; reason: string } };

/** `GET /conversations/{id}`: the turns as the PO saw them, never Claude's raw blocks. */
export interface Conversation {
  id: string;
  kind: "chat" | "explanation";
  feature_id: string | null;
  title: string | null; // the PO's name for a chat (M26)
  created_at: Iso;
  turns: ConversationTurn[];
}

/** `GET /conversations`: a past chat as the drawer's history lists it (M26), latest activity first. */
export interface ConversationSummary {
  id: string;
  title: string | null;
  first_message: string;
  turns: number;
  cost_usd: Usd;
  created_at: Iso;
  updated_at: Iso;
}

export interface ConversationTurn {
  at: Iso;
  message: string;
  answer: string | null;
  failure: string | null; // why there is no answer: rounds_cap, answer_cut, refusal, api_error, internal
  steps: { label: string; ok: boolean; needs_confirmation: boolean }[];
  cost_usd: Usd;
}

