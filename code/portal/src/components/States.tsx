// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The loading and error states every screen shows, designed rather than left to defaults (plan, four states).
import { errorText } from "../lib/format";
import { Icon } from "./Icon";

export function Loading({ blocks = 3 }: { blocks?: number }) {
  return (
    <div className="stack" aria-busy="true" aria-label="Chargement">
      {Array.from({ length: blocks }, (_, index) => (
        <div key={index} className="skeleton" />
      ))}
    </div>
  );
}

export function ErrorBanner({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="banner" role="alert">
      <Icon name="alert" />
      <span style={{ flex: 1 }}>Le serveur ne répond pas pour l'instant ({errorText(error)}).</span>
      <button className="btn btn-sm" type="button" onClick={retry}>
        Réessayer
      </button>
    </div>
  );
}
