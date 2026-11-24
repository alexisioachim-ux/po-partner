# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The assistant agent (HLD-023): the PO's chat, and the deeper « Pourquoi ? » (HLD-115).

Files, not a framework (HLD-102): `prompt.md` (the instructions), `tools.py` (the
reads and commands, each a function a route already calls, HLD-134) and `agent.py`
(one turn on the SDK's tool runner, streamed). It answers from stored data, never
computes a score, and changes data only through a command the PO confirmed in their
next message (HLD-132). It writes nothing itself: the chat and explain services
store what a turn yields (M22).
"""
