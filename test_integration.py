"""Integration test script for PC Monitor system."""

import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Add server to path
SERVER_DIR = Path(__file__).parent / "server"
sys.path.insert(0, str(SERVER_DIR))

from database import SessionLocal, init_db
from models import HeartbeatSample, HourlyStat, Machine, StatusEvent
from aggregator import aggregate_hourly_stats
from access_control import AccessPolicy
from time_utils import MONITOR_TIMEZONE, monitor_today, normalize_activity_time, utc_for_response, utc_now


def test_database():
    init_db()
    db = SessionLocal()
    try:
        # Simulate heartbeat data
        machine = Machine(
            hostname="TEST-PC-01",
            username="testuser",
            status="in_use",
            last_activity=utc_now(),
            last_seen=utc_now(),
            idle_seconds=30.0,
            agent_version="1.0.0",
        )
        db.merge(machine)
        now = utc_now()
        db.add_all(
            [
                HeartbeatSample(hostname="TEST-PC-01", status="in_use", received_at=now - timedelta(seconds=120)),
                HeartbeatSample(hostname="TEST-PC-01", status="in_use", received_at=now - timedelta(seconds=60)),
                HeartbeatSample(hostname="TEST-PC-01", status="idle", received_at=now - timedelta(seconds=10)),
            ]
        )
        db.commit()

        # Verify
        m = db.get(Machine, "TEST-PC-01")
        assert m is not None, "Machine should exist"
        assert m.status == "in_use", f"Expected in_use, got {m.status}"

        samples = (
            db.query(HeartbeatSample)
            .filter(HeartbeatSample.hostname == "TEST-PC-01")
            .count()
        )
        assert samples == 3, f"Expected 3 samples, got {samples}"

        # Test aggregation
        today = monitor_today()
        rows = aggregate_hourly_stats(db, today, "TEST-PC-01")
        print(f"  Aggregation produced {rows} hourly stat rows")

        # Cleanup test data
        db.query(HourlyStat).filter(HourlyStat.hostname == "TEST-PC-01").delete()
        db.query(HeartbeatSample).filter(HeartbeatSample.hostname == "TEST-PC-01").delete()
        db.query(StatusEvent).filter(StatusEvent.hostname == "TEST-PC-01").delete()
        db.query(Machine).filter(Machine.hostname == "TEST-PC-01").delete()
        db.commit()

        print("[PASS] Database test")
        return True
    except Exception as exc:
        print(f"[FAIL] Database test: {exc}")
        return False
    finally:
        db.close()


def test_idle_detector():
    agent_dir = Path(__file__).parent / "agent"
    sys.path.insert(0, str(agent_dir))
    from idle_detector import get_idle_seconds, get_status

    idle = get_idle_seconds()
    status, _ = get_status()
    assert idle >= 0, "Idle seconds should be non-negative"
    assert status in ("in_use", "idle"), f"Unexpected status: {status}"
    print(f"[PASS] Idle detector test (idle={idle:.1f}s, status={status})")
    return True


def test_api_models():
    sys.path.insert(0, str(SERVER_DIR))
    from schemas import HeartbeatRequest

    payload = HeartbeatRequest(
        hostname="TEST",
        username="user",
        status="in_use",
        last_activity=utc_now(),
        idle_seconds=10.0,
    )
    assert payload.hostname == "TEST"
    try:
        HeartbeatRequest(
            hostname="<img src=x onerror=alert(1)>",
            username="user",
            status="in_use",
            last_activity=utc_now(),
        )
        raise AssertionError("Unsafe hostname should be rejected")
    except ValueError:
        pass
    print("[PASS] API schema test")
    return True


def test_access_policy():
    """验证试点网段和管理员 IP 的访问边界。"""
    policy = AccessPolicy.from_values(
        "192.168.10.0/24",
        "192.168.10.20,192.168.10.21",
        enforce=True,
    )
    assert policy.allows_agent("192.168.10.88")
    assert not policy.allows_agent("192.168.11.88")
    assert policy.allows_dashboard("192.168.10.20")
    assert not policy.allows_dashboard("192.168.10.88")
    assert policy.allows_dashboard("127.0.0.1")
    try:
        AccessPolicy.from_values("", "192.168.10.20", enforce=True)
        raise AssertionError("Empty Agent networks should be rejected")
    except ValueError:
        pass
    print("[PASS] Trial access policy test")
    return True


def test_sqlite_backup_tool():
    """验证在线 SQLite 备份可恢复已提交的数据。"""
    import sqlite3
    import tempfile

    from backup_database import backup_database

    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "source.db"
        destination = Path(directory) / "backup.db"
        with sqlite3.connect(source) as connection:
            connection.execute("CREATE TABLE sample (value TEXT)")
            connection.execute("INSERT INTO sample VALUES ('verified')")
            connection.commit()
        backup_database(source, destination)
        connection = sqlite3.connect(destination)
        try:
            value = connection.execute("SELECT value FROM sample").fetchone()[0]
        finally:
            connection.close()
        assert value == "verified"
    print("[PASS] SQLite backup tool test")
    return True


def test_time_normalization_and_aggregation():
    """验证 UTC 展示与高频心跳的分钟累计。"""
    normalized = normalize_activity_time(
        datetime(2026, 7, 25, 15, 4, 35, tzinfo=timezone(timedelta(hours=8)))
    )
    assert normalized == datetime(2026, 7, 25, 7, 4, 35)
    assert utc_for_response(normalized).isoformat().endswith("+00:00")

    hostname = "TEST-PC-INTERVAL"
    init_db()
    db = SessionLocal()
    try:
        now = (utc_now() - timedelta(minutes=20)).replace(second=0, microsecond=0)
        if now.minute < 10:
            now -= timedelta(minutes=10)
        target_date = now.replace(tzinfo=timezone.utc).astimezone(MONITOR_TIMEZONE).date()
        db.add(
            Machine(
                hostname=hostname,
                username="testuser",
                status="in_use",
                last_activity=now,
                last_seen=now,
                idle_seconds=0,
                agent_version="1.0.0",
            )
        )
        db.add_all(
            [
                HeartbeatSample(
                    hostname=hostname,
                    status="in_use",
                    received_at=now - timedelta(seconds=300 - offset),
                )
                for offset in range(0, 291, 10)
            ]
            + [HeartbeatSample(hostname=hostname, status="idle", received_at=now)]
        )
        db.commit()

        aggregate_hourly_stats(db, target_date, hostname)
        minutes = (
            db.query(HourlyStat.in_use_minutes)
            .filter(HourlyStat.hostname == hostname)
            .all()
        )
        assert sum(value for value, in minutes) == 5, minutes
    finally:
        db.query(HourlyStat).filter(HourlyStat.hostname == hostname).delete()
        db.query(HeartbeatSample).filter(HeartbeatSample.hostname == hostname).delete()
        db.query(StatusEvent).filter(StatusEvent.hostname == hostname).delete()
        db.query(Machine).filter(Machine.hostname == hostname).delete()
        db.commit()
        db.close()
    print("[PASS] Timezone and heartbeat interval aggregation test")
    return True


def test_api_endpoints():
    from fastapi.testclient import TestClient
    from main import app

    hostname = "TEST-API-01"
    with TestClient(app) as client:
        response = client.post(
            "/api/heartbeat",
            json={
                "hostname": hostname,
                "username": "testuser",
                "status": "in_use",
                "last_activity": utc_now().replace(tzinfo=timezone.utc).isoformat(),
                "idle_seconds": 5,
            },
        )
        assert response.status_code == 200, response.text
        machines = client.get("/api/machines")
        assert machines.status_code == 200
        assert "today_usage_minutes" in machines.json()["machines"][0]
        rejected = client.post(
            "/api/heartbeat",
            json={
                "hostname": "<script>alert(1)</script>",
                "username": "testuser",
                "status": "in_use",
                "last_activity": utc_now().replace(tzinfo=timezone.utc).isoformat(),
            },
        )
        assert rejected.status_code == 422, rejected.text
        oversized = client.post(
            "/api/heartbeat",
            content="x" * 17000,
            headers={"content-type": "application/json"},
        )
        assert oversized.status_code == 413, oversized.text

    db = SessionLocal()
    try:
        db.query(HeartbeatSample).filter(HeartbeatSample.hostname == hostname).delete()
        db.query(StatusEvent).filter(StatusEvent.hostname == hostname).delete()
        db.query(HourlyStat).filter(HourlyStat.hostname == hostname).delete()
        db.query(Machine).filter(Machine.hostname == hostname).delete()
        db.commit()
    finally:
        db.close()
    print("[PASS] API endpoint test")
    return True


def test_dashboard_is_offline_safe():
    dashboard = (SERVER_DIR / "templates" / "dashboard.html").read_text(encoding="utf-8")
    assert "cdn.jsdelivr.net" not in dashboard
    assert "${m.hostname}" not in dashboard
    assert (SERVER_DIR / "static" / "usage-chart.js").exists()
    assert "终端行为在线监测" in dashboard
    assert "最后心跳" not in dashboard
    assert "host-select" in dashboard
    assert "table-scroller" in dashboard
    print("[PASS] Dashboard offline/XSS test")
    return True


def main():
    print("=" * 50)
    print("PC Monitor Integration Tests")
    print("=" * 50)

    results = []
    results.append(("Idle Detector", test_idle_detector()))
    results.append(("Timezone", test_time_normalization_and_aggregation()))
    results.append(("API Models", test_api_models()))
    results.append(("Access Policy", test_access_policy()))
    results.append(("SQLite Backup", test_sqlite_backup_tool()))
    results.append(("API Endpoints", test_api_endpoints()))
    results.append(("Dashboard", test_dashboard_is_offline_safe()))
    results.append(("Database", test_database()))

    print("=" * 50)
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(f"Results: {passed}/{total} passed")

    for name, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}: {name}")

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
