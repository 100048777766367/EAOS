"""Executable Computational Governance Policy Bundle Service (ADR-0014).

Compiles declarative YAML manifests (7 domains) and OPA Rego policies under `policies/`
into an auditable, SHA-256 sealed, hot-reloadable policy bundle evaluated in-process.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from packages.evolution.infrastructure.rego_compiler import NativeRegoCompiler


class CompiledRegoPolicyDTO(BaseModel):
    """Metadata and source hash of a compiled `.rego` policy file."""

    model_config = ConfigDict(frozen=True)

    policy_name: str
    package_name: str
    category: str
    file_path: str
    sha256_hash: str


class CompiledYamlPolicyDTO(BaseModel):
    """Metadata and parsed rule declarations for one YAML policy manifest."""

    model_config = ConfigDict(frozen=True)

    policy_id: str
    name: str
    category: str
    version: str
    file_path: str
    rules_count: int
    sha256_hash: str
    rules: list[dict[str, Any]] = Field(default_factory=list)


class PolicyBundleSummaryDTO(BaseModel):
    """Snapshot summary of the compiled Computational Governance Policy Bundle."""

    model_config = ConfigDict(frozen=True)

    bundle_sha256: str
    reload_count: int
    loaded_at: datetime
    categories_covered: list[str] = Field(default_factory=list)
    total_yaml_policies: int
    total_rego_policies: int
    total_rules: int
    yaml_policies: list[CompiledYamlPolicyDTO] = Field(default_factory=list)
    rego_policies: list[CompiledRegoPolicyDTO] = Field(default_factory=list)


class PolicyDecisionDTO(BaseModel):
    """Cryptographically verifiable computational governance evaluation decision."""

    model_config = ConfigDict(frozen=True)

    policy_name: str
    policy_kind: str
    allowed: bool
    bundle_sha256: str
    matched_rules: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    evaluation_ms: float
    evidence_hash: str
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ComputationalPolicyBundleService:
    """Hot-reloadable Policy-as-Code compiler and evaluator across all 7 EAOS domains."""

    CATEGORIES: tuple[str, ...] = (
        "ai",
        "architecture",
        "compliance",
        "engineering",
        "governance",
        "quality",
        "security",
    )

    def __init__(
        self,
        root_dir: Path | None = None,
        compiler: NativeRegoCompiler | None = None,
    ) -> None:
        self.root_dir = (root_dir or Path(".")).resolve()
        self.policies_dir = self.root_dir / "policies"
        self._compiler = compiler or NativeRegoCompiler()
        self._reload_count = 0
        self._loaded_at = datetime.now(UTC)
        self._bundle_sha256 = ""
        self._yaml_policies: list[CompiledYamlPolicyDTO] = []
        self._rego_policies: list[CompiledRegoPolicyDTO] = []
        self._rego_sources: dict[str, str] = {}
        self.reload()

    def reload(self) -> PolicyBundleSummaryDTO:
        """Rescan `policies/`, parse all YAML + Rego files, and recompute bundle SHA-256."""
        yaml_docs: list[CompiledYamlPolicyDTO] = []
        rego_docs: list[CompiledRegoPolicyDTO] = []
        rego_sources: dict[str, str] = {}
        digest_inputs: list[str] = []

        if self.policies_dir.is_dir():
            for path in sorted(self.policies_dir.rglob("*")):
                if not path.is_file() or path.name.startswith("."):
                    continue
                rel = path.relative_to(self.root_dir).as_posix()
                category = (
                    path.parent.name if path.parent != self.policies_dir else "root"
                )
                raw_bytes = path.read_bytes()
                file_hash = hashlib.sha256(raw_bytes).hexdigest()

                if path.suffix in (".yaml", ".yml"):
                    parsed = self._safe_load_yaml(raw_bytes.decode("utf-8", errors="replace"))
                    raw_rules = parsed.get("rules")
                    rules_list = (
                        [r for r in raw_rules if isinstance(r, dict)]
                        if isinstance(raw_rules, list)
                        else []
                    )
                    yaml_docs.append(
                        CompiledYamlPolicyDTO(
                            policy_id=str(parsed.get("policy_id") or path.stem),
                            name=str(parsed.get("name") or path.stem),
                            category=str(parsed.get("category") or category),
                            version=str(parsed.get("version") or "1.0.0"),
                            file_path=rel,
                            rules_count=len(rules_list),
                            sha256_hash=file_hash,
                            rules=rules_list,
                        )
                    )
                    digest_inputs.append(f"yaml:{rel}:{file_hash}")
                elif path.suffix == ".rego":
                    text = raw_bytes.decode("utf-8", errors="replace")
                    pkg = self._extract_rego_package(text) or path.stem
                    dto = CompiledRegoPolicyDTO(
                        policy_name=path.stem,
                        package_name=pkg,
                        category=category,
                        file_path=rel,
                        sha256_hash=file_hash,
                    )
                    rego_docs.append(dto)
                    rego_sources[path.stem.lower()] = text
                    rego_sources[pkg.lower()] = text
                    digest_inputs.append(f"rego:{rel}:{file_hash}")

        composite = hashlib.sha256("\n".join(digest_inputs).encode("utf-8")).hexdigest()
        self._yaml_policies = yaml_docs
        self._rego_policies = rego_docs
        self._rego_sources = rego_sources
        self._bundle_sha256 = composite
        self._reload_count += 1
        self._loaded_at = datetime.now(UTC)
        return self.get_bundle_summary()

    @property
    def bundle_sha256(self) -> str:
        return self._bundle_sha256

    def get_bundle_summary(self) -> PolicyBundleSummaryDTO:
        categories = sorted(
            {p.category for p in self._yaml_policies}
            | {r.category for r in self._rego_policies}
        )
        total_rules = sum(p.rules_count for p in self._yaml_policies) + len(
            self._rego_policies
        )
        return PolicyBundleSummaryDTO(
            bundle_sha256=self._bundle_sha256,
            reload_count=self._reload_count,
            loaded_at=self._loaded_at,
            categories_covered=categories,
            total_yaml_policies=len(self._yaml_policies),
            total_rego_policies=len(self._rego_policies),
            total_rules=total_rules,
            yaml_policies=list(self._yaml_policies),
            rego_policies=list(self._rego_policies),
        )

    def evaluate_rego_policy(
        self, policy_name: str, input_payload: dict[str, Any]
    ) -> PolicyDecisionDTO:
        """Evaluate a compiled `.rego` policy (e.g., `rbac`, `zero_trust`) fail-closed."""
        t0 = time.perf_counter()
        key = policy_name.strip().lower()
        script = self._rego_sources.get(key)
        if script is None:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
            violations = [f"Rego policy '{policy_name}' not found in compiled bundle."]
            return self._build_decision(
                policy_name=policy_name,
                policy_kind="rego",
                allowed=False,
                matched_rules=[],
                violations=violations,
                evaluation_ms=elapsed,
                input_payload=input_payload,
            )

        allowed, results = self._compiler.compile_and_eval(
            rego_script=script,
            input_payload=input_payload,
        )
        matched = [r.rule_id for r in results if r.passed]
        violations = [] if allowed else [r.message for r in results if not r.passed]
        elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
        return self._build_decision(
            policy_name=policy_name,
            policy_kind="rego",
            allowed=allowed,
            matched_rules=matched,
            violations=violations,
            evaluation_ms=elapsed,
            input_payload=input_payload,
        )

    def evaluate_domain_policies(
        self, category: str, context: dict[str, Any]
    ) -> PolicyDecisionDTO:
        """Evaluate declarative YAML rules for a specific EAOS policy domain."""
        t0 = time.perf_counter()
        cat_lower = category.strip().lower()
        domain_docs = [p for p in self._yaml_policies if p.category.lower() == cat_lower]
        if not domain_docs:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
            return self._build_decision(
                policy_name=category,
                policy_kind="domain_yaml",
                allowed=False,
                matched_rules=[],
                violations=[f"Policy domain '{category}' has no compiled YAML manifests."],
                evaluation_ms=elapsed,
                input_payload=context,
            )

        matched: list[str] = []
        violations: list[str] = []

        for doc in domain_docs:
            for rule in doc.rules:
                rid = str(rule.get("id") or f"{doc.policy_id}:rule")
                ok, reason = self._evaluate_yaml_rule(cat_lower, rule, context)
                if ok:
                    matched.append(rid)
                else:
                    violations.append(f"[{doc.policy_id}/{rid}] {reason}")

        elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
        return self._build_decision(
            policy_name=cat_lower,
            policy_kind="domain_yaml",
            allowed=len(violations) == 0,
            matched_rules=matched,
            violations=violations,
            evaluation_ms=elapsed,
            input_payload=context,
        )

    def evaluate_named_policy(
        self, policy_name: str, payload: dict[str, Any]
    ) -> PolicyDecisionDTO:
        """Dispatch evaluation to matching compiled `.rego` policy or domain YAML category."""
        key = policy_name.strip().lower()
        if key in self._rego_sources:
            return self.evaluate_rego_policy(key, payload)
        if key in self.CATEGORIES:
            return self.evaluate_domain_policies(key, payload)
        # Allow lookup by YAML policy_id
        for doc in self._yaml_policies:
            if doc.policy_id.lower() == key:
                return self.evaluate_domain_policies(doc.category, payload)
        return self.evaluate_rego_policy(policy_name, payload)

    @staticmethod
    def _evaluate_yaml_rule(
        category: str, rule: dict[str, Any], ctx: dict[str, Any]
    ) -> tuple[bool, str]:
        rid = str(rule.get("id", "")).upper()

        if "BUDGET" in rid and "limit" in rule and "cost_usd" in ctx:
            limit = float(rule["limit"])
            actual = float(ctx["cost_usd"])
            if actual > limit:
                return False, f"AI budget exceeded: cost_usd={actual} > limit={limit}"

        if "MODEL_AGNOSTIC" in rid and ctx.get("vendor_sdk_in_domain") is True:
            return False, "Vendor LLM SDK import detected inside inner domain layer."

        if "HEALTH_SCORE" in rid and "limit" in rule and "health_score" in ctx:
            minimum = float(rule["limit"])
            actual = float(ctx["health_score"])
            if actual < minimum:
                return False, f"Quality health score {actual} below mandatory minimum {minimum}."

        if "RATE_LIMITING" in rid and "capacity" in rule and "request_rate" in ctx:
            cap = float(rule["capacity"])
            actual = float(ctx["request_rate"])
            if actual > cap:
                return False, f"Rate limit capacity breached: {actual} > {cap}."

        if "SIGNATURE" in rid and ctx.get("signature_valid") is False:
            return False, "Mandatory post-quantum / cryptographic signature verification failed."

        if "MERKLE_PROOF" in rid and ctx.get("merkle_proof_present") is False:
            return False, "Mandatory Merkle audit proof missing from compliance payload."

        if "BFT_QUORUM" in rid:
            if ctx.get("vetoed") is True:
                return False, "Constitutional Council veto triggered."
            if "approvals" in ctx and "required_approvals" in ctx:
                if int(ctx["approvals"]) < int(ctx["required_approvals"]):
                    return (
                        False,
                        f"BFT quorum not met: {ctx['approvals']}/{ctx['required_approvals']}.",
                    )

        if category == "architecture":
            if int(ctx.get("boundary_violations", 0)) > 0:
                return (
                    False,
                    f"Architecture boundary violations detected: {ctx['boundary_violations']}.",
                )
            if ctx.get("bypass_opa") is True:
                return False, "OPA governance bypass violates Constitutional Architecture rules."

        if ctx.get("violated_rules") and rid in {
            str(v).upper() for v in ctx["violated_rules"]
        }:
            return False, f"Rule {rid} explicitly flagged as violated in evaluation context."

        return True, "ok"

    def _build_decision(
        self,
        *,
        policy_name: str,
        policy_kind: str,
        allowed: bool,
        matched_rules: list[str],
        violations: list[str],
        evaluation_ms: float,
        input_payload: dict[str, Any],
    ) -> PolicyDecisionDTO:
        canonical = json.dumps(
            {
                "policy_name": policy_name,
                "policy_kind": policy_kind,
                "allowed": allowed,
                "bundle_sha256": self._bundle_sha256,
                "matched_rules": matched_rules,
                "violations": violations,
                "input_keys": sorted(input_payload.keys()),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        evidence_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return PolicyDecisionDTO(
            policy_name=policy_name,
            policy_kind=policy_kind,
            allowed=allowed,
            bundle_sha256=self._bundle_sha256,
            matched_rules=matched_rules,
            violations=violations,
            evaluation_ms=evaluation_ms,
            evidence_hash=evidence_hash,
        )

    @staticmethod
    def _safe_load_yaml(text: str) -> dict[str, Any]:
        try:
            data = yaml.safe_load(text)
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _extract_rego_package(text: str) -> str:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("package "):
                return stripped.split(" ", 1)[1].strip()
        return ""
