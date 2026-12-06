"""Bridge connecting OpenTelemetry metrics to dynamic architectural fitness rules."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict

LATENCY_WARNING_THRESHOLD_MS = 250.0
LATENCY_CRITICAL_THRESHOLD_MS = 500.0
ERROR_RATE_WARNING_THRESHOLD = 0.01
ERROR_RATE_CRITICAL_THRESHOLD = 0.05
UTILIZATION_WARNING_THRESHOLD_PCT = 85.0
UTILIZATION_CRITICAL_THRESHOLD_PCT = 95.0
SCORE_WARNING_THRESHOLD = 80.0
SCORE_CRITICAL_THRESHOLD = 60.0


class TelemetryFitnessFeedback(BaseModel):
    """Value object containing metric telemetry, SLA assessment, and generated fitness rule."""

    model_config = ConfigDict(frozen=True)

    metric_name: str
    observed_value: float
    dynamic_rule_generated: str
    threshold: float = 0.0
    breached: bool = False
    severity: str = "INFO"
    recommended_action: str = "MAINTAIN"
    evidence_hash: str = ""


class TelemetryFitnessBridge:
    """Bridge translating telemetry observations into dynamic SLA fitness evaluations."""

    def process_telemetry_trace(
        self,
        trace_metrics: dict[str, Any],
    ) -> TelemetryFitnessFeedback:
        """Evaluates SLA compliance and generates a dynamic fitness expression with evidence."""
        metric_name = str(trace_metrics.get("metric_name", "p99_latency_ms"))
        val = float(trace_metrics.get("value", 150.0))
        name_lower = metric_name.lower()
        tokens = set(re.split(r"[^a-z0-9]+", name_lower))

        if "latency" in name_lower or "response_time" in name_lower:
            threshold = LATENCY_WARNING_THRESHOLD_MS
            rule_str = f"{metric_name} <= {threshold:.1f}"
            if val > LATENCY_CRITICAL_THRESHOLD_MS:
                breached = True
                severity = "CRITICAL"
                recommended_action = "TRIGGER_CIRCUIT_BREAKER_AND_SCALE"
            elif val > LATENCY_WARNING_THRESHOLD_MS:
                breached = True
                severity = "WARNING"
                recommended_action = "OPTIMIZE_CRITICAL_PATH_AND_CACHE"
            else:
                breached = False
                severity = "INFO"
                recommended_action = "MAINTAIN"
        elif "error" in name_lower:
            threshold = ERROR_RATE_WARNING_THRESHOLD
            rule_str = f"{metric_name} <= {threshold:.2f}"
            if val >= ERROR_RATE_CRITICAL_THRESHOLD:
                breached = True
                severity = "CRITICAL"
                recommended_action = "ROLLBACK_AND_ISOLATE_FAULTY_SERVICE"
            elif val > ERROR_RATE_WARNING_THRESHOLD:
                breached = True
                severity = "WARNING"
                recommended_action = "INSPECT_ERROR_TRACES_AND_RETRY_POLICY"
            else:
                breached = False
                severity = "INFO"
                recommended_action = "MAINTAIN"
        elif (
            "memory" in name_lower
            or "cpu" in name_lower
            or "utilization" in name_lower
            or "mem" in tokens
            or "ram" in tokens
        ):
            threshold = UTILIZATION_WARNING_THRESHOLD_PCT
            rule_str = f"{metric_name} <= {threshold:.1f}"
            if val >= UTILIZATION_CRITICAL_THRESHOLD_PCT:
                breached = True
                severity = "CRITICAL"
                recommended_action = (
                    "EVICT_SPLAY_CACHE_AND_SCALE_MEMORY"
                    if ("memory" in name_lower or "mem" in tokens or "ram" in tokens)
                    else "SCALE_WORKERS_AND_SHED_LOAD"
                )
            elif val > UTILIZATION_WARNING_THRESHOLD_PCT:
                breached = True
                severity = "WARNING"
                recommended_action = (
                    "TRIGGER_MEMORY_PRESSURE_EVICTION"
                    if ("memory" in name_lower or "mem" in tokens or "ram" in tokens)
                    else "REBALANCE_CPU_CONCURRENCY_POOL"
                )
            else:
                breached = False
                severity = "INFO"
                recommended_action = "MAINTAIN"
        else:
            threshold = SCORE_WARNING_THRESHOLD
            rule_str = f"{metric_name} >= {threshold:.1f}"
            if val < SCORE_CRITICAL_THRESHOLD:
                breached = True
                severity = "CRITICAL"
                recommended_action = "INITIATE_SELF_HEALING_AND_GOVERNANCE_AUDIT"
            elif val < SCORE_WARNING_THRESHOLD:
                breached = True
                severity = "WARNING"
                recommended_action = "INVESTIGATE_ARCHITECTURAL_FITNESS_DRIFT"
            else:
                breached = False
                severity = "INFO"
                recommended_action = "MAINTAIN"

        evidence_payload = {
            "metric_name": metric_name,
            "observed_value": val,
            "dynamic_rule_generated": rule_str,
            "threshold": threshold,
            "breached": breached,
            "severity": severity,
            "recommended_action": recommended_action,
        }
        canonical = json.dumps(evidence_payload, sort_keys=True, separators=(",", ":"))
        evidence_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        return TelemetryFitnessFeedback(
            metric_name=metric_name,
            observed_value=val,
            dynamic_rule_generated=rule_str,
            threshold=threshold,
            breached=breached,
            severity=severity,
            recommended_action=recommended_action,
            evidence_hash=evidence_hash,
        )
