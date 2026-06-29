#!/usr/bin/env python3
"""Run the personal live job search assistant."""

from __future__ import annotations

import argparse
import sys

from job_assistant.assistant import JobAssistant
from job_assistant.config import load_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Monitor job boards and send new jobs through messages."
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one scan and exit instead of looping forever",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        config = load_config(args.config)
        assistant = JobAssistant(config)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.once:
        stats = assistant.run_once()
        print(
            "\nDone. "
            f"fetched={stats['fetched']} notified={stats['notified']} "
            f"seeded={stats['seeded']} seen={stats['seen']} errors={stats['errors']}"
        )
        return 0

    print("Starting live job assistant. Press Ctrl+C to stop.")
    try:
        assistant.run_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
