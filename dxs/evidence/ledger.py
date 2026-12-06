from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dxs.evidence.hash import calculate_hash


class EvidenceLedger:
    """Append-only evidence ledger."""

    def __init__(
        self,
        root: Path = Path("runtime/evidence/dxs"),
    ):
        self.root = root
        self.root.mkdir(
            parents=True,
            exist_ok=True,
        )

    def record(
        self,
        command: str,
        result: dict[str, Any],
    ) -> Path:
        evidence = {
            "command": command,
            "timestamp": datetime.now(UTC).isoformat(),
            "result": result,
        }

        evidence["hash"] = calculate_hash(evidence)

        filename = self.root / f"{command}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}.json"

        filename.write_text(
            json.dumps(
                evidence,
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

        return filename


__all__ = [
    "EvidenceLedger",
]
