# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""What the routes receive from the process: a unit of work per request, and the shared clients.

A streamed route gets a factory of short units of work instead (`open_session`, M22):
the request's own session would stay open across Claude's requests.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass

import anthropic
from fastapi import Request
from sqlalchemy import Engine
from sqlmodel import Session

from backend.repository.database import session_scope
from backend.sources.source_item import SourceConnector


@dataclass(frozen=True)
class ProcessResources:
    """Built once at start and shared by every request."""

    engine: Engine
    claude: anthropic.Anthropic
    connectors: list[SourceConnector]
    pseudonym_secret: str
    scheduler_interval_seconds: int  # for the top bar's « prochain passage » (M15)


def resources(request: Request) -> ProcessResources:
    """The process's resources, kept on the app at start."""
    return request.app.state.resources


def session(request: Request) -> Iterator[Session]:
    """One unit of work for the request: committed when it succeeds, rolled back otherwise."""
    with session_scope(resources(request).engine) as unit_of_work:
        yield unit_of_work


def open_session(request: Request) -> Callable[[], AbstractContextManager[Session]]:
    """Short units of work on demand, for a stream: none stays open while Claude answers."""
    engine = resources(request).engine
    return lambda: session_scope(engine)
