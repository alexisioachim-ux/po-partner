# tests

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Two families, two owners.

| Folder | Owner | Content | Runs |
| --- | --- | --- | --- |
| `automatic/` | the build (grows with each module) | `unit/` pure functions and configuration; `contract/` against the compose Postgres and recorded source responses; `live/` against the real sources, on demand; `evals/` agent evaluation sets (with the dataset part), on demand, cost money | `pytest` runs `unit` and `contract` by default and gates every deploy; `pytest tests/automatic/live` or `.../evals` by hand |
| `functional/` | the owner | functional tests designed by the owner; the build never writes here | as the owner decides |

Everything runs on the server inside the `backend` image, never on the Mac.
