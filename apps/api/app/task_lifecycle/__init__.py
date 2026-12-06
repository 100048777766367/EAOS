"""Task Lifecycle Sub-package Facade exposing Pillars 1 through 5."""

from apps.api.app.task_lifecycle.control_plane import (
    TaskControlPlane,
    task_control_plane,
)
from apps.api.app.task_lifecycle.merkle_vault import (
    QuantumMerkleVaultService,
    merkle_vault_service,
)
from apps.api.app.task_lifecycle.models import (
    ControlDirectiveRequest,
    TaskLifecycleEventDTO,
    TaskState,
    TaskStatusDTO,
    WalEventRecord,
)
from apps.api.app.task_lifecycle.recovery_engine import (
    WalRecoveryEngine,
    wal_recovery_engine,
)
from apps.api.app.task_lifecycle.self_healing_engine import (
    AutonomousSweSelfHealingEngine,
    self_healing_engine,
)
from apps.api.app.task_lifecycle.self_healing_models import (
    CycleStatus,
    MerkleProofLeafDTO,
    MerkleProofVaultDTO,
    SelfHealingConvergenceDTO,
    SelfHealingCycleDTO,
)
from apps.api.app.task_lifecycle.service import (
    TaskLifecycleService,
    task_lifecycle_service,
)
from apps.api.app.task_lifecycle.swarm_aggregator import (
    SwarmMapReduceAggregator,
    swarm_aggregator,
)
from apps.api.app.task_lifecycle.swarm_models import (
    AgentSpecialization,
    SwarmDagExecutionDTO,
    SwarmNodeDTO,
    SwarmNodeStatus,
)
from apps.api.app.task_lifecycle.swarm_orchestrator import (
    SwarmDagOrchestrator,
    swarm_orchestrator,
)
from apps.api.app.task_lifecycle.wal_ledger import (
    WalLedgerService,
    wal_ledger_service,
)

__all__ = [
    "AgentSpecialization",
    "AutonomousSweSelfHealingEngine",
    "ControlDirectiveRequest",
    "CycleStatus",
    "MerkleProofLeafDTO",
    "MerkleProofVaultDTO",
    "QuantumMerkleVaultService",
    "SelfHealingConvergenceDTO",
    "SelfHealingCycleDTO",
    "SwarmDagExecutionDTO",
    "SwarmDagOrchestrator",
    "SwarmMapReduceAggregator",
    "SwarmNodeDTO",
    "SwarmNodeStatus",
    "TaskControlPlane",
    "TaskLifecycleEventDTO",
    "TaskLifecycleService",
    "TaskState",
    "TaskStatusDTO",
    "WalEventRecord",
    "WalLedgerService",
    "WalRecoveryEngine",
    "merkle_vault_service",
    "self_healing_engine",
    "swarm_aggregator",
    "swarm_orchestrator",
    "task_control_plane",
    "task_lifecycle_service",
    "wal_ledger_service",
    "wal_recovery_engine",
]
