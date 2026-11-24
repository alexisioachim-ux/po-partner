// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { markdownBlocks, spans } from "./markdown";

describe("the assistant's Markdown", () => {
  it("reads each line as a paragraph and its bold as spans", () => {
    expect(markdownBlocks("La lenteur passe **devant**.\n\nLe plantage attend.")).toEqual([
      {
        kind: "paragraph",
        spans: [
          { text: "La lenteur passe ", bold: false },
          { text: "devant", bold: true },
          { text: ".", bold: false },
        ],
      },
      { kind: "paragraph", spans: [{ text: "Le plantage attend.", bold: false }] },
    ]);
  });

  it("gathers consecutive bullet or numbered lines in one list each", () => {
    const blocks = markdownBlocks("- **Portée** : 200\n- Confiance : 0,8\n1. Un\n2. Deux");
    expect(blocks.map((block) => (block.kind === "list" ? [block.ordered, block.items.length] : block.kind))).toEqual([
      [false, 2],
      [true, 2],
    ]);
  });

  it("shows a heading line in bold, without its hashes", () => {
    expect(markdownBlocks("### Pour le sprint 13")).toEqual([
      { kind: "paragraph", spans: [{ text: "Pour le sprint 13", bold: true }] },
    ]);
  });

  it("leaves a bold not closed yet, and any tag, as text", () => {
    expect(spans("Score **64")).toEqual([{ text: "Score **64", bold: false }]);
    expect(spans("<script>alert(1)</script>")).toEqual([{ text: "<script>alert(1)</script>", bold: false }]);
  });
});
