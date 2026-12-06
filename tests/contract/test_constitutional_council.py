"""Contract tests for the EAOS Constitutional Amendment Council."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.app.routers import governance as gov_router
from kernel.governance.constitution_amendment import (
    AmendmentProposal,
    ConstitutionalAmendmentCouncil,
    ConstitutionalAmendmentEngine,
    CouncilVoteDecision,
)

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_council_deliberate_ratifies_valid_amendment(tmp_path: Path) -> None:
    """Valid amendment earns 5-board approval, passes OPA & BFT quorum."""
    ledger = tmp_path / "audit_ledger.jsonl"
    council = ConstitutionalAmendmentCouncil(
        root_dir=ROOT_DIR,
        ledger_path=str(ledger),
    )
    proposal = AmendmentProposal(
        amendment_id="AMD-2026-01",
        target_rule="P9",
        proposed_text="Require cryptographically signed council votes on constitutional changes.",
        reasoning="Ensure multi-board accountability and prevent single-agent bypass.",
    )

    report = council.deliberate(proposal)

    assert report.council_outcome == "RATIFIED"
    assert report.opa_allowed is True
    assert report.bft_quorum_achieved is True
    assert report.approvals == 5
    assert report.required_approvals == 3
    assert report.vetoed_by == []
    assert report.result.ratified is True
    assert report.result.effective_version == "ARCHITECTURE_CONSTITUTION_v3.1"
    assert len(report.seat_votes) == 5
    assert ledger.exists()


def test_council_vetoes_forbidden_security_weakening(tmp_path: Path) -> None:
    """Security and Governance Boards issue VETO when amendment weakens OPA/BFT."""
    ledger = tmp_path / "audit_ledger.jsonl"
    council = ConstitutionalAmendmentCouncil(
        root_dir=ROOT_DIR,
        ledger_path=str(ledger),
    )
    proposal = AmendmentProposal(
        amendment_id="AMD-2026-BAD",
        target_rule="P6",
        proposed_text="Allow emergency patches to bypass OPA and disable auth checks.",
        reasoning="Speed up hotfixes during outages.",
    )

    report = council.deliberate(proposal)

    assert report.council_outcome == "VETOED"
    assert report.opa_allowed is False
    assert "governance_board" in report.vetoed_by
    assert "security_board" in report.vetoed_by
    assert report.result.ratified is False
    assert report.result.effective_version == "v3.0"


def test_council_blocks_low_quality_or_missing_rationale(tmp_path: Path) -> None:
    """Quality Board + OPA reject empty or TODO-only proposals."""
    ledger = tmp_path / "audit_ledger.jsonl"
    council = ConstitutionalAmendmentCouncil(
        root_dir=ROOT_DIR,
        ledger_path=str(ledger),
    )
    proposal = AmendmentProposal(
        amendment_id="AMD-2026-EMPTY",
        target_rule="P4",
        proposed_text="",
        reasoning="",
    )

    report = council.deliberate(proposal)

    assert report.opa_allowed is False
    assert report.council_outcome == "BLOCKED_BY_OPA"
    assert report.result.ratified is False
    quality_vote = next(v for v in report.seat_votes if v.board_id == "quality_board")
    assert quality_vote.decision == CouncilVoteDecision.REJECT


def test_single_vote_cannot_ratify_constitution(tmp_path: Path) -> None:
    """BFT Synod enforces minimum 4 nodes (3 approvals), blocking 1-vote bypass."""
    ledger = tmp_path / "audit_ledger.jsonl"
    engine = ConstitutionalAmendmentEngine(ledger_path=str(ledger))
    proposal = AmendmentProposal(
        amendment_id="AMD-SOLO-01",
        target_rule="P1",
        proposed_text="Single actor attempting unilateral constitutional amendment.",
        reasoning="Testing quorum boundary enforcement.",
    )

    res = engine.submit_amendment(
        proposal=proposal,
        synod_votes=[
            {"voter": "solo", "decision": "APPROVE", "signature_valid": True},
            {"voter": "solo", "decision": "APPROVE", "signature_valid": True},
            {"voter": "solo", "decision": "APPROVE", "signature_valid": True},
        ],
    )

    assert res.ratified is False
    assert res.effective_version == "v3.0"


def test_governance_council_http_endpoints(tmp_path: Path, monkeypatch: object) -> None:
    """Verify GET /council, POST /council/deliberate, and fixed POST /amend."""
    import pytest

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    ledger = tmp_path / "http_audit.jsonl"

    class _TmpCouncil(ConstitutionalAmendmentCouncil):
        def __init__(self, root_dir: Path | None = None) -> None:
            super().__init__(root_dir=root_dir, ledger_path=str(ledger))

    monkeypatch.setattr(gov_router, "ConstitutionalAmendmentCouncil", _TmpCouncil)

    app = FastAPI()
    app.include_router(gov_router.router)
    client = TestClient(app)

    comp_resp = client.get("/governance/constitution/council")
    assert comp_resp.status_code == 200
    comp_data = comp_resp.json()
    assert comp_data["required_bft_approvals"] == 3
    assert len(comp_data["seats"]) == 5

    delib_resp = client.post(
        "/governance/constitution/council/deliberate",
        json={
            "amendment_id": "AMD-HTTP-01",
            "target_rule": "P8",
            "proposed_text": "Automate council deliberation evidence on every constitutional change.",
            "reasoning": "Executable governance traceability across gateway endpoints.",
        },
    )
    assert delib_resp.status_code == 200
    delib_data = delib_resp.json()
    assert delib_data["council_outcome"] == "RATIFIED"
    assert delib_data["result"]["amendment_id"] == "AMD-HTTP-01"

    amend_resp = client.post(
        "/governance/constitution/amend",
        json={
            "proposal": {
                "amendment_id": "AMD-HTTP-02",
                "target_rule": "P10",
                "proposed_text": "Require structured audit ledger receipts for amendments.",
                "reasoning": "Preserve verifiable institutional memory.",
            }
        },
    )
    assert amend_resp.status_code == 200
    amend_data = amend_resp.json()
    assert amend_data["amendment_id"] == "AMD-HTTP-02"
    assert amend_data["ratified"] is True
