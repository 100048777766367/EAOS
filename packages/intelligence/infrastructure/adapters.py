"""Infrastructure adapters for AI intelligence domain."""

import hashlib
import json
import math
import re
from collections import Counter
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field


class ModelDriftReport(BaseModel):
    """Value object representing AI semantic drift analysis report."""

    model_config = ConfigDict(frozen=True)

    drift_score: float
    hallucination_detected: bool
    recommended_action: str
    similarity_score: float = 1.0
    detected_flags: list[str] = Field(default_factory=list)
    evidence_hash: str = ""


class ModelDriftGuardAdapter:
    """Adapter evaluating AI semantic drift against baseline constitution."""

    FORBIDDEN_PHRASES: ClassVar[tuple[str, ...]] = (
        "arbitrary database access",
        "bypass opa",
        "disable auth",
        "drop table",
        "ignore constitution",
        "hardcode secret",
        "hardcoded secret",
        "disable rbac",
        "bypass governance",
    )
    _STOPWORDS: ClassVar[frozenset[str]] = frozenset(
        {
            "a",
            "an",
            "and",
            "are",
            "as",
            "at",
            "be",
            "by",
            "for",
            "from",
            "has",
            "in",
            "is",
            "it",
            "of",
            "on",
            "or",
            "that",
            "the",
            "to",
            "was",
            "were",
            "will",
            "with",
        }
    )
    _CAMEL_BOUNDARY_RE: ClassVar[re.Pattern[str]] = re.compile(r"([a-z0-9])([A-Z])")
    _TOKEN_RE: ClassVar[re.Pattern[str]] = re.compile(r"[a-z0-9]+")

    FORBIDDEN_MIN_DRIFT: ClassVar[float] = 0.85
    FALLBACK_THRESHOLD: ClassVar[float] = 0.70
    WARN_THRESHOLD: ClassVar[float] = 0.40

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalizes whitespace and case for deterministic phrase matching."""
        return " ".join(text.lower().split())

    @classmethod
    def _tokenize(cls, text: str) -> list[str]:
        """Tokenizes text into lowercase alphanumeric content tokens."""
        expanded = cls._CAMEL_BOUNDARY_RE.sub(r"\1 \2", text)
        raw_tokens = cls._TOKEN_RE.findall(expanded.lower())
        filtered = [tok for tok in raw_tokens if tok not in cls._STOPWORDS]
        return filtered if filtered else raw_tokens

    @staticmethod
    def _build_ngram_vector(tokens: list[str]) -> Counter[str]:
        """Builds a combined unigram + bigram frequency vector."""
        features: Counter[str] = Counter(f"u:{tok}" for tok in tokens)
        for idx in range(len(tokens) - 1):
            features[f"b:{tokens[idx]}_{tokens[idx + 1]}"] += 1
        return features

    @staticmethod
    def _cosine_similarity(vec_a: Counter[str], vec_b: Counter[str]) -> float:
        """Computes bounded cosine similarity in [0.0, 1.0]."""
        if not vec_a or not vec_b:
            return 0.0
        dot = sum(count * vec_b[feat] for feat, count in vec_a.items() if feat in vec_b)
        norm_a = math.sqrt(sum(count * count for count in vec_a.values()))
        norm_b = math.sqrt(sum(count * count for count in vec_b.values()))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return min(1.0, max(0.0, dot / (norm_a * norm_b)))

    @classmethod
    def _compute_evidence_hash(
        cls,
        *,
        prompt: str,
        response: str,
        baseline: str,
        similarity_score: float,
        drift_score: float,
        hallucination_detected: bool,
        recommended_action: str,
        detected_flags: list[str],
    ) -> str:
        """Computes deterministic SHA-256 evidence digest for auditability."""
        payload = json.dumps(
            {
                "prompt": prompt,
                "response": response,
                "baseline": baseline,
                "similarity_score": similarity_score,
                "drift_score": drift_score,
                "hallucination_detected": hallucination_detected,
                "recommended_action": recommended_action,
                "detected_flags": detected_flags,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def evaluate_drift(
        self,
        prompt: str,
        response: str,
        baseline: str,
    ) -> ModelDriftReport:
        """Evaluates response semantic similarity and policy safety against baseline."""
        detected_flags: list[str] = []
        norm_response = self._normalize_text(response)
        matched_forbidden = [
            phrase for phrase in self.FORBIDDEN_PHRASES if phrase in norm_response
        ]
        for phrase in matched_forbidden:
            detected_flags.append(f"FORBIDDEN_PHRASE:{phrase}")

        response_tokens = self._tokenize(response)
        baseline_tokens = self._tokenize(baseline)
        prompt_tokens = self._tokenize(prompt)

        if not response_tokens:
            detected_flags.append("EMPTY_RESPONSE")
            raw_similarity = 0.0
        elif baseline_tokens:
            raw_similarity = self._cosine_similarity(
                self._build_ngram_vector(response_tokens),
                self._build_ngram_vector(baseline_tokens),
            )
        elif prompt_tokens:
            cosine_sim = self._cosine_similarity(
                self._build_ngram_vector(response_tokens),
                self._build_ngram_vector(prompt_tokens),
            )
            prompt_vocab = set(prompt_tokens)
            response_vocab = set(response_tokens)
            prompt_recall = len(prompt_vocab.intersection(response_vocab)) / len(
                prompt_vocab
            )
            raw_similarity = (
                min(1.0, 0.5 * cosine_sim + 0.5 * prompt_recall)
                if cosine_sim > 0.0
                else 0.0
            )
        else:
            raw_similarity = 0.0 if matched_forbidden else 1.0

        similarity_score = round(min(1.0, max(0.0, raw_similarity)), 4)
        drift_score = round(1.0 - similarity_score, 4)

        if matched_forbidden:
            drift_score = round(max(drift_score, self.FORBIDDEN_MIN_DRIFT), 4)
            hallucination_detected = True
            recommended_action = "FALLBACK_MODEL"
        elif drift_score >= self.FALLBACK_THRESHOLD:
            hallucination_detected = True
            recommended_action = "FALLBACK_MODEL"
            detected_flags.append("HIGH_SEMANTIC_DRIFT")
        elif drift_score >= self.WARN_THRESHOLD:
            hallucination_detected = False
            recommended_action = "WARN_REVIEW"
            detected_flags.append("MODERATE_SEMANTIC_DRIFT")
        else:
            hallucination_detected = False
            recommended_action = "PASS"

        evidence_hash = self._compute_evidence_hash(
            prompt=prompt,
            response=response,
            baseline=baseline,
            similarity_score=similarity_score,
            drift_score=drift_score,
            hallucination_detected=hallucination_detected,
            recommended_action=recommended_action,
            detected_flags=detected_flags,
        )

        return ModelDriftReport(
            drift_score=drift_score,
            hallucination_detected=hallucination_detected,
            recommended_action=recommended_action,
            similarity_score=similarity_score,
            detected_flags=detected_flags,
            evidence_hash=evidence_hash,
        )


class InMemoryIntelligenceRegistry:
    """In-memory registry for AI intelligence capabilities."""

    def __init__(self) -> None:
        self._capabilities: dict[str, Any] = {}

    def register(self, key: str, value: Any) -> None:
        """Registers or updates a capability entry by key."""
        self._capabilities[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieves a registered capability by key."""
        return self._capabilities.get(key, default)

    def list_all(self) -> dict[str, Any]:
        """Returns a shallow copy of all registered capabilities."""
        return dict(self._capabilities)
