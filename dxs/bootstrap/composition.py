from __future__ import annotations

from dxs.adapters.compatibility import CompatibilityAdapter
from dxs.adapters.repository_context import RepositoryContextProvider
from dxs.application.compatibility_service import CompatibilityService
from dxs.application.migration_service import MigrationService
from dxs.application.repository_service import RepositoryApplication
from dxs.evidence.service import EvidenceService
from dxs.health.service import HealthService
from dxs.remediation.service import RemediationService
from dxs.scaffolding.service import ScaffoldingService


def create_repository_application() -> RepositoryApplication:
    """
    DXS composition root.
    """

    context_provider = RepositoryContextProvider()

    compatibility_service = CompatibilityService(
        checker=CompatibilityAdapter(),
    )

    migration_service = MigrationService(
        compatibility_service=compatibility_service,
    )

    health_service = HealthService()
    evidence_service = EvidenceService()
    remediation_service = RemediationService()
    scaffolding_service = ScaffoldingService()

    return RepositoryApplication(
        context_provider=context_provider,
        compatibility_service=compatibility_service,
        health_service=health_service,
        evidence_service=evidence_service,
        remediation_service=remediation_service,
        scaffolding_service=scaffolding_service,
        migration_service=migration_service,
    )


__all__ = [
    "create_repository_application",
]
