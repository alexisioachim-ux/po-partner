# PO Partner — Architecture

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 1.0, 2026-11-24. Scope: infrastructure. Images, processes, host, networking, access control, configuration, operations, infrastructure decisions. Every item has an ID `ARC-nnn`: 0xx infrastructure items, 1xx decisions. The register in Traceability, the last section, lists each item with where it is described and the BRD and HLD items it serves; the LLD items trace to these. Product design is HLD, module internals LLD.

## 1. Shape

Three images, four processes, one compose file, one Linux host.

| Image | Process | Command | Role |
| --- | --- | --- | --- |
| `backend` | `api` | `uvicorn backend.api.main:app` | the one public API: reads, commands, chat (SSE), admin |
| `backend` | `scheduler` | `python -m backend.scheduler` | the timer: ingest, batch analysis, automatic follow-ups |
| `portal` | `portal` | nginx, as its unprivileged user | static React build; proxies `/api` to `api` (since M15) |
| `pgvector/pgvector:pg16` | `postgres` | postgres | the repository, database `po_partner` |

`api` and `scheduler` are the same image with two commands. Same code, one build, no duplication. The scheduler is the only process that runs the timer loop; `api` may run with several replicas later, the scheduler never does.

```mermaid
flowchart LR
  subgraph HOST["home AI server · Linux · docker compose"]
    direction LR
    PO["portal<br/>nginx :80"]
    API["api<br/>backend :8000"]
    SCH[scheduler<br/>backend]
    DB[("postgres<br/>:5432")]
    PO -->|"/api"| API
    API --> DB
    SCH --> DB
  end
  TN[tunnel<br/>outbound only] --> PO
  API -->|HTTPS| CL[Claude API]
  SCH -->|HTTPS| CL
  SCH -->|IMAP 993 · HTTPS| SRC[Gmail · Jira · Airtable]
```

## 2. Host

- Home AI server (`sceaux-ai-srv`), Ubuntu 26.04 LTS x86_64, 12 cores, 30 GiB RAM, 218 GB disk (49 GB free at 77 % use), Docker 29.5 with Compose v5, cgroup v2. Already runs 24 containers for other products and an Ollama instance holding 11 GiB. Nothing of that is touched or reused in this phase.
- Our workspace is `/opt/po-partner`, following the host's convention of one product per `/opt/<name>` folder owned by the deploy user. Compose project `po_partner`, network `po_partner`, volume `po_partner_pgdata`.
- Our footprint: about 1 GiB of RAM across the four processes, about 3 GB of disk (images and data). No GPU, no local model: the only AI is the Claude API.
- Memory limits set per container in the compose file (postgres 512 MiB, api 512 MiB, scheduler 768 MiB, portal 64 MiB) so a runaway process cannot affect the other products on the box.
- Disk is the resource to watch on this host; nothing is pruned by us.

## 3. Networking

- One private Docker network, `po_partner`. All four processes on it; nothing else joins it.
- Exposed: `portal` only, on `127.0.0.1:8300` (free at inventory time; a sibling product already uses the same loopback pattern) and, since 2026-11-19, on the server's Tailscale address (`PORTAL_TAILNET_ADDRESS` in `.env`, port 8300), so the owner's devices on the tailnet open it without an SSH forward (ARC-111). Never on the LAN address. `api` and `postgres` have no published ports.
- Inside: `portal` → `api:8000`; `api` and `scheduler` → `postgres:5432`.
- Outbound: `api` and `scheduler` → Claude API over HTTPS; `scheduler`, and `api` for « Analyser maintenant », → Gmail IMAP over TLS (`imap.gmail.com:993`), Jira (`<site>.atlassian.net`) and Airtable over HTTPS (M24). Nothing inbound from the internet; no port opened on the home router.
- PoC reviewer access through an outbound-only tunnel container on the same network, pointing at `portal` only. The server's Tailscale carries the owner's own access (ARC-111); its configuration is not modified.

## 4. Access control

| Who | Reaches | How |
| --- | --- | --- |
| PoC reviewers | portal | tunnel with identity: Cloudflare Access, one-time code to the reviewers' email addresses (proposed); alternative Tailscale Funnel with a shared password |
| PO (you) | portal, admin screen | the tailnet address from the owner's devices (ARC-111), or the tunnel; admin behind a second password |
| api, scheduler | Claude API | API key from the environment |
| scheduler | Gmail, Jira, Airtable | tokens stored encrypted in the `settings` table, master key from the environment |
| anyone | api, postgres | no path; not published, not tunnelled |

No user accounts in this phase. The tunnel is switched off after the PoC review. Containers run as non-root with pinned image versions.

## 5. Configuration and secrets

- `.env` at `/opt/po-partner/.env`, mode 600, copied once by hand from `private/.env` on the Mac and never by the deploy script: `ANTHROPIC_API_KEY`, `POSTGRES_PASSWORD` (compose derives `DATABASE_URL` from it for the backend processes), `SETTINGS_MASTER_KEY`, `PSEUDONYM_SECRET`, `ADMIN_PASSWORD`, `SCHEDULER_INTERVAL_SECONDS`, `PORTAL_TAILNET_ADDRESS` (not a secret: the address the portal is also published on), plus the source credentials until the encrypted `settings` table takes them. The source credentials are optional (M24): compose passes them as `${KEY:-}`, and a channel without them is off while the product runs (HLD-091); the other keys fail loudly when missing. Gmail and Jira keys added to the server's `.env` by appending them on 2026-11-24.
- Everything the PO may change lives in the `settings` table and is read by both processes at each scheduler run or request: source credentials (encrypted), model and effort per agent, batch size, story auto-generation, the four rulebooks. No restart to apply a change.
- No literal model names, intervals, thresholds or credentials in code or prompts.

## 6. Deployment and operations

- Deploy: `code/scripts/deploy.sh` mirrors `code/` into `/opt/po-partner` with rsync (the server's `.env` protected, refuses a workspace that is not ours) and runs `docker compose build`, stops the scheduler so nothing is analysed beside the tests, runs the automatic tests, then `docker compose up -d`; a failing test restarts the scheduler that ran before. The compose file is `code/compose.yaml`; the server holds exactly what runs. Same pattern as the other products on the box.
- Portal image: a Node stage (the host's `node:20-alpine`) installs from the lockfile and runs the portal's type-check, lint and unit tests before the build, so a failing portal stops the deploy at `docker compose build`; the final stage is the host's `nginx:1.27-alpine` running as `nginx`, port 8080 inside, published as `127.0.0.1:8300`, healthcheck every 30 s. Node never runs in production.
- Tests: the automatic tests run on the server inside the `backend` image; `code/scripts/deploy.sh` runs the unit and contract suites between the build and `up`, so a failing test never reaches the running state; live tests and evals run on demand. Functional tests are the owner's. Nothing is installed on the host and nothing of the product runs on the Mac.
- Schema: created by the application at startup (`create_all`); during the build a schema change means recreating the database volume and re-ingesting from the sources. A migration tool comes with the first schema change that must keep live data.
- Startup order: postgres (healthcheck) → api, scheduler → portal. Restart policy `unless-stopped`. A stop lets the scheduler finish the run it started (grace period 120 s); a run killed anyway is closed as interrupted at the next start. Since 2026-11-19 `postgres`, `scheduler` and `api` run, and `portal` since M15 (the same day).
- Start-up on a reboot: the tailnet binding needs the Tailscale address to exist when Docker starts `portal`; if Docker comes first, `portal` cannot bind and waits for a `docker compose up -d portal` (accepted for the PoC).
- Health: `api` exposes `/health` (database, and the age of the last run), probed by compose every 30 s; the scheduler writes a `scheduler_run` row per run, the age of the last row is its health.
- Logs: JSON to stdout, read with `docker compose logs`; no raw customer text in logs by rule.
- Demo switch: `SCHEDULER_INTERVAL_SECONDS=15` for the PoC review, 60 otherwise.

## 7. Observability

- Every Claude call is an `ai_call` row: process, agent, model, effort, tokens in and out, cache reads, cost, latency, outcome.
- Every scheduler run is a `scheduler_run` row: start, duration, counts per step, errors.
- Both are read by the portal's cost and latency panel. OpenTelemetry is a later addition; the SDK emits spans natively.

## 8. Next hosting

The same compose file moves to Railway (region Amsterdam) or an EU VM with only the environment file changing. The Mac is a client, never a host. Decision deferred to the privacy option.

## 9. DevOps, out of scope for the first version

The first version is a PoC on a single host. The following are deliberately not built and are listed so nobody assumes they exist:

- Backups and restore of the database (manual `pg_dump` only if needed before the PoC review).
- Database housekeeping: retention of `ai_call` and `scheduler_run` rows, archiving of old feedback, vacuum schedules.
- Secret rotation, certificate management beyond what the tunnel provides.
- Monitoring and alerting (uptime, disk, cost thresholds), log shipping, dashboards.
- CI/CD beyond lint and unit tests on push; no automated deploy, no blue-green, no rollback procedure.
- Scaling: replicas, load balancing, managed Postgres.
- Disaster recovery and the home host as a single point of failure.

Each item has a known shape (the sibling products on the same host run most of them) and comes with the second hosting phase, not with the PoC.

## 10. Infrastructure decisions

| ID | Decision | Status |
| --- | --- | --- |
| ARC-101 | Three images, four processes: `backend` runs twice (api, scheduler); the scheduler is the only process running the timer | agreed |
| ARC-102 | Home AI server first; same compose file for the next host | agreed |
| ARC-103 | Only `portal` exposed, through an outbound-only tunnel; api and postgres never published | agreed |
| ARC-104 | PoC reviewer access by identity (Cloudflare Access) rather than a shared password | proposed |
| ARC-105 | pgvector image from day one; embeddings off in this phase | agreed |
| ARC-106 | No local model, no Ollama, no n8n in this phase; Claude API is the only AI | agreed |
| ARC-107 | Memory limits per container to protect the other products on the host | proposed |
| ARC-108 | Vercel + Supabase rejected: wrong shape for a long-running scheduler loop and SSE | agreed |
| ARC-109 | Nothing of the product runs on the Mac: tests, evals and the images run on the home server inside our compose project; tests execute in the `backend` image | agreed |
| ARC-110 | Schema created by the application at startup (`create_all`); a migration tool only with the first schema change that must keep live data | agreed |
| ARC-111 | The portal is also published on the server's Tailscale address, for the owner's devices, without sign-in; alternatives: an SSH forward per session (kept as fallback), `tailscale serve` (HTTPS and a name, but it changes the server's Tailscale configuration, which the sandbox rules forbid), the LAN address (rejected) | agreed (owner, 2026-11-19) |

## Traceability

The register of this document: every infrastructure item and decision, where it is described, and the BRD and HLD items it serves. The LLD names the items it builds (LLD Traceability). "CLAUDE.md, development process" marks an item that serves the owner's sandbox rules rather than a product need.

### Infrastructure items

| ID | Item | Where | Traces to |
| --- | --- | --- | --- |
| ARC-001 | Three images, four processes, one compose file | §1 | HLD-012, HLD-107 |
| ARC-002 | Home AI server, workspace `/opt/po-partner`, our footprint | §2 | BRD-801, CLAUDE.md, development process |
| ARC-003 | Memory limits per container | §2 | CLAUDE.md, development process |
| ARC-004 | One private network; only `portal` published, on loopback and on the tailnet address, never on the LAN | §3 | BRD-305 |
| ARC-005 | Outbound only: Claude API, Gmail IMAP, Jira and Airtable over HTTPS | §3 | BRD-101, HLD-010, HLD-090 |
| ARC-006 | PoC reviewer access through an outbound tunnel, with identity | §3, §4 | BRD-305 |
| ARC-007 | Administration behind a second password | §4 | BRD-305 |
| ARC-008 | Source tokens encrypted in `settings`, master key from the environment | §4, §5 | BRD-142, HLD-086 |
| ARC-009 | Non-root containers, pinned image versions | §4 | BRD-304 |
| ARC-010 | `.env` on the server, mode 600, placed by hand; no literal in code | §5 | BRD-304, HLD-090 |
| ARC-011 | Settings read by both processes at each run or request, no restart | §5 | BRD-143, HLD-085 |
| ARC-012 | Deploy loop: mirror, build, tests gate the `up` | §6 | CLAUDE.md, development process |
| ARC-013 | Schema created by the application at startup | §6 | HLD-051 to HLD-061 |
| ARC-014 | Startup order, restart policy, health | §6 | BRD-306, HLD-058 |
| ARC-015 | JSON logs on stdout, no customer text | §6 | BRD-304, HLD-004 |
| ARC-016 | Demo switch of the scheduler interval | §6 | BRD-301 |
| ARC-017 | Every Claude call and scheduler run recorded and shown | §7 | BRD-303, BRD-309, HLD-057, HLD-058 |
| ARC-018 | Portal image: Node build stage as the portal's test gate, nginx unprivileged serving the build and proxying `/api` on the private network | §1, §6 | HLD-070, HLD-071, HLD-109, BRD-305 |

### Decisions

| ID | Decision | Traces to |
| --- | --- | --- |
| ARC-101 | Three images, four processes; one scheduler | HLD-012, HLD-107 |
| ARC-102 | Home AI server first; same compose file next | BRD-801 |
| ARC-103 | Only `portal` exposed, through an outbound tunnel | BRD-305 |
| ARC-104 | PoC reviewer access by identity (proposed) | BRD-305 |
| ARC-105 | pgvector image from day one, embeddings off | HLD-108 |
| ARC-106 | No local model, no n8n; Claude API only | BRD-802 |
| ARC-107 | Memory limits per container (proposed) | CLAUDE.md, development process |
| ARC-108 | Vercel and Supabase rejected | HLD-023, HLD-107 |
| ARC-109 | Nothing of the product runs on the Mac | CLAUDE.md, development process |
| ARC-110 | Schema by `create_all`; migrations with the first schema change that must keep data | BRD-801 |
| ARC-111 | Portal on the tailnet address for the owner's devices | BRD-305, BRD-308 |

