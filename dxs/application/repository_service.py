from __future__ import annotations

from pathlib import Path

from dxs.application.compatibility_service import CompatibilityService
from dxs.application.migration_service import MigrationService
from dxs.application.repository_doctor import RepositoryDoctor
from dxs.application.validate_repository import RepositoryValidator
from dxs.contracts.scaffolding import ScaffoldResult
from dxs.contracts.versioning import ContractVersion
from dxs.domain.compatibility import CompatibilityResult
from dxs.domain.migration import MigrationRequest, MigrationResult
from dxs.domain.repository import RepositoryContext
from dxs.domain.validation import ValidationResult
from dxs.evidence.model import Evidence
from dxs.evidence.service import EvidenceService
from dxs.health.model import HealthReport
from dxs.health.service import HealthService
from dxs.ports.repository_context import RepositoryContextProvider
from dxs.remediation.model import Remediation
from dxs.remediation.service import RemediationService
from dxs.scaffolding.service import ScaffoldingService


class RepositoryApplication:
    """
    Application facade for DXS repository operations.

    All CLI and external entrypoints should communicate
    through this facade.
    """

    def __init__(
        self,
        context_provider: RepositoryContextProvider,
        compatibility_service: CompatibilityService,
        health_service: HealthService,
        evidence_service: EvidenceService,
        remediation_service: RemediationService,
        scaffolding_service: ScaffoldingService,
        migration_service: MigrationService | None = None,
    ) -> None:
        self._context_provider = context_provider

        self._doctor = RepositoryDoctor()
        self._validator = RepositoryValidator()

        self._compatibility = compatibility_service
        self._health = health_service
        self._evidence = evidence_service
        self._remediation = remediation_service
        self._scaffolding = scaffolding_service
        self._migration = migration_service or MigrationService(
            compatibility_service=compatibility_service,
        )

    def discover(
        self,
        root: Path,
    ) -> RepositoryContext:
        return self._context_provider.discover(root)

    def inspect(
        self,
        root: Path,
    ) -> list[str]:
        context = self.discover(root)

        return self._doctor.inspect(context)

    def validate(
        self,
        root: Path,
    ) -> list[ValidationResult]:
        context = self.discover(root)

        return self._validator.validate(context)

    def compatibility(
        self,
        current: ContractVersion,
        target: ContractVersion,
    ) -> CompatibilityResult:
        return self._compatibility.check(
            current=current,
            target=target,
        )

    def migration(
        self,
        current_version: str,
        target_version: str,
    ) -> MigrationResult:
        """Plan a contract migration through MigrationService."""
        return self._migration.plan(
            MigrationRequest(
                current_version=current_version,
                target_version=target_version,
            )
        )

    def health(
        self,
        passed: int,
        failed: int,
    ) -> HealthReport:
        """Repository health contract."""
        return self._health.evaluate(
            passed=passed,
            failed=failed,
        )

    def evidence(
        self,
        key: str,
        value: str,
        source: str,
    ) -> Evidence:
        """Evidence collection contract."""
        return self._evidence.capture(
            key=key,
            value=value,
            source=source,
        )

    def remediation(
        self,
        key: str,
        description: str,
    ) -> Remediation:
        """Remediation planning contract."""
        return self._remediation.create(
            key=key,
            description=description,
        )

    def scaffold(
        self,
        root: Path,
        name: str,
    ) -> ScaffoldResult:
        """Repository scaffolding contract."""
        return self._scaffolding.scaffold(
            root=root,
            name=name,
        )
