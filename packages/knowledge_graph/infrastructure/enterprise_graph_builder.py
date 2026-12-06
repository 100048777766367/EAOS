"""Live Enterprise Knowledge Graph Builder & Multi-Hop Lineage Engine (ADR-0015).

Projects a real, deterministic semantic graph across EAOS's authoritative sources:
  - ARCHITECTURE_CONSTITUTION.md (GLOBAL / ARCHITECTURE root)
  - Active ADRs under `docs/adr/*.md` (ARCHITECTURE)
  - Compiled Policy-as-Code manifests across 7 domains (SECURITY / POLICY)
  - Live Runtime Control Plane services from `.eaos/runtime/service-registry.json` (SERVICE / INFRASTRUCTURE)
  - Monorepo capability packages under `packages/*` (DOMAIN / COMPONENT)
  - Registered Gateway Capabilities injected via provider (CAPABILITY / API)
  - Persisted `.eaos/` Fix Memory records (INCIDENT / EVIDENCE)
  - Dynamically ingested nodes/edges stored in `KnowledgeGraphRepositoryPort`
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from packages.knowledge_graph.domain.models import (
    GraphEdge,
    GraphNode,
    KnowledgeGraphAggregate,
    NodeType,
)
from packages.knowledge_graph.domain.ports import KnowledgeGraphRepositoryPort
from packages.memory.application.fix_knowledge_service import FixKnowledgeService
from packages.policy_engine.infrastructure.policy_bundle import (
    ComputationalPolicyBundleService,
)

_ADR_ID_RE = re.compile(r"^(ADR-\d+)", re.IGNORECASE)

VALID_KNOWLEDGE_CATEGORIES: frozenset[str] = frozenset(
    {
        "SERVICE",
        "DOMAIN",
        "CAPABILITY",
        "API",
        "COMPONENT",
        "INFRASTRUCTURE",
        "SECURITY",
        "ARCHITECTURE",
        "GLOBAL",
    }
)


class EnterpriseKnowledgeGraphBuilder:
    """Materializes and queries the live EAOS Enterprise Knowledge Graph."""

    def __init__(
        self,
        *,
        root_dir: Path | None = None,
        graph_repo: KnowledgeGraphRepositoryPort | None = None,
        policy_bundle: ComputationalPolicyBundleService | None = None,
        fix_knowledge: FixKnowledgeService | None = None,
        capabilities_provider: Callable[[], list[dict[str, Any]]] | None = None,
    ) -> None:
        self.root_dir = (root_dir or Path(__file__).resolve().parents[3]).resolve()
        self._graph_repo = graph_repo
        self._policy_bundle = policy_bundle
        self._fix_knowledge = fix_knowledge
        self._capabilities_provider = capabilities_provider
        self._cached_graph: KnowledgeGraphAggregate | None = None
        self._cached_sha256: str = ""

    def sync(self, graph_id: str = "GLOBAL-GRAPH") -> KnowledgeGraphAggregate:
        """Rebuild the live Enterprise Knowledge Graph from all authoritative EAOS sources."""
        graph = KnowledgeGraphAggregate(graph_id=graph_id)
        edge_seen: set[tuple[str, str, str]] = set()

        def add_edge_unique(src: str, dst: str, rel: str) -> None:
            key = (src, dst, rel)
            if key in edge_seen:
                return
            edge_seen.add(key)
            eid = f"EDGE-{hashlib.sha256(f'{src}|{rel}|{dst}'.encode()).hexdigest()[:10]}"
            graph.add_edge(
                GraphEdge(
                    edge_id=eid,
                    source_node_id=src,
                    target_node_id=dst,
                    relationship_type=rel,
                )
            )

        # 1. Supreme Constitution Root Node
        const_path = self.root_dir / "ARCHITECTURE_CONSTITUTION.md"
        const_hash = (
            hashlib.sha256(const_path.read_bytes()).hexdigest()[:16]
            if const_path.is_file()
            else "missing"
        )
        graph.add_node(
            GraphNode(
                node_id="CONSTITUTION-V3",
                node_type=NodeType.CONCEPT,
                label="EAOS Architecture Constitution v3.0",
                properties={
                    "category": "GLOBAL",
                    "secondary_category": "ARCHITECTURE",
                    "present": const_path.is_file(),
                    "sha256_prefix": const_hash,
                },
            )
        )

        # 2. Active ADRs (`docs/adr/*.md`)
        adr_dir = self.root_dir / "docs" / "adr"
        if adr_dir.is_dir():
            for adr_file in sorted(adr_dir.glob("*.md")):
                m = _ADR_ID_RE.match(adr_file.stem)
                adr_id = m.group(1).upper() if m else adr_file.stem.upper()
                title = self._extract_markdown_title(adr_file) or adr_file.stem
                graph.add_node(
                    GraphNode(
                        node_id=adr_id,
                        node_type=NodeType.ARTIFACT,
                        label=title,
                        properties={
                            "category": "ARCHITECTURE",
                            "file_path": adr_file.relative_to(self.root_dir).as_posix(),
                            "kind": "ADR",
                        },
                    )
                )
                add_edge_unique("CONSTITUTION-V3", adr_id, "GOVERNS_DECISION")

        # 3. Live Runtime Services (`.eaos/runtime/service-registry.json`)
        service_ids: list[str] = []
        svc_reg_path = self.root_dir / ".eaos" / "runtime" / "service-registry.json"
        if svc_reg_path.is_file() and svc_reg_path.stat().st_size > 0:
            try:
                raw = json.loads(svc_reg_path.read_text(encoding="utf-8"))
                items = raw.get("items") or raw.get("services") or []
                if isinstance(items, list):
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        sid = str(item.get("service_id", "")).strip()
                        if not sid:
                            continue
                        node_id = f"SVC:{sid}"
                        service_ids.append(node_id)
                        graph.add_node(
                            GraphNode(
                                node_id=node_id,
                                node_type=NodeType.SERVICE,
                                label=str(item.get("name", sid)),
                                properties={
                                    "category": "SERVICE",
                                    "secondary_category": "INFRASTRUCTURE",
                                    "status": str(item.get("status", "RUNNING")),
                                    "owner": str(item.get("owner", "")),
                                    "endpoint": str(item.get("endpoint", "")),
                                },
                            )
                        )
                        add_edge_unique("CONSTITUTION-V3", node_id, "GOVERNS_SERVICE")
            except Exception:
                pass

        gateway_node = (
            "SVC:eaos-api-gateway"
            if "SVC:eaos-api-gateway" in service_ids
            else (service_ids[0] if service_ids else "CONSTITUTION-V3")
        )

        # 4. Compiled Policy-as-Code Manifests (7 YAML domains + Rego)
        policy_service = self._policy_bundle or ComputationalPolicyBundleService(
            root_dir=self.root_dir
        )
        bundle = policy_service.get_bundle_summary()
        for ypol in bundle.yaml_policies:
            node_id = f"POL:{ypol.policy_id}"
            graph.add_node(
                GraphNode(
                    node_id=node_id,
                    node_type=NodeType.POLICY,
                    label=ypol.name,
                    properties={
                        "category": "SECURITY",
                        "policy_domain": ypol.category,
                        "version": ypol.version,
                        "rules_count": ypol.rules_count,
                        "file_path": ypol.file_path,
                    },
                )
            )
            add_edge_unique("CONSTITUTION-V3", node_id, "DEFINES_POLICY")
            add_edge_unique(node_id, gateway_node, "ENFORCED_ON")

        for rpol in bundle.rego_policies:
            node_id = f"REGO:{rpol.policy_name}"
            graph.add_node(
                GraphNode(
                    node_id=node_id,
                    node_type=NodeType.POLICY,
                    label=f"OPA Rego: {rpol.package_name}",
                    properties={
                        "category": "SECURITY",
                        "policy_domain": rpol.category,
                        "package_name": rpol.package_name,
                        "file_path": rpol.file_path,
                    },
                )
            )
            add_edge_unique("CONSTITUTION-V3", node_id, "DEFINES_REGO_POLICY")
            add_edge_unique(node_id, gateway_node, "GUARDS_INGRESS")

        # 5. Monorepo Domain Packages (`packages/*`)
        packages_dir = self.root_dir / "packages"
        if packages_dir.is_dir():
            for pkg in sorted(packages_dir.iterdir()):
                if not pkg.is_dir() or pkg.name.startswith((".", "_")):
                    continue
                node_id = f"PKG:{pkg.name}"
                has_domain = (pkg / "domain").is_dir()
                graph.add_node(
                    GraphNode(
                        node_id=node_id,
                        node_type=NodeType.CONCEPT,
                        label=f"Domain Package: packages/{pkg.name}",
                        properties={
                            "category": "DOMAIN",
                            "secondary_category": "COMPONENT",
                            "hexagonal_domain": has_domain,
                            "package_name": pkg.name,
                        },
                    )
                )
                add_edge_unique(gateway_node, node_id, "COMPOSES_DOMAIN")

        # 6. Registered Gateway Capabilities (injected from apps/api without boundary leak)
        if self._capabilities_provider is not None:
            try:
                caps = self._capabilities_provider()
            except Exception:
                caps = []
            for cap in caps:
                cid = str(cap.get("capability_id", "")).strip()
                if not cid:
                    continue
                node_id = f"CAP:{cid}"
                endpoints = cap.get("endpoints", [])
                ep_count = len(endpoints) if isinstance(endpoints, list) else 0
                graph.add_node(
                    GraphNode(
                        node_id=node_id,
                        node_type=NodeType.CAPABILITY,
                        label=str(cap.get("name", cid)),
                        properties={
                            "category": "CAPABILITY",
                            "secondary_category": "API",
                            "status": str(cap.get("status", "available")),
                            "owner": str(cap.get("owner", "")),
                            "endpoints_count": ep_count,
                        },
                    )
                )
                add_edge_unique(gateway_node, node_id, "EXPOSES_CAPABILITY")
                deps = cap.get("dependencies", [])
                if isinstance(deps, list):
                    for dep in deps:
                        dep_str = str(dep).strip()
                        if dep_str:
                            add_edge_unique(node_id, f"CAP:{dep_str}", "DEPENDS_ON")

        # 7. Persisted `.eaos/` Fix Memory Records (Incidents & Evidence)
        if self._fix_knowledge is not None:
            for fx in self._fix_knowledge.repository.list_fixes():
                fix_node_id = f"FIX:{fx.fix_id}"
                graph.add_node(
                    GraphNode(
                        node_id=fix_node_id,
                        node_type=NodeType.EVIDENCE,
                        label=f"{fx.fix_id}: {fx.strategy.value} ({fx.result.value})",
                        properties={
                            "category": "INFRASTRUCTURE",
                            "secondary_category": "COMPONENT",
                            "strategy": fx.strategy.value,
                            "result": fx.result.value,
                            "task_id": fx.task_id,
                        },
                    )
                )
                add_edge_unique(fix_node_id, gateway_node, "REPAIR_EVIDENCE_FOR")

        # 8. Merge dynamically ingested nodes & edges stored in repository
        if self._graph_repo is not None:
            persisted = self._graph_repo.get_graph(graph_id)
            if persisted is not None:
                for nid, node in persisted.nodes.items():
                    if nid not in graph.nodes:
                        graph.add_node(node)
                for edge in persisted.edges:
                    add_edge_unique(
                        edge.source_node_id,
                        edge.target_node_id,
                        edge.relationship_type,
                    )

        # Compute deterministic graph SHA-256 digest
        sig_lines = sorted(graph.nodes.keys()) + sorted(
            f"{e.source_node_id}->{e.relationship_type}->{e.target_node_id}"
            for e in graph.edges
        )
        self._cached_sha256 = hashlib.sha256("\n".join(sig_lines).encode("utf-8")).hexdigest()
        self._cached_graph = graph
        return graph

    def get_graph(self, graph_id: str = "GLOBAL-GRAPH") -> KnowledgeGraphAggregate:
        """Return live Knowledge Graph (syncing lazily or merging custom graph_id)."""
        if self._cached_graph is None or graph_id != self._cached_graph.graph_id:
            if graph_id == "GLOBAL-GRAPH":
                return self.sync("GLOBAL-GRAPH")
            # For custom graph IDs, return stored custom graph if present, else GLOBAL view
            if self._graph_repo is not None:
                custom = self._graph_repo.get_graph(graph_id)
                if custom is not None and custom.nodes:
                    return custom
            base = self._cached_graph or self.sync("GLOBAL-GRAPH")
            return KnowledgeGraphAggregate(
                graph_id=graph_id,
                nodes=dict(base.nodes),
                edges=list(base.edges),
                updated_at=base.updated_at,
            )
        # Always overlay newly ingested dynamic nodes from repository
        if self._graph_repo is not None:
            persisted = self._graph_repo.get_graph(graph_id)
            if persisted is not None and (
                any(nid not in self._cached_graph.nodes for nid in persisted.nodes)
                or len(persisted.edges) > 0
            ):
                return self.sync(graph_id)
        return self._cached_graph

    @staticmethod
    def serialize_node(node: GraphNode) -> dict[str, Any]:
        return {
            "id": node.node_id,
            "name": node.label,
            "type": node.node_type.name,
            "category": str(node.properties.get("category", node.node_type.name)),
            "properties": dict(node.properties),
        }

    @staticmethod
    def serialize_edge(edge: GraphEdge) -> dict[str, Any]:
        return {
            "id": edge.edge_id,
            "source": edge.source_node_id,
            "target": edge.target_node_id,
            "type": edge.relationship_type,
        }

    def get_topology_payload(self, graph_id: str = "GLOBAL-GRAPH") -> dict[str, Any]:
        graph = self.get_graph(graph_id)
        nodes = [self.serialize_node(n) for n in graph.nodes.values()]
        rels = [self.serialize_edge(e) for e in graph.edges]
        return {
            "status": "ACTIVE",
            "graph_id": graph.graph_id,
            "graph_sha256": self._cached_sha256,
            "nodes": nodes,
            "relationships": rels,
            "node_count": len(nodes),
            "relationship_count": len(rels),
        }

    def get_nodes_by_category(self, category: str) -> list[dict[str, Any]]:
        cat_upper = category.strip().upper()
        graph = self.get_graph("GLOBAL-GRAPH")
        matched: list[dict[str, Any]] = []
        for node in graph.nodes.values():
            primary = str(node.properties.get("category", "")).upper()
            secondary = str(node.properties.get("secondary_category", "")).upper()
            ntype = node.node_type.name.upper()
            if cat_upper in {primary, secondary, ntype}:
                matched.append(self.serialize_node(node))
        return matched

    def get_lineage(self, node_id: str, depth: int = 1) -> dict[str, Any]:
        """Compute multi-hop upstream & downstream BFS lineage for `node_id`."""
        bounded_depth = max(1, min(depth, 5))
        graph = self.get_graph("GLOBAL-GRAPH")

        # Support case-insensitive or unprefixed match (e.g. `ADR-0014`, `eaos-api-gateway`)
        resolved_id = node_id
        if resolved_id not in graph.nodes:
            target_lower = node_id.lower()
            for candidate in graph.nodes:
                if candidate.lower() == target_lower or candidate.lower().endswith(
                    f":{target_lower}"
                ):
                    resolved_id = candidate
                    break

        if resolved_id not in graph.nodes:
            return {
                "node_id": node_id,
                "depth": bounded_depth,
                "found": False,
                "nodes": [{"id": node_id, "found": False}],
                "relationships": [],
            }

        adjacency: dict[str, list[GraphEdge]] = {}
        for edge in graph.edges:
            adjacency.setdefault(edge.source_node_id, []).append(edge)
            adjacency.setdefault(edge.target_node_id, []).append(edge)

        visited_nodes: set[str] = {resolved_id}
        visited_edges: dict[str, GraphEdge] = {}
        queue: deque[tuple[str, int]] = deque([(resolved_id, 0)])

        while queue:
            curr_id, curr_depth = queue.popleft()
            if curr_depth >= bounded_depth:
                continue
            for edge in adjacency.get(curr_id, []):
                visited_edges[edge.edge_id] = edge
                neighbor = (
                    edge.target_node_id
                    if edge.source_node_id == curr_id
                    else edge.source_node_id
                )
                if neighbor not in visited_nodes and neighbor in graph.nodes:
                    visited_nodes.add(neighbor)
                    queue.append((neighbor, curr_depth + 1))

        return {
            "node_id": resolved_id,
            "depth": bounded_depth,
            "found": True,
            "nodes": [self.serialize_node(graph.nodes[nid]) for nid in sorted(visited_nodes)],
            "relationships": [
                self.serialize_edge(e) for e in visited_edges.values()
            ],
        }

    def get_health(self) -> dict[str, Any]:
        """Compute empirical Knowledge Graph health from live nodes, edges, and coverage."""
        graph = self.get_graph("GLOBAL-GRAPH")
        node_count = len(graph.nodes)
        edge_count = len(graph.edges)
        adr_count = sum(1 for nid in graph.nodes if nid.startswith("ADR-"))
        policy_count = sum(
            1 for nid in graph.nodes if nid.startswith(("POL:", "REGO:"))
        )
        service_count = sum(1 for nid in graph.nodes if nid.startswith("SVC:"))
        domain_count = sum(1 for nid in graph.nodes if nid.startswith("PKG:"))
        constitution_ok = (
            "CONSTITUTION-V3" in graph.nodes
            and bool(graph.nodes["CONSTITUTION-V3"].properties.get("present", False))
        )

        checks = [
            constitution_ok,
            adr_count >= 1,
            policy_count >= 1,
            domain_count >= 1,
            edge_count >= 1,
        ]
        score = round((sum(1 for c in checks if c) / len(checks)) * 100.0, 2)
        return {
            "status": "ok" if score >= 80.0 else "unhealthy",
            "score": score,
            "node_count": node_count,
            "relationship_count": edge_count,
            "adr_count": adr_count,
            "policy_count": policy_count,
            "service_count": service_count,
            "domain_count": domain_count,
            "graph_sha256": self._cached_sha256,
        }

    @staticmethod
    def _extract_markdown_title(path: Path) -> str:
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:15]:
                stripped = line.strip()
                if stripped.startswith("# "):
                    return stripped[2:].strip()
        except Exception:
            pass
        return ""
