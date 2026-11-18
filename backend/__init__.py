# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""PO Partner backend: one package, two processes.

The same image runs as `api` (flow B: reads, commands, chat) and as `scheduler`
(flow A: ingest, batch analysis, automatic follow-ups). Seven layers, one rule
each, documented in the docstring of each sub-package and in docs/HLD.md §5.1:
`api`, `scheduler`, `services`, `agents`, `domain`, `repository`, `sources`.
Process configuration is in `backend.config`; logging in `backend.logging_config`.
"""
