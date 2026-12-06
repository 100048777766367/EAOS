"""Domain contracts for Swarm DAG Nodes, Dependencies, and Map-Reduce."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AgentSpecialization(StrEnum):
    """Governed specialized agents in hierarchical swarm."""

    ARCHITECT_LEAD = "ARCHITECT_LEAD"
    CODER_DOMAIN = "CODER_DOMAIN"
    CODER_ADAPTER = "CODER_ADAPTER"
    TEST_VERIFIER = "TEST_VERIFIER"
    SECURITY_AUDITOR = "SECURITY_AUDITOR"
    MAP_REDUCE_SYNTHESIZER = "MAP_REDUCE_SYNTHESIZER"


class SwarmNodeStatus(StrEnum):
    """Lifecycle status of a Swarm DAG node."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class SwarmNodeDTO(BaseModel):
    """Discrete unit of work executed by a specialized agent in the DAG."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    name: str
    agent: AgentSpecialization
    layer_boundary: str
    dependencies: list[str] = Field(default_factory=list)
    status: SwarmNodeStatus = SwarmNodeStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    output_summary: str | None = None
    artifacts: list[str] = Field(default_factory=list)
    error: str | None = None


class SwarmDagExecutionDTO(BaseModel):
    """Directed Acyclic Graph topology and execution state for React UI."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    goal: str
    nodes: list[SwarmNodeDTO] = Field(default_factory=list)
    steps: list[SwarmNodeDTO] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    total_nodes: int = 0
    completed_nodes: int = 0
    is_converged: bool = False
    map_reduce_summary: str | None = None
    synthesized_at: datetime | None = None
