"""Heartbeat API endpoint."""

import os
import threading
from collections import defaultdict, deque
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from database import SessionLocal, get_db
from models import HeartbeatSample, Machine, StatusEvent
from schemas import HeartbeatRequest
from time_utils import normalize_activity_time, utc_now

router = APIRouter()

OFFLINE_THRESHOLD_SECONDS = int(os.environ.get("PC_MONITOR_OFFLINE_SECONDS", "180"))
SHARED_SECRET = os.environ.get("PC_MONITOR_SHARED_SECRET", "")
MAX_MACHINES = int(os.environ.get("PC_MONITOR_MAX_MACHINES", "500"))
RATE_LIMIT_PER_MINUTE = int(os.environ.get("PC_MONITOR_RATE_LIMIT_PER_MINUTE", "120"))
_rate_limit_lock = threading.Lock()
_request_times = defaultdict(deque)


def _check_secret(x_shared_secret: str = Header(default="")):
    if SHARED_SECRET and x_shared_secret != SHARED_SECRET:
        raise HTTPException(status_code=401, detail="Invalid shared secret")


def _check_rate_limit(request: Request) -> None:
    """Bound accidental or hostile heartbeat floods in the single-process server."""
    source = request.client.host if request.client else "unknown"
    now = utc_now()
    cutoff = now - timedelta(minutes=1)
    with _rate_limit_lock:
        timestamps = _request_times[source]
        while timestamps and timestamps[0] < cutoff:
            timestamps.popleft()
        if len(timestamps) >= RATE_LIMIT_PER_MINUTE:
            raise HTTPException(status_code=429, detail="Heartbeat rate limit exceeded")
        timestamps.append(now)


@router.post("/heartbeat")
def receive_heartbeat(
    payload: HeartbeatRequest,
    request: Request,
    db: Session = Depends(get_db),
    _: None = Depends(_check_secret),
):
    _check_rate_limit(request)
    now = utc_now()
    machine = db.get(Machine, payload.hostname)

    if machine is None and db.query(Machine).count() >= MAX_MACHINES:
        raise HTTPException(status_code=503, detail="Machine capacity reached")

    status_changed = machine is None or machine.status != payload.status

    if machine is None:
        machine = Machine(hostname=payload.hostname)
        db.add(machine)

    machine.username = payload.username
    machine.status = payload.status
    machine.last_activity = normalize_activity_time(payload.last_activity)
    machine.last_seen = now
    machine.idle_seconds = payload.idle_seconds
    machine.agent_version = payload.agent_version

    if status_changed:
        event = StatusEvent(
            hostname=payload.hostname,
            status=payload.status,
            timestamp=now,
        )
        db.add(event)

    db.add(
        HeartbeatSample(
            hostname=payload.hostname,
            status=payload.status,
            received_at=now,
        )
    )

    db.commit()
    return {"ok": True, "hostname": payload.hostname, "status": payload.status}


def mark_offline_machines(db: Session) -> int:
    """Mark machines as offline if no heartbeat within threshold."""
    cutoff = utc_now() - timedelta(seconds=OFFLINE_THRESHOLD_SECONDS)
    machines = (
        db.query(Machine)
        .filter(Machine.last_seen < cutoff, Machine.status != "offline")
        .all()
    )
    count = 0
    for machine in machines:
        if machine.status != "offline":
            machine.status = "offline"
            db.add(
                StatusEvent(
                    hostname=machine.hostname,
                    status="offline",
                    timestamp=utc_now(),
                )
            )
            count += 1
    if count:
        db.commit()
    return count


def run_offline_marking() -> int:
    db = SessionLocal()
    try:
        return mark_offline_machines(db)
    finally:
        db.close()
