#!/usr/bin/env python3
"""Append a timestamped failure entry to a log and exit 1.
A failed call is a fact: it gets written down, and the caller stops.
Usage: log_failure.py --log <path> --message <text>"""
import sys
from datetime import datetime, timezone
from pathlib import Path

def main():
    args = sys.argv[1:]
    if "--log" not in args or "--message" not in args:
        print("FAIL: --log and --message are both required")
        return 1
    log = Path(args[args.index("--log") + 1])
    msg = args[args.index("--message") + 1]
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} FAILURE {msg}\n")
    print(f"logged failure to {log}: {msg}")
    print("LIMITATIONS: records failures it is told about; a caller that never invokes it leaves no trace.")
    return 1

if __name__ == "__main__":
    sys.exit(main())
