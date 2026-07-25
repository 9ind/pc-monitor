"""HTTP reporter with event-driven + heartbeat logic."""

import logging
import socket
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import requests
import yaml

from idle_detector import get_last_activity_time, get_status

logger = logging.getLogger(__name__)

AGENT_VERSION = "1.0.0"


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


DEFAULT_CONFIG_PATH = get_base_dir() / "config.yaml"


def load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    path = config_path or DEFAULT_CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_hostname() -> str:
    return socket.gethostname()


def get_username() -> str:
    try:
        import win32api

        return win32api.GetUserName()
    except Exception:
        try:
            return __import__("os").getlogin()
        except Exception:
            return "unknown"


def build_payload(status: str, idle_seconds: float) -> Dict[str, Any]:
    return {
        "hostname": get_hostname(),
        "username": get_username(),
        "status": status,
        "last_activity": get_last_activity_time().isoformat(timespec="seconds"),
        "idle_seconds": round(idle_seconds, 1),
        "agent_version": AGENT_VERSION,
    }


def send_heartbeat(
    config: Dict[str, Any],
    payload: Dict[str, Any],
    session: Optional[requests.Session] = None,
) -> bool:
    """POST heartbeat to server with retries."""
    server_url = config["server_url"].rstrip("/")
    if urlparse(server_url).scheme == "http":
        logger.warning("HTTP transport is enabled for local testing only; do not use it in production")
    url = server_url + "/api/heartbeat"
    headers = {"Content-Type": "application/json"}
    secret = config.get("shared_secret", "")
    if secret:
        headers["X-Shared-Secret"] = secret

    attempts = config.get("retry_attempts", 3)
    delay = config.get("retry_delay_seconds", 5)
    http = session or requests

    for attempt in range(1, attempts + 1):
        try:
            verify = config.get("ca_bundle_path") or True
            resp = http.post(url, json=payload, headers=headers, timeout=10, verify=verify)
            resp.raise_for_status()
            logger.info(
                "Heartbeat sent: status=%s idle=%.1fs",
                payload["status"],
                payload["idle_seconds"],
            )
            return True
        except requests.RequestException as exc:
            logger.warning(
                "Heartbeat failed (attempt %d/%d): %s", attempt, attempts, exc
            )
            if attempt < attempts:
                time.sleep(delay)
    return False


class AgentLoop:
    """Main agent loop: poll idle, report on change + periodic heartbeat."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or load_config()
        self.idle_threshold = self.config.get("idle_threshold_seconds", 600)
        self.poll_interval = self.config.get("poll_interval_seconds", 15)
        self.heartbeat_interval = self.config.get("heartbeat_interval_seconds", 60)
        self._last_status: Optional[str] = None
        self._last_heartbeat_time: float = 0.0
        self._session = requests.Session()

    def _should_report(self, current_status: str, now: float) -> bool:
        if self._last_status is None:
            return True
        if current_status != self._last_status:
            return True
        if now - self._last_heartbeat_time >= self.heartbeat_interval:
            return True
        return False

    def tick(self) -> None:
        """Run one poll cycle."""
        status, idle_seconds = get_status(self.idle_threshold)
        now = time.monotonic()

        if self._should_report(status, now):
            payload = build_payload(status, idle_seconds)
            if send_heartbeat(self.config, payload, self._session):
                self._last_status = status
                self._last_heartbeat_time = now

    def run(self, stop_event=None) -> None:
        """Run agent loop until stop_event is set."""
        logger.info("Agent started: hostname=%s", get_hostname())
        while stop_event is None or not stop_event.is_set():
            try:
                self.tick()
            except Exception:
                logger.exception("Error in agent tick")
            if stop_event is not None:
                stop_event.wait(self.poll_interval)
            else:
                time.sleep(self.poll_interval)
