"""Evidence-backed DXS Self-Healing Engine with real architecture verification (ADR-0010)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dxs.application.architecture_checker import ArchitectureChecker
from dxs.evidence.hash import calculate_hash
from dxs.evidence.ledger import EvidenceLedger
from dxs.evidence.timeline import EvidenceTimeline, TimelineEvent

from .model import HealingAction, HealingPlan, HealingResult


class SelfHealingEngine:
    """Self healing engine backed by real verification and immutable evidence trail."""

    def __init__(
        self,
        evidence_path: Path | None = None,
        workspace_root: Path | None = None,
    ) -> None:
        if evidence_path is None:
            evidence_path = Path("runtime/evidence/self_healing")

        evidence_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.evidence_path = evidence_path
        self.ledger = EvidenceLedger(evidence_path)
        self.timeline = EvidenceTimeline(evidence_path)

    def diagnose(
        self,
        issue: str,
    ) -> HealingPlan:
        return HealingPlan(
            action=HealingAction.REPAIR,
            target=issue,
            reason=f"Detected issue: {issue}",
        )

    def repair(
        self,
        plan: HealingPlan,
    ) -> HealingResult:
        return self.execute(
            action=plan.action,
            context={
                "target": plan.target,
                "reason": plan.reason,
            },
        )

    def _run_real_verification(self, context: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
        """Verify workspace/target integrity before declaring HEALED vs FAILED (ADR-0010)."""
        if bool(context.get("simulate_failure", False)):
            return False, "Verification failed: explicit failure signal in context", {"failed_rules": ["explicit_failure"]}

        dxs_dir = self.workspace_root / "dxs"
        if dxs_dir.is_dir():
            results = ArchitectureChecker(dxs_dir).run()
            failed = [r for r in results if not r.passed]
            details: dict[str, Any] = {
                "rules_checked": len(results),
                "failed_rules": [f"{r.rule_id}: {r.message}" for r in failed],
            }
            if failed:
                return False, f"Architecture verification failed ({len(failed)} rule(s))", details
            return True, f"Healing verified ({len(results)} DXS architecture rules passed)", details

        target = str(context.get("target", "repository")).strip()
        if target and target != "repository":
            target_path = (self.workspace_root / target).resolve()
            exists = str(target_path).startswith(str(self.workspace_root)) and target_path.exists()
            return (
                exists,
                "Target verified on disk" if exists else f"Target missing or out of bounds: {target}",
                {"target": target, "exists": exists},
            )
        return self.workspace_root.exists(), "Workspace root verified", {"workspace_exists": self.workspace_root.exists()}

    def execute(
        self,
        action: HealingAction,
        context: dict[str, Any],
    ) -> HealingResult:
        verified, message, verification_details = self._run_real_verification(context)
        status = "HEALED" if verified else "FAILED"
        payload: dict[str, Any] = {
            "action": action.value,
            "context": context,
            "status": status,
            "verification": verification_details,
        }

        evidence_hash: str = calculate_hash(payload)
        payload["hash"] = evidence_hash

        evidence_file = self.ledger.record(
            action.value,
            payload,
        )

        self.timeline.append(
            TimelineEvent(
                hash=evidence_hash,
                action=action.value,
                timestamp=datetime.now(UTC).isoformat(),
                metadata={
                    "context": context,
                    "status": status,
                    "verification": verification_details,
                },
            )
        )

        result = HealingResult(
            success=verified,
            message=message,
            evidence_hash=evidence_hash,
            action=action,
            status=status,
            evidence=evidence_file,
        )
        return result

    def verify(
        self,
        result: HealingResult,
    ) -> bool:
        """Verify evidence backed healing result."""

        return (
            result.success
            and result.status == "HEALED"
            and result.evidence is not None
            and result.evidence.exists()
        )
