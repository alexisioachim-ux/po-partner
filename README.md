# PO Partner

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

An AI assistant for the Product Owner of a project-management SaaS, built to a *cahier des charges*. It reads customer feedback from three channels, keeps the backlog prioritised and writes the user stories. The SaaS (Taskflow) and its data are fictional; everything the PO sees is in French.

| The *cahier des charges* asks to… | PO Partner does it in… |
| --- | --- |
| **Analyse feedback** from emails, tickets and comments | Gmail, Jira and an Airtable form, read on a timer; themes, trends and requests on the **Tableau de bord** |
| **Prioritise** with scoring and frameworks | RICE values and MoSCoW estimated by Claude, each with its reason; score and rank computed in code; the PO's corrections locked; sprints planned by the PO, in the **Backlog** and its « Pourquoi ? » panel |
| **Write user stories** | one story per backlog item, checked in code before it is kept, regenerated on the PO's instruction, on the **User story** page |

An assistant sits beside every screen: it answers from the stored data and acts only after the PO says yes.

## How it was built

1. **A v1 to understand the problem** (a few hours, not in this repository): a first look at the product, its complexity and its critical parts.
2. **Documents before code.** A design session produced the BRD, then the HLD and ARCHITECTURE, then the LLD and the TEST_BOOK. Every item carries an ID (`BRD-101`, `HLD-132`, `LLD-033`, `TST-063`) and cites the item it serves, from the *cahier des charges* down to the tests.
3. **One module at a time**, M0 to M30: a written plan approved by the owner, then the code, the tests, the documents and a journal entry.
4. **Claude Code builds, the owner decides and checks.** Claude Code wrote the documents, the code and the tests under the rules in [`CLAUDE.md`](CLAUDE.md). The owner took every design decision, approved every plan and checked the results. Independent Claude reviewers assessed the code and the architecture; their fixes became module M25.
5. **Everything runs on a server.** The Mac only edits. [`code/scripts/deploy.sh`](code/scripts/deploy.sh) mirrors `code/` to a home server, builds the images, runs the tests, and starts the product only if they pass.

The step-by-step log (what was delegated to Claude, what the owner verified, the dead ends) is [`JOURNAL.md`](JOURNAL.md).

## Repository map

| Path | Holds |
| --- | --- |
| [`CLAUDE.md`](CLAUDE.md) | the rules given to Claude Code, the settled design, the development process |
| [`docs/`](docs) | the six documents (see [Documents](#documents)) |
| [`code/backend/`](code/backend) | the Python back end: one image, run as two processes, `api` and `scheduler` |
| [`code/portal/`](code/portal) | the React + TypeScript portal, served by nginx |
| [`code/tests/`](code/tests) | the automatic tests, which gate every deploy, and the functional tests |
| [`code/scripts/`](code/scripts) | deploy, demo data, Airtable set-up, the documents' HTML generator |
| [`code/compose.yaml`](code/compose.yaml) | the containers: `postgres`, `api`, `scheduler`, `portal`, plus `test` |

### Inside the back end

Seven layers; each folder's `__init__.py` says what the layer owns and what it never does.

| Layer | Role | Start with |
| --- | --- | --- |
| `scheduler/` | the timer; each run ingests, analyses, prioritises, drafts stories, reviews | `loop.py` |
| `api/` | the one API the portal uses; the assistant's chat streams over SSE | `app.py`, `routes_*.py` |
| `services/` | **the only writer** of product data; the scheduler, the screens and the chat call the same functions | `analyse.py`, `prioritise.py`, `write_story.py` |
| `agents/` | five Claude agents (analyst, prioritizer, writer, assistant, reviewer), each a prompt, a schema and its call through one shared runtime | `runtime.py`, `analyst/` |
| `domain/` | pure functions, no I/O: RICE score, rank, capacity, guardrails, scrubbing of personal data, story readiness | `scoring.py`, `guardrails.py` |
| `repository/` | tables, queries, and the read models the screens show | `tables.py` |
| `sources/` | read-only connectors for Airtable, Gmail and Jira, one `fetch_since(cursor)` each | `connectors.py` |

The PO's business rules are not in the code or the prompts. They live in four rulebooks, [`code/backend/defaults/rulebooks/`](code/backend/defaults/rulebooks) (analysis, judgement, product context, story standards), given to the agents with each call. Settings (model, effort per agent, batch sizes, thresholds) start from [`settings.json`](code/backend/defaults/settings.json).

### Inside the portal

`src/screens/` holds one folder per screen (`dashboard/`, `backlog/`, `story/`); `src/components/` the shell and the assistant's drawer; `src/api/` the typed client; `src/lib/` pure helpers with their Vitest tests. The portal holds no business logic: everything goes through the API.

## Reading the code in twenty minutes

Follow one customer email from the inbox to a user story (paths under `code/backend/`):

1. `scheduler/loop.py`: the steps of one run, in order.
2. `sources/gmail.py` → `services/ingest.py`: the email is fetched; only a reference, a pseudonymous customer key and dates are stored, never the text.
3. `services/analyse.py` → `agents/analyst/` → `domain/guardrails.py`, `domain/merge.py`: Claude finds themes and requests; code checks and merges its answer.
4. `services/prioritise.py` → `agents/prioritizer/` → `domain/scoring.py`: Claude estimates RICE and MoSCoW with reasons; code computes the score and the rank.
5. `services/write_story.py` → `agents/writer/` → `domain/story_readiness.py`: the story is written, then checked in code.
6. `api/routes_read.py` and `code/portal/src/screens/`: what the PO sees.

## Architecture at a glance

```mermaid
flowchart LR
  PO([Product Owner]) --> portal[portal · React]
  portal -->|/api| api
  subgraph backend [backend image]
    api[api · FastAPI]
    scheduler[scheduler · timer]
  end
  channels[Gmail · Jira · Airtable] -->|read only| scheduler
  api --> services
  scheduler --> services[services · the one writer]
  services --> agents[agents] --> claude[(Claude API)]
  services --> db[(Postgres)]
```

The design is in [HLD](docs/HLD.md), the infrastructure in [ARCHITECTURE](docs/ARCHITECTURE.md).

## Running it

The product is one Docker Compose project. It was built for, and runs on, one Linux server reached over Tailscale.

1. Copy `code/.env.example` to `code/.env` and fill it in. `ANTHROPIC_API_KEY`, `POSTGRES_PASSWORD`, `PSEUDONYM_SECRET` and `PORTAL_TAILNET_ADDRESS` (a second address of the host the portal listens on) are required; a channel without its keys is simply off.
2. From `code/`: `docker compose build`, then `docker compose run --rm test` (the automatic tests), then `docker compose up -d`.
3. Open the portal on port 8300.

## Tests

| Kind | Where | When |
| --- | --- | --- |
| unit and contract | `code/tests/automatic/` | at every deploy, inside the backend image; a failure stops the deploy |
| type-check, lint, Vitest | `code/portal/` | in the portal image's build |
| live (real Claude and channels), evals | `code/tests/automatic/` | on demand |
| functional: the PO's journeys and live checks of the deployed product | `code/tests/functional/` | on demand |

At the last deploy, 448 back-end tests and 59 portal tests passed. [TEST_BOOK](docs/TEST_BOOK.md) lists every test and check with what it verifies.

## Documents

| Document | Answers |
| --- | --- |
| [BRD](docs/BRD.md) | the business: problem, objectives, requirements, rules, acceptance scenarios |
| [HLD](docs/HLD.md) | the product design: flows, agents, data, portal, design decisions |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | the infrastructure: containers, host, network, secrets, operations |
| [LLD](docs/LLD.md) | module by module: functions, schemas, settings |
| [TEST_BOOK](docs/TEST_BOOK.md) | every test and check, with its result |
| [ROADMAP](docs/ROADMAP.md) | what is still to build, and what comes after the PoC |

Each document also has an HTML page beside it (`docs/*.html`), generated from the Markdown. GitHub shows those pages as source code: open them after cloning or downloading the repository.
