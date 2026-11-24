// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Server-sent events read from a `POST` (M23): `EventSource` only does `GET`, so the stream client reads the
// body itself and gives each read's text here. An event ends at a blank line; one can be split across reads,
// so what is not complete yet comes back as `rest`, to be prefixed to the next read. Comment lines
// (`: ping`, the keep-alive the API sends while a tool runs) carry nothing.

export interface ServerEvent {
  event: string;
  data: unknown;
}

/** The complete events in `text`, their data parsed from JSON, and the incomplete rest. */
export function takeEvents(text: string): { events: ServerEvent[]; rest: string } {
  const blocks = text.replace(/\r\n/g, "\n").split("\n\n");
  const rest = blocks.pop() ?? "";
  const events: ServerEvent[] = [];
  for (const block of blocks) {
    const event = parseBlock(block);
    if (event) events.push(event);
  }
  return { events, rest };
}

function parseBlock(block: string): ServerEvent | null {
  let name = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    const value = colon === -1 ? "" : line.slice(colon + 1).replace(/^ /, "");
    if (field === "event") name = value;
    if (field === "data") data.push(value);
  }
  return data.length ? { event: name, data: JSON.parse(data.join("\n")) } : null;
}
