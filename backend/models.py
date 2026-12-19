from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal, Optional, Union
from uuid import uuid4

from pydantic import BaseModel, Field


StepType = Literal["warmup", "interval", "recovery", "cooldown", "rest"]
PowerMode = Literal["percent_ftp", "watts"]


class UserSettings(BaseModel):
    ftp: int = Field(default=250, ge=50, le=600)
    erg_tolerance_watts: int = Field(default=3, ge=0, le=50)


class PowerTarget(BaseModel):
    mode: PowerMode = "percent_ftp"
    value: float = Field(..., ge=0, le=2000)
    # Optional explicit range; if omitted, ERG tolerance band is applied around value
    low: Optional[float] = Field(default=None, ge=0, le=2000)
    high: Optional[float] = Field(default=None, ge=0, le=2000)


class CadenceTarget(BaseModel):
    low: int = Field(..., ge=30, le=180)
    high: int = Field(..., ge=30, le=180)


class StepItem(BaseModel):
    type: Literal["step"] = "step"
    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    name: str = ""
    step_type: StepType = "interval"
    duration_seconds: int = Field(..., ge=5, le=36000)
    power: Optional[PowerTarget] = None
    cadence: Optional[CadenceTarget] = None


class RepeatGroup(BaseModel):
    type: Literal["repeat"] = "repeat"
    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    iterations: int = Field(default=3, ge=1, le=50)
    steps: list[StepItem] = Field(default_factory=list)


WorkoutItem = Annotated[Union[StepItem, RepeatGroup], Field(discriminator="type")]


class WorkoutBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    items: list[WorkoutItem] = Field(default_factory=list)


class WorkoutCreate(WorkoutBase):
    pass


class Workout(WorkoutBase):
    id: str = Field(default_factory=lambda: uuid4().hex[:10])
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    garmin_workout_id: Optional[str] = None


class ChartSegment(BaseModel):
    item_id: str
    step_id: str
    name: str
    step_type: StepType
    start_seconds: int
    duration_seconds: int
    target_watts: int
    low_watts: int
    high_watts: int
    percent_ftp: float
    zone: int
    cadence: Optional[CadenceTarget] = None


class WorkoutSummary(BaseModel):
    total_duration_seconds: int
    avg_watts: int
    normalized_power: int
    intensity_factor: float
    estimated_tss: float
    segments: list[ChartSegment]


class WorkoutWithSummary(BaseModel):
    workout: Workout
    summary: WorkoutSummary
