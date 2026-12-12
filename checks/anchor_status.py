#!/usr/bin/env python3
"""One status command for the whole tree. Runs every check and
prints one PASS or FAIL line per check, then an aggregate verdict.
Usage: anchor_status.py <tree> --denylist <config.json>"""
import subprocess, sys
from pathlib import Path

def run(label, cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    verdict = "PASS" if r.returncode == 0 else "FAIL"
    print(f"{label}: {verdict}")
    return r.returncode == 0, r.stdout + r.stderr

def main():
    args = sys.argv[1:]
    tree = Path(args[0])
    checks = tree / "checks"
    denylist = None
    if "--denylist" in args:
        denylist = args[args.index("--denylist") + 1]
    py = sys.executable
    jobs = [
        ("entry_point", [py, str(checks / "check_entry_point.py"), str(tree)]),
        ("version_stamps", [py, str(checks / "check_version_stamps.py"), str(tree)]),
        ("self_test", [py, str(checks / "self_test.py")]),
        ("scrub", [py, str(checks / "scrub_check.py"), str(tree), "--denylist", str(denylist)]),
    ]
    ok_all = True
    for label, cmd in jobs:
        ok, _out = run(label, cmd)
        ok_all = ok_all and ok
    print("anchor_status: " + ("PASS" if ok_all else "FAIL"))
    print("LIMITATIONS: aggregates the other checks and inherits every limitation they name; it adds no detection of its own.")
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main())
