# PO Partner — Business Requirements Document

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 2.0, 2026-11-25. The business only: the problem, the people, the objectives, the scope, what the PO must be able to do, the business rules, the quality expected, the demonstration data and the acceptance of the PoC. Every item is agreed unless marked proposed.

## 1. Context and problem

### 1.1 The client's brief

A SaaS startup builds a project-management platform. Its Product Owner is overwhelmed by customer feedback and feature requests arriving through several channels (emails, tickets, comments) and must re-prioritise the backlog continuously. The mission: an AI agent that assists the PO daily on three time-consuming tasks, three blocks, all required: Comprendre (analyse feedback), Arbitrer (prioritise), Formaliser (write). No dataset is provided. The brief expects nine capabilities; each requirement names those it answers (§6).

| Capability | Block |
| --- | --- |
| C1 — process feedback from emails, tickets and comments | Comprendre |
| C2 — identify recurring patterns and trends | Comprendre |
| C3 — extract feature requests | Comprendre |
| C4 — score features on several criteria | Arbitrer |
| C5 — apply prioritisation frameworks (MoSCoW, RICE) | Arbitrer |
| C6 — explain and justify the recommendations | Arbitrer |
| C7 — generate user stories structured to the standards | Formaliser |
| C8 — propose relevant acceptance criteria | Formaliser |
| C9 — estimate relative development complexity | Formaliser |

### 1.2 Our instance

**Taskflow**, a fictional project-management SaaS: about 2,000 paying teams, plans Free, Pro and Enterprise. **Alexis** is its only PO, for two squads, about 40 story points per two-week sprint.

| Channel | Volume | Shape |
| --- | --- | --- |
| Emails to support and to the PO | ~15 / week | long, mixed, often several requests in one mail |
| Support tickets | ~20 / week | short, tagged by support, bugs mixed with requests |
| In-app comments and NPS verbatims | ~15 / week | one-liners, emotional, sometimes praise |

### 1.3 Problem statement

The PO spends hours reading feedback that is scattered, repetitive and noisy, keeps a request list nobody trusts, re-argues the same priorities every sprint, and writes stories late. Loud voices win over broad evidence because breadth is invisible. The PO needs to know what customers say, decide and defend the next sprint, and hand the squads stories they can start, in a fraction of today's time.

### 1.4 The two sources of work

Everything the squads build comes from the roadmap, where the PO wants to take the product, or from customer requests, what existing customers need (« Retours clients » in the portal).

| Source | Origin | Question | Horizon |
| --- | --- | --- | --- |
| Roadmap | vision and strategy | Where is the product going, and why? | 6 to 12 months |
| Customer requests: bugs | the product does not do what it promises | What is the impact? | by severity |
| Customer requests: features | a need a customer expressed | Useful to several customers, consistent with the roadmap? | to be qualified |

Customer requests arrive through the three channels (BRD-101); roadmap items never do: the PO enters them (BRD-162). Decided by product and carrying no customer evidence by definition, the roadmap stays outside the AI and the scores: the PO sizes and plans it; the AI estimates, ranks and weighs customer requests only. Each sprint reserves a share of its capacity for each source (BRD-210). The sprint is the only planning unit.

## 2. Stakeholders

| Stakeholder | Interest | Role in the PoC |
| --- | --- | --- |
| Product Owner (Alexis) | less reading, defensible decisions, ready stories | only user |
| Squads (developers, dev lead, designer) | stories they can start without a second round of questions | receive the stories, copied out by the PO |
| CEO, sales lead | priorities that serve the quarter goals and key accounts | receive and challenge the PO's decisions |
| Support team | requests acknowledged, bugs routed | write and tag the tickets |
| Customers | being heard, their personal data respected | authors of the feedback, data subjects |
| PoC reviewers, invited by the client | a thought-through, defensible solution | evaluate the PoC in its review |

## 3. Jobs to be done

- **BRD-011 — Know what customers are saying without reading everything.** What is new, what is growing, who says it. Today: three hours of reading every Monday, trends noticed late. Done when the week is understood from highlights and themes, the source one click away.
- **BRD-012 — Decide the next sprint and defend it.** To the CEO, sales and the squads. Today: a spreadsheet nobody trusts, the same debate every sprint, loud accounts win by default. Done when every rank has a visible why, trade-offs are named, and the PO's own judgment overrides and sticks.
- **BRD-013 — Hand the squads stories they can start.** Today: stories written late on Thursday, questions come back. Done when a story carries its criteria, complexity, assumptions and open questions, ready to copy into the squads' tool.

The target week: on Monday the feedback is already analysed (BRD-011); the backlog is ranked and explained, the PO adjusts it and builds the sprint (BRD-012); stories are drafted and refined for the retained items (BRD-013); the assistant answers and acts from every screen (BRD-131).

## 4. Objectives and success measures

- **BRD-001 — Know the week without reading everything.** Measure: time to grasp what is new from highlights and themes. Target: under 5 minutes, against 3 hours today. *BRD-011 · proposed*
- **BRD-002 — Decide and defend.** Measure: ranked items whose every RICE input and MoSCoW label carries a rationale. Target: 100 %. *BRD-012*
- **BRD-003 — Stories the squads can start.** Measure: rubric score on stories (INVEST, testable criteria, no invented scope). Target: at least 4 / 5 on average. *BRD-013 · proposed*
- **BRD-004 — Analysis the PO can rely on.** Measure: request recall and theme precision on the hand-annotated set (BRD-406). Target: at least 0.8 each. *BRD-011 · proposed*
- **BRD-005 — Customer trust.** Measure: names, emails or raw feedback text found in the database or the logs. Target: none.

## 5. Scope

### 5.1 In scope (this phase)

- The three blocks of the brief, end to end, on our examples.
- Three live channels, read-only: an email mailbox, a ticketing tool, an in-app comment and NPS form.
- A portal of three workflow screens (Tableau de bord, Feedbacks, Backlog), where each backlog item opens its story; an administration screen; an assistant on every screen.
- Criteria owned by the PO (BRD-140), the AI's cost and quality in view (BRD-150, BRD-174), a synthetic French dataset (§9).

### 5.2 Out of scope (this phase)

Business exclusions of this phase. What would bring each one in, and the shape it takes, is in ROADMAP.

| Item | Why not now | Roadmap |
| --- | --- | --- |
| Several users, roles, read-only access for stakeholders | one PO in the PoC | RMP-401 |
| User accounts and sign-in | access by invitation for the PoC review (BRD-305) | RMP-402 |
| Writing back to the channels; pushing stories to Jira, Linear or Slack | BRD-203; copy as Markdown covers the hand-over | RMP-101 |
| Weekly digest by email or Slack | not visible in a live demo | RMP-102 |
| Several products or workspaces | one product, Taskflow | RMP-103 |
| Mobile use | the PO works at a desk | RMP-104 |
| Languages other than French for the PO-facing product | French-speaking PO and customers | RMP-105 |
| Real customer data | synthetic only (BRD-401) | RMP-302 |

### 5.3 Cut order if the build runs late (proposed)

Never cut: the three blocks, the « Pourquoi ? » of the backlog, the live channels, the deployed URL. Cut first, in this order: the cherry on the cake (BRD-705); Could items; evals, reduced to contract tests and a hand-written verification; the assistant's actions (BRD-131, BRD-132), leaving an assistant that explains only.

## 6. Functional requirements

Priority is MoSCoW for this phase. Each requirement's tags give its priority and what it answers: the brief's capabilities (§1.1), a job or another item.

### 6.1 Comprendre — analyse feedback

- **BRD-101 — Feedback from the three channels reaches the product on its own, without the PO copying anything.** In the mailbox, only mails whose subject holds a word the PO sets are read, so a personal mailbox can serve. *Must · C1*
- **BRD-102 — Each feedback gets a one-line summary, a sentiment, an urgency, and the requests it carries.** Each request is classed feature, improvement, bug, question, praise or other, and backed by a short customer quote. *Must · C1 · C3*
- **BRD-103 — One message with several requests yields several requests.** Praise and questions are recognised as such and not counted as requests. *Must · C3*
- **BRD-104 — Recurring themes, with counts, the segments that raise them, and a weekly trend.** Trend: new, rising, stable, declining. An existing theme name is reused before a new one is created. *Must · C2*
- **BRD-105 — Requests that mean the same thing in different words merge into one feature candidate.** A request matching an existing backlog item adds evidence to it instead of creating a duplicate. *Must · C3*
- **BRD-106 — Bug reports are kept apart from feature requests, and grouped.** An urgent cluster is visible. *Should · C1*
- **BRD-107 — Highlights: a 30-second read of what is new.** A short list each analysis keeps up to date; the first five are shown, the new ones flagged. *Should · BRD-011*
- **BRD-108 — Each feedback opens the original in its source system.** The product shows the derived view only (BRD-207). *Must · BRD-011*
- **BRD-109 — The Feedbacks screen filters by channel, segment, period and status; a theme opens its feedbacks.** *Should · BRD-011 · proposed*

### 6.2 Arbitrer — prioritise

- **BRD-110 — Every candidate gets RICE inputs (reach, impact, confidence, effort), each with a rationale citing its evidence.** On scales the PO sets (BRD-140). *Must · C4 · C5*
- **BRD-111 — Every candidate gets a MoSCoW label with a rationale, plus risks and dependencies.** *Must · C5*
- **BRD-112 — Customer requests are ranked by MoSCoW class first, then by RICE score within each class.** Ties go to the broader evidence. MoSCoW says what is needed this quarter, RICE orders by value for effort inside each class, so the next sprint is the top of the ranking. *Must · C4 · C5*
- **BRD-113 — The current and the next sprint are each checked against the capacity.** Each counts the points of the items planned into it, whatever their source, and of the items already delivered in it at the points they actually took: a delivery uses the sprint, it does not free it. Over capacity, the bar turns red and the excess is stated. An over-full sprint is the PO's informed choice: nothing is blocked, forced or advised. *Must · C5 · BRD-012*
- **BRD-114 — « Pourquoi ? », instant.** The rationale of each input and of the MoSCoW label, evidence by segment, quotes, the theme's trend, and the two neighbours in the ranking. *Must · C6*
- **BRD-115 — « Pourquoi ? », on demand: a deeper explanation.** It compares the item with its neighbours and says when the evidence is thin; kept with the feature, it never changes a score. *Should · C6*
- **BRD-116 — A recommendation for the next sprint: the AI's cards, each with its why.** Suggestions and arbitrages (BRD-211, BRD-206), beside the capacity bars. *Must · C6 · BRD-012*
- **BRD-117 — The PO edits any RICE input and the ranking updates at once.** The value is marked « ajusté par le PO » and locked for every later run (BRD-201). *Must · BRD-012*
- **BRD-118 — The PO marks an item retained, discarded or delivered (retenu, écarté, livré).** A discarded or delivered item leaves the ranking and the AI's work, and keeps its values and stories. « Livré » asks the points the item actually took, prefilled with its effort, and counts them in the sprint it was delivered in. *Should · BRD-012*
- **BRD-119 — Prioritisation runs on demand, and on its own when new evidence arrives.** Only the items whose evidence changed are re-estimated (BRD-205). *Must · BRD-012*

### 6.3 Formaliser — write stories

- **BRD-120 — A story for a feature: a title, En tant que / Je veux / Afin de.** *Must · C7*
- **BRD-121 — Three to six acceptance criteria in Given / When / Then form, each testable on its own.** *Must · C8*
- **BRD-122 — Relative complexity: T-shirt size and story points, with a rationale.** Anchored on the reference stories the PO sets (BRD-140). *Must · C9*
- **BRD-123 — Assumptions, open questions, an INVEST check, and a split suggestion when the story is L or XL.** *Must · C7*
- **BRD-124 — Regenerate with a free-text instruction from the PO.** « découpe en deux », « mobile seulement »; every version is kept. *Must · C7 · BRD-013*
- **BRD-125 — Copy a story as Markdown, ready to paste into Jira or Linear.** *Must · BRD-013*
- **BRD-126 — Stories are drafted on their own for Must items that have none, behind a switch the PO controls.** *Should · BRD-013*
- **BRD-171 — « Prête pour le sprint ? »: every version of a story says whether it can go to the squads, from the PO's own rules.** Three checks: its size needs no split, its number of criteria is within the PO's range, its six INVEST checks pass. Two answers only, ready or not yet, with every reason. A story whose size calls for a split stays not ready until the item is split, its suggested slices shown; the PO may still declare it ready (BRD-173). *Should · C7 · BRD-013*
- **BRD-172 — Stories are reached from the backlog.** Every item, on every tab, says whether it has a story; its panel opens the story, or offers to write it. There is no separate list of stories. *Should · C7 · BRD-013*
- **BRD-173 — « Validation PO »: the PO declares a version of a story ready even when the checks of BRD-171 do not all pass.** The failed checks stay shown; the PO withdraws the decision in one action; a new version starts without it. *Should · C7 · BRD-201*

### 6.4 The assistant

- **BRD-130 — A chat on every screen, in French, that answers from stored data.** What is rising this week, why A is above B, naming the trade-off from the stored rationales. *Must · C6 · BRD-011 · BRD-012*
- **BRD-131 — The assistant runs the screens' actions, asks before any change, and shows each step it takes.** Prioritise now, edit the backlog, add a roadmap item, write or validate a story. Analysing new feedback is not one of them: it stays automatic, and on the screen's « Analyser maintenant ». *Should · BRD-012 · BRD-013*
- **BRD-132 — « Prépare le prochain sprint »: the assistant explains the next sprint's suggestions and arbitrages, and applies those the PO accepts.** The cards of BRD-211, within the capacity the PO set (BRD-140); a capacity typed in the chat is not used. *Should · BRD-012*
- **BRD-133 — The PO finds past chats, names each at will, and reopens one to go on where it stopped.** Latest used first. *Could · C6 · BRD-130*

### 6.5 Administration — the PO owns the criteria

- **BRD-140 — The PO edits four rulebooks without a developer.** Product context (quarter goals, personas, segments, constraints); judgement rules (choosing on the RICE scales, anchors, MoSCoW, evidence rules, tie-breakers, explanation rules); analysis rules (theme naming, request vs bug vs praise vs question, urgency, trend meaning); story standards (format, criteria rules, INVEST, complexity anchors and reference stories, split rules, definition of ready). Beside them the PO sets the sprint capacity and the roadmap's share (BRD-210), the RICE scales, the range of criteria and the story sizes. *Must · BRD-012 · BRD-013*
- **BRD-141 — Rulebooks are versioned; a change flags the backlog for re-prioritisation.** *Should · BRD-140 · BRD-205*
- **BRD-142 — Credentials of the three channels are entered once in the administration screen and kept secret.** *Should · BRD-101*
- **BRD-143 — Switches trade cost against quality without a release.** Automatic story drafting, analysis batch size, AI model and effort per task. *Should · BRD-303*

### 6.6 Pilotage — what changed, what waits, the plan beside the demand

- **BRD-160 — The dashboard says what changed since the PO's last visit.** New feedbacks, new themes, items whose rank moved, stories written; without a last visit, since the start of the week. *Should · C2 · BRD-011*
- **BRD-161 — « À décider »: the dashboard lists what waits for the PO, each with one action where one applies.** The next sprint still to decide (BRD-211), items carried over from an ended sprint, a new theme, feedbacks or items waiting, feedbacks that could not be analysed (BRD-306), a channel or the scheduled analysis failing. Built from stored data, never by the AI; a card goes when its cause is gone; an over-full sprint is no card (BRD-113). *Must · C6 · BRD-011 · BRD-012*
- **BRD-162 — The roadmap lives in the backlog, beside customer requests.** Each item carries its points, given by the PO, and the sprint the PO plans it into, or none yet. Listed by sprint, then title, unplanned items last; the PO adds a roadmap item from the backlog. Outside the AI and the scores (§1.4): no estimate, score, rank or MoSCoW. *Should · BRD-012*
- **BRD-163 — Each sprint's capacity shows the roadmap's points, the customer requests' points and what is free.** The roadmap's share (BRD-210) is a marker, informative only; only the total is checked. *Should · C5 · BRD-113 · BRD-210*
- **BRD-165 — The PO's changes to the backlog are simulated at once and saved together.** RICE inputs, MoSCoW, status, sprint, a roadmap item's points: ranking and sprints recomputed on every change; nothing is stored before the PO saves. *Must · C6 · BRD-117 · BRD-302*
- **BRD-166 — A value the PO locked can be given back to the agent's estimate (« Rendre à l'agent »).** *Could · BRD-201 · proposed*
- **BRD-167 — The current and the next sprint at a glance.** Each with its content (carried-over items first, then the roadmap, then customer requests by rank) and its points against the capacity; the current sprint's delivered items counted at their actual points and shown apart; later sprints in short. An item not delivered when its sprint ends counts in the current sprint, flagged as carried over, without being moved. Every change of BRD-165 moves them at once. *Must · C5 · C6 · BRD-012 · BRD-113*
- **BRD-168 — In the customer requests, the PO shows all of them, the bugs only or the requested features only, in one click, with the count of each.** *Should · C1 · BRD-012*
- **BRD-169 — The PO plans: each item goes into a sprint, or stays unplanned.** The current sprint, the next or a later one; nothing enters or leaves a sprint by itself. The AI's Must requests are proposals for the next sprint, planned in one action; an urgent bug goes into the current sprint only when the PO puts it there. *Must · C5 · BRD-012 · BRD-201*
- **BRD-170 — On schedule or late.** Per sprint, the points delivered against the capacity and the items carried over; over the last sprints, the average delivered (the velocity) beside the capacity; an item carried over twice is flagged. *Should · C6 · BRD-012*

### 6.7 Transparency

- **BRD-150 — The cost and latency of every AI call are visible in the portal.** What a Monday morning costs. *Should · BRD-303*
- **BRD-174 — The quality of the AI's work is visible.** Once a night, the analysis, prioritisation and stories produced since the last review are scored against the PO's rules; the Tableau de bord shows each one's score, its change since the review before, and the work under the PO's bar with the rules it breaks. *Should · BRD-003 · BRD-150*

## 7. Business rules

- **BRD-201 — The agent proposes, the PO disposes.** Every estimate is editable; an edited value is locked and survives every later run.
- **BRD-202 — Every number shown carries its why next to it.**
- **BRD-203 — Nothing leaves the product on its own.** No write-back to the channels, no push to the squads' tools.
- **BRD-204 — Scores, ranks and capacity follow a published formula the PO can check by hand.** The AI estimates and explains; it never sets a score.
- **BRD-205 — The ranking moves only where new evidence arrived or the PO changed something.** The backlog does not shift on every message.
- **BRD-206 — Breadth against depth is weighed in the open.** A strategic account's loud request is set against broad demand and the trade-off is written down; quarter goals break ties; thin evidence lowers confidence.
- **BRD-207 — Customer data minimisation: raw text and identity stay in the source system.** PO Partner keeps a reference to the item, a pseudonymous customer key, segment, plan, dates and derived data. Quotes are short and scrubbed of names, emails and companies.
- **BRD-208 — Counting customers: one per email address, else per author name, else per item.** An anonymous submission counts as one customer of its own. Accepted limit: two people with the same name and no email count as one.
- **BRD-209 — Segment is the role given in the source; tier is the plan.**
- **BRD-210 — Each sprint reserves a share of its capacity for each source of work (§1.4).** The PO sets the shares, for example 50 % for the roadmap and 50 % for customer requests. For now the share is informative, shown and never enforced (RMP-111); what counts is the total against the capacity (BRD-113).
- **BRD-211 — The next sprint's cards: the AI's suggestions and arbitrages.** The AI walks the unplanned customer requests in ranking order. A suggestion: a request worth doing that fits on its own in what the sprint has left, naming the requests it competes with when they do not fit together. An arbitrage: a request that does not fit, but would once a request the PO planned into the sprint, ranked below it, comes out. A card never changes a MoSCoW label, which is for the quarter (BRD-112). The PO plans a suggestion, makes the swap, or keeps the plan; a card is checked against the plan as it is now, goes once answered or moot, and the next prioritisation replaces them all. A suggestion shows whether it still fits as the PO plans. *C6*

## 8. Quality requirements (business level)

- **BRD-301 — Freshness: a new feedback is analysed and visible within two minutes of landing in its channel.** Within 30 seconds during the PoC review. *proposed*
- **BRD-302 — Responsiveness: an override re-ranks at once, without an AI call.** A story arrives in 10 to 20 seconds; the assistant's answer streams as it is written.
- **BRD-303 — Cost: a feedback costs a few cents to analyse; a full demo run costs under 1 USD.** *proposed*
- **BRD-304 — Privacy (GDPR): BRD-207 holds in the database, the logs and the AI records.** Outside its source, feedback text goes only to the AI provider, inside a call, and PO Partner never stores it.
- **BRD-305 — Access: only invited people, the PO and the PoC reviewers, reach the portal.** The administration screen needs a second secret; access closes after the PoC review.
- **BRD-306 — Resilience: every screen renders from stored results when the AI is unreachable.** A failed analysis is retried at the next run; one problem feedback never holds back the others; a feedback that still cannot be analysed after a few attempts is shown as not analysed, with its link to the original. No feedback is lost.
- **BRD-307 — Consistency: the screens and the assistant show the same data.** The assistant runs the screens' actions, analysis aside (BRD-131).
- **BRD-308 — Usability: a PO uses it without training.** Three screens follow the weekly workflow, the dashboard first, each opening on what needs a decision; every backlog item opens its story; actions are one click; the assistant is on every screen.
- **BRD-309 — Accountability: every AI call is recorded with what triggered it, its cost and its outcome.**
- **BRD-310 — Language: French for everything the PO sees, AI outputs included.**
- **BRD-311 — Channel independence: a channel that is down, refuses its credentials or is not configured never stops the product.** The other channels are read and analysed; its feedbacks wait without being lost or counted as failed, and the failure is shown in « À décider » (BRD-161).

## 9. Demonstration data

- **BRD-401 — Synthetic, in French, realistic in tone.** Generated with AI from a written design, then reviewed and edited by hand; the PoC reviewers are told so.
- **BRD-402 — Delivered through the three live channels, never loaded into the product directly.** Sent as emails, opened as tickets, submitted through the comment form.
- **BRD-403 — Planted structure that tests behaviour.** Duplicates in different words; one message carrying several requests; praise and questions as noise; a strategic account threatening to leave against broad demand; a theme that appears only in the last week; a bug cluster; segments across plans and roles.
- **BRD-404 — About 60 feedbacks over four weeks, about 20 per channel, about 8 underlying themes.** Each feedback carries the date its author wrote it, and the weekly trend counts by that date, not by the day it reached the channel. At the start, a backlog of about a dozen roadmap features (§1.4), none born from feedback and no bug among them, each with the PO's points, a few planned into the current and the next sprint.
- **BRD-405 — No prompt, rule or code path is written to answer a planted case.** The dataset tests behaviour; it is never answered.
- **BRD-406 — A hand-annotated subset (expected requests, themes, kinds) is the reference for BRD-004.** *proposed*

## 10. Acceptance of the PoC

### 10.1 Acceptance scenarios

The demo of the PoC review, on the deployed URL.

- **BRD-501 — Monday morning: the inbox is already analysed.** Themes with trends and highlights are on screen; the three channels are named. Covers BRD-101, BRD-104, BRD-107.
- **BRD-502 — New feedback arrives live, one per channel.** Within BRD-301 it shows analysed: requests extracted, a theme turns rising, a duplicate joins an existing item; the run's cost is shown. Covers BRD-101 to BRD-105, BRD-150.
- **BRD-503 — Backlog: the changed candidates are re-prioritised.** « Pourquoi ? » on the top item; the next sprint's cards say why, with figures, where broad demand meets a strategic account. Covers BRD-110 to BRD-116, BRD-206, BRD-211.
- **BRD-504 — The PO disagrees: effort changed, the ranking updates at once, « ajusté par le PO ».** A later run keeps the value. Covers BRD-117, BRD-201, BRD-302.
- **BRD-505 — Story for the top item: criteria, complexity, open questions.** Regenerated with « découpe en deux »: two split items, both versions kept; copied as Markdown. Covers BRD-120 to BRD-125.
- **BRD-506 — Assistant: « Pourquoi A passe devant B ? », then « Prépare le prochain sprint ».** The first is answered from the stored rationales, naming the trade-off; the second explains the next sprint's suggestions and arbitrages within capacity and asks before any change. Covers BRD-130 to BRD-132.
- **BRD-507 — Privacy shown: a stored feedback holds no name, email or raw text, and opens its original in the source.** Covers BRD-207, BRD-108. *proposed*
- **BRD-508 — Administration: a rulebook edited, the quarter goals for instance; the backlog is flagged for re-prioritisation.** Covers BRD-140, BRD-141. *proposed*

### 10.2 Definition of done

1. The three blocks are usable on our examples, on the deployed URL.
2. BRD-501 to BRD-506 run end to end in one run, rehearsed on the deployed URL.
3. The targets of §4 are met, or the gap is reported.

## 11. Hypotheses, constraints, assumptions

### 11.1 Business hypotheses to validate

- **BRD-601 — A PO wants a workflow (inbox, backlog, stories), not a chatbot; the chat is a companion.** Tested by BRD-501 to BRD-505 running without the chat, and by the PoC reviewers' questions on UX.
- **BRD-602 — Explainability is the feature: a score without a why is not trusted, a why the PO can edit is.** Tested by BRD-114 and BRD-117, in BRD-503 and BRD-504.
- **BRD-603 — About 60 realistic synthetic feedbacks are enough to show patterns, trends and traps.** Tested by BRD-501 to BRD-503 on BRD-403.

### 11.2 Constraints

- **BRD-801 — Build budget: two days of eight hours, tests and deploy included; documentation is separate.**
- **BRD-802 — One PO, one product, one AI provider: the Claude API, paid by use.**
- **BRD-803 — Free tiers of the channel tools; synthetic data only.**
- **BRD-804 — The brief leaves language, framework, models and tools free.**

### 11.3 Assumptions

- **BRD-811 — The PO works from a desktop browser, in French.**
- **BRD-812 — Support already tags tickets; the product does not depend on those tags.**
- **BRD-813 — Reach is counted in customers (BRD-208) and scaled per quarter as the judgement rules say.**

## 12. Open questions for the owner

- **BRD-704 — Confirm or change the proposed targets: BRD-001, BRD-003, BRD-004, BRD-301, BRD-303.** Blocks §4 and §8.
- **BRD-705 — The cherry on the cake, decided last.** A privacy gate (an EU-hosted model scrubs text before Claude sees it), what-if prioritisation, or push to Jira with approval; the options not chosen stay in ROADMAP (RMP-205, RMP-101). Blocks §5.3.

## 13. Glossary

| Term | Meaning |
| --- | --- |
| Feedback | one item from a channel: an email, a ticket, a form submission |
| Request | something a customer asks for or reports inside a feedback: feature, improvement, bug, question, praise, other |
| Theme | a recurring topic in the customers' words, independent of what gets built |
| Trend | how a theme moves week to week: new, rising, stable, declining |
| Feature | a candidate or backlog item, backed by evidence; status candidat, retenu, écarté or livré |
| Roadmap, customer request | the two sources of work (§1.4) |
| Evidence | the feedbacks that support a feature, with their segments and quotes |
| Segment, tier | the customer's role and plan, as given in the source (BRD-209) |
| RICE | Reach × Impact × Confidence ÷ Effort, on the scales of the judgement rules |
| MoSCoW | Must, Should, Could, Won't, for the quarter (BRD-112) |
| Override | a value the PO set by hand, locked against every later run |
| Suggestion, arbitrage | the two kinds of next-sprint cards (BRD-211) |
| Rulebook | a text the PO owns and edits, given to the AI with every judgment (BRD-140) |
| Story | En tant que / Je veux / Afin de, with acceptance criteria, complexity, assumptions and open questions |
| INVEST | Independent, Negotiable, Valuable, Estimable, Small, Testable |
| PoC review | the live session where the PoC is shown to the reviewers the client invites, on the deployed URL |
| Loud minority | a few vocal customers, often one strategic account, whose weight must be set against broad demand |

<!-- not-in-html -->
## Change log

| Version | Date | Change |
| --- | --- | --- |
| 2.0 | 2026-11-25 | Condensed, business topics only (owner): removed the numbering notice (CLAUDE.md rule 9), the dates and authors of decisions (git, JOURNAL), the channel tools' names (HLD-091, HLD-106, ARC-005), the AI's narrative of BRD-116 (HLD §6, RMP-110), the tests and documents of the definition of done (TEST_BOOK §1, §4; CLAUDE.md rule 9) and the builder as a stakeholder; each item written as a headline and its detail; the Traceability register folded into §1.1 and the requirements' tags; the retired numbers removed (BRD-127, BRD-128, BRD-164 dropped, BRD-701 to BRD-703 answered: never reused); BRD-107 follows M29 (a list kept up to date, five shown). Versions 0.1 to 1.12: `git log -p docs/BRD.md` |
