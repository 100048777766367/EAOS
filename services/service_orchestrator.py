"""Service orchestrator managing in-process EAOS service registration & health."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class ServiceOrchestrator:
    """Registry and health coordinator for EAOS services."""

    def __init__(self) -> None:
        self._services: dict[str, Any] = {}
        self._health_probes: dict[str, Callable[[], bool]] = {}

    def register_service(
        self,
        name: str,
        service: Any,
        health_probe: Callable[[], bool] | None = None,
    ) -> None:
        """Register a named service with an optional live health probe."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Service name must not be empty.")
        self._services[clean_name] = service
        if health_probe is not None:
            self._health_probes[clean_name] = health_probe

    def get_service(self, name: str) -> Any | None:
        """Retrieve a registered service by name."""
        return self._services.get(name.strip())

    def list_services(self) -> list[str]:
        """Return sorted list of registered service names."""
        return sorted(self._services)

    def health_summary(self) -> dict[str, bool]:
        """Execute registered health probes and return real per-service status."""
        summary: dict[str, bool] = {}
        for name in sorted(self._services):
            probe = self._health_probes.get(name)
            if probe is None:
                summary[name] = self._services[name] is not None
            else:
                try:
                    summary[name] = bool(probe())
                except Exception:
                    summary[name] = False
        return summary
