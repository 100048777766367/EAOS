"""EAOS Fix Knowledge Application Service.

Orchestrates:
- On-Demand Memory Activation (zero overhead on routine chat/tasks)
- Structured Failure -> RootCause -> Fix -> Verification -> Lesson lineage
- Do-Not-Repeat mechanism (warns & escalates strategy unless new evidence overrides)
- Agent & Model decision outcome tracking
- Append-only Event Ledger emission
- Fix Knowledge Graph projection for Digital Twin
- Governed post-task Self-Evolution review (Constitution > Memory)
"""

from __future__ import annotations

import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from packages.memory.domain.fix_knowledge import (
    AgentAttribution,
    ChangeStrategy,
    DoNotRepeatWarning,
    ErrorSignal,
    EvolutionReviewResult,
    FailureRecord,
    FixHistoryQuery,
    FixKnowledgeGraph,
    FixKnowledgeGraphEdge,
    FixKnowledgeGraphNode,
    FixLifecycleEvent,
    FixOutcome,
    FixRecord,
    LessonCategory,
    LessonRecord,
    LifecycleEventType,
    ModelDecisionRecord,
    RetrievalContext,
    RootCauseRecord,
    ScoredFixMatch,
    StrategyRecommendation,
)
from packages.memory.domain.fix_knowledge_ports import FixKnowledgeRepositoryPort
from packages.memory.infrastructure.fix_knowledge_store import FileFixKnowledgeStore

_CORRUPTION_MARKERS = (
    "repository corruption",
    "mass syntax",
    "truncated file",
    "generated source corruption",
    "corrupted",
    "unexpected indentation",
)
_CONTRACT_MARKERS = (
    "contract incomplete",
    "schema mismatch",
    "signature mismatch",
    "port mismatch",
    "missing method",
)
_BOUNDARY_MARKERS = (
    "boundary violation",
    "illegal import",
    "layer violation",
    "circular import",
)

_ESCALATION_LADDER: tuple[ChangeStrategy, ...] = (
    ChangeStrategy.PATCH,
    ChangeStrategy.REFACTOR,
    ChangeStrategy.REWRITE,
    ChangeStrategy.RECOVER,
    ChangeStrategy.ESCALATE,
)


def _current_git_commit(repo_root: Path | None = None) -> str | None:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root) if repo_root else None,
            capture_output=True,
            text=True,
            timeout=3.0,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


class FixKnowledgeService:
    """Central governed service linking Failure Memory, Fix History, Strategy & Lessons."""

    def __init__(
        self,
        repository: FixKnowledgeRepositoryPort | None = None,
        *,
        control_plane_dir: Path | None = None,
        repo_root: Path | None = None,
    ) -> None:
        self._repo: FixKnowledgeRepositoryPort = repository or FileFixKnowledgeStore(
            control_plane_dir=control_plane_dir
        )
        self._repo_root = repo_root

    @property
    def repository(self) -> FixKnowledgeRepositoryPort:
        return self._repo

    # ------------------------------------------------------------------
    # 1. On-Demand Activation Gate (MEMORY = ON-DEMAND INTELLIGENCE)
    # ------------------------------------------------------------------
    @staticmethod
    def should_activate(context: RetrievalContext) -> bool:
        """Return True ONLY when task context warrants loading repair history."""
        if context.is_routine_chat and not context.triggers:
            return False
        return len(context.triggers) > 0

    # ------------------------------------------------------------------
    # 2. Append-Only Event Ledger Helpers
    # ------------------------------------------------------------------
    def emit_event(
        self,
        *,
        event_type: LifecycleEventType,
        task_id: str,
        failure_id: str | None = None,
        root_cause_id: str | None = None,
        fix_id: str | None = None,
        lesson_id: str | None = None,
        agent_id: str = "SYSTEM",
        model_id: str = "unknown",
        strategy: ChangeStrategy | None = None,
        payload: dict[str, Any] | None = None,
    ) -> FixLifecycleEvent:
        event = FixLifecycleEvent(
            event_id=self._repo.next_id("EVT"),
            sequence=0,
            event_type=event_type,
            task_id=task_id,
            failure_id=failure_id,
            root_cause_id=root_cause_id,
            fix_id=fix_id,
            lesson_id=lesson_id,
            agent_id=agent_id,
            model_id=model_id,
            strategy=strategy,
            payload=payload or {},
        )
        return self._repo.append_event(event)

    # ------------------------------------------------------------------
    # 3. Record Failure -> RootCause -> Fix Attempt -> Lesson Chain
    # ------------------------------------------------------------------
    def record_failure(
        self,
        *,
        task_id: str,
        component: str,
        failure_type: str,
        error_type: str,
        error_message: str,
        error_signature: str = "",
        symptoms: list[str] | None = None,
        affected_files: list[str] | None = None,
        architecture_boundary: str = "",
        runtime_endpoint: str | None = None,
        technology: str = "python",
        evidence_ids: list[str] | None = None,
        agent_id: str = "VERIFIER",
    ) -> FailureRecord:
        failure_id = self._repo.next_id("FAIL")
        sig = error_signature or f"{component}:{error_type}:{error_message[:80]}"
        record = FailureRecord(
            failure_id=failure_id,
            task_id=task_id,
            component=component,
            failure_type=failure_type,
            error_signal=ErrorSignal(
                error_type=error_type,
                message=error_message,
                error_signature=sig,
                file_path=affected_files[0] if affected_files else None,
                runtime_endpoint=runtime_endpoint,
            ),
            symptoms=symptoms or [error_message[:200]],
            affected_files=affected_files or [],
            architecture_boundary=architecture_boundary,
            runtime_endpoint=runtime_endpoint,
            technology=technology,
            evidence_ids=evidence_ids or [],
        )
        saved = self._repo.save_failure(record)
        self.emit_event(
            event_type=LifecycleEventType.FAILURE_DETECTED,
            task_id=task_id,
            failure_id=saved.failure_id,
            agent_id=agent_id,
            payload={"component": component, "failure_type": failure_type, "signature": sig},
        )
        return saved

    def record_root_cause(
        self,
        *,
        failure: FailureRecord,
        category: str,
        summary: str,
        evidence_ids: list[str] | None = None,
        diagnosed_by_agent: str = "DIAGNOSER",
        model_id: str = "unknown",
        confidence: float = 0.75,
    ) -> RootCauseRecord:
        root_cause_id = self._repo.next_id("ROOT")
        record = RootCauseRecord(
            root_cause_id=root_cause_id,
            failure_id=failure.failure_id,
            task_id=failure.task_id,
            category=category,
            summary=summary,
            component=failure.component,
            evidence_ids=evidence_ids or list(failure.evidence_ids),
            diagnosed_by_agent=diagnosed_by_agent,
            model_id=model_id,
            confidence=confidence,
        )
        saved = self._repo.save_root_cause(record)
        self.emit_event(
            event_type=LifecycleEventType.ROOT_CAUSE_IDENTIFIED,
            task_id=failure.task_id,
            failure_id=failure.failure_id,
            root_cause_id=saved.root_cause_id,
            agent_id=diagnosed_by_agent,
            model_id=model_id,
            payload={"category": category, "summary": summary[:200]},
        )
        return saved

    def record_fix_attempt(
        self,
        *,
        failure: FailureRecord,
        root_cause: RootCauseRecord,
        strategy: ChangeStrategy,
        why_this_strategy: str,
        result: FixOutcome,
        changes_made: list[str] | None = None,
        previous_attempts: list[str] | None = None,
        failed_strategies: list[ChangeStrategy] | None = None,
        contracts_affected: list[str] | None = None,
        architecture_impact: str = "none",
        security_impact: str = "none",
        verification_results: dict[str, Any] | None = None,
        runtime_results: dict[str, Any] | None = None,
        evidence_ids: list[str] | None = None,
        checkpoint_id: str | None = None,
        git_commit: str | None = None,
        agent_id: str = "ENGINEER",
        agent_attribution: AgentAttribution | None = None,
        model_id: str = "unknown",
        model_version: str = "unspecified",
        tools_used: list[str] | None = None,
        what_failed_before: list[str] | None = None,
        what_worked: str = "",
        what_must_not_be_repeated: list[str] | None = None,
        what_should_be_tried_next: str = "",
        lesson: str = "",
        future_guidance: str = "",
    ) -> FixRecord:
        """Persist BOTH failed and successful repair attempts with full provenance."""
        fix_id = self._repo.next_id("FIX")
        resolved_commit = git_commit if git_commit is not None else _current_git_commit(self._repo_root)

        self.emit_event(
            event_type=LifecycleEventType.FIX_STARTED,
            task_id=failure.task_id,
            failure_id=failure.failure_id,
            root_cause_id=root_cause.root_cause_id,
            fix_id=fix_id,
            agent_id=agent_id,
            model_id=model_id,
            strategy=strategy,
            payload={"why": why_this_strategy[:200]},
        )

        failed_list = list(failed_strategies or [])
        if result in {FixOutcome.FAILED, FixOutcome.ROLLED_BACK} and strategy not in failed_list:
            failed_list.append(strategy)

        successful = strategy if result == FixOutcome.SUCCEEDED else None
        not_repeat = list(what_must_not_be_repeated or [])
        if result in {FixOutcome.FAILED, FixOutcome.ROLLED_BACK} and not not_repeat:
            not_repeat.append(
                f"Do not repeat {strategy.value} for '{root_cause.summary[:100]}' without new evidence."
            )

        next_hint = what_should_be_tried_next
        if not next_hint and result in {FixOutcome.FAILED, FixOutcome.ROLLED_BACK}:
            next_strategy = self._next_escalated_strategy(strategy, set(failed_list))
            next_hint = f"Escalate from {strategy.value} to {next_strategy.value}."

        model_decision = ModelDecisionRecord(
            model_id=model_id,
            model_version=model_version,
            task_id=failure.task_id,
            agent_id=agent_id,
            proposed_strategy=strategy,
            tools_used=tools_used or [],
            decision_outcome=result,
        )

        record = FixRecord(
            fix_id=fix_id,
            task_id=failure.task_id,
            failure_id=failure.failure_id,
            root_cause_id=root_cause.root_cause_id,
            problem=failure.error_signal.message,
            symptoms=list(failure.symptoms),
            affected_components=[failure.component],
            affected_files=list(failure.affected_files),
            architecture_boundary=failure.architecture_boundary,
            runtime_endpoint=failure.runtime_endpoint,
            technology=failure.technology,
            error_signature=failure.error_signal.error_signature,
            failure_type=failure.failure_type,
            root_cause_summary=root_cause.summary,
            strategy=strategy,
            why_this_strategy=why_this_strategy,
            previous_attempts=list(previous_attempts or []),
            failed_strategies=failed_list,
            successful_strategy=successful,
            changes_made=list(changes_made or []),
            contracts_affected=list(contracts_affected or []),
            architecture_impact=architecture_impact,
            security_impact=security_impact,
            verification_results=verification_results or {},
            runtime_results=runtime_results or {},
            evidence_ids=list(evidence_ids or failure.evidence_ids),
            checkpoint_id=checkpoint_id,
            git_commit=resolved_commit,
            agent_id=agent_id,
            agent_attribution=agent_attribution or AgentAttribution(executed_by=agent_id),
            model_id=model_id,
            model_version=model_version,
            model_decision=model_decision,
            result=result,
            what_failed_before=list(what_failed_before or []),
            what_worked=what_worked,
            what_must_not_be_repeated=not_repeat,
            what_should_be_tried_next=next_hint,
            lesson=lesson,
            future_guidance=future_guidance or next_hint,
        )
        saved = self._repo.save_fix(record)

        verif_passed = bool((verification_results or {}).get("passed", result == FixOutcome.SUCCEEDED))
        self.emit_event(
            event_type=(
                LifecycleEventType.VERIFICATION_PASSED
                if verif_passed
                else LifecycleEventType.VERIFICATION_FAILED
            ),
            task_id=failure.task_id,
            failure_id=failure.failure_id,
            root_cause_id=root_cause.root_cause_id,
            fix_id=saved.fix_id,
            agent_id=saved.agent_attribution.verified_by,
            model_id=model_id,
            strategy=strategy,
            payload=verification_results or {"passed": verif_passed},
        )
        self.emit_event(
            event_type=(
                LifecycleEventType.FIX_SUCCEEDED
                if result == FixOutcome.SUCCEEDED
                else LifecycleEventType.FIX_FAILED
            ),
            task_id=failure.task_id,
            failure_id=failure.failure_id,
            root_cause_id=root_cause.root_cause_id,
            fix_id=saved.fix_id,
            agent_id=agent_id,
            model_id=model_id,
            strategy=strategy,
            payload={"result": result.value, "changes": saved.changes_made[:5]},
        )
        return saved

    def record_lesson(
        self,
        *,
        fix: FixRecord,
        summary: str,
        category: LessonCategory = LessonCategory.IMPLEMENTATION,
        what_must_not_be_repeated: list[str] | None = None,
        future_guidance: str = "",
    ) -> LessonRecord:
        lesson = LessonRecord(
            lesson_id=self._repo.next_id("LESSON"),
            fix_id=fix.fix_id,
            failure_id=fix.failure_id,
            root_cause_id=fix.root_cause_id,
            task_id=fix.task_id,
            category=category,
            component=fix.affected_components[0] if fix.affected_components else "",
            summary=summary,
            what_must_not_be_repeated=what_must_not_be_repeated or list(fix.what_must_not_be_repeated),
            future_guidance=future_guidance or fix.future_guidance,
            evidence_ids=list(fix.evidence_ids),
            requires_adr=category == LessonCategory.ARCHITECTURE,
            requires_human_approval=category == LessonCategory.GOVERNANCE,
        )
        saved = self._repo.save_lesson(lesson)
        self.emit_event(
            event_type=LifecycleEventType.LESSON_CREATED,
            task_id=fix.task_id,
            failure_id=fix.failure_id,
            root_cause_id=fix.root_cause_id,
            fix_id=fix.fix_id,
            lesson_id=saved.lesson_id,
            agent_id=fix.agent_id,
            model_id=fix.model_id,
            strategy=fix.strategy,
            payload={
                "category": category.value,
                "requires_adr": saved.requires_adr,
                "requires_human_approval": saved.requires_human_approval,
            },
        )
        return saved

    # ------------------------------------------------------------------
    # 4. On-Demand Historical Consultation, Do-Not-Repeat & Strategy Selection
    # ------------------------------------------------------------------
    def consult_history(
        self,
        query: FixHistoryQuery,
        context: RetrievalContext,
        *,
        proposed_strategy: ChangeStrategy = ChangeStrategy.PATCH,
        task_id: str | None = None,
        agent_id: str = "PLANNER",
        model_id: str = "unknown",
    ) -> StrategyRecommendation:
        """Query history ONLY if on-demand activation gate passes, then advise strategy."""
        if not self.should_activate(context):
            return StrategyRecommendation(
                activated=False,
                activation_reasons=[],
                recommended_strategy=proposed_strategy,
                candidate_strategies_ordered=[proposed_strategy],
                rationale="On-demand memory gate inactive for routine request; zero history loaded.",
            )

        matches: list[ScoredFixMatch] = self._repo.search_fixes(query)
        matched_fix_ids = {m.fix.fix_id for m in matches}
        matched_lessons = [
            lesson for lesson in self._repo.list_lessons() if lesson.fix_id in matched_fix_ids
        ]

        # Count failed vs succeeded outcomes per strategy across relevant history
        failed_by_strategy: dict[ChangeStrategy, list[str]] = {}
        succeeded_by_strategy: dict[ChangeStrategy, list[str]] = {}
        agent_strategy_failures: Counter[tuple[str, ChangeStrategy]] = Counter()
        model_evidence: list[dict[str, Any]] = []

        for m in matches:
            fx = m.fix
            if fx.result == FixOutcome.SUCCEEDED:
                succeeded_by_strategy.setdefault(fx.strategy, []).append(fx.fix_id)
            elif fx.result in {FixOutcome.FAILED, FixOutcome.ROLLED_BACK}:
                failed_by_strategy.setdefault(fx.strategy, []).append(fx.fix_id)
                agent_strategy_failures[(fx.agent_id, fx.strategy)] += 1
            for fs in fx.failed_strategies:
                if fx.fix_id not in failed_by_strategy.get(fs, []):
                    failed_by_strategy.setdefault(fs, []).append(fx.fix_id)

            model_evidence.append(
                {
                    "fix_id": fx.fix_id,
                    "model_id": fx.model_id,
                    "model_version": fx.model_version,
                    "agent_id": fx.agent_id,
                    "strategy": fx.strategy.value,
                    "outcome": fx.result.value,
                    "relevance_score": m.score,
                }
            )

        # Build Do-Not-Repeat warnings for any strategy that previously failed without superior success
        warnings: list[DoNotRepeatWarning] = []
        warned_strategies: set[ChangeStrategy] = set()
        for strat, fail_ids in failed_by_strategy.items():
            succ_count = len(succeeded_by_strategy.get(strat, []))
            if len(fail_ids) > succ_count:
                warned_strategies.add(strat)
                warnings.append(
                    DoNotRepeatWarning(
                        strategy=strat,
                        prior_failure_count=len(fail_ids),
                        prior_fix_ids=fail_ids,
                        message=(
                            f"PREVIOUS STRATEGY FAILED ({strat.value} failed {len(fail_ids)} time(s)): "
                            "Do not repeat without new evidence."
                        ),
                        override_allowed_with_new_evidence=True,
                        overridden=context.has_new_evidence and strat == proposed_strategy,
                    )
                )

        # Select next strategy using historical evidence + domain heuristics
        signal_blob = " ".join(
            [
                query.failure_type,
                query.root_cause,
                query.error_signature,
                query.free_text,
                " ".join(m.fix.root_cause_summary for m in matches[:3]),
            ]
        ).lower()

        recommended = self._select_strategy(
            proposed_strategy=proposed_strategy,
            signal_blob=signal_blob,
            succeeded_by_strategy=succeeded_by_strategy,
            warned_strategies=warned_strategies,
            has_new_evidence=context.has_new_evidence,
        )

        # Order candidate strategies: recommended first, then succeeded, then untried, then warned
        ordered: list[ChangeStrategy] = [recommended]
        for strat in sorted(
            succeeded_by_strategy,
            key=lambda s: len(succeeded_by_strategy[s]),
            reverse=True,
        ):
            if strat not in ordered:
                ordered.append(strat)
        for strat in _ESCALATION_LADDER:
            if strat not in ordered and strat not in warned_strategies:
                ordered.append(strat)
        for strat in _ESCALATION_LADDER:
            if strat not in ordered:
                ordered.append(strat)

        agent_advisories = [
            (
                f"Agent '{ag}' produced {cnt} failed {st.value} attempt(s) for similar failures; "
                "consider routing to ARCHITECT/REVIEWER or escalating strategy."
            )
            for (ag, st), cnt in agent_strategy_failures.items()
            if cnt >= 2
        ]

        rationale_parts: list[str] = []
        if not matches:
            rationale_parts.append("No similar historical fixes found; using baseline strategy.")
        else:
            rationale_parts.append(
                f"Consulted {len(matches)} relevant historical fix(es) and {len(matched_lessons)} lesson(s)."
            )
            if warnings:
                rationale_parts.append(
                    "Avoided previously failed strategy: "
                    + ", ".join(w.strategy.value for w in warnings)
                    + "."
                )
            if succeeded_by_strategy:
                rationale_parts.append(
                    "Historically verified strategy: "
                    + ", ".join(s.value for s in succeeded_by_strategy)
                    + "."
                )
            if context.has_new_evidence and proposed_strategy in warned_strategies:
                rationale_parts.append(
                    f"New evidence provided ({context.new_evidence_summary[:80]}); "
                    f"re-attempting {proposed_strategy.value} is permitted."
                )

        rec = StrategyRecommendation(
            activated=True,
            activation_reasons=[t.value for t in context.triggers],
            recommended_strategy=recommended,
            candidate_strategies_ordered=ordered,
            failed_strategies=list(failed_by_strategy.keys()),
            successful_strategies=list(succeeded_by_strategy.keys()),
            do_not_repeat_warnings=warnings,
            matched_fixes=matches,
            matched_lessons=matched_lessons,
            agent_routing_advisory=agent_advisories,
            model_decision_evidence=model_evidence,
            rationale=" ".join(rationale_parts),
        )

        if task_id:
            self.emit_event(
                event_type=LifecycleEventType.STRATEGY_SELECTED,
                task_id=task_id,
                agent_id=agent_id,
                model_id=model_id,
                strategy=recommended,
                payload={
                    "proposed": proposed_strategy.value,
                    "recommended": recommended.value,
                    "matched_fix_ids": [m.fix.fix_id for m in matches],
                    "warned_strategies": [w.strategy.value for w in warnings],
                },
            )

        return rec

    @staticmethod
    def _next_escalated_strategy(
        current: ChangeStrategy,
        failed: set[ChangeStrategy],
    ) -> ChangeStrategy:
        try:
            idx = _ESCALATION_LADDER.index(current)
        except ValueError:
            idx = 0
        for candidate in _ESCALATION_LADDER[idx + 1 :]:
            if candidate not in failed:
                return candidate
        return ChangeStrategy.ESCALATE

    def _select_strategy(
        self,
        *,
        proposed_strategy: ChangeStrategy,
        signal_blob: str,
        succeeded_by_strategy: dict[ChangeStrategy, list[str]],
        warned_strategies: set[ChangeStrategy],
        has_new_evidence: bool,
    ) -> ChangeStrategy:
        # 1. Repository / mass syntax corruption always prioritizes RECOVER over blind PATCH
        if any(marker in signal_blob for marker in _CORRUPTION_MARKERS):
            if ChangeStrategy.RECOVER not in warned_strategies:
                return ChangeStrategy.RECOVER
            return ChangeStrategy.ESCALATE

        # 2. If a verified successful strategy exists and is not dominated by failures, prefer it
        clean_successes = [
            s for s in succeeded_by_strategy if s not in warned_strategies
        ]
        if clean_successes:
            return max(clean_successes, key=lambda s: len(succeeded_by_strategy[s]))

        # 3. If REWRITE failed because of incomplete contract, do not blindly rewrite again
        if ChangeStrategy.REWRITE in warned_strategies and any(
            m in signal_blob for m in _CONTRACT_MARKERS
        ):
            if ChangeStrategy.REFACTOR not in warned_strategies:
                return ChangeStrategy.REFACTOR
            return ChangeStrategy.ESCALATE

        # 4. If boundary violation and PATCH failed -> escalate to REFACTOR (unless new evidence overrides)
        if (
            not has_new_evidence
            and ChangeStrategy.PATCH in warned_strategies
            and any(m in signal_blob for m in _BOUNDARY_MARKERS)
        ):
            if ChangeStrategy.REFACTOR not in warned_strategies:
                return ChangeStrategy.REFACTOR

        # 5. Do-Not-Repeat enforcement unless caller supplies new evidence
        if proposed_strategy in warned_strategies and not has_new_evidence:
            return self._next_escalated_strategy(proposed_strategy, warned_strategies)

        return proposed_strategy

    # ------------------------------------------------------------------
    # 5. Fix Knowledge Graph Projection (Digital Twin / System Graph)
    # ------------------------------------------------------------------
    def build_fix_knowledge_graph(
        self,
        *,
        component: str | None = None,
        root_cause_query: str | None = None,
    ) -> FixKnowledgeGraph:
        """Build linked graph: Failure -> RootCause -> Component -> Fix -> Strategy -> Evidence -> Outcome -> Lesson."""
        nodes_map: dict[str, FixKnowledgeGraphNode] = {}
        edges_set: set[tuple[str, str, str]] = set()

        def add_node(node_id: str, node_type: str, label: str, meta: dict[str, Any] | None = None) -> None:
            if node_id not in nodes_map:
                nodes_map[node_id] = FixKnowledgeGraphNode(
                    node_id=node_id,
                    node_type=node_type,
                    label=label,
                    metadata=meta or {},
                )

        def add_edge(src: str, dst: str, rel: str) -> None:
            edges_set.add((src, dst, rel))

        failures_by_id = {f.failure_id: f for f in self._repo.list_failures()}
        rcs_by_id = {r.root_cause_id: r for r in self._repo.list_root_causes()}
        lessons_by_fix: dict[str, list[LessonRecord]] = {}
        for lesson in self._repo.list_lessons():
            lessons_by_fix.setdefault(lesson.fix_id, []).append(lesson)

        comp_filter = component.lower() if component else None
        rc_filter = root_cause_query.lower() if root_cause_query else None

        for fix in self._repo.list_fixes():
            if comp_filter and not any(comp_filter in c.lower() for c in fix.affected_components):
                continue
            if rc_filter and rc_filter not in fix.root_cause_summary.lower():
                continue

            fail = failures_by_id.get(fix.failure_id)
            rc = rcs_by_id.get(fix.root_cause_id)

            add_node(
                fix.failure_id,
                "Failure",
                fail.failure_type if fail else fix.failure_type or "Failure",
                {"task_id": fix.task_id, "signature": fix.error_signature},
            )
            add_node(
                fix.root_cause_id,
                "RootCause",
                rc.summary if rc else fix.root_cause_summary or "RootCause",
                {"category": rc.category if rc else ""},
            )
            add_edge(fix.failure_id, fix.root_cause_id, "CAUSED_BY")

            add_node(
                fix.fix_id,
                "Fix",
                f"{fix.fix_id} ({fix.strategy.value}:{fix.result.value})",
                {"agent_id": fix.agent_id, "model_id": fix.model_id, "git_commit": fix.git_commit},
            )

            for comp in fix.affected_components or ["workspace"]:
                comp_id = f"COMP:{comp}"
                add_node(comp_id, "Component", comp)
                add_edge(fix.root_cause_id, comp_id, "AFFECTS_COMPONENT")
                add_edge(comp_id, fix.fix_id, "REPAIRED_BY")

            strat_id = f"STRATEGY:{fix.strategy.value}"
            add_node(strat_id, "Strategy", fix.strategy.value)
            add_edge(fix.fix_id, strat_id, "USED_STRATEGY")

            outcome_id = f"OUTCOME:{fix.result.value}"
            add_node(outcome_id, "Outcome", fix.result.value)
            add_edge(strat_id, outcome_id, "PRODUCED_OUTCOME")

            for ev_id in fix.evidence_ids:
                ev_node_id = f"EVIDENCE:{ev_id}"
                add_node(ev_node_id, "Evidence", ev_id)
                add_edge(fix.fix_id, ev_node_id, "VERIFIED_BY")
                add_edge(ev_node_id, outcome_id, "SUPPORTS_OUTCOME")

            for lesson in lessons_by_fix.get(fix.fix_id, []):
                add_node(
                    lesson.lesson_id,
                    "Lesson",
                    lesson.summary[:120],
                    {
                        "category": lesson.category.value,
                        "requires_adr": lesson.requires_adr,
                        "requires_human_approval": lesson.requires_human_approval,
                    },
                )
                add_edge(outcome_id, lesson.lesson_id, "DISTILLED_LESSON")
                add_edge(fix.fix_id, lesson.lesson_id, "PRODUCED_LESSON")

        return FixKnowledgeGraph(
            nodes=list(nodes_map.values()),
            edges=[
                FixKnowledgeGraphEdge(source_id=s, target_id=t, relation=r)
                for s, t, r in sorted(edges_set)
            ],
        )

    # ------------------------------------------------------------------
    # 6. Post-Task Governed Self-Evolution Review (Section 20)
    # ------------------------------------------------------------------
    def review_task_for_evolution(self, task_id: str) -> EvolutionReviewResult:
        """Review task failures/fixes to distill lessons without auto-altering governance."""
        task_failures = [f for f in self._repo.list_failures() if f.task_id == task_id]
        task_fixes = [f for f in self._repo.list_fixes() if f.task_id == task_id]
        existing_lessons = {
            lesson.fix_id: lesson for lesson in self._repo.list_lessons() if lesson.task_id == task_id
        }

        sig_counts = Counter(f.error_signal.error_signature for f in self._repo.list_failures())
        repeated_sigs = sorted(
            {
                f.error_signal.error_signature
                for f in task_failures
                if sig_counts[f.error_signal.error_signature] >= 2
            }
        )

        proposed: list[LessonRecord] = list(existing_lessons.values())
        for fx in task_fixes:
            if fx.fix_id in existing_lessons:
                continue
            category = self._classify_lesson_category(fx)
            summary = fx.lesson or (
                f"Strategy {fx.strategy.value} {fx.result.value} for {fx.error_signature or fx.problem[:80]}."
            )
            proposed.append(
                self.record_lesson(
                    fix=fx,
                    summary=summary,
                    category=category,
                )
            )

        return EvolutionReviewResult(
            task_id=task_id,
            failures_reviewed=len(task_failures),
            successful_fixes=sum(1 for f in task_fixes if f.result == FixOutcome.SUCCEEDED),
            failed_fixes=sum(
                1 for f in task_fixes if f.result in {FixOutcome.FAILED, FixOutcome.ROLLED_BACK}
            ),
            repeated_failure_signatures=repeated_sigs,
            proposed_lessons=proposed,
            requires_adr=any(lesson.requires_adr for lesson in proposed),
            requires_human_approval=any(lesson.requires_human_approval for lesson in proposed),
        )

    @staticmethod
    def _classify_lesson_category(fix: FixRecord) -> LessonCategory:
        blob = f"{fix.architecture_impact} {fix.security_impact} {fix.root_cause_summary}".lower()
        if "constitution" in blob or "governance" in blob or "policy" in blob:
            return LessonCategory.GOVERNANCE
        if "boundary" in blob or "architecture" in blob or fix.architecture_impact != "none":
            return LessonCategory.ARCHITECTURE
        if fix.contracts_affected:
            return LessonCategory.CONTRACT
        return LessonCategory.IMPLEMENTATION

    def format_advisory_prompt_block(self, rec: StrategyRecommendation) -> str:
        """Render a concise, token-efficient prompt advisory block when memory is activated."""
        if not rec.activated:
            return ""
        lines: list[str] = [
            "[EAOS FIX MEMORY ADVISORY — CANDIDATE KNOWLEDGE ONLY]",
            f"Recommended Strategy: {rec.recommended_strategy.value}",
            f"Rationale: {rec.rationale}",
        ]
        for warn in rec.do_not_repeat_warnings:
            lines.append(f"WARNING: {warn.message} (prior fixes: {', '.join(warn.prior_fix_ids[:3])})")
        if rec.matched_fixes:
            lines.append("Relevant Past Fixes:")
            for m in rec.matched_fixes[:3]:
                fx = m.fix
                lines.append(
                    f"- {fx.fix_id} [{fx.strategy.value} -> {fx.result.value}] "
                    f"RC: {fx.root_cause_summary[:100]} | Guidance: {fx.future_guidance[:120]}"
                )
        if rec.matched_lessons:
            lines.append("Lessons:")
            for lesson in rec.matched_lessons[:3]:
                lines.append(f"- {lesson.lesson_id} ({lesson.category.value}): {lesson.summary[:120]}")
        if rec.agent_routing_advisory:
            for adv in rec.agent_routing_advisory[:2]:
                lines.append(f"Routing Advisory: {adv}")
        lines.append(f"Authority Rule: {rec.authority_note}")
        return "\n".join(lines)

    def summarize_agent_performance(self) -> list[dict[str, Any]]:
        """Aggregate empirical repair outcomes per agent from `.eaos/` Fix Memory."""
        stats: dict[str, dict[str, Any]] = {}
        for fx in self._repo.list_fixes():
            entry = stats.setdefault(
                fx.agent_id,
                {
                    "agent_id": fx.agent_id,
                    "total_fixes": 0,
                    "succeeded": 0,
                    "failed": 0,
                    "rolled_back": 0,
                    "strategies_used": set(),
                },
            )
            entry["total_fixes"] += 1
            if fx.result == FixOutcome.SUCCEEDED:
                entry["succeeded"] += 1
            elif fx.result == FixOutcome.ROLLED_BACK:
                entry["rolled_back"] += 1
            elif fx.result == FixOutcome.FAILED:
                entry["failed"] += 1
            entry["strategies_used"].add(fx.strategy.value)

        output: list[dict[str, Any]] = []
        for agent_id in sorted(stats):
            row = stats[agent_id]
            total = int(row["total_fixes"])
            succeeded = int(row["succeeded"])
            output.append(
                {
                    "agent_id": agent_id,
                    "total_fixes": total,
                    "succeeded": succeeded,
                    "failed": int(row["failed"]),
                    "rolled_back": int(row["rolled_back"]),
                    "success_rate": round(succeeded / total, 4) if total else 0.0,
                    "strategies_used": sorted(row["strategies_used"]),
                }
            )
        return output
