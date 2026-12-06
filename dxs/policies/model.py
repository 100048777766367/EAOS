from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PolicyDecision(StrEnum):
    APPROVE = "approve"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class Policy:
    name: str
    enabled: bool = True
    description: str = ""
    allowed_capabilities: tuple[str, ...] = ()
    denied_capabilities: tuple[str, ...] = ()
    allowed_risks: tuple[str, ...] = ("low", "medium")
    max_risk: str = "medium"

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Policy name must not be empty.")


__all__ = ["Policy", "PolicyDecision"]
