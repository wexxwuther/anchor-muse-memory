#!/usr/bin/env python3
"""Strip [PRIVATE] lines from text. Reads a file argument or stdin,
writes the surviving lines to stdout. A line carrying the exact tag
[PRIVATE] is dropped whole; nothing is edited and kept."""
import sys

TAG = "[PRIVATE]"

def filter_lines(lines):
    return [l for l in lines if TAG not in l]

def main():
    if len(sys.argv) > 1:
        text = open(sys.argv[1], encoding="utf-8").read()
    else:
        text = sys.stdin.read()
    kept = filter_lines(text.splitlines())
    sys.stdout.write("\n".join(kept) + ("\n" if kept else ""))
    print("LIMITATIONS: strips only lines carrying the exact [PRIVATE] tag; an untagged private line passes through.", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
