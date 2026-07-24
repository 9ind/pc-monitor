"""Machines and stats API endpoints."""

from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from api.heartbeat import mark_offline_machines
from database import get_db
from models import HourlyStat, Machine
from schemas import DailyStatsResponse, HourlyStatResponse, MachineResponse, MachinesSummary

router = APIRouter()


@router.get("/machines", response_model=MachinesSummary)
def list_machines(db: Session = Depends(get_db)):
    mark_offline_machines(db)
    machines = db.query(Machine).order_by(Machine.hostname).all()
    items = [MachineResponse.model_validate(m) for m in machines]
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
