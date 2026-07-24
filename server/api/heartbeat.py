"""Heartbeat API endpoint."""

import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Machine, StatusEvent
from schemas import HeartbeatRequest

router = APIRouter()

OFFLINE_THRESHOLD_SECONDS = int(os.environ.get("PC_MONITOR_OFFLINE_SECONDS", "180"))
SHARED_SECRET = os.environ.get("PC_MONITOR_SHARED_SECRET", "")


def _check_secret(x_shared_secret: str = Header(default="")):
    if SHARED_SECRET and x_shared_secret != SHARED_SECRET:
        raise HTTPException(status_code=401, detail="Invalid shared secret")


@router.post("/heartbeat")
def receive_heartbeat(
    payload: HeartbeatRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_check_secret),
):
    now = datetime.now()
    machine = db.get(Machine, payload.hostname)

    status_changed = machine is None or machine.status != payload.status

    if machine is None:
        machine = Machine(hostname=payload.hostname)
        db.add(machine)

    machine.username = payload.username
    machine.status = payload.status
    machine.last_activity = payload.last_activity.replace(tzinfo=None)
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

    db.commit()
    return {"ok": True, "hostname": payload.hostname, "status": payload.status}


def mark_offline_machines(db: Session) -> int:
    """Mark machines as offline if no heartbeat within threshold."""
    cutoff = datetime.now() - timedelta(seconds=OFFLINE_THRESHOLD_SECONDS)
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
                    timestamp=datetime.now(),
                )
            )
            count += 1
    if count:
        db.commit()
    return count
