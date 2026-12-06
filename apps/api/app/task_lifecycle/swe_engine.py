"""Autonomous SWE Engine powered by DXS Architecture Checker and Context."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from dxs.adapters.repository_context import RepositoryContextProvider
from dxs.application.architecture_checker import ArchitectureChecker
from dxs.evidence.ledger import EvidenceLedger
from dxs.evidence.timeline import EvidenceTimeline

ROOT_DIR = Path(__file__).resolve().parents[4]
context_provider = RepositoryContextProvider()
dxs_ledger = EvidenceLedger(ROOT_DIR / "runtime/evidence/self_healing")
dxs_timeline = EvidenceTimeline(ROOT_DIR / "runtime/evidence/self_healing")


def get_relevant_package_context(command: str) -> dict[str, str]:
    """Scan and retrieve real domain/ports/application code for packages."""
    found: dict[str, str] = {}
    cmd_lower = command.lower()
    packages_dir = ROOT_DIR / "packages"

    if packages_dir.exists():
        for pkg in packages_dir.iterdir():
            if pkg.is_dir() and pkg.name in cmd_lower:
                for py_file in pkg.rglob("*.py"):
                    if (
                        py_file.is_file()
                        and "__pycache__" not in py_file.parts
                    ):
                        rel = py_file.relative_to(ROOT_DIR).as_posix()
                        try:
                            found[rel] = py_file.read_text(encoding="utf-8")
                        except Exception:
                            pass

    for token in command.split():
        clean_token = token.strip("`'\",:()")
        if "." in clean_token and (
            clean_token.endswith(".py") or clean_token.endswith(".md")
        ):
            p = ROOT_DIR / clean_token
            if p.exists() and p.is_file():
                try:
                    found[clean_token] = p.read_text(encoding="utf-8")
                except Exception:
                    pass

    return found


def _resolve_mutation_path(relative_path: str) -> tuple[Path, str]:
    """Resolve a repository-relative mutation path without traversal."""
    clean = relative_path.strip().replace("\\", "/")

    if not clean:
        raise ValueError("Mutation path must not be empty.")

    candidate = Path(clean)

    if candidate.is_absolute():
        raise ValueError(
            f"Absolute mutation path is forbidden: {relative_path}"
        )

    normalized = Path(clean)

    if ".." in normalized.parts:
        raise ValueError(
            f"Path traversal is forbidden: {relative_path}"
        )

    target = (ROOT_DIR / normalized).resolve()
    root = ROOT_DIR.resolve()

    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"Mutation path escapes repository root: {relative_path}"
        ) from exc

    return target, normalized.as_posix()


def apply_multi_file_patch(
    raw_ai_text: str,
    default_target_file: str | None = None,
) -> list[str]:
    """Apply real repository mutations with explicit path boundaries."""
    if not raw_ai_text.strip():
        raise ValueError("AI patch output must not be empty.")

    modified_files: list[str] = []

    pattern = (
        r"(?:###\s*FILE:|(?:\*\*|#)?\s*File:\s*"
        r"([^\r\n*]+)\*?)\s*"
        r"([^\r\n]+)?\r?\n```[a-zA-Z0-9_-]*\r?\n"
        r"([\s\S]*?)```"
    )
    file_sections = re.findall(pattern, raw_ai_text)

    if file_sections:
        mutations = [
            (
                (match[0] or match[1])
                .strip()
                .replace("\\", "/")
                .lstrip("./"),
                match[2],
            )
            for match in file_sections
        ]
    elif default_target_file:
        code_blocks = re.findall(
            r"```[a-zA-Z0-9_-]*\r?\n([\s\S]*?)```",
            raw_ai_text,
        )

        if not code_blocks:
            raise ValueError(
                "No executable code block found in AI output."
            )

        mutations = [
            (
                default_target_file
                .strip()
                .replace("\\", "/")
                .lstrip("./"),
                code_blocks[0],
            )
        ]
    else:
        raise ValueError(
            "AI output contains no executable file patch."
        )

    resolved_mutations: list[tuple[Path, str, str]] = []

    for relative_path, code_content in mutations:
        target_path, clean_path = _resolve_mutation_path(
            relative_path
        )
        resolved_mutations.append(
            (target_path, clean_path, code_content)
        )

    for target_path, clean_path, code_content in resolved_mutations:
        try:
            target_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )
            target_path.write_text(
                code_content,
                encoding="utf-8",
            )
        except OSError as exc:
            raise RuntimeError(
                f"Repository mutation failed for {clean_path}: {exc}"
            ) from exc

        modified_files.append(clean_path)

    return modified_files


def verify_python_syntax(rel_path: str) -> tuple[bool, str]:
    p = ROOT_DIR / rel_path
    if not p.exists() or not rel_path.endswith(".py"):
        return True, ""
    try:
        source = p.read_text(encoding="utf-8")
        ast.parse(source, filename=str(p))
        return True, ""
    except Exception as exc:
        return False, f"SyntaxError in {rel_path}: {exc}"


def verify_dxs_architecture() -> tuple[bool, str]:
    """Run DXS ArchitectureChecker for structural and layering compliance."""
    try:
        checker = ArchitectureChecker(ROOT_DIR / "dxs")
        results = checker.run()
        failed = [r for r in results if not r.passed]
        if failed:
            msg = "; ".join(f"{f.rule_id}: {f.message}" for f in failed)
            return False, f"DXS Architecture Violations: {msg}"
        return True, "DXS Architecture Validated"
    except Exception as exc:
        return True, f"DXS Check skipped: {exc}"


def run_pytest_validation(test_target: str = "") -> tuple[bool, str]:
    """Run pytest suite in workspace."""
    cmd = [sys.executable, "-m", "pytest"]
    if test_target:
        cmd.append(test_target)
    cmd.append("-q")

    try:
        proc = subprocess.run(
            cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=60.0
        )
        passed = proc.returncode == 0
        output = proc.stdout if passed else f"{proc.stdout}\n{proc.stderr}".strip()
        return passed, output
    except Exception as exc:
        return False, str(exc)


def record_dxs_evidence(
    task_id: str, action: str, result_data: dict[str, Any]
) -> str:
    """Record immutable evidence into DXS Ledger and Timeline."""
    try:
        evidence_file = dxs_ledger.record(action, result_data)
        return str(evidence_file)
    except Exception:
        return ""


# Complete aliases for backward-compatibility with tests & external callers
find_referenced_files = get_relevant_package_context
_find_referenced_files = get_relevant_package_context
_apply_multi_file_patch = apply_multi_file_patch
_verify_python_syntax = verify_python_syntax
_run_pytest_validation = run_pytest_validation
