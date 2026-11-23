// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// One item's story (M20, BRD-120 to BRD-125): « Prête pour le sprint ? » first, its verdict and reasons from
// the API; then the version chosen in « Version » (the latest unless the PO picks an older one, read-only),
// its criteria, its details folded (opened by themselves when an INVEST check fails), and « Régénérer avec
// une consigne », which always starts from the latest version.
import { useState } from "react";

import type { StoryDraft, StoryVersion } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import { useToast } from "../../components/Toast";
import { copyText } from "../../lib/clipboard";
import { INVEST } from "../../lib/labels";
import { readinessLine, versionLabel } from "../../lib/story";
import { INSTRUCTION_INPUT_ID, RegenerateForm } from "./RegenerateForm";

const NEEDS_SPLIT = "needs_split";
const SIZE_UNKNOWN = "size_unknown";
const CRITERIA_COUNT = "criteria_count";
const INVEST_FAILED_PREFIX = "invest_";

export function StoryPanel({
  versions,
  quickInstructions,
  closed,
  writing,
  onWrite,
}: {
  versions: StoryVersion[]; // latest first
  quickInstructions: string[];
  closed: boolean; // discarded or delivered: read-only
  writing: boolean;
  onWrite: (instruction: string | null) => void;
}) {
  const toast = useToast();
  const [chosen, setChosen] = useState(versions[0].version);
  const [preview, setPreview] = useState(false);
  const shown = versions.find((entry) => entry.version === chosen) ?? versions[0];
  const latest = shown.version === versions[0].version;
  const story = shown.story;
  const investFailed = INVEST.filter((check) => !story.invest[check.name].passed);
  const needsSplit = shown.readiness.reasons.includes(NEEDS_SPLIT);

  async function copy() {
    if (await copyText(shown.markdown)) {
      toast("Story copiée en Markdown, prête pour Jira ou Linear");
      return;
    }
    setPreview(true);
    toast("Copie impossible sur cette page : sélectionnez le texte de l'aperçu Markdown");
  }

  return (
    <>
      <Readiness version={shown} closed={closed} onCopy={() => void copy()} />

      <section className="card stack" style={{ gap: 12 }}>
        <div className="spread">
          <span className="row">
            <label className="label" htmlFor="story-version">
              Version
            </label>
            <select
              id="story-version"
              className="story-select"
              value={chosen}
              onChange={(event) => setChosen(Number(event.target.value))}
            >
              {versions.map((entry, index) => (
                <option key={entry.version} value={entry.version}>
                  {versionLabel(entry, index === 0)}
                </option>
              ))}
            </select>
          </span>
          <button className="btn btn-sm" type="button" onClick={() => setPreview(!preview)}>
            {preview ? "Masquer le Markdown" : "Aperçu Markdown"}
          </button>
        </div>
        {!latest && (
          <span className="muted small">Version précédente, en lecture seule : « Régénérer » part toujours de la dernière.</span>
        )}
        {shown.instruction && (
          <span className="chip chip-po" style={{ alignSelf: "flex-start" }}>
            <Icon name="comment" small />
            Consigne du PO : « {shown.instruction} »
          </span>
        )}
        <h2 className="h2 story-title">{story.title}</h2>
        <p className="narr">
          <span className="k">En tant que</span> {story.as_a},
          <br />
          <span className="k">je veux</span> {story.i_want},
          <br />
          <span className="k">afin de</span> {story.so_that}.
        </p>
      </section>

      {preview && <pre className="md">{shown.markdown}</pre>}

      <section className="card">
        <h2 className="h2">Critères d'acceptation · {story.acceptance_criteria.length}</h2>
        {story.acceptance_criteria.map((criterion, index) => (
          <div className="criterion" key={index}>
            <span className="criterion-number num">{index + 1}</span>
            <div className="gwt">
              <span className="k">Étant donné</span>
              <span>{criterion.given}</span>
              <span className="k">Quand</span>
              <span>{criterion.when}</span>
              <span className="k">Alors</span>
              <span>{criterion.then}</span>
            </div>
          </div>
        ))}
      </section>

      <details className="card" open={investFailed.length > 0}>
        <summary>Détails · complexité, INVEST, découpage, hypothèses, questions</summary>
        <div className="story-details">
          <div>
            <span className="label">Complexité relative</span>
            <span className="row" style={{ alignItems: "baseline" }}>
              <span className="story-size">{shown.size ?? "?"}</span>
              <span className="num" style={{ fontWeight: 600 }}>
                {story.points} pts
              </span>
              <AiMark title="Points estimés par l'IA, ancrés sur une story de référence ; la taille est calculée par le code" />
            </span>
            <p className="small">{story.points_rationale}</p>
          </div>
          <div>
            <span className="label">INVEST</span>
            <span className="chips" style={{ marginTop: 8 }}>
              {INVEST.map((check) => {
                const passed = story.invest[check.name].passed;
                return (
                  <span key={check.name} className={`chip ${passed ? "chip-good" : "chip-po"}`}>
                    <Icon name={passed ? "check" : "close"} small />
                    {check.label}
                  </span>
                );
              })}
            </span>
            {investFailed.map((check) => (
              <p className="small" key={check.name}>
                <strong>{check.label}</strong> : {story.invest[check.name].note}
              </p>
            ))}
          </div>
          {story.split_suggestion.length > 0 && !needsSplit && (
            <div>
              <span className="label">Découpage proposé</span>
              <Slices story={story} />
            </div>
          )}
          <ListBlock label="Hypothèses" items={story.assumptions} />
          <ListBlock label="Questions ouvertes" items={story.open_questions} />
        </div>
      </details>

      {!closed && <RegenerateForm quickInstructions={quickInstructions} writing={writing} onWrite={onWrite} />}
    </>
  );
}

/** « Prête pour le sprint ? »: the API's verdict, its three checks as chips, and one main action. */
function Readiness({ version, closed, onCopy }: { version: StoryVersion; closed: boolean; onCopy: () => void }) {
  const { ready, reasons } = version.readiness;
  const investFailed = reasons.filter((reason) => reason.startsWith(INVEST_FAILED_PREFIX)).length;
  const checks = [
    { label: `Taille ${version.size ?? "?"}`, passed: !reasons.includes(NEEDS_SPLIT) && !reasons.includes(SIZE_UNKNOWN) },
    { label: `${version.story.acceptance_criteria.length} critères`, passed: !reasons.includes(CRITERIA_COUNT) },
    { label: `INVEST ${INVEST.length - investFailed} sur ${INVEST.length}`, passed: investFailed === 0 },
  ];
  return (
    <section className={`story-ready ${ready ? "ok" : "no"}`} aria-label="Prête pour le sprint ?">
      <span className="row" style={{ gap: 12 }}>
        <span className="label" style={{ color: "var(--ink)" }}>
          Prête pour le sprint ?
        </span>
        <span className={`verdict ${ready ? "ok" : "no"}`}>
          <Icon name={ready ? "check" : "alert"} />
          {ready ? "Prête" : "Pas encore"}
        </span>
        <span>{readinessLine(version)}</span>
      </span>
      <span className="chips">
        {checks.map((check) => (
          <span key={check.label} className={`chip ${check.passed ? "chip-good" : "chip-po"}`}>
            <Icon name={check.passed ? "check" : "close"} small />
            {check.label}
          </span>
        ))}
      </span>
      {reasons.includes(NEEDS_SPLIT) && version.story.split_suggestion.length > 0 && (
        <div className="slices">
          <span className="label">Découpage proposé · à créer dans Jira</span>
          <Slices story={version.story} />
          <span className="muted small">
            Une proposition : la story décrit toujours l'élément entier, elle reste « à découper » tant que l'élément n'est pas
            scindé.
          </span>
        </div>
      )}
      <span className="row">
        {ready ? (
          <button className="btn btn-dark" type="button" onClick={onCopy}>
            <Icon name="copy" />
            Copier en Markdown
          </button>
        ) : (
          <>
            {!closed && (
              <button className="btn btn-ai" type="button" onClick={focusInstruction}>
                <Icon name="spark" />
                Régénérer avec une consigne
              </button>
            )}
            <button className="btn" type="button" onClick={onCopy}>
              <Icon name="copy" />
              Copier en Markdown
            </button>
          </>
        )}
      </span>
    </section>
  );
}

function focusInstruction() {
  const input = document.getElementById(INSTRUCTION_INPUT_ID);
  input?.scrollIntoView({ behavior: "smooth", block: "center" });
  input?.focus({ preventScroll: true });
}

function Slices({ story }: { story: StoryDraft }) {
  return (
    <ol className="lst">
      {story.split_suggestion.map((slice, index) => (
        <li key={index}>
          <strong>{slice.title}</strong> · {slice.summary}
        </li>
      ))}
    </ol>
  );
}

function ListBlock({ label, items }: { label: string; items: string[] }) {
  return (
    <div>
      <span className="label">{label}</span>
      {items.length ? (
        <ul className="lst">
          {items.map((text, index) => (
            <li key={index}>{text}</li>
          ))}
        </ul>
      ) : (
        <p className="muted small">Aucune.</p>
      )}
    </div>
  );
}
