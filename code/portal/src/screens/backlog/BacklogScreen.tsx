// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// Backlog (HLD-071, BRD-162 to BRD-168): customer requests ranked by the AI's estimates, the roadmap
// decided by the PO, and the next sprint with its budget and cut line. Every edit is staged and simulated
// at once (ranking and sprint from POST /backlog/simulation), then saved together with « Enregistrer »;
// nothing is stored before. The side panel (« Pourquoi ? », or the roadmap item's) is closed by default.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";

import { ApiError, api } from "../../api/client";
import { usePrioritiseNow } from "../../api/commands";
import { keys, useBacklog, useFeature, useRefreshAll, useThemes } from "../../api/queries";
import type { Backlog, Moscow, RiceName, Status } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ErrorBanner, Loading } from "../../components/States";
import { useToast } from "../../components/Toast";
import {
  asList,
  countChanges,
  discard,
  giveBack,
  setSprint,
  setStatus,
  setValue,
  stage,
  type StagedEdits,
} from "../../lib/edits";
import { plural } from "../../lib/format";
import { useSince } from "../../visit";
import { BACKLOG_LIST_ID, BacklogTable, type BacklogTab } from "./BacklogTable";
import { RoadmapItemForm } from "./RoadmapItemForm";
import { SprintCard } from "./SprintCard";
import { TradeOffCard } from "./TradeOffCard";
import { WhyPanel, type PanelActions } from "./WhyPanel";

export function BacklogScreen() {
  const { featureId = null } = useParams();
  const navigate = useNavigate();
  const since = useSince();
  const stored = useBacklog();
  const themes = useThemes();
  const detail = useFeature(featureId);
  const toast = useToast();
  const client = useQueryClient();
  const refreshAll = useRefreshAll();
  const prioritise = usePrioritiseNow();
  const [edits, setEdits] = useState<StagedEdits>({});
  const [simulated, setSimulated] = useState<Backlog | null>(null);
  const [tab, setTab] = useState<BacklogTab>("current");
  const [adding, setAdding] = useState(false);
  const [legend, setLegend] = useState(false);
  const simulate = useMutation({ mutationFn: api.simulate });
  const save = useMutation({ mutationFn: () => api.saveEdits(asList(edits), since) });
  const changes = countChanges(edits);

  /** Stage a new set: the API simulates it; a refused set is not staged and `refused` words why. */
  async function restage(next: StagedEdits, refused: (error: unknown) => string): Promise<Backlog | null> {
    if (countChanges(next) === 0) {
      setEdits({});
      setSimulated(null);
      return null;
    }
    try {
      const result = await simulate.mutateAsync(asList(next));
      setEdits(next);
      setSimulated(result);
      return result;
    } catch (error) {
      toast(refused(error));
      return null;
    }
  }

  // When the stored backlog moves while edits are staged (a scheduler run), simulate them again on it.
  const lastStored = useRef(stored.dataUpdatedAt);
  useEffect(() => {
    if (stored.dataUpdatedAt === lastStored.current) return;
    lastStored.current = stored.dataUpdatedAt;
    if (countChanges(edits) === 0) return;
    simulate.mutateAsync(asList(edits)).then(setSimulated, () => {
      setEdits({});
      setSimulated(null);
      toast("Le backlog a changé entre-temps : la simulation est annulée.");
    });
  }, [stored.dataUpdatedAt, edits, simulate, toast]);

  if (stored.isPending) {
    return (
      <main className="main">
        <Loading blocks={4} />
      </main>
    );
  }
  if (stored.isError) {
    return (
      <main className="main">
        <ErrorBanner error={stored.error} retry={() => void stored.refetch()} />
      </main>
    );
  }
  const view = simulated ?? stored.data;
  const storedView = stored.data;
  const item = featureId ? view.items.find((row) => row.id === featureId) ?? null : null;
  const storedItem = featureId ? storedView.items.find((row) => row.id === featureId) ?? null : null;
  const plainRefusal = (error: unknown) =>
    `Modification refusée : ${error instanceof ApiError ? error.message : String(error)}`;

  const actions: PanelActions = {
    setValue: async (id: string, name: RiceName, value: number, label: string, allowed: string) => {
      const before = view.items.find((row) => row.id === id)?.rank ?? null;
      const result = await restage(setValue(edits, id, name, value), () => `${label} : valeur refusée · échelle : ${allowed}`);
      const after = result?.items.find((row) => row.id === id)?.rank ?? null;
      if (result && before !== null && after !== null && before !== after) {
        toast(`Simulation : rang ${before} → ${after} · pas encore enregistré`);
      }
    },
    giveBack: (id: string, name: RiceName | "moscow") => void restage(giveBack(edits, id, name), plainRefusal),
    discard: (id: string, part: Parameters<typeof discard>[2]) => void restage(discard(edits, id, part), plainRefusal),
    setMoscow: (id: string, moscow: Moscow) => void restage(stage(edits, id, { moscow }), plainRefusal),
    setStatus: (id: string, status: Status, actualPoints?: number) =>
      void restage(setStatus(edits, id, status, actualPoints), plainRefusal),
    setSprint: (id: string, sprint: number | null) => void restage(setSprint(edits, id, sprint), plainRefusal),
  };

  function saveAll() {
    const count = changes;
    save.mutate(undefined, {
      onSuccess: (result) => {
        client.setQueryData(keys.backlog(since), result);
        setEdits({});
        setSimulated(null);
        void refreshAll();
        toast(`${plural(count, "modification enregistrée", "modifications enregistrées")} · verrouillées, « ajusté par le PO » · aucun appel IA`);
      },
      onError: (error) => toast(plainRefusal(error)),
    });
  }

  function cancelAll() {
    setEdits({});
    setSimulated(null);
    toast("Simulation annulée · rien n'a changé");
  }

  return (
    <>
      <main className="main">
        <div className="head">
          <div>
            <h1 className="h1">Backlog</h1>
            <p className="sub">
              La roadmap, décidée par vous ; les retours clients, classés par l'IA. Ouvrez un élément pour l'ajuster.
            </p>
          </div>
          <div className="row">
            <Legend open={legend} toggle={() => setLegend(!legend)} />
            <button className="btn" type="button" onClick={() => setAdding(!adding)} aria-expanded={adding}>
              <Icon name="plus" />
              Élément de roadmap
            </button>
            <button
              className={`btn btn-dark ${prioritise.isPending ? "busy" : ""}`}
              type="button"
              onClick={() => prioritise.mutate()}
              disabled={prioritise.isPending || changes > 0}
              title={changes > 0 ? "Enregistrez ou annulez la simulation avant de prioriser" : undefined}
            >
              <Icon name="play" />
              {prioritise.isPending ? "Priorisation en cours…" : "Prioriser maintenant"}
            </button>
          </div>
        </div>

        <SprintCard
          planning={view.planning}
          onOpen={(sprintTab) => {
            setTab(sprintTab);
            document.getElementById(BACKLOG_LIST_ID)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
          }}
        />

        {adding ? ( // the form under the sprints, the rest back after « Annuler » or « Ajouter »
          <RoadmapItemForm scales={storedView.scales} sprints={storedView.planning.choices} onDone={() => setAdding(false)} />
        ) : (
          <>
            <TradeOffCard
              view={view}
              stored={storedView}
              onPlan={(id) => void restage(setSprint(edits, id, view.planning.next.number), plainRefusal)}
              onSwap={(gainsId, waitsId) =>
                void restage(setSprint(setSprint(edits, gainsId, view.planning.next.number), waitsId, null), plainRefusal)
              }
            />

            <BacklogTable
              view={view}
              edits={edits}
              openId={featureId}
              tab={tab}
              onTab={setTab}
              onOpen={(id) => navigate(`/backlog/${id}`)}
              onPlan={(id, sprint) => void restage(setSprint(edits, id, sprint), plainRefusal)}
            />
          </>
        )}

        {changes > 0 && (
          <div className="savebar" role="region" aria-label="Modifications non enregistrées">
            <span className="t">
              <strong>{plural(changes, "modification non enregistrée", "modifications non enregistrées")}</strong> · classement et
              sprint recalculés en simulation. Rien n'est enregistré tant que vous ne validez pas.
            </span>
            <button className="btn btn-sm btn-ghost-dark" type="button" onClick={cancelAll} disabled={save.isPending}>
              Annuler
            </button>
            <button className="btn btn-sm btn-light" type="button" onClick={saveAll} disabled={save.isPending}>
              <Icon name="check" small />
              {save.isPending ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        )}
      </main>

      {featureId && (
        <WhyPanel
          key={featureId}
          item={item}
          storedItem={storedItem}
          detail={detail.data ?? null}
          detailError={detail.isError}
          edit={edits[featureId] ?? null}
          view={view}
          themes={themes.data ?? []}
          actions={actions}
          stagedChanges={changes}
          onClose={() => navigate("/backlog")}
        />
      )}
    </>
  );
}

function Legend({ open, toggle }: { open: boolean; toggle: () => void }) {
  return (
    <span className="legend">
      <button className="btn icon-btn" type="button" onClick={toggle} aria-label="Légende" aria-expanded={open}>
        <Icon name="help" />
      </button>
      {open && (
        <span className="pop" role="note">
          <span className="row">
            <span className="ai">
              <Icon name="spark" />
            </span>
            Estimé par l'IA, avec sa raison
          </span>
          <span className="row">
            <Icon name="equals" />
            Calculé par le code : score, rang, capacité
          </span>
          <span className="row">
            <span className="chip chip-po">ajusté par le PO</span>verrouillé pour les prochains passages
          </span>
          <span className="row">
            <span className="chip chip-pend">modifié</span>simulé, pas encore enregistré
          </span>
        </span>
      )}
    </span>
  );
}
