"""SQLite 在线备份命令行工具。"""

import argparse
import sqlite3
from pathlib import Path


def backup_database(source: Path, destination: Path) -> None:
    """使用 SQLite 备份接口创建一致性副本。"""
    if not source.exists():
        raise FileNotFoundError(f"Database was not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_connection = sqlite3.connect(source)
    destination_connection = sqlite3.connect(destination)
    try:
        source_connection.backup(destination_connection)
    finally:
        destination_connection.close()
        source_connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="PC Monitor SQLite backup")
    parser.add_argument("--source", required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    backup_database(Path(args.source), Path(args.destination))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
