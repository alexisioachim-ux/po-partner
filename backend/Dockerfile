# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
# backend image: one build, two commands (api, scheduler). Build context: the repository root.
# Python 3.12 slim, dependencies installed by uv from the versioned lock, non-root user.
# Compose builds it (compose.yaml); nothing is ever built or run on the Mac.

FROM python:3.12-slim

# uv, same version as the one that produced uv.lock on the Mac.
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Unprivileged runtime user (ARCHITECTURE §4). /app stays root-owned and read-only for it.
RUN useradd --system --uid 10001 --no-create-home app

# Dependencies first: this layer is cached until pyproject.toml or uv.lock changes.
# The dev group (pytest, ruff) is included on purpose: tests run inside this image.
# The uv download cache is a BuildKit cache mount: wheels are not baked into the image.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project

# The package itself: a small layer that rebuilds on every deploy.
COPY backend/ ./backend/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

USER app

# Default process; compose sets the command per service.
CMD ["python", "-m", "backend.scheduler"]
