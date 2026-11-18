# M1 — Backend scaffold

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Status: **done**, 2026-11-18. Part 1, module 1. The three **[decide]** points confirmed by the owner. Results at the end.

## Goal

The `backend` image exists, builds on the server, runs as `scheduler`, reads its configuration from the environment, logs JSON, reaches Postgres, and its tests run inside the image and gate every deploy. No business code yet.

## What M1 proves

`scripts/deploy.sh` → rsync → image build → tests pass in the image → `compose up` → the `scheduler` container starts, logs one JSON line saying the database is reachable, exits 0.

## Decisions

- **[decide] Entry point proves the plumbing, not a row.** `PLAN.md` said M1 writes one `scheduler_run` row; that row needs the table, which belongs to M2. M1's `python -m backend.scheduler` connects, runs `select 1`, logs, exits 0. M2 adds the tables, M8 the loop.
- **[decide] One image, tests inside it.** The image installs the dev group too (pytest, ruff; about 20 MB). A compose service `test`, same image, profile `test`, mounts `tests/` read-only and runs `pytest`. `deploy.sh` runs it after the build and before `up`: a failing test blocks the deploy. One build path for the PoC; a runtime-only stage is a roadmap line.
- **[decide] `uv lock` runs on the Mac.** Dependency resolution only, no product code executes; the lock file is versioned so the server build is reproducible with `uv sync --frozen`. The only Mac-side step besides editing.
- **Project root is `v2/`.** `pyproject.toml` and `uv.lock` at the root, package `backend/` (the Architecture's `python -m backend.scheduler` and `uvicorn backend.api.main:app` need it importable as `backend`). Build backend hatchling, Python `>=3.12,<3.13`.
- **Dependencies, M1 only.** `sqlmodel` (brings SQLAlchemy and pydantic, used from M2), `psycopg[binary]`, `pydantic-settings`. Dev: `pytest`, `ruff`. The Anthropic SDK arrives at M5, the HTTP client at M3.
- **Configuration class is `Config`, not `Settings`.** `settings` is the name of the product table (HLD §8.2). `backend/config.py` exposes `Config` (pydantic-settings, environment only) and `load_config()`. M1 keys: `DATABASE_URL`, `LOG_LEVEL`. Each later module adds the keys it uses, nowhere else.
- **`DATABASE_URL` is derived in compose** from `POSTGRES_PASSWORD`: `postgresql+psycopg://po_partner:${POSTGRES_PASSWORD:?}@postgres:5432/po_partner`. One secret in `.env`, no duplicate.
- **Logging is stdlib + a 25-line JSON formatter**, one line per event to stdout: `time`, `level`, `logger`, `message`, plus any `extra` fields (run id, step, counts). Rule from HLD: the logger receives identifiers and counts, never customer text. No logging dependency.
- **Quality tooling**: ruff for lint, import order and format, line length 100, rules `E F I B UP N D` with the Google docstring convention so rule 7 (docstrings) is checked, not hoped. Docstring rules relaxed for `tests/`.
- **Image**: `python:3.12-slim` (minor pinned, patch floats for security fixes), uv copied from the official `ghcr.io/astral-sh/uv` image at a pinned tag checked at build time, `uv sync --frozen` in two layers (dependencies, then the package), bytecode compiled, non-root user `app`, `PATH` on the venv. Context is the repository root, Dockerfile at `backend/Dockerfile`.
- **Compose**: `scheduler` service built from the Dockerfile, image `po_partner-backend`, memory limit 768 MiB, `depends_on: postgres: condition: service_healthy`, `restart: "no"` until M8 makes it a loop (otherwise a clean exit restarts forever). `test` service on the same image, profile `test`, no restart.

## Files

| File | Content |
| --- | --- |
| `pyproject.toml` | project, dependencies, dev group, hatch packages, pytest `testpaths`, ruff config |
| `uv.lock` | generated on the Mac |
| `backend/__init__.py` | package docstring: the seven layers in one paragraph |
| `backend/{api,scheduler,services,agents,domain,repository,sources}/__init__.py` | one docstring each: what the layer owns, what it never does (HLD §5.1). Empty otherwise |
| `backend/config.py` | `Config`, `load_config()` |
| `backend/logging_config.py` | `configure_logging(level)`, `JsonFormatter` |
| `backend/repository/database.py` | `create_engine_from(config)`, `check_connection(engine)` running `select 1` |
| `backend/scheduler/__main__.py` | load config → configure logging → check connection → log → exit code |
| `backend/Dockerfile` | as above |
| `compose.yaml` | `scheduler` and `test` services, derived `DATABASE_URL` |
| `scripts/deploy.sh` | build, test, then up |
| `.env.example` | `LOG_LEVEL=INFO` |
| `tests/unit/test_config.py` | loads from environment; missing `DATABASE_URL` fails loudly |
| `tests/unit/test_logging_config.py` | one record → one valid JSON line with the expected fields and extras |
| `tests/contract/test_postgres.py` | `check_connection` against the compose Postgres |
| `backend/README.md` | replaced by the real layout |
| `docs/LLD.md` v0.1 | module layout, configuration keys, logging format, image, compose services, test layout |
| `docs/TEST_BOOK.md` v0.1 | the three tests, how they run, what was checked by hand |
| `docs/ARCHITECTURE.md` | §6: tests gate the deploy |
| `JOURNAL.md` | one entry |

## Steps

1. Owner confirms the three **[decide]** points.
2. Write `pyproject.toml`, run `uv lock` on the Mac.
3. Write the package, config, logging, database, entry point, tests.
4. Write the Dockerfile, extend `compose.yaml` and `deploy.sh`.
5. `scripts/deploy.sh`: build, tests, up. Fix until green.
6. Verify, write LLD and Test book, journal.

## Verification (on the server)

- `deploy.sh` output: image built, `3 passed`, `scheduler` exited with code 0, `postgres` healthy.
- `docker compose logs scheduler`: exactly one JSON line, `"message": "database reachable"`, no stack trace.
- `docker compose run --rm test` passes a second time (idempotent).
- Image size noted in the journal (expected under 300 MB); disk free noted.
- `ruff check` and `ruff format --check` clean, run inside the image.
- Host: our containers only; counts in the journal.
- Owner verifies: nothing to run; reads the journal and the LLD §module layout.

## Not in M1

Tables and models (M2), the Airtable source (M3), any Claude call (M5), the `api` service, the loop (M8).

## Risks

- The lock resolves for Linux x86_64 in the image although produced on macOS: uv locks for all platforms by default, checked by the `--frozen` build.
- `python:3.12-slim` lacks `libpq`: `psycopg[binary]` ships its own, no apt package needed.
- Build time on the server: dependencies layer cached after the first build; only the package layer rebuilds on each deploy.

Rough effort: 1.5 h.

## Result (2026-11-18)

| Check | Result |
| --- | --- |
| `deploy.sh` | rsync, build, `10 passed`, `up`, `ps -a`; three runs, the last two green end to end |
| `scheduler` | exits 0, one JSON line `database reachable`, runs as `app`, limit 768 MiB |
| Tests | 10 (4 config, 3 logging, 1 Postgres round-trip, 2 entry point); pass a second time |
| Lint | ruff check and format clean, on the Mac and inside the image (`--no-cache`) |
| Image | 377 MB, above the 300 MB guess: dev group and compiled bytecode; first build was 476 MB until the uv cache became a BuildKit cache mount. Runtime-only stage stays a roadmap line |
| Bug caught by the deploy, not the tests | `extra={"process": ...}` collides with a `LogRecord` attribute. Fixed; `main()` now has two tests |
| Host | our two containers only; two superseded build layers of ours remain on disk (48 GB free, was 49); cleaning our own images is later housekeeping, never a global prune |
| Documents | LLD v0.1 and Test book v0.1 created; HLD §5.1 gained the missing `sources` row; Architecture §6; docs index |
