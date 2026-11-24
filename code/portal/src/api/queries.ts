// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// What each screen reads, through TanStack Query: polled every `portal.refresh_seconds` (a setting the
// overview carries), cached, refreshed at once after a command. No websocket (plan, cross-cutting).
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { useSince } from "../visit";
import { assistantApi } from "./assistant";
import { api } from "./client";
import type { Overview } from "./types";

const FIRST_REFRESH_MS = 10_000; // until the overview has answered with the PO's setting
const THEME_FEEDBACKS_SHOWN = 3;

export const keys = {
  overview: (since: string | null) => ["overview", since] as const,
  themes: ["themes"] as const,
  themeFeedbacks: (themeId: string) => ["feedbacks", "theme", themeId] as const,
  backlog: (since: string | null) => ["backlog", since] as const,
  feature: (id: string) => ["feature", id] as const,
  stories: (id: string) => ["stories", id] as const,
  conversations: ["conversations"] as const,
};

function refreshMs(overview: Overview | undefined): number {
  return overview ? overview.refresh_seconds * 1000 : FIRST_REFRESH_MS;
}

export function useOverview() {
  const since = useSince();
  return useQuery({
    queryKey: keys.overview(since),
    queryFn: () => api.overview(since),
    refetchInterval: (query) => refreshMs(query.state.data),
  });
}

/** The polling interval the PO set, read from the overview every screen loads. */
function useRefreshMs(): number {
  const since = useSince();
  const client = useQueryClient();
  return refreshMs(client.getQueryData<Overview>(keys.overview(since)));
}

export function useThemes() {
  const interval = useRefreshMs();
  return useQuery({ queryKey: keys.themes, queryFn: api.themes, refetchInterval: interval });
}

export function useThemeFeedbacks(themeId: string | null) {
  const interval = useRefreshMs();
  return useQuery({
    queryKey: keys.themeFeedbacks(themeId ?? ""),
    queryFn: () => api.feedbacksOfTheme(themeId!, THEME_FEEDBACKS_SHOWN),
    enabled: themeId !== null,
    refetchInterval: interval,
  });
}

export function useBacklog() {
  const since = useSince();
  const interval = useRefreshMs();
  return useQuery({
    queryKey: keys.backlog(since),
    queryFn: () => api.backlog(since),
    refetchInterval: interval,
  });
}

export function useFeature(id: string | null) {
  const interval = useRefreshMs();
  return useQuery({
    queryKey: keys.feature(id ?? ""),
    queryFn: () => api.feature(id!),
    enabled: id !== null,
    refetchInterval: interval,
  });
}

/** The story page: every version of the item's story and the PO's quick instructions (M20). */
export function useFeatureStories(id: string) {
  const interval = useRefreshMs();
  return useQuery({ queryKey: keys.stories(id), queryFn: () => api.featureStories(id), refetchInterval: interval });
}

/** The assistant's past chats (M26), read each time the drawer's history opens; not polled. */
export function useConversations() {
  return useQuery({ queryKey: keys.conversations, queryFn: assistantApi.conversations });
}

/** After a command, everything it may have changed is read again at once. */
export function useRefreshAll() {
  const client = useQueryClient();
  return () => client.invalidateQueries();
}
