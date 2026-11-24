// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The lines of an assistant turn as the PO sees them (M23), shared by the drawer and the « Approfondir » card:
// a step line per tool call (running, done with its duration, failed, or waiting for the PO's « Oui »), the
// answer in its Markdown, its time and cost, or why there is none. While a turn runs and nothing else moves,
// three dots stand where the answer will come (owner, 2026-11-24).
import { isThinking, type Line, type StepState } from "../lib/conversation";
import { formatSeconds, formatUsd } from "../lib/format";
import { Icon } from "./Icon";
import { Markdown } from "./Markdown";

const QUICK_MS = 100; // a read under a tenth of a second shows as such, not as « 0 s »

export function AssistantLines({ lines, busy }: { lines: Line[]; busy: boolean }) {
  return (
    <>
      {lines.map((line, index) => (
        <AssistantLine key={line.kind === "step" ? line.id : index} line={line} />
      ))}
      {busy && isThinking(lines) && <Thinking />}
    </>
  );
}

function Thinking() {
  return (
    <div className="msg-ai">
      <span className="msg-mark">
        <Icon name="spark" small />
      </span>
      <span className="thinking" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span className="sr-only" role="status">
        L'assistant réfléchit…
      </span>
    </div>
  );
}

function AssistantLine({ line }: { line: Line }) {
  switch (line.kind) {
    case "me":
      return <div className="msg-me">{line.text}</div>;
    case "step":
      return (
        <div className={`step ${line.state}`}>
          <StepMark state={line.state} />
          <span style={{ flex: 1 }}>{line.label}</span>
          <span className="meta">{stepMeta(line.state, line.durationMs)}</span>
        </div>
      );
    case "answer":
      return (
        <div className="msg-ai">
          <span className="msg-mark">
            <Icon name="spark" small />
          </span>
          <Markdown text={line.text} />
        </div>
      );
    case "cost":
      return (
        <div className="msg-cost" title="Appels à Claude de ce tour, tracés dans le Suivi IA">
          {line.durationMs === null ? formatUsd(line.costUsd) : `${formatSeconds(line.durationMs)} · ${formatUsd(line.costUsd)}`}
        </div>
      );
    case "failure":
      return (
        <div className="msg-failure" role="alert">
          {line.text}
        </div>
      );
  }
}

function StepMark({ state }: { state: StepState }) {
  if (state === "running") return <span className="spinner" aria-hidden="true" />;
  if (state === "ok") return <Icon name="check" small />;
  if (state === "held") return <Icon name="lock" small />;
  return <Icon name="alert" small />;
}

function stepMeta(state: StepState, durationMs: number | null): string {
  if (state === "running") return "en cours…";
  if (state === "held") return "en attente de votre accord";
  if (state === "failed") return "échec";
  if (durationMs === null) return "";
  return durationMs < QUICK_MS ? "< 0,1 s" : formatSeconds(durationMs);
}
