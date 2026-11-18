# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `api`: the public surface (flow B).

Owns the HTTP routes: reads, commands, chat over SSE, admin, health. Dispatches
reads to the repository, commands to the services, chat to the assistant agent.
Never holds logic, SQL or agent calls of its own. Arrives with a later part.
"""
