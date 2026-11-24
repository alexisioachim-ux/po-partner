// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// What the assistant's drawer shows (M23), built from the stream's events: the PO's messages, one step line
// per tool call, the answer as it is written, its time and cost, or why there is none. Pure: the drawer and
// the « Approfondir » card keep a `Thread` and pass every event through `applyEvent`. Also the screen the PO
// writes from, read from the path, with its three suggestions, and the French words of each failure. M26: a
// past chat's name and line in the drawer's history.
import type { ChatEvent, Conversation, ConversationSummary, Usd } from "../api/types";
import { formatUsd, plural, relativeTime } from "./format";

export type StepState = "running" | "ok" | "failed" | "held";

export type Line =
  | { kind: "me"; text: string }
  | { kind: "step"; id: string; label: string; state: StepState; durationMs: number | null }
  | { kind: "answer"; text: string }
  | { kind: "cost"; durationMs: number | null; costUsd: Usd }
  | { kind: "failure"; text: string };

/** A conversation as shown; `awaiting`: the last turn left a command waiting for the PO's « Oui » (HLD-132). */
export interface Thread {
  conversationId: string | null;
  lines: Line[];
  awaiting: boolean;
  heldThisTurn: boolean;
}

export const FAILURE_TEXT: Record<string, string> = {
  rounds_cap: "Je n'ai pas pu finir : la question demandait trop d'étapes. Reformulez-la, ou découpez-la.",
  answer_cut: "Ma réponse a été coupée : elle était trop longue. Demandez une réponse plus courte.",
  refusal: "Je ne peux pas répondre à cette demande.",
  api_error: "Claude ne répond pas pour l'instant : réessayez dans un instant.",
  unexpected_stop: "Ma réponse s'est arrêtée avant la fin : réessayez.",
  internal: "Une erreur est survenue de notre côté : réessayez dans un instant.",
  interrupted: "Réponse interrompue : la page a été fermée ou rechargée avant la fin.",
};
export const CONNECTION_LOST = "La connexion s'est interrompue avant la fin de la réponse : réessayez.";
export const INVALID_MESSAGE = "Message vide ou trop long.";
export const CONVERSATION_GONE = "Cette conversation n'existe plus : renvoyez votre message, il en ouvrira une nouvelle.";
export const YES = "Oui, vas-y";
export const NO = "Non";

/** The French sentence for a failure reason the API gives. */
export function failureText(reason: string | null): string {
  return (reason && FAILURE_TEXT[reason]) || FAILURE_TEXT.internal;
}

export function emptyThread(conversationId: string | null = null): Thread {
  return { conversationId, lines: [], awaiting: false, heldThisTurn: false };
}

/** The PO sends a message: it shows at once; any proposal now waits on this message. */
export function startTurn(thread: Thread, message: string): Thread {
  return { ...thread, lines: [...thread.lines, { kind: "me", text: message }], awaiting: false, heldThisTurn: false };
}

/** One event of the stream, applied to the thread. */
export function applyEvent(thread: Thread, event: ChatEvent): Thread {
  switch (event.event) {
    case "tool_call":
      return append(thread, { kind: "step", id: event.data.id, label: event.data.label, state: "running", durationMs: null });
    case "tool_result": {
      const { id, ok, needs_confirmation, duration_ms } = event.data;
      const state: StepState = !ok ? "failed" : needs_confirmation ? "held" : "ok";
      const lines = thread.lines.map((line) =>
        line.kind === "step" && line.id === id ? { ...line, state, durationMs: duration_ms } : line,
      );
      return { ...thread, lines, heldThisTurn: thread.heldThisTurn || state === "held" };
    }
    case "text_delta": {
      const last = thread.lines[thread.lines.length - 1];
      if (last?.kind === "answer") {
        return { ...thread, lines: [...thread.lines.slice(0, -1), { kind: "answer", text: last.text + event.data.text }] };
      }
      return append(thread, { kind: "answer", text: event.data.text });
    }
    case "done":
      return {
        ...append(thread, { kind: "cost", durationMs: event.data.duration_ms, costUsd: event.data.cost_usd }),
        conversationId: event.data.conversation_id,
        awaiting: thread.heldThisTurn,
      };
    case "error":
      return {
        ...append(thread, { kind: "failure", text: failureText(event.data.reason) }),
        conversationId: event.data.conversation_id,
        awaiting: false,
      };
  }
}

/** The turn ended on our side, before any `done` or `error`: say why, nothing awaits. */
export function failTurn(thread: Thread, text: string): Thread {
  return { ...append(thread, { kind: "failure", text }), awaiting: false };
}

/** During a turn, whether Claude is preparing its next words or tool call, with nothing moving on screen:
 * nothing of the turn shows yet, or the last line is the PO's message or a finished step. */
export function isThinking(lines: Line[]): boolean {
  const last = lines[lines.length - 1];
  return !last || last.kind === "me" || (last.kind === "step" && last.state !== "running");
}

/** A stored conversation as the drawer shows it after a reload (no step durations are kept). */
export function fromConversation(conversation: Conversation): Thread {
  const lines: Line[] = [];
  for (const turn of conversation.turns) {
    lines.push({ kind: "me", text: turn.message });
    turn.steps.forEach((step, index) =>
      lines.push({
        kind: "step",
        id: `${turn.at}-${index}`,
        label: step.label,
        state: !step.ok ? "failed" : step.needs_confirmation ? "held" : "ok",
        durationMs: null,
      }),
    );
    if (turn.answer !== null) {
      lines.push({ kind: "answer", text: turn.answer });
      lines.push({ kind: "cost", durationMs: null, costUsd: turn.cost_usd });
    } else {
      lines.push({ kind: "failure", text: failureText(turn.failure) });
    }
  }
  const last = conversation.turns[conversation.turns.length - 1];
  const awaiting = Boolean(last && last.answer !== null && last.steps.some((step) => step.needs_confirmation));
  return { conversationId: conversation.id, lines, awaiting, heldThisTurn: false };
}

function append(thread: Thread, line: Line): Thread {
  return { ...thread, lines: [...thread.lines, line] };
}

// --- the screen the PO writes from -------------------------------------------------------------------

export type ScreenKind = "dashboard" | "backlog" | "item" | "story";

export interface Screen {
  kind: ScreenKind;
  name: string; // sent as `screen.name`; the assistant reads it on its first line (LLD §33)
  featureId: string | null;
}

const SCREEN_NAMES: Record<ScreenKind, string> = {
  dashboard: "Tableau de bord",
  backlog: "Backlog",
  item: "Backlog",
  story: "Story",
};

/** Three questions the PO can send in one click, by screen; none names an item or a figure of the data. */
export const SUGGESTIONS: Record<ScreenKind, string[]> = {
  dashboard: [
    "Qu'est-ce qui remonte le plus cette semaine ?",
    "Qu'est-ce qui attend une décision ?",
    "Combien a coûté l'IA cette semaine ?",
  ],
  backlog: [
    "Prépare le prochain sprint",
    "Quels arbitrages restent à décider ?",
    "Qu'est-ce qui a bougé dans le classement ?",
  ],
  item: [
    "Pourquoi cet élément est-il à ce rang ?",
    "Rédige la story de cet élément",
    "Et si sa confiance montait d'un cran ?",
  ],
  story: [
    "Cette story est-elle prête pour le sprint ?",
    "Quelles questions poser à l'équipe ?",
    "Faut-il la découper ?",
  ],
};

/** The screen of a portal path: `/`, `/backlog`, `/backlog/:id` (an item open), `/backlog/:id/story`. */
export function screenOf(pathname: string): Screen {
  const parts = pathname.split("/").filter(Boolean);
  let kind: ScreenKind = "dashboard";
  let featureId: string | null = null;
  if (parts[0] === "backlog") {
    featureId = parts[1] ?? null;
    kind = featureId === null ? "backlog" : parts[2] === "story" ? "story" : "item";
  }
  return { kind, name: SCREEN_NAMES[kind], featureId };
}

/** A past chat's name in the history: the PO's title, else its first message. */
export function conversationName(summary: ConversationSummary): string {
  return summary.title ?? summary.first_message;
}

/** A past chat's second line in the history: when it was last used, how long it is, what it cost. */
export function summaryLine(summary: ConversationSummary, now: Date): string {
  return `${relativeTime(summary.updated_at, now)} · ${plural(summary.turns, "échange")} · ${formatUsd(summary.cost_usd)}`;
}
