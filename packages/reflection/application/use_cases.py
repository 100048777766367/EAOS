"""Application service for EAOS Reflection & dynamic Root Cause Analysis."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from packages.reflection.domain.models import (
    Recommendation,
    ReflectionReport,
    RootCause,
)
from packages.reflection.domain.ports import ReflectionRepository


class AnalyzeReflectionUseCase:
    """Application Service orchestrating dynamic root cause diagnosis from live triggers."""

    def __init__(self, repository: ReflectionRepository) -> None:
        self.repository = repository

    @staticmethod
    def _classify_failure(
        subject_id: str, trigger_event: str
    ) -> tuple[RootCause, Recommendation, float]:
        text = f"{subject_id} {trigger_event}".lower()

        if any(k in text for k in ("latency", "slow", "timeout", "sla", "400ms", "500ms")):
            return (
                RootCause(
                    id="RC-LATENCY",
                    type="LatencyDegradation",
                    description=(
                        f"Observed latency SLA breach on '{subject_id}' triggered by '{trigger_event}'."
                    ),
                    probability=0.92,
                    evidence=[f"Trigger: {trigger_event}", f"Subject: {subject_id}"],
                ),
                Recommendation(
                    priority="HIGH",
                    action="Profile critical path, verify Splay cache hit rate, and isolate blocking I/O.",
                    reason="Prevent cascading latency saturation across Gateway endpoints.",
                    risk="Cache tuning requires regression validation on memory bounds.",
                ),
                0.92,
            )

        if any(k in text for k in ("memory", "splay", "oom", "leak", "cache")):
            return (
                RootCause(
                    id="RC-MEMORY",
                    type="MemoryPressure",
                    description=(
                        f"Elevated memory pressure or cache eviction pressure on '{subject_id}'."
                    ),
                    probability=0.90,
                    evidence=[f"Trigger: {trigger_event}", f"Subject: {subject_id}"],
                ),
                Recommendation(
                    priority="HIGH",
                    action="Enforce bounded cache eviction limits and inspect retained object graphs.",
                    reason="Maintain deterministic memory footprint under sustained load.",
                    risk="Tighter eviction bounds may marginally raise cold-read latency.",
                ),
                0.90,
            )

        if any(k in text for k in ("security", "opa", "policy", "auth", "secret", "traversal")):
            return (
                RootCause(
                    id="RC-SECURITY",
                    type="SecurityPolicyViolation",
                    description=(
                        f"Security or OPA governance guard violation detected on '{subject_id}'."
                    ),
                    probability=0.96,
                    evidence=[f"Trigger: {trigger_event}", f"Subject: {subject_id}"],
                ),
                Recommendation(
                    priority="HIGH",
                    action="Harden OPA Rego guardrails, deny unverified inputs, and seal audit ledger evidence.",
                    reason="Constitutional Security Policy strictly supersedes execution convenience.",
                    risk="Strict enforcement may block non-compliant legacy callers.",
                ),
                0.96,
            )

        if any(k in text for k in ("runtime", "registry", "corrupt", "checksum", "drift")):
            return (
                RootCause(
                    id="RC-RUNTIME-DRIFT",
                    type="RuntimeRegistryDrift",
                    description=(
                        f"Control-plane registry drift or checksum mismatch detected on '{subject_id}'."
                    ),
                    probability=0.94,
                    evidence=[f"Trigger: {trigger_event}", f"Subject: {subject_id}"],
                ),
                Recommendation(
                    priority="HIGH",
                    action="Run RuntimeControlPlaneService.reconcile_and_recover() and verify SHA-256 seals.",
                    reason="Control-plane files under .eaos/runtime/ must reflect live introspected state.",
                    risk="Brief lock window during atomic registry rewrite.",
                ),
                0.94,
            )

        if any(k in text for k in ("test", "pytest", "mypy", "ruff", "syntax", "verification")):
            return (
                RootCause(
                    id="RC-VERIFICATION",
                    type="VerificationFailure",
                    description=(
                        f"Quality gate or verification failure observed for '{subject_id}'."
                    ),
                    probability=0.93,
                    evidence=[f"Trigger: {trigger_event}", f"Subject: {subject_id}"],
                ),
                Recommendation(
                    priority="HIGH",
                    action="Consult Fix Memory Do-Not-Repeat history and escalate beyond failed strategy.",
                    reason="Avoid repeating previously failed patches and restore green quality gates.",
                    risk="Requires scoped refactor or rollback if verification fails again.",
                ),
                0.93,
            )

        # Default architectural boundary diagnosis (backward compatible with existing tests)
        return (
            RootCause(
                id="RC-01",
                type="BoundaryViolation",
                description=(
                    f"Architectural boundary or contract check failed on '{subject_id}' "
                    f"(trigger: {trigger_event})."
                ),
                probability=0.95,
                evidence=[f"Module: {subject_id}", f"Trigger: {trigger_event}"],
            ),
            Recommendation(
                priority="HIGH",
                action="Re-align hexagonal dependency boundaries via Ports & Adapters.",
                reason="Preserve clean Kernel and Domain isolation from outer adapters.",
                risk="Moderate refactoring effort across adapter boundaries.",
            ),
            0.95,
        )

    def execute(self, subject_id: str, trigger_event: str, passed_checks: bool) -> ReflectionReport:
        report_id = f"REF-{uuid.uuid4().hex[:6].upper()}"
        root_causes: list[RootCause] = []
        recommendations: list[Recommendation] = []
        confidence = 1.0

        if not passed_checks:
            rc, rec, confidence = self._classify_failure(subject_id, trigger_event)
            root_causes.append(rc)
            recommendations.append(rec)
        else:
            recommendations.append(
                Recommendation(
                    priority="LOW",
                    action="Maintain current verified architectural configuration.",
                    reason="All architectural and operational checks passed cleanly.",
                    risk="No active degradation or risk detected.",
                )
            )

        report = ReflectionReport(
            id=report_id,
            subject=subject_id,
            trigger=trigger_event,
            root_causes=root_causes,
            confidence=confidence,
            recommendations=recommendations,
            created_at=datetime.now(UTC),
        )
        return self.repository.save(report)
