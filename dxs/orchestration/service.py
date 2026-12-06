from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from dxs.contracts.execution import (
    ExecutionDecision,
    ExecutionOutcome,
    ExecutionRequest,
    VerificationResult,
)
from dxs.contracts.execution import (
    ExecutionStatus as ContractExecutionStatus,
)
from dxs.evidence.ledger import EvidenceLedger
from dxs.evidence.service import EvidenceService
from dxs.policies.service import PolicyService

from .model import ExecutionResult, ExecutionStatus


class OrchestrationService:
    """Governed DXS execution control plane.

    The legacy execute(name, operation) API is preserved.
    New autonomous execution must use execute_request().
    """

    def __init__(
        self,
        *,
        policy_service: PolicyService | None = None,
        evidence_service: EvidenceService | None = None,
        evidence_root: Path | None = None,
    ) -> None:
        self.policy_service = policy_service or PolicyService()
        self.evidence_service = evidence_service or EvidenceService()

        root = evidence_root or Path("runtime/evidence/dxs/execution")
        self.evidence_ledger = EvidenceLedger(root)

        self._lock = RLock()
        self._outcomes: dict[str, ExecutionOutcome] = {}
        self._idempotency: dict[str, str] = {}

    def execute(
        self,
        name: str,
        operation: Callable[[], str],
    ) -> ExecutionResult:
        """Execute a deterministic operation using the legacy API."""
        try:
            message = operation()

            return ExecutionResult(
                name=name,
                status=ExecutionStatus.COMPLETED,
                message=message,
            )
        except Exception as exc:
            return ExecutionResult(
                name=name,
                status=ExecutionStatus.FAILED,
                message=str(exc),
            )

    def execute_request(
        self,
        request: ExecutionRequest,
        operation: Callable[[], str],
        *,
        verify: Callable[[], bool | VerificationResult] | None = None,
        rollback: Callable[[], str] | None = None,
    ) -> ExecutionOutcome:
        """Run a fully governed execution lifecycle."""

        with self._lock:
            existing_id = self._idempotency.get(request.stable_key)

            if existing_id is not None:
                return self._outcomes[existing_id]

            self._idempotency[request.stable_key] = request.execution_id

        started_at = datetime.now(UTC).isoformat()

        decision = self.policy_service.evaluate_execution(request)

        if not decision.allowed:
            outcome = ExecutionOutcome(
                execution_id=request.execution_id,
                status=ContractExecutionStatus.DENIED,
                decision=ExecutionDecision.DENY,
                message=decision.reason,
                metadata={
                    "policy": decision.policy,
                    "risk": decision.risk,
                    "started_at": started_at,
                },
            )

            return self._record_outcome(
                request,
                outcome,
                command="execution-denied",
            )

        approved = ExecutionOutcome(
            execution_id=request.execution_id,
            status=ContractExecutionStatus.APPROVED,
            decision=ExecutionDecision.APPROVE,
            message=decision.reason,
            metadata={
                "policy": decision.policy,
                "risk": decision.risk,
                "started_at": started_at,
            },
        )

        self._record_outcome(
            request,
            approved,
            command="execution-approved",
        )

        try:
            execution_message = operation()

            verification = self._verify(verify)

            if not verification.passed:
                return self._handle_verification_failure(
                    request,
                    verification,
                    rollback,
                )

            outcome = ExecutionOutcome(
                execution_id=request.execution_id,
                status=ContractExecutionStatus.COMPLETED,
                decision=ExecutionDecision.APPROVE,
                message=execution_message,
                verification=verification,
                metadata={
                    "policy": decision.policy,
                    "risk": decision.risk,
                    "started_at": started_at,
                    "completed_at": datetime.now(UTC).isoformat(),
                },
            )

            return self._record_outcome(
                request,
                outcome,
                command="execution-completed",
            )

        except Exception as exc:
            return self._handle_execution_failure(
                request,
                str(exc),
                rollback,
            )

    def _verify(
        self,
        verifier: Callable[[], bool | VerificationResult] | None,
    ) -> VerificationResult:
        if verifier is None:
            return VerificationResult(
                passed=True,
                message="No custom verifier supplied; execution contract verification passed.",
                checks=("execution_completed",),
            )

        result = verifier()

        if isinstance(result, VerificationResult):
            return result

        return VerificationResult(
            passed=bool(result),
            message="Custom verification callback completed.",
            checks=("custom_verifier",),
        )

    def _handle_execution_failure(
        self,
        request: ExecutionRequest,
        message: str,
        rollback: Callable[[], str] | None,
    ) -> ExecutionOutcome:
        if request.rollback_enabled and rollback is not None:
            try:
                rollback_message = rollback()

                outcome = ExecutionOutcome(
                    execution_id=request.execution_id,
                    status=ContractExecutionStatus.ROLLED_BACK,
                    decision=ExecutionDecision.APPROVE,
                    message=f"Execution failed: {message}; rollback completed: {rollback_message}",
                    rollback_status=ContractExecutionStatus.ROLLED_BACK,
                    metadata={
                        "failure": message,
                        "rollback": rollback_message,
                    },
                )

                return self._record_outcome(
                    request,
                    outcome,
                    command="execution-rolled-back",
                )

            except Exception as rollback_exc:
                outcome = ExecutionOutcome(
                    execution_id=request.execution_id,
                    status=ContractExecutionStatus.FAILED,
                    decision=ExecutionDecision.APPROVE,
                    message=(f"Execution failed: {message}; rollback failed: {rollback_exc}"),
                    rollback_status=ContractExecutionStatus.FAILED,
                    metadata={
                        "failure": message,
                        "rollback_failure": str(rollback_exc),
                    },
                )

                return self._record_outcome(
                    request,
                    outcome,
                    command="execution-rollback-failed",
                )

        outcome = ExecutionOutcome(
            execution_id=request.execution_id,
            status=ContractExecutionStatus.FAILED,
            decision=ExecutionDecision.APPROVE,
            message=message,
            metadata={"failure": message},
        )

        return self._record_outcome(
            request,
            outcome,
            command="execution-failed",
        )

    def _handle_verification_failure(
        self,
        request: ExecutionRequest,
        verification: VerificationResult,
        rollback: Callable[[], str] | None,
    ) -> ExecutionOutcome:
        message = verification.message or "Verification failed."

        if request.rollback_enabled and rollback is not None:
            try:
                rollback_message = rollback()

                outcome = ExecutionOutcome(
                    execution_id=request.execution_id,
                    status=ContractExecutionStatus.ROLLED_BACK,
                    decision=ExecutionDecision.APPROVE,
                    message=(f"Verification failed: {message}; rollback completed: {rollback_message}"),
                    verification=verification,
                    rollback_status=ContractExecutionStatus.ROLLED_BACK,
                    metadata={
                        "verification_failure": message,
                        "rollback": rollback_message,
                    },
                )

                return self._record_outcome(
                    request,
                    outcome,
                    command="verification-failed-rolled-back",
                )

            except Exception as exc:
                outcome = ExecutionOutcome(
                    execution_id=request.execution_id,
                    status=ContractExecutionStatus.FAILED,
                    decision=ExecutionDecision.APPROVE,
                    message=(f"Verification failed: {message}; rollback failed: {exc}"),
                    verification=verification,
                    rollback_status=ContractExecutionStatus.FAILED,
                    metadata={
                        "verification_failure": message,
                        "rollback_failure": str(exc),
                    },
                )

                return self._record_outcome(
                    request,
                    outcome,
                    command="verification-rollback-failed",
                )

        outcome = ExecutionOutcome(
            execution_id=request.execution_id,
            status=ContractExecutionStatus.FAILED,
            decision=ExecutionDecision.APPROVE,
            message=message,
            verification=verification,
        )

        return self._record_outcome(
            request,
            outcome,
            command="verification-failed",
        )

    def _record_outcome(
        self,
        request: ExecutionRequest,
        outcome: ExecutionOutcome,
        *,
        command: str,
    ) -> ExecutionOutcome:
        payload: dict[str, Any] = {
            "execution": request.to_dict(),
            "outcome": outcome.to_dict(),
            "timestamp": datetime.now(UTC).isoformat(),
        }

        evidence_path = self.evidence_ledger.record(
            command,
            payload,
        )

        evidence = self.evidence_service.capture(
            key=f"execution:{request.execution_id}",
            value=outcome.status.value,
            source=str(evidence_path),
        )
        verified_evidence = self.evidence_service.verify(evidence)

        final = ExecutionOutcome(
            execution_id=outcome.execution_id,
            status=outcome.status,
            decision=outcome.decision,
            message=outcome.message,
            evidence_path=str(evidence_path),
            evidence_hash=verified_evidence.value,
            verification=outcome.verification,
            rollback_status=outcome.rollback_status,
            metadata=outcome.metadata,
        )

        with self._lock:
            self._outcomes[request.execution_id] = final

        return final

    def get_outcome(
        self,
        execution_id: str,
    ) -> ExecutionOutcome | None:
        with self._lock:
            return self._outcomes.get(execution_id)

    def list_outcomes(self) -> tuple[ExecutionOutcome, ...]:
        with self._lock:
            return tuple(self._outcomes.values())

    @staticmethod
    def new_execution_id() -> str:
        return f"exec-{uuid4().hex}"


__all__ = ["OrchestrationService"]
