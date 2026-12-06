from __future__ import annotations

import dataclasses
import hashlib
import json
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any


def _json_default(value: Any) -> Any:
    """Convert EAOS domain objects into deterministic JSON data."""

    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Path):
        return str(value)

    if hasattr(value, "model_dump"):
        return value.model_dump()

    if hasattr(value, "to_dict"):
        return value.to_dict()

    if hasattr(value, "__dict__"):
        return {str(key): val for key, val in vars(value).items() if not str(key).startswith("_")}

    return str(value)


def canonicalize(payload: Any) -> Any:
    """Return a JSON-compatible deterministic representation."""

    if dataclasses.is_dataclass(payload) and not isinstance(payload, type):
        return {str(key): canonicalize(value) for key, value in dataclasses.asdict(payload).items()}

    if isinstance(payload, Enum):
        return payload.value

    if isinstance(payload, (datetime, date)):
        return payload.isoformat()

    if isinstance(payload, Path):
        return str(payload)

    if isinstance(payload, dict):
        return {str(key): canonicalize(value) for key, value in payload.items()}

    if isinstance(payload, (list, tuple, set, frozenset)):
        return [canonicalize(value) for value in payload]

    if hasattr(payload, "model_dump"):
        return canonicalize(payload.model_dump())

    if hasattr(payload, "to_dict"):
        return canonicalize(payload.to_dict())

    if hasattr(payload, "__dict__"):
        return {str(key): canonicalize(value) for key, value in vars(payload).items() if not str(key).startswith("_")}

    if isinstance(payload, (str, int, float, bool)) or payload is None:
        return payload

    return str(payload)


def calculate_hash(payload: Any) -> str:
    """Return deterministic SHA-256 hash for an evidence payload."""

    normalized = json.dumps(
        canonicalize(payload),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class EvidenceHasher:
    """Backward-compatible evidence hashing service."""

    @staticmethod
    def calculate(payload: Any) -> str:
        return calculate_hash(payload)

    @staticmethod
    def hash(payload: Any) -> str:
        return calculate_hash(payload)

    def __call__(self, payload: Any) -> str:
        return calculate_hash(payload)


__all__ = [
    "EvidenceHasher",
    "calculate_hash",
    "canonicalize",
]
