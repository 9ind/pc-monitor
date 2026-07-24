"""Win32 idle time detection via GetLastInputInfo."""

import ctypes
from datetime import datetime, timedelta
from typing import Tuple


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


IDLE_THRESHOLD_SECONDS = 600  # 10 minutes


def get_idle_seconds() -> float:
    """Return seconds since last keyboard/mouse input."""
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    tick = ctypes.windll.kernel32.GetTickCount()
    idle_ms = tick - lii.dwTime
    return idle_ms / 1000.0


def get_last_activity_time() -> datetime:
    """Return estimated datetime of last user input."""
    idle_seconds = get_idle_seconds()
    return datetime.now() - timedelta(seconds=idle_seconds)


def get_status(idle_threshold: int = IDLE_THRESHOLD_SECONDS) -> Tuple[str, float]:
    """
    Determine usage status from idle time.

    Returns:
        (status, idle_seconds) where status is 'in_use' or 'idle'.
    """
    idle_seconds = get_idle_seconds()
    status = "in_use" if idle_seconds < idle_threshold else "idle"
    return status, idle_seconds
