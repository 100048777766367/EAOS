"""Application service converting Reflection diagnoses into structured Experiences."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from packages.learning.domain.models import (
    AntiPattern,
    Experience,
    Heuristic,
    Lesson,
    Pattern,
)
from packages.learning.domain.ports import ExperienceRepository
from packages.reflection.domain.ports import ReflectionRepository

_KNOWLEDGE_TEMPLATES: dict[str, tuple[tuple[str, str], tuple[str, str], tuple[str, str], tuple[str, str]]] = {
    "BoundaryViolation": (
        (
            "Never allow inner Domain/Kernel layers to import outer Infrastructure adapters.",
            "Invert dependencies through explicit Protocols (Ports & Adapters).",
        ),
        (
            "Hexagonal Boundary Protection",
            "Isolate domain models behind strict Port interfaces verified by DXS AST checks.",
        ),
        (
            "Infrastructure Leak in Domain",
            "Tightly couples core domain logic to volatile external libraries.",
        ),
        (
            "Block any Domain import referencing sqlalchemy, fastapi, or apps.* during AST verification.",
            "CI/CD & DXS ArchitectureChecker",
        ),
    ),
    "LatencyDegradation": (
        (
            "Hot gateway paths must stay non-blocking and avoid unindexed synchronous I/O.",
            "Profile critical path latency and leverage Splay cache / async I/O.",
        ),
        (
            "Bounded Latency Telemetry Guard",
            "Trigger reflection and adaptive throttling when endpoint latency breaches SLA.",
        ),
        (
            "Unbounded Synchronous I/O on Event Loop",
            "Starves concurrent ASGI requests and spikes p99 response latency.",
        ),
        (
            "Offload CPU or filesystem scans via asyncio.to_thread and enforce response budgets.",
            "API Gateway & Telemetry Fitness Bridge",
        ),
    ),
    "MemoryPressure": (
        (
            "In-memory caches and registries require explicit capacity caps and deterministic eviction.",
            "Audit max_capacity bounds on Splay caches and in-memory stores.",
        ),
        (
            "Bounded Capacity Cache Eviction",
            "Enforce deterministic upper limits with O(log n) eviction on hot caches.",
        ),
        (
            "Unbounded In-Memory Accumulation",
            "Causes progressive heap growth and eventual OOM crashes.",
        ),
        (
            "Require explicit max_capacity on every cache or ring buffer in container.py.",
            "Memory & Runtime Governance",
        ),
    ),
    "SecurityPolicyViolation": (
        (
            "Every privileged agent and control-plane mutation must pass OPA Rego verification first.",
            "Enforce fail-closed OPA policy evaluation and record audit ledger receipts.",
        ),
        (
            "Fail-Closed OPA Constitutional Guard",
            "Deny execution immediately whenever policy verification fails or forbidden patterns appear.",
        ),
        (
            "Unverified Execution Bypass",
            "Allows unauthenticated or policy-violating mutations to corrupt system state.",
        ),
        (
            "Never accept hardcoded allow=True responses; always evaluate compiled Rego rules.",
            "Security Board & Gateway Routers",
        ),
    ),
    "RuntimeRegistryDrift": (
        (
            "Control-plane files in .eaos/runtime/ must be atomically written and SHA-256 verified.",
            "Trigger RuntimeControlPlaneService.reconcile_and_recover() on checksum drift.",
        ),
        (
            "Atomic SHA-256 Signed Registry Materialization",
            "Persist runtime state via atomic rename with deterministic checksum verification.",
        ),
        (
            "Stale Placeholder Registry Files",
            "Causes observability dashboards and digital twins to diverge from live runtime truth.",
        ),
        (
            "Re-verify .eaos/runtime/*.json on startup and after router topology changes.",
            "Runtime Control Plane",
        ),
    ),
    "VerificationFailure": (
        (
            "Consult Fix Memory Do-Not-Repeat warnings before re-attempting a failed repair strategy.",
            "Escalate from PATCH to REFACTOR/RECOVER when historical attempts failed.",
        ),
        (
            "Closed-Loop Evidence-Backed Self-Healing",
            "Bind every repair attempt to failure IDs, verification evidence, and atomic rollback.",
        ),
        (
            "Blind Retry of Failed Patch Strategy",
            "Wastes compute cycles and risks compounding codebase corruption.",
        ),
        (
            "Require new diagnostic evidence before overriding a Do-Not-Repeat advisory.",
            "Autonomous SWE & Self-Healing Loop",
        ),
    ),
}


class IngestLearningUseCase:
    """Application Service distilling Reflection reports into structured Experiences."""

    def __init__(
        self,
        exp_repo: ExperienceRepository,
        reflection_repo: ReflectionRepository,
    ) -> None:
        self.exp_repo = exp_repo
        self.reflection_repo = reflection_repo

    def execute(self, reflection_id: str) -> Experience:
        report = self.reflection_repo.find_by_id(reflection_id)
        if not report:
            raise ValueError(f"Reflection report '{reflection_id}' not found.")

        exp_id = f"EXP-{uuid.uuid4().hex[:6].upper()}"
        lessons: list[Lesson] = []
        patterns: list[Pattern] = []
        anti_patterns: list[AntiPattern] = []
        heuristics: list[Heuristic] = []

        for idx, rc in enumerate(report.root_causes, start=1):
            tpl = _KNOWLEDGE_TEMPLATES.get(rc.type)
            if tpl is not None:
                (takeaway, action_item), (p_name, p_desc), (ap_name, ap_reason), (rule, scope) = tpl
            else:
                takeaway = f"Address root cause '{rc.type}': {rc.description}"
                action_item = (
                    report.recommendations[0].action
                    if report.recommendations
                    else "Verify fix and record regression test."
                )
                p_name = f"Resilient Handling for {rc.type}"
                p_desc = f"Detect, diagnose, and verify remediation for {rc.type}."
                ap_name = f"Unchecked {rc.type}"
                ap_reason = "Recurring unverified failures degrade enterprise architecture fitness."
                rule = f"Monitor {report.subject} and verify remediation whenever {rc.type} occurs."
                scope = "Autonomous Reflection & Verification"

            lessons.append(Lesson(id=f"L-{idx:02d}", takeaway=takeaway, action_item=action_item))
            patterns.append(Pattern(id=f"PT-{idx:02d}", name=p_name, description=p_desc))
            anti_patterns.append(
                AntiPattern(id=f"AP-{idx:02d}", name=ap_name, avoid_reason=ap_reason)
            )
            heuristics.append(
                Heuristic(id=f"H-{idx:02d}", rule_of_thumb=rule, applicability=scope)
            )

        exp = Experience(
            id=exp_id,
            reflection_id=reflection_id,
            title=f"Experience distilled from {report.subject} ({report.trigger[:60]})",
            lessons=lessons,
            patterns=patterns,
            anti_patterns=anti_patterns,
            heuristics=heuristics,
            created_at=datetime.now(UTC),
        )
        return self.exp_repo.save(exp)
