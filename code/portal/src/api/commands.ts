// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The commands the screens offer: they run synchronously (HLD §7.3), so the button says what runs, then a
// toast gives the result, its duration and its cost (plan, cross-cutting behaviour): the two batch
// commands, and writing an item's story (M20).
import { useMutation } from "@tanstack/react-query";

import { useToast } from "../components/Toast";
import { formatSeconds, formatUsd, plural } from "../lib/format";
import { storyOutcome } from "../lib/story";
import { ApiError, api } from "./client";
import { useRefreshAll } from "./queries";

const BUSY = 409;

async function timed<T>(run: () => Promise<T>): Promise<[T, number]> {
  const start = performance.now();
  const result = await run();
  return [result, performance.now() - start];
}

function refusal(error: unknown, busyText: string): string {
  if (error instanceof ApiError && error.status === BUSY) return busyText;
  return `La commande a échoué : ${error instanceof Error ? error.message : String(error)}`;
}

export function useAnalyseNow() {
  const toast = useToast();
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: () => timed(api.analyseNow),
    onSuccess: ([result, elapsed]) => {
      const { analyse } = result;
      const stored = Object.values(result.ingest).reduce((total, source) => total + source.stored, 0);
      const head = analyse.batch
        ? `${plural(analyse.analysed, "feedback analysé", "feedbacks analysés")}`
        : stored
          ? `${plural(stored, "feedback reçu", "feedbacks reçus")}, analysé${stored > 1 ? "s" : ""} au prochain passage`
          : "Rien de nouveau à analyser";
      toast(`${head} · ${formatSeconds(elapsed)} · ${formatUsd(analyse.cost_usd)}`);
      void refresh();
    },
    onError: (error) => toast(refusal(error, "Une analyse est déjà en cours : réessayez dans un instant.")),
  });
}

export function usePrioritiseNow() {
  const toast = useToast();
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: () => timed(api.prioritiseNow),
    onSuccess: ([result, elapsed]) => {
      const head = result.batch
        ? `Priorisation : ${plural(result.estimated, "élément ré-estimé", "éléments ré-estimés")} · classement recalculé`
        : "Priorisation : aucune preuve nouvelle, rien à ré-estimer";
      toast(`${head} · ${formatSeconds(elapsed)} · ${formatUsd(result.cost_usd)}`);
      void refresh();
    },
    onError: (error) => toast(refusal(error, "Une priorisation est déjà en cours : réessayez dans un instant.")),
  });
}

/** « Rédiger la story » and « Régénérer »: one writer call of 10 to 20 s, a new version or the reason why not. */
export function useWriteStory(featureId: string) {
  const toast = useToast();
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: (instruction: string | null) => timed(() => api.writeStory(featureId, instruction)),
    onSuccess: ([answer, elapsed]) => {
      toast(`${storyOutcome(answer)} · ${formatSeconds(elapsed)} · ${formatUsd(answer.cost_usd)}`);
      void refresh();
    },
    onError: (error) => toast(refusal(error, "Une rédaction est déjà en cours : réessayez dans un instant.")),
  });
}

/** « Validation PO » and « Retirer la validation PO »: the PO's decision on one version, no AI call. */
export function useStoryValidation(featureId: string) {
  const toast = useToast();
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: ({ version, validated }: { version: number; validated: boolean }) =>
      validated ? api.validateStory(featureId, version) : api.withdrawStoryValidation(featureId, version),
    onSuccess: (story) => {
      toast(story.validated_by_po_at ? `Version ${story.version} validée par le PO` : `Validation PO retirée de la version ${story.version}`);
      void refresh();
    },
    onError: (error) => toast(refusal(error, "La décision n'a pas pu être enregistrée : réessayez dans un instant.")),
  });
}
