"""Domain models for EAOS Organizational Learning & Experience extraction."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


class Lesson(BaseModel):
    """Actionable engineering lesson distilled from a real incident or cycle."""

    id: str
    takeaway: str
    action_item: str

    model_config = ConfigDict(frozen=True)


class Pattern(BaseModel):
    """Recommended architectural or operational design pattern."""

    id: str
    name: str
    description: str

    model_config = ConfigDict(frozen=True)


class AntiPattern(BaseModel):
    """Prohibited anti-pattern to avoid repeating."""

    id: str
    name: str
    avoid_reason: str

    model_config = ConfigDict(frozen=True)


class Heuristic(BaseModel):
    """Rule-of-thumb operational heuristic for EAOS AI Agents."""

    id: str
    rule_of_thumb: str
    applicability: str

    model_config = ConfigDict(frozen=True)


class Experience(BaseModel):
    """Complete EAOS organizational Experience distilled from a ReflectionReport."""

    id: str
    reflection_id: str
    title: str
    lessons: list[Lesson] = Field(default_factory=list)
    patterns: list[Pattern] = Field(default_factory=list)
    anti_patterns: list[AntiPattern] = Field(default_factory=list)
    heuristics: list[Heuristic] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    model_config = ConfigDict(frozen=True)
