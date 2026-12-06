"""API Application Lifespan Events Manager."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

logger = structlog.get_logger()


@asynccontextmanager
async def api_app_lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Manage EAOS API Gateway startup and graceful shutdown lifecycle."""
    logger.info("Initializing EAOS API Gateway...", version=app.version)
    yield
    logger.info("Shutting down EAOS API Gateway gracefully...")
