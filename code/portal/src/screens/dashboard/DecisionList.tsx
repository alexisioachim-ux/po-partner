// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « À décider » (BRD-161): the cards the API computes from stored data, each worded here in French
// with its one action. A card goes when its cause goes; the list is short by design (principle 7).
// Each card carries a tag and a colour of the Backlog's: an arbitrage or a carry-over in amber, a new theme
// in the « nouveau » violet, a wait for the AI in blue, a failure in red.
import { useNavigate } from "react-router";

import { useAnalyseNow, usePrioritiseNow } from "../../api/commands";
import type { DecisionCard, Overview } from "../../api/types";
import { Icon } from "../../components/Icon";
import { plural } from "../../lib/format";
import type { IconName } from "../../lib/icons";

const OTHER_THEMES_NAMED = 3;

type Action = { label: string; busyLabel?: string; run: () => void; busy?: boolean };
type Tone = "decide" | "new" | "ai" | "bad";
type Wording = { tag: string; title: string; text: string; icon: IconName; tone: Tone; action?: Action };

export function DecisionList({ overview, onShowTheme }: { overview: Overview; onShowTheme: (id: string) => void }) {
  const navigate = useNavigate();
  const analyse = useAnalyseNow();
  const prioritise = usePrioritiseNow();
  const toBacklog = () => navigate("/backlog");

  function word(card: DecisionCard): Wording {
    switch (card.kind) {
      case "scheduler_failing":
        return {
          tag: "Planificateur",
          title: card.count ? "Le dernier passage du planificateur a échoué" : "Le planificateur ne passe plus",
          text: card.details[0] ?? "Aucun passage récent : les nouveaux feedbacks attendent.",
          icon: "alert",
          tone: "bad",
          action: { label: "Analyser maintenant", busyLabel: "Analyse en cours…", run: () => analyse.mutate(), busy: analyse.isPending },
        };
      case "trade_off":
        return {
          tag: "Arbitrage",
          title: card.count > 1 ? `${card.count} arbitrages entre retours clients` : "Un arbitrage entre retours clients",
          text: card.details[0] ?? "",
          icon: "scale",
          tone: "decide",
          action: { label: "Arbitrer dans le backlog", run: toBacklog },
        };
      case "carried_over":
        return {
          tag: "Report",
          title: card.count > 1 ? `${card.count} éléments reportés au sprint en cours` : "Un élément reporté au sprint en cours",
          text: "Non livrés quand leur sprint s'est terminé : à garder dans ce sprint ou à replanifier.",
          icon: "alert",
          tone: "decide",
          action: { label: "Ouvrir le sprint en cours", run: toBacklog },
        };
      case "new_theme": {
        const others = card.details.slice(1);
        const shown = others.slice(0, OTHER_THEMES_NAMED).join(", ");
        return {
          tag: card.count > 1 ? "Nouveaux motifs" : "Nouveau motif",
          title: card.count > 1 ? `${card.count} nouveaux motifs` : `Nouveau motif : ${card.subject ?? ""}`,
          text:
            card.count > 1
              ? `Le plus cité : ${card.subject}. Aussi : ${shown}${others.length > OTHER_THEMES_NAMED ? "…" : "."}`
              : `Apparu depuis ${overview.since_last_visit ? "votre dernière visite" : "lundi"}.`,
          icon: "spark",
          tone: "new",
          action: { label: "Voir le motif", run: () => card.subject_id && onShowTheme(card.subject_id) },
        };
      }
      case "feedbacks_waiting":
        return {
          tag: "À analyser",
          title: `${plural(card.count, "feedback attend", "feedbacks attendent")} l'analyse`,
          text: `Sinon au prochain passage du planificateur, toutes les ${overview.scheduler.interval_seconds} s.`,
          icon: "play",
          tone: "ai",
          action: { label: "Analyser maintenant", busyLabel: "Analyse en cours…", run: () => analyse.mutate(), busy: analyse.isPending },
        };
      case "items_not_estimated":
        return {
          tag: "À estimer",
          title: `${plural(card.count, "élément attend", "éléments attendent")} son estimation`,
          text: "Sinon estimés aux prochains passages du planificateur.",
          icon: "play",
          tone: "ai",
          action: {
            label: "Prioriser maintenant",
            busyLabel: "Priorisation en cours…",
            run: () => prioritise.mutate(),
            busy: prioritise.isPending,
          },
        };
      case "feedbacks_failed":
        return {
          tag: "Échec d'analyse",
          title: `${plural(card.count, "feedback n'a", "feedbacks n'ont")} pas pu être analysé${card.count > 1 ? "s" : ""}`,
          text: "Ils restent visibles, non analysés, avec leur lien vers l'original.",
          icon: "alert",
          tone: "bad",
        };
    }
  }

  return (
    <section className="stack" aria-label="À décider">
      <div className="section-head">
        <h2 className="h2">À décider · {overview.to_decide.length}</h2>
        <p className="section-sub">Une action par carte ; une carte part quand sa cause disparaît.</p>
      </div>
      {overview.to_decide.length === 0 && <p className="empty">Rien à décider pour l'instant.</p>}
      {overview.to_decide.map((card) => {
        const wording = word(card);
        return (
          <div className={`dc tone-${wording.tone}`} key={`${card.kind}-${card.subject_id ?? ""}`}>
            <span className="ic">
              <Icon name={wording.icon} />
            </span>
            <span className="tx">
              <span className="dc-tag">{wording.tag}</span>
              <strong>{wording.title}</strong>
              <span>{wording.text}</span>
            </span>
            {wording.action && (
              <button
                className={`btn btn-dark ${wording.action.busy ? "busy" : ""}`}
                type="button"
                onClick={wording.action.run}
                disabled={wording.action.busy}
              >
                {wording.action.busy ? wording.action.busyLabel : wording.action.label}
              </button>
            )}
          </div>
        );
      })}
    </section>
  );
}
