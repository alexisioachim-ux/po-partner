// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
import { describe, expect, it } from "vitest";

import type { ChatEvent, Conversation } from "../api/types";
import {
  CONNECTION_LOST,
  FAILURE_TEXT,
  SUGGESTIONS,
  applyEvent,
  emptyThread,
  failTurn,
  failureText,
  fromConversation,
  isThinking,
  screenOf,
  startTurn,
  type Thread,
} from "./conversation";

const run = (thread: Thread, events: ChatEvent[]) => events.reduce(applyEvent, thread);
const call = (id: string, label = "Lecture du backlog…"): ChatEvent => ({ event: "tool_call", data: { id, tool: "read_backlog", label } });
const result = (id: string, ok = true, needs_confirmation = false): ChatEvent => ({
  event: "tool_result",
  data: { id, ok, needs_confirmation, duration_ms: 400 },
});
const text = (value: string): ChatEvent => ({ event: "text_delta", data: { text: value } });
const done: ChatEvent = { event: "done", data: { conversation_id: "c1", text: "", cost_usd: "0.069160", duration_ms: 9900 } };

describe("the drawer's lines, from the stream", () => {
  it("shows the PO's message, a step from running to done with its duration, the answer, then its cost", () => {
    const started = startTurn(emptyThread(), "Pourquoi A devant B ?");
    const running = applyEvent(started, call("t1"));
    expect(running.lines[1]).toMatchObject({ kind: "step", state: "running", durationMs: null });
    const thread = run(running, [result("t1"), text("A passe "), text("devant."), done]);
    expect(thread.lines).toEqual([
      { kind: "me", text: "Pourquoi A devant B ?" },
      { kind: "step", id: "t1", label: "Lecture du backlog…", state: "ok", durationMs: 400 },
      { kind: "answer", text: "A passe devant." },
      { kind: "cost", durationMs: 9900, costUsd: "0.069160" },
    ]);
    expect(thread.conversationId).toBe("c1");
    expect(thread.awaiting).toBe(false);
  });

  it("keeps the text before and after a step apart", () => {
    const thread = run(emptyThread(), [text("Je regarde."), call("t1"), result("t1"), text("Voici.")]);
    expect(thread.lines.map((line) => line.kind)).toEqual(["answer", "step", "answer"]);
  });

  it("offers the quick replies only after a turn that held a command, until the PO answers", () => {
    const held = run(startTurn(emptyThread(), "Écarte X"), [call("t1", "Enregistrement des modifications…"), result("t1", true, true), text("D'accord ?")]);
    expect(held.lines[1]).toMatchObject({ state: "held" });
    expect(held.awaiting).toBe(false); // not before the answer is complete
    const asked = applyEvent(held, done);
    expect(asked.awaiting).toBe(true);
    expect(startTurn(asked, "Oui, vas-y").awaiting).toBe(false);
  });

  it("marks a failed tool, words each failure in French, and never leaves a proposal after one", () => {
    const failedStep = run(emptyThread(), [call("t1"), result("t1", false)]);
    expect(failedStep.lines[0]).toMatchObject({ state: "failed" });
    const error: ChatEvent = { event: "error", data: { conversation_id: "c1", reason: "api_error" } };
    const failed = applyEvent(failedStep, error);
    expect(failed.lines[failed.lines.length - 1]).toEqual({ kind: "failure", text: FAILURE_TEXT.api_error });
    expect(failed.awaiting).toBe(false);
    expect(failureText("something new")).toBe(FAILURE_TEXT.internal);
    expect(failTurn(emptyThread(), CONNECTION_LOST).lines).toEqual([{ kind: "failure", text: CONNECTION_LOST }]);
  });

  it("shows Claude thinking only while nothing else moves: before the first event and after a finished step", () => {
    const sent = startTurn(emptyThread(), "Pourquoi ?");
    expect(isThinking(emptyThread().lines)).toBe(true);
    expect(isThinking(sent.lines)).toBe(true);
    expect(isThinking(applyEvent(sent, call("t1")).lines)).toBe(false); // the step's own spinner
    expect(isThinking(run(sent, [call("t1"), result("t1")]).lines)).toBe(true);
    expect(isThinking(run(sent, [call("t1"), result("t1", true, true)]).lines)).toBe(true);
    expect(isThinking(run(sent, [text("Parce que")]).lines)).toBe(false); // the words coming in
    expect(isThinking(run(sent, [text("Parce que."), done]).lines)).toBe(false);
  });

  it("reads a stored conversation back into the same lines", () => {
    const conversation: Conversation = {
      id: "c1",
      kind: "chat",
      feature_id: null,
      created_at: "2026-11-24T13:00:00Z",
      turns: [
        { at: "2026-11-24T13:00:00Z", message: "Pourquoi ?", answer: "Parce que.", failure: null, steps: [{ label: "Lecture du backlog…", ok: true, needs_confirmation: false }], cost_usd: "0.07" },
        { at: "2026-11-24T13:01:00Z", message: "Écarte X", answer: "D'accord ?", failure: null, steps: [{ label: "Enregistrement des modifications…", ok: true, needs_confirmation: true }], cost_usd: "0.02" },
      ],
    };
    const thread = fromConversation(conversation);
    expect(thread.lines.map((line) => line.kind)).toEqual(["me", "step", "answer", "cost", "me", "step", "answer", "cost"]);
    expect(thread.lines[5]).toMatchObject({ state: "held" });
    expect(thread.awaiting).toBe(true);
    const failed = fromConversation({ ...conversation, turns: [{ ...conversation.turns[0], answer: null, failure: "rounds_cap", steps: [] }] });
    expect(failed.lines).toEqual([
      { kind: "me", text: "Pourquoi ?" },
      { kind: "failure", text: FAILURE_TEXT.rounds_cap },
    ]);
    expect(failed.awaiting).toBe(false);
  });
});

describe("the screen the PO writes from", () => {
  it("reads the screen and the open item from the path", () => {
    expect(screenOf("/")).toEqual({ kind: "dashboard", name: "Tableau de bord", featureId: null });
    expect(screenOf("/backlog")).toEqual({ kind: "backlog", name: "Backlog", featureId: null });
    expect(screenOf("/backlog/f1")).toEqual({ kind: "item", name: "Backlog", featureId: "f1" });
    expect(screenOf("/backlog/f1/story")).toEqual({ kind: "story", name: "Story", featureId: "f1" });
  });

  it("offers three suggestions on each screen", () => {
    for (const suggestions of Object.values(SUGGESTIONS)) expect(suggestions).toHaveLength(3);
  });
});
