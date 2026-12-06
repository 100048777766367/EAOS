"""OpenTelemetry OTLP trace span and metrics exporter bridge."""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
from collections import deque
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _generate_w3c_hex_id(num_bytes: int) -> str:
    """Generates a non-zero lowercase W3C hex identifier of length 2 * num_bytes."""
    zero_id = "0" * (num_bytes * 2)
    while True:
        candidate = secrets.token_hex(num_bytes)
        if candidate != zero_id:
            return candidate


class OTLPSpanExportDTO(BaseModel):
    """Value object representing an exported OpenTelemetry trace span."""

    model_config = ConfigDict(frozen=True)

    span_id: str
    trace_id: str
    service_name: str
    exported: bool
    attributes: dict[str, Any] = Field(default_factory=dict)
    exported_at: str = ""
    evidence_hash: str = ""


class OpenTelemetryOTLPExporter:
    """Bridge exporting trace spans to a bounded in-memory ring buffer."""

    def __init__(self, max_spans: int = 500) -> None:
        if max_spans <= 0:
            raise ValueError("max_spans must be a positive integer")
        self.max_spans: int = max_spans
        self._spans: deque[OTLPSpanExportDTO] = deque(maxlen=max_spans)
        self._lock = threading.Lock()

    def export_trace_span(
        self,
        service_name: str,
        span_data: dict[str, Any],
    ) -> OTLPSpanExportDTO:
        """Exports a trace span with W3C hex IDs, SHA-256 evidence, and ring-buffer storage."""
        attributes = dict(span_data) if span_data else {}
        span_id = _generate_w3c_hex_id(8)

        raw_trace_id = attributes.get("trace_id")
        if isinstance(raw_trace_id, str) and raw_trace_id.strip():
            trace_id = raw_trace_id.strip()
        else:
            trace_id = _generate_w3c_hex_id(16)

        exported_at = datetime.now(UTC).isoformat()
        evidence_payload = {
            "span_id": span_id,
            "trace_id": trace_id,
            "service_name": service_name,
            "attributes": attributes,
            "exported_at": exported_at,
        }
        canonical = json.dumps(
            evidence_payload,
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        )
        evidence_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        dto = OTLPSpanExportDTO(
            span_id=span_id,
            trace_id=trace_id,
            service_name=service_name,
            exported=True,
            attributes=attributes,
            exported_at=exported_at,
            evidence_hash=evidence_hash,
        )
        with self._lock:
            self._spans.append(dto)
        return dto

    def list_exported_spans(
        self,
        service_name: str | None = None,
    ) -> list[OTLPSpanExportDTO]:
        """Returns stored spans in chronological order, optionally filtered by service."""
        with self._lock:
            if service_name is None:
                return list(self._spans)
            return [span for span in self._spans if span.service_name == service_name]

    def span_count(self, service_name: str | None = None) -> int:
        """Returns the number of currently buffered exported spans."""
        with self._lock:
            if service_name is None:
                return len(self._spans)
            return sum(1 for span in self._spans if span.service_name == service_name)
