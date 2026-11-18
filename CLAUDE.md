# CLAUDE.md — v2 (PO Partner, Thiga Product Builder test)

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Scope: everything under `v2/`. Never read `v1/` or notes outside `v2/` and `instructions/`.

## Working rules (from the owner)

1. **KISS and robust.** The simplest design that works and survives a demo. Proportionate to the need; the jury grades proportion.
2. **Never over-engineer.** No framework, queue, worker or abstraction before a concrete need exists. Roadmap items stay in the documentation, not in the code.
3. **Never hardcode.** Models, effort levels, scheduler interval, batch sizes, credentials, scales and thresholds come from config (`.env`, product context), never from literals in code or prompts.
4. **Never tip the balance.** No prompt line, rule, fixture or code path written to make one specific case, test or demo beat pass. Fix the general behaviour or report the limitation.
5. **Conversation style.** Sharp, to the point. Elaborate only when asked. No volumes.
6. **Commits.** Commit code and documentation only when explicitly asked.
7. **Code quality.** Super-structured, clear, readable, no duplicates. One responsibility per module, one implementation per behaviour (portal and chat share the same service functions), names that say what they do, no clever code. A jury member must read the pipeline in twenty minutes. Module and function docstrings say what the code is for; comments explain the why where the code cannot; no comment restates the code.
8. **Naming.** Functions, modules, tables and fields are named for what they are, readable without context: `ai_call` not `run`, `scheduler_run` not `tick`, `fetch_since` not `poll`. Singular table names (`settings`, the configuration store, is the one accepted exception, owner's decision of 2026-11-18), snake_case everywhere in Python and SQL, no abbreviations the jury would have to decode. A name that needs a comment is wrong.
9. **Documentation, always up to date, scopes never mixed.** Five documents, each with its own file:
   - Business Requirements — the PO's problem, jobs, capabilities, acceptance of the PoC
   - Architecture — infrastructure only: images, processes, host, networking, access control, configuration, operations, infrastructure decisions
   - HLD — the product with a progressive zoom (context → flows → layers → agents), business flows, data, portal, administration, design decisions
   - LLD — modules, functions, schemas, config, error handling, runtime details
   - Test book — unit, contract, evals, demo script checks, what was verified by hand
   Any change in code or decision updates the matching document in the same turn. Never put LLD detail in Architecture, never put requirements in HLD.
10. **Step by step.** One module at a time: plan, owner confirms, code, tests, documents, journal. No code before its plan is confirmed, no two modules in flight.
11. **Copyright.** Every file carries `Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.` Code, config and scripts: a comment on line 1 (after the shebang if any). Markdown: an italic line right under the title. Generated files (`uv.lock`) and JSON excepted. Ruff checks Python files (`CPY001`); the rest is checked by eye at review.

## Current design (settled in session, 2026-11-18)

- **Two flows, one writer.** A = everything that changes product data, run by the service layer, triggered by the scheduler (ingest, batch analysis, automatic follow-ups) or by API commands (override, write story, prioritise now). B = reads and the assistant. One public API. Three images (`backend`, `portal`, `postgres`), four processes (`backend` runs as `api` and as `scheduler`). No intent tables: commands call services in-process; Postgres advisory locks between the two processes.
- **Four agents, files not frameworks.** `analyst`, `prioritizer`, `writer` in the service layer as single structured calls (`messages.parse`, Pydantic). `assistant` in the API as a tool-runner chat with read tools and command tools. One shared runtime.
- **LLM for judgment, code for arithmetic.** Claude estimates RICE inputs with rationales; `scoring.py` computes score, rank, capacity. Merge and guardrails in code.
- **Channels, polled by A, no n8n (parked).** Email: Gmail over IMAP. Tickets: Jira Service Management REST. Comments and NPS: Airtable form REST. One `fetch_since(cursor)` per source.
- **Data minimisation.** Raw content stays in the sources. We store `source_ref`, pseudonymous customer key, segment, dates, and derived data only. Short quotes scrubbed of names, emails, companies. `ai_call` rows store output and usage, never the input prompt. Logs never carry raw text.
- **Model policy.** `claude-opus-5-5`, effort per agent from config. Structured outputs for specialists, prompt caching on system blocks, every call recorded as an `ai_call` row (tokens, cache reads, cost, latency).
- **Language.** French for everything the jury sees (UI, dataset, final documents). English for code, identifiers, ADRs, journal.
- **Not in the PoC.** n8n, embeddings, Batches API, Managed Agents, auth, vector search. Each has a roadmap line with a trigger.

## Repository layout (`v2/` is the repository root)

| Path | Holds | Versioned |
| --- | --- | --- |
| `CLAUDE.md` | these rules; Claude Code reads it at the root | yes |
| `JOURNAL.md` | the build journal (rule below) | not for now (owner's decision, 2026-11-18); back in git before delivery |
| `code/` | everything that runs, and the only folder the deploy syncs: `backend/` (Python package, Dockerfile inside), `portal/`, `scripts/`, `tests/`, `compose.yaml`, `pyproject.toml`, `uv.lock`, `.env.example`. `code/` is the Python project root and the Docker build context | yes |
| `code/tests/automatic/` | the build's tests, grown with each module: `unit/`, `contract/` (gate every deploy), `live/` and `evals/` (on demand, by path) | yes |
| `code/tests/functional/` | the owner's functional tests; the build never writes here | yes |
| `docs/` | the five documents of rule 9 and nothing else: `ARCHITECTURE.md`, `HLD.md`, `LLD.md`, `TEST_BOOK.md`, Business Requirements to come | yes |
| `plans/` | `README.md` (conventions), `HANDOVER.md` (where things stand), one folder per part (`PLAN.md`, then `NN-<module>.md` per module, each confirmed before its code), `design-session-2026-11-18/` (the morning pack, superseded where it overlaps `docs/`) | no |
| `private/` | secrets on the Mac: `private/.env` (copy of `code/.env.example`), passwords, private notes. No other place may hold a secret | no |

## Development process: code on the Mac, run on the server

- **The Mac edits and versions. Nothing of the product runs on it.** No tests, no Docker, no database, no agent call from the Mac. The one exception is `scripts/` tooling that only talks to a third-party API (the Airtable bootstrap).
- **Everything runs on the home AI server `sceaux-ai-srv`**, inside our own compose project only: unit tests, contract tests, evals, the three images, the demo. Tests run inside the `backend` image through compose, so nothing is installed on the host.
- **Our footprint on the server is a sandbox.** One workspace directory (`/opt/po-partner`), one compose project `po_partner`, one Docker network, memory limits per container, one port bound to `127.0.0.1`. We never touch other containers, images, volumes or networks; never install or upgrade host packages; never change Docker, Ollama, Tailscale, SSH or firewall configuration; never run `docker system prune` or any `-a` cleanup; never use `sudo` without asking the owner first. Check free ports and free disk before binding or building. The sibling projects are read for inspiration only, nothing copied without asking.
- **The loop.** Edit on the Mac → `code/scripts/deploy.sh` mirrors `code/` into the server workspace (build artefacts excluded, the server's `.env` protected) → build → automatic tests in the container → `docker compose up -d` → verify with `docker compose logs` and SQL → journal entry. Lint and `uv lock` run from `code/` on the Mac; nothing else of the product does.
- **Secrets.** Development secrets live in `private/` at the repository root, outside `code/`. The server has its own `.env` in the workspace, mode 600, placed once by hand, never by the deploy script, never committed.
- **SSH.** `ssh -i ~/.ssh/marketplace_apps_dunewind_ai -o IdentitiesOnly=yes aioachim@192.168.25.110`. fail2ban is active: one careful attempt, never a retry loop, never a change to the SSH configuration.

## Journal rule (build phase)

Append a `JOURNAL.md` entry at every step: time, step, what was delegated to Claude Code, what the owner must verify, outcome, dead ends. The jury grades the path.
