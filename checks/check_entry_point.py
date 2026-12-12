#!/usr/bin/env python3
"""PASS only if exactly one START-HERE entry doc exists in the package root
and every other root .md is referenced by name inside it."""
import sys
from pathlib import Path

def main():
    pkg = Path(sys.argv[1])
    mds = sorted(p for p in pkg.glob("*.md"))
    entries = [p for p in mds if "START-HERE" in p.name]
    print(f"package: {pkg}")
    print(f"root .md files: {len(mds)}; START-HERE docs: {len(entries)}")
    fails = []
    if len(entries) != 1:
        fails.append(f"expected exactly 1 entry document, found {len(entries)}: {[p.name for p in entries]}")
    if len(entries) >= 1:
        text = "\n".join(p.read_text(errors="ignore") for p in entries)
        others = [p for p in mds if p not in entries]
        unref = [p.name for p in others if p.name not in text]
        for name in unref:
            fails.append(f"unreferenced doc: {name}")
        print(f"other docs referenced by name: {len(others) - len(unref)}/{len(others)}")
    if fails:
        print("FAILURES:")
        for f in fails: print(f"  - {f}")
        print("RESULT: FAIL")
        print("LIMITATIONS: checks names and references only; cannot judge whether a document is true, current, or well written.")
        return 1
    print("RESULT: PASS")
    print("LIMITATIONS: checks names and references only; cannot judge whether a document is true, current, or well written.")

    return 0

if __name__ == "__main__":
    sys.exit(main())
