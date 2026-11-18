# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Layer `sources`: read access to the systems of record.

One module per channel (Airtable, Gmail, Jira), each exposing `fetch_since(cursor)`
and `fetch_by_refs(refs)` that return items held in memory only. Never writes to a
source, never stores anything: raw text stays where it came from (HLD §8.1).
"""
