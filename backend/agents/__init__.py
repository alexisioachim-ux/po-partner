# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `agents`: the Claude calls and their typed outputs.

One folder per agent (prompt, schema, agent) and one shared runtime. Specialists
return a Pydantic schema from one structured call; the assistant runs a tool loop.
Agents never write product data and never decide: the services do.
"""
