// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Qualité des agents » (M28, HLD-135): last night's review of the analyst, the prioritizer and the writer
// against the PO's rules, one card each on one line, all the same height. Each card: the average out of 5 and
// the arrow against the previous review, a bar, how many outputs; green at or over the PO's bar and amber under
// it (the API says which); the outputs under the bar counted, the first one's rules and sentence cut to three
// lines (in full on hover), a story's line opening its page.
import { Link } from "react-router";

import type { AgentReview, AgentScore } from "../../api/types";
import { AiMark } from "../../components/Icon";
import { absoluteTime, formatUsd, plural } from "../../lib/format";
import { REVIEWED_AGENT, averageText, reviewTrend } from "../../lib/review";

const MAX_SCORE = 5;

export function AgentReviewCard({ review }: { review: AgentReview | null }) {
  return (
    <section className="stack" aria-label="Qualité des agents">
      <div className="section-head">
        <h2 className="h2">Qualité des agents</h2>
        <p className="section-sub">La revue de la nuit, par Claude, sur vos règles : une moyenne sous votre seuil passe en ambre.</p>
      </div>
      {review === null ? (
        <div className="card">
          <p className="empty">Pas encore de revue : la première a lieu la nuit qui suit une activité des agents.</p>
        </div>
      ) : (
        <>
          <div className="agents">
            {review.agents.map((agent) => (
              <AgentCard key={agent.agent} agent={agent} />
            ))}
          </div>
          <p className="muted small spread">
            <span>
              Revue du {absoluteTime(review.reviewed_at)} · {formatUsd(review.cost_usd)}
            </span>
            <AiMark title="Revue de Claude, sur les règles du PO" />
          </p>
        </>
      )}
    </section>
  );
}

function AgentCard({ agent }: { agent: AgentScore }) {
  const trend = reviewTrend(agent.average, agent.previous_average);
  const [first] = agent.flagged;
  const firstText = first
    ? `${first.score} / 5${first.broken_rules.length > 0 ? ` · ${first.broken_rules.join(" ; ")}` : ""} · ${first.note}`
    : "";
  return (
    <div className={`agent-card ${agent.below_bar ? "below" : "above"}`}>
      <span className="label">{REVIEWED_AGENT[agent.agent] ?? agent.agent}</span>
      <span className="agent-score">
        <span className="v">{averageText(agent.average)}</span> / 5
        {trend && <span className="agent-trend">{trend}</span>}
      </span>
      <span className="review-bar" aria-hidden="true">
        <span style={{ width: `${Math.round((agent.average / MAX_SCORE) * 100)}%` }} />
      </span>
      <span className="small muted">sur {plural(agent.count, "sortie")}</span>
      {first && (
        <div className="agent-flag" title={firstText}>
          <span className="review-flag-score">
            {plural(agent.flagged.length, "sortie sous le seuil", "sorties sous le seuil")}
          </span>
          <p className="small muted clamp-3">{firstText}</p>
          {first.feature_id && <Link to={`/backlog/${first.feature_id}/story`}>Voir la story</Link>}
        </div>
      )}
    </div>
  );
}
