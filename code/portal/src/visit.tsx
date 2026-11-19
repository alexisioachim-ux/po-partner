// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The reference time of this visit, shared by every screen: « depuis votre dernière visite ».
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import { markSeen, visitSince } from "./lib/lastVisit";

const SEEN_EVERY_MS = 30_000;
const VisitContext = createContext<string | null>(null);

function storage(kind: "localStorage" | "sessionStorage"): Storage | null {
  try {
    return window[kind];
  } catch {
    return null;
  }
}

export function VisitProvider({ children }: { children: ReactNode }) {
  const [since] = useState(() => visitSince(storage("localStorage"), storage("sessionStorage")));
  useEffect(() => {
    const seen = () => markSeen(storage("localStorage"), new Date());
    seen();
    const timer = window.setInterval(seen, SEEN_EVERY_MS);
    window.addEventListener("pagehide", seen);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("pagehide", seen);
    };
  }, []);
  return <VisitContext.Provider value={since}>{children}</VisitContext.Provider>;
}

/** The end of the PO's previous visit, or null for a first visit (the API then counts from Monday). */
export function useSince(): string | null {
  return useContext(VisitContext);
}
