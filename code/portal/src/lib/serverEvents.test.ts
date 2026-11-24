// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import { takeEvents } from "./serverEvents";

describe("server-sent events read from a POST", () => {
  it("parses several events in one read, their data as JSON", () => {
    const { events, rest } = takeEvents('event: text_delta\ndata: {"text":"Bon"}\n\nevent: text_delta\ndata: {"text":"jour"}\n\n');
    expect(events).toEqual([
      { event: "text_delta", data: { text: "Bon" } },
      { event: "text_delta", data: { text: "jour" } },
    ]);
    expect(rest).toBe("");
  });

  it("keeps an event split across two reads until its end arrives", () => {
    const first = takeEvents('event: tool_call\ndata: {"id":"t1","to');
    expect(first.events).toEqual([]);
    const second = takeEvents(`${first.rest}ol":"read_backlog","label":"Lecture du backlog…"}\n\n`);
    expect(second.events).toEqual([
      { event: "tool_call", data: { id: "t1", tool: "read_backlog", label: "Lecture du backlog…" } },
    ]);
  });

  it("leaves out the keep-alive pings and reads CRLF line ends", () => {
    const { events } = takeEvents(': ping\r\n\r\nevent: done\r\ndata: {"conversation_id":"c1"}\r\n\r\n');
    expect(events).toEqual([{ event: "done", data: { conversation_id: "c1" } }]);
  });
});
