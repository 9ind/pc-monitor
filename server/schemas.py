"""Pydantic schemas for API."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


def _validate_display_text(value: str, field_name: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} must not be empty")
    if len(value) > 128:
        raise ValueError(f"{field_name} is too long")
    if any(ord(char) < 32 for char in value):
        raise ValueError(f"{field_name} contains control characters")
    return value


class HeartbeatRequest(BaseModel):
    hostname: str = Field(..., max_length=128)
    username: str = Field(..., max_length=128)
    status: str = Field(..., pattern="^(in_use|idle)$")
    last_activity: datetime
    idle_seconds: float = Field(default=0.0, ge=0, le=31_536_000)
    agent_version: str = Field(default="1.0.0", max_length=32)

    @field_validator("hostname")
    @classmethod
    def validate_hostname(cls, value: str) -> str:
        value = _validate_display_text(value, "hostname")
        if not all(char.isalnum() or char in "._-" for char in value):
            raise ValueError("hostname contains unsupported characters")
        return value

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return _validate_display_text(value, "username")


class MachineResponse(BaseModel):
    hostname: str
    username: str
    status: str
    last_activity: Optional[datetime]
    last_seen: Optional[datetime]
    idle_seconds: float
    agent_version: str
    today_usage_minutes: int = 0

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
