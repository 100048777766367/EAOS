"""Governance and Fitness Compiler Router."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter

from apps.api.app.container import (
    ROOT_PATH,
    knowledge_repo,
    local_rules_evaluator,
    policy_bundle_service,
    policy_evaluator,
)
from apps.api.app.dto.api_response_dto import RegoEvalRequest
from kernel.governance.constitution_amendment import (
    AmendmentDeliberationReport,
    AmendmentProposal,
    ConstitutionalAmendmentCouncil,
    ConstitutionalAmendmentEngine,
    CouncilCompositionDTO,
)
from kernel.governance.zkp_merkle import MerkleBlockProof, MerkleLedgerVerifier
from packages.governance.adapters.federated_boards_adapter import (
    FederatedGovernanceBoardsAdapter,
)
from packages.governance.domain.governance_boards import BoardAuditReportDTO
from packages.policy_engine.infrastructure.policy_bundle import (
    PolicyBundleSummaryDTO,
    PolicyDecisionDTO,
)
from tools.graph.system_integration_auditor import (
    DirectoryConnectivityDTO,
    SystemIntegrationAuditor,
)
from tools.validate.pre_commit_hook import PreCommitASTHookEngine

router = APIRouter(prefix="/governance", tags=["Governance"])
integration_auditor = SystemIntegrationAuditor(ROOT_PATH)

_DEFAULT_OPA_POLICY = """package eaos.governance.default
input.denied == "false"
"""


def _render_tree_mermaid(tree: Any) -> str:
    lines = ["graph TD"]
    if not isinstance(tree, dict) or not tree:
        lines.append("  Root[EmptyKnowledgeTree]")
        return "\n".join(lines)

    def _walk(node: dict[str, Any], parent_id: str | None) -> None:
        node_key = str(node.get("key") or node.get("id") or "Node").replace(" ", "_")
        if parent_id is not None:
            lines.append(f"  {parent_id} --> {node_key}")
        else:
            lines.append(f"  {node_key}[{node_key}]")
        for child_field in ("left", "right"):
            child = node.get(child_field)
            if isinstance(child, dict):
                _walk(child, node_key)

    _walk(tree, None)
    return "\n".join(lines)


@router.get("/splay-tree")
async def get_splay_tree_layout() -> dict[str, Any]:
    return {"status": "ACTIVE", "root": knowledge_repo.get_tree_layout()}


@router.get("/splay-tree/mermaid")
async def get_splay_tree_mermaid() -> dict[str, Any]:
    layout = knowledge_repo.get_tree_layout()
    return {"status": "ACTIVE", "mermaid": _render_tree_mermaid(layout)}


@router.get("/boards/audit", response_model=BoardAuditReportDTO)
async def audit_federated_governance_boards() -> BoardAuditReportDTO:
    """Audit all 11 Federated Governance Boards against live workspace evidence."""
    adapter = FederatedGovernanceBoardsAdapter(root_dir=ROOT_PATH)
    return adapter.audit_all_boards()


@router.get("/policies", response_model=PolicyBundleSummaryDTO)
async def get_compiled_policy_bundle() -> PolicyBundleSummaryDTO:
    """Return the live compiled Computational Governance Policy Bundle (7 domains + Rego)."""
    return policy_bundle_service.get_bundle_summary()


@router.post("/policy/reload")
async def reload_policies() -> dict[str, Any]:
    """Hot-reload and re-hash all YAML and OPA Rego policy manifests from `policies/`."""
    summary = policy_bundle_service.reload()
    return {
        "status": "RELOADED",
        "bundle_sha256": summary.bundle_sha256,
        "reload_count": summary.reload_count,
        "total_yaml_policies": summary.total_yaml_policies,
        "total_rego_policies": summary.total_rego_policies,
        "total_rules": summary.total_rules,
        "categories_covered": summary.categories_covered,
    }


@router.post("/policies/evaluate/{policy_name}", response_model=PolicyDecisionDTO)
async def evaluate_compiled_policy(
    policy_name: str,
    payload: dict[str, Any],
) -> PolicyDecisionDTO:
    """Evaluate a named compiled `.rego` policy (e.g. `rbac`, `zero_trust`) or domain YAML policy."""
    return policy_bundle_service.evaluate_named_policy(policy_name, payload)


@router.get("/rules/evaluate")
async def evaluate_operational_rules() -> dict[str, Any]:
    """Evaluate all discovered local operational rules under `rules/` across 8 categories."""
    results = local_rules_evaluator.evaluate_all()
    passed = sum(1 for r in results if r.passed)
    return {
        "total_rules": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "all_passed": passed == len(results),
        "results": [r.model_dump(mode="json") for r in results],
    }


@router.post("/opa/evaluate")
async def evaluate_opa_policy(payload: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    raw_script = payload.get("rego_script")
    rego_script = (
        raw_script
        if isinstance(raw_script, str) and raw_script.strip()
        else _DEFAULT_OPA_POLICY
    )
    eval_input: dict[str, Any] = dict(payload)
    if "denied" not in eval_input:
        eval_input["denied"] = "true" if payload.get("allow") is False else "false"
    else:
        eval_input["denied"] = "true" if str(eval_input["denied"]).lower() == "true" else "false"

    passed, results = policy_evaluator.compile_and_eval(
        rego_script=rego_script,
        input_payload=eval_input,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "allow": passed,
        "result": "allowed" if passed else "denied",
        "metrics": {
            "evaluation_time_ms": elapsed_ms,
            "rules_evaluated": len(results),
        },
        "violations": [r.message for r in results if not r.passed],
        "payload": payload,
    }


@router.get("/topology/audit", response_model=DirectoryConnectivityDTO)
async def audit_system_topology_connectivity() -> DirectoryConnectivityDTO:
    return integration_auditor.audit_topological_connectivity()


@router.post("/rego/compile-eval")
async def compile_eval_rego(
    request: RegoEvalRequest | dict[str, Any],
) -> dict[str, Any]:
    script = (
        str(request.get("rego_script", "")) if isinstance(request, dict) else request.rego_script
    )
    payload = request.get("payload", {}) if isinstance(request, dict) else request.payload
    passed, results = policy_evaluator.compile_and_eval(rego_script=script, input_payload=payload)
    return {"passed": passed, "results": [r.model_dump() for r in results]}


@router.post("/ledger/verify-merkle", response_model=MerkleBlockProof)
async def verify_ledger_merkle() -> MerkleBlockProof:
    verifier = MerkleLedgerVerifier()
    return verifier.verify_ledger_integrity(ledger_path="runtime/traces/audit_ledger.jsonl")


@router.post("/constitution/install-hook")
async def install_constitution_pre_commit_hook() -> Any:
    engine = PreCommitASTHookEngine()
    return engine.install_git_hook(repo_root=str(ROOT_PATH))


@router.get("/constitution/council", response_model=CouncilCompositionDTO)
async def get_constitutional_council() -> CouncilCompositionDTO:
    """Return the 5-Board Constitutional Amendment Council charter and recent proceedings."""
    council = ConstitutionalAmendmentCouncil(root_dir=ROOT_PATH)
    return council.get_composition()


@router.post(
    "/constitution/council/deliberate",
    response_model=AmendmentDeliberationReport,
)
async def deliberate_constitutional_amendment(
    proposal: AmendmentProposal,
) -> AmendmentDeliberationReport:
    """Convene the Constitutional Amendment Council (5 Boards + OPA + BFT Synod)."""
    council = ConstitutionalAmendmentCouncil(root_dir=ROOT_PATH)
    return council.deliberate(proposal=proposal)


@router.post("/constitution/amend")
async def submit_constitutional_amendment(
    request: dict[str, Any] | None = None,
    proposal: dict[str, Any] | None = None,
    synod_votes: list[dict[str, Any]] | None = None,
) -> Any:
    prop_data = proposal
    votes = synod_votes
    if isinstance(request, dict):
        if not prop_data:
            raw_prop = request.get("proposal", {})
            prop_data = raw_prop if isinstance(raw_prop, dict) else {}
        if votes is None and "synod_votes" in request:
            raw_votes = request.get("synod_votes")
            votes = raw_votes if isinstance(raw_votes, list) else None

    safe_prop = prop_data if isinstance(prop_data, dict) else {}
    p_obj = AmendmentProposal(
        amendment_id=str(safe_prop.get("amendment_id", "AMD-001")),
        target_rule=str(safe_prop.get("target_rule", "R09")),
        proposed_text=str(
            safe_prop.get(
                "proposed_text",
                "Enforce evidence-backed architectural amendment governance.",
            )
        ),
        reasoning=str(
            safe_prop.get("reasoning", "Autonomous evolution governed by council")
        ),
    )

    if votes is None:
        council = ConstitutionalAmendmentCouncil(root_dir=ROOT_PATH)
        return council.deliberate(proposal=p_obj).result

    engine = ConstitutionalAmendmentEngine()
    return engine.submit_amendment(proposal=p_obj, synod_votes=votes)
