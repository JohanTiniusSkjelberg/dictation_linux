#!/usr/bin/env python3
import argparse
import subprocess
import sys
from pathlib import Path


def run_backend(*args: str) -> int:
    script = Path(__file__).with_name("dictation_google.sh")
    if not script.exists():
        print(f"Backend script not found: {script}", file=sys.stderr)
        return 1
    proc = subprocess.run([str(script), *args], check=False)
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dictation",
        description="Local dictation controls.",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("start", help="Start push-to-talk recording mode")
    sub.add_parser("stop", help="Stop recording, transcribe and type")
    sub.add_parser("toggle", help="Toggle between start and stop")

    once = sub.add_parser("once", help="Record for fixed seconds, transcribe and type")
    once.add_argument(
        "seconds",
        type=float,
        nargs="?",
        default=5.0,
        help="Recording duration in seconds (default: 5)",
    )

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "start":
        return run_backend("--start")
    if args.command == "stop":
        return run_backend("--stop")
    if args.command == "toggle":
        return run_backend()
    if args.command == "once":
        return run_backend(str(args.seconds))

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
