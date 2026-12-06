from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class ExecutionStatus(StrEnum):
    PENDING = "pending"
    POLICY_REVIEW = "policy_review"
    APPROVED = "approved"
    DENIED = "denied"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"


class ExecutionDecision(StrEnum):
    APPROVE = "approve"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    """Immutable request for a governed DXS execution."""

    execution_id: str
    intent: str
    actor: str
    target: str
    capability: str
    action: str
    risk: str = "medium"
    policy: str = "dxs.execution"
    idempotency_key: str | None = None
    context: dict[str, Any] = field(default_factory=dict)
    rollback_enabled: bool = True

    def __post_init__(self) -> None:
        for name in (
            "execution_id",
            "intent",
            "actor",
            "target",
            "capability",
            "action",
        ):
            value = getattr(self, name)
            if not value or not value.strip():
                raise ValueError(f"{name} must not be empty.")

    @property
    def stable_key(self) -> str:
        return self.idempotency_key or self.execution_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ExecutionDecisionResult:
    decision: ExecutionDecision
    reason: str
    policy: str
    risk: str

    @property
    def allowed(self) -> bool:
        return self.decision is ExecutionDecision.APPROVE

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class VerificationResult:
    passed: bool
    message: str = ""
    checks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ExecutionOutcome:
    execution_id: str
    status: ExecutionStatus
    decision: ExecutionDecision
    message: str = ""
    evidence_path: str | None = None
    evidence_hash: str | None = None
    verification: VerificationResult | None = None
    rollback_status: ExecutionStatus | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def success(self) -> bool:
        return self.status is ExecutionStatus.COMPLETED and self.verification is not None and self.verification.passed

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["success"] = self.success
        return payload


__all__ = [
    "ExecutionDecision",
    "ExecutionDecisionResult",
    "ExecutionOutcome",
    "ExecutionRequest",
    "ExecutionStatus",
    "VerificationResult",
]
