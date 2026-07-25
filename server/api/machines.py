"""Machines and stats API endpoints."""

from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.heartbeat import mark_offline_machines
from aggregator import aggregate_hourly_stats
from database import get_db
from models import HourlyStat, Machine
from schemas import DailyStatsResponse, HourlyStatResponse, MachineResponse, MachinesSummary

router = APIRouter()


@router.get("/machines", response_model=MachinesSummary)
def list_machines(db: Session = Depends(get_db)):
    mark_offline_machines(db)
    target_date = datetime.utcnow().date()
    # Small local-test deployments refresh the current-day summaries with the
    # same bounded-heartbeat logic used by the per-device chart.
    aggregate_hourly_stats(db, target_date)
    machines = db.query(Machine).order_by(Machine.hostname).all()
    usage_rows = (
        db.query(HourlyStat.hostname, func.coalesce(func.sum(HourlyStat.in_use_minutes), 0))
        .filter(HourlyStat.date == target_date)
        .group_by(HourlyStat.hostname)
        .all()
    )
    usage_by_host = {hostname: int(minutes) for hostname, minutes in usage_rows}
    items = [
        MachineResponse.model_validate(m).model_copy(
            update={"today_usage_minutes": usage_by_host.get(m.hostname, 0)}
        )
        for m in machines
    ]
    return MachinesSummary(
        total=len(items),
        in_use=sum(1 for m in items if m.status == "in_use"),
        idle=sum(1 for m in items if m.status == "idle"),
        offline=sum(1 for m in items if m.status == "offline"),
        machines=items,
    )


@router.get("/stats/{hostname}", response_model=DailyStatsResponse)
def get_hourly_stats(
    hostname: str,
    target_date: Optional[date] = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
):
    if target_date is None:
        target_date = date.today()

    machine = db.get(Machine, hostname)
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found")

    aggregate_hourly_stats(db, target_date, hostname)

    stats = (
        db.query(HourlyStat)
        .filter(HourlyStat.hostname == hostname, HourlyStat.date == target_date)
        .order_by(HourlyStat.hour)
        .all()
    )

    stat_map = {s.hour: s.in_use_minutes for s in stats}
    hours = [
        HourlyStatResponse(hour=h, in_use_minutes=stat_map.get(h, 0))
        for h in range(24)
    ]

    return DailyStatsResponse(hostname=hostname, date=target_date, hours=hours)
