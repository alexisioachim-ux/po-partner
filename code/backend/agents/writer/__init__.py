# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The writer agent (HLD-022): one user story for one backlog item.

Files, not a framework (HLD-102): `prompt.md` (the instructions), `schema.py` (the
answer it must return) and `agent.py` (one call through the shared runtime). It
writes the narrative, the acceptance criteria, the points with their reason, the
assumptions, the open questions, the INVEST review and a split suggestion. It never
chooses which item gets a story and never writes: the write_story service checks
and stores its answer (M17).
"""
