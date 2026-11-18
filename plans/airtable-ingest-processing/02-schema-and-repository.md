# M2 — Schema and repository

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Status: **done**, 2026-11-18. Part 1, module 2. Results at the end. Decided by the owner: table name stays `settings` (the one exception to singular names), English identifiers, full Part 1 shapes, rulebook content in M6.

## Goal

The ten tables of Part 1 exist as SQLModel classes, are created at process start, and the `setting` table is seeded from default files. Later modules write rows through repository functions; none of them defines a column.

## What M2 proves

`deploy.sh` green; the scheduler logs `database ready`; `\dt` on the server shows ten tables; the seeded setting is there; the contract tests prove idempotent creation, idempotent seeding that never overwrites a PO edit, and the uniqueness that makes ingest idempotent.

## Decisions

- **[decided: `settings`] Table name.** Rule 8 says singular table names; the owner keeps `settings` for the configuration store as the one accepted exception, recorded in rule 8. The class is `Setting`, one row.
- **[decided] Status values are English identifiers in the database**, French labels in the portal: `feedback.status` `ingested` / `analysed`; `feature.status` `candidate` / `selected` / `discarded` (HLD wrote `candidat, retenu, écarté`, those become the labels). Rule 8 and D-11: identifiers in English. HLD §8.2 updated.
- **[decided] Full Part 1 shapes now.** `feature` gets its RICE, score, rank and MoSCoW columns although Part 2 fills them: `create_all` cannot add a column later without recreating the volume, and the HLD already specifies them. Nullable until used. `story`, `explanation`, `conversation` wait for their parts.
- **[decided] Rulebook content moves to M6.** M2 ships the seeding mechanism and the one key the HLD already fixes, `analysis.batch_size = 40`. Each later module adds the keys it consumes to the default file, the same rule as `config.py`. No placeholder rulebooks.
- **Identifiers**: UUID v4 generated in Python (`uuid4`), primary keys named `id`; link tables use a composite primary key.
- **Timestamps**: every column is `timestamptz`, every value UTC and timezone-aware; one helper `utc_now()`.
- **Enumerations**: Python `StrEnum` in code, plain `varchar` in the database. No native Postgres enum type: adding a value would need an `ALTER TYPE` that `create_all` never issues.
- **Documents**: `jsonb` columns for what the LLM produces or what has no fixed shape: `feedback.analysis`, `feature.rice`, `theme.counts_by_week`, `ai_call.output`, `scheduler_run.counts` and `errors`, `setting.value`. Their payload schema belongs to the module that writes them (the analyst schema in M6, the domain in M7) and is documented in the LLD when it arrives.
- **Uniqueness**: `feedback (source, source_ref)` unique, which makes ingest idempotent; `customer.key` unique; `theme.name` unique.
- **Schema creation**: `prepare_database(engine, defaults_dir)` runs `create_all` then seeds the defaults, under a Postgres advisory lock so `api` and `scheduler` starting together never race on `CREATE TABLE`. Called by the scheduler at start (M1's plumbing check grows into it); the `api` process will call it too.
- **Seeding**: `backend/defaults/settings.json` holds scalar defaults; `backend/defaults/rulebooks/<name>.md` (from M6) seeds `rulebook.<name>`. A key already present is never overwritten: the PO's edits win. `write_setting` bumps `version` and `updated_at`.
- **Sessions**: `session_scope(engine)` context manager, commit on success, rollback on error, one per unit of work. Contract tests run inside a transaction that is rolled back, so they never leave rows in the shared database.

## Tables

| Table | Columns | Keys and constraints |
| --- | --- | --- |
| `customer` | `id`, `key` (HMAC hex, D-19), `segment`, `tier`, `first_seen_at`, `last_seen_at` | PK `id`; unique `key` |
| `feedback` | `id`, `customer_id`, `source` (`airtable` `gmail` `jira`), `source_ref`, `link`, `received_at`, `language`, `status`, `analysis` jsonb, `ingested_at`, `analysed_at` | PK `id`; FK `customer_id`; unique (`source`, `source_ref`) |
| `theme` | `id`, `name`, `description`, `trend` (`new` `rising` `stable` `declining`), `counts_by_week` jsonb, `created_at`, `updated_at` | PK `id`; unique `name` |
| `feedback_theme` | `feedback_id`, `theme_id` | PK (`feedback_id`, `theme_id`); FKs |
| `feature` | `id`, `theme_id`, `title`, `description`, `status`, `rice` jsonb (value, rationale, locked per input), `score`, `rank`, `moscow`, `moscow_rationale`, `evidence_count`, `evidence_changed_at`, `prioritised_at`, `created_at`, `updated_at` | PK `id`; FK `theme_id` nullable |
| `feature_feedback` | `feature_id`, `feedback_id`, `quote` (scrubbed), `created_at` | PK (`feature_id`, `feedback_id`); FKs |
| `ai_call` | `id`, `scheduler_run_id`, `agent`, `model`, `effort`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `cost_usd` numeric, `latency_ms`, `outcome` (`ok` `error` `refusal` `invalid_output`), `error`, `output` jsonb, `created_at` | PK `id`; FK `scheduler_run_id` nullable (a conversation FK comes with the chat part) |
| `scheduler_run` | `id`, `started_at`, `finished_at`, `status` (`running` `ok` `failed`), `counts` jsonb, `errors` jsonb | PK `id` |
| `source_cursor` | `source`, `cursor`, `updated_at` | PK `source` |
| `settings` | `key`, `value` jsonb, `version`, `updated_at` | PK `key` |

Never stored anywhere: raw text, names, emails, companies, prompts (HLD §8.1).

## Files

| File | Content |
| --- | --- |
| `backend/repository/tables.py` | the ten classes, the `StrEnum`s, `utc_now()`; about 200 lines, one docstring per table saying who writes it |
| `backend/repository/database.py` | adds `create_all`, `session_scope`, `prepare_database` (advisory lock, create, seed) |
| `backend/repository/settings.py` | `read_setting`, `write_setting`, `seed_default_settings` |
| `backend/defaults/settings.json` | `{"analysis.batch_size": 40}`; grows per module |
| `backend/scheduler/__main__.py` | plumbing check becomes: connect, `prepare_database`, log `database ready` |
| `tests/contract/test_schema.py` | ten tables exist after `prepare_database`; second call is a no-op; `(source, source_ref)` rejects a duplicate; timestamps come back timezone-aware |
| `tests/contract/test_settings.py` | seed inserts the defaults at version 1; a second seed changes nothing; a PO edit survives a reseed; `write_setting` bumps the version; reading a missing key raises `MissingSettingError`, because a seeded key that is absent is a misconfiguration and must be loud |
| `tests/unit/test_tables.py` | every table name is singular snake_case and matches its class; every enum value is lowercase ASCII |
| `docs/LLD.md` | §12 Schema: the table above with types; §13 Settings mechanism; §5 updated |
| `docs/HLD.md` | §8.2: English status identifiers |
| `CLAUDE.md` | rule 8: `settings` is the accepted exception |
| `docs/TEST_BOOK.md` | the new tests and the hand checks |
| `JOURNAL.md` | one entry |

## Steps

1. Owner decides the four **[decide]** points.
2. Write `tables.py`, extend `database.py`, write `settings.py`, the default file, the entry point.
3. Write the tests; lint on the Mac.
4. `scripts/deploy.sh`: build, tests, up. The database volume is recreated once (`docker compose down -v` on our project only) if an earlier run left a half schema; not expected on a fresh volume.
5. Verify, update LLD, HLD, Architecture, CLAUDE.md, Test book, journal.

## Verification (on the server)

- `deploy.sh` green; scheduler exits 0 with `database ready`.
- `docker compose exec postgres psql -U po_partner -c '\dt'`: ten tables, singular names.
- `select key, value, version from settings`: the seeded key at version 1.
- Second deploy: still ten tables, still version 1 (idempotent).
- Test count and timing in the journal; host counts unchanged.
- Owner verifies: the `\dt` output in the journal.

## Not in M2

Reading or advancing cursors (M4), writing `ai_call` (M5) and `scheduler_run` (M8) rows, the analysis payload schema (M6), merge (M7), credentials in `setting` (admin part).

## Risks

- A later column change needs a volume reset until a migration tool arrives (I-10): acceptable while the data is re-ingestable from the sources; the Part 1 shapes are fixed now to make this rare.
- `create_all` run by two processes at once: covered by the advisory lock.
- Contract tests sharing the product database: the rollback pattern leaves nothing behind; `prepare_database` itself is idempotent so running it in tests is harmless.

Rough effort: 2 h.

## Result (2026-11-18)

| Check | Result |
| --- | --- |
| `deploy.sh` | build, `21 passed` in 0.9 s, `up`; green on the first run |
| `scheduler` | exits 0, one JSON line `database ready`, `settings_seeded` 0 (the test suite's engine fixture seeded first) |
| Tables | `ai_call customer feature feature_feedback feedback feedback_theme scheduler_run settings source_cursor theme`: ten, as planned |
| Settings | `analysis.batch_size` = 40, version 1; still version 1 after a second scheduler run |
| Catalogue | `feedback_source_ref_unique` present; 17 `timestamptz` columns, 0 naive |
| Tests | 21: 4 config, 3 logging, 3 schema conventions, 1 round-trip, 2 entry point, 3 schema, 5 settings |
| Host | containers 25, networks 12, volumes 238, unchanged; disk 48 GB free |
| Documents | LLD §5, §6, §11 updated, §12 schema and §13 settings store added; Test book; HLD §8.2 status identifiers; CLAUDE.md rule 8 exception |
