// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The assistant's routes (LLD §33): a turn is a `POST` answered as server-sent events, read here as it comes
// and passed on event by event; a conversation reads back as JSON, the past chats list and rename (M26). A
// refusal (`404`, `422`) is an `ApiError`, as for every other call.
import { takeEvents } from "../lib/serverEvents";
import { ApiError, errorMessage } from "./client";
import type { ChatEvent, ChatScreen, Conversation, ConversationSummary } from "./types";

export type OnChatEvent = (event: ChatEvent) => void;

/** Send `body` and give each event to `onEvent` as it arrives; resolves when the stream ends. */
async function stream(path: string, body: unknown, onEvent: OnChatEvent): Promise<void> {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  if (!response.body) throw new ApiError(response.status, "no stream in the answer");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let rest = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const taken = takeEvents(rest + decoder.decode(value, { stream: true }));
    rest = taken.rest;
    for (const event of taken.events) onEvent(event as ChatEvent);
  }
}

const NO_CONTENT = 204;

/** A plain JSON call of a conversation route; a `204` gives nothing back. */
async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { ...init, headers: { "Content-Type": "application/json" } });
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  return (response.status === NO_CONTENT ? undefined : await response.json()) as T;
}

export const assistantApi = {
  chat: (conversationId: string | null, message: string, screen: ChatScreen, onEvent: OnChatEvent) =>
    stream("/chat", { conversation_id: conversationId, message, screen }, onEvent),
  explain: (featureId: string, onEvent: OnChatEvent) => stream(`/features/${featureId}/explanation`, undefined, onEvent),
  conversation: (id: string) => call<Conversation>(`/conversations/${id}`),
  conversations: () => call<ConversationSummary[]>("/conversations"),
  rename: (id: string, title: string) =>
    call<void>(`/conversations/${id}`, { method: "PATCH", body: JSON.stringify({ title }) }),
};
