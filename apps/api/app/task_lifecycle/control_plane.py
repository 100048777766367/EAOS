"""Bidirectional Task Control Plane (Pause, Resume, Intervene, Abort)."""

from __future__ import annotations

from typing import Any

from apps.api.app.task_lifecycle.models import TaskState, _TaskRecord
from apps.api.app.task_lifecycle.wal_ledger import (
    WalLedgerService,
    wal_ledger_service,
)


class TaskControlPlane:
    """Manages active task suspension, hot directives, and abort commands."""

    def __init__(self, ledger: WalLedgerService | None = None) -> None:
        self._ledger = ledger or wal_ledger_service

    async def check_and_wait(self, record: _TaskRecord) -> bool:
        """Yield to control plane if task was paused or abort was requested."""
        if record.abort_requested:
            return False
        if record.lifecycle_state == TaskState.PAUSED:
            await record.pause_event.wait()
        return not record.abort_requested

    async def pause_task(
        self, record: _TaskRecord, reason: str = "Operator paused execution"
    ) -> dict[str, Any]:
        """Suspend execution and freeze context cursor."""
        record.pause_event.clear()
        prev = record.lifecycle_state.value
        record.lifecycle_state = TaskState.PAUSED
        record.intervention_notes.append(f"PAUSE: {reason}")

        wal = await self._ledger.record_transition(
            task_id=record.task_id,
            event_type="TASK_PAUSE_REQUESTED",
            from_stage=prev,
            to_stage=TaskState.PAUSED.value,
            agent_id=record.target_agent,
            payload_summary=reason,
        )
        return {
            "task_id": record.task_id,
            "status": "PAUSED",
            "reason": reason,
            "wal_seq": wal.sequence,
        }

    async def resume_task(self, record: _TaskRecord) -> dict[str, Any]:
        """Resume execution from paused checkpoint."""
        prev = record.lifecycle_state.value
        record.lifecycle_state = TaskState.EXECUTING
        record.pause_event.set()

        wal = await self._ledger.record_transition(
            task_id=record.task_id,
            event_type="TASK_RESUME_REQUESTED",
            from_stage=prev,
            to_stage=TaskState.EXECUTING.value,
            agent_id=record.target_agent,
            payload_summary="Operator resumed execution",
        )
        return {
            "task_id": record.task_id,
            "status": "EXECUTING",
            "wal_seq": wal.sequence,
        }

    async def intervene_task(
        self, record: _TaskRecord, directive: str
    ) -> dict[str, Any]:
        """Inject an architectural directive into an active task."""
        record.intervention_notes.append(f"DIRECTIVE: {directive}")
        wal = await self._ledger.record_transition(
            task_id=record.task_id,
            event_type="TASK_INTERVENTION_INJECTED",
            from_stage=record.lifecycle_state.value,
            to_stage=record.lifecycle_state.value,
            agent_id=record.target_agent,
            payload_summary=directive,
        )
        return {
            "task_id": record.task_id,
            "status": record.lifecycle_state.value,
            "directive_applied": directive,
            "wal_seq": wal.sequence,
        }

    async def abort_task(
        self, record: _TaskRecord, rollback: bool = True
    ) -> dict[str, Any]:
        """Trigger emergency abort and set termination flags."""
        record.abort_requested = True
        record.pause_event.set()
        prev = record.lifecycle_state.value
        target = (
            TaskState.ROLLING_BACK.value if rollback else TaskState.CANCELLED.value
        )
        record.lifecycle_state = (
            TaskState.ROLLING_BACK if rollback else TaskState.CANCELLED
        )

        wal = await self._ledger.record_transition(
            task_id=record.task_id,
            event_type="TASK_ABORT_TRIGGERED",
            from_stage=prev,
            to_stage=target,
            agent_id=record.target_agent,
            payload_summary=f"Abort triggered (rollback={rollback})",
        )
        return {
            "task_id": record.task_id,
            "status": target,
            "rollback_initiated": rollback,
            "wal_seq": wal.sequence,
        }


task_control_plane = TaskControlPlane()
