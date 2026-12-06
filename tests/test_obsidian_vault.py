"""Tests verifying the Obsidian Hot-Plug Knowledge Vault Adapter."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.app.main import app
from packages.knowledge.domain.vault import EvidenceExportRequest
from packages.knowledge.infrastructure.obsidian_adapter import (
    ObsidianVaultAdapter,
)
from packages.knowledge.infrastructure.repo_docs_vault_adapter import (
    RepoDocsVaultAdapter,
)
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)

client = TestClient(app)


def test_obsidian_adapter_unavailable_fallback(tmp_path: Path) -> None:
    """Adapter must not crash when vault path is missing."""
    missing_path = tmp_path / "non_existent_vault"
    adapter = ObsidianVaultAdapter(vault_path=missing_path)

    assert not adapter.is_available
    status = adapter.get_status()
    assert not status.available
    assert status.provider == "obsidian"
    assert status.total_notes == 0
    assert status.total_adrs == 0
    assert adapter.get_constitution_rules() == ""
    assert adapter.get_active_adrs() == []


def test_repo_docs_adapter_reads_in_repo_and_exports(tmp_path: Path) -> None:
    """Enterprise/GitHub default RepoDocsVaultAdapter works without Obsidian."""
    repo_root = tmp_path / "repo"
    adr_dir = repo_root / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (repo_root / "ARCHITECTURE_CONSTITUTION.md").write_text(
        "# EAOS Constitution\nP5 Stable Core", encoding="utf-8"
    )
    (adr_dir / "ADR-001.md").write_text(
        "# ADR-001: Hexagonal\nStatus: Accepted\n", encoding="utf-8"
    )

    adapter = RepoDocsVaultAdapter(repo_root=repo_root)
    assert adapter.is_available

    status = adapter.get_status()
    assert status.available
    assert status.provider == "repo-docs"
    assert status.total_adrs == 1
    assert "P5 Stable Core" in adapter.get_constitution_rules()
    assert len(adapter.get_active_adrs()) == 1

    ev_path = adapter.export_evidence_note(
        EvidenceExportRequest(
            title="Enterprise Gate",
            claim="RepoDocs works",
            result="100% PASS",
            evidence_hash="deadbeef12345678",
            task_id="task_repo_01",
        )
    )
    assert ev_path is not None
    assert ev_path.exists()
    assert "deadbeef12345678" in ev_path.read_text(encoding="utf-8")


def test_vault_factory_auto_selects_docs_or_obsidian(
    tmp_path: Path, monkeypatch: object
) -> None:
    """Factory picks RepoDocs by default on clean hosts and Obsidian when mounted."""
    import pytest

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    repo_root = tmp_path / "repo"
    (repo_root / "docs").mkdir(parents=True)
    monkeypatch.delenv("EAOS_KNOWLEDGE_VAULT_PATH", raising=False)
    monkeypatch.delenv("EAOS_VAULT_PROVIDER", raising=False)

    auto_default = create_knowledge_vault_adapter(repo_root=repo_root)
    assert isinstance(auto_default, RepoDocsVaultAdapter)

    forced_docs = create_knowledge_vault_adapter("docs", repo_root=repo_root)
    assert isinstance(forced_docs, RepoDocsVaultAdapter)

    obs_dir = tmp_path / "obsidian_vault"
    obs_dir.mkdir()
    monkeypatch.setenv("EAOS_KNOWLEDGE_VAULT_PATH", str(obs_dir))
    auto_obs = create_knowledge_vault_adapter("auto", repo_root=repo_root)
    assert isinstance(auto_obs, ObsidianVaultAdapter)


def test_obsidian_adapter_read_and_export(tmp_path: Path) -> None:
    """Adapter reads rules/ADRs and writes verified evidence."""
    vault = tmp_path / "test_vault"
    const_dir = vault / "03_CONSTITUTION"
    const_dir.mkdir(parents=True)
    (const_dir / "EAOS_CONSTITUTION.md").write_text(
        "# EAOS Constitution\nRule 1", encoding="utf-8"
    )

    adr_dir = vault / "08_DECISIONS"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-0001.md").write_text(
        "---\nstatus: accepted\n---\n# ADR-0001: Test Decision\n",
        encoding="utf-8",
    )

    adapter = ObsidianVaultAdapter(vault_path=vault)
    assert adapter.is_available

    status = adapter.get_status()
    assert status.available
    assert status.total_notes == 2
    assert status.total_adrs == 1

    rules = adapter.get_constitution_rules()
    assert "Rule 1" in rules

    adrs = adapter.get_active_adrs()
    assert len(adrs) == 1
    assert adrs[0].status == "accepted"
    assert "Test Decision" in adrs[0].title

    req = EvidenceExportRequest(
        title="Test Verification",
        claim="System test passed",
        result="Success 100%",
        evidence_hash="abcdef1234567890",
        task_id="task_test_01",
    )
    evidence_file = adapter.export_evidence_note(req)
    assert evidence_file is not None
    assert evidence_file.exists()
    assert "EVID_TEST_VERIFICATION.md" in evidence_file.name

    body = evidence_file.read_text(encoding="utf-8")
    assert "abcdef1234567890" in body
    assert "task_test_01" in body


def test_knowledge_vault_api_endpoints() -> None:
    """Verify FastAPI routes for vault status and ADR listing."""
    resp = client.get("/v1/knowledge/vault/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "available" in data
    assert "vault_path" in data

    resp_adrs = client.get("/v1/knowledge/vault/adrs")
    assert resp_adrs.status_code == 200
    assert isinstance(resp_adrs.json(), list)
