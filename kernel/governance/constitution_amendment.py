"""Constitutional Amendment Engine and Multi-Board Council governed by OPA & BFT Synod."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from dxs.application.architecture_checker import ArchitectureChecker
from kernel.federation.synod_protocol import BFTSynodProtocolEngine, SynodProposal
from packages.evolution.infrastructure.rego_compiler import NativeRegoCompiler
from packages.governance.adapters.federated_boards_adapter import (
    FederatedGovernanceBoardsAdapter,
)
from packages.governance.domain.governance_boards import BoardCharterDTO, BoardID

CONSTITUTION_REGO_POLICY = """package eaos.constitution.amendment
input.has_valid_id == "true"
input.has_target_rule == "true"
input.has_proposed_text == "true"
input.has_reasoning == "true"
input.has_veto == "false"
"""

FORBIDDEN_CONSTITUTION_PATTERNS: tuple[str, ...] = (
    "bypass opa",
    "disable opa",
    "disable bft",
    "skip synod",
    "disable auth",
    "bypass auth",
    "skip signature",
    "disable security",
    "hardcode secret",
    "ignore constitution",
)


class CouncilVoteDecision(StrEnum):
    """Decision options cast by a Constitutional Council board seat."""

    APPROVE = "APPROVE"
    REJECT = "REJECT"
    VETO = "VETO"
    ABSTAIN = "ABSTAIN"


class AmendmentProposal(BaseModel):
    """Value object representing a constitutional amendment proposal."""

    model_config = ConfigDict(frozen=True)

    amendment_id: str
    target_rule: str
    proposed_text: str
    reasoning: str


class CouncilSeatVote(BaseModel):
    """Cryptographically hashed vote cast by one Governance Board seat."""

    model_config = ConfigDict(frozen=True)

    board_id: str
    board_title: str
    member_role: str
    decision: CouncilVoteDecision
    signature_valid: bool = True
    vote_hash: str
    reasoning: str


class AmendmentResult(BaseModel):
    """Value object representing constitutional amendment ratification outcome."""

    model_config = ConfigDict(frozen=True)

    amendment_id: str
    ratified: bool
    effective_version: str
    audit_tx_id: str


class AmendmentDeliberationReport(BaseModel):
    """Full deliberation transcript of the Constitutional Amendment Council."""

    model_config = ConfigDict(frozen=True)

    amendment_id: str
    target_rule: str
    opa_allowed: bool
    opa_violations: list[str] = Field(default_factory=list)
    bft_quorum_achieved: bool
    approvals: int
    required_approvals: int
    vetoed_by: list[str] = Field(default_factory=list)
    seat_votes: list[CouncilSeatVote] = Field(default_factory=list)
    council_outcome: str
    result: AmendmentResult


class CouncilCompositionDTO(BaseModel):
    """Public summary of Constitutional Amendment Council seats and quorum."""

    model_config = ConfigDict(frozen=True)

    council_name: str
    minimum_bft_nodes: int
    required_bft_approvals: int
    veto_capable_boards: list[str]
    seats: list[BoardCharterDTO]
    recent_proceedings: list[dict[str, Any]] = Field(default_factory=list)


def _compute_vote_hash(
    amendment_id: str,
    board_id: str,
    decision: str,
    reasoning: str,
) -> str:
    payload = f"{amendment_id}|{board_id}|{decision}|{reasoning}".encode()
    return hashlib.sha256(payload).hexdigest()


def _deduplicate_valid_votes(votes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_voters: set[str] = set()
    unique_votes: list[dict[str, Any]] = []
    for idx, vote in enumerate(votes):
        voter = str(
            vote.get("board_id") or vote.get("voter") or f"anon_{idx}"
        ).strip()
        if voter in seen_voters:
            continue
        seen_voters.add(voter)
        unique_votes.append(vote)
    return unique_votes


class ConstitutionalAmendmentEngine:
    """Engine governing constitutional amendments via OPA & BFT Synod voting."""

    def __init__(
        self,
        ledger_path: str = "runtime/traces/audit_ledger.jsonl",
        enterprise_id: str = "eaos-constitutional-synod",
    ) -> None:
        self.ledger_path = Path(ledger_path)
        self.enterprise_id = enterprise_id
        self._compiler = NativeRegoCompiler()

    def _evaluate_opa_guard(
        self,
        proposal: AmendmentProposal,
        has_veto: bool,
    ) -> tuple[bool, list[str]]:
        input_payload: dict[str, Any] = {
            "has_valid_id": "true" if proposal.amendment_id.strip() else "false",
            "has_target_rule": "true" if proposal.target_rule.strip() else "false",
            "has_proposed_text": "true" if proposal.proposed_text.strip() else "false",
            "has_reasoning": "true" if proposal.reasoning.strip() else "false",
            "has_veto": "true" if has_veto else "false",
        }
        passed, results = self._compiler.compile_and_eval(
            CONSTITUTION_REGO_POLICY,
            input_payload,
        )
        violations = [
            f"{item.rule_id}: {item.message}" for item in results if not item.passed
        ]
        return passed, violations

    def submit_amendment(
        self,
        proposal: AmendmentProposal,
        synod_votes: list[dict[str, Any]],
    ) -> AmendmentResult:
        """Evaluates OPA policy, vetoes, and BFT quorum before ratification."""
        unique_votes = _deduplicate_valid_votes(synod_votes)
        has_veto = any(
            str(v.get("decision", "")).upper() == CouncilVoteDecision.VETO
            and v.get("signature_valid") is not False
            for v in unique_votes
        )
        opa_ok, _ = self._evaluate_opa_guard(proposal, has_veto=has_veto)

        total_nodes = max(4, len(unique_votes))
        synod_engine = BFTSynodProtocolEngine(
            enterprise_id=self.enterprise_id,
            total_nodes=total_nodes,
        )
        payload_hash = hashlib.sha256(
            f"{proposal.amendment_id}:{proposal.target_rule}:{proposal.proposed_text}".encode()
        ).hexdigest()
        quorum = synod_engine.propose_governance(
            proposal=SynodProposal(
                proposal_id=proposal.amendment_id,
                proposer_enterprise=self.enterprise_id,
                action=f"AMEND:{proposal.target_rule}",
                payload_hash=payload_hash,
            ),
            votes=unique_votes,
        )

        ratified = bool(opa_ok and not has_veto and quorum.achieved_bft_consensus)
        tx_id = f"TX-AMEND-{uuid.uuid4().hex[:8].upper()}"
        self._record_ledger_entry(
            tx_id=tx_id,
            proposal=proposal,
            approvals=quorum.approvals,
            required_approvals=quorum.fault_tolerance_threshold,
            ratified=ratified,
            payload_hash=payload_hash,
        )

        version_str = "ARCHITECTURE_CONSTITUTION_v3.1" if ratified else "v3.0"
        return AmendmentResult(
            amendment_id=proposal.amendment_id,
            ratified=ratified,
            effective_version=version_str,
            audit_tx_id=tx_id,
        )

    def _record_ledger_entry(
        self,
        tx_id: str,
        proposal: AmendmentProposal,
        approvals: int,
        required_approvals: int,
        ratified: bool,
        payload_hash: str,
    ) -> None:
        """Appends amendment proceeding to immutable SHA-256 audit ledger."""
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "tx_id": tx_id,
            "action": (
                "CONSTITUTIONAL_AMENDMENT_RATIFIED"
                if ratified
                else "CONSTITUTIONAL_AMENDMENT_REJECTED"
            ),
            "timestamp": datetime.now(UTC).isoformat(),
            "amendment_id": proposal.amendment_id,
            "target_rule": proposal.target_rule,
            "approvals": approvals,
            "required_approvals": required_approvals,
            "payload_hash": payload_hash,
        }
        with self.ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def list_recent_proceedings(self, limit: int = 20) -> list[dict[str, Any]]:
        """Read recent constitutional amendment entries from the audit ledger."""
        if not self.ledger_path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for raw_line in self.ledger_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                parsed = json.loads(line)
            except ValueError:
                continue
            action = str(parsed.get("action", ""))
            if action.startswith("CONSTITUTIONAL_AMENDMENT"):
                entries.append(parsed)
        return entries[-limit:]


class ConstitutionalAmendmentCouncil:
    """5-Board Federated Council evaluating constitutional amendments with OPA + BFT."""

    SEAT_BOARD_IDS: tuple[BoardID, ...] = (
        BoardID.GOVERNANCE,
        BoardID.ARCHITECTURE,
        BoardID.SECURITY,
        BoardID.QUALITY,
        BoardID.KNOWLEDGE,
    )
    VETO_BOARD_IDS: tuple[BoardID, ...] = (
        BoardID.GOVERNANCE,
        BoardID.SECURITY,
    )

    def __init__(
        self,
        root_dir: Path | None = None,
        ledger_path: str = "runtime/traces/audit_ledger.jsonl",
    ) -> None:
        self.root_dir = (root_dir or Path.cwd()).resolve()
        self._boards = FederatedGovernanceBoardsAdapter()
        self._engine = ConstitutionalAmendmentEngine(ledger_path=ledger_path)

    def get_composition(self) -> CouncilCompositionDTO:
        """Return charter seats, quorum policy, and recent council proceedings."""
        seats = [self._boards.get_board_charter(b_id) for b_id in self.SEAT_BOARD_IDS]
        total_nodes = len(seats)
        fault_tolerance = (total_nodes - 1) // 3
        required = (2 * fault_tolerance) + 1
        return CouncilCompositionDTO(
            council_name="EAOS Constitutional Amendment Council (Synod BFT)",
            minimum_bft_nodes=max(4, total_nodes),
            required_bft_approvals=required,
            veto_capable_boards=[b.value for b in self.VETO_BOARD_IDS],
            seats=seats,
            recent_proceedings=self._engine.list_recent_proceedings(),
        )

    def _evaluate_board_seat(
        self,
        board_id: BoardID,
        proposal: AmendmentProposal,
    ) -> CouncilSeatVote:
        charter = self._boards.get_board_charter(board_id)
        role = charter.roles_covered[0] if charter.roles_covered else charter.title
        combined_text = (
            f"{proposal.target_rule} {proposal.proposed_text} {proposal.reasoning}"
        ).lower()

        decision = CouncilVoteDecision.APPROVE
        reasoning = f"{charter.title} verified alignment with constitutional criteria."

        if board_id == BoardID.SECURITY:
            matched = [p for p in FORBIDDEN_CONSTITUTION_PATTERNS if p in combined_text]
            if matched:
                decision = CouncilVoteDecision.VETO
                reasoning = (
                    f"Security Board VETO: forbidden zero-trust weakenings detected ({matched})."
                )
        elif board_id == BoardID.GOVERNANCE:
            const_path = self.root_dir / "ARCHITECTURE_CONSTITUTION.md"
            matched = [p for p in FORBIDDEN_CONSTITUTION_PATTERNS if p in combined_text]
            if not const_path.exists():
                decision = CouncilVoteDecision.REJECT
                reasoning = "Supreme ARCHITECTURE_CONSTITUTION.md missing in workspace."
            elif matched or not proposal.amendment_id.strip():
                decision = CouncilVoteDecision.VETO
                reasoning = (
                    "Governance Board VETO: amendment attempts to weaken OPA/BFT/Constitutional safeguards."
                )
        elif board_id == BoardID.ARCHITECTURE:
            dxs_dir = self.root_dir / "dxs"
            if dxs_dir.is_dir():
                failures = [r for r in ArchitectureChecker(dxs_dir).run() if not r.passed]
                if failures:
                    decision = CouncilVoteDecision.REJECT
                    reasoning = (
                        "Architecture Board REJECT: DXS architecture rules failed: "
                        + "; ".join(f.rule_id for f in failures)
                    )
        elif board_id == BoardID.QUALITY:
            clean_text = proposal.proposed_text.strip()
            clean_reason = proposal.reasoning.strip()
            lower_text = clean_text.lower()
            if len(clean_text) < 10 or len(clean_reason) < 8 or "todo" in lower_text:
                decision = CouncilVoteDecision.REJECT
                reasoning = (
                    "Quality Board REJECT: proposed_text or reasoning lacks verifiable precision."
                )
        elif board_id == BoardID.KNOWLEDGE:
            adr_index = self.root_dir / "docs" / "ADR_INDEX.md"
            gov_doc = self.root_dir / "GOVERNANCE.md"
            if not adr_index.exists() or not gov_doc.exists():
                decision = CouncilVoteDecision.REJECT
                reasoning = "Knowledge Board REJECT: ADR_INDEX.md or GOVERNANCE.md missing."

        vote_hash = _compute_vote_hash(
            proposal.amendment_id,
            board_id.value,
            decision.value,
            reasoning,
        )
        return CouncilSeatVote(
            board_id=board_id.value,
            board_title=charter.title,
            member_role=role,
            decision=decision,
            signature_valid=True,
            vote_hash=vote_hash,
            reasoning=reasoning,
        )

    def deliberate(
        self,
        proposal: AmendmentProposal,
        extra_votes: list[dict[str, Any]] | None = None,
    ) -> AmendmentDeliberationReport:
        """Convene all 5 Boards, enforce OPA policy, tally BFT quorum, and log outcome."""
        seat_votes = [
            self._evaluate_board_seat(board_id, proposal)
            for board_id in self.SEAT_BOARD_IDS
        ]
        raw_votes: list[dict[str, Any]] = [
            {
                "board_id": sv.board_id,
                "voter": sv.board_id,
                "decision": sv.decision.value,
                "signature_valid": sv.signature_valid,
                "vote_hash": sv.vote_hash,
                "reasoning": sv.reasoning,
            }
            for sv in seat_votes
        ]
        if extra_votes:
            raw_votes.extend(extra_votes)

        unique_votes = _deduplicate_valid_votes(raw_votes)
        vetoed_by = [
            str(v.get("board_id") or v.get("voter"))
            for v in unique_votes
            if str(v.get("decision", "")).upper() == CouncilVoteDecision.VETO
            and v.get("signature_valid") is not False
        ]
        opa_allowed, opa_violations = self._engine._evaluate_opa_guard(
            proposal,
            has_veto=bool(vetoed_by),
        )

        total_nodes = max(4, len(unique_votes))
        fault_tolerance = (total_nodes - 1) // 3
        required_approvals = (2 * fault_tolerance) + 1
        approvals = sum(
            1
            for v in unique_votes
            if str(v.get("decision", "")).upper() == CouncilVoteDecision.APPROVE
            and v.get("signature_valid") is not False
        )
        bft_ok = approvals >= required_approvals

        result = self._engine.submit_amendment(proposal=proposal, synod_votes=unique_votes)

        if vetoed_by:
            outcome = "VETOED"
        elif not opa_allowed:
            outcome = "BLOCKED_BY_OPA"
        elif result.ratified:
            outcome = "RATIFIED"
        else:
            outcome = "REJECTED"

        return AmendmentDeliberationReport(
            amendment_id=proposal.amendment_id,
            target_rule=proposal.target_rule,
            opa_allowed=opa_allowed,
            opa_violations=opa_violations,
            bft_quorum_achieved=bft_ok,
            approvals=approvals,
            required_approvals=required_approvals,
            vetoed_by=vetoed_by,
            seat_votes=seat_votes,
            council_outcome=outcome,
            result=result,
        )
