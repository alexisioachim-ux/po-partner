# PO Partner — Architecture v2

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Working draft for the design session of 2026-11-18. Everything here is proposed; items tagged **[TO CONFIRM]** are yours to decide before the build.

## In one paragraph

A Product Owner of a project-management SaaS is drowning in feedback from emails, tickets and in-app comments, and must re-prioritise a backlog continuously. PO Partner is a small web product where three specialised Claude agents do the heavy lifting (understand feedback, score and rank candidates, write user stories) and a fourth, conversational agent lets the PO ask questions and drive the other three. The PO always has the last word: every score, label and story is explained and editable. The PoC is a thin vertical slice of a production-grade architecture: three containers (portal, API, database), typed agent outputs, tests at three levels, one `docker compose up`.

## What the jury rewards, what we optimise

| Criterion (weight) | Our answer |
| --- | --- |
| Business understanding 20 % | Persona + jobs-to-be-done drive the UX; the agent proposes, the PO decides; a dataset with realistic traps (loud minority, duplicates, trends) |
| Approach 20 % | Decision log (ADRs) from day 0; a build journal written as we go: what was delegated to AI, what we verified by hand, dead ends |
| Technical quality 15 % | "Proportionate": 3 containers, no agent framework, structured outputs, LLM for judgment / code for arithmetic, unit + contract + eval tests |
| UX 15 % | Three screens that mirror the PO's workflow + one assistant drawer; one-click actions; every recommendation has a visible "why"; edits re-rank instantly |
| Completeness 10 % | All nine expected capabilities covered; extra depth on prioritisation explainability |
| Presentation 20 % | Demo script written on day 1 and rehearsed on the deployed URL; a "Monday morning" story |

## Principles

1. **Thin slice of a real product.** Same shape as production, less of it.
2. **LLM for judgment, code for arithmetic.** Claude estimates reach / impact / confidence / effort and explains; Python computes RICE, ranks, checks capacity. Deterministic, testable, instant on edit.
3. **Every agent output is a typed schema.** Structured outputs → Pydantic → stored as JSONB → displayed. No prose parsing.
4. **Agents are files, not frameworks.** One folder per agent: `prompt.md`, `schema.py`, `agent.py`. A ~60-line runtime. No LangChain / CrewAI.
5. **Orchestrator = a chat agent whose tools are the specialists.** "Agents as tools" with the SDK tool runner.
6. **n8n for plumbing, code for intelligence.** Channels → n8n → `POST /feedbacks`. Agent orchestration never lives in n8n. n8n is optional in the PoC.
7. **The PO has the last word.** Nothing is pushed anywhere automatically; everything is editable and explained.
8. **Observable from day 1.** Every LLM call is a `run` row: model, effort, tokens, cost, latency, output.

## The system

```mermaid
flowchart LR
  subgraph Channels
    E[Emails]
    T[Tickets]
    C[Comments]
  end
  N8N[n8n<br/>ingestion flows<br/><i>optional</i>]
  subgraph Compose["docker compose"]
    P[portal<br/>React + Vite + TS]
    A[api<br/>FastAPI · agents runtime]
    D[(db<br/>Postgres 16)]
  end
  CL[Claude API<br/>claude-opus-5-5]
  E & T & C --> N8N --> A
  P <-->|REST + SSE| A
  A <--> D
  A <-->|Python SDK| CL
```

### Where the four agents sit

```mermaid
flowchart LR
  P[portal<br/>Inbox · Backlog · Stories · Assistant drawer]
  subgraph API["api · FastAPI"]
    direction TB
    R[routes<br/>/analyze · /prioritize · /features/:id/story · /chat]
    subgraph AG["agents/"]
      direction TB
      AS[assistant · orchestrator<br/>tool runner · tools = 3 specialists + DB reads/writes]
      AN[analyst<br/>feedbacks → AnalysisReport]
      PR[prioritizer<br/>candidates → PrioritizationReport]
      WR[writer<br/>feature → UserStory]
    end
    RT[agents/runtime.py<br/>one structured call · run row]
    DM[domain/<br/>merge.py · scoring.py]
  end
  D[(db<br/>Postgres 16)]
  CL[Claude API<br/>claude-opus-5-5]
  P -->|buttons| R
  P -->|chat · SSE| R
  R --> AN & PR & WR
  R --> AS
  AS -->|as tools| AN & PR & WR
  AN & PR & WR --> RT
  AS --> RT
  RT <-->|Python SDK| CL
  AN -->|candidates| DM
  PR -->|RICE inputs| DM
  DM --> D
  WR -->|story| D
  RT -->|run row| D
  AS <-->|reads · overrides| D
```

## The four agents

| Agent | Block | In | Out (typed) | Called by |
| --- | --- | --- | --- | --- |
| `analyst` | Comprendre | batch of feedbacks + product context | per-feedback analysis, themes with trend, merged feature candidates, highlights | `POST /analyze`, assistant |
| `prioritizer` | Arbitrer | candidates + evidence + business context (goals, capacity) | RICE inputs with rationale, MoSCoW with rationale, risks, narrative recommendation | `POST /prioritize`, assistant |
| `writer` | Formaliser | one feature + evidence + optional PO instruction | user story, Gherkin acceptance criteria, complexity (T-shirt + points) with rationale, assumptions, INVEST check | `POST /features/{id}/story`, assistant |
| `assistant` | all three | PO message + conversation | streamed answer; calls the three above plus read/write tools | `POST /chat` (SSE) |

Component-level view (triggers, tools, runtime, domain code, database): `03-architecture.md` § "The four agents, component view".

## PoC scope vs product vision

| | PoC (2 × 8 h) | Production (roadmap, in the doc) |
| --- | --- | --- |
| Ingestion | seeded dataset + one n8n webhook flow | n8n/native connectors, queue, nightly Batches API runs |
| Users | single PO, no auth | SSO, workspaces, roles |
| Similarity | in-context dedup | embeddings + pgvector |
| Background agents | synchronous endpoints | worker, or Managed Agents scheduled deployments |
| Observability | `run` table + logs | OpenTelemetry traces, dashboards |
| Privacy | API key, EU VM, synthetic data | PII gate before the LLM, data residency policy |

## Decisions to confirm today

| # | Decision | My recommendation |
| --- | --- | --- |
| 1 | How agents are built | Claude Python SDK directly (structured outputs + tool runner). Not Agent SDK, not Managed Agents, not a framework. ADR-001 |
| 2 | Where orchestration lives | In the API (code). n8n only for channel ingestion, optional compose profile. ADR-006 |
| 3 | Front stack | React + Vite + TypeScript + shadcn/ui, served by nginx. ADR-009 |
| 4 | Model policy | One model, `claude-opus-5-5`, effort per agent. ADR-010 |
| 5 | Language | French for everything the jury sees (UI, dataset, final doc); English for code, ADRs, journal. ADR-011 |
| 6 | Deployment target | One VM with docker compose + Caddy; Scaleway fits the EU/privacy story. ADR-007 |
| 7 | Product name | "PO Partner" is a placeholder; "Taskflow" is the fictional SaaS |

## Files

- `ARCHITECTURE.md` — **infrastructure: images, processes, host, networking, access control** (v0.3)
- `HLD.md` — **the product: progressive zoom, business flows, data, administration, design decisions** (v0.1)
- `LLD.md` — **module internals: layout, configuration, logging, image, compose, deploy, tests** (v0.1)
- `TEST_BOOK.md` — **tests: how they run, unit, contract, evals, verified by hand** (v0.1)
- The files below are the working pack from the session; superseded where they overlap with the two above.
- `01-brief-and-strategy.md` — the brief digested; the grading read as a product spec; hypotheses
- `02-product-design.md` — persona, workflow, screens, demo script, dataset design
- `03-architecture.md` — containers, components, runtime, data model, API, cross-cutting, PoC → prod
- `04-agents.md` — each agent's contract: schema, model/effort, prompt principles, guardrails, tests
- `05-build-plan.md` — the 2 × 8 h plan, cut lines, approach protocol, risks
- `06-decisions.md` — ADRs with the alternatives considered
- `07-cherry-options.md` — "one more thing" shortlist, to decide last
