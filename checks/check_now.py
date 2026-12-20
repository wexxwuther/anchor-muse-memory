#!/usr/bin/env python3
"""Live status check for NOW.md.

A live status file rots in days when nobody owns it. This check reads one
NOW.md and fails on the three shapes of rot:
  - an item with no expiry marker (exp:YYYY-MM-DD) or an unreadable date,
  - an open item whose expiry date is before --today (default: today);
    an expired item must be reviewed against its owning source, then
    closed, restamped, or removed,
  - a closed item (- [x]) with no outcome pointer (outcome=<where the result
    is recorded>). An item closes on a recorded outcome, never because
    someone replied or said it was handled.

An item is a line that starts with a list marker: "- ", "* ", "+ " or a
number ("1. ", "2) "). "[ ]" after the marker is open, "[x]" is closed, and
any other item counts as open. An outcome that says nothing (outcome=n/a,
none, tbd, unknown and the like) is no outcome. An empty NOW.md, or one with
no items, passes: it says nothing is open.

Usage: check_now.py <NOW.md> [--today YYYY-MM-DD]
Exit codes: 0 pass, 1 rot found, 2 could not run (missing or unreadable file,
            bad argument)."""
import re
import sys
from datetime import date
from pathlib import Path

EXP_RX = re.compile(r"\bexp:(\S+)")
OUTCOME_RX = re.compile(r"\boutcome=(\S{3,})")
ITEM_RX = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
EMPTY_OUTCOMES = {"n/a", "na", "none", "tbd", "todo", "unknown", "null", "nil", "---", "...", "n.a."}
LIMITS = ("LIMITATIONS: reads the markers only; it cannot tell whether an "
          "unexpired item is still true, or whether an outcome pointer leads "
          "to a real record, and a far-off expiry date keeps an item quiet until "
          "then. Run it on your real NOW.md every day; the self-test only drills "
          "it on fixtures.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def main():
    args = sys.argv[1:]
    today = date.today()
    if "--today" in args:
        k = args.index("--today")
        if k + 1 >= len(args):
            fail_to_run("--today needs a value")
        try:
            today = date.fromisoformat(args[k + 1])
        except ValueError:
            fail_to_run("--today must be YYYY-MM-DD")
        del args[k:k + 2]
    if len(args) != 1:
        fail_to_run("give exactly one NOW.md path")
    path = Path(args[0])
    if not path.is_file():
        fail_to_run(f"no such file: {path}")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        fail_to_run(f"cannot read {path}: {e}")
    fails, items, open_n, closed_n = [], 0, 0, 0
    for i, line in enumerate(lines, 1):
        s = line.strip()
        m0 = ITEM_RX.match(s)
        if not m0:
            continue
        s = "- " + s[m0.end():]
        items += 1
        closed = s.lower().startswith("- [x]")
        closed_n += closed
        open_n += not closed
        m = EXP_RX.search(s)
        if not m:
            fails.append(f"line {i}: no exp:YYYY-MM-DD marker: {s[:80]}")
            continue
        try:
            exp = date.fromisoformat(m.group(1))
        except ValueError:
            fails.append(f"line {i}: exp date is not YYYY-MM-DD: {s[:80]}")
            continue
        if closed:
            om = OUTCOME_RX.search(s)
            if not om or om.group(1).lower().rstrip(".,;") in EMPTY_OUTCOMES:
                fails.append(f"line {i}: closed with no outcome=<pointer>: {s[:80]}")
        elif exp < today:
            fails.append(f"line {i}: EXPIRED {exp} (today {today}); review it against its owning source: {s[:80]}")
    print(f"NOW file: {path}; items: {items} (open {open_n}, closed {closed_n}); today: {today}")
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
