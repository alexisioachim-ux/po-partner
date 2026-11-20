// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Roadmap target quarters (BRD-162): stored as `2027-Q1`, shown « T1 2027 ». Which quarters the picker
// offers comes from the API (`quarters`: this quarter and the next, as many as the PO's setting says).

const STORED = /^(\d{4})-Q([1-4])$/;

/** « T1 2027 » for `2027-Q1`; any other text as it is. */
export function quarterLabel(target: string | null): string {
  if (!target) return "?";
  const match = STORED.exec(target);
  return match ? `T${match[2]} ${match[1]}` : target;
}

/** The quarters to pick from, with the item's own target kept when it is no longer offered. */
export function pickerQuarters(offered: string[], current: string | null): string[] {
  return current && !offered.includes(current) ? [current, ...offered] : offered;
}
