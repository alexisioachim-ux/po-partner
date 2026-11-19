# PO Partner — Test book

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: unit tests, contract tests, evals, demo script checks, and what was verified by hand. Grows with the build, one entry per module.

## 1. How tests run

Two families. **Automatic tests** (`code/tests/automatic/`) are the build's and grow with each module: `unit/` and `contract/` run by default and gate every deploy; `live/` (real sources) and `evals/` (agents, cost money) run on demand by path. **Functional tests** (`code/tests/functional/`) are designed by the owner; the build never writes there.

Everything runs on the server, inside the `backend` image, never on the Mac (CLAUDE.md, development process). `code/scripts/deploy.sh` runs the default suite between the image build and `docker compose up`; a failing test stops the deploy. By hand in `/opt/po-partner`: `docker compose run --rm test` (default), `docker compose run --rm test pytest tests/automatic/live` (real Airtable base, about 4 s). Lint inside the image: `docker compose run --rm --no-deps test sh -c 'ruff check --no-cache backend tests && ruff format --check --no-cache backend tests'`.

Current count: 63 automatic tests by default, about 0.7 s; 2 live tests on demand.

## 2. Unit tests (`tests/automatic/unit/`)

| File | Checks |
| --- | --- |
| `test_config.py` | `DATABASE_URL` and `LOG_LEVEL` read from the environment; `LOG_LEVEL` defaults to `INFO`; a missing `DATABASE_URL`, a missing `AIRTABLE_TOKEN`, a missing or too short `PSEUDONYM_SECRET` or an unknown level fails with `ValidationError`; the token and the secret are `SecretStr`s that never print |
| `test_logging_config.py` | one record becomes one JSON line with `time` (UTC), `level`, `logger`, rendered `message` and the `extra` fields, without the record's internals; an attached exception appears under `exception`; configuring twice keeps one handler |
| `test_tables.py` | ten tables, singular snake_case names (`settings` excepted); every enumeration value is a lowercase identifier; every timestamp column is `timestamptz` |
| `test_pseudonym.py` | the customer key is stable, 64 hexadecimal characters, without the identity; case, spaces and accent encoding are ignored; email wins over name, name over the item; blank counts as absent; each anonymous item is its own customer, per source; a name written like an email is not that email; another secret gives another key |

## 3. Contract tests (`tests/automatic/contract/`)

`tests/automatic/conftest.py`, shared with the live tests: the engine (which runs `prepare_database` first, since the suite runs before the scheduler on a fresh volume), a `session` fixture inside a transaction rolled back at the end, so the product database never keeps a test row, and `ingest_session`, which also removes the Airtable cursor inside that transaction.

| File | Talks to | Checks |
| --- | --- | --- |
| `test_postgres.py` | compose Postgres | the engine built from the configuration completes `select 1` |
| `test_scheduler_main.py` | compose Postgres, and a closed port | `main()` returns 0 and logs exactly one JSON line `database ready` with `settings_seeded`; with an unreachable URL it returns 1 and logs `database not ready` with the `OperationalError` |
| `test_schema.py` | compose Postgres | `prepare_database` creates exactly the ten tables and is idempotent; a second feedback with the same `(source, source_ref)` raises `IntegrityError`; timestamps come back timezone-aware |
| `test_airtable_source.py` | recorded Airtable responses (`fixtures/airtable/`, `httpx.MockTransport`) | query built as documented (page size, sort, inclusive formula, Bearer header); no filter without a cursor; two pages followed and the last `createdTime` returned as cursor; fields mapped and `received_at` timezone-aware; empty result keeps the cursor; `fetch_by_refs` chunks 120 ids into 50/50/20 and sends nothing for an empty list; 429 and a network failure become `SourceError`; a quote in a formula value is refused; `repr` and `str` hide author, email and text; a naive `received_at` is refused |
| `live/test_airtable_live.py` (on demand, by path) | the real Airtable base | at least five items with `rec` ids, timezone-aware times, links ending in the id and a text; `next_cursor` equals the latest time; querying from that cursor returns the boundary records (inclusive); `fetch_by_refs` returns the asked record |
| `live/test_ingest_live.py` (on demand, by path) | the real Airtable base, compose Postgres, rolled back | every record with a comment gets a `feedback`; the counts add up; a second run stores nothing; no name, email or comment among the stored values |
| `test_ingest.py` | compose Postgres, fake connector | a new item gives a `customer` and a `feedback` with the right fields; one customer across items and runs, with the right dates and latest plan and role; anonymous items are separate customers; a second run stores nothing; a record returned twice is stored once; the counts add up; a blank comment is skipped and the cursor still moves; the cursor is stored and reused, not written when nothing moved; a `SourceError` or a failure inside the batch leaves no row and the old cursor; no transaction is open during the fetch; name, email and comment reach no row and no log |
| `test_settings.py` | compose Postgres | seeding inserts the absent keys once (scalars and a rulebook file) at version 1; a PO edit survives a reseed; a missing key raises `MissingSettingError`; `write_setting` creates at version 1 then bumps version and time; the shipped defaults hold `analysis.batch_size` 40 |

## 4. Evals (`tests/automatic/evals/`, on demand)

M9: analyst on a synthetic French set (coverage, valid enums, no identity in quotes, duplicates merged).

## 5. Functional tests and demo script checks

`tests/functional/` is the owner's; the demo script checks come with the demo part.

## 6. Verified by hand

| Module | Check | Result |
| --- | --- | --- |
| M0 | `postgres` healthy, PostgreSQL 16.14, memory limit 512 MiB, no published port | ok |
| M0 | host before → after: containers 24 → 25, networks 11 → 12, volumes 237 → 238, disk unchanged | ok |
| M1 | `deploy.sh`: build, `10 passed`, `up`; `scheduler` exits 0 with one JSON line, runs as `app` | ok |
| M1 | first deploy caught a real bug the tests had missed: `extra={"process": ...}` collides with a `LogRecord` attribute. Fixed, and `main()` now has its own tests | ok |
| M1 | ruff clean inside the image (`--no-cache`); tests pass a second time | ok |
| M1 | host: still exactly our containers added; disk unchanged | ok |
| M2 | `\\dt`: the ten tables with the planned names; `settings` holds `analysis.batch_size` 40 at version 1 | ok |
| M2 | second scheduler run: still ten tables, still version 1 (idempotent `prepare_database`) | ok |
| M2 | catalogue: `feedback_source_ref_unique` exists; every timestamp column is `timestamptz` (17, 0 naive) | ok |
| M3 | fixture recorded from the real base with the standard library on the Mac: 5 records, 0 email values, 1 distinct `createdTime` (the same-millisecond case is real) | ok |
| M3 | live test on the server: 1 passed in 2.9 s; inclusive boundary confirmed on the real API | ok |
| M3 | scheduler exits 0 with the three new configuration keys; `AIRTABLE_TABLE_ID` in both `.env` files | ok |
| M4 | `deploy.sh`: `63 passed`; live tests on the server: `2 passed` in 3.7 s against the real base; ruff clean inside the image | ok |
| M4 | after the tests `customer`, `feedback` and `source_cursor` hold 0 rows: the live run was rolled back | ok |
| M4 | scheduler exits 0 with `PSEUDONYM_SECRET`; the key is once in the server `.env`, mode 600, value never printed | ok |
| M4 | our footprint on the host: 2 containers, 1 network, 1 volume | ok |
