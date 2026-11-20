// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « + Élément de roadmap » (BRD-162): the PO adds a feature of the plan with its points on the effort scale
// and the sprint it is planned into, or none (BRD-169). Never estimated: the roadmap stays
// outside the AI (HLD-125). Bugs are customer requests, never roadmap items (BRD §1.4).
import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, api } from "../../api/client";
import { useRefreshAll } from "../../api/queries";
import type { RoadmapItemInput, Scales, SprintChoice } from "../../api/types";
import { useToast } from "../../components/Toast";
import { sprintLabel, sprintName } from "../../lib/sprint";

const EMPTY: RoadmapItemInput = { title: "", description: "", effort: null, target_sprint: null };
const DUPLICATE = 409;

export function RoadmapItemForm({
  scales,
  sprints,
  onDone,
}: {
  scales: Scales;
  sprints: SprintChoice[];
  onDone: () => void;
}) {
  const [item, setItem] = useState<RoadmapItemInput>(EMPTY);
  const toast = useToast();
  const refresh = useRefreshAll();
  const add = useMutation({
    mutationFn: api.addRoadmapItem,
    onSuccess: (feature) => {
      toast(`« ${feature.title} » ajouté à la roadmap · ${feature.target_sprint ? sprintName(feature.target_sprint) : "non planifié"}`);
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
  const ready = item.title.trim();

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
        Sprint
        <select
          value={item.target_sprint ?? ""}
          onChange={(event) => setItem({ ...item, target_sprint: event.target.value ? Number(event.target.value) : null })}
        >
          <option value="">Non planifié</option>
          {sprints.map((sprint) => (
            <option key={sprint.number} value={sprint.number}>
              {sprintLabel(sprint)}
            </option>
          ))}
        </select>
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
