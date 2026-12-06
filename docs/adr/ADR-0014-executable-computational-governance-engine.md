# ADR-0014: Executable Computational Governance & Live Policy-as-Code Enforcement Engine

## Metadata
- **ID:** ADR-0014
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-36A655E8` · **Evolution TX:** `TX-EVO-A93F1F6E`
- **Scope:** `packages/evolution/infrastructure/rego_compiler.py`, `packages/policy_engine/infrastructure/{policy_bundle,policy_manifest_loader,rules_evaluator}.py`, `policies/policy_manifest_loader.py`, `apps/api/middleware/policy_middleware.py`, `apps/api/app/container.py`, `apps/api/app/routers/governance.py`, `apps/api/app/capability_contracts.py`
- **Related:** `ADR-006`, `ADR-0011`, `ADR-0012`, `ADR-0013`, `ROADMAP.md` (Computational Governance)

## Context
`ROADMAP.md` highlighted **Computational Governance (10%)** as the single lowest-maturity pillar in EAOS. Real codebase audit uncovered four concrete breaks blocking live Policy-as-Code execution:
1. `NativeRegoCompiler.compile_and_eval()` failed unconditionally on EAOS's own `policies/security/rbac.rego` and `policies/security/zero_trust.rego` because it treated `default allow = false` as an immediate deny without parsing `allow { ... }` blocks or `!=` operators, while `evaluate_payload()` returned 3 hardcoded `passed=True` results without inspecting its input.
2. `apps/api/middleware/policy_middleware.py` (`PolicyEnforcementMiddleware`) was a pure no-op pass-through that forwarded every HTTP request unchecked.
3. `POST /governance/policy/reload` returned `{"status": "RELOADED"}` without reading, compiling, or hashing any file under `policies/`.
4. `LocalRulesEvaluatorEngine.evaluate_all()` returned `passed=True` for every rule without parsing YAML content or checking runtime context violations.

## Decision
1. **Real OPA Rego Compiler Semantics:** Upgrade `NativeRegoCompiler` to evaluate `default allow`, disjunctive `allow { ... }` / `allow if { ... }` blocks, overriding `deny { ... }` blocks, comparison/membership operators (`==`, `!=`, `>=`, `<=`, `>`, `<`, `in`), fail-closed undefined-variable semantics, and genuine 3-rule constitutional payload validation in `evaluate_payload()`.
2. **Compiled Policy-as-Code Bundle:** Implement `ComputationalPolicyBundleService` in `packages/policy_engine/infrastructure/policy_bundle.py` to compile all 7 policy domains (YAML + Rego) under `policies/` with deterministic SHA-256 bundle digests, atomic hot-reload, domain rule enforcement, and cryptographic decision evidence; upgrade `PolicyManifestLoader`, `PolicyManifestLoaderEngine`, and `LocalRulesEvaluatorEngine`.
3. **Fail-Closed Ingress Guard Middleware:** Replace the no-op `PolicyEnforcementMiddleware` with live ASGI checks blocking path traversal (`..`, `%2e%2e`, `\x00`) and constitutional bypass headers (`X-EAOS-Bypass-OPA: true`) with HTTP 403, evaluating declared `X-EAOS-Policy` headers against the live compiled bundle, and stamping `X-EAOS-Policy-Evaluated` & `X-EAOS-Policy-Bundle` provenance headers on responses.
4. **Live Governance Gateway Endpoints:** Upgrade `POST /governance/policy/reload` to recompile the bundle and expose `GET /governance/policies`, `POST /governance/policies/evaluate/{policy_name}`, and `GET /governance/rules/evaluate`, synced in `capability_contracts.py`.

## Verification
- Verified by `tests/test_sprint4_computational_governance.py`, `tests/unit/governance/test_policy_manifest_loader.py`, `tests/unit/policies/test_policies_package.py`, full Sprint 1–3 regression suites, `ruff check`, `mypy --follow-imports=silent`, and `.eaos/runtime/` re-materialization.
