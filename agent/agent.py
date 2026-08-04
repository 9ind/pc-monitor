"""Agent entry point for debug/CLI mode."""

import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from reporter import (
    AgentLoop,
    DEFAULT_CONFIG_PATH,
    build_payload,
    get_status,
    load_config,
    send_heartbeat,
)


def setup_logging(log_path: Path, debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handlers = [
        RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
    ]
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="PC Monitor Agent")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    parser.add_argument(
        "--once", action="store_true", help="Send one heartbeat and exit"
    )
    parser.add_argument(
        "--config", type=str, default=None, help="Path to config.yaml"
    )
    args = parser.parse_args()

    config_path = Path(args.config) if args.config else DEFAULT_CONFIG_PATH
    setup_logging(config_path.parent / "agent.log", args.debug)

    try:
        config = load_config(config_path)

        if args.once:
            status, idle_seconds = get_status(config.get("idle_threshold_seconds", 600))
            payload = build_payload(status, idle_seconds)
            ok = send_heartbeat(config, payload)
            return 0 if ok else 1

        loop = AgentLoop(config)
        loop.run()
    except KeyboardInterrupt:
        logging.info("Agent stopped by user")
    except Exception:
        logging.exception("Agent startup failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
