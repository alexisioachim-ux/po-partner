# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What the routes receive from the process: a unit of work per request, and the shared clients."""

from collections.abc import Iterator
from dataclasses import dataclass

import anthropic
from fastapi import Request
from sqlalchemy import Engine
from sqlmodel import Session

from backend.repository.database import session_scope
from backend.sources.airtable import AirtableSource


@dataclass(frozen=True)
class ProcessResources:
    """Built once at start and shared by every request."""

    engine: Engine
    claude: anthropic.Anthropic
    connectors: list[AirtableSource]
    pseudonym_secret: str
    scheduler_interval_seconds: int  # for the top bar's « prochain passage » (M15)


def resources(request: Request) -> ProcessResources:
    """The process's resources, kept on the app at start."""
    return request.app.state.resources


def session(request: Request) -> Iterator[Session]:
    """One unit of work for the request: committed when it succeeds, rolled back otherwise."""
    with session_scope(resources(request).engine) as unit_of_work:
        yield unit_of_work
