"""Crash Recovery and FSM State Replay Engine from WAL Ledger."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from apps.api.app.task_lifecycle.models import TaskState, _TaskRecord
from apps.api.app.task_lifecycle.wal_ledger import (
    WalLedgerService,
    wal_ledger_service,
)

TERMINAL_STATES: Final[set[str]] = {
    TaskState.COMPLETED.value,
    TaskState.FAILED.value,
    TaskState.DENIED.value,
    TaskState.CANCELLED.value,
}


class WalRecoveryEngine:
    """Recovers in-flight tasks from immutable WAL to guarantee zero data loss."""

    def __init__(self, ledger: WalLedgerService | None = None) -> None:
        self._ledger = ledger or wal_ledger_service

    def recover_uncompleted_tasks(self) -> dict[str, _TaskRecord]:
        """Replay WAL records and restore in-flight tasks into PAUSED state."""
        records = self._ledger.read_all_records()
        tasks_map: dict[str, _TaskRecord] = {}

        for rec in records:
            task_id = rec.task_id
            try:
                target_state = TaskState(rec.to_stage.lower())
            except ValueError:
                continue

            if task_id not in tasks_map:
                tasks_map[task_id] = _TaskRecord(
                    task_id=task_id,
                    command=rec.payload_summary,
                    target_agent=rec.agent_id,
                    lifecycle_state=target_state,
                    created_at=rec.timestamp,
                    updated_at=rec.timestamp,
                    correlation_id=task_id,
                )
            else:
                record = tasks_map[task_id]
                record.lifecycle_state = target_state
                record.updated_at = rec.timestamp

        recovered: dict[str, _TaskRecord] = {}
        for tid, trec in tasks_map.items():
            if trec.lifecycle_state.value not in TERMINAL_STATES:
                trec.lifecycle_state = TaskState.PAUSED
                trec.updated_at = datetime.now(UTC)
                trec.intervention_notes.append(
                    "Recovered from WAL after process restart into safe PAUSED"
                )
                recovered[tid] = trec

        return recovered


wal_recovery_engine = WalRecoveryEngine()
