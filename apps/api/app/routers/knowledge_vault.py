"""FastAPI Router for Pluggable EAOS Knowledge Vault (Repo Docs / Obsidian)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from packages.knowledge.domain.vault import EvidenceExportRequest
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)
from packages.knowledge.ports.vault import KnowledgeVaultPort

router = APIRouter(
    prefix="/v1/knowledge/vault",
    tags=["Knowledge Vault"],
)

vault_adapter: KnowledgeVaultPort = create_knowledge_vault_adapter()


class VaultStatusDTO(BaseModel):
    """DTO reflecting current Knowledge Vault availability."""

    model_config = ConfigDict(frozen=True)

    available: bool
    vault_path: str
    mode: str
    total_notes: int
    total_adrs: int
    provider: str = "repo-docs"


class VaultADRDTO(BaseModel):
    """DTO summarizing an architectural decision record."""

    model_config = ConfigDict(frozen=True)

    adr_id: str
    title: str
    status: str
    path: str


class EvidenceExportDTO(BaseModel):
    """DTO requesting evidence write-back to vault."""

    model_config = ConfigDict(frozen=True)

    title: str = Field(min_length=1, max_length=120)
    claim: str = Field(min_length=1)
    result: str = Field(min_length=1)
    evidence_hash: str = Field(min_length=8)
    task_id: str = Field(default="")


@router.get("/status", response_model=VaultStatusDTO)
async def get_vault_status() -> VaultStatusDTO:
    """Observe Obsidian Vault availability and note statistics."""
    st = vault_adapter.get_status()
    return VaultStatusDTO(
        available=st.available,
        vault_path=str(st.vault_path),
        mode=st.mode,
        total_notes=st.total_notes,
        total_adrs=st.total_adrs,
        provider=st.provider,
    )


@router.get("/adrs", response_model=list[VaultADRDTO])
async def list_vault_adrs() -> list[VaultADRDTO]:
    """List architectural decisions stored in vault."""
    adrs = vault_adapter.get_active_adrs()
    return [
        VaultADRDTO(
            adr_id=item.adr_id,
            title=item.title,
            status=item.status,
            path=str(item.path),
        )
        for item in adrs
    ]


@router.post(
    "/export-evidence",
    status_code=status.HTTP_201_CREATED,
)
async def export_evidence(
    payload: EvidenceExportDTO,
) -> dict[str, Any]:
    """Export verified evidence note into 11_EVIDENCE folder."""
    if not vault_adapter.is_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge vault is not available on disk.",
        )

    req = EvidenceExportRequest(
        title=payload.title,
        claim=payload.claim,
        result=payload.result,
        evidence_hash=payload.evidence_hash,
        task_id=payload.task_id,
    )
    target = vault_adapter.export_evidence_note(req)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to write evidence note to vault.",
        )

    return {
        "status": "EXPORTED",
        "path": str(target),
        "title": payload.title,
        "hash": payload.evidence_hash,
    }
