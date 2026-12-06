"""EAOS Autonomous Software Engineering (SWE) Agent.

Implements the governed Intelligence != Authority execution loop:
ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING
-> (DIAGNOSING -> REPAIRING -> VERIFYING) x N
-> COMPLETED / ROLLING_BACK -> FAILED / DENIED,
backed by KnowledgeVault ADRs (T-009), ErrorHistoryStore self-learning,
OPA/Rego Policy Enforcer, DXS AST & Pytest verifiers, atomic rollback,
and SHA-256 Evidence Sealing.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from apps.api.app.task_lifecycle.ai_dispatcher import dispatch_live_ai
from apps.api.app.task_lifecycle.evidence import seal_evidence
from apps.api.app.task_lifecycle.swe_engine import (
    apply_multi_file_patch,
    get_relevant_package_context,
    run_pytest_validation,
    verify_dxs_architecture,
)
from packages.evolution.infrastructure.rego_compiler import (
    NativeRegoCompiler,
    RegoRuleResult,
)
from packages.knowledge.infrastructure.error_history_store import (
    ErrorHistoryStore,
    PostmortemEntry,
)
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)
from packages.knowledge.ports.vault import KnowledgeVaultPort
from packages.memory.application.fix_knowledge_service import FixKnowledgeService
from packages.memory.domain.fix_knowledge import (
    AgentAttribution,
    ChangeStrategy,
    FailureRecord,
    FixHistoryQuery,
    FixOutcome,
    FixRecord,
    LessonCategory,
    LifecycleEventType,
    RetrievalContext,
    RetrievalTrigger,
    RootCauseRecord,
    StrategyRecommendation,
)

__all__ = [
    "ChangeSet",
    "CycleResult",
    "EAOS_SWE_Agent",
    "GovernanceDecision",
    "GovernancePolicyEnforcer",
    "SWELifecycleState",
    "VerificationReport",
]

DEFAULT_SWE_POLICY_REGO = """
package eaos.swe.governance
input.has_goal == true
input.risk_level != critical
allow = true
"""


class SWELifecycleState(StrEnum):
    """Contract-compliant lifecycle states for EAOS_SWE_Agent."""

    ACCEPTED = "ACCEPTED"
    PLANNING = "PLANNING"
    AUTHORIZATION = "AUTHORIZATION"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    DIAGNOSING = "DIAGNOSING"
    REPAIRING = "REPAIRING"
    ROLLING_BACK = "ROLLING_BACK"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    DENIED = "DENIED"


@dataclass(frozen=True, slots=True)
class ChangeSet:
    """Structured code change proposal generated during PLANNING."""

    raw_output: str
    target_files: list[str]
    provider: str = "eaos-ai-dispatcher"
    risk_level: str = "standard"


@dataclass(frozen=True, slots=True)
class GovernanceDecision:
    """Result of OPA/Rego authorization gate before any mutation."""

    allowed: bool
    reason: str
    rule_results: list[RegoRuleResult] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class VerificationReport:
    """Result of DXS AST architecture check and Pytest verification."""

    passed: bool
    ast_passed: bool
    pytest_passed: bool
    summary: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CycleResult:
    """Immutable audit record for a single SWE execution cycle."""

    cycle_number: int
    state: SWELifecycleState
    transitions: list[SWELifecycleState]
    changeset: ChangeSet | None = None
    governance: GovernanceDecision | None = None
    verification: VerificationReport | None = None
    evidence: dict[str, Any] | None = None
    precedents_used: list[str] = field(default_factory=list)
    strategy_used: str = ChangeStrategy.PATCH.value
    fix_ids: list[str] = field(default_factory=list)
    rollback_triggered: bool = False
    error: str | None = None


class GovernancePolicyEnforcer:
    """Enforces OPA/Rego governance policies prior to repository mutations."""

    def __init__(
        self,
        compiler: NativeRegoCompiler | None = None,
        policy_rego: str = DEFAULT_SWE_POLICY_REGO,
        forbidden_paths: tuple[str, ...] = (
            "ARCHITECTURE_CONSTITUTION.md",
            ".git/",
            ".env",
        ),
    ) -> None:
        self._compiler = compiler or NativeRegoCompiler()
        self._policy_rego = policy_rego
        self._forbidden_paths = forbidden_paths

    def evaluate(
        self,
        goal: str,
        changeset: ChangeSet,
        *,
        operator_approved: bool = True,
    ) -> GovernanceDecision:
        if not operator_approved:
            return GovernanceDecision(
                allowed=False,
                reason="Mutation denied by operator authorization gate.",
            )

        for path in changeset.target_files:
            normalized = path.replace("\\", "/")
            if any(
                normalized == forbidden or normalized.startswith(forbidden)
                for forbidden in self._forbidden_paths
            ):
                return GovernanceDecision(
                    allowed=False,
                    reason=f"Policy violation: forbidden protected path '{path}'.",
                )

        if changeset.risk_level.lower() == "critical":
            return GovernanceDecision(
                allowed=False,
                reason="Policy violation: critical-risk autonomous mutation requires manual ARB override.",
            )

        payload: dict[str, Any] = {
            "has_goal": "true" if goal.strip() else "false",
            "risk_level": changeset.risk_level,
            "file_count": len(changeset.target_files),
        }
        passed, results = self._compiler.compile_and_eval(self._policy_rego, payload)
        reason = (
            "Authorized by EAOS OPA/Rego Policy Enforcer."
            if passed
            else "Denied by EAOS OPA/Rego Policy Enforcer."
        )
        return GovernanceDecision(allowed=passed, reason=reason, rule_results=results)


AIDispatcherFn = Callable[[str, str], str]
PatchApplierFn = Callable[[ChangeSet], list[str]]
VerifierFn = Callable[[list[str]], VerificationReport]
RollbackFn = Callable[[list[str]], bool]


class EAOS_SWE_Agent:
    """Governed Autonomous SWE Agent connected to ADRs, ErrorHistory, OPA, DXS, and Rollback."""

    def __init__(
        self,
        goal: str,
        max_execution_cycles: int = 3,
        *,
        task_id: str | None = None,
        target_agent: str = "ENGINEER",
        dry_run: bool = False,
        operator_approved: bool = True,
        auto_repair: bool = True,
        max_repair_attempts: int = 1,
        record_learning: bool = False,
        test_target: str = "tests/test_identity_package.py",
        policy_enforcer: GovernancePolicyEnforcer | None = None,
        ai_dispatcher: AIDispatcherFn | None = None,
        patch_applier: PatchApplierFn | None = None,
        verifier: VerifierFn | None = None,
        rollback_handler: RollbackFn | None = None,
        error_history_store: ErrorHistoryStore | None = None,
        vault_adapter: KnowledgeVaultPort | None = None,
        fix_knowledge_service: FixKnowledgeService | None = None,
        model_id: str = "eaos-ai-dispatcher",
        model_version: str = "v1",
        initial_strategy: ChangeStrategy = ChangeStrategy.PATCH,
    ) -> None:
        self.goal: str = goal
        self.max_execution_cycles: int = max_execution_cycles
        self.execution_cycle: int = 0
        self.task_id: str = task_id or f"swe_{uuid.uuid4().hex[:12]}"
        self.target_agent: str = target_agent
        self.dry_run: bool = dry_run
        self.operator_approved: bool = operator_approved
        self.auto_repair: bool = auto_repair
        self.max_repair_attempts: int = max(1, max_repair_attempts)
        self.record_learning: bool = (
            record_learning
            or (error_history_store is not None)
            or (fix_knowledge_service is not None)
        )
        self.test_target: str = test_target
        self.model_id: str = model_id
        self.model_version: str = model_version
        self.initial_strategy: ChangeStrategy = initial_strategy

        self.state: SWELifecycleState = SWELifecycleState.ACCEPTED
        self.transitions: list[SWELifecycleState] = [SWELifecycleState.ACCEPTED]
        self.history: list[CycleResult] = []
        self.last_evidence: dict[str, Any] | None = None
        self.last_prompt: str = ""
        self.last_strategy_recommendation: StrategyRecommendation | None = None
        self.recorded_fixes: list[FixRecord] = []

        self._policy_enforcer = policy_enforcer or GovernancePolicyEnforcer()
        self._ai_dispatcher = ai_dispatcher or self._default_ai_dispatch
        self._patch_applier = patch_applier or self._default_apply_patch
        self._verifier = verifier or self._default_verify
        self._rollback_handler = rollback_handler or self._default_rollback
        self._error_store = error_history_store or ErrorHistoryStore()
        self._vault_adapter = vault_adapter or create_knowledge_vault_adapter()
        if fix_knowledge_service is not None:
            self._fix_knowledge = fix_knowledge_service
        elif error_history_store is not None:
            self._fix_knowledge = FixKnowledgeService(
                control_plane_dir=error_history_store.history_path.parent / ".eaos"
            )
        else:
            self._fix_knowledge = FixKnowledgeService()

    def _transition(
        self,
        new_state: SWELifecycleState,
        cycle_transitions: list[SWELifecycleState],
    ) -> None:
        self.state = new_state
        self.transitions.append(new_state)
        cycle_transitions.append(new_state)

    def _default_ai_dispatch(self, prompt: str, target_agent: str) -> str:
        result: Any = dispatch_live_ai(prompt, target_agent, None)
        if isinstance(result, dict):
            return str(result.get("output") or result.get("content") or result)
        return str(result)

    def _default_apply_patch(self, changeset: ChangeSet) -> list[str]:
        if self.dry_run:
            return list(changeset.target_files)
        applied: Any = apply_multi_file_patch(changeset.raw_output, None)
        if isinstance(applied, list):
            return [str(p) for p in applied]
        return list(changeset.target_files)

    def _default_verify(self, modified_files: list[str]) -> VerificationReport:
        ast_result: Any = verify_dxs_architecture()
        ast_passed = (
            bool(ast_result.get("passed", True))
            if isinstance(ast_result, dict)
            else bool(ast_result)
        )
        pytest_result: Any = run_pytest_validation(self.test_target)
        pytest_passed = (
            bool(pytest_result.get("passed", False))
            if isinstance(pytest_result, dict)
            else bool(pytest_result)
        )
        passed = ast_passed and pytest_passed
        summary = (
            f"Verified {len(modified_files)} file(s): AST={'PASS' if ast_passed else 'FAIL'}, "
            f"Pytest={'PASS' if pytest_passed else 'FAIL'}."
        )
        return VerificationReport(
            passed=passed,
            ast_passed=ast_passed,
            pytest_passed=pytest_passed,
            summary=summary,
            details={"ast": ast_result, "pytest": pytest_result},
        )

    @staticmethod
    def _default_rollback(modified_files: list[str]) -> bool:
        import subprocess

        if not modified_files:
            return True
        res = subprocess.run(
            ["git", "restore", "--", *modified_files],
            capture_output=True,
            text=True,
            check=False,
        )
        return res.returncode == 0

    @staticmethod
    def _extract_target_files(raw_output: str) -> list[str]:
        files: list[str] = []
        for line in raw_output.splitlines():
            stripped = line.strip()
            if stripped.startswith("### FILE:"):
                rel_path = stripped.removeprefix("### FILE:").strip()
                if rel_path:
                    files.append(rel_path)
        return files

    def _load_adr_context(self) -> str:
        """T-009: Load active ADRs from KnowledgeVaultPort into planning context."""
        try:
            if not self._vault_adapter.is_available:
                return ""
            adrs = self._vault_adapter.get_active_adrs()
            if not adrs:
                return ""
            return "\n".join(f"- [{a.status}] {a.adr_id}: {a.title}" for a in adrs[:12])
        except Exception:
            return ""

    def _plan(
        self,
        feedback: str | None = None,
        precedents: list[PostmortemEntry] | None = None,
        strategy_advisory: str = "",
    ) -> ChangeSet:
        context = get_relevant_package_context(self.goal)
        context_summary = ", ".join(sorted(context.keys())[:10]) or "workspace-root"
        prompt = (
            f"Goal: {self.goal}\n"
            f"Relevant context files: {context_summary}\n"
            f"Cycle: {self.execution_cycle}/{self.max_execution_cycles}\n"
        )
        adr_summary = self._load_adr_context()
        if adr_summary:
            prompt += f"\nActive Architectural Decisions (ADRs):\n{adr_summary}\n"

        if precedents:
            precedent_lines = "\n".join(
                f"- {p.incident_id} ({p.component}): {p.root_cause} -> Remedy: {p.remedy}"
                for p in precedents
            )
            prompt += f"\nKnown Postmortem Precedents (ERROR_HISTORY):\n{precedent_lines}\n"

        if strategy_advisory:
            prompt += f"\n{strategy_advisory}\n"

        if feedback:
            prompt += f"\nRepair feedback from previous verification failure:\n{feedback}\n"

        self.last_prompt = prompt
        raw_output = self._ai_dispatcher(prompt, self.target_agent)
        target_files = self._extract_target_files(raw_output)
        return ChangeSet(raw_output=raw_output, target_files=target_files)

    def _record_learned_fix(
        self,
        failure_summary: str,
        modified_files: list[str],
        verification: VerificationReport,
    ) -> None:
        if not self.record_learning:
            return
        digest = hashlib.sha256(failure_summary.encode("utf-8")).hexdigest()[:8].upper()
        component = modified_files[0] if modified_files else "eaos_swe_agent"
        self._error_store.record_resolution(
            incident_id=f"INC-SWE-{digest}",
            title=f"Auto-remediated failure for goal '{self.goal[:60]}'",
            component=component,
            root_cause=failure_summary,
            remedy=f"Applied governed repair patch across {', '.join(modified_files) or component}.",
            verification_proof=verification.summary,
        )

    def execute_cycle(self) -> bool:
        """Execute a governed SWE cycle with ADR/ErrorHistory learning & rollback."""
        if self.execution_cycle >= self.max_execution_cycles:
            return False

        self.execution_cycle += 1
        cycle_transitions: list[SWELifecycleState] = []

        # 1. PLANNING (inject ADR context)
        self._transition(SWELifecycleState.PLANNING, cycle_transitions)
        changeset = self._plan()

        # 2. AUTHORIZATION (OPA/Rego Governance Gate)
        self._transition(SWELifecycleState.AUTHORIZATION, cycle_transitions)
        decision = self._policy_enforcer.evaluate(
            self.goal,
            changeset,
            operator_approved=self.operator_approved,
        )
        if not decision.allowed:
            self._transition(SWELifecycleState.DENIED, cycle_transitions)
            evidence = seal_evidence(
                self.task_id,
                "swe.authorization.denied",
                f"DENIED: {decision.reason}",
            )
            self.last_evidence = evidence
            self.history.append(
                CycleResult(
                    cycle_number=self.execution_cycle,
                    state=SWELifecycleState.DENIED,
                    transitions=cycle_transitions,
                    changeset=changeset,
                    governance=decision,
                    evidence=evidence,
                    error=decision.reason,
                )
            )
            return False

        # 3. EXECUTING
        self._transition(SWELifecycleState.EXECUTING, cycle_transitions)
        modified_files = self._patch_applier(changeset)

        # 4. VERIFYING
        self._transition(SWELifecycleState.VERIFYING, cycle_transitions)
        verification = self._verifier(modified_files)

        # 5. SELF-HEALING REPAIR LOOP (Consult FixMemory + ERROR_HISTORY + Retry up to max_repair_attempts)
        precedent_ids: list[str] = []
        fix_ids: list[str] = []
        active_strategy: ChangeStrategy = self.initial_strategy
        failed_strategies_seen: list[ChangeStrategy] = []
        previous_attempt_ids: list[str] = []
        failure_rec: FailureRecord | None = None
        root_cause_rec: RootCauseRecord | None = None
        initial_failure = verification.summary if not verification.passed else ""
        repair_attempts = 0
        while not verification.passed and self.auto_repair and repair_attempts < self.max_repair_attempts:
            repair_attempts += 1
            self._transition(SWELifecycleState.DIAGNOSING, cycle_transitions)
            precedents = self._error_store.find_relevant_precedents(verification.summary)
            precedent_ids.extend(p.incident_id for p in precedents)

            component = modified_files[0] if modified_files else "eaos_swe_agent"
            failure_type = "ASTViolation" if not verification.ast_passed else "VerificationFailure"

            if self.record_learning and failure_rec is None:
                failure_rec = self._fix_knowledge.record_failure(
                    task_id=self.task_id,
                    component=component,
                    failure_type=failure_type,
                    error_type=failure_type,
                    error_message=verification.summary,
                    error_signature=f"{component}:{failure_type}:{verification.summary[:80]}",
                    affected_files=list(modified_files),
                    agent_id="VERIFIER",
                )
                root_cause_rec = self._fix_knowledge.record_root_cause(
                    failure=failure_rec,
                    category=failure_type,
                    summary=verification.summary,
                    diagnosed_by_agent="DIAGNOSER",
                    model_id=self.model_id,
                )

            triggers = [RetrievalTrigger.VERIFICATION_FAILED]
            if repair_attempts > 1:
                triggers.append(RetrievalTrigger.REPEAT_FAILURE)
            recommendation = self._fix_knowledge.consult_history(
                FixHistoryQuery(
                    component=component,
                    task_id=self.task_id,
                    failure_type=failure_type,
                    root_cause=verification.summary,
                    error_signature=f"{component}:{failure_type}:{verification.summary[:80]}",
                    file_path=modified_files[0] if modified_files else "",
                    agent_id=self.target_agent,
                    free_text=f"{self.goal} {verification.summary}",
                ),
                RetrievalContext(triggers=tuple(triggers)),
                proposed_strategy=active_strategy,
                task_id=self.task_id if self.record_learning else None,
                agent_id=self.target_agent,
                model_id=self.model_id,
            )
            self.last_strategy_recommendation = recommendation
            active_strategy = recommendation.recommended_strategy
            precedent_ids.extend(
                m.fix.fix_id for m in recommendation.matched_fixes if m.fix.fix_id not in precedent_ids
            )
            advisory_block = self._fix_knowledge.format_advisory_prompt_block(recommendation)

            repair_changeset = self._plan(
                feedback=verification.summary,
                precedents=precedents,
                strategy_advisory=advisory_block,
            )
            repair_decision = self._policy_enforcer.evaluate(
                self.goal,
                repair_changeset,
                operator_approved=self.operator_approved,
            )
            if not repair_decision.allowed:
                self._transition(SWELifecycleState.DENIED, cycle_transitions)
                evidence = seal_evidence(
                    self.task_id,
                    "swe.repair.denied",
                    f"DENIED: {repair_decision.reason}",
                )
                self.last_evidence = evidence
                if self.record_learning and failure_rec is not None and root_cause_rec is not None:
                    denied_fix = self._fix_knowledge.record_fix_attempt(
                        failure=failure_rec,
                        root_cause=root_cause_rec,
                        strategy=active_strategy,
                        why_this_strategy=recommendation.rationale,
                        result=FixOutcome.DENIED,
                        previous_attempts=previous_attempt_ids,
                        failed_strategies=failed_strategies_seen,
                        evidence_ids=[str(evidence["evidence_id"])],
                        agent_id=self.target_agent,
                        model_id=self.model_id,
                        model_version=self.model_version,
                        verification_results={"passed": False, "denied_reason": repair_decision.reason},
                    )
                    fix_ids.append(denied_fix.fix_id)
                    self.recorded_fixes.append(denied_fix)
                self.history.append(
                    CycleResult(
                        cycle_number=self.execution_cycle,
                        state=SWELifecycleState.DENIED,
                        transitions=cycle_transitions,
                        changeset=repair_changeset,
                        governance=repair_decision,
                        verification=verification,
                        evidence=evidence,
                        precedents_used=precedent_ids,
                        strategy_used=active_strategy.value,
                        fix_ids=fix_ids,
                        error=repair_decision.reason,
                    )
                )
                return False

            self._transition(SWELifecycleState.REPAIRING, cycle_transitions)
            modified_files = self._patch_applier(repair_changeset)
            self._transition(SWELifecycleState.VERIFYING, cycle_transitions)
            verification = self._verifier(modified_files)
            changeset = repair_changeset

            if self.record_learning and failure_rec is not None and root_cause_rec is not None:
                attempt_outcome = FixOutcome.SUCCEEDED if verification.passed else FixOutcome.FAILED
                attempt_fix = self._fix_knowledge.record_fix_attempt(
                    failure=failure_rec,
                    root_cause=root_cause_rec,
                    strategy=active_strategy,
                    why_this_strategy=recommendation.rationale or f"Repair attempt #{repair_attempts}",
                    result=attempt_outcome,
                    changes_made=list(modified_files),
                    previous_attempts=previous_attempt_ids,
                    failed_strategies=failed_strategies_seen,
                    verification_results={
                        "passed": verification.passed,
                        "ast_passed": verification.ast_passed,
                        "pytest_passed": verification.pytest_passed,
                        "summary": verification.summary,
                    },
                    agent_id=self.target_agent,
                    agent_attribution=AgentAttribution(
                        diagnosed_by="DIAGNOSER",
                        planned_by="PLANNER",
                        executed_by=self.target_agent,
                        verified_by="VERIFIER",
                    ),
                    model_id=self.model_id,
                    model_version=self.model_version,
                    tools_used=["apply_multi_file_patch", "verify_dxs_architecture", "run_pytest_validation"],
                    what_failed_before=[s.value for s in failed_strategies_seen],
                    what_worked=(
                        f"{active_strategy.value} across {', '.join(modified_files)}"
                        if verification.passed
                        else ""
                    ),
                    lesson=(
                        f"Resolved {failure_type} using {active_strategy.value}."
                        if verification.passed
                        else f"Strategy {active_strategy.value} failed for {failure_type}: {verification.summary[:120]}"
                    ),
                )
                fix_ids.append(attempt_fix.fix_id)
                previous_attempt_ids.append(attempt_fix.fix_id)
                self.recorded_fixes.append(attempt_fix)
                if not verification.passed and active_strategy not in failed_strategies_seen:
                    failed_strategies_seen.append(active_strategy)

        # 6. TERMINAL STATE: Learn + Seal on Pass, or Rollback + Seal on Exhausted Failure
        if verification.passed:
            if initial_failure:
                self._record_learned_fix(initial_failure, modified_files, verification)
                if self.record_learning and self.recorded_fixes:
                    self._fix_knowledge.record_lesson(
                        fix=self.recorded_fixes[-1],
                        summary=(
                            f"Use {active_strategy.value} for {failure_rec.failure_type if failure_rec else 'failure'} "
                            f"on {', '.join(modified_files) or 'workspace'}."
                        ),
                        category=(
                            LessonCategory.ARCHITECTURE
                            if failure_rec and failure_rec.failure_type == "ASTViolation"
                            else LessonCategory.IMPLEMENTATION
                        ),
                    )
            self._transition(SWELifecycleState.COMPLETED, cycle_transitions)
            evidence = seal_evidence(
                self.task_id,
                "swe.cycle.completed",
                f"{verification.summary} (sealed_at={datetime.now(UTC).isoformat()})",
            )
            self.last_evidence = evidence
            self.history.append(
                CycleResult(
                    cycle_number=self.execution_cycle,
                    state=SWELifecycleState.COMPLETED,
                    transitions=cycle_transitions,
                    changeset=changeset,
                    governance=decision,
                    verification=verification,
                    evidence=evidence,
                    precedents_used=precedent_ids,
                    strategy_used=active_strategy.value,
                    fix_ids=fix_ids,
                )
            )
            return True

        rollback_ok = False
        if self.auto_repair:
            self._transition(SWELifecycleState.ROLLING_BACK, cycle_transitions)
            if self.record_learning:
                self._fix_knowledge.emit_event(
                    event_type=LifecycleEventType.ROLLBACK_STARTED,
                    task_id=self.task_id,
                    failure_id=failure_rec.failure_id if failure_rec else None,
                    agent_id=self.target_agent,
                    model_id=self.model_id,
                    payload={"files": modified_files},
                )
            rollback_ok = self._rollback_handler(modified_files)
            if self.record_learning:
                self._fix_knowledge.emit_event(
                    event_type=LifecycleEventType.ROLLBACK_COMPLETED,
                    task_id=self.task_id,
                    failure_id=failure_rec.failure_id if failure_rec else None,
                    agent_id=self.target_agent,
                    model_id=self.model_id,
                    payload={"rollback_ok": rollback_ok, "files": modified_files},
                )

        self._transition(SWELifecycleState.FAILED, cycle_transitions)
        evidence = seal_evidence(
            self.task_id,
            "swe.cycle.failed",
            f"FAILED (rollback={rollback_ok}): {verification.summary}",
        )
        self.last_evidence = evidence
        if self.record_learning and failure_rec is not None and root_cause_rec is not None and not fix_ids:
            rb_fix = self._fix_knowledge.record_fix_attempt(
                failure=failure_rec,
                root_cause=root_cause_rec,
                strategy=active_strategy,
                why_this_strategy="Exhausted repair attempts; rolled back changes",
                result=FixOutcome.ROLLED_BACK if rollback_ok else FixOutcome.FAILED,
                changes_made=list(modified_files),
                failed_strategies=failed_strategies_seen,
                evidence_ids=[str(evidence["evidence_id"])],
                agent_id=self.target_agent,
                model_id=self.model_id,
                model_version=self.model_version,
                verification_results={"passed": False, "summary": verification.summary},
            )
            fix_ids.append(rb_fix.fix_id)
            self.recorded_fixes.append(rb_fix)
        self.history.append(
            CycleResult(
                cycle_number=self.execution_cycle,
                state=SWELifecycleState.FAILED,
                transitions=cycle_transitions,
                changeset=changeset,
                governance=decision,
                verification=verification,
                evidence=evidence,
                precedents_used=precedent_ids,
                strategy_used=active_strategy.value,
                fix_ids=fix_ids,
                rollback_triggered=self.auto_repair,
                error=verification.summary,
            )
        )
        return False

    def get_status(self) -> str:
        """Return a concise status string for the SWE agent."""
        return (
            f"Task: {self.task_id}, Goal: {self.goal}, "
            f"State: {self.state.value}, "
            f"Execution Cycle: {self.execution_cycle}/{self.max_execution_cycles}"
        )


def main() -> None:
    agent = EAOS_SWE_Agent(
        goal="Verify EAOS identity package health",
        max_execution_cycles=1,
        dry_run=True,
    )
    agent.execute_cycle()
    print(agent.get_status())


if __name__ == "__main__":
    main()
