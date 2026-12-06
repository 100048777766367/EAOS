"""EAOS Main API Gateway Assembly.

Exposes core, governance, federation, sandbox, security, and intelligence APIs.
"""

from __future__ import annotations

from importlib import import_module, util
from typing import Any, Final

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from apps.api.app.container import telemetry_service
from apps.api.app.exception_handlers import (
    custom_api_exception_handler,
)
from apps.api.app.lifespan import api_app_lifespan
from apps.api.app.routers.master_routes import master_router
from apps.api.app.settings import api_settings
from apps.api.middleware.policy_middleware import (
    PolicyEnforcementMiddleware,
)
from platforms.telemetry.observability import EAOSObservabilityMiddleware


def expose_metrics(app: FastAPI) -> None:
    """Expose metrics when optional instrumentator is present and /metrics is unset."""
    existing_paths = {getattr(route, "path", "") for route in app.routes}
    if "/metrics" in existing_paths:
        return
    if util.find_spec("prometheus_fastapi_instrumentator") is None:
        return
    module = import_module("prometheus_fastapi_instrumentator")
    instrumentator: Any = module.Instrumentator()
    instrumentator.instrument(app).expose(app, endpoint="/metrics")


async def global_unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Catch-all exception handler to ensure CORS headers on 500 errors."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": "ERROR",
            "code": 500,
            "detail": str(exc),
        },
    )


def create_api_app() -> FastAPI:
    """Constructs and assembles the EAOS API Gateway."""
    app: Final[FastAPI] = FastAPI(
        title=api_settings.title,
        version=api_settings.version,
        lifespan=api_app_lifespan,
    )

    # 1. CORS Middleware (Hỗ trợ toàn bộ IP LAN, localhost và tunnel)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://.*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Policy Guard & Live Observability Middleware
    app.add_middleware(PolicyEnforcementMiddleware)
    app.add_middleware(
        EAOSObservabilityMiddleware,
        metrics_repository=telemetry_service,
        system_id="EAOS-GATEWAY",
    )

    # 3. Exception Handlers (Bắt trọn cả HTTP và Unhandled Exceptions)
    app.add_exception_handler(
        StarletteHTTPException,
        custom_api_exception_handler,
    )
    app.add_exception_handler(
        Exception,
        global_unhandled_exception_handler,
    )

    # 4. Master Router Assembly (Single point of ingress)
    app.include_router(master_router)

    # 5. Observability Metrics
    expose_metrics(app)

    return app


app: Final[FastAPI] = create_api_app()
