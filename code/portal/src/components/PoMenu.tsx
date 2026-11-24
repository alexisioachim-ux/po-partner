// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The PO at the foot of the navigation, their name and role; a click opens the administration menu above it.
// Administration is the next step (BRD-140 to BRD-143, RMP-002): its entries show, greyed, not yet clickable.
// Échap, a second click or a click elsewhere closes the menu.
import { useEffect, useRef, useState, type KeyboardEvent } from "react";

import type { IconName } from "../lib/icons";
import { Icon } from "./Icon";

const ADMINISTRATION: { label: string; icon: IconName }[] = [
  { label: "Règles du PO", icon: "story" },
  { label: "Canaux", icon: "inbox" },
  { label: "Réglages IA", icon: "sliders" },
];

export function PoMenu({ name }: { name: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: MouseEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", closeOutside);
    return () => document.removeEventListener("mousedown", closeOutside);
  }, [open]);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") setOpen(false);
  }

  return (
    <div className="po-menu" ref={root} onKeyDown={onKeyDown}>
      {open && (
        <div className="po-menu-list" role="menu" aria-label="Administration">
          <span className="label">Administration</span>
          {ADMINISTRATION.map((entry) => (
            <span key={entry.label} className="po-menu-item" role="menuitem" aria-disabled="true">
              <Icon name={entry.icon} />
              {entry.label}
            </span>
          ))}
        </div>
      )}
      <button
        className="po-menu-button"
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <span className="avatar">{name.slice(0, 1)}</span>
        <span className="po-menu-who">
          <strong>{name}</strong>
          <span className="small muted">Product Owner</span>
        </span>
        <Icon name="chevron" small />
      </button>
    </div>
  );
}
