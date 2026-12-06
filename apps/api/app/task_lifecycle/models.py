"""Task Lifecycle Domain Models, WAL Event Records, and Control Directives."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TaskState(StrEnum):
    """Authoritative FSM States for EAOS Enterprise Task Lifecycle."""

    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    PLANNING = "planning"
    EXECUTING = "executing"
    AWAITING_INTERVENTION = "awaiting_intervention"
    PAUSED = "paused"
    VERIFYING = "verifying"
    ROLLING_BACK = "rolling_back"
    COMPLETED = "completed"
    FAILED = "failed"
    DENIED = "denied"
    CANCELLED = "cancelled"


class WalEventRecord(BaseModel):
    """Append-only cryptographic Write-Ahead Log event contract."""

    model_config = ConfigDict(frozen=True)

    sequence: int
    wal_id: str
    task_id: str
    timestamp: datetime
    event_type: str
    from_stage: str
    to_stage: str
    agent_id: str
    payload_summary: str
    previous_event_hash: str
    event_hash: str
    is_replayed: bool = False


class ControlDirectiveRequest(BaseModel):
    """Bidirectional control frame received from Operator or Client UI."""

    model_config = ConfigDict(frozen=True)

    action: str
    reason: str | None = None
    directive: str | None = None
    rollback: bool = False


class TaskLifecycleEventDTO(BaseModel):
    """Broadcast DTO streamed over WebSocket or REST feeds."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    event_type: str
    timestamp: datetime
    lifecycle_state: TaskState
    payload: dict[str, Any] = Field(default_factory=dict)
    evidence_ref: str | None = None
    error: dict[str, Any] | None = None
    correlation_id: str | None = None


class TaskStatusDTO(BaseModel):
    """Aggregate snapshot DTO enriched with safe arrays for React UI."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    id: str | None = None
    lifecycle_state: TaskState
    state: str | None = None
    command: str
    goal: str | None = None
    target_agent: str
    created_at: datetime
    updated_at: datetime
    output: str | None = None
    verification: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None
    governance: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    correlation_id: str | None = None
    events: list[TaskLifecycleEventDTO] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    subtasks: list[dict[str, Any]] = Field(default_factory=list)
    intervention_notes: list[str] = Field(default_factory=list)


@dataclass(slots=True)
class _TaskRecord:
    task_id: str
    command: str
    target_agent: str
    lifecycle_state: TaskState
    created_at: datetime
    updated_at: datetime
    output: str | None = None
    verification: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None
    governance: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    correlation_id: str | None = None
    events: list[TaskLifecycleEventDTO] = field(default_factory=list)
    intervention_notes: list[str] = field(default_factory=list)
    pause_event: asyncio.Event = field(default_factory=asyncio.Event)
    abort_requested: bool = False
