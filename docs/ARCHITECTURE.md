# PO Partner — Architecture

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 2.0, 2026-11-25. The infrastructure: images and processes, host, networking, access control, configuration, operations, and the infrastructure decisions. Each item names the BRD and HLD items it serves; the product design is in the HLD, module internals in the LLD.

## 1. Shape

| Image | Process | Runs | Role |
| --- | --- | --- | --- |
| `backend` | `api` | `python -m backend.api` (uvicorn) | the one public API: reads, commands, chat (streamed), admin |
| `backend` | `scheduler` | `python -m backend.scheduler` | the timer: ingest, batch analysis, automatic follow-ups, the nightly AI review (HLD-135) |
| `portal` | `portal` | nginx, as its unprivileged user | the static React build; proxies `/api` to `api` |
| `pgvector/pgvector:pg16` | `postgres` | postgres | the database `po_partner` |

```mermaid
flowchart LR
  subgraph HOST["home AI server · Linux · docker compose"]
    direction LR
    PO["portal<br/>nginx :8080"]
    API["api<br/>backend :8000"]
    SCH[scheduler<br/>backend]
    DB[("postgres<br/>:5432")]
    PO -->|"/api"| API
    API --> DB
    SCH --> DB
  end
  TN[tunnel<br/>outbound only · to come] --> PO
  API -->|HTTPS| CL[Claude API]
  SCH -->|HTTPS| CL
  SCH -->|IMAP 993 · HTTPS| SRC[Gmail · Jira · Airtable]
```

- **ARC-001 — Three images, four processes, one compose file.** `api` and `scheduler` are the same image with two commands: one build, no duplication. Only the scheduler runs the timer; `api` may have replicas later (RMP-507), the scheduler never. *HLD-012 · HLD-107*

## 2. Host

- **ARC-002 — A shared home AI server, with our own workspace.** `sceaux-ai-srv`: Ubuntu 26.04, 12 cores, 30 GiB RAM, Docker with Compose, already running other products and a local model, none of them touched or reused. Our workspace is `/opt/po-partner` (the host's one folder per product); compose project, network and data volume are named `po_partner`. Our footprint: about 1 GiB of RAM and 3 GB of disk, no GPU, no local model. Disk is the resource to watch; nothing is pruned by us. Serves the owner's sandbox rules (CLAUDE.md) as much as a product need. *BRD-801*
- **ARC-003 — Memory limits per container.** postgres 512 MiB, api 512 MiB, scheduler 768 MiB, portal 64 MiB, so a runaway process cannot hurt the other products on the host. Serves the sandbox rules (CLAUDE.md).

## 3. Networking

- **ARC-004 — One private network; only the portal is published, never on the LAN.** All four processes are on `po_partner` and nothing else joins it. The portal is published on `127.0.0.1:8300` and on the server's Tailscale address, port 8300 (ARC-111); `api` and `postgres` have no published port. Inside: portal → `api:8000`; api and scheduler → `postgres:5432`. *BRD-305*
- **ARC-005 — Outbound only.** api and scheduler → the Claude API over HTTPS; the scheduler, and the api for « Analyser maintenant », → Gmail over IMAP with TLS (port 993), Jira and Airtable over HTTPS. Nothing inbound from the internet, no port opened on the home router. *BRD-101 · HLD-010 · HLD-090*
- **ARC-006 — The PoC reviewers through an outbound tunnel, with identity; to come.** A tunnel container on the same network, pointing at the portal only, not in the compose file yet (RMP-005), switched off after the PoC review. *BRD-305*

## 4. Access control

| Who | Reaches | How |
| --- | --- | --- |
| PoC reviewers | portal | the tunnel, with identity (ARC-006, ARC-104) |
| PO | portal, admin screen | the tailnet address from the owner's devices (ARC-111), or the tunnel once it exists; the admin screen behind a second password (ARC-007) |
| api, scheduler | Claude API | API key from the environment |
| scheduler, api | Gmail, Jira, Airtable | credentials from the environment, encrypted in settings once the admin screen exists (ARC-008) |
| anyone | api, postgres | no path: not published, not tunnelled |

- **ARC-007 — The administration screen behind a second password.** Comes with the admin screen (RMP-002). *BRD-305*
- **ARC-008 — Source credentials encrypted in `settings`, the master key from the environment.** Until the admin screen exists they come from the environment (RMP-003). *BRD-142 · HLD-086*
- **ARC-009 — Non-root containers, pinned image versions.** No user accounts in this phase. *BRD-304*

## 5. Configuration and secrets

- **ARC-010 — One `.env` on the server, mode 600, placed by hand.** At `/opt/po-partner/.env`, copied once from `private/.env` on the Mac, never by the deploy script. Its keys are in LLD §3; the settings master key and the admin password join them with the admin screen (RMP-002). A required key missing fails loudly; a channel's keys are optional, and a channel without them is off (HLD-091). No literal model name, interval, threshold or credential in code or prompts. *BRD-304 · HLD-090*
- **ARC-011 — Settings read at each run or request: no restart.** Everything the PO may change lives in the `settings` table (model and effort per agent, batch size, automatic stories, the rulebooks; the source credentials with the admin screen) and is read by both processes at each run or request. *BRD-143 · HLD-085*

## 6. Deployment and operations

- **ARC-012 — Deploy: mirror, build, tests gate the start.** `code/scripts/deploy.sh` mirrors `code/` into the workspace with rsync (the server's `.env` protected, a workspace not ours refused), builds the images, stops the scheduler, runs the unit and contract tests inside the backend image, then starts everything; a failing test stops the deploy and restarts the scheduler that ran before. The server holds exactly what runs. Serves the development process (CLAUDE.md).
- **ARC-018 — Portal image: a Node stage that tests, an nginx stage that serves.** The Node stage (`node:20-alpine`) installs from the lockfile and runs the type-check, lint and unit tests, so a failing portal stops the build; the final stage (`nginx:1.27-alpine`) runs as its unprivileged user on port 8080, serves the build and proxies `/api` on the private network, health-checked every 30 s. Node never runs in production. *BRD-305 · HLD-070 · HLD-071 · HLD-109*
- **ARC-013 — The schema is created by the application at startup.** A column added to a table that holds data is added by hand (`ALTER TABLE`) before the deploy, to keep the demo data; a migration tool is RMP-303. *HLD-051 · HLD-052 · HLD-053 · HLD-054 · HLD-055 · HLD-057 · HLD-058 · HLD-059 · HLD-060 · HLD-061*
- **ARC-014 — Startup order, restart policy, health.** postgres (health-checked) → api and scheduler → portal; restart `unless-stopped`. A stop lets the scheduler finish its run (120 s grace); a run killed anyway is closed as interrupted at the next start. `api` exposes `/health` (the database and the age of the last run), probed every 30 s; the scheduler's health is the age of its last run record. After a reboot, the portal waits for a manual start if Docker came up before Tailscale (accepted for the PoC, RMP-509). *BRD-306 · HLD-058*
- **ARC-015 — JSON logs on stdout, never customer text.** Read with `docker compose logs`. *BRD-304 · HLD-004*
- **ARC-016 — A demo switch for the scheduler interval.** 15 seconds for the PoC review, 60 otherwise. *BRD-301*

## 7. Observability

- **ARC-017 — Every Claude call and every scheduler run is recorded and shown.** Their records (HLD-057, HLD-058) are served by the costs and runs reads; the portal's top bar shows the day's cost, the Suivi IA panel comes next (RMP-004). Monitoring, alerting and tracing: RMP-505. *BRD-303 · BRD-309 · HLD-057 · HLD-058*

## 8. Next hosting

The next host and its trigger: ROADMAP RMP-501, the same compose file with another environment file (ARC-102).

## 9. DevOps, out of scope for the first version

The first version is a PoC on a single host. Backups, housekeeping, secret rotation, monitoring, CI/CD, scaling and disaster recovery are not run; each is in ROADMAP (RMP-502 to RMP-509), with the second hosting phase, so nobody assumes it exists.

## 10. Infrastructure decisions

- **ARC-101 — Three images, four processes: the backend runs twice, and only the scheduler runs the timer.** *HLD-012 · HLD-107*
- **ARC-102 — The home AI server first; the same compose file for the next host.** *BRD-801*
- **ARC-103 — Only the portal is exposed, through an outbound-only tunnel; api and postgres are never published.** *BRD-305*
- **ARC-104 — The PoC reviewers' access by identity rather than a shared password.** Cloudflare Access with a one-time code to the reviewers' addresses; alternative: Tailscale Funnel with a shared password. *BRD-305 · proposed*
- **ARC-105 — The pgvector image from day one; embeddings off in this phase.** *HLD-108*
- **ARC-106 — No local model, no Ollama, no n8n: the Claude API is the only AI.** *BRD-802*
- **ARC-107 — Memory limits per container, to protect the other products on the host.** Serves the sandbox rules (CLAUDE.md). *proposed*
- **ARC-108 — Vercel and Supabase rejected.** The wrong shape for a long-running scheduler loop and streamed chat. *HLD-023 · HLD-107*
- **ARC-109 — Nothing of the product runs on the Mac.** Tests, evals and the images run on the server inside our compose project, the tests in the backend image; nothing is installed on the host. Serves the development process (CLAUDE.md).
- **ARC-110 — The schema by the application at startup; a migration tool only with the first schema change that must keep live data.** *BRD-801*
- **ARC-111 — The portal is also published on the server's Tailscale address, for the owner's devices, without sign-in.** The server's Tailscale configuration is not modified. Alternatives: an SSH forward per session (kept as a fallback), `tailscale serve` (HTTPS and a name, but it changes the server's Tailscale configuration, which the sandbox rules forbid), the LAN address (rejected). *BRD-305 · BRD-308*
