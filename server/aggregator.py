"""Hourly usage statistics aggregator."""

import logging
from datetime import date, datetime, timedelta
from typing import List, Tuple

from sqlalchemy.orm import Session

from database import SessionLocal
from models import HourlyStat, StatusEvent

logger = logging.getLogger(__name__)


def _split_segment_by_hour(
    start: datetime, end: datetime, status: str
) -> List[Tuple[date, int, int]]:
    """Split a status segment into per-hour minute buckets."""
    if end <= start:
        return []

    buckets: dict = {}
    cursor = start
    while cursor < end:
        hour_start = cursor.replace(minute=0, second=0, microsecond=0)
        hour_end = hour_start + timedelta(hours=1)
        segment_end = min(end, hour_end)
        minutes = int((segment_end - cursor).total_seconds() // 60)
        if minutes > 0 and status == "in_use":
            key = (cursor.date(), cursor.hour)
            buckets[key] = buckets.get(key, 0) + minutes
        cursor = segment_end

    return [(d, h, m) for (d, h), m in buckets.items()]


def aggregate_hourly_stats(
    db: Session, target_date: date, hostname: str = None
) -> int:
    """
    Aggregate status_events into hourly_stats for a given date.
    Returns number of hourly stat rows upserted.
    """
    day_start = datetime.combine(target_date, datetime.min.time())
    day_end = day_start + timedelta(days=1)

    query = (
        db.query(StatusEvent)
        .filter(StatusEvent.timestamp >= day_start, StatusEvent.timestamp < day_end)
        .order_by(StatusEvent.hostname, StatusEvent.timestamp)
    )
    if hostname:
        query = query.filter(StatusEvent.hostname == hostname)

    events = query.all()
    if not events:
        return 0

    # Group events by hostname
    by_host: dict = {}
    for event in events:
        by_host.setdefault(event.hostname, []).append(event)

    upserted = 0
    for host, host_events in by_host.items():
        # Reset stats for this host/date before re-aggregation
        db.query(HourlyStat).filter(
            HourlyStat.hostname == host, HourlyStat.date == target_date
        ).delete()

        hour_buckets: dict = {}

        for i, event in enumerate(host_events):
            seg_start = max(event.timestamp, day_start)
            if i + 1 < len(host_events):
                seg_end = min(host_events[i + 1].timestamp, day_end)
            else:
                seg_end = day_end

            for d, h, minutes in _split_segment_by_hour(
                seg_start, seg_end, event.status
            ):
                hour_buckets[(d, h)] = hour_buckets.get((d, h), 0) + minutes

        for (d, h), minutes in hour_buckets.items():
            stat = HourlyStat(
                hostname=host,
                date=d,
                hour=h,
                in_use_minutes=min(minutes, 60),
            )
            db.add(stat)
            upserted += 1

    db.commit()
    logger.info(
        "Aggregated hourly stats for %s: %d rows", target_date.isoformat(), upserted
    )
    return upserted


def run_aggregation_for_today():
    db = SessionLocal()
    try:
        aggregate_hourly_stats(db, date.today())
        # Also refresh yesterday in case events straddle midnight
        aggregate_hourly_stats(db, date.today() - timedelta(days=1))
    finally:
        db.close()
