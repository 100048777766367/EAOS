"""Domain contracts for Autonomous SWE Self-Healing and Quantum Merkle Vault."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CycleStatus(StrEnum):
    PENDING = "PENDING"
    ANALYZING = "ANALYZING"
    PATCHING = "PATCHING"
    VERIFYING = "VERIFYING"
    PASSED = "PASSED"
    FAILED = "FAILED"


class SelfHealingCycleDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    cycle: int
    status: CycleStatus
    stage_name_vi: str
    stageNameVi: str | None = None
    stage_name_en: str
    stageNameEn: str | None = None
    failed_target: str
    failedTarget: str | None = None
    error_trace: str
    errorTrace: str | None = None
    ast_context_snippet: str | None = None
    astContextSnippet: str | None = None
    root_cause_vi: str
    rootCauseVi: str | None = None
    root_cause_en: str
    rootCauseEn: str | None = None
    suggested_patch_diff: str
    suggestedPatchDiff: str | None = None
    affected_file: str
    affectedFile: str | None = None
    applied_patch_at: datetime | None = None
    appliedPatchAt: datetime | None = None
    verification_passed: bool = False
    verificationPassed: bool = False
    unit_tests_outcome: dict[str, int] = Field(
        default_factory=lambda: {"passed": 0, "failed": 0, "total": 0}
    )
    unitTestsOutcome: dict[str, int] = Field(
        default_factory=lambda: {"passed": 0, "failed": 0, "total": 0}
    )
    prevented_regressions: list[str] = Field(default_factory=list)
    preventedRegressions: list[str] = Field(default_factory=list)


class SelfHealingConvergenceDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    task_id: str
    taskId: str | None = None
    active_cycle: int = 1
    activeCycle: int = 1
    max_cycles: int = 3
    maxCycles: int = 3
    is_converged: bool = False
    isConverged: bool = False
    convergence_status: str = "CONVERGING"
    convergenceStatus: str = "CONVERGING"
    cycles: list[SelfHealingCycleDTO] = Field(default_factory=list)
    patches: list[dict[str, Any]] = Field(default_factory=list)
    total_patches_applied: int = 0
    totalPatchesApplied: int = 0
    final_sha256_checksum: str = ""
    finalSha256Checksum: str = ""
    repaired_at: datetime | None = None
    repairedAt: datetime | None = None
    rollback_performed: bool = False
    rollbackPerformed: bool = False


class MerkleProofLeafDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    leaf_id: str
    leafId: str | None = None
    leaf_type: str
    leafType: str | None = None
    label_vi: str
    labelVi: str | None = None
    label_en: str
    labelEn: str | None = None
    raw_payload_summary: str
    rawPayloadSummary: str | None = None
    sha3_256_hash: str
    sha3256Hash: str | None = None
    verified: bool = True


class MerkleProofVaultDTO(BaseModel):
    """Authoritative Merkle Vault supporting both camelCase and snake_case."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    taskId: str | None = None
    merkle_root_hash: str
    merkleRootHash: str | None = None
    sha3_digest: str
    sha3Digest: str | None = None
    sealed_at: datetime
    sealedAt: datetime | None = None
    tree_depth: int = 3
    treeDepth: int = 3
    leaf_nodes: list[MerkleProofLeafDTO] = Field(default_factory=list)
    leafNodes: list[MerkleProofLeafDTO] = Field(default_factory=list)
    leaves: list[MerkleProofLeafDTO] = Field(default_factory=list)
    authority_signoff: dict[str, Any] = Field(default_factory=dict)
    authoritySignoff: dict[str, Any] = Field(default_factory=dict)
    zero_cors_bridge: dict[str, Any] = Field(default_factory=dict)
    zeroCorsBridge: dict[str, Any] = Field(default_factory=dict)
    canonical_52_layer_audit: dict[str, Any] = Field(default_factory=dict)
    canonical52LayerAudit: dict[str, Any] = Field(default_factory=dict)
