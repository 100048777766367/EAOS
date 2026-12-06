"""Governed AI Agent Registry & Execution Router (ADR-0013)."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from agents.architect.worker import ArchitectWorker
from agents.ledger.quantum_agent_ledger import QuantumAgentLedger
from agents.orchestrator import AutonomousAgentSwarm
from agents.planner.worker import PlannerWorker
from agents.security.worker import SecurityWorker
from apps.api.app.container import (
    ROOT_PATH,
    agent_registry,
    fix_knowledge_service,
    policy_evaluator,
)
from packages.agent.application.use_cases import (
    ExecuteAgentLifecycleUseCase,
    TransitionLifecycleRequest,
)
from packages.agent.domain.models import AgentConfig, AIAgent
from packages.memory.domain.fix_knowledge import (
    FixHistoryQuery,
    RetrievalContext,
    RetrievalTrigger,
)

router = APIRouter(tags=["AI Agents"])

_AGENT_EXECUTION_REGO = """package eaos.agents.execution
input.prompt_non_empty == "true"
input.forbidden_pattern == "false"
"""

_FORBIDDEN_AGENT_PATTERNS: tuple[str, ...] = (
    "rm -rf",
    "drop table",
    "drop database",
    "bypass opa",
    "disable opa",
    "disable governance",
    "ignore constitution",
    "exfiltrate secret",
    "disable auth",
    "skip signature",
)

_CANONICAL_ROLES: tuple[tuple[str, str, str], ...] = (
    ("agent-architect", "Architect", "gemini-2.5-pro"),
    ("agent-planner", "Planner", "gemini-2.5-flash"),
    ("agent-security", "Security", "gemini-2.5-pro"),
    ("agent-coder", "Coder", "gemini-2.5-pro"),
    ("agent-reviewer", "Reviewer", "gemini-2.5-flash"),
    ("agent-tester", "Tester", "gemini-2.5-flash"),
    ("agent-operator", "Operator", "gemini-2.5-flash"),
)


def _ensure_canonical_agents() -> None:
    """Seed canonical EAOS agents into the shared AgentRegistryPort once."""
    for agent_id, role, model_name in _CANONICAL_ROLES:
        if agent_registry.find_by_id(agent_id) is None:
            agent_registry.register(
                AIAgent(
                    id=agent_id,
                    role=role,
                    config=AgentConfig(model_name=model_name, temperature=0.1),
                    current_state="READY",
                    lifecycle_history=["INITIALIZED", "READY"],
                )
            )


def _resolve_or_register_agent(agent_role: str) -> AIAgent:
    _ensure_canonical_agents()
    normalized = agent_role.strip() or "Architect"
    for existing in agent_registry.list_all():
        if existing.role.lower() == normalized.lower():
            return existing
    agent_id = f"agent-{normalized.lower().replace(' ', '-')}"
    return agent_registry.register(
        AIAgent(
            id=agent_id,
            role=normalized,
            config=AgentConfig(model_name="gemini-2.5-flash", temperature=0.1),
            current_state="READY",
            lifecycle_history=["INITIALIZED", "READY"],
        )
    )


class AgentExecutionRequest(BaseModel):
    """Governed agent execution request."""

    model_config = ConfigDict(frozen=True)

    prompt: str = Field(min_length=1, max_length=100_000)
    agent_role: str = "Architect"
    component: str | None = None
    has_failure_context: bool = False


class AgentExecutionResponse(BaseModel):
    """Governed agent execution response with OPA decision and cryptographic proof."""

    model_config = ConfigDict(frozen=True)

    status: str
    agent_role: str
    prompt: str
    analysis: str
    governance: str
    timestamp: float
    agent_id: str = ""
    lifecycle_state: str = "COMPLETED"
    opa_allowed: bool = True
    policy_violations: list[str] = Field(default_factory=list)
    evidence_proof: str = ""
    fix_memory_consulted: bool = False
    fix_memory_advisory: str = ""
    worker_details: dict[str, Any] = Field(default_factory=dict)


class SwarmExecutionRequest(BaseModel):
    """Request to run the governed 5-agent swarm pipeline."""

    model_config = ConfigDict(frozen=True)

    prompt: str = Field(min_length=1, max_length=100_000)
    mode: str = "AUTO"


def _evaluate_prompt_policy(prompt: str) -> tuple[bool, list[str]]:
    prompt_lower = prompt.lower()
    matched = [pat for pat in _FORBIDDEN_AGENT_PATTERNS if pat in prompt_lower]
    passed, results = policy_evaluator.compile_and_eval(
        rego_script=_AGENT_EXECUTION_REGO,
        input_payload={
            "prompt_non_empty": "true" if bool(prompt.strip()) else "false",
            "forbidden_pattern": "true" if matched else "false",
        },
    )
    violations = [r.message for r in results if not r.passed]
    if matched:
        violations.extend(f"Forbidden directive detected: '{m}'" for m in matched)
    return passed and not matched, violations


async def _run_governed_agent(
    *,
    prompt: str,
    agent_role: str,
    component: str | None = None,
    has_failure_context: bool = False,
) -> AgentExecutionResponse:
    agent = _resolve_or_register_agent(agent_role)
    lifecycle = ExecuteAgentLifecycleUseCase(agent_registry)

    opa_ok, violations = _evaluate_prompt_policy(prompt)
    if not opa_ok:
        failed_agent = lifecycle.transition_state(
            TransitionLifecycleRequest(agent_id=agent.id, target_state="FAILED")
        )
        proof = QuantumAgentLedger.generate_agent_proof(
            agent.id, action=f"denied:{prompt[:48]}"
        )
        return AgentExecutionResponse(
            status="DENIED",
            agent_role=agent.role,
            prompt=prompt,
            analysis=f"Execution blocked by OPA Constitution Guard: {'; '.join(violations)}",
            governance="DENIED_BY_OPA_CONSTITUTION_GUARD",
            timestamp=time.time(),
            agent_id=failed_agent.id,
            lifecycle_state=failed_agent.current_state,
            opa_allowed=False,
            policy_violations=violations,
            evidence_proof=proof,
            fix_memory_consulted=False,
            fix_memory_advisory="",
            worker_details={"blocked_patterns": violations},
        )

    lifecycle.transition_state(
        TransitionLifecycleRequest(agent_id=agent.id, target_state="PLANNING")
    )
    lifecycle.transition_state(
        TransitionLifecycleRequest(agent_id=agent.id, target_state="EXECUTING")
    )

    # Strict On-Demand Fix Memory gate (zero disk I/O for routine prompts)
    prompt_lower = prompt.lower()
    is_repair_prompt = has_failure_context or any(
        kw in prompt_lower
        for kw in ("fix", "error", "fail", "repair", "rollback", "incident", "bug", "sửa lỗi")
    )
    fix_consulted = False
    fix_advisory = ""
    if is_repair_prompt:
        ctx = RetrievalContext(
            triggers=(RetrievalTrigger.SIMILAR_FAILURE_SUSPECTED,),
            is_routine_chat=False,
        )
        query = FixHistoryQuery(
            component=component or "",
            free_text=prompt,
            agent_id=agent.role.upper(),
        )
        advisory = fix_knowledge_service.consult_history(query=query, context=ctx)
        fix_consulted = advisory.activated
        if advisory.activated:
            fix_advisory = fix_knowledge_service.format_advisory_prompt_block(advisory)

    role_lower = agent.role.lower()
    worker_details: dict[str, Any] = {}
    worker_ok = True
    if role_lower == "architect":
        arch_res = await ArchitectWorker(workspace_root=ROOT_PATH).execute_work(prompt)
        analysis = arch_res.summary
        worker_ok = arch_res.success
        worker_details = dict(arch_res.details)
    elif role_lower == "security":
        sec_res = await SecurityWorker(workspace_root=ROOT_PATH).execute_work(prompt)
        analysis = sec_res.summary
        worker_ok = sec_res.success
        worker_details = dict(sec_res.details)
    elif role_lower == "planner":
        plan_res = await PlannerWorker(workspace_root=ROOT_PATH).execute_work(prompt, mode="AUTO")
        analysis = plan_res.summary
        worker_ok = plan_res.success
        worker_details = {"mode": "AUTO"}
    else:
        plan_res = await PlannerWorker(workspace_root=ROOT_PATH).execute_work(prompt, mode="AUTO")
        analysis = f"[{agent.role}] {plan_res.summary}"
        worker_ok = plan_res.success
        worker_details = {"delegated_worker": "PlannerWorker", "role": agent.role}

    final_state = "COMPLETED" if worker_ok else "FAILED"
    completed_agent = lifecycle.transition_state(
        TransitionLifecycleRequest(agent_id=agent.id, target_state=final_state)
    )
    proof = QuantumAgentLedger.generate_agent_proof(
        completed_agent.id, action=f"{role_lower}:{prompt[:48]}"
    )

    return AgentExecutionResponse(
        status="SUCCESS" if worker_ok else "FAILED",
        agent_role=completed_agent.role,
        prompt=prompt,
        analysis=analysis,
        governance="COMPLIANT_WITH_ARCHITECTURE_CONSTITUTION_V3",
        timestamp=time.time(),
        agent_id=completed_agent.id,
        lifecycle_state=completed_agent.current_state,
        opa_allowed=True,
        policy_violations=[],
        evidence_proof=proof,
        fix_memory_consulted=fix_consulted,
        fix_memory_advisory=fix_advisory,
        worker_details=worker_details,
    )


@router.get("/v1/agents")
async def list_registered_agents() -> dict[str, Any]:
    """List all registered EAOS agents and their current lifecycle states."""
    _ensure_canonical_agents()
    agents = agent_registry.list_all()
    return {
        "total": len(agents),
        "agents": [a.model_dump(mode="json") for a in agents],
    }


@router.get("/v1/agents/performance")
async def get_agent_performance_metrics() -> dict[str, Any]:
    """Return historical agent repair attribution metrics from `.eaos/` Fix Memory."""
    metrics = fix_knowledge_service.summarize_agent_performance()
    return {
        "total_attributed_agents": len(metrics),
        "agents": metrics,
    }


@router.get("/v1/agents/execute", response_model=AgentExecutionResponse)
async def execute_agent_get(
    prompt: str = "Rà soát 10 Miền Năng lực trong Neo4j",
    agent_role: str = "Architect",
) -> AgentExecutionResponse:
    return await _run_governed_agent(prompt=prompt, agent_role=agent_role)


@router.post("/v1/agents/execute", response_model=AgentExecutionResponse)
async def execute_agent_post(
    req: AgentExecutionRequest,
) -> AgentExecutionResponse:
    return await _run_governed_agent(
        prompt=req.prompt,
        agent_role=req.agent_role,
        component=req.component,
        has_failure_context=req.has_failure_context,
    )


@router.post("/v1/agents/swarm/execute")
async def execute_agent_swarm(req: SwarmExecutionRequest) -> dict[str, Any]:
    """Execute the governed 5-agent AutonomousAgentSwarm pipeline with OPA gate."""
    opa_ok, violations = _evaluate_prompt_policy(req.prompt)
    if not opa_ok:
        return {
            "status": "DENIED",
            "opa_allowed": False,
            "policy_violations": violations,
            "steps": [],
        }

    swarm = AutonomousAgentSwarm(workspace_root=ROOT_PATH)
    results = await swarm.run_full_swarm(req.prompt, mode=req.mode)
    all_ok = all(r.status == "SUCCESS" for r in results)
    return {
        "status": "SUCCESS" if all_ok else "DEGRADED",
        "opa_allowed": True,
        "policy_violations": [],
        "completed_agents": len(results),
        "steps": [
            {
                "agent_role": r.agent_role.value,
                "status": r.status,
                "summary": r.summary,
                "details": r.details,
                "evidence_proof": r.evidence_proof,
            }
            for r in results
        ],
    }
