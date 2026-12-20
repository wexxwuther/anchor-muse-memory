#!/usr/bin/env python3
"""Provenance check for standing numbers in memory files.

A count or amount stored in memory (rows, files, items, a dollar figure, a
percent) goes stale the moment its source changes, and is then repeated as
current. This check makes every such number carry provenance on the same
line, and flags dated numbers that are too old to repeat as current.

A standing number passes when its line carries one of:
  - a date in YYYY-MM-DD form, on or before --today (when the number was
    read from its source); a line whose only dates are after --today has no
    provenance, because a reading cannot come from the future,
  - a build mark, build=<id> or build:<id>, whose id holds at least one
    digit (build=abcd is not a build),
  - a tombstone: the word SUPERSEDED at the start of the line (after any
    list marker), or "SUPERSEDED by <where the new value lives>" anywhere on
    it. The old value stays on record, marked as replaced. "not SUPERSEDED"
    or the word in passing is not a tombstone. A tombstone covers only its
    own line, so a fresh bare number written under it is still caught.

With --max-age-days N, a number whose newest date on the line is more than N
days before --today (default: today) also fails as STALE: re-read the owning
source and restamp it, or tombstone it. Lines with a build mark or a tombstone
are not aged.

Exempt: heading lines (start with #), lines inside ``` code fences, a
leading --- frontmatter block (file metadata, not facts), lines in a section
whose heading names KEEP or PROTECTED as a whole word and lines carrying
[KEEP] (rules, such as "never load more than 10 files", not standing
numbers), dates, identifiers like Q-12 or v2, and paths or file names.
Not read at all: files other than *.md (a .txt or .markdown file is never
checked), and numbers written in a heading.

Usage: check_provenance.py <file-or-dir> [...] [--extra-nouns w1,w2]
                           [--max-age-days N] [--today YYYY-MM-DD]
Directories are searched for *.md files.
Exit codes: 0 pass, 1 a number lacks provenance or is stale,
            2 could not run (no input, unreadable file, bad argument)."""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

NOUNS = (r"rows?|records?|items?|lines?|files?|jobs?|tasks?|tickets?|entries|"
         r"totals?|counts?|cases?|results?|documents?|messages?|requests?|"
         r"payments?|accounts?|customers?|orders?|errors?|failures?|"
         r"chars?|characters?|bytes?|tests?|percent|pct")
NUM = r"\$?\d(?:[\d,]*\d)?(?:\.\d+)?%?"
DATE_RX = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
BUILD_RX = re.compile(r"\bbuild[=:]\s*(?=[\w.:-]*\d)[A-Za-z0-9][\w.:-]{2,}")
TOMB_RX = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\[[ xX]\]\s+)?SUPERSEDED\b|\bSUPERSEDED by \S")
KEEP_HEAD_RX = re.compile(r"^(#+)\s.*\b(?:KEEP|PROTECTED)\b", re.I)
ID_RX = re.compile(r"\b[A-Za-z]+[-_]?\d[\w-]*\b")
PATH_RX = re.compile(r"\S*[/\\]\S*|\S+\.(?:json|md|csv|txt|py|xlsx)\b")
LIMITS = ("LIMITATIONS: finds numbers by shape (a number next to a count word, "
          "a dollar amount, or a percent); a stale fact written in words, or a "
          "number next to a word it does not know, passes unseen. Add your own "
          "count words with --extra-nouns. A date proves when a number was "
          "stamped, not that it was read from the right source. Numbers in "
          "headings, in frontmatter, in KEEP sections, and in files other than "
          "*.md are not read.")


def count_rx(nouns):
    return re.compile(
        rf"(\$\d(?:[\d,]*\d)?(?:\.\d+)?)|(\b\d(?:[\d,]*\d)?(?:\.\d+)?%)|"
        rf"({NUM}\s*(?:/\s*{NUM}\s*)?(?:\w+\s+){{0,2}}(?:{nouns})\b)|"
        rf"(\b(?:{nouns})\b\s*[:=]?\s*{NUM})", re.IGNORECASE)


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def parse_args(argv):
    paths, extra, max_age, today = [], [], None, date.today()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--extra-nouns", "--max-age-days", "--today"):
            if i + 1 >= len(argv):
                fail_to_run(f"{a} needs a value")
            v = argv[i + 1]
            if a == "--extra-nouns":
                extra = [w.strip() for w in v.split(",") if w.strip()]
                bad = [w for w in extra if not re.fullmatch(r"[A-Za-z][A-Za-z'-]*", w)]
                if bad:
                    fail_to_run(f"--extra-nouns takes plain words only, got {bad}")
            elif a == "--max-age-days":
                if not v.isdigit():
                    fail_to_run("--max-age-days must be a whole number")
                max_age = int(v)
            else:
                try:
                    today = date.fromisoformat(v)
                except ValueError:
                    fail_to_run("--today must be YYYY-MM-DD")
            i += 2
            continue
        paths.append(a)
        i += 1
    return paths, extra, max_age, today


def collect(paths):
    files = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.md")))
        elif path.is_file():
            files.append(path)
        else:
            fail_to_run(f"no such file or folder: {p}")
    if not files:
        fail_to_run("no .md files found in the inputs")
    return files


def newest_date(line):
    """The newest valid YYYY-MM-DD date on the line, or None (anchor_track's retro-stamp check reads this)."""
    best = None
    for m in DATE_RX.finditer(line):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
        best = d if best is None or d > best else best
    return best


def newest_past_date(line, today):
    """(newest date on the line that is not after today, True when the line holds a date after today)."""
    best, future = None, False
    for m in DATE_RX.finditer(line):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
        if d > today:
            future = True
            continue
        best = d if best is None or d > best else best
    return best, future


def main():
    paths, extra, max_age, today = parse_args(sys.argv[1:])
    if not paths:
        fail_to_run("give at least one memory file or folder")
    rx = count_rx(NOUNS + ("|" + "|".join(re.escape(w) for w in extra) if extra else ""))
    files = collect(paths)
    bad, stale, checked = [], [], 0
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            fail_to_run(f"cannot read {f}: {e}")
        in_fence, keep_level = False, None
        front_end = -1
        if lines and lines[0].strip() == "---":
            front_end = next((j for j in range(1, len(lines)) if lines[j].strip() in ("---", "...")), -1)
        for i, line in enumerate(lines):
            if i <= front_end:
                continue
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            hm = re.match(r"^(#+)\s", line)
            if hm and not in_fence:
                level = len(hm.group(1))
                if keep_level is not None and level <= keep_level:
                    keep_level = None
                if KEEP_HEAD_RX.match(line):
                    keep_level = level
            if in_fence or line.lstrip().startswith("#") or keep_level is not None or "[KEEP]" in line:
                continue
            scrubbed = ID_RX.sub(" ", PATH_RX.sub(" ", DATE_RX.sub(" ", line)))
            if not rx.search(scrubbed):
                continue
            checked += 1
            where = f"{f}:{i + 1}"
            if TOMB_RX.search(line) or BUILD_RX.search(line):
                continue
            d, future = newest_past_date(line, today)
            if d is None:
                bad.append(f"{where} no provenance: {line.strip()[:90]}" + (" [its only date is after today]"
                                                                           if future else ""))
            elif max_age is not None and d < today - timedelta(days=max_age):
                stale.append(f"{where} STALE (stamped {d}, older than {max_age} days): {line.strip()[:90]}")
    print(f"files read: {len(files)}; standing numbers found: {checked}")
    for b in bad + stale:
        print(f"  FAIL {b}")
    if bad or stale:
        print(f"RESULT: FAIL ({len(bad)} without provenance, {len(stale)} stale)")
        print(LIMITS)
        return 1
    print("RESULT: PASS")
    print(LIMITS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
