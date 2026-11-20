// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « À décider » (BRD-161): the cards the API computes from stored data, each worded here in French
// with its one action. A card goes when its cause goes; the list is short by design (principle 7).
import { useNavigate } from "react-router";

import { useAnalyseNow, usePrioritiseNow } from "../../api/commands";
import type { DecisionCard, Overview } from "../../api/types";
import { Icon } from "../../components/Icon";
import { plural } from "../../lib/format";
import type { IconName } from "../../lib/icons";

const OTHER_THEMES_NAMED = 3;

type Action = { label: string; busyLabel?: string; run: () => void; busy?: boolean };
type Wording = { title: string; text: string; icon: IconName; tone?: "warn" | "bad"; action?: Action };

export function DecisionList({ overview, onShowTheme }: { overview: Overview; onShowTheme: (id: string) => void }) {
  const navigate = useNavigate();
  const analyse = useAnalyseNow();
  const prioritise = usePrioritiseNow();
  const toBacklog = () => navigate("/backlog");

  function word(card: DecisionCard): Wording {
    switch (card.kind) {
      case "scheduler_failing":
        return {
          title: card.count ? "Le dernier passage du planificateur a échoué" : "Le planificateur ne passe plus",
          text: card.details[0] ?? "Aucun passage récent : les nouveaux feedbacks attendent.",
          icon: "alert",
          tone: "bad",
          action: { label: "Analyser maintenant", busyLabel: "Analyse en cours…", run: () => analyse.mutate(), busy: analyse.isPending },
        };
      case "trade_off":
        return {
          title: card.count > 1 ? `${card.count} arbitrages entre retours clients` : "Un arbitrage entre retours clients",
          text: card.details[0] ?? "",
          icon: "scale",
          tone: "warn",
          action: { label: "Arbitrer dans le backlog", run: toBacklog },
        };
      case "carried_over":
        return {
          title: card.count > 1 ? `${card.count} éléments reportés au sprint en cours` : "Un élément reporté au sprint en cours",
          text: "Non livrés quand leur sprint s'est terminé : à garder dans ce sprint ou à replanifier.",
          icon: "alert",
          tone: "warn",
          action: { label: "Ouvrir le sprint en cours", run: toBacklog },
        };
      case "new_theme": {
        const others = card.details.slice(1);
        const shown = others.slice(0, OTHER_THEMES_NAMED).join(", ");
        return {
          title: card.count > 1 ? `${card.count} nouveaux motifs` : `Nouveau motif : ${card.subject ?? ""}`,
          text:
            card.count > 1
              ? `Le plus cité : ${card.subject}. Aussi : ${shown}${others.length > OTHER_THEMES_NAMED ? "…" : "."}`
              : `Apparu depuis ${overview.since_last_visit ? "votre dernière visite" : "lundi"}.`,
          icon: "spark",
          action: { label: "Voir le motif", run: () => card.subject_id && onShowTheme(card.subject_id) },
        };
      }
      case "feedbacks_waiting":
        return {
          title: `${plural(card.count, "feedback attend", "feedbacks attendent")} l'analyse`,
          text: `Sinon au prochain passage du planificateur, toutes les ${overview.scheduler.interval_seconds} s.`,
          icon: "play",
          action: { label: "Analyser maintenant", busyLabel: "Analyse en cours…", run: () => analyse.mutate(), busy: analyse.isPending },
        };
      case "items_not_estimated":
        return {
          title: `${plural(card.count, "élément attend", "éléments attendent")} son estimation`,
          text: "Sinon estimés au prochain passage, dix au plus à la fois.",
          icon: "play",
          action: {
            label: "Prioriser maintenant",
            busyLabel: "Priorisation en cours…",
            run: () => prioritise.mutate(),
            busy: prioritise.isPending,
          },
        };
      case "feedbacks_failed":
        return {
          title: `${plural(card.count, "feedback n'a", "feedbacks n'ont")} pas pu être analysé${card.count > 1 ? "s" : ""}`,
          text: "Ils restent visibles, non analysés, avec leur lien vers l'original.",
          icon: "alert",
        };
    }
  }

  return (
    <section className="stack" aria-label="À décider">
      <h2 className="h2">À décider · {overview.to_decide.length}</h2>
      {overview.to_decide.length === 0 && <p className="empty">Rien à décider pour l'instant.</p>}
      {overview.to_decide.map((card) => {
        const wording = word(card);
        return (
          <div className="dc" key={`${card.kind}-${card.subject_id ?? ""}`}>
            <span className={`ic ${wording.tone ?? ""}`}>
              <Icon name={wording.icon} />
            </span>
            <span className="tx">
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
