// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// A chosen theme (BRD-109): who raises it, the items it feeds (→ Backlog), its latest feedbacks as derived
// data only, each with its link to the original in its source (BRD-108, BRD-207).
import { Link } from "react-router";

import { useThemeFeedbacks } from "../../api/queries";
import type { Theme } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ErrorBanner, Loading } from "../../components/States";
import { absoluteTime, relativeTime } from "../../lib/format";
import { CHANNEL, REQUEST_KIND, SENTIMENT } from "../../lib/labels";

const SEGMENTS_NAMED = 3;

export function ThemePanel({ theme, onClose }: { theme: Theme; onClose: () => void }) {
  const feedbacks = useThemeFeedbacks(theme.id);
  const segments = Object.entries(theme.segments)
    .filter(([segment]) => segment !== "unknown")
    .sort((a, b) => b[1] - a[1])
    .slice(0, SEGMENTS_NAMED)
    .map(([segment]) => segment)
    .join(", ");
  const now = new Date();

  return (
    <section className="card" aria-label={`Motif ${theme.name}`}>
      <div className="spread">
        <div>
          <span className="label">{segments || "Segments non renseignés"}</span>
          <h2 className="h2" style={{ fontSize: 17, marginTop: 2 }}>
            {theme.name} · {theme.recent_feedbacks} sur {theme.weekly_counts.length} semaines
          </h2>
        </div>
        <span className="row">
          {theme.features.map((feature) => (
            <Link key={feature.id} className="btn btn-sm" to={`/backlog/${feature.id}`}>
              {feature.title}
              {feature.rank !== null ? ` · rang ${feature.rank}` : ""} →
            </Link>
          ))}
          <button className="btn btn-sm icon-btn" type="button" onClick={onClose} aria-label="Fermer le motif">
            <Icon name="close" small />
          </button>
        </span>
      </div>
      {feedbacks.isPending && <Loading blocks={1} />}
      {feedbacks.isError && <ErrorBanner error={feedbacks.error} retry={() => void feedbacks.refetch()} />}
      {feedbacks.data?.map((feedback) => {
        const channel = CHANNEL[feedback.source] ?? { label: feedback.source, source: feedback.source, icon: "comment" as const, chip: "" };
        const sentiment = feedback.sentiment ? SENTIMENT[feedback.sentiment] : null;
        return (
          <div className="fbrow" key={feedback.id}>
            <span className="ch">
              <Icon name={channel.icon} />
            </span>
            <span style={{ display: "block", flex: 1, minWidth: 0 }}>
              <span className="meta">
                <span>{channel.label}</span>
                <span aria-hidden="true">·</span>
                <span title={absoluteTime(feedback.written_at)}>{relativeTime(feedback.written_at, now)}</span>
                <span aria-hidden="true">·</span>
                <span>
                  {feedback.tier ?? "offre ?"} · {feedback.segment ?? "rôle ?"}
                </span>
                {sentiment && (
                  <>
                    <span aria-hidden="true">·</span>
                    <span className={sentiment.className}>{sentiment.label}</span>
                  </>
                )}
                {feedback.link && (
                  <a href={feedback.link} target="_blank" rel="noreferrer" style={{ marginLeft: "auto" }}>
                    Ouvrir dans {channel.source}
                  </a>
                )}
              </span>
              <span className="sum">{feedback.summary ?? "Pas encore analysé."}</span>
              <span className="chips">
                {feedback.requests.map((request) => {
                  const kind = REQUEST_KIND[request.kind] ?? REQUEST_KIND.other;
                  return (
                    <span key={`${request.kind}-${request.title}`} className={`chip ${kind.chip}`}>
                      {kind.label} · {request.title}
                    </span>
                  );
                })}
              </span>
            </span>
          </div>
        );
      })}
    </section>
  );
}
