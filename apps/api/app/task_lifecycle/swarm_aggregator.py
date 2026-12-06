"""Hierarchical Map-Reduce Aggregator for parallel Swarm Worker outputs."""

from __future__ import annotations

from apps.api.app.task_lifecycle.swarm_models import (
    SwarmNodeDTO,
    SwarmNodeStatus,
)


class SwarmMapReduceAggregator:
    """Combines outputs from isolated worker nodes into a unified changeset."""

    def synthesize_results(
        self, goal: str, nodes: list[SwarmNodeDTO]
    ) -> tuple[bool, str, list[str]]:
        """Reduce all node artifacts and generate unified execution summary."""
        completed_nodes = [
            n for n in nodes if n.status == SwarmNodeStatus.COMPLETED
        ]
        failed_nodes = [n for n in nodes if n.status == SwarmNodeStatus.FAILED]

        all_artifacts: list[str] = []
        for n in completed_nodes:
            all_artifacts.extend(n.artifacts)

        unique_artifacts = list(dict.fromkeys(all_artifacts))

        if failed_nodes:
            err_details = "\n".join(
                f"- [{f.agent}]: {f.error or 'Unknown failure'}"
                for f in failed_nodes
            )
            summary = (
                f"### [SWARM MAP-REDUCE FAILED]\n"
                f"Goal: {goal}\n"
                f"Successful Nodes: {len(completed_nodes)}/{len(nodes)}\n"
                f"Failed Workers:\n{err_details}"
            )
            return False, summary, unique_artifacts

        node_summaries = "\n".join(
            f"1. **[{n.agent}]** ({n.layer_boundary}): "
            f"{n.output_summary or 'Done'}"
            for n in completed_nodes
        )

        summary = (
            f"### [SWARM MAP-REDUCE SYNTHESIS SUCCESS]\n"
            f"**Objective**: {goal}\n"
            f"**Converged Nodes**: {len(completed_nodes)}/{len(nodes)} "
            f"(100% Parallel Pass)\n\n"
            f"#### Worker Contributions:\n{node_summaries}\n\n"
            f"**Generated Artifacts ({len(unique_artifacts)})**:\n"
            + "\n".join(f"- `{art}`" for art in unique_artifacts)
        )

        return True, summary, unique_artifacts


swarm_aggregator = SwarmMapReduceAggregator()
