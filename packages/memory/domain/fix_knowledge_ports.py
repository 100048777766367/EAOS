"""Ports for EAOS Fix Memory, Failure Memory, Lessons, and Event Ledger."""

from __future__ import annotations

from typing import Protocol

from packages.memory.domain.fix_knowledge import (
    FailureRecord,
    FixHistoryQuery,
    FixLifecycleEvent,
    FixRecord,
    LessonRecord,
    RootCauseRecord,
    ScoredFixMatch,
)


class FixKnowledgeRepositoryPort(Protocol):
    """Persistence and retrieval port for the EAOS Fix Knowledge control plane."""

    def next_id(self, prefix: str) -> str:
        """Allocate a monotonic date-stamped ID (e.g. FIX-20261127-00001)."""
        ...

    def save_failure(self, record: FailureRecord) -> FailureRecord:
        """Persist an append-only failure record."""
        ...

    def save_root_cause(self, record: RootCauseRecord) -> RootCauseRecord:
        """Persist an append-only root cause record."""
        ...

    def save_fix(self, record: FixRecord) -> FixRecord:
        """Persist an append-only fix attempt record (failed or succeeded)."""
        ...

    def save_lesson(self, record: LessonRecord) -> LessonRecord:
        """Persist an append-only lesson record."""
        ...

    def append_event(self, event: FixLifecycleEvent) -> FixLifecycleEvent:
        """Persist an append-only hash-chained lifecycle event."""
        ...

    def list_failures(self) -> list[FailureRecord]:
        """Return all persisted failure records."""
        ...

    def list_root_causes(self) -> list[RootCauseRecord]:
        """Return all persisted root cause records."""
        ...

    def list_fixes(self) -> list[FixRecord]:
        """Return all persisted fix records."""
        ...

    def list_lessons(self) -> list[LessonRecord]:
        """Return all persisted lesson records."""
        ...

    def list_events(self, task_id: str | None = None) -> list[FixLifecycleEvent]:
        """Return append-only lifecycle events, optionally filtered by task_id."""
        ...

    def search_fixes(self, query: FixHistoryQuery) -> list[ScoredFixMatch]:
        """Retrieve relevant fix records ranked by multi-dimensional similarity."""
        ...
