"""Public entrypoint for EAOS Runtime Engine with lazy RuntimeManager export."""

from __future__ import annotations

from typing import Any

__all__ = ["RuntimeManager"]


def __getattr__(name: str) -> Any:
    if name == "RuntimeManager":
        from .runtime_manager import RuntimeManager

        return RuntimeManager
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
