"""Strict Architecture Verification: Autonomous SWE Loop & File Mutation Invariants."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from apps.api.app.task_lifecycle import (
    TaskLifecycleService,
    TaskState,
)
from apps.api.app.task_lifecycle.swe_engine import (
    apply_multi_file_patch as _apply_multi_file_patch,
)
from apps.api.app.task_lifecycle.swe_engine import (
    verify_python_syntax as _verify_python_syntax,
)

ROOT_DIR = Path(__file__).resolve().parents[1]


def test_zero_fake_mock_fallback_enforcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that when AI is unavailable, system fails explicitly without fake mocks."""
    from apps.api.app.task_lifecycle import recovery_engine as rec_mod
    from apps.api.app.task_lifecycle import service as svc_mod
    from apps.api.app.task_lifecycle.self_healing_engine import self_healing_engine
    from apps.api.app.task_lifecycle.wal_ledger import WalLedgerService

    # Tắt toàn bộ Provider trong môi trường test và cô lập WAL
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEYS", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:99999")

    isolated_wal = WalLedgerService(tmp_path / "wal_tasks.jsonl")
    monkeypatch.setattr(svc_mod, "wal_ledger_service", isolated_wal)
    monkeypatch.setattr(self_healing_engine, "_ledger", isolated_wal)
    monkeypatch.setattr(rec_mod.wal_recovery_engine, "_ledger", isolated_wal)

    async def _run_and_wait() -> Any:
        service = TaskLifecycleService()
        submitted = await service.submit("/goal update test file", "planner")
        current = submitted
        for _ in range(150):
            latest = service.get(submitted.task_id)
            if latest is not None:
                current = latest
                if current.lifecycle_state in {
                    TaskState.FAILED,
                    TaskState.COMPLETED,
                    TaskState.DENIED,
                }:
                    break
            await asyncio.sleep(0.02)
        return current

    status = asyncio.run(_run_and_wait())

    assert status.lifecycle_state == TaskState.FAILED
    assert (
        "Live AI Execution Failed" in str(status.error)
        or "Connection" in str(status.error)
        or "AI" in str(status.error)
        or "unavailable" in str(status.error).lower()
        or "fail" in str(status.error).lower()
    )
    assert "(Offline deterministic plan" not in str(status.output)


def test_real_multi_file_patch_mutation() -> None:
    """Verify multi-file patch parser writes real files and verifies syntax."""
    sample_ai_output = (
        "Here is the solution:\n"
        "### FILE: tests/tmp_sample_module.py\n"
        "```python\n"
        "def calculate_architecture_score() -> int:\n"
        "    return 100\n"
        "```\n"
    )
    modified = _apply_multi_file_patch(sample_ai_output)
    assert "tests/tmp_sample_module.py" in modified

    target_file = ROOT_DIR / "tests/tmp_sample_module.py"
    try:
        assert target_file.exists()
        assert "def calculate_architecture_score" in target_file.read_text(encoding="utf-8")
    finally:
        if target_file.exists():
            target_file.unlink()


def test_syntax_verification_rejects_broken_code() -> None:
    """Verify that invalid Python syntax is rejected during verification."""
    bad_code_file = ROOT_DIR / "tests/tmp_broken_syntax.py"
    bad_code_file.write_text("def broken_func(:\n    return\n", encoding="utf-8")

    try:
        ok, err_msg = _verify_python_syntax("tests/tmp_broken_syntax.py")
        assert ok is False
        assert "SyntaxError" in err_msg
    finally:
        if bad_code_file.exists():
            bad_code_file.unlink()
