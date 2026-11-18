# Plans

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

One folder per part of the build. A part is a slice that ends in something verifiable on the server.

- `PLAN.md` — the high-level plan of the part: goal, scope, what done looks like, modules in order, configuration, risks, open points for the owner.
- `NN-<module>.md` — one plan per module, written just before its code: files touched, functions and schemas, tests, documents to update, what the owner verifies.
- Every plan opens with its status (`draft`, `confirmed`, `in progress`, `done`) and date.
- Nothing is coded before its plan is confirmed. When a module is done its knowledge moves to the five documents in `docs/`; the plan stays as the record of the path.

| Part | Folder | Status |
| --- | --- | --- |
| 1 | `airtable-ingest-processing/` | confirmed |
