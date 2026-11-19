# PO Partner — Test Book

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Version 0.8, 2026-11-19. Scope: how tests run, unit, contract and live tests, evals, the acceptance checks, and what was verified by hand. Grows with the build, one entry per module. Every test and check has an ID `TST-nnn`: 00x unit, 01x contract, 02x live, 03x evals, and once those are full 04x unit, 05x contract, 06x live, 07x evals (CLAUDE.md rule 9), 1nn the hand checks of module Mn, 2xx acceptance checks, 3xx objective measures. The register in Traceability, the last section, lists each with the LLD items it verifies, or the BRD acceptance scenario or objective it checks; the bottom of the trace chain.

## 1. How tests run

Two families. **Automatic tests** (`code/tests/automatic/`) are the build's and grow with each module: `unit/` and `contract/` run by default and gate every deploy; `live/` (real sources) and `evals/` (agents, cost money) run on demand by path. **Functional tests** (`code/tests/functional/`) are designed by the owner; the build never writes there.

Everything runs on the server, inside the `backend` image, never on the Mac (CLAUDE.md, development process). `code/scripts/deploy.sh` runs the default suite between the image build and `docker compose up`; a failing test stops the deploy. By hand in `/opt/po-partner`: `docker compose run --rm test` (default), `docker compose run --rm test pytest tests/automatic/live` (real Airtable base and five real Claude calls, about 2 minutes, about 30 US cents; `-s` prints usage and cost). Lint inside the image: `docker compose run --rm --no-deps test sh -c 'ruff check --no-cache backend tests && ruff format --check --no-cache backend tests'`.

Current count: 313 automatic tests by default, about 7 s; 7 live tests on demand (M17). The portal's 17 unit tests (Vitest) run in its image build, with its type-check and lint (M15): a failure stops the deploy at the build.

## 2. Unit tests (`tests/automatic/unit/`)

| ID | File | Checks |
| --- | --- | --- |
| TST-001 | `test_config.py` | `DATABASE_URL` and `LOG_LEVEL` read from the environment; the scheduler interval (60) and the API address (`0.0.0.0:8000`) have defaults and read the environment, and an interval of 0 is refused (M13); `LOG_LEVEL` defaults to `INFO`; a missing `DATABASE_URL`, a missing `AIRTABLE_TOKEN`, a missing or too short `PSEUDONYM_SECRET`, a missing `ANTHROPIC_API_KEY` or an unknown level fails with `ValidationError`; the token, the secret and the API key are `SecretStr`s that never print |
| TST-002 | `test_logging_config.py` | one record becomes one JSON line with `time` (UTC), `level`, `logger`, rendered `message` and the `extra` fields, without the record's internals; an attached exception appears under `exception`; configuring twice keeps one handler; the Claude SDK's logger stays at INFO when the level is DEBUG and follows a higher level |
| TST-003 | `test_cost.py` | input, output, cache read and cache write each at their own price per million; categories add up; no usage costs 0; rounding half up to six decimals; two attempts' usage adds up; prices read from JSON numbers cost exactly; a price with an unknown field is refused |
| TST-004 | `test_tables.py` | ten tables, singular snake_case names (`settings` excepted); every enumeration value is a lowercase identifier; every timestamp column is `timestamptz` |
| TST-005 | `test_pseudonym.py` | the customer key is stable, 64 hexadecimal characters, without the identity; case, spaces and accent encoding are ignored; email wins over name, name over the item; blank counts as absent; each anonymous item is its own customer, per source; a name written like an email is not that email; another secret gives another key |
| TST-006 | `test_analyst_schema.py` | the SDK's schema transform accepts `AnalysisReport` and closes every object (no extra property, every property required); a sample report validates; a request kind, sentiment, urgency or candidate kind outside its list is refused; `same_as_existing` must be present, even when null; a candidate's evidence pairs a ref with its quote (M7) |
| TST-007 | `test_text.py`, `test_scrub.py` (M7) | comparable forms set aside case, spacing and apostrophes but keep accents; normalised titles also set accents aside. The scrub replaces emails and phone numbers without any identity; counts, prices and dates are not phone numbers; an author's name is replaced where capitalised (« Petit » the name, not « petit »), particles, initials and longer words are left alone; the company of the email domain in any spelling, and before the names when a surname is also the company; a free mail domain names no company; every author of the batch in every text; an identity never shows in `repr` |
| TST-008 | `test_guardrails.py` (M7) | a bracket citing only batch refs leaves a highlight, other brackets stay, each removal counted (M15); a clean answer passes unchanged with no correction; unknown and repeated analyses dropped, missing refs reported; a quote kept when verbatim whatever its case, spacing, apostrophes or wrapping marks; a quote not in its own feedback becomes empty; a long quote cut at a word with an ellipsis, within the limit; identity scrubbed from summaries, titles, quotes, descriptions and highlights; a language that is not two letters becomes empty; evidence only from analysed feedbacks, once each; a candidate without evidence or title dropped; `same_as_existing` kept only when exact; blank highlights dropped and the rest capped; each correction counted |
| TST-009 | `test_merge.py`, `test_trends.py` (M7) | the recent weeks are the two trend windows, oldest first, across the new year, and the week starts on Monday (M15); an existing theme reused by its normalised name; a new theme created once, spelled as the answer defines it, without description when undefined; `same_as_existing` joins that feature, which keeps its kind; the same title joins a feature of the same kind only, so a bug stays apart; candidates on one new title become one feature with the first quote per feedback. ISO week labels across the new year; counts sorted, empty weeks absent; the trend rule: new, rising, declining, stable, a change below the minimum, no feedback; the window starts on a Monday; a zero setting refused |

| TST-041 | `test_scoring.py` (M13) | the capacity split by origin with the reserved and free points, a share outside 0 to 1 refused, every complete item scored and only those kept ranked (M15); reach a whole number within range, the other inputs one of their values; the published formula to two decimals; values read only when all four inputs are there; rank by score, then customers, then feedbacks, then the older; capacity sums the Must effort and counts the unestimated; whole values stored as integers; a scale refuses zero |
| TST-042 | `test_estimate_guardrails.py` (M13) | a trade-off keeps only the changes on known items whose label is not locked, once each (M15); a clean answer accepted whole; unknown and repeated estimates dropped, missing refs refused; a locked value is the PO's whatever the answer; a value off its scale, or a value or label without its reason, refuses the item; dependencies are other backlog items, once each; blank risks and trade-offs dropped; each correction counted |
| TST-043 | `test_prioritizer_schema.py` (M13) | the SDK's transform accepts `PrioritizationReport` and closes every object, trade-offs and their changes included (M15); a sample validates; MoSCoW is a closed list |
| TST-044 | `test_starting_backlog.py` (M13) | the shipped file is valid, with about a dozen items, each with a title, a description and a roadmap target, some committed (M15); every item is a feature, never a bug (BRD-404); no two share a kind and a normalised title |
| TST-045 | `test_backlog_edits.py` (M15) | a value set is locked and keeps the agent's, even when set twice; a value given back takes the agent's again; nothing to give back, a value off its scale, an input set and given back at once are refused; a label set is locked and given back; status and roadmap target change, a target only on a roadmap item and never blank; the original is never changed; a set names each item once |
| TST-046 | `test_decisions.py` (M15) | nothing to decide, no card; every cause its card in priority order; a stale timer is a card without errors; new themes share one card naming the most discussed; the list is cut at the maximum keeping the most urgent |
| TST-047 | `portal/src/lib/*.test.ts`, Vitest (M15) | French numbers, scores, dollars (a cost under a cent never shown as nothing), percents, seconds, plurals; relative and absolute times; the reference sentence; the last visit absent on a first visit, read once per visit, absent when storage refuses; sparkline points; the staged set: values, give back, undo, trade-off applied or kept, counted |
| TST-048 | `test_writer_schema.py` (M16) | the SDK's transform accepts the writer's schema and closes every object; a sample story validates; the six INVEST checks are all required; points are whole numbers |
| TST-049 | `test_evidence.py`, `test_story_rules.py`, `test_story_guardrails.py`, `test_story_markdown.py` (M17) | the evidence counted by segment, plan, urgency and sentiment, `unknown` for a missing value, the first quotes kept; a size is the smallest whose bound holds the points, sizes read in any order put smallest first, points beyond every size refused; whole points accepted, fractions refused; rules that do not fit together refused (two sizes on one bound, points without a size, an unknown split size, a minimum above the maximum); a story keeping every rule accepted, each rule alone refusing the whole story (points beyond every size refused, never a crash), every broken rule named in check order, a big story with its split and a small one with a split asked accepted, a failed INVEST check with its note accepted; the Markdown writes every section in French with numbered criteria and slices, and no heading for an empty section |

The unit tens 04x are full with TST-049; the next unit test takes the next tens the owner chooses.

Known limits of the scrub (LLD-018), which no test checks because code cannot meet them: the name of a third person written in a quote (a model would be needed, BRD-705), a name written without its accents, a company behind a two-part suffix such as `co.uk`. The analyst is asked to write no names (LLD-017), and the evaluation set (TST-031) checks quotes for identity.

## 3. Contract tests (`tests/automatic/contract/`)

`tests/automatic/conftest.py`, shared with the live tests: the engine (which runs `prepare_database` first, since the suite runs before the scheduler on a fresh volume), a `session` fixture inside a transaction rolled back at the end, so the product database never keeps a test row, `ingest_session`, which also removes the Airtable cursor inside that transaction, `analyse_session` (M7), which also sets aside the feedbacks already waiting for analysis in the product database, and `backlog_session` (M13), which also sets the product's own features aside from estimation and, from M17, from the automatic drafts; they stay ranked, so the tests compare their own items' ranks. `contract/backlog_data.py` (M13) builds features, their evidence and recorded prioritizer answers for TST-053 to TST-056.

`contract/recorded_claude.py` (M6): the recorded Claude responses and the fake HTTP transport for the real SDK, shared by TST-016 and TST-018.

| ID | File | Talks to | Checks |
| --- | --- | --- | --- |
| TST-011 | `test_postgres.py` | compose Postgres | the engine built from the configuration completes `select 1` |
| TST-012 | `test_scheduler_main.py` | compose Postgres, and a closed port | `main()` prepares the database, logs one JSON line `database ready` with `settings_seeded`, hands over to the loop (replaced by a recorder, so nothing reaches the product database, M13) and returns 0; with an unreachable URL it returns 1 and logs `database not ready` with the `OperationalError` |
| TST-013 | `test_schema.py` | compose Postgres | `prepare_database` creates exactly the ten tables and is idempotent; a second feedback with the same `(source, source_ref)` raises `IntegrityError`; timestamps come back timezone-aware |
| TST-014 | `test_airtable_source.py` | recorded Airtable responses (`fixtures/airtable/`, `httpx.MockTransport`) | query built as documented (page size, sort, inclusive formula, Bearer header); no filter without a cursor; two pages followed and the last `createdTime` returned as cursor; fields mapped and `received_at` timezone-aware; no `written_at` without `written_on`, and `written_on` read as midnight UTC (M7); empty result keeps the cursor; `fetch_by_refs` chunks 120 ids into 50/50/20 and sends nothing for an empty list; 429 and a network failure become `SourceError`; a quote in a formula value is refused; `repr` and `str` hide author, email and text; a naive `received_at` or `written_at` is refused |
| TST-021 | `live/test_airtable_live.py` (on demand, by path) | the real Airtable base | at least five items with `rec` ids, timezone-aware times, links ending in the id and a text; `next_cursor` equals the latest time; querying from that cursor returns the boundary records (inclusive); `fetch_by_refs` returns the asked record |
| TST-022 | `live/test_ingest_live.py` (on demand, by path) | the real Airtable base, compose Postgres, rolled back | every record with a comment gets a `feedback`; the counts add up; a second run stores nothing; no name, email or comment among the stored values |
| TST-015 | `test_ingest.py` | compose Postgres, fake connector | a new item gives a `customer` and a `feedback` with the right fields, its written date the arrival when the item has none, no attempt yet; an original date is stored apart from the arrival and dates the customer (M7); one customer across items and runs, with the right dates and latest plan and role; anonymous items are separate customers; a second run stores nothing; a record returned twice is stored once; the counts add up; a blank comment is skipped and the cursor still moves; the cursor is stored and reused, not written when nothing moved; a `SourceError` or a failure inside the batch leaves no row and the old cursor; an ingest is `busy`, reads nothing and stores nothing while another holds its lock (M13); no transaction is open during the fetch; name, email and comment reach no row and no log |
| TST-016 | `test_agent_runtime.py` | the real SDK on recorded Claude responses (`httpx2.MockTransport`), compose Postgres, rolled back | the request carries model, output limit, effort, the SDK's JSON schema, the system blocks with the cache marker on the last only, one user message, the fallback model and its beta header, and no thinking parameter; no system block is refused before any request; an answer gives the typed output, tokens, cost (0.0074 USD on the recorded usage) and an empty `output` column for the service to fill; a refusal, a `max_tokens` cut and an answer outside the schema return no output and keep the usage, the schema error without the answer's content; an HTTP 500 and a connection failure become `error` with class, status, type and request id, zero tokens and cost; a fallback answer is priced per attempt at each model and only the text after the switch is read; attempts with no model named, the live API's shape, are priced by their kind; the prompt reaches neither the row nor the logs, with the product's logging at DEBUG; unknown effort, unpriced model or fallback, zero output limit are refused; the shipped price table prices both models; `load_agent_settings` reads the agent key and the seeded prices, refuses an unpriced model, fails loudly on an unknown agent; the row stores in Postgres |
| TST-023 | `live/test_agent_runtime_live.py` (on demand, by path) | the Claude API, rolled back | two calls on a synthetic French sentence each, effort `low`, a system prefix above the cache minimum: outcome `ok`, the expected sentiment, output tokens and cost above zero, the second call reads from the cache; prints usage and cost only |
| TST-024 | `live/test_analyst_live.py` (on demand, by path) | the real Airtable base and the Claude API, nothing stored | the records, read in memory, through the analyst with the seeded settings and rulebooks, an empty vocabulary and no existing feature: outcome `ok`; one analysis per record, no unknown ref; every quote found word for word in its text (spaces, case and apostrophe style aside); language `fr`; candidate evidence from the batch with verbatim quotes (M7) and no `same_as_existing`; every theme used is defined; highlights present; prints counts, usage and cost per feedback |
| TST-017 | `test_settings.py` | compose Postgres | seeding inserts the absent keys once (scalars and a rulebook file) at version 1; a PO edit survives a reseed; a missing key raises `MissingSettingError`; `write_setting` creates at version 1 then bumps version and time; `read_rulebook` reads a rulebook by name and raises when absent; the shipped defaults hold `analysis.batch_size` 30 |
| TST-018 | `test_analyst_agent.py` | the real SDK on a recorded answer, compose Postgres, rolled back | the system blocks are the prompt, `product-context` and `analysis-rules`, the cache marker on the last only; the user content is JSON with the vocabulary, the feature titles and the feedbacks under refs `F01`, `F02` in order, with exactly the documented keys (`written_on` since M7) and no author or email; a text shaped like JSON or markup stays inside its field; an empty batch is refused before any request; the answer is a typed `AnalysisReport` and the refs map back to the feedback ids; an item never shows its text in `repr`; the shipped `agent.analyst` is valid and priced; both rulebooks ship and are seeded; the seeded settings load |
| TST-019 | `test_analyse_service.py` (M7) | compose Postgres, fake source, the real SDK on recorded answers, rolled back | a batch is analysed, merged and traced: statuses, analyses without ref, language, a theme with counts per week and trend `new`, a feature and a bug with their evidence and quotes, the `ai_call` row linked to its run with the highlights; a candidate joins the existing feature it names, which is shown to the analyst; a theme reused by its normalised name, its description kept; an invented quote stored as null and counted. Retry rule: a feedback left out counts an attempt; a feedback that failed once goes alone; a refusal counts an attempt for each; a cut answer at the limit makes `failed`; an API error counts nothing and keeps its trace; a record gone or blank in its source becomes `failed`. The trace survives a failed merge and the feedbacks wait; no transaction open during the source read or the call; busy while the lock is held, no call; nothing waiting, no call; names, emails, phones and texts reach no row and no log |
| TST-025 | `live/test_analyse_live.py` (on demand, by path) | the real Airtable base and the Claude API, compose Postgres, rolled back | the records ingested then analysed by the service with the seeded settings: outcome `ok`, every record analysed, none missing; themes with counts, features with evidence, quotes within the limit; no record text and no author name among the stored values; prints counts, usage, cost per feedback and corrections |
| TST-051 | `test_scheduler_loop.py` (M13) | compose Postgres, rolled back | a failing step is recorded on its run and the next steps still run; the run is `failed`, with the whole-number and flag fields of the results as counts; a run whose steps pass is `ok`; runs left running are closed as interrupted; the loop starts, logs its interval and the starting backlog count, runs until stopped, then stops |
| TST-052 | `test_backlog.py` (M13) | compose Postgres, rolled back | missing items enter as `selected` roadmap items with their target, without theme or evidence, once; the PO adds a roadmap item once, waiting for its estimate (M15); a discarded item is never brought back; an item matches by kind and normalised title; nothing is loaded while an analysis holds the lock |
| TST-053 | `test_prioritizer_agent.py` (M13) | the real SDK on a recorded answer, compose Postgres, rolled back | the system blocks are the prompt and the two rulebooks, cached on the last; the user content holds the scales, the capacity and the reserved roadmap points, the backlog and the items under `P01`, with origin and roadmap target, evidence counts, quotes, locked values and the locked label exactly as documented (M15); an empty batch is refused before any request; the answer is typed and the refs map back; the shipped `agent.prioritizer`, scales, capacity and rulebooks are valid, priced and seeded |
| TST-054 | `test_prioritise_service.py` (M13) | compose Postgres, the real SDK on recorded answers, rolled back | only items never estimated or with newer evidence are sent, with their evidence counted; estimates stored with their reasons, MoSCoW, dependencies, `prioritised_at` the time of reading; scores by the formula and ranks; an item unchanged stays; recommendation and trade-offs in the `ai_call` row of the run; a value locked before is sent and kept; a value locked during the call is kept; a value off its scale refuses the item and counts an attempt; an item refused once goes alone; a cut answer counts an attempt for each; an item out of attempts is left out, with no call; an API error counts nothing and keeps its trace; nothing changed, no call; busy while the lock is held, no call; a label the PO locked is sent and kept while the agent's is stored; trade-off changes stored with their item ids, a change on a locked label dropped (M15) |
| TST-055 | `test_override_service.py` (M13) | compose Postgres, rolled back | an override locks the value, keeps its rationale and the agent's value (M15), and re-ranks at once; a value off its scale or an unknown input changes nothing; an unknown item is reported for an override and a status; a discarded item leaves the ranking and comes back to its rank; equal scores go to the item more customers ask for |
| TST-056 | `test_api.py` (M13) | FastAPI's test client on the real app, the rolled-back session, a fake source, recorded answers | every read answers 200 with its shape, health `ok`; an item shows its why (values with reasons and locks, evidence by segment and plan, neighbours) and an unknown one is 404; an override answers with the locked item and its new score, 422 off scale, 404 unknown; a discard removes the rank; « analyse now » ingests then analyses; « prioritise now » estimates; both answer 409 while their lock is held; `/overview` and `/backlog` answer (M15) |
| TST-057 | `test_api.py`, the portal's routes (M15) | as TST-056 | a simulation re-ranks at once, marks the item, and writes nothing; a refused edit is 422 and an unknown item 404, for the simulation and the save; saved edits lock together with the agent's value and can be given back, label included; the capacity splits the Must effort by origin against the reserved share; a trade-off is settled once every item it names is locked, « garder le plan » included, and its card shows on the overview until then; a move shows from a reference time and not after; a roadmap item is added once, 409 the second time, 422 for a blank title; the overview counts from the reference time, gathers highlights, names the sources, the workspace and today's cost; feedbacks filter by theme and themes carry their four weeks, their items and their bugs |
| TST-061 | `live/test_prioritise_live.py` (on demand, by path) | the Claude API, compose Postgres, rolled back | the real backlog marked as never estimated, one batch through the service: outcome `ok`, every item estimated, none refused; every stored value on its scale with a reason (the PO's locks excepted), every MoSCoW label with one, every item scored and ranked; a recommendation; every trade-off has a summary and each change names a real item with a label (M15); prints usage, cost per item and the trade-offs (BRD-002) |
| TST-058 | `test_writer_agent.py` (M16) | the real SDK on a recorded answer; compose Postgres, rolled back, for the seeded settings | the system blocks are the prompt, the product context and the story standards, cached on the last; the user content holds the rules and the item without id or identity, no previous version and no instruction; a regeneration sends both; the answer is a typed story and its row names the writer; the shipped defaults are valid and priced, the sizes cover the whole effort scale smallest first, the split sizes are sizes, the criteria range is sound; the seeded settings and the two rulebooks load |
| TST-062 | `live/test_writer_live.py` (on demand, by path) | the Claude API, compose Postgres (read only) | the first item of the starting backlog, without estimate or evidence, gets a story; regenerated with that story and « Découpe en deux »: both `ok`, criteria within the range, points on the scale with a reason, two slices in the second story's split suggestion; prints shape, usage, latency and cost, never content (BRD-122, BRD-124, BRD-302) |
| TST-059 | `test_write_story_service.py` (M17) | compose Postgres, the real SDK on recorded answers, rolled back | a story is stored as version 1 with its trigger and content, its call names the writer and the item, the item sent with its estimates and reasons and no previous version; an instruction sends the previous version and is kept with version 2, both versions kept; a story breaking a rule stores nothing but its call, with the rules it broke, and the PO's command counts no attempt; an automatic draft refused counts one attempt, an API error none; a discarded or unknown item is refused before any call; the draft step does nothing when the switch is off, waits while a feedback waits for analysis or an item for its estimate, then writes the first Must without a story in rank order, and the next one at the next run; an item out of attempts gets no draft; the seeded settings and story rules load |
| TST-050 | `test_api.py`, the writer's routes (M17) | as TST-056 | a story is written, regenerated with an instruction and listed latest first, each version with its size, Markdown, cost and latency; `/features` and `/backlog` carry the latest story version; a story breaking a rule is an answer with its outcome and broken rules, not an error; an unknown item is 404, a discarded one 422 |

Not tested, stated: two writers of the backlog wait for each other instead of deadlocking. It holds by design, since each locks every feature in id order first (LLD-022), and a test would need two committed transactions on the product database.

## 4. Evals (`tests/automatic/evals/`, on demand)

TST-031, moved to the dataset part (owner's decision, 2026-11-19): analyst and analyse service on a synthetic French set (coverage, valid enums, no identity in quotes, duplicates merged), written with the demo dataset and its annotated subset (BRD-402, BRD-406).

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
| TST-108 | M8 | volume checked empty (0 feedback, feature, theme, ai_call, run; no edited setting), then recreated with the three new feature columns | ok |
| TST-108 | M8 | first live run: the five samples ingested and analysed, `ok`, 0.069975 USD, 18.9 s; the run row holds the counts per step and no error | ok |
| TST-108 | M8 | `docker compose stop scheduler`: 1 s, `scheduler stopped`, exit 0; later runs call nothing when nothing waits | ok |
| TST-108 | M8 | owner: one entry through the public form comes out analysed within one interval: done in M14, 20 s after it was sent (TST-114) | ok |
| TST-109 | M9 | 10 starting items in as `selected` beside the 5 candidates; a restart inserts none (`starting_backlog_inserted: 0`) | ok |
| TST-110 | M10 | the unedited `rulebook.product-context` row deleted, reseeded without its capacity number; `agent.prioritizer`, the scales, the capacity and `rulebook.judgement-rules` seeded at version 1 | ok |
| TST-111 | M11 | two real batches (10, then 5) estimated the 15 items: 0 refused, 0 corrections, 0.156580 and 0.088810 USD, 57 s and 38 s; scored and ranked; 13 Must points out of 40; later runs call nothing | ok |
| TST-112 | M12 | `api` healthy, not published; from inside the container every read answers 200, "Pourquoi ?" gives neighbours, evidence by segment and four reasons; a discard re-ranks and a restore brings the item back to #1; an override locks; 422 off scale and on an unknown input, 404 on an unknown item; both commands 200 | ok |
| TST-112 | M12 | footprint on the host: 3 containers, 1 network, 1 volume | ok |
| TST-114 | M14 | final deploy `226 passed`; all 57 runs since M8 `ok`, none with an error; `postgres`, `scheduler`, `api` up, `/health` ok | ok |
| TST-114 | M14 | restart of `scheduler` and `api`: clean stop, no interrupted run, no backlog item inserted, the first run at once `ok`; 5 feedbacks for 5 references, the cursor unmoved, 15 features, no new Claude call | ok |
| TST-114 | M14 | cost against BRD-303. Analysis: 447 output and 122 input tokens per feedback, so about 0.010 USD per feedback in a batch of 30 (0.014 measured on the first batch of 5, which wrote the cache). Estimate: 620 to 800 output tokens per item, about 0.014 USD per item. Projection for loading the 60-feedback dataset from an empty product: 0.6 USD of analysis and 0.5 to 0.7 USD of estimates, since items are re-estimated as evidence grows; 1.1 to 1.3 USD, above the proposed 1 USD. A live feedback in the PoC review: measured below at about 0.10 USD | measured; target over by about 0.2 USD |
| TST-114 | M14 | the owner's entry through the public form, followed from ingest to the API: submitted 15:02:30 UTC; ingested by the next run 9 s later; analysed 11 s after that (French, Agency owner on Pro, negative, urgency high, one bug request with its verbatim quote, one theme, the link to the record); a new bug candidate with its evidence, estimated in the same run with a reason for each of its four inputs, MoSCoW must, score 33.33, rank 4 between ranks 3 and 5; the run closed `ok` 30 s after it started; `/feedbacks`, `/features/{id}` and `/summary` show it (inbox 6 analysed, highlights and recommendation refreshed, capacity 16 of 40). The comment and the author name given are stored in no table; no email was given; `written_on` came empty from the form | ok |
| TST-114 | M14 | the cost of that one live feedback: 0.043910 USD of analysis and 0.059144 of estimate, 0.103054 in all. Each call alone rewrote its prompt cache after more than five minutes idle and wrote highlights or a recommendation for one item, so a live feedback costs about 0.10 USD, not the 5 cents projected above | measured |
| TST-115 | M15 | before recreating the volume (owner's decision): 6 feedbacks, 16 features, 6 themes, 5 AI calls (0.418 USD), 125 runs, 1 PO lock. `docker compose down`, `docker volume rm po_partner_pgdata`, ours only | ok |
| TST-115 | M15 | first deploy: `254 passed`; the portal image built through `npm run check` (type-check, ESLint, 17 Vitest tests) then `vite build`; `portal` healthy on `127.0.0.1:8300`, non-root. `node:20-alpine` (Node 20.20.2) and `nginx:1.27-alpine` were already on the host: nothing pulled | ok |
| TST-115 | M15 | the scheduler on the fresh volume: 10 starting items in as roadmap items; the 6 Airtable records re-ingested and analysed in one call (0.077026 USD, 6 new features, 0 corrections); the live check of the roadmap-aware prioritizer: two batches, 10 then 6, all estimated, 0 refused, 0 corrections, 0.164571 and 0.114506 USD; three trade-offs each, every change on a real item | ok |
| TST-115 | M15 | second deploy stopped by the gate: `/summary` still typed the trade-offs as sentences, and the live data now holds objects (a real bug the empty volume had hidden). Fixed; third deploy `256 passed` | ok |
| TST-115 | M15 | through nginx from the Mac (SSH forward): the overview counts from Monday without a last visit (6 new feedbacks, 6 new themes, 16 moves), two cards (3 open trade-offs, 6 new themes in one card); the backlog: 16 items, Must 11 of 40 points, roadmap 0 of 20 reserved; a simulation moves an item from rank 16 to 4 and nothing is stored; an effort of 4 is refused with 422 | ok |
| TST-115 | M15 | in the browser at 1440 px: the dashboard, the sprint card with « Plan ou retours ? », the table with moves and chips, « Pourquoi ? » on an item; effort 5 → 13 staged: dashed « modifié · l'agent : 5 », score 19,23, rank 2 → 7, the save bar, « Prioriser maintenant » disabled; « Annuler »: back to 5, rank 2, nothing saved | ok |
| TST-115 | M15 | found on screen and fixed in the module: batch refs « (F05) » in the highlights (a prompt line and a guardrail; the call already stored this week keeps them), one card per new theme crowding « À décider » (now one card for all), the sub-line wording, the panel scrolling away (now sticky), the backlog counting moves from the beginning without a last visit (now Monday, like the dashboard) | ok |
| TST-115 | M15 | tailnet access (ARC-111): `PORTAL_TAILNET_ADDRESS` appended to the server `.env` (mode 600 kept, only that line differs); `compose.yaml` copied alone and `portal` recreated alone; it listens on `100.111.244.102:8300` and `127.0.0.1:8300`; from the Mac without SSH forward `/` and `/api/health` answer 200 by address and by `sceaux-ai-srv`; the LAN address `192.168.25.110:8300` gives no answer | ok |
| TST-115 | M15 | owner: save, a trade-off applied and kept, a roadmap item added, from the screens (each covered by TST-057); the empty, error and stale states forced once each; the roadmap targets proposed in the starting backlog | pending |
| TST-116 | M16 | first deploy with the writer: `266 passed` (the portal's 256 and the writer's 10); ruff clean on the new files; `rulebook.story-standards` and the writer's keys seeded on the existing volume, nothing else touched | ok |
| TST-116 | M16 | live writer (TST-062) at effort `medium`: 32.0 s and 2 995 output tokens for the first story (0.088 USD, cache written), 18.3 s for « Découpe en deux » (0.060 USD): over BRD-302's 10 to 20 s, so `agent.writer` set to `low` on the server through `write_setting` (version 2) and in the defaults, the owner's rule. At `low`: 17.4 s, 1 816 tokens, 0.039 USD, then 12.8 s, 0.046 USD; same shape (6 criteria, 13 points, 4 slices for the XL story, 2 on the instruction) | ok |
| TST-116 | M16 | second deploy, so the server's defaults match: `266 passed`; it also carried another session's `compose.yaml` change in progress (the portal on the tailnet, TST-115), which the server's `.env` already served: all four services up | ok |
| TST-116 | M16 | owner: the rulebook `story-standards.md` (format, reference stories and their points, split and bug rules) | pending |
| TST-117 | M17 | before recreating the volume (owner's decision): 6 feedbacks, 16 features, 6 themes, 3 AI calls (0.356103 USD), 181 runs, no PO lock. `docker compose down`, `docker volume rm po_partner_pgdata`, ours only | ok |
| TST-117 | M17 | first deploy stopped by the gate: 8 failures, one real bug: `stories.size_by_points` came back from `jsonb` with its keys sorted by length (L, M, S, XL, XS), so the check « smallest first » refused the PO's sizes. Fixed in `StoryRules` (sizes put in order of their bound, two sizes on one bound refused), with a unit test. Second deploy `313 passed`, all four services up; it carried another session's change in progress (the starting backlog of 13 roadmap features, BRD 0.9) | ok |
| TST-117 | M17 | the scheduler on the fresh volume: 13 starting items in as roadmap items; the 6 Airtable records re-ingested and analysed in one call (0.082098 USD, 6 new features); estimates in two batches, 10 then 9, 0 refused, 0 corrections (0.177319 and 0.146826 USD); 19 items ranked, 2 Must | ok |
| TST-117 | M17 | automatic drafts (HLD-033), one per run once nothing waited, in rank order: rank 1 (a bug), 5 points M, 5 criteria, 11.7 s, 0.054336 USD (cache written); rank 6, 13 points XL, 6 criteria, 3 slices, 14.1 s, 0.036105 USD (cache read); 0 refused; the next run found no candidate | ok |
| TST-117 | M17 | BRD-505 through the API: `POST /features/{id}/stories` with « Découpe en deux » on the rank 1 item, `ok` in 12.2 s end to end (BRD-302), 0.039321 USD; version 2 has two slices in its split suggestion and keeps 5 points; `GET` lists version 2 then version 1, each with its size, cost, latency and Markdown; `/backlog` carries the latest version of each item. The Markdown read by eye: every section in French, criteria and slices numbered | ok |
| TST-117 | M17 | owner: the stories on screen once the User stories screen exists (TST-205); the role reads the form's segment as given, « agency owner », inside a French sentence | pending |
| TST-113 | M13 | `deploy.sh`: `226 passed` on the first run; ruff clean. Live prioritizer on the real backlog, rolled back: 10 estimated, 0 refused, 0 corrections, 5,730 output tokens (573 per item), 0.147124 USD (0.0147 per item), 50.8 s; the backlog unchanged afterwards | ok |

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
| TST-041 | `unit/test_scoring.py` | §2 | LLD-022 |
| TST-042 | `unit/test_estimate_guardrails.py` | §2 | LLD-022 |
| TST-043 | `unit/test_prioritizer_schema.py` | §2 | LLD-021 |
| TST-044 | `unit/test_starting_backlog.py` | §2 | LLD-020 |
| TST-045 | `unit/test_backlog_edits.py` | §2 | LLD-011, LLD-025 |
| TST-046 | `unit/test_decisions.py` | §2 | LLD-024 |
| TST-047 | `portal/src/lib/*.test.ts` | §2 | LLD-026 |
| TST-048 | `unit/test_writer_schema.py` | §2 | LLD-027 |
| TST-049 | `unit/test_evidence.py`, `test_story_rules.py`, `test_story_guardrails.py`, `test_story_markdown.py` | §2 | LLD-028 |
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
| TST-051 | `contract/test_scheduler_loop.py` | §3 | LLD-011, LLD-019 |
| TST-052 | `contract/test_backlog.py` | §3 | LLD-020 |
| TST-053 | `contract/test_prioritizer_agent.py` | §3 | LLD-013, LLD-021 |
| TST-054 | `contract/test_prioritise_service.py` | §3 | LLD-011, LLD-022 |
| TST-055 | `contract/test_override_service.py` | §3 | LLD-011, LLD-022 |
| TST-056 | `contract/test_api.py` | §3 | LLD-011, LLD-015, LLD-023 |
| TST-057 | `contract/test_api.py`, the portal's routes | §3 | LLD-011, LLD-012, LLD-013, LLD-020, LLD-022, LLD-023, LLD-024, LLD-025 |
| TST-061 | `live/test_prioritise_live.py` | §3 | LLD-021, LLD-022 |
| TST-058 | `contract/test_writer_agent.py` | §3 | LLD-013, LLD-016, LLD-027 |
| TST-062 | `live/test_writer_live.py` | §3 | LLD-027 |
| TST-059 | `contract/test_write_story_service.py` | §3 | LLD-011, LLD-012, LLD-013, LLD-028 |
| TST-050 | `contract/test_api.py`, the writer's routes | §3 | LLD-011, LLD-023, LLD-028 |
| TST-031 | analyst eval (pending, dataset part) | §4 | BRD-004, LLD-017, LLD-018 |
| TST-100 | hand checks of M0 | §6 | LLD-008, LLD-009, ARC-002 |
| TST-101 | hand checks of M1 | §6 | LLD-001, LLD-002, LLD-004, LLD-006, LLD-007, LLD-009, LLD-010 |
| TST-102 | hand checks of M2 | §6 | LLD-005, LLD-012, LLD-013 |
| TST-103 | hand checks of M3 | §6 | LLD-014 |
| TST-104 | hand checks of M4 | §6 | LLD-015 |
| TST-105 | hand checks of M5 | §6 | LLD-004, LLD-016 |
| TST-106 | hand checks of M6 | §6 | LLD-013, LLD-017 |
| TST-107 | hand checks of M7 | §6 | LLD-012, LLD-013, LLD-014, LLD-018 |
| TST-108 | hand checks of M8 | §6 | LLD-006, LLD-008, LLD-009, LLD-012, LLD-019 |
| TST-109 | hand checks of M9 | §6 | LLD-020 |
| TST-110 | hand checks of M10 | §6 | LLD-013, LLD-021 |
| TST-111 | hand checks of M11 | §6 | LLD-022 |
| TST-112 | hand checks of M12 | §6 | LLD-008, LLD-023 |
| TST-113 | hand checks of M13 | §6 | LLD-021, LLD-022 |
| TST-114 | hand checks of M14 | §6 | LLD-008, LLD-019, LLD-022, LLD-023 |
| TST-115 | hand checks of M15 | §6 | LLD-008, LLD-009, LLD-012, LLD-018, LLD-021, LLD-024, LLD-025, LLD-026 |
| TST-116 | hand checks of M16 | §6 | LLD-009, LLD-013, LLD-027 |
| TST-117 | hand checks of M17 | §6 | LLD-009, LLD-012, LLD-019, LLD-023, LLD-028 |

### Acceptance checks and objective measures

| ID | Check | Traces to | Result |
| --- | --- | --- | --- |
| TST-201 | demo scenario on the deployed URL, by hand, recorded in §5 | BRD-501 | pending (dashboard built, M15; channels and tunnel to come) |
| TST-202 | same | BRD-502 | pending |
| TST-203 | same | BRD-503 | pending |
| TST-204 | same | BRD-504 | in part (M15): the effort change, its instant re-rank and the save are on screen; the run that keeps it after a later prioritisation is checked by TST-054 |
| TST-205 | same | BRD-505 | in part (M17): written, regenerated with « Découpe en deux », both versions kept and the Markdown, through the API on the server (TST-117); the User stories screen to come |
| TST-206 | same | BRD-506 | pending |
| TST-207 | same (proposed scenario) | BRD-507 | pending |
| TST-208 | same (proposed scenario) | BRD-508 | pending |
| TST-301 | timed read of highlights and themes at the rehearsal | BRD-001 | pending |
| TST-302 | every prioritised item carries a rationale per input and for MoSCoW: refused otherwise (TST-042), stored with them (TST-054), on the real backlog (TST-061) | BRD-002 | ok (M13) |
| TST-303 | eval: rubric judge on stories | BRD-003 | pending (writer) |
| TST-304 | eval: request recall and theme precision on the annotated set (BRD-406) | BRD-004 | pending (TST-031, dataset part) |
| TST-305 | no name, email or comment in any row or log (TST-015, TST-019, TST-022, TST-025); no prompt in the `ai_call` row or the logs, even at DEBUG (TST-016) | BRD-005 | ingest ok (M4); agent runtime ok (M5); analysis ok (M7), within the scrub's stated limits |
