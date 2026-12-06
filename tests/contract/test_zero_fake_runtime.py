"""Contract tests verifying replaced real implementations (zero fake stubs)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agents.ledger.quantum_agent_ledger import QuantumAgentLedger
from apps.api.app.routers import autonomous as auto_router
from apps.api.app.routers import governance as gov_router
from kernel.governance.zkp_merkle import MerkleLedgerVerifier
from packages.governance.adapters.federated_boards_adapter import (
    FederatedGovernanceBoardsAdapter,
)
from packages.governance.domain.policy_evaluator import PolicyEvaluator
from services.service_orchestrator import ServiceOrchestrator

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_merkle_ledger_verifier_detects_tampering_and_computes_real_root(
    tmp_path: Path,
) -> None:
    """MerkleLedgerVerifier computes real SHA-256 roots and flags tampered chains."""
    ledger = tmp_path / "audit.jsonl"
    row1 = {"sequence": 1, "event_hash": "hash_1", "action": "INIT"}
    row2 = {
        "sequence": 2,
        "previous_event_hash": "hash_1",
        "event_hash": "hash_2",
        "action": "OK",
    }
    ledger.write_text(
        json.dumps(row1) + "\n" + json.dumps(row2) + "\n", encoding="utf-8"
    )

    verifier = MerkleLedgerVerifier()
    clean = verifier.verify_ledger_integrity(str(ledger))
    assert clean.tx_count == 2
    assert clean.block_id == "block_0002"
    assert clean.tamper_detected is False
    assert len(clean.merkle_root) == 64

    # Tamper with chain linkage
    bad_row = {
        "sequence": 3,
        "previous_event_hash": "WRONG_HASH",
        "event_hash": "hash_3",
    }
    ledger.write_text(
        ledger.read_text(encoding="utf-8") + json.dumps(bad_row) + "\n",
        encoding="utf-8",
    )
    tampered = verifier.verify_ledger_integrity(str(ledger))
    assert tampered.tx_count == 3
    assert tampered.tamper_detected is True
    assert tampered.merkle_root != clean.merkle_root


def test_quantum_agent_ledger_computes_verifiable_sha3_256_proofs() -> None:
    """QuantumAgentLedger produces distinct deterministic SHA3-256 proofs."""
    p1 = QuantumAgentLedger.generate_agent_proof("agent-1", action="audit")
    p2 = QuantumAgentLedger.generate_agent_proof("agent-2", action="audit")
    assert p1.startswith("sha3_256:")
    assert p1 != p2
    assert QuantumAgentLedger.verify_agent_proof(p1, "agent-1", action="audit") is True
    assert QuantumAgentLedger.verify_agent_proof(p1, "agent-2", action="audit") is False


def test_service_orchestrator_registers_and_probes_health() -> None:
    """ServiceOrchestrator manages real registrations and probe outcomes."""
    orch = ServiceOrchestrator()
    orch.register_service("healthy_svc", object(), health_probe=lambda: True)
    orch.register_service("degraded_svc", object(), health_probe=lambda: False)
    assert orch.list_services() == ["degraded_svc", "healthy_svc"]
    assert orch.health_summary() == {"degraded_svc": False, "healthy_svc": True}


def test_policy_evaluator_and_federated_boards_audit_are_real(tmp_path: Path) -> None:
    """PolicyEvaluator runs Rego rules and BoardsAdapter checks real files."""
    pe = PolicyEvaluator()
    passed, _ = pe.compile_and_eval(
        'package test\ninput.role == "architect"',
        {"role": "guest"},
    )
    assert passed is False

    empty_audit = FederatedGovernanceBoardsAdapter(root_dir=tmp_path).audit_all_boards()
    assert empty_audit.passed_boards == 0
    assert empty_audit.constitutional_compliance is False

    live_audit = FederatedGovernanceBoardsAdapter(root_dir=ROOT_DIR).audit_all_boards()
    assert live_audit.total_boards == 11
    assert live_audit.passed_boards == 11
    assert live_audit.constitutional_compliance is True


def test_governance_opa_boards_and_autonomous_persistence_endpoints() -> None:
    """Verify real OPA evaluation, Boards audit, and Evolution/Learning storage."""
    app = FastAPI()
    app.include_router(gov_router.router)
    app.include_router(auto_router.router)
    client = TestClient(app)

    deny_resp = client.post("/governance/opa/evaluate", json={"allow": False})
    assert deny_resp.status_code == 200
    assert deny_resp.json()["allow"] is False
    assert deny_resp.json()["result"] == "denied"

    boards_resp = client.get("/governance/boards/audit")
    assert boards_resp.status_code == 200
    assert boards_resp.json()["passed_boards"] == 11

    prop_resp = client.post(
        "/evolution/propose",
        json={"obj_id": "EVO-REAL-99", "name": "Real Evolution Record"},
    )
    assert prop_resp.status_code == 201
    assert prop_resp.json()["proposal_id"] == "EVO-REAL-99"

    fit_resp = client.post("/evolution/evaluate-fitness/EVO-REAL-99")
    assert fit_resp.status_code == 200
    assert fit_resp.json()["found_in_repository"] is True
    assert fit_resp.json()["passed"] is True

    learn_resp = client.post(
        "/learning/ingest",
        json={"experience_id": "EXP-REAL-99", "title": "Real Postmortem"},
    )
    assert learn_resp.status_code == 201
    assert learn_resp.json()["experience_id"] == "EXP-REAL-99"
    assert learn_resp.json()["stored_total"] >= 1


def test_control_lifecycle_runs_real_vault_opa_and_dxs() -> None:
    """Verify control router runs live vault status, OPA policy, and DXS verification."""
    import asyncio

    from apps.api.app.routers import control as ctrl_router

    asyncio.run(
        ctrl_router.execute_task_lifecycle_loop(
            task_id="task_real_ctrl_01",
            command="audit architecture boundaries",
            target_agent="architect",
        )
    )
    recorded = ctrl_router.task_hub.tasks["task_real_ctrl_01"]
    assert recorded["status"] == "COMPLETED"
    assert "DXS Architecture Validated" in recorded["result"]
    assert len(recorded["evidence_hash"]) == 64


def test_production_health_ready_metrics_and_telemetry_ingest() -> None:
    """Verify real /health, /ready, /metrics exposition and /telemetry/ingest reflection."""
    from apps.api.app.main import app as live_app

    client = TestClient(live_app)

    h_resp = client.get("/health")
    assert h_resp.status_code == 200
    assert h_resp.json()["governance"] == "ARCHITECTURE_CONSTITUTION.md v3.0"
    assert "X-Trace-ID" in h_resp.headers
    assert h_resp.headers["X-Trace-ID"] != "TRC-AUTO-1001"

    r_resp = client.get("/ready")
    assert r_resp.status_code == 200
    assert r_resp.json()["ready"] is True

    ing_resp = client.post(
        "/telemetry/ingest",
        json={"metric_name": "api_latency_ms", "value": 620.5},
    )
    assert ing_resp.status_code == 200
    ing_data = ing_resp.json()
    assert ing_data["status"] == "DEGRADATION_DETECTED"
    assert ing_data["triggered_reflection_id"] != "REF-AUTO-9991"

    m_resp = client.get("/metrics")
    assert m_resp.status_code == 200
    assert "eaos_http_requests_total" in m_resp.text
    assert "eaos_dxs_architecture_healthy 1" in m_resp.text
    assert 'eaos_ingested_metric{name="api_latency_ms"} 620.5' in m_resp.text
