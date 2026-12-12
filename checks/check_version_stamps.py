#!/usr/bin/env python3
"""PASS only if every .md in the package root carries a Version: line and a Status: line."""
import re, sys
from pathlib import Path

VER = re.compile(r"^\s*(?:[-*]\s*)?Version\s*:", re.I | re.M)
STA = re.compile(r"^\s*(?:[-*]\s*)?Status\s*:", re.I | re.M)

def main():
    pkg = Path(sys.argv[1])
    mds = sorted(pkg.glob("*.md"))
    bad = []
    for p in mds:
        t = p.read_text(errors="ignore")
        missing = []
        if not VER.search(t): missing.append("Version:")
        if not STA.search(t): missing.append("Status:")
        if missing: bad.append((p.name, missing))
    print(f"package: {pkg}")
    print(f"root .md files checked: {len(mds)}; fully stamped: {len(mds) - len(bad)}")
    if bad:
        print("UNSTAMPED FILES:")
        for name, missing in bad: print(f"  - {name} (missing {', '.join(missing)})")
        print("RESULT: FAIL")
        print("LIMITATIONS: verifies stamp lines exist; cannot verify the version number is honest or the content matches its stamp.")
        return 1
    print("RESULT: PASS")
    print("LIMITATIONS: verifies stamp lines exist; cannot verify the version number is honest or the content matches its stamp.")

    return 0

if __name__ == "__main__":
    sys.exit(main())
