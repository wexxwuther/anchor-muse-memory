#!/usr/bin/env python3
"""One home check: every rule and every fact lives in one place.

Two failure shapes:
  1. DUPLICATE RULE: the same line (compared after lowercasing and dropping
     punctuation and list marks) appears twice across the memory files, and
     is at least --min-words words long (default 8). A copied rule drifts:
     one copy gets edited, the other does not. Keep the rule in its home and
     leave a short pointer everywhere else.
  2. FACT CONFLICT: facts written in the keyed form fact:<key>=<value>.
     The same key with two different values is a CONTRADICTION. The same key
     with the same value in two places is a DUPLICATE. Keys are compared
     without regard to case: fact:Repo.Issues and fact:repo.issues are one key. A line with the word
     SUPERSEDED on it is a tombstone and is skipped, so the old value can
     stay on record as replaced. A tombstone covers only its own line.

Exempt: heading lines (start with #), lines inside ``` code fences.

Usage: check_one_home.py <file-or-dir> [...] [--min-words N]
Directories are searched for *.md files.
Exit codes: 0 pass, 1 duplicate or contradiction found, 2 could not run."""
import re
import sys
from pathlib import Path

FACT_RX = re.compile(r"\bfact:([A-Za-z0-9_.-]+)=(\S+)")
LIMITS = ("LIMITATIONS: compares exact lines and keyed fact:<key>=<value> "
          "entries only; two rules that say the same thing in different "
          "words, or a contradiction written in prose, pass unseen. A value is "
          "read up to the first space. A key whose every value is a tombstone "
          "passes: that is a retired fact.")


def fail_to_run(msg):
    print(f"COULD NOT RUN: {msg}")
    print("RESULT: FAIL (not run is not a pass)")
    print(LIMITS)
    sys.exit(2)


def norm(line):
    s = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?", "", line)
    s = re.sub(r"[^\w\s]", " ", s.lower())
    return " ".join(s.split())


def main():
    args = sys.argv[1:]
    min_words = 8
    if "--min-words" in args:
        k = args.index("--min-words")
        if k + 1 >= len(args) or not args[k + 1].isdigit():
            fail_to_run("--min-words needs a whole number")
        min_words = int(args[k + 1])
        del args[k:k + 2]
    if not args:
        fail_to_run("give at least one memory file or folder")
    files = []
    for a in args:
        p = Path(a)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            files.append(p)
        else:
            fail_to_run(f"no such file or folder: {a}")
    if not files:
        fail_to_run("no .md files found in the inputs")
    seen_lines, facts, fails = {}, {}, []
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
            if in_fence or line.lstrip().startswith("#") or not line.strip():
                continue
            if "SUPERSEDED" in line:
                continue
            where = f"{f}:{i}"
            n = norm(line)
            if len(n.split()) >= min_words:
                if n in seen_lines:
                    fails.append(f"DUPLICATE RULE {where} repeats {seen_lines[n]}: {line.strip()[:80]}")
                else:
                    seen_lines[n] = where
            for m in FACT_RX.finditer(line):
                key, val = m.group(1), m.group(2).rstrip(".,;")
                k = key.lower()
                if k in facts:
                    pw, pv = facts[k]
                    if pv != val:
                        fails.append(f"CONTRADICTION fact:{key} is {pv} at {pw} but {val} at {where}")
                    else:
                        fails.append(f"DUPLICATE fact:{key} stored at {pw} and again at {where}")
                else:
                    facts[k] = (where, val)
    print(f"files read: {len(files)}; rule lines compared: {len(seen_lines)}; keyed facts: {len(facts)}")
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
