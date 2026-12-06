"""Local operational rule evaluator engine for EAOS rules catalog."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict


class RuleDefinitionDTO(BaseModel):
    """Value object representing a declarative local rule definition."""

    model_config = ConfigDict(frozen=True)

    rule_id: str
    category: str
    description: str
    enabled: bool
    file_path: str


class RuleEvaluationResultDTO(BaseModel):
    """Value object representing the result of a rule evaluation."""

    model_config = ConfigDict(frozen=True)

    rule_id: str
    category: str
    passed: bool
    message: str


class LocalRulesEvaluatorEngine:
    """Evaluator engine discovering and verifying rules across 8 categories."""

    CATEGORIES: tuple[str, ...] = (
        "ai",
        "architecture",
        "business",
        "compliance",
        "engineering",
        "quality",
        "runtime",
        "security",
    )

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir: Path = (root_dir or Path(".")).resolve()
        self.rules_dir: Path = self.root_dir / "rules"

    @staticmethod
    def _load_rule_yaml(path: Path) -> dict[str, Any]:
        try:
            parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def discover_rules(self) -> list[RuleDefinitionDTO]:
        """Scan all 8 rule subdirectories for YAML rule definitions."""
        results: list[RuleDefinitionDTO] = []
        if not self.rules_dir.exists():
            return results

        for cat in self.CATEGORIES:
            cat_dir = self.rules_dir / cat
            if not (cat_dir.exists() and cat_dir.is_dir()):
                continue
            for item in sorted(cat_dir.iterdir()):
                if not (
                    item.is_file()
                    and item.suffix in (".yaml", ".yml")
                    and not item.name.startswith(".")
                ):
                    continue
                meta = self._load_rule_yaml(item)
                desc = str(
                    meta.get("description")
                    or meta.get("name")
                    or f"Rule {item.stem} in {cat} category"
                )
                enabled = bool(meta.get("enabled", True))
                results.append(
                    RuleDefinitionDTO(
                        rule_id=f"{cat}/{item.stem}",
                        category=cat,
                        description=desc,
                        enabled=enabled,
                        file_path=str(item.relative_to(self.root_dir)),
                    )
                )

        return results

    def evaluate_all(
        self,
        context: dict[str, Any] | None = None,
    ) -> list[RuleEvaluationResultDTO]:
        """Evaluate all active operational rules against the provided runtime context."""
        ctx = context or {}
        violated_set = {str(v).lower() for v in ctx.get("violated_rules", [])}
        blocked_cats = {str(c).lower() for c in ctx.get("blocked_categories", [])}
        discovered = self.discover_rules()
        results: list[RuleEvaluationResultDTO] = []

        for rule in discovered:
            if not rule.enabled:
                results.append(
                    RuleEvaluationResultDTO(
                        rule_id=rule.rule_id,
                        category=rule.category,
                        passed=True,
                        message=f"Rule '{rule.rule_id}' disabled (skipped).",
                    )
                )
                continue

            failed = (
                rule.rule_id.lower() in violated_set
                or rule.category.lower() in blocked_cats
                or (
                    rule.category == "architecture"
                    and int(ctx.get("boundary_violations", 0)) > 0
                )
                or (rule.category == "security" and ctx.get("opa_denied") is True)
            )
            results.append(
                RuleEvaluationResultDTO(
                    rule_id=rule.rule_id,
                    category=rule.category,
                    passed=not failed,
                    message=(
                        f"Rule '{rule.rule_id}' VIOLATED under runtime context."
                        if failed
                        else f"Rule '{rule.rule_id}' evaluation passed."
                    ),
                )
            )
        return results
