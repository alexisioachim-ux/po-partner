// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The time of the PO's last visit, kept by the browser: one PO, no account (plan open point 19).
// `localStorage` keeps when the portal was last seen, refreshed while it is open; a visit reads it once
// and keeps it in `sessionStorage`, so a reload during the visit shows the same « depuis votre dernière visite ».
// Storage may be missing or refuse access (private window): then there is no last visit, and the API
// counts from Monday.

export const LAST_SEEN_KEY = "po-partner.last-seen";
export const VISIT_SINCE_KEY = "po-partner.visit-since";
const NO_LAST_VISIT = "";

type Store = Pick<Storage, "getItem" | "setItem">;

/** The reference time of this visit: the end of the previous one, or null for a first visit. */
export function visitSince(local: Store | null, session: Store | null): string | null {
  try {
    const kept = session?.getItem(VISIT_SINCE_KEY);
    if (kept !== null && kept !== undefined) return kept === NO_LAST_VISIT ? null : kept;
    const lastSeen = local?.getItem(LAST_SEEN_KEY) ?? null;
    session?.setItem(VISIT_SINCE_KEY, lastSeen ?? NO_LAST_VISIT);
    return lastSeen;
  } catch {
    return null;
  }
}

/** Record that the portal is being seen now; the next visit counts from here. */
export function markSeen(local: Store | null, now: Date): void {
  try {
    local?.setItem(LAST_SEEN_KEY, now.toISOString());
  } catch {
    // storage refused: the next visit counts from Monday
  }
}
