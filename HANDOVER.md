# Handover — PO Partner (Thiga Product Builder test), session of 2026-11-18

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Read `CLAUDE.md` first: it holds the working rules and the settled design. This file says where things stand and what comes next. Never read `../v1/` or notes outside `v2/` and `../instructions/`.

## What this is

A take-home for Thiga: build an AI agent that helps a Product Owner analyse customer feedback, prioritise features and write user stories; 30-minute jury session (10 min demo, 5 architecture, 5 approach, 10 questions). The product is **PO Partner**, for the fictional SaaS **Taskflow** and its PO **Camille**. Grading weights: business 20, approach 20, tech 15 (proportion), UX 15, completeness 10, presentation 20. The owner wants completeness (three live channels, admin screen, full portal) and a build of 2 × 8 h including tests and deploy; documentation and a French deck are separate.

## State of the documents (`docs/`)

| File | Status |
| --- | --- |
| `ARCHITECTURE.md` v0.3 | infrastructure only: 3 images (`backend`, `portal`, `postgres`), 4 processes (`backend` runs as `api` and `scheduler`), home AI server first, private Docker network, only `portal` exposed through an outbound tunnel, DevOps out of scope for v1, 8 infra ADRs |
| `HLD.md` v0.1 | the product: context, two flows one writer (services are the single writer; triggered by the scheduler or by API commands; no intent tables), backend layers, four agents, business flows, tables and keys (ER diagram, `ai_call` and `scheduler_run` tables), portal, administration with four rulebooks, 18 design ADRs |
| `README.md`, `01..07-*.md` | the working pack from the morning; superseded where overlapping; to fold into Business Requirements, LLD and Test book |
| `LLD.md` v0.1 | project, module layout, configuration, logging, database lifecycle, scheduler entry point, image, compose services, deploy loop, tests layout, error handling, schema (§12), settings store (§13); grows per module |
| `TEST_BOOK.md` v0.1 | how tests run (in the image, gating the deploy), unit and contract tables, verified by hand per module |
| missing | Business Requirements (rule 9 in CLAUDE.md: five documents, scopes never mixed) |

Design decisions still **proposed** (owner's call): D-09 React/Vite portal; I-04 Cloudflare Access for the jury, I-07 memory limits. Agreed on 2026-11-18 evening: D-01 (Claude Python SDK directly; no Managed Agents, no Agent SDK, no framework), D-02, D-03, D-10, D-18, plus new D-19 (pseudonymisation), I-09 (everything runs on the server), I-10 (`create_all`). Everything else is agreed.

## Done today

- Git in `v2/`, branch `main`. Morning: one commit (`a14b6d0`). Evening, on the owner's request: three commits (repository structure, dev process and plans; M0 sandbox, compose and deploy; M1 backend scaffold with LLD and Test book), copyright line included; a fourth commit (`b0fdc64`) for M2 with the enumerations move and the documents, a fifth for M3. Commit only when the owner asks.
- Repository structured (17:10): `docs/`, `plans/`, `backend/`, `portal/`, `tests/`, `evals/`, `scripts/`, `private/` (gitignored; holds `.env`, mode 600; the scripts read `private/.env`). `CLAUDE.md` gained the layout table and the development process: code on the Mac, everything runs on the server in our own compose sandbox, never on the Mac. `JOURNAL.md` started. High-level plan for Part 1 in `plans/airtable-ingest-processing/PLAN.md`, status draft, seven open points at its end.
- **Airtable** (channel "comments", in-app feedback and NPS): base `Taskflow feedback` (`appDJUzPlXbE6lpqT`), table `comments` with `author_name` (primary), `email`, `plan`, `role`, `area`, `nps_score`, `comment`, `created_time`; five sample records; public form "Votre avis sur Taskflow", French labels, `comment` required, **password-protected** (the owner holds the password): https://airtable.com/appDJUzPlXbE6lpqT/pagGUrmjDOqwoJChd/form
- Personal access token `po-copilot` (old name, harmless): scopes `data.records:read/write`, `schema.bases:read/write`, access limited to this base. Stored in `v2/private/.env` (folder gitignored, file mode 600) as `AIRTABLE_TOKEN`, with `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE` (name, bootstrap script), `AIRTABLE_TABLE_ID` (product), `AIRTABLE_FORM_URL`. Never print it.
- `scripts/airtable_bootstrap.py` (idempotent: fields + samples) runs with `python3 -I` from `v2/`. The former `airtable_fetch_check.py` is replaced by the connector and its live test (`tests/contract/test_airtable_live.py`, M3).
- Airtable auto-started a free 14-day Teams trial at sign-up; it reverts to Free, no payment.

## Environment facts

- Mac: M1, 8 GiB, no Docker, no Ollama. It is the client, never the host.
- Home AI server `sceaux-ai-srv`: `ssh -i ~/.ssh/marketplace_apps_dunewind_ai -o IdentitiesOnly=yes aioachim@192.168.25.110` (one careful attempt, fail2ban active). 12 cores, 30 GiB (16 available), 49 GB free disk at 77 %, Docker Compose, 24 containers of other products, Ollama with qwen2.5:14b and bge-m3 resident, Tailscale installed. Our sandbox since 2026-11-18: `/opt/po-partner`, compose project `po_partner`, `postgres` running; deploy with `scripts/deploy.sh`. Inventory of 2026-11-18 (Ubuntu 26.04, Docker 29.5.2, Compose v5.1.4, products in `/opt/<name>` owned by `aioachim` with `/opt` root-owned, `pgvector/pgvector:pg16` present, port 8300 free, uv absent) in `plans/airtable-ingest-processing/00-server-sandbox-deploy-loop.md`. Sibling project `/opt/dunewind-mail` has reusable patterns (IMAP service, 60 s idempotent worker, settings table, provenance quotes, embedder config) — read for inspiration only, copy nothing without asking.
- Chrome extension "Browser 4" is the one on this Mac.

## Next steps, in order

1. Owner's call on committing the pending changes and creating the private GitHub repository.
2. Part 1 plan confirmed, M0 done (`plans/airtable-ingest-processing/00-server-sandbox-deploy-loop.md`: sandbox, deploy script, postgres up). M1 done (`01-backend-scaffold.md`: backend image, config, JSON logging, scheduler plumbing check, 10 tests gating the deploy). M2 done (`02-schema-and-repository.md`: ten tables, `prepare_database`, settings store seeded from `backend/defaults/`). **Uncommitted** since the three commits. M3 done and committed (`03-airtable-source.md`: `SourceItem`, `AirtableSource`, offline tests on recorded responses, live test on the server). Next: M4 ingest service plan, then M5 → M10, one at a time, each confirmed before its code. The Claude API key arrives at M5.
3. Write Business Requirements, LLD and Test book from the working pack (LLD and Test book grow module by module from step 2); delete `01..07` once folded; keep `docs/README.md` as the index.
4. Set up the two other channels: Gmail test mailbox (IMAP, app password) and Jira Service Management free plan (project SUP, API token). Same pattern as Airtable: credentials in `private/.env` first, later in the encrypted `settings` table.
5. Build day 1: Part 1 (scaffold, compose, Airtable source, runtime, analyst, merge, scheduler; deploy `postgres` + `scheduler`), then Gmail and Jira sources, prioritizer and writer, scoring, the `api` process; all on the home server.
6. Build day 2: portal (React, Vite, TypeScript, four screens and the assistant drawer), assistant with read and command tools over SSE, admin screen, evals, tunnel for the jury, full demo run.
7. Last: the cherry on the cake (shortlist in `docs/07-cherry-options.md`; privacy gate with an EU model was the leading option, embeddings ride on the same decision).

## Lessons from today (avoid re-learning)

- Mermaid: quote any label containing `:` or `/`, or the block does not render.
- Airtable API: `createdTime` fields are created without options; a token with scopes but no base access returns 403 on every base endpoint; field type changes and deletions are not possible through the API (UI only).
- The owner wants sharp answers, no volumes, and decides stack questions; proposals are listed as "proposed" until confirmed.
