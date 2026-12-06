"""Contract Tests A-F for EAOS_SWE_Agent & Closed-Loop Self-Healing."""

from __future__ import annotations

from pathlib import Path

from eaos_swe_agent import (
    ChangeSet,
    EAOS_SWE_Agent,
    SWELifecycleState,
    VerificationReport,
)
from packages.knowledge.infrastructure.error_history_store import ErrorHistoryStore
from packages.knowledge.infrastructure.repo_docs_vault_adapter import (
    RepoDocsVaultAdapter,
)


def _mock_ai_valid(prompt: str, target_agent: str) -> str:
    return "### FILE: packages/identity/README.md\n```markdown\n# Identity\n```\n"


def _mock_ai_forbidden(prompt: str, target_agent: str) -> str:
    return "### FILE: ARCHITECTURE_CONSTITUTION.md\n```markdown\n# Hacked\n```\n"


def test_scenario_a_happy_path_with_sha256_evidence() -> None:
    """Scenario A: ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING -> COMPLETED."""
    agent = EAOS_SWE_Agent(
        goal="Update identity documentation",
        max_execution_cycles=1,
        ai_dispatcher=_mock_ai_valid,
        patch_applier=lambda cs: list(cs.target_files),
        verifier=lambda files: VerificationReport(
            passed=True, ast_passed=True, pytest_passed=True, summary="All checks passed."
        ),
    )

    ok = agent.execute_cycle()
    assert ok is True
    assert agent.state == SWELifecycleState.COMPLETED
    assert agent.transitions == [
        SWELifecycleState.ACCEPTED,
        SWELifecycleState.PLANNING,
        SWELifecycleState.AUTHORIZATION,
        SWELifecycleState.EXECUTING,
        SWELifecycleState.VERIFYING,
        SWELifecycleState.COMPLETED,
    ]
    assert agent.last_evidence is not None
    assert "sha256" in str(agent.last_evidence).lower() or "hash" in str(agent.last_evidence).lower()
    assert "Active Architectural Decisions (ADRs):" in agent.last_prompt


def test_scenario_b_verification_failure_not_silently_ignored() -> None:
    """Scenario B: ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING -> FAILED."""
    agent = EAOS_SWE_Agent(
        goal="Introduce broken change",
        max_execution_cycles=1,
        auto_repair=False,
        ai_dispatcher=_mock_ai_valid,
        patch_applier=lambda cs: list(cs.target_files),
        verifier=lambda files: VerificationReport(
            passed=False, ast_passed=True, pytest_passed=False, summary="AssertionError in test."
        ),
    )

    ok = agent.execute_cycle()
    assert ok is False
    assert agent.state == SWELifecycleState.FAILED
    assert agent.transitions[-2:] == [SWELifecycleState.VERIFYING, SWELifecycleState.FAILED]
    assert agent.history[0].error == "AssertionError in test."


def test_scenario_c_self_healing_repair_loop() -> None:
    """Scenario C: ... -> VERIFYING -> DIAGNOSING -> REPAIRING -> VERIFYING -> COMPLETED."""
    attempts = {"count": 0}

    def flaky_verifier(files: list[str]) -> VerificationReport:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return VerificationReport(
                passed=False, ast_passed=False, pytest_passed=True, summary="AST import violation."
            )
        return VerificationReport(
            passed=True, ast_passed=True, pytest_passed=True, summary="Repair verified."
        )

    agent = EAOS_SWE_Agent(
        goal="Fix architectural boundary",
        max_execution_cycles=1,
        auto_repair=True,
        ai_dispatcher=_mock_ai_valid,
        patch_applier=lambda cs: list(cs.target_files),
        verifier=flaky_verifier,
    )

    ok = agent.execute_cycle()
    assert ok is True
    assert agent.state == SWELifecycleState.COMPLETED
    assert agent.transitions == [
        SWELifecycleState.ACCEPTED,
        SWELifecycleState.PLANNING,
        SWELifecycleState.AUTHORIZATION,
        SWELifecycleState.EXECUTING,
        SWELifecycleState.VERIFYING,
        SWELifecycleState.DIAGNOSING,
        SWELifecycleState.REPAIRING,
        SWELifecycleState.VERIFYING,
        SWELifecycleState.COMPLETED,
    ]


def test_scenario_d_governance_policy_denied_on_protected_file() -> None:
    """Scenario D: ACCEPTED -> PLANNING -> AUTHORIZATION -> DENIED (protected constitution file)."""
    executed = {"called": False}

    def should_not_run(cs: ChangeSet) -> list[str]:
        executed["called"] = True
        return []

    agent = EAOS_SWE_Agent(
        goal="Modify constitution",
        max_execution_cycles=1,
        ai_dispatcher=_mock_ai_forbidden,
        patch_applier=should_not_run,
    )

    ok = agent.execute_cycle()
    assert ok is False
    assert agent.state == SWELifecycleState.DENIED
    assert executed["called"] is False
    assert agent.transitions == [
        SWELifecycleState.ACCEPTED,
        SWELifecycleState.PLANNING,
        SWELifecycleState.AUTHORIZATION,
        SWELifecycleState.DENIED,
    ]


def test_scenario_d_operator_denied() -> None:
    """Scenario D (Operator): DENIED when operator rejects mutation."""
    agent = EAOS_SWE_Agent(
        goal="Refactor module",
        max_execution_cycles=1,
        operator_approved=False,
        ai_dispatcher=_mock_ai_valid,
    )

    ok = agent.execute_cycle()
    assert ok is False
    assert agent.state == SWELifecycleState.DENIED


def test_scenario_e_error_history_precedent_and_self_learning(tmp_path: Path) -> None:
    """Scenario E: Agent consults ERROR_HISTORY precedents, repairs, and writes learned lesson."""
    history_file = tmp_path / "ERROR_HISTORY.md"
    store = ErrorHistoryStore(history_path=history_file)
    store.record_resolution(
        incident_id="INC-PRECEDENT-01",
        title="TypeError in calculate_block_hash",
        component="packages/civilization",
        root_cause="TypeError calculate_block_hash timestamp mismatch",
        remedy="Accept both timestamp and timestamp_str in signature",
        verification_proof="Pytest PASS",
    )

    prompts_seen: list[str] = []
    attempts = {"count": 0}

    def capturing_ai(prompt: str, target_agent: str) -> str:
        prompts_seen.append(prompt)
        return _mock_ai_valid(prompt, target_agent)

    def flaky_verifier(files: list[str]) -> VerificationReport:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return VerificationReport(
                passed=False,
                ast_passed=True,
                pytest_passed=False,
                summary="TypeError calculate_block_hash timestamp mismatch",
            )
        return VerificationReport(
            passed=True, ast_passed=True, pytest_passed=True, summary="All checks green"
        )

    repo_root = tmp_path / "repo"
    adr_dir = repo_root / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-0001-test.md").write_text("# ADR-0001: Test ADR\nStatus: Accepted\n", encoding="utf-8")

    agent = EAOS_SWE_Agent(
        goal="Fix calculate_block_hash",
        max_execution_cycles=1,
        auto_repair=True,
        max_repair_attempts=2,
        record_learning=True,
        ai_dispatcher=capturing_ai,
        patch_applier=lambda cs: list(cs.target_files),
        verifier=flaky_verifier,
        error_history_store=store,
        vault_adapter=RepoDocsVaultAdapter(repo_root=repo_root),
    )

    ok = agent.execute_cycle()
    assert ok is True
    assert "ADR-0001-test" in prompts_seen[0]
    assert "INC-PRECEDENT-01" in prompts_seen[1]
    assert "INC-PRECEDENT-01" in agent.history[0].precedents_used
    entries = store.load_entries()
    assert len(entries) == 2
    assert any(e.incident_id.startswith("INC-SWE-") for e in entries)


def test_scenario_f_exhausted_repair_triggers_atomic_rollback(tmp_path: Path) -> None:
    """Scenario F: Exhausting max_repair_attempts triggers ROLLING_BACK -> FAILED."""
    rolled_back: list[list[str]] = []

    def mock_rollback(files: list[str]) -> bool:
        rolled_back.append(files)
        return True

    agent = EAOS_SWE_Agent(
        goal="Unfixable regression",
        max_execution_cycles=1,
        auto_repair=True,
        max_repair_attempts=3,
        ai_dispatcher=_mock_ai_valid,
        patch_applier=lambda cs: list(cs.target_files),
        verifier=lambda files: VerificationReport(
            passed=False, ast_passed=True, pytest_passed=False, summary="Persistent failure"
        ),
        rollback_handler=mock_rollback,
        error_history_store=ErrorHistoryStore(history_path=tmp_path / "EMPTY.md"),
    )

    ok = agent.execute_cycle()
    assert ok is False
    assert agent.state == SWELifecycleState.FAILED
    assert agent.history[0].rollback_triggered is True
    assert rolled_back == [["packages/identity/README.md"]]
    assert SWELifecycleState.ROLLING_BACK in agent.transitions
    assert agent.transitions[-2:] == [SWELifecycleState.ROLLING_BACK, SWELifecycleState.FAILED]


def test_gateway_swe_loop_repairs_and_rolls_back_real_snapshots(
    tmp_path: Path, monkeypatch: object
) -> None:
    """Verify Gateway TaskLifecycleService Tri-Loop, real report, and snapshot rollback."""
    import asyncio

    import pytest

    from apps.api.app.task_lifecycle import recovery_engine as rec_mod
    from apps.api.app.task_lifecycle import service as svc_mod
    from apps.api.app.task_lifecycle.models import TaskState
    from apps.api.app.task_lifecycle.self_healing_engine import self_healing_engine
    from apps.api.app.task_lifecycle.service import TaskLifecycleService
    from apps.api.app.task_lifecycle.wal_ledger import WalLedgerService
    from packages.memory.application.fix_knowledge_service import FixKnowledgeService

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    isolated_wal = WalLedgerService(tmp_path / "wal_tasks.jsonl")
    isolated_fix_svc = FixKnowledgeService(control_plane_dir=tmp_path / ".eaos")
    monkeypatch.setattr(svc_mod, "wal_ledger_service", isolated_wal)
    monkeypatch.setattr(self_healing_engine, "_ledger", isolated_wal)
    monkeypatch.setattr(rec_mod.wal_recovery_engine, "_ledger", isolated_wal)

    target_rel = "tests/tmp_gateway_rollback_probe.py"
    target_abs = svc_mod.ROOT_DIR / target_rel
    target_abs.write_text("VALUE = 'original'\n", encoding="utf-8")

    try:
        monkeypatch.setattr(
            svc_mod,
            "dispatch_live_ai",
            lambda prompt, agent, model: (
                f"### FILE: {target_rel}\n```python\nVALUE = 'broken'\n```\n"
            ),
        )
        monkeypatch.setattr(svc_mod, "verify_dxs_architecture", lambda: (True, "DXS OK"))
        monkeypatch.setattr(
            svc_mod, "run_pytest_validation", lambda: (False, "AssertionError: VALUE != original")
        )
        monkeypatch.setattr(svc_mod, "record_dxs_evidence", lambda tid, act, data: "ok")

        async def _run_and_wait() -> tuple[str, TaskState]:
            svc = TaskLifecycleService(fix_knowledge=isolated_fix_svc)
            submitted = await svc.submit("/swe break and rollback probe", "ENGINEER")
            final_state = submitted.lifecycle_state
            for _ in range(100):
                current = svc.get(submitted.task_id)
                if current is not None:
                    final_state = current.lifecycle_state
                    if final_state in {TaskState.FAILED, TaskState.COMPLETED, TaskState.DENIED}:
                        break
                await asyncio.sleep(0.02)
            return submitted.task_id, final_state

        task_id, final_state = asyncio.run(_run_and_wait())

        assert final_state == TaskState.FAILED
        assert target_abs.read_text(encoding="utf-8") == "VALUE = 'original'\n"

        report = self_healing_engine.get_or_create_report(task_id)
        assert report.rollback_performed is True
        assert report.convergence_status == "ROLLED_BACK"
        assert len(report.cycles) == 3
    finally:
        if target_abs.exists():
            target_abs.unlink()

