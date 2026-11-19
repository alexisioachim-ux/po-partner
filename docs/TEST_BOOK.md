# PO Partner — Test Book

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.4, 2026-11-19. Scope: how tests run, unit, contract and live tests, evals, the acceptance checks, and what was verified by hand. Grows with the build, one entry per module. Every test and check has an ID `TST-nnn`: 00x unit, 01x contract, 02x live, 03x evals, 1nn the hand checks of module Mn, 2xx acceptance checks, 3xx objective measures. The register in Traceability, the last section, lists each with the LLD items it verifies, or the BRD acceptance scenario or objective it checks; the bottom of the trace chain.

## 1. How tests run

Two families. **Automatic tests** (`code/tests/automatic/`) are the build's and grow with each module: `unit/` and `contract/` run by default and gate every deploy; `live/` (real sources) and `evals/` (agents, cost money) run on demand by path. **Functional tests** (`code/tests/functional/`) are designed by the owner; the build never writes there.

Everything runs on the server, inside the `backend` image, never on the Mac (CLAUDE.md, development process). `code/scripts/deploy.sh` runs the default suite between the image build and `docker compose up`; a failing test stops the deploy. By hand in `/opt/po-partner`: `docker compose run --rm test` (default), `docker compose run --rm test pytest tests/automatic/live` (real Airtable base and four real Claude calls, about 60 s, about 14 US cents; `-s` prints usage and cost). Lint inside the image: `docker compose run --rm --no-deps test sh -c 'ruff check --no-cache backend tests && ruff format --check --no-cache backend tests'`.

Current count: 169 automatic tests by default, about 3.3 s; 5 live tests on demand.

## 2. Unit tests (`tests/automatic/unit/`)

| ID | File | Checks |
| --- | --- | --- |
| TST-001 | `test_config.py` | `DATABASE_URL` and `LOG_LEVEL` read from the environment; `LOG_LEVEL` defaults to `INFO`; a missing `DATABASE_URL`, a missing `AIRTABLE_TOKEN`, a missing or too short `PSEUDONYM_SECRET`, a missing `ANTHROPIC_API_KEY` or an unknown level fails with `ValidationError`; the token, the secret and the API key are `SecretStr`s that never print |
| TST-002 | `test_logging_config.py` | one record becomes one JSON line with `time` (UTC), `level`, `logger`, rendered `message` and the `extra` fields, without the record's internals; an attached exception appears under `exception`; configuring twice keeps one handler; the Claude SDK's logger stays at INFO when the level is DEBUG and follows a higher level |
| TST-003 | `test_cost.py` | input, output, cache read and cache write each at their own price per million; categories add up; no usage costs 0; rounding half up to six decimals; two attempts' usage adds up; prices read from JSON numbers cost exactly; a price with an unknown field is refused |
| TST-004 | `test_tables.py` | ten tables, singular snake_case names (`settings` excepted); every enumeration value is a lowercase identifier; every timestamp column is `timestamptz` |
| TST-005 | `test_pseudonym.py` | the customer key is stable, 64 hexadecimal characters, without the identity; case, spaces and accent encoding are ignored; email wins over name, name over the item; blank counts as absent; each anonymous item is its own customer, per source; a name written like an email is not that email; another secret gives another key |
| TST-006 | `test_analyst_schema.py` | the SDK's schema transform accepts `AnalysisReport` and closes every object (no extra property, every property required); a sample report validates; a request kind, sentiment, urgency or candidate kind outside its list is refused; `same_as_existing` must be present, even when null; a candidate's evidence pairs a ref with its quote (M7) |
| TST-007 | `test_text.py`, `test_scrub.py` (M7) | comparable forms set aside case, spacing and apostrophes but keep accents; normalised titles also set accents aside. The scrub replaces emails and phone numbers without any identity; counts, prices and dates are not phone numbers; an author's name is replaced where capitalised (« Petit » the name, not « petit »), particles, initials and longer words are left alone; the company of the email domain in any spelling, and before the names when a surname is also the company; a free mail domain names no company; every author of the batch in every text; an identity never shows in `repr` |
| TST-008 | `test_guardrails.py` (M7) | a clean answer passes unchanged with no correction; unknown and repeated analyses dropped, missing refs reported; a quote kept when verbatim whatever its case, spacing, apostrophes or wrapping marks; a quote not in its own feedback becomes empty; a long quote cut at a word with an ellipsis, within the limit; identity scrubbed from summaries, titles, quotes, descriptions and highlights; a language that is not two letters becomes empty; evidence only from analysed feedbacks, once each; a candidate without evidence or title dropped; `same_as_existing` kept only when exact; blank highlights dropped and the rest capped; each correction counted |
| TST-009 | `test_merge.py`, `test_trends.py` (M7) | an existing theme reused by its normalised name; a new theme created once, spelled as the answer defines it, without description when undefined; `same_as_existing` joins that feature, which keeps its kind; the same title joins a feature of the same kind only, so a bug stays apart; candidates on one new title become one feature with the first quote per feedback. ISO week labels across the new year; counts sorted, empty weeks absent; the trend rule: new, rising, declining, stable, a change below the minimum, no feedback; the window starts on a Monday; a zero setting refused |

Known limits of the scrub (LLD-018), which no test checks because code cannot meet them: the name of a third person written in a quote (a model would be needed, BRD-705), a name written without its accents, a company behind a two-part suffix such as `co.uk`. The analyst is asked to write no names (LLD-017), and the evaluation set (TST-031) checks quotes for identity.

## 3. Contract tests (`tests/automatic/contract/`)

`tests/automatic/conftest.py`, shared with the live tests: the engine (which runs `prepare_database` first, since the suite runs before the scheduler on a fresh volume), a `session` fixture inside a transaction rolled back at the end, so the product database never keeps a test row, `ingest_session`, which also removes the Airtable cursor inside that transaction, and `analyse_session` (M7), which also sets aside the feedbacks already waiting for analysis in the product database.

`contract/recorded_claude.py` (M6): the recorded Claude responses and the fake HTTP transport for the real SDK, shared by TST-016 and TST-018.

| ID | File | Talks to | Checks |
| --- | --- | --- | --- |
| TST-011 | `test_postgres.py` | compose Postgres | the engine built from the configuration completes `select 1` |
| TST-012 | `test_scheduler_main.py` | compose Postgres, and a closed port | `main()` returns 0 and logs exactly one JSON line `database ready` with `settings_seeded`; with an unreachable URL it returns 1 and logs `database not ready` with the `OperationalError` |
| TST-013 | `test_schema.py` | compose Postgres | `prepare_database` creates exactly the ten tables and is idempotent; a second feedback with the same `(source, source_ref)` raises `IntegrityError`; timestamps come back timezone-aware |
| TST-014 | `test_airtable_source.py` | recorded Airtable responses (`fixtures/airtable/`, `httpx.MockTransport`) | query built as documented (page size, sort, inclusive formula, Bearer header); no filter without a cursor; two pages followed and the last `createdTime` returned as cursor; fields mapped and `received_at` timezone-aware; no `written_at` without `written_on`, and `written_on` read as midnight UTC (M7); empty result keeps the cursor; `fetch_by_refs` chunks 120 ids into 50/50/20 and sends nothing for an empty list; 429 and a network failure become `SourceError`; a quote in a formula value is refused; `repr` and `str` hide author, email and text; a naive `received_at` or `written_at` is refused |
| TST-021 | `live/test_airtable_live.py` (on demand, by path) | the real Airtable base | at least five items with `rec` ids, timezone-aware times, links ending in the id and a text; `next_cursor` equals the latest time; querying from that cursor returns the boundary records (inclusive); `fetch_by_refs` returns the asked record |
| TST-022 | `live/test_ingest_live.py` (on demand, by path) | the real Airtable base, compose Postgres, rolled back | every record with a comment gets a `feedback`; the counts add up; a second run stores nothing; no name, email or comment among the stored values |
| TST-015 | `test_ingest.py` | compose Postgres, fake connector | a new item gives a `customer` and a `feedback` with the right fields, its written date the arrival when the item has none, no attempt yet; an original date is stored apart from the arrival and dates the customer (M7); one customer across items and runs, with the right dates and latest plan and role; anonymous items are separate customers; a second run stores nothing; a record returned twice is stored once; the counts add up; a blank comment is skipped and the cursor still moves; the cursor is stored and reused, not written when nothing moved; a `SourceError` or a failure inside the batch leaves no row and the old cursor; no transaction is open during the fetch; name, email and comment reach no row and no log |
| TST-016 | `test_agent_runtime.py` | the real SDK on recorded Claude responses (`httpx2.MockTransport`), compose Postgres, rolled back | the request carries model, output limit, effort, the SDK's JSON schema, the system blocks with the cache marker on the last only, one user message, the fallback model and its beta header, and no thinking parameter; no system block is refused before any request; an answer gives the typed output, tokens, cost (0.0074 USD on the recorded usage) and an empty `output` column for the service to fill; a refusal, a `max_tokens` cut and an answer outside the schema return no output and keep the usage, the schema error without the answer's content; an HTTP 500 and a connection failure become `error` with class, status, type and request id, zero tokens and cost; a fallback answer is priced per attempt at each model and only the text after the switch is read; attempts with no model named, the live API's shape, are priced by their kind; the prompt reaches neither the row nor the logs, with the product's logging at DEBUG; unknown effort, unpriced model or fallback, zero output limit are refused; the shipped price table prices both models; `load_agent_settings` reads the agent key and the seeded prices, refuses an unpriced model, fails loudly on an unknown agent; the row stores in Postgres |
| TST-023 | `live/test_agent_runtime_live.py` (on demand, by path) | the Claude API, rolled back | two calls on a synthetic French sentence each, effort `low`, a system prefix above the cache minimum: outcome `ok`, the expected sentiment, output tokens and cost above zero, the second call reads from the cache; prints usage and cost only |
| TST-024 | `live/test_analyst_live.py` (on demand, by path) | the real Airtable base and the Claude API, nothing stored | the records, read in memory, through the analyst with the seeded settings and rulebooks, an empty vocabulary and no existing feature: outcome `ok`; one analysis per record, no unknown ref; every quote found word for word in its text (spaces, case and apostrophe style aside); language `fr`; candidate evidence from the batch with verbatim quotes (M7) and no `same_as_existing`; every theme used is defined; highlights present; prints counts, usage and cost per feedback |
| TST-017 | `test_settings.py` | compose Postgres | seeding inserts the absent keys once (scalars and a rulebook file) at version 1; a PO edit survives a reseed; a missing key raises `MissingSettingError`; `write_setting` creates at version 1 then bumps version and time; `read_rulebook` reads a rulebook by name and raises when absent; the shipped defaults hold `analysis.batch_size` 30 |
| TST-018 | `test_analyst_agent.py` | the real SDK on a recorded answer, compose Postgres, rolled back | the system blocks are the prompt, `product-context` and `analysis-rules`, the cache marker on the last only; the user content is JSON with the vocabulary, the feature titles and the feedbacks under refs `F01`, `F02` in order, with exactly the documented keys (`written_on` since M7) and no author or email; a text shaped like JSON or markup stays inside its field; an empty batch is refused before any request; the answer is a typed `AnalysisReport` and the refs map back to the feedback ids; an item never shows its text in `repr`; the shipped `agent.analyst` is valid and priced; both rulebooks ship and are seeded; the seeded settings load |
| TST-019 | `test_analyse_service.py` (M7) | compose Postgres, fake source, the real SDK on recorded answers, rolled back | a batch is analysed, merged and traced: statuses, analyses without ref, language, a theme with counts per week and trend `new`, a feature and a bug with their evidence and quotes, the `ai_call` row linked to its run with the highlights; a candidate joins the existing feature it names, which is shown to the analyst; a theme reused by its normalised name, its description kept; an invented quote stored as null and counted. Retry rule: a feedback left out counts an attempt; a feedback that failed once goes alone; a refusal counts an attempt for each; a cut answer at the limit makes `failed`; an API error counts nothing and keeps its trace; a record gone or blank in its source becomes `failed`. The trace survives a failed merge and the feedbacks wait; no transaction open during the source read or the call; busy while the lock is held, no call; nothing waiting, no call; names, emails, phones and texts reach no row and no log |
| TST-025 | `live/test_analyse_live.py` (on demand, by path) | the real Airtable base and the Claude API, compose Postgres, rolled back | the records ingested then analysed by the service with the seeded settings: outcome `ok`, every record analysed, none missing; themes with counts, features with evidence, quotes within the limit; no record text and no author name among the stored values; prints counts, usage, cost per feedback and corrections |

## 4. Evals (`tests/automatic/evals/`, on demand)

TST-031, M13: analyst and analyse service on a synthetic French set (coverage, valid enums, no identity in quotes, duplicates merged).

## 5. Functional tests and demo script checks

`tests/functional/` is the owner's; the demo script checks come with the demo part. The acceptance scenarios themselves are BRD §10 (BRD-501 to BRD-508); their checks are TST-201 to TST-208 in Traceability, with their results.

## 6. Verified by hand

| ID | Module | Check | Result |
| --- | --- | --- | --- |
| TST-100 | M0 | `postgres` healthy, PostgreSQL 16.14, memory limit 512 MiB, no published port | ok |
| TST-100 | M0 | host before → after: containers 24 → 25, networks 11 → 12, volumes 237 → 238, disk unchanged | ok |
| TST-101 | M1 | `deploy.sh`: build, `10 passed`, `up`; `scheduler` exits 0 with one JSON line, runs as `app` | ok |
| TST-101 | M1 | first deploy caught a real bug the tests had missed: `extra={"process": ...}` collides with a `LogRecord` attribute. Fixed, and `main()` now has its own tests | ok |
| TST-101 | M1 | ruff clean inside the image (`--no-cache`); tests pass a second time | ok |
| TST-101 | M1 | host: still exactly our containers added; disk unchanged | ok |
| TST-102 | M2 | `\\dt`: the ten tables with the planned names; `settings` holds `analysis.batch_size` 40 at version 1 | ok |
| TST-102 | M2 | second scheduler run: still ten tables, still version 1 (idempotent `prepare_database`) | ok |
| TST-102 | M2 | catalogue: `feedback_source_ref_unique` exists; every timestamp column is `timestamptz` (17, 0 naive) | ok |
| TST-103 | M3 | fixture recorded from the real base with the standard library on the Mac: 5 records, 0 email values, 1 distinct `createdTime` (the same-millisecond case is real) | ok |
| TST-103 | M3 | live test on the server: 1 passed in 2.9 s; inclusive boundary confirmed on the real API | ok |
| TST-103 | M3 | scheduler exits 0 with the three new configuration keys; `AIRTABLE_TABLE_ID` in both `.env` files | ok |
| TST-104 | M4 | `deploy.sh`: `63 passed`; live tests on the server: `2 passed` in 3.7 s against the real base; ruff clean inside the image | ok |
| TST-104 | M4 | after the tests `customer`, `feedback` and `source_cursor` hold 0 rows: the live run was rolled back | ok |
| TST-104 | M4 | scheduler exits 0 with `PSEUDONYM_SECRET`; the key is once in the server `.env`, mode 600, value never printed | ok |
| TST-104 | M4 | our footprint on the host: 2 containers, 1 network, 1 volume | ok |
| TST-105 | M5 | SDK checked inside the image before coding: `anthropic` 2.10.0; `parse` raises on an answer outside the schema, so the runtime uses `create` with the same schema; each `usage.iterations` entry carries a model field | ok |
| TST-105 | M5 | first deploy: the privacy test caught the SDK writing the whole request, prompt included, at DEBUG; fixed in `configure_logging` | ok |
| TST-105 | M5 | first live run: the real API reports the attempt with `model: None`; the price lookup failed after one billed call (about 2 US cents, a cache write). Fixed and covered by a contract test | ok |
| TST-105 | M5 | `deploy.sh`: `97 passed`; live tests `3 passed`; the two Claude calls: `ok`, 3,614 tokens read from the cache each, 0.001679 and 0.001683 USD, 2.3 s and 1.6 s; cost recomputed by hand from the tokens: equal | ok |
| TST-105 | M5 | after the tests `ai_call` holds 0 rows; `model_prices` seeded at version 1; scheduler exits 0 with `ANTHROPIC_API_KEY`, once in the server `.env`, mode 600, never printed; ruff clean in the image; footprint 2 containers, 1 network, 1 volume | ok |
| TST-106 | M6 | `deploy.sh`: `114 passed`; ruff clean inside the image; scheduler exits 0 | ok |
| TST-106 | M6 | live analyst on the five Airtable records, effort `medium`: `ok`, 5 analyses, 8 requests, 5 candidates, 5 themes, 5 highlights; every quote verbatim; French; 610 input, 2,130 output, 4,136 cache-write tokens; 0.065720 USD (0.013 per feedback, first call), 19.3 s | ok |
| TST-106 | M6 | about 430 output tokens per feedback: 40 per batch would pass the 16 000 limit, so the default `analysis.batch_size` is now 30; the server database keeps 40 until M7 recreates the volume | ok |
| TST-106 | M6 | `settings` holds `agent.analyst` and both rulebooks at version 1; `ai_call` and `feedback` hold 0 rows after the tests | ok |
| TST-107 | M7 | `written_on` (date, ISO format) added to the Airtable base by `scripts/airtable_bootstrap.py` from the Mac; the other fields kept, no record touched | ok |
| TST-107 | M7 | before removing the volume: `feedback`, `feature`, `theme` 0 rows; the five settings at version 1, never edited. `docker compose down`, then `docker volume rm po_partner_pgdata`, ours only; the deploy recreated it | ok |
| TST-107 | M7 | first deploy stopped by the tests: 13 failures from one real bug, an enumeration column loaded as `str` and passed on as a `Source`; typed once in the service. Second deploy: one bug in a test (UUID keys in JSON) | ok |
| TST-107 | M7 | `deploy.sh`: `169 passed`, no warning; ruff clean; scheduler exits 0. Schema: `feature.kind`, `feedback.written_at`, `feedback.analysis_attempts`, all not null; `settings` holds `analysis.batch_size` 30 and the six new keys | ok |
| TST-107 | M7 | live suite `3 passed` (analyse, ingest, Airtable). The service on the five records: `ok`, 5 analysed, 0 missing, 5 themes, 5 features (1 bug), 5 evidence rows all with a quote, 0 corrections; 610 input, 2,128 output, 4,571 cache-write tokens; 0.067855 USD (0.0136 per feedback, first call), 19.1 s | ok |
| TST-107 | M7 | after the tests `feedback`, `feature`, `theme` and `ai_call` hold 0 rows; our footprint on the host: 2 containers, 1 network, 1 volume | ok |
| TST-107 | M7 | owner: the `written_on` field is not on the public form | pending |

## Traceability

The register of this document: every test and check, where it is described, and what it verifies. Requirements and rules reach their tests through the chain: BRD item → HLD or ARC item (their registers) → LLD item (its register) → the tests below.

### Tests and hand checks

| ID | Item | Where | Traces to |
| --- | --- | --- | --- |
| TST-001 | `unit/test_config.py` | §2 | LLD-003 |
| TST-002 | `unit/test_logging_config.py` | §2 | LLD-004 |
| TST-003 | `unit/test_cost.py` | §2 | LLD-016 |
| TST-004 | `unit/test_tables.py` | §2 | LLD-012 |
| TST-005 | `unit/test_pseudonym.py` | §2 | LLD-015 |
| TST-006 | `unit/test_analyst_schema.py` | §2 | LLD-017 |
| TST-007 | `unit/test_text.py`, `unit/test_scrub.py` | §2 | LLD-018 |
| TST-008 | `unit/test_guardrails.py` | §2 | LLD-018 |
| TST-009 | `unit/test_merge.py`, `unit/test_trends.py` | §2 | LLD-018 |
| TST-011 | `contract/test_postgres.py` | §3 | LLD-005 |
| TST-012 | `contract/test_scheduler_main.py` | §3 | LLD-006, LLD-011 |
| TST-013 | `contract/test_schema.py` | §3 | LLD-005, LLD-012 |
| TST-014 | `contract/test_airtable_source.py` | §3 | LLD-014 |
| TST-015 | `contract/test_ingest.py` | §3 | LLD-011, LLD-015 |
| TST-016 | `contract/test_agent_runtime.py` | §3 | LLD-004, LLD-011, LLD-016 |
| TST-017 | `contract/test_settings.py` | §3 | LLD-013 |
| TST-018 | `contract/test_analyst_agent.py` | §3 | LLD-013, LLD-017 |
| TST-019 | `contract/test_analyse_service.py` | §3 | LLD-011, LLD-012, LLD-013, LLD-018 |
| TST-021 | `live/test_airtable_live.py` | §3 | LLD-014 |
| TST-022 | `live/test_ingest_live.py` | §3 | LLD-015 |
| TST-023 | `live/test_agent_runtime_live.py` | §3 | LLD-016 |
| TST-024 | `live/test_analyst_live.py` | §3 | LLD-017 |
| TST-025 | `live/test_analyse_live.py` | §3 | LLD-015, LLD-018 |
| TST-031 | analyst eval (pending, M13) | §4 | BRD-004, LLD-017, LLD-018 |
| TST-100 | hand checks of M0 | §6 | LLD-008, LLD-009, ARC-002 |
| TST-101 | hand checks of M1 | §6 | LLD-001, LLD-002, LLD-004, LLD-006, LLD-007, LLD-009, LLD-010 |
| TST-102 | hand checks of M2 | §6 | LLD-005, LLD-012, LLD-013 |
| TST-103 | hand checks of M3 | §6 | LLD-014 |
| TST-104 | hand checks of M4 | §6 | LLD-015 |
| TST-105 | hand checks of M5 | §6 | LLD-004, LLD-016 |
| TST-106 | hand checks of M6 | §6 | LLD-013, LLD-017 |
| TST-107 | hand checks of M7 | §6 | LLD-012, LLD-013, LLD-014, LLD-018 |

### Acceptance checks and objective measures

| ID | Check | Traces to | Result |
| --- | --- | --- | --- |
| TST-201 | demo scenario on the deployed URL, by hand, recorded in §5 | BRD-501 | pending (portal part) |
| TST-202 | same | BRD-502 | pending |
| TST-203 | same | BRD-503 | pending |
| TST-204 | same | BRD-504 | pending |
| TST-205 | same | BRD-505 | pending |
| TST-206 | same | BRD-506 | pending |
| TST-207 | same (proposed scenario) | BRD-507 | pending |
| TST-208 | same (proposed scenario) | BRD-508 | pending |
| TST-301 | timed read of highlights and themes at the rehearsal | BRD-001 | pending |
| TST-302 | contract test: every prioritised item carries a rationale per input and for MoSCoW | BRD-002 | pending (prioritisation) |
| TST-303 | eval: rubric judge on stories | BRD-003 | pending (writer) |
| TST-304 | eval: request recall and theme precision on the annotated set (BRD-406) | BRD-004 | pending (TST-031) |
| TST-305 | no name, email or comment in any row or log (TST-015, TST-019, TST-022, TST-025); no prompt in the `ai_call` row or the logs, even at DEBUG (TST-016) | BRD-005 | ingest ok (M4); agent runtime ok (M5); analysis ok (M7), within the scrub's stated limits |
