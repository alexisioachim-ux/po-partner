# PO Partner — Test book

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.1, 2026-11-18. Scope: unit tests, contract tests, evals, demo script checks, and what was verified by hand. Grows with the build, one entry per module.

## 1. How tests run

On the server, inside the `backend` image, never on the Mac (CLAUDE.md, development process). `scripts/deploy.sh` runs the suite between the image build and `docker compose up`; a failing test stops the deploy. By hand: `docker compose run --rm test` in `/opt/po-partner`. Lint inside the image: `docker compose run --rm --no-deps test sh -c 'ruff check --no-cache backend tests && ruff format --check --no-cache backend tests'`.

Current count: 10 tests, about 0.6 s.

## 2. Unit tests (`tests/unit/`)

| File | Checks |
| --- | --- |
| `test_config.py` | `DATABASE_URL` and `LOG_LEVEL` read from the environment; `LOG_LEVEL` defaults to `INFO`; a missing `DATABASE_URL` or an unknown level fails with `ValidationError` |
| `test_logging_config.py` | one record becomes one JSON line with `time` (UTC), `level`, `logger`, rendered `message` and the `extra` fields, without the record's internals; an attached exception appears under `exception`; configuring twice keeps one handler |

## 3. Contract tests (`tests/contract/`)

| File | Talks to | Checks |
| --- | --- | --- |
| `test_postgres.py` | compose Postgres | the engine built from the configuration completes `select 1` |
| `test_scheduler_main.py` | compose Postgres, and a closed port | `main()` returns 0 and logs exactly one JSON line `database reachable`; with an unreachable URL it returns 1 and logs `database unreachable` with the `OperationalError` |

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
