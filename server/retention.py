"""Retention management for the local testing deployment."""

import logging
import os
from datetime import datetime, timedelta

from database import SessionLocal
from models import HeartbeatSample, HourlyStat, StatusEvent
from time_utils import monitor_today, utc_now

logger = logging.getLogger(__name__)
RETENTION_DAYS = int(os.environ.get("PC_MONITOR_RETENTION_DAYS", "90"))


def run_retention() -> None:
    """Delete monitoring data older than the configured retention window."""
    timestamp_cutoff = utc_now() - timedelta(days=RETENTION_DAYS)
    date_cutoff = monitor_today() - timedelta(days=RETENTION_DAYS)
    db = SessionLocal()
    try:
        deleted = {
            "heartbeats": db.query(HeartbeatSample).filter(HeartbeatSample.received_at < timestamp_cutoff).delete(),
            "events": db.query(StatusEvent).filter(StatusEvent.timestamp < timestamp_cutoff).delete(),
            "stats": db.query(HourlyStat).filter(HourlyStat.date < date_cutoff).delete(),
        }
        db.commit()
        logger.info("Retention cleanup complete: %s", deleted)
    finally:
        db.close()
