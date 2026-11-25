# PO Partner — Roadmap

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 2.0, 2026-11-25. What is still to build in this phase (RMP-0xx) and what comes after the PoC (1xx product, 2xx AI and agents, 3xx channels and data, 4xx users and access, 5xx hosting and operations), each with the trigger that brings it and the shape it takes, tagged with the items it extends; other documents cite these IDs and never restate them. Nothing here is a commitment: an item enters the BRD, then the HLD, when the owner takes it, and nothing traces to it before; why an exclusion is not in this phase is in BRD §5.2.

## 1. Still to build in this phase

In the scope of BRD §5.1; the HLD and LLD list them as gaps.

- **RMP-001 — Feedbacks screen.** Filters by channel, period and status (by segment once every channel carries it, RMP-304); a theme opens its feedbacks; each feedback links to its source. Stands: the portal's next step; out of the navigation until built. *BRD-109 · HLD-034 · HLD-076*
- **RMP-002 — Administration screen and admin routes.** Behind a second password: sources, rulebooks, agents and switches, with the API's admin routes. Stands: not built; its entries show greyed in the PO's menu at the foot of the navigation; settings and rulebooks are seeded from files (LLD §13). *BRD-140 · BRD-141 · BRD-142 · BRD-143 · BRD-305 · HLD-062 · HLD-073 · HLD-085 · ARC-007*
- **RMP-003 — Encrypted source credentials.** Stored encrypted in `settings`, entered in the administration screen. Stands: in the server's `.env` until then (ARC §5). *BRD-142 · HLD-086 · ARC-008*
- **RMP-004 — Suivi IA panel.** Cost and latency per agent and per call. Stands: in part, the refresh and today's cost in the top bar. *BRD-150 · HLD-075*
- **RMP-005 — Reviewers' access through the tunnel with an identity check.** Stands: proposed (ARC-104). *BRD-305 · ARC-006 · ARC-104*
- **RMP-006 — Evals and objective measures.** The analyst eval (TST-031), the rubric judge on stories (TST-303), request recall and theme precision (TST-304), the timed read at the rehearsal (TST-301). Stands: in part; the nightly AI review (M28, HLD-135) scores the agents' work against the PO's rules, and the writer's average is a first measure for TST-303; the owner's calibration of the review is pending; the analyst eval comes with the dataset part. *BRD-001 · BRD-003 · BRD-004 · BRD-406*
- **RMP-007 — Acceptance scenarios on the deployed URL and the demo script.** TST-201 to TST-208. Stands: pending, some in part. *BRD-501 · BRD-502 · BRD-503 · BRD-504 · BRD-505 · BRD-506 · BRD-507 · BRD-508*

## 2. The product after the PoC

- **RMP-101 — Write back to the channels; push stories to Jira, Linear or Slack.** Trigger: the PO asks for it, as an explicit action per story. Shape: an explicit action per story, never automatic; today the hand-over is « Copier en Markdown » (BRD-203). *BRD-203 · BRD-705*
- **RMP-102 — Weekly digest by email or Slack.** Trigger: the PO stops opening the portal daily. Shape: the week's highlights, rising themes and what waits for a decision, sent once a week. *BRD-012*
- **RMP-103 — Several products or workspaces.** Trigger: a second product team. Shape: one workspace per product, its rulebooks and backlog apart.
- **RMP-104 — Mobile use.** Trigger: none given (the PO works at a desk). Shape: none given.
- **RMP-105 — Languages other than French for the PO-facing product.** Trigger: a non-French client. Shape: none given.
- **RMP-106 — The PO edits a story in place.** Trigger: none given (dropped for this phase: an instruction and the kept versions cover it, BRD-124). Shape: edits beside the versions written with an instruction. *BRD-124*
- **RMP-107 — Flag a story whose points drift more than one size from the RICE effort.** Trigger: none given (dropped for this phase, the first Could cut). Shape: a readiness check beside the others (BRD-171). *BRD-122 · BRD-171*
- **RMP-108 — Slices of a story too big become backlog items (« Créer les tranches »).** Trigger: a story too big stays « pas encore »: its slices are suggestions and it still describes the whole item (BRD-171). Shape: each slice a backlog item with its own story, the PO choosing their sprints; the original item closed or kept as their parent. *BRD-171 · HLD-121*
- **RMP-109 — The assistant's past chats deleted and searched.** Trigger: none given (M26 lists, renames and reopens them). Shape: delete and a search box in « Historique ». *BRD-133 · HLD-092*
- **RMP-110 — The AI's narrative of the next sprint shown to the PO.** Trigger: none given (kept but not shown for now, HLD §6, HLD §9). Shape: none given. *BRD-116*
- **RMP-111 — The roadmap's share of the sprint enforced.** Trigger: none given (informative for now, BRD-210). Shape: none given. *BRD-163 · BRD-210*

## 3. AI and agents after the PoC

- **RMP-201 — Embeddings and vector search.** Trigger: the backlog grows too large for the analyst prompt, themes drift, or « feedbacks similaires » is wanted. Shape: retrieval over derived data before the analyst call, embedding-first dedup, semantic evidence for the assistant; local bge-m3 or an EU-hosted model; a measured threshold; fallback to fuzzy titles (HLD-108 and ARC-105 keep it off). *HLD-108 · ARC-105*
- **RMP-202 — Claude Managed Agents.** Trigger: the batch flow moves to a hosted, scheduled runtime. Shape: the same agent files, as scheduled deployments. *HLD-101*
- **RMP-203 — The Message Batches API.** Trigger: nightly bulk processing. Shape: half the cost on the analyst. *BRD-303*
- **RMP-204 — The next sprint's cards as their own step.** Trigger: the cards go stale: no new evidence means no new call, so a lock, a plan change or a new sprint leaves them as they were. Shape: a second prioritizer call after the estimates are stored, over every open customer request with its stored label and sprint; it runs when something it reads changes (new estimates, a label the PO locked, the sprint plan, a new sprint) and writes the recommendation and the cards, which the estimate call stops writing; one more call per change (one call for this release, HLD-128). *BRD-211 · HLD-128*
- **RMP-205 — Privacy gate: an EU-hosted model scrubs the text before Claude sees it.** Trigger: real customer data (RMP-302), or the owner's choice in BRD-705. Shape: recognises names of third persons, which the pattern scrub does not (LLD §18). *BRD-705*

## 4. Channels and data after the PoC

- **RMP-301 — n8n at the edges.** Trigger: a client's operations team must own connectors without a deploy. Shape: edges only, carrying references, never content or logic (ARC-106). *ARC-106*
- **RMP-302 — Real customer data.** Trigger: a client's data-processing agreement. Shape: with the privacy gate (RMP-205) and an EU host (RMP-501). *BRD-401*
- **RMP-303 — Migration tool.** Trigger: the first schema change that must keep live data, met in fact: columns added after the first build went in by hand with `ALTER TABLE` to keep the demo data rather than recreate the volume (LLD §12, TST-120, TST-126). Shape: versioned migrations with the code, run by the deploy before the tests; when, for the owner to decide. *ARC-110*
- **RMP-304 — Segment analysis on every channel.** The customer's role and plan whatever the channel, weighed again by the prioritizer, filtered on in the Feedbacks screen. Trigger: every channel carries role and plan; today only the Airtable form asks for them, Gmail and Jira give neither (functional tests). Shape: role and plan read from the client's CRM or billing by the customer's email; as a first step for Jira, required « Rôle » and « Offre » fields on the request form, with the form's values. Then the prioritizer weighs them again (reach and confidence by segment, the strategic account of BRD-206) and the Feedbacks screen filters by segment (RMP-001). Until then the prioritizer leaves them aside so no channel is favoured, and the PO still sees them. *BRD-109 · BRD-206 · BRD-209*

## 5. Users and access after the PoC

- **RMP-401 — Several users, roles, read-only access for stakeholders.** Trigger: a second PO, or stakeholders ask for access. Shape: single sign-on, roles, workspaces (RMP-103).
- **RMP-402 — User accounts and sign-in.** Trigger: the first real client. Shape: accounts in place of the PoC review's invitation-only access (BRD-305, ARC §4). *BRD-305*

## 6. Hosting and operations after the PoC

The first version is a PoC on a single host. RMP-502 to RMP-510 are deliberately not built and listed so nobody assumes they exist; each has a known shape (the sibling products on the same host run most of them) and comes with the second hosting phase.

- **RMP-501 — Next host: Railway (region Amsterdam) or an EU virtual machine.** Trigger: the privacy option (BRD-705). Shape: the same compose file, only the environment file changing (ARC-102); the Mac stays a client, never a host. *ARC-102*
- **RMP-502 — Database backups and restore.** Trigger: the second hosting phase. Shape: scheduled dumps and a tested restore; before the PoC review, a snapshot script and a one-line restore (architecture review, quick win 2; not now).
- **RMP-503 — Database housekeeping.** Trigger: the second hosting phase. Shape: retention of the `ai_call` and `scheduler_run` rows, archiving of old feedback, vacuum schedules.
- **RMP-504 — Secret rotation and certificates beyond what the tunnel provides.** Trigger: the second hosting phase. Shape: rotation of the API keys and passwords; `PSEUDONYM_SECRET` never changes once data exists (LLD §3).
- **RMP-505 — Monitoring and alerting.** Trigger: the second hosting phase. Shape: uptime, disk and cost thresholds, log shipping, dashboards; OpenTelemetry spans, which the SDK emits natively.
- **RMP-506 — CI/CD.** Trigger: the second hosting phase. Shape: today no pipeline, lint on the Mac and the automatic tests inside `deploy.sh` on the server before `up` (ARC §6); then tests on push, an automated deploy, blue-green, a rollback procedure.
- **RMP-507 — Scaling.** Trigger: the second hosting phase. Shape: replicas of `api` (never of the scheduler), load balancing, a managed Postgres.
- **RMP-508 — Disaster recovery.** Trigger: the second hosting phase. Shape: the home host is a single point of failure today.
- **RMP-509 — Start-up order on a reboot.** Trigger: the second hosting phase. Shape: today, if Docker starts before Tailscale, `portal` cannot bind and waits for a `docker compose up -d portal` (ARC §6).
- **RMP-510 — Which code runs, one deploy at a time.** Trigger: before the PoC review, or a second person deploying. Shape: the deploy stamps the commit (« -dirty » when `code/` differs) into the image and `/health` returns it; a lock refuses a second deploy while one runs (architecture review, quick win 3; not now). *ARC-012 · ARC-014*
