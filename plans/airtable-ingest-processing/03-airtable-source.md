# M3 — Airtable source

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Status: **done**, 2026-11-18. Part 1, module 3. The three **[decide]** points confirmed by the owner. Results at the end. Depends on M1 (done); M2 is not needed, the connector knows no table.

## Goal

The Airtable connector: read the form's records after a cursor, re-read records by id, return them as in-memory `SourceItem`s. The only code that knows Airtable's API, field names and pagination. Ingest (M4) and the analyst (M6) see `SourceItem`, so Gmail and Jira plug in behind the same two functions later.

## What M3 proves

Offline tests on recorded API responses pass in the image (query built right, two pages followed, fields mapped, boundary handled, errors typed, no text in `repr`). A live test, run on demand on the server with the server's token, returns the five sample records of the real base.

## Decisions

- **[decide] HTTP client: `httpx`.** One dependency, timeouts and typed errors built in, a `MockTransport` for the offline tests. The alternative is the standard library's `urllib`, as in the bootstrap script: no dependency, but hand-rolled errors and no clean way to test without the network.
- **[decide] Cursor semantics: `>=`, duplicates dropped by ingest.** The query is `NOT(IS_BEFORE({created_time}, cursor))`, so the record at the boundary is read again on the next run and ingest's unique `(source, source_ref)` drops it. One cheap re-read per run instead of the strict `IS_AFTER`, which skips a record created in the same millisecond as the cursor (five records inserted in one request share a timestamp, as our samples do).
- **[decide] The live check becomes a pytest test marked `live`**, deselected by default, run on the server with `docker compose run --rm test pytest -m live`, using the token from the server's `.env`. `scripts/airtable_fetch_check.py` is deleted: it duplicated the connector's logic and could only run on the Mac, which the development process forbids for product code. `scripts/airtable_bootstrap.py` stays: one-off setup tooling.
- **Table by id.** The records API accepts the table id in the path, and the link to open a record needs it: `https://airtable.com/{base}/{table}/{record}`. The product reads `AIRTABLE_TABLE_ID`; the bootstrap script keeps `AIRTABLE_TABLE` (the name) for its schema lookup. The id is read once from the meta API with the existing token and added to `private/.env` and the server's `.env`.
- **Configuration**: `AIRTABLE_TOKEN` (`SecretStr`, never logged), `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE_ID` join `Config`; `AIRTABLE_FORM_URL` is for the portal, later. Compose passes the three to the backend services. Credentials move to the encrypted `settings` table in the admin part (HLD §10).
- **`SourceItem`**: a pydantic model with `source`, `source_ref`, `received_at` (timezone-aware), `link`, `plan`, `role`, `area`, `nps_score`, and `author`, `email`, `text` marked `repr=False`, so a log line or an exception that prints the item never shows a name or a comment. Shared by every source; lives in `backend/sources/source_item.py`.
- **`AirtableSource(token, base_id, table_id, client=None)`** with `fetch_since(cursor) -> FetchResult(items, next_cursor)` and `fetch_by_refs(refs) -> list[SourceItem]`. Page size 100, sort by `created_time` ascending, `offset` followed until absent. `fetch_by_refs` uses `OR(RECORD_ID() = '...')` in chunks of 50 ids. `next_cursor` is the last item's `createdTime`, or the input cursor when nothing came back. Field names (`author_name`, `email`, `plan`, `role`, `area`, `nps_score`, `comment`, `created_time`) are the source contract the bootstrap script creates; they are module constants.
- **Errors**: `SourceError(source, status, message)` on any HTTP error or timeout, carrying Airtable's error type and message, never a record. On `429` (5 requests per second per base) the same error: the scheduler's next run is the retry. Timeout 30 s.
- **No protocol class yet.** A `Source` protocol arrives with the second source (Gmail), not before.
- **Recorded fixtures**: the real response of the base, recorded once from the Mac with the standard library (tooling against a third-party API, allowed), stored under `tests/contract/fixtures/airtable/`. The data is synthetic. A two-page variant is derived from it to test pagination.

## Files

| File | Content |
| --- | --- |
| `pyproject.toml`, `uv.lock` | `httpx` |
| `backend/config.py` | the three Airtable keys |
| `backend/sources/source_item.py` | `SourceItem`, `FetchResult`, `SourceError` |
| `backend/sources/airtable.py` | `AirtableSource`; about 120 lines |
| `compose.yaml` | Airtable keys in the backend environment anchor |
| `.env.example` | `AIRTABLE_TABLE_ID` |
| `scripts/airtable_fetch_check.py` | deleted |
| `tests/contract/fixtures/airtable/page.json`, `page_1.json`, `page_2.json` | recorded responses |
| `tests/contract/test_airtable_source.py` | offline, `MockTransport`: query (formula, sort, page size), pagination, mapping, timezone, `next_cursor` with and without items, `fetch_by_refs` chunking, 429 → `SourceError`, `repr` hides text |
| `tests/contract/test_airtable_live.py` | marked `live`: the real base answers, every item has a `source_ref` and a `received_at`, nothing printed |
| `pyproject.toml` | pytest marker `live`, deselected by default (`-m "not live"`) |
| `docs/LLD.md` | §3 config keys; §14 Sources: Airtable |
| `docs/TEST_BOOK.md` | offline and live tests; how to run the live one |
| `JOURNAL.md` | one entry |

## Steps

1. Owner decides the three **[decide]** points.
2. Read the table id from the meta API (Mac, standard library, token never printed); add `AIRTABLE_TABLE_ID` to `private/.env`; record the fixture.
3. `uv add httpx`; write `source_item.py`, `airtable.py`, config, compose, tests; delete the old script.
4. Lint on the Mac; refresh the server `.env` (one `scp`, the same way as M0); `scripts/deploy.sh`.
5. Run the live test on the server; verify; LLD, Test book, journal.

## Verification (on the server)

- `deploy.sh` green; offline tests pass; the `live` test is deselected in the normal run.
- `docker compose run --rm test pytest -m live`: passes, five items, no text in the output.
- The scheduler still exits 0 (`database ready`): config with the new keys loads.
- Host counts unchanged.
- Owner verifies: nothing to run; the live test result in the journal.

## Not in M3

Storing anything (M4), pseudonymisation (M4), the analyst's batch (M6), Gmail and Jira (Part 2), credentials in `settings` (admin part).

## Risks

- Airtable formula quoting: the cursor is an ISO string we produce, never user input; quoted with single quotes, no escaping needed.
- The meta API needs `schema.bases:read`; the token has it (M0 of the morning).
- Clock skew between Airtable and us is irrelevant: the cursor is Airtable's own `createdTime`.

Rough effort: 1.5 h.

## Result (2026-11-18)

| Check | Result |
| --- | --- |
| Fixture | recorded from the real base: 5 records, 0 email values to scrub, 1 distinct `createdTime`, which is exactly the same-millisecond case the `>=` cursor exists for |
| `deploy.sh` | `34 passed, 1 deselected` in 0.9 s; green on the first run |
| Live test | `docker compose run --rm test pytest -m live`: 1 passed in 2.9 s; five items, inclusive boundary confirmed, `fetch_by_refs` returns the asked record |
| `scheduler` | exits 0 with the three new keys |
| Lint | two docstring findings slipped past the first deploy (a long line, a missing `__init__` docstring): the chain did not stop on ruff's exit code; fixed, redeployed |
| Removed | `scripts/airtable_fetch_check.py`; the live test replaces it |
| Configuration | `AIRTABLE_TABLE_ID` added to `private/.env` and the server `.env` (one `scp`) |
| Documents | LLD §2, §3, §14; Test book |
