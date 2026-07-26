"""Bounded hourly usage statistics built from server-received heartbeats."""

import logging
import os
from datetime import date, datetime, timedelta
from typing import Iterable

from sqlalchemy.orm import Session

from database import SessionLocal
from models import HeartbeatSample, HourlyStat
from time_utils import MONITOR_TIMEZONE, UTC, local_day_bounds, monitor_today, utc_now

logger = logging.getLogger(__name__)
OFFLINE_THRESHOLD_SECONDS = int(os.environ.get("PC_MONITOR_OFFLINE_SECONDS", "180"))


def _seconds_by_hour(start: datetime, end: datetime) -> Iterable[tuple[date, int, float]]:
    """按秒将 UTC 时间段切分到监测本地时区的小时桶。"""
    cursor = start
    while cursor < end:
        local_cursor = cursor.replace(tzinfo=UTC).astimezone(MONITOR_TIMEZONE)
        local_hour_end = local_cursor.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        hour_end = local_hour_end.astimezone(UTC).replace(tzinfo=None)
        segment_end = min(end, hour_end)
        seconds = (segment_end - cursor).total_seconds()
        if seconds > 0:
            yield local_cursor.date(), local_cursor.hour, seconds
        cursor = segment_end


def aggregate_hourly_stats(db: Session, target_date: date, hostname: str | None = None) -> int:
    """Aggregate only observed in-use intervals; never project into the future."""
    day_start, day_end = local_day_bounds(target_date)
    now = utc_now()
    heartbeat_window = timedelta(seconds=OFFLINE_THRESHOLD_SECONDS)
    query = db.query(HeartbeatSample).filter(
        HeartbeatSample.received_at >= day_start - heartbeat_window,
        HeartbeatSample.received_at < day_end,
    )
    if hostname:
        query = query.filter(HeartbeatSample.hostname == hostname)
    samples = query.order_by(HeartbeatSample.hostname, HeartbeatSample.received_at).all()
    if not samples:
        return 0

    by_host: dict[str, list[HeartbeatSample]] = {}
    for sample in samples:
        by_host.setdefault(sample.hostname, []).append(sample)

    upserted = 0
    for host, host_samples in by_host.items():
        db.query(HourlyStat).filter(HourlyStat.hostname == host, HourlyStat.date == target_date).delete()
        buckets: dict[tuple[date, int], float] = {}
        for index, sample in enumerate(host_samples):
            if sample.status != "in_use":
                continue
            next_seen = host_samples[index + 1].received_at if index + 1 < len(host_samples) else now
            start = max(sample.received_at, day_start)
            end = min(next_seen, sample.received_at + heartbeat_window, day_end, now)
            for bucket_date, hour, seconds in _seconds_by_hour(start, end):
                key = (bucket_date, hour)
                buckets[key] = buckets.get(key, 0) + seconds

        for (bucket_date, hour), seconds in buckets.items():
            minutes = min(60, int(seconds // 60))
            if not minutes:
                continue
            db.add(HourlyStat(hostname=host, date=bucket_date, hour=hour, in_use_minutes=minutes))
            upserted += 1

    db.commit()
    logger.info("Aggregated hourly stats for %s: %d rows", target_date.isoformat(), upserted)
    return upserted


def run_aggregation_for_today() -> None:
    db = SessionLocal()
    try:
        today = monitor_today()
        aggregate_hourly_stats(db, today)
        aggregate_hourly_stats(db, today - timedelta(days=1))
    finally:
        db.close()
