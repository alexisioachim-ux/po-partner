# PO Partner — Low-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: modules, functions, schemas, configuration, error handling, runtime details. Grows with the build, one section per module; what exists is marked with the module that built it. Product behaviour is in `HLD.md`, infrastructure in `ARCHITECTURE.md`.

## 1. Project

- Repository root `v2/` is the Python project root: `pyproject.toml`, `uv.lock`, `compose.yaml`, then `backend/` (the package), `portal/`, `tests/`, `evals/`, `scripts/`, `docs/`, `plans/`.
- Project `po-partner`, Python `>=3.12,<3.13`, build backend hatchling, package `backend` importable from the root (`python -m backend.scheduler`, later `uvicorn backend.api.main:app`).
- Dependencies are locked with uv (`uv lock` on the Mac, the one Mac-side step besides editing); the image installs them with `uv sync --frozen`.

| Dependency | Why | Since |
| --- | --- | --- |
| `sqlmodel` | tables and queries, SQLAlchemy 2 and pydantic underneath | M1 (engine), M2 (tables) |
| `psycopg[binary]` | Postgres driver with bundled libpq | M1 |
| `pydantic-settings` | configuration from the environment | M1 |
| `pytest`, `ruff` (dev group) | tests; lint, import order, format, docstring rules | M1 |

- Quality tooling: ruff, line length 100, rules `E F I B UP N D`, Google docstring convention (docstrings are checked, CLAUDE.md rule 7); `D` relaxed under `tests/`. Lint and format run on the Mac before a deploy and inside the image on the server (`ruff check --no-cache`, the runtime user cannot write `/app`).

## 2. Backend module layout

| Layer | Module | Status |
| --- | --- | --- |
| package | `backend/__init__.py` | M1: docstring naming the seven layers |
| configuration | `backend/config.py` | M1 |
| logging | `backend/logging_config.py` | M1 |
| `api` | `backend/api/` | later part |
| `scheduler` | `backend/scheduler/__main__.py` | M1 plumbing check; M8 loop |
| `services` | `backend/services/` | M4 ingest, M7 analyse |
| `agents` | `backend/agents/` | M5 runtime, M6 analyst |
| `domain` | `backend/domain/` | M7 guardrails, merge |
| `repository` | `backend/repository/database.py` | M1 engine; M2 tables and queries |
| `sources` | `backend/sources/` | M3 Airtable |

Each layer's `__init__.py` states what the layer owns and what it never does (HLD §5.1).

## 3. Configuration (`backend/config.py`)

`Config` (pydantic-settings, environment only) and `load_config()`. The class is not called `Settings` because `settings` is the product table (HLD §8.2). No other module reads `os.environ`.

| Key | Type | Default | Read by | Set where |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | `PostgresDsn` | required | both processes | derived in `compose.yaml` from `POSTGRES_PASSWORD` |
| `LOG_LEVEL` | `DEBUG` `INFO` `WARNING` `ERROR` | `INFO` | both processes | `.env` |

A missing or invalid value raises pydantic's `ValidationError` at start; the process exits non-zero with the traceback. Deliberate: a misconfigured container must fail loudly, not run with defaults.

## 4. Logging (`backend/logging_config.py`)

`configure_logging(level)` replaces the root handlers with one stdout handler and a `JsonFormatter`; calling it twice never duplicates lines. One record is one JSON line:

```json
{"time": "2026-11-18T16:54:14.088+00:00", "level": "INFO", "logger": "backend.scheduler", "message": "database reachable"}
```

Fixed fields `time` (UTC, milliseconds), `level`, `logger`, `message`; then every key passed with `extra=`; then `exception` when one is attached. Rules: the logger receives identifiers and counts, never customer text (HLD §8.1); `extra` keys must not reuse a `LogRecord` attribute name (`process`, `name`, `module`, ...), the standard library raises `KeyError` at the call site.

## 5. Database access (`backend/repository/database.py`)

`create_engine_from(config)` builds the process-wide engine with `pool_pre_ping=True` (a Postgres restart between two runs costs one reconnect, not a failed run). `check_connection(engine)` runs `select 1` and raises when unreachable. Tables and queries arrive with M2.

## 6. Scheduler entry point (`backend/scheduler/__main__.py`)

`main() -> int`: load config, configure logging, build the engine, `check_connection`. Exit 0 after logging `database reachable`; exit 1 after logging `database unreachable` with the exception (`SQLAlchemyError`). M8 replaces the body with the timer loop and `scheduler_run` rows.

## 7. Image (`backend/Dockerfile`)

`python:3.12-slim` (minor pinned); uv copied from `ghcr.io/astral-sh/uv:0.13.9`, the version that produced the lock; two `uv sync --frozen` layers (dependencies, then the package) with the uv cache as a BuildKit cache mount so wheels are not baked in; bytecode compiled; `PYTHONUNBUFFERED`, `PYTHONDONTWRITEBYTECODE`; non-root user `app` (uid 10001), `/app` read-only for it; `PATH` on `/app/.venv/bin`. The dev group is installed on purpose: tests run inside this image. Build context is the repository root.

## 8. Compose services (`compose.yaml`)

| Service | Image | Command | Restart | Memory | Ports | Needs |
| --- | --- | --- | --- | --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | postgres | unless-stopped | 512 MiB | none published | — |
| `scheduler` | `po_partner-backend` (built) | `python -m backend.scheduler` | `"no"` until M8 | 768 MiB | none | `postgres` healthy |
| `test` | same image, profile `test` | `pytest` | — | 768 MiB | none | `postgres` healthy; mounts `./tests` read-only |

`DATABASE_URL` is derived once in an anchor from `POSTGRES_PASSWORD` (`${VAR:?}` fails loudly); `LOG_LEVEL` defaults to `INFO`. Project `po_partner`, network `po_partner`, volume `po_partner_pgdata`.

## 9. Deploy loop (`scripts/deploy.sh`)

Reads `DEPLOY_SSH`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH` from `private/.env`. Refuses a workspace that is missing, or neither empty nor ours (no `compose.yaml`). Rsync mirror with `--delete`, excluding `.git`, `private/`, `.venv`, `node_modules`, `dist`, `__pycache__`, `.DS_Store`, protecting the server's `.env`. Then over SSH: `docker compose build`, `docker compose run --rm test`, `docker compose up -d`, `docker compose ps -a`. A failing test stops before `up`. The script never writes the server's `.env`.

## 10. Tests layout

`tests/unit/` for pure functions and configuration, `tests/contract/` for what talks to something real (the compose Postgres; later the sources on recorded fixtures), `evals/` for agent evaluation (M9). The suite runs inside the image on the server, by hand with `docker compose run --rm test`; pytest runs with `-p no:cacheprovider` because the runtime user cannot write `/app`. Details per test in `TEST_BOOK.md`.

## 11. Error handling conventions

- Configuration errors fail at process start, loudly.
- The scheduler logs the exception and exits 1 when the database is unreachable (M1); M8 turns this into a recorded failed run that does not stop the loop.
- Later modules add their rules here: source errors, Claude call errors, guardrail rejections.
