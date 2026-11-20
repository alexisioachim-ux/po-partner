// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « + Élément de roadmap » (BRD-162): the PO adds a feature of the plan with its target, whether it is
// committed to the next sprint, and its points on the effort scale. Never estimated: the roadmap stays
// outside the AI (HLD-125). Bugs are customer requests, never roadmap items (BRD §1.4).
import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, api } from "../../api/client";
import { useRefreshAll } from "../../api/queries";
import type { RoadmapItemInput, Scales } from "../../api/types";
import { useToast } from "../../components/Toast";
import { quarterLabel } from "../../lib/quarters";

const EMPTY: RoadmapItemInput = { title: "", description: "", roadmap_target: "", roadmap_committed: false, effort: null };
const DUPLICATE = 409;

export function RoadmapItemForm({
  scales,
  quarters,
  onDone,
}: {
  scales: Scales;
  quarters: string[];
  onDone: () => void;
}) {
  const [item, setItem] = useState<RoadmapItemInput>(EMPTY);
  const toast = useToast();
  const refresh = useRefreshAll();
  const add = useMutation({
    mutationFn: api.addRoadmapItem,
    onSuccess: (feature) => {
      toast(`« ${feature.title} » ajouté à la roadmap · ${feature.roadmap_committed ? "dans le prochain sprint" : "prévu"}`);
      void refresh();
      onDone();
    },
    onError: (error) =>
      toast(
        error instanceof ApiError && error.status === DUPLICATE
          ? "Une fonctionnalité porte déjà ce titre."
          : `Ajout refusé : ${error instanceof Error ? error.message : String(error)}`,
      ),
  });
  const ready = item.title.trim() && item.roadmap_target;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (ready) add.mutate(item);
  }

  return (
    <form className="card form" onSubmit={submit} aria-label="Nouvel élément de roadmap">
      <label className="field wide">
        Titre
        <input value={item.title} onChange={(event) => setItem({ ...item, title: event.target.value })} required autoFocus />
      </label>
      <label className="field wide">
        Description
        <textarea
          rows={2}
          value={item.description}
          onChange={(event) => setItem({ ...item, description: event.target.value })}
        />
      </label>
      <label className="field">
        Points
        <select
          value={item.effort ?? ""}
          onChange={(event) => setItem({ ...item, effort: event.target.value ? Number(event.target.value) : null })}
        >
          <option value="">à donner plus tard</option>
          {scales.effort.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        Trimestre cible
        <select
          value={item.roadmap_target}
          onChange={(event) => setItem({ ...item, roadmap_target: event.target.value })}
          required
        >
          <option value="">à choisir</option>
          {quarters.map((quarter) => (
            <option key={quarter} value={quarter}>
              {quarterLabel(quarter)}
            </option>
          ))}
        </select>
      </label>
      <label className="row small">
        <input
          type="checkbox"
          checked={item.roadmap_committed}
          onChange={(event) => setItem({ ...item, roadmap_committed: event.target.checked })}
        />
        Engagé · dans le prochain sprint
      </label>
      <span className="row">
        <button className="btn btn-dark" type="submit" disabled={!ready || add.isPending}>
          {add.isPending ? "Ajout…" : "Ajouter"}
        </button>
        <button className="btn" type="button" onClick={onDone}>
          Annuler
        </button>
      </span>
    </form>
  );
}
