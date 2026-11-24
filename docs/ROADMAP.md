# PO Partner — Roadmap

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 1.1, 2026-11-24. Scope: what is still to build within the PoC, and what comes after it, each with the trigger that brings it and the shape it takes. Every item has an ID `RMP-nnn`: 0xx still to build in this phase, 1xx the product after the PoC, 2xx AI and agents, 3xx channels and data, 4xx users and access, 5xx hosting and operations. The other documents cite these IDs and never restate them; why an exclusion is not in this phase is the BRD's (§5.2). Nothing here is a commitment: an item enters the BRD, then the HLD, when the owner takes it. The register in Traceability, the last section, lists each item with where it came from and the items it extends.

## 1. Still to build in this phase

In the scope of BRD §5.1; the HLD and LLD registers list them as gaps.

| ID | Item | Where it stands | Extends |
| --- | --- | --- | --- |
| RMP-001 | Feedbacks screen: filters by channel, segment, period and status, a theme opens its feedbacks, each feedback linked to its source | the next step of the portal; out of the navigation until it is built (owner, 2026-11-24) | BRD-109, HLD-034, HLD-076 |
| RMP-002 | Administration screen behind a second password: sources, rulebooks, agents and switches, with the API's admin routes | not built: its entries show greyed in the PO's menu at the foot of the navigation (2026-11-24); settings and rulebooks are seeded from files (LLD §13) | BRD-140 to BRD-143, BRD-305, HLD-062, HLD-073, HLD-085, ARC-007 |
| RMP-003 | Source credentials stored encrypted in `settings`, entered in the administration screen | in the server's `.env` until then (ARC §5) | BRD-142, HLD-086, ARC-008 |
| RMP-004 | Suivi IA panel: cost and latency per agent and per call | built in part: the refresh, and today's cost in the top bar | BRD-150, HLD-075 |
| RMP-005 | The reviewers' access: the tunnel with an identity check | proposed (ARC-104) | BRD-305, ARC-006, ARC-104 |
| RMP-006 | Evals and objective measures: the analyst eval (TST-031), the rubric judge on stories (TST-303), request recall and theme precision (TST-304), the timed read at the rehearsal (TST-301) | in part: the nightly AI review (M28, HLD-135) scores the agents' work each night against the PO's rules, and the writer's average is a first measure for TST-303; the owner's calibration of the review is pending; the analyst eval comes with the dataset part | BRD-001, BRD-003, BRD-004, BRD-406 |
| RMP-007 | The acceptance scenarios on the deployed URL and the demo script (TST-201 to TST-208) | pending, some in part | BRD-501 to BRD-508 |

## 2. The product after the PoC

| ID | Item | Trigger | Shape when it comes |
| --- | --- | --- | --- |
| RMP-101 | Writing back to the channels; pushing stories to Jira, Linear or Slack | the PO asks for it, as an explicit action per story | an explicit action per story, never automatic; today the hand-over is « Copier en Markdown » (BRD-203) |
| RMP-102 | A weekly digest by email or Slack | the PO stops opening the portal daily | the week's highlights, rising themes and what waits for a decision, sent once a week |
| RMP-103 | Several products or workspaces | a second product team | one workspace per product, its rulebooks and backlog apart |
| RMP-104 | Mobile use | none given: the PO works at a desk | — |
| RMP-105 | Languages other than French for the PO-facing product | a non-French client | — |
| RMP-106 | The PO edits a story in place | none given (BRD-127, dropped for this phase: an instruction and the kept versions cover it) | edits beside the versions written with an instruction |
| RMP-107 | A story's points that drift more than one size from the RICE effort are flagged | none given (BRD-128, the first Could cut) | a readiness check beside the others (BRD-171) |
| RMP-108 | The slices of a story too big become backlog items (« Créer les tranches ») | a story too big stays « pas encore »: its slices are suggestions and it still describes the whole item (BRD-171) | each slice a backlog item with its own story, the PO choosing their sprints; the original item closed or kept as their parent |
| RMP-109 | The assistant's past chats deleted and searched | none given (M26 lists, renames and reopens them) | delete and a search box in « Historique » |
| RMP-110 | The AI's narrative of the next sprint shown to the PO | none given: kept but not shown for now (BRD-116) | — |
| RMP-111 | The roadmap's share of the sprint enforced | none given: informative for now (BRD-210) | — |

## 3. AI and agents after the PoC

| ID | Item | Trigger | Shape when it comes |
| --- | --- | --- | --- |
| RMP-201 | Embeddings and vector search | the backlog grows too large for the analyst prompt, themes drift, or « feedbacks similaires » is wanted | retrieval over derived data before the analyst call, embedding-first dedup, semantic evidence for the assistant; local bge-m3 or an EU-hosted model; measured threshold; degrade to fuzzy titles (HLD-108, ARC-105 keep it off) |
| RMP-202 | Claude Managed Agents | the batch flow moves to a hosted, scheduled runtime | the same agent files, as scheduled deployments |
| RMP-203 | The Message Batches API | nightly bulk processing | half the cost on the analyst |
| RMP-204 | The next sprint's cards as their own step | the cards go stale: no new evidence means no new call, so a lock, a plan change or a new sprint leaves them as they were | a second prioritizer call after the estimates are stored, over every open customer request with its stored label and sprint; it runs when something it reads changed (new estimates, a label the PO locked, the sprint plan, a new sprint) and writes the recommendation and the cards; the estimate call stops writing them; one more call per change (owner, 2026-11-23: one call for this release, HLD-128) |
| RMP-205 | A privacy gate: an EU-hosted model scrubs the text before Claude sees it | real customer data (RMP-302), or the owner's choice in BRD-705 | names of third persons recognised, which the pattern scrub does not do (LLD §18) |

## 4. Channels and data after the PoC

| ID | Item | Trigger | Shape when it comes |
| --- | --- | --- | --- |
| RMP-301 | n8n at the edges | a client's operations team must own connectors without a deploy | edges only: it carries references, never content or logic (ARC-106) |
| RMP-302 | Real customer data | a client's data-processing agreement | with the privacy gate (RMP-205) and an EU host (RMP-501) |
| RMP-303 | A migration tool | the first schema change that must keep live data: met in fact, since the columns added after the first build were added by hand with `ALTER TABLE` to keep the demo data (LLD §12, TST-120, TST-126), owner's choice over a volume recreation | versioned migrations with the code, run by the deploy before the tests; for the owner to decide when |

## 5. Users and access after the PoC

| ID | Item | Trigger | Shape when it comes |
| --- | --- | --- | --- |
| RMP-401 | Several users, roles, read-only access for stakeholders | a second PO, or stakeholders ask for access | single sign-on, roles, workspaces (RMP-103) |
| RMP-402 | User accounts and sign-in | the first real client | accounts in place of the invitation-only access of the PoC review (BRD-305, ARC §4) |

## 6. Hosting and operations after the PoC

The first version is a PoC on a single host. RMP-502 to RMP-510 are deliberately not built and are listed so nobody assumes they exist; each has a known shape (the sibling products on the same host run most of them) and comes with the second hosting phase.

| ID | Item | Trigger | Shape when it comes |
| --- | --- | --- | --- |
| RMP-501 | The next host: Railway (region Amsterdam) or an EU virtual machine | the privacy option (BRD-705) | the same compose file, only the environment file changing (ARC-102); the Mac stays a client, never a host |
| RMP-502 | Backups and restore of the database | the second hosting phase | scheduled dumps and a tested restore; before the PoC review, a snapshot script and a one-line restore (architecture review, quick win 2; owner: not now, 2026-11-24) |
| RMP-503 | Database housekeeping | the second hosting phase | retention of the `ai_call` and `scheduler_run` rows, archiving of old feedback, vacuum schedules |
| RMP-504 | Secret rotation and certificates beyond what the tunnel provides | the second hosting phase | rotation of the API keys and passwords; `PSEUDONYM_SECRET` never changes once data exists (LLD §3) |
| RMP-505 | Monitoring and alerting | the second hosting phase | uptime, disk and cost thresholds, log shipping, dashboards; OpenTelemetry spans, which the SDK emits natively |
| RMP-506 | CI/CD | the second hosting phase | today no pipeline: lint on the Mac, the automatic tests inside `deploy.sh` on the server before `up` (ARC §6); then tests on push, an automated deploy, blue-green, a rollback procedure |
| RMP-507 | Scaling | the second hosting phase | replicas of `api` (never of the scheduler), load balancing, a managed Postgres |
| RMP-508 | Disaster recovery | the second hosting phase | the home host is a single point of failure today |
| RMP-509 | Start-up order on a reboot | the second hosting phase | today, if Docker starts before Tailscale, `portal` cannot bind and waits for a `docker compose up -d portal` (ARC §6) |
| RMP-510 | Which code runs, one deploy at a time | before the PoC review, or a second person deploying | the deploy stamps the commit (« -dirty » when `code/` differs) into the image and `/health` returns it; a lock refuses a second deploy while one runs (architecture review, quick win 3; owner: not now, 2026-11-24) |

## Traceability

The register of this document: every item, where it was stated before this document gathered it, and the items it extends. Items of §1 are traced as gaps by the HLD and LLD registers; items of §2 to §6 extend the PoC's items and are traced by none until the owner takes them into the BRD.

| ID | Item | Gathered from | Extends |
| --- | --- | --- | --- |
| RMP-001 | Feedbacks screen | HLD §9, HLD and LLD Gaps | BRD-109, HLD-034, HLD-076 |
| RMP-002 | Administration screen and admin routes | HLD §9, §10, LLD Gaps | BRD-140 to BRD-143, BRD-305, HLD-062, HLD-073, HLD-085, ARC-007 |
| RMP-003 | Encrypted source credentials | HLD §10, ARC §5, LLD §3 | BRD-142, HLD-086, ARC-008 |
| RMP-004 | Suivi IA panel | HLD §9, LLD Gaps | BRD-150, HLD-075 |
| RMP-005 | Reviewers' tunnel with identity | ARC §3, §4, LLD Gaps | BRD-305, ARC-006, ARC-104 |
| RMP-006 | Evals and objective measures | TEST_BOOK §4, register | BRD-001, BRD-003, BRD-004, BRD-406 |
| RMP-007 | Acceptance scenarios and demo script | TEST_BOOK §5, register | BRD-501 to BRD-508 |
| RMP-101 | Write back, push stories | BRD §5.2, HLD §12 | BRD-203, BRD-705 |
| RMP-102 | Weekly digest | BRD §5.2, HLD §12 | BRD-012 |
| RMP-103 | Several products or workspaces | BRD §5.2, HLD §12 | — |
| RMP-104 | Mobile use | BRD §5.2 | — |
| RMP-105 | Other languages | BRD §5.2 | — |
| RMP-106 | Story edited in place | BRD-127, BRD-703, HLD Gaps | BRD-127 |
| RMP-107 | Drift flag | BRD-128, HLD Gaps | BRD-128, BRD-171 |
| RMP-108 | Slices into the backlog | HLD §12 | BRD-171, HLD-121 |
| RMP-109 | Chats deleted and searched | LLD §36 | BRD-133, HLD-092 |
| RMP-110 | The AI's narrative shown | BRD-116 | BRD-116 |
| RMP-111 | The roadmap's share enforced | BRD-210 | BRD-163, BRD-210 |
| RMP-201 | Embeddings and vector search | HLD §12, CLAUDE.md | HLD-108, ARC-105 |
| RMP-202 | Managed Agents | HLD §12, CLAUDE.md | HLD-101 |
| RMP-203 | Message Batches API | HLD §12, CLAUDE.md | BRD-303 |
| RMP-204 | The next sprint's cards as their own step | HLD §12, LLD §30 | BRD-211, HLD-128 |
| RMP-205 | Privacy gate | BRD-705 | BRD-705 |
| RMP-301 | n8n | HLD §12, CLAUDE.md | ARC-106 |
| RMP-302 | Real customer data | BRD §5.2 | BRD-401 |
| RMP-303 | Migration tool | ARC §6 | ARC-110 |
| RMP-401 | Users, roles, stakeholders | BRD §5.2, HLD §12 | — |
| RMP-402 | Accounts and sign-in | BRD §5.2, ARC §4 | BRD-305 |
| RMP-501 | Next host | ARC §8 | ARC-102 |
| RMP-502 | Backups and restore | ARC §9 | — |
| RMP-503 | Database housekeeping | ARC §9 | — |
| RMP-504 | Secret rotation and certificates | ARC §9 | — |
| RMP-505 | Monitoring and alerting | ARC §7, §9 | — |
| RMP-506 | CI/CD | ARC §9 | — |
| RMP-507 | Scaling | ARC §1, §9 | — |
| RMP-508 | Disaster recovery | ARC §9 | — |
| RMP-509 | Start-up order on a reboot | ARC §6 | — |
| RMP-510 | Version stamp and deploy lock | `plans/reviews/2026-11-24-architecture-review.md` | ARC-012, ARC-014 |
