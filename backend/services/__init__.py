# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `services`: the single writer of product data (flow A).

Owns every write, the Postgres advisory locks between the two processes, and
the `ai_call` rows. Called by the scheduler and by API commands alike, so the
portal and the chat cannot diverge. Never speaks HTTP, never renders anything.
"""
