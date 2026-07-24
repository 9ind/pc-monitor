"""Pydantic schemas for API."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class HeartbeatRequest(BaseModel):
    hostname: str
    username: str
    status: str = Field(..., pattern="^(in_use|idle)$")
    last_activity: datetime
    idle_seconds: float = 0.0
    agent_version: str = "1.0.0"


class MachineResponse(BaseModel):
    hostname: str
    username: str
    status: str
    last_activity: Optional[datetime]
    last_seen: Optional[datetime]
    idle_seconds: float
    agent_version: str

    class Config:
        from_attributes = True


class MachinesSummary(BaseModel):
    total: int
    in_use: int
    idle: int
    offline: int
    machines: List[MachineResponse]


class HourlyStatResponse(BaseModel):
    hour: int
    in_use_minutes: int


class DailyStatsResponse(BaseModel):
    hostname: str
    date: date
    hours: List[HourlyStatResponse]
