#!/usr/bin/env python3
"""Orphan check: every memory file can be reached from the index or NOW.md.

A file nothing points to is never read: the agent starts from MEMORY.md and
NOW.md and follows the pointers. Facts in an orphan file are lost to recall,
and an old orphan can hold a value that quietly disagrees with the live one.
This check follows the pointers from the two start files and fails each .md
file it cannot reach.

A pointer is the file's path relative to the memory folder (topics/boat.md)
or its file name (boat.md), written anywhere in a file that is already
reached. Start files: MEMORY.md and NOW.md at the top of the folder. Files
named TEMPLATE.md are structure, not memory, and are never orphans.
A file reached only from another orphan is an orphan too.

Usage: check_orphans.py <memory folder>
Exit codes: 0 pass, 1 orphan found, 2 could not run (missing folder or
            MEMORY.md, unreadable file)."""
import re
import sys
from pathlib import Path

LIMITS = ("LIMITATIONS: follows pointers written as a file name or path only; "
          "a file pointed to in other words, or through a link it cannot "
          "read, counts as an orphan, and a pointer to a file says nothing "
          "about whether the agent reads it.")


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
    if not (root / "MEMORY.md").is_file():
        fail_to_run(f"no MEMORY.md in {root}")
    files = {}
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        try:
            files[rel] = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            fail_to_run(f"cannot read {p}: {e}")
    pats = {rel: re.compile(r"(?<![\w-])(?:" + re.escape(rel) + "|" + re.escape(rel.rsplit("/", 1)[-1]) + r")(?![\w-])")
            for rel in files}
    reached = [r for r in ("MEMORY.md", "NOW.md") if r in files]
    seen = set(reached)
    while reached:
        text = files[reached.pop()]
        for rel, rx in pats.items():
            if rel not in seen and rx.search(text):
                seen.add(rel)
                reached.append(rel)
    fails = [f"{root / rel}:1 ORPHAN: no pointer chain from MEMORY.md or NOW.md reaches this file"
             for rel in sorted(files) if rel not in seen and rel.rsplit("/", 1)[-1] != "TEMPLATE.md"]
    print(f"memory folder: {root}; files: {len(files)}; reached: {len(seen)}")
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
