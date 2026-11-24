// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Pourquoi ? », level b (BRD-115, HLD-038; M23): the assistant compares the item with its neighbours and says
// where the evidence is thin. « Approfondir avec l'assistant » streams it into the card, step lines first;
// once answered it is kept on the item with its date (HLD-133) and the panel reads it back, as the mockup
// shows. It never changes a score (HLD-115). A toast gives the time and cost, or why there is no answer.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { assistantApi } from "../../api/assistant";
import { ApiError } from "../../api/client";
import { keys } from "../../api/queries";
import type { FeatureDetail } from "../../api/types";
import { AssistantLines } from "../../components/AssistantLines";
import { Icon } from "../../components/Icon";
import { Markdown } from "../../components/Markdown";
import { useToast } from "../../components/Toast";
import { CONNECTION_LOST, applyEvent, emptyThread, failureText, type Thread } from "../../lib/conversation";
import { absoluteTime, formatSeconds, formatUsd, relativeTime } from "../../lib/format";

const KEPT = "gardée avec l'élément · ne change aucun score";

export function ExplanationCard({ featureId, detail }: { featureId: string; detail: FeatureDetail | null }) {
  const toast = useToast();
  const client = useQueryClient();
  const [run, setRun] = useState<Thread | null>(null);
  const busy = run !== null;

  async function deepen() {
    setRun(emptyThread());
    let ended = false;
    try {
      await assistantApi.explain(featureId, (event) => {
        setRun((current) => (current ? applyEvent(current, event) : current));
        if (event.event === "done") {
          ended = true;
          const { duration_ms, cost_usd } = event.data;
          toast(`Explication gardée avec l'élément · ${formatSeconds(duration_ms)} · ${formatUsd(cost_usd)}`);
        }
        if (event.event === "error") {
          ended = true;
          toast(failureText(event.data.reason));
        }
      });
      if (!ended) toast(CONNECTION_LOST);
    } catch (error) {
      toast(error instanceof ApiError && error.status === 404 ? "Cet élément n'existe plus." : CONNECTION_LOST);
    } finally {
      setRun(null);
      void client.invalidateQueries({ queryKey: keys.feature(featureId) });
    }
  }

  const stored = detail?.explanation ?? null;
  return (
    <div className="stack">
      {(busy || stored) && (
        <div className="deep">
          <div className="spread" style={{ alignItems: "baseline" }}>
            <span className="label" style={{ color: "var(--accent-ink)" }}>
              Explication de l'assistant
            </span>
            {busy ? (
              <span className="small muted">en cours…</span>
            ) : (
              detail?.explained_at && (
                <span className="small muted" title={`${absoluteTime(detail.explained_at)} · ${KEPT}`}>
                  {relativeTime(detail.explained_at, new Date())}
                </span>
              )
            )}
          </div>
          {run ? <AssistantLines lines={run.lines} busy /> : stored && <Markdown text={stored} />}
        </div>
      )}
      <div className="row" style={{ gap: 10 }}>
        <button className="btn btn-sm btn-ai busy" type="button" onClick={() => void deepen()} disabled={busy}>
          <Icon name="spark" small />
          {busy ? "L'assistant rédige…" : stored ? "Approfondir à nouveau" : "Approfondir avec l'assistant"}
        </button>
        <span className="small muted">Compare l'élément avec ses voisins. Gardée avec l'élément ; ne change aucun score.</span>
      </div>
    </div>
  );
}
