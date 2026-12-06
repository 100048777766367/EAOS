"""Pydantic schemas for Gateway Control and Execution endpoints."""

from typing import Any

from pydantic import BaseModel, Field, model_validator


class ControlExecuteRequest(BaseModel):
    """Universal execution request payload accepting command, goal, or raw payload."""
    command: str | None = Field(default=None, description="Command string")
    goal: str | None = Field(default=None, description="Goal string")
    target_agent: str | None = Field(default="planner", description="Target agent")
    priority: str | None = Field(default="Medium", description="Priority level")
    dry_run: bool = Field(default=False, description="Simulation mode")
    task_id: str | None = Field(default=None, description="Task identifier")
    context: dict[str, Any] = Field(default_factory=dict, description="Context metadata")

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Nhận bất kỳ trường nào có giá trị text (command hoặc goal)
            text_val = data.get("command") or data.get("goal") or data.get("prompt") or ""
            data["command"] = str(text_val)
            data["goal"] = str(text_val)
            if not data.get("target_agent"):
                data["target_agent"] = "planner"
        return data

    class Config:
        extra = "allow"


class ControlExecuteResponse(BaseModel):
    """Standard response envelope."""
    task_id: str
    status: str = "accepted"
    command: str
    target_agent: str = "planner"
    lifecycle_state: str = "ACCEPTED"
    output: str | None = None
