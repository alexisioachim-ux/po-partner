// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// The portal's one door to the backend: `/api/...`, proxied by nginx to the api process (same origin).
// Every function maps one route of LLD §23; errors carry the HTTP status and the API's message.
import type {
  AnalyseNowResult,
  Backlog,
  FeatureDetail,
  FeatureEdit,
  FeatureStories,
  Feedback,
  Overview,
  PrioritiseNowResult,
  RoadmapItemInput,
  StoryAnswer,
  StoryVersion,
  Theme,
} from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  return (await response.json()) as T;
}

/** The API's `detail` of a refused request, else its status text; shared with the stream client (M23). */
export async function errorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((item: { msg: string }) => item.msg).join(" · ");
  } catch {
    // not JSON: the status text says enough
  }
  return response.statusText;
}

function query(parameters: Record<string, string | number | null | undefined>): string {
  const entries = Object.entries(parameters).filter(([, value]) => value !== null && value !== undefined);
  return entries.length ? `?${new URLSearchParams(entries.map(([key, value]) => [key, String(value)]))}` : "";
}

const post = (body?: unknown): RequestInit => ({
  method: "POST",
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  overview: (since: string | null) => request<Overview>(`/overview${query({ since })}`),
  themes: () => request<Theme[]>("/themes"),
  feedbacksOfTheme: (themeId: string, limit: number) =>
    request<Feedback[]>(`/feedbacks${query({ theme: themeId, limit })}`),
  backlog: (since: string | null) => request<Backlog>(`/backlog${query({ since })}`),
  simulate: (edits: FeatureEdit[]) => request<Backlog>("/backlog/simulation", post(edits)),
  saveEdits: (edits: FeatureEdit[], since: string | null) =>
    request<Backlog>(`/backlog/edits${query({ since })}`, post(edits)),
  feature: (id: string) => request<FeatureDetail>(`/features/${id}`),
  addRoadmapItem: (item: RoadmapItemInput) => request<FeatureDetail>("/features", post(item)),
  analyseNow: () => request<AnalyseNowResult>("/commands/analyse-now", post()),
  prioritiseNow: () => request<PrioritiseNowResult>("/commands/prioritise-now", post()),
  featureStories: (id: string) => request<FeatureStories>(`/features/${id}/stories`),
  writeStory: (id: string, instruction: string | null) =>
    request<StoryAnswer>(`/features/${id}/stories`, post(instruction ? { instruction } : undefined)),
  validateStory: (id: string, version: number) =>
    request<StoryVersion>(`/features/${id}/stories/${version}/validation`, post()),
  withdrawStoryValidation: (id: string, version: number) =>
    request<StoryVersion>(`/features/${id}/stories/${version}/validation`, { method: "DELETE" }),
};
