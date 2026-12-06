"""EAOS Executable Ingress Policy Guard Middleware (ADR-0014).

Enforces fail-closed constitutional guards across HTTP ingress:
  - Safely bypasses non-HTTP transports (WebSocket, Lifespan).
  - Blocks path traversal payloads (`..`, `%2e%2e`, null bytes) globally with 403.
  - Blocks explicit OPA/governance bypass headers with 403.
  - Evaluates declared `X-EAOS-Policy` headers against the live compiled Rego/YAML
    policy bundle (`ComputationalPolicyBundleService`).
  - Emits cryptographic policy provenance headers on every HTTP response.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from apps.api.app.container import policy_bundle_service

_PUBLIC_PATHS: frozenset[str] = frozenset(
    {"/health", "/ready", "/metrics", "/docs", "/openapi.json"}
)


def _decode_headers(scope: Scope) -> dict[str, str]:
    raw_headers = scope.get("headers") or []
    return {
        k.decode("latin-1").lower(): v.decode("latin-1")
        for k, v in raw_headers
    }


async def _send_policy_denied(
    send: Send,
    *,
    rule: str,
    detail: str,
    violations: list[str],
    bundle_sha256: str,
    evidence_hash: str = "",
) -> None:
    body = json.dumps(
        {
            "status": "POLICY_DENIED",
            "rule": rule,
            "detail": detail,
            "violations": violations,
            "bundle_sha256": bundle_sha256,
            "evidence_hash": evidence_hash,
        }
    ).encode("utf-8")
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
        (b"x-eaos-policy-evaluated", b"true"),
        (b"x-eaos-policy-decision", b"DENIED"),
        (b"x-eaos-policy-bundle", bundle_sha256[:12].encode("ascii")),
    ]
    await send({"type": "http.response.start", "status": 403, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class PolicyEnforcementMiddleware:
    """Zero-trust fail-closed ASGI policy enforcement middleware."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path: str = str(scope.get("path", ""))
        raw_query: bytes = scope.get("query_string", b"")
        decoded_target = unquote(f"{path}?{raw_query.decode('latin-1', errors='replace')}")
        bundle_hash = policy_bundle_service.bundle_sha256

        # 1. Global fail-closed path traversal & null-byte protection
        if ".." in decoded_target or "\x00" in decoded_target:
            await _send_policy_denied(
                send,
                rule="POL-SEC-PATH-TRAVERSAL",
                detail="Path traversal or null-byte sequence blocked by EAOS Policy Guard.",
                violations=["Forbidden path traversal token detected in request URI."],
                bundle_sha256=bundle_hash,
            )
            return

        headers = _decode_headers(scope)

        # 2. Constitutional non-bypass guard
        if (
            headers.get("x-eaos-bypass-opa", "").lower() == "true"
            or headers.get("x-bypass-governance", "").lower() == "true"
        ):
            await _send_policy_denied(
                send,
                rule="POL-CONST-NO-OPA-BYPASS",
                detail="Governance bypass headers are constitutionally prohibited.",
                violations=["Attempted OPA/Governance bypass via request header."],
                bundle_sha256=bundle_hash,
            )
            return

        extra_headers: list[tuple[bytes, bytes]] = [
            (b"x-eaos-policy-evaluated", b"true"),
            (b"x-eaos-policy-bundle", bundle_hash[:12].encode("ascii")),
        ]

        # 3. Evaluate declared Rego/Domain policy against live compiled bundle
        declared_policy = headers.get("x-eaos-policy", "").strip()
        if declared_policy and path not in _PUBLIC_PATHS:
            method = str(scope.get("method", "GET")).upper()
            action = headers.get("x-eaos-action") or (
                "read" if method in {"GET", "HEAD", "OPTIONS"} else "write"
            )
            eval_input: dict[str, Any] = {
                "path": path,
                "method": method,
                "action": action,
            }
            if "x-eaos-role" in headers:
                eval_input["role"] = headers["x-eaos-role"]
            if "x-eaos-tenant" in headers:
                eval_input["tenant_id"] = headers["x-eaos-tenant"]
            if "x-environment" in headers:
                eval_input["environment"] = headers["x-environment"]

            decision = policy_bundle_service.evaluate_named_policy(
                declared_policy, eval_input
            )
            if not decision.allowed:
                await _send_policy_denied(
                    send,
                    rule=f"POL-REGO-{declared_policy.upper()}",
                    detail=f"Request denied by compiled policy '{declared_policy}'.",
                    violations=decision.violations,
                    bundle_sha256=decision.bundle_sha256,
                    evidence_hash=decision.evidence_hash,
                )
                return
            extra_headers.append((b"x-eaos-policy-decision", b"ALLOWED"))
            extra_headers.append(
                (b"x-eaos-policy-evidence", decision.evidence_hash[:16].encode("ascii"))
            )

        async def send_with_provenance(message: Message) -> None:
            if message["type"] == "http.response.start":
                existing = list(message.get("headers", []))
                existing.extend(extra_headers)
                message = {**message, "headers": existing}
            await send(message)

        await self.app(scope, receive, send_with_provenance)
