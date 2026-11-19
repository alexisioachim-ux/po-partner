// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Motifs récurrents (BRD-104, BRD-106): name, count, the weeks the trend compares, the trend in a word
// and an arrow (colour is never the only signal), bugs apart.
import type { Theme } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Sparkline } from "../../components/Sparkline";
import { TREND } from "../../lib/labels";

export function ThemeGrid({
  themes,
  chosen,
  onChoose,
}: {
  themes: Theme[];
  chosen: string | null;
  onChoose: (id: string) => void;
}) {
  if (themes.length === 0) {
    return <p className="empty">Aucun motif pour l'instant : ils apparaissent avec les premiers feedbacks analysés.</p>;
  }
  return (
    <div className="themes">
      {themes.map((theme) => {
        const trend = TREND[theme.trend];
        return (
          <button
            key={theme.id}
            className={`theme ${theme.id === chosen ? "on" : ""}`}
            type="button"
            aria-pressed={theme.id === chosen}
            onClick={() => onChoose(theme.id)}
            title={theme.description ?? undefined}
          >
            <span className="t">
              <span>{theme.name}</span>
              <span className="num">{theme.feedbacks}</span>
            </span>
            <Sparkline counts={theme.weekly_counts} />
            <span className="chips">
              <span className={`chip ${trend.chip}`}>
                <Icon name={trend.icon} small />
                {trend.label}
              </span>
              {theme.bug_features > 0 && <span className="chip chip-bug">bugs</span>}
            </span>
          </button>
        );
      })}
    </div>
  );
}
