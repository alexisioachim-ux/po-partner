// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The little Markdown the assistant writes (M23): paragraphs, bullet and numbered lists, **bold**, a heading
// line. Read into blocks of text spans, which React renders as elements: the text is never HTML, so a tag in
// an answer stays text. Anything else shows as written. A `**` not closed yet (an answer still streaming)
// stays as typed until its pair arrives.

export interface Span {
  text: string;
  bold: boolean;
}

export type Block =
  | { kind: "paragraph"; spans: Span[] }
  | { kind: "list"; ordered: boolean; items: Span[][] };

const BULLET = /^\s*[-*•]\s+/;
const NUMBERED = /^\s*\d+[.)]\s+/;
const HEADING = /^\s*#{1,6}\s+/;
const BOLD = /\*\*(.+?)\*\*/g;

/** The answer's text as blocks, one paragraph per line, consecutive list lines in one list. */
export function markdownBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.split("\n")) {
    if (!line.trim()) continue;
    const ordered = NUMBERED.test(line);
    if (ordered || BULLET.test(line)) {
      const item = spans(line.replace(ordered ? NUMBERED : BULLET, ""));
      const last = blocks[blocks.length - 1];
      if (last?.kind === "list" && last.ordered === ordered) last.items.push(item);
      else blocks.push({ kind: "list", ordered, items: [item] });
    } else if (HEADING.test(line)) {
      blocks.push({ kind: "paragraph", spans: [{ text: line.replace(HEADING, "").trim(), bold: true }] });
    } else {
      blocks.push({ kind: "paragraph", spans: spans(line.trim()) });
    }
  }
  return blocks;
}

/** A line as plain and bold spans. */
export function spans(line: string): Span[] {
  const out: Span[] = [];
  let from = 0;
  for (const match of line.matchAll(BOLD)) {
    const at = match.index ?? 0;
    if (at > from) out.push({ text: line.slice(from, at), bold: false });
    out.push({ text: match[1], bold: true });
    from = at + match[0].length;
  }
  if (from < line.length) out.push({ text: line.slice(from), bold: false });
  return out;
}
