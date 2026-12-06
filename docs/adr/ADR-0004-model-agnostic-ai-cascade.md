# ADR-0004: Model-Agnostic Multi-Provider AI Cascade & Circuit Breaker

## Metadata
- **ID:** ADR-0004
- **Status:** Accepted
- **Scope:** `platforms/ai/`, `apps/api/app/task_lifecycle/ai_dispatcher.py`
- **Related:** `PROJECT_CONTEXT.md` (AD-009), `ARCHITECTURE_CONSTITUTION.md` (P12)

## Context
Relying on a single cloud LLM vendor exposes autonomous workflows to quota exhaustion, rate limits, latency spikes, and data-residency constraints in enterprise environments.

## Decision
Enforce strict **Model-Agnostic AI Orchestration**:
1. Core domain packages (`packages/*/domain/`) must never import vendor LLM SDKs (`openai`, `anthropic`, `langchain`, `litellm`).
2. `ai_dispatcher.py` and `MultiProviderResilientGateway` route inference through a resilient cascade with key rotation and circuit-breaker fallback: **Gemini** (round-robin keys) → **Groq** → **OpenRouter** → **Ollama Local** (`localhost:11434`).
3. Failed live inference must fail explicitly rather than fabricating fake mock success responses.

## Consequences
- Preserves continuous operation in both cloud-connected and air-gapped local Ollama deployments.
- Enforced by `tests/fitness/architecture/test_constitution_rules.py::test_rule_r12_r14_domain_isolation_no_llm_sdk` and `tests/test_autonomous_swe_lifecycle.py`.
