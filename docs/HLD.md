# PO Partner — High-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 2.0, 2026-11-25. The product design, zooming in from context to agents, then the business flows, the data, the portal, the administration and the design decisions. Each item names the BRD items it serves; infrastructure is in ARCHITECTURE, module internals in the LLD.

## 1. The product in one paragraph

PO Partner reads three feedback channels (email, support tickets, in-app comments), turns feedback into themes, requests and feature candidates, scores and ranks the candidates with a justification the PO can read and edit, writes development-ready user stories, and answers the PO's questions. The problem and what the product must do are BRD §1 and §6.

## 2. Design principles

How the design honours the business rules of BRD §7.

- **HLD-001 — PO edits are locks.** An edited field is a constraint every later agent call receives and no code path overwrites. *BRD-117 · BRD-201*
- **HLD-002 — LLM for judgment, code for arithmetic.** Claude estimates and explains; code merges, scores, ranks and checks capacity. *BRD-110 · BRD-112 · BRD-113 · BRD-204*
- **HLD-003 — The PO owns the criteria.** Four rulebooks, injected into every judgment call, the same text for the estimate and the explanation. *BRD-140*
- **HLD-004 — References, not content.** Raw customer text stays in its source system; PO Partner keeps references and derived data. *BRD-207 · BRD-304*
- **HLD-005 — Read-only towards the sources and the squads' tools.** *BRD-203*
- **HLD-006 — Nothing written for a dataset case.** No prompt, rulebook or code path targets a specific dataset, test or demo case; the dataset tests behaviour. *BRD-405*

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
  PC <-->|five agents| CL
  PO <-->|portal · chat| PC
```

- **HLD-010 — Three sources read-only, one AI provider, one user.** Nothing is written back to a source in this phase. *BRD-101 · BRD-203 · BRD-402 · BRD-802*

## 4. Two flows, one writer

| | Flow A — produce | Flow B — serve |
| --- | --- | --- |
| Triggered by | the timer (ingest, batch analysis, automatic follow-ups) and the PO's commands (write a story, re-prioritise, override) | the PO reading and asking |
| Runs in | the service layer, from the scheduler or the API process | the API process |
| Calls Claude | analyst, prioritizer, writer, reviewer | assistant only |
| Writes | all product data, through the service layer only | its conversations and their AI calls, through the chat service; settings, from the admin screen |
| Reads | sources, settings, product data | product data |

- **HLD-011 — Two flows, one writer.** Flow A is everything that changes product data, whoever triggers it; flow B everything that reads it and talks to the PO. One API serves both; the rule is held in code by layering, not by the network. *BRD-119 · BRD-307*

## 5. Components

```mermaid
flowchart LR
  subgraph PORTAL["portal · front-end"]
    direction TB
    UI["screens<br/>Tableau de bord · Feedbacks · Backlog and its story pages · Admin"]
    DR[assistant drawer]
    UI --- DR
  end
  subgraph BACKEND["backend · run as two processes"]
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
  subgraph PG["postgres · data"]
    DB[("po_partner<br/>feedbacks · themes · features · stories<br/>ai_calls · settings · conversations")]
  end
  PORTAL -->|"/api"| RT
  RT -->|reads| DB
  SV -->|writes| DB
  AN & PR & WR & AS --> CL[Claude API]
```

- **HLD-012 — Portal, backend, database; the backend runs as the API and as the scheduler.** The portal shows and holds no logic; everything that thinks, decides or writes is in the backend; the database holds no code. The scheduler has no HTTP. Packaging and hosting: ARCHITECTURE. *BRD-101 · BRD-306 · BRD-307*

### 5.1 The backend layers

| Layer | Owns | Never does |
| --- | --- | --- |
| `api` | the public surface | logic, SQL, agent calls |
| `scheduler` | the timer loop | anything the API cannot also trigger |
| `services` | every write, locks, AI call records | HTTP, UI |
| `agents` | Claude calls, typed outputs | writes, decisions |
| `domain` | arithmetic and rules, unit-tested | IO |
| `repository` | SQL, read models | logic |
| `sources` | read access to the systems of record, items held in memory | writes to a source, storing anything |

- **HLD-013 — Seven backend layers, one rule each.** The modules that implement them are in the LLD. *BRD-204 · BRD-307*
- **HLD-014 — Two processes, no clash.** Each kind of work (ingest, analysis, prioritisation) takes its own database lock, so two runs of the same work never overlap and the second answers « busy ». Every writer of the backlog locks its items, all in the same order, for a short write only, never during a Claude call: an override is instant, and a value the PO locks while the prioritizer thinks is kept. *BRD-302 · BRD-306 · BRD-307*

## 6. The five agents and the calls between flows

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
    RV[reviewer agent]
    ING --> AN --> MG --> PR --> SC --> WR
    WR -.->|nightly| RV
  end

  TM[scheduler process<br/>timer] -->|ingest · analyse · auto follow-ups · nightly review| ING
  RT -->|"commands: override · story · prioritise · analyse"| SV
  RT -->|reads| DB
  SV -->|writes| DB[(postgres)]
  AN & PR & WR & RV -->|structured call| CL[Claude API]
  AS -->|tool loop| CL
```

- **HLD-015 — The API routes are the single door.** They dispatch three ways and hold no logic: reads go to the repository, commands (override, write story, prioritise now, analyse now) to the flow A services, chat to the assistant, streamed back. The assistant's tools use the same reads and commands, analysis aside, so chat and portal cannot diverge (HLD-134). *BRD-131 · BRD-307*
- **HLD-020 — Analyst.** In: a batch of feedbacks (its size a setting), never their author or email; the theme vocabulary, the existing feature titles, the current highlights, product context and analysis rules. Out: per feedback a summary, sentiment, urgency, language, themes and requests with short quotes; across the batch, candidates of kind feature or bug, linked to an open customer request when it is the same thing, never to a roadmap item or a closed one; the highlights list, updated. Never decides, dedups against the database or judges trends: code counts them (§7.6). *BRD-102 · BRD-103 · BRD-104 · BRD-105 · BRD-106 · BRD-107*
- **HLD-021 — Prioritizer.** In: the changed customer requests with their evidence, the PO's locks and MoSCoW labels; the open customer requests in short (customers, label, effort, score, rank, sprint); what the next sprint has left once the PO's plan is counted; judgement rules, product context. Out: RICE inputs with a rationale each, MoSCoW with its rationale, risks, dependencies, a written recommendation (stored, not shown: RMP-110) and the next sprint's cards (HLD-128). Never sees, estimates or labels a roadmap item, computes a score or a rank, moves a locked field, or changes a label through a card. *BRD-110 · BRD-111 · BRD-116 · BRD-206*
- **HLD-022 — Writer.** In: one item with its estimates and evidence, the points scale, the previous version and the PO's instruction when there are; product context and story standards (HLD-124). Out: one story: narrative, acceptance criteria, points with a rationale against a reference story, assumptions, open questions, INVEST, split suggestion (HLD-121). Never chooses which item gets a story, nor gives the T-shirt size: code derives it (HLD-122). *BRD-120 · BRD-121 · BRD-122 · BRD-123*
- **HLD-023 — Assistant.** In: the PO's question with the screen and the item open, the conversation, judgement rules, product context. Out: a streamed answer, and tool calls that read data or send a command (HLD-132, HLD-134). Never produces product data itself. *BRD-130 · BRD-131 · BRD-132*
- **HLD-024 — Merge, guardrails and scoring in code.** Between the calls, code checks each answer, merges candidates into the backlog and computes scores, ranks and capacity. *BRD-105 · BRD-112 · BRD-113 · BRD-204*

The fifth agent, the reviewer, scores the specialists' outputs once a night (HLD-135). Model and effort per agent are settings (HLD-110). One structured call per specialist, the reviewer included; the assistant runs a tool loop. No agent calls another: the assistant's commands reach the writer and the prioritizer only through their services.

## 7. Business flows

### 7.1 A new email, end to end

Léa, PM at an agency on the Pro plan, writes to support asking for a Gantt view and mentioning that the board is slow.

| # | Step | Where | What happens | Stored |
| --- | --- | --- | --- | --- |
| 1 | Mail lands | Gmail | stays there | nothing |
| 2 | Scheduler run, every minute | scheduler | ingest reads the mail from its cursor, in memory | a reference: source, ref, dates, pseudonymous customer, segment |
| 3 | Batch | services | the oldest new feedbacks by date written, up to the batch size; text re-read in memory | nothing |
| 4 | Analyst | agents | one call: summary, two requests (Gantt = feature, slow board = bug), themes, candidates | nothing yet |
| 5 | Guardrails, merge | domain | checks, quotes scrubbed; « Vue Gantt » joins the existing item, the bug its cluster | the analysis, theme counts and trends, evidence, the AI call |
| 6 | Prioritise | services | the changed items re-estimated, locks kept; scores, ranks, capacity in code | RICE, MoSCoW, rank, cards, the AI call |
| 7 | Automatic story | services | a Must without a story, if the switch is on and nothing waits | story v1, the AI call |
| 8 | Portal | api | counted as new on the Tableau de bord, with its theme; Backlog shows the new rank | nothing |

About 90 seconds from mailbox to screen, a few cents. Intervals, batch size and refresh are settings; the numbers here are their defaults.

- **HLD-030 — Ingest reads each source from its cursor.** Only a reference, the dates, a pseudonymous customer key and the segment are stored. *BRD-101 · BRD-207 · BRD-208 · BRD-209*
- **HLD-031 — Batch analysis; a problem feedback is retried alone.** The text is re-read in memory, analysed, checked and merged. The AI call is recorded first and kept whatever follows. An unreachable API counts nothing and the next run retries. A feedback left out of the answer, or every feedback of an answer refused, cut or off-schema, counts one failed attempt; a feedback that failed once is retried alone, so it cannot hold back the others; at the third attempt it is shown as not analysed, with its link. A record gone from its source fails at once. *BRD-102 · BRD-103 · BRD-104 · BRD-105 · BRD-106 · BRD-207 · BRD-301 · BRD-306*
- **HLD-032 — Only what changed is re-estimated.** The prioritizer sees the items never estimated or whose evidence changed, a few per run, the PO's locks respected; every value needs its reason or the item waits for the next run; scores, ranks and capacity are recomputed in code for all. So the ranking moves only where new evidence arrived. *BRD-119 · BRD-202 · BRD-205 · BRD-306*
- **HLD-033 — An automatic story for a Must without one.** If the switch is on and nothing waits for analysis or estimation: one item per run, in rank order; the story is checked in code, refused whole if it breaks a rule (HLD-123) and drafted again later, a few times at most. *BRD-126*
- **HLD-034 — Each feedback shows with its link to the source.** *BRD-108*
- **HLD-091 — Channels are independent, on when configured; a wrong credential is a failure.** Each channel is read in its own step: one down or refusing its credentials leaves an error on the run, shown in « À décider », and the others are read. In the analysis, a channel that cannot be read is set aside for that run: its feedbacks wait, with no failed attempt. « Analyser maintenant » reports each channel's result. A wrong credential is never taken for an empty channel. Gmail is read only through a word in the subject that the PO sets; without it the channel stays off. *BRD-101 · BRD-207 · BRD-306 · BRD-311*

### 7.2 The PO disagrees on effort

- **HLD-078 — Staged edits: simulated at once, saved together.** The PO's edits (values, MoSCoW, status, sprint, actual points on delivery, a value given back) are staged and marked « modifié »; a simulation read runs the same edit code and scoring in memory, nothing written, and the ranking and sprints come back at once. « Enregistrer » sends the set as one command, applied with that code in one transaction. *BRD-117 · BRD-165 · BRD-166 · BRD-201 · BRD-302*
- **HLD-035 — An override locks the value and re-ranks in code, with no Claude call.** The lock survives every later prioritisation; the agent's value is kept beside it, so « Rendre à l'agent » can restore it. *BRD-117 · BRD-201 · BRD-302*

### 7.3 The PO asks for a story with an instruction

- **HLD-036 — A story with the PO's instruction is a new version.** « Découpe en deux » on the story page: the write-story command calls the writer with the instruction, and version 2 is stored and returned, in 10 to 20 seconds, synchronously. *BRD-124 · BRD-302*

### 7.4 « Pourquoi ? », two levels

- **HLD-037 — Level a, instant, from what is stored.** The rationale of each input and of the MoSCoW label, evidence by segment, scrubbed quotes, the theme's trend, the two neighbours in the ranking. No Claude call. *BRD-114 · BRD-202*
- **HLD-038 — Level b, on demand, by the assistant; kept, never re-scoring.** Given the item and the judgement rules, the assistant reads the item and its neighbours with read tools only, explains, compares and says when the evidence is thin, streamed into the panel. The explain service keeps the latest explanation on the item (HLD-133). *BRD-115*

### 7.5 A question in the chat

- **HLD-039 — The chat answers from stored data and acts only on the PO's word.** « Pourquoi la vue Gantt passe devant Slack ? »: read tools on both items and their themes, an answer that names the trade-off from the stored rationales. « Écris la story pour les permissions »: the assistant says what will change and asks; the command runs only on the PO's next message (HLD-132). « Prépare le prochain sprint »: the stored cards, explained, applied as staged edits once the PO accepts. *BRD-130 · BRD-131 · BRD-132*

### 7.6 Themes and trends

- **HLD-040 — Themes reuse the vocabulary; code gives the trend, by week of the date written.** A theme is a topic in the customers' words, independent of what gets built; the analyst reuses existing names before inventing, and code matches them once accents, case and spacing are set aside. Counts are per ISO week of the date each feedback was written (BRD-404); the window is the last two weeks, against the two before. New: the theme's first feedback falls in the window; rising: at least two more than before; declining: at least two fewer; stable otherwise. A difference, not a ratio, which over-reacts at a young product's counts; both numbers are settings, recomputed at each analysis that stores something. *BRD-104 · BRD-404*

### 7.7 The roadmap and the sprints

- **HLD-077 — The roadmap in the backlog, outside the AI; sprints computed by code; the PO plans.** Roadmap items carry the PO's points as a locked effort with no agent value; no estimate, score, rank or MoSCoW, never linked to feedback, never seen by the prioritizer (HLD-125). Every item has a target sprint or none, set by the PO only (HLD-127); sprint dates come from settings. The current sprint holds its planned items and, flagged as carried over, the open items whose sprint ended (computed, nothing moved); each sprint lists carried-over items, then the roadmap, then customer requests by rank (HLD-126), with their points against the capacity, red and the excess stated when over, nothing blocked. The roadmap's share is a marker, never checked. The AI's unplanned Musts are proposals; the next sprint's cards (HLD-128) are checked by code when they arrive and at every display, and the PO answers « Planifier » or « Échanger » as staged edits, or keeps the plan. A delivered item closes like a discarded one, keeping its values and stories, with the points it actually took and its sprint; points delivered, items carried over and velocity say whether the team is on schedule. *BRD-113 · BRD-118 · BRD-162 · BRD-163 · BRD-167 · BRD-169 · BRD-170 · BRD-206 · BRD-210 · BRD-211*

### 7.8 What changed, what waits

- **HLD-079 — « What changed » and « À décider », built by code from stored facts.** The browser keeps the time of the PO's last visit, else Monday. The overview counts what changed since then (feedbacks, themes, rank moves, stories), shows the first highlights of the analyst's latest list, and builds « À décider » from stored facts: the timer failing or late, the next sprint's cards to decide, items carried over, new themes (one card, the most discussed named), feedbacks or items waiting, feedbacks not analysed. Most urgent first, cut at a maximum the PO sets; a card goes when its cause goes. No Claude call. *BRD-107 · BRD-160 · BRD-161*

## 8. Data

### 8.1 What we keep and what stays at the source

| Stays in Gmail, Jira, Airtable | Stored in PO Partner |
| --- | --- |
| raw text, subject, attachments, full thread | source, source reference, link to open the item |
| sender identity, email address | pseudonymous customer key, segment, plan tier |
| | the date it was written, the date received, channel, language |
| | derived: summary, sentiment, urgency, themes, requests, candidates, RICE, stories, explanations, runs |

- **HLD-050 — Only references and derived data are kept.** Short quotes are kept as evidence, scrubbed of names, emails and companies. AI call records hold the output and the usage, never the prompt. Re-processing re-fetches by reference. *BRD-108 · BRD-207 · BRD-304 · BRD-402*

### 8.2 Tables and keys

Relations only; columns, types and keys are in the LLD.

```mermaid
erDiagram
  customer ||--o{ feedback : "sends"
  feedback ||--o{ feedback_theme : "tagged"
  theme ||--o{ feedback_theme : "tags"
  theme ||--o{ feature : "groups"
  feedback ||--o{ feature_feedback : "evidence"
  feature ||--o{ feature_feedback : "evidence"
  feature ||--o{ story : "versions"
  feature ||--o{ conversation : "explained in"
  ai_call ||--o{ story : "wrote"
  scheduler_run ||--o{ ai_call : "contains"
  conversation ||--o{ ai_call : "contains"
```

- **HLD-051 — `customer`: one row per pseudonymous customer.** A keyed hash of the sender (HLD-119), with the segment (the role given in the source) and the plan tier; no identity. Written by ingest. *BRD-208 · BRD-209*
- **HLD-052 — `feedback`: one row per source item, never its text.** Source, reference, link, the date written (the arrival time when the source has none) and received, status (ingested, analysed, failed), failed attempts, and the analysis with scrubbed quotes. Written by ingest and analyse. *BRD-101 · BRD-102 · BRD-207 · BRD-306 · BRD-404*
- **HLD-053 — `theme` and `feedback_theme`: the vocabulary and which feedbacks carry which themes.** Name, description, trend, counts per period. Written by analyse. *BRD-104*
- **HLD-054 — `feature` and `feature_feedback`: the backlog and its evidence.** A candidate or backlog item of kind feature or bug: title, description, theme, origin (roadmap or feedback), target sprint, actual points once delivered, RICE inputs with rationales, the PO's locks beside the agent's values, score, rank and its last move, MoSCoW with its rationale, risks, dependencies, status (candidat, retenu, écarté, livré; the last two close it), the latest deep explanation (HLD-133). The starting backlog and the PO's roadmap items enter as roadmap items with the PO's points as a locked effort. Written by analyse, prioritise, the PO's edits and explain. *BRD-105 · BRD-106 · BRD-110 · BRD-111 · BRD-112 · BRD-117 · BRD-118 · BRD-162 · BRD-169 · BRD-170 · BRD-404*
- **HLD-055 — `story`: one row per version.** Narrative, criteria, points and their rationale, assumptions, questions, INVEST, split suggestion; what triggered it, the PO's instruction, the call that wrote it; the PO's validation (HLD-131). The size is derived from the points when read (HLD-122). *BRD-120 · BRD-124 · BRD-173*
- **HLD-057 — `ai_call`: one row per Claude call.** Agent, model, effort, tokens, cache reads, cost, latency, outcome, typed output; linked to the scheduler run or the conversation that caused it. *BRD-150 · BRD-309*
- **HLD-058 — `scheduler_run`: one row per run.** Start, duration, counts per step, errors. *BRD-306 · BRD-309*
- **HLD-059 — `conversation`: the assistant's threads.** A chat or one explanation, named as the PO wishes: the full content, append-only, the commands awaiting the PO's answer (HLD-132), and what the PO saw, turn by turn. *BRD-130*
- **HLD-060 — `settings`: versioned key-values.** Credentials (encrypted), switches, model and effort per agent, the four rulebooks. *BRD-140 · BRD-141 · BRD-142 · BRD-143*
- **HLD-061 — `source_cursor`: the last position read per source.** *BRD-101*

### 8.3 The API, one surface

- **HLD-062 — One API: reads, commands, chat, admin, health.** Reads: the overview, feedbacks, themes, the backlog and its simulation, features, stories, runs, costs, settings. Commands: save edits, add a roadmap item, write a story, validate a story version, prioritise now, analyse now. Chat: the chat and the deeper explanation stream; past chats are listed and renamed. Admin: settings and rulebooks (written once the admin screen exists, RMP-002). Exact routes in the LLD. *BRD-131 · BRD-307*

## 9. Portal

Three workflow screens, a story page per backlog item, an administration screen and the assistant's drawer, in French. Every number beside its why; the PO's hand visible (« ajusté par le PO ») and what Claude estimated told apart from what code computed; no raw text; no logic in the portal; normal is silent, abnormal is loud.

- **HLD-070 — Tableau de bord: what changed, what waits, what customers say, how the agents do.** Four sections: what changed since the last visit; « À décider », one action per card (HLD-079); « Ce que disent les clients », the highlights, then the themes with their weekly line, a chosen theme opening its feedbacks and the items it feeds; « Qualité des agents », the last nightly review against the one before (HLD-135). *BRD-104 · BRD-106 · BRD-107 · BRD-160 · BRD-161 · BRD-308*
- **HLD-071 — Backlog: the sprints, the cards, the ranked table.** The current and the next sprint as bars of points against the capacity, with the points delivered and the velocity; the next sprint's cards still to decide, each with its why; a form to add a roadmap item. The table in tabs (current sprint, next sprint, all, roadmap, customer requests with all, bugs or features in one click, discarded, delivered); a sprint choice on every item; « Pourquoi ? » as a side panel; every edit simulated, then saved together (§7.2, §7.7). Each item says whether it has a story, and its panel opens the story page. *BRD-110 · BRD-112 · BRD-113 · BRD-114 · BRD-116 · BRD-117 · BRD-118 · BRD-162 · BRD-163 · BRD-165 · BRD-166 · BRD-167 · BRD-168 · BRD-169 · BRD-170 · BRD-172 · BRD-308*
- **HLD-072 — Story page, opened from the item.** The item in one line; « Prête pour le sprint ? » with its reasons (HLD-129) and one main action, « Copier en Markdown » when ready, else « Régénérer avec une consigne », with the suggested slices when the size calls for a split; « Validation PO » and its withdrawal (HLD-131); every version, the latest first, older ones read-only; the story and its criteria, details folded; regenerating takes the page like a chat, with the PO's quick instructions, from the latest version. *BRD-120 · BRD-121 · BRD-122 · BRD-123 · BRD-124 · BRD-125 · BRD-171 · BRD-172 · BRD-173 · BRD-308*
- **HLD-076 — Feedbacks: the list and its filters.** New since the last visit by default, each detail with its link to the source. Not built yet, out of the navigation until it is (RMP-001). *BRD-102 · BRD-103 · BRD-108 · BRD-109*
- **HLD-073 — Administration: sources, rulebooks, agents and switches.** Not built yet; its entries show greyed in the PO's menu (RMP-002). *BRD-140 · BRD-142 · BRD-143*
- **HLD-074 — The assistant's drawer on every screen.** *BRD-130 · BRD-308*
- **HLD-092 — The drawer keeps the PO's past chats.** Listed latest first, named at will, reopened where they stopped; a turn cut by a closed page shows as interrupted. *BRD-133*
- **HLD-075 — Screens refresh from stored data; cost and latency in view.** Each screen polls its reads every few seconds (a setting), no websocket; a command refreshes what it changed. The Suivi IA panel, cost and latency from the AI call records, comes next (RMP-004). *BRD-150 · BRD-303 · BRD-306*

## 10. Product administration

What the PO configures, apart from what the PO does with the product.

- **HLD-080 — Rulebook product-context, read by all five agents.** Quarter goals, personas, segments, constraints, the product; the sprint capacity is a setting beside it, so code and the agents read one number. *BRD-113 · BRD-140 · BRD-206*
- **HLD-081 — Rulebook judgement-rules, read by the prioritizer, the assistant and the reviewer.** RICE scales and anchors, MoSCoW, evidence rules, tie-breakers, explanation rules; not sent to the writer (HLD-124). *BRD-110 · BRD-111 · BRD-206*
- **HLD-082 — Rulebook analysis-rules, read by the analyst and the reviewer.** Theme vocabulary and naming, request vs bug vs praise vs question, urgency, highlights, trend meaning. *BRD-103 · BRD-104*
- **HLD-083 — Rulebook story-standards, read by the writer and the reviewer.** Story format, criteria rules, INVEST, complexity anchors, split rules, definition of ready. *BRD-121 · BRD-122 · BRD-123*
- **HLD-084 — Rulebooks are versioned settings; a change flags the backlog for re-prioritisation.** Edited from the admin screen, injected as cached system blocks. *BRD-141*
- **HLD-085 — Switches: automatic stories, batch size, model and effort per agent, the quick instructions offered for a new story version.** *BRD-126 · BRD-143*
- **HLD-086 — Source credentials entered once in the admin screen, stored encrypted.** Until the admin screen exists they come from the environment (ARCHITECTURE §5, RMP-003). *BRD-142*

## 11. Claude usage

- **HLD-090 — One runtime: structured outputs, caching, every call recorded, a fallback.** `claude-opus-5-5` by default, effort per agent from settings. Structured outputs for the specialists, the tool runner for the assistant, streaming to the portal, prompt caching on prompts and rulebooks. One shared runtime makes each specialist call and returns the typed answer with its record; the calling service writes the record with the output it keeps after its guardrails. A request declined by Claude's safety classifiers is rerun on the agent's fallback model (HLD-120). SDK details: LLD §16. *BRD-302 · BRD-303 · BRD-306 · BRD-309*

## 12. Not in this phase

The technical items deferred, each with its trigger and its shape, are in ROADMAP: embeddings and vector search (RMP-201), Managed Agents (RMP-202), the Message Batches API (RMP-203), the next sprint's cards as their own step (RMP-204), n8n (RMP-301), users and roles (RMP-401), workspaces (RMP-103), pushing to Jira or Slack and a weekly digest (RMP-101, RMP-102), slices into the backlog (RMP-108). The business exclusions are BRD §5.2.

## 13. Design decisions

- **HLD-101 — Agents on the Claude Python SDK directly.** Alternatives: Managed Agents, the Claude Agent SDK, agent frameworks, Claude Code sub-agents. *BRD-801 · BRD-802*
- **HLD-102 — Agents are files: prompt, schema, config; one runtime.** *BRD-801*
- **HLD-103 — Structured outputs for every specialist.** *BRD-202 · BRD-306*
- **HLD-104 — The LLM estimates the inputs, code computes the scores.** *BRD-110 · BRD-117 · BRD-204 · BRD-302*
- **HLD-105 — Two flows, one writer.** The service layer writes, triggered by the timer or by commands; the API reads and commands; no intent tables. *BRD-307*
- **HLD-106 — Three channels polled from the sources: Gmail over IMAP, Jira and Airtable over REST.** *BRD-101 · BRD-203 · BRD-803*
- **HLD-107 — One public API; the scheduler is a second process of the same backend.** *BRD-301 · BRD-307*
- **HLD-108 — Postgres with JSONB; no embeddings in this phase.** *BRD-801*
- **HLD-109 — A React, Vite and TypeScript portal.** TanStack Query (polling and refresh after commands, no websocket), React Router (deep links); the mockup's stylesheet as one CSS file, no CSS framework; ESLint and Vitest in the build. *BRD-308*
- **HLD-110 — One model, effort per agent, both from settings.** The hypothesis: one capable model with structured outputs (HLD-103) does better than a pipeline of small models, at a cost the PO sees (BRD-150, BRD-174). Alternative: a smaller model per step. *BRD-143 · BRD-303*
- **HLD-111 — English for engineering and these documents; French for everything the PO sees.** Prompts in English, agent outputs in French. *BRD-310 · BRD-811*
- **HLD-112 — The PO has the last word; nothing leaves automatically.** *BRD-201 · BRD-203*
- **HLD-113 — Data minimisation: references and derived data only, quotes scrubbed.** *BRD-207 · BRD-304*
- **HLD-114 — Four PO-owned rulebooks injected into the judgment calls.** *BRD-140*
- **HLD-115 — « Pourquoi ? » level b is the assistant, never the prioritizer; explanations never re-score.** *BRD-115*
- **HLD-116 — One writer, two triggers: automatic from the timer, on demand from a command.** *BRD-120 · BRD-126*
- **HLD-117 — Completeness kept: three live channels, an admin screen, the full portal.** *BRD-101 · BRD-140 · BRD-308*
- **HLD-118 — A synthetic dataset with planted traps, reviewed by hand.** The traps test behaviour and are never referenced by a prompt or a rule. *BRD-401 · BRD-403 · BRD-405*
- **HLD-119 — A pseudonymous customer key, never the email or the name.** A keyed hash of the email, else of the author name, else of the item's reference, so an anonymous submission is a customer of its own; the key's secret comes from the environment (LLD). Accepted limit: two people with the same name and no email become one customer. *BRD-207 · BRD-208*
- **HLD-120 — A request declined by Claude's safety classifiers falls back to a model named per agent and priced, so every call keeps an exact cost.** Alternatives: the provider's routing per category (the model it picks may be unpriced), no fallback (the same batch declined at every run). *BRD-303 · BRD-306*
- **HLD-121 — One story per version; a split the PO asks for comes back as slices in that story's split suggestion.** Alternatives: two complete stories in one version, each slice a new backlog item (it would touch ranking and evidence). *BRD-123 · BRD-124*
- **HLD-122 — The writer gives points on the RICE effort scale; code derives the T-shirt size from a PO setting.** Size and points never disagree. Alternative: both from the writer. *BRD-122 · BRD-204*
- **HLD-123 — A story that breaks a story rule is refused whole, the broken rules named and the call kept; never repaired in silence.** *BRD-121 · BRD-123 · BRD-309*
- **HLD-124 — The writer reads the product context and the story standards only.** The points scale and the item's effort rationale travel with the item, so the judgement rules are not sent. *BRD-140*
- **HLD-125 — The roadmap stays outside the AI.** Decided by product, with no customer evidence, so the PO sizes and plans it; the analyst and the prioritizer work on customer requests only, and the AI never weighs the plan against the demand. Its points are a locked effort with no agent value, so no new column. Alternatives: roadmap and feedback under one score, a separate points column. *BRD-162 · BRD-204*
- **HLD-126 — Rank by MoSCoW class, then RICE score, then breadth of evidence and age.** MoSCoW is the need this quarter, RICE the value for effort inside a class, so a Could never ranks above a Must and the next sprint is the top of the ranking; the score keeps its published formula, and the label is the agent's judgement, which the PO can lock. Alternative: rank by score alone, MoSCoW used only for the sprint. *BRD-111 · BRD-112 · BRD-167*
- **HLD-127 — Plan in sprints only: each item carries one target sprint, or none.** The current sprint is computed from today and three settings (sprint length, a reference sprint and its start), so no date is written in code; carried-over items are computed, nothing moved; delivery stores the actual points; a sprint is a number, no sprint table. Alternatives: target quarters plus a « next sprint » flag (two units for one plan), statuses « en cours » and « prochain sprint » (a status cannot name a later sprint). *BRD-113 · BRD-162 · BRD-167 · BRD-169 · BRD-170*
- **HLD-128 — The next sprint's cards: suggestions and arbitrages, labels untouched.** MoSCoW labels are for the quarter; the prioritizer's cards only plan: suggestions within what the next sprint has left, arbitrages that swap a planned request out for a higher-ranked one. Plan and capacity are checked in code when the answer arrives, plan and ranking again at every display, so no card asks for a decision already taken or moot; the same call as the estimates for now (RMP-204). Alternatives: label changes to settle a trade-off (a sprint choice moved a quarter label), trade-offs between two unplanned requests (an arbitrage questions the PO's plan). *BRD-116 · BRD-206 · BRD-211*
- **HLD-129 — « Prête pour le sprint ? » is computed by code from three checks.** Over a stored version, against the PO's story rules as they stand: the size is not one to split, the number of criteria is within the range, the six INVEST checks pass; every failing check is named, and the portal and the assistant show the same verdict. Alternatives: five checks, adding blocking questions (a schema change) and the drift from the effort (dropped, RMP-107); a verdict by the writer, which would grade its own work. *BRD-171 · BRD-307*
- **HLD-130 — No list of stories: the backlog is the one list.** Its story column says which items have one, and each item's panel opens its story page. Alternative: a stories screen with its own list, a second list to keep in step with the backlog. *BRD-172 · BRD-308*
- **HLD-131 — « Validation PO » is stored with the version and counted by the one readiness rule.** A regenerated version starts without it; the verdict reads ready with the failed checks still named, on the page and in the assistant; no AI call. Alternatives: a decision on the item (a new text would inherit it), a verdict the portal overrides on its own (two rules for one answer). *BRD-173 · BRD-201*
- **HLD-132 — The assistant asks before any change, held by code.** A command runs only when the assistant proposed that exact call in its previous turn and the PO has written since; otherwise the tool answers that a confirmation is needed. A quoted feedback cannot trigger a write. Alternative: the prompt alone, which a phrasing or a quote could talk out of it. *BRD-131 · BRD-201*
- **HLD-133 — The deeper « Pourquoi ? » is kept on the feature row.** The latest explanation and its date, written by the explain service, as the analysis sits on the feedback row. Alternatives: a table of explanations (a history nobody asked for), the conversation (the text buried in content blocks). *BRD-115*
- **HLD-134 — The assistant reuses, never duplicates.** Each tool calls a function a route already calls, and the only AI calls a tool starts are the existing prioritizer and writer; analysis is not an assistant action; the next sprint is the prioritizer's stored cards against the capacity setting; the SDK's tool runner is the loop (§11). *BRD-131 · BRD-132 · BRD-307*
- **HLD-135 — The nightly AI review, its verdicts in the reviewer's own AI call record.** Once a day, from the PO's hour, one reviewer call scores every output the analyst, the prioritizer and the writer kept since the last review, up to a cap per agent, against the PO's rulebooks; code keeps one verdict per output and averages each agent; the Tableau de bord shows the last review against the one before. No table: purging AI call records would erase the verdicts (RMP-503). Claude judges Claude, so the owner's hand check of about ten verdicts calibrates it. Alternatives: an annotated eval set (over-built), a reflection step inside each call (double cost and wait, no measure), one call per agent or a review table (more code for the same measure). *BRD-003 · BRD-174*

## Gaps

BRD items this document does not design, and where they are covered: BRD-109 is designed (HLD-076) and comes with the Feedbacks screen (RMP-001); BRD-305 is infrastructure (ARCHITECTURE); BRD-406, the acceptance scenarios (BRD-5xx) and the objectives (BRD-00x) are verified, not designed (TEST_BOOK).
