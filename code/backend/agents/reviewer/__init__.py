# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The reviewer agent (M28): the other agents' work scored against the PO's rulebooks, once a night.

Files, not a framework (HLD-102): `prompt.md` (the instructions), `schema.py` (the
answer it must return) and `agent.py` (one call through the shared runtime). It
judges the stored outputs of the analyst, the prioritizer and the writer, one
verdict each; it never writes: the review service checks and stores its answer.
"""
