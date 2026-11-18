# 05 · Build plan — 2 × 8 h

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Scope of the 16 hours: build, tests, deploy. Documentation and slides are a separate half-day each, mostly generated from the journal and the ADRs (see "Approach protocol").

## Definition of done (PoC)

- Deployed URL; `docker compose up` from a clean clone works; `make seed` loads the dataset.
- Three screens + assistant drawer; the 10-minute demo script runs end to end on the deployed URL.
- Unit tests green in CI; contract tests pass once live; one eval report committed.
- `JOURNAL.md` and `docs/decisions/` up to date.

## Day 1 — backend and agents (8 h)

| Slot | Deliverable | Claude Code does | You verify |
| --- | --- | --- | --- |
| 0:00–1:00 | Repo scaffold: `api/` (uv, FastAPI, SQLModel, `/health`), `compose.yml` with db, `CLAUDE.md` with the journal rule, CI (ruff + pytest) | scaffolding, Dockerfile, compose | `docker compose up` works; CI green |
| 1:00–2:00 | Dataset: `data/product-context.md`, `data/feedbacks.json` (60), `data/backlog.json` (10), `make seed` | generates feedbacks from the design with the planted structure | read all 60; fix tone; plant the traps by hand. This is business understanding |
| 2:00–3:30 | Agent runtime + `analyst` + `POST /analyze` + merge logic + unit tests | runtime, prompt v1, schema, guardrails, fixtures | run on 10 feedbacks; read the output line by line; adjust the prompt |
| 3:30–5:00 | `prioritizer` + `scoring.py` + `POST /prioritize` + `PATCH /features` + tests | prompt v1, schema, scoring, tests | check RICE math by hand on 3 items; check the loud-minority outcome |
| 5:00–6:00 | `writer` + `POST /features/{id}/story` + Markdown export + tests | prompt v1, schema, versioning | read 3 stories as a dev lead would |
| 6:00–7:15 | `assistant` tools + `POST /chat` SSE + conversation storage | tools, tool runner, SSE | curl the SSE; ask the two demo questions |
| 7:15–8:00 | Deploy v0 (api + db) on the VM with Caddy; journal entry; cut-line review | compose.prod, Caddyfile, make deploy | the URL answers `/health` and `/analyze` |

## Day 2 — portal, quality, deploy (8 h)

| Slot | Deliverable | Claude Code does | You verify |
| --- | --- | --- | --- |
| 0:00–2:30 | Portal scaffold (Vite, TS, Tailwind, shadcn, TanStack Query); Inbox + themes panel; Backlog table with "Pourquoi ?" and inline edit; Stories page | components, API client, Dockerfile (nginx) | click through with seeded data; French labels; no console errors |
| 2:30–3:30 | Assistant drawer with SSE streaming and step lines; suggested prompts; "Coût & latence" panel from `/runs` | SSE client, drawer | the two demo questions work in the UI |
| 3:30–4:30 | Evals: golden set (you annotate 20 feedbacks), `run_evals.py`, first report; prompt fixes | script, judge rubric | annotate the golden set yourself; read the report; decide prompt changes |
| 4:30–5:15 | n8n ingestion flow (webhook → normalise → `POST /feedbacks`) + "Simuler l'arrivée" button as fallback | workflow JSON, button | send one webhook; it appears in the Inbox |
| 5:15–6:15 | Full deploy (portal + api + db + caddy), seed prod, run the demo script once end to end, fix | compose.prod, nginx proxy | the full script on the deployed URL, timer in hand |
| 6:15–7:30 | Cherry on the cake if everything above is green, otherwise buffer | depends on the choice | demo beat 8–10 |
| 7:30–8:00 | Freeze: tag `v0.1`, journal, decisions, eval report committed, backup | tagging | `git status` clean; the URL works from your phone |

## Cut lines (in order, if late)

1. Cherry on the cake → mention it in the roadmap instead.
2. n8n flow → keep "Simuler l'arrivée" (same endpoint).
3. Evals → keep contract tests and one hand-written "what we verified" section.
4. Stories page editing → read-only + copy.
5. Assistant tools `prioritize` / `analyze` → read-only assistant (explain only).
6. Inline RICE edits → overrides through the assistant only.

Never cut: the three specialists, the Backlog "Pourquoi ?", the deployed URL, the journal.

## Approach protocol (feeds the 20 % "Démarche")

- `CLAUDE.md` in the repo tells Claude Code to append a `JOURNAL.md` entry at every step: time, step, what was delegated, what to verify, outcome, dead ends. You add one line per manual check ("vérifié : …").
- Decisions live in `docs/decisions/ADR-xxx.md` (copied from `06-decisions.md`, updated as they change). "Abandoned" is a valid status and a good story.
- Prompts are versioned in git; an eval report accompanies each prompt change that matters.
- `docs/dead-ends.md` from day 1, even for small ones ("tried one call for 60 feedbacks, too slow, chunked at 40").

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Live LLM latency in the demo | pre-analysed state; the live beat runs on 5 feedbacks only; prompt cache warm; every result stored, so any screen renders from the DB |
| API outage during the demo | every screen renders from stored runs; a recorded video of the live beat as a last resort |
| Refusal or odd output | structured outputs + guardrails + retry button; fallbacks on chat |
| Time overrun | the cut lines; a day-1 deploy of the API means something is always demoable |
| Dataset feels fake | you edit it by hand: names, companies, tone; one or two long messy emails |
| "Why not n8n / LangChain / Agent SDK / Managed Agents?" | ADR-001 and ADR-006 with the trade-offs |
