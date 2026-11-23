// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// « Régénérer avec une consigne » (BRD-124), alone on the page like a chat (owner, 2026-11-23): the PO writes
// an instruction in a box that grows with the text, or adds one of the quick instructions (a setting); Entrée
// sends, Maj+Entrée goes to the line, Échap goes back to the story. The new version is written from the latest
// one and the previous ones are kept; while it is written (10 to 20 s) the instruction shows as sent, and a
// refused answer gives the box back with the text.
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Icon } from "../../components/Icon";
import { addInstruction } from "../../lib/story";

export function RegenerateForm({
  title,
  fromVersion,
  initial,
  quickInstructions,
  writing,
  onWrite,
  onCancel,
}: {
  title: string;
  fromVersion: number;
  initial: string; // empty, or the quick instruction the PO clicked to open the form
  quickInstructions: string[];
  writing: boolean;
  onWrite: (instruction: string) => void;
  onCancel: () => void;
}) {
  const [text, setText] = useState(initial);
  const [sent, setSent] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    // the box grows with its text, up to the height the stylesheet allows, then scrolls
    const area = box.current;
    if (!area) return;
    area.style.height = "auto";
    area.style.height = `${area.scrollHeight}px`;
  }, [text, writing]);

  function send() {
    const instruction = text.trim();
    if (!instruction || writing) return;
    setSent(instruction);
    onWrite(instruction);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    send();
  }

  function keys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    } else if (event.key === "Escape" && !writing) {
      onCancel();
    }
  }

  function addQuick(quick: string) {
    setText(addInstruction(text, quick));
    box.current?.focus();
  }

  return (
    <section className="composer" aria-label="Régénérer avec une consigne">
      <div className="spread" style={{ alignItems: "flex-start" }}>
        <div className="stack" style={{ gap: 2 }}>
          <span className="label">Régénérer avec une consigne</span>
          <h1 className="h2 story-title">{title}</h1>
          <span className="muted small">Une nouvelle version, écrite à partir de la v{fromVersion} ; les précédentes sont gardées.</span>
        </div>
        <button className="btn btn-sm" type="button" onClick={onCancel} disabled={writing}>
          <Icon name="close" small />
          Annuler
        </button>
      </div>

      {writing && sent ? (
        <div className="stack">
          <p className="bubble">{sent}</p>
          <p className="muted small typing" role="status">
            <Icon name="spark" small />
            Rédaction de la nouvelle version… 10 à 20 secondes
          </p>
        </div>
      ) : (
        <>
          <form className="composer-box" onSubmit={submit}>
            <textarea
              ref={box}
              className="composer-text"
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={keys}
              rows={3}
              autoFocus
              aria-label="Consigne pour la nouvelle version"
              placeholder="Ex. : découpe en deux, mobile seulement, ou la réponse à une question ouverte"
            />
            <div className="spread">
              <span className="row">
                {quickInstructions.map((quick) => (
                  <button key={quick} className="btn btn-sm" type="button" onClick={() => addQuick(quick)}>
                    {quick}
                  </button>
                ))}
              </span>
              <button className="btn btn-ai" type="submit" disabled={!text.trim()}>
                <Icon name="spark" />
                Régénérer
              </button>
            </div>
          </form>
          <p className="muted small">Entrée pour envoyer · Maj+Entrée pour aller à la ligne · Échap pour revenir à la story.</p>
        </>
      )}
    </section>
  );
}
