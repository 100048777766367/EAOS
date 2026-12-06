"""EAOS Fix Memory & Continuous Repair Knowledge Domain Contracts.

Separates ERROR, FAILURE, ROOT CAUSE, FIX, STRATEGY, RESULT, EVIDENCE, and LESSON
as distinct immutable domain models. Memory is strictly advisory candidate knowledge;
Constitution, Governance, and current Verification always retain supreme authority.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChangeStrategy(StrEnum):
    """Constitutional repair/change strategies (EAOS_CONSTITUTION Article IV)."""

    PATCH = "PATCH"
    REFACTOR = "REFACTOR"
    REWRITE = "REWRITE"
    RECOVER = "RECOVER"
    ESCALATE = "ESCALATE"


class FixOutcome(StrEnum):
    """Observed verification/execution outcome of a fix attempt."""

    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"
    DENIED = "DENIED"
    ESCALATED = "ESCALATED"


class LessonCategory(StrEnum):
    """Classification of a reusable lesson for governed self-evolution."""

    IMPLEMENTATION = "implementation"
    PROCESS = "process"
    SKILL = "skill"
    CONTRACT = "contract"
    ARCHITECTURE = "architecture"
    GOVERNANCE = "governance"


class LifecycleEventType(StrEnum):
    """Canonical append-only repair & task lifecycle events."""

    TASK_STARTED = "TASK_STARTED"
    FAILURE_DETECTED = "FAILURE_DETECTED"
    ROOT_CAUSE_IDENTIFIED = "ROOT_CAUSE_IDENTIFIED"
    STRATEGY_SELECTED = "STRATEGY_SELECTED"
    FIX_STARTED = "FIX_STARTED"
    FIX_FAILED = "FIX_FAILED"
    FIX_SUCCEEDED = "FIX_SUCCEEDED"
    VERIFICATION_STARTED = "VERIFICATION_STARTED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    VERIFICATION_PASSED = "VERIFICATION_PASSED"
    CHECKPOINT_CREATED = "CHECKPOINT_CREATED"
    ROLLBACK_STARTED = "ROLLBACK_STARTED"
    ROLLBACK_COMPLETED = "ROLLBACK_COMPLETED"
    LESSON_CREATED = "LESSON_CREATED"
    TASK_COMPLETED = "TASK_COMPLETED"


class RetrievalTrigger(StrEnum):
    """Explicit conditions authorizing on-demand memory/history activation."""

    SIMILAR_FAILURE_SUSPECTED = "similar_failure_suspected"
    REPEAT_FAILURE = "repeat_failure"
    HIGH_RISK_CHANGE = "high_risk_change"
    REWRITE = "rewrite"
    RECOVERY = "recovery"
    UNKNOWN_ROOT_CAUSE = "unknown_root_cause"
    PREVIOUSLY_FAILED_COMPONENT = "previously_failed_component"
    ARCHITECTURE_DECISION = "architecture_decision"
    SECURITY_INCIDENT = "security_incident"
    RUNTIME_REGRESSION = "runtime_regression"
    VERIFICATION_FAILED = "verification_failed"


class ErrorSignal(BaseModel):
    """Raw diagnostic/exception signal observed before root-cause analysis."""

    model_config = ConfigDict(frozen=True)

    error_type: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    error_signature: str = Field(default="")
    file_path: str | None = None
    line_number: int | None = None
    runtime_endpoint: str | None = None


class FailureRecord(BaseModel):
    """Structured FAILURE entity linked to a task and error signal."""

    model_config = ConfigDict(frozen=True)

    failure_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    component: str = Field(..., min_length=1)
    failure_type: str = Field(..., min_length=1)
    error_signal: ErrorSignal
    symptoms: list[str] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    architecture_boundary: str = Field(default="")
    runtime_endpoint: str | None = None
    technology: str = Field(default="python")
    evidence_ids: list[str] = Field(default_factory=list)


class RootCauseRecord(BaseModel):
    """Structured ROOT CAUSE entity linked to a FailureRecord."""

    model_config = ConfigDict(frozen=True)

    root_cause_id: str = Field(..., min_length=1)
    failure_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    category: str = Field(..., min_length=1)
    summary: str = Field(..., min_length=1)
    component: str = Field(default="")
    evidence_ids: list[str] = Field(default_factory=list)
    diagnosed_by_agent: str = Field(default="DIAGNOSER")
    model_id: str = Field(default="unknown")
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)


class AgentAttribution(BaseModel):
    """Tracks which agents participated across diagnosis, planning, execution, verification."""

    model_config = ConfigDict(frozen=True)

    diagnosed_by: str = Field(default="DIAGNOSER")
    planned_by: str = Field(default="PLANNER")
    executed_by: str = Field(default="ENGINEER")
    verified_by: str = Field(default="VERIFIER")


class ModelDecisionRecord(BaseModel):
    """Records LLM model decision -> outcome lineage for empirical evaluation."""

    model_config = ConfigDict(frozen=True)

    model_id: str = Field(default="unknown")
    model_version: str = Field(default="unspecified")
    task_id: str = Field(..., min_length=1)
    agent_id: str = Field(default="ENGINEER")
    proposed_strategy: ChangeStrategy = ChangeStrategy.PATCH
    tools_used: list[str] = Field(default_factory=list)
    decision_outcome: FixOutcome = FixOutcome.FAILED


class FixRecord(BaseModel):
    """Authoritative Fix Attempt record (stores BOTH failed and successful fixes)."""

    model_config = ConfigDict(frozen=True)

    fix_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    failure_id: str = Field(..., min_length=1)
    root_cause_id: str = Field(..., min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    problem: str = Field(..., min_length=1)
    symptoms: list[str] = Field(default_factory=list)

    affected_components: list[str] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    architecture_boundary: str = Field(default="")
    runtime_endpoint: str | None = None
    technology: str = Field(default="python")
    error_signature: str = Field(default="")
    failure_type: str = Field(default="")
    root_cause_summary: str = Field(default="")

    strategy: ChangeStrategy
    why_this_strategy: str = Field(default="")
    previous_attempts: list[str] = Field(default_factory=list)
    failed_strategies: list[ChangeStrategy] = Field(default_factory=list)
    successful_strategy: ChangeStrategy | None = None

    changes_made: list[str] = Field(default_factory=list)
    contracts_affected: list[str] = Field(default_factory=list)
    architecture_impact: str = Field(default="none")
    security_impact: str = Field(default="none")

    verification_results: dict[str, Any] = Field(default_factory=dict)
    runtime_results: dict[str, Any] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    checkpoint_id: str | None = None
    git_commit: str | None = None

    agent_id: str = Field(default="ENGINEER")
    agent_attribution: AgentAttribution = Field(default_factory=AgentAttribution)
    model_id: str = Field(default="unknown")
    model_version: str = Field(default="unspecified")
    model_decision: ModelDecisionRecord | None = None

    result: FixOutcome

    # Structured "how it was fixed" & anti-repetition knowledge
    what_failed_before: list[str] = Field(default_factory=list)
    what_worked: str = Field(default="")
    what_must_not_be_repeated: list[str] = Field(default_factory=list)
    what_should_be_tried_next: str = Field(default="")

    lesson: str = Field(default="")
    future_guidance: str = Field(default="")


class LessonRecord(BaseModel):
    """Reusable lesson distilled from repair outcomes, bounded by governance rules."""

    model_config = ConfigDict(frozen=True)

    lesson_id: str = Field(..., min_length=1)
    fix_id: str = Field(..., min_length=1)
    failure_id: str = Field(..., min_length=1)
    root_cause_id: str = Field(..., min_length=1)
    task_id: str = Field(..., min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    category: LessonCategory = LessonCategory.IMPLEMENTATION
    component: str = Field(default="")
    summary: str = Field(..., min_length=1)
    what_must_not_be_repeated: list[str] = Field(default_factory=list)
    future_guidance: str = Field(default="")
    evidence_ids: list[str] = Field(default_factory=list)
    requires_adr: bool = False
    requires_human_approval: bool = False


class FixLifecycleEvent(BaseModel):
    """Hash-chained append-only lifecycle event in `.eaos/events/`."""

    model_config = ConfigDict(frozen=True)

    event_id: str
    sequence: int
    event_type: LifecycleEventType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    task_id: str
    failure_id: str | None = None
    root_cause_id: str | None = None
    fix_id: str | None = None
    lesson_id: str | None = None
    agent_id: str = "SYSTEM"
    model_id: str = "unknown"
    strategy: ChangeStrategy | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    previous_hash: str = ""
    event_hash: str = ""


class RetrievalContext(BaseModel):
    """On-demand activation context deciding whether to query repair history."""

    model_config = ConfigDict(frozen=True)

    triggers: tuple[RetrievalTrigger, ...] = Field(default_factory=tuple)
    is_routine_chat: bool = False
    has_new_evidence: bool = False
    new_evidence_summary: str = ""


class FixHistoryQuery(BaseModel):
    """Multi-dimensional relevance query against Fix & Failure Memory."""

    model_config = ConfigDict(frozen=True)

    component: str = ""
    task_id: str = ""
    failure_type: str = ""
    root_cause: str = ""
    error_signature: str = ""
    architecture_boundary: str = ""
    strategy: ChangeStrategy | None = None
    file_path: str = ""
    runtime_endpoint: str = ""
    agent_id: str = ""
    technology: str = ""
    free_text: str = ""
    limit: int = Field(default=5, ge=1, le=50)


class ScoredFixMatch(BaseModel):
    """A retrieved FixRecord paired with its deterministic relevance score & matched dimensions."""

    model_config = ConfigDict(frozen=True)

    fix: FixRecord
    score: float = Field(ge=0.0)
    matched_dimensions: list[str] = Field(default_factory=list)


class DoNotRepeatWarning(BaseModel):
    """Warning emitted when a proposed strategy already failed on a matching root cause."""

    model_config = ConfigDict(frozen=True)

    strategy: ChangeStrategy
    prior_failure_count: int
    prior_fix_ids: list[str] = Field(default_factory=list)
    message: str = "PREVIOUS STRATEGY FAILED: Do not repeat without new evidence."
    override_allowed_with_new_evidence: bool = True
    overridden: bool = False


class StrategyRecommendation(BaseModel):
    """Advisory strategy decision derived from historical evidence (Constitution > Memory)."""

    model_config = ConfigDict(frozen=True)

    activated: bool
    activation_reasons: list[str] = Field(default_factory=list)
    recommended_strategy: ChangeStrategy
    candidate_strategies_ordered: list[ChangeStrategy] = Field(default_factory=list)
    failed_strategies: list[ChangeStrategy] = Field(default_factory=list)
    successful_strategies: list[ChangeStrategy] = Field(default_factory=list)
    do_not_repeat_warnings: list[DoNotRepeatWarning] = Field(default_factory=list)
    matched_fixes: list[ScoredFixMatch] = Field(default_factory=list)
    matched_lessons: list[LessonRecord] = Field(default_factory=list)
    agent_routing_advisory: list[str] = Field(default_factory=list)
    model_decision_evidence: list[dict[str, Any]] = Field(default_factory=list)
    rationale: str = ""
    advisory_only: bool = True
    authority_note: str = (
        "Memory is advisory candidate knowledge only; Constitution, Governance, "
        "and current verification evidence always override historical memory."
    )


class EvolutionReviewResult(BaseModel):
    """Post-task self-evolution review result governed by EAOS 5-Board BFT Council (ADR-0011)."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    failures_reviewed: int
    successful_fixes: int
    failed_fixes: int
    repeated_failure_signatures: list[str] = Field(default_factory=list)
    proposed_lessons: list[LessonRecord] = Field(default_factory=list)
    requires_adr: bool = False
    requires_human_approval: bool = False
    council_authority: str = "EAOS Constitutional Amendment Council (5-Board OPA + BFT Synod)"
    governance_note: str = (
        "L6 Architecture/Governance changes are submitted to the EAOS 5-Board Constitutional "
        "Amendment Council (OPA + BFT Synod + Veto Boards) for autonomous ratification."
    )


class FixKnowledgeGraphNode(BaseModel):
    """Node in the Fix Knowledge Graph for Digital Twin / System Graph integration."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    node_type: str
    label: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class FixKnowledgeGraphEdge(BaseModel):
    """Directed relationship edge in the Fix Knowledge Graph."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    target_id: str
    relation: str


class FixKnowledgeGraph(BaseModel):
    """Linked graph: Failure -> RootCause -> Component -> Fix -> Strategy -> Evidence -> Outcome -> Lesson."""

    model_config = ConfigDict(frozen=True)

    nodes: list[FixKnowledgeGraphNode] = Field(default_factory=list)
    edges: list[FixKnowledgeGraphEdge] = Field(default_factory=list)
