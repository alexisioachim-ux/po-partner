# Build journal — PO Partner

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

One entry per step: time, step, what was delegated to Claude Code, what the owner must verify, outcome, dead ends. English. Newest at the bottom.

## 2026-11-18

### Day · Design session and Airtable channel (backfilled from HANDOVER.md)
- Delegated: the architecture pack (README, 01..07), then `ARCHITECTURE.md` v0.3 and `HLD.md` v0.1; the Airtable base, form, bootstrap and fetch-check scripts.
- Owner verified: every design decision in session (18 design ADRs, 8 infrastructure ADRs; D-01, D-02, D-03, D-09, D-10, D-18, I-04, I-07 still proposed); the form by hand.
- Outcome: settled design; Airtable channel live with five sample records.
- Dead ends: n8n for ingestion, parked (HLD §12); `createdTime` field options, field type changes and deletions are not possible through the Airtable API.

### 17:10 · Repository structure, development process, Part 1 plan
- Delegated: folders `docs/` (moved from `architecture/`), `plans/`, `backend/`, `portal/`, `tests/`, `evals/`, `private/` (gitignored, holds `.env`); scripts read `private/.env`; `CLAUDE.md` layout table and development process (code on the Mac, run on the server in a sandbox, never on the Mac); `plans/airtable-ingest-processing/PLAN.md`.
- Owner verifies: the seven open points of the plan; the development-process wording; that `private/` is ignored.
- Outcome: structure in place, plan drafted, nothing committed.
- Dead ends: none.

### 17:20 · D-01 agreed
- Owner confirmed: agents on the Claude Python SDK directly; no Managed Agents, no Agent SDK, no framework. Options explained. HLD D-13 table, HANDOVER and the Part 1 plan updated.

### 17:25 · Part 1 plan confirmed
- Owner confirmed the ten open points. Agreed: D-02, D-03, D-10, D-18; new D-19 (pseudonymisation), I-09 (everything runs on the server), I-10 (`create_all`); D-11 extended with prompt language. HLD, ARCHITECTURE, HANDOVER and the plan updated. Next: M0 module plan.

### 17:30 · M0 plan
- Delegated: read-only SSH inventory of the server (one attempt, succeeded), M0 module plan, CLAUDE.md rules on comments and step-by-step work.
- Owner verifies: the two [decide] points in the M0 plan; creates `/opt/po-partner` with one sudo.
- Outcome: plan drafted, nothing deployed, nothing committed.
- Dead ends: none. Note: uv is absent on the server, irrelevant since everything runs in containers.

### 17:40 · M0 done: server sandbox and deploy loop
- Delegated: `/opt/po-partner` created (one passwordless sudo, owner's go-ahead), `compose.yaml` (project `po_partner`, postgres with healthcheck and 512 MiB limit, no published port), `scripts/deploy.sh` (rsync mirror with safety check, compose up), keys added to `private/.env` (never printed), server `.env` streamed over SSH at mode 600, deploy run, verification.
- Owner verifies: nothing to run; the result table in the M0 plan.
- Outcome: postgres 16.14 healthy in our sandbox; host unchanged apart from +1 container, +1 network, +1 volume; disk unchanged. ARCHITECTURE §2, §3, §5, §6 updated. Nothing committed.
- Dead ends: none. Earlier journal times were estimates; from here they are read from the clock.

### 17:44 · M1 plan
- Delegated: M1 backend scaffold plan.
- Owner verifies: the three [decide] points.
- Outcome: plan drafted; nothing coded.
- Dead ends: none. Noted: `PLAN.md` promised a `scheduler_run` row in M1 but the table is M2's; the plan proposes a `select 1` plumbing check instead.

### 17:57 · M1 done: backend scaffold
- Delegated: `pyproject.toml` and `uv lock` (Mac), package `backend` with one docstring per layer, `config.py`, `logging_config.py`, `repository/database.py`, `scheduler/__main__.py`, `backend/Dockerfile`, compose `scheduler` and `test` services, test step in `deploy.sh`, 10 tests, LLD v0.1, Test book v0.1.
- Owner verifies: nothing to run; the result table in the M1 plan and LLD §2.
- Outcome: three deploys. First: tests green but the scheduler crashed on a reserved `extra` key (`process`); the deploy caught what the tests missed, fixed, two entry-point tests added. Second: green, image 476 MB. Third: uv cache as a BuildKit cache mount, 377 MB. Scheduler exits 0 with one JSON line. Nothing committed.
- Dead ends: `src = ["backend", "tests"]` in ruff made the package look third-party (import order errors); removed. `docker compose run` without `-T` swallowed the rest of an SSH script as stdin; `-T` and `</dev/null` from now on. Ruff cannot write its cache in the image as `app`: `--no-cache`.

### 18:05 · Copyright line on every file
- Delegated: the line `Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.` on 47 files (comment on line 1 for code and config, italic line under the title for Markdown); ruff `CPY001` enforces it on Python files; CLAUDE.md rule 11; the two Airtable scripts brought to the lint standard (docstrings, line length, one `load_env`).
- Owner verifies: the wording, chosen by the owner; a Markdown file of their choice.
- Outcome: lint clean on the Mac and in the image; a probe file without the line fails `CPY001`; deploy green, 10 tests. Markdown places the line under the title, not at the end, because the journal and handover are appended to.
- Dead ends: the line is 109 characters, over the 100 limit; E501 got its own limit of 110 while the formatter keeps wrapping code at 100. In-image lint must target `backend tests` only: `scripts/` is Mac-side tooling and is not in the image.

### 18:14 · Committed, M2 plan
- Owner asked for a commit: three commits on `main` (structure and plans `2d2f913`, M0 `9a56a34`, M1 `657e2e6`), no secret staged.
- Delegated: M2 schema and repository plan (ten tables with columns and constraints, conventions, seeding mechanism, tests).
- Owner verifies: the four [decide] points.
- Outcome: plan drafted; nothing coded.
- Dead ends: none.

### 18:23 · M2 done: schema and repository
- Delegated: `tables.py` (ten SQLModel classes, seven `StrEnum`s, `utc_now`, column helpers), `database.py` (`session_scope`, `prepare_database` under an advisory lock), `settings.py` (read, write, seed from `backend/defaults/`), the entry point now prepares the database, 11 new tests with a rollback-session fixture, LLD §12 and §13, Test book.
- Owner verifies: the `\\dt` output and the settings row in the M2 result table; nothing to run.
- Outcome: one deploy, green first time, 21 tests; ten tables on the server; `analysis.batch_size` seeded once and left alone by a second run; every timestamp `timestamptz`. Nothing committed since the three commits of 18:0x.
- Dead ends: the entry-point test asserted `settings_seeded == 0` without requesting the engine fixture that seeds first; test order would have broken it on a fresh volume. Caught at review, fixed before the deploy.

### 19:13 · M3 plan
- Delegated: M3 Airtable source plan (connector, `SourceItem`, cursor semantics, recorded fixtures, live test on the server).
- Owner verifies: the three [decide] points.
- Outcome: plan drafted; nothing coded.
- Dead ends: none.

### 19:22 · M2 committed, M3 in progress
- Owner asked for a commit and a documents update mid-M3. Committed: M2, the move of the enumerations to `backend/domain/enumerations.py` (M3 needed `Source` without importing the repository), every document and plan. Left uncommitted: the M3 connector files until their tests pass on the server.
- Dead ends: `uv add httpx` also synced a `.venv` on the Mac; removed, `uv add --no-sync` from now on.

### 19:26 · M3 done: Airtable source
- Delegated: table id and API fixture recorded from the Mac (standard library, token never printed), `httpx` added, `backend/sources/source_item.py` and `airtable.py`, three config keys, compose environment, 13 new tests (11 offline on recorded pages, 2 config) and 1 live test marked `live`, old fetch-check script deleted, LLD §14, Test book.
- Owner verifies: nothing to run; the live test line in the M3 result table.
- Outcome: `34 passed, 1 deselected`; live test 1 passed in 2.9 s against the real base, the inclusive cursor confirmed on the API; scheduler exits 0. Not committed.
- Dead ends: the lint-then-deploy chain did not stop on ruff's non-zero exit (two docstring findings reached the server); fixed and redeployed, and the chain now uses explicit `&&`. The five samples share one `createdTime`: the strict cursor would have been a real bug.
