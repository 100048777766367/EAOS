"""Policy Evaluator Adapter delegating to NativeRegoCompiler."""

from __future__ import annotations

from typing import Any

from packages.evolution.infrastructure.rego_compiler import (
    NativeRegoCompiler,
    RegoRuleResult,
)


class PolicyEvaluator:
    """Evaluates Security & Governance Rego Policies via NativeRegoCompiler."""

    def __init__(self, compiler: NativeRegoCompiler | None = None) -> None:
        self._compiler = compiler or NativeRegoCompiler()

    def evaluate(self, policy_id: str, context: dict[str, Any]) -> bool:
        if not policy_id.strip():
            return False
        rego_script = context.get("rego_script")
        if isinstance(rego_script, str) and rego_script.strip():
            passed, _ = self._compiler.compile_and_eval(
                rego_script=rego_script,
                input_payload=context,
            )
            return passed
        if context.get("denied") is True or context.get("allow") is False:
            return False
        return True

    def evaluate_flag(self, flag_key: str, tenant_id: str) -> bool:
        return bool(flag_key.strip() and tenant_id.strip())

    def compile_and_eval(
        self, rego_script: str, input_payload: dict[str, Any]
    ) -> tuple[bool, list[RegoRuleResult]]:
        return self._compiler.compile_and_eval(
            rego_script=rego_script,
            input_payload=input_payload,
        )


policy_evaluator = PolicyEvaluator()
