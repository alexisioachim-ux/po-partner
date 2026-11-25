# CLAUDE.md — v2 (PO Partner, Thiga Product Builder test)

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Scope: everything under `v2/`. Never read `v1/` or notes outside `v2/` and `instructions/`.

## Working rules (from the owner)

1. **KISS and robust.** The simplest design that works and survives a demo. Proportionate to the need; the jury grades proportion.
2. **Never over-engineer.** No framework, queue, worker or abstraction before a concrete need exists. Roadmap items stay in `docs/ROADMAP.md`, not in the code.
3. **Never hardcode.** Models, effort levels, scheduler interval, batch sizes, credentials, scales and thresholds come from config (`.env`, product context), never from literals in code or prompts.
4. **Never tip the balance.** No prompt line, rule, fixture or code path written to make one specific case, test or demo beat pass. Fix the general behaviour or report the limitation.
5. **Conversation style.** Sharp, to the point. Elaborate only when asked. No volumes.
6. **Commits.** Commit code and documentation only when explicitly asked.
7. **Code quality.** Super-structured, clear, readable, no duplicates. One responsibility per module, one implementation per behaviour (portal and chat share the same service functions), names that say what they do, no clever code. A jury member must read the pipeline in twenty minutes. Module and function docstrings say what the code is for; comments explain the why where the code cannot; no comment restates the code.
8. **Naming.** Functions, modules, tables and fields are named for what they are, readable without context: `ai_call` not `run`, `scheduler_run` not `tick`, `fetch_since` not `poll`. Singular table names (`settings`, the configuration store, is the one accepted exception, owner's decision of 2026-11-18), snake_case everywhere in Python and SQL, no abbreviations the jury would have to decode. A name that needs a comment is wrong.
9. **Documentation: up to date, scopes never mixed, traceable.** Six documents in `docs/`, each with a three-letter code used to number its items (ROADMAP added on the owner's request, 2026-11-24).

   | File | Code | Holds | Never holds | Its items trace to |
   | --- | --- | --- | --- | --- |
   | `BRD.md` | BRD | the business: problem, stakeholders, jobs, objectives and measures, scope in and out, cut order, functional requirements, business rules, business-level quality, demo data, acceptance scenarios, hypotheses, open questions, constraints, assumptions, glossary | how anything is built: agents, tables, services, tools, settings keys, infrastructure | the client's brief (C1–C9) |
   | `ARCHITECTURE.md` | ARC | infrastructure: images, processes, host, networking, access control, configuration, operations, infrastructure decisions | product behaviour, module internals, requirements | BRD, HLD |
   | `HLD.md` | HLD | the product design with a progressive zoom (context → flows → layers → agents), business flows, data, portal, administration, design decisions | requirements, priorities, targets, acceptance; module internals; infrastructure | BRD |
   | `LLD.md` | LLD | modules, functions, schemas, configuration keys, error handling, runtime details | why the product needs it; infrastructure topology | HLD, ARC |
   | `TEST_BOOK.md` | TST | how tests run, unit, contract, live, evals, acceptance checks and results, what was verified by hand | the requirements or targets themselves | LLD; BRD acceptance and objectives |
   | `ROADMAP.md` | RMP | what is still to build in this phase and what comes after the PoC, each with its trigger and the shape it takes | requirements, design or tests of what is built; why an exclusion is not in this phase (BRD §5.2) | the BRD, HLD and ARC items it extends |

   - **Numbering.** Every item carries `<code>-<nnn>`; the hundreds digit gives its kind. BRD: 00x objectives, 01x jobs, 1xx functional requirements, 2xx business rules, 3xx quality, 4xx demo data, 5xx acceptance scenarios, 6xx hypotheses, 7xx open questions, 80x constraints, 81x assumptions. HLD and ARC: 0xx design or infrastructure items, 1xx decisions. LLD: `LLD-0nn` is section n (sections are only appended). TST: 00x unit, 01x contract, 02x live, 03x evals (once full, the next tens: 04x unit, 05x contract, 06x live, 07x evals, owner's choice of 2026-11-19; then 08x unit and 09x contract, owner's choice of 2026-11-23), 1nn the hand checks of module Mn, 2xx acceptance checks, 3xx objective measures. RMP: 0xx still to build in this phase, 1xx the product after the PoC, 2xx AI and agents, 3xx channels and data, 4xx users and access, 5xx hosting and operations. The brief keeps its own labels C1–C9. IDs are never reused or renumbered; an item given up is removed from its document (owner, 2026-11-25): git keeps it, the BRD's change log names it, and its ID is never reused.
   - **Citing.** An item by its ID alone, anywhere: documents, code comments, plans (`BRD-117`, `HLD-104`, `ARC-103`, `LLD-016`, `TST-015`). A place by file name and section (`HLD §7.4`, `ARCHITECTURE §4`). A fact lives in exactly one document; the others cite it, never restate it.
   - **Tracing.** Chain: brief → BRD → HLD and ARC → LLD → TST. Each item names the IDs above it that it serves; the link is stored once, in the lower document, as tags at the end of the item's line where it is described (in the LLD, a line of tags under each section's heading); there is no register (owner, 2026-11-25). The BRD's §1.1 lists the brief's capabilities C1–C9 that its requirements name, and the generator warns when one has none. Coverage, checked at every change: every BRD 1xx–4xx item is traced by an HLD or ARC item; every HLD and ARC item by an LLD item; every LLD item by a TST item; every BRD 00x objective and 5xx scenario by a TST item. What is not covered yet is listed under `Gaps`, the lower document's last section (not designed yet, not built yet, policy checked at review), never left out. ROADMAP sits beside the chain: its items cite what they extend, and nothing traces to them until the owner takes one into the BRD.
   - **Upkeep.** Any change in code or decision updates the matching document and its register in the same turn. A change of scope, capability, business rule, target or acceptance updates the BRD first (the item, its status, a change-log line, the version), then the registers that trace to it. BRD items are `agreed` or `proposed`; a proposal stays `proposed` until the owner confirms it. An answered open question moves into the item it decides. Each module plan names the IDs it delivers, and its module adds its LLD section and TST rows. The Markdown is the master (owner, 2026-11-25): update the `.md` when needed, then regenerate its HTML page from `v2/` with `python3 code/scripts/render_docs_html.py docs/<NAME>.md`, and the pages that link to it; a page is never edited by hand.
10. **Step by step.** One module at a time: plan, owner confirms, code, tests, documents, journal. No code before its plan is confirmed, no two modules in flight.
11. **Copyright.** Every file carries `Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.` Code, config and scripts: a comment on line 1 (after the shebang if any). Markdown: an italic line right under the title. Generated files (`uv.lock`) and JSON excepted. Ruff checks Python files (`CPY001`); the rest is checked by eye at review.

## Current design (settled in session, 2026-11-18)

- **Two flows, one writer.** A = everything that changes product data, run by the service layer, triggered by the scheduler (ingest, batch analysis, automatic follow-ups) or by API commands (override, write story, prioritise now). B = reads and the assistant. One public API. Three images (`backend`, `portal`, `postgres`), four processes (`backend` runs as `api` and as `scheduler`). No intent tables: commands call services in-process; Postgres advisory locks between the two processes.
- **Four agents, files not frameworks.** `analyst`, `prioritizer`, `writer` in the service layer as single structured calls (`messages.parse`, Pydantic). `assistant` in the API as a tool-runner chat with read tools and command tools. One shared runtime.
- **LLM for judgment, code for arithmetic.** Claude estimates RICE inputs with rationales; `scoring.py` computes score, rank, capacity. Merge and guardrails in code.
- **Channels, polled by A, no n8n (parked).** Email: Gmail over IMAP. Tickets: Jira Service Management REST. Comments and NPS: Airtable form REST. One `fetch_since(cursor)` per source.
- **Data minimisation.** Raw content stays in the sources. We store `source_ref`, pseudonymous customer key, segment, dates, and derived data only. Short quotes scrubbed of names, emails, companies. `ai_call` rows store output and usage, never the input prompt. Logs never carry raw text.
- **Model policy.** `claude-opus-5-5`, effort per agent from config. Structured outputs for specialists, prompt caching on system blocks, every call recorded as an `ai_call` row (tokens, cache reads, cost, latency).
- **Language.** French for everything the PO sees (UI, dataset, AI outputs). English for code, identifiers, the six documents and their HTML pages, ADRs, journal (owner, 2026-11-25).
- **Not in the PoC.** n8n, embeddings, Batches API, Managed Agents, auth, vector search. Each has its line, with its trigger, in `docs/ROADMAP.md`.

## Repository layout (`v2/` is the repository root)

| Path | Holds | Versioned |
| --- | --- | --- |
| `CLAUDE.md` | these rules; Claude Code reads it at the root | yes |
| `JOURNAL.md` | the build journal (rule below) | not for now (owner's decision, 2026-11-18); back in git before delivery |
| `code/` | everything that runs, and the only folder the deploy syncs: `backend/` (Python package, Dockerfile inside), `portal/`, `scripts/`, `tests/`, `compose.yaml`, `pyproject.toml`, `uv.lock`, `.env.example`. `code/` is the Python project root and the Docker build context | yes |
| `code/tests/automatic/` | the build's tests, grown with each module: `unit/`, `contract/` (gate every deploy), `live/` and `evals/` (on demand, by path) | yes |
| `code/tests/functional/` | the owner's functional tests; the build never writes here | yes |
| `docs/` | the six documents of rule 9 and nothing else: `BRD.md`, `ARCHITECTURE.md`, `HLD.md`, `LLD.md`, `TEST_BOOK.md`, `ROADMAP.md`, each with its condensed HTML page beside it, generated by `code/scripts/render_docs_html.py` (the Markdown is the master) | yes |
| `plans/` | `README.md` (conventions), `HANDOVER.md` (where things stand), one folder per part (`PLAN.md`, then `NN-<module>.md` per module, each confirmed before its code), `design-session-2026-11-18/` (the morning pack, superseded where it overlaps `docs/`) | no |
| `private/` | secrets on the Mac: `private/.env` (copy of `code/.env.example`), passwords, private notes. No other place may hold a secret | no |

## Development process: code on the Mac, run on the server

- **The Mac edits and versions. Nothing of the product runs on it.** No tests, no Docker, no database, no agent call from the Mac. The one exception is `scripts/` tooling that only talks to a third-party API (the Airtable bootstrap).
- **Everything runs on the home AI server `sceaux-ai-srv`**, inside our own compose project only: unit tests, contract tests, evals, the three images, the demo. Tests run inside the `backend` image through compose, so nothing is installed on the host.
- **Our footprint on the server is a sandbox.** One workspace directory (`/opt/po-partner`), one compose project `po_partner`, one Docker network, memory limits per container, one port (8300) bound to `127.0.0.1` and to the server's Tailscale address, never to the LAN (owner's decision, 2026-11-19). We never touch other containers, images, volumes or networks; never install or upgrade host packages; never change Docker, Ollama, Tailscale, SSH or firewall configuration; never run `docker system prune` or any `-a` cleanup; never use `sudo` without asking the owner first. Check free ports and free disk before binding or building. The sibling projects are read for inspiration only, nothing copied without asking.
- **The loop.** Edit on the Mac → `code/scripts/deploy.sh` mirrors `code/` into the server workspace (build artefacts excluded, the server's `.env` protected) → build → automatic tests in the container → `docker compose up -d` → verify with `docker compose logs` and SQL → journal entry. Lint and `uv lock` run from `code/` on the Mac; nothing else of the product does.
- **Secrets.** Development secrets live in `private/` at the repository root, outside `code/`. The server has its own `.env` in the workspace, mode 600, placed once by hand, never by the deploy script, never committed.
- **SSH.** `ssh -i <DEPLOY_SSH_KEY> -o IdentitiesOnly=yes <DEPLOY_SSH>`, the values in `private/.env`: `DEPLOY_SSH` goes over Tailscale (works at home and away), `DEPLOY_SSH_LAN` is the LAN fallback. Read only those lines (`grep '^DEPLOY_' private/.env`), never the whole file. Tailscale must be on and OpenVPN Connect off on the Mac: its full tunnel blocks Tailscale. fail2ban is active: one careful attempt, never a retry loop, never a change to the SSH configuration.

## Journal rule (build phase)

Append a `JOURNAL.md` entry at every step: time, step, what was delegated to Claude Code, what the owner must verify, outcome, dead ends. The jury grades the path.
