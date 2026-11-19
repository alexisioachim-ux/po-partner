# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The prioritizer agent (HLD-021): estimates backlog items, each value with its reason.

Files, not a framework (HLD-102): `prompt.md` (the instructions), `schema.py` (the
answer it must return) and `agent.py` (one call through the shared runtime). It
estimates RICE inputs and MoSCoW with a rationale each, risks and dependencies,
and writes the sprint recommendation. It never computes a score or a rank (code
does, HLD-104), never moves a value the PO locked, and never writes: the
prioritise service checks and stores its answer.
"""
