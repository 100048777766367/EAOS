"""Domain models for EAOS Autonomous Evolution Loop."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


class LoopCycle(BaseModel):
    """Immutable record of a closed-loop autonomous evolution cycle."""

    cycle_id: str = Field(..., description="Unique cycle identifier")
    status: str = Field(..., description="Terminal cycle status (SUCCESS/FAILED/REJECTED)")
    stage_executions: dict[str, str] = Field(
        default_factory=dict, description="Real artifact IDs and outcomes per stage"
    )
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = ConfigDict(frozen=True)


class AutonomousLoopState(BaseModel):
    """Current operational state of the autonomous evolution kernel."""

    is_running: bool = Field(default=False)
    current_cycle_id: str | None = Field(default=None)
    last_run_at: datetime | None = Field(default=None)

    model_config = ConfigDict(frozen=True)
