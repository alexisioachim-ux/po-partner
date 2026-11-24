# PO Partner — High-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 1.12, 2026-11-24. Scope: the product design, from context to agents, then the business flows, the data, the administration, and the design decisions. Every item has an ID `HLD-nnn`: 0xx design items, 1xx decisions. The register in Traceability, the last section, lists each item with where it is described and the BRD items it serves; the LLD items trace to these. The PO's problem, requirements, rules and acceptance are the BRD, cited by ID (`BRD-117`); infrastructure is ARCHITECTURE; module internals LLD.

## 1. The product in one paragraph

PO Partner reads three feedback channels (email, support tickets, in-app comments), turns feedback into themes, requests and feature candidates, scores and ranks the candidates with a justification the PO can read and edit, writes development-ready user stories, and answers the PO's questions. The problem it answers and what it must do are BRD §1 and §6.

## 2. Design principles

The business rules the design honours are BRD §7 (BRD-201 to BRD-210). The principles below are how the design honours them.

1. PO edits are locks: an edited field is a constraint every later agent call receives and no code path overwrites (BRD-201).
2. LLM for judgment, code for arithmetic. Claude estimates and explains; code merges, scores, ranks, checks capacity (BRD-204).
3. The PO owns the criteria: four rulebooks, injected into every judgment call, same text for the estimate and the explanation (BRD-140).
4. References, not content: raw customer text stays in its source system; we keep references and derived data (BRD-207).
5. Read-only towards the sources and the squads' tools (BRD-203).
6. No prompt, rulebook or code path is written for a specific dataset, test or demo case. The dataset tests behaviour; it is never answered in a prompt (BRD-405).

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

Three channels, one AI provider, one user. The product never writes back to a source in this phase.

## 4. Two flows, one writer

| | Flow A — produce | Flow B — serve |
| --- | --- | --- |
| Triggered by | the timer (ingest, batch analysis, automatic follow-ups) and the PO's commands (write a story, re-prioritise, override) | the PO reading and asking |
| Runs in | the service layer, from the scheduler process or from the API process | the API process |
| Calls Claude | analyst, prioritizer, writer | assistant only |
| Writes | all product data, through the service layer only | its conversations and their `ai_call` rows, through the chat service; settings from the admin screen |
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
    UI["screens<br/>Tableau de bord · Feedbacks · Backlog and its story pages · Admin"]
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

Concurrency: a command and a scheduler run may happen at the same time in two processes. Each kind of work (ingest, analysis, prioritisation) takes its own Postgres advisory lock, so two runs of the same work never overlap; the second one answers « busy ». Every writer of the backlog locks its items, all of them and in the same order, for a short write only, never during a Claude call: an override is instant, and a value the PO locks while the prioritizer thinks is kept.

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

**API routes** are the single door between the portal and the backend. They dispatch three ways and hold no logic of their own: reads go to the repository and the database; commands (override, write story, prioritise now, analyse now) go to the flow A services; chat goes to the assistant and streams back over SSE. The assistant's tools use the same reads and commands, analysis aside, so chat and portal cannot diverge (HLD-134).

| Agent | Flow | Input | Output | Does not |
| --- | --- | --- | --- | --- |
| analyst | A | a batch of feedbacks (the batch size is a setting), never their author or email; theme vocabulary, existing feature titles, product context, analysis rules | per feedback: summary, sentiment, urgency, language, themes, requests with short quotes; across the batch: candidates of kind feature or bug, linked to an open customer request when it is the same thing (never to a roadmap item, never to a closed one); highlights | decide; dedup against the database; judge trends (code counts them, §7.6) |
| prioritizer | A | changed customer requests with evidence, locked overrides and MoSCoW labels; the open customer requests in short (distinct customers, label, effort, score, rank, sprint); what the next sprint has left once the PO's plan is counted; judgement rules, product context | RICE inputs with a rationale each, MoSCoW with rationale, risks, dependencies, a recommendation, and the next sprint's cards: suggestions and arbitrages, each with its why (HLD-128) | see, estimate or label a roadmap item; compute scores or ranks; move a locked field; change a label through a card |
| writer | A | one item with its estimates and evidence, the points scale and the story rules, the previous version and the PO's instruction when there are; product context, story standards | one story: narrative, acceptance criteria, points with a rationale against a reference story, assumptions, open questions, INVEST, split suggestion (where a split the PO asks for comes back, HLD-121) | choose which feature gets a story; give the T-shirt size (code derives it, HLD-122) |
| assistant | B | the PO's question with the screen and the item open, conversation, judgement rules, product context | streamed answer; tool calls to read data or send a command | produce product data |
| reviewer | A | once a night, the outputs the analyst, the prioritizer and the writer kept since the last review, up to a cap per agent; the four rulebooks | per output: a score from 1 to 5, the rules it breaks, one sentence; code keeps the verdicts and averages each agent (HLD-135) | judge the assistant; see customer text beyond what the outputs keep; change an output |

Model and effort per agent are settings, not code. One structured call per specialist, the reviewer included; the assistant runs a tool loop. No agent calls another directly; the assistant's commands reach the writer and the prioritizer only through their services (HLD-134).

## 7. Business flows

### 7.1 A new email, end to end

Léa, PM at an agency on the Pro plan, writes to support@ asking for a Gantt view and mentioning that the board is slow.

| # | Step | Where | What happens | Stored |
| --- | --- | --- | --- | --- |
| 1 | Mail lands | Gmail | stays there | nothing |
| 2 | Scheduler run | scheduler, every 60 s | `ingest` polls Gmail from its cursor, reads the mail in memory | `feedback` reference: source, source_ref, received_at, pseudonymous customer key, segment; cursor advanced |
| 3 | Batch | services | takes the oldest new feedbacks by the date they were written, up to 30; re-reads text in memory; loads vocabulary and feature titles | nothing |
| 4 | Analyst | agents | one structured call: summary, two requests (Gantt = feature, slow board = bug), themes, candidates | nothing yet |
| 5 | Guardrails and merge | domain | coverage and enum checks; quotes scrubbed; "Vue Gantt" matched to an existing feature, evidence +1; the bug joins its cluster | `feedback.analysis`, `theme` counts and trend, `feature` evidence; `ai_call` row |
| 6 | Prioritise | services, if anything changed | prioritizer re-estimates only the features never estimated or whose evidence changed, up to 10 per run, locked overrides respected; every value needs its reason or the item waits for the next run; score, rank, capacity recomputed in code for all | `feature` RICE, score, rank, MoSCoW, risks, dependencies; `ai_call` row with the recommendation and the cards |
| 7 | Automatic story | services, if the switch is on and nothing waits for analysis or estimation | "Vue Gantt" is Must without a story → writer, one item per run in rank order; the story checked in code, refused whole if it breaks a rule (HLD-123) and drafted again at a later run, a few times at most | `story` v1; `ai_call` row with the story and the rules it broke |
| 8 | Portal | api | Tableau de bord counts it as new and shows its theme; the theme's feedbacks show the summary with a link to Gmail; Backlog shows the new rank and its move | nothing |

Mailbox to analysed: about 90 seconds. Cost for this mail: a few cents. The scheduler interval, the batch size and the portal refresh are settings; the numbers in this document are their defaults.

When an analysis fails: the `ai_call` row is written first and kept whatever follows. An unreachable API counts nothing, and the next run retries. A feedback left out of the answer, or every feedback of an answer refused, cut or outside the schema, counts one failed attempt. A feedback that failed once is retried alone, so it cannot hold back the others. At the third failed attempt it is `failed`, shown in the inbox as not analysed with its link. A record gone from its source is `failed` at once (BRD-306).

When a channel fails (HLD-091, BRD-311): each channel is on only when its credentials are configured, and the product runs with any number of them. Each is read in its own step of the run, so one that is down or refuses its credentials leaves an error on the run, shown in « À décider », and the others are read. In the analysis, a channel that cannot be read again is set aside for that run: its feedbacks wait, with no failed attempt, and the batch is taken from the other channels. « Analyser maintenant » reports each channel's result or error. A wrong credential is a failure, never an empty channel: Jira answers a wrong token as if to a visitor, which the product treats as refused. Gmail is read only through a word in the subject that the PO sets (BRD-101): the rest of the mailbox is never fetched, and the channel stays off without that word.

Stability: estimates of a feature are re-run only when its evidence changes, so the ranking moves only where new evidence arrived. The backlog does not jiggle on every mail.

### 7.2 The PO disagrees on effort

PO edits effort on a feature in « Pourquoi ? » → the portal stages it and asks the `simulation` read: the same edit code and the same scoring as the save run in memory, nothing written, and the ranking and capacity come back at once (dashed « modifié »). Other edits join the set: values, MoSCoW, status, target sprint, actual points on delivery, a value given back. « Enregistrer » sends the whole set as one command `save edits` → the service applies it with that code, locks each value set by the PO, re-ranks in code, stores in one transaction → portal refreshes. Instant, no Claude call. The locks survive every later prioritisation; the agent's value is kept beside the PO's, so « Rendre à l'agent » can restore it.

### 7.3 The PO asks for a story with an instruction

"Découpe en deux" on an item's story page → `api` command `write_story` → service calls the writer with the instruction → story v2 stored → returned to the portal. 10 to 20 seconds, synchronous.

### 7.4 "Pourquoi ?", two levels

- Level a, instant: stored rationales per RICE input, MoSCoW rationale, evidence by segment, scrubbed quotes, theme trend, the two neighbours in the ranking. No Claude call.
- Level b, on demand: the assistant, given the item and the judgement rules, reads the item and its neighbours with its read tools only (no command can run); explains, compares, contests when evidence is thin; streamed into the panel. It never re-scores. The assistant produces the explanation; the `explain` service stores the latest one and its date on the feature row (HLD-133), like any other command, so the single-writer rule holds.

### 7.5 A question in the chat

"Pourquoi la vue Gantt passe devant Slack ?" → assistant → read tools on both features and the themes → answer from stored rationales naming the trade-off. "Écris la story pour les permissions" → assistant says what will change and asks; the `write_story` command runs only on the PO's next message, a rule held by code (HLD-132). "Prépare le prochain sprint" → the next sprint's cards as stored, explained, then applied by `save edits` once the PO accepts (BRD-132).

### 7.6 Themes and trends

A theme is a recurring topic in the customers' words, independent of what we build. The analyst reuses the vocabulary before inventing; code matches names exactly once accents, case and spacing are set aside. Several candidates may sit under one theme.

Code, not the analyst, gives the trend, from counts per ISO week of the date each feedback was written, not the day it reached the channel (BRD-404). Counted back from the day of the run, the window is the last two weeks and the previous window the two before:

- **new:** the theme's first feedback falls in the window;
- **rising:** the window holds at least two more feedbacks than the previous one;
- **declining:** it holds at least two fewer;
- **stable:** otherwise.

A difference rather than a ratio, which over-reacts at the counts of a young product. Both numbers are settings. Counts and trends are recomputed for every theme at each analysis that stores something.

### 7.7 The roadmap and the sprints

The roadmap is in the backlog but outside the AI (BRD §1.4): the PO's plan enters as items of origin `roadmap`, each with its points, given by the PO on the effort scale and stored as a locked effort with no agent value. No estimate, score, rank or MoSCoW; the analyst never links feedback to it and the prioritizer never sees it. A customer request about something on the roadmap stays its own item, beside it; the PO judges the fit.

The sprint is the only planning unit (HLD-127). Every item carries a target sprint, a number, or none: the PO plans it, the code never does (BRD-169). Sprint dates come from three settings, the sprint length and a reference sprint with its start date, so the current sprint is computed from today and each sprint shows its dates. The current sprint holds the items planned into it and, flagged as carried over, the open items whose sprint has ended (computed, nothing moved); the next sprint holds the items planned into the current one + 1; later sprints are shown in short. In each sprint the lines come carried-over first, then the roadmap, then customer requests by rank (HLD-126), with their points against the capacity: over it, the bar is red and the excess stated, and nothing is blocked or advised (BRD-113). The roadmap's share (BRD-210) is a marker, never checked. The AI's Must requests not planned are proposals for the next sprint; the prioritizer recommends within what the next sprint has left once the PO's plan is counted, and proposes the next sprint's cards (BRD-211, HLD-128): suggestions, an unplanned customer request that fits in what the sprint has left on its own, and arbitrages, an unplanned one that fits only once a request the PO planned there, ranked below it, comes out. A card never changes a label. Code checks each card when the answer arrives (plan, capacity) and again whenever the backlog is shown: still to decide, settled once the PO planned a suggestion or made the swap, outdated once a request closed or the ranking turned. The PO answers « Planifier » or « Échanger », staged as edits and saved together, or keeps the plan.

An item the PO marks delivered (`delivered`, livré) is closed like a discarded one: out of the ranking, the estimates, the analyst's links and the automatic stories, its values and stories kept. Delivery records the points it actually took (prefilled with its effort) and the sprint it was delivered in; per sprint, the points delivered and the items carried over, and over the last sprints the velocity, say whether the team is on schedule (BRD-170). A later request about a delivered item becomes a new item.

### 7.8 What changed, what waits

The browser keeps the time of the PO's last visit; every screen counts « new » from it, else from Monday. The overview read counts what changed since then (feedbacks, themes, rank moves, stories), gathers the highlights of every analyst call since then, and builds « À décider » in code from stored facts: the timer failing or late, open trade-offs, items carried over from an ended sprint, new themes (one card, the most discussed named), feedbacks or items waiting, feedbacks not analysed. Most urgent first, cut at a maximum the PO sets; a card goes when its cause goes. No Claude call.

## 8. Data

### 8.1 What we keep and what stays at the source

| Stays in Gmail, Jira, Airtable | Stored in PO Partner |
| --- | --- |
| raw text, subject, attachments, full thread | source, source_ref, link to open the item |
| sender identity, email address | pseudonymous customer key, segment, company tier |
| | the date it was written, received_at, channel, language |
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
  feature ||--o{ conversation : "explained in"
  ai_call ||--o{ story : "wrote"
  scheduler_run ||--o{ ai_call : "contains"
  conversation ||--o{ ai_call : "contains"

  customer { uuid id PK }
  feedback { uuid id PK  uuid customer_id FK }
  theme { uuid id PK }
  feedback_theme { uuid feedback_id FK  uuid theme_id FK }
  feature { uuid id PK  uuid theme_id FK }
  feature_feedback { uuid feature_id FK  uuid feedback_id FK }
  story { uuid id PK  uuid feature_id FK  uuid ai_call_id FK }
  ai_call { uuid id PK  uuid scheduler_run_id FK  uuid conversation_id FK }
  scheduler_run { uuid id PK }
  conversation { uuid id PK  uuid feature_id FK }
  settings { text key PK }
  source_cursor { text source PK }
```

| Table | What it holds | Written by |
| --- | --- | --- |
| `customer` | one row per pseudonymous customer key (keyed hash of the sender; an anonymous submission is its own customer), with segment (the role given in the source) and plan tier; no identity | ingest |
| `feedback` | one row per source item: source, `source_ref`, link, the date its author wrote it (the arrival time when the source has none) and received_at, status (`ingested`, `analysed`, `failed`), failed attempts, the analysis (summary, sentiment, urgency, requests with scrubbed quotes); never the raw text | ingest, analyse |
| `theme` | the vocabulary: name, description, trend, counts per period | analyse |
| `feedback_theme` | which feedbacks carry which themes | analyse |
| `feature` | a candidate or backlog item, of kind feature or bug (bugs grouped apart, BRD-106): title, description, theme, origin (`roadmap` or `feedback`), the target sprint (a number, or none: not planned), the points it actually took once delivered, RICE inputs with rationales, locks and the agent's value, score, rank with the previous rank and when it moved, MoSCoW with its rationale, the PO's lock and the agent's label, risks, dependencies, status (`candidate`, `selected`, `discarded`, `delivered`, shown as candidat, retenu, écarté, livré; the last two close the item). The starting backlog, the plan the PO had before (BRD-404), enters as roadmap items, retenu, without theme or evidence, with the PO's points as a locked effort; so does a roadmap item the PO adds. The latest « Pourquoi ? » level b and its date (HLD-133) | analyse (merge), the starting backlog and the PO's roadmap items, prioritise, the PO's edits, explain |
| `feature_feedback` | the evidence: which feedbacks support which feature | analyse (merge) |
| `story` | one row per version of a feature's story: narrative, criteria, points and their rationale, assumptions, questions, INVEST, split suggestion; what triggered it, the PO's instruction, the call that wrote it; when the PO validated it despite the checks (HLD-131). The size is derived from the points when read (HLD-122) | write_story; « Validation PO » |
| `ai_call` | one row per Claude call: agent, model, effort, tokens, cache reads, cost, latency, outcome, typed output; linked to the scheduler run or the conversation that caused it; a command's call carries neither (a story's call is reached from its version) | every service, assistant |
| `scheduler_run` | one row per scheduler run: start, duration, counts per step, errors | scheduler |
| `conversation` | assistant threads, a chat or one explanation, a chat named as the PO wishes: full content blocks, append-only, the commands awaiting the PO's answer (HLD-132), and what the PO saw, turn by turn: the message, the answer or why there is none, the step lines, the cost (the drawer reads it back, never the blocks) | chat, explain |
| `settings` | key-value with version: credentials (encrypted), switches, model and effort per agent, the four rulebooks | admin |
| `source_cursor` | the last position read per source (Gmail, Jira, Airtable) | ingest |

Rules visible in the keys: a feedback belongs to one customer and may carry several themes; a feature sits under one theme and is backed by many feedbacks; stories hang off a feature, its latest explanation sits on it; every AI call of the scheduler and of the assistant's own turns is traced to what triggered it.

### 8.3 The API, one surface

Reads: the overview (since a reference time, with the last nightly review), feedbacks, themes, the backlog and its simulation of staged edits, features, stories, runs, costs, settings. Commands: save edits (and the single override or status), add a roadmap item, write story, the PO's validation of a story version, prioritise now, analyse now. Chat: the chat and the deeper explanation stream over SSE; a conversation reads back without its raw blocks; the past chats list, and a chat is renamed. Admin: settings and rulebooks (read today; written with the admin screen, RMP-002). Health. A refusal of the services answers one HTTP status and detail each, set once for every route. Exact routes in the LLD.

## 9. Portal

Three workflow screens, a story page for each backlog item, an administration screen and a drawer, French labels (owner's changes of 2026-11-19 and 2026-11-23):

- **Tableau de bord**, in four sections, in the Backlog's colours (owner, 2026-11-24): what changed since the last visit; « À décider » with one action per card; « Ce que disent les clients »: the highlights, then the themes, each with its weekly line in its trend's colour, all against one scale, and a chosen theme opens its latest feedbacks and the items it feeds (§7.8); « Qualité des agents » (the last nightly review: each agent's average against the previous review and the PO's bar, and the outputs under the bar, HLD-135).
- **Feedbacks**: the list, new since the last visit by default, filters, the detail with its link to the source. Not built: out of the navigation until it is (owner, 2026-11-24, RMP-001).
- **Backlog**: the sprint card (the current and the next sprint, each a bar of points against the capacity, red when over, each opening its tab in the table below; the points delivered and the velocity; later sprints in short); then « Suggestions et arbitrages · à décider », folded open: the cards still to decide, arbitrages first, each with its why; a suggestion shows the points it takes against what the next sprint has left as the simulation stands, green or red, and « Planifier »; an arbitrage « Échanger »; the AI's narrative is not shown (owner, 2026-11-23). « Élément de roadmap » opens its form under the sprint card and hides the rest until « Ajouter » or « Annuler ». The table in tabs: « Sprint en cours » and « Prochain sprint » (carried-over items flagged), all, roadmap (by sprint, unplanned last; points), customer requests ranked with all, bugs or features in one click, the Musts not planned proposed for the next sprint, discarded, delivered; a « Sprint » choice on every item; a click anywhere on a row opens it; « Livré » asks the actual points; « Pourquoi ? » as a side panel for customer requests, the effort chosen on its scale, every edit simulated then saved together (§7.2, §7.7). A « Story » column, yes or no, on every tab; « User story » at the top right of every item's panel, beside MoSCoW and the status, opens the item's story page, kept off while edits wait since leaving the backlog drops them (HLD-130).
- **Story page** (opened from an item's panel, no list of its own, HLD-130): the item in one line; « Prête pour le sprint ? », the verdict computed by code with its reasons (HLD-129) and one main action, « Copier en Markdown » when ready, else « Régénérer avec une consigne », with the suggested slices when the size calls for a split; on a version not ready, « Validation PO », after which the verdict reads « Validation PO » in the PO's colour with the checks that failed still listed, and « Retirer la validation PO » (HLD-131); a « Version » drop-down, latest first, an older version read-only, its instruction shown in full; the story and its criteria; the details folded, opened by themselves when an INVEST check fails; « Régénérer avec une consigne » takes the page alone, chat-like, with the PO's quick instructions, and always starts from the latest version; no story yet: « Rédiger la story ». « ← Backlog » returns to the item.
- **Administration**: sources, rulebooks, agents and switches; until it is built, its entries show greyed in the PO's menu, at the foot of the navigation (owner, 2026-11-24, RMP-002). The assistant drawer and the Suivi IA panel (cost and latency from the `ai_call` rows) on every screen. The drawer keeps the PO's past chats: « Historique » lists them, the latest used first, each named as the PO wishes, and reopens one where it stopped; a turn cut by a closed page shows as interrupted (HLD-092).

Principles: every number beside its why; the PO's hand visible (« ajusté par le PO »), and what Claude estimated told apart from what code computed; no raw text; no logic in the portal, every number comes from the API; normal is silent, abnormal is loud. Each screen polls its reads every `portal.refresh_seconds` (10 by default), no websocket; a command refreshes what it changed. Built in M15: the shell, Tableau de bord, Backlog; in M20: the story page; in M23: the assistant drawer and « Approfondir »; in M26: its « Historique »; in M27: a screen that breaks shows an error instead of a blank page, the PO's menu at the foot of the navigation; in M28: « Qualité des agents ». Feedbacks, Administration and the Suivi IA panel in the next step (RMP-001, RMP-002, RMP-004).

## 10. Product administration

What the PO configures, apart from what the PO does with the product.

| Rulebook | Used by | Contains |
| --- | --- | --- |
| product-context | all five agents | goals of the quarter, personas, segments, constraints, the product; the sprint capacity is a setting beside it, so code and the agents read one number |
| judgement-rules | prioritizer, assistant, reviewer (not the writer, HLD-124) | RICE scales and anchors, MoSCoW, evidence rules, tie-breakers, explanation rules |
| analysis-rules | analyst, reviewer | theme vocabulary and naming, request vs bug vs praise vs question, urgency, trend meaning |
| story-standards | writer, reviewer | story format, criteria rules, INVEST, complexity anchors, split rules, definition of ready |

Rulebooks are versioned settings, edited from the admin screen, injected as cached system blocks. A change flags the backlog for re-prioritisation. Switches: story auto-generation, batch size, model and effort per agent; the quick instructions offered for a new story version. Credentials for the three sources are entered once in the admin screen and stored encrypted, once the admin screen exists; until then they come from the environment (ARCHITECTURE §5, RMP-003).

## 11. Claude usage

`claude-opus-5-5` by default, effort per agent from settings. Structured outputs for the three specialists, the tool runner for the assistant, streaming to the portal, prompt caching on prompts and rulebooks, every call recorded. One shared runtime makes each specialist call and returns the typed answer with its `ai_call` row; the calling service writes the row, with the output it keeps after its guardrails (§5.1). A request declined by Claude's safety classifiers is rerun by the API on the agent's fallback model, which has its own price in the price table (HLD-120). Exact SDK surfaces in LLD §16.

## 12. Not in this phase, with the trigger to revisit

The technical items deferred, each with its trigger and the shape it takes when it comes, are in ROADMAP: embeddings and vector search (RMP-201), Managed Agents (RMP-202), the Message Batches API (RMP-203), the next sprint's cards as their own step (RMP-204), n8n (RMP-301), users and roles (RMP-401), workspaces (RMP-103), pushing to Jira or Slack and a weekly digest (RMP-101, RMP-102), slices into the backlog (RMP-108). The business exclusions are BRD §5.2.

## 13. Design decisions

| ID | Decision | Status |
| --- | --- | --- |
| HLD-101 | Agents on the Claude Python SDK directly; alternatives: Managed Agents, Claude Agent SDK, agent frameworks, Claude Code sub-agents | agreed |
| HLD-102 | Agents are files: prompt, schema, config; one runtime | agreed |
| HLD-103 | Structured outputs for every specialist | agreed |
| HLD-104 | LLM estimates inputs, code computes scores | agreed |
| HLD-105 | Two flows, one writer: the service layer writes, triggered by the timer or by commands; the API reads and commands; no intent tables | agreed |
| HLD-106 | Three channels polled from the sources: Gmail IMAP, Jira REST, Airtable REST | agreed |
| HLD-107 | One public API; the scheduler is a second process of the same image | agreed |
| HLD-108 | Postgres with JSONB; no embeddings in this phase | agreed |
| HLD-109 | React + Vite + TypeScript portal; TanStack Query (polling and refresh after commands, no websocket), React Router (deep links); the mockup's stylesheet ported as one CSS file, no CSS framework; ESLint and Vitest in the image's build; Node at build time only | agreed (owner, 2026-11-19) |
| HLD-110 | One model, effort per agent, both from settings | agreed |
| HLD-111 | English for engineering and these documents; French for everything the PO sees (BRD-310); prompts in English, agent outputs in French | agreed |
| HLD-112 | The PO has the last word; nothing leaves automatically | agreed |
| HLD-113 | Data minimisation: references and derived data only; quotes scrubbed | agreed |
| HLD-114 | Four PO-owned rulebooks injected into judgment calls | agreed |
| HLD-115 | "Pourquoi ?" level b is the assistant, never the prioritizer; explanations never re-score | agreed |
| HLD-116 | One writer implementation, two triggers: automatic from the timer, on demand from a command | agreed |
| HLD-117 | Completeness kept: three live channels, admin screen, full portal | agreed |
| HLD-118 | Synthetic dataset with planted traps, reviewed by hand; traps test behaviour and are never referenced by a prompt or a rule | agreed |
| HLD-119 | Pseudonymous customer key: HMAC-SHA256 of the email, else of the author name, else of the item's reference (an anonymous submission counts as one separate customer), keyed by `PSEUDONYM_SECRET` from the environment; neither email nor name stored. Limit accepted: two people with the same name and no email become one customer | agreed |
| HLD-120 | A request declined by Claude's safety classifiers falls back server-side to a model named per agent in settings and priced in the price table, so every call keeps an exact cost; alternatives: Anthropic's per-category routing (the model it picks may be unpriced), no fallback (the same batch would be declined at every run) | agreed |
| HLD-121 | One story per version; a split the PO asks for (« découpe en deux ») comes back as slices in that story's split suggestion, as the design session had it; alternatives: two complete stories in one version, each slice a new backlog item (touches ranking and evidence) | agreed |
| HLD-122 | The writer gives story points on the RICE effort scale, the unit of the sprint capacity; code derives the T-shirt size from a PO setting, so size and points never disagree; alternative: both from the writer | agreed |
| HLD-123 | A story that breaks a story rule is refused whole, the broken rules named and the call kept; never repaired in silence | agreed |
| HLD-124 | The writer reads the product context and the story standards only; the points scale and the item's effort rationale travel with the item, so the judgement rules are not sent | agreed |
| HLD-125 | The roadmap stays outside the AI (owner, 2026-11-19): decided by product, with no customer evidence, so the PO sizes it and commits it; the analyst and the prioritizer work on customer requests only and the AI never weighs the plan against the demand. The roadmap's points are a locked effort with no agent value, so no new column; alternatives: roadmap and feedback under one score (until M18), a separate points column | agreed |
| HLD-126 | The rank orders customer requests by MoSCoW class (Must, Should, Could, Won't, unlabelled last), then by RICE score, then by breadth of evidence and age (owner, 2026-11-20): MoSCoW is the need this quarter, RICE the value for effort inside a class, so a Could never ranks above a Must and the next sprint is the top of the ranking. The score keeps its published formula; the label is the agent's judgement, which the PO can lock. Alternative: rank by score alone, MoSCoW used only for the sprint (until 2026-11-20) | agreed |
| HLD-127 | Plan in sprints only (owner, 2026-11-20): each item carries one target sprint, a number, or none; the current sprint is computed from today and three settings (sprint length, a reference sprint and its start), so no date is written in code; the current sprint is the items planned into it and those carried over (computed, nothing moved), so an urgent bug enters it when the PO plans it there; delivery stores the actual points. No sprint table: a sprint is a number. Alternatives: target quarters plus a « next sprint » flag (2026-11-20, two units the owner found confusing), statuses « en cours » and « prochain sprint » (a status cannot say which later sprint) | agreed |
| HLD-128 | The next sprint's cards (owner, 2026-11-23): MoSCoW labels are for the quarter and the prioritizer's cards only plan: suggestions within what the next sprint has left, arbitrages that swap a planned request out for a higher-ranked one; plan and capacity checked in code when the answer arrives, plan and ranking again on every display, so no card asks for a decision already taken or made moot; the same call as the estimates for this release (RMP-204). Alternatives: label changes to settle a trade-off (2026-11-19 to 2026-11-23: a sprint choice moved a quarter label, and the call could propose the label it had just set), trade-offs between two unplanned requests (the owner: an arbitrage questions the PO's plan) | agreed |
| HLD-129 | « Prête pour le sprint ? » is computed by code (owner, 2026-11-23) from three checks over a stored version, against the PO's story rules as they stand: its size is not among the sizes to split, its number of criteria is within the range, its six INVEST checks pass; every failing check is named as a reason, and the portal and the assistant show the same verdict. Alternatives: five checks, adding blocking questions marked by the writer (a schema change) and the drift from the RICE effort (BRD-128, dropped); a verdict judged by the writer itself, which would grade its own work | agreed |
| HLD-130 | No list of stories (owner, 2026-11-23): the backlog is the one list, its « Story » column says which items have one, and each item's panel opens its story page; « User stories » leaves the navigation. Alternative: a stories screen with its own list and an « À rédiger » section (mocked on 2026-11-23), a second list to keep in step with the backlog's tabs | agreed |
| HLD-131 | « Validation PO » (owner, 2026-11-24): the PO's decision that a version is ready despite code's checks is stored with that version, so a regenerated version starts without it, and the one readiness rule counts it: ready, the failed checks still named, so the override stays visible on the page and in the assistant; no AI call. Alternatives: a decision on the item (a new text would inherit a decision taken on another), a verdict the portal overrides on its own (two rules for one answer) | agreed |
| HLD-132 | The assistant asks before any change, held by code (owner, 2026-11-24): a command runs only when the assistant proposed that exact call in its previous turn and the PO has written since; otherwise the tool answers that a confirmation is needed and the assistant asks. A quoted feedback cannot trigger a write on its own. Alternative: the prompt alone, which a phrasing or a quote could talk out of it | agreed |
| HLD-133 | The deeper « Pourquoi ? » is kept on the feature row (owner, 2026-11-24): the latest explanation and its date, written by the explain service, as the analysis sits on the feedback row; replaces the `explanation` table (HLD-056, dropped). Alternatives: a table of explanations (a history nobody asked for), the conversation (the text buried in content blocks) | agreed |
| HLD-134 | The assistant reuses, never duplicates (owner, 2026-11-24): each tool calls a function a route already calls, and the only AI calls a tool starts are the existing prioritizer and writer; analysis is not an assistant action (the scheduler runs it, the screen keeps « Analyser maintenant »); the next sprint is the prioritizer's stored cards against the capacity setting. The SDK's tool runner stays the loop (§11) | agreed |
| HLD-135 | The nightly AI review (owner, 2026-11-24): once a day, from the PO's hour, one reviewer call scores every output the analyst, the prioritizer and the writer kept since the last review, up to a cap per agent, against the PO's rulebooks; code keeps one verdict per output sent and averages each agent; the Tableau de bord shows the last review against the one before. Its verdicts live in the reviewer's own `ai_call` row, as the highlights and the recommendation do in theirs: no table; purging `ai_call` rows would erase them (RMP-503). Claude judges Claude: the owner's hand check of about ten verdicts calibrates it. Alternatives: an annotated eval set (judged over-built), a reflection step inside each call (doubles each call's cost and wait, and measures nothing), one call per agent or a review table (more code for the same measure) | agreed |

## Traceability

The register of this document: every design item and decision, where it is described, and the BRD items it serves. The LLD names the items it builds (LLD Traceability). Acceptance (BRD-5xx) and objectives (BRD-00x) are verified, not designed: TEST_BOOK Traceability.

### Design items

| ID | Item | Where | Traces to |
| --- | --- | --- | --- |
| HLD-001 | PO edits are locks every later agent call respects | §2 principle 1 | BRD-117, BRD-201 |
| HLD-002 | LLM for judgment, code for arithmetic | §2 principle 2 | BRD-110, BRD-112, BRD-113, BRD-204 |
| HLD-003 | The PO owns the criteria: rulebooks injected into every judgment call | §2 principle 3 | BRD-140 |
| HLD-004 | References, not content | §2 principle 4 | BRD-207, BRD-304 |
| HLD-005 | Read-only towards the sources and the squads' tools | §2 principle 5 | BRD-203 |
| HLD-006 | No prompt, rulebook or code path written for a dataset case | §2 principle 6 | BRD-405 |
| HLD-010 | Context: three sources read-only, one AI provider, one user | §3 | BRD-101, BRD-203, BRD-402, BRD-802 |
| HLD-011 | Two flows, one writer | §4 | BRD-119, BRD-307 |
| HLD-012 | Three images; the backend runs as API and as scheduler | §5 | BRD-101, BRD-306, BRD-307 |
| HLD-013 | Seven backend layers, one rule each | §5.1 | BRD-204, BRD-307 |
| HLD-014 | Advisory locks between the two processes; short row locks for every backlog writer | §5.1 | BRD-302, BRD-306, BRD-307 |
| HLD-015 | API routes, the single door; chat and portal share reads and commands | §6 | BRD-131, BRD-307 |
| HLD-020 | Analyst agent | §6 | BRD-102, BRD-103, BRD-104, BRD-105, BRD-106, BRD-107 |
| HLD-021 | Prioritizer agent | §6 | BRD-110, BRD-111, BRD-116, BRD-164, BRD-206 |
| HLD-022 | Writer agent | §6 | BRD-120, BRD-121, BRD-122, BRD-123 |
| HLD-023 | Assistant agent, read and command tools | §6 | BRD-130, BRD-131, BRD-132 |
| HLD-024 | Merge, guardrails and scoring in code | §5.1, §6 | BRD-105, BRD-112, BRD-113, BRD-204 |
| HLD-030 | Ingest from each source from its cursor | §7.1 steps 1–2 | BRD-101, BRD-207, BRD-208, BRD-209 |
| HLD-031 | Batch analysis: re-read in memory, analyst, guardrails, merge; a failed analysis retried, a problem feedback alone | §7.1 steps 3–5, "When an analysis fails" | BRD-102, BRD-103, BRD-104, BRD-105, BRD-106, BRD-207, BRD-301, BRD-306 |
| HLD-032 | Re-prioritise only the features never estimated or whose evidence changed; a refused estimate retried, then left until new evidence | §7.1 step 6, "Stability" | BRD-119, BRD-202, BRD-205, BRD-306 |
| HLD-033 | Automatic story for a Must without one | §7.1 step 7 | BRD-126 |
| HLD-034 | A feedback shown with its link to the source | §7.1 step 8 | BRD-108 |
| HLD-035 | Override: lock, re-rank in code, no Claude call | §7.2 | BRD-117, BRD-201, BRD-302 |
| HLD-036 | Story with an instruction, a new version | §7.3 | BRD-124, BRD-302 |
| HLD-037 | "Pourquoi ?" level a, from stored rationales | §7.4 | BRD-114, BRD-202 |
| HLD-038 | "Pourquoi ?" level b, by the assistant, stored, never re-scores | §7.4 | BRD-115 |
| HLD-039 | A question or a command in the chat | §7.5 | BRD-130, BRD-131, BRD-132 |
| HLD-040 | Themes and trends by week of the date written | §7.6 | BRD-104, BRD-404 |
| HLD-050 | What we keep, what stays at the source | §8.1 | BRD-108, BRD-207, BRD-304, BRD-402 |
| HLD-051 | Table `customer` | §8.2 | BRD-208, BRD-209 |
| HLD-052 | Table `feedback` | §8.2 | BRD-101, BRD-102, BRD-207, BRD-306, BRD-404 |
| HLD-053 | Tables `theme`, `feedback_theme` | §8.2 | BRD-104 |
| HLD-054 | Tables `feature` (of kind feature or bug; the starting backlog; the roadmap's points as a locked effort; status livré; target sprint, actual points), `feature_feedback` | §8.2 | BRD-105, BRD-106, BRD-110, BRD-111, BRD-112, BRD-117, BRD-118, BRD-162, BRD-169, BRD-170, BRD-404 |
| HLD-055 | Table `story` | §8.2 | BRD-120, BRD-124, BRD-173 |
| HLD-056 | Table `explanation`: dropped 2026-11-24, replaced by HLD-133 | §8.2 | BRD-115 |
| HLD-057 | Table `ai_call` | §8.2 | BRD-150, BRD-309 |
| HLD-058 | Table `scheduler_run` | §8.2 | BRD-306, BRD-309 |
| HLD-059 | Table `conversation` | §8.2 | BRD-130 |
| HLD-060 | Table `settings` | §8.2 | BRD-140, BRD-141, BRD-142, BRD-143 |
| HLD-061 | Table `source_cursor` | §8.2 | BRD-101 |
| HLD-062 | One API surface: reads, commands, chat, admin, health | §8.3 | BRD-131, BRD-307 |
| HLD-070 | Screen Tableau de bord (formerly Boîte de réception; the list moved to HLD-076) | §9 | BRD-104, BRD-106, BRD-107, BRD-160, BRD-161, BRD-308 |
| HLD-071 | Screen Backlog | §9 | BRD-110, BRD-112, BRD-113, BRD-114, BRD-116, BRD-117, BRD-118, BRD-162, BRD-163, BRD-165, BRD-166, BRD-167, BRD-168, BRD-169, BRD-170, BRD-172, BRD-308 |
| HLD-072 | Story page, opened from the backlog (formerly the User stories screen) | §9 | BRD-120, BRD-121, BRD-122, BRD-123, BRD-124, BRD-125, BRD-171, BRD-172, BRD-173, BRD-308 |
| HLD-073 | Screen Admin | §9, §10 | BRD-140, BRD-142, BRD-143 |
| HLD-074 | Assistant drawer on every screen | §9 | BRD-130, BRD-308 |
| HLD-075 | Refresh from stored data; cost and latency panel | §9 | BRD-150, BRD-303, BRD-306 |
| HLD-076 | Screen Feedbacks | §9 | BRD-102, BRD-103, BRD-108, BRD-109 |
| HLD-077 | Roadmap in the backlog, outside the AI, sized by the PO; the sprints in code (current with carry-over, next, later; points per sprint against the capacity, red when over, share shown); the PO plans, the AI's Musts proposed; the next sprint's cards (HLD-128); delivery with actual points; velocity | §7.7 | BRD-113, BRD-118, BRD-162, BRD-163, BRD-167, BRD-169, BRD-170, BRD-206, BRD-210, BRD-211 |
| HLD-078 | Staged edits: a simulation read and one save command on the same edit code; the agent's values kept | §7.2 | BRD-117, BRD-165, BRD-166, BRD-201, BRD-302 |
| HLD-079 | What changed since the last visit and « À décider », from stored facts | §7.8 | BRD-160, BRD-161 |
| HLD-080 | Rulebook product-context | §10 | BRD-113, BRD-140, BRD-206 |
| HLD-081 | Rulebook judgement-rules | §10 | BRD-110, BRD-111, BRD-206 |
| HLD-082 | Rulebook analysis-rules | §10 | BRD-103, BRD-104 |
| HLD-083 | Rulebook story-standards | §10 | BRD-121, BRD-122, BRD-123 |
| HLD-084 | Rulebooks versioned; a change flags the backlog | §10 | BRD-141 |
| HLD-085 | Switches: story auto-generation, batch size, model and effort per agent | §10 | BRD-126, BRD-143 |
| HLD-086 | Source credentials entered in the admin screen, stored encrypted | §10 | BRD-142 |
| HLD-090 | Claude usage: one runtime, structured outputs, caching, every call recorded, fallback | §11 | BRD-302, BRD-303, BRD-306, BRD-309 |
| HLD-091 | Channels on when configured and independent of each other; a wrong credential is a failure; Gmail read through a subject word | §7.1 | BRD-101, BRD-207, BRD-306, BRD-311 |
| HLD-092 | The drawer's history: past chats listed, renamed, reopened; a cut turn kept as interrupted | §9 | BRD-133 |

### Decisions

| ID | Decision | Traces to |
| --- | --- | --- |
| HLD-101 | Claude Python SDK directly | BRD-801, BRD-802 |
| HLD-102 | Agents are files, one runtime | BRD-801 |
| HLD-103 | Structured outputs for every specialist | BRD-202, BRD-306 |
| HLD-104 | LLM estimates, code computes | BRD-110, BRD-117, BRD-204, BRD-302 |
| HLD-105 | Two flows, one writer | BRD-307 |
| HLD-106 | Three channels polled from the sources | BRD-101, BRD-203, BRD-803 |
| HLD-107 | One public API; the scheduler is a second process | BRD-301, BRD-307 |
| HLD-108 | Postgres with JSONB, no embeddings | BRD-801 |
| HLD-109 | React, Vite, TypeScript portal, mockup stylesheet | BRD-308 |
| HLD-110 | One model, effort per agent, from settings | BRD-143, BRD-303 |
| HLD-111 | Languages | BRD-310, BRD-811 |
| HLD-112 | The PO has the last word; nothing leaves automatically | BRD-201, BRD-203 |
| HLD-113 | Data minimisation | BRD-207, BRD-304 |
| HLD-114 | Four PO-owned rulebooks | BRD-140 |
| HLD-115 | "Pourquoi ?" level b is the assistant | BRD-115 |
| HLD-116 | One writer, two triggers | BRD-120, BRD-126 |
| HLD-117 | Completeness kept: three live channels, admin screen, full portal | BRD-101, BRD-140, BRD-308 |
| HLD-118 | Synthetic dataset with planted traps | BRD-401, BRD-403, BRD-405 |
| HLD-119 | Pseudonymous customer key | BRD-207, BRD-208 |
| HLD-120 | Server-side fallback on a declined request | BRD-303, BRD-306 |
| HLD-121 | A split comes back as slices of the one story | BRD-123, BRD-124 |
| HLD-122 | Points from the writer, size from code | BRD-122, BRD-204 |
| HLD-123 | A story breaking a rule is refused whole | BRD-121, BRD-123, BRD-309 |
| HLD-124 | Writer's rulebooks: product context and story standards | BRD-140 |
| HLD-125 | The roadmap stays outside the AI | BRD-162, BRD-204 |
| HLD-126 | Rank by MoSCoW class, then RICE score | BRD-111, BRD-112, BRD-167 |
| HLD-127 | Plan in sprints only: one target sprint per item, dates from settings | BRD-113, BRD-162, BRD-167, BRD-169, BRD-170 |
| HLD-128 | The next sprint's cards: suggestions and arbitrages, labels untouched | BRD-116, BRD-206, BRD-211 |
| HLD-129 | Readiness for a sprint computed in code from three checks | BRD-171, BRD-307 |
| HLD-130 | No list of stories: the backlog is the one list | BRD-172, BRD-308 |
| HLD-131 | « Validation PO » stored with the version, counted by the one readiness rule | BRD-173, BRD-201 |
| HLD-132 | The assistant's commands wait for the PO's next message, held by code | BRD-131, BRD-201 |
| HLD-133 | The deeper « Pourquoi ? » on the feature row | BRD-115 |
| HLD-134 | The assistant reuses the screens' reads and commands, analysis aside | BRD-131, BRD-132, BRD-307 |
| HLD-135 | The nightly AI review, its verdicts in the reviewer's `ai_call` row | BRD-174, BRD-003 |

### Gaps

- Not designed: BRD-127 (story edited in place) and BRD-128 (drift flag), dropped for this phase in the BRD (owner, 2026-11-19; later: RMP-106, RMP-107); BRD-164 (plan-or-feedback trade-offs, HLD-125), dropped. BRD-109 is designed (HLD-076) and built with the Feedbacks screen, next step (RMP-001).
- Infrastructure only: BRD-305 (ARCHITECTURE Traceability).
- Verified, not designed: BRD-406 (TEST_BOOK).
