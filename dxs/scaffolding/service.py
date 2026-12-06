from __future__ import annotations

from pathlib import Path

from dxs.contracts.scaffolding import ScaffoldResult


def scaffold_capability(
    root: Path,
    name: str,
) -> ScaffoldResult:
    target = root / name if not str(name).startswith(str(root)) else Path(name)
    pkg_name = target.name

    created: list[Path] = []
    skipped: list[Path] = []

    files_to_create = {
        "domain/__init__.py": '"""Domain layer package boundary."""\n',
        "application/__init__.py": '"""Application layer package boundary."""\n',
        "ports/__init__.py": '"""Ports layer package boundary."""\n',
        "adapters/__init__.py": '"""Adapters layer package boundary."""\n',
        "tests/__init__.py": '"""Tests package boundary."""\n',
        "README.md": f"# {pkg_name}\n\nArchitecture-aware capability scaffold.\n",
        "pyproject.toml": f"""[project]
name = "eaos-{pkg_name}"
version = "0.1.0"
description = "EAOS {pkg_name} capability package"
requires-python = ">=3.14"
dependencies = []

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["domain", "application", "ports", "adapters"]
""",
    }

    for relative, content in files_to_create.items():
        path = target / relative

        if path.exists():
            skipped.append(path)
            continue

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        path.write_text(
            content,
            encoding="utf-8",
        )

        created.append(path)

    return ScaffoldResult(
        target,
        tuple(created),
        tuple(skipped),
    )


class ScaffoldingService:
    def scaffold(
        self,
        root: Path,
        name: str,
    ) -> ScaffoldResult:
        return scaffold_capability(
            root=root,
            name=name,
        )


__all__ = [
    "ScaffoldingService",
    "scaffold_capability",
]
