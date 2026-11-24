// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The icons of the mockup, as SVG paths on a 24 × 24 grid, stroked (no icon library).

export const ICON_PATHS = {
  email: "M4 6h16v12H4z M4 7l8 6 8-6",
  ticket: "M4 7h16v3a2 2 0 0 0 0 4v3H4v-3a2 2 0 0 0 0-4z M14 7v10",
  comment: "M5 5h14v10H9l-4 4z",
  up: "M12 19V5 M6 11l6-6 6 6",
  down: "M12 5v14 M6 13l6 6 6-6",
  chevron: "M6 15l6-6 6 6",
  right: "M5 12h14 M13 6l6 6-6 6",
  left: "M19 12H5 M11 6l-6 6 6 6",
  copy: "M9 9h11v11H9z M5 15V4h11",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z",
  scale: "M12 4v16 M5 8h14 M5 8l-2 6h4z M19 8l-2 6h4z",
  play: "M7 5l12 7-12 7z",
  alert: "M12 4l9 16H3z M12 10v4 M12 17v.5",
  plus: "M12 5v14 M5 12h14",
  check: "M5 12l5 5 9-10",
  close: "M6 6l12 12 M18 6L6 18",
  help: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6 M12 17v.5",
  flag: "M5 21V4 M5 4h11l-2 4 2 4H5",
  pulse: "M3 12h4l3-7 4 14 3-7h4",
  grid: "M4 4h7v7H4z M13 4h7v4h-7z M13 10h7v10h-7z M4 13h7v7H4z",
  inbox: "M4 13l2-8h12l2 8 M4 13v6h16v-6 M4 13h5l1 2h4l1-2h5",
  list: "M5 6h14 M5 12h10 M5 18h6",
  story: "M7 3h7l5 5v13H7z M14 3v5h5 M10 13h6 M10 17h6",
  sliders: "M4 7h10 M18 7h2 M4 17h4 M12 17h8 M16 5v4 M10 15v4",
  lock: "M7 11V8a5 5 0 0 1 10 0v3 M5 11h14v9H5z",
  external: "M14 4h6v6 M20 4l-9 9 M18 14v6H4V6h6",
  equals: "M6 9h12 M6 15h12",
  clock: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M12 7v5l3 2",
  pencil: "M4 20h4L19 9l-4-4L4 16z M13 7l4 4",
} as const;

export type IconName = keyof typeof ICON_PATHS;
