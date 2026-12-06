"""Public entrypoint for EAOS Agents Engine with lazy AgentManager export."""

from __future__ import annotations

from typing import Any

__all__ = ["AgentManager"]


def __getattr__(name: str) -> Any:
    if name == "AgentManager":
        from .agent_manager import AgentManager

        return AgentManager
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
