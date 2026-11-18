# 06 · Decisions (ADRs)

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Format: context · decision · alternatives · consequences · status. Status stays `proposed` until you confirm. `abandoned` is kept on purpose: the jury grades the path.

## ADR-001 · Build the agents directly on the Claude Python SDK
**Context.** Four agents, fast, testable, inside a web API, with typed outputs.
**Decision.** The `anthropic` Python SDK: `messages.parse` (structured outputs) for the specialists, `beta.messages.tool_runner` for the assistant. No framework.
**Alternatives.**
- *Claude Agent SDK* (Claude Code as a library): built-in filesystem / bash tools and a CLI runtime we do not need in a PO web app; a heavier container; ties the product to a coding harness. Great for developer tooling, not for this product.
- *Managed Agents* (hosted loop + sandbox, beta): elegant for background or scheduled agents; here every DB read / write would round-trip through a session stream, and we would carry a beta dependency into a 16-hour build. Kept on the roadmap for the weekly digest (scheduled deployments).
- *LangChain / CrewAI / LangGraph*: an abstraction we would have to explain and debug; it hides the API features we want to show.
**Consequences.** A ~60-line runtime; everything unit-testable with a fake runner; the API features (effort, caching, structured outputs, streaming) are visible in the code.
**Status.** proposed.

## ADR-002 · Agents are files: prompt.md + schema.py + agent.py
**Decision.** One folder per agent; the runtime is generic. Adding an agent means adding a folder.
**Alternatives.** Prompts as Python strings (harder to review); a YAML agent registry (indirection without benefit at four agents).
**Consequences.** Prompts reviewable in PRs; schemas reused by the UI through OpenAPI.
**Status.** proposed.

## ADR-003 · Structured outputs for every specialist
**Decision.** Pydantic schemas via `output_format`; no free-text parsing.
**Alternatives.** Free text + regex (fragile); tool-use-as-output (works, but structured outputs are the direct feature).
**Consequences.** Schemas are the contract between agents, DB and UI; evals compare fields, not prose.
**Status.** proposed.

## ADR-004 · The LLM estimates inputs; code computes scores
**Decision.** Claude outputs reach / impact / confidence / effort with rationales; `scoring.py` computes RICE, ranks, checks capacity. MoSCoW is a label with a rationale, validated against capacity in code.
**Alternatives.** Ask the LLM for the score (opaque, inconsistent, not editable without a re-run).
**Consequences.** Deterministic unit tests; instant re-rank on PO edits; honest about what is judgment and what is arithmetic.
**Status.** proposed.

## ADR-005 · The orchestrator is a chat agent whose tools are the specialists
**Decision.** "Agents as tools" with the tool runner; the same services back the REST endpoints and the tools.
**Alternatives.** A graph / state-machine orchestrator (over-engineering for three steps); n8n as orchestrator (ADR-006); no orchestrator, buttons only (loses the assistant feel and the cross-cutting questions).
**Consequences.** One code path for buttons and chat; the assistant explains from stored data without re-running.
**Status.** proposed.

## ADR-006 · n8n for channel ingestion only, optional
**Context.** You want to show a little n8n; the brief says feedback arrives by several channels.
**Decision.** n8n hosts connector flows (email / ticket / comment → normalised `POST /feedbacks`) behind a compose profile. Agent orchestration never lives in n8n.
**Alternatives.** n8n as the agent orchestrator (hard to test and version prompts, hides the SDK features, a second runtime to explain); no n8n at all (loses the multichannel story and a cheap "it's real" demo beat).
**Consequences.** A clean line to defend: plumbing in n8n, intelligence in code. Cut line 2 if late.
**Status.** proposed.

## ADR-007 · Three containers, compose, one EU VM
**Decision.** `portal`, `api`, `db`, plus optional `n8n` and prod-only `caddy`. Deployed on one VM with docker compose and Caddy TLS.
**Alternatives.** A single Next.js app + DB (two containers, but mixes UI and agents in TypeScript; Python is the better home for evals); Kubernetes or serverless (disproportionate).
**Consequences.** `docker compose up` is the whole ops story; the roadmap names the next steps.
**Status.** proposed.

## ADR-008 · Postgres with JSONB, no vector store
**Decision.** Relational facts + JSONB for agent outputs; dedup in-context and by title similarity.
**Alternatives.** SQLite (simpler, but reads as a prototype); pgvector + embeddings now (needs an embeddings provider and more code; not needed at 60 feedbacks).
**Consequences.** One database; vector search is a roadmap line with a clear trigger (volume).
**Status.** proposed.

## ADR-009 · React + Vite + TypeScript + shadcn/ui portal
**Decision.** SPA served by nginx, proxying `/api`.
**Alternatives.** Streamlit (fast, but reads as a prototype, weak on the 15 % UX); FastAPI + HTMX (one language, decent, less product polish for a jury); Next.js (fine, but SSR is unneeded for an internal tool and adds build complexity).
**Consequences.** Day 2 is mostly front; shadcn tables and sheets keep it fast.
**Status.** proposed — confirm your preference.

## ADR-010 · One model, effort per agent
**Decision.** `claude-opus-5-5` everywhere; `output_config.effort` per agent (medium / high / medium / medium). Model and effort are config, not code.
**Alternatives.** A cheaper model for bulk analysis (valid at scale; a roadmap line with the cost table); a multi-model cascade (more to explain, cache split across models).
**Consequences.** One cache namespace, one behaviour to tune; the cost table shows the demo under a dollar.
**Status.** proposed.

## ADR-011 · French for the jury, English for the engineering
**Decision.** UI, dataset, user-facing agent fields, final documentation and slides in French. Code, identifiers, ADRs and journal in English, translated or summarised in the final doc.
**Alternatives.** All French (slower for us); all English (friction for the jury).
**Consequences.** The final doc is a translation pass over the ADRs, the journal and this folder.
**Status.** proposed — confirm.

## ADR-012 · The PO has the last word
**Decision.** Every estimate editable and locked on edit; nothing pushed outside the product automatically.
**Consequences.** Trust; the demo beat "the PO disagrees" exists because of this.
**Status.** proposed.

## ADR-013 · Tests at three levels, evals on demand
**Decision.** Unit (code + routes with a fake runner, in CI), contract (live, invariants, manual), evals (golden set + rubric judge, manual with a cost cap, reports committed).
**Alternatives.** Unit tests only (does not show AI control); evals in CI (cost and flakiness for a PoC).
**Status.** proposed.

## ADR-014 · Synthetic dataset with planted structure, reviewed by hand
**Decision.** 60 feedbacks generated by Claude from a design (themes, segments, traps, trend), edited by hand, committed.
**Alternatives.** Scraped public reviews (licensing, off-domain); fully hand-written (too slow).
**Consequences.** We can explain every planted trap in the demo, which is also what the jury will ask about.
**Status.** proposed.
