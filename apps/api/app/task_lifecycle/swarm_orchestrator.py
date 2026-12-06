"""Asynchronous Swarm DAG Orchestrator with parallel dispatch and WAL tracing."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from apps.api.app.task_lifecycle.ai_dispatcher import dispatch_live_ai
from apps.api.app.task_lifecycle.swarm_aggregator import (
    SwarmMapReduceAggregator,
    swarm_aggregator,
)
from apps.api.app.task_lifecycle.swarm_models import (
    AgentSpecialization,
    SwarmDagExecutionDTO,
    SwarmNodeDTO,
    SwarmNodeStatus,
)
from apps.api.app.task_lifecycle.wal_ledger import (
    WalLedgerService,
    wal_ledger_service,
)


class SwarmDagOrchestrator:
    """Deconstructs goals into DAGs and orchestrates parallel workers."""

    def __init__(
        self,
        ledger: WalLedgerService | None = None,
        aggregator: SwarmMapReduceAggregator | None = None,
    ) -> None:
        self._ledger = ledger or wal_ledger_service
        self._aggregator = aggregator or swarm_aggregator
        self._active_dags: dict[str, SwarmDagExecutionDTO] = {}
        self._lock = asyncio.Lock()

    def build_standard_dag(
        self, task_id: str, goal: str
    ) -> SwarmDagExecutionDTO:
        """Construct canonical 4-node governed Enterprise Architecture DAG."""
        nodes: list[SwarmNodeDTO] = [
            SwarmNodeDTO(
                node_id="node_domain",
                name="Domain Entity & Pure Invariants",
                agent=AgentSpecialization.CODER_DOMAIN,
                layer_boundary="eaos.core.domain",
                dependencies=[],
            ),
            SwarmNodeDTO(
                node_id="node_adapter",
                name="Repository & Framework Ports/Adapters",
                agent=AgentSpecialization.CODER_ADAPTER,
                layer_boundary="eaos.adapters.infra",
                dependencies=["node_domain"],
            ),
            SwarmNodeDTO(
                node_id="node_verifier",
                name="PyTest Suite & Edge Case Assertion",
                agent=AgentSpecialization.TEST_VERIFIER,
                layer_boundary="eaos.tests.unit",
                dependencies=["node_domain"],
            ),
            SwarmNodeDTO(
                node_id="node_security",
                name="OPA Rego & Architecture Compliance Gate",
                agent=AgentSpecialization.SECURITY_AUDITOR,
                layer_boundary="eaos.governance.policy",
                dependencies=["node_adapter", "node_verifier"],
            ),
        ]
        edges: list[dict[str, Any]] = [
            {"source": "node_domain", "target": "node_adapter"},
            {"source": "node_domain", "target": "node_verifier"},
            {"source": "node_adapter", "target": "node_security"},
            {"source": "node_verifier", "target": "node_security"},
        ]
        dag = SwarmDagExecutionDTO(
            task_id=task_id,
            goal=goal,
            nodes=nodes,
            steps=nodes,
            edges=edges,
            total_nodes=len(nodes),
            completed_nodes=0,
            is_converged=False,
        )
        self._active_dags[task_id] = dag
        return dag

    def get_dag(self, task_id: str) -> SwarmDagExecutionDTO | None:
        return self._active_dags.get(task_id)

    async def execute_swarm_dag(
        self, task_id: str, goal: str
    ) -> tuple[bool, str, list[str]]:
        dag = self.build_standard_dag(task_id, goal)

        await self._ledger.record_transition(
            task_id=task_id,
            event_type="SWARM_DAG_INITIATED",
            from_stage="PLANNING",
            to_stage="EXECUTING",
            agent_id="ARCHITECT_LEAD",
            payload_summary=f"Swarm DAG created with {dag.total_nodes} nodes",
        )

        node_map: dict[str, SwarmNodeDTO] = {n.node_id: n for n in dag.nodes}
        completed_set: set[str] = set()

        while len(completed_set) < len(node_map):
            ready_nodes = [
                n
                for n in node_map.values()
                if n.status == SwarmNodeStatus.PENDING
                and all(dep in completed_set for dep in n.dependencies)
            ]
            if not ready_nodes:
                break

            tasks = [
                self._execute_node(task_id, n, goal) for n in ready_nodes
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for node_res in results:
                if isinstance(node_res, SwarmNodeDTO):
                    node_map[node_res.node_id] = node_res
                    if node_res.status == SwarmNodeStatus.COMPLETED:
                        completed_set.add(node_res.node_id)

        all_nodes = list(node_map.values())
        success, summary, artifacts = self._aggregator.synthesize_results(
            goal, all_nodes
        )
        completed_count = sum(
            1 for n in all_nodes if n.status == SwarmNodeStatus.COMPLETED
        )
        now = datetime.now(UTC)

        edges: list[dict[str, Any]] = [
            {"source": "node_domain", "target": "node_adapter"},
            {"source": "node_domain", "target": "node_verifier"},
            {"source": "node_adapter", "target": "node_security"},
            {"source": "node_verifier", "target": "node_security"},
        ]

        updated_dag = SwarmDagExecutionDTO(
            task_id=task_id,
            goal=goal,
            nodes=all_nodes,
            steps=all_nodes,
            edges=edges,
            total_nodes=len(all_nodes),
            completed_nodes=completed_count,
            is_converged=success,
            map_reduce_summary=summary,
            synthesized_at=now,
        )
        self._active_dags[task_id] = updated_dag

        await self._ledger.record_transition(
            task_id=task_id,
            event_type="SWARM_MAP_REDUCE_COMPLETED",
            from_stage="EXECUTING",
            to_stage="VERIFYING" if success else "FAILED",
            agent_id="MAP_REDUCE_SYNTHESIZER",
            payload_summary=(
                f"Swarm converged {completed_count}/{len(all_nodes)} nodes"
            ),
        )

        return success, summary, artifacts

    async def _execute_node(
        self, task_id: str, node: SwarmNodeDTO, goal: str
    ) -> SwarmNodeDTO:
        start_time = datetime.now(UTC)
        await self._ledger.record_transition(
            task_id=task_id,
            event_type="SWARM_NODE_STARTED",
            from_stage="EXECUTING",
            to_stage="EXECUTING",
            agent_id=node.agent.value,
            payload_summary=f"Worker {node.name} started",
        )

        prompt = (
            f"Role: {node.agent.value}\n"
            f"Boundary: {node.layer_boundary}\n"
            f"Subtask: {node.name}\n"
            f"Goal: {goal}"
        )

        try:
            out = await asyncio.to_thread(
                dispatch_live_ai, prompt, node.agent.value, None
            )
            finish_time = datetime.now(UTC)

            completed = SwarmNodeDTO(
                node_id=node.node_id,
                name=node.name,
                agent=node.agent,
                layer_boundary=node.layer_boundary,
                dependencies=node.dependencies,
                status=SwarmNodeStatus.COMPLETED,
                started_at=start_time,
                completed_at=finish_time,
                output_summary=out[:200] if out else "Success",
                artifacts=[f"{node.node_id}_patch.py"],
            )

            await self._ledger.record_transition(
                task_id=task_id,
                event_type="SWARM_NODE_COMPLETED",
                from_stage="EXECUTING",
                to_stage="EXECUTING",
                agent_id=node.agent.value,
                payload_summary=f"Worker {node.name} finished",
            )
            return completed

        except Exception as exc:
            finish_time = datetime.now(UTC)
            return SwarmNodeDTO(
                node_id=node.node_id,
                name=node.name,
                agent=node.agent,
                layer_boundary=node.layer_boundary,
                dependencies=node.dependencies,
                status=SwarmNodeStatus.FAILED,
                started_at=start_time,
                completed_at=finish_time,
                error=str(exc),
            )


swarm_orchestrator = SwarmDagOrchestrator()
