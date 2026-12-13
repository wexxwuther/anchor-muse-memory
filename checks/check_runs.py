#!/usr/bin/env python3
"""Watch the watchers: is each scheduled job actually running?

"Did it run?" is answered from recorded run history, never from the last
report someone remembers. Each scheduled job appends one line to a run
history file every time it finishes (checks/log_run.py does this):

  <UTC ISO timestamp> <job-name> OK|FAIL <optional note>

A jobs file names every job that must keep running and how stale its last
good run may get, in hours:

  # job-name  max-hours
  nightly-reconcile  25

For every job in the jobs file this check fails, by job name, when the job
has never run, when its newest run is FAIL, or when its newest OK run is
older than max-hours before --now (default: now). Run this check from a
different scheduler than the jobs it watches, so one stopped scheduler
cannot hide itself.

Usage: check_runs.py --history <runs.log> --jobs <jobs.txt> [--now <ISO time>]
Exit codes: 0 pass, 1 a job missed or failed, 2 could not run."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

LIMITS = ("LIMITATIONS: trusts the run history lines; a job that writes OK "
          "without doing its work passes. It watches only the jobs named in "
          "the jobs file, and only if this check itself is scheduled and run.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def parse_time(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def opt(args, name):
    if name not in args:
        return None
    k = args.index(name)
    if k + 1 >= len(args):
        fail_to_run(f"{name} needs a value")
    return args[k + 1]


def main():
    args = sys.argv[1:]
    hist, jobs_p, now_s = opt(args, "--history"), opt(args, "--jobs"), opt(args, "--now")
    if not hist or not jobs_p:
        fail_to_run("--history and --jobs are both required")
    try:
        now = parse_time(now_s) if now_s else datetime.now(timezone.utc)
    except ValueError:
        fail_to_run("--now must be an ISO time, like 2026-12-13T08:00:00Z")
    for p in (hist, jobs_p):
        if not Path(p).is_file():
            fail_to_run(f"no such file: {p}")
    jobs = {}
    for n, line in enumerate(Path(jobs_p).read_text(encoding="utf-8").splitlines(), 1):
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        parts = s.split()
        if len(parts) != 2:
            fail_to_run(f"jobs file line {n} is not '<job-name> <max-hours>': {line}")
        try:
            jobs[parts[0]] = float(parts[1])
        except ValueError:
            fail_to_run(f"jobs file line {n}: max-hours is not a number: {line}")
    if not jobs:
        fail_to_run("the jobs file names no jobs; watching nothing is not a pass")
    last, bad_lines = {}, 0
    for line in Path(hist).read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=3)
        if len(parts) < 3 or parts[2] not in ("OK", "FAIL"):
            bad_lines += line.strip() != ""
            continue
        try:
            t = parse_time(parts[0])
        except ValueError:
            bad_lines += 1
            continue
        job, status = parts[1], parts[2]
        if job not in last or t >= last[job][0]:
            last[job] = (t, status)
    fails = []
    for job, max_h in jobs.items():
        if job not in last:
            fails.append(f"{job}: NEVER RAN (no line in the run history)")
            continue
        t, status = last[job]
        if status == "FAIL":
            fails.append(f"{job}: newest run FAILED at {t.isoformat()}")
        elif t < now - timedelta(hours=max_h):
            fails.append(f"{job}: MISSED, newest OK run {t.isoformat()} is older than {max_h:g} hours")
    if bad_lines:
        fails.append(f"run history has {bad_lines} line(s) in an unreadable shape")
    print(f"jobs watched: {len(jobs)}; now: {now.isoformat()}")
    for f in fails:
        print(f"  FAIL {f}")
    if fails:
        print(f"RESULT: FAIL ({len(fails)} problem(s))")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
