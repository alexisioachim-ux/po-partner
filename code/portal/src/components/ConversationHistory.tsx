// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The drawer's history (M26, HLD-092): the PO's past chats, latest activity first, each named by the PO's
// title or its first message, the current one marked. A click reopens one; the pencil renames it: Entrée
// keeps the name, Échap gives up, an emptied name gives the first message its place back.
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { assistantApi } from "../api/assistant";
import { ApiError } from "../api/client";
import { keys, useConversations } from "../api/queries";
import type { ConversationSummary } from "../api/types";
import { conversationName, summaryLine } from "../lib/conversation";
import { Icon } from "./Icon";
import { useToast } from "./Toast";

const REFUSED = 422;
const TITLE_REFUSED = "Ce titre ne convient pas : une seule ligne, plus courte.";
const RENAME_FAILED = "Le titre n'a pas pu être enregistré : réessayez.";

export function ConversationHistory({
  currentId,
  onOpen,
  onBack,
}: {
  currentId: string | null;
  onOpen: (id: string) => void;
  onBack: () => void;
}) {
  const conversations = useConversations();
  const now = new Date();
  return (
    <div className="history">
      <div className="history-head">
        <button className="btn btn-sm" type="button" onClick={onBack}>
          <Icon name="left" small />
          Retour
        </button>
        <span className="label">Conversations passées</span>
      </div>
      {conversations.isPending && <p className="muted small">Chargement…</p>}
      {conversations.isError && <p className="msg-failure">L'historique n'a pas pu être lu : réessayez.</p>}
      {conversations.data?.length === 0 && <p className="muted small">Aucune conversation passée.</p>}
      <ul className="history-list">
        {conversations.data?.map((summary) => (
          <HistoryLine key={summary.id} summary={summary} current={summary.id === currentId} now={now} onOpen={onOpen} />
        ))}
      </ul>
    </div>
  );
}

function HistoryLine({
  summary,
  current,
  now,
  onOpen,
}: {
  summary: ConversationSummary;
  current: boolean;
  now: Date;
  onOpen: (id: string) => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) field.current?.focus();
  }, [editing]);

  function startEditing() {
    setDraft(summary.title ?? "");
    setEditing(true);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      await assistantApi.rename(summary.id, draft);
      await client.invalidateQueries({ queryKey: keys.conversations });
      setEditing(false);
    } catch (error) {
      toast(error instanceof ApiError && error.status === REFUSED ? TITLE_REFUSED : RENAME_FAILED);
    } finally {
      setSaving(false);
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "Escape") return;
    event.stopPropagation(); // Échap gives up the name, it does not close the drawer
    setEditing(false);
  }

  return (
    <li className={current ? "history-line current" : "history-line"}>
      {editing ? (
        <form className="history-rename" onSubmit={(event) => void save(event)}>
          <input
            ref={field}
            aria-label="Titre de la conversation"
            value={draft}
            placeholder={summary.first_message}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            disabled={saving}
            autoComplete="off"
          />
          <button className="btn btn-sm icon-btn" type="submit" aria-label="Enregistrer le titre" disabled={saving}>
            <Icon name="check" small />
          </button>
        </form>
      ) : (
        <>
          <button className="history-open" type="button" onClick={() => onOpen(summary.id)}>
            <span className="history-name">{conversationName(summary)}</span>
            <span className="small muted">
              {summaryLine(summary, now)}
              {current && <span className="chip history-current">en cours</span>}
            </span>
          </button>
          <button className="btn btn-sm icon-btn" type="button" aria-label="Renommer" title="Renommer" onClick={startEditing}>
            <Icon name="pencil" small />
          </button>
        </>
      )}
    </li>
  );
}
