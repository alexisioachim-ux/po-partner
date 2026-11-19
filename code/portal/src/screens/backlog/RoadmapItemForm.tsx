// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « + Élément de roadmap » (BRD-162): the PO adds an item of the plan with its target; the next
// prioritisation estimates it like any other.
import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, api } from "../../api/client";
import { useRefreshAll } from "../../api/queries";
import type { RoadmapItemInput } from "../../api/types";
import { useToast } from "../../components/Toast";

const EMPTY: RoadmapItemInput = { kind: "feature", title: "", description: "", roadmap_target: "", roadmap_committed: false };
const DUPLICATE = 409;

export function RoadmapItemForm({ onDone }: { onDone: () => void }) {
  const [item, setItem] = useState<RoadmapItemInput>(EMPTY);
  const toast = useToast();
  const refresh = useRefreshAll();
  const add = useMutation({
    mutationFn: api.addRoadmapItem,
    onSuccess: (feature) => {
      toast(`« ${feature.title} » ajouté à la roadmap · estimé à la prochaine priorisation`);
      void refresh();
      onDone();
    },
    onError: (error) =>
      toast(
        error instanceof ApiError && error.status === DUPLICATE
          ? "Un élément de ce type porte déjà ce titre."
          : `Ajout refusé : ${error instanceof Error ? error.message : String(error)}`,
      ),
  });
  const ready = item.title.trim() && item.roadmap_target.trim();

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
        Type
        <select value={item.kind} onChange={(event) => setItem({ ...item, kind: event.target.value as RoadmapItemInput["kind"] })}>
          <option value="feature">Fonctionnalité</option>
          <option value="bug">Bug</option>
        </select>
      </label>
      <label className="field">
        Cible
        <input
          value={item.roadmap_target}
          placeholder="Sprint 13, T1 2027…"
          onChange={(event) => setItem({ ...item, roadmap_target: event.target.value })}
          required
        />
      </label>
      <label className="row small">
        <input
          type="checkbox"
          checked={item.roadmap_committed}
          onChange={(event) => setItem({ ...item, roadmap_committed: event.target.checked })}
        />
        Engagé auprès des squads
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
