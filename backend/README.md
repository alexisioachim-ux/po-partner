# backend

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

The Python package behind the `api` and `scheduler` processes: one image (`backend/Dockerfile`), two commands. Importable as `backend.*`; `pyproject.toml` and `uv.lock` sit at the repository root.

| Module | Holds |
| --- | --- |
| `config.py` | `Config`, read from the environment only |
| `logging_config.py` | JSON lines to stdout |
| `api/` `scheduler/` `services/` `agents/` `domain/` `repository/` `sources/` | the seven layers; each `__init__.py` states what the layer owns and never does |

Module internals: `docs/LLD.md`. Nothing here runs on the Mac; the image is built and tested on the server by `scripts/deploy.sh`.
