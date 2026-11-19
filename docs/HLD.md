# PO Partner — High-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: the product, from context to agents, then the business flows, the data, the administration, and the design decisions. Infrastructure (images, processes, host, networking, access) is in `ARCHITECTURE.md`; module internals in the LLD; the PO's needs in the Business Requirements.

## 1. The product in one paragraph

A Product Owner of a project-management SaaS receives customer feedback by email, support tickets and in-app comments, and must re-prioritise a backlog continuously. PO Partner reads the three channels, turns feedback into themes, requests and feature candidates, scores and ranks the candidates with a justification the PO can read and edit, writes development-ready user stories, and answers the PO's questions. The PO keeps the last word on everything.

## 2. Product principles

1. The agent proposes, the PO disposes. Every number has a visible "why"; every estimate is editable and locked once edited.
2. LLM for judgment, code for arithmetic. Claude estimates and explains; code merges, scores, ranks, checks capacity.
3. The PO owns the criteria: four rulebooks, injected into every judgment call, same text for the estimate and the explanation.
4. Data minimisation: raw customer text stays in its source system; we keep references and derived data.
5. Nothing leaves the product automatically.
6. No prompt, rulebook or code path is written for a specific dataset, test or demo case. The dataset tests behaviour; it is never answered in a prompt.

## 3. Context

```mermaid
flowchart LR
  subgraph Sources["Systems of record"]
    GM[Gmail mailbox]
    JI[Jira Service Management]
    AT[Airtable form]
  end
  PC[PO Partner]
  CL[Claude API]
  PO((Product Owner))
  GM & JI & AT -->|read only| PC
  PC <-->|four agents| CL
  PO <-->|portal · chat| PC
```

Three channels, one AI provider, one user. The product never writes back to a source in this phase.

## 4. Two flows, one writer

| | Flow A — produce | Flow B — serve |
| --- | --- | --- |
| Triggered by | the timer (ingest, batch analysis, automatic follow-ups) and the PO's commands (write a story, re-prioritise, override) | the PO reading and asking |
| Runs in | the service layer, from the scheduler process or from the API process | the API process |
| Calls Claude | analyst, prioritizer, writer | assistant only |
| Writes | all product data, through the service layer only | nothing but settings |
| Reads | sources, settings, product data | product data |

A is "everything that changes product data", whoever triggers it. B is "everything that reads it and talks to the PO". One API serves both; the rule is enforced in code by layering, not by the network.

```mermaid
flowchart LR
  TM[timer] -->|ingest · analyse · auto follow-ups| SV
  PO((PO)) -->|"commands: story · prioritise · override"| API
  PO -->|reads · chat| API
  API -->|commands| SV[services<br/>single writer]
  API -->|reads| RM[read models]
  SV --> DB[(product data)]
  RM --> DB
```

## 5. Inside the three images

```mermaid
flowchart LR
  subgraph PORTAL["portal image · front-end"]
    direction TB
    UI["screens<br/>Boîte de réception · Backlog · User stories · Admin"]
    DR[assistant drawer]
    NG[nginx]
    UI --- DR --- NG
  end
  subgraph BACKEND["backend image · run twice"]
    direction TB
    subgraph P1["process api · flow B"]
      direction TB
      RT[API routes]
      AS[assistant agent]
    end
    subgraph P2["process scheduler · flow A"]
      direction TB
      TM[timer]
    end
    subgraph SV["flow A services · single writer"]
      direction TB
      ING[ingest<br/>Gmail · Jira · Airtable]
      AN[analyst agent]
      PR[prioritizer agent]
      WR[writer agent]
      CD[merge · scoring · guardrails]
    end
    RT -->|chat| AS
    AS -->|"tools: reads · commands"| RT
    RT -->|commands| SV
    TM --> SV
  end
  subgraph PG["postgres image · data"]
    DB[("po_partner<br/>feedbacks · themes · features · stories<br/>ai_calls · settings · conversations")]
  end
  NG -->|"/api"| RT
  RT -->|reads| DB
  SV -->|writes| DB
  AN & PR & WR & AS --> CL[Claude API]
```

Front-end is the `portal` image only. Everything that thinks, decides or writes is in the `backend` image, run twice: once as the API, once as the scheduler. Data is the `postgres` image. The scheduler has no HTTP; the portal has no logic; the database has no code.

### 5.1 The backend layers

Seven layers, one rule each. The module layout that implements them is in the LLD.

| Layer | Owns | Never does |
| --- | --- | --- |
| `api` | the public surface | logic, SQL, agent calls |
| `scheduler` | the timer loop | anything the API cannot also trigger |
| `services` | every write, locks, `ai_call` rows | HTTP, UI |
| `agents` | Claude calls, typed outputs | writes, decisions |
| `domain` | arithmetic and rules, unit-tested | IO |
| `repository` | SQL, read models | logic |
| `sources` | read access to the systems of record: `fetch_since`, `fetch_by_refs`, items in memory | writes to a source, stores anything |

Concurrency: a command and a scheduler run may happen at the same time in two processes. Services take Postgres advisory locks, one per feature and one for prioritisation, so they never write the same rows together.

## 6. The four agents and the calls between flows

```mermaid
flowchart LR
  PO((PO)) --> PT[portal]
  PT -->|reads · commands · chat| RT

  subgraph API["api process · flow B"]
    direction TB
    RT[API routes]
    AS["assistant agent<br/>tools: reads · commands"]
    RT --- AS
  end

  subgraph SV["services · flow A · single writer"]
    direction TB
    ING[ingest]
    AN[analyst agent]
    MG[merge · guardrails]
    PR[prioritizer agent]
    SC[scoring]
    WR[writer agent]
    ING --> AN --> MG --> PR --> SC --> WR
  end

  TM[scheduler process<br/>timer] -->|ingest · analyse · auto follow-ups| ING
  RT -->|"commands: override · story · prioritise · analyse"| SV
  RT -->|reads| DB
  SV -->|writes| DB[(postgres)]
  AN & PR & WR -->|structured call| CL[Claude API]
  AS -->|tool loop| CL
```

**API routes** are the single door between the portal and the backend. They dispatch three ways and hold no logic of their own: reads go to the repository and the database; commands (override, write story, prioritise now, analyse now) go to the flow A services; chat goes to the assistant and streams back over SSE. The assistant's tools use the same reads and commands, so chat and portal cannot diverge.

| Agent | Flow | Input | Output | Does not |
| --- | --- | --- | --- | --- |
| analyst | A | up to 40 feedbacks, theme vocabulary, existing feature titles, analysis rules | per-feedback summary, sentiment, urgency, requests with short quotes; themes with trend; merged candidates; highlights | decide; dedup against the database |
| prioritizer | A | changed candidates with evidence, locked overrides, judgement rules, product context | RICE inputs with a rationale each, MoSCoW with rationale, risks, dependencies, recommendation, trade-offs | compute scores or ranks; move a locked field |
| writer | A | one feature with evidence, story standards, optional PO instruction | story, acceptance criteria, complexity with rationale, assumptions, open questions, INVEST, split suggestion | choose which feature gets a story |
| assistant | B | the PO's question, conversation, judgement rules | streamed answer; tool calls to read data or send a command | produce product data |

Model and effort per agent are settings, not code. One structured call per specialist; the assistant runs a tool loop. No agent calls another agent.

## 7. Business flows

### 7.1 A new email, end to end

Léa, PM at an agency on the Pro plan, writes to support@ asking for a Gantt view and mentioning that the board is slow.

| # | Step | Where | What happens | Stored |
| --- | --- | --- | --- | --- |
| 1 | Mail lands | Gmail | stays there | nothing |
| 2 | Scheduler run | scheduler, every 60 s | `ingest` polls Gmail from its cursor, reads the mail in memory | `feedback` reference: source, source_ref, received_at, pseudonymous customer key, segment; cursor advanced |
| 3 | Batch | services | groups new feedbacks, up to 40; re-reads text in memory; loads vocabulary and feature titles | nothing |
| 4 | Analyst | agents | one structured call: summary, two requests (Gantt = feature, slow board = bug), themes, candidates | nothing yet |
| 5 | Guardrails and merge | domain | coverage and enum checks; quotes scrubbed; "Vue Gantt" matched to an existing feature, evidence +1; the bug joins its cluster | `feedback.analysis`, `theme` counts and trend, `feature` evidence; `ai_call` row |
| 6 | Prioritise | services, if anything changed | prioritizer re-estimates only the features whose evidence changed, locked overrides respected; score, rank, capacity recomputed in code for all | `feature` RICE, score, rank, MoSCoW; `ai_call` row |
| 7 | Automatic story | services, if the switch is on | "Vue Gantt" is Must without a current story → writer | `story` v1; `ai_call` row |
| 8 | Portal | api | Inbox shows the summary with a link to Gmail; Backlog shows the new rank | nothing |

Mailbox to analysed: about 90 seconds. Cost for this mail: a few cents. The scheduler interval, the batch size and the portal refresh are settings; the numbers in this document are their defaults.

Stability: estimates of a feature are re-run only when its evidence changes, so the ranking moves only where new evidence arrived. The backlog does not jiggle on every mail.

### 7.2 The PO disagrees on effort

PO edits effort on a feature → `api` command `override` → service locks the field, re-ranks in code, stores → portal refreshes. Instant, no Claude call. The lock survives every later prioritisation.

### 7.3 The PO asks for a story with an instruction

"Découpe en deux" on a feature → `api` command `write_story` → service calls the writer with the instruction → story v2 stored → returned to the portal. 10 to 20 seconds, synchronous.

### 7.4 "Pourquoi ?", two levels

- Level a, instant: stored rationales per RICE input, MoSCoW rationale, evidence by segment, scrubbed quotes, theme trend, the two neighbours in the ranking. No Claude call.
- Level b, on demand: the assistant with the feature, its neighbours and the judgement rules pre-loaded; explains, compares, contests when evidence is thin; streamed into the panel. It never re-scores. The assistant produces the explanation; the `explain` service stores it on the feature, like any other command, so the single-writer rule holds.

### 7.5 A question in the chat

"Pourquoi la vue Gantt passe devant Slack ?" → assistant → read tools on both features and the themes → answer from stored rationales naming the trade-off. "Écris la story pour les permissions" → assistant confirms, then sends the `write_story` command.

### 7.6 Themes and trends

A theme is a recurring topic in the customers' words, independent of what we build. The analyst reuses the vocabulary before inventing; counts per week give the trend (new, rising, stable, declining). Several candidates may sit under one theme.

## 8. Data

### 8.1 What we keep and what stays at the source

| Stays in Gmail, Jira, Airtable | Stored in PO Partner |
| --- | --- |
| raw text, subject, attachments, full thread | source, source_ref, link to open the item |
| sender identity, email address | pseudonymous customer key, segment, company tier |
| | received_at, channel, language |
| | derived: summary, sentiment, urgency, themes, requests, candidates, RICE, stories, explanations, runs |

Short quotes are kept as evidence, scrubbed of names, emails and companies. `ai_call` rows hold output and usage, never the prompt. Re-processing re-fetches by reference.

### 8.2 Tables and keys

Keys and foreign keys only; columns and types are in the LLD.

```mermaid
erDiagram
  customer ||--o{ feedback : "sends"
  feedback ||--o{ feedback_theme : "tagged"
  theme ||--o{ feedback_theme : "tags"
  theme ||--o{ feature : "groups"
  feedback ||--o{ feature_feedback : "evidence"
  feature ||--o{ feature_feedback : "evidence"
  feature ||--o{ story : "versions"
  feature ||--o{ explanation : "notes"
  scheduler_run ||--o{ ai_call : "contains"
  conversation ||--o{ ai_call : "contains"

  customer { uuid id PK }
  feedback { uuid id PK  uuid customer_id FK }
  theme { uuid id PK }
  feedback_theme { uuid feedback_id FK  uuid theme_id FK }
  feature { uuid id PK  uuid theme_id FK }
  feature_feedback { uuid feature_id FK  uuid feedback_id FK }
  story { uuid id PK  uuid feature_id FK }
  explanation { uuid id PK  uuid feature_id FK }
  ai_call { uuid id PK  uuid scheduler_run_id FK  uuid conversation_id FK }
  scheduler_run { uuid id PK }
  conversation { uuid id PK }
  settings { text key PK }
  source_cursor { text source PK }
```

| Table | What it holds | Written by |
| --- | --- | --- |
| `customer` | one row per pseudonymous customer key (keyed hash of the sender; an anonymous submission is its own customer), with segment (the role given in the source) and plan tier; no identity | ingest |
| `feedback` | one row per source item: source, `source_ref`, link, received_at, status, the analysis (summary, sentiment, urgency, requests with scrubbed quotes); never the raw text | ingest, analyse |
| `theme` | the vocabulary: name, description, trend, counts per period | analyse |
| `feedback_theme` | which feedbacks carry which themes | analyse |
| `feature` | a candidate or backlog item: title, description, theme, RICE inputs with rationales and locks, score, rank, MoSCoW, status (`candidate`, `selected`, `discarded`, shown as candidat, retenu, écarté) | analyse (merge), prioritise, override |
| `feature_feedback` | the evidence: which feedbacks support which feature | analyse (merge) |
| `story` | one row per version of a feature's story: narrative, criteria, complexity, assumptions, questions, the PO instruction | write_story |
| `explanation` | "Pourquoi ?" level b notes on a feature, with the question asked | explain |
| `ai_call` | one row per Claude call: agent, model, effort, tokens, cache reads, cost, latency, outcome, typed output; linked to the scheduler run or the conversation that caused it | every service, assistant |
| `scheduler_run` | one row per scheduler run: start, duration, counts per step, errors | scheduler |
| `conversation` | assistant threads with full content blocks | chat |
| `settings` | key-value with version: credentials (encrypted), switches, model and effort per agent, the four rulebooks | admin |
| `source_cursor` | the last position read per source (Gmail, Jira, Airtable) | ingest |

Rules visible in the keys: a feedback belongs to one customer and may carry several themes; a feature sits under one theme and is backed by many feedbacks; stories and explanations hang off a feature; every AI call is traced to what triggered it.

### 8.3 The API, one surface

Reads: feedbacks, themes, features, stories, runs, settings. Commands: override, write story, prioritise now, analyse now. Chat: one SSE endpoint. Admin: settings and rulebooks. Health. Exact routes in the LLD.

## 9. Portal

Four screens and a drawer, French labels: Boîte de réception (feedbacks, themes panel, highlights), Backlog (ranked table, "Pourquoi ?", inline edits, capacity bar, recommendation), User stories (story card, criteria, complexity, regenerate with instruction, copy as Markdown), Admin (credentials, switches, rulebooks), Assistant drawer on every screen. The portal refreshes every 10 seconds and shows the cost and latency panel from the `ai_call` rows.

## 10. Product administration

What the PO configures, apart from what the PO does with the product.

| Rulebook | Used by | Contains |
| --- | --- | --- |
| product-context | all four agents | goals of the quarter, personas, segments, capacity, constraints, the product |
| judgement-rules | prioritizer, assistant, writer | RICE scales and anchors, MoSCoW, evidence rules, tie-breakers, explanation rules |
| analysis-rules | analyst | theme vocabulary and naming, request vs bug vs praise vs question, urgency, trend meaning |
| story-standards | writer | story format, criteria rules, INVEST, complexity anchors, split rules, definition of ready |

Rulebooks are versioned settings, edited from the admin screen, injected as cached system blocks. A change flags the backlog for re-prioritisation. Switches: story auto-generation, batch size, model and effort per agent. Credentials for the three sources are entered once in the admin screen and stored encrypted.

## 11. Claude usage

`claude-opus-5-5` by default, effort per agent from settings. Structured outputs for the three specialists, the tool runner for the assistant, streaming to the portal, prompt caching on prompts and rulebooks, every call recorded. Exact SDK surfaces in the LLD.

## 12. Not in this phase, with the trigger to revisit

| Item | Trigger | Shape when it comes |
| --- | --- | --- |
| Embeddings | backlog too large for the analyst prompt, theme drift, "feedbacks similaires" wanted | retrieval over derived data before the analyst call, embedding-first dedup, semantic evidence for the assistant; local bge-m3 or an EU-hosted model; measured threshold; degrade to fuzzy titles |
| n8n | a client's ops team must own connectors without a deploy | edges only, transport of references, never content or logic |
| Managed Agents | A moves to a hosted, scheduled runtime | same agent files, scheduled deployments |
| Message Batches API | nightly bulk processing | half the cost on the analyst |
| Users and roles | a second PO or stakeholders | SSO, workspaces |
| Push to Jira or Slack | the PO asks for it | explicit action per story; weekly digest |

## 13. Design decisions

| ADR | Decision | Status |
| --- | --- | --- |
| D-01 | Agents on the Claude Python SDK directly; alternatives: Managed Agents, Claude Agent SDK, agent frameworks, Claude Code sub-agents | agreed |
| D-02 | Agents are files: prompt, schema, config; one runtime | agreed |
| D-03 | Structured outputs for every specialist | agreed |
| D-04 | LLM estimates inputs, code computes scores | agreed |
| D-05 | Two flows, one writer: the service layer writes, triggered by the timer or by commands; the API reads and commands; no intent tables | agreed |
| D-06 | Three channels polled from the sources: Gmail IMAP, Jira REST, Airtable REST | agreed |
| D-07 | One public API; the scheduler is a second process of the same image | agreed |
| D-08 | Postgres with JSONB; no embeddings in this phase | agreed |
| D-09 | React + Vite + TypeScript portal | proposed |
| D-10 | One model, effort per agent, both from settings | agreed |
| D-11 | English for engineering and these documents; French for the jury-facing material, a deck at the end; prompts in English, agent outputs in French | agreed |
| D-12 | The PO has the last word; nothing leaves automatically | agreed |
| D-13 | Data minimisation: references and derived data only; quotes scrubbed | agreed |
| D-14 | Four PO-owned rulebooks injected into judgment calls | agreed |
| D-15 | "Pourquoi ?" level b is the assistant, never the prioritizer; explanations never re-score | agreed |
| D-16 | One writer implementation, two triggers: automatic from the timer, on demand from a command | agreed |
| D-17 | Completeness kept: three live channels, admin screen, full portal | agreed |
| D-18 | Synthetic dataset with planted traps, reviewed by hand; traps test behaviour and are never referenced by a prompt or a rule | agreed |
| D-19 | Pseudonymous customer key: HMAC-SHA256 of the email, else of the author name, else of the item's reference (an anonymous submission counts as one separate customer), keyed by `PSEUDONYM_SECRET` from the environment; neither email nor name stored. Limit accepted: two people with the same name and no email become one customer | agreed |
