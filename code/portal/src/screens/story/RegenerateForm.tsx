// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Régénérer avec une consigne » (BRD-124): free text, or one of the PO's quick instructions (a setting).
// A new version is written from the latest one and the previous ones are kept; disabled while writing.
import { useState, type FormEvent } from "react";

import { Icon } from "../../components/Icon";

export const INSTRUCTION_INPUT_ID = "story-instruction";

export function RegenerateForm({
  quickInstructions,
  writing,
  onWrite,
}: {
  quickInstructions: string[];
  writing: boolean;
  onWrite: (instruction: string | null) => void;
}) {
  const [instruction, setInstruction] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    onWrite(instruction.trim() || null);
  }

  return (
    <form className="card stack" style={{ gap: 10 }} onSubmit={submit}>
      <h2 className="h2">Régénérer avec une consigne</h2>
      <label className="muted small" htmlFor={INSTRUCTION_INPUT_ID}>
        Appliquée en priorité, elle crée une nouvelle version et garde la précédente. 10 à 20 secondes.
      </label>
      <div className="row">
        <input
          id={INSTRUCTION_INPUT_ID}
          className="story-input"
          type="text"
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          placeholder="Ex. : mobile seulement, sans dépendances"
          disabled={writing}
        />
        <button className={`btn btn-ai${writing ? " busy" : ""}`} type="submit" disabled={writing}>
          <Icon name="spark" />
          {writing ? "Rédaction en cours…" : "Régénérer"}
        </button>
      </div>
      {quickInstructions.length > 0 && (
        <div className="row">
          <span className="muted small">Consignes rapides :</span>
          {quickInstructions.map((quick) => (
            <button key={quick} className="btn btn-sm" type="button" onClick={() => setInstruction(quick)} disabled={writing}>
              {quick}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}
