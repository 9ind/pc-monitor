"""Agent entry point for debug/CLI mode."""

import argparse
import logging
import sys

from reporter import AgentLoop, build_payload, get_status, load_config, send_heartbeat


def setup_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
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
    setup_logging(args.debug)

    from pathlib import Path

    config_path = Path(args.config) if args.config else None
    config = load_config(config_path)

    if args.once:
        status, idle_seconds = get_status(config.get("idle_threshold_seconds", 600))
        payload = build_payload(status, idle_seconds)
        ok = send_heartbeat(config, payload)
        return 0 if ok else 1

    loop = AgentLoop(config)
    try:
        loop.run()
    except KeyboardInterrupt:
        logging.info("Agent stopped by user")
    return 0


if __name__ == "__main__":
    sys.exit(main())
