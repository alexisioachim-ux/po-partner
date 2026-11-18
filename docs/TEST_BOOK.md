# PO Partner — Test book

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: unit tests, contract tests, evals, demo script checks, and what was verified by hand. Grows with the build, one entry per module.

## 1. How tests run

On the server, inside the `backend` image, never on the Mac (CLAUDE.md, development process). `scripts/deploy.sh` runs the suite between the image build and `docker compose up`; a failing test stops the deploy. By hand: `docker compose run --rm test` in `/opt/po-partner`. Lint inside the image: `docker compose run --rm --no-deps test sh -c 'ruff check --no-cache backend tests && ruff format --check --no-cache backend tests'`.

Current count: 21 tests, about 0.9 s.

## 2. Unit tests (`tests/unit/`)

| File | Checks |
| --- | --- |
| `test_config.py` | `DATABASE_URL` and `LOG_LEVEL` read from the environment; `LOG_LEVEL` defaults to `INFO`; a missing `DATABASE_URL` or an unknown level fails with `ValidationError` |
| `test_logging_config.py` | one record becomes one JSON line with `time` (UTC), `level`, `logger`, rendered `message` and the `extra` fields, without the record's internals; an attached exception appears under `exception`; configuring twice keeps one handler |
| `test_tables.py` | ten tables, singular snake_case names (`settings` excepted); every enumeration value is a lowercase identifier; every timestamp column is `timestamptz` |

## 3. Contract tests (`tests/contract/`)

`conftest.py`: the shared engine (which runs `prepare_database` first, since the suite runs before the scheduler on a fresh volume) and a `session` fixture inside a transaction rolled back at the end, so the product database never keeps a test row.

| File | Talks to | Checks |
| --- | --- | --- |
| `test_postgres.py` | compose Postgres | the engine built from the configuration completes `select 1` |
| `test_scheduler_main.py` | compose Postgres, and a closed port | `main()` returns 0 and logs exactly one JSON line `database ready` with `settings_seeded`; with an unreachable URL it returns 1 and logs `database not ready` with the `OperationalError` |
| `test_schema.py` | compose Postgres | `prepare_database` creates exactly the ten tables and is idempotent; a second feedback with the same `(source, source_ref)` raises `IntegrityError`; timestamps come back timezone-aware |
| `test_settings.py` | compose Postgres | seeding inserts the absent keys once (scalars and a rulebook file) at version 1; a PO edit survives a reseed; a missing key raises `MissingSettingError`; `write_setting` creates at version 1 then bumps version and time; the shipped defaults hold `analysis.batch_size` 40 |

## 4. Evals

M9: analyst on a synthetic French set (coverage, valid enums, no identity in quotes, duplicates merged).

## 5. Demo script checks

Later part.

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
