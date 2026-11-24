// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { markdownBlocks, type Span } from "../lib/markdown";

/** The assistant's text, its paragraphs, lists and bold as elements (M23); never HTML. */
export function Markdown({ text }: { text: string }) {
  return (
    <div className="answer-text">
      {markdownBlocks(text).map((block, index) => {
        if (block.kind === "paragraph") {
          return (
            <p key={index}>
              <Spans spans={block.spans} />
            </p>
          );
        }
        const items = block.items.map((item, itemIndex) => (
          <li key={itemIndex}>
            <Spans spans={item} />
          </li>
        ));
        return block.ordered ? <ol key={index}>{items}</ol> : <ul key={index}>{items}</ul>;
      })}
    </div>
  );
}

function Spans({ spans }: { spans: Span[] }) {
  return (
    <>
      {spans.map((span, index) => (span.bold ? <strong key={index}>{span.text}</strong> : <span key={index}>{span.text}</span>))}
    </>
  );
}
