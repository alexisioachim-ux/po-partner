# Plan — Part 1: Airtable ingest and processing

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Status: **confirmed**, 2026-11-18 (the ten points of the table at the end decided by the owner). Module plans follow in this folder as `NN-<module>.md`, one at a time, each confirmed before its code.

## Goal

A comment submitted on the Airtable form becomes, within one scheduler interval, a `feedback` row with its analysis, themes and feature evidence in Postgres on the home server, traced by an `ai_call` and a `scheduler_run` row. No raw text and no identity stored. Flow A, from the timer to the merge, for one channel.

## In and out of scope

| In | Out (later parts) |
| --- | --- |
| scheduler process, Airtable source, ingest, analyst, guardrails, merge, the tables they touch, `settings` seeded with defaults, tests and evals, deploy of `postgres` + `scheduler` on the server | prioritizer, writer, `api` process, portal, assistant, Gmail and Jira sources, admin screen, encrypted credentials (the Airtable token comes from `.env` in this part), tunnel |

## What done looks like (checked on the server)

1. `docker compose up -d` starts `postgres` and `scheduler` in our sandbox; a `scheduler_run` row appears every `SCHEDULER_INTERVAL_SECONDS`.
2. A form submission is, after the next run, a `customer` row (pseudonymous key, segment from the plan) and a `feedback` row (`source=airtable`, `source_ref`, link, `received_at`, status `ingested`), and the Airtable cursor has advanced. The comment text is nowhere in the database or the logs.
3. The analyse step of the same run fills `feedback.analysis`, writes `theme`, `feedback_theme`, `feature` and `feature_feedback` rows with scrubbed quotes, sets status `analysed`, and records one `ai_call` row (tokens, cache reads, cost, latency) linked to the run.
4. Idempotent and restart-safe: the same records never create a second row (`source_ref` unique); a failed analysis leaves the feedbacks `ingested` for the next run; the cursor moves only with a committed ingest.
5. Tests pass inside the `backend` image on the server: unit (scrub, pseudonymise, merge, trend, cursor), contract (Airtable source on a recorded fixture), eval (analyst on a synthetic French set: coverage, valid enums, no identity in quotes, duplicates merged).
6. Documents updated: LLD created with the module layout and schemas of this part, Test book created, Architecture §5 for the new keys, HLD only if a flow changed. One journal entry per module.

## Modules, in build order

| # | Module | Delivers | Depends on |
| --- | --- | --- | --- |
| M0 | Server sandbox and deploy loop | read-only inventory of the server (used ports, disk, Docker version, where sibling products live); workspace directory; `scripts/deploy.sh` (rsync, build, tests, up); compose with `postgres` only, network `po_partner`, memory limits; server `.env` placed by hand | SSH access |
| M1 | Backend scaffold | `pyproject.toml` (uv, Python 3.12) at the root; package `backend/` with the layer folders; `backend/config.py`, every value from the environment; JSON logging that never carries raw text; `backend/Dockerfile`; `python -m backend.scheduler` writes one `scheduler_run` row and exits; tests run in the image | M0 |
| M2 | Schema and repository | SQLModel tables of this part: `customer`, `feedback`, `theme`, `feedback_theme`, `feature`, `feature_feedback`, `ai_call`, `scheduler_run`, `source_cursor`, `settings`; schema created at startup; `settings` seeded from default files (model and effort per agent, batch size, quote length, price per model, the `product-context` and `analysis-rules` rulebooks); repository functions | M1 |
| M3 | Airtable source | `backend/sources/airtable.py`: `fetch_since(cursor)` and `fetch_by_refs(refs)` returning `SourceItem` (source_ref, received_at, link, plan, role, area, nps; author, email and text held in memory only); pagination; contract test on a recorded fixture; the existing script stays as the live check | M1 |
| M4 | Ingest service | `backend/services/ingest.py`: per source, fetch from the cursor, upsert `customer` (HMAC of the email, else of the author, with `PSEUDONYM_SECRET`; segment from the plan), insert `feedback` when `source_ref` is new, advance the cursor in the same transaction | M2, M3 |
| M5 | Agent runtime | `backend/agents/runtime.py`: one function `ai_call(agent, system_blocks, user_content, output_schema)` on the Claude Python SDK with structured outputs and Pydantic; cache control on the system blocks; model and effort from settings; cost from the price table in settings; one `ai_call` row per call, linked to the run | M2 |
| M6 | Analyst agent | `backend/agents/analyst/` as files: `prompt.md`, `schema.py`, `agent.py`. Input: up to `batch_size` feedbacks re-read from the source by reference, theme vocabulary, existing feature titles, the two rulebooks. Output per HLD §6. Default rulebooks written for Taskflow, in French | M5 |
| M7 | Guardrails, merge, analyse service | `backend/domain/guardrails.py` (coverage, enums, quote length, scrub of names, emails, companies) and `backend/domain/merge.py` (candidate to feature by normalised title or analyst reference, evidence links, theme counts per week and trend), pure and unit-tested; `backend/services/analyse.py` orchestrates under an advisory lock | M4, M6 |
| M8 | Scheduler loop | `backend/scheduler/__main__.py`: every interval one `scheduler_run` row; steps ingest then analyse; errors recorded per step without stopping the loop; clean stop on SIGTERM | M4, M7 |
| M9 | Tests and eval | unit and contract complete; `evals/analyst/`: 12 to 15 synthetic French feedbacks with behavioural traps (duplicate, loud minority, bug inside a request, praise), scored on coverage, enum validity, absence of identity, merge of duplicates; Test book created | M7 |
| M10 | Deploy and verify | compose with `postgres` + `scheduler` on the server; live submissions through the form; SQL checks of done items 1 to 4; cost per feedback noted; journal | M8, M9 |

Rough effort: M0–M2 3 h, M3–M4 2 h, M5–M7 3 h, M8 1 h, M9–M10 2 h. M0, M1, M2, M5 and M8 are foundations every later part reuses; only M3, M4, M6 and M7 are specific to Airtable and analysis.

## Configuration of this part

Environment (`.env` on the server; `private/.env` on the Mac for the scripts): `ANTHROPIC_API_KEY`, `DATABASE_URL`, `POSTGRES_PASSWORD`, `SCHEDULER_INTERVAL_SECONDS`, `PSEUDONYM_SECRET`, `AIRTABLE_TOKEN`, `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE`, `AIRTABLE_FORM_URL`, `LOG_LEVEL`.
Settings table, seeded, editable from the admin screen in a later part: model and effort per agent, `batch_size`, `quote_max_chars`, price per model, the rulebooks. No literal anywhere else.

## Risks

- An `ANTHROPIC_API_KEY` with credit is a prerequisite for M5: the subscription sign-in used in v1 covers the Agent SDK, not the Messages API. To check before M5.
- Airtable `IS_AFTER` on the cursor skips a record created in the same second as the last one read; covered by the unique `source_ref` and by setting the cursor to the last item's time, checked by a contract test.
- Server disk at 77 %: slim images, nothing pruned by us; measured in M0.
- Structured output with a large schema on a batch of 40: start with the schema, measure, lower `batch_size` through settings if needed.

## Open points, decided 2026-11-18

| # | Point | Decision |
| --- | --- | --- |
| 1 | D-01, D-02, D-03, D-10 | agreed (HLD §13) |
| 2 | D-18 synthetic dataset | agreed (HLD §13) |
| 3 | Schema creation | `create_all` at startup; a migration tool with the first schema change that must keep live data (I-10) |
| 4 | Tests on the server | inside the `backend` image through compose; nothing installed on the host (I-09) |
| 5 | Pseudonymisation | HMAC-SHA256 of the email, else of the author name, keyed by `PSEUDONYM_SECRET`; neither value stored (D-19) |
| 6 | Server workspace | decided in M0 after the inventory, following the host's convention for products |
| 7 | Prompt language | prompts in English, outputs in French (D-11) |
