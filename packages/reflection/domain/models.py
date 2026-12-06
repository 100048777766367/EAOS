"""Domain models for EAOS Reflection & Root Cause Diagnosis."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


class RootCause(BaseModel):
    """Detailed root cause responsible for architectural or operational degradation."""

    id: str = Field(..., description="Root cause identifier")
    type: str = Field(..., description="Root cause classification category")
    description: str = Field(..., description="Detailed diagnosis description")
    probability: float = Field(..., description="Diagnosis confidence probability (0.0-1.0)")
    evidence: list[str] = Field(default_factory=list, description="Supporting diagnostic evidence")

    model_config = ConfigDict(frozen=True)


class Recommendation(BaseModel):
    """Actionable remediation recommendation proposed by Reflection."""

    priority: str = Field(..., description="Priority level (HIGH/MEDIUM/LOW)")
    action: str = Field(..., description="Recommended remediation action")
    reason: str = Field(..., description="Justification for the recommendation")
    risk: str = Field(..., description="Associated execution risk")

    model_config = ConfigDict(frozen=True)


class ReflectionReport(BaseModel):
    """Complete EAOS reflection and root-cause diagnostic report."""

    id: str = Field(..., description="Unique reflection report ID")
    subject: str = Field(..., description="Target artifact or component identifier")
    trigger: str = Field(..., description="Triggering event or alert")
    root_causes: list[RootCause] = Field(default_factory=list)
    confidence: float = Field(..., description="Overall diagnostic confidence")
    recommendations: list[Recommendation] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = ConfigDict(frozen=True)
