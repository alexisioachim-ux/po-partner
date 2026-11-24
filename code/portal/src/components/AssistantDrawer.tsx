// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The assistant's drawer (HLD-074, BRD-130 to BRD-132; M23): a column of its own on the right of every screen,
// as in the mockup. The PO's message goes with the screen and the item open on it; the answer streams in,
// each tool call a step line; a command waits for the PO's « Oui », offered as two quick replies (HLD-132).
// It stays mounted while closed or while the PO moves between screens, so an answer keeps streaming and the
// conversation stays; its id is kept by the browser, so a reload reads it back. After each answer the screens
// read again, so a change the assistant made shows at once. « Historique » (M26) swaps the conversation for
// the past chats; one picked is read back and goes on where it stopped.
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useLocation } from "react-router";

import { assistantApi } from "../api/assistant";
import { ApiError } from "../api/client";
import { useFeature, useRefreshAll } from "../api/queries";
import {
  CONNECTION_LOST,
  CONVERSATION_GONE,
  INVALID_MESSAGE,
  NO,
  SUGGESTIONS,
  YES,
  applyEvent,
  emptyThread,
  failTurn,
  fromConversation,
  screenOf,
  startTurn,
  type Thread,
} from "../lib/conversation";
import { AssistantLines } from "./AssistantLines";
import { ConversationHistory } from "./ConversationHistory";
import { Icon } from "./Icon";
import { useToast } from "./Toast";

const CONVERSATION_KEY = "po-partner.assistant-conversation";
const NOT_FOUND = 404;
const REFUSED = 422;
const UNREADABLE = "Cette conversation n'a pas pu être lue : réessayez.";

export function AssistantDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const screen = screenOf(useLocation().pathname);
  const item = useFeature(screen.featureId).data;
  const refresh = useRefreshAll();
  const toast = useToast();
  const [thread, setThread] = useState<Thread>(() => emptyThread(storedConversation()));
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const restored = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  const log = useRef<HTMLDivElement>(null);

  // The first time the drawer opens, the conversation kept by the browser is read back (M22's read-back).
  useEffect(() => {
    if (!open || restored.current) return;
    restored.current = true;
    const id = storedConversation();
    if (!id) return;
    assistantApi
      .conversation(id)
      .then((conversation) => setThread(fromConversation(conversation)))
      .catch(() => {
        keepConversation(null);
        setThread(emptyThread());
      });
  }, [open]);

  useEffect(() => {
    if (open && !showHistory) input.current?.focus();
  }, [open, showHistory]);

  useEffect(() => {
    const element = log.current;
    if (element) element.scrollTo({ top: element.scrollHeight });
  }, [thread.lines, showHistory]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setDraft("");
    setBusy(true);
    setThread((current) => startTurn(current, message));
    let ended = false;
    try {
      await assistantApi.chat(thread.conversationId, message, { name: screen.name, feature_id: screen.featureId }, (event) => {
        if (event.event === "done" || event.event === "error") {
          ended = true;
          keepConversation(event.data.conversation_id);
        }
        setThread((current) => applyEvent(current, event));
      });
      if (!ended) setThread((current) => failTurn(current, CONNECTION_LOST));
    } catch (error) {
      if (error instanceof ApiError && error.status === NOT_FOUND) {
        keepConversation(null);
        setThread((current) => ({ ...failTurn(current, CONVERSATION_GONE), conversationId: null }));
      } else {
        const refused = error instanceof ApiError && error.status === REFUSED;
        setThread((current) => failTurn(current, refused ? INVALID_MESSAGE : CONNECTION_LOST));
      }
    } finally {
      setBusy(false);
      void refresh();
    }
  }

  function startOver() {
    keepConversation(null);
    setThread(emptyThread());
    setShowHistory(false);
    input.current?.focus();
  }

  /** A past chat picked in the history becomes the current one, read back whole. */
  async function reopen(id: string) {
    setShowHistory(false);
    if (id === thread.conversationId) return;
    try {
      const conversation = await assistantApi.conversation(id);
      keepConversation(conversation.id);
      setThread(fromConversation(conversation));
    } catch {
      toast(UNREADABLE);
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLElement>) {
    if (event.key === "Escape") onClose();
  }

  const context = item && screen.featureId ? `${screen.name} · ${item.title}` : screen.name;
  return (
    <aside className="drawer" aria-label="Assistant" hidden={!open} onKeyDown={onKeyDown}>
      <div className="drawer-head">
        <div className="drawer-title">
          <span className="drawer-mark">
            <Icon name="spark" />
          </span>
          <strong style={{ flex: 1, fontSize: 15 }}>Assistant</strong>
          <button
            className="btn btn-sm"
            type="button"
            onClick={() => setShowHistory((shown) => !shown)}
            disabled={busy}
            aria-pressed={showHistory}
          >
            <Icon name="clock" small />
            Historique
          </button>
          <button className="btn btn-sm" type="button" onClick={startOver} disabled={busy}>
            Nouvelle conversation
          </button>
          <button className="btn btn-sm icon-btn" type="button" onClick={onClose} aria-label="Fermer l'assistant">
            <Icon name="close" />
          </button>
        </div>
        <span className="small muted">Répond à partir des données stockées. Demande avant toute modification.</span>
      </div>
      {showHistory ? (
        <ConversationHistory
          currentId={thread.conversationId}
          onOpen={(id) => void reopen(id)}
          onBack={() => setShowHistory(false)}
        />
      ) : (
        <>
          <div className="drawer-context">
            <span className="label">Contexte</span>
            <span className="chip">{context}</span>
          </div>
          <div className="drawer-log" ref={log} role="log" aria-label="Conversation">
            {thread.lines.length === 0 && (
              <p className="muted small" style={{ margin: 0 }}>
                Posez une question sur les feedbacks, le backlog, les sprints, les stories ou les coûts ; ou choisissez une suggestion
                ci-dessous.
              </p>
            )}
            <AssistantLines lines={thread.lines} busy={busy} />
            {thread.awaiting && !busy && (
              <div className="quick">
                <button className="btn btn-dark" type="button" onClick={() => void send(YES)}>
                  {YES}
                </button>
                <button className="btn" type="button" onClick={() => void send(NO)}>
                  {NO}
                </button>
              </div>
            )}
          </div>
          <div className="drawer-foot">
            <div className="row" style={{ gap: 6 }}>
              {SUGGESTIONS[screen.kind].map((suggestion) => (
                <button key={suggestion} className="suggestion" type="button" disabled={busy} onClick={() => void send(suggestion)}>
                  {suggestion}
                </button>
              ))}
            </div>
            <form
              className="composer"
              onSubmit={(event) => {
                event.preventDefault();
                void send(draft);
              }}
            >
              <label className="sr-only" htmlFor="assistant-input">
                Message à l'assistant
              </label>
              <input
                id="assistant-input"
                ref={input}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder={busy ? "L'assistant répond…" : "Demandez à PO Partner…"}
                disabled={busy}
                autoComplete="off"
              />
              <button className="send" type="submit" aria-label="Envoyer" disabled={busy || !draft.trim()}>
                <Icon name="right" />
              </button>
            </form>
            <span className="small muted">
              Chaque réponse est un appel tracé dans le Suivi IA. Les actions passent par les mêmes commandes que les écrans.
            </span>
          </div>
        </>
      )}
    </aside>
  );
}

/** The current conversation's id, kept by the browser; refused storage means a new one each visit. */
function storedConversation(): string | null {
  try {
    return localStorage.getItem(CONVERSATION_KEY);
  } catch {
    return null;
  }
}

function keepConversation(id: string | null): void {
  try {
    if (id) localStorage.setItem(CONVERSATION_KEY, id);
    else localStorage.removeItem(CONVERSATION_KEY);
  } catch {
    // storage refused: the conversation lasts as long as the page
  }
}
