// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The story page of one backlog item (M20): opened by « User story » in the item's panel; « Backlog » returns
// to the item with its panel open. The item in one line, then its story, or « Rédiger la story » when it
// has none. No list of stories: the backlog is the one list, its « Story » column says which have one.
// « Régénérer avec une consigne » takes the whole page for its form (owner, 2026-11-23); a new version brings
// the story back, a refused one keeps the form and its text.
import { useState } from "react";
import { Link, useParams } from "react-router";

import { useStoryValidation, useWriteStory } from "../../api/commands";
import { useFeature, useFeatureStories } from "../../api/queries";
import type { FeatureDetail } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ErrorBanner, Loading } from "../../components/States";
import { MOSCOW, STATUS, isClosed } from "../../lib/labels";
import { sprintName } from "../../lib/sprint";
import { RegenerateForm } from "./RegenerateForm";
import { StoryPanel } from "./StoryPanel";

export function StoryScreen() {
  const { featureId = "" } = useParams();
  const feature = useFeature(featureId);
  const stories = useFeatureStories(featureId);
  const write = useWriteStory(featureId);
  const validation = useStoryValidation(featureId);
  const [composing, setComposing] = useState<string | null>(null); // the form's first text; null: the story shows
  const failed = feature.isError || stories.isError;

  function regenerate(instruction: string) {
    write.mutate(instruction, {
      onSuccess: ([answer]) => {
        if (answer.outcome === "ok") setComposing(null);
      },
    });
  }

  if (composing !== null && feature.data && stories.data?.versions.length) {
    return (
      <main className="main narrow story-page">
        <RegenerateForm
          title={feature.data.title}
          fromVersion={stories.data.versions[0].version}
          initial={composing}
          quickInstructions={stories.data.quick_instructions}
          writing={write.isPending}
          onWrite={regenerate}
          onCancel={() => setComposing(null)}
        />
      </main>
    );
  }

  return (
    <main className="main narrow story-page">
      <Link className="back" to={`/backlog/${featureId}`}>
        <Icon name="left" small />
        Backlog
      </Link>
      {feature.isError && <ErrorBanner error={feature.error} retry={() => void feature.refetch()} />}
      {stories.isError && <ErrorBanner error={stories.error} retry={() => void stories.refetch()} />}
      {!failed && (feature.isPending || stories.isPending) && <Loading />}
      {feature.data && stories.data && (
        <>
          <ItemLine item={feature.data} />
          {stories.data.versions.length === 0 ? (
            <NoStory item={feature.data} writing={write.isPending} onWrite={() => write.mutate(null)} />
          ) : (
            <StoryPanel
              key={stories.data.versions[0].version} // a new version shows at once, the form emptied
              versions={stories.data.versions}
              quickInstructions={stories.data.quick_instructions}
              closed={isClosed(feature.data.status)}
              validating={validation.isPending}
              onCompose={setComposing}
              onValidate={(version, validated) => validation.mutate({ version, validated })}
            />
          )}
        </>
      )}
    </main>
  );
}

function ItemLine({ item }: { item: FeatureDetail }) {
  const moscow = item.moscow ? MOSCOW[item.moscow] : null;
  return (
    <div className="stack" style={{ gap: 6 }}>
      <span className="label">User story</span>
      <h1 className="h1">{item.title}</h1>
      <span className="chips">
        {/* the sprint first, as in the backlog's rows */}
        {item.target_sprint === null ? (
          <span className="chip chip-line">non planifié</span>
        ) : (
          <span className="chip chip-dark">{sprintName(item.target_sprint)}</span>
        )}
        {item.origin === "roadmap" && (
          <span className="chip chip-line">
            <Icon name="flag" small />
            Roadmap
          </span>
        )}
        {item.kind === "bug" && <span className="chip chip-bug">bug</span>}
        {moscow && <span className={`chip ${moscow.chip}`}>{moscow.label}</span>}
        <span className="muted small">statut : {STATUS[item.status].label}</span>
      </span>
    </div>
  );
}

function NoStory({ item, writing, onWrite }: { item: FeatureDetail; writing: boolean; onWrite: () => void }) {
  if (isClosed(item.status)) {
    return (
      <div className="story-empty">
        <span className="h2">Pas de story pour cet élément.</span>
        <span className="muted">Élément {STATUS[item.status].label} : plus de story à rédiger.</span>
      </div>
    );
  }
  return (
    <div className="story-empty">
      <span className="h2">Pas encore de story pour cet élément.</span>
      <span className="muted">
        {item.moscow === "must"
          ? "Les Must sont aussi rédigés par la rédaction automatique, quand elle est activée."
          : "Rédigez-la quand l'élément approche de son sprint."}
      </span>
      <button className={`btn btn-ai${writing ? " busy" : ""}`} type="button" onClick={onWrite} disabled={writing}>
        <Icon name="spark" />
        {writing ? "Rédaction en cours…" : "Rédiger la story"}
      </button>
      <span className="muted small">La story est vérifiée par le code avant d'être gardée.</span>
    </div>
  );
}
