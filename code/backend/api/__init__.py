# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `api`: the public surface (flow B).

Owns the HTTP routes: reads, commands and health (M12); chat over SSE and admin
come with later parts. Dispatches reads to the repository's read models and
commands to the services, the same functions the scheduler calls. Never holds
logic, SQL or agent calls of its own. Entry point: `python -m backend.api`.
"""
