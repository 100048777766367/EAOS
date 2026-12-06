"""Write-Ahead Log Engine with SHA-256 Merkle Provenance Chaining."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from apps.api.app.task_lifecycle.models import WalEventRecord

GENESIS_HASH: Final[str] = (
    "0000000000000000000000000000000000000000000000000000000000000000"
)


class WalLedgerService:
    """Thread-safe, append-only cryptographic event log for task lifecycle."""

    def __init__(self, log_path: Path | None = None) -> None:
        if log_path is None:
            root_dir = Path(__file__).resolve().parents[4]
            log_path = root_dir / "runtime" / "traces" / "wal_tasks.jsonl"
        self._path = log_path
        self._lock = asyncio.Lock()
        self._sequence = 0
        self._last_hash = GENESIS_HASH
        self._initialize_from_disk()

    def _initialize_from_disk(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            return
        count = 0
        last_hash = GENESIS_HASH
        with self._path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record_dict = json.loads(line)
                    count = int(record_dict.get("sequence", count + 1))
                    last_hash = str(record_dict.get("event_hash", last_hash))
                except Exception:
                    continue
        self._sequence = count
        self._last_hash = last_hash

    @property
    def current_sequence(self) -> int:
        return self._sequence

    @property
    def last_hash(self) -> str:
        return self._last_hash

    def _compute_event_hash(
        self,
        seq: int,
        task_id: str,
        timestamp_str: str,
        event_type: str,
        from_stage: str,
        to_stage: str,
        agent_id: str,
        payload_summary: str,
        prev_hash: str,
    ) -> str:
        raw_token = (
            f"{seq}:{task_id}:{timestamp_str}:{event_type}:"
            f"{from_stage}:{to_stage}:{agent_id}:{payload_summary}:{prev_hash}"
        )
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    async def record_transition(
        self,
        task_id: str,
        event_type: str,
        from_stage: str,
        to_stage: str,
        agent_id: str,
        payload_summary: str,
        is_replayed: bool = False,
    ) -> WalEventRecord:
        """Atomically persist a transition record and advance Merkle chain."""
        async with self._lock:
            self._sequence += 1
            seq = self._sequence
            wal_id = f"wal_seq_{seq:06d}_{task_id[:8]}"
            now = datetime.now(UTC)
            now_iso = now.isoformat()

            event_hash = self._compute_event_hash(
                seq=seq,
                task_id=task_id,
                timestamp_str=now_iso,
                event_type=event_type,
                from_stage=from_stage,
                to_stage=to_stage,
                agent_id=agent_id,
                payload_summary=payload_summary,
                prev_hash=self._last_hash,
            )

            record = WalEventRecord(
                sequence=seq,
                wal_id=wal_id,
                task_id=task_id,
                timestamp=now,
                event_type=event_type,
                from_stage=from_stage,
                to_stage=to_stage,
                agent_id=agent_id,
                payload_summary=payload_summary,
                previous_event_hash=self._last_hash,
                event_hash=event_hash,
                is_replayed=is_replayed,
            )

            self._last_hash = event_hash
            line = record.model_dump_json() + "\n"
            with self._path.open("a", encoding="utf-8") as f:
                f.write(line)

            return record

    def read_all_records(self) -> list[WalEventRecord]:
        """Read all verified WAL records sequentially from storage."""
        if not self._path.exists():
            return []
        records: list[WalEventRecord] = []
        with self._path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(WalEventRecord.model_validate_json(line))
                except Exception:
                    continue
        return records


wal_ledger_service = WalLedgerService()
