// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Tableau de bord (HLD-070, BRD-160, BRD-161), in four sections: what changed since the last visit; what
// waits for a decision; what the customers say (« Points saillants », the list the analyst keeps up to date,
// its new lines marked (M29), then the themes; a chosen theme opens
// its latest feedbacks and the items it feeds); the agents' last nightly review (M28). The colours are the
// Backlog's: customer requests in blue, themes in their trend's colour, the ranking in the roadmap's navy.
import { useState } from "react";
import { Link } from "react-router";

import { useOverview, useThemes } from "../../api/queries";
import { AiMark, Icon } from "../../components/Icon";
import { ErrorBanner, Loading } from "../../components/States";
import { absoluteTime, sinceLabel } from "../../lib/format";
import { AgentReviewCard } from "./AgentReviewCard";
import { DecisionList } from "./DecisionList";
import { ThemeGrid } from "./ThemeGrid";
import { ThemePanel } from "./ThemePanel";

const HIGHLIGHTS_FIRST = 3;

export function DashboardScreen() {
  const overview = useOverview();
  const themes = useThemes();
  const [themeId, setThemeId] = useState<string | null>(null);

  if (overview.isPending) {
    return (
      <main className="main narrow">
        <Loading blocks={4} />
      </main>
    );
  }
  if (overview.isError) {
    return (
      <main className="main narrow">
        <ErrorBanner error={overview.error} retry={() => void overview.refetch()} />
      </main>
    );
  }
  const view = overview.data;
  const newTheme = themes.data?.find((theme) => Date.parse(theme.created_at) >= Date.parse(view.since));
  const chosen = themes.data?.find((theme) => theme.id === themeId) ?? null;

  return (
    <main className="main narrow">
      <div className="head">
        <div>
          <h1 className="h1">Bonjour {view.workspace.po_name}</h1>
          <p className="sub">{sinceLabel(view.since, view.since_last_visit, new Date())}</p>
        </div>
      </div>

      <div className="section-head">
        <span className="label">Ce qui a changé</span>
      </div>
      <section className="since" aria-label="Ce qui a changé">
        <div className="fig fig-feedbacks" title="L'écran Feedbacks arrive à la prochaine étape">
          <span className="v">{view.figures.new_feedbacks}</span>
          <span className="t">{view.figures.new_feedbacks > 1 ? "nouveaux feedbacks" : "nouveau feedback"}</span>
        </div>
        {newTheme ? (
          <button className="fig fig-themes" type="button" onClick={() => setThemeId(newTheme.id)}>
            <span className="v">{view.figures.new_themes}</span>
            <span className="t">
              {view.figures.new_themes > 1 ? "nouveaux motifs" : "nouveau motif"}
              <Icon name="right" small />
            </span>
          </button>
        ) : (
          <div className="fig fig-themes">
            <span className="v">{view.figures.new_themes}</span>
            <span className="t">nouveau motif</span>
          </div>
        )}
        <Link className="fig fig-ranks" to="/backlog">
          <span className="v">{view.figures.rank_changes}</span>
          <span className="t">
            {view.figures.rank_changes > 1 ? "éléments ont changé de rang" : "élément a changé de rang"}
            <Icon name="right" small />
          </span>
        </Link>
      </section>

      <DecisionList overview={view} onShowTheme={setThemeId} />

      <section className="stack" aria-label="Ce que disent les clients">
        <div className="section-head">
          <h2 className="h2">Ce que disent les clients</h2>
          <p className="section-sub">Les points saillants, rédigés par l'analyste, puis les motifs ; un motif ouvre ses feedbacks.</p>
        </div>
        <div className="card card-ai">
          <div className="spread">
            <h3 className="h3">Points saillants</h3>
            {view.highlights.updated_at && (
              <AiMark title={`Tenus à jour par l'analyste · mis à jour le ${absoluteTime(view.highlights.updated_at)}`} />
            )}
          </div>
          <Highlights items={view.highlights.items} newItems={view.highlights.new_items} />
        </div>
        <h3 className="h3">Motifs récurrents</h3>
        {themes.isPending && <Loading blocks={1} />}
        {themes.isError && <ErrorBanner error={themes.error} retry={() => void themes.refetch()} />}
        {themes.data && (
          <ThemeGrid
            themes={themes.data}
            chosen={themeId}
            onChoose={(id) => setThemeId(id === themeId ? null : id)}
          />
        )}
      </section>

      {chosen && <ThemePanel theme={chosen} onClose={() => setThemeId(null)} />}

      <AgentReviewCard review={view.agent_review} />
    </main>
  );
}

function Highlights({ items, newItems }: { items: string[]; newItems: string[] }) {
  const [all, setAll] = useState(false);
  if (items.length === 0) {
    return <p className="empty">Aucun feedback analysé pour l'instant : les points saillants arrivent avec la première analyse.</p>;
  }
  const shown = all ? items : items.slice(0, HIGHLIGHTS_FIRST);
  return (
    <>
      <ul className="hl">
        {shown.map((text) => (
          <li key={text}>
            <span className="b" />
            <span>
              {text}
              {newItems.includes(text) && <span className="chip chip-ai hl-new">Nouveau</span>}
            </span>
          </li>
        ))}
      </ul>
      {items.length > HIGHLIGHTS_FIRST && (
        <button className="linkbtn" type="button" style={{ marginTop: 8 }} onClick={() => setAll(!all)}>
          {all ? "Moins" : `Voir les ${items.length}`}
        </button>
      )}
    </>
  );
}
