# 01 · The brief, and the strategy it implies

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Source: `instructions/edc-product-builder (1).pdf` (Thiga, test technique Product Builder).

## What is asked

**Mission.** Design and build an AI agent that helps the Product Owner of a project-management SaaS on three time-consuming tasks: analyse customer feedback, prioritise features, write user stories. No dataset is provided: we build our own examples.

**Expected capabilities.** All three blocks are required; the depth of each is our call and is graded as completeness.

| Block | Capabilities |
| --- | --- |
| Analyse des feedbacks · *comprendre* | process emails, tickets, comments · identify recurring patterns and trends · extract feature requests |
| Aide à la priorisation · *arbitrer* | score features on several criteria · apply frameworks (MoSCoW, RICE…) · explain and justify recommendations |
| Rédaction assistée · *formaliser* | generate standard user stories · propose relevant acceptance criteria · estimate relative dev complexity |

**Deliverables.**
1. Working agent: source code, the capabilities usable on our examples, the tests we judge necessary.
2. Documentation (free format): the path from problem to agent (hypotheses, steps, iterations, dead ends), what was delegated to AI assistants and what we verified ourselves, technical choices and their motivations.
3. 30 minutes with the jury: 10 min demo on concrete cases, 5 min architecture and choices, 5 min approach and difficulties, 10 min Q&A.

**Grading.** Business understanding 20 · Approach 20 · Technical quality 15 ("proportionate to the need") · UX 15 ("a PO can use it without friction") · Completeness 10 · Presentation 20.

**Tone of the brief.** Open subject, "we like to be surprised", a thought-through solution you can defend rather than a perfect one. AI assistants are allowed because you will use them on missions; the jury will ask about that usage.

## Reading the grading as a product spec

Sixty percent of the grade is not code: business (20), approach (20), presentation (20). Code is judged on *proportion*, not sophistication. Three consequences:

1. **The demo is the product.** Write the demo script on day 1 and build towards it. Ten minutes on concrete cases, on a deployed URL.
2. **The approach must leave traces.** A decision log and a build journal written during the build, not reconstructed after. When the jury asks "what did the AI do and what did you check?", we answer with dated entries.
3. **Proportionate beats impressive.** Three containers, one SDK, typed outputs, tests where they matter. Production-grade *shape* without production-grade *volume*. The roadmap shows we know what the rest looks like.

## Where to spend depth

Completeness is only 10 %, but depth on the right things feeds business understanding (20 %) and the Q&A.

| Capability | Minimum | Where we go further |
| --- | --- | --- |
| Patterns and trends | themes with counts | trend per theme over time, segment breakdown, "loud minority" detection |
| Scoring and frameworks | RICE + MoSCoW labels | RICE inputs estimated by the LLM with a rationale each, score computed in code, capacity check on "Must", instant re-rank when the PO edits an input |
| Justification | one sentence | per-item rationale + a narrative recommendation + explicit trade-offs; the assistant answers "why is A above B?" |
| User stories | As a / I want / So that | Gherkin acceptance criteria, INVEST check, split suggestion when too big, open questions |
| Complexity | T-shirt size | T-shirt + Fibonacci points + rationale, consistent with the effort used in RICE |

## Hypotheses we state upfront (and will test)

- **H1.** A PO wants a *workflow* (inbox → backlog → stories), not a chatbot. The chat is a companion, not the product.
- **H2.** Explainability is the feature: a score without a "why" will not be trusted; a "why" the PO can edit will.
- **H3.** One capable model with structured outputs beats a pipeline of small models for a PoC: fewer moving parts, better judgment.
- **H4.** Deterministic scoring in code is both more honest and more useful than asking the LLM for a number.
- **H5.** Sixty realistic synthetic feedbacks are enough to demonstrate patterns, trends and traps.

## Non-goals (said out loud in the documentation)

Authentication and multi-tenancy · real channel connectors beyond one webhook · fine-tuning · vector search · mobile · automatic push to Jira/Linear (a possible cherry) · perfect French typography.
