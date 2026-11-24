# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The FastAPI application: the database prepared at start, the shared clients, the three routers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.agents.runtime import create_claude_client
from backend.api import routes_chat, routes_command, routes_read
from backend.api.dependencies import ProcessResources
from backend.config import Config
from backend.defaults import DEFAULTS_DIR
from backend.repository.database import create_engine_from, prepare_database
from backend.sources.connectors import connectors_from


def create_app(config: Config) -> FastAPI:
    """The app with its resources; the database is prepared when it starts (idempotent, locked)."""
    process = ProcessResources(
        engine=create_engine_from(config),
        claude=create_claude_client(config),
        connectors=connectors_from(config),
        pseudonym_secret=config.pseudonym_secret.get_secret_value(),
        scheduler_interval_seconds=config.scheduler_interval_seconds,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        prepare_database(process.engine, DEFAULTS_DIR)
        yield
        process.engine.dispose()

    app = FastAPI(title="PO Partner API", lifespan=lifespan)
    app.state.resources = process
    app.include_router(routes_read.router)
    app.include_router(routes_command.router)
    app.include_router(routes_chat.router)
    return app
