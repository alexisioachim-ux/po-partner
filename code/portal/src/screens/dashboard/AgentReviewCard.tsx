// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Qualité des agents » (M28, HLD-135): last night's review of the analyst, the prioritizer and the writer
// against the PO's rules. Each agent's average as a bar out of 5, green at or over the PO's bar and amber under
// it (the API says which), how many outputs, the arrow against the previous review, and each output under the
// bar with the rules it breaks; a story's line opens its page.
import { Link } from "react-router";

import type { AgentReview } from "../../api/types";
import { AiMark } from "../../components/Icon";
import { absoluteTime, formatUsd } from "../../lib/format";
import { REVIEWED_AGENT, scoreLine } from "../../lib/review";

const MAX_SCORE = 5;

export function AgentReviewCard({ review }: { review: AgentReview | null }) {
  return (
    <section className="stack" aria-label="Qualité des agents">
      <div className="section-head">
        <h2 className="h2">Qualité des agents</h2>
        <p className="section-sub">La revue de la nuit, par Claude, sur vos règles : une moyenne sous votre seuil passe en ambre.</p>
      </div>
      <div className="card">
        {review === null ? (
          <p className="empty">Pas encore de revue : la première a lieu la nuit qui suit une activité des agents.</p>
        ) : (
          <>
            <ul className="review">
              {review.agents.map((agent) => (
                <li key={agent.agent} className={agent.below_bar ? "below" : "above"}>
                  <div className="review-row">
                    <strong>{REVIEWED_AGENT[agent.agent] ?? agent.agent}</strong>
                    <span className="review-bar" aria-hidden="true">
                      <span style={{ width: `${Math.round((agent.average / MAX_SCORE) * 100)}%` }} />
                    </span>
                    <span className="mono">{scoreLine(agent)}</span>
                  </div>
                  {agent.flagged.map((output, index) => (
                    <p key={index} className="small muted review-flag">
                      <span className="review-flag-score">{output.score} / 5</span>
                      {output.broken_rules.length > 0 && ` · ${output.broken_rules.join(" ; ")}`} · {output.note}
                      {output.feature_id && (
                        <>
                          {" "}
                          <Link to={`/backlog/${output.feature_id}/story`}>Voir la story</Link>
                        </>
                      )}
                    </p>
                  ))}
                </li>
              ))}
            </ul>
            <p className="muted small spread">
              <span>
                Revue du {absoluteTime(review.reviewed_at)} · {formatUsd(review.cost_usd)}
              </span>
              <AiMark title="Revue de Claude, sur les règles du PO" />
            </p>
          </>
        )}
      </div>
    </section>
  );
}
