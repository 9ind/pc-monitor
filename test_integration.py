"""Integration test script for PC Monitor system."""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# Add server to path
SERVER_DIR = Path(__file__).parent / "server"
sys.path.insert(0, str(SERVER_DIR))

from database import SessionLocal, init_db
from models import Machine, StatusEvent
from aggregator import aggregate_hourly_stats


def test_database():
    init_db()
    db = SessionLocal()
    try:
        # Simulate heartbeat data
        machine = Machine(
            hostname="TEST-PC-01",
            username="testuser",
            status="in_use",
            last_activity=datetime.utcnow(),
            last_seen=datetime.utcnow(),
            idle_seconds=30.0,
            agent_version="1.0.0",
        )
        db.merge(machine)
        db.add(
            StatusEvent(
                hostname="TEST-PC-01",
                status="in_use",
                timestamp=datetime.utcnow() - timedelta(hours=2),
            )
        )
        db.add(
            StatusEvent(
                hostname="TEST-PC-01",
                status="idle",
                timestamp=datetime.utcnow() - timedelta(hours=1),
            )
        )
        db.commit()

        # Verify
        m = db.get(Machine, "TEST-PC-01")
        assert m is not None, "Machine should exist"
        assert m.status == "in_use", f"Expected in_use, got {m.status}"

        events = (
            db.query(StatusEvent)
            .filter(StatusEvent.hostname == "TEST-PC-01")
            .count()
        )
        assert events >= 2, f"Expected >=2 events, got {events}"

        # Test aggregation
        today = datetime.utcnow().date()
        rows = aggregate_hourly_stats(db, today, "TEST-PC-01")
        print(f"  Aggregation produced {rows} hourly stat rows")

        # Cleanup test data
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
        last_activity=datetime.utcnow(),
        idle_seconds=10.0,
    )
    assert payload.hostname == "TEST"
    print("[PASS] API schema test")
    return True


def main():
    print("=" * 50)
    print("PC Monitor Integration Tests")
    print("=" * 50)

    results = []
    results.append(("Idle Detector", test_idle_detector()))
    results.append(("API Models", test_api_models()))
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
