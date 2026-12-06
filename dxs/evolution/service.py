from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dxs.contracts.execution import ExecutionOutcome, ExecutionStatus

from .capability_discovery import CapabilityDiscovery, DiscoveredCapability
from .evidence import EvolutionEvidence, EvolutionEvidenceService
from .health import HealthCheck, HealthModel
from .migration_readiness import (
    MigrationReadiness,
    MigrationReadinessService,
)


@dataclass(frozen=True, slots=True)
class EvolutionCandidate:
    """Immutable evolution proposal derived from runtime outcome."""

    execution_id: str
    eligible: bool
    reason: str
    target: str
    status: str
    metadata: dict[str, Any]


class EvolutionService:
    """Application facade for diagnostics, evidence and evolution."""

    def __init__(self) -> None:
        self._discovery = CapabilityDiscovery()
        self._readiness = MigrationReadinessService()
        self._evidence = EvolutionEvidenceService()

    def discover(
        self,
        root: Path,
    ) -> tuple[DiscoveredCapability, ...]:
        """Discover capabilities from the real repository."""
        return self._discovery.discover(root)

    def health(
        self,
        capabilities: tuple[DiscoveredCapability, ...],
    ) -> HealthModel:
        """Build health from discovered repository capabilities."""
        checks = tuple(
            HealthCheck(
                name=capability.name,
                passed=capability.available,
                detail=capability.source,
            )
            for capability in capabilities
        )

        return HealthModel.from_checks(checks)

    def migration_readiness(
        self,
        *,
        health: HealthModel,
        contract_compatible: bool,
        migration_requested: bool = False,
    ) -> MigrationReadiness:
        """Evaluate migration readiness without performing migration."""
        return self._readiness.evaluate(
            repository_healthy=health.status.value == "healthy",
            contract_compatible=contract_compatible,
            migration_requested=migration_requested,
        )

    def evidence(
        self,
        root: Path,
        *,
        capabilities: tuple[DiscoveredCapability, ...],
        health: HealthModel,
        readiness: MigrationReadiness,
    ) -> EvolutionEvidence:
        """Collect immutable evolutionary evidence."""
        return self._evidence.collect(
            root,
            capability_count=len(capabilities),
            healthy=health.status.value == "healthy",
            migration_ready=readiness.ready,
        )

    def evaluate_outcome(
        self,
        outcome: ExecutionOutcome,
        *,
        target: str | None = None,
    ) -> EvolutionCandidate:
        """Turn a verified execution outcome into an evolution candidate.

        This method proposes evolution only. It never mutates the repository.
        """

        target_name = target or outcome.metadata.get(
            "target",
            outcome.execution_id,
        )

        if outcome.status is ExecutionStatus.COMPLETED and outcome.success:
            return EvolutionCandidate(
                execution_id=outcome.execution_id,
                eligible=True,
                reason="Verified successful execution may become an evolution candidate.",
                target=str(target_name),
                status=outcome.status.value,
                metadata={
                    "evidence_path": outcome.evidence_path,
                    "evidence_hash": outcome.evidence_hash,
                },
            )

        if outcome.status is ExecutionStatus.ROLLED_BACK:
            return EvolutionCandidate(
                execution_id=outcome.execution_id,
                eligible=False,
                reason="Rolled-back execution is not eligible for automatic evolution.",
                target=str(target_name),
                status=outcome.status.value,
                metadata={
                    "evidence_path": outcome.evidence_path,
                    "evidence_hash": outcome.evidence_hash,
                },
            )

        return EvolutionCandidate(
            execution_id=outcome.execution_id,
            eligible=False,
            reason="Unverified or failed execution cannot become an evolution candidate.",
            target=str(target_name),
            status=outcome.status.value,
            metadata={
                "evidence_path": outcome.evidence_path,
                "evidence_hash": outcome.evidence_hash,
            },
        )

    def evolve_from_outcome(
        self,
        outcome: ExecutionOutcome,
        *,
        target: str | None = None,
    ) -> EvolutionCandidate:
        """Explicit evolution proposal entry point."""

        return self.evaluate_outcome(
            outcome,
            target=target,
        )


__all__ = [
    "EvolutionCandidate",
    "EvolutionService",
]
