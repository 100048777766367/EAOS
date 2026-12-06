"""Master Router aggregating all sub-routers for apps/api.

All lines strictly < 88 characters.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter

from apps.api.app.routers.agents import router as agents_router
from apps.api.app.routers.analytics import router as analytics_router
from apps.api.app.routers.autonomous import (
    router as autonomous_router,
)
from apps.api.app.routers.billing import router as billing_router
from apps.api.app.routers.capability_runtime import (
    router as capability_router,
)
from apps.api.app.routers.crm import router as crm_router
from apps.api.app.routers.dashboard import router as dashboard_router
from apps.api.app.routers.dxs_router import router as dxs_router
from apps.api.app.routers.events_chaos import (
    router as events_chaos_router,
)
from apps.api.app.routers.federation import (
    router as federation_router,
)
from apps.api.app.routers.finance import router as finance_router
from apps.api.app.routers.governance import (
    router as governance_router,
)
from apps.api.app.routers.health import router as health_router
from apps.api.app.routers.identity import router as identity_router
from apps.api.app.routers.intelligence import (
    router as intelligence_router,
)
from apps.api.app.routers.knowledge import router as knowledge_router
from apps.api.app.routers.knowledge_vault import (
    router as knowledge_vault_router,
)
from apps.api.app.routers.marketing import (
    router as marketing_router,
)
from apps.api.app.routers.memory_knowledge import (
    router as memory_router,
)
from apps.api.app.routers.notifications import (
    router as notifications_router,
)
from apps.api.app.routers.observability_router import (
    router as observability_router,
)
from apps.api.app.routers.sales import router as sales_router
from apps.api.app.routers.security import router as security_router
from apps.api.app.routers.tasks import router as tasks_router
from apps.api.app.routers.telemetry_performance import (
    router as telemetry_router,
)
from apps.api.app.routers.tenancy import router as tenancy_router
from apps.api.app.routers.workspace_fs import (
    router as workspace_fs_router,
)

logger = logging.getLogger("eaos.gateway")

master_router = APIRouter()

# 1. Gắn Task Lifecycle Router chuẩn thực tế (WAL + OPA + SWE + Fix Memory, ADR-0009)
master_router.include_router(tasks_router)

# 2. Gắn các router phân hệ nghiệp vụ
master_router.include_router(health_router)
master_router.include_router(identity_router)
master_router.include_router(capability_router)
master_router.include_router(knowledge_vault_router)
master_router.include_router(knowledge_router)
master_router.include_router(memory_router)
master_router.include_router(governance_router)
master_router.include_router(security_router)
master_router.include_router(telemetry_router)
master_router.include_router(events_chaos_router)
master_router.include_router(federation_router)
master_router.include_router(tenancy_router)
master_router.include_router(intelligence_router)
master_router.include_router(autonomous_router)
master_router.include_router(agents_router)
master_router.include_router(notifications_router)
master_router.include_router(billing_router)
master_router.include_router(analytics_router)
master_router.include_router(crm_router)
master_router.include_router(finance_router)
master_router.include_router(marketing_router)
master_router.include_router(sales_router)
master_router.include_router(workspace_fs_router)
master_router.include_router(dxs_router)
master_router.include_router(observability_router)
master_router.include_router(dashboard_router)
