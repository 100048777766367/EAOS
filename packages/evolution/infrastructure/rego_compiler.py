"""Native Rego Policy Compiler implementation for EAOS (ADR-0014).

Supports both flat conjunctive condition scripts and standard OPA Rego rule blocks:
  - `default allow = false` / `default allow = true`
  - Disjunctive `allow { ... }` / `allow if { ... }` blocks
  - Overriding `deny { ... }` / `deny if { ... }` / `deny[msg] { ... }` blocks
  - Comparison operators: `==`, `!=`, `>=`, `<=`, `>`, `<`, `in`
  - Fail-closed undefined-variable semantics (missing input fields evaluate False)
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict

_UNDEFINED = object()

_BLOCK_START_RE = re.compile(
    r"^(allow|deny)(?:\[[^\]]+\]|\s+contains\s+\w+)?(?:\s+if)?\s*\{\s*$"
)
_DEFAULT_ALLOW_RE = re.compile(r"^default\s+allow\s*=\s*(true|false)\s*$", re.IGNORECASE)
_COMPARISON_OPS: tuple[str, ...] = ("==", "!=", ">=", "<=", ">", "<")


class RegoRuleResult(BaseModel):
    """Value object representing evaluation result of a single Rego rule."""

    model_config = ConfigDict(frozen=True)

    passed: bool
    rule_id: str
    message: str


class NativeRegoCompiler:
    """In-process evaluation engine for OPA Rego policies and flat governance rules."""

    def compile_and_eval(
        self,
        rego_script: str,
        input_payload: dict[str, Any],
    ) -> tuple[bool, list[RegoRuleResult]]:
        """Compile and evaluate Rego policy blocks or flat rule statements."""
        raw_lines = [
            line.strip()
            for line in rego_script.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        default_allow: bool | None = None
        allow_blocks: list[list[str]] = []
        deny_blocks: list[list[str]] = []
        flat_lines: list[str] = []

        current_kind: str | None = None
        current_body: list[str] = []

        for line in raw_lines:
            if line.startswith("package ") or line.startswith("import "):
                continue

            if current_kind is not None:
                if line == "}":
                    if current_kind == "allow":
                        allow_blocks.append(current_body)
                    else:
                        deny_blocks.append(current_body)
                    current_kind = None
                    current_body = []
                elif line.endswith("}"):
                    stmt = line[:-1].strip()
                    if stmt:
                        current_body.append(stmt)
                    if current_kind == "allow":
                        allow_blocks.append(current_body)
                    else:
                        deny_blocks.append(current_body)
                    current_kind = None
                    current_body = []
                else:
                    current_body.append(line)
                continue

            default_match = _DEFAULT_ALLOW_RE.match(line)
            if default_match:
                default_allow = default_match.group(1).lower() == "true"
                continue

            block_match = _BLOCK_START_RE.match(line)
            if block_match:
                current_kind = block_match.group(1).lower()
                current_body = []
                continue

            flat_lines.append(line)

        if allow_blocks or deny_blocks:
            return self._eval_block_policy(
                default_allow=default_allow if default_allow is not None else False,
                allow_blocks=allow_blocks,
                deny_blocks=deny_blocks,
                flat_lines=flat_lines,
                input_payload=input_payload,
            )

        return self._eval_flat_policy(
            default_allow=default_allow,
            flat_lines=flat_lines,
            input_payload=input_payload,
        )

    def _eval_block_policy(
        self,
        *,
        default_allow: bool,
        allow_blocks: list[list[str]],
        deny_blocks: list[list[str]],
        flat_lines: list[str],
        input_payload: dict[str, Any],
    ) -> tuple[bool, list[RegoRuleResult]]:
        results: list[RegoRuleResult] = []
        any_allow_matched = False
        any_deny_matched = False

        for idx, block in enumerate(allow_blocks, start=1):
            block_ok = bool(block) and all(
                self._eval_expression(stmt, input_payload) for stmt in block
            )
            if block_ok:
                any_allow_matched = True
            results.append(
                RegoRuleResult(
                    passed=block_ok,
                    rule_id=f"allow_block_{idx}",
                    message=(
                        f"Allow block #{idx} satisfied ({len(block)} condition(s))."
                        if block_ok
                        else f"Allow block #{idx} not satisfied ({'; '.join(block)})."
                    ),
                )
            )

        for idx, block in enumerate(deny_blocks, start=1):
            deny_triggered = bool(block) and all(
                self._eval_expression(stmt, input_payload) for stmt in block
            )
            if deny_triggered:
                any_deny_matched = True
            results.append(
                RegoRuleResult(
                    passed=not deny_triggered,
                    rule_id=f"deny_block_{idx}",
                    message=(
                        f"Deny block #{idx} triggered ({'; '.join(block)})."
                        if deny_triggered
                        else f"Deny block #{idx} clear."
                    ),
                )
            )

        flat_ok = True
        for idx, line in enumerate(flat_lines, start=1):
            stmt_ok = self._eval_expression(line, input_payload)
            if not stmt_ok:
                flat_ok = False
            results.append(
                RegoRuleResult(
                    passed=stmt_ok,
                    rule_id=f"rule_{idx}",
                    message=f"Evaluated condition: {line}",
                )
            )

        if any_deny_matched or not flat_ok:
            overall_passed = False
        elif allow_blocks:
            overall_passed = any_allow_matched
        else:
            overall_passed = default_allow

        return overall_passed, results

    def _eval_flat_policy(
        self,
        *,
        default_allow: bool | None,
        flat_lines: list[str],
        input_payload: dict[str, Any],
    ) -> tuple[bool, list[RegoRuleResult]]:
        results: list[RegoRuleResult] = []
        overall_passed = True

        if default_allow is False and not flat_lines:
            return False, [
                RegoRuleResult(
                    passed=False,
                    rule_id="default_deny",
                    message="Default allow = false with no matching allow rules.",
                )
            ]

        for idx, line in enumerate(flat_lines, start=1):
            rule_id = f"rule_{idx}"
            if "allow = true" in line:
                results.append(
                    RegoRuleResult(
                        passed=True,
                        rule_id=rule_id,
                        message="Explicit allow rule evaluated.",
                    )
                )
            elif "deny = true" in line:
                overall_passed = False
                results.append(
                    RegoRuleResult(
                        passed=False,
                        rule_id=rule_id,
                        message="Deny condition evaluated.",
                    )
                )
            elif any(op in line for op in _COMPARISON_OPS) or " in " in line:
                passed = self._eval_expression(line, input_payload)
                if not passed:
                    overall_passed = False
                results.append(
                    RegoRuleResult(
                        passed=passed,
                        rule_id=rule_id,
                        message=f"Evaluated condition: {line}",
                    )
                )
            else:
                results.append(
                    RegoRuleResult(
                        passed=True,
                        rule_id=rule_id,
                        message=f"Evaluated statement: {line}",
                    )
                )

        if not results:
            passed_default = default_allow if default_allow is not None else True
            results.append(
                RegoRuleResult(
                    passed=passed_default,
                    rule_id="default_pass" if passed_default else "default_deny",
                    message=(
                        "No policy rules specified."
                        if passed_default
                        else "Default deny policy enforced."
                    ),
                )
            )
            overall_passed = passed_default

        return overall_passed, results

    def evaluate_payload(
        self,
        payload: dict[str, Any],
    ) -> tuple[bool, list[RegoRuleResult]]:
        """Evaluate payload against EAOS 3-rule constitutional baseline policy."""
        denied_flag = payload.get("denied") is True or payload.get("allow") is False
        bypass_flag = bool(payload.get("bypass_opa") or payload.get("bypass_governance"))
        boundary_flag = bool(
            payload.get("boundary_violation") or payload.get("layer_violation")
        )

        r1_ok = not denied_flag
        r2_ok = not bypass_flag
        r3_ok = not boundary_flag

        results = [
            RegoRuleResult(
                passed=r1_ok,
                rule_id="rule_1_version",
                message=(
                    "Version & explicit authorization check passed."
                    if r1_ok
                    else "Payload explicitly denied by authorization rule."
                ),
            ),
            RegoRuleResult(
                passed=r2_ok,
                rule_id="rule_2_environment",
                message=(
                    "Environment & OPA non-bypass guard passed."
                    if r2_ok
                    else "Forbidden OPA/governance bypass directive detected."
                ),
            ),
            RegoRuleResult(
                passed=r3_ok,
                rule_id="rule_3_boundary",
                message=(
                    "Hexagonal boundary rule passed."
                    if r3_ok
                    else "Architectural boundary violation flagged in payload."
                ),
            ),
        ]
        return (r1_ok and r2_ok and r3_ok), results

    def _eval_expression(self, line: str, input_payload: dict[str, Any]) -> bool:
        """Evaluate one Rego comparison or membership statement."""
        clean = line.strip().rstrip(";")
        if not clean:
            return True
        if clean.startswith("not "):
            inner = clean[4:].strip()
            return not self._eval_expression(inner, input_payload)

        for op in _COMPARISON_OPS:
            if op in clean:
                left_raw, right_raw = clean.split(op, 1)
                return self._compare(left_raw.strip(), op, right_raw.strip(), input_payload)

        if " in " in clean:
            left_raw, right_raw = clean.split(" in ", 1)
            lhs = self._resolve_operand(left_raw.strip(), input_payload)
            rhs = self._resolve_operand(right_raw.strip(), input_payload)
            if lhs is _UNDEFINED or rhs is _UNDEFINED:
                return False
            if isinstance(rhs, (list, tuple, set, str)):
                return lhs in rhs
            return False

        # Bare truthy reference e.g. `input.authenticated`
        if clean.startswith("input."):
            val = self._resolve_path(clean, input_payload)
            return val is not _UNDEFINED and bool(val)
        return True

    def _compare(
        self,
        left_raw: str,
        op: str,
        right_raw: str,
        input_payload: dict[str, Any],
    ) -> bool:
        lhs = self._resolve_operand(left_raw, input_payload)
        rhs = self._resolve_operand(right_raw, input_payload)
        if lhs is _UNDEFINED or rhs is _UNDEFINED:
            return False

        if op == "==":
            return self._values_equal(lhs, rhs)
        if op == "!=":
            return not self._values_equal(lhs, rhs)

        try:
            lnum = float(lhs)
            rnum = float(rhs)
        except (TypeError, ValueError):
            return False

        if op == ">=":
            return lnum >= rnum
        if op == "<=":
            return lnum <= rnum
        if op == ">":
            return lnum > rnum
        if op == "<":
            return lnum < rnum
        return False

    @staticmethod
    def _values_equal(lhs: Any, rhs: Any) -> bool:
        if isinstance(lhs, bool) and isinstance(rhs, str):
            return str(lhs).lower() == rhs.lower()
        if isinstance(rhs, bool) and isinstance(lhs, str):
            return lhs.lower() == str(rhs).lower()
        if isinstance(lhs, (int, float)) and isinstance(rhs, (int, float)):
            return float(lhs) == float(rhs)
        return str(lhs) == str(rhs)

    def _resolve_operand(self, token: str, input_payload: dict[str, Any]) -> Any:
        if token.startswith("input."):
            return self._resolve_path(token, input_payload)
        if (token.startswith('"') and token.endswith('"')) or (
            token.startswith("'") and token.endswith("'")
        ):
            return token[1:-1]
        if token.startswith("[") and token.endswith("]"):
            inner = token[1:-1].strip()
            if not inner:
                return []
            return [
                self._resolve_operand(item.strip(), input_payload)
                for item in inner.split(",")
            ]
        lowered = token.lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
        if lowered == "null":
            return None
        try:
            return float(token) if "." in token else int(token)
        except ValueError:
            return token

    def _resolve_path(
        self,
        path: str,
        data: dict[str, Any],
    ) -> Any:
        """Resolve dot-separated path from input payload; return _UNDEFINED if missing."""
        clean_path = path[6:] if path.startswith("input.") else path
        keys = clean_path.split(".")
        curr: Any = data
        for key in keys:
            if isinstance(curr, dict) and key in curr:
                curr = curr[key]
            else:
                return _UNDEFINED
        return curr
