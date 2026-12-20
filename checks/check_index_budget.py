#!/usr/bin/env python3
"""Index budget check: the memory index (MEMORY.md) stays under its size cap.

The index is a map, not a storehouse (01-MEMORY-SYSTEM.md). When it grows
past its cap, the agent's startup context is cut or crowded, and detail that
belongs in topic files is living in the index instead. This check reads one
MEMORY.md and fails when its length in characters is over the cap.

The default cap is 18,000 characters, the hard cap the reference install's
budget tool enforces for MEMORY.md. If your platform loads a different
amount, pass that number with --cap. The count is characters of the file
decoded as UTF-8, newlines included.

Usage: check_index_budget.py <MEMORY.md> [--cap N]
Exit codes: 0 pass, 1 over the cap, 2 could not run (missing or unreadable
            file, bad argument)."""
import sys
from pathlib import Path

DEFAULT_CAP = 18000
LIMITS = ("LIMITATIONS: counts characters only; it cannot tell whether what "
          "sits under the cap belongs in the index, and the right cap depends "
          "on how much your platform loads at startup (set it with --cap).")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def main():
    args = sys.argv[1:]
    cap = DEFAULT_CAP
    if "--cap" in args:
        k = args.index("--cap")
        if k + 1 >= len(args) or not args[k + 1].isdigit() or int(args[k + 1]) < 1:
            fail_to_run("--cap needs a whole number above 0")
        cap = int(args[k + 1])
        del args[k:k + 2]
    if len(args) != 1:
        fail_to_run("give exactly one MEMORY.md path")
    path = Path(args[0])
    if not path.is_file():
        fail_to_run(f"no such file: {path}")
    try:
        chars = len(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        fail_to_run(f"cannot read {path}: {e}")
    print(f"index: {path}; characters: {chars}; cap: {cap}")
    if chars > cap:
        print(f"  FAIL {path}:1 OVER CAP: {chars} characters, cap {cap}, over by {chars - cap}")
        print("RESULT: FAIL (1 problem(s))")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
