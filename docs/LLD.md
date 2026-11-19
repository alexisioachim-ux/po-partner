# PO Partner — Low-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: modules, functions, schemas, configuration, error handling, runtime details. Grows with the build, one section per module; what exists is marked with the module that built it. Product behaviour is in `HLD.md`, infrastructure in `ARCHITECTURE.md`.

## 1. Project

- `code/` is the Python project root, the Docker build context and the deploy root: `pyproject.toml`, `uv.lock`, `compose.yaml`, `.env.example`, then `backend/` (the package), `portal/`, `scripts/`, `tests/`. Outside it: `docs/`, `plans/` (not versioned), `private/` (secrets, not versioned), `CLAUDE.md`, `JOURNAL.md`. Paths in this document are relative to `code/`.
- Project `po-partner`, Python `>=3.12,<3.13`, build backend hatchling, package `backend` importable from the root (`python -m backend.scheduler`, later `uvicorn backend.api.main:app`).
- Dependencies are locked with uv (`uv lock` in `code/` on the Mac, the one Mac-side step besides editing and linting); the image installs them with `uv sync --frozen`.

| Dependency | Why | Since |
| --- | --- | --- |
| `sqlmodel` | tables and queries, SQLAlchemy 2 and pydantic underneath | M1 (engine), M2 (tables) |
| `psycopg[binary]` | Postgres driver with bundled libpq | M1 |
| `pydantic-settings` | configuration from the environment | M1 |
| `pytest`, `ruff` (dev group) | tests; lint, import order, format, docstring rules | M1 |

- Quality tooling: ruff, line length 100, rules `E F I B UP N D`, Google docstring convention (docstrings are checked, CLAUDE.md rule 7); `D` relaxed under `tests/`. Lint and format run from `code/` on the Mac before a deploy and inside the image on the server (`ruff check --no-cache`, the runtime user cannot write `/app`).

## 2. Backend module layout

| Layer | Module | Status |
| --- | --- | --- |
| package | `backend/__init__.py` | M1: docstring naming the seven layers |
| configuration | `backend/config.py` | M1 |
| logging | `backend/logging_config.py` | M1 |
| `api` | `backend/api/` | later part |
| `scheduler` | `backend/scheduler/__main__.py` | M1 plumbing check; M8 loop |
| `services` | `backend/services/ingest.py` | M4 ingest; M7 analyse |
| `agents` | `backend/agents/` | M5 runtime, M6 analyst |
| `domain` | `backend/domain/enumerations.py`, `pseudonym.py` | M2: enumerations shared across layers (channels, statuses, outcomes); M4 customer key; M7 guardrails, merge |
| `repository` | `backend/repository/database.py`, `tables.py`, `settings.py`, `ingest_queries.py` | M1 engine; M2 tables, lifecycle, settings store; M4 ingest queries; queries per module |
| defaults | `backend/defaults/` | M2: `settings.json`, later `rulebooks/*.md`; seeded into `settings` at start |
| `sources` | `backend/sources/source_item.py`, `airtable.py` | M3: `SourceItem`, `FetchResult`, `SourceError`; the Airtable connector |

Each layer's `__init__.py` states what the layer owns and what it never does (HLD §5.1).

## 3. Configuration (`backend/config.py`)

`Config` (pydantic-settings, environment only) and `load_config()`. The class is not called `Settings` because `settings` is the product table (HLD §8.2). No other module reads `os.environ`.

| Key | Type | Default | Read by | Set where |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | `PostgresDsn` | required | both processes | derived in `compose.yaml` from `POSTGRES_PASSWORD` |
| `LOG_LEVEL` | `DEBUG` `INFO` `WARNING` `ERROR` | `INFO` | both processes | `.env` |
| `AIRTABLE_TOKEN` | `SecretStr` | required | scheduler (ingest, analyse) | `.env`, until the encrypted `settings` table (admin part) |
| `AIRTABLE_BASE_ID` | str | required | scheduler | `.env` |
| `AIRTABLE_TABLE_ID` | str (`tbl...`) | required | scheduler | `.env`; the table id, not the name: it serves the API path and the record links |
| `PSEUDONYM_SECRET` | `SecretStr`, at least 32 characters | required | scheduler (ingest) | `.env`; `openssl rand -hex 32`, never changed once data exists: every customer would get a new key |

A missing or invalid value raises pydantic's `ValidationError` at start; the process exits non-zero with the traceback. Deliberate: a misconfigured container must fail loudly, not run with defaults.

## 4. Logging (`backend/logging_config.py`)

`configure_logging(level)` replaces the root handlers with one stdout handler and a `JsonFormatter`; calling it twice never duplicates lines. One record is one JSON line:

```json
{"time": "2026-11-18T16:54:14.088+00:00", "level": "INFO", "logger": "backend.scheduler", "message": "database reachable"}
```

Fixed fields `time` (UTC, milliseconds), `level`, `logger`, `message`; then every key passed with `extra=`; then `exception` when one is attached. Rules: the logger receives identifiers and counts, never customer text (HLD §8.1); `extra` keys must not reuse a `LogRecord` attribute name (`process`, `name`, `module`, ...), the standard library raises `KeyError` at the call site.

## 5. Database access and lifecycle (`backend/repository/database.py`)

- `create_engine_from(config)` builds the process-wide engine with `pool_pre_ping=True` (a Postgres restart between two runs costs one reconnect, not a failed run).
- `check_connection(engine)` runs `select 1` and raises when unreachable.
- `session_scope(engine)` is the unit of work: commit on success, rollback on any error, always closed.
- `prepare_database(engine, defaults_dir)` creates the missing tables (`SQLModel.metadata.create_all`) then seeds the missing defaults, under the session-level advisory lock `7_410_001` so two processes starting together never race on `CREATE TABLE`. Idempotent; returns the number of settings seeded. Both processes call it at start.

## 6. Scheduler entry point (`backend/scheduler/__main__.py`)

`main() -> int`: load config, configure logging, build the engine, `prepare_database`. Exit 0 after logging `database ready` with `settings_seeded`; exit 1 after logging `database not ready` with the exception (`SQLAlchemyError`). M8 replaces the body with the timer loop and `scheduler_run` rows.

## 7. Image (`backend/Dockerfile`)

`python:3.12-slim` (minor pinned); uv copied from `ghcr.io/astral-sh/uv:0.13.9`, the version that produced the lock; two `uv sync --frozen` layers (dependencies, then the package) with the uv cache as a BuildKit cache mount so wheels are not baked in; bytecode compiled; `PYTHONUNBUFFERED`, `PYTHONDONTWRITEBYTECODE`; non-root user `app` (uid 10001), `/app` read-only for it; `PATH` on `/app/.venv/bin`. The dev group is installed on purpose: tests run inside this image. Build context is `code/`.

## 8. Compose services (`compose.yaml`)

| Service | Image | Command | Restart | Memory | Ports | Needs |
| --- | --- | --- | --- | --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | postgres | unless-stopped | 512 MiB | none published | — |
| `scheduler` | `po_partner-backend` (built) | `python -m backend.scheduler` | `"no"` until M8 | 768 MiB | none | `postgres` healthy |
| `test` | same image, profile `test` | `pytest` | — | 768 MiB | none | `postgres` healthy; mounts `./tests` read-only |

`DATABASE_URL` is derived once in an anchor from `POSTGRES_PASSWORD` (`${VAR:?}` fails loudly); `LOG_LEVEL` defaults to `INFO`. Project `po_partner`, network `po_partner`, volume `po_partner_pgdata`.

## 9. Deploy loop (`scripts/deploy.sh`)

Reads `DEPLOY_SSH`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH` from `../private/.env`. Refuses a workspace that is missing, or neither empty nor ours (no `compose.yaml`). Rsync mirror of `code/` with `--delete`, excluding `.venv`, `node_modules`, `dist`, caches and `.DS_Store`, protecting the server's `.env`; the server holds exactly what runs. Then over SSH: `docker compose build`, `docker compose run --rm test`, `docker compose up -d`, `docker compose ps -a`. A failing test stops before `up`. The script never writes the server's `.env`.

## 10. Tests layout

Two families. `tests/automatic/` is the build's, grown with each module: `unit/` (pure functions, configuration), `contract/` (the compose Postgres, the sources on recorded responses), `live/` (the real sources, on demand), `evals/` (agent evaluation sets, M9, on demand, cost money). `tests/functional/` is the owner's; the build never writes there. `pytest` runs `unit` and `contract` (`testpaths`) and gates every deploy; `pytest tests/automatic/live` or `.../evals` run by explicit path. Everything runs inside the image on the server, by hand with `docker compose run --rm test [path]`; `-p no:cacheprovider` because the runtime user cannot write `/app`. Details per test in `TEST_BOOK.md`.

## 11. Error handling conventions

- Configuration errors fail at process start, loudly.
- The scheduler logs the exception and exits 1 when the database cannot be prepared (M1, M2); M8 turns run-time failures into a recorded failed run that does not stop the loop.
- `MissingSettingError` (a `KeyError`) when code reads a settings key that is absent: the defaults were not seeded or the key was removed. Loud on purpose, never a silent default.
- Ingest (M4) catches nothing: a `SourceError` is raised before any write, any other error leaves the transaction to the caller's `session_scope`, which rolls back. Rows and cursor stay as they were and the next run retries.
- Later modules add their rules here: Claude call errors, guardrail rejections.

## 12. Schema (`backend/repository/tables.py`, M2)

Conventions: UUID v4 primary keys generated in Python (`id`); every timestamp `timestamptz` in UTC (`utc_now()`); enumerations are `StrEnum` in code (`backend/domain/enumerations.py`, importable by every layer) and `varchar(32)` in the database; documents owned by another module are `jsonb`. Keys and purposes are in HLD §8.2; who writes each table is in the class docstring.

| Table | Columns (type) | Constraints |
| --- | --- | --- |
| `customer` | `id` uuid, `key` varchar, `segment` varchar?, `tier` varchar?, `first_seen_at`, `last_seen_at` timestamptz | PK `id`; unique `key` |
| `feedback` | `id`, `customer_id` uuid, `source` varchar (`airtable` `gmail` `jira`), `source_ref` varchar, `link` varchar?, `received_at` timestamptz, `language` varchar?, `status` varchar (`ingested` `analysed`), `analysis` jsonb?, `ingested_at`, `analysed_at`? timestamptz | PK `id`; FK `customer_id`; unique (`source`, `source_ref`) `feedback_source_ref_unique` |
| `theme` | `id`, `name` varchar, `description` varchar?, `trend` varchar (`new` `rising` `stable` `declining`), `counts_by_week` jsonb, `created_at`, `updated_at` | PK `id`; unique `name` |
| `feedback_theme` | `feedback_id`, `theme_id` uuid | PK both; FKs |
| `feature` | `id`, `theme_id` uuid?, `title`, `description`?, `status` varchar (`candidate` `selected` `discarded`), `rice` jsonb?, `score` float?, `rank` int?, `moscow` varchar? (`must` `should` `could` `wont`), `moscow_rationale`?, `evidence_count` int, `evidence_changed_at`?, `prioritised_at`?, `created_at`, `updated_at` | PK `id`; FK `theme_id` |
| `feature_feedback` | `feature_id`, `feedback_id` uuid, `quote` varchar?, `created_at` | PK both; FKs |
| `scheduler_run` | `id`, `started_at`, `finished_at`?, `status` varchar (`running` `ok` `failed`), `counts` jsonb, `errors` jsonb | PK `id` |
| `ai_call` | `id`, `scheduler_run_id` uuid?, `agent`, `model`, `effort`?, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` int, `cost_usd` numeric(12,6), `latency_ms` int, `outcome` varchar (`ok` `error` `refusal` `invalid_output`), `error` varchar?, `output` jsonb?, `created_at` | PK `id`; FK `scheduler_run_id` |
| `source_cursor` | `source` varchar, `cursor` varchar?, `updated_at` | PK `source` |
| `settings` | `key` varchar, `value` jsonb, `version` int, `updated_at` | PK `key` |

`?` marks a nullable column. `feature.rice` holds one entry per input (`reach`, `impact`, `confidence`, `effort`) with `value`, `rationale`, `locked`; its schema is owned by the domain (Part 2). `feedback.analysis` is the analyst's output (M6).

## 13. Settings store (`backend/repository/settings.py`, M2)

- `read_setting(session, key)` returns the value or raises `MissingSettingError`.
- `write_setting(session, key, value)` inserts, or replaces the value with `version + 1` and a new `updated_at`. The admin screen and the seeder are the only writers.
- `seed_default_settings(session, defaults_dir)` inserts the absent keys from `backend/defaults/settings.json` and one `rulebook.<name>` per `backend/defaults/rulebooks/<name>.md`; a present key is never touched, so the PO's edits survive every restart.

| Key | Default | Consumer |
| --- | --- | --- |
| `analysis.batch_size` | 40 | analyse service (M7) |

Each module adds the keys it consumes, with their defaults, in the module that introduces them.

## 14. Sources (`backend/sources/`, M3)

`source_item.py` is the contract between a source and flow A.

- `SourceItem` (frozen): `source`, `source_ref`, `received_at` (timezone-aware, validated), `link`, `plan`, `role`, `area`, `nps_score`, and `author`, `email`, `text` excluded from `repr` and `str`, so a log line or an exception never shows identity or content.
- `FetchResult(items, next_cursor)`.
- `SourceError(source, status, message)`: HTTP status or `None` for a network failure, the source's own error message, never a record. The scheduler's next run is the retry.

### Airtable (`airtable.py`)

- `AirtableSource(token, base_id, table_id, client=None)`: records endpoint `/v0/{base}/{table}`, record link `https://airtable.com/{base}/{table}/{record}`, Bearer header on every request; the `httpx.Client` is injectable, the offline tests use `MockTransport`. Timeout 30 s.
- `fetch_since(cursor)`: `pageSize=100`, sort `created_time` ascending, filter `NOT(IS_BEFORE({created_time}, 'cursor'))` when a cursor is given; follows `offset` until absent; `next_cursor` is the last record's `createdTime`, else the input cursor. The boundary is inclusive by design: the record at the cursor comes back once more and ingest drops it on `(source, source_ref)`. Strict `IS_AFTER` would skip records created in the same millisecond (the five samples share one `createdTime`).
- `fetch_by_refs(refs)`: `OR(RECORD_ID() = '...')` in chunks of 50; no request for an empty list.
- Mapping: record `id` → `source_ref`; record `createdTime` → `received_at`; fields `author_name`, `email`, `plan`, `role`, `area`, `nps_score`, `comment` → `author`, `email`, `plan`, `role`, `area`, `nps_score`, `text`. The field names are module constants: the source contract that `scripts/airtable_bootstrap.py` creates.
- Errors: any non-200 response or `httpx` error becomes a `SourceError` (429 rate limit included: 5 requests per second per base). A formula value holding a quote or a backslash is refused with `ValueError` before any request.
- `AirtableSource.source` names the channel, so ingest knows which cursor to use even when nothing comes back.

## 15. Ingest (M4)

### Customer key (`backend/domain/pseudonym.py`)

`customer_key(secret, *, source, source_ref, email, author)` returns an HMAC-SHA256 in hexadecimal (64 characters), keyed by `PSEUDONYM_SECRET`, over the first identity present:

| Case | Value hashed |
| --- | --- |
| email given | `email:<normalised email>` |
| else name given | `author:<normalised name>` |
| else (anonymous) | `anonymous:<source>:<source_ref>`: each anonymous item is its own customer |

Normalised means NFKC, trimmed, case-folded. A blank value counts as absent. The labels keep a name written like an email apart from that email.

### Service (`backend/services/ingest.py`)

`ingest_source(session, connector, pseudonym_secret) -> IngestResult`:

1. Read the cursor of `connector.source`, then commit: no transaction stays open during the network calls.
2. `connector.fetch_since(cursor)`.
3. Skip the items already stored or already seen in this fetch (`already_known`) and those with a blank comment (`skipped_blank`).
4. For each remaining item, oldest first: find or create the `customer`, add the `feedback` (status `ingested`).
5. Write the cursor if it moved, commit, log one line with the counts.

`IngestResult(fetched, stored, already_known, skipped_blank)`; `fetched` is the sum of the other three. Rows and cursor share one transaction; the unique `(source, source_ref)` is the backstop.

Customer fields: `tier` = `plan`, `segment` = `role`, both as given by the source; a non-empty value in a newer item replaces the stored one. `first_seen_at` and `last_seen_at` come from `received_at`. No advisory lock: only the scheduler runs ingest, one step at a time. M8 calls the service inside `session_scope` and builds the connector from `Config`.

### Queries (`backend/repository/ingest_queries.py`)

`read_cursor`, `write_cursor`, `stored_source_refs`, `find_customer`.
