# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""The FastAPI application: the database prepared at start, the shared clients, the three routers.

The services refuse with their own errors; `REFUSALS` says, once for every route,
which HTTP status and detail each one answers, so no route converts an error itself.
"""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.agents.runtime import create_claude_client
from backend.api import routes_chat, routes_command, routes_read
from backend.api.dependencies import ProcessResources
from backend.config import Config
from backend.defaults import DEFAULTS_DIR
from backend.domain.backlog_edits import FeatureNotFoundError, InvalidEditError
from backend.repository.database import create_engine_from, prepare_database
from backend.services.backlog import DuplicateItemError
from backend.services.chat import ConversationNotFoundError, InvalidMessageError, InvalidTitleError
from backend.services.validate_story import StoryVersionNotFoundError
from backend.services.write_story import InvalidStoryRequestError
from backend.sources.connectors import connectors_from

# Each refusal: its status, and its detail; None sends the refusal's own message,
# which carries ids and rules only, never content.
REFUSALS: dict[type[Exception], tuple[int, str | None]] = {
    FeatureNotFoundError: (404, "no such feature"),
    StoryVersionNotFoundError: (404, "no such story version"),
    ConversationNotFoundError: (404, "no such conversation"),
    DuplicateItemError: (409, "a feature has this title"),
    InvalidEditError: (422, None),
    InvalidStoryRequestError: (422, None),
    InvalidMessageError: (422, None),
    InvalidTitleError: (422, None),
}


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
    for refusal, (status, detail) in REFUSALS.items():
        app.add_exception_handler(refusal, refusal_answer(status, detail))
    return app


def refusal_answer(
    status: int, detail: str | None
) -> Callable[[Request, Exception], Awaitable[JSONResponse]]:
    """The handler of one kind of refusal: its status, its detail or its own message."""

    async def answer(_: Request, error: Exception) -> JSONResponse:
        return JSONResponse(status_code=status, content={"detail": detail or str(error)})

    return answer
