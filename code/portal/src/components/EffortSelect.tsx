// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.

/**
 * Points picked from the effort scale: the one select of the item panel and of the roadmap form. Without
 * `emptyLabel`, « ? » stands for a missing value until one is picked; with it, no value stays a choice.
 * The panel's look by default; in a form, the form's own field style.
 */
export function EffortSelect({
  value,
  scale,
  onChange,
  emptyLabel,
  label,
  inForm = false,
  autoFocus = false,
}: {
  value: number | null | undefined;
  scale: number[];
  onChange: (points: number | null) => void;
  emptyLabel?: string;
  label?: string;
  inForm?: boolean;
  autoFocus?: boolean;
}) {
  const missing = value === null || value === undefined;
  return (
    <select
      className={inForm ? undefined : "valin valin-points"}
      value={value ?? ""}
      onChange={(event) => onChange(event.target.value ? Number(event.target.value) : null)}
      aria-label={label}
      autoFocus={autoFocus}
    >
      {(emptyLabel !== undefined || missing) && <option value="">{emptyLabel ?? "?"}</option>}
      {scale.map((points) => (
        <option key={points} value={points}>
          {points}
        </option>
      ))}
    </select>
  );
}
