"""Observability, live Prometheus telemetry, and middleware for EAOS."""

from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


@dataclass
class MetricObservation:
    """Value object representing an HTTP request or telemetry observation."""

    metric_name: str = "http_request_duration"
    value: float = 1.0


@dataclass
class HealthAggregate:
    """Aggregate tracking health observations for a system ID."""

    system_id: str
    observations: list[MetricObservation] = field(default_factory=list)


class TelemetryService:
    """Live in-process telemetry collector and Prometheus text exporter."""

    def __init__(self, max_samples: int = 1000) -> None:
        self._lock = threading.Lock()
        self._started_at = time.monotonic()
        self._total_requests = 0
        self._error_requests = 0
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self._custom_metrics: dict[str, float] = {}

    @staticmethod
    def measure_duration(
        func: Callable[..., Any],
    ) -> Callable[..., Any]:
        """Decorator measuring function execution duration."""

        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            result = func(*args, **kwargs)
            _elapsed = time.perf_counter() - start
            return result

        return wrapper

    def record_request(self, status_code: int, duration_ms: float) -> None:
        """Record an observed HTTP request latency and status code."""
        with self._lock:
            self._total_requests += 1
            if status_code >= 500:
                self._error_requests += 1
            self._latencies_ms.append(max(0.0, float(duration_ms)))

    def record_metric(self, metric_name: str, value: float) -> None:
        """Record a named custom gauge metric."""
        clean_name = "".join(
            ch if (ch.isalnum() or ch == "_") else "_"
            for ch in metric_name.strip().lower()
        )
        if not clean_name:
            return
        with self._lock:
            self._custom_metrics[clean_name] = float(value)

    def get_p99_latency_ms(self) -> float:
        """Compute live P99 request latency in milliseconds."""
        with self._lock:
            if not self._latencies_ms:
                return 0.0
            ordered = sorted(self._latencies_ms)
            idx = min(len(ordered) - 1, int(len(ordered) * 0.99))
            return round(ordered[idx], 3)

    def snapshot(self) -> dict[str, Any]:
        """Return structured live telemetry metrics snapshot."""
        with self._lock:
            uptime = round(time.monotonic() - self._started_at, 2)
            total = self._total_requests
            errors = self._error_requests
            custom = dict(self._custom_metrics)
        return {
            "uptime_seconds": uptime,
            "http_requests_total": total,
            "http_errors_total": errors,
            "p99_latency_ms": self.get_p99_latency_ms(),
            "custom_metrics": custom,
        }

    def generate_prometheus_metrics_text(
        self,
        *,
        dxs_healthy: bool | None = None,
        vault_notes: int | None = None,
        vault_adrs: int | None = None,
    ) -> str:
        """Render live telemetry metrics in Prometheus exposition format."""
        snap = self.snapshot()
        lines = [
            "# HELP eaos_uptime_seconds Process uptime in seconds",
            "# TYPE eaos_uptime_seconds gauge",
            f"eaos_uptime_seconds {snap['uptime_seconds']}",
            "# HELP eaos_http_requests_total Total observed HTTP requests",
            "# TYPE eaos_http_requests_total counter",
            f"eaos_http_requests_total {snap['http_requests_total']}",
            "# HELP eaos_http_errors_total Total observed HTTP 5xx errors",
            "# TYPE eaos_http_errors_total counter",
            f"eaos_http_errors_total {snap['http_errors_total']}",
            "# HELP eaos_http_request_duration_p99_ms Observed P99 HTTP latency in ms",
            "# TYPE eaos_http_request_duration_p99_ms gauge",
            f"eaos_http_request_duration_p99_ms {snap['p99_latency_ms']}",
        ]
        if dxs_healthy is not None:
            lines.extend(
                [
                    "# HELP eaos_dxs_architecture_healthy DXS AST compliance (1=pass, 0=fail)",
                    "# TYPE eaos_dxs_architecture_healthy gauge",
                    f"eaos_dxs_architecture_healthy {1 if dxs_healthy else 0}",
                ]
            )
        if vault_notes is not None and vault_adrs is not None:
            lines.extend(
                [
                    "# HELP eaos_knowledge_vault_notes Active Knowledge Vault note count",
                    "# TYPE eaos_knowledge_vault_notes gauge",
                    f"eaos_knowledge_vault_notes {vault_notes}",
                    "# HELP eaos_knowledge_vault_adrs Active Knowledge Vault ADR count",
                    "# TYPE eaos_knowledge_vault_adrs gauge",
                    f"eaos_knowledge_vault_adrs {vault_adrs}",
                ]
            )
        custom = snap["custom_metrics"]
        if custom:
            lines.append("# HELP eaos_ingested_metric Last value of ingested custom metrics")
            lines.append("# TYPE eaos_ingested_metric gauge")
            for name, val in sorted(custom.items()):
                lines.append(f'eaos_ingested_metric{{name="{name}"}} {val}')
        return "\n".join(lines) + "\n"


class EAOSObservabilityMiddleware(BaseHTTPMiddleware):
    """FastAPI observability middleware attaching live trace headers & recording metrics."""

    def __init__(
        self,
        app: Any,
        metrics_repository: Any = None,
        system_id: str = "EAOS-CORE",
    ) -> None:
        super().__init__(app)
        self.metrics_repository = metrics_repository
        self.system_id = system_id

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[..., Any],
    ) -> Response:
        """Dispatches HTTP request and instruments real telemetry headers & counters."""
        start_time = time.perf_counter()
        trace_id = request.headers.get("X-Trace-ID") or f"trc-{uuid.uuid4().hex[:16]}"
        corr_id = (
            request.headers.get("X-Correlation-ID") or f"corr-{uuid.uuid4().hex[:16]}"
        )

        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - start_time) * 1000.0, 3)

        response.headers["X-EAOS-System-ID"] = self.system_id
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Response-Time-Ms"] = str(duration_ms)

        if self.metrics_repository is not None:
            self._capture_metrics(response.status_code, duration_ms)

        return response

    def _capture_metrics(
        self,
        status_code: int,
        duration_ms: float,
    ) -> None:
        """Records metric snapshot into TelemetryService or legacy HealthAggregate repo."""
        if isinstance(self.metrics_repository, TelemetryService):
            self.metrics_repository.record_request(status_code, duration_ms)
            return

        if hasattr(self.metrics_repository, "find_by_system_id"):
            agg = self.metrics_repository.find_by_system_id(self.system_id)
            if agg is None:
                agg = HealthAggregate(
                    system_id=self.system_id,
                    observations=[
                        MetricObservation("initial_baseline", 0.0),
                        MetricObservation("http_req", duration_ms),
                    ],
                )
                if hasattr(self.metrics_repository, "save"):
                    self.metrics_repository.save(agg)
                elif hasattr(self.metrics_repository, "_records"):
                    self.metrics_repository._records[self.system_id] = agg
            else:
                obs_list = getattr(agg, "observations", None)
                if isinstance(obs_list, list):
                    obs_list.append(MetricObservation("http_req", duration_ms))
