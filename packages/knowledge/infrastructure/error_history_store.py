"""Self-Learning Postmortem Knowledge Store backed by docs/operations/ERROR_HISTORY.md."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

__all__ = ["ErrorHistoryStore", "PostmortemEntry"]


def _default_error_history_path() -> Path:
    return Path(__file__).resolve().parents[3] / "docs" / "operations" / "ERROR_HISTORY.md"


@dataclass(frozen=True, slots=True)
class PostmortemEntry:
    """Structured incident record extracted from ERROR_HISTORY.md."""

    incident_id: str
    title: str
    component: str
    root_cause: str
    remedy: str
    verification_proof: str
    occurrences: int = 1


class ErrorHistoryStore:
    """Reads, matches, and records generalized error-remedy patterns."""

    def __init__(self, history_path: Path | None = None) -> None:
        self._path: Path = (history_path or _default_error_history_path()).resolve()

    @property
    def history_path(self) -> Path:
        return self._path

    def load_entries(self) -> list[PostmortemEntry]:
        """Parse structured ## INC-* sections from ERROR_HISTORY.md."""
        if not self._path.is_file():
            return []

        text = self._path.read_text(encoding="utf-8", errors="replace")
        sections = re.split(r"(?=^##\s+)", text, flags=re.MULTILINE)
        entries: list[PostmortemEntry] = []

        for sec in sections:
            header_match = re.match(r"^##\s+([^\s—]+)\s*—\s*(.+)$", sec.strip(), re.MULTILINE)
            if not header_match:
                continue

            inc_id = header_match.group(1).strip()
            raw_title = header_match.group(2).strip()
            component, _, title = (
                raw_title.partition("|")
                if "|" in raw_title
                else ("eaos", "", raw_title)
            )
            occ_match = re.search(r"Số lần xuất hiện:\*\*\s*`?(\d+)", sec)
            occurrences = int(occ_match.group(1)) if occ_match else 1

            root_cause = self._extract_section(
                sec, r"###\s*2\.\s*Phân tích nguyên nhân gốc rễ[^\n]*\n([\s\S]*?)(?=\n###|\n---|\Z)"
            )
            remedy = self._extract_section(
                sec, r"###\s*4\.\s*Phương pháp sửa đổi[^\n]*\n([\s\S]*?)(?=\n###|\n---|\Z)"
            )
            proof = self._extract_section(
                sec, r"###\s*5\.\s*Bằng chứng kiểm định[^\n]*\n([\s\S]*?)(?=\n###|\n---|\Z)"
            )

            entries.append(
                PostmortemEntry(
                    incident_id=inc_id,
                    title=(title or raw_title).strip(),
                    component=component.strip(),
                    root_cause=root_cause.strip(),
                    remedy=remedy.strip(),
                    verification_proof=proof.strip(),
                    occurrences=occurrences,
                )
            )
        return entries

    def find_relevant_precedents(
        self,
        error_text: str,
        *,
        limit: int = 3,
    ) -> list[PostmortemEntry]:
        """Find past incidents sharing error tokens, exception names, or components."""
        entries = self.load_entries()
        if not entries or not error_text.strip():
            return []

        query_tokens = {
            tok
            for tok in re.findall(r"[a-zA-Z0-9_]{3,}", error_text.lower())
            if tok not in {"error", "failed", "line", "file", "the", "and", "with"}
        }
        if not query_tokens:
            return entries[:limit]

        scored: list[tuple[int, PostmortemEntry]] = []
        for entry in entries:
            haystack = (
                f"{entry.incident_id} {entry.component} {entry.title} "
                f"{entry.root_cause} {entry.remedy}"
            ).lower()
            entry_tokens = set(re.findall(r"[a-zA-Z0-9_]{3,}", haystack))
            overlap = len(query_tokens & entry_tokens)
            if overlap > 0:
                scored.append((overlap, entry))

        scored.sort(key=lambda pair: (pair[0], pair[1].occurrences), reverse=True)
        return [entry for _, entry in scored[:limit]]

    def record_resolution(
        self,
        *,
        incident_id: str,
        title: str,
        component: str,
        root_cause: str,
        remedy: str,
        verification_proof: str,
        timeline_note: str = "",
    ) -> Path:
        """Persist a newly learned postmortem pattern (or increment occurrences if existing)."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        now_iso = datetime.now(UTC).isoformat()

        if not self._path.exists():
            self._path.write_text(
                "# SỔ CÁI NHẬT KÝ SỰ CỐ VÀ PHƯƠNG PHÁP KHẮC PHỤC (POSTMORTEM LEDGER)\n\n"
                "> **Tài liệu này được tự động cập nhật bởi EAOS Autonomic Self-Healing Engine.**\n\n",
                encoding="utf-8",
            )

        existing_text = self._path.read_text(encoding="utf-8", errors="replace")
        header_pattern = re.compile(rf"^##\s+{re.escape(incident_id)}\b", re.MULTILINE)
        if header_pattern.search(existing_text):
            section_re = re.compile(
                rf"(^##\s+{re.escape(incident_id)}\b[\s\S]*?)(?=\n##\s+|\Z)",
                re.MULTILINE,
            )

            def _bump(match: re.Match[str]) -> str:
                block = match.group(1)
                block = re.sub(
                    r"(\* \*\*Số lần xuất hiện:\*\*\s*`)(\d+)( lần`)",
                    lambda m: f"{m.group(1)}{int(m.group(2)) + 1}{m.group(3)}",
                    block,
                    count=1,
                )
                block = re.sub(
                    r"(\* \*\*Thời gian cập nhật mới nhất:\*\*\s*`)[^`]+(`)",
                    rf"\g<1>{now_iso}\g<2>",
                    block,
                    count=1,
                )
                return block

            updated = section_re.sub(_bump, existing_text, count=1)
            self._path.write_text(updated, encoding="utf-8")
            return self._path

        timeline_line = timeline_note or f"- {now_iso} - Phát hiện & tự khắc phục bởi EAOS Self-Healing Engine."
        block = (
            f"## {incident_id} — {component} | {title}\n"
            f"* **Số lần xuất hiện:** `1 lần`\n"
            f"* **Thời gian phát hiện đầu tiên:** `{now_iso}`\n"
            f"* **Thời gian cập nhật mới nhất:** `{now_iso}`\n\n"
            f"### 1. Diễn biến sự cố (Timeline):\n"
            f"{timeline_line}\n\n"
            f"### 2. Phân tích nguyên nhân gốc rễ (Root Cause Analysis):\n"
            f"{root_cause}\n\n"
            f"### 3. Đánh giá các phương án (Proposed Options & Rationale):\n"
            f"- **[CHOSEN]** {remedy}\n\n"
            f"### 4. Phương pháp sửa đổi (Remedy Method):\n"
            f"```text\n{remedy}\n```\n\n"
            f"### 5. Bằng chứng kiểm định (Verification Proof):\n"
            f"✔ `{verification_proof}`\n\n"
            f"---\n\n"
        )
        separator = "" if existing_text.endswith("\n\n") else "\n"
        self._path.write_text(f"{existing_text}{separator}{block}", encoding="utf-8")
        return self._path

    @staticmethod
    def _extract_section(block: str, pattern: str) -> str:
        match = re.search(pattern, block)
        if not match:
            return ""
        raw = match.group(1).strip()
        raw = re.sub(r"^```[a-zA-Z]*\r?\n|\r?\n```$", "", raw).strip()
        return raw
