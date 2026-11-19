# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The analyst agent (HLD-020): reads a batch of feedbacks and reports what customers say.

Files, not a framework (HLD-102): `prompt.md` (the instructions), `schema.py` (the
answer it must return) and `agent.py` (one call through the shared runtime). It
never decides, never checks its answer against the database and never writes:
guardrails, merge and storage belong to the analyse service (`backend/services/analyse.py`).
"""
