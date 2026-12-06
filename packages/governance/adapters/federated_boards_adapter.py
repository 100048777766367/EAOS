"""Federated Governance Boards Adapter for EAOS."""

from __future__ import annotations

from pathlib import Path

from packages.governance.domain.governance_boards import (
    BoardAuditReportDTO,
    BoardCharterDTO,
    BoardID,
)
from packages.governance.ports.board_port import GovernanceBoardPort

_DEFAULT_ROOT = Path(__file__).resolve().parents[3]


class FederatedGovernanceBoardsAdapter(GovernanceBoardPort):
    """Adapter implementing the 11 Federated Governance Boards with live evidence checks."""

    def __init__(self, root_dir: Path | None = None) -> None:
        self._root_dir = (root_dir or _DEFAULT_ROOT).resolve()
        self._charters: dict[BoardID, BoardCharterDTO] = {}
        self._initialize_11_boards()

    def _initialize_11_boards(self) -> None:
        boards_data = [
            (
                BoardID.BUSINESS,
                "Business Board",
                "Nhu cầu, quy trình, nghiệp vụ",
                "Đúng vấn đề cần giải quyết, đúng giá trị",
                ["Business Analyst", "Product Manager"],
            ),
            (
                BoardID.ARCHITECTURE,
                "Architecture Board",
                "Kiến trúc tổng thể, Capability",
                "Hệ thống đúng hướng, mở rộng được",
                ["Enterprise Architect", "Solution Architect"],
            ),
            (
                BoardID.EXPERIENCE,
                "Experience Board",
                "Trải nghiệm & Luồng tương tác",
                "Đẹp, nhất quán, dễ dùng, thao tác tự nhiên",
                ["UI Designer", "UX Designer", "IxD", "IA"],
            ),
            (
                BoardID.ENGINEERING,
                "Engineering Board",
                "Logic nghiệp vụ & Type Safety",
                "Mã nguồn sạch, type-safe, ổn định",
                ["Frontend Engineer", "Backend Engineer"],
            ),
            (
                BoardID.PLATFORM,
                "Platform Board",
                "Hạ tầng nền tảng & CI/CD",
                "Dễ triển khai, phát hành nhanh",
                ["Platform Engineer", "DevOps Engineer"],
            ),
            (
                BoardID.SECURITY,
                "Security Board",
                "Bảo mật & Tuân thủ",
                "Zero Trust, Post-Quantum Kyber768",
                ["Security Engineer", "Compliance Specialist"],
            ),
            (
                BoardID.QUALITY,
                "Quality Board",
                "Kiểm thử & Cổng gác",
                "Zero-Ops Quality Gates, 0 Errors",
                ["QA Engineer", "Performance Engineer"],
            ),
            (
                BoardID.OPERATIONS,
                "Operations Board",
                "Độ tin cậy & Giám sát 24/7",
                "SLA/SLO cao, Doctor v2 100/100",
                ["SRE", "Operations Specialist"],
            ),
            (
                BoardID.AI,
                "AI Board",
                "Multi-Agent Swarms & RAG",
                "AI hoạt động hiệu quả, token economics",
                ["AI Engineer", "Prompt Engineer"],
            ),
            (
                BoardID.KNOWLEDGE,
                "Knowledge Board",
                "Tài liệu & Knowledge Graph",
                "Single Source of Truth, ADRs",
                ["Technical Writer", "Ontology Specialist"],
            ),
            (
                BoardID.GOVERNANCE,
                "Governance Board (Đặc trưng EAOS)",
                "Kiểm tra tuân thủ Hiến pháp v3.0",
                "Quản trị kiến trúc tự động bằng bằng chứng",
                ["Constitutional Auditor", "Chief Architect"],
            ),
        ]

        for b_id, title, resp, outcomes, roles in boards_data:
            self._charters[b_id] = BoardCharterDTO(
                board_id=b_id,
                title=title,
                primary_responsibility=resp,
                key_outcomes=outcomes,
                roles_covered=roles,
            )

    def _check_board_evidence(self, board_id: BoardID) -> bool:
        """Verify real workspace evidence corresponding to each governance board."""
        r = self._root_dir
        evidence_map: dict[BoardID, tuple[Path, ...]] = {
            BoardID.BUSINESS: (r / "docs" / "PROJECT_CONTEXT.md", r / "docs" / "ROADMAP.md"),
            BoardID.ARCHITECTURE: (r / "ARCHITECTURE_CONSTITUTION.md", r / "dxs"),
            BoardID.EXPERIENCE: (r / "apps" / "aide",),
            BoardID.ENGINEERING: (r / "apps" / "api" / "app" / "main.py", r / "pyproject.toml"),
            BoardID.PLATFORM: (r / "docker-compose.yml", r / "infra"),
            BoardID.SECURITY: (r / "SECURITY.md", r / "packages" / "identity"),
            BoardID.QUALITY: (r / "tests", r / "ruff.toml", r / "mypy.ini"),
            BoardID.OPERATIONS: (r / "observability", r / "docs" / "operations" / "ERROR_HISTORY.md"),
            BoardID.AI: (r / "eaos_swe_agent.py", r / "apps" / "api" / "app" / "task_lifecycle"),
            BoardID.KNOWLEDGE: (r / "docs" / "ADR_INDEX.md", r / "packages" / "knowledge"),
            BoardID.GOVERNANCE: (
                r / "GOVERNANCE.md",
                r / "kernel" / "governance" / "constitution_amendment.py",
            ),
        }
        required_paths = evidence_map.get(board_id, ())
        return bool(required_paths) and all(p.exists() for p in required_paths)

    def get_board_charter(self, board_id: BoardID) -> BoardCharterDTO:
        return self._charters[board_id]

    def audit_all_boards(self) -> BoardAuditReportDTO:
        charter_list = list(self._charters.values())
        passed = sum(
            1 for charter in charter_list if self._check_board_evidence(charter.board_id)
        )
        return BoardAuditReportDTO(
            total_boards=len(charter_list),
            passed_boards=passed,
            charters=charter_list,
            constitutional_compliance=(passed == len(charter_list)),
        )
