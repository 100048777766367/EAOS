"""Infrastructure adapter loading declarative Policy-as-Code YAML manifests."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict


class PolicyManifestDTO(BaseModel):
    """Value object representing a declarative Policy-as-Code manifest."""

    model_config = ConfigDict(frozen=True)

    policy_id: str
    category: str
    version: str
    file_path: str
    name: str = ""
    rules_count: int = 0
    sha256_hash: str = ""


class PolicyManifestLoader:
    """Loader discovering and parsing policy manifests across 7 categories."""

    CATEGORIES: tuple[str, ...] = (
        "ai",
        "architecture",
        "compliance",
        "engineering",
        "governance",
        "quality",
        "security",
    )

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir: Path = (root_dir or Path(".")).resolve()
        self.policies_dir: Path = self.root_dir / "policies"

    @staticmethod
    def _parse_yaml_metadata(path: Path) -> dict[str, Any]:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
        return raw if isinstance(raw, dict) else {}

    def discover_policies(self) -> list[PolicyManifestDTO]:
        """Scan all 7 policy subdirectories and parse declarative YAML metadata."""
        results: list[PolicyManifestDTO] = []
        if not self.policies_dir.exists():
            return results

        for cat in self.CATEGORIES:
            cat_dir = self.policies_dir / cat
            if not (cat_dir.exists() and cat_dir.is_dir()):
                continue
            for item in sorted(cat_dir.iterdir()):
                if not (
                    item.is_file()
                    and item.suffix in (".yaml", ".yml")
                    and not item.name.startswith(".")
                ):
                    continue
                meta = self._parse_yaml_metadata(item)
                rules = meta.get("rules")
                rules_count = len(rules) if isinstance(rules, list) else 0
                digest = hashlib.sha256(item.read_bytes()).hexdigest()
                results.append(
                    PolicyManifestDTO(
                        policy_id=str(meta.get("policy_id") or item.stem),
                        category=cat,
                        version=str(meta.get("version") or "1.0.0"),
                        file_path=str(item.relative_to(self.root_dir)),
                        name=str(meta.get("name") or item.stem),
                        rules_count=rules_count,
                        sha256_hash=digest,
                    )
                )

        return results
