#!/usr/bin/env python3
"""Append one run history line for a scheduled job, for check_runs.py.

  <UTC ISO timestamp> <job-name> OK|FAIL <optional note>

Call it as the last step of every scheduled job, with OK only when the job
finished its work and FAIL otherwise. Exits 0 after writing an OK line and
1 after writing a FAIL line, so a calling script stops on a failure.

Usage: log_run.py --log <runs.log> --job <job-name> --status OK|FAIL [--note <text>]"""
import sys
from datetime import datetime, timezone
from pathlib import Path


def opt(args, name):
    if name in args and args.index(name) + 1 < len(args):
        return args[args.index(name) + 1]
    return None


def main():
    args = sys.argv[1:]
    log, job, status, note = opt(args, "--log"), opt(args, "--job"), opt(args, "--status"), opt(args, "--note")
    if not log or not job or status not in ("OK", "FAIL") or any(c.isspace() for c in job):
        print("FAIL: --log, --job (no spaces) and --status OK|FAIL are required; nothing was written")
        return 2
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    line = f"{stamp} {job} {status}" + (f" {note}" if note else "")
    with Path(log).open("a", encoding="utf-8") as fh:
        fh.write(line.replace("\n", " ") + "\n")
    print(f"logged: {line}")
    print("LIMITATIONS: records what the caller reports; a job that never calls it leaves no line, which check_runs.py reports as missed.")
    return 0 if status == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
