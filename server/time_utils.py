"""监测时间的存储与展示辅助函数。"""

import os
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
MONITOR_TIMEZONE = ZoneInfo(os.environ.get("PC_MONITOR_TIMEZONE", "Asia/Shanghai"))


def utc_now() -> datetime:
    """返回适用于 SQLite 存储的无时区 UTC 时间。"""
    return datetime.now(UTC).replace(tzinfo=None)


def monitor_today() -> date:
    """返回配置监测时区中的业务日期。"""
    return datetime.now(MONITOR_TIMEZONE).date()


def local_day_bounds(target_date: date) -> tuple[datetime, datetime]:
    """返回一个监测本地自然日对应的 UTC 存储边界。"""
    start = datetime.combine(target_date, time.min, tzinfo=MONITOR_TIMEZONE)
    end = datetime.combine(target_date, time.max, tzinfo=MONITOR_TIMEZONE)
    return (
        start.astimezone(UTC).replace(tzinfo=None),
        end.astimezone(UTC).replace(tzinfo=None),
    )


def normalize_activity_time(value: datetime) -> datetime:
    """将新旧心跳时间统一转换为 UTC 存储格式。"""
    if value.tzinfo is None:
        value = value.replace(tzinfo=MONITOR_TIMEZONE)
    return value.astimezone(UTC).replace(tzinfo=None)


def utc_for_response(value: datetime | None) -> datetime | None:
    """为响应时间附加 UTC 标识，供浏览器转换显示。"""
    return value.replace(tzinfo=UTC) if value else None
