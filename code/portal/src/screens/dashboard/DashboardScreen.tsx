// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Tableau de bord (HLD-070, BRD-160, BRD-161): what changed since the last visit, what waits for a
// decision, the week's highlights, the themes; a chosen theme opens its latest feedbacks and the items it feeds.
import { useState } from "react";
import { Link } from "react-router";

import { useOverview, useThemes } from "../../api/queries";
import { AiMark, Icon } from "../../components/Icon";
import { ErrorBanner, Loading } from "../../components/States";
import { absoluteTime, formatUsd, plural, sinceLabel } from "../../lib/format";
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

      <section className="since" aria-label="Depuis votre dernière visite">
        <div className="fig" title="L'écran Feedbacks arrive à la prochaine étape">
          <span className="v">{view.figures.new_feedbacks}</span>
          <span className="t">{view.figures.new_feedbacks > 1 ? "nouveaux feedbacks" : "nouveau feedback"}</span>
        </div>
        {newTheme ? (
          <button className="fig" type="button" onClick={() => setThemeId(newTheme.id)}>
            <span className="v">{view.figures.new_themes}</span>
            <span className="t">
              {view.figures.new_themes > 1 ? "nouveaux motifs" : "nouveau motif"}
              <Icon name="right" small />
            </span>
          </button>
        ) : (
          <div className="fig">
            <span className="v">{view.figures.new_themes}</span>
            <span className="t">nouveau motif</span>
          </div>
        )}
        <Link className="fig" to="/backlog">
          <span className="v">{view.figures.rank_changes}</span>
          <span className="t">
            {view.figures.rank_changes > 1 ? "éléments ont changé de rang" : "élément a changé de rang"}
            <Icon name="right" small />
          </span>
        </Link>
      </section>

      <DecisionList overview={view} onShowTheme={setThemeId} />

      <section className="card">
        <div className="spread">
          <h2 className="h2">Points saillants</h2>
          {view.highlights.latest_at && (
            <AiMark
              title={`Rédigés par l'analyste · ${plural(view.highlights.calls, "analyse")} · ${plural(
                view.highlights.feedbacks,
                "feedback",
              )} · ${formatUsd(view.highlights.cost_usd)} · dernière le ${absoluteTime(view.highlights.latest_at)}`}
            />
          )}
        </div>
        <Highlights items={view.highlights.items} />
      </section>

      <section className="stack" aria-label="Motifs récurrents">
        <div className="head">
          <h2 className="h2">Motifs récurrents</h2>
          <span className="muted small">Un motif ouvre ses feedbacks</span>
        </div>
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
    </main>
  );
}

function Highlights({ items }: { items: string[] }) {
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
            <span>{text}</span>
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
