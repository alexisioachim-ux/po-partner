// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Motifs récurrents (BRD-104, BRD-106): one card per theme, every card laid out the same way: the name on two
// lines at most, how many feedbacks, the weeks the trend compares drawn against one scale for all themes, then
// the trend in a word and an arrow (colour is never the only signal), bugs apart.
import type { Theme } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Sparkline } from "../../components/Sparkline";
import { plural } from "../../lib/format";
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
  const highest = Math.max(1, ...themes.flatMap((theme) => theme.weekly_counts));
  return (
    <div className="themes">
      {themes.map((theme) => {
        const trend = TREND[theme.trend];
        const weeks = theme.weekly_counts.length;
        return (
          <button
            key={theme.id}
            className={`theme trend-${theme.trend} ${theme.id === chosen ? "on" : ""}`}
            type="button"
            aria-pressed={theme.id === chosen}
            onClick={() => onChoose(theme.id)}
            title={theme.description ?? undefined}
          >
            <span className="theme-name">{theme.name}</span>
            <span className="theme-count">{plural(theme.feedbacks, "feedback")}</span>
            <Sparkline counts={theme.weekly_counts} highest={highest} trend={theme.trend} />
            {weeks > 1 && (
              <span className="theme-weeks">
                <span>il y a {weeks - 1} sem.</span>
                <span>cette sem.</span>
              </span>
            )}
            <span className="chips">
              <span className={`chip ${trend.chip}`}>
                <Icon name={trend.icon} small />
                {trend.label}
              </span>
              {theme.bug_features > 0 && <span className="chip chip-bug">{plural(theme.bug_features, "bug")}</span>}
            </span>
          </button>
        );
      })}
    </div>
  );
}
