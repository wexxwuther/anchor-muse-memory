#!/usr/bin/env python3
"""One status command for the whole tree. Runs every check and
prints one PASS or FAIL line per check, then an aggregate verdict.
With --memory <dir>, it also runs the live memory checks on your own memory
folder: check_now.py on <dir>/NOW.md, and check_provenance.py and
check_one_home.py on every .md file under <dir>. Without --memory those lines
print NOT RUN, and the verdict says so.
Usage: anchor_status.py <tree> --denylist <config.json> [--memory <dir>]"""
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
    memory = None
    if "--memory" in args:
        memory = Path(args[args.index("--memory") + 1])
        jobs += [
            ("memory_now", [py, str(checks / "check_now.py"), str(memory / "NOW.md")]),
            ("memory_provenance", [py, str(checks / "check_provenance.py"), str(memory)]),
            ("memory_one_home", [py, str(checks / "check_one_home.py"), str(memory)]),
        ]
    else:
        for label in ("memory_now", "memory_provenance", "memory_one_home"):
            print(f"{label}: NOT RUN (give --memory <your memory folder>)")
    ok_all = True
    for label, cmd in jobs:
        ok, _out = run(label, cmd)
        ok_all = ok_all and ok
    verdict = "PASS" if ok_all else "FAIL"
    if memory is None:
        verdict += " (release checks only; memory checks NOT RUN)"
    print("anchor_status: " + verdict)
    print("LIMITATIONS: aggregates the other checks and inherits every limitation they name; it adds no detection of its own.")
    return 0 if ok_all else 1

if __name__ == "__main__":
    sys.exit(main())
