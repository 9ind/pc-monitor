"""SQLAlchemy data models."""

from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Float, Integer, String, UniqueConstraint

from database import Base


class Machine(Base):
    __tablename__ = "machines"

    hostname = Column(String(255), primary_key=True)
    username = Column(String(255), default="unknown")
    status = Column(String(32), default="offline")  # in_use, idle, offline
    last_activity = Column(DateTime, nullable=True)
    last_seen = Column(DateTime, nullable=True)
    idle_seconds = Column(Float, default=0.0)
    agent_version = Column(String(32), default="")


class StatusEvent(Base):
    __tablename__ = "status_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    hostname = Column(String(255), index=True, nullable=False)
    status = Column(String(32), nullable=False)
    timestamp = Column(DateTime, default=datetime.now, index=True)


class HeartbeatSample(Base):
    """Server-received heartbeats used for bounded usage calculations."""

    __tablename__ = "heartbeat_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    hostname = Column(String(255), index=True, nullable=False)
    status = Column(String(32), nullable=False)
    received_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)


class HourlyStat(Base):
    __tablename__ = "hourly_stats"
    __table_args__ = (UniqueConstraint("hostname", "date", "hour", name="uq_hourly"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    hostname = Column(String(255), index=True, nullable=False)
    date = Column(Date, index=True, nullable=False)
    hour = Column(Integer, nullable=False)
    in_use_minutes = Column(Integer, default=0)
