"""FinOps AI Model Router and cost/latency optimizer for EAOS intelligence."""

import re
from dataclasses import dataclass
from typing import ClassVar

from pydantic import BaseModel, ConfigDict


@dataclass(frozen=True, slots=True)
class _ModelTier:
    """Internal specification of a routable LLM tier."""

    model: str
    provider: str
    estimated_cost_usd: float
    estimated_latency_ms: int
    tier_label: str


class ModelRoutingDecision(BaseModel):
    """Value object representing the routing decision for an AI task."""

    model_config = ConfigDict(frozen=True)

    selected_model: str
    reasoning_complexity: str
    estimated_cost_usd: float
    provider: str
    within_budget: bool = True
    within_latency_sla: bool = True
    estimated_latency_ms: int = 250
    routing_reason: str = ""


class FinOpsModelRouter:
    """Dynamic FinOps model router optimizing LLM selection by cost and SLA."""

    HIGH_COMPLEXITY_KEYWORDS: ClassVar[set[str]] = {
        "architecture",
        "proof",
        "refactor",
        "optimize",
        "analysis",
        "reasoning",
    }
    _TOKEN_RE: ClassVar[re.Pattern[str]] = re.compile(r"[a-z0-9]+")

    _TIER_LOCAL: ClassVar[_ModelTier] = _ModelTier(
        model="ollama/llama3",
        provider="Ollama-Local",
        estimated_cost_usd=0.000,
        estimated_latency_ms=120,
        tier_label="local-ollama",
    )
    _TIER_FAST: ClassVar[_ModelTier] = _ModelTier(
        model="gpt-4o-mini",
        provider="OpenAI",
        estimated_cost_usd=0.001,
        estimated_latency_ms=250,
        tier_label="fast-mini",
    )
    _TIER_REASONING: ClassVar[_ModelTier] = _ModelTier(
        model="deepseek/deepseek-r1",
        provider="DeepSeek",
        estimated_cost_usd=0.004,
        estimated_latency_ms=600,
        tier_label="reasoning-cost-optimized",
    )
    _TIER_FRONTIER: ClassVar[_ModelTier] = _ModelTier(
        model="claude-3-5-sonnet",
        provider="Anthropic",
        estimated_cost_usd=0.015,
        estimated_latency_ms=900,
        tier_label="frontier-reasoning",
    )

    def _assess_complexity(self, prompt: str) -> str:
        """Classifies task complexity as LOW, MEDIUM, or HIGH."""
        words = set(self._TOKEN_RE.findall(prompt.lower()))
        has_high_complexity = bool(words.intersection(self.HIGH_COMPLEXITY_KEYWORDS))
        prompt_len = len(prompt)

        if has_high_complexity or prompt_len > 500:
            return "HIGH"
        if prompt_len < 50:
            return "LOW"
        return "MEDIUM"

    def _candidate_chain(self, complexity: str) -> tuple[_ModelTier, ...]:
        """Returns candidate model tiers ordered from preferred to fallback."""
        if complexity == "HIGH":
            return (
                self._TIER_FRONTIER,
                self._TIER_REASONING,
                self._TIER_FAST,
                self._TIER_LOCAL,
            )
        if complexity == "MEDIUM":
            return (self._TIER_FAST, self._TIER_LOCAL)
        return (self._TIER_LOCAL,)

    def route_task(
        self,
        prompt: str,
        max_budget_usd: float = 0.05,
        max_latency_ms: int = 1000,
    ) -> ModelRoutingDecision:
        """Analyzes task prompt and routes to optimal LLM model within budget and SLA."""
        complexity = self._assess_complexity(prompt)
        candidates = self._candidate_chain(complexity)
        preferred = candidates[0]

        for tier in candidates:
            fits_budget = tier.estimated_cost_usd <= max_budget_usd
            fits_latency = tier.estimated_latency_ms <= max_latency_ms
            if fits_budget and fits_latency:
                if tier == preferred:
                    reason = (
                        f"Selected preferred {tier.tier_label} tier for {complexity} "
                        f"complexity within budget (${max_budget_usd:.4f}) and "
                        f"SLA ({max_latency_ms}ms)."
                    )
                else:
                    constraints: list[str] = []
                    if preferred.estimated_cost_usd > max_budget_usd:
                        constraints.append(f"budget <= ${max_budget_usd:.4f}")
                    if preferred.estimated_latency_ms > max_latency_ms:
                        constraints.append(f"latency SLA <= {max_latency_ms}ms")
                    constraint_desc = " and ".join(constraints) or "policy constraints"
                    reason = (
                        f"Downgraded {complexity} task from {preferred.model} to "
                        f"{tier.model} ({tier.tier_label}) to satisfy {constraint_desc}."
                    )
                return ModelRoutingDecision(
                    selected_model=tier.model,
                    reasoning_complexity=complexity,
                    estimated_cost_usd=tier.estimated_cost_usd,
                    provider=tier.provider,
                    within_budget=True,
                    within_latency_sla=True,
                    estimated_latency_ms=tier.estimated_latency_ms,
                    routing_reason=reason,
                )

        fallback = self._TIER_LOCAL
        within_budget = fallback.estimated_cost_usd <= max_budget_usd
        within_latency_sla = fallback.estimated_latency_ms <= max_latency_ms
        breaches: list[str] = []
        if not within_budget:
            breaches.append(
                f"budget ${max_budget_usd:.4f} < minimum ${fallback.estimated_cost_usd:.4f}"
            )
        if not within_latency_sla:
            breaches.append(
                f"latency SLA {max_latency_ms}ms < minimum {fallback.estimated_latency_ms}ms"
            )
        reason = (
            f"Fallback to {fallback.model} ({fallback.tier_label}) for {complexity} task; "
            f"unmet constraints: {'; '.join(breaches)}."
        )
        return ModelRoutingDecision(
            selected_model=fallback.model,
            reasoning_complexity=complexity,
            estimated_cost_usd=fallback.estimated_cost_usd,
            provider=fallback.provider,
            within_budget=within_budget,
            within_latency_sla=within_latency_sla,
            estimated_latency_ms=fallback.estimated_latency_ms,
            routing_reason=reason,
        )
