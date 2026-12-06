from __future__ import annotations

from dataclasses import dataclass

from dxs.contracts.execution import ExecutionDecision
from dxs.policies.model import Policy


@dataclass(frozen=True, slots=True)
class PolicyEvaluation:
    decision: ExecutionDecision
    policy: str
    reason: str
    risk: str = "normal"

    @property
    def approved(self) -> bool:
        return self.decision is ExecutionDecision.APPROVE

    @property
    def allowed(self) -> bool:
        return self.approved


class PolicyService:
    """Application-facing policy registry and execution gate."""

    def __init__(self) -> None:
        self._policies: dict[str, Policy] = {}

    def register(self, policy: Policy) -> None:
        self._policies[policy.name] = policy

    def get(self, name: str) -> Policy | None:
        return self._policies.get(name)

    def list(self) -> list[Policy]:
        return list(self._policies.values())

    def evaluate_execution(self, request: object) -> PolicyEvaluation:
        policy_name = getattr(request, "policy", None)

        if policy_name is None:
            policy_name = getattr(request, "policy_name", None)

        if policy_name is None:
            policy_name = "default"

        policy_name = str(policy_name)

        risk = str(getattr(request, "risk", "normal")).lower()

        capability = str(getattr(request, "capability", "")).strip()

        # --------------------------------------------------------------
        # Explicit deny policies are terminal.
        # --------------------------------------------------------------

        lowered = policy_name.lower()

        if (
            lowered.startswith("deny")
            or lowered.endswith(".deny")
            or lowered
            in {
                "deny.all",
                "deny.execution",
                "dxs.deny",
                "dxs.execution.deny",
            }
        ):
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=f"Execution explicitly denied by policy: {policy_name}",
                risk=risk,
            )

        # --------------------------------------------------------------
        # Resolve registered policy.
        # --------------------------------------------------------------

        policy = self._policies.get(policy_name)

        # Built-in governed execution policy.
        #
        # IMPORTANT:
        # The built-in policy is intentionally restrictive. It is not a
        # wildcard "allow everything" policy.
        #
        # I3 self-healing and I4 governed repair use explicit capabilities
        # that are allowed here.
        # --------------------------------------------------------------

        if policy is None and policy_name == "dxs.execution":
            policy = Policy(
                name="dxs.execution",
                enabled=True,
                description="Built-in governed DXS execution policy",
                allowed_capabilities=(
                    "engineering.repair",
                    "engineering.mutation",
                    "self_healing",
                ),
                denied_capabilities=(
                    "forbidden",
                    "dangerous",
                    "admin",
                    "system",
                ),
                allowed_risks=("low", "medium"),
                max_risk="medium",
            )

        if policy is None:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=f"Unknown policy: {policy_name}",
                risk=risk,
            )

        # --------------------------------------------------------------
        # Policy enabled gate.
        # --------------------------------------------------------------

        if not policy.enabled:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=f"Policy disabled: {policy_name}",
                risk=risk,
            )

        # --------------------------------------------------------------
        # Capability deny gate.
        #
        # Explicit deny always wins.
        # --------------------------------------------------------------

        denied_capabilities = {str(item).strip() for item in policy.denied_capabilities if str(item).strip()}

        if capability and capability in denied_capabilities:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=(f"Capability explicitly denied by policy: {capability}"),
                risk=risk,
            )

        # --------------------------------------------------------------
        # Capability allow-list gate.
        #
        # An explicit allow-list means unknown capabilities are denied.
        # An empty allow-list retains compatibility for policies that do
        # not define capability restrictions.
        # --------------------------------------------------------------

        allowed_capabilities = {str(item).strip() for item in policy.allowed_capabilities if str(item).strip()}

        if allowed_capabilities and capability not in allowed_capabilities:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=(f"Capability not allowed by policy: {capability or '<empty>'}"),
                risk=risk,
            )

        # --------------------------------------------------------------
        # Risk gate.
        # --------------------------------------------------------------

        allowed_risks = {str(item).strip().lower() for item in policy.allowed_risks if str(item).strip()}

        if allowed_risks and risk not in allowed_risks:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=(f"Risk level not allowed by policy: {risk}"),
                risk=risk,
            )

        # Keep the existing hard ceiling semantics.
        if risk in {"high", "critical"}:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=f"Execution denied for risk level: {risk}",
                risk=risk,
            )

        # --------------------------------------------------------------
        # max_risk gate.
        # --------------------------------------------------------------

        risk_order = {
            "low": 0,
            "medium": 1,
            "high": 2,
            "critical": 3,
        }

        max_risk = str(policy.max_risk).strip().lower()

        if risk in risk_order and max_risk in risk_order and risk_order[risk] > risk_order[max_risk]:
            return PolicyEvaluation(
                decision=ExecutionDecision.DENY,
                policy=policy_name,
                reason=(f"Risk level {risk} exceeds policy maximum {max_risk}"),
                risk=risk,
            )

        return PolicyEvaluation(
            decision=ExecutionDecision.APPROVE,
            policy=policy_name,
            reason="Execution approved by policy gate",
            risk=risk,
        )


__all__ = [
    "PolicyEvaluation",
    "PolicyService",
]
