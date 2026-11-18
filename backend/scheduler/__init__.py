# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `scheduler`: the timer loop (flow A).

Owns the one process that runs on a timer: each run ingests, analyses and
triggers automatic follow-ups by calling the services. Never does anything the
API could not also trigger through the same services. Entry point:
`python -m backend.scheduler`.
"""
