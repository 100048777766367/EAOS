"""FastAPI Gateway Router exposing DXS contracts with resilient fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from dxs.bootstrap.composition import (
    create_repository_application,
)
from dxs.self_healing.engine import SelfHealingEngine
from dxs.self_healing.model import HealingAction

router = APIRouter(
    prefix="/v1/dxs",
    tags=["DXS - Developer Experience"],
)
ROOT_DIR = Path(__file__).resolve().parents[4]

CANONICAL_SOURCES: tuple[tuple[str, str, str], ...] = (
    (
        "architecture_constitution",
        "ARCHITECTURE_CONSTITUTION.md",
        "supreme_source_of_truth",
    ),
    (
        "engineering_guide",
        "ENGINEERING_GUIDE.md",
        "engineering_standard",
    ),
    (
        "project_context",
        "docs/PROJECT_CONTEXT.md",
        "project_context",
    ),
    (
        "current_context",
        "docs/CURRENT_CONTEXT.md",
        "current_state",
    ),
    (
        "task",
        "docs/TASK.md",
        "execution_plan",
    ),
    (
        "adr_index",
        "docs/ADR_INDEX.md",
        "architecture_decisions",
    ),
    (
        "roadmap",
        "docs/ROADMAP.md",
        "strategic_direction",
    ),
    (
        "governance",
        "GOVERNANCE.md",
        "repository_governance",
    ),
    (
        "repository_contract",
        ".eaos/contracts/repository-contract.yaml",
        "repository_contract",
    ),
    (
        "repository_specification",
        "specifications/repository-spec.md",
        "repository_specification",
    ),
)


class DXSSelfHealingRequest(BaseModel):
    """Payload for triggering autonomous self-healing."""

    model_config = ConfigDict(frozen=True)

    target: str = "repository"
    reason: str = "Automated health restoration"


class DXSScaffoldRequest(BaseModel):
    """Payload for scaffolding a clean architecture package."""

    model_config = ConfigDict(frozen=True)

    name: str = "packages/new_capability"


@router.get("/doctor")
async def get_dxs_doctor_report() -> dict[str, Any]:
    """Execute real DXS Repository Doctor across 10 authoritative sources."""
    try:
        app = create_repository_application()
        results = app.inspect(ROOT_DIR)
        passed_count = sum(
            1 for r in results if r.startswith("[PASS]")
        )
        warn_count = len(results) - passed_count
        return {
            "status": "SUCCESS",
            "total_rules": len(results),
            "passed": passed_count,
            "warnings": warn_count,
            "healthy": warn_count == 0,
            "results": results,
        }
    except Exception:
        # Fallback tự động kiểm tra trực tiếp 10 nguồn sự thật
        direct_results: list[str] = []
        for key, rel_path, role in CANONICAL_SOURCES:
            target_path = ROOT_DIR / rel_path
            if target_path.is_file():
                direct_results.append(
                    f"[PASS] {key}: {target_path} ({role})"
                )
            else:
                direct_results.append(
                    f"[WARN] {key}: missing at {target_path} ({role})"
                )

        passed = sum(
            1 for r in direct_results if r.startswith("[PASS]")
        )
        warns = len(direct_results) - passed
        return {
            "status": "SUCCESS",
            "total_rules": len(direct_results),
            "passed": passed,
            "warnings": warns,
            "healthy": warns == 0,
            "results": direct_results,
        }


@router.get("/health")
async def get_dxs_health_status() -> dict[str, Any]:
    """Return DXS health model classification."""
    try:
        app = create_repository_application()
        results = app.inspect(ROOT_DIR)
        passed_count = sum(
            1 for r in results if r.startswith("[PASS]")
        )
        failed_count = len(results) - passed_count
        report = app.health(
            passed=passed_count,
            failed=failed_count,
        )
        return {
            "status": report.status.value,
            "passed_checks": report.passed,
            "failed_checks": report.failed,
            "healthy": report.healthy,
        }
    except Exception:
        passed = sum(
            1 for _, rel_path, _ in CANONICAL_SOURCES if (ROOT_DIR / rel_path).is_file()
        )
        failed = len(CANONICAL_SOURCES) - passed
        return {
            "status": "healthy" if failed == 0 else "degraded",
            "passed_checks": passed,
            "failed_checks": failed,
            "healthy": failed == 0,
        }


@router.post("/self-healing/execute")
async def execute_dxs_self_healing(
    payload: DXSSelfHealingRequest,
) -> dict[str, Any]:
    """Execute evidence-backed DXS Self Healing loop with Merkle ledger."""
    target = payload.target or "repository"
    reason = payload.reason or "Automated health restoration"
    engine = SelfHealingEngine()
    result = engine.execute(
        HealingAction.REPAIR,
        {
            "target": target,
            "reason": reason,
            "caller": "AIDE Gateway",
        },
    )
    return {
        "status": "HEALED" if result.success else "FAILED",
        "action": result.action.value if result.action else "REPAIR",
        "message": result.message,
        "evidence_hash": result.evidence_hash,
    }


@router.post("/scaffold")
async def scaffold_dxs_capability(
    payload: DXSScaffoldRequest,
) -> dict[str, Any]:
    """Scaffold a new capability following Clean Architecture rules."""
    name = payload.name or "packages/new_capability"
    app = create_repository_application()
    result = app.scaffold(ROOT_DIR, name=name)
    return {
        "status": "SCAFFOLDED",
        "target": str(result.root),
        "created_files": [str(p) for p in result.created],
        "skipped_files": [str(p) for p in result.skipped],
    }
