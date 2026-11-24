# PO Partner — Business Requirements Document

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 1.12, 2026-11-24. Scope: the business only. The problem, the people, the objectives, the scope, what the PO must be able to do, the business rules, the quality expected at business level, the demonstration data and the acceptance of the PoC. Top of the trace chain (CLAUDE.md rule 9): its items trace to the client's brief (Traceability); the items of HLD and ARCHITECTURE trace to them, the LLD's to those, the TEST_BOOK's to the LLD's and to the acceptance and objectives here.

Maintained from 2026-11-19: updated in the same turn as any change of scope, capability, rule, target or acceptance. Every item has an ID `BRD-nnn` whose hundreds digit gives its kind: 0xx objectives (00x) and jobs (01x), 1xx functional requirements, 2xx business rules, 3xx quality requirements, 4xx demonstration data, 5xx acceptance scenarios, 6xx hypotheses, 7xx open questions, 8xx constraints (80x) and assumptions (81x). Other documents cite the ID (`BRD-117`), never restate the item. Every item is `agreed` (decided with the owner) or `proposed` (waiting for the owner). IDs are never reused or renumbered; an item given up is marked `dropped`, not deleted.

## 1. Context and problem

### 1.1 The client's brief

A SaaS startup builds a project-management platform. Its Product Owner is overwhelmed by customer feedback and feature requests arriving through several channels (emails, tickets, comments), and must re-prioritise the backlog continuously. The mission: an AI agent that assists the PO daily on three time-consuming tasks. No dataset is provided; we build our own.

The brief's nine expected capabilities, paraphrased. All three blocks are required; depth is our call.

| ID | Block | Capability |
| --- | --- | --- |
| C1 | Comprendre (analyse feedback) | process customer feedback from emails, tickets and comments |
| C2 | Comprendre | identify recurring patterns and trends |
| C3 | Comprendre | extract feature requests |
| C4 | Arbitrer (prioritise) | score features on several criteria |
| C5 | Arbitrer | apply prioritisation frameworks (MoSCoW, RICE) |
| C6 | Arbitrer | explain and justify the recommendations |
| C7 | Formaliser (write) | generate user stories structured to the standards |
| C8 | Formaliser | propose relevant acceptance criteria |
| C9 | Formaliser | estimate relative development complexity |

### 1.2 Our instance

**Taskflow**, a fictional project-management SaaS: about 2,000 paying teams, plans Free, Pro and Enterprise. **Alexis** is its only PO, for two squads, about 40 story points per two-week sprint.

| Channel | Volume | Shape |
| --- | --- | --- |
| Emails to support and to the PO directly | ~15 / week | long, mixed, often several requests in one mail |
| Support tickets | ~20 / week | short, tagged by support, bugs mixed with requests |
| In-app comments and NPS verbatims | ~15 / week | one-liners, emotional, sometimes praise |

### 1.3 Problem statement

The PO spends hours reading feedback that is scattered, repetitive and noisy, keeps a request list nobody trusts, re-argues the same priorities every sprint, and writes stories late. Loud voices win over broad evidence because breadth is invisible. The PO needs to know what customers say, decide and defend the next sprint, and hand the squads stories they can start, in a fraction of today's time.

### 1.4 The two sources of work

Everything the squads build comes from one of two sources: the roadmap, where the PO wants to take the product, and customer requests, what existing customers ask for. The portal calls customer requests « Retours clients ».

| Source | Origin | Question to ask | Horizon |
| --- | --- | --- | --- |
| 1. Roadmap | Vision and strategy | Where is the product going, and why? | 6 to 12 months |
| 2. Customer requests | Support, sales, the field | What do existing customers need? | Now or short term |
| ↳ Bugs | The product does not do what it promises | What is the impact? | By severity |
| ↳ Requested features | A need a customer expressed | Is it useful to several customers, and consistent with the roadmap? | To be qualified |

Each sprint reserves a fixed share of its capacity for each source (BRD-210), for example:

- 50 %: the roadmap and product features (moving the product forward);
- 50 %: qualified customer requests, bugs and new features.

Customer requests reach the product through the three channels (BRD-101). Roadmap items never do: the PO enters them (BRD-162). The roadmap is decided by product and carries no customer evidence by definition, so it stays outside the AI and the scores: the PO sizes it and plans it into sprints; the AI estimates, ranks and weighs customer requests only.

The planning unit is the sprint, and only the sprint (owner, 2026-11-20): every item, roadmap or customer request, is planned into a sprint by the PO, or not planned yet. Quarter goals stay business goals in the product context, not a planning field.

## 2. Stakeholders

| Stakeholder | Interest | Role in the PoC |
| --- | --- | --- |
| Product Owner (Alexis) | less reading, defensible decisions, ready stories | primary and only user |
| Squads (developers, dev lead, designer) | stories they can start without a second round of questions | receive stories (copied out by the PO) |
| CEO, sales lead | priorities that serve the quarter goals and key accounts | receive and challenge the PO's decisions |
| Support team | requests acknowledged, bugs routed | author and tag the tickets |
| Customers | being heard; their personal data respected | authors of the feedback; data subjects |
| PoC reviewers, invited by the client | a thought-through, defensible solution | evaluate the PoC in the PoC review |
| Owner (builder) | a PoC that is complete, proportionate and finished on time | decides scope, stack and every `proposed` item |

## 3. Jobs to be done

| ID | Job | Today's pain | Done when |
| --- | --- | --- | --- |
| BRD-011 | Know what customers are saying without reading everything: what is new, what is growing, who says it | three hours of reading every Monday; trends noticed late | the week is understood from highlights and themes, with the source one click away |
| BRD-012 | Decide what goes into the next sprint and defend it to the CEO, sales and the squads | a spreadsheet nobody trusts; the same debate every sprint; loud accounts win by default | every rank has a visible why, trade-offs are named, and the PO's own judgment overrides and sticks |
| BRD-013 | Hand the squads stories they can start | stories written late on Thursday, questions come back | a story with criteria, complexity, assumptions and open questions, copied into the squads' tool |

The PO's week with PO Partner (to-be): the inbox is already analysed when the week starts (BRD-011); the backlog is ranked and explained, the PO adjusts and builds the sprint (BRD-012); stories are drafted and refined for the retained items (BRD-013); the assistant answers questions and runs the screens' actions, analysis aside (BRD-131), from every screen. The PO moves left to right once a week and jumps back whenever something new arrives.

## 4. Objectives and success measures

| ID | Objective | Measure in the PoC | Target | Status |
| --- | --- | --- | --- | --- |
| BRD-001 | Know the week without reading everything (BRD-011) | time to grasp what is new from highlights and themes | under 5 minutes, against 3 hours today | proposed |
| BRD-002 | Decide and defend (BRD-012) | ranked items whose every RICE input and MoSCoW label carries a rationale | 100 % | agreed |
| BRD-003 | Stories the squads can start (BRD-013) | rubric score on stories (INVEST, testable criteria, no invented scope) | ≥ 4 / 5 average | proposed |
| BRD-004 | Analysis the PO can rely on (BRD-011) | request recall and theme precision on the hand-annotated set (BRD-406) | ≥ 0.8 each | proposed |
| BRD-005 | Customer trust | names, emails or raw feedback text found in the database or the logs | none | agreed |

## 5. Scope

### 5.1 In scope (this phase)

- The three blocks of the brief, end to end, on our examples (BRD-101 to BRD-128, BRD-171 to BRD-173).
- Three live channels, read-only: an email mailbox, a ticketing tool, an in-app comment and NPS form.
- A portal of three workflow screens (Tableau de bord, Feedbacks, Backlog), where each backlog item opens its story, an administration screen, and an assistant available on every screen.
- PO-owned criteria: four rulebooks edited without a developer (BRD-140).
- Cost and latency of the AI visible to the PO (BRD-150).
- A synthetic French dataset with planted structure (§9).

### 5.2 Out of scope (this phase)

Business exclusions of this phase and why; the trigger that brings each one and the shape it takes are in ROADMAP, as are the technical items deferred.

| Item | Why not now | Roadmap |
| --- | --- | --- |
| Several users, roles, read-only access for stakeholders | one PO in the PoC | RMP-401 |
| User accounts and sign-in | access by invitation for the PoC review (BRD-305) | RMP-402 |
| Writing back to the channels; pushing stories to Jira, Linear or Slack | BRD-203; copy as Markdown covers the hand-over | RMP-101 |
| Weekly digest by email or Slack | not visible in a live demo | RMP-102 |
| Several products or workspaces | one product, Taskflow | RMP-103 |
| Mobile use | the PO works at a desk | RMP-104 |
| Languages other than French for the PO-facing product | French-speaking PO, French client base | RMP-105 |
| Real customer data | synthetic only (BRD-401) | RMP-302 |

### 5.3 Cut order if the build runs late (proposed)

Never cut: the three blocks, the "Pourquoi ?" of the backlog, the live channels, the deployed URL. Cut first, in this order: the cherry on the cake (BRD-705); Could items; evals reduced to contract tests and a hand-written verification; assistant actions (BRD-131, BRD-132), leaving an assistant that explains only.

## 6. Functional requirements

Priority is MoSCoW for this phase. Traces to: a capability of the brief (C1–C9), a job (BRD-011 to BRD-013), another BRD item, or "owner" for a decision taken with the owner in the design session of 2026-11-18.

### 6.1 Comprendre — analyse feedback

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-101 | Feedback from the three channels reaches the product on its own, without the PO copying anything. PoC: a Gmail mailbox, of which only the mails whose subject holds a word the PO sets are read (so a personal mailbox can serve), Jira Service Management, an Airtable form | Must | C1 | agreed (the subject word: owner, 2026-11-24) |
| BRD-102 | Each feedback gets a one-line summary, a sentiment, an urgency, and the requests it carries, each classed feature, improvement, bug, question, praise or other, and backed by a short customer quote | Must | C1, C3 | agreed |
| BRD-103 | One message with several requests yields several requests; praise and questions are recognised as such and not counted as requests | Must | C3 | agreed |
| BRD-104 | Recurring themes, with counts, the segments that raise them, and a weekly trend: new, rising, stable, declining. Existing theme names are reused before a new one is created | Must | C2 | agreed |
| BRD-105 | Requests that mean the same thing in different words merge into one feature candidate; a request matching an existing backlog item adds evidence to it instead of creating a duplicate | Must | C3 | agreed |
| BRD-106 | Bug reports are kept apart from feature requests and grouped, so an urgent cluster is visible | Should | C1 | agreed |
| BRD-107 | Highlights: three to five bullets, a 30-second read of what is new | Should | BRD-011 | agreed |
| BRD-108 | Each feedback opens the original in its source system; the product shows the derived view only (BRD-207) | Must | BRD-011 | agreed |
| BRD-109 | The Feedbacks screen filters by channel, segment, period and status; a theme opens its feedbacks | Should | BRD-011 | proposed |

### 6.2 Arbitrer — prioritise

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-110 | Every candidate gets RICE inputs (reach, impact, confidence, effort), each with a rationale citing its evidence, on scales the PO sets (BRD-140) | Must | C4, C5 | agreed |
| BRD-111 | Every candidate gets a MoSCoW label with a rationale, plus risks and dependencies | Must | C5 | agreed |
| BRD-112 | Customer requests are ranked by MoSCoW class first (Must, Should, Could, Won't), then by RICE score within each class; ties go to the broader evidence. MoSCoW says what is needed this quarter, RICE orders by value for effort inside each class, so the next sprint is the top of the ranking | Must | C4, C5 | agreed (MoSCoW first, owner 2026-11-20) |
| BRD-113 | The current and the next sprint are each checked against the capacity: the points of the items planned into the sprint, whatever their source, and of the items already delivered in it at the points they actually took (owner 2026-11-20: a delivery uses the sprint, it does not free it), with the bar red and the excess stated when the total exceeds it. An over-full sprint is the PO's informed choice: nothing is blocked, forced or advised | Must | C5, BRD-012 | agreed (per sprint, owner 2026-11-20) |
| BRD-114 | "Pourquoi ?", instant: the rationale of each input, the MoSCoW rationale, evidence by segment, quotes, the theme's trend, and the two neighbours in the ranking | Must | C6 | agreed |
| BRD-115 | "Pourquoi ?", on demand: a deeper explanation that compares the item with its neighbours and says when the evidence is thin; kept with the feature; it never changes a score | Should | C6 | agreed |
| BRD-116 | A sprint recommendation: the AI's cards for the next sprint, suggestions and arbitrages, each with its why (BRD-211, BRD-206), beside the capacity bars; the AI also writes a narrative, kept but not shown for now (RMP-110) | Must | C6, BRD-012 | agreed (cards, narrative not shown: owner 2026-11-23) |
| BRD-117 | The PO edits any RICE input: the ranking updates at once, the value is marked "ajusté par le PO" and locked for every later run (BRD-201) | Must | BRD-012 | agreed |
| BRD-118 | The PO marks an item retained, discarded or delivered (retenu, écarté, livré); a discarded or delivered item leaves the ranking and the AI's work, and keeps its values and stories. Marking it delivered asks one question, the points it actually took, prefilled with its effort, and counts it in the sprint it was delivered in | Should | BRD-012 | agreed (actual points, owner 2026-11-20) |
| BRD-119 | Prioritisation runs on demand and on its own when new evidence arrives; only the items whose evidence changed are re-estimated (BRD-205) | Must | BRD-012 | agreed |

### 6.3 Formaliser — write stories

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-120 | A story for a feature: title, En tant que / Je veux / Afin de | Must | C7 | agreed |
| BRD-121 | Three to six acceptance criteria in Given / When / Then form, each testable on its own | Must | C8 | agreed |
| BRD-122 | Relative complexity: T-shirt size and story points, with a rationale, anchored on the reference stories the PO sets (BRD-140) | Must | C9 | agreed |
| BRD-123 | Assumptions, open questions, an INVEST check, and a split suggestion when the story is L or XL | Must | C7 | agreed |
| BRD-124 | Regenerate with a free-text instruction from the PO ("découpe en deux", "mobile seulement"); every version is kept | Must | BRD-013 | agreed |
| BRD-125 | Copy a story as Markdown, ready to paste into Jira or Linear | Must | BRD-013 | agreed |
| BRD-126 | Stories are drafted on their own for Must items that have none, behind a switch the PO controls | Should | BRD-013, owner | agreed |
| BRD-127 | The PO edits a story in place | Could | BRD-013 | dropped for this phase (owner, 2026-11-19, BRD-703): an instruction plus the kept versions cover it; later: RMP-106 |
| BRD-128 | A story's points that drift more than one size from the RICE effort are flagged | Could | C9 | dropped for this phase (owner, 2026-11-19): first Could cut, nothing depends on it; later: RMP-107 |
| BRD-171 | « Prête pour le sprint ? »: every version of a story says whether it can go to the squads, from the PO's own rules (its size needs no split, its number of criteria is within the PO's range, its six INVEST checks pass), and names every reason when it cannot. Two answers only, ready or not yet; a story whose size calls for a split stays not ready until the item is split, its suggested slices shown; the PO may still declare it ready (BRD-173) | Should | C7, BRD-013, owner | agreed (owner, 2026-11-23: three checks; the blocking-question and drift checks left out) |
| BRD-172 | Stories are reached from the backlog: every item, on every tab, says whether it has a story, and its panel opens the item's story, or offers to write it when there is none; there is no separate list of stories | Should | BRD-013, owner | agreed (owner, 2026-11-23) |
| BRD-173 | « Validation PO »: the PO declares a version of a story ready even when the checks of BRD-171 do not all pass; the checks that failed stay shown, the PO withdraws the decision in one action, and a new version starts without it | Should | BRD-201, owner | agreed (owner, 2026-11-24) |

### 6.4 The assistant

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-130 | A chat on every screen, in French, that answers from stored data: what is rising this week, why A is above B (naming the trade-off from the stored rationales) | Must | C6, BRD-011, BRD-012 | agreed |
| BRD-131 | The assistant runs the screens' actions (prioritise now, edit the backlog, add a roadmap item, write or validate a story), asks before any change, and shows each step it takes. Analysing new feedback is not one of them: the scheduler does it, and the screen's « Analyser maintenant » (owner, 2026-11-24) | Should | BRD-012, BRD-013 | agreed |
| BRD-132 | Asked to prepare the next sprint, the assistant explains the next sprint's suggestions and arbitrages (BRD-211) within the capacity the PO set (BRD-140), and applies those the PO accepts; a capacity typed in the chat is not used (owner, 2026-11-24) | Should | BRD-012 | agreed |
| BRD-133 | The PO finds their past chats with the assistant, the latest used first, names each as they wish, and reopens one to go on where it stopped (owner, 2026-11-24) | Could | BRD-130 | agreed |

### 6.5 Administration — the PO owns the criteria

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-140 | The PO edits four rulebooks without a developer: product context (quarter goals, personas, segments, constraints); judgement rules (how to choose on the RICE scales, anchors, MoSCoW, evidence rules, tie-breakers, explanation rules); analysis rules (theme naming, request vs bug vs praise vs question, urgency, trend meaning); story standards (format, criteria rules, INVEST, complexity anchors and reference stories, split rules, definition of ready). Beside them the PO sets the sprint capacity and the roadmap's share (BRD-210), the RICE scales, the range of criteria and the story sizes | Must | BRD-012, BRD-013, owner | agreed |
| BRD-141 | Rulebooks are versioned; a change flags the backlog for re-prioritisation | Should | BRD-140, BRD-205 | agreed |
| BRD-142 | Credentials of the three channels are entered once in the administration screen and kept secret | Should | BRD-101, owner | agreed |
| BRD-143 | Switches: automatic story drafting, analysis batch size, AI model and effort per task, so cost and quality are traded without a release | Should | BRD-303, owner | agreed |

### 6.6 Pilotage: what changed, what waits, the plan beside the demand

The owner's changes of 2026-11-19 to the portal, confirmed when the first screens were built.

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-160 | The dashboard says what changed since the PO's last visit: new feedbacks, new themes, items whose rank moved, stories written; without a last visit, since the start of the week | Should | BRD-011, owner | agreed |
| BRD-161 | « À décider »: the dashboard lists what waits for the PO (a card for the next sprint still to decide (BRD-211), items carried over from an ended sprint, a new theme, feedbacks or items waiting, feedbacks that could not be analysed (BRD-306), a channel or the timer failing), each with one action where one applies; built from stored data, never by the AI; a card goes when its cause is gone; an over-full sprint is no card (BRD-113) | Must | BRD-011, BRD-012, owner | agreed (no capacity card, owner 2026-11-20) |
| BRD-162 | The roadmap lives in the backlog: the items of the PO's plan sit beside customer requests, each with its points given by the PO and the sprint the PO plans it into, or none yet (owner 2026-11-20: sprints only, quarters and « engagé » gone); the roadmap is listed by sprint, then title, the unplanned items last; the PO adds a roadmap item from the backlog. The roadmap stays outside the AI and the scores (§1.4): no estimate, score, rank or MoSCoW | Should | BRD-012, owner | agreed (outside the AI, owner 2026-11-19) |
| BRD-163 | Each sprint's capacity shows the roadmap's points, the customer requests' points and what is free, with the roadmap's share (BRD-210) as a marker; the share is informative, only the total is checked | Should | BRD-113, BRD-210, owner | agreed (informative, owner 2026-11-19) |
| BRD-164 | Plan or feedback: where customer demand contradicts the roadmap, the recommendation names the trade-off and proposes the MoSCoW changes that would settle it; the PO applies them or keeps the plan, and either answer is the PO's decision, kept for every later run | Should | BRD-116, BRD-206, owner | dropped (owner 2026-11-19): the roadmap stays outside the AI, the PO weighs it; trade-offs between customer requests stay (BRD-206) |
| BRD-165 | The PO's changes to the backlog (RICE inputs, MoSCoW, status, sprint, a roadmap item's points) are simulated at once, ranking and sprints recomputed, and saved together; nothing is stored before the PO saves | Must | BRD-117, BRD-302, owner | agreed |
| BRD-166 | A value the PO locked can be given back to the agent's estimate (« Rendre à l'agent ») | Could | BRD-201 | proposed |
| BRD-167 | The current and the next sprint at a glance: each with its content (items carried over first, then the roadmap, then customer requests by rank), its points against the capacity, the current sprint's delivered items counted at their actual points and shown apart; later sprints that hold items in short. An item not delivered when its sprint ends counts in the current sprint, flagged as carried over, without being moved. Every change of BRD-165 moves them at once | Must | BRD-012, BRD-113, owner | agreed (current and next, owner 2026-11-20) |
| BRD-168 | In the customer requests, the PO shows all of them, the bugs only or the requested features only, in one click, with the count of each | Should | BRD-012, owner | agreed |
| BRD-169 | The PO plans: the PO puts each item, roadmap or customer request, into a sprint (the current one, the next or a later one) or leaves it unplanned; nothing enters or leaves a sprint by itself. The AI's Must requests are proposals for the next sprint, planned in one action; an urgent bug goes into the current sprint only when the PO puts it there | Must | BRD-012, BRD-201, owner | agreed |
| BRD-170 | On schedule or late: per sprint, the points delivered against the capacity and the items carried over; over the last sprints, the average delivered (the velocity) beside the capacity; an item carried over twice is flagged | Should | BRD-012, owner | agreed |

### 6.7 Transparency

| ID | Requirement | Priority | Traces to | Status |
| --- | --- | --- | --- | --- |
| BRD-150 | The cost and latency of every AI run are visible in the portal: what a Monday morning costs | Should | BRD-303 | agreed |
| BRD-174 | The quality of the AI's work is visible: once a night, the work of the analyst, the prioritizer and the writer since the last review is scored against the PO's rules, and the Tableau de bord shows each agent's score, its change since the review before, and the work under the PO's bar with the rules it breaks | Should | BRD-003, BRD-150, owner | agreed (owner, 2026-11-24) |

## 7. Business rules

| ID | Rule | Status |
| --- | --- | --- |
| BRD-201 | The agent proposes, the PO disposes. Every estimate is editable; an edited value is locked and survives every later run | agreed |
| BRD-202 | Every number shown carries its "why" next to it | agreed |
| BRD-203 | Nothing leaves the product on its own: no write-back to the channels, no push to the squads' tools | agreed |
| BRD-204 | Scores, ranks and capacity follow a published formula the PO can check by hand; the AI estimates and explains, it never sets a score | agreed |
| BRD-205 | The ranking moves only where new evidence arrived or the PO changed something; the backlog does not shift on every message | agreed |
| BRD-206 | Breadth against depth is weighed in the open: a strategic account's loud request is set against broad demand and the trade-off is written down; quarter goals break ties; thin evidence lowers confidence | agreed |
| BRD-207 | Customer data minimisation: raw text and identity stay in the source system. PO Partner keeps a reference to the item, a pseudonymous customer key, segment, plan, dates and derived data. Quotes are short and scrubbed of names, emails and companies | agreed |
| BRD-208 | Counting customers: one customer per email address, else per author name, else per item; an anonymous submission counts as one customer of its own. Accepted limit: two people with the same name and no email count as one | agreed |
| BRD-209 | Segment is the role given in the source; tier is the plan | agreed |
| BRD-210 | Each sprint reserves a fixed share of its capacity for each source of work (§1.4): one share for the roadmap, the other for qualified customer requests, bugs and requested features. The PO sets the shares, for example 50 % and 50 %. For now the share is informative: shown, never enforced (RMP-111); what counts is the total against the capacity (BRD-113) | agreed (informative, owner 2026-11-19) |
| BRD-211 | The next sprint's cards: the AI walks the unplanned customer requests in ranking order and proposes, for the next sprint, suggestions (a request worth doing that fits in what the sprint has left on its own, saying which requests it competes with when they do not fit together) and arbitrages (a request that does not fit, but would once a request the PO planned into the sprint, ranked below it, comes out). A card never changes a MoSCoW label, which is for the quarter (BRD-112). The PO plans a suggestion, makes the swap, or keeps the plan; a card is checked against the plan as it is now, goes once answered or moot, and the next prioritization replaces them all. A suggestion shows whether it still fits as the PO plans | agreed (owner 2026-11-23) |

## 8. Quality requirements (business level)

| ID | Requirement | Status |
| --- | --- | --- |
| BRD-301 | Freshness: a new feedback is analysed and visible within two minutes of landing in its channel; within 30 seconds during the PoC review | proposed |
| BRD-302 | Responsiveness: an override re-ranks at once, without an AI call; a story arrives in 10 to 20 seconds; the assistant's answer streams as it is written | agreed |
| BRD-303 | Cost: a feedback costs a few cents to analyse; a full demo run costs under 1 USD | proposed |
| BRD-304 | Privacy (GDPR): BRD-207 holds in the database, the logs and the AI records; outside its source, feedback text goes only to the AI provider, inside a call, and PO Partner never stores it | agreed |
| BRD-305 | Access: only invited people (the PO, the PoC reviewers) reach the portal; the administration screen needs a second secret; access closes after the PoC review | agreed |
| BRD-306 | Resilience: every screen renders from stored results when the AI is unreachable; a failed analysis is retried at the next run, one problem feedback never holds back the others, and a feedback that still cannot be analysed after a few attempts is shown as not analysed, with its link to the original: no feedback is lost | agreed (retry rule decided by the owner, 2026-11-19) |
| BRD-307 | Consistency: the screens and the assistant show the same data; the assistant runs the screens' actions, analysis aside (BRD-131) | agreed |
| BRD-308 | Usability: a PO uses it without training; three screens follow the weekly workflow, the dashboard first, each opening on what needs a decision, and every backlog item opens its story; actions are one click, the assistant is on every screen | agreed (four screens: owner's change, 2026-11-19; three screens and the story from the backlog: owner, 2026-11-23) |
| BRD-309 | Accountability: every AI call is recorded with what triggered it, its cost and its outcome | agreed |
| BRD-310 | Language: French for everything the PO sees, AI outputs included | agreed |
| BRD-311 | Channel independence: a channel that is down, refuses its credentials or is not configured never stops the product; the other channels are read and analysed, its feedbacks wait without being lost or counted as failed, and the failure is shown in what waits for the PO (BRD-161) | agreed (owner, 2026-11-24: « if a channel doesn't work at demo time, don't block my product ») |

## 9. Demonstration data

| ID | Requirement | Status |
| --- | --- | --- |
| BRD-401 | Synthetic, in French, realistic in tone; generated with AI from a written design, then reviewed and edited by hand; the PoC reviewers are told so | agreed |
| BRD-402 | Delivered through the three live channels (sent as emails, opened as tickets, added to the comment form's table), never loaded into the product directly | agreed |
| BRD-403 | Planted structure that tests behaviour: duplicates in different words; one message carrying several requests; praise and questions as noise; a strategic account threatening to leave against broad demand; a theme that appears only in the last week; a bug cluster; segments across plans and roles | agreed |
| BRD-404 | Size: about 60 feedbacks over four weeks, about 20 per channel, about 8 underlying themes. Each feedback carries the date its author wrote it, and the weekly trend counts by that date, not by the day it reached the channel. An existing backlog of about a dozen roadmap features (§1.4), none born from feedback and no bug among them, each with the PO's points, a few planned into the current and the next sprint, the rest unplanned, is in place at the start | agreed (BRD-701, BRD-702 answered 2026-11-19) |
| BRD-405 | No prompt, rule or code path is written to answer a planted case; the dataset tests behaviour, it is never answered | agreed |
| BRD-406 | A hand-annotated subset (expected requests, themes, kinds) is the reference for BRD-004 | proposed |

## 10. Acceptance of the PoC

### 10.1 Acceptance scenarios (the demo of the PoC review, on the deployed URL)

| ID | Scenario | Covers | Status |
| --- | --- | --- | --- |
| BRD-501 | Monday morning: the inbox is already analysed; themes with trends and highlights are on screen; the three channels are named | BRD-101, BRD-104, BRD-107 | agreed |
| BRD-502 | New feedback arrives live, one per channel; within BRD-301 it shows analysed: requests extracted, a theme turns rising, a duplicate joins an existing item; the run's cost is shown | BRD-101 to BRD-105, BRD-150 | agreed |
| BRD-503 | Backlog: the changed candidates are re-prioritised; "Pourquoi ?" on the top item; the next sprint's cards say why, with figures, where broad demand meets a strategic account | BRD-110 to BRD-116, BRD-206, BRD-211 | agreed |
| BRD-504 | The PO disagrees: effort changed, the ranking updates at once, "ajusté par le PO"; a later run keeps the value | BRD-117, BRD-201, BRD-302 | agreed |
| BRD-505 | Story for the top item: criteria, complexity, open questions; regenerated with "découpe en deux", two split items, both versions kept; copied as Markdown | BRD-120 to BRD-125 | agreed |
| BRD-506 | Assistant: "Pourquoi A passe devant B ?" answered from the stored rationales naming the trade-off; "Prépare le prochain sprint" explains the next sprint's suggestions and arbitrages within capacity and asks before any change | BRD-130 to BRD-132 | agreed |
| BRD-507 | Privacy shown: a stored feedback holds no name, email or raw text, and opens its original in the source | BRD-207, BRD-108 | proposed |
| BRD-508 | Administration: a rulebook edited (the quarter goals, for instance); the backlog is flagged for re-prioritisation | BRD-140, BRD-141 | proposed |

### 10.2 Definition of done

1. The three blocks are usable on our examples, on the deployed URL.
2. BRD-501 to BRD-506 run end to end in one run, rehearsed on the deployed URL.
3. Automatic tests gate every deploy; evals have run and their report is kept; the targets of §4 are met or the gap is reported.
4. The five documents are up to date.

## 11. Hypotheses, constraints, assumptions

### 11.1 Business hypotheses to validate

| ID | Hypothesis | How it is tested |
| --- | --- | --- |
| BRD-601 | A PO wants a workflow (inbox → backlog → stories), not a chatbot; the chat is a companion | BRD-501 to BRD-505 run without the chat; the PoC reviewers' questions on UX |
| BRD-602 | Explainability is the feature: a score without a why is not trusted, a why the PO can edit is | BRD-114, BRD-117; BRD-503, BRD-504 |
| BRD-603 | About 60 realistic synthetic feedbacks are enough to show patterns, trends and traps | BRD-501 to BRD-503 on BRD-403 |

Two more hypotheses of the design session (one capable model with structured outputs beats a pipeline of small models; deterministic scoring in code) are design hypotheses, recorded as decisions in the HLD.

### 11.2 Constraints

| ID | Constraint |
| --- | --- |
| BRD-801 | Build budget: two days of eight hours, tests and deploy included; documentation is separate |
| BRD-802 | One PO, one product, one AI provider (the Claude API, paid by use) |
| BRD-803 | Free tiers of the channel tools; synthetic data only |
| BRD-804 | The brief leaves language, framework, models and tools free |

### 11.3 Assumptions

| ID | Assumption |
| --- | --- |
| BRD-811 | The PO works from a desktop browser, in French |
| BRD-812 | Support already tags tickets; the product does not depend on those tags |
| BRD-813 | Reach is counted in customers (BRD-208) and scaled per quarter as the judgement rules say |

## 12. Open questions for the owner

| ID | Question | Blocks |
| --- | --- | --- |
| BRD-701 | Answered 2026-11-19 by the owner: each synthetic item carries its original date. Moved into BRD-404 | BRD-104, BRD-404, BRD-501 |
| BRD-702 | Answered 2026-11-19 by the owner: the starting backlog of about 10 items is in scope. Moved into BRD-404 | BRD-105, BRD-404 |
| BRD-703 | Answered 2026-11-19 by the owner: not in this phase; read-only, regenerated with an instruction, copied as Markdown. Moved into BRD-127 | BRD-127 |
| BRD-704 | Confirm or change the proposed targets: BRD-001, BRD-003, BRD-004, BRD-301, BRD-303 | §4, §8 |
| BRD-705 | The cherry on the cake, decided last: privacy gate (an EU-hosted model scrubs text before Claude sees it), what-if prioritisation, or push to Jira with approval; the options not chosen stay in ROADMAP (RMP-205, RMP-101) | §5.3 |

## 13. Glossary

| Term | Meaning |
| --- | --- |
| Feedback | one item from a channel: an email, a ticket, a form submission |
| Request | something a customer asks for or reports inside a feedback: feature, improvement, bug, question, praise, other |
| Theme | a recurring topic in the customers' words, independent of what gets built |
| Trend | how a theme moves week to week: new, rising, stable, declining |
| Feature | a candidate or backlog item, backed by evidence; status candidat, retenu, écarté or livré |
| Roadmap | where the PO wants to take the product: vision and strategy, 6 to 12 months; the first source of work (§1.4). Its items are entered and sized by the PO, never received through a channel, never estimated by the AI |
| Customer request | what an existing customer needs, a bug or a requested feature, received through the channels; the second source of work (§1.4). In the portal: « Retours clients » |
| Evidence | the feedbacks that support a feature, with their segments and quotes |
| Segment, tier | the customer's role and plan, as given in the source (BRD-209) |
| RICE | Reach × Impact × Confidence ÷ Effort; scales set in the judgement rules |
| MoSCoW | Must, Should, Could, Won't for the quarter (BRD-112); the next sprint's cards never change it (BRD-211) |
| Override | a value the PO set by hand; locked against every later run |
| Suggestion | a card proposing to plan one unplanned customer request into the next sprint, where it fits on its own (BRD-211) |
| Arbitrage | a card proposing to take a request the PO planned out of the next sprint and put a higher-ranked one in its place (BRD-211) |
| Rulebook | a text the PO owns and edits, given to the AI with every judgment: product context, judgement rules, analysis rules, story standards |
| Story | En tant que / Je veux / Afin de, with acceptance criteria, complexity, assumptions, open questions |
| INVEST | Independent, Negotiable, Valuable, Estimable, Small, Testable |
| PoC review | the live session where the PoC is shown to the reviewers the client invites, on the deployed URL |
| Loud minority | a few vocal customers, often one strategic account, whose weight must be set against broad demand |

## Traceability

The brief is not ours and has no IDs of our own, so this register is keyed by its capabilities; each item above also names what it traces to. Every other document's register is keyed by its own items.

### To the brief: expected capabilities

| Capability | Requirements | Acceptance | Depth beyond the minimum |
| --- | --- | --- | --- |
| C1 process feedback | BRD-101, BRD-102, BRD-106, BRD-168 | BRD-501, BRD-502 | three live channels; bugs kept apart, and shown apart in one click |
| C2 patterns and trends | BRD-104, BRD-160 | BRD-501, BRD-502 | weekly trend, segments behind each theme; what changed since the last visit |
| C3 extract requests | BRD-102, BRD-103, BRD-105 | BRD-502 | several requests per message; merge with the existing backlog |
| C4 score on several criteria | BRD-110, BRD-112 | BRD-503 | AI estimates with a rationale each; score computed (BRD-204); customer requests only, the roadmap sized by the PO (BRD-162) |
| C5 frameworks | BRD-110, BRD-111, BRD-113, BRD-163, BRD-167, BRD-169 | BRD-503 | RICE and MoSCoW together; the PO plans sprints, the AI's Musts proposed; capacity checked per sprint, the roadmap's share shown |
| C6 explain and justify | BRD-114, BRD-115, BRD-116, BRD-130, BRD-133, BRD-161, BRD-165, BRD-167, BRD-170, BRD-211 | BRD-503, BRD-504, BRD-506 | two levels of "Pourquoi ?"; the next sprint's suggestions and arbitrages, each with its why; what waits for a decision; edits simulated before they are saved; the current and the next sprint's content and budget; on schedule or late |
| C7 standard stories | BRD-120, BRD-123, BRD-124, BRD-171, BRD-172, BRD-173 | BRD-505 | INVEST check, split suggestion, versions; ready for a sprint or not, with its reasons, and the PO's word over the checks; each item's story reached from the backlog |
| C8 acceptance criteria | BRD-121 | BRD-505 | Given / When / Then, testable one by one |
| C9 relative complexity | BRD-122, BRD-128 | BRD-505 | T-shirt and points anchored on reference stories |

### Down the chain

Where each BRD item is designed, built and verified: the Traceability registers of HLD (`HLD-nnn`, product design) and ARCHITECTURE (`ARC-nnn`, infrastructure) name the BRD items each design item serves; the LLD register (`LLD-nnn`) names the HLD and ARC items each module builds; the TEST_BOOK register (`TST-nnn`) names the LLD items each test verifies, and the acceptance scenarios (5xx) and objectives (00x) each check covers. The links are kept there, in the lower documents, so this document stays business-only.

## Change log

| Version | Date | Change |
| --- | --- | --- |
| 0.1 | 2026-11-19 | First version, from the brief, the design session pack of 2026-11-18 and the decisions agreed in HLD and ARCHITECTURE |
| 0.2 | 2026-11-19 | Three-letter document codes and the trace chain: Traceability moved last with a "down the chain" part, citations as `BRD <ID>`; open questions now §12, glossary §13 |
| 0.3 | 2026-11-19 | Owner's correction: the three-letter codes belong to item numbering, not to file names. Every item numbered `BRD-nnn`, before any commit of the BRD (the one renumbering allowed): OBJ-n → BRD-00n, jobs J1–J3 → BRD-011 to BRD-013, FR-nn → BRD-1nn, RULE-nn → BRD-2nn, NFR-nn → BRD-3nn, DATA-nn → BRD-4nn, AC-nn → BRD-5nn, H1, H2, H5 → BRD-601 to BRD-603, Q-n → BRD-70n; constraints and assumptions numbered BRD-801 to BRD-804, BRD-811 to BRD-813. "Source" columns renamed "Traces to"; no reference up to the HLD left |
| 0.4 | 2026-11-19 | Owner's answers to BRD-701 and BRD-702: each feedback carries its original date, which the weekly trend counts by; the starting backlog of about 10 items is in scope. BRD-404 agreed |
| 0.5 | 2026-11-19 | Owner's correction: the BRD speaks about PO Partner only. Removed whatever concerned how the PoC itself is judged or presented, not the product (§1.1, §2, §5, §8 to §11, Traceability); the people shown the PoC are the PoC reviewers, in the PoC review (§2, glossary) |
| 0.6 | 2026-11-19 | Owner's decision on the retry rule (M7): BRD-306 now says that one problem feedback never holds back the others, and that a feedback still not analysed after a few attempts is shown as not analysed, with its link |
| 0.7 | 2026-11-19 | Owner's changes to the portal, confirmed when the first screens were built (M15): four workflow screens (§5.1, BRD-308), the inbox's filters on the Feedbacks screen (BRD-109); new §6.6 with BRD-160 to BRD-165 agreed and BRD-166 proposed; Transparency becomes §6.7 |
| 0.8 | 2026-11-19 | Owner's decisions on the writer plan: BRD-703 answered, BRD-127 (edit in place) and BRD-128 (drift flag) dropped for this phase |
| 0.9 | 2026-11-19 | Owner's definitions of the two sources of work, the roadmap and customer requests (bugs, requested features): new §1.4 and two glossary terms; new rule BRD-210, a fixed share of each sprint's capacity for each source. BRD-404: the starting backlog is about a dozen roadmap features, no bug, since bugs are customer requests |
| 1.0 | 2026-11-19 | Owner's decisions on the roadmap (M18): it stays outside the AI and the scores, sized by the PO, committed to the next sprint (§1.4, BRD-162); capacity checked on the total (BRD-113), the share informative (BRD-163, BRD-210); BRD-164 dropped; « livré » status (BRD-118); new BRD-167 (the next sprint at a glance) and BRD-168 (customer requests by kind); BRD-161, BRD-404 and the brief's register follow |
| 1.1 | 2026-11-20 | Owner's decision: BRD-112 ranks customer requests by MoSCoW class first, then by RICE score within each class, so the ranking and the next sprint agree |
| 1.2 | 2026-11-20 | Owner's decision: a roadmap target is a calendar quarter, no longer free text (sprint labels go: « engagé » already means the next sprint); the roadmap is listed committed first, then by quarter (BRD-162, BRD-404) |
| 1.3 | 2026-11-20 | Owner's decisions on sprint planning (M19): the sprint is the only planning unit (§1.4; quarters and « engagé » gone, BRD-162, BRD-404); the PO plans every item into a sprint, the AI's Musts are proposals (new BRD-169); the current and the next sprint (BRD-167), each checked against the capacity, over-full being the PO's choice (BRD-113, BRD-163, BRD-161 loses its capacity card); « Livré » asks the actual points (BRD-118); on schedule or late (new BRD-170) |
| 1.4 | 2026-11-20 | Owner's correction: an item delivered in a sprint keeps using that sprint's capacity, at the points it actually took (BRD-113, BRD-167) |
| 1.5 | 2026-11-23 | Owner's decisions on the sprint recommendation: trade-offs become the next sprint's cards, suggestions and arbitrages, which never change a MoSCoW label (new BRD-211; BRD-116, BRD-161, BRD-503 and the C6 register amended); the AI's narrative is kept but not shown |
| 1.6 | 2026-11-23 | Owner's decisions on the stories (M20): « Prête pour le sprint ? » from the PO's rules, two answers, a story to split stays not ready (new BRD-171); stories reached from the backlog, no separate list (new BRD-172); three workflow screens (§5.1, BRD-308); the C7 register follows |
| 1.7 | 2026-11-24 | Owner's decision: « Validation PO », the PO's word over the readiness checks, per version (new BRD-173; BRD-171 and the C7 register follow) |
| 1.8 | 2026-11-24 | Owner's decisions on the assistant: it runs the screens' actions, analysis aside (BRD-131, BRD-307); « Prépare le prochain sprint » works within the capacity the PO set, not a figure typed in the chat (BRD-132, BRD-506) |
| 1.9 | 2026-11-24 | Owner's decisions on the two other channels (M24): Gmail reads only the mails whose subject holds a word the PO sets (BRD-101); a channel never stops the product (new BRD-311) |
| 1.10 | 2026-11-24 | Owner's decision: the assistant's past chats are listed, named at will and reopened (new BRD-133) |
| 1.11 | 2026-11-24 | Documents pass (owner: align with the code, gather the roadmap), no decision changed: statements aligned with the built product (§3, §5.1, BRD-140, BRD-161, BRD-402, BRD-508, the glossary's MoSCoW); each exclusion's trigger and the futures of BRD-116, BRD-127, BRD-128, BRD-210 and BRD-705 now cite the new ROADMAP (§5.2) |
| 1.12 | 2026-11-24 | Owner's decisions: the agents' work is reviewed each night and shown on the Tableau de bord (new BRD-174, measuring BRD-003 in part); the PO of the case is named Alexis (§1, §2). Built the same day: the review fixes (M25), the portal ↔ API contract (M27), the nightly review (M28) |
