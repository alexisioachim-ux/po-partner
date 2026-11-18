# CLAUDE.md — v2 (PO Copilot, Thiga Product Builder test)

Scope: everything under `v2/`. Never read `v1/` or notes outside `v2/` and `instructions/`.

## Working rules (from the owner)

1. **KISS and robust.** The simplest design that works and survives a demo. Proportionate to the need; the jury grades proportion.
2. **Never over-engineer.** No framework, queue, worker or abstraction before a concrete need exists. Roadmap items stay in the documentation, not in the code.
3. **Never hardcode.** Models, effort levels, scheduler interval, batch sizes, credentials, scales and thresholds come from config (`.env`, product context), never from literals in code or prompts.
4. **Never tip the balance.** No prompt line, rule, fixture or code path written to make one specific case, test or demo beat pass. Fix the general behaviour or report the limitation.
5. **Conversation style.** Sharp, to the point. Elaborate only when asked. No volumes.
6. **Commits.** Commit code and documentation only when explicitly asked.
7. **Code quality.** Super-structured, clear, readable, no duplicates. One responsibility per module, one implementation per behaviour (portal and chat share the same service functions), names that say what they do, no clever code. A jury member must read the pipeline in twenty minutes.
8. **Naming.** Functions, modules, tables and fields are named for what they are, readable without context: `ai_call` not `run`, `scheduler_run` not `tick`, `fetch_since` not `poll`. Singular table names, snake_case everywhere in Python and SQL, no abbreviations the jury would have to decode. A name that needs a comment is wrong.
9. **Documentation, always up to date, scopes never mixed.** Five documents, each with its own file:
   - Business Requirements — the PO's problem, jobs, capabilities, acceptance of the PoC
   - Architecture — infrastructure only: images, processes, host, networking, access control, configuration, operations, infrastructure decisions
   - HLD — the product with a progressive zoom (context → flows → layers → agents), business flows, data, portal, administration, design decisions
   - LLD — modules, functions, schemas, config, error handling, runtime details
   - Test book — unit, contract, evals, demo script checks, what was verified by hand
   Any change in code or decision updates the matching document in the same turn. Never put LLD detail in Architecture, never put requirements in HLD.

## Current design (settled in session, 2026-11-18)

- **Two flows, one writer.** A = everything that changes product data, run by the service layer, triggered by the scheduler (ingest, batch analysis, automatic follow-ups) or by API commands (override, write story, prioritise now). B = reads and the assistant. One public API. Three images (`backend`, `portal`, `postgres`), four processes (`backend` runs as `api` and as `scheduler`). No intent tables: commands call services in-process; Postgres advisory locks between the two processes.
- **Four agents, files not frameworks.** `analyst`, `prioritizer`, `writer` in the service layer as single structured calls (`messages.parse`, Pydantic). `assistant` in the API as a tool-runner chat with read tools and command tools. One shared runtime.
- **LLM for judgment, code for arithmetic.** Claude estimates RICE inputs with rationales; `scoring.py` computes score, rank, capacity. Merge and guardrails in code.
- **Channels, polled by A, no n8n (parked).** Email: Gmail over IMAP. Tickets: Jira Service Management REST. Comments and NPS: Airtable form REST. One `fetch_since(cursor)` per source.
- **Data minimisation.** Raw content stays in the sources. We store `source_ref`, pseudonymous customer key, segment, dates, and derived data only. Short quotes scrubbed of names, emails, companies. `ai_call` rows store output and usage, never the input prompt. Logs never carry raw text.
- **Model policy.** `claude-opus-5-5`, effort per agent from config. Structured outputs for specialists, prompt caching on system blocks, every call recorded as an `ai_call` row (tokens, cache reads, cost, latency).
- **Language.** French for everything the jury sees (UI, dataset, final documents). English for code, identifiers, ADRs, journal.
- **Not in the PoC.** n8n, embeddings, Batches API, Managed Agents, auth, vector search. Each has a roadmap line with a trigger.

## Where things live

- `v2/architecture/ARCHITECTURE.md` and `HLD.md` — current. The older pack (README + 01..07) is superseded where they overlap and will be folded into Business Requirements, LLD and Test book.
- Build repository (to be created): `backend/` (domain, agents, sources, services, repository, api, scheduler), `portal/`, `tests/`, `evals/`, `docs/`, `JOURNAL.md`.

## Journal rule (build phase)

Append a `JOURNAL.md` entry at every step: time, step, what was delegated to Claude Code, what the owner must verify, outcome, dead ends. The jury grades the path.
