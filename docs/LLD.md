# PO Partner — Low-Level Design

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.4, 2026-11-19. Scope: modules, functions, schemas, configuration, error handling, runtime details. Grows with the build, one section per module; what exists is marked with the module that built it. Every section is an item: `LLD-0nn` is §n (sections are only ever appended, above Traceability, so the two never drift). The register in Traceability, the last section, lists each item with the HLD and ARC items it builds; the TEST_BOOK items trace to these. Product design is HLD, infrastructure ARCHITECTURE, requirements BRD.

## 1. Project

- `code/` is the Python project root, the Docker build context and the deploy root: `pyproject.toml`, `uv.lock`, `compose.yaml`, `.env.example`, then `backend/` (the package), `portal/`, `scripts/`, `tests/`. Outside it: `docs/`, `plans/` (not versioned), `private/` (secrets, not versioned), `CLAUDE.md`, `JOURNAL.md`. Paths in this document are relative to `code/`.
- Project `po-partner`, Python `>=3.12,<3.13`, build backend hatchling, package `backend` importable from the root (`python -m backend.scheduler`, later `uvicorn backend.api.main:app`).
- Dependencies are locked with uv (`uv lock` in `code/` on the Mac, the one Mac-side step besides editing and linting); the image installs them with `uv sync --frozen`.

| Dependency | Why | Since |
| --- | --- | --- |
| `sqlmodel` | tables and queries, SQLAlchemy 2 and pydantic underneath | M1 (engine), M2 (tables) |
| `psycopg[binary]` | Postgres driver with bundled libpq | M1 |
| `pydantic-settings` | configuration from the environment | M1 |
| `httpx` | the Airtable source's HTTP client | M3 |
| `anthropic` (2.10) | the Claude Python SDK, called directly (HLD-101); brings its own HTTP client, `httpx2` | M5 |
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
| `services` | `backend/services/ingest.py`, `analyse.py` | M4 ingest; M7 analyse |
| `agents` | `backend/agents/runtime.py`, `analyst/` | M5 runtime; M6 analyst (`prompt.md`, `schema.py`, `agent.py`) |
| `domain` | `backend/domain/enumerations.py`, `pseudonym.py`, `cost.py`, `text.py`, `scrub.py`, `guardrails.py`, `merge.py`, `trends.py` | M2: enumerations shared across layers (channels, statuses, outcomes; M5 effort levels; M7 feature kinds); M4 customer key; M5 cost of a call; M7 text comparison, scrub, guardrails, merge, trends |
| `repository` | `backend/repository/database.py`, `tables.py`, `settings.py`, `ingest_queries.py`, `analyse_queries.py` | M1 engine; M2 tables, lifecycle, settings store; M4 ingest queries; M7 analyse queries and the analysis lock; queries per module |
| defaults | `backend/defaults/` | M2: `settings.json`; M6: `rulebooks/product-context.md`, `analysis-rules.md`; seeded into `settings` at start |
| `sources` | `backend/sources/source_item.py`, `airtable.py` | M3: `SourceItem`, `FetchResult`, `SourceError`; the Airtable connector |

Each layer's `__init__.py` states what the layer owns and what it never does (HLD-013).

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
| `ANTHROPIC_API_KEY` | `SecretStr` | required | both processes (agent calls) | `.env`; a Console key. Passed to the SDK by `create_claude_client`, so `Config` stays the one reader of the environment |

A missing or invalid value raises pydantic's `ValidationError` at start; the process exits non-zero with the traceback. Deliberate: a misconfigured container must fail loudly, not run with defaults.

## 4. Logging (`backend/logging_config.py`)

`configure_logging(level)` replaces the root handlers with one stdout handler and a `JsonFormatter`; calling it twice never duplicates lines. One record is one JSON line:

```json
{"time": "2026-11-18T16:54:14.088+00:00", "level": "INFO", "logger": "backend.scheduler", "message": "database reachable"}
```

Fixed fields `time` (UTC, milliseconds), `level`, `logger`, `message`; then every key passed with `extra=`; then `exception` when one is attached. Rules: the logger receives identifiers and counts, never customer text (HLD §8.1); `extra` keys must not reuse a `LogRecord` attribute name (`process`, `name`, `module`, ...), the standard library raises `KeyError` at the call site. One library guard (M5): the Claude SDK's logger (`anthropic`) writes every request, prompt included, at DEBUG, so `configure_logging` keeps it at INFO or above whatever `LOG_LEVEL` says. At INFO the SDK's HTTP client logs only the URL and the status.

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

Two families. `tests/automatic/` is the build's, grown with each module: `unit/` (pure functions, configuration), `contract/` (the compose Postgres, the sources on recorded responses), `live/` (the real sources, on demand), `evals/` (agent evaluation sets, M9, on demand, cost money). `tests/functional/` is the owner's; the build never writes there. `pytest` runs `unit` and `contract` (`testpaths`) and gates every deploy; `pytest tests/automatic/live` or `.../evals` run by explicit path. Everything runs inside the image on the server, by hand with `docker compose run --rm test [path]`; `-p no:cacheprovider` because the runtime user cannot write `/app`. Details per test in TEST_BOOK.

## 11. Error handling conventions

- Configuration errors fail at process start, loudly.
- The scheduler logs the exception and exits 1 when the database cannot be prepared (M1, M2); M8 turns run-time failures into a recorded failed run that does not stop the loop.
- `MissingSettingError` (a `KeyError`) when code reads a settings key that is absent: the defaults were not seeded or the key was removed. Loud on purpose, never a silent default.
- Ingest (M4) catches nothing: a `SourceError` is raised before any write, any other error leaves the transaction to the caller's `session_scope`, which rolls back. Rows and cursor stay as they were and the next run retries.
- Claude calls (M5) never raise for what the API answers: a refusal, a truncated answer, an answer outside the schema or an `anthropic.APIError` after the SDK's retries becomes an outcome on the returned `ai_call` row (§16), and the calling service decides. Wrong agent settings raise `ValidationError` before any request; any other exception is a bug and propagates.
- Guardrails (M7) never raise on an answer: whatever breaks a rule is dropped or emptied, and counted (§18).
- Analyse (M7): an `error` outcome counts no attempt; a refused, cut or invalid answer counts one for each feedback of the batch; a feedback left out of a usable answer counts one; at `analysis.max_attempts` the feedback is `failed`. A `SourceError` while re-reading raises before any write. Any exception after the `ai_call` commit propagates, and the caller's `session_scope` rolls the merge back.
- Later modules add their rules here.

## 12. Schema (`backend/repository/tables.py`, M2)

Conventions: UUID v4 primary keys generated in Python (`id`); every timestamp `timestamptz` in UTC (`utc_now()`); enumerations are `StrEnum` in code (`backend/domain/enumerations.py`, importable by every layer) and `varchar(32)` in the database; documents owned by another module are `jsonb`. Keys and purposes are in HLD §8.2; who writes each table is in the class docstring.

| Table | Columns (type) | Constraints |
| --- | --- | --- |
| `customer` | `id` uuid, `key` varchar, `segment` varchar?, `tier` varchar?, `first_seen_at`, `last_seen_at` timestamptz | PK `id`; unique `key` |
| `feedback` | `id`, `customer_id` uuid, `source` varchar (`airtable` `gmail` `jira`), `source_ref` varchar, `link` varchar?, `received_at`, `written_at` timestamptz, `language` varchar?, `status` varchar (`ingested` `analysed` `failed`), `analysis` jsonb?, `analysis_attempts` int, `ingested_at`, `analysed_at`? timestamptz | PK `id`; FK `customer_id`; unique (`source`, `source_ref`) `feedback_source_ref_unique` |
| `theme` | `id`, `name` varchar, `description` varchar?, `trend` varchar (`new` `rising` `stable` `declining`), `counts_by_week` jsonb, `created_at`, `updated_at` | PK `id`; unique `name` |
| `feedback_theme` | `feedback_id`, `theme_id` uuid | PK both; FKs |
| `feature` | `id`, `theme_id` uuid?, `kind` varchar (`feature` `bug`), `title`, `description`?, `status` varchar (`candidate` `selected` `discarded`), `rice` jsonb?, `score` float?, `rank` int?, `moscow` varchar? (`must` `should` `could` `wont`), `moscow_rationale`?, `evidence_count` int, `evidence_changed_at`?, `prioritised_at`?, `created_at`, `updated_at` | PK `id`; FK `theme_id` |
| `feature_feedback` | `feature_id`, `feedback_id` uuid, `quote` varchar?, `created_at` | PK both; FKs |
| `scheduler_run` | `id`, `started_at`, `finished_at`?, `status` varchar (`running` `ok` `failed`), `counts` jsonb, `errors` jsonb | PK `id` |
| `ai_call` | `id`, `scheduler_run_id` uuid?, `agent`, `model`, `effort`?, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens` int, `cost_usd` numeric(12,6), `latency_ms` int, `outcome` varchar (`ok` `error` `refusal` `invalid_output`), `error` varchar?, `output` jsonb?, `created_at` | PK `id`; FK `scheduler_run_id` |
| `source_cursor` | `source` varchar, `cursor` varchar?, `updated_at` | PK `source` |
| `settings` | `key` varchar, `value` jsonb, `version` int, `updated_at` | PK `key` |

`?` marks a nullable column. `feature.rice` holds one entry per input (`reach`, `impact`, `confidence`, `effort`) with `value`, `rationale`, `locked`; its schema is owned by the domain (M10, M11). `feedback.analysis` is the guarded analysis of the feedback, without its batch ref (§18). `feedback.written_at` is the date the author wrote it when the source carries one, else `received_at`. Loaded rows hold enumeration columns as `str`; code that needs the type converts once (`Source(row.source)`). M7 added `feature.kind`, `feedback.written_at`, `feedback.analysis_attempts` and recreated the database volume, which held only unedited defaults (ARC-110).

## 13. Settings store (`backend/repository/settings.py`, M2)

- `read_setting(session, key)` returns the value or raises `MissingSettingError`.
- `read_rulebook(session, name)` reads `rulebook.<name>` the same way (M6).
- `write_setting(session, key, value)` inserts, or replaces the value with `version + 1` and a new `updated_at`. The admin screen and the seeder are the only writers.
- `seed_default_settings(session, defaults_dir)` inserts the absent keys from `backend/defaults/settings.json` and one `rulebook.<name>` per `backend/defaults/rulebooks/<name>.md`; a present key is never touched, so the PO's edits survive every restart.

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
| `rulebook.product-context` | Taskflow, its plans, the PO and capacity, the roles and product areas of the form, quarter goals (invented defaults, the owner replaces them), constraints; French | analyst (M6), later every agent |
| `rulebook.analysis-rules` | theme naming, the six request kinds, urgency, what makes one candidate, quotes, and the trend rule in words without its numbers (M7); French | analyst (M6) |

Each module adds the keys it consumes, with their defaults, in the module that introduces them.

## 14. Sources (`backend/sources/`, M3)

`source_item.py` is the contract between a source and flow A.

- `SourceItem` (frozen): `source`, `source_ref`, `received_at` (timezone-aware, validated), `written_at` (the date its author wrote it, when the source carries one; timezone-aware, validated, M7), `link`, `plan`, `role`, `area`, `nps_score`, and `author`, `email`, `text` excluded from `repr` and `str`, so a log line or an exception never shows identity or content.
- `FetchResult(items, next_cursor)`.
- `SourceError(source, status, message)`: HTTP status or `None` for a network failure, the source's own error message, never a record. The scheduler's next run is the retry.

### Airtable (`airtable.py`)

- `AirtableSource(token, base_id, table_id, client=None)`: records endpoint `/v0/{base}/{table}`, record link `https://airtable.com/{base}/{table}/{record}`, Bearer header on every request; the `httpx.Client` is injectable, the offline tests use `MockTransport`. Timeout 30 s.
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

`IngestResult(fetched, stored, already_known, skipped_blank)`; `fetched` is the sum of the other three. Rows and cursor share one transaction; the unique `(source, source_ref)` is the backstop.

Customer fields: `tier` = `plan`, `segment` = `role`, both as given by the source; a non-empty value in a newer item replaces the stored one. `first_seen_at` and `last_seen_at` come from `written_at` (M7). No advisory lock: only the scheduler runs ingest, one step at a time. M8 calls the service inside `session_scope` and builds the connector from `Config`.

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
| answer fails the schema | `invalid_output` | error count, first error type and field; never the answer |
| `anthropic.APIError` | `error` | class, HTTP status, API error type, request id, API message; 300 characters at most |
| otherwise | `ok` | none |

The row: `agent`, `model` (the model that answered: the fallback model after a refusal), `effort`, the four token counts, `cost_usd`, `latency_ms` (wall clock, retries included), `outcome`, `error`. Left to the calling service: `output` (what it keeps after its guardrails, never the raw answer) and `scheduler_run_id`. An `error` row has zero tokens and zero cost.

Cost: each attempt in `usage.iterations` (one on an ordinary answer, two after a fallback) is priced at the model that ran it; the API may leave an attempt's model out, then a `message` attempt ran on `model` and a `fallback_message` attempt on `fallback_model`. Without iterations, the top-level usage at `response.model`. Tokens are the sum over the attempts.

One log line per call, `claude call`, INFO when ok, WARNING otherwise: agent, model, effort, outcome, the four token counts, cost, latency, error. Never the prompt or the answer.

### Cost (`backend/domain/cost.py`)

`ModelPrice(input, output, cache_read, cache_write)` in USD per million tokens; `TokenUsage(input_tokens, output_tokens, cache_read_tokens, cache_write_tokens)`, addable; `cost_usd(usage, price)` returns a `Decimal` rounded half up to six places, the scale of `ai_call.cost_usd`. Thinking is billed as output and already counted there by the API.

## 17. Analyst agent (`backend/agents/analyst/`, M6)

Files, not a framework (HLD-102): `prompt.md` (English, HLD-111), `schema.py`, `agent.py`. The analyst decides nothing and writes nothing; guardrails, merge, trends and storage are the analyse service's (M7).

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
- Limits, stated in the TEST_BOOK: a third person's name is not recognised (BRD-705), accents must match, and a two-part suffix such as `co.uk` names no company.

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
| blank highlights are dropped, then at most `max_highlights` kept | `highlights_dropped` |
| every text the analyst wrote (summaries, titles, quotes, theme names and descriptions, candidate descriptions, highlights) goes through the scrubber | `identity_scrubbed` (replacements) |

Enumerations need no check: the schema enforces them. An empty value is stored as null.

### Merge (`backend/domain/merge.py`)

`plan_merge(report, known_theme_keys, known_features) -> MergePlan`, pure. `KnownFeature(id, title, kind)` describes a feature that is not discarded.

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

1. Read `AnalysisSettings` (batch size, attempts, free mail domains, `GuardrailLimits`, `TrendRule`). Choose the batch: the oldest `ingested` feedback with an attempt, alone; else up to `analysis.batch_size` of the oldest `ingested` ones by `written_at`, then `ingested_at`, then `id`. Only sources that have a connector count. An empty batch commits and returns.
2. Read the analyst's settings and rulebooks, every theme (name, description, id by normalised name) and the open features; snapshot what is needed; commit.
3. `fetch_by_refs` per source. A record absent from its source, or with a blank text, is gone.
4. Every record gone: mark the feedbacks `failed`, commit, return. Otherwise build the `AnalystItem`s (row: id, channel, `written_at`; source: plan, role, area, NPS, text) and call `analyse_batch`.
5. On a typed answer, run `guard_report`, with a `Scrubber` built from the authors and emails of the re-read items, and log the corrections by rule when there are any. Set the row's `scheduler_run_id` and its `output` (the guarded report as JSON, highlights included; null otherwise). Add the row, mark the gone feedbacks `failed`, commit.
6. Depending on the outcome:
   - `error`: return.
   - No guarded answer (refusal, cut, schema): one attempt for each feedback sent, `failed` at the limit; commit.
   - A guarded answer: `plan_merge`, then create the new themes. Store each analysis (`analysis` without `ref`, `language`, status `analysed`, `analysed_at`). Raise each existing feature's `evidence_count`, `evidence_changed_at` and `updated_at`; create the new features (status `candidate`, `evidence_count`, `evidence_changed_at`, `theme_id` when the theme is known). Flush, then add the `feedback_theme` and `feature_feedback` rows (an empty quote stored as null). Count an attempt for each missing ref. Recompute `counts_by_week` and `trend` for every theme from `written_dates_by_theme`, the day of the run in UTC; commit.

`AnalyseResult(busy, batch, analysed, missing, failed, new_features, evidence_added, corrections, outcome, cost_usd)`: counts of feedbacks unless named otherwise. `outcome` is null when no call was made. One log line, `analyse done`, carries these fields and never content. M8 stores the counts in `scheduler_run.counts`.

No transaction is open during the source reads or the Claude call. The `ai_call` row is committed before the merge, so it survives a merge that fails.

### Queries (`backend/repository/analyse_queries.py`)

- `analysis_lock(engine)`: a context manager that yields whether the lock was taken. It runs `pg_try_advisory_lock(7_410_002)` on a connection of its own, commits so no transaction stays open, and unlocks on that connection at exit. The service gets the engine from `session.get_bind().engine`, which also works in the tests, where the session is bound to a connection.
- `oldest_ingested(session, sources, limit, *, retries_only)`, `all_themes`, `open_features` (not discarded, oldest first), `written_dates_by_theme` (theme id → the UTC days its feedbacks were written).

## Traceability

The register of this document: every section, the HLD and ARC items it builds, and the module that built it. The TEST_BOOK names the tests that verify each item (TEST_BOOK Traceability).

| ID | Item | Built in | Traces to |
| --- | --- | --- | --- |
| LLD-001 | Project: package, dependencies, quality tooling | M1 | CLAUDE.md rules 7 and 11 |
| LLD-002 | Backend module layout | M1, M5, M6, M7 | HLD-013 |
| LLD-003 | Configuration | M1, M3, M4, M5 | ARC-010 |
| LLD-004 | Logging, the SDK logger guard | M1, M5 | ARC-015, HLD-004, HLD-113 |
| LLD-005 | Database access and lifecycle | M1, M2 | ARC-013, ARC-110, HLD-014 |
| LLD-006 | Scheduler entry point (the loop comes with M8) | M1 | ARC-001, ARC-101, HLD-012, HLD-107 |
| LLD-007 | Image | M1 | ARC-001, ARC-009 |
| LLD-008 | Compose services | M0, M1 | ARC-001, ARC-003, ARC-004, ARC-014, ARC-101, ARC-103, ARC-105, ARC-107 |
| LLD-009 | Deploy loop | M0, M1 | ARC-012 |
| LLD-010 | Tests layout | M1 | ARC-012, ARC-109 |
| LLD-011 | Error handling conventions | M1, M4, M5, M7 | HLD-030, HLD-031, HLD-090 |
| LLD-012 | Schema | M2, M7 | HLD-051 to HLD-061, HLD-108 |
| LLD-013 | Settings store | M2, M5, M6, M7 | ARC-011, HLD-060, HLD-080, HLD-082, HLD-084, HLD-110 |
| LLD-014 | Sources: Airtable (Gmail and Jira to come) | M3, M7 | ARC-005, HLD-010, HLD-030, HLD-106 |
| LLD-015 | Ingest: customer key, service, queries | M4, M7 | HLD-004, HLD-030, HLD-050, HLD-052, HLD-119 |
| LLD-016 | Agent runtime | M5 | ARC-005, ARC-017, HLD-057, HLD-090, HLD-101, HLD-103, HLD-110, HLD-120 |
| LLD-017 | Analyst agent: input, schema, defaults | M6, M7 | HLD-004, HLD-020, HLD-080, HLD-082, HLD-102, HLD-103, HLD-111, HLD-113, HLD-114 |
| LLD-018 | Analyse: text comparison, scrub, guardrails, merge, trends, service, queries | M7 | HLD-003, HLD-004, HLD-014, HLD-024, HLD-031, HLD-040, HLD-050, HLD-052, HLD-053, HLD-054, HLD-113 |

### Gaps

- Not built yet, by the module or part planned for it. M8 (scheduler loop): ARC-016. M11 (scoring): the scoring part of HLD-024. HLD-003 is met for the analyst (LLD-017, LLD-018) and waits for the other agents. M10 and M11 (prioritisation): HLD-001, HLD-002, HLD-021, HLD-032, HLD-081, HLD-104. Writer: HLD-022, HLD-033, HLD-036, HLD-083, HLD-116. API and assistant: HLD-011, HLD-015, HLD-023, HLD-035, HLD-037, HLD-038, HLD-039, HLD-062, HLD-105, HLD-115. Portal and administration: HLD-034, HLD-070 to HLD-075, HLD-085, HLD-086, HLD-109, ARC-006, ARC-007, ARC-008, ARC-104.
- Set up by hand on the host, no module: ARC-002, ARC-102 (TEST_BOOK, hand checks of M0).
- Policies with no module of their own, checked at review: HLD-005, HLD-006, HLD-111, HLD-112, HLD-117, HLD-118, ARC-106, ARC-108.
