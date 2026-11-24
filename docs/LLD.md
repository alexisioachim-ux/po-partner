# PO Partner — Low-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 1.12, 2026-11-24. Scope: modules, functions, schemas, configuration, error handling, runtime details. Grows with the build, one section per module; what exists is marked with the module that built it. Every section is an item: `LLD-0nn` is §n (sections are only ever appended, above Traceability, so the two never drift). The register in Traceability, the last section, lists each item with the HLD and ARC items it builds; the TEST_BOOK items trace to these. Product design is HLD, infrastructure ARCHITECTURE, requirements BRD.

## 1. Project

- `code/` is the Python project root, the Docker build context of the backend and the deploy root: `pyproject.toml`, `uv.lock`, `compose.yaml`, `.env.example`, then `backend/` (the package), `portal/` (its own npm project and build context, §26), `scripts/`, `tests/`. Outside it: `docs/`, `plans/` (not versioned), `private/` (secrets, not versioned), `CLAUDE.md`, `JOURNAL.md`. Paths in this document are relative to `code/`.
- Project `po-partner`, Python `>=3.12,<3.13`, build backend hatchling, package `backend` importable from the root (`python -m backend.scheduler`, `python -m backend.api`).
- Dependencies are locked with uv (`uv lock` in `code/` on the Mac, the one Mac-side step besides editing and linting); the image installs them with `uv sync --frozen`.

| Dependency | Why | Since |
| --- | --- | --- |
| `sqlmodel` | tables and queries, SQLAlchemy 2 and pydantic underneath | M1 (engine), M2 (tables) |
| `psycopg[binary]` | Postgres driver with bundled libpq | M1 |
| `pydantic-settings` | configuration from the environment | M1 |
| `httpx` | the HTTP client of the Airtable and Jira sources | M3; M24 Jira |
| `anthropic` (2.10) | the Claude Python SDK, called directly (HLD-101); brings its own HTTP client, `httpx2` | M5 |
| `fastapi` | the api process (HLD-062) | M12 |
| `uvicorn` | its server | M12 |
| `pytest`, `ruff` (dev group) | tests; lint, import order, format, docstring rules | M1 |

- Quality tooling: ruff, line length 100 (the formatter), rules `E F I B UP N D` and `CPY001` (preview, selected explicitly: the copyright line of CLAUDE.md rule 11; `E501` at 110 so that line fits), Google docstring convention (docstrings are checked, CLAUDE.md rule 7); `D` relaxed under `tests/`. Lint and format run from `code/` on the Mac before a deploy and inside the image on the server (`ruff check --no-cache`, the runtime user cannot write `/app`).

## 2. Backend module layout

| Layer | Module | Status |
| --- | --- | --- |
| package | `backend/__init__.py` | M1: docstring naming the seven layers |
| configuration | `backend/config.py` | M1 |
| logging | `backend/logging_config.py` | M1 |
| errors | `backend/errors.py` | M25: how an error is told where it is stored or shown (§37) |
| `api` | `backend/api/__main__.py`, `app.py`, `dependencies.py`, `routes_read.py`, `routes_command.py`, `routes_chat.py` | M12; M15 the portal's routes; M17 the writer's; M22 the chat's, streamed (§33); M25 the refusal table in `app.py` (§37); M27 the commands' typed answers (§38) |
| `scheduler` | `backend/scheduler/__main__.py`, `loop.py` | M1 plumbing check; M8 loop; M28 the review step (§39) |
| `services` | `backend/services/ingest.py`, `analyse.py`, `backlog.py`, `prioritise.py`, `ranking.py`, `override.py`, `write_story.py`, `validate_story.py`, `chat.py`, `explain.py`, `review.py` | M4 ingest; M7 analyse; M9 starting backlog; M11 prioritise, ranking, override; M17 write story; M20 « Validation PO » (§31); M22 chat and explain (§33); M28 the nightly review (§39) |
| `agents` | `backend/agents/runtime.py`, `analyst/`, `prioritizer/`, `writer/`, `assistant/`, `reviewer/` | M5 runtime; M6 analyst, M10 prioritizer, M16 writer (`prompt.md`, `schema.py`, `agent.py` each); M21 assistant (`prompt.md`, `tools.py`, `agent.py`, §32); M28 reviewer (`prompt.md`, `schema.py`, `agent.py`, §39) |
| `domain` | `backend/domain/enumerations.py`, `pseudonym.py`, `cost.py`, `text.py`, `scrub.py`, `guardrails.py`, `merge.py`, `trends.py`, `scoring.py`, `estimate_guardrails.py`, `backlog_edits.py`, `decisions.py`, `evidence.py`, `story_rules.py`, `story_readiness.py` (M20), `story_guardrails.py`, `story_markdown.py`, `sprints.py` (M19), `trade_offs.py` (2026-11-23), `confirmation.py` (M21), `review.py` (M28) | M2: enumerations shared across layers (channels, statuses, outcomes; M5 effort levels; M7 feature kinds; M15 origins, decision kinds; M17 story triggers; M18 closed statuses; 2026-11-23 planned sprint, card status; M22 conversation kinds); M4 customer key; M5 cost of a call; M7 text comparison, scrub, guardrails, merge, trends; M10, M11 scoring and the estimate guardrails; M15 the PO's edits and « À décider »; M17 the evidence summary, the story rules and size, the story guardrails and Markdown; 2026-11-23 the next sprint's cards (§30); M21 the confirmation gate; M28 the review's rules (§39) |
| `repository` | `backend/repository/database.py`, `tables.py`, `settings.py`, `ingest_queries.py`, `analyse_queries.py`, `scheduler_queries.py`, `feature_queries.py`, `locks.py`, `read_models.py`, `overview_read_model.py`, `backlog_read_model.py`, `story_queries.py`, `story_read_model.py`, `conversation_read_model.py` | M1 engine; M2 tables, lifecycle, settings store; M4 ingest queries; M7 analyse queries; M8 scheduler queries; M11 feature queries and the advisory locks; M12 read models; M15 the dashboard's and the backlog's read models; M17 the story queries and read model; M22 the conversation read model; M25 the shared helpers (§37); queries per module |
| defaults | `backend/defaults/` | M2: `settings.json`; M6: `rulebooks/product-context.md`, `analysis-rules.md`; M9: `starting_backlog.json`; M10: `rulebooks/judgement-rules.md`; M16: `rulebooks/story-standards.md`; seeded into `settings` at start, the backlog loaded by the scheduler |
| `sources` | `backend/sources/source_item.py`, `airtable.py`, `gmail.py`, `jira.py`, `connectors.py` | M3: `SourceItem`, `FetchResult`, `SourceError`; the Airtable connector; M12: `connectors_from(config)`, shared by both processes; M24: the `SourceConnector` protocol, the Gmail and Jira connectors (§35); M25: one timeout (§14) |

Each layer's `__init__.py` states what the layer owns and what it never does (HLD-013). `config.py`, `logging_config.py` and `errors.py` sit at the package root, outside the seven layers: every layer may import them.

## 3. Configuration (`backend/config.py`)

`Config` (pydantic-settings, environment only) and `load_config()`. The class is not called `Settings` because `settings` is the product table (HLD §8.2). No other module reads `os.environ`.

| Key | Type | Default | Read by | Set where |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | `PostgresDsn` | required | both processes | derived in `compose.yaml` from `POSTGRES_PASSWORD` |
| `LOG_LEVEL` | `DEBUG` `INFO` `WARNING` `ERROR` | `INFO` | both processes | `.env` |
| `AIRTABLE_TOKEN` | `SecretStr` | empty: Airtable off (M24) | both processes (ingest, analyse; the api through « analyse now ») | `.env`, until the encrypted `settings` table (admin part, RMP-003) |
| `AIRTABLE_BASE_ID` | str | empty: Airtable off | both processes | `.env` |
| `AIRTABLE_TABLE_ID` | str (`tbl...`) | empty: Airtable off | both processes | `.env`; the table id, not the name: it serves the API path and the record links |
| `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | str, `SecretStr` | empty: Gmail off | both processes (M24) | `.env`; a Google app password (2-step verification on), 16 letters |
| `GMAIL_SUBJECT_FILTER` | str, plain ASCII words | empty: Gmail off, so a whole mailbox is never read | both processes (M24) | `.env`; `TASKFLOW` |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | str, str, `SecretStr`, str (`SUP`) | empty: Jira off | both processes (M24) | `.env`; a classic API token (not « with scopes »), its expiry after the demo |
| `PSEUDONYM_SECRET` | `SecretStr`, at least 32 characters | required | scheduler (ingest) | `.env`; `openssl rand -hex 32`, never changed once data exists: every customer would get a new key |
| `ANTHROPIC_API_KEY` | `SecretStr` | required | both processes (agent calls) | `.env`; a Console key. Passed to the SDK by `create_claude_client`, so `Config` stays the one reader of the environment |
| `SCHEDULER_INTERVAL_SECONDS` | positive int | 60 | scheduler (M8) | `compose.yaml` passes `.env`'s value or 60; 15 for the PoC review (ARC-016) |
| `API_HOST`, `API_PORT` | str, positive int | `0.0.0.0`, 8000 | api (M12) | defaults; the port is inside the network only |

A missing or invalid value raises pydantic's `ValidationError` at start; the process exits non-zero with the traceback. Deliberate: a misconfigured container must fail loudly, not run with defaults. The channel keys are the exception (M24, HLD-091): empty, they turn their channel off (§35).

## 4. Logging (`backend/logging_config.py`)

`configure_logging(level)` replaces the root handlers with one stdout handler and a `JsonFormatter`; calling it twice never duplicates lines. One record is one JSON line:

```json
{"time": "2026-11-18T16:54:14.088+00:00", "level": "INFO", "logger": "backend.scheduler", "message": "database reachable"}
```

Fixed fields `time` (UTC, milliseconds), `level`, `logger`, `message`; then every key passed with `extra=`; then `exception` when one is attached. Rules: the logger receives identifiers and counts, never customer text (HLD §8.1); `extra` keys must not reuse a `LogRecord` attribute name (`process`, `name`, `module`, ...), the standard library raises `KeyError` at the call site. One library guard (M5): the Claude SDK's logger (`anthropic`) writes every request, prompt included, at DEBUG, so `configure_logging` keeps it at INFO or above whatever `LOG_LEVEL` says. At INFO the SDK's HTTP client logs only the URL and the status.

## 5. Database access and lifecycle (`backend/repository/database.py`)

- `create_engine_from(config)` builds the process-wide engine with `pool_pre_ping=True` (a Postgres restart between two runs costs one reconnect, not a failed run).
- `check_connection(engine)` runs `select 1` and raises when unreachable.
- `session_scope(engine)` is the unit of work: commit on success, rollback on any error, always closed. `OpenSession` (M25) is the type of a factory of such units, defined here once: the scheduler loop, the assistant's tools, the chat service, the API's `open_session` and the chat routes take one.
- `prepare_database(engine, defaults_dir)` creates the missing tables (`SQLModel.metadata.create_all`) then seeds the missing defaults, under the session-level advisory lock `7_410_001` so two processes starting together never race on `CREATE TABLE`. Idempotent; returns the number of settings seeded. Both processes call it at start.

## 6. Scheduler entry point (`backend/scheduler/__main__.py`)

`main(stop=None) -> int`: load config, configure logging, build the engine, `prepare_database`; log `database ready` with `settings_seeded`, then hand over to the loop (§19) until `stop` is set, and exit 0. Without `stop`, SIGTERM (docker stop) and SIGINT set it. Exit 1 after logging `database not ready` with the exception (`SQLAlchemyError`).

## 7. Image (`backend/Dockerfile`)

`python:3.12-slim` (minor pinned); uv copied from `ghcr.io/astral-sh/uv:0.13.9`, the version that produced the lock; two `uv sync --frozen` layers (dependencies, then the package) with the uv cache as a BuildKit cache mount so wheels are not baked in; bytecode compiled; `PYTHONUNBUFFERED`, `PYTHONDONTWRITEBYTECODE`; non-root user `app` (uid 10001), `/app` read-only for it; `PATH` on `/app/.venv/bin`. The dev group is installed on purpose: tests run inside this image. Build context is `code/`.

## 8. Compose services (`compose.yaml`)

| Service | Image | Command | Restart | Memory | Ports | Needs |
| --- | --- | --- | --- | --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | postgres | unless-stopped | 512 MiB | none published | — |
| `scheduler` | `po_partner-backend` (built) | `python -m backend.scheduler` | unless-stopped; `stop_grace_period: 120s`, so a run with two Claude calls ends | 768 MiB | none | `postgres` healthy |
| `api` | same image | `python -m backend.api` | unless-stopped | 512 MiB | 8000 exposed inside the network, none published; healthcheck `GET /health` every 30 s | `postgres` healthy |
| `test` | same image, profile `test` | `pytest` | — | 768 MiB | none | `postgres` healthy; mounts `./tests` read-only |
| `portal` | `po_partner-portal` (built from `./portal`, §26) | nginx | unless-stopped | 64 MiB | `127.0.0.1:8300` and `${PORTAL_TAILNET_ADDRESS}:8300` → 8080 (ARC-111); healthcheck `wget /` every 30 s | `api` started |

`DATABASE_URL` is derived once in an anchor from `POSTGRES_PASSWORD` (`${VAR:?}` fails loudly); `LOG_LEVEL` defaults to `INFO`, `SCHEDULER_INTERVAL_SECONDS` to 60. Project `po_partner`, network `po_partner`, volume `po_partner_pgdata`.

## 9. Deploy loop (`scripts/deploy.sh`)

Reads `DEPLOY_SSH`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH` from `../private/.env`. Refuses a workspace that is missing, or neither empty nor ours (no `compose.yaml`). Rsync mirror of `code/` with `--delete`, excluding `.venv`, `node_modules`, `dist`, caches and `.DS_Store`, protecting the server's `.env`; the server holds exactly what runs. Then over SSH: `docker compose build`, `docker compose stop scheduler` (so no analysis runs beside the tests, M8), `docker compose run --rm test`, `docker compose up -d`, `docker compose ps -a`. A failing test restarts the scheduler that ran before (`docker compose start scheduler`, its old image) and stops before `up`. The script never writes the server's `.env`.

## 10. Tests layout

Two families. `tests/automatic/` is the build's, grown with each module: `unit/` (pure functions, configuration), `contract/` (the compose Postgres, the sources on recorded responses), `live/` (the real sources, on demand), `evals/` (agent evaluation sets, with the dataset part, on demand, cost money). `tests/functional/` is the owner's; the build never writes there. `pytest` runs `unit` and `contract` (`testpaths`) and gates every deploy; `pytest tests/automatic/live` or `.../evals` run by explicit path. Everything runs inside the image on the server, by hand with `docker compose run --rm test [path]`; `-p no:cacheprovider` because the runtime user cannot write `/app`. Details per test in TEST_BOOK.

## 11. Error handling conventions

- Configuration errors fail at process start, loudly.
- The scheduler logs the exception and exits 1 when the database cannot be prepared (M1, M2); M8 turns run-time failures into a recorded failed run that does not stop the loop.
- `MissingSettingError` (a `KeyError`) when code reads a settings key that is absent: the defaults were not seeded or the key was removed. Loud on purpose, never a silent default.
- Ingest (M4) catches nothing: a `SourceError` is raised before any write, any other error leaves the transaction to the caller's `session_scope`, which rolls back. Rows and cursor stay as they were and the next run retries.
- Claude calls (M5) never raise for what the API answers: a refusal, a truncated answer, an answer outside the schema or an `anthropic.APIError` after the SDK's retries becomes an outcome on the returned `ai_call` row (§16), and the calling service decides. Wrong agent settings raise `ValidationError` before any request; any other exception is a bug and propagates.
- Guardrails (M7) never raise on an answer: whatever breaks a rule is dropped or emptied, and counted (§18).
- Analyse (M7): an `error` outcome counts no attempt; a refused, cut or invalid answer counts one for each feedback of the batch; a feedback left out of a usable answer counts one; at `analysis.max_attempts` the feedback is `failed`. A `SourceError` while re-reading sets that channel aside for the run, its feedbacks untouched (M24, §35); before M24 it raised before any write. Any exception after the `ai_call` commit propagates, and the caller's `session_scope` rolls the merge back.
- Error text (M25, `backend/errors.py`, §37): wherever an error is stored or shown (a run's errors, an `ai_call` row, a tool's answer, a `SourceError`), it is its class and message in 300 characters at most (`ERROR_MAX_CHARS`); a validation error is told by where it failed, never by its values.
- Scheduler loop (M8): a step that raises is logged with its traceback and recorded on the run as `<step>: ` followed by its error text; the next steps still run and the run ends `failed`. A run that cannot start or finish (database unreachable) is logged and skipped; the loop never stops on an error.
- Prioritise (M11): the same rule as analyse. An `error` outcome counts nothing; a refused, cut or invalid answer counts one attempt for each item of the batch; an item whose estimate the guardrails refuse counts one; at `prioritization.max_attempts` the item is left out until new evidence arrives.
- Override (M11, M15): `InvalidEditError` (a `ValueError`) for an unknown input or a value off its scale, `FeatureNotFoundError` (a `LookupError`), both in `backend/domain/backlog_edits.py`; nothing is written.
- API (M12): `404` for an unknown item, `422` for an invalid override or request body, `409` when the lock of a command is held, `503` from `/health` when the database does not answer. Any other exception is a `500` and the request's unit of work rolls back. Since M25 no route converts a refusal: the services raise their own errors, and `REFUSALS` in `api/app.py` answers each with its status and detail, once for every route (§37); the `409` of a busy command and `/health`'s `503` stay in their routes.
- Backlog edits (M15, M19): `InvalidEditError` (a `ValueError`, `backend/domain/backlog_edits.py`) for a value off its scale, an unknown input, an input set and given back at once, nothing to give back, a sprint that has ended, actual points without « livré » or off the effort scale, a roadmap item given anything but its points, sprint, status and actual points, or a set naming an item twice; `FeatureNotFoundError` (a `LookupError`, same module) for an unknown item. Raised before any write; the API answers `422` and `404`. A roadmap item whose kind and normalised title exist raises `DuplicateItemError` (`backend/services/backlog.py`, `409`).
- Write story (M17): `FeatureNotFoundError` for an unknown item, `InvalidStoryRequestError` (a `ValueError`) for a closed one (discarded or delivered, M18); raised before any call or write, the API answers `404` and `422`. Story rules that do not fit together raise `ValidationError` when read, before any call. What the writer answers never raises: a refusal, a cut answer, an answer outside the schema, an API error or a story the guardrails refuse is an outcome on the `ai_call` row and in the result (§28). An automatic draft that stores no story counts one attempt on the item, unless the outcome is `error`; a stored story resets the count; at `stories.max_attempts` the item gets no automatic draft until a story is stored for it; a command counts none.
- Assistant (M21, M22, M25): a tool's refusal is an error result Claude can correct (§32). A turn that fails, is cut by a closed stream or breaks on our side is stored with its reason, best effort (a failure to store it is logged), Claude's history untouched and the proposals cleared (§33).
- Review (M28): a failed reviewer call is a failed `ai_call` row; a later run the same day tries again, at most `review.max_attempts_per_day` calls a day (§39).
- Later modules add their rules here.

## 12. Schema (`backend/repository/tables.py`, M2)

Conventions: UUID v4 primary keys generated in Python (`id`); every timestamp `timestamptz` in UTC (`utc_now()`); enumerations are `StrEnum` in code (`backend/domain/enumerations.py`, importable by every layer) and `varchar(32)` in the database; documents owned by another module are `jsonb`. Keys and purposes are in HLD §8.2; who writes each table is in the class docstring.

| Table | Columns (type) | Constraints |
| --- | --- | --- |
| `customer` | `id` uuid, `key` varchar, `segment` varchar?, `tier` varchar?, `first_seen_at`, `last_seen_at` timestamptz | PK `id`; unique `key` |
| `feedback` | `id`, `customer_id` uuid, `source` varchar (`airtable` `gmail` `jira`), `source_ref` varchar, `link` varchar?, `received_at`, `written_at` timestamptz, `language` varchar?, `status` varchar (`ingested` `analysed` `failed`), `analysis` jsonb?, `analysis_attempts` int, `ingested_at`, `analysed_at`? timestamptz | PK `id`; FK `customer_id` (indexed); unique (`source`, `source_ref`) `feedback_source_ref_unique` |
| `theme` | `id`, `name` varchar, `description` varchar?, `trend` varchar (`new` `rising` `stable` `declining`), `counts_by_week` jsonb, `created_at`, `updated_at` | PK `id`; unique `name` |
| `feedback_theme` | `feedback_id`, `theme_id` uuid | PK both; FKs |
| `feature` | `id`, `theme_id` uuid?, `kind` varchar (`feature` `bug`), `origin` varchar (`roadmap` `feedback`), `target_sprint` int? (M19: the sprint the PO planned it into; null: not planned), `actual_points` int? (M19: the points it took, once delivered), `title`, `description`?, `status` varchar (`candidate` `selected` `discarded` `delivered`; the last two close the item, `CLOSED_STATUSES`, M18), `rice` jsonb? (a roadmap item: only `effort`, the PO's points, locked, M18), `score` float?, `rank` int?, `previous_rank` int?, `rank_changed_at`?, `moscow` varchar? (`must` `should` `could` `wont`), `moscow_rationale`?, `moscow_locked` bool, `moscow_by_agent` varchar?, `risks` jsonb, `dependencies` jsonb, `prioritization_attempts` int, `story_attempts` int, `evidence_count` int, `evidence_changed_at`?, `prioritised_at`?, `explanation` varchar? and `explained_at`? (M22: the latest deeper « Pourquoi ? » and its date, HLD-133; added on the server by hand), `created_at`, `updated_at` | PK `id`; FK `theme_id` (indexed) |
| `feature_feedback` | `feature_id`, `feedback_id` uuid, `quote` varchar?, `created_at` | PK both; FKs |
| `story` | `id`, `feature_id` uuid, `version` int, `trigger` varchar (`automatic` `command`), `instruction` varchar?, `content` jsonb, `ai_call_id` uuid, `created_at`, `validated_by_po_at` timestamptz? (M20: « Validation PO »; added on the server by hand, `ALTER TABLE story ADD COLUMN validated_by_po_at timestamptz`, `create_all` on a fresh volume) | PK `id`; FKs `feature_id` (indexed), `ai_call_id`; unique (`feature_id`, `version`) `story_version_unique` |
| `scheduler_run` | `id`, `started_at`, `finished_at`?, `status` varchar (`running` `ok` `failed`), `counts` jsonb, `errors` jsonb | PK `id` |
| `ai_call` | `id`, `scheduler_run_id` uuid?, `agent`, `model`, `effort`?, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` int, `cost_usd` numeric(12,6), `latency_ms` int, `outcome` varchar (`ok` `error` `refusal` `invalid_output`), `error` varchar?, `output` jsonb?, `created_at`, `conversation_id` uuid? (M22: an assistant request's conversation; added on the server by hand) | PK `id`; FKs `scheduler_run_id` (indexed), `conversation_id` (indexed, `ai_call_conversation_id_fkey`) |
| `conversation` | `id`, `kind` varchar (`chat` `explanation`), `feature_id` uuid? (an explanation's item), `title` varchar? (the PO's name for a chat, M26, §36), `messages` jsonb (Claude's history, every block), `transcript` jsonb (one `TurnView` per turn), `pending_confirmations` jsonb (`{tool, input}`), `created_at`, `updated_at` (M22, §33) | PK `id`; FK `feature_id` (indexed) |
| `source_cursor` | `source` varchar, `cursor` varchar?, `updated_at` | PK `source` |
| `settings` | `key` varchar, `value` jsonb, `version` int, `updated_at` | PK `key` |

`?` marks a nullable column. `feature.rice` holds one entry per input (`reach`, `impact`, `confidence`, `effort`) with `value`, `rationale`, `locked`, and `agent_value`, the agent's value kept while the PO's is locked (M15); its schema is owned by the domain (M10, M11, M15). `feedback.analysis` is the guarded analysis of the feedback, without its batch ref (§18). `feedback.written_at` is the date the author wrote it when the source carries one, else `received_at`. Loaded rows hold enumeration columns as `str`; code that needs the type converts once (`Source(row.source)`). M7 added `feature.kind`, `feedback.written_at`, `feedback.analysis_attempts`; M8 added `feature.risks`, `feature.dependencies` (lists of strings) and `feature.prioritization_attempts` for M10 and M11; M15 the seven columns of origin, roadmap target, MoSCoW lock and rank movement. Until M14 the volume was recreated only when it held unedited defaults (ARC-110); for M15 the owner agreed to recreate it with live data in it (6 feedbacks re-ingested from Airtable, the backlog re-estimated). M17 added `feature.story_attempts` and the table `story`, and the owner agreed to recreate the volume again (TST-117). `story.content` is the guarded `StoryDraft` (§27); its size is never stored, it is derived when read (§28). `ai_call.output` holds what the calling service kept (§16); the reviewer's is the nightly review itself, with no table of its own (M28, §39, HLD-135).

## 13. Settings store (`backend/repository/settings.py`, M2)

- `read_setting(session, key)` returns the value or raises `MissingSettingError`.
- `read_rulebook(session, name)` reads `rulebook.<name>` the same way (M6).
- `write_setting(session, key, value)` inserts, or replaces the value with `version + 1` and a new `updated_at`; meant for the admin screen (not built, RMP-002; the tests use it). The admin screen and the seeder are the only writers.
- `seed_default_settings(session, defaults_dir)` inserts the absent keys from `backend/defaults/settings.json` and one `rulebook.<name>` per `backend/defaults/rulebooks/<name>.md`; a present key is never touched, so the PO's edits survive every restart.
- `load_defaults(defaults_dir)`: `settings.json` plus one `rulebook.<name>` per rulebook file. `read_scales(session)` (M15, §22), `read_calendar(session)` (M19, §29) and `read_trend_rule(session)` (M25: `trend.window_weeks` and `trend.min_change` as a `TrendRule`, for analyse and the themes read) read and validate their settings.

| Key | Default | Consumer |
| --- | --- | --- |
| `analysis.batch_size` | 30 (40 until M6: about 430 output tokens per feedback, measured, so 40 would pass the analyst's 16 000) | analyse service (M7) |
| `model_prices` | USD per million tokens per model, `input` `output` `cache_read` `cache_write`: `claude-opus-5-5` 4, 20, 0.20, 5; `claude-opus-5` 5, 25, 0.50, 6.25 (Anthropic's price list, checked 2026-11-19; cache writes at the 5-minute rate) | agent runtime (M5) |
| `agent.<name>` | `{"model", "effort", "max_tokens", "fallback_model"}`; seeded by the module that brings the agent | agent runtime (M5) |
| `agent.analyst` | `claude-opus-5-5`, `medium`, 16 000, `claude-opus-5` | analyst (M6) |
| `analysis.max_attempts` | 3: failed analyses before a feedback is `failed` | analyse service (M7) |
| `guardrails.quote_max_chars` | 200 | guardrails (M7) |
| `guardrails.max_highlights` | 5 | guardrails (M7) |
| `guardrails.free_mail_domains` | 25 public mail domains (`gmail.com`, `orange.fr`, ...): an address there names no company | scrub (M7) |
| `trend.window_weeks` | 2 | trends (M7) |
| `trend.min_change` | 2 | trends (M7) |
| `agent.prioritizer` | `claude-opus-5-5`, `medium`, 16 000, `claude-opus-5` | prioritizer (M10) |
| `prioritization.batch_size` | 10 | prioritise service (M11) |
| `prioritization.quotes_per_item` | 3 | prioritise service (M11) |
| `prioritization.max_attempts` | 3: refused estimates before an item waits for new evidence | prioritise service (M11) |
| `scoring.scales` | `reach_max` 2000 (whole numbers from 0); `impact` 0.25, 0.5, 1, 2, 3; `confidence` 0.5, 0.8, 1; `effort` 1, 2, 3, 5, 8, 13, 21 (story points) | prioritizer, guardrails, override, scoring (M10, M11) |
| `planning.sprint_capacity_points` | 40 | prioritizer, capacity (M10, M11) |
| `rulebook.judgement-rules` | how to choose on each scale, MoSCoW, evidence rules, rationales, the recommendation; no number a setting holds; French | prioritizer (M10), assistant (M21, M22), reviewer (M28) |
| `rulebook.product-context` | Taskflow, its plans, the PO and the two squads (the capacity number lives in `planning.sprint_capacity_points` since M10), the roles and product areas of the form, quarter goals (invented defaults, the owner replaces them), constraints; French. The agents learn the product's name and its squads here only: the prompts name neither (M25, §37) | analyst (M6), prioritizer (M10), writer (M16), assistant (M21), reviewer (M28) |
| `rulebook.analysis-rules` | theme naming, the six request kinds, urgency, what makes one candidate, quotes, and the trend rule in words without its numbers (M7); French | analyst (M6), reviewer (M28) |
| `planning.roadmap_share` | 0.5: the roadmap's share of the sprint capacity, shown as a marker, never checked (M18, BRD-210) | the next sprint's capacity (§29) |
| `planning.sprint_length_days` | 14: a sprint's length in days (M19, HLD-127) | the calendar (§29) |
| `planning.reference_sprint_number` | 12: the number of a reference sprint (M19) | the calendar (§29) |
| `planning.reference_sprint_start` | « 2026-11-16 »: the first day of the reference sprint (M19); with the length, every sprint's dates and today's sprint | the calendar (§29) |
| `planning.velocity_sprints` | 3: how many ended sprints the record and the velocity cover (M19, BRD-170) | the planning view (§29) |
| `portal.refresh_seconds` | 10: how often each screen reads again | portal, through the overview (M15) |
| `portal.stale_after_runs` | 3: missed scheduler intervals before « À jour » turns « En retard » and « À décider » says so | overview (M15) |
| `portal.max_decision_cards` | 5: the most cards « À décider » shows | overview (M15) |
| `portal.workspace` | `{"product": "Taskflow", "po_name": "Alexis"}`: the names the portal greets (« Camille » until 2026-11-24; the stored value changed by hand on the server, §38) | overview (M15) |
| `agent.writer` | `claude-opus-5-5`, `low` (`medium` measured at 32 s for a first story, over BRD-302; `low` 13 to 17 s, §27), 16 000, `claude-opus-5` | writer (M16) |
| `stories.criteria_range` | `{"min": 3, "max": 6}`: acceptance criteria per story (BRD-121) | writer (M16), story guardrails (M17) |
| `stories.size_by_points` | `{"XS": 1, "S": 3, "M": 5, "L": 8, "XL": 21}`: each T-shirt size with the most points it holds, on the effort scale; put smallest first when read, since `jsonb` does not keep the order of keys (§28) | writer (M16), size (M17) |
| `stories.split_sizes` | `["L", "XL"]`: sizes whose story needs a split suggestion (BRD-123) | writer (M16), story guardrails (M17) |
| `stories.auto_draft` | `true`: the switch of the automatic drafts (BRD-126) | draft step (M17) |
| `stories.auto_per_run` | 1: the most automatic drafts per scheduler run | draft step (M17) |
| `stories.max_attempts` | 3: refused automatic drafts before an item gets no more | draft step (M17) |
| `stories.quotes_per_item` | 3: the quotes the writer is shown | write story (M17) |
| `stories.quick_instructions` | `["Découpe en deux", "Mobile seulement", "Sans dépendances"]`: the instructions the story page offers in one click for a new version (BRD-124) | story read model (M20, §31) |
| `rulebook.story-standards` | format, criteria rules, INVEST, what drives points, five reference stories with their points (invented, none from the starting backlog or the dataset), split rules, definition of ready, bug stories; no number a setting holds; French | writer (M16), reviewer (M28) |
| `agent.assistant` | `claude-opus-5-5`, `low`, 16 000, `claude-opus-5` | assistant (M21, M22) |
| `assistant.max_tool_rounds` | 8: the most requests in one turn | chat, explain (M22) |
| `assistant.message_max_chars` | 2 000: the longest message the chat takes | chat (M22) |
| `assistant.conversation_title_max_chars` | 80: the longest name the PO gives a chat | chat (M26, §36) |
| `assistant.explanation_question` | the PO's question behind « Approfondir », French: compare the item with its neighbours, what weighs for and against each, whether the evidence is thin | explain (M22) |
| `agent.reviewer` | `claude-opus-5-5`, `low`, 16 000, `claude-opus-5` (`medium` and 8 000 in the plan: the first review was cut at 8 000, thinking counted as output, §39) | reviewer (M28) |
| `review.hour_utc` | 2: the hour (UTC) from which the day's review is due | review service (M28) |
| `review.max_attempts_per_day` | 3: reviewer calls in a day, whatever their outcome, so a failing review is not paid for at every run | review service (M28) |
| `review.max_outputs_per_agent` | 5: the most outputs of one agent in a review, the most recent first | review service (M28) |
| `review.note_max_chars` | 200: a verdict's note, cut in code | review service (M28) |
| `review.flag_below` | 4: a verdict scored below it is shown under its agent on the card | overview (M28) |

Each module adds the keys it consumes, with their defaults, in the module that introduces them. Since 2026-11-24 the rulebooks say « le PO » where they named Camille (§38).

## 14. Sources (`backend/sources/`, M3)

`source_item.py` is the contract between a source and flow A. Gmail, Jira, the `SourceConnector` protocol and the channels on and off: §35 (M24).

- `SourceItem` (frozen): `source`, `source_ref`, `received_at` (timezone-aware, validated), `written_at` (the date its author wrote it, when the source carries one; timezone-aware, validated, M7), `link`, `plan`, `role`, `area`, `nps_score`, and `author`, `email`, `text` excluded from `repr` and `str`, so a log line or an exception never shows identity or content.
- `FetchResult(items, next_cursor)`.
- `SourceError(source, status, message)`: HTTP status or `None` for a network failure, the source's own error message (300 characters at most, §37), never a record. The scheduler's next run is the retry.
- `SOURCE_TIMEOUT_SECONDS` (30, M25): one request to a channel, the one timeout of the three sources.

### Airtable (`airtable.py`)

- `AirtableSource(token, base_id, table_id, client=None)`: records endpoint `/v0/{base}/{table}`, record link `https://airtable.com/{base}/{table}/{record}`, Bearer header on every request; the `httpx.Client` is injectable, the offline tests use `MockTransport`. Timeout `SOURCE_TIMEOUT_SECONDS`.
- `fetch_since(cursor)`: `pageSize=100`, sort `created_time` ascending, filter `NOT(IS_BEFORE({created_time}, 'cursor'))` when a cursor is given; follows `offset` until absent; `next_cursor` is the last record's `createdTime`, else the input cursor. The boundary is inclusive by design: the record at the cursor comes back once more and ingest drops it on `(source, source_ref)`. Strict `IS_AFTER` would skip records created in the same millisecond (the five samples share one `createdTime`).
- `fetch_by_refs(refs)`: `OR(RECORD_ID() = '...')` in chunks of 50; no request for an empty list.
- Mapping: record `id` → `source_ref`; record `createdTime` → `received_at`; field `written_on` (an optional date, not on the form, filled by the demo dataset; M7) → `written_at` at midnight UTC; fields `author_name`, `email`, `plan`, `role`, `area`, `nps_score`, `comment` → `author`, `email`, `plan`, `role`, `area`, `nps_score`, `text`. The field names are module constants: the source contract that `scripts/airtable_bootstrap.py` creates.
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
4. For each remaining item, oldest first: find or create the `customer`, add the `feedback` (status `ingested`; `written_at` is the item's `written_at`, else its `received_at`, M7).
5. Write the cursor if it moved, commit, log one line with the counts.

`IngestResult(fetched, stored, already_known, skipped_blank, busy)`; `fetched` is the sum of the next three. Rows and cursor share one transaction; the unique `(source, source_ref)` is the backstop.

Customer fields: `tier` = `plan`, `segment` = `role`, both as given by the source; a non-empty value in a newer item replaces the stored one. `first_seen_at` and `last_seen_at` come from `written_at` (M7). Since M12 « analyse now » ingests too, so the service holds the ingest lock (§22, `7_410_004`) and returns `IngestResult(..., busy=True)` with zero counts when another ingest holds it. The scheduler (§19) calls it inside its unit of work, with the connector from `connectors_from(config)`.

### Queries (`backend/repository/ingest_queries.py`)

`read_cursor`, `write_cursor`, `stored_source_refs`, `find_customer`.

## 16. Agent runtime (M5)

### Settings (`backend/agents/runtime.py`)

- `AgentSettings` (frozen, validated): `agent`, `model`, `effort` (`Effort`: `low` `medium` `high` `xhigh` `max`), `max_tokens` (positive), `fallback_model`, `prices` (the price table). A model or fallback model without a price is refused.
- `load_agent_settings(session, agent)` reads `agent.<agent>` and `model_prices` (§13). The caller commits after it: no transaction stays open during the call.
- `create_claude_client(config)` builds one `anthropic.Anthropic` per process with the key from `Config`. The SDK's defaults apply: 2 retries with backoff on 408, 409, 429, 5xx and connection errors, 10-minute timeout.

### Call (`call_agent`)

`call_agent(client, settings, system_blocks, user_content, output_schema) -> AgentResult[T]`, where `AgentResult` is `output` (the typed answer, `None` unless the outcome is `ok`) and `ai_call` (an `AiCall` row, not added to any session).

The request, through `client.beta.messages.create`:

| Field | Value |
| --- | --- |
| `model`, `max_tokens` | from the settings |
| `system` | one text block per system block, most stable first; `cache_control` ephemeral (5 minutes) on the last only |
| `messages` | one user message, `user_content` |
| `output_config` | `effort` from the settings; `format` = `{"type": "json_schema", "schema": anthropic.transform_schema(output_schema)}`, the schema `messages.parse` would send |
| `fallbacks`, `betas` | `[{"model": fallback_model}]`, `server-side-fallback-2026-07-01` (HLD-120) |
| `thinking` | not sent: Opus 5.5 always thinks adaptively; effort is the control |

`create` rather than `parse`: `parse` raises on a truncated or invalid answer and loses the token counts of a billed call. The runtime validates the answer itself with `output_schema.model_validate_json`, on the text after the last `fallback` block (text before it came from the declined attempt).

| Response | `outcome` | `error` |
| --- | --- | --- |
| stop reason `refusal` | `refusal` | none |
| stop reason `max_tokens` | `invalid_output` | the limit |
| answer fails the schema | `invalid_output` | « invalid answer: n error(s), first <type> at <field> » (`describe_validation_error`, §37); never the answer |
| `anthropic.APIError` | `error` | class, HTTP status, API error type, request id, API message; 300 characters at most (`ERROR_MAX_CHARS`, §37) |
| otherwise | `ok` | none |

The first two rows are `price_message`'s (below) since M25, so every agent's answered request takes its outcome there, the assistant's included; `call_agent` adds the schema check.

The row: `agent`, `model` (the model that answered: the fallback model after a refusal), `effort`, the four token counts, `cost_usd`, `latency_ms` (wall clock, retries included), `outcome`, `error`. Left to the calling service: `output` (what it keeps after its guardrails, never the raw answer) and `scheduler_run_id`. An `error` row has zero tokens and zero cost.

Shared with the assistant (M21, §32), one implementation each: `request_fields(settings, system_blocks)` (every field above but `messages` and `format`), `price_message(settings, message) -> AiCall` (the model that answered, the four token counts, the cost and, since M25, the outcome of a refused or cut answer), `failed_call(settings, error) -> AiCall` (the `error` row), `answer_text(message)` (the text after the last `fallback` block), `elapsed_ms(started)` (M25: milliseconds since a `time.monotonic()` reading, the one latency of the runtime, the assistant and the chat) and `log_call(row)` (the log line). `call_agent` is built on them.

Cost: each attempt in `usage.iterations` (one on an ordinary answer, two after a fallback) is priced at the model that ran it; the API may leave an attempt's model out, then a `message` attempt ran on `model` and a `fallback_message` attempt on `fallback_model`. Without iterations, the top-level usage at `response.model`. Tokens are the sum over the attempts.

One log line per call, `claude call`, INFO when ok, WARNING otherwise: agent, model, effort, outcome, the four token counts, cost, latency, error. Never the prompt or the answer.

### Cost (`backend/domain/cost.py`)

`ModelPrice(input, output, cache_read, cache_write)` in USD per million tokens; `TokenUsage(input_tokens, output_tokens, cache_read_tokens, cache_write_tokens)`, addable; `cost_usd(usage, price)` returns a `Decimal` rounded half up to six places, the scale of `ai_call.cost_usd`. Thinking is billed as output and already counted there by the API.

## 17. Analyst agent (`backend/agents/analyst/`, M6)

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. The analyst decides nothing and writes nothing; guardrails, merge, trends and storage are the analyse service's (M7). Since M25 the prompt names neither the product nor a persona: « the PO » (§37).

### Input (`agent.py`)

- `AnalystItem` (frozen): `feedback_id`, `channel`, `written_at` (M7), `plan`, `role`, `area`, `nps_score`, and `text`, hidden from `repr`. It has no author or email field: the analyst never sees them (HLD-113). The analyse service builds it from the `feedback` row and the item re-read from the source.
- `analyse_batch(client, settings, rulebooks, vocabulary, feature_titles, items) -> AnalystRun`. It refuses an empty batch before any request and gives the items refs `F01`, `F02`, … in order. It calls `call_agent` (LLD-016) with `AnalysisReport` and returns `AnalystRun(result, feedback_ids)`: the runtime's `AgentResult` and the ref-to-feedback-id map.
- System blocks, most stable first: the prompt, `rulebook.product-context`, `rulebook.analysis-rules` (`ANALYST_RULEBOOKS`); the runtime marks the last for caching.
- User content: one JSON object, `ensure_ascii=False`. It has `theme_vocabulary` (name and description), `existing_features` (titles) and `feedbacks`; each feedback holds `ref`, `channel`, `written_on` (ISO date, M7), `plan`, `role`, `area`, `nps_score` and `text`. JSON keeps the structure whatever a customer writes; the prompt treats feedback texts as data, never as instructions.

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `AnalysisReport` | `analyses`, `themes` (every theme named in the answer), `candidates`, `highlights` |
| `FeedbackAnalysis` | `ref`, `summary`, `sentiment` (`negative` `neutral` `positive`), `urgency` (`low` `medium` `high`), `language` (ISO 639-1), `themes` (names), `requests` |
| `Request` | `kind` (`feature` `improvement` `bug` `question` `praise` `other`), `title`, `quote` (verbatim) |
| `ThemeDefinition` | `name`, `description` |
| `Candidate` | `kind` (`feature` or `bug`; improvements become features, questions, praise and other never candidates), `title`, `description`, `theme`, `evidence` (M7, replacing `refs`), `same_as_existing` (an existing title or null, always present) |
| `Evidence` | `ref`, `quote` (verbatim, from that feedback) |

Text fields are French, enumerations English. The prompt asks for no name of a person or of a customer's company in summaries, titles, descriptions and highlights (M7); quotes stay verbatim and the scrub handles them. Only closed lists are constrained; quote length and the number of highlights are M7 guardrails, since the API ignores string and list limits.

### Defaults

`agent.analyst` and the two rulebooks (LLD-013). Measured on the five Airtable records (effort `medium`): about 430 output tokens per feedback, thinking included, and 0.013 USD per feedback on a first call that writes the cache. Hence `analysis.batch_size` 30.

## 18. Analyse (M7)

The guarded path from an analyst answer to stored product data: four pure domain modules, one service, its queries.

### Text comparison (`backend/domain/text.py`)

- `comparable(value)`: NFKC, apostrophes `’ ‘ ʼ` → `'`, spaces collapsed, case folded. A quote is verbatim when its comparable form is inside the feedback's.
- `normalise_title(value)`: `comparable` without accents. Two theme names or feature titles are equal when their normalised forms are.

### Scrub (`backend/domain/scrub.py`)

- `Identity(author, email)`: both hidden from `repr`. It is built from the re-read source item and lives in memory only.
- `Scrubber(identities, free_mail_domains).scrub(text) -> (text, replacements)`, built once per batch from every author of the batch. It applies, in order:

  | What | Replaced by | Rule |
  | --- | --- | --- |
  | email address | `[e-mail]` | `local@domain.tld` |
  | phone number | `[téléphone]` | 9 to 15 digits, optional `+`, spaces, dots or dashes between digits; prices, counts and dates have fewer digits |
  | company of an author's email domain | `[entreprise]` | the label before the top-level domain (`acme-studio` in `lea@mail.acme-studio.fr`), 3 characters or more, not a free mail domain; whole word, any case, parts joined or not |
  | an author's name | `[nom]` | each word of 2 characters or more; whole word where it is capitalised (the rest ignores case), so « petit » and particles such as « de » are left alone |

- Companies go before names: a surname that is also the company name would hide the company.
- Limits, stated in the TEST_BOOK: a third person's name is not recognised (BRD-705, RMP-205), accents must match, and a two-part suffix such as `co.uk` names no company.

### Guardrails (`backend/domain/guardrails.py`)

`guard_report(report, texts, scrubber, feature_titles, limits) -> GuardedReport(report, missing_refs, corrections)`. `texts` maps each ref of the batch to its feedback's text; `limits` is `GuardrailLimits(quote_max_chars, max_highlights)`.

| Rule | Correction counted |
| --- | --- |
| an analysis whose ref is not in the batch is dropped | `unknown_ref` |
| a second analysis of one ref is dropped; the first stays | `repeated_analysis` |
| a ref of the batch without analysis is returned in `missing_refs` | (the service counts the attempt) |
| a quote (request or evidence) is trimmed of wrapping marks, then kept only when verbatim in its own feedback, else empty | `quote_not_verbatim` |
| a quote over `quote_max_chars` is cut at a word, with `…` | `quote_cut` |
| a language that is not two letters becomes empty | `language_dropped` |
| evidence whose ref is unknown, not analysed in this answer, or given twice is dropped | `evidence_dropped` |
| a candidate left without a title or evidence is dropped | `candidate_dropped` |
| `same_as_existing` that is not exactly an existing title becomes null | `same_as_existing_unknown` |
| a bracket in a highlight that only cites refs of the batch, « (F03, F06) », is removed (M15; the prompt also asks for none) | `ref_removed` |
| blank highlights are dropped, then at most `max_highlights` kept | `highlights_dropped` (those over the limit; a blank one is not counted) |
| every text the analyst wrote (summaries, titles, quotes, theme names and descriptions, candidate descriptions, highlights) goes through the scrubber | `identity_scrubbed` (replacements) |

Enumerations need no check: the schema enforces them. An empty value is stored as null.

### Merge (`backend/domain/merge.py`)

`plan_merge(report, known_theme_keys, known_features) -> MergePlan`, pure. `KnownFeature(id, title, kind)` describes an open customer request (M18: never a roadmap item, never a closed one).

- `theme_keys_by_ref`: each analysis's theme names, normalised, each once, blanks left out.
- `new_themes`: the used names, from analyses and candidates, whose key is not known; each spelled and described as in the answer's `themes`, else as first used with no description.
- A candidate joins, in order: the feature whose title is exactly `same_as_existing` (that feature keeps its kind); else a known feature of the same kind with the same normalised title; else a new feature (`NewFeature(kind, title, description, theme_key, quotes)`), shared by every candidate of the answer with the same kind and normalised title.
- `evidence_for_existing` (feature id → ref → quote) and `NewFeature.quotes`: one entry per ref, the first quote given.

### Trends (`backend/domain/trends.py`)

- `TrendRule(window_weeks, min_change)`, both positive.
- `week_label(day)` gives `2026-W47` (ISO). `counts_by_week(days)` is sorted and leaves weeks without feedback out.
- `theme_trend(days, today, rule)`: the window starts on the Monday `window_weeks - 1` weeks before the current week's Monday, and the previous window covers the `window_weeks` weeks before it. It returns `new` when the first day falls in the window, `rising` or `declining` when the two windows differ by at least `min_change`, and `stable` otherwise or with no day.

### Service (`backend/services/analyse.py`)

`analyse_pending(session, client, connectors, scheduler_run_id=None) -> AnalyseResult`. It takes the analysis lock on its own connection and returns `busy` when the lock is taken. With the lock:

1. Read `AnalysisSettings` (batch size, attempts, free mail domains, `GuardrailLimits`, `TrendRule` from `read_trend_rule`, §13). Choose the batch: the oldest `ingested` feedback with an attempt, alone; else up to `analysis.batch_size` of the oldest `ingested` ones by `written_at`, then `ingested_at`, then `id`. Only sources that have a connector count. Commit, then `fetch_by_refs` per source (`_readable_batch`, M24): a source raising `SourceError` is set aside and the batch chosen again without it (§35). A record absent from its source, or with a blank text, is gone. An empty batch returns.
2. Read the analyst's settings and rulebooks, every theme (name, description, id by normalised name) and the open features; snapshot what is needed; commit.
3. (Before M24, the re-read came here; it now comes with the batch, step 1.)
4. Every record gone: mark the feedbacks `failed`, commit, return. Otherwise build the `AnalystItem`s (row: id, channel, `written_at`; source: plan, role, area, NPS, text) and call `analyse_batch`.
5. On a typed answer, run `guard_report`, with a `Scrubber` built from the authors and emails of the re-read items, and log the corrections by rule when there are any. Set the row's `scheduler_run_id` and its `output` (the guarded report as JSON, highlights included; null otherwise). Add the row, mark the gone feedbacks `failed`, commit.
6. Depending on the outcome:
   - `error`: return.
   - No guarded answer (refusal, cut, schema): one attempt for each feedback sent, `failed` at the limit; commit.
   - A guarded answer: `plan_merge`, then create the new themes. Store each analysis (`analysis` without `ref`, `language`, status `analysed`, `analysed_at`). Lock every feature in id order (§22), then raise each existing feature's `evidence_count`, `evidence_changed_at` and `updated_at`, and reset its `prioritization_attempts` (new evidence is worth estimating again, M11); create the new features (status `candidate`, `evidence_count`, `evidence_changed_at`, `theme_id` when the theme is known). Flush, then add the `feedback_theme` and `feature_feedback` rows (an empty quote stored as null). Count an attempt for each missing ref. Recompute `counts_by_week` and `trend` for every theme from `written_dates_by_theme`, the day of the run in UTC; commit.

`AnalyseResult(busy, unreachable_channels, batch, analysed, missing, failed, new_features, evidence_added, corrections, outcome, cost_usd)`: counts of feedbacks unless named otherwise; `unreachable_channels` counts the channels set aside (M24, §35). `outcome` is null when no call was made. One log line, `analyse done`, carries these fields and never content. M8 stores the counts in `scheduler_run.counts`.

No transaction is open during the source reads or the Claude call. The `ai_call` row is committed before the merge, so it survives a merge that fails.

### Queries (`backend/repository/analyse_queries.py`)

- The analysis lock is `analysis_lock(engine)` in `repository/locks.py` since M11 (§22). The service gets the engine from `session.get_bind().engine`, which also works in the tests, where the session is bound to a connection.
- `oldest_ingested(session, sources, limit, *, retries_only)`, `all_themes`, `open_features` (M18: open customer requests only, origin `feedback`, status not closed; oldest first), `written_dates_by_theme` (theme id → the UTC days its feedbacks were written).

## 19. Scheduler loop (`backend/scheduler/loop.py`, M8)

- `run_loop(engine, config, stop)` builds the steps (`build_steps`: one Claude client and the connectors for the life of the process) and calls `run_until_stopped` with `session_scope` as the unit of work.
- `run_until_stopped(open_session, steps, interval_seconds, stop)`:
  1. closes the runs a kill left `running` (`close_interrupted_runs`: status `failed`, error « interrupted »);
  2. loads the starting backlog (§20);
  3. logs `scheduler started` (interval, runs closed, items inserted, `null` when the analysis lock was taken);
  4. runs `run_once` every `interval_seconds`, counted from the start of a run, until `stop` is set;
  5. logs `scheduler stopped`.

  A stop is honoured between runs.
- Steps, in order: `ingest.<source>` for each connector, `analyse` (one batch, §18), `prioritise` (one batch, §22), `draft_stories` (M17, §28), `review` (M28, §39: last, it skips itself on most runs). A step takes `(session, run_id)` and returns its result dataclass.
- `run_once(open_session, steps)`:
  1. opens the `scheduler_run` row (`start_run`);
  2. runs each step in its own unit of work;
  3. closes the row (`finish_run`): `failed` when a step raised, else `ok`.

  `counts` holds the whole-number fields of each result as `<step>.<field>`, flags as 0 or 1 (`ingest.airtable.stored`, `analyse.analysed`, `prioritise.estimated`, `review.reviewed`). `errors` holds one line per failed step (§11). It never raises.
- Queries (`backend/repository/scheduler_queries.py`): `start_run`, `finish_run`, `close_interrupted_runs`.
- The unit of work is passed in as a factory (`OpenSession`, §5), so the tests run the loop on their rolled-back session.

## 20. Starting backlog (`backend/services/backlog.py`, M9)

- `read_starting_backlog(path)` validates `backend/defaults/starting_backlog.json` as `StartingItem(title, description, effort, sprint_offset)` (whitespace stripped, title not blank, `effort` a positive whole number or null, `sprint_offset` 0, 1, … or null; extra fields refused): 13 roadmap features in French, written for Taskflow (BRD-404), no bug, each with the PO's points (M18); M19: SSO SAML and Champs personnalisés in the current sprint (offset 0, 16 points), Intégration Slack and Tâches récurrentes in the next (offset 1, 13 points), the nine others unplanned. The offset is resolved at load, so the demo data never goes stale.
- `load_starting_backlog(session, items) -> int | None`, under the analysis lock, which the merge shares:
  - it inserts each item whose normalised title (`normalise_title`) no feature of kind `feature` has, whatever that feature's status;
  - an inserted item is a `feature` of origin `roadmap`, status `selected` (retenu), its target sprint the current one plus its offset (M19), no theme, no evidence, and `rice` = `roadmap_points(effort, scales)` (§25): the PO's points as a locked effort with no agent value, checked on `scoring.scales`; without points, `rice` is null;
  - it commits and returns the count; when the lock is taken it does nothing and returns `None`.

  So a second load inserts nothing, and an item the PO discarded or delivered never returns. The scheduler calls it at start (§19).
- `add_roadmap_item(session, item) -> Feature` (M15, M18, M19): `BacklogItem(title, description, effort, target_sprint)` from the PO; a sprint that has ended or points off the effort scale raise `InvalidEditError` before any lock; it locks the features, refuses a feature with the same normalised title with `DuplicateItemError`, inserts as above, commits. Never estimated (HLD-125).

## 21. Prioritizer agent (`backend/agents/prioritizer/`, M10)

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. The prioritizer estimates and explains; it never scores, ranks or writes.

### Input (`agent.py`)

- `PrioritizerItem` (frozen), built by the prioritise service, an open customer request (M18: the roadmap fields are gone, HLD-125): `feature_id`, `kind`, `title`, `description`, `status`, `theme`, `theme_trend`, `evidence`, `locked` (input → the PO's value) and `moscow_locked` (the PO's label, or null).
- `EvidenceSummary` (`backend/domain/evidence.py` since M17, shared with the writer, §28): `feedbacks`, `customers`, `by_role`, `by_plan`, `by_urgency`, `by_sentiment` (counts, `unknown` for a missing value) and `quotes` (scrubbed, the first `prioritization.quotes_per_item`). No identity reaches the prioritizer.
- `BacklogLine`, an open customer request in short: `title`, `kind`, `status`, `customers` (distinct), `moscow`, `moscow_locked` (bool), `effort`, `score`, `rank`, `sprint` (`current`, `next`, `later` or null, §30).
- `estimate_batch(client, settings, rulebooks, scales, next_sprint_free_points, backlog, items) -> PrioritizerRun(result, feature_ids)`; `next_sprint_free_points` is what the next sprint still holds once the PO's plan is counted (M19, `free_points`, §29). It refuses an empty batch before any request and gives the items refs `P01`, `P02`, … in order.
- System blocks: the prompt, `rulebook.product-context`, `rulebook.judgement-rules` (`PRIORITIZER_RULEBOOKS`), cached on the last.
- User content: one JSON object with `scales`, `next_sprint_free_points` (M19), `backlog` (every open customer request) and `items` (ref, kind, title, description, status, theme, theme trend, evidence, locked, `moscow_locked`). No roadmap field and no roadmap item (M18). The prompt and `rulebook.judgement-rules` say the PO plans every sprint; the recommendation proposes customer requests for the next sprint (M19) and the cards are the next sprint's suggestions and arbitrages (§30).

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `PrioritizationReport` | `estimates`, `recommendation`, `trade_offs` (a list of `TradeOff`, the next sprint's cards, §30) |
| `TradeOff` | `gains` (exact title, from `backlog`), `waits` (exact title, null for a suggestion), `summary` (why, with figures, French) |
| `ItemEstimate` | `ref`, `reach`, `impact`, `confidence`, `effort` (each an `InputEstimate`), `moscow` (`must` `should` `could` `wont`), `moscow_rationale`, `risks`, `dependencies` (backlog titles) |
| `InputEstimate` | `value`, `rationale` |

Only MoSCoW is a closed list; scales, reasons, dependencies and the cards are checked in code (§22, §30). M15 added to the prompt the roadmap fields, the reserved points and the trade-offs with their changes, never on a locked label, and a paragraph to `rulebook.judgement-rules` (« Le plan et les retours clients »). M18 takes the roadmap out (HLD-125): the prompt says every item is a customer request and the roadmap is Camille's; the recommendation stays within `feedback_capacity_points`; trade-offs are between customer requests; in `rulebook.judgement-rules` the plan paragraph goes, the Must line reads « tenir dans la capacité laissée par la roadmap engagée », and the confidence rule for a backlog item without feedback goes. M19: the budget is `next_sprint_free_points`; the prompt and the rulebook say Camille plans every sprint herself, the Must line reads « tenir dans ce que le prochain sprint peut encore prendre », and the recommendation proposes customer requests for the next sprint, Camille deciding. 2026-11-23 (§30): the trade-offs become the next sprint's cards; the prompt says « the PO », not the persona's name; in `rulebook.judgement-rules` should reads « important et bien étayé, mais pas indispensable ce trimestre » and the Must line gives way to « Le libellé MoSCoW vaut pour le trimestre ; le prochain sprint ne le change pas : il prend les demandes dans l'ordre du classement » (the stored copy updated on the server, as it still equalled the old default). M25: the prompt names neither the product nor « the two squads » (§37); 2026-11-24: `rulebook.judgement-rules` says « le PO » where it named Camille (§38). Measured after M15 on the fresh backlog, effort `medium`: two batches (10 and 6) all estimated, 0 refused, 0 corrections, 0.164571 and 0.114506 USD, three trade-offs each. Measured on the real backlog, effort `medium`: about 570 output tokens per item, 0.015 USD per item on a first call that writes the cache.

## 22. Scoring, prioritise and override (M11)

### Scoring (`backend/domain/scoring.py`)

- `RiceScales(reach_max, impact, confidence, effort)`, the setting `scoring.scales`. `is_on_scale(scales, input, value)`: reach is a whole number from 0 to `reach_max`; the others must be one of their listed values.
- `rice_score(values)`: reach × impact × confidence ÷ effort, two decimals. `rice_values(rice)`: the four values of a stored `feature.rice`, or `None` when one is missing. `stored_value(value)`: whole numbers stored as integers.
- `rank(entries)`: by MoSCoW class first (`moscow_class`: the position in `MOSCOW_RANK_ORDER`, Must, Should, Could, Won't, an unlabelled item last; 2026-11-20, HLD-126), then the highest score; ties go to more distinct customers, then more feedbacks, then the older (`RankingEntry(id, moscow, score, customers, feedbacks, created_at)`).
- The sprints (calendar, lines, capacity, delivered points, velocity): `backend/domain/sprints.py`, §29 (M19; M18's next-sprint functions moved there and changed).
- `position_backlog(items) -> {id: BacklogPosition(score, rank)}` (M15): `BacklogFacts(id, rice, moscow, ranked, customers, feedbacks, created_at)` in, the score of every item with four inputs and the rank of those with `ranked` out (M18: an open customer request; a roadmap item, which has only its points, and a closed item are never ranked). The one ranking used by the re-rank and the simulation.
- The settings keys live here (`SCALES_SETTING`, `CAPACITY_SETTING`, `ROADMAP_SHARE_SETTING`), read by the services and the read models; `read_scales` is in `repository/settings.py` since M15.

### Estimate guardrails (`backend/domain/estimate_guardrails.py`)

`guard_estimates(report, titles, locked, scales, requests, next_sprint_free_points) -> GuardedEstimates(accepted, refused, recommendation, trade_offs, corrections)`; `requests` maps each open customer request's title to `BacklogRequest(feature_id, sprint, effort)`; `trade_offs` are `GuardedTradeOff(gains, waits, summary)`, each side a `GuardedRequest(feature_id, title)` (§30).

| Rule | Correction counted |
| --- | --- |
| an estimate whose ref is not in the batch is dropped | `unknown_ref` |
| a second estimate of one ref is dropped; the first stays | `repeated_estimate` |
| a ref of the batch without an accepted estimate is returned in `refused` | (the service counts the attempt) |
| a locked input takes the PO's value, whatever the answer | none |
| an unlocked value off its scale refuses the whole item | `off_scale` |
| an unlocked value, or the MoSCoW label, without a rationale refuses the whole item | `blank_rationale` |
| dependencies keep only backlog titles other than the item's own, once each | `dependency_dropped` |
| blank risks are dropped | none |
| a card that breaks the rules of §30 (its requests, the plan, the capacity, a blank summary) is dropped | `trade_off_dropped` |

### Ranking (`backend/services/ranking.py`)

- `rerank_backlog(session)`: inside the caller's transaction, it locks every feature and positions them with `position_backlog` over `backlog_facts` (the counts of `evidence_counts`). Closed items keep their score but lose their rank; roadmap items have none (M18). When a rank changes, the old one goes to `previous_rank` and the time to `rank_changed_at` (M15).

### Prioritise (`backend/services/prioritise.py`)

`prioritise_pending(session, client, scheduler_run_id=None) -> PrioritiseResult`. It runs under the prioritisation lock and returns `busy` when that lock is taken.

1. Read `PrioritisationSettings` (batch size, attempts, quotes per item, scales, capacity). Choose the batch: an item with a refused estimate, alone; else up to `prioritization.batch_size` open customer requests (M18: origin `feedback`, not closed), under the attempt limit, never estimated or with `evidence_changed_at` after `prioritised_at`, oldest first (`features_to_estimate`). An empty batch commits and returns.
2. Build the items (evidence from `evidence_rows`, theme and trend, locked values), the backlog lines (open customer requests only) and the next sprint's free points (`free_points` over the stored lines of the next sprint, §29, M19); read `agent.prioritizer` and the two rulebooks; note `read_at`; commit.
3. `estimate_batch`.
4. On a typed answer, run `guard_estimates` and log the corrections. The row's `output` holds the accepted estimates, the refused refs, the recommendation and the cards (`gains`, `waits` or null, each `{feature_id, title}`, and `summary`, §30); write the row and commit.
5. Depending on the outcome:
   - `error`: return.
   - No typed answer: one attempt for every item; commit.
   - Otherwise, `lock_features`, then store each accepted estimate:
     - `rice`, with every input the PO locked kept as stored, even one locked during the call;
     - `moscow_by_agent`, and `moscow` unless the PO locked it (M15); `moscow_rationale`, `risks`, `dependencies`;
     - `prioritised_at = read_at`, attempts reset.

     Count one attempt for each refused item, `rerank_backlog`, commit.

`PrioritiseResult(busy, batch, estimated, refused, failed, corrections, outcome, cost_usd)`. One log line, `prioritise done`. Evidence that arrives during the call is newer than `read_at`, so its item comes back at the next run.

### The PO's edits (`backend/services/override.py`)

- `save_backlog_edits(session, edits)` (M15): checks one edit per item, reads the scales and the current sprint, locks every feature, applies each `FeatureEdit` to `editable(feature)` with `apply_edit` (§25), and only when every edit passed writes the states back (`rice`, `moscow`, `moscow_locked`, `status`, `target_sprint`, `actual_points`, M19), re-ranks and commits. A refused edit raises before any write.
- `override_input(session, feature_id, input, value)` and `set_status(session, feature_id, status)`: a one-edit set each, after the input name is checked; a roadmap item takes `effort` only (§25).
- None calls Claude, and none waits for a call, since no lock is held during one.

### Locks (`backend/repository/locks.py`, `feature_queries.py`)

- `try_advisory_lock(engine, id)` runs a session-level `pg_try_advisory_lock` on a connection of its own, commits, yields whether it was taken, and unlocks on that connection at exit. The locks:

  | Lock | Id | Used by |
  | --- | --- | --- |
  | `analysis_lock` | `7_410_002` | analyse, the starting backlog |
  | `prioritisation_lock` | `7_410_003` | prioritise |
  | `ingest_lock` | `7_410_004` | ingest |

  `7_410_001` is `prepare_database`, which waits for its lock (§5).
- `lock_features(session)` reads every feature `for update`, in id order, with `populate_existing`. Every writer of features (merge, prioritise, ranking, override, `add_roadmap_item`, write story) calls it first, in a short transaction, so two writers wait for each other instead of deadlocking, and a value set meanwhile is read fresh; explain (M22) locks only its item's row (`feature_or_raise(..., lock=True)`), and the starting backlog relies on the analysis lock.
- `features_to_estimate`, `evidence_rows` (feature, customer, segment, tier, urgency, sentiment, quote), `evidence_counts` (distinct customers and feedbacks per feature), `all_features`; M25: `feature_or_raise(session, feature_id, *, lock=False)`, the one item a story, a validation or an explanation is about, locked for update and read fresh with `lock`, else `FeatureNotFoundError` (§37); M15: `editable(feature) -> EditableFeature` and `backlog_facts(feature, counts, state=None) -> BacklogFacts`, shared by the save, the re-rank and the simulation; M18: `sprint_candidate(feature_id, state, rank) -> SprintCandidate` (§29). `features_to_estimate` keeps open customer requests only.

## 23. API (`backend/api/`, M12)

FastAPI, served by uvicorn (`python -m backend.api`, `API_HOST:API_PORT`, `log_config=None`, so access lines go through the JSON handler with no body). `create_app(config)` builds `ProcessResources` once: the engine, the Claude client, the connectors, the pseudonym secret and the scheduler interval (M15: the top bar's next run, and the assistant's `ToolContext`). The database is prepared at start (lifespan), and each service refusal is registered with its status (`REFUSALS`, M25, §37). Each request gets one unit of work (`dependencies.session`). Routes hold no logic, no SQL and no error conversion: reads return the read models (`backend/repository/read_models.py`), commands call the services, and a read model's `None` is raised as the service's own error (`FeatureNotFoundError`, `ConversationNotFoundError`).

| Route | Answer |
| --- | --- |
| `GET /health` | `HealthView`: `database`, the last run's start, status and age in seconds; `503` when the database does not answer |
| `GET /feedbacks?status&source&since&theme&limit` | `FeedbackView` list, latest written first: references, segment, tier, summary, sentiment, urgency, requests, themes; a `failed` one has no analysis; `theme` (M15) keeps a theme's feedbacks |
| `GET /themes` | `ThemeView` list, most discussed first: counts per week, trend, feedbacks, segments; M15: `weekly_counts` over `recent_weeks` (the two trend windows) and their sum, the items not closed under the theme, how many are bugs, `created_at` |
| `GET /features` | `FeatureView` list: ranked items, then unranked ones (the roadmap among them), then closed ones (M18); each input with value, rationale, lock and the agent's value; MoSCoW, its lock, the agent's label and its rationale; origin, target sprint and actual points (M19); rank, previous rank and time of the move; risks, dependencies, evidence and customers, theme and trend, attempts; the latest story version (M17) |
| `GET /features/{id}` | `FeatureDetail`, "Pourquoi ?" level a (BRD-114): the item, its description, evidence by segment and by plan, each quote with segment, plan, source, link and the customer label (the first 4 characters of the pseudonymous key, M15), the theme's counts per week, the two neighbours in the ranking; `404`; M22: `explanation` and `explained_at`, the latest deeper « Pourquoi ? » (§33) |
| `GET /overview?since` | `OverviewView` (M15, §24); M28: `agent_review`, the last nightly review (§39) |
| `GET /backlog?since` | `BacklogView` (M15, §25) with the sprints (M19, §29); moves counted from `since`, else Monday |
| `POST /backlog/simulation` `[FeatureEdit]` | `BacklogView` with the edits applied in memory, nothing written; `422`, `404` |
| `GET /runs?limit` | `RunView` list: the run, its counts, errors and the cost of its Claude calls |
| `GET /costs?recent` | `CostsView`: total, per agent (calls, cost, tokens, average latency), the latest calls without content (BRD-150) |
| `GET /settings` | `SettingView` list: every key with version and time; no secret lives in the table in this part |
| `POST /features/{id}/override` `{input, value}` | the item as `FeatureDetail` after the lock and the re-rank; `422`, `404` |
| `POST /features/{id}/status` `{status}` | the item as `FeatureDetail`; `404` |
| `POST /backlog/edits?since` `[FeatureEdit]` | the set saved together (§22), then the `BacklogView`; `422`, `404` |
| `POST /features` `BacklogItem` | a roadmap feature added with the PO's optional points and sprint (§20, M18, M19), as `FeatureDetail`, `201`; `409` when a feature has its title, `422` for a blank title, points off the effort scale, a sprint that has ended, or an unknown field |
| `GET /features/{id}/stories` | `FeatureStoriesView` (M20, §31): `versions`, the `StoryView` list, latest first, each with its `readiness`, and `quick_instructions`; `404` (a bare `StoryView` list in M17, §28) |
| `POST /features/{id}/stories` `{instruction?}` | `StoryAnswer` (M17, §28): the outcome, the rules broken, the version stored with its size and Markdown, cost and latency; a refused story is an answer, not an error; `404` unknown, `422` closed |
| `POST` and `DELETE /features/{id}/stories/{version}/validation` | the version's `StoryView` with the PO's decision recorded or withdrawn (M20, §31); `404` « no such feature » for an unknown item (since M25, §37), « no such story version » for an unknown version; `422` closed |
| `POST /commands/analyse-now` | ingest from every source, then one analysis batch: `AnalyseNowAnswer` (M27, §38), `{ingest: {source: IngestResult or ChannelError}, analyse: AnalyseResult}`; a channel that fails answers `{"error": "<source>: <status>: <message>"}` under its name and the others go on (M24); `409` when an analysis runs |
| `POST /commands/prioritise-now` | one prioritise batch: `PrioritiseResult`, declared as the route's answer (M27, §38); `409` when a prioritisation runs |
| `POST /chat` `{conversation_id?, message, screen: {name, feature_id?}}` | the turn as server-sent events (M22, §33): `tool_call`, `tool_result`, `text_delta`, then `done` or `error`; `404` unknown conversation, `422` empty or too long message, before the stream |
| `POST /features/{id}/explanation` | « Approfondir »: the explanation as server-sent events, then kept on the item (M22, §33); `404` |
| `GET /conversations/{id}` | `ConversationView` (M22, §33): the turns as the PO saw them, never Claude's blocks; `404` |
| `GET /conversations` | `ConversationSummary[]` (M26, §36): the chats with a turn, the latest activity first; `limit` as the other lists |
| `PATCH /conversations/{id}` | `{title}` (M26, §36): renames a chat, empty clears it; `204`, `404`, `422` |

`GET /feedbacks`, `/runs` and `/conversations` take `limit`, `GET /costs` takes `recent` (default 100, at most 500: `PAGE_DEFAULT`, `PAGE_MAX`, in `repository/read_models.py` since M25, beside the list reads they bound, shared with the assistant's tools); `/themes`, `/features` and `/settings` answer whole. `GET /summary` and its `SummaryView` are gone (M25, §37): the overview and the backlog carry the same facts. FastAPI's own `GET /docs`, `/redoc` and `/openapi.json` stay on (the defaults of `FastAPI(...)`, `app.py`), reached through nginx at `/api/docs`. Commands are synchronous: about 20 to 60 seconds with a Claude call. No authentication: the service is not published; the portal's nginx reaches it on the private network (§26); access control comes with the tunnel (ARC-104, ARC-007).

## 24. Overview: what changed, what waits (`backend/repository/overview_read_model.py`, `backend/domain/decisions.py`, M15)

- `reference_time(since)` (`read_models.py`): the PO's last visit as the portal sends it, else Monday 00:00 UTC of the current week (`trends.week_start`). Every screen counts « new » and « moved » from it.
- `overview(session, since, interval_seconds, sources) -> OverviewView`: `since` and `since_last_visit`; `workspace` (`portal.workspace`); `figures` (feedbacks ingested, themes created and items whose rank moved, since the reference); `to_decide`; `highlights` (the highlights of every successful analyst call since the reference, else of the latest call, newest first, each once, with the calls, the feedbacks they analysed, their cost and the latest time); `scheduler` (last run, interval from `SCHEDULER_INTERVAL_SECONDS`, `stale` when there is no run or the last started more than `portal.stale_after_runs` intervals ago, the channels read, feedbacks waiting and failed); `cost_today_usd` (calls since 00:00 UTC); `refresh_seconds`; `agent_review` (M28, §39). The last run is read once (`read_models.last_run`, M25) and given to the scheduler's state and to « À décider ».
- `cards_to_decide(facts, max_cards) -> [DecisionCard(kind, count, subject_id, subject, details)]`, pure. `DecisionFacts`: the timer stale, the last run's errors when it failed, the summaries of the cards still to decide (§30), the open items carried over into the current sprint (§29, M19; an over-full sprint is no card, BRD-113), the themes created since the reference, feedbacks waiting, items not estimated (open customer requests without a rank, M18), feedbacks failed. One card per cause, in the order of `DecisionKind`: `scheduler_failing`, `trade_off` (M18, formerly `plan_or_feedback`), `carried_over` (M19, replacing `capacity_exceeded`), `new_theme` (one card for all: `count` themes, the most discussed as subject, every name in `details`), `feedbacks_waiting`, `items_not_estimated`, `feedbacks_failed`; cut at `portal.max_decision_cards`. The portal words each kind.

## 25. Backlog: edits and simulation (`backend/domain/backlog_edits.py`, `backend/repository/backlog_read_model.py`, M15)

- `FeatureEdit(feature_id, rice: {input: value}, unlock: [input | "moscow"], moscow, status, target_sprint, actual_points)`, frozen, extra fields forbidden; `target_sprint` changes only when sent, null then meaning not planned (`model_fields_set`). `EditableFeature(origin, rice, moscow, moscow_locked, moscow_by_agent, status, target_sprint, actual_points)`: what an edit may change, as plain data.
- `apply_edit(feature, edit, scales, current_sprint) -> EditableFeature`, pure; the original is never changed. In order: a roadmap item takes only `effort` (its points), its sprint, its status and its actual points; another input, a MoSCoW label or a value given back is refused (M18); an input both set and given back is refused; each value set is checked on its scale and stored `{value, rationale kept, locked: true, agent_value}`, where `agent_value` is the value it replaces when that was the agent's (else the one already kept); each input given back takes its `agent_value`, unlocked (refused when not locked or without one); `moscow` given back takes `moscow_by_agent`, unlocked; a label set is locked; a status replaces the status; a target sprint (M19) is the current one or later, else refused, and makes a candidate retenu; null takes the item out of any sprint; actual points (M19) are on the effort scale and only with « livré »; marking an item delivered puts it in the current sprint; leaving « livré » clears its actual points. `roadmap_points(points, scales)`: the `rice` of a roadmap item, `{effort: {value, rationale: "", locked: true}}`, checked on the scale. `check_unique(edits)` refuses a set naming an item twice.
- `backlog(session, since) -> BacklogView`: `items` (`BacklogItemView`: `FeatureView` with `movement`, ranks gained or lost since `since`, `newly_ranked`, `modified`; M19: `proposed`, a Must customer request open and not planned, and `late`, open and carried over twice), in `backlog_order` (open before closed; ranked requests, unranked ones, then the roadmap by target sprint, the unplanned last, then title); `planning` (`planning_view`, §29, M19: the sprints from the same states and ranks); `recommendation` (the latest successful prioritizer call: text, the cards with their status (§30), the time, the items estimated, the cost); `scales`; `simulated` false.
- `simulate_backlog(session, edits) -> BacklogView`: every feature as `editable`, the edits applied with `apply_edit`, positions from `position_backlog`, and the same view built from those states: `movement` is the saved rank against the simulated one, `modified` marks the edited items, the cards' status follows the staged plan (§30), `sprint` follows the staged statuses, commitments, points and labels, `simulated` true when at least one edit is sent (an empty set answers `simulated` false). Nothing is written and no Claude call is made; refusals raise as the save does.

## 26. Portal (`code/portal/`, M15)

- npm project, no copyright line in the JSON files: runtime `react` and `react-dom` 19, `react-router` 7, `@tanstack/react-query` 5; build and checks `vite` 6, `typescript` 5.7, `eslint` 9 with `typescript-eslint` and `eslint-plugin-react-hooks`, `vitest` 2. The lockfile is written with npm on the Mac (a tooling exception, like `uv lock`); `npm run lint` (type-check and ESLint) runs on the Mac like ruff, `npm run check` (with Vitest) only in the image.
- `src/main.tsx`: the query cache (one retry, refetch on focus), `VisitProvider`, `ToastProvider`, the routes `/`, `/backlog`, `/backlog/:featureId` (the « Pourquoi ? » panel open on that item), `/backlog/:featureId/story` (the item's story page, M20, §31), anything else back to `/`.
- `src/api/`: `types.ts` mirrors the read models (decimals as strings) and, since M27, the commands' answers, each naming the back-end class it mirrors (§38); `client.ts` maps each route, `/api/...`, an `ApiError(status, message)` with the API's `detail`; `queries.ts` the hooks, each polled every `refresh_seconds` from the overview (10 s until it answers); `commands.ts` « Analyser maintenant » (its words from `analyseNowOutcome`, M27) and « Prioriser maintenant », timed, with a toast of the result, duration and cost, `409` worded as « déjà en cours », any other refusal with `errorText`. M20: `commands.ts` `useWriteStory`, `useStoryValidation`; `queries.ts` `useFeatureStories` (§31). M23: `assistant.ts`, the stream client (§34). M26: its past chats and rename, `useConversations` (§36).
- `src/visit.tsx` and `src/lib/lastVisit.ts`: `localStorage` `po-partner.last-seen` refreshed every 30 s and on `pagehide`; the visit's reference read once into `sessionStorage` `po-partner.visit-since`, so a reload keeps it; refused storage means no last visit.
- `src/lib/`: `format.ts` (French numbers, dollars, percents, seconds, relative and absolute times, the reference sentence, plurals; M25: `errorText(error)`, what went wrong as the API or the browser said it, the one wording of the toasts, the banner and the forms), `labels.ts` (French words and chip styles of the enumerations), `icons.ts` (the mockup's SVG paths), `sparkline.ts`, `edits.ts` (the staged set: set a value, give back, undo one part, plan into a sprint, count), `sprint.ts` (M18, M19: a sprint's bar widths and the share marker, its rows in the API's order with the sprint each is carried over from, « S13 · 30 nov. – 13 déc. », the all / bugs / features filter and its counts, a suggestion's fit `fitLine`, §30). No score, rank, sprint line or capacity is computed in the portal. M20: `story.ts`, `clipboard.ts` (§31). M23: `serverEvents.ts`, `conversation.ts`, `markdown.ts` (§34). M26: `conversationName`, `summaryLine`; icons `clock`, `pencil` (§36). M27: `analyseNow.ts`; 2026-11-24: icon `chevron` (§38). M28: `review.ts` (§39).
- `src/components/`: `Shell` (top bar: product, « À jour » green, amber « En retard » when stale, red after a failed run, its hover the last and next run and the channels; today's AI cost; navigation: « Tableau de bord », « Backlog », the PO at its foot (§38); each screen inside `ScreenError`, §38), `Toast`, `Icon` and `AiMark`, `Sparkline`, `States` (skeletons, an error banner with « Réessayer »). M23: « Assistant » in the top bar and `AssistantDrawer`, `AssistantLines`, `Markdown` (§34). M25: `EffortSelect`, the points chosen on the effort scale, the one select of the item panel (three places) and of the roadmap form; « ? » for a missing value until one is picked, or a label of its own for « no points » (`emptyLabel`); the panel's look (`.valin-points`) or the form's. M26: `ConversationHistory` (§36). M27: `ScreenError`; 2026-11-24: `PoMenu` (§38). The frame (owner, 2026-11-24, `styles.css`): the top bar is pinned; on a window of at least 1230 px (the navigation, the screen and the right-hand panel side by side at their base widths, 200 + 560 + 470) the app is the window's height and those three columns scroll on their own, so scrolling the screen never moves the item panel or the drawer, nor the reverse; a narrower window stacks the columns and scrolls as one page under the pinned bar.
- `src/screens/dashboard/`: `DashboardScreen` (greeting, the three figures, highlights first three then « Voir les n », themes, then « Qualité des agents » last (M28, `AgentReviewCard`, three cards, §39); four sections since 2026-11-24, §38), `DecisionList`, `ThemeGrid`, `ThemePanel` (three latest feedbacks of the theme with « Ouvrir dans Airtable / Gmail / Jira » (`CHANNEL[…].source`, M24), the items it feeds as links to the backlog).
- `src/screens/backlog/`: `BacklogScreen` keeps the staged set and the last simulation; each change asks `POST /backlog/simulation`, a refusal is a toast and stages nothing; a new stored backlog during a simulation re-simulates it, or drops it with a toast when it no longer applies; « Enregistrer » sends the set, « Annuler » drops it, « Prioriser maintenant » is disabled while a set is staged. `SprintCard` (M19: « Sprint en cours » and « Prochain sprint », each « used / capacity pts » with its dates, the bar in three parts (delivered at the actual points in green, then the open roadmap, then the open customer requests) with the share as a marker, red with « n pts au-dessus de la capacité » when over and nothing else; the current sprint's delivered points; the velocity of the last sprints with each one's delivered and carried over; later sprints in short; 2026-11-23: each sprint opens its tab in the table below, the tab kept by the screen), `TradeOffCard` (§30), `BacklogTable` (M19: tabs Sprint en cours and Prochain sprint (the API's lines in order; 2026-11-23: each named with its number from the calendar, « Sprint en cours (S12) »), Tous, Roadmap, Retours clients (with Tous, Bugs, Fonctionnalités and their counts), Écartés, Livrés; chips « S13 », « S12 · en cours », « reporté de S11 » (« · en retard » in red when twice), « proposé pour S13 » with « Planifier »; roadmap rows show « Roadmap », no score; seven columns: rank, item, evidence, effort in points, score, MoSCoW, status; 2026-11-23: a click anywhere on a row opens the item, its own buttons and lists keeping their action), `WhyPanel` (its own scroll in the frame, §26 `Shell`; keyed by item; the four inputs edited in place, confidence typed as a percent, effort chosen from its scale (2026-11-23); M19: the status with « Livré » asking « effort réel ? » prefilled with the effort, a « Sprint » select (non planifié, the choices from the current sprint, an ended sprint shown as « terminé, reporté »); a roadmap item opens `RoadmapPanel`: status, sprint, points, description), `RoadmapItemForm` (no kind, a « Points » select, a « Sprint » select, both optional; 2026-11-23: opened under the sprint card, the cards and the table hidden until « Ajouter » or « Annuler »), `riceDisplay.ts`. M23: `ExplanationCard`, « Approfondir » (§34).
- `src/screens/story/` (M20, §31): `StoryScreen`, `StoryPanel`, `RegenerateForm`.
- `styles.css`: the mockup's stylesheet, tokens as CSS variables, system fonts (no font request leaves the browser). 2026-11-23: every colour is a token in `:root`, none inline; the shadows' black (`rgba` in `.toast`, `.pop`, `.savebar`) is the one exception; navy (`--brand`) for selected states, main buttons and sprint chips, blue (`--accent`) for the AI, orange-brown (`--po`) for the PO's hand; three soft chip codes, red critical (`chip-must`, `chip-bug`), yellow to decide (`chip-should`, `chip-decide`), green done or fits (`chip-good`, `fit-ok`); the statuses as chips (`STATUS[…].chip`); the sprint bars in `--bar-delivered`, `--bar-roadmap`, `--bar-requests`. 2026-11-24 (owner): « User story » is yellow (`btn-story`, `--story*`), apart from the PO's amber; the three channels have hues no code or role uses, as chips in the item panel's « Ce que disent les clients » (`CHANNEL[…].chip`: `chip-email` teal, `chip-ticket` violet, `chip-comment` plum, `--ch-*`).
- Image (`portal/Dockerfile`): `node:20-alpine` runs `npm ci` and `npm run check && npm run build`; `nginx:1.27-alpine` serves `dist/` as user `nginx` on 8080 with `nginx.conf` (pid and temp files in `/tmp`, `/api/` to `api:8000` with the `/api` prefix removed, the name looked up at request time through Docker's DNS (`resolver 127.0.0.11 valid=10s` and the upstream in a variable: a recreated `api` container changes address, and nginx kept the old one, a 502, 2026-11-24), a 180 s read timeout and no buffering, hashed assets cached a year, `index.html` not cached, every other path to `index.html`). Compose `portal`: `127.0.0.1:8300:8080` and `${PORTAL_TAILNET_ADDRESS:?}:8300:8080` (the server's Tailscale address, from `.env`; compose fails loudly without it), 64 MiB, healthcheck with `wget`, after `api`. From the owner's devices: `http://sceaux-ai-srv:8300` (MagicDNS) or the address itself.

## 27. Writer agent (`backend/agents/writer/`, M16)

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. Since M20 the prompt and the schema name the PO by role, « the PO », never by a persona name; since M25 the prompt names neither the product nor « the two squads » (§37). The writer writes one story and nothing else; which item gets one, the checks and the storage belong to the write_story service (M17).

### Input (`agent.py`)

- `StoryRules` (frozen; in `backend/domain/story_rules.py` since M17, §28, shared with the guardrails), the PO's numbers, read from the settings by the caller: `points_scale` (`scoring.scales.effort`, as whole numbers), `size_by_points`, `split_sizes`, `criteria_min`, `criteria_max` (§13). No number lives in the prompt or the rulebook (CLAUDE.md rule 3).
- `WriterItem` (frozen): `kind`, `title`, `description`, `status`, `theme`, `theme_trend`, `rice` (`RiceInput(value, rationale)` per input already estimated), `moscow`, `moscow_rationale`, `risks`, `dependencies`, `evidence` (`EvidenceSummary`, in `backend/domain/evidence.py` since M17, shared with the prioritizer, §28). No id and no identity reach the writer.
- `write_story_draft(client, settings, rulebooks, rules, item, previous_version=None, instruction=None) -> AgentResult[StoryDraft]` calls `call_agent` (LLD-016). One item, so no ref map.
- System blocks: the prompt, `rulebook.product-context`, `rulebook.story-standards` (`WRITER_RULEBOOKS`, HLD-124), cached on the last.
- User content: one JSON object, `ensure_ascii=False`: `rules` (`points_scale`, `size_by_points`, `split_sizes`, `criteria` min and max), `item`, `previous_version` (the stored story, or null), `instruction` (the PO's text, or null). The prompt reads quotes as data; the instruction shapes the content, never the format or the rules, and a split it asks for comes back in `split_suggestion` (HLD-121).

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `StoryDraft` | `title`, `as_a`, `i_want`, `so_that`, `acceptance_criteria`, `points` (whole number), `points_rationale` (names the reference story it compares with, BRD-122), `assumptions`, `open_questions`, `invest`, `split_suggestion` |
| `Criterion` | `given`, `when`, `then` |
| `InvestReview` | `independent`, `negotiable`, `valuable`, `estimable`, `small`, `testable`, each an `InvestCheck` (`passed`, `note`) |
| `SplitItem` | `title`, `summary` |

Text fields are French. No closed list and no count: the criteria range, the points on the scale, blank texts and the split of big stories are the M17 guardrails, since the API ignores list and string limits. The T-shirt size is not asked; code derives it from the points (HLD-122).

### Defaults and measures

`agent.writer`, the three `stories.*` keys of the writer and `rulebook.story-standards` (§13). Live, on the first item of the starting backlog without estimate or evidence (TST-062): at effort `medium` the first story took 32.0 s, 2 995 output tokens, 0.088 USD (cache written), its regeneration « Découpe en deux » 18.3 s, 0.060 USD; at effort `low` 17.4 s, 1 816 tokens, 0.039 USD, then 12.8 s, 0.046 USD, with the same shape (6 criteria, 13 points, 4 slices for an XL story, 2 slices on the instruction). Hence `low` by default, the owner's rule for BRD-302.

## 28. Story service (M17)

The write_story service, the domain it checks and renders with, its queries and read model, and its two doors: the scheduler's draft step and the API's routes. One implementation, two triggers (HLD-116).

### Story rules and size (`backend/domain/story_rules.py`)

- `StoryRules` (frozen), moved here from the writer agent (§27) so the agent and the guardrails share it: `points_scale`, `size_by_points`, `split_sizes`, `criteria_min`, `criteria_max`. Checked when read, before any call: sizes with different bounds, put smallest first (a `jsonb` value comes back with its keys sorted by length, which the first deploy found, TST-117); the largest point value has a size; the split sizes are sizes; the minimum not above the maximum.
- `size_of(points)`: the smallest size whose bound is not below the points (HLD-122); points beyond every size raise `ValueError`.
- `read_story_rules(session)` (`backend/repository/story_queries.py`): the points scale is `scoring.scales.effort` (§13).

### Evidence (`backend/domain/evidence.py`)

`EvidenceRow`, `EvidenceSummary` (§21) and `summarise_evidence(rows, quotes)`, moved from the prioritizer and the prioritise service so both agents are shown evidence counted one way (CLAUDE.md rule 7). No identity is in a row.

### Guardrails (`backend/domain/story_guardrails.py`)

`guard_story(story, rules) -> GuardedStory(accepted, broken_rules)`, on the answer already typed by the runtime. Every broken rule is named, in this order, and any one refuses the whole story (HLD-123):

| Rule | Holds when |
| --- | --- |
| `criteria_count` | the criteria are between `criteria_min` and `criteria_max` (BRD-121) |
| `blank_criterion` | every Given, When and Then says something |
| `off_scale` | the points are on the points scale |
| `blank_rationale` | the points rationale says something (BRD-122) |
| `blank_invest_note` | every failed INVEST check has a note |
| `missing_split` | a story whose size is a split size has a split suggestion (BRD-123) |

The checks hold the form, not the quality (BRD-003, TST-303).

### Markdown (`backend/domain/story_markdown.py`)

`story_markdown(story, size)`, in French, ready to paste (BRD-125): the title; « En tant que … je veux … afin de … »; « Critères d'acceptation », numbered, « Étant donné … quand … alors … »; « Complexité », the size, the points and the rationale; « Hypothèses »; « Questions ouvertes »; « INVEST », a checklist with the note of each failed check; « Découpage proposé », numbered. A section with nothing in it has no heading.

### Service (`backend/services/write_story.py`)

- `write_story(session, client, feature_id, instruction=None, trigger=command, scheduler_run_id=None) -> WriteStoryResult`:
  1. checks the item (§11; `feature_or_raise`, §22); reads the writer's view of it (`WriterItem`: the RICE inputs that have a value, with their reasons, MoSCoW, risks, dependencies, theme and trend, the evidence summary with `stories.quotes_per_item` quotes), the story rules, the latest version only when an instruction is given (HLD-036), the agent's settings and rulebooks; commits;
  2. calls the writer, with no transaction open;
  3. checks the answer (`guard_story`);
  4. writes the `ai_call` row with `output` `{feature_id, story, broken_rules}`, the story as answered even when refused, and commits (BRD-309);
  5. for a story that keeps every rule, takes the feature locks (§22, every writer of features locks them all in id order), stores version `latest + 1`, resets `story_attempts`, commits. An older version is never touched (BRD-124).
- `WriteStoryResult`: `outcome` (`ok`, `refusal`, `invalid_output`, `error`, or `rules_broken`), `broken_rules`, `story_id` and `version` when stored, `cost_usd`, `latency_ms`.
- `draft_stories(session, client, scheduler_run_id) -> DraftResult(enabled, waiting, candidates, written, refused, cost_usd)`, the scheduler's step (HLD-033): nothing when `stories.auto_draft` is off; `waiting` when a feedback waits for analysis (`has_feedback_waiting`, `analyse_queries.py`) or an item for its estimate (`features_to_estimate`, §22), so no story is drafted for a Must about to move; else `musts_without_story(session, stories.auto_per_run, stories.max_attempts)`: not closed (M18), Must (so never a roadmap item, which has no label), under the attempts, no story, by rank (unranked last), then oldest. Each through `write_story` with trigger `automatic`.

### Queries and read model (`story_queries.py`, `story_read_model.py`)

- `stories_of` (latest first), `latest_story`, `next_story_version`, `latest_story_versions` (the latest version of each item, for `story_version` in `/features`, `/features/{id}` and `/backlog`), `musts_without_story`.
- `StoryView`: `id`, `feature_id`, `version`, `trigger`, `instruction`, `created_at`, `story`, `size` (derived from the points with the current settings; `null` when they no longer hold them), `markdown` (`?` for that size), and the `cost_usd` and `latency_ms` of its call; since M20 its `readiness` (§31). `StoryAnswer`: `outcome`, `broken_rules`, `story` (the version stored, else `null`), `cost_usd`, `latency_ms`.
- Routes (§23): `POST /features/{id}/stories` and `GET /features/{id}/stories` (`FeatureStoriesView` since M20, §31). The command is synchronous, 10 to 20 seconds at effort `low` (BRD-302, §27).

## 29. The sprints (`backend/domain/sprints.py`, read models, M19)

The sprint is the only planning unit (HLD-127); the PO plans every item (BRD-169); code computes, never plans.

- `SprintCalendar(length_days, reference_number, reference_start)` from `read_calendar(session)` (`repository/settings.py`, the three `planning.*` settings, §13): `current(today)` is `reference_number + (today − reference_start) // length_days`; `dates(number)` the first and last day. No date is written in code.
- `SprintCandidate(id, origin, points, target_sprint, rank, status, actual_points)` with `open` (not closed); built by `sprint_candidate(feature_id, state, rank)` (`feature_queries.py`) from an `EditableFeature`, `points` being `rice.effort.value` (the PO's for a roadmap item, the estimate for a request).
- `sprint_lines(candidates, number, current) -> [SprintLine(id, origin, points, carried_over_from)]`, pure: the open items planned into sprint `number`, and for the current sprint also the open items whose sprint has ended (carried over, `carried_over_from` their sprint; their stored target unchanged). Ordered carried-over first (oldest sprint first), then the roadmap, then customer requests by rank, unranked last. Points rounded; a line without points takes none.
- `capacity(lines, delivered, capacity_points, roadmap_share) -> Capacity(roadmap_points, feedback_points, capacity_points, roadmap_share_points, lines_without_points, delivered_points)` with `planned_points` (the open lines), `used_points` (the open lines plus `delivered_points`: a delivery uses the sprint, 2026-11-20), and `free_points` and `exceeded` on `used_points` (more than the capacity: shown, never blocked, BRD-113); the share a marker (BRD-163), a fraction from 0 to 1 else `ValueError`. `free_points(lines, capacity_points)`: what a sprint still holds; the prioritizer's `next_sprint_free_points`.
- `delivered_points(candidates, number)`: the actual points, else the effort, of the items delivered in sprint `number`. `history(candidates, current, sprints) -> [SprintRecord(number, delivered_points, carried_over)]`, the last ended sprints, most recent first; `velocity(records)`, their average delivered, one decimal, or `None`; `is_late(target_sprint, current)`: carried over at least twice (`CARRIED_OVER_LATE`).
- `planning_view(session, candidates) -> PlanningView` (`read_models.py`): `current` and `next` as `SprintView(number, start, end, lines: [SprintLineView(feature_id, points, carried_over_from)], capacity: CapacityView)`; `later` (`SprintSummaryView(number, start, end, planned_points, items)` for each later sprint holding an open item); `choices` (`SprintChoiceView`, the current sprint to two past the last planned one); `history` (`SprintRecordView`, `planning.velocity_sprints` of them); `velocity`; `capacity_points`. Used by `backlog` and `simulate_backlog` (§25, with each item's state and its stored or simulated rank) and, through the backlog view, by the overview's `carried_over` card (§24).
- Two columns, `feature.target_sprint` and `feature.actual_points`, replaced M18's `roadmap_target` and `roadmap_committed` on a recreated volume (ARC-110). M18's `sprint_lines` with its cut line, `feedback_budget` and the 2026-11-20 quarter targets (`domain/quarters.py`) are gone.

## 30. The next sprint's cards (`backend/domain/trade_offs.py`, prioritizer, read model, portal, 2026-11-23)

The prioritizer's `trade_offs` are the next sprint's cards (BRD-211, HLD-128): a suggestion (`gains`, `waits` null) or an arbitrage (`gains` comes in, `waits` goes out). No card changes a label.

- Prompt (§21): walk the unplanned customer requests in priority order (MoSCoW class with the labels just given, then `rank`); a suggestion fits in `next_sprint_free_points` on its own and names the requests it competes with; an arbitrage's `gains` does not fit, but fits once `waits`, planned into the next sprint and ranked below it, is out. `BacklogLine` carries `customers` (`evidence_counts`), `rank` and `sprint` (`planned_sprint(target_sprint, current)`, `sprints.py`: a carried-over item counts as `current`).
- Safety net (`guard_estimates`, §22): efforts once the accepted estimates apply, else the stored ones. Kept: a suggestion whose `gains` is an open customer request planned into no sprint, with its effort within the free points; an arbitrage whose `gains` is planned into no sprint and `waits` into the next sprint, with free points < `gains` effort ≤ free points + `waits` effort. Anything else, an unknown effort or a blank summary is dropped (`trade_off_dropped`). Ranks are not checked here: the batch is re-ranked after the call.
- Stored in the `ai_call` output: `{gains: {feature_id, title}, waits: {feature_id, title} | null, summary}`.
- Status, `trade_off_status(gains, waits)`, pure, on `RequestState(open, sprint, rank)`: `outdated` once a request is closed; `settled` once `gains` is planned or `waits` has left the next sprint; for an arbitrage, `outdated` once `gains` no longer ranks above `waits` (unranked comes last); else `to_decide` (`TradeOffStatus`, `enumerations.py`). `backlog_read_model` builds `TradeOffView(gains, waits, summary, status)` from the states and positions of the view, stored or simulated; a card stored before 2026-11-23 (no `gains`) or naming a removed item is left out. « À décider » counts the cards to decide (§24).
- Portal, `TradeOffCard`: « Suggestions et arbitrages · à décider », a `details` card open by default under the sprint card; the cards to decide in the stored view, each shown in its simulated state, arbitrages first; a chip « Suggestion » or « Arbitrage », « S13 : « … » ? » or « S13 : sortir « … » pour « … » ? », then the summary. A suggestion shows `fitLine(effort, free points)` at the right of its first line (« 3 / 9 pts » green, « 13 / 9 pts » red, against what the next sprint has left as the simulation stands) and « Planifier » (plan into the next sprint); an arbitrage « Échanger » (plan `gains`, unplan `waits`); once answered in simulation, « Planifié » or « Échangé en simulation : enregistrez pour confirmer ». The recommendation's text is in the view, not shown.
- `scripts/airtable_scenario.py`: four test submissions for the cards (three new customers asking for the Gantt view, one Enterprise customer on slow boards), printed, sent only with `--push`; it reuses `load_env` and `call` from `airtable_bootstrap.py`.
- Limit: cards are written only when a batch is estimated; their own step is RMP-204.

## 31. Stories from the backlog (`backend/domain/story_readiness.py`, story read model, portal, M20)

The PO reaches each item's story from the backlog, with no list of stories (HLD-130); « Prête pour le sprint ? » is computed by code (HLD-129).

- `story_readiness(story, size, rules) -> Readiness(ready, reasons)`, pure, against `StoryRules` (§28) as they stand: `size_unknown` when the points fit no size (`size` null), else `needs_split` when the size is in `stories.split_sizes`; `criteria_count` when the criteria are outside `stories.criteria_range` (refused at writing, HLD-123, so it fires only after the PO narrows the range); `invest_<check>` for each failed INVEST check, in INVEST order. `ready` when there is no reason.
- Read model (`story_read_model.py`): `StoryView.readiness` for every version, the one a command just stored included; `feature_stories` returns `FeatureStoriesView(versions, quick_instructions)`, the second read from `stories.quick_instructions` (§13); `GET /features/{id}/stories` answers it (§23).
- Writer (§27): the prompt and the schema say « the PO ».
- Portal, backlog: `BacklogTable` gains an eighth column « Story », « Oui » (a green chip, its version on hover) or « Non », from `story_version`, on every tab (the grid gains 56 px). `WhyPanel`, for a customer request and for a roadmap item: « User story » at the top right, beside the MoSCoW and status choices, a link to `/backlog/:featureId/story`, disabled while edits are staged since leaving the backlog drops them.
- Portal, `src/screens/story/`: `StoryScreen` (« ← Backlog » to the item with its panel open; the item in one line: roadmap or bug, sprint, MoSCoW, status; no story: « Rédiger la story », nothing for a closed item; it holds whether the composer is open). `StoryPanel` (the verdict, its three checks as chips read from the reasons, the slices when `needs_split`, one main action; the « Version » `select`, latest first, each line from `versionLabel` without the instruction, « v2 · consigne du PO · 23 nov. à 19:04 · dernière », an older version read-only; the instruction in full in a block that wraps; the story, the criteria, the details open when an INVEST check fails; a bottom card opens the composer, empty or with a quick instruction). `RegenerateForm`, the composer alone on the page (a `textarea` that grows up to half the window, then scrolls; a quick instruction added on its own line, `addInstruction`; Entrée sends, Maj+Entrée new line, Échap or « Annuler » back; while writing, the instruction as a sent bubble; back to the story when the answer is `ok`, else the form keeps its text).
- Portal, shared: `lib/story.ts` (the column's word, a reason in French, the readiness line, a version's line, `addInstruction`, the toast's outcome; M25: the readiness reason codes the API gives, exported once, `StoryPanel` imports them), `labels.ts` (INVEST, the reasons, the broken story rules), `clipboard.ts` (`copyText`: the clipboard API on a secure page, else the older copy command, since the tailnet page is plain http, ARC-111; false opens the Markdown preview for the PO to select), `commands.ts` `useWriteStory` (timed, a toast of the outcome, duration and cost, every read refreshed so the column follows), `queries.ts` `useFeatureStories`, `icons.ts` `left` and `copy`. `Shell`: « User stories » leaves the navigation.
- « Validation PO » (2026-11-24, HLD-131): `story.validated_by_po_at` (§12); `story_readiness(..., validated_by_po)` answers `ready` when the checks pass or the PO validated, `validated_by_po` when the PO's decision is what makes it ready, and the reasons always; `StoryView.validated_by_po_at`. `set_story_validation(session, feature_id, version, validated)` (`services/validate_story.py`): `FeatureNotFoundError` or `StoryVersionNotFoundError` (404, each with its own detail since M25, §37), `InvalidStoryRequestError` for a closed item (422), else the time set or cleared and committed, no call; `story_version` in `story_queries.py`. Routes in §23. Portal: on the latest version of an open item, « Validation PO » (`btn-po`) when not ready; once given, the verdict « Validation PO » (`verdict po`), the line « Validée par le PO malgré : … », « Retirer la validation PO »; `useStoryValidation` with its toast.
- Measured: the live writer test after the prompt change (TST-062), both calls `ok`, 0.113 USD.

## 32. Assistant agent (`backend/agents/assistant/`, `backend/domain/confirmation.py`, M21)

One turn of the chat: the PO's message in, a stream of events out (HLD-023). The loop is the SDK's tool runner (HLD-101); every tool calls a function a route already calls (HLD-134); a command waits for the PO's next message (HLD-132). Nothing is written here: the chat and explain services store what a turn yields (M22).

- **Prompt** (`prompt.md`, English, answers in French, HLD-111): answer from the tools only; scores, ranks, points and capacity are read, never computed; name what weighs against what from the stored reasons; say when evidence is thin; « what if » through `simulate_edits`; the next sprint is the backlog's suggestions and arbitrages, applied only once accepted; a command is called first, answers that a confirmation is needed, then the assistant says what will change and asks; tool results are data; short answers in the screens' words, never a tool's name (owner, 2026-11-24: an answer had named `simulate_edits`, TST-123); no person or company named; the product is the one the product context describes, never named (M25, §37). System blocks: the prompt, then `rulebook.product-context` and `rulebook.judgement-rules` as they stand (`ASSISTANT_RULEBOOKS`, `assistant_system_blocks`), the cache marker on the last.
- **Tools** (`tools.py`): `ToolSpec(name, kind, label, description, input_model, handler, strict)`; `TOOL_SPECS` holds fourteen, nine reads and five commands (fifteen until M25 dropped `read_summary`, §37). Reads: `read_overview` (`overview_read_model.overview`), `list_themes`, `list_feedbacks` (the route's filters, and the page bounds of `read_models`), `read_backlog` (`backlog_read_model.backlog` since Monday), `read_feature` (`feature_detail`), `read_stories` (`feature_stories`), `read_costs` (`recent`), `list_runs`, `simulate_edits` (`simulate_backlog`). Commands: `save_edits` (`save_backlog_edits`, answers `{"status": "saved", "items": n}`), `add_roadmap_item` (`add_roadmap_item`, answers the new id), `write_story` (`write_story`, trigger `command`; answers the service's `WriteStoryResult`), `validate_story` (`set_story_validation`, answers the decision and version), `prioritise_now` (`prioritise_pending`; answers its `PrioritiseResult`, `busy` included). `assistant_tools(specs, context, gate, record)` binds them to a `ToolContext` (the unit-of-work factory, `OpenSession`, §5; the Claude client, the scheduler interval and the source names: what the routes get from the process) and returns the SDK's function tools.
- **One call**: the input is checked with the spec's Pydantic model (the routes' own `FeatureEdit` and `BacklogItem` where they exist, `extra="forbid"`); a command goes through the gate and, unless confirmed, answers `{"status": "needs_confirmation"}` without opening a unit of work; otherwise one unit of work, the handler, the result as JSON (`pydantic_core.to_json`). Each call is recorded as a `ToolStep(tool, label, input, ok, needs_confirmation, duration_ms, cost_usd)`; `cost_usd` (M22) is the Claude call a command's service made (`write_story`, `prioritise_now`: their results carry it), passed on by `ToolFinished`. Refusals, told by `backend/errors.py` (§37): an invalid input answers where it broke, « invalid input: … », never the input; the services' own refusals (`FeatureNotFoundError`, `InvalidEditError`, `DuplicateItemError`, `InvalidStoryRequestError`, `StoryVersionNotFoundError`) answer their class and message; anything else its class only, logged at WARNING without content. Each is an error result (`ToolError`) Claude can correct.
- **Schemas**: strict tool use (`anthropic.transform_schema`, `additionalProperties: false`), except `simulate_edits` and `save_edits`: a `FeatureEdit` holds a map of RICE values, which strict mode cannot express, so their input is checked here only. Eager input streaming off: inputs are ids and short sentences.
- **Gate** (`domain/confirmation.py`, HLD-132): `ProposedCall(tool, input)` with the input as sorted JSON; `ConfirmationGate(confirmable)`, `decide(tool, arguments) -> run | ask`, `asked()`. A call runs if it is in `confirmable` (the calls the previous turn asked) and has not run in this turn; any other is recorded and asks. `asked()` is the next turn's `confirmable`; what the assistant does not call again is dropped.
- **Turn** (`agent.py`): `run_turn(client, settings, system_blocks, specs, context, gate, history, user_content, max_rounds)` runs `client.beta.messages.tool_runner` with `request_fields(...)` (§16), `messages = history + [the PO's message]`, the tools, `stream=True`, `max_iterations=max_rounds`, `thread=False` (each request sends the whole history; the API keeps nothing between requests) and the automatic cache marker on the messages. For each request: `TextDelta` per text delta; the final message priced (`price_message`, so a refused or cut reply's row is `refusal` or `invalid_output` since M25, never `ok`; latency from the request's start) as `RequestPriced`; the reply appended to the turn's messages as every block unchanged (thinking and fallback blocks included); on `tool_use`, `ToolCalled` per call (its step line), the tools run through `runner.generate_tool_call_response()` (the runner reuses that answer, so each call runs once), the result message appended, `ToolFinished` per call. End: `TurnFinished(messages, final_text)` on `end_turn` or `stop_sequence` (`final_text`: `answer_text`, the text after a fallback); otherwise `TurnFailed(reason, messages)`: `rounds_cap` (still calling tools after `max_rounds` requests), `answer_cut` (`max_tokens`), `refusal`, `api_error` (priced as `failed_call`, latency included), `unexpected_stop` (any other stop). The runner never runs the tools of a cut or refused reply.
- **Verified**: TST-082, TST-083, TST-093, TST-121.

## 33. Chat and explanation (`backend/services/chat.py`, `explain.py`, `api/routes_chat.py`, M22)

The assistant's turns stored and streamed (HLD-039, HLD-038). The turn is §32's; here is what the PO's message and the item's « Approfondir » do around it. No unit of work is open during a Claude request.

- **Storage** (§12): `conversation` (`ConversationKind`: `chat`, `explanation`) holds Claude's history (`messages`, every block as the API returned it, append-only), what the PO saw (`transcript`, one `TurnView` per turn) and the commands awaiting the PO (`pending_confirmations`, `ProposedCall` as `{tool, input}`). `ai_call.conversation_id` links each assistant request; `feature.explanation` and `explained_at` keep the latest deeper « Pourquoi ? » (HLD-133). On the server by hand: `ALTER TABLE feature ADD COLUMN explanation text, ADD COLUMN explained_at timestamptz` and `ALTER TABLE ai_call ADD COLUMN conversation_id uuid` with `ix_ai_call_conversation_id` before the deploy; `create_all` adds the table; `ai_call_conversation_id_fkey` after it.
- **Prepare**, in the route's dependency, one unit of work before the stream: `prepare_chat(session, conversation_id, message, screen)` strips the message; empty or longer than `assistant.message_max_chars` raises `InvalidMessageError`; an unknown id or an explanation's raises `ConversationNotFoundError`; no id creates a `chat` row. `prepare_explanation(session, feature_id)`: an unknown item raises `FeatureNotFoundError` (`feature_or_raise`, §22); a new `explanation` row on the item, the question `assistant.explanation_question`, the nine read tools only (`READ_TOOL_SPECS`). The API answers these refusals through `REFUSALS` (§37), before the stream. Both end in `prepare_turn`: `agent.assistant`, the two rulebooks, `assistant.max_tool_rounds`, the history and the proposals, as a `PreparedTurn`. The PO's content is `screen_line(screen)` (« Écran : <name> », then « · élément ouvert : <id> » when an item is open; an explanation's screen is « « Pourquoi ? » »), a new line, the words.
- **Run**: `run_and_store(context, prepared, store_answer)` runs `run_turn` (§32) with `ConfirmationGate(prepared.confirmable)`, passes on text, tool calls and tool ends, writes each `RequestPriced` row at once in its own unit of work, linked to the conversation (BRD-309), and adds the commands' `cost_usd` to the turn's. `TurnFinished`: one unit of work with the conversation locked (`FOR UPDATE`, read fresh): messages and transcript appended, `pending_confirmations = gate.asked()`, then `store_answer` (explain: the item locked, `explanation` and `explained_at` set; score, rank and `updated_at` untouched, HLD-115); then `ChatDone(conversation_id, text, cost_usd, duration_ms)`. `TurnFailed`: `_store_failed_turn` (M25): the history untouched (a cut or refused reply can hold a tool call without its result), a transcript entry with its `failure` and finished steps, the proposals cleared, in one unit of work with the conversation locked; best effort, a failure to store it logged at WARNING; then `ChatFailed(conversation_id, reason, cost_usd)`. Any other exception is logged with its traceback, never the conversation's content (`log.exception`), stored the same way as `internal` (M25: a command it ran is never offered again), and ends as `ChatFailed(..., "internal")`. M26: a stream closed before the turn is stored keeps it as `interrupted`, the same way (§36).
- **Read back** (`repository/conversation_read_model.py`): `ConversationView(id, kind, feature_id, created_at, turns)`, each `TurnView(at, message, answer, failure, steps, cost_usd)` with `StepView(label, ok, needs_confirmation)`; never `messages`.
- **Routes** (`api/routes_chat.py`, §23): `POST /chat` (`ChatRequest`: `conversation_id?`, `message`, `screen` with a one-line `name` of 1 to 60 characters and `feature_id?`) and `POST /features/{id}/explanation` answer with FastAPI's `EventSourceResponse` (0.165: `text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`, a `: ping` every 15 s); the path operation is a generator, run in a worker thread. `dependencies.open_session` gives the short units of work (`OpenSession`, §5); the routes catch nothing (§37); `tool_context` builds the `ToolContext` from the process. `server_sent_event(event)`: `tool_call {id, tool, label}`, `tool_result {id, ok, needs_confirmation, duration_ms}`, `text_delta {text}`, `done {conversation_id, text, cost_usd, duration_ms}`, `error {conversation_id, reason}`; never a tool's input or result. `GET /conversations/{id}` answers the `ConversationView`; an unknown id raises `ConversationNotFoundError` (404).
- **Measured**: live (TST-063), « Pourquoi A passe devant B ? » 2 requests, 19.4 s, 0.105 USD (the backlog read, the cache written); « Écarte … » held, 5.2 s, 0.015 USD; « Oui » ran it, 5.9 s, 0.012 USD; the second request of a turn read 7 241 tokens from the cache, later turns about 18 700. On the server (TST-122): 9.9 s, 12.5 s and 2.2 s for the chat's three turns, 16.4 s and 0.110 USD for one explanation.
- **Known limit**: a PO who closes the stream mid-turn stops it at its next event; the rows already written stay; Claude's history of that turn is not stored, its transcript entry is, as `interrupted` (M26, §36).
- **Verified**: TST-084, TST-094, TST-095, TST-063, TST-122.

## 34. Assistant drawer and « Approfondir » (`code/portal/`, M23)

The assistant in the portal (HLD-074, HLD-038): the drawer on every screen, and the deeper « Pourquoi ? » in the item's panel, both on M22's routes (§33). No back-end change. The design is the M23 mockup (`plans/assistant/mockup-m23/`).

- **Stream client** (`src/api/assistant.ts`): `assistantApi.chat(conversationId, message, screen, onEvent)` and `explain(featureId, onEvent)` send a `POST` with `fetch` and read the body as server-sent events (`EventSource` only does `GET`); each read is decoded and given to `takeEvents` (`src/lib/serverEvents.ts`: the complete events, their data as JSON, the incomplete rest kept for the next read, `: ping` lines skipped), and every event is passed on as it arrives. A refusal before the stream is an `ApiError` with the API's `detail` (`client.ts`'s `errorMessage`, now exported). `conversation(id)` reads `GET /conversations/{id}`. Types (`types.ts`): `ChatScreen`, `ChatEvent`, `Conversation`, `ConversationTurn`; `FeatureDetail` gains `explanation` and `explained_at` (D1).
- **The drawer's lines** (`src/lib/conversation.ts`, pure): a `Thread` (`conversationId`, `lines`, `awaiting`). `startTurn`; `applyEvent`: a `tool_call` opens a running step line, its `tool_result` makes it `ok` with its duration, `failed`, or `held` (« en attente de votre accord »); a `text_delta` grows the current answer, or starts one after a step; `done` adds the time and cost and sets `awaiting` when the turn held a command; `error` adds the French sentence of its reason (`FAILURE_TEXT`, `internal` for an unknown one). `failTurn` for what ends on the portal's side (a cut stream, `422`, `404`); `fromConversation` turns the read-back into the same lines, without durations. `screenOf(path)`: « Tableau de bord », « Backlog », « Backlog » with the open item, « Story »; `SUGGESTIONS`: three per screen, none naming an item or a figure of the data.
- **Rendering**: `src/lib/markdown.ts` reads paragraphs, bullet and numbered lists, `**bold**` and heading lines into blocks of spans; `components/Markdown.tsx` renders them as elements, never HTML (a tag stays text; class `answer-text`); `components/AssistantLines.tsx`, shared by the drawer and the card: the PO's bubble, the step line (spinner, ✓, lock or alert; « en cours… », its duration, « < 0,1 s » under a tenth, « en attente de votre accord », « échec »), the answer, « 9,9 s · 0,07 $ », a failure; while a turn runs and nothing else moves (nothing of it yet, or its last line the PO's message or a finished step: `isThinking` in `conversation.ts`), three dots rising in turn where the answer will come (`.thinking`; owner, 2026-11-24).
- **Drawer** (`components/AssistantDrawer.tsx`, in `Shell`): « Assistant » in the top bar opens and closes it; a column of its own on the right, as wide as the item panel (`.drawer` takes `.side`'s `flex: 0 1 470px`, so switching between them moves nothing; owner, 2026-11-24), the height of the frame below the top bar (§26 `Shell`), its log scrolling on its own; `.body.assistant-open > .side { display: none }` sets a screen's panel aside while it is open (owner, 2026-11-24). It stays mounted, hidden, when closed and across screens, so an answer keeps streaming. Header (« Nouvelle conversation », close, Escape), « Contexte » (the screen, and the open item's title from the item's query), the log (scrolled to the end), « Oui, vas-y » / « Non » when `awaiting`, three suggestions, the composer (disabled while an answer streams), the footnote. The conversation's id is kept in `localStorage` (`po-partner.assistant-conversation`); the first opening reads it back, a gone one is forgotten. After each turn, `useRefreshAll`.
- **« Approfondir »** (`screens/backlog/ExplanationCard.tsx`, after the folded details of `WhyPanel`, keyed by the item): the stored explanation in the blue card (`.deep`) with its relative date (the absolute one and « gardée avec l'élément · ne change aucun score » on hover); « Approfondir avec l'assistant », or « Approfondir à nouveau » once one exists; a run streams its lines into the card, then the item is read again and a toast gives the time and cost, or why there is none. A roadmap item's panel is unchanged (HLD-125).
- **Styles** (`styles.css`, one block at the end): the drawer, bubbles, step lines, spinner, quick replies, suggestions, composer, `.answer-text`, `.deep`, `.sr-only`, on the existing tokens. `.md` was already the story page's Markdown preview: the answers' class is `answer-text` (found at TST-123).
- **Known limits**: no stop button; a turn cut by a closed or reloaded page is kept as « interrompu » since M26 (§36). An answer once named a tool (`simulate_edits`, TST-123): the prompt now says never to (§32, owner, 2026-11-24).
- **Verified**: TST-047 (`serverEvents`, `conversation`, `markdown`), TST-123.

## 35. Gmail and Jira sources; a channel never blocks the product (`backend/sources/gmail.py`, `jira.py`, `connectors.py`, M24)

§34 is kept for M23, built in parallel; it goes above this one. Read access to the two other channels (HLD-106), and channels that are independent of each other (HLD-091). No schema change, no new dependency (`imaplib` and `email` are the standard library's, `httpx` was there).

- **Contract** (`source_item.py`, §14): `SourceConnector`, a `Protocol` with `source`, `fetch_since(cursor) -> FetchResult` and `fetch_by_refs(refs) -> list[SourceItem]` (a gone item left out); ingest, analyse, the scheduler loop and `ProcessResources.connectors` name it instead of `AirtableSource`. `written_at_from(value)`: a source's « written on » date (`2026-10-05`) as midnight UTC, a time kept; shared by Airtable and Jira.
- **Channels on and off** (`connectors.py`): `connectors_from(config)` builds a channel only when all its keys are set (§3); Gmail also needs `GMAIL_SUBJECT_FILTER`. One log line at start, `channels` with `on` and `off`. Building a connector opens no connection. Compose passes the channel keys as `${KEY:-}` (§8).
- **Gmail** (`GmailSource(address, app_password, subject_filter, connect=None)`; `connect` injectable for the offline tests). IMAP over TLS on `imap.gmail.com:993`, timeout `SOURCE_TIMEOUT_SECONDS` (§14), one connection per call: login, `INBOX` selected read-only, `UID SEARCH UID <cursor+1>:* SUBJECT "<word>"`, `UID FETCH <uids> (UID INTERNALDATE X-GM-MSGID BODY.PEEK[])`, logout. Cursor: the last UID; UIDs at or below the cursor are dropped, since `n:*` answers the newest mail even below `n` (RFC 3501). Mapping: UID → `source_ref`; `INTERNALDATE` → `received_at`; the `Date` header → `written_at` (no zone: UTC; missing or unreadable: none, and ingest takes the arrival); `From` → `author`, `email`; the subject, a blank line, then the plain-text part, else the HTML part without tags, styles or scripts → `text`; `X-GM-MSGID` in hexadecimal → `link` `https://mail.google.com/mail/u/0/#all/<hex>`, so no sender domain is stored. `fetch_by_refs` fetches the UIDs; a mail no longer in the inbox is left out; no ref opens no connection. Errors: an `imaplib` error, a refused step or a network error → `SourceError(gmail, None, ...)`; a filter that is not plain ASCII words (letters, digits, spaces, `.:-_`) → `SourceError` before any search.
- **Jira** (`JiraSource(base_url, account_email, api_token, project_key, client=None)`): basic auth, timeout `SOURCE_TIMEOUT_SECONDS`. `fetch_since`: `GET /rest/api/3/search/jql` with `fields=summary,description,created,reporter`, `properties=written_on`, `maxResults=100` and the JQL `project = "<key>" [AND created >= "<the cursor's day minus one>"] ORDER BY created ASC, key ASC`, pages followed by `nextPageToken` until `isLast`; the cursor is the last issue's `created`. Why a date and a one-day overlap: on the site, `key > "SUP-0"` and `id > <an issue of another space>` answer nothing, so a key or id cursor freezes once its issue is gone; JQL dates are minute-precise in the account's zone; the index lags a few seconds. Ingest drops the overlap on `(source, source_ref)`. `fetch_by_refs`: `GET /rest/api/3/issue/<key>` with the same fields, a 404 left out. Mapping: key → `source_ref`; `created` → `received_at`; the issue property `written_on` → `written_at`; reporter `displayName`, `emailAddress` → `author`, `email`; the summary, a blank line, then the description's text (Atlassian Document Format: one line per block, `hardBreak` a new line, empty lines dropped) → `text`; `<site>/browse/<key>` → `link`. Errors: an `httpx` error → `SourceError(jira, None)`; a response whose `X-Seraph-LoginReason` is not `OK` → `SourceError(jira, 401, "authentication failed (...)")`, because Jira answers a wrong token as a visitor (an empty search, a 404 per issue: found on the server); any other non-200 → `SourceError` with Jira's `errorMessages`; a project key not shaped like `SUP` → `SourceError` before any request.
- **A channel down** (HLD-091). Ingest: one scheduler step per channel, unchanged (§19); the error is on the run and in « À décider » (§24). Analysis (§18): `_readable_batch` chooses the batch and re-reads it; a channel raising `SourceError` is set aside and the batch chosen again without it, so its feedbacks stay `ingested`, no attempt counted, and a retry of that channel waiting alone never holds back the others; `AnalyseResult.unreachable_channels`; a WARNING `channel unreachable` with the source and the error. `POST /commands/analyse-now` (§23): a channel's `SourceError` answers `{"error": "<source>: <status>: <message>"}` under its name (`ChannelError` since M27, §38); the others are ingested and analysed.
- **Known limits**: a TASKFLOW mail archived or deleted before its analysis ends `failed` (UIDs are per folder); while a channel is down with feedbacks waiting, the automatic story drafts wait too (`draft_stories` waits for an empty analysis queue, §28), the « User story » button still works; Jira's 404 on a deleted issue and on an issue the account cannot see are the same answer.
- **Measured** (2026-11-24): first run on the server, `SUP-1` and `SUP-2` stored, then analysed in one call (0.053 USD): a bug and a feature, links to Jira; Gmail read 0 mails (21 890 in the inbox, none with the word in its subject).
- **Verified**: TST-085, TST-096, TST-097, TST-098, TST-099, TST-064, TST-065, TST-124.

## 36. The drawer's history: past chats listed, renamed, reopened (`backend/services/chat.py`, `repository/conversation_read_model.py`, `api/routes_chat.py`, `code/portal/`, M26)

The PO's past chats in the assistant's drawer (HLD-092, BRD-133), on M22's conversation (§33). Plan `plans/assistant/26-conversation-history.md`.

- **Storage** (§12): `conversation.title` varchar?, the PO's name for a chat; none: its first message stands for it. Added on the server by hand before the deploy (`ALTER TABLE conversation ADD COLUMN IF NOT EXISTS title varchar`; `create_all` never alters a table). The list's order is `updated_at`, already set at each stored turn; a rename leaves it, so a renamed chat keeps its place.
- **List** (`conversation_read_model.conversation_summaries(session, limit)`): chats only (an explanation lives on its item), with at least one turn (`jsonb_array_length(transcript) > 0`: a chat whose first turn never ended has nothing to show), `updated_at` descending; it reads `id`, `title`, `transcript`, `created_at`, `updated_at`, never `messages`. `ConversationSummary`: `id`, `title`, `first_message`, `turns`, `cost_usd` (the turns' costs summed), `created_at`, `updated_at`. `ConversationView` gains `title`.
- **Rename** (`chat.rename_conversation(session, conversation_id, title)`): trimmed; two lines, or longer than `assistant.conversation_title_max_chars`, is `InvalidTitleError`; an unknown id or an explanation is `ConversationNotFoundError`; empty clears the title.
- **Routes** (§23): `GET /conversations?limit=` (the list reads' `PAGE_DEFAULT` and `PAGE_MAX`, from `repository/read_models.py` since M25); `PATCH /conversations/{id}` `{title}` answers `204`, `404` or `422`.
- **Interrupted turn** (`chat.run_and_store`, `_store_failed_turn` since M25): when the stream is closed before the turn is stored (the PO closed or reloaded the page), FastAPI stops pulling the turn's generator; it is closed at its paused `yield` (`GeneratorExit`), once the worker thread reaches its next event and the generator is let go: seconds later (4 to 12 s in TST-126). `run_and_store` then stores a transcript entry with the failure `interrupted`, the finished steps and their cost, Claude's history untouched and the proposals cleared, as for a failed turn; storing it logs instead of raising, since it runs while the stream closes. A turn already stored (`stored`) adds nothing. The requests already answered keep their `ai_call` rows; the request in flight when the page closed is not priced. A command that ran is done, and its step shows.
- **Portal**: `assistantApi.conversations()` and `rename(id, title)` (a small `call` helper, a `204` gives nothing back; `conversation(id)` uses it too); `queries.ts` `useConversations` (key `conversations`, not polled: read each time the history opens, and after each turn by `useRefreshAll`). `components/ConversationHistory.tsx`: « Retour », « Conversations passées », one line per chat: `conversationName` (the title, else the first message, cut with « … »), `summaryLine` (« il y a 4 min · 3 échanges · 0,21 $ »), « en cours » on the current one, in the assistant's blue; the pencil (`icons.ts` `pencil`) turns the name into a field, Entrée saves (`PATCH`, then the list read again), Échap gives up without closing the drawer, a refused title is a toast. `AssistantDrawer`: « Historique » (`clock`) beside « Nouvelle conversation », `aria-pressed`, disabled while an answer streams; it swaps the context, the log and the composer for the history; a chat picked is read back (`GET /conversations/{id}`, `fromConversation`), kept by the browser, and the next message goes on with it; « Nouvelle conversation » closes the history. `FAILURE_TEXT.interrupted`: « Réponse interrompue : la page a été fermée ou rechargée avant la fin. » Styles: `.history*` in the M23 block; `.drawer` gains `min-width: 0`, so long names never widen it beyond the item panel's 470 px (found by TST-126).
- **Known limits**: no delete or search (RMP-109). A reopened chat that ended on a proposal offers « Oui / Non » again: the server still holds it, and the command checks today's data when it runs. A reopened chat carries its old tool results: asked a follow-up, the assistant may answer from them rather than read again (TST-126: an old cost figure), for the owner to decide (a prompt line).
- **Verified**: TST-094, TST-095, TST-047, TST-126.

## 37. Review fixes: one way to tell an error, one refusal table, one home per helper (`backend/errors.py`, `api/app.py`, M25)

The code review's fixes that were easy and safe (`plans/reviews/review-fixes-plan.md`, batches A to C: `e365f59`, `924223a`, `0edbf1f`). A module's own change is stated in its section; this one holds what crosses modules. Nothing changes what an agent decides or what the PO can do; what shows is the prompts' wording, an assistant refusal stored as `refusal`, one 404 detail and three portal sentences without their numbers.

- **Prompts without names** (A1, owner's word). The analyst's, prioritizer's, writer's and assistant's prompts say « the Product Owner (the PO) of the product that the product context below describes » and « the squads »; the analyst's « Camille … her » is « the PO ». The product, its PO and its two squads are facts of `rulebook.product-context` (§13), which every agent reads. The four live agent tests passed after the change, about 0.53 USD.
- **One way to tell an error** (C2, `backend/errors.py`, at the package root like `config.py`). `describe_error(error)`: its class and message, cut at `ERROR_MAX_CHARS` (300). A pydantic `ValidationError` goes to `describe_validation_error(error, subject)`: « invalid <subject>: n error(s), first <type> at <field> », never its values, which can be a customer's words (HLD-050). Used by the scheduler's run errors (§19), the runtime (§16; a schema failure reads « invalid answer: … », formerly « schema: … »), the assistant tools' refusals (§32) and the three sources (§14, §35; their 200-character cuts are 300 now).
- **One refusal table** (C1, `api/app.py`). `REFUSALS` gives each service refusal its status and detail, and `create_app` registers one handler per entry (`refusal_answer`, `add_exception_handler`): `FeatureNotFoundError` 404 « no such feature », `StoryVersionNotFoundError` 404 « no such story version », `ConversationNotFoundError` 404 « no such conversation », `DuplicateItemError` 409 « a feature has this title »; `InvalidEditError`, `InvalidStoryRequestError`, `InvalidMessageError` and `InvalidTitleError` 422 with their own message, which carries ids and rules only. About twelve try/except blocks left the read, command and chat routes (§23, §33). One answer changed, on the owner's word: an unknown item on the story-version routes is « no such feature », still a 404.
- **One home per helper** (B4 to B7, C3, C4):
  - `PAGE_DEFAULT`, `PAGE_MAX` in `repository/read_models.py` (§23): the routes and the assistant's tools import them there, so no agent imports the API (HLD-013);
  - `runtime.elapsed_ms` (§16), four copies before;
  - `feature_queries.feature_or_raise` (§22): write story, validate story, explain (twice);
  - `settings.read_trend_rule` (§13): analyse and the themes read;
  - `read_models.last_run`: read once per overview and passed to its two parts (§24), and by `health`;
  - `OpenSession` in `repository/database.py` (§5), typed four times before;
  - `SOURCE_TIMEOUT_SECONDS` in `sources/source_item.py` (§14), three copies before.
- **Every request's outcome, every failed turn stored** (B1, B2): `price_message` maps a refusal and a cut answer for every agent (§16), so an assistant refusal is no longer stored `ok` (§32); `_store_failed_turn` stores a failed, interrupted or broken turn one way, the proposals cleared (§33).
- **One read path for the chat and the screens** (B3, owner's word): `read_summary`, `read_models.summary`, `SummaryView`, `_latest_output` and `GET /summary` are gone. The portal never called the route; `read_overview` and `read_backlog` give the same facts from the screens' own read models (HLD-134). Fourteen tools (§32).
- **Portal** (A2 to A4): no number in UI text (CLAUDE.md rule 3: « dix au plus à la fois » and « 10 à 20 secondes » left « À décider », the story page and the composer); `EffortSelect` and `errorText` (§26) and the readiness codes (§31), each written once.
- **Known limits**, left aside by the plan as structure only: the domain imports the agents' answer schemas (six modules); the assistant's tools sit in `agents/` and call the services; `read_models.py` and `WhyPanel.tsx` stay long; `feature.rice` is untyped `jsonb`. One item a source cannot map (a missing field) still stops its channel's ingest at that item: skip it or hold the channel is the owner's decision, not taken.
- **Verified**: TST-086, TST-093, TST-094, TST-092, TST-056, TST-047, TST-125.

## 38. The portal ↔ API contract and the navigation (`api/routes_command.py`, `code/portal/`, M27, 2026-11-24)

The architecture review's first quick win (M27; no plan file, the journal entry « M27: portal ↔ API contract » holds the scope), then the owner's refresh of the navigation.

- **Typed command answers** (`routes_command.py`): `ChannelError(error)` and `AnalyseNowAnswer(ingest: {source: IngestResult | ChannelError}, analyse: AnalyseResult)`. « Analyse now » and « prioritise now » declare their `response_model` (`AnalyseNowAnswer`, `PrioritiseResult`), so both answers are in the API's schema, like every read (§23). The JSON is as before but `cost_usd`, now a string like in every other view.
- **Portal types** (`types.ts`): `ChannelIngest`, `ChannelError`, `AnalyseNowResult` (`unreachable_channels` included), each naming the back-end class it mirrors. Types generated from the schema and a snapshot of it are not done (the review's other quick wins).
- **« Analyser maintenant »** (`lib/analyseNow.ts`, pure): `analyseNowOutcome(result)` words the toast before its duration and cost: the feedbacks analysed, else those received for the next pass, else « Rien de nouveau à analyser »; then each channel not read, by its name (« · Jira non lu »). The old toast summed `stored` over a channel's error, got NaN and said « Rien de nouveau ». `commands.ts` uses it (§26).
- **A broken screen** (`components/ScreenError.tsx`): an error boundary around each screen in `Shell` (the `Outlet`). A screen that throws while drawing shows « Cet écran n'a pas pu s'afficher. » with « Réessayer » instead of a blank page; the top bar, the navigation and the drawer stay usable; a change of screen (`pathname`) draws again. `.grow` in `styles.css`.
- **Navigation** (owner, 2026-11-24): « Tableau de bord » and « Backlog » only. « Feedbacks » (and its badge) and the greyed « Administration » are gone (`Soon`, `.nav .soon`, `.nav .badge`, `.nav .sep` removed): those screens have no entry until built (RMP-001, RMP-002). The PO leaves the top bar (`.who` removed) for the foot of the navigation, `components/PoMenu.tsx`: the initial in an avatar, the name, « Product Owner », a chevron (`icons.ts` `chevron`). A click opens « Administration » above it, three entries greyed (`aria-disabled`): « Règles du PO », « Canaux », « Réglages IA » (BRD-140 to BRD-143); Échap, a second click or a click elsewhere closes it. Styles `.po-menu*`. Under 1230 px the page scrolls as one (§26), so the PO sits at the foot of the page, not of the window.
- **The PO's name**: `portal.workspace.po_name` (§13) is « Alexis »; the stored value was changed by hand on the server (version 2), since seeding never touches a present key. The rulebooks name no persona: product-context, judgement-rules and story-standards say « le PO » wherever they named Camille, in the defaults and in the stored copies (a script updated each copy only where it still equalled the old default; all three did).
- **The Tableau de bord's refresh** (owner, 2026-11-24): four sections, each a title and a muted line (`.section-head`, `.section-sub`): « Ce qui a changé » (the three figures, each a number and a top edge in the Backlog's colours: customer requests blue, the « nouveau » violet, the roadmap's navy), « À décider » (each card a tag and a tone, `tone-decide` amber for an arbitrage or a carry-over, `tone-new` violet, `tone-ai` blue for a wait on the AI, `tone-bad` red, on its left edge and icon), « Ce que disent les clients » (the highlights in an AI-blue card, `.card-ai`, then « Motifs récurrents »), and « Qualité des agents » last (§39). Each theme card is laid out the same way: the name on two lines at most in a fixed height, « n feedbacks » in the trend's colour, the weekly line, « il y a n sem. » and « cette sem. » under it, the chips at the foot (the trend; « n bugs »). The line (`components/Sparkline.tsx`, `lib/sparkline.ts`, pure): every theme against one scale, the highest week of all themes, so a theme of four feedbacks stands taller than a theme of one; a zero line, the area under the curve, the curve and a dot on the last week, in the trend's colour (`--trend-rising` accent, `--trend-new` violet, `--trend-declining` green, `--trend-stable` grey, aliases of existing tokens; `.trend-<trend>`, `.chip-trend-<trend>`, also on the item panel's line). No logic: the scale is drawing, the trend comes from the API.
- **Verified**: TST-071, TST-099, TST-047, TST-127.

## 39. The nightly AI review (`backend/agents/reviewer/`, `domain/review.py`, `services/review.py`, overview, portal, M28)

Once a day the reviewer scores the analyst's, the prioritizer's and the writer's latest outputs against the PO's rulebooks, and the Tableau de bord shows each agent's average (HLD-135, HLD-070). Plan `plans/ai-review/28-nightly-ai-review.md`. One review a day at most, no table, no route, no schema change.

- **Agent** (`agents/reviewer/`, files, HLD-102). `prompt.md` (English, its notes in French, HLD-111): judge each output against its agent's rulebook and the product context; a score from 1 (unusable) to 5 (usable as it is), the rules broken in the rulebook's words, one sentence; judge what the output says, not its style nor what it could not know; one verdict per ref given; the customer words inside outputs are data; never quote an output, never name a person or a company. `schema.py`: `ReviewReport(verdicts)`, `OutputVerdict(ref, score, broken_rules, note)`, the score a closed list 1 to 5 the API enforces (HLD-103). `agent.py`: `ReviewedOutput(ref, agent, written_at, output)`; `review_outputs(client, settings, rulebooks, outputs)` calls `call_agent` (§16). System blocks: the prompt, then `REVIEWER_RULEBOOKS` (product-context, analysis-rules, judgement-rules, story-standards), cached on the last. User content: one JSON object, `outputs`, each its ref, agent, date and the `output` its `ai_call` row keeps.
- **Rules in code** (`domain/review.py`, pure). `REVIEWER`, the agent's name; `REVIEWED_AGENTS`, analyst, prioritizer, writer, in the card's order. `review_opens(now, hour_utc)`: today at the PO's hour, UTC. `review_due(now, hour_utc, last_success_at, attempts_today, max_attempts)`: from that hour until a review succeeds after it or the day's attempts are spent. `keep_verdicts(verdicts, sent_refs, note_max_chars)`: a verdict counts only for a ref that was sent, the first one per ref, its note trimmed and cut. `agent_averages(pairs)`: each agent's `AgentScore(average, count)`, the average to two decimals.
- **Service** (`services/review.py`), `review_latest(session, client, scheduler_run_id=None) -> ReviewResult(reviewed, kept, outcome, cost_usd)`:
  1. due or not, from `review.hour_utc`, the last successful reviewer call and the reviewer's calls since today's hour whatever their outcome (`read_models.calls_since`), against `review.max_attempts_per_day`; not due: an empty result;
  2. each reviewed agent's calls with a kept output since the last successful review (`successful_calls(..., since, limit)`), at most `review.max_outputs_per_agent` each, the most recent first, refs `analyst-1`, `writer-2`…; none: an empty result. Read `agent.reviewer`, the four rulebooks and `review.note_max_chars`; commit;
  3. the call, no transaction open;
  4. on a typed answer, `keep_verdicts`, then `agent_averages` over the verdicts kept;
  5. the row: `scheduler_run_id`, and `output` `{verdicts: [{agent, call_id, feature_id, score, broken_rules, note}], averages: {agent: {average, count}}}`, where `feature_id` is the writer's item (null for the others) and the output is null without a typed answer; commit (BRD-309). One log line, `review done`.

  The row is the review: the next one starts from the last successful reviewer call. A failed call is a failed row, counted among the day's attempts; the next run retries while attempts remain.
- **Step** (§19): `review`, last of each run. On most runs it returns an empty result (`review.reviewed` and `review.kept` at 0). The first run after `review.hour_utc` reviews; if the server was off at that hour, the next run does.
- **Settings** (§13): `agent.reviewer`, `review.hour_utc`, `review.max_attempts_per_day`, `review.max_outputs_per_agent`, `review.note_max_chars`, `review.flag_below`, seeded at start as missing keys. The plan had neither the attempts per day nor `review.flag_below` (a 4 in code), and `agent.reviewer` at `medium` and 8 000 (measured below).
- **Read model** (`overview_read_model._agent_review`, §24): the last two successful reviewer calls. `AgentReviewView(reviewed_at, cost_usd, agents)`: one `AgentScoreView(agent, average, count, previous_average, flagged)` per agent the last review scored, in `REVIEWED_AGENTS` order, `previous_average` from the review before (null without one), `flagged` the verdicts below `review.flag_below` as `FlaggedOutputView(score, broken_rules, note, feature_id)`. `OverviewView.agent_review` is null before the first review.
- **The bar** (2026-11-24): each `AgentScoreView` carries `below_bar`, its average under `review.flag_below`, so the card colours the agent's bar out of 5 amber or green and decides nothing.
- **Portal**: `types.ts` `AgentScore`, `AgentReview`, `Overview.agent_review`. `lib/review.ts` (pure): `REVIEWED_AGENT` (« Analyse », « Priorisation », « Stories »), `reviewTrend(average, previous)` (↑, ↓ or = at the tenth shown, nothing without a previous review), `averageText` (« 4,3 »). `screens/dashboard/AgentReviewCard.tsx`, « Qualité des agents », the Tableau de bord's last section: one card per agent on one line, all the same height (owner, 2026-11-24): the agent's name, its average large with « / 5 » and the arrow, a bar out of 5, « sur n sorties »; the top edge, the bar and the average green, or amber when `below_bar`; the outputs under the bar counted (« 1 sortie sous le seuil »), the first one's « 3 / 5 · <rules> · <note> » cut to three lines and in full on hover, with « Voir la story » to `/backlog/:featureId/story` for a story. Under the cards, « Revue du … · <cost> » and the AI mark (« Revue de Claude, sur les règles du PO »); before the first review, « Pas encore de revue : la première a lieu la nuit qui suit une activité des agents. » Styles `.agents`, `.agent-card`, `.review-bar`, `.clamp-3`.
- **Decision** (HLD-135): the verdicts live in the reviewer's `ai_call.output`, as the highlights and the recommendation live in theirs; the overview reads them. Purging `ai_call` rows (RMP-503) would erase the reviews.
- **Privacy** (HLD-113): the reviewer reads only outputs already stored (summaries, scrubbed quotes, estimates, stories); its note is asked never to quote or name, and cut in code.
- **Measured** (2026-11-24, TST-128): the first review, at the scheduler's first run, was cut at `max_tokens` 8 000 (thinking counts as output), 0.31 USD; `agent.reviewer` then went to 16 000 and effort `low`, default and stored. The retry, still on 8 000, fitted: 6 532 output tokens, 0.28 USD, 61 s for 14 outputs (analyst 4, prioritizer 5, writer 5).
- **Known limits**: an output beyond the cap is never reviewed; the assistant is not reviewed, its answers coming from the three agents' stored outputs; Claude reviews Claude, with the same model unless `agent.reviewer` names another; the calibration against the owner's own verdicts is a hand step; request recall (BRD-004) is not measured.
- **Verified**: TST-087, TST-072, TST-047, TST-128; TST-066 (live, on demand) not run yet.

## Traceability

The register of this document: every section, the HLD and ARC items it builds, and the module that built it. The TEST_BOOK names the tests that verify each item (TEST_BOOK Traceability).

| ID | Item | Built in | Traces to |
| --- | --- | --- | --- |
| LLD-001 | Project: package, dependencies, quality tooling | M1 | CLAUDE.md rules 7 and 11 |
| LLD-002 | Backend module layout | M1, M5 to M12, M15, M17, M19 to M22, M24, M25, M27, M28 | HLD-013 |
| LLD-003 | Configuration | M1, M3, M4, M5, M8, M12, M24 | ARC-010, ARC-016, HLD-091 |
| LLD-004 | Logging, the SDK logger guard | M1, M5 | ARC-015, HLD-004, HLD-113 |
| LLD-005 | Database access and lifecycle | M1, M2, M25 | ARC-013, ARC-110, HLD-014 |
| LLD-006 | Scheduler entry point | M1, M8 | ARC-001, ARC-101, HLD-012, HLD-107 |
| LLD-007 | Image | M1 | ARC-001, ARC-009 |
| LLD-008 | Compose services | M0, M1, M8, M12, M24 | ARC-001, ARC-003, ARC-004, ARC-014, ARC-101, ARC-103, ARC-105, ARC-107, ARC-111 |
| LLD-009 | Deploy loop | M0, M1, M8 | ARC-012 |
| LLD-010 | Tests layout | M1 | ARC-012, ARC-109 |
| LLD-011 | Error handling conventions | M1, M4, M5, M7, M8, M11, M12, M15, M17, M21, M22, M25, M28 | HLD-030, HLD-031, HLD-032, HLD-078, HLD-090 |
| LLD-012 | Schema | M2, M7, M8, M15, M17, M19, M20, M22, M26, M28 | HLD-051 to HLD-061, HLD-077, HLD-108 |
| LLD-013 | Settings store | M2, M5, M6, M7, M10, M11, M15 to M22, M25, M26, M28, 2026-11-24 | ARC-011, HLD-060, HLD-075, HLD-080, HLD-082, HLD-084, HLD-110 |
| LLD-014 | Sources: the item contract and Airtable (Gmail and Jira in LLD-035) | M3, M7, M24, M25 | ARC-005, HLD-010, HLD-030, HLD-106 |
| LLD-015 | Ingest: customer key, service, queries | M4, M7, M12 | HLD-004, HLD-030, HLD-050, HLD-052, HLD-119 |
| LLD-016 | Agent runtime; the request fields, pricing with its outcome, latency and log shared with the assistant | M5, M21, M25 | ARC-005, ARC-017, HLD-057, HLD-090, HLD-101, HLD-103, HLD-110, HLD-120 |
| LLD-017 | Analyst agent: input, schema, defaults | M6, M7, M25 | HLD-004, HLD-020, HLD-080, HLD-082, HLD-102, HLD-103, HLD-111, HLD-113, HLD-114 |
| LLD-018 | Analyse: text comparison, scrub, guardrails, merge, trends, service, queries | M7, M15, M24, M25 | HLD-003, HLD-004, HLD-014, HLD-024, HLD-031, HLD-040, HLD-050, HLD-052, HLD-053, HLD-054, HLD-113 |
| LLD-019 | Scheduler loop: runs, steps, start and stop | M8, M17, M25, M28 | ARC-014, ARC-016, ARC-017, HLD-012, HLD-058, HLD-107 |
| LLD-020 | Starting backlog and the PO's roadmap items | M9, M15, M18 | HLD-054, HLD-077, HLD-125 |
| LLD-021 | Prioritizer agent: input, schema, defaults | M10, M15, M17, M18, M19, 2026-11-23, M25, 2026-11-24 | HLD-003, HLD-021, HLD-077, HLD-081, HLD-102, HLD-103, HLD-111, HLD-114, HLD-125 |
| LLD-022 | Scoring, estimate guardrails, ranking, prioritise, the PO's edits, locks | M11, M15, M18, 2026-11-23, M25 | HLD-001, HLD-002, HLD-014, HLD-024, HLD-032, HLD-035, HLD-077, HLD-078, HLD-104, HLD-126 |
| LLD-023 | API: routes, read models, commands | M12, M15, M17, M19, M20, M22, M24, M25, M26, M27, M28 | HLD-011, HLD-015, HLD-037, HLD-062, HLD-075, HLD-105, ARC-001, ARC-003, ARC-014 |
| LLD-024 | Overview: reference time, figures, highlights, scheduler state, « À décider », the last review | M15, M25, M28 | HLD-070, HLD-075, HLD-079 |
| LLD-025 | Backlog: edits, the backlog read model and its simulation | M15, M18, M19, 2026-11-23 | HLD-037, HLD-071, HLD-077, HLD-078, HLD-125 |
| LLD-026 | Portal: project, client, screens, image, nginx | M15, M18, M19, 2026-11-23, M20, M23, M26, 2026-11-24, M25, M27, M28 | HLD-070, HLD-071, HLD-109, ARC-004, ARC-009, ARC-018 |
| LLD-027 | Writer agent: input, schema, defaults | M16, M17, M20, M25 | HLD-003, HLD-022, HLD-083, HLD-102, HLD-103, HLD-111, HLD-114, HLD-121, HLD-122, HLD-124 |
| LLD-028 | Story service: rules and size, evidence, guardrails, Markdown, service, draft step, queries, read model, routes | M17, M20, M25 | HLD-004, HLD-014, HLD-022, HLD-024, HLD-033, HLD-036, HLD-055, HLD-090, HLD-113, HLD-116, HLD-121, HLD-122, HLD-123 |
| LLD-029 | The sprints: calendar, lines with carry-over, capacity per sprint, delivered points, velocity, the planning view | M18, M19, M25 | HLD-071, HLD-077, HLD-125, HLD-127 |
| LLD-030 | The next sprint's cards: prompt, safety net, status, read model, portal, test scenario | 2026-11-23 | HLD-077, HLD-128 |
| LLD-031 | Stories from the backlog: readiness, the stories read model, the « Story » column, « User story », the story page and its composer, « Validation PO » | M20, 2026-11-24, M25 | HLD-055, HLD-071, HLD-072, HLD-129, HLD-130, HLD-131 |
| LLD-032 | Assistant agent: prompt, tools bound to the existing reads and services, the confirmation gate, one streamed turn on the tool runner | M21, M22, 2026-11-24, M25 | HLD-003, HLD-023, HLD-101, HLD-102, HLD-111, HLD-132, HLD-134 |
| LLD-033 | Chat and explanation: the conversation, the services that store a turn, the streamed routes, the read-back | M22, M25 | HLD-023, HLD-038, HLD-039, HLD-062, HLD-115, HLD-132, HLD-133 |
| LLD-034 | Assistant drawer and « Approfondir »: the stream client, the drawer's lines, Markdown, the drawer in the Shell, the explanation card | M23 | HLD-038, HLD-074, HLD-115, HLD-132, HLD-133 |
| LLD-035 | Gmail and Jira sources, the `SourceConnector` contract, channels on and off, a channel down set aside in analysis and in « analyse now » | M24, M25, M27 | ARC-005, ARC-010, HLD-010, HLD-030, HLD-034, HLD-050, HLD-091, HLD-106 |
| LLD-036 | The drawer's history: past chats listed, renamed, reopened; a cut turn kept as interrupted | M26, M25 | HLD-059, HLD-062, HLD-074, HLD-092 |
| LLD-037 | Review fixes: prompts without names, one way to tell an error, one refusal table, one home per helper, every request's outcome, failed turns stored, one read path for the chat and the screens | M25 | HLD-013, HLD-015, HLD-050, HLD-062, HLD-090, HLD-114, HLD-132, HLD-134 |
| LLD-038 | The portal ↔ API contract (typed command answers, the « analyse now » toast, the broken-screen boundary) and the navigation (the PO's menu, the PO's name, the rulebooks without a persona) | M27, 2026-11-24 | HLD-015, HLD-062, HLD-070, HLD-109 |
| LLD-039 | The nightly AI review: reviewer agent, rules in code, service and step, settings, the overview's last review, the « Qualité des agents » card; its verdicts in the reviewer's `ai_call` row | M28 | HLD-070, HLD-090, HLD-102, HLD-103, HLD-113, HLD-114, HLD-135 |

### Gaps

- Not built yet, by the part planned for it. HLD-003 is met for the analyst, the prioritizer, the writer, the assistant and the reviewer (LLD-017, LLD-021, LLD-027, LLD-032, LLD-039). Assistant built in M21 to M23, its history in M26 (LLD-032 to LLD-034, LLD-036: HLD-023, HLD-038, HLD-039, HLD-074, HLD-092, HLD-115, HLD-132, HLD-133, HLD-134; HLD-056 dropped); the API's admin routes (HLD-062 in part). HLD-085 (switches) is built for the automatic drafts as a setting (§13); its admin screen comes with HLD-073. Portal, next step: HLD-073, HLD-075, HLD-076 (Admin, Suivi IA panel, Feedbacks; Feedbacks and Administration are out of the navigation until built, the latter's entries greyed in the PO's menu, LLD-038; HLD-072 built in M20, LLD-031; HLD-074, the drawer, built in M23, LLD-034; HLD-075 built in part: the refresh and today's cost), HLD-034 (the feedback's link: shown in the dashboard's theme panel and in the item panel's quotes, « Ouvrir l'original »; the list comes with Feedbacks), HLD-085, HLD-086, ARC-006, ARC-007, ARC-008, ARC-104 (the plan: ROADMAP §1, RMP-001 to RMP-005).
- Set up by hand on the host, no module: ARC-002, ARC-102 (TEST_BOOK, hand checks of M0).
- Policies with no module of their own, checked at review: HLD-005, HLD-006, HLD-111, HLD-112, HLD-117, HLD-118, ARC-106, ARC-108.
