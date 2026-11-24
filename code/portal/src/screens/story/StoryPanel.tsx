// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// One item's story (M20, BRD-120 to BRD-125): « Prête pour le sprint ? » first, its verdict and reasons from
// the API; then the version chosen in « Version » (the latest unless the PO picks an older one, read-only),
// its criteria, its details folded (opened by themselves when an INVEST check fails), and « Régénérer avec
// une consigne », which opens the form alone on the page and always starts from the latest version.
import { useState } from "react";

import type { StoryDraft, StoryVersion } from "../../api/types";
import { AiMark, Icon } from "../../components/Icon";
import { useToast } from "../../components/Toast";
import { copyText } from "../../lib/clipboard";
import { INVEST } from "../../lib/labels";
import { readinessLine, versionLabel } from "../../lib/story";

const NEEDS_SPLIT = "needs_split";
const SIZE_UNKNOWN = "size_unknown";
const CRITERIA_COUNT = "criteria_count";
const INVEST_FAILED_PREFIX = "invest_";

export function StoryPanel({
  versions,
  quickInstructions,
  closed,
  validating,
  onCompose,
  onValidate,
}: {
  versions: StoryVersion[]; // latest first
  quickInstructions: string[];
  closed: boolean; // discarded or delivered: read-only
  validating: boolean; // a « Validation PO » decision is being saved
  onCompose: (initial: string) => void; // opens « Régénérer avec une consigne », empty or with a quick instruction
  onValidate: (version: number, validated: boolean) => void; // « Validation PO » or its withdrawal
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
      <Readiness
        version={shown}
        closed={closed}
        canDecide={latest && !closed}
        validating={validating}
        onCopy={() => void copy()}
        onCompose={() => onCompose("")}
        onValidate={(validated) => onValidate(shown.version, validated)}
      />

      <section className="card stack" style={{ gap: 12 }}>
        <div className="spread">
          <span className="version-pick">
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
          <p className="instruction">
            <Icon name="comment" small />
            <span>Consigne du PO : « {shown.instruction} »</span>
          </p>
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

      {!closed && (
        <section className="card stack" style={{ gap: 10 }}>
          <h2 className="h2">Régénérer avec une consigne</h2>
          <button className="compose-open" type="button" onClick={() => onCompose("")}>
            Écrire une consigne pour une nouvelle version…
          </button>
          {quickInstructions.length > 0 && (
            <div className="row">
              <span className="muted small">Consignes rapides :</span>
              {quickInstructions.map((quick) => (
                <button key={quick} className="btn btn-sm" type="button" onClick={() => onCompose(quick)}>
                  {quick}
                </button>
              ))}
            </div>
          )}
        </section>
      )}
    </>
  );
}

/**
 * « Prête pour le sprint ? »: the API's verdict, its three checks as chips, and one main action. On the latest
 * version of an open item, the PO decides: « Validation PO » when code's checks hold it back, « Retirer la
 * validation PO » once given; the checks that failed stay shown (BRD-201).
 */
function Readiness({
  version,
  closed,
  canDecide,
  validating,
  onCopy,
  onCompose,
  onValidate,
}: {
  version: StoryVersion;
  closed: boolean;
  canDecide: boolean;
  validating: boolean;
  onCopy: () => void;
  onCompose: () => void;
  onValidate: (validated: boolean) => void;
}) {
  const { ready, validated_by_po: byPo, reasons } = version.readiness;
  const state = byPo ? "po" : ready ? "ok" : "no";
  const investFailed = reasons.filter((reason) => reason.startsWith(INVEST_FAILED_PREFIX)).length;
  const checks = [
    { label: `Taille ${version.size ?? "?"}`, passed: !reasons.includes(NEEDS_SPLIT) && !reasons.includes(SIZE_UNKNOWN) },
    { label: `${version.story.acceptance_criteria.length} critères`, passed: !reasons.includes(CRITERIA_COUNT) },
    { label: `INVEST ${INVEST.length - investFailed} sur ${INVEST.length}`, passed: investFailed === 0 },
  ];
  return (
    <section className={`story-ready ${state}`} aria-label="Prête pour le sprint ?">
      <span className="row" style={{ gap: 12 }}>
        <span className="label label-ink">
          Prête pour le sprint ?
        </span>
        <span className={`verdict ${state}`}>
          <Icon name={ready ? "check" : "alert"} />
          {byPo ? "Validation PO" : ready ? "Prête" : "Pas encore"}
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
          <>
            <button className="btn btn-dark" type="button" onClick={onCopy}>
              <Icon name="copy" />
              Copier en Markdown
            </button>
            {byPo && canDecide && (
              <button className="btn btn-sm" type="button" onClick={() => onValidate(false)} disabled={validating}>
                Retirer la validation PO
              </button>
            )}
          </>
        ) : (
          <>
            {!closed && (
              <button className="btn btn-ai" type="button" onClick={onCompose}>
                <Icon name="spark" />
                Régénérer avec une consigne
              </button>
            )}
            {canDecide && (
              <button
                className="btn btn-po"
                type="button"
                onClick={() => onValidate(true)}
                disabled={validating}
                title="Vous jugez la story prête malgré les contrôles ; ils restent affichés"
              >
                <Icon name="check" />
                Validation PO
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
