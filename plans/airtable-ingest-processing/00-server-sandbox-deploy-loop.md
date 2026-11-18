# M0 — Server sandbox and deploy loop

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Status: **done**, 2026-11-18. Part 1, module 0. Both **[decide]** points confirmed by the owner (workspace `/opt/po-partner` with one sudo, `.env` placed by scp). Results at the end.

## Goal

A place on the home server that is ours alone, a one-command deploy from the Mac, and `postgres` running there with a memory limit. Nothing else on the host changes.

## Inventory (read-only SSH, one attempt, server clock 16:33)

| Fact | Value | Consequence |
| --- | --- | --- |
| Host | Ubuntu 26.04 LTS, 12 cores, 30 GiB RAM, 15 GiB available, load 2 | room for our ~1 GiB |
| Disk | 49 GB free of 218 GB (77 % used), one filesystem | watch it; reuse images already present |
| Docker | 29.5.2, Compose v5.1.4, cgroup v2, overlayfs | top-level `name:` and `deploy.resources.limits` honoured |
| User | `aioachim`, groups `docker` and `sudo` | compose without sudo; creating a folder in `/opt` needs one sudo |
| Convention | products in `/opt/<name>/docker-compose.yml`, folders owned by `aioachim`, `/opt` itself root-owned; project named after the folder; network `<project>_default` | follow it |
| Loopback precedent | one sibling publishes `127.0.0.1:8100` | same pattern for our portal in a later module |
| Ports in use | 22 53 80 443 3000 3128 5433 8000 8089 8090 8100 8200 8787 11434, two ephemeral | `8300` reserved for the portal; M0 publishes nothing |
| Images present | `pgvector/pgvector:pg16` runs for three siblings | our `postgres` reuses it: no pull, no disk |
| Tools | rsync, git, python3, curl present; uv absent | rsync deploy works; nothing to install, everything runs in containers |

## Decisions

- **[decide] Workspace `/opt/po-partner`**, the host's convention. `/opt` is root-owned, so the owner runs once: `sudo mkdir /opt/po-partner && sudo chown aioachim:aioachim /opt/po-partner`. Fallback without sudo: `~/po-partner`.
- **Compose**: file `compose.yaml` at the repository root (Compose spec name), project `po_partner` via top-level `name:`, explicit network `po_partner`, volume `po_partner_pgdata`.
- **Postgres**: `pgvector/pgvector:pg16` (already on the host), database and user `po_partner`, password from `.env` with `${POSTGRES_PASSWORD:?}` so a missing value fails loudly, no published port, healthcheck `pg_isready`, `deploy.resources.limits.memory: 512M`, `restart: unless-stopped`.
- **[decide] Server `.env`**: one file, `private/.env` on the Mac, holds every key; scripts and server share the names. It is copied to `/opt/po-partner/.env` by a one-off `scp` plus `chmod 600`, run by me with your go-ahead, never by `deploy.sh`, and refreshed the same way when a key is added (M5: `ANTHROPIC_API_KEY`). Nothing in it is ever printed.
- **Deploy**: `scripts/deploy.sh`. Rsync the repository with `--delete`, excluding `.git`, `private/`, `.venv`, `node_modules`, `dist`, `__pycache__`, `.DS_Store`, protecting `.env` on the server; then `docker compose up -d --build` and `docker compose ps` over SSH. Connection details come from `private/.env`: `DEPLOY_SSH` (user@host), `DEPLOY_SSH_KEY`, `DEPLOY_PATH`. The test step joins in M1 when the backend image exists.

## Files

| File | Content |
| --- | --- |
| `compose.yaml` | project name, network, volume, the `postgres` service; `api`, `scheduler`, `portal` are added by later modules |
| `scripts/deploy.sh` | the deploy loop, about 40 lines, bash strict mode, commented |
| `.env.example` | `POSTGRES_PASSWORD`, `DEPLOY_SSH`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH` added with comments |
| `docs/ARCHITECTURE.md` | §2 host facts from the inventory, §3 port 8300 reserved, §6 workspace path and `.env` placement |
| `JOURNAL.md` | one entry |

## Steps

1. Owner creates `/opt/po-partner` and confirms the two **[decide]** points.
2. I write `compose.yaml`, `scripts/deploy.sh`, `.env.example`; generate `POSTGRES_PASSWORD` into `private/.env` (random, never printed); add the `DEPLOY_*` values there.
3. `scp` the `.env` to the workspace, `chmod 600`.
4. Run `scripts/deploy.sh`: rsync, up.
5. Verify, update ARCHITECTURE, write the journal entry.

## Verification (on the server, read-only)

- `docker compose ps`: `postgres` healthy; `docker ps`: no published port on it.
- `docker compose exec postgres psql -U po_partner -d po_partner -c 'select version()'` answers.
- `docker stats --no-stream`: the memory limit reads 512 MiB.
- Container count before and after differs by exactly one; network list gains exactly `po_partner`.
- `df -h /`: free space unchanged within a few hundred MB.
- Owner verifies: nothing to run; reads the journal entry.

## Not in M0

Backend image and tests in the image (M1), the compose `test` service, tunnel, portal port in use.

## Risks

- `rsync --delete` against a wrong path: the script refuses to run when `DEPLOY_PATH` is empty, is `/`, or does not exist on the server.
- Two `.env` copies drift: by rule the server copy is only ever produced from `private/.env`.

## Result (2026-11-18)

| Check | Result |
| --- | --- |
| `/opt/po-partner` | created, owned by `aioachim`; `.env` mode 600 |
| `scripts/deploy.sh` | rsync + `compose up` from the Mac in one run; refused nothing, nothing to refuse |
| `postgres` | `po_partner-postgres-1` healthy, PostgreSQL 16.14, memory limit 512 MiB, no published port |
| Host before → after | containers 24 → 25, networks 11 → 12 (`po_partner`), volumes 237 → 238 (`po_partner_pgdata`), disk 49 GB free unchanged |
| Owner | nothing to run |
