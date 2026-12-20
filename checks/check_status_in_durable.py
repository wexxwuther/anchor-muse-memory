#!/usr/bin/env python3
"""Status in durable files check: live status belongs in NOW.md, not in the
files that hold lasting facts.

NOW.md holds what is in motion, each item with an expiry, so it gets
reviewed and closed. A status line written into a topic or people file has
no expiry and no owner; it stays "still waiting" long after the wait ended,
and the agent repeats it as current. This check reads every .md file in the
memory folder except NOW.md and files named TEMPLATE.md, and fails each line
that reads as live status by one of these signs:

  open_item    an open checkbox: "- [ ] ..."
  exp_marker   an expiry marker: exp:YYYY-MM-DD
  waiting      "waiting on", "waiting for", "awaiting", "pending"
  not_yet      "still has not", "still hasn't", "still have not", "not yet"
  supposed_to  "was supposed to", "were supposed to", "is supposed to",
               "are supposed to"
  follow_up    "follow up", "call back", "hear back", "chase up"
  relative     a time that only means something on the day it was written:
               today, tomorrow, yesterday, tonight, this/next/last week,
               this/next/last month, by <weekday>,
               this/next/last <weekday> (a habit like "on Mondays" is
               not a sign)

Skipped: headings, lines inside ``` code fences, and lines that carry the
word SUPERSEDED (a tombstone kept on purpose).

Usage: check_status_in_durable.py <memory folder>
Exit codes: 0 pass, 1 status line found, 2 could not run (missing folder,
            unreadable file)."""
import re
import sys
from pathlib import Path

WEEKDAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
SIGNS = [
    ("open_item", re.compile(r"^\s*[-*+]\s+\[ \]")),
    ("exp_marker", re.compile(r"\bexp:\d{4}-\d{2}-\d{2}\b")),
    ("waiting", re.compile(r"\b(?:waiting (?:on|for)|awaiting|pending)\b", re.I)),
    ("not_yet", re.compile(r"\b(?:still (?:has|have|had) not|still (?:hasn|haven|hadn)['’]t|not yet)\b", re.I)),
    ("supposed_to", re.compile(r"\b(?:was|were|is|are) supposed to\b", re.I)),
    ("follow_up", re.compile(r"\b(?:follow(?:ing)? up|call(?:s|ed|ing)? (?:me |us |them |him |her )?back|hear(?:d)? back|chase(?:d)? up)\b", re.I)),
    ("relative", re.compile(r"\b(?:today|tomorrow|yesterday|tonight|(?:this|next|last) (?:week|month|" + WEEKDAY[3:-1] + r")|by " + WEEKDAY + r")\b", re.I)),
]
LIMITS = ("LIMITATIONS: reads wording only; a status line written without these "
          "signs passes unseen, and a lasting fact that happens to use one of "
          "them (a quote, a rule about waiting) is flagged for a person to judge.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def main():
    args = sys.argv[1:]
    if len(args) != 1:
        fail_to_run("give exactly one memory folder")
    root = Path(args[0])
    if not root.is_dir():
        fail_to_run(f"no such folder: {root}")
    files = [p for p in sorted(root.rglob("*.md"))
             if p.relative_to(root).as_posix() != "NOW.md" and p.name != "TEMPLATE.md"]
    if not files:
        fail_to_run(f"no .md files besides NOW.md in {root}")
    fails, lines_read = [], 0
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            fail_to_run(f"cannot read {f}: {e}")
        in_fence = False
        for i, line in enumerate(lines, 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or line.lstrip().startswith("#") or not line.strip() or "SUPERSEDED" in line:
                continue
            lines_read += 1
            hits = [name for name, rx in SIGNS if rx.search(line)]
            if hits:
                fails.append(f"{f}:{i} STATUS IN DURABLE FILE ({', '.join(hits)}): {line.strip()[:80]}")
    print(f"files read: {len(files)}; lines read: {lines_read}")
    for x in fails:
        print(f"  FAIL {x}")
    if fails:
        print(f"RESULT: FAIL ({len(fails)} problem(s))")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
