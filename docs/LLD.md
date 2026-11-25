# PO Partner — Low-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 2.0, 2026-11-25. Modules, functions, schemas, configuration, error handling and runtime details, one section per module, marked with the module that built it. Each section is an item, `LLD-0nn` for section n, and names under its heading the HLD and ARC items it builds; the product design is in the HLD, the infrastructure in ARCHITECTURE.

## 1. Project

- `code/`: Python project root, backend Docker build context, deploy root. Holds `pyproject.toml`, `uv.lock`, `compose.yaml`, `.env.example`, `backend/` (the package), `portal/` (own npm project and build context, §26), `scripts/`, `tests/`. Outside: `docs/`, `CLAUDE.md`, `JOURNAL.md`, and the unversioned `plans/` and `private/` (secrets). Paths below are relative to `code/`.
- Project `po-partner`, Python `>=3.12,<3.13`, build backend hatchling; package `backend` importable from the root (`python -m backend.scheduler`, `python -m backend.api`).
- Dependencies: `uv lock` in `code/` on the Mac (the only Mac-side step besides editing and linting); the image runs `uv sync --frozen`.

| Dependency | Why | Since |
| --- | --- | --- |
| `sqlmodel` | tables, queries (SQLAlchemy 2, pydantic) | M1 engine, M2 tables |
| `psycopg[binary]` | Postgres driver, bundled libpq | M1 |
| `pydantic-settings` | configuration from the environment | M1 |
| `httpx` | Airtable and Jira sources' HTTP client | M3; M24 Jira |
| `anthropic` (2.10) | Claude SDK, called directly (HLD-101); own HTTP client `httpx2` | M5 |
| `fastapi`, `uvicorn` | the api process (HLD-062), its server | M12 |
| `pytest`, `ruff` (dev group) | tests; lint, import order, format, docstrings | M1 |

- Quality: ruff, line length 100 (formatter); rules `E F I B UP N D`, plus `CPY001` (preview, selected explicitly; CLAUDE.md rule 11's copyright line, hence `E501` at 110); Google docstrings, checked (CLAUDE.md rule 7); `D` relaxed under `tests/`. Lint and format: from `code/` on the Mac before a deploy; in the image on the server, `ruff check --no-cache` (`/app` is read-only, §7).

## 2. Backend module layout

*HLD-013*

| Layer | Module | Status |
| --- | --- | --- |
| package | `backend/__init__.py` | M1; docstring names the seven layers |
| configuration | `backend/config.py` | M1 |
| logging | `backend/logging_config.py` | M1 |
| errors | `backend/errors.py` | M25: error text wherever stored or shown (§37) |
| `api` | `backend/api/__main__.py`, `app.py`, `dependencies.py`, `routes_read.py`, `routes_command.py`, `routes_chat.py` | M12; M15 portal routes; M17 writer routes; M22 chat routes, streamed (§33); M25 refusal table in `app.py` (§37); M27 typed command answers (§38) |
| `scheduler` | `backend/scheduler/__main__.py`, `loop.py` | M1 plumbing check; M8 loop; M28 review step (§39) |
| `services` | `backend/services/ingest.py`, `analyse.py`, `backlog.py`, `prioritise.py`, `ranking.py`, `override.py`, `write_story.py`, `validate_story.py`, `chat.py`, `explain.py`, `review.py` | M4 ingest; M7 analyse; M9 starting backlog; M11 prioritise, ranking, override; M17 write story; M20 « Validation PO » (§31); M22 chat, explain (§33); M28 nightly review (§39) |
| `agents` | `backend/agents/runtime.py`, `analyst/`, `prioritizer/`, `writer/`, `assistant/`, `reviewer/` | M5 runtime; M6 analyst, M10 prioritizer, M16 writer, M28 reviewer (§39), each `prompt.md`, `schema.py`, `agent.py`; M21 assistant: `prompt.md`, `tools.py`, `agent.py` (§32) |
| `domain` | `backend/domain/enumerations.py`, `pseudonym.py`, `cost.py`, `text.py`, `scrub.py`, `guardrails.py`, `merge.py`, `trends.py`, `scoring.py`, `estimate_guardrails.py`, `backlog_edits.py`, `decisions.py`, `evidence.py`, `story_rules.py`, `story_readiness.py` (M20), `story_guardrails.py`, `story_markdown.py`, `sprints.py` (M19), `trade_offs.py`, `confirmation.py` (M21), `review.py` (M28) | M2 enumerations shared across layers (channels, statuses, outcomes, effort levels, feature kinds, origins, decision kinds, story triggers, closed statuses, planned sprint, card status, conversation kinds); M4 customer key; M5 call cost; M7 text comparison, scrub, guardrails, merge, trends; M10, M11 scoring, estimate guardrails; M15 PO edits, « À décider »; M17 evidence summary, story rules and size, story guardrails, Markdown; next sprint's cards (§30); M21 confirmation gate; M28 review rules (§39) |
| `repository` | `backend/repository/database.py`, `tables.py`, `settings.py`, `ingest_queries.py`, `analyse_queries.py`, `scheduler_queries.py`, `feature_queries.py`, `locks.py`, `read_models.py`, `overview_read_model.py`, `backlog_read_model.py`, `story_queries.py`, `story_read_model.py`, `conversation_read_model.py` | M1 engine; M2 tables, lifecycle, settings store; M4, M7, M8 ingest, analyse, scheduler queries; M11 feature queries, advisory locks; M12 read models; M15 dashboard and backlog read models; M17 story queries, read model; M22 conversation read model; M25 shared helpers (§37); queries per module |
| defaults | `backend/defaults/` | M2 `settings.json`; M6 `rulebooks/product-context.md`, `analysis-rules.md`; M9 `starting_backlog.json`; M10 `rulebooks/judgement-rules.md`; M16 `rulebooks/story-standards.md`. Seeded into `settings` at start; the scheduler loads the backlog |
| `sources` | `backend/sources/source_item.py`, `airtable.py`, `gmail.py`, `jira.py`, `connectors.py` | M3 `SourceItem`, `FetchResult`, `SourceError`, Airtable connector; M12 `connectors_from(config)`, shared by both processes; M24 `SourceConnector` protocol, Gmail and Jira connectors (§35); M25 one timeout (§14) |

Each layer's `__init__.py` says what it owns and never does (HLD-013). `config.py`, `logging_config.py`, `errors.py` sit at the package root, outside the seven layers; any layer may import them.

## 3. Configuration (`backend/config.py`)

*ARC-010 · ARC-016 · HLD-091*

`Config` (pydantic-settings, environment only) and `load_config()`; not `Settings`, the product table's name (HLD §8.2). No other module reads `os.environ`.

| Key | Type | Default | Read by | Set where |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | `PostgresDsn` | required | both processes | `compose.yaml`, from `POSTGRES_PASSWORD` |
| `LOG_LEVEL` | `DEBUG` `INFO` `WARNING` `ERROR` | `INFO` | both | `.env` |
| `AIRTABLE_TOKEN`, `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE_ID` | `SecretStr`, str, str (`tbl...`: table id, not name; used in the API path and record links) | empty: Airtable off (M24) | both (ingest, analyse; the api via « analyse now ») | `.env`; the token until the encrypted `settings` table (admin part, RMP-003) |
| `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `GMAIL_SUBJECT_FILTER` | str; `SecretStr` (Google app password, 16 letters, 2-step verification on); plain ASCII words (`TASKFLOW`) | empty: Gmail off, so a whole mailbox is never read | both (M24) | `.env` |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | str, str, `SecretStr` (classic API token, not « with scopes », expiring after the demo), str (`SUP`) | empty: Jira off | both (M24) | `.env` |
| `PSEUDONYM_SECRET` | `SecretStr`, ≥ 32 characters | required | scheduler (ingest) | `.env`: `openssl rand -hex 32`; never changed once data exists, or every customer gets a new key |
| `ANTHROPIC_API_KEY` | `SecretStr` (Console key) | required | both (agent calls) | `.env`; handed to the SDK by `create_claude_client` |
| `SCHEDULER_INTERVAL_SECONDS` | positive int | 60 | scheduler (M8) | `.env` through `compose.yaml` (§8); 15 for the PoC review (ARC-016) |
| `API_HOST`, `API_PORT` | str, positive int | `0.0.0.0`, 8000 | api (M12) | defaults; port reachable inside the network only |

A missing or invalid value raises pydantic's `ValidationError` at start: non-zero exit with traceback, never running on defaults. Exception: empty channel keys turn their channel off (M24, HLD-091, §35).

## 4. Logging (`backend/logging_config.py`)

*ARC-015 · HLD-004 · HLD-113*

`configure_logging(level)` replaces the root handlers with one stdout handler and a `JsonFormatter`; a second call never duplicates lines. One record, one JSON line:

```json
{"time": "2026-11-18T16:54:14.088+00:00", "level": "INFO", "logger": "backend.scheduler", "message": "database reachable"}
```

Fixed fields `time` (UTC, milliseconds), `level`, `logger`, `message`; then each `extra=` key; then `exception` if attached. Log identifiers and counts, never customer text (HLD §8.1). An `extra` key reusing a `LogRecord` attribute name (`process`, `name`, `module`, ...) makes the standard library raise `KeyError` at the call site. Guard (M5): the SDK's logger `anthropic` logs every request, prompt included, at DEBUG, so `configure_logging` keeps it at INFO or above whatever `LOG_LEVEL` says; at INFO the SDK's HTTP client logs only URL and status.

## 5. Database access and lifecycle (`backend/repository/database.py`)

*ARC-013 · ARC-110 · HLD-014*

- `create_engine_from(config)`: the process-wide engine, `pool_pre_ping=True` (a Postgres restart between runs costs a reconnect, not a failed run).
- `check_connection(engine)`: `select 1`; raises if unreachable.
- `session_scope(engine)`: the unit of work; commit on success, rollback on any error, always closed. `OpenSession` (M25), defined only here, types a factory of such units; taken by the scheduler loop, the assistant's tools, the chat service and routes, and the API's `open_session`.
- `prepare_database(engine, defaults_dir)`: creates missing tables (`SQLModel.metadata.create_all`), then seeds missing defaults, under session-level advisory lock `7_410_001` so processes starting together never race on `CREATE TABLE`. Idempotent; returns the number of settings seeded. Both processes call it at start.

## 6. Scheduler entry point (`backend/scheduler/__main__.py`)

*ARC-001 · ARC-101 · HLD-012 · HLD-107*

`main(stop=None) -> int`: load config, configure logging, build the engine, `prepare_database`; log `database ready` with `settings_seeded`; run the loop (§19) until `stop` is set; exit 0. Without `stop`, SIGTERM (docker stop) and SIGINT set it. On `SQLAlchemyError`: log `database not ready` with the exception, exit 1.

## 7. Image (`backend/Dockerfile`)

*ARC-001 · ARC-009*

`python:3.12-slim` (minor pinned); uv copied from `ghcr.io/astral-sh/uv:0.13.9`, the version that made the lock; two `uv sync --frozen` layers (dependencies, then package), uv cache on a BuildKit cache mount (wheels not baked in); bytecode compiled; `PYTHONUNBUFFERED`, `PYTHONDONTWRITEBYTECODE`; non-root user `app` (uid 10001), `/app` read-only to it; `PATH` on `/app/.venv/bin`. Dev group installed: tests run in this image. Build context `code/`.

## 8. Compose services (`compose.yaml`)

*ARC-001 · ARC-003 · ARC-004 · ARC-014 · ARC-101 · ARC-103 · ARC-105 · ARC-107 · ARC-111*

| Service | Image | Command | Restart | Memory | Ports | Needs |
| --- | --- | --- | --- | --- | --- | --- |
| `postgres` | `pgvector/pgvector:pg16` | postgres | unless-stopped | 512 MiB | none published | — |
| `scheduler` | `po_partner-backend` (built) | `python -m backend.scheduler` | unless-stopped; `stop_grace_period: 120s` lets a run with two Claude calls end | 768 MiB | none | `postgres` healthy |
| `api` | same image | `python -m backend.api` | unless-stopped | 512 MiB | 8000 inside the network only; healthcheck `GET /health` every 30 s | `postgres` healthy |
| `test` | same image, profile `test` | `pytest` | — | 768 MiB | none | `postgres` healthy; `./tests` mounted read-only |
| `portal` | `po_partner-portal` (built from `./portal`, §26) | nginx | unless-stopped | 64 MiB | `127.0.0.1:8300` and `${PORTAL_TAILNET_ADDRESS}:8300` → 8080 (ARC-111); healthcheck `wget /` every 30 s | `api` started |

`DATABASE_URL` is derived once, in an anchor, from `POSTGRES_PASSWORD` (`${VAR:?}` fails loudly); `LOG_LEVEL` and `SCHEDULER_INTERVAL_SECONDS` default to `INFO` and 60. Project and network `po_partner`, volume `po_partner_pgdata`.

## 9. Deploy loop (`scripts/deploy.sh`)

*ARC-012*

Reads `DEPLOY_SSH`, `DEPLOY_SSH_KEY`, `DEPLOY_PATH` from `../private/.env`. Refuses a missing workspace, or one neither empty nor ours (no `compose.yaml`). Rsyncs `code/` as a mirror (`--delete`) minus `.venv`, `node_modules`, `dist`, caches and `.DS_Store`; the server's `.env` is protected, never written by the script. Then over SSH: `docker compose build`, `docker compose stop scheduler` (no analysis beside the tests, M8), `docker compose run --rm test`, `docker compose up -d`, `docker compose ps -a`. A failing test restarts the previous scheduler (`docker compose start scheduler`, old image) and stops before `up`.

## 10. Tests layout

*ARC-012 · ARC-109*

Two families. `tests/automatic/`, the build's, grows with each module: `unit/` (pure functions, configuration), `contract/` (the compose Postgres; sources on recorded responses), `live/` (real sources, on demand), `evals/` (agent evaluation sets, with the dataset part; on demand, cost money). `tests/functional/` is the owner's; the build never writes there. `pytest` runs `unit` and `contract` (`testpaths`) and gates every deploy; `pytest tests/automatic/live` or `.../evals` by explicit path. Everything runs in the image on the server, by hand with `docker compose run --rm test [path]`; `-p no:cacheprovider` (`/app` is read-only, §7). Per-test details: TEST_BOOK.

## 11. Error handling conventions

*HLD-030 · HLD-031 · HLD-032 · HLD-078 · HLD-090*

- Configuration errors fail loudly at process start.
- Scheduler start (M1, M2): database cannot be prepared → exception logged, exit 1 (§6).
- `MissingSettingError` (a `KeyError`): an absent settings key is read (defaults not seeded, or key removed). Never a silent default.
- Ingest (M4) catches nothing: `SourceError` raised before any write; any other error rolls back in the caller's `session_scope`. Rows and cursor unchanged; the next run retries.
- Claude calls (M5) never raise on what the API answers: a refusal, truncated answer, answer outside the schema or `anthropic.APIError` after the SDK's retries → outcome on the returned `ai_call` row (§16); the calling service decides. Wrong agent settings raise `ValidationError` before any request; other exceptions are bugs and propagate.
- Guardrails (M7) never raise on an answer: what breaks a rule is dropped or emptied, and counted (§18).
- Analyse (M7), attempts per feedback: `error` outcome 0; refused, cut or invalid answer 1 for each feedback of the batch; feedback missing from a usable answer 1; at `analysis.max_attempts` the feedback is `failed`. `SourceError` while re-reading: that channel set aside for the run, its feedbacks untouched (M24, §35). An exception after the `ai_call` commit propagates; the caller's `session_scope` rolls back the merge.
- Error text (M25, `backend/errors.py`, §37): an error stored or shown (run errors, `ai_call` row, tool answer, `SourceError`) is its class and message, ≤ 300 characters (`ERROR_MAX_CHARS`); a validation error says where it failed, never its values.
- Scheduler loop (M8): a raising step is logged with its traceback and recorded on the run as `<step>: ` plus its error text; later steps still run; the run ends `failed`. A run that cannot start or finish (database unreachable) is logged and skipped; the loop never stops on an error.
- Prioritise (M11), as analyse, per item: `error` 0; refused, cut or invalid answer 1 for each item of the batch; estimate refused by the guardrails 1; at `prioritization.max_attempts` the item is left out until new evidence arrives.
- Override (M11, M15): `InvalidEditError`, `FeatureNotFoundError` as for backlog edits; nothing written.
- API (M12): `404` unknown item; `422` invalid override or request body; `409` command lock held; `503` from `/health` when the database does not answer; other exceptions `500`, the request's unit of work rolled back. No route converts a refusal: services raise their own errors; `REFUSALS` in `api/app.py` gives each its status and detail, once for all routes (§37). The busy command's `409` and `/health`'s `503` stay in their routes.
- Backlog edits (M15, M19), raised before any write. `InvalidEditError` (`ValueError`, `backend/domain/backlog_edits.py`; API `422`): value off its scale; unknown input; input set and given back at once; nothing to give back; ended sprint; actual points without « livré » or off the effort scale; roadmap item given anything but its points, sprint, status and actual points; a set naming an item twice. `FeatureNotFoundError` (`LookupError`, same module; `404`): unknown item. `DuplicateItemError` (`backend/services/backlog.py`, `409`): roadmap item whose kind and normalised title exist.
- Write story (M17), before any call or write: `FeatureNotFoundError` (`404`) for an unknown item, `InvalidStoryRequestError` (`ValueError`, `422`) for a closed one (discarded or delivered). Story rules that do not fit together raise `ValidationError` when read, before any call. The writer's answer never raises: a refusal, cut answer, answer outside the schema, API error or story the guardrails refuse is an outcome on the `ai_call` row and in the result (§28). An automatic draft storing no story counts one attempt on the item, unless the outcome is `error`; a stored story resets the count; at `stories.max_attempts` no automatic draft until a story is stored; a command counts none.
- Assistant (M21, M22, M25): a tool's refusal is an error result Claude can correct (§32). A turn that fails, is cut by a closed stream or breaks on our side is stored with its reason, best effort (a failure to store is logged); Claude's history untouched, proposals cleared (§33).
- Review (M28): a failed reviewer call is a failed `ai_call` row; a later run the same day retries, ≤ `review.max_attempts_per_day` calls a day (§39).
- Later modules add their rules here.

## 12. Schema (`backend/repository/tables.py`, M2)

*HLD-051 · HLD-052 · HLD-053 · HLD-054 · HLD-055 · HLD-057 · HLD-058 · HLD-059 · HLD-060 · HLD-061 · HLD-077 · HLD-108*

Conventions: UUID v4 primary keys generated in Python (`id`); timestamps `timestamptz` in UTC (`utc_now()`); enumerations `StrEnum` in code (`backend/domain/enumerations.py`, importable by every layer), `varchar(32)` in the database; documents owned by another module `jsonb`. Keys and purposes: HLD §8.2; who writes each table: its class docstring.

| Table | Columns (type) | Constraints |
| --- | --- | --- |
| `customer` | `id` uuid, `key` varchar, `segment` varchar?, `tier` varchar?, `first_seen_at`, `last_seen_at` timestamptz | PK `id`; unique `key` |
| `feedback` | `id`, `customer_id` uuid, `source` varchar (`airtable` `gmail` `jira`), `source_ref` varchar, `link` varchar?, `received_at`, `written_at` timestamptz, `language` varchar?, `status` varchar (`ingested` `analysed` `failed`), `analysis` jsonb?, `analysis_attempts` int, `ingested_at`, `analysed_at`? timestamptz | PK `id`; FK `customer_id` (indexed); unique (`source`, `source_ref`) `feedback_source_ref_unique` |
| `theme` | `id`, `name` varchar, `description` varchar?, `trend` varchar (`new` `rising` `stable` `declining`), `counts_by_week` jsonb, `created_at`, `updated_at` | PK `id`; unique `name` |
| `feedback_theme` | `feedback_id`, `theme_id` uuid | PK both; FKs |
| `feature` | `id`, `theme_id` uuid?, `kind` varchar (`feature` `bug`), `origin` varchar (`roadmap` `feedback`), `target_sprint` int? (M19: sprint the PO planned it into; null: unplanned), `actual_points` int? (M19: points it took, once delivered), `title`, `description`?, `status` varchar (`candidate` `selected` `discarded` `delivered`; the last two close the item: `CLOSED_STATUSES`, M18), `rice` jsonb? (roadmap item: only `effort`, the PO's points, locked, M18), `score` float?, `rank` int?, `previous_rank` int?, `rank_changed_at`?, `moscow` varchar? (`must` `should` `could` `wont`), `moscow_rationale`?, `moscow_locked` bool, `moscow_by_agent` varchar?, `risks`, `dependencies` jsonb, `prioritization_attempts`, `story_attempts`, `evidence_count` int, `evidence_changed_at`?, `prioritised_at`?, `explanation` varchar?, `explained_at`? (M22: latest deeper « Pourquoi ? » and its date, HLD-133; added by hand), `created_at`, `updated_at` | PK `id`; FK `theme_id` (indexed) |
| `feature_feedback` | `feature_id`, `feedback_id` uuid, `quote` varchar?, `created_at` | PK both; FKs |
| `story` | `id`, `feature_id` uuid, `version` int, `trigger` varchar (`automatic` `command`), `instruction` varchar?, `content` jsonb, `ai_call_id` uuid, `created_at`, `validated_by_po_at` timestamptz? (M20: « Validation PO »; added by hand: `ALTER TABLE story ADD COLUMN validated_by_po_at timestamptz`) | PK `id`; FKs `feature_id` (indexed), `ai_call_id`; unique (`feature_id`, `version`) `story_version_unique` |
| `scheduler_run` | `id`, `started_at`, `finished_at`?, `status` varchar (`running` `ok` `failed`), `counts` jsonb, `errors` jsonb | PK `id` |
| `ai_call` | `id`, `scheduler_run_id` uuid?, `agent`, `model`, `effort`?, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` int, `cost_usd` numeric(12,6), `latency_ms` int, `outcome` varchar (`ok` `error` `refusal` `invalid_output`), `error` varchar?, `output` jsonb?, `created_at`, `conversation_id` uuid? (M22: an assistant request's conversation; added by hand) | PK `id`; FKs `scheduler_run_id` (indexed), `conversation_id` (indexed, `ai_call_conversation_id_fkey`) |
| `conversation` | `id`, `kind` varchar (`chat` `explanation`), `feature_id` uuid? (an explanation's item), `title` varchar? (the PO's name for a chat, M26, §36), `messages` jsonb (Claude's history, every block), `transcript` jsonb (one `TurnView` per turn), `pending_confirmations` jsonb (`{tool, input}`), `created_at`, `updated_at` (M22, §33) | PK `id`; FK `feature_id` (indexed) |
| `source_cursor` | `source` varchar, `cursor` varchar?, `updated_at` | PK `source` |
| `settings` | `key` varchar, `value` jsonb, `version` int, `updated_at` | PK `key` |

`?` marks a nullable column. `feature.risks`, `feature.dependencies`: lists of strings. `feature.rice`: one entry per input (`reach`, `impact`, `confidence`, `effort`) with `value`, `rationale`, `locked`, and `agent_value`, the agent's value kept while the PO's is locked; the domain owns its schema (M10, M11, M15). Attempt counters `feedback.analysis_attempts`, `feature.prioritization_attempts`, `feature.story_attempts`: §11. `feedback.analysis`: the guarded analysis, without its batch ref (§18). `feedback.written_at`: the author's date when the source carries one, else `received_at`. Loaded rows hold enumeration columns as `str`; code needing the type converts once (`Source(row.source)`). No migration tool (ARC-110): `create_all` builds every column on a fresh volume; a column « added by hand » went into the live database by `ALTER TABLE` to keep the demo data (ARC-013); earlier schema changes recreated the volume (TST-117). `story.content`: the guarded `StoryDraft` (§27); its size is derived when read, never stored (§28). `ai_call.output`: what the calling service kept (§16); the reviewer's is the nightly review itself, with no table of its own (M28, §39, HLD-135).

## 13. Settings store (`backend/repository/settings.py`, M2)

*ARC-011 · HLD-060 · HLD-075 · HLD-080 · HLD-082 · HLD-084 · HLD-110*

- `read_setting(session, key)`: the value, or `MissingSettingError`.
- `read_rulebook(session, name)`: the same for `rulebook.<name>` (M6).
- `write_setting(session, key, value)`: inserts, or replaces the value with `version + 1` and a new `updated_at`; for the admin screen (not built, RMP-002) and the tests. Only the admin screen and the seeder write settings.
- `seed_default_settings(session, defaults_dir)`: inserts absent keys from `backend/defaults/settings.json` and one `rulebook.<name>` per `backend/defaults/rulebooks/<name>.md`; never touches a present key, so the PO's edits survive restarts.
- `load_defaults(defaults_dir)`: `settings.json` plus one `rulebook.<name>` per rulebook file. `read_scales(session)` (M15, §22), `read_calendar(session)` (M19, §29) and `read_trend_rule(session)` (M25: `trend.window_weeks` and `trend.min_change` as a `TrendRule`, for analyse and the themes read) read and validate their settings.

| Key | Default | Consumer |
| --- | --- | --- |
| `analysis.batch_size` | 30 (about 430 output tokens per feedback, measured: 40 would pass the analyst's 16 000) | analyse service (M7) |
| `model_prices` | USD per million tokens, `input` `output` `cache_read` `cache_write`: `claude-opus-5-5` 4, 20, 0.20, 5; `claude-opus-5` 5, 25, 0.50, 6.25 (Anthropic's price list; cache writes at the 5-minute rate) | agent runtime (M5) |
| `agent.<name>` | `{"model", "effort", "max_tokens", "fallback_model"}`, seeded by the agent's module | agent runtime (M5) |
| `agent.analyst` | `claude-opus-5-5`, `medium`, 16 000, `claude-opus-5` | analyst (M6) |
| `analysis.max_attempts` | 3 (§11), then `failed` | analyse service (M7) |
| `guardrails.quote_max_chars`, `guardrails.max_highlights` | 200, 5 | guardrails (M7) |
| `guardrails.free_mail_domains` | 25 public mail domains (`gmail.com`, `orange.fr`, ...): an address there names no company | scrub (M7) |
| `trend.window_weeks`, `trend.min_change` | 2, 2 | trends (M7) |
| `agent.prioritizer` | as `agent.analyst` | prioritizer (M10) |
| `prioritization.batch_size`, `prioritization.quotes_per_item`, `prioritization.max_attempts` | 10, 3, 3 (§11) | prioritise service (M11) |
| `scoring.scales` | `reach_max` 2000 (whole numbers from 0); `impact` 0.25, 0.5, 1, 2, 3; `confidence` 0.5, 0.8, 1; `effort` 1, 2, 3, 5, 8, 13, 21 (story points) | prioritizer, guardrails, override, scoring (M10, M11) |
| `planning.sprint_capacity_points` | 40 | prioritizer, capacity (M10, M11) |
| `rulebook.judgement-rules` | French: how to choose on each scale, MoSCoW, evidence rules, rationales, the recommendation; no number a setting holds | prioritizer (M10), assistant (M21, M22), reviewer (M28) |
| `rulebook.product-context` | French: Taskflow, its plans, the PO, the two squads (capacity in `planning.sprint_capacity_points`), the form's roles and product areas, quarter goals (invented placeholders), constraints. The agents' only source for the product's name and squads; prompts name neither (M25, §37) | analyst (M6), prioritizer (M10), writer (M16), assistant (M21), reviewer (M28) |
| `rulebook.analysis-rules` | French: theme naming, the six request kinds, urgency, what makes one candidate, quotes, the trend rule in words without its numbers (M7) | analyst (M6), reviewer (M28) |
| `planning.roadmap_share` | 0.5: the roadmap's share of sprint capacity, a marker, never checked (M18, BRD-210) | next sprint's capacity (§29) |
| `planning.sprint_length_days`, `planning.reference_sprint_number`, `planning.reference_sprint_start` | 14 days (HLD-127); 12; « 2026-11-16 », that sprint's first day. Together: every sprint's dates and today's sprint (M19) | calendar (§29) |
| `planning.velocity_sprints` | 3 ended sprints in the record and the velocity (M19, BRD-170) | planning view (§29) |
| `portal.refresh_seconds` | 10: how often each screen reads again | portal, via the overview (M15) |
| `portal.stale_after_runs`, `portal.max_decision_cards`, `portal.workspace` | 3 missed scheduler intervals, then « À jour » turns « En retard » and « À décider » says so; 5 cards at most in « À décider »; `{"product": "Taskflow", "po_name": "Alexis"}`, the names the portal greets (§38) | overview (M15) |
| `agent.writer` | `claude-opus-5-5`, `low` (13 to 17 s for a first story; `medium` took 32 s, over BRD-302, §27), 16 000, `claude-opus-5` | writer (M16) |
| `stories.criteria_range` | `{"min": 3, "max": 6}` acceptance criteria per story (BRD-121) | writer (M16), story guardrails (M17) |
| `stories.size_by_points` | `{"XS": 1, "S": 3, "M": 5, "L": 8, "XL": 21}`: most points per T-shirt size, on the effort scale; sorted smallest first when read, as `jsonb` loses key order (§28) | writer (M16), size (M17) |
| `stories.split_sizes` | `["L", "XL"]`: sizes whose story needs a split suggestion (BRD-123) | writer (M16), story guardrails (M17) |
| `stories.auto_draft`, `stories.auto_per_run`, `stories.max_attempts` | `true` (automatic drafts on, BRD-126); 1 automatic draft per scheduler run at most; 3 (§11) | draft step (M17) |
| `stories.quotes_per_item` | 3 quotes shown to the writer | write story (M17) |
| `stories.quick_instructions` | `["Découpe en deux", "Mobile seulement", "Sans dépendances"]`: one-click instructions for a new version on the story page (BRD-124) | story read model (M20, §31) |
| `rulebook.story-standards` | French: format, criteria rules, INVEST, what drives points, five reference stories with points (invented, none from the starting backlog or dataset), split rules, definition of ready, bug stories; no number a setting holds | writer (M16), reviewer (M28) |
| `agent.assistant` | `claude-opus-5-5`, `low`, 16 000, `claude-opus-5` | assistant (M21, M22) |
| `assistant.max_tool_rounds` | 8 requests in one turn at most | chat, explain (M22) |
| `assistant.message_max_chars` | 2 000: longest message the chat takes | chat (M22) |
| `assistant.conversation_title_max_chars` | 80: longest name the PO gives a chat | chat (M26, §36) |
| `assistant.explanation_question` | French, the PO's question behind « Approfondir »: compare the item with its neighbours, what weighs for and against each, whether the evidence is thin | explain (M22) |
| `agent.reviewer` | as `agent.assistant` (8 000 tokens cut the first review: thinking counts as output, §39) | reviewer (M28) |
| `review.hour_utc`, `review.max_attempts_per_day`, `review.max_outputs_per_agent`, `review.note_max_chars` | 2: the UTC hour from which the day's review is due; 3 reviewer calls a day, whatever their outcome; 5 outputs of one agent per review at most, most recent first; 200: a verdict's note, cut in code | review service (M28) |
| `review.flag_below` | 4: a verdict scored below it shows under its agent on the card | overview (M28) |

Each module adds the keys it consumes, with their defaults. The rulebooks say « le PO » (§38).

## 14. Sources (`backend/sources/`, M3)

*ARC-005 · HLD-010 · HLD-030 · HLD-106*

`source_item.py`: the source–flow A contract. Gmail, Jira, the `SourceConnector` protocol, channels on and off: §35 (M24).

- `SourceItem` (frozen): `source`, `source_ref`, `received_at`, `written_at` (author's date, if known; M7), `link`, `plan`, `role`, `area`, `nps_score`, `author`, `email`, `text`. Dates timezone-aware, validated. `author`, `email`, `text` excluded from `repr` and `str`: never in logs or exceptions.
- `FetchResult(items, next_cursor)`.
- `SourceError(source, status, message)`: HTTP status (`None`: network failure), the source's message (≤ 300 characters, §37), never a record. Retry: the next scheduler run.
- `SOURCE_TIMEOUT_SECONDS` (30, M25): per request, all three sources.

### Airtable (`airtable.py`)

- `AirtableSource(token, base_id, table_id, client=None)`: endpoint `/v0/{base}/{table}`, link `https://airtable.com/{base}/{table}/{record}`, Bearer header, timeout `SOURCE_TIMEOUT_SECONDS`; injectable `httpx.Client` (offline tests: `MockTransport`).
- `fetch_since(cursor)`: `pageSize=100`, sort `created_time` ascending, filter `NOT(IS_BEFORE({created_time}, 'cursor'))` given a cursor; follows `offset` until absent; `next_cursor` = last `createdTime`, else the input cursor. Inclusive: ingest drops the repeat on `(source, source_ref)`; `IS_AFTER` would skip same-millisecond records (the five samples share one `createdTime`).
- `fetch_by_refs(refs)`: `OR(RECORD_ID() = '...')`, chunks of 50; empty list: no request.
- Mapping: record `id` → `source_ref`, `createdTime` → `received_at`; `written_on` (optional date, off the form, demo dataset; M7) → `written_at`, midnight UTC; `author_name` → `author`, `comment` → `text`; `email`, `plan`, `role`, `area`, `nps_score` keep their names. Field names: module constants, the contract `scripts/airtable_bootstrap.py` creates.
- Errors: non-200 or `httpx` error → `SourceError`, 429 too (5 requests/second per base). Formula value with a quote or backslash → `ValueError`, before any request.
- `AirtableSource.source` names the channel: ingest finds its cursor even when nothing returns.

## 15. Ingest (M4)

*HLD-004 · HLD-030 · HLD-050 · HLD-052 · HLD-119*

### Customer key (`backend/domain/pseudonym.py`)

`customer_key(secret, *, source, source_ref, email, author)`: hex HMAC-SHA256 (64 characters), key `PSEUDONYM_SECRET`, over the first identity present:

| Case | Value hashed |
| --- | --- |
| email | `email:<normalised email>` |
| else name | `author:<normalised name>` |
| else | `anonymous:<source>:<source_ref>`: each anonymous item its own customer |

Normalised: NFKC, trimmed, case-folded; blank = absent. Labels separate a name written like an email from that email.

### Service (`backend/services/ingest.py`)

`ingest_source(session, connector, pseudonym_secret) -> IngestResult`:

1. Read the `connector.source` cursor; commit (no transaction across network calls).
2. `connector.fetch_since(cursor)`.
3. Skip items stored or repeated in this fetch (`already_known`) and blank comments (`skipped_blank`).
4. Oldest first: find or create the `customer`, add the `feedback` (status `ingested`; `written_at` = item's `written_at`, else `received_at`; M7).
5. Write a moved cursor, commit, log one line of counts.

`IngestResult(fetched, stored, already_known, skipped_blank, busy)`; `fetched` sums the next three. Rows and cursor share a transaction; unique `(source, source_ref)` is the backstop.

Customer: `tier` = `plan`, `segment` = `role`; newer non-empty values win. `first_seen_at`, `last_seen_at` from `written_at` (M7). Holds the ingest lock (§22, `7_410_004`), as « analyse now » ingests too; held elsewhere → `IngestResult(..., busy=True)`, zero counts. The scheduler (§19) calls it in its unit of work, connector from `connectors_from(config)`.

### Queries (`backend/repository/ingest_queries.py`)

`read_cursor`, `write_cursor`, `stored_source_refs`, `find_customer`.

## 16. Agent runtime (M5)

*ARC-005 · ARC-017 · HLD-057 · HLD-090 · HLD-101 · HLD-103 · HLD-110 · HLD-120*

### Settings (`backend/agents/runtime.py`)

- `AgentSettings` (frozen, validated): `agent`, `model`, `effort` (`Effort`: `low` `medium` `high` `xhigh` `max`), `max_tokens` (positive), `fallback_model`, `prices` (price table). Unpriced model or fallback: refused.
- `load_agent_settings(session, agent)`: reads `agent.<agent>`, `model_prices` (§13); the caller commits before the call.
- `create_claude_client(config)`: one `anthropic.Anthropic` per process, key from `Config`; SDK defaults: 2 retries with backoff (408, 409, 429, 5xx, connection errors), 10-minute timeout.

### Call (`call_agent`)

`call_agent(client, settings, system_blocks, user_content, output_schema) -> AgentResult[T]`; `AgentResult`: `output` (typed, `None` unless `ok`), `ai_call` (`AiCall` row, in no session).

Request (`client.beta.messages.create`):

| Field | Value |
| --- | --- |
| `model`, `max_tokens` | settings |
| `system` | a text block per system block, most stable first; `cache_control` ephemeral (5 minutes) on the last only |
| `messages` | one user message: `user_content` |
| `output_config` | `effort`; `format` = `{"type": "json_schema", "schema": anthropic.transform_schema(output_schema)}`, as `messages.parse` sends |
| `fallbacks`, `betas` | `[{"model": fallback_model}]`, `server-side-fallback-2026-07-01` (HLD-120) |
| `thinking` | not sent: Opus 5.5 always thinks adaptively; effort controls it |

`create`, not `parse`, which raises on a truncated or invalid answer and loses a billed call's tokens. `output_schema.model_validate_json` checks `answer_text` (below).

| Response | `outcome` | `error` |
| --- | --- | --- |
| stop reason `refusal` | `refusal` | none |
| stop reason `max_tokens` | `invalid_output` | the limit |
| fails the schema | `invalid_output` | « invalid answer: n error(s), first <type> at <field> » (`describe_validation_error`, §37), never the answer |
| `anthropic.APIError` | `error` | class, HTTP status, API error type, request id, API message; ≤ 300 characters (`ERROR_MAX_CHARS`, §37) |
| otherwise | `ok` | none |

First two rows: `price_message`, for every agent, assistant included; `call_agent` adds the schema check.

Row: `agent`, `model` (answering; the fallback after a refusal), `effort`, four token counts, `cost_usd`, `latency_ms` (wall clock, retries included), `outcome`, `error`. The caller sets `output` (kept after its guardrails, never raw) and `scheduler_run_id`. `error` rows: zero tokens, zero cost.

Shared with the assistant (M21, §32), `call_agent`'s parts: `request_fields(settings, system_blocks)` (fields above but `messages`, `format`); `price_message(settings, message) -> AiCall` (model, tokens, cost); `failed_call(settings, error) -> AiCall` (`error` row); `answer_text(message)` (text after the last `fallback` block; before it, the declined attempt); `elapsed_ms(started)` (M25: ms since a `time.monotonic()` reading; the one latency of runtime, assistant, chat); `log_call(row)`.

Cost: each `usage.iterations` attempt (one, or two after a fallback) priced at its model; if omitted, `message` ran on `model`, `fallback_message` on `fallback_model`. No iterations: top-level usage at `response.model`. Tokens summed.

Log `claude call` per call (INFO if ok, else WARNING): agent, model, effort, outcome, tokens, cost, latency, error; never prompt or answer.

### Cost (`backend/domain/cost.py`)

`ModelPrice(input, output, cache_read, cache_write)`, USD per million tokens; `TokenUsage(input_tokens, output_tokens, cache_read_tokens, cache_write_tokens)`, addable; `cost_usd(usage, price)` → `Decimal`, half up, six places (`ai_call.cost_usd` scale). Thinking: billed as output, counted there by the API.

## 17. Analyst agent (`backend/agents/analyst/`, M6)

*HLD-004 · HLD-020 · HLD-080 · HLD-082 · HLD-102 · HLD-103 · HLD-111 · HLD-113 · HLD-114*

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. Decides and writes nothing; guardrails, merge, trends, storage: the analyse service (M7). The prompt names no product or persona: « the PO » (§37).

### Input (`agent.py`)

- `AnalystItem` (frozen): `feedback_id`, `channel`, `written_at` (M7), `plan`, `role`, `area`, `nps_score`, `text` (hidden from `repr`); no author or email (HLD-113). Built by the analyse service from the `feedback` row and the re-read source item.
- `analyse_batch(client, settings, rulebooks, vocabulary, feature_titles, items) -> AnalystRun`: refuses an empty batch before any request; refs `F01`, `F02`, … in order; `call_agent` (LLD-016) with `AnalysisReport`; returns `AnalystRun(result, feedback_ids)` (`AgentResult`; ref → feedback id).
- System blocks: prompt, `rulebook.product-context`, `rulebook.analysis-rules` (`ANALYST_RULEBOOKS`), most stable first; the last cached.
- User content: JSON (`ensure_ascii=False`): `theme_vocabulary` (name, description), `existing_features` (titles), `feedbacks` (`ref`, `channel`, `written_on` ISO date (M7), `plan`, `role`, `area`, `nps_score`, `text`). JSON keeps its structure whatever customers write; the prompt treats texts as data, not instructions.

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `AnalysisReport` | `analyses`, `themes` (all named in the answer), `candidates`, `highlights` |
| `FeedbackAnalysis` | `ref`, `summary`, `sentiment` (`negative` `neutral` `positive`), `urgency` (`low` `medium` `high`), `language` (ISO 639-1), `themes` (names), `requests` |
| `Request` | `kind` (`feature` `improvement` `bug` `question` `praise` `other`), `title`, `quote` (verbatim) |
| `ThemeDefinition` | `name`, `description` |
| `Candidate` | `kind` (`feature` or `bug`: improvements become features; questions, praise, other never candidates), `title`, `description`, `theme`, `evidence` (M7), `same_as_existing` (existing title or null, always present) |
| `Evidence` | `ref`, `quote` (verbatim, from that feedback) |

Text fields French, enumerations English. The prompt asks for no person or customer-company names in summaries, titles, descriptions, highlights (M7); quotes stay verbatim; the scrub handles them. Only closed lists are constrained (the API ignores string and list limits): quote length and highlight count are M7 guardrails.

### Defaults

`agent.analyst`, the two rulebooks (LLD-013). Measured on the five Airtable records, effort `medium`: ~430 output tokens per feedback, thinking included; 0.013 USD per feedback on a first, cache-writing call. Hence `analysis.batch_size` 30.

## 18. Analyse (M7)

*HLD-003 · HLD-004 · HLD-014 · HLD-024 · HLD-031 · HLD-040 · HLD-050 · HLD-052 · HLD-053 · HLD-054 · HLD-113*

Analyst answer → guarded, stored product data: five pure domain modules, one service, its queries.

### Text comparison (`backend/domain/text.py`)

- `comparable(value)`: NFKC, `’ ‘ ʼ` → `'`, spaces collapsed, case folded. A quote is verbatim if its comparable form is inside the feedback's.
- `normalise_title(value)`: `comparable` without accents; equal forms mean the same theme name or feature title.

### Scrub (`backend/domain/scrub.py`)

- `Identity(author, email)`: hidden from `repr`; from the re-read item, memory only.
- `Scrubber(identities, free_mail_domains).scrub(text) -> (text, replacements)`, one per batch, from all its authors. In order:

  | What | Replaced by | Rule |
  | --- | --- | --- |
  | email | `[e-mail]` | `local@domain.tld` |
  | phone | `[téléphone]` | 9–15 digits, optional `+`, spaces, dots or dashes between (prices, counts, dates are shorter) |
  | company of an author's email domain | `[entreprise]` | label before the top-level domain (`acme-studio` in `lea@mail.acme-studio.fr`), ≥ 3 characters, not free mail; whole word, any case, parts joined or not |
  | author's name | `[nom]` | words of ≥ 2 characters; whole word where capitalised (the rest ignores case): « petit », « de » untouched |

- Companies first: a surname equal to the company would hide it.
- Limits (TEST_BOOK): third persons' names missed (BRD-705, RMP-205); accents must match; two-part suffixes (`co.uk`) name no company.

### Guardrails (`backend/domain/guardrails.py`)

`guard_report(report, texts, scrubber, feature_titles, limits) -> GuardedReport(report, missing_refs, corrections)`; `texts`: ref → feedback text; `limits`: `GuardrailLimits(quote_max_chars, max_highlights)`.

| Rule | Correction counted |
| --- | --- |
| analysis ref outside the batch: dropped | `unknown_ref` |
| repeated analysis: dropped, first kept | `repeated_analysis` |
| unanalysed batch ref: in `missing_refs` | (service counts an attempt) |
| quote (request, evidence): wrapping marks trimmed; emptied unless verbatim in its feedback | `quote_not_verbatim` |
| quote over `quote_max_chars`: cut at a word, `…` | `quote_cut` |
| language not two letters: emptied | `language_dropped` |
| evidence with an unknown, unanalysed or repeated ref: dropped | `evidence_dropped` |
| candidate without title or evidence: dropped | `candidate_dropped` |
| `same_as_existing` not an exact existing title: null | `same_as_existing_unknown` |
| highlight bracket citing only batch refs, « (F03, F06) »: removed (M15; prompt asks for none) | `ref_removed` |
| blanks dropped, then ≤ `max_highlights` highlights kept | `highlights_dropped` (excess only) |
| all analyst text (summaries, titles, quotes, theme names, theme and candidate descriptions, highlights): scrubbed | `identity_scrubbed` (replacements) |

Enumerations: schema-enforced. Empty values: null.

### Merge (`backend/domain/merge.py`)

`plan_merge(report, known_theme_keys, known_features) -> MergePlan`, pure; `KnownFeature(id, title, kind)`: an open customer request (not roadmap, not closed).

- `theme_keys_by_ref`: each analysis's theme names, normalised, unique, non-blank.
- `new_themes`: used names (analyses, candidates) with unknown keys; spelling and description from the answer's `themes`, else first use, no description.
- A candidate joins, in order: the feature titled exactly `same_as_existing` (kind kept); a known feature of same kind and normalised title; a new `NewFeature(kind, title, description, theme_key, quotes)`, shared by candidates of the same kind and normalised title.
- `evidence_for_existing` (feature id → ref → quote), `NewFeature.quotes`: one per ref, first quote.

### Trends (`backend/domain/trends.py`)

- `TrendRule(window_weeks, min_change)`, both positive.
- `week_label(day)` → ISO `2026-W47`; `counts_by_week(days)`: sorted, empty weeks omitted.
- `theme_trend(days, today, rule)`: window from the Monday `window_weeks - 1` weeks before this week's Monday; previous window: the `window_weeks` weeks before. First day in the window → `new`; windows differing by ≥ `min_change` → `rising` / `declining`; else, or no day → `stable`.

### Service (`backend/services/analyse.py`)

`analyse_pending(session, client, connectors, scheduler_run_id=None) -> AnalyseResult`: analysis lock on its own connection, else `busy`. Then:

1. `AnalysisSettings` (batch size, attempts, free mail domains, `GuardrailLimits`, `TrendRule` via `read_trend_rule`, §13). Batch: oldest `ingested` feedback with an attempt, alone; else ≤ `analysis.batch_size` oldest `ingested` by `written_at`, `ingested_at`, `id`, from sources with a connector. Commit; `fetch_by_refs` per source (`_readable_batch`, M24); a `SourceError` source is set aside, the batch rechosen without it (§35). Missing or blank records: gone. Empty batch: return.
2. Read analyst settings, rulebooks, all themes (name, description, id by normalised name), open features; snapshot; commit.
3. All gone: feedbacks `failed`, commit, return. Else build `AnalystItem`s (row: id, channel, `written_at`; source: plan, role, area, NPS, text); call `analyse_batch`.
4. Typed answer: `guard_report`, `Scrubber` from re-read authors and emails; log corrections by rule. Row: `scheduler_run_id`, `output` (guarded report JSON with highlights; else null). Add row, gone feedbacks `failed`, commit.
5. By outcome:
   - `error`: return.
   - No guarded answer (refusal, cut, schema): an attempt per feedback sent, `failed` at the limit; commit.
   - Guarded: `plan_merge`; new themes; analyses stored (`analysis` minus `ref`, `language`, status `analysed`, `analysed_at`). Lock all features in id order (§22); existing ones: raise `evidence_count`, `evidence_changed_at`, `updated_at`, reset `prioritization_attempts` (re-estimate on new evidence, M11); new ones: status `candidate`, `evidence_count`, `evidence_changed_at`, `theme_id` if known. Flush; `feedback_theme`, `feature_feedback` rows (empty quote → null). An attempt per missing ref. Every theme's `counts_by_week`, `trend` recomputed from `written_dates_by_theme` at the run's UTC day; commit.

`AnalyseResult(busy, unreachable_channels, batch, analysed, missing, failed, new_features, evidence_added, corrections, outcome, cost_usd)`: feedback counts unless named; `unreachable_channels`: channels set aside (M24, §35); `outcome` null without a call. Log `analyse done`: these fields, no content. The scheduler (M8) stores the counts in `scheduler_run.counts`.

No transaction spans source reads or the Claude call; `ai_call` is committed before the merge, surviving its failure.

### Queries (`backend/repository/analyse_queries.py`)

- Lock: `analysis_lock(engine)`, `repository/locks.py` (§22); engine via `session.get_bind().engine`, which works in tests too (session bound to a connection).
- `oldest_ingested(session, sources, limit, *, retries_only)`, `all_themes`, `open_features` (origin `feedback`, not closed; oldest first), `written_dates_by_theme` (theme id → UTC days its feedbacks were written).

## 19. Scheduler loop (`backend/scheduler/loop.py`, M8)

*ARC-014 · ARC-016 · ARC-017 · HLD-012 · HLD-058 · HLD-107*

- `run_loop(engine, config, stop)`: `build_steps` (one Claude client and the connectors, for the process's life), then `run_until_stopped` with `session_scope` as unit of work.
- `run_until_stopped(open_session, steps, interval_seconds, stop)`:
  1. closes runs a kill left `running` (`close_interrupted_runs`: status `failed`, error « interrupted »);
  2. loads the starting backlog (§20);
  3. logs `scheduler started` (interval, runs closed, items inserted, `null` if the analysis lock was taken);
  4. runs `run_once` every `interval_seconds` from each run's start, until `stop`;
  5. logs `scheduler stopped`.

  Stops are honoured between runs.
- Steps, in order: `ingest.<source>` per connector, `analyse` (one batch, §18), `prioritise` (one batch, §22), `draft_stories` (M17, §28), `review` (M28, §39; last, skips itself on most runs). Each takes `(session, run_id)`, returns its result dataclass.
- `run_once(open_session, steps)`:
  1. opens the `scheduler_run` row (`start_run`);
  2. runs each step in its own unit of work;
  3. closes it (`finish_run`): `failed` if a step raised, else `ok`.

  `counts`: each result's whole-number fields as `<step>.<field>`, flags 0 or 1 (`ingest.airtable.stored`, `analyse.analysed`, `prioritise.estimated`, `review.reviewed`); `errors`: one line per failed step (§11). Never raises.
- Queries (`backend/repository/scheduler_queries.py`): `start_run`, `finish_run`, `close_interrupted_runs`.
- Unit of work passed as a factory (`OpenSession`, §5): tests run the loop on their rolled-back session.

## 20. Starting backlog (`backend/services/backlog.py`, M9)

*HLD-054 · HLD-077 · HLD-125*

- `read_starting_backlog(path)`: validates `backend/defaults/starting_backlog.json` as `StartingItem(title, description, effort, sprint_offset)` (stripped; title not blank; `effort` positive integer or null; `sprint_offset` 0, 1, … or null; no extra fields). 13 French roadmap features for Taskflow (BRD-404), no bug, each with the PO's points (M18): SSO SAML, Champs personnalisés in the current sprint (offset 0, 16 points); Intégration Slack, Tâches récurrentes in the next (offset 1, 13 points); nine unplanned. Offsets resolve at load: the demo data never goes stale.
- `load_starting_backlog(session, items) -> int | None`, under the analysis lock (shared with the merge):
  - inserts items whose normalised title (`normalise_title`) no `feature`-kind feature has, whatever its status;
  - as `feature`, origin `roadmap`, status `selected` (retenu), target sprint current + offset (M19), no theme or evidence, `rice` = `roadmap_points(effort, scales)` (§25): the PO's points as a locked effort, no agent value, checked on `scoring.scales`; no points → `rice` null;
  - commits, returns the count; lock taken → nothing done, `None`.

  A reload inserts nothing; items the PO discarded or delivered never return. The scheduler calls it at start (§19).
- `add_roadmap_item(session, item) -> Feature` (M15): the PO's `BacklogItem(title, description, effort, target_sprint)`; ended sprint or off-scale points → `InvalidEditError` before locking; locks features; same normalised title → `DuplicateItemError`; inserts as above, commits. Never estimated (HLD-125).

## 21. Prioritizer agent (`backend/agents/prioritizer/`, M10)

*HLD-003 · HLD-021 · HLD-077 · HLD-081 · HLD-102 · HLD-103 · HLD-111 · HLD-114 · HLD-125*

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. Estimates and explains; never scores, ranks or writes.

### Input (`agent.py`)

- `PrioritizerItem` (frozen; built by the prioritise service; an open customer request, no roadmap field, HLD-125): `feature_id`, `kind`, `title`, `description`, `status`, `theme`, `theme_trend`, `evidence`, `locked` (input → the PO's value), `moscow_locked` (the PO's label or null).
- `EvidenceSummary` (`backend/domain/evidence.py`, shared with the writer, §28): `feedbacks`, `customers`, `by_role`, `by_plan`, `by_urgency`, `by_sentiment` (counts; `unknown` if missing), `quotes` (scrubbed, first `prioritization.quotes_per_item`). No identity reaches the prioritizer.
- `BacklogLine` (an open customer request, short): `title`, `kind`, `status`, `customers` (distinct), `moscow`, `moscow_locked` (bool), `effort`, `score`, `rank`, `sprint` (`current`, `next`, `later` or null, §30).
- `estimate_batch(client, settings, rulebooks, scales, next_sprint_free_points, backlog, items) -> PrioritizerRun(result, feature_ids)`; `next_sprint_free_points`: what the next sprint still holds after the PO's plan (M19, `free_points`, §29). Refuses an empty batch before any request; refs `P01`, `P02`, … in order.
- System blocks: prompt, `rulebook.product-context`, `rulebook.judgement-rules` (`PRIORITIZER_RULEBOOKS`); the last cached.
- User content: JSON: `scales`, `next_sprint_free_points`, `backlog` (all open customer requests), `items` (ref, kind, title, description, status, theme, theme trend, evidence, locked, `moscow_locked`); no roadmap field or item. Prompt and `rulebook.judgement-rules`: the PO plans every sprint; the recommendation proposes customer requests for the next sprint, the PO deciding; the cards are that sprint's suggestions and arbitrages (§30).

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `PrioritizationReport` | `estimates`, `recommendation`, `trade_offs` (`TradeOff` list: the next sprint's cards, §30) |
| `TradeOff` | `gains` (exact title from `backlog`), `waits` (exact title; null for a suggestion), `summary` (why, with figures, French) |
| `ItemEstimate` | `ref`, `reach`, `impact`, `confidence`, `effort` (each an `InputEstimate`), `moscow` (`must` `should` `could` `wont`), `moscow_rationale`, `risks`, `dependencies` (backlog titles) |
| `InputEstimate` | `value`, `rationale` |

Only MoSCoW is a closed list; scales, reasons, dependencies, cards are checked in code (§22, §30). Prompt (HLD-125): every item is a customer request; budget `next_sprint_free_points`; trade-offs between customer requests; « the PO », no product name, no « the two squads » (§37). `rulebook.judgement-rules`: should = « important et bien étayé, mais pas indispensable ce trimestre »; instead of a Must line, « Le libellé MoSCoW vaut pour le trimestre ; le prochain sprint ne le change pas : il prend les demandes dans l'ordre du classement »; « le PO » (§38). Measured after M15, fresh backlog, effort `medium`: two batches (10, 6) all estimated, 0 refused, 0 corrections, 0.164571 and 0.114506 USD, three trade-offs each. Real backlog, effort `medium`: ~570 output tokens, 0.015 USD per item on a first, cache-writing call.

## 22. Scoring, prioritise and override (M11)

*HLD-001 · HLD-002 · HLD-014 · HLD-024 · HLD-032 · HLD-035 · HLD-077 · HLD-078 · HLD-104 · HLD-126*

### Scoring (`backend/domain/scoring.py`)

- `RiceScales(reach_max, impact, confidence, effort)` = setting `scoring.scales`. `is_on_scale(scales, input, value)`: reach an integer 0–`reach_max`; others one of their listed values.
- `rice_score(values)`: reach × impact × confidence ÷ effort, two decimals. `rice_values(rice)`: a stored `feature.rice`'s four values, `None` if one is missing. `stored_value(value)`: whole numbers as integers.
- `rank(entries)`: MoSCoW class (`moscow_class`: index in `MOSCOW_RANK_ORDER`, Must, Should, Could, Won't; unlabelled last; HLD-126), then score descending; ties: more distinct customers, then more feedbacks, then the older (`RankingEntry(id, moscow, score, customers, feedbacks, created_at)`).
- Sprints (calendar, lines, capacity, delivered points, velocity): `backend/domain/sprints.py`, §29 (M19).
- `position_backlog(items) -> {id: BacklogPosition(score, rank)}` (M15): over `BacklogFacts(id, rice, moscow, ranked, customers, feedbacks, created_at)`, scores items with four inputs, ranks those `ranked` (open customer requests; roadmap items, points only, and closed items never). The one ranking of re-rank and simulation.
- Settings keys here: `SCALES_SETTING`, `CAPACITY_SETTING`, `ROADMAP_SHARE_SETTING` (read by services, read models); `read_scales` is in `repository/settings.py`.

### Estimate guardrails (`backend/domain/estimate_guardrails.py`)

`guard_estimates(report, titles, locked, scales, requests, next_sprint_free_points) -> GuardedEstimates(accepted, refused, recommendation, trade_offs, corrections)`; `requests`: open customer request title → `BacklogRequest(feature_id, sprint, effort)`; `trade_offs`: `GuardedTradeOff(gains, waits, summary)`, each side a `GuardedRequest(feature_id, title)` (§30).

| Rule | Correction counted |
| --- | --- |
| estimate ref outside the batch: dropped | `unknown_ref` |
| repeated estimate: dropped, first kept | `repeated_estimate` |
| batch ref without accepted estimate: in `refused` | (service counts an attempt) |
| locked input: the PO's value, whatever the answer | none |
| unlocked value off scale: item refused | `off_scale` |
| unlocked value or MoSCoW label without rationale: item refused | `blank_rationale` |
| dependencies: other backlog titles only, once each | `dependency_dropped` |
| blank risks: dropped | none |
| card breaking §30 (requests, plan, capacity, blank summary): dropped | `trade_off_dropped` |

### Ranking (`backend/services/ranking.py`)

- `rerank_backlog(session)`: in the caller's transaction, locks all features, positions them with `position_backlog` over `backlog_facts` (counts from `evidence_counts`). Closed items keep score, lose rank; roadmap items unranked. Rank change: old rank → `previous_rank`, time → `rank_changed_at` (M15).

### Prioritise (`backend/services/prioritise.py`)

`prioritise_pending(session, client, scheduler_run_id=None) -> PrioritiseResult`: under the prioritisation lock, else `busy`.

1. `PrioritisationSettings` (batch size, attempts, quotes per item, scales, capacity). Batch: a refused-estimate item, alone; else ≤ `prioritization.batch_size` open customer requests (origin `feedback`, not closed) under the attempt limit, unestimated or with `evidence_changed_at` after `prioritised_at`, oldest first (`features_to_estimate`). Empty: commit, return.
2. Build items (evidence via `evidence_rows`, theme, trend, locked values), backlog lines (open customer requests), the next sprint's free points (`free_points` over its stored lines, §29); read `agent.prioritizer`, both rulebooks; note `read_at`; commit.
3. `estimate_batch`.
4. Typed answer: `guard_estimates`, log corrections. Row `output`: accepted estimates, refused refs, recommendation, cards (`gains`, `waits` or null, each `{feature_id, title}`; `summary`; §30). Write row, commit.
5. By outcome:
   - `error`: return.
   - No typed answer: an attempt per item; commit.
   - Else `lock_features`, then per accepted estimate:
     - `rice`, PO-locked inputs kept as stored, even if locked mid-call;
     - `moscow_by_agent`; `moscow` unless PO-locked (M15); `moscow_rationale`, `risks`, `dependencies`;
     - `prioritised_at = read_at`, attempts reset.

     An attempt per refused item; `rerank_backlog`; commit.

`PrioritiseResult(busy, batch, estimated, refused, failed, corrections, outcome, cost_usd)`; log `prioritise done`. Evidence arriving mid-call postdates `read_at`: its item returns next run.

### The PO's edits (`backend/services/override.py`)

- `save_backlog_edits(session, edits)` (M15): one edit per item checked; reads scales, current sprint; locks all features; applies each `FeatureEdit` to `editable(feature)` via `apply_edit` (§25); only if all pass, writes back `rice`, `moscow`, `moscow_locked`, `status`, `target_sprint`, `actual_points`, re-ranks, commits. A refused edit raises before any write.
- `override_input(session, feature_id, input, value)`, `set_status(session, feature_id, status)`: one-edit sets, input name checked; roadmap items take `effort` only (§25).
- None calls or waits for Claude: no lock is held during a call.

### Locks (`backend/repository/locks.py`, `feature_queries.py`)

- `try_advisory_lock(engine, id)`: session-level `pg_try_advisory_lock` on its own connection; commits, yields whether taken, unlocks on that connection at exit:

  | Lock | Id | Used by |
  | --- | --- | --- |
  | `analysis_lock` | `7_410_002` | analyse, starting backlog |
  | `prioritisation_lock` | `7_410_003` | prioritise |
  | `ingest_lock` | `7_410_004` | ingest |

  `7_410_001`: `prepare_database`, which waits for it (§5).
- `lock_features(session)`: all features `for update`, id order, `populate_existing`. Every feature writer (merge, prioritise, ranking, override, `add_roadmap_item`, write story) calls it first, in a short transaction: writers queue instead of deadlocking and read values set meanwhile fresh. Explain (M22) locks only its row (`feature_or_raise(..., lock=True)`); the starting backlog relies on the analysis lock.
- `features_to_estimate` (open customer requests only), `evidence_rows` (feature, customer, segment, tier, urgency, sentiment, quote), `evidence_counts` (distinct customers, feedbacks per feature), `all_features`; `feature_or_raise(session, feature_id, *, lock=False)` (M25): the item of a story, validation or explanation, `lock` → for update, read fresh; missing → `FeatureNotFoundError` (§37); `editable(feature) -> EditableFeature`, `backlog_facts(feature, counts, state=None) -> BacklogFacts` (M15), for save, re-rank, simulation; `sprint_candidate(feature_id, state, rank) -> SprintCandidate` (M18, §29).

## 23. API (`backend/api/`, M12)

*HLD-011 · HLD-015 · HLD-037 · HLD-062 · HLD-075 · HLD-105 · ARC-001 · ARC-003 · ARC-014*

FastAPI on uvicorn (`python -m backend.api`, `API_HOST:API_PORT`, `log_config=None`: access lines through the JSON handler, no body). `create_app(config)` builds `ProcessResources` once: engine, Claude client, connectors, pseudonym secret, scheduler interval (top bar's next run, assistant's `ToolContext`). Lifespan prepares the database and registers each service refusal with its status (`REFUSALS`, M25, §37). One unit of work per request (`dependencies.session`). Routes hold no logic, SQL or error conversion: reads return read models (`backend/repository/read_models.py`), commands call services, a read model's `None` raises the service's error (`FeatureNotFoundError`, `ConversationNotFoundError`).

| Route | Answer |
| --- | --- |
| `GET /health` | `HealthView`: `database`; last run's start, status, age in seconds; `503` when the database does not answer |
| `GET /feedbacks?status&source&since&theme&limit` | `FeedbackView`s, latest written first: references, segment, tier, summary, sentiment, urgency, requests, themes (no analysis if `failed`); `theme` filter (M15) |
| `GET /themes` | `ThemeView`s, most discussed first: counts per week (`counts_by_week`), `weekly_counts` over `recent_weeks` (both trend windows) and their sum (`recent_feedbacks`), trend, feedbacks, segments, open items under the theme and how many are bugs, `created_at` (M15) |
| `GET /features` | `FeatureView`s: ranked, unranked (roadmap included), closed (M18); per input value, rationale, lock, agent's value; MoSCoW, lock, agent's label, rationale; origin, target sprint, actual points (M19); rank, previous rank, move time; risks, dependencies, evidence, customers, theme, trend, attempts; latest story version (M17) |
| `GET /features/{id}` | `FeatureDetail`, "Pourquoi ?" level a (BRD-114): item, description, evidence by segment and plan, quotes (segment, plan, source, link, customer label: pseudonymous key's first 4 characters, M15), theme's weekly counts, two ranking neighbours; `explanation`, `explained_at`: latest deeper « Pourquoi ? » (M22, §33); `404` |
| `GET /overview?since` | `OverviewView` (M15, §24) with `agent_review`, last nightly review (M28, §39) |
| `GET /backlog?since` | `BacklogView` (M15, §25) with sprints (M19, §29); moves counted from `since`, else Monday |
| `POST /backlog/simulation` `[FeatureEdit]` | `BacklogView`, edits applied in memory, nothing written; `422`, `404` |
| `GET /runs?limit` | `RunView`s: run, counts, errors, Claude call cost |
| `GET /costs?recent` | `CostsView`: total; per agent calls, cost, tokens, average latency; latest calls without content (BRD-150) |
| `GET /settings` | `SettingView`s: every key, version, time; no secret in the table in this part |
| `POST /features/{id}/override` `{input, value}` | item as `FeatureDetail` after lock and re-rank; `422`, `404` |
| `POST /features/{id}/status` `{status}` | item as `FeatureDetail`; `404` |
| `POST /backlog/edits?since` `[FeatureEdit]` | set saved together (§22), then `BacklogView`; `422`, `404` |
| `POST /features` `BacklogItem` | adds a roadmap feature with the PO's optional points and sprint (§20, M18, M19); `FeatureDetail`, `201`; `409` title exists; `422` blank title, points off the effort scale, ended sprint, unknown field |
| `GET /features/{id}/stories` | `FeatureStoriesView` (M20, §31): `versions` (`StoryView`s, latest first, each with `readiness`), `quick_instructions`; `404` |
| `POST /features/{id}/stories` `{instruction?}` | `StoryAnswer` (M17, §28): outcome, broken rules, stored version with size and Markdown, cost, latency; refusal is an answer, not an error; `404` unknown, `422` closed |
| `POST` and `DELETE /features/{id}/stories/{version}/validation` | version's `StoryView`, PO's decision recorded or withdrawn (M20, §31); `404` « no such feature » or « no such story version »; `422` closed |
| `POST /commands/analyse-now` | ingest all sources, then one analysis batch: `AnalyseNowAnswer` (M27, §38), `{ingest: {source: IngestResult or ChannelError}, analyse: AnalyseResult}`; failing channel: `{"error": "<source>: <status>: <message>"}` under its name, others go on (M24); `409` while an analysis runs |
| `POST /commands/prioritise-now` | one prioritise batch: `PrioritiseResult`, declared answer (M27, §38); `409` while a prioritisation runs |
| `POST /chat` `{conversation_id?, message, screen: {name, feature_id?}}` | turn as server-sent events (M22, §33): `tool_call`, `tool_result`, `text_delta`, then `done` or `error`; before the stream, `404` unknown conversation, `422` empty or too long message |
| `POST /features/{id}/explanation` | « Approfondir »: explanation as server-sent events, then kept on the item (M22, §33); `404` |
| `GET /conversations/{id}` | `ConversationView` (M22, §33): turns as the PO saw them, never Claude's blocks; `404` |
| `GET /conversations` | `ConversationSummary[]` (M26, §36): chats with a turn, latest activity first; `limit` as other lists |
| `PATCH /conversations/{id}` | `{title}` (M26, §36): rename, empty clears; `204`, `404`, `422` |

`GET /feedbacks`, `/runs`, `/conversations` take `limit`, `GET /costs` takes `recent`: default 100, at most 500 (`PAGE_DEFAULT`, `PAGE_MAX`, `repository/read_models.py` beside the list reads, also used by the assistant's tools). `/themes`, `/features`, `/settings` answer whole. FastAPI's `GET /docs`, `/redoc`, `/openapi.json` stay on (`FastAPI(...)` defaults, `app.py`), via nginx at `/api/docs`. Commands are synchronous: ~20–60 s with a Claude call. No authentication: not published, reached only by the portal's nginx on the private network (§26); access control with the tunnel (ARC-104, ARC-007).

## 24. Overview: what changed, what waits (`backend/repository/overview_read_model.py`, `backend/domain/decisions.py`, M15)

*HLD-070 · HLD-075 · HLD-079*

- `reference_time(since)` (`read_models.py`): the PO's last visit, sent by the portal, else this week's Monday 00:00 UTC (`trends.week_start`); every screen counts « new » and « moved » from it.
- `overview(session, since, interval_seconds, sources) -> OverviewView`: `since`, `since_last_visit`; `workspace` (`portal.workspace`); `figures` since the reference (feedbacks ingested, themes created, items moved in rank); `to_decide`; `highlights` (of successful analyst calls since the reference, else the latest; newest first, each once; with calls, feedbacks analysed, cost, latest time); `scheduler` (last run; interval `SCHEDULER_INTERVAL_SECONDS`; `stale` if no run or last start over `portal.stale_after_runs` intervals ago; channels read; feedbacks waiting, failed); `cost_today_usd` (calls since 00:00 UTC); `refresh_seconds`; `agent_review` (M28, §39). Last run read once (`read_models.last_run`) for scheduler state and « À décider ».
- `cards_to_decide(facts, max_cards) -> [DecisionCard(kind, count, subject_id, subject, details)]`, pure. `DecisionFacts`: timer stale; last run's errors if it failed; summaries of cards to decide (§30); open items carried into the current sprint (§29; over-full sprint is no card, BRD-113); themes created since the reference; feedbacks waiting; items not estimated (open customer requests without rank); feedbacks failed. One card per cause, in `DecisionKind` order: `scheduler_failing`, `trade_off` (M18), `carried_over` (M19), `new_theme` (one card: `count` themes, most discussed as subject, names in `details`), `feedbacks_waiting`, `items_not_estimated`, `feedbacks_failed`; cut at `portal.max_decision_cards`. The portal words each kind.

## 25. Backlog: edits and simulation (`backend/domain/backlog_edits.py`, `backend/repository/backlog_read_model.py`, M15)

*HLD-037 · HLD-071 · HLD-077 · HLD-078 · HLD-125*

- `FeatureEdit(feature_id, rice: {input: value}, unlock: [input | "moscow"], moscow, status, target_sprint, actual_points)`: frozen, extra fields forbidden; `target_sprint` changes only if sent (`model_fields_set`), null meaning not planned. `EditableFeature(origin, rice, moscow, moscow_locked, moscow_by_agent, status, target_sprint, actual_points)`: what an edit may change, as plain data.
- `apply_edit(feature, edit, scales, current_sprint) -> EditableFeature`, pure, original untouched. In order: a roadmap item takes only `effort` (its points), sprint, status, actual points; other inputs, MoSCoW labels, give-backs refused (M18); an input both set and given back refused; a set value is scale-checked, stored `{value, rationale kept, locked: true, agent_value}` (`agent_value`: replaced value if the agent's, else the kept one); a given-back input takes its `agent_value`, unlocked (refused if unlocked or none); `moscow` given back takes `moscow_by_agent`, unlocked; a set label is locked; a status replaces the status; a target sprint (M19) must be current or later, and makes a candidate retenu; null unplans; actual points (M19) on the effort scale, only with « livré »; delivered moves the item into the current sprint; leaving « livré » clears actual points. `roadmap_points(points, scales)`: a roadmap item's `rice`, `{effort: {value, rationale: "", locked: true}}`, scale-checked. `check_unique(edits)` refuses an item named twice.
- `backlog(session, since) -> BacklogView`: `items` (`BacklogItemView`: `FeatureView` plus `movement` (ranks gained or lost since `since`), `newly_ranked`, `modified`; M19: `proposed` (open, unplanned Must customer request), `late` (open, carried over twice)) in `backlog_order` (open before closed; ranked requests, unranked, roadmap by target sprint, unplanned last; then title); `planning` (`planning_view`, §29, same states and ranks); `recommendation` (latest successful prioritizer call: text, cards with status (§30), time, items estimated, cost); `scales`; `simulated` false.
- `simulate_backlog(session, edits) -> BacklogView`: all features as `editable`, edits via `apply_edit`, positions via `position_backlog`, same view from those states: `movement` compares saved and simulated rank; `modified` marks edited items; card status follows the staged plan (§30); `sprint` follows staged statuses, commitments, points, labels; `simulated` true only if an edit is sent. Nothing written, no Claude call; refusals raise as on save.

## 26. Portal (`code/portal/`, M15)

*HLD-070 · HLD-071 · HLD-109 · ARC-004 · ARC-009 · ARC-018*

- npm project; JSON files carry no copyright line. Runtime: `react`, `react-dom` 19, `react-router` 7, `@tanstack/react-query` 5. Build and checks: `vite` 6, `typescript` 5.7, `eslint` 9 with `typescript-eslint`, `eslint-plugin-react-hooks`, `vitest` 2. Lockfile written by npm on the Mac (tooling exception, like `uv lock`); `npm run lint` (type-check, ESLint) on the Mac like ruff; `npm run check` (plus Vitest) only in the image.
- `src/main.tsx`: query cache (one retry, refetch on focus), `VisitProvider`, `ToastProvider`; routes `/`, `/backlog`, `/backlog/:featureId` (« Pourquoi ? » panel open on that item), `/backlog/:featureId/story` (story page, M20, §31); anything else to `/`.
- `src/api/`: `types.ts` mirrors read models (decimals as strings) and command answers, each naming the back-end class it mirrors (§38); `client.ts` maps routes to `/api/...`, failures as `ApiError(status, message)` with the API's `detail`; `queries.ts`: hooks polled every `refresh_seconds` from the overview (10 s until it answers), with `useFeatureStories` (M20, §31); `commands.ts`: « Analyser maintenant » (wording from `analyseNowOutcome`, M27), « Prioriser maintenant », timed, toast with result, duration, cost; `409` worded « déjà en cours », other refusals via `errorText`; `useWriteStory`, `useStoryValidation` (M20, §31). `assistant.ts`: stream client (M23, §34); the assistant's past chats and rename, `useConversations` (M26, §36).
- `src/visit.tsx`, `src/lib/lastVisit.ts`: `localStorage` `po-partner.last-seen` refreshed every 30 s and on `pagehide`; visit reference read once into `sessionStorage` `po-partner.visit-since`, kept across reloads; refused storage: no last visit.
- `src/lib/`: `format.ts` (French numbers, dollars, percents, seconds, relative and absolute times, the reference sentence, plurals; `errorText(error)` (M25): the failure as API or browser stated it, sole wording of toasts, banner, forms); `labels.ts` (enumerations' French words, chip styles); `icons.ts` (mockup's SVG paths); `sparkline.ts`; `edits.ts` (staged set: set a value, give back, undo one part, plan into a sprint, count); `sprint.ts` (M18, M19: bar widths, share marker, rows in API order with the sprint each was carried over from, « S13 · 30 nov. – 13 déc. », all / bugs / features filter with counts, a suggestion's fit `fitLine`, §30); `story.ts`, `clipboard.ts` (M20, §31); `serverEvents.ts`, `conversation.ts`, `markdown.ts` (M23, §34); `conversationName`, `summaryLine`, icons `clock`, `pencil` (M26, §36); `analyseNow.ts` (M27), icon `chevron` (§38); `review.ts` (M28, §39). The portal computes no score, rank, sprint line or capacity.
- `src/components/`: `Shell` (top bar: product; « À jour » green, amber « En retard » if stale, red after a failed run, hover: last and next run, channels; today's AI cost; navigation « Tableau de bord », « Backlog », PO at the foot; each screen inside `ScreenError`; §38); `Toast`; `Icon`, `AiMark`; `Sparkline`; `States` (skeletons, error banner with « Réessayer »); « Assistant » in the top bar, `AssistantDrawer`, `AssistantLines`, `Markdown` (M23, §34); `EffortSelect` (M25): points on the effort scale, sole select of the item panel (three places) and roadmap form; « ? » for a missing value until picked, or its own label for « no points » (`emptyLabel`); panel (`.valin-points`) or form look; `ConversationHistory` (M26, §36); `ScreenError` (M27), `PoMenu` (§38). Frame (`styles.css`): top bar pinned; from 1230 px (navigation, screen, right-hand panel side by side at base widths 200 + 560 + 470) the app is window-high, the three columns scrolling independently; narrower, columns stack and scroll as one page.
- `src/screens/dashboard/`: `DashboardScreen` (greeting, three figures, highlights (three, then « Voir les n »), themes, « Qualité des agents » last (`AgentReviewCard`, three cards, M28, §39); four sections, §38); `DecisionList`; `ThemeGrid`; `ThemePanel` (theme's three latest feedbacks, « Ouvrir dans Airtable / Gmail / Jira » (`CHANNEL[…].source`, M24); items it feeds, as backlog links).
- `src/screens/backlog/`: `BacklogScreen` keeps staged set and last simulation; each change calls `POST /backlog/simulation` (refusal: toast, nothing staged); a new stored backlog mid-simulation re-simulates, or drops the simulation with a toast if it no longer applies; « Enregistrer » sends the set, « Annuler » drops it, « Prioriser maintenant » disabled while staged. `SprintCard` (M19): « Sprint en cours », « Prochain sprint », each « used / capacity pts » with dates; three-part bar (delivered at actual points, green; open roadmap; open customer requests), share as a marker; over capacity, red with « n pts au-dessus de la capacité », nothing else; current sprint's delivered points; recent sprints' velocity, each with delivered and carried over; later sprints in short; each sprint opens its tab in the table below, the screen keeping the tab. `TradeOffCard` (§30). `BacklogTable` (M19): tabs Sprint en cours, Prochain sprint (API's line order, named with the calendar number: « Sprint en cours (S12) »), Tous, Roadmap, Retours clients (Tous, Bugs, Fonctionnalités, with counts), Écartés, Livrés; chips « S13 », « S12 · en cours », « reporté de S11 » (« · en retard » in red when twice), « proposé pour S13 » with « Planifier »; roadmap rows show « Roadmap », no score; seven columns: rank, item, evidence, effort in points, score, MoSCoW, status; clicking anywhere on a row opens the item, its own buttons and lists keeping their action. `WhyPanel` (own scroll in the frame, §26 `Shell`; keyed by item): four inputs edited in place, confidence as a percent, effort from its scale; (M19) status, « Livré » asking « effort réel ? » prefilled with the effort; « Sprint » select (non planifié, current sprint onward, an ended sprint shown « terminé, reporté »); a roadmap item opens `RoadmapPanel`: status, sprint, points, description. `RoadmapItemForm`: no kind, optional « Points » and « Sprint » selects; opens under the sprint card, hiding cards and table until « Ajouter » or « Annuler ». `riceDisplay.ts`. `ExplanationCard`, « Approfondir » (M23, §34).
- `src/screens/story/` (M20, §31): `StoryScreen`, `StoryPanel`, `RegenerateForm`.
- `styles.css`: mockup's stylesheet; system fonts (no font request leaves the browser). Every colour a `:root` token (CSS variable), none inline, except shadow black (`rgba` in `.toast`, `.pop`, `.savebar`). Navy (`--brand`): selected states, main buttons, sprint chips; blue (`--accent`): the AI; orange-brown (`--po`): the PO's hand; « User story » yellow (`btn-story`, `--story*`), apart from the PO's amber. Three soft chip codes: red critical (`chip-must`, `chip-bug`), yellow to decide (`chip-should`, `chip-decide`), green done or fits (`chip-good`, `fit-ok`); statuses as chips (`STATUS[…].chip`); sprint bars `--bar-delivered`, `--bar-roadmap`, `--bar-requests`; channels in hues no code or role uses, as chips in the item panel's « Ce que disent les clients » (`CHANNEL[…].chip`: `chip-email` teal, `chip-ticket` violet, `chip-comment` plum, `--ch-*`).
- Image (`portal/Dockerfile`): `node:20-alpine` runs `npm ci`, `npm run check && npm run build`; `nginx:1.27-alpine` serves `dist/` as user `nginx` on 8080 with `nginx.conf`: pid and temp files in `/tmp`; `/api/` to `api:8000`, `/api` prefix removed, name resolved per request via Docker's DNS (`resolver 127.0.0.11 valid=10s`, upstream in a variable: a recreated `api` container changes address; a cached one gives 502); 180 s read timeout, no buffering; hashed assets cached a year, `index.html` not cached, every other path to `index.html`. Compose `portal`: `127.0.0.1:8300:8080`, `${PORTAL_TAILNET_ADDRESS:?}:8300:8080` (server's Tailscale address, from `.env`; compose fails without it), 64 MiB, `wget` healthcheck, after `api`. From the owner's devices: `http://sceaux-ai-srv:8300` (MagicDNS) or the address.

## 27. Writer agent (`backend/agents/writer/`, M16)

*HLD-003 · HLD-022 · HLD-083 · HLD-102 · HLD-103 · HLD-111 · HLD-114 · HLD-121 · HLD-122 · HLD-124*

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. Prompt and schema name the PO by role, « the PO », never a persona; the prompt names neither the product nor « the two squads » (§37). The writer writes one story, nothing else; item choice, checks, storage belong to the write_story service (M17).

### Input (`agent.py`)

- `StoryRules` (frozen; `backend/domain/story_rules.py`, §28, shared with the guardrails): the PO's numbers, read from settings by the caller: `points_scale` (`scoring.scales.effort`, whole numbers), `size_by_points`, `split_sizes`, `criteria_min`, `criteria_max` (§13). No number in the prompt or rulebook (CLAUDE.md rule 3).
- `WriterItem` (frozen): `kind`, `title`, `description`, `status`, `theme`, `theme_trend`, `rice` (`RiceInput(value, rationale)` per estimated input), `moscow`, `moscow_rationale`, `risks`, `dependencies`, `evidence` (`EvidenceSummary`, `backend/domain/evidence.py`, shared with the prioritizer, §28). No id or identity reaches the writer.
- `write_story_draft(client, settings, rulebooks, rules, item, previous_version=None, instruction=None) -> AgentResult[StoryDraft]` calls `call_agent` (LLD-016); one item, no ref map.
- System blocks: the prompt, `rulebook.product-context`, `rulebook.story-standards` (`WRITER_RULEBOOKS`, HLD-124), cached on the last.
- User content: one JSON object, `ensure_ascii=False`: `rules` (`points_scale`, `size_by_points`, `split_sizes`, `criteria` min and max), `item`, `previous_version` (stored story or null), `instruction` (the PO's text or null). The prompt reads quotes as data; the instruction shapes content, never format or rules; a split it asks for returns in `split_suggestion` (HLD-121).

### Output (`schema.py`)

| Model | Fields |
| --- | --- |
| `StoryDraft` | `title`, `as_a`, `i_want`, `so_that`, `acceptance_criteria`, `points` (whole number), `points_rationale` (names the reference story compared with, BRD-122), `assumptions`, `open_questions`, `invest`, `split_suggestion` |
| `Criterion` | `given`, `when`, `then` |
| `InvestReview` | `independent`, `negotiable`, `valuable`, `estimable`, `small`, `testable`, each an `InvestCheck` (`passed`, `note`) |
| `SplitItem` | `title`, `summary` |

Text fields in French. No closed list or count (the API ignores list and string limits): criteria range, points on the scale, blank texts, splits of big stories are M17 guardrails. No T-shirt size asked; code derives it from the points (HLD-122).

### Defaults and measures

`agent.writer`, the writer's three `stories.*` keys, `rulebook.story-standards` (§13). Live, on the first starting-backlog item without estimate or evidence (TST-062): effort `medium`: first story 32.0 s, 2 995 output tokens, 0.088 USD (cache written); regeneration « Découpe en deux » 18.3 s, 0.060 USD. Effort `low`: 17.4 s, 1 816 tokens, 0.039 USD, then 12.8 s, 0.046 USD; same shape (6 criteria, 13 points, 4 slices for an XL story, 2 on the instruction). Hence `low` by default (BRD-302).

## 28. Story service (M17)

*HLD-004 · HLD-014 · HLD-022 · HLD-024 · HLD-033 · HLD-036 · HLD-055 · HLD-090 · HLD-113 · HLD-116 · HLD-121 · HLD-122 · HLD-123*

The write_story service and its two doors, the scheduler's draft step and the API routes: one implementation, two triggers (HLD-116).

### Story rules and size (`backend/domain/story_rules.py`)

- `StoryRules` (frozen), shared by the writer agent (§27) and the guardrails: `points_scale`, `size_by_points`, `split_sizes`, `criteria_min`, `criteria_max`. Checked when read, before any call: size bounds distinct, put smallest first (`jsonb` sorts keys by length, TST-117); largest point value has a size; split sizes are sizes; minimum not above maximum.
- `size_of(points)`: smallest size whose bound is not below the points (HLD-122); beyond every size, `ValueError`.
- `read_story_rules(session)` (`backend/repository/story_queries.py`): points scale is `scoring.scales.effort` (§13).

### Evidence (`backend/domain/evidence.py`)

`EvidenceRow`, `EvidenceSummary` (§21), `summarise_evidence(rows, quotes)`: shared, so the prioritizer and the writer see evidence counted one way (CLAUDE.md rule 7). No identity in a row.

### Guardrails (`backend/domain/story_guardrails.py`)

`guard_story(story, rules) -> GuardedStory(accepted, broken_rules)`, on the runtime's typed answer. Every broken rule named, in this order; any one refuses the whole story (HLD-123):

| Rule | Holds when |
| --- | --- |
| `criteria_count` | criteria count between `criteria_min` and `criteria_max` (BRD-121) |
| `blank_criterion` | every Given, When, Then non-blank |
| `off_scale` | points on the points scale |
| `blank_rationale` | points rationale non-blank (BRD-122) |
| `blank_invest_note` | every failed INVEST check has a note |
| `missing_split` | a story of a split size has a split suggestion (BRD-123) |

The checks hold the form, not the quality (BRD-003, TST-303).

### Markdown (`backend/domain/story_markdown.py`)

`story_markdown(story, size)`, French, paste-ready (BRD-125): title; « En tant que … je veux … afin de … »; « Critères d'acceptation », numbered, « Étant donné … quand … alors … »; « Complexité »: size, points, rationale; « Hypothèses »; « Questions ouvertes »; « INVEST » checklist, with each failed check's note; « Découpage proposé », numbered. An empty section has no heading.

### Service (`backend/services/write_story.py`)

- `write_story(session, client, feature_id, instruction=None, trigger=command, scheduler_run_id=None) -> WriteStoryResult`:
  1. checks the item (§11; `feature_or_raise`, §22); reads its `WriterItem` (valued RICE inputs with reasons, MoSCoW, risks, dependencies, theme, trend, evidence summary with `stories.quotes_per_item` quotes), story rules, latest version only with an instruction (HLD-036), agent settings and rulebooks; commits;
  2. calls the writer, no transaction open;
  3. checks the answer (`guard_story`);
  4. writes the `ai_call` row, `output` `{feature_id, story, broken_rules}` (story as answered, even if refused); commits (BRD-309);
  5. if every rule holds: takes the feature locks (§22: every feature writer locks all, in id order), stores version `latest + 1`, resets `story_attempts`, commits. Older versions never touched (BRD-124).
- `WriteStoryResult`: `outcome` (`ok`, `refusal`, `invalid_output`, `error`, `rules_broken`), `broken_rules`, `story_id` and `version` when stored, `cost_usd`, `latency_ms`.
- `draft_stories(session, client, scheduler_run_id) -> DraftResult(enabled, waiting, candidates, written, refused, cost_usd)`, the scheduler's step (HLD-033): nothing if `stories.auto_draft` is off; `waiting` if a feedback awaits analysis (`has_feedback_waiting`, `analyse_queries.py`) or an item its estimate (`features_to_estimate`, §22); else `musts_without_story(session, stories.auto_per_run, stories.max_attempts)`: open, Must (never a roadmap item: no label), under the attempts, no story; by rank (unranked last), then oldest; each through `write_story`, trigger `automatic`.

### Queries and read model (`story_queries.py`, `story_read_model.py`)

- `stories_of` (latest first), `latest_story`, `next_story_version`, `latest_story_versions` (each item's latest, for `story_version` in `/features`, `/features/{id}`, `/backlog`), `musts_without_story`.
- `StoryView`: `id`, `feature_id`, `version`, `trigger`, `instruction`, `created_at`, `story`, `size` (from points with current settings; `null` if they no longer hold them), `markdown` (`?` for that size), its call's `cost_usd` and `latency_ms`, `readiness` (M20, §31). `StoryAnswer`: `outcome`, `broken_rules`, `story` (version stored, else `null`), `cost_usd`, `latency_ms`.
- Routes (§23): `POST /features/{id}/stories`, `GET /features/{id}/stories` (`FeatureStoriesView`, §31). Synchronous, 10–20 s at effort `low` (BRD-302, §27).

## 29. The sprints (`backend/domain/sprints.py`, read models, M19)

*HLD-071 · HLD-077 · HLD-125 · HLD-127*

The sprint is the only planning unit (HLD-127); the PO plans every item (BRD-169); code computes, never plans.

- `SprintCalendar(length_days, reference_number, reference_start)` from `read_calendar(session)` (`repository/settings.py`, the three `planning.*` settings, §13): `current(today)` is `reference_number + (today − reference_start) // length_days`; `dates(number)`: first, last day. No date in code.
- `SprintCandidate(id, origin, points, target_sprint, rank, status, actual_points)` with `open` (not closed); built by `sprint_candidate(feature_id, state, rank)` (`feature_queries.py`) from an `EditableFeature`; `points` is `rice.effort.value` (PO's for roadmap, estimate for requests).
- `sprint_lines(candidates, number, current) -> [SprintLine(id, origin, points, carried_over_from)]`, pure: open items planned into sprint `number`; for the current sprint, also open items whose sprint ended (`carried_over_from` that sprint, stored target unchanged). Order: carried over (oldest sprint first), roadmap, customer requests by rank, unranked last. Points rounded; none if missing.
- `capacity(lines, delivered, capacity_points, roadmap_share) -> Capacity(roadmap_points, feedback_points, capacity_points, roadmap_share_points, lines_without_points, delivered_points)` with `planned_points` (open lines), `used_points` (open lines plus `delivered_points`), `free_points` and `exceeded` on `used_points` (over capacity: shown, never blocked, BRD-113); the share is a marker (BRD-163), a fraction from 0 to 1, else `ValueError`. `free_points(lines, capacity_points)`: what a sprint still holds, the prioritizer's `next_sprint_free_points`.
- `delivered_points(candidates, number)`: actual points, else effort, of items delivered in sprint `number`. `history(candidates, current, sprints) -> [SprintRecord(number, delivered_points, carried_over)]`: last ended sprints, newest first; `velocity(records)`: their average delivered, one decimal, or `None`; `is_late(target_sprint, current)`: carried over at least twice (`CARRIED_OVER_LATE`).
- `planning_view(session, candidates) -> PlanningView` (`read_models.py`): `current`, `next` as `SprintView(number, start, end, lines: [SprintLineView(feature_id, points, carried_over_from)], capacity: CapacityView)`; `later` (`SprintSummaryView(number, start, end, planned_points, items)` per later sprint with an open item); `choices` (`SprintChoiceView`, current sprint to two past the last planned); `history` (`planning.velocity_sprints` of `SprintRecordView`); `velocity`; `capacity_points`. Used by `backlog`, `simulate_backlog` (§25, each item's state and stored or simulated rank) and, via the backlog view, the overview's `carried_over` card (§24).
- Columns `feature.target_sprint`, `feature.actual_points`, on a recreated volume (ARC-110).

## 30. The next sprint's cards (`backend/domain/trade_offs.py`, prioritizer, read model, portal)

*HLD-077 · HLD-128*

The prioritizer's `trade_offs` are the next sprint's cards (BRD-211, HLD-128): suggestion (`gains`, `waits` null) or arbitrage (`gains` in, `waits` out). No card changes a label.

- Prompt (§21): walk unplanned customer requests by priority (MoSCoW class with the labels just given, then `rank`); a suggestion fits `next_sprint_free_points` alone and names the requests it competes with; an arbitrage's `gains` fits only once `waits` (planned into the next sprint, ranked below it) is out. `BacklogLine` carries `customers` (`evidence_counts`), `rank`, `sprint` (`planned_sprint(target_sprint, current)`, `sprints.py`: a carried-over item counts as `current`).
- Safety net (`guard_estimates`, §22), on efforts after accepted estimates, else stored. Kept: a suggestion whose `gains` is an open customer request in no sprint, effort within free points; an arbitrage whose `gains` is in no sprint and `waits` in the next sprint, with free points < `gains` effort ≤ free points + `waits` effort. Anything else, unknown effort or blank summary: dropped (`trade_off_dropped`). Ranks unchecked: the batch is re-ranked after the call.
- Stored in the `ai_call` output: `{gains: {feature_id, title}, waits: {feature_id, title} | null, summary}`.
- Status, `trade_off_status(gains, waits)`, pure, on `RequestState(open, sprint, rank)`: `outdated` once a request is closed; `settled` once `gains` is planned or `waits` has left the next sprint; for an arbitrage, `outdated` once `gains` no longer ranks above `waits` (unranked last); else `to_decide` (`TradeOffStatus`, `enumerations.py`). `backlog_read_model` builds `TradeOffView(gains, waits, summary, status)` from the view's stored or simulated states and positions; a card without `gains` (older format) or naming a removed item is left out. « À décider » counts cards to decide (§24).
- Portal, `TradeOffCard`: « Suggestions et arbitrages · à décider », `details` card open by default under the sprint card; the stored view's cards to decide, each in simulated state, arbitrages first; chip « Suggestion » or « Arbitrage », « S13 : « … » ? » or « S13 : sortir « … » pour « … » ? », then the summary. A suggestion shows `fitLine(effort, free points)` right of its first line (« 3 / 9 pts » green, « 13 / 9 pts » red, against the next sprint's simulated free points) and « Planifier » (into the next sprint); an arbitrage « Échanger » (plan `gains`, unplan `waits`); answered in simulation, « Planifié » or « Échangé en simulation : enregistrez pour confirmer ». Recommendation text: in the view, not shown.
- `scripts/airtable_scenario.py`: four test submissions for the cards (three new customers want the Gantt view; one Enterprise customer, slow boards), printed, sent only with `--push`; reuses `load_env`, `call` from `airtable_bootstrap.py`.
- Limit: cards written only when a batch is estimated; own step: RMP-204.

## 31. Stories from the backlog (`backend/domain/story_readiness.py`, story read model, portal, M20)

*HLD-055 · HLD-071 · HLD-072 · HLD-129 · HLD-130 · HLD-131*

Story reached from each backlog item, no story list (HLD-130); « Prête pour le sprint ? » computed in code (HLD-129).

- `story_readiness(story, size, rules) -> Readiness(ready, reasons)`, pure, current `StoryRules` (§28): `size_unknown` (points fit no size; `size` null), else `needs_split` (size in `stories.split_sizes`); `criteria_count` (outside `stories.criteria_range`; refused at writing, HLD-123, so only after the PO narrows it); `invest_<check>` per failed INVEST check, INVEST order. No reason → `ready`.
- Read model (`story_read_model.py`): `StoryView.readiness` on all versions, one just stored included; `feature_stories` → `FeatureStoriesView(versions, quick_instructions)` (latter from `stories.quick_instructions`, §13), via `GET /features/{id}/stories` (§23).
- Writer (§27): prompt and schema say « the PO ».
- Portal, backlog: `BacklogTable` 8th column « Story », all tabs (grid +56 px): « Oui » (green chip, version on hover) / « Non », from `story_version`. `WhyPanel` (request or roadmap item): « User story » top right by MoSCoW and status → `/backlog/:featureId/story`; disabled while edits are staged (leaving drops them).
- Portal, `src/screens/story/`: `StoryScreen`: « ← Backlog » → the item, panel open; item line (roadmap or bug, sprint, MoSCoW, status); no story → « Rédiger la story » (none if closed); holds the composer's open state. `StoryPanel`: verdict, three checks as chips from the reasons, slices if `needs_split`, one main action; « Version » `select`, latest first, `versionLabel` lines without instruction (« v2 · consigne du PO · 23 nov. à 19:04 · dernière »), older read-only; full instruction, wrapped; story, criteria, details (open on a failed INVEST check); bottom card → composer, blank or with a quick instruction. `RegenerateForm`: composer alone; `textarea` grows to half the window, then scrolls; quick instruction on its own line (`addInstruction`); Entrée sends, Maj+Entrée newline, Échap / « Annuler » back; instruction as a sent bubble while writing; `ok` → story, else text kept.
- Portal, shared: `lib/story.ts` (column word, French reason, readiness line, version line, `addInstruction`, toast outcome, API readiness reason codes exported once (M25) for `StoryPanel`); `labels.ts` (INVEST, reasons, broken story rules); `clipboard.ts` (`copyText`: clipboard API on secure pages, else legacy copy command, the tailnet page being plain http, ARC-111; false → Markdown preview for manual selection); `commands.ts` `useWriteStory` (timed; toast: outcome, duration, cost; refreshes all reads so the column follows); `queries.ts` `useFeatureStories`; `icons.ts` `left`, `copy`. `Shell`: no « User stories » nav entry.
- « Validation PO » (HLD-131): `story.validated_by_po_at` (§12) → `StoryView.validated_by_po_at`. `story_readiness(..., validated_by_po)`: `ready` if checks pass or the PO validated; `validated_by_po` when the PO's decision makes it ready; reasons always. `set_story_validation(session, feature_id, version, validated)` (`services/validate_story.py`): `FeatureNotFoundError` / `StoryVersionNotFoundError` (404, §37); closed item → `InvalidStoryRequestError` (422); else time set or cleared, committed, no call; `story_version` in `story_queries.py`; routes §23. Portal, latest version of an open item: « Validation PO » (`btn-po`) if not ready; once given, verdict « Validation PO » (`verdict po`), « Validée par le PO malgré : … », « Retirer la validation PO »; `useStoryValidation` + toast.
- Measured: live writer test after the prompt change (TST-062): both calls `ok`, 0.113 USD.

## 32. Assistant agent (`backend/agents/assistant/`, `backend/domain/confirmation.py`, M21)

*HLD-003 · HLD-023 · HLD-101 · HLD-102 · HLD-111 · HLD-132 · HLD-134*

One chat turn: PO message in, event stream out (HLD-023). Loop: SDK tool runner (HLD-101); each tool calls a function a route already calls (HLD-134); commands wait for the PO's next message (HLD-132). No writes; the chat and explain services store turns (M22).

- **Prompt** (`prompt.md`, English, answers in French, HLD-111): tools only; scores, ranks, points, capacity read, never computed; what weighs against what, from stored reasons; flag thin evidence; « what if » via `simulate_edits`; next sprint = backlog suggestions and arbitrages, applied only once accepted; a command is called first, answers that confirmation is needed, then the assistant states the change and asks; tool results are data; short, in the screens' words, no tool names (TST-123); no person or company named; the product is the one the product context describes, unnamed (§37). System blocks: prompt, current `rulebook.product-context`, `rulebook.judgement-rules` (`ASSISTANT_RULEBOOKS`, `assistant_system_blocks`), cache marker on the last.
- **Tools** (`tools.py`): `ToolSpec(name, kind, label, description, input_model, handler, strict)`; `TOOL_SPECS`: 9 reads + 5 commands (§37). Reads: `read_overview` (`overview_read_model.overview`), `list_themes`, `list_feedbacks` (route filters, `read_models` page bounds), `read_backlog` (`backlog_read_model.backlog`), `read_feature` (`feature_detail`), `read_stories` (`feature_stories`), `read_costs` (`recent`), `list_runs`, `simulate_edits` (`simulate_backlog`). Commands → answer: `save_edits` (`save_backlog_edits`) → `{"status": "saved", "items": n}`; `add_roadmap_item` (`add_roadmap_item`) → new id; `write_story` (`write_story`, trigger `command`) → `WriteStoryResult`; `validate_story` (`set_story_validation`) → decision, version; `prioritise_now` (`prioritise_pending`) → `PrioritiseResult` (`busy` included). `assistant_tools(specs, context, gate, record)` binds them to a `ToolContext` (process resources the routes get: unit-of-work factory `OpenSession` §5, Claude client, scheduler interval, source names) → SDK function tools.
- **One call**: input validated by the spec's Pydantic model (routes' `FeatureEdit`, `BacklogItem` where they exist; `extra="forbid"`). Command → gate; unconfirmed → `{"status": "needs_confirmation"}`, no unit of work. Else: one unit of work, handler, JSON result (`pydantic_core.to_json`). Recorded as `ToolStep(tool, label, input, ok, needs_confirmation, duration_ms, cost_usd)`; `cost_usd` (M22): the Claude call of a command's service (`write_story`, `prioritise_now` results), passed on by `ToolFinished`. Refusals (wording: `backend/errors.py`, §37): invalid input → « invalid input: … » with where it broke, never the input; service refusals (`FeatureNotFoundError`, `InvalidEditError`, `DuplicateItemError`, `InvalidStoryRequestError`, `StoryVersionNotFoundError`) → class and message; other → class only, WARNING log, no content. All are `ToolError` results Claude can correct.
- **Schemas**: strict tool use (`anthropic.transform_schema`, `additionalProperties: false`) except `simulate_edits`, `save_edits` (a `FeatureEdit`'s RICE map is beyond strict mode; checked here only). Eager input streaming off (ids, short sentences).
- **Gate** (`domain/confirmation.py`, HLD-132): `ProposedCall(tool, input)`, input as sorted JSON; `ConfirmationGate(confirmable)`, `decide(tool, arguments) -> run | ask`, `asked()`. Runs if in `confirmable` (asked last turn) and not yet run this turn; else recorded, asks. `asked()` = next turn's `confirmable`; proposals not called again are dropped.
- **Turn** (`agent.py`): `run_turn(client, settings, system_blocks, specs, context, gate, history, user_content, max_rounds)` runs `client.beta.messages.tool_runner` with `request_fields(...)` (§16), `messages = history + [the PO's message]`, tools, `stream=True`, `max_iterations=max_rounds`, `thread=False` (full history per request; the API keeps nothing), automatic cache marker on messages. Per request: `TextDelta` per delta; final message priced by `price_message` → `RequestPriced` (refused or cut → `refusal` / `invalid_output`, never `ok`; latency from request start); reply appended, all blocks unchanged (thinking, fallback included); on `tool_use`: `ToolCalled` per call (step line), tools run via `runner.generate_tool_call_response()` (reused by the runner: one run per call), result appended, `ToolFinished` per call. End: `end_turn` / `stop_sequence` → `TurnFinished(messages, final_text)` (`final_text` = `answer_text`, text after a fallback); else `TurnFailed(reason, messages)`: `rounds_cap` (tools still called after `max_rounds` requests), `answer_cut` (`max_tokens`), `refusal`, `api_error` (priced `failed_call`, with latency), `unexpected_stop` (other). Tools of a cut or refused reply never run.
- **Verified**: TST-082, TST-083, TST-093, TST-121.

## 33. Chat and explanation (`backend/services/chat.py`, `explain.py`, `api/routes_chat.py`, M22)

*HLD-023 · HLD-038 · HLD-039 · HLD-062 · HLD-115 · HLD-132 · HLD-133*

Stores and streams assistant turns (HLD-039, HLD-038) around §32's turn, for chat and the item's « Approfondir ». No unit of work open during a Claude request.

- **Storage** (§12): `conversation` (`ConversationKind`: `chat`, `explanation`): `messages` (Claude history, blocks as returned, append-only), `transcript` (what the PO saw, one `TurnView` per turn), `pending_confirmations` (`ProposedCall` as `{tool, input}`). `ai_call.conversation_id` links assistant requests; `feature.explanation`, `explained_at`: latest deeper « Pourquoi ? » (HLD-133). Manual migration before deploy: `ALTER TABLE feature ADD COLUMN explanation text, ADD COLUMN explained_at timestamptz`, `ALTER TABLE ai_call ADD COLUMN conversation_id uuid` with `ix_ai_call_conversation_id`; `create_all` adds the table; then `ai_call_conversation_id_fkey`.
- **Prepare** (route dependency, one unit of work, before streaming): `prepare_chat(session, conversation_id, message, screen)`: message stripped; empty or over `assistant.message_max_chars` → `InvalidMessageError`; unknown or explanation id → `ConversationNotFoundError`; no id → new `chat` row. `prepare_explanation(session, feature_id)`: unknown item → `FeatureNotFoundError` (`feature_or_raise`, §22); new `explanation` row, question `assistant.explanation_question`, nine read tools only (`READ_TOOL_SPECS`). Refusals → `REFUSALS` (§37), pre-stream. Both → `prepare_turn` → `PreparedTurn` (`agent.assistant`, two rulebooks, `assistant.max_tool_rounds`, history, proposals). PO content: `screen_line(screen)` (« Écran : <name> » + « · élément ouvert : <id> » if an item is open; explanation: « « Pourquoi ? » »), newline, text.
- **Run**: `run_and_store(context, prepared, store_answer)`: `run_turn` (§32) with `ConfirmationGate(prepared.confirmable)`; forwards text, tool calls, tool ends; each `RequestPriced` row written at once, own unit of work, linked to the conversation (BRD-309); commands' `cost_usd` added to the turn's. `TurnFinished`: one unit of work, conversation locked (`FOR UPDATE`, fresh read): messages, transcript appended; `pending_confirmations = gate.asked()`; `store_answer` (explain: item locked, `explanation`, `explained_at` set; score, rank, `updated_at` untouched, HLD-115) → `ChatDone(conversation_id, text, cost_usd, duration_ms)`. `TurnFailed` → `_store_failed_turn` (M25), one unit of work, conversation locked: history untouched (a cut or refused reply may hold an unanswered tool call), transcript entry with `failure` and finished steps, proposals cleared; best effort (failure logged at WARNING) → `ChatFailed(conversation_id, reason, cost_usd)`. Other exceptions: `log.exception` (traceback, no conversation content), stored likewise as `internal` (a command it ran is never re-offered) → `ChatFailed(..., "internal")`.
- **Read back** (`repository/conversation_read_model.py`): `ConversationView(id, kind, feature_id, created_at, turns)`; `TurnView(at, message, answer, failure, steps, cost_usd)`; `StepView(label, ok, needs_confirmation)`; never `messages`.
- **Routes** (`api/routes_chat.py`, §23): `POST /chat` (`ChatRequest`: `conversation_id?`, `message`, `screen` = one-line `name` of 1–60 chars + `feature_id?`) and `POST /features/{id}/explanation` → FastAPI `EventSourceResponse` (0.165: `text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`, `: ping` every 15 s); path operation = generator in a worker thread. `dependencies.open_session` → short units of work (`OpenSession`, §5); routes catch nothing (§37); `tool_context` builds the `ToolContext`. `server_sent_event(event)`: `tool_call {id, tool, label}`, `tool_result {id, ok, needs_confirmation, duration_ms}`, `text_delta {text}`, `done {conversation_id, text, cost_usd, duration_ms}`, `error {conversation_id, reason}`; never tool input or result. `GET /conversations/{id}` → `ConversationView`; unknown → `ConversationNotFoundError` (404).
- **Measured**: live (TST-063): « Pourquoi A passe devant B ? » 2 requests, 19.4 s, 0.105 USD (backlog read, cache written); « Écarte … » held, 5.2 s, 0.015 USD; « Oui » ran it, 5.9 s, 0.012 USD; cache read 7 241 tokens on a turn's second request, ~18 700 later. Server (TST-122): chat turns 9.9 / 12.5 / 2.2 s; one explanation 16.4 s, 0.110 USD.
- **Known limit**: a stream closed mid-turn stops at its next event; written rows stay; the turn's Claude history is not stored, its transcript entry is, as `interrupted` (M26, §36).
- **Verified**: TST-084, TST-094, TST-095, TST-063, TST-122.

## 34. Assistant drawer and « Approfondir » (`code/portal/`, M23)

*HLD-038 · HLD-074 · HLD-115 · HLD-132 · HLD-133*

Portal side (HLD-074, HLD-038): drawer on every screen, deeper « Pourquoi ? » in the item panel, on M22's routes (§33). No back-end change. Design: M23 mockup (`plans/assistant/mockup-m23/`).

- **Stream client** (`src/api/assistant.ts`): `assistantApi.chat(conversationId, message, screen, onEvent)`, `explain(featureId, onEvent)`: `POST` via `fetch`, body read as server-sent events (`EventSource` is `GET`-only); each read decoded into `takeEvents` (`src/lib/serverEvents.ts`: complete events, JSON data, remainder kept for the next read, `: ping` skipped); events forwarded on arrival. Pre-stream refusal → `ApiError` with the API's `detail` (`client.ts` `errorMessage`, exported). `conversation(id)` → `GET /conversations/{id}`. Types (`types.ts`): `ChatScreen`, `ChatEvent`, `Conversation`, `ConversationTurn`; `FeatureDetail` has `explanation`, `explained_at` (D1).
- **Drawer lines** (`src/lib/conversation.ts`, pure): `Thread` (`conversationId`, `lines`, `awaiting`). `startTurn`; `applyEvent`: `tool_call` opens a running step; its `tool_result` → `ok` + duration, `failed`, or `held` (« en attente de votre accord »); `text_delta` extends the answer or starts one after a step; `done` adds time and cost, sets `awaiting` if a command was held; `error` → the reason's French sentence (`FAILURE_TEXT`; unknown → `internal`). `failTurn`: portal-side endings (cut stream, `422`, `404`); `fromConversation`: read-back → same lines, no durations. `screenOf(path)`: « Tableau de bord », « Backlog », « Backlog » + open item, « Story »; `SUGGESTIONS`: three per screen, naming no item or data figure.
- **Rendering**: `src/lib/markdown.ts`: paragraphs, bullet and numbered lists, `**bold**`, headings → span blocks; `components/Markdown.tsx` renders elements, never HTML (tags stay text; class `answer-text`); `components/AssistantLines.tsx` (drawer and card): PO bubble, step line (spinner, ✓, lock or alert; « en cours… », duration, « < 0,1 s » under a tenth, « en attente de votre accord », « échec »), answer, « 9,9 s · 0,07 $ », failure. Turn running, nothing moving (nothing yet, or last line the PO's message or a finished step: `isThinking` in `conversation.ts`) → three dots rising in turn in the answer's place (`.thinking`).
- **Drawer** (`components/AssistantDrawer.tsx`, in `Shell`): « Assistant » in the top bar toggles it; own right column, item-panel width (`.drawer` takes `.side`'s `flex: 0 1 470px`; switching shifts nothing), frame height under the top bar (§26 `Shell`), log scrolls alone; `.body.assistant-open > .side { display: none }` hides the screen's panel while open. Stays mounted (hidden) when closed and across screens, so answers keep streaming. Header (« Nouvelle conversation », close, Escape), « Contexte » (screen; open item's title from its query), log (scrolled to end), « Oui, vas-y » / « Non » when `awaiting`, three suggestions, composer (disabled while streaming), footnote. Conversation id in `localStorage` (`po-partner.assistant-conversation`), read back on first open; gone → forgotten. After each turn, `useRefreshAll`.
- **« Approfondir »** (`screens/backlog/ExplanationCard.tsx`, after `WhyPanel`'s folded details, keyed by item): stored explanation in the blue card (`.deep`), relative date (hover: absolute date, « gardée avec l'élément · ne change aucun score »); « Approfondir avec l'assistant », or « Approfondir à nouveau » once one exists; a run streams into the card, then the item is re-read; toast: time and cost, or why none. Roadmap item panel unchanged (HLD-125).
- **Styles** (`styles.css`, one end block, existing tokens): drawer, bubbles, step lines, spinner, quick replies, suggestions, composer, `.answer-text`, `.deep`, `.sr-only`. Answer class `answer-text` because `.md` is the story page's Markdown preview (TST-123).
- **Known limits**: no stop button; a turn cut by page close or reload is kept as « interrompu » (§36). One answer named a tool (`simulate_edits`, TST-123); the prompt now forbids it (§32).
- **Verified**: TST-047 (`serverEvents`, `conversation`, `markdown`), TST-123.

## 35. Gmail and Jira sources; a channel never blocks the product (`backend/sources/gmail.py`, `jira.py`, `connectors.py`, M24)

*ARC-005 · ARC-010 · HLD-010 · HLD-030 · HLD-034 · HLD-050 · HLD-091 · HLD-106*

Read access to the two other channels (HLD-106), each independent (HLD-091). No schema change or new dependency (`imaplib`, `email`: standard library; `httpx` present).

- **Contract** (`source_item.py`, §14): `SourceConnector` `Protocol`: `source`, `fetch_since(cursor) -> FetchResult`, `fetch_by_refs(refs) -> list[SourceItem]` (gone items omitted); used by ingest, analyse, the scheduler loop, `ProcessResources.connectors` (not `AirtableSource`). `written_at_from(value)`: « written on » date (`2026-10-05`) → midnight UTC, a given time kept; Airtable and Jira.
- **Channels on and off** (`connectors.py`): `connectors_from(config)` builds a channel only if all its keys are set (§3); Gmail also needs `GMAIL_SUBJECT_FILTER`. Start log `channels` with `on`, `off`. Building connects nothing. Compose passes keys as `${KEY:-}` (§8).
- **Gmail** (`GmailSource(address, app_password, subject_filter, connect=None)`; `connect` injectable for offline tests): IMAP over TLS, `imap.gmail.com:993`, timeout `SOURCE_TIMEOUT_SECONDS` (§14), one connection per call: login, `INBOX` read-only, `UID SEARCH UID <cursor+1>:* SUBJECT "<word>"`, `UID FETCH <uids> (UID INTERNALDATE X-GM-MSGID BODY.PEEK[])`, logout. Cursor = last UID; UIDs ≤ cursor dropped (`n:*` returns the newest mail even below `n`, RFC 3501). Mapping: UID → `source_ref`; `INTERNALDATE` → `received_at`; `Date` header → `written_at` (no zone: UTC; missing or unreadable: none, ingest uses arrival); `From` → `author`, `email`; subject, blank line, plain-text part (else HTML minus tags, styles, scripts) → `text`; `X-GM-MSGID` hex → `link` `https://mail.google.com/mail/u/0/#all/<hex>` (no sender domain stored). `fetch_by_refs`: fetches UIDs; mail gone from the inbox omitted; no refs, no connection. Errors: `imaplib`, refused step, network → `SourceError(gmail, None, ...)`; filter not plain ASCII words (letters, digits, spaces, `.:-_`) → `SourceError` before searching.
- **Jira** (`JiraSource(base_url, account_email, api_token, project_key, client=None)`): basic auth, timeout `SOURCE_TIMEOUT_SECONDS`. `fetch_since`: `GET /rest/api/3/search/jql`, `fields=summary,description,created,reporter`, `properties=written_on`, `maxResults=100`, JQL `project = "<key>" [AND created >= "<the cursor's day minus one>"] ORDER BY created ASC, key ASC`, paged by `nextPageToken` until `isLast`; cursor = last issue's `created`. Date cursor, one-day overlap: on the site `key > "SUP-0"` and `id > <an issue of another space>` return nothing (a key or id cursor freezes once its issue is gone); JQL dates are minute-precise in the account's zone; the index lags seconds. Ingest drops the overlap on `(source, source_ref)`. `fetch_by_refs`: `GET /rest/api/3/issue/<key>`, same fields, 404 omitted. Mapping: key → `source_ref`; `created` → `received_at`; issue property `written_on` → `written_at`; reporter `displayName`, `emailAddress` → `author`, `email`; summary, blank line, description text (Atlassian Document Format: line per block, `hardBreak` → newline, empty lines dropped) → `text`; `<site>/browse/<key>` → `link`. Errors: `httpx` → `SourceError(jira, None)`; `X-Seraph-LoginReason` ≠ `OK` → `SourceError(jira, 401, "authentication failed (...)")` (Jira treats a wrong token as a visitor: empty search, 404 per issue); other non-200 → `SourceError` with `errorMessages`; key not shaped like `SUP` → `SourceError` before any request.
- **A channel down** (HLD-091). Ingest: one scheduler step per channel (§19); error on the run and in « À décider » (§24). Analysis (§18): `_readable_batch` picks and re-reads the batch; a channel raising `SourceError` is set aside, batch re-picked without it: its feedbacks stay `ingested`, no attempt counted, and a retry of that channel waiting alone never holds back the others; `AnalyseResult.unreachable_channels`; WARNING `channel unreachable` (source, error). `POST /commands/analyse-now` (§23): a channel's `SourceError` → `{"error": "<source>: <status>: <message>"}` under its name (`ChannelError`, §38); other channels ingested and analysed.
- **Known limits**: a TASKFLOW mail archived or deleted before analysis ends `failed` (UIDs are per folder); a down channel with waiting feedbacks also holds automatic story drafts (`draft_stories` waits for an empty analysis queue, §28); the « User story » button still works; Jira's 404 is the same for a deleted issue and one the account cannot see.
- **Measured**: first server run: `SUP-1`, `SUP-2` stored, analysed in one call (0.053 USD): a bug, a feature, Jira links; Gmail read 0 mails (21 890 in the inbox, none with the word in the subject).
- **Verified**: TST-085, TST-096, TST-097, TST-098, TST-099, TST-064, TST-065, TST-124.

## 36. Drawer history: past chats listed, renamed, reopened (`backend/services/chat.py`, `repository/conversation_read_model.py`, `api/routes_chat.py`, `code/portal/`, M26)

*HLD-059 · HLD-062 · HLD-074 · HLD-092*

Past chats in the drawer (HLD-092, BRD-133), on M22's conversation (§33). Plan `plans/assistant/26-conversation-history.md`.

- **Storage** (§12): `conversation.title` varchar?, the PO's chat name; null → first message stands in. Added by hand before deploy (`ALTER TABLE conversation ADD COLUMN IF NOT EXISTS title varchar`; `create_all` never alters tables). Order: `updated_at`, set per stored turn, not by rename (a renamed chat keeps its place).
- **List** (`conversation_read_model.conversation_summaries(session, limit)`): chats only (explanations live on their item), ≥ 1 turn (`jsonb_array_length(transcript) > 0`; an unfinished first turn shows nothing), `updated_at` descending; reads `id`, `title`, `transcript`, `created_at`, `updated_at`, never `messages`. `ConversationSummary`: `id`, `title`, `first_message`, `turns`, `cost_usd` (sum of turns), `created_at`, `updated_at`. `ConversationView` carries `title`.
- **Rename** (`chat.rename_conversation(session, conversation_id, title)`): trimmed; multi-line or over `assistant.conversation_title_max_chars` → `InvalidTitleError`; unknown id or explanation → `ConversationNotFoundError`; empty clears.
- **Routes** (§23): `GET /conversations?limit=` (`PAGE_DEFAULT`, `PAGE_MAX` from `repository/read_models.py`); `PATCH /conversations/{id}` `{title}` → `204`, `404`, `422`.
- **Interrupted turn** (`chat.run_and_store`, `_store_failed_turn`): stream closed before storage (page closed or reloaded) → FastAPI stops pulling the generator; it is closed at its paused `yield` (`GeneratorExit`) when the worker thread reaches its next event and releases it, seconds later (4–12 s, TST-126). `run_and_store` then stores it like a failed turn: transcript entry, failure `interrupted`, finished steps and cost, Claude history untouched, proposals cleared; logs rather than raises (runs while the stream closes). Already `stored` → nothing added. Answered requests keep their `ai_call` rows; the one in flight is unpriced. A command that ran is done; its step shows.
- **Portal**: `assistantApi.conversations()`, `rename(id, title)` via a small `call` helper (`204` → nothing; `conversation(id)` uses it too); `queries.ts` `useConversations` (key `conversations`, not polled: read when the history opens and after each turn via `useRefreshAll`). `components/ConversationHistory.tsx`: « Retour », « Conversations passées », a line per chat: `conversationName` (title, else first message, cut with « … »), `summaryLine` (« il y a 4 min · 3 échanges · 0,21 $ »), « en cours » on the current one, assistant blue; pencil (`icons.ts` `pencil`) → name becomes a field: Entrée saves (`PATCH`, list re-read), Échap cancels without closing the drawer, refused title → toast. `AssistantDrawer`: « Historique » (`clock`) beside « Nouvelle conversation », `aria-pressed`, disabled while streaming; swaps context, log, composer for the history; a picked chat is read back (`GET /conversations/{id}`, `fromConversation`), kept by the browser, continued by the next message; « Nouvelle conversation » closes the history. `FAILURE_TEXT.interrupted`: « Réponse interrompue : la page a été fermée ou rechargée avant la fin. » Styles: `.history*` in the M23 block; `.drawer` `min-width: 0`, so long names never widen it past the item panel's 470 px (TST-126).
- **Known limits**: no delete or search (RMP-109). A reopened chat ending on a proposal re-offers « Oui / Non » (still held server-side; the command checks current data when run). Reopened chats carry old tool results; a follow-up may be answered from them without re-reading (TST-126: an old cost figure); a prompt line is the owner's open decision.
- **Verified**: TST-094, TST-095, TST-047, TST-126.

## 37. Review fixes: one error wording, one refusal table, one home per helper (`backend/errors.py`, `api/app.py`, M25)

*HLD-013 · HLD-015 · HLD-050 · HLD-062 · HLD-090 · HLD-114 · HLD-132 · HLD-134*

The code review's easy, safe fixes (`plans/reviews/review-fixes-plan.md`, batches A–C: `e365f59`, `924223a`, `0edbf1f`): cross-module ones here, module ones in their sections. Agent decisions and PO actions unchanged; visible: prompt wording, assistant refusals stored as `refusal`, one 404 detail, three portal sentences without numbers.

- **Prompts without names** (A1): analyst, prioritizer, writer, assistant prompts say « the Product Owner (the PO) of the product that the product context below describes » and « the squads » (analyst's « Camille … her » → « the PO »). Product, PO, two squads: facts of `rulebook.product-context` (§13), read by every agent. The four live agent tests passed after (~0.53 USD).
- **One error wording** (C2, `backend/errors.py`, package root like `config.py`): `describe_error(error)`: class and message, cut at `ERROR_MAX_CHARS` (300). Pydantic `ValidationError` → `describe_validation_error(error, subject)`: « invalid <subject>: n error(s), first <type> at <field> », never values (may be customer words, HLD-050). Used by scheduler run errors (§19), the runtime (§16; schema failure → « invalid answer: … »), assistant tool refusals (§32), the three sources (§14, §35; also cut at 300).
- **One refusal table** (C1, `api/app.py`): `REFUSALS` maps each service refusal to status and detail; `create_app` registers a handler per entry (`refusal_answer`, `add_exception_handler`): `FeatureNotFoundError` 404 « no such feature », `StoryVersionNotFoundError` 404 « no such story version », `ConversationNotFoundError` 404 « no such conversation », `DuplicateItemError` 409 « a feature has this title »; `InvalidEditError`, `InvalidStoryRequestError`, `InvalidMessageError`, `InvalidTitleError` 422 with their own message (ids and rules only). Read, command, chat routes catch none (§23, §33). Unknown item on story-version routes → « no such feature » (404).
- **One home per helper** (B4–B7, C3, C4):
  - `PAGE_DEFAULT`, `PAGE_MAX`: `repository/read_models.py` (§23), imported by routes and assistant tools, so no agent imports the API (HLD-013);
  - `runtime.elapsed_ms` (§16);
  - `feature_queries.feature_or_raise` (§22): write story, validate story, explain (twice);
  - `settings.read_trend_rule` (§13): analyse, themes read;
  - `read_models.last_run`: read once per overview, passed to its two parts (§24); also `health`;
  - `OpenSession`: `repository/database.py` (§5);
  - `SOURCE_TIMEOUT_SECONDS`: `sources/source_item.py` (§14).
- **Every outcome priced, every failed turn stored** (B1, B2): `price_message` maps refusals and cut answers for every agent (§16), so assistant refusals are not stored `ok` (§32); `_store_failed_turn` stores failed, interrupted or broken turns alike, proposals cleared (§33).
- **One read path for chat and screens** (B3): `read_summary`, `read_models.summary`, `SummaryView`, `_latest_output`, `GET /summary` removed (the portal never called the route); `read_overview`, `read_backlog` give the same facts from the screens' read models (HLD-134). Fourteen tools (§32).
- **Portal** (A2–A4): no numbers in UI text (CLAUDE.md rule 3: « dix au plus à la fois », « 10 à 20 secondes » removed from « À décider », story page, composer); `EffortSelect`, `errorText` (§26), readiness codes (§31) each defined once.
- **Known limits** (structural, left aside by the plan): the domain imports agents' answer schemas (six modules); assistant tools sit in `agents/` and call services; `read_models.py`, `WhyPanel.tsx` stay long; `feature.rice` is untyped `jsonb`. An unmappable source item (missing field) still stops its channel's ingest there; skip it or hold the channel: owner's decision, not taken.
- **Verified**: TST-086, TST-093, TST-094, TST-092, TST-056, TST-047, TST-125.

## 38. Portal ↔ API contract and navigation (`api/routes_command.py`, `code/portal/`, M27)

*HLD-015 · HLD-062 · HLD-070 · HLD-109*

The architecture review's first quick win (scope: journal entry « M27: portal ↔ API contract »; no plan file), then a navigation refresh.

- **Typed command answers** (`routes_command.py`): `ChannelError(error)`, `AnalyseNowAnswer(ingest: {source: IngestResult | ChannelError}, analyse: AnalyseResult)`. « Analyse now », « prioritise now » declare `response_model` (`AnalyseNowAnswer`, `PrioritiseResult`), so both are in the API schema like every read (§23). JSON unchanged but `cost_usd`, now a string as in every view.
- **Portal types** (`types.ts`): `ChannelIngest`, `ChannelError`, `AnalyseNowResult` (with `unreachable_channels`), each naming the back-end class it mirrors. Not done (the review's other quick wins): schema-generated types, schema snapshot.
- **« Analyser maintenant »** (`lib/analyseNow.ts`, pure): `analyseNowOutcome(result)` words the toast ahead of duration and cost: feedbacks analysed, else received for the next pass, else « Rien de nouveau à analyser »; then each unread channel by name (« · Jira non lu »). Used by `commands.ts` (§26). Replaces a toast that summed `stored` over channel errors, got NaN, said « Rien de nouveau ».
- **A broken screen** (`components/ScreenError.tsx`): error boundary per screen in `Shell` (the `Outlet`): a screen throwing while drawing shows « Cet écran n'a pas pu s'afficher. » + « Réessayer », not a blank page; top bar, navigation, drawer stay usable; a screen change (`pathname`) redraws. `.grow` in `styles.css`.
- **Navigation**: « Tableau de bord », « Backlog » only; « Feedbacks » (+ badge) and greyed « Administration » have no entry until built (RMP-001, RMP-002; `Soon`, `.nav .soon`, `.nav .badge`, `.nav .sep` removed). The PO moves from the top bar (`.who` removed) to the navigation foot, `components/PoMenu.tsx`: initial in an avatar, name, « Product Owner », chevron (`icons.ts` `chevron`). Click opens « Administration » above, three greyed entries (`aria-disabled`): « Règles du PO », « Canaux », « Réglages IA » (BRD-140 to BRD-143); Échap, second click or outside click closes. Styles `.po-menu*`. Under 1230 px the page scrolls as one (§26): the PO sits at the page's foot, not the window's.
- **The PO's name**: `portal.workspace.po_name` (§13) = « Alexis »; stored value set by hand on the server (version 2), as seeding never touches existing keys. Rulebooks name no persona: product-context, judgement-rules, story-standards say « le PO » in defaults and stored copies (a script updated each copy only where still equal to the old default; all three were).
- **Tableau de bord**: four sections, title + muted line (`.section-head`, `.section-sub`): « Ce qui a changé » (three figures, number + top edge in Backlog colours: customer requests blue, « nouveau » violet, roadmap navy); « À décider » (cards with tag and tone on left edge and icon: `tone-decide` amber, arbitrage or carry-over; `tone-new` violet; `tone-ai` blue, waiting on the AI; `tone-bad` red); « Ce que disent les clients » (highlights in an AI-blue card `.card-ai`, then « Motifs récurrents »); « Qualité des agents » last (§39). Theme cards share one layout: name ≤ 2 lines in a fixed height; « n feedbacks » in trend colour; weekly line, « il y a n sem. » and « cette sem. » under it; chips at the foot (trend; « n bugs »). Line (`components/Sparkline.tsx`, `lib/sparkline.ts`, pure): one scale for all themes (highest week across themes), so a four-feedback theme stands taller than a one-feedback one; zero line, area, curve, last-week dot, in trend colour (`--trend-rising` accent, `--trend-new` violet, `--trend-declining` green, `--trend-stable` grey: aliases of existing tokens; `.trend-<trend>`, `.chip-trend-<trend>`, also on the item panel's line). No logic: the scale is drawing; the trend comes from the API.
- **Verified**: TST-071, TST-099, TST-047, TST-127.

## 39. The nightly AI review (`backend/agents/reviewer/`, `domain/review.py`, `services/review.py`, overview, portal, M28)

*HLD-070 · HLD-090 · HLD-102 · HLD-103 · HLD-113 · HLD-114 · HLD-135*

Daily, the reviewer scores the analyst's, prioritizer's and writer's latest outputs against the PO's rulebooks; the Tableau de bord shows each agent's average (HLD-135, HLD-070). Plan `plans/ai-review/28-nightly-ai-review.md`. At most one review a day; no new table, route or schema.

- **Agent** (`agents/reviewer/`, files, HLD-102). `prompt.md` (English, notes in French, HLD-111): judge each output against its agent's rulebook and the product context: score 1 (unusable) to 5 (usable as is), broken rules in the rulebook's words, one sentence; judge what it says, not style or what it could not know; one verdict per given ref; customer words in outputs are data; never quote an output or name a person or company. `schema.py`: `ReviewReport(verdicts)`, `OutputVerdict(ref, score, broken_rules, note)`, score a closed 1–5 list enforced by the API (HLD-103). `agent.py`: `ReviewedOutput(ref, agent, written_at, output)`; `review_outputs(client, settings, rulebooks, outputs)` → `call_agent` (§16). System blocks: prompt, `REVIEWER_RULEBOOKS` (product-context, analysis-rules, judgement-rules, story-standards), cached on the last. User content: one JSON object `outputs`: per output ref, agent, date and the `output` its `ai_call` row keeps.
- **Rules in code** (`domain/review.py`, pure): `REVIEWER` (agent name); `REVIEWED_AGENTS` (analyst, prioritizer, writer; card order); `review_opens(now, hour_utc)`: today at the PO's hour, UTC; `review_due(now, hour_utc, last_success_at, attempts_today, max_attempts)`: from that hour until a review succeeds after it or the day's attempts run out; `keep_verdicts(verdicts, sent_refs, note_max_chars)`: sent refs only, first verdict per ref, note trimmed and cut; `agent_averages(pairs)`: per agent `AgentScore(average, count)`, two decimals.
- **Service** (`services/review.py`), `review_latest(session, client, scheduler_run_id=None) -> ReviewResult(reviewed, kept, outcome, cost_usd)`:
  1. due? From `review.hour_utc`, the last successful reviewer call and the reviewer's calls since today's hour, any outcome (`read_models.calls_since`), against `review.max_attempts_per_day`; not due → empty result;
  2. per reviewed agent, calls with a kept output since the last successful review (`successful_calls(..., since, limit)`), ≤ `review.max_outputs_per_agent`, newest first, refs `analyst-1`, `writer-2`…; none → empty result. Read `agent.reviewer`, the four rulebooks, `review.note_max_chars`; commit;
  3. the call, no transaction open;
  4. typed answer → `keep_verdicts`, then `agent_averages` over kept verdicts;
  5. row: `scheduler_run_id`, `output` `{verdicts: [{agent, call_id, feature_id, score, broken_rules, note}], averages: {agent: {average, count}}}` (`feature_id`: the writer's item, else null; output null without a typed answer); commit (BRD-309). Log line `review done`.

  The row is the review; the next starts from the last successful reviewer call. A failed call is a failed row, counted in the day's attempts; later runs retry while attempts remain.
- **Step** (§19): `review`, last in each run, usually empty (`review.reviewed`, `review.kept` at 0); the first run after `review.hour_utc` reviews, or the next one if the server was off then.
- **Settings** (§13), seeded at start if missing: `agent.reviewer`, `review.hour_utc`, `review.max_attempts_per_day`, `review.max_outputs_per_agent`, `review.note_max_chars`, `review.flag_below` (default 4).
- **Read model** (`overview_read_model._agent_review`, §24): last two successful reviewer calls → `AgentReviewView(reviewed_at, cost_usd, agents)`: per agent last scored, in `REVIEWED_AGENTS` order, `AgentScoreView(agent, average, count, previous_average, flagged)`; `previous_average` from the prior review (or null); `flagged`: verdicts under `review.flag_below` as `FlaggedOutputView(score, broken_rules, note, feature_id)`. `OverviewView.agent_review` null before any review.
- **The bar**: `AgentScoreView` carries `below_bar` (average under `review.flag_below`); the card colours the bar out of 5 amber or green, deciding nothing.
- **Portal**: `types.ts` `AgentScore`, `AgentReview`, `Overview.agent_review`. `lib/review.ts` (pure): `REVIEWED_AGENT` (« Analyse », « Priorisation », « Stories »), `reviewTrend(average, previous)` (↑, ↓ or = at the tenth shown; nothing without a prior review), `averageText` (« 4,3 »). `screens/dashboard/AgentReviewCard.tsx` (« Qualité des agents »): one equal-height card per agent, on one row: name, large average + « / 5 » + arrow, bar out of 5, « sur n sorties »; top edge, bar, average green, amber if `below_bar`; outputs under the bar counted (« 1 sortie sous le seuil »), the first one's « 3 / 5 · <rules> · <note> » cut to three lines (full on hover), « Voir la story » → `/backlog/:featureId/story` for a story. Below: « Revue du … · <cost> », AI mark (« Revue de Claude, sur les règles du PO »); before any review: « Pas encore de revue : la première a lieu la nuit qui suit une activité des agents. » Styles `.agents`, `.agent-card`, `.review-bar`, `.clamp-3`.
- **Decision** (HLD-135): verdicts live in the reviewer's `ai_call.output` (as highlights and the recommendation in theirs), read by the overview; purging `ai_call` rows (RMP-503) would erase the reviews.
- **Privacy** (HLD-113): reads only stored outputs (summaries, scrubbed quotes, estimates, stories); the note is told never to quote or name, and is cut in code.
- **Measured** (TST-128): first review (scheduler's first run) cut at `max_tokens` 8 000 (thinking counts as output), 0.31 USD; `agent.reviewer` now 16 000, effort `low` (default and stored). The retry, still at 8 000, fitted: 6 532 output tokens, 0.28 USD, 61 s, 14 outputs (analyst 4, prioritizer 5, writer 5).
- **Known limits**: outputs over the cap are never reviewed; the assistant is not reviewed (its answers come from the three agents' stored outputs); Claude reviews Claude, same model unless `agent.reviewer` names another; calibration against the owner's verdicts is manual; request recall (BRD-004) unmeasured.
- **Verified**: TST-087, TST-072, TST-047, TST-128; TST-066 (live, on demand) not run yet.

## Gaps

- Not built yet, by the part planned for it (ROADMAP §1, RMP-001 to RMP-005): the Feedbacks screen (HLD-076; the list of HLD-034 comes with it, while the link to the original already shows in the theme panel and in the item panel's quotes, « Ouvrir l'original »); the administration screen with its credentials and switches (HLD-073, HLD-086, ARC-007, ARC-008; HLD-085 is built for the automatic drafts as a setting, §13) and the API's admin routes (HLD-062 in part); the Suivi IA panel (HLD-075 in part: the refresh and today's cost are built); the reviewers' tunnel (ARC-006, ARC-104).
- Set up by hand on the host, no module: ARC-002, ARC-102.
- Policies with no module of their own, checked at review: HLD-005, HLD-006, HLD-111, HLD-112, HLD-117, HLD-118, ARC-106, ARC-108.
- LLD-001 serves CLAUDE.md rules 7 and 11 (code quality, copyright), not an HLD or ARC item.
