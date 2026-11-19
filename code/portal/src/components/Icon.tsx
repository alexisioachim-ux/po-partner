// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { ICON_PATHS, type IconName } from "../lib/icons";

/** One stroked icon of the mockup; decorative, so hidden from screen readers. */
export function Icon({ name, small = false }: { name: IconName; small?: boolean }) {
  return (
    <svg className={small ? "i i-sm" : "i"} viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}

/** The blue sparkle that marks what Claude wrote; its title says who, when and at what cost. */
export function AiMark({ title }: { title: string }) {
  return (
    <span className="ai" title={title} aria-label={title}>
      <Icon name="spark" />
    </span>
  );
}
